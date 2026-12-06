# 202 Accepted: Accepted for Processing, Completion Not Yet Confirmed

In HTTP, a request may be **accepted by the server for processing** while the actual processing still lies ahead. In that case, the **`202 Accepted`** status code tells the client that the request has been received for processing, **is not yet finished**, and the final outcome **may succeed or fail**. This status belongs to class **`2xx` (Successful)**, yet "successful" here describes only **accepting the request at the time of response**, without promising that the task will complete.

This topic belongs to the **Status Codes** chapter in HTTP request–response fundamentals. To interpret `202` accurately, inspect **URL, method, status code, request/response headers, body, HTTP version, and connection** together. In particular, `202` frequently appears in asynchronous processing systems: generating large reports, transcoding videos, batch data processing, file imports, or executing multi-step workflows.

> **Keep in mind first:** `202 Accepted` means **"The processing request was received, outcome not yet confirmed,"** not "The task is done" and not "The task is guaranteed to succeed."

## 1. Standard Semantics of `202 Accepted`

Under HTTP semantics (RFC 9110), `202` indicates that the request has been **accepted for processing**, but processing **has not been completed**. The request might eventually be acted upon or **might not be acted upon**; during later processing, the system may still decide not to carry out the task.

A `202` response might look like this:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json; charset=utf-8
Location: /api/operations/job-742
Cache-Control: no-store

{
  "operationId": "job-742",
  "state": "queued",
  "statusUrl": "/api/operations/job-742"
}
```

Here, the **`202` status code** alone confirms that the server accepted the request for processing; the JSON fields and `Location` header **are contract choices of this illustrative API**, not mandatory fields in every `202` response.

Important consequences:

- **No final business result yet:** a report export may not exist yet, even though the server just returned `202`.
- **May fail later:** a queue could fill up, a background worker could error, data could violate a rule in a later step, or a user could cancel the task.
- **No built-in final notification mechanism:** HTTP does not predefine a way for the server to "send a second final status code" for the **same request** after the `202` response ends. The client needs a separate tracking protocol: polling, webhooks, SSE, WebSockets, or an equivalent mechanism defined by the API contract.
- **`202` may contain a body:** `202` does not forbid a body; the body should describe the current situation and explain how to check progress if the server supports it.
- **Not a redirect:** even when the response includes `Location`, the client does not automatically follow it by default as with `301`, `302`, or `303`.

### Why Does It Still Belong to Class `2xx`?

Within `2xx`, "success" takes several forms. `200 OK` usually indicates request execution succeeded per the method; `201 Created` indicates one or more resources were created; `204 No Content` indicates successful execution without sending a body; **`202 Accepted` only indicates that the server accepted processing**. The status code expresses the **request's processing stage**, not a guarantee that an asynchronous business operation has completed.

## 2. Practical Example: Requesting a Large Report Export

Suppose a user clicks **Export 12-month report**. Aggregating millions of records can take several minutes. If the server forced the client to keep the HTTP connection open until completion, timeouts could occur in browsers, proxies, or load balancers. One design pattern is **decoupling request acceptance from job execution**.

### Step 1 — Client Sends the Export Creation Request

```http
POST /api/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "report": "sales",
  "from": "2026-01-01",
  "to": "2026-12-31",
  "format": "csv"
}
```

`POST` fits because the client asks the server to start a job using parameters in the body. `Content-Type` says the client is **sending JSON**; `Accept` says the client wants to **receive JSON** if the server has a matching representation.

### Step 2 — Server Accepts the Request, Returning `202` Early

```http
HTTP/1.1 202 Accepted
Location: /api/operations/exp-742
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "queued",
  "statusUrl": "/api/operations/exp-742",
  "message": "The request has been accepted for processing."
}
```

The server recorded the job or tracking info per the API design; **the final CSV file probably does not exist yet**. In this example, `Location` points to the job-tracking resource, while `statusUrl` repeats the same info in the body for client convenience. **There is no standard requirement forcing `202` to include both**. An API might only return a URL in the body or use another tracking mechanism.

### Step 3 — Client Checks Progress via a New Request

```http
GET /api/operations/exp-742 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json

