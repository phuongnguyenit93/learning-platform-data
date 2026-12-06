# POST for Creating Resources and Initiating Processing Operations

## 1. POST Does Not Only Mean "Create a Record"

In system integration, there are two very common requests:

- A sales system sends data to **create a new order**.
- A reporting system sends parameters to **start a data export job** that may take several minutes.

Both can use **HTTP POST**, yet the point considered successful, the created resource, the response body, and how the client handles errors are very different.

First example:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: sale-20261127-001

{
  "externalOrderId": "partner-a-001",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

Second example:

~~~http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-20261127-001

{
  "createdFrom": "2026-11-01T00:00:00Z",
  "createdTo": "2026-11-27T00:00:00Z"
}
~~~

Both requests are POST. However, the first request wants an **order resource**, whereas the second request wants a **processing operation** with its own lifecycle. If an API only says "use POST and return 200 on success," the caller cannot know which ID to store, where to check progress, or how to retry after a timeout.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. To use POST properly, the contract must clearly state the semantics of effects on resources, request/response, HTTP status codes, errors, security, reliability, load limits, and compatibility.

**Learning outcomes:** After this lesson, learners can design and read POST contracts for creating resources or initiating jobs, distinguish 201/202/200/204/303, choose between POST and PUT/PATCH, handle duplicate-preventing retries, and test error boundaries in integration.

## 2. HTTP Semantics of POST

According to HTTP semantics, **POST requests that the target resource process the enclosed representation according to that resource's own rules**. The key word is **"process"**: HTTP does not force POST to be used solely to insert a database row.

Common uses of POST:

1. **Creating a new resource** in a collection: POST to **/orders** to create an order.
2. **Submitting content for processing**: POST to **/calculations** to compute a result per business requirements.
3. **Initiating a long-running job**: POST to **/exports** to create a data export job.
4. **Submitting events, commands, or batch imports**: POST to **/ingestions** or **/imports**.
5. **Performing an operation that does not map naturally to replacing a resource**: for example **POST /orders/{id}/confirm**, when the API adopts an operation model.

The HTTP method POST indicates a **processing intent**; the API contract determines specifically what is processed.

### 2.1. Is POST safe and idempotent?

**Safe method** means the client does not request a state change as a result of its action; **idempotent method** means repeating the exact same request multiple times has the same **intended effect** as a single request, in terms of method semantics.

By HTTP defaults:

| Method | Safe? | Idempotent per HTTP semantics? | Usage Intuition |
| --- | --- | --- | --- |
| **GET** | Yes | Yes | Read resource representation |
| **HEAD** | Yes | Yes | Read metadata like GET without a body |
| **POST** | No | **Not by default** | Ask target resource to process content |
| **PUT** | No | Yes | Create/replace resource state at a known URI |
| **PATCH** | No | Not by default | Apply partial modifications |
| **DELETE** | No | Yes | Request removal of target resource association |

**Idempotent does not mean having zero side effects.** For example, the server may write access logs or statistics for each GET/PUT; those auxiliary side effects do not alter the idempotent semantics of the request on the resource as described by HTTP.

A POST endpoint **can be designed to be idempotent at the application level** using business keys and deduplication mechanisms, but one must not conclude every POST has this property. In particular, **do not automatically retry POST just because the client did not observe a successful response**.

### 2.2. The address in POST is the target resource receiving the request

With:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"partner-a-001"}
~~~

The target URI is **/v1/orders**, i.e., the collection receiving the request. A new resource, if created, might be at **/v1/orders/ord_42**.

Do not assume **the POST path will itself be the new resource's path**. The target resource handling POST and the resulting resource can be two different addresses.

## 3. Resource Thinking: Collection, Item, and Operation

A clear model for an ordering system:

~~~text
/v1/orders                       Order collection
/v1/orders/ord_42                A specific order
/v1/order-exports                Export request collection
/v1/order-exports/job_42         A data export job
/v1/order-exports/job_42/result  Export result once the job completes (example)
~~~

| URL | Resource Meaning | Typical Request |
| --- | --- | --- |
| **POST /v1/orders** | Collection accepting data to create an order | Create an order; server assigns ID |
| **GET /v1/orders/ord_42** | State representation of an order | Look up created order |
| **PUT /v1/orders/ord_42** | A resource with a known URI | Create/replace per PUT contract |
| **PATCH /v1/orders/ord_42** | A resource with a known URI | Partial modification |
| **POST /v1/order-exports** | Collection accepting export job creation commands | Create job and enqueue for processing |
| **GET /v1/order-exports/job_42** | Job representation | Track progress and result |
| **GET /v1/order-exports/job_42/result** | Result resource (if used) | Download or obtain result file location |

**An operation can also be modeled as a resource.** For example, **job_42** is an object with an ID, status, creation time, and result. This gives the client a stable address to query after a timeout or disconnect, instead of waiting on a long synchronous HTTP response.

You do not need to create a "job resource" for every POST. A fast operation completed before replying can return the result directly. Choose the model based on integration needs and the committed completion boundary.

## 4. Synchronous Resource Creation with POST and 201 Created

### 4.1. Order creation request

Suppose the client sends:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: partner-a-001

