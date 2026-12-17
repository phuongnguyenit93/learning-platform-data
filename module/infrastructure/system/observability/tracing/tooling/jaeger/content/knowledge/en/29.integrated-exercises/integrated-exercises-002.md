# Tracing a Request Across Multiple Services with HTTP Calls and a Database

A request in a distributed system often traverses multiple services before completing. For example, a user sends an order creation request to `checkout`; this service calls `inventory` over HTTP to check stock, then queries PostgreSQL to read and write order data. When a request is slow, looking only at `checkout` logs does not reveal whether time was spent in the HTTP call, in the SQL query, or inside the receiving service itself. Distributed tracing solves this by linking spans into a single end-to-end trace for the request.

This hands-on exercise uses Jaeger v2 as the tracing backend, the OpenTelemetry SDK to create and propagate trace context, OTLP to send telemetry, and a Collector pipeline to process and write spans to storage. You will generate an identifiable request, follow its trace ID across services, inspect HTTP and database spans, read the waterfall in Jaeger, and use durations and parent-child relationships to pinpoint the slow layer.

## 1. Exercise Objectives and Architecture

By the end of this exercise, you will be able to:
- Follow a request from the entry point to downstream services using a single trace ID.
- Distinguish server spans, client spans, and database query spans.
- Identify parent spans, durations, and wait gaps between operations.
- Search for traces in Jaeger Query by service, operation, time range, and trace ID.
- Recognize propagation, instrumentation, sampling, or export errors when a trace is split or missing spans.
- Use traces to form an evidence-backed hypothesis about HTTP latency or database latency.

Illustrative architecture:

```mermaid
flowchart LR
    C["Client"] -->|HTTP| GW["Ingress / API gateway"]
    GW --> CH["checkout service"]
    CH -->|HTTP + trace context| INV["inventory service"]
    CH -->|JDBC / SQL| DB[("PostgreSQL")]
    CH -->|OTLP| COL["Jaeger v2 / OTLP receiver"]
    INV -->|OTLP| COL
    COL --> P["Processors and exporters"]
    P --> ST[("Trace storage")]
    ST --> Q["Jaeger Query / UI"]
```

In the lab, `checkout` handles the main request. It calls `inventory` over HTTP and queries the database. Each service has OpenTelemetry instrumentation. Spans are exported via OTLP to Jaeger v2 or a Collector gateway; the pipeline batches and exports them to storage. Query reads storage to display traces.

You can use a local environment or Kubernetes. When using Kubernetes, services may run across multiple pods and reach each other via Service DNS. What matters in this exercise is the request flow and context propagation, not the replica count.

## 2. Preparing the Environment and Test Data

Prepare the following components:
- Jaeger v2 with an OTLP receiver enabled and a storage backend capable of writing and reading traces.
- OpenTelemetry SDK or auto-instrumentation agent for each service.
- An HTTP endpoint on `checkout` to receive test requests.
- An HTTP endpoint on `inventory` to check stock.
- PostgreSQL or an equivalent database accessible from `checkout`.
- Jaeger UI/Query accessible from your lab workstation.

Use stable service names. For example:

| Service | `service.name` | Role |
|---|---|---|
| Request-receiving API | `checkout` | Creates orders and orchestrates the flow |
| Inventory service | `inventory` | Checks product quantity over HTTP |
| Database | Not an application service | Described through database span attributes |

Attach Resource attributes such as `service.version`, `deployment.environment.name`, `service.namespace`, `k8s.namespace.name`, and `k8s.pod.name` if provided by instrumentation or the Collector. `service.name` should represent the logical service; do not use the pod name because pods change during rollouts.

Choose non-sensitive test data. Create a test SKU with deterministic stock and a distinct business request ID. Do not use real emails, tokens, payment information, or personal data in span attributes.

## 3. Enabling Instrumentation for HTTP and the Database

Applications need to create spans for server requests, HTTP client calls, and database operations. You can use auto-instrumentation or manual instrumentation. Avoid enabling both for the same library if doing so produces duplicate spans.

