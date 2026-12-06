# 202 Accepted and Tracking a Long-Running Job

A user requests exporting an **entire year's transaction report**. The task must read large datasets, aggregate them, generate a CSV/PDF file, and upload it to storage; execution can take anywhere from several seconds to several minutes. If the server holds the original HTTP request open until completion, the browser, load balancer, reverse proxy, or client may **time out** before receiving the result. The user then has no idea whether the work is still running, produced a file, or failed.

An appropriate design is: **accept the job**, return `202 Accepted` relatively quickly along with an **identifier and status-check mechanism**, process in the background, and let the client retrieve the result once actually finished. Key point: **`202 Accepted` does not mean the task succeeded**.

The lesson **"202 Accepted and Tracking a Long-Running Job"** belongs to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. It connects the HTTP semantics of URL, method, status codes, headers/body, caching, redirects, timeouts, and connections with the **long-running operation** model, polling, idempotency, retries, cancellation, and tracing; including Java, JavaScript, and `curl` examples.

## 1. Why Not Hold One HTTP Request Open for Every Long Task?

A synchronous request typically looks like:

```text
Client                  Gateway                  Report Server
  │ POST /reports ────────> │ ── POST /reports ───> │
  │                        │                       ├─ Query DB
  │                        │                       ├─ Aggregate
  │                        │                       ├─ Render PDF
  │        [waits 30s]     │                       └─ Upload file
  │                  [gateway timeout 20s]          │
  │ <── 504 Gateway Timeout │                       │
  │                        │              [job may still run]
```

The issue is not that the server **cannot** process in 30 seconds, but that **client/gateway/backend each enforce different time limits**. Networks can drop; browsers can close; proxies can time out before the backend finishes. Holding requests longer pins connections, buffers, and request-scoped resources longer.

An alternative is **decoupling request acceptance from business execution duration**:

```text
POST /report-jobs           → receives job ID, HTTP 202
GET /report-jobs/{id}       → checks QUEUED/RUNNING/SUCCEEDED/FAILED
GET /reports/{reportId}     → fetches file or metadata when ready
```

The client does not need to keep **a single HTTP response continuously open** to know a long job is progressing. Lookup requests are short, easy to retry, and easy to bound in resource usage.

### You Do Not Always Need 202

If data is ready immediately, the server can return `200 OK` or `201 Created` per endpoint semantics. For short tasks fitting inside the request budget, a synchronous model is simpler. `202` shines when work is **accepted yet unfinished**, or the endpoint hands off to asynchronous processing. Do not turn every CRUD call into a job without real operational or UX need.

## 2. Standard Meaning of `202 Accepted`

Per **RFC 9110**, status `202 Accepted` means the request **has been accepted for processing**, yet processing **has not been completed**; in fact, the task **may not even have started**. The request might ultimately **never be acted upon**.

Therefore:

- `202` is **acceptance success** in HTTP terms, **not final success of the business job**.
- `202` can be returned before a worker picks up the job from the queue.
- A job can transition from `QUEUED` to `RUNNING`, `SUCCEEDED`, or `FAILED`.
- The server cannot "send a second HTTP status into the same response a few minutes later" to turn an initial `202` into `200`; the client needs **another request** or **another notification channel**.
- The `202` response representation should describe the current state and how to monitor progress, if a suitable monitor exists.

### Distinguishing `202`, `200`, `201`, and `204`

| Status | Common meaning | Confirms job finished? |
|---|---|---|
| `200 OK` | Status GET request succeeded; body may contain `state=RUNNING` | **No**, if body still says `RUNNING` |
| `201 Created` | Request created a resource; `Location` may identify created resource | Depends whether resource is the **job** or the **result**; not automatically report done |
| **`202 Accepted`** | Request accepted for processing, yet processing is incomplete | **No** |
| `204 No Content` | Request succeeded with no response content | Must read the exact endpoint contract |
| `303 See Other` | Redirects client to GET another URI | Can point to the result resource per contract |
| `304 Not Modified` | Conditional request needs no new representation sent | Not an error, and carries no new body |

A server may also use `201 Created` when it **created a job resource** whose state is `QUEUED`. Choosing `202` vs. `201` is an **API contract decision**, not a single mandatory HTTP rule for all workflows. This lesson picks **`202` when accepting an incomplete job** to clearly separate it from the final result.

## 3. Illustrative Contract: Submitting a Report Export Request

Client requests a report export:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: report-request-7c2a

{
  "reportType": "annual-transactions",
  "year": 2026,
  "format": "csv"
}
```

Server accepts:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-874
Cache-Control: no-store
Retry-After: 3

{
  "jobId": "job-874",
  "state": "QUEUED",
  "statusUrl": "/report-jobs/job-874",
  "submittedAt": "2026-11-29T10:00:00Z",
  "message": "Report request accepted for processing"
}
```

How to read each part:

| Component | Meaning in example contract |
|---|---|
| `POST /report-jobs` | Submits a request to run a report job |
| `202 Accepted` | Accepted, **no report file yet** |
| `Location: /report-jobs/job-874` | Points to the job-tracking resource **per API convention** |
| `jobId` | Stable ID for querying, log correlation, and management actions |
| `state: QUEUED` | Work is waiting for a worker |
| `Retry-After: 3` | **Contract polling hint**: suggest waiting ~3 seconds |
| `Cache-Control: no-store` | Prevents HTTP caches from storing the acceptance response; does not replace DB job persistence |
| `Idempotency-Key` | Only prevents duplicates **if implemented properly by the server** |

**There is no rule forcing every `202` response to include `Location`, `Retry-After`, or these exact JSON fields.** This is explicit API design so clients know how to proceed. `Retry-After` is defined in HTTP for contexts like `503` and redirects; using it as a **polling hint on `202`** is a contract convention that must be documented, not mandatory `202` semantics.

### Do Not Blindly Trust Every Returned URL

A client receiving `Location`/`statusUrl` should verify it belongs to an **allowed origin/path** per contract, especially backend services that could call URLs supplied by others. Never blindly forward tokens to arbitrary domains in `Location` to avoid credential leakage or SSRF. Resolve relative URIs against the base reference URI per HTTP standards.

## 4. Full Timeline: Fast Accept, Slow Work, Result Arrives Later

```mermaid
sequenceDiagram
    participant C as Browser/Client
    participant A as API Server
    participant Q as Durable Queue/DB
    participant W as Worker
    participant S as Object Storage
    C->>A: POST /report-jobs (Idempotency-Key: K)
    A->>Q: Persist job/intent durably
    Q-->>A: Persisted
    A-->>C: HTTP 202 + jobId + statusUrl
    C->>A: GET /report-jobs/job-874
    A-->>C: HTTP 200, state=QUEUED
    W->>Q: Claim job
    W->>S: Build and store report
    W->>Q: Record SUCCEEDED + result reference
    C->>A: GET /report-jobs/job-874
    A-->>C: HTTP 200, state=SUCCEEDED, resultUrl
    C->>A: GET /reports/r-874 (or provided URL)
    A-->>C: HTTP 200 + report bytes
```

Example timestamps:

```text
t=0.0s    Client sends POST
t=0.2s    Job persisted/queued per contract
t=0.25s   Client receives HTTP 202
t=3.3s    GET status: RUNNING (40%)
t=6.5s    GET status: RUNNING (75%)
t=9.0s    Worker writes result and state=SUCCEEDED
t=9.5s    GET status: SUCCEEDED, resultUrl
t=9.7s    Client GETs file
```

An operation taking 9 seconds can still consist of **short HTTP exchanges** well under a 3-second per-request cap, because the client **never waits on a 9-second synchronous response**. Still, queue/worker need **job deadlines, retry quotas, retention, and cleanup**; `202` does not provide those automatically.

### Persisting Before Accepting Is Not Automatically Guaranteed by `202`

For production, define a **durable acceptance point**: the server returns `202` only after saving the job/intent somewhere recoverable. If the server returns `202` first and then tries to enqueue before crashing, the job can be lost. HTTP `202` **does not guarantee durable acceptance**; implement it via transactions, durable queues, transactional outboxes, or equivalent architectural patterns.

## 5. Job Resource and Result Resource Are Two Separate Things

Recommended separated URIs:

```text
POST /report-jobs                → submit processing request
GET  /report-jobs/{jobId}        → status, progress, errors, result reference
POST /report-jobs/{jobId}/cancel → request cancellation per contract
GET  /reports/{reportId}         → final report content
```

**`/report-jobs/job-874`** is the **operation** resource, which can remain queryable after completion, whereas **`/reports/r-874`** is the result resource. A status `GET` can return `200 OK` while `state` is `QUEUED` or `RUNNING`, because the **status read** itself succeeded.

Upon completion:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-874",
  "state": "SUCCEEDED",
  "progress": {"percent": 100},
  "result": {
    "reportId": "r-874",
    "url": "/reports/r-874",
    "mediaType": "text/csv"
  },
  "completedAt": "2026-11-29T10:00:09Z"
}
```

`GET /reports/r-874` can then return `200 OK` with `Content-Type: text/csv` and the actual file. If the result is a large file, the client still needs streaming, `Content-Length`/HTTP framing, caching/ETag, and Range handling per contract; `state=SUCCEEDED` only says the worker finished producing the result server-side, **not that the browser finished downloading the complete file**.

### When Time-Limited Download URLs Are Needed

The API may issue a short-lived **signed URL** to object storage. That URL can expire even while the job remains `SUCCEEDED`. The client may need to fetch a fresh URL from an authenticated endpoint. Never log signed URLs or share tokens in query strings. Knowing `jobId` must never grant cross-tenant file access.

## 6. Clear State Machine for Long-Running Work

A single `PENDING`/`DONE` boolean lacks enough detail for UX and recovery. Example state machine:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED: persisted
    QUEUED --> RUNNING: worker claimed
    RUNNING --> SUCCEEDED: result committed
    RUNNING --> FAILED: definitive failure
    QUEUED --> CANCELLING: cancel requested
    RUNNING --> CANCELLING: cancel requested
    CANCELLING --> CANCELLED: safe stop confirmed
    CANCELLING --> SUCCEEDED: already committed
    RUNNING --> UNKNOWN: external outcome uncertain
    CANCELLING --> UNKNOWN: external outcome uncertain
    UNKNOWN --> SUCCEEDED: reconciliation
    UNKNOWN --> FAILED: reconciliation
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

This is an **illustrative model**; simple jobs may need fewer states. The rule is that **intermediate states must never be treated as terminal states**.

| State | Terminal? | Meaning |
|---|---|---|
| `ACCEPTED` | No | Accepted, not necessarily queued yet |
| `QUEUED` | No | Ready and waiting for a worker |
| `RUNNING` | No | Worker actively processing |
| `CANCELLING` | No | Cancel requested, stop not yet confirmed |
| `UNKNOWN` | No, in this example | Uncertain whether downstream/side effects finished, needs reconciliation |
| `SUCCEEDED` | Yes | Completed per job criteria |
| `FAILED` | Yes | Definitive failure per contract; may carry error details |
| `CANCELLED` | Yes | Cancellation confirmed within contract scope |

Never mark a job `FAILED` when client polling times out, or `CANCELLED` when the user merely cancels an HTTP request. Nor should `SUCCEEDED` flip to `FAILED` if the customer downloads the file slowly; a download failure is a client transfer state, separate from job generation.

### Transitions Need Atomicity

If two workers simultaneously "claim" one job from a queue, prevent **running side effects twice**. Common tools are compare-and-swap/conditional updates, unique keys, leases/fencing tokens, or queue visibility timeouts per contract. A stale worker that lost its lease and finishes late **must not overwrite newer results** without checking tokens/versions.

## 7. Tracking Progress Does Not Equal Exact Time Remaining

A response while the job is running:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3

{
  "jobId": "job-874",
  "state": "RUNNING",
  "progress": {
    "current": 350,
    "total": 1000,
    "unit": "records",
    "percent": 35
  },
  "updatedAt": "2026-11-29T10:00:04Z"
}
```

Notes:

- `progress.current/total` can represent **measurable processing units**, not HTTP response bytes sent to the client.
- `percent` should be computed from a **meaningful total**; do not invent 90% if total work is unknown.
- Workers can step backward on retries or reprocessing; if UI requires monotonic progress, the API must define clamping/smoothing.
- A `RUNNING` job may have produced no file yet; do not let the client click Download before `result` appears.
- `updatedAt` is a server-published timestamp, not when the client last received HTTP bytes.
- For pipelines with uneven phases, showing **stage** (`READING`, `RENDERING`, `UPLOADING`) is often more useful than an arbitrary percentage.

### Remaining Time (ETA) Is Only an Estimate

`estimatedRemainingSeconds` can fluctuate due to query latency, queue scheduling, batch retries, and file sizes. If exposing an ETA, label it an **estimate** and never treat it as an SLA or hard deadline. You do not need to pretend you know an ETA in order to use `202`.

## 8. Status Polling: How Should the Client Call?

**Polling** is when the client periodically calls `GET /report-jobs/{id}`.

A typical cycle:

```text
POST /report-jobs              → 202, jobId
wait per hint/policy
GET /report-jobs/job-874      → 200, QUEUED
wait 3s
GET /report-jobs/job-874      → 200, RUNNING
wait 3s
GET /report-jobs/job-874      → 200, SUCCEEDED
GET /reports/r-874            → download result
```

Never use a **tight polling loop with zero sleep**:

```javascript
// Do NOT do this:
while (true) {
  await fetch("/report-jobs/job-874");
}
```

If 100,000 clients poll every 100 ms, the status endpoint can get **1,000,000 requests/second** before accounting for any other traffic. Use sensible intervals, jitter, TTLs, and concurrency/rate limits.

### Practical Polling Rules

1. Use **`GET`** to read status, not `POST` to "check" unless a special contract dictates otherwise.
2. Enforce **maximum attempts** or an **overall observation deadline**; never wait forever on one screen.
3. Each poll request has its own **per-request timeout**, separate from **job lifetime**.
4. Upon seeing a **terminal state** (`SUCCEEDED`/`FAILED`/`CANCELLED`), stop polling.
5. On `429 Too Many Requests` or `503 Service Unavailable`, respect `Retry-After` and back off; never retry immediately.
6. Use **exponential backoff and jitter** or server-suggested intervals, clamped between UI-friendly min/max bounds.
7. When a page/tab goes hidden, consider slowing polling or switching to notifications/push; do not assume mobile browsers run timers the same as in the foreground.
8. On network errors, keep the **`jobId`** and resume polling later; a failed status `GET` **does not prove the job failed**.

### `Retry-After` Is a Suggested Wait, Not License to Bypass Limits

The header can hold **delay-seconds** or an **HTTP-date**:

```http
Retry-After: 5
```

Or:

```http
Retry-After: Sun, 29 Nov 2026 10:00:10 GMT
```

Clients must parse both formats, clamp min/max by policy, and consider clock skew on dates. If the API also includes a JSON hint like `nextPollAfterSeconds`, document precedence relative to the header in the contract.

**For `202` or `200` `RUNNING` responses, interpreting `Retry-After` as "wait before next GET" is an API-specific convention.** HTTP does not require every client to auto-poll upon seeing `Retry-After`.

## 9. Caching and Conditional GET for Status Resources

A rapidly changing status resource can serve **stale states** if cached. For instance, a client keeps getting `RUNNING` from a cache after the job reached `SUCCEEDED`.

A straightforward option:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-874","state":"RUNNING"}
```

`Cache-Control: no-store` tells HTTP caches not to store the representation for reuse; yet you must still account for **database replica lag, in-memory app caches, CDN overrides, and eventual consistency**. A header does not make all data stores instantaneously consistent.

### Optimizing Polling with `ETag` When Supported by the API

The server can issue an ETag for the status representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "job-874-v5"
Cache-Control: private, no-cache

{"jobId":"job-874","state":"RUNNING","progress":{"percent":40}}
```

Client sends:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
If-None-Match: "job-874-v5"
Accept: application/json
```

If status representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "job-874-v5"
Cache-Control: private, no-cache
```

`304` **carries no new body**. The client keeps and reuses its existing `RUNNING` representation **per valid caching rules**. If a new ETag arrives with `200`, update state/progress. **Never call `response.json()` on a `304` body.**