```

The server returns the **status of the job resource**, for example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "running",
  "progressPercent": 65
}
```

`200` here **does not mean the report is finished**. It only says the `GET` request to the **job-tracking** resource succeeded. To know whether the report is done, inspect the `state` field per the API contract. Some APIs return `202` even while polling status; that is a design choice, **not a mandatory HTTP rule**.

### Step 4 — A Later Polling Request Shows Completion

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "succeeded",
  "resultUrl": "/api/report-exports/files/exp-742.csv"
}
```

The client uses `resultUrl` to send **a new request**, for example:

```http
GET /api/report-exports/files/exp-742.csv HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: text/csv

```

```http
HTTP/1.1 200 OK
Content-Type: text/csv
Content-Disposition: attachment; filename="sales-2026.csv"

month,revenue
01,1000
02,1200
```

Only at this point does the report resource actually have downloadable content. **The `202` from the initial request does not replace the `200` from the file-download request**.

### Diagram of the Full Journey

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as HTTP API
    participant Q as Queue/Worker
    C->>A: POST /api/report-exports
    A->>Q: Record job and schedule processing
    A-->>C: 202 Accepted + statusUrl
    Q->>Q: Process in background
    C->>A: GET /api/operations/exp-742
    A-->>C: 200 OK + state=running
    Q->>Q: Finish generating CSV file
    C->>A: GET /api/operations/exp-742
    A-->>C: 200 OK + state=succeeded + resultUrl
    C->>A: GET /api/report-exports/files/exp-742.csv
    A-->>C: 200 OK + CSV content
```

This diagram shows **one illustrative architecture**, not a mandatory HTTP requirement: an API might not use a queue, might return tracking URLs differently, or might proactively send a callback when the job finishes.

## 3. Task States: HTTP Status vs. Business State

This is the most important point when designing asynchronous APIs: **HTTP status** describes the outcome of the **current HTTP request**, whereas **job state** describes the progress of work that can span multiple requests.

| Exchange | HTTP Status | State in Body | Interpretation |
|---|---|---|---|
| Submit export request | `202 Accepted` | `queued` | Request received, report not yet finished |
| Check shortly after | `200 OK` | `running` | Status query succeeded, job is running |
| Check again | `200 OK` | `succeeded` | Status query succeeded, job produced a result |
| Check a failed job | `200 OK` | `failed` | Status query succeeded, **job failed** |
| Download file afterward | `200 OK` | Not necessarily JSON | File resource retrieved successfully |

A common state machine:

```mermaid
flowchart TD
    A[accepted / queued] --> B[running]
    B --> C[succeeded]
    B --> D[failed]
    A --> E[cancelled]
    B --> E
    A --> D
```

State names like `queued`, `running`, `succeeded`, `failed`, and `cancelled` **are defined by the API**, not standard HTTP codes. Clearly document valid state transitions, whether cancellation is supported, and when and for how long final states are retained.

### Task Failing After Receiving `202`

