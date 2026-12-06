# Timeout After Server Processing and Unknown Outcomes

## 1. Context: No Response Does Not Mean the Operation Failed

In a REST API, a client sends a request over the network and receives an HTTP response. Yet between those two actions lie many failure points: the connection drops, a reverse proxy times out, the client app closes, the server restarts, the response gets lost, or a gateway returns a timeout even though the backend continues processing.

Consider an order creation request:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <test-token>
Content-Type: application/json
Idempotency-Key: order-attempt-7f2d

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":2}]}
~~~

The server may have **saved the order and committed the transaction**, yet the `201 Created` response never reaches the client. The client knows only that its wait timer expired; it **cannot know for sure** the business outcome. If the app immediately issues a new request with a different idempotency key, it may create two orders. For payments, the same mistake can cause double charges.

This lesson belongs to the **Idempotency and Retries** chapter of the **INTEGRATION_API_REST** module, where HTTP methods, status codes, data contracts, authentication, authorization, error handling, and testing must work together for reliable operations.

After this lesson, learners will be able to:

1. Distinguish **confirmed failure**, **confirmed success**, and **unknown outcome** after a timeout.
2. Explain why an **HTTP timeout is not a transaction rollback** and why blind retries are dangerous.
3. Design idempotency keys, request fingerprints, key scopes, retention policies, and retry response behavior.
4. Place transaction boundaries to prevent duplicates during concurrent requests or post-commit server crashes.
5. Distinguish local DB processing from side effects to payment gateways, message brokers, and external partners.
6. Design status lookup endpoints, reconciliation, retry/backoff, HTTP/OpenAPI contracts, and error handling.
7. Test by deliberately injecting timeouts at the riskiest execution windows.

> **Core principle:** A timeout describes *observing the result over the communication channel*, not *the committed state of business logic*. When the outcome is unknown, first use a reliable identifier/lookup mechanism to determine or continue **the same operation**—never create a new operation automatically.

## 2. Failure Points and "Unknown Outcomes"

### 2.1. Same Timeout, Four Different Realities

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Orders API
    participant D as Database
    C->>G: POST /orders (key K)
    G->>A: Forward request
    A->>D: INSERT order + idempotency record
    D-->>A: COMMIT succeeded
    A-->>G: 201 Created
    Note over G,C: Connection fails or client times out
    G--xC: Response does not reach client
    Note over C: Unsure whether order was created
~~~

A request can end in several ways:

| Scenario | What Did the Server Do? | What Does the Client Observe? | What Can Be Concluded? |
|---|---|---|---|
| A. Never reached server | Never received request | Network error / timeout | Server operation did not run **only if there is firm proof the request never arrived** |
| B. In progress | May have written uncommitted state or called a dependency | Timeout | Unknown whether it will commit or roll back |
| C. Already committed | Order durably persisted | Timeout or connection reset | Business success may already have occurred |
| D. Responded, response lost | Some HTTP 2xx/4xx/5xx result existed, never received | Timeout | Unknown which status was returned or what final state holds |

At the client, scenarios B, C, and D are typically **indistinguishable from a timeout alone**. Even early connection errors do not always prove the server received nothing, because network layers and proxies may already have forwarded data.

### 2.2. Three Epistemic States That Matter

| Client State | Condition | Appropriate Action |
|---|---|---|
| **Confirmed success** | Received verifiable success result or looked up committed outcome | Display business state; do not create a new transaction |
| **Confirmed failure** | Reliable response indicating rejection with no side effects per contract | Fix errors or initiate a new operation when appropriate |
| **Unknown outcome** | Timeout, network reset, gateway timeout, crash, ambiguous response | Query operation/key; retry **same key** per contract; reconcile if needed |

In particular, **HTTP 500 does not always mean business logic rolled back** if the system triggered side effects before failing. For instance, if a payment gateway recorded a charge and the server failed while saving the receipt, a 500 response does not undo the partner's charge. You must analyze commit boundaries and sources of truth.

### 2.3. The Danger Windows

~~~text
T0  Client generates operation ID / idempotency key K
T1  Client sends POST K
T2  API receives and validates K
T3  API starts transaction or calls external system
T4  DB commits / partner processes
T5  API builds response
T6  Gateway sends response
T7  Client receives response

         [T1......................T7]
             timeouts can occur at many moments
                       ^--- T4: business work is already complete
                       ^------- T6: response may be lost
~~~

If the client only observes timeouts up to T7, it has no right to infer that T4 never happened. **A proper retry protocol must tolerate the "committed but ACK/HTTP response not received" window.**

## 3. Timeouts, HTTP Statuses, and Retries Are Distinct Concepts

### 3.1. Common Timeout Types

| Type | Example | Distinction Needed |
|---|---|---|
| **Connect timeout** | Failed to establish TCP/TLS within limit | Request may not have been sent, yet do not turn this into a rule to mint new keys when unsure |
| **Read/response timeout** | Request sent, waiting too long for response | Server outcome may already have committed |
| **Gateway timeout** | Gateway returns **504 Gateway Timeout** because upstream responded too slowly | Upstream may continue and commit |
| **Server request timeout** | Server returns **408 Request Timeout** meaning full request was not received in time | Not equivalent to 504 or transaction rollback |
| **Client disconnect** | Browser/app closes connection while request is running | Backend may continue executing, depending on framework/cancellation |
| **Dependency timeout** | Orders API calls payment provider and receives no response | Provider may have charged the customer |

Some proxies log **499** in access logs when a client closes the connection. **499 is not a standard HTTP status code** for public API contracts; it is an internal logging code used by certain systems.

### 3.2. Useful HTTP Codes in the Contract

| Verifiable Situation | Suggested Code | Meaning and Caveats |
|---|---|---|
| Order created synchronously | **201 Created** | May include `Location` pointing to the order resource |
| Operation accepted, final result not yet ready | **202 Accepted** | Requires tracking URI/status; does not claim completion |
| Reading an in-progress operation | **200 OK** with state PROCESSING | GET returns the current operation state |
| Retry same key, same payload after completion | Return stored result per contract, e.g., **201** | Execute no new side effects |
| Retry same key with different payload | **409 Conflict** per API policy | Same key must not be used for two different intents |
| Operation currently running with same key | **202**, or **409** with in-progress details per contract | Do not run side effects concurrently |
| Too many requests | **429 Too Many Requests** | `Retry-After` may indicate retry wait time |
| Temporarily unavailable | **503 Service Unavailable** | May include `Retry-After`; client must keep key if outcome is ambiguous |
| Gateway timed out waiting for upstream | **504 Gateway Timeout** | Must not be interpreted as server definitely not processing |
| Update precondition failed | **412 Precondition Failed** | Do not blindly retry to bypass concurrency control |

**No single HTTP status code means "the server might have committed, I don't know".** A client hitting a network timeout may receive no status code at all. APIs must rely on **idempotency contracts, operation statuses, and reconciliation** to resolve that uncertainty.

### 3.3. A Warning About "Retry on 5xx"

Never adopt a rule like "whenever 5xx occurs, send a fresh POST":

- 5xx indicates the server or intermediary hit a problem, **not that side effects didn't happen**.
- 504 usually reflects a gateway wait limit, not an upstream rollback.
- 503 may carry `Retry-After`, yet resending a POST still requires deduplication.
- If a request was accepted and is still running, relentless retries add load and worsen outages.

A retry policy must evaluate **method, business idempotency, remaining time, error class, idempotency key, and outcome-lookup mechanisms**.

## 4. HTTP Idempotency Differs from Idempotency-Key Mechanisms

### 4.1. HTTP Method Semantics

| Method | Idempotent in HTTP? | Timeout Considerations |
|---|---|---|
| **GET** | Yes | Re-reading must not bypass permission checks; data may change between GETs |
| **HEAD** | Yes | Same as GET without requiring a response body |
| **PUT** | Yes | Repeating a valid same PUT converges on the same resource state; responses/logs/auxiliary counters may still vary |
| **DELETE** | Yes | Retrying DELETE may yield 204 first, 404 next per contract; deletion effect is not duplicated |
| **POST** | Not by default | Creating orders, charging payments, issuing commands need dedicated retry protection |
| **PATCH** | Not by default | Increment-style PATCH duplicates effects on retry; specific PATCH operations can be designed idempotently |

**Idempotent does not mean every request returns the same status/body**, nor that the request is guaranteed to run only once. It means multiple identical requests have the same intended effect on server state as a single request under the method's semantics.

Example:

~~~http
PUT /api/users/u-42/preferences HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
~~~

Resending the same representation typically still sets theme to dark. However:

~~~http
PATCH /api/counters/42 HTTP/1.1
Content-Type: application/json

{"incrementBy":1}
~~~

can increment the value again if resent. Side-effecting POST/PATCH APIs need idempotency keys or suitable concurrency controls.

### 4.2. Idempotency-Key Is an Application Contract

Many APIs use the **Idempotency-Key** header:

~~~http
Idempotency-Key: order-attempt-7f2d
~~~

