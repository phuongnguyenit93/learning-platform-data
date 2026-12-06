# Distinguishing Semantic Idempotency from Returning the Same Response

## 1. The Practical Problem: If a Client Retries, Does the System Execute It Twice?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**, covering request–response, HTTP, data exchange, errors, and versioning, as well as security, reliability, performance, and compatibility. One of the most important reliability requirements is: **when the same request is sent multiple times, are business mutations executed again?**

Suppose the Order Service calls the Payment API to collect payment:

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Authorization: Bearer <redacted>
Content-Type: application/json

{
  "orderId": "ORD-81",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

The Payment API may have successfully charged the payment, but the connection drops **before the Order Service receives the response**. The client only sees a timeout. If it resends the request and the server creates a new transaction, the customer could be **charged twice**.

On the other hand, consider:

~~~http
DELETE /v1/sessions/SESSION-81 HTTP/1.1
Host: api.example.com
~~~

The first time, the server deletes the session and returns `204 No Content`. The second time, the session no longer exists, and the server returns `404 Not Found`. **The responses differ**, yet the target state remains that **the session does not exist**.

These two scenarios establish the core distinction:

> **Semantic idempotency** describes the **intended effect of an operation on system state**, not a requirement that every call return **the same HTTP status, the same JSON body, or the same headers**.

Conversely, if a server returns two identical responses while each request silently creates a new payment, the operation is **not idempotent** merely because the responses look alike.

### Learning Outcomes

After this lesson, learners can:

1. Accurately explain **idempotency** in terms of HTTP semantics and business effects.
2. Demonstrate by example that **idempotency does not mean identical responses**.
3. Distinguish **HTTP method idempotency**, **operation-level deduplication**, **response replay**, and **exactly-once effect**.
4. Design an **Idempotency-Key**, key scoping, fingerprinting, TTL, and concurrent request handling.
5. Handle **timeout after commit**, duplicate requests, indeterminate outcomes, and uncertain downstreams.
6. Combine idempotency with **ETag/If-Match**, version locking, and consistency rules.
7. Write tests based on **state, side effects, and invariants**, not merely response comparison.

## 2. Defining Idempotency by Intended Effect

In mathematics, a transformation `f` is idempotent when:

\[
f(f(x)) = f(x)
\]

For APIs, a more careful interpretation is needed: executing **multiple identical requests** must have the same **intended effect on the server** as executing **a single such request**, within the semantics promised by the API.

Example of a state-setting function:

~~~text
setEmailNotificationsEnabled(false)

After 1 call: emailNotificationsEnabled = false
After 2 calls: emailNotificationsEnabled = false
After 10 calls: emailNotificationsEnabled = false
~~~

Example of a counter-incrementing function:

~~~text
incrementRetryCountBy(1)

After 1 call: retryCount = 1
After 2 calls: retryCount = 2
After 10 calls: retryCount = 10
~~~

Tasks that **set a fixed value** generally achieve idempotency easily. Tasks that **increment, accumulate, append, charge money, or create new records without an intent identifier** are usually not idempotent if the same command is simply re-sent.

### 2.1. Intended Effects vs. Observable Side Effects

According to HTTP semantics, idempotency concerns the **intended effect** on the server. The server may still record access logs, monitoring metrics, or audit entries for each individual request. These observational activities **do not by themselves break the idempotency of the method**.

However, we must distinguish **technical request logging** from **business side effects**:

| Phenomenon on the second call | Interpretation |
| --- | --- |
| Writing an additional access log record | Usually a per-request observational effect; does not mean the business operation executed twice |
| Incrementing request count in metrics | Generally acceptable |
| Creating an additional new payment | Not idempotent with respect to the intent “charge once” |
| Sending another payment confirmation email as an independent business event | May violate the non-duplicate side-effect guarantee expected by the client |
| Incrementing business version even though representation and intent are unchanged | Needs review because it may trigger events or alter meaningful business state |
| Changing the `Date` header on the second call | Different response, but not necessarily a business change |

One should not claim “adding a log entry makes it non-idempotent.” Conversely, one must not use the access-log definition to excuse a **duplicated charge, email, or webhook**.

### 2.2. What Unit Counts as the Same Intent?

A key question:

> When are two requests considered the same operation?

It can be based on:

- **Same HTTP method, URI, and representation** per the contract.
- **Same resource identifier** chosen by the client.
- **Same business operation ID**.
- **Same Idempotency-Key within the published scope**, with a matching payload.

One cannot simply see “two identical JSON bodies” and conclude the two requests represent one intent. For example, purchasing the same product twice at the same price may be **two valid distinct orders**. The contract must have a way to distinguish **a retry of one intent** from **a new intent**.

## 3. Identical Responses and Idempotency Are Two Independent Axes

There are four possibilities:

| Business effect idempotent? | Same response? | Can it happen? | Example |
| --- | --- | --- | --- |
| **Yes** | **Yes** | Yes | Two PUTs setting the same value, server returns the same body |
| **Yes** | **No** | Yes | DELETE returns 204 first, then 404 |
| **No** | **Yes** | Yes | Two POSTs both return `{"accepted":true}` but create two jobs |
| **No** | **No** | Yes | Two POSTs create two payments with different IDs and return different bodies |

Therefore:

**You cannot use the condition `response1 === response2` to test idempotency.** Even when bodies match, you must check the **actual effects on resources, databases, and downstreams**.

### 3.1. Idempotent Yet Different Responses

~~~text
DELETE /v1/carts/CART-81

First call:
  HTTP 204 No Content
  Cart is deleted

Second call:
  HTTP 404 Not Found
  Cart still does not exist
~~~

A contract may also choose to return 204 for both calls; that does not change the nature of deleting the same resource. The chosen response behavior must be documented so clients handle it properly.

### 3.2. Identical Responses Yet Executed Twice

Suppose an API is designed without adequate controls:

~~~http
POST /v1/notification-jobs HTTP/1.1
Content-Type: application/json

{"template":"receipt","orderId":"ORD-81"}

HTTP/1.1 202 Accepted
Content-Type: application/json

{"accepted":true}
~~~

If the same body is sent again and the server **creates an independent job** each time, both responses may be identical, yet the system will send **two receipt emails**.

### 3.3. Response Replay Does Not Guarantee the Backend Did Not Re-run

A system might store the first response and replay it when receiving the same key. This approach is **only safe if the mechanism preventing re-execution of the business effect is also correct**.

If the server:

1. Charges the payment.
2. Charges the payment again due to a race condition.
3. Returns the cached response from the first call.

then the client sees the same response, yet the customer is **still charged twice**.

**The quality of idempotency lies in business invariants, not in the appearance of the HTTP body.**

## 4. Which HTTP Methods Have Idempotent Semantics?

HTTP specifies idempotency for **method semantics**, which does not force every non-compliant implementation to be automatically safe.

| Method | Safe per HTTP? | Idempotent per HTTP? | Notes |
| --- | --- | --- | --- |
| **GET** | Yes | Yes | Reads representation; content may differ when data changes |
| **HEAD** | Yes | Yes | Same target as GET without returning response body |
| **OPTIONS** | Yes | Yes | Queries capabilities/metadata |
| **TRACE** | Yes per semantics | Yes | Often disabled due to security risks; does not mean it should be enabled |
| **PUT** | No | Yes | Sets/replaces the state of the target resource |
| **DELETE** | No | Yes | Requests removal of the association between the URI and target functionality/resource |
| **POST** | No | Not guaranteed | Can be designed to be idempotent at the operation level |
| **PATCH** | No | Not guaranteed | Depends on the mutation operations in the patch document |

**Safe** and **idempotent** differ:

- Safe: the client **does not request a meaningful business state change** merely by invoking that method.
- Idempotent: executing multiple times has the **same intended effect as executing once**.

Thus PUT and DELETE are **not safe** but **idempotent**. GET is safe/idempotent even though each GET still generates logs and the response may reflect newer state updated by someone else.

### 4.1. Why Is POST Not Idempotent by Default?

POST lets the target resource process the representation according to its own semantics. A POST can:

- Create a new resource.
- Send an email.
- Charge money.
- Trigger a job.
- Perform a business operation with side effects.

Without a published mechanism to recognize the same intent, re-sending a POST **can create additional results**. However, POST **can be designed to be idempotent at the application level** via an operation ID, Idempotency-Key, or business uniqueness constraint.

### 4.2. PATCH Is Not Idempotent by Default

Example of setting a value:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

Reapplying the same JSON Merge Patch for a boolean property generally leads to the **same final value**. But PATCH does not carry a universal idempotency guarantee by default:

~~~http
PATCH /v1/orders/ORD-81 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"add","path":"/tags/-","value":"priority"}
]
~~~

