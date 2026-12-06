# Designing Task Acceptance with 202 and Progress-Tracking Resources

A reporting system needs to export 12 months of order history for a tenant, totaling millions of records. If `POST /v1/report-exports` holds the HTTP connection open for several minutes waiting for the export to finish, the client easily times out, the gateway may close the connection, and the user does not know whether the report was created. If the client sends another `POST`, the system also risks starting **two resource-intensive export jobs**.

An appropriate design is **fast request acceptance**, returning `202 Accepted` alongside a **task-tracking resource**, processing in the background, and letting the client check progress or results later. However, simply returning `202` does not solve reliability: **received/accepted** is different from **completed**; lost responses can still create duplicate jobs; progress status can be misread across tenants; and workers can fail or reprocess a message.

This lesson belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of the module **INTEGRATION_API_FUNDAMENTALS**. The module approaches API design as a **communication contract between systems**, spanning request–response, HTTP, and exchanged data to errors, compatibility, security, reliability, and performance. The focus of this lesson is **the contract between a work-initiating call and its entire tracking lifecycle**, not just status code syntax.

The running example exports a report via `POST /v1/report-exports` and checks `GET /v1/operations/{operationId}`. All hostnames, IDs, TTLs, quotas, statuses, and error codes in this lesson are **illustrative API conventions**, not rules automatically enforced by HTTP.

## 1. When Should You Use an Asynchronous Model?

Not every endpoint needs a background job. A synchronous API is convenient when the result is produced quickly, processing has clear deadlines, and the client truly needs the result right away. An asynchronous model is more suitable when:

- The task **exceeds practical timeout limits** of clients, proxies, or load balancers.
- It must scan large volumes of data, build PDFs/videos, import files, or perform multiple external steps.
- The system needs to **queue requests** to bound resources or prioritize work.
- Transient errors must be retried by workers under a **policy longer than a single HTTP request**.
- The user may leave the screen or lose connectivity while results still must be saved and retrieved.
- Auditing of progress, terminal outcomes, per-step failures, and cancellation is required.

Examples:

| Business Action | Synchronous Usually Fits | Asynchronous Usually Fits |
| --- | --- | --- |
| Read details of one order | Fast query, small response | Unless slow dependencies or massive aggregation is required |
| Export a one-year report | Only if data is tiny and finishes within deadline | Export job, store file, and return result URL |
| Import hundreds of thousands of CSV rows | Initial request structure check | Parse, validate row by row, and write data in a worker |
| Send an email | May accept quickly while external delivery stays async | Return job/notification status if caller needs tracking |
| Process image/video | Small images and simple pipelines can be sync | Long rendering/encoding, CPU/GPU-heavy |
| Create a payment charge | Only if provider and business support outcomes within deadline | Can use operation status if outcome depends on external party; **requires special idempotency and reconciliation** |

**Do not use `202` merely to make an API respond fast.** If after returning `202` the server can lose the work without a trace, the client is misled into thinking the request was durably accepted. You must define precisely **what "accepted" means in this system**.

### 1.1. The Contract Involves at Least Two Resource Types

In the report export example:

1. **Operation resource:** `/v1/operations/op_5001` — describes *execution*, status, progress, errors, and result links.
2. **Result resource:** `/v1/reports/rpt_1042` — the business resource produced upon success, with its own permission and expiration policies.

The two resources **do not share the same lifecycle**. An operation may be deleted after its status retention period; the report may remain downloadable longer, or vice versa. Never use a single boolean `done` to represent everything.

## 2. The Exact Meaning of `202 Accepted`

In HTTP, `202 Accepted` indicates that the request **has been accepted for processing**, but processing **has not necessarily completed** and may even **fail to carry out**. It is a *noncommittal* response: the initial `202` response **does not automatically turn into `200` or `500`** after the worker finishes.

Distinctions:

| HTTP Response | What the Caller Can Conclude | What Is Not Yet Guaranteed |
| --- | --- | --- |
| `200 OK` | Current HTTP request succeeded per endpoint semantics | Does not imply a background job or new result by default |
| `201 Created` | New resource was created per response semantics | Does not mean a long-running job completed if only an operation shell exists |
| **`202 Accepted`** | Request **was accepted for processing per contract** | Does not mean the task succeeded, finished immediately, or produced a report |
| `204 No Content` | Current request succeeded with no response body | Does not automatically provide a status URL to poll |
| `303 See Other` | Client is directed to another URI via `Location` per HTTP semantics | Not automatically mandatory after every async job |

**`202` is not required by HTTP to include `Location` or a specific JSON schema.** However, a useful API should publish **how to track status**, via a link in the body, a `Location` header pointing to the operation, or both. This is **application contract design**, not a payload mandated by HTTP.

### 2.1. "Accepted" Does Not Mean "Put Into RAM"

A common failure point:

```text
API receives request
  -> places job into an in-memory queue inside the process
  -> returns 202
  -> process crashes before a worker sees the job
```

The client was told "accepted," yet the work vanished. A trustworthy contract treats acceptance as successful **only after durably recording the processing intent** in a database/outbox or a broker with appropriate durability acknowledgments.

Not every API has to use the same queue technology. However, the **acceptance commit point** and crash-recovery capability must be defined and tested.

### 2.2. Synchronous Validation Remains Important

Before returning `202`, perform checks that **can be decided immediately and reliably**:

- Authentication and authorization to **create an export** in the corresponding tenant.
- JSON syntax, required fields, enums, date ranges, and size limits.
- Job creation quotas, concurrent job limits, and period report limits.
- Syntax and namespace of `Idempotency-Key` when required by the endpoint.

If a request is rejected immediately, return the appropriate **`400`/`401`/`403`/`409`/`422`/`429`**, **do not return `202` and create a job that fails right away just for missing basic validation**.

Conditions impossible to know prior to processing—such as a corrupt source record at row 45,000 or a dependency disconnecting mid-job—are reported in the **terminal state of the operation**.

## 3. Contract for Initiating a Long-Running Task

Suppose a consumer wants to export November 2026 orders in UTC:

```http
POST /v1/report-exports HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8

{
  "reportType": "orders",
  "format": "csv",
  "period": {
    "from": "2026-11-01T00:00:00Z",
    "toExclusive": "2026-12-01T00:00:00Z"
  }
}
```

The provider accepts the request, authenticates the caller, checks limits, durably persists the operation and enqueue intent, and then returns:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_5001
Content-Type: application/json
Cache-Control: private, no-store
Retry-After: 3

{
  "operationId": "op_5001",
  "status": "queued",
  "submittedAt": "2026-11-27T10:00:00Z",
  "statusUrl": "/v1/operations/op_5001",
  "result": null
}
```

Here:

- `Location` points to the **operation status resource**, not the not-yet-existing CSV file.
- `operationId` is a provider-issued ID, stable throughout its lifecycle.
- `status=queued` indicates the work is waiting to execute, **not yet succeeded**.
- `statusUrl` tells the consumer where to call `GET`; the contract uses the same URI as `Location`.
- `Retry-After: 3` is used as an **illustrative API polling hint**. It does not turn `202` into a universal HTTP standard governing polling intervals for every API.
- `Cache-Control: private, no-store` prevents sensitive responses from being cached per the example profile.

If relative URIs are chosen, the documentation must specify how to resolve them against the API base URL, or absolute URLs can be used when appropriate. Never leave consumers to guess operation IDs from the request body or concatenate unpublished paths.

### 3.1. Decisions That Must Be Written Into the Contract

| Decision | Example Choice | Why It Matters |
| --- | --- | --- |
| Initiation endpoint | `POST /v1/report-exports` | Creates a **new export request**, not modifying an old report |
| Acceptance response | `202 Accepted` | Final result does not exist yet |
| Durable acceptance point | Operation record + enqueue intent committed | Job is not lost after response |
| Status resource | `GET /v1/operations/{id}` | Retrieve outcome after the initial HTTP request ends |
| Operation ID | Opaque, contains no personal data | Do not use ID as proof of authorization |
| Job creation retry | Mandatory `Idempotency-Key` | Prevent enqueuing two jobs if initial response is lost |
| Polling | Suggested wait interval, backoff, and client deadline | Avoid storms when many jobs are created |
| Success | `status=succeeded` + result URL | Distinguish operation from report |
| Failure | `status=failed` + structured error | Clients handle by stable code |
| Status retention | e.g., seven days after terminal state | Clients know how long to look up |

Not every API needs a dedicated export endpoint: some use `POST /v1/operations` with a task type, but **types and permissions must be allowlisted**; avoid an unguarded public "run arbitrary command" endpoint.

## 4. Operation Lifecycle: From Queued to Terminal Outcome

A simple state model:

```text
queued -> running -> succeeded
                 -> failed
