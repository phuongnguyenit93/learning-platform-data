# Polling Progress with Intervals, Deadlines, and Final Results

An API may accept a request in a few hundred milliseconds yet need minutes to generate a report, import a file, process data, or sync with a partner. Keeping an HTTP connection open throughout risks client timeouts, gateway disconnects, users closing browsers, or mobile network drops. However, **an HTTP request ending does not mean the business task has completed**.

A common approach turns long-running work into a **task resource (job/task)**. The client submits a request, receives a tracking ID, and then **polls**: periodically calling a status API to learn whether the work is queued, running, completed, or failed. Upon completion, the client retrieves the result under a separate contract.

The hard part is not just writing a `while (status !== "completed")` loop. A reliable polling design must answer:

- **When to poll?** Is the wait fixed, increasing, jittered, or server-hinted?
- **Wait until when?** How does the client's wait deadline differ from the job's execution deadline?
- **When to stop?** What are the terminal states, including failures, cancellations, and partial completions?
- **When to fetch the result?** Could the result lag behind the status, and does it have a download expiration?
- **What if a poll fails?** Should `429`, `503`, network timeouts, and `401` be retried the same way?
- **Who may monitor?** Can a user read another tenant's job or download its file?
- **How to prevent polling storms?** Thousands of clients polling every second can overload the status API.

The lesson **"Polling Progress with Intervals, Deadlines, and Final Results"** belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module `INTEGRATION_API_FUNDAMENTALS`. It approaches polling as an **API communication contract**: request–response model, resource URIs, HTTP statuses, representations/schemas, errors, security, compatibility, reliability, and performance must be designed together.

Running scenario: a customer of `org_a` requests an order export report. The system must collect data, aggregate it, generate a file, and save the result. The client waits only a few seconds for **acceptance**, while the work may take several minutes.

After this lesson, you will be able to:

1. Design the job-acceptance endpoint, tracking endpoint, and result-download endpoint.
2. Define the state machine and separate non-terminal states from final outcomes.
3. Choose polling intervals, backoff, jitter, and server cadence hints.
4. Separate client wait budgets, job execution deadlines, and result retention.
5. Use `202`, `200`, `304`, `404`, `410`, `429`, and `503` with accurate semantics.
6. Handle network drops, retries, idempotency, task cancellation, and consistent results.
7. Test load, access control, terminal states, and edge cases.

## 1. What Is Polling and When Does It Fit?

**Polling** is when a client queries a resource's status at intervals, rather than the server proactively pushing every update to the client.

Example:

~~~text
T0     Client POSTs to create export job
T0+1s  Client GETs status → queued
T0+3s  Client GETs status → running
T0+6s  Client GETs status → running (progress 72%)
T0+9s  Client GETs status → succeeded
T0+9s  Client GETs result → downloads JSON/CSV file
~~~

Intervals between polls do not have to be uniform. A client may wait longer as a job stretches out, when the server asks to back off, or when an app enters background mode.

### When Polling Is a Reasonable Choice

- The work has variable completion times, typically longer than normal HTTP requests.
- Clients can safely re-call the API without holding an open connection.
- Status is durably persisted and retrievable by ID.
- Client count and polling frequency are controlled.
- Learning of status changes a few seconds later is acceptable.
- Clients cannot receive webhooks or need a fallback when push is unavailable.

### When Polling May Not Be Optimal

- Status changes every few milliseconds and ultra-low latency is required.
- Millions of clients poll so densely that status traffic outweighs processing load.
- Clients already maintain suitable streaming connections for near-real-time updates.
- The server can reliably push webhooks to a partner endpoint.
- Work finishes instantaneously: no need to build complex workflows just to return a synchronous result.

**Polling is a trade-off among data freshness, request volume, and operational complexity**, not a "free" solution for every task.

## 2. Three Resources to Distinguish: Request, Task, and Result

A minimal design:

~~~text
POST /v1/export-jobs
GET  /v1/export-jobs/{jobId}
GET  /v1/export-jobs/{jobId}/result
~~~

| Resource / Operation | Role | Semantics |
| --- | --- | --- |
| `POST /v1/export-jobs` | Task acceptance | Creates or records processing intent |
| `GET /v1/export-jobs/{jobId}` | Status observation | Reads progress snapshot at query time |
| `GET /v1/export-jobs/{jobId}/result` | Result retrieval | Available only per status, permissions, and retention |
| `POST /v1/export-jobs/{jobId}/cancellations` (optional) | Cancellation request | Not equivalent to instant cancellation |

Creating a separate `/result` endpoint is not **mandatory**: some APIs return small results inline inside the job representation. However, pick and publish one consistent model so clients do not guess result locations from ID strings.

### Distinguishing the Job From the Business Resource

If job `job_901` generates report `report_517`:

- Job ID identifies **the execution work**.
- Report ID identifies **the result resource**, which may outlive the job.
- A file download URL may simply be an **artifact access mechanism**, not identical to the report ID.
- A request/job may produce multiple artifacts or none if it fails.

A `succeeded` job may mean a report was generated. It does not automatically mean the downloadable file lives forever or that the client downloaded it successfully.

## 3. A Complete Polling Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant Q as Job Queue
    participant W as Worker
    participant S as Result Store
    C->>A: POST /v1/export-jobs
    A->>A: Auth + validate + persist job
    A->>Q: Enqueue job
    A-->>C: 202 Accepted + Location
    Q->>W: Dispatch work
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 + status=queued
    W->>W: Processing
    C->>A: GET status after wait interval
    A-->>C: 200 + status=running
    W->>S: Write artifact
    S-->>W: Confirm artifact ready
    W->>A: Write succeeded status
    C->>A: GET status
    A-->>C: 200 + status=succeeded + result URI
    C->>A: GET /v1/export-jobs/job_901/result
    A-->>C: 200 + file (if still valid)
~~~

This loop may cross gateways/CDNs, networks, and multiple services, but **every status GET is read-only** and must never accidentally trigger more work.

### Invariants to Maintain

1. The job is durably recorded before the API confirms acceptance.
2. The client receives a valid status URI it has permission to access.
3. Polling itself does not re-execute the job's side effects.
4. Terminal states do not arbitrarily revert to running states.
5. `succeeded` is published only when the contracted result is actually ready.
6. If results have a TTL, URIs and deadlines must be strictly enforced.
7. Client timeouts do not automatically cancel the job unless specified by the contract.

## 4. `202 Accepted`: Accepting for Processing Is Not Completion

Illustrative request:

~~~http
POST /v1/export-jobs HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-token>
Content-Type: application/json
Idempotency-Key: export-orders-7821

{
  "reportType": "orders",
  "filters": {
    "createdFrom": "2026-11-01",
    "createdTo": "2026-11-27"
  },
  "format": "csv"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job_901",
  "type": "orders-export",
  "status": "queued",
  "createdAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/export-jobs/job_901"
  }
}
~~~

Meaning:

- `202` states the request **was accepted for processing**; processing may not have started or succeeded yet.
- The `Location` header indicates the tracking resource URI per **this API's convention**; HTTP does not mandate `Location` on every `202`.
- `Cache-Control: no-store` is used here to avoid storing responses with sensitive data; caching choices depend on protection requirements.
- `Idempotency-Key` is an application contract preventing duplicate job creation when `POST` is retried.

### Is `201 Created` Wrong?

Not necessarily. If the response means **a job resource was successfully created**, `201 Created` with `Location` can also be appropriate. Whether choosing `201` or `202`, **creating the job and completing the business work are two separate events**.

