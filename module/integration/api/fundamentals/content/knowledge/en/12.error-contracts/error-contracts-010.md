# Partial Success Results in Multi-Item Operations

## 1. When One Request Has Multiple Distinct Outcomes

In the **INTEGRATION_API_FUNDAMENTALS** module, APIs are designed as **communication contracts between systems**. That contract must help consumers understand how far a request was processed, which data actually changed, which errors can be fixed, and when retries are allowed. This becomes critical when **a single request contains multiple items**.

Suppose an order service sends a request to reserve inventory for three products:

~~~http
POST /v1/inventory-reservation-batches HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: batch-checkout-9281

{
  "orderId": "ORD-9281",
  "items": [
    {"clientItemId":"line-1","sku":"BOOK-42","quantity":2},
    {"clientItemId":"line-2","sku":"PEN-09","quantity":5},
    {"clientItemId":"line-3","sku":"BAG-11","quantity":1}
  ]
}
~~~

The inventory system may process this as:

- Line `line-1`: reserved two books.
- Line `line-2`: insufficient pen stock to reserve.
- Line `line-3`: reserved one bag.

The request cannot be described accurately with a single label like **"all succeeded"** or **"all failed."** Returning only HTTP 200 and `{"success":true}` misleads the client into assuming all three lines succeeded. Returning only HTTP 500 misleads the client into assuming none succeeded, prompting a resend that creates duplicates.

**Partial success** occurs when the outcome of a multi-item operation has **at least one item completed successfully**, while **one or more other items failed, remain pending, or have unconfirmed outcomes** per contract.

This is a **result and error design problem**, not merely a matter of picking an HTTP status code.

### Lesson Objectives

After this lesson, API designers should be able to:

1. Distinguish **atomic batches** from **best-effort batches**.
2. Design responses for **per-item outcomes**, including identifiers, statuses, and errors.
3. Separate **overall HTTP request status** from **per-item business outcomes**.
4. Select safe **retry, idempotency, reconciliation, and concurrency** strategies.
5. Manage **asynchronous partial success**, result pagination, security, performance, and compatibility.

## 2. First, Lock Down Batch Semantics

"Batch API" merely states that one request bundles multiple items; it **does not automatically define** whether items execute as one transaction or can succeed independently.

### 2.1. Two Common Models

| Characteristic | **Atomic batch — all or nothing** | **Best-effort batch — independent processing** |
| --- | --- | --- |
| Commitment unit | Entire batch | Individual item or defined item group |
| If one item is invalid | Typically rejects entire batch without committing changes | Can record that item's error and continue with other items |
| If an item fails mid-processing | Rolls back all writes within committed transaction boundary | Preserves completed outcomes for other items |
| Response for mixed outcomes | Should not occur if atomicity is truly guaranteed | Must report success/failure per item |
| Pros | Consumers easily reason about cross-item invariants | Salvages progress; one bad item does not block all others |
| Cost / Risk | Hard to guarantee across multiple databases or partners | Recovery, retries, and reconciliation are more complex |
| Good fit | Balanced ledger transfers within one transaction boundary | Data imports, record processing, independent multi-SKU holds |

**Neither model is universally better.** Choose according to business invariants.

### 2.2. Atomic Batch Example

A request posting internal accounting entries requires total debits to equal total credits. If any entry fails, the entire set must not commit.

~~~text
BEGIN TRANSACTION
  validate entry A
  validate entry B
  validate sum(debit) == sum(credit)
  insert entry A
  insert entry B
COMMIT
~~~

If validation or the transaction fails **before commit**, the system rolls back all transaction writes. The batch response can then be `422` or `409` depending on root cause and contract, without reporting "A succeeded, B failed" because policy **forbids partial commits**.

However, single-database atomicity **does not automatically extend** across payment gateways, message brokers, or external services. If an API spans multiple systems and still promises atomic batches across them, it must implement appropriate coordination and recovery—never claim "all-or-nothing" just because `BEGIN TRANSACTION` exists in one spot.

### 2.3. Best-Effort Batch Example

A contact import API receiving 1,000 email addresses can allow the 997 valid addresses to be created while returning individual errors for the remaining three.

When published policy permits **per-item independence**, the client can fix the three errors instead of resending all 1,000 items. Still, the server must return **sufficiently detailed evidence** to identify each outcome.

### 2.4. Name the Policy Explicitly

A contract may use a dedicated setting:

~~~json
{
  "mode": "best_effort",
  "items": [
    {"clientItemId":"line-1","sku":"BOOK-42","quantity":2},
    {"clientItemId":"line-2","sku":"PEN-09","quantity":5}
  ]
}
~~~

`mode` is an **API-defined field**, not an HTTP standard property. If an API supports both `atomic` and `best_effort`, document conditions, permissions, limits, and response shapes for each mode. When supporting only one model, it is usually simpler to **fix the policy per endpoint** rather than letting callers pick arbitrarily.

## 3. Three Result Levels Must Be Distinguished

In multi-item operations, there are at least three levels:

| Level | Question to Answer | Example |
| --- | --- | --- |
| **HTTP request** | How did the server receive and process the overall request? | HTTP 200, 201, 202, 422, or 503 |
| **Batch operation** | Is the overall job running, complete, failed, or partially successful? | `completed_with_errors` |
| **Item operation** | Did each item succeed, fail, remain pending, or have an unconfirmed outcome? | `line-1=succeeded`, `line-2=failed` |

These three levels do not always finish at the same time.

~~~mermaid
flowchart TD
    A["HTTP request: POST batch"] --> B{"Batch processing finished?"}
    B -- "No" --> C["HTTP 202 or 201 create job<br/>batch state = queued/running"]
    B -- "Yes" --> D["HTTP 200 with results table<br/>if contract supports it"]
    D --> E["Item 1 = succeeded"]
    D --> F["Item 2 = failed"]
    D --> G["Item 3 = succeeded"]
    C --> H["GET /operations/{id}"]
    H --> I["Final batch state<br/>per-item outcomes"]
~~~

In synchronous APIs, all three levels can appear in one response. In asynchronous APIs, the initial response only confirms **acceptance or creation of an operation resource**, while per-item outcomes are retrieved afterward.

**Foundational rule:** Never substitute the HTTP status of a **lookup call** for the outcome of **the job being looked up**. Example:

~~~http
GET /v1/batch-operations/BAT-19 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"BAT-19",
  "state":"completed_with_errors"
}
~~~

HTTP **200** means **the status GET succeeded**, while `completed_with_errors` is the **batch's outcome**.

## 4. Designing Synchronous Responses with Partial Success

Suppose `POST /v1/inventory-reservations:batchCreate` executes **synchronously** and returns a result list for every item.

### 4.1. Request with `clientItemId`

