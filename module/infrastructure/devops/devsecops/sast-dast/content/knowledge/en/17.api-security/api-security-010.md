# Testing Uploads, Asynchronous Processing, and Job States

## 1. Why Is an Upload More Than One HTTP Request?

A file-upload API may return `202 Accepted` almost immediately while real processing continues in the background: the service stores a temporary file, enqueues a job, a worker verifies content types, scans for malware, extracts or parses documents, produces output data, and only then makes results accessible to users. During that window, the system can fail, retry, cancel jobs, see permission changes, or process the same file twice.

Accordingly, **an HTTP upload succeeding** does not prove the file is safe, the job completed, the output belongs to the right user, or the final state is consistent. A DAST report observing only initial requests/responses rarely sees queues, object storage, workers, or database states.

The lesson **“Testing Uploads, Asynchronous Processing, and Job States”** belongs to the **API Security** chapter of the `DEVSECOPS_SAST_DAST` module. It helps combine **SAST** via Semgrep/CodeQL to audit source-code data paths, **DAST** via OWASP ZAP to test live applications, and API/integration tests to verify asynchronous tasks, authorization, and postconditions. The goal is detecting real risks, separating false alerts, and building reliable CI/CD checks.

### After this lesson, you can

1. Analyze trust boundaries across multipart uploads, direct-to-object-storage uploads, and background processing stages.
2. Design controls for file sizes, filenames, content types, quarantined storage, scanning, and result publication.
3. Interpret job state machines `STAGED → QUEUED → SCANNING → PROCESSING → COMPLETED/FAILED` and spot illegal transitions.
4. Test permissions by **owner, tenant, action type, and state**, not solely at the upload intake endpoint.
5. Verify retries, idempotency, cancellations, timeouts, and concurrency races across queues/workers.
6. Write Java/Spring tests, build API/DAST matrices, and triage findings from Semgrep, CodeQL, and ZAP.
7. Integrate upload and async-workflow tests into CI/CD backed by evidence, without treating alert counts or HTTP `202` as security certification.

## 2. System Model: From Client to Final Output

Consider a learning platform where students submit assignment files and a worker validates formats before sharing with instructors:

```mermaid
flowchart TD
    U["Authenticated student / client"] --> A["POST /api/uploads\nmultipart or upload init"]
    A --> V["Check authz,\nquotas, request limits"]
    V --> Q["Private isolated storage\nquarantine / staging"]
    Q --> M["Metadata + job state\nDB and outbox"]
    M --> B["Queue / event broker"]
    B --> W["Worker checks content type,\nscanner, sandboxed parser"]
    W --> D{"Inspection verdict?"}
    D -->|"Valid"| R["Private results store\nAVAILABLE per policy"]
    D -->|"Rejected"| E["REJECTED / unpublished"]
    D -->|"Technical error"| F["FAILED / controlled retry"]
    U --> S["GET /api/uploads/{id}\nread status if owner"]
    S --> M
    U --> G["GET /api/files/{id}\ndownload when authorized"]
    G --> R
```

**Trust boundaries** do not stop at HTTPS. Components to examine include:

| Component | Untrusted inputs entering | Primary risks | Core controls |
| --- | --- | --- | --- |
| Client and API gateway | Credentials, headers, sizes, multipart bodies | Identity spoofing, quota bypass, huge payloads | Authn, rate limits, byte caps, timeouts |
| Controller | Filenames, client-declared MIME types, resource IDs | Trusting metadata, wrong owner/tenant binding | DTOs/schemas, trusted identity sources |
| Temporary file store | File bytes, object paths | Unsafe files served early, overwrites | Random keys, private storage, quarantine |
| Queue and outbox | Job IDs, object keys, metadata | Duplicate jobs, lost jobs, forged events | Producer authz, schemas, idempotency |
| Worker | Untrusted files, archives, docs/media | Parser bugs, resource exhaustion, type confusion | Sandboxing, CPU/RAM/time caps, validation, scanning |
| State DB | Owner, tenant, state, version | Spoofed states, races, cross-tenant leaks | Atomic transitions, scoped queries, audits |
| Status/download API | Job IDs, file IDs, sessions | BOLA/IDOR, reading unapproved files | Per-access authorization, terminal state gates |
| Callbacks/webhooks | URLs, event IDs, signatures | SSRF, replay, lost source verification | Host allowlists, signatures, replay windows, egress policies |

Not every system uses all these components. A small synchronous upload API has a simpler threat model; even then, **file written** and **file published as safe** remain two distinct events.

## 3. Inventorying Upload Modes Before Testing

### 3.1. Multipart Upload Through the Application

```http
POST /api/uploads HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="file"; filename="exercise.pdf"
Content-Type: application/pdf

<bytes-of-harmless-test-pdf>
--example-boundary--
```

Here `filename` and `Content-Type` on multipart parts are **client-supplied metadata**, not proof the bytes are genuinely a PDF. Backends may read `MultipartFile.getOriginalFilename()` and `getContentType()` for metadata, yet must never trust them when choosing storage paths or permitting processing.

### 3.2. Direct Upload to Object Storage

Another model:

1. Client calls `POST /api/uploads/init` to request an **upload session** after authentication and permission/quota checks.
2. API returns time-limited upload credentials, such as a pre-signed PUT URL or POST policy targeting object storage.
3. Client uploads bytes straight to storage **bypassing the application server**.
4. Client calls `POST /api/uploads/{id}/complete` or the backend receives an object event.
5. Backend **inspects the actual object** before enqueuing a job and eventually publishing.

Bypassing the controller saves app server load, yet means `spring.servlet.multipart.*` limits **do not bound bytes uploaded directly to storage**. Enforce storage policies, post-upload size/hash/object metadata verification, and never issue client-chosen object keys outside permitted namespaces.

### 3.3. Multipart, Resumable, Chunked, and URL Import

| Mode | Characteristics | Extra checks needed |
| --- | --- | --- |
| Multipart via app | One request carries files and fields | Multipart parser, sizes, duplicate fields, timeouts, temp cleanup |
| Direct-to-storage | Client uses time-limited URL/credentials | TTL, object scope, finalize checks, pre-publish scan, read access |
| Resumable/chunked | Parts uploaded across requests, possibly out of order | Offsets, part IDs, total size, chunk mismatches, single completion |
| Multi-file upload | Single request carries a list of files | Max file count/total bytes, per-file errors, business atomicity |
| Remote URL import | Server fetches files from user-supplied URLs | SSRF/egress/redirects/DNS rebinding; prefer disabling if unneeded |
| Webhook-triggered job | External party signals object arrival | Signature verification, event ownership, anti-replay/spoofing |

**Never probe SSRF or scan internal hosts of unauthorized systems.** To verify URL import controls, point to a team-controlled mock server and test egress/redirect policies inside isolated environments.

## 4. Upload Risks Step by Step

### 4.1. Filenames and Storage Paths

Original filenames can include directory separators, control characters, confusing Unicode, double extensions, or OS-specific paths. Treat all of these as **untrusted data**, even from logged-in clients.

**Illustrative anti-pattern (do not deploy):**

```java
Path target = Paths.get(uploadDirectory,
                        file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

Using client filenames inside storage paths risks **path traversal**, overwrites, collisions, and normalization bugs. Naively stripping `../` with simple string replacement is unsafe across operating systems and encodings.

**Preferred approach:**

```java
String objectKey = "quarantine/" + UUID.randomUUID();
// PrivateObjectStore writes bytes into an isolated quarantine zone.
privateStore.put(objectKey, file.getInputStream(), file.getSize());

