# Distinguishing Acceptance Errors from Runtime Execution Errors

## 1. A Successful HTTP Request Does Not Mean the Work Succeeded

An application requests generating a revenue report covering millions of transactions. The API authenticates the caller, validates parameters, writes a **job** to the database, and returns **202 Accepted**. Ten minutes later, the worker reads the data and discovers the source file is corrupted; the report cannot finish.

Looking only at the initial HTTP status, the client could mistake **202** for “report generated.” Conversely, if the backend tried to return **500** ten minutes later on that same request, it would violate the communication model: the initial HTTP response already ended. Errors occurring afterward must be surfaced through the **job state**, the status query API, or an agreed notification channel.

This lesson in the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module focuses on this boundary. Learners apply resource/URI design, HTTP methods and status codes, JSON/Problem Details contracts, idempotency, authentication/authorization, OpenAPI, and testing with Java/Spring.

The goal is designing an API that accurately answers two **distinct** questions:

1. **Acceptance:** “Does the system accept responsibility for processing this request?”
2. **Execution:** “Has the work completed, failed, been cancelled, or is it still running?”

> **Principle:** **Acceptance errors** are returned in the response to the job-creation request. **Execution errors** occur after the job has been accepted and must become **durable job state/outcome**. Never turn 202 into a promise of completion, and never turn every FAILED job into HTTP 500 when reading status.

## 2. Two Timelines and the Acceptance Commitment Point

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant D as Database + Outbox
    participant W as Worker
    participant X as Data source
    C->>A: POST /api/exports + Idempotency-Key
    A->>A: Auth, quota, validate admission
    A->>D: Persist job + outbox in transaction
    D-->>A: COMMIT
    A-->>C: 202 Accepted + Location: /api/export-jobs/J1
    Note over C,A: Job-creation HTTP request has ended
    D-->>W: Processing event (may redeliver)
    W->>X: Read data, generate report
    X-->>W: Source file format error
    W->>D: Persist FAILED + structured error
    C->>A: GET /api/export-jobs/J1
    A->>D: Read status with authorization
    D-->>A: FAILED
    A-->>C: 200 OK, body state=FAILED + error
~~~

On this timeline, there are **two independent commitments**:

- **Admission commitment:** after returning 202 under the **illustrative contract**, the server has durably persisted the job and has a mechanism to process or recover it.
- **Execution outcome:** only when state reaches **SUCCEEDED** with a usable result does the system claim the work succeeded.

Under **RFC 9110, HTTP 202 Accepted** means **accepted for processing, not yet completed**; HTTP itself does not require every server to write jobs to a specific DB. However, to design a reliable API, this lesson chooses the contract **only return 202 after durable persistence**. If that commitment cannot be established, the server must return an acceptance error rather than issuing a false 202.

### Two Types of Errors That Look Similar Yet Carry Different Responsibilities

| Case | Stage | Where represented | What the client should do |
|---|---|---|---|
| Malformed JSON | Pre-acceptance | **400 Bad Request** on POST | Fix the request |
| Lacks permission to create export | Pre-acceptance | **401/403** on POST | Authenticate or request permission |
| Tenant exceeded job quota | Pre-acceptance | **429** on POST, optionally Retry-After | Slow down or wait per policy |
| Database cannot save job | Pre-acceptance | **503/500** depending on cause; do not return 202 | Retry safely via idempotency/status check |
| Corrupted data file detected at minute 3 | Post-acceptance | **GET job: 200, state=FAILED, error=...** | Understand cause, fix source, and submit a new intent if appropriate |
| Temporary 503 from data provider while worker runs | Post-acceptance | **RUNNING/RETRYING**, then SUCCEEDED or FAILED | Monitor job; do not resend POST automatically |
| Status endpoint itself goes down | During status read | **503 on GET status** | Retry GET with backoff; do not assume the job FAILED |

