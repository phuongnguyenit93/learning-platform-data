# Identifying Error Spans, Retries, Timeouts, and Cascading Impact Chains

When a request is slow or fails, a trace in Jaeger can contain many related spans: the inbound request span, downstream service calls, retry attempts, database operations, and spans ending in timeout or exception. Reading individual spans in isolation is usually not enough to find the root cause. You must examine parent-child relationships, durations, status, timestamps, and call ordering to determine where the failure started, which components are merely experiencing knock-on effects, and how the problem propagates through the system.

Jaeger v2 stores and queries traces sent by the OpenTelemetry SDK, Java agent, or other instrumentation via OTLP. The Jaeger UI renders traces as a timeline and span tree, helping compare operation timings, spot error-status spans, and follow request paths. Jaeger does not automatically infer root cause from a single trace; operators must combine span data with service architecture, logs, and metrics to verify hypotheses.

This lesson focuses on four phenomena:

- **Error span**: a span representing a failed operation or carrying status ERROR.
- **Retry**: an operation retried after a transient failure or unsuccessful condition.
- **Timeout**: an operation that fails to finish within its allowed time limit.
- **Cascading impact**: an error or delay in one dependency increases processing time, errors, or load on calling services.

## Reading Trace Structure Before Concluding

A trace usually has a root span representing the inbound request. Child spans represent calls to other services, databases, message brokers, or internal operations. Trace ID ties the whole trace together; Span ID identifies each span; Parent Span ID indicates which span created the subsequent operation.

Example checkout flow:

~~~text
Trace T: POST /checkout
  checkout-api: POST /checkout
    order-service: create-order
      inventory-service: reserve-stock
      pricing-service: calculate-price
      payment-service: authorize
        payment-provider: POST /authorize
~~~

In the Jaeger UI, the timeline shows which spans run long, which fail, and which branches run in parallel. The span tree shows parent-child relationships; the timeline shows start times and durations. It is normal for a child span to sit within its parent span's time window because the parent normally includes the wait for the child call.

Do not sum the durations of all spans to infer request time. Child spans can run in parallel or be nested, so the sum of durations can exceed actual request time. Locate the branch on the path governing when the request finishes, comparing wait intervals and dependency relationships. The critical path is the chain of operations determining overall flow completion duration; a long span on a parallel branch may not raise final latency if that branch finishes before other branches.

### Span Fields to Inspect

| Field | Meaning during investigation |
| --- | --- |
| Trace ID | Groups spans belonging to the same processing flow |
| Span ID / Parent span ID | Identifies the operation and parent-child relationship |
| Span name | Identifies operation, route, RPC method, or dependency |
| Span kind | Distinguishes SERVER, CLIENT, INTERNAL, PRODUCER, and CONSUMER |
| Start time / duration | Identifies timestamp and duration of the operation |
| Status | Indicates whether the span has ERROR status |
| Attributes | Describes HTTP/RPC status, database operation, retry attempt, error type, or dependency |
| Events | Records milestones such as exceptions, retries, or business events |
| Links | Connects to another context without forming a direct parent-child link |

A span with status ERROR is an important signal, yet it does not automatically pinpoint the originating fault. A parent span may be marked ERROR because a child call failed; multiple spans in the same trace can share ERROR status as an initial error propagates up the call stack.

## Identifying Error Spans

### Status and Exception Events

OpenTelemetry defines span status as UNSET, OK, or ERROR. When an operation fails, instrumentation can set status ERROR and record an exception event. An exception event typically includes exception type, message, and stack trace per the applicable semantic convention.

Example:

~~~text
Span: inventory.reserve
  kind = CLIENT
  status = ERROR
  error.type = "InventoryUnavailable"
  event:
    name = "exception"
    exception.type = "InventoryUnavailable"
    exception.message = "reservation rejected"
~~~

In the Jaeger UI, open span details to inspect status, attributes, and events. Do not rely solely on colors or error icons on the timeline; read the actual recorded values to see what instrumentation captured.