For HTTP, verify instrumentation on both sides:
- Server instrumentation creates a span when a request enters `checkout` and `inventory`.
- Client instrumentation creates a span when `checkout` calls `inventory`.
- The W3C Trace Context propagator injects `traceparent` into the outbound request and extracts it on the target service.

For the database, JDBC/driver instrumentation can create client spans for SQL operations. Verify that the span includes the database system, operation, namespace, or connection metadata matching your semantic conventions version. Avoid recording passwords, full connection strings, literal SQL parameters, or sensitive data in attributes.

If using Java, the OpenTelemetry Java agent can automatically instrument compatible HTTP clients/servers and JDBC drivers. If using the manual SDK, configure `TracerProvider`, the OTLP exporter, propagators, and framework instrumentation. Library names and support levels depend on framework/driver versions.

Conceptual environment variable example for the `checkout` service:

```text
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=lab
```

This is an OTLP/gRPC example. If using OTLP/HTTP, the endpoint and protocol must match both the receiver and the SDK. Verify the syntax of the SDK in use; some SDKs have a trace-specific endpoint variable. Do not assume every application reads the exact same set of variables.

## 4. Verifying That Jaeger v2 Receives OTLP

Jaeger v2 follows the OpenTelemetry Collector configuration model. The pipeline must enable the OTLP receiver, required processors, and the exporter/storage extension compatible with your distribution. Do not copy a full configuration file from another release without checking whether the components exist in your image.

Before sending requests, confirm:
1. The OTLP/gRPC or OTLP/HTTP receiver is listening on the correct endpoint and port.
2. The Kubernetes Service points to Ready Collector pods with the right `targetPort`.
3. NetworkPolicy, service mesh, or firewall rules allow application services to send telemetry.
4. Collector logs report no missing components, misconfigurations, or startup errors.
5. The exporter can connect to storage and Query reads from the same backend.
6. Jaeger UI/Query is accessible over an authenticated path.

Port 4317 is commonly used for OTLP/gRPC and 4318 for OTLP/HTTP, though deployment configurations may change them. Check the actual Service and receiver instead of relying only on default port numbers.

## 5. Sample Request Flow

Suppose `checkout` provides a test order-creation endpoint and calls `inventory` to check a SKU, then executes a database read query. Logical flow:

1. The client sends an HTTP request to `checkout`.
2. `checkout` server instrumentation creates a server span.
3. `checkout` calls `inventory` over HTTP; client instrumentation creates a client span and injects trace context.
4. `inventory` extracts the context and creates a server span with the same trace ID.
5. `inventory` returns the stock result; the client span in `checkout` ends.
6. `checkout` queries PostgreSQL; JDBC instrumentation creates a database client span.
7. `checkout` completes the response; the server span ends.
8. The SDK exports spans to the OTLP receiver; the Collector processes and writes them to storage.

Example command to send a request (adjust the URL and payload to your lab endpoint):

```bash
curl -i -X POST http://checkout.lab.example/orders \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: lab-order-001" \
  -d '{"sku":"SKU-LAB-01","quantity":1}'
```

`X-Request-ID` is only a business correlation ID for matching logs; it does not replace `traceparent` or the trace ID. If the endpoint requires authentication, use issued test credentials and do not record tokens in reports.

Send one request at a time in the initial step so the trace is easy to find. Record the UTC timestamp, HTTP status, request ID, and service version. Only increase the request count for load testing after verifying the sample trace.

## 6. Following Trace Context Across HTTP

W3C Trace Context uses the `traceparent` header to pass the trace ID, parent span ID, and flags. When `checkout` calls `inventory`, HTTP client instrumentation injects the current context. `inventory` server instrumentation extracts the context and creates a server span belonging to the same trace.

Example header structure (illustrative value):

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Do not hardcode a static header across all requests in production. The SDK must create and manage context lifecycles properly. The illustrative header only helps recognize the format; actual trace IDs and span IDs vary per request.

