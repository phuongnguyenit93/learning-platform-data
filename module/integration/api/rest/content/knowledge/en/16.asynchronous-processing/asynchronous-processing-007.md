# Job Expiration, Result Retention, and Responding for Cleaned-Up Resources

> **Chapter:** Asynchronous Processing  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs around resources, URIs, HTTP methods/status codes, and data contracts; practicing authentication, authorization, error handling, idempotency, and testing with Java/Spring.

A reporting API can return `202 Accepted` in milliseconds, while the CSV file takes several minutes to become ready. The file is retained for seven days; job tracking metadata is kept for thirty days; the system also retains a trace that the job existed for a while longer. When a client visits the URL again two weeks later, should it receive `200`, `404`, or `410`? If a worker is still running past the deadline, may it still record `SUCCEEDED`?

The core principle is **never conflating three separate events**: *job execution expiration*, *result download expiration*, and *tracking resource cleanup*. They occur at different times and carry different consequences for business state, HTTP responses, security, and cleanup strategies.

## Learning Objectives

After this lesson, you will be able to:

1. Design separate deadlines/TTLs for execution, result artifacts, operations, tombstones, and idempotency keys.
2. Map each case to `200`, `202`, `404`, or `410` based on the **target resource** and what history the server knows.
3. Describe a retryable cleanup pipeline when metadata resides in a database and files reside in object storage.
4. Protect the system against races among worker finalization, timeouts, result deletion, and file downloads.
5. Illustrate a Spring Boot REST controller, Problem Details, cleanup worker, and authorization.
6. Write integration tests with a simulated clock, multiple cleanup workers, storage failures, and cross-tenant checks.

## 1. Defining Five Distinct Timestamps

Suppose `POST /api/exports` creates operation `op-72a`. Do not use a single `expiresAt` field because it leaves unclear *what* expires.

| Field | Exact meaning | Behavior once exceeded |
| --- | --- | --- |
| `executionDeadlineAt` | Latest time the job is allowed to finish per SLA/business rules. | Non-terminal jobs can become `EXPIRED`; workers must not record success past the deadline. |
| `resultAvailableUntil` | Time until the file/artifact may still be downloaded. | Stop granting download access even if bytes are not physically deleted yet; begin purging artifact. |
| `operationRetainedUntil` | Latest time detailed operation representations are still served. | Clean up detailed metadata and transition to a tombstone. |
| `tombstoneRetainedUntil` | Latest time evidence is kept that “this URI once held a cleaned-up resource.” | Once the tombstone is deleted, usually only `404` can be returned. |
| `idempotencyRetainedUntil` | Latest time the idempotency key → logical operation mapping is retained. | Requests resent afterward may be treated as new, subject to contract and business constraints. |

These limits are **API policies**, not default HTTP expirations. Under an illustrative scenario:

- The job must finish within **30 minutes of acceptedAt**.
- The CSV file lives for **7 days after completedAt**.
- Operation details are kept for **30 days after completedAt**.
- The tombstone survives an extra **30 days** after details are purged.
- Idempotency records live at least long enough for the **committed retry window**; do not tie them blindly to the file's 7-day TTL.

```text
18/11 09:00Z   POST -> 202; op-72a = QUEUED
18/11 09:02Z   Worker finishes -> SUCCEEDED
25/11 09:02Z   resultAvailableUntil: block new CSV downloads
18/12 09:02Z   operationRetainedUntil: replace details with tombstone
17/01 09:02Z   tombstoneRetainedUntil: delete tombstone
```


## 2. Two State Dimensions: Execution and Result Downloadability

**Job state** indicates whether execution finished. **Result state** indicates whether the file is still available. Never flip a `SUCCEEDED` job to `FAILED` simply because the artifact TTL expired.