// Original filename serves solely as display metadata after proper handling.
String displayName = normalizeDisplayName(file.getOriginalFilename());
```

This snippet assumes project-implemented `privateStore`, `normalizeDisplayName`, and stream size bounds. Normalized display names **must never serve as security keys or storage paths**. Actual keys should be server-generated, namespaced by tenant or server-assigned ID, and kept off public URLs until validated.

### 4.2. Extensions, `Content-Type`, and File Signatures

| Signal | Source | Useful for | Does not prove |
| --- | --- | --- | --- |
| `.pdf` extension | Client filename | Filtering allowed types per contract | File is genuinely a PDF |
| `Content-Type: application/pdf` | Client multipart header | Transport and UI hints | Bytes match format or are harmless |
| Magic bytes / signatures | Inspecting actual bytes | Catching obvious type mismatches | Any file matching signature is safe |
| Controlled file parser | Format-reading library | Checking structure and extracting needed data | Parser lacks bugs or is cheap to run |
| Antivirus/CDR | Format-aware specialized engines | Raising detection/disarming of risky content | 100% harmless files; negative scans still have limits |

**Defense-in-depth policy:** allowlist only needed types, cap bytes and counts, inspect MIME/signatures server-side, use safe/sandboxed parsers, scan content if required by policy, and publish **only after** all checks complete. Never treat magic-byte checks as the sole barrier.

### 4.3. Resources and Archives

Cases never to overlook:

- Files exceeding request size limits or **post-decompression** limits.
- Excessive multipart/chunk counts beyond policy.
- Archives packing many files or high compression ratios causing **archive/decompression bombs**.
- Archive entries containing traversal paths or symlinks writing outside target folders (**Zip Slip**).
- Images/documents with declared dimensions disproportionate to decoding resources.
- Hung workers, CPU/RAM-heavy parsers, or jobs lacking deadlines.

Enforce limits on **compressed size, expanded size, entry counts, nesting depth, total pixels, or page counts where appropriate**, plus worker CPU/RAM/time budgets. Test using **small, harmless, controlled fixtures**; never craft destructive bombs or push real malware onto production.

### 4.4. Post-Upload: Storage and File Serving

HTML/SVG files or active-content formats should not be served **inline under the primary authenticated origin** merely because upload succeeded. When serving downloads:

- Enforce **file-ID and owner/tenant authorization** before issuing download URLs.
- Prefer private storage; issue short-lived signed download URLs only after authorization.
- Set `Content-Disposition: attachment` when inline rendering is unneeded, escaping/encoding download filenames cleanly.
- Set `X-Content-Type-Options: nosniff` and accurate `Content-Type` to prevent dangerous browser MIME sniffing.
- For content that must render, consider isolated domains without primary session cookies plus proper sandboxing.
- Set sensitivity-appropriate cache headers; never cache private data in shared caches.
- Block downloads of objects in `QUARANTINED/STAGED/SCANNING` even if callers know the storage key.

**Upload security does not end at byte validation**: download paths, previews, exports, and retention policies belong to the exact same API surface.

## 5. State Machine: Defining Legal Job Transitions

Asynchronous upload flows typically span more states than `pending` and `done`. Example:

```mermaid
stateDiagram-v2
    [*] --> CREATED: Upload initialized
    CREATED --> RECEIVING: Receiving bytes
    RECEIVING --> STAGED: File stored in quarantine
    STAGED --> QUEUED: Outbox/event published
    QUEUED --> SCANNING: Worker claimed job
    SCANNING --> REJECTED: Failed file policy
    SCANNING --> PROCESSING: Permitted to process
    PROCESSING --> COMPLETED: Saved output, updated state
    SCANNING --> RETRY_WAIT: Transient error
    PROCESSING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> QUEUED: Retry permitted
    RETRY_WAIT --> FAILED: Retry budget exhausted
    CREATED --> EXPIRED: Upload deadline missed
    STAGED --> CANCEL_REQUESTED: User canceled
    QUEUED --> CANCEL_REQUESTED: User canceled
    PROCESSING --> CANCEL_REQUESTED: If cancellation supported
    CANCEL_REQUESTED --> CANCELED: Cancellation finalized
    COMPLETED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
    EXPIRED --> [*]
```

This is an **illustrative state machine**. Other apps merge `CREATED/RECEIVING` or name `VALIDATING` instead of `SCANNING`. What matters is **an explicit contract for every state and transition**, not exact enum names.

### 5.1. Temporary vs. Terminal States

| State | Meaning | Download result allowed? | Can transition further? |
| --- | --- | --- | --- |
| `CREATED` / `RECEIVING` | Preparing or transferring bytes | No | Yes |
| `STAGED` | Bytes in quarantine, unverified | No | Yes |
| `QUEUED` | Work pending in queue/outbox | No | Yes |
| `SCANNING` | Checking file type/policies | No | Yes |
| `PROCESSING` | Formatting, generating previews, or extracting data | No | Yes |
| `RETRY_WAIT` | Waiting for retry within budget | No | Yes |
| `CANCEL_REQUESTED` | Cancellation received, not yet settled | No per example policy | Yes |
| `COMPLETED` | Output satisfies publication rules | Yes, **if still authorized** | Terminal per contract |
| `REJECTED` | File failed policy | No | Terminal |
| `FAILED` | Unrecoverable or out-of-budget error | No | Terminal |
| `CANCELED` | Cancellation finalized | No | Terminal |
| `EXPIRED` | Upload/job deadline passed | No | Terminal |

**Key invariant:** `COMPLETED` must mean **the final artifact is saved and servable per policy**, never simply “the worker started”. Any endpoint returning file URLs before `COMPLETED` needs explicit justification (e.g., admin moderation previews) and correspondingly strict authorization.

### 5.2. Illegal State Transitions

- `REJECTED → COMPLETED` caused by a late retry event arriving out of order.
- `CANCELED → PROCESSING` because workers ignored cancellation flags.
- `FAILED → COMPLETED` from a stale job callback overwriting a terminal state.
- `COMPLETED` before output files exist or before scanner verdicts arrive.
- Two workers claiming one job and emitting duplicate artifacts/events.
- Updating job `ownerId`/`tenantId` via status update requests.

Enforce **server-side transition guards** via transactions, optimistic locking/versions, conditional updates, or equivalent infrastructure primitives. Never let clients dictate state simply by sending `status=COMPLETED`.

## 6. HTTP API Contract: `202` Does Not Mean “Processed Successfully”

### 6.1. Distinguishing HTTP Statuses from Job Statuses

| HTTP status | Appropriate situation | Never infer |
| --- | --- | --- |
| `201 Created` | Resource created with an addressable URI | All background file processing finished |
| `202 Accepted` | Request accepted for async processing | Worker will definitely succeed |
| `200 OK` | Status or result read succeeded | Job state is necessarily `COMPLETED` |
| `400 Bad Request` | Malformed multipart or metadata | All oversized requests use 400 |
| `401 Unauthorized` | Missing or invalid authentication | Object does not exist |
| `403 Forbidden` | Action not permitted | Zero side effects guaranteed if poorly ordered |
| `404 Not Found` | Absent or intentionally masked unauthorized resource | No job record exists in DB |
| `409 Conflict` | Conflicting state transition or idempotency key | Workers cannot fail later |
| `413 Content Too Large` | Request exceeds size limit | Sizes were checked at every layer |
| `415 Unsupported Media Type` | Request media type unsupported | Actual file bytes were verified |
| `422 Unprocessable Content` | Syntactically valid yet fails contract rules | Scanner rejections always return 422 upfront |
| `429 Too Many Requests` | Rate limit exceeded | Storage and worker quotas are automatically safe |
| `503 Service Unavailable` | Service temporarily down | Job definitely entered the queue |

These codes are **contract-dependent examples**, not rigid conversion rules. When an upload is accepted and later rejected by a worker, the initial HTTP `202` was valid; the final outcome appears via **job status `REJECTED`** or another explicit notification mechanism.

### 6.2. Example Job Creation

```http
POST /api/uploads HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="file"; filename="lesson-notes.pdf"
Content-Type: application/pdf