queued/running -> cancel_requested -> cancelled
                                     -> succeeded or failed if too late to cancel
```

This is the **example API's state machine**, not an HTTP-standardized enum set.

### 4.1. State Machine Diagram

```mermaid
stateDiagram-v2
    [*] --> queued: Durable acceptance
    queued --> running: Worker claims job
    running --> succeeded: Result committed
    running --> failed: Terminal failure
    running --> queued: Retry scheduled / requeue
    queued --> cancel_requested: Cancel accepted
    running --> cancel_requested: Cancel requested
    cancel_requested --> cancelled: Cancellation confirmed
    cancel_requested --> succeeded: Job already completed
    cancel_requested --> failed: Job terminates in failure
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

When workers can re-execute, do not turn `running -> queued` into a new business error; it may simply be a **requeue for retry**. If clients need details, expose `phase=retry_wait` or `nextAttemptAt`.

### 4.2. What Do the States Mean?

| `status` | Meaning | Terminal? | What Should the Caller Do? |
| --- | --- | --- | --- |
| `queued` | Request durably accepted, awaiting worker | No | Poll per policy, do not create another job |
| `running` | Worker is executing | No | Display progress if available, poll with bounds |
| `cancel_requested` | Cancel request recorded but cancellation outcome uncertain | No | Keep tracking, do not treat as already cancelled |
| `succeeded` | Result completed/committed per contract | **Yes** | Access `result` per permissions and retention |
| `failed` | Task ended in failure, no further automatic retries in workflow | **Yes** | Read `error.code`, consider creating a new operation after fixing cause |
| `cancelled` | Task confirmed cancelled per published guarantees | **Yes** | Stop waiting; check side effects/cleanup if policy requires |

**Terminal** means the operation's lifecycle has reached a final outcome under the contract, not that the result resource will exist forever. After the retention period, the operation may no longer be retrievable.

### 4.3. Avoid Misleading States

- `status=accepted` can overlap with `queued`; if both are used, distinguish them precisely.
- `done=true` is insufficient to distinguish success, failure, and cancellation.
- `progress=100` does not prove the job committed successfully; upload, checksum, transaction, or result publishing may still remain.
- `status=failed` should not be set just because one **attempt** failed and a worker will still retry.
- Accepting a cancel request **does not mean the job has stopped**; use a separate `cancel_requested` state if stopping is not instantaneous.

### 4.4. Do Not Arbitrarily Mutate Terminal Outcomes

Under the illustrative contract, `succeeded`, `failed`, and `cancelled` are **immutable terminal states** for an operation. If reprocessing is needed after a terminal failure, create a **new operation** or a well-defined resume/retry mechanism. Do not silently flip `failed` back to `running` and cause clients that stopped polling to miss the new outcome.

If the business allows "reviving" an old operation, that is a **different state machine contract** and must specify observable state transitions.

## 5. What Does the Progress-Tracking Resource Return?

The client calls:

```http
GET /v1/operations/op_5001 HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Accept: application/json
```

If the job is running:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Retry-After: 4

{
  "id": "op_5001",
  "type": "orders.export",
  "status": "running",
  "phase": "generating_csv",
  "submittedAt": "2026-11-27T10:00:00Z",
  "startedAt": "2026-11-27T10:00:05Z",
  "updatedAt": "2026-11-27T10:01:08Z",
  "completedAt": null,
  "progress": {
    "processedItems": 62000,
    "totalItems": 100000,
    "unit": "orders",
    "percent": 62
  },
  "result": null,
  "error": null
}
```

**Why does `GET` return `200 OK` while the job is running?** Because **reading the operation resource** succeeded. `200` here does not mean the report finished exporting. The work's state is expressed in `status`.

Some APIs choose to return `202` from the status endpoint while the job is still running; that can also be documented, but **the profile throughout this lesson chooses `GET operation -> 200`** for every readable state. That way the client has a fixed schema and reads `status` to learn progress.

### 5.1. Stable Schema Pattern

| Field | Suggested Type | Meaning |
| --- | --- | --- |
| `id` | string | Server-generated opaque operation ID |
| `type` | cataloged enum/string | Task kind, e.g., `orders.export` |
| `status` | enum | Public state machine status |
| `phase` | nullable/optional string | Descriptive step, e.g., `loading_data`, `generating_csv`, `publishing` |
| `submittedAt` | RFC 3339 instant | Time of durable acceptance |
| `startedAt` | RFC 3339 or null | Time worker started, may not exist yet |
| `updatedAt` | RFC 3339 instant | Last operation snapshot update |
| `completedAt` | RFC 3339 or null | Time of terminal outcome |
| `progress` | object or null | Progress metrics with clear units and bounds |
| `result` | object or null | Result link/summary, present only upon success per profile |
| `error` | object or null | Safe error code and info, used on failure |
| `expiresAt` | RFC 3339 or null | Status retention deadline per policy if defined |

Do not use a free-form `message` field as the **sole source** for machines to decide terminal states or retries. Messages can be localized or reworded without changing the code.

### 5.2. When the Task Succeeds

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op_5001",
  "type": "orders.export",
  "status": "succeeded",
  "phase": "completed",
  "submittedAt": "2026-11-27T10:00:00Z",
  "startedAt": "2026-11-27T10:00:05Z",
  "updatedAt": "2026-11-27T10:02:20Z",
  "completedAt": "2026-11-27T10:02:20Z",
  "progress": {
    "processedItems": 100000,
    "totalItems": 100000,
    "unit": "orders",
    "percent": 100
  },
  "result": {
    "reportId": "rpt_1042",
    "resourceUrl": "/v1/reports/rpt_1042",
    "format": "csv"
  },
  "error": null
}
```

The client then **calls the result resource URL** instead of trying to extract a CSV file from the status response:

```http
GET /v1/reports/rpt_1042 HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "rpt_1042",
  "status": "ready",
  "format": "csv",
  "downloadUrl": "/v1/reports/rpt_1042/download",
  "expiresAt": "2026-12-04T10:02:20Z"
}
```

Downloading via `GET /v1/reports/rpt_1042/download` can use Content-Type `text/csv` and an appropriate `Content-Disposition`. This is a separate **result resource**; every download also requires authentication/authorization and resource limits, never treating the operation ID as a password.