**Key distinction:** The HTTP status code of **GET status** describes **whether reading status succeeded**; the **state** field in JSON describes **the job's outcome**. The two layers must never be collapsed into one.

## 3. Designing the POST Contract: Reject Before Accepting or Accept to Process?

Report creation business example:

~~~http
POST /api/exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: export-tenant27-20261118-01
Content-Type: application/json
Accept: application/json

{
  "reportType": "REVENUE",
  "from": "2026-11-01",
  "to": "2026-11-18"
}
~~~

The intake layer must decide quickly, before committing:

1. **Read request:** method, Content-Type, JSON, size, required fields.
2. **Authentication and authorization:** who may create reports, for which tenant/dataset?
3. **Admission-time validation:** date range, report type, source access permissions, and rules verifiable at reasonable cost.
4. **Rate limits/admission control:** per-tenant quotas, active/queued job limits, durable storage capacity, and permitted backlog depth.
5. **Intent deduplication:** does an existing operation already match this Idempotency-Key and fingerprint?
6. **Persist initial state:** **PENDING/QUEUED** job and dispatch trace; respond accepted only after commit.

### Status Matrix for Job Creation Requests

| POST HTTP status | Example | Meaning |
|---|---|---|
| **400 Bad Request** | Malformed JSON, improperly formatted parameter | Request not accepted |
| **401 Unauthorized** | Missing valid credentials | Not accepted |
| **403 Forbidden** | No permission on data/tenant | Not accepted |
| **409 Conflict** | Same idempotency key with conflicting operation per policy; business state conflict | No new job created; consult contract |
| **413 Content Too Large** | Upload/request body too large | Not accepted |
| **415 Unsupported Media Type** | Sending XML when endpoint only accepts JSON | Not accepted |
| **422 Unprocessable Content** | Syntactically valid request violating rules checked upfront | Not accepted |
| **429 Too Many Requests** | Caller rate/quota exceeded | No new job saved; may instruct wait |
| **503 Service Unavailable** | System temporarily unable to durably accept new work | Does not promise execution |
| **202 Accepted** | Job durably recorded for later processing | **Accepted**, does not mean succeeded |

The exact code for a given validation or conflict error remains a **documented API design choice**; the table does not replace all of HTTP semantics. In a heavily loaded service, **system-wide overload** typically fits 503, whereas **a tenant exceeding its rate limit** typically fits 429.

### Acceptance Response

~~~http
HTTP/1.1 202 Accepted
Location: /api/export-jobs/6f71b7d0-38a4-4de6-9d97-1e87d02bb122
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "6f71b7d0-38a4-4de6-9d97-1e87d02bb122",
  "state": "PENDING",
  "statusUrl": "/api/export-jobs/6f71b7d0-38a4-4de6-9d97-1e87d02bb122",
  "pollAfterSeconds": 3
}
~~~

**Location** points to the job monitoring resource. **pollAfterSeconds** is a field **defined by this API** to suggest polling cadence; it is not a mandatory HTTP field. Consume **202** solely as an acceptance notice, never automatically displaying “Report exported successfully.”

If the client times out **right after the DB commits but before receiving 202**, the outcome is **unknown to the client**. Retry with the **same Idempotency-Key** per contract or look up the operation—**never generate a new key**—to avoid creating two jobs.

## 4. Designing the Status Resource: Where Do Execution Errors Go?

The server exposes **GET /api/export-jobs/{jobId}** to read status. A compact, practical model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Admission commit
    PENDING --> RUNNING: Worker claim
    RUNNING --> RETRYING: Transient error
    RETRYING --> RUNNING: Backoff elapsed
    RUNNING --> SUCCEEDED: Result persisted
    RUNNING --> FAILED: Terminal error
    RETRYING --> FAILED: Retry budget exhausted
    PENDING --> CANCELLED: Cancelled before running
    RUNNING --> CANCELLED: Cancellation confirmed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