<harmless-test-file-bytes>
--example-boundary--
```

Illustrative reply:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/uploads/job-501
Retry-After: 3

{"jobId":"job-501","state":"STAGED","resultUrl":null}
```

`202` reports **acceptance**, `Location` points to the status endpoint per API design, and `Retry-After` hints when to poll; **none of these guarantee job success**. Until the backend durably stages the file and writes metadata/outbox records, it should not reply “accepted” and risk silently losing the job. Define clearly what durability guarantee the response represents.

### 6.3. Reading Status and Downloading Output

```http
GET /api/uploads/job-501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
```

While processing:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-501","state":"SCANNING","resultUrl":null}
```

Once finished:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-501","state":"COMPLETED","fileId":"file-901"}
```

The client then calls `GET /api/files/file-901` under **current permission checks**. Never expose private object keys, raw scanner logs, or full storage paths in status responses. On errors, emit stable business error codes like `UNSUPPORTED_FILE_TYPE` without exposing internal infrastructure details.

### 6.4. Bounded Polling

A well-behaved client never polls in an infinite loop:

```text
start = monotonic_clock()
attempt = 0
while elapsed(start) < client_deadline:
    response = GET /api/uploads/{jobId} with test user session
    if response says COMPLETED:
        show_result_if_authorized()
        stop
    if response says REJECTED, FAILED, CANCELED or EXPIRED:
        show_controlled_failure()
        stop
    if response is 401 or 403:
        stop_and_reauthenticate_or_report()
    sleep(exponential_backoff_with_jitter(attempt, server_hint))
    attempt += 1
show_pending_status_without_claiming_success()
```

Cap poll counts using backoff/jitter and product deadlines. `Retry-After` is a hint when supported, not a promise that work completes by that timestamp. If using SSE/WebSockets/webhooks, enforce matching permission and state checks.

## 7. Authorization from Upload to Download: One Checkpoint Is Not Enough

### 7.1. Object-Based Permission Matrix

| Action | Student A, A's job | Student A, B's job | Guest | Class Teacher |
| --- | --- | --- | --- | --- |
| Create upload | Allow if within quota/policy | N/A | Deny | Per role function |
| View job status | Allow | **Deny** | Deny | Per defined class relationship |
| Cancel job | Allow before non-cancelable point | **Deny** | Deny | Per role/workflow |
| View completed file | Allow if authorized | **Deny** | Deny | Only files belonging to assigned classes |
| View unscanned file | Deny | Deny | Deny | Dedicated moderation role only if defined |
| Change owner/tenant/status | Deny via user API | Deny | Deny | Protected admin mechanisms only |

An **unguessable job ID** does not replace authorization. Even with UUIDs, status and download endpoints must filter by **server-trusted** user/tenant/relationship context.

### 7.2. BOLA/IDOR on Status and Cancellation

Many systems check ownership during `POST /api/uploads` yet omit checks on:

- `GET /api/uploads/{jobId}`: leaks filenames, document types, progress, or outputs.
- `GET /api/files/{fileId}`: downloads another user's or tenant's file.
- `DELETE /api/uploads/{jobId}`: cancels someone else's job.
- `POST /api/uploads/{jobId}/retry`: re-triggers processing on someone else's file.
- `GET /api/uploads?state=COMPLETED`: job listing mixes cross-tenant records.
- `POST /api/uploads/{jobId}/complete`: finalizes another caller's upload session.

A/B tests must track **who owns each job**, never probing random IDs against real data. Using `404` to mask unauthorized existence is an acceptable contract choice; what matters is **zero data leaks and zero side effects**.

### 7.3. Permissions Changing While Workers Run

Suppose Student A uploads work for course `C7`, then leaves the course before the worker finishes. Decide whether **intake-time rights** or **publication/download-time rights** govern access—this is a product-owner policy decision:

- At **intake**, check permissions/quotas at creation time.
- Before **publishing** resources or forwarding to external systems, re-verify relationships/rights as required by policy.
- On **every download/status read**, enforce current object permissions per contract.
- Workers must never treat client-attached `userId` or `tenantId` payloads as authoritative; rely on backend-verified bound metadata.

No universal rule forces canceling every job on role changes, yet **permission rules and enforcement points must be explicit, evidenced, and tested**.

## 8. Direct Uploads and Presigned URLs: URLs Do Not Encode Business Rules

### 8.1. Sample Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Authenticated API
    participant O as Private object storage
    participant W as Worker
    C->>API: POST /uploads/init (metadata, quota)
    API-->>C: uploadId + scoped/time-limited URL
    C->>O: PUT object via temporary URL
    O-->>C: Upload response
    C->>API: POST /uploads/{id}/complete
    API->>O: HEAD / verify object key, size, metadata
    API-->>C: 202 Accepted + jobId
    API->>W: Outbox / queue job
    W->>O: Read quarantined object
    W->>W: Validate, scan, process
    W-->>API: Persist final state
    C->>API: GET /uploads/{id}
    API-->>C: State with authz
```

When clients upload straight to storage:

1. Issue temporary URLs/credentials only **after authn/authz/quotas**.
2. Server selects the object key, scoped to **one upload session** with a short TTL.
3. Where storage supports POST policies/`content-length-range`/checksum/content-type constraints, enforce them per contract; **never trust client filenames/MIME**.
4. At `/complete`, the backend must verify the object **exists**, matches expected size, upload/owner metadata, and constraints—never trusting client “done” claims alone.
5. Never let clients alter `ownerId`/`tenantId` in the `/complete` body.
6. Uploaded objects remain in **quarantine/private** storage, never turning public merely because storage succeeded.
7. Issue download URLs only after scanning, processing, and permission checks. Signed URLs act like bearer credentials while active; keep TTLs short, avoid logging/sharing, and plan revocation/caching appropriately.

**Crucial distinction:** a pre-signed PUT URL may sign headers or constrain actions depending on the provider, yet **does not verify file safety**, replace BOLA checks, or guarantee real content matches MIME labels.

### 8.2. Cases to Test

| Case | Test objective | Expected per policy |
| --- | --- | --- |
| Expired upload URL | Useless past TTL | Storage rejects or ignores per contract |
| Upload to a different object key | Cannot write outside namespace | Request rejected |
| User A calls `/complete` on B's upload | BOLA at finalize endpoint | Rejected; spawns no job for B |
| Call `/complete` twice | Prevents duplicate jobs/data | Idempotent or intentional `409` |
| Upload object exceeding quota | Enforces caps | Blocked and temporary data cleaned up |
| Object swapped after `/complete` | Prevents TOCTOU/stale reads | Uses object version/ETag or proper snapshot |
| Leaked signed download URL | Limits out-of-scope/window exposure | Short TTL, strict issuance authz, audit policy |

Never embed live secret URLs in CI reports; log only synthetic IDs or protected references.

## 9. Java/Spring: Placing Controls in the Right Layers

### 9.1. Controller Accepting Files and Returning Job Status

Spring MVC structural example (illustrative, not a complete application):

```java
@RestController
@RequestMapping("/api/uploads")
class UploadController {
    private final UploadService uploadService;

