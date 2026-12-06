# Location When Creating Resources and Tracking Asynchronous Processing

> **Scope:** Lesson in **INTEGRATION_API_REST**, chapter **Status Codes**. The focus is REST API design around resources, URIs, methods, and HTTP status codes: using the `Location` header to advertise newly created resources, distinguishing completed requests from newly accepted requests, and designing a resource to track an asynchronous job. Includes HTTP/JSON, Java/Spring MVC, OpenAPI, error handling, and API testing examples.

## 1. Why Can the Same POST Return Two Different Codes?

A store has two endpoints:

1. `POST /v1/orders` creates an order. The server validates the data, records the order, and can immediately return the order by ID.
2. `POST /v1/reports` requests a monthly report. The task aggregates multiple tables, queries the data warehouse, and builds a CSV file; completion time can range from a few seconds to many minutes.

Both use POST, yet the outcome at response time is **different**. If the order has already been created, the server must report that the resource exists and provide its URI. If the report does not exist yet, the server should confirm that the job has been accepted and show the client how to track it, rather than implicitly promising completion.

Two questions must always be answered before choosing a status:

- **What finished before the HTTP response was sent?** Was the primary resource created, or is there only a pending request?
- **What should the client do next?** Read the newly created resource, monitor progress, handle an error, or download the result resource?

Returning only `200 OK` with `{"success":true}` for every case obscures these answers, forcing clients to infer behavior from custom JSON fields.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

- Accurately distinguish `201 Created`, `202 Accepted`, `200 OK`, `204 No Content`, and `303 See Other` in resource creation and background processing.
- Determine which resource URI `Location` must point to; distinguish it from `Content-Location`.
- Design a monitor resource such as `/operations/{id}` with state, result, errors, retention lifetime, and polling conventions.
- Combine idempotency, durable job persistence, authorization, and polling limits for reliable operation.
- Describe the HTTP/OpenAPI contract and test success, failure, retry, expiration, and duplicate-task paths.

## 2. HTTP Status Code Decision Table

| Status | Meaning | Suitable Example | Easily Confused With |
|---|---|---|---|
| **200 OK** | Current request succeeded, may include a representation | GET order or GET operation status | Does not mean the background task succeeded |
| **201 Created** | Request succeeded and created one or more resources | POST creating a persisted order | Should not be used when the business resource is not yet created per contract |
| **202 Accepted** | Request accepted, processing not complete; final outcome may fail | POST starting background report export | Not a promise that the job will definitely succeed |
| **204 No Content** | Request succeeded and there is no response content | Successful PUT/PATCH returning no body | Does not signify an in-progress job |
| **303 See Other** | Client can retrieve result at another URI via GET | GET operation when succeeded leads to GET report | Does not mean the initial POST already created the final resource |
| **400 Bad Request** | Request cannot be processed due to HTTP/syntax-level invalid input | Malformed JSON or structurally invalid parameter | Not a worker failure after the job was accepted |
| **401 Unauthorized** | Valid authentication credentials required | Missing valid access token | Distinct from 403 |
| **403 Forbidden** | Rejected due to insufficient permissions | User A reading user B's job | May use 404 to hide existence per policy |
| **404 Not Found** | Resource does not exist or may not be disclosed | Operation ID not found | Does not necessarily mean the job failed |
| **409 Conflict** | Request conflicts with resource state | Duplicate idempotency key with different payload | Not used for every validation error |
| **410 Gone** | Resource is gone and server knows this condition is permanent | Operation past retention, with tombstone confirming it | Not required once all traces are purged |
| **422 Unprocessable Content** | Content is syntactically valid but semantically unprocessable | Unacceptable report export date range | Distinct from job FAILED after 202 |
| **429 Too Many Requests** | Too many requests sent | Client polling too aggressively | Does not indicate task progress |
| **503 Service Unavailable** | Server temporarily unable to handle requests | Job acceptance system overloaded | Never return 202 when not durably accepted |

Key point: HTTP status describes the **current HTTP exchange**. A job accepted at 09:00 with a `202` response may fail at 09:03, yet the server cannot go back and change the earlier response's status. The client needs an address to check status later.

~~~mermaid
flowchart TD
    A["POST to API"] --> B{"Valid data and authorized?"}
    B -- "No" --> X["Appropriate 4xx"]
    B -- "Yes" --> C{"Business work finished?"}
    C -- "Primary resource created" --> D["201 Created + resource Location"]
    C -- "Processed, no resource created" --> E["200 OK or 204 No Content"]
    C -- "Not yet, but durably accepted" --> F["202 Accepted + monitor URI"]
    C -- "Not yet and cannot accept" --> G["Appropriate 4xx / 5xx"]
~~~

One nuance to keep in mind: if an endpoint's purpose is to **create the operation resource itself** and that resource was created immediately, `201` for the operation can fit even if background work has not finished. For `POST /reports`, which means **request report generation**, `202` and a monitor resource usually communicate incompleteness more clearly. Your design must precisely identify what the **primary resource** is.

## 3. `201 Created` and `Location` When Creating Resources