HTTP status, RPC status, and exceptions are not always mapped identically. Follow the semantic conventions and instrumentation rules of the library you are running. For example, HTTP client and server instrumentation may treat 4xx and 5xx responses differently; RPC instrumentation may set status ERROR upon receiving error codes. A span without status ERROR also does not guarantee business success if instrumentation omitted setting status or the error was swallowed without being recorded.

### Distinguishing Originating Errors from Downstream-Propagated Errors

Suppose checkout calls inventory, pricing, and payment. Inventory times out; `order-service` catches the exception and `checkout-api` returns HTTP 503. You may see:

- The CLIENT span from checkout calling `order-service` has status ERROR.
- The SERVER span in `order-service` also has status ERROR because the request failed.
- The CLIENT span from `order-service` calling inventory has status ERROR due to timeout.
- The SERVER span in inventory may be absent if the request never reached the service or the server did not emit a span.

In this example, the timeout span on the inventory call may be the starting point of the failure; the ERROR spans in `order-service` and `checkout-api` are downstream consequences. Still, check timestamps and logs to confirm accurately. If inventory received the request and succeeded while the response was lost on the network, inventory's server span might not show an error even while `order-service`'s client span times out.

A helpful rule of thumb is to find the **earliest error span chronologically**, then check the dependency that span called and the parent spans that recorded errors afterward. Even the earliest error span is not guaranteed to be the root cause if it reflects an upstream error prior to the trace or an uninstrumented dependency.

### Attributes That Help Classify Errors

Prefer semantic conventions appropriate for the span type. Useful attributes typically include:

| Group | Examples | How to use |
| --- | --- | --- |
| HTTP | `http.request.method`, `http.response.status_code`, `http.route` | Identify request, route, and HTTP outcome |
| RPC | `rpc.system`, `rpc.method`, `rpc.response.status_code` | Identify protocol, method, and RPC outcome |
| Network | `server.address`, `server.port`, `network.peer.address` | Identify target dependency |
| Error | `error.type`, `exception.type` | Categorize failures without logging full payloads |
| Retry | `retry.attempt`, `retry.max_attempts`, `retry.reason` | Track retry attempt and reason if custom-instrumented |
| Database | `db.system.name`, `db.operation.name` | Identify slow or failing database operations |

Exact attribute names depend on OpenTelemetry Semantic Conventions version and instrumentation library. The retry keys in the table are illustrative custom attributes; not all libraries emit them automatically.

## Identifying Retries in a Trace

Retry is the mechanism of resending an operation after a previous attempt failed or returned no result. Retries can mask brief network glitches, temporary service busyness, or transient dependency failures. However, retries increase request volume, lengthen latency, and can amplify incidents when a dependency is already overloaded.

### One Logical Operation and Multiple Attempts

A business operation may consist of an outer wrapping span and multiple CLIENT spans for individual attempts:

~~~text
order-service: create-order
  payment-client: authorize (logical operation)
    payment-provider: POST /authorize (attempt 1)  ERROR
    payment-provider: POST /authorize (attempt 2)  ERROR
    payment-provider: POST /authorize (attempt 3)  OK
~~~

If instrumentation emits only one span for the entire logical operation, individual attempts may not appear as separate spans. In that case, add events or attributes such as attempt number, retry reason, and total attempts. If the HTTP/RPC library already emits a span per attempt, avoid creating redundant wrapper spans for the exact same request.

Some retry middleware runs inside a client call and emits only one CLIENT span for the entire attempt sequence. Other instrumentation creates a separate span per call. Therefore, visible span count does not always equal actual attempt count. Verify how your instrumentation behaves before concluding no retries occurred.

### Reading a Retry Timeline

A retry chain typically shows these signs:

- Multiple CLIENT spans targeting the same dependency, method, or route.
- Attempt spans appearing sequentially within the time window of one logical operation span.
- Earlier attempts have status ERROR or a timeout event; a later attempt may succeed.
- Wait gaps between attempts caused by backoff.
- Total duration of the logical operation exceeds the duration of individual attempts.

