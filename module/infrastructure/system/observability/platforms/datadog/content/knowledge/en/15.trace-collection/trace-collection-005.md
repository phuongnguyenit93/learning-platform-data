# Propagating Context Over HTTP and W3C Trace Context

Two services both emit traces, yet a single request appears as two separate trees. HTTP still returns success and logs exist on both sides, but an investigator cannot navigate from the dependency call operation to the receiving handler operation. One possibility to check is that context was not propagated or was interpreted incompatibly.

Context propagation tells the receiver how the work relates to the sender's work. Over HTTP, that information typically rides in headers using formats supported by both sides. **W3C Trace Context** standardizes the `traceparent` and `tracestate` headers so compatible systems can exchange tracing context.

This lesson explains the structure, the inject/extract lifecycle, and how to verify it in Datadog APM. The IDs in this lesson are synthetic values for learning; do not use them as hardcoded IDs for every request.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish trace context from service tags, request IDs, and authentication info.
- Read the fields of `traceparent` version 00.
- Explain the role of `tracestate` and the limits of the sampled flag.
- Describe the relationship between an HTTP client span and an HTTP server span.
- Locate context-loss boundaries in tracers, async code, proxies, or format settings.
- Identify cross-origin conditions when propagating from a browser.
- Verify a request across multiple services without manually altering IDs.

You should understand that a trace consists of multiple spans, instrumentation creates the data, and an Agent or receiver forwards it. You do not need to modify headers on production requests for these exercises.

## 2. What Is Context in a Single Execution?

Trace context carries information enabling tracing identity and relationship linking via supported mechanisms. It is not the entire business state of the request.

| Information | Purpose | Cannot Replace |
| --- | --- | --- |
| Trace ID | Identifies the trace | User identity or access permissions |
| Span ID | Identifies an operation in the trace | Service name or route |
| Parent relationship | Links current operation to prior operation | Inferring causality from timing alone |
| Trace flags and state | Carries tracing state per format | Mandatory permission to retain every span |
| `env`, `service`, `version` | Describes source and release | Context of one specific execution |
| Application Request ID | Reference code per application contract | W3C context without explicit conversion |

Matching `service` and nearby timestamps help narrow scope, yet do not automatically create a trace relationship. Matching request IDs in logs also do not mean two tracers used the same trace context.

## 3. From Sender Span to Receiver Span

An illustrative structure:

```text
Trace T
└─ checkout-api: receive POST /orders
   └─ checkout-api: HTTP client calls payment-api
      └─ payment-api: HTTP server receives request
         └─ payment-api: process payment
```

When instrumentation creates an HTTP client span, the injected context on the request should reflect that outgoing span. The receiving HTTP server extracts the context and creates a new server span with the appropriate relationship.

```mermaid
sequenceDiagram
    participant A as checkout-api
    participant C as HTTP client instrumentation
    participant P as Proxy / gateway if present
    participant B as payment-api instrumentation
    A->>C: Call dependency in current context
    C->>C: Create client span and inject context
    C->>P: HTTP request + trace headers
    P->>B: Forward per policy
    B->>B: Extract remote context, create server span
    B-->>A: HTTP response
```

### Keep trace ID, generate a new span ID

In a single-trace model, related operations share a trace ID. Each new span gets its own span ID. The server span does not reuse the client's span ID as if both sides were the same operation.

`parent-id` in the header references the propagated sender span, not an immutable value representing the root span of the entire trace.

If an instrumented proxy or gateway creates its own span, downstream relationships and headers may reflect that intermediate hop. Check the actual topology.

## 4. Structure of traceparent Version 00

A syntactically valid synthetic header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Split into parts:

```text
00
-
4bf92f3577b34da6a3ce929d0e0e4736
-
00f067aa0ba902b7
-
01
```

| Part | Length in Version 00 | Role |
| --- | --- | --- |
| `version` | 2 hex characters | Format version |
| `trace-id` | 32 hex characters | 16-byte trace ID |
| `parent-id` | 16 hex characters | 8-byte sender span ID |
| `trace-flags` | 2 hex characters | Tracing flags per format definition |