### 3.1. HTTP Example

Client creates an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_82",
  "items": [{"sku": "SKU-101", "quantity": 2}]
}
~~~

Server has persisted the order resource:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/orders/ord_916
Content-Type: application/json

{
  "id": "ord_916",
  "status": "PENDING_PAYMENT",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "links": {"self": "/v1/orders/ord_916"}
}
~~~

Here `Location` identifies the **newly created primary resource**. If the client calls `GET` on that URI with proper permissions, the API should serve the corresponding representation per contract. The `PENDING_PAYMENT` status is the **business state of an existing order**, not an indication that order creation is still pending. Charging payment or sending email can happen later while the **order creation** operation is already complete.

Under HTTP semantics, `201` indicates one or more new resources were created; the primary resource is identified by `Location` if present, or otherwise by the target URI per protocol rules. When POSTing to a collection like `/orders`, you **should** explicitly return Location so clients do not have to assemble URIs from IDs or guess which resource was created.

### 3.2. Which URI Should Location Contain?

- A **stable resource URI**, e.g., `/v1/orders/ord_916`, not the physical address of a pod, node, or worker host.
- The URI can be absolute or a relative reference per HTTP semantics; providing an absolute URL is often convenient for clients, provided it comes from a **trusted public base URL**.
- Behind a reverse proxy/API Gateway, never construct Location blindly from client-supplied `Host` or `Forwarded` headers. Use trusted gateway/proxy configuration to avoid forged URLs or internal addresses.
- Do not place bearer tokens, passwords, emails, or sensitive data in the URL. Unpredictable IDs deter enumeration but **do not replace authorization checks**.
- If the newly created resource resides on a read replica with lag, define expectations for read-after-write. Repeated `404`s right after a `201` can be confusing without an eventual-consistency contract.

### 3.3. Is a Body Mandatory?

`201` does not require a JSON body. You can return `201` with `Location` and no body, or return the newly created representation to save an initial GET round trip. If a body is included, clearly document whether it is a representation, a summary, or creation metadata.

`204 No Content`, by contrast, means the request succeeded with **no response content**. Do not send JSON with `204` and do not treat it as equivalent to `202`; `204` does not denote unfinished processing.

### 3.4. Distinguishing `Location` and `Content-Location`

| Header | Function | In This API |
|---|---|---|
| `Location` | Identifies a URI related to the outcome: for 201 it is the primary created resource; for redirects it is the target URI | `Location: /v1/orders/ord_916` |
| `Content-Location` | Identifies the URI corresponding to the representation enclosed in the response body per HTTP semantics | May be present when the body is a representation of that URI, but is not the creation target header |

Do not use `Content-Location` instead of `Location` to tell the client where to GET the new resource or monitor a job. Many simple APIs do not need `Content-Location`.

## 4. `202 Accepted`: Accepting Unfinished Work

Certain tasks belong in the background: large report exports, importing files with hundreds of thousands of rows, video processing, data sync, bulk notifications, or calling multiple external services with unpredictable latency. Holding an HTTP connection open until completion increases timeouts, client retry risk, and resource consumption.

`202 Accepted` states that the server accepted the request **for processing**, while processing is incomplete; the result could still be rejected or fail at a later stage. This differs from `201`, where the primary resource has already been created.

### 4.1. Example Report Generation Request

~~~http
POST /v1/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 04f38e72-d37a-4a22-bc82-6e82187de9c2
Content-Type: application/json
Prefer: respond-async

{
  "type": "monthly-orders",
  "from": "2026-10-01",
  "to": "2026-10-31",
  "format": "csv"
}
~~~

The server durably accepted the request, though the report does not exist yet:

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v1/operations/op_a71c
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{
  "id": "op_a71c",
  "type": "report-export",
  "status": "QUEUED",
  "submittedAt": "2026-11-18T09:00:00Z",
  "links": {
    "self": "/v1/operations/op_a71c"
  }
}
~~~

In this example:

- `202` confirms the job **was accepted**, not that the CSV export finished.
- `Location` points to the **operation monitor**, a readable resource to track progress.
- `Retry-After: 3` is a **polling interval hint under this API's contract**. HTTP standards do not force all clients to interpret `Retry-After` on `202` that way; hence it must be documented.
- `Prefer: respond-async` is how the client expresses a preference for async processing if supported. It does not force the server into a particular execution mode; the server defines its own policy and response behavior.
- `Idempotency-Key` is an API-contract key to avoid creating duplicate jobs when the same request is retried. Frameworks do not automatically enforce this just because the client sends the header.

**Important:** For `201`, `Location` semantically identifies the newly created resource. For `202`, HTTP **does not mandate** a `Location` pointing to an operation; this is a **useful design pattern** that must be explicitly documented in the API contract. The `202` body should also explain the current status and provide the monitor link.

If the server cannot yet durably store the request, cannot guarantee it will be recovered after a crash, or rejects it due to quota, do not return `202` first and hope a worker picks it up. Return an appropriate `4xx`/`5xx` error at acceptance time.

## 5. Tracking an Operation Resource

