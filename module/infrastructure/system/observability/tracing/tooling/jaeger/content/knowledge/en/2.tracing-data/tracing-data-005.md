# Typed Attributes and How to Describe an Operation

In Jaeger, a trace shows which services a request traversed, while spans describe each specific operation along that journey. Attributes add structured context to a span: which protocol the operation used, which endpoint it called, how many records it processed, whether there was a cache hit, or what result was returned. When attributes have stable names and consistent data types, operators can read traces, filter anomalies, and compare behavior across services.

This article places attributes in the context of Jaeger v2: applications emit traces using the OpenTelemetry Protocol (OTLP), Jaeger ingests data via an OpenTelemetry Collector-based pipeline, then processes and forwards traces to a storage backend for querying in the Jaeger UI. The focus is on choosing the right location, name, and data type for attributes to describe an operation clearly and analytically in Kubernetes or distributed environments.

## 1. Where Do Attributes Live in Trace Data?

A trace typically consists of multiple spans connected by parent-child relationships or links. Each span represents an operation with a start time, end time, name, span kind, status, and execution context. Attributes are key-value pairs attached to parts of a trace to provide additional information.

In the OpenTelemetry data model, distinguish the following locations:

| Location | Purpose | Example |
|---|---|---|
| Resource attributes | Describe the entity emitting telemetry, usually a service or instance; shared across spans belonging to that resource | `service.name=checkout`, `service.version=2.8.1`, `deployment.environment.name=production` |
| Instrumentation scope attributes | Describe the instrumentation library or scope generating telemetry | Instrumentation library name and version |
| Span attributes | Describe the operation across the span's entire duration | `http.request.method=POST`, `http.response.status_code=201`, `app.order.item_count=3` |
| Event attributes | Describe an event occurring at a specific point in time within a span | `inventory.reserved` with attribute `app.inventory.reserved_items=3` |
| Link attributes | Add information about a link relationship between the current span and another span | Job type or source that generated the link |

Choosing the right location helps readers understand the data without guessing. `service.name` belongs on the resource because it identifies the service creating the spans. The HTTP method or item count belongs on the span because they describe a specific request. A retry or an inventory reservation happening mid-operation fits better on an event. Links represent relationships between traces or independent jobs, such as a batch processing span linking to multiple input tasks.

Do not use span attributes to replace fields that already have dedicated semantics in the trace model. The span name should describe the operation type with low cardinality, such as `POST /orders` or `SELECT orders`. Duration is computed from start and end times; success or error state is expressed via span status. Attributes supply details to explain that operation.

## 2. Attribute Data Types

Attributes are not always strings. OpenTelemetry defines data types so systems know whether a value is text, an integer, a floating-point number, or a boolean. When instrumentation sends data via OTLP, types are encoded in the wire data structure instead of being inferred from string content.

| Type | Value Form | When to Use | Example |
|---|---|---|---|
| String | Character string | Method names, routes, database engines, environments, currency codes | `http.request.method="POST"` |
| Boolean | True or false | Status flags with two clear possibilities | `app.cache.hit=true` |
| Integer | Whole number | HTTP status codes, retry counts, record counts, item counts | `http.response.status_code=201` |
| Double | Floating-point number | Measurements with fractional parts, such as ratios or app-measured durations | `app.queue.wait_ratio=0.75` |
| Array | List of values of the same type | Small, bounded lists of labels or feature flags | `app.feature.flags=["new-checkout","fraud-check"]` |

At the OTLP layer, the `AnyValue` type also has representations for bytes, arrays, and key-value lists. However, common OpenTelemetry SDK attribute APIs target scalar values and homogeneous arrays such as strings, booleans, integers, or floats. Therefore, when writing application instrumentation, prefer simple types consistently supported by SDKs. Do not rely on nested structures or special types unless you have verified that the SDK, Collector, and storage backend all preserve and display them as intended.

