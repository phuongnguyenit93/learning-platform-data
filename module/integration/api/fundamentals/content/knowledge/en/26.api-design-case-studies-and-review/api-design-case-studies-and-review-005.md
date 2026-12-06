# Designing a Long-Running Data Export Workflow with Progress and Downloadable Results

## 1. Scenario: Exporting Millions of Transactions When HTTP Cannot Wait Forever

An e-commerce platform provides an API for merchants to download order history for ERP reconciliation. One merchant has **15 million orders** to export as a CSV file by date range and status. Doing everything inside a single request:

```http
GET /v1/orders/export?from=2026-01-01&to=2026-12-01 HTTP/1.1
Authorization: Bearer <access-token>
```

forces the server to scan multiple partitions, join data, and produce a multi-gigabyte file. Reverse proxies, clients, load balancers, databases, and HTTP sockets all have **finite timeouts**. A dropped connection does not mean server-side work stopped; retries can trigger additional expensive scans.

A better design treats **export as an asynchronous job with a lifecycle**, producing a **downloadable artifact**:

```text
POST create export job  → 202 Accepted + job/operation ID
GET monitor status      → queued / running / succeeded / failed / cancelled
GET artifact metadata   → size, format, checksum, expiration
GET download endpoint   → file bytes or redirect to time-limited download URL
DELETE/cancel (if any)  → request cancellation before completion
```

Do not interpret `202 Accepted` as "file is ready." Returning `202` without a way to check status or fetch results forces consumers to guess completion times and makes error handling very difficult.

This lesson belongs to the **Comprehensive Case Studies and API Contract Review** chapter in the `INTEGRATION_API_FUNDAMENTALS` module, focusing on designing APIs as **communication contracts between systems**: request–response models, exchanged data, HTTP statuses, errors, versioning and compatibility, alongside security, reliability, performance, and integration requirements. Endpoints, identifiers, and durations here are **hypothetical learning examples**, not specs of a real service.

**Design goal:** consumers can **request a single export, know its exact status, detect failures, download the artifact under proper authorization, recover from interruptions, and verify data completeness**, even when processing outlives an HTTP connection.

## 2. Gathering Requirements Before Choosing Endpoints

A review must state **business requirements and non-functional requirements** before picking HTTP method names:

| Area | Questions to clarify | Illustrative decision |
| --- | --- | --- |
| **Export target** | Orders, invoices, or events? Which tenant? | Orders belonging to the authenticated merchant |
| **Filters** | Date range, statuses, columns, timezone? | `createdAt` in UTC instants, half-open `[from, to)` |
| **Format** | CSV, NDJSON, Parquet, ZIP? | UTF-8 CSV by default; NDJSON opt-in if supported |
| **Volume** | How many rows/bytes, p95/p99 duration? | Capped per published quota/cost policy |
| **Consistency** | Fixed snapshot, watermark, or "live" data? | Snapshot at job acceptance if storage supports it |
| **Progress** | Is exact total record count known? | Phase + counters; percentage only when denominator is reliable |
| **Security** | Who may create, view, cancel, and download? | Principal/tenant/resource-level authorization |
| **Reliability** | Client timeouts, worker crashes, storage outages? | Idempotent submit + durable job + retry/recovery |
| **Download** | Browser, server-to-server, large files, resume? | HTTPS, streaming, Range/HEAD checks if supported |
| **Retention** | How long do job metadata and files remain? | Explicit `expiresAt`/retention policy and expired state |
| **Observability** | How do users/support locate failures? | Operation ID, progress phase, stable error code |
| **Cost** | Per-tenant job limits, concurrent downloads? | Quota/rate/concurrency/storage controls |

### 2.1. Distinguishing export types

A formal financial report may require **snapshots, totals, checksums, and reconciliation**. An ad-hoc analytics export may tolerate eventual consistency, estimated counts, and no strict exactly-once record proof. Never use one vague phrase "export succeeded" for vastly different commitment levels.

### 2.2. Defining "done" before writing code

In this lesson, `succeeded` means:

1. Data extraction per scope and consistency policy has finished.
2. The file has been written and **durably finalized** in storage.
3. Authoritative artifact metadata exists (key, size, digest, format, timestamps).
4. The download mechanism is ready per policy for authorized callers.

If the database query finished yet file upload is only 80% complete, **the job is not succeeded**. If a download link later expires after completion, the job may remain succeeded while **artifact/download access** enters a separate state.

## 3. Decomposing Into Three Resources: Export Job, Progress, and Artifact

You do not always need three separate endpoints for every use case, yet the concepts must remain distinct:

| Concept | Example ID | Responsibility | Lifetime |
| --- | --- | --- | --- |
| **Export job / operation** | `exp_01J...` | Accepted intent, owner, filters, status, errors, progress | From accepted until metadata retention expires |
| **Artifact / export result** | `art_01J...` | Finalized manifest/file: format, checksum, size, row count | Exists only after finalization; expires per policy |
| **Download authorization** | Short-lived token or session bearer | Grants access to artifact bytes under defined conditions | Typically shorter than metadata/file lifetime |

**Mistake:** treating `jobId` as a secret password. IDs never replace object-level authorization. Even with unguessable IDs, the server must bind jobs and artifacts to principals, tenants, and permissions.

### 3.1. Reference architecture

```mermaid
flowchart LR
    C["Consumer / ERP / UI"] --> A["Authenticated Export API"]
    A --> DB["Job & idempotency store"]
    DB --> Q["Durable queue / outbox"]
    Q --> W["Export workers"]
    W --> R["Snapshot/query source"]
    W --> S["Private object storage"]
    W --> DB
    A --> S
    A --> C
    S --> D["Authorized download path"]
    D --> C
```

In production, the download path can be an **API stream proxy** or a **presigned URL** to controlled private object storage/CDN. The diagram never implies the export API may make buckets public or trust client-supplied target URLs.

### 3.2. Responsibility contract across layers

```text
API:
  validate input & permissions, create durable job, expose state,
  authorize and issue download access

Job store:
  durable state, idempotency binding, leases/fencing, audit timestamps

Worker:
  read scoped dataset, enforce consistency policy, serialize,
  publish progress, finalize artifact, record outcome

Object storage:
  private bytes, integrity/size, lifecycle retention

Consumer:
  keep job ID, poll/backoff, distinguish terminal states,
  download bytes, validate/checkpoint, handle expiry
```

## 4. Job Creation: Use POST with a Request Expressing Immutable Intent

Example:

```http
POST /v1/export-jobs HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: erp-closeout-2026-11

{
  "resource": "orders",
  "format": "csv",
  "filter": {
    "createdFrom": "2026-11-01T00:00:00Z",
    "createdBefore": "2026-12-01T00:00:00Z",
    "statuses": ["confirmed", "shipped"]
  },
  "columns": [
    "id", "externalOrderId", "createdAt",
    "status", "totalMinor", "currency"
  ]
}
```

### 4.1. Why POST instead of GET to create a job?

In HTTP semantics, `GET` is a **safe method** and should not spawn expensive long-running work with side effects unbeknownst to callers. `POST` fits requesting job creation; `GET` then reads job state and downloads the file.

This does not mean `GET` is resource-free; reading data still costs compute. The point is **not abusing GET to "submit" jobs** that proxies, prefetchers, or crawlers might trigger inadvertently.

### 4.2. Normalize filters per contract without changing intent

- `createdFrom` inclusive, `createdBefore` exclusive: `[from, before)`. Both bounds are **UTC instants**, avoiding ambiguous local dates.
- `statuses` accepts only allowlisted values; document what an empty list means rather than silently expanding to "all statuses."
- `columns` is an allowlist of public fields with permissions that may differ between merchant and admin; never accept SQL expressions as columns.
- For `format="csv"`, standardize encoding, delimiter, header row, quoting, line endings, and escaping.
- Never take `tenantId` from the request body as an auth source; derive dataset scope from the authenticated principal.
- Persist the request as an **immutable normalized export specification** so workers never run altered queries if defaults change later.

### 4.3. Never accept arbitrary SQL or URLs

```json
{"resource":"orders","query":"SELECT * FROM users","callbackUrl":"http://127.0.0.1"}
```

"Flexible" designs letting clients send raw SQL or arbitrary URLs create injection, SSRF, data exfiltration, and unbounded cost risks. Advanced filtering requires a parser, allowlist, cost estimator, and per-field/operation authorization.

## 5. `202 Accepted`: Job Acceptance Response, Not the Result

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/export-jobs/exp_01JABC
Retry-After: 5
Cache-Control: no-store
X-Request-ID: req-8fd

{
  "id": "exp_01JABC",
  "resource": "orders",
  "status": "queued",
  "createdAt": "2026-11-27T09:00:00Z",
  "statusUrl": "/v1/export-jobs/exp_01JABC"
}
```

**What the provider commits when returning `202`:** the request has been accepted per policy and can be tracked further. `202` is **noncommittal**: HTTP does not push a follow-up status when the job finishes. If the job lives only in RAM and vanishes on process restart, the durability commitment fails.

### 5.1. Where should `Location` point?

Here, `Location` points to the **job resource**, not a non-existent file. Not every `202` in HTTP must carry `Location` or a monitor URL; this is an **API contract choice** that must be documented. Returning `statusUrl` in the body helps SDKs, provided both match consistently.

### 5.2. Role of `Retry-After`

`Retry-After: 5` here is a **policy hint suggesting the minimum wait** before polling again; it does not promise the job finishes in 5 seconds. In other responses, `Retry-After` can be an HTTP-date; clients consuming it must parse both formats properly.

### 5.3. Could `201 Created` be used?

Some APIs return `201` when **the job resource itself is created immediately**; if the contract clearly separates job creation from export completion, that can work. However, `201` can mislead clients into assuming the business export finished. This lesson **intentionally chooses `202`** to emphasize async execution; pick statuses based on published semantics and consumer clarity.

## 6. Lifecycle Model: An Explicit State Machine, Not a Boolean `done`

Suggested state machine:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: worker claims job
    queued --> cancelling: cancel requested
    running --> cancelling: cancel requested
    running --> succeeded: artifact finalized
    running --> failed: terminal processing failure
    cancelling --> cancelled: cancellation acknowledged
    cancelling --> succeeded: completion won race
    queued --> failed: terminal admission/worker failure
    succeeded --> expired: artifact retention elapsed
    failed --> expired: metadata retention elapsed
    cancelled --> expired: metadata retention elapsed
```

This is an **illustrative state model**, not a mandatory HTTP enum. Providers may use `cancel_requested` and separate artifact expiry from job metadata expiry; what matters is defining every observable transition and guard.

### 6.1. State invariants

- `queued`: job is durably recorded, not yet extracting data.
- `running`: worker is building the artifact; temporary/unfinalized files **must never be public**.
- `cancelling`: provider received the cancel request, yet final outcome is **not guaranteed cancelled**.
- `succeeded`: artifact is finalized, has a valid manifest, and is downloadable while within retention.
- `failed`: terminal error recorded with a safe error code; no fake "success file."
- `cancelled`: business processing stopped per policy; temporary artifacts scheduled for cleanup.
- `expired`: retention access ended; no new download links may be issued.

### 6.2. Never record `succeeded` before the file is durable

A severe bug:

```text
Worker: set job.status = succeeded
Worker: start uploading file
Worker: upload crashes
Client: GET job → succeeded
Client: GET download → 404
```

The right sequence is **write temporary object → finalize/make durable → verify manifest → commit succeeded reference**, with recovery/cleanup if database and object storage cannot commit atomically together.

### 6.3. Terminal failure vs. retryable worker attempt

A worker may time out and retry; the job is not necessarily `failed` yet. The API may keep `running` with a retrying phase or return to `queued` per contract. Only when retry budgets/deadlines/policies exhaust does the job enter `failed`; clients should not observe erratic status flickering across attempts.

## 7. Progress: Clearly Defining "How Much Is Done" and Confidence Level

A common flawed design always displays "75%" even when the provider **does not know the total rows to scan**.

### 7.1. Observable phases

```text
queued
planning           (validate scope, snapshot/cost)
extracting         (query and serialize rows)
uploading          (finalize bytes in object storage)
verifying          (digest/manifest/permissions)
succeeded
```

Phases are **operational metadata**; do not force business logic to expose the exact same internal list. Consumers can show descriptive labels instead of fabricating arbitrary percentages per phase.

### 7.2. Row-based progress

```json
{
  "phase": "extracting",
  "units": "rows",
  "completed": 325000,
  "total": 1000000,
  "totalAccuracy": "estimated",
  "percent": null
}
```

Here, `total` is only an **estimate**; late-arriving rows, filter shifts, or external counts mean 325,000/1,000,000 may not accurately reflect completion. Returning `percent: null` when the denominator is unreliable is **more honest** than faking precision.

### 7.3. Byte-based progress

```json
{
  "phase": "uploading",
  "units": "bytes",
  "completed": 104857600,
  "total": 209715200,
  "totalAccuracy": "exact",
  "percent": 50
}
```

Here `percent` applies only to the **upload phase**, not the entire job. Displaying "export 50%" instead of "upload 50%" misleads users when verification or post-processing remains.

### 7.4. Progress API rules to publish