```mermaid
stateDiagram-v2
    [*] --> QUEUED: accepted
    QUEUED --> RUNNING: worker claim
    RUNNING --> SUCCEEDED: commit result
    RUNNING --> FAILED: terminal error / out of retries
    QUEUED --> EXPIRED: execution deadline
    RUNNING --> EXPIRED: deadline + fencing
    QUEUED --> CANCELLED: cancellation accepted
    RUNNING --> CANCELLED: cancellation confirmed
    SUCCEEDED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

| `jobState` | `resultState` | Interpretation |
| --- | --- | --- |
| `QUEUED` / `RUNNING` | `NONE` | No downloadable result yet. |
| `SUCCEEDED` | `AVAILABLE` | Result exists and is within download window. |
| `SUCCEEDED` | `PURGING` | Download access revoked; cleanup is deleting the object. |
| `SUCCEEDED` | `EXPIRED` | Result is gone; the job still succeeded. |
| `FAILED` / `CANCELLED` / `EXPIRED` | `NONE` | No successful result under the example contract. |


**Execution expiry is not artifact expiry.** A job can expire before finishing, giving state `EXPIRED`; a job that completed on time can stay `SUCCEEDED` in history until metadata is cleaned up, regardless of whether the file still exists.

## 3. HTTP Semantics: Choose Based on the Requested URI

One logical job has at least two URIs: `/api/operations/{id}` (status) and `/api/exports/{id}/file` (artifact). Each request asks about a **different resource**.

| Request and condition | Appropriate HTTP status | Explanation |
| --- | --- | --- |
| `POST /api/exports` durably accepted but still needs processing. | **`202 Accepted`** | Accepted for processing; final outcome not asserted yet. |
| `GET /api/operations/op-72a` while job is running. | **`200 OK`** with `RUNNING` | Status GET succeeded; job not done yet. |
| `GET` operation when job is `FAILED` or `EXPIRED`. | **`200 OK`** with application state/error | Do not use HTTP `500` to describe a past job failure when status GET works normally. |
| `GET` operation that `SUCCEEDED` whose result expired. | **`200 OK`** with `result.state=EXPIRED` if metadata remains. | Success history is still retained. |
| `GET /api/exports/{id}/file` before file is ready. | E.g. **`409 Conflict`**, `RESULT_NOT_READY` | Conflicts with current state; this is a **contract convention**, not mandatory for every API. |
| `GET` result that server knows permanently expired. | **`410 Gone`** if authorized to disclose. | Result once existed but is no longer served. |
| `GET` operation after detail cleanup while tombstone remains. | **`410 Gone`** if authorized to disclose. | Server has evidence the resource was purged. |
| `GET` ID that never existed or had all traces erased. | **`404 Not Found`** | No representation and insufficient basis to claim prior existence. |
| Principal unauthorized to know another tenant's job. | **`403` or `404`** per security policy. | Never use `410` to leak history to unauthorized callers. |

According to HTTP Semantics (RFC 9110), `410 Gone` indicates that access to the target resource is no longer available at the origin server and that this condition **is likely to be permanent**. When permanence is unknown, `404` may be more accurate. **`410` does not mean a job failed or is pending.**


## 4. HTTP Contract from Acceptance Through Cleanup

### 4.1 Accepting the Export

```http
POST /api/exports HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: export-user42-nov18

{"fromDate":"2026-11-01","toDate":"2026-11-17","format":"CSV"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/operations/op-72a
Retry-After: 5
Cache-Control: no-store

{
  "operationId": "op-72a",
  "state": "QUEUED",
  "statusUrl": "/api/operations/op-72a",
  "executionDeadlineAt": "2026-11-18T09:30:00Z"
}
```

`Location` is used by this lesson's contract to lead to the operation resource; do not assume it carries the same mandatory semantics as `201 Created`. `Retry-After` is a polling hint, not a guarantee of completion within 5 seconds.

### 4.2 Job Succeeded and File Still Valid

```http
GET /api/operations/op-72a HTTP/1.1
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-72a",
  "state": "SUCCEEDED",
  "completedAt": "2026-11-18T09:02:00Z",
  "result": {
    "state": "AVAILABLE",
    "href": "/api/exports/exp-19/file",
    "availableUntil": "2026-11-25T09:02:00Z"
  },
  "operationRetainedUntil": "2026-12-18T09:02:00Z"
}
```

Having the file download URI **is not authorization**; the file endpoint always verifies authz, retention, and artifact existence upon receiving GET.

### 4.3 Result Expired While History Remains

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-72a",
  "state": "SUCCEEDED",
  "completedAt": "2026-11-18T09:02:00Z",
  "result": {
    "state": "EXPIRED",
    "availableUntil": "2026-11-25T09:02:00Z"
  },
  "operationRetainedUntil": "2026-12-18T09:02:00Z"
}
```