This model is an **illustrative contract**; a system may omit RETRYING if it only exposes PENDING/RUNNING/SUCCEEDED/FAILED/CANCELLED. Rules to publish: **terminal states**, transition rules, and how clients should react.

### When the Job Is Running

A successful status GET returns **200 OK** with **state=RUNNING**, progress if available, **resultUrl=null**, and **error=null**. It must not be treated as final.

### Job Fails During Execution: GET Can Still Return 200

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "6f71b7d0-38a4-4de6-9d97-1e87d02bb122",
  "state": "FAILED",
  "progressPercent": 65,
  "resultUrl": null,
  "error": {
    "type": "https://api.example.test/problems/source-schema-unsupported",
    "title": "Source data cannot be processed",
    "code": "SOURCE_SCHEMA_UNSUPPORTED",
    "detail": "An input file uses an unsupported schema version.",
    "clientAction": "CORRECT_SOURCE_AND_RESUBMIT"
  }
}
~~~

**Why does GET return 200?** The request to read status **succeeded**. The **FAILED** field states that the earlier background task failed. If the server returned 500 when reading a FAILED job, HTTP clients might keep retrying GET as if the status endpoint were broken, even though the terminal business outcome is already known.

In this example, **error** is an **error object nested inside the status representation**, inspired by the Problem Details structure. Because the response carries media type **application/json** for a job resource, it is **not a standalone HTTP Problem Details response**. When an API returns **application/problem+json**, it must pair it with the HTTP status of **the current request**, such as a GET result endpoint when unavailable or a rejected POST.

### Job Completed

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "6f71b7d0-38a4-4de6-9d97-1e87d02bb122",
  "state": "SUCCEEDED",
  "progressPercent": 100,
  "resultUrl": "/api/export-results/r-8472",
  "error": null
}
~~~

Only set **SUCCEEDED** once the result has been **durably saved, verified, and made retrievable** per contract. Finishing calculations in worker RAM or uploading an uncommitted file is not enough to promise the client can download the result.

On **GET /api/export-results/{resultId}**, if the file is not ready yet, the API can return **409 Conflict + Problem Details RESULT_NOT_READY** per contract; downloading the file must still enforce authorization. That does not change how **GET job status** returns state inside JSON.

## 5. Architectural Invariants to Avoid False Promises of Success

### Durable Acceptance Before 202

A reliable implementation uses **a database transaction + transactional outbox**:

~~~text
POST /api/exports
  → authenticate + authorize + validate + quota
  → transaction:
       INSERT job(PENDING, tenant, request fingerprint)
       INSERT outbox(JobRequested, jobId)
       COMMIT
  → 202 + Location /api/export-jobs/{jobId}

Outbox relay → durable queue → worker → update job state/result
~~~

If the app **persists the job and crashes before publishing to the queue**, the outbox retains the event for the relay to emit later. If the relay emits duplicates, the worker must deduplicate by **jobId/eventId**. If the queue is temporarily down after the outbox commits, the API **may** continue accepting requests and returning 202 provided it can guarantee later processing within published capacity and boundaries. Once backlog/storage exceeds safe intake capacity, admission control must **reject new jobs** instead of continuing to return 202.

**202 must never be used to “push errors out of sight”** without durability, retries, or clear ownership of execution. A background task living solely in web-process memory vanishes on deploy/restart.

### Controlled State Updates

- Only authorized workers/dispatchers may transition **PENDING → RUNNING**.
- Competing workers must use **atomic claim/lease/version** so two workers cannot finalize the same job with conflicting outcomes.
- **SUCCEEDED/FAILED/CANCELLED** are terminal under this contract; never silently move FAILED back to RUNNING without defining a new business retry flow.
- Writing terminal state and result metadata must be **consistent**: never publish SUCCEEDED while the file is unreadable; never report FAILED when downstream already committed a side effect without reconciliation.
- Audit logs and metrics must accurately capture stage, reason, and attempt count, avoiding using polling HTTP status codes to count successful jobs.