{
  "externalOrderId": "partner-a-001",
  "customerId": "cus_42",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

**Contract decisions to confirm:**

- Is **externalOrderId** a partner-side business key that must be unique within the tenant?
- Is **customerId** permitted to reference a customer belonging to the current tenant?
- Is the minimum **quantity** 1, and is there a maximum limit?
- Is **Idempotency-Key** required, how long is it retained, and how is it bound to the payload?
- At what point is the order considered "successfully created": DB commit, successful stock reservation, or also event emission?
- When order creation conditions are not met, what HTTP status and business error code are returned?

In the example, **orderId** is assigned by the server. The client does not need to predict the next ID.

### 4.2. Response upon successful creation

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json
ETag: "order-v1"

{
  "id": "ord_42",
  "externalOrderId": "partner-a-001",
  "status": "CREATED",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

**201 Created** notifies that the request has been fulfilled and resulted in the creation of one or more new resources. **Location** identifies the primary created resource per the contract if the header is present. In this example, **/v1/orders/ord_42** is a relative URL, resolved against the request URI.

Points to remember:

- **Location** lets the client know the URI of the new resource. It is **different** from **Content-Location**, which describes the URI associated with the payload representation per HTTP semantics; do not use them interchangeably.
- The body can provide **the representation of the newly created order**, saving the client an extra GET. Not every 201 response is required to carry the same kind of body; this must be documented in the contract.
- **ETag** in the example is a resource validator, usable for **If-Match** during subsequent updates. Do not infer that ETag is a version number you can increment yourself.
- A **201** response does not automatically guarantee a third-party system has synced if the contract only commits to saving the order in the API. Publish the completion boundary clearly.

### 4.3. Can 201 be returned without a body?

Yes. For example:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Length: 0

~~~

In that case, the client can use **Location** to perform a GET, if the API permits. However, the choice of "with or without body" must be consistent and clearly documented, because SDKs generated from OpenAPI may expect a specific response schema.

If the client needs the ID immediately after POST, returning only a Location header that an SDK does not read or a proxy does not forward can make integration inconvenient. Interoperability across all parties must be considered.

## 5. Not Every Successful POST Returns 201

The response status must reflect **what actually happened** and the endpoint's semantics.

| HTTP Status | Typical Suitable POST Usage | Example |
| --- | --- | --- |
| **201 Created** | Request fulfilled and created a resource | Create a new order; Location points to the order |
| **200 OK** | POST processed successfully, returns result or representation | Submit inputs to calculate a quote, return result immediately |
| **204 No Content** | POST processed successfully, no body needed in response | Operation finished and returns no representation; must fit contract |
| **202 Accepted** | Request accepted for processing; not yet completed | Initiate a report export job |
| **303 See Other** | Directs client to read the result at another resource via GET | After POST, redirect to the result page/resource |

### 5.1. 200 OK: synchronous processing returning a result

Example of a business endpoint calculating a quote without creating a persistent resource:

~~~http
POST /v1/quotes:calculate HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "currency": "VND",
  "amountMinorUnits": "250000",
  "validForSeconds": 300
}
~~~

This is a **processing operation** pattern. It does not necessarily create a **/v1/quotes/{id}** resource. Do not return 201 if no new resource exists according to published semantics.

### 5.2. 204 No Content: success without returning a representation

~~~http
HTTP/1.1 204 No Content

~~~

Do not send a body for status **204**. If a POST endpoint needs to return an orderId/jobId for the client to look up, using 204 deprives the client of information unless the contract already provides another way to identify the outcome.

### 5.3. 303 See Other: redirecting to the result resource

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/ord_42

~~~

After receiving **303**, the client can perform a **GET** to the provided URI to view the result. This is useful in flows that avoid form resubmission (Post/Redirect/Get) or point to a representation at another resource.

**303 is not synonymous with 201**: 201 directly states that the request created a resource; 303 directs retrieval of a representation. When automatically following redirects, understand the HTTP client behavior, tokens, and security policy regarding Location.

## 6. Initiating Asynchronous Work with POST and 202 Accepted

An operation may take tens of seconds or many minutes: exporting reports, importing large files, generating summaries, submitting a payment batch, syncing hundreds of thousands of records. Keeping the HTTP connection open until completion risks proxy timeouts, ties up resources, and increases the risk of lost responses.

**The asynchronous pattern** separates **accepting the job** from **completing processing**.

### 6.1. Initiation request

~~~http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-partner-a-001

{
  "createdFrom": "2026-11-01T00:00:00Z",
  "createdTo": "2026-11-27T00:00:00Z",
  "format": "csv"
}
~~~

In this example, the server needs to verify that the caller has permission to export the corresponding orders, check date range, format, quota, and number of running jobs.

### 6.2. Acceptance response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-exports/job_42
Content-Type: application/json
Retry-After: 3

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/order-exports/job_42"
}
~~~

**202 Accepted means the request has been accepted for processing, but processing may not yet be complete and may ultimately fail.** HTTP provides no built-in mechanism to "resend the final status" for a finished 202 response.

This is an **example contract**: the system chooses **Location** and **statusUrl** as the progress-lookup address, while **Retry-After: 3** is a hint for the wait interval before making the next query per application policy. Do not treat these fields as mandatory requirements of every 202 response; they must be documented so clients understand them.

To make 202 reliable, a **recommended implementation decision** is to **persist the job/operation durably before returning 202**. If the server only keeps the job in memory and crashes right after responding, the client will not be able to find the request again despite being told "accepted." HTTP 202 itself does not guarantee durable persistence; that must be an application commitment.

### 6.3. Tracking status with GET

The client waits according to the polling policy and sends:

~~~http
GET /v1/order-exports/job_42 HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

In-progress response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "running",
  "processedItems": 8400,
  "estimatedItems": 12000
}
~~~

Completed response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "succeeded",
  "result": {
    "downloadUrl": "/v1/order-exports/job_42/result",
    "itemCount": 12000
  }
}
~~~

Failed response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "failed",
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Data source is temporarily unavailable."
  }
}
~~~

**HTTP 200 on GET job** only states that reading **the job resource representation** succeeded; the **state: failed** field expresses that the job failed. Do not turn every failed job into HTTP 500 when the client is merely **reading the status** of an existing job.

The result resource **/result** may return the file, redirect to object storage, or provide a time-limited download URL. The contract must specify access permissions, retention period, format, checksum if needed, and behavior when the file expires.

