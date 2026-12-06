# State on the Caller, Server, and Dependent Systems

## 1. An HTTP request can "fail" on the client yet succeed on the server

Imagine a sales application calling an API to create an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-attempt-8f42

{
  "externalOrderId": "partner-a-20261127-42",
  "sku": "SKU-42",
  "quantity": 1
}
~~~

The app waits 3 seconds and gets a **timeout**. The user sees "Could not create order." Is it certain that no order was created?

**You cannot conclude that from a timeout alone.** One possibility is that the request never reached the API. Another possibility is that the API successfully created the order and reserved inventory, but the response was delayed or lost on the way back. In both cases, the caller sees the exact same timeout error, while underlying data state differs completely.

To design an **API contract between systems**, clearly separate three perspectives:

1. **Caller (client):** knows it prepared the request, sent it, and observed a response or timeout; cannot directly see all server-side mutations.
2. **Server (API):** knows which layer the request reached, whether it passed auth/validation, which operations ran, whether data committed, and whether it attempted to send a response.
3. **Dependent systems (downstream):** may have read/written data, reserved stock, processed payments, enqueued messages, or returned errors to the API. Their state does not necessarily match the server's state.

This lesson belongs to the chapter **Request–Response Lifecycle and Network Failure Boundaries** of the **INTEGRATION_API_FUNDAMENTALS** module. The goal is to understand observation boundaries and design APIs suited to integration requirements for **correctness, reliability, security, performance, and compatibility**.

After this lesson, you should be able to answer: *when a request fails, what exactly was observed, what definitely happened, and what remains unknown?*

## 2. Three parties hold different states

### 2.1. Reference state table

| Party | Some observable states | What cannot be inferred directly |
| --- | --- | --- |
| **Client** | Not sent, connecting, sending, awaiting response, received HTTP response, timeout, canceled, connection error | Whether the server committed based solely on a network error |
| **API server** | Not received, partially/fully received, parsed, authenticated, validated, processing, DB written, calling downstream, response built, response written to socket | Whether the client received and processed the response successfully |
| **Downstream** | Command not seen, received, processing, committed, replied, event emitted, waiting or errored | Whether the outermost caller learned the outcome |

These labels are an **analytical model**, not standard states mandated by HTTP for every application to store. A given product may implement finer-grained or simpler states.

For example, when a server finishes writing a response to a socket, it only knows it handed bytes to the network stack at that layer; it **does not prove** the client application read the full payload, persisted the result, and updated the UI. Likewise, a transport-level TCP acknowledgment is not confirmation that business state committed.

### 2.2. There is no shared state clock

At the same instant, all three parties can be in different states:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant D as Inventory service
    C->>A: POST /orders
    Note over C: Waiting for response
    A->>D: Reserve(SKU-42, 1)
    D->>D: Commit stock reservation
    D-->>A: 200 Reserved
    A->>A: Commit order
    Note over A: Order has been created
    A--xC: 201 Created (response lost)
    Note over C: Timeout, outcome unknown
~~~

After this flow:

- **Client:** knows it did not receive a success response, yet **does not know whether the order exists**.
- **API:** may know the order and related records committed; failing to deliver the response does not roll them back automatically.
- **Downstream:** has already reserved stock, even though the outermost client received no notice.

**Client request state**, **server processing state**, and **persisted business state** are distinct concepts.

## 3. Tracing a request lifecycle from start to finish

An HTTP request traverses many steps, often involving proxies, gateways, load balancers, application services, databases, and queues.

~~~text
Caller
  ├─ Prepare payload and authentication credentials
  ├─ DNS / TCP connection / TLS handshake (per infrastructure)
  ├─ Send HTTP request
  │
  v
Gateway / Proxy
  ├─ Receive request, enforce size and quota limits
  ├─ Authenticate / route / forward
  │
  v
API Server
  ├─ Parse and validate
  ├─ Business authentication / authorization
  ├─ Process and call downstream
  ├─ Commit or record outcome
  ├─ Build HTTP response
  │
  v
Gateway / Network
  │
  v
Caller
  ├─ Receive status, headers, and body
  ├─ Decode and verify result
  └─ Update caller-side state
~~~

Any link can fail or time out. Identify the **failure point** before deciding to retry or asserting a business outcome.

### 3.1. Before the request leaves the client

Certain failures can be known with high certainty right at the client, for example:

- The payload fails local validation and the app **never invokes** the HTTP client.
- Request construction fails due to an invalid URL configuration.
- The client blocks the action when the user is unauthenticated before sending any data.

In such situations, assuming no other send attempts ran for the same operation, that specific request **was never transmitted**. That is far stronger evidence than "called the HTTP client and the library threw an error."

Conversely, an error during connection or socket writes demands closer inspection: proxies, implicit library retries, or intermediaries may already have received and forwarded the request. Never classify all connection errors as "server definitely did not receive it."

### 3.2. While sending the request

For large bodies, the server may have received:

- Zero bytes so far.
- Headers and part of the body.
- The entire body, without entering the handler yet.
- Streaming ingestion already processing chunks of the body.
- Complete processing even though the client does not know.

