# Intentionally Breaking Context Propagation and Proving the Fix

This hands-on exercise introduces a controlled fault into a service chain to clearly observe what happens when trace context is not propagated across HTTP or messaging boundaries. After reproducing the break, learners fix the context inject/extract step and use Jaeger v2 to prove the spans reconnect into a single unified trace. The emphasis is on distinguishing exporting spans to Jaeger via OpenTelemetry/OTLP from propagating trace relationships between services: OTLP transports telemetry to the backend, whereas context propagation carries the Trace ID and Span ID from parent operation to child operation.

We use a sample flow where `checkout-api` calls `inventory-service`, which then calls `pricing-service`. When context propagation works, spans belonging to the same request share one Trace ID and valid parent-child relationships. When W3C Trace Context headers are intentionally stripped at a boundary, the downstream service starts a new root trace. The business request still succeeds, yet distributed visibility is fractured. This exercise collects before-and-after evidence rather than relying solely on how many traces appear in the UI.

## 1. Exercise Objectives and Architecture

After this lab, learners can:

- Explain the roles of Trace ID, Span ID, and parent span ID.
- Distinguish OTLP export from cross-service context propagation.
- Reproduce a broken trace context fault at a chosen boundary.
- Recognize when a single business request splits into multiple traces.
- Fix context inject/extract configuration or middleware.
- Prove the fix using trace IDs, parent-child relationships, and span attributes in Jaeger.
- Distinguish propagation errors from sampling, exporter failures, or storage/query delays.
- Inspect both HTTP and asynchronous boundaries when a message broker is involved.

Sample architecture:

~~~text
Client
  |
  v
checkout-api
  |
  | HTTP + traceparent
  v
inventory-service
  |
  | HTTP + traceparent
  v
pricing-service
  |
  v
OpenTelemetry SDK / OTLP
  |
  v
Jaeger v2 Collector pipeline
  |
  v
Trace storage
  |
  v
Jaeger Query / UI
~~~

Services emit spans via the OpenTelemetry SDK or corresponding instrumentation. Jaeger v2 receives traces via OTLP, runs the pipeline, and stores them. Jaeger does not inject Trace IDs into application HTTP requests; context injection and extraction are handled by the SDK, instrumentation libraries, framework middleware, or application adapters.

This lab should run in an isolated development or staging environment. Only drop headers on a designated test hop; avoid modifying shared proxies or production traffic.

## 2. Preparing the Environment and Baseline

Before intentionally injecting the fault, verify the normal flow works. Prepare:

- Jaeger v2 running with the OTLP receiver enabled and a traces pipeline wired to a valid exporter/storage.
- Three sample services with OpenTelemetry instrumentation.
- The same propagator configured on client and server; this lab uses W3C Trace Context.
- Synchronized system clocks to compare timestamps.
- A repeatable way to call the same endpoint with a test request ID.
- Access to Jaeger Query API/UI and service logs.

Record the environment's actual OTLP endpoint. Port 4317 is commonly the default for OTLP/gRPC and 4318 for OTLP/HTTP, though deployments may change ports, bind addresses, or protocols. Do not alter a working endpoint simply because examples show defaults.

Before starting, verify three things independently:

1. A test span from each service exports successfully to Jaeger.
2. The Query service can find the sent trace after normal indexing/refresh delay.
3. Instrumentation creates server and client spans for HTTP calls in the flow.

If the baseline lacks traces, resolve ingest/export/storage issues first. You cannot use a propagation lab to troubleshoot a receiver that is not receiving spans.

## 3. Reviewing W3C Trace Context

W3C Trace Context transmits trace metadata via HTTP headers. The primary header is `traceparent`, with the general structure:

~~~text
version-trace-id-parent-id-trace-flags
~~~

An illustrative value:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Where:

- Version is the format version.
- Trace ID identifies the entire trace and is 16 bytes, typically represented as 32 hexadecimal characters.
- Parent ID is the Span ID of the caller operation and is 8 bytes, typically represented as 16 hexadecimal characters.
- Trace flags carry flags such as sampled.

The `tracestate` header can carry additional vendor-specific information. Do not construct or alter `traceparent` via manual string concatenation in application code. Let the OpenTelemetry propagator perform injection/extraction and format validation.

When service A calls service B:

1. A has an active span.
2. HTTP client instrumentation reads the current context.
3. The propagator injects Trace ID, Span ID, and flags into the carrier/headers.
4. B receives the request.
5. Server instrumentation extracts context before creating the server span.
6. B's server span adopts the received Trace ID and sets its parent ID to A's span.

If either injection or extraction is skipped, B starts an independent trace. The request still reaches B, so functional tests alone may fail to catch the bug.

## 4. Confirming the Baseline with Working Propagation

Call the checkout endpoint once with test data. Wait for the trace to appear in Jaeger, then find it by service, operation, or a Trace ID retrieved from safely configured responses/logs.

In the baseline trace, verify:

- There is a root/server span for `checkout-api`.
- There is a client span representing the call to `inventory-service`.
- There is a corresponding server span inside `inventory-service`.
- There are client/server spans for calling `pricing-service`.
- All spans share the same Trace ID.
- Each server span's parent span ID matches the corresponding client span ID per instrumentation relationships.
- Timestamps and durations are reasonable; child spans fall within the parent request window.
- Service names and operation names are accurate.

Typical relationship:

~~~text
checkout-api: HTTP SERVER
  |
  +-- inventory-service: HTTP CLIENT
        |
        +-- inventory-service: HTTP SERVER
              |
              +-- pricing-service: HTTP CLIENT
                    |
                    +-- pricing-service: HTTP SERVER
~~~

Span names can vary by framework and instrumentation. Compare Trace ID, Span ID, parent ID, span kind, and `service.name` rather than relying on display labels.

Record a baseline Trace ID, expected span count, participating services, and total duration. This forms the evidence set for comparing fault and post-fix runs.

## 5. Intentionally Breaking Context at Exactly One Boundary

Choose a single hop, such as `checkout-api` calling `inventory-service`. In the lab environment, configure a test proxy or HTTP client wrapper to strip `traceparent` and `tracestate` headers on requests crossing that hop. If the system also enables another propagator such as B3, explicitly identify active propagators; the goal is to disable the carrier under test without leaving an alternate header silently propagating context.

Another way to simulate this is temporarily disabling injection on `checkout-api`'s HTTP client instrumentation in a test profile. Do not disable server span creation or the OTLP exporter, because you need spans from both sides to observe the split.

Rules when injecting the fault:

- Apply only to test requests or a dedicated lab route.
- Document the exact hop modified.
- Do not modify multiple services simultaneously.
- Do not strip Trace ID from logs or storage.
- Do not disable the OTLP exporter.
- Keep sampling consistent so missing traces are not confused with dropped traces.
- Keep an immediate rollback mechanism ready after collecting evidence.

If using a proxy, capture request headers before and after the rule in the test environment, without logging credentials or sensitive data. HTTP header names are case-insensitive; verify proxy rewrite logic follows HTTP semantics.

## 6. Resending the Request and Observing Split Traces

Call the same endpoint again with a new request ID. Confirm the business request still flows through `inventory-service` and `pricing-service`, then search Jaeger by service and time range.

When context breaks at `checkout-api` → `inventory-service`, you will observe:

- The first trace contains `checkout-api` and the client span calling `inventory-service`.
- A second trace starts with a new root/server span at `inventory-service`.
- The second trace has a different Trace ID from `checkout-api`'s trace.
- `pricing-service` may continue inside the second trace if `inventory-service` still propagates downstream.
- Total duration seen from `checkout-api`'s trace fails to cover processing beyond the broken boundary.