### 4.4 Requesting to Download an Expired Artifact

```http
GET /api/exports/exp-19/file HTTP/1.1
Authorization: Bearer <token>
```

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: private, no-store

{
  "type": "https://api.example.test/problems/result-expired",
  "title": "Result no longer available",
  "status": 410,
  "detail": "The export file is past its retention period.",
  "code": "RESULT_EXPIRED"
}
```

Apply `410` only after confirming the caller **is authorized to know** the result once existed. If the resource may not be disclosed to them, a neutral `404` is the right choice.

### 4.5 Operation Detail Cleaned Up, Tombstone Remaining

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: private, no-store

{
  "type": "https://api.example.test/problems/operation-gone",
  "title": "Operation no longer available",
  "status": 410,
  "detail": "The operation record is no longer retained.",
  "code": "OPERATION_GONE"
}
```


## 5. Revoking Download Access and Physical Deletion Are Separate Steps

Metadata typically lives in a database and files live in object storage. There is no shared ACID transaction spanning `UPDATE operations` and `DELETE object`, so cleanup must be **idempotent and crash-resumable**.

```mermaid
flowchart TD
    A["Reached resultAvailableUntil"] --> B["DB: AVAILABLE → PURGING<br/>claim via CAS/lease"]
    B --> C["API stops issuing links or allowing new downloads"]
    C --> D["Cleanup worker calls deleteIfExists<br/>on object storage"]
    D --> E{"Deleted or object<br/>already absent?"}
    E -- "No" --> F["Log error, bounded retry<br/>and alert"]
    F --> D
    E -- "Yes" --> G["DB: PURGING → EXPIRED"]
    G --> H["Metadata retention reached:<br/>save tombstone then delete detail"]
    H --> I["Tombstone retention reached:<br/>delete tombstone"]
```

**Critical rule:** at `resultAvailableUntil`, the API must block **issuing new download access**, even if object bytes have not yet been deleted. A delayed cleanup scheduler must never implicitly extend public retention.

| Failure/race scenario | Safe behavior |
| --- | --- |
| Object deletion succeeds, DB update fails. | Stay in `PURGING`; retry deletion (idempotent) then mark `EXPIRED`. |
| Marking `PURGING` succeeds, object store temporarily errors. | API still denies links; cleanup retries and raises alerts. |
| Two cleanup workers pick up the same candidate. | Claim via lease/CAS so one worker owns it; operation remains idempotent. |
| Worker creates object just as job times out. | Do not record `SUCCEEDED` if CAS on state/deadline/lease fails; clean up orphan object. |
| A download is actively streaming when cleanup starts. | Must define open-stream policy; use lease/stream proxy or allow active streams to finish per contract. |
| Pre-signed URL still valid past logical TTL. | Do not promise instant revocation if storage lacks support; cap URL TTL and/or proxy requests with auth checks. |

**Note on presigned URLs:** a signed URL can remain usable until its signature expires, even if the database changed `resultState`. To enforce “no downloads after 09:02,” you need a mechanism capable of enforcing that promise, not merely flipping a flag.

### Cleaning Up Metadata While Still Returning 410

Do not delete operation details and tombstones at the same time if the contract promises `410` for a defined window. One pattern:

1. Purge details only for **terminal** jobs whose results are already `NONE/EXPIRED`.
2. Within a transaction, write a minimal tombstone containing operation ID, appropriate owner scope, and expiration date; then delete the detail record.
3. While the tombstone exists and the caller is authorized, return `410`.
4. Once the tombstone expires, delete it and return `404` for subsequent requests if no other metadata remains.

Tombstones also have retention limits and may need early deletion under privacy policies. Never store request payloads, PII, or secrets unnecessarily just to return a tidy status code.

## 6. Preventing Timed-Out Jobs from Being Marked Successful by Workers

Marking `EXPIRED` in the database does not automatically halt running code or cancel partner transactions. Workers must use a **lease/fencing token** and verify the deadline at finalization.

Illustrative PostgreSQL SQL:

```sql
UPDATE operations
SET state = 'SUCCEEDED',
    result_object_key = :object_key,
    completed_at = now(),
    version = version + 1
WHERE id = :id
  AND state = 'RUNNING'
  AND lease_token = :lease_token
  AND execution_deadline_at > now();
```

If `updated=0`, the worker **must not publish a successful result**, even if it already generated the file. It must verify whether the token lost ownership, the job was cancelled, or the deadline passed, and clean up the unlinked artifact. A timeout sweeper can transition state:

```sql
UPDATE operations
SET state = 'EXPIRED',
    completed_at = now(),
    version = version + 1
WHERE state IN ('QUEUED', 'RUNNING')
  AND execution_deadline_at <= now();
```

These two competing statements must sit within a transaction/isolation model proving **only one terminal state wins**. They **do not automatically roll back external side effects**: for payments or sent emails, idempotency, reconciliation, and dedicated cancellation rules are needed.

If the system uses both **per-attempt timeouts** and an **overall deadline**, maintain two separate fields and mechanisms. Retrying an attempt must never accidentally extend the committed overall deadline.

## 7. Java/Spring: Status Endpoint and Problem Details

Example using Spring Boot 3 / Spring Framework 6. Services/repositories are integration points of a real application; the main goal is demonstrating that **the HTTP layer must not guess cleaned-up states** and must check authorization before responding.

```java
import java.time.*;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

enum JobState { QUEUED, RUNNING, SUCCEEDED, FAILED, EXPIRED, CANCELLED }
enum ResultState { NONE, AVAILABLE, PURGING, EXPIRED }

record ResultView(ResultState state, String href, Instant availableUntil) {}
record OperationView(
    String operationId, JobState state, ResultView result,
    Instant executionDeadlineAt, Instant operationRetainedUntil
) {}

interface OperationQueries {
    // UNKNOWN or unauthorized to know -> NotFoundException.
    // Visible tombstone -> OperationGoneException.
    OperationView readVisible(String id, String principal, Instant now);

    // Demo for small files; service verifies authz and TTL before reading.
    byte[] readSmallResult(String exportId, String principal, Instant now);
}

@RestController
@RequestMapping("/api")
class OperationController {
    private final OperationQueries queries;
    private final Clock clock;

    OperationController(OperationQueries queries, Clock clock) {
        this.queries = queries;
        this.clock = clock;
    }

    @GetMapping("/operations/{id}")
    ResponseEntity<OperationView> status(
            @PathVariable String id, Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        var view = queries.readVisible(id, auth.getName(), clock.instant());
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
            .body(view);
    }

    @GetMapping("/exports/{id}/file")
    ResponseEntity<byte[]> smallFileDemo(
            @PathVariable String id, Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        byte[] bytes = queries.readSmallResult(
            id, auth.getName(), clock.instant());
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.parseMediaType("text/csv"))
            .header(HttpHeaders.CONTENT_DISPOSITION,
                "attachment; filename=\"export.csv\"")
            .body(bytes);
    }
}
```

**Limitation:** using `byte[]` is only for tiny files. Large exports require streaming/`Resource` or a permission-protected, memory-bounded download path; signed URLs must honor published TTLs. In production, configure Spring Security/authorization in services and filters rather than just a single `Authentication` check in the controller.

