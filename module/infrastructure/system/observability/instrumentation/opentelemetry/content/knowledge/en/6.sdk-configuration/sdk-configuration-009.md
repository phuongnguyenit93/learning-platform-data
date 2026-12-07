# Limiting Span, Log, and Attribute Data

OpenTelemetry collects data from many libraries and layers inside a Java/Spring Boot application. A single request can produce multiple spans; each span can carry dozens of attributes, events, and links. Logs can carry exceptions, stack traces, and metadata; metrics can generate many time series when attributes have too many distinct values. Without limits, telemetry can consume excessive memory, increase bandwidth, inflate backend storage costs, and slow down queries.

The OpenTelemetry SDK provides limits to control the size of each record and the number of attributes. Proper configuration retains diagnostic data while curbing excessive payload growth. Distinguish record limits from sampling, batching, and Collector or backend ingestion limits: each mechanism controls a different part of the telemetry pipeline.

## 1. Why Limit Telemetry Data?

A span can include HTTP, database, messaging, exception, and business attributes. If an application puts full headers, SQL queries, payloads, or full URLs into spans, data size grows rapidly. A request fanning out across multiple services generates even more spans, multiplying total telemetry volume by call count.

Logs can also become huge. An exception with a long stack trace, a message body, or a serialized object can create a log record far larger than needed for investigation. If log attributes contain unique request IDs, user IDs, or full URLs, the backend may have to index a massive number of attribute values.

Limiting data serves three goals:

- **Size control:** prevent a single span or log record from holding too many attributes or overly long values.
- **Sub-structure control:** cap the number of events and links within a span.
- **Cardinality control:** bound the number of distinct attribute combinations on metrics to avoid creating too many time series.

Limits must be chosen based on diagnostic needs. Setting them too low may drop error details or span relationships. Setting them too high forces the SDK and backend to process unnecessary data.

## 2. Distinguishing Limit Types

| Mechanism | What It Controls | Example |
|---|---|---|
| Attribute count limit | Number of attributes on a span or log record | Keep at most 64 attributes per span |
| Attribute value length limit | Length of string attribute values | Truncate strings exceeding 1,024 characters per SDK limits |
| Span event limit | Number of events attached to a span | Keep at most 32 events |
| Span link limit | Number of links attached to a span | Keep at most 32 links |
| Event/link attribute limit | Number of attributes inside each event or link | Keep at most 16 attributes per event |
| Metric cardinality limit | Number of distinct attribute sets recorded for a metric stream | Cap how many series can be created |
| Batch/queue limit | Volume of data buffered awaiting export | Bound memory and queued items |
| Collector/backend limit | Request size, ingestion rate, or storage quota | Payload or rate limits per platform policy |

Attribute count limit differs from attribute value length limit. A span can have few attributes with very long values; conversely, a span can have hundreds of short attributes. Evaluate both dimensions.

SDK limits typically apply when records are created or processed inside the SDK. They do not replace HTTP/gRPC request size limits, exporter queue limits, or backend ingestion limits.

## 3. Limiting Span Attributes

Span attributes describe a specific operation, such as HTTP method, route, status code, database operation, or business category. These attributes support trace filtering and analysis.

Example span for a request:

~~~text
http.request.method = "POST"
http.route = "/orders"
http.response.status_code = 503
server.address = "orders.internal"
app.order.type = "express"
app.retry.count = 2
~~~

Key limits to consider:

- Maximum attributes per span.
- Maximum length of string attribute values.
- Maximum events attached to a span.
- Maximum links attached to a span.
- Maximum attributes inside each event.
- Maximum attributes inside each link.

When count limits are exceeded, excess attributes, events, or links may be dropped according to SDK rules. When length limits are exceeded, string values may be truncated. Exact behavior must be checked for your SDK and version; do not assume all backends truncate data identically.

### 3.1. Choosing Valuable Span Attributes

Prioritize attributes that answer operational questions:

- Which route or operation did the request traverse?
- Which component returned an error?
- Which database or messaging system was called?
- What was the error type or business status?
- Which service version or dependency was involved?

Avoid low-value or oversized values such as full HTTP headers, request bodies, response bodies, SQL statements with sensitive parameters, tokens, cookies, or serialized objects.

If business context is needed, select a small, stable set of fields. For example, use `app.order.type` instead of serializing the entire Order object. Never place emails, phone numbers, access tokens, or personal data in span attributes without explicit need and governance policies.