### Network Failure After Acceptance

Suppose DB commit succeeds, yet the connection drops before the response reaches the client. The client does not know whether a job exists. For endpoints with side effects or high cost:

~~~http
Idempotency-Key: export-tenant27-20261118-01
~~~

The server binds the key to **tenant + operation type + request fingerprint**, saves the admission outcome, and returns the **same jobId** on retries of the same intent. The same key with a different payload must be rejected per contract. **Idempotency-Key is not authorization**; every new request and status lookup must still verify permissions.

## 6. Security: Job Status Is Not Public Data

The path **/api/export-jobs/{jobId}** can expose progress, reports, errors, and links to sensitive data downloads. **An unguessable UUID does not replace authorization**.

- **Object-level permissions:** every GET status/result, error report download, cancel, and retry checks **tenant/owner/role**; unguessable UUIDs do not replace authorization.
- **Identity and keys:** derive tenant from the security context, never trusting a self-declared body field; scope Idempotency-Keys so they cannot be used to read someone else's response.
- **Error details:** strip stack traces, tokens, connection strings, and other tenants' data; record full details in access-controlled internal logs.
- **Artifacts:** result URLs use HTTPS without putting bearer tokens in query parameters; signed URLs must have tight scopes, TTLs, and permissions.
- **HTTP clients:** for private responses, apply **Cache-Control: no-store** per policy; CORS only allows permitted origins to read and never replaces access control.

Webhooks are an optional notification channel; messages can **arrive duplicated, late, or out of order**. Clients must verify signatures/timestamps/event IDs and re-query status when needed; servers must validate callback URLs, redirects, and egress to prevent SSRF.

## 7. Java/Spring Boot: Controller Returning 202 and Status Endpoint

Spring MVC / Spring Boot 3 example focusing on the HTTP contract. **ExportJobService** here is an application interface; its implementation must durably write job/outbox records and check permissions. The snippet omits database schemas, workers, and full security configuration.

~~~java
import java.net.URI;
import java.time.LocalDate;
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateExportRequest(
        @NotNull LocalDate from,
        @NotNull LocalDate to,
        @NotNull String reportType) {}

record JobAccepted(UUID jobId, String state) {}
record JobError(String type, String code, String detail, String clientAction) {}
record ExportJobView(
        UUID jobId, String state, Integer progressPercent,
        String resultUrl, JobError error) {}

interface ExportJobService {
    // Transactional: admit idempotent job + outbox, commit before return.
    JobAccepted accept(
            Authentication principal, String key, CreateExportRequest input);
    // Always authorize job against the authenticated principal.
    ExportJobView findVisible(Authentication principal, UUID jobId);
}

@RestController
@RequestMapping("/api")
class ExportJobController {
    private final ExportJobService jobs;

    ExportJobController(ExportJobService jobs) {
        this.jobs = jobs;
    }

    @PostMapping("/exports")
    ResponseEntity<ExportJobView> create(
            Authentication principal,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateExportRequest input) {

        JobAccepted accepted = jobs.accept(principal, key, input);
        URI statusUrl = URI.create(
                "/api/export-jobs/" + accepted.jobId());
        ExportJobView body = jobs.findVisible(
                principal, accepted.jobId());
        boolean terminal = switch (body.state()) {
            case "SUCCEEDED", "FAILED", "CANCELLED",
                 "PARTIALLY_SUCCEEDED" -> true;
            default -> false;
        };
        return ResponseEntity.status(
                    terminal ? HttpStatus.OK : HttpStatus.ACCEPTED)
                .location(statusUrl)
                .cacheControl(CacheControl.noStore())
                .body(body);
    }

    @GetMapping("/export-jobs/{jobId}")
    ResponseEntity<ExportJobView> getStatus(
            Authentication principal, @PathVariable UUID jobId) {
        ExportJobView body = jobs.findVisible(principal, jobId);
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(body); // Even when body.state() == "FAILED"
    }
}
~~~

