# Reducing Redundant Attributes, Oversized Values, and High-Cardinality Operation Names

A useful trace needs enough context to explain which services a request traversed, which span was slow, and where errors occurred. However, recording every header, payload, identifier, and query body on every span inflates telemetry size, consuming memory, bandwidth, and storage capacity. If operation names also embed IDs or dynamic values, Jaeger may have to handle a massive set of distinct operation names, making search and analysis harder.

With Jaeger v2, data must be controlled right where spans are created, with OpenTelemetry Collector processors applied as an additional safety layer before writing traces. This article explains how to identify redundant attributes, bound large values, normalize operation names, and measure the impact after changes.

## Objectives

After completing this lesson, you will be able to:

- Distinguish attribute count, value size, and cardinality.
- Identify redundant, sensitive, or low-diagnostic-value attributes.
- Normalize span names using stable routes or RPC methods.
- Limit attribute counts and lengths from both the SDK and Collector.
- Use the attributes processor and transform processor to clean traces before storage.
- Measure the effect of data reduction on bandwidth, memory, storage, and queryability.

## 1. Three Problems to Control

Three concepts are often lumped together, yet they have distinct causes and fixes.

| Concept | Meaning | Example | Impact |
|---|---|---|---|
| Attribute count | Number of key-value pairs attached to a span | A span has 120 attributes, many repeated from custom instrumentation | Increases span size and processing cost |
| Value size | Byte count or length of each attribute value | An attribute holds an entire request body or a long SQL statement | Increases payloads, memory, bandwidth, and storage usage |
| Cardinality | Number of distinct values for a field across a dataset | Operation name contains a UUID or URL with user ID | Increases distinct values to store/index or operations to manage, depending on backend |

For instance, a `request.id` attribute may only take a few dozen bytes per span yet differ on nearly every request—this is high cardinality. Conversely, a `request.body` attribute may always use the same key yet hold many kilobytes of data—this is a size problem. A span carrying multiple copies of `service.name`, `deployment.environment.name`, and HTTP attributes already added by auto-instrumentation is a redundancy problem.

All three dimensions must be evaluated. Cutting attribute count alone does not guarantee lower cardinality; capping length does not remove dynamic values; renaming operations alone does not fix oversized payloads.

## 2. Why Redundant Data Degrades Performance

Every span is serialized, sent over the network, decoded, processed through pipelines, written to storage, and read back during queries. As average span size grows, the same request rate produces far more bytes of telemetry.

Illustrative example: if a system ingests 10,000 spans per second at an average size of 2 KB, span payloads alone approach 20 MB/s before protocol, batching, retry, and replication overhead. If average size grows to 20 KB, data volume can jump to roughly 200 MB/s. This is a rough estimate to illustrate size impact, not a precise capacity forecast for a specific backend.

Oversized data and excessive unique values can cause:

- Applications spending extra CPU and memory creating, holding, serializing, and exporting spans.
- Higher OTLP bandwidth consumption; Collector queues and batches holding more data.
- Collectors hitting memory limits, filling queues, or dropping telemetry when storage slows down.
- Storage needing extra space for raw data and index structures. In backends indexing certain fields, many unique values increase term counts and query cost.
- Jaeger's service/operation lists becoming unwieldy when operation names fragment into thousands of variants.
- Operators struggling to compare latency across a stable group of operations.

Index impact depends on the backend and storage configuration. Not every span attribute is indexed identically across every backend. Still, large payloads increase transport and storage costs, and high-cardinality fields hinder analysis, filtering, and operation catalog management.

## 3. Building an Attribute Policy

An attribute should only be kept if it helps answer a concrete operational, security, or business question. Before adding a new attribute, clarify who will use it, whether it is for filtering or just reading, whether its value space is bounded, and whether it carries sensitive data.

### 3.1. Keep Stable, Meaningful Attributes

The following attributes are generally valuable when emitted per semantic conventions:

| Group | Examples | Reason to keep |
|---|---|---|
| Service identity | `service.name`, `service.namespace`, `service.version` | Distinguish workloads and deployment versions |
| Environment | `deployment.environment.name` | Compare traces across dev, staging, and production |
| HTTP | `http.request.method`, `http.route`, `http.response.status_code` | Analyze requests by method, route, and outcome |
| RPC | `rpc.system`, `rpc.service`, `rpc.method`, `rpc.grpc.status_code` | Identify RPC methods and errors |
| Database | `db.system.name`, `db.operation.name` | Identify database engine and operation type |
| Messaging | `messaging.system`, `messaging.operation.type`, `messaging.destination.name` | Analyze message send/receive flows |

