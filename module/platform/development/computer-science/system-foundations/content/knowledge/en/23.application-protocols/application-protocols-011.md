# Safety, Idempotency, and Retry Semantics

In networked systems, a client sends a request to a server without always receiving a response. Connections can drop, packets can be lost, a server may finish processing before its reply fails to arrive, or a gateway may time out before the backend completes. The client then faces a difficult question: did the operation actually execute or not?

If the client retries the request, the system might recover smoothly—or execute side effects twice. Read requests can generally be retried safely; payment or order-creation requests require protection against duplicate execution. Therefore, application protocol design demands a firm grasp of **safe semantics**, **idempotency**, and **retry semantics**.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners link networking and application protocols to system reliability. This lesson explains how HTTP defines safe and idempotent methods, why timeouts create ambiguous outcomes, and how APIs use idempotency keys, request tracking, and retry policies to curb duplicate side effects.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish safe HTTP methods from idempotent HTTP methods.
- Explain why a request may have executed even when the client receives no response.
- Distinguish retrying requests, at-least-once delivery, multiple executions, and idempotent business effects.
- Design APIs with idempotency keys to prevent duplicate side effects.
- Choose when to retry based on error type, method, deadline, and outcome certainty.
- Apply exponential backoff, jitter, retry budgets, and `Retry-After`.
- Identify retry storms, duplicate requests, and concurrency races when identical requests arrive simultaneously.
- Build test workflows for API idempotency and resilience.

## 1. Core problem: sending a request and receiving a response are separate events

A simple HTTP exchange can be pictured as:

~~~text
Client                         Server
  |                               |
  | -------- Request ----------> |
  |                               | Process business logic
  | <------- Response ---------- |
  |                               |
~~~

In practice, the response can be lost after the server completes processing:

~~~text
Client                         Server
  |                               |
  | -------- Request ----------> |
  |                               | Insert order successfully
  |                               | Commit transaction
  |          X Response lost      |
  |                               |
  | Timeout                       |
  |                               |
  | -------- Retry ------------> |
  |                               | May create a second order
~~~

The client knows only that no response arrived within its wait window. It cannot definitively conclude that the server never received or executed the request.

Three common scenarios arise:

1. **Request never reached server:** connection failed before the server received or processed it.
2. **Server did not finish:** request arrived, yet the server is still processing or crashed mid-way.
3. **Server finished, reply lost:** side effects already committed, while the client remains unaware of the outcome.

The third scenario is especially hazardous for resource creation, payments, sending emails, or reservations. Without duplicate detection on the server, client retries repeat the side effect.

That is why retrying is not purely a networking action—it is a business-semantics decision.

## 2. Safe HTTP methods

Under HTTP semantics, a method is **safe** when the client does not request any business-state change through that request. The client only asks to read or observe information.

HTTP methods defined as safe include:

- **GET:** retrieve a representation of a resource.
- **HEAD:** retrieve metadata like GET without requesting a response body.
- **OPTIONS:** query communication options or capabilities of a resource/server.
- **TRACE:** diagnose request paths; often disabled for security.

Safe does not mean the server writes literally nothing. Servers can still record access logs, increment counters, emit telemetry, or store operational metrics. What matters is that the client did not request altering the resource's business state.

For instance, a GET on a product page might increment a server-side view counter. Recording views is an auxiliary side effect; the requested semantics of GET remain retrieving product info.

Conversely, never design a GET endpoint to delete accounts or debit money simply for URL convenience. Browsers, proxies, crawlers, prefetchers, or caches can fire GET requests automatically, inadvertently triggering unwanted actions.

### 2.1. Safe endpoint example

~~~http
GET /products/482 HTTP/1.1
Host: shop.example
Accept: application/json
~~~

This request fetches product details. Retrying GET when a response drops normally causes no extra business side effects.

### 2.2. Safe is not synonymous with idempotent

A safe method is also idempotent under HTTP semantics, yet the two concepts answer different questions:

- Safe: does the request intend to mutate business state?
- Idempotent: does executing once or repeating many times produce the same intended effect on server state?

