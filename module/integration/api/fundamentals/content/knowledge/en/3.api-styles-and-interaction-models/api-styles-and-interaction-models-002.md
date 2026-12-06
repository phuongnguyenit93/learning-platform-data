# Synchronous Request–Response Model and Temporal Coupling

## Learning Objectives

After this lesson, you will be able to:

- Explain how a **synchronous request–response** interaction unfolds from the moment the client sends a request until it receives a result or times out.
- Distinguish **waiting for a business outcome**, **waiting for a protocol response**, and **blocking an execution thread**; recognize why using `async/await` does not automatically turn an API into asynchronous communication.
- Analyze **temporal coupling**: how the latency, availability, and deadlines of participating components depend on one another.
- Design processing deadlines, timeouts, retries, error handling, and service degradation for a chain of API calls.
- Decide when an immediate synchronous response is needed and when to return a job ID for asynchronous processing.

## 1. What Is the Synchronous Request–Response Model?

In the **request–response** model, one party acting as the **client** sends a request to another party acting as the **server**; the server processes it and sends back a corresponding response. The request typically carries the information needed for processing—such as the HTTP method, path, headers, body, and authentication credentials. The response typically indicates status, metadata, and either the result or error details.

In a **business-synchronous interaction**, the caller **needs to know the outcome of the request before completing the current step**. For example, when a customer clicks "Apply promo code," the UI waits for the validation result to display the final price; when a customer confirms payment, the application needs verification before showing a success screen.

A typical lifecycle:

1. The client constructs a request according to the published contract.
2. The request travels over the network and may pass through a load balancer, API gateway, or proxy.
3. The server authenticates, validates input, executes business logic, and may call downstream services.
4. The server returns a response containing the result, error code, or appropriate status.
5. The client decodes the response and decides the next step.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as Client application
    participant A as Order API
    participant I as Inventory service
    U->>C: Select product and confirm
    C->>A: POST /v1/orders
    A->>I: Request stock check or reservation
    I-->>A: Inventory result
    A-->>C: Order creation response
    C-->>U: Display result
```

In the example above, the client needs the response from the Order API to finish the UI action. The Order API in turn needs the result from the inventory service; therefore, the user's wait time includes the processing time of downstream dependencies.

**"Synchronous" does not necessarily mean a thread is blocked.** A JavaScript program using `await fetch(...)` can yield the event loop to handle other work while waiting on the network. However, at the business-contract level, the current request is still **waiting for the outcome**. Likewise, using HTTP does not automatically mean the entire workflow is synchronous: the server can return `202 Accepted` after accepting a job and produce the result later.

### 1.1. HTTP Contract Example

A shipping-fee lookup API might accept:

```http
GET /v1/shipping/quotes?weightKg=2&destination=HCM HTTP/1.1
Host: shipping.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

If the fee is calculated within an acceptable time:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req-7f3a

{"feeVnd":30000,"currency":"VND"}
```

If the input is invalid, the API can return a structured error response, for example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Invalid request","status":400,
 "detail":"weightKg must be greater than 0"}
```

The endpoints and figures are illustrative. In a real API, data types, units, value ranges, error codes, and the meaning of each status must be strictly defined. `400` indicates an invalid request in this example; another API might choose `422` for semantic validation errors, as long as the contract is consistent.

## 2. Temporal Coupling: Core Concept

**Temporal coupling** occurs when an operation can only progress as required if all involved parties **are available and respond within a bounded time window**. In synchronous request–response, the client must receive the necessary information before its deadline; an outage or delay on the server directly prolongs or fails the client's operation.

Imagine an **order confirmation** operation involving an Order API, an inventory service, and a pricing service. The Order API receives a request when both downstream services are reachable. If pricing returns immediately but inventory stops responding, the Order API still cannot confirm the outcome if the contract requires both pieces of information.

