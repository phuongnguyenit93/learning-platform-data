# Span Names, Services, and Operations in Jaeger Search

Jaeger helps trace a request across multiple services by displaying traces and the spans that compose them. When searching, three concepts need to be distinguished: **service**, **operation**, and **span**. The service indicates which component performed the work; the operation describes the type of work; the span is a specific execution of that operation within a trace.

Jaeger v2 is built on the OpenTelemetry Collector platform. Applications typically send traces via OTLP; the pipeline ingests, processes, and writes the data to a storage backend; the query component reads that same data to serve the Jaeger UI. Therefore, search results depend simultaneously on how applications name and attach attributes to spans, pipeline configuration, sampling, and backend query capabilities.

## 1. Trace, Span, Service, and Operation

A **trace** represents the full journey of a request or job through the system. A trace is identified by `trace_id`. It contains one or more spans sharing the same `trace_id` and connected via parent-child relationships or span links.

| Concept | Meaning | How Jaeger Uses It |
|---|---|---|
| Trace | The entire journey being observed | Groups spans with the same trace ID into one result for timeline viewing |
| Span | A unit of work with start time, end time, and context | Displayed as a bar in the trace; has span ID, parent span ID, name, status, and attributes |
| Service | Logical service producing the span | Determined primarily from the `service.name` resource attribute; appears in the Service list |
| Operation | Type of work performed within a service | Usually taken from the span name (`span.name`); appears in the Operation list after selecting a service |
| Attribute/tag | Data describing the span or resource | Provides context and filters traces when the backend supports querying that attribute |

For example, an order creation request might pass through `api-gateway`, `checkout`, and `payment`. Each service creates its own spans, while properly propagated spans belong to the same trace. One span from `checkout` might carry the operation `POST /orders`, and another child span might carry the operation `orders.validate`.

```text
Trace: 4bf92f... (an order creation request)
|
+-- api-gateway : POST /orders
    |
    +-- checkout : POST /orders
    |   |
    |   +-- checkout : orders.validate
    |   +-- checkout : inventory.reserve
    |
    +-- payment : POST /charges
```

The diagram above illustrates parent-child relationships. In a real trace, spans across services may run in parallel; bar length represents execution duration, and relative position indicates start time. If applications do not propagate trace context across inter-service calls, Jaeger may receive fragmented traces instead of a unified journey.

### Where Does Service Come From?

In OpenTelemetry, `service.name` is a resource attribute describing the logical name of the service emitting telemetry. A resource is attached to spans emitted by the same resource entity. Jaeger uses `service.name` to categorize spans by service. For example:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production
```

In this example, the service displayed in Jaeger is `checkout`. Namespace and environment add context to the resource; they do not automatically become separate services. The service name should remain stable across deployments. Putting pod names, version numbers, user IDs, or request IDs into `service.name` fragments the service list and makes searching difficult.

If a service name is not explicitly configured, the SDK may use a default such as `unknown_service` or a variant containing the process name. When multiple applications use the default value, search results cannot accurately distinguish the span source. Configure `service.name` directly in each service's OpenTelemetry resource.

### Operation Is the Span Name

Operation is typically derived from the span name set by the instrumentation library or application code. This name should describe the action being performed and be stable enough to select in the Operation filter.

Examples of good names:

- `GET /orders/{orderId}` for reading an order by route template.
- `POST /orders` for creating an order.
- `orders.validate` for a business data validation step.
- `payment.authorize` for a payment authorization step.

Avoid constructing span names from per-request values such as `GET /orders/938274`, `load-user-ana@example.com`, or SQL statements with interpolated parameters. High-cardinality names make the operation list unusable, increase storage costs, and can accidentally expose sensitive data. For HTTP, prefer the route template provided by the framework or instrumentation instead of the full URL containing dynamic IDs.

The operation name does not have to be a source code function name, endpoint name, or RPC name. It is the label instrumentation assigns to the span. Two different libraries may name the same type of work differently; inspect actual spans in Jaeger before relying on an operation in a filter.

## 2. Spans and Searchable Attributes

A span typically has the following components:

- `trace_id`, `span_id`, and `parent_span_id` identify the trace and relationships between spans.
- The span name identifies the operation.
- Start time and duration indicate when the span ran and for how long.
- Span kind describes the span's role, such as server, client, producer, or consumer.
- Status indicates whether the span ended normally or with an error.
- Attributes describe the operation's context; events record point-in-time occurrences within the span; links connect the span to other trace contexts when needed.

Useful attributes for service tracing:

| Category | Example Attributes | Purpose |
|---|---|---|
| HTTP | `http.request.method`, `http.route`, `http.response.status_code` | Find requests by method, route, and response code |
| RPC | `rpc.system`, `rpc.method`, `rpc.service` | Analyze RPC calls |
| Database | `db.system.name`, `db.operation.name` | Identify the database engine and operation |
| Error | `error.type`, span status | Isolate failed operations |
| Resource | `service.name`, `service.namespace`, `deployment.environment.name` | Identify the service and environment emitting telemetry |

Exact attribute names depend on the semantic conventions version and instrumentation library. When upgrading instrumentation, verify actual attribute names and data types in spans; do not assume a legacy key is still emitted under the same name. Resource-level attributes describe the telemetry source, while span-level attributes describe a single execution. The Jaeger UI may display both as tags or process tags, but filtering capability depends on the backend and indexing configuration.

Not every attribute is automatically indexed. A backend may support filtering on common tags while not supporting arbitrary search across all attributes. If a tag is visible when opening a span but cannot be filtered on the Search screen, check the query capabilities and index configuration of the backend in use.

## 3. How Data Flows Through Jaeger v2

Jaeger v2 is based on the OpenTelemetry Collector architecture. You can picture the trace flow as follows:

```text
Application and OpenTelemetry SDK
          |
          | OTLP/gRPC or OTLP/HTTP
          v