This indicates a context propagation failure, not necessarily dropped spans during ingestion. Both traces can export and store cleanly, yet their distributed link is severed.

Do not conclude solely from seeing two traces in the UI. One trace might have been sampled differently, queries might miss the time range, or backend indexing might lag. Compare Trace ID and parent ID, and confirm receiver/exporter logs and metrics show no drops.

## 7. Collecting Pre-Fix Evidence

Create a comparison table for the broken request:

| Evidence | Checkout-side trace | Inventory-side trace |
|---|---|---|
| Trace ID | ID A | ID B |
| Root span | checkout server | inventory server |
| Parent context | Has context from client | No parent from checkout |
| Services | `checkout-api` | `inventory-service`, possibly `pricing-service` |
| Export status | Verified | Verified |
| Query visibility | Verified | Verified |

Also collect:

- Request timestamp and test request ID.
- Trace ID A and Trace ID B.
- Span ID of the client span in `checkout`.
- Span ID of the server span in `inventory`.
- `traceparent` value before the boundary and confirmation the header is absent after the test rule.
- Instrumentation logs indicating whether `inventory`'s server span started with a remote parent or a root context.
- Receiver/exporter metrics to rule out ingest failures.

Do not store full request headers if they risk containing tokens or cookies. Record only the necessary trace context fields in the test environment and redact sensitive data.

The decisive evidence is differing Trace IDs and `inventory`'s server span lacking a remote parent matching `checkout`'s client span. This proves trace continuity broke at the chosen boundary.

## 8. Fixing Inject/Extract in the HTTP Client and Server

Restore HTTP client instrumentation or context-injection middleware in `checkout-api`. In `inventory-service`, ensure server instrumentation extracts context from inbound requests before creating the server span.

Conceptual processing order:

~~~text
CLIENT SERVICE
  current active span
       |
       v
  propagator.inject(context, request headers)
       |
       v
  send HTTP request

SERVER SERVICE
  receive HTTP request
       |
       v
  propagator.extract(request headers)
       |
       v
  create server span with extracted parent
       |
       v
  execute handler
~~~

Do not generate a Trace ID in business code to manually "stitch" two traces. Do not hardcode parent Span IDs from logs. The OpenTelemetry SDK must manage context and span lifecycles.

If the framework provides official auto-instrumentation, prefer configuring that instrumentation. Avoid mixing auto-instrumentation with manual server span creation for the same handler, which can produce duplicate spans or misleading span trees.

Verify middleware ordering. If a middleware creates a server span before context extraction runs, that span becomes a root. Extraction middleware must run at the server boundary before handler instrumentation starts the span. On the client side, injection must happen after the active span is set and before the outbound request is sent.

## 9. Propagation Pseudocode Example

Exact API names depend on the language and OpenTelemetry SDK version. The snippet below shows ordering, not copy-paste code for every framework:

~~~text
onIncomingRequest(request):
    parentContext = propagator.extract(request.headers)
    withContext(parentContext):
        createServerSpan(request.route)
        executeHandler()

onOutgoingRequest(request):
    activeContext = currentContext()
    propagator.inject(activeContext, request.headers)
    send(request)
~~~

For W3C Trace Context, propagator configurations on both services must match. If one service extracts only B3 while the other injects W3C `traceparent`, context will not link even though a trace header is present.

Do not overwrite `traceparent` if a request already carries valid context. For requests arriving from untrusted boundaries, enforce a trust policy at the gateway; then let instrumentation create or continue context per that policy.

After fixing, verify `traceparent` appears on test requests and the `inventory` server span has a remote parent. Avoid logging this header in production unless needed; Trace ID/Span ID usually suffice for correlation.

## 10. Verifying Context Propagation Across Multiple Hops

Fixing the first hop is not enough if `inventory-service` calls `pricing-service` through an uninstrumented HTTP client. Rerun the full flow and check every boundary:

| Hop | Client inject | Server extract | Expected outcome |
|---|---|---|---|
| Client → `checkout-api` | Per SDK/client if present | `checkout` server middleware | Root or valid remote parent per caller |
| `checkout-api` → `inventory-service` | `checkout` HTTP client | `inventory` HTTP server | Same Trace ID, accurate parent-child |
| `inventory-service` → `pricing-service` | `inventory` HTTP client | `pricing` HTTP server | Same Trace ID, accurate parent-child |

If the first hop works while the second still breaks, inspect `inventory-service` client instrumentation and `pricing-service` server instrumentation separately. Do not modify all middleware at once; fix one boundary at a time and re-collect evidence.

If services communicate over gRPC, use instrumentation/propagators for gRPC metadata. Do not assume HTTP header middleware handles gRPC metadata automatically. For message brokers, context must be injected into message headers/metadata and extracted on the consumer.

## 11. Handling Asynchronous Boundaries and Fan-Out

In real systems, not every interaction is a synchronous HTTP request. When a producer sends a message, context must be written into the message carrier using the propagator. The consumer extracts context before creating the consumer span.

For a single message:

~~~text
producer span
    |
    | inject trace context into message headers
    v
message broker
    |
    | consumer extract context
    v
consumer span
~~~

With batching or fan-in, a single consumer operation may process messages from multiple distinct traces. Do not fabricate a single parent when semantics disagree; OpenTelemetry span links can be more appropriate to represent relationships with multiple source contexts.

Check that message headers are preserved by serializers, broker connectors, and consumers. HTTP middleware may work properly while context is still dropped across Kafka, queues, or scheduled jobs without dedicated carrier logic.

## 12. Distinguishing Propagation Failures from Sampling and Ingest Failures

Not finding a trace in Jaeger does not mean context propagation broke. There are three distinct failure categories:

| Failure group | Symptoms | Evidence to look for |
|---|---|---|
| Propagation failure | Services produce separate traces, Trace IDs differ, parent missing | Header/carrier not injected or extracted |
| Sampling/filtering | Some spans/traces not recorded even though requests ran | Sampling decisions, trace flags, processor filters, and dropped metrics |
| Ingest/storage failure | Spans created but never reach Query or stored partially | OTLP receiver, exporter retries, storage writes, and query visibility |

W3C trace flags contain a sampled bit, but do not rely solely on that bit to infer the entire pipeline's sampling behavior. The Collector may run filter processors or tail sampling; the backend may also reject writes.

In this lab, keep sampling high for test requests and verify receiver/exporter health before intentionally breaking context. Otherwise, results can be confounded by sampling or storage drops.

## 13. Proving the Fix in Jaeger

After restoring inject/extract, resend the request with a new request ID. Wait for the environment's measured indexing/refresh delay and locate the trace via Query API/UI.

Compare against baseline and fault runs:

| Criterion | Healthy baseline | Intentionally broken | After fix |
|---|---|---|---|
| Trace ID | Single ID end-to-end | Two IDs or multiple independent traces | Single ID end-to-end |
| `inventory` server span | Has parent from `checkout` | Becomes a new root | Has remote parent from `checkout` |
| `pricing` service | Linked in same trace | Linked to split downstream trace | Rejoined in same trace |
| Root duration | Covers synchronous flow | Excludes work past broken boundary | Covers synchronous flow |
| Query result | One complete trace | Multiple disconnected traces | One complete trace |

Detailed checks:

1. Root span belongs to `checkout-api`.
2. `checkout` client span calls `inventory`.
3. `inventory` server span shares the same Trace ID and its parent ID matches the client span.
4. `pricing` client/server spans continue under the same Trace ID.
5. Span statuses, events, and attributes were not stripped by processors.
6. Total duration aligns reasonably with client-measured request time.
7. The trace is retrievable by Trace ID via Query API after backend indexing updates.

Use Trace ID and parent span ID to prove linkage; never rely purely on UI colors or visual row positions.