Never return `200 OK` + `{"done": true}` right after merely enqueuing work without proof of completion.

## 5. Designing the Task Status Representation

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <redacted-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "job_901-v4"

{
  "id": "job_901",
  "status": "running",
  "createdAt": "2026-11-27T08:00:00Z",
  "startedAt": "2026-11-27T08:00:02Z",
  "updatedAt": "2026-11-27T08:00:10Z",
  "progress": {
    "phase": "aggregating",
    "completedUnits": 640,
    "totalUnits": 1000,
    "unit": "records"
  },
  "links": {
    "self": "/v1/export-jobs/job_901"
  }
}
~~~

Status data should tell the client what to do next, without exposing internals such as worker hostnames, stack traces, secret table names, SQL queries, or unauthorized personal data.

| Field | Meaning | Watch Out For |
| --- | --- | --- |
| `id` | Job ID | Do not use as a credential |
| `status` | Public status | Standardized list of values |
| `createdAt` | Job creation timestamp | Clear ISO 8601/timezone |
| `startedAt` | When worker started | May be absent or `null` |
| `updatedAt` | When representation updated | Do not assume the job just made progress |
| `progress` | Measurable progress | Percentage may be unknown |
| `links.self` | Tracking URI | Requires authorization on access |
| `result` | Result metadata | Present only in appropriate states |
| `failure` | Terminal job error | Stable code, no leaked data |
| `expiresAt` | Resource/job/result deadline | Must state which limit it applies to |

### HTTP Status of GET Differs From Task Status

When `GET` reads a representation successfully:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"job_901","status":"failed"}
~~~

**`200` is the success of reading**, whereas `failed` is the terminal outcome of the workflow. Do not return `500` every time someone reads a failed job; doing so makes it hard for clients to learn which job failed and why.

## 6. State Machine: Non-Terminal, Terminal, and Expired

A public model:

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> retrying: Dependency transient error
    retrying --> running
    queued --> cancellation_requested
    running --> cancellation_requested
    cancellation_requested --> cancelled: Cancellation confirmed
    cancellation_requested --> succeeded: Work committed before cancel
    running --> succeeded
    running --> failed
    retrying --> failed
    running --> timed_out: Job deadline expired
    queued --> timed_out: Waited past policy limit
    succeeded --> result_expired: Result exceeded TTL
~~~

This is an **illustrative model**, not a standard HTTP state set. A service may maintain more internal states while publishing only a stable client-facing subset.

| Status | Terminal for Execution? | What Should the Client Do? |
| --- | --- | --- |
| `queued` | No | Wait, keep polling on schedule |
| `running` | No | Track progress, poll again |
| `retrying` | No | Wait per hint; avoid retrying job creation |
| `cancellation_requested` | No | Wait for cancellation/commit outcome |
| `succeeded` | Yes | Fetch result or confirm operation completion |
| `failed` | Yes | Read failure code, decide whether to retry **with a new job** if appropriate |
| `cancelled` | Yes | Report cancelled per contract semantics |
| `timed_out` | Yes | Job did not finish before deadline; reconcile side effects if needed |
| `result_expired` | Yes for availability | Cannot download old artifact; may need to request a new one |

**Terminal for execution** and **expired for artifact** should be distinguished. A `succeeded` job can remain a business success even after its output file expires.

### State Set Must Have Explicit Stopping Rules

Define the sets:

~~~text
NON_TERMINAL = {queued, running, retrying, cancellation_requested}
TERMINAL    = {succeeded, failed, cancelled, timed_out}
~~~

If a client stops only when `status == succeeded`, it can poll **infinitely** after `failed` or `cancelled`. Stopping conditions must cover all terminal states plus the client's own deadline.

## 7. Terminal Status Does Not Mean the Result Is Already Downloadable

A `succeeded` export might produce a file in object storage; clients need to know:

- Has the file finished writing and is it consistent?
- Does the file have its own URI?
- What format and schema is the file in?
- How long can the file be downloaded?
- Does downloading require a token or URL-signing mechanism?
- Can the file be deleted early for policy reasons?
- If a download fails midway, are `Range`/resume requests supported?

Example completed state:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache

{
  "id": "job_901",
  "status": "succeeded",
  "completedAt": "2026-11-27T08:02:10Z",
  "result": {
    "format": "csv",
    "schemaVersion": "1.0",
    "mediaType": "text/csv",
    "availableUntil": "2026-11-30T08:02:10Z",
    "href": "/v1/export-jobs/job_901/result"
  }
}
~~~

**Job terminal outcome** and **artifact availability** are two independently verifiable conditions. If a handler marks `succeeded` before the object store confirms the write finished, clients can hit `404` downloading the file even though the job claims to be done.

## 8. Progress Does Not Always Have a Reliable Percentage

A job can be broken down into:

~~~text
validate input → scan source → aggregate → encode CSV → upload → finalize
~~~

Early on, the system may not know how many records will be scanned. Some stages vary wildly in execution time. Thus, never assign an arbitrary percentage like "50%" just because 3 of 6 phases finished.

### Ways to Represent Progress

| Type | Example | When to Use |
| --- | --- | --- |
| Phase-only | `phase: "generating_file"` | Work volume cannot be estimated |
| Units | 640/1000 records | Stable total units are known |
| Percentage | `percent: 64` | Reliable measurement definition exists |
| Indeterminate | `mode: "indeterminate"` | Total work volume unknown |
| ETA range | "about 30–90 seconds" | Model exists and uncertainty is stated |
| Timestamp | `lastProgressAt` | Detecting stalled jobs |

Example when total is unknown:

~~~json
{
  "status": "running",
  "progress": {
    "phase": "discovering-data",
    "mode": "indeterminate",
    "completedUnits": 1240,
    "totalUnits": null
  }
}
~~~

### Avoid False Promises From % and ETAs

- `percent=100` should appear only when **completion criteria are met**, or clarify 100% of which phase.
- `totalUnits` can change as new data is discovered; publish the semantics.
- A job can revisit a phase due to retries; never promise % strictly increases unless guaranteed.
- ETA is only a forecast, distinct from the **job deadline**.
- Overly frequent progress updates can overload the database/status API; no need to write a row for every single item.

## 9. Choosing Polling Intervals: Trading Off Latency and Traffic

If a client polls every 1 second, it sees progress updates faster than polling every 10 seconds, at the cost of far more GETs.

A simple estimate for evenly spaced polling clients:

~~~text
Status requests per second ≈ active polling clients / interval (seconds)

500 clients / 1 second   ≈ 500 GET/s
500 clients / 5 seconds  ≈ 100 GET/s
500 clients / 10 seconds ≈  50 GET/s
~~~

This estimate assumes continuously active, uniformly distributed clients; real traffic can spike when clients synchronize schedules.

### Questions Before Choosing an Interval

1. How fast do users actually need to see updates?
2. How long do jobs typically run and how often do their states change?
3. How many concurrent clients are there?
4. Is the status endpoint expensive, querying many tables or partners?
5. Are clients on mobile, weak networks, or browsers that can sleep?
6. Are rate limits and SLOs published?
7. Can conditional GET or push reduce costs?

**A polling interval is not a random number.** For multi-minute tasks, polling every 100 ms rarely brings proportionate value.

## 10. Fixed Interval, Adaptive Interval, and Exponential Backoff

Three common strategies:

| Strategy | How It Works | Trade-Off |
| --- | --- | --- |
| Fixed | Ask every 3 seconds | Simple, relatively predictable load |
| Adaptive | Start at 1 second, then step up to 3–5 seconds | Fast initial feedback, lower later load |
| Exponential backoff | After polls with unchanged status, wait grows exponentially | Fewer requests on long jobs; needs a cap |

Illustrative adaptive schedule:

~~~text
Poll #1 after 1 s
Poll #2 after 2 s
Poll #3 after 3 s
Poll #4 after 5 s
Subsequent polls: max 10 s, unless server advises otherwise
~~~

You do not always have to use exponential backoff for **an unchanged status**. If a user-facing SLO demands quick completion detection, stretching intervals to 1 minute introduces unwanted UX lag. Cap according to requirements.

### Separating Unchanged-Status Backoff From Error Backoff

- Job `running` and incomplete: poll **on the status schedule**.
- HTTP `429`: slow down per **rate limit policy**.
- HTTP `503`: perform bounded retries per **service availability**.
- `401` error: may require refreshing credentials/re-signing in, not just increasing intervals.
- HTTP `403` or job not owned by caller: generally **stop**, do not retry forever.

Using the exact same backoff loop for every case causes clients to misbehave.

## 11. Jitter Prevents Clients From Polling Simultaneously

If 10,000 clients create jobs at the top of every hour and all wait exactly 5 seconds, the server can suffer a **thundering herd**: thousands of GETs hitting at once.

The fix is adding **jitter**, introducing small random variation around the target wait:

~~~text
Base interval = 5.0 s
Illustrative jitter ±20%
Actual wait between 4.0–6.0 s
~~~

When the server gives an **earliest retry time** or mandatory floor, jitter must not make the client send earlier than that bound. Apply upward-only jitter when respecting `Retry-After`.

### Example Interval Calculation

~~~text
poll_interval = min(max_interval, computed_interval)
wait = poll_interval * random_factor_within_policy
wait = max(wait, server_minimum_wait_if_any)
wait = min(wait, remaining_client_wait_budget)  // decide to stop if too little left
~~~

This is **design pseudocode**, not a standard algorithm. What matters is a **lower bound** against hammering, an **upper bound** protecting UX, and anti-synchronization.

## 12. How Does the Server Advise the Next Poll?

The server can include **application metadata** in the status representation:

~~~json
{
  "id": "job_901",
  "status": "running",
  "polling": {
    "minimumIntervalMs": 2000,
    "suggestedIntervalMs": 5000
  }
}
~~~

These are **API-specific** field names, not an HTTP standard. The advantage is expressing the contract explicitly without overloading HTTP headers with custom meanings.

### `Retry-After`: Using It in Context

`Retry-After` has important HTTP semantics in cases such as `503 Service Unavailable`, `3xx`, and may accompany `429 Too Many Requests` per relevant specifications.

Some APIs also use `Retry-After` in `202` responses to suggest when to poll next, but that should be **explicitly documented as an application convention**: never claim all HTTP clients automatically interpret a `202` with `Retry-After` as a mandatory polling schedule.

Example when rate-limited:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/poll-rate-limited",
  "title": "Polling status too frequently",
  "status": 429
}
~~~

Clients must wait at least the indicated duration (where applicable) plus suitable jitter, while respecting the **client's own total deadline**.

### Do Not Let Clients Set Arbitrary Fast Cadences

If the server publishes `minimumIntervalMs=2000` yet a client still polls 10 times/second, the server can enforce rate limiting. Meanwhile, `suggestedIntervalMs` in a `200` response is contracted guidance, not a substitute for an enforced rate limiter.

## 13. Polling Must Not Do Heavy Work on Every GET

An ideal status endpoint reads a small maintained snapshot:

~~~text
jobId
owner/tenant
status
progress summary
updatedAt/version
result metadata (if any)
failure code (if any)
~~~

If every `GET /jobs/{id}`:

- Recounts millions of rows in a data warehouse;
- Calls a dozen dependent services to "measure progress";
- Downloads export content to verify the file still exists;
- Re-runs the job if no result is seen yet;

then 100 GET/s can create heavier load than the original job.

### Separating Worker Writes and Status Reads

~~~mermaid
flowchart LR
    W["Worker"] --> S[("Job status store")]
    C["Clients polling"] --> A["Status API"]
    A --> S
    W --> R[("Result store")]
    A -.->|"Return URI only when ready"| R
~~~

A separate database is not mandatory, but **status representations must be cheap and reliable** to read frequently.

Updating progress every 10 ms can cause database write amplification. Pick an appropriate update cadence rather than conflating item-processing frequency with UI progress display frequency.

## 14. Conditional GET and ETag Reduce Transferred Data

A client can retain the entity tag from the previous GET:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <redacted-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
ETag: "job_901-v4"
Cache-Control: private, no-cache
Content-Type: application/json

{
  "id": "job_901",
  "status": "running",
  "progress": {"phase":"aggregating","completedUnits":640}
}
~~~

Next poll:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <redacted-token>
If-None-Match: "job_901-v4"
~~~

If the representation has not changed:

~~~http
HTTP/1.1 304 Not Modified
ETag: "job_901-v4"
Cache-Control: private, no-cache
~~~

`304` **has no response body**. The client keeps using its cached representation and polling schedule. If changed, the server returns `200` with the new body and new ETag.

### What `304` Saves and Does Not Save

- Saves body bytes, JSON parsing, and some transmission cost.
- Does not eliminate the HTTP request, authentication, authorization, or version lookup.
- Does not magically make a status endpoint cheap if the server still runs heavy queries/aggregations before comparing ETags.
- Must not return `304` based on a global ETag lacking tenant/representation isolation.

### `no-cache` Does Not Mean `no-store`

- `Cache-Control: private, no-cache` allows a private cache to store the representation **but requires revalidation before reuse** per HTTP semantics.
- `Cache-Control: no-store` instructs compliant caches not to store the response; suitable when sensitive data must not be persisted. In that case, conditional caching/revalidation benefits may not apply normally.

Choose policies based on data, security, and clients; **never enable shared caching for job statuses containing user info just to cut QPS**.

## 15. Last-Modified, ETag, and Progress Versions

Besides ETag, HTTP offers `Last-Modified`/`If-Modified-Since`, but one-second timestamp granularity may be too coarse if a job transitions multiple times within a second. For fast progress updates, a **stable version/ETag** is usually easier to express.

Example internal metadata:

~~~json
{
  "id": "job_901",
  "status": "running",
  "version": 14,
  "updatedAt": "2026-11-27T08:00:20Z"
}
~~~

The server can build a corresponding ETag `"job_901-v14"` per policy, ensuring the ETag reflects the representation, including any permission/schema variants that change content.

### Risk of Returning Stale Status Due to Eventual Consistency

If workers update a primary DB while the status API reads a lagging replica:

~~~text
Poll 1: running 70%
Poll 2: succeeded
Poll 3: running 70% (replica lag / different route)
~~~

The client can see state "go backward." Design the system so **terminal states are never overwritten back to non-terminal**, and consider read consistency or versions so clients do not accept older versions than already observed.

System-wide linearizable reads are not always needed, but you must know **what consistency the contract promises** and test behavior under replica lag.

## 16. Distinguishing Three Types of Deadlines

When someone says "5-minute job timeout," ask:

| Deadline | What Does It Measure? | Expiration Leads To |
| --- | --- | --- |
| **Client polling deadline** | Total time one UI/SDK session will wait tracking | Client **stops polling** and reports outcome unknown |
| **Job execution deadline** | Time allowed for queue, worker/retries/business completion | Job may move to `timed_out` or error handling |
| **Result availability TTL** | Window during which the artifact may be downloaded | Link/file expires, not that the job failed |

Example:

~~~text
Interactive client wait:    30 seconds
Job completion deadline:    10 minutes
Result downloadable for:    48 hours after ready
~~~

When the 30-second client wait expires:

- **Do not mark the job `failed`.**
- Display "still processing" and save the job URI to return later.
- Another background process or UI can continue tracking if authorized.
- The server continues respecting the job deadline unless the contract dictates stopping.

When the job deadline expires, apply business timeout status/reconciliation. When the result TTL expires, the job can remain `succeeded` even though the artifact is no longer downloadable.

## 17. Deadlines Should Use Clear Clocks and Meanings

Typical milestones:

~~~json
{
  "createdAt": "2026-11-27T08:00:00Z",
  "startedAt": "2026-11-27T08:00:02Z",
  "jobDeadlineAt": "2026-11-27T08:10:00Z",
  "completedAt": null,
  "resultAvailableUntil": null
}
~~~

Clarify:

- Is `jobDeadlineAt` measured from enqueue time or start time?
- Does queue wait count toward the deadline?
- Server-generated UTC timestamps, not client-declared local times.
- If a job spans multiple workers/retries, is the deadline propagated rather than reset?
- Does "expired" mean all downstream calls were truly stopped, or merely that the orchestrator stopped waiting?
- If an external side effect completes late, how are terminal status and reconciliation handled?

In SDKs, use **monotonic elapsed time** for client wait budgets; do not rely solely on wall-clock adjustments. For absolute deadlines across machines, account for clock skew or use protocol propagation with clear semantics.

## 18. Do Not Confuse "No New Progress" With "Job Died"

A job may legitimately spend several minutes encrypting a large file or waiting on a partner. Seeing `progress.percent` unchanged across three polls does not warrant concluding it failed.

Distinguish:

- **No status change:** representation unchanged, yet worker may still be running.
- **No heartbeat:** no liveness signal from the worker within the expected window.
- **Worker lease expired:** orchestrator has reason to suspect the worker no longer owns the job.
- **Job deadline exceeded:** the configured deadline has actually arrived.
- **Terminal failure:** the job engine confirmed it cannot proceed under policy.

Clients should not infer worker leases from unpublished internal fields. The server is responsible for **consolidating liveness, retries, and execution limits** into a reliable public status.

### ETA Is Not an SLA

~~~json
{
  "progress": {
    "phase": "building-file",
    "estimatedCompletionAt": "2026-11-27T08:05:00Z"
  }
}
~~~

This is an **estimate** and subject to change; never treat it as a hard commitment. If ETAs matter to UX, describe confidence levels, ranges, or update rules.

## 19. When a Job Ends in Failure, Polling Must Stop

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "failed",
  "completedAt": "2026-11-27T08:03:00Z",
  "failure": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "Unable to complete report within the current deadline.",
    "retryable": true
  }
}
~~~

`retryable` is an **application-policy hint**; it does not prove the client may safely resend right away or that no side effects occurred. Explain:

- Is retrying **the same job** supported, or must a new job be created?
- Does a new job reuse the old filter/scope and idempotency key?
- Has the worker already exhausted internal retry budgets for transient errors?
- Can partially processed data be reconciled?
- Which error codes are stable for integration without depending on localized messages?

Never let clients keep polling `failed` indefinitely just because `result.href` is absent.

## 20. Temporary Failure on GET Differs From Job Failure

Two scenarios:

**A. Status GET encounters a communication error:**

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/status-service-overloaded",
  "title": "Unable to read status right now",
  "status": 503
}
~~~

**B. GET successfully reads a failed job:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "failed",
  "failure": {"code":"DATA_VALIDATION_FAILED"}
}
~~~

Scenario A can **retry GET** after waiting; scenario B must **stop polling the job** and handle the failure per contract. Never turn every `503` into `status=failed`, as the client has no idea what the actual job is doing.

### `504` When Polling GET

If a gateway times out during a status GET, that single read failed to receive a result. The job may still be running, completed, or failed. The client may retry **GET** per its budget and rate policy, never recreating the job due to a `504` poll.

## 21. Handling `401`, `403`, `404`, and Job Existence Information

| Result | Possible Meaning | Typically Appropriate Reaction |
| --- | --- | --- |
| `401 Unauthorized` | Credentials missing/expired/invalid | Refresh/sign in via authorized flow, bounded retry |
| `403 Forbidden` | Caller lacks permission for job/result | Stop, report authorization issue; do not hammer retries |
| `404 Not Found` | Job does not exist or is masked | Stop or reconcile per contract, avoid guessing |
| `410 Gone` | Resource/result once existed, now gone, and server permits disclosure | Stop downloading/polling expired resource |
| `429 Too Many Requests` | Polling too frequently | Slow down, inspect `Retry-After` |
| `503 Service Unavailable` | Status API temporarily errored | Back off, preserve client deadline |
| `304 Not Modified` | Representation unchanged per precondition | Reuse valid cached data, keep schedule |

**Never use `404` vs. `403`/`410` to confirm to an unauthorized caller that someone else's job existed**, and never return `410` with sensitive metadata when the caller lacks permission.

Clients need clear stopping policies. Never retry `403` every 100 ms hoping permissions magically appear.

## 22. TTL and Protecting Artifacts After Job Success

Once an export produces a CSV file, that file is **a copy of potentially sensitive data**. Enforce dedicated retention and access controls.

~~~mermaid
flowchart LR
    A["Job succeeded"] --> B["Artifact available"]
    B --> C["Client download"]
    B --> D["TTL elapsed"]
    C --> D
    D --> E["Artifact deleted / link invalid"]
~~~

A valid result GET:

~~~http
GET /v1/export-jobs/job_901/result HTTP/1.1
Authorization: Bearer <redacted-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-export.csv"
Cache-Control: no-store

orderId,status,totalAmountMinor
ord_517,confirmed,350000
~~~

When an artifact expires, the server **may** return `410 Gone` if it wants to disclose expiration to an authorized caller; or `404` when masking is needed. Publish the policy and never return contradictory statuses between the job and result endpoints.

### A Signed URL Is Not Perpetual Authorization

If the result is a signed URL, it usually acts as a **bearer capability** during its lifetime: anyone holding the URL can download unless further controls exist. Therefore:

- Use HTTPS and appropriate TTLs.
- Never log full URLs containing tokens/signatures.
- Never place URLs on untrusted pages or referrers.
- Verify exact object/tenant and permissions before issuing the URL.
- Actually delete the artifact after TTL, rather than merely letting the URL expire.
- Recognize that files already downloaded to client devices sit outside server control.

## 23. Task Cancellation and Its Interaction With Polling

An endpoint can support:

~~~http
POST /v1/export-jobs/job_901/cancellations HTTP/1.1
Authorization: Bearer <redacted-token>
Content-Type: application/json

{"reason":"user-requested"}
~~~

The server authenticates the caller, checks whether the job supports cancellation, and records the intent. Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json

{
  "id": "job_901",
  "status": "cancellation_requested"
}
~~~

`202` only means **the cancellation request was accepted for processing**; it does not prove the job stopped. A worker may have committed right before receiving cancellation, leaving the final job status `succeeded` per policy.