Example:

~~~text
12:00:00.000  attempt 1 starts
12:00:00.300  attempt 1 times out
12:00:00.300  200 ms backoff starts
12:00:00.500  attempt 2 starts
12:00:00.800  attempt 2 receives 503
12:00:00.800  400 ms backoff starts
12:00:01.200  attempt 3 starts
12:00:01.350  attempt 3 succeeds
12:00:01.350  logical operation completes
~~~

In this example, the request ultimately succeeded yet still took about 1.35 seconds due to two failed attempts and backoff. Looking only at the final span can hide the fact that the dependency failed twice beforehand.

### Retry Storms and Traffic Amplification

When a dependency slows down or fails, multiple services calling it may retry simultaneously. If every tier retries, requests hitting the dependency can multiply exponentially across tiers and attempt counts.

For example, three tiers each allowing up to three attempts can generate many repeated calls to the leaf tier. Actual numbers depend on which tier executes retries, whether an attempt budget is shared, and how clients handle failures. The key point is that multi-tier retries can drive load up much faster than incoming request traffic.

Signals in traces and metrics:

- Sudden surge in CLIENT spans to the same dependency.
- Multiple requests failing together in a correlated time pattern.
- Logical operation duration grows due to backoff and repeated attempts.
- Dependency sees rising request rate while success rate drops.
- Connection pools, thread pools, or queues on calling services begin saturating.

Do not treat a successful retry as proof of system health. Requiring multiple attempts to succeed still degrades user latency and signals instability in the dependency.

### Recording Retries with OpenTelemetry Java

If existing instrumentation does not represent attempts individually, the application can emit spans or events per attempt. Simple example:

~~~java
Span operation = tracer.spanBuilder("payment.authorize")
    .startSpan();

try (Scope scope = operation.makeCurrent()) {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Span attemptSpan = tracer.spanBuilder("payment.authorize.attempt")
            .startSpan();
        try (Scope attemptScope = attemptSpan.makeCurrent()) {
            attemptSpan.setAttribute("retry.attempt", attempt);
            attemptSpan.setAttribute("retry.max_attempts", maxAttempts);

            paymentClient.authorize();
            attemptSpan.setAttribute("retry.outcome", "success");
            break;
        } catch (RuntimeException exception) {
            attemptSpan.recordException(exception);
            attemptSpan.setStatus(StatusCode.ERROR);
            attemptSpan.setAttribute("retry.outcome", "failure");
            attemptSpan.setAttribute("retry.reason",
                exception.getClass().getSimpleName());

            if (attempt == maxAttempts) {
                operation.recordException(exception);
                operation.setStatus(StatusCode.ERROR);
                throw exception;
            }
        } finally {
            attemptSpan.end();
        }
    }
} finally {
    operation.end();
}
~~~

This is an illustrative example of recording attempts; production code requires proper backoff policies, retryable error classification, overall deadline caps, and interruption/cancellation handling. If the HTTP client already emits a CLIENT span per call, adding attributes or events to that span may suffice rather than wrapping each call in an extra duplicate attempt span.

Do not retry every exception. Authentication failures, invalid input, or business validation errors usually cannot be cured by resending. For state-mutating operations or payments, require idempotency keys and deduplication safeguards before enabling retries.

## Identifying Timeouts

A timeout occurs when an operation does not finish before its configured deadline or wait limit. Timeouts can happen at several layers:

- **Connect timeout**: unable to establish a connection to the dependency within the allowed limit.
- **Read/response timeout**: connected or sent the request, but no timely response arrived.
- **Request deadline**: the entire request must finish before a cutoff timestamp.
- **Queue timeout**: request waited too long for a connection, worker, or processing slot.
- **Database timeout**: query execution or waiting for a database connection exceeded its limit.

### Client Timeout Does Not Mean the Server Stopped

If a client times out, the CLIENT span may end with an error even while the server keeps processing. This is especially important when the request reached the server but the response did not return before the deadline.

