# Creating Asynchronous Jobs, Tracking Status, and Downloading Results

An order history export API may take several minutes to aggregate hundreds of thousands of records. If **POST /v1/report-jobs** keeps the HTTP connection open until export finishes, clients/proxies easily time out; users click retry creating duplicate tasks, the system burns CPU, and there is risk of downloading another tenant's data. This exercise builds a **REST API that accepts durable jobs, exposes status tracking, and allows downloading results only once ready**.

This exercise belongs to the **Integrated Exercises** chapter of module **INTEGRATION_API_REST**. It combines resource/URI design, HTTP methods and status codes, JSON contracts, source data pagination, idempotency, caching, OpenAPI, OAuth2/JWT, authorization, Problem Details, observability, and testing using **Java 17+, Spring Boot 3+, PostgreSQL** (or an equivalent stack). The code snippets are **implementation patterns with components requiring integration**, not a standalone runnable project when copied piecemeal.

## 1. Expected Outcomes and Exercise Boundaries

Upon completion, learners should be able to build an end-to-end flow:

1. Client sends **POST /v1/report-jobs** with filter criteria and **Idempotency-Key**; server persists the job in the DB before returning **202 Accepted**.
2. Client calls **GET /v1/report-jobs/{jobId}** to track **QUEUED → RUNNING → SUCCEEDED** or **FAILED/CANCELLED**, with reasonable timestamps and progress.
3. Worker claims a job from the DB, reads source data in batches, generates a bounded **CSV** file, and stores it in private object storage; handles crashes/retries without publishing corrupt results.
4. Once SUCCEEDED, client uses **GET /v1/report-jobs/{jobId}/result** to download the file without guessing object storage URLs.
5. API enforces **tenant/owner/scope**, distinguishes **401/403/404/409/410/429/5xx**, and implements TTL, deadlines, retry/backoff, idempotency, and cancellation per policy.
6. Document in OpenAPI, run REST + DB + worker + object storage tests, and reproduce **timeouts, crash after upload, retries with the same key, and cross-tenant access attempts**.

### 1.1. Business Scenario and Input Data

The export target is **orders within the caller's tenant**, from a start time to an end time, with an optional status. Output files are capped at **100,000 rows** and **50 MiB** (exercise limits; replace with published system quotas in production). Each tenant may have at most **3 active QUEUED/RUNNING jobs**, and jobs must finish or time out within **15 minutes**. Successful files have a **24-hour TTL**; job metadata is retained longer per audit policy. No payment or financial side effects are implemented.

Sample request:

~~~http
POST /v1/report-jobs HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 9a2d49a1-c3e5-41be-a859-1c8bbaec85c2
Content-Type: application/json
Accept: application/json

{
  "format": "CSV",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-11-15T00:00:00Z",
  "status": "PAID"
}
~~~

**Scope:** one REST API, one database transaction manager, a separate worker, and a mocked or real private object store. No need to design a general-purpose distributed workflow engine. For heavier workloads, a broker/outbox can be swapped in while preserving the same client contract.

### 1.2. Deliverables Learners Must Submit

| Deliverable | Verification evidence |
|---|---|
| **API contract** | OpenAPI, request/response examples, status/error matrix |
| **Schema & migrations** | Jobs, idempotency records or unique constraints, lease/fencing, result metadata |
| **REST controller/service** | POST 202, GET status 200, GET result 200 or appropriate errors |
| **Worker and storage adapter** | Claim, heartbeat/deadline, CSV streaming, retry-safe result publishing |
| **Security** | JWT validation, scopes, row-level tenant/owner isolation, signed download policy |
| **Testing** | MockMvc/WebTestClient, PostgreSQL/Testcontainers, storage fake, fault injection |
| **Operations** | Metrics, trace/log correlation, TTL cleanup, runbook for stuck jobs |

**Key criterion:** `202` is not proof the report has finished exporting; the job must be **durably persisted** before the API reports "Accepted." A client may send multiple HTTP attempts, yet **one logical request with the same idempotency key/payload creates only one job**.

## 2. Designing Resources and HTTP Contract Before Writing Java

We model a **report-job** resource rather than treating background work as an HTTP request thread. Public URIs:

| Method + URI | Meaning | Typical success |
|---|---|---|
| **POST /v1/report-jobs** | Create a durable report export request | **202 Accepted**, Location to the job |
| **GET /v1/report-jobs/{id}** | Read current status/progress | **200 OK**, JSON state |
| **GET /v1/report-jobs/{id}/result** | Download file when SUCCEEDED | **200 OK**, text/csv or conditional redirect |
| **DELETE /v1/report-jobs/{id}** | Request cancellation (optional extension) | **202 Accepted** if cancellation is not yet complete |

Do not use GET to **start** a job or DELETE to immediately delete files before the worker has safely stopped. **GET result** only serves completed representations; if not ready yet, return **409 Conflict** with stable code **RESULT_NOT_READY** and a link to status rather than returning 200 with an empty file. Once TTL expires, **410 Gone** can be used when a resource/result once existed and policy chooses to disclose expiration; for unauthorized resources, still enforce **non-disclosing 404/403 policies**.

### 2.1. Creating a Job: `202` + `Location` + `Retry-After`

~~~http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/572aa218-a183-4a15-820c-d18a65451a10
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{
  "id": "572aa218-a183-4a15-820c-d18a65451a10",
  "state": "QUEUED",
  "createdAt": "2026-11-18T09:00:00Z",
  "progress": {
    "processed": 0,
    "total": null
  },
  "links": {
    "self": "/v1/report-jobs/572aa218-a183-4a15-820c-d18a65451a10"
  }
}
~~~

**202 means the request was accepted for processing, without promising the outcome.** In this exercise, durable acceptance is proven by **DB commit of the job record**, not merely placing a `Runnable` in memory. **Location** points to the job status resource; it is **not** the URI of a non-existent result file. **Retry-After: 3** is a polling delay hint in seconds, **not** a promise that the job will finish in 3 seconds.

### 2.2. Tracking: `200` and Verifiable State

~~~http
GET /v1/report-jobs/572aa218-a183-4a15-820c-d18a65451a10 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Retry-After: 5
Content-Type: application/json

{
  "id": "572aa218-a183-4a15-820c-d18a65451a10",
  "state": "RUNNING",
  "createdAt": "2026-11-18T09:00:00Z",
  "startedAt": "2026-11-18T09:00:04Z",
  "progress": {"processed": 1500, "total": null},
  "links": {
    "self": "/v1/report-jobs/572aa218-a183-4a15-820c-d18a65451a10"
  }
}
~~~

A successfully completed job:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "572aa218-a183-4a15-820c-d18a65451a10",
  "state": "SUCCEEDED",
  "progress": {"processed": 2381, "total": 2381},
  "finishedAt": "2026-11-18T09:01:12Z",
  "expiresAt": "2026-11-19T09:01:12Z",
  "result": {
    "contentType": "text/csv",
    "byteSize": 189420,
    "sha256": "8b7f94f9249c1716e1b7967b877d0e558020f96fe5d607bb4beae1475b09a",
    "href": "/v1/report-jobs/572aa218-a183-4a15-820c-d18a65451a10/result"
  }
}
~~~

