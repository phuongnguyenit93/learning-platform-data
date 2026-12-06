# Idempotency Measures Intended Effect, Not Identical Responses

## 1. The Problem: One Operation, Multiple HTTP Submissions

A customer clicks the **"Pay"** button in an application. The client sends a request to a REST API; the server processes it successfully, but the connection drops before the client receives the response. Because the outcome is unknown, the client resends the same request. If the system executes the business logic a second time, the customer may be charged twice.

This situation is commonly called an **ambiguous outcome**: the client cannot distinguish between "the server never received it", "the server is currently processing it", and "the server completed it but the response was lost". A client-side timeout **does not prove** that the server-side operation did not occur.

To build APIs that can recover on retry, we must properly understand **idempotency**. In HTTP, a method is considered idempotent if the **intended effect on the server of multiple identical requests is the same as the effect for a single request**. The definition does not require repeated calls to return the **same HTTP status, same JSON, same ETag, same processing time, or same response bytes**.

This lesson belongs to the **Idempotency and Retries** chapter of the **INTEGRATION_API_REST** module. It connects HTTP method semantics with resource design, URIs, status codes, idempotency keys, conditional updates, API errors, OpenAPI contracts, and implementation/testing using Java/Spring or equivalent technologies.

After this lesson, you will be able to:

1. Explain why an **idempotent effect** differs from an **identical response**.
2. Distinguish between **safe**, **idempotent**, **cacheable**, and **exactly-once**.
3. Evaluate **GET, PUT, DELETE, POST, and PATCH** cases using business state, not just status codes.
4. Design safe retries for timeouts, lost responses, duplicate client submissions, or duplicate broker message deliveries.
5. Build an **Idempotency-Key** contract with scope, fingerprint, execution state, and TTL.
6. Use **transactions, unique constraints, outbox, If-Match**, and reconciliation to prevent unintended duplicate effects.
7. Write contract tests and fault-injection tests proving that the **business outcome** occurs only the intended number of times.

> **Key takeaway:** An idempotent request may return **201 then 200**, **204 then 404**, or **200 then 412** and still be correct in effect, provided that sending the same request multiple times creates no additional client-requested business state changes.

## 2. HTTP-Level Definition: What Is the "Intended Effect"?

According to **RFC 9110 — HTTP Semantics**, a request method is **idempotent** when the intended effect on the server of multiple **identical** requests using that method is the same as the effect for a **single** such request.

This places the focus on the **requested effect**, not on every observable trace:

| Aspect to Compare | Core Criterion of HTTP Idempotency? | Example |
|---|---|---|
| Resource state after the requested operation | **Yes** | Two PUTs with the same representation still yield the desired state |
| Client-requested business effect | **Yes** | One "set price to 99,000" does not turn into two balance credits |
| HTTP status on each call | **Not required to match** | Initial PUT returns 201; repeated PUT returns 200/204 |
| Response body | **Not required to match** | Server includes a different requestId or timestamp |
| ETag/Last-Modified | **Not required to be byte-identical** | Response is generated under different conditions, as long as the contract makes sense |
| Access logs, metrics, traces | **Need not be immutable** | Each call writes an access log entry |
| Network latency, Date header | **Not required to match** | Subsequent calls have different latency |
| Notifications/emails or charges as direct requested results | **Must be treated as effects to protect** | Retrying must not turn one charge command into two charges |

HTTP allows the server to **log each request separately, record revision history, or perform internal side effects** even when the method has idempotent semantics. However, this should not be used as an excuse to repeat an **observable business effect** such as charging a fee, awarding points, sending a confirmation, or booking a ticket when the user only requested that operation once.

### A Simple Formalization

Suppose an operation `f` acts on business state `S`. Intuitively, idempotency is described as:

\[
f(f(S))=f(S).
\]

This is a **mental model**, not a requirement that the server return the same object or that all infrastructure state remain identical. If `f` means "set the active flag to true", applying it multiple times still leaves `active=true`. If `f` means "increase balance by 100", applying it twice differs from applying it once.

When evaluating distributed applications, identify the **critical state boundaries**: database, payment provider, inventory reservation, ledger, email notification, outbox, and external side-effecting systems. An API cannot claim to be safe merely because responses are cached and return the same JSON while downstream executed the business logic twice.

## 3. Distinguishing Safe, Idempotent, Cacheable, and Retryable

Four concepts are frequently confused:

| Concept | Question | Example / Warning |
|---|---|---|
| **Safe** | Does the client only request a read operation without requesting a business state change? | GET, HEAD, OPTIONS, TRACE under HTTP semantics |
| **Idempotent** | Does sending the same request multiple times preserve the same **intended effect** as sending it once? | PUT, DELETE; safe methods are also idempotent |
| **Cacheable** | Can the response be stored and reused under HTTP caching rules? | GET is often cacheable if policy permits; idempotent does not automatically mean cacheable |
| **Retryable** | Can the client resend under a specific condition without harm, accounting for unknown state and the application contract? | PUT can be retried after connection loss; POST requires a dedicated mechanism |

**Safe is stronger than idempotent in intent:** reading a resource does not request modifying it. However, a GET may cause the server to write metrics or logs; this does not make GET lose its safe semantics in HTTP.

An API that executes `GET /api/orders/913/charge` to **charge money** is an anti-pattern: the GET request requested a business state change. You cannot fix the problem simply by telling users "don't refresh the page". You must use an appropriate method/contract, authentication, retry control, and idempotency.

### Method Semantics Table

| Method | Safe in HTTP? | Idempotent in HTTP? | Notes |
|---|---|---|---|
| **GET** | Yes | Yes | Requests only a representation; server must not assign business side effects to GET |
| **HEAD** | Yes | Yes | Same semantics as GET, but without response content |
| **OPTIONS** | Yes | Yes | Queries communication options for the resource/server |
| **TRACE** | Yes | Yes | Diagnostic method; many servers disable it for security |
| **PUT** | No | Yes | Creates/replaces target resource state at the target URI; resending the same request does not duplicate intended effect |
| **DELETE** | No | Yes | Requests removing the target resource's association; subsequent calls do not "delete another resource" |
| **POST** | No | **Not by default** | Semantics determined by the resource; can be designed idempotently via an application contract |
| **PATCH** | No | **Not by default** | May or may not be idempotent depending on the patch document and handler |

HTTP defines other methods and extension mechanisms; this table focuses on methods common in REST API design. **Having an idempotent method semantics** does not prove the **implementation complies**: a PUT endpoint that creates a new order every time violates the expected contract—you cannot rely on the PUT label to skip testing.

### Safe Does Not Mean Unconditionally Retryable