1. `completed` is non-negative; within a phase/attempt it should advance monotonically or document resets.
2. `total` may be `null` when unknown; `totalAccuracy` is `exact`, `estimated`, or `unknown`.
3. When `total` is `exact` within the same scope, `completed ≤ total`; retry attempts must separate processed rows from published rows.
4. Never sum progress across retried attempts as the artifact's final row count.
5. Any percentage must have a clear **denominator** and scope; never show 100% before finalization.
6. `lastUpdatedAt` lets clients detect stale progress, though staleness alone does not prove the job died.
7. Terminal `status` overrides `percent`: a job failing at 99% is still failed.

## 8. `GET /export-jobs/{id}`: Machine- and Human-Readable Representation

```http
GET /v1/export-jobs/exp_01JABC HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "exp_01JABC-v9"
Cache-Control: private, no-store

{
  "id": "exp_01JABC",
  "status": "running",
  "phase": "extracting",
  "createdAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:10Z",
  "updatedAt": "2026-11-27T09:02:15Z",
  "progress": {
    "units": "rows",
    "completed": 325000,
    "total": 1000000,
    "totalAccuracy": "estimated",
    "percent": null
  },
  "result": null,
  "error": null
}
```

### 8.1. `200` on monitor does not mean business success

`GET` succeeded in returning the **job representation**, even when `status: "failed"`. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "exp_01JABC",
  "status": "failed",
  "phase": "extracting",
  "completedAt": "2026-11-27T09:05:00Z",
  "progress": null,
  "result": null,
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to complete export",
    "retryable": true
  }
}
```

`error.retryable: true` here means **submitting a new export request may be reasonable**, not that retrying the old job ID will re-run it, nor that clients should retry immediately without limits. Document `retryable` as a hint subject to policy, quotas, and reconciliation.

### 8.2. Never allow clients to mutate progress

`GET` is read-only; callers must never `PATCH job.progress=100` or `status=succeeded`. Status writes belong strictly to workers/operation managers with dedicated identities. Separating the public job DTO from the DB record also keeps internal storage keys, worker leases, and tenant secrets hidden.

## 9. Polling: Intervals, Conditional GET, Backoff, and Deadlines

A consumer polling loop:

```text
POST export → 202 + id exp_01JABC
wait 5 seconds
GET export-job → queued
wait 5 seconds
GET export-job → running, progress updated
wait 10 seconds
GET export-job → succeeded
GET result/download metadata → download
```

Well-behaved clients avoid:

- Polling every 50 ms across thousands of jobs (thundering herd).
- Treating a single `503` as permanent business failure.
- Re-calling `POST` on every iteration because they failed to save the job ID.
- Polling forever with no deadline or cancellation.
- Retrying `401/403` as transient errors.
- Using `percentage === 100` instead of `status === "succeeded"`.

### 9.1. Conditional GET and ETag

If the provider supports validators/revalidation:

```http
GET /v1/export-jobs/exp_01JABC HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "exp_01JABC-v9"
```

Under HTTP conditional request semantics, when the authorized representation is unchanged, the provider may return:

```http
HTTP/1.1 304 Not Modified
ETag: "exp_01JABC-v9"
Cache-Control: private, no-store
```

**`304` carries no job body** and does not equal `status: "queued"` or `items: []`. With `Cache-Control: no-store` as shown, standard HTTP caches cannot store the representation; the application might hold prior state in memory per contract, provided it aligns with **actual caching policies**. A network-friendlier choice for authorized views is `Cache-Control: private, no-cache`, allowing storage with mandatory revalidation after privacy review. Never advertise ETag optimization if policy forbids clients from keeping useful state.

### 9.2. Polling frequency must be bounded

Combine server hints (`Retry-After` or `pollAfterSeconds` if offered), exponential backoff with jitter, max interval caps, attempt/deadline caps, and rate quotas. Handle `429` explicitly so clients never retry in lockstep.

### 9.3. Mapping job status to UX

| Job status | What UI/consumers should do |
| --- | --- |
| `queued` | Display "Queued", allow cancellation |
| `running` | Display phase and meaningful rows/bytes processed |
| `cancelling` | Display "Cancellation requested", do not promise cancelled yet |
| `succeeded` | Read manifest and start authorized download |
| `failed` | Show error and guide fixes/resubmission per error code |
| `cancelled` | Inform user no export exists; do not assume a file exists |
| `expired` | Expired; suggest creating a new job if authorized |

## 10. Result Manifest: A Downloadable File Needs Verifiable Proof

After `succeeded`:

```http
GET /v1/export-jobs/exp_01JABC HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "id": "exp_01JABC",
  "status": "succeeded",
  "phase": "complete",
  "completedAt": "2026-11-27T09:04:00Z",
  "progress": {
    "units": "rows",
    "completed": 1000000,
    "total": 1000000,
    "totalAccuracy": "exact",
    "percent": 100
  },
  "result": {
    "artifactId": "art_01JDEF",
    "format": "csv",
    "mediaType": "text/csv",
    "fileName": "orders-2026-11.csv",
    "sizeBytes": 2147483648,
    "rowCount": 1000000,
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "downloadUrl": "/v1/export-jobs/exp_01JABC/download",
    "expiresAt": "2026-12-04T09:04:00Z"
  },
  "error": null
}
```

The `sha256` above is a **64-character hex shape placeholder**, not the real digest of a 2-GB file. Production APIs must compute the digest over the exact artifact bytes or omit the field if unverified; never treat an example placeholder as proof.

### 10.1. Metadata must be unambiguous to consumers

- `artifactId` identifies a specific output, distinct from `jobId`.
- `sizeBytes` is the **finalized artifact byte length**, not an in-memory runtime estimate.
- `rowCount` counts **data records**; document whether the CSV header row is excluded (typically excluded).
- `sha256` hashes the **exact downloadable byte stream** (specify compressed vs. uncompressed if ZIP/gzip applies).
- `expiresAt` is artifact retention expiry, **distinct** from presigned URL TTL.
- `fileName` is a presentation hint only, never a storage key or authorization boundary.

### 10.2. Never promise exact source completeness without a snapshot

When source data mutates continuously, `rowCount` can be exact for the **generated artifact** without matching "all orders existing when the consumer downloads." Distinguish **records written to file** from **dataset completeness at a snapshot/watermark**.

### 10.3. A download failure does not fail the job

A `succeeded` job with a durable artifact stays succeeded if **one client** drops Wi-Fi mid-download. The consumer can retry or resume via Range. Never flip a job to `failed` over a client download drop. Conversely, if storage loses the object or detects checksum corruption, mark the artifact unavailable/corrupt per policy and alert.

## 11. Two Download Strategies: API Streaming vs. Object Storage Redirect

Large artifacts are typically served via two models:

| Model | How it works | Advantages | Costs / risks |
| --- | --- | --- | --- |
| **Authenticated API streaming** | Client calls `GET /export-jobs/{id}/download` with bearer; API authorizes and streams from storage | Same origin/auth, centralized policy, clear audits; instant per-request revocation | API proxy bears bandwidth, open connections, memory/CPU, egress |
| **Short-lived presigned URL** | API authorizes and issues/redirects to a time-limited URL on private storage/CDN | Offloads API bandwidth; storage optimizes Range/large objects | URL is a temporary bearer capability; leak risks via logs/referrers/cache/CORS; harder immediate revocation |

You can combine them: the job status exposes an **API download endpoint**, which authorizes on each call and returns `303 See Other` to a freshly signed object URL (or JSON with a fresh URL). That avoids storing long-lived signed URLs inside job manifests.

### 11.1. API streaming approach

```http
GET /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-2026-11.csv"
Content-Length: 2147483648
Accept-Ranges: bytes
Cache-Control: private, no-store
```

What follows the headers are **raw CSV bytes**, not JSON. `Content-Length` gives the exact payload size of the selected representation if known. If streaming with transfer coding or compression via content negotiation, headers must accurately reflect **the transmitted representation** and relevant `Content-Encoding`/`Vary` headers.

**Note:** `Accept-Ranges: bytes` advertises HTTP Range support. Emit it only when Range handling actually works; never copy it into mocks while letting the server always dump `200` full bytes.

### 11.2. Redirect to signed URL approach

```http
GET /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 303 See Other
Location: https://download.storage.example/exports/object-XYZ?signature=...
Cache-Control: no-store
Referrer-Policy: no-referrer
```

The URL above is **illustrative**, not live. `303` instructs clients to fetch the target with `GET`; alternatively, an endpoint can return JSON `{url,expiresAt}` when consumers prefer explicit control. HTTP does not require `303` universally.

### 11.3. Choosing by consumer

Server-to-server partners downloading 20 GiB benefit from presigned URLs + Range + digest checks. Small browser UIs often prefer same-origin API downloads aligned with session auth and fewer leaked URLs. If **instant revocation before every chunk** is required, multi-minute presigned URLs may fall short; evaluate API proxies or storage revocation controls.

## 12. Signed URLs Are Not "Harmless Public Links"

A presigned URL is a **bearer capability**: anyone holding it within its TTL and scope can download under signature policy. Security never comes from the URL looking random.

### 12.1. URL issuance rules

1. API authenticates the principal and checks read permission for that **specific job/artifact** and tenant.
2. Verify job state is downloadable, artifact is within retention, object exists, and manifest is valid.
3. Issue URLs with a **short workload-appropriate TTL**, scoped HTTP method, object key, and supported storage restrictions.
4. Never let clients specify arbitrary buckets, keys, or paths in requests.
5. Never log raw signatures/query strings; scrub telemetry, browser histories, referrers, and support tickets.
6. For long downloads, consumers can **request a fresh URL via the authenticated API** upon expiry without re-running the export job.
7. Never forward API bearer tokens to a third-party object-storage host across origins without explicit security policy.

### 12.2. Job retention and URL TTL are two separate clocks

```text
Job completed: 2026-11-27 09:04 UTC
Artifact expires: 2026-12-04 09:04 UTC  (7 days; example)
Issued presigned URL expires: 2026-11-27 09:19 UTC (15 minutes; example)
```

A URL expiring after 15 minutes **does not mean the job failed** or the file was deleted. The client authenticates again and calls the download endpoint for a fresh URL while retention holds and permissions remain valid.

### 12.3. URL signatures never replace object-level authorization at issuance

Issuing a signed URL for any `jobId` without checking tenant ownership lets attackers steal other tenants' exports. The URL is a **delivery mechanism** issued post-authorization, not a substitute for authorization. Also omit internal `storageKey` or private bucket names from public responses unless needed.

### 12.4. CORS, redirects, and credential forwarding

Browsers may need appropriate CORS rules to read bytes directly from storage/CDN. When using `fetch` with redirects, ensure the HTTP client does not leak the API `Authorization` header to untrusted hosts; a clean pattern **separates fetching the link (with API credentials) from fetching the bytes (presigned URL only)**. Never blindly send access tokens to external URLs returned in responses.

### 12.5. Issuing a URL does not guarantee resumability

A presigned URL may expire mid-transfer, or storage/CDN may handle Range differently than expected. Verify real Range support, request timeouts, byte offsets, and validators; when fetching a fresh link, clients must verify **it still points to the same immutable artifact** before stitching bytes.

## 13. HTTP Byte Downloads: HEAD, Range, ETag, and Resume

For immutable artifacts, byte-range resume can work like this:

```http
HEAD /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Length: 2147483648
ETag: "art-01JDEF-rev1"
Accept-Ranges: bytes
Cache-Control: private, no-store
```

`HEAD` retrieves headers matching `GET` without response content; implementations may omit certain computed fields in edge cases and must enforce identical authorization. Document clearly if HEAD is unsupported on the download route.

### 13.1. Downloading the remainder

Client already saved 1,048,576 bytes:

```http
GET /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=1048576-
If-Range: "art-01JDEF-rev1"
```

If the validator matches and the server supports Range, it returns:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/csv; charset=utf-8
Content-Range: bytes 1048576-2147483647/2147483648
Content-Length: 2146435072
ETag: "art-01JDEF-rev1"
Accept-Ranges: bytes
```

**`206 Partial Content` here is an HTTP byte-range response**, not "JSON page 2." If `Range` is ignored, the server may return `200` with the **entire file**; clients must never append `200` bytes onto a partial file as if it were `206`, which corrupts the file with duplicated headers.

### 13.2. Cases to verify

- `206` has accurate `Content-Range` and body matching the requested offset.
- `200` in response to `Range` means the client should restart from byte 0.
- `416 Range Not Satisfiable` when range is out of bounds for the selected representation, optionally with `Content-Range: bytes */<length>` per HTTP semantics.
- `If-Range` ensures resume happens only if the representation validator matches; otherwise the server generally returns the full representation rather than splicing mismatched files.
- `ETag` compares the selected representation; **weak ETags** are unsuitable for strong `If-Range` checks.
- A refreshed download URL must never point to a different artifact when resuming.
- Compression/content codings alter **byte offsets**; decide which representation supports resume and align `Accept-Encoding`/content negotiation.
- After download, compare `sizeBytes` and manifest digest; on mismatch, reject the file rather than importing corrupt data.

### 13.3. Immutable files make resume far safer

Never append to a public object after publishing `succeeded`. Artifacts should be immutable over their lifetime; if regeneration is required, issue a new artifact ID, ETag, and digest so consumers restart or reconcile cleanly. An object store's `ETag` is not always the file's SHA-256; never conflate them unless the storage provider guarantees it.

## 14. Security and Privacy of Exports: Higher Risk Than Single-Record GETs

A single export job aggregates **millions of sensitive records** into one file, magnifying the blast radius of authorization bugs.

### 14.1. Four authorization checkpoints