### 5.3. When the Task Ends in Failure

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op_5001",
  "type": "orders.export",
  "status": "failed",
  "updatedAt": "2026-11-27T10:01:12Z",
  "completedAt": "2026-11-27T10:01:12Z",
  "progress": null,
  "result": null,
  "error": {
    "type": "https://api.reports.example/problems/export-source-unavailable",
    "title": "Unable to complete report",
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "retryable": false
  }
}
```

`200 OK` here means **reading the status resource succeeded**; `status=failed` states that **the report export task** failed. Do not return HTTP `500` for `GET /operations/op_5001` just because a job failed in the past—doing so may trigger useless HTTP error retries in SDKs.

`error` in the body is a **problem-like object defined by this profile**, with `type/title/code`; it is **not itself an `application/problem+json` response** of the `GET` request. If you choose to embed full Problem Details with a `status` field, state clearly that the field reflects the **background task's** error, not the HTTP status of the `200` GET request.

### 5.4. Do Not Speculate When the Result Does Not Exist Yet

While `status=queued` or `running`, `result=null` is much more accurate than returning a seemingly valid `downloadUrl` that has no content yet. If a result URI must be pre-allocated, publish the response when callers access it too early, such as `404`/`409`/`425` per a **specific contract**, rather than leaving clients to guess.

## 6. Designing Understandable and Verifiable Progress

Progress is more than a number from 0 to 100. For a report export job, a worker may:

1. Determine the set of orders to read.
2. Fetch data in multiple batches.
3. Transform and generate CSV.
4. Check integrity.
5. Upload the file and publish the result resource.

Therefore, **reading 100% of rows does not necessarily mean the job is done**.

### 6.1. Choosing Progress Units

| Representation | When Appropriate | Limitations |
| --- | --- | --- |
| `processedItems / totalItems` | Total items are stable and known | Total may change as new data arrives |
| `processedBytes / expectedBytes` | Upload/download with known byte total | Compression or transformation can alter size |
| `phase` | Multi-step pipeline meaningful to users | Does not state remaining time percentage |
| `percent` | A defined progress model exists | May only be an estimate; not an SLA |
| `estimatedCompletionAt` | Sufficiently reliable statistics exist | Fluctuates easily when queues/dependencies shift |
| `null` or omitting `progress` | Cannot measure reliably | Clients need an "in progress" state rather than fake display |

A profile can define:

```json
{
  "status": "running",
  "phase": "transforming",
  "progress": {
    "processedItems": 62000,
    "totalItems": 100000,
    "unit": "orders",
    "percent": 62,
    "isEstimate": true
  }
}
```

`percent` must be a finite value from 0–100 with published numeric type and rounding rules. Without a reliable denominator, **do not fabricate an arbitrary 50% progress** just to make the UI look animated.

### 6.2. Must Progress Increase Monotonically?

Not inherently. If a worker retries from an older checkpoint, switches algorithms, or discovers additional data, `processedItems` can drop or `totalItems` can grow. There are two policies:

- **Fixed-snapshot progress:** lock the dataset/estimate and ensure percentages do not decrease. Requires cost to maintain the snapshot.
- **Estimated progress:** allow percentage adjustments with `isEstimate` and `updatedAt`; UI does not treat 60% as an SLA.

Do not promise "runs from 0 to 100 never going backward" if the backend cannot keep that promise during failovers or retries.

### 6.3. Distinguishing `updatedAt`, `startedAt`, and `completedAt`

`updatedAt` reflects when the status was updated, **not necessarily a per-second heartbeat**. If it stays unchanged for 20 seconds, the client cannot conclude the worker died unless the contract defines a timeout/heartbeat SLA.

To detect stuck jobs, the server should have **leases/heartbeats and internal recovery**; never make "client sees an old timestamp so it creates another job" the default behavior.

## 7. Polling: Clients Checking Status Without Causing Extra Incidents

A consumer can periodically call `GET /v1/operations/op_5001`. Polling makes sense when there is no persistent push connection, but it creates load if every client polls too frequently.

### 7.1. Client–Server Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Reports API
    participant Q as Job store / Queue
    participant W as Worker
    C->>A: POST /v1/report-exports + key K
    A->>Q: Persist operation + enqueue intent
    Q-->>A: Durable acceptance confirmed
    A-->>C: 202 + Location: /v1/operations/op_5001
    C->>A: GET /v1/operations/op_5001
    A-->>C: 200 status=queued, Retry-After: 3
    Q->>W: Dispatch job
    W->>Q: Persist state=running and progress
    C->>A: GET /v1/operations/op_5001
    A-->>C: 200 status=running, progress=62%
    W->>Q: Persist result and state=succeeded
    C->>A: GET /v1/operations/op_5001
    A-->>C: 200 status=succeeded + result URL
    C->>A: GET /v1/reports/rpt_1042
    A-->>C: 200 report metadata
```

With thousands of operations, the API can recommend a **minimum polling interval** and enforce quotas per tenant/client. An illustrative rule is **poll no more often than every three seconds**, backing off as jobs take longer or the API signals overload.

### 7.2. `Retry-After` and Polling

The example profile uses `Retry-After` on `202` and `200` operation responses to **suggest when to check status next**. This is a **convention documented in the API contract**, not a rule that every `200` or `202` in HTTP shares the same "poll after N seconds" semantics.

If the server sends `Retry-After: 5`, clients under this profile should wait **at least five seconds** before the next poll. With HTTP-date values, parse the format properly and account for clock skew. If no hint is given, use a bounded local polling schedule.

### 7.3. Backoff and Jitter for Polling

A polling schedule can grow progressively:

\[
d_k = \min(d_{\max},\ d_0 2^{k-1})
\]

With **full jitter**, sample `Uniform(0, d_k)` to avoid many clients polling simultaneously. However, when the API enforces a **polling floor** or `Retry-After`, randomness must not make the client poll **earlier than the limit**.

Example:

```text
basePoll = 2 seconds
maxPoll = 30 seconds
serverHint = 5 seconds
randomBackoff = 3 seconds
wait = max(serverHint, randomBackoff) = 5 seconds
```

To prevent all clients from retrying at the exact 5-second mark, you can add **positive jitter** after the minimum bound. Cap total wait time by the **client deadline** or UI lifecycle rather than polling forever.

### 7.4. Do Not Equate Polling Errors With Job Failure

If `GET /operations/op_5001` temporarily returns `503` because the status service errored, that **does not prove the background job failed**. The client can perform bounded retries on **GET** per the error contract. If `GET` returns `401`/`403`, handle authentication/authorization instead of polling indefinitely.

If the operation exists with `status=failed`, the client **stops polling cleanly at the protocol level** and displays the task error.

### 7.5. Client Deadlines and Server Lifecycles Differ

A mobile app might stop polling after 30 seconds or when the user closes the screen. That **does not cancel an accepted job**. When the user returns, the app uses the operation ID to check status, provided the operation is still within retention and the caller still has permission.

To actually **cancel the job**, call the dedicated cancellation API; closing a socket or aborting an HTTP `GET` does not automatically cancel background work.

## 8. Caching Status and HTTP Conditionals

Polling frequently returns identical content. Consider `ETag` to reduce transferred bytes, while keeping cache and status semantics accurate.

### 8.1. Simple Profile: No Caching

In the primary examples, responses use:

```http
Cache-Control: private, no-store
```

This is useful when operations carry sensitive data, progress changes, and intermediaries/browsers should not store responses. In exchange, every poll transfers the response, requiring **polling intervals and quotas**.

### 8.2. Optional Profile: ETag and Revalidation

If the API allows status responses to be stored **privately and always revalidated before reuse**, you can design:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "op_5001-v5"

{"id":"op_5001","status":"running","phase":"generating_csv"}
```

Client sends:

```http
GET /v1/operations/op_5001 HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
If-None-Match: "op_5001-v5"
```

If the representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "op_5001-v5"
Cache-Control: private, no-cache
```

`304` **has no body**; the client reuses the appropriate stored representation if permitted. Never design `304` as a "job not finished yet" status, because `304` only states that **the resource representation has not changed** per the validator.

Do not attach `ETag` while keeping `no-store` and expecting browser caches to reuse responses; `no-store` forbids storing the response, negating standard conditional cache reuse. Profile choices must align with security.

### 8.3. `ETag` Does Not Replace Operation ID or Status

`ETag` checks representation changes; it does not identify a logical job. `Idempotency-Key` prevents duplicate operation creation; `operationId` locates the resource; `ETag` supports conditional fetches. These three values serve **different purposes**.

## 9. Idempotency for Job-Initiation Calls

Suppose `POST /report-exports` recorded `op_5001`, but the `202` response was lost. The client retries with a **new key**; the backend may create `op_5002`, and two jobs export the same report. To prevent this, the example contract requires:

```http
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8
```

The client generates **one key per logical export action**, keeping the **same key and equivalent request** across retries. The server applies an example namespace:

```text
idempotencyNamespace = (
  authenticatedTenantId,
  authenticatedClientId,
  logicalOperation="report-export.create.v1",
  idempotencyKey
)
```

Alongside the namespace, the server stores a **request fingerprint** to detect key reuse with different content. On retries with matching key and fingerprint, the server returns **the same operation ID**.

### 9.1. Retry Recognition Matrix

| Call | Namespace / Key | Request | Contract Behavior |
| --- | --- | --- | --- |
| First call | Tenant A / Client X / `K` | November export | Create `op_5001` and return `202` |
| Retry after lost response | Tenant A / Client X / `K` | Same request | Return **`op_5001`**, do not enqueue another job |
| Retry while `op_5001` is running | Tenant A / Client X / `K` | Same request | Return same operation, e.g., `202`/status body per profile |
| Key `K` changed to December | Tenant A / Client X / `K` | Different request | **422** mismatch per profile, not treated as retry |
| Tenant B uses `K` | Different namespace | Tenant B's request | Never return Tenant A's data; process independently after authz |
| New key `K2`, identical request | New namespace | Same request | Can create a **new operation**, unless business uniqueness/quotas specify otherwise |