A GET reading sensitive data still requires authentication and quota checks; clients can receive 429/503; an expensive GET can overload the backend when thousands of clients retry simultaneously. **Safety regarding side effects** does not mean **safety regarding capacity**. Clients still need timeouts, backoff, jitter, retry budgets, and rate-limit policies.

## 4. What Constitutes "Identical" Requests?

In the HTTP definition, **identical requests** are multiple submissions of the same request at the level of method and relevant content. When applied to business logic, consider:

- **Method and target resource**: `PUT /api/products/42` differs from `PUT /api/products/43`.
- **Payload/command meaning**: setting price to 99,000 differs from setting price to 129,000.
- **Execution preconditions**: `If-Match`, expected version, idempotency key, and preconditions can alter the outcome.
- **Identity/scope**: tenant A must not collide keys with and share results with tenant B.
- **Time and external state**: an identical request may encounter a changed resource state or revoked caller permissions.

**Two identical user button clicks do not automatically prove that two HTTP requests represent a single "business intent".** If a customer intentionally places **two orders with the same cart**, the system must allow two separate commands. Conversely, when a client retries due to a lost response for **one** order placement command, the system needs a mechanism to accurately recognize "the same intent".

That is why an **Idempotency-Key** is often necessary for POST: it distinguishes a **retry of the same command** from a **new command with an identical payload**.

## 5. PUT: Final State May Be Identical, Responses May Differ

Under HTTP semantics, PUT requests creating or replacing the state of the **target resource** with the representation in the request, subject to server constraints. A familiar scenario:

~~~http
PUT /api/preferences/users/u-7 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"theme":"dark","emailNotifications":true}
~~~

**First submission** when the resource does not yet exist:

~~~http
HTTP/1.1 201 Created
Location: /api/preferences/users/u-7
Content-Type: application/json

{"userId":"u-7","theme":"dark","emailNotifications":true}
~~~

**Second submission** of the same request after the resource already exists:

~~~http
HTTP/1.1 204 No Content

~~~

After both requests, the **requested preference** remains `theme=dark`, `emailNotifications=true`. The first call returning **201 Created** and the second returning **204 No Content** can be completely consistent with idempotency; **there is no rule requiring 201 to be replayed**.

### PUT Is Not Strictly "Update Only"

PUT can **create a resource at a client-known/chosen URI**, or replace an existing resource, according to server capabilities. When succeeding with a new resource, **201 Created** is appropriate. When replacing an existing resource, **200 OK** or **204 No Content** may be returned.

If an application always generates a new ID every time it receives a PUT on the same target URI, that is a design bug violating idempotent semantics. For collections that auto-generate IDs, **POST /api/orders** is usually the more common choice, though it requires an explicit retry contract.

### Secondary Changes That Must Be Evaluated

The server may record logs, audit history, and metrics for each PUT. However, if each PUT with identical content also:

- Adds another 100 loyalty points;
- Ships another package;
- Issues two payable invoices;
- Creates another independent business resource;

then the **intended effect is no longer idempotent**. Do not equate "the final database record state looks the same" with "all critical side effects are safe".

If the server updates `updatedAt` or a version number on every identical PUT, determine whether this is **acceptable operational metadata** or whether it triggers unrequested business changes (such as notifications, bulk syncs, or billing). A sound design can compare content/version to avoid unnecessary writes and redundant events.

## 6. DELETE: "Already Deleted" Differs From "Always Returning 204"

DELETE requests that the server remove the association of the **target URI** from its current functionality on the origin server. For example:

~~~http
DELETE /api/carts/cart-91/items/item-3 HTTP/1.1
Host: api.example.test

~~~

**First call** removes the item from the cart:

~~~http
HTTP/1.1 204 No Content

~~~

**Second call** when the item is no longer present:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
~~~

The intended effect after both calls remains: **item-3 is no longer associated with cart-91**. Thus DELETE can be idempotent even though the status codes differ. An API may also choose to return **204** for both calls if that fits its contract and security/non-disclosure requirements, but that is a **design choice**, not the sole condition for idempotency.

### Edge Cases Requiring Care

- **Soft delete:** setting `deleted=true` is usually idempotent; however, if every DELETE creates a new refund transaction, it is unsafe.
- **DELETE triggering workflows:** order cancellation may be a business transition that must be protected from issuing two refund/shipment-cancellation commands.
- **Resource already absent:** a 404 on retry **does not prove to the client** whether the first request succeeded or the resource never existed. To know the true outcome of an important command, you need audit logs, an operation status endpoint, or an idempotency key.
- **Async deletion:** DELETE may return **202 Accepted** if deletion is still processing; the contract must describe status tracking rather than treating 202 as proof that deletion is complete.

Do not use `DELETE /api/orders/oldest` to delete "the current oldest order" where each retry targets **a different order**. This kind of target URI has time-varying semantics and makes DELETE practically non-idempotent in business effect.

## 7. PATCH: The Same Payload Is Not Automatically Idempotent

Under **RFC 5789**, PATCH is **neither safe nor idempotent by default**, though a specific usage of PATCH **can be designed to be idempotent**.

### Assignment-Style PATCH (Often Idempotent)

~~~http
PATCH /api/products/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"price":99000}
~~~

If the contract specifies `price` as the target absolute price, repeating the same patch typically leaves `price=99000`, assuming appropriate business constraints and side effects.

### Increment-Style PATCH (Non-Idempotent)

~~~http
POST /api/loyalty/accounts/77/points-adjustments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"delta":100,"reason":"PURCHASE"}
~~~

If the handler **adds 100 points** each time, one call produces +100 and two calls produce +200. This is a **business-non-idempotent command**, whether the client uses POST or an increment-style PATCH endpoint. Safe retries require recognizing the same **adjustment ID/idempotency key**, or replacing it with a state-assignment command (when the domain allows).

With **JSON Patch** (RFC 6902), a `replace` operation on a value can be idempotent under appropriate baseline conditions, whereas `add` into an array at a specific index can alter results when repeated. A multi-operation patch may depend on ordering and `test` preconditions.

### Do Not Judge Solely by JSON Syntax

Seeing `{"status":"CANCELLED"}` is insufficient to conclude a request is idempotent if setting that status **dispatches a refund** every time. Conversely, a POST command with a complex payload can still be retry-safe if the server enforces idempotency on the **business effect** itself.

## 8. POST: Retries Can Be Safe, Only Through an Application Contract

POST is commonly used when the server determines how to process the submitted representation against the target resource—for example, **POST /api/orders** to create an order with a server-generated ID. POST has no default idempotency guarantee.

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"cartId":"cart-91","shippingAddressId":"addr-9"}
~~~