This header is not an "automatic" guarantee provided by HTTP servers or proxies: the application must **define scope, validate, and durably persist it**. Although the header name appears in real-world APIs and IETF standardization efforts, clients must never assume an arbitrary REST API supports it unless documented in OpenAPI/contracts.

A proper mechanism must answer:

1. Which **business intent** does one key represent?
2. Within what **tenant/user, route/operation, and environment scope** is the key valid?
3. What happens if the same key arrives with a **different payload**?
4. If two requests with the same key arrive **concurrently**, which one executes?
5. **How long** are keys and outcomes retained, and do they survive restarts/failovers?
6. If the server finishes processing but loses the response, what does the client get back?
7. When calling external providers or emitting events, how are duplicate side effects prevented?

### 4.3. Retry Using the Same Key—Never Mint a New Key

For the same order-creation intent:

~~~text
Attempt 1: POST /orders, key=K, payload=P -> timeout
Attempt 2: POST /orders, key=K, payload=P -> result of the same operation
~~~

Do not do:

~~~text
Attempt 1: POST /orders, key=K1, payload=P -> timeout
Attempt 2: POST /orders, key=K2, payload=P -> may create a second order
~~~

The client must generate the key **before sending the first request** and keep it alongside the payload/operation across retries, even if the app reconnects. If the user intentionally creates **a genuinely new order**, use a new key to distinguish the new intent.

## 5. Designing the Idempotency-Key Contract

### 5.1. Key Scope Must Be Explicit

A key like `order-attempt-7f2d` should not be matched **system-wide** without context. For instance, the OmniOrder contract defines:

~~~text
Idempotency identity =
  authenticated tenant
  + operation type (POST /api/orders)
  + client-generated Idempotency-Key
~~~

Within this scope, the key represents **one intent to create one order**, regardless of whether the request hits replica A or replica B. Two different tenants can coincidentally use the same key without mixing results. If authorization changes, the server must **verify current permissions before replaying a response**, rather than treating the key as proof of order ownership.

Practical recommendations:

- Use high-entropy, hard-to-guess keys such as UUID v4 or cryptographically secure random strings.
- Generate the key on the client before the first send and persist it with pending state.
- Never reuse a key for a new intent, even when the payload looks identical.
- Enforce maximum length/format constraints to prevent memory and log abuse.
- Never embed tokens, card numbers, personal information, or business payloads inside the key.
- Never put raw keys into high-cardinality metric labels or public URLs.

### 5.2. Request Fingerprint: Same Key Must Mean Same Intent

If a client accidentally sends:

~~~text
POST /orders, key=K, items=[BOOK x1]
POST /orders, key=K, items=[BOOK x3]
~~~

then the second request **is not an equivalent retry**. The server should reject it with a status like **409 Conflict** and a machine-readable error code, instead of returning the old order or creating a new one.

A database table can store a **request fingerprint**:

~~~text
fingerprint = digest(
    method
    + normalized operation identity
    + canonical request payload / relevant headers
)
~~~

Canonicalization depends on the contract:

- If the same key requires **identical JSON bytes**, hash the size-bounded raw body; two JSON payloads differing only in whitespace will produce different fingerprints.
- If the contract requires the same **data meaning**, canonicalize JSON per published rules: key order, default values, number representation, Unicode, null vs. missing, and list order if significant.
- For APIs with schema versions or command-affecting headers, include those factors in the operation identity/fingerprint.
- A plain hash does not replace authorization and does not prove resource ownership. For sensitive payloads with low entropy, consider server-side HMAC to prevent leaking info from stored digests.

**Never naively hash and assume "definitely the same operation".** Differences between `1` and `1.0`, missing fields vs. `null`, array order, or currency formatting can matter. The contract must define exactly what counts as the same request.

### 5.3. How Long Are Results Retained?

A key cannot be kept forever in every system. The API must publish:

| Rule | Illustrative Example |
|---|---|
| Scope | Per tenant and operation `POST /api/orders` |
| Outcome retention duration | 24 hours from completion (**illustrative assumption only**) |
| Same key + same fingerprint within retention | Do not re-execute; return stored result or status of the same operation |
| Same key + different fingerprint | `409 Conflict` |
| Expired key | Contract must clarify: may be treated as a new intent, or require prior lookup/reconciliation |
| Request in progress | `202` with status URI or temporary conflict response per policy |
| Security | Key is not a credential; results still require authentication/authorization |

**TTL is not a lifetime guarantee window.** If a client stays offline longer than the idempotency record retention period, retrying with the same key may create a new business operation once the server forgets the key. For payments, transfers, reservations, or operations where duplicates are unacceptable, add a **business unique identifier**, durable ledger, operation lookup, or reconciliation against the source of truth. Never rely solely on a 24-hour TTL to promise never charging twice.

### 5.4. Rules for Returning Results

A synchronous API may commit to **replaying the original outcome** when retrying with the same key/payload after order creation succeeds:

~~~http
HTTP/1.1 201 Created
Location: /api/orders/ord-741
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-741","status":"PENDING_PAYMENT"}
~~~

When the client resends the same key, **no second order is created**; the service loads the stored outcome and returns the promised response, such as 201 with Location `ord-741`.

This **is not mandated by HTTP**; it is a contract choice. Another API might return 200 on replay or direct the client to an operation status resource. Document it in OpenAPI and test every client. If storing a response snapshot, the status inside the replayed body reflects the **snapshot at initial completion**, not necessarily the order's current state. When current state is needed, the client should GET the resource at `Location`.

### 5.5. Which Responses Should Be Stored?

Do not store every status indiscriminately:

- **Pre-execution validation errors** like 400/422: may reject without "consuming" the key, if the contract explicitly defines this.
- **Success after commit:** durably store the outcome alongside the business side effect.
- **Conclusive business rejections:** may store a terminal result if tied to the same intent and consistent replay is desired.
- **System/transient errors:** do not persist a "FINAL" 500 if underlying side effects may have completed. Mark/reconcile state before deciding to re-execute.

A specific commercial provider might choose to "cache the first outcome even if 500", yet that should not become a blanket rule for every REST API. This module's policy prioritizes **verified outcomes**, routing unknown results into lookup/recovery states.

## 6. Processing States: Absent, Running, Completed, and Needs Reconciliation

A system can store operation records with a state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED: Valid key received
    ACCEPTED --> PROCESSING: Execution started
    PROCESSING --> SUCCEEDED: Verified outcome committed
    PROCESSING --> FAILED_FINAL: Conclusive business rejection
    PROCESSING --> RECONCILE: Dependency timeout / crash with suspected side effect
    RECONCILE --> SUCCEEDED: Reconciliation proves completion
    RECONCILE --> FAILED_FINAL: Reconciliation proves non-execution / final failure
    RECONCILE --> PROCESSING: Safe basis to resume same operation
    ACCEPTED --> FAILED_FINAL: Rejected before execution per contract
~~~

These states are an **application model**, not HTTP status codes. An HTTP request may time out while the operation stays `PROCESSING`; conversely, the operation may be `SUCCEEDED` even though the response was lost.

| State | What Is Known? | Behavior on Retry with Same Key |
|---|---|---|
| **No record** | Key unseen in current store | Can start command, considering TTL and business uniqueness |
| **ACCEPTED** | System accepted the intent | Do not create a duplicate; return status/operation ID |
| **PROCESSING** | A worker/instance is executing | Do not run parallel side effects; return status, bounded wait, or retry later |
| **SUCCEEDED** | Outcome verified | Replay outcome or return link to created resource |
| **FAILED_FINAL** | Operation ended in deterministic rejection | Replay failure per contract; do not silently re-run |
| **RECONCILE** | External side effect may have occurred, outcome unknown | Query source of truth; do not charge/recreate blindly |

### 6.1. Do Not Confuse "PROCESSING" with "Hung"

A `PROCESSING` record could mean:

- A legitimate request currently running on an instance.
- A worker restarted after starting.
- A lease expired while an external provider is still processing.
- The local transaction committed, yet updating the operation status failed.

Never apply a naive rule like "after 30 seconds let a new request run again" without **leases, fencing tokens, owners, or checking status at the source of truth**. The old worker might still be running and trigger side effects after the new worker takes over.

### 6.2. Terminal States and the Source of Truth

For a single-DB order, the **orders row and idempotency outcome** can commit in one transaction. For a payment provider, the source of truth for a charge is the provider's ledger; your local operation record reflects only what your system observed. Moving from `RECONCILE` to `SUCCEEDED` may require querying the provider by **merchant reference / provider idempotency key** and reconciling amount, currency, customer, and status.

## 7. Concurrent Arrival of Two Requests: Atomicity Is Required

Suppose two requests with key K arrive at two replicas:

~~~mermaid
sequenceDiagram
    participant C1 as Client retry A
    participant A as API replica A
    participant DB as Durable store
    participant B as API replica B
    participant C2 as Client retry B
    C1->>A: POST K, payload P
    C2->>B: POST K, payload P
    A->>DB: Atomic claim scoped key K
    B->>DB: Atomic claim scoped key K
    DB-->>A: Claim succeeded
    DB-->>B: Existing owner / wait for outcome
    A->>DB: Execute and commit result
    DB-->>A: Outcome ord-741
    B->>DB: Read outcome for K
    DB-->>B: Outcome ord-741
    A-->>C1: 201 ord-741
    B-->>C2: Same outcome / status
~~~

**Unsafe:**

~~~text
if (!repository.existsByKey(key)) {
    createOrder();
    repository.saveKey(key);
}
~~~

Both instances may observe "key does not exist" and both create an order. This is a **check-then-act race**. An in-JVM local cache or `synchronized` block on one replica does not solve this across multiple instances, restarts, or failovers.

### 7.1. Mechanisms for Atomic Claims

- **Unique constraint** on `(tenant_id, operation_type, idempotency_key)` in a durable database.
- Transactions and row-level locking or database-native `INSERT ... ON CONFLICT`.
- Conditional writes / compare-and-swap on a store with appropriate consistency and durability guarantees.
- A durable queue with consumer ownership and business uniqueness, when the flow is modeled as an async job.

The core requirement is not a specific database vendor, but an **atomic check/claim operation effective across all replicas**, paired with reliable outcome persistence.

### 7.2. Sample Idempotency Table

In PostgreSQL, an illustrative schema:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id          text NOT NULL,
    operation_type     text NOT NULL,
    idempotency_key    text NOT NULL,
    request_hash       text NOT NULL,
    state              text NOT NULL,
    http_status        integer,
    resource_id        text,
    response_body      jsonb,
    created_at         timestamptz NOT NULL DEFAULT now(),
    completed_at       timestamptz,
    expires_at         timestamptz,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key),
    CHECK (state IN (
        'PROCESSING', 'SUCCEEDED', 'FAILED_FINAL', 'RECONCILE'))
);
~~~

Consider security and retention for `response_body`; never store tokens, passwords, or sensitive payment data solely for replay. When bodies contain PII, store **resource IDs and safe response metadata**, reconstruct a contract-compliant representation after permission checks, or encrypt outcome data per policy.

When saving the final outcome, **never allow changing the key or `request_hash`**. If a key is reused with a different payload, return an error rather than "resetting the record" to make it valid.

### 7.3. Transaction Boundaries Determine Correctness

When creating an order **using a single relational DB**, you can do:

~~~text
BEGIN TRANSACTION
  1. Atomic claim (tenant, operation, key) with UNIQUE constraint
  2. If key already exists: verify fingerprint and read outcome
  3. If key is new:
       INSERT order
       INSERT event into outbox (if needed)
       UPDATE idempotency_record to SUCCEEDED,
              store orderId + response status/body
COMMIT
Return HTTP 201 (response may be lost)
~~~

If the transaction rolls back, **neither the order nor a success outcome exists**. If the commit succeeds yet the response is lost, retrying with the same key reads the saved outcome. This closes the dangerous crash window between "order saved" and "idempotency result not yet saved".

Conversely, a design like:

~~~text
INSERT order; COMMIT
INSERT idempotency_record; COMMIT
~~~

leaves a crash window in between: the order exists without the key recorded; retries may create duplicates. Merely "checking the key before running" cannot fix this.

### 7.4. DB Transactions Do Not Span Payment Gateways

A database transaction **does not automatically roll back** a charge at a payment provider. Calling the provider inside the transaction means the provider can complete while the DB rolls back; DB locks are also held during network waits. Calling the provider after commit without a durable intent/outbox risks crashing and losing the next step.

Therefore, external side effects require **dedicated workflows and reconciliation**, analyzed next. Never apply the phrase "exactly once" to an entire distributed system without explicitly defining scope and failure assumptions.

## 8. Timeout Calling a Payment Gateway: Handling Unknown Outcomes Across Systems

### 8.1. Scenario Where a Charge May Already Have Occurred

The system sends:

~~~http
POST /provider/charges HTTP/1.1
Host: payment-provider.example.test
Authorization: Bearer <provider-test-token>
Idempotency-Key: merchant-charge-ord-741
Content-Type: application/json

{"merchantReference":"ord-741","amount":350000,"currency":"VND"}
~~~

The provider may have created the charge while the HTTP response timed out on the way back:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders API
    participant D as DB + Outbox
    participant W as Payment Worker
    participant P as Payment Provider
    C->>O: POST /orders (key K)
    O->>D: Commit order + payment intent + outbox
    O-->>C: 202 + operation ID
    W->>D: Pick up durable payment intent
    W->>P: POST /charges with fixed provider key
    P->>P: Charge created successfully
    P--xW: Response timed out
    W->>D: Mark RECONCILE / keep provider reference
    W->>P: Query status by merchant reference
    P-->>W: Charge succeeded
    W->>D: Record outcome with state checks
    C->>O: GET /operations/op-741
    O-->>C: 200 SUCCEEDED + resourceRef
~~~

**Essential point:** Client retries and worker retries are two separate layers. Your API's idempotency key **does not automatically protect the payment gateway**. You need the provider's own mechanism or a reconcilable business transaction identifier.

### 8.2. Designing Payment Intents and Provider References

A durable payment intent may include:

| Field | Purpose |
|---|---|
| `payment_intent_id` | Internal ID of the payment intent, generated once |
| `order_id` | Associated order, used for invariant checks |
| `merchant_reference` | Business identifier sent to the provider |
| `provider_idempotency_key` | Stable key for the **same charge command** at the provider |
| `amount`, `currency` | Values that must stay immutable within the same command |
| `state` | `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED_FINAL`, `RECONCILE` |
| `provider_charge_id` | Charge ID once confirmed |
| `last_checked_at` / `attempts` | Operational and reconciliation metadata |

Apply appropriate unique constraints—for example, **one active primary charge intent per order and explicitly identified payment attempt**, depending on retry/payment-method-switch rules. Avoid a rigid "at most one payment attempt in history per order" constraint if the business allows failing and retrying with a **new controlled intent**.

### 8.3. When the Provider Supports Idempotency

1. Generate the provider idempotency key **once** for the intent and persist it durably.
2. On every worker attempt, resend the **exact same command, same key, same amount/currency/merchant reference**.
3. Before retrying, check provider documentation for key retention, in-flight behavior, retryable errors, and reconciliation APIs.
4. If the provider returns an existing charge, update local state from the **verified outcome** without creating a new charge.
5. If the provider response times out and cannot yet be queried, leave the operation in **RECONCILE** and run bounded verification; do not immediately treat it as failed.

**Never assume** all providers share identical policies regarding key expiration, replay status, or idempotency after 500s. The provider's integration contract is the authority.

### 8.4. When the Provider Does Not Support Idempotency

You cannot build an "exactly-once HTTP call" over an unreliable link using retries alone. Practical options:

- Use a **unique merchant reference** if the provider supports lookup and deduplication by reference.
- Query transactions at the provider by time window, amount, currency, reference, and account before resending.
- Accept a **manual verification required** state for high-value transactions or providers lacking reliable lookup APIs.
- Negotiate contract/integration upgrades so the provider supports idempotency or inquiry.
- Restrict automatic retries when outcomes are unknown; avoid creating a second charge simply because the first API call timed out.

**Without a reliable reconciliation protocol, you cannot guarantee zero double-charges across all crash/network-partition cases.** Document the risk, escalation owner, and user experience for pending states.

### 8.5. Webhooks/Callbacks Can Also Arrive Repeatedly

Providers may send callbacks multiple times or out of order. Callback endpoints must:

- Verify signatures/authentication published by the provider and enforce replay protection.
- Deduplicate by event ID or charge ID.
- Enforce a state machine: permit only valid transitions; never downgrade `SUCCEEDED` back to `PROCESSING` on a stale callback.
- Persist events/ledger entries alongside state transitions in one transaction whenever possible.
- Run periodic reconciliation in case callbacks are dropped.
- Never treat unverified caller-supplied callback payloads as proof of payment.

Good practice is **at-least-once delivery + idempotent consumer + durable ledger**, rather than assuming callbacks arrive exactly once.

## 9. Transactional Outbox and Post-Commit Messaging

In an order workflow, creating an order must also send emails, update inventory, and publish events to operational systems. If code does:

~~~text
COMMIT order to DB
PUBLISH OrderCreated to broker
~~~

the server can crash **between the two steps**, losing the event. Reversing the order:

~~~text
PUBLISH OrderCreated to broker
COMMIT order to DB
~~~

lets consumers receive events for an uncommitted order or one whose DB transaction rolls back.

### 9.1. Saving Events in the Same Business Transaction

With a **transactional outbox**:

~~~text
BEGIN DB TRANSACTION
  INSERT orders(...)
  INSERT idempotency_records(...) or UPDATE outcome(...)
  INSERT outbox_events(event_id, aggregate_id, payload, state='NEW')
COMMIT

Outbox relay (asynchronous):
  Read unpublished events
  Publish to broker
  Mark delivered / retry safely