~~~http
POST /v1/inventory-reservations:batchCreate HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: batch-ORD-9281-01

{
  "orderId":"ORD-9281",
  "items":[
    {"clientItemId":"line-1","sku":"BOOK-42","quantity":2},
    {"clientItemId":"line-2","sku":"PEN-09","quantity":5},
    {"clientItemId":"line-3","sku":"BAG-11","quantity":1}
  ]
}
~~~

`clientItemId` is supplied by the caller to correlate **inputs and outputs**. The contract must mandate this ID be **unique within the batch**, with allowed length and characters. If two items intentionally duplicate `clientItemId`, the server must handle it per clear validation rules rather than misaligning results.

### 4.2. Example Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "batchId": "BAT-9281",
  "state": "completed_with_errors",
  "summary": {
    "total": 3,
    "succeeded": 2,
    "failed": 1,
    "pending": 0
  },
  "results": [
    {
      "clientItemId": "line-1",
      "outcome": "succeeded",
      "status": 201,
      "resourceId": "RSV-101",
      "resourceUri": "/v1/inventory-reservations/RSV-101"
    },
    {
      "clientItemId": "line-2",
      "outcome": "failed",
      "status": 409,
      "error": {
        "code": "INSUFFICIENT_STOCK",
        "message": "Requested quantity exceeds available stock.",
        "field": "quantity",
        "retryable": false
      }
    },
    {
      "clientItemId": "line-3",
      "outcome": "succeeded",
      "status": 201,
      "resourceId": "RSV-102",
      "resourceUri": "/v1/inventory-reservations/RSV-102"
    }
  ]
}
~~~

**Interpreting the response:**

- HTTP **200** confirms the server processed the batch request **under the best-effort contract** and produced a **complete result table**. It **does not** assert all three items succeeded.
- `state` reports the aggregate outcome. `completed_with_errors` is a **custom API business code**, not a standard HTTP status.
- `results[]` has one entry matching each `clientItemId`.
- `status` inside each entry is an **API-convention status code**, analogous to a single operation's HTTP semantics, **not three separate HTTP responses transmitted**.
- Succeeded items include IDs/URIs for downstream tracking or use.
- Failed items carry a **stable error code** and enough context to decide the next action.

Putting `201`/`409` `status` numbers inside each item is a **design choice**, not an HTTP requirement. An API can equally use just `outcome` and `error.code`. If combining both, define exact correlations so status `409` never pairs with `outcome: succeeded`.

### 4.3. When Is HTTP 200 Reasonable?

200 fits when **the overall request was processed as a batch operation** and the body provides **detailed per-item outcomes** per contract, including item errors.

For instance: the server parsed, validated, and finished processing every item, no items remain running, and no infrastructure failure compromised the reliability of the result table. Consumers must inspect `state` and `results`, **never checking only `response.ok`** and marking every item succeeded.

If **the entire request is structurally invalid, unauthorized, or unprocessable per contract**, return a **whole-request error status** rather than cramming a global failure into a 200 body.

## 5. Should You Use `207 Multi-Status`, `206 Partial Content`, or `202 Accepted`?

Seeing the word "partial" often causes confusion here.

| HTTP Status | Core Semantics | Suitable for Partial Batches? |
| --- | --- | --- |
| **200 OK** | Request succeeded per method semantics, returning a representation of the result | **Yes**, when the batch contract specifies per-item outcomes in the response body |
| **201 Created** | One or more resources created, with a primary created resource | **Yes** when creating a **batch/job resource**, without implying all inner items succeeded |
| **202 Accepted** | Request accepted for processing, not yet complete | **Yes** for async batches; not yet the final result |
| **206 Partial Content** | Server delivers part of a representation for a **Range request** | **Never use** to mean "some batch items succeeded"; this is byte/unit range semantics, not partial business success |
| **207 Multi-Status** | Code from **WebDAV**, conveying multiple statuses across resources/operations | Seen in WebDAV ecosystems; in ordinary JSON APIs **not used by default** |
| **4xx/5xx** | Request/protocol/server-level failure | Use when the overall request cannot be processed as committed or lacks reliable results |

### 5.1. Why Not Use `206`?

`206 Partial Content` belongs to **range requests**, such as a client requesting bytes 0–999 of a file. It **does not** mean 60% of business transactions succeeded.

Wrong:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/json

{"succeeded":2,"failed":1}
~~~

For a batch outcome, this status misleads clients, caches, and intermediaries about HTTP semantics. Use a status matching **the batch operation**, and express mixed outcomes inside a clearly defined response schema.

### 5.2. What Is `207 Multi-Status`?

`207 Multi-Status` is defined in **WebDAV (RFC 4918)** to represent multiple statuses for multiple resources or operations. WebDAV defines its own response format, typically XML-based.

For a typical JSON API:

- There is no universal rule that **all mixed outcomes must return 207**.
- If using 207 outside WebDAV, you must **specify body shape, per-item statuses, client/SDK behavior, and gateway handling**; never assume tooling understands item statuses automatically.
- Some consumers only check `2xx`, so they **must still inspect the body** even when receiving 207.
- For many APIs, **200 with a clearly contracted `results[]`** is simpler and more compatible.

Do not invent an organization-wide "standard" around an uncommon status code when the more important piece—**per-item semantics**—remains undefined.

### 5.3. `201` and a Created Batch Resource

If the request creates a **batch operation resource** with a durable URI:

~~~http
HTTP/1.1 201 Created
Location: /v1/reservation-batches/BAT-9281
Content-Type: application/json

{
  "batchId":"BAT-9281",
  "state":"queued"
}
~~~

201 confirms **the batch resource was created**. It **does not** promise all contained reservations finished creating. The provider must document **which resource was created**, what terminal states look like, and how to query them.

### 5.4. `202` for Background Batches

~~~http
HTTP/1.1 202 Accepted
Location: /v1/batch-operations/BAT-9281
Content-Type: application/json

{
  "operationId":"BAT-9281",
  "state":"queued",
  "statusUrl":"/v1/batch-operations/BAT-9281"
}
~~~

202 is **noncommittal** regarding the final processing outcome. The contract must provide a way to monitor progress, and the system should durably persist the request before confirming acceptance. Never return 202 and then drop the request if a process crashes without recovery.

## 6. Batch-Level Errors vs. Item-Level Errors

### 6.1. Request/Batch-Level Errors

These errors prevent the server from **reliably processing the overall request** per contract:

- Body is invalid JSON or fails top-level schema.
- Missing `items`, `items` is not an array, or exceeds `maxItems`.
- Missing authentication or unauthorized to call the endpoint.
- Unsupported processing mode or conflicting batch parameters.
- Unable to durably persist the job/operation when promising acceptance.
- System cannot verify overall outcomes and lacks a reliable status reporting path.