A read request is usually both safe and idempotent. By contrast, DELETE is not safe because it requests a state change, yet it is idempotent under HTTP semantics.

## 3. Idempotency

An operation is **idempotent** if performing it once or repeating it multiple times yields the same intended effect on system state.

It can be expressed with a state transition function \(f\):

\[
f(f(S)) = f(S)
\]

Where \(S\) is the initial system state. After the first application, applying the same operation again produces no further intended state change.

### 3.1. Examples of idempotent operations

**Setting an account status to locked:**

~~~http
PUT /accounts/73/status HTTP/1.1
Content-Type: application/json

{"status":"locked"}
~~~

After the first request, the account status is `locked`. Resending the same request keeps the account `locked`; the intended effect does not change further.

**Deleting a resource:**

~~~http
DELETE /documents/91 HTTP/1.1
~~~

The first call may delete the document. Subsequent calls find it already gone, so the final state remains "document does not exist." Even if response codes differ between calls, the intended effect on resource state remains idempotent.

### 3.2. Examples of non-idempotent operations

**Incrementing a counter:**

~~~http
POST /counters/weekly/increment HTTP/1.1
Content-Type: application/json

{"amount":1}
~~~

If processed twice, the counter rises by two units. The outcome differs from processing once.

**Creating a new payment transaction:**

~~~http
POST /payments HTTP/1.1
Content-Type: application/json

{"order_id":"ORD-2048","amount":500000}
~~~

If every call spawns a new payment, retries can create two charges for the same order.

### 3.3. Idempotency does not require identical responses

Idempotency concerns intended effects on server state, not requiring every call to return identical HTTP codes or bodies.

For example:

- First DELETE returns `204 No Content` because the resource was just deleted.
- Second DELETE returns `404 Not Found` because it is already gone.

The responses differ, yet the final state is identical: the resource does not exist.

Similarly, a PUT request might return `201 Created` initially and `200 OK` or `204 No Content` subsequently depending on implementation. Evaluate final business state and requested effects.

### 3.4. Business idempotency requires clear boundaries

An API can be idempotent on its primary resource while still emitting auxiliary events like logs, audit entries, or notifications. Design docs must specify which business effects are protected and which are auxiliary telemetry.

If every retry sends another email, deducts another fee, or issues a new invoice, the overall business operation is not truly idempotent even if the primary database row stays unchanged.

## 4. Safe and idempotent across HTTP methods

Standard HTTP semantics classify methods as follows:

| Method | Safe | Idempotent | Typical meaning |
|---|---|---|---|
| GET | Yes | Yes | Read resource |
| HEAD | Yes | Yes | Read metadata |
| OPTIONS | Yes | Yes | Query communication options |
| TRACE | Yes | Yes | Request diagnostics |
| PUT | No | Yes | Create or replace resource state per sent representation |
| DELETE | No | Yes | Delete resource |
| POST | No | Not by default | Process content or trigger action |
| PATCH | No | Not by default | Apply partial modification |

Notes:

- PUT is designed to replace or create resource state at the target URI. Resending the same representation maintains the same final state.
- DELETE is idempotent even if subsequent calls return 404.
- POST typically creates resources or triggers actions, so it is not idempotent by default.
- PATCH may or may not be idempotent depending on the patch payload and server implementation. Setting `status` to `locked` can be idempotent; adding 100 to a balance is not.

Never infer behavior from method names alone. Check the specific API contract, because servers can violate HTTP semantics or introduce unexpected side effects.

## 5. Why do timeouts create uncertain outcomes?

A timeout is simply a component's wait limit. It is not proof that the server aborted processing or rolled back its transaction.

Suppose a client sends an order creation request. The server inserts the order into the database and sends a reply. If the connection breaks after commit but before the reply reaches the client, the client sees a timeout even though the order already exists.