### The Cancellation–Completion Race

~~~text
T0 Client sees running
T1 Worker finishes and writes succeeded
T2 Client sends cancel from stale screen
T3 Server sees job already terminal
~~~

The server can return an idempotent "already terminal" response or `409 Conflict` per contract. Never use cancellation to **undo already-completed side effects** unless a dedicated compensating workflow exists.

A client stopping polling when the user closes a tab **does not automatically send cancel**, unless the product intentionally defines it that way. Distinguish "stopping observation" from "requesting business cancellation."

## 24. Job-Creation POST Times Out: Preventing Duplicates

Suppose:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Export API
    participant D as Job DB
    C->>G: POST export + Idempotency-Key K
    G->>A: Forward request
    A->>D: Write job_901 and commit
    D-->>A: Write succeeded
    Note over G: Gateway upstream timeout
    G-->>C: 504 Gateway Timeout
    C->>G: Retry POST with same K and payload
    G->>A: Forward request
    A-->>G: Return job_901 per idempotency contract
    G-->>C: Existing tracking URI
~~~

If the client uses a fresh key on every retry, it can create two export jobs for the same data, adding load and generating extra sensitive artifacts.

The idempotency contract must define:

- Key scope by user/client/tenant/operation.
- Which job is returned for the same key and payload.
- How the same key with a different payload is handled.
- Key TTL relative to job lifecycle and retries.
- Guarantees for two concurrent requests with the same key.
- Whether clients have a lookup API after timeouts.
- How a new job can be created after a `failed` job.

**Polling GET reads status; it does not prevent duplicate POSTs if job creation is not idempotent.**

## 25. Isolating Access Control for Status, Progress, and Results

The URI `/jobs/job_901` is not a credential. An unguessable ID does not replace object-level authorization.

A job is typically associated with:

~~~json
{
  "id": "job_901",
  "ownerUserId": "usr_17",
  "tenantId": "org_a",
  "status": "running"
}
~~~

These fields describe **internal** data; public responses do not necessarily expose owner/tenant. Every GET status/result/cancel request must verify:

1. Are the credentials valid for this API?
2. Is the principal active and valid within the relevant tenant?
3. Does the principal have a relationship/permission for this job?
4. Is the principal allowed to view progress, failure details, and results for this data class?
5. Are permissions still valid at file-download time?

### Avoiding Data Leaks Through Status

Even knowing "customer X's job finished," the report name, or processed record count can be sensitive. Never let `org_a` query `org_b`'s IDs and observe status/error differences that leak their work.

If job listings support pagination, **filter by permissions before sorting, counting, or paging**. Cursors, `totalCount`, and ETags must also stay within the authorized scope.

### Permissions Revoked While a Job Is Running

A user may validly create an export and have permissions revoked before downloading. The contract must specify at which checkpoints permissions are enforced: enqueue, execution, and download. Never assume permission at job creation grants perpetual data download access.

## 26. Clients Must Track Deadlines With a Monotonic Clock

Polling loops wait repeatedly, hit errors, and pause. To avoid running forever, clients should enforce an **overall deadline**.

Educational Python example:

~~~python
from time import monotonic, sleep
from random import uniform

TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}

class PollWaitExpired(Exception):
    pass

def poll_job(fetch_status, *, max_wait_seconds=30.0):
    """fetch_status() must perform an authenticated GET with its own timeout
    and return the status dict after handling HTTP 200/304 appropriately.
    Illustrative code omits actual HTTP execution.
    """
    deadline = monotonic() + max_wait_seconds
    interval = 1.0

    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise PollWaitExpired("Client stopped waiting; job may continue.")

        # fetch_status must bound the HTTP attempt within remaining.
        job = fetch_status(min(remaining, 5.0))
        state = job["status"]

        if state in TERMINAL:
            return job

        # Capped backoff; jitter scales wait time proportionally.
        interval = min(10.0, interval * 1.5)
        suggested = job.get("polling", {}).get("suggestedIntervalMs")
        if suggested is not None:
            interval = max(interval, float(suggested) / 1000.0)

        wait_seconds = interval * uniform(1.0, 1.2)
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise PollWaitExpired("Client wait budget exhausted.")

        sleep(min(wait_seconds, remaining))
~~~

**Important limitation:** This code **simulates policy**, not a production HTTP client. In production, `fetch_status` must handle authentication, `304`, `429`, `503`, network errors, abort/cancellation, retry budgets, and server headers rather than returning a dict regardless of status. Furthermore, `sleep` blocks synchronously; in web apps, use non-blocking event-loop waiting.

### Do Not Return `failed` When the Client's Own Wait Times Out

`PollWaitExpired` only means **the client stopped watching**; the job may still be `running` or already `succeeded` on the server. The UI should save the job URI so users can return and check, never asserting the job errored.

## 27. Handling Polling in Browsers and Mobile Apps

Real-world apps must account for:

- Hidden tabs or backgrounded apps: browsers and mobile OSes may throttle timers.
- Dropped networks and Wi-Fi/cellular handoffs: GETs can lose connectivity.
- Tokens expiring while the job is still running.
- UI components unmounting: cancel the polling loop to avoid updating state after unmount.
- Users clicking "Retry": avoid accidentally creating a duplicate job for the same intent.
- Switching accounts: never reuse cached job state from the previous user.
- Device sleep and wake: recompute the client deadline.
- Multiple tabs watching the same job: share state or deduplicate polls if architecture permits.

### A Simple UI Principle

Distinguish clearly:

~~~text
Job is processing
Client is connecting to check
Client temporarily lost connection
Job succeeded
Job failed
Result expired
~~~

"Cannot connect to check progress" differs from "task failed." Confusing these two causes users to click create repeatedly.

## 28. Polling Faster Does Not Automatically Improve UX

Suppose a job runs for 5 minutes. Polling every 0.2 seconds generates ~1,500 calls from **a single client**, even though status updates only every few seconds. Each additional client multiplies unnecessary load.

Prioritize:

1. Show the job ID, task type, and start time immediately.
2. Show grounded phases/progress without fabricating percentages.
3. Let users navigate to other tasks and return later.
4. State expected completion via **conditional estimates**.
5. Clearly display failures, cancellations, expirations, and next actions.
6. Throttle polling in background tabs or off-screen views.
7. Fetch the result only when ready and authorized, avoiding rapid-fire calls to the result endpoint.

Once the task reaches `succeeded`, stop polling status; then download the result once or on user demand.

## 29. How Polling, Long Polling, SSE, and Webhooks Differ

| Model | Update Mechanism | Advantages | Considerations |
| --- | --- | --- | --- |
| **Short polling** | Client periodic GETs | Easy to implement, passes common proxies | Extra GETs, poll-interval latency |
| **Long polling** | Server holds GET until change or timeout | Fewer empty polls, faster updates | Connection management, timeouts, load balancers |
| **SSE** | Server pushes events over HTTP stream | Good for live UI progress updates | Reconnects, event IDs, proxy buffering |
| **WebSocket** | Long-lived bidirectional connection | Real-time interaction | Connection state, scaling, auth renewal |
| **Webhook** | Server calls partner callback | No constant client polling | Signing/auth, retries, event ordering, public endpoint |

### Long Polling Does Not Mean "Hold Connection Forever"

A long poll:

~~~text
GET /jobs/{id}/events?after=version14
→ Server holds up to 20 s
→ Returns immediately on change, or empty at wait timeout
→ Client issues next GET per policy
~~~

