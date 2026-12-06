# Why Receiving No Response Is Not Enough to Conclude an Operation Failed

## 1. A transaction succeeds, yet the app reports an error

A shopper taps **Pay** in the app. The app sends a command to the payment API, waits a few seconds, and displays "Connection failed" because no response arrived. The user taps again and gets charged twice.

What happened? One possibility is that the first call **reached the server, was processed, and was recorded successfully**, yet the reply was lost on the way back. The application only knows it did not receive a result; it **does not have sufficient evidence to conclude the command failed**.

This is the central problem of the chapter **Request–Response Lifecycle and Network Failure Boundaries** in `INTEGRATION_API_FUNDAMENTALS`. When treating an API as a communication contract between systems, we must define not only requests, responses, and HTTP codes, but also behavior during disconnects, timeouts, retries, deduplication, and reconciliation. These decisions directly affect security, reliability, business correctness, and user experience.

After this lesson, learners can:

- Distinguish **receiving no response** from **server refusal of the request** and **business operation failure**.
- Identify points where a request or response can be lost while the final server state remains unobserved by the client.
- Choose retry behavior based on HTTP operation semantics and design suitable idempotency for write commands.
- Design result-lookup mechanisms using `operationId`, `clientRequestId`, or a status resource.
- Specify timeouts, errors, indeterminate states, observability, and reconciliation procedures in an integration contract.

## 2. The lifecycle of a request and limits of observation

A request typically traverses many layers: application, HTTP library, DNS/TLS, network connection, load balancer or API gateway, application service, and storage systems. The response travels back through those layers. **Not every layer knows which step the business transaction has actually reached.**

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Service
    participant D as Database/Ledger
    C->>G: POST /payments + requestId
    G->>S: Forward request
    S->>D: Record payment
    D-->>S: COMMIT succeeded
    S-->>G: 201 Created + paymentId
    Note over G,C: Connection lost / client timed out
    G--xC: Response does not reach client
    Note over C: Client sees timeout
    Note over S,D: Payment may have succeeded
```

In the diagram above, the client **has evidence of its own timeout**, not evidence that the transaction rolled back. Even when the gateway returns `504 Gateway Timeout`, that typically means the gateway did not receive a timely reply from upstream; **it does not prove upstream stopped processing or did not write data**.

### Failure points that produce the same observation

| Failure point | What may have happened | What the client can know |
|---|---|---|
| Before the request could be sent | Command never left the app due to a local error | Can be certain **not sent** if the library and app confirm zero bytes were transmitted. |
| While transmitting the request | Part or all of the request reached intermediate layers | Not enough to know whether the service accepted it for processing. |
| Request reached the gateway | Gateway may not have forwarded yet, may be retrying internally, or already forwarded | Client usually does not know the state at the final service. |
| Service received, before commit | Input validation, resource waiting, processing, or rollback may occur | Timeout proves neither commit nor rollback. |
| **After commit, before response reaches client** | **Business effect already occurred** | Client may still observe only a timeout or connection error. |
| Client received response but crashed before saving result | System returned success; app crashed before persisting ID | Upon restart, the app may not know the prior outcome. |

Thus, "received no response" describes **the client's state of knowledge**, not directly the state of the system of record. An outcome can be represented as **indeterminate** (*unknown/indeterminate*) until sufficiently strong evidence is gathered.

### Distinguishing three types of outcomes

1. **Confirmed success:** The client receives a trustworthy success response or looks up an authoritative result record linked to the sent request.
2. **Confirmed failure:** The client receives a terminal business error, such as rejecting the transaction before any side effect occurred; the contract must clearly specify such rejection states.
3. **Unknown:** The client times out, disconnects, receives an intermediary error, or does not yet find a result in a read system that may lag behind.

In particular, `500`, `502`, `503`, and `504` statuses do not automatically mean no business effect occurred. An error can happen **after** data was written—for example, when serializing the response or calling a secondary system post-commit.

## 3. Timeouts and request cancellation are not rollback commands

### 3.1. Whom does a timeout belong to?

Across an integration chain, layers can enforce different waits:

- **Client timeout:** The app stops waiting beyond its configured threshold.
- **Gateway/upstream timeout:** The gateway stops waiting on the backend service and may return `504`.
- **Server-side deadline:** The service caps processing time and may propagate deadlines to dependent tasks.
- **Database timeout:** A query or transaction exceeds its limit and may or may not have committed depending on the failure point and confirmation mechanism.

Timeouts **are not equivalent to one another**. A 3-second client timeout does not guarantee the service stops at second three. The server may keep processing, call external systems, or commit after the client gives up. Closing a socket, clicking cancel in the UI, or aborting an HTTP wait task does not automatically serve as a confirmed business cancellation.

### 3.2. Lost ACKs mean you cannot infer the result by waiting longer

Suppose the client sends `POST /v1/payments`, the server commits successfully, and the response packet is lost. Missing the application-level acknowledgment prevents the client from distinguishing that case from the request never having been processed. From **elapsed wait time alone**, you cannot deduce a certain outcome. To learn the state, the client needs another mechanism: checking an authoritative result, reconciling request identifiers, or querying the responsible system.

## 4. Retries can recover from network errors and also create business errors

Retrying means resending a request after a prior attempt did not yield an expected result. For reads or updates with proper idempotent semantics, retries are usually easier to manage. For operations that create new side effects, blind retries can generate duplicate charges, orders, emails, or stock holds.

### 4.1. HTTP methods and retry implications

| Method | HTTP semantics | Consequence when no response arrives |
|---|---|---|
| `GET`, `HEAD` | **Safe**, **idempotent** | Can be boundedly retried if the API obeys read semantics and the error is transient. |
| `PUT` | Idempotent in replacing/creating a resource at the target URI | Repeating the same request has the same intended effect; still handle versioning, permissions, and concurrent updates. |
| `DELETE` | Idempotent per HTTP semantics | Repeated deletion does not "delete more," though response codes may differ (`204` then `404`). |
| `POST` | Not guaranteed idempotent by HTTP by default | Retrying may create a second resource or business effect. Requires deduplication or result verification. |
| `PATCH` | Not guaranteed idempotent by HTTP by default | Depends on patch style and rules; e.g., "increment quantity by 1" can be applied twice. |

Idempotent does **not** mean every response is identical, does not mean every error should be retried, and does not permit ignoring rate limits or concurrency rules. Per HTTP, clients should not automatically retry a non-idempotent method without knowing the semantics are safe or confirming the original command was not applied.

### 4.2. Dangerous case: POST creating a payment

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "orderId": "o_204",
  "amount": 350000,
  "currency": "VND"
}
```