### 5.1. Distinguishing the Operation from the Result Resource

Each resource type has a distinct responsibility:

| Resource | Sample URI | What Does It Represent? |
|---|---|---|
| Operation | `/v1/operations/op_a71c` | One execution: requester, timestamps, status, progress, error, and result link |
| Report | `/v1/reports/r_45` | Generated report, content, format, view permissions, and retention lifetime |

A **failed** operation may produce no report. Multiple operations may produce different report versions. Never set `Location` on a `202` response to the URI of a not-yet-existing report file, causing client GETs to receive `404` without knowing whether to wait or treat it as an error.

### 5.2. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED: API durably accepts
    QUEUED --> RUNNING: Worker starts
    QUEUED --> CANCELLED: Cancelled before running
    RUNNING --> SUCCEEDED: Completed, result saved
    RUNNING --> FAILED: Terminal error
    RUNNING --> CANCELLING: Cancel requested
    CANCELLING --> CANCELLED: Stopped
    CANCELLING --> SUCCEEDED: Completed before stopping
    CANCELLING --> FAILED: Failed while stopping or processing
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Words like `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLING`, and `CANCELLED` are **task states**, not HTTP statuses. You can add `EXPIRED` for retention logic, and once an operation is purged from storage, the API must explicitly choose `404` or `410` based on whether history is retained.

If cancellation is supported, specify clearly: whether cancelling is only a request or guaranteed to stop immediately; whether already-executed business effects can be rolled back; and how a race between completion and cancellation is resolved.

### 5.3. GET Monitor While In Progress

~~~http
GET /v1/operations/op_a71c HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "op_a71c",
  "status": "RUNNING",
  "submittedAt": "2026-11-18T09:00:00Z",
  "startedAt": "2026-11-18T09:00:03Z",
  "updatedAt": "2026-11-18T09:00:36Z",
  "progress": {
    "completed": 45,
    "total": 100,
    "unit": "percent"
  },
  "links": {"self": "/v1/operations/op_a71c"}
}
~~~

**Why is the response 200 while the job is still running?** Because the current GET request **successfully read the monitor resource**; the job's business outcome is represented by `status: RUNNING`. Some APIs design GET monitor to return `202` while unfinished, but doing so requires declaring that contract clearly; `200` with a representation is simpler and easier for SDKs.

Only return percentage progress if it can be measured reliably; when total steps are unknown, use stage-based progress or omit the field. Avoid letting 99% drag on indefinitely without heartbeats, deadlines, or alerts.

### 5.4. On Success: 200 with Link or 303

**Option A – success state directly in the monitor:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "op_a71c",
  "status": "SUCCEEDED",
  "finishedAt": "2026-11-18T09:01:10Z",
  "result": {
    "reportId": "r_45",
    "href": "/v1/reports/r_45"
  }
}
~~~

The client reads `result.href` and GETs the result resource. This pattern keeps the operation schema consistent across states, fitting UIs that show history, errors, and extra metadata.

**Option B – redirect to the result with `303 See Other`:**

~~~http
HTTP/1.1 303 See Other
Location: https://api.example.test/v1/reports/r_45
Cache-Control: no-store
~~~

The client follows `Location` with a `GET` to the report. `303` clearly expresses that the result can be retrieved at another URI. Some HTTP libraries follow redirects automatically, which can hide the intermediate `303` response; clients need configuration awareness to observe or handle it properly.

**Pick one primary option; do not switch arbitrarily over time.** Under Option B, GET on a running operation returns `200` and upon completion returns `303`. Under Option A, GET always returns `200`, the client reads `status`, and then GETs `result.href`.

### 5.5. When the Job Is FAILED

Suppose the worker could not retrieve enough data to export the CSV:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "op_a71c",
  "status": "FAILED",
  "finishedAt": "2026-11-18T09:01:10Z",
  "error": {
    "code": "REPORT_SOURCE_NOT_READY",
    "message": "Source data is not ready for the reporting period.",
    "retryable": true
  }
}
~~~

`200` here **does not assert that the job succeeded**. It confirms that GET monitor succeeded; the body states the job failed. If reading the operation store itself fails, the server can return `5xx` for that GET request. Do not mechanically return `500` just because the operation's state is `FAILED`.

Errors returned to clients need stable codes and safe messages, without leaking SQL, tokens, internal paths, or other users' data. A `retryable` flag must come with concrete guidance: create a new job, retry the old operation, fix input data, or contact an administrator.

### 5.6. When the Monitor Expires

The server must document retention periods for operations and reports. If operations are kept for seven days:

- Can return `410 Gone` when the server still knows the operation once existed and has now been deleted/expired.
- Can return `404 Not Found` if all traces were deleted, it is indistinguishable from an ID that never existed, or security policy mandates hiding existence.

`410` is not required for every missing ID. The report result may have a different retention period from the operation status; clients need to know so they download within the window.

