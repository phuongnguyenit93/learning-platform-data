# Identifying Tasks Unsuitable for a Synchronous Response

> **Chapter:** Long-Running Tasks, Asynchronous Processing, and Webhooks  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A training management system sends a request to export all student results for an academic year. The dataset can reach millions of rows, requiring permission checks, data aggregation across multiple services, and generating a downloadable file. If the client calls `POST /v1/reports/export` and waits until it receives the entire file in a single HTTP response, the connection may drop mid-way, the gateway may time out, the client may close the browser, or the server may have to hold resources for hundreds of similar requests simultaneously.

Another scenario: a client sends a request to issue a certificate after a student completes a course. Saving the **certificate issuance request** may take a few tens of milliseconds, whereas checking business eligibility, calling a digital signature provider, and generating a PDF file may take a long time or depend on another system. The system may need to reply immediately that **the request has been accepted**, and then notify when **the certificate issuance process actually completes**.

The core point of this lesson is not "every API taking over 5 seconds must be async." The right question is:

> **Can this work complete with sufficiently predictable latency, safely, and according to its commitments within the lifecycle of a single HTTP request–response? If not, how should the API contract separate the time of acceptance from the time of completion?**

In `INTEGRATION_API_FUNDAMENTALS`, an API is viewed as a **communication contract between systems**, covering HTTP, request–response, data, errors, security, reliability, performance, and compatibility. When identifying a task unsuitable for a synchronous response, the designer must examine **the consumer's business needs, infrastructure limits, commit boundaries, side effects, retry capability, progress tracking, and access control over results**.

After this lesson, you will be able to:

1. Distinguish between a **synchronous request**, **implementation-level asynchronous processing**, a **stateful background task**, and **streaming**.
2. Identify signs that work should not hold an HTTP connection open to wait for results: unpredictable duration, multiple dependencies, batch processing, waiting on humans/other systems, expensive resources, or required recovery after failure.
3. Evaluate tasks using **deadlines, p95/p99 latency, tail risk, throughput, peak load, side effects, and experience expectations** rather than an arbitrary time number.
4. Choose among **synchronous**, **asynchronous**, **returning an immediate result if fast enough and falling back to a background task**, and **streaming** based on workload characteristics.
5. Sketch a contract for `202 Accepted`, operation ID, status endpoint, terminal states, polling, and webhooks without confusing "accepted" with "succeeded."
6. Avoid creating duplicate tasks after timeouts using **idempotency**, durable acceptance confirmation, and result reconciliation.
7. Build checklists and tests for fast work, slow work, overload, lost responses, revoked permissions, or unavailable external dependencies.

## 1. An HTTP Response Has a Bounded Lifecycle

The basic request–response model:

```mermaid
sequenceDiagram
    autonumber
    participant C as API Client
    participant G as API Gateway
    participant S as API Service
    participant D as Database / Dependency
    C->>G: HTTP request
    G->>S: Forward request
    S->>D: Perform work
    D-->>S: Result
    S-->>G: HTTP response
    G-->>C: HTTP response
```

To receive the result **within the same response**, several conditions must hold simultaneously:
- The client is still waiting and has sufficient **request timeout budget**.
- The gateway, reverse proxy, load balancer, and service do not exceed the **processing timeout** of any layer.
- Required dependencies respond within the remaining deadline.
- The service has enough CPU, memory, I/O, connections, and workers to process without starving other requests.
- The result can be represented and transmitted within response size/bandwidth limits.
- If a failure occurs midway, the system has a way to determine how far the work progressed.

When one of these conditions cannot be reliably guaranteed, consider **decoupling request acceptance from completion processing**.

### 1.1. "Using async/await in Code" Does Not Make the API Contract Asynchronous

A handler may use `await` to query a DB without blocking a thread. However, if the server **only returns an HTTP response after all work has finished**, the consumer still observes a **synchronous contract**.

```js
// Uses async in the implementation, but the client still waits for the final result.
app.post("/v1/certificates", async (req, res) => {
  const certificate = await issueCertificateCompletely(req.body);
  res.status(201).json(certificate);
});
```

Conversely, a background task can return an acceptance response after **durably recording the work**, and then let a worker continue processing:

```js
// Model pseudocode: enqueuing must have an actual durable mechanism.
app.post("/v1/certificate-requests", async (req, res) => {
  const operation = await acceptOperationDurably(req.body);
  res.status(202)
     .location("/v1/certificate-requests/" + operation.id)
     .json({ operationId: operation.id, status: "PENDING" });
});
```

**What the consumer observes** is the criterion for classifying the contract: whether the response contains the final result or only **proof of acceptance along with a way to track it**.

### 1.2. No Need to Hold an HTTP Connection Open to Execute Long-Running Work

Once a job has been safely accepted, it can continue via a worker, queue, or workflow engine even if the client closes the tab or loses network connectivity. However, this is only true when the system has an **operation record and durable recovery mechanism**; calling an in-memory fire-and-forget task and returning `202` is not enough.

## 2. Four Interaction Styles Commonly Lumped Together as "Async"

| Style | What Does the Client See? | Suitable Scenarios | Critical Boundary |
| --- | --- | --- | --- |
| **Synchronous** | One request; response contains the final result. | Detail reads, fast validation, simple updates. | Work completes before the response ends. |
| **Async in implementation, synchronous response** | Still waits for the final response, even if the server uses nonblocking I/O. | Fast DB/network calls, thread-optimized handlers. | Does not solve the consumer's deadline problem. |
| **Background task with operation resource** | Fast acceptance response; status/result read later. | Large exports, media processing, integrations waiting on multiple systems. | Accepted is different from terminal success; has a job lifecycle. |
| **Streaming / chunked response / SSE / WebSocket** | Open connection; data or events arrive incrementally. | Results meaningful piece by piece, real-time progress updates. | Connection must still stay open; streaming does not durably store results by default. |

Do not choose a model solely because the programming language supports `async` or a queue library is available. Start from **the caller's expectations and the nature of the work**.

### 2.1. Streaming Does Not Replace Background Tasks When Work Must Continue After Client Disconnect

An API can stream export progress:

```text
10% → 40% → 80% → 100%
```

If the connection drops at 80% and the work must continue, streaming by itself does not solve **durable execution, retry, resume, or downloading the result later**. You can use a background task **alongside** SSE/WebSocket to push progress, without having to choose one exclusively over the other.

### 2.2. Returning Many Rows of Data Is Not Necessarily a Background Task

A DB query returning hundreds of thousands of rows can be streamed in a controlled manner if the client wants to process row by row and the work does not require creating a long-lived artifact. Conversely, generating a report that aggregates all data, digitally signs it, and stores a file may fit better with an operation resource. Large size is a **signal to evaluate**, not the sole criterion.

## 3. Sign 1 — Unpredictable Completion Time

An endpoint with a median latency of 200 ms but a p99 reaching 90 seconds is not equivalent to an endpoint that always completes in 200 ms.

Duration can vary due to:
- Different data sizes per tenant;
- Fan-out to multiple services;
- Slow or rate-limited external dependencies;
- Internal queues and load levels;
- Locks, contention, or long DB transactions;
- CPU-bound work such as video rendering or file signing/packaging;
- Internal retries, backoff, and waiting for third-party state.

### 3.1. Measure Median, p95, and p99 Instead of Only the Average

An illustrative example of observed latency:

| Task | Median | p95 | p99 | Considerations |
| --- | ---: | ---: | ---: | --- |
| GET certificate info by ID | 50 ms | 110 ms | 230 ms | Usually can be synchronous. |
| PATCH shipment note | 90 ms | 240 ms | 600 ms | Can be synchronous with concurrency check. |
| Export multi-year transcript | 3 s | 40 s | 180 s | Easily exceeds deadline; consider a job. |
| Call partner to verify certificate | 1 s | 25 s | Unstable | Has external dependency and uncertain state. |
| Process lesson video | 45 s | 8 min | 25 min | Very suitable for a background job. |

These are **hypothetical numbers to illustrate decision-making**, not benchmarks or standard HTTP thresholds.