```mermaid
flowchart LR
    C[Client] -->|Waits for result| O[Order API]
    O -->|Waits for inventory| I[Inventory service]
    O -->|Waits for pricing| P[Pricing service]
    I --> D1[(Inventory data)]
    P --> D2[(Price table)]
```

Three types of coupling should be distinguished:

| Coupling Type | Question | Example |
| --- | --- | --- |
| **Functional coupling** | Which component provides the required data or behavior? | The Order API needs inventory data to decide whether an item can be sold. |
| **Deployment coupling** | Which components must be released or configured together? | Changing a local library interface may require rebuilding the consuming application. |
| **Temporal coupling** | Which component must be up and return a result *within the current waiting window*? | A 5-second delay in the inventory service causes an order-creation request with a 2-second deadline to fail. |

Splitting services enables independent deployment but **does not eliminate temporal coupling** if the business request still must wait for data from that service. Conversely, a monolith can still have temporal coupling to a database or an external payment provider. This is a property of the **execution flow**, not exclusively of microservices architectures.

### 2.1. Cumulative Latency Across a Call Chain

If calls must execute **sequentially**, end-to-end duration is roughly the sum of each step's latency plus overhead:

\[
T_{\text{total}} \approx T_{\text{gateway}} + T_A + T_B + T_C + T_{\text{overhead}}
\]

For example, the Order API calls pricing (250 ms), then inventory lookup (300 ms), then payment (400 ms). Those three sequential steps alone take around **950 ms**, before counting authentication, application processing, and other network hops.

If **pricing** and **inventory availability lookup** are independent, they can run in parallel to reduce wait time:

\[
T_{\text{parallel}} \approx \max(T_{\text{pricing}},T_{\text{inventory}})
\]

Using the illustrative numbers, the 250 ms and 300 ms calls complete in roughly **300 ms**, compared to **550 ms** sequentially. However, parallel execution does not change business requirements: if both results are mandatory, you must still handle the case where one side fails. Do not execute payment if order confirmation preconditions are not satisfied.

This is a **single-run duration estimate**, not a formula for deriving percentiles. You cannot add or take the max of individual services' p95 values and treat the result as the system's true p95; you must measure the end-to-end latency distribution.

### 2.2. Availability Coupling

If a request requires all three services to succeed, a failure in any of them can fail the request. In a simplified model **assuming independent service failures**:

\[
P(\text{overall success}) = P(A)\times P(B)\times P(C)
\]

If each service succeeds with 99.9% probability on a single request, the probability that all three succeed together is approximately:

\[
0{,}999^3 \approx 0{,}997003 = 99{,}7003\%
\]

This is an illustrative conditional-probability example, **not a real-world SLA**. Shared infrastructure failures, data issues, and retry storms can correlate failures across services. The takeaway: **a synchronous flow with many mandatory dependencies is generally more sensitive to failures in any single dependency**. When a result is only supplementary, designing a fallback allows the core function to succeed.

### 2.3. Long Waits Also Consume Resources

Even when an application uses asynchronous I/O and does not dedicate a thread per request, a waiting request can still hold connections, memory, concurrency slots, transactions, or other quotas. As traffic grows, higher latency increases the number of concurrent in-flight requests, raising the risk of long queues and overload.

By the approximate form of **Little's Law** in steady state:

\[
L=\lambda W
\]

Where `L` is the average number of requests in the system, `λ` is the average arrival rate, and `W` is the time spent in the system. At **100 requests/second** and **2 seconds** average processing time, there are roughly **200 requests in the system**. If latency rises to **10 seconds** at the same arrival rate, that number grows to around **1,000**. These figures merely illustrate steady-state conditions; they show why one slow service can trigger resource exhaustion in every service waiting on it.

## 3. Deadlines, Timeouts, and Uncertain States

### 3.1. Distinguishing Timeout from Deadline

- **Timeout:** a wait limit for a single operation, e.g., at most 300 ms for calling inventory.
- **Deadline:** the latest timestamp by which the entire task must finish, e.g., the user request must end within 1.2 seconds of starting.
- **Time budget:** the remaining time available to downstream steps before the deadline.