A version 00 header value has a total length of 55 characters under this structure. HTTP header names are case-insensitive; values must follow the standard's and propagator's formatting rules.

### Conditions to note

For version 00, hex fields and delimiters must match the structure; an all-zero trace ID or parent ID is invalid. Do not use `ff` as a valid version.

A compliant propagator must handle valid and invalid inputs per the corresponding rules. For unknown versions, do not apply a custom parser that only understands 00 and guesses the rest.

Let supported propagation libraries handle parsing, validation, and ID generation. The table above is for reading and diagnostics, not an invitation to reimplement the standard yourself.

## 5. The Sampled Flag Does Not Guarantee All Data Appears

In the example, `01` has the sampled bit set. An example `00` leaves that bit unset. This flag carries part of a sampling decision or intent per the tracing model.

Do not conclude:

```text
sampled = 1
→ every span is guaranteed to be indexed and fully kept at every destination.
```

Data availability still depends on:

- Whether instrumentation actually creates spans.
- Whether exporters, Agents, and networks are functioning.
- Downstream collection, processing, or retention policies.
- Retention windows and viewer permissions.
- Interoperability configuration between tracing systems.

Similarly, do not manually set or alter the flag to force the other side to collect everything without understanding policy. Headers are not a resource-granting mechanism.

When investigating missing traces, the sampled flag is one piece of evidence to read, not the sole explanation.

## 6. tracestate Adds Tracing-System-Specific State

`tracestate` carries vendor-specific state entries according to the standard's rules. A synthetic shape example:

```http
tracestate: vendor1=opaque-value,vendor2=another-value
```

Its contents support interoperability across tracing systems. It is not a place for applications to arbitrarily write secrets or business payloads.

### traceparent and tracestate play different roles

- `traceparent` provides the foundational structure to identify the trace and sender span.
- `tracestate` adds state from participating tracing systems.

Keeping `traceparent` while dropping `tracestate` may leave parts of the basic relationship intact in some cases, yet does not guarantee all vendor or sampling semantics remain intact.

Do not assemble or edit a Datadog entry by guesswork. Use the appropriate tracer's propagator to manage state compatibly.

Entry ordering, limits, and syntax matter. Proxies or applications should not treat it as an unbounded free-form string to append to indefinitely.

## 7. Baggage Is a Different Mechanism

W3C Trace Context does not define `traceparent` as a bag of arbitrary business attributes. You may encounter a `baggage` header in a separate SDK-supported propagation mechanism.

Separate:

```text
Trace context:
Links tracing relationships and carries corresponding state.

Baggage:
Key-value pairs propagated via a separate mechanism.

Span attributes:
Information recorded on a single span.
```

Attaching an attribute to a span does not make it baggage. Having baggage also does not automatically prove every value is stored as an attribute in Datadog.

If used, choose bounded, authorized, and necessary data. Do not pass tokens, passwords, payment info, or unnecessary personal data in metadata across multiple services.

This lesson needs only trace context to connect HTTP requests; it does not require adding baggage.

## 8. Injecting and Extracting at the Right Time

### Sender side

When an outbound HTTP call occurs:

1. Determine the current operation's context.
2. Create a client span if that is the instrumentation model.
3. Inject the outgoing operation's context in configured formats.
4. Send the HTTP request.
5. Record the result and finish the client span per proper lifecycle.

### Receiver side

When a request arrives:

1. Read context from supported and accepted headers.
2. Validate using the propagator.
3. Create a server span with the proper relationship, or start a new root depending on the case.
4. Activate context within the processing scope.
5. End the span and close the scope properly when work finishes.

Pseudocode illustrating intent:

```text
# Pseudocode, not a specific API.
remoteContext = propagator.extract(request.headers)
serverSpan = tracer.startServerSpan(remoteContext)

with tracer.activate(serverSpan):
    try:
        handleRequest(request)
    catch error:
        recordErrorAccordingToContract(serverSpan, error)
        throw error
    finally:
        serverSpan.end()
```