~~~text
Client                  API Server                 Database
  |                         |                          |
  | POST /orders            |                          |
  |------------------------>|                          |
  |                         | INSERT order             |
  |                         |------------------------->|
  |                         | COMMIT                   |
  |                         |<-------------------------|
  |      Response lost      |                          |
  |< - - - X - - - - - - - |                          |
  |                         |                          |
  | Timeout                 |                          |
  |                         |                          |
  | Outcome unknown         |                          |
~~~

The client cannot reliably distinguish between:

- Request never arrived at server.
- Server is still working.
- Server committed, but reply was lost.

Some systems expose status queries by request ID or operation ID so clients can check outcomes. Without such mechanisms, retrying a non-idempotent operation risks duplicate side effects.

### 5.1. Multi-layer timeouts

A request may traverse client, load balancer, API gateway, service, queue, and database, each with its own timeout. Example:

- Client waits up to 10 seconds.
- Gateway waits on backend up to 8 seconds.
- Backend executes a task taking 12 seconds.
- Client times out while the backend may keep running or commit.

A gateway returning `504 Gateway Timeout` does not prove the backend did not run the task. Similarly, a client closing its socket does not automatically guarantee the server aborts work.

Designs should specify timeouts, cancellation, and task states at every layer. For long-running work, return an operation ID so clients poll status instead of holding one HTTP connection open excessively.

## 6. Retries and delivery guarantees

Retrying means resending a request after an error or timeout. Distinguish transmission counts from how many times business side effects run.

### 6.1. At-most-once

At-most-once strives to ensure an operation executes no more than once. If a request or reply drops, the client may not know whether execution happened; the system may drop tasks.

At-most-once prevents duplicates at the risk of missed execution.

### 6.2. At-least-once

At-least-once keeps resending or redelivering until confirmation arrives per policy. Work gets a chance to execute, though it may execute multiple times unless duplicates are recognized.

Queues may redeliver messages if a consumer finishes work but loses its acknowledgment. Consumers need deduplication or idempotent operations.

### 6.3. Exactly-once and practical boundaries

**Exactly-once** describes a business effect occurring once even when messages are retried. Across distributed clients, networks, services, databases, and external systems, guaranteeing this end-to-end is very hard.

Systems commonly achieve it within a scoped boundary by combining:

- At-least-once delivery.
- Duplicate detection via stable IDs.
- Durable recording of IDs and outcomes.
- Executing business updates and deduplication markers in the same transaction when possible.
- External systems supporting idempotency or reconciliation.

This yields **effectively-once business effects** within a defined scope. It does not mean the network sent only one packet or the server saw only one HTTP request.

Always state the exact scope of exactly-once: within one database, one consumer, one transaction, or across services. When side effects span external systems like payment gateways or email providers, extra coordination protocols remain essential.

## 7. Idempotency keys: preventing duplicate side effects

For POST operations that are not inherently idempotent, APIs can provide an **idempotency key** mechanism. The client generates a unique key for a business intent and reuses that same key across all retries of that operation.

Example:

~~~http
POST /payments HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: 2f0c3b2e-7d81-4d51-9d91-8b3f0a4a72c1

{
  "order_id": "ORD-2048",
  "amount": 500000,
  "currency": "VND"
}
~~~

If the client times out, it retries the exact request with the exact `Idempotency-Key`. The server checks the key:

- If unseen, the server processes the request and stores the outcome bound to the key.
- If completed with identical request content, the server replays the stored outcome.
- If already used with different content, the server rejects the request per API contract.
- If still processing, the server can return an in-progress status or instruct the client to query again.

Crucial rule: clients must reuse the same key for the same business intent. Generating a fresh key per retry makes the server treat each retry as a brand-new operation, causing duplicate charges.

### 7.1. Key generation and scoping

Keys are usually client-generated random UUIDs or sufficiently unique identifiers. Servers should scope keys, e.g., combining:

- Account or tenant.
- API operation or endpoint.
- Idempotency key.
- Optionally API version or business type.

Never use a bare global string ignoring caller identity. Two different customers could collide or intentionally probe keys; tenant scoping prevents cross-tenant conflicts.

Idempotency keys are not passwords and never replace authentication or authorization. Servers still verify caller permissions to execute and query outcomes.

