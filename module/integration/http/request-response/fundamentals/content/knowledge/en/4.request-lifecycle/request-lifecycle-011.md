# Distinguishing HTTP Request Completion from Business Work Completion

An application sends `POST /v1/reports` and receives `202 Accepted` after 80 ms. **Has the report already finished generating?** No: the server may only have accepted the request and placed the work onto a queue. Conversely, a client sends `POST /payments`, times out after 10 seconds, yet the payment system recorded the transaction: **not receiving a response does not mean the business operation did not happen**.

That is a critical boundary in the HTTP request–response lifecycle: **the lifecycle of an HTTP message, the lifecycle of an HTTP request–response exchange, and the lifecycle of business work are related but not identical**.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. We connect URLs, methods, status codes, headers, bodies, HTTP/1.1–HTTP/3, and connections to how backends organize **synchronous processing, queues, async jobs, status tracking, retries, idempotency, and data consistency**. The goal is knowing exactly what has finished, who confirmed it, and what the client should do next.

After this lesson, you will be able to:

- Distinguish **request body sent/received**, **HTTP response completed**, and **business task completed**.
- Interpret `200 OK`, `201 Created`, `202 Accepted`, `204 No Content`, `303 See Other`, `409 Conflict`, and timeout errors per the **API contract**.
- Design the flow **POST starts job → returns operation ID/status URL → polling or webhook → final result**.
- Explain why **client disconnects, deadlines, stream resets, or proxy `504`s do not automatically roll back transactions**.
- Control **idempotency, at-least-once delivery, retries, transactions with queues, and terminal states**.
- Read logs/traces to recognize when **HTTP is done while the business job is still running**, and practice with `curl` and Java.

## 1. How many kinds of “completion” exist?

Before measuring duration or choosing a status code, specify **what is ending**.

| Milestone | What actually happened | What is **not** guaranteed yet |
| --- | --- | --- |
| **Client finishes sending request body** | Client pushed request content into the HTTP/transport stack per tool capability | Server definitely read/parsed it all or processed business logic |
| **Server finishes receiving request message** | Parser determined full headers/content/valid stream end | Handler committed or work completed |
| **Handler decides response** | App/gateway picked status, headers, and body | Client received response or downstream jobs finished |
| **Server finishes writing HTTP response** | Server ended response per protocol and library | Client read/processed all of it; all side effects confirmed |
| **Client finishes reading HTTP response** | Final response completed per framing; body processed as far as BodyHandler specifies | All background tasks completed |
| **Business transaction commit** | Change persisted per datastore/transaction guarantees | All downstream side effects or notifications reached recipients |
| **Business operation terminal** | Job reached `succeeded`, `failed`, or `canceled` per API state machine | Customer saw the result or webhook was received/processed |
| **Client receives completion notice** | Polling, event, or webhook delivered state to consumer | Consumer completed follow-up actions if unacknowledged |

**Two symmetric misconceptions:**

- **“HTTP response finished ⇒ business work finished.”** False for asynchronous tasks, such as returning `202 Accepted` quickly while the job runs later.
- **“No HTTP response arrived ⇒ business work never ran.”** False when the server committed yet the response was lost, or a proxy/client timed out before reading the full body.

In some **synchronous** APIs, `201 Created` is sent **after the resource has been created** per contract. That is an **API-level commitment by the server**, not a universal rule that arbitrary side effects like emails, search indexing, or analytics pipelines have already completed.

### 1.1. A timeline with staggered milestones

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant A as App API
    participant Q as Job queue
    participant W as Worker
    participant D as Database
    C->>G: POST /v1/reports
    G->>A: Forward request
    A->>D: Create operation (queued)
    A->>Q: Record/enqueue work per design
    A-->>G: 202 Accepted + operation ID
    G-->>C: 202 Accepted + status URL
    Note over C,A: HTTP exchange complete
    Q-->>W: Worker picks up job
    W->>D: Generate report and store result
    W->>D: Update operation=succeeded
    Note over W,D: Business work finishes after HTTP 202
    C->>A: GET /v1/operations/op-42
    A-->>C: 200 OK, status=succeeded
```

The diagram illustrates the architecture; writing the operation and enqueuing must be designed to avoid losing jobs between steps (see transactional outbox). Polling traffic may continue going through the gateway even though the diagram simplifies the path.

### 1.2. HTTP request message differs from HTTP exchange

An **HTTP request message** is method + target + headers + optional content. Once the server detects the end of the request body, **sending the request is complete**. The server can still:

- Proceed with authentication/authorization and business processing.
- Return `4xx` or `5xx`, or start a success response.
- Write to a database, push a job onto a queue, or call external services.
- Return an early response before reading the entire body (e.g., rejecting an oversized upload).

An **HTTP exchange** includes the corresponding response; the response may have `1xx` informational responses before the final status. Receiving only `100 Continue` or `103 Early Hints` does **not** mean a final outcome exists. In HTTP/2/HTTP/3, request and response share the same stream; ending one direction or one stream **does not mean** closing the TCP/QUIC connection.

### 1.3. Fully reading the response body still does not tell the whole business story

Suppose the client receives:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-42","status":"queued"}
```

This illustrates headers and body; real HTTP/1.1 transmission requires valid framing such as `Content-Length` counted from **body bytes** or chunked coding. The client receiving full JSON means **it finished reading the 202 response representation**, not that the report file has been generated. The `status: queued` field is a **business state** in the API contract.

## 2. Three common business execution models

### 2.1. Synchronous: the response confirms completed business work

For `POST /v1/orders`, the backend can create the order record inside a transaction, then return:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":42,"status":"created"}
```

Under an **“order creation completed” contract**, `201 Created` states the resource was created. Still, sending a confirmation email or syncing a search index may be designed asynchronously post-commit; the API must specify what counts as “created” versus post-processing.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: POST /v1/orders
    A->>A: Validate + authorize
    A->>D: Transaction checking & creating order
    D-->>A: Commit succeeded, order #42
    A-->>C: 201 Created + Location
    Note over A,D: Resource created per API contract
```

**Trade-off:** returning the result in one response is easy to follow, yet the client must wait for processing to finish; overly long tasks hit client/proxy timeouts and tie up resources. Never hold an HTTP exchange open for minutes simply because job tracking wasn't designed.

### 2.2. Asynchronous: HTTP accepts, work continues after the response

For report generation, video transcoding, data imports, or indexing:

```text
POST /v1/report-jobs
       │
       ▼
Validate + authenticate + record command
       │
       ├──── 202 Accepted + operation ID/status URL ────> Client
       │
       ▼
Queue / scheduler → worker processes → terminal state
```

