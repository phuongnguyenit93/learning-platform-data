# 303 See Other to Direct Clients to Results When Appropriate

## 1. The Problem: Once Background Work Finishes, Where Does the Client Fetch the Result?

A REST API lets users export revenue reports. Aggregating millions of records can take tens of seconds or several minutes; keeping a POST connection open until the report finishes easily causes timeouts across clients, gateways, and load balancers. The usual design is to **accept the request, create a background job, and let the client monitor progress**.

Once the job finishes, there are two distinct resources:

- **Job resource**, e.g., **/jobs/job-71**, describing progress and processing outcome: QUEUED, RUNNING, SUCCEEDED, or FAILED.
- **Result resource**, e.g., **/reports/report-92**, holding the final report ready for download or viewing.

An important question arises: when the client GETs a succeeded job, should the API return JSON containing a URL or **direct the client to switch to GETting the result**? Status **303 See Other** is an appropriate option when the server wants to say: *the next information to fetch resides at another resource; retrieve the URI in Location*.

This lesson belongs to the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module, set in the context of REST API design covering resources, URIs, methods, HTTP status codes, data contracts, idempotency, OpenAPI, security, and Java/Spring testing.

**Objective:** understand 303 accurately, choose the right moment to redirect, build the 202 → job monitor → 303 → result contract, handle error states, and design practical security and tests. The focus is **directing clients to the result of a completed job**, not surveying every queue model or every redirect code.

## 2. HTTP Semantics of 303 See Other

According to **RFC 9110 (HTTP Semantics)**, **303 See Other** is a redirect response indicating that the server is pointing to another resource via the **Location** header. The user agent may perform a **retrieval request** at that URI—typically **GET** (or HEAD if appropriate)—to obtain an indirect response related to the original request.

~~~http
HTTP/1.1 303 See Other
Location: /reports/report-92
Cache-Control: no-store
~~~

Three points to distinguish:

1. **303 does not contain the result itself**. It indicates where the result can be retrieved; the client must make a request to Location.
2. **303 does not preserve POST to resend to the target**. After a POST, a user agent following 303 normally switches to GET/HEAD rather than replaying the POST body at the new URI.
3. **303 does not implicitly declare that a resource was just created**. It states *where to fetch an indirect response*. If a new resource was created directly, **201 Created + Location** has its own semantics and is usually clearer.

The Location URI can be relative; in the example **/reports/report-92** resolves against the URI of the request that produced the response. When emitting an absolute URL, the server must use a trusted public origin rather than assembling it from an arbitrary client-controlled Host header.

### 2.1. Compared with Neighboring Status Codes

| Code | Primary meaning in this flow | When appropriate |
| --- | --- | --- |
| **200 OK** | Job or result retrieved successfully, optionally with representation. | GET job still RUNNING; GET final report. |
| **201 Created** | Request created a new resource. | POST creates a resource immediately and needs to announce the new URI. |
| **202 Accepted** | Request accepted but **not yet complete**; final outcome not yet guaranteed. | POST starts long-running background work. |
| **303 See Other** | Another resource should be retrieved for the indirect response. | GET on a SUCCEEDED job redirects to GET the final report. |
| **302 Found** | Temporary redirect with historically inconsistent method-changing behavior. | Less clear than 303 when the intent is POST → GET. |
| **307 Temporary Redirect** | Temporary redirect **preserving the method**. | Unsuitable for turning job-creation POST into report GET. |
| **308 Permanent Redirect** | Permanent redirect **preserving the method**. | Unsuitable for dynamic job state transitions. |

**Do not treat 202 and 303 as equivalent ways to say “processing”**: 202 can accompany a monitoring resource; 303 should point to a target meaningful for the client to retrieve at that stage. For jobs still QUEUED/RUNNING, returning 303 to a report that does not yet exist only sends the client into a 404 or a loop.

## 3. End-to-End Contract: POST → 202 → GET job → 303 → GET result

### 3.1. Creating the Job

~~~http
POST /exports HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: export-req-9ad1
Content-Type: application/json

{"format":"csv","period":"2026-10"}
~~~

The server persists the accepted request and creates a trackable job:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/job-71
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-71",
  "state": "QUEUED",
  "monitorUrl": "/jobs/job-71",
  "pollAfterSeconds": 3
}
~~~