For example, a worker reads data and discovers the report source is unavailable. The status-check request can still succeed at the HTTP layer:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "failed",
  "error": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "Unable to read data source to generate the report."
  }
}
```

**There is no contradiction** between `200` (status read succeeded) and `failed` (the job failed). Likewise, the earlier `202` was still valid because the server accepted the request at receipt time. If an API chooses to return HTTP `4xx`/`5xx` to represent certain errors when reading status or fetching results, it must document that separate contract; do not assume every failed job returns `500` on the status-tracking request.

A status-tracking endpoint should return clear metadata for **ID, state, last-updated timestamp, result or failure reason**, while limiting sensitive details. Avoid forcing clients to infer completion simply because a queue record disappeared.

## 4. Distinguishing `202` from Related Codes

| Code | What Is Confirmed | How It Differs from `202` |
|---|---|---|
| **`200 OK`** | The current request was processed successfully per method semantics | With a `GET` monitor, `200` may just say **querying progress** succeeded; for completed actions, `200` can return the final result |
| **`201 Created`** | One or more resources **have been created** | `202` does not commit that final processing finished; `201` confirms the stated resource was actually created |
| **`204 No Content`** | Request completed successfully, no response body | `202` allows a body describing progress and **does not confirm completion** |
| **`102 Processing`** | Interim **`1xx`** notice that processing is continuing (WebDAV) | `102` is **not a final response**; `202` is the final response for the current request |
| **`303 See Other`** | Directs the client to retrieve another resource, usually via `GET` | A true redirect; `202` with `Location` **does not automatically** trigger a redirect |
| **`429 Too Many Requests`** | Request was rate-limited for sending too many requests | Server is rejecting or throttling the request, not saying it accepted it for processing |
| **`503 Service Unavailable`** | Service cannot currently handle requests, typically due to overload/maintenance | Does not mean the request entered the processing pipeline |
| **`504 Gateway Timeout`** | Gateway did not receive a timely response from upstream | Does not confirm whether the task was accepted or its final outcome; check hops and actual state |

### Can `201 Created` Be Used for a Running "Job"?

There is a subtle distinction: the **job resource** and the **job's output** are two different things. If `POST /jobs` successfully creates a job resource with its own ID and URI, the API **can** choose `201 Created` to indicate that the **job** resource was created, even though report generation is not finished yet. Another API might choose `202 Accepted` to emphasize that **processing the work request is not yet complete**.

What must be clear in the contract is: **what was created?** `201` must not be misunderstood as "the report export is definitely finished" if the server only created a job record. Nor should `202` be used to hide an error that was already determinable upon receiving the request.

### `202` Differs from `204` Even When the Server Sends No Body

A server might return:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store

```

This still means **the request was only accepted for processing**. Having no body does not turn it into `204 No Content`. However, clients will struggle to track the job if the API does not provide a URL, ID, or notification mechanism elsewhere. For long-running tasks, returning helpful tracking guidance is **recommended**.

## 5. Designing a Job-Tracking Resource

There is no single mandatory JSON shape or URI pattern for all APIs returning `202`. An easy-to-use contract can be built around the following components:

| Component | Required by HTTP? | Design Guidance |
|---|---|---|
| `operationId` | No | Stable ID for lookups and log correlation |
| `state` | No | Clear state names, documented terminal states |
| `statusUrl` | No | URL to `GET` status; requires proper access controls |
| `Location` | Not for `202` | May point to a related resource such as the status monitor; API docs should state its meaning |
| `resultUrl` | No | Only return once ready or as defined by the contract |
| `progressPercent` | No | Estimated progress only, not a completion time commitment |
| `error` | No | On failure, provide a stable error code and safe message |
| `expiresAt` or retention policy | No | State how long status/results remain available |

### Creating a Predictable Interaction Flow

An example contract:

1. **`POST /api/report-exports`:** validate request, authenticate, authorize, enqueue task, and return `202` with a job identifier.
2. **`GET /api/operations/{id}`:** return `200` with `state`; if still running, keep monitoring; if finished, fetch the result or inspect the error.
3. **`GET /api/report-exports/files/{id}`:** return the result resource once ready; format described via `Content-Type`.
4. **Optional `DELETE /api/operations/{id}` or another cancel endpoint:** server clearly defines whether cancellation is requested or completed, and which states can be cancelled.

If a job does not exist due to a wrong ID, the tracking endpoint can return `404 Not Found`. If the job used to exist but passed its retention period and the server knows this condition is permanent, `410 Gone` may fit. **Do not infer from every `404` that a job failed**: it could be a wrong URL, missing permissions, or a resource-hiding policy.

### Polling: How Often Should You Check?

**Polling** means the client periodically sends `GET` to learn whether work is finished. `202` imposes no universal polling interval. An API can publish guidance in docs or in the response body, for example:

```json
{
  "operationId": "exp-742",
  "state": "queued",
  "statusUrl": "/api/operations/exp-742",
  "pollAfterSeconds": 3
}
```

The `pollAfterSeconds` field is a **custom convention of this illustrative API**. The `Retry-After` header has standard semantics on certain responses such as `503` and `429`; if an API uses it to suggest a polling cadence alongside `202`, it must **document that convention explicitly** rather than treating it as a mandatory `202` rule.

Clients should set a **total timeout cap**, controlled intervals, **backoff** on transient errors, and stop immediately upon reaching a terminal state. If many clients poll concurrently, adding **jitter** (small random offset) helps avoid load spikes at exact intervals. Servers can choose SSE, WebSockets, or webhooks to reduce polling, while handling disconnects and notification channel authentication.