~~~

The order, deduplication record, and event intent are persisted atomically together. Yet a window still exists:

~~~text
Broker received the event
Relay crashes before marking delivered
Relay restarts and republishes the same event
~~~

Thus an outbox normally guarantees **not losing committed intents** and enables **at-least-once delivery**, rather than **guaranteeing consumers see each event only once**. Consumers must deduplicate by `eventId` and enforce business invariants within their own transactions.

### 9.2. Do Not Conflate Three Distinct Keys

| Identifier | Scope | Problem Solved |
|---|---|---|
| **Client Idempotency-Key** | HTTP command from client to Orders API | Client retries without recreating commands |
| **Outbox eventId** | Committed event sent through broker | Consumer receives duplicate event |
| **Provider idempotency key / merchant reference** | Payment command at provider | Avoid recharging the same payment intent |

These identifiers may relate to each other, yet they are **not always the same string and cannot be substituted arbitrarily**. For instance, one order may have multiple shipments and multiple `OrderUpdated` events, yet only one initial order-creation idempotency key.

## 10. An Operation Lookup Endpoint to Resolve Timeouts

When a command can take seconds or minutes or depends on external partners, **202 Accepted + an operation resource** is usually clearer than forcing clients to hold a long POST open.

### 10.1. Acceptance Response

~~~http
POST /api/payments HTTP/1.1
Authorization: Bearer <test-token>
Content-Type: application/json
Idempotency-Key: pay-order-741-attempt-1

{"orderId":"ord-741","amount":350000,"currency":"VND"}

HTTP/1.1 202 Accepted
Location: /api/operations/op-741
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{
  "operationId": "op-741",
  "state": "PROCESSING",
  "statusUrl": "/api/operations/op-741"
}
~~~

**202 means the request has been accepted for processing**, not that the payment has completed. `Retry-After` here is an **application-contract** polling interval hint; clients must not assume every HTTP library automatically treats it as a guarantee of completion in 3 seconds.

If the 202 POST response is lost and the client retries with the **same key/payload**, the server should return the **same operation ID** (or the verified final outcome), never creating a second payment intent.

### 10.2. Polling Status with GET

~~~http
GET /api/operations/op-741 HTTP/1.1
Authorization: Bearer <test-token>

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "op-741",
  "state": "RECONCILING",
  "message": "Verifying outcome with payment partner",
  "result": null
}
~~~

After reconciliation:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "op-741",
  "state": "SUCCEEDED",
  "result": {
    "paymentId": "pay-512",
    "orderId": "ord-741"
  }
}
~~~

An API may alternatively return **303 See Other** on the operation endpoint once complete so the client GETs the resulting resource; that is a separate choice to document. Here, GET returns 200 with state in the body and links/IDs for accessing the final resource.

### 10.3. Security Rules for Operation Resources

An operation ID **is not proof of access rights**. `GET /operations/{id}` must authenticate and verify tenant/owner/scope so clients cannot guess IDs to inspect others' payment states. Never put tokens or sensitive info in `Location`.

When a key exceeds its TTL while the operation still needs reconciliation, the operation ID or business reference must be retained under a **separate lifecycle policy**. Never purge audit/ledger records simply because the HTTP idempotency cache expired.

### 10.4. Polling Limits and Prolonged Unknown Outcomes

Clients should:

- Respect `Retry-After` or the API's recommended polling cadence.
- Enforce deadlines and retry budgets; after expiration, show "verifying" rather than "payment definitely failed".
- Allow users to return later and check status via GET.
- Support authenticated notification/callback channels when appropriate.
- Prevent repeated user button clicks from creating **a new payment intent** while the previous intent is `RECONCILING`.

An operation can stay undetermined longer than desired SLAs during a provider outage. Systems need **runbooks, alerts, review queues, and support workflows**—never leave records in `PROCESSING` forever with no owner.

## 11. Client-Side Retry Policy: Same Key, Bounded, and Lookup-Backed

### 11.1. Retry Only on a Safe Basis

Clients should classify outcomes before deciding:

| Client Observation | Handling |
|---|---|
| 201/200 confirming final outcome of same operation | Stop retrying; record resource ID |
| 202 with operation ID | Poll status per contract cadence; do not mint a new intent |
| 400/422 due to invalid unexecuted request | User fixes data; if intent changes, use a new key after confirming |
| 401/403 | Handle authentication/authorization; do not flood retries |
| 409 due to same key with different fingerprint | Stop; investigate client bug or key collision; never mint a key to bypass |
| 409 because operation is currently processing (if API uses this convention) | Keep key; query status or wait per contract |
| 429/503 | Honor `Retry-After` if present; bound attempts and deadlines |
| 500/502/504 or network timeout | Outcome may be unknown; look up first, then retry same key if contract protects it |
| Connection reset after sending body | Unknown whether server received/committed; keep key and enter unknown branch |

A 400/422 can be assumed "unexecuted" **only when the API commits to validating before producing side effects**. 4xx errors returned from a partner or proxy do not automatically carry that guarantee.

### 11.2. Exponential Backoff with Jitter

When the API permits retries, use **bounded exponential backoff** rather than an immediate tight loop:

\[
d_n = \min(d_{\max},\, d_{\text{base}}\cdot 2^n)
\]

Then pick a randomized delay within an appropriate bound (**jitter**) so many clients do not retry in lockstep. Base/max values and attempt counts must fit SLOs, load, operation type, `Retry-After`, and key retention.

Illustrative example (not a universal configuration):

~~~text
attempt 1: POST K -> timeout
wait: 200-400 ms jitter
attempt 2: POST K -> 202, operation op-741
GET op-741 -> PROCESSING
wait: per API retry advice
GET op-741 -> SUCCEEDED, order ord-741
STOP: do not send a 3rd POST with a new key
~~~

### 11.3. Separating Per-Attempt Timeouts from Business Deadlines

- **Connection timeout:** time limit to establish connection.
- **Per-request response timeout:** time limit waiting for one HTTP response.
- **Overall deadline/retry budget:** total duration the client is willing to automatically retry/poll before handing back to the UI or background processing.
- **Business deadline:** point by which ordering, reservation, or payment must complete per business rules.

Never configure an HTTP timeout shorter than expected processing time and then retry hundreds of times. For long operations, use the 202/operation resource pattern or valid callbacks/push. **Client deadline expiration does not mean the server must or did cancel the work.**

### 11.4. Retry Decision Pseudocode

~~~text
onUserConfirm(command):
    operationKey = generateSecureRandomKey()
    persistPendingIntent(operationKey, command)
    submitSameIntent(operationKey, command)

submitSameIntent(key, originalCommand):
    while withinRetryBudget:
        try:
            response = POST /api/orders
                       with Idempotency-Key = key
                       and EXACT SAME logical command
        catch timeout_or_connection_reset:
            outcome = queryOperationIfKnown(key)
            if outcome is terminal:
                finishWith(outcome)
                return
            backoffWithJitter()
            continue

        if response is definitive success:
            finishWith(response)
            return
        if response provides operation status URL:
            pollWithBoundedBudget(status URL)
            return
        if response is key-payload conflict:
            stopAndReportClientBug()
            return
        if response is retryable under contract:
            backoffWithJitter()
            continue
        stopOrAskUserToCorrect()
        return

    showPendingVerification()
    retainKeyAndCommandForLaterReconciliation()
~~~

**Emphasis:** when the retry budget is exhausted, the client does not display "order placement definitely failed" if the outcome remains unknown, nor does it silently generate a new key. A message like "Request submitted, checking status" reflects the true state more accurately.

### 11.5. Client Restarts or Multiple Tabs

Keys stored only in RAM vanish on app crashes. For high-value flows, clients can persist pending intents in secure local storage and synchronize state across tabs/devices. Never persist access tokens or sensitive payment credentials in local storage solely to support retries.

When the app restarts:

1. Load pending intents belonging to the current user.
2. Re-authenticate if necessary.
3. Look up operations/resources using stored identifiers.
4. Retry with the same key only if still within the contract window and no terminal outcome is found.
5. If the key expired and the outcome cannot be verified, escalate to support/reconciliation before allowing any action that might duplicate.

## 12. Java/Spring Example: Creating an Order and Saving the Outcome in One Transaction

This section illustrates the **simple single-relational-database case**. The goal is preventing duplicate orders when a client retries POST due to a lost response. It **does not by itself solve external payment gateways**; that case uses the workflows in sections 8–10.

### 12.1. Flow to Guarantee

~~~text
POST same tenant + same operation + key K
       |
       v
Authentication / authorization / validation
       |
       v
DB Transaction:
    atomic insert idempotency record with unique key
       |
       +-- new key --> insert order, outbox, save 201 outcome --> COMMIT
       |
       +-- existing key --> compare fingerprint
                             |
                             +-- different --> 409
                             +-- same --> read saved outcome, no order INSERT
       |
       v
Return response (may be lost)
~~~