## 4. Configuring SpanLimits in the Java SDK

When initializing the SDK manually, configure limits via `SpanLimits` and attach them to `SdkTracerProvider`.

Example:

~~~java
SpanLimits spanLimits = SpanLimits.builder()
    .setMaxNumberOfAttributes(64)
    .setMaxAttributeValueLength(1024)
    .setMaxNumberOfEvents(32)
    .setMaxNumberOfLinks(32)
    .setMaxNumberOfAttributesPerEvent(16)
    .setMaxNumberOfAttributesPerLink(16)
    .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSpanLimits(spanLimits)
        .addSpanProcessor(
            BatchSpanProcessor.builder(spanExporter).build()
        )
        .build();
~~~

The numbers in this example are illustrative, not universal settings for every service. A system heavy on database and messaging spans may need different event/link limits than a simple HTTP service. Measure real payload sizes and check whether critical attributes are dropped before broad rollout.

When using the Java Agent or SDK auto-configuration, limits can be set via environment variables instead of building providers manually. Verify which variables are supported in your running agent/SDK version.

## 5. Limiting Events and Links

A span event records a point-in-time occurrence during a span's lifetime, such as an exception or a key processing milestone. A span link represents a relationship to another span that is not strictly parent-child, often useful for async processing, batching, or fan-in.

A span can accumulate many events if an application logs every loop iteration or every message in a batch. A span can also accumulate many links when aggregating multiple incoming messages or traces. Unbounded counts cause span size to grow rapidly.

Best practices:

- Create events only for diagnostically meaningful milestones; do not replace loop-level logging with span events.
- Do not put full message payloads into event attributes.
- Use links to express trace relationships where the processing model fits, but avoid creating links for unnecessary items.
- Set event/link limits based on load and test large-batch scenarios.
- Document clearly that some events/links may be dropped when limits are exceeded.

Exception events should preserve enough context for diagnosis, yet stack traces and messages can hold sensitive or lengthy data. Filter data before recording and consider attribute value length limits.

## 6. Limiting Log Record Data

An OpenTelemetry log record can include timestamp, severity, body, attributes, and context such as trace ID and span ID. Log attributes help filter logs by service, operation, or error type; the body usually holds the main message.

Example:

~~~text
Timestamp: 2026-12-05T10:15:30Z
Severity: ERROR
Body: "Payment authorization failed"
Attributes:
  payment.provider = "gateway-a"
  payment.failure.code = "TIMEOUT"
  retry.count = 2
TraceId: "..."
SpanId: "..."
~~~

Distinguish two parts:

- **Attributes:** structured metadata, suited for filtering or grouping logs.
- **Body:** the primary log content, which can be a string or structured value.

Limiting log record attribute count and value length does not automatically limit all content in the body. If the body holds long stack traces or large payloads, control them at the logging framework/appender, log generation policy, or Collector/backend layer. Do not assume `LogRecordLimits` automatically strips secrets or caps the entire body.

### 6.1. Configuring LogRecordLimits

On OpenTelemetry Java SDK versions supporting `LogRecordLimits`, you can configure log attribute count and length limits when building `SdkLoggerProvider`:

~~~java
LogRecordLimits logLimits = LogRecordLimits.builder()
    .setMaxNumberOfAttributes(64)
    .setMaxAttributeValueLength(1024)
    .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .setLogRecordLimits(logLimits)
        .addLogRecordProcessor(logRecordProcessor)
        .build();
~~~

Logs APIs and method names may vary across SDK versions. Use the exact artifacts and versions deployed; if using the Java Agent or a starter, check its log-limit configuration options before adding a manual `LoggerProvider`.

### 6.2. Keeping Context Without Bloating Logs

Trace ID and span ID link logs to traces. They carry high diagnostic value and have fixed size. Preserve these context fields whenever logs are emitted inside an active span.

Do not dump all request headers or business objects into log attributes just to aid search. Instead, pick a controlled set of fields such as `http.route`, `error.type`, `payment.failure.code`, or `app.operation`. Those fields normalize cleanly and avoid the cardinality of per-request unique values.

## 7. Attribute Count and Value Length Limits

Attribute count limit bounds the number of key-value pairs. Attribute value length limit bounds value length, primarily for strings. Both limits should be tuned for their specific purposes.

For example, a span might have:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
app.customer.note = "<a very long text string>"
app.debug.payload = "<full request body>"
~~~