**An idempotency key is not an access token.** Every retry must authenticate and verify current permissions; knowing the right key does not grant access to another tenant's operation.

### 9.2. Atomic Claim to Prevent Two Concurrent Requests

Wrong:

```text
if not exists(K):
    enqueueJob()
    save(K -> operationId)
```

Two concurrent requests can both see the key absent and enqueue two jobs.

Better: the server must **atomically claim the namespace/key**, linked to the operation record and durable enqueue intent:

```text
BEGIN TRANSACTION
  INSERT idempotency(tenant, client, operation, key, fingerprint)
      -- unique constraint/CAS ensures only one caller wins
  INSERT operations(id=op_5001, status=queued, ...)
  INSERT outbox(eventId, operationId=op_5001, eventType=export.requested)
COMMIT
-> return 202 to client
-> publisher dispatches outbox to queue
```

This is **one architectural option** when the ledger, operation, and outbox reside in a single transactional store. If using a durable broker directly or multiple datastores, provide equivalent guarantees for acceptance and recovery; simply logging "enqueue succeeded" does not prove a commit.

### 9.3. Key Retention and Operation Retention Differ

Example:

```text
Idempotency key retention: 24 hours
Operation status retention: 7 days after terminal state
Report artifact retention: 7 days from report creation
```

These are three **different clocks**:

- Once the key TTL expires, an old retry may become a **new operation**, unless business uniqueness/lookup still protects it.
- Operation status remains while the report was deleted: the client may still see the job succeeded, but the download link is no longer valid.
- Report remains while operation status expired: can still download using the saved resource ID if authorized.

If clients can stay offline longer than the TTL, the provider should offer lookup by **business reference** or retain keys/operations long enough; never promise indefinite exactly-once solely via a short-TTL key.

## 10. Durable Architecture From HTTP Acceptance to Worker

### 10.1. Separating Ingress, Operation Store, Outbox, and Worker

```mermaid
flowchart LR
    C["Client"]
    A["API: authn/authz, validation<br/>idempotency claim"]
    D[("Operation store<br/>+ idempotency ledger")]
    O[("Transactional outbox")]
    Q["Durable queue"]
    W["Worker pool<br/>lease + retry budget"]
    R[("Result storage")]
    P["Status API<br/>GET /operations/{id}"]
    C -->|"POST create"| A
    A -->|"Atomic commit"| D
    A -->|"Same commit"| O
    O -->|"Publish / retry"| Q
    Q -->|"Deliver at-least-once"| W
    W -->|"Progress / terminal outcome"| D
    W -->|"Artifact commit"| R
    C -->|"Poll"| P
    P --> D
    P --> R
```

A broker can deliver the same message **multiple times**; workers must implement idempotency/deduplication or checkpointing by `operationId`. Never assume "HTTP had `Idempotency-Key`" automatically shields message handlers from duplicate delivery.

### 10.2. Three Commit Points Must Be Defined

1. **Acceptance commit:** operation and execution intent persisted durably enough to recover after a crash → can return `202`.
2. **Business/result commit:** report/artifact created durably and consistently per business rules.
3. **Terminal status commit:** operation `succeeded` or `failed` recorded, linked to the proper result or error.

In simple systems, steps 2–3 can share a transaction. With separate object storage and databases, there is usually no shared atomic transaction: you need **publish ordering, artifact verification, reconciliation, garbage collection, and failure recovery** so `succeeded` is never returned when the file is inaccessible.

### 10.3. If a Worker Crashes After Creating the File

Scenario:

```text
Worker creates rpt_1042 and uploads the file successfully.
Worker dies before writing operations.status=succeeded.
Queue redelivers the job to another worker.
```

If the new worker generates a brand-new report without checking, the system may create duplicates and bill twice. Use one of these approaches:

- Artifact name/business reference **stable by operation ID** and written atomically/conditionally.
- Worker queries already-created results before proceeding.
- Protect using database uniqueness, object storage conditional writes, leases/fencing, or appropriate provider idempotency.
- Run reconciliation that confirms the result was created and updates the operation's terminal state.

**Absolute "process once" across distributed networks cannot be promised just by having a queue.** The pragmatic goal is **no duplicate logical business outcomes** under designed and tested assumptions and bounds.

### 10.4. Workers Can Retry Without Immediately Flipping API Status to Error

For instance, a worker tries reading data from a warehouse and hits a transient error. It can record:

```text
status = running
phase = retry_wait
attemptNumber = 2
nextAttemptAt = 2026-11-27T10:01:30Z
```

Do not set `status=failed` while the system still has **automatic retries** if `failed` is defined as terminal. Maintain a retry budget, deadline/maximum job age, backoff+jitter, and dead-letter/terminal failure when retries are exhausted.

## 11. Canceling Jobs: Requesting Cancellation Differs From Successful Cancellation

A long-running task may need a cancel feature, yet not every job **can roll back**. For example, once an email is sent or funds are transferred, deleting a message cannot undo the side effect.

The example profile chooses:

```http
POST /v1/operations/op_5001/cancel HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"user_requested"}
```

If the server **accepts the cancellation request for further processing**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op_5001

{
  "id": "op_5001",
  "status": "cancel_requested"
}
```

A `202` response here means **the cancellation request was accepted**, not that the job has already been cancelled. The client continues `GET /operations/op_5001` until observing `cancelled`, `succeeded`, or `failed`.

### 11.1. Rules That Need Definition

| Scenario | Illustrative Contract Choice |
| --- | --- |
| Job is `queued` | Mark cancelled, prevent worker from starting if caught in time |
| Job is `running` | Request stop at safe checkpoint; work may still be in flight |
| Job already `succeeded` | `409` or return terminal state per policy; do not claim rollback |
| Two identical cancel requests | Idempotent semantics or dedicated key per contract; no conflicting effects |
| Out-of-tenant caller | Deny per authz, optionally mask resource with `404` |
| Worker cannot stop immediately | `cancel_requested` remains, then terminal outcome reflects reality |

If the API chooses `DELETE /v1/operations/{id}` to represent **cancellation**, distinguish it from **deleting the status record**; the two meanings differ. `DELETE` carries its own HTTP semantics and does not automatically guarantee canceling already-triggered side effects.

### 11.2. Cancellation and Commit Races

A client sends cancel while the worker is finalizing the upload. If the upload/result commits before cancellation is enforced, the operation may transition to `succeeded` even though `cancel_requested` appeared. The contract must specify **cancellable points**, precedence, and how clients observe races. Never delete the result artifact and claim `cancelled` when the report was actually published unintentionally.

## 12. Retention of Status, Results, and Error Details

Do not keep every operation record, progress log, and exported file **forever**. Define separate retention policies:

| Object | Example TTL | After Expiration |
| --- | --- | --- |
| Idempotency record | 24 hours | May no longer deduplicate old retries |
| Operation status | 7 days after terminal | `GET` may return `410 Gone` if server knows it once existed, or `404` per security policy |
| Report artifact | 7 days from creation | Download link invalid; operation may still retain history |
| Audit record | Per governance and privacy policy | Not necessarily deleted alongside the operation |
| Temporary/intermediate files | Shorter than main artifact | Cleaned up per safety and recovery rules |

**`410 Gone` is an option when the server knows a resource previously existed, is no longer available, and is permitted to disclose that fact.** If existence must be hidden to prevent cross-tenant ID enumeration, `404` may be appropriate. Never return `410` containing unauthorized operation data.

### 12.1. Keep Enough Information for Consumers to Reconcile

The consumer can store:

```json
{
  "operationId": "op_5001",
  "idempotencyKeyReference": "local-attempt-314",
  "submittedAt": "2026-11-27T10:00:00Z",
  "lastKnownStatus": "running"
}
```

`idempotencyKeyReference` here is a **local reference**, not the raw key. Depending on the client, persist the operation ID across reloads/device switches and design secure storage. Never store access tokens or secrets in publicly visible logs.

### 12.2. Downloading Results May Require Different Credentials

Report files contain sensitive data, so `downloadUrl` is not automatically a public URL. Use a tenant-authenticated/authorized endpoint or a **short-lived signed URL** scoped to downloading the exact artifact.

If using a signed URL, it is a **sensitive bearer capability** while valid: do not write it to logs, telemetry, analytics, or share casually. Expiration of a signed URL **does not mean the report was deleted**, if the API can issue a new URL to an authorized caller.

## 13. Security: Every Poll Also Requires Authorization

**An operation ID is not proof of ownership.** Callers can guess it, harvest it from logs, or receive an ID shared by someone else. The server must check:

- The authenticated principal has permission to **create the operation** for the initial tenant/resource.
- `GET /operations/{id}` only returns status for operations the caller is permitted to view.
- `result.resourceUrl` and `downloadUrl` enforce appropriate independent permissions.
- `POST /operations/{id}/cancel` succeeds only when the caller is authorized to cancel that specific job.
- Detailed errors never disclose customer names, warehouse addresses, amounts, or another tenant's topology.
- Quotas for job creation, polling, cancellation, and result downloads apply to the **verified** scope, not a self-declared `tenantId` in the body.

### 13.1. BOLA/IDOR on Operation Resources

Wrong:

```text
GET /v1/operations/op_5001
  -> SELECT * FROM operations WHERE id = :operationId
  -> return row to any authenticated user
