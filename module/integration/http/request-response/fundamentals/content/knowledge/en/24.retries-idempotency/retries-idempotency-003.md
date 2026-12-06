# Method Idempotency and Business Operation Idempotency

## Lesson Objectives

After this lesson, you can:

1. Define **idempotency** accurately in HTTP semantics and distinguish it from **safe methods**, retries, identical responses, and *exactly-once* guarantees.
2. Explain why `GET`, `HEAD`, `PUT`, and `DELETE` have different standard properties from `POST` and `PATCH`; evaluate cases where an API **misimplements method semantics**.
3. Distinguish **HTTP method idempotency** from **business operation idempotency** such as creating an order, recording a payment, issuing a ticket, or sending a notification.
4. Analyze when repeating the same request alters data, when it only alters the HTTP status, and when a lost response leaves the business outcome **uncertain**.
5. Describe how to design `Idempotency-Key`, server-side deduplication, payload binding, result storage, concurrent request handling, TTL, and out-of-database side effects.
6. Use `If-Match`, `ETag`, and conditional creation to avoid concurrent overwrites without confusing them with idempotency.
7. Build an explainable test matrix and retry policy grounded in HTTP semantics and the API contract.

This lesson belongs to the **Retries and Idempotency** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the HTTP request–response lifecycle—spanning URLs, methods, status codes, headers, bodies, protocol versions, and connections—a lost response forces the client to consider retrying. **Choosing the right idempotency mechanism prevents transport failures from becoming business failures.**

> **Most important distinction:** HTTP may define a *method* as idempotent, yet an API **must still implement those semantics correctly**. Conversely, an operation using `POST` is not guaranteed idempotent by HTTP by default, yet **can still be designed to be idempotent by the application** through operation identifiers and server-side deduplication.

---

## 1. Opening Problem: Response Lost, Order Already Created

Consider a client calling an API:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Suppose the server creates order `orderId=101` and commits successfully. Just as it sends the `201 Created` response back to the client, the connection drops:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Orders API
    participant D as Database
    C->>S: POST /orders: sku BOOK-42
    S->>D: INSERT order 101
    D-->>S: COMMIT OK
    S--xC: 201 Created lost on network
    Note over C: Client only sees read timeout
    C->>S: Retry POST /orders same JSON
    S->>D: INSERT order 102
    D-->>S: COMMIT OK
    S-->>C: 201 Created: order 102
```

The client wanted **one** order, yet the server may create **two**. Matching method, URI, and JSON **do not make a `POST` request idempotent on their own**.

This problem has two layers to separate:

- **HTTP layer:** The `POST` method carries no default idempotency guarantee; a client cannot rely on the method name to automatically retry safely.
- **Business layer:** The application can specify that "one logical placement command must create only one order" and implement duplicate detection to uphold that rule.

Understanding only one layer is not enough. We will examine both and connect them to network errors and retry policies.

## 2. Exact Definition: What Effect Does Repeating an Operation Have?

In HTTP semantics, a request method is **idempotent** if the **intended** effect on the server of multiple **identical** requests is the same as that of a single request.

Picture a state-setting operation:

```text
Set state A = "active"

Call 1: A = "active"
Call 2: A = "active"
Call 3: A = "active"

Final intended effect: A remains = "active".
```

Contrast that with an increment operation:

```text
Increment counter by 1

Call 1: counter = 1
Call 2: counter = 2
Call 3: counter = 3