### 7.1 Mapping 410 via Problem Details

```java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

final class OperationGoneException extends RuntimeException {}
final class ResultGoneException extends RuntimeException {}
final class ResultNotReadyException extends RuntimeException {}

@RestControllerAdvice
class JobErrorHandler {
    private ResponseEntity<ProblemDetail> gone(
            String type, String code, String description) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.GONE, description);
        p.setType(URI.create("https://api.example.test/problems/" + type));
        p.setTitle("Resource no longer available");
        p.setProperty("code", code);
        return ResponseEntity.status(HttpStatus.GONE)
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }

    @ExceptionHandler(OperationGoneException.class)
    ResponseEntity<ProblemDetail> operationGone() {
        return gone("operation-gone", "OPERATION_GONE",
                    "The operation record is no longer retained.");
    }

    @ExceptionHandler(ResultGoneException.class)
    ResponseEntity<ProblemDetail> resultGone() {
        return gone("result-expired", "RESULT_EXPIRED",
                    "The result file is no longer available.");
    }

    @ExceptionHandler(ResultNotReadyException.class)
    ResponseEntity<ProblemDetail> resultNotReady() {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, "The result is not ready.");
        p.setType(URI.create(
            "https://api.example.test/problems/result-not-ready"));
        p.setTitle("Result not ready");
        p.setProperty("code", "RESULT_NOT_READY");
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }
}
```

**Safe evaluation order in the service:**

1. Verify the caller is authorized to **know** about the operation/export. If not, return `403` or `404` per security policy.
2. If details remain, return the status and emit the result href only when **unexpired** and authorized for download.
3. If details were purged but a valid tombstone accessible to the caller remains, return `410`.
4. If neither details nor a tombstone exists, or history cannot be determined, return `404`.

The 410 handler **does not guarantee safety on its own** if the service throws `GoneException` before checking authorization. Test that there is no timing or status discrepancy between a real ID from another tenant and a random ID when existence-hiding policy applies.

## 8. Spring Cleanup Worker: Idempotent and Leased

A scheduler can clean up artifacts in batches. The most critical piece is **atomic repository claiming**, not the `@Scheduled` annotation:

```java
import java.time.*;
import java.util.*;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

record CleanupClaim(String operationId, String objectKey, String token) {}

interface CleanupRepository {
    // Claim with CAS/lease. Never assign the same job to two workers with active leases.
    List<CleanupClaim> claimExpired(Instant now, int batchSize);
    void markExpiredIfOwner(String operationId, String token);
    void recordFailure(String operationId, String token);
}

interface ArtifactStore {
    // Deleting an already absent object is also treated as success.
    void deleteIfExists(String objectKey);
}

@Component
class ResultCleanup {
    private final CleanupRepository repository;
    private final ArtifactStore store;
    private final Clock clock;

    ResultCleanup(CleanupRepository repository,
                  ArtifactStore store, Clock clock) {
        this.repository = repository;
        this.store = store;
        this.clock = clock;
    }

    @Scheduled(fixedDelay = 60000)
    void runBatch() {
        for (CleanupClaim claim
                : repository.claimExpired(clock.instant(), 100)) {
            try {
                store.deleteIfExists(claim.objectKey());
                repository.markExpiredIfOwner(
                    claim.operationId(), claim.token());
            } catch (Exception ex) {
                repository.recordFailure(
                    claim.operationId(), claim.token());
                // Log/metric + retry/backoff per operational policy.
            }
        }
    }
}
```

The skeleton needs concrete implementations, scheduling config, lease timeouts, retries, metrics, and object storage permissions. Multiple `@Scheduled` replicas must still rely on atomic claiming.

If object deletion succeeds while the DB update fails, deleting the object again on the next run must be safe. Deleting DB details before deleting bytes or writing the tombstone can lose cleanup tracking; therefore, phase ordering and transactions are critical.

## 9. Idempotency When an Old Job Has Expired Retention