Example:

~~~http
POST /v1/inventory-reservations:batchCreate HTTP/1.1
Content-Type: application/json

{"items":"not-an-array"}

HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-batch",
  "title":"Invalid batch request",
  "status":422,
  "detail":"items must be an array."
}
~~~

Here, the server **does not process individual items** because `items` has the wrong type. Returning a clear request-level error is far better than fabricating `results[]` for uniterable input.

### 6.2. Item-Level Errors

These occur when the batch structure is valid, yet **a specific item** fails conditions:

| Error | Example | Typical Appropriate Decision |
| --- | --- | --- |
| Validation | `quantity=0` on line 2 | Fail only line 2 if contract allows independent items |
| Not found | SKU does not exist | Item error with `clientItemId` and stable code |
| Business conflict | Insufficient inventory | Code `INSUFFICIENT_STOCK`; caller chooses new quantity/product |
| Item authorization failure | Accessing another tenant's warehouse | Item error or reject entire batch per security policy |
| Per-item rate limit | Partner throttles individual calls | Appropriate retry info; do not auto-retry every item |
| Downstream timeout | Reservation result unconfirmed | **Never claim "failed without changes"** if state is uncertain |

**Hard case:** A technical failure does not always justify concluding an item **had zero side effects**. If downstream committed yet the response dropped, the item may sit in **unknown/pending reconciliation** rather than definite failure.

### 6.3. Can One Error Halt the Entire Batch?

Yes, if the contract specifies **fail-fast**, **atomic batch**, or an item violates a global invariant (e.g., total batch payment cap or matching account ownership).

The contract must answer:

1. Upon hitting a failed item, does the server **continue or stop**?
2. Are items committed prior to stopping preserved?
3. What status do unattempted items receive—`skipped`, `not_started`, or `pending`?
4. Can consumers resubmit unexecuted items?

Never label **unexecuted** items as `failed`, because those two states drive completely different retry decisions.

## 7. What Makes a Per-Item Result Schema Easy to Use?

A solid partial batch contract usually includes **correlation IDs**, **status**, **results**, and **recovery metadata**.

| Field | Purpose | Recommendation |
| --- | --- | --- |
| `clientItemId` | Matches input to output | Client-supplied, unique within batch, preserved on retries of same intent |
| `outcome` | Item processing state | Published enum: `succeeded`, `failed`, `pending`, `unknown`, `skipped`... |
| `resourceId` / `resourceUri` | Identifier of created/modified resource | Return whenever succeeded outcome needs downstream reference |
| `error.code` | Stable error code for programmatic handling | Independent of `message` wording/language |
| `error.message` | Human-readable explanation | Free of stack traces or secrets |
| `error.field` / `path` | Faulty input location | Clear JSON Pointer or field-naming convention |
| `error.retryable` | Error handling hint | **Hint only** alongside idempotency policy; never replaces safety checks |
| `status` | HTTP-like code for the item | Use only if semantics and relation to `outcome` are standardized |
| `updatedAt` / `completedAt` | Timestamp result was recorded | Distinguish server timestamp from downstream timestamp |
| `operationId` | Tracks running/uncertain item | Ensure status endpoint enforces authorization |

### 7.1. Always Provide Exact Item Matching

**Never rely solely on array index order** in `results[]` to align with `items[]`. Servers may process items concurrently and return results in completion order. Safe clients correlate using `clientItemId` or an equivalent stable identifier.

If an API guarantees preserving input order, document and test it—yet item IDs still make logs, retries, and reconciliation far more reliable.

### 7.2. Distinguishing `failed` from `unknown`

Example:

~~~json
{
  "clientItemId":"line-4",
  "outcome":"unknown",
  "operationId":"OP-441",
  "error":{
    "code":"UPSTREAM_RESULT_NOT_CONFIRMED",
    "message":"The downstream result has not been confirmed.",
    "retryable":false
  }
}
~~~

`retryable:false` here tells the client **not to immediately replay directly**, since the first attempt's outcome is unconfirmed. It **does not** mean the operation failed; the contract may require polling or waiting for reconciliation.

### 7.3. Successful Outcomes Still Need Enough Info

Avoid returning only:

~~~json
{"clientItemId":"line-1","success":true}
~~~

when callers need the resource ID, new state, ETag, or URL. For bulk creation, returning `resourceId`/`resourceUri` prevents callers from **re-querying by non-unique attributes**.

### 7.4. Bounding Size and Verbosity

A response carrying thousands of errors grows huge. Specify `maxItems`, `message` length limits, how multiple validation errors on a single item are represented, and when to switch to a **job resource + paginated results**.

## 8. Defining the State Set and Consistency Checks

A result model can use:

| Item Outcome | Contract Meaning |
| --- | --- |
| `succeeded` | Item operation finished and primary side effects are confirmed within committed scope |
| `failed` | Operation reached a terminal error and the system knows enough to guide handling; clarify whether any side effects remain |
| `pending` | Accepted/queued or running, no terminal result yet |
| `skipped` | Item was never executed due to fail-fast policy, failed dependency, or filtering |
| `unknown` | Unconfirmed whether committed; requires status check/reconciliation |

This is a **recommended taxonomy**, not an HTTP enum. APIs can pick other names as long as states faithfully express **what is actually known**.

### Do Not Overuse `failed`

An item can:

1. Fail validation **before any side effects occur**.
2. Fail mid-transaction and roll back completely within committed boundaries.
3. Time out during commit so the server **cannot tell** whether it committed.
4. Complete Step A in one system while Step B in another system fails.

If all four report `failed`, clients may retry cases 3 and 4 and create duplicates. Where needed, extend responses with explicit `resolutionState` or `effectState` fields instead of cramming everything into a boolean.

Example of an item with partial side effects:

~~~json
{
  "clientItemId":"line-5",
  "outcome":"failed",
  "effectState":"compensation_pending",
  "error":{
    "code":"PAYMENT_CAPTURED_STOCK_RELEASE_FAILED",
    "message":"The operation requires reconciliation."
  }
}
~~~

`effectState` here is a custom design convention. Consumers must handle it properly: **never assume funds were refunded or stock was released** solely because `outcome` is `failed`.

## 9. When to Return Summaries and How to Reconcile Counts

A summary gives clients a quick overview, yet must stay consistent with items and counting rules.

Example:

~~~json
{
  "batchId":"BAT-9281",
  "state":"completed_with_errors",
  "summary":{
    "total":5,
    "succeeded":2,
    "failed":1,
    "pending":0,
    "skipped":1,
    "unknown":1
  }
}
~~~

If each item has **exactly one** outcome from those five states, the counting invariant must hold:

~~~text
total = succeeded + failed + pending + skipped + unknown
5     = 2         + 1      + 0       + 1       + 1
~~~