In a multi-hop request, if each layer sets an independent **3-second** timeout, sequential calls can run well beyond **3 seconds**. Therefore, distribute a time budget end-to-end and check **remaining time**, rather than starting a fresh full timeout at every hop.

Example design budget for a request with a **1,200 ms** deadline:

| Component | Illustrative Budget |
| --- | ---: |
| Gateway, authentication, and routing | 80 ms |
| Internal processing in Order API | 100 ms |
| Pricing and inventory check, **in parallel** | max(250, 300) = 300 ms |
| Payment operation after mandatory steps | 400 ms |
| Response construction and transmission | 70 ms |
| Variance buffer | 100 ms |
| **Planned total** | **1,050 ms** |

That leaves **150 ms** against the 1,200 ms deadline. The table shows an illustrative budget, not actual load variance or tail-latency distributions. Budgets must be validated through production observation, and non-essential calls should never be granted the entire remaining budget.

### 3.2. No Response Is Different from Business Failure

Consider an order-creation request:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant D as Database
    C->>O: POST /orders
    O->>D: Write order
    D-->>O: Write succeeded
    Note over O,C: Connection drops or response arrives too late
    O--xC: Response does not reach client
    Note over C: Client sees timeout, unsure if order was created
```

A client can observe a timeout in at least three situations: the request never reached the server; the server received the request but has not finished; or the server **completed processing but the response was lost**. From a timeout signal alone, the client usually **lacks enough information** to conclude the operation did not happen.

This is especially critical for operations with side effects such as creating an order, charging money, reserving inventory, sending email, or deducting stock. Blindly resending a request can create duplicate records or transactions.

A safer design for network order creation typically combines:

1. **Idempotency key** generated by the client for a single business intent, resent with the **same key and same payload** on retry.
2. Server-side persistence linking the key, request details, and processed result within a published scope and TTL; **reject reuse of the same key with a different payload**.
3. A **status-lookup** endpoint by request ID or order ID when the client does not know the outcome after a timeout.
4. Bounded retries using backoff and jitter, applied only when permitted by the contract.

Idempotency keys are **not provided automatically by HTTP**; both sides must actively design and enforce them, including concurrency handling, result storage, and key scoping. `GET` is generally designed to be safe under HTTP semantics, whereas `POST` can cause side effects; even so, always check the specific endpoint contract before retrying.

### 3.3. Example of Wait-Time Bounding in Client Code

```ts
type ShippingQuote = { feeVnd: number; currency: "VND" };

