# Inspecting Resource Attributes, Events, and Status Codes

## Lesson Objectives

A trace contains multiple spans. Each span describes an operation, yet reading it accurately requires distinguishing:
- Resource attributes: the entity emitting telemetry.
- Span attributes: characteristics of the operation.
- Span events: events occurring at a point in time.
- Span status: outcome marked according to tracing conventions.

This lesson belongs to the **Trace Visualization** chapter of the OBSERVABILITY_VISUALIZATION_GRAFANA module. Grafana queries and visualizes metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources.

After this lesson, learners can distinguish Resource, Span attributes, Events, HTTP/RPC status, and Span Status; read these fields in Grafana Tempo; and detect missing or mis-scoped metadata.

Specific competencies include:

1. Identify Resource attributes such as `service.name`, `service.version`, deployment environment, pod, cluster, and cloud region.
2. Distinguish producer metadata from operation-specific HTTP, RPC, database, and messaging attributes.
3. Read event names, timestamps, and exception attributes in span details.
4. Explain the differences between UNSET, OK, ERROR, HTTP response codes, and gRPC status codes.
5. Cross-check parent/child spans, Span Kind, events, and duration to locate where errors originate.
6. Use TraceQL with the right resource/span scope and understand Tempo's search/index limitations.
7. Diagnose issues caused by SDKs, Resource detectors, Collector processors, sampling, propagation, and retention.
8. Link traces with logs and metrics without treating a single trace sample as the entire population.
9. Control cardinality, data types, and sensitive information in attributes.
10. Document investigation evidence and re-verify with new traces in an appropriate environment.


---

## 1. Reading a Trace Before Inspecting Individual Attributes

### 1.1. Trace and Span

A **trace** describes the path of a request or unit of work through one or more components. A trace consists of causally linked spans, usually via parent-child context.

A **span** represents an operation with a start time, duration, name, context, and metadata. Examples:

- `HTTP GET /checkout` at the gateway.
- `POST /payments` at checkout-api.
- `AuthorizePayment` at payment-api.
- `SELECT payment_methods` at the database client.

Each span can contain:

- Trace ID and Span ID.
- Parent Span ID, if any.
- Operation name and Span Kind.
- Start timestamp, end timestamp, and duration.
- Resource attributes of the telemetry-emitting entity.
- Operation-specific Span attributes.
- Events.
- Status.

### 1.2. An Illustrative Trace

~~~mermaid
flowchart TD
  A["Trace: checkout request"] --> B["gateway<br/>HTTP SERVER span"]
  B --> C["checkout-api<br/>HTTP SERVER span"]
  C --> D["payment-api<br/>HTTP CLIENT / SERVER spans"]
  D --> E["database<br/>CLIENT span"]
  D --> F["exception event<br/>timeout"]
  E --> G["Span Status: ERROR<br/>if marked by instrumentation"]
~~~

The diagram illustrates operational relationships; it does not imply all spans necessarily share the same Resource. Gateway, checkout-api, payment-api, and database client may be instrumented by different processes or services.

### 1.3. Resource Belongs to the Telemetry Producer

In OpenTelemetry, a Resource describes the entity emitting telemetry. Multiple spans created by the same process/service can share the same Resource. For example, a checkout-api process running in a Kubernetes pod produces many request spans; those spans typically carry Resource attributes identifying the process/service/pod.

When the request passes to payment-api, that service creates its own spans with its corresponding Resource. A trace can contain multiple Resource groups.

### 1.4. Resource Is Not the Parent Span

Parent-child represents operational relationships. Resource represents the source producing telemetry.

- Having a parent span at gateway does not mean a child span's Resource must be gateway.
- A child span created by payment-api can belong to the payment-api Resource.
- One process can emit many spans with the same Resource.
- One trace can traverse many resources.

This is why Trace view may group or display Resource attributes on spans belonging to the same producer.

---

## 2. Distinguishing Resource Attributes and Span Attributes

### 2.1. Resource Attributes

Resource attributes describe the service/process/host/container/cloud or entity emitting telemetry. They are generally stable over the resource/process lifecycle and do not change per request.

Example:

~~~text
service.name = "checkout-api"
service.namespace = "commerce"
service.version = "2.14.0"
service.instance.id = "checkout-pod-7d9a"
deployment.environment.name = "production"
k8s.namespace.name = "commerce-prod"
k8s.pod.name = "checkout-api-7d9a"
k8s.cluster.name = "cluster-a"
cloud.region = "ap-southeast-1"
~~~

These values are illustrative. Semantic convention names and stability/deprecated status may change across versions; verify the convention used by your SDK/collector/backend.

### 2.2. Span Attributes

Span attributes describe a specific operation. They can differ between two spans emitted by the same service.

Example:

~~~text
http.request.method = "POST"
http.route = "/payments/{paymentId}"
http.response.status_code = 503
server.address = "payment.internal"
server.port = 8443
rpc.system = "grpc"
rpc.method = "Authorize"
db.system.name = "postgresql"
db.operation.name = "SELECT"
messaging.destination.name = "payment-events"
~~~

The keys above illustrate modern semantic conventions; older systems may still use legacy keys such as `http.method`, `http.status_code`, or `db.system`. During investigation, inspect the actual schema of stored telemetry rather than assuming all traces have migrated uniformly.

### 2.3. Comparison Table

| Question | Resource Attribute | Span Attribute |
| --- | --- | --- |
| Which service emitted the span? | `service.name` | Usually should not be repeated if already on Resource |
| Application version? | `service.version` | Only when operation-specific meaning applies |
| Which pod/cluster? | `k8s.pod.name`, `k8s.cluster.name` | Not a request-specific characteristic |
| HTTP method? | Usually no | `http.request.method` |
| Which route? | Not producer identity | `http.route` |
| HTTP response code? | No | `http.response.status_code` |
| Database operation? | No | `db.operation.name` |
| Which region does a service run in? | `cloud.region` | Should not be re-attached to every span needlessly |
| Operation retry count? | No | Can be a span attribute or event depending on semantics |

### 2.4. Why Not Attach Everything to Resource?

If you attach `http.response.status_code`, `http.route`, or `request.id` to Resource, you describe the producer using values that vary per request. That puts metadata in the wrong scope and can explode the number of distinct Resource identities.

Resource should hold stable producer-identifying metadata; span attributes hold operation information; events record point-in-time milestones within the operation.

### 2.5. Why Not Attach Everything to Span Attributes?

Service identity, version, pod, and environment repeat across thousands of spans. OpenTelemetry Resource lets you describe the telemetry source in an appropriate scope. Backends can store/display Resource attributes separately, helping investigators distinguish producer metadata from operation metadata.

---

## 3. Common Resource Attributes

### 3.1. Service Identity