```

Better:

```text
GET /v1/operations/op_5001
  -> authenticate caller
  -> authorize viewing this operation and its tenant/project
  -> query scoped by authorized tenant/resource
  -> project only fields caller may see
```

Even when operation status excludes the raw file, it can reveal **job type, initiator, report scope, result URL, and failure reason**, all of which may be sensitive data.

### 13.2. Do Not Blindly Trust Self-Declared Client Identity in Job Payloads

A job enqueued after authn may include `requestedBy` or `tenantId` for auditing. Workers must rely on the **verified and durably recorded context**, not merely a caller-chosen JSON field. If the job runs after the user's permissions are revoked, have a clear policy on **acceptance-time authorization** versus **execution-time re-evaluation** or time-bounded grants.

### 13.3. Quotas and Abuse Prevention

| Surface | Risk | Control |
| --- | --- | --- |
| `POST /report-exports` | Creating unlimited heavy jobs | Rate limits, concurrent jobs, max data/cost per tenant |
| `GET /operations/{id}` | Polling too aggressively | Polling floor, `429`, backoff+jitter |
| `POST /operations/{id}/cancel` | Spamming job control commands | Permissions, dedup/idempotent policy, quotas |
| `GET /reports/{id}/download` | Repeated large file downloads | Permissions and bandwidth/download limits |
| Worker retry | Exponential load on queues/DB/third parties | Retry budget, deadline, circuit breaker, dedup |

## 14. Job-Creation Errors Differ From Accepted-Job Errors

### 14.1. Errors on the Initiation Request

| Scenario | Suggested Response | Explanation |
| --- | --- | --- |
| Unparseable JSON | `400 Bad Request` | Job not accepted |
| Missing date range or wrong type | `422 Unprocessable Content` per contract | Do not enqueue nonsensical work |
| Missing credentials | `401 Unauthorized` with proper challenge | Do not create job |
| Authenticated but lacks export permission | `403 Forbidden` | Do not create job |
| Same key with different payload | `422` + `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` | Do not create second job |
| Exceeded job creation limit | `429 Too Many Requests`, optionally `Retry-After` | Shed load per quota |
| Unable to durably record operation/queue intent | `503 Service Unavailable` may fit | **Do not return `202`** without durable acceptance per contract |
| Request durably stored, accepted for processing | **`202 Accepted`** | Return operation ID and status URL |

### 14.2. Errors Inside the Job After `202`

| Scenario | In Operation Resource | Consumer Handling |
| --- | --- | --- |
| Transient network error, worker still retrying | `running` + `phase=retry_wait` or retry metadata | Continue bounded polling |
| Invalid source data found while parsing | `failed` + code `EXPORT_INPUT_INVALID` | Let user fix data / create new job |
| Backend exhausted retry budget | `failed` + code `EXPORT_SOURCE_UNAVAILABLE` | Display terminal error, allow creating new operation per policy |
| Job cancelled before commit point | `cancelled` | Stop showing progress |
| Report created successfully | `succeeded` + `result` | Read report resource |

**Do not try to "rewrite" the old request's `202` response.** Once the HTTP response has been sent, outcomes are published via the **operation status resource** or auxiliary notifications.

### 14.3. Problem Details for API Errors

Example initiation request with an invalid date range:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.reports.example/problems/invalid-export-period",
  "title": "Invalid report export period",
  "status": 422,
  "code": "INVALID_EXPORT_PERIOD",
  "invalidParams": [
    {
      "name": "period.toExclusive",
      "reason": "The end bound must be after the start bound."
    }
  ]
}
```

`application/problem+json` per **Problem Details (RFC 9457)** has standard fields such as `type`, `title`, `status`, and `detail`; `code` and `invalidParams` are **extensions of the example API**. Consumers should handle **stable codes**, not parse human-language error messages.

### 14.4. Temporary `GET` Status Error Is Not Operation Failed

If the status endpoint returns a temporary `502`/`503`, the SDK can retry **reading status** per policy, but must never overwrite `operation.status` to `failed` or recreate the job. Conversely, status `failed` inside JSON with HTTP `200` is the job's terminal outcome, not an HTTP error requiring GET retries.

## 15. Webhooks and Push Notifications Supplementing the Status Resource

In this chapter, webhooks are a way to **announce when a job changes state**, not a prerequisite for using `202`.

A workflow can look like:

1. Client creates an operation and receives `202` + `operationId`.
2. Provider processes the job.
3. Provider sends an `operation.succeeded` or `operation.failed` webhook to a registered callback.
4. Client receives the event, **verifies signature/source**, deduplicates, and uses `GET /operations/{id}` to reconcile the latest status.

### 15.1. Example Webhook Payload

```json
{
  "eventId": "evt_9021",
  "eventType": "operation.succeeded",
  "occurredAt": "2026-11-27T10:02:20Z",
  "operationId": "op_5001",
  "status": "succeeded",
  "resourceUrl": "/v1/operations/op_5001"
}
```

Receivers must verify sender proof per profile (HMAC/asymmetric signature or equivalent protection), check timestamp/anti-replay, restrict permissions, and deduplicate `eventId` per sender. **Webhooks can arrive late, duplicated, or out of order**; never assume each state is delivered once and in order.

### 15.2. Polling Is the Lookup Path When Webhooks Go Missing

Webhook delivery can fail if the receiver is offline. The operation status resource is a **queryable reconciliation source**; consumers can poll periodically or upon receiving an event. Relying solely on webhooks and deleting operations immediately after pushing makes recovery difficult.

### 15.3. Do Not Pass Secrets Into Webhooks

Do not embed internal access tokens, long-lived signed download URLs, or entire report files in webhooks unless specifically designed with strict security controls. Usually, **event ID, operation ID, status, and an authorized lookup link** suffice.

## 16. Consistency, Checkpoints, and Partial Results

### 16.1. Multi-Step Jobs Can Expose Intermediate States

Example:

```text
queued -> running / phase=reading
       -> running / phase=rendering
       -> running / phase=uploading
       -> succeeded
```

A job may save intermediate files before finishing. If `resultUrl` points to an unconfirmed file, the client may download **incomplete or wrong content**.

Publish the result resource **after the artifact satisfies success criteria**, with proper checkpointing, transactions, or reconciliation. If the API intentionally supports **partial results**, provide a dedicated schema and status for completeness; never use `succeeded` to hide partial failures.

### 16.2. Status May Be Eventual Consistent

An operation store and workers on separate clusters can introduce **observation lag**. For example, a worker wrote an artifact while the status API has not yet seen the update. The contract should state:

- Expected sync latency / status freshness or SLO where applicable.
- Whether `GET` immediately after `202` always sees the operation; if not, explain visibility conditions and special errors.
- Whether terminal status can be written before the result resource becomes readable.
- Whether clients should use ETag/polling and what to do when reading a stale snapshot.

In the illustrative profile, **`202` is returned after the operation record is committed where the status API can read it**, so an immediate `GET /operations/{id}` does not get `404` due to a missing record. If the status API reads an eventually consistent replica, use read-your-writes or contractually document the lag instead of overpromising.

### 16.3. Failures After the Server Already Returned `202`

If the queue publisher fails after acceptance, the outbox retains the intent and the publisher can retry. If a worker crashes, job state/leases and dedup allow recovery. If a report was uploaded but the DB update failed, reconciliation detects the existing artifact before retrying creation.