Final intended effect changes after every call.
```

This is the difference between **setting a target state** and **performing a relative change**.

### Idempotency Does Not Mean Everything Is Identical

Four claims are frequently confused:

| Claim | Required by idempotency? | Why? |
| --- | --- | --- |
| Equivalent intended target state after multiple identical requests | **Yes**, by definition of idempotency | That is the core property |
| Identical response status on every call | **No** | `PUT` can return `201` then `200`; `DELETE` can return `204` then `404` |
| Identical response body on every call | **No** | Timestamps, metadata, or representations may change |
| Server produces no extra logs, metrics, or technical side effects | **No** | Side effects not **requested by the client** can still happen |
| System guarantees exact once-only physical execution across all services | **No** | *Exactly once* is broader than HTTP idempotency |

Always clarify **which intended effect** is under consideration. If a `PUT` endpoint sends an extra email on every call and that is part of the user-requested outcome, the operation may **no longer maintain idempotent semantics in practice**, even though the URL uses `PUT`.

### Mathematical Idempotency Is Only a Supporting Analogy

An assignment can be modeled as:

```text
set(x, value) then set(x, value) -> same target state
```

Relative addition:

```text
increment(x, 1) then increment(x, 1) -> x increases twice
```

However, HTTP is a protocol acting on **resources and application behavior**, not merely arithmetic on a number. You must consider business constraints, emails, payment gateways, audits, event ordering, and concurrency.

## 3. Safe Methods Differ from Idempotent Methods

**Safe** means method semantics request only information retrieval, not state changes as a primary effect. **Idempotent** means repeating identical requests has an equivalent intended effect.

| HTTP method | Safe per HTTP | Idempotent per HTTP | Implementation notes |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Must not assign payment creation or data deletion as client-intended behavior on GET |
| `HEAD` | Yes | Yes | Same as GET without response content |
| `OPTIONS` | Yes | Yes | Used to query communication options; not a write API |
| `TRACE` | Semantically yes | Yes | Often disabled for security risks; should not necessarily be enabled |
| `PUT` | No | Yes | Sets/replaces target resource state per method semantics |
| `DELETE` | No | Yes | Removes association/state of target resource; status on repeat may vary |
| `POST` | No | **Not by default** | Behavior depends on target resource logic |
| `PATCH` | No | **Not by default** | Some patches are idempotent, others are not |

### Relationship Between the Two Properties

Among the standard HTTP methods above, all safe methods are idempotent. The reverse is false: `PUT` and `DELETE` are **not safe** because they request state changes, yet they remain **idempotent** by semantics.

Example:

```http
GET /accounts/42 HTTP/1.1
Host: api.example.test
```

`GET` is understood as retrieving the account representation. If an application exposes a URL like:

```http
GET /accounts/42/debit?amount=100 HTTP/1.1
Host: api.example.test
```

to **actually debit money**, it violates `GET` safe semantics. Browsers, proxies, bots, or caches may automatically fetch, prefetch, check links, or retry; behaviors valid for GET become dangerous if GET performs writes.

**Do not use GET merely because it is easy to invoke in a browser if it performs state-changing business actions.**

## 4. `PUT`: Idempotent Because It Expresses Desired State

Suppose a client wants to set a profile's display name:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan","locale":"vi"}
```

If the endpoint correctly implements `PUT` semantics, repeating this exact request sets the profile to the same representation or equivalent state.

| Attempt | Hypothetical outcome | Target state |
| --- | --- | --- |
| 1 | `200 OK` | `displayName="Lan"`, `locale="vi"` |
| 2 | `204 No Content` | Still `displayName="Lan"`, `locale="vi"` |
| 3 | `204 No Content` | Still `displayName="Lan"`, `locale="vi"` |

**Statuses do not have to match.** Yet for retries to make sense, new attempts must express **the same target state**, without mutating data or parameters between attempts.

### When Can `PUT` Create a Resource?

`PUT /profiles/42` can create a resource if the target URI does not exist yet and the server permits creation at that URI. The first call may return:

```http
HTTP/1.1 201 Created
Location: /profiles/42
```

The second call may return `200` or `204` because the resource now exists. Idempotency still holds because the final target state is one profile at that URI.

### A Caveat About Setting Target State

Suppose the server emits an event after updating a profile. If every identical `PUT` emits an **"update complete" email** to the user, check whether that is a requested business effect. If so, repeating the request can produce an unintended user experience.

Remedies:

- Emit events only when **an actual state change occurs** if consistent with the contract.
- Tie events to committed versions/states and use deduplication.
- Never assume the method name guarantees all downstream side effects happen only once.

## 5. `DELETE`: Idempotent Does Not Mean "Succeeds Identically Every Time"

Request:

```http
DELETE /documents/42 HTTP/1.1
Host: api.example.test
```

Common scenario:

```text
Attempt 1: DELETE /documents/42 -> 204 No Content
Attempt 2: DELETE /documents/42 -> 404 Not Found
```

Two different status codes, yet the **final condition**—"the document is no longer available at that URI"—is equivalent. HTTP idempotency speaks to intended effects, not forcing the server to mimic `204` every time.

### Notes on Deletion Business Logic

A system may perform:

- **Soft delete:** mark `deleted=true`.
- **Hard delete:** remove data.
- **Delete queue:** enqueue deletion request for asynchronous processing.
- **Cascade delete:** delete related data per business rules.

These approaches must still ensure repeated identical delete requests **do not trigger extra unwanted intended effects**. For example, if each repeated `DELETE` triggers a new refund request, the business design must deduplicate the refund effect.

### `404` After Retry Does Not Prove the First Attempt Failed

If the first attempt deleted the resource and the response was lost, a retry may receive `404`. The client should check the contract and resource state to verify whether the goal was reached, rather than assuming `404` automatically means every deletion failed.

## 6. `POST`: Behavior Depends on Application Logic

HTTP describes `POST` as submitting data for the target resource to **process** according to its own semantics. Consequently, **HTTP does not guarantee `POST` to be idempotent by default**.

### `POST` Creating a New Object

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Two identical requests can create `orderId=101` and then `orderId=102`. Do not retry automatically after a read timeout.

### `POST` Performing Read-Only Calculation per Contract

An application might use:

```http
POST /reports/calculate HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"formula":"subtotal + tax","subtotal":100,"tax":10}
```

and specify that the endpoint **only computes** without persisting data changes. The business operation can be idempotent or side-effect-free **even though the method is `POST`**. Still, clients should retry only when the contract confirms this behavior.