**202 does not promise the job will succeed.** In this example contract, **Location** on the 202 response points to the **job monitor**, not the final report; this is an application convention that must be documented clearly. A Location header on 202 **does not compel user agents to redirect automatically** the way 303 does. Clients explicitly read monitorUrl or Location per the contract.

**pollAfterSeconds** is a custom API field suggesting a polling interval, not a standard HTTP element. Some systems use **Retry-After** for polling hints; if used on 202/200, state clearly that it is an API convention and do not assume every HTTP client understands and executes it automatically.

### 3.2. Job Still Running

~~~http
GET /jobs/job-71 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-71",
  "state": "RUNNING",
  "progress": 65,
  "pollAfterSeconds": 3
}
~~~

**200** means GETting the job resource succeeded, **not that the business report finished**. Clients inspect the state field rather than treating every HTTP 2xx as SUCCEEDED.

### 3.3. Job Succeeded

On a subsequent GET, the server sees the job is **SUCCEEDED**, the result is ready, and an authorized URI exists:

~~~http
GET /jobs/job-71 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 303 See Other
Location: /reports/report-92
Cache-Control: no-store
~~~

The client follows Location via GET:

~~~http
GET /reports/report-92 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: text/csv
Content-Disposition: attachment; filename="revenue-2026-10.csv"
Cache-Control: private, no-store

date,total
2026-10-01,1200
~~~

The snippet illustrates the flow, not a single monolithic HTTP connection trace. **Status 303 belongs on the GET job response**, while **200 belongs on GET result**. For large files, the result endpoint can support Range/206 per file-download contracts; **303 does not replace** those mechanisms.

### 3.4. Sequence Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as REST API
    participant Q as Job Store / Queue
    participant W as Worker
    C->>API: POST /exports + Idempotency-Key
    API->>Q: Persist job durably
    API-->>C: 202 Location /jobs/71
    Q->>W: Dispatch work
    C->>API: GET /jobs/71
    API-->>C: 200 state RUNNING
    W->>Q: Store result and mark SUCCEEDED
    C->>API: GET /jobs/71
    API-->>C: 303 Location /reports/92
    C->>API: GET /reports/92
    API-->>C: 200 CSV / JSON
~~~

**Precondition before 303:** the result must actually be readable, required metadata/paths must be committed, and the client must be eligible for authorization to fetch the result. Marking SUCCEEDED before the file or result record is ready can redirect clients to a 404, creating a completion-boundary race condition.

## 4. Not Every Completed Job Should Return 303

Multiple valid designs exist. **303 is an option**, not a mandatory rule for all asynchronous APIs.

| Scenario | Reasonable choice | Trade-off |
| --- | --- | --- |
| Job SUCCEEDED with a dedicated result resource fetched via GET. | **303 + Location** on GET monitor. | Clients immediately receive the result if the HTTP library follows redirects; job status metadata can be hidden. |
| Clients need job details, duration, logs, errors, or progress after completion. | **200 OK** with state SUCCEEDED and a **resultUrl** field. | Clients must explicitly call GET result, yet always retain access to job metadata. |
| Job completes synchronously inside POST and creates a new resource. | **201 Created + Location** per resource-creation semantics. | No monitor pattern needed if no background work exists. |
| POST is an action needing transition to an existing confirmation/result GET page. | **303 immediately after POST** when the target URI is already meaningful to fetch. | Fits POST/Redirect/GET, with no queued state to track. |
| Job FAILED or CANCELLED. | **200** on GET monitor with state FAILED/CANCELLED; business error in body per contract. | Avoids redirecting to a nonexistent success result. |
| Result expired or revoked. | **404/410/403** per lifecycle/permission policy, or keep job metadata showing result is gone. | Never emit 303 pointing to a resource known to be inaccessible. |

### 4.1. 303 Immediately After POST

**POST/Redirect/GET** is a different case: the server processes POST and returns **303 + Location** to an already-available confirmation/result page for the client to GET, preventing form resubmission on page reload. If POST creates a new resource directly, **201** is usually clearer; if it only accepts a pending job, use **202**. Do not pick 303 merely because the request method is POST.

### 4.2. When You Want to Keep Clients on the Monitor Resource

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"job-71","state":"SUCCEEDED","resultUrl":"/reports/report-92"}
~~~

This design suits dashboards needing history, duration, or checksums. If both 200 and 303 are supported, provide an explicit contract or negotiation so SDKs are not surprised by a different response shape.