**progress.total=null** means the total row count is not reliably known yet, not zero. When total is known, percentage can be derived; never report **progress=100%** from uploaded bytes before DB commit of `SUCCEEDED`. `SUCCEEDED` may be exposed **only after the final object exists and download metadata has committed**.

### 2.3. Downloading Results: `200` with Safe Headers

~~~http
GET /v1/report-jobs/572aa218-a183-4a15-820c-d18a65451a10/result HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-report.csv"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

order_id,created_at,status,total
o-001,2026-11-03T10:01:00Z,PAID,125000
~~~

In this exercise, **GET result** streams/proxies from private object storage after authorization checks, rather than embedding sensitive file contents inside status JSON. The API should **emit `Content-Length` when known** and use streaming/backpressure so the entire file is never buffered on the heap; if supporting **Range/206 Partial Content**, implement validators and byte ranges properly instead of falsely advertising support. **CSV must guard against formula injection** when opened in spreadsheets: handle cells starting with formula characters per policy without corrupting data integrity, and document the exact escaping format for clients.

### 2.4. Error and Retry Contract

| Case | HTTP | Response / what client should do |
|---|---|---|
| Invalid JSON schema, from ≥ to, overly wide range | **400 Bad Request** | Problem Details with valid code |
| Missing or invalid access token | **401 Unauthorized** | WWW-Authenticate; obtain token with proper issuer/audience |
| Valid token missing scope | **403 Forbidden** | Do not retry indefinitely with same token |
| Job does not exist or belongs to another tenant | **404 Not Found** per policy | Do not reveal existence of another tenant's job |
| Same Idempotency-Key, different payload | **409 Conflict** | Fix client key; do not create a new job |
| GET result before SUCCEEDED | **409 Conflict** | RESULT_NOT_READY; poll status |
| Exceeds published job/RPS quota | **429 Too Many Requests** | Retry-After / bounded backoff |
| Job purged after TTL | **410 Gone** if policy permits | Submit a new job if still needed |
| Worker/dependency temporarily down | **503/5xx** when HTTP cannot serve | Do not assume job was lost; query status before re-POSTing |

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/result-not-ready",
  "title": "Report result is not ready",
  "status": 409,
  "code": "RESULT_NOT_READY",
  "jobId": "572aa218-a183-4a15-820c-d18a65451a10"
}
~~~

Never return **500** simply because the business job ended in `FAILED`: **GET status still returns 200** with state `FAILED` and a safe error code. `500/503` indicates the **HTTP status/read service itself is failing**. For a terminally failed job, status can report `FAILED` with an errorCode like **DATA_SOURCE_UNAVAILABLE** and a message free of SQL or stack traces; create a new job to retry only when allowed by contract.

## 3. State Machine: Never Guess How Far a Job Has Run

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED: POST accepted and committed
    QUEUED --> RUNNING: Worker claims lease
    RUNNING --> SUCCEEDED: Object published + DB commit
    RUNNING --> QUEUED: Retryable failure, bounded attempts
    RUNNING --> FAILED: Terminal failure or attempts exhausted
    QUEUED --> CANCELLED: Cancel before claim
    RUNNING --> CANCEL_REQUESTED: Cancel accepted
    CANCEL_REQUESTED --> CANCELLED: Worker stops safely
    SUCCEEDED --> EXPIRED: Result TTL and cleanup
    FAILED --> EXPIRED: Retention policy
    CANCELLED --> EXPIRED: Retention policy
~~~

**The state machine is a public contract**, not just internal enum names. Version 1 may require **QUEUED/RUNNING/SUCCEEDED/FAILED/EXPIRED**, with cancellation as an extension. When cancel and finalize race, whichever operation **commits the state transition first** wins: if finalize already wrote `SUCCEEDED`, a late cancel request cannot revert it to `CANCEL_REQUESTED`; if cancel already wrote `CANCEL_REQUESTED`, a finalize requiring state `RUNNING` is rejected. Use **compare-and-set/fencing** in the DB, and never promise guaranteed cancellation if a job may already be completing.

### 3.1. Job Invariants

| Invariant | Meaning and enforcement |
|---|---|
| **One job / one logical submit** | Unique per tenant, actor, idempotency key, and fingerprint |
| **Only the lease-holding worker may finalize** | Lease token/generation + conditional UPDATE |
| **SUCCEEDED implies a downloadable file** | Set SUCCEEDED only after storage confirms object and hash/metadata match |
| **FAILED/CANCELLED have no public result** | GET result returns an error; temp objects never exposed |
| **Progress never exceeds reality** | processed ≥ 0; never report 100% before finalize |
| **Every read/write checks tenant** | Never treat an unguessable UUID alone as authorization |
| **Deadline/TTL have clear meanings** | Job execution timeout differs from result retention |
| **No financial side effects** | Retries may re-run read/export operations without charging customers |

**At-least-once worker execution** is the practical default: a job may re-run after a crash. **Exactly-once execution** is hard across object storage and networks; instead guarantee **one logically published outcome** via idempotent output paths, fencing, and DB state, tolerating duplicate staging uploads that get cleaned up.

### 3.2. Transition Conditions and Error Codes

If input is invalid **before job acceptance**, POST returns `400` and inserts no row. If the data source fails **after job acceptance**, the job moves to `FAILED` once retries are exhausted; the status API still returns `200` with an allowlisted `error.code`. Never leak internal exceptions containing SQL or passwords into payloads:

~~~json
{
  "id": "572aa218-a183-4a15-820c-d18a65451a10",
  "state": "FAILED",
  "error": {
    "code": "REPORT_GENERATION_FAILED",
    "retryable": false,
    "message": "Report generation could not be completed"
  },
  "finishedAt": "2026-11-18T09:04:12Z"
}
~~~

**retryable=false** describes **the current job instance having terminated**, not necessarily that submitting a new logical job is forbidden. Clients should consult the policy. On an HTTP timeout during POST with no response, **retry with the same key** rather than assuming the job was lost.

## 4. Durable Data Model, Idempotency, and Leases

Choose PostgreSQL for transactions, row locks, unique constraints, and conditional updates. For simplicity, the `report_jobs` table holds the idempotency key directly; systems with many operation types can use a separate `idempotent_operations` table. Order data lives in a separate business schema; the worker reads only within the job's tenant permissions and filters.

### 4.1. Illustrative Schema

~~~sql
CREATE TABLE report_jobs (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    actor_id uuid NOT NULL,
    idempotency_key varchar(128) NOT NULL,
    request_hash char(64) NOT NULL,
    request_json jsonb NOT NULL,
    state varchar(24) NOT NULL,
    attempt int NOT NULL DEFAULT 0,
    lease_generation bigint NOT NULL DEFAULT 0,
    lease_owner varchar(96),
    leased_until timestamptz,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    deadline_at timestamptz NOT NULL,
    processed_rows bigint NOT NULL DEFAULT 0,
    result_object_key varchar(512),
    result_sha256 char(64),
    result_byte_size bigint,
    error_code varchar(64),
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    finished_at timestamptz,
    expires_at timestamptz,
    version bigint NOT NULL DEFAULT 0,
    CONSTRAINT ck_report_job_state CHECK (
        state IN ('QUEUED','RUNNING','CANCEL_REQUESTED',
                  'SUCCEEDED','FAILED','CANCELLED','EXPIRED')),
    CONSTRAINT uq_report_idem
        UNIQUE (tenant_id, actor_id, idempotency_key)
);