### `POST` Creating One Logical Job via Idempotency Key

An API can offer key-based deduplication for `POST /exports` so the same report export request does not spawn multiple jobs. This is **business-layer idempotency**, distinct from `POST` becoming idempotent under the HTTP standard.

### Unprotected `POST` Cannot Infer Safety from Identical Bodies

```text
Twice:
POST /payments
{"account":"A","amount":1000}

=> could be two separate transfers
```

Crucial point: **identical body bytes do not define identical business intent**. A user might genuinely intend to make **two identical payments**. Only the application and client know whether the second request is a **retry of the same operation** or **a new operation**. Therefore, operation identifiers typically must be generated **per intent**, rather than simply hashing the body and deduplicating all matching requests.

## 7. `PATCH`: Patch Contents May or May Not Be Idempotent

`PATCH` applies a set of partial modification instructions to a resource. **HTTP does not guarantee `PATCH` is idempotent by default**, though a patch document can be designed idempotently.

### `PATCH` Setting an Absolute Value

For example, a custom API patch operation:

```http
PATCH /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"set":{"locale":"vi"}}
```

If the contract states `set.locale="vi"` always sets the field to an absolute value, repeating it typically leaves the same intended state. This is a **property of the operation contract**, not the default meaning of every `PATCH` request.

### `PATCH` Performing a Relative Increment

```http
PATCH /counters/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"incrementBy":1}
```

Sending twice increments the counter twice. Not idempotent.

### JSON Patch and JSON Merge Patch

Specific patch formats follow their own rules:

| Format | Conceptual example | Idempotency |
| --- | --- | --- |
| JSON Patch `replace` at fixed path | Replace `/name` with `"Lan"` | Can be idempotent if conditions/paths cause no other side effects |
| JSON Patch `add` to end of array | Append a new element | Usually not idempotent as it can append multiple elements |
| JSON Patch `remove` | Remove a path | Retries may fail because path is gone; final effect may already hold |
| JSON Merge Patch setting field | Update a field's value | Often idempotent on data state when applying the same patch |
| Business patch "charge again" | Execute another payment | Not idempotent without deduplication |

**Do not decide `PATCH` retryability solely from media type or method name.** Inspect the instructions, resource version, side effects, and semantics published by the endpoint.

## 8. Method Idempotency Does Not Equal Business Idempotency

This is the central distinction of the lesson.

### Layer 1: HTTP Method Semantics

HTTP defines `PUT` and `DELETE` as idempotent, while `POST` and `PATCH` carry no default guarantee. These semantics help user agents, proxies, and clients assess **theoretical safety when repeating semantically identical requests**.

### Layer 2: Endpoint/Application Semantics

A specific API decides:

- Does `POST /orders` create a new order every time or process an identified operation?
- Does `PATCH /counter` set an absolute value or accumulate?
- Does `DELETE /booking` only delete a record or also trigger a refund workflow?
- Does `PUT /profile` truly set target state or emit an accumulating event?

This layer determines whether the operation is **actually business-idempotent**.

### Layer 3: Distributed Side Effects

An endpoint might write a single database record while also invoking:

- An external payment service.
- An email/SMS delivery system.
- A queue/job worker.
- A ticketing service.
- An inventory update service.

An operation that is "idempotent in a single database table" does not yet ensure **zero duplicate effects in secondary systems**.

| Question | Example | Which layer must solve it? |
| --- | --- | --- |
| Is the method defined as idempotent by HTTP? | `PUT` / `DELETE` | HTTP semantics |
| Does the endpoint allow repeating the same intent without multiplying results? | `POST` with key | Application contract |
| Do two concurrent requests create two records? | Race condition during dedup | Database/transaction |
| Does a worker send two emails on queue retry? | At-least-once delivery | Asynchronous system |
| Does a gateway timeout say whether payment committed? | `504` after POST | Multi-layer observability/reconciliation |

**Do not equate:** "idempotent HTTP method" with "business operations across the system never repeat side effects."

## 9. Idempotent, Retryable, At-Most-Once, and Exactly-Once Are Four Distinct Concepts

| Concept | Question answered | Does not automatically guarantee |
| --- | --- | --- |
| **Idempotent** | Does repeating the identical operation change the intended effect? | Does not prevent code from running multiple times |
| **Retryable** | Can it be resent safely/usefully under this error condition? | Not determined by method alone; needs error type, deadline, replayability |
| **At-most-once effect** | Within a scope/time window, is the logical effect applied no more than once? | Does not guarantee the operation succeeds even if requested |
| **Exactly-once** | Is there strictly one execution/effect within a defined system model? | Does not follow automatically from HTTP, a key, or a single DB transaction |

### Example with an Idempotency Key

An API might promise: **within 24 hours**, requests sharing the same account, endpoint, key, and valid payload will result in **at most one order created**. This is a **scoped and time-bounded** commitment.