## 5. Job State Machine and Consistency

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    QUEUED --> CANCELLED
    RUNNING --> CANCELLED
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

This is an illustrative state machine. Projects may add **RETRYING**, **CANCEL_REQUESTED**, **EXPIRED**, or other states, provided valid transition rules prevent arbitrary loops or jumps.

### 5.1. Key Invariants

1. **202** is emitted only after durably persisting the job; avoid storing solely in RAM and losing jobs on process crash.
2. **SUCCEEDED/303** is announced only after the result is published and ready for GET by authorized users.
3. Workers can receive duplicate job deliveries; use leases, unique constraints, or idempotent consumers to avoid duplicate side effects.
4. **FAILED** is read via the monitor without fake redirects; job/result TTLs must have explicit expiration contracts.

### 5.2. Errors After Returning 202

Once POST has ended with **202**, a later worker failure cannot turn that response into 500. Clients learn of errors via the monitor or an agreed callback/webhook.

Example GET on a failed job:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job-71",
  "state": "FAILED",
  "error": {"code":"SOURCE_UNAVAILABLE","message":"Unable to read report source."}
}
~~~

**200** is the status of a successful GET job request; **FAILED** is the business outcome. If the monitor backend itself fails, 5xx describes the failure of that GET, not the job's state.

### 5.3. Preventing Out-of-Order State Transitions

Mark SUCCEEDED using a conditional write, such as **UPDATE ... WHERE id = :job_id AND state = 'RUNNING'**, along with a verified valid result ID. When object storage does not share a transaction with the database, verify the result before publishing state and handle worker retries/cancellations carefully.

## 6. What Does the Client Actually See When Following 303?

Many HTTP clients follow redirects automatically. When calling GET **/jobs/job-71**, the library may automatically call GET **/reports/report-92** and hand the application **200 CSV**, causing upper-layer code to **never see the intermediate 303 response**.

That can be desirable for a “download report” button, yet unsuitable if a screen needs to display **job state**, record audit trails, or observe exactly when the redirect occurred.

### 6.1. Two Client Modes

With **auto-follow enabled**, the app usually receives the final response from GET result; with **redirects disabled**, the app receives 303/Location and decides when to call next. Choose an explicit mode for your SDK.

curl example:

~~~bash
# Inspect the raw monitor response, including 303/Location if present.
curl -i \
  -H 'Authorization: Bearer <access-token>' \
  'https://api.example.com/jobs/job-71'

# Follow GET redirect to download the result resource.
curl -i -L \
  -H 'Authorization: Bearer <access-token>' \
  'https://api.example.com/jobs/job-71'
~~~

**Note:** these commands illustrate trusted-origin usage only. Avoid forcing **-X POST** together with **-L** when testing POST → 303 → GET behavior, as forcing the method in curl can skew redirect expectations. SDK documentation should specify whether redirects are followed by default and how to inspect intermediate statuses/headers.

### 6.2. The Final Response Might Not Be JSON

If an SDK blindly parses Job JSON while the HTTP library auto-follows 303 to **text/csv**, parsing breaks. Check **Content-Type**, inspect URL/redirect history where needed, and handle 403/404/410 from GET result. In browsers, **fetch** typically follows redirects automatically; observing intermediate Location headers—especially cross-origin—is restricted by security policies.

## 7. Java/Spring MVC: Controller Example

Spring Boot 3 example illustrating **POST /exports** and **GET /jobs/{id}**. Service and worker queues are assumed implemented; the focus is status selection, Location, and security.

~~~java
import java.net.URI;
import java.security.Principal;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

enum JobState { QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED }
record ExportRequest(String format, String period) {}
record JobSnapshot(
        UUID id, JobState state, UUID resultId, String errorCode) {}
record JobView(
        UUID id, JobState state, String monitorUrl,
        Integer pollAfterSeconds, String errorCode) {}

interface ExportJobService {
    JobSnapshot submit(
            String actor, String idempotencyKey, ExportRequest request);
    JobSnapshot findAuthorized(String actor, UUID jobId);
}

@RestController
class ExportController {
    private final ExportJobService service;

    ExportController(ExportJobService service) {
        this.service = service;
    }