## 6. Full Client–Server Lifecycle

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant A as REST API
    participant S as Operation Store
    participant Q as Queue
    participant W as Worker
    C->>A: POST /v1/reports
    A->>S: Save operation and durable request
    A-->>C: 202 + Location /v1/operations/op_a71c
    C->>A: GET /v1/operations/op_a71c
    A->>S: Read authorized operation
    A-->>C: 200 + QUEUED / RUNNING
    Q-->>W: Deliver job
    W->>S: Record progress and terminal state
    C->>A: GET /v1/operations/op_a71c
    A-->>C: 303 + Location /v1/reports/r_45
    C->>A: GET /v1/reports/r_45
    A-->>C: 200 + report
~~~

In this diagram, the operation store and queue can be updated via an **outbox or durable acceptance mechanism**; actual execution order must close the gap between DB write and message publish. Workers and HTTP servers may run across multiple instances; state cannot live only in one JVM's memory. The failure path records `FAILED` on the operation without necessarily creating a result resource.

### 6.1. Endpoint Matrix

| URI | Method | Function | Standard Scenario Status |
|---|---|---|---|
| `/v1/orders` | POST | Create order synchronously | `201` + order Location |
| `/v1/orders/{id}` | GET | Read order | `200`; `401/403/404` if unauthorized/missing |
| `/v1/reports` | POST | Start report export | `202` + operation Location |
| `/v1/operations/{id}` | GET | Report status | `200` + body; or `303` on completion per contract |
| `/v1/reports/{id}` | GET | Read/download generated report | `200` and appropriate content |
| `/v1/operations/{id}/cancel` | POST (optional) | Request operation cancellation | Status/body per completion level and cancellation semantics |

If using `DELETE /operations/{id}` to cancel, document clearly whether it deletes the monitor resource, requests stopping execution, or reverses business effects. Never assume deleting a URI implies undoing an already-executed transaction.

## 7. Idempotency on Client Retries

Consider when the server receives `POST /reports` and persists the operation, but the connection drops **before the client receives the 202 response**. The client does not know whether the job was created and is very likely to send POST again. Without deduplication, two jobs could export the same report, write duplicate records, or incur double costs.

### 7.1. Deduplication Key

Example:

~~~http
POST /v1/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 04f38e72-d37a-4a22-bc82-6e82187de9c2
Content-Type: application/json

{"type":"monthly-orders","from":"2026-10-01","to":"2026-10-31"}
~~~

The contract must define:

1. **Key scope:** bound to the authenticated user/tenant, endpoint, and operation type. Never return another tenant's job result due to an accidental key collision.
2. **Payload fingerprint:** the same key with the same content must reference the same operation; the same key with a different payload returns an error, e.g., `409 Conflict`.
3. **Atomic handling:** saving the key and accepting the job must prevent races when two concurrent requests send the same key.
4. **On retry:** the same key and payload return the original operation URI without creating a new job. The API can preserve the original response or return an equivalent response per contract.
5. **Key expiration:** explicit retention. After expiration, resending the key may create a new job; clients must be informed of the risk.

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v1/operations/op_a71c
Content-Type: application/json

{"id":"op_a71c","status":"RUNNING"}
~~~

If the content differs with the same key:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-conflict",
  "title": "Idempotency key conflict",
  "status": 409,
  "detail": "The key has already been used for a different request payload."
}
~~~

The error follows **Problem Details**. The URI in `type` is illustrative; when publishing for real, provide stable error type documentation. The `Idempotency-Key` header must be documented; never assume every HTTP client or Spring automatically understands and handles the key.

### 7.2. Deduplication at the Worker Layer

Idempotency on the POST endpoint and idempotency of **business side effects** are two separate problems. A queue may redeliver a message after a timeout, or a worker may miss an acknowledgment from a partner even though the partner processed the request.

For example, a worker importing data by SKU needs unique constraints or safe upsert logic. A payment worker must control duplicate effects via transaction IDs and the provider's idempotency mechanisms. Never claim "exactly once" solely because HTTP has a key or a broker has acks; uniqueness must be verifiable in the business outcome.

## 8. Durability When Accepting Jobs: Avoid Returning 202 Too Early

Error-prone flow:

~~~text
API receives POST
  -> returns 202
  -> then writes message to queue
  -> API crashes before writing

Result: client has an operation URI, yet the job was never truly accepted.
~~~

A reliable design **durably persists the operation and processing request** before returning `202`. If the database and queue are separate systems, you cannot assume a transaction spans both by default. You can use a transactional outbox or equivalent mechanism:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as Operation DB + Outbox
    participant P as Outbox Publisher
    participant Q as Queue
    participant W as Worker
    C->>A: POST + Idempotency-Key
    A->>DB: Transaction: insert operation + outbox
    DB-->>A: Commit succeeded
    A-->>C: 202 + Location
    P->>DB: Read unpublished outbox rows
    P->>Q: Publish job
    Q-->>P: Ack
    P->>DB: Mark published
    Q-->>W: Deliver job, may redeliver
    W->>DB: Record RUNNING and final outcome
~~~

Outbox closes the gap between DB commit and publish, though it requires operating a publisher, monitoring lag, retrying, and cleaning up records. Because messages can be published twice or redelivered, workers must still be idempotent. Other solutions are acceptable if they prove accepted requests are never lost and provide recovery mechanisms.

