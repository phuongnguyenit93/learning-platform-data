# 202 Accepted and Job Tracking Information

## 1. When a REST API Cannot Finish Immediately in One Request

A reporting application receives a request to **export six months of data**. The job must query multiple tables, aggregate data, and generate a file, taking anywhere from tens of seconds to several minutes. Holding the HTTP connection open until processing completes risks timing out at the browser, API gateway, or load balancer even while the job continues running.

Asynchronous design separates **accepting the request** from **completing the business work**:

1. The client sends **POST /report-jobs** with report parameters.
2. The server checks permissions, validates input data, and **records a trackable job**.
3. The server returns **202 Accepted**, along with information for the client to monitor it.
4. A worker processes in the background, updates status, and produces the result.
5. The client calls **GET /report-jobs/{id}** to view progress, the result, or the final error.

**Key takeaway:** **202 Accepted does not say the work succeeded**. It only indicates that the request has been accepted for processing, but processing is **not yet complete**. The job may later succeed, fail, or never execute. A 202 response is not a guarantee that a transaction committed or that the result resource already exists.

Within the **INTEGRATION_API_REST** module, this lesson focuses on HTTP semantics, resource/URI design and job-tracking contracts, reliable implementation with Java/Spring, and testing asynchronous behavior; it does not expand into a comprehensive message broker operations guide.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **202 Accepted**, **200 OK**, **201 Created**, and **303 See Other** in long-running workflows.
- Design a **status monitor resource** with a stable URI, states, result links, and expiration times.
- Understand the semantics and limits of **Location**, **Retry-After**, and **Cache-Control** during polling.
- Separate errors **at request acceptance** from errors **occurring after the job has been accepted**.
- Structure background processing in Spring with a durable state store, worker, and safe state transitions.
- Test 202 responses, state transitions, retries, authorization, and worker failure scenarios.

## 2. HTTP Semantics of 202 Accepted

### 2.1. Method, Status, and Completion Timing

According to **RFC 9110, Section 15.3.3**, **202 Accepted** indicates that the request has been accepted for processing, but the processing **has not been completed**; it might or might not eventually be acted upon. It is a **noncommittal** status code: HTTP has no standard mechanism to later emit a new status code to “complete” an already-returned 202 response.

Therefore, the API design should provide **a way to query status later** instead of expecting clients to interpret 202 as final success.

| Scenario | Common appropriate status | Meaning |
|---|---|---|
| GET a job's status and return JSON describing the job | **200 OK** | Status resource retrieved successfully, whether the job is still running or has failed |
| POST creates a resource and **creation is already complete** | **201 Created** | The new resource was created per the request semantics |
| POST requests long-running work, **not yet complete** | **202 Accepted** | Request accepted for later processing |
| GET status monitor succeeds, client is directed to the created result | **303 See Other** if the API chooses to redirect | Client follows Location via GET to fetch the result |
| Invalid or unauthorized request | **Appropriate 4xx** | Do not return 202 if the request has not been accepted |
| Cannot accept request because the system is currently unavailable | **503 Service Unavailable** or another cause-accurate code | Do not claim acceptance if the contract cannot be honored |

**Do not use 202 to “bypass” validation or authorization.** Errors determinable prior to acceptance—such as missing permissions, malformed payloads, or invalid report configurations—should be answered immediately with the appropriate HTTP code.

### 2.2. Which HTTP Methods Commonly Return 202?

In the report-export example, **POST /report-jobs** is a natural choice: the client requests creating a new job. Other APIs may use **PUT/PATCH/DELETE** with 202 when the effect is accepted but not yet completed, depending on the resource contract. **202 is not an HTTP method**, and it does not alter the safe/idempotent semantics of the method used.

Example:

~~~http
POST /report-jobs HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "type": "sales-summary",
  "from": "2026-01-01",
  "to": "2026-06-30"
}
~~~

A 202 response might be:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-8f27
Cache-Control: no-store
Retry-After: 3

{
  "id": "job-8f27",
  "state": "QUEUED",
  "statusUrl": "/report-jobs/job-8f27",
  "submittedAt": "2026-11-18T09:30:00Z"
}
~~~

This is an **illustrative API contract**. HTTP does not require 202 to include **Location** or **Retry-After**. RFC 9110 recommends that the 202 response representation describe the current status and point to or embed a **status monitor**; **Location pointing to the monitor** is a useful design convention, though it must be clearly documented.

### 2.3. Do Not Confuse Acceptance with Completion

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as REST API
    participant DB as Job Store
    participant W as Worker
    C->>API: POST /report-jobs
    API->>DB: Persist QUEUED job durably
    DB-->>API: Commit
    API-->>C: 202 + Location: /report-jobs/j-1
    W->>DB: Claim job, state=RUNNING
    C->>API: GET /report-jobs/j-1
    API-->>C: 200 {state: RUNNING}
    W->>DB: Store result and state=SUCCEEDED
    C->>API: GET /report-jobs/j-1
    API-->>C: 200 {state: SUCCEEDED, resultUrl: ...}
    C->>API: GET /reports/r-1
    API-->>C: 200 + report data
~~~