| Attribute | Meaning | Example |
| --- | --- | --- |
| `service.name` | Logical service name | checkout-api |
| `service.namespace` | Logical namespace of the service | commerce |
| `service.version` | Service version | 2.14.0 |
| `service.instance.id` | Specific instance identifier | checkout-pod-7d9a |

`service.name` is especially useful when filtering traces by service. Use a stable, standardized name—do not embed pod IDs in `service.name`. Instance identity belongs in its own field.

### 3.2. Deployment Environment

`deployment.environment.name` can describe environments such as production, staging, or development.

Do not confuse environment with namespace. A Kubernetes namespace might be `commerce-prod`, while the deployment environment by convention is `production`; the two values are related yet not necessarily identical.

### 3.3. Kubernetes Attributes

Commonly useful attributes:

- `k8s.cluster.name`
- `k8s.namespace.name`
- `k8s.pod.name`
- `k8s.container.name`
- `k8s.deployment.name`
- `k8s.node.name`

They help answer which cluster/namespace/pod a service is running in. Collection depends on SDKs, auto-instrumentation, Kubernetes metadata enrichment processors, or collector pipelines.

### 3.4. Cloud/Host Attributes

Examples:

- `cloud.provider`
- `cloud.region`
- `cloud.availability_zone`
- `host.name`
- `host.id`
- `os.type`
- `process.runtime.name`
- `process.runtime.version`

These attributes help compare traces across regions, hosts, and runtimes. Collect only fields that are necessary and compliant with privacy/security policy.

### 3.5. Present Attributes Are Not Necessarily Correct

A trace may contain `service.name = "unknown_service"` or an empty/inconsistent value. Grafana will still display the attribute, yet metadata is insufficient for reliable service identification.

Possible causes:

- SDK did not configure `service.name`.
- Resource detector did not run or lacked permissions.
- Collector processor did not enrich Kubernetes/cloud metadata.
- Multiple services share a default name.
- Deployment changed naming conventions.
- Resource attributes were dropped during transform/export.

### 3.6. Resource Attributes Must Be Set in the Right Place

Typically, Resource is created by the OpenTelemetry SDK or enriched at the collector. For example, SDK environment configuration may set:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.14.0,deployment.environment.name=production
~~~

This is a common configuration example; precedence between `OTEL_SERVICE_NAME`, `service.name` in resource attributes, and programmatic SDK config can depend on SDK/version. Never put secrets into Resource attributes.

If a collector processor modifies Resource, inspect pipeline ordering and receiver/exporter scope. Do not assume previously stored spans are updated retroactively when Resource mappings change.


---

## 4. Common Span Attributes Used in Investigations

### 4.1. HTTP Attributes

An HTTP server span may contain:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
http.response.status_code = 503
server.address = "orders.internal"
url.scheme = "https"
network.protocol.version = "2"
~~~

These fields help answer which method the request used, which route matched, which response code was returned, and which server was contacted.

Avoid using full URLs with query strings containing tokens or user info as attributes without redaction. Prefer stable route templates like `/orders/{orderId}` over paths with millions of order IDs.

### 4.2. RPC Attributes

An RPC span may record:

~~~text
rpc.system = "grpc"
rpc.service = "payments.v1.PaymentService"
rpc.method = "Authorize"
rpc.grpc.status_code = 14
server.address = "payment.internal"
~~~

RPC attributes help distinguish errors in client calls, server handlers, and specific methods. Key names and data types must follow the semantic conventions used by instrumentation.

### 4.3. Database Attributes

Example:

~~~text
db.system.name = "postgresql"
db.namespace = "commerce"
db.operation.name = "SELECT"
server.address = "postgres.internal"
server.port = 5432
~~~

Do not record raw SQL statements containing sensitive literals in span attributes. If query summaries are needed, normalize operations/statements per instrumentation policy and avoid exposing credentials, emails, customer data, or values.

### 4.4. Messaging Attributes

Example:

~~~text
messaging.system = "kafka"
messaging.destination.name = "payment-events"
messaging.operation.type = "process"
messaging.consumer.group.name = "checkout-workers"
~~~

These attributes support tracking publish/consume and queue processing. A producer span and a consumer span may be related via trace context or span links; they are not always direct parent-child spans.

### 4.5. Span Kind

Span Kind clarifies the operation's role:

- **INTERNAL:** internal operation.
- **SERVER:** handling an incoming request.
- **CLIENT:** calling an external system.
- **PRODUCER:** emitting a message.
- **CONSUMER:** receiving/processing a message.

When investigating latency, inspect both span kind and parent/child. A long HTTP CLIENT span can point to downstream wait time; a long SERVER span on another service helps isolate the processing side.

---

## 5. Span Events: Timestamped Occurrences Within a Span

### 5.1. What Is an Event?

A span event is a record with a **name, timestamp, and set of attributes** attached to a span. An event marks something happening at a point in time during the span's duration, for example:

- An exception was recorded.
- A retry attempt started.
- Cache fallback was triggered.
- A message was received.
- A business processing milestone.

An event is not a child span. It has no independent duration in the span model; if you need to measure an independently timed operation, consider creating a separate span.

### 5.2. Illustrative Event Structure

~~~text
Span: POST /payments
Start: 14:00:00.100
End:   14:00:02.400

Event:
  name: exception
  timestamp: 14:00:02.250
  attributes:
    exception.type: TimeoutException
    exception.message: Payment provider did not respond
    exception.stacktrace: ...
~~~

The event timestamp shows when the exception was recorded within the span. It does not by itself prove the exception was the initial root cause; compare against child spans, retries, and downstream timing.

### 5.3. Events Differ from Span Attributes

A span attribute describes an operation or its state/characteristic, such as the final retry count. An event records a specific milestone, such as retry attempt 2 starting at 14:00:01.300.

If you need a timeline of multiple retries, events can display the timestamps. If each retry is an operation with its own duration, child spans may be more appropriate.

### 5.4. Events Differ from Log Records

A log record is an independent log signal with its own timestamp, body, severity, and attributes. A span event is attached directly to a span context.

The two can be linked via Trace ID/Span ID or generated from the same instrumentation event, yet do not assume every log line becomes a span event automatically.

### 5.5. Exception Events

OpenTelemetry exception conventions typically use the event name `exception` and attributes such as:

- `exception.type`
- `exception.message`
- `exception.stacktrace`

Field names/details depend on semantic convention version and instrumentation. Exception events help read error details in traces. However:

- An exception may be caught and handled successfully.
- An exception event can exist on a span with status UNSET if code did not mark ERROR.
- A span can be ERROR without an exception event, e.g., HTTP 503 from downstream.
- A business error may be represented via status/attributes without a stacktrace.

Therefore, inspect events, status, attributes, and operational context together.