If two such requests are treated as **two independent order creation requests**, the outcome may be **ord-913** and **ord-914**. This is not automatically an HTTP violation: POST is not defined as idempotent. The bug occurs when the client **retries a single intent due to a timeout**, while the server interprets it as two distinct intents.

Two common solutions:

1. **Client chooses the target URI** and uses **PUT** with a stable identifier, if appropriate for the resource model and URI-minting permissions.
2. Keep **POST**, but establish an **Idempotency-Key** contract where the backend ensures the same key/intent yields at most one accepted business effect.

**Idempotency-Key is not an inherent property of every POST or a mandatory part of RFC 9110.** The server, SDK, and OpenAPI documentation must agree on the **header, scope, retention duration, request fingerprint, and retry behavior**.

## 9. Lost Responses: Why Clients Cannot Infer the Outcome Alone

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as REST API
    participant D as Database
    C->>S: POST /payments + Idempotency-Key K
    S->>D: Record payment transaction
    D-->>S: COMMIT succeeded
    S--xC: Response lost due to network/timeout
    Note over C: Outcome unknown; must not assume failure
    C->>S: Retry same intent + same K
    S->>D: Look up key K / stored state
    D-->>S: Payment already completed with paymentId P
    S-->>C: Contract-defined result; no second charge
~~~

From the client's perspective, all of the following look identical as a timeout:

| What Actually Happened | What the Client Sees | Risk of Blind Retry |
|---|---|---|
| Request never left the client | Timeout/transport error | Safe to retry, though clients cannot prove non-receipt in all cases |
| Server received but has not processed yet | Timeout | Concurrent retries contend over the same command |
| DB committed, response lost | Timeout | POST creates duplicate payment/order without deduplication |
| Server called provider successfully, failed before DB write | Timeout/5xx | May double-charge if provider is not idempotent |
| Server returned 429/503 before side effect | Clear HTTP error if received | Requires retry/backoff policy; avoid retry storms |

**TCP reconnects, HTTP retries, or load balancer failovers do not automatically provide exactly-once semantics.** Guarantees must come from **business logic and durable storage**.

### Separating Two Questions During Retry

1. "Can I **resend the same request** without duplicating the intended effect?"
2. "Can I **learn the outcome of the first intent**?"

An idempotent DELETE may satisfy question (1), yet returning 404 does not answer question (2). For payments and financial transactions, clients typically need an **operation ID, status endpoint, or idempotency record** for reconciliation.

## 10. The Idempotency-Key Contract: Defining the Boundary of "Same Intent"

Example client request:

~~~http
POST /api/payments HTTP/1.1
Host: api.example.test
Idempotency-Key: 8be2b060-94a4-49a2-a1ee-2a23114af04b
Content-Type: application/json
Accept: application/json

{"orderId":"ord-913","amount":150000,"currency":"VND"}
~~~

The server must clearly specify:

- **One key represents one intent**; retries of the same intent **reuse the old key**.
- **A new intent** uses a **new key**, even if the payload is identical (if business rules permit).
- The key's scope must bind to **principal/tenant**, operation kind, and an appropriate API boundary.
- Reusing the same key with a **different payload** is rejected rather than silently applying the new payload.
- Key retention (**TTL/retention**) and post-expiration behavior are documented.
- Concurrent requests carrying the same key are handled safely without executing parallel side effects.
- Retry outcomes once an operation finishes are explicitly defined: **replay the original response** or return the **current operation status**; this is an **API policy**, not a general requirement of HTTP idempotency.

### Which Keys Count as "The Same"?

Example internal identity:

~~~text
scope = tenantId + ":" + principalId + ":" + operationKind
logicalKey = (scope, idempotencyKey)
fingerprint = SHA256(canonicalSemanticRequest)
~~~

A fingerprint can be computed from the **method, route/operation kind, media type, meaningful business fields, and a controlled canonicalized payload**. If raw JSON bytes are used, two semantically identical JSON documents with different field ordering will produce different hashes; in that case, the policy must explicitly specify **byte-level** fingerprinting. If canonicalizing, explicitly define number formatting, nulls, Unicode, default fields, and excluded data.

**Never substitute a payload hash alone for an intent key.** Two intentionally identical orders may need two separate IDs. Conversely, reusing one static key across all orders of a user would reject distinct intents.

### Suggested Behavior Matrix

| Request | Key Record State | Recommended Contract Behavior |
|---|---|---|
| New key, valid payload | Does not exist | Claim processing ownership; create durable record and execute once |
| Same key, same fingerprint | **COMPLETED** | Return stored result or current result per policy; do not repeat side effects |
| Same key, same fingerprint | **PROCESSING** | Return 409/202 or bounded wait; do not run concurrently |
| Same key, different fingerprint | Any active record | Reject with 409 or 422 per contract; do not apply new request |
| Missing key on required endpoint | Non-compliant with contract | Return API-defined 400 explaining how to supply it |
| Key expired and record purged | Dedupe data no longer present | Policy must state **dedupe is no longer guaranteed**; require operation lookup or another business key |

Status codes for **in-progress/mismatch** are not fixed by a single core HTTP rule. Choose them and document them clearly in OpenAPI/SDKs. For instance, one API uses **409 Conflict** for an in-progress key and **422** for same-key-different-payload; another may choose differently as long as it is sensible and consistent.

### Expiring Keys Do Not Mean Expiring Business Obligations

If an idempotency record is kept for only **24 hours**, a retry with the same key after 24 hours may be treated as a new intent unless another business uniqueness constraint exists. This is a critical risk boundary for **payments, transfers, refunds, and ticketing**. Retention must be sized to **maximum retry duration, business lifecycle, and reconciliation needs**, or paired with a **unique business reference** for long-term deduplication.

A payment may need **UNIQUE(orderId, paymentIntentId)** or a unique business operation ID directly in the ledger rather than relying on a short Redis TTL.

## 11. Concurrent Deduplication: Separate Check-Then-Write Is Not Enough

If two requests with the same key hit two different pods simultaneously:

~~~text
Pod A: SELECT key K -> not found
Pod B: SELECT key K -> not found
Pod A: call payment provider -> creates payment P1
Pod B: call payment provider -> creates payment P2
Pod A: INSERT idempotency record
Pod B: INSERT conflict
~~~

**A unique constraint at the end cannot undo a side effect that already happened before claiming ownership.** You must **atomically claim the intent before executing side effects**, and ensure subsequent execution steps cannot have two valid owners.

### A Simple State Machine