~~~text
Client span: call inventory
  start  12:00:00.000
  end    12:00:01.000  ERROR: deadline exceeded

Server span: reserve inventory
  start  12:00:00.050
  end    12:00:02.400  OK
~~~

The client gave up after one second, yet the server completed after 2.4 seconds. If the server continues running after client timeout, resources remain tied up; client retries can spawn additional parallel work and push load even higher.

With gRPC, deadlines can be propagated to the server and cancellation signaled upon expiration, provided the server handles cancellation properly. With HTTP, the client closing its socket does not guarantee all downstream tiers immediately halt work. Verify how your framework, server, and database driver behave when requests cancel.

### Reading Duration and Wait Time

A CLIENT span lasting right around a configured timeout is a strong investigation signal, yet not by itself proof of the cause. Check:

- Whether the CLIENT span starts before or after acquiring a connection from the pool.
- Whether a corresponding child span exists on the server.
- How long the server span runs and what status it ends with.
- Whether DNS, TLS handshake, connection setup, or queue wait are instrumented separately.
- Whether the client timed out before the server started or while the server was still running.
- Whether a retry fired immediately after the timeout.

If no server span appears, the request may not have reached the server, the server may lack instrumentation, or context propagation may be broken. If the server span exists and continues after the client timeout, investigate cancellation handling and background resource consumption.

### Timeouts and Clock Skew

Span timestamps are recorded by each process's clock. If clocks drift across nodes, span ordering may look odd or a child span may appear to start before its parent. Synchronize clocks via NTP or platform time sync and check log timestamps before concluding illogical request ordering.

A span's duration is computed from its own start/end timestamps. When system clocks step or instrumentation records bad timestamps, duration may not reflect actual elapsed time. Do not confuse clock skew with network wait or late-arriving telemetry.

## Cascading Impact Chains Across Dependencies

A service typically depends on multiple downstream components. When one dependency slows down, upstream callers may hold requests longer, tie up threads/connections, and trigger additional retries. Impact can ripple from a localized service across many call tiers.

Example:

~~~mermaid
flowchart TD
    A["API Gateway"] --> B["checkout-api"]
    B --> C["order-service"]
    C --> D["inventory-service"]
    C --> E["payment-service"]
    D --> F["inventory database"]
    E --> G["payment provider"]
    F --> H["Database connection pool"]
    G --> I["Provider rate limit"]
~~~

Suppose the inventory database responds slowly:

1. `inventory-service` holds requests longer due to slow database queries.
2. `order-service` waits on inventory, so its CLIENT span lengthens.
3. `checkout-api` waits on `order-service`, increasing root request latency.
4. External clients may time out and retry checkout.
5. Retries add further request volume to order and inventory.
6. Inventory's connection pool stays occupied longer, forcing new requests to queue.
7. Queue waits climb, triggering more timeouts and retries in higher tiers.

A single local issue can manifest as errors across many services. Looking only at aggregate dashboards can make every service appear unhealthy; traces help locate the first dependency exhibiting abnormal duration or status.

### Distinguishing Cause and Effect

When reading a trace, look for:

- The first span exhibiting an error or abnormal duration along the execution path.
- The dependency targeted by that CLIENT span.
- The corresponding SERVER span on the receiving service, if present.
- Parent spans finishing afterward with status ERROR or timeout.
- Whether parallel branches were affected or completed normally.

If multiple parent spans report errors while one dependency shows the earliest timeout, that dependency is a primary suspect. If there is no corresponding server span, check network, load balancer, service discovery, instrumentation, and propagation before concluding the server never processed the request.

### Fan-Out and the Impact of One Slow Branch

A request may call multiple dependencies concurrently. If the request completes only when all mandatory branches finish, the slowest branch can dictate overall latency.

~~~text
checkout-api: aggregate-checkout
  ├── inventory: 80 ms
  ├── pricing: 120 ms
  ├── customer-profile: 90 ms
  └── promotion: 1,800 ms  <-- slowest branch
~~~