HTTP does not require every server to wait for the entire body before producing side effects. A streaming-ingest API may already have consumed partial data before the connection dropped. For write operations, document **when an outcome is considered accepted/committed**, whether transactions are atomic, and what recovery exists.

A client message like "request body sent" only indicates the library completed its write step; it does not certify the server saved the data.

### 3.3. During processing and calling downstream

An API may:

1. Validate the request successfully.
2. Call the inventory service and receive confirmation of stock reservation.
3. Write the order to the database.
4. Emit an **OrderCreated** event.
5. Send the response to the client.

If step 4 or 5 fails, you need to know **which steps committed**. You cannot use the final HTTP response to automatically infer that every internal step rolled back.

A response can fail after a critical step succeeded; conversely, accepting a request can succeed even though business processing is not yet done.

### 3.4. When the response returns to the client

Like requests, responses can be lost, delayed, or arrive only partially. Possible cases:

- The gateway receives the backend response but fails to deliver it to the client.
- The client receives **`200 OK`** headers, yet the body truncates mid-transfer.
- The client receives the full body, yet fails while parsing or handling it.
- The client processes the response and then the UI crashes, making the user think the operation failed.

Distinguish **response generated**, **response received**, **response contract-valid**, and **business outcome visible to user**. These are distinct milestones.

## 4. Failure timing and certainty matrix

Assume the operation is a **POST creating an order** with side effects, where arbitrary retries are unsafe.

| Point where error is detected | Client observation | What is certain | What remains unknown | Appropriate next step |
| --- | --- | --- | --- | --- |
| Local validation rejects before sending | Immediate app error | This request was not sent | Whether another attempt created an order | Fix data; check if prior attempt existed |
| DNS/connect failure | Connection error | No business response received | Whether a proxy or another attempt sent it | Rely on logs/attempts and retry policy |
| Disconnect while sending body | Connection reset | No complete response | How much server received/committed | Look up via business/idempotency key |
| API returns **400** on validation | HTTP 400 and structured error | Server rejected invalid request | Whether non-contract side effects occurred if badly built | Fix input; do not retry verbatim |
| API hits downstream timeout | Possibly HTTP 504/503/5xx | API got no confirmed downstream result on time | Whether downstream committed | Reconcile status, controlled retry |
| Server commits then loses response | Client timeout | Client does not know outcome | Server may have succeeded completely | Retry same idempotency key or look up |
| Receives **202 Accepted** | HTTP 202 and job ID | Request accepted at published contract level | Whether background work finished | Track job status |
| Receives **201 Created** and valid body | HTTP 201 and resource ID | Server states resource created per contract | Whether post-response tasks finished | Record ID; check auxiliary status if needed |
| Receives truncated body | Read/parse error | Partial response reached client | Actual state may be succeeded | Do not infer from missing body; look up |
| Client proactively cancels while waiting | Cancelled | Client stopped waiting | Whether handler and downstream stopped | Check consequences before making a new request |

**Degree of certainty depends on observed evidence.** A server log saying "started processing" is not equivalent to "committed." Logging "returned HTTP 201" does not guarantee the client received it. And receiving 202 does not mean all dependent systems have completed.

## 5. Separating HTTP status, transport state, and business state

### 5.1. HTTP status is part of the contract, not the whole truth

Common status codes in integration:

| Code or situation | Typical HTTP-level meaning | What not to infer |
| --- | --- | --- |
| **200 OK** | Request succeeded per endpoint semantics and response returned | All related async tasks finished |
| **201 Created** | Server reports a resource was created | All external systems updated immediately |
| **202 Accepted** | Request accepted for processing, possibly incomplete | Task succeeded or is guaranteed to succeed |
| **204 No Content** | Processed successfully with no response body | No need to verify other business states per contract |
| **400 Bad Request** | Request does not meet requirements | Retrying the same body will fix itself |
| **401 / 403** | Missing valid auth / forbidden | Auto-retry continuously with same credentials |
| **404 Not Found** | Server did not find requested representation | Related data definitely never existed |
| **409 Conflict** | Request conflicts with current state | Unconditional retries resolve it |
| **412 Precondition Failed** | Condition like **If-Match** unmet | Drop condition and overwrite anyway |
| **429 Too Many Requests** | Rate limit exceeded | Retry immediately at the same pace |
| **500 Internal Server Error** | Server hit an unexpected condition | Zero side effects occurred |
| **502 Bad Gateway** | Gateway got invalid upstream response | Upstream definitely never processed |
| **503 Service Unavailable** | Server temporarily unable to handle request | Immediate unlimited retries are safe |
| **504 Gateway Timeout** | Gateway did not get timely upstream reply | Upstream definitely did not commit |

Status codes are **observations at the HTTP layer of the responding component**. Some errors originate at the gateway before reaching the application; others come from the application itself. Identifying the emitter aids investigation, but does not replace business transaction state.

**HTTP 499** often appears in some reverse proxy logs when the client closes the connection; it is a **non-standard** HTTP code. It reflects the proxy's view of the socket, not proof that the backend canceled processing.