### 3.2. "Only Occasionally Slow" Is Still a Contract Problem

If a small fraction of certificate creation requests take longer than the gateway timeout, those requests may be terminated even though the service eventually completed them. If the consumer is designed to rely on a success response, it will not know whether to retry, risking duplicate certificates.

One option is to **move the entire operation type to an operation resource**, or use a **clearly contracted hybrid fast path**, rather than sometimes returning 201 and sometimes 504 with no way to reconcile.

## 4. Sign 2 — Effective Deadline Is Smaller Than Possible Completion Time

A request traverses multiple layers:

```text
Client timeout
    └── CDN / edge deadline
          └── Load balancer / API gateway timeout
                └── Service request deadline
                      └── Database / external provider deadline
```

If the client times out after 15 seconds while the work can take 2 minutes, **increasing the service timeout to 5 minutes will not let the client receive the result**.

### 4.1. Deadlines Across Layers Are Not Necessarily Equal

You need to inspect:
- Default/configured client SDK timeouts;
- Mobile connectivity and browser tab lifecycle;
- Reverse proxy idle/request timeouts;
- Gateway maximum execution duration;
- Load balancer idle timeout;
- Serverless execution timeout, if used;
- Upstream provider timeout and retry policy;
- Total business deadline/latency SLO.

There does not need to be **one fixed threshold** for every environment. Evaluate **tail latency and the ability to complete under the smallest deadline among the involved layers**, leaving headroom for serialization, network, and dependencies.

### 4.2. A 504 Response Does Not Mean the Task Rolled Back

A gateway returning `504 Gateway Timeout` means the gateway did not receive an upstream response on time according to its role. The backend service **may still be running or may have already committed**. If the client immediately retries with a new intent, side effects may be duplicated.

**When a task's outcome is important and hard to know after a timeout, an operation ID combined with idempotency is especially valuable.**

## 5. Sign 3 — Must Call Multiple Services or Depend on an External Party

Certificate issuance example:
1. Check that the student completed the lessons;
2. Check the organization's issuance eligibility;
3. Generate the file;
4. Request the digital signature provider;
5. Store the file;
6. Send an email or webhook.

Even if each step normally takes only one second, total latency depends on all steps. One slow dependency or a few retries can cause the response to exceed its deadline.

### 5.1. Fan-Out Increases Tail Risk

If a request must wait for **every** dependent call, completion time is usually dominated by the slowest branch. As the number of branches grows, the probability that at least one branch is slow increases in many models. This does not mean every fan-out must be async, but you must measure **tail latency** rather than just average total time.

### 5.2. Do Not Hold a DB Transaction Open While Waiting on a Provider

A synchronous request should not by default open a DB transaction and wait tens of seconds to call an external provider. Doing so can hold locks/connections for too long, reduce throughput, and cause deadlocks or timeouts. For multi-system workflows, define **transaction boundaries and business states**; a background task or saga may fit better than a long-lived transaction spanning multiple services.

### 5.3. "Request Sent" Status Is Different From "Partner Completed"

For example, a payment provider accepts an instruction and returns "processing." The API should not hold the caller's HTTP response open indefinitely just to wait for settlement. It can expose a payment resource or operation with states `PENDING`, `SUCCEEDED`, `FAILED` and a reliable reconciliation path.

## 6. Sign 4 — Batch, CPU-Bound, or Heavy I/O Processing

Workloads that typically warrant evaluating a background model:

| Example | Reason to Consider Async |
| --- | --- |
| Generate CSV/PDF files for millions of records | Querying, aggregating, and storing artifacts can take long; results are downloaded later. |
| Transcode lecture videos | High CPU/GPU usage, multi-phase processing, has progress. |
| Import 100,000 students | Row-by-row validation, partial failures, requires a result report. |
| Batch-sign certificates | Dependencies, quotas, rate limits, per-operation cost. |
| Delete data per verified request | Must process across multiple data stores and retention periods. |
| Rebuild search index | Many shards and resources; unsuitable for holding a connection. |
| Send bulk notifications | Rate limits, retries, partial success. |
| End-of-day payment reconciliation | May need to wait for external system data. |

### 6.1. If the Task Is Small and Stable Enough, Synchronous Is Often Simpler

A `PATCH` updating a single field with optimistic concurrency can finish in tens of milliseconds. Turning every PATCH into a job unnecessarily increases request count, states, operational cost, and client logic.

**The criterion is the cost and certainty of waiting for the result**, not the action verb "create/update/delete."

### 6.2. Adjusting Page Size Does Not Completely Replace Async

An export endpoint might require the client to paginate and assemble the file itself. This can work when users want to stream or sync a subset. However, if the business requires a **consistent snapshot at a point in time** or aggregation across multiple sources, stitching live pages together can miss or duplicate data. A server-side snapshot/export job is usually clearer.

## 7. Sign 5 — Work Must Outlive the Client Connection

A synchronous request is usually tied to an active waiting connection. If the user closes the tab or the phone loses signal, the server may cancel the request, or conversely continue running **without the client knowing**.

Ask:
- **Must the work complete** even if the client closes the application?
- Does it need to resume after a crash, deploy, or restart?
- Must it continue after several minutes or hours?
- Do users need to return later to check progress/results?
- Must it comply with legal/audit workflows?
- Does it need to send notifications outside the current HTTP lifecycle?

If the answer is "yes," a **durable operation record** with an execution/recovery mechanism is a strong candidate.

### 7.1. In-Process "Fire-and-Forget" Is Not Safe Enough

Do not treat:

```js
startJobInMemory(requestBody); // Not durably persisted.
return reply202();
```

as a reliable async architecture. If the process crashes right after `202`, the job can vanish while the client was told "accepted." The contract must define a **durable acceptance point**, such as a transaction writing an operation + outbox or a durable queue with corresponding durability guarantees.

## 8. Sign 6 — Status, Progress, Cancellation, or Downloadable Results Are Needed

Having only two states—"calling HTTP" and "got response"—suffices for many small operations. For large data imports, the client may need to know:
- How many records have been accepted?
- How many rows are valid and invalid?
- Which step is it currently in?
- Can the user cancel?
- Was the final outcome full success or partial success?
- Is there an error file to download?
- When can the artifact be cleaned up?

If those capabilities are needed, a **stateful operation resource** is usually better than a long-running response.

### 8.1. Percentage Reporting Is Not Always Necessary

A task calling an external provider without knowing when it will finish may simply report `PENDING_EXTERNAL_CONFIRMATION`. Do not display a fabricated "99%" and freeze for 20 minutes. You can use **phase** or `processedCount`/`totalCount` when the total is genuinely known, along with the last updated timestamp.

### 8.2. Progress Alone Is Not Enough to Confirm Success

`progress=100` does not by itself prove that the task committed its results, published events, and stored artifacts successfully. **Terminal status** must follow a defined business milestone; progress is only an observational signal.

## 9. Sign 7 — Retries May Cause Duplicate Side Effects

A request to create a shipment or issue a refund may:
1. Be sent to the API;
2. Write successfully to the DB or partner;
3. Lose the response before reaching the client;
4. Be retried by the client assuming it did not succeed.

If the same intent can create two transactions, the task needs an **intent identification / idempotency mechanism**, whether synchronous or asynchronous. Async often provides an **operation ID** for lookup, but **does not automatically make the operation idempotent**.

### 9.1. Distinguish Three Types of Identifiers

| Identifier | Meaning | Across Retries of the Same Intent |
| --- | --- | --- |
| **Request ID** | One HTTP attempt for log tracing. | Usually changes on every send. |
| **Idempotency key** | Binds multiple attempts to the same command intent per scope/TTL contract. | **Stays the same** when retrying the same intent. |
| **Operation ID** | Identifies an accepted task and its business state. | **Stays the same** for the properly deduplicated operation. |

If POST returns `202` but the response is lost, the client may not know the operation ID yet. The idempotency key or business ID must allow finding/replaying **the same operation**, rather than creating another one.

### 9.2. The API Must Define Retrying the Same Key With a Different Payload