CREATE INDEX ix_report_jobs_poll
    ON report_jobs(state, next_attempt_at, created_at)
    WHERE state IN ('QUEUED', 'RUNNING');

CREATE INDEX ix_report_jobs_actor
    ON report_jobs(tenant_id, actor_id, created_at DESC);
~~~

This is **DDL run during migrations**, never on individual requests. Add state/result consistency constraints, retention/audit controls, and ensure request JSON contains no credentials. **`request_hash`** must fingerprint the **canonicalized request**, covering format, time/filter bounds, and contract version—avoiding false payload conflicts from JSON key reordering.

**Do not confuse `expires_at` with `deadline_at`:** deadline bounds execution time; `expires_at` defines when the result is no longer downloadable. Metadata may outlive the file for audits, yet never return an object key after the file has been deleted.

### 4.2. Accepting Jobs: Commit Before Returning `202`

~~~mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant A as Spring REST API
    participant D as PostgreSQL
    participant W as Worker
    C->>A: POST /v1/report-jobs + Idempotency-Key
    A->>A: JWT/scope/tenant, validate, fingerprint
    A->>D: BEGIN; INSERT job QUEUED (unique key)
    A->>D: COMMIT
    D-->>A: Commit acknowledged
    A-->>C: 202 + Location /v1/report-jobs/{id}
    W->>D: Claim durable QUEUED job
    D-->>W: Lease generation, job filter
    Note over C,W: 202 does not promise worker has started
~~~

Server steps:

1. Authenticate token and check **reports:export**; derive `tenantId`/`actorId` from the verified principal.
2. Validate filters, format, time range, quota, and fingerprint. Never accept `tenantId` from the body as access authority.
3. Inside a transaction, **insert a `QUEUED` job** with the unique key and canonical payload.
4. If the key exists, read the committed row in a separate transaction and compare fingerprints: **same payload → return existing job**, **different payload → 409**; never create a second job.
5. Build `202` **after transaction commit is confirmed**. If HTTP drops after commit, the client retries with the **same key** and receives the same ID.

**Race:** `SELECT` then `INSERT` does not prevent concurrent duplicates; the unique constraint is the final barrier. If `INSERT` fails a unique check at commit, finish the failed transaction and query the committed row in a fresh read transaction. If `COMMIT` outcome is unknown due to a dropped DB connection, reconcile via the idempotency key rather than assuming no job was created.

### 4.3. Concurrent Quotas Cannot Be Counted Outside Transactions

Wrong approach: `SELECT count` for tenant sees 2, two requests both insert, totaling 4 despite max=3. Use **atomic reservation**: lock the `tenant_report_budget` row and update the counter on accept/release in the same transaction, or use equivalent serialization/constraints. Worker crashes and retries must reconcile so slots are **never decremented twice**. **Idempotency replays** must not consume a new quota slot.

**429** denotes policy rate/quota limits; if DB errors prevent checking quota, do not return 429 as if the caller abused the API. Return `503` without committing a job when capacity cannot be reserved.

### 4.4. Safe Job Claiming Across Multiple Workers

~~~sql
-- PostgreSQL, executed in a short transaction.
WITH candidate AS (
  SELECT id
    FROM report_jobs
   WHERE state = 'QUEUED'
     AND next_attempt_at <= now()
     AND deadline_at > now()
   ORDER BY next_attempt_at, created_at, id
   LIMIT 1
   FOR UPDATE SKIP LOCKED
)
UPDATE report_jobs j
   SET state = 'RUNNING',
       attempt = j.attempt + 1,
       lease_generation = j.lease_generation + 1,
       lease_owner = :worker_id,
       leased_until = now() + interval '30 seconds',
       started_at = COALESCE(j.started_at, now()),
       version = j.version + 1
  FROM candidate
 WHERE j.id = candidate.id
RETURNING j.*;
~~~

**FOR UPDATE SKIP LOCKED** ensures competing workers do not claim the same locked row. The claim transaction must **COMMIT immediately**—never hold a DB transaction open across CSV generation and uploads. **`lease_generation`** is a monotonically increasing fencing token per claim: stale workers cannot finalize after a lease has passed to a new worker.

Workers only update progress/heartbeat/finalize when **id, lease_owner, lease_generation, and state** match. A sweeper moves **expired-lease RUNNING jobs** back to `QUEUED` if deadline/attempt budgets remain, or to `FAILED` if limits are exceeded. Heartbeats must never extend `leased_until` past the absolute deadline.

### 4.5. Heartbeats and Fenced Finalization

~~~sql
-- Renew lease while worker still holds the current generation.
UPDATE report_jobs
   SET leased_until = LEAST(
         now() + interval '30 seconds', deadline_at),
       processed_rows = GREATEST(processed_rows, :processed_rows),
       version = version + 1
 WHERE id = :job_id
   AND state = 'RUNNING'
   AND lease_owner = :worker_id
   AND lease_generation = :generation
   AND leased_until > now()
   AND deadline_at > now();
-- affected_rows=0: stop processing, do not publish result.

-- Only after object upload completes and checksum is verified:
UPDATE report_jobs
   SET state = 'SUCCEEDED',
       result_object_key = :key,
       result_sha256 = :sha256,
       result_byte_size = :size_bytes,
       finished_at = now(),
       expires_at = now() + interval '24 hours',
       lease_owner = NULL,
       leased_until = NULL,
       version = version + 1
 WHERE id = :job_id
   AND state = 'RUNNING'
   AND lease_owner = :worker_id
   AND lease_generation = :generation
   AND leased_until > now()
   AND deadline_at > now();
-- affected_rows=0: worker lost lease, must not finalize.
~~~

**Failure window:** storage PUT succeeds, then DB finalize fails. On retry, the worker can upload a temporary file again, and only one object becomes **DB-referenced upon finalize**. Include **job ID + generation + attempt** in object keys so an old worker cannot overwrite a newer attempt's blob; sweep orphan objects periodically. Never pretend blob storage and the DB share an ACID transaction.

## 5. Java/Spring Practice: Thin Controllers, Transaction-Bounded Services

Three-layer design: **controller** receives HTTP and principal; **application service** checks permissions/quotas and creates/reads jobs transactionally; **worker** executes outside HTTP requests. The Java snippets below assume Java 17+, Spring Boot 3, and Spring Security OAuth2 Resource Server; they define interfaces for integration points rather than forming a standalone project.

### 5.1. DTOs and Authenticated Actor

~~~java
import java.time.Instant;
import java.util.UUID;
import java.util.List;
import jakarta.validation.constraints.NotNull;

record CreateReportJob(
        @NotNull String format,
        @NotNull Instant from,
        @NotNull Instant to,
        String status) {}

record AuthenticatedActor(UUID tenantId, UUID userId) {}
record Progress(long processed, Long total) {}
record ResultLink(String contentType, long byteSize,
                  String sha256, String href) {}
record JobView(UUID id, String state, Instant createdAt,
               Instant startedAt, Instant finishedAt,
               Instant expiresAt, Progress progress,
               ResultLink result, String errorCode) {}

interface ActorResolver {
    AuthenticatedActor fromValidatedJwt(
            org.springframework.security.oauth2.jwt.Jwt jwt);
}
~~~