If the first request creates payment `pay_501` but the response is lost, an identical second POST without deduplication rules can create `pay_502`. **Identical payloads do not make the server automatically recognize the same business intent.** Disabling double-clicks in the UI only reduces UI-level duplication; network glitches, background retry workers, or multiple instances can still send duplicate commands.

### 4.3. Controlled retries

For transient errors, a typical strategy includes an **overall deadline**, a maximum attempt count, **exponential backoff**, adding **jitter** to prevent synchronized client retries, and respecting `Retry-After` when provided. Avoid automatically retrying invalid input (`400`), missing permissions (`401`/`403`), or confirmed business rejections.

Yet before asking "how many times to retry?", ask **"can retrying cause additional side effects?"** If an operation may be non-idempotent, design business-intent identification or result lookup/reconciliation before retrying.

## 5. Idempotency key: linking multiple submissions to one business intent

A common technique is for the client to generate an **idempotency key** for each **intent to perform a business operation**. When a request times out, the client resends with the **same key** and the same semantically meaningful data so the server recognizes the submissions as belonging to a single intent.

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: pay-order-o_204-attempt-1
Content-Type: application/json

{
  "orderId": "o_204",
  "amount": 350000,
  "currency": "VND"
}
```

`Idempotency-Key` in this example is an **API contract actively supported by the server**; do not assume every POST endpoint understands the header or implements the same policy. The key value is illustrative; in production use collision-resistant identifiers (such as UUIDs) with published scope and lifetime, avoiding personal data or secrets inside the key.

### 5.1. How the server handles it safely

A contract may specify:

1. The client issues a new key for a new payment intent; when retrying **that exact intent**, keep the same key.
2. The server looks up the key within the appropriate scope, usually including tenant/account, method, and endpoint or task type.
3. If the key does not exist yet, the server creates a tracking record and executes the business logic, ensuring concurrency control prevents two concurrent requests from creating two outcomes.
4. If the key has already completed with the same meaningful request, return the stored result or equivalent resource **per published policy**.
5. If the same key arrives with a different meaningful payload, reject it—for instance with `409 Conflict` or another contract-defined error.
6. If the first request is still in progress, return an **in-progress** status or a retryable conflict error; do not process a second execution.

For example, the first time the server creates `pay_501`, saves the key, and after commit returns:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay_501

{
  "id": "pay_501",
  "orderId": "o_204",
  "status": "CAPTURED"
}
```