JSON Patch `add` to the end of an array may append `priority` **multiple times** on retry; this is a **non-idempotent** patch.

With a custom patch `{"incrementBy":1}`, a repeated request also increments the counter again. Each **patch operation must be evaluated individually**, not inferred from the word PATCH.

## 5. PUT: Same Intended State, Not Forced Same Response

Suppose a client is authorized to manage email notification configuration at an explicit URI:

~~~http
PUT /v1/customers/CUS-81/preferences/email HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"enabled":false}
~~~

If the API allows resource creation:

~~~http
HTTP/1.1 201 Created
Location: /v1/customers/CUS-81/preferences/email
Content-Type: application/json

{"enabled":false}
~~~

Resending the same request when the resource already exists:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"enabled":false}
~~~

**Returning 201 on the first call and 200 on the subsequent call does not break idempotency.** The final resource state remains `enabled=false`.

Another API might return **204 No Content** on a successful replacement; clients should not use “same status” as the verification criterion.

### 5.1. Changing `updatedAt` or `version` on Every PUT

If two identical requests set the same state, yet the server still increments `version` and emits `PreferenceChanged` each time, you must examine whether those effects belong to the **business semantics**.

For example:

~~~text
PUT {"enabled":false}
  -> value false, version 17, emits event PreferenceChanged

PUT {"enabled":false} (retry)
  -> value false, version 18, emits another event PreferenceChanged
~~~

Even though `enabled` stays false, consumers relying on version/events may treat that as **two changes**. Good designs typically:

- Emit a **business transition event** only when a meaningful transition occurs.
- Separate `RequestReceived`/attempt audits from `PreferenceChanged`.
- Prevent duplicate retries from generating unnecessary side effects.
- If `version` increments even when state does not change, evaluate concurrency impacts and document it clearly.

**Do not conflate “PUT has idempotent HTTP semantics” with “every side effect in a PUT implementation is guaranteed not to repeat.”** The server must preserve the published intended effect of the operation.

## 6. DELETE: 204 Then 404 Can Still Be Idempotent

Example:

~~~http
DELETE /v1/sessions/SES-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

Repeated request:

~~~http
DELETE /v1/sessions/SES-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "title":"Session not found",
  "status":404
}
~~~

On the second call, the session still does not exist. This is a textbook example of **same effect, different response**.

### 6.1. Not Every 404 Proves the Earlier DELETE Succeeded

When a timeout occurs and a retried DELETE gets 404, several possibilities exist:

- The first call succeeded in deleting it.
- The resource never existed.
- The URI or ID was wrong.
- The server intentionally uses 404 to avoid disclosing a resource belonging to someone else.
- The resource was deleted by another actor.

Thus a client may treat **“the resource currently does not exist”** as the target state achieved in an appropriate workflow, but must not deduce **who deleted it, when, or whether the original attempt succeeded** solely from a 404.

### 6.2. Soft Delete and Follow-up Actions

If `DELETE` only sets `deletedAt`, repeated submissions must not spawn **an independent chain of refund, email, or cancellation-fee tasks** unless those follow-ups are designed with idempotent semantics.

For example, **deleting a cart** may be safe to repeat; whereas **canceling an order and issuing a refund** is a complex workflow, so consider an operation resource or an idempotent command rather than attaching all side effects to a simple DELETE.

## 7. GET: Same Request Returning Different Responses Is Normal

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-81","status":"pending"}
~~~

One minute later, another system confirms payment:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-81","status":"paid"}
~~~

The two GETs are identical in method and URI, yet their representations differ because the resource state was changed by **another actor**. GET remains safe and idempotent because **GET itself does not request a state transition**.

A GET may append to access logs or view statistics. However, **designing GET to charge money or trigger order cancellation simply because a user visits a URL** violates HTTP safe semantics and creates risks with crawlers, prefetching, caches, and link previews.

### 7.1. Caching and Responses Are Not Business Effects

`ETag`, `Last-Modified`, `Date`, `Cache-Control` headers, or `304 Not Modified` status codes can make responses differ across calls or conditional requests. That is not a measure of idempotency.