The server still needs connection limits, cancellation on caller disconnect, and separation between **holding one long-poll connection** and **the overall workflow deadline**. Gateway upstream timeouts must allow long polls to work cleanly without hanging forever.

### Webhooks Can Complement Polling

The server sends an "export job succeeded" webhook; the client verifies the event and then uses a status GET to read the **current source of truth**. If the webhook is delayed, duplicated, or lost, the client still has fallback polling. Ensure idempotent webhook handlers, signatures/credentials, and notification rules.

Never assume webhooks guarantee exactly-once or in-order delivery unless the contract and infrastructure explicitly provide special mechanisms.

## 30. When to Combine Webhooks With Polling

A B2B design:

~~~mermaid
sequenceDiagram
    participant P as Partner
    participant A as Export API
    participant W as Worker
    P->>A: POST export job
    A-->>P: 202 + jobId
    W->>W: Execute
    A-->>P: Webhook job.succeeded (signed)
    P->>P: Verify signature and event ID
    P->>A: GET /jobs/{id}
    A-->>P: 200 + succeeded + result
~~~

If no webhook arrives within an SLA window, the partner can **poll at a moderate interval** to reconcile. Webhooks act as **notification signals**, while status GET acts as the **source of truth** for the job and result.

When combining both, ensure:

- Two independent workflows do not accidentally create duplicate jobs.
- Webhooks have event IDs and retry/replay handling.
- GET enforces principal/tenant authorization.
- Terminal states are stable, avoiding webhook `succeeded` while GET reverts to `running` due to replica lag.
- Clients never treat an unverified webhook as proof granting file download access.

## 31. Compatibility When Changing Statuses or Wait Cadences

An API may keep the same URI yet change:

- Adding `retrying` to the status set.
- Renaming `completed` to `succeeded`.
- Moving `result` from inline to a URI.
- Shortening export file TTL.
- Adding a minimum polling interval.
- Changing `404` to `410` for expired jobs.
- Adding conditional GET / ETag.
- Changing `percent` from record-based to byte-based.

These changes can break older clients even when the HTTP schema looks similar.

### Designing Evolvable Clients and Contracts

- Define the list of terminal statuses; do not check against a single success value only.
- Do not arbitrarily rename statuses or alter their meanings.
- If adding new non-terminal statuses, define backward-compatibility rules.
- Optional metadata must have safe fallbacks if older clients ignore it.
- Version result schemas when representations change.
- Keep error/status behavior aligned with HTTP semantics.
- Test old SDKs before rolling out changes.

When encountering an unknown status, never default to `succeeded`. Handle it as an **unknown state**, stop with an actionable error, or continue within the deadline per published policy.

## 32. OpenAPI Contract for Job Status and Results

OpenAPI can describe the three endpoints, response statuses, and client schemas. The OpenAPI 3.0.3 excerpt below focuses on the polling flow:

~~~yaml
openapi: 3.0.3
info:
  title: Export Jobs Integration API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ExportJob:
      type: object
      required: [id, status, createdAt]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [queued, running, retrying, succeeded, failed, cancelled, timed_out]
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
        progress:
          type: object
          properties:
            phase:
              type: string
            completedUnits:
              type: integer
              minimum: 0
            totalUnits:
              type: integer
              nullable: true
              minimum: 0
        polling:
          type: object
          properties:
            minimumIntervalMs:
              type: integer
              minimum: 1000
            suggestedIntervalMs:
              type: integer
              minimum: 1000
        result:
          type: object
          properties:
            href:
              type: string
            mediaType:
              type: string
            availableUntil:
              type: string
              format: date-time
        failure:
          type: object
          properties:
            code:
              type: string
            message:
              type: string

paths:
  /v1/export-jobs:
    post:
      summary: Request creation of a data export report
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, format]
              properties:
                reportType:
                  type: string
                format:
                  type: string
                  enum: [csv, json]
      responses:
        '202':
          description: Work accepted, completion not yet guaranteed
          headers:
            Location:
              description: URI to check job status
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExportJob'
        '401':
          description: Not validly authenticated
        '403':
          description: Not authorized to request this report type
        '429':
          description: Rate limit exceeded

  /v1/export-jobs/{jobId}:
    get:
      summary: Read job status without restarting work
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: jobId
          required: true
          schema:
            type: string
        - in: header
          name: If-None-Match
          required: false
          schema:
            type: string
      responses:
        '200':
          description: Current status, even if workflow failed
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExportJob'
        '304':
          description: Representation unchanged per ETag
        '401':
          description: Not validly authenticated
        '403':
          description: Not authorized to read job
        '404':
          description: Job does not exist or is masked
        '429':
          description: Polling too frequently
        '503':
          description: Status API temporarily unavailable

  /v1/export-jobs/{jobId}/result:
    get:
      summary: Download result when job succeeded and artifact is valid
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: jobId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: File content in export format
          content:
            text/csv:
              schema:
                type: string
            application/json:
              schema:
                type: object
        '403':
          description: Not authorized to download
        '404':
          description: Result not yet present or masked
        '409':
          description: Job not yet in a state with a result
        '410':
          description: Artifact previously available but expired
~~~

This excerpt is **insufficient for production**: add full filter details, result file versioning, full Problem Details, realistic response headers, security scopes, quotas, size limits, cancellation behavior, and idempotency. Nor does it configure workers, timeouts, or ETags automatically.

### What OpenAPI Cannot Fully Express

- Which statuses are terminal and state transition conditions.
- Minimum/maximum polling waits, jitter, and backoff.
- Client wait deadlines vs. job deadlines and artifact TTLs.
- Consistency level when reading jobs across replicas.
- Reconciliation rules when job-creation POST times out after commit.
- Where authorization is checked and job existence-masking policies.
- When GET result may return a `303` redirect and how credentials must be protected.

These requirements belong in the **behavioral contract** accompanying OpenAPI, tested via public endpoints.

## 33. Optimizing Polling Systems at Scale

Suppose 20,000 clients concurrently monitor 3-minute tasks. If all poll every 1 second, the status API takes immense load even if workers update progress only once every 10 seconds.

Consider each layer:

| Layer | Typically Helpful Optimization | Avoid |
| --- | --- | --- |
| Client | Adaptive intervals, jitter, stop on terminal | Unthrottled tight polling loops |
| Gateway | Rate limit per principal/job, request limits | Arbitrarily blocking everyone behind a shared IP |
| Status API | Query by ID/tenant, small responses | Re-querying full business datasets per poll |
| Status store | Index by job ID, TTL/invalidation | Writing millions of needless progress updates |
| Worker | Coalesce/throttle progress writes | Writing DB after every single item needlessly |
| Cache | Private revalidation/ETag if safe | Shared cache leaking another tenant's status |
| Client UI | Poll less when tab backgrounded or user navigated away | Keeping infinite requests alive after unmount |

### Rate Limits Must State Their Scope Explicitly

If `GET /jobs/{id}` is capped at one request every 2 seconds per principal, a client polling two separate jobs simultaneously could inadvertently exceed the user's aggregate quota. Distinguish limits **per job**, **per user/client**, and **per tenant**.

An SDK should have a **shared poll scheduler** rather than uncoordinated timers in each component, especially when hundreds of jobs exist.

### Thundering Herds Happen Even With Backoff

If all clients start together and compute backoffs of 1, 2, 4, 8 seconds, they remain synchronized. Apply real jitter. When the server requires a minimum wait, choose jitter that **never fires before the permitted threshold**.