A client losing the response after `POST` may retry with the same `Idempotency-Key`. The system must retain the key → logical operation mapping across the committed retry window. **File TTL expiration does not mean forgetting the original request.**

| Scenario | Behavior under illustrative contract |
| --- | --- |
| Existing key, same payload, job still running. | Return old reference, do not create another operation. |
| Existing key, same payload, job succeeded and file remains. | Return old reference/receipt. |
| Existing key, same payload, file purged but mapping remains. | Indicate the result expired or instruct creating a **new request with a new key**; do not rerun work under the old key. |
| Existing key, same payload, operation detail purged but receipt remains. | Return minimal info or contract error regarding expired receipt; never silently create new side effects. |
| Existing key, different payload within protection window. | `409 Conflict` per idempotency contract. |
| Key deleted due to retention. | New-request rules apply; do not promise deduplication beyond TTL unless separate business constraints exist. |


## 10. Security, Privacy, and Caching

- **Authorize before returning 410:** a `410` response can reveal that a job used to exist, even if its body only carries an error code.
- **Minimal tombstones:** keep ID, required owner scope, expiration timestamp, and cleanup status; never retain raw requests, emails, tokens, or report contents.
- **Early deletion:** privacy regulations or revocation requests may force deletion earlier than default retention. The API must reflect reality and stop issuing access links.
- **Signed URLs:** signature lifetime must not exceed the promised policy; if instant revocation is required, use a download proxy or equivalent enforcement mechanism.
- **Caching:** set `Cache-Control: private, no-store` on private operations/results and errors; prevent proxies from heuristically caching 410/404 and serving them to a different principal.
- **Audits and backups:** deleting an artifact from hot storage does not automatically purge all backups or logs. Verify actual data-governance policies.
- **Storage keys:** never reuse the same object key for a new operation. Use generation/version IDs so stale cleanup never deletes a newly created artifact.


## 11. Testing TTLs and Races

Use an injected `java.time.Clock` to test time boundaries; you can use `Clock.fixed(...)` or a mutable fake clock. Never use `Thread.sleep` in tests just to wait for multi-day TTLs.

| Test | Setup | Expectation |
| --- | --- | --- |
| T02 | `RUNNING` job before deadline. | `GET operation → 200 RUNNING`; no file URL. |
| T03 | Right at execution deadline, worker not finalized. | Job moves to `EXPIRED` via CAS/fencing; GET still `200` with state `EXPIRED`. |
| T05 | Just past result TTL, cleanup hasn't deleted bytes yet. | Deny new download links/access; GET operation `200 SUCCEEDED` + `resultState=EXPIRED/PURGING`. |
| T06 | Object deletion succeeds, DB update fails. | Idempotent retry eventually reaches `EXPIRED`; never restores the link. |
| T07 | Two cleanup workers run concurrently. | Only one valid claim; consistent state. |
| T08 | Worker finalizes simultaneously with timeout. | Only one terminal transition wins; never publishes artifact past deadline. |
| T09 | Details purged, tombstone remains. | Owner gets `410` with `no-store`. |
| T10 | Tombstone expired/deleted. | `404`; no history assumed. |
| T11 | User in another tenant knows purged ID. | `403/404` per policy; no 410 disclosure. |
| T13 | Signed URL still valid past logical expiry. | Test catches violation; tighten signing TTL or add revocation mechanism. |
| T14 | Download and cleanup happen concurrently. | Follows published stream/lease rules without permission leaks. |

### MockMvc: Verifying 410 and Cache Policy

```java
// Test sketch: Spring Security Test + MockMvc + mock service.
@Test
void operationGoneIsNotCacheable() throws Exception {
    when(queries.readVisible(eq("op-72a"), eq("user-42"), any()))
        .thenThrow(new OperationGoneException());

    mvc.perform(get("/api/operations/op-72a").with(user("user-42")))
        .andExpect(status().isGone())
        .andExpect(header().string(
            "Cache-Control", org.hamcrest.Matchers.containsString("no-store")))
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
        .andExpect(jsonPath("$.code").value("OPERATION_GONE"));
}
```