`202 Accepted` means **the request has been accepted for processing, yet processing has not completed**. It is intentionally **non-committal regarding the final outcome**: processing may fail or might not even run later. HTTP **provides no built-in mechanism** to send the job's “final status” back over an already-finished `202` response; the application must define a **status resource, polling, callback/webhook, or event stream**.

Specifically, **202 does not guarantee the job is in a durable queue** unless the application is engineered that way. How durable the “accepted” promise is must be specified in the contract and implementation (see transactional outbox).

### 2.3. Returning intermediate results: multi-stage business work

An operation may have stages:

```text
accepted → queued → running → uploading → succeeded
                           ├───────────────→ failed
                           └───────────────→ canceled
```

Those states are **domain/operation states**, not HTTP status codes. A `GET /v1/operations/op-42` request can return **HTTP `200 OK`** with JSON `{"status":"running"}`. The `200` only means **reading the operation status succeeded**, not that the operation succeeded.

Use distinct types or clear field names to avoid confusion:

| Field | Level | Example |
| --- | --- | --- |
| `HTTP status` | HTTP communication of one GET/POST | `202 Accepted`, `200 OK` |
| `operation.status` | Business work | `queued`, `running`, `succeeded`, `failed` |
| `operation.resultUrl` | Result location after completion | `/v1/reports/42` |
| `operation.error.code` | Job domain error | `SOURCE_FILE_UNAVAILABLE` |
| `operation.progress` | Progress signal, potentially approximate | `65` (%), `processedRows` |
| `operation.updatedAt` | Status update timestamp | ISO 8601 timestamp |

An API may respond fast while work runs long, or process slowly during the request and finally return the result. **When HTTP ends does not dictate the business model**; the contract design and commit boundary define that.

## 3. Reading HTTP status accurately against business state

HTTP status evaluates **a specific exchange**. Business status describes **an operation that can span many exchanges**. Sharing the word “success” never erases this boundary.

| HTTP response | What can it imply in HTTP? | What must not be assumed by default |
| --- | --- | --- |
| `200 OK` | Current request succeeded per method; response may hold representation. | All downstream jobs finished; or on a status GET, that the operation `succeeded`. |
| `201 Created` | One or more resources were created upon completing the request. | Emails, webhooks, indexing, or all external side effects finished. |
| `202 Accepted` | Request was accepted for processing, yet processing is incomplete. | Job will definitely succeed, already started, or will finish by a fixed deadline. |
| `204 No Content` | Request succeeded, no response content. | “Running in background”; `204` does not mean accepted for later processing. |
| `303 See Other` | Client may fetch another representation via GET at `Location`. | Business work completed merely because a redirect happened. |
| `304 Not Modified` | Conditional retrieval/cache validation; no response content. | Job status is “unchanged” or the HTTP request failed. |
| `400` / `401` / `403` / `422` | Request, auth/permission, or content rejected per semantics and policy. | Job was created; server may have rejected before enqueuing. |
| `409 Conflict` | Request conflicts with current state. | Every `409` came from a prior job succeeding. |
| `429 Too Many Requests` | Request limit exceeded. | Server successfully enqueued the job. |
| `500` / `502` / `503` / `504` | A component generated an HTTP error response. | Business server definitely made no data changes. |

### 3.1. When to return `201` vs. `202`?

Consider a report-creation endpoint:

- **`201 Created`**: when **the report resource has been created** per the endpoint's contract, and `Location` locates the new resource. Secondary tasks may continue afterward, yet never say “report completed” if the contract requires the report file to be ready when it isn't yet.
- **`202 Accepted`**: when **the report-generation job is pending or running**, the result is not ready yet, and the API wants the client to track the operation.
- **`200 OK`**: appropriate when a synchronous endpoint succeeds without creating a new resource, or when a GET retrieves **job status** successfully.
- **`204 No Content`**: appropriate for an already-completed action needing no response content, **not a substitute for `202` just because you don't want to return JSON**.

**Status must reflect the real contract.** Never return `202` just to “reply fast and avoid timeouts” if the server later drops the request without tracking or the minimum promised durability. Likewise, never return `201` claiming a resource was created when the system only scheduled it.

### 3.2. What should a `202` response contain?

HTTP does not mandate one universal JSON schema or URL for async jobs. A **recommended API contract** could look like:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store
Location: /v1/operations/op-42

{
  "operationId": "op-42",
  "status": "queued",
  "statusUrl": "/v1/operations/op-42",
  "submittedAt": "2026-11-29T03:00:00Z"
}
```

In this example, `Location` is chosen **by API convention** to point to the status resource. This is a common design choice, **not** an HTTP standard guaranteeing every `202` carries `Location` or that `Location` always points to a job. An API may also use a `statusUrl` field or a documented custom header.

Reasons to provide an operation ID/status URL:

1. A client losing connectivity after submitting can **re-locate the operation** using the defined ID or idempotency key.
2. The client can **track progress** instead of holding an HTTP connection open indefinitely.
3. The job can have terminal states and business errors independent of the initial `202` HTTP response.
4. The system can scale workers, queues, and retries without forcing clients to know implementation details.

If using `Retry-After` to **hint polling interval** on `202`, document this as a **contract convention**, since `Retry-After` does not automatically establish a universal job-polling protocol for every `202`. Values can be seconds or an HTTP-date per header rules; clients still need sensible polling caps and backoff.

### 3.3. GET status: `200` + in-progress state

Request:

```http
GET /v1/operations/op-42 HTTP/1.1
Host: api.example.com
Accept: application/json

```

Response while running:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-42",
  "status": "running",
  "progress": 65,
  "updatedAt": "2026-11-29T03:00:05Z"
}
```

Response when finished:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-42",
  "status": "succeeded",
  "resultUrl": "/v1/reports/42"
}
```

Both **GET status requests** return HTTP `200` because retrieval succeeded. Only the JSON `status` tells whether the **business operation** finished. If the operation failed, the API can return HTTP `200` for the successful status GET alongside `{"status":"failed","error":...}`; that separates **job domain failures** from failures fetching the status resource.

Another API might choose different error representations or status codes, yet must publish a consistent contract. If `GET /operations/op-42` returns `404`, do not assume the operation failed: the ID might not exist, retention may have expired, the user may lack permission, or the system intentionally hides the resource.

### 3.4. Terminal statuses and fetching the final result

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> queued: HTTP POST accepted
    queued --> running: Worker starts
    queued --> canceled: Canceled before execution if supported
    running --> succeeded: Result published
    running --> failed: Unrecoverable error per policy
    running --> canceled: Cancellation actually confirmed
    succeeded --> [*]
    failed --> [*]
    canceled --> [*]
```

`queued`/`running` are **nonterminal**; `succeeded`/`failed`/`canceled` are **terminal** in this illustrative contract. Real systems may need `retrying`, `waiting_for_input`, `partially_succeeded`, or `expired`, with well-defined meanings and valid transitions.