These are scenarios where **`202` reliability** must be verified via fault injection, not just happy-path response tests.

## 17. Server Pseudocode: Durable Acceptance Before Returning `202`

An example focused on system responsibilities, **not a production implementation**:

```typescript
async function startReportExport(req: ApiRequest) {
  const principal = await authenticate(req);
  const input = validateExportRequest(req.body);
  authorize(principal, "report.export", input);

  const key = validateIdempotencyKey(req.headers["idempotency-key"]);
  const scope = {
    tenantId: principal.tenantId,
    clientId: principal.clientId,
    operation: "report-export.create.v1"
  };
  const fingerprint = fingerprintSemanticRequest(input);

  const accepted = await database.transaction(async tx => {
    // Must be an atomic unique claim, not SELECT then INSERT.
    const existing = await tx.findOrClaimIdempotency(
      scope, key, fingerprint
    );

    if (existing.fingerprintMismatch) {
      throw apiProblem(422, "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST");
    }
    if (existing.operationId) {
      // Do not create a new job; re-check current permissions on replay.
      await authorizeOperationRead(principal, existing.operationId, tx);
      return { operationId: existing.operationId, replay: true };
    }

    const op = await tx.createOperation({
      type: "orders.export",
      tenantId: principal.tenantId,
      status: "queued",
      input
    });
    await tx.appendOutboxEvent({
      eventType: "report-export.requested",
      operationId: op.id
    });
    await tx.attachOperationToIdempotency(scope, key, op.id);
    return { operationId: op.id, replay: false };
  });

  return {
    httpStatus: 202,
    headers: {
      "Location": "/v1/operations/" + accepted.operationId,
      "Cache-Control": "private, no-store"
    },
    body: {
      operationId: accepted.operationId,
      statusUrl: "/v1/operations/" + accepted.operationId
    }
  };
}
```

`findOrClaimIdempotency` in this pseudocode **must truly** be backed by a unique constraint/transaction or equivalent mechanism. If the transaction fails before commit, the endpoint **does not return `202`**. If commit succeeds but the response is lost, a retry with the same key must locate the original operation.

This pseudocode omits full security details, fingerprint versioning, security validation, and transaction isolation; implementers must add them.

### 17.1. Worker Publishes Results in a Safe Order

```text
worker receives operationId
  -> acquire lease/fencing generation
  -> load operation with tenant/scope
  -> skip if terminal / already completed
  -> transition queued -> running atomically
  -> read source in bounded batches and checkpoint
  -> write artifact with stable identity
  -> verify artifact and access policy
  -> commit result reference + terminal succeeded
  -> emit operation.succeeded event via outbox

on transient failure:
  -> retry with backoff, jitter, budget and durable checkpoint
on terminal failure:
  -> persist error code and terminal failed
  -> emit operation.failed event via outbox
```

If a worker can still write results after losing its lease, use **fencing/generation** or atomic constraints to stop stale workers from overwriting terminal state. Never rely solely on a distributed lock TTL that is not enforced at the write target.

## 18. Bounded Client Polling: TypeScript Example

The following example illustrates a **polling schedule** driven by responses and status, with a deadline and cancellation. This is an educational skeleton; real implementations must use secure HTTP clients/SDKs, proper error parsers, and UI lifecycle management.

```typescript
type Operation = {
  id: string;
  status: "queued" | "running" | "cancel_requested"
        | "succeeded" | "failed" | "cancelled";
  result?: { resourceUrl: string } | null;
  error?: { code: string; title: string } | null;
};

const terminal = new Set(["succeeded", "failed", "cancelled"]);

function parseRetryAfterMs(value: string | null): number | null {
  if (value == null) return null;
  const raw = value.trim();
  if (/^[0-9]+$/.test(raw)) {
    const seconds = Number(raw);
    return Number.isSafeInteger(seconds) ? seconds * 1000 : null;
  }
  const timestamp = Date.parse(raw);
  return Number.isFinite(timestamp)
    ? Math.max(0, timestamp - Date.now())
    : null;
}

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return reject(signal.reason);
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    function onAbort() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

async function pollOperation(
  statusUrl: string,
  token: string,
  signal: AbortSignal,
  deadlineMs = 120_000
): Promise<Operation> {
  const deadline = performance.now() + deadlineMs;
  let polls = 0;

  while (performance.now() < deadline) {
    if (signal.aborted) throw signal.reason;
    const response = await fetch(statusUrl, {
      headers: { "Authorization": "Bearer " + token },
      cache: "no-store",
      signal
    });

    if (response.status === 401 || response.status === 403) {
      throw new Error("Authentication/authorization required");
    }
    if (response.status === 404 || response.status === 410) {
      throw new Error("Operation unavailable or expired");
    }
    if (response.status === 429 || response.status === 503) {
      // Needs dedicated retry budget/timeout/error mapping in a real SDK.
    } else if (!response.ok) {
      throw new Error("Status endpoint failed");
    } else {
      const operation = (await response.json()) as Operation;
      if (terminal.has(operation.status)) return operation;
    }

    polls += 1;
    const nominal = Math.min(30_000, 2_000 * 2 ** Math.min(polls - 1, 5));
    const fullJitter = Math.random() * nominal;
    const fromServer = parseRetryAfterMs(
      response.headers.get("Retry-After")
    );
    const waitMs = Math.max(2_000, fullJitter, fromServer ?? 0);
    const remaining = deadline - performance.now();
    if (waitMs >= remaining) break;
    await pause(waitMs, signal);
  }

  throw new Error("Polling deadline exceeded; job outcome is not known");
}
```

**Limitations of the example:** `performance.now()` measures duration in supported browsers/runtimes; this is **client-side** code, not a shell command or server worker. A real SDK needs a **per-request timeout** ensuring `fetch` aborts when the deadline expires, preventing one hung request from exceeding the deadline; plus retry budgets, network error classification, reauthentication where appropriate, and keeping tokens out of logs. `Math.random()` is only for spreading poll times, **never for generating secrets or idempotency keys**.

### 18.1. Why Not Force Polling Until Terminal?

The client may time out, be cancelled, or lose connectivity. At that point, the job outcome is **unknown-to-client**, not `failed`. The application can save the operation ID to check later, display "still processing," and avoid creating another job simply because the polling loop ended.

### 18.2. Do Not Turn Polling `GET` Into a Side-Effecting Action

`GET /operations/{id}` should have **safe** semantics: return a snapshot without restarting workers or generating new reports. Incrementing operational access/telemetry counters may happen, but client polling must not alter the operation's business state.

## 19. OpenAPI 3.1 Describing the Operation Contract

OpenAPI can express the initiation request, status resource, schemas, and errors. A condensed snippet:

```yaml
openapi: 3.1.0
info:
  title: Reports API
  version: "1.0"
components:
  schemas:
    ExportRequest:
      type: object
      required: [reportType, format, period]
      properties:
        reportType:
          type: string
          enum: [orders]
        format:
          type: string
          enum: [csv]
        period:
          type: object
          required: [from, toExclusive]
          properties:
            from: {type: string, format: date-time}
            toExclusive: {type: string, format: date-time}
    Progress:
      type: object
      required: [unit]
      properties:
        processedItems: {type: integer, minimum: 0}
        totalItems: {type: [integer, "null"], minimum: 0}
        unit: {type: string, enum: [orders]}
        percent: {type: [number, "null"], minimum: 0, maximum: 100}
    Operation:
      type: object
      required: [id, type, status, submittedAt, updatedAt]
      properties:
        id: {type: string}
        type: {type: string, enum: [orders.export]}
        status:
          type: string
          enum: [queued, running, cancel_requested, succeeded, failed, cancelled]
        phase: {type: [string, "null"]}
        submittedAt: {type: string, format: date-time}
        startedAt: {type: [string, "null"], format: date-time}
        updatedAt: {type: string, format: date-time}
        completedAt: {type: [string, "null"], format: date-time}
        progress:
          anyOf:
            - {$ref: "#/components/schemas/Progress"}
            - {type: "null"}
        result:
          type: [object, "null"]
          properties:
            reportId: {type: string}
            resourceUrl: {type: string, format: uri-reference}
        error:
          type: [object, "null"]
          properties:
            type: {type: string, format: uri}
            title: {type: string}
            code: {type: string}
paths:
  /v1/report-exports:
    post:
      operationId: requestReportExport
      summary: Accept a report export request
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema: {$ref: "#/components/schemas/ExportRequest"}
      responses:
        "202":
          description: Request durably accepted; job completion not yet guaranteed
          headers:
            Location:
              description: URI of the operation status resource
              schema: {type: string, format: uri-reference}
            Retry-After:
              description: API polling hint per contract
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status, statusUrl]
                properties:
                  operationId: {type: string}
                  status: {type: string, enum: [queued]}
                  statusUrl: {type: string, format: uri-reference}
                  result: {type: "null"}
        "400": {description: Malformed request syntax}
        "401": {description: Missing valid authentication}
        "403": {description: Not permitted to export}
        "422": {description: Invalid value or key mismatch}
        "429": {description: Job creation quota exceeded}
        "503": {description: Unable to guarantee acceptance at this time}
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      summary: Read task status and result
      parameters:
        - name: operationId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Snapshot read successfully, even if job is incomplete or failed
          content:
            application/json:
              schema: {$ref: "#/components/schemas/Operation"}
        "401": {description: Not validly authenticated}
        "403": {description: Insufficient permission to view operation}
        "404": {description: Does not exist or resource undisclosed}
        "410": {description: Operation retention expired if policy allows disclosure}
        "429": {description: Polling too frequently}
  /v1/operations/{operationId}/cancel:
    post:
      operationId: cancelOperation
      summary: Request job cancellation if still possible
      parameters:
        - name: operationId
          in: path
          required: true
          schema: {type: string}
      responses:
        "202": {description: Cancellation request accepted, cancellation not yet guaranteed}
        "403": {description: No permission to cancel}
        "404": {description: Operation undisclosed}
        "409": {description: Too late or cannot be cancelled}
```

This is an **academic fragment**, lacking full `securitySchemes`, report resource requests/responses, Problem Details schemas, start/end date constraints, quotas, signed download URLs, examples, and tenant permission models. Some code generators have uneven support for OpenAPI 3.1/JSON Schema; test `type: ["object", "null"]` and `uri-reference` in practice.

### 19.1. Schemas Do Not Enforce the State Machine

The `status` enum in the schema only blocks unlisted values; it does not prevent transitioning from `succeeded` back to `running`. Rules for **transitions, permissions, retention, and post-commit results** must live in prose documentation, server logic, and contract tests.

### 19.2. API Versioning and Field Evolution

Adding `phase` or an optional metadata field can be compatible for clients that ignore unknown fields. However:

- Changing the meaning of `202` to "already done" is a breaking contract change.
- Changing `Location` from the operation to the result unannounced breaks polling clients.
- Adding a new terminal status to the enum can break SDKs using exhaustive switches.
- Changing `percent` from exact counts to estimates can alter UX.
- Shrinking retention from seven days to one hour can prevent mobile apps from looking up older jobs.

Manage changes according to the contract and provide consumer upgrade examples.

## 20. Contract Test Matrix for `202` and Operation Resources

Tests must observe **HTTP responses, the operation store, queue/outbox, workers, artifacts, and access control**, rather than just asserting a single status code.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| ASYNC-01 | Valid export, authorized caller, acceptance commits | `202`, valid `Location`/`statusUrl`, durable operation record |
| ASYNC-02 | `GET` immediately after `202` | Operation found per read-after-acceptance policy |
| ASYNC-03 | Job `queued` | `GET` returns `200` and `status=queued`, does not fake success |
| ASYNC-04 | Worker transitions `queued -> running` | Poll observes state and reasonable `updatedAt` |
| ASYNC-05 | Job completes | `status=succeeded`, `result.resourceUrl` points to committed report |
| ASYNC-06 | Client fetches result URL after `succeeded` | Allowed to download/read report per permissions |
| ASYNC-07 | Job terminal failure | `GET` status still `200`, body `status=failed` + stable error code |
| ASYNC-08 | Worker transient error with retries left | Does not set terminal `failed` prematurely |
| ASYNC-09 | Job `running` with `progress=null` | Consumer still renders valid state without faking 0/50% |
| ASYNC-10 | `percent=100` while artifact not yet committed | Does not transition to succeeded solely from percent |
| ASYNC-11 | Total progress items change mid-run | Follows the profile's estimate/monotonic policy |
| ASYNC-12 | `POST` invalid JSON or missing required fields | Returns `400`/`422`, does not enqueue |
| ASYNC-13 | Missing credentials | `401` and no operation created |
| ASYNC-14 | Lacks tenant export permission | `403`, no operation created |
| ASYNC-15 | Tenant A attempts `GET` on Tenant B's operation | Denied/hidden per policy, no Tenant B metadata leaked |
| ASYNC-16 | Tenant A attempts to download Tenant B's report | Blocked even if report ID/link is known |
| ASYNC-17 | `POST` exceeds quota or concurrent jobs | `429`/proper error code, worker budget respected |
| ASYNC-18 | DB/outbox fails to commit when API wants to return `202` | Does not return accepted; clear error |
| ASYNC-19 | Acceptance commits but `202` response is lost | Retry with same key finds **same operation ID** |
| ASYNC-20 | Concurrent requests with same key/fingerprint | Single operation created; unique claim blocks duplicates |
| ASYNC-21 | Same key with changed period | `422` key mismatch, does not enqueue another |
| ASYNC-22 | Identical key across different tenants | Separate namespaces, does not receive prior tenant's status or result |
| ASYNC-23 | New key with identical payload | Follows business uniqueness/quota; not confused with old retry |
| ASYNC-24 | Client retries after key TTL | Behavior matches contract and reconciliation path exists |
| ASYNC-25 | Outbox publisher crashes after commit | Work is still dispatched or recovered |
| ASYNC-26 | Queue delivers the same message twice | Worker deduplicates, no unwanted duplicate report/side effects |
| ASYNC-27 | Worker crashes after upload, before status succeeded | Reconciles existing artifact and updates operation, no duplicate created |
| ASYNC-28 | Worker loses lease and writes late | Fencing/atomic transition blocks stale overwrite |
| ASYNC-29 | Client polls faster than floor | Rate-limited/advised to wait per contract |
| ASYNC-30 | `GET` poll receives `503` | Client performs bounded GET retries, does not create new export |
| ASYNC-31 | `GET` returns `status=failed` | Client stops polling, does not treat as HTTP error |
| ASYNC-32 | `Retry-After` exceeds remaining polling deadline | Client stops, does not poll before the hint time |
| ASYNC-33 | Client loses network / closes tab after `202` | Job still runs; operation ID can look it up later |
| ASYNC-34 | Two cancels on the same job | No invalid cancel side effect or contradictory result |
| ASYNC-35 | Cancel when job already succeeded | Does not claim cancel succeeded or rolled back if not performed |
| ASYNC-36 | Cancel arrives before result commit | Terminal status follows checkpoint/cancel policy |
| ASYNC-37 | Status resource past retention | `404`/`410` per policy, no unauthorized operation leak |
| ASYNC-38 | Result URL expired while operation remains | Response indicates availability accurately without denying job succeeded |
| ASYNC-39 | Matching `If-None-Match` under ETag cache profile | `304` without body, cache semantics preserved |
| ASYNC-40 | Response chooses `no-store` | No invalid conditional cache reuse expected |
| ASYNC-41 | Follow-up webhook arrives duplicated or out of order | Consumer verifies signature/dedups and reconciles via status resource |
| ASYNC-42 | Token/signed URL appears in telemetry | Redacted and handled as violation per policy |
| ASYNC-43 | Status enum adds new value in newer API version | Consumer falls back safely or upgrades per contract |
| ASYNC-44 | Job failed after returning `202` | Audit separates `accepted` and `failed`; does not record two successes |
| ASYNC-45 | Caller swaps operation ID on cancel endpoint | Does not cancel unauthorized job |

### 20.1. Acceptance Criteria in Given–When–Then Format