### 6.4. Job lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> queued: POST accepted
    queued --> running: Worker picks up job
    running --> succeeded: Processing finished
    running --> failed: Final error
    queued --> cancelled: Cancelled before processing
    running --> cancelling: Cancel requested
    cancelling --> cancelled: Cancel succeeded
    cancelling --> succeeded: Passed point of no return
    cancelling --> failed: Cancel/processing failed
~~~

**State names are only examples.** A batch import system may need **partial_success**, **awaiting_external_system**, **reconciling**, or **expired**. Every state must have defined semantics and allowed transitions.

The key is distinguishing:

- **Request received** vs. **work started**.
- **Accepted (202)** vs. **completed (succeeded)**.
- **Cancellation requested** vs. **actually cancelled**.
- **Job failed** vs. **no side effects occurred**.

If a worker already sent data downstream and then timed out, the job state may need **reconciling** rather than prematurely assigning **failed/no side effects**.

## 7. Two POST Journeys Side by Side

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: POST /v1/orders
    A->>D: Write order
    D-->>A: Commit OK
    A-->>C: 201 Created + Location
    C->>A: GET /v1/orders/ord_42
    A-->>C: 200 + resource
~~~

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Export API
    participant Q as Job store / Queue
    participant W as Worker
    C->>A: POST /v1/order-exports
    A->>Q: Persist job durably
    Q-->>A: Commit OK
    A-->>C: 202 Accepted + jobId
    W->>Q: Pick up job
    W->>W: Process
    W->>Q: Record succeeded state
    C->>A: GET /v1/order-exports/job_42
    A-->>C: 200 + state=succeeded
~~~

| Question | Synchronous Creation | Asynchronous Processing |
| --- | --- | --- |
| POST success milestone | Resource created per contract | Request accepted per contract |
| Common status | 201 | 202 |
| Key ID | **resourceId** | **jobId/operationId** |
| What should client do next? | Use or GET the resource | Poll/subscribe for final outcome |
| If response is lost | Look up by business key or idempotent retry | Look up by operation key or retry with same idempotency key |
| Where is the final error? | Possibly right in POST response or resource state | Usually readable from the job resource and notification mechanism |
| Major risk | Creating duplicate resources after timeout | Creating multiple jobs, lost jobs, duplicate execution, or untracked results |

**POST /exports** can be designed to return **201 Created** for the new job resource once it is created and processed later; that is also a reasonable choice if the contract clearly states **the newly created object is the job**, not the completed report. **202** generally emphasizes that the request is not yet finished. These two choices are not merely syntactic differences; what matters is that **the client understands exactly what has completed and what the next step is**.

## 8. POST, PUT, and PATCH: Choosing by Who Decides the URI and Type of Change

### 8.1. POST creates a resource when the server assigns the URI

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"externalOrderId":"partner-a-001"}
~~~

The server can return:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42

~~~

This is the natural pattern when the server manages ID generation and the URI of the new resource.

### 8.2. PUT when the client already knows the target URI

~~~http
PUT /v1/customer-settings/cus_42 HTTP/1.1
Content-Type: application/json

{
  "notificationsEnabled": true,
  "locale": "vi-VN"
}
~~~

PUT requests creating/replacing the state of the resource **/v1/customer-settings/cus_42** with the supplied representation, subject to the endpoint's semantics and constraints. A successfully processed PUT can return **201** when creating a non-existent resource or **200/204** when replacing successfully, depending on contract choice.

PUT is **idempotent per HTTP semantics**: two identical PUT requests have the same intended effect on the resource as one request. However, if the server triggers business side effects outside PUT's intent, it must be designed to avoid issuing unwanted duplicate operations.

### 8.3. PATCH for partial modification

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v1"

{"note":"Morning delivery"}
~~~

PATCH applies a change document to the target resource. **Specific semantics depend on the media type**, such as **application/merge-patch+json** or **application/json-patch+json**. PATCH is **not idempotent by default**, although a change setting a fixed value may yield a similar repeated effect.

### 8.4. Decision table

| Scenario | Usually Suitable Choice | Reason |
| --- | --- | --- |
| Server assigns ID when creating order | **POST /orders** | Client does not know the new URI before calling |
| Client chooses URI upfront and wants to create/replace state at that URI | **PUT /resources/{id}** | Target URI identifies the resource to create/replace |
| Only changing a few fields | **PATCH /resources/{id}** | Contract describes partial change |
| Initiating an export/report job | **POST /exports** | Creates an operation/job for the server to execute |
| Submitting complex lookup/calculation data without creating a persistent resource | **POST /calculations** or defined processing endpoint | Request asks to process payload |
| Reading result/status | **GET /resources/{id}** | Read without side effects per semantics |

Avoid using POST for everything simply because "it's easy to send JSON": an API with clear resources and methods makes HTTP caching, conditional updates, diagnostic tools, and contract testing easier to use.

## 9. POST Is Not Idempotent by Default: The Lost-Response Retry Problem

Suppose a caller sends POST to create an order. The server commits **ord_42**, but the **201** response is lost.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Order API
    participant DB as Database
    C->>A: POST /orders (attempt 1)
    A->>DB: Insert ord_42
    DB-->>A: Commit OK
    A--xC: 201 Created (response lost)
    Note over C: Timeout, outcome unknown
    C->>A: POST /orders (attempt 2)
    Note over A: Without deduplication: creates ord_43
~~~

From the client's perspective, a timeout means **outcome unknown**, not **resource not created**. Resending the same content when the server treats it as a new creation request can produce two orders.

This is a critical reliability boundary in integration: **whether an HTTP response was received** differs from **whether the business transaction committed**.

### 9.1. Two useful deduplication layers

**Idempotency-Key:** the client sends a stable key for the same business intent:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: partner-a-20261127-001