The **GET status monitor** response can carry **200** even when the job is **RUNNING** or **FAILED**. In that case, 200 means **status information was retrieved**, not “the job succeeded.”

## 3. Designing the Status Monitor as a REST Resource

### 3.1. URIs and Resource Structure

In this example:

- **POST /report-jobs**: accept a request to create a report-export job.
- **GET /report-jobs/{jobId}**: read the status of a job.
- **GET /reports/{reportId}**: read the output artifact once export completes.
- **DELETE /report-jobs/{jobId}**: *if supported by the API*, request cancellation or deletion of the job according to a defined contract.

Do not force clients to know broker addresses, topic names, worker instances, or internal queue keys. **The Job ID/URI is the HTTP contract**; workers are an implementation detail.

Example of a running monitor:

~~~http
GET /report-jobs/job-8f27 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-8f27",
  "state": "RUNNING",
  "submittedAt": "2026-11-18T09:30:00Z",
  "startedAt": "2026-11-18T09:30:04Z",
  "completedAt": null,
  "resultUrl": null,
  "failure": null
}
~~~

Example of a completed monitor:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-8f27",
  "state": "SUCCEEDED",
  "submittedAt": "2026-11-18T09:30:00Z",
  "startedAt": "2026-11-18T09:30:04Z",
  "completedAt": "2026-11-18T09:32:19Z",
  "resultUrl": "/reports/r-991",
  "failure": null
}
~~~

**resultUrl** only appears when the result is ready and the user has permission to access it. Do not return long-lived signed download URLs in logs or payloads if the application needs to issue temporary URLs at download time.

### 3.2. Job Lifecycle

A small state machine suitable for many problems:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED: POST accepted
    QUEUED --> RUNNING: Worker claims job
    RUNNING --> SUCCEEDED: Result completed
    RUNNING --> FAILED: Processing failed
    QUEUED --> CANCELLED: Cancelled before running
    RUNNING --> CANCELLATION_REQUESTED: Cancellation requested
    CANCELLATION_REQUESTED --> CANCELLED: Worker stops safely
    CANCELLATION_REQUESTED --> SUCCEEDED: Completed before cancel
    CANCELLATION_REQUESTED --> FAILED: Processing still failed
~~~

**QUEUED** and **RUNNING** are non-terminal states; **SUCCEEDED**, **FAILED**, and **CANCELLED** are terminal states in this example. **CANCELLATION_REQUESTED** does not assert that cancellation succeeded. Applications that do not support cancellation can omit cancellation states and endpoints.

| State | How the client should interpret it | Minimum fields |
|---|---|---|
| QUEUED | Accepted, waiting for processing | id, submittedAt, status URL |
| RUNNING | Processing in progress | id, startedAt; progress if meaningful |
| SUCCEEDED | Completed | completedAt, result URL/ID |
| FAILED | Did not complete | completedAt, safe error code and next action |
| CANCELLATION_REQUESTED | System is attempting to cancel | Timestamp and current state |
| CANCELLED | Cancelled per business rules | completedAt, do not pretend a result exists |

**Progress** such as 65% should only appear when there is a reliable way to compute it; otherwise, returning state and timestamps is enough. Do not increment percentages purely based on elapsed time and create false completion expectations.

### 3.3. Failure Outcome Belongs in the Job State

A job may fail **after** the POST request already received 202. You cannot go back and change the POST status to 500. The client queries the monitor:

~~~http
GET /report-jobs/job-8f27 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-8f27",
  "state": "FAILED",
  "completedAt": "2026-11-18T09:31:20Z",
  "resultUrl": null,
  "failure": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "Data source is unavailable. You can submit a new request later."
  }
}
~~~

**HTTP 200** is the status of a successful **GET /report-jobs/{id}** operation. **FAILED** is the status of the **background business work**. Only when **the monitor cannot be read** due to a server error should the GET response return an appropriate **5xx** code. Do not turn every FAILED job into HTTP 500 on the GET monitor endpoint and mislead HTTP client caches, retries, or error handlers.

If an error happens **at the POST step**, before the work is accepted, use 400/401/403/409/422/429/503... according to semantics, optionally with **application/problem+json** (RFC 9457). The **failure object inside the job** above is an application data contract, not a top-level Problem Details response by default.

## 4. Location, Retry-After, Content-Location, and Polling

### 4.1. Where Should Location Point?

By convention in this lesson, the **202** response sets:

~~~http
Location: /report-jobs/job-8f27
~~~

so the client knows the **monitor URI**. However, **Location on 202 is not defined by RFCs as “must point to a job monitor.”** The API contract must state clearly what URI it is, how it is authenticated, and when it can be accessed. If only **statusUrl in JSON** is provided without Location, clients can still work as long as the contract describes it.

**Content-Location** is a different header, used to identify the URI corresponding to the **returned representation** in specific HTTP contexts; do not mechanically substitute it for Location. For a simple API, **Location + statusUrl in body** or one of the two documented clearly is sufficient.

### 4.2. Retry-After Does Not Automatically Define a Polling Protocol for 202

Example response:

~~~http
HTTP/1.1 202 Accepted
Location: /report-jobs/job-8f27
Retry-After: 3
Content-Type: application/json
~~~