If an API allows an item to be both `failed` and `compensation_pending`, place compensation state in **a separate field**, never double-counting one item across peer outcome buckets.

### 9.1. Summaries in Paginated Responses

For large batches, `results[]` may hold **only one page** while `summary` covers **the entire batch**. Clarify:

- Does `summary.total` cover the whole batch or the current page?
- Is `results.length` the page count or total count?
- Is `nextCursor` used to fetch subsequent pages?
- Are summary numbers **provisional while the job runs** or final?
- When state changes during pagination, do clients get a **consistent snapshot**?

Never let clients assume `summary.total === results.length` when responses are paginated.

### 9.2. Batch States

A state model can look like:

~~~text
accepted -> running -> completed
                    -> completed_with_errors
                    -> failed
                    -> needs_reconciliation
~~~

`completed_with_errors` covers batches where all items reached terminal `succeeded` or `failed` outcomes. If `unknown` items or incomplete compensations remain, `needs_reconciliation` is safer than claiming complete termination. Contracts must clearly define **terminal states**.

## 10. Idempotency at Two Scopes: Batch and Individual Item

Partial success poses a unique trap: **retrying the whole batch can re-execute items that already succeeded**.

### 10.1. Lost Response Example

~~~mermaid
sequenceDiagram
    participant C as Order Service
    participant B as Batch API
    participant D as Inventory
    C->>B: POST batch (K), items A B C
    B->>D: Reserve A
    D-->>B: A succeeded
    B->>D: Reserve B
    D-->>B: B failed
    B->>D: Reserve C
    D-->>B: C succeeded
    B--xC: Response lost
    Note over C: Client sees timeout, outcome unknown
    C->>B: Retry same K and payload
    B-->>C: Replay or look up results for same intent
~~~

Without duplicate protection, the second request could create extra reservations for A and C.

### 10.2. Batch-Level Idempotency Key

Clients can send:

~~~http
Idempotency-Key: batch-ORD-9281-01
~~~

A batch-level idempotency contract must specify:

| Rule | Requirement |
| --- | --- |
| **Scope** | Keys partitioned by tenant, caller, endpoint/operation |
| **Payload fingerprint** | Same key with different content is rejected, never run as a new batch |
| **Retention TTL** | How long results/operations persist and client retry window |
| **Concurrent duplicate** | Two concurrent requests with the same key never execute two batches |
| **Replay output** | How batch ID, location, state, and results replay |
| **In-flight batch** | Request with same key returns existing operation, never spawns an independent job |
| **Security** | One tenant cannot use a key to read another tenant's results |

**An idempotency header creates no guarantees on its own.** The server must persist key records, detect duplicates, and coordinate result persistence with business mutations inside an appropriate consistency boundary.

### 10.3. Per-Item Duplicate Protection

Suppose a caller fixes three failed items and resubmits **only those three items** in a new batch. The old batch's idempotency key **cannot apply** to the new batch with a different payload.

Hence **per-item business intent identifiers** may be needed, such as:

~~~json
{
  "orderId":"ORD-9281",
  "items":[
    {
      "clientItemId":"line-2",
      "itemRequestId":"reserve-ORD-9281-line-2",
      "sku":"PEN-09",
      "quantity":3
    }
  ]
}
~~~

`itemRequestId` here lets the server recognize the exact same reservation request. Yet **changing quantity from 5 to 3 is a different intent** if the contract includes quantity in the payload fingerprint. Never unconditionally reuse an old intent's identifier for modified content.

A clear design can layer:

- **Batch key** protecting resends of the same batch.
- **Item operation key** protecting individual items when split out or retried independently.
- **Business uniqueness constraint** protecting invariants such as one active reservation per order line.

These layers complement one another; simpler problems need fewer layers, as long as chosen guards uphold business invariants.

### 10.4. Retry Only Eligible Items

If `line-2` failed due to insufficient stock, retrying immediately with the same quantity accomplishes nothing. Callers may need to pick another SKU, lower quantity, or wait for restocking. If the error was a transient 503 and the operation is idempotent, retrying can make sense.

Never treat every `failed` item as "retry now," and especially **never auto-retry `unknown` items** before verifying whether side effects committed.

## 11. Retry Guidance Must Be a Contract, Not Guesswork

An item result might include:

~~~json
{
  "clientItemId":"line-2",
  "outcome":"failed",
  "error":{
    "code":"UPSTREAM_TEMPORARILY_UNAVAILABLE",
    "message":"Inventory provider is temporarily unavailable.",
    "retryable":true,
    "retryAfterSeconds":30
  }
}
~~~

`retryAfterSeconds` is a **custom application field**, not the HTTP `Retry-After` header. Here, 30 seconds is simply a **suggested wait before retrying**, still subject to quotas, deadlines, idempotency, and whether prior side effects occurred.

### 11.1. Decision Table by Item Outcome

| Outcome | Consumer Action |
| --- | --- |
| `succeeded` with resource ID | Store ID/result, **do not resend creation** |
| `failed` due to structure or validation | Fix data and submit a **new intent** when appropriate |
| `failed` due to business conflict | Read current state and resolve conflict |
| `failed` due to transient error confirmed **uncommitted** | Bounded retry per contract |
| `pending` | Wait/poll the current operation, do not spawn a duplicate job |
| `skipped` | Inspect skip reason, dependencies, and execution conditions |
| `unknown` after downstream timeout | **Reconcile/query outcome** before deciding whether to retry |

### 11.2. Backoff, Jitter, and Retry Budgets

When many items fail due to downstream overload, retrying thousands of items simultaneously worsens the outage.

Illustrative concept:

~~~text
retry_delay = min(max_delay, base_delay * 2^attempt) + jitter
~~~

This formula is illustrative. Production requires capping attempts, total duration, concurrent retrying items, and honoring API rate-limit guidance.

**Note:** Batch retries interact with the **overall request deadline**. If a caller has a 5-second budget, never refresh the deadline endlessly on each item, redirect, or retry.

## 12. When the Server Cannot Confirm an Item

A tricky scenario:

1. Batch API sends a charge command for Item A.
2. Payment provider charges successfully.
3. Connection drops before Batch API receives confirmation.
4. Batch API does not know whether A was charged.

In that case:

- Never report `failed` implying "not charged."
- Never automatically re-issue the charge with a new transaction ID.
- Require **payment request IDs**, provider lookup capabilities, idempotency, and reconciliation.

The response can represent this as:

~~~json
{
  "clientItemId":"pay-A",
  "outcome":"unknown",
  "operationId":"PAY-OP-91",
  "error":{
    "code":"PAYMENT_RESULT_UNCONFIRMED",
    "message":"Payment outcome is pending verification."
  }
}
~~~