{"externalOrderId":"partner-a-001"}
~~~

**Business key/unique constraint:** the server treats the pair **(tenantId, externalOrderId)** as unique, if the contract states an external order code may only be used once for one logical order.

The two approaches can reinforce each other:

- Idempotency-Key links **multiple HTTP attempts** to **one intent** and replays the result.
- Business keys protect **business uniqueness** even if the client misconfigures idempotency, the key TTL expires, or another processing route is taken.
- A DB unique constraint only helps if scoped properly and if dependent systems are also handled safely.

### 9.2. What should the Idempotency-Key contract specify?

| Component | Example Rule |
| --- | --- |
| **Scope** | One tenant + endpoint/operation type |
| **Key generation** | Client generates a collision-resistant value for one intent |
| **Repeated with same payload** | Bound to same operation; returns recorded result or current state per contract |
| **Repeated with different payload** | Rejected, e.g., 409 Conflict with stable error code |
| **Repeated while first request is running** | Does not create a second intent; returns in-progress status or documented error |
| **Key retention period** | E.g., 24 hours, though specified by the contract |
| **After expiration** | Client needs to look up by business key/operationId or another reconciliation mechanism |
| **Durability** | Store key and state with crash/concurrency-safe design |
| **Downstream scope** | Use stable operation ID when calling systems with side effects |

The figure **24 hours** is only an example; there is no universal mandatory TTL for all APIs.

### 9.3. Handling two concurrent POSTs with the same key

It is insufficient if the server does:

~~~text
Request A: SELECT key K -> not found
Request B: SELECT key K -> not found
Request A: INSERT order ord_42
Request B: INSERT order ord_43
~~~

Both requests can read "not found" before either writes, resulting in duplicates.

You must use **atomic unique constraints, transactions, locking, or equivalent mechanisms**, storing the association between key and result so competing requests cannot execute the same intent twice. For an operation spanning multiple systems, you must also ensure downstream commands have duplicate detection and reconciliation.

### 9.4. Bounded retries

When the server returns **429** or **503** with **Retry-After**, the client should respect that information per contract, combining exponential backoff, jitter, retry count limits, and an overall deadline. For POST with side effects, only retry when **there is a clear safety rule** such as a properly functioning Idempotency-Key and a status lookup path.

Do not configure identical retries across SDK, gateway, and worker without accounting for total attempts: stacked retry layers can amplify load when the backend is slow.

## 10. Data Boundaries: Received, Accepted, Committed, Completed

For POST, milestones can differ:

~~~text
1. Gateway receives bytes
2. API parses JSON
3. API authenticates and validates
4. API persists operation/job or business data
5. Dependent systems have processed
6. API determines final result
7. API sends response
8. Client receives and processes response
~~~

Steps 4, 5, and 6 vary depending on architecture. An order creation API might record **pending** at step 4, call inventory at step 5, and only assign **confirmed** after all required conditions are satisfied.

### 10.1. Do not use 202 to hide known errors

If the server has already determined the request is invalid, unauthorized, or fails acceptance conditions, it should return the appropriate error instead of sending "202 Accepted" and silently dropping it.

**202 does not guarantee the job will succeed**, yet it remains a declaration that the request **was accepted for processing**. The contract must define acceptance conditions and responsibility for tracking results.

### 10.2. Do not use 201 when only queueing work for later

If POST /orders only creates an **order-creation job** without having created the order yet, a **201 Created** response with **Location pointing to the not-yet-existent order** is misleading. You can return **202** with a job status URL, or return **201** for an actually created job resource if you state clearly that the created object is the job. What matters is that the contract **never uses the same phrase "created" for two different objects**.

### 10.3. Local and downstream commits are not necessarily atomic

For example, an order creation API simultaneously calls an inventory service:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant I as Inventory
    participant DB as Order DB
    C->>O: POST /orders
    O->>I: Reserve(stock)
    I->>I: Commit reservation
    I--xO: Response lost
    Note over O: Reserve outcome undetermined
    O->>DB: Save reconciling state
    O-->>C: Provisional result per contract
~~~

Timing out when calling Inventory does not prove Inventory did not reserve stock. If Order API rushes to call a new reservation with a different ID, it may reserve stock twice. You must use a stable operationId, intermediate states, downstream lookup, and **compensation** if business-level undo is needed.

**Compensation is not a cross-service ACID rollback.** Commands to cancel a reservation or release stock can also time out and must be tracked.

## 11. Designing Job State as Part of the Contract

A job might have the schema:

~~~json
{
  "jobId": "job_42",
  "kind": "order_export",
  "state": "running",
  "createdAt": "2026-11-27T09:00:00Z",
  "updatedAt": "2026-11-27T09:01:15Z",
  "processedItems": 8400,
  "estimatedItems": 12000,
  "result": null,
  "error": null
}
~~~

**Fields to decide:**

- **jobId:** within what scope is it unique? Is it unguessable from other IDs?
- **kind:** is it necessary to distinguish multiple job types within the same collection?
- **state:** valid values, terminal states, transitions, and maximum duration in each state.
- **progress:** are counts exact or estimated? Can they go down/up again on retry?
- **result:** when does it appear, what is the URI/TTL, and how is the result downloaded?
- **error:** what machine-readable error codes exist, and can the job be retried or must inputs be fixed?
- **createdAt/updatedAt:** format, timezone, and precision.

**Do not infer "90% processed" from the ratio processedItems/estimatedItems if estimatedItems can change**, unless the contract declares it is stable progress. For multi-step jobs, progress percentages may be mere estimates.

### 11.1. Controlled polling

A client can:

1. POST to initiate and receive **jobId**.
2. Wait a reasonable interval per contract, potentially respecting Retry-After.
3. GET job status; if **queued/running/reconciling**, keep waiting.
4. When **succeeded**, read the result field and fetch data from the result resource.
5. When **failed/cancelled**, apply error reporting, fix the request, or re-initiate per policy.
6. Stop polling when exceeding the **overall deadline**, yet **do not assume the job was cancelled**; a dedicated cancel API is required if business demands it.

Polling too fast can overload the status endpoint. Specify polling quotas, rate limits, and ways to prevent many clients from querying simultaneously.

### 11.2. Webhook/callback: asynchronous feedback via another channel

If the system provides webhooks notifying job completion, the receiver must verify signatures or credentials per contract, prevent replay, handle late/duplicate events, and correlate the job ID. A webhook may arrive before or after a poll; clients should treat persistent job state as the source of truth per the published architecture.

**Webhooks do not eliminate the need for status lookup.** If an event is lost or the callback endpoint is unavailable, the client still needs a recovery path.

### 11.3. Job cancellation is a separate operation

A design might support **POST /v1/order-exports/job_42/cancel** when cancellation has business semantics (or another published operation representation). However, requesting cancellation does not mean the job is immediately cancelled: a worker may already have generated the file or passed the point of no return.

The contract must describe:

- Who has permission to request cancellation?
- Which states allow cancellation?
- Does the response confirm **cancellation request received** or **actually cancelled**?
- If it completed before cancelling, what result is returned?
- How must temporary resources be cleaned up, files deleted, or side effects compensated?

## 12. Error Classification for POST

When POST fails, error responses should help the client know whether to **fix input**, **reconcile**, **wait**, or **safely retry**.

| Case | Usually Appropriate HTTP Status | Client Action |
| --- | --- | --- |
| Malformed JSON or invalid request | **400 Bad Request** | Fix structure; do not retry verbatim |
| Missing or invalid credentials | **401 Unauthorized** | Provide valid credentials |
| No permission on tenant/resource | **403 Forbidden** | Do not try bypassing permissions with another ID |
| Unsupported media type | **415 Unsupported Media Type** | Fix Content-Type/content encoding |
| Syntactically valid data violating business rules | **422 Unprocessable Content** or 400 per contract | Fix invalid fields |
| Business key already used for another resource | **409 Conflict** | Look up existing resource; resolve conflict |
| Same idempotency key with different payload | **409 Conflict** or documented error | Do not generate a new key to bypass conflict |
| Conditional header not satisfied | **412 Precondition Failed** | Re-read state/validator |
| Body exceeds limit | **413 Content Too Large** | Reduce body or use batch/upload per contract |
| Too many requests or jobs | **429 Too Many Requests** | Back off and respect Retry-After if present |
| Temporarily overloaded/unavailable | **503 Service Unavailable** | Controlled retry; may check status first |
| Gateway did not receive upstream in time | **504 Gateway Timeout** | Outcome may be unknown; look up before retrying |
| Unexpected server error | **500 Internal Server Error** | Do not assume for certain it did not commit |

The codes above are common choices, **not a mandatory mapping table for every domain**. Corresponding errors should be published in OpenAPI and carry a stable body when appropriate.

### 12.1. Structured errors help clients handle failures safely

Example of key conflict:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order already exists",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_ALREADY_EXISTS",
  "detail": "externalOrderId has already been used for another order."
}
~~~

The **code** field is an extension in this example **Problem Details**-style contract, not a mandatory field. Clients should branch on **HTTP status + stable error code**, not parse human-readable text in **detail** to drive retry logic.

### 12.2. Retry-After and rate limits

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429
}
~~~

The client can wait at least around 5 seconds as instructed and retry **if retrying is safe**, but Retry-After **does not guarantee** the next attempt will succeed. Quotas may apply per tenant, API key, or endpoint type; the contract must state this clearly.

## 13. JSON Body: Present, Missing, Null, Empty, and Large Payloads

POST often carries JSON, yet JSON does not carry full business semantics on its own.