## 6. Handling `202` in a JavaScript Client

The JavaScript snippet below illustrates how a client distinguishes **HTTP request accepted** from **job completed**. The `state` and `statusUrl` fields follow the example API contract above; adjust them for your real API.

```js
const pause = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function createExportAndWait(payload) {
  // Step 1: submit the report export request.
  const response = await fetch('/api/report-exports', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json'
    },
    body: JSON.stringify(payload)
  });

  if (response.status !== 202) {
    throw new Error('Did not receive 202: HTTP ' + response.status);
  }

  // The example API promises a JSON body containing statusUrl.
  const accepted = await response.json();
  if (!accepted.statusUrl) {
    throw new Error('Missing statusUrl per API contract');
  }

  // Only allow same-origin tracking paths in this example.
  const monitorUrl = new URL(accepted.statusUrl, response.url);
  if (monitorUrl.origin !== new URL(response.url).origin) {
    throw new Error('Tracking URL is not same-origin');
  }

  // Step 2: check progress with a bounded loop.
  for (let attempt = 0; attempt < 20; attempt++) {
    await pause(2000);
    const check = await fetch(monitorUrl, {
      headers: { 'Accept': 'application/json' },
      cache: 'no-store'
    });

    if (!check.ok) {
      throw new Error('Unable to read status: HTTP ' + check.status);
    }

    const job = await check.json();

    if (job.state === 'succeeded') {
      return job.resultUrl;
    }
    if (job.state === 'failed' || job.state === 'cancelled') {
      throw new Error('Task ended with state: ' + job.state);
    }
    if (job.state !== 'queued' && job.state !== 'running') {
      throw new Error('Unknown task state: ' + job.state);
    }
  }

  throw new Error('Tracking timed out; final outcome undetermined');
}
```

This is an **abbreviated pedagogical example**: it omits `AbortController`, handling `429`/`503`, retries with backoff/jitter, authorization policies, and re-authentication; real applications must implement these per their SLA and API contract. The 20-attempt cap is merely illustrative and **does not prove the task failed** if attempts run out.

Core points of the algorithm:

1. **Check `response.status === 202`** on the initiating request.
2. **Extract the ID or tracking URL** from the response per contract.
3. **Send new requests** to track progress; inspect both HTTP status and business state.
4. **Only report success when the job state transitions to a terminal success state**, rather than when `202` arrives.
5. **Bound polling** and handle errors/disconnects.

### `fetch` and Connection Failures

`fetch()` normally **does not reject its Promise just because HTTP status is `400` or `500`**: the client must check `response.ok` or `response.status`. A Promise can reject when DNS/TLS/connection fails, is aborted, or is blocked by security policy. When the initiating request drops before receiving a response, the client **cannot know for sure whether the server accepted the task**; this is different from having received `202`.

Do not assume a client-side timeout means the server cancelled the job. A task may keep running even if the client stops polling, closes the tab, or loses connectivity, depending on the API contract.

## 7. Retries, Idempotency, and Preventing Duplicate Jobs

Suppose a client sends `POST /api/report-exports`. The server receives the request, enqueues the job, and prepares to return `202`, but the connection drops **before the client receives the response**. If the client immediately resends `POST`, the server may create **two identical export jobs**.

### Why Is This Hard?

- `POST` is **not idempotent by default** under HTTP semantics; repeating the same request can create duplicate jobs or side effects.
- `202` says the server accepted the request at response time; it **does not solve retry behavior after connection drops**.
- `GET` used for checking status is a safe method in principle; network errors during polling usually carry much less duplicate-business-effect risk than errors during job creation.

An API can support a client-generated **idempotency key** reused when resending **the same logical request**:

```http
POST /api/report-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 04c8a744-182f-495c-b710-a441ea102f1c

{"report":"sales","format":"csv"}
```

`Idempotency-Key` in this example only works if **the server declares and enforces an idempotency contract**. Do not assume simply adding this header makes the server automatically prevent duplicates. The server must define key scoping (per account/resource), retention duration, how to handle the same key with a different payload, and what response status to return for repeated requests.

