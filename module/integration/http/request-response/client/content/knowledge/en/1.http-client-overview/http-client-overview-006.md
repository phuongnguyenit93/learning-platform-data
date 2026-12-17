# Choosing Between Synchronous, Asynchronous, and Messaging Based on Processing Needs

In service integration, the same business request can be implemented via a **synchronous** HTTP call, an **asynchronous** HTTP call, or **messaging** through a broker. The right choice depends on when the caller needs the result, task duration, fault tolerance, and coupling between services. Choosing poorly leads to long blocking waits, thread exhaustion, lost background work, or inconsistent data.

This lesson focuses on selecting a communication model for **HTTP clients in Java integration applications**, spanning JDK `HttpClient` and Spring `RestClient`/`WebClient` to workflows requiring queues or events. Examples use `.example` domains for illustration, not live callable endpoints.

## 1. Comparing the Three Models

| Model | What Does the Caller Receive? | Common Mechanism | Best Suited When |
| --- | --- | --- | --- |
| **Synchronous HTTP** | Task result or error within the same call; calling thread blocks waiting for response | JDK `HttpClient.send(...)`, Spring `RestClient` | Immediate decision required to proceed: stock check, auth, fee calculation |
| **Client-side asynchronous HTTP** | Still the HTTP response for **that same request**, but calling code receives a `Future`/`Mono` and can do other work while waiting | JDK `sendAsync(...)`, Spring `WebClient` | High concurrent I/O, conserving threads, or composing independent services |
| **Messaging** | Sender typically only receives acknowledgment that the message was accepted; business result arrives later via status, events, or another channel | RabbitMQ, Kafka, task queues | Long-running work, latency tolerance, decoupling sender and processor lifecycles |

Three common misconceptions:

1. **Non-blocking does not mean no response is needed.** `sendAsync` and `WebClient` still perform HTTP request–response. Until the server replies, that call is not complete.
2. **HTTP `202 Accepted` does not imply a non-blocking client.** A server can accept work, return `202` immediately, and process in the background while the client still sent the request synchronously with `send(...)`.
3. **Publishing a message does not mean business processing succeeded.** Broker acknowledgment/persistence (depending on configuration) differs from a worker completing the business task.

```mermaid
flowchart TD
    A[Application needs integration] --> B{Need business result immediately?}
    B -->|Yes| C{Must handle high concurrent I/O?}
    C -->|No| D[Synchronous HTTP]
    C -->|Yes| E[Client-side async HTTP]
    B -->|No| F{Need lifecycle decoupling and durability on failure?}
    F -->|Yes| G[Durable messaging + worker]
    F -->|No| H[HTTP 202 + job tracking]
    H --> I[Must persist job state and support recovery]
```

The `202` branch can still use a queue behind it, because **HTTP is the intake interface** while **the broker is the work-delivery mechanism**. Both choices often coexist in a single design.

## 2. Synchronous HTTP: When the Result Lies on the Critical Path

In synchronous HTTP, service A sends a request to service B and waits for the outcome before deciding the next step. This model is straightforward to code, trace errors in, and keep in a clear business sequence.

For example, before confirming an order, the system must know whether stock is available. If B returns `409 Conflict` or out-of-stock, A must report it immediately rather than returning success and hoping to reconcile later.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order service
    participant B as Inventory service
    U->>A: POST /orders
    A->>B: GET /stock/ABC-123
    B-->>A: 200 + available quantity
    A-->>U: Order result
```

### JDK `HttpClient.send` Example

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.io.IOException;
import java.time.Duration;

class StockGateway {
    // Create and reuse the client to leverage connections.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

    String getStock() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.example/stock/ABC-123"))
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException("Stock API returned " + response.statusCode());
        }
        return response.body();
    }
}
```

`connectTimeout` bounds connection establishment; `HttpRequest.timeout` bounds waiting for the request's response per JDK behavior. Production applications must also decide how to handle `401`, `404`, `409`, `429`, or `5xx` distinctly, and propagate remaining budget from the incoming request. When catching `InterruptedException`, higher layers must preserve the interrupt signal unless rethrowing.

In Spring, **`RestClient`** offers a fluent API for the same synchronous style:

```java
record StockResponse(String sku, int available) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example")
        .build();

StockResponse stock = restClient.get()
        .uri("/stock/{sku}", "ABC-123")
        .retrieve()
        .body(StockResponse.class);
```