### 5.2. "Success" in a body can have multiple stages

Example asynchronous order-import endpoint:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/import-jobs/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "queued"
}
~~~

The server confirmed **it received the task for processing** under the endpoint's contract. It cannot yet assert that all orders were imported.

An API might define job states:

~~~text
queued -> running -> succeeded
                 \-> failed
                 \-> cancelled
~~~

Clarify **`partial_success`** if batches allow partial completion, as well as disconnected jobs, internal retries, and result retention. These state names are examples; systems must publish their official state set.

### 5.3. Business errors differ from infrastructure errors

"Insufficient inventory" is a determinable business result; "inventory service timed out" is caller uncertainty about state. Do not collapse both into a generic **`ORDER_FAILED`** code, because follow-up actions differ:

- If downstream returns a verified **`OUT_OF_STOCK`**, the client usually changes quantities or products.
- If downstream times out, reservation state may already exist; reconcile before issuing a new reserve command.
- If the API cannot yet determine state, the response may expose a processing/unknown state with an **`operationId`** for client lookup, if the business model permits.

Good design lets the client **pick the right next action** after failure: fix input, wait, check status, safely retry, or escalate to support.

## 6. A three-system scenario: creating an order and reserving inventory

Suppose sales system **A** (caller) sends a POST to **Order API B** (server), while B must call **Inventory C** (downstream) to reserve items.

**Business requirement:** each **`externalOrderId`** must create at most one logical order; return confirmed completion only once both the order and inventory reservation are recorded per B's policy.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as A - Client
    participant B as B - Order API
    participant DB as B - Order DB
    participant C as C - Inventory
    A->>B: POST /orders (Idempotency-Key K)
    B->>B: Auth, validate, check K
    B->>C: Reserve(orderId, sku, qty)
    C->>C: Record reservation
    C-->>B: Reserved
    B->>DB: Commit Order + Reserved state
    DB-->>B: Commit OK
    B-->>A: 201 Created + orderId
~~~

This diagram shows an **illustrative happy path**. If C reserved stock while B's DB commit fails, you need inconsistency handling such as **releasing stock (compensation)**, controlled retries, saving a pending-reconciliation state, or redesigning step order. The diagram does not mean B's and C's databases share one atomic transaction.

### 6.1. Perspective when C times out

Suppose B sends a Reserve command to C and sees no response before its deadline.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as A - Client
    participant B as B - Order API
    participant C as C - Inventory
    A->>B: POST /orders, key K
    B->>C: Reserve, operationId R
    C->>C: May commit reservation
    C--xB: Reply delayed/lost
    Note over B: Unknown whether R committed
    B-->>A: 503 or pending status per contract
    Note over A: Must query/continue with same identifier
~~~

**Crucial point:** B cannot infer that **C did not reserve stock** merely because C did not reply. If B sends a new Reserve command with a different identifier, C may reserve twice. Thus each critical operation needs a **stable identifier** for idempotency checks and execution.

When B returns a pending status, the server must provide tracking/reconciliation to resolve the final outcome. Do not pick **`202 Accepted`** unless the server has proof the request was accepted per contract—for example, durably persisted in a queue or job store.

### 6.2. Perspective when B commits then loses its response

Suppose C reserved stock, B committed the order and tried to send **`201 Created`**, yet A timed out.

**At A:** no success response yet.

**At B:** order **`ord_42`** exists, confirmed per contract.

**At C:** reservation record exists for operation R.

A's proper action is **checking status via `externalOrderId` or `operationId`**, or retrying with the **same `Idempotency-Key` K** if supported by contract. The unsafe action is creating a new request with a fresh ID "to be sure it succeeds."

### 6.3. When one system committed and the other did not

| B - Order DB | C - Inventory | State to manage |
| --- | --- | --- |
| Not written | Not reserved | Never started / rejected; safe to process again when appropriate |
| Written **pending** | Unknown whether C reserved | Query/reconcile C; do not assert success |
| Order written | C reserved stock | Can finalize per contract once preconditions confirmed |
| Order written | C rejected reservation | Transition order state, cancel, or run compensating workflow |
| Order not committed | C reserved stock | Risk of orphaned reservation; compensate or recover |
| B/C out of sync due to late events | Inconsistent | Apply reconciliation rules, source-of-truth precedence, and deduplication |

**There is no single ACID transaction** spanning independent services unless distributed transactions with specific constraints are implemented. In practice, many architectures adopt **saga/compensation**, idempotency, and eventual consistency. Clarify that compensating actions can fail and must be retried and monitored.

## 7. Defining boundaries for "received," "processed," and "committed"

In integration design, distinguish these milestones explicitly:

| Milestone | Example evidence | What is NOT yet guaranteed? |
| --- | --- | --- |
| **Bytes received** | Proxy read the request | Request validity or arrival at application handler |
| **Accepted** | API validated and persisted job/operation durably | Business completion |
| **Processing started** | Worker picked up job, wrote `running` state | Dependent systems committed |
| **Locally committed** | API's DB committed transaction successfully | Downstream consistency |
| **Downstream confirmed** | Received trustworthy reply from dependent system | Outermost client received response |
| **HTTP responded** | Server/gateway sent response onto wire | Client app read and accepted it |
| **Recorded at client** | Client parsed, validated, and saved ID/state | User definitely observed result on UI |