In this example, promotion takes 1.8 seconds while other branches finish early. If checkout waits on promotion, that branch lies on the critical path. If promotion is optional and handled asynchronously, it might not affect response latency. Understand business logic and how the application joins branches before assigning blame.

### Impact of Retries on System Load

When a dependency slows down, requests wait for timeouts and then retry. If many clients retry on identical intervals, they can create synchronized traffic bursts just as the dependency tries to recover. Backoff with jitter, attempt caps, and retry budgets help prevent synchronized bursts and traffic amplification.

Mitigation measures:

- Set an overall request deadline and budget timeouts reasonably across dependencies.
- Cap retry counts and retry only transient errors.
- Use exponential backoff with jitter and retry budgets.
- Use circuit breakers to temporarily shed calls to persistently failing dependencies.
- Use bulkheads or concurrency limits so one dependency cannot exhaust all service resources.
- Size connection pools and queue limits properly; monitor connection acquisition wait times.
- Prefer failing fast or returning degraded responses for optional features rather than holding requests indefinitely.
- Ensure retried operations are safe via idempotency keys or deduplication mechanisms.

Traces reveal symptoms and temporal relationships; metrics and logs confirm scale, resource utilization, and infrastructure causes.

## Reading an Error Trace in the Jaeger UI

### Finding the Right Trace

Open the Jaeger UI, select the relevant service and operation, and narrow the time range around when users reported errors. If application logs record trace IDs, search directly by ID to avoid mismatched service/operation filters.

Helpful search filters include:

- Service and operation of the inbound request.
- Spans with status ERROR or unusual HTTP/RPC status codes.
- Duration greater than the latency threshold under investigation.
- Attributes indicating dependency, error type, retry attempt, or timeout.

Exact tag names depend on instrumentation and the storage backend. Some fields appear in span details without being indexed for search. If tag filtering yields nothing, open a trace by ID and inspect span details.

### Reading the Timeline

When opening a trace:

1. Identify the root span and total request duration.
2. Locate the longest child span on the branch governing completion time.
3. Check status and events on that span.
4. Check whether the span shows multiple attempts to the same dependency.
5. Compare the client span with its corresponding server span.
6. Look for backoff gaps between retries and timeout timestamps.
7. Check whether parent spans recorded errors after the dependency failed.

Do not assume the longest span in the entire trace is always the root cause. That span might lie on a branch that does not block the response, or might itself be waiting on another child span. Follow relationships and join logic to locate the critical path.

### Comparing Multiple Traces

A single trace may be an outlier. Fetch additional traces for the same service/operation in the same time window:

- Successful traces with normal duration as a baseline.
- Error traces hitting the same dependency and error type.
- Slow yet successful traces to spot bottlenecks before errors erupt.
- Traces with multiple retries to gauge prevalence.

Comparing corresponding spans between normal and error traces exposes newly appearing dependencies, rising wait times, or altered retry behavior.

## Example Investigation: Payment Provider Timeout and Retry

Suppose a customer submits a payment request. Jaeger shows:

~~~text
checkout-api: POST /checkout                    2,450 ms  ERROR
  order-service: create-order                   2,420 ms  ERROR
    payment-service: authorize                  2,350 ms  ERROR
      payment-provider: POST /authorize #1     1,000 ms  ERROR
      payment-provider: POST /authorize #2     1,000 ms  ERROR
      payment-provider: POST /authorize #3       250 ms  OK
~~~

Analysis:

1. Root span lasted 2.45 seconds; most of the time was spent in payment authorization.
2. The first two attempts timed out after roughly one second each.
3. The third attempt succeeded, yet total duration remained high due to two waits and backoff.
4. The parent spans carrying ERROR may reflect an intermediate attempt or final business state; inspect code to see if it marks failure despite the final attempt succeeding.
5. If the payment provider emits a server span, compare provider processing time with client wait time. If there is no server span, verify whether the provider supports tracing and whether context propagates across the boundary.
6. Correlate provider metrics: request rate, timeout rate, latency, and rate limits during the same window.