Once the job succeeds, the client can:

- Call `GET /v1/reports/42` at the returned `resultUrl`.
- Follow `303 See Other` from a status endpoint to the result resource if the API uses that design.
- Read the result directly inside the status JSON, if small and allowed.

**`303` is not mandatory** for asynchronous jobs; it is one design choice for directing to another resource. If the result is a large file, returning an authenticated download URL with an appropriate TTL is usually easier to manage than embedding the file inside status JSON.

## 4. Designing a complete asynchronous job contract

A reliable API needs more specification than “POST returns 202”.

### 4.1. Reference routes

| Method + path | Role | Typical status and response |
| --- | --- | --- |
| `POST /v1/report-jobs` | Request report generation | `202` + operation ID if accepted for processing |
| `GET /v1/operations/{id}` | Read status/progress | `200` + JSON `queued/running/succeeded/failed` |
| `GET /v1/reports/{id}` | Read completed report | `200`, `206`, or matching status |
| `POST /v1/operations/{id}/cancel` | Request cancellation per contract | `202` if only cancel intent accepted; `200`/`204` if confirmed complete, per contract |
| `GET /v1/operations` | List authorized operations | `200` + paginated results if provided by API |

These are **lesson-suggested routes**, not mandatory HTTP standard paths. The server needs **per-operation/resource** authorization, retention, pagination, and rate-limiting policies.

### 4.2. Polling properly

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Jobs API
    participant W as Worker
    C->>A: POST /v1/report-jobs
    A-->>C: 202 + operationId=op-42
    loop Poll with limits and backoff
        C->>A: GET /v1/operations/op-42
        A-->>C: 200 + status=queued/running
        Note left of C: Wait per API hint/backoff
    end
    W->>A: Update op-42=succeeded
    C->>A: GET /v1/operations/op-42
    A-->>C: 200 + status=succeeded + resultUrl
    C->>A: GET /v1/reports/42
    A-->>C: 200 + report
```

A good polling client should:

1. Enforce an **overall deadline** and attempt limit rather than an infinite loop.
2. Apply backoff/jitter or intervals suggested by the API; avoid thundering herds across clients.
3. Handle `429` and `503` per `Retry-After`/contract if present; transient GET status errors do not prove the job failed.
4. **Stop only when reaching a terminal state**, not merely upon receiving HTTP `200`.
5. When `failed`, read the domain **error code/reason** and recovery steps; you may need to start a **new operation** if retries are permitted.
6. When `canceled`, treat cancellation as a **confirmed state**, not inferred from the caller closing a tab or stopping polling.
7. Protect access to status/result URLs; an operation ID alone should not serve as the sole access-control proof for sensitive data.

### 4.3. Polling timeouts do not mean the job failed

Suppose GET status times out due to network issues. Possibilities:

- The job is still `running`, yet the GET status response didn't arrive.
- The job just `succeeded`, yet this polling attempt was interrupted.
- State has not synced across replicas/caches if the system is eventually consistent.
- The status service is unavailable while the worker/job keeps running.

The right response is a **controlled retry of GET status** or waiting again, not marking the operation `failed`. If the caller exhausts its monitoring budget, the **caller's** state is “stopped waiting / unknown”, distinct from the **operation's** state.

### 4.4. Progress and estimated completion

A `progress: 65` field might mean 65% of rows processed or 65% of a weighted pipeline. The API should clarify:

- Is progress **monotonic**, or can it decrease after retries/repartitioning?
- Is it measured in items, bytes, or stages?
- What if total work is unknown — `null` or omitted?
- `estimatedCompletionAt` is an **estimate**, not a hard SLA.
- Does terminal `succeeded` mean output is stored and published, or merely that worker computation finished?

**A 100% progress bar does not prove the whole system published the result**, unless the contract ties terminal status to that invariant.

### 4.5. Retention, idempotency, and resource management

An API should answer:

- How long do operation IDs live, and what does GET status return after expiration?
- If the client resends the same request with an idempotency key, does it receive the **existing operation** or create a new one?
- If the request body differs under the same key, does it return `409 Conflict` or another error?
- Who is permitted to read/cancel the operation and fetch the result?
- How long is the result retained; are download URLs temporary or single-use?
- If a job runs longer than a request deadline, does the infrastructure have workers/resources to execute it independently?

Without defining these points, returning `202` alone is insufficient for reliable business execution.

## 5. “Accepted job” must have durable guarantees

A common architectural bug is returning `202` right after placing a task into **the web process's in-memory queue**. If the process restarts before the worker runs, the operation vanishes even though the client already got “accepted”.

Guarantee levels must match the **contract**:

| Recording method | What can be guaranteed | Remaining risks |
| --- | --- | --- |
| Spawning `Thread`/`CompletableFuture` in app, returning `202` | Task scheduled in current process | Process crash, deploy, or OOM loses the task |
| Publishing to a persistent broker, waiting for **broker confirmation** per design | Broker accepted message per configured durability | Message may be redelivered, worker can fail, consumer needs idempotency |
| Writing operation record in database | Durable status resource if commit succeeds | No guarantee a worker picks it up without dispatch coordination |
| Writing **operation + outbox event** in one transaction | Command and dispatch intent commit together | Outbox publisher may retry; message delivery can still duplicate |
| Using a durable workflow engine | Workflow recovers per engine semantics | Still must design retries, side effects, and deduplication |

### 5.1. Failure window between DB and queue

A common mistake:

```text
1. INSERT operation(op-42, queued) → DB commit
2. publish message "run op-42" → broker
3. return 202
```

If the process dies **after step 1 but before step 2**, the client can poll `queued` forever while no job runs. Reversing the order to publish before commit risks a worker receiving the message before the DB holds the operation, or the DB commit failing after publish.

**Transactional outbox** is a pattern closing that gap when **DB transaction and broker do not share a distributed transaction**:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API server
    participant D as DB + outbox
    participant P as Outbox publisher
    participant Q as Message broker
    participant W as Worker
    C->>A: POST /v1/report-jobs
    A->>D: BEGIN; insert operation + outbox record; COMMIT
    D-->>A: Commit succeeded
    A-->>C: 202 + operationId
    P->>D: Fetch unpublished outbox records
    P->>Q: Publish message op-42
    Q-->>P: Publish ack per broker contract
    P->>D: Mark as published
    Q->>W: Deliver job op-42
    W->>D: Process and update status
```

If the publisher crashes after the broker accepts the message but before the DB records “published”, the message **may be published again**. That is a key reason workers must be **idempotent** — outbox does not create “exactly-once processing”. Outbox reduces **lost work intents** across failure windows, while still requiring monitoring, retries, and poison-message handling.

### 5.2. At-least-once delivery and duplicate handling