async function getShippingQuote(
  weightKg: number,
  destination: string,
  timeoutMs = 800
): Promise<ShippingQuote> {
  const token = process.env.SHIPPING_API_TOKEN;
  if (!token) throw new Error("MISSING_API_TOKEN");

  const url = new URL("https://shipping.example.test/v1/shipping/quotes");
  url.searchParams.set("weightKg", String(weightKg));
  url.searchParams.set("destination", destination);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    signal: AbortSignal.timeout(timeoutMs),
  });

  if (!response.ok) {
    throw new Error(`SHIPPING_HTTP_${response.status}`);
  }

  const data: unknown = await response.json();
  if (
    typeof data !== "object" || data === null ||
    !("feeVnd" in data) || typeof data.feeVnd !== "number" ||
    !Number.isFinite(data.feeVnd) || data.feeVnd < 0 ||
    !("currency" in data) || data.currency !== "VND"
  ) {
    throw new Error("INVALID_SHIPPING_RESPONSE");
  }

  return { feeVnd: data.feeVnd, currency: "VND" };
}
```

The example uses a Node.js runtime with `fetch` and `AbortSignal.timeout`. `AbortSignal.timeout(timeoutMs)` bounds client waiting; **it does not guarantee the server stops all work** once the client aborts the request. The snippet illustrates timeouts, HTTP status checks, and response-shape validation; a production system also needs distinct error handling, latency measurement, contract-compliant retries, and propagation of remaining deadlines to downstream hops when needed. Tokens must come only from secure configuration; never write tokens to logs.

## 4. Mitigating Risks in Synchronous Dependency Chains

### 4.1. Bounding Latency and Propagating Budgets

At the entry point, the system establishes an acceptable deadline based on user experience or SLA. Each tier may use only a portion of the remaining budget for internal work and dependencies. In multi-hop flows, avoid letting a downstream tier's deadline exceed the upstream tier's deadline.

Systems can propagate a **deadline** or **remaining timeout** via contract headers/metadata. When using absolute timestamps across multiple machines, account for clock skew; when using remaining duration, subtract elapsed time. Reserve a small margin to close requests, persist state, and send responses.

### 4.2. Controlled Retries

Retries sometimes overcome transient failures, but **not every error is worth retrying**. Client input errors do not fix themselves; overload errors can worsen if all clients retry at once. Whether to retry depends on operation type, duplicate protection, error code, remaining time budget, and system load.

Practical example: an API gateway and two downstream services each retry every request **3 times**. In the worst case, uncoordinated retries can multiply calls to the final dependency by **27×** for one original request. `3 × 3 × 3` illustrates **retry amplification**; therefore, define which tier is allowed to retry, the maximum attempt count, and how to stop when the deadline expires. Use **exponential backoff with jitter** and honor `Retry-After` when appropriately published.

### 4.3. Resource Limits and Isolation

Common techniques include:

- **Concurrency limit / bulkhead:** cap the number of concurrent requests using a dependency so one slow connection does not exhaust resources needed by other parts of the system.
- **Circuit breaker:** temporarily stop calling a dependency that fails repeatedly and probe recovery per policy, avoiding hammering an unhealthy target.
- **Rate limiting and backpressure:** limit accepted work or signal callers to slow down under overload.
- **Load shedding:** reject requests that cannot be served on time in a controlled way, rather than letting everything queue up and time out.
- **Bounded fallback:** return cached data or omit optional fields when business rules allow; **never** assume a payment or stock reservation succeeded just to keep response rates high.

These mechanisms limit blast radius; they do not eliminate business dependencies. When the inventory service is the sole authority for stock reservation, skipping inventory can oversell stock and violate the ordering contract.

### 4.4. End-to-End Latency Observability

Measuring processing time at a single endpoint is not enough. Track at minimum: request count, success/error rates, end-to-end latency, p50/p95/p99, timeouts, retries, active connections/in-flight requests, queue depth, and per-dependency latency.

Use a **request ID / correlation ID** or **distributed tracing** to connect hops of a single request. Logs should capture failure cause and timing without exposing passwords, tokens, or personal data. When timeouts spike on the Order API, a trace can reveal that the real bottleneck is the inventory service or an exhausted connection pool.

## 5. Interpreting HTTP Results According to Interaction State

| Response / Symptom | Interpretation in Request–Response |
| --- | --- |
| **200 OK**, **201 Created** | Request processed successfully under the contract; `201` typically indicates a resource was created. |
| **400 Bad Request**, **422 Unprocessable Content** | Client sent invalid input or input rejected by business rules; fix the request rather than retrying unchanged indefinitely. |
| **401 Unauthorized**, **403 Forbidden** | Check authentication or access permissions; waiting or timing out will not fix authorization failures. |
| **429 Too Many Requests** | Client exceeded rate limits; honor `Retry-After` when provided and appropriate. |
| **503 Service Unavailable** | Service is temporarily unable to respond (e.g., overload or maintenance); `Retry-After` may be advertised. |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely response from upstream. Not every client-observed timeout becomes HTTP 504. |
| **Client timeout / connection drop** | Client has not received a reliable outcome; the server may already have succeeded. |
| **202 Accepted** | Request was accepted for processing, **not confirmation that the business task finished**; suitable for handoff to background processing with status tracking. |

For synchronous APIs, the **error contract** must clarify status codes, business error codes, retryability, and the state of side effects. A bare `500` response does not help the client decide whether it is safe to recreate an order or charge a payment again.

## 6. Synchronous, Asynchronous, and Hybrid Approaches

At least three distinct dimensions are often lumped together as "sync/async":

| Dimension | Synchronous | Asynchronous |
| --- | --- | --- |
| **Execution flow** | A thread may block while waiting on a function call or I/O. | Uses callbacks, event loops, futures/Promises, or coroutines to wait without necessarily blocking a thread. |
| **Interaction contract** | The current business step needs the result before continuing. | The caller receives an acceptance acknowledgment and proceeds with other work; the main outcome arrives later. |
| **Result delivery** | The current request's response carries the business outcome. | Delivered via polling, webhook, event, queue, or a subsequent call. |

For example, `await fetch("/v1/shipping/quotes")` uses asynchronous programming style, yet **the fee lookup itself is still a request–response call that needs the result immediately**. Conversely, `POST /v1/reports` may return `202 Accepted` and a `jobId`, after which the client queries `GET /v1/reports/jobs/{jobId}`; report generation occurs outside the initial wait.

### 6.1. When Waiting for the Full Task Is Unnecessary

A report-export request taking several minutes rarely fits a request–response call waiting directly for the outcome. It can be designed as:

```http
POST /v1/reports HTTP/1.1
Host: reporting.example.test
Content-Type: application/json
Idempotency-Key: rpt-2026-001