### 5.6. Present Events Do Not Guarantee Complete Storage

Events can be lost because:

- Sampling dropped the trace/span.
- SDK did not record events.
- Collector processors filtered/transformed them.
- Exporter/backend enforced size or event count limits.
- Retention expired.
- Redaction stripped sensitive fields.

Do not conclude "no exception occurred" solely because Trace view displays no exception event.


---

## 6. Span Status: UNSET, OK, and ERROR

### 6.1. What Is Status?

OpenTelemetry Span Status describes a span's outcome in the tracing model. Three common values:

| Status | Meaning | How to Read |
| --- | --- | --- |
| **UNSET** | No explicit status set | Cannot infer success or failure from this value alone |
| **OK** | Span marked successful | Instrumentation or application explicitly marked OK |
| **ERROR** | Span marked with error | Inspect status description, attributes, and events to understand the error |

UNSET is the default when no status is set. It **is not synonymous with Healthy**, nor does it necessarily mean instrumentation is broken. Many normal spans remain UNSET by convention.

### 6.2. Status Description

A span may carry a status description, usually explaining an error. Example:

~~~text
status.code = ERROR
status.description = "payment provider timeout"
~~~

Description helps investigators understand why, though it should never contain sensitive info, secrets, or user payloads. The field label displayed in Grafana may be Status/Status message rather than the literal attribute name.

### 6.3. Status Is Not an HTTP Status Code

These fields are fundamentally different:

- `http.response.status_code` = 503 is an HTTP response code.
- Span Status `ERROR` is the span's tracing status.
- `rpc.grpc.status_code` = 14 is a gRPC RPC status code.
- Business result `payment_declined` may be a separate business outcome.

There is no universal one-to-one mapping across every protocol and span kind. Mappings must follow OpenTelemetry semantic conventions, span kind, and instrumentation.

### 6.4. HTTP Status Mapping Depends on Span Role

For example, HTTP server spans and HTTP client spans may apply different interpretations:

- On a server span, HTTP 5xx usually indicates a server error and may be marked ERROR.
- HTTP 4xx on a server usually represents an invalid or rejected client request; it is not always a server fault.
- On a client span, a 4xx/5xx response may be considered an error of the client operation depending on semantic conventions and operation type.
- Certain special status codes or cancellations must be handled per specific conventions.

Therefore, do not apply a blanket rule "every 4xx/5xx is ERROR" to all spans. Check span kind, response code, convention version, and instrumentation logic.

### 6.5. gRPC Status Mapping

A gRPC span may contain `rpc.grpc.status_code`. OK indicates the RPC completed per protocol; non-OK statuses may need to be marked ERROR under applicable conventions. Operational meaning still depends on method type, cancellation, retries, and business semantics.

For instance, gRPC `UNAVAILABLE` can indicate an unavailable dependency; `DEADLINE_EXCEEDED` can indicate a timeout. Inspect both client and server spans to see which side produced the error result.

### 6.6. Do Not Mark OK Too Early

If an application marks a span OK right when an operation starts and an error occurs afterward, the final status can be misleading. Instrumentation should set status after knowing the operation's outcome, according to SDK lifecycle and APIs.

### 6.7. Do Not Automatically Set ERROR for Every Caught Exception

An exception may be caught, retried, and handled successfully. If the operation ultimately fulfills its contract, marking the whole parent span ERROR just for a transient exception can inflate error metrics.

Distinguish:
- Final outcome failure of the operation.
- Handled exceptions.
- Failed retry followed by successful retry.
- Error on a child span while the parent returns success.
- Technical faults versus accepted business outcomes.

---

## 7. Reading Attributes, Events, and Status Together

### 7.1. A Payment Timeout Scenario

Suppose Trace view shows:

~~~text
Resource:
  service.name = checkout-api
  service.version = 2.14.0
  deployment.environment.name = production

Span:
  name = POST /payments
  kind = CLIENT
  http.request.method = POST
  server.address = payment.internal
  http.response.status_code = 503
  status = ERROR

Event:
  name = exception
  exception.type = TimeoutException
  timestamp = 14:00:02.250
~~~

You can interpret:

- Resource identifies the service/version/environment that emitted the span.
- Span attributes show the operation called HTTP POST to `payment.internal`.
- Response code 503 describes the HTTP result.
- Status ERROR indicates the span was marked failed.
- Exception event provides exception details at a specific timestamp.

From here, you can open child/server spans on payment-api, inspect queue/database operations, compare logs by trace ID, and check service metrics.

### 7.2. An Exception Event with Status UNSET

For example, a library records an exception event on the first connection attempt, then retries successfully. The parent span may complete successfully with status left UNSET or OK depending on instrumentation. Do not automatically classify the trace as failed from this event alone.

### 7.3. Status ERROR Without an Exception Event

For example, downstream returns HTTP 503 yet instrumentation records no exception event. The span can still be ERROR under HTTP semantic conventions. Investigate via response code, status description, child spans, and logs.

### 7.4. Wrong Resource with Right Operation

A trace has valid spans and statuses, yet every Resource has `service.name = unknown_service`. You can still read operations and events, though grouping by service/version/team becomes difficult. This is a metadata/instrumentation issue to fix in SDK/collector, not by manually renaming spans in Grafana.

### 7.5. Do Not Use Root Span Status as the Sole Conclusion

A child span can be ERROR while the root span stays UNSET/OK because the error was handled or converted to a fallback. Conversely, the root span can be ERROR even though some child spans succeeded.

During investigation:
1. Check root span and duration.
2. Filter spans with status ERROR.
3. Inspect child spans with abnormal durations.
4. Check events on related spans.
5. Cross-check HTTP/RPC codes and exception details.
6. Determine whether errors propagated up to the caller or were handled locally.
## 8. Inspecting Traces in Grafana Tempo

### 8.1. Opening a Trace from Explore

When the Tempo data source is configured and the user has permissions:

1. Open **Explore**.
2. Select the Tempo data source.
3. Look up by Trace ID if an ID is already known from logs/incidents.
4. Or use trace search/TraceQL if supported by your backend and Grafana version.
5. Open a result to inspect the trace timeline and span list.
6. Select a span to read Resource attributes, Span attributes, Events, and Status.
7. Compare the selected span with parent/child and sibling spans in the trace.
8. Use links to logs or metric dashboards if configured.

Tab/label names in the UI can vary by Grafana version. You may see areas like Trace, Spans, Span details, Attributes, Events, or Logs.

### 8.2. Trace Timeline

The timeline lets you observe:

- Which span started first.
- Which span lasted abnormally long.
- Which child spans sit within the parent's duration.
- Whether wait gaps exist between operations.
- Whether multiple calls went to the same dependency.
- At what timestamp an exception event occurred.
- Which spans are marked ERROR.