Many message brokers/queues provide **at-least-once delivery**: if a worker finishes processing without acknowledging the message, the broker can redeliver it. Example:

```text
Broker → Worker A: run op-42
Worker A: finishes writing file, updates DB
Worker A: crashes before message ack
Broker → Worker B: run op-42 again
```

If Worker B writes another file under a new name and sends two emails, the system suffers **duplicate side effects**. Use:

- Stable operation ID/command ID for **deduplication**.
- Transactions or conditional updates so only one worker claims valid state transitions (when needed).
- Idempotent side-effect design, e.g., writing results to a deterministic resource key and checking state before emitting.
- Idempotency keys when calling supporting external services; never assume a message arrives once.
- Bounded retries with backoff, dead-letter queues, or an inspectable `failed` state.

**Never equate message delivery with business completion.** A broker ack may mean the worker acknowledged handling the message per broker protocol, while the operation still waits on other steps depending on architecture.

### 5.3. A transaction commit is one milestone, not the whole world

Even when the DB commits `orders` successfully, secondary systems may still be catching up:

```text
DB order created            → committed
Search index                → updating
Email notification          → queued to send
Warehouse reservation       → needs confirmation from another system
Analytics event             → processed later
```

A `201 Created` contract can be valid once **the primary resource is created**, with secondary side effects documented as eventual. Yet if an endpoint promises **“order placed and inventory reserved”**, never report final success before the required reservation step is confirmed.

**Draw result boundaries around business invariants**, not lines of code executed. Sagas/compensation can handle multi-service workflows lacking distributed ACID transactions, though compensation **does not erase already-published external side effects as if they never happened**.

## 6. Idempotency: clients must not duplicate work over lost responses

A POST request is normally **non-idempotent by default**. If a client resends after a timeout, the system can create two orders or two payments. In asynchronous models, clients risk duplicating **job creation**, and workers risk duplicating **job execution**.

### 6.1. Two layers of idempotency to distinguish

| Layer | Situation | What mechanism is needed? |
| --- | --- | --- |
| **API submission** | Client resends `POST /v1/report-jobs` after missing `202` | Idempotency key/command ID to return the same operation on repeat requests |
| **Worker execution** | Queue redelivers `run op-42` after crash/ack timeout | Dedup/conditional processing, idempotent side effects, durable status |

Sending an `Idempotency-Key` header is a common API pattern, yet **the header alone does not guarantee** server support or exactly-once behavior. The contract must define:

1. **Key scope:** per tenant/user/endpoint or resource type?
2. **Key retention:** how long can clients safely retry?
3. **Request comparison:** is reusing the same key with a different body rejected?
4. **Concurrency:** how are two simultaneous requests with the same key handled atomically?
5. **Replay output:** returns the original `202` with operation ID, or the current status?
6. **Errors and expiration:** what should the client do once idempotency data passes its TTL?

Contract example:

```http
POST /v1/report-jobs HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: tenant-7-req-abc

{"reportType":"monthly","month":"2026-11"}
```

If accepted on the first attempt and `op-42` is created, a retry with the **same key and same body** within scope can receive `op-42` back without creating `op-43`. If the same key arrives with a different body, the API can return `409 Conflict` per published policy.

**Never store idempotency state solely in one instance's memory** if clients are load-balanced across instances or restarts must preserve strong guarantees.

### 6.2. Lost response after commit: the riskiest case

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant A as API
    participant D as Database
    C->>P: POST /payments + key=pay-77
    P->>A: Forward POST
    A->>D: Create transaction, store result by key
    D-->>A: Commit succeeded
    A--xP: Upstream reset before response arrives
    P-->>C: 502/504 if still able to form response
    Note left of C: Unsure whether transaction succeeded
    C->>P: Retry same key if API permits
    P->>A: Forward retry request
    A->>D: Look up committed key
    D-->>A: Stored result exists
    A-->>C: Result per contract, no duplicate
```

This diagram assumes **the server implements an appropriate idempotency store and transaction**. If a proxy already forwarded headers before losing upstream response, the client may get a **truncated body/reset** rather than a fresh `502`/`504`. Crucially: **a proxy timeout does not prove the payment did not occur**.

### 6.3. GET status is usually safe to retry; job-creating POST is not by default

- `GET /operations/{id}` should be designed as **safe** (creates no new jobs) and HTTP-idempotent, suited for bounded polling.
- `POST /report-jobs` mutates state; retry only with a server-enforced idempotency/command ID contract or status-lookup workflow.
- `PUT`/`DELETE` are idempotent in intended HTTP semantics, yet still require attention to concurrency, versions/preconditions, and real side effects.
- `PATCH` is not idempotent by default; rely on a specific API contract before retrying.

When receiving `429` or `503` with `Retry-After`, waiting and resending **must still obey idempotency**. `Retry-After` does not automatically make POST safe to repeat.

## 7. Disconnect, timeout, and cancel do not mean rollback

A user closes a browser tab mid-request. A client cancels an HTTP stream or closes a socket. Impact on business state depends on **when cancellation happens and how the system propagates cancellation**.

### 7.1. Three outcomes after a client disconnects

1. **Request never reached server:** business work likely didn't occur, though the client cannot prove that from a timeout alone.
2. **Server received request, hasn't committed:** with proper cancellation propagation and transaction handling, the server might abort partial work; or it might continue.
3. **Server already committed or enqueued job:** closing the connection does not undo persisted data/jobs. Work can complete long after the client stopped waiting.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    participant D as Database
    C->>A: POST /v1/report-jobs
    A->>D: Commit operation + outbox
    A-->>C: 202 Accepted
    C--xA: User closes tab / connection canceled
    A->>W: Worker still picks up job
    W->>D: Generates report and updates succeeded
    Note over C,W: Closed HTTP connection is not a job cancel command
```

### 7.2. Which timeout expired?

| Timeout or event | Scope | What must not be assumed by default |
| --- | --- | --- |
| **Client connect timeout** | Failed to open TCP/QUIC connection in time | Backend returned an HTTP status |
| **Client request/read timeout** | Did not receive response/bytes in time | Backend didn't receive or process POST |
| **Gateway `504`** | Gateway missed upstream response in time and could still respond | Upstream DB transaction rolled back |
| **Server handler deadline** | Handler exceeded execution limit | Already-enqueued work was canceled too |
| **Worker execution timeout** | One job attempt exceeded worker limit | Operation won't retry or left zero side effects |
| **HTTP/2 `RST_STREAM`/QUIC `RESET_STREAM`** | One stream was canceled/reset | Whole connection and business operation canceled |

When a client receives no HTTP response, never log `504` as if the server returned it. An HTTP status exists only when an HTTP component actually produces and transmits a response per protocol.

### 7.3. Canceling a job requires its own API and state machine