If the count limit is 64, attributes beyond the threshold may not be retained. If the string length limit is 1,024, overly long values may be truncated according to SDK rules. Truncating strings is not equivalent to masking sensitive data: the beginning of a token or personal data can remain intact.

Design attributes before setting limits:

1. Identify mandatory attributes needed for diagnostics.
2. Name them following semantic conventions where standard names exist.
3. Choose appropriate data types; avoid serializing large objects into strings.
4. Bound values that can grow unboundedly.
5. Strip or mask sensitive data before creating telemetry.
6. Verify critical attributes remain present after limits are applied.

## 8. Environment Variables for Configuring Limits

When using the Java Agent or SDK auto-configuration, many limits can be configured via environment variables. The table below lists common names from OpenTelemetry SDK configuration; verify exact support in your agent/SDK version:

| Environment Variable | Meaning |
|---|---|
| `OTEL_ATTRIBUTE_COUNT_LIMIT` | General attribute count limit across applicable data types |
| `OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT` | General string attribute value length limit |
| `OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT` | Attribute count limit per span |
| `OTEL_SPAN_EVENT_COUNT_LIMIT` | Event count limit per span |
| `OTEL_SPAN_LINK_COUNT_LIMIT` | Link count limit per span |
| `OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT` | Attribute count limit per event |
| `OTEL_LINK_ATTRIBUTE_COUNT_LIMIT` | Attribute count limit per link |
| `OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT` | Attribute count limit per log record |
| `OTEL_LOGRECORD_ATTRIBUTE_VALUE_LENGTH_LIMIT` | String attribute value length limit per log record |
| `OTEL_CARDINALITY_LIMIT` | Metric cardinality limit if supported by SDK and version |

Signal-specific limits generally override global limits for their scope. If no signal-specific value is set, the SDK may use the global value or spec default. Do not assume every variable is supported across all Java Agent, starter, or SDK releases; check docs for your exact version.

Example configuration for a Spring Boot service:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_ATTRIBUTE_COUNT_LIMIT=64
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
OTEL_SPAN_EVENT_COUNT_LIMIT=32
OTEL_SPAN_LINK_COUNT_LIMIT=32
OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT=16
OTEL_LINK_ATTRIBUTE_COUNT_LIMIT=16
OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT=64
OTEL_LOGRECORD_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
OTEL_CARDINALITY_LIMIT=1000

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

The values here merely illustrate configuration syntax. Before production rollout, confirm your Java Agent version supports each variable and test the impact on actual traces, logs, and metrics.

## 9. Cardinality of Metric Attributes

Metrics differ from traces and logs in how data is aggregated. Each unique attribute combination on a metric can create a separate time series. If an `http.server.request.duration` histogram or request counter includes `user.id`, `request.id`, or full URLs, the number of time series can explode rapidly.

Example:

| Attribute | Expected Cardinality | Recommendation |
|---|---|---|
| `service.name` | Low | Use to group by service |
| `http.request.method` | Low | Use following conventions |
| `http.route` | Low to medium if routes are normalized | Use route templates, not full URLs |
| `http.response.status_code` | Bounded | Useful for error analysis |
| `user.id` | Very high | Do not use as a metric dimension |
| `request.id` | Nearly unique per request | Do not use as a metric dimension |
| `url.full` | Potentially very high | Avoid directly as a dimension |

A metric cardinality limit may cause the SDK to aggregate measurements past the threshold into an overflow bucket or apply implementation-specific capping behavior. This protects memory at the cost of losing breakdown fidelity on attributes beyond the cap. Inspect overflow behavior and cardinality-limit indicators in your SDK.

For traces and logs, high-value-variety attributes can still be useful for investigation if controlled and protected. For metrics, choose dimensions with bounded value sets that make sense for aggregation.

## 10. How SDK Limits Differ from Sampling and Batching

Three mechanisms are frequently confused:

- **Sampling:** decides which traces or spans are kept for processing and export. Sampling controls how much telemetry is selected.
- **Record limits:** cap the number of attributes, events, links, or value lengths inside an already created record. Record limits control the size of individual records.
- **Batching and queues:** group data and buffer it awaiting export. They control how data is transmitted and how much sits in memory temporarily.

For instance, a sampler might keep 10% of traces, yet each kept span can still be oversized without record limits. Conversely, capping a span at 64 attributes does not reduce the number of traces created. A batch processor can bundle many small spans into one request, but it does not strip excess attributes inside spans.