**Considerations for real-world use:**

1. **Authentication** comes from Spring Security; **never** trust unverified caller-sent names or tenantIds. **findVisible** must enforce object-level authorization on every request.
2. **accept** must reject invalid input immediately (400/422), enforce quotas (429), and **commit job + outbox before 202**. It must not run the multi-minute export on the request thread.
3. POST retries with the same key/fingerprint must return the **same jobId**; key mismatches need dedicated errors; this controller snippet omits those exception handlers.
4. **GET status** returns **200** when the job is found, even with state FAILED. Only if the status store fails should **5xx** be returned for the GET itself.
5. The example chooses **202** while the operation is active and **200** when a duplicate-key POST finds a terminal job. The body is read from the authoritative state source rather than fabricating zero progress for an already-completed job.

### Handling Admission Errors in Spring

Configure **@RestControllerAdvice** to map validation/quota/capacity errors to **400/422/429/503 + Problem Details**. When returning 429, emit **Retry-After** only if a sensible wait interval exists. Worker exceptions occurring after 202 **do not pass through the POST request's handler**; the worker must record **job.state/error** and a correlation ID.

## 8. Worker State Transitions and Error Handling

Worker pseudocode highlighting error decision points:

~~~text
run(jobId):
    if !atomicClaimJob(jobId, workerLease):
        return                     # Another worker holds the lease
    mark RUNNING
    try:
        input = loadAuthorizedSourceSnapshot(jobId)
        result = generateExport(input)
        persistResultAndMetadata(result)
        transition RUNNING -> SUCCEEDED
    catch PermanentInputError e:
        transition RUNNING -> FAILED
            error = (SOURCE_SCHEMA_UNSUPPORTED, sanitizedDetail)
    catch TransientDependencyError e:
        if retryBudgetRemaining(jobId):
            scheduleBackoffWithJitter(jobId)
            transition RUNNING -> RETRYING
        else:
            transition RUNNING -> FAILED
                error = (DEPENDENCY_UNAVAILABLE, sanitizedDetail)
    finally:
        releaseLeaseIfStillOwner(jobId)
~~~

In production, **state transitions must be conditional on version/lease**, otherwise an old worker can overwrite newer state. **persistResultAndMetadata** and publishing SUCCEEDED must coordinate so there is never a gap of “SUCCEEDED yet file cannot be downloaded.”

**Classifying permanent vs. transient failures does not rely solely on downstream HTTP 4xx/5xx.** A 404 from a data source may be permanent if the object was deleted; a 429 from a provider can be retryable within a budget. Consider the downstream contract, deadlines, and side-effect risks.

### When Storing Error Results

Store minimal fields such as **jobId, state, error.code/type, timestamp, attempt count, correlationId**, and a reference to internal logs. Protect sensitive data with retention policies and access control. If a job fails due to an unexpected bug, the client-facing body should only contain **INTERNAL_PROCESSING_ERROR**, never exposing stack traces or SQL.

## 9. OpenAPI 3.1: Separating Admission and Execution State

~~~yaml
openapi: 3.1.0
info: {title: Exports API, version: 1.0.0}
paths:
  /api/exports:
    post:
      summary: Accept report creation
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, from, to]
              properties:
                reportType: {type: string}
                from: {type: string, format: date}
                to: {type: string, format: date}
      responses:
        '200':
          description: Duplicate-key request for a job already in a terminal state
          content:
            application/json:
              schema: {$ref: '#/components/schemas/ExportJob'}
        '202':
          description: Job recorded, not yet complete
          headers:
            Location:
              schema: {type: string}
              description: URI of the status tracking resource
          content:
            application/json:
              schema: {$ref: '#/components/schemas/ExportJob'}
        '400': {description: Invalid request}
        '403': {description: Forbidden}
        '422': {description: Admission-time validation failed}
        '429': {description: Acceptance quota exceeded}
        '503': {description: Unable to accept safely}
  /api/export-jobs/{jobId}:
    get:
      summary: Read job state, including FAILED
      parameters:
        - name: jobId
          in: path
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Job status retrieved
          content:
            application/json:
              schema: {$ref: '#/components/schemas/ExportJob'}
        '404': {description: Job does not exist or not disclosed}
        '503': {description: Status service temporarily unavailable}