1. **On job creation:** may the caller export that resource, filter, and columns?
2. **During worker reads:** which tenant/scope/permissions bind the job, and how is cross-tenant isolation enforced?
3. **On GET status/metadata:** may the caller view file names, row counts, errors, and progress?
4. **On download or URL issuance:** is the caller currently permitted to fetch the artifact, and is it unrevoked/unexpired?

Define a policy for **mid-job permission revocation**. For instance, if a merchant account is suspended after submitting, should workers finish or abort? If signed URLs remain live, is immediate revocation required? Never leave that decision implicitly to object storage.

### 14.2. Never take tenant isolation from payload

```json
{"resource":"orders","tenantId":"other-tenant","columns":["id","email"]}
```

Servers must never let callers pick another tenant's dataset via body/query params. Derive tenant from **trusted authentication context**, require field-level permissions for PII columns, and push trusted scope into worker queries rather than running `SELECT *` and filtering later.

### 14.3. Restrict metadata leakage

`rowCount`, file names, filters, and `error.detail` leak account information. Exposing GET status to users lacking export rights can make `rowCount` a side channel. Apply object-level auth and redaction to job metadata as well as file bytes.

### 14.4. Encryption and storage hygiene

Production setups typically require HTTPS/TLS, private buckets, encryption at rest, least-privilege IAM roles, scoped object prefixes, download audits, retention cleanup, and avoiding lingering temp copies on worker disks. Never assume a presigned URL encrypts files; it only gates access via signature/policy.

### 14.5. CSV formula injection

When CSVs contain user-entered strings, values starting with `=`, `+`, `-`, or `@` may be interpreted as formulas by spreadsheet apps. CSV quoting **does not always neutralize** formula execution. Define a safe CSV export policy appropriate to consumers (e.g., escaping/prefixing per security guidance after weighing data-mutation impact), and never silently alter authoritative accounting values without documenting it.

### 14.6. ZIP archives and path traversal

For multi-file ZIP exports, entry paths must never come raw from callers like `../../secret`. Sanitize/allowlist archive paths, cap compressed/uncompressed sizes and entry counts, and defend consumers against zip-slip and zip-bombs. Never mix files from different tenants inside one ZIP.

## 15. Snapshot Consistency: A Complete File May Still Hold the Wrong Dataset

Suppose an export queries orders by `createdAt` between two timestamps. Over a 30-minute run, new orders arrive, orders cancel, statuses flip, and late events ingest. Two distinct questions arise:

- **Artifact integrity:** did the file capture all bytes/rows the worker intended to write?
- **Dataset correctness:** do those rows match **the promised point-in-time dataset**?

A file with a valid SHA-256 can still **drop orders** if the worker uses offset pagination over a mutating table.

### 15.1. Data consistency options

| Model | Meaning | Risks / costs |
| --- | --- | --- |
| **Live best-effort** | Reads live data across pages while mutating | Can duplicate/skip rows; valid only if contract permits |
| **Database snapshot / MVCC** | Holds a consistent dataset view at snapshot time | Long snapshots strain version retention, vacuum, or timeouts |
| **As-of / versioned materialization** | Queries a named snapshot or checkpoint | Requires pipeline and storage to build stable sets |
| **Watermark + immutable sequence** | Scans records/events up to a clear sequence mark | Must handle late events, corrections, and retention |
| **Change feed export** | Exports changes from checkpoint A to B, including tombstones | Suits incremental sync, not full snapshots |

### 15.2. Defining "as of" precisely

```json
{
  "snapshot": {
    "consistency": "as_of_sequence",
    "watermark": "order-event-seq-8910023",
    "capturedAt": "2026-11-27T09:00:15Z"
  }
}
```

Here the watermark may represent the **sequence committed at the source**, not every real-world event that occurred before that wall-clock time. With late-arriving data, `capturedAt` shows when the checkpoint was chosen, not that every real-world order was ingested. Document **sequence authority**, scope, deletes/tombstones, and corrections.

### 15.3. Multi-source joins

Exporting Orders + Payments may span two services outside a shared transaction. If Orders cuts at 09:00 and Payments at 09:05, recent payments may miss their orders. Never promise a "global consistent snapshot" just because each service emits timestamps; use application-level watermarks, event logs, materialized read models, or reconciliation.

## 16. Reading Large Datasets: Keysets, Checkpoints, and Bounded Memory

### 16.1. Avoid deep `OFFSET` on mutating collections

```sql
SELECT id, created_at, total_minor
FROM orders
WHERE tenant_id = :trusted_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 1000 OFFSET :offset;
```

Concurrent inserts/deletes shift offsets, causing workers to skip or repeat orders. Deep offsets also degrade query plans. Even with `ORDER BY`, offset **never provides snapshot isolation**.

### 16.2. Keyset pagination with total ordering

```sql
SELECT id, created_at, total_minor
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND created_at >= :from_inclusive
  AND created_at < :before_exclusive
  AND (
    :has_cursor = FALSE
    OR created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :batch_size;
```

This shows a **descending** keyset over `(createdAt, id)`, requiring proper indexes, filters, and authorization checks. When `status` mutates mid-run, keyset alone cannot freeze filter membership. Use snapshots/versioned sets when exact membership is required; otherwise publish best-effort limits and reconcile.

### 16.3. Long-lived snapshots are not free

Holding a database transaction open for 45 minutes swells MVCC version retention, blocks vacuum/GC, increases load, and risks timeouts. Consider materialized ID lists, snapshot replicas, partitioned read models, or dedicated export services. Costs and guarantees depend on the actual database engine.

### 16.4. Checkpoints must match durably committed bytes

```text
Checkpoint = (snapshotId, lastSortKey, committedPartIds, rowsWritten)
```

If a worker buffers 100,000 rows into a local temp file and crashes **before committing the multipart upload part**, saving `rowsWritten=100000` causes recovery to **skip** uncommitted rows. Tie checkpoints strictly to acknowledged uploaded parts and guard against duplicate chunks/rows on retry.

### 16.5. An initial count does not prove dataset completeness

`total=1,000,000` at start does not prove the worker exported one million valid records per snapshot policy. Mutating filters or late updates can diverge counts from rows. Compute final `rowCount` from actually written records; prove completeness through consistency models and reconciliation.

## 17. Idempotency on Submit: Retries Must Not Launch Two Expensive Jobs

A client can time out **after the API persisted the job** yet before receiving `202`:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Export API
    participant D as Job Store
    C->>A: POST export + Idempotency-Key K
    A->>D: Commit job exp_01JABC + fingerprint
    D-->>A: Committed
    A--xC: 202 response lost
    C->>A: Retry same key K and same logical request
    A->>D: Lookup K
    D-->>A: Existing exp_01JABC
    A-->>C: Existing job reference under contract
```

### 17.1. Scoped keys and fingerprints

```text
(tenantId, principal/scope policy, operation="create-export", key K)
  → canonicalRequestFingerprint, jobId, response semantics
```

Fingerprints canonicalize fields **per contract meaning** (e.g., `columns` order matters in CSV, whereas `statuses` order may not if representing a set). Never reorder `columns` when output layout depends on user-specified column order. Same key with a different payload must conflict; never silently launch a second job.

### 17.2. Response replay

Providers can replay `202` with the same `Location` or return `200` for the existing job per contract. Never force SDKs to guess from ad-hoc responses. Idempotency TTL may differ from artifact retention; document what happens once keys expire.

### 17.3. Different keys, identical filters

These may represent **two separate user-intended jobs**; do not merge them silently if snapshots, permissions, freshness, or billing differ. If deduplicating/caching exports by fingerprint, verify identity/tenant/authorization, scope, snapshot version, TTL, and auditing — never serve tenant A's artifact to tenant B because their filter JSON matched.

## 18. Job Store, Queue, and Transactional Outbox

A hazardous sequence:

```text
API writes job to DB → returns 202 → publishes message to queue
                          process crashes before publish
Job stays queued forever; no worker ever wakes up.
```

When the job DB and message queue cannot commit atomically together, use a **Transactional Outbox**:

```text
DB transaction:
  INSERT export_job(...)
  INSERT outbox_event(type="ExportRequested", jobId=...)
  COMMIT

Dispatcher:
  reads outbox and publishes to queue with retries
  marks dispatched per policy
```

Queues may redeliver messages if ACKs drop; workers must be idempotent and protect ownership with locks/leases/versions. Outbox solves dual-write crashes without guaranteeing end-to-end exactly-once execution on its own.

### 18.1. Illustrative job and idempotency schema

```sql
CREATE TABLE export_jobs (
  job_id             VARCHAR(80) PRIMARY KEY,
  tenant_id          VARCHAR(80) NOT NULL,
  requested_by       VARCHAR(80) NOT NULL,
  request_hash       VARCHAR(128) NOT NULL,
  request_spec       JSON NOT NULL,
  status             VARCHAR(32) NOT NULL,
  phase              VARCHAR(32),
  progress_units     VARCHAR(16),
  progress_done      BIGINT,
  progress_total     BIGINT,
  progress_accuracy  VARCHAR(16),
  artifact_id        VARCHAR(80),
  error_code         VARCHAR(120),
  version            BIGINT NOT NULL DEFAULT 0,
  created_at         TIMESTAMP NOT NULL,
  updated_at         TIMESTAMP NOT NULL,
  completed_at       TIMESTAMP,
  expires_at         TIMESTAMP
);