The example is abbreviated to highlight call syntax. In production, configure timeouts, pooling, authentication, error mapping, and logging centrally on a shared client; never construct a fresh `RestClient` per request.

**Primary constraint:** the calling thread blocks waiting on I/O. If each request averages `250 ms` and the system receives `200 requests/second`, by Little's Law approximately `200 × 0.25 = 50` requests are waiting concurrently at any instant, before accounting for bursts and other steps. If multiple dependencies wait sequentially, total latency can exceed the response budget. Synchronous calls remain a sound choice when call counts and wait times are bounded.

## 3. Asynchronous HTTP: Waiting on I/O Without Holding Calling Threads

An asynchronous client initiates an HTTP request and represents the future result as a `CompletableFuture` or `Mono`. Developers can compose results, handle errors, and execute multiple independent I/O calls concurrently. A slow request **does not run faster** merely by using an async API; the main benefit comes from thread management and I/O composition.

### JDK `sendAsync` Example

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/stock/ABC-123"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

CompletableFuture<String> stockFuture = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Stock API returned " + response.statusCode());
            }
            return response.body();
        });

// Compose via thenCompose/thenCombine/handle when chaining work.
// Calling join() or get() blocks the calling thread at that point.
```

Additional imports: `java.util.concurrent.CompletableFuture` plus the `java.net.http`, `java.net`, and `java.time` classes from the earlier example. If a step genuinely depends on the prior step's output, use `thenCompose`; if two requests are independent, use `thenCombine` or `allOf` to execute concurrently. Do not run heavy CPU work inside `thenApply` on I/O threads; consider a dedicated executor for that step.

### Spring `WebClient` Example

```java
record StockResponse(String sku, int available) {}

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .build();

Mono<StockResponse> stockMono = webClient.get()
        .uri("/stock/{sku}", "ABC-123")
        .retrieve()
        .bodyToMono(StockResponse.class)
        .timeout(Duration.ofSeconds(2));

// Return Mono to WebFlux layer or compose via map/flatMap/zip.
```

`WebClient` paired with Reactor enables non-blocking pipelines when surrounding layers also operate asynchronously. `Mono.timeout` sets a reactive stream timeout; in practice, connect/read/write timeouts must still be configured on the HTTP connector to bound network resources. In synchronous Spring MVC apps, `RestClient` may be simpler unless async composition is needed.

Avoid two mistakes:

- Calling `.block()` on a WebFlux event-loop thread: turns the operation blocking and can stall the system's serving capacity.
- Calling `.subscribe()` inside a controller simply to "fire and forget": the parent HTTP request may finish before the task completes; errors can be swallowed and work lost if the process restarts. If a business task must reliably complete after the response returns, persist task state and use durable work dispatch.

**When to prefer async HTTP?** Suppose a dashboard API must concurrently fetch profile, credit limit, and recommendations from three independent services. Waiting sequentially sums their latencies; combining `Future`/`Mono` pulls total time close to the slowest call (plus overhead), provided downstream services can absorb the load. Concurrency, connection pools, and fan-out load must still be bounded.

## 4. Messaging: When Work Outlives the HTTP Request Lifecycle

Exporting a multi-million-row report or sending bulk notifications can take tens of seconds to minutes. Holding an HTTP connection open until completion increases timeouts, ties up resources, and leaves the client unsure whether to resend if the connection drops.

A common pattern is **accept the request via HTTP, persist the job, and process it with a worker**:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as DB / Outbox
    participant M as Broker
    participant W as Worker
    C->>A: POST /reports
    A->>D: Save job = QUEUED and outbox message
    A-->>C: 202 Accepted + jobId + Location
    D-->>M: Relay publishes message
    M->>W: Deliver job
    W->>D: Update RUNNING / SUCCEEDED / FAILED
    C->>A: GET /jobs/{jobId}
    A-->>C: 200 + current status
```

Example acceptance response:

```http
HTTP/1.1 202 Accepted
Location: /jobs/report-42
Content-Type: application/json

{"jobId":"report-42","status":"QUEUED"}
```

`202 Accepted` means **accepted for processing**, not guaranteed to succeed. The API should provide a status-check endpoint and define clear states (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), final output, retention duration, and resubmission rules. Webhooks or events can notify completion if the client supports them, with authentication and retries on callbacks.

A broker decouples producer and consumer speeds and lets workers retry per configuration. Still, durability depends on persistent message storage, producer confirms, consumer acknowledgments, and retention policies. Never assume a successful publish means the task finished.

### Delivery and Consistency Semantics