### 8.1. What Should the Operation Store Hold?

- Stable ID; owner/tenant, task type, required metadata, and request reference ID.
- `QUEUED`, `RUNNING`, terminal status, accepted, started, last-updated, and finished timestamps.
- Result location or safe error code to return to the client; avoid storing unnecessary secrets.
- Heartbeat/lease or stuck-task detection; state transition rules preventing `SUCCEEDED` from reverting to `RUNNING` due to a late retry.
- Retention, users authorized to view/cancel, retry count, and required audit info.

An in-memory map in the API process is insufficient when the server has multiple instances, scales horizontally, or restarts. Use a shared state store with proper concurrency rules and contention handling.

## 9. Designing Safe Client Polling

Unbounded polling can cause massive load: 5,000 clients each polling ten times per second generate **50,000 GETs/second** just to ask for status. Polling needs bounds and adjustment signals.

Client workflow:

1. POST and check status; if `201`, handle the new resource; if `202`, extract the monitor URI per contract.
2. Wait an initial interval or server hint; call GET monitor with an authorized token.
3. On `200`, read `status`: wait on `QUEUED/RUNNING`; handle errors on `FAILED/CANCELLED`; fetch result on `SUCCEEDED`.
4. On `303`, safely GET the target Location. Note that HTTP libraries may follow redirects automatically.
5. On `429` or `503`, obey `Retry-After` if present and valid, or apply bounded backoff with jitter.
6. On `401/403/404/410`, handle authorization or resource lifecycle; do not poll forever.
7. Enforce a deadline and max attempts. When the user leaves the app, persist the operation ID and resume later instead of creating a new job.

Pseudocode:

~~~text
response = POST("/v1/reports", body, idempotencyKey)
if response.status == 201:
    handleCreatedResource(response.Location)
    stop
if response.status != 202:
    handleRequestError(response)
    stop

monitorUri = validateAndResolveLocation(response)
delay = initialDelayFromContract()
deadline = now() + maximumWait

while now() < deadline:
    wait(delayWithJitter(delay))
    poll = GET(monitorUri, authorization)

    if poll.status == 303:
        safeResultUri = validateRedirectTarget(poll.Location)
        GET(safeResultUri)
        stop

    if poll.status == 200:
        op = parseOperation(poll.body)
        if op.status == "SUCCEEDED":
            GET(op.result.href)
            stop
        if op.status in ["FAILED", "CANCELLED"]:
            showTerminalState(op)
            stop
        if op.status in ["QUEUED", "RUNNING", "CANCELLING"]:
            delay = cappedBackoff(delay, serverPollingHint)
            continue

    if poll.status in [429, 503]:
        delay = retryAfterOrBackoff(poll)
        continue

    if poll.status in [401, 403, 404, 410]:
        handleAccessOrLifetimeError(poll)
        stop

    handleOtherHttpOrNetworkError(poll)

persistMonitorUriIfPending(monitorUri)
~~~

Note that `Retry-After` per HTTP semantics can be seconds or an HTTP-date. `Retry-After` on `202` in the example is an **API polling convention**; do not assume every HTTP client supports it automatically. You can include a `nextPollAfterSeconds` field in the body if clients should handle it independently of headers, but define a clear precedence rule to prevent conflicts.

If using ETag/`If-None-Match` on cacheable operation status, `304 Not Modified` can reduce payload size but does not reduce request count. For sensitive statuses, prioritize security-appropriate cache policies. Webhooks/SSE/WebSockets can replace or supplement polling when appropriate, provided auth, retries, dropped events, and a fallback status source for reconciliation are handled.

## 10. Java/Spring MVC Implementation

The following snippets focus on **response status and Location**. Business interfaces only describe the contract; production use requires persistence, validation, authn/authz, transactions/outbox, queues, error handling, and public base URL configuration.

### 10.1. Synchronous Creation with 201

~~~java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest request) {
        // create() completes after the order is durably persisted.
        OrderView created = orderService.create(request);
        URI location = URI.create(
            "https://api.example.test/v1/orders/" + created.id());
        return ResponseEntity.created(location).body(created);
    }
}

record CreateOrderRequest(String customerId) {}
record OrderView(String id, String status) {}

interface OrderService {
    OrderView create(CreateOrderRequest request);
}
~~~

The example uses a hardcoded URL for readability. In real systems, the base URL is configured per environment or derived from a trusted proxy; path segments must be encoded with an appropriate URI builder and IDs controlled by the server. Never concatenate arbitrary client-supplied URLs into `Location`.

### 10.2. Background Task Creation with 202

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/reports")
public class ReportCommandController {
    private final ReportService reportService;

    public ReportCommandController(ReportService reportService) {
        this.reportService = reportService;
    }