Jaeger v2: OTLP receiver
          |
          v
Processors: memory control, batching, sampling...
          |
          v
Jaeger storage exporter
          |
          v
Trace storage backend
          |
          v
Jaeger Query and search UI
```

OTLP/gRPC typically uses port `4317`, while OTLP/HTTP typically uses port `4318`. These are common OTLP defaults; in Kubernetes, a Service, Ingress, or Collector configuration may map them to other ports. Verify the endpoint the application actually sends to.

In Jaeger v2 configuration, receivers, processors, and exporters are declared in the Collector's traces pipeline. The storage and query components must both point to a compatible backend. Component names and backend configuration syntax depend on the distribution and deployment setup; do not copy legacy Jaeger configs verbatim without verifying against the running v2 configuration.

Three points directly affect search results:

1. **Ingestion:** the receiver must accept the right protocol and endpoint; the pipeline must have the OTLP receiver enabled.
2. **Processing and storage:** processors can modify, sample, or drop data; the exporter must write spans successfully to the backend.
3. **Querying:** Jaeger Query must read from the same backend that the pipeline writes to. If the two sides use different storage configurations, traces may be ingested yet fail to appear in the UI you are viewing.

Sampling also directly affects searchability. Traces not sampled by the SDK or dropped by processors will not exist in the backend. Not finding a trace is therefore insufficient to conclude the application is not generating spans; check sampling decisions and export status at each stage.

## 4. Searching by Service, Operation, and Tag

The Jaeger Search screen typically lets you select a time range (Lookback), Service, Operation, Tags, and trace duration bounds (Min Duration, Max Duration). Field names or layout may vary by UI version and configuration.

### Search Workflow

1. Choose a Lookback wide enough to cover when the incident occurred. Data older than the retention period cannot be found even with exact filters.
2. Select Service to narrow down traces containing spans emitted by that service.
3. Select Operation to filter the type of work within the chosen service. The operation list usually depends on the selected service and data currently in the backend.
4. Add tags to match traces with specific attributes, such as an HTTP response code or error type, if the backend supports querying that key.
5. Use Min Duration or Max Duration to narrow by trace duration, then open results and inspect the waterfall to pinpoint the slow or failing span.

For example, to investigate failing order creation requests, you can start with Service `checkout`, Operation `POST /orders`, and a tag for response status `500`. Tag input syntax in the UI depends on the version; use the exact format expected by your Jaeger UI. Do not assume legacy tag names like `http.status_code` equal `http.response.status_code` if instrumentation has moved to newer semantic conventions.

### Querying via API

Jaeger Query exposes an API for searching traces. The following example illustrates querying by service, operation, and tag; replace host, port, operation name, and attributes to match your running environment:

```bash
curl -G 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'limit=20'
```

The API's `tags` parameter accepts a URL-encoded JSON object of key–value pairs. The example uses the string value `"500"`; verify the stored data type if the filter does not match. Supported APIs, HTTP ports, and parameters should be checked against the deployed Jaeger Query version.

### Search Results Are Traces

Search returns traces matching the query criteria. A trace can contain many spans from many services and operations. When one span satisfies the filter, results still show the entire trace so operators can see the context before and after that span. Therefore, after opening a trace, check the service and operation names on each row of the waterfall to locate the exact span matching your condition.

For example, filtering by Service `payment` can return a trace that started at `api-gateway`, went through `checkout`, and then called `payment`. This is expected behavior: a trace describes the whole journey, while the filter finds journeys that include work from the selected service.

## 5. Reading the Waterfall to Identify the Span to Investigate

After opening a trace, read the waterfall from the root span down to child spans:

- Identify the root span and the operation of the incoming request.
- Find spans with unusual duration compared to sibling spans of the same type or in the same flow.
- Check the service and operation of slow spans to determine which component owns that work.
- Open span details to inspect status, attributes, events, and process/resource tags.
- Compare start times, durations, and parent-child relationships to distinguish internal processing time from time waiting on downstream dependencies.

A parent span being longer than a child span is normal because the parent can include preparation, internal processing, and waiting on multiple child calls. If child spans execute in parallel, the sum of their durations can exceed the parent span's duration. Use the relationships and time intervals on the waterfall instead of simply adding up every span's duration.

Service and operation names locate the component, but do not by themselves explain the root cause. For example, a long `payment.authorize` span could be caused by a database query, network call, internal lock, or retries. Inspect child spans, attributes, and events to gather concrete evidence.

## 6. Diagnosing Missing Services, Operations, or Traces

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Service missing from list | OTLP not reaching receiver; pipeline disabled; `service.name` missing or inconsistent; trace not stored | Check OTLP endpoint/protocol, receiver and exporter logs, span resource, backend status |
| Service exists but expected operation is missing | Instrumentation not creating span; span name differs from expected; operation only occurred outside selected time range | Open a trace for the service, inspect actual span names, widen Lookback, and check instrumentation code |
| Span exists but tag filter returns no results | Wrong attribute name or type; tag is on resource instead of span; backend does not index that key | Open span details to inspect actual data, verify semantic conventions and storage query capabilities |
| Trace contains only some services | Lost trace context; a service not exporting spans; sampling or processor dropped spans; collectors processing inconsistently | Check propagation, sampling, export logs, and pipeline configs across involved services |
| Trace not found in expected time range | Wrong Lookback; retention deleted data; clock skew across machines; trace not yet written | Expand time range, check retention, time sync, and storage write logs |
| Service/operation appears as many near-duplicate entries | Names vary by pod, version, ID, or dynamic URL | Standardize `service.name` and span names; move variable values into selective attributes |

When a query returns no results, check from the outside in: time range and filters; actual service and operation names; whether spans reached the receiver; whether the pipeline dropped spans; whether the exporter wrote successfully; and whether Query reads from the right backend and index. Checking stage by stage separates naming mistakes from collection errors, storage failures, and query limitations.

Do not place tokens, passwords, personal data, or sensitive content into span names or attributes. Traces are often accessible to multiple operational teams and may be retained longer than application logs. Record only attributes needed for investigation while adhering to the system's data redaction policies.

## 7. Hands-On Exercise: Finding Slow Order Creation Requests

Suppose users report that creating an order occasionally takes a long time. Perform the following steps in Jaeger:

1. Select a Lookback covering when users experienced the issue, such as the last hour.
2. Select Service `checkout` and Operation `POST /orders` after confirming these names exist in the data.
3. Set Min Duration to focus on traces slower than your team's investigation threshold. If looking for failing requests, add a response status code tag matching the actual attribute.
4. Open a resulting trace, locate the `checkout` span with high duration, and inspect its child spans.
5. If time is concentrated in the `payment` call, inspect spans of the `payment` service; if concentrated in `inventory`, inspect the corresponding call.
6. Record the trace ID, service, operation, span ID, duration, and relevant attributes to correlate with logs or metrics.

During the exercise, try removing the Operation filter and searching again by Service. If traces appear, the actual operation name may differ from your initial assumption. Next, open a span and compare the actual attribute names with the tag key you used. This exercise validates naming conventions, instrumentation data, and backend searchability together.

## 8. Pre-Reliance Checklist for Search Results

- Every service has a stable `service.name` distinct from other services.
- Span names describe the type of work without containing per-request IDs or variable data.
- Trace context is propagated across inter-service calls.
- The OTLP receiver accepts the right protocol and endpoint; the traces pipeline connects receiver, processors, and exporter.
- Sampling fits investigation goals; operators understand which traces may be dropped.
- Jaeger Query reads from the right backend; retention and indexing satisfy query needs.
- Filter tags exist in spans/resources with the exact expected name and data type.
- The search time range covers the incident time and component clocks are synchronized.

When these conditions are met, Service narrows down the component, Operation selects the type of work, and spans and attributes provide execution-level evidence. Combining Search filters with the waterfall lets you trace the root cause of latency, errors, or broken traces in distributed systems.
