# Record Limits, Attributes, and Sensitive Data

Logs help investigate errors and understand Java/Spring Boot application behavior, yet each log record also consumes memory, bandwidth, storage capacity, and query cost. A record containing an entire HTTP request, response, business object, or oversized stack trace can congest pipelines and accidentally expose confidential data in the observability system.

OpenTelemetry provides a typed log structure and attribute limits in the SDK. Even so, technical limits do not replace safe log content design. Applications must decide which fields truly need logging, cap individual value sizes and total payload, and sanitize data before emitting logs. The Collector can add filtering and redaction as a secondary layer of defense.

## 1. What Does a LogRecord Contain?

The OpenTelemetry Log Data Model represents a log record using several fields with distinct roles:

| Field | Purpose | Example |
|---|---|---|
| `Timestamp` | Time when the event occurred | Time when the order was created |
| `ObservedTimestamp` | Time when the collection system observed the record | Time when the Collector read the log line |
| `TraceId`, `SpanId`, `TraceFlags` | Links log to the current trace/span | Log emitted inside `orders.create` |
| `SeverityText`, `SeverityNumber` | Severity level | `WARN`, `ERROR` |
| `Body` | Primary content of the log, which can be a structured value | `Payment authorization failed` |
| `Attributes` | Additional key-value fields | `payment.provider`, `error.type` |
| `Resource` | Identifies the telemetry emitting source | `service.name`, `service.version` |
| `InstrumentationScope` | Identifies the library or instrumentation scope emitting the record | Instrumentation name and version |

Do not stuff everything into `Body` as a massive JSON string. Queryable fields should have clear names and types; concise descriptive text belongs in Body. Resource holds stable service identity information, whereas Attributes describe the specific event.

## 2. Limiting Attribute Count and Value Length

Attributes are typed key-value pairs. They can be strings, booleans, integers, doubles, or homogeneous arrays. If a record logs hundreds of fields or contains very long strings, telemetry size grows rapidly and indexing becomes expensive.

The OpenTelemetry SDK provides general limits for attributes, including:

- **Attribute count limit**: limits the number of attributes retained on a record.
- **Attribute value length limit**: limits the string length of attribute values.

For log records, SDK configuration can use `OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT`. When no log-record-specific limit is set, `OTEL_ATTRIBUTE_COUNT_LIMIT` is the general setting that may apply per SDK rules. `OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT` sets the maximum length for string attribute values according to supported SDK configuration.

Example configuration for the Java agent or SDK autoconfigure:

```bash
OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT=64
OTEL_ATTRIBUTE_COUNT_LIMIT=128
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
```

In the example, log records are capped at 64 attributes; the general limit of 128 applies to cases without a corresponding signal-specific limit. Attribute string values are bounded per the length setting. Check your Java agent/SDK version to confirm supported environment variables and precedence rules between general and signal-specific settings.

When limits are exceeded, the SDK may drop attributes or truncate string values according to SDK rules; the number of dropped attributes may be reflected in `dropped_attributes_count` metadata. Do not rely on attribute insertion order to guarantee an important field is kept. Reduce data right in the application and set appropriate limits before emitting records.

## 3. Attribute Limits Do Not Automatically Bound the Entire Body

Limiting attribute count and value length does not mean every part of a log record shares the same limits. Body can hold a long string or a structured value. A stack trace, serialized request, or response JSON can be huge even when attribute count is very low.

Therefore, define separate policies for:

- Body length and error messages.
- Number and length of stack trace frames.
- Size of objects or arrays converted into a log body.
- Total record size and OTLP batch size.
- Request size accepted by the Collector and backend.

Do not treat SDK attribute limits as an overall payload protection mechanism. Bound Body where logs are created, avoid serializing large objects, and check batch/export limits at transport layers.

## 4. Choosing Data to Log by Investigative Purpose

Each log field should help answer a specific operational question. Before adding an attribute, determine who will use it, which query needs that field, and whether the value is sensitive.

For example, a log record for a payment operation may need:

| Field | Example | Reason |
|---|---|---|
| Body | `Payment authorization failed` | Short event description |
| `payment.provider` | `acme-pay` | Distinguishes payment systems |
| `payment.operation` | `authorize` | Identifies the operation |
| `error.type` | `GatewayTimeout` | Groups errors |
| `retry.attempt` | `2` | Tracks attempt count |
| `service.name` | `checkout-api` | Identifies service via Resource |

You do not need to log the entire request to investigate a payment error. A small, stable set of fields with clear semantics is usually more useful than a full payload that is hard to query and poses data risks.

## 5. Avoiding Sensitive Data at the Source

The best measure is not putting sensitive data into logs unless there is a valid, approved need. Data that typically must be excluded or handled specially includes:

- Passwords, API keys, access tokens, refresh tokens, private keys, and session secrets.
- Cookies, `Authorization` headers, and credentials in URLs.
- Payment card numbers, card security codes, and financial data unnecessary for diagnostics.
- Emails, phone numbers, addresses, identification numbers, or other personal information.
- Request/response contents that may contain user data or business secrets.
- SQL bind parameters, connection strings, or configurations containing credentials.