Saying "the server processed it" is usually **ambiguous**: did it enter the handler, write the DB, hear back from a partner, or send a response? Use specific milestones instead of an undefined word "processed."

### 7.1. Commit points and transaction boundaries

An API can write multiple tables in **one DB transaction** to ensure **all-or-nothing** within that DB. Yet an HTTP call to C and a write to B's DB are **two separate commit boundaries**.

Unsafe example:

~~~text
1. Deduct stock in C; C commits.
2. Save order in B; DB fails.
3. B returns 500.
4. Caller retries with a new request.
5. C deducts stock a second time.
~~~

Choose a strategy: reorder steps, pass consistent `operationId` and idempotency to C, save intermediate states, or design compensation/reconciliation. No simple ordering of steps automatically resolves every distributed failure mode.

## 8. Cancellation and timeouts: wait limits, not an undo button

### 8.1. Client-side timeout is the client's wait cap

~~~text
T0: Client sends POST.
T1: Server receives and begins work.
T2: Client timeout expires and stops waiting.
T3: Downstream completes.
T4: Server commits and attempts to send response.
~~~

If **T2 < T4**, the client seeing a timeout does not mean the server stopped at T2. Some frameworks expose cancellation tokens or detect closed sockets, yet handlers may **not automatically cancel** every downstream call and cannot unilaterally roll back what downstream already committed.

### 8.2. Server-side timeouts have multiple layers

| Timeout | Where set | Signals to inspect |
| --- | --- | --- |
| **Connect timeout** | Client or server connecting downstream | Connection not established within cap; another attempt may still be running |
| **Read/response timeout** | Caller awaiting reply from server/downstream | Result not received on time; remote may keep processing |
| **Request deadline** | Gateway or application | Total processing cap; whether downstream receives propagated deadline |
| **Idle timeout** | Proxy/load balancer | Connection inactive for specified window |
| **Job deadline** | Async worker | Job may be marked expired; committed side effects need reconciliation |

Time limits **should not be raised infinitely** to hide problems. Pick limits aligned with SLOs and architecture, paired with **status lookup and safe continuation** when limits are exceeded.

### 8.3. Propagating deadlines across systems

If the client waits only 2 seconds while the API calls downstream with a 10-second timeout, the server may keep burning resources long after the client gave up. A budget-based deadline policy curbs unnecessary work.

~~~text
Total budget at gateway: 2,000 ms
- Auth check + routing:    100 ms (illustrative)
- API + DB work:           300 ms (illustrative)
- Downstream:            1,300 ms (illustrative)
- Buffer margin:           300 ms
~~~

Numbers are illustrative only. In practice measure p95/p99 per step and account for variance. For jobs with critical side effects, canceling at deadline requires care: **stop waiting** does not equal **rollback**.

## 9. Retries, idempotency, and indeterminate state

### 9.1. "No success seen" is not sufficient condition to retry

For side-effect-free reads, retrying transient errors can be straightforward. For writes, retrying requires knowing **whether repeating the operation is safe**.

| Operation | Property per HTTP semantics | Practical notes |
| --- | --- | --- |
| **GET** | Safe, idempotent by intent | Subject to quotas; avoid overload retries |
| **PUT** | Idempotent per standard semantics | Server must implement properly; updates may emit logs/events, while intended resource effect is idempotent |
| **DELETE** | Idempotent per standard semantics | A subsequent DELETE may return 404; deletion effect remains consistent with intent |
| **POST** | Not idempotent by default | Creating orders/payments can create duplicates if resent |
| **PATCH** | Not idempotent by default | Setting a value can be idempotent; incrementing a counter usually is not |

These properties are **expected semantics**, not guarantees that every implementation obeys them. Never retry a write command solely because its HTTP method looks idempotent without verifying the contract and side effects.

### 9.2. `Idempotency-Key` for operations with side effects

An order-creation contract may support:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: partner-a-order-20261127-42

{
  "externalOrderId": "partner-a-order-20261127-42",
  "sku": "SKU-42",
  "quantity": 1
}
~~~

This example uses the key to identify **one order-creation intent**. If the caller times out, it can resend **that exact intent with the old key**.

Clearly specify:

1. **Key scope:** per tenant, client, endpoint, or business type; avoid collisions across callers.
2. **Key retention period:** how long the server recognizes retries; after expiry, reconcile via business key.
3. **Payload relationship:** same key with different payload must follow clear error rules (typically rejected).
4. **Concurrent requests:** two concurrent requests carrying the same key must never both create orders.
5. **Result state:** server stores committed result and supports replay/lookup. If still processing, return an appropriate status.
6. **Durability:** key and outcome must be persisted safely by transaction/design so crashes do not erase deduplication.
7. **Downstream:** the `operationId` passed to C must also be stable; deduplicating at B does not deduplicate at C if C is called again with a different key.