**Response differences caused by caching and resource versioning** must be evaluated separately from **guarantees against duplicating business actions**.

## 8. Difference Between Semantic Idempotency and Response Replay

Two contracts can be designed:

### 8.1. Contract A: Guarantees Same Business Effect

~~~text
Request 1:
  POST create payment with Idempotency-Key K
  -> creates PAY-81, status 201

Request 2 (same K + same intent):
  -> DOES NOT create a new payment
  -> status 200, returns current state of PAY-81
~~~

Different responses, same single payment.

### 8.2. Contract B: Guarantees Replaying the Recorded Response

~~~text
Request 1:
  POST create payment with Idempotency-Key K
  -> creates PAY-81, stores response 201

Request 2:
  -> DOES NOT create a new payment
  -> returns the stored 201 response per policy
~~~

Contract B provides **response replay**; Contract A provides **current status/result lookup**. Both can achieve business idempotency if payment creation is properly protected.

### 8.3. Comparison Table

| Concept | What must be guaranteed? | Must the response be identical? |
| --- | --- | --- |
| **HTTP method idempotency** | Repeating a request has the same intended effect on the server | **No** |
| **Operation-level idempotency** | The same intent does not create duplicate business effects within the committed scope | **No** |
| **Response replay** | The server returns the stored response per rules | **Yes**, within the replayed content, though headers may vary |
| **Result lookup** | The client queries the current state of the same operation | **No** |
| **Exactly-once delivery** | Packets/messages are delivered exactly once | **Not guaranteed by idempotency alone** |
| **Exactly-once business effect** | Each intent has only one valid commit within the promised boundary | Achievable within a defined boundary; does not mean identical responses |

**Use precise terminology in documentation.** Saying “the API supports idempotency” is insufficient: you must specify **idempotency of what, with which key, for how long, and how retries are handled**.

## 9. Timeouts: The Client Does Not Know Whether the Previous Request Committed

Common scenario:

~~~mermaid
sequenceDiagram
    participant C as Order Service
    participant P as Payment API
    participant D as Payment Database
    C->>P: POST /payments (operation K)
    P->>D: Commit payment PAY-81
    D-->>P: Committed
    P--xC: Response lost due to network
    Note over C: Client only sees timeout
    C->>P: Retry same operation K
    P->>D: Lookup operation K
    D-->>P: PAY-81 already exists
    P-->>C: Return PAY-81 result, do not charge twice
~~~

Timeouts can occur at several stages:

1. The request never reached the server.
2. The request reached the server but was rejected before processing.
3. The server is still processing.
4. The server committed, but the response never reached the client.
5. Downstream committed, but the Payment API has not verified it yet.

From the client's perspective, a transport error **is not enough to distinguish these five cases**. In particular:

> **Failing to receive a success response does not mean the operation failed or had no side effects.**

### 9.1. Why Blind Retries Are Dangerous

Suppose two POST requests both have the body:

~~~json
{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}
~~~

But the server generates a new `paymentId` each time. Then two submissions produce:

~~~text
Attempt 1 -> PAY-81 -> charge 125000 VND
Attempt 2 -> PAY-82 -> charge 125000 VND
~~~

The response returned on the second call might clearly say `201`, but it **does not reveal that the first attempt already charged the customer**. A mechanism to identify the intent beforehand is required.

## 10. Idempotency-Key: Identifying Retries of the Same Intent

For POSTs with side effects, an API can let the client send an **Idempotency-Key** per the application contract:

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: pay-ORD-81-attempt-01

{
  "orderId":"ORD-81",
  "amountMinor":125000,
  "currency":"VND"
}
~~~

Here `pay-ORD-81-attempt-01` is an **illustrative value**, not a pattern to reuse for all production requests. A system may require random keys with specific length and format constraints.

### 10.1. Keys Distinguish Retries from New Intents

| Case | Key | Payload/intent | Desired handling |
| --- | --- | --- | --- |
| Initial send | K1 | Charge for order ORD-81 | Create one operation |
| Retry after timeout | **K1** | **Same intent** | Do not create a new operation |
| User deliberately makes another transaction | K2 | New intent, even with the same amount | Process as a new operation if valid |
| Reusing K1 while changing `amountMinor` | K1 | **Different intent** | Reject per conflict policy; do not turn into a new operation |

**Do not deduplicate all payments of the same amount simply by comparing bodies.** Two transactions with identical data can still be two distinct transactions. Conversely, **do not change the key when retrying the same intent** just because the previous request timed out.

### 10.2. Key Scoping Rules

An intent-identifying record can use a composite key:

~~~text
(tenantId, authenticatedClientId, operationType, idempotencyKey)
~~~

The exact scope depends on the API, but it must:

- Prevent a client of tenant A from reading tenant B's result using the same key.
- Avoid accidentally merging a POST creating a payment with a POST creating a refund under the same key.
- Not treat the key as an **authentication token**.
- Prevent callers from changing critical URI/operation details while keeping the same key.
- Have rules for when credentials or principals change after the first call.

The scope must be **determined by the server from the authenticated identity**, not solely from a `tenantId` sent in the body.

### 10.3. Fingerprinting to Detect Key Reuse with the Wrong Payload

The server should bind the key record to an **intent fingerprint**:

~~~text
Fingerprint inputs (illustrative):
  HTTP method / API operation
  logical resource or business operation type
  canonical request fields affecting business effect
  tenant / authorized client scope
  relevant version or operation parameters
~~~

You do not necessarily hash the raw JSON bytes directly: two payloads with different key ordering may carry the same intent; conversely, a field omitted by a serializer might carry a different meaning from null/default. **Canonicalization and field-selection rules must align with API semantics**, never merging two different intents.

If the key matches but the fingerprint does not, a contract might return:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/idempotency-key-reused",
  "title":"Idempotency key reused with a different request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_CONFLICT"
}
~~~

`code` is an API extension field. Status 409 is an **illustrative choice**, not a mandatory rule for every provider. You should not return the original body containing sensitive data just to explain the difference.

## 11. Two Valid Response Strategies for the Same Operation

Suppose the Payment API created a payment operation and stored its ID.

### 11.1. First Call

~~~http
POST /v1/payments HTTP/1.1
Idempotency-Key: pay-ORD-81-attempt-01
Content-Type: application/json

{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}

HTTP/1.1 201 Created
Location: /v1/payments/PAY-81
Content-Type: application/json

{
  "paymentId":"PAY-81",
  "state":"processing"
}
~~~