### Remember That `304` Is Still a Request

Conditional GET saves response body bytes, but the server still performs authentication, authorization, ETag lookup, and network round-trips. Do not set intervals near 0 just because the body is unchanged.

## 34. Observability and Monitoring Polling

Metrics counting only `succeeded` jobs are insufficient. Track **acceptance, execution, progress observation, and result distribution**.

| Metric | Helps Answer |
| --- | --- |
| `job_accept_latency` | Does job-creation POST respond fast? |
| `job_queue_age` | Are jobs waiting too long before a worker claims them? |
| `job_execution_duration` | How long does actual processing take? |
| `job_time_to_terminal` | How long from acceptance to terminal state? |
| `poll_requests_per_job` | Are clients polling too aggressively? |
| `poll_requests_per_tenant` | Which tenant is saturating the status API? |
| `status_304_ratio` | How many GETs saw unchanged representations? |
| `status_read_latency_p95/p99` | Is the status API responding consistently? |
| `terminal_state_distribution` | Ratio of succeeded/failed/cancelled/timed_out |
| `client_wait_deadline_reached` | Are clients timing out before jobs finish? |
| `result_download_failures` | How often do finished jobs fail file downloads? |
| `result_artifact_expired` | Are many files hitting TTL before download? |
| `webhook_delivery_attempts` | If using webhooks, are notifications delayed/retried? |

### Operational Questions You Should Be Able to Answer

- Is the job spending its time in the **queue** or in the **worker**?
- Does a stagnant `running` status mean the worker lost its heartbeat?
- Are any jobs `succeeded` while their files remain unavailable?
- Are users frequently hitting `429` because the SDK polls too fast?
- Are some clients still polling after jobs `failed`?
- Are status API `503` errors being misinterpreted by the UI as failed jobs?
- After changing TTL policies, did `410` rates spike for older clients?
- Are any clients sending duplicate POSTs after timeouts?

### Privacy in Telemetry

Never log raw access tokens, signed download URLs, report contents, or unnecessary personal fields. Even request IDs, trace IDs, and job IDs can correlate to users; restrict log access and set appropriate retention.

## 35. Polling Test Matrix Across States, Errors, and Deadlines

| Case | Setup | Expectation |
| --- | --- | --- |
| Create new job | Valid POST | `202`/`201` per contract, URI returned |
| Created then queued long | Worker has not picked up | `GET` returns `queued`, does not promise completed |
| Job running | Worker updates progress | `GET 200` + `running` |
| Job fails | Worker records terminal failure | `GET 200` + `failed`, client stops |
| Job cancelled | Cancellation finishes | `cancelled`, client stops |
| Job hits execution deadline | Worker/orchestrator handles timeout | Proper terminal state, not stuck |
| Client exhausts wait budget | Job still running | Client stops polling, does not mark job failed |
| Result ready | Worker writes artifact then status | `succeeded` + working result |
| Artifact not yet ready | Result store race | Does not report succeeded prematurely |
| Artifact past TTL | Past `availableUntil` | Download denied per `410`/`404` contract |
| Client clock skew | Client changes system clock | Monotonic wait budget remains accurate |
| `GET` network error | Drop connection during a poll | Does not recreate job |
| `GET` returns `503` | Status API temporarily errored | Backoff, preserve deadline |
| `GET` returns `429` | Polling too fast | Slow down and follow `Retry-After` |
| `GET` returns `401` | Token expired | Bounded refresh/re-sign-in |
| `GET` returns `403` | Unauthorized | Stop, do not hammer retries |
| `GET` returns `404` | Bad/masked ID | Do not leak tenant or owner |
| `304` matching ETag | Representation unchanged | Reuse valid cached data |
| ETag changes | Worker updates progress | `200` + new representation |
| Stale status replica | `succeeded` then observes `running` | Does not violate monotonic state contract |
| 10,000 concurrent pollers | Synchronized load | Jitter/rate limits and latency stay stable |
| Multiple tabs watching same job | Two browser tabs | Avoids needless polling storm |
| POST times out after saving job | Gateway `504` | Retry with same key creates no duplicate job |
| Two concurrent POSTs same key | Concurrent requests | One intent/job per contract |
| Cancel during commit | Worker finishes simultaneously | Final state has deterministic ordering |
| Client stops polling | UI unmounts / app closes | Job continues/cancels per contract, no guesswork |
| Delayed webhook | Push arrives after completion | GET returns authoritative status |
| Duplicate webhook | Same event ID twice | Consumer does not duplicate effects |
| New status name | Server adds non-terminal | SDK fallback does not treat as success |
| Status API returns HTML error | WAF/proxy generates response | Client handles actual received status safely |

### Mandatory Terminal Outcome Tests

Testing only from `queued` to `running` is insufficient. Exercise all three paths:

~~~text
queued → running → succeeded → result download
queued → running → failed → client stops
queued → running → cancellation_requested → cancelled
~~~

If `timed_out`, `retrying`, and partial success are supported, test those branches too. Crucially, **clients must never poll forever on terminal states** and must never mistake a status-read error for a terminal job failure.

### Security Tests

Create two tenants with similar job IDs. Caller `org_a` must not read status, progress, or results, nor cancel `org_b`'s jobs—even if guessing the exact ID. Inspect response bodies, counts, ETags, headers, error details, and caches, not just `data`.

## 36. Common Design Mistakes

| Mistake | Why It Causes Problems | Fix |
| --- | --- | --- |
| `while (!done) GET` with no sleep | Creates request storms | Minimum interval and backoff |
| Poll every 100 ms for 5-minute jobs | High load, little benefit | Cadence aligned with SLO and progress updates |
| No client deadline | Polls forever if job hangs | Cap wait and save tracking URI |
| Client timeout = job failed | Conflates two lifecycles | Separate wait budget from execution |
| Stop only on `succeeded` | Polls forever after `failed`/`cancelled` | Explicit terminal status set |
| `GET status` kicks off the job | GET has side effects | Separate create/retry from reads |
| `202` treated as job finished | Only accepted for processing | Poll and fetch final result |
| `GET` on failed job returns `500` | Confuses read status with workflow | `200` + `status=failed` |
| `200` without progress treated as error | Progress can be indeterminate | Optional progress contract |
| `percent=100` before file exists | UX prematurely claims done | Finalize result before succeeded |
| `304` without client keeping old body | No representation to display | Proper conditional GET handling |
| Shared cache keyed on job URI | Leaks data across tenants | Private cache or `no-store` |
| Unprotected status endpoint | ID is not a credential | Object authz on every GET |
| Poll faster than server allows | `429`s and waste | Honor min interval / `Retry-After` |
| Jitter fires before `Retry-After` | Violates load-shedding hint | Wait at least until allowed mark |
| Status API `503` = job failed | Work may still be running | Bounded GET retries |
| `504` after POST = job not created | Backend may have committed | Idempotency and lookup |
| Signed result URL lives forever | Increases data exposure risk | TTL and artifact deletion |
| `/result` URI skips permission check | Reads another user's file | Dedicated download authz |
| Arbitrarily renaming terminal statuses | Old SDKs fail to stop | Versioning/compatibility policy |
| Treating ETA as a commitment | Forecasts can slip | Clearly separate ETA and deadline |
| Ignoring cancel/completion races | Inconsistent final states | Atomic transition rules |
| Forgetting `expired` state | Clients wonder why file vanished | Clear result lifecycle |

## 37. Checklist Before Publishing a Polling API