### 7.2. Storing request fingerprints

Servers typically store a fingerprint or hash of the request payload alongside the key. On seeing the key again:

- Same key, same payload: replay stored result or report in-progress.
- Same key, different payload: return conflict error per contract.

For instance, a customer sends key `K` for a 500,000 VND payment, then reuses `K` for 700,000 VND. The server must not silently treat them as identical; it must reject the mismatch.

Fingerprints should cover meaningful business fields, API version, and caller identity. Avoid blindly hashing entire raw HTTP requests if volatile fields like trace headers or JSON key ordering vary insignificantly.

### 7.3. Storing state and results

An idempotency table might store:

| Field | Meaning |
|---|---|
| `scope` | User, tenant, or operation scope |
| `key` | Idempotency key |
| `request_hash` | Request fingerprint |
| `status` | `IN_PROGRESS`, `COMPLETED`, or defined error state |
| `response_code` | Recorded response status code |
| `response_body` | Replayable response payload |
| `resource_id` | Created resource or transaction ID |
| `created_at` | Record creation timestamp |
| `expires_at` | Policy expiration timestamp |

Servers must define exactly which results are stored and replayed. For example, early validation errors occurring before side effects may not need long-lived lockouts like committed transactions. Contracts must remain consistent so clients know whether to retry or start a new intent.

### 7.4. Concurrent requests with the same key

Two requests carrying the same idempotency key can hit the server almost simultaneously. If both check "does not exist" and proceed to charge, deduplication fails.

The server needs an atomic step to claim the key, such as:

- A unique constraint on `(scope, key)`.
- Insert-if-absent or locking transactions.
- Atomically setting `IN_PROGRESS`.
- The second request reads the current state and either waits, returns in-progress, or replays the completed outcome.

Illustrative flow:

~~~text
BEGIN TRANSACTION
  Try inserting (scope, key, request_hash, IN_PROGRESS)
  If key already exists:
      Compare request_hash
      If mismatch: return conflict error
      If COMPLETED: return stored outcome
      If IN_PROGRESS: return in-progress status
  If insert succeeded:
      Execute business changes
      Save resource_id and outcome
      Update status to COMPLETED
COMMIT
~~~

When business updates and the idempotency record share one database transaction, both commit or roll back atomically. When side effects hit external systems, extra coordination is needed to prevent external execution while internal transactions roll back.

### 7.5. Idempotency key retention lifetime

Never expire keys too early. If a client retries after key eviction, the server treats the old request as brand-new and duplicates side effects.

Retention windows should reflect:

- How long clients may retry.
- How long queues or gateways may redeliver.
- How long users may resubmit actions.
- Business rules and audit needs.
- Future transaction status lookups.

For financial transactions, durable business records may outlive technical idempotency key TTLs. Idempotency tables need not be the sole source of historical lookups.

## 8. Designing retry policies

Never retry every failure or retry endlessly. A retry policy should specify which errors are transient, which operations are safe to retry, and how much deadline budget remains.

### 8.1. Error classification

| Condition | Possible meaning | Typical handling |
|---|---|---|
| DNS or connect error before sending | Server likely never received request | Bounded retries allowed |
| Connection reset after sending | Execution outcome unclear | Retry only if idempotent or key-protected |
| Timeout | Server may still run or have committed | Treat outcome as uncertain |
| `408 Request Timeout` | Server did not receive full request in time | Retry per contract and deadline |
| `429 Too Many Requests` | Rate limited | Respect `Retry-After` and back off |
| `500 Internal Server Error` | Server fault; side effects may have occurred | Retry only when safe per contract |
| `502 Bad Gateway` | Invalid upstream response at gateway | May be transient; consider idempotency |
| `503 Service Unavailable` | Temporary unavailability | Respect `Retry-After` if present |
| `504 Gateway Timeout` | Upstream did not reply in time | Backend may have executed; protect against duplicates |
| `400 Bad Request` | Invalid request | Fix request; do not retry unchanged |
| `401 Unauthorized` | Missing or expired credentials | Refresh auth per workflow, then re-evaluate |
| `403 Forbidden` | Insufficient permissions | Do not retry repeatedly unless permissions change |
| `404 Not Found` | Resource missing | Handle per business logic; do not retry blindly |
| `409 Conflict` | State or version conflict | Fetch fresh state and resolve conflict |
| `501`/`505` | Unsupported feature or version | Generally do not retry |