### 11.2. Retry with the Same Key After Payment Completes

Contract **returning current state**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "paymentId":"PAY-81",
  "state":"succeeded",
  "transactionId":"TXN-81"
}
~~~

**The response differs** in both status and body, yet **no second payment exists**. That remains idempotent with respect to the intent “create/execute this payment once.”

A contract **replaying the original response** may return the cached `201` with body `processing`, along with a way to GET the latest state. In that case, the client **should not treat the replayed response as the freshest state snapshot**; it must know whether the response was replayed or fetched from a live source.

### 11.3. What Should Be Explicitly Published?

- Does the same key return the **original response**, **current operation status**, or an **operation resource URL**?
- Which headers are replayed, and which headers are freshly generated?
- How long does the key remain valid?
- If the operation is in progress, does it return 202, 200, or conflict?
- Are validation/authentication errors stored for replay?
- If the previous request timed out and the operation has no final result yet, which ID does the client use to query?
- How is access authorization rechecked for the result?

You cannot infer this entire policy merely from the presence of an `Idempotency-Key` header.

## 12. Handling Concurrent Requests with the Same Key

One of the most severe bugs is **two concurrent requests both slipping past the key check**.

### 12.1. Wrong Code: Check Then Insert

~~~text
if not exists(idempotencyKey):
    payment = chargeCard()
    save(idempotencyKey, payment)
    return payment
else:
    return existingPayment(idempotencyKey)
~~~

If workers A and B run concurrently:

~~~text
A: exists(K) -> false
B: exists(K) -> false
A: chargeCard() -> charge #1
B: chargeCard() -> charge #2
A: save(K, PAY-81)
B: save(K, PAY-82)
~~~

Checking `exists(K)` alone **does not guarantee atomicity**. There is a race condition between checking and writing.

### 12.2. A Safer Model

A design can use a **unique constraint / conditional insert / atomic compare-and-set**:

~~~text
onRequest(K, fingerprint, request):
    principal = authenticateAndAuthorize(request)
    scope = deriveTrustedScope(principal, operation)

    record = atomicallyClaimOrGet(scope, K, fingerprint)

    if record.fingerprint != fingerprint:
        return IDEMPOTENCY_KEY_CONFLICT

    if record.state == COMMITTED:
        return recordedResultOrCurrentOperation(record)

    if record.state == IN_PROGRESS:
        return sameOperationStatusOrInProgressPolicy(record)

    if record.state == UNKNOWN:
        return reconciliationStatus(record)

    if claimOwnedByThisWorker(record):
        performAndRecordBusinessEffectSafely(record, request)
~~~

This is **architectural pseudocode**, not a complete distributed algorithm. You must handle leases, crashes, fencing tokens, transaction boundaries, and downstreams.

### 12.3. When a Duplicate Request Is In Progress

An API may:

- Return **202 Accepted** with `operationId` and `Location` so the caller can track it.
- Return **409 Conflict** with code `REQUEST_IN_PROGRESS` if that is the published policy.
- Wait for the same operation to complete within a reasonable deadline and then return the result.

More important than the status code is:

**Concurrent incoming requests must not create an additional independent business operation.**

### 12.4. “Holding a Lock” Is Not Necessarily Safe

A distributed lock's lease can expire while worker A is still calling a downstream service. Worker B acquires a new lock and **repeats the operation** if proper fencing/deduplication is absent. With a payment provider, you must pass the same **business idempotency identifier** to the provider or query by operation ID before retrying.

Locks assist coordination, but idempotency guarantees **must survive crashes, retries, lease expirations, and network partitions within the promised scope**.

## 13. An Idempotency Record Needs a State Lifecycle

A durable record might contain:

~~~json
{
  "keyId":"idem-rec-91",
  "scope":"TENANT-81/payments/create",
  "requestFingerprint":"sha256:illustrative-digest",
  "operationId":"PAY-OP-81",
  "state":"IN_PROGRESS",
  "createdAt":"2026-11-27T08:00:00Z",
  "expiresAt":"2026-11-30T08:00:00Z"
}
~~~

The fingerprint in the example is an **illustrative string**, not a real hash or an API wire format.

### 13.1. States to Distinguish

| Record state | Meaning | Action on retry with the same key |
| --- | --- | --- |
| `NEW/CLAIMED` | Key has been recognized and reserved for a worker/operation | Do not create a second claim |
| `IN_PROGRESS` | Operation is running, no final result yet | Return the same operation ID or apply in-progress policy |
| `COMMITTED` | Business effect has been confirmed within the promised scope | Return/replay the result of the same operation |
| `FAILED_FINAL` | Terminal failure with defined semantics | Return the corresponding error result; do not silently re-execute |
| `UNKNOWN/RECONCILING` | Cannot confirm whether committed, especially downstream | Return indeterminate status and allow lookup/reconciliation |
| `EXPIRED` | Key expired per retention policy | Handle per contract; **not safe by default to re-run** |

Do not lump `UNKNOWN` into `FAILED_FINAL`: a timeout after the provider charges money is an **unknown outcome**, not proof of “not charged.”

### 13.2. Coordinating the Record with the Business Commit

If the key record is marked COMMITTED before the business mutation commits, the client may receive “success” even though no payment exists. If the business commit finishes but the key record fails to write due to a crash, a retry may create a second payment.

Within the **same database**, an **atomic transaction** can write the business resource, operation ID, idempotency state, and appropriate audit/outbox entries together.

Across **multiple systems**, you cannot assume a local database transaction covers the payment provider. You need cross-system identifiers, provider idempotency, intermediate states, and reconciliation.

## 14. Downstream Side Effects and Limits of API Gateway Deduplication

An API may receive one POST request but call multiple destinations:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> A["Payment Service"]
    A --> D["Business DB"]
    A --> P["External PSP"]
    A --> O["Outbox / Event Bus"]
    O --> N["Notification Service"]
~~~

If the gateway deduplicates requests while the Payment Service:

- Creates a payment in the DB.
- Calls the PSP.
- Emits an event.

then **the same intent must be tracked across boundaries**. Gateway response caching is insufficient if the Payment Service retries internally or a worker replays events.

### 14.1. Contracts with Downstreams

You must determine:

- Does the provider support its own idempotency key?
- Does the key share the same scope, TTL, and payload policy?
- How does the API retrieve status via `paymentRequestId` or `transactionId`?
- If the provider times out after committing, **who reconciles**?
- When an event is delivered multiple times, which ID do consumers use to deduplicate?