For example, a client accidentally reuses `Idempotency-Key: export-823` for two different filters. The server should not silently merge two different intents into one job. A common policy is to store a payload/identity fingerprint and return a conflict error when the key is reused with incompatible content within the published scope and retention period.

## 10. Sign 8 — Peak Load and Backpressure Matter More Than Single-Request Duration

Even for a task that normally takes only 3 seconds, if 1,000 report-generation requests arrive every second, concurrent processing can saturate CPU, DB, and dependencies.

An example:
- Each job needs 2 seconds of CPU.
- A worker pool can process a finite number of jobs.
- At peak load, hundreds of new requests arrive simultaneously.

If every request is held waiting when capacity is lacking, the server may run out of connections/memory or degrade critical endpoints.

Separating **admission** and **execution** enables:
- Limiting the number of concurrently running jobs;
- Placing jobs into a durable queue according to quota;
- Prioritizing urgent tasks if business rules allow;
- Returning a pending status without holding connections open;
- Rejecting early when safe admission is not possible;
- Measuring **queue wait** and **execution** times separately.

### 10.1. Async Does Not Mean Infinite Capacity

Queues can fill up, consumers can lag, workers can crash, or providers can rate-limit. **Do not unconditionally return `202` to every request** and pile up work with no chance of completing. When admission is rejected, return a clear error code, such as `429 Too Many Requests` or `503 Service Unavailable` depending on the cause, with appropriate retry guidance.

### 10.2. Queue Time Is Part of Completion Time

Users care about **end-to-end completion latency** from clicking the button to getting the report, not just how long a worker takes to execute. Switching to async can improve **response latency** and reliability, but does not necessarily shorten **business completion time**.

## 11. Sign 9 — Decisions or Events Lie Outside the Request's Control

Workflows such as:
- Payments awaiting confirmation from a provider;
- Applications awaiting admin approval;
- Delivery requests waiting on a shipping carrier;
- Certificate issuance waiting on a digital signing partner;
- Data deletion requests waiting on multiple data stores to execute;

can take a long time or **have no guaranteed completion deadline**.

Returning a synchronous response after waiting for all steps may be impractical. A good contract separates:
1. **Request acceptance** into the system;
2. **Processing state** at each milestone;
3. **Authoritative final outcome**, including failure;
4. **How the client learns of changes**: polling, webhook, or another supported mechanism.

**Do not turn long wait times into an assumption that "it will eventually succeed."** Asynchronous processing requires designing failure states more explicitly, not ignoring failures.

## 12. When Should You Still Choose a Synchronous Response?

Asynchronous processing increases complexity. Do not adopt it if the benefits do not outweigh the costs.

Keeping it synchronous is usually reasonable when:
- The operation is fast **and its tail latency fits within the request budget** with acceptable reliability;
- The final result is needed immediately for the next step, such as reading resource details;
- There are no long-lived dependencies or hard-to-control retries;
- It does not need to continue after the connection closes;
- The workload and response size fit within technical limits;
- Side effects can commit and reply clearly within a small transaction/unit of work;
- Adding an operation resource would only make the API harder for consumers to use.

### 12.1. Reasonable Synchronous Example

```http
PATCH /v1/shipments/shp_501 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
If-Match: "shp_501-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Deliver to reception desk"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shp_501-v8"

{
  "shipmentId": "shp_501",
  "deliveryNote": "Deliver to reception desk",
  "version": 8
}
```

If the update is small, the response already confirms the commit, and the endpoint has stable latency, the synchronous model is both simple and easy to test. There is no need to turn every update into a queue.

### 12.2. Returning Fast Does Not Mean Async Should Be Used

An overloaded system can return `202` almost instantaneously, yet the user has to wait 3 hours for completion. If the business requires an immediate decision at the counter, **adding a queue does not solve the product goal**. You need to optimize the processing path, narrow the work scope, increase capacity, or adjust the workflow with business agreement.

## 13. Decision Matrix: Synchronous, Hybrid, Job, or Streaming?

| Workload Characteristic | Synchronous | Operation / Job | Hybrid | Streaming |
| --- | --- | --- | --- | --- |
| Result completes stably within request budget | **Preferred to consider** | Usually overkill | Likely unnecessary | Only if incremental delivery is needed. |
| Task sometimes fast, sometimes very slow | Prone to timeouts | Reasonable | **May fit well** | If partial results are meaningful. |
| Heavy CPU/GPU or large data export | Risk of holding requests too long | **Suitable** | Can have a fast path | Suitable if data is streamable. |
| Waiting on multiple systems / manual approval | Unsuitable | **Suitable** | Little benefit if it cannot finish fast | Does not provide durability. |
| Client may disconnect, work must still finish | Risk of unclear outcome | **Suitable** | Requires durable operation | Streaming alone is insufficient. |
| Continuous progress updates desired | Inflexible | Polling | Possible | SSE/WebSocket or progress stream. |
| Report file needs to be downloaded later | Can be expensive | **Suitable** | Possible | Stream file if storage is not needed. |
| Third-party dependency returns non-terminal state | Easily misunderstood | **Suitable** | Can return immediately if truly done | Only for status notifications. |

### 13.1. What Is a Hybrid Fast Path?

Some APIs can:
- If work finishes within a short budget, return `200` or `201` with the final result;
- If not yet complete but durably accepted, return `202` with an operation ID.

Advantage: fast experience when work is simple. However, the contract must publish **both response types**, SDKs must handle both, and work already started must have **idempotency/durable state** to avoid errors when transitioning from the fast path to the background.

### 13.2. `Prefer: respond-async` Is a Negotiation Option, Not Magic

HTTP has preference mechanisms such as `Prefer: respond-async` in some API designs. If the provider supports it, the client can request asynchronous processing instead of waiting. However, specific support, statuses, wait limits, and semantics must all be **documented**; never assume every server understands or is forced to honor it.

## 14. From Signs to Contract: Separating "Accepted" and "Completed"

Comparison diagram:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant Q as Durable Operation Store/Queue
    participant W as Worker
    participant D as Business Service
    C->>A: POST /v1/certificate-requests
    A->>A: Auth, validation, admission, idempotency
    A->>Q: Persist operation and durable work
    Q-->>A: Accepted durably
    A-->>C: 202 + Location + operationId + PENDING
    W->>Q: Lease/read operation
    W->>D: Issue certificate
    D-->>W: Final result
    W->>Q: Commit SUCCEEDED/FAILED
    C->>A: GET /v1/certificate-requests/{id}
    A->>Q: Read authoritative status
    Q-->>A: Terminal result
    A-->>C: 200 + processingStatus
```

The diagram illustrates one strategy; you can use a database + transactional outbox, a durable broker, or a workflow service. There is no requirement that every API use these exact components. What is mandatory once `202` is published is **never claiming acceptance succeeded when there is actually no durable commitment or continuation capability under the contract**.

### 14.1. The Durable Acceptance Milestone

A reliable pattern:
1. Authenticate and authorize the caller.
2. Validate the request sufficiently to decide whether it can be accepted.
3. Determine idempotency scope and quota.
4. Write the **operation record** to a durable store, including initial status and required payload.
5. Ensure the work **can be discovered and executed by a worker** after a failure, such as via an outbox in the same transaction.
6. After committing acceptance successfully, return `202`.

**Warning:** only writing `status=PENDING` to the DB without a mechanism for a worker to pick up the job after a crash can also create permanently stuck operations. Recovery/reconciliation is required.

## 15. HTTP 202 Accepted: Meaning and Limitations

`202 Accepted` indicates that the request **has been accepted for processing**, but processing **has not completed at the time of the response**; later, the work may or may not succeed. HTTP provides no mechanism to send a **"final response" for the same request** after the connection closes.

An example response:

```http
POST /v1/certificate-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Idempotency-Key: issue-certificate-cmp-8245
Content-Type: application/json