The **Retry-After** header has well-defined standard semantics in certain cases like **503** and redirect responses. For **202**, using it to suggest **“check status again in about 3 seconds”** is an **API convention**, not a mandatory polling rule established specifically for 202 by RFC 9110. If you choose to use it, documentation must state its meaning, **delay-seconds** or HTTP-date unit, and fallback when the header is absent.

You can instead use a **pollAfterSeconds** field in the body if you want to keep it separate from headers. Do not ask clients to poll immediately after 202, especially for long-running jobs.

### 4.3. Designing Bounded Polling

A well-behaved client:

1. Reads the monitor URI from Location or the response body per the contract.
2. Waits **at least the recommended interval**, optionally adding jitter so many clients do not check at the exact same moment.
3. Calls **GET monitor** and inspects both the HTTP status and the **state** field.
4. Stops on **SUCCEEDED / FAILED / CANCELLED**, or when the client-side deadline is reached.
5. On **SUCCEEDED**, follows **resultUrl** to retrieve the result if authorized.
6. On network/429/503 errors, applies bounded retry/backoff, without conflating a monitor GET failure with job failure.

~~~text
POST /report-jobs
  -> 202 + monitor URL
  -> wait 3 seconds (per contract)
  -> GET monitor -> 200 RUNNING
  -> wait per policy
  -> GET monitor -> 200 SUCCEEDED
  -> GET resultUrl -> 200
~~~

With thousands of clients, aggressive polling can overload the API. You can allow **ETag/If-None-Match on the monitor**, polling with backoff, long polling, or push mechanisms like webhooks/SSE depending on requirements; these are **optional additions**, not built-in properties of 202.

### 4.4. Caching Job Status

Because monitors often contain private data and change frequently, the example uses:

~~~http
Cache-Control: no-store
~~~

for both the 202 POST response and GET monitor. If the application intentionally uses HTTP caching, it must handle authorization, freshness, and validators accurately. A monitor with **RUNNING** cached too long can prevent clients from seeing **SUCCEEDED**; tenant A's monitor cached and served to tenant B is an authorization breach.

## 5. Result Resources, Redirects, and State Retention Lifecycle

### 5.1. Completed Work Does Not Need the Same URI

**/report-jobs/job-8f27** describes **progress**. **/reports/r-991** describes **the result**. Separating the two resources lets:

- The job have a queued/running/failed/cancelled lifecycle.
- The result have its own access permissions, retention TTL, and cache policy.
- Clients observe errors without knowing internal storage details.

In some APIs, the result is small enough to embed in the monitor when SUCCEEDED. For large files or datasets, **resultUrl** is cleaner.

### 5.2. Should You Use 303 See Other?

Once a job is **SUCCEEDED**, the API can pick one of two contracts:

**Option A — keep GET monitor always 200:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"job-8f27","state":"SUCCEEDED","resultUrl":"/reports/r-991"}
~~~

**Option B — optional redirect to the result resource:**

~~~http
HTTP/1.1 303 See Other
Location: /reports/r-991
~~~

**303** directs the client to another URI with **GET**, which works well when you want to route straight to the result. However, if the endpoint always redirects upon completion, clients wanting to read final job metadata need another way. Never return 303 before a valid result resource exists or expose a result URI prior to authorization checks. For this lesson and the Spring example below, we choose **Option A** so the monitor keeps a consistent schema.

### 5.3. Monitor Expiration and 404/410

Job status should not be kept indefinitely. The contract should specify:

- Minimum duration a job remains trackable after completion.
- How long the result is kept and how downloads may expire independently.
- For IDs that **do not exist or are not authorized to be disclosed**, returning **404** is the common choice.
- For jobs that **previously existed and were permanently deleted**, the server **may** return **410 Gone** if it can confirm that and intends to communicate it; it is not mandatory for every expired job to return 410.

An API should not leak another tenant's job history merely by distinguishing 404 from 410.

### 5.4. Job Cancellation Does Not Roll Back All Side Effects

If the API supports **DELETE /report-jobs/{id}** to request cancellation:

- **202** may be appropriate if the cancellation command was accepted but the worker has not stopped yet.
- **204** may be appropriate when the action has completed with no body returned.
- **409** may be appropriate when the job is already in a non-cancellable state.

Each choice must be defined in the contract. **CANCELLED** does not necessarily mean sent emails were unsent, published files were retracted, or executed payments were reversed. Irreversible side effects require dedicated business rules. In a system that does not support cancellation, do not expose DELETE merely because the job has a URI.

## 6. Conditions for Returning 202 Reliably

### 6.1. “Accepted” Must Have Proof

If a controller calls an in-memory **@Async** method and immediately returns 202, the process can crash before the worker executes. The client still holds a monitor URL, yet the server lost all record of the job. This is the gap between **HTTP acceptance** and **state durability**.

A reliable contract should stipulate: **only return 202 after committing a job record or durably writing the request to an ingestion system with suitable guarantees**. Depending on the system, you can use:

- **Database-backed job queue:** insert a job row in QUEUED state, commit, and have workers pick it up.
- **Durable message broker:** ensure the broker accepted the message under the appropriate acknowledgment mechanism, paired with a queryable monitor store.
- **Transactional outbox:** write the job/outbox in the same transaction, and have another process forward the command to the broker after commit.