~~~mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> PROCESSING: Atomic claim key + fingerprint
    PROCESSING --> COMPLETED: Complete + persist result
    PROCESSING --> FAILED_FINAL: Terminal business failure
    PROCESSING --> RECOVERING: Lease expired or worker disconnected
    RECOVERING --> PROCESSING: Safe reconcile / resume
    COMPLETED --> [*]
    FAILED_FINAL --> [*]
~~~

**ABSENT/PROCESSING/COMPLETED/FAILED_FINAL/RECOVERING** are illustrative design states, not HTTP enums. In production you must define **which records are terminal**, which errors are retryable, lease/fencing tokens, and how to query downstream when a provider processed the request before the backend persisted the result.

### Reference Data Schema

~~~sql
-- Illustrative SQL; adjust syntax and data types for your actual database.
CREATE TABLE idempotency_records (
    tenant_id        VARCHAR(100) NOT NULL,
    operation_kind   VARCHAR(100) NOT NULL,
    idempotency_key  VARCHAR(200) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(32) NOT NULL,
    operation_id     VARCHAR(100),
    response_status  INTEGER,
    response_body    TEXT,
    expires_at       TIMESTAMP,
    created_at       TIMESTAMP NOT NULL,
    updated_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_kind, idempotency_key)
);
~~~

In multi-tenant applications, records must be access-controlled and stored in a store supporting **atomic uniqueness**. Do not store payment card data or sensitive tokens inside `response_body` without justification and appropriate safeguards.

### Claim and Processing Outline

~~~text
handleCreatePayment(tenant, key, request):
    validateAuthenticatedScopeAndBusinessInput()
    hash = fingerprint(request)

    record = atomicInsertIfAbsent(
        tenant, operationKind, key, hash, PROCESSING)

    if record.alreadyExisted:
        if record.requestHash != hash:
            return CONTRACT_ERROR_KEY_REUSED_WITH_DIFFERENT_REQUEST
        if record.state == COMPLETED:
            return storedResultOrOperationStatus(record)
        if record.state == FAILED_FINAL:
            return storedFailureOrOperationStatus(record)
        return IN_PROGRESS_RESPONSE_WITH_RETRY_POLICY

    // Only the valid owner proceeds.
    operation = persistBusinessIntentWithUniqueReference()
    result = executeOrResumeWithDownstreamIdempotency(operation)
    persistTerminalStatusAndResult(result)
    return responseAccordingToContract(result)
~~~

**Critical point:** `PROCESSING` cannot remain forever if a process crashes. Recovery must inspect the **business intent and downstream state** before re-executing. An expired lease **does not mean the provider never ran the transaction**; takeover requires fencing/reconciliation and corresponding provider-side idempotency keys.

## 12. Transactions, Outbox, and the Boundary of Exactly-Once

Protecting only the HTTP entrypoint is insufficient when a workflow spans multiple systems:

~~~mermaid
flowchart LR
    C["Client + Idempotency-Key K"] --> API["Payment API"]
    API --> DB[("DB transaction:<br/>idempotency + payment intent + outbox")]
    DB --> R["Outbox relay"]
    R --> Q["Queue (at-least-once)"]
    Q --> W["Worker + dedupe"]
    W --> P["Payment provider<br/>idempotent business reference"]
    W --> L[("Ledger / reconciliation")]
~~~

For example, an internal transaction can record both the **payment intent** and the **outbox event** in the same DB transaction:

~~~sql
BEGIN;

-- Only the owner that claimed the key may create the business intent.
INSERT INTO payment_intents(intent_id, tenant_id, order_id, state)
VALUES (:intent_id, :tenant_id, :order_id, 'PENDING');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :intent_id, 'PaymentRequested', :payload);

COMMIT;
~~~

This is **SQL pseudocode**, assuming the idempotency key has already been claimed and business uniqueness constraints and transaction logic are implemented. If claiming the key and creating the intent happen in separate transactions, you must handle the crash gap between them; in many designs, it is best to keep claim/intent/outbox in a single transaction, or have an explicit recovery state.

### What Outbox Guarantees and Does Not Guarantee

- Helps prevent **committing to the DB and losing the event forever** if the process dies before publishing, provided the relay and retention are operated properly.
- The relay may publish **duplicates** if the broker receives the event before the relay marks it sent.
- Workers may receive duplicate messages after visibility timeouts or ACK failures.
- Consumers must recognize `eventId`/business IDs and **avoid re-applying side effects**; a `UNIQUE(consumer, eventId)` constraint is sufficient only when coordinated atomically with the corresponding effect.
- For a **payment provider**, you must pass the same idempotency/business reference to the provider or perform **reconciliation before retrying**, because the local DB transaction does not span the HTTP call to the provider.

**Infrastructure-level "exactly once" does not imply "exactly one business effect" across systems.** What you want is **one verified business effect per boundary**, protected by stable identifiers, proper transactions, and unknown-outcome handling.

### Scenario: Provider Succeeds but API Loses Connection

1. Worker calls the PSP with `paymentIntentId = p-913`; the PSP charges the card.
2. The connection drops before the response arrives; the DB still records `PROCESSING`.
3. Another worker picks up the job.
4. If the PSP supports idempotency keys **with appropriate scope and TTL**, the worker resends the same reference and retrieves the result.
5. If the PSP does not support it, the worker must **query/reconcile** before issuing any new charge operation.

Never infer from a timeout that you should issue a new charge command with a different ID. When a provider lacks reliable reconciliation, the API must surface a **manual-review/intervention state** rather than risking a duplicate transaction.

## 13. Idempotency and Optimistic Concurrency Are Two Different Problems

**Idempotency** protects when **the same request is sent multiple times**. **Optimistic concurrency** protects when **two different requests race to modify the same resource** based on a stale version.

### If-Match Can Make a Retry Response Differ From the First Call

Client reads:

~~~http
HTTP/1.1 200 OK
ETag: "product-42-v5"
Content-Type: application/json

{"id":42,"price":120000}
~~~

Client sends:

~~~http
PUT /api/products/42 HTTP/1.1
Host: api.example.test
If-Match: "product-42-v5"
Content-Type: application/json

{"id":42,"price":99000}
~~~

Server updates to v6:

~~~http
HTTP/1.1 204 No Content
ETag: "product-42-v6"

~~~

If the client **retries the exact request with If-Match v5**, the precondition may no longer hold:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/version-conflict",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "Resource ETag no longer satisfies the condition."
}
~~~

**204 on the first call and 412 on the retry does not negate PUT's idempotency.** The retry writes nothing further, and the desired state may already have been reached. However, from status 412 **you cannot be sure it was this client's retry that created v6**: another writer may have modified the resource. The client must re-GET, compare state, and resolve conflicts according to business rules.