{
  "completionAttemptId": "cmp_8245",
  "templateId": "tmpl_standard"
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_8245
Retry-After: 3
Cache-Control: no-store
X-Request-Id: req_accept_123

{
  "operationId": "cerq_8245",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/certificate-requests/cerq_8245",
  "submittedAt": "2026-11-27T10:00:00Z"
}
```

These URIs, headers, and field names are an **illustrative API contract**. `Location` can point to the status resource by design; `Retry-After` is used as a polling hint if the provider publishes that rule, which does **not** mean browsers or SDKs must poll by default.

### 15.1. Distinguishing `200`, `201`, and `202`

| HTTP Status | When Usually Appropriate | What the Client Must Not Conclude |
| --- | --- | --- |
| **200 OK** | Synchronous operation returned a result per contract; or GET status endpoint succeeded. | GET status returning 200 does not mean the work SUCCEEDED. |
| **201 Created** | A resource was actually created by the request per URI/contract semantics. | Do not infer all downstream steps are complete. |
| **202 Accepted** | Request accepted for processing, not yet complete. | Do not assume the work will certainly succeed or the final result already exists. |
| **204 No Content** | Request processed successfully with no body to return. | Not "job accepted with unknown outcome" unless the contract defines unambiguous semantics. |

If a **job** resource is created via POST and the client needs to track it, some designs may use `201 Created` for the job resource itself. You must define whether the **created object** is the "job" or the "final certificate," and avoid statuses that mislead consumers about the outcome. For requests accepted for incomplete processing, `202` is the natural choice.

### 15.2. Do Not Return `202` for Requests That Clearly Cannot Be Accepted

If the payload is invalid, the caller lacks permission, the queue is full beyond admission policy, or the system cannot persist the operation, the API should return the appropriate error. `202` does not mean "I will try my best and maybe forget the job" when there is no acceptance guarantee.

## 16. What Questions Must an Operation Resource Answer?

A minimal status design:

```http
GET /v1/certificate-requests/cerq_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "cerq_8245-v2"

{
  "operationId": "cerq_8245",
  "processingStatus": "RUNNING",
  "phase": "GENERATING_CERTIFICATE",
  "submittedAt": "2026-11-27T10:00:00Z",
  "startedAt": "2026-11-27T10:00:02Z",
  "updatedAt": "2026-11-27T10:00:05Z",
  "result": null,
  "failure": null
}
```

With such a response, the client understands:
- **Which operation** is being tracked?
- Is the current state **a terminal state**?
- If not finished yet, should it keep waiting and how?
- If failed, what is the machine-readable error code?
- If succeeded, **where is the resource/result**?
- Is access to view status restricted by tenant/user?
- How long do the operation/status/result remain available?

### 16.1. Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Accepted durably
    PENDING --> RUNNING: Worker started
    PENDING --> CANCELED: Canceled before execution
    RUNNING --> SUCCEEDED: Business completion
    RUNNING --> FAILED: Terminal failure
    RUNNING --> CANCEL_REQUESTED: Cancellation requested
    CANCEL_REQUESTED --> CANCELED: Stopped safely
    CANCEL_REQUESTED --> SUCCEEDED: Already completed
    CANCEL_REQUESTED --> FAILED: Terminal failure
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
```

This is **an illustrative lifecycle policy**, not a mandatory status standard. Some systems need `WAITING_EXTERNAL`, `PARTIALLY_SUCCEEDED`, `EXPIRED`, or `REQUIRES_REVIEW`; their meanings and transitions must be published.

### 16.2. Terminal States Need Business Semantics

`SUCCEEDED` could mean:
- The certificate has been generated and durably stored;
- Or only that the file finished rendering but is not yet issued;
- Or that the digital signature partner confirmed;
- Or that the notification was sent.

You cannot use the same status name and let every client interpret it differently. Lock down the **final success milestone** and which steps are auxiliary.

### 16.3. GET Operation Succeeds While the Task Failed

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "cerq_8245",
  "processingStatus": "FAILED",
  "failure": {
    "code": "TEMPLATE_UNAVAILABLE",
    "message": "Cannot issue certificate with the selected template."
  },
  "result": null
}
```

`200` here only indicates **the status query succeeded**. The certificate issuance business task failed. Clients must inspect `processingStatus`, not rely solely on the HTTP status of the GET request.

## 17. When Does the Final Result Need a Separate Resource?

If a job produces an artifact, one way to organize it:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "export_8245",
  "processingStatus": "SUCCEEDED",
  "result": {
    "reportId": "rep_8245",
    "downloadUrl": "/v1/reports/rep_8245/download"
  }
}
```

Only once succeeded per contract is the result endpoint used. For large files:
- You can stream the file at the download endpoint;
- You can use object storage with a short-lived, scoped download link;
- You must have policies for **retention, expiry, download permissions, and auditing**;
- Downloading the file can be a short synchronous/streaming request, even though **generating the file was a background job**.

### 17.1. Do Not Return Sensitive Files Directly in a 202 Response

`202` is primarily an acknowledgement. If the file has not been generated yet, you cannot pretend a result exists. When a download link appears later, distinguish the **operation resource** from the **artifact resource**, and enforce permissions on both.

### 17.2. Task Status and Final Resource Status Are Not the Same

A shipment-creation operation may have `SUCCEEDED`, while the shipment itself later transitions `CREATED → IN_TRANSIT → DELIVERED`. Do not use `operation.status` as the sole source for the shipment's long-term status. The operation tells you **the creation command finished**; the resource tells you **what state the entity is currently in**.

## 18. Polling: Simple, but Requires a Budget and Stopping Rules

Polling is when the client calls the status endpoint periodically, often the easiest option to implement when tracking an operation.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    C->>A: POST /v1/exports
    A-->>C: 202 + operationId=export_8245
    C->>A: GET /v1/exports/export_8245
    A-->>C: 200 + PENDING
    Note over C: Wait per backoff/Retry-After
    C->>A: GET /v1/exports/export_8245
    A-->>C: 200 + RUNNING
    Note over C: Bounded wait
    C->>A: GET /v1/exports/export_8245
    A-->>C: 200 + SUCCEEDED + result URL
    C->>A: GET /v1/reports/rep_8245/download
    A-->>C: File within authorized scope
```

### 18.1. Rules You Should Have

1. Respect the **minimum polling interval** or `Retry-After` if provided by the API.
2. Use **backoff, jitter, and an overall deadline** to avoid request storms.
3. Stop at terminal statuses `SUCCEEDED`, `FAILED`, or `CANCELED` per the contract.
4. Distinguish `429`, `503`, and network timeouts from `401`/`403`.
5. Do not treat polling deadline expiration as job failure: it means **the outcome is not yet known**.
6. Do not re-send the business job creation command if you already have an operation ID and are merely waiting.
7. If the status endpoint returns `404`, consider **permissions, wrong ID, retention, and contract**, rather than assuming the job failed.

### 18.2. Conditional GET Can Reduce Load

If the provider supports `ETag` on the status resource, the client can use `If-None-Match` to avoid receiving unchanged bodies. `304 Not Modified` does not mean the job has SUCCEEDED; it only states that the representation has not changed per the resource's cache/validation semantics.

### 18.3. Illustrative JavaScript Code

```js
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function followJob({ operationId, token, maxWaitMs = 60_000 }) {
  const start = Date.now();
  let delayMs = 1_000;

  while (Date.now() - start < maxWaitMs) {
    const response = await fetch(
      "/v1/certificate-requests/" + encodeURIComponent(operationId),
      {
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json"
        }
      }
    );

    if (response.status === 401 || response.status === 403) {
      throw new Error("AUTHORIZATION_FAILURE");
    }
    if (!response.ok) {
      // Production needs classification for 429/503/transport and Retry-After.
      throw new Error("STATUS_LOOKUP_HTTP_" + response.status);
    }

    const operation = await response.json();
    if (operation.processingStatus === "SUCCEEDED") return operation;
    if (operation.processingStatus === "FAILED") {
      throw new Error(operation.failure?.code ?? "JOB_FAILED");
    }
    if (operation.processingStatus === "CANCELED") {
      throw new Error("JOB_CANCELED");
    }
    if (!["PENDING", "RUNNING", "CANCEL_REQUESTED"].includes(
      operation.processingStatus
    )) {
      throw new Error("UNKNOWN_JOB_STATUS");
    }

    const remaining = maxWaitMs - (Date.now() - start);
    if (remaining <= 0) break;
    await sleep(Math.min(delayMs, remaining));
    delayMs = Math.min(delayMs * 2, 5_000);
  }

  // Do not infer task failure from the client's deadline.
  throw new Error("OUTCOME_NOT_YET_CONFIRMED");
}
```

The code above only illustrates status checking. It lacks per-request timeout/abort, `Retry-After`, jitter, token renewal, rate limits, and supporting logs. In production, a hung `fetch` call must be bounded so it does not blow past the overall deadline.

## 19. Webhooks: No Need for Clients to Hold Connections to Hear Outcomes

If the client has an appropriate public endpoint, the provider can send a **webhook** when the operation changes state or finishes.

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer Backend
    participant A as Provider API
    participant W as Provider Worker
    C->>A: POST /v1/certificate-requests
    A-->>C: 202 + operationId
    A->>W: Background processing
    W-->>A: Commit SUCCEEDED + certificateId
    A->>C: POST webhook CertificateIssued
    C-->>A: 2xx acknowledgment
    C->>A: GET operation/resource if reconciliation needed
    A-->>C: Authoritative status
```