After reconciliation, the server updates it to `succeeded` with `paymentId` or `failed` with an explanation.

**A trustworthy "partial" response does not require final outcomes for every single item.** When uncertain, **explicitly represent the uncertainty** and give consumers a continuation path instead of fabricating certainty.

## 13. Asynchronous Batches: Accepting Work and Tracking Progress

With 100,000 items, a synchronous HTTP request waiting for every item typically fails on timeouts, memory, and resilience.

### 13.1. Starting the Operation

~~~http
POST /v1/import-jobs HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: import-tenant81-20261127

{
  "sourceFileId":"FILE-81",
  "mode":"best_effort"
}

HTTP/1.1 201 Created
Location: /v1/import-jobs/JOB-81
Content-Type: application/json

{
  "jobId":"JOB-81",
  "state":"queued"
}
~~~

Here `201` confirms **the job resource was created**, not that importing finished. Another API might return `202` indicating acceptance, provided status monitoring and durability commitments are documented.

### 13.2. Monitoring Status

~~~http
GET /v1/import-jobs/JOB-81 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId":"JOB-81",
  "state":"running",
  "summary":{
    "total":100000,
    "succeeded":65000,
    "failed":120,
    "pending":34880
  },
  "resultsUrl":"/v1/import-jobs/JOB-81/results"
}
~~~

The sample counts satisfy:

~~~text
100000 = 65000 + 120 + 34880
~~~

While the job runs, `summary` updates on subsequent GETs. The API must document `pending` as **no terminal outcome yet**, potentially encompassing queued/running unless split out.

### 13.3. Retrieving Paginated Results

~~~http
GET /v1/import-jobs/JOB-81/results?limit=2 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {
      "clientItemId":"row-1",
      "outcome":"succeeded",
      "resourceId":"CUS-101"
    },
    {
      "clientItemId":"row-2",
      "outcome":"failed",
      "error":{"code":"INVALID_EMAIL","field":"email"}
    }
  ],
  "page":{
    "limit":2,
    "nextCursor":"opaque-token"
  }
}
~~~

Here, `items[]` is **one page of results**, not all items. Cursors must be treated as opaque tokens; clients never construct or mutate them. For jobs mutating mid-pagination, define snapshot or stable ordering rules to prevent skipped or duplicated items.

### 13.4. When Does a Job Terminate?

A job can conclude in:

- `completed`: every item finished meeting success criteria.
- `completed_with_errors`: every item reached a terminal outcome, with some failures.
- `failed`: entire job could not continue or violated its commitment, per definition.
- `needs_reconciliation`: one or more items have unverified side effects.
- `cancelled`: cancelled by the user, while documenting what happens to already-committed items.

**Cancelling a job does not automatically roll back succeeded items.** If business rules require undoing them, define a separate compensation or reversal mechanism.

## 14. Input Validation: Rejecting the Whole Batch vs. Returning Per-Item Errors

Validation can be split into **three layers**:

| Layer | Example | Policy |
| --- | --- | --- |
| **Envelope** | `items` is not an array, exceeds limit, missing tenant scope | Reject overall request before processing items |
| **Item schema** | One item missing SKU, quantity not an integer | Can fail individual items in best-effort; reject all in atomic mode |
| **Business validation** | Out of stock, locked customer, missing foreign key | Depends on independent/atomic contract and current state |

### 14.1. Why Whole-Batch Validation Helps

If an endpoint caps `maxItems: 100`, a 10,000-item request can be rejected **right at the envelope layer** to protect CPU/memory and avoid generating 10,000 useless item errors.

If `clientItemId` values collide, the contract can reject the whole batch because unique input–output mapping breaks down. That is a **batch-structure error**, not a single-product error.

### 14.2. When Per-Item Validation Helps

When importing 1,000 profiles where 3 have invalid phone numbers, **997 valid profiles can be accepted** if no global constraint prevents it.

Example item error:

~~~json
{
  "clientItemId":"row-17",
  "outcome":"failed",
  "error":{
    "code":"INVALID_PHONE",
    "message":"Phone number does not match the required format.",
    "path":"/items/16/phone",
    "retryable":false
  }
}
~~~

`path` here follows **JSON Pointer relative to the original request**; index 16 is the 17th element under 0-based indexing. If inputs arrive as uploaded files processed later, error paths can reference **row numbers** or `clientItemId` instead of JSON Pointer. Document the rule clearly.

## 15. Should Problem Details Be Placed Inside Every Item Error?

**Problem Details for HTTP APIs (RFC 9457)** defines an HTTP problem format typically using media type `application/problem+json`.

Request-level error example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/batch-too-large",
  "title":"Batch request exceeds limit",
  "status":422,
  "detail":"The maximum number of items is 100."
}
~~~

For **partial success**, the overall response can be standard success JSON (`application/json`) where each item carries its own **error object**:

~~~json
{
  "clientItemId":"row-17",
  "outcome":"failed",
  "error":{
    "code":"INVALID_PHONE",
    "message":"Phone number is invalid.",
    "path":"/items/16/phone"
  }
}
~~~

Not every nested error object needs to be a **full Problem Details document**. If reusing a similar shape, explicitly define required fields, `type`, `title`, `status`, and interpretation. Any `status` inside a nested problem **is not the overall HTTP response status**.

### 15.1. Prefer Stable Machine Codes

Avoid letting consumers write:

~~~text
if error.message contains "out of stock":
    askCustomerToChangeQuantity()
~~~

Wording may be edited or translated. Instead use:

~~~text
if error.code == "INSUFFICIENT_STOCK":
    showStockCorrectionFlow()
~~~

Codes like `INSUFFICIENT_STOCK`, `INVALID_SKU`, and `UPSTREAM_UNAVAILABLE` must document meaning, retryability, terminal category, and extensibility.

### 15.2. Never Disclose Sensitive Data

Per-item errors **must not** expose account balances, another tenant's data, stack traces, SQL queries, tokens, or unauthorized user info. APIs can fold 403/404 cases into non-disclosing messages per security policy.

## 16. Transactions and Side Effects with Mixed Outcomes

A batch may touch multiple systems:

~~~mermaid
flowchart LR
    A["Batch API"] --> B["Order DB"]
    A --> C["Inventory Service"]
    A --> D["Payment Service"]
    B --> E["Event / Outbox"]
    C --> F["Reservation DB"]
    D --> G["Payment Provider"]
~~~

### 16.1. No Default Cross-System Rollback

If Item A reserves stock, Item B captures payment, and Item C fails validation, a batch reporting `completed_with_errors` does not let the client assume **A and B rolled back**.

When business rules require "reserve all items or reserve none," simple best-effort is insufficient. You may need a **check/reserve/release workflow** executing compensation if not all items succeed.