- **At-most-once:** messages may be lost and are never redelivered; suitable for low-priority signals where loss is acceptable.
- **At-least-once:** messages may be redelivered; workers **must be idempotent**, e.g., storing results keyed by a unique `jobId` and skipping completed tasks.
- **Exactly-once:** typically meaningful only within a narrow technology/transaction boundary; never assume external side effects (sending email, calling a payment API) happen strictly once by default.

If an API both writes an order to the DB and publishes a message, succeeding on the write while failing the publish loses the event. **Transactional outbox** solves this by writing business data and an outbox record inside the *same DB transaction*, after which a relay publishes the message; systems must still tolerate duplicate publishes on retries. Across multi-service workflows, define compensation or sagas when a step fails rather than assuming system-wide ACID transactions.

## 5. Choosing Based on Practical Requirements

| Criterion | Synchronous HTTP | Client-Side Async HTTP | Messaging / Background Jobs |
| --- | --- | --- | --- |
| Need immediate result to return to user | Very well suited | Suitable if still returning within deadline | Unsuitable if business result is not ready |
| Multiple independent I/O calls | Possible, but holds waiting threads | Well suited for concurrent composition | Only needed to decouple timelines |
| Work exceeds HTTP timeouts | Unsuitable | Does not solve long lifecycles | Well suited |
| Receiver temporarily offline | Usually fails directly | `Future`/`Mono` still fails or times out | Can queue and redeliver if broker is durable |
| Ease of tracing execution flow | Simplest | Needs context propagation across async chains | Requires correlation IDs, job states, cross-process tracing |
| Operational complexity | Low | Moderate (executors, pools, backpressure) | Higher (broker, DLQ, workers, outbox, replay) |

Ask these questions in sequence:

1. **Must the result appear in the current HTTP response?** If yes, choose an HTTP call and enforce a clear deadline.
2. **Is there substantial independent I/O or high concurrency?** If yes, consider `sendAsync`/`WebClient`; avoid unbounded connection growth.
3. **Can work finish after the user receives a response?** If yes, consider returning `202` and processing in the background with durable state.
4. **Must work survive API or worker restarts?** If yes, use a durable queue/log with retry and idempotency rules.
5. **Should the receiver handle one command, or should multiple parties react to an event?** A command should have one clear owning handler; an event can broadcast to multiple subscribers. Design ownership and delivery policies carefully with the broker.

### A Single Workflow Can Combine All Three

Consider an order placement workflow:

1. **Check stock and calculate fees:** results are required to accept or reject the order → HTTP request–response. If checks are independent, call asynchronously and combine results.
2. **Record the order:** run a data transaction in the order-owning service; return success only after critical data is persisted validly.
3. **Send confirmation email and update analytics:** no need to block the buyer → publish an `OrderPlaced` event via outbox/broker for workers to consume.
4. **Generate complex invoices or long reports:** accept with a job ID, return `202`, and expose progress tracking; notify upon completion.

The key is separating **immediate decision steps** from **deferrable consequences**, rather than forcing one model across the entire system.

## 6. Applying Timeouts, Retries, and Load Control Across Each Model

### Deadlines Instead of Unbounded Waiting

Every network call requires wait limits. Distinguish **connect timeout** (establishing connection), **request/response timeout** (waiting for response), and **overall deadline** (remaining time permitted by business logic). For instance, if an API must respond within `800 ms`, individual sub-calls cannot each have an `800 ms` timeout with multiple retries. Reserve time for other steps and decrement remaining budget across layers.

In synchronous callers, set timeouts shorter than the incoming deadline; in async HTTP, bound both total wait time and in-flight request count. In messaging, add per-job processing timeouts, max redeliveries, and job expiration windows.

### Conditional Retries

| Situation | Handling Direction |
| --- | --- |
| `400`, `401`, `403`, invalid input | Usually fix request or permissions; do not blindly retry |
| `429`, `503`, transient network errors | Consider bounded retries with exponential backoff + jitter; honor `Retry-After` if present |
| Timeout after sending resource-creating or payment `POST` | **Execution status uncertain**; query by ID or use idempotency key before retrying |
| Worker encounters recoverable failure | Bounded retries; move to DLQ / manual review after threshold |
| Permanent data error in message | Log reason, quarantine poison message; avoid infinite loops blocking the queue |

Automatically retry only operations safe to repeat under the API contract. A `POST` with a server-supported `Idempotency-Key` and persisted result can be retried more safely, yet the header alone does not create idempotency. In consumers, use business keys or message IDs to detect duplicates and control side effects.