    @PostMapping
    public ResponseEntity<OperationView> start(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody ReportRequest request) {
        // acceptDurably() ensures the request/operation is saved before
        // returning, and prevents duplicate keys per contract.
        OperationView operation = reportService.acceptDurably(key, request);
        URI monitor = URI.create(
            "https://api.example.test/v1/operations/" + operation.id());
        return ResponseEntity.accepted()
            .location(monitor)
            .header(HttpHeaders.RETRY_AFTER, "3")
            .cacheControl(CacheControl.noStore())
            .body(operation);
    }
}

record ReportRequest(String type, String from, String to) {}
record OperationView(String id, String status, String resultHref) {}

interface ReportService {
    OperationView acceptDurably(String key, ReportRequest request);
    OperationView findAuthorized(String id);
}
~~~

There is no automatic distributed transaction between DB and broker just by calling `acceptDurably()`. That method name describes what the service **must guarantee** via a mechanism such as a transactional outbox and a unique constraint on the idempotency key.

### 10.3. GET Monitor: 200 While Running, 303 on Completion

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/operations")
public class OperationController {
    private final ReportService reportService;

    public OperationController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/{id}")
    public ResponseEntity<?> get(@PathVariable String id) {
        // Service must verify permission to read this operation.
        OperationView operation = reportService.findAuthorized(id);

        if ("SUCCEEDED".equals(operation.status())) {
            URI result = URI.create(
                "https://api.example.test" + operation.resultHref());
            return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(result)
                .cacheControl(CacheControl.noStore())
                .build();
        }
        // QUEUED, RUNNING, FAILED, CANCELLED are all valid
        // representations of the operation: GET succeeded => HTTP 200.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(operation);
    }
}
~~~

This code chooses **Option B**: redirect when SUCCEEDED. `resultHref` must be constructed by the server from trusted data; never allow clients to inject arbitrary URLs to avoid open redirects. If choosing Option A, return `ResponseEntity.ok().body(operation)` even when `SUCCEEDED`. Production code must also handle missing operations, insufficient permissions, expiration, service errors, and missing results.

### 10.4. Testing HTTP with MockMvc

Illustrating assertions once services are properly mocked:

~~~java
// mockMvc, orderService, reportService, and return values
// must be configured in a real Spring MVC test suite.
mockMvc.perform(post("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"customerId\":\"cus_82\"}"))
    .andExpect(status().isCreated())
    .andExpect(header().string(HttpHeaders.LOCATION,
        "https://api.example.test/v1/orders/ord_916"));

mockMvc.perform(post("/v1/reports")
        .header("Idempotency-Key", "key-1")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"type\":\"monthly-orders\",\"from\":\"2026-10-01\",\"to\":\"2026-10-31\"}"))
    .andExpect(status().isAccepted())
    .andExpect(header().string(HttpHeaders.LOCATION,
        "https://api.example.test/v1/operations/op_a71c"));
~~~

Controller tests only verify the HTTP contract. Integration tests must also prove durable job acceptance, idempotency under concurrent retries, access control, and consistency of worker outcomes.

## 11. Describing with OpenAPI

OpenAPI publishes headers, statuses, and schemas rather than declaring only a generic `200` response. Condensed OpenAPI 3.1 example for the `202` + monitor pattern:

~~~yaml
openapi: 3.1.0
info:
  title: Report Export API
  version: 1.0.0
paths:
  /v1/reports:
    post:
      summary: Accept a report export request
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: {type: string}
          description: Deduplication key scoped by user and payload
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [type, from, to]
              properties:
                type: {type: string}
                from: {type: string, format: date}
                to: {type: string, format: date}
      responses:
        '202':
          description: Job accepted, still pending processing
          headers:
            Location:
              required: true
              description: Operation monitor URI for this API
              schema: {type: string, format: uri}
            Retry-After:
              description: Suggested seconds to wait before polling
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '409':
          description: Idempotency key conflicts with different content
        '422':
          description: Input data cannot be processed
        '429':
          description: Rate limit exceeded
  /v1/operations/{id}:
    get:
      summary: Read task progress and status
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Operation running or ended failed/cancelled
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '303':
          description: Operation succeeded, GET result URI
          headers:
            Location:
              required: true
              description: URI of generated report
              schema: {type: string, format: uri}
        '404':
          description: Operation not found or not disclosed
        '410':
          description: Operation monitoring window expired
components:
  schemas:
    Operation:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [QUEUED, RUNNING, CANCELLING, SUCCEEDED, FAILED, CANCELLED]
        submittedAt: {type: string, format: date-time}
        finishedAt: {type: string, format: date-time}
        resultHref: {type: string}
        error:
          type: object
          properties:
            code: {type: string}
            message: {type: string}
~~~

This example chooses the **`303` redirect option** when SUCCEEDED. If choosing `200` with a `SUCCEEDED` body, adjust response descriptions and client handling accordingly. Real OpenAPI specs also need `securitySchemes`, authentication, Problem Details error responses, retention, idempotency, and polling behavior. OpenAPI describes the contract but does not itself implement queues, transactions, or retries.

## 12. Security and Access Control

Knowing an operation ID **does not mean** being permitted to view that operation. Monitor URIs can appear in browser history, logs, tickets, or tracing systems; operations can expose request contents and sensitive data.