Note that `no-cache` in HTTP **does not mean "do not store"**; it requires revalidation before reuse where applicable. For sensitive status data, `no-store` may be preferable to conditional caching. If supporting ETag polling, define security, cache partitioning, validators, and revalidation properly.

### Job ETag Differs from File ETag

`"job-874-v5"` describes the **job status representation**. The `ETag` of `/reports/r-874` describes the **result representation** and may be needed to resume file downloads via Range/`If-Range`. Never mix the two validators.

## 10. When to Stop Polling and Report Errors?

A status endpoint can return a **successful HTTP status** while the **job failed**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-874",
  "state": "FAILED",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to read one source for this report",
    "retryable": false
  },
  "completedAt": "2026-11-29T10:00:09Z"
}
```

Accurate interpretation: **the status GET succeeded**, while the job's outcome is **`FAILED`**.

Other common signals:

| Polling signal | Possible meaning | How to handle |
|---|---|---|
| `200` + `QUEUED/RUNNING` | Status GET succeeded, job unfinished | Wait per policy then GET again |
| `200` + `SUCCEEDED` | Job completed per contract | Fetch `resultUrl`, validate file |
| `200` + `FAILED` | Job ended in error | Show safe message, guide retry/new job |
| `200` + `CANCELLED` | Cancellation confirmed | Stop polling |
| `304 Not Modified` | Status representation unchanged for validator | Use valid cached state, continue interval |
| `401`/`403` | Authentication/permission issue reading status | Fix auth/permission; do not show as job FAILED |
| `404` | Resource not found/disclosed per API | May be wrong ID, not yet visible, hidden; never assume job never ran |
| `410 Gone` | Status resource retired per contract | Respect retention; may need alternate result access |
| `429`/`503` | Rate limit/temporary unavailability | Backoff, check `Retry-After`, do not mark job FAILED |
| Network timeout | Latest status unknown | Keep `jobId`, retry GET later per policy |
| `500` | Status service error | Do not infer job FAILED solely from GET error |

### `404` Immediately After Receiving `202`

If `POST` returned a `jobId` yet an immediate `GET` returns `404`, causes can include:

- Status store/read replica has not caught up yet;
- System routed to another region/shard;
- Misconfigured routing/`statusUrl`;
- Job was purged very quickly;
- ACL hiding the resource;
- Or resource truly does not exist.

This is a **contract/consistency issue to investigate**; never treat an immediate `404` as "POST was not accepted" or "re-create job", which can duplicate work. APIs should publish consistency expectations and lookup by operation key.

### `410 Gone` and Retention

After a retention window, an API may return `410 Gone` for old jobs when it **knows the resource is no longer available**. However, `410` is not universal; some services return `404`. Define **status record lifetime, result file lifetime, and sensitive data purge policies** separately. Never keep result URLs alive longer than data-protection policy permits.

## 11. HTTP Redirect `303 See Other` Upon Job Completion

Instead of JSON status containing a result URL, an API may redirect to the result resource:

```http
HTTP/1.1 303 See Other
Location: /reports/r-874
```

`303` instructs the client to retrieve the representation at the other URI via **`GET`** (or `HEAD` where suitable), instead of treating the original `POST` as returning the file directly. This is an **API design choice**, not a rule that "every finished job must return 303."

Two clean styles:

1. **Consistent status JSON:** `GET /report-jobs/{id}` always returns `200` JSON with `state=SUCCEEDED` + `result.url`.
2. **Redirect when done:** status endpoint returns `303 Location` pointing to the file/result per contract.

Never mix option (2) with a client JSON parser without knowing whether the library **follows redirects automatically**. Fetch/Java HttpClient may follow the redirect and receive a **final response** with `Content-Type: text/csv`, causing code expecting JSON to fail parsing. When debugging, inspect the **redirect chain**, final URL, method, and `Content-Type`.

### Should `POST` Redirect Immediately Upon Acceptance?

`303` after POST can also point to a status resource or existing resource; however, when teaching `202`, keep the contract consistent: **`202` + status URI**, client GETs status. Do not interpret `303` as meaning "job already finished" in every situation.

## 12. Idempotency: One Long-Running Request Must Not Spawn Multiple Jobs on Retry

Dangerous scenario:

```text
Client POST /report-jobs
  → Server creates job-874 and returns 202
  → 202 response lost on network
Client times out and auto-re-POSTs
  → Server creates job-875
  → Two workers generate the same report
```

For heavy reports, duplicates waste CPU/storage. For side-effecting operations like transfers, bookings, or bulk emails, they can trigger **unintended side effects**.

### Using a Stable Operation Key per Contract

The client generates **one key for one job-creation intent**, resending the **same key and payload** if the API supports it:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Idempotency-Key: report-request-7c2a
Content-Type: application/json

{"reportType":"annual-transactions","year":2026,"format":"csv"}
```

A safe implementation should:

- Define **scope** by tenant/user/route or operation type.
- Store **payload fingerprint**; same key with different payload must report conflict per contract.
- Use **atomic claim/unique constraint** so two concurrent POSTs cannot create two jobs.
- Store **`jobId`** and the acceptance/outcome response tied to the key.
- Support lookup by key if the `202` response was lost.
- Define **TTL/retention** and behavior once a key expires.
- For worker side effects, enforce idempotency/deduplication **in the worker/downstream** too, not only at ingress.

**`Idempotency-Key` does not automatically work on every HTTP server.** The header helps only when the server recognizes and enforces the contract. Never generate a new key on retries of the same operation.

### Retrying `POST` Differs from Polling `GET`

- **Retrying `POST`** can spawn duplicate work; requires idempotency.
- **Polling `GET`** reads state and is semantically safe/idempotent, so retrying on network failure is generally safer.
- **Worker retries** are a third layer on the backend, with their own retry quotas and side-effect safety.

These three retry layers can combine into **retry amplification** if every layer retries independently. Bound attempts, use backoff/jitter, and trace by `operationId`.

## 13. JavaScript Fetch: Submit Job Once and Poll with Limits

The client performs **two distinct HTTP request types**: `POST` to create the job and `GET` to read status. Never hold a single `fetch` Promise open for many minutes pretending it tracks worker state.

### Create Job and Extract Tracking URI

```javascript
async function createReportJob(payload, operationKey) {
  const response = await fetch("/report-jobs", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json",
      "Idempotency-Key": operationKey
    },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(3000)
  });

  if (response.status !== 202) {
    throw new Error("Expected 202, got HTTP " + response.status);
  }

  const type = response.headers.get("Content-Type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) {
    throw new Error("Unexpected Content-Type: " + type);
  }

  const accepted = await response.json();
  const location =
    response.headers.get("Location") ?? accepted.statusUrl;

  if (typeof accepted.jobId !== "string" ||
      typeof location !== "string") {
    throw new Error("Missing jobId/statusUrl");
  }

  const statusUrl = new URL(location, response.url);

  // Example contract: status only on known origin and path prefix.
  if (statusUrl.origin !== window.location.origin ||
      !statusUrl.pathname.startsWith("/report-jobs/")) {
    throw new Error("Untrusted job status URL");
  }

  return {
    jobId: accepted.jobId,
    statusUrl: statusUrl.href
  };
}
```

If the `POST` request itself times out and **no `202` arrives**, the job may still have been accepted. Do not generate a fresh operation key and re-POST. Keep the original key to look up or retry with the **same key** if the server provides a trustworthy idempotency contract.

In cross-origin apps, the `Idempotency-Key` header can trigger a CORS preflight; for JavaScript to read `Location` on cross-origin responses, expose it via CORS headers. Never use `mode: "no-cors"` when reading JSON/status.

### Parsing `Retry-After`

An API may provide delay-seconds or an HTTP-date. The helper below acts purely as a **polling hint**; clamp wait durations to avoid overloading the server or stalling the UI indefinitely:

```javascript
function nextPollDelayMs(retryAfter, fallback = 2000) {
  if (!retryAfter) return fallback;
  const raw = retryAfter.trim();

  let ms;
  if (/^\d+$/.test(raw)) {
    ms = Number(raw) * 1000;
  } else {
    const date = Date.parse(raw);
    if (!Number.isFinite(date)) return fallback;
    ms = date - Date.now();
  }

  if (!Number.isFinite(ms)) return fallback;
  return Math.max(1000, Math.min(15000, ms));
}

function sleepMs(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error("Cancelled"));
      return;
    }

    let timer;
    const onAbort = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
      reject(signal.reason ?? new Error("Cancelled"));
    };

    timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);

    signal?.addEventListener("abort", onAbort, { once: true });
  });
}
```