Webhooks are not mandatory for every async API. Polling may be enough. An API can support both: **webhooks for early notification**, **status GET to verify current state**.

### 19.1. A Webhook Is Not the "Final Response" of the Initial HTTP POST

A webhook is a **new HTTP request from the provider to the consumer**. It has its own request ID, authentication/signature, and retry policy. The consumer's `2xx` response confirms **receipt/handling of the delivery** under the webhook protocol; it is not final proof of the entire business workflow if the consumer continues processing afterward.

### 19.2. Webhooks Can Be Delivered Twice or Out of Order

The provider may retry when no acknowledgment is received; the consumer may receive a `SUCCEEDED` event before a delayed `RUNNING` event. Therefore, payloads should carry an **event ID**, **operation ID**, timestamp/issuance time, and status/version if supported by the contract. The consumer must deduplicate and never regress state just because an older event arrived later.

### 19.3. Verify the Source and Prevent Replay

Do not process a webhook simply because the request body says `eventType=CertificateIssued`. You need authentication/signature verification, replay protection, and timestamp/window checks per the agreed protocol; restrict body size, event permissions, and sensitive data. Do not expose webhook secrets or raw credentials in logs.

### 19.4. When a Webhook Does Not Arrive

The consumer should still have a **reconciliation mechanism using the operation ID**, because webhooks can be blocked by the network, exhaust retries, or be lost before processing. **Do not promise exactly-once delivery** unless the architecture truly provides appropriate guarantees for side effects, which usually require idempotent handling.

## 20. Should Every Request Touching a Queue Return `202`?

No. A backend might write an async event for logging/analytics after a synchronous write has already completed. The existence of a queue **does not automatically make the primary work async**.

Examples:
- `PATCH /v1/profile` committed the change and returns `200`; an email-sending event is enqueued afterward.
- `POST /v1/certificate-requests` only records the request; issuing the certificate waits on a worker, so it returns `202`.

Ask: **"Has the business action promised by this endpoint to the client already completed at the time of response?"** An auxiliary side effect like analytics or email not being finished yet might not affect the main success definition, if the contract and business rules allow.

### 20.1. Separating Commitment Milestones

| Milestone | Example | Meaning |
| --- | --- | --- |
| **Accepted** | Operation record durably saved. | Server takes responsibility to process per contract. |
| **Enqueued** | Work item is in a durable execution mechanism. | Worker can process it; not necessarily running yet. |
| **Started** | Worker acquires a lease and starts. | Does not prove completion. |
| **Business committed** | Certificate created successfully at primary store. | Primary work may already be SUCCEEDED. |
| **Projection visible** | Search listing shows the certificate. | May lag behind commit. |
| **Notification delivered** | Webhook/email acknowledged by recipient. | May be further delayed and retried; not necessarily part of primary success. |

A good API clearly defines **which milestone produces a synchronous response**, **which milestone is terminal success**, and which milestones are only auxiliary notifications.

## 21. Reliability: Accepted Must Be Tied to Recovery and Idempotency

A reliable background task typically needs:
- A **durable admission record** and idempotency key mapping;
- A way for workers to pick up jobs after restarts/crashes;
- **Lease/visibility timeout** or equivalent to detect dead workers;
- Bounded retries and transient vs. permanent error classification;
- A dead-letter/review state when unprocessable;
- **Side-effect** identifiers for external providers;
- **Audit logs** and recovery/reconciliation for stuck jobs;
- Policies for deduplication, ordering, and partial failure.

### 21.1. An At-Least-Once Queue Does Not Guarantee Single Execution

A worker can:
1. Read a job;
2. Call a provider and create the resource successfully;
3. Crash before acknowledging the queue;
4. Receive the job again when the queue redelivers.

If the operation produces side effects, the worker must use **business/provider-level idempotency**, or reconcile by a stable key. `eventId` can help deduplicate messages, but does not replace **business idempotency** for payments or certificate issuance.

### 21.2. Two Write Locations: DB Transaction and Job Publish

Suppose the API writes an operation to the DB and then publishes to a queue in two separate steps:
- If the DB commits but the queue publish fails, the operation can get stuck.
- If the queue publish succeeds but the DB rolls back, the worker can receive a job with no record.

A **transactional outbox** or equivalent durable mechanism can coordinate committing the operation and the event to be published within one transaction boundary. You then need a relay/worker capable of retrying and deduplicating; an outbox **does not by itself guarantee** exactly-once execution.

### 21.3. Do Not Use an HTTP Session as the Source of Task State

The operation ID and progress must live in an appropriate store; if kept only in memory tied to a socket, deploys/restarts can lose the data. Do not treat a long-lived socket as a durable task-tracking foundation.

## 22. Admission Control and Resource Limits

Offloading background tasks helps smooth load, but does not mean the server should accept every command unconditionally.

Decisions at admission time:
- Does the caller have permission to create the job?
- Is the payload valid and within size limits?
- Has the tenant exceeded its **concurrent job quota** or daily quota?
- Is there an operation with the same idempotency key already running or finished?
- Does the queue still have capacity for durable acceptance?
- Is a dependency forcing early rejection?
- Can an ETA/priority be exposed without overpromising?

### 22.1. Choosing Errors by Cause

| Case | Usually Appropriate Response | Notes |
| --- | --- | --- |
| Malformed JSON or missing fields | `400 Bad Request` or `422 Unprocessable Content` per taxonomy. | Do not create an operation if invalid. |
| Missing/invalid credentials | `401 Unauthorized`. | Include appropriate authentication challenge. |
| Missing permissions or wrong tenant | `403 Forbidden`/`404` per policy. | Do not leak another tenant's job. |
| Duplicate intent with same key/payload | Return recorded operation per contract. | Do not create a new job. |
| Key reused with different payload | Possibly `409 Conflict` or appropriate validation error. | State safe remediation, do not leak other data. |
| Quota/rate exceeded | `429 Too Many Requests`. | Can include `Retry-After`. |
| Platform cannot durably accept | `503 Service Unavailable` or appropriate 5xx. | Do not return a fake `202`. |
| Operation no longer exists due to retention | `404` or `410 Gone` per contract. | Provide a business result lookup path if appropriate. |

### 22.2. Overload Signals Do Not Mean Infinite Retries

`429` or `503` may include wait guidance, yet the client must still enforce a **retry budget, backoff, and deadline**. If the request has side effects and it is unclear whether the server accepted it, retries must keep the **idempotency key** within the promised scope.

## 23. Security and Authorization of Long-Running Tasks

An operation URL such as `/v1/exports/export_8245` **is not a full-access capability simply because the ID is hard to guess**.

Check:
- Who can create the task?
- Who can view its status and errors?
- Who can cancel it?
- Who can download the result, and for how long?
- How are the operation's tenant and owner stored and checked?
- If the creator's permissions are revoked while the job is running, what policy governs the job?
- Do inputs or artifacts contain PII or sensitive documents?
- Can webhooks be sent to arbitrary caller-supplied addresses?