**Never read tenant ID from the request body.** Having `reports:export` scope is necessary, not permission to export another tenant's data. If the system supports service principals without a `userId`, extend the actor model with principal type/delegation rather than stuffing `clientId` into `userId`.

### 5.2. Controller: `202` After Service Commit, Status as Source of Truth

~~~java
import java.net.URI;
import java.util.UUID;
import jakarta.validation.Valid;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

interface ReportJobUseCases {
    // Implementation: atomic insert/replay, tenant quota and DB commit.
    JobView submit(AuthenticatedActor actor, String idem,
                   CreateReportJob request);
    JobView getVisible(AuthenticatedActor actor, UUID id);
    void requestCancellation(AuthenticatedActor actor, UUID id);
}

@RestController
@RequestMapping("/v1/report-jobs")
class ReportJobController {
    private final ReportJobUseCases jobs;
    private final ActorResolver actors;

    ReportJobController(ReportJobUseCases jobs, ActorResolver actors) {
        this.jobs = jobs;
        this.actors = actors;
    }

    @PostMapping
    ResponseEntity<JobView> submit(
            @AuthenticationPrincipal Jwt jwt,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateReportJob input) {
        AuthenticatedActor actor = actors.fromValidatedJwt(jwt);
        JobView job = jobs.submit(actor, key, input);
        return ResponseEntity.accepted()
                .location(URI.create("/v1/report-jobs/" + job.id()))
                .header("Retry-After", "3")
                .cacheControl(CacheControl.noStore())
                .body(job);
    }

    @GetMapping("/{id}")
    ResponseEntity<JobView> status(
            @AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        JobView job = jobs.getVisible(
                actors.fromValidatedJwt(jwt), id);
        var response = ResponseEntity.ok()
                .cacheControl(CacheControl.noStore());
        if ("QUEUED".equals(job.state())
                || "RUNNING".equals(job.state())) {
            response.header("Retry-After", "5");
        }
        return response.body(job);
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> cancel(
            @AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        jobs.requestCancellation(
                actors.fromValidatedJwt(jwt), id);
        return ResponseEntity.accepted()
                .location(URI.create("/v1/report-jobs/" + id))
                .cacheControl(CacheControl.noStore())
                .build();
    }
}
~~~

**DELETE is an extension:** when cancelling a `RUNNING` job, the service only records the cancellation request and the worker cooperates to stop; `202` does not mean it has already stopped. If not implementing cancellation, omit the method and update OpenAPI. The controller **must never spawn a `new Thread` or `CompletableFuture` inside the request instead of durable persistence**, nor return `202` before the service transaction COMMITs. Include an RFC 9457 exception handler along with input validation and idempotency key format checks.

### 5.3. Service Transaction Boundaries and Replay

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

interface DurableJobRepository {
    // Atomic insert-or-replay; handle unique constraint races.
    // Reserve quota only for a NEW job within same DB transaction.
    JobView createOrReplay(
            AuthenticatedActor actor, String key, String fingerprint,
            CreateReportJob request, java.time.Instant deadline);
    JobView getAuthorized(AuthenticatedActor actor, UUID jobId);
    void requestCancelAuthorized(AuthenticatedActor actor, UUID jobId);
}
interface RequestFingerprinter {
    String canonicalSha256(CreateReportJob input);
}
class InvalidReportRequest extends RuntimeException {}

@Service
class ReportJobApplicationService implements ReportJobUseCases {
    private final DurableJobRepository repository;
    private final RequestFingerprinter fingerprints;
    private final Clock clock;

    ReportJobApplicationService(DurableJobRepository repository,
             RequestFingerprinter fingerprints, Clock clock) {
        this.repository = repository;
        this.fingerprints = fingerprints;
        this.clock = clock;
    }

    @Override
    @Transactional
    public JobView submit(AuthenticatedActor actor, String key,
                          CreateReportJob input) {
        if (key == null || key.length() < 8 || key.length() > 128) {
            throw new InvalidReportRequest();
        }
        if (!"CSV".equals(input.format())
                || input.from() == null || input.to() == null
                || !input.from().isBefore(input.to())
                || input.to().isAfter(
                     input.from().plus(Duration.ofDays(31)))) {
            throw new InvalidReportRequest();
        }
        String hash = fingerprints.canonicalSha256(input);
        return repository.createOrReplay(
            actor, key, hash, input,
            clock.instant().plus(Duration.ofMinutes(15)));
    }

    @Override
    @Transactional(readOnly = true)
    public JobView getVisible(AuthenticatedActor actor, UUID id) {
        return repository.getAuthorized(actor, id);
    }

    @Override
    @Transactional
    public void requestCancellation(AuthenticatedActor actor, UUID id) {
        repository.requestCancelAuthorized(actor, id);
    }
}
~~~

**Note:** `createOrReplay` must compare fingerprints **before reserving quota**; reservation and `INSERT` of a new job happen in the same transaction. If quota is reserved before checking replay, retried POSTs double-charge quota. On a unique violation at COMMIT, do not issue further reads in the rollback-only transaction; exit and look up by key in a fresh transaction. Fingerprinting requires canonical JSON, normalized filters, and a contract version.

### 5.4. Download: Separating Authorization from Byte Streaming

~~~java
import java.io.InputStream;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

record DownloadInfo(String privateObjectKey, String sha256, long size) {}
interface DownloadAuthorization {
    // Verify tenant/owner, SUCCEEDED and not expired before returning key.
    DownloadInfo resolve(AuthenticatedActor actor, UUID jobId);
}
interface PrivateObjectStore {
    InputStream openVerified(String privateObjectKey);
}

@RestController
@RequestMapping("/v1/report-jobs")
class ReportDownloadController {
    private final DownloadAuthorization downloads;
    private final PrivateObjectStore objects;
    private final ActorResolver actors;

    ReportDownloadController(DownloadAuthorization downloads,
                             PrivateObjectStore objects,
                             ActorResolver actors) {
        this.downloads = downloads;
        this.objects = objects;
        this.actors = actors;
    }

    @GetMapping("/{id}/result")
    ResponseEntity<StreamingResponseBody> download(
            @AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        DownloadInfo info = downloads.resolve(
                actors.fromValidatedJwt(jwt), id);
        StreamingResponseBody stream = output -> {
            try (InputStream input = objects.openVerified(
                    info.privateObjectKey())) {
                input.transferTo(output);
            }
        };
        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType(
                        "text/csv;charset=UTF-8"))
                .contentLength(info.size())
                .header("Content-Disposition",
                        "attachment; filename=\"orders-report.csv\"")
                .header("X-Content-Type-Options", "nosniff")
                .cacheControl(CacheControl.noStore())
                .body(stream);
    }
}
~~~

**Download risks:** if storage fails once streaming begins, headers and `200` may already be committed and the server cannot switch to `503`; the client receives truncated data. Verify object existence/metadata before returning the response, emit accurate checksums/`Content-Length`, monitor streaming failures, bound concurrent downloads, and configure a bounded async executor. Re-downloading via GET is safe while the result is immutable and within TTL.

**Signed URLs** (if used instead of streaming) must have short TTLs and restrict object/method; never make bucket ACLs public. A presigned URL is also a bearer credential that can leak in logs/history/referrers; issue it only after tenant/owner checks and note trade-offs around revocation, CDN caching, and download auditing.