Never make a blanket claim that **“pushing to a queue is exactly-once.”** Brokers can redeliver messages, workers can crash, and the same job can be retried. Side effects and final state must be protected.

~~~mermaid
flowchart LR
    C[Client] --> API[POST /report-jobs]
    API --> V{Validate + Authorize}
    V -->|Invalid| ERR[Appropriate 4xx]
    V -->|Valid| DB[(Commit Job QUEUED)]
    DB --> ACK[202 + Monitor URI]
    DB --> W[Worker claims atomically]
    W --> RUN[Perform data export]
    RUN --> END[(Persist SUCCEEDED / FAILED)]
    C --> STATUS[GET Monitor]
    STATUS --> END
~~~

If the DB cannot write the job or acceptance permissions/limits are not met, the server should return the **corresponding error code**, not a fake 202. For example, **429 Too Many Requests** when the client exceeds request limits, or **503 Service Unavailable** when the system is temporarily unable to accept work. An accepted job can still fail while running; that must be reflected through the monitor.

### 6.2. State Must Be Protected Against Out-of-Order Updates

When multiple workers scan the queue, they must not claim the same job simultaneously or let an old run overwrite a newer run's result. Use **atomic compare-and-set**, optimistic versioning, or DB locks.

Example claiming a job with a known ID in SQL:

~~~sql
UPDATE report_jobs
SET state = 'RUNNING',
    started_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :job_id
  AND state = 'QUEUED';
~~~

Only the worker receiving **affected rows = 1** has successfully claimed the job. Other workers must skip it; never see a QUEUED job via SELECT and assume ownership.

In production, **lease/heartbeat and recovery** are needed in case a worker dies while RUNNING. If lease reclamation is allowed, results from the old worker must be rejected using an **attempt token/fencing token** or equivalent update condition. For example, a final update should check **id + state + current attempt token**, not just **id**, to prevent an expired-lease worker from finishing late and overwriting the new worker's result.

### 6.3. When Has a Job Truly Succeeded?

Only transition to **SUCCEEDED** when **the result has been written and verified enough for the client to retrieve per contract**. For example, exporting a file:

1. Worker generates data and uploads the file.
2. Verify size/checksum and access permissions.
3. Persist result resource metadata in the store.
4. Transition the job to SUCCEEDED with the proper result URL/ID.

If the SUCCEEDED update occurs **before the file is readable**, the client sees completion but GET result returns 404. When two storage systems do not share a transaction, you need operation ordering, retry/reconciliation, and idempotent result publication so the final state never lies.

## 7. Java/Spring: Acceptance Endpoint and Monitor Read

The example uses **Spring Boot 3 / Spring Framework 6**, a REST controller, and a **database-backed job store**. The export API merely illustrates the required flow; service/repository types are application abstractions.

### 7.1. DTOs and REST Controller

~~~java
import java.net.URI;
import java.security.Principal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CreateReportRequest(
    @NotBlank String type,
    @NotNull LocalDate from,
    @NotNull LocalDate to
) {}

record JobFailure(String code, String message) {}

record ReportJobView(
    UUID id,
    String state,
    Instant submittedAt,
    Instant startedAt,
    Instant completedAt,
    String resultUrl,
    JobFailure failure
) {}

@RestController
@RequestMapping("/report-jobs")
class ReportJobController {
    private final ReportJobService service;