    @PostMapping("/exports")
    ResponseEntity<JobView> submit(
            Principal principal,
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody ExportRequest request) {

        JobSnapshot job = service.submit(
                principal.getName(), key, request);
        String monitor = "/jobs/" + job.id();
        JobView body = new JobView(
                job.id(), job.state(), monitor, 3, null);

        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .location(URI.create(monitor))
                .cacheControl(CacheControl.noStore())
                .body(body);
    }

    @GetMapping("/jobs/{id}")
    ResponseEntity<?> monitor(
            Principal principal,
            @PathVariable UUID id) {

        JobSnapshot job = service.findAuthorized(
                principal.getName(), id);

        if (job.state() == JobState.SUCCEEDED) {
            // Use only a server-verified result ID.
            URI result = URI.create("/reports/" + job.resultId());
            return ResponseEntity.status(HttpStatus.SEE_OTHER)
                    .location(result)
                    .cacheControl(CacheControl.noStore())
                    .build();
        }

        JobView body = new JobView(
                job.id(), job.state(),
                "/jobs/" + job.id(),
                job.state() == JobState.RUNNING
                    || job.state() == JobState.QUEUED ? 3 : null,
                job.errorCode());
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(body);
    }
}
~~~

**Explaining the code sample's limits:**

- **ExportJobService.submit** must validate format/period, user scope, idempotency key, and durably persist the job before the controller returns 202.
- **findAuthorized** must enforce job owner/tenant checks. The target at **GET /reports/{id}** must verify authorization **again**, rather than trusting that the client arrived via redirect.
- The code assumes **resultId != null when SUCCEEDED**; enforce this invariant in the service/database prior to emitting 303.
- Never build Location paths from request JSON or untrusted external worker outputs without validation. Constructing URIs from allowed internal routes prevents open redirects.
- **Principal.getName()** illustrates an actor identifier; real systems can derive account/tenant/scopes from the security principal and custom authorization rules.
- The snippet omits validators, queues, storage, auth filters, and Problem Details; do not treat it as a complete production system.

### 7.1. The Worker Layer Must Commit in Order

A service can follow:

~~~text
POST handler:
  authenticate and authorize export scope
  reserve idempotency key for actor + request fingerprint
  atomically persist job QUEUED and outbox message
  commit
  respond 202 with monitor URI

Worker:
  claim job with lease or conditional update
  generate report and store result securely
  verify result available for GET
  atomically publish result mapping and state SUCCEEDED
  acknowledge work; retries must not create duplicate effects
~~~

If results live in object storage outside the database transaction, design an explicit publish step and orphan-file cleanup on failure. **303 must only be emitted after reliable publication**, never because the worker is “almost done.”

## 8. Security: Redirects Do Not Grant Permission

### 8.1. Blocking Cross-Tenant Access to Jobs and Results

Knowing **/jobs/job-71** or **/reports/report-92** does not grant access to the data. The server must:

1. Authenticate every request.
2. Authorize by actor/tenant/scope on GET monitor.
3. Authorize independently on GET result, even when the request just followed a 303.
4. Never leak IDs, paths, metadata, or resource states of another tenant in error responses.
5. Apply 403 or 404 consistently across both monitor and result per existence-hiding policy.

Unguessable UUIDs do not replace authorization. If the result file contains customer data, restrict lifetime, cache policy, auditing, and download permissions.

### 8.2. Open Redirects and Token Forwarding to Other Hosts

Do not do this:

~~~http
GET /jobs/job-71?returnTo=https://attacker.example/collect

HTTP/1.1 303 See Other
Location: https://attacker.example/collect
~~~

If the server copies **returnTo** verbatim from the client into Location, the API becomes an **open redirect**. If HTTP clients follow Location automatically, they risk hitting untrusted hosts or leaking data via URLs/Referer. For backend HTTP clients, following redirects to internal IPs can cause **SSRF**.

Recommendations:

- Prefer **same-origin relative Location** for API-managed results.
- If cross-origin is required, use a scheme/host allowlist and configure SDK redirects; never forward bearer tokens automatically to another host.
- If using pre-signed download URLs, treat them as **expiring credentials**: short TTL, single-object scope, and avoid logging/distributing URLs.
- Validate any secondary redirect from the result endpoint if the client allows redirect chaining.

### 8.3. Caching and Result Lifecycle

For private data and mutable states, apply **Cache-Control: private, no-store** to monitor/303 responses as illustrated to avoid stale redirects. **303 can still be cached when appropriate explicit freshness is set**; never assume every 303 is automatically uncacheable. Clearly define TTLs and 404/410 when results expire, avoiding emitting 303 to deleted files.