~~~json
{
  "externalOrderId": "partner-a-001",
  "customerId": "cus_42",
  "note": "",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

Things that need defining:

- How is **omitting note** different from **"note": null** or **"note": ""**?
- Is **items: []** valid or must an order have at least one line item?
- Does **quantity: 0** mean invalid data or an allowed business case?
- Can **externalOrderId** have leading zeros or letters? If it is an ID, do not coerce it to Number.
- Does **customerId** have access permission and which tenant does it belong to?
- Are there limits on item count, note character length, and body bytes?

**Do not use a programming language's falsy values to guess "field does not exist."** The number 0, false, empty string, and an omitted field are distinct states. JSON Schema/OpenAPI can describe types and partial constraints; business semantics must still be written explicitly.

### 13.1. Request size and batch limits

A request with 1,000 small orders might still be fewer bytes than 10 orders containing large descriptions and arrays. Therefore, if an API supports batching, it should simultaneously enforce:

- Maximum element count.
- Maximum body size in **bytes** (state whether measured before or after decompression).
- Field length and nesting depth limits if needed.
- **Atomic all-or-nothing** vs. **partial success** rules.
- How per-item results are returned and how to safely retry only failed items.

If returning **207 Multi-Status** or per-item results, that is a design choice that needs clear explanation; do not assume every batch POST uses the same status. For asynchronous import jobs, per-item status usually needs to be queried after processing.

## 14. Security in POST with Side Effects

POST can create data, charge money, change state, or trigger resource-intensive tasks. Therefore it must be viewed through multiple protection layers.

### 14.1. Authentication does not replace authorization

**Authorization** or a valid token does not equate to being allowed to create orders for **any customerId/tenantId**. The server must check permissions on every involved resource and not blindly trust **createdBy**, **tenantId**, **isAdmin**, or **price** fields submitted by the client.

Example:

~~~json
{
  "customerId": "cus_42",
  "tenantId": "tenant_other",
  "status": "PAID",
  "createdBy": "system"
}
~~~

If the client lacks permission to set status **PAID** or may only create orders in the current tenant, the API must reject the request or derive server-managed fields solely from trusted sources per the contract. This is a **mass assignment / over-posting** issue easily hidden by frameworks that map JSON directly onto DB entities.

### 14.2. CSRF, replay, and idempotency keys

For browser applications using cookies as credentials, POST endpoints may need **CSRF** protection aligned with the session model, SameSite, and anti-CSRF tokens. Using POST instead of GET does not automatically provide CSRF protection.

For server-to-server integration, use TLS, token/mTLS/signature authentication where appropriate, bounded credential lifetimes, and replay protection if the protocol requires it. **Idempotency-Key is not a credential or anti-replay signature**: it identifies duplicate intent, not a substitute for authorization or authentication checks.

### 14.3. Quotas, abuse prevention, and sensitive data

- Limit RPS, concurrency, active job count, body size, and query cost.
- Do not let large data export endpoints expose other tenants' information; protect statusUrl and downloadUrl.
- Do not log tokens, card details, personal data, or full request bodies by default.
- If storing payloads for idempotency comparison, consider hashing or secure storage; avoid retaining raw sensitive bodies longer than necessary.
- For callbacks/webhooks, verify origin and prevent duplicate processing.
- For complex inputs, use validation, depth limits, and safe parsers; do not trust client-declared metadata.

## 15. Performance, Reliability, and Synchronous vs. Asynchronous Choice

Not every POST should hold the connection open until downstream systems finish.

### 15.1. When is synchronous suitable?

Synchronous POST is usually reasonable when:

- The work is short and can complete within client/gateway deadlines.
- The client needs the result immediately to proceed.
- The backend and downstreams have capacity for expected load.
- The commit boundary is clear enough to return **201/200** with definite meaning.
- The outcome can be read back by resource ID or business key if the response is lost.

Even when synchronous, anticipate the server committing successfully before the client receives the response; thus idempotency remains important for writes.

### 15.2. When is asynchronous suitable?

Job-initiating POST is usually reasonable when:

- Processing is long, highly variable, or requires queueing.
- There may be many downstream calls or large data imports/exports.
- It is possible to reply after **durable acceptance** and process per worker capacity.
- The client accepts tracking status, receiving webhooks, or downloading results later.
- The contract can clearly specify **queued/running/succeeded/failed**, retention periods, and recovery.

### 15.3. A queue does not automatically solve overload

Suppose incoming load is 400 jobs/sec while workers process at most 250 jobs/sec. If traffic sustains for 10 minutes, backlog grows by approximately:

~~~text
(400 - 250) jobs/sec × 600 sec = 90,000 jobs
~~~

Queues can absorb short spikes, yet **do not increase sustained processing capacity**. You need queue limits, backpressure, maximum wait times, worker scaling, rejection policies, and alerts on job age.

An API returning **202 in 20 ms** can still have poor quality if jobs take hours and miss business deadlines. Hence measure **both HTTP acceptance latency and job completion time**.

### 15.4. Response size and call count

A **201** response with a full representation can save a GET request, at the cost of a larger payload. Conversely, returning only Location shrinks the response but requires the client to call again. With 202, overly aggressive polling generates massive GET traffic. Optimization must balance request count, JSON size, backend load, and business goals.

## 16. OpenAPI 3.1 for Both Kinds of POST

The example below describes **part of a contract** with two POST paths: synchronous order creation and asynchronous export job creation. The schema suffices to show differences in responses; a real API needs to add authentication, rate limits, error codes, and specific business constraints.

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      description: >
        Creates an order by externalOrderId within the tenant scope.
        Supports Idempotency-Key per separately published policy.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalOrderId, customerId, items]
              properties:
                externalOrderId:
                  type: string
                  minLength: 1
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    additionalProperties: false
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Order created.
          headers:
            Location:
              description: URI of the newly created order.
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, externalOrderId, status]
                properties:
                  id:
                    type: string
                  externalOrderId:
                    type: string
                  status:
                    type: string
        '400':
          description: Invalid request.
        '401':
          description: Missing or invalid credentials.
        '403':
          description: Forbidden.
        '409':
          description: Key or data conflict.
        '422':
          description: Business rule violation.
        '429':
          description: Rate limit exceeded.
  /v1/order-exports:
    post:
      summary: Initiate an order export job
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [createdFrom, createdTo, format]
              properties:
                createdFrom:
                  type: string
                  format: date-time
                createdTo:
                  type: string
                  format: date-time
                format:
                  type: string
                  enum: [csv, jsonl]
      responses:
        '202':
          description: Job accepted.
          headers:
            Location:
              description: URI to look up job status.
              schema:
                type: string
            Retry-After:
              description: Suggested wait time before polling (seconds).
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [jobId, state, statusUrl]
                properties:
                  jobId:
                    type: string
                  state:
                    type: string
                    enum: [queued, running, succeeded, failed, cancelled]
                  statusUrl:
                    type: string
        '400':
          description: Invalid request.
        '403':
          description: Not permitted to export data.
        '413':
          description: Request body too large.
        '429':
          description: Rate limit exceeded.
~~~

**What OpenAPI expresses:** URI/method, headers, request types, required fields, basic constraints, status codes, response schemas. **What requires additional documentation and logic:** atomic idempotency under concurrency, key TTL, retriable error policy, commit milestone, job durability, quotas, SLA/SLO, tenant permissions, and compensation/reconciliation.

This example does not show the GET status endpoint; a complete contract for 202 must describe it or an equivalent notification mechanism. Simply returning a string **statusUrl** in the response without defining GET status semantics is not enough.

### 16.1. Schema limits and business correctness

