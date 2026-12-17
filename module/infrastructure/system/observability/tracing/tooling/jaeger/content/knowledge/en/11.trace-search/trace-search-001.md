# Selecting Service and Operation in the Search Interface

When investigating a request in Jaeger, the first step is usually selecting the right **service** and **operation** in the search interface. The service indicates which component created the span; the operation indicates the specific action recorded within that service. Choosing these two criteria accurately narrows down the trace list before adding a time range, tags, or duration filters.

In Jaeger v2, applications typically send spans using OpenTelemetry/OTLP. A span's resource provides the service identity, specifically `service.name`; the operation name is usually represented by the span name. Jaeger stores traces in the configured backend, and the Query Service provides the list of services, operations, and search results to the UI. Therefore, the options in the interface reflect ingested data that is still available in storage, not a list of every workload currently running in Kubernetes.

## 1. How do service and operation differ?

### Service

A service is the name of the component that creates spans. With OpenTelemetry, this name usually comes from the `service.name` resource attribute. For example:

- `api-gateway`
- `order-service`
- `payment-service`
- `inventory-service`

One service can create multiple types of spans for HTTP servers, HTTP clients, databases, messaging, or internal tasks. All spans sharing the same `service.name` resource are normally grouped under the same service in Jaeger.

Service names should be stable and follow a consistent naming convention across environments. Avoid naming per request or embedding user IDs into `service.name`, as this bloats the service list and makes filtering difficult. Use dedicated resource attributes such as `deployment.environment.name`, `service.namespace`, and `service.version` to describe the environment, logical group, and version.

### Operation

An operation is the span name describing an action performed by a service. For example, in `order-service`, operations might be:

- `GET /orders/{orderId}`
- `POST /orders`
- `load-order`
- `SELECT orders`
- `publish order-created`

Operation names are usually derived from the span name. With HTTP instrumentation, the name may be based on the HTTP method and normalized route; with databases or messaging, the name depends on the instrumentation and semantic conventions. Two applications may name operations differently for similar actions, so you should inspect actual data rather than assuming names always follow a fixed pattern.

| Field | Description | Example |
|---|---|---|
| Service | Component creating the span | `order-service` |
| Operation | Action name of the span | `POST /orders` |
| Span kind | Role of the span in communication | `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER` |
| Resource attributes | Metadata of the service/process/workload | `service.version=1.8.0` |
| Span attributes | Metadata of the specific operation | `http.request.method=POST` |

Service and operation are two distinct search criteria. Selecting the service first narrows the operation list to actions related only to that component. Selecting an operation helps find traces containing the specific action under investigation.

## 2. Where does the service list in the interface come from?

When opening the Jaeger UI Search page, the service list is fetched from the Query Service. The Query Service queries the storage backend for services that have queryable trace data. Depending on the backend, indexes, retention, and deployment setup, the list may reflect data within a specific retention or lookback window.

This leads to several important points:

- A newly deployed service that has not yet sent spans successfully may not appear yet.
- A service that previously sent traces may remain in the list even if its current workload has stopped, as long as data still exists in storage/index.
- Services from other environments may appear if multiple environments write to the same backend without an environment filtering convention.
- A service may disappear from results after its data expires past retention or indexes are updated according to backend policies.
- If `service.name` is missing or left at a default value, the service may appear under a name like `unknown_service` depending on the SDK and recorded data.

Therefore, the service list is a catalog based on stored telemetry, not Kubernetes service discovery. If you do not see the service you are looking for, check `service.name` in the application, the OTLP export path, the ingest pipeline, storage, and which environment the Query Service is reading from.

## 3. Selecting a service in the Jaeger UI

Basic workflow in the Search interface:

1. Open the Jaeger UI for the right environment or cluster.
2. Navigate to the Search page or section.
3. Open the **Service** dropdown list.
4. Select the service creating the spans to investigate, for example `order-service`.
5. Wait for the interface to load the corresponding operation list if the UI implements service-dependent loading.
6. Select an operation, or leave it blank if you want to search broadly within the service.
7. Choose a time range and add any required filters.
8. Run Search to view matching traces.

