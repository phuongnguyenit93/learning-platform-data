# Preventing Duplicate Job Creation Requests and Recovering After Restarts

A user requests exporting a report of millions of transactions. Because the API cannot return the file right away, it accepts the request, creates an **export job**, and returns a link to track progress. Just as the server finishes saving the job, the HTTP connection drops. The user clicks again; if every POST creates a new job, the system processes the same report multiple times, wasting resources or incurring extra costs. Furthermore, if the application keeps its queue only in RAM, a restart can wipe out already-accepted jobs.

A sound design must solve **two independent yet related problems**:

1. **Submission idempotency:** multiple requests carrying the same intent must resolve to **a single logical job**, even under concurrent submissions or retries after timeouts.
2. **Durable recovery:** when the API, worker, or broker restarts, already-accepted jobs can still be discovered, retried safely, or reconciled.

This lesson belongs to the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module. We combine resource/URI contracts, HTTP statuses, idempotency, Java/Spring, databases, queues, security, and failure testing. Examples use **PostgreSQL**, though the transactional and operation-identification principles apply to equivalent technologies.

## 1. Objectives and System Invariants

After this lesson, you will be able to design a job-creation API using **POST + Idempotency-Key**, read status with **GET**, return **202 Accepted + Location**, guarantee durable persistence before responding; use **unique constraints/transactions/outbox** to prevent duplicates; apply **leases + fencing** for workers; and test restarts, crashes, retries, authorization, and external side effects.

Three invariants to turn into verification criteria:

- **I1 — One logical request, one job:** within the published key scope, the same idempotency key and equivalent payload never create a new job. The same key with a different payload must be rejected.
- **I2 — Accepted means traceable:** once the server returns 202, the job and recovery metadata have been **committed to a durable store**. A worker may not have run yet, but the job must never live solely in one process's memory.
- **I3 — Retries never duplicate business impact:** multiple *attempts*, event deliveries, or worker executions may occur; effects requiring exactness must be deduplicated or reconciled at the appropriate boundary.

**I1 does not imply I3.** API-level deduplication stops creating two jobs, but it does not by itself stop a worker from sending an email or calling a payment gateway twice after a crash.

## 2. HTTP Contract: Create Job Then Monitor

Suppose a user generates a filtered report:

~~~http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-2026-11-customer-73

{"from":"2026-11-01","to":"2026-11-17","format":"csv"}
~~~

After **committing the job**:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/j-73
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "j-73",
  "status": "QUEUED",
  "statusUrl": "/v1/jobs/j-73"
}
~~~

**202 Accepted** states that the request was accepted for processing but work is **not yet complete**; it does not guarantee the job will succeed. Here **Location** is the URI of the job resource under the *API's contract*, enabling client lookups. Do not confuse 202 with **201 Created**: if an API models creating a job resource that completes immediately, 201 can also fit, whereas this lesson selects 202 to emphasize unfinished asynchronous processing.

The client does not need to hold the HTTP connection open until the report is ready:

~~~http
GET /v1/jobs/j-73 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "j-73",
  "status": "SUCCEEDED",
  "result": {"href": "/v1/report-exports/j-73/file"},
  "finishedAt": "2026-11-18T09:20:00Z"
}
~~~

GET only reads status; a FAILED job can still be fetched via HTTP 200. **HTTP status** describes the request, whereas **job.status** describes execution progress.

### 2.1. What Do Duplicate Requests Receive?

| POST scenario | Suggested response | Effect |
|---|---|---|
| New key, valid payload | **202 + Location** of new job | Creates one job and persists durably |
| Same key, same payload, job queued/running | **202 + same Location** | Does not create a new job |
| Same key, same payload, job already finished | **200 + same Location** and current state | Does not create a new job; status may differ from first response |
| Same key, different payload | **409 Conflict** with code **IDEMPOTENCY_KEY_REUSED** | Neither alters old job nor creates new job |
| Missing key when endpoint requires it | **400 Bad Request** | Rejects job |
| Invalid data | **400/422** per contract | Does not create job |
| Unauthenticated / unauthorized | **401/403**, or **404** when hiding resources | Does not disclose another user's job |
| Overloaded or quota exceeded | **429/503** by cause; optionally Retry-After | Does not claim job accepted if uncommitted |