CREATE TABLE export_idempotency (
  tenant_id         VARCHAR(80) NOT NULL,
  operation_name    VARCHAR(80) NOT NULL,
  idempotency_key   VARCHAR(200) NOT NULL,
  request_hash      VARCHAR(128) NOT NULL,
  job_id            VARCHAR(80) NOT NULL,
  expires_at        TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
```

This is a **conceptual schema**, not portable DDL across every DB engine; it omits outbox/attempt tables, foreign keys, indexes, constraints, UTC/migration details, and retention. `JSON`/`TIMESTAMP`/locking semantics vary by database. Progress fields require monotonicity and attempt rules.

### 18.2. Atomicity of idempotency + job

Persisting the key and crashing before creating the job leaves a dangling key; persisting the job without the key lets retries spawn duplicate jobs. Use transactions/unique constraints or a recovery state machine so one logical intent always resolves to one job.

### 18.3. Reconciling stuck jobs

If a dispatcher or worker dies, queue visibility may vanish while the job stays `running`. Monitor lease expiries, heartbeats, worker attempt IDs, bounded re-queuing, and dead-letter recovery. Never leave jobs frozen until customers file tickets.

## 19. Worker Claiming, Leases, Fencing, and Artifact Finalization

Queues can redeliver messages so two workers both believe they own the job:

```text
Worker A claims version 7
Worker A stalls, lease expires
Worker B claims version 8
Worker B finishes and commits artifact B
Worker A wakes up and tries to publish artifact A
```

### 19.1. Guarding with version/lease tokens

```sql
UPDATE export_jobs
SET status = 'running',
    version = version + 1,
    updated_at = :now
WHERE job_id = :job_id
  AND status IN ('queued', 'running')
  AND version = :expected_version;
```

This is **illustrative CAS only**, lacking lease expiry, owner ID, fencing tokens, and guards on later writes. Production must prevent stale workers from updating progress, overwriting final state, or deleting/clobbering the newer worker's object. Have **each attempt write to its own object key**, linking the final artifact ID only inside the winning conditional commit.

### 19.2. Progress should track attempt or committed chunks

If worker B restarts from scratch, never keep `completed=900000` from worker A as if 900,000 rows exist in the final artifact unless durable chunks/checkpoints are actually reused. Report a retrying phase/attempt number, reset counters explicitly, or base progress on committed bytes/chunks.

### 19.3. Safe finalization order

```text
Write temporary immutable attempt object
→ complete multipart upload
→ verify size/digest/rowCount/manifest
→ conditional commit job succeeded + artifact reference
→ asynchronously clean abandoned objects
```

If upload succeeds yet the DB commit fails, **orphan objects** remain for cleanup/reconciliation; never report `succeeded` while job state stays `running`. On digest mismatch, block downloading the corrupt file even if metadata looks clean.

## 20. Cancellation: Requesting Cancellation vs. Actually Cancelling

An API may offer:

```http
POST /v1/export-jobs/exp_01JABC/cancellation HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"user_requested"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/exp_01JABC
Content-Type: application/json

{"id":"exp_01JABC","status":"cancelling"}
```

Alternatively, `DELETE /export-jobs/{id}` can represent a clearly defined action; **no universal rule** dictates POST vs. DELETE. Distinguish **cancelling a running job**, **deleting metadata**, and **revoking a succeeded artifact**.

### 20.1. Cancellation race

```text
T1: Client requests cancel
T2: Worker is finalizing artifact
T3: Commits succeeded or cancelled
```

If completion wins the race before cancel takes effect, the job may finish `succeeded` per policy. Never return `cancelled` immediately on receiving the cancel HTTP call while the worker still publishes a file. Clients must poll until a terminal state.

### 20.2. Workers must observe cancellation

Workers should check cancel state between batches and before finalization, propagate aborts safely to DB/storage, clean temporary objects, and release resources. If a query cannot cancel instantly, `cancelling` may persist within published limits with operational alerts.

### 20.3. Cancelling after completion

Once `succeeded`, return `409 EXPORT_ALREADY_COMPLETED` on cancellation, or provide a separate artifact-revocation operation. Never silently delete a shared file without proper permissions, auditing, and distinction between job outcome and download capability.

## 21. Error Contract: Request Errors vs. Job Failures vs. Download Errors

Three error classes must never be lumped into "export failed":

1. **Submit/monitor HTTP errors:** invalid requests, missing permissions, exceeded quotas, missing resources.
2. **Business job terminal failure:** `GET /export-jobs/{id}` returns `200` with `status: "failed"` and an error code.
3. **Download attempt errors:** fetching bytes can hit `401/403/404/410/416/429/503` or connection resets while the job/artifact stays `succeeded`.

### 21.1. Suggested mapping table

| Scenario | Endpoint | Suggested HTTP status | Client action |
| --- | --- | --- | --- |
| Malformed JSON | `POST /export-jobs` | `400 Bad Request` | Fix JSON |
| Unsupported format | `POST` | `422 Unprocessable Content` per contract | Choose supported format |
| Unsupported Content-Type | `POST` | `415 Unsupported Media Type` | Send valid Content-Type |
| Missing/invalid credentials | Any protected endpoint | `401 Unauthorized` | Recover auth; no infinite retry |
| Missing column/export permission | `POST` | `403 Forbidden` | Do not probe permissions via filter changes |
| Concealed cross-tenant job | `GET job` | `404` or `403` per privacy policy | Never leak job state/existence |
| Filter too broad / policy limit | `POST` | `422` or `413` per policy and meaning | Narrow scope or use supported workflow |
| Same idempotency key, diff payload | `POST` | `409 Conflict` | Start new logical intent with new key if intended |
| Job terminal, not cancellable | `POST cancellation` | `409` | Read current state |
| Rate/quota exceeded | Submit/monitor/download | `429 Too Many Requests` | Backoff per `Retry-After` if present |
| Queue/storage temporarily down | Submit or download | `503 Service Unavailable` | Retry appropriately keeping idempotency key |
| Artifact retention expired | Download | `410 Gone` if documented and verifiable | Create new export or report expired |
| Nonexistent job ID | Monitor | `404 Not Found` | Do not enumerate IDs |
| Out-of-bounds Range | Download | `416 Range Not Satisfiable` | Check size/ETag, then resume/restart |
| Job still queued/running | Download | `409 EXPORT_NOT_READY` per contract | Poll monitor; do not guess file |

`413 Content Too Large` relates primarily to request content; when rejecting a **filter whose output dataset is too large** despite a tiny HTTP body, `422` or a resource-policy code expresses the cause more clearly. Never return `413` solely for large export outputs without explaining semantics.

### 21.2. Problem Details for HTTP errors

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-22bd

{
  "type": "https://api.shop.example/problems/export-not-ready",
  "title": "Export result is not ready yet",
  "status": 409,
  "code": "EXPORT_NOT_READY",
  "jobId": "exp_01JABC"
}
```

`type`, `title`, and `status` are **RFC 9457** members; `code` and `jobId` are application-specific extensions. Never use localized `title/detail` strings as machine identifiers; branch on HTTP status plus stable `type`/`code`.

### 21.3. Job errors should aid recovery without leaking internals

```json
{
  "status": "failed",
  "error": {
    "code": "EXPORT_DATA_SOURCE_UNAVAILABLE",
    "message": "Export could not be completed",
    "retryable": true,
    "supportReference": "req-22bd"
  }
}
```

Never expose raw SQL, bucket keys, connection strings, stack traces, or failing record IDs from other tenants. `retryable` is a policy hint: clients must still factor in idempotency, quotas, backoff, consistency, and job criticality.

### 21.4. Boundary between auth and job state

Never return `"failed"` with `error: "invalid token"` inside a job body to unauthenticated callers; that is a `401` request auth failure. Conversely, when a valid job later hits a storage outage, `GET job` returns `200 + status: "failed"`; do not return `500` on every GET of a failed job.

## 22. Quotas, Admission Control, and Multi-Tenant Fairness

Exports consume database I/O, serialization CPU, worker slots, object storage, and outbound bandwidth. Systems may need limits on:

- **Concurrent jobs** per tenant and cluster-wide.
- **Job submission rate** per principal/tenant/tier.
- **Maximum filter time range**.
- **Estimated or actual rows/bytes**, query cost, and export format.
- **Max execution runtime** and per-phase deadlines.
- **Concurrent downloads**, bandwidth/connections, and egress budgets.
- **Storage footprint** of artifacts, temp parts, and failed attempts.
- **Re-creation frequency** after expiry/failure to curb abuse.

### 22.1. Reject early or queue?

| Condition | Reasonable behavior |
| --- | --- |
| Invalid or unauthorized filter | `400/422/403`, create no job |
| Hard concurrent-job quota reached | `429` or `409/422` per contract policy |
| Valid, yet workers busy | `202 queued` with queue position/ETA if grounded |
| Cannot persist job durably | `503` instead of a fake `202` |
| Running job exceeds resource policy | Retryable failure or cancellation per policy, audited |

`Retry-After` helps when the provider has a reasonable retry window; never promise quota frees up to the exact second. **Queue fairness** must stop one tenant submitting 10,000 jobs from starving smaller tenants.

### 22.2. "Estimated finish time" needs honesty

`estimatedCompletionAt` aids UIs, provided docs mark it an **estimate** that shifts under load. Never treat an ETA as an SLA unless the contract explicitly guarantees deadlines backed by capacity planning.

### 22.3. Cost authorization is separate from data authorization

A user permitted to read 100 million rows is not automatically permitted to launch 100 exports concurrently. Permission to "read orders" differs from "export bulk data", and quotas may tie to tiers/roles. Never let one `orders:read` scope bypass bulk-export caps.

## 23. Artifact Formats: CSV, NDJSON, Parquet, ZIP, and Data Contracts

Specifying `format: "csv"` alone is insufficient; consumers need exact byte and column semantics.

### 23.1. CSV

A contract can specify:

```text
Encoding: UTF-8
Header row: yes
Delimiter: comma (,)
Quote: double quote (")
Escape quote: doubled double quote ("")
Line endings: CRLF (or published LF)
Column order: exact requested columns[], post-allowlist
Null representation: empty field or defined sentinel
Money: totalMinor integer, separate currency
Time: RFC 3339 instants, published timezone/precision
Row order: sort key/tie-breaker per spec
```

For text with commas, quotes, newlines, Unicode, or spreadsheet formulas, serializers must enforce escaping and CSV-injection rules. **CSV carries no native types**: `"000017"` is easily coerced to `17` by spreadsheets; consumers must import IDs as strings, or use NDJSON/Parquet when strict typing is required.

### 23.2. NDJSON

`application/x-ndjson` represents each record as one JSON document per line:

```text
{"id":"ORD-42","totalMinor":125000,"currency":"VND"}
{"id":"ORD-43","totalMinor":250000,"currency":"VND"}
```

NDJSON suits streaming parsers, yet requires rules for malformed records, encoding/newlines, schema versions, ordering, and truncated-file detection; never assume a file whose first few lines parse is complete.

### 23.3. Parquet / ZIP

Parquet excels for columnar analytics, requiring compatible consumer runtimes/codecs and schema-evolution governance. ZIP bundles multiple files/manifests, requiring zip-slip/zip-bomb defenses and per-entry checksums. For financial reports, spreadsheet convenience never substitutes for business data accuracy.

### 23.4. Manifest as the "verification contract"

A manifest may contain:

```json
{
  "format": "csv",
  "schemaVersion": "orders-export.v1",
  "encoding": "UTF-8",
  "rowCount": 1000000,
  "fileSizeBytes": 2147483648,
  "digestAlgorithm": "sha256",
  "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "sourceConsistency": "snapshot",
  "generatedAt": "2026-11-27T09:04:00Z"
}
```

This digest only illustrates **valid hex length/syntax**, not a real file hash; production must compute digests after finalizing bytes. Only emit `sourceConsistency: "snapshot"` when genuine snapshots are enforced, never just because the field exists.

## 24. Retention: Expiry Is Part of the Contract, Not Secret Garbage Collection

An export completed today may expire in seven days. Consumers must learn this upon job creation, not when `GET download` suddenly returns `404`.

### 24.1. Distinct timestamps

```text
requestedAt  → Job created
startedAt    → Worker began attempt
completedAt  → File finalized and job succeeded
downloadLinkExpiresAt → Expiry of an issued presigned URL
artifactExpiresAt     → Expiry of stored file contents
metadataExpiresAt     → Expiry of public job/audit metadata
```

**Signed URL TTL** is short; **artifact retention** is longer; **audit logs** have their own rules. Never collapse all three into one ambiguous `expiresAt`.

### 24.2. How expiration is represented

Valid approaches:

- Keep `GET job` returning `200 + status: "expired"` during metadata retention; download returns `410 Gone`.
- Once job metadata is also purged, `GET job` returns `404` per privacy/retention policy.
- If a signed URL expires while the artifact still lives, storage returns a signature-expiry error (often `403`); the client **requests a fresh URL via the API**, not a new job.

No single HTTP status fits every expiry case; choose one consistent policy and document it in contracts and SDKs.

### 24.3. Cleanup must be monitored

Clean up artifact bytes, temporary multipart uploads, abandoned attempts, stale chunks, object indexes, and public metadata per lifecycle policy. Deleting only the DB row leaves sensitive files stranded in buckets. Deleting bytes before promised retention due to clock skew or queue lag causes consumer data loss. Reconcile database records against storage inventory.

### 24.4. User-requested deletion

An API may let users delete artifacts early, distinct from cancelling active jobs, enforcing permissions, auditing, handling live presigned URLs, and clearing CDN/storage caches. Never promise "instant deletion" if issued signed capabilities remain valid or storage lifecycles lag.

## 25. Observability: Measure Job Outcomes, Not Just HTTP 2xx

Seeing many `202`s on `POST /export-jobs` and `200`s on `GET monitor` **does not prove exports are succeeding**. Track meaningful application metrics:

| Metric | Meaning |
| --- | --- |
| `export_jobs_submitted_total` | Logical jobs accepted, excluding idempotent replays |
| `export_jobs_succeeded_total` | Jobs with finalized artifacts |
| `export_jobs_failed_total{code}` | Terminal job failures by stable error category |
| `export_job_duration_seconds` | Distribution from submitted/started to terminal, clearly defined |
| `export_queue_wait_seconds` | Time spent queued; reveals backlogs and fairness |
| `export_progress_stale_seconds` | Age since last heartbeat/progress while running |
| `export_artifact_bytes_total` | Completed output bytes; useful for cost/egress |
| `export_download_attempts_total{outcome}` | Download successes, timeouts, resumes, access denials |
| `export_idempotency_replays_total` | Submit retries cleanly mapped to existing jobs |
| `export_worker_lease_conflicts_total` | Alerts on attempt/fencing races |
| `export_orphan_artifacts_total` | Objects missing job/manifest links needing cleanup |

Never attach raw `tenantId`, `jobId`, or external IDs as unbounded-cardinality **metric labels**. Use access-controlled logs and traces for high-cardinality correlation.

### 25.1. Structured auditing

```text
timestamp=...
requestId=req-8fd
traceId=...
tenantScopeHash=...
jobId=exp_01JABC
action=export.created|export.completed|download.authorized
actorRole=merchant-analyst
result=allowed|denied|failed
policyVersion=bulk-export-v3
artifactId=art_01JDEF
```

Never log raw bearer tokens, presigned URLs, user PII, CSV rows, or secret storage keys. Apply proper retention and access controls to audits; support should look up via authorized request/job references.

### 25.2. Scoped, conditional SLOs

Internal example (not a universal benchmark): "95% of 100,000-row exports during normal hours finish within 5 minutes, provided requests stay within quota and source data is healthy." Real SLOs separate queue wait, runtime, dataset size, format, and storage dependencies — never promising the same deadline for 100,000 and 100 million rows.

### 25.3. Operational alerts

Alert on jobs queued too long, running past deadlines, excessive retries, completions missing artifacts, checksum mismatches, rising download 5xx, orphan storage growth, unauthorized download bursts, and retention cleanup failures. A green `HTTP 200` monitor never catches a broken pipeline.

## 26. Push Progress: Webhooks/SSE Supplement Polling, Never Replace Lifecycle

Integrators may not want to poll thousands of jobs. Options:

- **Polling:** simple, client-driven; needs backoff and rate limits.
- **Webhooks:** provider posts `export.succeeded`/`export.failed` to a registered URL; needs auth/signatures/retries/dedup.
- **Server-Sent Events (SSE):** streams progress over HTTP; handy for UIs, though reconnects, retention, and infra caps matter.
- **WebSockets:** useful if realtime infra exists, yet adds operational overhead; rarely needed for exports.

### 26.1. Webhook illustration

```json
{
  "eventId": "evt_exp_77",
  "eventType": "export.succeeded",
  "occurredAt": "2026-11-27T09:04:00Z",
  "jobId": "exp_01JABC",
  "artifactId": "art_01JDEF",
  "status": "succeeded"
}
```

Webhooks act as **signals**; consumers call the authorized API with `jobId` to confirm current state. Avoid embedding long-lived bearer download URLs in event payloads; keep download authorization separate.

### 26.2. Delivery semantics

Webhooks can redeliver when ACKs drop, arrive late, or arrive out of order. Consumers deduplicate by `eventId` and check job state/version. HMAC signatures must cover raw payloads, timestamps/replay windows, and key rotation; sender IP checks alone are fragile.

### 26.3. SSE reconnects

If event streams lack replay via `Last-Event-ID` or sequence markers, disconnects drop updates. **GET job status must remain the authoritative source**; push enhances UX rather than serving as the sole truth path.

## 27. Overall Endpoint Contract Summary

| Method & path | When called | Success | Errors / notes |
| --- | --- | --- | --- |
| `POST /v1/export-jobs` | Create logical export job | `202` + `Location` + job representation | `400/401/403/409/422/429/503`; Idempotency-Key |
| `GET /v1/export-jobs/{id}` | Poll status or read manifest | `200` + state/phase/progress/result/error | `401/403/404`, optional `304` under conditional policy |
| `POST /v1/export-jobs/{id}/cancellation` | Request cancellation | `202` + cancelling, or terminal status per contract | `403/404/409`, cancellation race |
| `GET /v1/export-jobs/{id}/download` | Fetch file or download URL | `200` byte stream or `303` to presigned URL | `403/404/409/410/429/503`; never return JSON for success bytes |
| `HEAD /v1/export-jobs/{id}/download` | Fetch file metadata/validator if supported | `200` headers, no body | HEAD must enforce authz; optional feature |
| `GET .../download` + `Range` | Resume file | `206` + `Content-Range` if supported/valid | `200` full file if Range ignored; `416` if unsatisfiable |

### 27.1. A separate `/result` endpoint is not mandatory

If `GET job` already carries the manifest, a separate `GET /export-jobs/{id}/result` can be redundant. Separate result resources become useful with **multiple artifacts, multiple formats, partitioned outputs, or distinct metadata policies**. Decide from product needs, not rigid URI templates.

### 27.2. Canonical URIs and link relations

`Location`, `statusUrl`, and `downloadUrl` must agree when present; if using `Link` headers (`rel="monitor"` etc.), document semantics and ensure clients never forward credentials cross-origin. `Link` relations never replace authorization.

## 28. Illustrative OpenAPI 3.1 Spec for the Export Workflow

This spec focuses on the **public contract** and a minimal set of HTTP interactions. It omits full production error envelopes, headers, and format variants; rules like tenant scoping, snapshots, cancellation races, and concurrency still require implementation and tests beyond schemas.

```yaml
openapi: 3.1.0
info:
  title: Bulk Orders Export API
  version: 1.0.0
  description: >
    Bulk export with job lifecycle, progress, and downloadable artifact.
    HTTP 202 means the job was accepted, not completed.
servers:
  - url: https://api.shop.example/v1
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ExportFilter:
      type: object
      additionalProperties: false
      required: [createdFrom, createdBefore]
      properties:
        createdFrom:
          type: string
          format: date-time
          description: Inclusive UTC instant bound.
        createdBefore:
          type: string
          format: date-time
          description: Exclusive UTC instant bound.
        statuses:
          type: array
          items:
            type: string
            enum: [confirmed, shipped, cancelled]
          uniqueItems: true
    CreateExportRequest:
      type: object
      additionalProperties: false
      required: [resource, format, filter, columns]
      properties:
        resource:
          type: string
          enum: [orders]
        format:
          type: string
          enum: [csv, ndjson]
        filter:
          $ref: "#/components/schemas/ExportFilter"
        columns:
          type: array
          minItems: 1
          maxItems: 25
          uniqueItems: true
          items:
            type: string
            enum:
              - id
              - externalOrderId
              - createdAt
              - status
              - totalMinor
              - currency
          description: >
            Column order matters in CSV. Column authorization is enforced
            by the server using trusted principal/tenant context.
    ExportProgress:
      type: object
      required: [units, completed, total, totalAccuracy, percent]
      properties:
        units:
          type: string
          enum: [rows, bytes]
        completed:
          type: integer
          minimum: 0
        total:
          type: [integer, "null"]
          minimum: 0
        totalAccuracy:
          type: string
          enum: [exact, estimated, unknown]
        percent:
          type: [number, "null"]
          minimum: 0
          maximum: 100
          description: >
            Phase-specific only. Null when no meaningful percentage.
    ExportError:
      type: object
      required: [code, message, retryable]
      properties:
        code:
          type: string
        message:
          type: string
        retryable:
          type: boolean
    ExportArtifact:
      type: object
      required:
        - artifactId
        - format
        - mediaType
        - fileName
        - sizeBytes
        - rowCount
        - sha256
        - downloadUrl
        - expiresAt
      properties:
        artifactId:
          type: string
        format:
          type: string
          enum: [csv, ndjson]
        mediaType:
          type: string
        fileName:
          type: string
        sizeBytes:
          type: integer
          minimum: 0
        rowCount:
          type: integer
          minimum: 0
        sha256:
          type: string
          pattern: "^[0-9a-f]{64}$"
          description: SHA-256 of exact downloadable representation bytes.
        downloadUrl:
          type: string
          description: Relative authorized API download endpoint.
        expiresAt:
          type: string
          format: date-time
    ExportJob:
      type: object
      required: [id, status, createdAt, progress, result, error]
      properties:
        id:
          type: string
        status:
          type: string
          enum:
            - queued
            - running
            - cancelling
            - succeeded
            - failed
            - cancelled
            - expired
        phase:
          type: [string, "null"]
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
        progress:
          oneOf:
            - $ref: "#/components/schemas/ExportProgress"
            - type: "null"
        result:
          oneOf:
            - $ref: "#/components/schemas/ExportArtifact"
            - type: "null"
        error:
          oneOf:
            - $ref: "#/components/schemas/ExportError"
            - type: "null"
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Stable application extension.
paths:
  /export-jobs:
    post:
      operationId: createExport
      summary: Submit a bulk export
      description: >
        Creation is idempotent within tenant/operation/key and TTL.
        Data scope and allowed columns are derived from authorization.
        Creation returns a durable job resource, not a file.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 200
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateExportRequest"
      responses:
        "202":
          description: Job accepted, result not yet available
          headers:
            Location:
              description: Relative job monitor URL
              schema:
                type: string
            Retry-After:
              description: Optional client polling guidance
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ExportJob"
        "400":
          description: Malformed request
        "401":
          description: Unauthenticated
        "403":
          description: Export not permitted
        "409":
          description: Idempotency-key reuse with mismatched request
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Invalid filter, unsupported format or columns
        "429":
          description: Rate or concurrent export quota exceeded
        "503":
          description: Service cannot accept a durable new job
  /export-jobs/{jobId}:
    get:
      operationId: getExportJob
      summary: Read export job status and manifest
      parameters:
        - name: jobId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Job representation including failed or cancelled
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ExportJob"
        "304":
          description: Not modified when conditional GET is supported
        "401":
          description: Unauthenticated
        "403":
          description: Job not permitted, per privacy policy
        "404":
          description: Job not found or concealed
  /export-jobs/{jobId}/cancellation:
    post:
      operationId: requestExportCancellation
      summary: Ask the worker to cancel an active export
      parameters:
        - name: jobId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Cancellation requested, outcome not yet guaranteed
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ExportJob"
        "401":
          description: Unauthenticated
        "403":
          description: Cancellation not permitted
        "404":
          description: Job not found or concealed
        "409":
          description: Job already terminal and not cancellable
  /export-jobs/{jobId}/download:
    get:
      operationId: downloadExport
      summary: Download finalized bytes or get redirect to signed URL
      description: >
        A successful 200 returns file bytes, not JSON. A 303 may redirect
        to an authorized time-limited object URL. Resume support is
        implementation-specific and must match Range/ETag semantics.
      parameters:
        - name: jobId
          in: path
          required: true
          schema:
            type: string
        - name: Range
          in: header
          required: false
          schema:
            type: string
          description: HTTP bytes range, if enabled
        - name: If-Range
          in: header
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Full file bytes
          headers:
            Content-Disposition:
              schema:
                type: string
            ETag:
              schema:
                type: string
          content:
            text/csv:
              schema:
                type: string
                format: binary
            application/x-ndjson:
              schema:
                type: string
                format: binary
        "206":
          description: Selected byte range returned
          headers:
            Content-Range:
              required: true
              schema:
                type: string
          content:
            text/csv:
              schema:
                type: string
                format: binary
            application/x-ndjson:
              schema:
                type: string
                format: binary
        "303":
          description: See Other; fetch presigned Location
          headers:
            Location:
              required: true
              schema:
                type: string
        "401":
          description: Unauthenticated
        "403":
          description: Access denied
        "404":
          description: Job/artifact not found or concealed
        "409":
          description: Export not yet ready
        "410":
          description: Artifact retention expired
        "416":
          description: Requested byte range unsatisfiable
        "429":
          description: Download request quota exceeded
        "503":
          description: Temporarily unavailable
```

### 28.1. What schemas alone cannot guarantee

OpenAPI describes statuses and fields, yet **cannot enforce** job transactions, idempotency, worker leases, snapshot reads, token authorization, presigned URL scoping, Range behavior, checksums, or retention cleanup. SDK generators also cannot infer retry, polling, cancellation, or reconciliation policies from schemas alone.

### 28.2. OpenAPI 3.1 and nullable fields

`progress`, `result`, and `error` use `oneOf` with `type: "null"` so they can be null when absent; `total` uses `type: [integer, "null"]`. Generator support varies across tool versions. When building SDKs, verify serializers/deserializers distinguish **required-but-null fields** from **omitted fields**.

### 28.3. What is omitted from the demo spec

The condensed spec omits full provider policies on Range/HEAD/polling caches, cutoff comparisons, enum extension strategies, examples/links, authorization scopes/field permissions, per-tenant quotas, CSV serialization rules, checksum content codings, and 5xx envelopes. Complete these for production alongside environment-accurate tests and SDK samples.

## 29. Provider Pseudocode: Accepting Jobs and Processing Safely

This code **illustrates the algorithm** rather than using real `jobStore`, `storage`, or `lease` APIs. Operations written as atomic/conditional **only hold those properties if the underlying implementation enforces them**.

### 29.1. Submit handler

```typescript
async function submitExport(
  rawBody: unknown,
  trustedPrincipal: AuthenticatedPrincipal,
  idempotencyKey: string
): Promise<HttpResponse> {
  // 1) Parse / validate JSON + schema / size limits at boundary.
  const request = validateCreateExportRequest(rawBody);

  // 2) Never read tenantId from the JSON body.
  const tenantId = trustedPrincipal.tenantId;
  await policies.requireBulkExportPermission(
    trustedPrincipal, request.resource, request.columns
  );
  await quotas.requireCanCreateJob(tenantId);

  // 3) Canonicalize per published semantics.
  // Column order is preserved because it affects CSV output.
  const normalized = normalizeExportRequest(request);
  const fingerprint = sha256(canonicalEncode(normalized));

  // 4) Atomic transaction: idempotency + durable job + outbox.
  const outcome = await jobStore.createOrFindByKey({
    tenantId,
    principalId: trustedPrincipal.id,
    key: idempotencyKey,
    fingerprint,
    immutableRequestSpec: normalized
  });

  if (outcome.kind === "key-conflict") {
    return problemResponse(409, "IDEMPOTENCY_KEY_REUSED");
  }

  // 5) Publishing does not depend on immediate queue success,
  // as the outbox dispatcher delivers the durable event.
  const job = outcome.job;
  return {
    status: 202, // Demo contract replays 202 with the same job.
    headers: {
      Location: "/v1/export-jobs/" + encodeURIComponent(job.id),
      "Retry-After": "5",
      "Content-Type": "application/json",
      "Cache-Control": "no-store"
    },
    body: toPublicJobDto(job)
  };
}
```

Important: define clear rules for existing jobs if authorization is revoked post-creation; idempotency lookup/creation **must never bypass authorization**. `createOrFindByKey` must evaluate key scope and fingerprint inside a critical section/transaction with unique constraints, never an unlocked find-then-insert.

### 29.2. Worker producing the artifact

```typescript
async function processExport(jobId: string) {
  const lease = await jobStore.acquireLeaseWithFencing(jobId);
  if (!lease) return; // Another worker owns it.

  // Each attempt writes to a dedicated temp object, never overwriting final artifacts.
  const upload = await storage.beginPrivateMultipartUpload({
    attemptObjectKey: lease.uniqueAttemptKey
  });

  let committedRows = 0;
  const digest = createSha256Stream();

  try {
    const spec = await jobStore.getImmutableSpec(jobId, lease);
    const source = await snapshotReader.openAuthorizedSource(spec);

    for await (const batch of source.readBatches()) {
      await jobStore.assertLeaseAndNotCancelled(jobId, lease);
      const bytes = serializeBatchSafely(batch, spec.format, spec.columns);

      // Upload enforces backpressure and durable acknowledgments.
      await upload.write(bytes);
      digest.update(bytes);
      committedRows += batch.length;

      // Progress is an observation, not a final outcome.
      await jobStore.publishProgressIfLeaseCurrent(jobId, lease, {
        phase: "extracting",
        completed: committedRows,
        units: "rows"
      });
    }

    await jobStore.assertLeaseAndNotCancelled(jobId, lease);
    const object = await upload.completeAndVerify();
    const manifest = {
      objectKey: object.privateKey,
      sizeBytes: object.sizeBytes,
      sha256: digest.finalizeHex(),
      rowCount: committedRows,
      snapshot: source.snapshotDescriptor
    };

    // Conditional commit: only current owner can mark success.
    const committed = await jobStore.commitSuccessIfLeaseCurrent(
      jobId, lease, manifest
    );
    if (!committed) {
      // Artifact is an orphan candidate, scheduled for cleanup.
      await cleanupQueue.schedule(object.privateKey);
    }
  } catch (err) {
    await upload.abortIfIncomplete();
    await jobStore.recordAttemptFailureOrRetry(
      jobId, lease, classifyExportFailure(err)
    );
  } finally {
    await jobStore.releaseLeaseIfCurrent(jobId, lease);
  }
}
```

**Limitations of this pseudocode:** production requires verifying source cursors, snapshot retention, multipart acknowledgments, durable progress checkpoints, byte-exact checksums, JSON/CSV quoting/newlines, authorization lifecycles, cancellation races, transient vs. terminal errors, and cleanup idempotency. Incrementing `committedRows` right after `upload.write` may precede buffered flush durability, so never use it as a durable restart checkpoint without confirmed object-part commits.

### 29.3. Never run the export inside the request thread

Even with a queue, if the submit endpoint blocks waiting 40 minutes for the worker before returning `202`, async design loses its purpose. The API should wait only for **validation, authorization, quotas, and durable job persistence**; long work executes independently. Submit itself still needs dedicated SLOs and timeouts.

## 30. Consumer Pseudocode: Submit Once, Poll, and Download with Verification

Examples use TypeScript-like syntax to **illustrate the flow**, not a complete production SDK. File persistence, SHA-256 verification, and credential management vary across Node, browser, and mobile runtimes.

### 30.1. Persist logical intent before submitting

```typescript
type ExportIntent = {
  stableKey: string;    // Persisted before first attempt.
  request: {
    resource: "orders";
    format: "csv";
    filter: {
      createdFrom: string;
      createdBefore: string;
    };
    columns: string[];
  };
  jobId?: string;
};

async function submitOnce(
  intent: ExportIntent,
  accessToken: string
): Promise<string> {
  const response = await fetch("https://api.shop.example/v1/export-jobs", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": intent.stableKey
    },
    body: JSON.stringify(intent.request),
    redirect: "error"
  });

  if (response.status !== 202) {
    throw await toSafeExportError(response);
  }
  const job = await response.json();
  if (typeof job.id !== "string" || !job.id) {
    throw new Error("Missing export job id");
  }
  await localJobStore.persistJobLink(intent.stableKey, job.id);
  return job.id;
}
```

`localJobStore` and `toSafeExportError` are **abstract application adapters**. On submit timeouts, retry with **the exact same `stableKey` and payload** instead of generating a new key; after `202`, persist `jobId` durably rather than keeping it only in ephemeral UI session memory.

### 30.2. Poll with stop conditions

```typescript
type JobStatus =
  | "queued" | "running" | "cancelling"
  | "succeeded" | "failed" | "cancelled" | "expired";

async function waitForExport(
  jobId: string,
  token: string,
  maxPolls = 200
): Promise<any> {
  const apiOrigin = "https://api.shop.example";
  const target = new URL(
    "/v1/export-jobs/" + encodeURIComponent(jobId),
    apiOrigin
  );
  let delayMs = 5000;

  for (let poll = 0; poll < maxPolls; poll++) {
    const response = await fetch(target, {
      headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      redirect: "error"
    });

    if (response.status === 429 || response.status === 503) {
      // Production parsers must support Retry-After delta-seconds/HTTP-date,
      // total deadlines, random jitter, bounds, and cancellation.
      await boundedSleep(delayMs);
      delayMs = Math.min(30000, delayMs * 2);
      continue;
    }
    if (response.status !== 200) throw await toSafeExportError(response);

    const job = await response.json();
    const status: JobStatus = job.status;
    if (status === "succeeded") {
      if (!job.result?.artifactId || !job.result?.downloadUrl) {
        throw new Error("Completed job missing artifact manifest");
      }
      return job;
    }
    if (status === "failed" ||
        status === "cancelled" ||
        status === "expired") {
      throw new Error("Terminal export outcome: " + status);
    }
    if (!["queued", "running", "cancelling"].includes(status)) {
      throw new Error("Unsupported export job status");
    }

    await boundedSleep(delayMs);
    delayMs = Math.min(30000, Math.round(delayMs * 1.5));
  }
  throw new Error("Polling budget exhausted; persist job for later");
}
```

`boundedSleep` is an application helper (not a built-in timer). Production code needs **wall-clock deadlines**, `AbortSignal`, jitter, `Retry-After` parsing, `304` handling if conditional GETs are enabled, token refresh, and foreground/background handoffs. Exhausting the polling budget does not mean the job failed; never auto-submit a duplicate job or mark it failed.

### 30.3. Same-origin API download

```typescript
async function openDownload(
  job: { id: string; result: { artifactId: string; downloadUrl: string } },
  token: string
) {
  const apiOrigin = "https://api.shop.example";
  const target = new URL(job.result.downloadUrl, apiOrigin);

  // Never forward bearer tokens to URLs outside the API origin.
  if (target.protocol !== "https:" || target.origin !== apiOrigin) {
    throw new Error("Untrusted download target");
  }
  const response = await fetch(target, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "text/csv"
    },
    redirect: "manual"
  });

  if (response.status === 200 || response.status === 206) {
    // Production: stream response.body to file sink with backpressure,
    // validate Content-Range/ETag/length/digest and abort on mismatch.
    return response;
  }
  if (response.status === 303) {
    // Requires trusted Location validation and a separate request with NO
    // API Authorization header; browser manual redirects may be opaque.
    throw new Error("Use signed URL handoff flow for this client runtime");
  }
  throw await toSafeExportError(response);
}
```

**Note:** browser Fetch `redirect: "manual"` responses become `opaqueredirect`, blocking JavaScript from reading `Location`. For direct browser downloads via signed URLs, prefer an API endpoint returning **JSON with a freshly signed URL** or a browser-native download flow matching UX needs; never depend on headers the runtime blocks. When fetching the signed URL separately, **omit the API bearer token** toward the storage origin.

### 30.4. Never verify SHA-256 against parsed text instead of raw bytes

Compute digests over **the exact committed byte representation**, never over re-serialized CSV strings after newline/encoding normalization. With Range resumes, align byte offsets strictly, verify matching strong validators/artifact IDs, and check final size and digest after completion. On mismatch, abort import, report an error, and re-download or reconcile.

## 31. Contract Testing: Verifying Consumer and Provider Boundaries

### 31.1. Consumer-facing contract scenarios

| Scenario | Provider state | Expected interaction |
| --- | --- | --- |
| Valid submit | Tenant authorized, within quota | `POST` → `202` + `Location`/ID |
| Retry same key/payload | Job already exists | Same job ID, matching replay semantics |
| Retry same key, diff payload | Key bound to fingerprint | `409` stable error code |
| Poll while queued | Job unclaimed | `200 status: queued` |
| Poll while running | Worker extracting | `200 status: running` + progress structure |
| Poll when failed | Terminal job error | `200 status: failed` + error code, no artifact |
| Poll when succeeded | Artifact finalized | `200 status: succeeded` + manifest/download endpoint |
| Poll when cancelled | Cancellation finished | `200 status: cancelled`, no file |
| Download while running | No artifact yet | `409 EXPORT_NOT_READY` per contract |
| Download when succeeded | Authorized + alive | `200` file bytes or `303` redirect |
| Download expired artifact | Retention elapsed | `410` or documented policy |
| Download expired signed link | Artifact still alive | Request fresh URL via authenticated API, no new job |
| Range download | Immutable file + Range supported | `206` valid Content-Range, or `200` full |
| Invalid Range | Out-of-bounds range | `416`, client recomputes/restarts |
| Unauthorized job | Other tenant's token | Zero job/manifest/byte disclosure |
| Quota exceeded | Tenant over quota | `429` / `Retry-After` if provided |
| Gateway failure | Edge proxy unavailable | Consumer never assumes JSON Problem Details |

### 31.2. CDC on mocks vs. real servers

A static mock can emit scripted `202`, `running`, `succeeded`, and dummy CSVs matching schemas. That accelerates UI/SDK work, yet **cannot prove** queue/job durability, snapshot correctness, worker fencing, storage authorization, checksums, resume behavior, or post-commit retries. Provider verification must run key interactions against real implementations with controlled provider states, backed by integration, fault-injection, and security suites.

### 31.3. OpenAPI does not verify progress accuracy

An integer `progress.completed` and `0–100` `percent` can still lie: counting rows across failed attempts, percentages going backward, marking `succeeded` pre-upload, or `rowCount` differing from the file. Add property/state-machine tests and manifest reconciliation.

## 32. Testing Concurrency, Large Data, and Fault Injection

These cases test **system truth**, not just response shapes:

| Scenario | How to trigger | Invariant to hold |
| --- | --- | --- |
| **Submit lost response** | Commit job then sever connection pre-`202` | Same-key retry returns same job; no duplicate jobs |
| **Concurrent double-submit** | 20 concurrent `POST`s, same key/payload | One logical job; proper replay/conflict responses |
| **Key reuse with diff payload** | 2 requests differing in columns, same key | Intents stay separate; `409` per contract |
| **DB commit + publisher crash** | Kill process between outbox commit and publish | Job still picked up/reconciled, never permanently stuck |
| **Queue redelivery** | Deliver same `ExportRequested` repeatedly | Never creates conflicting public artifacts |
| **Worker lease expiry** | Pause worker A, let worker B claim | A cannot overwrite B's job or artifact |
| **Incomplete upload** | Cut storage network mid-multipart | Never marked `succeeded`; temp parts cleaned |
| **Object uploaded, DB commit fails** | Fail DB commit post-upload finalization | No leaked orphan artifact; cleanup/recovery runs |
| **Source snapshot expired** | Stretch job past source snapshot retention | Fails/retries per policy without silently switching datasets |
| **Concurrent inserts/deletes** | Mutate orders during scan | Snapshot mode yields zero duplicates/omissions |
| **Filter mutation** | Orders change status mid-export | Membership honors snapshot/watermark semantics |
| **Cancel vs. finalize race** | Send cancel right before success commit | Exactly one valid terminal outcome |
| **Progress attempt reset** | Retry worker after 90% progress | Never fakes 99–100% if bytes are uncommitted |
| **Interrupted download** | Drop connection after 1 MiB | Clean `206`/ETag resume or restart; final digest matches |
| **Range ignored** | Server returns `200` on Range request | Client does not splice full file onto partial bytes |
| **Artifact changed** | New ETag/artifact ID between downloads | Client refuses mixing two versions; checks digest |
| **Signed URL expired** | Wait past 15-min TTL | Fetches new URL after authz; creates no new job |
| **Permission revoked** | Revoke bulk-export role pre-download | Refuses new URL; follows policy on live URLs |
| **Cross-tenant probe** | Token B accesses tenant A's job/artifact | Sees no job metadata, counts, or file bytes |
| **CSV formula injection** | Text field starts with `=HYPERLINK(...)` | Serializer applies policy cleanly with clear semantics |
| **Large IDs / precision** | `externalOrderId: "000017"`, huge integers | Leading zeros and numeric precision preserved |
| **Source service outage** | Upstream timeout mid-export | Proper retryable/terminal error; never fakes completion |
| **Worker disk full** | Cap temp filesystem quota | Controlled fail/retry; never corrupts public output |
| **Storage quota pressure** | Exhaust object storage quota | Never reports `succeeded` pre-durable finalization |
| **Cleanup race** | Artifact expires mid-download | Clear download/retention behavior; blocks new links |
| **Telemetry** | High error volume in tenant A | Metrics contain zero high-cardinality raw IDs/PII |

### 32.1. Testing with reconcilable datasets

Create a fixed snapshot of 1,003 orders: 10 sharing `createdAt`, 2 carrying `"00017"` across different tenants, 1 containing CSV quotes/newlines, and 1 containing formula-like text. Export with batch size 100 and compare **the exact ID set, row count, column values/units, and digest** after parsing. Never assert merely "file has 1,003 lines", which breaks on headers, embedded newlines, and duplicate IDs.

### 32.2. Run provider tests with realistic permissions

If the test harness grants workers unrestricted cross-tenant access, format tests miss isolation bugs. Test with realistic scoped credentials, negative probes, and storage-layer filters. Seed synthetic data explicitly; never use production PII in fixtures.

### 32.3. Avoid flakiness via isolated test state

Parallel jobs/tenants can collide on file names, keys, and counts. Isolate each test run with unique namespaces/IDs, deterministic test clocks, isolated object prefixes, and explicit teardown. A failure caused by another job deleting shared test fixtures is a **harness failure**, not proof of a contract bug.

## 33. Non-Functional Design: Throughput, Latency, Cost, and Recovery

A functionally correct export API that stalls the production database for 40 minutes is still **an unacceptable design**.

### 33.1. Resource capacity modeling

```text
job CPU = serialize rows + encode/escape/compress
job I/O = DB reads + network + storage writes
download I/O = storage reads + egress bandwidth
total cost = query + compute + temporary parts + artifact retention
             + download retries + observability
```

A 2-GiB export can easily generate >2 GiB of network traffic due to multipart retries, temp copies, replication, and multiple downloads; never size infrastructure from single-file size alone.

### 33.2. Backpressure is essential

```text
DB scan (fast) → CSV encoding (medium) → Object upload (slow)
```

If workers read faster than storage uploads, buffers blow up. Use **bounded buffers**, streaming serializers, flow control on slow writes, cancellation checks, and per-worker memory budgets. `await write(bytes)` helps only if the upload implementation actually enforces bounded outstanding bytes.

### 33.3. Splitting queues by workload when needed

A 50-GiB export must not starve small exports of all worker slots. Separate lanes by estimated cost, small/large priority, per-tenant fair scheduling, batch sizing, dedicated worker pools, DB resource groups, and preemption if needed. Because cost estimates can be wrong, back them with runtime caps and alerts.

### 33.4. Measurable SLOs

Illustrative internal targets:

| Sample SLI / SLO | Scope | Notes |
| --- | --- | --- |
| 99% of submissions within 2s | POST within quota, healthy store | Covers submission only, not file generation |
| 95% of 100k-row jobs finish in 5m | CSV, normal hours | Does not apply across all dataset sizes |
| 99.9% of succeeded artifacts downloadable during retention | Authorized, storage available | Monitored via privacy-safe probes |
| 100% of terminal jobs have a manifest or error code | Metadata consistency | Not a zero-bug guarantee |
| Orphan objects cleaned per policy | Storage reconciliation | Measure backlog and age |

These are **illustrative figures**, not industry norms; measure baselines and negotiate SLOs with consumers. Never apply unconditional SLOs during source outages or across unequal workload classes.

### 33.5. Design recovery upfront

Operators need visibility into job state/history/attempts, stuck leases, controlled retries, dead-letter replay, orphan cleanup, and revoking signed access during security incidents. Never force operators to manually flip `status='succeeded'` to "expose a file", which breaks state invariants.

## 34. Design Review: Comparing Four Architectural Options

| Option | When suitable | Benefits | Major limitations |
| --- | --- | --- | --- |
| **A. Sync GET streaming** | Small files, short compute, stream-capable clients, no job state needed | Simple API; no queue or retention needed | Hard timeout recovery, mid-file drops, resource coupling |
| **B. Async job + API proxy** | Central auth needed, medium/large files, per-request revocation | Clear job state/progress; same-API streaming | Bandwidth/cost and API connection saturation |
| **C. Async job + presigned storage download** | Very large files, server-to-server/batch, Range-capable storage | Scales egress well; offloads API servers | Signed URL security, TTL, CORS, redirects, retention |
| **D. Dedicated snapshot/export dataset service** | Massive scale, heavy queries, strict compliance/reconciliation | Read replicas, materialized outputs, workload isolation | Higher ops, storage, and consistency complexity |

### 34.1. Decision record for the case study

**Illustrative choice:** C, using an authenticated API for status/resources, private object storage, and short-lived signed URLs, paired with an API-proxy fallback for clients unable to follow redirects. Rationale: files reach multiple gigabytes, requiring timeout resilience, resume support, and keeping raw file bytes off the API gateway.

**Prerequisites:** object-level auth on URL issuance, zero URLs in logs, immutable size/digest/artifacts, verified Range + ETag, revocation policy, explicit TTL vs. retention, and engineered source consistency.

**Residual risks:** signed URLs surviving brief permission revocation, storage outages, worker costs, snapshot lag. Document mitigations and business risk acceptance rather than pretending picking an option eliminates them.

### 34.2. When might A beat C?

When exporting at most 5,000 rows in 1–2 seconds with no artifact retention needed and UI-only instant download, safe synchronous streaming GET suffices. Never over-engineer small exports into queues and job stores unnecessarily.

### 34.3. Decisions must include "do not ship" options

If the team cannot ensure consistent snapshots for financial reporting, document the limitation explicitly or hold launch until the pipeline supports it — never ship a "clean" file missing business records. If signed URLs violate instant-revocation requirements, use an API proxy or another mechanism instead of pretending short TTLs fix every security requirement.

## 35. Comprehensive Case Study: Exporting 15 Million Orders for an ERP Partner

### 35.1. Initial situation

Merchant A needs all confirmed November orders to reconcile total revenue. The consumer is a batch ERP worker subject to restarts anytime. The source system continues receiving new orders, status updates, and multi-tenant traffic.

v0 design:

```text
GET /orders/export?month=2026-11
  → Controller runs COUNT then SELECT all
  → ORM loads all Order entities into RAM
  → Converts CSV in one HTTP request
  → Returns 200 + bytes after 20–45 minutes if connection survives
```

Production failures encountered:

1. Gateway times out at minute 2 while the backend keeps querying.
2. ERP retries GET; parallel giant queries spike DB CPU.
3. Query uses offset paging and `ORDER BY updatedAt DESC`; orders duplicate or vanish as statuses change.
4. Containers OOM materializing millions of entities before serialization.
5. Controller streams a partial file before connection reset; ERP treats it as complete because initial rows parsed cleanly.
6. CSV includes `externalOrderId: "000017"`, yet spreadsheet importers coerce it to `17`, breaking reconciliation.
7. A temporary bucket was briefly made public for "easy access", risking cross-tenant data exposure.
8. Support sees only `HTTP 504`s with no way to know whether exports succeeded.

Merely raising gateway timeouts to 1 hour **will not fix** data integrity, privacy, retry, or resource-coupling bugs.

### 35.2. Proposed v1 design

**Submit contract:** `POST /v1/export-jobs` + stable `Idempotency-Key`, November filter, column allowlist. Server authenticates tenant A, checks quotas, persists durable job, and returns `202` with `Location` promptly.

**Monitor contract:** `GET /v1/export-jobs/{jobId}` returns state/phase/progress. `GET` can return `200` even when `failed`; consumers branch on the body.

**Snapshot contract:** select an authoritative source watermark or materialize a snapshot per supported mechanism. Never use `updatedAt` + offset over live results while promising completeness.

**Artifact contract:** `succeeded` only post-finalization; manifest includes `rowCount`, `sizeBytes`, `sha256`, `artifactId`, and `artifactExpiresAt`; files remain immutable over their lifetime.

**Download contract:** authenticated download endpoint issues short-lived signed URLs to private objects; supports Range/ETag where storage and clients are tested; never forwards API bearer tokens to storage hosts.

**Recovery contract:** submit retries reuse the same key; job failures carry stable codes; downloads resume/restart and verify digests; artifact retention and URL TTL remain distinct.

### 35.3. Success timeline

```mermaid
sequenceDiagram
    participant E as ERP Worker
    participant A as Export API
    participant DB as Job Store
    participant W as Export Worker
    participant S as Private Storage
    E->>A: POST /export-jobs + key K
    A->>DB: Commit job + idempotency + outbox
    DB-->>A: exp_01JABC
    A-->>E: 202 Location /export-jobs/exp_01JABC
    W->>DB: Claim job (lease/fencing)
    W->>W: Read snapshot + serialize batches
    W->>S: Upload temporary artifact
    S-->>W: Verified durable object
    W->>DB: Conditional succeeded + manifest
    E->>A: GET /export-jobs/exp_01JABC
    A-->>E: 200 succeeded + artifact metadata
    E->>A: GET /export-jobs/exp_01JABC/download
    A->>A: Authorize tenant + artifact retention
    A-->>E: 303 short-lived signed URL
    E->>S: GET signed URL, no API bearer header
    S-->>E: 200/206 file bytes
    E->>E: Verify size, digest, rows, source watermark
```

This shows a **happy path**; production must handle errors at every step. Specifically, `303` on the API path does not guarantee every HTTP client handles redirects and signed URLs safely; test the ERP's actual runtime.

### 35.4. Lost submit response timeline

```text
09:00:00 ERP sends POST key K, request fingerprint F
09:00:01 API commits exp_01JABC + outbox
09:00:02 Network drops before ERP gets 202
09:00:05 ERP retries POST key K, fingerprint F
09:00:05 API looks up existing exp_01JABC
09:00:05 API returns 202 + same Location
09:00:06 ERP persists jobId and begins polling
```

If ERP generated key K2 thinking the first request failed, it risks spawning a duplicate job; contracts, SDKs, and consumer persistence must support stable logical keys.

### 35.5. Worker crash post-upload timeline

```text
09:04:00 Worker A finishes uploading attempt-A object
09:04:01 Worker A crashes before DB commit succeeded
09:04:15 Lease expires
09:04:16 Worker B claims with new fencing token
09:04:18 Worker B checks checkpoints/resumes/restarts per policy
09:05:00 Worker B finalizes attempt-B and commits manifest
09:05:01 Cleanup queue deletes orphaned attempt-A
```

Meanwhile, consumers see `running`/retrying. Never expose `attempt-A` to consumers merely because object bytes exist in storage. Worker A must never later overwrite the manifest or delete `attempt-B`.

### 35.6. Interrupted download timeline

```text
ERP GETs signed URL and downloads 1048576 bytes
Connection resets
ERP records artifactId + ETag + byte offset
Signed URL expires
ERP GETs authorized /download for a fresh link
ERP verifies artifactId/ETag unchanged
ERP GETs new URL with Range: bytes=1048576-
Storage returns 206 + valid Content-Range
ERP stitches bytes, computes full-file SHA-256
ERP matches size/sha256/rowCount before starting import
```

If the response is `200` full file, ERP must **restart from byte 0 or handle per explicit plan**, never appending new bytes onto partial bytes. If `artifactId`/ETag changed, never resume across distinct objects.

### 35.7. Deep review point: what does "complete data" mean?

Suppose finance needs order states *as of* month-end; an export reading live state on Nov 27 cannot predict Nov 30 states. For month-end close, choose an **explicit cutoff** (e.g., `2026-12-01T00:00:00Z`) against an as-of-capable source; if run mid-month, the contract must state it is not a closed-period report. Never label an arbitrary current timestamp a "month-end snapshot."

When reports combine Orders and Payments, design an authoritative watermark/canonical ledger or reconciliation across both systems; **a file checksum never proves financial figures reconciled accurately**.

### 35.8. Acceptance criteria

A team may accept v1 when:

- Authorized submit returns `202` quickly and jobs survive API restarts.
- Duplicate same-key/payload submits (including concurrent ones) converge to one authoritative job.
- Worker restarts, lease expiries, and queue redeliveries never produce two published artifacts for one job.
- `succeeded` appears only alongside a verified manifest and durable file.
- Snapshot mode returns the exact expected record set on fixed test data with zero duplicates/omissions.
- Progress exposes meaningful phases/counters without showing "100%" pre-finalization.
- Tenant B cannot view tenant A's jobs, progress, row counts, metadata, or bytes.
- Presigned URLs are never logged and never receive forwarded API bearer tokens; link issuance checks permissions.
- Download Range/HEAD/ETag, `200` full, `206` partial, and `416` invalid range are handled properly.
- Clients verify size, checksum, and row counts and recover cleanly when links expire.
- TTL/retention cleanup deletes both temporary and final objects per policy.
- Canary/monitoring alerts on stuck jobs, failed finalizations, orphan objects, and abnormal exports.

### 35.9. Post-review decision

**Go** once snapshot semantics, data authorization, state machine, durability, retries, file integrity, and download limits are implemented and verified; **No-go** when only `202` and mock progress exist without accurate artifact generation or cross-tenant isolation. Polishing HTTP status codes never fixes broken source data consistency.

## 36. Practical Exercises and Design Self-Check

**Ex 1 — Choosing HTTP method.** Why is `POST` usually better than `GET /export?start=true` for creating export jobs? Does that mean GET is always cheap?

**Ex 2 — `202`.** Provider returns `202 + Location` while the worker hasn't started yet. May the client display "Download file now"? What proves the artifact is ready?

**Ex 3 — `201` vs. `202`.** Can creating a job legitimately return `201`? Why did this lesson choose `202`?

**Ex 4 — Status.** `GET /export-jobs/exp-1` returns `HTTP 200 {"status":"failed"}`. Did the GET request succeed or did the export succeed?

**Ex 5 — Progress estimate.** Worker processed 325,000 rows out of an estimated 1,000,000. Should it report 32.5% overall job completion?

**Ex 6 — Phase percentage.** Upload is at 50% of bytes, with checksum verification still ahead. Should that 50% be shown as overall export percentage?

**Ex 7 — Terminal state.** A worker sets `succeeded` first and uploads the file afterward. What bug can occur?

**Ex 8 — Idempotency.** API persists the job, then the `202` response drops. Should the consumer retry with the same `Idempotency-Key` or a new key?

**Ex 9 — Fingerprinting.** Two submits share a key with reordered `columns`, where CSV column order matters. Should they be treated as identical requests?

**Ex 10 — Queue gap.** API creates the job and returns `202`, then crashes before publishing to the queue. What prevents the job from getting stuck?

**Ex 11 — Double worker.** Worker A loses its lease, B finishes, and A wakes up trying to overwrite the file. Is checking `status=running` enough?

**Ex 12 — Progress crash.** Worker reported 900,000 rows processed while only 600,000 were durably uploaded. Should restart resume from row 900,001?

**Ex 13 — Cancel race.** User requests cancellation right as the worker nears finalization. Can the final outcome still be `succeeded`?

**Ex 14 — Job vs. artifact.** A client's Wi-Fi drops mid-download. Did the job become `failed`?

**Ex 15 — Private download.** A presigned URL is accidentally pasted into chat. Why is this still a security incident despite lacking a bearer token?

**Ex 16 — Link TTL.** A 15-minute presigned URL expires while artifact retention has 7 days left. Should the client create a new job?

**Ex 17 — BOLA.** Tenant B guesses tenant A's `jobId` and calls the download endpoint. What must the backend verify?

**Ex 18 — `206`.** Client sends `Range: bytes=1048576-` and the server returns `200` with the full file. What happens if the client appends that response to the partial file?

**Ex 19 — `416`.** Client requests bytes past the end of the file. Why is `416` distinct from a business export failure?

**Ex 20 — ETag and digest.** Should an object store's ETag be assumed to equal the file's SHA-256 digest?

**Ex 21 — Metadata.** Does `rowCount=1,000,000` in the manifest prove the export captured every record in the snapshot?

**Ex 22 — Snapshot.** An export uses `ORDER BY createdAt DESC` with `OFFSET` across pages while rows are inserted at the top. What can happen?

**Ex 23 — Watermark.** An event occurred at 08:00 yet reached the source at 09:10; the snapshot selects "ingested before 09:00." Is that event included?

**Ex 24 — Cross-service.** A report joins an Orders snapshot at 09:00 with a Payments snapshot at 09:05. Can it claim a globally consistent snapshot?

**Ex 25 — CSV.** Partner opens the CSV in a spreadsheet and `externalOrderId:"000017"` turns into `17`. Which contract area does this involve?

**Ex 26 — CSV injection.** A free-text field starts with a spreadsheet formula. Does CSV quoting always neutralize it?

**Ex 27 — Quotas.** One tenant submits 10,000 jobs and monopolizes worker slots. Why isn't rate-limiting POST alone enough for fairness?

**Ex 28 — Signed URL revocation.** A user's permission is revoked while a signed URL has 10 minutes left. Can the system guarantee instant denial by default?

**Ex 29 — Polling.** Thousands of clients poll jobs 20 times per second. What happens, and what policy is better?

**Ex 30 — `304`.** Server returns `304` on GET job. Does it mean the job succeeded or merely hadn't changed? What does the client need to read status?

**Ex 31 — Webhooks.** Provider sends `export.succeeded` twice due to a dropped ACK. What does the consumer need to avoid duplicate processing?

**Ex 32 — Job failure.** Job status is `failed` due to source unavailability. Should `GET job` keep returning `503` until retried?

**Ex 33 — Retention.** Bucket lifecycle deletes the file while the DB job says `succeeded` and `expiresAt` hasn't passed. Why is this a contract violation?

**Ex 34 — SLOs.** Can "every export completes within 2 minutes" reasonably cover both 1,000 rows and 100 million rows?

**Ex 35 — Right-sized design.** For a 100-KB file generated in 200 ms, when might synchronous streaming GET beat async jobs?

**Ex 36 — Acceptance testing.** Why are HTTP 202/200 checks and JSON schemas insufficient to prove exported data correctness?

<details>
<summary>Suggested Answers</summary>

1. `POST` expresses intent to create a costly, side-effecting job; `GET` is a safe method that should not silently initiate work. GET can still consume CPU/DB, so it isn't free.
2. No. `202` means accepted only. Wait for `succeeded` with a finalized manifest/file and valid download permissions.
3. Yes, if `201` signals creation of the job resource and the contract clearly distinguishes job creation from export completion. This lesson picks `202` to highlight async execution.
4. GET succeeded in reading the job representation; the business export failed inside the body. Never conflate monitor HTTP status with job outcome.
5. Not if `total` is estimated and remaining phases aren't measured; report rows processed, estimated total, and `percent: null`.
6. No. That is upload-phase percent only; verification and publication remain unfinished.
7. Clients see `succeeded` yet hit 404/corrupt downloads; state lies about durability. Finalize/verify the artifact before conditionally committing `succeeded`.
8. The exact same key and normalized logical request; look up/replay the existing job per idempotency contract.
9. No, because column order determines CSV layout; fingerprints must preserve that meaning and reject same-key/different-intent conflicts.
10. Atomic DB transaction persisting job + outbox event, with a dispatcher/reconciliation loop reliably publishing events.
11. No. Fencing tokens/lease version guards on every write plus immutable per-attempt object keys are needed, not status checks alone.
12. No. Checkpoints must track durably committed bytes/chunks; resuming at 900,001 drops unuploaded rows.
13. Yes, if the success commit wins the race per contract; `cancelling` never guarantees `cancelled`.
14. No. One client download attempt failed; the job/artifact remain `succeeded` and can be retried/resumed.
15. A signed URL acts as a bearer capability during its TTL; recipients can download the file unless further restricted. Protect URLs, redact logs, and tighten TTLs/policies.
16. No. Request a fresh link from the authenticated download endpoint while artifact retention and permissions remain valid.
17. Object-level authorization on job/artifact, trusted tenant/principal, permissions, and retention; unguessable IDs never replace security.
18. The file duplicates leading bytes and fails digest validation; `200` delivers the full representation, so restart or follow explicit plan rather than appending as `206`.
19. `416` signals an unsatisfiable byte range against the representation; the business export job may still be `succeeded`, and the client should check size/ETag/offsets.
20. No. Storage ETags are not always cryptographic digests; compute an independent `sha256` over committed bytes.
21. Not by itself. It reflects rows inside the artifact; completeness also depends on snapshot/watermark/filter fidelity, gap/duplicate checks, and reconciliation.
22. Inserts/deletes shift offsets, skipping or duplicating rows. Stable ordering does not provide snapshot consistency.
23. No, if the watermark tracks commit/ingest sequence prior to 09:00; late events require dedicated reconciliation or change feeds.
24. Not automatically. Two snapshots at different timestamps do not form a globally consistent cut; coordinate via protocols, ledgers, or watermarks.
25. Opaque ID definitions, export formats, and consumer import handling; preserve strings via typed formats or explicit import rules.
26. No. CSV quoting alone may still trigger spreadsheet formulas; apply safe text-export rules and document any value transformations.
27. Rate-limiting job creation does not bound active jobs, worker slots, storage, or DB cost. Add per-tenant concurrency quotas, fair scheduling, and resource caps.
28. Not by default. Issued URLs can remain valid; use short TTLs, storage revocation policies, or API proxies when instant revocation is required.
29. Triggers thundering herds, quota exhaustion, and DB load. Use server hints, backoff/jitter, polling caps, and optional webhooks/SSE.
30. `304` means the representation did not change since that validator; the client uses cached state or app policy, never inferring terminal status from `304` alone.
31. Deduplicate by `eventId`, check job state/version, and make side effects idempotent.
32. No. `GET job` still returns `200 + status: "failed"`. `503` applies when the monitor endpoint itself cannot serve, not to reflect business outcomes.
33. Metadata promised retention remained active while bytes vanished; align lifecycle rules or surface artifact-unavailable errors clearly and remediate.
34. Never as a blanket promise; scope SLOs by dataset size, format, quotas, queue wait, source availability, and workload.
35. When files/runtimes are tiny, long-term durability/progress/retry aren't needed, clients/infra handle streaming, and async ops overhead outweighs benefits.
36. Mocks/schemas verify shapes and codes only; verify snapshot completeness, rows/IDs/units, artifact digest/size, idempotency, auth, concurrency, resume, and mutating data.

</details>

## 37. Pre-Release Review Checklist for Export API Contracts

1. **Business purpose:** is the export for reconciliation, backup, reporting, or analytics? Is consistency clearly defined?
2. **Resource modeling:** do jobs/operations and artifacts/download capabilities have separate lifecycles and IDs?
3. **Submit method:** does `POST` only accept work quickly instead of blocking for dozens of minutes?
4. **`202` semantics:** do consumers distinguish accepted from succeeded, and can they use `Location`/`statusUrl`?
5. **Durability:** do jobs, idempotency records, and queue/outbox entries survive API process crashes?
6. **Immutable spec:** are filters, columns, format, and snapshot policy saved with the job so defaults never drift mid-run?
7. **Request validation:** are body size, filter bounds, timestamp rules, and allowed statuses/fields/formats checked?
8. **Submit authorization:** do principal/tenant/scope and field-level export rights come from trusted sources?
9. **Idempotency:** do key scope/fingerprint/TTL/replay rules cover concurrent submits and lost responses?
10. **Quota admission:** are jobs/tenant, size/time cost, concurrency, and storage/egress capped with fairness?
11. **Job statuses:** do queued/running/cancelling/succeeded/failed/cancelled/expired have explicit transitions and terminal rules?
12. **Progress:** are counters/units/totalAccuracy/phase/percent meaningful, using `null` instead of guessing unknown totals?
13. **Polling:** do clients have interval hints, backoff/jitter, poll/deadline caps, and app-restart recovery?
14. **Conditional GET:** do `ETag`/`304` and `Cache-Control` align with each other and auth scope?
15. **Source consistency:** are live, snapshot, watermark, or materialized semantics defined precisely?
16. **Time boundaries:** are inclusive `createdFrom`, exclusive `createdBefore`, and UTC/timezone rules explicit?
17. **Dataset correctness:** are source versions, late events, deletes/tombstones, and cross-service joins handled?
18. **Stable ordering:** are keyset comparators, tie-breakers, nullable sort fields, and scoped queries tested?
19. **Worker claims:** do leases/heartbeats/fencing, duplicate deliveries, and per-attempt object keys block stale writes?
20. **Checkpoints:** does stored progress match durably committed bytes/chunks without losing or repeating rows on restart?
21. **Cancellation:** is request accepted separated from terminal cancelled, with completion races and cleanup tested?
22. **Finalization:** is `succeeded` committed only after durable object upload and manifest/size/digest verification?
23. **Partial failures:** do client download drops leave jobs intact, and are corrupt artifacts flagged/recovered?
24. **Manifest:** are artifact ID, bytes, rowCount, digest, format, schema version, snapshot scope, and TTL clear?
25. **Result availability:** do succeeded jobs provide authorized download endpoints without leaking internal storage keys?
26. **Download mode:** was API proxy vs. presigned URL chosen intentionally for runtime, cost, revocation, and UX?
27. **Signed URLs:** are TTL/method/object scope, log/referrer redaction, source authz, and revocation policies defined?
28. **Cross-origin:** are bearer tokens prevented from forwarding to storage, with proper browser CORS/redirects?
29. **HTTP bytes:** do Content-Type/Disposition/Length/Encoding and `HEAD`/`Range`/`If-Range`/`206`/`416` work if advertised?
30. **Resume:** do clients check artifact ID/strong ETag, align offsets, and avoid appending `200` full responses?
31. **Integrity:** is SHA-256 computed on exact selected-representation bytes, blocking import on mismatch?
32. **CSV/NDJSON:** are encoding, delimiters/quotes/newlines/nulls, numeric precision, leading-zero IDs, and formula injection clear?
33. **Privacy:** are tenant/object/field auth enforced at submit, worker read, monitor, and download with zero metadata leaks?
34. **Retention:** are URL TTL, artifact expiry, and job/audit retention kept distinct, with cleanup and reconciliation monitored?
35. **Error contract:** are HTTP submit/monitor/download errors separated from terminal job errors with stable Problem Details codes?
36. **Webhooks/push:** if present, are signatures, dedup, out-of-order, reconnects, and GET status as source of truth handled?
37. **Observability:** are job states, progress age, queue wait, error codes, orphan objects, download outcomes, and audits tracked?
38. **SLOs/limits:** are submission latency, completion by size/tier, download availability, and storage/egress budgets defined?
39. **Testing:** do tests cover provider CDC, concurrency, fault injection, snapshot completeness, checksums, Range/resume, and auth revocation?
40. **Compatibility:** are job/format/status/error schemas, SDK generators, unknown enums, and version migrations tested?
41. **Supportability:** do job IDs, request IDs, and error codes support debugging without exposing PII/secrets?
42. **Release decision:** is sign-off backed by evidence of dataset correctness, security, and recovery rather than HTTP 2xx alone?

## 38. References and Conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `202 Accepted`, `200/201/204/206/303`, `304`, `409/410/416`, Range/Content-Range, conditional requests, `Retry-After`, and safe/idempotent method rules.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): validators, private/no-store/no-cache, `Vary`, and caching behavior for sensitive responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json` error objects, `type`/`status`/`title`, and extension codes.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` and `428 Precondition Required`.
- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): download filename metadata and safety requirements.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288): HTTP link relations for monitor/download links.
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339): timestamps and offsets for created/started/completed/expires markers.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): request bodies, response statuses, schemas, binary content, and security schemes.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): validation schemas and nullable/union types in OAS 3.1.
- [Chris Richardson — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): dual writes, durable event publication, and consumer idempotency.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization, unrestricted resource consumption, unsafe API consumption, and data security.
- [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection): risks of text interpreted as formulas in spreadsheets.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): resource authorization, secrets, input validation, error handling, and logging.
- [CloudEvents Specification](https://github.com/cloudevents/spec): one option for representing event metadata in push notifications; not mandatory for export webhooks.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): further reading on snapshots, concurrency, logs, durability, distributed failures, and recovery.

**Key takeaway:** Long-running data exports are not simply slow `GET`s. They are **a lifecycle protocol**: `POST` creates a durable job returning `202`, clients poll meaningful status/progress, workers build artifacts under committed scope and consistency, `succeeded` occurs only after file finalization and manifest creation, and clients download bytes under authorization with proper resume and integrity checks. **Job success, file availability, download authorization, and a single successful download attempt are four distinct things.**

A reliable design answers what happens when **a POST response drops, workers receive duplicate deliveries, snapshots drift, users cancel right at finalization, presigned URLs expire, downloads break mid-stream, or tenant permissions are revoked**. Never hide those scenarios behind `"status": "done"` or green HTTP 200/202 metrics. Keep state machines, idempotency, security, consistency, artifact integrity, retry/retention, and observability explicit in the contract — and prove them with consumer/provider tests, fault injection, and real data reconciliation.