It does **not** automatically guarantee:

- The request will definitely succeed.
- Email/SMS is delivered strictly once across all failures.
- The key never expires.
- Retrying after a week still recognizes the old operation.
- Every service in a distributed transaction commits atomically.

State the **guarantee scope** accurately. If using the term *exactly once*, define precisely what entity is counted and which transaction boundaries are protected.

## 10. `Idempotency-Key`: Identifying One Logical Operation

A common mechanism for `POST` is for the client to generate a **unique ID per intent** and send the same ID across attempts for that intent.

Example:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

{"sku":"BOOK-42","quantity":1}
```

If the response is lost, the client resends **the same key and same payload**:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

{"sku":"BOOK-42","quantity":1}
```

**Mandatory condition:** The API **actually documents and implements** this mechanism for the endpoint. Simply adding `Idempotency-Key` to a request does not make the server deduplicate.

### One Key per Intent

| Scenario | Reuse the key? | Reason |
| --- | --- | --- |
| Retry after timeout of the same order | **Yes** | Same logical operation |
| Client calls again after losing response for the same payment | **Yes** | Prevent creating a new payment |
| User wants to place **a new order** identical to the previous one | **No** | New intent; requires a new key |
| User edits quantity from 1 to 2 | **Do not reuse old key as a retry** | Payload/intent has changed |
| Two tabs submit two separate orders | **Do not share a key** | Independent operations must be distinguished |

Do not use a **hash of the body alone** as the idempotency key for all requests: two valid intents with identical bodies must still execute twice when the user wants both.

### Key Scope and Expiration

The API must document:

- Is the key scoped by **tenant/user/account**, method, and URI?
- How long is the key retained? For example, a 24-hour TTL is just **one possible policy choice**.
- How does the server behave if a key expires and the client retries late?
- What error status/schema rejects the same key with a different payload?
- What does an in-flight request return when a concurrent request arrives with the same key?
- How is the response from a successful attempt stored and returned on retry?

There is no single mandatory response status across all APIs: depending on the contract, a completed duplicate may receive the stored status/body or a representation of the existing resource; an in-flight duplicate may receive a conflict error or pending status. **The client must know the specific rules** rather than guessing from the header.

## 11. Server-Side Deduplication Must Handle Concurrency and Transactions

A flawed yet common implementation:

```text
if key does not exist:
    create order
    save key
else:
    return old result
```

If two requests with the same key arrive **concurrently**, both may check "does not exist" and both create orders. Non-atomic check-then-insert can cause deduplication to **fail precisely when retries overlap**.

### Operation State Design

Conceptual table example:

| Column | Meaning |
| --- | --- |
| `scope` | Tenant/account/endpoint or contract-defined scope |
| `idempotency_key` | Client-supplied operation identifier |
| `payload_fingerprint` | Digest of content/intent to catch invalid key reuse |
| `status` | `IN_PROGRESS`, `COMPLETED`, `FAILED` per policy |
| `business_resource_id` | Created order/payment ID |
| `response_status`, `response_body` | Result data replayable per contract |
| `created_at`, `expires_at` | Key lifecycle management |

The design can use a unique key like `(scope, idempotency_key)` in the database combined with transactions to **claim processing ownership**.

### Ideal Processing Flow

```mermaid
flowchart TD
    A[Receive POST with idempotency key] --> B[Normalize scope and fingerprint]
    B --> C{Claim key atomically}
    C -- New key --> D[Record IN_PROGRESS]
    D --> E[Execute business effect]
    E --> F[Commit result and status]
    F --> G[Return response]
    C -- Key exists --> H{Fingerprint matches?}
    H -- No --> I[Reject key reuse with different payload]
    H -- Yes --> J{Status}
    J -- COMPLETED --> K[Return recorded result per contract]
    J -- IN_PROGRESS --> L[Return pending/conflict or coordinate wait]
    J -- FAILED --> M[Apply API retry/failure rules]
```

This is a **design model**. Real implementations must handle transaction isolation, crash recovery, deadlocks, timeouts, TTL, and abandoned in-progress records.

### Why Must Keys Be Claimed Atomically?

Two clients/connections can arrive with the same key:

```text
Request A: check key K -> not found
Request B: check key K -> not found
Request A: create order 101
Request B: create order 102
```

A **unique constraint** with transaction/locking or an atomic claim primitive prevents two requests from claiming ownership of the same key. Ensure **recording the operation marker and applying the business effect** are coordinated consistently; storing keys in a single instance's in-memory cache is insufficient across multiple instances.

### Key Exists but Operation Is Not Yet Complete

If a second request arrives while the first is still running, immediately returning a fake `201` as if finished is wrong. An API can:

- Return an in-progress status for the client to poll.
- Return a conflict error with a dedicated application error code.
- Wait briefly for the first result within a bounded timeout and respond accordingly.

Whichever option is chosen must be in the contract and respect deadlines; never lock resources indefinitely.