No `Idempotency-Key` works automatically just because a caller sends the header. There must be **published and verified server behavior**.

### 9.3. Bounded retry strategy

Appropriate retries can use exponential backoff with jitter:

~~~text
Attempt 1: initial call
Attempt 2: after ~200–400 ms
Attempt 3: after ~400–800 ms
Attempt 4: after ~800–1,600 ms
=> Stop when retry budget or overall deadline expires.
~~~

Intervals are illustrative, not universal settings. Honor **`Retry-After`** when returned by the server and supported by the client, and limit attempts at every layer.

If the SDK retries three times, the gateway retries three times, and the server retries downstream three times, total attempts can multiply into a traffic surge when a partner is slow. Deliberately assign which layer retries, measure actual attempt counts, and apply circuit breakers/backpressure where appropriate.

### 9.4. When outcome is unknown, provide a lookup path

An API should consider offering **`operationId`**, **`externalOrderId`**, or **`jobId`** so clients can inspect status after timeouts:

~~~http
GET /v1/order-operations/partner-a-order-20261127-42 HTTP/1.1
Authorization: Bearer <token>
~~~

~~~json
{
  "operationId": "partner-a-order-20261127-42",
  "state": "succeeded",
  "orderId": "ord_42"
}
~~~

If state is still uncertain:

~~~json
{
  "operationId": "partner-a-order-20261127-42",
  "state": "reconciling"
}
~~~

A **`reconciling`** status is meaningful only if the system has an actual process to verify and reach a final state. The contract must state **possible states, retention period, consistency, expected durations, access rights, and how clients handle each state**.

## 10. Asynchronous tasks and message queues: another state boundary

For prolonged processing, an API can accept the request and enqueue work.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant DB as Job DB / Outbox
    participant W as Worker
    participant D as Downstream
    C->>A: POST /imports (Idempotency-Key K)
    A->>DB: Save operation + work item
    DB-->>A: Commit
    A-->>C: 202 Accepted + operationId
    W->>DB: Fetch pending work
    W->>D: Execute integration
    D-->>W: Result
    W->>DB: Update succeeded/failed
    C->>A: GET /operations/{id}
    A-->>C: Stored status
~~~

### 10.1. `202 Accepted` needs a clear acceptance milestone

If the API returns `202` **before durably persisting the job** and the process crashes, the client was told "accepted" while no trace of the work survives. A reliable contract defines when a job counts as accepted and uses durable storage/recovery.

Even when durably stored, **`202` does not guarantee the job will succeed**. Downstream can still reject, exhaust quotas, time out, or hit business errors.

### 10.2. Queue acknowledgment and duplicate handling

A consumer might:

1. Receive a message.
2. Call downstream successfully.
3. Crash before acknowledging the message.
4. Broker redelivers the message.

If the consumer reprocesses without idempotency, downstream sees duplicate side effects. Therefore, **at-least-once delivery** must be paired with **deduplication/idempotent consumers** for business operations requiring duplicate protection.

Conversely, if a consumer acknowledges before performing the task and crashes, work can be lost without recovery mechanisms. When to acknowledge depends on the broker and processing design, and must be tested under crash scenarios.

### 10.3. What problem does transactional outbox solve?

Suppose B saves an order to the database and then must emit an **`OrderCreated`** event:

~~~text
B saves Order successfully
   |
   +--- process crashes before publishing event
          |
          +--- system C never learns about the new order
~~~

The **transactional outbox** pattern stores **the Order and an OutboxEvent in the same local DB transaction**. After commit, a publisher sends the event to the broker and can retry on failure.

Understand its limits:

- Outbox avoids **committing the DB while losing the event intent** when designed properly with a recovering publisher.
- The publisher may emit **duplicate events** if it crashes after publishing but before marking sent.
- Consumers still need idempotency or deduplication.
- Outbox **does not make B's and C's transactions globally atomic**.

## 11. Tracking each state with correlation and tracing

To investigate failed requests, stitch observations from caller, gateway, API, and downstream into one timeline.

### 11.1. Identifiers not to confuse

| Identifier | What is it for? | Characteristics |
| --- | --- | --- |
| **requestId** | Identifies one HTTP request or attempt | One retried business action can have multiple requestIds |
| **traceId** | Connects spans of a distributed trace | Can span multiple services and downstream calls |
| **correlationId** | Links multiple requests/messages in a business flow | Application convention; may outlive a single trace |
| **operationId / jobId** | Looks up progress and result of an operation | Must stay stable across retries/queries |
| **idempotencyKey** | Identifies the same operation intent to prevent duplicates | Scope and lifetime must be defined by contract |
| **business key** | Order/slip key from sender side | May carry its own uniqueness and authorization rules |

**One key cannot automatically replace all others.** A retry's `requestId` should be fresh to debug each attempt, while `idempotencyKey` typically stays identical to prevent duplicate creation.

### 11.2. Example minimal log structure