{"from":"2026-11-01","to":"2026-11-30"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/report-jobs/job-42

{"jobId":"job-42","status":"queued"}
```

The client then checks status:

```http
GET /v1/report-jobs/job-42 HTTP/1.1
Host: reporting.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"job-42","status":"completed",
 "downloadUrl":"/v1/reports/report-42"}
```

This pattern reduces how long the initial request stays open, but introduces new responsibilities: persisting job state, controlling access to results, defining retention periods, deduplicating jobs, handling terminal failures, worker retries, and notifying completion. `202` only confirms acceptance for processing—it is not a guarantee that the job completed successfully.

### 6.2. Choosing Response Style Based on Business Needs

| Requirement | Commonly Suitable Model | Rationale |
| --- | --- | --- |
| Validate a promo code or fetch a shipping quote in a few hundred milliseconds | Synchronous request–response | The user needs the result immediately to make the next decision. |
| Check access permissions before opening a resource | Synchronous request–response | The subsequent step is only allowed if permission is verified. |
| Export a report or process a large file taking minutes | Accept job and return `202`, track via polling/webhook | Avoids holding requests open for a long time; manages results out of band. |
| Send email after an order is confirmed | Queue/event or background job | Email does not need to block returning the order-placement result. |
| Initiate payment with a provider that has a pending confirmation state | Coordinate initial response with subsequent status reconciliation | Avoids claiming success while the outcome is uncertain; handle callbacks/webhooks and intermediate states. |

**No single choice fits every step.** An integration flow typically combines synchronous interactions for immediate decisions with asynchronous tasks for long-running or deferrable work.

## 7. Design Scenario: Placing an Order Across Multiple Systems

Suppose an e-commerce system must check pricing, check inventory availability, and create a payment request. Users expect quick feedback; however, the payment transaction may take a while or enter a pending-confirmation state.

**Initial approach:** The API receives `POST /checkout` and sequentially calls pricing, inventory, payment, and email before responding. When the email service stalls for 8 seconds, the customer watches a checkout spinner even though the order has already been created. A client timeout may prompt them to click again, leading to duplicate processing if the server does not prevent duplicates.

**Improved approach aligned with business needs:**

1. The API accepts `POST /checkout` with an operation identifier/idempotency key; authenticates and validates input.
2. Independent lookups such as pricing and stock availability run in parallel if business rules allow, each with a clear budget.
3. Reserve inventory and initiate payment under consistency rules, persisting a queryable order state; do not arbitrarily re-invoke payment after a timeout.
4. If final confirmation arrives within the deadline, return clear success or rejection per the contract.
5. If the outcome is not yet confirmed but the system accepted the work, return a defined intermediate status (such as `202` with a tracking ID) and provide status lookup or callbacks later.
6. Move email sending to a background task with retry and duplicate-prevention policies aligned with business intent.

This design must define **which milestone truly counts as complete**: "request received," "stock reserved," "payment verified," and "order confirmed" are not synonyms. The client must display only the state verified by the server, even across network interruptions.

### 7.1. Timeout Failure Analysis

Suppose the API allows at most 1.2 seconds total. Inventory takes 300 ms and payment takes 1.4 seconds. If inventory finishes before payment starts, the request cannot finish within 1.2 seconds simply by raising the gateway timeout; raising timeouts makes users wait longer and can consume more resources.

Options to consider: shorten the critical path, adjust wait thresholds realistically for UX, or shift to **deferred status confirmation** if business behavior permits. Before switching to asynchronous processing, clarify reservation expiration, cancellation/compensation, and payment reconciliation. You cannot solve consistency merely by returning `202`.

## 8. Practice Exercise

**Context:** An endpoint needs results from services A, B, and C to build an aggregate response. A takes 120 ms, B takes 280 ms, and C takes 200 ms. Other processing and communication take 100 ms. Assume latency is steady in this run and the three calls have no data dependencies on each other.

1. If A, B, and C are called **sequentially**, what is the expected duration?
2. If called **in parallel**, what is the expected duration?
3. If B times out but the aggregate strictly requires all three results, can the API return `200 OK` with a complete result?
4. If a payment `POST` request times out after 1 second, how should the client handle it?
5. If generating a report takes 3 minutes, which interaction model would you pick and what status contract would you publish?

**Suggested answers:**

1. Sequential: `120 + 280 + 200 + 100 = 700 ms`.
2. Parallel: `max(120, 280, 200) + 100 = 380 ms`, ignoring extra coordination overhead. This holds only when the three calls are truly independent.
3. **No**, if the contract requires all three datasets and no fallback is allowed. Return an appropriate error or update the contract to support partial data with explicit status.
4. **Do not infer that payment failed or did not occur** from a timeout. Query status/reconcile using a business identifier; only retry under an idempotency mechanism and the provider's contract.
5. Typically return `202 Accepted` and a `jobId`, provide a status endpoint (`queued/running/completed/failed`), and specify how to fetch results, access control, terminal errors, and status retention duration.

## 9. Pre-Selection Checklist for Synchronous Request–Response

- Does the caller **genuinely need the result immediately** to perform the next step?
- Which results are **mandatory**, and which can be fetched later or satisfied with a fallback?
- Have you measured **end-to-end** and per-dependency latency, including p95/p99 under increased load?
- Have **deadlines**, remaining budgets, and appropriate per-hop timeouts been designed?
- When a client times out, is there a way to **verify whether side effects already occurred**?
- If retrying, is the operation safe/idempotent, and are retries bounded to prevent load amplification?
- Are resource limits, graceful degradation, and clear error responses in place when dependencies slow down?
- Does the request/response contract specify data schemas, status codes, errors, security, observability, and compatibility?

## Conclusion

The synchronous request–response model fits when a workflow step **needs an outcome quickly in order to proceed**. In return, the caller depends on the server and mandatory downstream dependencies **being available simultaneously, processing fast enough, and returning within the deadline**.

Good integration API design treats time as part of the contract: explicit timeouts and deadlines; separating communication errors from business outcomes; ensuring operations with side effects are not duplicated; and choosing asynchronous interaction when the workflow can receive results later. These decisions directly govern a system's **reliability, performance, security, and compatibility**.