### Polling Until Terminal State or Observation Budget Expires

```javascript
async function watchReport(
  statusUrl,
  { userSignal, maxObserveMs = 60000 } = {}
) {
  const deadline = performance.now() + maxObserveMs;
  let delayMs = 2000;
  let consecutiveFailures = 0;

  while (performance.now() < deadline) {
    if (userSignal?.aborted) {
      throw userSignal.reason ?? new Error("Stopped watching");
    }

    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    // Each GET is a fresh request with its own timeout.
    const signal = AbortSignal.any([
      userSignal ?? new AbortController().signal,
      AbortSignal.timeout(
        Math.max(1, Math.min(3000, remaining))
      )
    ]);

    let response;
    try {
      response = await fetch(statusUrl, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal
      });
    } catch (error) {
      if (userSignal?.aborted) throw error;

      // Timeout/network failure does NOT turn job into FAILED.
      consecutiveFailures++;
      if (consecutiveFailures > 5) {
        return { state: "WATCH_UNAVAILABLE" };
      }

      delayMs = Math.min(
        15000, 1000 * 2 ** consecutiveFailures
      );
      await sleepMs(
        Math.min(delayMs, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status === 429 || response.status === 503) {
      consecutiveFailures++;
      if (consecutiveFailures > 5) {
        return { state: "WATCH_UNAVAILABLE" };
      }
      delayMs = nextPollDelayMs(
        response.headers.get("Retry-After"), 5000
      );
    } else {
      // Example contract: 200 JSON; if supporting 304/303,
      // add dedicated cache/redirect logic.
      if (response.status !== 200) {
        throw new Error(
          "Status lookup HTTP " + response.status
        );
      }

      const type = response.headers.get("Content-Type") ?? "";
      if (!type.toLowerCase().startsWith("application/json")) {
        throw new Error("Status response must be JSON");
      }

      const job = await response.json();
      consecutiveFailures = 0;

      if (["SUCCEEDED", "FAILED", "CANCELLED"]
          .includes(job.state)) {
        return job;
      }

      if (!["ACCEPTED", "QUEUED", "RUNNING",
            "CANCELLING", "UNKNOWN"].includes(job.state)) {
        throw new Error("Unexpected state: " + job.state);
      }

      delayMs = nextPollDelayMs(
        response.headers.get("Retry-After"), 2000
      );
    }

    await sleepMs(
      Math.min(delayMs, Math.max(0, deadline - performance.now())),
      userSignal
    );
  }

  return { state: "OBSERVATION_TIMED_OUT" };
}
```

Usage:

```javascript
// Generate operation key ONCE for this report-creation intent.
const operationKey = crypto.randomUUID();
const created = await createReportJob({
  reportType: "annual-transactions",
  year: 2026,
  format: "csv"
}, operationKey);

const userCancel = new AbortController();
const outcome = await watchReport(created.statusUrl, {
  userSignal: userCancel.signal,
  maxObserveMs: 60000
});

if (outcome.state === "SUCCEEDED") {
  console.log("Report available:", outcome.result?.url);
} else if (outcome.state === "OBSERVATION_TIMED_OUT") {
  console.log(
    "Stopped observing; job may still run:",
    created.jobId
  );
}
```

**Understand the demo's limits accurately:**

- `OBSERVATION_TIMED_OUT` only says **the UI stopped watching**; the job does not auto-cancel.
- Aborting via `userCancel` stops `fetch`/`sleepMs`, yet **does not call a job cancellation API**.
- `AbortSignal.any` and `AbortSignal.timeout` exist only in supporting runtimes; apps need fallbacks for older browsers.
- `Retry-After` is clamped to 1–15 seconds per an illustrative policy, not a universal standard.
- The example omits `ETag/304`, `303`, JSON schema validation, redirect/auth refresh, tab visibility, and persisting `jobId` across reloads; production code must expand per contract.
- While reading `response.json()`, the body can still time out/reset after headers; status `200` does not mean fully read.
- `maxObserveMs` does not govern the **worker execution deadline**. Never share one 3-second signal across the `POST` and all later `GET`s.

## 14. Java 17 HttpClient: Receiving `202` and Polling Status Separately

Java `java.net.http.HttpClient` applies `HttpRequest.Builder.timeout(Duration)` to **one request**, without automatically "waiting for the job to complete" upon receiving `202`. A Java app must read `Location`/JSON itself, issue status `GET`s, and classify states.

This example uses **Jackson Databind** to parse JSON. Add `com.fasterxml.jackson.core:jackson-databind` to your project; it is **not** bundled in the JDK. Endpoint is illustrative:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;
import java.util.UUID;

public final class LongRunningReportClient {
    private static final URI API =
        URI.create("https://api.example.test/");
    private static final ObjectMapper JSON =
        new ObjectMapper();

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        // Keep one key for the same job-creation intent.
        String operationKey = UUID.randomUUID().toString();
        String payload =
            "{\"reportType\":\"annual-transactions\","
            + "\"year\":2026,\"format\":\"csv\"}";