Attribute names must follow the semantic conventions of the instrumentation version in use. Do not invent custom keys with different meanings for the same concept when a standard attribute already exists.

### 3.2. Remove Duplicates and Low-Value Attributes

Fields like `service.name`, `service.version`, `host.name`, or Kubernetes metadata are usually recorded at the resource level. There is no need to copy them onto every span via custom instrumentation unless specifically required. Jaeger and the Collector can use resource attributes to describe the trace source.

Watch for these cases:

- The same value appears on both resource and span attributes for no reason.
- Two differently named keys carry identical information, such as `http.method` and `http.request.method`.
- Temporary debug attributes remain active in production.
- Default or empty values are logged repeatedly without aiding investigations.
- Headers or metadata repeat data already captured in a standard field.

Do not blindly delete every attribute that looks duplicated. Some resource fields describe the service, while span fields describe a specific request or operation. Compare semantics before removing them.

### 3.3. Remove or Protect Sensitive Data

Do not place passwords, tokens, cookies, authorization headers, private keys, or unnecessary personal data into spans. Traces may be retained longer than application logs and accessed by multiple teams via the Query API.

If a request must be linked to another system, prefer non-sensitive reference IDs with controlled access. Hashing an identifier can still permit activity correlation or reversal if the value space is small; do not treat hashing as absolute anonymization.

## 4. Shrinking Oversized Values

Values that commonly bloat spans include:

- Request/response bodies or message payloads.
- Full URLs with long query strings.
- HTTP headers, cookies, or RPC metadata.
- Full SQL queries with literals, large parameter lists, or embedded data.
- Overly long exception messages and stack traces.
- GraphQL queries, JSON documents, or file contents.
- Lists of IDs, batch items, or large array attributes.

Instead of storing raw payloads, store a diagnostic summary:

| Original data | Suitable replacement |
|---|---|
| Multi-KB request body | Content type, size, operation type, and result code |
| URL with tokens or long query filters | URL route or route template; drop unnecessary query parameters |
| SQL with literals and parameters | Operation type, table name if policy permits, query ID, or normalized summary |
| Exception message containing payload | Exception type, error code, and sanitized message |
| Large message body | Message type, size, destination, and non-sensitive correlation ID |
| List of thousands of elements | Total element count, summary stats, and reference ID to payload store |

If full details are needed for investigation, consider storing them in a logging system or data store with appropriate access controls and retention. Traces should carry link IDs or essential breadcrumbs, not duplicate entire payloads onto every span.

### 4.1. Limiting Length and Count at the SDK

Cap data as early as possible because anything dropped at the SDK avoids serialization and network transmission. OpenTelemetry SDKs generally offer limits on attribute count, value length, event count, and link count. These can be configured via SDK APIs or standard environment variables supported by that SDK, such as:

    OTEL_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
    OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_SPAN_EVENT_COUNT_LIMIT=32
    OTEL_SPAN_LINK_COUNT_LIMIT=32

These numbers are only starting examples, not optimal values for every application. Check the SDK version and language to confirm which variables are supported and the precedence between general limits and span-specific limits. Some SDKs may drop attributes when limits are exceeded; verify exact behavior rather than assuming all values are truncated.

Count limits do not replace an attribute selection policy. If the SDK retains the first 64 fields and those fields are all huge payloads or sensitive data, the span still fails requirements.

### 4.2. Truncating or Deleting at the Collector

The OpenTelemetry Collector can sanitize traces at a gateway before exporting to Jaeger storage. The example below deletes query strings and certain sensitive headers, then truncates overly long string attribute values:

    processors:
      attributes/minimize:
        actions:
          - key: url.query
            action: delete
          - key: http.request.header.authorization
            action: delete
          - key: http.request.header.cookie
            action: delete
      transform/bound-values:
        error_mode: ignore
        trace_statements:
          - context: span
            statements:
              - truncate_all(attributes, 1024)
      batch: {}

    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [attributes/minimize, transform/bound-values, batch]
          exporters: [jaeger_storage_exporter]

This is an illustrative processor snippet to merge into an existing Jaeger v2 configuration. Your Jaeger v2 image must include the corresponding attributes and transform processors; check the component list for your exact image version before declaring them. If a component is absent from the binary, the Collector fails startup validation.

Pipeline ordering matters: delete unneeded fields first, bound remaining values, then batch and export. Do not use truncation as a substitute for deleting tokens or secrets; a truncated value can still expose a sensitive prefix. For fields that must be removed entirely, use the `delete` action.

Processors only act after the Collector has received the payload. If large data causes pressure directly in the application or on the wire, trim it at the SDK or instrumentation before export.

## 5. Normalizing Operation Names and Avoiding High Cardinality