Real APIs may manage parts of this automatically. Do not add a manual server span on top of working HTTP instrumentation just to match the pseudocode shape.

## 9. Automatic Propagation and Where Manual Additions Are Needed

Supported HTTP client/server instrumentation can handle inject/extract automatically. In those cases, check configuration and versions before writing headers manually.

Cases that may need manual additions:

- Custom HTTP clients or unsupported libraries.
- Wrappers holding or building requests in ways integrations do not cover.
- Passing work across threads or futures where context is not linked.
- Gateways with custom policies for forwarding or starting context.

Use supported propagation APIs; do not copy a header from an earlier request into all subsequent requests.

### When rebuilding request objects

One middleware may inject the right headers, after which another layer constructs a new request object copying only an allowlisted set of headers. Context is lost at the later layer even though the first tracer did its job.

Inspect the request at the actual outbound wire boundary and at the receiver, not only an intermediate object before other middlewares run.

### Async needs valid local context before inject

If the HTTP call executes on another thread where current context was lost, the client may start a new trace. The headers remain valid, yet fail to link back to the original request.

Fix in-process context passing via tracer mechanisms before concluding a proxy stripped the headers.

## 10. Interoperability Between Datadog and W3C

A deployment may use W3C `tracecontext`, Datadog headers, or multiple formats during migration/interoperability per tracer capabilities.

Datadog headers you may encounter include:

```text
x-datadog-trace-id
x-datadog-parent-id
x-datadog-sampling-priority
```

They do not share the exact wire representation of `traceparent`. Do not manually convert part of a hex ID to decimal and assume you satisfied all interoperability rules, especially when long IDs and vendor state are involved.

### Both sides must align

| Side | What to Confirm |
| --- | --- |
| Sending tracer | Which formats are injected under effective configuration? |
| HTTP middleware/proxy | Which headers are preserved, rewritten, or stripped? |
| Receiving tracer | Which formats are extracted and in what precedence order? |
| Multi-format setup | Are simultaneously received contexts consistent? |

Configuration variable names and defaults can vary by language and version. Do not take one tracer's configuration and assume every runtime uses the same choices.

### Multiple formats do not fix every failure automatically

If two header sets carry inconsistent contexts, the receiver may prefer one format or behave differently. Behavior must be verified on the exact version.

When migrating, plan for old and new services, trigger a lab request, and cross-check the trace tree. Do not disable all existing production formats just to test an unverified assumption.

## 11. Proxies and Gateways Must Be Treated as a Boundary

An uninstrumented proxy may need to forward headers per policy. An instrumented gateway may extract, create its own span, and then inject new context for the next hop.

Understand the gateway's role:

```text
Forward headers largely intact per policy?
Or participate in tracing with its own span?
Or intentionally restart context at a trust boundary?
```

Do not assume modified headers are an error if the gateway legitimately becomes a hop in the trace. Downstream parent IDs may differ while the trace ID stays consistent.

### Configurations that commonly break context

- Header allowlists missing required propagation headers.
- Middleware stripping unrecognized headers.
- Retried requests rebuilt without original headers.
- Load balancers or proxies with differing policies across routes.
- A gateway injecting its own context from the wrong active span.

Send a lab request along the real network path. Calling the service directly and succeeding does not prove the path through the gateway preserves context.

## 12. From the Browser: Cross-Origin Has Specific Conditions

If browser-side instrumentation is configured to propagate context to the backend, check the SDK, allowed URL list, and corresponding cross-origin policies.

Tracing headers should not be sent by default to every hostname a web page calls. Restrict allowed targets based on need and configuration options.

### CORS affects the request, not just reading the response

Adding non-simple headers on a cross-origin request can trigger a preflight. The backend or gateway must allow the origin, method, and corresponding request headers per policy.

`Access-Control-Expose-Headers` governs which response headers scripts can read; it does not replace `Access-Control-Allow-Headers` for permitting request headers in preflight.