Span bar length shows duration on the timeline. A long span does not by itself prove it is the bottleneck; inspect child spans, queueing, network waits, and concurrency.

### 8.3. Resource Attributes in Trace View

When selecting a span, check the Resource attributes group to identify the producer:

- Service name/version.
- Environment.
- Namespace/cluster/pod.
- Host/cloud region.
- Runtime/process if available.

If the same service has multiple pods, compare Resource instance attributes to see if errors cluster on one instance. If multiple spans share the same Resource, that indicates they came from the same producer context; it does not mean the spans performed the same operation.

### 8.4. Span Attributes

Inspect operation-specific fields:

- HTTP method/route/status.
- RPC service/method/status.
- Database system/operation.
- Messaging destination/operation.
- Peer/server address.
- Allowed custom business attributes.

Pay attention to data types. For instance, `http.response.status_code` is usually an integer. If a pipeline turns it into the string `"503"`, numeric comparisons in TraceQL or filter UIs may not behave as expected.

### 8.5. Events and Status

In Span details, check Events and Status. Inspect:

- Event name.
- Event timestamp.
- Event attributes.
- Status code.
- Status description.
- Span kind.

If the UI has no Events tab, the span may have no events or the data source/version may present them differently. Verify raw data before concluding instrumentation did not record events.


---

### 8.6. A Span May Lack Certain Metadata

Not every span has all attributes. For example:

- An INTERNAL span has no HTTP status.
- A Kafka producer span has no HTTP method.
- A database span does not necessarily have a route.
- Resource has no Kubernetes attributes if the app runs outside Kubernetes.
- Exception events appear only when recorded by instrumentation.

Do not treat non-applicable fields as errors. Distinguish **not applicable**, **not recorded**, **dropped**, and **not indexed**.

---

## 9. Searching and Filtering by Attributes

### 9.1. Searching by Service Resource

TraceQL can filter by Resource attributes, for example:

~~~traceql
{ resource.service.name = "checkout-api" }
~~~

This query illustrates selecting traces having spans belonging to the matching service resource in environments supporting this syntax.

### 9.2. Searching by HTTP Response Code

Conceptual example:

~~~traceql
{
  resource.service.name = "checkout-api"
  && span.http.response.status_code >= 500
}
~~~

Attribute scope syntax, data types, and supported operators depend on Tempo/TraceQL version. Verify with query editor autocomplete and your real data schema.

### 9.3. Finding Spans with Exception Events

Some TraceQL versions support querying span events by name and attributes. Exact query syntax depends on version. Before writing queries, verify:

- Are events actually exported?
- Is the event name exactly `exception`?
- Do attribute names match semantic conventions?
- Does the backend allow searching on event fields?
- Are fields indexed or only inspected after finding candidate traces?

Do not assume all span events are indexed identically to Resource/Span attributes.

### 9.4. Resource Scope vs. Span Scope in TraceQL

Distinguish:

- Resource attribute: belongs to producer, e.g., service name.
- Span attribute: belongs to operation, e.g., HTTP status.
- Event attribute: belongs to a specific event, e.g., `exception.type`.

Using the wrong scope can return empty results even when the value exists in another scope. In the Grafana query editor, use autocomplete or inspect a sample trace to confirm scope.

### 9.5. Not Every Attribute Is Indexed

Tempo typically optimizes search on attributes configured or supported in the search/index path; other attributes may require scanning trace blocks at higher cost. Specific mechanisms depend on backend configuration, version, and deployment mode.

If querying a custom attribute is very slow:

1. Confirm the attribute exists in the trace.
2. Verify exact scope and type.
3. Check search/index config or dedicated columns if applicable.
4. Consider adding the attribute to an appropriate searchable set.
5. Evaluate cardinality, index size, and ingest cost.
6. Do not make every field an index key.

### 9.6. TraceQL Does Not Replace Reading Span Details

Search finds candidate traces/spans. Once a trace is open, you still need to inspect the timeline, Resource, events, status, and related spans to understand the cause.

---

## 10. Data Types, Naming, and Semantic Conventions

### 10.1. Data Types Matter

Attributes can be:

- String.
- Boolean.
- Integer.
- Double.
- Arrays or structured types supported by SDK/protocol.

Examples:

~~~text
http.response.status_code = 503       # integer
retry.count = 2                       # integer
payment.retryable = true              # boolean
payment.amount = 125.50               # double, if allowed to be stored
service.name = "checkout-api"         # string
~~~

Do not let collectors transform all values into strings if you want to query/filter with numeric operators.

### 10.2. Distinguishing Old and New Keys

OpenTelemetry semantic convention versions can migrate field names. For example, older HTTP instrumentation may use `http.method` or `http.status_code`; newer conventions use keys like `http.request.method` and `http.response.status_code`.

When dashboards/TraceQL return different results after upgrading an SDK:

- Compare raw spans before/after.
- Check semantic convention version.
- Check if collector processors rename/drop attributes.
- Update queries deliberately.
- If historical data with old schemas must be supported, queries compatible with both names may be needed during migration.

Do not assume Grafana normalizes field names automatically.

### 10.3. Naming Custom Attributes

Custom attributes should:

- Have a clear namespace, e.g., `app.payment.provider`.
- Use stable and consistent names.
- Describe a specific operation or business context.
- Have consistent data types.
- Avoid colliding with official semantic conventions.
- Contain no secrets/PII.
- Be documented for consuming teams.

### 10.4. Avoid Indexing High-Cardinality Attributes

Trace ID and Span ID are unique identifiers by nature, yet arbitrary IDs should not be placed into broad index/search dimensions without evaluation. Attributes like user ID, order ID, raw URL, SQL literals, and exception messages can also have very high cardinality.

Use bounded-value dimensions for common filtering; use Trace ID to open a specific trace when you already have the ID.

### 10.5. Attributes Are Not Always Safe

Do not record:

- Authorization headers.
- Cookies/session tokens.
- Passwords/API keys.
- Raw request/response bodies.
- Payment card data.
- Emails/phone numbers/addresses without justification and safeguards.
- SQL literals containing user data.

Redaction should be performed at the source or collector per policy. Hiding a field in the Grafana UI does not delete data already stored in the backend.


---

## 11. Checking Instrumentation and Collector Pipelines

### 11.1. SDK Creates Resource

Check where service name/version/environment are set:

- SDK Resource configuration.
- Environment variables.
- Resource detectors.
- Auto-instrumentation agent.
- Runtime/container metadata.

Avoid overlapping configurations that give Resource conflicting values or unstable service names.

### 11.2. Collector Enriches Resource

An OpenTelemetry Collector can use processors to enrich metadata, batch, filter, or transform. When attributes are missing or altered:

1. Identify which SDK produced the telemetry.
2. Check the receiver ingesting OTLP.
3. Check processor ordering.
4. Check resource detection / Kubernetes attributes processors.
5. Check transform/filter processors.
6. Check the exporter and backend receiving spans.
7. Compare data before/after the collector if a test environment exists.

Do not tweak dashboards to hide a Resource detector bug.

### 11.3. Events Filtered or Limited

Collectors or exporters can filter/transform spans and events. Check:

- Is the event in SDK output?
- Does a processor strip events/attributes?
- Do batch/queues drop telemetry under overload?
- Is the exporter throwing errors?
- Does the backend enforce ingest limits?
- Does sampling drop the trace before storage?

### 11.4. Where Is Span Status Set?

Status is usually set by SDK instrumentation or the application based on operation outcome. Collectors can transform certain attributes, yet should not be used to arbitrarily infer status from every HTTP response code without considering span kind and conventions.

If HTTP code is 503 while status is UNSET:

- Confirm instrumentation version and mapping behavior.
- Confirm span kind.
- Check response code attribute type/value.
- Check whether the SDK sets status.
- Cross-check applicable conventions.

### 11.5. Testing with a Sample Trace

Send a test request in staging with:

- A server span.
- A client span.
- A downstream child span.
- A controlled exception event.
- A known response status code.
- Service/version/environment Resource attributes.

Open the trace in Grafana Tempo and confirm fields arrive in the expected scopes. Never induce errors in production just to test UI rendering.

---

## 12. Sampling, Retention, and Traces Missing Spans/Events

### 12.1. Sampling Affects Trace Completeness

Head sampling may decide to keep or drop a trace right at the start. Tail sampling may wait for the trace or part of the data before deciding per policy. Depending on the pipeline, a stored trace may miss spans due to propagation bugs, exporter drops, or collector limits.

Not seeing a child span does not necessarily prove the request did not call that dependency.

### 12.2. Exception Events Not Retained

If a trace is dropped by sampling, all of that trace's events may be absent from Tempo. If events are filtered individually, the trace may remain while exception details are gone.

### 12.3. Retention

Tempo retention limits how long data remains queryable. Failure to find an old Trace ID may stem from retention or block availability rather than a wrong Trace ID.

### 12.4. Trace Propagation

If a service fails to pass trace context cleanly over HTTP headers, messaging metadata, or async boundaries, spans may form separate traces or lack parent links. Resource attributes may still be right while the trace tree is incomplete.

Check propagation formats, W3C Trace Context, baggage policies, and instrumentation on both sides.

### 12.5. Trace Links Differ from Parent-Child

A span may have **span links** to other spans, such as a batch consumer processing multiple messages from multiple traces. Do not force every relationship into a simple parent-child tree. When the UI displays links, use them to understand additional causal relationships.


---

## 13. Linking Traces with Logs and Metrics

### 13.1. Trace ID in Logs

When an application logs with trace context, a log record may contain:

~~~json
{
  "timestamp": "2026-12-08T07:00:02Z",
  "level": "error",
  "service": "checkout-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment provider timeout"
}
~~~

Trace ID and Span ID link logs to corresponding spans. Ensure ID formatting, casing, and field mapping stay consistent across loggers, collectors, and data sources.

### 13.2. From Traces to Logs in Grafana

If Grafana is configured with **trace-to-logs** or appropriate data links, users can open related Loki logs from a span. Verify:

- Tempo data source UID.
- Loki data source UID.
- Trace ID/Span ID mapping.
- Labels to pass, such as service and environment.
- Time range around the span.
- Access permissions for both data sources.

Do not assume every version or plugin shares identical trace-to-logs UI/configuration.

### 13.3. From Logs to Traces

A log containing `trace_id` can generate a link opening a Tempo trace. When opening it, check whether the trace ID is within retention and the user has permissions. If the trace is missing, consider sampling, propagation, or retention.

### 13.4. Metrics and Exemplars

Some metrics backends/instrumentation can emit **exemplars** carrying a trace ID referencing a sample trace. Viewers can jump from a metric spike to the matching trace when Grafana and data sources are configured.

An exemplar links to an example trace, not the entire population. One slow exemplar does not automatically represent p95/p99 across all requests.

### 13.5. Traces Do Not Replace Metrics

Traces reveal paths and details of individual requests; metrics suit tracking trends/aggregates over large populations. Use metrics to spot spikes, traces to inspect concrete examples, and logs to read event messages.

---

## 14. Practice: Inspecting a Span in Trace View

Suppose you have a Trace ID from an alert. The goal is to identify which service emitted the span, which operation failed, which event recorded an exception, and whether status aligns.

1. Open Grafana Explore and select Tempo.
2. Enter the Trace ID or search by service/time range.
3. Open the trace and identify the root span.
4. Select the span with abnormal duration or Status ERROR.
5. Read Resource attributes: `service.name`, `service.version`, environment, pod/region if present.
6. Read Span attributes: method, route, status code, peer address, database/RPC operation.
7. Open Events and sort by timestamp.
8. Compare exception events with status description.
9. Inspect parent and child spans to trace where latency/errors began.
10. Open related Loki logs via trace ID.
11. Compare service metrics over the same time range.
12. Record hypotheses and evidence without inferring root cause from a single status code.

### 14.1. Investigation Recording Table

| Field | Value to Record | Why |
| --- | --- | --- |
| Trace ID | Full ID | Reproduce investigation |
| Root service | `service.name` | Identify entry point |
| Error span | Span ID/name | Isolate operation |
| Resource | version, environment, instance | Determine deployment scope |
| Span attributes | method/route/status/dependency | Understand operation |
| Event | name, timestamp, exception fields | Inspect in-span events |
| Span status | UNSET/OK/ERROR | Read tracing outcome |
| Parent/child | Span relationships | Trace where issue originated |
| Logs | Trace ID/Span ID | Supplement message/stack |
| Metrics | latency/error/traffic | Assess population impact |

---

## 15. Common Discrepancies and Troubleshooting

### 15.1. Empty Resource Attributes

**Symptom:** Trace view shows spans without `service.name` or version.

**Check:**
- Did the SDK configure Resource?
- Did auto-instrumentation set a default service name?
- Did Resource detectors run?
- Did the Collector drop Resource attributes?
- Did exporters/backends retain them?
- Was the trace produced by a legacy SDK or uninstrumented service?

**Resolution:** Fix Resource configuration at source/collector, emit a new trace in staging, and verify. Previously stored data does not update automatically.

### 15.2. Shared Service Name Across Multiple Services

**Symptom:** Multiple distinct services all display `service.name = unknown_service` or the same generic name.

**Cause:** SDK defaults, shared env vars, or a pipeline assigning one static Resource to multiple services.

**Resolution:** Assign stable `service.name` per logical service; keep `service.version` and instance ID in separate fields; verify the collector does not overwrite improperly.