    UploadController(UploadService uploadService) {
        this.uploadService = uploadService;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadReceipt> create(
            @RequestPart("file") MultipartFile file,
            Authentication authentication) throws IOException {

        // Service handles: authz/quota, limits,
        // private quarantine storage, metadata + outbox.
        UploadReceipt receipt = uploadService.accept(file, authentication);

        URI statusUri = URI.create("/api/uploads/" + receipt.jobId());
        return ResponseEntity.accepted()
                .location(statusUri)
                .body(receipt);
    }

    @GetMapping("/{jobId}")
    UploadStatus status(@PathVariable UUID jobId,
                        Authentication authentication) {
        // Never query globally by ID and return immediately.
        return uploadService.getStatusForActor(jobId, authentication);
    }
}

record UploadReceipt(UUID jobId, String state) {}
record UploadStatus(UUID jobId, String state,
                    String fileId, String publicErrorCode) {}
```

**Assumptions:** Spring Security enforces authentication on the route, `Authentication` comes from a trusted security context, and the backend generates `jobId`. Status DTOs emit only approved public fields. Actual upload/quarantine/queue logic sits in `UploadService` with full error handling; incomplete code must not stand in for production systems.

### 9.2. Multipart Limit Configuration

Example configuration **for practice labs only**—tune per file types:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

Spring limits **do not replace** reverse-proxy/gateway caps, temp disk bounds, streaming quotas, per-user request caps, or worker CPU bounds. For direct-to-storage, apply matching caps in **storage policies or object verification steps**. Handle `413` errors per contract and verify temp files aren't leaked indefinitely.

### 9.3. Service Logic Along the Data Flow

```text
UploadService.accept(file, authenticatedActor):
  1. Verify actor, tenant, submission rights, deadlines/quotas.
  2. Check file count, request size + actual read bounds.
  3. Run initial extension allowlist/metadata checks;
     NEVER treat Content-Type or original filename as trustworthy.
  4. Generate uploadId and server-controlled private object key.
  5. Stream bytes to quarantine; rollback/cleanup on failure.
  6. Save metadata: actor, tenant, object version/hash if applicable,
     STAGED state, policy source, retention TTL.
  7. Persist outbox event for durable job dispatch;
     handle DB/queue sync recovery.
  8. Return 202 + jobId once designed durability guarantees hold.
```

**Never wrap long upload streams carelessly inside a single DB transaction.** Object storage and relational databases rarely share one ACID transaction; rely on staged states, outbox/saga patterns, cleanup, and controlled retries to prevent orphaned files or lost jobs.

### 9.4. Scoping Status Queries in the Repository

When policy restricts jobs to owners, repositories can query:

```java
interface UploadJobRepository extends JpaRepository<UploadJob, UUID> {
    Optional<UploadJob> findByIdAndOwnerUsernameAndTenantId(
        UUID id, String ownerUsername, UUID tenantId
    );
}
```

In the service, `ownerUsername`/`tenantId` must come from **verified authenticated principal and server-side tenant context**—never from `?tenantId=...`. For teachers viewing class submissions, implement a dedicated policy checking teacher–class membership and document state rather than skipping owner checks for all `TEACHER` roles.

### 9.5. Error Responses and Enumeration Prevention

When User A queries User B's job status, APIs may return `404` to conceal existence or `403` per contract. Ensure:

- Never leak filenames, sizes, scan verdicts, download URLs, or internal errors before checking authorization.
- Never update states, cancel, or retry B's job from A's request.
- Avoid obvious timing/response discrepancies between missing IDs and unauthorized IDs if policy mandates concealment.
- Expose stable error codes publicly; keep stack traces and private paths in access-controlled logs.

## 10. Workers: Idempotency, Retries, Dead-Letter Queues, and Transitions

### 10.1. “At Least Once” Means Reprocessing Can Happen

Many brokers guarantee **at-least-once** delivery: if a worker finishes work before acknowledging the message, the broker can redeliver the exact same job. Thus **one message does not equal one execution**.

Defective example:

```text
on upload.completed:
    parse file
    insert result row (no unique key)
    publish notification
```

Receiving the same event twice yields two result rows or duplicate notifications. Enforce **idempotency** and define which effects may repeat:

```text
on upload.completed(event):
    authenticate/validate internal event source and schema
    look up job by server-issued ID and object version
    if terminal state already persisted:
        acknowledge duplicate safely
        return
    claim work with atomic state transition / lease
    scan and process private object with resource limits
    persist exactly one logical result using unique job/result key
    transition status atomically based on current version
    emit downstream event through outbox (deduplicate by event ID)
```

This is **design pseudocode**, not an exactly-once guarantee on every broker. **Idempotent outcomes** are far more practical: even if messages arrive repeatedly, final business side effects never duplicate.

### 10.2. Outbox and the Gap Between DB and Queue

If an API:

1. writes `STAGED` upload record to DB;
2. calls the broker to publish the job;
3. encounters a broker outage or app crash;

then the file is accepted yet no worker ever runs. A **transactional outbox** persists events inside the same transaction as metadata; a separate publisher forwards events to the broker with retries. This prevents lost work, yet still requires handling **duplicate events**, errors, and temporary file cleanup.

Conversely, publishing events before DB metadata commits lets workers arrive early and miss the job record. Test failure/race orderings in integration environments rather than only happy paths.

### 10.3. Retries Require Error Classification

| Error | Example class | Proper handling |
| --- | --- | --- |
| Scanner service temporarily unreachable | Transient | Retry with backoff, budget, and monitoring |
| Brief object storage timeout | Transient if verifiable | Retry with idempotency and deadlines |
| File outside allowlist | Permanent policy rejection | `REJECTED`; never retry indefinitely |
| Corrupt/invalid file bytes | Permanent invalid content | `REJECTED` or `FAILED` per contract |
| Parser crashes on input or hits CPU/RAM cap | Permanent/needs investigation | Quarantine, cap retries, alert ops |
| Job canceled by authorized actor | Cancellation | Halt retries after effective cancel |
| Object version changed post-upload | Integrity conflict | Reject version mismatch; never silently use new bytes |

**Dead-letter queues (DLQ)** retain unprocessable events past retry budgets for investigation. Protect DLQ metadata/tokens with retention policies; **never auto-publish files** when jobs land in a DLQ.

### 10.4. Preventing Races When Two Workers Claim the Same Job

Gate transitions conditionally:

```sql
-- Illustrative conditional update / compare-and-set:
UPDATE upload_jobs
SET state = 'PROCESSING',
    version = version + 1
WHERE id = :job_id
  AND state = 'SCANNING'
  AND version = :expected_version;
```

Workers continue only when **the updated row count matches expectations**; otherwise re-read state and treat as duplicate/stale per policy. Production implementations also enforce tenant scoping, lease ownership/expiry, transactions, timeouts, and safe transitions; this SQL snippet alone is incomplete.

### 10.5. Canceling In-Flight Jobs

Cancel is a **request**, not always an undo button for completed work. Handle races where `PROCESSING → COMPLETED` overlaps user cancellation:

- If cancel commits before the completion point, workers must observe it and stop/withhold publishing per policy.
- If the job already completed before cancel, the API can reject with `409` or return the existing terminal state.
- While only `CANCEL_REQUESTED`, never report `CANCELED` until workers confirm.
- If output files were already exported downstream, implement explicit compensation/revocation instead of promising “cancel erases everything”.

Pick a clear **linearization point** for completion vs. cancellation and enforce atomic transitions. Never allow stale retries to overwrite terminal states.

## 11. Upload Test Matrix: Valid Data and Boundaries

Cases below target isolated staging with **team-owned test accounts and sample files**. Pull limits from the real API contract; illustrative bounds are not mandatory thresholds.

| ID | Scenario | Expected | Required evidence |
| --- | --- | --- | --- |
| **`UP-01`** | Valid sample PDF within quota | `202`/`STAGED` per contract, then job runs | Receipt, status, post-scan outcome |
| **`UP-02`** | Missing `file` field | `400`, no job/file created | Response, DB/object store unchanged |
| **`UP-03`** | Empty file when contract requires content | Rejected, temp file cleaned | No published job |
| **`UP-04`** | File just below size cap | Accepted if valid | Verify bytes and metadata |
| **`UP-05`** | File over request size cap | `413` or contract error, no orphans | Storage/quota/temp cleanup |
| **`UP-06`** | Extension outside allowlist | Rejected per policy | No risky processing enqueued |
| **`UP-07`** | PDF extension with harmless text bytes | Type mismatch caught per policy | Quarantine, grounded `REJECTED`/`FAILED` |
| **`UP-08`** | Client MIME mismatches bytes/extension | Client MIME ignored | Matches actual validator behavior |
| **`UP-09`** | Filename with path separators/traversal | Writes stay inside server-chosen key | Real storage key, zero overwrites |
| **`UP-10`** | Two users upload identical filenames | No object key collision | Two separate jobs/objects |
| **`UP-11`** | Unicode and long display filenames | Safe handling, intact paths | Display name, `Content-Disposition` |
| **`UP-12`** | Too many files in one request | Rejected before heavy resources | Request quota, cleanup |
| **`UP-13`** | Small fixture archive with nested entries | Entry/depth/size limits enforced | Safe worker logs, outcome |
| **`UP-14`** | Concurrent uploads exceeding test user quota | Race cannot exceed quota | Atomic counter/reservation |
| **`UP-15`** | Identical upload retried after timeout | No out-of-policy duplicate effects | Job ID, idempotency outcome |
| **`UP-16`** | File uploaded while scanner still running | Download denied | Authz + state gate |
| **`UP-17`** | File in `REJECTED` state | Never treated as ready | Status and zero signed download |
| **`UP-18`** | Valid file belonging to User B | User A cannot view B's file/job | BOLA tests |

### 11.1. Ensure Negative Cases Introduce Zero Risk

You do not need real malware to verify rejection paths. Use **benign sample PDFs**, plain text renamed `.pdf`, filenames with harmless special characters, and mocked scanners returning `REJECTED` in tests. When testing real scanning engines, use **harmless vendor/security-approved test signatures** in isolated environments; never distribute live dangerous payloads.

### 11.2. Rejected Responses Do Not Guarantee Zero Side Effects

An `UP-05` upload might return `413` while leaving temp files on disk/object storage. An `UP-06` upload might return `415` after enqueueing a job. During tests, check **new object counts, metadata rows, outbox entries, quota reservations, and cleanup**. Right status codes with dirty postconditions remain bugs to fix.

## 12. Asynchronous, State, and Authorization Test Matrix

| ID | Precondition | Action | Expected / invariant |
| --- | --- | --- | --- |
| **`JOB-01`** | `STAGED` file and valid outbox | Publisher emits event | Job enters `QUEUED` without loss |
| **`JOB-02`** | `QUEUED` job | Worker starts | Moves to `SCANNING`, unpublished |
| **`JOB-03`** | Scanner verdict passes | Worker processes | `PROCESSING → COMPLETED` after durable artifact |
| **`JOB-04`** | Scanner verdict rejects | Worker processes | `REJECTED`, zero download URLs |
| **`JOB-05`** | Scanner briefly unavailable | Worker retries | Backoff, limits, zero duplicate side effects |
| **`JOB-06`** | Retry budget exhausted | Worker finishes | `FAILED`/DLQ, no infinite loop |
| **`JOB-07`** | Duplicate event ID delivered | Worker handles duplicate | One logical outcome and notifications per policy |
| **`JOB-08`** | Two workers see same job | Concurrent claim | Single valid transition |
| **`JOB-09`** | User A owns job A | GET status A | Accurate state, zero private paths |
| **`JOB-10`** | User A knows job B ID | GET status B | Denied per policy, zero metadata leaks |
| **`JOB-11`** | User A knows job B ID | DELETE/cancel B | B's state unchanged |
| **`JOB-12`** | In-flight job | Owner requests cancel | Honors `CANCEL_REQUESTED` and cancel boundary |
| **`JOB-13`** | Completed job | Send cancel | Contract outcome, never resurrects/reverts wrongly |
| **`JOB-14`** | Canceled job | Stale completion event arrives | Never flips to `COMPLETED` illegally |
| **`JOB-15`** | `REJECTED`/`FAILED` job | GET download | Denied, zero signed URLs |
| **`JOB-16`** | Owner leaves tenant/class | GET status/download | Current permissions enforced per policy |
| **`JOB-17`** | Client sends `state=COMPLETED` | Illegal PATCH/complete | Clients cannot force states |
| **`JOB-18`** | Job exceeds deadline | Timeout/watchdog | Consistent state and cleanup |
| **`JOB-19`** | Queue down after staging | Outbox recovery | No false success, zero lost jobs |
| **`JOB-20`** | Artifact saved in storage | DB update fails | File stays unpublished while DB isn't `COMPLETED` |

### 12.1. Separate “Request Ran” from “Outcome Proven”

Sending `GET /api/uploads/job-501` and receiving `200` only proves **endpoint reachability**. Proving `JOB-03` requires confirming scanner verdict, output file, DB state, download rights, and idempotency under duplicate events.

For states unreachable via normal UI, use **approved fixture/test hooks**, simulated queues, or unit/integration tests. Never upload dangerous files to production just to force error branches.

### 12.2. Measuring Flow Coverage

A test program can record:

| Level | Criteria | Example evidence |
| --- | --- | --- |
| `discovered` | Route or worker operation known | API spec/route inventory |
| `reachable` | Valid request hits endpoint under expected role | Authenticated HTTP response |
| `exercised` | Scenario ran with preconditions | Request, fixture, and run ID |
| `asserted` | Checked response **and** postconditions | Test assertions, DB/object state |
| `verified` | Concluded with evidence and reviewer/criteria | Reproducible results, sanitized artifact links |

Never count a `QUEUED` job as having tested worker security; never count non-HTTP workers as covered by ZAP spiders.

## 13. Spring MockMvc and Integration Test Examples

### 13.1. Sample File Upload

Spring Boot/Spring Security Test illustration requiring project-matching imports/fixtures:

```java
@SpringBootTest
@AutoConfigureMockMvc
class UploadSecurityTests {