This response does not reach the client. When the client retries with the same key and payload, the server—**under the illustrative contract**—returns the recorded result for `pay_501` without creating `pay_502`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay_501

{
  "id": "pay_501",
  "orderId": "o_204",
  "status": "CAPTURED"
}
```

Replaying `201` here is a **design choice** for the sample endpoint. Another API might return `200`, `202`, or provide status lookup, as long as the behavior is clearly defined and creates no new payment effect.

### 5.2. Constraints that must be written into the contract

| Clause | Questions to clarify |
|---|---|
| **Key scope** | Is the key scoped by tenant, account, endpoint, method, or task type? |
| **Uniqueness** | Who generates the key, how are collisions avoided, and how is key reuse across intents prevented? |
| **Request matching** | Which fields form the request fingerprint; how is changing `amount` under the same key rejected? |
| **Concurrency** | Are two simultaneous requests with the same key serialized/blocked and resolved to one result? |
| **Key and result persistence** | Are key metadata and business decisions stored durably and consistently with recorded side effects? |
| **Retention window** | After how long can a key expire; may the client retry after expiration? |
| **In-flight handling** | Does the client receive `202`, `409`, `Retry-After`, or a lookup URI? |
| **Error outcomes** | Which errors are cached for replay, and which allow restarting? |

**Implementation risk:** Simply doing "check key then insert" is unsafe when two requests run concurrently. You need exclusivity/unique constraints or transactions to bind the key to its effect. If the side effect happens in an **external payment gateway**, the integration must also pass a deduplication ID externally and reconcile; a local record alone cannot stop a partner from executing twice.

Idempotency helps achieve **one business effect per intent** within the committed scope and window; it does not give the Internet universal "exactly-once delivery" and does not replace partial-failure handling.

## 6. Looking up status with stable identifiers

The client will not always have received the new resource ID. If the first response was lost before the client learned `paymentId`, the client needs **an identifier it generated before sending** or a result resource searchable by order ID/idempotency key subject to access permissions.

### 6.1. Designing asynchronous operations with a tracking resource

A sample contract:

```http
POST /v1/payment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: 9ee8f155-59f6-4e31-a167-29ea819b8ca0
Content-Type: application/json

{
  "clientRequestId": "checkout-o_204-v1",
  "orderId": "o_204",
  "amount": 350000,
  "currency": "VND"
}
```

If accepted and processed asynchronously, the server may reply:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/payment-requests/pr_604
Retry-After: 2

{
  "requestId": "pr_604",
  "status": "PENDING"
}
```

`202 Accepted` does **not** prove the payment succeeded: it only confirms the request was accepted for processing. If the `202` response is also lost, the client can look up status using the `clientRequestId` sent initially, **if the API exposes an authoritative lookup endpoint**:

```http
GET /v1/payment-requests?clientRequestId=checkout-o_204-v1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

An API can also use a client-specified path, such as `PUT /v1/payment-requests/{clientRequestId}`, if semantics and access control fit, or allow lookup by key/operation ID. Either way, specify uniqueness, lifecycle, access control, and lookup data consistency.

### 6.2. Three-way status model

Request state and **business outcome** are not necessarily identical. A minimal model might include:

| Operation status | Meaning | Client behavior |
|---|---|---|
| `PENDING` | Accepted and waiting to execute | Show in-progress; poll with control or wait for events. |
| `PROCESSING` | Executing; no final outcome yet | Do not create a new request just because it takes a while; track deadline. |
| `SUCCEEDED` | Successful outcome confirmed by an authoritative source | Retrieve result ID/resource, update UI. |
| `FAILED` | Rejected or failed per final business definition | Display reason and permitted recovery options. |
| `UNKNOWN`/`RECONCILING` | System has not yet proven the final outcome across involved parties | Continue reconciliation or escalate to business handling; do not guess failure. |

`UNKNOWN` in the table is an **application-defined status if needed**; HTTP does not provide such a standard business enum. Some systems omit `UNKNOWN` from client-facing APIs and keep it internal for operations teams. For financial transactions, separating "server finished handling the request" from "payment partner settled the funds" is critical.

### 6.3. Why `404` right after a timeout is still not proof of failure

Suppose the status API reads from a lagging replica, or the request is still queued before being written to the read model. A `GET` returning `404 Not Found` may simply mean **not yet found at that query point**, not that the request never reached another system. To conclude no side effect occurred, the contract must give stronger guarantees: an authoritative lookup source, processing completion windows, idempotency windows, reconciliation rules, and terminal status semantics.

## 7. A recovery algorithm after a timeout

```mermaid
flowchart TD
    A[Client sends command with stable requestId/key] --> B{Response received?}
    B -- Yes --> C{Response confirms final outcome?}
    C -- Yes --> D[Display and save result]
    C -- Not yet --> E[Query status resource]
    B -- No / timeout --> F[Mark outcome as unknown]
    F --> E
    E --> G{Status from trusted source?}
    G -- SUCCEEDED or FAILED --> D
    G -- PENDING --> H[Wait boundedly or receive callback]
    H --> E
    G -- Not found / uncertain --> I{Contract allows safe retry?}
    I -- Yes --> J[Retry same key and payload]
    J --> B
    I -- No --> K[Reconcile or escalate to manual handling]