HTTP status codes tell only part of the story. Inspect headers, bodies, operation type, failing layer, and API contract. For example, `500` can occur either before or after commit; never assume every `500` means zero side effects.

### 8.2. Exponential backoff

If many clients retry immediately, an overloaded server gets hammered harder. **Exponential backoff** increases delays between attempts:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where:

- \(d_0\): initial base delay.
- \(n\): number of retries performed so far.
- \(d_{\max}\): maximum delay cap.

Example with \(d_0 = 0.5\) seconds and \(d_{\max} = 8\) seconds:

| Retry attempt | Base wait time |
|---:|---:|
| 1 | 0.5 seconds |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| 5 | 8 seconds |
| 6 | 8 seconds |

The upper cap stops delays from growing endlessly. In practice, clients also enforce overall deadlines and maximum attempt counts.

### 8.3. Jitter

If all clients share identical backoff schedules, they wake up and retry in synchronized waves. **Jitter** adds randomness to delays to spread load.

One form of full jitter:

\[
d_n = \operatorname{random}(0,\min(d_{\max},d_0 \times 2^n))
\]

For example, if the base wait is 4 seconds, the client picks a random delay between 0 and 4 seconds. Clients avoid hitting the server at the exact same instant.

### 8.4. Retry-After

Servers can return `Retry-After` to tell clients when or how long to wait before retrying, commonly with `429` and `503`.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

Clients should honor this hint within their deadline and policy limits. If the suggested delay exceeds business deadlines, clients can stop retrying, queue the task, or surface a pending state.

### 8.5. Attempt limits and deadlines

A complete retry policy defines:

- Maximum retry count.
- Overall deadline.
- Per-attempt timeout.
- Backoff and jitter.
- Allowlist of retryable errors.
- Stop conditions on user cancellation or expiration.
- Recording uncertain states for reconciliation.

Never let every layer retry independently without a shared budget. For example, 3 client retries × 3 gateway retries × 3 service retries can generate up to 27 backend calls for one user intent.

### 8.6. Retry budgets and circuit breakers

A **retry budget** caps the fraction of traffic allowed to consist of retries over a time window. During degradation, budgets prevent retries from consuming most serving capacity.

A **circuit breaker** temporarily halts requests to a continuously failing service. After a cooldown, it allows limited probe calls to check recovery.

Both complement backoff: backoff spaces out retries, retry budgets cap total retry volume, and circuit breakers relieve failing dependencies.

## 9. Retries across clients, gateways, services, and message queues

Distributed systems can retry at several layers. Without a shared contract, one intent can multiply across layers.

### 9.1. Client retries

Clients typically retry on network errors, timeouts, or temporary unavailability responses. Clients must retain the same idempotency key for a single business intent.

Never generate a new key after a timeout, and never retry endlessly after user cancellation or deadline expiration.

### 9.2. Gateway retries

Gateways may retry backends on connect failures or transient errors. However, gateways often lack full business context for a request. Retry rules must align with HTTP methods, endpoints, and published API idempotency guarantees.

A gateway blindly retrying a payment POST without idempotency keys can cause double charges.

### 9.3. Service dependency retries

Services may retry calls to databases, caches, queues, or external APIs. Avoid nested retry multiplication with clients and gateways. Internal retries must still respect transactions, deadlines, and side-effect state.

### 9.4. Message queues and consumers

Message brokers redeliver messages if consumers fail to acknowledge in time or crash. Consumers should track processed message IDs or business event IDs and execute idempotent business logic.

A common pattern is the **inbox pattern**:

1. Consumer receives a message.
2. Within one transaction, check if `message_id` was already processed.
3. If unseen, insert `message_id` and apply business changes.
4. Commit the transaction.
5. Acknowledge the message only after results are durable.