    ReportJobController(ReportJobService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<ReportJobView> submit(
            @Valid @RequestBody CreateReportRequest request,
            Principal principal) {

        // Service checks date range, report type, quota,
        // tenant, and persists job durably before returning.
        ReportJobView job = service.accept(request, principal);
        URI monitor = URI.create("/report-jobs/" + job.id());

        return ResponseEntity.accepted()
            .location(monitor)
            .header(HttpHeaders.RETRY_AFTER, "3")
            .cacheControl(CacheControl.noStore())
            .body(job);
    }

    @GetMapping(
        path = "/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<ReportJobView> status(
            @PathVariable UUID id,
            Principal principal) {

        // Service returns only jobs the caller is authorized to view.
        ReportJobView job = service.findVisible(id, principal);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(job);
    }
}
~~~

**Limitations and assumptions of the example:**

- **ReportJobService** must be implemented; the controller snippet alone cannot run a job.
- @Valid handles simple constraints; **from <= to**, time limits, report types, and permissions must be validated in the service.
- **Principal.getName() does not automatically represent an authenticated tenant**; extract tenant/roles according to your application's security model.
- **Location and Retry-After** reflect this API's convention, not mandatory requirements of 202.
- 400/401/403/404/422/429/503 errors must have proper error mapping. Never turn exceptions into 202.
- Example URIs are relative URI references; when clients sit outside a gateway, ensure URLs resolve properly against the public base URI.

### 7.2. Service: Commit the Record Before Returning 202

Minimal implementation interface:

~~~java
interface ReportJobService {
    ReportJobView accept(CreateReportRequest request, Principal caller);
    ReportJobView findVisible(UUID id, Principal caller);
}
~~~

Acceptance pseudocode:

~~~text
@Transactional
accept(request, authenticatedCaller):
    validate request and user/tenant quota
    job = new ReportJob(
        id = random UUID,
        tenantId = trusted tenant from auth,
        ownerId = trusted principal,
        state = QUEUED,
        submittedAt = now
    )
    persist job
    commit transaction
    return view(job)
~~~

A Spring-managed transactional method **commits when exiting the service call through the proxy**; only after the service returns successfully does the controller build the 202 response. For architectures publishing to a broker, use a matching transaction/outbox pattern so the DB does not commit while the queue command is lost. **Do not launch @Async inside a transaction and return immediately** as a durability guarantee.

### 7.3. Worker Using Durable State

An example worker structure can be implemented as follows:

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class ReportJobWorker {
    private final ReportJobProcessor processor;

    ReportJobWorker(ReportJobProcessor processor) {
        this.processor = processor;
    }

    @Scheduled(fixedDelayString = "${reports.worker.poll-ms:1000}")
    void poll() {
        processor.claimAndRunOne();
    }
}

// ReportJobProcessor is an assumed service:
// - claims job via atomic update/short transaction;
// - processes outside the claim transaction;
// - finishes with the right state + attempt token;
// - writes SUCCEEDED or FAILED and stores a safe failure code;
// - has lease/recovery if a worker stops mid-run.
~~~

This is a **skeleton**, not a full production implementation. Running @Scheduled requires enabling scheduling (e.g., **@EnableScheduling** in configuration), concurrency/transaction controls, and worker monitoring. **Do not keep a transaction open for the entire duration of generating a report** if claim, execution, and result publication can be safely separated.

### 7.4. Why @Async Alone Is Not Enough

~~~java
// Anti-pattern if the system promises durable storage without a job store:
@PostMapping("/reports/export")
ResponseEntity<Void> export() {
    exportService.startInMemoryAsyncTask();
    return ResponseEntity.accepted().build();
}
~~~

A restart or crash can lose the task. The client has no monitor URI to see what happened. **@Async is suited for running work asynchronously inside a JVM**, but by itself it **does not define a job resource, durable acceptance, retries, recovery, or client tracking**.

## 8. Authentication, Authorization, and Tracking Resource Limits

A status monitor can contain:

- Report type, date range, and filter criteria.
- Published outputs or links to private files.
- Error information tied to data or the system.

Therefore, **GET /report-jobs/{id} must perform authorization every time**; do not treat an unguessable ID as access control. For example:

| Request | Recommended behavior |
|---|---|
| Caller lacks valid authentication | **401 Unauthorized** per auth mechanism |
| Caller has permission and job is still retained | **200** with monitor |
| Job does not exist | **404 Not Found** |
| Caller is unauthorized to view another tenant's job | **403**, or **404** if policy hides existence |
| Job was deleted and server wants to state so explicitly | **410 Gone** when appropriate |
| Polling exceeds rate limit | **429 Too Many Requests**, optionally with Retry-After |

Jobs should store **tenantId/ownerId or an authoritatively determined permission scope**. Do not take a tenant from a client-supplied header/query parameter and treat it as authorization. When the result is downloaded via **GET /reports/{id}**, check authorization on the result resource as well, not only on the monitor.

### 8.1. Preventing Excessive Polling

An API can limit GET monitor requests per caller, tenant, or job. When exceeded, **429** is the appropriate code; clients read **Retry-After** if present and slow down. Add backoff/jitter and monitor polling rates to avoid many clients firing synchronized requests and causing traffic spikes.

### 8.2. Do Not Leak Technical Errors in Failure Payloads

When a worker fails, stack traces, trace IDs, and diagnostic events can be stored internally per policy; the public monitor should return only **a stable error code, safe message, and actionable guidance**. Do not expose SQL, hostnames, access tokens, object storage credentials, or raw exception messages in **failure.message**.

## 9. Retries When POST Times Out and Idempotency Semantics

The trickiest scenario: the server **committed the job** and sent 202, but the connection dropped so the client missed the response. If the client sends **POST /report-jobs** again and the API has no way to recognize the logical operation, it can create **two jobs exporting the same report**.

If the business requires deduplication, the API can support **Idempotency-Key**:

~~~http
POST /report-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: export-sales-2026-h1-9e31

{"type":"sales-summary","from":"2026-01-01","to":"2026-06-30"}
~~~

Key design requirements:

| Scenario | Behavior to clarify in the contract |
|---|---|
| Same key, same logical request, concurrent | Do not create two jobs; return the same monitor or retry status per contract |
| Same key after job has completed | Can return info for the existing job within the key retention window |
| Same key, different body | Reject misuse of the key; do not treat as a new job |
| Different keys | Independent logical operations, unless business rules impose additional deduplication |
| Retry after key TTL | Cannot promise eternal deduplication; publish TTL and history-lookup policy |

**Keys must be scoped by tenant/principal and operation type**, and stored/checked atomically with job acceptance. Do not treat a **correlation ID** or **server-issued job ID** as an automatic substitute for a client-provided idempotency key. This mechanism is distinct from 202; use it when the business contract needs it.

**Distinguishing 201 and 202:** if the request **solely asks to create a job resource** and that resource is already created, the API can reasonably return **201 Created**, even though the job's report processing is still pending. If the request is phrased as **“execute a report”** and execution was merely accepted, **202 Accepted** fits. Choose based on the semantics of **the resource requested**, and apply it consistently in OpenAPI. There is no rule that every long-running job creation must always use 202.

## 10. Describing the Contract with OpenAPI

An abridged OpenAPI 3.0.3 example for a contract choosing **202 + monitor**:

~~~yaml
openapi: 3.0.3
info:
  title: Asynchronous Reports API
  version: 1.0.0
paths:
  /report-jobs:
    post:
      summary: Accept a report export request
      description: >
        The API returns 202 only after durably persisting the job.
        Location points to the monitor URI under this contract.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [type, from, to]
              properties:
                type: {type: string, enum: [sales-summary]}
                from: {type: string, format: date}
                to: {type: string, format: date}
      responses:
        "202":
          description: Accepted, processing not yet complete
          headers:
            Location:
              description: URI of the job monitoring resource
              schema: {type: string, format: uri-reference}
            Retry-After:
              description: >
                API convention: suggested wait time before the next monitor GET
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/JobView"
        "400": {description: Invalid parameters}
        "401": {description: Unauthenticated}
        "403": {description: Forbidden}
        "422": {description: Business validation failed}
        "429": {description: Acceptance limit exceeded}
        "503": {description: Temporarily unable to accept requests}
  /report-jobs/{id}:
    get:
      summary: View job status
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      responses:
        "200":
          description: >
            Monitor retrieved successfully; state may be FAILED
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/JobView"
        "401": {description: Unauthenticated}
        "403": {description: Unauthorized}
        "404": {description: Job not found or not disclosed}
        "410": {description: Job permanently deleted if supported by API}
        "429": {description: Too many polling requests}
components:
  schemas:
    JobView:
      type: object
      properties:
        id: {type: string, format: uuid}
        state:
          type: string
          enum: [QUEUED, RUNNING, SUCCEEDED, FAILED,
                 CANCELLATION_REQUESTED, CANCELLED]
        submittedAt: {type: string, format: date-time}
        startedAt: {type: string, format: date-time, nullable: true}
        completedAt: {type: string, format: date-time, nullable: true}
        resultUrl: {type: string, nullable: true}
        failure:
          nullable: true
          allOf:
            - $ref: "#/components/schemas/JobFailure"
      required: [id, state, submittedAt]
    JobFailure:
      type: object
      properties:
        code: {type: string}
        message: {type: string}
      required: [code, message]
~~~

In production, add **security schemes**, **application/problem+json** error schemas, cache headers, and other application-specific responses. OpenAPI **does not by itself implement** durability, polling, transactions, or access control.

## 11. Testing the HTTP Contract and Job Lifecycle

### 11.1. Core Test Matrix

| ID | Condition | What must be verified |
|---|---|---|
| T01 | Valid POST | **202**, valid Location, body contains id/state, and job is durably persisted |
| T02 | GET monitor right after 202 | **200**, correct job and non-terminal state |
| T03 | Worker starts processing | GET returns **RUNNING**, no fabricated result URL |
| T04 | Worker completes | GET returns **SUCCEEDED** and result URL is readable with proper permissions |
| T05 | Worker fails after 202 | GET still returns **200**, state **FAILED**, safe failure code |
| T06 | Invalid POST payload or unauthorized | Appropriate 4xx returned, **no job created** |
| T07 | Cannot commit to job store | No fake 202 returned; no orphan job created |
| T08 | Two POSTs with same Idempotency-Key | One logical job, duplicate handled per contract |
| T09 | Worker dies while RUNNING | Lease/recovery works, not stuck forever or overwritten |
| T10 | Two workers claim same job | Only one worker holds a valid attempt |
| T11 | Caller from another tenant GETs monitor | 403/404 per policy, no info leaked |
| T12 | Client polls too aggressively | 429 or throttling per contract |
| T13 | Job past retention period | 404/410 per policy, no history leaked |
| T14 | Cancel requested right as job completes | One valid terminal state, no backward state transition |
| T15 | SUCCEEDED while result not ready | **Unacceptable**; only succeed once result is accessible |

**The value of tests** lies in observing the **HTTP response, job record, result, and side effects**, not just status 202.

### 11.2. MockMvc: Create Job Then GET Monitor

Example using Spring Security Test for a simulated principal:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Test
void acceptedJobHasReadableMonitor() throws Exception {
    MvcResult created = mockMvc.perform(
            post("/report-jobs")
                .with(user("alice"))
                .contentType("application/json")
                .content("""
                    {
                      "type":"sales-summary",
                      "from":"2026-01-01",
                      "to":"2026-06-30"
                    }
                    """))
        .andExpect(status().isAccepted())
        .andExpect(header().exists("Location"))
        .andExpect(jsonPath("$.state").value("QUEUED"))
        .andReturn();

    String monitor = created.getResponse().getHeader("Location");

    mockMvc.perform(get(monitor).with(user("alice")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.state").value("QUEUED"))
        .andExpect(jsonPath("$.id").exists());
}
~~~

This is an **illustrative test snippet**: it assumes MockMvc is configured, an isolated test job store exists, and a worker does not automatically transition QUEUED before the GET. In a real environment, you can disable the scheduler and **drive the worker via a fixture**; otherwise, strictly asserting QUEUED after 202 can become flaky if the worker already moved it to RUNNING.

The snippet assumes the test class declares an injected **MockMvc mockMvc** (e.g., via **@SpringBootTest** and **@AutoConfigureMockMvc**) along with security fixture configuration. For controllers with CSRF protection, the POST test must include a valid CSRF token per configuration. Without authentication/CSRF, the test may return 401/403 before reaching the controller.

### 11.3. Testing the Lifecycle Without Depending on Wall-Clock Time

A good integration test can do:

~~~text
Arrange:
    create authorized test user/tenant
    use real test DB, worker controlled via test fixture
    build valid request
Act:
    POST /report-jobs
Assert:
    202, Location, job committed in store

Act:
    fixture.claim(jobId)
    GET monitor
Assert:
    200, state RUNNING

Act:
    fixture.complete(jobId, resultId)
    GET monitor
    GET resultUrl
Assert:
    200, state SUCCEEDED, result readable

Act:
    create another job, fixture.fail(jobId, "SOURCE_UNAVAILABLE")
    GET monitor
Assert:
    200, state FAILED, error does not leak stack trace
~~~

Do not rely on **Thread.sleep(5000)** as the primary way to wait for a worker. Use a fixture to trigger state transitions explicitly or poll with a clear deadline/condition. If the test runs the scheduler directly, assert the eventual outcome rather than assuming the job is guaranteed to remain QUEUED immediately after 202.

### 11.4. Testing Retries and Multiple Instances

At the HTTP integration level:

1. Send two POSTs with the **same key/payload** nearly concurrently across two API instances sharing a DB.
2. Verify only one job is created for that scope/key and response/monitor bodies adhere to the contract.
3. Start two workers racing to claim; check **affected rows/attempt tokens** and ensure no duplicate side effects.
4. Simulate a worker crashing after claiming; expire the lease using a fake clock or test control and verify safe reclamation.
5. Simulate losing the response **after commit**; retry and verify no new job is created.

Testing a mocked service inside the JVM is usually insufficient to prove transaction, locking, and durability races. Test against a database engine close to production; also test through a real gateway to verify Location, HTTPS base paths, auth, and cache headers on the actual path.

## 12. Case Study: Month-End Sales Report Export

An enterprise allows managers to export 12-month reports. Data volume is large and file generation cannot finish within normal HTTP timeouts.

**Chosen contract:**

| Action | HTTP | Outcome |
|---|---|---|
| Submit valid request | POST /report-jobs → **202** | Monitor URI, state QUEUED |
| View running job | GET /report-jobs/j-42 → **200** | state RUNNING |
| View completed job | GET /report-jobs/j-42 → **200** | state SUCCEEDED, resultUrl |
| Download file | GET /reports/r-42 → **200** | Result file if authorized |
| View failed job | GET /report-jobs/j-43 → **200** | state FAILED, business error code |
| Client from another tenant views job | GET /report-jobs/j-42 → **404** per hiding policy | Does not leak status or file link |

### Scenario 1: DB Commits Job, Worker Has Not Run Yet

The server committed the QUEUED job, but workers lack capacity to start right away. Returning **202** remains consistent with the contract: the job was accepted for later processing without promising a completion time. The monitor shows QUEUED and the client polls with bounds.

If the queue exceeds intake capacity **before creating the job**, the API should apply admission control and return an appropriate error such as **429/503**, instead of creating infinite jobs without capacity to process them per policy.

### Scenario 2: Worker Loses Connection to Data Source

The worker transitions the job to **FAILED**, recording **SOURCE_UNAVAILABLE**, timestamp, and internal details in access-controlled logs. GET monitor still returns **200** with **state FAILED**; the user can submit a new request when conditions permit. The client does not need to interpret a 500 from the status monitor API to know the job failed.

### Scenario 3: Client Loses the 202 Response

POST created **j-42**, but the response was lost. The client retries with the same **Idempotency-Key**. If the API implements deduplication, the server recognizes the original request and returns **j-42**'s details per contract without creating **j-44**. If deduplication is not supported, clients must be warned that retrying POST can create a second job.

### Scenario 4: User Leaves the Page and Comes Back

The frontend can store the **monitor URI/job ID** in application state or retrieve the user's job list via an authorized endpoint. When returning, it calls GET monitor instead of tying job execution to the browser tab's lifecycle. **There is no need to keep the POST HTTP request open** until the export finishes.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| “202 means processing succeeded” | 202 only indicates acceptance; the job may fail or not complete |
| “Returning 202 means the server will automatically call the client back when done” | HTTP does not push a new response on its own; a monitor, polling, or notification mechanism must be designed explicitly |
| “202 always requires Location” | Location is a useful convention for the monitor in this contract, not a mandatory rule of status 202 |
| “Retry-After on 202 is standard polling across all APIs” | Polling hints via Retry-After on 202 must be defined by the API contract |
| “GET monitor must return 202 while the job is RUNNING” | Usually **200** because reading the monitor succeeded; the running state is in the body |
| “If a job is FAILED, GET monitor must return 500” | GET can return 200 with state FAILED; 500 is for errors retrieving the monitor itself |
| “@Async + 202 means durable jobs” | @Async does not provide persistence, monitoring, or recovery on its own |
| “Pushing a message to a broker guarantees exactly-once” | Redeliveries/crashes can happen; idempotency, claiming, and side effects must be handled |
| “Retrying a POST request always creates only one job” | Not by default; requires a dedup/idempotency contract |
| “Job ID is an authorization secret” | Every monitor and result request must enforce authorization |
| “If a job is SUCCEEDED, the file definitely exists” | Only true if the system sets SUCCEEDED after the result is ready and verified |
| “Cancelling a job means all side effects rolled back” | Dedicated cancellation/compensation rules are required for side effects |
| “Enable caching on GET monitor to cut polling without considering state” | Stale caches can keep showing RUNNING or leak one user's job to another |

## 14. Design and Testing Exercise

An API needs to generate a **branch revenue summary file**; processing runs in the background and only the branch manager may view the result.

### Requirements

1. Write the request and response for **POST /exports**, choosing **202** under the contract “export request accepted”; include a monitor URI.
2. Define the **GET /exports/{id}** body for **QUEUED, RUNNING, SUCCEEDED, FAILED**. Do not leak source data or stack traces.
3. Explain when to use **200** vs **303** on the monitor when SUCCEEDED; pick one option and keep it consistent.
4. If the user retries POST after a timeout, what mechanism prevents creating two jobs? What if two POSTs are genuinely independent?
5. If two workers try to claim the same job, what DB invariant must be enforced? If a worker disconnects while RUNNING, how does recovery work?
6. Write three HTTP tests, two race/retry tests, and two relevant authorization tests.
7. Propose a polling policy so 10,000 clients do not call GET monitor every 100 ms.

### Reference Solution Outline

- **Successful POST:** persist job durably, return **202** with **Location: /exports/{id}** and body containing **id, state, submittedAt**; body may specify a polling interval by convention.
- **GET monitor:** return **200** for QUEUED/RUNNING/SUCCEEDED/FAILED. SUCCEEDED includes resultUrl; FAILED includes a safe failure code. If choosing **303** on completion, document the redirect and how to inspect job metadata.
- **Retry:** use Idempotency-Key scoped by user/tenant and request fingerprint, handling concurrency via DB constraints; different keys represent independent operations if business rules allow.
- **Worker:** atomic claim with attempt token/lease; recovery prevents two workers from both publishing results or emitting duplicate side effects.
- **Tests:** verify 202 has a readable monitor, transitions to SUCCEEDED, FAILED is represented in a 200 body, invalid requests create no job, two requests with the same key do not create two jobs, and tenant B cannot read tenant A's monitor or file.
- **Polling:** start with the API-suggested wait, then bounded backoff/jitter, honoring 429 and client deadlines; stop polling on terminal states.

## 15. Checklist and Reference Standards

- [ ] Distinguished **accepted** from **completed**; never claim 202 means successful business completion.
- [ ] POST/PUT/PATCH/DELETE and resource URIs accurately reflect the operation requested by the client.
- [ ] 202 response describes current state and tracking mechanism; Location/statusUrl have a clear contract.
- [ ] If using Retry-After on 202, clients know it is an **API polling convention**.
- [ ] Return 202 only after meeting acceptance/persistence policy; never lose jobs on server restart.
- [ ] Monitor has a clear state schema, terminal states, and safe result links.
- [ ] GET monitor separates **HTTP status** from **job state**; FAILED is not arbitrarily turned into HTTP 500.
- [ ] Polling limits, cache policy, monitor/result retention, and 404/410 handling are defined.
- [ ] Every job/monitor/result checks authorization by principal/tenant.
- [ ] Worker performs atomic claiming, manages retries/leases, and never publishes SUCCEEDED before the result is ready.
- [ ] If POST can retry after timeout, an idempotency strategy is published.
- [ ] Worker failures store safe error codes; internal logs are diagnostic without leaking into responses.
- [ ] Tests cover HTTP 202/200/4xx, state transitions, concurrent retries, worker crashes, and cross-tenant access.
- [ ] OpenAPI documents Location, response schemas, error codes, and job retention duration.

References:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): meanings of **202 Accepted**, **201 Created**, **303 See Other**, **Location**, and HTTP codes.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured HTTP errors at acceptance/retrieval.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): **429 Too Many Requests** for polling limits.
- [Spring Framework — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): **@Scheduled**, **@Async**, and limitations of in-JVM background processing.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transactions and commit timing.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): documenting 202 responses, headers, schemas, and monitoring resources.

**Key takeaway:** **202 Accepted** confirms a request **has been accepted but is not yet complete**. A useful REST API guides clients to a **status monitor** with proper access control, reliable states, final failure reporting, and a result path once ready. Design quality is proven by **durable acceptance, state transitions, the HTTP contract, and testing**—not merely by returning 202 quickly.