```

The diagram shows decision logic, **not advice to poll forever**. Bound attempt counts and duration, use backoff and rate limits, and define a stopping point. When thresholds are exceeded, the UI can display "Checking result; please do not pay again" along with a support reference ID, rather than asserting "Payment failed."

### Client pseudocode

```text
key = stableIdempotencyKeyForThisBusinessIntent()
persistLocally(intent, key, requestPayload)

try:
    response = POST /v1/payment-requests
               header Idempotency-Key: key
               body requestPayload
    if response confirms final result:
        persistAndDisplay(response.result)
    else:
        monitorStatus(intent.clientRequestId)
catch timeout or connection_lost:
    markLocalResultAsUnknown(intent)
    result = queryAuthoritativeStatus(intent.clientRequestId)
    if result is terminal:
        persistAndDisplay(result)
    else if API contract explicitly permits safe retry with key:
        retrySameRequestWithinLimits(key, requestPayload)
    else:
        beginReconciliation(intent)
```

In real implementations, the client must persist the key and intent before sending to recover after an app crash. A new session must never invent a new key merely because the previous call had no response. Across multiple devices or instances, keys and intent states must be managed in an appropriate store to avoid duplicate transactions from separate sessions.

## 8. Failure boundaries across dependent systems

An API can act as an orchestrator: OMS receives an order-creation call, calls Inventory to reserve stock, and calls Payments to capture funds. If OMS times out calling Payments, **OMS is also in an uncertain state** about Payments' outcome. If OMS guesses "payment failed" and releases inventory or lets the buyer pay again, cross-domain inconsistency can occur.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as OMS
    participant P as Payments
    participant L as Payment Ledger
    C->>O: POST /orders + orderRequestId
    O->>P: Capture payment + paymentIntentId
    P->>L: COMMIT transaction
    L-->>P: Succeeded
    P--xO: Response lost
    Note over O: Payment outcome unknown
    O-->>C: Order status PENDING_PAYMENT_CONFIRMATION
    O->>P: Query paymentIntentId
    P-->>O: CAPTURED, transactionId
    Note over O: OMS updates order per verified result
```

The key point is that **every integration boundary needs identifiers and result verification**. OMS cannot treat a timeout as proof that Payments rolled back. For multi-step flows, design appropriate retry policies, *compensation* actions, and reconciliation. A refund is not "erasing a payment that happened"; it is typically a new transaction with an audit trail.

### Events and callbacks can also be lost or duplicated

Switching from polling to webhooks or a message broker does not completely eliminate the problem: events can arrive late, duplicate, arrive out of order, or a consumer can process an event and lose its ACK. Consumers should support `eventId` deduplication, entity versioning, and idempotent handling, plus the ability to query the authoritative source for reconciliation. Never assume "events arrive exactly once" just from using a queue.

## 9. Designing HTTP codes and error contracts for uncertain situations

An HTTP response can only reflect what the responding component knows at that moment. Clearly distinguish cases:

| Signal | What can be concluded? | What should not be concluded? |
|---|---|---|
| No response received | Client did not observe an HTTP outcome | Do not assume the command was not executed. |
| `201 Created` with resource ID | Server states a resource was created per contract | Do not assume all related systems finished if async steps remain. |
| `202 Accepted` | Request accepted for processing; outcome may not be ready | Do not treat as final business transaction success. |
| `400`/`422` with defined validation error | Request rejected by endpoint validation rules | Do not assume zero side effects outside the boundary if the system was poorly designed. |
| `409 Conflict` | State or key conflict per contract | Do not immediately retry the exact payload without checking why. |
| `429 Too Many Requests` | Traffic rate-limited | Not certain a prior submission was not processed. |
| `500`/`502`/`503`/`504` | Server or intermediary error occurred | Do not conclusively assume the transaction rolled back. |
| `200` from authoritative lookup endpoint | Status record available to evaluate per schema | Do not conflate `PENDING` with failure. |