Data types must remain stable across spans and service versions. For example, if `http.response.status_code` is an integer in one service but sent as the string `"201"` in another, querying, transforming, and analyzing data can become unpredictable. Standardize types right where instrumentation creates the attributes.

For measurements with units, the key name should clarify the meaning and unit. For currency, integers in the smallest unit generally avoid floating-point rounding errors: you can record `app.payment.amount_minor=125000` along with `app.payment.currency="VND"` instead of using a float for monetary amounts. If using floats, clearly define the unit and required precision.

## 3. Naming and Choosing Values According to Semantic Conventions

OpenTelemetry Semantic Conventions provide standard attribute names for common domains such as HTTP, RPC, databases, messaging, runtimes, and service resources. Using standard names helps Jaeger display traces consistently and lets analysis tools share the same meaning across languages and frameworks.

Common examples:

| Attribute Key | Typical Type | Location | Meaning |
|---|---|---|---|
| `service.name` | String | Resource | Name of the service emitting spans |
| `service.namespace` | String | Resource | Logical group or namespace of the service |
| `service.version` | String | Resource | Running version |
| `deployment.environment.name` | String | Resource | Deployment environment |
| `http.request.method` | String | Span | HTTP method |
| `http.route` | String | Span | Normalized route template, e.g., `/orders/{orderId}` |
| `http.response.status_code` | Integer | Span | HTTP status code |
| `db.system.name` | String | Span | Database management system |
| `db.operation.name` | String | Span | Database operation name |

Custom attribute names should use your application or organization's own namespace, such as `app.order.item_count`, `app.payment.authorized`, or `checkout.validation.result`. This naming reduces the risk of colliding with standard attributes and clarifies data ownership. Before inventing a new key, check Semantic Conventions to avoid redefining an existing standard field.

Values must also be normalized. For HTTP, use `http.route` containing a route template like `/orders/{orderId}` rather than the actual path with each user's ID. If every request produces a different route value, data becomes hard to group and cardinality increases. For HTTP status, send the integer `201` rather than the string `"201"`. For booleans, send `true` or `false` rather than text variants such as `"yes"`, `"no"`, `"1"`, and `"0"`.

One key should represent one concept. Do not encode values into key names, such as creating `http.status.201` and `http.status.500`; use a single key `http.response.status_code` with the corresponding numeric value. This keeps the schema compact and enables grouping data by the same field.

## 4. Example: Describing an Order Creation Operation

Suppose the `checkout` service receives an order creation request. The resource describes the service identity and deployment environment:

```yaml
resource:
  service.name: checkout
  service.namespace: commerce
  service.version: "2.8.1"
  deployment.environment.name: production
```

This illustrates resource values attached to telemetry, not a Jaeger configuration file. Every span generated from this resource can be attributed to the `checkout` service and its running version.

The request-handling span can carry the following attributes:

| Key | Value | Type | Why It Is Useful |
|---|---:|---|---|
| `http.request.method` | `POST` | String | Identifies the request method |
| `http.route` | `/orders` | String | Groups requests by stable route |
| `http.response.status_code` | `201` | Integer | Distinguishes successful order creations from errors |
| `app.order.item_count` | `3` | Integer | Shows order size |
| `app.payment.authorized` | `true` | Boolean | Shows whether payment authorization succeeded |
| `app.payment.amount_minor` | `125000` | Integer | Records amount in minor currency units |
| `app.payment.currency` | `VND` | String | Identifies currency unit |

The example below uses the Go OpenTelemetry API. Assume the tracer provider is already initialized and exporting OTLP to Jaeger v2; provider setup is omitted to focus on creating attributes:

```go
ctx, span := tracer.Start(
    ctx,
    "POST /orders",
    trace.WithSpanKind(trace.SpanKindServer),
    trace.WithAttributes(
        attribute.String("http.request.method", "POST"),
        attribute.String("http.route", "/orders"),
        attribute.Int("app.order.item_count", 3),
        attribute.Bool("app.payment.authorized", true),
        attribute.Int64("app.payment.amount_minor", 125000),
        attribute.String("app.payment.currency", "VND"),
    ),
)
defer span.End()

// After handling the request and knowing the outcome:
statusCode := 201
span.SetAttributes(
    attribute.Int("http.response.status_code", statusCode),
)

// Event recording a specific milestone inside the operation.
span.AddEvent(
    "inventory.reserved",
    trace.WithAttributes(
        attribute.Int("app.inventory.reserved_items", 3),
    ),
)
```

Functions `attribute.String`, `attribute.Bool`, `attribute.Int`, and `attribute.Int64` specify types right at the instrumentation site. `SetAttributes` fits values only known after the operation runs, such as the response status code. `AddEvent` records an event with its own timestamp; event attributes describe that event rather than cluttering general span data.

In real applications, ensure `span.End()` is still called on errors, typically via `defer` as shown. If the operation fails, set the appropriate span status and record error details per OpenTelemetry conventions. Do not merely add a custom `error=true` attribute while ignoring span status, because trace analysis tools may rely on status to classify errors.

## 5. How Attributes Flow Through the Jaeger v2 Pipeline

Jaeger v2 uses an OpenTelemetry Collector-based architecture. A trace pipeline typically has a receiver ingesting OTLP, processors handling data, and an exporter sending traces to the storage backend. The Jaeger UI and query service read data from that backend. Which specific components are enabled depends on the deployed Jaeger v2 distribution and configuration.

```mermaid
flowchart LR
    A["Application<br/>OpenTelemetry SDK"] -->|"OTLP gRPC / HTTP"| B["OTLP receiver"]
    B --> C["Processors<br/>batch, filter, transform,<br/>sampling if configured"]
    C --> D["Storage exporter"]
    D --> E["Trace storage"]
    E --> F["Jaeger Query / UI"]
```

During instrumentation, the SDK creates attributes and packages them in OTLP. The receiver ingests spans along with their resource, scope, events, and links. Processors can add, modify, remove, or filter attributes; some pipelines also use attributes to decide whether to retain or drop traces. The exporter sends remaining data to the storage backend.

This has three operational consequences:

1. If an attribute is created with the wrong type in the SDK, downstream stages must deal with an inconsistent schema. Fix it at the source rather than forcing every processor to convert data.
2. If a processor renames, deletes, or filters attributes, that field may disappear from stored data. During investigation, inspect processor order and configuration in the pipeline.
3. When using attribute-based tail sampling, the sampling processor can only evaluate attributes already present when it runs. Placing attribute enrichment or normalization steps after tail sampling will not let sampling policies use those values.

With tail sampling, spans of the same trace must be consistently routed to the same decision point; the Collector must buffer data during the decision wait window and have sufficient resources for concurrent traces. If applications use head sampling in the SDK, traces dropped at the source will never reach Jaeger for tail sampling to retain later. Choose policies based on observability needs, system load, and storage capacity.

In Kubernetes, ensure the OTLP endpoint configured in applications points to the right Service or Collector, with protocol and port matching the enabled receiver. Resource attributes such as `service.name`, namespace, version, and environment distinguish workloads, pods, or versions when multiple service replicas send traces simultaneously. If deploying multiple Collectors, routing and sampling configs must align with how spans of a trace are distributed.

## 6. Reading and Querying Attributes in Jaeger

When opening a trace in the Jaeger UI, start from the span list and select the span representing the operation to analyze. Check the span name, duration, status, resource, and span attributes. Then open child spans to inspect downstream operations such as RPC calls, database queries, or message sends.

For example, when investigating a slow order creation request:

- Verify the resource has `service.name=checkout` and the expected `service.version`.
- Find the server span with `http.route=/orders`, then inspect duration and `http.response.status_code`.
- Open the payment or database call span to determine which step took the time.
- Compare `app.order.item_count`, cache status, and events to see if the request took a special processing branch.