When a user wants to cancel a task, distinguish:

- **Client stops waiting:** stop polling, cancel GET status request, close tab.
- **Request operation cancellation:** call a dedicated endpoint, e.g., `POST /operations/{id}/cancel`.
- **Worker confirms canceled:** work had not started or stopped at a safe point per contract.
- **Too late to cancel:** job already `succeeded`, is committing irreversible actions, or system rejects by policy.

A cancel request can return `202 Accepted` if it only **accepted cancel intent** while the operation remains `running`; never label it `canceled` before the worker confirms. Once a payment is captured, “canceling” requires a separate **refund/compensating action**, not rolling back a commit by closing a socket.

## 8. Connections, HTTP framing, and jobs have separate lifecycles

One TCP/QUIC connection can carry many HTTP exchanges; one job can outlive **the exchanges and connections that created it**.

| Transport/HTTP stage | Completion boundary | What must **not** be inferred |
| --- | --- | --- |
| HTTP/1.1 request with `Content-Length` | Server received exact content bytes | Handler finished business processing |
| HTTP/1.1 chunked response | Client received terminating chunk/valid trailers | Post-`202` job succeeded |
| HTTP/1.1 keep-alive | Subsequent requests can share the TCP connection | TCP connection identifies the job |
| HTTP/2 stream | `END_STREAM` per state/framing | DB transaction committed or rolled back |
| HTTP/3 request stream | QUIC stream FIN per HTTP/3 rules | QUIC connection must close or job finished |
| HTTP/2 `RST_STREAM`/QUIC `RESET_STREAM` | Stream reset | All workers and side effects canceled |
| TCP FIN/RST/QUIC `CONNECTION_CLOSE` | Transport connection closed/reset | Durable operation was deleted |

Never use `Connection: close` to express a job cancellation request. That field is HTTP/1.1 connection-specific, not a business command, and must not pass verbatim into HTTP/2/3. Use a dedicated operation API if the system supports cancellation.

### 8.1. Upload finishes, yet the import job might not have started

A 2 GB upload request can finish transferring body bytes, after which the server returns `202` to begin virus scanning/importing/transcoding. Separate at least:

```text
Upload complete
    → server stored input and recorded operation
    → HTTP 202 Accepted + operation ID
    → queued
    → scanning
    → importing
    → succeeded / failed
```

**A 100% upload progress bar does not verify the file processed cleanly.** A proxy might buffer the body, the server may not have checked checksums yet, and the worker can still fail later. For large uploads, queue messages should normally reference durable object storage rather than embedding the whole file inside the message.

### 8.2. TTFB and job completion time are not the same number

Hypothetical example:

```text
t=0ms       Client POST /report-jobs
t=40ms      Server finishes receiving request
t=65ms      Commit operation + outbox
t=85ms      Client finishes reading HTTP 202
t=110ms     Worker starts
t=3500ms    Worker publishes succeeded
t=3700ms    Client poll observes succeeded
```

**HTTP submission latency** is ~85 ms. **Job execution duration** is ~3,390 ms from worker start to publication, while **observable completion latency** is ~3,700 ms at this polling interval. Never claim “report generated in 85 ms” based solely on the `202` response.

A status GET can reuse the same HTTP/1.1 persistent connection or open a stream on the same HTTP/2/HTTP/3 connection used for the POST. **Connection reuse cuts transport setup overhead, not workflow state tracking.**

## 9. Receiving completion updates: polling, SSE, and webhooks

Do not hold the initial POST response open forever just to stream all progress updates. Options include:

| Mechanism | How it works | What to manage |
| --- | --- | --- |
| **Polling** | Client repeats `GET /operations/{id}` with backoff | Rate limits, deadlines, terminal states, retention |
| **SSE** | Client subscribes to a long-lived `text/event-stream` HTTP response | Reconnects, event IDs, durable state, stream resets |
| **Webhook** | Server sends a **new HTTP request** to consumer's callback endpoint | Authentication, retries, duplicate events, SSRF URL protection |
| **WebSocket/push** | Bidirectional or server-pushed channel | Reconnects, auth, snapshot/reconciliation |

### 9.1. SSE stream termination differs from job terminal state

Client may call:

```http
GET /v1/operations/op-42/events HTTP/1.1
Host: api.example.com
Accept: text/event-stream

```

Server emits SSE content:

```text
event: progress
data: {"status":"running","progress":50}

event: completed
data: {"status":"succeeded","resultUrl":"/v1/reports/42"}

```

A subscription can return **HTTP `200 OK`** as soon as the stream establishes, even while the job runs. Here `200` means subscription succeeded, **not** that the operation succeeded. If SSE drops before the `completed` event, the client can reconnect or poll status; **a stream reset does not turn the job into failed**.

### 9.2. A webhook is a brand-new HTTP exchange

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Jobs API
    participant W as Worker
    C->>A: POST /report-jobs + callback
    A-->>C: 202 + operation ID
    W->>W: Create result, update succeeded
    W->>C: POST /webhooks/report-completed
    C->>C: Validate signature, dedup, persist event
    C-->>W: 2xx acknowledgment
    Note over C,W: Webhook is NOT a second response to the initial POST
```

Webhooks require protections:

- **Source authentication** via signatures and timestamp/replay checks per contract, or mTLS where appropriate.
- **Event ID/deduplication** because delivery can be at-least-once or retried on timeouts.
- **SSRF prevention** when callback URLs are customer-supplied: allow only valid targets and validate redirects/DNS/network policies.
- **Acknowledge after promised durable persistence**: receiver returns `2xx` only when it can take responsibility for further handling.
- **Retries/backoff, dead letters, and reconciliation**: losing a callback does not revert a job to running; use GET status for reconciliation.

A webhook returning HTTP `200` does not prove the user opened the UI or an email reached an inbox. **Business completion** and **notification delivery/consumption** remain separate milestones.

### 9.3. Choosing an approach

If the client only needs the final state, **GET polling** is simple and easy to retry. If UI needs continuous progress, **SSE** fits well alongside a GET status fallback. If the consumer is a service that cannot hold open connections, **webhooks** help, provided auth, deduplication, and reconciliation are implemented. Critical systems should rely on **durable operation state as the source of truth**, treating push channels as supplementary notifications.

## 10. Logs and tracing: finding the true completion point

To separate HTTP from business execution, track **request ID, operation ID, queue message ID, worker attempt ID, transaction ID**, and states.

Hypothetical trace example:

```text
request_id=req-17  operation_id=op-42

API:
  ingress.POST /v1/report-jobs      +0ms
  authentication/validation        +8ms
  operation+outbox commit         +34ms
  response 202 complete           +58ms

Outbox publisher:
  event claimed                   +80ms
  broker publish ack              +95ms