If `inventory` creates a different trace ID, check the propagator on both services, custom HTTP clients, ingress/proxies, and middleware. Proxies may strip headers if an allowlist does not preserve `traceparent`/`tracestate`. With gRPC, context usually travels through metadata; with message queues, context must be injected into and extracted from the message carrier.

## 7. Reading the Expected Span Tree

A sample trace may have the following logical structure:

```mermaid
flowchart TB
    T["checkout: HTTP POST /orders (SERVER)"]
    T --> H["checkout: HTTP inventory check (CLIENT)"]
    H --> I["inventory: HTTP GET /stock (SERVER)"]
    T --> D["checkout: SELECT inventory/order (CLIENT / DB)"]
```

This is a simplified tree. Frameworks may generate additional spans for middleware, serialization, connection acquisition, or transactions. Database client spans are typically children of the span executing the DB operation. Operation names and attributes depend on instrumentation and semantic conventions.

In Jaeger, open the trace and verify:
- All spans belonging to the request share the same trace ID if it is a synchronous flow with propagation.
- The `checkout` server span covers the request processing duration.
- The HTTP client span falls within the parent server span's time window.
- The `inventory` server span has a parent relationship with the HTTP call from `checkout`.
- The database span falls within `checkout`'s execution window and contains attributes describing the DB operation.
- Status, exception events, and timestamps reflect the request outcome.

Do not conclude there are duplicates merely because multiple spans share the same name or service. A single request can validly perform multiple HTTP/SQL operations. Use span IDs and parent span IDs to distinguish them.

## 8. Finding Traces in the Jaeger UI

You can search by trace ID if the application or logs recorded the ID. If you do not have the trace ID yet, use the service, operation, and a narrow time window to locate the sample request.

Procedure:
1. Open the Jaeger UI for the right environment and backend.
2. Select the `checkout` service.
3. Select the operation corresponding to the order-creation endpoint.
4. Set the time range around when the request was sent, paying attention to timezone.
5. Run the search and open the matching trace.
6. Cross-check the trace ID with logs or the response if the system exposes it.
7. Inspect the `inventory` and database spans in the trace detail view.
8. Save the trace ID, timestamp, and relevant findings in your lab notes.

If the trace does not appear immediately, check sampling, SDK export, Collector accepted/refused spans, exporter errors, storage indexing/refresh delay, and the Query time range. An OTLP ACK does not guarantee the trace is immediately searchable in the UI.

## 9. Reading the Waterfall and Analyzing Timing

The waterfall displays spans along a timeline. Each span has a start time and duration; child spans usually sit inside the parent span's time span. Use the waterfall to identify which operation consumes the most time, keeping in mind that spans may run in parallel or overlap.

Example simulated figures:

| Span | Duration | Interpretation |
|---|---:|---|
| `checkout` server | 420 ms | Total request processing time |
| HTTP client to `inventory` | 85 ms | Downstream call time from the client's perspective |
| `inventory` server | 72 ms | Processing time on the target service |
| Database SELECT | 260 ms | Time the client waited on the DB operation |
| Remaining | About 75 ms | Application logic, middleware, and other overhead, possibly with overlap |

These numbers are illustrative only. Do not mechanically add up the durations of all spans to deduce total latency, because parent spans include child spans and parallel branches can overlap in time.

If the database span accounts for most of `checkout`'s duration, that suggests inspecting the query plan, indexes, locks, connection pool, or database load. A trace only shows client-observed duration; database metrics, logs, and query plans are needed to confirm the internal DB cause.

If the HTTP client span is long while the server span is short, the difference may lie in the network, proxy, queueing, connection setup, or response transfer. Inspect gateway or service mesh metrics and logs for further evidence.

## 10. Analyzing Database Spans

Database instrumentation may record attributes such as database system, namespace/database, operation, collection/table, or query summary depending on semantic conventions and the driver. Attribute names can change across OpenTelemetry versions; inspect your SDK's actual output rather than assuming every field is present.