If the API returns JSON errors, use a consistent schema; **Problem Details** (`application/problem+json`) per RFC 9457 can be used. Still, a well-structured JSON error does not help when **no response reaches the client**. Recovery mechanisms must live in the transaction contract, not only in the error response schema.

### Example contract for a critical operation

| Clause | Illustrative convention |
|---|---|
| Input | `POST /v1/payment-requests`, `clientRequestId`, `orderId`, `amount`, `currency`. |
| Deduplication | Mandatory `Idempotency-Key`; scoped by tenant and endpoint. |
| Same key, same payload | Do not create a new command; return stored result or tracking address. |
| Same key, different payload | Reject with a clearly defined conflict error. |
| In progress | `202 Accepted` + tracking URI or equivalent status. |
| Final outcome | `SUCCEEDED`/`FAILED` linked to a `transactionId` or reason code. |
| Client-side timeout | Outcome is `UNKNOWN`; look up via `clientRequestId`, retry same key only per policy. |
| Key retention | Specific TTL documented in contract; after expiry, reconcile before re-creating command. |
| Lookup freshness | Document data consistency, lag, and conditions to assert "not found." |
| Security | Only authorized principals/tenants can query commands and results. |
| Observability | Log correlation/request ID, receipt timestamp, write decision, reconciliation result. |

Exact TTLs, wait times, and reconciliation schedules should reflect business risk; the table above illustrates clauses to agree upon, not universal settings for every API.

## 10. Consistency, observability, and security

### 10.1. Observability data must trace across layers

When a client reports "timeout at 14:05," operations teams must trace a request through gateway, service, database, and payment partner. Use identifiers such as `requestId`, `correlationId`, `traceparent` (per W3C Trace Context), and `businessOperationId` per internal standards. These identifiers serve different purposes: trace IDs aid diagnostics; **business operation IDs or idempotency keys** tie multiple attempts to one intent.

Record in structured form: **receipt timestamp, validation decision, key record, business step start and end, transaction/operation ID, commit outcome, response send timestamp**. On errors, signals should show whether the system is waiting, completed, or needs reconciliation. Never log tokens, card numbers, or full sensitive payloads purely for debugging convenience.

### 10.2. Consistency of the lookup endpoint

If the status endpoint reads from a cache or replica, status may lag behind the write source. Define when an outcome is considered final, read-model wait rules, and when to query the ledger/system of record directly. `SUCCEEDED` should only be published once the responsible system holds sufficient proof; `FAILED` must be distinguished from failures loading status data.

### 10.3. Security when exposing transaction identifiers

`clientRequestId` or `paymentId` is not proof of ownership. Every lookup endpoint must authenticate and **authorize per principal/tenant**, preventing others from guessing IDs to inspect transactions. Never place secrets or sensitive data in query strings, URL logs, or idempotency keys. Rate-limit lookups to prevent ID enumeration, and protect cached data according to sensitivity.

## 11. Typical implementation anti-patterns

| Anti-pattern | Why it is dangerous | Improvement |
|---|---|---|
| Show "Transaction failed" on timeout | Server may have committed | Show indeterminate/pending, look up, and reconcile. |
| Generate a new idempotency key on every retry | Server treats each attempt as a new intent | Keep the key stable for the same intent, even after crashes. |
| Reuse the same key for two different amounts | Can return wrong result or confusing rejections | Compare meaningful payload, reject conflicts. |
| Check key with `SELECT`, then insert without locking | Two concurrent requests both see key absent | Unique constraints/transactions or genuine concurrency control. |
| Execute partner command first, then save key locally | Crash between steps loses record of calling partner | Durable state design, cross-system IDs, and reconciliation. |
| Unbounded 5xx retries | Amplifies overload and may repeat effects | Deadlines, backoff/jitter, rate limits, circuit breakers as appropriate. |
| Return `404` from replica and conclude command never ran | Replica may lag behind | Use authoritative source and final-result verification rules. |
| Client drops connection and assumes server rolled back | Processing may continue after socket closes | Business cancellation requires a dedicated cancel command and confirmed result. |
| Deduplicate only against double-clicks in UI | Multiple devices, workers, and gateways can still retry | Deduplicate at the authoritative business processing layer. |