- Require authentication on job creation, monitoring, and result download endpoints.
- Enforce authorization by **owner/tenant and data type** on GET monitor and GET result; permission at creation time does not automatically grant permission to view forever.
- Use unpredictable IDs containing no PII; authorization is still required rather than relying solely on ID secrecy.
- Scrub tokens, SQL, stack traces, internal system details, and other users' data from error bodies and logs.
- Consider `Cache-Control: no-store` for sensitive monitors; never put tenant data into public shared caches.
- Limit job creation quotas, input sizes, concurrent jobs, polling frequency, and processing durations to prevent resource abuse.
- Only redirect to result URIs from trusted sources; never forward tokens indiscriminately to other domains.
- Publish retention lifetimes for operations, logs, and result files matching data type and business requirements.

Some APIs return `404` instead of `403` to avoid disclosing that an ID belongs to someone else. This is a contract/authorization choice and must be consistent across both the monitor and the result.

### 12.1. Observability and Operations

| Metric | Purpose |
|---|---|
| `202` acceptance rate and acceptance errors | Know whether requests are actually being accepted durably |
| Queue depth and oldest message age | Detect worker bottlenecks |
| Time from QUEUED to RUNNING | Evaluate wait times |
| Time from RUNNING to terminal status | Evaluate processing capacity |
| SUCCEEDED/FAILED/CANCELLED rates | Evaluate business outcomes, not just HTTP statuses |
| Operations not updated past threshold | Detect stuck workers or lost heartbeats |
| Monitor GET count and 429 rate | Detect overly aggressive polling |

Propagate a correlation ID across requests, operations, queues, workers, and reports. Alert on wait-time SLO breaches, rising failure rates, and unprocessed outbox rows; avoid alerting solely on CPU while missing stuck jobs.

## 13. Testing the Contract and Failure Scenarios

| Scenario | Condition | Expected Outcome |
|---|---|---|
| Order created successfully | Valid POST | `201`, valid Location, GET resource matches contract |
| Background report created | Valid POST | `202`, operation persisted and Location points to monitor |
| Queued/running | GET operation | `200` with QUEUED/RUNNING, no bogus result |
| Succeeded | Worker finishes | `200` + result link or `303` + Location depending on contract |
| Failed after 202 | Worker encounters error | `200` + FAILED/safe error on GET monitor |
| Invalid request | Malformed JSON/unacceptable semantics | Appropriate `400`/`422`, no job created |
| Retry with same key and payload | Client loses response then re-POSTs | Same operation, no new job created |
| Duplicate key, different payload | POST with used key | `409` or appropriate contract error |
| Two concurrent POSTs, same key | Race condition | Only one logical job, enforced by unique constraint/transaction |
| Worker receives duplicate message | Queue redelivery | No duplicated business side effects |
| API crashes after commit | 202 response lost | Client retry finds the existing operation |
| Queue publish fails | DB saved operation | Outbox/recovery republishes, no lost work |
| Worker dies mid-flight | Missing heartbeat | Timeout, retry, or stuck-job handling triggers |
| Another user views monitor | Insufficient permission | `403` or `404` per policy, no data leak |
| Operation expired | GET after retention | `410` if tombstone kept, or `404` per contract |
| Polling too fast | Exceeds quota | `429`, client backs off |
| Result deleted | Monitor retains history | Clear indication result is gone and next steps |

### 13.1. Testing with curl

Create order:

~~~bash
curl -i -X POST "https://api.example.test/v1/orders" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"customerId":"cus_82","items":[{"sku":"SKU-101","quantity":2}]}'
~~~

Create async report:

~~~bash
curl -i -X POST "https://api.example.test/v1/reports" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Idempotency-Key: demo-report-001" \
  -H "Content-Type: application/json" \
  -d '{"type":"monthly-orders","from":"2026-10-01","to":"2026-10-31"}'
~~~

GET operation after receiving Location:

~~~bash
curl -i "https://api.example.test/v1/operations/op_a71c" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
~~~

Do not pass `curl -L` initially if you want to observe the intermediate `303` and `Location`; when intending to follow redirects, verify the target URI, permissions, and how the client handles Authorization across origins. Domains, tokens, and IDs are illustrative only.

## 14. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Fix |
|---|---|---|
| Creating an order but returning `200 {"success":true}` without a URI | Client lacks the path to the new resource | Return `201` + Location |
| Returning `201` when primary work is still unfinished | Client assumes the result already exists | Use `202` + monitor when appropriate |
| Returning `202` without a tracking mechanism | Client cannot know if the task succeeded or failed | Publish an operation resource and contract |
| `Location` on `202` points to a not-yet-existing file | GET may return confusing 404s | Location points to monitor; result appears later |
| GET monitor returns `500` just because worker failed | Mixes HTTP error with background business error | `200` + FAILED when GET monitor itself succeeded |
| Returning `202` before durable persistence | Job can be lost if API crashes | Write transaction/outbox before responding |
| Infinite polling every 100 ms | Drives up load and cost | Backoff, jitter, quotas, deadlines |
| Idempotency only at POST, not in worker | Duplicate messages still cause double effects | Idempotent constraints in background processing |
| Monitor stored only in API memory | Restarts/load balancing lose state | Use a durable operation store |
| Monitor URI allows anonymous access | Leaks progress, inputs, results, and errors | Per-tenant authn/authz on all endpoints |
| Using Content-Location instead of Location | Wrong linking semantics | Use Location for its proper role |
| Redirecting to client-supplied URLs | Risk of open redirect or credential leak | Only construct Location from trusted sources |