### If-Match Does Not Replace Idempotency-Key for Payment POSTs

A payment command may combine:

- **If-Match/expectedVersion** to verify the order state has not changed;
- **Idempotency-Key** so the same payment creation intent does not run twice;
- **Unique business reference/ledger constraint** to protect long-term financial effects;
- **Provider idempotency/reconciliation** to protect across system boundaries.

These mechanisms **complement** one another; they cannot replace each other by default.

## 14. HTTP Status on Retry: Read Meaning Instead of Comparing Bytes

| First Call | Subsequent Call | Can It Still Be Idempotent? | What to Check |
|---|---|---|---|
| New PUT: **201** | Repeated PUT: **200/204** | **Yes** | Same target and desired resource state |
| DELETE: **204** | Repeated DELETE: **404** | **Yes** | Resource remains removed; nothing else deleted |
| PUT with If-Match: **204** | Retry same condition: **412** | **Yes** | Precondition v5 no longer holds; no further write performed |
| GET: **200** | GET after external change: **404** | **Yes** | GET requested no side effect; another actor may have deleted the resource |
| OPTIONS: **200** | OPTIONS: **204** | **Yes** | No requested business state change |
| POST + key: **201** | Retry: stored **201** | **Yes under application contract** | Only one resource created; response replay is an API design choice |
| POST + key: **202** | Retry: **200** with completed state | **Yes under application contract** | Only one operation; execution stage progressed |
| POST without key: **201** | Re-POST: **201** with new ID | **Usually no** | Creates two business resources if those are two executions |
| PATCH increment: **200** | PATCH increment: **200** | **No** if incremented twice | Identical status, yet intended effect was doubled |

**Avoid reverse fallacies:** Different responses do not automatically mean non-idempotency, and **identical responses** do not automatically mean safety. A server returning the same `{"success":true}` JSON for two charge calls while actually charging twice still fails business idempotency expectations.

### Do Not Rely on 2xx Status Alone as Proof of Deduplication

Clients should verify **business ID, operation state, amount, ledger reference, and permission scope**. For commands accepted asynchronously via **202**, subsequent execution details may evolve; retrying with the same key must not spawn an additional independent job.

## 15. Client-Side Retry Policy: The Method Is Only the Starting Point

### When Can a Client Automatically Retry?

RFC 9110 notes that a client **should not automatically retry** a request with a non-idempotent method unless it has a way of knowing the actual semantics are idempotent, or has evidence that the initial request was not applied. Proxies **must not automatically retry** non-idempotent requests arbitrarily.

A pragmatic strategy:

1. Classify the request: **safe/idempotent**, or **non-idempotent with a key and verified dedupe guarantees**.
2. On **timeout or connection drop**, classify the outcome as **unknown**—do not automatically mark it FAILED.
3. On **429/503**, honor a valid `Retry-After`; retry only while budget remains and the request is retry-safe.
4. On transient failures like certain **502/503/504** responses, apply **exponential backoff with jitter**; do not retry all 4xx responses.
5. Enforce **max attempts, overall deadline, concurrency limit**, and a **retry budget** to cap total retry load.
6. For side-effecting POSTs, keep the same **Idempotency-Key** and intent-identifying fields; never generate a new key per attempt.
7. If the deadline expires, return an **unknown state** and switch to GET operation status / reconciliation as needed; avoid reporting "definitely failed".

~~~text
sendWithRetry(request, deadline, maxAttempts):
    assert request is safe-to-retry under documented contract
    stableIntentKey = request.idempotencyKey

    for attempt in 1..maxAttempts:
        responseOrError = send(request with stableIntentKey)

        if responseOrError is terminal success or non-retryable failure:
            return responseOrError

        if responseOrError is ambiguous:
            if operationStatusEndpointExists():
                state = queryIntentByKeyOrOperationId()
                if state is terminal:
                    return state

        if attempt == maxAttempts or deadline exceeded:
            return UNKNOWN_OR_RETRY_EXHAUSTED_WITH_RECOVERY_INSTRUCTIONS

        wait = computeRetryAfterOrBoundedBackoffWithJitter()
        if wait would exceed deadline:
            return UNKNOWN_OR_RETRY_EXHAUSTED_WITH_RECOVERY_INSTRUCTIONS
        sleep(wait)
~~~

Pseudocode does not replace a real HTTP client library. Never call `sendWithRetry` for an arbitrary POST merely because a header named **Idempotency-Key** is present; the server must genuinely **support and enforce** that contract.

### Sample Backoff

With base delay `D0=1s` and ceiling `Dmax=16s`, pre-jitter steps are `1, 2, 4, 8, 16` seconds:

\[
D(n)=\min(D_{\max}, D_0 \times 2^{n-1}).
\]

**Jitter** prevents multiple clients from retrying simultaneously. If `Retry-After` specifies the **earliest allowed time** to resend, do not apply jitter that causes the client to send **earlier** than that mark. Backoff controls load, while idempotency controls duplicate effects; **both are needed**.

### Stopping Conditions

Stop retrying immediately when:

- The payload fails schema or validation that cannot self-heal;
- The API rejects due to permissions **401/403** requiring authentication/authorization steps;
- The order is already in a terminal state and the request is a business conflict;
- The key has expired, dedupe is no longer active, and there is no way to determine the outcome;
- Retrying would exceed the deadline/SLO or create unacceptable load.

## 16. Java/Spring: Illustrating Idempotent-Effect Design

### 16.1. PUT with a Deterministic Target URI

In Spring MVC, you can write a controller:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record PreferenceRequest(String theme, boolean emailNotifications) {}

@RestController
@RequestMapping("/api/preferences")
class PreferenceController {
    private final PreferenceService service;

    PreferenceController(PreferenceService service) {
        this.service = service;
    }

    @PutMapping("/{userId}")
    ResponseEntity<Void> replace(
            @PathVariable String userId,
            @RequestBody PreferenceRequest request) {

        // Service must verify ownership/permissions before writing.
        boolean created = service.replaceToDesiredState(userId, request);
        if (created) {
            return ResponseEntity.status(HttpStatus.CREATED).build();
        }
        return ResponseEntity.noContent().build();
    }
}
~~~

This is an illustrative snippet: **PreferenceService** is application-defined and must handle transactions, authorization, validation, and the unique `userId` key. The preference state after two identical PUTs is the same, while returning **201** and **204** differently is normal.

**Subtlety:** If `replaceToDesiredState` automatically increments a counter or sends an email on every successful PUT, re-evaluate the intended effect; the **PUT** method name does not turn a buggy implementation into an idempotent one.

### 16.2. POST with Idempotency-Key and Transaction