## 12. Idempotency in Distributed Systems: One Record Is Not Enough

Suppose an order service performs:

```text
1. Write order to database.
2. Deduct inventory.
3. Send payment request.
4. Send confirmation email.
```

If the server deduplicates `POST /orders` and creates only one order, yet the system has a queue that **redelivers messages** or a worker that retries on timeout, the following can occur:

- Confirmation email sent twice.
- Third-party payment receives two separate requests.
- Inventory deducted twice if unprotected.
- Webhook fired twice.

**Idempotency at an HTTP endpoint does not automatically extend to idempotency of the entire workflow.**

### Common Complementary Techniques

| Technique | Problem solved | Limitations |
| --- | --- | --- |
| **Unique constraint** | Prevents two records with the same business identifier | Must choose the right key and scope |
| **Idempotency record** | Recognizes retries of the same intent | Needs TTL, state, concurrency handling |
| **Transactional outbox** | Writes business state and events to publish in one DB transaction | Consumers must still tolerate redelivered messages |
| **Inbox/consumer deduplication** | Prevents reprocessing the same event/message ID | Requires persistence and valid scope |
| **Downstream idempotency key** | Lets payment providers recognize the same operation | Depends on third-party contract |
| **Reconciliation** | Confirms outcome when reliable response is absent | May require time and an authoritative state source |
| **State machine** | Enforces valid state transitions | Only as good as transition and concurrency design |

Message queues typically provide *at-least-once* delivery. If a consumer crashes after executing a side effect but before acking, the message can be redelivered. Thus, consumers must treat duplicate messages as a normal case to handle.

### Payment State Machine Example

```text
NEW -> PROCESSING -> SUCCEEDED
                  \-> FAILED
```

For the same transaction ID, a repeated request when the state is already `SUCCEEDED` must not trigger another charge. When in `PROCESSING`, it must not spawn a parallel transaction. For `FAILED`, the API must define whether retrying with the same key is allowed or requires a new operation; never assume a failure is always safe to retry.

### Do Not Turn the Problem into an Unverifiable *Exactly Once* Promise

In distributed systems, lost responses, crashes, broker retries, and external side effects create intervals of uncertain outcomes. A sound design typically aims for:

- **One verifiable business effect** per operation identifier.
- **Duplicate detection and ignoring** at every critical boundary.
- **Reconcilability** when systems diverge.
- **Clear scope and time-window guarantees**.

That is a much more realistic goal than merely claiming an "exactly-once HTTP API."

## 13. Idempotency and Conditional Updates: `ETag`, `If-Match`

Idempotency and **optimistic concurrency control** solve **two different problems**:

- **Idempotency:** Does repeating the same operation multiply its effect?
- **Concurrency control:** Does an operation overwrite someone else's changes based on stale state?

Suppose a client reads a profile:

```http
GET /profiles/42 HTTP/1.1
Host: api.example.test
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan"}
```

Client performs a conditional update:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"Linh"}
```

If the version has changed, the server returns:

```http
HTTP/1.1 412 Precondition Failed
ETag: "profile-v8"
```

`If-Match` requires a matching validator before applying the change, preventing overwriting another update. It is **not an idempotency key**.

### Lost Success Response Scenario

Suppose the first `PUT` **succeeded**, changing the ETag to `"profile-v8"`, but the client never received the response. Retrying unchanged with `If-Match: "profile-v7"` may return `412`.

This **does not negate `PUT` idempotency**. It indicates the initial precondition no longer matches. The client should:

1. Fetch the current representation and ETag.
2. Check whether the desired state was already achieved.
3. If not, resolve the potential concurrent update.
4. Send a new request only per application policy.

Do not conclude `412` means the first attempt failed to write data.

### Creating a Resource "Only If Absent"

An API may use:

```http
PUT /documents/client-id-123 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"title":"Report"}
```

`If-None-Match: *` can act as a condition "create only if the URI has no current representation." If the initial creation succeeds and the response is lost, a retry may receive `412` because the resource now exists. The client must verify the resource matches its intent; **do not equate `412` with failure of the initial creation**.

**Distinction:** Client-chosen URI + conditional creation can prevent duplicates by URI, whereas an idempotency key identifies a `POST` operation where the server assigns the URI. Both patterns can be used independently or combined.

## 14. When Retrying: Method Evidence or Business Evidence?

An HTTP client should only retry automatically and responsibly when sufficient conditions hold.

### Case 1: Request Method Is Inherently Idempotent

For `GET`, `PUT`, `DELETE`, HTTP defines idempotent semantics. If the application adheres to those semantics, the client can consider retrying on transient errors when the body is replayable and deadline remains. However, retryability **does not mean retrying every `5xx`**.

### Case 2: Method Not Idempotent by Default, Yet API Provides Guarantees

For example, `POST /payments` with a client-supplied key and server-side deduplication. The client can retry with the same key/payload on lost responses **if the contract truly supports it** and the key remains valid.

### Case 3: Client Knows for Certain the Prior Attempt Was Not Applied

A non-idempotent request can be resent when the client has **reliable evidence** that the prior attempt was not applied, such as a failure before any HTTP request bytes were sent over the connection or a protocol signal explicitly indicating the stream was unprocessed. Still, a generic exception like `read timeout` or `connection reset` **is not sufficient proof on its own**.

### Case 4: Outcome Uncertain, No Deduplication

Example:

```text
POST /orders -> response lost after sending request
No idempotency key
No lookup endpoint by business reference
```

The client must not default to "failed." It should report an **indeterminate** status, reconcile, or prompt user verification instead of retrying in a way that could create duplicates.

## 15. Read Timeouts, Gateway Timeouts, and Outcome Uncertainty

A confusing scenario:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"transactionRef":"TX-1001","amount":1000}
```