### 15.3. HTTP 503 Yet Span Status UNSET

**Symptom:** Span attributes show response status code 503, yet status is not ERROR.

**Check:** Span Kind, semantic convention version, SDK mapping, whether the code path sets status, and attribute type.

**Resolution:** Determine whether this is a mapping gap under the active convention. Do not fix by assuming every span with 503 needs ERROR regardless of role.

### 15.4. Exception Event Yet Status OK

**Symptom:** Trace contains an exception event, yet status is OK or UNSET.

**Possible cause:** Exception was caught/retried successfully; instrumentation recorded the event while the parent operation did not fail; or status was set wrong.

**Resolution:** Inspect event timestamp, subsequent child spans, final response, and business outcome. Confirm operation status semantics.

### 15.5. Status ERROR Yet No Events

**Symptom:** Span is marked ERROR while Events are empty.

**Cause:** Error was returned via response code, instrumentation did not record exceptions, events were filtered, or sampling/export pipeline truncated them.

**Resolution:** Check status description, HTTP/RPC attributes, child spans, and logs; do not treat missing events as an invalid trace.

### 15.6. TraceQL Cannot Find an Attribute Visible in the UI

**Check:**
- Is the attribute on Resource, Span, or Event?
- Exact key name and data type?
- Is the query scope right?
- Does the backend support searching/indexing the field?
- Was data ingested before the query ran?
- Does the attribute only appear on another span in the same trace?

**Resolution:** Use query editor/autocomplete, look up by Trace ID, inspect the specific span, and check backend search configuration.

### 15.7. Missing Downstream Child Spans

**Possible cause:** Wrong context propagation, missing instrumentation, sampling, collector drops, or span links instead of parent-child.

**Resolution:** Inspect both services, trace context headers/message metadata, sampling, and pipelines. Do not conclude downstream was never called merely because the trace tree misses a node.

### 15.8. Different Resources Within the Same Trace

This is usually normal when a trace crosses multiple services/processes. Match each span's Resource with its operation name and span kind; do not try to make every Resource identical.

### 15.9. Trace Fails to Open

Check Trace ID, Tempo data source, tenant, permissions, retention, backend availability, and sampling. If a Loki link formats the ID wrong, queries can miss an existing trace.


## 16. Case Study 1 — Resource Attributes Show the Wrong Service

### Context

A trace has a root span from gateway, a child span handling checkout, and a span calling payment. When opening Trace view, all three spans show `service.name = gateway`.

### Investigation

1. Compare each span's Resource attributes.
2. Identify which process created each span.
3. Check SDK service names in gateway, checkout-api, and payment-api.
4. Check whether a collector Resource processor assigns a static value to all spans.
5. Check auto-instrumentation agents and environment variables.
6. Compare a new trace after fixing in staging.

### Conclusion

Parent-child does not dictate Resource. When each service creates its own spans, Resource must identify the right producer. Assigning the same `service.name` to the whole trace corrupts service ownership analysis.

---

## 17. Case Study 2 — HTTP 503 Yet No ERROR Status

### Context

An HTTP CLIENT span has `http.response.status_code = 503`, yet Span Status displays UNSET.

### Investigation

- Confirm span kind is CLIENT.
- Check semantic convention and SDK version.
- Check whether response code is integer 503.
- Check whether instrumentation sets status per convention.
- Compare against payment-api's server span.
- Inspect status description and exception events.

### Conclusion

HTTP response code and Span Status are two separate fields. This may reflect a mapping gap, older schema, or instrumentation behavior. Handle according to convention/span role rather than changing status with a single blanket rule for every protocol.

---

## 18. Case Study 3 — Exception Event Does Not Mean Operation Failure

### Context

A checkout-api span has a `TimeoutException` exception event on the first call. Subsequently a child retry span succeeds and the root span returns HTTP 200.

### Investigation

- Read the event timestamp.
- Inspect child spans after the event.
- Check retry count/final response.
- Check status on both child and parent.
- Cross-check logs by trace ID.

### Conclusion

An exception is an event that occurred, yet the overall operation may recover. Classify based on final outcome and the convention of each span.

---

## 19. Case Study 4 — TraceQL Fails to Find Status Code

### Context

Trace view displays `http.response.status_code = 503`, yet a TraceQL query on `span.http.response.status_code` returns empty.

### Possible Causes

- The UI is showing a Resource or event field rather than a span field.
- Wrong query scope.
- Field type is string instead of integer.
- Backend search/index does not support or has not configured the field.
- Wrong query time range/service scope.
- Grafana/Tempo version uses different syntax.

### Remediation

- Open the exact span and verify attribute scope/type.
- Use autocomplete in the TraceQL editor.
- Look up directly by Trace ID.
- Check Tempo's searchable attributes configuration.
- Test the query on a new sample trace.

---

## 20. Case Study 5 — Missing Child Spans Due to Propagation

### Context

A checkout span calls payment-api, yet Trace view shows only checkout spans; no payment child/server span appears.

### Checks

- Did the request pass W3C `traceparent`?
- Did client instrumentation inject context?
- Did payment server instrumentation extract context?
- Was there an async/message boundary?
- Are sampling policies consistent across both services?
- Did Collector/exporters drop spans?
- Could the two spans be connected via span link instead of parent-child?

### Conclusion

An incomplete trace can stem from context propagation or the pipeline. You cannot conclude payment-api never received the request solely from a trace tree missing children.

---

## 21. Case Study 6 — Resource Version Missing After Deployment

### Context

`service.name` is right, yet `service.version` is empty on some pods after a rollout.

### Cause

Some deployments omit the version env var; some pods run an older SDK; collector enriches resources only partially.

### Improvement

- Standardize version injection in deployment manifests.
- Verify Resource detectors/SDKs.
- Check per instance.
- Verify with sample traces from each version.
- Do not arbitrarily use span attributes to replace Resource version when describing the service producer.

---

## 22. Case Study 7 — Trace Has Child ERROR Yet Successful Root Span

### Context

A child span calling cache fails with ERROR; the service falls back to the database and returns success.

### Interpretation

- The child span reflects the failed cache call.
- The root span can remain UNSET/OK if the overall operation succeeded.
- Assess whether the cache failure affected latency/capacity.
- Do not lump all span statuses together as "failed request."

Dashboards can count ERROR spans, while user-facing availability metrics must rely on appropriate request outcomes/SLIs.

---

## 23. Case Study 8 — Exception Details Absent Due to Sampling/Redaction

### Context

A trace has status ERROR, yet no exception event/stacktrace appears.

### Investigation

- Did the SDK record exceptions?
- Did the Collector filter events/attributes?
- Did a redaction policy strip stacktraces?
- Did tail/head sampling keep the trace?
- Does the backend impose event payload limits?
- Did related spans export cleanly?