## 9. Idempotency and Retries Are Not Solved by 303

If a client calls POST /exports and times out before receiving 202, the request may already be queued. Blindly resending POST can create **two jobs**, waste resources, or produce duplicate reports/side effects if workers do not deduplicate.

Example:

~~~http
POST /exports HTTP/1.1
Idempotency-Key: export-req-9ad1
Content-Type: application/json

{"format":"csv","period":"2026-10"}
~~~

The server must bind the key to actor/tenant and request fingerprint, handle concurrent requests atomically, and retain the job/outcome for an explicit duration:

- **Same key + same payload:** return the same job or equivalent outcome per contract; do not create a second job.
- **Same key + different payload:** reject explicitly, e.g., **409 Conflict** per contract.
- **Expired key:** document whether a new job can be created; never silently imply eternal exactly-once.

GET monitor and GET result are retrieval operations and can use bounded retries on network errors, accounting for **429/503 and Retry-After**, backoff, jitter, and timeout budgets. **303 does not replace POST idempotency**; it is merely how the server directs to another resource once it decides that is the appropriate next step.

## 10. Describing the Contract with OpenAPI 3.1

A useful contract should declare **202/Location**, monitor 200 states, **303/Location** responses, errors, and final result media types. Abridged example:

~~~yaml
openapi: 3.1.0
info:
  title: Report Export API
  version: 1.0.0
paths:
  /exports:
    post:
      summary: Submit a report export job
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
              $ref: '#/components/schemas/ExportRequest'
      responses:
        '202':
          description: Job accepted with a tracking URI
          headers:
            Location:
              description: Job monitor URI, not an automatic redirect
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Job'}
        '409':
          description: Idempotency key payload conflict
  /jobs/{id}:
    get:
      summary: Monitor job status or redirect to result
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Job status, including FAILED if it occurred
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Job'}
        '303':
          description: Job completed and result is ready to fetch
          headers:
            Location:
              description: Result resource URI to GET
              required: true
              schema: {type: string, format: uri-reference}
        '404':
          description: Not found or not disclosed
  /reports/{id}:
    get:
      summary: Download completed report
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Report content
          content:
            text/csv:
              schema: {type: string}
        '403':
          description: Not authorized to download
components:
  schemas:
    ExportRequest:
      type: object
      required: [format, period]
      properties:
        format: {type: string, enum: [csv]}
        period: {type: string}
    Job:
      type: object
      required: [id, state, monitorUrl]
      properties:
        id: {type: string, format: uuid}
        state:
          type: string
          enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
        monitorUrl: {type: string, format: uri-reference}
        pollAfterSeconds: {type: [integer, 'null']}
        errorCode: {type: [string, 'null']}
~~~

This is an **excerpt**: production specs must add securitySchemes, Problem Details, 400/401/403/404/410/429, TTLs, and file limits. Declaring 303 in OpenAPI **does not guarantee SDKs observe the intermediate response** when libraries auto-follow redirects.

## 11. Practical Testing: Status, Location, Permissions, and Races

### 11.1. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| A01 | Valid POST | **202**, Location pointing to job, body QUEUED/RUNNING; job persisted durably. |
| A02 | GET unfinished job | **200**, state QUEUED/RUNNING, **no 303**. |
| A03 | GET SUCCEEDED job, result persisted | **303**, Location matches authorized result URI; no extra job created. |
| A04 | GET result following Location | **200**, valid content type/data; authorized owner can read. |
| A05 | Job FAILED | GET job **200** with FAILED/errorCode; no bogus redirect. |
| A06 | Worker has not published result or runs twice | No premature 303; no duplicate results/side effects. |
| A07 | Concurrent POST retries same key, or same key different payload | Only one logical job; differing payload rejected 409. |
| A08 | Access from another tenant to job/result | 403/404 per policy on both endpoints. |
| A09 | Controlled Location or client following strange redirects | No open redirect/SSRF, no token sent to wrong host. |
| A10 | Expired job/result, proxy/cache involved | No 303 to deleted file; no stale redirect served to another user. |

### 11.2. Spring MockMvc: Only Emit 303 Once Completed