Example:

~~~text
Client operation ID: pay-ORD-81-attempt-01
Payment Service operation ID: PAY-OP-81
Provider idempotency reference: PSP-REQ-81
Business payment ID: PAY-81
Event ID: EVT-PAY-81-SETTLED
~~~

The IDs do not have to be identical, but they must have clear relationships in storage/audit and be reused with the right scope. Do not change the provider idempotency reference when retrying the same unverified operation.

### 14.2. Outbox and Event Deduplication

If the Payment Service commits and then the process dies before publishing the event, downstreams may miss the notification. A **transactional outbox** writes the state change and the event to publish in the same transaction, after which a worker republishes if needed.

A publisher may send duplicates due to lost ACKs. Consumers should deduplicate by `eventId` or `(aggregateId, sequence)` per the contract; they must not treat each delivery as a new charge or new receipt email.

**At-least-once delivery + idempotent consumer** is usually the pragmatic model. Do not promise “the network delivers exactly once” when the system has no mechanism guaranteeing that scope.

## 15. Idempotency Differs from Concurrency Control

**Idempotency** addresses the risk of **the same intent being replayed multiple times**.

**Concurrency control** addresses the risk of **two different intents contending for the same resource**.

For example, A and B both edit a shipping address:

~~~text
Time T0: address = "Old", version 7

Client A: wants "A Street"
Client B: wants "B Street"

If both PUT from snapshot v7:
  A writes, then B overwrites A
~~~

Each individual PUT may be **idempotent**, yet the system still suffers a **lost update** between the two clients.

### 15.1. ETag/If-Match to Prevent Lost Updates

Server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "address-v7"

{"shippingAddress":"Old"}
~~~

A sends:

~~~http
PUT /v1/orders/ORD-81/shipping-address HTTP/1.1
Content-Type: application/json
If-Match: "address-v7"

{"shippingAddress":"A Street"}
~~~

If successful, the server returns the new ETag `"address-v8"`. B still sending `If-Match: "address-v7"` receives:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "title":"Resource version changed",
  "status":412
}
~~~

B must re-read the state and decide next steps instead of blindly overwriting.

### 15.2. Retrying the Same PUT with If-Match Can Change the Response

If A **committed** but lost the response, retrying the exact request with `If-Match: "address-v7"` may receive **412** because the resource is now version 8.

This **does not mean PUT lacks HTTP idempotency**. The intent to set `"A Street"` was executed once; the old precondition simply no longer matches on retry.

However, 412 also **does not prove** A's own request committed, because another actor may have modified the resource. If you need to know whether **A's operation** occurred, use operation ID/audit/result lookup rather than inferring from an ETag conflict.

### 15.3. When Are Both Needed?

Example: a POST confirming a credit limit change:

- **Idempotency-Key** prevents duplicate processing of the same approval decision on retry.
- **If-Match/version** prevents approving against a stale limit state when another request has already updated it.
- **Authorization** ensures the caller has approval permissions.
- **Business invariant** ensures the limit obeys policy rules.

Each mechanism guards against a different class of error; do not treat Idempotency-Key as a substitute for version checks or authorization.

## 16. HTTP Errors on Retry: Which Code Means What?

| HTTP status | Typical meaning | Does it tell you whether the first request committed? |
| --- | --- | --- |
| **200 OK** | Current request succeeded; may return the result of an existing operation | Only per body/contract, cannot infer from 200 alone |
| **201 Created** | Resource created successfully, or creation response replayed per contract | Must check `resourceId`/operation ID |
| **202 Accepted** | Accepted, processing not yet complete | **No**, must monitor |
| **204 No Content** | Operation succeeded, no body | Does not guarantee subsequent responses match |
| **400/422** | Malformed request or invalid content | Depends on validation boundaries and whether side effects occurred |
| **401/403** | Authentication/authorization issue | Cannot be used to infer the state of the old request |
| **404 Not Found** | Target does not exist, or non-disclosure policy | Does not by itself prove an earlier DELETE succeeded |
| **409 Conflict** | Business conflict, invalid key reuse, or operation in progress per contract | Must inspect detailed error code |
| **412 Precondition Failed** | `If-Match` condition no longer holds | Does not by itself prove the previous attempt committed |
| **428 Precondition Required** | Server requires a precondition header | Client fetches an appropriate validator/version |
| **429 Too Many Requests** | Rate limit | Bounded retry; check `Retry-After` |
| **500/502/503/504** | Server/gateway/downstream error | **Cannot conclude no side effects occurred** |

**There is no rule that “any 5xx means the request definitely was not executed.”** A gateway can return 504 after the backend has already committed and while it is returning the response.

### 16.1. Problem Details for Key Conflicts

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/idempotency-in-progress",
  "title":"Operation is already in progress",
  "status":409,
  "code":"REQUEST_IN_PROGRESS",
  "operationId":"PAY-OP-81"
}
~~~

`code` and `operationId` are **API-defined extension fields**; they are not mandatory fields of Problem Details. When possible, provide a link/status resource for the client to track, while enforcing authorization checks to view the operation.

### 16.2. Retry-After Does Not Replace Idempotency

`Retry-After` can guide the client to wait on 429/503 or certain other responses. But it only governs **when to retry**, not **whether retrying will cause duplicate side effects**.

## 17. Idempotency-Key Must Not Be Treated as a Secret or Access Credential

Idempotency-Key is an **intent identifier**, not an access token. An attacker possessing someone else's key **must not be allowed** to look up a payment or replay a response containing sensitive data without proper authorization.

### 17.1. Security Principles

- Bind key records to **tenant and authenticated principal/client** or an equivalent trusted scope.
- Check authorization **on every request and on GET operation status**, even when results are cached.
- Never return another tenant's results when keys collide.
- Never put tokens, raw payment card data, or PII into fingerprints/logs.
- Restrict key length/character set and key creation quotas to prevent memory/storage abuse.
- Do not store sensitive bodies verbatim solely for replay unless genuinely required and protected by policy.
- When credentials are revoked, never treat knowledge of an old key as permission to view the created response.

### 17.2. Cross-Tenant Risk Example

~~~text
Tenant A: Idempotency-Key = "create-123"
Tenant B: Idempotency-Key = "create-123"
~~~

If storage indexes solely by the string key, B could receive A's result or experience spurious conflicts. **Trusted scoping** and matching unique constraints are required.