### 23.1. Do Not Stuff User Bearer Tokens Arbitrarily Into Queues

User tokens can expire and risk leaking in messages/logs. Workers typically need a **least-privilege service identity**, combined with an operation record storing the accepted actor, tenant, and intent, plus an authorization policy checked at execution time. Never assume "since the job exists, the worker may do anything."

### 23.2. Prevent Cross-Tenant Job Access

A client from tenant B must not be able to fetch `GET /v1/exports/export_8245` belonging to tenant A just by guessing or obtaining the operation ID. Either `404` to hide existence or `403` per policy may be used; the invariant is **never returning sensitive status or results outside authorized scope**.

### 23.3. Callback URLs Must Not Open an SSRF Path

If consumers can register webhook URLs, you need destination controls, endpoint ownership verification where appropriate, SSRF defenses restricting internal/metadata addresses, redirect/DNS change handling, egress control, and secrets. **Never blindly call any client-supplied URL** from a worker that has internal network access.

### 23.4. Downloading Results Needs Separate Authorization

A successful job may generate an export file containing sensitive data. Do not assume the status URL and download URL share the same access policy, or issue an unexpiring presigned URL. Enforce TTLs, authentication/authorization or scoped capability tokens, access logging, and artifact deletion per retention rules.

## 24. UX and Consumer Contracts: "Processing" Must Be Meaningful

In the user interface:
- Do not show "Report exported successfully" right after receiving `202`.
- Show "Accepted; processing" along with the operation ID where appropriate.
- Upon completion, update to "Report ready" or "Could not generate report" with next steps.
- If the user closes the tab, provide a way to return to a task list or receive a notification.
- If the task waits a long time, show the last known state instead of an infinite spinner.

For backend APIs:
- Document status formats and business-level errors;
- Provide correlation/request IDs to support troubleshooting;
- Do not force consumers to hold a long-lived connection;
- Publish operation and result retention periods;
- Provide a reconciliation path if a callback or response is lost.

### 24.1. Do Not Promise Groundless ETAs

You may provide `estimatedCompletionAt` or "typical completion time" if the system has sufficient data and a valid model, but distinguish an **estimate** from a **guaranteed deadline**. When a task depends on human approval or an external provider, ETAs may be unreliable.

### 24.2. Partial Success Must Be a Published State

When importing 10,000 students, 9,800 might be valid and 200 invalid. The contract must choose:
- All-or-nothing and `FAILED` if any row is invalid;
- Partial success with a dedicated status code, summary counts, and an error file;
- Checkpointed batch commits.

Do not force every case into `SUCCEEDED=true` without statistics or `FAILED` without knowing what was already written.

## 25. Canceling Tasks: A Cancel Request Is Not an Automatic Rollback

Some tasks can be canceled before starting; others that have already called an external provider cannot be reliably canceled.

Example:

```http
POST /v1/exports/export_8245/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

It can return a response indicating **the cancellation request was accepted**, transitioning the operation to `CANCEL_REQUESTED` if the worker is still running. Do not conflate:
- **Cancel requested**: server acknowledged the intent to cancel;
- **Canceled**: processing stopped at a committed milestone and the status is recorded;
- **Already succeeded**: final result completed before or during cancellation;
- **Compensation requested**: side effects already occurred, requiring a separate compensating workflow.

### 25.1. When Cancellation Cannot Be Guaranteed

An order already sent to a shipping carrier may keep progressing even after the API accepts `cancel`. State clearly what can be stopped, what is only best-effort, and where the client can check the final status.

### 25.2. Permission to Cancel May Differ From Permission to View

A user allowed to view export progress is not automatically allowed to cancel it. Check role/tenant/ownership and audit who requested cancellation.

## 26. Compatibility When Migrating From Synchronous to Asynchronous

An often-underestimated breaking change:

Previously:
```http
POST /v1/certificates
→ 201 Created + { certificateId, status: "ISSUED" }
```

Later:
```http
POST /v1/certificates
→ 202 Accepted + { operationId, status: "PENDING" }
```

If consumers expect `certificateId` to continue the workflow immediately, this change breaks SDKs, integrations, UIs, and tests even though the URI and method did not change.

### 26.1. Migration Considerations

- Status code and response schema;
- Success milestone of the POST;
- Idempotency key scope/TTL;
- Status URI and terminal states;
- Polling/webhook usage and backoff;
- Operation/result retention;
- Permissions for viewing, canceling, and downloading results;
- Error codes shifting from the initial HTTP response to job failure;
- SLO shifting from response latency to completion latency;
- SDKs needing to handle both fast path and async path if hybrid.

You can introduce a new version or endpoint such as `POST /v1/certificate-requests`, or a documented opt-in option. Never abruptly change `201` to `202` and expect clients to figure it out.

### 26.2. Stability of Operation IDs

Operation IDs must stay stable long enough for workflows and reconciliation, though not necessarily forever. Document retention and how clients locate long-lived business resources after operation records are purged. Do not use a short-lived request ID as the sole identifier for a long-running task.

## 27. Observability and SLOs: Measuring Two Different Latencies

When moving an API to a background job, **response latency drops** while **job completion time** may not drop at all.

| Metric | Measurement Point | Question |
| --- | --- | --- |
| **Admission latency** | Request received → `202` / admission error. | Does the API respond fast and steadily? |
| **Queue wait time** | Accepted → worker start. | How long do jobs wait? |
| **Execution time** | Worker start → terminal status. | How long does actual processing take? |
| **End-to-end completion** | Accepted → SUCCEEDED/FAILED/CANCELED. | How long do users wait overall? |
| **Oldest pending age** | Oldest non-terminal job. | Are any jobs stuck indefinitely? |
| **Admission rejection rate** | `429`/`503` at admission. | Is the system overloaded? |
| **Retry/dedup rate** | Operation retries and idempotency matches. | Are consumers retrying frequently? |
| **Webhook delivery lag** | Terminal event → consumer ack. | Are notifications arriving late? |
| **Artifact availability** | SUCCEEDED → file downloadable. | Is success actually usable? |
| **Job failure breakdown** | Failure reason/phase. | Is the problem in input, worker, DB, provider, or quota? |

### 27.1. Do Not Measure Only Succeeded Jobs

If 99% of jobs complete in 30 seconds while the remaining 1% **hang forever**, metrics measuring only completed jobs hide the issue. Track **the age of pending/running jobs**, dead letters, retry exhaustion, and counts of unknown states.

### 27.2. An Operation ID Should Not Be a Metric Label

Attaching `operationId`, `requestId`, or `userId` as metric labels causes massive cardinality. Use them in protected logs/traces and track metrics by route, job type, status, tenant tier, or appropriate reason category while avoiding private data leaks.

### 27.3. Completion SLO Differs From Admission SLO

An API might promise "99.9% of requests receive an acceptance response within 500 ms" while only promising "99% of reports complete within 10 minutes." These thresholds are **SLO examples** that must be grounded in real load and capacity; never infer them from HTTP 202.

## 28. Decision Matrix by Integration Example

| Task | Behavior to Consider | Reason | Completion Evidence |
| --- | --- | --- | --- |
| Read certificate details | Synchronous `GET` | Small result, fast read source, minimal side effects. | HTTP 200 with representation. |
| Edit shipment note | Synchronous `PATCH` + `If-Match` | Small write, immediate result expected. | 200/204 after commit per contract. |
| Issue certificate with external digital signature | Operation if duration varies / external dependency | Do not wait indefinitely on provider. | `SUCCEEDED` + certificate ID. |
| Upload video file | Upload can stream/chunk; transcode via job | Data transfer and media processing are two distinct phases. | Video processing operation terminal. |
| Export academic-year data | Job + result download | Large data, needs snapshot and artifact. | `SUCCEEDED` + download resource. |
| Send 100,000 emails | Batch job with progress/partial failure | Quotas, retries, and non-instant delivery. | Job outcome with processed/error counts. |
| Validate input JSON fields | Synchronous validation | Can reject quickly; no job needed. | 400/422 with field errors. |
| Look up product price from fast cache | Synchronous GET | Direct response needed, low cost. | 200, clear cache semantics. |
| Request refund through slow provider | Operation/payment status + idempotency | Outcome after timeout may be unknown. | Payment outcome from authoritative source. |
| Create webhook subscription | Can create resource synchronously, then verify async | Separates saving config from verifying callback. | Subscription state VERIFIED. |

This table is a **classification guide**, not a rigid rule. If latency, infrastructure, and commitments differ, a task in the table may choose another model as long as the trade-offs are explained.

## 29. Given–When–Then Acceptance Criteria

### AC-01 — Fast Tasks Are Not Unnecessarily Forced Into Jobs

```gherkin
Given the note-editing endpoint has stable latency within the request budget
And the business requires returning the committed result immediately
When a caller sends a valid PATCH for a shipment
Then the API returns the result synchronously per contract
And does not force the caller to create and poll an unnecessary operation
```

### AC-02 — Large Exports Do Not Hold Connections Until File Ready

```gherkin
Given an export may take several minutes and must continue if the browser closes
When an authorized caller submits an export request
Then the API durably records the operation before returning accepted
And returns an operationId and status URL
And the client does not need to keep the POST connection open to download the final file
```

### AC-03 — `202` Is Not Interpreted as Business Success

```gherkin
Given the certificate issuance task has multiple processing steps
When the API returns 202 with processingStatus PENDING
Then the client does not conclude the certificate has been issued
And can track the operation to SUCCEEDED or FAILED
```

### AC-04 — GET Status Returns 200 Even When Task FAILED

```gherkin
Given operation O has ended with processingStatus FAILED
When the client calls GET /v1/certificate-requests/O
Then the HTTP response may be 200 per the status-lookup contract
And the body records FAILED along with a stable failureCode
And the client does not treat HTTP 200 alone as certificate issuance success
```

### AC-05 — Disconnecting After Accepted Does Not Delete the Job

```gherkin
Given the API has persisted operation O and guaranteed worker pickup
When the client connection drops after successful admission
Then operation O remains within the retention period
And a worker can continue or recover per policy
And closing the tab does not automatically cancel the work
```

### AC-06 — Non-Durable Queue Must Not Return 202

```gherkin
Given the operation store or durable enqueue mechanism is unavailable
When a client submits a request to create a new task
Then the API does not pretend acceptance succeeded
And returns an appropriate infrastructure error per contract
And does not silently lose a job after telling the client 202
```

### AC-07 — Retrying the Same Intent Does Not Create a Second Job

```gherkin
Given a caller sent a POST with idempotency key K
And operation O was created but the HTTP response was lost
When the caller retries with the same payload and K within valid scope/TTL
Then the API returns O or its corresponding status per contract
And does not create additional operations or side effects due to the retry
```

### AC-08 — Reusing an Old Key With a New Payload Is Detected

```gherkin
Given K has been bound to an export request with filter F1
When the client sends the same K with an incompatible filter F2
Then the API returns an appropriate idempotency conflict error
And does not silently merge two intents into one operation
```

### AC-09 — Polling Is Bounded

```gherkin
Given operation O stays PENDING for a long time
When the client tracks O with a retry budget and deadline
Then the client applies backoff/Retry-After per contract
And stops when the budget is exhausted
And the displayed state is unconfirmed, not definitively FAILED
```

### AC-10 — Duplicate Webhook Delivery Does Not Duplicate Results

```gherkin
Given the provider emitted event E for operation O
And the consumer already processed E successfully
When the provider retries delivery of the same event E
Then the consumer identifies the duplicate by appropriate eventId/operationId
And creates no additional business side effects
```

### AC-11 — Webhooks With Invalid Signatures Are Not Trusted

```gherkin
Given the consumer only accepts webhooks with valid source proof
When a forged request carrying a CertificateIssued payload arrives without a valid signature
Then the consumer rejects it before updating data
And does not trust eventType/tenantId solely because they appear in JSON
```

### AC-12 — Canceled Jobs Are Not Treated as Instant Rollback

```gherkin
Given operation O has started calling an external provider
When a caller requests to cancel O
Then the API responds with cancel-requested semantics per contract
And does not claim all side effects rolled back before confirmation
And the client has a way to query the final status
```

### AC-13 — Cannot Read Another Tenant's Operations

```gherkin
Given operation O belongs to tenant A
And a caller from tenant B knows operationId O
When caller B calls GET status or result for O
Then the API does not return tenant A's sensitive data or status
And the request is rejected or hidden per policy
```

### AC-14 — Worker Crash Has a Recovery Mechanism

```gherkin
Given a worker is processing operation O
And the worker crashes before writing a terminal status
When the system detects the expired lease/heartbeat
Then O is recovered/retried or routed for review per policy
And does not stay RUNNING forever without alerting
```

### AC-15 — At-Least-Once Delivery Does Not Create Two Transactions

```gherkin
Given a worker called the provider successfully with business key B
And a crash occurred before acknowledging the queue
When the job is redelivered to a worker
Then the system uses idempotency/reconciliation by B
And does not execute an extra transaction beyond the accepted intent
```

### AC-16 — Queue Wait Time Is Measured Separately

```gherkin
Given the API returns 202 fast while workers are overloaded
When operations wait long in the queue
Then the system measures queue wait and end-to-end completion
And alerts when oldest pending age or backlog exceeds thresholds
And does not report work as complete merely because admission latency is good
```

### AC-17 — Results Are Authorized on Download

```gherkin
Given export O SUCCEEDED and generated a file containing tenant A's data
When a user without download permission accesses the result URL
Then the API denies access per current authorization/capability policy
And does not treat an unguessable operationId as download authorization
```

### AC-18 — Hybrid Responses Have Clear Schemas

```gherkin
Given an endpoint supports both synchronous results and accepted jobs
When processing finishes within the fast-path budget
Then the response is 200/201 with the published result schema
When processing needs to run in the background
Then the response is 202 with the published operationId/status URL
And the client SDK distinguishes both cases
```

### AC-19 — Late-Stage Failures Are Reported via the Operation

```gherkin
Given the API returned 202 upon accepting a task
And an external dependency causes an unrecoverable error
When the worker concludes the task failed
Then the operation transitions to terminal FAILED with a stable failureCode
And does not leave callers believing the initial 202 guaranteed success
```

### AC-20 — No Side Effects Before Admission Rejection

```gherkin
Given a request lacks permission to create a task or has an invalid payload
When the API handles admission
Then the API returns the appropriate 401/403/400/422 per contract
And does not enqueue side-effecting work for the rejected request
```

## 30. Practice Lab: Transcript Export and Certificate Issuance for a Learning Platform

**Context:** A training platform serving multiple organizations supports:

```text
GET   /v1/courses/{courseId}
PATCH /v1/courses/{courseId}
POST  /v1/reports/transcripts
GET   /v1/report-operations/{operationId}
GET   /v1/reports/{reportId}/download
POST  /v1/certificate-requests
GET   /v1/certificate-requests/{operationId}
POST  /v1/certificate-requests/{operationId}/cancel
```

- Reading course details typically finishes in 80–200 ms.
- Updating course descriptions typically finishes under 700 ms with version checking.
- Full-year transcript reports can take anywhere from several seconds to tens of minutes depending on student count.
- Certificate issuance requires calling a digital signature service with unpredictable response times.
- When an export completes, users need notification via dashboard or webhook.
- Multiple tenants exist; exports contain personal data, requiring strict authorization.

The durations are **hypothetical data for exercise purposes**.

### 30.1. Design Requirements

1. Classify each endpoint as **synchronous**, **background job**, **job tracking**, **result download**, or **cancellation request**; justify based on deadlines and side effects.
2. Write an evaluation table for export and certificate issuance: hypothetical median/p95/p99, client timeout, dependencies, resource cost, and irreversible steps.
3. Specify the milestone that qualifies `POST /v1/reports/transcripts` to return `202`.
4. Define operation ID, idempotency key, request ID, and their meanings across retries.
5. Write a `202` response with `Location`, `processingStatus`, `submittedAt`, and polling guidance.
6. Choose a status set for report operations and handle **partial success** when multiple students fail.
7. Specify where export results reside, how long they persist, when they can be downloaded, and who may access them.
8. When a webhook callback fails, which endpoint can the client use to reconcile?
9. Describe what happens when a client misses the POST response even though the server created the operation; what should the client do?
10. Design an admission quota for concurrent jobs per tenant and how to report `429`/`503`.
11. Set separate measurement targets for admission latency, queue wait, execution, terminal failure, and result availability.
12. Write at least four Given–When–Then acceptance criteria covering fast path, durable job, duplicate retry, wrong tenant, and dependency timeout.

### 30.2. Sample Solution for Export

Request:

```http
POST /v1/reports/transcripts HTTP/1.1
Host: api.school.example
Authorization: Bearer ACCESS_TOKEN_REDACTED
Idempotency-Key: transcript-year2026-tenantA-v1
Content-Type: application/json