Gateway returns:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Gateway Timeout","status":504}
```

`504` means the gateway did not receive an upstream response in time; **it does not assert that upstream did not execute the payment**. Similarly, `502` can reflect an invalid upstream response even though the business effect already occurred.

### Three States to Distinguish

| Client observation | What can be concluded? | Recommended action |
| --- | --- | --- |
| Received `201 Created` matching schema | Server reports resource created | Save identifier, proceed per contract |
| Received error confirming request was rejected **before processing** per contract | Evidence of no creation effect | May fix request or retry appropriately |
| Read timeout or `504` after sending POST | **Uncertain** whether server committed | Look up by reference/idempotency or reconcile |

**Do not equate an error response with a transaction rollback.** An API may have committed the primary step and then returned an error because a secondary step failed. Clients and servers need an outcome/side-effect contract, a status-query mechanism, and real transaction observability.

## 16. A Safe Retry Policy Grounded in Both Layers

| Request / scenario | HTTP method idempotent by default? | Business deduplication available? | Recommended decision |
| --- | --- | --- | --- |
| `GET /lessons/42` returns `503` | Yes | Primarily read | Bounded retry, backoff |
| `PUT /profiles/42` returns `502` | Yes | Must adhere to state-setting semantics | Can retry same request |
| `PUT` with stale `If-Match`, returns `412` | Yes | Concurrency condition mismatch | Do not retry unchanged; reconcile |
| `DELETE /documents/42` response lost | Yes | Deletes one target resource | Can retry; later status may differ |
| `POST /orders` without dedup, read timeout | No | No | **Do not retry blindly** |
| `POST /orders` with supported key, read timeout | No | Yes within key scope | Retry same key/payload per contract |
| `POST /payments` with key past TTL | No | Old key no longer guaranteed | Reconcile first |
| `PATCH /counter` increment `+1`, response lost | No | No | Do not retry blindly |
| `PATCH` setting `locale="vi"`, contract guarantees idempotency | No | Possibly yes | Retry while budget remains and request replayable |
| `POST /uploads` read-once stream | No | May have key | Ensure replayable body or resume protocol |
| `GET` invalid TLS certificate error | Yes | Unrelated | Fix TLS, do not retry endlessly |
| `GET` returns `429`, has `Retry-After` | Yes | Primarily read | Wait within limit and deadline |

This table is not a mandatory rule; **the API may impose additional conditions**, such as disallowing retries during certain windows or requiring operation lookup by ID first.

### Checklist Before Enabling Automatic Retries

1. **Method/endpoint semantics:** Is there proof the operation is safe to repeat?
2. **Recoverable error:** Timeout, `503`, `429`, transient gateway, or permanent config error?
3. **Prior attempt status:** Confirmed unprocessed or outcome unknown?
4. **Replayable body:** Can stream, file, signature, token, and JSON be accurately recreated?
5. **Idempotency scope:** Is the key server-supported, within TTL, bound to payload/account/endpoint?
6. **Deadline/budget:** Enough time, attempt limit, and traffic cap?
7. **Backpressure:** Is `Retry-After` present; are backoff + jitter applied?
8. **External effects:** Are payments, emails, inventory, and queues protected from duplication?
9. **Observability:** Do traces/transaction references show how many times the operation was ultimately applied?

If the answer on a critical safety point is "unknown," the right choice is usually **verification or reconciliation**, not increasing retry counts.

## 17. Java Example: Keeping One Idempotency Key for the Same Operation

The following example uses Java `HttpClient` to **build** an order-creation request carrying a stable key. The `localhost` API is purely a hypothetical test server **that implements** idempotency; the example does not assert every server supports this header.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public class IdempotentOrderClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Generate once for ONE order intent.
        // If persisting operations across restarts, persist the key per contract.
        String operationKey = UUID.randomUUID().toString();
        String json = "{\"sku\":\"BOOK-42\",\"quantity\":1}";

        // Build request with reproducible body, keeping key constant.
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", operationKey)
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        // Initial send. Example does NOT auto-retry POST on error:
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Operation key: " + operationKey);
        System.out.println("Response: " + response.body());

        // When response is lost, resend the SAME request/key ONLY
        // if API guarantees idempotency, key has not exceeded TTL,
        // deadline remains, and payload can be reconstructed.
        // Do not generate a new UUID for retrying the same operation.
    }
}
```