If redelivered, the consumer sees the existing ID and skips reapplying side effects.

### 9.5. Transactional outbox

When a service updates a database and must also emit an event, the database can commit while event publishing fails, or publishing can succeed while the database rolls back.

**Transactional outbox** writes business updates and an outbox event row inside the same database transaction. A separate worker reads the outbox and publishes events; consumers apply deduplication to handle redeliveries.

Outbox does not make networks deliver once. It keeps data changes and emitted events consistent, while inbox or idempotent consumers handle duplicate delivery.

## 10. Scenarios requiring careful decisions

### 10.1. Creating an order after timeout

A client sends a POST to create an order and times out. If the API supports idempotency keys, the client resends with the same key. The server replays the created order ID if the first attempt committed.

Without a key, the client should query by business request ID or order status before issuing a fresh POST. Sending a new POST immediately risks duplicate orders.

### 10.2. Payments via external providers

An internal service calls a payment gateway. The gateway may capture funds while its response drops. The service must not issue another charge under a fresh ID.

Use provider-supported idempotency keys, persist payment operation IDs, and implement status polling or reconciliation. If a provider lacks idempotency support, run reconciliation using transaction references and provider settlement reports.

### 10.3. Sending emails or messages

Sending an email is a hard-to-reverse side effect. If the server sends the email and loses the provider acknowledgment, retrying can send duplicate emails.

Use unique notification IDs, deduplication tables, or providers supporting idempotency. Still, if a provider lacks deduplication guarantees, plan how duplicate notifications are tolerated or handled.

### 10.4. Updating resource status

Setting an order's state to `shipped` can be idempotent when the API expresses target state. Issuing an imperative "ship next package" command can create new side effects. Prefer declarative state APIs or explicit operation IDs to identify actions.

## 11. Testing idempotency and retries

An API should only be considered retry-safe after testing sequential, concurrent, and mid-flight failure scenarios.

### 11.1. Testing repeated identical requests

Send the exact same request with the exact same idempotency key multiple times:

- Exactly one resource or transaction must be created.
- Repeat calls must return consistent outcomes per contract.
- Business state must not change further.
- Logs and audits may record multiple calls, without creating unintended business side effects.

### 11.2. Testing same key with different payload

Send the same idempotency key while changing `amount`, `order_id`, or key fields. The server must detect the conflict and reject per contract instead of returning old outcomes for new payloads.

### 11.3. Testing concurrent requests

Send multiple requests sharing one key concurrently. Verify that:

- Only one request wins the right to execute side effects.
- Concurrent requests receive in-progress or cached completed outcomes.
- No duplicate business rows are inserted.
- Unique constraints and transactions hold under load.

### 11.4. Testing lost responses after commit

Simulate the server committing database changes and dropping the reply before the client receives it. The client retries with the same key. The result must replay the committed outcome without executing side effects a second time.

This is one of the highest-value tests because it reproduces the exact ambiguity of real-world timeouts.

### 11.5. Testing key expiration and server recovery

Verify behavior when:

- An idempotency key has expired.
- The server restarts while a request is `IN_PROGRESS`.
- Database connectivity drops mid-transaction.
- A worker crashes after calling an external system but before saving results.
- A client retries after a long delay.
- Two API nodes receive the same key simultaneously.

Define recovery policies for stuck `IN_PROGRESS` records, processing timeouts, and side-effect reconciliation. Never leave `IN_PROGRESS` records stuck forever without a way to determine completion or recovery.

## 12. Designing clear API contracts

API documentation must tell clients how to retry requests and look up outcomes.

For side-effecting endpoints, contracts should state:

- HTTP method and safe/idempotent semantics.
- Whether `Idempotency-Key` is supported.
- Key scope and retention period.
- Behavior when the same key carries a different payload.
- Behavior when a duplicate request arrives while still in progress.
- Retryable error codes.
- Timeout semantics and how to query status.
- `Retry-After` handling.
- Deadlines and rate limits.
- Which side effects are deduplicated.