{
  "academicYear": 2026,
  "courseIds": ["course_101", "course_102"],
  "format": "CSV"
}
```

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/report-operations/rop_2026_001
Retry-After: 5
Cache-Control: no-store

{
  "operationId": "rop_2026_001",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/report-operations/rop_2026_001"
}
```

Subsequently:

```http
GET /v1/report-operations/rop_2026_001 HTTP/1.1
Host: api.school.example
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "rop_2026_001",
  "processingStatus": "SUCCEEDED",
  "result": {
    "reportId": "rep_2026_001",
    "downloadUrl": "/v1/reports/rep_2026_001/download"
  },
  "completedAt": "2026-11-27T10:12:00Z"
}
```

Assume the result is generated under a defined snapshot/report policy. **`SUCCEEDED` is only valid if the artifact is actually ready per contract**, not just because a worker started uploading. The download endpoint must still enforce tenant permissions even after the operation completes.

### 30.3. More Complex Certificate Issuance Case

If the external digital signature service accepted the instruction but the HTTP response timed out, the worker must not blindly issue a new unlinked signing command. It needs a **provider request ID, idempotency key, or reconciliation endpoint** per the provider's contract. If the outcome is unclear, the operation can transition to `WAITING_EXTERNAL` or an equivalent status rather than immediately reporting `FAILED` and prompting the client to submit a duplicate command.

## 31. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| "Code uses async/await, so the API is already async." | Clients still wait for the final response and time out. | Distinguish implementation concurrency from the API contract. |
| "Any task over 5 seconds must return 202." | Imposes an arbitrary threshold disconnected from latency budgets. | Base decisions on tail latency, deadlines, side effects, and consumer needs. |
| "Just raising the timeout is enough." | Other clients/proxies still disconnect, holding resources long. | Evaluate the entire request path and task model. |
| "202 means the job certainly SUCCEEDED." | UI/SDK marks business state incorrectly. | 202 is accepted; terminal outcome comes from the status resource. |
| "200 from GET status means business success." | Ignores `processingStatus=FAILED`. | Read status and `failureCode`. |
| "A queue always makes jobs faster." | Queue wait increases; total completion may be longer. | Measure admission and end-to-end separately. |
| "Publishing a message in RAM and returning 202 is enough." | Crashes lose jobs already reported as accepted. | Use durable admission and recovery. |
| "If the response is lost, just POST again with a new key." | Creates duplicate side effects. | Keep the idempotency key for the same intent and reconcile. |
| "Operation ID is the same as request ID." | Cannot track workflow across retries. | Request ID is per attempt; operation ID is per job. |
| "Having an operation ID automatically makes it idempotent." | Two jobs can still produce the same side effect. | Apply idempotency at both admission and worker/provider layers. |
| "At-least-once messaging never duplicates." | Workers re-run after crashes. | Use deduplication and business idempotency. |
| "No status endpoint needed if we have webhooks." | Lost webhooks leave states unknown. | Provide reliable reconciliation if the business requires it. |
| "A webhook is the final response to the POST." | Conflates two independent HTTP exchanges. | A webhook is a new request with its own auth, retries, and ID. |
| "Downloading via an unguessable URL is secure enough." | Leaks another tenant's data. | Enforce authorization, capability expiry, and retention. |
| "A cancel request means rollback finished." | The provider may have already executed. | Distinguish cancel requested from terminal canceled. |
| "100% progress means the job committed." | Reports success prematurely. | Finalize terminal state based on business milestones. |
| "Only count completed jobs for SLOs." | Stuck jobs go uncounted. | Track backlog and oldest pending age. |
| "Changing 201 to 202 won't break clients." | Old clients lack polling code. | Manage status/schema changes and migrations. |
| "Every endpoint touching a queue must return 202." | Complicates tasks that already committed synchronously. | Separate the primary task from auxiliary side effects. |
| "Using SSE/WebSocket removes the need to persist jobs." | Dropping a connection loses state. | Progress streaming and durability are separate concerns. |
| "Rejecting overload after enqueuing is fine." | Work still runs while the client thinks it was rejected. | Settle admission and side effects before responding. |

## 32. Checklist for Identifying and Designing Asynchronous Tasks

- [ ] Described the **primary business action** and completion milestone needed by the client.
- [ ] Measured median, p95, p99, and variance instead of relying only on averages.
- [ ] Surveyed timeouts/deadlines from client through gateway to dependencies.
- [ ] Considered network loss, tab/mobile disconnects, and client retries.
- [ ] Identified whether the task is CPU/GPU-heavy, I/O-heavy, batch-oriented, or multi-dependency.
- [ ] Evaluated the need to survive crashes, restarts, or deploys.
- [ ] Considered partial success, progress, cancellation, artifacts, and notifications.
- [ ] Evaluated irreversible side effects and reconciliation needs.
- [ ] Evaluated peak load, queue capacity, tenant quotas, and admission control.
- [ ] Justified choosing **sync, async, hybrid, or streaming**.
- [ ] If kept sync, the final result finishes within the request budget under an appropriate SLO.
- [ ] If using async, **durable acceptance** occurs before returning `202`.
- [ ] Operation has a stable ID, states, terminal outcomes, and an authoritative status source.
- [ ] The `202` response exposes a status URL and clear schema; never fakes business success.
- [ ] Client has a GET operation path and polling/backoff/deadline guidance.
- [ ] If webhooks exist, they have authentication/signatures, event IDs, retry policies, and reconciliation.
- [ ] Idempotency keys and payload fingerprints are enforced at admission to prevent duplicate jobs.
- [ ] Workers have recovery, lease/retry policies, deduplication, and side-effect protection.
- [ ] External integrations have provider correlation/idempotency to handle ambiguous timeouts.
- [ ] Cancellation and partial-success policies do not overpromise rollback.
- [ ] Tenant-scoped authorization covers creation, viewing, cancellation, and result download.
- [ ] Tokens, callback URLs, and PII in queues, logs, and artifacts are protected.
- [ ] Retention, expiry, and business-result lookup policies exist after operations expire.
- [ ] `429`/`503` are used properly when durable acceptance is impossible, never fake `202`.
- [ ] Admission SLO is separated from completion SLO, with alerts for stuck jobs.
- [ ] Compatibility impact assessed if replacing 200/201 with 202 or adding hybrid responses.
- [ ] Acceptance tests cover timeouts, crashes, duplicate retries, wrong tenants, webhooks, polling, and final results.
- [ ] Runbooks exist for jobs stuck in `PENDING`/`RUNNING`, unresponsive providers, or ambiguous outcomes.

**Key takeaway:** A task is **unsuitable for a synchronous response** when its outcome **cannot reliably complete within the request deadline**, must outlive the connection, consumes heavy resources, spans multiple dependencies, or needs dedicated state and reconciliation. The solution is not simply "push to a queue and return 202": you must separate **durable acceptance** from **business success**, define operations and terminal states, allow clients to track or receive notifications, and preserve idempotency, authorization, and failure recovery. Only when these commitments are explicit can an API transition from synchronous waiting to asynchronous processing while remaining reliable and compatible with integrating systems.