Button names, layouts, and control positions may vary across Jaeger UI versions or Jaeger v2 distributions. Locate the Service, Operation, and Search fields according to the running interface; the querying principle remains selecting the service first, then narrowing down by operation and other criteria.

### Choosing the right service when multiple similar names exist

In multi-team environments, you may see names like `order`, `order-service`, `orders-api`, or `order-service-v2`. Before selecting, cross-check against the `service.name` resource attribute in spans and the application team's naming convention.

If the same logical service has multiple versions, keep one stable `service.name` and differentiate versions via `service.version`. If every version is given its own service name, operation lists and queries become fragmented, making it difficult to analyze trends across deployments.

### Service does not appear in the dropdown

Check in order:

- Is the application creating spans?
- Does the resource have a valid, non-empty `service.name`?
- Is the OTLP exporter sending to the right Jaeger v2 receiver?
- Are the receiver, processor, and storage exporter functioning properly?
- Is the Query Service pointing to the same storage that ingest is writing to?
- Is the data still within retention and are indexes ready?

If needed, send a test request and inspect the trace's resource via the Query API or a log exporter. Do not arbitrarily rename a service just to make it appear in the dropdown; first verify which `service.name` the data is actually being recorded with.

## 4. Selecting an operation after choosing a service

The operation list is typically queried based on the selected service. The Jaeger Query API commonly has the endpoint `GET /api/operations?service=...` to list operations for a service. The UI uses this result to populate the operation selector.

For example, when selecting `order-service`, the list might include:

| Operation | Possible meaning |
|---|---|
| `GET /orders/{orderId}` | Handling an HTTP request to read an order |
| `POST /orders` | Creating an order |
| `load-order` | Internal operation to load an order |
| `SELECT orders` | Database query recorded by instrumentation |
| `publish order-created` | Publishing an event or message |

The actual list depends on the span names generated by instrumentation and the stored spans. It does not necessarily contain only HTTP endpoints. A service can have operations for databases, messaging, and background jobs.

### When to select a specific operation?

Select an operation when you already know the failing or slow action, such as `POST /orders`. This reduces the number of returned traces and focuses on a single execution path.

To investigate an issue whose location is still unclear, you can leave the operation set to all/unselected if the interface supports it. Search broadly within the service first, inspect which operations appear in traces, and then narrow down. Do not select an operation too early if you do not yet know which service contains the failing span.

### Operation does not appear as expected

Common causes:

- Instrumentation names the span differently from what the operator expected.
- The service changed routes or frameworks and the old operation name is no longer generated.
- Spans were not exported or were dropped by sampling/filters.
- The operation only appears in another environment or time range.
- The Query Service is reading a different storage backend than the one the application writes to.

Open a recent trace of the service, inspect the span name and `service.name` resource attribute, and use those exact values to search. For HTTP, prefer normalized routes like `/orders/{orderId}` instead of URLs containing specific IDs if instrumentation supports it; low-cardinality span names are easier to search and aggregate.

## 5. Combining service and operation with search filters

Service and operation are usually just the first two criteria. To find the exact traces, combine them with time range, tags, and duration.

| Filter | Purpose | Example |
|---|---|---|
| Service | Select component creating spans | `order-service` |
| Operation | Select action within the service | `POST /orders` |
| Lookback/time range | Limit when traces start according to the query | Last 1 hour or custom time range |
| Tags | Filter by backend-supported span/resource attributes | `http.response.status_code=500` |
| Min duration | Only return traces longer than the threshold | `500ms` |
| Max duration | Only return traces shorter than the threshold | `5s` |
| Limit | Limit number of traces returned | `20` |

Filter names, units, and tag input syntax may vary by UI version. Read the help labels of your active interface and the corresponding API reference. A tag is only searchable if instrumentation sent the attribute and storage/query supports filtering on it.

### Time range and lookback

Lookback is a window looking backward from the current query time in interfaces that support presets. For example, choosing the last 1 hour restricts the trace set to that interval. Some versions allow entering custom start/end timestamps.

If a request started before the selected window but finished inside it, the trace may not be returned when the query filters by start time. When investigating long traces or requests near window boundaries, extend the window earlier.

### Duration filter