Critical condition: **the order row, outbox intent, and idempotency outcome must live in the same DB transaction**. Using `@Transactional` does not achieve atomicity if repositories write to separate independent datasources/transaction managers.

### 12.2. Minimal Schema for Orders

In addition to `idempotency_records` from section 7, an illustrative example:

~~~sql
CREATE TABLE orders (
    id              uuid PRIMARY KEY,
    tenant_id       text NOT NULL,
    customer_id     text NOT NULL,
    status          text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX orders_by_tenant
    ON orders (tenant_id, created_at DESC);
~~~

This is not a full ordering schema: production needs `order_items`, price snapshots, transactions, business constraints, and an outbox. For sensitive workflows, add a **unique business request ID** on `orders` to protect even after idempotency records are purged by TTL.

### 12.3. DTOs and Result Types

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.util.List;
import java.util.UUID;

record OrderItemInput(
        @NotBlank String sku,
        @Min(1) int quantity) {}

record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid OrderItemInput> items) {}

record StoredOrderResult(
        int httpStatus,
        String orderId,
        String responseJson) {}

interface OrderWriter {
    // Same DB and transaction as the idempotency ledger.
    UUID insertOrderAndOutbox(
            String authorizedTenantId,
            CreateOrderRequest command);
}

interface RequestFingerprinter {
    // Implement stable canonicalization per contract; do not use raw toString().
    String fingerprint(CreateOrderRequest command);
}
~~~

`OrderWriter` and `RequestFingerprinter` are application integration points; implement and test them thoroughly. Fingerprints must not depend on `HashMap` iteration order, JSON whitespace, or transport fields lacking operational meaning.

### 12.4. Idempotency Service Using JDBC and @Transactional

~~~java
import java.util.Objects;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class IdempotentOrderService {
    private static final String OP = "POST /api/orders";

    private final JdbcTemplate jdbc;
    private final OrderWriter writer;
    private final RequestFingerprinter fingerprinter;

    IdempotentOrderService(
            JdbcTemplate jdbc,
            OrderWriter writer,
            RequestFingerprinter fingerprinter) {
        this.jdbc = jdbc;
        this.writer = writer;
        this.fingerprinter = fingerprinter;
    }

    @Transactional
    public StoredOrderResult create(
            String tenantId,
            String idempotencyKey,
            CreateOrderRequest command) {

        String hash = fingerprinter.fingerprint(command);

        // PostgreSQL: UNIQUE/PK decides who claims the key.
        // Conflicting INSERT waits for the competing transaction to finish
        // per database locking semantics.
        int inserted = jdbc.update("""
            INSERT INTO idempotency_records
                (tenant_id, operation_type, idempotency_key,
                 request_hash, state)
            VALUES (?, ?, ?, ?, 'PROCESSING')
            ON CONFLICT (tenant_id, operation_type, idempotency_key)
            DO NOTHING
            """, tenantId, OP, idempotencyKey, hash);

        if (inserted == 0) {
            var saved = jdbc.queryForObject("""
                SELECT request_hash, state, http_status,
                       resource_id, response_body::text AS body
                FROM idempotency_records
                WHERE tenant_id = ?
                  AND operation_type = ?
                  AND idempotency_key = ?
                """,
                (rs, rowNum) -> new SavedRow(
                        rs.getString("request_hash"),
                        rs.getString("state"),
                        rs.getObject("http_status", Integer.class),
                        rs.getString("resource_id"),
                        rs.getString("body")),
                tenantId, OP, idempotencyKey);

            if (!Objects.equals(hash, saved.requestHash())) {
                throw new IdempotencyConflictException();
            }
            if (!"SUCCEEDED".equals(saved.state())) {
                // In this single-transaction flow, PROCESSING
                // is never committed separately. If another state appears
                // due to migration/workflow, do not blindly re-execute.
                throw new OperationNeedsReviewException();
            }
            return new StoredOrderResult(
                    saved.httpStatus(),
                    saved.resourceId(),
                    saved.responseBody());
        }

        // Same DB transaction as claim insert and outcome update.
        UUID orderId = writer.insertOrderAndOutbox(tenantId, command);

        // Illustrative only: server-generated UUID and fixed status,
        // so JSON is built from known-safe characters.
        String body = "{\"id\":\"" + orderId
                + "\",\"status\":\"PENDING_PAYMENT\"}";

        jdbc.update("""
            UPDATE idempotency_records
            SET state = 'SUCCEEDED',
                http_status = 201,
                resource_id = ?,
                response_body = CAST(? AS jsonb),
                completed_at = now()
            WHERE tenant_id = ?
              AND operation_type = ?
              AND idempotency_key = ?
            """, orderId.toString(), body,
                tenantId, OP, idempotencyKey);

        return new StoredOrderResult(
                201, orderId.toString(), body);
    }

    private record SavedRow(
            String requestHash,
            String state,
            Integer httpStatus,
            String resourceId,
            String responseBody) {}
}

class IdempotencyConflictException extends RuntimeException {}
class OperationNeedsReviewException extends RuntimeException {}
~~~

**Limitations and assumptions of this example:**

- This is **architectural illustration code**, omitting full SQL error handling, key abuse protection, authorization, canonicalization, cleanup, and monitoring.
- Both `JdbcTemplate` and `OrderWriter` must share the **same database and transaction manager**. The `@Transactional` method must be invoked via a Spring proxy, not via self-invocation bypassing AOP.
- The example expects **READ COMMITTED** isolation on PostgreSQL. When a duplicate request hits the unique constraint while the first transaction is open, the INSERT waits for commit/rollback. Once the first transaction commits, the subsequent SELECT reads the committed outcome. Under other isolation levels, serialization failures, lock timeouts, or DB failovers, transaction retries **using the same key** must be designed.
- The `PROCESSING` record is inserted inside the transaction without **being committed separately**, so another client cannot immediately observe an "in-flight" row. This suits short DB operations; long-running/external work should use durable operations/leases as in sections 6–10.
- If code crashes **before COMMIT**, order/outbox/outcome roll back together. If it crashes **after COMMIT but before the HTTP response**, subsequent requests read the 201 outcome.
- If a client resends the same key with a changed fingerprint, return 409. Never overwrite the fingerprint or outcome.
- For complex JSON responses, use a deterministically configured serializer and store a safe snapshot inside the transaction instead of concatenating arbitrary user input.
- If the business outcome is uncertain after a dependency failure, **never** persist a permanent HTTP 500 as the final outcome and skip reconciliation.

Additional note: `jsonb` may normalize key order and whitespace. If the contract requires **exact byte-for-byte replay** of the HTTP response, do not treat `response_body::text` from `jsonb` as a byte-identical copy; store a text/bytes snapshot or reconstruct responses using a published deterministic rule.

### 12.5. Controller Returning the Committed Outcome

~~~java
import java.net.URI;
import jakarta.validation.Valid;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class OrdersController {
    private final IdempotentOrderService service;

    OrdersController(IdempotentOrderService service) {
        this.service = service;
    }

    @PostMapping("/api/orders")
    ResponseEntity<String> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) {

        // Obtain tenant only from a verified and authorized JWT.
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        if (key.isBlank() || key.length() > 128) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid Idempotency-Key");
        }

        StoredOrderResult result = service.create(
                tenantId, key, request);

        return ResponseEntity.status(result.httpStatus())
                .location(URI.create("/api/orders/" + result.orderId()))
                .contentType(MediaType.APPLICATION_JSON)
                .cacheControl(CacheControl.noStore())
                .body(result.responseJson());
    }
}
~~~

Retries return **201 for the same `orderId`** without inserting a new order. The security layer must verify JWT signature, issuer, audience, and scope before reaching the controller. In production APIs, add checks confirming permission to create orders in that tenant, key character restrictions, and brute-force/DoS protection.

### 12.6. Returning an Error for Same Key with Different Payload

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class IdempotencyErrorAdvice {

    @ExceptionHandler(IdempotencyConflictException.class)
    ProblemDetail keyConflict() {
        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.CONFLICT);
        problem.setType(URI.create(
                "https://api.example.test/problems/idempotency-conflict"));
        problem.setTitle("Idempotency key conflict");
        problem.setDetail(
                "This key has already been used for a different request");
        problem.setProperty("code", "IDEMPOTENCY_KEY_REUSED");
        return problem;
    }
}
~~~

This handles **409 Conflict** per the sample contract. `OperationNeedsReviewException` needs its own handler returning a temporary status and appropriate lookup path or controlled guidance for support. **Never lump every `PROCESSING`/`RECONCILE` record into a "key used for different payload" error.**

## 13. Crash-Point Breakdown and Recovery Paths

A system should be evaluated by **where it can crash**, not only by its "happy path":