A payment creation API may require the header:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record PaymentRequest(String orderId, long amount, String currency) {}
record PaymentResponse(String paymentId, String state) {}

@RestController
@RequestMapping("/api/payments")
class PaymentController {
    private final PaymentApplicationService service;

    PaymentController(PaymentApplicationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<PaymentResponse> create(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody PaymentRequest request) {

        // identity/tenant must come from a trusted security context.
        PaymentOutcome outcome = service.handleCreate(
                key, request);
        return ResponseEntity.status(outcome.status())
                .body(outcome.body());
    }
}
~~~

**PaymentApplicationService** and **PaymentOutcome** are application abstractions, not built-in framework classes. The controller only delegates; deduplication guarantees live in **service + database + provider**. Production requires authentication, tenant scoping, key formatting, payload validation, replay protection, timeouts, and error state handling.

### 16.3. Transactional Claim in the Service

A database-backed service can be structured as:

~~~text
@Transactional
claimIntent(tenant, operation, key, fingerprint):
    INSERT idempotency_record if absent
    if conflict:
        SELECT existing
        compare fingerprint
        return COMPLETED / IN_PROGRESS / MISMATCH
    INSERT payment_intent with unique business reference
    INSERT outbox event with stable event id
    COMMIT
    return NEW_OPERATION

dispatchPaymentAfterCommit(operationId):
    load status and attempt ownership safely
    call provider using stable downstream idempotency key
    reconcile unknown outcomes
    persist result + publish completion via outbox
~~~

**Do not hold a database transaction open while waiting on a PSP over the network** in this straightforward architecture; doing so locks rows, exhausts connection pools, and still does not turn two systems into one atomic transaction. Persisting the intent durably, executing after commit, and using recovery/outbox is usually far easier to operate.

### 16.4. Deduplication Requires More Than @Transactional

The `@Transactional` annotation enforces transaction boundaries as configured, but **does not automatically serialize two competing requests with the same idempotency key**. You need uniqueness constraints, atomic claims, appropriate transaction isolation, and conflict/in-progress strategies. Across multiple nodes, a Java `synchronized` block protects only **one JVM**, not the entire cluster.

### 16.5. Data to Persist and Lifecycle Management

- Business ID and operation state;
- Scope, key, fingerprint;
- Response/result if the contract chooses replay;
- Timestamps, TTL/retention, terminal errors, or recovery guidance;
- Version/lease/fencing for takeover handling;
- Correlation/request ID for tracing, never in place of an intent key;
- Provider/ledger reference evidence for reconciliation.

If persisting response bodies, avoid PII/secrets, cap sizes, and define policy when representations contain mutable fields. An API that **replays old responses** must clarify that this is a snapshot of the intent's outcome, not the latest resource state.

## 17. Describing the Contract in OpenAPI 3.1

~~~yaml
openapi: 3.1.0
info:
  title: Payments API
  version: 1.0.0
paths:
  /api/payments:
    post:
      summary: Create a payment intent with retry protection
      description: >
        Each Idempotency-Key represents one intent within the tenant scope
        and payment-creation operation. Retrying with the same key and payload
        does not create an additional payment. Retention and in-progress behavior
        must be published in integration documentation.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Unique key for one payment intent; keep constant across retries.
            Do not reuse with a different payload.
          schema:
            type: string
            minLength: 1
            maxLength: 200
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, amount, currency]
              properties:
                orderId:
                  type: string
                amount:
                  type: integer
                  minimum: 1
                currency:
                  type: string
                  example: VND
      responses:
        '201':
          description: Payment intent created for the first time
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PaymentResult'
        '200':
          description: Existing intent outcome per retry policy
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PaymentResult'
        '202':
          description: Operation accepted and still processing
        '400':
          description: Invalid request or missing required key
        '409':
          description: Same key currently in progress, or key conflict per contract
          content:
            application/problem+json:
              schema:
                type: object
        '422':
          description: Key reused with an incompatible payload
          content:
            application/problem+json:
              schema:
                type: object
        '429':
          description: Rate limit exceeded; may include Retry-After
        '503':
          description: Temporarily unable to accept safely
components:
  schemas:
    PaymentResult:
      type: object
      required: [paymentId, state]
      properties:
        paymentId:
          type: string
        state:
          type: string
          enum: [PENDING, SUCCEEDED, FAILED]
~~~

**This is an illustrative contract example.** Codes **200/201/202/409/422**, retention, in-progress handling, and replay semantics must be implemented exactly as documented; no universal HTTP standard mandates that every idempotency-key service follow this exact schema.

**Tip:** Add **GET /api/payments/{paymentId}** or **GET /api/operations/{id}** so clients can distinguish **PENDING/SUCCEEDED/FAILED** after a timeout without creating a new intent.

## 18. Testing What Matters: Assert Side Effects, Not Just Responses

### Contract Test Matrix

| Scenario | What Must Be Proven |
|---|---|
| PUT creating an absent resource | First call may return 201, next 200/204; single resource ID |
| Repeated DELETE | Target remains removed across all calls; no other resources deleted |
| Assignment PATCH | Sending the same patch does not multiply business effects |
| Increment PATCH | Without dedupe, test shows double increment; do not mislabel as idempotent |
| POST without key | API documents risk or rejects when key is required |
| POST same key, same payload | One business record/ledger effect; response matches contract |
| POST same key, different payload | Rejected; no second write occurs |
| Two concurrent POSTs with same key on two instances | Exactly one owner, one business intent |
| Crash after claim before side effect | Safe recovery; never stuck in PROCESSING indefinitely |
| Crash after provider success before DB result | Reconcile or provider dedupe; no second charge |
| Duplicate outbox publish | Worker handles redelivery without duplicating effect |
| Out-of-order events | Business state is not downgraded nor overwritten by stale results |
| PUT with If-Match v5 now at v6 | Subsequent call may return 412; no extra update occurs |
| Timeout/lost response | SDK retains key, queries status, never mints a new key |
| Retry-After and 429 | Client waits, uses jitter/budget, avoids retry storms |
| Idempotency record TTL expired | Do not claim safety if business uniqueness is no longer enforced |
| Tenant A uses Tenant B's key | No shared results/state or data leakage |
| Gateway 5xx, proxy duplicates | Retry contract protected at the business layer |

### Timeline-Based Failure Testing

~~~mermaid
sequenceDiagram
    participant T as Test Client
    participant A as API instance A
    participant B as API instance B
    participant D as DB
    T->>A: POST same key K
    T->>B: POST same key K (concurrent)
    A->>D: Atomic claim K
    B->>D: Atomic claim K
    D-->>A: Claim success
    D-->>B: Conflict / existing state
    A->>D: Create business intent + outbox
    B-->>T: In-progress or contract status
    A-->>T: Operation result
    Note over T,D: Assert only one intent and one related effect exist