### 16.2. Sagas and Compensation

Reference workflow:

~~~text
reserve A -> succeeded
reserve B -> succeeded
reserve C -> failed (out of stock)

business rule: all items must be reserved together

release A -> pending
release B -> succeeded
final result -> needs_reconciliation
~~~

Because `release A` is still pending, never report "all rolled back." **Compensation is not an atomic transaction rollback**; it is a business action that can fail, lag, or require separate retries.

### 16.3. Transactional Outbox and Duplicate Events

If a server commits item state and crashes before emitting events, downstream misses the success. Use a **transactional outbox**: persist state mutations and outbox events in the same local transaction, then let a worker relay events.

Outbox relays can emit duplicate events upon worker restarts; consumers must deduplicate by event ID. **Partial success** especially requires events tied to **item IDs, operation IDs, and versions**, rather than a vague "BatchCompleted" missing specifics.

## 17. Dependencies Between Items: Not Every Batch Is Independent

Some items depend on earlier items' outcomes, for example:

~~~text
Item A: create customer
Item B: create order for customer A
Item C: create payment request for order B
~~~

If A fails, B and C must not run blindly as independent items.

### 17.1. Representing Dependencies

A custom contract might support:

~~~json
{
  "mode":"best_effort",
  "items":[
    {"clientItemId":"A","action":"create_customer","payload":{"name":"An"}},
    {"clientItemId":"B","action":"create_order","dependsOn":["A"],"payload":{"totalMinor":250000}},
    {"clientItemId":"C","action":"create_payment","dependsOn":["B"],"payload":{"amountMinor":250000}}
  ]
}
~~~

This is an **illustrative orchestration pattern**, not a recommendation to build an arbitrary-action endpoint. If implemented, strictly bound action types, schemas, permissions, dependency depth, and execution order. In many systems, **purpose-built workflows** beat generic batches.

If A fails:

~~~json
{
  "results":[
    {"clientItemId":"A","outcome":"failed","error":{"code":"INVALID_CUSTOMER"}},
    {"clientItemId":"B","outcome":"skipped","reason":"DEPENDENCY_FAILED","dependsOn":["A"]},
    {"clientItemId":"C","outcome":"skipped","reason":"DEPENDENCY_NOT_EXECUTED","dependsOn":["B"]}
  ]
}
~~~

Key point: **skipped does not mean attempted and failed**. Callers must fix A or replay the workflow per rules, never independently retrying B or C.

### 17.2. Ordering and Concurrency

For **independent** items, servers can process concurrently for throughput. For dependent items, enforce deterministic ordering. Contracts should specify:

- Can items run **out of input order**?
- Is commit order guaranteed, or only final outcomes?
- Is referencing the same resource twice in one batch permitted?
- Are locks or version checks used to prevent racing edits?

Never rely on array index order to assume two updates on the same object serialize safely.

## 18. Batch Size, Timeouts, and Backpressure

Partial success is not only about data errors; it directly impacts performance and reliability.

### 18.1. Choosing Reasonable Limits

| Factor | Consequence If Unbounded |
| --- | --- |
| `maxItems` | One request ties up CPU/DB connections for far too long |
| Body size | Parser/validator exhausts RAM |
| Per-item concurrency | Overloads databases or downstream APIs |
| Returned error count | Enormous error payloads wasting bandwidth |
| Retrying items | Triggers retry storms when downstream slows down |
| Result retention period | Unbounded storage growth and historical data risk |

For example, if a batch has **1,000 items** averaging **0.2 seconds** sequentially, total processing reaches **200 seconds**. Parallelism cuts wall time if capacity exists, yet excessive concurrency can slow down DBs, networks, or providers even further.

Base batch limits and concurrency on **empirical measurement**, never raising `maxItems` arbitrarily just to cut HTTP request counts.

### 18.2. Switching to Async When Needed

Consider a **job resource** when:

- Processing exceeds typical request deadlines.
- Item counts are large and downstream latency varies widely.
- Progress and partial outcomes must be tracked durably.
- Callers can poll for results or receive events/webhooks.
- Operations need post-network-failure reconciliation.

Never use `202` to "hide" server overload. Pair it with durable queues, admission limits, worker retries, result TTLs, and explicit overload signaling.

## 19. Security Specific to Per-Item Batches

A batch can span **multiple resources or users**. Permission to call the batch endpoint **does not imply** authorization across every contained item.

### 19.1. Item-Level Authorization

Suppose a request updates 100 accounts, one belonging to another tenant. Two policy options:

1. **Reject the entire batch** if any item falls outside scope, avoiding inconsistent partial states or leaks.
2. **Process permitted items**, returning non-disclosing 403/404 errors on unauthorized items per policy.

Both can be valid if documented clearly, especially for sensitive data. Never disclose emails, accounts, or resources belonging to another tenant in error payloads.

### 19.2. Securing Result Endpoints

If a response exposes `resultsUrl` or `operationId`:

- Every **GET status/results** call must authenticate and authorize.
- Never treat an operation ID as **a bearer secret granting access**.
- Result pagination and cursors must stay bound to tenant, permissions, and filters.
- Prevent User A from guessing User B's `batchId` to read results.
- Logs must redact tokens, payment data, and sensitive payloads.

### 19.3. Size and Malicious Input Testing

Bound item counts, JSON depth, string lengths, duplicate IDs, error counts, query cost, and concurrency. If an API accepts URLs inside items, validate destinations against SSRF—schema validation alone is not enough.

## 20. Observability and Investigating Mixed-Outcome Batches

Logging merely "Batch succeeded" or "Batch failed" is useless.

### 20.1. IDs That Aid Tracing

| ID | Scope | Role |
| --- | --- | --- |
| **HTTP request ID** | One network call | Finds trace/logs for a specific attempt |
| **Batch ID / operation ID** | One multi-item job | Tracks long-lived state |
| **Client item ID** | One item from caller's view | Links inputs, outputs, and fixes |
| **Business resource ID** | Real committed resource | Verifies final state and downstream handoffs |
| **Idempotency key** | One safely replayable intent | Detects duplicates and replays outcomes |
| **Event ID** | One integration event | Deduplicates published/received events |

Never swap these IDs arbitrarily. A batch can be called multiple times across retries while remaining **one batch operation**; one business resource can emit many events.

### 20.2. Metrics Worth Tracking

- Counts of batches accepted, completed, completed with errors, failed, and needing reconciliation.
- Item counts of `succeeded`, `failed`, `skipped`, `unknown` by operation type.
- Error rates by stable code and downstream service.
- Latency from `accepted` to terminal outcome (p95/p99).
- Retry counts, duplicate request detections, and deduplication hit rate.
- Queue depth, worker saturation, and expired jobs.
- Items requiring manual intervention or compensation.