This is an **illustrative policy**, not mandatory codes for every API (some use 422 when an existing key carries a different payload). Idempotency ensures **not duplicating the logical operation**, rather than forcing identical responses forever.

If the client hits a timeout/502/504 while creating a job, **never generate a new key for the same operation**. Retry with the **same key and same payload**, or query by operation ID if the contract supports it. A gateway **504** does not prove the job-creation transaction rolled back.

### 2.2. Structured Error Information

Example using **Problem Details (RFC 9457)**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key belongs to another request",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "Use the original payload or a new key for a new operation."
}
~~~

**code** is an application extension, not a required member of RFC 9457. Never return raw payloads, secret keys, or stack traces inside detail.

## 3. Idempotency Key Scope and Request Fingerprinting

**Idempotency-Key** is meaningful only when the server defines what it identifies and for how long.

Example data key:

~~~text
scope = (tenantId, operationType, idempotencyKey)
operationType = "CREATE_REPORT_EXPORT"
payloadFingerprint = SHA-256(canonicalBusinessRequest)
~~~

Scope must be **determined by the server from the authenticated principal/tenant**, never blindly trusting a client-declared `tenantId` field. Two tenants might accidentally pick the same key string, yet **must never read, modify, or retrieve each other's jobs**.

### 3.1. What Does “Same Payload” Mean?

JSON may vary in whitespace or key ordering while carrying the same meaning:

~~~json
{"from":"2026-11-01","to":"2026-11-17","format":"csv"}
~~~

~~~json
{"format":"csv","to":"2026-11-17","from":"2026-11-01"}
~~~

If the contract treats both requests as equivalent, the fingerprint should be computed from the **validated/normalized business object** (fields, timezones, dates, formats, default options, schema version), rather than hashing raw JSON bytes. Every field affecting the outcome must be included in the fingerprint; never omit filters, accounts, or export formats.

Hashes only verify **request consistency**; they do not replace access control or provide confidentiality. Never write raw requests holding sensitive data into access logs for deduplication.

### 3.2. Key Retention Lifetime

If the key retention policy is **72 hours**, clients must be informed that retries after that window might no longer resolve to the same operation. However, if a job has already executed with non-repeatable impact, **deleting the deduplication record before real replay risk ends is dangerous**.

In reporting systems, you can retain jobs/statuses for 30 days and keep idempotency mappings aligned with that lifecycle or keep minimal tombstones longer. For payments/refunds, pair this with **business operation IDs and durable unique constraints**, not merely Redis TTLs. If a user intentionally submits a **new request**, they use a new key; same payload + new key **is not blocked by default** unless business rules enforce another constraint.

## 4. Data Design: Unique Constraints Are the Reliable Deduplication Point

A minimal PostgreSQL example:

~~~sql
CREATE TABLE jobs (
    job_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    operation_type TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    request_payload JSONB NOT NULL,
    status TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_run_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    result_uri TEXT,
    error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT jobs_dedup UNIQUE
        (tenant_id, operation_type, idempotency_key)
);

CREATE INDEX jobs_recovery_idx
    ON jobs (status, next_run_at, lease_until);