MockMvc alone only proves the **HTTP contract**. Integration tests need a real DB/object storage or equivalent verification environment:

```text
Given  operation O = SUCCEEDED, artifact A expires at T.
When   time > T; cleanup claims then deletes A;
       DB update fails once and cleanup retries.
Then   GET file denies downloads from time T onward;
       deletion of A eventually succeeds without deleting other objects;
       O stays SUCCEEDED with resultState EXPIRED;
       GET O is 200 before metadata expiry,
       410 when only a valid authorized tombstone remains,
       404 once no trace remains.
```

If SQL uses the database's `now()` while the API uses the JVM's `Clock`, check for clock skew between the two sources. One approach is consistently using database time for atomic updates and clearly defining how the API evaluates TTL boundaries.

## 12. Exercise: Expiring Import Jobs and Cleaning Up Error Files

`POST /api/imports` accepts up to 100,000 rows. Assumed requirements:

- Execution deadline: **20 minutes from acceptance**.
- CSV error file (if any): retained **3 days from job terminal time**.
- Operation details: retained **14 days from terminal time**.
- Tombstone: retained an extra **14 days**.
- Only the requester may view status and download files.
- Clients may retry after lost responses within a published window.

**Tasks:**

1. Design the fields `acceptedAt`, `executionDeadlineAt`, `completedAt`, `resultAvailableUntil`, `operationRetainedUntil`, and `tombstoneRetainedUntil`. For non-terminal jobs, `completedAt` must not be assumed populated yet.
2. Choose HTTP responses for four cases: `EXPIRED` job with details intact; `SUCCEEDED` job with expired error file; tombstone only; all traces deleted.
3. Design the authorization check order so another tenant cannot infer that a job ever existed.
4. Write cleanup pseudocode with leases, idempotent deletion, and retries if storage/DB fails halfway.
5. Write tests for worker finalization racing the deadline, cleanup running twice, and signed URLs outliving TTL.
6. Choose an idempotency key TTL and explain what happens when a client retries after that TTL.

**Hints:** Question 2 answers can be `200` with `state=EXPIRED`; `200` on the operation with `resultState=EXPIRED` and `410` on requests to the purged file URI; `410` for principals authorized to see the tombstone; `404` when no metadata remains. If an operator tries returning `410` simply because a worker timed out, fix the model: **the tracking resource still exists**.

## 13. Pre-Release Checklist

- [ ] Separate execution deadline, file TTL, operation TTL, tombstone TTL, and idempotency TTL.
- [ ] `202` is not confused with final business outcome; `GET operation` still returns `200` for `FAILED/EXPIRED`.
- [ ] A `SUCCEEDED` job is never changed to `FAILED` when its artifact is cleaned up.
- [ ] The API denies download access past logical expiration, even before physical byte deletion.
- [ ] `404`/`410` is chosen based on target resource, historical evidence, and caller permissions.
- [ ] Tombstones exclude unnecessary PII and have their own retention limit.
- [ ] Worker finalization uses CAS/lease/deadline to block success writes after job timeout.
- [ ] Object storage cleanup uses claiming, idempotency, retries, alerts, and never reuses object keys.
- [ ] Signed URL / download lease lifetimes align with retention policies.
- [ ] Idempotency mappings live long enough for committed retry windows and business side effects.
- [ ] Private responses have clear cache policies; `410` never acts as an “existence oracle.”
- [ ] Integration tests cover clock boundaries, cross-tenant checks, races, and dual-store failures.

**Conclusion:** A job can have **succeeded**, while **its result is no longer downloadable**, and **its tracking metadata is retained only for a limited window**. A good REST API distinguishes these milestones cleanly; the HTTP status states **whether the requested resource still exists and is served**, while timeout and cleanup workflows ensure correctness, security, and failure recovery.