**externalOrderId** being a string and **quantity >= 1** only solve syntax/type checks. The server must still validate inventory, customerId access rights, pricing, and order creation policies. **createdFrom** before **createdTo** is a cross-field constraint; the basic illustrative OpenAPI schema does not enforce this relationship by itself.

**Do not treat an SDK generated from OpenAPI as proof that the contract is complete.** Clients still need to understand timing, retries, and final states.

## 17. Practicing curl with POST

The **api.example.test** addresses below are **illustrative environments**, not public endpoints usable immediately. Replace them with an authorized project test environment before running.

### 17.1. Sending POST to create a resource

~~~bash
curl --http1.1 -i -v \
  -X POST 'https://api.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: partner-a-001' \
  --data-binary '{
    "externalOrderId":"partner-a-001",
    "customerId":"cus_42",
    "items":[{"sku":"SKU-42","quantity":2}]
  }'
~~~

- **-i** prints status and response headers.
- **-v** shows request/headers and connection diagnostics; may contain sensitive info.
- **-H** sends contract headers.
- **--data-binary** preserves the exact body data provided.
- **-X POST** explicitly specifies the method; can be omitted when using **--data-binary**, as curl normally selects POST automatically.

Checks to perform after calling:

1. Was the request actually a POST to the right URI?
2. Is Content-Type correct?
3. Was the response 201 or another status? Is Location present?
4. Does the body have ID and status matching the schema?
5. After a timeout, can you query by externalOrderId or Idempotency-Key?

Do not use **-v/--trace** with real credentials and share the raw output; redact tokens/cookies/sensitive bodies.

### 17.2. Sending POST to initiate a job

~~~bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: export-partner-a-001' \
  --data-binary '{
    "createdFrom":"2026-11-01T00:00:00Z",
    "createdTo":"2026-11-27T00:00:00Z",
    "format":"csv"
  }' \
  'https://api.example.test/v1/order-exports'
~~~

Upon receiving **202** with **jobId**, the next step is **GET statusUrl** after an appropriate wait. Do not run an infinite polling loop; set a time limit and handle terminal states.

### 17.3. Checking results when HTTP status is an error

Do not confuse **curl exit code 0** with **HTTP 2xx**. Curl can complete an HTTP 409/422 transfer and return exit code 0 unless fail mode is enabled. To make the program return an error exit code for certain HTTP statuses while keeping the error body, you can use **--fail-with-body** on supported curl versions. Even so, clients must still read the status and error code to decide the proper action.

## 18. Compatibility When a POST Contract Changes

POST is often tightly coupled into SDKs and partner systems across inputs, statuses, and retry handling. The following changes can break old clients:

| Change | Risk |
| --- | --- |
| Switching from **201 + resource** to **202 + job** | Old clients assume the resource exists immediately and do not poll |
| Changing **Location** to another URI without notice | Clients GET the wrong resource |
| Adding a required request field | Old clients fail validation |
| Changing **externalOrderId** type from string to number | Loss of leading zeros or large-number precision |
| Changing duplicate externalOrderId handling | Clients may create duplicates, get new 409s, or mis-map |
| Changing Idempotency-Key TTL | Late retries may unexpectedly create a new intent |
| Adding a **partial_success** job state | Old clients do not know how to handle the new state |
| Removing job lookup permission after a short time | Clients cannot reconcile after timeouts |
| Reducing batch/page/body limits | Increased 413/422/429 for old clients |
| Adding authentication/authorization requirements | Old clients do not send required credentials |

### 18.1. Migrating from synchronous to asynchronous

If a resource-creation POST currently returns **201** but business growth makes processing slow, do not silently switch to **202** under the same schema expecting clients to adapt. One approach is:

- Keep the old version with published semantics during a transition period.
- Introduce a new endpoint or contract version supporting jobs/status.
- Update SDKs/clients and status fields; provide 202 + polling examples.
- Publish migration instructions, deadlines, and reconciliation mechanisms for data created during transition.
- Test that old clients do not mistake "accepted" for "completed."

### 18.2. Changing errors is also a contract change

If duplicate **externalOrderId** previously returned 201 with the existing order and later changes to **409 Conflict**, client behavior can shift significantly. Do not version only JSON schemas while ignoring **status codes, error codes, retry semantics, and completion levels**.

## 19. POST Contract Testing Matrix

The test suite must verify **HTTP content**, **post-commit data**, **downstream state**, and **error behavior**. The items below are suggestions for building tests against the example contract.

| # | Case | Expected |
| --- | --- | --- |
| 1 | POST creates order with valid JSON | **201 Created**, Location and body match schema |
| 2 | GET to the received Location | Returns the right order, ID matches |
| 3 | POST creates order missing externalOrderId | 400/422 per contract, no resource created |
| 4 | **items: []** when schema requires at least one line | Rejected by validation |
| 5 | **quantity: 0** when min = 1 | Rejected by validation |
| 6 | Wrong Content-Type | **415** per media type policy |
| 7 | Missing/expired token | Appropriate 401, no order created |
| 8 | Create order for another tenant's customerId | 403/404 per security policy, no data leak |
| 9 | Two POSTs with same externalOrderId but different intent | Unique conflict handled; does not create two logical orders |
| 10 | Resend same Idempotency-Key, same body after completion | No new resource created; result matches contract |
| 11 | Send same key with different body | Clear conflict, does not overwrite first intent |
| 12 | Two requests with same key arrive concurrently | Only one intent executes, no race condition |
| 13 | Server commits but 201 response is lost | Retry with same key/reconciliation does not create a second order |
| 14 | Server crashes before commit | No dangling idempotency state causing data loss or duplicates |
| 15 | Inventory commits, Order API times out | Reconciling state exists, stock is not reserved twice |
| 16 | POST creates valid job | **202 Accepted**, has jobId and statusUrl |
| 17 | GET job immediately after 202 | Returns valid state and can be tracked further |
| 18 | Worker completes job | Status **succeeded**, result downloadable with proper permission |
| 19 | Worker fails | Job transitions to **failed**, stable error code, not confused with GET error |
| 20 | Request to cancel running job | Cancel behavior per contract, does not claim "cancelled" prematurely |
| 21 | Worker finishes but queue ack is lost | Redelivery causes no duplicate export/charge/write outside contract |
| 22 | Job result retention expires | Status and download link return contract error, no cross-tenant leak |
| 23 | 429 with Retry-After | Client backs off, no retry storm |
| 24 | 413 body exceeds limit | Rejected early per policy without unbounded parsing |
| 25 | POST under peak load, slow downstream | Measure p95/p99, pending job count and backlog; service stays up |
| 26 | Client receives 202 but worker crashes | Durable job can still recover or surface terminal error for lookup |
| 27 | Client only sees 504 after POST with side effect | Next action is reconciliation/safe retry, not issuing a new intent |
| 28 | Contract changes 201 to 202 in new version | Matching clients poll properly; old clients are not silently broken |