The duration filter does not replace the time range. Time range limits when a trace starts; min/max duration limits trace length. For example, a trace that started within the last hour but lasted 800 ms will be excluded if `min duration` is set to 1 s.

Do not sum span durations to calculate overall trace duration. Parallel spans can overlap; trace duration is determined by the span coverage from the earliest start timestamp to the latest end timestamp in the trace data.

### Tags and attributes

Tags help find traces by criteria such as status, HTTP status code, database type, or instrumented business attributes. Key names depend on semantic conventions and instrumentation versions. For example, `http.response.status_code` may be used in data following newer conventions; legacy systems may use different keys. Open a span to verify actual attribute names before filtering.

Avoid using high-cardinality tags or sensitive data as general search filters. Request-specific IDs are useful for cross-referencing a known trace, but are not always suitable as general search criteria.

## 6. Example: finding traces for an order creation error

Suppose a user reports that order creation failed within the last 10 minutes. A controlled search approach:

1. Select Service `order-service`.
2. Select Operation `POST /orders` if this operation exists in the list.
3. Set lookback to about 10 minutes or a time range covering the error timestamp.
4. If you know the error returned HTTP 500 and the corresponding attribute was recorded, add a tag filter for the status code.
5. If you only care about slow requests, set min duration to the threshold under investigation.
6. Choose a moderate limit to avoid returning too many traces.
7. Run Search and open a matching trace to inspect spans, status, and downstream services.

If no results are returned, remove tags and duration first, then widen the time range. Next, verify the actual service and operation in the data. An overly strict filter can exclude valid traces even when they are stored.

## 7. Using the Query API to verify service and operation lists

Besides the UI, you can call the Query API to verify the catalog that the UI uses. Common endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /api/services` | List services with queryable data |
| `GET /api/operations?service=...` | List operations for a service |
| `GET /api/traces` | Search traces by service and other criteria |
| `GET /api/traces/{traceID}` | Retrieve a trace by ID |

Example checking services:

```bash
curl -sS http://localhost:16686/api/services
```

Example fetching operations for `order-service`:

```bash
curl -sS --get http://localhost:16686/api/operations \
  --data-urlencode 'service=order-service'
```

Example searching traces by service and operation:

```bash
curl -sS --get http://localhost:16686/api/traces \
  --data-urlencode 'service=order-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'limit=20'
```

The Query API commonly also supports `start`, `end`, `minDuration`, `maxDuration`, and `tags`. In the Jaeger Query API, `start` and `end` typically use Unix microseconds; do not pass Unix nanoseconds from OTLP directly into these parameters. `tags` is typically represented as a URL-encoded JSON object. Illustrative example:

```bash
curl -sS --get http://localhost:16686/api/traces \
  --data-urlencode 'service=order-service' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'limit=20'
```

These examples assume the Query Service is accessible at `localhost:16686` and requires no additional authentication. In Kubernetes, you can port-forward to the query Service; in environments with a gateway, TLS, or authentication, adjust the URL and headers accordingly. Endpoint names, parameters, and response schemas should be checked against the deployed Jaeger v2 version.

## 8. Service and operation in multi-service traces

A trace can contain spans from multiple services. For example:

```text
api-gateway
  └── order-service
        ├── inventory-service
        │     └── inventory-db
        └── payment-service
              └── payment-db