Avoid putting `clientItemId` or user-supplied data into **unbounded metric labels**. Keep those in access-controlled logs and traces with retention rules.

### 20.3. Audit Trails for Reconciliation

For payments, refunds, or privilege grants, audit who submitted the batch, which items touched which resources, timestamps, downstream outcomes, and retry/compensation decisions. Audits must follow security policies without dumping raw sensitive payloads indiscriminately.

## 21. OpenAPI Contracts: Expressing Per-Item Results

OpenAPI must specify **overall request status** and **per-item schemas**, rather than writing "200 OK" and leaving consumers guessing the body.

**Abbreviated** example:

~~~yaml
paths:
  /v1/inventory-reservations:batchCreate:
    post:
      summary: Create inventory reservations in best-effort mode
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateReservationBatchRequest'
      responses:
        '200':
          description: >
            Batch processed. Inspect each item outcome;
            200 does not mean all items succeeded.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ReservationBatchResult'
        '422':
          description: Invalid batch envelope or unsupported request
          content:
            application/problem+json:
              schema:
                type: object

components:
  schemas:
    ReservationBatchResult:
      type: object
      required: [batchId, state, summary, results]
      properties:
        batchId:
          type: string
        state:
          type: string
          description: Batch-level status, may include completed_with_errors
        summary:
          type: object
          required: [total, succeeded, failed, pending]
          properties:
            total: {type: integer, minimum: 0}
            succeeded: {type: integer, minimum: 0}
            failed: {type: integer, minimum: 0}
            pending: {type: integer, minimum: 0}
        results:
          type: array
          items:
            $ref: '#/components/schemas/ReservationItemResult'
    ReservationItemResult:
      type: object
      required: [clientItemId, outcome]
      properties:
        clientItemId: {type: string}
        outcome:
          type: string
          enum: [succeeded, failed, pending, skipped, unknown]
        resourceId: {type: string}
        error:
          type: object
          properties:
            code: {type: string}
            message: {type: string}
            retryable: {type: boolean}
~~~

This is an **abbreviated teaching sample**, omitting `CreateReservationBatchRequest`, full constraints, operationId, security, item-level `status`, errors, and consistency rules. In real implementations, use `oneOf` or conditional schemas if enforcing:

- `succeeded` items **must have `resourceId`** and no error.
- `failed` items **must have `error.code`** and never claim a newly created resource.
- `pending/unknown` items **must provide a status lookup path**.

When adding new `outcome` values, plan **client compatibility**. Closed enums in codegen can break deserialization on older clients; open enums or API versioning may be required.

## 22. Compatibility: Which Changes Can Break Clients?

| Change | Risk |
| --- | --- |
| Switching from "atomic" to "best-effort" | Old clients assume an error means zero items committed |
| Switching mixed outcomes from 4xx to 200 + results | Old clients only catch exceptions and ignore item failures |
| Switching synchronous 200 to async 202 | Old clients assume completion when work was only accepted |
| Removing `clientItemId` or changing its meaning | Breaks matching between inputs and outputs |
| Changing `results[]` from array to object map | Breaks client structure parsing |
| Changing `failed` to `unknown` undocumented | Clients retry or skip erroneously |
| Adding new `error.code` or `outcome` | Exhaustive switches without unknown branches break |
| Changing default `retryable` | Consumers auto-retry causing duplicate side effects |
| Shortening batch result retention TTL | Old clients fail late reconciliation |
| Lowering `maxItems` limit | Clients sending large batches get rejected |

**Compatibility includes semantics**, not just JSON syntax. Adding `summary.failed` can be backward-compatible, whereas switching from all-or-nothing to per-item commits is a major behavioral break even when both use JSON.

When migrating, use new versions, explicit capability negotiation, per-tenant rollouts, or parallel phases; above all, **never cause old consumers to misinterpret committed states**.

## 23. Case Study: Importing 5,000 Customer Profiles

### 23.1. Requirements

A CRM receives a CSV containing 5,000 profiles. Some rows have invalid emails, some customers already exist, and many rows are valid. The system wants to keep valid rows, let users fix and resubmit failed rows, and prevent duplicate customers.

### 23.2. Proposed Design

1. Client uploads file to authorized storage and receives `fileId`.
2. Client sends **POST /v1/customer-import-jobs** with `fileId` and `Idempotency-Key`.
3. Server creates the job resource, confirms processability, returns `201` and `Location`.
4. Worker processes each row, checking schema and business rules.
5. Worker persists outcomes keyed by **row number and `clientRowId`**, plus customer ID on creation success.
6. Job exposes `GET /jobs/{id}` and `GET /jobs/{id}/results?cursor=...`.
7. Client downloads error rows, lets users fix them, and submits a **new import job containing only corrected rows** with a fresh intent ID.

### 23.3. Final Response

~~~json
{
  "jobId":"JOB-5000",
  "state":"completed_with_errors",
  "summary":{
    "total":5000,
    "succeeded":4940,
    "failed":60,
    "pending":0
  },
  "resultsUrl":"/v1/customer-import-jobs/JOB-5000/results",
  "failureReportUrl":"/v1/customer-import-jobs/JOB-5000/failures"
}
~~~

Returning 5,000 result objects in one payload is unnecessary. Offer a downloadable report or paginated endpoint, documenting access control and TTL.

### 23.4. Retry Rules

- **Do not recreate** the 4,940 succeeded customers.
- Rows failing validation are **corrected before resubmission**.
- Duplicate customer rows follow explicit create/upsert rules; never treat duplicates as silent failures or successes unless documented.
- If a row is `unknown` from a database timeout, **query by external customer ID or operation ID** before retrying.
- Create a new batch for corrected rows—never reuse the old idempotency key with a modified payload.

### 23.5. Acceptance Criteria

| Scenario | What to Verify |
| --- | --- |
| 5,000 rows with 60 deterministic errors | Summary and item results accurately reflect 4,940/60 |
| Same job request sent twice due to timeout | Only one job/intent executes per idempotency |
| Two rows share an external ID | Deterministic duplicate detection and outcome |
| Item commits then worker crashes before recording result | Recovery/reconciliation prevents creating a second customer |
| Job completes yet consumer fetches late | Results stay accessible within committed retention window |
| Row belongs to another tenant | Unauthorized write blocked and zero data leaked |
| Client downloads failure report | Contains only authorized errors with clear row ID and error code |