| Crash / Failure Point | Possible State | Safe Retry Capability |
|---|---|---|
| Before API receives request | No operation exists | Can resend with same key; no need to mint a new key |
| After validation, before DB transaction | No side effect if validation is read-only | Resend with same key |
| After atomic claim, before DB transaction commit | Claim uncommitted; rolls back if process dies | Retry same key can re-claim after rollback |
| After committing order + idempotency outcome, before response | Order exists and outcome is stored | Retry same key reads stored outcome; **does not create a new order** |
| 201 response reached gateway, dropped before client | Server committed; client unaware | Retry or GET status via key/operation ID |
| DB committed order, event unpublished | Outbox intent committed if properly designed | Relay publishes after restart; consumer handles duplicates |
| Broker received event, relay crashed before ACK | Event may be republished | Consumer deduplicates `eventId` |
| Provider charged, API timed out | Local state uncertain; provider holds charge | Query provider/reference; do not blindly issue a new charge |
| Provider callback succeeded, local DB write failed | Provider and local state diverged | Idempotent callback retry or reconciliation |
| Client offline past key TTL | Record may have been purged | Query business reference/ledger before allowing new operations |
| Two workers pick up one pending operation | Risk of both calling provider | Lease/fencing + provider idempotency + unique intent |

Crucially, **not every failure window is solved by retries**. Some require:

- Atomic transactions pairing business rows and outcomes.
- Durable outboxes + idempotent consumers.
- Provider idempotency or inquiry APIs.
- Fencing/leases, monotonic business states, and reconciliation.
- Clear client messaging when status is "not yet confirmed".

### 13.1. "Exactly Once" Requires Defining Scope

Many systems claim "exactly-once processing", yet we must always ask: **exactly once for what?**

- One order row created once via unique constraint and transaction?
- One HTTP request arriving at the server once? **Not guaranteed.**
- One message delivered once by the broker? May be redelivered depending on delivery model.
- One charge recorded exactly once by the provider? Depends on provider idempotency and ledger.
- One email sent exactly once to the user? Hard to guarantee absolutely after an email-provider timeout.

Architectures generally aim for **one verifiable business effect per intent**, even if requests, messages, or callbacks repeat. Explicitly document guarantee conditions, key retention, authoritative sources of truth, and residual risks.

## 14. OpenAPI Contract for Timeout-Prone Commands

A reliable API must document **Idempotency-Key**, success/in-progress responses, key conflicts, and operation polling.

~~~yaml
openapi: 3.1.0
info:
  title: OmniOrder API
  version: 1.0.0
paths:
  /api/orders:
    post:
      summary: Create one order idempotently
      description: >
        Retry the same logical command with the same Idempotency-Key.
        Keys are scoped by authenticated tenant and this operation.
        Duplicate keys with changed payload are rejected.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
          description: >
            Client-generated opaque key for a single creation intent.
            Retention window and replay behavior are documented by API policy.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: >
            Order created, or stored creation outcome replayed
            for the same key and logical payload.
          headers:
            Location:
              schema:
                type: string
                format: uri-reference
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderCreated'
        '400':
          description: Malformed Idempotency-Key or request
        '401':
          description: Missing or invalid authentication
        '403':
          description: Insufficient permission
        '409':
          description: Reuse of a key with a different payload
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '422':
          description: Validation failure before execution
        '503':
          description: Temporarily unavailable, outcome may require lookup
  /api/operations/{id}:
    get:
      summary: Check a long-running operation
      description: >
        Example alternative for asynchronous commands.
        The caller must own or be authorized for the operation.
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Operation status including terminal outcome if known
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OperationStatus'
        '401':
          description: Authentication required
        '403':
          description: Not authorized to view operation
        '404':
          description: Operation not found or deliberately hidden
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
    OrderCreated:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
    OperationStatus:
      type: object
      required: [id, state]
      properties:
        id:
          type: string
        state:
          type: string
          enum: [ACCEPTED, PROCESSING, RECONCILING,
                 SUCCEEDED, FAILED_FINAL]
        result:
          type: object
    ApiProblem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        code:
          type: string
~~~

**Scope note:** This example primarily depicts a **synchronous** order-creation POST with 201 replay. The **asynchronous** payment API in section 10 can use a separate OpenAPI operation returning 202 and a `Location` pointing to the status URL. Never advertise 202 on an endpoint unless it actually persists and exposes operation state.

OpenAPI does not enforce idempotency on its own. It merely expresses the contract; the application still needs unique constraints, transactions, a replay store, authorization, retry policies, and failover tests. Also explicitly define key retention, request canonicalization, in-flight same-key handling, and post-expiration lookup paths.

In these examples, **RECONCILE** is the internal state name for a record needing reconciliation, whereas **RECONCILING** is the client-facing label in the status API. A real contract should define one consistent mapping rather than letting clients depend on inconsistent spellings.

## 15. Deliberately Testing "Server Committed, Response Lost"

Testing the 201 Created happy path is insufficient to prove idempotency. **The single most critical case is when the operation committed successfully, yet the client never saw the response.** You must proactively simulate this condition rather than waiting for random glitches.

### 15.1. Scenario A — Lost Response After Commit

**Setup:** run the API with a test DB and a proxy capable of dropping the response after the backend commits. Use fake data; never call a live payment gateway.

1. Client creates key K and body P, sends `POST /api/orders`.
2. DB commits order `ord-741` and idempotency outcome 201.
3. Test proxy **drops the response on its way back to the client**.
4. Client experiences a network error or read timeout; outcome unknown.
5. Client resends the **same key K and same body P**.
6. Server returns 201 with **`ord-741`**, inserting no second order.
7. Verify the database contains exactly **one order**, one key record, and no duplicate outbox events.

This test is far more valuable than simulating a timeout before the request reaches the server. **If a test throws an exception before transaction commit**, it verifies rollback rather than exercising the "committed then lost response" window.

### 15.2. Scenario B — Two Concurrent Retries

**Setup:** two HTTP clients/threads sharing tenant, operation, K, and P call the endpoint simultaneously.

Expectations:

- Unique constraint guarantees only one request successfully claims the key.
- Neither two orders nor two durable outbox intents exist for the same intent.
- The other request receives the outcome for the same order or an "in progress" response per contract.
- If a database lock timeout occurs while waiting on the first transaction, the client receives a transient error and can retry with **the same K** after backoff.

Do not rely solely on single-threaded tests sending two sequential requests; races typically surface only under concurrent arrival across replicas.

### 15.3. Scenario C — Same Key with Different Payload

~~~http
POST /api/orders
Idempotency-Key: K
Content-Type: application/json

{"items":[{"sku":"BOOK-01","quantity":1}]}
~~~

After the first request creates an order, send:

~~~http
POST /api/orders
Idempotency-Key: K
Content-Type: application/json

{"items":[{"sku":"BOOK-01","quantity":3}]}
~~~

Expect **409 Conflict** per contract, with no second order created and no modification to the prior order. Also test differences in JSON key order, whitespace, number formats, and default fields per your fingerprinting rules; if the API treats two bodies as semantically equivalent, the hash must reflect that.

### 15.4. Scenario D — Crash Before Commit

1. Have the first request claim the key inside the transaction.
2. Trigger a controlled failure **before COMMIT**, forcing rollback.
3. Retry with the same key.
4. Expect a valid execution to complete after rollback.
5. Assert no orphaned committed order or false `SUCCEEDED` outcome exists.

Keep this test distinct from Scenario A: **pre-commit** and **post-commit** have completely different implications.

### 15.5. Scenario E — Payment Provider Processed, Timed Out

Fake payment provider supports:

- Recording charges by fixed provider key.
- Timing out after storing the charge.
- Returning results when queried by merchant reference.
- Delivering duplicate success callbacks twice.

Expectations:

1. System records the intent as `RECONCILE` instead of issuing a new charge with a different key.
2. Worker queries the provider by reference.
3. Transitions the intent to `SUCCEEDED` once at the business level.
4. Duplicate callbacks neither increase the amount nor create a second payment record.
5. Status API and UI reflect reality, not reporting immediate failure on timeout.

### 15.6. Scenario F — Key Expiration

Suppose the contract retains idempotency records for 24 hours. After 25 hours, an offline client comes back online and resends the POST with the same key. Once the record is purged, the idempotency-layer unique key **no longer prevents order creation**.

Tests must verify one of the published fallback policies:

- A longer-lived unique **business request ID** exists so the server finds the existing order.
- The client must call a reconciliation API by operation ID/merchant reference before resending.
- The API rejects automatic retries of sensitive operations post-TTL and requires manual verification.

**Never claim "absolute duplicate prevention" simply because you tested retries within the first few seconds.**

### 15.7. Comprehensive Test Matrix