Do not log raw request, principal, session, or exception message objects if they may contain the fields above. Nor should secrets be placed in baggage, span attributes, or metric attributes under the assumption they only appear in logs in one place; signals can be forwarded and stored across many systems.

If linking an event to an entity is needed, consider using a controlled internal reference code or a pseudonymized value per organizational policy. Hashing does not automatically make data anonymous: values from small or predictable domains can still be reversed.

## 6. Allowlisting Is Better Than Trying to Mask Everything

A safe approach is constructing log records from explicitly permitted fields rather than serializing an entire object and trying to strip sensitive fields afterward. Allowlisting makes business schema changes far less likely to accidentally expose new fields.

For example, select only safe fields from a command:

```java
logger.logRecordBuilder()
        .setSeverity(Severity.INFO)
        .setBody("Order accepted")
        .setAttribute(AttributeKey.stringKey("order.channel"), command.channel())
        .setAttribute(AttributeKey.stringKey("order.type"), command.type())
        .setAttribute(AttributeKey.stringKey("order.region"), command.region())
        .emit();
```

The example does not serialize the full `command`. Before adding a new field, confirm that it contains no personal data, tokens, or restricted business data. Where possible, define a dedicated logging DTO containing only approved fields.

## 7. Controlled Truncation and Normalization

Some non-sensitive values can still be overly long, such as error names from external libraries or messages returned by downstream systems. Bound length and normalize before attaching to a log record.

```java
static String boundedText(String value, int maxCodePoints) {
    if (value == null) {
        return "";
    }

    String normalized = value.replace('\r', ' ').replace('\n', ' ');
    int count = normalized.codePointCount(0, normalized.length());
    if (count <= maxCodePoints) {
        return normalized;
    }

    int end = normalized.offsetByCodePoints(0, maxCodePoints);
    return normalized.substring(0, end) + "…";
}
```

This helper limits by Unicode code points to avoid splitting a surrogate pair. It only handles length and line breaks; it does not detect or mask every type of secret. Redaction requires understanding data structure and sources and should not rely on a single catch-all regex.

Do not truncate stack traces to the point of losing the root cause. You can cap frame counts, keeping the exception type, sanitized message, and essential cause chain. If full stack traces are needed for investigation, define appropriate storage, access controls, and retention periods.

## 8. Redaction and Filtering in the Collector

Applications should strip disallowed data before creating records. The Collector can add a defensive layer to delete, hash, replace, or filter fields per policy. A pipeline may use:

- **Attributes processor** to insert, update, hash, or delete selected attributes.
- **Transform processor** to transform log body/attributes using OTTL rules.
- **Filter processor** to drop log records by condition.
- **Redaction processor** if supported by the Collector distribution in use, to enforce allowlists/blocklists or mask values by policy.
- **Memory limiter and batch processor** to control load and batching; they do not replace removing secrets from content.

Processor names, capabilities, and configuration syntax depend on Core/Contrib distributions and Collector version. Verify the component exists in your deployed binary before relying on it. Do not assume a processor is available simply because documentation for another distribution mentions it.

```mermaid
flowchart LR
    A[Application: allowlist and sanitize] --> B[OTLP receiver]
    B --> C[Memory limiter]
    C --> D[Redaction / Transform / Filter]
    D --> E[Batch]
    E --> F[Backend]
```

The Collector is an extra protective layer, not the sole place to handle sensitive data. If a secret has already been sent over the network to the Collector, the data has crossed a system boundary and may appear in diagnostic logs, queues, or retry buffers prior to redaction.

## 9. Payload Limits and Backpressure

A log record's size affects the total OTLP batch size. An oversized record can cause export requests to exceed receiver limits, increase memory buffering, or trigger retries. When a pipeline is congested, logs may be delayed or dropped per queue and exporter policies.

Control at each layer:

1. **Application**: bound Body, attribute count, and string lengths; avoid serializing large objects.
2. **SDK/exporter**: configure batch, queue, and timeouts per version, and check behavior when the queue is full.
3. **Collector receiver/processors**: set suitable limits, use memory limiter and batching per available resources.
4. **Backend**: understand ingest limits, event size limits, and retention.

Do not solve oversized records merely by raising payload limits across every tier. First identify which field creates the bulk and whether keeping it is genuinely necessary.

## 10. Log Limits Are Not the Same as Metric Cardinality Limits

Metrics suffer from cardinality issues because each combination of attributes can create a distinct time series. Logs do not create time series in the same way, yet high-variety attributes still increase storage, indexing, and query costs. For example, putting `user.email`, `request.id`, or full URLs on every log can build huge indexes and make queries more expensive.

For logs, prefer categorical fields with controlled value sets such as `payment.provider`, `error.type`, `http.request.method`. If a request identifier is needed to tie records together, consider trace/span IDs or an approved correlation ID instead of copying personal data.

## 11. Severity, Body, and Attributes Should Have Clear Roles