```

When searching by `order-service`, the results are traces matching the service/operation criteria according to how the Query Service indexes them. After opening a trace, you can see spans from downstream services. If you need to investigate an error in `payment-service`, select that service and its corresponding operation to find traces containing the action you need to examine.

The service receiving the initial request is not necessarily the one causing the error. A trace might show the root span at `api-gateway`, while the slow or failing span is in `payment-service` or a database. Inspect the entire trace and parent-child relationships before drawing conclusions.

### When downstream services do not appear in results

Check context propagation. If `traceparent` is lost between two services, the downstream service may start a new trace ID. In that case, searching by the upstream service will not necessarily return downstream spans within the same trace tree. Additionally, the downstream service may be sampled out, uninstrumented, or failing to export.

## 9. Naming conventions that make searching easier

The quality of service/operation lists depends on how instrumentation names them:

- Use a stable, recognizable `service.name` that is consistent across instances.
- Use `service.namespace` to group services by logical domain if needed.
- Use `deployment.environment.name` to distinguish production, staging, and development rather than duplicating service names per environment.
- Give spans meaningful, low-variance names; for HTTP, prefer route templates rather than URLs containing specific IDs.
- Do not put user IDs, order IDs, trace IDs, or timestamps into span names.
- Keep operation names consistent across deployments to compare traces over time.
- Use span attributes to store request-specific information instead of creating a separate operation for each value.

For example, `GET /orders/{orderId}` is a more stable operation name than `GET /orders/987654`, because the latter creates a different operation for every order. Stable names keep the operation dropdown concise and make data easier to aggregate.

## 10. Diagnosing when dropdowns or search results are incorrect

| Symptom | Possible cause | How to check |
|---|---|---|
| No services in dropdown | No traces ingested yet, wrong storage, retention, or query backend error | Call `/api/services`, check ingest and storage |
| Service exists but has no operations | Span name not recorded, query endpoint error, or service has no matching spans | Call `/api/operations?service=...`, open a sample trace |
| Service appears multiple times with similar names | Inconsistent `service.name` or environment appended to name | Inspect resource attributes and standardize names |
| Operations have per-request IDs | Span name uses dynamic URLs or variable data | Use route templates/stable operation names |
| Search returns empty | Time range, operation, tag, or duration is too strict | Remove filters step by step and widen time range |
| Trace only has partial services | Sampling or broken context propagation | Check trace ID, `traceparent`, and export per service |
| Old services still appear in the list | Historical traces remain in storage/index | Check retention and time range |
| UI fails to load lists | Query Service, gateway, API path, or authentication error | Call API endpoints directly and inspect query logs |

Diagnostic workflow:

1. Call `/api/services` to confirm the Query Service returns the list.
2. Pick a known service and call `/api/operations?service=...`.
3. If the lists are accurate but the UI does not display them, check browser requests, gateway paths, and API errors.
4. If a service is missing, check `service.name` in new traces and the ingest/storage pipeline.
5. If an operation is missing, open a trace for the service and read the actual span name.
6. If search is empty, clear tags/duration, widen the time range, then re-add criteria one by one.

## 11. Practice: finding service and operation in a local environment

Suppose the Jaeger v2 query endpoint is published on the host at `127.0.0.1:16686` and the application has already sent traces over OTLP.

1. Open `http://127.0.0.1:16686`.
2. Select Search.
3. Open Service and choose `order-service`.
4. Observe the Operation list loaded for the service.
5. Select `POST /orders` if that is an actual operation of the application.
6. Choose a lookback wide enough to cover your test requests.
7. Run Search and open a trace.
8. Verify the trace ID, root span, operation, `service.name` resource attribute, and downstream spans.
9. If the operation is missing from the dropdown, open a trace via the Query API or search broadly within the service to see the real span name.
10. Try removing the operation filter to compare result counts and confirm the filter is working as expected.

If the UI is exposed behind an Ingress or reverse proxy, the URL may have a different base path. Use the URL provided by your deployment and ensure `/api/...` requests are properly forwarded to the Query Service.

## 12. Key principles to remember

- Service usually comes from the `service.name` resource attribute; operation usually comes from the span name.
- Service and operation lists reflect stored and queryable telemetry, not a list of running workloads.
- Select service first to narrow the operation list; select operation when you know the action to investigate.
- You can leave operation unselected to search broadly within a service if the UI supports it.
- Combine service/operation with time range, tags, min/max duration, and limit to narrow results.
- If dropdowns are empty, check the Query API, storage, retention, and resource/span names before changing configuration.
- Use stable service and operation names; put environment/version in separate resource attributes.
- In multi-service traces, the selected service may only be one link in the chain; open the trace to view the full path and pinpoint where errors originate.
- Verify UI behavior and API parameters against your running Jaeger v2 version.

Selecting the right service and operation is the foundation for effective trace searching in Jaeger. Use `service.name` to identify the span-producing component, use the span name to select the action, then combine with time range and other filters. When service/operation names are standardized and the Query Service reads from the right storage, the search interface narrows data faster and leads directly to the right traces for analysis.