When reviewing database spans, focus on:
- Operation such as `SELECT`, `INSERT`, or `UPDATE` at a level that does not expose sensitive data.
- Database system and database name if policy permits.
- Duration, status, and exception events.
- Number of queries per request and N+1 patterns.
- Connection pool wait time if instrumentation captures it.
- Correlation with DB CPU, lock waits, slow query logs, and execution plans.

Do not store parameterized SQL literals containing emails, tokens, addresses, or sensitive business data. Prefer query summaries or normalized statements with literal values stripped. Do not attach full connection strings or database credentials to spans.

A long DB span alone does not prove the database engine is slow. Time may include connection waiting, network round trips, proxies, transaction locks, or driver processing. Cross-check with database and pool metrics to separate these components.

## 11. Analyzing HTTP and Database Errors

Run a successful request first to establish a baseline. Then create safe failure scenarios in the lab environment:

- Downstream HTTP returns 404 for a non-existent test SKU.
- `inventory` returns a controlled 503 in the test environment.
- The database rejects a query due to a purposefully designed test schema/permission setup.
- A slow database query bounded by duration and test data.

For each scenario, check:
1. Which spans have an error status and exception events?
2. Does the error appear on the client, server, or database span?
3. Is the trace ID still consistent across services?
4. Do parent span IDs accurately reflect the call relationships?
5. Do application logs share the same timestamp and request correlation ID?
6. Did the Collector receive and export the error spans?

Do not intentionally induce failures on a production database or run table-locking queries. Use fixtures, test schemas, and restricted test accounts. If triggering errors that cause retries, set limits to avoid amplifying load.

## 12. Checking Sampling and Potential Missing Traces

Sampling decides which traces are retained. Head sampling in the SDK decides early; tail sampling in the Collector can retain traces based on errors or latency after observing spans. If a trace does not appear, do not conclude instrumentation is broken before checking the sampling policy.

To keep the lab easy to observe, use a high sampling policy or retain all traces during short, controlled test runs. Do not disable sampling across all of production just to find a single request. When using tail sampling, ensure spans of the same trace are routed to the appropriate sampler so decisions are not made on incomplete data.

Record the sampling policy, expected rate, and dropped/refused span counts. When comparing two environments, verify whether their policies match; otherwise, visible trace counts will not be comparable.

## 13. Checking the Collector Pipeline When Traces Do Not Appear

Follow the telemetry path in order:

| Layer | Evidence to check |
|---|---|
| SDK/exporter | OTLP endpoint, protocol, retries, timeouts, export errors |
| Receiver | Accepted/refused spans, auth, protocol errors |
| Processor | Batch, memory limiter, filter/sampling decisions |
| Exporter queue | Queue utilization, oldest item age, retries, and timeouts |
| Storage | Bulk item errors, disk, shards, indexing latency |
| Query | Backend/index prefix, time range, permissions, and refresh delay |

Jaeger v2 distributions may bundle different components. Verify the actual receivers, processors, and exporters available in your image along with the configuration schema for that exact release. If the Collector receives spans but the exporter fails, traces may not have reached storage yet. If storage has written them but Query reads a different backend, the UI will still show no traces.

## 14. Step-by-Step Hands-On Exercises

**Exercise A — Successful trace across HTTP and database**

1. Send an order creation request with an existing test SKU.
2. Search for the trace by `checkout` and time range.
3. Record the trace ID and identify the `checkout` server span.
4. Identify the HTTP client span and the `inventory` server span.
5. Identify the database span and corresponding operation.
6. Record durations, statuses, and parent relationships.
7. Explain which span takes the most time and what data supports your assessment.

**Exercise B — Lost propagation**

1. In the lab environment, configure a test client or service not to inject trace context.
2. Send a request through `checkout` to `inventory`.
3. Find the traces generated on both sides.
4. Compare their trace IDs and parent span IDs.
5. Re-enable the propagator/instrumentation and rerun.
6. Confirm the spans share the same trace after the fix.

**Exercise C — Slow database**

1. Run a test query with controlled latency in the lab database.
2. Send an order creation request and find the trace.
3. Measure the database span compared to the HTTP span and overall server span.
4. Inspect database metrics or the execution plan.
5. Propose a verifiable change, such as an appropriate index or reducing query count.
6. Rerun the same request and compare before/after traces.