In Jaeger, operation names let operators group and search spans by service activity. Operation names should describe the action type and have a finite, stable value set over time.

High-cardinality names usually come from embedding dynamic data into the span name:

| Name to avoid | Problem | More stable name |
|---|---|---|
| `GET /users/58291` | ID changes per request | `GET /users/{userId}` |
| `GET /orders/7f2a...` | UUID creates a distinct name per order | `GET /orders/{orderId}` |
| `SELECT * FROM orders WHERE id=58291` | Literals vary names by data | `SELECT orders by id` |
| `process-message-<messageId>` | Each message creates a new operation | `process-message` |
| `/search?q=keyword` | Query strings create many variants | `GET /search` |
| `handle-customer-alice@example.com` | Name contains personal identifier | `handle-customer` |

For HTTP server spans, prefer names built from method and route template, such as `GET /users/{userId}`. Framework instrumentation usually knows the route template once the router matches the request. Use that route info instead of assembling names from raw URL paths.

For RPC, use stable service and method names, such as `inventory.v1.InventoryService/GetItem`. For consumers, use an operation name based on message type or handler, such as `process-order-event`, without appending message IDs or customer IDs to the span name.

Do not collapse all spans into one generic name. Operation names still need to distinguish meaningful actions like `GET /orders/{orderId}`, `POST /orders`, and `DELETE /orders/{orderId}`. The goal is removing dynamic parts without losing semantic meaning.

### 5.1. Normalizing at Instrumentation

This is the best place to set span names because the application knows the route, RPC method, and task type. Hypothetical example where an HTTP framework exposes a route template:

    span = current_span()
    span.update_name("GET /users/{userId}")
    span.set_attribute("http.request.method", "GET")
    span.set_attribute("http.route", "/users/{userId}")

Exact APIs differ across languages and frameworks. In practice, enable appropriate auto-instrumentation and confirm span names are generated from route templates. If the framework already names spans properly, do not create extra custom spans just to rename them.

For client spans, avoid using full URLs with query strings as operation names. Use the HTTP method with a route template if the client knows a stable route; otherwise keep the name based on HTTP method and client operation type, letting standard attributes describe the destination as needed.

### 5.2. Do Not Move IDs into Replacement Attributes

Normalizing operation names while still writing IDs across many span attributes can preserve both cardinality costs and data exposure risks. Ask whether operators genuinely need to filter by that ID in Jaeger or just locate a specific trace.

If you need to correlate with a request or entity, use trace ID, span ID, or a correlation ID in an appropriate system. Unique IDs usually already have dedicated correlation mechanisms; there is no need to repeat them on every span. If a reference code must still be stored, control access, retention, and backend indexing/querying.

## 6. Combining Policies Across the SDK and Jaeger v2 Collector

A solid policy operates in layers:

1. **Instrumentation:** set stable operation names, avoid attaching payloads or sensitive IDs, and follow semantic conventions.
2. **SDK:** cap attribute counts, value lengths, events, and links; trim data before serialization.
3. **Collector gateway:** strip disallowed keys, truncate oversized values, and apply supplemental normalization rules.
4. **Jaeger storage:** configure retention and indexing per backend; avoid storing fields unneeded for investigations.
5. **Query and observability:** monitor span size, operation count, ingest rate, and export errors after each change.

Not every policy belongs in the Collector. The Collector cannot know route or payload semantics as completely as the application. Operation names should be normalized at the source; the Collector serves as a safety net for general data rules.

When deploying Jaeger v2 via the OpenTelemetry Operator, processors live inside Jaeger's OpenTelemetry Collector configuration. Edit the `OpenTelemetryCollector` custom resource as the configuration source of truth, then let the Operator reconcile workloads. Avoid editing Operator-managed Deployments directly because subsequent reconciliations may overwrite changes.

## 7. Measuring Before and After Optimization

Do not rely merely on a feeling that the Jaeger UI loads faster. Gather baseline metrics before changing anything, apply a small set of rules, and compare under identical traffic and time conditions.

| Metric | What to observe | Meaning |
|---|---|---|
| Average and high-percentile span size | Bytes/span at exporter or pipeline telemetry | Measures payload reduction effectiveness |
| Spans per second | Ingest rate | Confirms comparable input load when comparing |
| OTLP bandwidth | Bytes sent/received over time | Evaluates transport cost |
| Collector memory and CPU | Utilization and trends under load | Shows reduced processing pressure |
| Queues and dropped spans | Queue utilization, send failures, dropped spans | Ensures optimization does not drop data |
| Storage write throughput | Write speed, latency, and backend errors | Evaluates storage impact |
| Operations per service | Operation list and growth rate of new names | Detects dynamic operation names |
| Query latency | Time to search traces and fetch operation lists | Evaluates investigative experience |