The Jaeger UI can display attributes as tags or data fields attached to a span. Searchability, indexing, and value rendering depend on the storage backend and deployment configuration. Do not assume every attribute is indexed or that every backend supports identical queries. If an attribute appears in span details but cannot be used in search filters, verify backend query capabilities and index settings before concluding the Collector dropped data.

When comparing or filtering data, use the exact standard type and value. If `http.response.status_code` is sent as an integer, queries must follow how the backend handles numeric fields; do not switch to a string merely because the UI displays text-like values. Key names must also match exactly, including case and dots.

## 7. Cardinality Limits, Sensitive Data, and Cost

More detailed attributes do not automatically make traces more useful. Some keys generate vast numbers of distinct values, increasing storage volume, indexing pressure, and query difficulty. This is the cardinality problem.

Values such as request IDs, user IDs, emails, session IDs, IP addresses, or URLs containing identifiers can change on almost every request. Include them only when there is a clear investigative need, the backend can handle it, and retention/data policies allow it. Never put passwords, access tokens, cookies, API keys, sensitive payment details, or private request/response bodies into traces. Hashing a value does not automatically make it harmless; hashed values can still correlate activities or allow guessing original data.

Prefer attributes with bounded value domains and operational meaning: HTTP method, route template, operation type, status code, database engine name, service version, cache outcome, or record counts within a reasonable range. For identifying data needed in a specific investigation, consider sampling, access controls, retention duration, and backend query capabilities.

Some SDKs impose limits on the number or size of attributes on spans, events, and links. Processors or backends may also enforce their own limits. When adding fields, account for OTLP payload cost, Collector memory, storage capacity, and query performance. Record only data that helps answer operational questions.

## 8. Diagnosing Missing Attributes or Traces

When an expected attribute is missing, follow the data path in order:

1. **Check instrumentation:** confirm the code attached the attribute to the right resource, span, or event; verify the code branch actually ran and the value was set before the span ended.
2. **Check name and type:** compare exact keys, data types, and values across service versions. Pay special attention to numeric fields sent as strings or booleans sent as text.
3. **Check SDK limits:** verify attribute count and telemetry size limits; fields exceeding limits may be dropped.
4. **Check the OTLP receiver:** verify the application uses the right endpoint, protocol, port, and TLS or authentication configuration if enabled. Inspect Collector logs and metrics for ingestion errors.
5. **Check processors:** review processor order, filter conditions, delete or rename actions, transforms, and sampling policies. The attribute may have been altered or the span dropped before reaching the exporter.
6. **Check exporter and storage:** confirm the exporter is running, the backend is ready, and data is written successfully. Export failures can keep traces from appearing in queries.
7. **Check how you query:** locate the trace using basic fields first, then inspect attributes on the span. Consult storage backend documentation to verify whether that field is indexed and supports the desired query type.

If the entire trace disappears, check sampling, filters, receiver/exporter errors, and routing across Collectors. If the trace exists but an attribute is missing, prioritize checking where the attribute was attached, SDK limits, and processors. Separating these two scenarios narrows incidents faster.

## 9. Practical Rules

Before introducing a new attribute into instrumentation, answer these questions:

- Does the attribute describe the resource, the entire span, an event, or a link?
- Does a suitable Semantic Convention already exist?
- Does the data type accurately reflect its meaning and stay consistent across services?
- Are names and values normalized for easy grouping, comparison, and querying?
- Does the value have high cardinality or contain sensitive data?
- Do the SDK, Collector pipeline, and storage backend preserve, process, and query this field as needed?
- Does the attribute help answer a concrete question during trace analysis?

When these questions are resolved at instrumentation design time, traces in Jaeger v2 describe operations more clearly, aid cross-service correlation, and help locate where latency or errors originate. Consistently typed attributes also help the OTLP pipeline process, sample, and store telemetry reliably.