## 14. Automating Propagation Tests

Turn this exercise into a regression test so propagation does not break silently after framework, proxy, or SDK upgrades.

A test can:

1. Send a request with a unique correlation ID.
2. Collect the Trace ID from response headers/test logs or a test exporter.
3. Verify service A's server span and client span to B.
4. Verify B's server span shares the same Trace ID.
5. Verify parent span ID matches the calling span.
6. Repeat for service C.
7. Assert no unexpected root traces exist for the same request.
8. Run the test through real staging proxies/ingress.

Tests should inspect span structures via an in-memory exporter or telemetry test harness where possible, paired with an end-to-end smoke test to Jaeger validating the OTLP pipeline and Query. Do not rely purely on immediate querying if the backend has indexing lag.

Never reuse a fixed Trace ID across test runs. Each test request needs its own context so results from earlier runs do not produce false passes.

## 15. Troubleshooting When a Fix Still Fails to Link Traces

| Symptom | Possible cause | How to check |
|---|---|---|
| `traceparent` header not sent | Client instrumentation disabled or injection skipped | Check client middleware and outbound carrier |
| Header present but server starts new root | Extraction runs out of order or incompatible propagator | Check server middleware and propagator |
| Same Trace ID but wrong parent relationship | Span created at wrong time or context overwritten | Check active context and span lifecycle |
| HTTP hop works, gRPC hop breaks | Context not injected/extracted via metadata | Check gRPC instrumentation |
| Async consumer starts new trace | Message headers drop context | Check producer inject and consumer extract |
| Only some spans missing | Sampling, processor filter, or exporter failure | Check sampling decision and dropped metrics |
| Trace exists but Query does not show it | Indexing/refresh delay or wrong query filter | Check storage acknowledgement and wait for visibility |
| Trace has multiple root spans | Independent contexts or duplicate instrumentation | Check propagation and duplicate server instrumentation |
| Context leaks across concurrent requests | Unsafe global or thread-local variable | Check context scopes and async context propagation |

Seeing multiple root spans in one trace is not automatically an error: some patterns use span links or multiple roots depending on data assembly. Check application and instrumentation semantics before concluding a bug. For this lab's simple synchronous HTTP flow, downstream server spans should normally have a parent from the upstream client span.

## 16. Checklist to Prove Context Propagation Is Fixed

- [ ] Lab runs in an isolated test namespace/environment.
- [ ] Jaeger v2 OTLP receiver and traces pipeline work before fault injection.
- [ ] Baseline shows a single Trace ID and expected HTTP client/server spans.
- [ ] Exactly one boundary was chosen and documented for breaking context.
- [ ] Only propagation headers/carriers were affected; OTLP exporter remained operational.
- [ ] Fault run shows separate Trace IDs or a downstream root span lacking a remote parent.
- [ ] Receiver/exporter/storage were checked to rule out ingest failures.
- [ ] Client injection and server extraction were restored.
- [ ] Propagators and carriers match on both sides.
- [ ] Extraction middleware runs before creating the server span.
- [ ] HTTP, gRPC, or messaging boundaries were tested over the real transport.
- [ ] Post-fix run produces a single Trace ID across services.
- [ ] Downstream parent span IDs match the corresponding client spans.
- [ ] Trace is found via Jaeger Query after visibility delay.
- [ ] Sampling, attributes, and span counts are checked to verify completeness.
- [ ] A regression test or smoke test covers propagation.
- [ ] Fault injection configuration has been reverted after the lab.

Proof of a successful fix is that post-fix requests produce one unified trace: participating services share the same Trace ID, downstream server spans receive the proper parent context, and the complete trace is queryable in Jaeger v2. OTLP ensures telemetry delivery to the backend per configuration; W3C Trace Context and instrumentation preserve operation relationships across service boundaries. Testing these two mechanisms separately prevents confusing split traces with spans genuinely lost in the ingest/storage pipeline.