~~~json
{
  "timestamp": "2026-11-27T09:30:05Z",
  "service": "order-api",
  "event": "order_commit_succeeded",
  "requestId": "req-02",
  "traceId": "f4b8cda38b0a4a7b9f2d394c7096e101",
  "operationId": "op-42",
  "downstreamOperationId": "reserve-42",
  "attempt": 2,
  "durationMs": 187
}
~~~

This sample log separates "retry `requestId` `req-02`" from "unique operation `op-42`." To avoid data leaks, never dump full order bodies, tokens, financial details, or sensitive headers into logs.

When accepting **`traceparent`** or correlation headers from external clients, apply validation/length limits and trust policies, and never allow clients to spoof data access merely by knowing a `traceId`.

### 11.3. Naming log events accurately

Events should describe **confirmed actual milestones**, for example:

~~~text
request_received
request_validated
downstream_reserve_started
downstream_reserve_timeout
operation_reconciliation_started
inventory_reservation_confirmed
order_transaction_committed
http_response_write_started
http_response_write_failed
~~~

Never emit an ambiguous **`order_success`** event before business success preconditions are met. Log timestamps with consistent timezones/clocks; in distributed systems, clock skew can distort timestamps, so **causal ordering from traces, IDs, versions, and durable state** matters more than raw timestamp ordering.

## 12. Security and access control at each hop

An API call crosses multiple layers; passing authentication at one layer does not replace checks at others.

| Location | Checks to consider |
| --- | --- |
| Caller | Never send tokens in URLs/logs; verify TLS connections to the right target |
| Gateway | Client authentication, rate limits, body size limits, routing |
| API | Per-tenant/per-resource authorization, business validation, replay protection |
| Downstream | Calling-service authentication, authorization on target objects, quota limits |
| Queue/Storage | Producer/consumer permissions, encryption at rest/transit, retention, auditing |
| Status queries | Only authorized principals may view operation/job outcomes |

In particular, an **`operationId`** lookup endpoint for reconciliation **must not leak another tenant's order status** just because a caller guesses an ID. Status data can be sensitive and requires the same authorization rigor as the primary business API.

Moreover, a request rejected at the gateway does not prove "this order does not exist anywhere in the system": it only proves **the attempt seen at the gateway** failed its checks there. Another operation using a different key might still be running.

## 13. Designing error and status contracts so clients act correctly

An API contract should separate **succeeded, confirmed failed, in progress, and unknown after lost connectivity**.

Example rules table for **`POST /v1/orders`**:

| Server condition | Example contract response | Client handling |
| --- | --- | --- |
| Validation rejects before side effects | **400/422** + field error codes | Fix payload, do not retry verbatim |
| Order created and preconditions confirmed | **201** + **orderId** | Record outcome |
| Job durably accepted, work unfinished | **202** + **operationId** | Poll status with backoff |
| Duplicate **Idempotency-Key**, same intent, completed | Replay prior or equivalent result per contract | Treat as same operation |
| Duplicate key with different payload | **409 Conflict** or equivalent error | Fix key usage, do not invent new intent |
| Concurrent processing for same key | Pending status/409 per contract with lookup path | Wait and query |
| Quota exceeded | **429** + **Retry-After** if present | Throttle down; bounded retries |
| Downstream outcome uncertain | State **`reconciling`** if persisted, or transient error | Look up prior outcome before retrying |
| Infrastructure failure, unknown outcome | **5xx** or lost response | Outcome unknown; query/retry same key per contract |

Responses and error codes in the table are **illustrative design choices**. Notably, if the server failed to persist the operation, do not return "in progress" as though it were safely saved. On HTTP 500/503/504 after a write, the client must still account for the possibility that **side effects already happened**.

### 13.1. Example machine-processable error codes

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/idempotency-conflict",
  "title": "Idempotency key already used with different content",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST"
}
~~~

The **`code`** field is an example contract extension; it is not mandatory in Problem Details. Clients should rely on **stable error codes and business statuses** rather than parsing human-readable strings to decide retries.

### 13.2. Testable operation state machine

A suggested model:

~~~mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> running
    running --> succeeded
    running --> failed
    running --> reconciling
    reconciling --> succeeded
    reconciling --> failed
    accepted --> cancelled
    running --> cancellation_requested
    cancellation_requested --> cancelled
    cancellation_requested --> succeeded
~~~

The transition **`cancellation_requested → succeeded`** is not a bug in the diagram: when a user requests cancellation, a task may already have passed the point of no return or committed downstream. Clients must understand **canceling a pending request** differs from **undoing business effects that already happened**.

If **`succeeded → compensated`** or **`failed → manual_review`** can occur in practice, model them explicitly. **`failed`** must also distinguish *terminal failure with zero side effects* from *compensated* or *needs reconciliation*.

## 14. Handling strategies for common failure types

### 14.1. When the client receives no response

Procedure for write operations:

1. Persist **`operationId`/`idempotencyKey`/business key** at the caller before issuing the request, if supported by contract.
2. Send the request with that key and log a `requestId` for the attempt.
3. On timeout/disconnect, mark the client-side outcome as **unknown**, never automatically "confirmed failed."
4. Query the operation or created resource status by key.
5. If the server confirms it was not processed and the contract permits, retry **the same intent/key** with bounded backoff.
6. If state remains unknown, escalate to reconciliation/support. Never create a new request with a different key to work around the error.