## 24. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Returning `{"success":true}` when items failed | Caller assumes everything succeeded | Provide explicit `state`/`summary`/`results[]` |
| Returning 500 for committed mixed outcomes | Caller retries whole batch, causing duplicates | Separate item errors from overall request errors |
| Using 206 to mean 50% of items succeeded | Violates HTTP Range semantics | Use appropriate batch status and detailed body |
| Using 207 without defining JSON schema | Clients misunderstand or skip nested statuses | Use deliberately; document and test thoroughly |
| Matching inputs/outputs by array index | Concurrent execution scrambles mapping | Use stable `clientItemId` |
| Failing to separate `failed` and `unknown` | Retries replay already-committed transactions | Track uncertain state and reconcile |
| Omitting created resource IDs on success | Cannot resume cleanly after timeouts | Return `resourceId`/URI |
| Reusing one idempotency key across mutated payloads | Mixes old and new intents | Fingerprint payloads and reject improper reuse |
| Minting a new operation on every GET/status retry | Spawns multiple workflows for one task | Use durable operation identifiers |
| Summary counts disagree with items | Misleading reports, failed reconciliation | Enforce counting invariants and test consistently |
| Returning 100,000 errors in one response | Exhausts RAM/bandwidth, triggers timeouts | Job resource plus pagination/reports |
| Acting on items belonging to another tenant | Object-level authorization vulnerability | Authorize every item or reject whole batch |
| Assuming job cancellation rolls back all items | Committed records remain silently | Document cancel scope and compensation |
| Triggering refunds/shipments from aggregate status alone | Wrong business side effects | Inspect per-item outcomes and authoritative state |

## 25. Self-Check Exercises

### Exercise 1 — Atomic or Best-Effort?

A request creating 20 accounting entries must ensure total debits equal total credits; if one entry is wrong, none may persist. Which model fits?

**Hint:** **Atomic batch**, with validation and transactions within committed boundaries; never allow partial commits.

### Exercise 2 — `200` with Errors?

An API returns HTTP 200 with `state = completed_with_errors` and `summary.failed = 3`. Should the client mark every item succeeded?

**Hint:** No. HTTP 200 confirms the batch request was processed per contract; inspect `results[]` and each item's outcome.

### Exercise 3 — Choosing `206` or `202`?

An API accepts 10,000 records and enqueues a job without processing yet. Should it return `206 Partial Content` because it is "only partly done"?

**Hint:** No. 206 is for range responses. Return **202 Accepted** with monitoring or **201 Created** if creating a job resource per contract.

### Exercise 4 — Using `207`?

A regular JSON API has three distinct outcomes and a developer wants to return `207` because "HTTP already has a multi-status code." What needs evaluation?

**Hint:** `207` comes from WebDAV. Standard JSON clients/gateways may not understand custom structures; you need a contract/schema and tests. `200 + results[]` is often simpler.

### Exercise 5 — Timeout After Processing Two Items

A batch has three items: A committed, B committed, C failed validation. The response dropped. Should the client resend the exact same payload with a new idempotency key?

**Hint:** Not by default; that risks duplicating A and B. Reuse **the same key and payload** if supported, or query batch/results status.

### Exercise 6 — Uncertain Downstream Failure

Server calls a payment gateway and times out awaiting a reply. Can it mark the item `failed` and immediately auto-retry charging?

**Hint:** No—you cannot prove the charge failed. Mark `unknown/pending reconciliation`, and query by transaction ID and idempotency before retrying.

### Exercise 7 — Out-of-Order Results

Input was A, B, C, yet the server returns C, A, B due to parallel processing. The client matches results by array index. Is that safe?

**Hint:** No. Match by `clientItemId` or a stable identifier. Even if a contract guarantees ordering, IDs remain valuable.

### Exercise 8 — One Unauthorized Item

Caller submits 20 resources, one belonging to another tenant. Must the server process 19 items and return full details on the 20th?

**Hint:** Not necessarily. You may reject the entire batch or process the 19 valid items, never disclosing another tenant's data. Contract and security policy govern this.

### Exercise 9 — Incomplete Summary

A batch has `total=10`, `succeeded=6`, `failed=2`, `pending=1`, and no other states. Is the summary valid?

**Hint:** Incomplete if the contract requires every item to occupy one state; one item is unaccounted for. Report the missing state or fix counting logic.

### Exercise 10 — Retrying an Edited Item

An item reserving quantity 5 failed due to insufficient stock. The client wants to retry quantity 3 using the exact same `itemRequestId`. Should this count as the same intent?

**Hint:** No. Once payload changes, follow rules for creating a **new intent/ID** or a contract-allowed update operation; avoid reusing keys with mismatched fingerprints.

## 26. Checklist for Designing Partial Batches in Integration APIs

- [ ] Explicitly published **atomic** vs. **best-effort**, plus any fail-fast or dependency rules.
- [ ] Separated **HTTP request status**, **batch operation state**, and **item outcome**.
- [ ] For mixed outcomes, response represents **per-item successes and errors**, not a single overall boolean.
- [ ] `clientItemId` or equivalent identifier matches inputs to outputs even under parallel execution.
- [ ] Succeeded items return IDs/URIs/confirmed side effects when needed by consumers.
- [ ] Failed items carry stable `error.code`; `message` is for humans only.
- [ ] Distinguishes **failed**, **skipped**, **pending**, and **unknown** based on what is truly known.
- [ ] Never uses **206 Partial Content** to report partial business success.
- [ ] Evaluates **200/201/202/207** by actual semantics and compatibility, not name similarity.
- [ ] Envelope-level and item-level validation have distinct policies; never silently process malformed shapes ambiguously.
- [ ] Summary and results stay consistent; if paginated, defines scope and snapshot guarantees.
- [ ] Provides **batch idempotency** and/or **item idempotency** matching retry workflows.
- [ ] Clients retry only safely retryable items, honoring backoff, deadlines, and rate limits.
- [ ] Lost responses or downstream timeouts provide **status/reconciliation** before repeating side effects.
- [ ] Async batches define operation IDs, monitoring, terminal states, TTLs, pagination, and cancellation rules.
- [ ] Multi-system steps define **compensation/outbox/deduplication** rules where needed.
- [ ] Every item enforces **authorization**; status/results endpoints also enforce tenant and permission checks.
- [ ] Caps `maxItems`, body size, concurrency, queue depth, and result sizes to prevent overload.
- [ ] OpenAPI specs, SDKs, and contract tests explicitly cover mixed outcomes and item errors.
- [ ] Tested against **post-commit timeouts, duplicate retries, interleaved item errors, out-of-order results, unknown states, concurrency, and partial compensations**.

---

**Takeaway:** For multi-item operations, **a single HTTP status cannot express the entire business outcome**. First decide whether the batch is **atomic or best-effort**; next represent **per-item results**, separate **whole-request errors** from **item-level errors**, and supply identifiers to correlate inputs and outputs. Partial success must pair with **idempotency, selective retries, uncertain states, reconciliation, security, and task tracking**, ensuring consumers neither lose data nor accidentally replay already-committed changes.