On the server side, systems requiring high reliability should consider **durably persisting job state and queue enqueueing**, avoiding returning `202` and then losing the task on a crash. That is a system design requirement, **not a guarantee provided by the `202` code alone**.

## 8. Headers, Caching, and Content Negotiation with `202`

| Component | Purpose | Notes |
|---|---|---|
| `Location` (response) | Can point to a related resource, such as a tracking endpoint | In `202`, does not automatically cause client redirection like `3xx` |
| `Content-Type` (response) | Identifies the body's media type, e.g., `application/json` | `202` may have a body; client parses per media type and contract |
| `Accept` (request) | Client selects desired representation type | E.g., requesting JSON tracking metadata |
| `Content-Type` (request) | Indicates the format of the request body | Distinct from `Accept`; unsupported media types may yield `415` |
| `Cache-Control` | Controls storage/reuse of the HTTP response | Responses carrying progress data typically avoid stale caching, e.g., `no-store` |
| `Authorization` | Authenticates job creation/reading requests | Do not leak tokens or sensitive URLs in public logs |
| `Retry-After` | Has standard meaning on codes like `503`/`429` | Only treat as a polling hint for `202` if explicitly specified by the API |

### Can `202` Responses Be Cached?

`202` is **not a code cached by default via heuristic freshness** like some other codes. Whether a system can store and reuse a response depends on **method, headers, and HTTP caching rules**. For responses containing `operationId`, progress info, and user details, `Cache-Control: no-store` is a common practical choice to prevent clients or proxies from serving stale or out-of-context data.

The **`GET /api/operations/{id}`** endpoint should also have a clear caching policy: if a client receives a stale `queued` status from cache, it may think the job is stuck. `Cache-Control: no-store` or appropriate freshness/revalidation controls should be considered based on system needs.

### Does `202` Depend on the HTTP Version?

In HTTP/1.1, the response has a status line:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"state":"queued"}
```

In HTTP/2 or HTTP/3, code `202` is conveyed in the `:status` pseudo-header; the `Accepted` reason phrase is not transmitted like an HTTP/1.1 status line. **The semantics of `202` do not change**. Successfully sending a `202` response also **does not mean the connection must stay open** until the job finishes.

## 9. Inspecting with `curl`, Network, and Logs

You can test the flow using the sample commands below; `example.test` URLs are illustrative and must be replaced with working endpoints:

```bash
# 1. Send the export creation request; inspect status line and response headers.
curl -i -X POST \
  https://api.example.test/api/report-exports \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -d '{"report":"sales","format":"csv"}'

# 2. Use the actual ID or statusUrl returned in step 1.
curl -i -H 'Accept: application/json' \
  https://api.example.test/api/operations/exp-742

# 3. Once state is succeeded, retrieve the returned result URL.
curl -i -H 'Accept: text/csv' \
  https://api.example.test/api/report-exports/files/exp-742.csv