The Collector and backend also impose their own limits such as request body size, rate limits, memory limits, retention, and ingestion quotas. Good SDK limits still need to be paired with monitoring and limits downstream.

## 11. Strategy for Choosing Limit Values

Do not pick the same numbers for every application. Base limits on actual data and diagnostic needs:

1. **List mandatory fields:** identify the attributes, events, and links needed to investigate errors, latency, and dependencies.
2. **Measure current data:** observe span/log sizes, attribute counts, string lengths, and metric cardinality.
3. **Set initial thresholds:** pick limits high enough to retain vital fields and low enough to curb bloat.
4. **Test for dropped fields:** run representative requests including errors, batches, fan-out, and long exceptions.
5. **Compare before and after:** verify trace searchability, log correlation, metric breakdowns, and ingestion cost.
6. **Tune per signal:** traces, logs, and metrics have different requirements; avoid forcing one limit across all if inappropriate.
7. **Monitor post-deployment:** watch exporter errors, SDK warnings, Collector receiver/exporter metrics, and backend ingestion.

A payment service may need to keep exception events and certain provider attributes for error diagnosis. An image-processing service may need strict control over log bodies or large metadata. An API gateway may need routes and status codes without full headers.

## 12. Security and Filtering Data Before Applying Limits

Size limits are not a protection mechanism for sensitive data. A 2,000-character access token truncated to 1,024 characters is still a secret. Likewise, capping attribute counts does not guarantee the dropped attributes are the sensitive ones.

Apply these measures:

- Never generate telemetry containing passwords, access tokens, cookies, or private keys.
- Allowlist required headers instead of collecting all request headers.
- Normalize URLs to route templates to strip query strings and dynamic IDs.
- Mask or remove personal data before creating spans/log records.
- Never serialize entire request/response objects into attributes.
- Control exception message logging if messages can include sensitive inputs.
- Use Collector processors or backend policies for defense-in-depth filtering before storage.

Filtering as early as possible reduces the risk of sensitive data traversing networks and queues. The Collector serves as an additional safety layer, not the sole component responsible for stripping secrets once the application emits them.

## 13. Example: Checking a Request After Configuring Limits

Suppose a request creates a span with 90 attributes, 40 events, and one attribute with a very long string. The SDK is configured with:

- Max 64 span attributes.
- Max 32 events.
- Max 1,024 characters for string attribute values.
- Max 16 attributes per event.

After running the request, the team inspects the trace in the backend and verifies:

1. Essential attributes like route, method, status code, and service identity remain present.
2. Event count does not exceed the configured cap.
3. Long values were handled according to SDK behavior.
4. No tokens or personal data remain in the retained attributes.
5. Related log records retain trace ID and span ID.
6. Metrics do not create dimensions keyed by request ID or user ID.
7. The Collector reports no errors from oversized request payloads or ingestion limits.

If an essential field is missing, adjust instrumentation or limits. Avoid blindly raising every cap; first determine which fields are truly required for diagnosis.

## 14. Telemetry Limits Configuration Checklist

- [ ] Identified essential span attributes required for diagnostics.
- [ ] Set a span attribute count limit.
- [ ] Set an appropriate attribute value length limit.
- [ ] Capped the number of events and links per span.
- [ ] Capped attributes inside events and links.
- [ ] Controlled log record attribute count and value length.
- [ ] Defined separate policies for large log bodies and stack traces in the logging pipeline.
- [ ] Restricted metric dimensions to value sets with controlled cardinality.
- [ ] Distinguished record limits from sampling, batching, and queues.
- [ ] Filtered secrets and personal data prior to export; truncation is not treated as redaction.
- [ ] Verified environment variables and config APIs against the deployed SDK/agent version.
- [ ] Tested traces, logs, and metrics after applying limits.

## 15. Conclusion

Span, log, and attribute limits help the OpenTelemetry SDK bound telemetry size and protect application resources. Span limits manage attribute counts, value lengths, events, and links; log record limits govern structured log metadata; metric cardinality limits cap attribute combinations creating time series.

In Java/Spring Boot, limits can be set via SDK builders when managing providers directly or via environment variables where supported by the Java Agent/auto-configuration. Limit values should be grounded in real data, tested per signal, and combined with sampling, batching, Collector, and backend controls. Above all, size limits do not replace filtering secrets and personal data before telemetry leaves the application.