### 17.3. Logs and Metrics

An idempotency key may contain caller-supplied business IDs; avoid logging raw values in systems that do not need them. You can log internal `operationId` and `deduplicated/replayed` outcomes with proper access control and retention.

Never use raw keys as unbounded-cardinality metric labels.

## 18. TTL and the Risk of “Duplicates After Record Deletion”

An idempotency record cannot be retained indefinitely in every system. A **retention window** must be defined.

Example:

~~~text
K created at T0
Server retains record until T0 + 72 hours
Within window: retrying same K does not create a new operation
After window: contract must define outcome when K no longer has a record
~~~

72 hours in this example is an **illustrative number**, not a universal standard.

### 18.1. Choosing TTL Based on Real Risks

TTL should consider:

- Maximum delay of retries and message queues.
- How long a batch/job can remain running.
- Likelihood of clients going offline and resending days later.
- Transaction reconciliation and incident resolution timelines.
- Storage/privacy requirements and operational costs.

**Do not delete records while an operation is IN_PROGRESS/UNKNOWN** if post-deletion behavior could cause the system to re-run an unverified side effect.

### 18.2. Business Uniqueness Outlasts TTL

For requirements like “each order line may have at most one primary payment collected,” you can add a **business constraint**:

~~~text
unique active payment intent for (tenantId, orderId, paymentPurpose)
~~~

This is an illustrative model; consider installments, partial payments, retries after failure, and real payment workflows. Business identity constraints are not always “one single payment per order” because multiple valid transactions can exist.

**Key protection layer:** Idempotency key TTL handles retries within a window; business invariants prevent duplicate side effects over longer business lifetimes.

### 18.3. Should Error Results Be Stored?

Publish explicitly:

- Do 400/422 errors occurring **before execution** create a key record?
- Are 401/403 errors cached/replayed? Authorization checks must never be bypassed on subsequent calls.
- Downstream 5xx errors may be `UNKNOWN`; do not automatically cache them as “definitely failed.”
- Are terminal business errors like `INSUFFICIENT_FUNDS` treated as operation outcomes and replayed?

Do not assume every initial response, including transient errors, should be replayed forever.

## 19. Safe Retries Do Not Mean Infinite Retries

Even with idempotent operations, excessive retries can cause:

- Gateway, database, and provider overload.
- Increased cost, latency, and backpressure.
- Lock/contention slowing down other operations.
- Filling up idempotency tables or queues.
- Generating noisy audit attempts and metrics.

### 19.1. Bounded Retry Policy

A client should check:

1. Is this an HTTP-idempotent method or an **operation with an idempotency contract**?
2. Are the key/operation ID and payload fingerprint accurate?
3. Is the current state `IN_PROGRESS`, `COMMITTED`, `FAILED_FINAL`, or `UNKNOWN`?
4. Did the server return `Retry-After` or a status URL?
5. Is there a deadline / max attempt count and retry budget?
6. Can we **look up the result first** instead of resending a creation request?

Example backoff with jitter:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
~~~

This is a conceptual formula; a production client must bound concurrency, remaining time, and adjust to system load.

### 19.2. When to Stop Retrying and Reconcile

Especially for payments, refunds, shipments, or permission grants:

- When a downstream returns an indeterminate state.
- When an operation already exists without a terminal result.
- When the key has expired and post-TTL deduplication is not guaranteed.
- When the client receives 409/412 requiring a new decision.
- When a provider requires investigation or business invariants conflict.

Do not swap keys to “bypass a conflict” if the old intent's outcome is unknown; doing so may create a second action.

## 20. Designing an Operation Resource for Long-Running Tasks

For work that cannot finish within a single request, designing an **operation resource** separates intent from progress state.

### 20.1. Creating an Operation with a Key

~~~http
POST /v1/refund-operations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: refund-REF-81-01

{
  "refundRequestId":"REF-81",
  "amountMinor":125000,
  "currency":"VND"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/refund-operations/ROP-81
Content-Type: application/json

{
  "operationId":"ROP-81",
  "state":"queued"
}
~~~

Client can query:

~~~http
GET /v1/refund-operations/ROP-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"ROP-81",
  "state":"succeeded",
  "refundId":"RF-81"
}
~~~

**HTTP 200 on GET** only indicates the status query succeeded, whereas `state` carries the outcome of the refund operation.

### 20.2. Recommended States

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> succeeded
    running --> failed_final
    running --> needs_reconciliation
    needs_reconciliation --> succeeded
    needs_reconciliation --> failed_final
~~~

This diagram is an illustrative model; systems may also have `cancel_requested`, `compensating`, or `cancelled` depending on domain rules.

### 20.3. Why Is an Operation Resource Useful?

- Retries with the same key return the same operation ID without spawning independent jobs.
- Clients have a lookup path after timeouts.
- Servers can continue processing after the HTTP request ends.
- Tasks distinguish accepted, running, unknown, and terminal results.
- Provides an ID for auditing, tracing, reconciliation, and customer support.

However, an operation resource **does not by itself guarantee** provider-side effects run only once; deduplication and idempotency across boundaries are still needed.

## 21. Common Pitfall: A Retry Response May “Regress” to an Older Status

Suppose the server initially returned:

~~~json
{"operationId":"ROP-81","state":"queued"}
~~~

Later the operation finishes. If the server **replays the exact initial body**, a retried POST still gets `queued` even though GET status already says `succeeded`.

This does not mean the operation reset to queued. It reflects a **historical response replay policy**, not current state.

The contract should choose a clear presentation:

| Response from retried POST | How the client should interpret it |
| --- | --- |
| Replay original response | This is the stored response; query operation status if latest state is needed |
| Return current operation status | Body may differ and reflect updated progress |
| Return `Location`/operation ID | Same operation; follow up with GET for the result |
| Return in-progress error with code and URL | Do not create a new task; wait/query per policy |

**The primary goal remains avoiding extra business effects**; the response is merely how consumers observe the outcome.

## 22. Business Invariant Constraints Matter More Than Matching Responses

Important invariants include:

- A **payment request** has one business identifier and must not be charged a second time on retry.
- A **reservation line** must not double the held quantity when a worker redelivers a message.
- A **refund operation** can be reconciled by ID without issuing an extra refund when a response is lost.
- An **approval transition** from pending to approved does not emit multiple independent approval decisions from the same intent.

### 22.1. Testing State Instead of Only Responses

Insufficient:

~~~text
assert response1.status == response2.status
assert response1.body == response2.body
~~~

Better:

~~~text
send operation with key K
simulate timeout after server commit
retry operation with the same K and semantic payload

assert paymentCountForOperation(K) == 1
assert totalChargedForOperation(K) == 125000
assert both responses refer to same paymentId/operationId
assert downstreamProviderCreatedAtMostOneCharge(K)
assert duplicate operation was not independently executed
~~~

This is **testing pseudocode**; assertions must target authoritative data sources and the specific promised scope.

### 22.2. Identical Responses Do Not Prove Consistency

Two `{"balance":100}` responses can look identical while:

- One request caused two fees, yet the system reads a stale balance cache.
- One service committed while another replica has not received the update yet.
- Two different operations both produced the same result summary.

To assess consistency, verify **state and commit/version ordering across components**, not body equality.

## 23. Example of a Sufficiently Clear Idempotency Contract

Suppose the Payment API publishes these rules:

~~~yaml
operation: createPayment
method: POST
path: /v1/payments
idempotency:
  keyHeader: Idempotency-Key
  required: true
  scope: authenticatedTenant + client + operation
  keyFormat: opaque-string
  retention: 72h
  payloadRule: same business intent and canonical fields
  onSameKeySameIntent:
    behavior: return same payment operation/result
    responseMode: current-operation-status
  onSameKeyDifferentIntent:
    status: 409
    code: IDEMPOTENCY_KEY_CONFLICT
  onConcurrentDuplicate:
    behavior: return same operation identifier
  onUnconfirmedDownstreamEffect:
    state: needs_reconciliation
  afterRetention:
    behavior: no dedup guarantee based only on old key
security:
  requireAuthentication: true
  authorizeEveryRequest: true
  tenantIsolation: true
~~~

**This is an illustrative contract document**, not OpenAPI syntax or an HTTP standard. Fields must be translated into concrete API descriptions, error responses, schemas, and tests.

### 23.1. Statements That Are Not Clear Enough

Avoid merely writing:

> “POST supports retries.”

Or:

> “Resending returns the old response.”

Because consumers still do not know:

- Does retrying create another charge?
- How is the key scoped?
- When does the key expire?
- Can we retry after 500/504 errors?
- Are concurrent retries safe?
- What happens when reusing a key with a different payload?
- Where can the client look up an uncertain operation?

A complete contract must state these points **in a testable form**.

## 24. Testing Matrix: Responses and Effects

| Scenario | What to assert |
| --- | --- |
| PUT same representation twice | Final intended resource state matches one call; responses may differ |
| PUT create then retry | May return 201 then 200/204, but does not create two equivalent resources |
| DELETE twice | Target is gone; 204/404 per contract, no duplicate business side effects |
| GET twice after another actor modifies data | Bodies may differ; GET causes no business mutation |
| POST without key sent twice | Not idempotent by default; test exposes risk of creating two operations |
| POST same key, same payload | Same operation ID, business effect not duplicated |
| POST same key, different payload | Rejected with clear error code, no second operation created |
| Two concurrent POSTs with same key | Unique claim, no double execution |
| Worker crash after claim before commit | Recovery does not leave key stuck forever or execute duplicates uncontrollably |
| Worker crash after commit before response | Retry retrieves committed result, does not re-execute |
| Downstream commits but response is lost | State unknown/reconciliation, does not automatically charge twice |
| Key expires then retried | Behavior matches retention contract and business uniqueness |
| Retry when token refreshes | Authorization still checked; no cross-tenant result leakage |
| Same key across two tenants | Does not return the other tenant's result |
| Retry PATCH appending array element | May duplicate if unprotected; do not assume idempotent |
| PUT with stale If-Match after commit | May get 412; do not assume operation did not execute |
| A and B update different intents on same version | Precondition controls lost updates, not confused with idempotency |
| Replay original response after operation completes | Client knows to GET latest status |
| Outbox event published twice | Consumer deduplicates, does not duplicate side effects |
| Attempt audits vs. commit events | Accurately counts requests vs. business operations |
| Retry storm on 503 | Backoff, rate limits, and deadlines protect the system |

### 24.1. Separating Three Types of Assertions

A test suite should include:

1. **Protocol assertions:** HTTP status codes, headers, schemas, and error codes.
2. **Business effect assertions:** payment count, total amount, versions, inventory, and business events.
3. **Resilience assertions:** timeouts, crashes, replays, concurrency, expired keys, and downstream reconciliation.

**Comparing responses alone belongs only to the first layer** and is insufficient to prove the other two layers.

## 25. Scenario Exercises with Solutions

### Exercise 1 — Two Different Responses, One Effect

A client sends `DELETE /sessions/S1`, receiving 204 the first time and 404 the second time. Can DELETE be called non-idempotent because the statuses differ?

**Hint:** No. Both calls aim for the session not to exist. Responses are not required to be identical, though 404 also does not prove the first DELETE was what removed it.

### Exercise 2 — Identical Responses, Two Charges

A POST API always returns `{"accepted":true}` yet creates a new transaction every time. Is the API idempotent?

**Hint:** No, if retrying the same intent creates two transactions. Body equality is not proof.

### Exercise 3 — PUT Creating a Resource

A client PUTs a representation to a non-existent URI. The server returns 201 first; retry returns 200. Does this violate idempotency?

**Hint:** No, if the intended state of the resource after two calls matches one call and no extra independent business resource is created.

### Exercise 4 — JSON Patch Append

PATCH `[{"op":"add","path":"/tags/-","value":"urgent"}]` is sent twice. What is the risk?

**Hint:** `urgent` may be added twice; PATCH is not idempotent by default.

### Exercise 5 — Lost Response After Commit

The Payment Service committed, but the client only sees a timeout. Can a new Idempotency-Key be used to retry the same intent?

**Hint:** It should not be. Reuse the same key per contract or query operation/reconcile; a new key may create another transaction.

### Exercise 6 — Same Key, Different Amount

First the client sends K1 with `amountMinor=125000`, then sends K1 with `amountMinor=150000`. What should the server do?

**Hint:** Detect the fingerprint mismatch and return a conflict/validation error per contract; do not quietly return the old payment or create a new payment under the same key.

### Exercise 7 — Two Workers Claiming the Same Key

Two workers see K does not exist and both charge. Is checking `exists(K)` before calling the provider enough?

**Hint:** No. There is a check-then-act race; atomic claim/unique constraint plus downstream protection is needed.