```text
AC-ASYNC-01: 202 only after durable acceptance
Given a valid export request and an authorized caller
When  the server writes the operation and outbox successfully
Then  the response is 202 Accepted with Location pointing to the operation
And   GET operation can retrieve it per the consistency policy
And   the job has a recovery path if the API process crashes

AC-ASYNC-02: Timeout does not create two jobs
Given POST export with key K committed op_5001
And   the 202 response was lost on the network
When  the caller retries with the same scope, key K, and equivalent payload
Then  the server returns op_5001
And   only one logical export is enqueued/processed per contract

AC-ASYNC-03: Failed job does not turn GET into 500
Given op_5001 transitioned to terminal failed
When  an authorized caller calls GET /v1/operations/op_5001
Then  the HTTP response is 200 with status=failed
And   the body contains a safe terminal error code and no fake result

AC-ASYNC-04: Do not expose operations across tenants
Given op_5001 belongs to tenant-A
When  a tenant-B caller calls GET status or cancels op_5001
Then  the API denies/hides the resource per policy
And   does not return tenant-A report links, inputs, progress, or sensitive metadata

AC-ASYNC-05: Requesting cancel does not equal already cancelled
Given a job is running and cancellable at a checkpoint
When  an authorized caller sends POST cancel
Then  the server may return 202 with status=cancel_requested
And   the client keeps tracking until a terminal state
And   does not treat the 202 cancel as guaranteeing all side effects rolled back

AC-ASYNC-06: Worker recovers after partial commit
Given a worker uploaded the artifact but has not committed terminal status
When  the worker crashes and the message is redelivered
Then  idempotency/reconciliation finds the already-created artifact
And   terminal status links cleanly to one business result
And   no incomplete or duplicate result is published
```

## 21. Scenario Exercises With Guided Solutions

### Scenario A — "Return 202 First, Then Enqueue in RAM"

The API returns `202` before writing to the queue; the service restarts right at that moment.

**Solution:** Acceptance is not durable. Write the operation/intent to transactional storage or a broker with durable acknowledgments before returning `202`; include publisher/worker recovery mechanisms. Test crashes right between steps.

### Scenario B — "202 Means the Report Is Ready"

The frontend sees `202` and immediately renders a download button even though the worker has not created the file.

**Solution:** `202` only means accepted. The client must retain the operation ID, poll `GET /operations/{id}` until `succeeded`, and then use `result.resourceUrl`. It can show queued/running/progress while waiting.

### Scenario C — "Failed Job Causes GET Status to Return 500"

The worker hits a source error and writes `failed`, yet the status endpoint returns HTTP `500` on every call.

**Solution:** Reading the operation still succeeded → `GET` returns `200` with `status=failed` and `error.code`. `500` is appropriate only when **reading the status resource itself** fails.

### Scenario D — "Retries Create Three Extra Reports"

A mobile app loses network after `202`, generating a new UUID on every `POST` retry.

**Solution:** Use a single **`Idempotency-Key` per logical export** with the same payload, preserving the key across retries. The server atomically claims it within the tenant/client/operation namespace and returns the same operation ID.

### Scenario E — "Total Progress Suddenly Increases"

Mid-export, expected total orders rise from 100,000 to 130,000; `percent` drops from 70 to 54.

**Solution:** Either lock a snapshot/dataset for monotonic progress, or mark `isEstimate` and allow adjustments. Do not treat a percentage decrease as an API bug if the profile permits estimates.

### Scenario F — "Closing the Tab Means Canceling the Job"

The frontend cancels the polling GET request and expects the backend to stop computing.

**Solution:** Stopping polling **is not canceling the background task**. Provide an authorized cancel endpoint and define safe checkpoints; clients can still look up the job after reopening the app.

### Scenario G — "Job Uploaded, Then Worker Died"

The worker uploads the CSV and then crashes before writing `status=succeeded`. The message is redelivered.

**Solution:** The new worker must reconcile the report/artifact by operation ID or business reference and then finalize status. Never create a second file if the system already committed the side effect.

### Scenario H — "Webhook Sent Successfully, So Delete Operation"

The provider emits a completed event and immediately deletes the operation, while the receiver was offline and missed the event.

**Solution:** Retain the operation resource per retention policy so consumers can query it, treating webhooks as supplemental notifications. Events need signatures, deduplication, and bounded retries.

### Scenario I — "Knowing the Operation ID Lets You Read the CSV"

A user in tenant B finds tenant A's `op_5001` in logs and calls `GET /operations/op_5001`.

**Solution:** This is an object-level authorization flaw. Verify caller/tenant/permissions when reading the operation and downloading the report; an unguessable ID does not replace authorization.

### Scenario J — "Cancel Accepted 20 ms Before Worker Finished"

The server returns `202` for cancel, yet the worker already committed the file before seeing the cancel signal.

**Solution:** A `202` cancel does not guarantee the job was cancelled. The terminal outcome can be `succeeded` if the commit occurred before the safe stop point. The contract must state race rules and irreversible side effects.

### Scenario K — "Polling Every 100 ms for Thousands of Jobs"

A dashboard opens 2,000 jobs and calls status 10 times per second for each.

**Solution:** That is 20,000 requests/second just to check progress. Use a polling floor, backoff/jitter, batch/list status APIs where appropriate, quotas, revalidatable caching, or supplemental push events; never let frontends poll unboundedly.

### Scenario L — "Status Succeeded Before File Is Readable"

The DB writes `succeeded` before the object storage upload finishes.

**Solution:** Ensure **the artifact is readable** before publishing terminal success, or clearly document consistency lag and recovery mechanisms. In the example profile, commit the result and verify availability before setting `succeeded`.

## 22. Design Checklist for `202` and Status Resources

1. **Need:** Is the task genuinely long-running or in need of queuing, or would synchronous processing be simpler?
2. **Acceptance meaning:** Only after what durable persistence event is `202` returned? How does it recover if the API process crashes?
3. **Request validation:** How are authn/authz, schema, quotas, and idempotency checked at ingress?
4. **Operation ID:** Who issues it, is it stable, opaque, and never used in place of permissions?
5. **Location/statusUrl:** Does it point to the right operation resource, and is the URI consistently published and used?
6. **Status GET:** Returns HTTP `200` with a snapshot even when the job failed, uses a public schema, and causes no side effects?
7. **State machine:** Do `queued`/`running`/`cancel_requested`/`succeeded`/`failed`/`cancelled` have clear meanings and transitions?
8. **Progress:** Are percent/unit/total/phase reliably measured, nullable, and marked as estimates where needed?
9. **Result:** Is the result URL published only after the artifact is committed and readable per permissions?
10. **Errors:** Are initiation errors distinct from subsequent job errors; are codes stable without leaking internals?
11. **Polling:** Are the floor, `Retry-After`, backoff/jitter, deadline, cancellation, and `429` published?
12. **Caching:** Are `no-store` or private revalidation/ETag chosen consistently with security?
13. **Idempotency:** Does the same key within caller/operation scope yield the same operation ID, and are body mismatches rejected?
14. **Concurrency:** Do unique claims, leases/fencing, and worker deduplication prevent duplicate jobs and results?
15. **Durability:** Do the operation store, outbox/broker, and artifacts recover from crashes and lost responses?
16. **Cancellation:** Are cancel requests distinct from cancel outcomes, and are races/rollbacks/checkpoints defined?
17. **Retention:** Are TTLs for keys, operations, reports, and audits clear, with `404`/`410` after expiry per policy?
18. **Security:** Are tenant permissions enforced for create/status/cancel/download, and are credentials and signed URLs protected?
19. **Webhooks:** Are events verified/deduplicated, with polling as a reconciliation path if webhooks are lost?
20. **Consistency:** What bounds are promised for status read-after-acceptance, terminal result visibility, and stale snapshots?
21. **Observability:** Are logs/audits/metrics tracked by operation ID, status, queue depth, duration, and failure rate without exposing secrets?
22. **Testing:** Do tests cover fault injection, lost responses, post-commit crashes, queue redelivery, abnormal progress, and cross-tenant access?

## Key Takeaways

**`202 Accepted` means the request has been accepted for processing per the contract, not that the business outcome is complete.** A long-running-task API also needs a **stable operation resource** so callers can inspect `queued/running/succeeded/failed/cancelled`, observe progress when available, read terminal errors, and reach the result resource once truly succeeded.

Reliable design does not stop at the status code: **acceptance must be durable enough to recover, `POST` retries need idempotency, polling must be bounded, workers must tolerate duplicate messages and crashes, cancellation must reflect real state, and results must be authorized and retained under clear policies**. Webhooks can reduce continuous polling, but do not replace a reconcilable source of status. Only when these commitments are documented in the API contract and tested against failure scenarios can consumers initiate, track, and recover long-running tasks without mistaking "accepted" for "done."