        HttpRequest create = HttpRequest.newBuilder()
            .uri(API.resolve("/report-jobs"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", operationKey)
            .timeout(Duration.ofSeconds(3))
            .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> accepted = client.send(
            create,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8
            )
        );

        if (accepted.statusCode() != 202) {
            throw new IllegalStateException(
                "Expected HTTP 202, got " + accepted.statusCode()
            );
        }

        JsonNode acceptedJson = JSON.readTree(accepted.body());
        String jobId = acceptedJson.path("jobId").asText("");
        String location = accepted.headers()
            .firstValue("Location")
            .orElse(
                acceptedJson.path("statusUrl").asText("")
            );

        if (jobId.isBlank() || location.isBlank()) {
            throw new IllegalStateException(
                "Missing jobId or statusUrl"
            );
        }

        URI statusUri = create.uri().resolve(location);

        if (!Objects.equals(statusUri.getScheme(),
                create.uri().getScheme())
            || !Objects.equals(statusUri.getHost(),
                create.uri().getHost())
            || statusUri.getPort() != create.uri().getPort()
            || !statusUri.getPath().startsWith("/report-jobs/")) {
            throw new IllegalStateException(
                "Untrusted status Location"
            );
        }

        long started = System.nanoTime();
        long budget = Duration.ofSeconds(60).toNanos();

        while (System.nanoTime() - started < budget) {
            HttpRequest poll = HttpRequest.newBuilder()
                .uri(statusUri)
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> status = client.send(
                poll,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (status.statusCode() != 200) {
                throw new IllegalStateException(
                    "Status lookup HTTP " + status.statusCode()
                );
            }

            JsonNode job = JSON.readTree(status.body());
            String state = job.path("state").asText("");
            System.out.println(jobId + ": " + state);

            if ("SUCCEEDED".equals(state)) {
                System.out.println(
                    "Report result: " + job.path("result")
                );
                return;
            }

            if ("FAILED".equals(state)
                    || "CANCELLED".equals(state)) {
                System.out.println(
                    "Job terminal state: " + state
                );
                return;
            }

            if (!("QUEUED".equals(state)
                    || "RUNNING".equals(state)
                    || "ACCEPTED".equals(state)
                    || "CANCELLING".equals(state)
                    || "UNKNOWN".equals(state))) {
                throw new IllegalStateException(
                    "Invalid job state: " + state
                );
            }

            long remaining = budget - (
                System.nanoTime() - started
            );
            if (remaining <= 0) break;

            Thread.sleep(Math.min(
                2000,
                Math.max(1, Duration.ofNanos(remaining).toMillis())
            ));
        }

        System.out.println(
            "Observation ended; job may still be running: " +
            jobId
        );
    }
}
```

**How to read this example:**

- `POST` returning `202` means **accepted**, without waiting for the worker to finish.
- `GET` status can return `200` while state is still `RUNNING`. You must inspect `job.state`.
- `System.nanoTime()` measures elapsed time within **one process**; never ship `nanoTime` values across machines.
- Each GET's 3-second timeout differs from the 60-second observation budget. This example does not clamp the last `HttpRequest.timeout` to remaining budget, so actual total time may slightly overrun.
- Status endpoints can return `429`, `503`, `304`, or redirects; the demo intentionally stops via exception on anything other than `200` to keep code concise.
- `BodyHandlers.ofString()` reads the whole body into memory; for small JSON status payloads this can be reasonable if capped at gateway/application level. Large files need streaming/size limits.
- If `POST` times out, **do not generate a new key** to retry the same intent; query/replay per idempotency contract.
- Hostname `api.example.test` is illustrative; running requires a sandbox API and the Jackson dependency.

### Separating Job Generation from File Download

Once `state=SUCCEEDED`, the client still has to download the file from `result.url`. The file download request can hit `200` with a truncated body, broken `Content-Encoding`, or `206 Partial Content` on Range requests. Verify HTTP framing, byte length, ETag/hash, and only publish the file after downloading completely. **Job success does not guarantee the network transfer to the client also succeeded.**

## 15. Java HttpServer Demo: Returning `202` Before Worker Finishes

This localhost experiment clarifies `202` without depending on external servers. Code uses **RAM**, storing jobs in a `ConcurrentHashMap` with a worker sleeping a few seconds. **This is not a durable or production-safe job platform.**

Save `ReportJobDemo.java` (JDK 17+):

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ReportJobDemo {
    static final class Job {
        final String id;
        volatile String state = "QUEUED";
        volatile int percent = 0;

        Job(String id) {
            this.id = id;
        }
    }

    static final Map<String, Job> jobs =
        new ConcurrentHashMap<>();
    static final ExecutorService workers =
        Executors.newFixedThreadPool(2);

    static void send(HttpExchange exchange,
                     int status,
                     String type,
                     String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", type
        );
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        exchange.sendResponseHeaders(status, bytes.length);

        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    static void work(Job job) {
        try {
            Thread.sleep(1000);
            job.state = "RUNNING";
            job.percent = 40;

            Thread.sleep(2000);
            job.percent = 100;
            job.state = "SUCCEEDED";

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            job.state = "FAILED";
        }
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8094), 0
        );

        server.createContext("/", exchange -> {
            try {
                String path =
                    exchange.getRequestURI().getPath();
                String method = exchange.getRequestMethod();

                if ("/report-jobs".equals(path)
                        && "POST".equals(method)) {
                    byte[] requestBytes = exchange
                        .getRequestBody().readNBytes(8193);

                    if (requestBytes.length > 8192) {
                        send(exchange, 413, "text/plain",
                            "Request too large");
                        return;
                    }

                    String id = UUID.randomUUID().toString();
                    Job job = new Job(id);
                    jobs.put(id, job);
                    workers.execute(() -> work(job));

                    exchange.getResponseHeaders().set(
                        "Location", "/report-jobs/" + id
                    );
                    send(exchange, 202, "application/json",
                        "{\"jobId\":\"" + id
                        + "\",\"state\":\"QUEUED\","
                        + "\"statusUrl\":\"/report-jobs/"
                        + id + "\"}");
                    return;
                }

                if (path.startsWith("/report-jobs/")
                        && "GET".equals(method)) {
                    String id = path.substring(
                        "/report-jobs/".length()
                    );
                    Job job = jobs.get(id);

                    if (job == null) {
                        send(exchange, 404, "text/plain",
                            "Job not found");
                        return;
                    }

                    String result =
                        "SUCCEEDED".equals(job.state)
                        ? ",\"result\":{\"url\":\"/reports/"
                          + id + "\"}"
                        : "";

                    send(exchange, 200, "application/json",
                        "{\"jobId\":\"" + id
                        + "\",\"state\":\"" + job.state
                        + "\",\"progress\":{\"percent\":"
                        + job.percent + "}" + result + "}");
                    return;
                }

                if (path.startsWith("/reports/")
                        && "GET".equals(method)) {
                    String id = path.substring(
                        "/reports/".length()
                    );
                    Job job = jobs.get(id);

                    if (job == null
                            || !"SUCCEEDED".equals(job.state)) {
                        send(exchange, 404, "text/plain",
                            "Result not ready");
                        return;
                    }

                    send(exchange, 200, "text/csv",
                        "report_id,total\n" + id + ",123\n");
                    return;
                }

                send(exchange, 404, "text/plain",
                    "Unknown route");
            } finally {
                exchange.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(4)
        );
        server.start();

        System.out.println(
            "Listening on http://127.0.0.1:8094"
        );
        // Stop with Ctrl+C after testing.
    }
}
```

Start the server:

```bash
java --add-modules jdk.httpserver ReportJobDemo.java
```

In another terminal, create a job:

```bash
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"reportType":"demo"}' \
  'http://127.0.0.1:8094/report-jobs'
```

The server returns `202` with a random `jobId`. Substitute the actual received value into these commands:

```bash
curl --silent --show-error --include \
  'http://127.0.0.1:8094/report-jobs/JOB_ID'

curl --silent --show-error --include \
  'http://127.0.0.1:8094/reports/JOB_ID'
```

On the first status call, the job may be `QUEUED` or `RUNNING`; a few seconds later it becomes `SUCCEEDED`. Before `SUCCEEDED`, `GET /reports/JOB_ID` returns `404` per this demo.

### Intentional Limitations of the Demo Server

- **Includes:** fast `202`, job ID, background worker, GET polling, and report appearing only after `SUCCEEDED`.
- **Lacks:** persistence, auth, user/tenant scoping, idempotency, request JSON validation, retries, leases, TTL, rate limiting, bounded queues, and cancellation API.
- `ConcurrentHashMap` lives in RAM; restarting the server loses state. Every new request creates a new ID even for identical payloads.
- `newFixedThreadPool` has an unbounded waiting queue relative to job policy; real systems need admission control/bounded queues.
- The CSV output here is dummy data to observe protocol behavior, not a real report export.
- The demo binds strictly to **`127.0.0.1`**; never expose it to the Internet or handle sensitive data with it.

To promise durable acceptance, **persist job/intent state and safely handle enqueuing/recovery before returning `202`**; an in-memory demo cannot do that.

## 16. HTTP Caller Timeouts Differ from Job Lifecycle

A good design separates multiple clocks:

| Timer/deadline | Scope | On expiry |
|---|---|---|
| **Submit request timeout** | POST submitting job → receiving 202 | Client does not know if job was accepted; must reconcile |
| **Polling GET timeout** | Single status GET | No status received this time; job may still run |
| **Observation deadline** | Watch screen → stops waiting | UI stops polling; does not auto-cancel job |
| **Queue wait deadline** | Enqueue → worker starts | Job may go stale before running |
| **Execution deadline** | Worker → completion per policy | Job must end / enter failure/recovery |
| **Result retention** | Completion → result expires/archived | Download URL may vanish without altering job history |

Illustrative example:

```text
POST timeout:              3 s
Each GET status timeout:   2 s
UI observation deadline:  60 s
Queue wait cap:           30 s
Worker execution cap:     90 s
Result retention:         24 h
```

A 90-second job **does not have to fail** when the user closes the UI at 60 seconds, if it is an **independent background job**. Conversely, work that becomes worthless once the caller leaves can use a **cancel-on-disconnect** contract, provided side-effect safety holds.

### Uncertain Acceptance When the `POST` Itself Times Out

If the client times out right while the server is persisting the job, the server may have saved it while the `202` response never returned. **Do not generate a new key** and blindly re-POST; use a stable operation ID/idempotency or key-based lookup endpoint.

### Status `GET` Timeout Does Not Make the Job `FAILED`

A `GET /report-jobs/{id}` timeout means **the caller lacks a fresh status**, not that the worker flipped from `SUCCEEDED` to `FAILED`. Keep the ID, poll again within bounds, and show "Unable to refresh progress yet."

## 17. Workers: Retries, Leases, and Durable Queues

Even if the client never retries, a worker can still receive the same job multiple times after a crash:

```text
API writes job-874 → QUEUED
Worker A claims job → RUNNING
Worker A finishes writing file
Worker A crashes before updating SUCCEEDED
Lease expires, queue redelivers
Worker B may re-run job-874
```

So you need more than an in-RAM `if (state == RUNNING)`:

1. **Durable job ID and state** so restarts do not lose work.
2. **Visibility timeout/lease** so another worker can recover if the current one dies.
3. **Fencing token/version** so a slow stale worker cannot overwrite newer results.
4. **Idempotent output** with deterministic filenames/manifests and atomic publish once fully written.
5. **Bounded retries + backoff/jitter**, separating transient errors from permanent errors.
6. **Unique keys** on duplicate client submits and worker deduplication if the broker redelivers events.
7. **Job deadlines/resource quotas** so CPU/DB/queues are not held forever.

### Transactional Outbox

If the API writes a job to a DB and needs to publish an event to a message broker, one architectural pattern is:

```text
Within one DB transaction:
    INSERT job state=QUEUED
    INSERT outbox event=JobAccepted
    COMMIT

Outbox publisher:
    send event through broker
    retry until ACK

Worker:
    dedup event/job ID
    safely claim job
    write final result
```

An outbox prevents the **DB saved the job while the event was lost** gap between two non-atomic steps. The publisher can still redeliver, so workers must be idempotent; never infer "exactly-once delivery" from an outbox alone.

### Overload and Admission Rejection

If the system cannot accept more work per policy, it can return:

- `429 Too Many Requests` when caller exceeds quota/rate limit.
- `503 Service Unavailable` when queue/worker capacity is unavailable.
- `413 Content Too Large` when request exceeds size limit.
- `400`/`422` for invalid input per contract.

Never return `202` and then **silently drop the job** when the queue is full. Accepting under a durable contract requires persisting the job and providing tracking/recovery.

## 18. Cancelling a Job Is Not Cancelling Polling

Closing a page or clicking "Stop watching" usually only makes the browser **stop calling GET status**. The worker can keep running. To cancel **business work**, provide a dedicated endpoint:

```http
POST /report-jobs/job-874/cancel HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server may reply:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-874

{"jobId":"job-874","state":"CANCELLING"}
```

The client keeps calling `GET /report-jobs/job-874` to learn whether the job became `CANCELLED` or **already `SUCCEEDED` before cancel arrived**. `202` on the cancel endpoint only means **cancel request accepted**, not that the task stopped.

### Race Between Cancel and Commit

```text
Worker finishes + commits result
User sends POST /cancel
Server sees job is already SUCCEEDED
→ Must NOT falsely report CANCELLED
```

If the job already caused external side effects, late cancellation may need **compensation** with its own state, because cancelling an HTTP stream cannot undo a commit.

### Repeated Cancel Requests

A cancel request can also lose its response. The API should specify **idempotency for cancelling the same job**, handling repeated requests without creating new side effects. Use atomic state transitions and ownership checks so wrong jobs are never cancelled.

**Never use GET to trigger cancel side effects**: GET has safe semantics and can be prefetched/cached. Use POST/DELETE or another contract-appropriate method with authentication/authorization.

## 19. Securing Status, Result, and Cancel Endpoints

A `jobId` can be guessed or leaked in URLs, logs, or browser history. **Knowing an ID does not grant permission to view or cancel work.**

A financial report job can contain personal or organizational data. Protect at least:

| Area | Risk | Mitigation |
|---|---|---|
| `POST /report-jobs` | Caller submits overly costly or unauthorized jobs | Authentication, authorization, quotas, and input validation |
| `GET /report-jobs/{id}` | Others guess ID to read status/metadata | Verify owner/tenant on every GET |
| `POST /report-jobs/{id}/cancel` | Caller cancels someone else's job | Dedicated authorization for cancel action |
| `GET /reports/{id}` | Result file contains sensitive info | Access control separate from job status, short-lived signed URLs |
| `statusUrl` in response | Redirects client/backend to untrusted host | Allowlist origin/path, never forward tokens blindly |
| `Idempotency-Key` | Key leaked or reused across tenants | Tenant-scope, validate, protect key and retention |
| Detailed status/errors | Leaks table names, queries, internal paths | Return safe error codes, keep stack traces in protected logs |
| Cache/CDN | Serves one user's status to another | `Cache-Control`, partition by auth, review CDN behavior |
| Polling | DDoS/rate amplification | Rate limits, intervals, concurrency quotas, backoff |

### Never Rely on UUIDs as Authorization

An unguessable UUID reduces random-guessing risk, yet **never replaces access control**. The server must verify which tenant the caller belongs to, whether they have permission to create/read/cancel reports, and which data sources the file contains.

### Signed URLs Can Expire Even After Job Success

If the status resource returns `result.url` as a short-lived signed URL, a user may see `SUCCEEDED` and click Download an hour later only to get `403`/expired error. That does not turn the completed job into `FAILED`. The API should provide a way to **obtain a fresh URL** via an authenticated endpoint, or clearly document result TTL.

Never log full query strings of signed URLs, bearer tokens, cookies, or sensitive report data. Use `jobId` and safe trace references for diagnostics.

### CSRF and State-Changing Actions

If a web app uses cookie authentication, `POST /report-jobs` and `POST /cancel` must include **CSRF protection** per your auth/site architecture. A status GET being safe does not mean GET skips authorization.

## 20. Multi-Layer Observability: Separating "Accepted" from "Finished"

A long-running job system needs **tracing by operation ID** across distinct HTTP requests and workers.

Illustrative log example:

```text
client:
  operation_id=req-7c2a
  submit_http_status=202
  job_id=job-874
  submit_elapsed_ms=240
  observation_state=RUNNING
  poll_attempt=3

api:
  request_id=http-101
  operation_id=req-7c2a
  job_id=job-874
  acceptance_persisted=true
  response_status=202
  queue_name=reports
  enqueue_elapsed_ms=18

worker:
  job_id=job-874
  worker_attempt=1
  state=SUCCEEDED
  queue_wait_ms=1150
  execution_ms=8750
  output_resource=r-874
  output_bytes=1520000
```

This is a **custom log schema**, not standard HTTP headers. Each `GET status` HTTP request has a new `request_id` yet should retain the **old `jobId`/`operation_id`** to link records across polls.

### Key Metrics

| Metric | Question answered |
|---|---|
| `submit_latency_p50/p95/p99` | Is POST acceptance fast enough per SLO? |
| `accepted_jobs_total` | How many jobs were actually accepted? |
| `enqueue_failures_total` | Are tasks failing right at acceptance? |
| `queue_depth` / `queue_wait_duration` | Is the queue backing up or starving for workers? |
| `worker_execution_duration` | How long does generating the report take? |
| `job_success/failure/cancel_rate` | Business processing quality |
| `job_age_by_state` | Are `QUEUED`/`RUNNING`/`UNKNOWN` jobs lingering abnormally? |
| `job_retry_attempts` | Is there a worker retry storm? |
| `status_poll_rate` | Is the GET status endpoint overloaded? |
| `client_observation_timeout` | How often did the UI time out watching while the job kept running? |
| `result_download_success` | Did files download completely after job completion? |

**Do not sum nested latencies** like client total + gateway request + DB span as a single total latency. For async jobs, **submit latency**, **queue wait**, **worker execution**, **status visibility lag**, and **download duration** are separate phases.

### Diagnosing Stuck Jobs

If `state=RUNNING` persists too long:

1. Is the worker's heartbeat/lease still alive?
2. Is the worker waiting on DB, an external API, or file upload?
3. Is the execution deadline actually enforced?
4. Did the worker crash without its state being reclaimed?
5. Is there a deadlock/lock wait or unavailable output storage?
6. Is an old worker still writing after losing its lease?
7. Was the output created while the state update failed?
8. Can reconciliation verify the output and repair state safely?

A `GET status` returning `200` does not mean the whole system is healthy: the status service can stay up while workers stop draining the queue.

## 21. Polling, SSE, WebSockets, and Webhooks: Choosing a Tracking Channel

`202` only defines acceptance for processing; **it does not require polling as the completion notification mechanism**.

| Mechanism | Advantages | Trade-offs |
|---|---|---|
| **GET polling** | Simple, friendly to HTTP/caches/auth, easy resume via `jobId` | Many requests if interval is too short |
| **Conditional GET/ETag** | Saves body bytes when state unchanged | Still issues HTTP requests; needs proper cache validators |
| **Long polling** | Reduces empty polls by waiting for event or timeout | Long-held requests hit proxy/read timeouts, quotas |
| **Server-Sent Events (SSE)** | Server pushes state over an HTTP response stream | Needs reconnect, heartbeat, buffering, and auth handling |
| **WebSocket** | Continuous bidirectional channel | More complex connection, state, auth, and reconnect handling |
| **Webhook** | Great for backend-to-backend: server calls back on finish | Needs receiver endpoint, signatures, retries, idempotency, replay protection |

### SSE Example Purely for **Tracking**, Without Changing `202` Semantics

Client POSTs and gets a job ID:

```text
POST /report-jobs → HTTP 202, jobId=job-874
GET /report-jobs/job-874/events → stream text/event-stream
```

Server sends:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: progress
data: {"jobId":"job-874","state":"RUNNING","percent":40}

event: completed
data: {"jobId":"job-874","state":"SUCCEEDED"}

```

This `text/event-stream` response can run long, so **do not force the same short deadline as a small JSON GET** onto stream completion; use setup, idle heartbeat, and stream-lifetime policies instead. Proxy buffering can trap heartbeats, so inspect streaming configs.

Neither SSE nor WebSockets **replace a durable status resource**: if the client drops offline right when `completed` is sent, reconnecting still needs `GET /report-jobs/job-874` to inspect the final state.

### Webhooks Can Also Arrive Twice

A server sending a "job succeeded" webhook that misses an acknowledgment may resend the same event. Receivers need **event IDs, signature verification, timestamp/replay protection, idempotency, and retry policies**. Never assume webhooks are delivered exactly once.

## 22. Common Failure Scenarios in the `202` Lifecycle

| Stage | Scenario | Understanding and action |
|---|---|---|
| Submit | POST times out before receiving 202 | **`UNKNOWN` acceptance**; look up by operation key or retry same key per contract |
| Submit | Server returns 202, yet queue persist fails | Bug in durable contract implementation; needs recovery/alerting |
| Submit | Re-POSTs same key with different payload | Reject conflict per idempotency contract |
| Queue | Job sits `QUEUED` past SLA | Check queue depth, workers, and queue wait deadline |
| Running | Worker crashes mid-upload | Retry/reconcile, commit only complete outputs |
| Running | One job run twice by workers | Leases/fencing/dedup and idempotent outputs |
| Polling | Status GET times out | **Not job `FAILED`**; bounded GET retry |
| Polling | Status GET returns `200` + `FAILED` | Status endpoint succeeded, job ended in error |
| Polling | Status GET returns `304` | No new body; use valid cached representation |
| Polling | Status GET returns `429` | Slow down and back off per policy |
| Polling | Status GET returns `404` right after `202` | Check consistency/ACL/routing; do not immediately spawn a new job |
| Completion | Job `SUCCEEDED`, yet file GET gets `403` | Check auth/signed URL expiry; job may still be `SUCCEEDED` |
| Completion | Result GET returns `200`, body truncated | Download incomplete; do not change job state to `FAILED` |
| Cancel | Client closes tab | Usually stops watching only, worker keeps running |
| Cancel | `POST /cancel` returns `202` | Cancel request accepted, not yet confirmed `CANCELLED` |
| Retention | Job status expires and returns `410` | Understand TTL contract, do not guess old outcome |
| Redirect | `303` to result | Follow redirect chain and verify final `Content-Type`/status |

### `202` Can Be Lost on the Network

The case where the server persisted the job, sent `202`, and the connection reset is critical. From the client's perspective, this **looks identical** to an unaccepted POST without an operation key/status lookup. For expensive workloads, handling **ambiguous acceptance** is just as vital as tracking the worker.

### Never Use Polling GET's HTTP Status as Business State

Example:

```text
GET /report-jobs/job-874
HTTP 200
body: {"state":"FAILED"}
```

Here **the HTTP GET completed successfully**, yet **the job failed**. Monitoring that counts only HTTP 5xx will miss thousands of `FAILED` jobs. Emit separate metrics per business state.

## 23. Practicing with `curl`: From Creating a Job to Downloading the Result

Assume the Java demo `ReportJobDemo` is running on `127.0.0.1:8094`.

### Step 1 — Create Job

```bash
curl --silent --show-error --include \
  --max-time 3 \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"reportType":"demo"}' \
  'http://127.0.0.1:8094/report-jobs'