One investigation finding might be that the provider slowed down temporarily, causing the first two requests to time out on the client while continuing to run on the provider. The third retry created another authorization request. Without an idempotency key on the payment call, the system risks duplicate transactions. This shows why traces must be paired with business logs and idempotency checks before adjusting retry policies.

## Recording Error and Retry Spans with OpenTelemetry

With the Java SDK, you can record exceptions, status, and relevant attributes on spans. Example:

~~~java
Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("retry.attempt", 2);
    span.setAttribute("dependency.name", "inventory-db");
    inventoryRepository.reserve();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "inventory reservation failed");
    span.setAttribute("error.type",
        exception.getClass().getSimpleName());
    throw exception;
} finally {
    span.end();
}
~~~

This is an illustrative example; database or framework instrumentation may already create a dedicated query span. Do not manually emit spans that duplicate automatic instrumentation without clear intent. Use semantic conventions for standard attributes and keep custom attributes focused on investigation value.

For retries, record attempts on each CLIENT span or corresponding event. For timeouts, record timeout type and dependency; omit full exception messages if they could expose URLs, queries, tokens, or sensitive data. Exception stack traces can help, yet require filtering policies and trace access controls.

## Combining Traces, Logs, and Metrics

Traces answer which components a request traversed and where time was spent. Logs supply concrete error messages, stack traces, and event details. Metrics reveal whether a problem affects one request or the broader system.

An effective investigation workflow:

1. Use metrics to detect spikes in latency, error rate, retry rate, or queue depth.
2. Pick a representative trace within the anomalous window.
3. Locate the first span with status ERROR or abnormally high duration.
4. Use Trace ID and Span ID to retrieve matching logs in relevant services.
5. Correlate dependency, connection pool, thread pool, and infrastructure metrics.
6. Pinpoint the root error, cascading effects, and measures to limit amplification.

Do not treat sampled trace counts as total request volume or exact error rates if sampling policies bias toward errors/latency. Use a metrics backend for SLOs and overall rates; use retained traces for deep-dive investigation.

## Investigation Checklist for Error Spans, Retries, and Timeouts

| Question | Signals to confirm |
| --- | --- |
| Did the root span fail or only a child span? | Status and events at each span level |
| Which service holds the earliest error span? | Timestamps, status, and called dependency |
| Were there retries? | Multiple client attempts, retry events/attributes, and backoff gaps |
| Did timeout happen on client or server? | Compare client span, server span, deadline, and cancellation |
| Did the server keep running after client timeout? | Server span ends later than client span |
| Is there retry amplification? | Rising request/attempt rates at dependency and multi-tier retries |
| Is the failing branch on the critical path? | Branch completion times and join logic |
| Do services share the same trace context? | Trace ID, parent span ID, and propagation |
| Are resource errors accompanying it? | Connection pool, thread pool, queue, CPU, memory, and rate limits |
| Are mitigations adequate? | Deadlines, retry budgets, backoff+jitter, circuit breakers, bulkheads, and idempotency |

## Best Practices

- Instrument both client and server sides at service boundaries to compare timings on both ends.
- Record status ERROR, exception events, and appropriate error types; never infer cause solely from span color.
- Represent individual retry attempts or emit sufficient events/attributes to identify attempt counts.
- Set overall request deadlines and per-dependency timeouts; ensure timeouts do not exceed remaining request budget.
- Retry only transient errors; cap attempts and use backoff with jitter plus retry budgets.
- Enforce idempotency keys for operations with side effects such as payments or order creation.
- Verify whether servers halt work when clients cancel requests.
- Monitor queues, connection pools, and concurrency to catch cascading impacts early.
- Use traces to identify the critical path; do not sum durations of nested or parallel spans.
- Correlate traces with logs and metrics to distinguish originating errors, symptoms, and blast radius.
- Keep span attributes operationally valuable; never log tokens, passwords, sensitive payloads, or personal data.
- Account for sampling before using traces to compare overall error rates and latency distributions.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java – API](https://opentelemetry.io/docs/languages/java/api/)