    @Autowired MockMvc mockMvc;

    @Test
    @WithMockUser(username = "studentA", roles = "STUDENT")
    void acceptsHarmlessFileIntoPrivateProcessingFlow()
            throws Exception {
        MockMultipartFile file = new MockMultipartFile(
            "file", "notes.txt", "text/plain",
            "Test material only".getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart("/api/uploads")
                .file(file)
                .with(csrf()))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.jobId").exists())
            .andExpect(jsonPath("$.state").value("STAGED"));
    }
}
```

Assumes contract permits `text/plain` and Spring Security uses CSRF for cookie-based flows. For stateless bearer-token APIs, align `Authentication` and CSRF setup with your architecture. **MockMvc alone does not prove bytes landed safely in object storage or that workers processed them.** Pair with service/storage/queue and status tests.

### 13.2. Untrusted Types, Names, and Paths

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void rejectsMismatchedFileType() throws Exception {
    MockMultipartFile file = new MockMultipartFile(
        "file", "fake.pdf", "application/pdf",
        "Plain text, not a PDF".getBytes(StandardCharsets.UTF_8));

    mockMvc.perform(multipart("/api/uploads")
            .file(file).with(csrf()))
        .andExpect(status().isAccepted());

    // With async processing, a separate test must run the simulated
    // scanner and verify the job moves to REJECTED; do not expect the
    // controller to inspect full contents synchronously at HTTP intake.
}
```

**Expecting `202` depends on an “async content-checking” contract.** If the system validates file signatures synchronously before staging, expect `415`/`422` instead. What matters is **no path leads to `COMPLETED` for policy-violating files**.

### 13.3. Status Authorization

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCannotReadAnotherStudentsJob() throws Exception {
    // Fixture: jobBId belongs to studentB in the right tenant.
    mockMvc.perform(get("/api/uploads/{id}", jobBId))
        .andExpect(status().isNotFound());
}
```

`404` is a sample policy choice; `403` may apply per contract. Verify tests expose neither B's filename, owner, scan verdict, nor object key. Never hardcode out-of-scope real IDs.

### 13.4. Testing Workers with Fake Scanners and Queues

```text
Given job J owned by A, state SCANNING, object version V:
  fake scanner verdict = REJECTED
When worker.handle(event(J,V)) is invoked:
  assert state(J) == REJECTED
  assert no public artifact exists
  assert no download URL can be issued

Given worker.handle(event(J,V)) is called twice:
  assert only one logical state transition/result is persisted
  assert no duplicate notification beyond policy

Given job J is CANCELED before late event arrives:
  invoke worker.handle(late_success_event(J,V))
  assert state(J) stays CANCELED
```

Depending on brokers and frameworks, use Testcontainers, in-memory brokers, or reproducible contract suites. Mock scanners for logic tests; reserve live-scanner integration tests for isolated environments using **vendor/security-approved test fixtures**.

### 13.5. State Synchronization and Fake Clocks

Testing timeouts/retries doesn't require waiting hours. Inject a `Clock` into services and advance fake time to drive `RETRY_WAIT → FAILED` or `CREATED → EXPIRED`. Pair with concurrency checks verifying atomic transitions and leases. Single-method unit tests do not replace distributed integration tests when DBs, queues, and object stores fail independently.

## 14. DAST/ZAP: Discovering Endpoints While Checking Postconditions

### 14.1. Where ZAP Adds Value

| Activity | ZAP strength | Gaps needing complementary tests |
| --- | --- | --- |
| Spider/API import | Locates upload/status/download routes | Misses unlinked methods, roles, and worker events |
| Passive scan | Headers, cookies, MIME, response disclosure | Cannot scan quarantined files or queue states |
| Request Editor/API tests | Crafts multipart requests, swaps metadata and test IDs | Needs fixtures/oracles for authz or async verdicts |
| Authenticated contexts | Reaches session/role-gated endpoints | Misconfiguration causes all requests to hit login pages |
| Approved active scans | Certain runtime input/HTTP defects | Risks side effects, stray files/jobs, and load |
| Alert triage | Inspects observed requests/responses | Cannot observe parser, queue, scanner, or storage internals |

**Never unleash unbounded active scans** on upload endpoints. Scanners can flood real storage with files/jobs, jam queues, and impact users. Use staging, approved scope, tiny files, request caps, and post-test cleanup.

### 14.2. Safe DAST Scenario

1. Confirm target is authorized staging with matching hostnames and API versions.
2. Configure two test accounts A/B with scopes, roles, and fixtures.
3. Import OpenAPI or operation list: `POST /uploads`, `GET /uploads/{id}`, `GET /files/{id}`, plus cancel/complete if present.
4. Verify login/tokens and `GET /api/me` **actually return test identities**, without redirects.
5. Upload a **harmless** sample file; capture job ID.
6. Poll status within a timeout; verify terminal state and download access via APIs or test hooks.
7. Repeat with A accessing/canceling B's job, safely simulated bad file types, and incomplete states.
8. Record both responses and postconditions; clean up files, jobs, and artifacts afterward.
9. Expand fuzzing/active scanning only after approval of impact, thresholds, and recovery.

### 14.3. Why `202` or `200` Alone Is Insufficient

Suppose an upload returns `202`, then the worker turns `FAILED` due to missing object permissions. Recording only `202` misses the integration bug. Or suppose `GET /api/uploads/jobB` returns `200` to User A showing only `state=PROCESSING`; disclosing B's progress alone can be **metadata BOLA** if policy forbids A from knowing job B exists.

DAST requires **multi-request, multi-state journeys**. For worker defects, pure HTTP tools cannot inspect internals; add API/integration tests, sanitized traces/audits, or authorized code reviews.

## 15. SAST with Semgrep, CodeQL, and Code Review

### 15.1. Notable Sources and Sinks

| Client data | Travels through | Sensitive sink/action | Risk |
| --- | --- | --- | --- |
| `MultipartFile.getOriginalFilename()` | Controller → Service | `Paths.get`, `File`, cloud object key | Path traversal, overwrites, namespace escape |
| `MultipartFile.getContentType()` | Metadata → policy | Acceptance/publication decisions | Trusting client MIME enables type bypass |
| Job ID/file ID from path | Controller → Repository | Status/download/cancel | BOLA if missing owner/tenant |
| Client-entered import URL | Service → HTTP client | External URL fetches | SSRF/egress lacking allowlists |
| Client-supplied object key | Complete API → storage | Read/write object | Attaching objects from outside session |
| Queue events/metadata | Consumer → parser/DB | File parsing, state updates | Spoofed messages, stale events, retries, authz |
| File display name | Template/`Content-Disposition` | HTML/headers | XSS/header formatting on improper encoding |
| Sizes/part counts | Gateway → temp store/worker | Disk, memory, CPU | Resource exhaustion |

**SAST spots source-code signals**, yet cannot know live object storage policies, gateway configs, signed URL TTLs, or whether workers actually run on deployed builds. Correlate with configs and runtime.

### 15.2. Semgrep: Rule Locating Filenames Passed Into Paths

Example **narrow review rule** for Java:

```yaml
rules:
  - id: java.multipart-original-filename-in-path-review
    languages: [java]
    severity: WARNING
    message: >-
      Review whether the client-controlled original filename
      is used in a filesystem path. Prefer server-generated keys
      and a dedicated private storage area.
    metadata:
      category: security
      technology: [java, spring]
    pattern: Paths.get($BASE, $FILE.getOriginalFilename())
```

This rule detects **one specific idiom**. It cannot prove files actually escape directories, may false-positive if paths are strictly constrained elsewhere, and **misses** `new File`, `resolve`, helper methods, or object storage SDKs. Before gating, test with positive/negative fixtures, refine patterns/taint models, and verify sinks along code paths.

Example command **when learners save the rule in their own repo**:

```bash
semgrep scan --config rules/java-upload-review.yml \
  --json --output semgrep-upload-review.json .
```

`rules/java-upload-review.yml` is an illustrative path. This lesson **does not require executing tools or creating rule files** outside the documentation task.

### 15.3. CodeQL and Dataflow

CodeQL supports Java/Kotlin analysis once databases build cleanly and matching query suites run. Questions to investigate:

- Does untrusted `getOriginalFilename()` data reach file/path-writing APIs?
- Do client-controlled URLs or parameters reach internal HTTP clients?
- Does parsed file content reach HTML/responses unencoded?
- Are client-chosen IDs used in queries lacking object-level policies?
- Are risky deserializers/parsers present where supported by queries?

Still, **CodeQL cannot automatically confirm jobs ran once on brokers** or verify real object storage ACLs. Those properties require unit/integration tests, concurrency tests, config reviews, and observability.

### 15.4. Relationship Among SAST ↔ DAST ↔ Integration Tests

```mermaid
flowchart LR
    A["SAST\nsource → sink in Java/Spring"] --> T["Triage by code path\nand real permissions"]
    B["DAST / ZAP\nHTTP, authn/authz, headers"] --> T
    C["Integration tests\nDB + queue + storage + scanner"] --> T
    T --> R["Fix root cause\nand add regression tests"]
    R --> D["CI/CD gate\nexecution + coverage + findings"]
```

Never use one layer to **dismiss** another without evidence: CodeQL spotting a risky path while DAST couldn't invoke the worker does not prove SAST wrong; DAST confirming status BOLA while SAST stays silent remains a real flaw if policy is broken.

## 16. Triaging False Positives, False Negatives, and Coverage Gaps

| Scenario | Appropriate initial assessment | What to verify |
| --- | --- | --- |
| Semgrep flags `getOriginalFilename` in path, yet service uses server-generated keys and keeps filename as display label | **False positive** candidate for that rule | Actual dataflow and storage sink |
| ZAP warns about missing MIME checks solely from response headers | **Suspected/configuration issue** | Upload contract, bytes, validators, and postconditions |
| API returns `202` for harmless mislabeled PDF | Not automatically a flaw | Does the worker transition the job to `REJECTED`? |
| `REJECTED` file still has working signed download URL | **Finding needing verification** | Download rights, state, object access |
| Student A successfully views/downloads B's job against policy | **True positive if permissions proven** | Fixture owner/tenant and response |
| Workers never invoked by ZAP | **Coverage gap**, not automatic false negative | Integration tests, SAST, event audits |
| Scanner misses path traversal because rule suite lacks that check | **Not-covered** | Rule suite/scan coverage; never count as TN |
| Duplicate event creates two records only after retries | **Business/runtime defect** | Message replay tests, idempotency keys, and DB |
| ZAP sees only `302` to login on upload route | **Authentication blocked** | Contexts, sessions, endpoint reachability |
| Integration test fails because test object store is down | **Tool/environment failure** | Fix infra; make no security verdict |

**False positives** require proof the alert misrepresented risk; **false negatives** apply only to rules/methods **expected to catch that bug within executed scope**. If a flaw sits inside queues lacking worker tests, classify it first as a **coverage gap**.

### 16.1. Upload Finding Triage Workflow

1. Record build/commit, environment, endpoint, user/role, and upload mode.
2. Read the contract: file types, quotas, retention, publication path, and state machine.
3. Verify requests **reached functionality rather than login/error/timeout**.
4. Capture redacted requests/responses and sample job IDs.
5. Inspect bytes/objects in quarantine, DB/outbox states, events/workers, and postconditions.
6. For authorization issues, check owner/tenant/relationships; for file types, check scanner/validator verdicts.
7. Classify `confirmed`, `suspected`, `false_positive`, `coverage_gap`, or `fixed_and_retested` with owner.
8. After fixing, add regression tests for both **success and rejection paths**, verifying on the patched build.

Never paste raw dangerous files, credentials, live signed URLs, sensitive storage paths, or student records into public tickets.

## 17. CI/CD: Quality Gates Must Weigh Job Health and Postconditions

### 17.1. Layered Test Tiers

| Stage | Checks | Goal |
| --- | --- | --- |
| **Pull request** | SAST Semgrep/CodeQL; unit tests for filenames/paths, MIME policy, authz, transitions | Catch code and invariant bugs pre-deploy |
| **Build/integration** | DB, outbox, broker, object store, fake scanner, fake clock, retry/idempotency tests | Verify final state, consistency, and infra failures |
| **Post-staging deploy** | ZAP baseline/passive, API contracts, A/B upload/status/download tests | Verify live HTTP paths through gateways/proxies |
| **Scheduled** | Concurrency races, expiry, cancel, DLQ, and quotas; approved active scans | Catch rare yet impactful defects |
| **Post-fix** | Rerun failing cases on patched build; verify cleanup and regressions | Confirm zero out-of-policy effects remain |

### 17.2. Gates Must Separate Three Dimensions

| Axis | Question to verify | Never confuse with |
| --- | --- | --- |
| **Execution health** | Did tools/tests complete cleanly without cancels/timeouts/infra loss? | “0 alerts” means safe |
| **Coverage** | Were key file types, roles, states/transitions, and worker paths tested? | Spider saw the endpoint |
| **Security result** | Do verified findings breach policy? | Test failed because DB/storage wasn't up |

For example, if ZAP uploads cleanly yet **never awaits worker state**, mark async coverage `partial`. If worker tests skip due to a missing broker, the pipeline must not count them as passed. If a verified finding exceeds the quality gate threshold, fail security **even if every scan technically finished**.

### 17.3. Traceable Report Template

```yaml
assessment_id: "UPLOAD-SEC-STAGING-EXAMPLE-001"
service: "learning-upload-example"
environment: "staging"
build: "commit-under-test"
scope:
  approved_origin: "staging.learning.example.test"
  test_personas: ["student-A", "student-B"]
  active_scan_permitted: false
execution:
  status: "completed"
  authenticated_access: "verified"
coverage:
  upload_type_validation: "verified"
  status_bola: "verified"
  download_before_scan: "verified"
  worker_retry_idempotency: "partial"
  cancel_race: "not-tested"
example_job:
  id: "job-501"
  owner: "student-A-test"
  initial_state: "STAGED"
  final_state: "COMPLETED"
  public_result_link_in_report: false
findings:
  confirmed: 0
  suspected: 1
  unverified_outside_coverage: true
release_decision:
  status: "coverage_incomplete"
  owner: "application-security-team"
  follow_up: "complete worker retry and cancel tests"
```

This is **synthetic data**, not a real scan result. `execution=completed` in a run does not override `coverage=partial`: reports must show both axes clearly. Enforce access controls and retention policies on artifact metadata, scanner logs, sanitized traces, and test outcomes.

### 17.4. Metrics to Track

- **Upload endpoint coverage:** route–methods tested with right roles/data, beyond crawled routes.
- **File validation coverage:** allowed/rejected types, boundary sizes, multipart fields, direct uploads.
- **State transition coverage:** valid/invalid transitions covered by assertions.
- **Terminal outcome coverage:** `COMPLETED, REJECTED, FAILED, CANCELED, EXPIRED` verified through postconditions.
- **Authz coverage:** upload/status/download/cancel/complete across A/B users, tenants, and roles.
- **Reliability/security interaction:** retries, duplicates, queue outages, outbox recovery, timeouts, atomic state.
- **Artifact publication safety:** share of cases asserting download permissions and blocking unapproved files.
- **Scan health:** tool errors, auth failures, fixture failures, skipped tests.

Never pad low-risk case counts to mask unexecuted critical state/tenant scenarios. Publish **denominators, builds, environments, and scope** for every metric.

## 18. Case Study: Uploaded Submission Published Under Wrong State

### 18.1. Context

Hypothetical system for Students A/B submitting work:

- `POST /api/uploads` accepts files and returns `202`.
- Worker scans content type, converts PDFs, and updates the job.
- `GET /api/uploads/{id}` returns state; `GET /api/files/{id}` downloads output.
- Another service notifies instructors when jobs reach `COMPLETED`.

During staging tests, a `.pdf`-extension file containing harmless plain text was accepted by the API. Workers were expected to **`REJECT`** it; however, the download endpoint became ready before the scanner emitted a verdict. Meanwhile, when the broker redelivered `upload.completed`, two identical notifications fired.

### 18.2. Evidence-Backed Hypotheses

| Observation | Hypothesis | Evidence to gather next |
| --- | --- | --- |
| HTTP `202` for mislabeled file | May be normal if scanning is async | State after worker runs |
| Download URL appears during `SCANNING` | Likely **publish-before-validation** | URL access and ability to fetch real object |
| Two notifications for one job | Likely missing idempotency | Event IDs, consumer retries, outbox/notification keys |
| User A reads job B's status | Likely BOLA | Owner/tenant and sanitized responses |
| Cancel succeeds yet job reaches `COMPLETED` | Likely inconsistent race semantics | Atomic transition timeline and cancellation policy |

### 18.3. Remediation and Verification Workflow

1. Enforce `COMPLETED` only after **scanner passes, parser succeeds, artifact is durable, and DB state permits publication**.
2. All download/status endpoints verify permissions by job/file/tenant using trusted data.
3. Keep quarantine/private buckets non-public; mint signed URLs only when state and rights are valid.
4. Workers apply conditional transitions, event deduplication, and unique logical results; outbox protects notifications.
5. Add tests with **harmless text mislabeled as PDF**, fake scanner reject verdicts, duplicate events, and cancel races.
6. Run Spring/integration tests first, then staging DAST/API tests checking responses, states, and postconditions.
7. Log findings by actual root cause: publish-before-scan, duplicate notifications, and BOLA are **distinct bugs**, never lumped under “upload broken”.

## 19. Self-Assessment Questions

**Q1.** If an upload API returns `202 Accepted`, does that mean the file is safe?

**Answer:** No. `202` only confirms the request was accepted per contract; final scanner verdicts, processing, and download authorization remain required.

**Q2.** Why must `MultipartFile.getOriginalFilename()` never be used in storage paths?

**Answer:** It is client-supplied metadata that risks path traversal, overwrites, or collisions. Generate server keys, store in private/quarantine zones, and keep the original name strictly as display metadata.

**Q3.** If User A cannot guess User B's job ID, does `GET /uploads/{id}` still need authorization?

**Answer:** Yes. Unguessable IDs never substitute for object-, tenant-, and state-level access policies.

**Q4.** Why can a worker send two notifications even when the broker received “one job”?

**Answer:** Events can be redelivered under at-least-once delivery or retries; implement idempotent outcomes and deduplication by job/event.

**Q5.** If cancel and completion race, can the system always return `CANCELED`?

**Answer:** No. Define a clear linearization point for cancellation/completion and enforce atomic transitions, including cases where completion won first.

**Q6.** Why does ZAP miss workers mishandling bad files when the upload endpoint returns `202`?

**Answer:** DAST sees the HTTP surface; verifying workers requires status polling, postcondition checks, and authorized integration/observability hooks. Zero findings never proves workers were tested.

**Q7.** Is a valid file extension and MIME type enough to serve files inline?

**Answer:** No. Client metadata is untrusted; verify real contents, scanner state, download rights, and browser rendering behavior (e.g., HTML/SVG can run active content).

**Q8.** If Semgrep warns about filenames entering paths while code generates UUIDs and ignores client paths, how should you handle it?

**Answer:** Trace dataflow and actual storage sinks; it is likely a heuristic false positive for the review rule. Save evidence and tests without disabling rules broadly across the whole repo.

## 20. Checklist Before Signing Off on Upload and Async API Testing

- [ ] Scope, staging environment, hostnames, A/B accounts, and sample data approved.
- [ ] Distinguished multipart via app, direct-to-storage, resumable/chunked, webhooks, and URL imports.
- [ ] Size, file count, part count, total quota, and processing caps defined per upload path.
- [ ] Original filenames never used as storage paths/object keys; files stored in private/quarantine areas.
- [ ] Never trusted client `Content-Type` or extensions as safety proof.
- [ ] Contents verified via allowlists, signatures, parsers/scanners, and decompression bounds.
- [ ] Public access/downloads blocked before approved verdicts and states.
- [ ] Downloads/previews enforce authorization, caching, MIME, and `Content-Disposition`.
- [ ] Direct uploads enforce object scope, TTL, quotas, real object verification, and owner checks on finalize.
- [ ] State machine enforces transition guards; terminal states immune to stale event overwrites.
- [ ] API separates HTTP `202` from job status, provides status URLs, and emits errors without infra leaks.
- [ ] Polling enforces timeouts/backoff without generating unbounded load.
- [ ] BOLA tests cover create, status, download, retry, cancel, and complete across A/B users/tenants.
- [ ] Workers consume trusted events/schemas with resource caps and least-privilege storage access.
- [ ] Outbox, retries, idempotency, deduplication, DLQs, and quotas tested across failure modes.
- [ ] Cancel/complete races, timeouts, and object-version/TOCTOU risks addressed with policy and tests.
- [ ] Negative tests check DB, object store, event, and cleanup postconditions beyond HTTP status.
- [ ] MockMvc, integration tests, and DAST/ZAP used at proper layers without counting workers as HTTP-spidered.
- [ ] Semgrep/CodeQL scan right modules/sources–sinks with findings verified against code and runtime.
- [ ] Separated false positives, rule false negatives, and coverage gaps; never equated “0 alerts” with safety.
- [ ] CI/CD separates execution health, coverage, and confirmed findings; skipped tools/tests surface clearly.
- [ ] Reports tie exact build/commit, roles, sample job IDs, states, sanitized evidence, and owners.

**Key takeaway:** Uploads form **a multi-boundary workflow**, never a single `POST` request. API security invariants must hold from byte intake, quarantine storage, queue dispatch, worker processing, and state transitions through publication and download. DAST/ZAP illuminates HTTP behavior, SAST/Semgrep/CodeQL clarifies code paths, and integration tests plus postconditions prove idempotency, authorization, and async state integrity. Only by combining all of these evidence sources can CI/CD quality gates avoid mistaking an accepted upload for a securely completed task.