If the SDK does not target that URL for propagation or preflight fails, both frontend and backend having data does not ensure a shared trace.

### Do not force across unintended boundaries

Do not open CORS to all origins or forward trace context to third parties just to make a trace tree look continuous. Choose authorized paths and verify according to the SDK and application policy.

RUM-to-APM correlation also has separate conditions around configuration, retained data, and permissions. This lesson focuses on HTTP context propagation.

## 13. Trust Boundaries and Invalid Input

External trace context is untrusted input. It does not prove the caller is trusted and does not replace API authentication.

An organization may choose to accept remote parents, restrict propagation targets, or start a new context at a boundary per product capabilities. Document those choices because they affect how traces are read.

### What to verify

- Malformed headers do not cause unintended application errors.
- All-zero IDs or invalid data are handled properly by the propagator.
- Oversized or repeated headers are handled within HTTP and library limits.
- External sampled flags are not treated as entitlement to unbounded resources.
- Sensitive data is not placed into `tracestate` or other metadata.

Do not build custom regex parsers as a replacement for the library's propagation layer. Use supported mechanisms and test behavior on relevant edge cases.

## 14. Verifying a Request From Checkout to Payment

Use a lab environment with two services having instrumented HTTP client/server. Choose a stable route, trigger a request, and note the UTC time window.

Follow in order:

1. Confirm tracers are loaded in both processes.
2. Confirm `service`, `env`, and `version` are set accurately per service.
3. Inspect effective inject/extract configuration.
4. Send a request along the real path, including proxies if part of the model.
5. Inspect headers at authorized boundaries, keeping only synthetic values or needed IDs.
6. Find the checkout trace in the matching time window.
7. Confirm the payment client span and server span have the expected relationship.
8. Cross-check any missing spans against coverage, sampling, and export paths.

Do not log all HTTP headers because they may contain credentials or personal data. Observe only authorized headers in the lab and disable temporary diagnostics when finished.

### Evidence of the expected relationship

In a simple HTTP client/server model with no intermediate spans:

```text
Trace IDs on both sides match the same trace.
Parent context on payment matches the checkout client span.
Payment server span has a new span ID.
Service and version still belong to their respective sources.
```

If an instrumented gateway exists, account for the intermediate span. Do not use the simple model to declare the gateway broken just because the direct parent differs from initial assumptions.

## 15. Testing Concurrency and Retries to Catch Context Leaks

A single sequential request may work while concurrent requests mix contexts due to faulty manual scope management.

Test cases may include:

| Scenario | Expectation to Verify |
| --- | --- |
| Two independent concurrent requests | Do not share a trace merely from sharing a thread pool |
| One request calling two dependencies | Each call has proper relationship, not copied span IDs as a single op |
| HTTP retry | Spans and parents reflect the actual instrumentation model |
| Async completing after handler | Context does not leak into unrelated work |
| Invalid header | Handled per propagator without breaking request processing unexpectedly |
| Missing header | Receiver creates new context per model |
| Through proxy | Relationship matches the proxy's role |

For retries, instrumentation may show one wrapper and multiple attempts or another layout depending on integration. Define the contract and test rather than assuming one fixed tree for all libraries.

Do not keep active context in a global variable shared across requests. Use scopes and APIs designed for runtime concurrency.

## 16. When Headers Are Valid Yet Traces Still Split or Miss Spans

Valid headers are one prerequisite, not the entire outcome.

Next checks:

- Did the headers reach the right instrumented process or route?
- Does the receiver have that extraction format enabled?
- Did middleware create a new root or overwrite context?
- Are multiple conflicting header sets present?
- Was context lost before async work created a span?
- Were spans exported through the right Agent, site, and organization?
- Are sampling or retention causing only partial visibility?
- Is the UI filtering a different service or environment?

A partially visible trace does not prove propagation failed. Conversely, two complete yet unlinked traces should be distinguished from the receiver failing to send data at all.

## 17. Troubleshooting Table