| # | Scenario | Key Verification |
|---:|---|---|
| 1 | Valid first POST | 201 + Location; one order committed |
| 2 | Retry same key + same fingerprint | Same order/outcome, no new insert |
| 3 | Retry same key + different fingerprint | 409, old outcome untouched |
| 4 | Two concurrent requests on two replicas | Unique claim; never creates two side effects |
| 5 | Crash before transaction commit | Full rollback, retry can execute |
| 6 | 201 response lost after commit | Retry still reads the stored outcome |
| 7 | DB lock timeout while key is claimed | No parallel side effects; client has a retry path |
| 8 | DB failover or replica lag | Does not replay stale data or create duplicates |
| 9 | Missing token | 401; does not leak records/keys |
| 10 | Token lacks permission | 403/404 per contract; cannot bypass via key |
| 11 | Same key in a different tenant | Never mixes outcomes across tenants |
| 12 | Provider timeout after charge | Reconcile; do not blindly recharge |
| 13 | Duplicate provider response / repeated callbacks | Single valid state transition; ledger not duplicated |
| 14 | Relay emits outbox event twice | Consumer processes idempotently |
| 15 | Retry-After / 429 / 503 | Client applies backoff, deadline, and keeps key |
| 16 | Key past TTL | Do not promise guarantees beyond retention; fallback workflow present |
| 17 | Client closes app after POST | Pending intent recovered/queried |
| 18 | Another user's operation ID | Denies access to status or data |
| 19 | 202 while awaiting provider | Never presented as already paid |
| 20 | Prolonged reconciliation failure | Alert, owner, runbook, and no infinite retries |

### 15.8. Integration Test Suggestion with Spring/JUnit

An integration test against a **real PostgreSQL instance in the test environment** can invoke `IdempotentOrderService` twice and verify a single order. JUnit pseudocode (fixtures/helpers are application components to implement):

~~~java
@Test
void retryAfterCommitReturnsSameOrder() {
    String key = "order-attempt-123";
    var request = validOrderRequest();

    StoredOrderResult first =
            service.create("tenant-a", key, request);
    StoredOrderResult retried =
            service.create("tenant-a", key, request);

    assertEquals(201, first.httpStatus());
    assertEquals(first.orderId(), retried.orderId());
    assertEquals(1, orderRepository.countByTenantAndIntent(
            "tenant-a", key));
}
~~~

This test illustrates intent; if the `orders` schema does not store the key, change the count query to check the idempotency ledger or business reference. It **does not replace lost-response-after-commit testing through an HTTP proxy**, because two sequential service calls involve no network failure.

To test concurrency, run two real connections/transactions with a synchronization barrier such as `CountDownLatch`, a cyclic barrier, or a test proxy. Never wrap the entire test in **one outer transaction spanning both requests**, as that masks real commit/locking behavior. Tests must inspect DB state and events, not just HTTP statuses.

## 16. Operational Observability and Reconciliation

### 16.1. Dashboards Must Distinguish Outcome Types

| Metric/Log | Purpose |
|---|---|
| `idempotency.new` / `replay` / `conflict` | Track new intents, valid retries, improper key reuse |
| `operation.PROCESSING` age | Detect slow or stuck operations |
| `operation.RECONCILE` count / oldest age | Reveal volume of undetermined outcomes |
| `db.unique_conflict` / `lock_wait` | Spot concurrent retries, contention, and bottlenecks |
| `payment.provider_timeout` and `inquiry_result` | Measure external integration reliability |
| `outbox.backlog` / `duplicate_event` | Monitor post-commit events and consumer deduplication |
| `duplicate_business_effect_count` | Critical safety metric; should trend toward 0 |
| `201` / `202` / `409` / `429` / `503` / `504` | Distinguish response types and retry causes |
| `client.unknown_outcome_count` | Client sessions that never received a final result |
| `reconciliation_time_p95`/`p99` | Measure time from unknown to final resolution |

**Never put high-cardinality raw `Idempotency-Key`, `orderId`, `paymentId`, or `userId` values into metric labels.** Use counters grouped by route, tenant tier, outcome class, and allowed error codes. Detailed logs require access controls, retention limits, and masking; even a random key, while not a password, can link personal transactions.

### 16.2. Tracing an Operation Across Systems

Attach correlation IDs across the journey:

~~~text
clientRequestId -> API request -> businessOperationId
                                   |-> orderId
                                   |-> outbox eventId
                                   |-> paymentIntentId
                                   |-> provider reference
                                   |-> reconciliation run
~~~

Each ID has its **own scope and responsibility**. A trace ID can change across retries, whereas `businessOperationId` and the provider reference must remain stable for the same intent. Never treat a new request trace ID as indicating a new business intent.

### 16.3. Runbook When `RECONCILE` Operations Spike

1. Identify whether the fault lies in the gateway, DB, broker, or provider—do not look only at 504s.
2. Inspect timeout rates, lock waits, and ledger states.
3. Throttle or pause automatic retries to the provider if double-charging is a risk.
4. Group operations by reference, timestamp, amount, and state.
5. Use provider inquiry APIs, webhook ledgers, and settlement reports to verify outcomes.
6. Transition states transactionally with version/invariant checks; audit who made each decision.
7. Notify users based on verified truth and resolve remaining ambiguities.
8. Conduct post-incident review on detection time, unknown transaction volume, reconciliation duration, and any duplicate side effects.

A system with idempotency that **lacks a workflow for orphaned states** can still leave users waiting forever or let them start duplicate actions prematurely.

## 17. Common Anti-Patterns

| Anti-Pattern | Why Dangerous? | Alternative |
|---|---|---|
| **"Timeout = failure"** | Server may have committed or provider may have charged | Unknown outcome, operation lookup, and reconciliation |
| **Retrying POST with a new key** | Creates a second intent, risking duplicate orders/charges | Keep the same key and logical payload for the same intent |
| **Checking `existsByKey` then inserting** | Check-then-act race across replicas | Atomic claim + unique constraint/conditional write |
| **Saving the key after committing the order** | Mid-step crash leaves an order with no dedupe record | Commit order + key outcome in one transaction |
| **Storing keys in app memory** | Restarts/scale-out lose or fail to share records | Shared durable store with managed retention |
| **Executing same key with different payload** | One key ends up representing two intents | Fingerprint and 409 |
| **Unbounded key age** | Store grows endlessly, high cost, hard cleanup | Documented TTL + business ledger as needed |
| **Purging keys early while promising permanent dedupe** | Offline client retrying post-TTL creates duplicates | Business uniqueness/lookup/reconciliation |
| **Waiting indefinitely on locks** | Hung requests exhaust connection pools | Bounded lock timeout + retry same key + status endpoint |
| **Marking `PROCESSING` as `FAILED` on lease expiry** | Old worker/provider may still finish | Fencing/lease and inquiry before deciding |
| **Treating 504 as an upstream rollback** | Gateway simply stopped waiting; upstream may still be running | Separate transport outcome from business outcome |
| **Retrying provider charges with a new key** | Charge may have succeeded on the first attempt | Stable provider reference; query first |
| **Storing 500 as final outcome when side effects are unknown** | Client never learns to reconcile | Classify transient/unknown/terminal via source of truth |
| **Using trace ID instead of business operation ID** | Each retry gets a new trace, breaking dedupe | Durable business intent ID; trace is strictly for observability |
| **Trusting Idempotency-Key instead of auth** | Anyone knowing the key could read another's outcome | Authentication/tenant/authorization on every read/replay |
| **Treating 202 as payment completed** | Misleads UI and fulfills orders before provider confirms | Explicit `PROCESSING`/`RECONCILING`/`SUCCEEDED` states |
| **Outbox without consumer deduplication** | Redelivered events execute twice | Event ID + idempotent consumer + state invariants |
| **Failing to separate retryable vs. non-retryable errors** | 400/403 hammered with retries, increasing error rates | Classify statuses, backoff, deadlines, and stop when needed |

### 17.1. Why One Unique Constraint Alone Is Not Enough

An API unique key prevents creating two **orders** for the same intent in one database, yet when side effects span:

~~~text
Create order -> Charge provider -> Send email -> Reserve inventory
~~~

each step needs its own identity, state, retry, and deduplication model. A unique constraint on `orders` does not teach a payment provider, email provider, or inventory service what "the same command" means.

### 17.2. Why "Catch All Exceptions and Retry" Is Hazardous

Not every exception means execution never started. After a provider call times out, you cannot assume no charge occurred. After DB commit succeeds and the HTTP writer fails, the transaction already succeeded. A generic retry wrapper unaware of **commit boundaries** can multiply side effects. Retries must live **at the exact layer capable of identifying and verifying the operation**.

## 18. Mini Case Study: A Checkout Attempt with a Lost Response

### 18.1. Scenario

A shopper confirms a 350,000 VND cart. The app sends `POST /api/orders` with K1. The gateway has a 2-second timeout; Orders API takes 2.4 seconds to finish the transaction under heavy load.

~~~text
12:00:00.000  Client sends POST K1
12:00:00.050  API receives request
12:00:01.900  DB commits ord-741 and K1 outcome
12:00:02.000  Gateway times out; client sees network error
12:00:02.100  Client prepares to resend
12:00:02.150  Retry POST K1 routed to another replica
12:00:02.170  Replica reads record K1 = SUCCEEDED, order ord-741
12:00:02.200  Client receives 201, Location /orders/ord-741
~~~

**Right outcome:** one order exists; the client obtains the order ID from the retry and proceeds to track payment.