## 12. Testing scenarios rarely seen in happy-path environments

An integration API test suite cannot verify only `200`/`201` flows on a stable network. It must test **failures occurring at multiple points around the write commit**. Using test data and safe test environments, apply fault injection or network failure simulation.

| Test scenario | Expected behavior to verify |
|---|---|
| Disconnect **before request reaches server** | Client reports indeterminate if unsent is unproven; does not assert business failure. |
| Network drop **after commit but before response** | Client recovers via key/lookup; only one business effect is recorded. |
| Two concurrent POSTs with same key | Does not create two payments or two orders for one intent. |
| Two POSTs with same key, different payload | Rejected with contract explanation; results never mixed. |
| Client crashes before saving response | Recovers durable key/request ID and retrieves original result. |
| `202` response lost | Looks up by existing ID, tracks `PENDING` to terminal state. |
| Status replica lags or temporarily returns `404` | Client does not create a second command without sufficient proof. |
| Idempotency key expires | Client respects limit and switches to reconciliation rather than retrying as new. |
| Gateway returns `504`, upstream finishes later | Client recovers result; no new side effect created. |
| Webhook delivered twice or out of order | Consumer deduplicates and respects versioning; final state consistent. |

For financial transactions, test the invariant: **one confirmed charge intent never results in two valid charges** within the system's guaranteed scope. Do not check only "HTTP responses match"; inspect ledgers, orders, dependent systems, and reconciliation trails. Also measure status-verification latency, rate of `UNKNOWN` requests, retry counts, and manual-intervention volume.

## 13. Case exercise: payment when client loses connectivity

A ticketing app calls:

```http
POST /v1/ticket-payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "bookingId": "b_901",
  "amount": 420000,
  "currency": "VND"
}
```

After 4 seconds, the client times out with no response. The user wants to tap Pay again. Gateway logs show only that the request was forwarded to the payment service, with no upstream response. The payment service may have already charged the user.

**Solve:**

1. Can you conclude the payment failed solely from the timeout? Why?
2. Without an idempotency key in the current contract, should you immediately send an identical POST?
3. What changes should be designed for the request and status APIs so the client recovers safely, even if the first response is lost?
4. If `GET /v1/ticket-payments?bookingId=b_901` returns empty due to reading from an eventually consistent replica, how should you handle it?
5. If the payment partner captured the charge while the ticketing service recorded a failed status, what mechanism fixes the mismatch?

**Suggested answers:**

- **(1)** No. The client observed only a timeout and the gateway logged forwarding; the payment service outcome is **unknown**.
- **(2)** Do not retry blindly because POST can create a second charge. Query or contact the authoritative source under current procedures; retry only when permitted by contract with deduplication or proof the first request was not applied.
- **(3)** Client generates a stable `clientRequestId`/idempotency key before the first send and keeps it on retries; server stores state by key, prevents concurrent duplicate execution, returns a lookup URI and final outcome. UI messages reflect `PENDING`, `UNKNOWN`, `SUCCEEDED`, or `FAILED` per contract.
- **(4)** Do not conclude no charge happened from an empty list if a replica can lag. Query the authoritative source, wait within thresholds, or transition to reconciliation.
- **(5)** Store cross-system payment IDs, query the ledger/partner, handle duplicate events, and run audited reconciliation, status repair, or refunds per business policy.

**Extended exercise:** Design a status table (`clientRequestId`, `idempotencyKey`, `status`, `paymentId`, `lastCheckedAt`, `retryCount`) and write three tests proving that two concurrent requests with the same key or a response lost after commit do not cause duplicate charges. Explain why comparing response bodies alone is insufficient to prove this invariant.

## 14. Key Takeaways

**Not receiving a response is lack of evidence about the outcome, not evidence that the operation failed.** The request may have been executed—and even committed—before the response was lost. Client or gateway timeouts do not automatically roll back business side effects.

For reliable integrations, distinguish **confirmed success, confirmed failure, and unknown outcomes**; retry only when operation semantics and the contract allow. For risky writes, use stable intent identifiers, idempotency within a published scope, status-lookup resources, bounded timeouts/backoff, and cross-system reconciliation. These decisions are essential parts of an API contract, on par with HTTP methods, JSON schemas, error formats, and versioning.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (safe/idempotent, methods, and statuses); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching and potentially stale data); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error representation); [W3C Trace Context](https://www.w3.org/TR/trace-context/) (cross-service request tracing).