### 14.2. When downstream times out

On the server:

1. Record **`downstreamOperationId`** and attempt.
2. Do not assume C did not commit.
3. Query downstream status by `operationId` if C's API supports it, or perform an idempotent retry with the same `operationId`.
4. If still undetermined, durably store a **`reconciling/pending`** state.
5. Return a response matching actual certainty and expose lookup for the caller.
6. Monitor and alert on overdue operations so unknown states do not linger unchecked.

### 14.3. When transaction compensation is needed

If B recorded an order while C failed to reserve inventory:

- B may transition the order to **`cancelled`** or **`awaiting_stock`**, depending on business rules.
- If C reserved stock while B could not create the order, B can issue **`release reservation`** with a stable `operationId`.
- If the compensation command times out, B again **does not know whether compensation succeeded**; reconcile the compensation operation.
- Define SLAs, operational ownership, and notification policies when automatic recovery fails.

**Compensation is not equivalent to an ACID rollback.** It is a new business operation with its own latency, errors, and consequences.

## 15. Measuring and monitoring state discrepancies across parties

Counting only HTTP 2xx and 5xx at the gateway is insufficient to know whether an integration is functioning properly.

| Metric | Benefit |
| --- | --- |
| **Request started/completed/aborted** per endpoint | Separates incoming, replied, and severed requests |
| **Client timeouts** and **gateway 502/504** | Detects failures to receive timely results |
| **Business operations accepted/succeeded/failed/reconciling** | Tracks business outcomes, not just HTTP |
| **Age of pending/reconciling operations** | Spots stuck work |
| **Downstream call attempts, timeouts, latency** | Reveals error sources and retry amplification |
| **Idempotency hit/conflict rates** | Surfaces duplicate calls and key misuse |
| **Compensation attempts/success/failure** | Confirms recovery from split state |
| **Queue depth, oldest age, redelivery count** | Detects backlogs, slow workers, and redelivered messages |
| **Reconciliation mismatch count** | Measures divergence between B and C data |

Maintain **separate SLOs** for HTTP latency/availability and for **business completion**. An API returning `202` in 30 ms 100% of the time still fails users if 20% of jobs get stuck. Conversely, writes succeeding while clients frequently time out indicate communication reliability and integration UX problems that must be fixed.

### 15.1. Avoid mixing clocks and units

If claiming **p95 latency ≤ 500 ms**, specify whether measured at caller or gateway, whether network/downstream time is included, over what window, and for what workload. For async jobs, define another metric such as **p95 time from accepted to terminal state**.

When using **cross-service traces**, clock skew can distort timestamp subtraction across hosts. Prefer tracing tools with reliable correlation and pair them with durable state logs for reconciliation when needed.

## 16. Testing failure boundaries with fault injection

Deliberately induce failures to test assumptions instead of testing only happy paths.

| # | Scenario | Verification expectation |
| --- | --- | --- |
| 1 | Client validation fails, no HTTP call made | No request hits the server for that attempt |
| 2 | Network drops before gateway gets full body | No false assumption about commit; incomplete body handled per contract |
| 3 | Request hits gateway, never reaches app | Client gets appropriate error; app has zero side effects for that attempt |
| 4 | App validation fails | Input error returned; no order or reservation created |
| 5 | Downstream returns business error **`OUT_OF_STOCK`** | API reflects confirmed failure, no useless retries |
| 6 | Downstream commits then loses response | API does not create unexpected extra reservation; reconciles or retries same `operationId` |
| 7 | Downstream times out before processing | Server still follows safe unknown-handling path |
| 8 | API DB commit fails after downstream reserved stock | Compensation/reconciliation runs; orphaned reservations detected |
| 9 | API commits then loses response to client | Retrying same idempotency key creates no second order |
| 10 | Two requests with same idempotency key arrive concurrently | Only one intent executes; consistent results |
| 11 | Same key with different payload | Conflict handled per contract |
| 12 | Client gets status/headers then body truncates | Not recorded as success without required response validation |
| 13 | Caller cancels in-flight request | Clarified whether handler/downstream continue or stop; state reconciled |
| 14 | Gateway returns `504` while upstream committed | Client locates completed operation; does not retry as new |
| 15 | App returns `202` after durably storing job | Worker continues even if client disconnects |
| 16 | Worker finishes then dies before acking message | Broker redelivery causes no duplicate side effects |
| 17 | DB commits Order and OutboxEvent, publisher dies | Event eventually emitted upon recovery |
| 18 | Publisher emits event then dies before marking sent | Consumer deduplicates |
| 19 | Concurrent retries in SDK/gateway/downstream | No load amplification beyond policy; retry budget enforced |
| 20 | Query `operationId` of another tenant | Rejected by authorization |
| 21 | Job waits past SLO threshold | Alerts fire, handling workflow and clear status lookup exist |
| 22 | Compensation command times out | Unknown compensation state is tracked and reconciled |