- [ ] Job creation and status reading are **two distinct operations**.
- [ ] Job-accepting `POST` uses `202`/`201` accurately with a tracking URI.
- [ ] `POST` has an idempotency key or published duplicate-prevention mechanism.
- [ ] Status representation includes ID, public status, timestamps, and clear links.
- [ ] Non-terminal and terminal status sets are defined, including fail/cancel/timeout.
- [ ] Clients know to **stop polling** on every terminal state.
- [ ] `GET 200` can return `failed` jobs without confusion with server errors.
- [ ] Progress phase/units/percent have clear semantics, without fake ETAs.
- [ ] Minimum/suggested polling intervals, caps, and jitter scale cleanly.
- [ ] `Retry-After` is used in context; any `202` hint is documented as a convention.
- [ ] Clients distinguish normal-status cadence from `429`/`503` backoff.
- [ ] Client wait deadline, job completion deadline, and result TTL are **separate**.
- [ ] Client wait timeout does not mark jobs failed/cancelled.
- [ ] On `GET` network errors, clients do not recreate the job.
- [ ] Fallbacks exist for `401`/`403`/`404`/`410`/`429`/`503` and non-JSON error bodies.
- [ ] If supporting `ETag`/`304`, the server enforces revalidation and proper cache control.
- [ ] Stale replicas never cause terminal statuses to regress.
- [ ] `succeeded` occurs only when the contracted result is genuinely available.
- [ ] Result specifies schema/media type, download permissions, and expiration.
- [ ] Sensitive export files have protection, TTLs, and real artifact deletion.
- [ ] Cancellation distinguishes acceptance from completion and handles completion races.
- [ ] Status/result/cancel all enforce object authorization per principal and tenant.
- [ ] Status GET is cheap and never restarts expensive work.
- [ ] Rate limiting, backpressure, and thundering-herd tests are in place.
- [ ] Tests verify clients stop at deadlines while server jobs validly continue.
- [ ] If using webhooks, include signature/replay handling and polling fallback.
- [ ] OpenAPI, SDKs, documentation, and workflow state machine agree.
- [ ] Changes to status enums, result URIs, TTLs, or intervals undergo compatibility review.

## 38. Self-Practice: Deciding Cadence, Deadlines, and Outcomes

**Scenario A — Unthrottled polling.** An SDK calls `GET /jobs/{id}` in a tight `while` loop while a job is `running`. Why is this wrong even though GET is safe?

**Hint:** Safe does not mean resource-free. You need intervals, backoff, jitter, rate limits, and deadlines.

**Scenario B — Client waits 30 s, job takes 3 min.** After 30 seconds the client still sees `running`. May it display "job failed"?

**Hint:** No. Only the client's wait timed out; the server has an independent job deadline. Save the URI so the user can return.

**Scenario C — Server returns `429 Retry-After: 10`.** The client applies jitter and sends GET after 8 seconds. Is that acceptable?

**Hint:** No, if the server instructed waiting at least 10 seconds. Jitter must never undercut the permitted floor.

**Scenario D — Job failed.** `GET` returns HTTP `200` with `{"status":"failed"}`. Should the client keep retrying GET infinitely?

**Hint:** No. GET succeeded and the workflow is terminal; handle the failure code and allow a new request only per contract.

**Scenario E — ETag.** A client sends `If-None-Match` and receives `304`. Can it read a JSON body `{"status":"running"}` from this response?

**Hint:** No. `304` contains no representation body; reuse the valid cached copy and continue polling.

**Scenario F — Job completed yet file 404s.** A worker wrote `succeeded` before the object store finished saving. Is this good design?

**Hint:** No, if the contract promises the result is ready at `succeeded`. Coordinate publishing the artifact and status, accounting for consistency.

**Scenario G — 504 creating job.** POST hits a gateway timeout while the backend already created `job_901`. The client retries POST with a new key. Risk?

**Hint:** Spawns multiple jobs; use the same idempotency key/payload or published reconciliation API.

**Scenario H — Tenant leak.** User `org_a` guesses `org_b`'s job ID and gets `200` with `progress=70%`. What is the issue?

**Hint:** BOLA and metadata leakage; every status/result/cancel endpoint must check authorization.

**Scenario I — "Cancellation" succeeded.** Client sends cancel and receives `202 Accepted`. May the UI show "cancelled" right away?

**Hint:** Not yet. `202` only accepted the request; wait for `cancelled` or another terminal status.

**Scenario J — File expired.** Yesterday's job `succeeded`, yet its result TTL expired. Should the job be turned into `failed`?

**Hint:** Not necessarily; execution status and artifact availability are two lifecycles. Use a separate `result_expired` or availability state.

**Scenario K — 1,000 clients polling together.** Clients all create jobs at 09:00 with an exact 5-second interval. What happens?

**Hint:** Thundering herd; add jitter and admission/rate limits.

**Scenario L — Polling in a hidden tab.** The browser sleeps for a minute, delaying timers. Should the client "catch up" with 60 rapid GETs?

**Hint:** No. Upon resuming, perform one fresh GET snapshot and recalculate the deadline instead of replaying missed polls.

**Scenario M — Have webhooks, still need polling?** The server sends `job.succeeded`, but delivery can duplicate or lag. What should be done?

**Hint:** Verify the webhook, handle events idempotently, use status GET for reconciliation, and fall back to polling if events go missing.

**Scenario N — Progress without known total.** A worker scans a huge warehouse with unknown `totalUnits`. Should it return `percent=50` halfway through expected time?

**Hint:** No. Use indeterminate/phase or `completedUnits` without faking a ratio.

**Scenario O — Unknown new status.** The server adds `waiting_external`, while the SDK only knows `queued/running/succeeded`. Should the SDK treat unknown statuses as success?

**Hint:** No. Define compatibility rules and safe fallbacks for unknown states.

**Scenario P — Status GET `503`.** The status API is overloaded for a minute while the job finishes in the worker. Should the client mark the job `failed`?

**Hint:** No. That is a status-observation error; back off, preserve the client deadline, and fetch a fresh snapshot once the server recovers.

**Scenario Q — Result contains sensitive data.** The API returns a signed URL lasting one month and logs it in analytics. Risk?

**Hint:** The URL can act as a bearer capability; shorten TTL, avoid logging secrets, restrict access, and delete artifacts per retention.

**Scenario R — State goes backward.** The client sees `succeeded`, and the next poll gets `running` from a lagging replica. What is needed?

**Hint:** Enforce versioning/monotonic terminal states, consistent reads, or stale-snapshot handling per contract; never reopen terminal jobs.

## Key Takeaways

**Progress polling is a contract for observing asynchronous work, not an infinite GET loop.** The client creates or receives a job ID, polls a **lightweight, safe** status resource, stops on **any terminal state**, and fetches the result only when genuinely ready.

Good design requires **sensible polling intervals, backoff, jitter, and respect for server limits**, while separating the **client wait deadline**, **job execution deadline**, and **result TTL**. `202` means accepted; `200` on GET only confirms reading succeeded; `304` means the representation has not changed; `429`/`503` require slowing down; and GET errors or client timeouts do not prove job failure.

Finally, **status, progress, failures, cancellation, and results must all be authorized by principal and tenant**. Job success does not mean the file lives forever or was downloaded, and a POST timeout does not prove the job was never created. Combining an explicit state machine, idempotency, observability, OpenAPI specs, and cross-layer testing makes polling **predictable, secure, and reliable**.