components:
  schemas:
    ExportJob:
      type: object
      required: [jobId, state]
      properties:
        jobId: {type: string, format: uuid}
        state:
          type: string
          enum: [PENDING, RUNNING, RETRYING, SUCCEEDED, FAILED,
                 CANCEL_REQUESTED, CANCELLED, PARTIALLY_SUCCEEDED,
                 REQUIRES_RECONCILIATION]
        progressPercent: {type: [integer, 'null']}
        resultUrl: {type: [string, 'null']}
        error: {type: [object, 'null']}
~~~

This is an **illustrative contract**: a real API needs full **JobError** definitions, security schemes, tenant permissions, TTL/retention, idempotency mismatches, cancellation conditions, and webhooks if applicable. Crucially, **FAILED is a value of state inside the 200 response of GET status**, not a 500 status on the status-reading request.

## 10. Contract Testing and Fault Injection

### Recommended Matrix

| Test | Request / fault | Invariant to verify |
|---|---|---|
| **Invalid JSON / validation** | POST invalid request | 400/422, **no job/outbox created** |
| **Unauthorized** | POST from another tenant | 403/404 per policy, not accepted |
| **Quota full** | POST exceeding limit | 429, no new job, Retry-After if computable |
| **DB rollback** | Failure while writing job/outbox | Never return 202, no orphan job |
| **Successful commit** | Valid POST | 202 + Location, PENDING job persisted |
| **Lost response after commit** | Cut connection right after COMMIT | Retry with same Idempotency-Key returns **same jobId** |
| **Queue/broker outage** | Stop relay after COMMIT | Outbox remains, job queryable; retries on recovery |
| **Permanent worker failure** | Source has invalid schema | GET job **200 + FAILED**, accurate error.code |
| **Status service error** | Status-read DB unavailable | GET returns 503; **does not mutate job state to FAILED** |
| **Two workers claim same job** | Redelivery/lease race | Single terminal outcome, no duplicate side effects |
| **Cross-tenant** | Read/cancel/download another tenant's job | Never leak metadata, body, result, or errors |

### MockMvc Example Verifying Execution Errors Do Not Become HTTP 500

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ExportJobContractTest {
    @Autowired MockMvc mvc;

    @Test
    void failedJobIsReadableStatusNotHttp500() throws Exception {
        // Fixture: create job owned by test principal, terminal FAILED,
        // error.code=SOURCE_SCHEMA_UNSUPPORTED; configure auth as needed.
        String jobId = "6f71b7d0-38a4-4de6-9d97-1e87d02bb122";

        mvc.perform(get("/api/export-jobs/{jobId}", jobId))
           .andExpect(status().isOk())
           .andExpect(content().contentTypeCompatibleWith("application/json"))
           .andExpect(jsonPath("$.state").value("FAILED"))
           .andExpect(jsonPath("$.error.code")
                   .value("SOURCE_SCHEMA_UNSUPPORTED"));
    }
}
~~~

This is a **fixture-dependent test skeleton**, not an already-executed test. It needs seeded jobs, auth mocks/tokens, error records, and repositories to run. Add real integration tests through the database/broker and **post-commit fault tests**; MockMvc alone cannot prove outbox or recovery behavior.

### Verifying Client Experience

Clients should treat **202** as “Processing,” use **Location** for bounded polling, display **SUCCEEDED + resultUrl** on completion, or **FAILED + message/clientAction** when remediation is needed. When status GET returns **503**, status is merely temporarily unreadable: the UI should show “Unable to refresh progress,” never “Job failed.”