Example contract for a payment creation endpoint:

~~~http
POST /payments
Idempotency-Key: <unique-operation-key>
~~~

Rules:

1. Client generates one key per payment intent.
2. Every retry of that intent reuses the same key and payload.
3. Server stores key, fingerprint, payment ID, and result.
4. Same key + same payload replays the recorded result.
5. Same key + different payload returns a conflict error.
6. In-progress requests return the specified status without creating a second payment.
7. Client can query status via payment ID or operation ID.
8. Key retention duration is explicitly published.

A clear contract aligns clients, gateways, and services without guessing whether retries are safe.

## 13. Practical principles

- Use GET/HEAD for reads and keep them safe under HTTP semantics.
- Use PUT when clients declare desired resource state; use DELETE for idempotent deletion requests.
- Never assume POST or PATCH is automatically idempotent.
- For resource creation or non-idempotent side effects, provide idempotency keys or stable operation IDs.
- Keep both key and payload unchanged across retries of the same intent.
- Persist keys and outcomes durably, guarding concurrency with atomic constraints.
- Use exponential backoff and jitter, bounded retry counts, and deadlines.
- Honor `Retry-After` and server rate limits.
- Avoid uncoordinated nested retries lacking a shared budget.
- Use inbox/outbox or reconciliation when side effects span multiple services.
- Test lost responses after commit, concurrent duplicates, and server restarts.
- Log request IDs, idempotency keys, operation IDs, and outcomes to aid debugging without logging unnecessary secrets.

## 14. Self-check questions

1. Is a GET request that increments a server-side view counter still considered safe? Why?
2. DELETE for the same resource is sent twice. Why is the method still idempotent even though the second response may be 404?
3. A client sends a payment POST; the server commits, but the reply is lost. Why can retrying create a duplicate payment?
4. What property of a PUT request setting account status to `locked` makes it idempotent?
5. Why is PATCH not idempotent by default?
6. How should an idempotency key be reused when a client retries?
7. Two requests with the same idempotency key arrive concurrently. What must the server protect?
8. What problems do exponential backoff and jitter solve?
9. Why does `504 Gateway Timeout` not prove the backend failed to execute the task?
10. Where do the inbox pattern and transactional outbox strengthen reliability?
11. If an idempotency key expires too early, what risk arises?
12. With what scope must "exactly-once" be stated in distributed systems?

**Suggested answers:**

1. Yes, if the requested intent remains reading information; auxiliary telemetry counters or logs do not turn GET into a business-state mutation request.
2. Because the intended effect is that the resource no longer exists; repeating it causes no further change to the final state.
3. The client does not know if the server committed; a second request can create another payment if the server lacks duplicate detection.
4. It sets the resource to the same target state; resending produces no additional business change.
5. PATCH can apply increments, appends, or relative operations where each repetition causes further changes.
6. Reuse the exact same key and payload for every attempt of the same business intent.
7. Claiming the key must be atomic; unique constraints or appropriate transactions ensure only one request runs side effects.
8. Backoff slows retry cadence during sustained errors; jitter spreads retries to avoid synchronized bursts across clients.
9. The gateway may time out while the backend keeps running or has already committed.
10. Inbox helps consumers recognize already-processed messages; outbox binds database updates and emitted events in one transaction.
11. Late retries may be treated as brand-new requests and execute side effects again.
12. Always state the exact scope, such as within one database transaction, one consumer, or a cross-service workflow; never claim generically that the network delivers once.

## 15. Conclusion

Safe and idempotent are two core properties defining how requests may be retried. Safe expresses that no business-state mutation is requested; idempotent expresses that intended effects do not change under repetition.

Timeouts leave clients uncertain how far servers progressed. Consequently, retries must rely on method semantics, task status, idempotency keys, and bounded policies. For side-effecting actions, servers must atomically record requests and outcomes, handle concurrent duplicates, and reconcile external side effects outside the transaction.

A reliable system never assumes the network delivers only once. It is designed so retries remain controlled, outcomes can be queried, and duplicate side effects are prevented within defined business boundaries.