### Why Doesn't the Example Include an Automatic POST Retry Loop?

Because **the learner cannot yet verify** whether a test server truly has working deduplication. Writing a loop that resends `POST` on every `IOException` can foster dangerous habits.

In a system with a clear contract, a retry loop should:

- Preserve the **operation key** across all attempts of the same intent.
- Preserve the same payload or server-accepted fingerprint.
- Recognize transport/uncertain-outcome errors and API-returned states.
- Honor attempt limits, `Retry-After`, deadlines, and cancellation.
- When a key expires past TTL or errors remain unclear, switch to **lookup/reconciliation**.
- Never automatically switch to a new key just because the prior attempt timed out.

### When Should a New Key Be Generated?

When the user actively places **another order**—even with the same SKU/quantity—that is a new intent requiring a new operation key. Reusing the old key would cause the API to treat the request as a duplicate of the earlier order.

## 18. Testing Idempotency: Do Not Compare Only Two HTTP Responses

Comparing only `statusCode` and body can lead to misjudging an endpoint. You must observe the **final business effect**.

### Core Test Matrix

| Test | Request / repetition pattern | What to verify |
| --- | --- | --- |
| T1 | Send `PUT` with same payload three times | Final resource state equivalent to one call |
| T2 | Send `DELETE` to same URI twice | Resource is gone; status may be `204` then `404` |
| T3 | Send `POST /orders` without key twice | If contract creates per call, may create two orders; do not label idempotent |
| T4 | Send `POST` with same key/payload twice | Only one business effect within dedup scope |
| T5 | Send two requests with same key **concurrently** | Does not create two orders due to race condition |
| T6 | Same key with different payload | Server rejects or handles per documented error, no wrong write |
| T7 | Same body but **different key** | Two distinct intents can create two separate orders |
| T8 | Response lost **after commit** | Retry with valid key does not create duplicate |
| T9 | Repeat request while first attempt is `IN_PROGRESS` | API responds consistently per contract, no parallel execution |
| T10 | Retry after key TTL expires | Do not assume continued dedup; reconcile per contract |
| T11 | `PUT` with `If-Match`, response lost then retry | May return `412`; verify final state |
| T12 | `PATCH` setting absolute value | Final state stable if contract is idempotent |
| T13 | `PATCH` increment `+1` repeated twice | Detects double increment; do not label idempotent |
| T14 | Queue redelivers event after worker crash | Consumer does not trigger business side effect twice |
| T15 | Third-party payment times out | Has reference/reconciliation or downstream key |
| T16 | Two server instances receive same key | Uses shared atomic storage/claim, not memory-only dedup |
| T17 | Request mutates body between retries | Detects non-equivalent request, does not blindly keep old key |
| T18 | Retry when body is a read-once stream | Does not send truncated body; requires re-readable source/resume |
| T19 | `429`/`503` with `Retry-After` | Does not retry aggressively; preserves stable key for writes |
| T20 | Error after commit and client stops at deadline | System still provides a way to query final outcome |

### Testing Failures at the Commit Boundary

An important test-environment scenario:

1. Client sends `POST /orders` with key `K`.
2. Server commits the order and idempotency record.
3. Test harness **intentionally drops the response**.
4. Client resends `K` with the same payload.
5. Count **order records**, **inventory/payment events**, and **emails**.
6. Verify outcomes against **contract commitments**, not merely the second status code.

If the server creates one order yet sends two payment requests, the system **has not met payment-workflow idempotency**, even though the endpoint DB holds one row.

**Run fault injection only in test environments**; never drop responses or repeat real transactions unintentionally.

## 19. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Idempotent means status is always identical." | Idempotency refers to **intended effect**, not identical responses |
| "Any GET never modifies data." | GET is safe by standard; poorly designed apps can still cause dangerous side effects |
| "PUT is idempotent so side effects need no attention." | Endpoint and downstream services must honor the intended effect |
| "DELETE returning `404` on retry means the first request failed." | The first request may have deleted it successfully |
| "POST with identical body creates only one record." | Can create two records; identical bodies do not mean identical intent |
| "POST is not idempotent so safe retries cannot be designed." | Business idempotency can be built with keys/server dedup |
| "PATCH is always non-idempotent." | PATCH lacks default guarantee; specific patches/contracts can be idempotent |
| "Idempotency-Key is HTTP magic." | Only useful when API supports and implements it properly |
| "A new key per retry is safer." | It loses recognition of the prior operation |
| "Same key for all orders with identical body saves work." | Two orders can be separate intents; separate keys are needed |
| "Saving the key after creating the order is enough." | Concurrent requests can pass the check and both create orders |
| "Dedup in one DB table means the whole workflow is exactly once." | Queues, emails, payments, workers, and third parties can still duplicate |
| "`If-Match` is an idempotency key." | It guards update preconditions, not identifying an intent like a key |
| "`412` on retry proves the first attempt did not update." | First attempt may have succeeded and changed the ETag |
| "Read timeout means the server did not commit." | Server can commit before response is lost |
| "An idempotent method is enough to retry any error." | Needs transient error, replayable body, deadline, backoff, and valid contract |