## 11. Exercise: Batch Import of 1,000 Orders

An API **POST /api/import-jobs** accepts a URL to a tenant's CSV file. The API checks caller permissions, request structure, and quota before recording the job. A worker downloads the file, validates each row, and creates orders. Suppose:

- Request A lacks permission to read the source data at acceptance time.
- Request B is valid; job J1 commits and returns 202. Later, the worker discovers 70/1,000 rows have invalid product codes.
- Request C is valid; job J2 is accepted. After creating 500 orders, the worker hits a downstream timeout; it is uncertain whether those 500 orders were confirmed by the partner.
- The client resends B with the same Idempotency-Key after missing the first response.
- While querying J1, the API's status database experiences a 10-second outage.

**Questions:** (1) Choose status codes for A and B; (2) describe two contract options for handling the 70 invalid rows; (3) for J2, may you mark it FAILED and retry the entire job without item-level deduplication? (4) which job does B's retry create? (5) when the status DB fails during GET J1, may it return 200/FAILED? (6) propose 5 tests and 4 metrics proving contract compliance.

### Reference Answers

1. **A:** 403 if authenticated without permission; **B:** 202 after commit, without claiming the import finished.
2. **70 invalid rows:** choose all-or-nothing (FAILED, using transactions/compensation) or PARTIALLY_SUCCEEDED with **930 succeeded / 70 failed**, an error report, and safe rerun support.
3. **J2:** do not retry the whole batch on downstream timeout; item-level deduplication, business references, and reconciliation are needed. When side effects are unclear, use a state requiring reconciliation.
4. **Retry B:** same key/scope/fingerprint must return **J1**, never creating J3; differing payloads are rejected.
5. **Status DB outage:** GET status can return **503**; never automatically flip J1 to FAILED.
6. **Tests:** 403 creates no job; 202 after commit; terminal/partial statuses; key retry returns same job; timeout mid-side-effects; status outage; cross-tenant. **Metrics:** admission rejects, queue age, job failure rate/code, outbox lag, reconciliation backlog, status GET 5xx.

## 12. Checklist and Conclusion

- [ ] POST returns **202 only after committing** job/outbox per contract; failure to accept returns proper admission errors (400/403/422/429/503).
- [ ] 202 response includes **Location/status URL** without claiming completed outcomes; retries with the same Idempotency-Key return the same job.
- [ ] GET status returns **200 with state FAILED** when reading the job succeeds; GET returns 5xx only when status storage itself fails.
- [ ] Admission errors use HTTP status codes and Problem Details; execution errors reside in **job error code/detail** without leaking secrets.
- [ ] Workers enforce controlled state transitions, bounded retries, outbox, deduplication/reconciliation when side effects are unclear, and explicit contracts for partial/cancel outcomes.
- [ ] Every endpoint to create/read/cancel/download checks tenant/owner; artifacts, webhooks, and callback URLs are protected.
- [ ] OpenAPI and contract/failure tests cover admission, execution, broker outages, status outages, partial results, and cross-tenant isolation.
- [ ] Metrics separate **accepted/rejected**, queue age, job success/failure, retries, outbox lag, status GET errors, and reconciliation.

**Conclusion:** An asynchronous REST API has **two distinct outcomes**: successful acceptance means responsibility was durably recorded per commitment; successful execution is only asserted once the job reaches a terminal state with a usable result. **Errors after 202** must be persisted on the job and queried via the status resource—never retroactively turning the finished POST response into 500.

### Reference Materials

- **RFC 9110 — HTTP Semantics:** 202 Accepted and interpreting HTTP statuses.
- **RFC 9457 — Problem Details:** representing errors of the current request.
- **OpenAPI 3.1:** 202 responses, Location, job states, and admission errors.
- **Spring Framework/Spring Boot:** MVC, ProblemDetail, transactions, validation, and security.