```

Verify in the response:

- HTTP status is `202 Accepted`.
- `Location: /report-jobs/JOB_ID` is present.
- Body contains `jobId` and `state: QUEUED` (or the state when the server built the response).
- No report file is inside the `202` response body.

### Step 2 — Poll Status

Replace `JOB_ID` with the real value from step 1:

```bash
curl --silent --show-error --include \
  --max-time 3 \
  'http://127.0.0.1:8094/report-jobs/JOB_ID'
```

Call again after a few seconds. Read the **`state` field** in JSON, not just HTTP status `200`.

### Step 3 — When `SUCCEEDED`, Download Result

```bash
curl --silent --show-error --include \
  --max-time 5 \
  'http://127.0.0.1:8094/reports/JOB_ID'
```

The demo returns a small CSV, `Content-Type: text/csv`. For large files in production, use streaming, partial-file protection, ETag/Range, and integrity checks if provided by the contract.

### Step 4 — Test Caller-Side Timeout

```bash
curl --silent --show-error \
  --max-time 0.001 \
  --write-out 'exit=%{exitcode} http=%{http_code}\n' \
  'http://127.0.0.1:8094/report-jobs/JOB_ID'
```

The ultra-short timeout only observes local timeouts; behavior varies by machine and scheduling, so exit 28 is not guaranteed every run. When curl expires, exit code is typically **28**, while `http=000` indicates no applicable HTTP status at failure time. That **does not automatically make the job `FAILED`**.

**Curl exit codes differ from HTTP statuses:** `curl exit 22` happens when `--fail-with-body` triggers on HTTP 4xx/5xx; yet `202` or `200` are **wire response statuses**. `200` on status GET can still carry a `FAILED` job in the body.

### Step 5 — Observe Demo Lacking Idempotency

Sending a second `POST` with the same payload to the demo creates a **different job ID**, because the demo **does not support `Idempotency-Key`**. This demonstrates the risk of spawning duplicate jobs if a POST loses its response and the caller retries uncontrollably.

Test only on localhost or authorized sandboxes. Never turn exercises into scripts creating heavy jobs against production services.

## 24. Checklist for an Operable `202` API Design

Before shipping to production, verify:

- [ ] `202` is returned only once the job **is durably accepted per contract**; never silently drop jobs.
- [ ] Response returns a stable, queryable **job ID and status URL**.
- [ ] API documents `state`, terminal states, errors, and progress semantics.
- [ ] Status GET enforces tenant-scoped authentication/authorization.
- [ ] Client polling uses intervals, jitter, budgets, and `429`/`503` handling.
- [ ] `Retry-After` on 202/200 is documented as a **contract polling hint** if used.
- [ ] Caching/ETag/304 are controlled; never let stale state break UX.
- [ ] POST submission has an **idempotency contract** for lost `202` responses.
- [ ] Queue/DB state is durable with recovery across API/worker restarts.
- [ ] Workers have leases, dedup/fencing, bounded retries, and separate deadlines.
- [ ] Quotas/bounded queues/admission control prevent overload.
- [ ] Output is completely written before marking `SUCCEEDED`.
- [ ] Status resources and result resources have **separate TTL/retention**.
- [ ] Explicit **business cancellation** exists, distinct from stopping polling/closing tabs.
- [ ] Cancel/finish races use atomic state transitions, never falsely reporting `CANCELLED`.
- [ ] Redirects, signed URLs, HTTP media types, and file integrity are verified.
- [ ] Traces span submit → queue → worker → status → download.
- [ ] Users clearly see **processing / unconfirmed / completed / failed**.
- [ ] Never log bearer tokens, signed URLs, or sensitive report data.

## 25. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| `202 Accepted` = job succeeded | Shows false success to user | Read terminal business state |
| Holding POST connection until file finishes | Still hits proxy/client timeouts | Return `202` early, process in background |
| Using one `fetch` Promise for minutes | No status resource/recovery | POST accept + GET status |
| Status GET `200` means report is ready | `200` only means GET succeeded | Read `state`/`result` |
| Returning `202` before persisting job without recovery | Job lost on server crash | Durable acceptance/queue |
| Generating a fresh key on each POST retry | Multiple jobs with same content | Stable operation key/idempotency |
| Polling continuously with no delay | Overloads status endpoint | Intervals, jitter, `Retry-After`, quotas |
| Ignoring `429` | Rate limits and retry storms | Appropriate backoff |
| Calling `response.json()` on `304` | `304` carries no new body | Reuse valid cached representation |
| Long caching of status without revalidation | UI stuck showing `RUNNING` | `no-store` or proper validators |
| Client poll timeout marks job `FAILED` | Confuses network with business state | Continue bounded lookups |
| Closing tab means cancelling job | Worker may keep running | Dedicated cancel API |
| Cancel API returning `202` means stopped | May still be `CANCELLING` | Track until terminal state |
| Using GET to cancel jobs | Violates safe semantics | POST/DELETE per contract |
| Worker retries without fencing | Stale worker overwrites new result | Leases/versions/fencing tokens |
| Job result URL exposed cross-tenant | Data breach | Authorization and scoped URLs |
| Job `SUCCEEDED` yet truncated file treated complete | Corrupt file | Verify download completeness |
| No retention on statuses and results | Data exposure, unbounded storage growth | TTL and deletion policies |
| Counting only HTTP 5xx | Misses `FAILED` jobs inside HTTP 200 | Separate business-state metrics |
| Assuming `Location` is mandatory on every `202` | Broken contract assumptions | Document status discovery explicitly |

## 26. Self-Check Exercises

**Question 1.** Server accepts a report request and returns `202 Accepted`. Is the CSV file guaranteed to have been created successfully?

**Answer:** No. `202` indicates the request was accepted for processing; work may not have started yet or may fail later.

**Question 2.** Why provide `GET /report-jobs/{id}` instead of asking clients to hold one POST connection open for several minutes?

**Answer:** A status resource decouples job lifecycle from a single HTTP request/connection, enabling tracking, resuming after network drops, and avoiding initial-request proxy timeouts.

**Question 3.** `GET /report-jobs/job-874` returns HTTP `200` with `{"state":"RUNNING"}`. Is the report finished?

**Answer:** No. The HTTP status GET succeeded, yet the job is still `RUNNING`.

**Question 4.** `POST /report-jobs` returned `202`, yet the response was lost. Should the client immediately generate a new key and re-POST?

**Answer:** No. The server may already have created the job. Use the same operation key and idempotent lookup/retry contract to avoid duplicates.

**Question 5.** Does `Retry-After: 3` in a `202` response force every HTTP client to automatically wait 3 seconds and GET?

**Answer:** No. Using it as a polling hint is an API contract choice; HTTP `202` does not mandate a universal polling schedule.

**Question 6.** Status resource uses ETag and returns `304 Not Modified`. Should the client call `response.json()` on the `304` body?

**Answer:** No. `304` carries no new body; use the valid cached representation and maintain the polling schedule.

**Question 7.** Does `Cache-Control: no-cache` mean the response cannot be stored in any cache?

**Answer:** No. `no-cache` requires revalidation before reuse per HTTP caching; `no-store` forbids storing per its semantics.

**Question 8.** Client polls for 60 seconds and hits its observation deadline. Must the worker stop?

**Answer:** No. Observation deadline belongs to the client/UI, separate from execution deadline and business job cancellation.

**Question 9.** Status GET returns `404` right after POST received `202`. Is it certain the job never existed?

**Answer:** No. It could be consistency lag, routing/ACL, or contract bugs. Never immediately create a new job before reconciling.

**Question 10.** `GET /report-jobs/{id}` returns HTTP `200` with `{"state":"FAILED"}`. Which metrics should be recorded?

**Answer:** HTTP status GET request succeeded; **job state failed**. Dedicated business-state failure metrics are needed, not just HTTP 5xx counters.

**Question 11.** Two workers pick up a job because a lease expired. Which mechanism prevents the stale worker from overwriting newer state?

**Answer:** Atomic claim and fencing tokens/versions at commit, along with idempotent output/deduplication.

**Question 12.** A job `SUCCEEDED`, yet its signed download URL expired. Should the job transition to `FAILED`?

**Answer:** Not automatically. The job finished generating the result; issue a fresh URL or signal download-authorization expiry per contract.

**Question 13.** Server returns `202` before writing the job to storage, then crashes. What is the risk?

**Answer:** The client believes the request was accepted while the job may not exist. Durable acceptance or a recovery contract is needed before `202`.

**Question 14.** Client wants to cancel a job. Should `GET /report-jobs/job-874/cancel` mutate state?

**Answer:** No. GET has safe semantics. Use POST/DELETE or a contract-appropriate method with authorization.

**Question 15.** Cancel endpoint returns `202` with `CANCELLING`. Can the UI immediately display "Cancelled"?

**Answer:** No. Wait for confirmed `CANCELLED`; the job may already have `SUCCEEDED` before cancellation arrived.

**Question 16.** Why check owner/tenant on `GET /report-jobs/{id}` even if the ID is a UUID?

**Answer:** Hard-to-guess UUIDs do not replace authentication/authorization. Statuses and results may contain sensitive data.

**Question 17.** When a polling GET request times out, should the app resend the job-creation POST?

**Answer:** No. A status GET timeout does not prove the job failed or disappeared; keep `jobId` and retry GET within bounds.

**Question 18.** Is `Location` mandatory on every `202` response?

**Answer:** No. `Location`/`statusUrl` is a useful contract design, not a mandatory property of all `202` responses.

**Question 19.** An endpoint returns `303 See Other` to the file once the job finishes. What must the client check?

**Answer:** Redirect chain, allowed final URL, method, status, and `Content-Type`; never blindly parse the final response as status JSON.

**Question 20.** Why should SSE or webhooks still pair with a durable status resource?

**Answer:** Clients or webhook consumers can miss events while offline; status GET enables recovery and terminal-state verification.

**Question 21.** During report generation, the worker finishes writing the file and then crashes before updating status. Should a new report immediately be generated under a different ID?

**Answer:** Not automatically. Reconcile output by `jobId`, deduplicate, and recover, re-running only when safe.

**Question 22.** When downloading a report, the client gets HTTP `200` and then the connection resets mid-file. Does the `SUCCEEDED` job automatically become `FAILED`?

**Answer:** No. Report generation may still have succeeded; the **download transfer** is incomplete and can be retried/resumed per contract.

## Key Takeaways

- **`202 Accepted` means accepted for processing, not completed.** The request may not have started yet and may still fail later.
- Separate **submit request**, **job status**, **result resource**, and **cancel operation**; each has its own URL, method, HTTP statuses, and deadlines.
- `GET status` can return `200 OK` with `state=RUNNING` or `FAILED`. **The HTTP status of a lookup differs from the business state of the job.**
- Read `jobId`/`statusUrl`, poll with **intervals, contract `Retry-After`, backoff/jitter, quotas, and observation deadlines**; stop on terminal states.
- If status supports **ETag/`304`**, do not parse a `304` body; distinguish `Cache-Control: no-cache` from `no-store`.
- **A timed-out submit POST may already have created the job.** Use a stable operation key and idempotency contract; never spawn duplicate jobs unconditionally.
- **Durable acceptance** must be designed in: persist/queue/recover before confirming `202` per contract. Workers need safe leases, fencing, dedup, and retries.
- **Stopping watching is not cancelling the job.** A cancel endpoint may return `202`, yet you still need confirmation of actual `CANCELLED` state.
- Protect status, cancel, and result endpoints by user/tenant; never let `jobId`, `Location`, or signed URLs leak data.
- Job `SUCCEEDED` does not guarantee **the file downloaded completely** on the client. Downloads still require framing, media type, and integrity checks.

### References

- [RFC 9110 — HTTP Semantics: 202 Accepted, 200/201/204/303, Location, Retry-After, safe/idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Cache-Control, ETag, conditional validation](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 streams](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 streams](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — HTTP 202 Accepted](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202)
- [MDN — Retry-After](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Retry-After)
- [MDN — Conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [curl — manpage](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