### Exercise 8 — PUT and 412

PUT uses `If-Match: v7`, the server commits v8, and the response is lost. Retry gets 412. Can we conclude PUT is not idempotent or that the first request failed?

**Hint:** No. 412 indicates the retry's precondition failed; to know whether the earlier operation committed, read/reconcile further.

### Exercise 9 — Expired Key

A client sends K1 after the idempotency storage TTL has expired. Is the server guaranteed to still deduplicate?

**Hint:** Only if the contract and business uniqueness still enforce it. Never assume old records still exist or that reusing K after TTL is safe.

### Exercise 10 — Cross-Tenant Key

Two tenants use the same string K1. If the server's key store uses only `K1` as the unique key, what is dangerous?

**Hint:** Mixed results, conflicts, or data leakage. Must scope by identity/tenant and check authorization.

### Exercise 11 — Retry 503 Means No Side Effect?

A client calls create order and receives 503. Can it conclude the order was not created and resend with a new ID?

**Hint:** No; 503 may happen after commit or at a gateway. Use status lookup, operation ID/idempotency, and bounded retries.

### Exercise 12 — Replayed Response Shows Old Status

The server replays `{"state":"queued"}` when POST is retried, while GET operation returns `{"state":"succeeded"}`. Is this an inconsistency?

**Hint:** Not necessarily; POST is replaying the historical response per contract, while GET returns current state. The API must document this clearly so clients do not think queued means the job restarted.

### Exercise 13 — Idempotency and Lost Updates

Clients A and B both send idempotent PUTs writing different addresses from the same snapshot. Can an update be lost?

**Hint:** Yes. Idempotency does not resolve two competing intents; use ETag/If-Match or equivalent concurrency control.

### Exercise 14 — Auditing Two Request Attempts

A client resends the same key after a timeout. The server saves two request attempt logs but only one `PAYMENT_COMMITTED` event. Does this contradict idempotency?

**Hint:** No. Recording multiple calls is an observational effect; avoid duplicating business commits and keep the two counts distinct.

## 26. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| “Different responses mean not idempotent” | Misjudges PUT/DELETE/GET | Verify intended business effect |
| “Identical responses mean executed once” | Hides double charges / duplicate jobs | Inspect resources/side effects |
| “POST can never be idempotent” | Misses operation-key design | Intentionally support idempotent business operations |
| “PATCH is always idempotent because it edits few fields” | Append/increment runs twice | Evaluate patch operations and preconditions |
| “504 means the server did not commit” | Creates duplicate transactions | Query status, retry same intent |
| “Having Idempotency-Key is enough” | Races or downstreams still double-execute | Atomic claim, durable state, provider dedup |
| “Same key with different payload? Just process as new” | Breaks intent identity | Fingerprinting and conflict policy |
| Unique on raw key only | Mixes tenants/operations | Scoped uniqueness + authorization |
| Caching responses without protecting effects | Client sees one result, system creates two effects | Deduplicate business commits across boundaries |
| Caching responses without noting they are historical | Client misreads operation progress | Document replay vs. current-status behavior |
| Dropping records while job is unknown | Post-TTL retry creates duplicate side effects | Preserve appropriate state/reconciliation |
| Using Idempotency-Key instead of ETag | Lost updates still happen between two intents | Combine concurrency controls |
| Retrying infinitely because method is idempotent | Retry storms, wasted load | Backoff, retry budget, deadline |
| Skipping auth checks on retry | May leak cached responses | Authn/authz on every attempt |
| Counting every retry as a new payment in audits | Inaccurate reports and hard debugging | Separate request attempts from business operations |

## 27. Idempotency Design Checklist for Integration APIs

- [ ] Defined the operation's **intended business effect** instead of using response equality as the metric.
- [ ] Classified GET/HEAD/OPTIONS/TRACE as safe/idempotent per HTTP; PUT/DELETE as idempotent; POST/PATCH as not guaranteed automatically.
- [ ] Understood that **204 then 404**, **201 then 200**, or GET bodies changing over time do not violate idempotency.
- [ ] Included tests proving **identical responses can still mask duplicated side effects**.
- [ ] For POST operations with side effects, defined an appropriate **Idempotency-Key or intent identifier**.
- [ ] Scoped keys securely by **tenant, authenticated client, and operation**, never substituting for authentication.
- [ ] Same key + same semantic payload shares one operation; **same key + changed intent** raises a clear conflict.
- [ ] Fingerprint includes only semantically meaningful fields, uses defined canonicalization, and never stores raw secrets.
- [ ] Enforced **atomic claim/unique constraints** to prevent concurrent requests from slipping past checks.
- [ ] Records track **in-progress, committed, failed final, unknown/reconciling** states, plus TTL and recovery plans.
- [ ] Business effects and idempotency records are durably coordinated within committable boundaries.
- [ ] Downstream PSPs, queues, and event consumers have their own idempotency or deduplication; never rely solely on gateway response caching.
- [ ] Clients know whether the policy is **replay original response or current operation status**, including where to query.
- [ ] Timeouts/5xx are **never interpreted as definitely uncommitted**; status lookup or reconciliation exists.
- [ ] Retries preserve key and intent, with backoff, retry budgets, deadlines, and quota compliance.
- [ ] Key retention/TTL is published; post-expiry retries are not assumed safe automatically.
- [ ] Critical domains enforce appropriate **business uniqueness invariants** beyond key TTL.
- [ ] ETag/`If-Match` or versioning is used when **lost updates** from two different intents must be prevented.
- [ ] Authorization applies to every request, including replays and operation GETs; no cross-tenant leakage.
- [ ] Audits distinguish **request attempts**, **business operations**, and **confirmed side effects**.
- [ ] Contract tests cover **PUT/DELETE differing responses, POST identical responses with duplicate effects, concurrent duplicates, crashes, after-commit timeouts, provider unknown states, expiry, and 412**.

---

**Takeaway:** **Idempotency is a property of the intended effect, not of the response sequence.** A PUT may return 201 then 200; a DELETE may return 204 then 404; GET may return newer data — all remain consistent with method idempotency. Conversely, two POSTs returning the same body do not mean double charges or duplicate jobs were avoided. In integration systems with timeouts, retries, and concurrency, identify the **same intent**, protect **business commits** durably, clearly define **response replay versus current state**, combine concurrency controls and downstream idempotency, and test against **actual side effects**. Only then do you have the foundation of a reliable API contract.