### Conclusion

Absence of an exception event does not prove no exception occurred. The trace pipeline may have filtered or sampled it. Sensitive data may also be redacted intentionally.

---

## 24. Lab Workflow A — Checking Resource and Span Attributes

**Objective:** Accurately identify producer and operation.

1. Pick a multi-service trace in Grafana Tempo.
2. Open the root span and note Resource `service.name`/`version`/environment.
3. Select a child span belonging to another service.
4. Compare the child's Resource attributes.
5. Read Span Kind and operation name.
6. Read HTTP/RPC/database attributes.
7. Distinguish Resource fields from Span fields.
8. Check data types.
9. Note missing fields and determine whether they apply to the span.
10. Document instrumentation/collector notes if metadata is wrong.

**Pass criterion:** Do not assign parent's Resource to children and do not confuse operation fields with producer identity.

---

## 25. Lab Workflow B — Reading Events and Status

**Objective:** Explain exceptions and span outcomes.

1. Pick a span with status ERROR or an exception event.
2. Read start/end times and duration.
3. Open Events.
4. Record event name, timestamp, and attributes.
5. Read Span Status and status description.
6. Cross-check HTTP/RPC response codes.
7. Inspect parent/child spans before and after the event.
8. Determine whether the exception was caught/retried.
9. Open logs by Trace ID.
10. Write a conclusion distinguishing events, protocol codes, and Span Status.

**Pass criterion:** Do not conclude every exception event is an operation failure or every ERROR status must carry a stacktrace.

---

## 26. Lab Workflow C — Searching with TraceQL

**Objective:** Find candidate traces by Resource and Span attributes.

1. Open Explore with Tempo.
2. Confirm TraceQL editor and version.
3. Run a query filtering service Resource.
4. Open a resulting trace.
5. Verify the exact scope of the Resource attribute.
6. Run a status code query if supported by the backend.
7. Test one string-typed field and one integer-typed field in a sample trace.
8. Verify autocomplete and search/index config.
9. Compare results against direct Trace ID lookup.
10. Document version-verified syntax.

**Pass criterion:** Understand search/index limits and do not assume all attributes/events are equally searchable.

---

## 27. Lab Workflow D — Linking Logs and Metrics

**Objective:** Pivot from an error trace to logs and system trends.

1. Select a trace with status ERROR.
2. Copy the Trace ID.
3. Open Loki Explore with the corresponding service/environment.
4. Search logs containing `trace_id`.
5. Read event/log timestamps.
6. Open the metrics dashboard for the same time range.
7. Compare error ratio, request rate, and latency.
8. If an exemplar exists, try opening the referenced trace from the metric.
9. Note clearly that a trace is one request sample, not representative of the entire population.
10. Identify additional data needed before concluding root cause.

**Pass criterion:** Combine metrics to evaluate population, logs to read messages, and traces to inspect request paths.

---

## 28. Trace Metadata Inspection Checklist

### Resource

- [ ] `service.name` has a stable value accurately identifying the service.
- [ ] `service.version` is present when release comparison is needed.
- [ ] `deployment.environment.name` distinguishes production/staging.
- [ ] `service.instance.id` and Kubernetes attributes have proper scope.
- [ ] No request-specific values are attached to Resource.
- [ ] Resource detectors and Collector processors are verified.
- [ ] No secrets/PII in Resource.

### Span Attributes

- [ ] HTTP/RPC/database attributes match semantic conventions.
- [ ] Span Kind matches CLIENT/SERVER/INTERNAL/PRODUCER/CONSUMER role.
- [ ] Numeric/boolean/string data types are preserved accurately.
- [ ] Route templates contain no sensitive IDs.
- [ ] No unnecessary raw SQL/payloads/tokens are recorded.
- [ ] Custom attributes have stable namespaces and naming.

### Events

- [ ] Event names are meaningful.
- [ ] Event timestamps fall within the right lifecycle.
- [ ] Exception attributes follow conventions.
- [ ] Retry/fallback events are not confused with child spans.
- [ ] Not assuming all logs automatically become span events.
- [ ] Sampling/filtering/redaction are considered when events are missing.

### Status

- [ ] Understand UNSET differs from OK and ERROR.
- [ ] Do not treat UNSET as Healthy.
- [ ] Distinguish Span Status from HTTP/RPC status codes.
- [ ] Mappings consider Span Kind and convention version.
- [ ] Caught/retried exceptions are not wrongly marked as errors.
- [ ] Child status and root status are read independently.

### Grafana/Tempo

- [ ] Trace ID and data source/tenant are accurate.
- [ ] Trace timeline, Resource, Span attributes, Events, and Status are inspected.
- [ ] TraceQL queries use right scope/type/version.
- [ ] Search/index limitations are understood.
- [ ] Logs/metrics links are verified.
- [ ] Tempo/Loki access permissions are appropriate.
- [ ] Freshness, sampling, and retention are considered.

---

## 29. Self-Check Questions

### Question 1 — Resource

What do Resource attributes describe in OpenTelemetry?

### Question 2 — Span Attributes

Should HTTP method and response status belong to Resource or Span attributes?

### Question 3 — Producer Identity

A trace spans gateway and payment-api. Must all spans share the same `service.name`?

### Question 4 — Service Version

Which version should `service.version` identify?

### Question 5 — Environment

Must Kubernetes namespace and deployment environment always be identical values?

### Question 6 — Event

What core components does a span event have?

### Question 7 — Event vs. Child Span

Does a retry event have its own duration like a child span?

### Question 8 — Exception

Does an exception event automatically turn Span Status into ERROR in every instrumentation?

### Question 9 — Status UNSET

Does UNSET mean the request definitely succeeded?

### Question 10 — Status OK

Is Span Status OK the same as HTTP 200?

### Question 11 — HTTP 503

Does `http.response.status_code = 503` automatically guarantee every span has status ERROR?

### Question 12 — HTTP 4xx

Why must Span Kind and semantic conventions be checked when reading 4xx?

### Question 13 — gRPC

Are `rpc.grpc.status_code` and Span Status the same field?

### Question 14 — Caught Exception

An exception is caught and retried successfully. Should the parent span automatically be marked ERROR?

### Question 15 — Root/Child

Can a child span ERROR with an OK/UNSET root span be valid?

### Question 16 — Wrong Resource

If `service.name` is `unknown_service`, should you rename the span in Grafana to fix metadata?

### Question 17 — Resource Scope

Which scope does `service.name` usually belong to?

### Question 18 — HTTP Route

Why use route templates instead of paths containing order IDs?

### Question 19 — Event Timestamp

What does an event timestamp help explain in a span's lifecycle?

### Question 20 — TraceQL Scope