~~~

Do not stop a test simply because both HTTP responses returned "valid" status codes. Verify **database row counts, unique business references, ledger entries, provider charge counts, outbox event IDs, and final state**. If a real provider cannot be observed in tests, use a mock/stub **with a side-effect counter** and fault injection to drop responses after success.

### MockMvc Example for PUT

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Illustrative test body; requires real fixtures, principal, and service in the app.
var payload = """
        {"theme":"dark","emailNotifications":true}
        """;

mvc.perform(put("/api/preferences/u-7")
        .contentType("application/json")
        .content(payload))
    .andExpect(status().isCreated());

mvc.perform(put("/api/preferences/u-7")
        .contentType("application/json")
        .content(payload))
    .andExpect(status().isNoContent());

// Assert preference state is only dark/true, with no duplicate records.
// If there are other side effects, assert exact valid execution counts per intent.
~~~

This snippet is an **illustrative test body**, not a standalone JUnit class. In a Spring Security environment, supply a valid user/token; if the system returns 200 on repeated PUTs, adjust assertions to match the contract.

### Operational Metrics to Track

| Metric | Meaning |
|---|---|
| **Idempotency key hit/miss/reused-with-different-payload** | Are client retries behaving properly or misconfigured? |
| **Concurrent claim conflict rate** | Are retry storms or races hitting the same intent? |
| **PROCESSING age and recovery count** | Are operations getting stuck after crashes? |
| **Downstream duplicate suppression** | How many duplicates did the PSP/consumer prevent? |
| **Ledger uniqueness violations** | Are business effects ever being duplicated? |
| **Retry attempts per intent and backoff** | Is the system experiencing a retry storm? |
| **Outbox backlog/DLQ** | Are side effects waiting or failing to complete? |
| **Unknown outcome count and reconciliation lag** | How many transactions require lookup to resolve? |

Never store raw idempotency keys or sensitive user IDs as high-cardinality metric labels. For debugging, use properly access-controlled structured logs and correlation IDs.

## 19. Case Study: Ticket Payments During a Flash Sale

### Hypothetical Context

A ticketing platform handles 2,000 requests/second during an on-sale drop. Users click buy and pay through a third-party provider. Mobile apps may retry on weak networks; the API gateway also has retry policies for upstream failures. An order flows through:

~~~text
Mobile → API Gateway → Booking API → DB + Outbox → Worker → Payment Provider
                                            ↓
                                         Ticketing
~~~

**Business requirement:** a valid `purchaseIntentId` must never issue two tickets or collect two payments due to technical retries; buyers must still be allowed to create a **new purchase intent** when they genuinely want more tickets and inventory remains.

### Recommended Design

1. When the user confirms purchase, the client creates an **Idempotency-Key K** for the **purchase intent**.
2. Booking API authenticates the account, verifies scope, and writes **intent K** along with reservation data and required events in one transaction.
3. Backend enforces a unique business reference for `purchaseIntentId`; validates inventory/reservation rules using transactions or suitable concurrency controls.
4. Relay publishes jobs with a stable `eventId`; workers receiving duplicates still coordinate only **one intent**.
5. Workers use a stable **provider idempotency reference**; if the provider times out, look up status before recharging.
6. Ticket issuance has a **unique constraint** tied to the purchase intent or booked ticket count—never rely on consumer ACKs alone to prevent duplicate issuance.
7. Clients have a GET intent-status endpoint; if it shows PENDING, **do not mint a new key just to avoid waiting**.
8. Alert on stuck operations, PSP discrepancies, duplicate suppression, outbox lag, and DLQ depth.

### Guarantees That Must Be Explicitly Stated

- **HTTP idempotency:** retrying the same request does not create an extra purchase intent within the retention window.
- **Business uniqueness:** one purchase intent has the exact ticket count and total amount.
- **External side effects:** payment and ticket issuance are deduplicated/reconciled by reference.
- **Consistency:** a 202 response means accepted, not paid; final success is backed by authoritative data.
- **Retention:** if an old key exceeds its TTL, business IDs still protect long-term effects or clients are guided to look up status.

### Incident Scenario

The payment provider charges the card, but Booking API receives a timeout. If the application immediately submits a new payment with a new reference, the customer may be double-charged. The correct handling is to **mark the state as unknown**, query the PSP by stable reference, update the DB after reconciliation, and issue tickets only once payment is verified. If the PSP lacks a sufficiently reliable inquiry API, a manual reconciliation workflow is required—never fabricate failure or success.

## 20. Applied Exercise and Suggested Answers

An article-management API exposes:

- **PUT /api/articles/a-91** with fixed body `{"title":"REST","published":true}`.
- **DELETE /api/articles/a-91**.
- **PATCH /api/articles/a-91** to **`viewCount += 1`**.
- **POST /api/articles/a-91/comments** creates a new comment with a server-generated ID.
- **POST /api/invoices** issues an invoice, requiring **Idempotency-Key**.

### Questions

1. PUT sent twice: first returns 201, second returns 204. Does this violate idempotency? Why?
2. DELETE returns 204 first, 404 second. Does this violate idempotency? Why?
3. PATCH `viewCount += 1` sent twice returns identical 200 sample bodies. Is it idempotent?
4. Two POST comment calls have identical bodies because the user intentionally posted the same comment twice. Should you dedupe purely by payload hash?
5. Client sends `POST /api/invoices` with key `K1` and payload A, times out; retries with key `K1` and payload B. What should the server do?
6. Two API instances receive key `K2`, same payload, simultaneously. Why is `SELECT ...` followed by `INSERT` insufficient? Propose a fix.
7. The server committed an invoice, but the response was lost. How can the client learn the outcome without creating a new invoice?
8. A PUT with `If-Match: "v8"` succeeds, then a verbatim retry receives 412. Is it idempotent, and what must the client verify?
9. Propose at least **six failure/contract tests** and **five metrics**.

### Reference Answers

**Q1:** No violation. Both PUT calls on the same target and representation leave the article with `title=REST`, `published=true`. **201 → 204** reflects the resource's differing state prior to each call; HTTP idempotency does not require identical responses.

**Q2:** No violation. After one or more DELETEs, the target no longer exists. **204 → 404** can be valid even though the client needs another channel to learn the historical outcome of the first intent.

**Q3:** No. Incrementing `viewCount` twice adds two, so the **intended effect** differs from a single call, even if both HTTP responses return 200 with identical response text.