**Do not only assert HTTP status.** For example, test 13 must verify the actual count of order and reservation records. Test 21 must check downstream data to ensure duplicate processing did not occur, rather than merely confirming the worker returned 200.

## 20. Scenario Exercise: When to Use 201, When to Use 202?

A platform must serve three needs:

- **A — Customer registration:** API validates data, writes to DB, and can return customer ID immediately.
- **B — Exporting a 20-million-row report:** takes several minutes, produces a downloadable file.
- **C — Creating a campaign:** API saves the campaign draft quickly, while distributing the campaign to millions of users happens afterward.

Answer:

1. For A, which endpoint and status are usually suitable? Where does the client get the ID?
2. For B, why is returning HTTP 200 after waiting several minutes risky? What status resource is needed?
3. For C, how should **draft created** and **distribution completed** be distinguished? Can two different operations be used?
4. If the client sends POST A and times out, what must be done before creating the customer again?
5. If B returned 202 and the job later fails, is that an HTTP contradiction?
6. What must be published so other systems can retry and monitor safely?

**Hints:**

- **A:** usually POST /customers and **201 + Location**, returning representation/ID per contract.
- **B:** **POST /exports** returning **202 + jobId/statusUrl**, followed by GET job; can return 201 if modeling the created resource as the job and clearly describing the semantics.
- **C:** draft creation can return **201 Created**, then triggering distribution can use a separate POST with job state; do not say "campaign distributed" merely because the draft exists.
- **D:** timeout means outcome unknown; reconcile by business key/idempotency key.
- **E:** no; 202 only accepts for processing, it does not promise final success.
- **F:** need commit milestone, state machine, idempotency TTL, retriable errors, quotas, job retention, security, and SLOs.

## 21. Checklist When Designing POST for Integration

Before finalizing the contract, the API team should answer:

1. **What is the target resource?** Collection, specific resource, or command-processing endpoint?
2. **Which resource does POST create?** Order, job, event, or only a temporary calculation result?
3. **Who assigns URI/ID?** Server or client; where does Location point; can GET be used?
4. **What is the success milestone?** 201 when created, 202 when accepted, 200/204 when finished processing without creating a new resource?
5. **What does the response contain?** ID, URI, representation, ETag, job status URL, error codes?
6. **What if processing takes long?** Are there jobs, polling, webhooks, timeouts, terminal states, and retention periods?
7. **Are there downstream side effects?** Where is the commit, is there an outbox/queue, compensation, or reconciliation on drift?
8. **How are safe retries handled?** Idempotency-Key, business key, scope, TTL, concurrent handling, and mismatched payloads?
9. **How is input validated?** Types, required fields, null/empty, item/byte limits, per-resource permissions?
10. **Are errors actionable?** 400/401/403/409/412/415/422/429/5xx, stable error codes, and Retry-After?
11. **How is abuse prevented?** AuthN/AuthZ, CSRF when applicable, replay protection, quotas, safe logging, and protecting job results?
12. **What about high load?** RPS, batching, queue backlog, backpressure, HTTP latency, and completion SLOs?
13. **How are versions changed?** Not silently swapping 201 for 202 or altering retry semantics?
14. **Are post-commit failures tested?** Timeouts, lost responses, crashes, concurrent requests, and downstream duplicate processing?
15. **Are there request-response examples and contract tests?** Do JavaScript, mobile, backend clients, and SDKs share the exact same semantics?

## 22. Key Takeaways

- **POST requests the target resource to process the enclosed representation**; it can **create resources**, **compute**, **send commands**, or **initiate jobs**, not merely "insert data."
- **201 Created** fits when the request created a resource. **Location** helps identify the created resource; the creation boundary must be defined by the contract.
- **202 Accepted** indicates the request was accepted for processing, **not yet guaranteeing final success**. Clients need a way to look up status or receive outcome notifications.
- **200**, **204**, and **303** can also suit POST depending on processing outcome and response purpose; do not substitute status codes arbitrarily.
- POST is **not idempotent by default**. When a response is lost or times out, the server may already have committed. Use **business keys, Idempotency-Key, bounded retries, and reconciliation** if the domain needs duplicate prevention.
- **POST, PUT, and PATCH** address different intents: process/create under target resource, create/replace at a known URI, or partial modification.
- **HTTP success and business success** do not always share the same milestone. With asynchronous processing and multiple downstreams, publish **state machines, commit points, error boundaries, and recovery mechanisms**.
- A solid POST contract must also include **validation, authorization, quotas, error codes, observability, testing, and compatibility policies**, not just a method and URL.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (POST, status codes, Location, and conditional requests), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (structured error representation). Final status and representation choices must adhere to the specific integration system's contract.