In an MVC test, mock the service returning a SUCCEEDED job with a result ID:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/jobs/{id}", completedJobId)
        .principal(() -> "user-17"))
    .andExpect(status().isSeeOther())
    .andExpect(header().string(
        "Location", "/reports/" + reportId))
    .andExpect(header().string("Cache-Control", "no-store"));
~~~

Testing a RUNNING job:

~~~java
mockMvc.perform(get("/jobs/{id}", runningJobId)
        .principal(() -> "user-17"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.state").value("RUNNING"))
    .andExpect(header().doesNotExist("Location"));
~~~

IDs and mock services must be prepared in fixtures; if the app uses Spring Security, tests should set up **valid authentication in the security context**, rather than relying on attaching a bare Principal to prove authorization.

### 11.3. What Should Integration Tests Verify?

MockMvc does not prove that the queue and storage commit in the right order. Test integrated with a database/worker or timing-controlled test doubles:

1. Pause the worker after accepting the job: POST already returned 202, yet GET monitor still returns QUEUED/RUNNING.
2. Have the worker write the file without committing the mapping: GET monitor **does not return 303**.
3. Commit the mapping and state SUCCEEDED: GET monitor returns 303, and following Location reads a valid file.
4. Worker attempts duplicate processing: only one result is published.
5. Trigger an I/O error after POST returns 202: GET monitor shows FAILED, not 303.
6. Verify same-origin Location and tenant authorization on both monitor **and** result calls.
7. Send two concurrent POST requests with the same key: DB contains only one logical job.

For SDKs, test both **redirect disabled** and **redirect enabled** to verify the client does not try to parse CSV as Job JSON or lose control over target URLs. When testing behind a real gateway, check Host headers, TLS termination, route prefixes, and cross-origin redirects.

## 12. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Returning **303 while job is QUEUED** or before publishing result | Client GETs result and hits 404. | 202 on acceptance, 200 monitor, 303 only after publish. |
| Treating **202** as job success | Ignores FAILED possibility. | Track terminal state via monitor/webhook. |
| Using **307/308** instead of 303 for POST → GET | 307/308 preserve method/body. | Use 303 for indirect retrieval via GET. |
| Using **303** in place of every **201** | Loses direct resource-creation semantics. | Choose based on the actual outcome of POST. |
| Client auto-follows every redirect and parses JSON | Leaks tokens, SSRF, or CSV parse errors. | Control origins, Content-Type, redirect policy. |
| No protection against POST retries or duplicate workers | Duplicate jobs/results. | Idempotency-Key and worker claim/unique checks. |
| Caching shared 303s containing private links | Exposes another tenant's result. | no-store, authorize both monitor and result. |

## 13. Checklist Before Using 303 for Asynchronous Results

- [ ] Properly distinguished **202 Accepted**, **200 job status**, **303 See Other**, and **200 result**.
- [ ] POST returns 202 after reliably recording the job; never promises guaranteed completion.
- [ ] **Location** on 202 is documented as the monitor URI per contract; never assume clients auto-redirect.
- [ ] **303 appears only when the result is ready**, with valid Location URI and appropriate GET/HEAD retrieval.
- [ ] FAILED/CANCELLED jobs have readable statuses; never use 303 pointing to a nonexistent result.
- [ ] Clients are clearly informed that redirects may be followed automatically, changing the final response from Job JSON.
- [ ] Do not substitute 307/308 for 303 when converting POST into GET.
- [ ] POST idempotency, worker deduplication, and pre-SUCCEEDED result publication are in place.
- [ ] Both monitor and result enforce authentication/authorization; never leak another tenant's resources.
- [ ] Location never comes directly from untrusted input; cross-origin redirects are tightly restricted.
- [ ] Cache-Control, TTL, 404/410, and personal data policies are explicitly defined.
- [ ] OpenAPI documents 202/200/303 statuses, Location, job schema, and result schema.
- [ ] Tests prove RUNNING does not 303, SUCCEEDED emits 303 only after commit, Location is readable, and FAILED does not redirect.
- [ ] Tests cover POST retries, duplicate worker runs, tenant permissions, client redirect policies, and real proxies.

**Conclusion:** **303 See Other** fits when an API wants to transition clients from **the monitor resource of a completed job** to **a retrievable result resource**. It does not replace 202 while work is running, does not guarantee a business result if the server has not published it yet, and does not solve idempotency or authorization on its own. Good design places 303 at the right moment, emits safe Locations, keeps state contracts explicit, and tests both HTTP clients and worker commit order.