**Q4:** No. Two intentionally identical comments are still two separate intents. A payload hash cannot replace an **intent-identifying key**; if the client retries a single intent due to a timeout, it needs a stable key for that intent.

**Q5:** Reject per the **key reused with different request** contract—for example 422 or 409—without applying payload B or running additional business logic. The client must use a new key when genuinely creating a different intent.

**Q6:** Both nodes could read "not found". Use a **unique constraint or atomic insert-if-absent**, coordinating claims and transactions on the same scope/key; only the owner executes side effects while the other node reads state or waits.

**Q7:** Retry with the same key to retrieve the stored result/operation status, or call **GET /api/invoices/{id}** / **GET /api/operations/{id}**. If the downstream outcome is unclear, reconcile rather than creating a new invoice with a different key.

**Q8:** Still idempotent: the first PUT moved v8 to v9, and on retry `If-Match: "v8"` no longer matched, returning 412 with no further writes. However, 412 could have been caused by another writer, so the client must read the current state/version to verify whether its intent was achieved.

**Q9:** Tests: PUT 201/204, DELETE 204/404, PATCH increment, two POSTs same key, same key different payload, multi-pod concurrency, crash after provider success, timeout/lost response, outbox duplicate, TTL expiry, and tenant scope. Metrics: dedupe hits, key mismatch, in-progress age, duplicate business effects, retry attempts/intent, PSP reconciliation lag, 409/412 counts, and DLQ depth.

### Self-Assessment Rubric

| Competency | Max Points | Passing Criteria |
|---|---:|---|
| Defining intended effect vs. response variability | 25 | Does not confuse idempotency with identical status/body |
| HTTP methods and conditional updates | 20 | Correctly analyzes PUT/DELETE/PATCH/POST/If-Match |
| Idempotency-Key and concurrent deduplication | 25 | Covers scope, fingerprint, atomic claim, TTL/recovery |
| Retries and distributed behavior | 20 | Understands unknown outcomes, outbox, provider/reconciliation |
| Testing and observability | 10 | Measures business effects, race errors, recovery time |

## 21. Anti-Patterns and Pre-Deployment Checklist

| Anti-Pattern | Why It Is Wrong | Fix |
|---|---|---|
| "Idempotent = responses must match identically" | Incorrect under HTTP semantics | Compare **intended effect**, not byte-identical bodies |
| "DELETE returns 404 on retry, so it's not idempotent" | Confuses response status with resource state | Check whether the association remains removed |
| "PUT is idempotent, so any implementation is safe" | Method label does not guard faulty side effects | Check business logic, events, unique constraints |
| Using GET to charge payments or delete | Violates safe semantics | Use an appropriate method/contract |
| Generating a new key on every POST retry | Loses recognition of the same intent | Keep the same key until outcome is known or policy ends |
| Deduplicating solely by payload hash | Two distinct intents can share a payload | Use a separate business intent ID/key |
| Checking key with SELECT then INSERT after side effect | Race allows two nodes to execute concurrently | Atomic claim/uniqueness before side effect |
| Using `synchronized` in one pod as a distributed lock | Multiple instances still contend | Shared transactional coordination |
| Relying on a 1-minute Redis TTL for permanent duplicate-charge protection | Expired key allows new transactions | Durable business uniqueness and reconciliation |
| Calling provider again after timeout with a new reference | Can double-charge | Downstream idempotency and reconciliation |
| Treating broker ACK as exactly-one business effect | Messages can redeliver; consumers can crash | Idempotent consumers and unique business references |
| Returning fake 200/201 success while still PROCESSING | Misleads clients on outcome | Return 202/operation state or real outcome per contract |
| Retrying all 4xx and all POSTs indefinitely | Causes load spikes and repeated side effects | Error classification, retry budgets, backoff, and deadlines |
| Returning the same response while running side effects twice | Matching bodies do not prove safety | Assert ledger/provider/business results |
| Logging raw idempotency keys/sensitive tokens publicly | Security and cardinality risks | Scope, mask, and restrict audit logs |

### Practical Checklist

- [ ] Clearly defined the **requested business effect** and boundary for measuring idempotency.
- [ ] Do not confuse **safe**, **idempotent**, **cacheable**, and **retryable**.
- [ ] HTTP methods match semantics: GET performs no writes; PUT/DELETE do not duplicate intended effects.
- [ ] Tested **varying responses**: PUT 201/204, DELETE 204/404, If-Match 204/412.
- [ ] Non-idempotent side-effecting POST/PATCH operations are protected by an idempotency key or appropriate business reference.
- [ ] Keys have **tenant/principal/operation scope** and a defined fingerprint; differing payloads are rejected.
- [ ] Concurrent duplicates use **atomic claim + unique constraint**, never check-then-insert.
- [ ] Strategy defined for **PROCESSING/COMPLETED/FAILED/RECOVERY**, TTL, and post-expiration behavior.
- [ ] Side effects to PSPs, email, ledgers, or brokers are protected/reconciled **at those exact boundaries**.
- [ ] Transactions and outbox prevent losing business intent, and consumers tolerate at-least-once delivery.
- [ ] Clients retry with the **same key**, apply retry budgets/backoff/jitter, and stop appropriately on unknown outcomes.
- [ ] HTTP statuses/Problem Details reflect real state; **202** is never presented as completed.
- [ ] OpenAPI documents the key header, retention, in-progress handling, mismatches, result/status lookup, and codes.
- [ ] Contract/failure tests assert **business invariants and side effects**, not just HTTP responses.
- [ ] Metrics and alerts cover duplicates, stuck operations, provider reconciliation, retry storms, and cross-tenant leakage.

**Key takeaway:** Idempotency in HTTP **measures the intended effect** of multiple identical requests, without requiring every call to return the same status or body. Achieving safe retries in practice—especially for payment POSTs and distributed workflows—requires **stable intent identity, uniqueness constraints, recovery, and end-to-end reconciliation**; you cannot replace them with a single header or an "API is idempotent" claim.

### Reference Specifications

- **RFC 9110 — HTTP Semantics:** safe/idempotent methods, PUT, DELETE, conditional requests, and automatic retries.
- **RFC 5789 — PATCH Method for HTTP:** PATCH is not idempotent by default, though specific cases can be designed idempotently.
- **RFC 6902 — JavaScript Object Notation (JSON) Patch:** semantics of add/remove/replace/test.
- **RFC 9457 — Problem Details for HTTP APIs:** structured error representation.
- **OpenAPI Specification 3.1:** headers, responses, and schemas for retry contracts.
- **Spring Framework / Spring Boot:** controller method mapping, transaction boundaries, optimistic locking, and exception handling.