## 6. Worker Execution, Resource Limits, and Recovery

Workers never run inside HTTP controllers. You can use **Spring `@Scheduled`**, a message broker consumer, or a job worker framework. This exercise uses a PostgreSQL lease queue; each worker caps its concurrency rather than spawning unbounded threads. Claim and finalize are **short transactions**, while CSV generation and upload execute outside transactions.

### 6.1. Stoppable and Recoverable Worker Coordinator

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

record ClaimedJob(UUID id, long generation,
                  AuthenticatedActor actor, CreateReportJob request) {}

interface JobLeaseManager {
    // @Transactional: SKIP LOCKED claim and COMMIT before returning.
    Optional<ClaimedJob> claimNext(String workerId);
    // @Transactional: progress/heartbeat only for current generation.
    boolean heartbeat(ClaimedJob job, String workerId, long processed);
    // @Transactional: mark result only if current lease/fence is valid.
    boolean finalizeSuccess(
            ClaimedJob job, String workerId, StoredResult result);
    // @Transactional: retry or terminal FAILED according to policy.
    void recordFailure(
            ClaimedJob job, String workerId, String safeErrorCode);
}
record StoredResult(String objectKey, String sha256, long byteSize) {}
interface ReportGenerator {
    // May upload a private staging object. No DB transaction is kept open.
    StoredResult generate(ClaimedJob job,
                          ProgressReporter progress) throws Exception;
}
interface ProgressReporter {
    void report(long rowsProcessed);
}

@Component
class ReportWorker {
    private final JobLeaseManager leases;
    private final ReportGenerator generator;
    private final String workerId = UUID.randomUUID().toString();

    ReportWorker(JobLeaseManager leases, ReportGenerator generator) {
        this.leases = leases;
        this.generator = generator;
    }

    @Scheduled(fixedDelayString = "2000")
    public void runOne() {
        var maybe = leases.claimNext(workerId);
        if (maybe.isEmpty()) return;
        ClaimedJob job = maybe.get();
        try {
            StoredResult file = generator.generate(job,
                count -> {
                    if (!leases.heartbeat(job, workerId, count)) {
                        throw new LostJobLease();
                    }
                });
            if (!leases.finalizeSuccess(job, workerId, file)) {
                throw new LostJobLease();
            }
        } catch (LostJobLease lost) {
            // Stop; another worker may own the job. Sweep temp objects.
        } catch (Exception error) {
            leases.recordFailure(
                job, workerId, "REPORT_GENERATION_FAILED");
        }
    }
}
class LostJobLease extends RuntimeException {}
~~~

This is a **skeleton**, not a full implementation: enable scheduling, implement schema/repositories, storage adapters, logging/metrics, bounded executors, and **periodic heartbeats independent of row count**. If the data source stalls for 45 seconds between `report()` calls, a 30-second lease expires even though the worker hasn't crashed; production workers need a heartbeat watchdog respecting the absolute deadline and checking cancellation between batches.

**`@Scheduled fixedDelay` in the example runs one task per invocation** on the default scheduler; scale out across worker replicas or configure bounded concurrency. Never process 100,000 rows while holding a single DB transaction locking the job row; claim → COMMIT → process → finalize. `recordFailure` must also verify the lease token so an old worker cannot turn an already-`SUCCEEDED` job into `FAILED`.

### 6.2. Timeouts, Retries, and Cancellation

- **Retryable errors:** order-read timeouts, temporary storage unavailability, transient connection drops; back off exponentially with jitter, bounded attempts, and deadline. Avoid endlessly retrying 50 MiB uploads that saturate storage.
- **Terminal errors:** inputs violating business rules, exceeded row/file limits, unauthorized export data; record a safe error code and mark `FAILED` if policy forbids retries.
- **Deadline:** once `now` passes `deadline_at`, the sweeper terminates the job as **FAILED** with code `TIMEOUT`; a worker that lost its lease cannot finalize even if its upload just finished.
- **Cancellation:** `DELETE` records **CANCEL_REQUESTED** if `RUNNING`; the worker checks the token/cancel flag between batches. If `CANCEL_REQUESTED` wins before finalize, the worker stops and cleans temp files; if finalize wins first, `DELETE` must not falsely claim "cancelled."
- **Quota:** the active `QUEUED/RUNNING` slot must be released exactly once transactionally when leaving active states; prevent double decrements in races between sweeper and worker.

If using a broker instead of DB polling, write **job + outbox event** in one DB transaction; a dispatcher publishes with retries; consumers are idempotent on **job ID/lease generation**. Never write a job to the DB and send a broker message non-atomically while promising zero lost events.

### 6.3. Consistency Point of Exported Data

**Sequential paginated SELECTs over live data can duplicate or miss rows** as orders are inserted, deleted, or change sort/filter fields during export. For reproducible reports, pick a consistency boundary:

1. **As-of worker materialization**: the worker captures a **snapshot of rows/values** when export starts, then sequentially builds CSV from that snapshot; this is the recommended policy for this exercise.
2. **As-of request acceptance**: stronger; if business requires exact data as of when `POST` arrived, use temporal/versioned data or capture the snapshot inside the acceptance transaction rather than merely filtering `from/to` timestamps.

One way to materialize a bounded dataset in PostgreSQL is a single-statement/transaction **INSERT ... SELECT** copying export columns into a job-scoped staging table:

~~~sql
CREATE TABLE report_snapshot_rows (
    job_id uuid NOT NULL,
    row_number bigint NOT NULL,
    order_id uuid NOT NULL,
    exported_record jsonb NOT NULL,
    PRIMARY KEY (job_id, row_number)
);

-- Executed in a separate transaction during worker materialization.
-- A single INSERT...SELECT observes a consistent statement snapshot.
INSERT INTO report_snapshot_rows
       (job_id, row_number, order_id, exported_record)
SELECT :job_id,
       row_number() OVER (ORDER BY o.created_at, o.id),
       o.id,
       jsonb_build_object(
           'id', o.id, 'createdAt', o.created_at,
           'status', o.status, 'total', o.total)
  FROM orders o
 WHERE o.tenant_id = :tenant_id
   AND o.owner_id = :actor_id
   AND o.created_at >= :from_time
   AND o.created_at < :to_time
   AND (:status IS NULL OR o.status = :status);
~~~

This is a **directional pattern**: production needs partitioning/cleanup of snapshot rows, enforcing row limits **before or during materialization**, and managing transaction, storage, and index costs. **Copying `exported_record`** freezes both membership and values as of the snapshot; storing only order IDs and joining live `orders` later causes deleted/changed rows to break snapshot consistency. For multi-million-row datasets, use a **versioned/as-of data source** or snapshot-capable export engine instead of a massive transaction.

**Read consistency matters:** capturing from a lagging read replica reflects replica state, not necessarily recent primary commits. Publish your source and freshness policy. When writing CSV incrementally, never write an incomplete upload into the public result path; publish the object only at finalization.

### 6.4. Generating CSV Without OOM or Formula Injection

Stream headers and rows in UTF-8; escape commas, CR, LF, and double quotes per CSV conventions. If opened in Excel/Sheets, cells starting with **=, +, -, @, tab, or control characters** can be interpreted as formulas upon import. Pick a policy: prefix-escape untrusted fields when targeting spreadsheets, or deliver raw machine-readable CSV with documented warnings; **modifying values for safety can alter original data meaning**, so document and test your choice.