CREATE TABLE job_outbox (
    event_id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES jobs(job_id),
    event_type TEXT NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

Production requires CHECK/enum constraints, retention, tenant-scoped indexes, and authorization; UUIDs are not authorization.

### 4.1. One Transaction for Both Job and Dispatch Signal

~~~mermaid
sequenceDiagram
    actor C as Client
    participant A as Orders/Exports API
    participant D as Durable DB
    participant W as Dispatcher/Worker
    C->>A: POST /report-exports + key K
    A->>D: BEGIN
    A->>D: INSERT jobs (unique tenant,operation,K)
    A->>D: INSERT outbox(event for job)
    A->>D: COMMIT
    D-->>A: Commit OK
    A-->>C: 202 + Location /jobs/J
    W->>D: Read outbox / scan pending jobs
    W->>D: Claim job J
    Note over W,D: Worker can start even after API restarts
~~~

**Return 202 only after the transaction commits.** If the DB cannot persist durably, do not send 202 and keep a job solely in memory. The outbox is written in the same transaction to eliminate the gap of “job exists, enqueue event was lost.” Workers still need to **scan DB jobs** for a recovery path if the outbox publisher or broker fails.

### 4.2. Two Concurrent POSTs with the Same Key

Do not use:

~~~text
if not exists(key):
    insert(job)
~~~

across two concurrent requests without locking or a unique constraint. Both can observe “not exists” and insert two jobs.

On PostgreSQL, you can use:

~~~sql
INSERT INTO jobs (
    job_id, tenant_id, operation_type, idempotency_key,
    request_hash, request_payload, status
) VALUES (
    :job_id, :tenant_id, 'CREATE_REPORT_EXPORT', :key,
    :hash, CAST(:payload AS jsonb), 'QUEUED'
)
ON CONFLICT (tenant_id, operation_type, idempotency_key)
DO NOTHING
RETURNING job_id;
~~~

If INSERT returns `job_id`, insert the outbox record and commit. Otherwise, under **READ COMMITTED**, run a fresh SELECT to find the committed key, compare `request_hash`, and return either the existing URI or 409. If the competing record is not visible yet, retry the query with bounds; the **unique constraint** prevents races.

**Never enqueue before commit:** workers may receive the event and fail to find the job, or the job may roll back. **Never call a broker directly inside a transaction assuming atomicity:** DB commits and network publishes do not share a standard transaction; use an outbox or a proven equivalent transactional design.

## 5. Job Lifecycle and Recovery After Restart

A sufficient state machine:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED: Commit create-job
    QUEUED --> RUNNING: Claim with lease
    RUNNING --> SUCCEEDED: Result saved
    RUNNING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> RUNNING: Due and claimed
    RUNNING --> FAILED: Permanent error or max attempts
    RUNNING --> RUNNING: Lease expired and another worker reclaims
    QUEUED --> CANCELLED: Cancelled before running
    RETRY_WAIT --> CANCELLED: Cancelled before retry
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

In practice, the RUNNING → RUNNING edge represents **a new attempt**, not the stale worker noticing it was replaced. You can add **CANCEL_REQUESTED** for active jobs, heartbeats, job timeouts, and operator retry flows. **FAILED** jobs should record a safe `errorCode` and failure timestamp; never let transient errors spin in infinite loops.

### 5.1. Claiming Jobs via Leases, Not RAM Variables

Workers acquire execution ownership using an **atomic** operation setting:

- **lease_token:** unique ID for the current attempt.
- **lease_until:** expiration timestamp if not renewed.
- **attempt_count:** number of execution starts, to cap retries and trigger alerts.

PostgreSQL supports a claim pattern such as:

~~~sql
WITH candidate AS (
    SELECT job_id
    FROM jobs
    WHERE (
        status IN ('QUEUED', 'RETRY_WAIT')
        OR (status = 'RUNNING' AND lease_until < now())
    )
      AND next_run_at <= now()
    ORDER BY next_run_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE jobs j
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    lease_token = :new_lease_token,
    lease_until = now() + interval '120 seconds',
    updated_at = now()
FROM candidate c
WHERE j.job_id = c.job_id
RETURNING j.*;
~~~

**SKIP LOCKED** is a PostgreSQL-specific feature useful when multiple workers contend for jobs. Bound worker counts, leases, execution times, and **lease renewal/heartbeats**; a 10-minute task cannot finish safely on a 2-minute lease without renewal.

When saving results, use **fencing** so a stale worker cannot overwrite state after the lease moved to another worker:

~~~sql
UPDATE jobs
SET status = 'SUCCEEDED',
    result_uri = :result_uri,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_token = :my_lease_token
  AND lease_until > now();
~~~

**Zero updated rows** means this worker no longer holds finalization rights per policy. It must not proceed as if successful; verify the lease and current state. In production, a **monotonically increasing `lease_epoch`** can serve as a fencing token, which matters when target systems compare attempt ordering.

### 5.2. Where Do Workers Rediscover Jobs After Restart?

**The source of truth is the durable job store**, not items left in an in-memory thread pool:

1. A worker or scheduler starts up and reads due **QUEUED/RETRY_WAIT** jobs.
2. Finds **RUNNING jobs with expired leases** to reclaim per rules.
3. Claims atomically, receives a new lease token, and enforces attempt limits.
4. Resumes from a checkpoint or reruns the job with idempotent effects.
5. Commits results conditionally; on transient failure, writes **RETRY_WAIT + next_run_at** with backoff/jitter.

Queues/brokers **wake workers quickly**; they do not have to be the sole source of truth. If an outbox event is delivered twice, both workers still race safely on the claim. If the broker goes down temporarily, periodic scanners still pick up committed jobs.

### 5.3. Leases Alone Do Not Prevent Duplicate External Effects

Worker A might ask a PSP for a refund and then **pause too long**; its lease expires and worker B picks up the same job. Fencing on the **jobs table** only stops A from overwriting status; it **does not automatically cancel the PSP call already sent**.

For emails, payments, ERPs, or external resource allocations, maintain a **stable external operation ID** (e.g., `refundId` or `reportArtifactId`) alongside idempotency supported by the target service. If downstream lacks support, the worker must **query/reconcile before retrying** or accept and govern at-least-once semantics. Never promise “exactly-once execution” merely because you have leases and UNIQUE keys.

## 6. Crash Points That Must Be Verified

| Failure moment | What may have happened | Safe recovery |
|---|---|---|
| Before transaction commit | No job accepted | Retrying POST with same key creates the job |
| Commit succeeded, 202 response lost | Job already exists, client thinks it failed | Retry with same key finds the **same job ID** |
| Job committed, API restarts before publishing queue event | Job sits in DB/outbox | Dispatcher reads outbox; scanner finds QUEUED |
| Outbox publisher sends event, loses ACK | Event may have reached broker | Re-publishing event is allowed; workers claim/deduplicate |
| Worker claims job then crashes | RUNNING with lease, incomplete | Lease expires and another worker reclaims |
| Worker wrote file, did not write SUCCEEDED | Artifact may exist | Write artifact under a deterministic ID/name; check before regenerating |
| PSP completed side effect, worker crashes before saving result | External outcome unknown | Query PSP by external operation ID; never mint a new key |
| Stale worker wakes after lease changed | Two attempts active simultaneously | Fencing on DB writes; downstream deduplication/reconciliation |
| DB or storage loses durability | Cannot verify committed jobs | Requires backups/replication/restore, RPO/RTO; cannot be fixed by retries alone |

Distinguish **retrying the job-creation request** (deduplicated by client key) from **retrying execution** (claims/leases, states, side effects). They are two separate boundaries to protect.

**Execution retries** require exponential backoff, jitter, max attempts, and an overall deadline per SLO; permanent failures move to FAILED/dead-letter workflows for investigation. On shutdown, workers stop claiming new work and hand off cleanly; yet hard crashes still happen, so **durable job stores and lease recovery**—not graceful shutdown—are the primary guarantee.

## 7. Java/Spring: Thin Controller, Transactional Service

Example uses **Spring Boot 3 / Java 17**. The API/controller is conceptually complete, while storage, auth, and worker interfaces must be implemented; the PostgreSQL SQL in Section 4 underpins the repository.

### 7.1. Creating Jobs and Querying Status

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.net.URI;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record ExportRequest(
        @NotNull LocalDate from,
        @NotNull LocalDate to,
        @NotBlank @Pattern(regexp = "csv|json") String format) {}

record Submission(UUID jobId, String status, boolean created) {}
record JobView(UUID jobId, String status, String resultUri) {}

interface TenantResolver {
    UUID tenantId(Authentication authentication);
}

interface JobQueries {
    // Always filter by tenant and current principal's read permission.
    JobView findVisible(UUID tenantId, UUID jobId);
}

@RestController
@RequestMapping("/v1")
class AsyncJobController {
    private final ExportSubmissionService submissions;
    private final TenantResolver tenants;
    private final JobQueries queries;

    AsyncJobController(ExportSubmissionService submissions,
            TenantResolver tenants, JobQueries queries) {
        this.submissions = submissions;
        this.tenants = tenants;
        this.queries = queries;
    }

    @PostMapping("/report-exports")
    ResponseEntity<JobView> create(
            @Valid @RequestBody ExportRequest request,
            @RequestHeader(value = "Idempotency-Key", required = false)
                String key,
            Authentication authentication) {

        if (key == null || key.isBlank() || key.length() > 128) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Valid Idempotency-Key required");
        }
        UUID tenant = tenants.tenantId(authentication);
        Submission s = submissions.submit(tenant, key, request);
        URI location = URI.create("/v1/jobs/" + s.jobId());
        boolean active = switch (s.status()) {
            case "QUEUED", "RUNNING", "RETRY_WAIT" -> true;
            default -> false;
        };
        return ResponseEntity
                .status(active ? HttpStatus.ACCEPTED : HttpStatus.OK)
                .location(location)
                .cacheControl(CacheControl.noStore())
                .body(new JobView(s.jobId(), s.status(), null));
    }

    @GetMapping("/jobs/{jobId}")
    ResponseEntity<JobView> status(
            @PathVariable UUID jobId, Authentication authentication) {
        UUID tenant = tenants.tenantId(authentication);
        JobView view = queries.findVisible(tenant, jobId);
        if (view == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
~~~

In real applications, **@Valid** does not replace checking **from ≤ to**, date-range span limits, export permissions, and quotas. The example also omits Problem Details controller advice and returning `resultUri` on POST if the job already completed; GET supplies the current state/result. **Idempotency-Key** needs charset/length validation per contract before persisting.

### 7.2. Acceptance Transaction Sharing a Single Job

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Optional;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

record StoredJob(UUID jobId, String requestHash, String status) {}

interface DurableJobStore {
    // Use INSERT ... ON CONFLICT DO NOTHING RETURNING job_id.
    Optional<StoredJob> tryCreate(
            UUID tenant, String operation, String key,
            String requestHash, ExportRequest payload);

    // SELECT by tenant + operation + key once conflict is resolved.
    StoredJob findByKey(UUID tenant, String operation, String key);

    // Write outbox in the SAME transaction as the new job.
    void insertOutbox(UUID eventId, UUID jobId, String eventType);
}

@Service
class ExportSubmissionService {
    private static final String OPERATION = "CREATE_REPORT_EXPORT";
    private final DurableJobStore store;

    ExportSubmissionService(DurableJobStore store) {
        this.store = store;
    }

    @Transactional
    public Submission submit(UUID tenant, String key, ExportRequest req) {
        if (req.from().isAfter(req.to())) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid date range");
        }
        String normalizedFormat = req.format().toLowerCase(Locale.ROOT);
        String canonical = req.from() + "|" + req.to()
                + "|" + normalizedFormat;
        String hash = sha256(canonical);

        Optional<StoredJob> inserted = store.tryCreate(
                tenant, OPERATION, key, hash,
                new ExportRequest(req.from(), req.to(), normalizedFormat));

        if (inserted.isPresent()) {
            StoredJob job = inserted.get();
            store.insertOutbox(
                    UUID.randomUUID(), job.jobId(), "JOB_SUBMITTED");
            return new Submission(job.jobId(), job.status(), true);
        }

        StoredJob existing = store.findByKey(tenant, OPERATION, key);
        if (!existing.requestHash().equals(hash)) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Idempotency key reused");
        }
        return new Submission(
                existing.jobId(), existing.status(), false);
    }

    private static String sha256(String input) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(input.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
~~~

**Crucial point:** the transaction on `submit` completes/commits when the Spring-proxied service call returns to the controller; only afterward does the controller construct the **202** response. Never call a `@Transactional` method via **self-invocation** expecting the proxy to open a transaction. The repository must actually enforce the unique constraint, SELECT within tenant scope, and write the outbox in the same datasource/transaction.

Simple canonical strings only work for three validated fields; complex JSON requires versioned canonicalization covering every parameter. The repository must handle races with bounded query retries, **never creating a second job**.

### 7.3. Do Not Use @Async as a Job Store

**@Async**, executors, and CompletableFuture only run work inside the process; they **do not persist jobs, leases, or deduplication**. Use them only after a durable commit, and still maintain a recovery scanner for restarts.

## 8. Security, Authorization, and Resource Limits

Report-export jobs can hold financial data or tenant records. Protect **submission** and **status/results** with these boundaries:

- **Tenant/owner from authentication:** unique key scope, job queries, and result download permissions must come from a trusted principal. Job IDs and Idempotency-Keys are not authorization secrets.
- **No existence leaks:** GET on another tenant's job returns 404 or 403 consistently per policy. Do not let clients infer existence from response timing or duplicate-key errors.
- **Cache-Control: no-store:** appropriate for private status/result responses; file download URLs require permissions, expiration limits, and secure storage.
- **Abuse limits:** cap concurrent active jobs per user/tenant, POST rate limits, request sizes, date-range spans, execution durations, file sizes, and polling counts.
- **Payloads and artifacts:** encrypt at rest where required, enforce explicit retention, and keep sensitive filters and signed download URLs out of logs. For webhooks/callbacks, prevent SSRF and authenticate destinations.
- **Permissions are not eternal:** if a user loses access before downloading the result, the download endpoint must re-check authorization rather than relying on permissions held at job creation.

**Idempotency does not replace authorization**. One user must never view another user's job merely by knowing the same key; key-hit responses must be filtered by authenticated scope before exposing metadata.

## 9. Testing Behavior Under Real Faults

| Test | How to run | PASS criteria |
|---|---|---|
| Retry POST | Send 10 requests with same key/payload | One job ID, one job row, no duplicate artifacts |
| Race | Send 20 concurrent POSTs with same key | Unique constraint lets only one INSERT win |
| Key with different payload | Retry with a different date range | 409, old job unchanged |
| Commit then lost response | Proxy drops response after commit | Retry returns same job, none created |
| API restart | Restart right after 202 | GET retrieves job from DB |
| Broker outage | Commit job while broker is down | Outbox/scanner recovers processing |
| Worker dies after claim | Kill worker while RUNNING | Lease expires, another worker reclaims |
| Stale worker finishes late | Let A's lease expire, B claim, then A finalize | A's fenced update fails |
| External side effect | PSP/ERP succeeds but ACK lost | Reconciled, no duplicate transaction |
| Cross-tenant | Tenant B guesses A's key/job ID | Cannot read status, payload, or artifact |
| Retry limit | Dependency fails continuously | RETRY_WAIT/backoff then investigable FAILED |

In Spring integration tests, **MockMvc** can verify 202/Location/409/GET, yet controller-only tests **do not prove** durable commits or recovery. You need real PostgreSQL or an equivalent engine, **post-commit** fault injection, and assertions on actual rows/results. Never simulate a “lost response” by throwing an exception before INSERT.

## 10. Design Exercise

A system receives **POST /v1/invoice-exports** requests from 500 customers. Each job takes 2–5 minutes, workers may die mid-run, and results are PDFs in object storage. Customers retry on 504 and may re-download a day later. Some customers use two tabs submitting the same key.

**Tasks:** (1) Write the 202 and GET status responses; (2) choose scope/key/fingerprint/retention; (3) propose unique constraints and transactional outbox; (4) describe claim leases, heartbeats, fencing, and restart scanners; (5) design artifact naming, download authorization, and quotas; (6) pick at least six tests from Section 9.

**Hints:** scope includes tenant + export type + key; fingerprint includes filters, dates, format, and schema version. Commit job/outbox before 202. Workers write files under an **object key stable per jobId**, verify checksums, and finalize with a lease token; re-uploading does not yield two independent artifacts. Tenants download only via an authorized endpoint or short-lived signed URLs. Retain keys at least across the published retry window and define verifiable job/artifact retention policies. If storage times out after upload, check whether the object exists before uploading again.

## 11. Checklist and References

- [ ] 202 is emitted only after durable commit; GET job has explicit states and permissions.
- [ ] Unique constraint prevents races; same key with different payload is rejected.
- [ ] Job and outbox share a transaction; broker events can be replayed safely.
- [ ] Workers have leases, heartbeats, fencing, retry budgets, and restart scanners.
- [ ] External side effects have operation IDs, deduplication, or reconciliation.
- [ ] Quotas, TTL/retention, no-store, tenant isolation, and artifact download permissions exist.
- [ ] Tests cover post-commit timeouts, restarts, concurrency, and crashes mid-external-call.

References: **RFC 9110 HTTP Semantics** (202 and method semantics), https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **PostgreSQL INSERT/ON CONFLICT**, https://www.postgresql.org/docs/current/sql-insert.html; **PostgreSQL SELECT / SKIP LOCKED**, https://www.postgresql.org/docs/current/sql-select.html; **Spring Transaction Management**, https://docs.spring.io/spring-framework/reference/data-access/transaction.html.

**Conclusion:** POST deduplication is a **guarantee at the acceptance boundary**, while restart recovery is a **guarantee at the execution boundary**. Persist operation locks durably, commit job/outbox before 202, use worker leases/fencing, and reconcile side effects. Then retries may produce multiple attempts yet still converge on **one traceable job**, neither dropping accepted work nor duplicating business outcomes.