Severity indicates importance; Body describes the event; Attributes provide structured data for filtering and analysis. Do not use severity to encode business types, and do not cram all structured data into a single body string just to bypass attribute limits.

Example:

```java
logger.logRecordBuilder()
        .setSeverity(Severity.ERROR)
        .setBody("Payment authorization failed")
        .setAttribute(AttributeKey.stringKey("payment.provider"), "acme-pay")
        .setAttribute(AttributeKey.stringKey("error.type"), "GatewayTimeout")
        .setAttribute(AttributeKey.longKey("retry.attempt"), 2L)
        .emit();
```

Sensitive information should not appear in Body, Attributes, or exception messages. If the record is linked to a current trace, trace ID and span ID allow pivoting from the log to the trace to inspect technical details already instrumented there.

## 12. Resource Attributes Should Be Minimal and Stable

Resource attributes are attached to many records from the same source. Only set stable service or environment identifiers, such as `service.name`, `service.version`, `deployment.environment.name`, and standardized runtime attributes.

Do not place `user.id`, `request.id`, email, or details of a specific transaction into Resource. Doing so can attach an improperly scoped value to every log from the same process or generate excessive Resource variants. Per-event metadata belongs in LogRecord attributes if truly needed and permitted.

## 13. Access Control and Retention Are Also Part of Log Protection

Even when logs have been sanitized, data can still reveal system architecture, internal errors, or user activity. Control:

- Access permissions by role and job function.
- Encryption in transit and at rest per platform policy.
- Retention aligned with investigation needs and data governance requirements.
- Access and data export auditing if required by the system.
- Separating production, staging, and development environments when data sensitivity differs.
- Incident response procedures when secrets or personal data are accidentally logged.

If a credential is logged, deleting the record from the backend is not enough. Consider rotating/revoking the credential and handling copies in queues, archives, exports, and downstream systems per organizational security procedures.

## 14. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Logging full request/response bodies | Large records that may contain sensitive data | Log only allowlisted fields and bounded summaries |
| Configuring only attribute count limit | Body or stack traces can still grow huge | Set separate limits for body, exceptions, and payload |
| Assuming SDK limits protect every log path | Log files or agent pipelines may take different routes | Control at the source and in each pipeline |
| Redacting only at the Collector | Secrets already left the application before deletion | Sanitize before emitting; Collector is defense in depth |
| Using catch-all regex to mask secrets | Misses new formats or masks valid data | Use schemas/allowlists and per-field handling |
| Putting dynamic IDs on every attribute | Increases indexing and query cost | Keep only needed identifiers; use trace correlation |
| Using Resource for per-request data | Wrong scope and creates many Resource variants | Put event data in LogRecord attributes |
| Increasing batch/payload limits for bloated records | Increases memory usage and congestion risk | Shrink payloads at the source and measure real size |
| Treating hashing as complete anonymization | Small-domain data can be reversed | Use key-managed pseudonymization or drop the field |

## 15. Testing Limits and Redaction

Tests should verify both that valid data is retained and that disallowed data is removed:

1. Create log records with attribute counts below and above the limit.
2. Create attribute strings shorter and longer than the value-length limit.
3. Create a long Body and large stack trace to verify separate content policies.
4. Feed mock data such as `Authorization`, cookies, and test card numbers into inputs, and verify they do not appear in output records.
5. Test Collector transform/redaction with test records and confirm stripped fields are absent in OTLP output.
6. Test large batches, full queues, export timeouts, and memory pressure.
7. Verify `dropped_attributes_count` or corresponding diagnostics when the SDK drops attributes due to limits, if provided by the SDK.
8. Verify access permissions and retention in the backend per deployment policy.

Do not use real production credentials to test redaction. Use structurally similar mock data and verify application log paths, `filelog`, agents, and the Collector if the system has multiple sources.

## Implementation Checklist

- [ ] Log only fields necessary to answer a specific investigative question.
- [ ] Set an attribute count limit for log records.
- [ ] Set an appropriate attribute string value-length limit.
- [ ] Bound Body, stack traces, and total payload independently of attribute limits.
- [ ] Use allowlists/logging DTOs instead of serializing entire requests or entities.
- [ ] Do not log passwords, tokens, cookies, payment secrets, or unnecessary personal data.
- [ ] Sanitize in the application before sending; use Collector redaction/filtering as an additional layer.
- [ ] Keep Resource attributes stable and properly service-scoped.
- [ ] Control attribute variety to reduce indexing cost.
- [ ] Configure batching, queues, timeouts, and memory limiter according to real load.
- [ ] Protect logs with access control, encryption, retention, and auditing.
- [ ] Test limits, redaction, oversized payloads, and congested pipeline scenarios.

Log record limits control size and cost, while data minimization protects information before it leaves the application. Choose fields intentionally, bound both attributes and Body, sanitize data at the source, and use the Collector as an extra layer of protection. This approach keeps OpenTelemetry logs rich enough for diagnostics while remaining stable, cost-effective, and safe in Java/Spring Boot systems.