Worker:
  attempt #1 begins              +130ms
  result stored                 +2870ms
  operation succeeded           +2890ms

Consumer:
  GET status=succeeded          +3070ms
```

The line `response 202 complete +58ms` measures **HTTP submission**, not “job duration = 58ms”. Values across processes require proper clock alignment/tracing; never subtract two timestamps from unsynchronized clocks unconditionally.

### 10.1. Signals and meanings

| Observation | What is known | What still needs checking |
| --- | --- | --- |
| Client received `202` | API declared request accepted | Is job queued/running? Was it durably recorded? |
| GET status returns `200` + `running` | Resource read succeeded | Job is nonterminal |
| GET status returns `200` + `failed` | Job state is domain failure | Cause, retries, compensation |
| Client received `201` | Resource declared created per contract | Have secondary side effects finished? |
| Client POST read timeout | Response did not arrive in time | Did server enqueue/commit or not? |
| Proxy `504` | Gateway timed out waiting for upstream | App may still be running or already committed |
| HTTP/2 stream reset | Stream errored/canceled | Do worker state/transactions continue? |
| User closed tab | Client stopped waiting | Does API cancel the job? |
| Worker logs `completed` | Worker attempt claimed done | Did operation store commit terminal state and publish result? |
| GET status returns `404` | Cannot read status resource | Bad ID, permissions, expired retention, or missing resource? |

### 10.2. Source of truth and state transitions

A **durable operation store** with guarded state transitions usually serves well as the source of truth. Workers must prevent stale attempts from overwriting `succeeded` back to `running`, and avoid marking `succeeded` **before** required results are committed/published.

Caches/proxies can serve stale status responses; for rapidly changing operation state, typically use `Cache-Control: no-store` or an explicit cache/revalidation strategy. **A success log line or `2xx` webhook cannot replace queryable, verifiable state data.**

## 11. Java lab: `202` returned before worker finishes

The lab below uses **JDK 11+** and `com.sun.net.httpserver.HttpServer` to simulate an async API. It is **in-memory only**, lacking durable queues, transactions, authentication, idempotency, payload limits, retries, or production cancellation. Restarting the JVM loses operations. Do not use this sample as a production template.

Endpoints:

| Endpoint | Meaning |
| --- | --- |
| `POST /jobs` with text body `generate` | Creates an operation then returns `202 Accepted` and status URL |
| `GET /operations/{id}` | HTTP `200` with job status JSON |
| `GET /results/{id}` | `200` if succeeded; `409` if not ready yet |

### 11.1. Create `AsyncJobLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class AsyncJobLab {
    static final ConcurrentMap<String, Job> jobs =
            new ConcurrentHashMap<>();
    static final AtomicInteger seq = new AtomicInteger();
    static final ExecutorService workers =
            Executors.newFixedThreadPool(2);

    static class Job {
        final String id;
        volatile String status = "queued";
        Job(String id) { this.id = id; }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/jobs", AsyncJobLab::submit);
        server.createContext("/operations", AsyncJobLab::status);
        server.createContext("/results", AsyncJobLab::result);
        server.start();
        System.out.println("Lab listening on 127.0.0.1:8080");
    }

    static void submit(HttpExchange x) throws IOException {
        try {
            if (!"/jobs".equals(x.getRequestURI().getPath())) {
                respond(x, 404, "{\"error\":\"not_found\"}", null);
                return;
            }
            if (!"POST".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "POST");
                respond(x, 405, "{\"error\":\"use_post\"}", null);
                return;
            }
            String input = new String(
                    x.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8);
            if (!"generate".equals(input.trim())) {
                respond(x, 400, "{\"error\":\"invalid_body\"}", null);
                return;
            }

            String id = "op-" + seq.incrementAndGet();
            Job job = new Job(id);
            jobs.put(id, job);
            workers.submit(() -> runJob(job));

            String json = "{\"operationId\":\"" + id
                    + "\",\"statusUrl\":\"/operations/" + id + "\"}";
            respond(x, 202, json, "/operations/" + id);
        } finally {
            x.close();
        }
    }

    static void status(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                respond(x, 405, "{\"error\":\"use_get\"}", null);
                return;
            }
            String id = parseId(x, "/operations/");
            Job job = id == null ? null : jobs.get(id);
            if (job == null) {
                respond(x, 404, "{\"error\":\"not_found\"}", null);
                return;
            }
            String json = "{\"operationId\":\"" + job.id
                    + "\",\"status\":\"" + job.status + "\"";
            if ("succeeded".equals(job.status)) {
                json += ",\"resultUrl\":\"/results/" + job.id + "\"";
            }
            respond(x, 200, json + "}", null);
        } finally {
            x.close();
        }
    }

    static void result(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                respond(x, 405, "{\"error\":\"use_get\"}", null);
                return;
            }
            String id = parseId(x, "/results/");
            Job job = id == null ? null : jobs.get(id);
            if (job == null) {
                respond(x, 404, "{\"error\":\"not_found\"}", null);
            } else if (!"succeeded".equals(job.status)) {
                respond(x, 409, "{\"error\":\"not_ready\"}", null);
            } else {
                respond(x, 200,
                        "{\"report\":\"ready\",\"operationId\":\""
                                + id + "\"}", null);
            }
        } finally {
            x.close();
        }
    }

    static String parseId(HttpExchange x, String prefix) {
        String path = x.getRequestURI().getPath();
        if (!path.startsWith(prefix)) return null;
        String id = path.substring(prefix.length());
        return id.matches("op-[0-9]+") ? id : null;
    }

    static void runJob(Job job) {
        job.status = "running";
        try {
            Thread.sleep(2500);  // Simulate 2.5s processing
            job.status = "succeeded";
            System.out.println("Completed " + job.id);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            job.status = "failed";
        }
    }

    static void respond(
            HttpExchange x, int code, String json, String location)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        if (location != null) {
            x.getResponseHeaders().set("Location", location);
        }
        x.sendResponseHeaders(code, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

**Reading the code along the lifecycle:**

1. `submit()` creates the operation and schedules the job, then **sends `202` without waiting for `runJob()` to finish**.
2. A worker might already transition from `queued` to `running` before the client reads `202`; `202` is not guaranteed to be a live queue snapshot at the client.
3. `status()` returns HTTP `200` with `status=running` or `succeeded`. Only the status resource carrying terminal data confirms the job finished.
4. `result()` exposes the result only after succeeding. `409` in this lab is a contract choice for “not ready yet”, not a universal HTTP requirement for all APIs.
5. `volatile` gives visibility to threads **inside the same JVM**; it provides no persistence or atomic transactions.
6. **Two POSTs create two jobs.** The lab has no idempotency key, deduplication, durable queue, or transactional outbox, so it does not model production durability.
7. `readAllBytes()` suits only small lab bodies; production requires size/time limits and streaming.
8. The server binds only to loopback `127.0.0.1`; it uses plain HTTP/1.1 without HTTPS/mTLS/HTTP/2/HTTP/3.

### 11.2. Running the lab

Create `AsyncJobLab.java` in your practice folder and run:

```bash
javac AsyncJobLab.java
java AsyncJobLab
```

The JDK must provide module `jdk.httpserver`; in custom modular setups, add `--add-modules jdk.httpserver` if needed. If port 8080 is in use, update the port in source and test URLs. The lab needs no Internet access.

## 12. Hands-on curl: HTTP `202` finishes before the job

With the lab running at `http://127.0.0.1:8080`, open another terminal and observe step by step.

**Linux/macOS:**

```bash
# Create operation. Response returns 202 and statusUrl.
curl -i -X POST http://127.0.0.1:8080/jobs \
  -H 'Content-Type: text/plain' \
  --data-binary 'generate'

# Suppose operationId = op-1; poll status immediately and a few seconds later.
curl -i http://127.0.0.1:8080/operations/op-1
curl -i http://127.0.0.1:8080/operations/op-1

# Fetch result after succeeded; calling too early may return 409.
curl -i http://127.0.0.1:8080/results/op-1

# Nonexistent ID.
curl -i http://127.0.0.1:8080/operations/op-999
```

**Windows PowerShell:**

```powershell
curl.exe -i -X POST "http://127.0.0.1:8080/jobs" -H "Content-Type: text/plain" --data-binary "generate"
curl.exe -i "http://127.0.0.1:8080/operations/op-1"
curl.exe -i "http://127.0.0.1:8080/results/op-1"
```

`curl.exe` avoids the `curl` alias in some PowerShell versions. Two POSTs in the lab create two separate operations: **the demo has no idempotency**, so do not blindly retry POST as if safe.

| Observation | HTTP status | Interpretation |
| --- | --- | --- |
| POST `generate` | `202 Accepted` | Handler created in-memory job and scheduled worker; did not wait for completion |
| GET running operation | `200 OK` | Status endpoint returned cleanly; business work still incomplete |
| GET succeeded operation | `200 OK` | Terminal operation per demo contract |
| GET result too early | `409 Conflict` | Result not ready yet, per lab contract choice |
| GET result after succeeded | `200 OK` | Result representation available |
| GET nonexistent operation | `404 Not Found` | Job not found in memory |
| POST body other than `generate` | `400 Bad Request` | Submission rejected |

If you type commands slower than 2.5 seconds, the very first GET may already see `succeeded`. That is valid behavior: **`202` was sent before the handler waited for the worker to finish**, yet the worker can complete before you manually poll.

### 12.1. Measure submission time without mislabeling it as job duration

**Linux/macOS:**

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  -X POST http://127.0.0.1:8080/jobs \
  -H 'Content-Type: text/plain' \
  --data-binary 'generate'
```

**Windows PowerShell:**

```powershell
curl.exe -sS -o NUL -w 'status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' -X POST "http://127.0.0.1:8080/jobs" -H "Content-Type: text/plain" --data-binary "generate"
```

POST's `time_total` measures **HTTP submission transfer**, not job processing time. To know when the job completed, measure from operation creation to terminal state via status/logs/telemetry. Polling may detect completion **later** than when the worker actually finished.

If the lab server is not running, a connection error is not HTTP `404`. If the port is occupied, update the port in the server and all test URLs. Run only on a study machine and never against endpoints holding sensitive data.

## 13. Case studies: same response, different outcomes

### 13.1. `202` succeeded yet job vanished after restart

An API uses an in-memory queue and returns `202`. Immediately afterward, the app restarts; the job was never persisted and does not run.

**Analysis:** A successful HTTP exchange **does not guarantee durable acceptance**. If the contract promises the operation survives after the response, use a durable operation store + queue/outbox or workflow engine instead of just calling `ExecutorService.submit()` and returning.

### 13.2. Gateway `504` while database committed

Client sends `POST /orders`, app creates the order, gateway times out waiting on upstream and returns `504`.

**Analysis:** HTTP `504` does not prove the commit rolled back. If the client resends POST without server-side idempotency, it may create a duplicate order. Use operation/transaction IDs, status queries, and a contract-based retry policy.

### 13.3. GET status receives `200` with `failed`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"operationId":"op-42","status":"failed",
 "error":{"code":"SOURCE_FILE_UNAVAILABLE"}}
```

**Analysis:** HTTP GET status **succeeded**; the operation **failed**. The client must inspect JSON `status` and domain errors rather than declaring the job succeeded based on `200`.

### 13.4. Webhook arrives twice

Worker finishes an operation and sends a callback; consumer processes it cleanly, yet the HTTP acknowledgment is lost; sender retries the same event.

**Analysis:** Webhook delivery can repeat. The consumer must authenticate callbacks, deduplicate event IDs, and keep side effects idempotent. Two HTTP callback exchanges do not prove the business operation ran twice.

### 13.5. Cancel request arrives after worker commits

UI calls `POST /operations/op-42/cancel` after the worker already published the result.

**Analysis:** Accepting a **cancel request** does not mean cancellation succeeded. The API must define conflict/too-late handling and compensation when side effects cannot be undone; never overwrite state to `canceled` just to make the UI look clean.

### 13.6. `201 Created` yet confirmation email arrives late

Order DB commits before `201`; notification queue sends the email 30 seconds later.

**Analysis:** If the contract only promises **the order was created**, `201` is accurate; if the contract promises the email was also sent, expose secondary state or wait for required conditions. Business boundaries must be explicit, not based on arbitrary code steps.

### 13.7. Stream reset after POST reached backend

Client sends a request over HTTP/2 and receives `RST_STREAM`. The app may still be calling a payment gateway.

**Analysis:** Stream reset is not a substitute for transaction rollback. Investigate request ID, business ID, commit state, and API retry policy before sending POST again.

## 14. Self-check questions

### Question 1. Client gets `202 Accepted` in 70 ms; can we conclude the job finished in 70 ms?

**No.** `202` confirms the request was accepted for processing per HTTP semantics, while processing has not completed. Check the terminal operation state or published result per contract.

### Question 2. Does HTTP `200` from `GET /operations/op-42` prove the operation succeeded?

**No.** It only shows GET status succeeded; the body could be `{"status":"running"}` or `{"status":"failed"}`.

### Question 3. When is `201 Created` better suited than `202 Accepted`?

When the endpoint has **finished creating the resource per contract** before responding. `202` fits when request processing is still incomplete and requires a tracking mechanism.

### Question 4. Client loses the response after POST; can it retry POST by default?

**No.** The app may already have committed or enqueued the job. Require a backend-supported idempotency key/command ID or status-lookup API before retrying.

### Question 5. If the TCP connection closes, does a running worker stop automatically?

**Not necessarily.** Workers can run independently of the connection. Cancellation propagation must be explicitly designed; committed jobs never roll back automatically.

### Question 6. Does returning `204 No Content` mean “processing in background, no JSON yet”?

**No.** `204` means success with no response content; when accepting for later processing while incomplete, `202` expresses the semantics far more clearly.

### Question 7. Broker redelivering the same message means the client POSTed twice?

**No.** Broker at-least-once delivery can redeliver a job due to a worker crash/ack timeout. Worker idempotency is needed separately from API submission idempotency.

### Question 8. Inside a DB transaction, inserted operation then process crashes before publishing to queue. Is it safe?

**Not automatically.** The operation can stay stuck in `queued`. Transactional outbox or durable workflow engines reduce the failure window, while still requiring publisher retries and idempotent workers.

### Question 9. `GET /operations/op-42` returns `404`; did the job definitely fail?

**No.** The ID may not exist, retention may have expired, permissions may be missing, or the resource may be hidden; consult the contract.

### Question 10. User clicks Cancel and the cancel HTTP endpoint returns `202`; should the UI immediately show terminal canceled?

**No.** `202` may mean only the **cancel request** was accepted; wait for confirmed state or display `cancel_requested` if supported by the contract.

### Question 11. SSE stream received the completed event, yet client lost connection before saving it. Is the job re-running?

**No.** The business job may already be terminal; event delivery/consumption is a separate lifecycle. The client should reconnect and/or GET status to reconcile.

### Question 12. Worker completes DB commit yet webhook delivery fails. Can the business operation be `succeeded`?

**Depends on contract.** If the webhook is a secondary notification, the operation can succeed while delivery retries. If consumer confirmation is a **required part of the business workflow**, the state machine must reflect that and not report succeeded early.

### Question 13. Must `202` always carry `Location` and `Retry-After` headers?

**No.** Status URL, `Location`, and polling hints are **common API design conventions**, not mandatory schemas built into every `202`. Always document semantics, retry/backoff, and authentication.

### Question 14. Does HTTP/2 `END_STREAM` confirm all business work finished?

**No.** It is only an HTTP stream boundary per protocol. Jobs can continue in databases/workers after the response stream ends.

### Question 15. Is a job reporting `progress=100` always in terminal `succeeded` state?

**No.** It might still need to commit/publish results or finish final validation; the API must bind terminal status to explicit conditions.

## 15. Checklist when building APIs or investigating incidents

### 15.1. Before designing an endpoint

1. **Define “done”:** Which resources must exist, which transactions must commit, and which side effects are eventual?
2. **Choose sync/async:** Can it finish within a reasonable single HTTP exchange or does it need a long-running operation?
3. **Choose status codes:** `201` when resource creation completed; `202` when accepted while incomplete; `200`/`204` per semantics.
4. **Design the operation resource:** ID, state machine, result/error, timestamps, progress, retention, authorization.
5. **Specify submission retries:** Idempotency key/command ID, payload hash, TTL, race handling, and replay output.
6. **Ensure durable acceptance:** Operation store, broker confirmation, or transactional outbox/workflow matching the contract.
7. **Ensure safe worker retries:** Deduplication, idempotent side effects, bounded attempts, backoff, dead-lettering, and monitoring.
8. **Define cancellation:** When cancel succeeds, when it is too late, when compensation is needed, and who can cancel.
9. **Notifications:** Polling, SSE, webhooks; source of truth, reconnection, retries, and deduplication.
10. **Observability:** Request ID, operation ID, worker attempt, commit time, response time, and event delivery time.
11. **Resource protection:** Upload limits, streaming handling, queue capacity, worker concurrency, and timeouts.
12. **Security:** AuthN/AuthZ on status/results, signed URL TTLs, callback/webhook SSRF and replay protection.

### 15.2. When a request terminates abnormally

1. **How far did the client send the request?** Headers, body, byte count, framing/stream end?
2. **What response did the client receive?** `1xx` or final status, full body or reset?
3. **Who generated the status?** Edge/CDN/gateway/app; did any intermediary retry?
4. **Did the app record the operation?** Any durable commit/ack?
5. **Did a worker receive the job?** Attempt ID, retry count, state, queue lag, dead-letter?
6. **Did the DB commit?** Are there irreversible results or side effects?
7. **Does the idempotency contract allow retrying?** Same key/body? Is TTL still valid?
8. **Is the job terminal or did the caller just stop waiting?** `running`/`failed`/`succeeded` differ from a read timeout.
9. **Where did notifications go?** Webhooks/SSE can drop/duplicate; query state instead of trusting events alone.
10. **What next?** GET status, safe retry, compensation, queue investigation, or contract fix.

A good incident report states: **“POST returned 202 after 60 ms; job was durably enqueued, worker started after 2 s, result succeeded after 40 s; first callback timed out so provider re-sent the event with the same ID.”** That is far clearer than “API succeeded in 60 ms yet customer got two notifications”.

## 16. Key takeaways

- **Finishing sending/receiving an HTTP request body** only proves a request message is complete per framing, not that the service finished processing.
- **Finishing an HTTP response** only confirms the exchange/representation completed at the transport layer; **a job can keep running after `202`**.
- **`200` on GET status, `201` created, `202` accepted, and `204` no content carry distinct meanings**; never pick them merely for frontend convenience.
- **Business completion must be defined by invariants and durable state**, not a handler returning, a worker log line, or a client receiving a byte.
- **Queue ack, transaction commit, worker completed, webhook delivered, and consumer acknowledged** are separate milestones; final outcome depends on the contract.
- **Timeouts, disconnects, TCP/QUIC close, stream resets, or gateway `504`s do not prove the server did not commit**, nor do they auto-rollback.
- **Retries have two layers:** submission retries need API idempotency; worker retries/at-least-once delivery need deduplication and idempotent side effects.
- **Transactional outbox** keeps operation records and dispatch intent consistent across a DB transaction, without automatically guaranteeing exactly-once delivery.
- **Polling/SSE/webhooks** are ways clients observe outcomes; keep durable operation state as the source of truth, enforce auth, and handle backoff/reconciliation.
- **HTTP/1.1, HTTP/2, and HTTP/3 change transport mechanics without changing semantics** of `202`, job status, idempotency, and business outcomes.
- **To measure performance accurately**, separate submission latency, queue wait, job execution duration, publication time, and when the client observes terminal state.

Once you clearly answer three questions — **“Has the HTTP request/response ended?”, “Has the business work committed and reached a terminal state?”, and “Has the client learned the final outcome?”** — you will design asynchronous APIs, handle timeouts/retries, and build client–server communication accurately without mistaking a fast HTTP response for completed work.