**Wrong outcome if key K2 were generated:** the API treats K2 as a new intent and may create `ord-742`, yielding two identical orders.

### 18.2. Variant Scenario: Payment Timeout

Orders API created `ord-741` and an outbox payment intent. The payment worker calls the provider with key P1; the provider collects payment, yet the response is lost.

~~~text
12:00:03  Worker sends charge P1, amount 350000 VND
12:00:04  Provider records charge ch-512
12:00:05  Worker times out; local payment intent = RECONCILE
12:00:08  Worker queries merchant reference ord-741
12:00:09  Provider confirms ch-512 succeeded
12:00:10  Local ledger updates payment SUCCEEDED
12:00:12  Client GET /operations/op-741 sees SUCCEEDED
~~~

**Right outcome:** never emit charge P2; never report "failed" merely due to timeout; reconcile before confirming.

If the provider lacks an inquiry API or returns unreliable results, the state remains **undetermined** and enters a support workflow. Never adopt a rule like "after 10 seconds the charge definitely failed".

### 18.3. The Cost of Correctness

A system implementing these mechanisms fully incurs extra overhead:

- Idempotency records and business ledgers require storage and cleanup.
- Unique indexes and transactions/locks can raise DB contention.
- Operation status endpoints and reconciliation workers add complexity.
- Telemetry, alerts, audits, and runbooks require maintenance.
- Chaos/fault-injection testing is needed for rare failure windows.

This is a deliberate trade-off. Not every simple POST needs a multi-step workflow, but **order creation, payments, transfers, reservations, and costly side-effecting commands** merit protection proportional to the consequences of duplication.

## 19. Practice Exercises

### Exercise 1 — Distinguishing Network Errors from Business Outcomes

A client sends `POST /payments` and receives `504` after 5 seconds. Gateway logs show upstream was still processing, yet the client got no response.

**Question:** Can we conclude the payment failed? What should the client do?

**Hint:** No. 504 is only a gateway timeout. The client must preserve its key and query the operation or provider result through an authorized API; retry the same intent only if the contract protects it, never immediately generating a new key.

### Exercise 2 — Spotting Check-Then-Act Bugs

Given the pseudocode:

~~~java
if (!repository.existsByIdempotencyKey(key)) {
    paymentProvider.charge(amount);
    repository.save(key, "SUCCEEDED");
}
~~~

**Question:** Identify at least four flaws.

**Hint:** Two concurrent requests both pass the check; key is not scoped by tenant/operation/fingerprint; provider charge occurs before durable ledger persistence; crash between charge and save; no provider idempotency/reference; no reconciliation on timeout; no authorization check.

### Exercise 3 — One Transaction or Two?

Option A:

~~~text
BEGIN -> INSERT order -> INSERT idempotency outcome -> COMMIT
~~~

Option B:

~~~text
BEGIN -> INSERT order -> COMMIT
BEGIN -> INSERT idempotency outcome -> COMMIT
~~~

**Question:** Which option prevents duplicates if the server crashes right after committing the order and before returning the response?

**Answer:** A, provided both share the same database/transaction manager and proper unique claim. B leaves a window where the order exists without the outcome key.

### Exercise 4 — Same Key, Different Data

A client sends key K for an order POST with `quantity=1` and then `quantity=2`. The server already created the `quantity=1` order on the first call, while the client hit a timeout.

**Question:** Should the server create the `quantity=2` order, return the old order, or return an error?

**Hint:** Return **409 key/payload conflict** per contract. Do not silently alter the payload or create a second order under the same intent. If the customer truly wants the new quantity, verify the old outcome first and then perform an adjustment/cancellation or start a new intent.

### Exercise 5 — Provider Lacks Idempotency Support

A payment partner does not accept `Idempotency-Key`, yet provides an API to look up charges by merchant reference. After `POST /charges`, the worker receives a read timeout.

**Question:** Propose a state and retry plan.

**Hint:** Mark `RECONCILE`, query charges by merchant reference and verify amount/currency/status; only decide to submit a new command once you have a safe basis, with bounded retries. If inquiry remains unreliable over a window, route to manual review instead of double-charging.

### Exercise 6 — Key Expiration

The API publishes a 24-hour key retention period. A client stays offline for 48 hours after its initial timed-out request, then automatically resends the same POST and K.

**Question:** Does the 24-hour idempotency mechanism guarantee no second order is created?

**Answer:** No. Record K may already have been purged. The client must look up by operation/business reference, inspect existing orders, and follow recovery policies before recreating.

### Exercise 7 — Fixing UI State Messaging

After a timeout, the UI displays: "Payment failed. Tap to pay again." Meanwhile, the backend is `RECONCILING`.

**Question:** Rewrite the message and UI behavior.

**Hint:** "We received your request and are verifying the payment result. Please check your order status before trying again." Provide a status-check link, block uncontrolled creation of new payment intents, and surface support options if verification drags on.

### Exercise 8 — Designing a Fault-Injection Test

Describe a deliberate test for **DB committed, HTTP response lost**, including the fault-injection point, retry request, DB outcome, and HTTP outcome.

**Hint:** Use a proxy that drops the 201 response after backend commit; retry with the same key/body; verify only one order, one outbox intent, and that the response points to the same order ID. Do not throw an exception inside the transaction to simulate a post-commit failure.

### Exercise 9 — Changing Requirements

The business wants to shrink key TTL from 24 hours to 30 minutes to save costs. Mobile users can remain offline for up to a day.

**Question:** What data and safeguards are needed before approving this change?

**Hint:** Measure actual retry delays, offline frequency, duplicate rates, business uniqueness, operation lookup, double-charge risk, and ledger storage cost. You can shorten replay-cache TTL while keeping business transaction references long enough for reconciliation. Never decide purely on key-table size.

## 20. Pre-Release Checklist for Retryable Endpoints

- [ ] Are **transport timeouts** clearly separated from **business outcomes** in contracts, APIs, and UI?
- [ ] Have all crash points before, during, and after commit—especially post-commit pre-response—been enumerated?
- [ ] Does the client generate the key **before the first send** and reuse it for the same logical intent?
- [ ] Does the key define tenant/operation scope, format/length limits, TTL, and expiration policy?
- [ ] Is the payload fingerprint deterministic, and is same-key-different-payload rejected per contract?
- [ ] Do atomic claims use unique constraints/conditional writes across all replicas rather than check-then-act?
- [ ] For local DB operations, do business effects and deduplication outcomes commit in the same transaction?
- [ ] Do post-commit retries with the same key avoid re-running side effects?
- [ ] Are transaction isolation, lock waits, failovers, and serialization errors handled?
- [ ] For async workflows, are operation resources, state machines, and authorized lookup endpoints in place?
- [ ] Are hung `PROCESSING` records/expired leases prevented from blindly triggering unverified new side effects?
- [ ] Are sensitive operations backed by unique business references/ledgers beyond key TTL?
- [ ] Is external provider idempotency/reference/inquiry verified against the provider's contract?
- [ ] Do outbox events carry event IDs and consumers deduplicate on redelivery?
- [ ] Are callbacks/webhooks authenticated, handled idempotently, and prevented from regressing the state machine?
- [ ] Do client retries enforce backoff/jitter, `Retry-After`, retry budgets, and clear deadlines?
- [ ] Are `201/202/409/429/503/504` properly interpreted—never treating 504 as a rollback?
- [ ] Are validation/permission errors excluded from blind retries, and ambiguous 500s prevented from closing prematurely as final?
- [ ] Are keys never used in place of authentication, with replay APIs and operation GETs verifying tenant/owner/scope?
- [ ] Is storage of PII/secrets restricted in keys, fingerprints, response snapshots, and logs?
- [ ] Does OpenAPI clearly describe headers, replay responses, pending states, and conflicts?
- [ ] Do tests cover post-commit lost responses, concurrent retries, payload conflicts, TTL expiry, and provider timeouts?
- [ ] Are metrics for replays/conflicts/unknowns, dashboards, alerts, and reconciliation runbooks ready?
- [ ] Does the UI clearly communicate **"unknown, verifying"** instead of assuming failure?

## 21. Conclusion

When a REST client encounters a **timeout after server processing**, the most important truth is: **not receiving a response does not mean the server failed to commit**. Retrying a POST with a new key can duplicate orders, payments, or other side effects. In many cases, the accurate state is **unknown outcome**, which must be queried, continued under the same operation, or reconciled.

To handle this reliably, combine **scoped idempotency keys with clear fingerprints**, **atomic claims and durable transactions**, **outcome replay**, **operation status endpoints**, **bounded retries**, and **external-system reconciliation**. In distributed workflows, transactional outboxes and idempotent consumers ensure safe event delivery without replacing provider-side protections. Above all, test the **"committed but response lost"** window and define explicit guarantee boundaries when keys expire or partners lack idempotency.

A well-designed API does not promise that the network will never time out. It guarantees that when timeouts occur, neither side **has to guess the outcome or trigger duplicate side effects just by retrying**—within the documented contract, authoritative data sources, and reconciliation processes.