Might Resource attributes and Span attributes require different scopes in TraceQL?

### Question 21 — Searchable Attributes

Are all custom attributes indexed and searched equally fast by Tempo?

### Question 22 — Attribute Type

What can turning status code from integer `503` into string `"503"` affect?

### Question 23 — Sampling

Does not seeing a child span in a trace prove downstream was never called?

### Question 24 — Propagation

What consequences can broken trace context propagation cause?

### Question 25 — Span Links

Are span links always equivalent to parent-child?

### Question 26 — Logs

How does a Trace ID in logs help?

### Question 27 — Exemplars

Does an exemplar leading to a trace represent the entire request population?

### Question 28 — Redaction

Does hiding an attribute in the Grafana UI delete data already stored in Tempo?

### Question 29 — Collector

If Resource attributes are lost, which components should be checked?

### Question 30 — Error Status

Can Span status ERROR occur without an exception event?

---

## 30. Reference Answers

1. Resource describes the telemetry-emitting entity/producer such as service, process, host, container, or cloud resource.
2. Usually Span attributes because they describe a specific operation/request.
3. No. Each service/process creates spans with its corresponding Resource.
4. The logical service version, not individual pod IDs.
5. No. Namespace is a Kubernetes grouping; environment is the deployment environment per convention.
6. Event name, timestamp, and attributes.
7. No. An event is a point in time without an independent duration like a span.
8. No. Exception events and Span Status are separate components; instrumentation determines status per outcome/convention.
9. No. UNSET only indicates status was not explicitly set.
10. No. OK is Span Status; HTTP 200 is a protocol response code.
11. No. Mapping depends on span kind, convention, and instrumentation.
12. 4xx can be a client error on a server span yet an error outcome for a client operation; check role/convention.
13. No. RPC code describes protocol outcome; Span Status is tracing status.
14. Not by default. If the operation ultimately meets its contract, transient exceptions may be handled.
15. Yes. A child operation can fail while the parent falls back successfully.
16. No. Fix Resource in SDK/collector; renaming spans does not fix producer identity.
17. Resource scope.
18. Route templates reduce cardinality and avoid exposing IDs in paths.
19. When the event occurred within the span's duration.
20. Yes. Specify resource, span, or event scope per query syntax.
21. No. Index/search support depends on Tempo configuration and backend.
22. Numeric comparisons/filters may fail to work as expected due to type mismatch.
23. No. Sampling, propagation, or collector/exporter drops can leave traces missing spans.
24. Spans can split into disconnected traces or lose parent-child relationships.
25. No. Links express additional reference/causal relationships, not necessarily a tree.
26. Links log records with traces/spans to open corresponding investigations.
27. No. An exemplar is a single sample trace, not representative of the entire population.
28. No. Redaction must happen at the source/pipeline along with backend data management.
29. SDK Resource config, detectors, receivers, processors, exporters, backend ingest.
30. Yes. For example HTTP 503 or protocol faults marked ERROR without an exception event.

---

## 31. Quick Diagnostic Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Empty `service.name` | SDK/Resource detector unconfigured | Check Resource on a new trace |
| Multiple services share `service.name` | Shared env/config or collector overwrite | Compare individual Resources and pipeline |
| Inconsistent `service.version` | Different deployment/SDK versions | Check per instance |
| Missing Kubernetes attributes | Collector enrichment or metadata permissions | Check resource detection processor |
| HTTP status present yet Status UNSET | Mapping/instrumentation/convention | Check Span Kind and SDK version |
| Status ERROR yet no events | Non-exception error or filtered events | Check response code/status description/logs |
| Exception event yet root OK | Caught/retried exception | Check child spans and final outcome |
| TraceQL query returns empty | Wrong scope/type/index/query syntax | Open sample trace, use autocomplete |
| Missing child spans | Propagation, sampling, or exporter drop | Check both services and collector |
| Multiple Resources in one trace | Trace spans multiple processes/services | Compare each span's `service.name` |
| Trace ID in logs fails to open | ID mapping, retention, sampling, permissions | Check Loki field and Tempo data source |
| Trace view missing events | SDK not recording, processor filter, limits | Check pipeline |
| Status code turned into string | Transform/schema mismatch | Check OTLP attribute types |
| High route cardinality | Using raw URLs/path IDs | Use route templates |
| SQL exposes literals | Instrumentation recording sensitive statements | Redact/normalize at source |
| Custom attribute not found | Field unindexed or wrong scope | Check Tempo search config |
| Exemplar fails to open trace | Trace past retention or sampled out | Check backend and link ID |
| Root status differs from child | Fallback/catch or mapping | Read each span individually |
| Trace split into multiple pieces | Broken trace context propagation | Check W3C `traceparent` |
| Logs link to wrong data source | Wrong UID/mapping | Check trace-to-logs config |
| Old Resource unchanged after fix | Old trace already stored | Emit a new trace and compare |
| Long span duration without children | Network/queue wait or missing instrumentation | Check events, links, and logs |
| RPC status mismatches Span Status | Protocol mapping/version | Cross-check RPC convention |
| Sensitive data in attributes | Missing redaction | Fix SDK/collector pipeline |

---

## 32. Summary

When inspecting traces in Grafana, read data in the right scope:

- **Resource attributes** identify the producer: service, version, environment, instance, Kubernetes, and cloud.
- **Span attributes** describe the operation: HTTP, RPC, database, messaging, peer, and business context.
- **Span events** mark timestamped occurrences in the span's lifecycle, such as exceptions or retries.
- **Span Status** is the UNSET/OK/ERROR tracing state, not an HTTP/RPC status code.

An exception event does not by itself prove operation failure; ERROR status does not require a stacktrace; UNSET does not equal Healthy. HTTP 4xx/5xx must be read alongside Span Kind and semantic conventions. Different service Resources within the same trace are normal.

The investigation workflow should be:

**Open trace → identify Resource producer → read operation attributes → inspect Events/timestamps → check Span Status and protocol codes → compare parent/child → link logs/metrics → verify instrumentation and pipeline.**

Official references:

- [OpenTelemetry — Traces concepts](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Resources](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry — Span status](https://opentelemetry.io/docs/specs/otel/trace/api/#set-status)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry — HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/)
- [OpenTelemetry — RPC semantic conventions](https://opentelemetry.io/docs/specs/semconv/rpc/)
- [OpenTelemetry — Exception conventions](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-spans/)
- [OpenTelemetry — Kubernetes resource attributes](https://opentelemetry.io/docs/specs/semconv/resource/k8s/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Explore traces](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Grafana Tempo — Search](https://grafana.com/docs/tempo/latest/traceql/search/)
- [Grafana Tempo — Trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/)
- [Grafana — Correlations](https://grafana.com/docs/grafana/latest/administration/correlations/)

---