### Do Not Let Async Become Silent Overload

`Future`/`Mono` reduces blocked threads, yet it does not increase the request volume a dependency can handle. Cap concurrency, connection pool sizes, wait queues, consumption rates, and timeouts. With brokers, track **queue depth/consumer lag**, bound worker counts, and decide when to reject or shed new intake. Define explicit **backpressure** policies so high load does not become out-of-memory errors or unbounded backlogs.

## 7. Observability, Security, and Error Handling

Across all three models, ensure telemetry answers: where did the request originate, which dependency did it call, how long did it take, which step failed, and is the work still pending or finished?

- **Trace/correlation:** propagate `traceparent` (W3C Trace Context) over HTTP where supported; attach correlation IDs or trace context to message metadata. Distinguish per-attempt request IDs from stable business/job IDs across retries.
- **Metrics:** success rates, errors by HTTP code, timeouts, p50/p95/p99 latency, active connections, queued requests; for brokers, add message age, queue lag, retry counts, DLQ counts, and job completion times.
- **Logs:** record endpoint/method, status, duration, and structured error codes; never log access tokens, passwords, cookies, personal data, or full sensitive payloads.
- **Authentication and authorization:** HTTP clients must send scoped credentials and avoid leaking secret headers on redirects; message brokers need separate producer/consumer ACLs, and workers must verify business permissions when required by data.
- **Consistent errors:** separate business errors, transient dependency errors, timeouts, and unknown outcomes; never return `200 OK` for an unfinished task if the contract promises a final result.

## 8. Testing Under Abnormal Network Behavior

An HTTP client that works under normal conditions is not yet proven reliable. Test these representative scenarios:

| Test Case | What to Verify |
| --- | --- |
| Dependency responds slower than deadline | Sync HTTP fails promptly; `Future`/`Mono` times out and releases configured resources |
| Returns `401`, `404`, `409`, `429`, `503` | Accurate error mapping; retries only when permitted; honors `Retry-After` |
| Connection lost after sending `POST` | No duplicate side effects when replayed with a supported idempotency key |
| 100 concurrent dependency calls | Respects pool/concurrency limits; p95 and queued requests are observable |
| Worker dies after processing before ACK | Message redelivered without duplicating business outcome |
| Broker outage or growing backlog | Accepted work has a recovery path; alerts, intake limits, and DLQ work |
| Out-of-order or duplicate messages | Consumer does not rely on unguaranteed ordering; checks versions/states if needed |

Use **WireMock** or **MockWebServer** to simulate HTTP errors and delays; `StepVerifier` to assert `Mono` pipelines; and **Testcontainers** with a real broker for queue integration tests. Control clocks, waits, and retry schedules in tests to prevent flakiness.

### Applied Exercise

A system accepts requests to generate transaction reports taking `2–5 minutes`, must check access permissions within `300 ms`, and sends an email once the report finishes. Design it:

1. **Permission check:** synchronous or async HTTP call that still awaits the result before accepting the job; on timeout, never auto-authorize.
2. **Generate report:** `POST /reports` persists job and outbox in a transaction, returns `202` and `Location: /jobs/{id}`; workers pull work from the broker and update status.
3. **Send email:** emit event upon job completion; email worker is idempotent with bounded retries.
4. **Failure tolerance:** if a worker restarts mid-run, the job can safely rerun; if email delivery fails, the completed report is not regenerated.

Evaluate your design with three questions: *What does each HTTP response commit to? If the connection drops after sending a request, is there risk of duplicate work? When a broker/worker stops, does accepted work persist and remain inspectable?*

## 9. Takeaways for Designing Reliable HTTP Clients

- Use **synchronous HTTP** when business logic needs an immediate answer and wait budgets are short and clear.
- Use **asynchronous HTTP** when an HTTP response is still required but composing multiple I/O calls or optimizing thread utilization helps; keep non-blocking end-to-end across relevant layers.
- Use **messaging or durable jobs** when work continues after the request ends, needs redelivery, decouples services, or must survive outages.
- Across all three models, design deadlines, idempotency, bounded retries, load control, and observability before scaling traffic.

### References

- [JDK `HttpClient` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) – `send`, `sendAsync`, client configuration.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) – `RestClient` and HTTP clients in Spring.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) – reactive model and HTTP response handling.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) – semantics of `202 Accepted`, `Retry-After`, and HTTP status codes.