## 15. Practical Exercise: Bulk Product Import

**Context:** An admin endpoint `POST /v1/imports` receives a CSV file containing 100,000 products. Importing can take fifteen minutes. Some rows are invalid; users may lose connectivity and want to track progress. Both API and workers run multiple instances.

**Exercise Requirements:**

1. Design the resource map: POST import endpoint, monitor URI, and result report URI.
2. Write the `202` response including `Location`, operation ID, initial status, polling policy, and tracking lifetime.
3. Define a state machine covering QUEUED, RUNNING, SUCCEEDED, FAILED, and cancellation states. Specify transition conditions.
4. Decide how to represent **partial success** when 1,000 of 100,000 rows fail. You may choose all-or-nothing or partial success, but clearly document the business contract.
5. Propose idempotency for the POST call and for each row/SKU on worker retries.
6. Specify retention policies for CSVs, logs, DLQ, and error reports; design authorization for viewing operations/results.
7. Write at least eight tests from the section 13 matrix covering status, Location, retries, permissions, and worker failures.

**Sample Approach:**

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v1/operations/op_import_123
Content-Type: application/json

{"id":"op_import_123","status":"QUEUED"}
~~~

After processing under a policy allowing valid rows to be saved:

~~~json
{
  "id": "op_import_123",
  "status": "SUCCEEDED",
  "outcome": "PARTIAL_SUCCESS",
  "totalRows": 100000,
  "createdRows": 99000,
  "failedRows": 1000,
  "result": {"href": "/v1/import-results/ir_123"}
}
~~~

`outcome` is a **business outcome**, not an HTTP status. Some systems use a `PARTIALLY_SUCCEEDED` terminal state instead of `SUCCEEDED` + `outcome`; either can make sense if the contract and clients agree. Before choosing, ask the business: is partial import allowed, what counts as a duplicate SKU row, how are rollbacks handled, does each batch need approval, and how long must error reports be retained?

### 15.1. Critical Thinking Questions

- If a user clicks upload on the CSV file and the API fails to return a response, will retrying POST create two operations? Where must the deduplication key be checked?
- If the worker dies at row 70,000, can the remaining rows be reprocessed without duplicating the first 69,999 rows?
- If the operation returns SUCCEEDED but the result file has expired, how should the client handle it?
- If a user's admin privileges are revoked while the job is RUNNING, should they be allowed to download the result? Could the output contain sensitive data?
- If too many clients poll, can the API rate-limit polling without impacting critical job-creation commands?

## 16. Pre-Release API Checklist

### Resource Creation

- [ ] Primary resource, completion condition, and canonical URI are defined.
- [ ] `201 Created` is used strictly with its resource-creation meaning; Location points to the primary URI.
- [ ] URI is readable per contract, contains no secrets; read-after-write consistency policy exists.
- [ ] Body, if present, matches its schema and does not contradict Location.

### Background Processing

- [ ] `202 Accepted` is returned only after the job is durably accepted.
- [ ] Monitor URI and how to obtain it are documented; 202's Location is clearly defined as an API convention.
- [ ] Operation has terminal success/failure/cancelled states and a result link or error code.
- [ ] Option `200` + result link or `303` + Location on completion is chosen and clearly documented.
- [ ] Idempotency on POST, worker retries, concurrency, and post-disconnect recovery are handled.
- [ ] Retention, `404/410`, task cancellation, and stuck-task conditions have clear contracts.

### Clients, Security, and Operations

- [ ] OpenAPI defines statuses, Location header, operation schema, errors, and polling rules.
- [ ] Clients implement backoff, jitter, timeouts, and proper `429/503` and `Retry-After` handling.
- [ ] Both operation and result enforce authentication, authorization, cache policies, and retention.
- [ ] Logs/metrics track completion, failure, queue backlog, and excessive polling rates.
- [ ] Tests cover duplicate POSTs, queue failures, worker crashes, denied permissions, and expired results.

## 17. Key Takeaways

**`201 Created`** confirms that the primary resource has been created; `Location` typically points to that resource's URI. **`202 Accepted`** confirms that the request was accepted while the processing outcome remains uncertain; a REST API often uses `Location` pointing to an **operation monitor** URI so clients have a place to track progress. This is a **design convention that must be documented**, not an inherent mandatory meaning of `202` alone.

When the work completes, the server can return **`200 OK` with a link to the result** or **`303 See Other` with `Location` pointing to the result resource**. Status codes are only part of the contract; a reliable API also requires durable job persistence, idempotency, observable states, stable errors, polling bounds, and consistent authorization.