Span size may not be exported as a default metric in every Collector or Jaeger build. If needed, measure at the SDK/exporter or via internal pipeline telemetry. Do not invent new metrics labeled with request ID, user ID, or dynamic operation names, as that merely shifts the cardinality problem into the metrics system.

A simple calculation to evaluate payload reduction:

    reduction_percent = (before_bytes - after_bytes) / before_bytes * 100

For example, if average payload drops from 8 KB to 3 KB, the reduction is 62.5%. Keep measurement methods, traffic profiles, and span counts consistent for valid comparisons.

## 8. Optimization Workflow in Production Environments

Proceed step by step so you know which policy drove each change:

1. Pick a high-traffic service or one generating many operation names.
2. Collect a representative trace sample; profile attribute counts, long values, and operation names.
3. Classify fields into mandatory, useful, redundant, sensitive, and disallowed.
4. Normalize span names from route templates or RPC methods.
5. Remove custom attributes duplicating resource attributes or semantic conventions.
6. Bound attribute lengths and counts at the SDK.
7. Add Collector processors to clean up remaining fields.
8. Roll out a trial to one service or workload group.
9. Verify traces still retain enough context to analyze latency, errors, service graphs, and dependencies.
10. Compare payload size, CPU, memory, queues, storage, and query latency before/after.
11. Expand policies to other services and codify rules in instrumentation guidelines.

During changes, preserve critical diagnostic fields like status code, error type, route, service version, and database operation. Cutting too aggressively shrinks traces at the cost of making root-cause analysis impossible.

## 9. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector uses heavy memory despite flat span count | Large attribute values or events, queues holding heavy payloads | Inspect span size, event counts, queues, and batches |
| Sudden spike in OTLP bandwidth | Instrumentation added request bodies, headers, or custom payloads | Compare new keys, value sizes, and SDK version changes |
| Jaeger displays too many operations | Span names embed IDs, dynamic URL paths, or query strings | Sample operation names and inspect route templates |
| Operation search behaves inconsistently | Same action named across multiple formats | Normalize names in instrumentation and check frameworks |
| Processor fails to drop attributes | Wrong key, wrong context, or component missing from image | Inspect config, component availability, and Collector logs |
| Traces lose needed attributes after tuning | SDK/Collector limits too low or processor deleted wrong key | Compare traces before/after and review allowlists |
| Traces still contain tokens after truncation | Processor truncated instead of deleting sensitive fields | Use `delete` at source or Collector, rotate exposed credentials |
| Storage keeps growing rapidly despite smaller payloads | Higher ingest rate or retention, multiple replicas writing, costly backend indices | Compare span counts, retention, storage writes, and indices over same period |
| Operation list still shows old names | Storage still holds pre-change data | Verify new traces use normalized names; old data ages out with retention |

When a processor does not run, inspect configuration and pipeline logs before tuning storage. A custom resource might be accepted by the Operator, yet the Jaeger process still fails if the image lacks the processor or OTTL syntax mismatches the version.

## 10. Size and Cardinality Control Checklist

- [ ] Span names are built from route templates, RPC methods, or stable action names.
- [ ] Operation names contain no IDs, UUIDs, emails, query strings, or user data.
- [ ] Resource attributes are not needlessly copied onto every span.
- [ ] Attributes conform to OpenTelemetry semantic conventions.
- [ ] Request/response bodies, tokens, cookies, and unneeded SQL literals are excluded.
- [ ] Attribute count, value length, event, and link limits are set at the SDK.
- [ ] The Collector deletes redundant keys and truncates oversized values per policy.
- [ ] Declared processors exist in the chosen Jaeger v2 image.
- [ ] Policies retain status, error type, route, and details needed for investigations.
- [ ] Payload size, CPU, memory, queues, storage, and query latency have been compared.
- [ ] No new high-cardinality metrics labels are created to replace span attributes.
- [ ] An instrumentation review process is in place when onboarding services or SDK upgrades.

## References

- [OpenTelemetry - General SDK Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/general/) — limiting attribute counts and lengths at the SDK.
- [OpenTelemetry - Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/) — standard names and semantics for resources, spans, and attributes.
- [OpenTelemetry - Collector Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor) — transforming attributes with OTTL and `truncate_all`.
- [OpenTelemetry - Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor) — inserting, updating, hashing, and deleting span attributes.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — configuring Jaeger v2 via the OpenTelemetry Collector model.
- [Jaeger - Storage](https://www.jaegertracing.io/docs/2.23/storage/) — trace storage backends and operational considerations.