```

When reading the browser's Network tab or reverse proxy traces, cross-check:

- **Initiating request:** `POST` method, path, body, `Content-Type`, final status `202`.
- **Initial response:** `Location`/`statusUrl`, `Content-Type`, `Cache-Control`, `state` content if present.
- **Tracking requests:** subsequent `GET` calls, individual statuses, and current state payloads.
- **Result retrieval request:** final request to `resultUrl`, media type, and downloaded body.
- **Timing:** the `202` response can be fast even if background work takes minutes; measure **acceptance latency** and **job completion time** separately.

Logs should link the initial request to the job via `operationId` or a searchable correlation ID; do not confuse when the server sent `202` with when the worker completed.

### Distinguishing HTTP Timeouts from Job Timeouts

If a gateway returns `504 Gateway Timeout`, the client did not receive a successful `202` on that request. However, **you cannot conclude with certainty that the job was not created**: upstream may have accepted it before the gateway timed out. Conversely, once the server has returned `202` and the client received it, the job later running past its time limit **does not retroactively turn that `202` response into `504`**. The API can record a `failed` or `expired` state for the job and provide next steps.

## 10. Misconceptions and Fixes

| Misconception or Bad Practice | Correct Understanding and Handling |
|---|---|
| "`202` means the report export is finished." | `202` confirms **acceptance**, without guaranteeing completion. |
| "`202` is guaranteed to finish successfully." | The task can still fail or go unexecuted later. |
| "`Location` in `202` is always automatically followed by browsers." | No. Clients must follow the tracking contract; `202` is not `3xx`. |
| "After `202`, the server sends a `200` for the same request." | The `202` response ended that request; **another request** or notification channel is needed. |
| "Polling returning `200` means the job is done." | `200` may just confirm **reading the status resource succeeded**; inspect `state`. |
| "If the job fails, the GET monitor must return `500`." | An API may return `200` with `state: failed`; HTTP status and job state are separate layers. |
| "`202` must include `Location` and a JSON body." | Those are helpful API choices, not mandatory HTTP structures. |
| "Using `Retry-After` with `202` is a mandatory rule." | Polling cadence follows the API contract; `Retry-After` does not create a universal `202` polling rule. |
| "If no `202` response arrives, the server definitely did nothing." | The connection may have dropped after the server created the job; handle retries/idempotency. |
| "Just poll every 100 ms until finished." | Enforce bounds, sensible intervals, backoff/jitter, and respect API quotas. |

## 11. Practice Scenarios

**Scenario 1 — Creating a report:** An API receives a report export request, enqueues it, and returns `202 Accepted` with an `operationId`. What should the UI display?

**Suggestion:** Show **accepted / pending processing**, along with progress checking. Do not show "File downloaded successfully" until a valid `resultUrl` is obtained.

**Scenario 2 — Background failure:** The initial request returned `202`. Five minutes later, `GET /operations/123` returns `200 OK` with `{"state":"failed"}`. Do these two codes contradict each other?

**Explanation:** No. `202` describes **request acceptance**, while `200` describes **successfully reading the status**. `failed` is the business outcome of the job.

**Scenario 3 — Tracking URL present:** The server returns `202` with `Location: /operations/123`. Does the browser automatically navigate to that URL like `303 See Other`?

**Explanation:** Not under `202` semantics. The application must follow the API contract and issue tracking requests itself if needed.

**Scenario 4 — Lost response:** A client sends `POST /payments/batch` and times out before getting a response. Is it safe to resend the same body immediately?

**Explanation:** Not safe by default; the first request may already have been accepted. Use lookup mechanisms or API-supported idempotency to avoid running the payment batch twice.

**Scenario 5 — Creating a job resource:** The server created resource `/jobs/99` in state `queued`, though it has not generated the report yet. Use `201` or `202`?

**Explanation:** Depends on the **resource and API contract**. `201` can be valid if the action being described is **creating the job resource**. `202` can be valid to emphasize that **processing the work request was accepted but is not yet finished**. Clearly document what the client should track; never assume `201` means the report itself is complete.

**Scenario 6 — User closes the tab:** The client received `202`, and then the user closes the browser. Is the job cancelled?

**Explanation:** HTTP does not specify auto-cancelling a job when a client disconnects after `202`. Whether it continues, cancels, or expires depends on the application's architecture and rules.

## 12. Summary: How to Read `202 Accepted`

When you see `202 Accepted`, ask four questions:

1. **What exactly was accepted?** A request to generate a report, import a file, transcode video, or another action?
2. **How is it tracked?** Does the body have `operationId`/`statusUrl`, what does `Location` mean, and is there a webhook or other notification channel?
3. **When is it considered complete?** How does the API define terminal states like `succeeded`, `failed`, or `cancelled`, and is there a result URL or error payload?
4. **What happens on network errors or client retries?** Are there polling limits, retry mechanisms, idempotency, and job history retention policies?

**`202` concludes an HTTP response without concluding the underlying business work.** Understanding this boundary helps design clients that display accurate status, servers that organize reliable background processing, and systems with clear observability from acceptance to final outcome.

### References

- [RFC 9110 — HTTP Semantics, `202 Accepted`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): standard semantics, non-committal nature, and representation guidance for `202`.
- [RFC 9110 — Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2): meaning of the `Location` header across different status codes.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): representing wait times and standard semantic scope.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): storage, reuse conditions, and cache control.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): structured error format if an API needs to return error details.