## 20. Self-Check Questions

**Q1.** State the definition of idempotency in HTTP. Why does it not require every response status to match?

**Q2.** How does `GET` differ from `PUT` in the safe property, even though both are idempotent?

**Q3.** `DELETE /documents/42` returns `204` first and `404` on retry. Does that contradict idempotency?

**Q4.** Two `POST /orders` requests share identical JSON. Can you claim the server must create only one order? Why?

**Q5.** Why can `PATCH` setting `status="PAID"` differ from `PATCH` "add 10 loyalty points" regarding idempotency?

**Q6.** Distinguish **HTTP method idempotency** from **business operation idempotency** using `POST /payments` as an example.

**Q7.** An API accepts `Idempotency-Key` but stores keys only in each instance's memory. When a load balancer routes a retry to another instance, what is the risk?

**Q8.** If two requests with the same key arrive simultaneously, why is "SELECT not found, then INSERT" insufficient?

**Q9.** A client reuses the same key while changing `quantity` from 1 to 2. What should the server evaluate?

**Q10.** `PUT` with `If-Match: "v7"` updates successfully, but the response is lost. Retry returns `412`. What is the right interpretation?

**Q11.** Why should a client not generate an idempotency key by hashing the body to share across all requests with identical content?

**Q12.** An order is created only once in the DB, yet the email is sent twice. Which business idempotency commitment has still not been met?

**Q13.** A `POST /payments` request receives `504`. What makes retrying safer, and what must be done if no such mechanism exists?

**Q14.** List three scenarios where the HTTP response changes without necessarily breaking the operation's idempotency.

**Q15.** Why does idempotency key retention make retrying after TTL a reconciliation issue?

### Suggested Answers

1. Multiple identical requests have an intended effect equivalent to one request. Status/body can differ because resource state changed.
2. GET is retrieval-only under safe semantics; PUT requests setting/replacing state so it is not safe, though idempotent.
3. No. The final state "document no longer exists" can remain equivalent.
4. No. Unprotected creation POST can create two orders; a deduplication contract is needed for one logical operation.
5. Setting an absolute value does not accumulate, whereas relative increment can multiply effects on repeat.
6. HTTP does not guarantee POST idempotency by default; a payment API can use keys/server dedup so one intent does not charge twice.
7. Retrying to another instance will not see the prior key, risking duplicate creation.
8. Both requests may observe the key absent; unique constraints and atomic claim/transaction are required.
9. Detect same key with different payload; enforce rejection/alert policy instead of treating it as a valid retry.
10. The first attempt **may have updated successfully**, changing the ETag; re-read representation and validator to reconcile.
11. Two separate order intents can share identical bodies; body hashing would erroneously merge them.
12. The commitment that "each order sends at most one notification" is unmet; dedup is needed at email dispatch or appropriate step.
13. An active server-side idempotency key with the same payload, or proof the prior attempt was unprocessed. Otherwise, look up transaction reference/reconcile.
14. Examples: PUT returning `201` then `204`; DELETE returning `204` then `404`; response bodies with differing timestamps/metadata.
15. Once the server deletes expired key records, an old request may be treated as a new operation; a TTL contract and lookup mechanism are required.

## Remember

- **HTTP method idempotency** describes the intended effect when repeating identical requests; it does **not** mean identical responses or single physical execution.
- **`GET`, `HEAD`, `OPTIONS`, `TRACE` are safe and idempotent; `PUT`, `DELETE` are idempotent but not safe; `POST`, `PATCH` carry no default idempotency guarantee.**
- **Business idempotency** depends on actual operations and implementation and can exist on `POST` or `PATCH` when the API provides explicit mechanisms.
- **`Idempotency-Key`** identifies **an intent**, not merely a body. Requires atomic server-side deduplication, payload fingerprinting, concurrency handling, TTL, states, and contract responses.
- **`If-Match`/`ETag` protect concurrent updates** and do not replace idempotency keys; `412` on retry does not prove the first attempt failed.
- **Response loss can occur after commit.** For payments/orders, never retry blindly when outcomes are uncertain; use supported keys or reconcile.
- **Protecting the full workflow** requires inspecting databases, queues, workers, emails, and external systems. A single record does not automatically create system-wide *exactly-once* guarantees.

When evaluating an HTTP resend, the most important question is not "*is the request body the same as last time?*", but **"do these two requests represent the same business intent, and will re-executing it increase the intended effect?"**. Answering that question is the foundation of semantically sound retries and safe distributed systems.