**Exercise D — Downstream HTTP failure**

1. Make `inventory` return a controlled test error.
2. Send a request through `checkout`.
3. Locate the client and server spans with error status.
4. Inspect exception events and log correlation.
5. Restore the service and confirm a new trace succeeds.

## 15. Recording Results and Evidence

Each lab run should record:
- Test ID and business request ID.
- UTC timestamp, environment, namespace, and service version.
- Trace ID and key span IDs.
- Service/operation, duration, status, and parent relationships.
- Redacted database system/operation.
- Collector accepted/refused/exported spans and queue status.
- Sampling policy at the time of the run.
- Screenshots or trace links in a system with appropriate access permissions.
- Bottleneck assessment and corroborating evidence from metrics/logs/database.

Do not include tokens, cookies, connection strings, sensitive SQL parameters, or user payloads in lab reports. A trace ID can open trace data through Jaeger Query; share it according to the environment's access controls.

## 16. Common Errors and Isolation Steps

| Symptom | Possible cause | Next check |
|---|---|---|
| Only `checkout` span visible | Missing downstream client/server instrumentation or lost propagation | `traceparent`, propagator, HTTP client/server instrumentation |
| `inventory` has a different trace ID | Context was not extracted or the service started a new root span | Headers/metadata at the boundary, SDK config |
| HTTP spans exist but DB span is missing | JDBC/driver is uninstrumented or DB operation runs outside context | Agent/SDK compatibility, datasource/driver instrumentation |
| Spans exist but not visible in UI | Sampling, export failure, storage, or Query mismatch | Collector metrics/logs, backend, index prefix, time range |
| Unusually long DB span | Query, lock, pool wait, network, or driver | DB metrics, query plan, connection pool |
| Traces missing randomly per pod | Config drift, different agent version, or NetworkPolicy | Pod revision, env, image digest, endpoints |
| Multiple similar spans | Overlapping instrumentation or multiple valid operations | Span ID, parent ID, instrumentation source |
| Traces arrive late | Batch timeout, exporter queue, consumer lag, or storage refresh | Queue age, retries, indexing latency |

Work from the application to the Collector, storage, and then Query; avoid changing multiple configurations at once. For each hypothesis, pick a check that can refute or confirm it.

## 17. Lab Completion Checklist

- [ ] `checkout` and `inventory` have stable `service.name` values.
- [ ] HTTP server/client instrumentation works on both services.
- [ ] W3C trace context is injected and extracted across HTTP calls.
- [ ] The database driver is instrumented and creates spans for SQL operations.
- [ ] Applications send OTLP to the right Jaeger v2/Collector endpoint.
- [ ] The Collector receives, processes, and exports spans without unexpected errors.
- [ ] Jaeger Query locates traces by trace ID or service/time range.
- [ ] Traces include server, HTTP client/server, and database spans as expected.
- [ ] Parent relationships and durations are explained accurately.
- [ ] Sampling policy and data boundaries are documented.
- [ ] At least one HTTP or database error test was executed in the lab environment.
- [ ] Bottleneck findings are cross-checked with log/metric/database evidence.
- [ ] Reports contain no credentials, PII, or sensitive SQL literals.

## 18. Expected Outcomes

After this exercise, you can open a single trace and follow a request from `checkout` to `inventory`, and then to the database operation. The trace ID shows which spans belong to the same request; span IDs and parent span IDs express relationships; the waterfall shows the duration of each operation; and statuses and exception events pinpoint where failures occur. You also know how to distinguish propagation failures from sampling or export/storage errors.

Jaeger v2 provides cross-service visibility when instrumentation and context propagation are properly configured. To analyze a request involving both HTTP and a database, start with a reproducible test request, confirm the trace ID across each service, read client/server and database spans, and compare durations against metrics and logs from dependent systems. A trace shows where time was spent; data from the HTTP gateway and database help confirm the deeper root cause.