Enforce **max rows, max output bytes, execution deadline, and streaming batch size**; if exceeded, fail with `FAILED` (`REPORT_TOO_LARGE`) instead of marking a truncated CSV as `SUCCEEDED`. Compute SHA-256 and `byteSize` over the **final encoded bytes**. Set a fixed/safely escaped `Content-Disposition` filename—never raw user input, preventing response splitting or path traversal.

### 6.5. TTL Cleanup Without Deleting Active Results

A sweeper scans `SUCCEEDED` jobs with **expires_at ≤ now()**, conditionally transitions them to `EXPIRED`, and deletes referenced objects with idempotent retries. Deleting objects before updating state risks a concurrent `GET` returning `200` for a vanished file. Define a consistent policy for **in-flight downloads**: enforce TTL, block new downloads once expired, and optionally allow already-started downloads to finish. If object storage enforces lifecycle rules automatically, ensure storage TTL is never **shorter** than the API's advertised expiration.

Never store long-lived signed URLs in the DB or publicly cache private results. Audit metadata may outlive the file per retention/compliance; expired states and **`410`** responses must never disclose other tenants' names or metadata to unauthorized callers.

## 7. Security, Quotas, and Observability Across the Job Lifecycle

**Permission is never "granted once" just because the client created the job.** Every status GET, result GET, and cancellation DELETE must re-authenticate and check current **tenant/owner/role**. If export permissions are revoked after job creation, blocking downloads (or cancelling the job) per compliance rules is appropriate—never treat a URI/`jobId` as a bearer token.

### 7.1. Route and Domain Authorization

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportApiSecurity {
    @Bean
    SecurityFilterChain reportApi(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/v1/report-jobs")
                .hasAuthority("SCOPE_reports:export")
            .requestMatchers(HttpMethod.GET, "/v1/report-jobs/**")
                .hasAuthority("SCOPE_reports:read")
            .requestMatchers(HttpMethod.DELETE, "/v1/report-jobs/*")
                .hasAuthority("SCOPE_reports:export")
            .anyRequest().denyAll())
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
            .sessionManagement(s -> s.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(c -> c.disable())
            .build();
    }
}
~~~

In this example, POST needs **reports:export**, while status/download needs **reports:read**. Test principals must carry **both** to run the full quickstart; docs/issuers must provision these scopes. Disabling CSRF is safe only for **stateless bearer-token APIs that do not authenticate writes via cookies**. Keep CSRF protection if using a BFF/session cookie. The JWT resource server must validate **signatures, issuer, audience, exp/nbf, scopes, and accepted algorithms**; security filters do not replace tenant/owner predicates on job queries. Auth failures return **401 + WWW-Authenticate**, missing scopes return `403`, and invisible jobs return `404`.

**Resource limits:** gateway rate limits per verified principal, service enforces transactional per-tenant quotas, workers cap concurrency, and result downloads cap bandwidth/egress. An idempotency replay must not consume an extra quota slot. Never let callers specify object keys or file paths to avoid **path traversal/SSRF**.

### 7.2. Metrics and Trace IDs for Debugging

| Metric or log event | Meaning |
|---|---|
| **report_jobs_submitted_total** | Committed logical jobs, not HTTP POST count |
| **report_jobs_in_state{state}** | Job count per state (bounded cardinality) |
| **report_job_execution_seconds** | Execution duration histogram for succeeded/failed jobs |
| **report_job_retries_total{reason}** | Retried attempts; reason from an allowlist |
| **report_jobs_lease_expired_total** | Crashed/slow workers losing lease ownership |
| **report_result_bytes_total** | Total exported/downloaded bytes for capacity planning |
| **report_expired_objects_pending** | Cleanup lag past TTL |

Logs should include **traceId, requestId, jobId (access-restricted), generation, safe error code**, deadline, and state transitions. **Never use jobId, tenantId, userId, idempotency key, CSV rows, or object keys** as metric labels; avoid cardinality explosions and data leaks. For work outside HTTP context, link worker logs/traces via stored **jobId/operationId** or trace links rather than assuming a POST span stays active for 15 minutes.

Useful alerts: rising `RUNNING` jobs with expired leases, `QUEUED` wait exceeding SLA, rising `FAILED` ratio, sustained storage 5xx, or growing cleanup lag. Runbook: inspect DB state/generation, queue age, and object manifest; **never manually mark a job SUCCEEDED** without verifying the file, hash, and download permissions.

## 8. OpenAPI Excerpt and Contract-Testing Quickstart

An OpenAPI specification must clarify **202 is acceptance only**, status/result URLs, scopes, idempotency header, errors, caching, and TTL. Condensed example using **example.test strictly for illustration**, not a production-complete schema spec:

~~~yaml
openapi: 3.1.0
info:
  title: Report Jobs API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateReportJob:
      type: object
      required: [format, from, to]
      additionalProperties: false
      properties:
        format: { type: string, enum: [CSV] }
        from: { type: string, format: date-time }
        to: { type: string, format: date-time }
        status: { type: string }
    JobState:
      type: string
      enum: [QUEUED, RUNNING, CANCEL_REQUESTED,
             SUCCEEDED, FAILED, CANCELLED, EXPIRED]