| Symptom | Appropriate Investigation Step |
| --- | --- |
| No trace headers on outbound request | Active context, client instrumentation, and inject configuration |
| Present mid-flight but missing at receiver | Request-rebuilding middleware, proxy, and allowlists |
| Header arrives yet server starts new trace | Extraction format, valid input, precedence, or boundary policy |
| Trace ID matches yet parent differs from expectation | Actual client/gateway span, scope, and injection point |
| Context mixed across requests | Scope management, async handling, and shared variables |
| Browser does not send context to backend | SDK URL targeting, cross-origin, preflight, and header policies |
| Checkout visible, payment missing | Payment instrumentation, export, sampling, and data scope |
| Inconsistent multiple header formats | Which component injects, precedence config, and version interaction |
| Trace tree has duplicate HTTP layers | Overlapping automatic, manual, or multi-SDK instrumentation |

Do not change API keys to fix lost context in an executor. Do not manually overwrite parent IDs to hide an uninvestigated gateway or scope bug.

## 18. Data and Cost Accompanying Propagation

Proper propagation links data that was already generated. It does not mean creating spans for every function, passing every attribute, or keeping every trace.

Control:

- Allowed header sets and destinations.
- Vendor data or baggage per policy.
- Attributes with investigative value.
- Cardinality when generating metrics from tracing attributes.
- Instrumentation granularity along with collection policies.

Trace ID identifies a single execution; do not use it as a tag for every custom metric. A token or personal data does not become acceptable simply by placing it into tracing metadata.

When evaluating sampling alongside log correlation, confirm the data is actually still available. A header containing an ID does not keep the corresponding trace alive forever.

## 19. Propagation Contract Template

```text
Sending service / receiving service:
HTTP client / server / tracer versions:
Proxy or gateway in path:

Inject format:
Extract format and precedence rules:
Role of each boundary: forward / create span / restart per policy
Async mechanisms to verify:
Trust conditions and allowed URLs:
CORS if browser involved:

Lab request and UTC window:
Headers observed within permitted scope:
Expected client / gateway / server relationship:
Confirmed trace and spans:
Sampling, export, and data limits:

Invalid / retry / concurrent paths tested:
Temporary diagnostics cleaned up:
Owner and re-verification date:
```

This template is a verification record, not a tracer configuration schema. Do not include credentials, tokens, or full request headers in the record.

## 20. Thought Exercise

Checkout creates a client span, yet uses a custom HTTP library that does not inject context. A developer copies a static `traceparent` into every request. The gateway preserves that header, payment extracts it, and all requests appear connected. On another path, the frontend sends cross-origin, yet preflight does not allow tracing headers.

Answer:

1. Why is a syntactically valid yet static header semantically wrong?
2. Which context at send time should the trace ID and parent ID come from?
3. Which part should be added using propagation APIs instead of fabricating IDs?
4. Why test two concurrent requests to verify?
5. Why is the gateway keeping the header intact insufficient to prove the relationship is accurate?
6. For the frontend, which SDK and CORS conditions must be checked?
7. Does `Access-Control-Expose-Headers` replace allowing request headers?
8. If payment does not appear in Datadog despite valid headers, which remaining hops must be checked?

A strong answer separates header syntax from live context, keeps span IDs tied to operations, and distinguishes propagation from export and retention.

## 21. Self-Check

1. How does context propagation differ in purpose from service tags and application request IDs?
2. What are the four parts of `traceparent` version 00?
3. Does the parent ID in the header point to the root span or the propagated sending operation?
4. What status does the sampled flag provide and what does it not guarantee?
5. How does `tracestate` differ from baggage and span attributes?
6. What else do automatic HTTP clients/servers need to connect traces properly?
7. How can an instrumented gateway validly change the parent ID?
8. Where can async and multiple propagation formats corrupt context?
9. What evidence confirms end-to-end HTTP relationships without exceeding authorized data scope?

Answer using one concrete request, participating spans, and headers at each boundary. Accurate context propagation lets traces reflect real work relationships while keeping clear the limits of instrumentation, sampling, and available data.