During testing, verify **all three data sources**: client result, API durable state, and actual downstream state. For instance, a "client timeout" test asserting only that the HTTP client raised an error will **miss** duplicate orders or double inventory reservations.

You do not need one tool for the entire matrix; combine integration tests, fault-injecting proxies, database/broker fault injection, and log checks. What matters is **reproducing failures at exact boundaries** and verifying business outcomes.

## 17. Case exercise: why did the system create two orders?

**Context:** A partner creates orders on Order API with a valid **`externalOrderId`**. Each POST takes 1–3 seconds. The SDK has a 2-second timeout; whenever it times out, the SDK sends a new POST with a **different `externalOrderId`**. Order API in turn calls Inventory C to reserve stock.

After one minute, the partner discovers two nearly identical orders and two reservations.

**Clues to investigate:**

- The SDK created a **new intent** when it only meant to retry the old intent.
- Client timeout can happen **after** Order API committed.
- The two submissions had different `requestId`s despite sharing the same business intent.
- Inventory C could not deduplicate because `operationId` changed.
- The backend may lack a status lookup endpoint by stable business key.

### 17.1. Redesign direction

- Caller generates a **stable `externalOrderId`** for one logical order.
- Each retry sends the **same `Idempotency-Key`** per contract.
- B durably stores keys and operation state, verifying matching key/payload.
- B passes a **stable `downstreamOperationId`** when calling C and defines reconciliation.
- On timeout, client marks state **unknown**, uses lookup API, or safely retries.
- Both sides measure request attempts separately from business operations to detect retry amplification.

### 17.2. Questions learners should answer

1. Why does a **2-second timeout** not prove the server created no order?
2. What is the difference between **`requestId`** and **`Idempotency-Key`**?
3. If B committed the order but lost the response, which identifiers must the retry carry?
4. If C reserved stock while B missed the response, what must B reconcile before sending a new Reserve?
5. If a job received `202`, what status must the client check to know the order **actually completed**?
6. Why is monitoring only the HTTP 2xx rate insufficient to confirm an integration is safe?

**Hints:** (1) Timeout only shows the client's wait limit expired. (2) `requestId` identifies an attempt; `idempotencyKey` identifies an intent. (3) Use the same key/intent and look up the operation. (4) Verify reservation by stable `operationId`. (5) Terminal business state and related downstream data. (6) HTTP responses and multi-system commits are distinct milestones.

## 18. Checklist before finalizing an API contract

For every endpoint with side effects or downstream calls, agree on:

1. **Completion definition:** what milestone corresponds to HTTP 200/201/202? Durably saved or business-committed?
2. **Transaction boundaries:** which changes sit in one local transaction, and which belong to other systems?
3. **Idempotency:** which key, scope, TTL, concurrency handling, and differing-payload rules?
4. **Indeterminate state:** how do client and server look up outcomes after timeouts?
5. **Retry conditions:** which errors retry, backoff/jitter, `Retry-After`, attempt limits, and overall deadline?
6. **Async states:** state set, transitions, operation/job TTL, result and failure notifications.
7. **Downstream failures:** business codes, transient errors, timeouts, and verifying whether downstream committed.
8. **Compensation/reconciliation:** ownership, SLAs, retries, alerts, and manual procedures.
9. **Security:** service-to-service auth, status-lookup authorization, protecting idempotency keys and sensitive logs.
10. **Observability:** `requestId`/`traceId`/`correlationId`/`operationId`, post-commit event logs, pending/reconciling metrics.
11. **Performance:** per-layer timeouts, internal call counts, retry amplification, queue backlogs, and completion SLOs.
12. **Compatibility:** when adding new states, changing errors, or altering success semantics, how do older clients behave?
13. **Testing:** do tests include fault injection for post-commit lost response, downstream timeout, pre-ack crash, and duplicate handling?

The answers must appear in **API documentation, request–response examples, error schemas, runbooks, and contract tests**. Otherwise, caller and provider easily make conflicting assumptions about the same network failure.

## 19. Key Takeaways

- A request has **three state perspectives**: caller, API server, and dependent systems. No single HTTP signal proves all three are synchronized.
- **Timeouts, disconnects, or 5xx codes do not prove an operation did not commit.** For writes, the outcome may be **unknown** from the client's perspective.
- **`202 Accepted`** describes acceptance for processing; **`201 Created`** describes resource creation per contract. State clearly how far auxiliary steps have completed.
- **Client cancellation** stops waiting but does not automatically roll back side effects at the server or downstream.
- Integration reliability requires **idempotency, stable business keys, bounded retries, status-lookup endpoints, reconciliation, and compensation** in the right places.
- **HTTP logs alone are insufficient:** business operation states, downstream states, queues, and durable commit milestones are required to find root causes.
- A sound API contract distinguishes **received, accepted, processing, committed, replied, and observed**, while specifying how to recover when any step is interrupted.

When all three parties share definitions of state and failure behavior, integrated systems can handle request–response exchanges predictably even when networks lag, responses go missing, downstreams fail, or users retry operations.