paths:
  /v1/report-jobs:
    post:
      operationId: submitReportJob
      security:
        - bearerAuth: []
      summary: Accept a durable asynchronous report job
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: { type: string, minLength: 8, maxLength: 128 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateReportJob'
      responses:
        '202':
          description: Job accepted, processing not yet complete
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
            Retry-After:
              schema: { type: string }
        '400': { description: Invalid request }
        '401': { description: Missing or invalid token }
        '403': { description: Insufficient permission }
        '409': { description: Idempotency key conflict }
        '429': { description: Tenant quota reached }
  /v1/report-jobs/{id}:
    get:
      operationId: getReportJob
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200': { description: Current job state }
        '401': { description: Missing or invalid token }
        '403': { description: Insufficient permission }
        '404': { description: Job not visible }
        '410': { description: Job retention expired }
  /v1/report-jobs/{id}/result:
    get:
      operationId: downloadReport
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200':
          description: Download completed CSV report
          content:
            text/csv:
              schema: { type: string, format: binary }
        '409': { description: Result not yet ready }
        '410': { description: Result expired }
~~~

**Intentional gaps to complete upon submission:** with a plain HTTP Bearer scheme, security requirements **cannot express OAuth2 scopes** in OpenAPI. When publishing, use **OAuth2/OIDC securitySchemes** and declare **reports:export/reports:read** per operation if machine-readable scopes are needed, or document scopes in prose when the scheme does not support them. Add full **JobView/result schemas, Problem Details, Content-Disposition, Cache-Control, 401 challenges, DELETE cancellation, request limits**, and errors before considering the spec complete.

### 8.1. HTTP Quickstart

1. Obtain an **access token with the right issuer/audience and `reports:export` + `reports:read`**, never an ID token or token from another environment.
2. Send POST with a stable **Idempotency-Key**; verify **202, Location, and QUEUED body**.
3. Poll the `Location` URI respecting **Retry-After and exponential backoff with jitter**, bounded by a client deadline. While QUEUED/RUNNING, do not send a new POST.
4. Once SUCCEEDED, GET `result.href` for **text/csv**, verifying byte size/checksum if published. On FAILED, surface the safe error code; on EXPIRED, prompt to submit a new job.
5. After an HTTP timeout on POST or GET result, **never guess the outcome**; retry with the same key or check status via the known operation ID.

Never **poll 10 times/second**, as a single client can generate hundreds of requests in minutes. The API should rate-limit status GETs as needed and document `Retry-After`; clients must stop when deadlines expire, on unrecoverable 401/403/404, or on terminal job states—never poll forever.

## 9. Testing: Failures You Must Reproduce

Unit tests proving DTO serialization alone are insufficient. You need **HTTP contract tests**, **integration tests with real PostgreSQL or Testcontainers**, worker/storage fakes, and **fault injection at transaction/upload boundaries**. No Gradle/Java commands were executed while authoring this guide; these tests are for learners to implement and run in their own projects.

### 9.1. End-to-End Test Matrix

| Case | Setup / action | Required assertions |
|---|---|---|
| **1. Happy path** | Valid POST → worker runs → GET status → GET result | 202, 200 state SUCCEEDED, 200 CSV with exact rows and checksum |
| **2. Replay** | POST same actor/key/payload twice | Same job ID; 1 job row, quota reserved only once |
| **3. Key conflict** | Same key with different date/status/format | 409; original job untouched |
| **4. Parallel submit** | Two concurrent POSTs with same key | Unique constraint permits only one logical job |
| **5. Worker race** | Two workers claim one QUEUED job | Only one claim succeeds; generation increments properly |
| **6. Crash after claim** | Kill worker while RUNNING | After lease expiry, job is reclaimed if deadline remains |
| **7. Crash after upload** | File PUT succeeds, fails before finalize | No false SUCCEEDED; retry publishes valid object, orphan cleaned |
| **8. Stale worker** | Lease generation=1 expires, generation=2 claimed | Gen=1 cannot heartbeat or finalize |
| **9. Exhausted attempts/deadline** | Repeated transient failures | Job FAILED with safe error code, not stuck RUNNING |
| **10. Polling** | GET while QUEUED/RUNNING/SUCCEEDED | 200 states, Retry-After when active, result link only when ready |
| **11. Download before ready** | GET /result while QUEUED | 409 RESULT_NOT_READY, no partial CSV |
| **12. Cross-tenant** | Tenant B JWT accesses Tenant A's ID | 404/403 per policy, no object key or A metadata leaked |
| **13. Scope/credential** | Missing token, wrong aud, missing reports:read | 401/403; backend still checks tenant/owner |
| **14. TTL** | Fake clock past expiresAt, sweeper runs | GET result 410 per policy, object safely deleted |
| **15. Cancellation race** | DELETE as worker nears finalize | One valid terminal state, never exposes cancelled file |
| **16. Report consistency** | Insert/delete orders during export | CSV matches snapshot policy, no duplicated/skipped rows |
| **17. Safe CSV** | Text with commas/newlines/quotes/formula-like prefixes | Proper CSV escaping and spreadsheet-injection policy applied |
| **18. Limits** | >100k rows, >50MiB, >3 active jobs | FAILED/429 per contract, no OOM, no leaked quota slots |

**Tests must inspect database and object storage state**, not merely mock a service returning `SUCCEEDED`. When a fault is injected after DB commit but before the HTTP response, the timed-out client must still be able to **retry with the same key** and find the existing job. For concurrency, use **barriers/independent transactions**, never `Thread.sleep` to guess when a commit happened.

### 9.2. HTTP Testing with MockMvc

The test skeleton below assumes the project has configured mock JWT principals, a real/fixture job repository, and a test database. Spring Security Test's `jwt()` post-processor must build a principal compatible with `ActorResolver`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ReportJobContractIT {
    @Autowired MockMvc mvc;

    @Test
    void postReturnsDurableJobUri() throws Exception {
        UUID tenant = UUID.randomUUID();
        UUID user = UUID.randomUUID();
        String json = """
            {"format":"CSV","from":"2026-11-01T00:00:00Z",
             "to":"2026-11-15T00:00:00Z","status":"PAID"}
            """;
        var result = mvc.perform(post("/v1/report-jobs")
            .with(jwt().jwt(t -> t.subject(user.toString())
                .claim("tenant_id", tenant.toString()))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_reports:export")))
            .header("Idempotency-Key",
                    "625af9f7-9c0f-4cab-91b1-7e9f523f5631")
            .contentType(MediaType.APPLICATION_JSON)
            .content(json))
            .andExpect(status().isAccepted())
            .andExpect(header().exists("Location"))
            .andExpect(jsonPath("$.state").value("QUEUED"))
            .andReturn();

        String location = result.getResponse().getHeader("Location");
        assertNotNull(location);
        // Read using token with reports:read, not implicitly reusing write scope.
        mvc.perform(get(location).with(jwt()
            .jwt(t -> t.subject(user.toString())
                .claim("tenant_id", tenant.toString()))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports:read"))))
            .andExpect(status().isOk());
    }
}
~~~

This is a **test skeleton**: repositories, JWT actor mapping, transaction manager, DB migrations/fixtures, and job runner must be wired in a real project. **Never put `@Transactional` on the whole test** and conclude the job committed from the same connection; read from a separate transaction after receiving `202`. **Mock JWTs do not validate real signatures/issuers/audiences**; add dedicated resource-server tests using invalid signatures, sandbox issuers in production, expired tokens, or mismatched audiences.

### 9.3. Reproducible Fault-Injection Sequences

~~~text
CASE: Crash after upload
  1. Seed order source snapshot; create job, assert 202.
  2. Worker #1 claims generation=1.
  3. Worker #1 uploads file to private staging object.
  4. Inject DB finalize failure / terminate worker.
  5. Assert job != SUCCEEDED; GET result != 200.
  6. Expire lease under controlled test clock.
  7. Worker #2 claims generation=2, reruns or reuses safe snapshot.
  8. Worker #1 tries finalize -> affected_rows=0.
  9. Worker #2 finalizes; GET result=200, checksum valid.
 10. Sweeper removes orphan from generation=1.

CASE: Retry POST after lost response
  1. POST commits job, proxy drops HTTP response.
  2. Client retries same Idempotency-Key and canonical payload.
  3. Assert same jobId, one quota slot, no duplicate row.
~~~

For report snapshots, if a retry builds a **fresh snapshot at a later execution time**, CSV contents could differ between attempts. Preserve/pin the **snapshot ID + data/version** once materialized, or explicitly document in the contract that **one final consistent copy at the winning attempt** is guaranteed. Never claim "as-of POST request" results without a versioned data source capable of delivering it.

## 10. Runbook, Monitoring, and Operability

When `QUEUED` jobs pile up or users report "job stuck," never mutate state manually before gathering evidence:

1. **Inspect the job within permitted scope:** state, attempt, `lease_generation`, deadline, last heartbeat, `processed_rows`; never post raw CSVs or credentials in support channels.
2. **Isolate the cause:** no workers running, exhausted DB pool, quota-throttled jobs, slow source reads, object storage 5xx, orphan uploads, or lease reclaimed by another worker.
3. **Check the incident window:** queue age p95/p99, worker CPU/memory, object bytes/errors, DB locks, generation churn, and deploy timestamps.
4. **Safe mitigation:** scale workers within resource budgets, reduce concurrency if DB is saturated, retry via valid leases, pause new jobs if infrastructure quota is exhausted. Never disable tenant filters, skip checksums, or reset generation to force finalization.
5. **Reconcile:** every `SUCCEEDED` job has a downloadable object; `FAILED/CANCELLED` expose no public results; active quota slots are not leaked; orphan objects are cleaned up.
6. **Close the incident:** re-run happy-path + crash + cross-tenant tests, monitor queue age/`FAILED` rate, and update runbooks and alerts.

**Retention operations:** document separate TTLs for metadata and files, run cron/sweepers with least privilege, and ensure object lifecycle never deletes earlier than the API TTL. Consider download rate limits, access auditing, and egress costs. Separate secrets management across DB/storage/JWT issuers; never use public buckets just to simplify a demo.

## 11. Gradable Capstone Assignment and Extensions

**Assignment:** build the **Report Export Jobs** service per sections 1–10. Seed an `orders` table with data for two tenants, multiple timestamps, and statuses. Run **two API replicas and two worker replicas** to prove idempotency and leases do not depend on single-instance RAM. Use PostgreSQL (Testcontainers for integration tests), a private filesystem/object-store test adapter, Spring MVC, and OAuth2 Resource Server mock JWTs for HTTP tests, plus at least one test verifying a real token at the trust boundary.

### 11.1. Suggested Implementation Milestones

| Milestone | Completion requirements | How to verify |
|---|---|---|
| **A — Contract** | OpenAPI for POST/status/result, state machine, errors, and scopes | Lint spec and review HTTP examples |
| **B — Durable acceptance** | POST 202 after COMMIT; atomic idempotency + quota | Two POSTs with same key, crash after COMMIT |
| **C — Worker** | Claim lease, progress, bounded retries, fenced finalize | Competing workers, lease expiry, stale finalize |
| **D — Result** | Clear snapshot contract, CSV streaming, private object + checksum | Accurate rows, download on SUCCEEDED, 409 before ready |
| **E — Security** | Tenant isolation, read/export scopes, safe errors, TTL | Tenant B JWT/viewer role cannot access Tenant A's result |
| **F — Operations** | Metrics, cancellation (optional), sweeper, runbook | Stuck job + expired object drills |

**Minimum mandatory milestones:** A–E. Cancellation and signed URLs can be treated as extensions if time is limited, yet TTL handling and stuck-job recovery must still be documented. Never build a mock demo that immediately flips state to `SUCCEEDED` inside the controller to fake tests.

### 11.2. 100-Point Grading Rubric

| Category | Points | Criteria |
|---|---:|---|
| REST/OpenAPI contract | 20 | 202+Location, 200 status/result, Retry-After, proper errors, consistent examples |
| Transactions/idempotency/quota | 20 | Durable job, same-key replay, payload mismatch conflict, proper concurrency |
| Worker/recovery | 20 | Atomic claim, lease fencing, retry/deadline, never publishes partial data |
| Storage and consistency | 15 | Private files, hash/bytes/TTL, snapshot policy, CSV escaping |
| Authentication/authorization | 15 | JWT/scopes, tenant/owner checks, negative tests, zero data leakage |
| Testing/observability/runbook | 10 | Integration/fault matrix, metrics, and operational procedures |

**Automatic failure regardless of score** if any of these remain: tenant A can download tenant B's file; returning `SUCCEEDED` when no file exists; two POSTs with the same key produce duplicate side effects; uploading files to an uncontrolled public bucket; exporting another tenant's rows into the CSV; or disabling JWT validation to make tests pass.

### 11.3. Self-Check Questions After Submission

1. Client sends POST, DB COMMITs, then the proxy returns 504. **What must the client do?** — Retry with the same key or query the known operation; 504 does not prove the job wasn't created.
2. Worker writes the file to storage, then loses power before DB `SUCCEEDED`. **Should the file be downloadable?** — No, there is no published authorized result yet; retries/sweepers handle temp objects.
3. Worker A holds generation 1, its lease expires, and B claims generation 2. A finishes before B. **Who may finalize?** — Only the worker holding the current lease/generation under CAS and within the deadline.
4. Status JSON reports progress 100% while upload is still in flight. **Is the contract right?** — No, 100% must reflect published readiness; final readiness requires the final object + DB commit.
5. Another tenant guesses your job UUID. **Can they download the CSV?** — No; every GET checks actor, tenant, scope, and policy, never trusting UUIDs as credentials.
6. A report reads orders using offset pagination while new orders arrive between pages. **What happens?** — Rows can be duplicated or skipped; use snapshot materialization or versioned reads rather than merely increasing page size.
7. A result hits its TTL while a client is mid-download. **What must be defined?** — Rules distinguishing in-flight downloads from new downloads, object lifecycle, and 410 responses.
8. A job ends in `FAILED`, and GET status returns `500`. **What is wrong?** — Business failure of the job still leaves the status resource readable at `200`; `500` indicates the status service itself broke.

## 12. Final Checklist and References

- [ ] Create a **durable job resource**, returning `202` only after DB COMMIT.
- [ ] Scope **Idempotency-Key** by tenant/actor; fingerprint payloads; protect races with unique constraints.
- [ ] Enforce tenant quotas via **atomic reservation**; replays never consume extra slots.
- [ ] GET status reflects the state machine, `Retry-After`, and deadline; errors use **Problem Details**.
- [ ] Worker claims via **FOR UPDATE SKIP LOCKED** or equivalent; leases and fencing prevent stale finalization.
- [ ] Worker never holds DB transactions open across uploads; retry/backoff/deadline/cancel are defined.
- [ ] Final file is exposed only after **upload + checksum + DB finalize** succeed.
- [ ] CSV enforces row/byte limits, escaping, formula-injection policy, and clear snapshot consistency.
- [ ] Status/result/cancel all check **JWT issuer/audience/scope and tenant/owner**.
- [ ] GET result never leaks object keys; private storage, `no-store`, TTL, and content headers are correct.
- [ ] Test crashes/retries/parallel claims, cross-tenant access, post-commit timeouts, cleanup, and expired results.
- [ ] Provide metrics/traces/runbooks for queue age, expired leases, `FAILED` jobs, and storage errors.

References: **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **OpenAPI Specification 3.1**, https://spec.openapis.org/oas/v3.1.0.html; **Spring MVC**, https://docs.spring.io/spring-framework/reference/web/webmvc.html; **Spring Security OAuth2 Resource Server**, https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html; **Spring Transaction Management**, https://docs.spring.io/spring-framework/reference/data-access/transaction.html; **PostgreSQL SELECT FOR UPDATE SKIP LOCKED**, https://www.postgresql.org/docs/current/sql-select.html; **Testcontainers PostgreSQL**, https://java.testcontainers.org/modules/databases/postgres/; **Transactional Outbox Pattern**, https://microservices.io/patterns/data/transactional-outbox.html.

**Conclusion:** Designing asynchronous REST jobs properly goes beyond returning `202` and spawning a thread. The system needs **committed job records**, **safe idempotency and quotas**, **worker leases/fencing**, **honest status reporting**, **results downloadable only after publication**, **tenant authorization**, and **crash recovery**. Only when these properties are proven through HTTP, database, storage, and fault tests can users reliably submit jobs, track progress, and download reports.
