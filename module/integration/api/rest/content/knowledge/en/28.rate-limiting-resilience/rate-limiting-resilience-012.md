# Resource limits for queries, batches, uploads, and long jobs

> **Chapter:** Rate limiting and resilience  
> **Module:** **INTEGRATION_API_REST** — designing REST APIs around resources, URIs, HTTP methods and status codes, and clear data contracts; practicing load limits, error handling, testing, and implementation in Java/Spring or equivalent stacks.
>
> **Core message:** `100 requests/second` does not make a system safe if one request can scan millions of rows, pack thousands of operations, upload gigabytes, or tie up workers for hours. A REST API must bound **per-request cost and total active work**, in addition to call frequency.

## 1. Context and objectives

Suppose an e-commerce platform exposes four endpoints:

- `GET /v1/orders?limit=...&filter=...`: search, filter, sort, and paginate orders.
- `POST /v1/orders/batches`: apply multiple changes across orders.
- `POST /v1/uploads`: accept product images or data files.
- `POST /v1/report-jobs`: export revenue reports taking several minutes.

Every one of these can be abused even by **validly authenticated** callers:

- `limit=1000000`, `offset=9000000`, or complex filters force full-table DB scans.
- A batch of 50,000 items triggers thousands of queries and events per item.
- Small compressed files decompress into tens of gigabytes, filling memory/disk.
- 1,000 queued jobs consume storage and workers; polling/canceling them adds load too.

After this lesson, learners can:

1. Distinguish **rate limits**, **quotas**, **admission control**, **concurrency limits**, **timeouts/deadlines**, and **size/complexity bounds**.
2. Set explicit limits for queries, batches, uploads, and long jobs by resource cost and caller identity.
3. Design HTTP statuses, error contracts, retries, and idempotency so clients respond properly when hitting limits.
4. Apply Java/Spring examples for validation, uploads, job creation, and error mapping while recognizing each layer's boundaries.
5. Test overload, concurrency races, multitenancy, rollbacks, timeouts, malicious files, and job redelivery.

## 2. From request counts to resource budgets

A single request consumes several types of resources:

| Resource | Overload example | Typical unit / limit |
|---|---|---|
| CPU | Complex JSON parsing, compression/decompression, report math. | CPU-seconds, max complexity, worker count. |
| Memory | Deserializing huge bodies, holding too many items, buffering responses. | Max bytes, item count, JSON depth, RAM/heap. |
| Database | Table scans, huge joins, long locks, N+1 queries. | Query timeout, rows scanned/returned, statement/transaction budget. |
| Network | Uploads/downloads, per-item downstream calls. | Max body/response bytes, timeouts, bandwidth, fan-out. |
| Storage | Temp multipart files, quarantine files, job outputs, logs. | Byte quota, TTL/retention, object count, cleanup. |
| Concurrency | 500 concurrent reports despite cheap job-creation POSTs. | Active jobs, active queries, queue depth, pool/partition caps. |
| Time | Request holding an HTTP connection for 15 minutes. | End-to-end deadline, execution timeout, lease. |
| External resources | Metered payment APIs, email/SMS providers. | Per-item budget, monetary/cost units, downstream call counts. |

**Which dimensions to limit?** Operational designs usually need all five:

- **Per-request cap:** `limit <= 100`, max 100 batch items, max 20 MiB file, max JSON nesting 20.
- **Per-identity quota:** e.g., 600 work units/minute per tenant, 5 queued and 2 running jobs per tenant.
- **Global capacity guard:** cluster-wide ceilings on heavy queries, multipart sessions, workers, temp bytes, and queue depth.
- **Timeouts/deadlines:** never permit infinite execution just because quota remains.
- **Persistence lifecycle:** temp files, jobs, and results expire and clean up even if clients disconnect.

Numbers in this lesson are **illustrative design aids**, not universal production thresholds. Measure real traffic, DB load, file sizes, and SLA/SLOs before finalizing production caps.

### 2.1. Rate limits differ from resource limits

Suppose every customer gets 30 requests/minute. Customer A calls `GET /orders?limit=20` 30 times, while Customer B calls `GET /orders?limit=1000000` once. A naive request-counting rate limiter thinks B is “lighter,” even though B is vastly heavier.

**Rate limits** cap frequency. **Resource limits** cap size/complexity. **Concurrency limits** cap simultaneously held resources. **Quotas** cap cumulative usage per window or billing cycle. They complement each other.

Example **estimated cost model** for admission:

```text
estimatedCost = baseCost
              + ceil(requestedItems / 20)
              + weightedFilterComplexity
              + downstreamCallEstimate

allow request only when:
  request is within per-request caps
  AND tenant budget has enough tokens
  AND concurrency slot is available
  AND global pool/queue is within capacity
```

Estimated cost alone **cannot protect the DB** if data is skewed or query plans shift. Pair it with hard deadlines, row/byte caps, DB statement timeouts, indexes, and post-execution usage telemetry to calibrate the cost model.

### 2.2. Enforcing limits across multiple layers

```mermaid
flowchart LR
    C[Client] --> G[Gateway/WAF]
    G --> A[REST application]
    A --> Q[Admission & quotas]
    Q --> D[(Database)]
    Q --> S[(Object storage)]
    Q --> W[Job queue/worker]
    G -. max body, connections .-> G
    A -. schema, item counts, identity .-> A
    Q -. tokens, permits, queue .-> Q
    D -. index, timeout, lock .-> D
    W -. lease, deadline, retry .-> W
```

Gateways reject oversized bodies and excess connections before consuming app heap; the application knows tenant/roles and business cost; DB/queue/storage enforce final backstops. Never leave everything to an in-process rate limiter on one replica when running multiple instances.

## 3. Queries and pagination: limits beyond `limit`

### 3.1. Query budget

A contract for `GET /v1/orders` might specify:

| Parameter/aspect | Illustrative policy | Rationale |
|---|---|---|
| `limit` | Default 25; accepts 1 to 100. | Caps returned rows and serialization. |
| `cursor` | HMAC-signed cursor, bounded size and TTL; binds tenant/filter/sort. | Stops clients from tampering with pagination or crossing tenants. |
| `sort` | Only `createdAt` or `id`; always include a deterministic tie-breaker. | Prevents unindexed sorts and guarantees stable ordering. |
| `filter` | Field/operator allowlist; capped values, predicates, and AST depth. | Prevents arbitrary filters from becoming expensive scans. |
| Time range | E.g., max 90 days for interactive search. | Bounds scan span and result set. |
| Response bytes | E.g., max 1 MiB per page. | Prevents huge fields from defeating row caps. |
| DB timeout | E.g., 2 seconds for interactive reads. | Protects connection pools from bad queries. |
| Total pages/scans | Budgeted; require export job beyond threshold. | Prevents slicing one massive query into 100,000 pages. |

**Capping `limit=100` is not enough** when callers can pass `offset=10_000_000`. Most DBs still scan and discard millions of rows; running `COUNT(*)` for `totalElements` can also be prohibitively expensive.

### 3.2. Keyset/cursor pagination avoids deep-offset cost

With PostgreSQL and a matching index, paginate on a stable key tuple:

```sql
-- Illustrative index:
CREATE INDEX idx_orders_tenant_created_id
    ON orders (tenant_id, created_at DESC, id DESC);

-- Next page, when cursor carries last_created_at and last_id
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :page_limit_plus_one;
```

`:page_limit_plus_one` equals `limit + 1` to detect `hasNext` without a full-table `COUNT`; omit the cursor predicate on the first page. This uses PostgreSQL tuple-comparison syntax; adapt collation/null handling and indexing on other DB engines.

**Bind cursors to context.** Include `tenantId`, `filterHash`, `lastCreatedAt`, `lastId`, `expiresAt`, and schema version in the cursor payload; serialize and HMAC-sign it against tampering. Never embed sensitive plaintext in readable cursors, and never trust a cursor's tenant over the request's verified identity. Verify cursor matches the current filter/sort and tenant.

Keyset pagination does not yield a frozen snapshot across pages: concurrent inserts, deletes, or edits can shift items while paging. When consistent exports are needed, use snapshot/as-of conventions or an **export job** instead of stretching pagination across long transactions.

### 3.3. Bounding filter complexity

A search API might accept clean filters like:

```http
GET /v1/orders?status=PAID&createdAfter=2026-10-01T00:00:00Z&limit=25
```

Yet reject free-form filters packing 1,000 `OR`s, unbounded regexes, leading-wildcard patterns that defeat indexes, `IN` clauses with tens of thousands of IDs, or joins across unoptimized relations.

Practical rules:

1. Parse into a **strongly typed filter AST**, never concatenating raw user strings into SQL.
2. Allowlist fields, operators, depth, node count, `IN`-list size, date ranges, and sort keys. Validate decoded query strings, parameter counts, and URL length too.
3. Use **prepared statements**/ORM bind parameters; restrict projections and eliminate N+1 queries.
4. Enforce tenant/owner filters inside the DB query, never filtering in memory after loading everything.
5. Enforce `statement_timeout`, max rows/bytes, and review `EXPLAIN` plans on representative data volumes.
6. Offload large analytical scans to dedicated async jobs with quotas instead of holding long HTTP connections.

### 3.4. Java/Spring controller example for `limit`

```java
package example.orders.api;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.security.core.Authentication;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

@Validated
@RestController
@RequestMapping("/v1/orders")
class OrderQueryController {
    private final OrderQueryService service;

    OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    OrderPage list(
        @RequestParam(defaultValue = "25") @Min(1) @Max(100) int limit,
        @RequestParam(required = false) String cursor,
        Authentication authentication
    ) {
        // Service validates cursor, tenant/owner, filters, query deadline,
        // and fetches only limit + 1 rows using the proper index.
        return service.listVisibleOrders(authentication, limit, cursor);
    }
}
```

`OrderQueryService` and `OrderPage` are domain types to implement; this illustrates a **bounded entry point**. Validation annotations typically map invalid queries to 400; verify method-validation exception handling in your Spring Boot version. Do not assume `@Max` alone protects the DB: the service/repository must also bound complexity, tenant isolation, query timeouts, and response bytes.

**Caching** (ETag, `If-None-Match`, response caches) saves bandwidth yet does not cut compute if the server still runs expensive queries just to compute an ETag. Partition cache keys by user/tenant/scope to avoid data leaks.

## 4. Batches: bounding item counts, total cost, and atomicity

Batches cut HTTP round trips, yet one request can trigger thousands of DB writes and downstream calls. Example:

```http
POST /v1/orders/batches HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: c2e42f5f-f2a6-4cb6-8f7d-a0b6b1d0a908

{
  "operations": [
    {"orderId":"ord-1001","action":"CONFIRM"},
    {"orderId":"ord-1002","action":"CANCEL"}
  ]
}
```

### 4.1. Tight batch contract

| Rule | Example policy | Explanation |
|---|---|---|
| Total item count | 1–100. | Bounds CPU, memory, locks, and N+1 work. |
| Total request bytes | Max 256 KiB. | Prevents few items with bloated payloads/metadata. |
| Per-item cost | Weighted by action, e.g., CANCEL costs more than CHECK. | 100 items do not always cost the same. |
| Unique IDs | Reject duplicate IDs or define explicit coalescing rules. | Prevents conflicting operations on one order. |
| Permissions | Authorize **every `orderId`** by tenant/owner/scope. | A valid token does not grant access to all orders. |
| Contention | Cap concurrent batches/tenant and lock durations. | Prevents contention, deadlocks, and noisy neighbors. |
| Processing deadline | E.g., max 5 seconds for synchronous batches. | Never hold HTTP requests indefinitely. |
| Outcome model | Specify atomic/all-or-nothing vs. per-item explicitly. | Clients know how to retry safely and inspect partial state. |
| Idempotency | Keyed by principal/tenant + request fingerprint + TTL. | Timeout retries never duplicate mutations. |

**Idempotency-Key** must be checked atomically and bound to a canonicalized request fingerprint. Same key + same payload returns the prior result or job ID; same key + different payload must fail with a conflict error per contract, typically `409 Conflict`. Never rely on single-instance in-memory caches when multiple replicas can receive the same key concurrently.

### 4.2. Two distinct outcome policies

**Atomic batch:** All items share one DB transaction when operations reside in one database with bounded transaction time.

```text
validate every item
  -> reserve budget & idempotency key
  -> start transaction
  -> authorize and apply all
  -> commit OR rollback all
  -> return one result
```

If a batch touches external services (payments/email), **never assume** one DB transaction provides cross-network atomicity. Use outboxes, sagas, compensations, or async batches per domain design; never hold a DB transaction open waiting on external APIs.

**Per-item results:** Explicitly allow partial success under a clear contract, e.g., HTTP `200 OK` with per-item statuses:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"orderId":"ord-1001","status":"APPLIED"},
    {"orderId":"ord-1002","status":"REJECTED","reason":"not_allowed"}
  ]
}
```

A single HTTP status on a **batch endpoint** cannot express mixed item outcomes. `207 Multi-Status` can be used intentionally, though it originates from WebDAV and does not fit every REST API automatically. When using `200` with `results`, document partial-success and retry semantics in OpenAPI. **Never blindly retry the whole batch** once some items committed unless per-item or batch idempotency guarantees safety.

When total cost exceeds synchronous budgets, reject immediately or return `202 Accepted` and hand off to a controlled batch job. Never silently split into hundreds of hidden requests/transactions that mislead clients about atomicity.

### 4.3. Java Bean Validation for item count

```java
package example.orders.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

record Operation(
    @NotBlank String orderId,
    @NotNull Action action
) { }

enum Action { CONFIRM, CANCEL }

record BatchRequest(
    @NotEmpty @Size(max = 100)
    List<@Valid Operation> operations
) { }

@RestController
class BatchController {
    private final BatchService batches;

    BatchController(BatchService batches) {
        this.batches = batches;
    }

    @PostMapping("/v1/orders/batches")
    @ResponseStatus(HttpStatus.OK)
    BatchResult apply(
        @Valid @RequestBody BatchRequest body,
        @RequestHeader("Idempotency-Key") String key
    ) {
        // Service must verify identity/tenant, per-item authz,
        // request fingerprint, quota, deadline, atomicity, and retries.
        return batches.apply(body, key);
    }
}
```

`BatchService` and `BatchResult` are domain types. `@Size(max=100)` runs **only after reading and deserializing the body**: still enforce body-byte caps at the reverse proxy/HTTP server and parser nesting/depth caps to block JSON bombs before validation.

For heavy side effects, use per-item idempotency keys or operation IDs per contract; DB unique constraints and outboxes act as the final safeguard on worker redelivery.

## 5. Uploads: bounding before, during, and after reading files

Uploads consume more than bandwidth. They stress RAM, temp directories, object storage, I/O, CPU for virus scanning, image/video transcoding, and disk quotas. A 10 MiB compressed archive can unpack to tens of GiB; a 10 MiB JSON/CSV can pack millions of items or dangerous formulas.

### 5.1. Mandatory defense layers

| Layer | What to enforce | Risk if skipped |
|---|---|---|
| Gateway/load balancer | Preliminary `Content-Length`, actual bytes received, request timeout, concurrent uploads. | Entire body hits app heap/disk before app rejects it. |
| HTTP container/multipart parser | Max multipart request/file size, part count, memory threshold, temp directory. | Parser spools gigabytes to disk before reaching controller. |
| Application | User/tenant quota, file type, size, checksum, decoded image/CSV/ZIP limits. | HTTP-valid file causes DoS during processing. |
| Storage | Max object size, lifecycle/TTL, namespace, encryption, scan/quarantine. | Unbounded storage growth; unscanned files served to users. |
| Post-processing | CPU/memory/time budgets for decompression, decoding, thumbnails, antivirus. | One tiny file crashes workers. |
| Download/result | Authorization, signed URL TTL, response size, safe `Content-Disposition`. | Cross-tenant file leaks or private data exposure. |

Checking **`Content-Length` alone is insufficient**: the header may be omitted (chunked transfer) or misrepresent decompressed size. Measure **actual bytes read**; for compressed inputs, cap both decompressed bytes and expansion ratio. When libraries auto-decompress, enforce limits at the layer seeing **post-decompression** bytes.

Illustrative product-image upload policy:

- Max 20 MiB per file, 24 MiB per multipart request, max 2 files/request.
- Accept JPEG/PNG/WebP verified by **file magic bytes/real decoder**, not just file extension or client `Content-Type`.
- Decoded images capped at 40 megapixels and 100 MiB working memory; scan/quarantine before publishing.
- Max 5 concurrent uploads and 2 GiB stored bytes per tenant; auto-clean temp/quarantine files past TTL.
- Expire incomplete uploads at deadline; retries use checksums and upload sessions/idempotency without creating duplicate objects.

**Never use `MultipartFile.getOriginalFilename()` directly as a storage path.** Prevent path traversal (`../`), path separators, and control characters; generate random object keys or internal IDs, keeping sanitized original names only as metadata.

### 5.2. Multipart limits in Spring Boot

```yaml
# application.yml, Spring Boot 3 / Spring MVC
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 24MB
      file-size-threshold: 0B
```

This configures the **Servlet multipart parser**, not every content type (such as `application/octet-stream` or JSON). Proxies/ingress still need earlier byte limits, and the app needs user/tenant quotas, content checks, and deadlines. `file-size-threshold: 0B` spools multipart parts to disk early as supported by the container: monitor temp directory capacity. Error reporting for `MaxUploadSizeExceededException` and rejection timing vary across containers; test in your actual deployment environment.

Controller accepting uploads into **staging** only:

```java
package example.uploads.api;

import java.io.IOException;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
class UploadController {
    private final UploadService uploads;

    UploadController(UploadService uploads) {
        this.uploads = uploads;
    }

    @PostMapping(path = "/v1/uploads",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadReceipt> create(
            @RequestPart("file") MultipartFile file,
            Authentication authentication) throws IOException {

        if (file.isEmpty() || file.getSize() > 20L * 1024 * 1024) {
            throw new UploadSizeViolation();
        }

        // Service reserves quota atomically, streams to quarantine,
        // verifies actual bytes, scans content, and stores tenant metadata.
        UploadReceipt receipt = uploads.stageAndScan(file, authentication);
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

`UploadService`, `UploadReceipt`, and `UploadSizeViolation` are domain types to implement. `file.getSize()` is only a secondary check **after the multipart parser ran**; limits must exist before the controller, and the service must verify read bytes, checksum/content type, quota, authz, and failures. Return `201 Created` only when the resource exists per promised semantics; if scanning runs asynchronously, return `202 Accepted` with a status resource rather than claiming the file is already published.

### 5.3. Bounded stream copying independent of declared size

A copy helper enforcing **actual bytes read** from a stream. This is a low-level primitive to wrap inside a service managing temp/quarantine paths, permissions, and cleanup:

```java
package example.uploads.service;

import java.io.*;
import java.nio.file.*;

public final class BoundedCopy {
    private BoundedCopy() { }

    public static long copy(InputStream source, Path destination,
                            long maxBytes) throws IOException {
        if (maxBytes < 0) throw new IllegalArgumentException("maxBytes");
        long copied = 0;
        byte[] buffer = new byte[8192];
        boolean created = false;

        // CREATE_NEW: never overwrite existing objects; caller supplies safe path.
        try (OutputStream out = Files.newOutputStream(
                destination, StandardOpenOption.CREATE_NEW)) {
            created = true;
            int read;
            while ((read = source.read(buffer)) != -1) {
                // Avoid long overflow; stop before writing past limit.
                if (read > maxBytes - copied) {
                    throw new IOException("upload_limit_exceeded");
                }
                out.write(buffer, 0, read);
                copied += read;
            }
        } catch (IOException | RuntimeException ex) {
            // Delete only if this call actually opened and created the file.
            // CREATE_NEW may fail because destination already exists; do not delete it.
            if (created) {
                try {
                    Files.deleteIfExists(destination);
                } catch (IOException cleanupFailure) {
                    ex.addSuppressed(cleanupFailure);
                }
            }
            throw ex;
        }
        return copied;
    }
}
```

Callers must supply an isolated, generated path inside a controlled directory; enforce byte caps at the HTTP layer **before streaming to memory or disk**. `copy` does not bound wall-clock time, concurrent uploads, malware scanning, tenant quotas, or compression ratios; those guards belong in HTTP, scheduler, and service layers.

### 5.4. Large uploads directly to object storage

For very large files, the API can manage **upload sessions** issuing short-lived presigned URLs directly to object storage:

1. `POST /v1/upload-sessions`: authorize, reserve quota, assign object key, max bytes, allowed type, checksum, and TTL.
2. Client uploads directly to storage under signed conditions/headers; parts/chunks have bounded size and count.
3. `POST /v1/upload-sessions/{id}/complete`: backend verifies the object actually exists, checks byte size/checksum/metadata and ownership, then scans/quarantines.
4. Only after passing scanning and validation does state move to `AVAILABLE`; on failure or expiration, abort multipart uploads and clean up incomplete parts.

**Presigned URLs do not automatically enforce every constraint.** Size/type/checksum enforcement varies across presigned PUTs, POST policies, and multipart uploads depending on the provider. Design for your actual storage semantics and **re-verify on completion**; restrict permissions so clients cannot overwrite or alter objects after verification. Never let user-supplied URLs drive server-side fetches without SSRF protections.

## 6. Long jobs: respond quickly over HTTP and manage the job lifecycle

A 3-minute export **should not** hold a user's HTTP connection open for 3 minutes, tying up threads/connections/transactions and risking proxy timeouts. The standard pattern creates a **job resource** executed by budgeted workers.

### 6.1. REST contract for jobs

Client submits:

```http
POST /v1/report-jobs HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 01935f4b-6a03-7f17-81f2-41a3503018b0
Content-Type: application/json

{
  "type": "ORDERS_EXPORT",
  "from": "2026-11-01",
  "to": "2026-11-15",
  "format": "CSV"
}
```

Once validated and **durably enqueued**, the server responds:

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-72e4
Retry-After: 3
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-72e4",
  "state": "QUEUED",
  "statusUrl": "/v1/report-jobs/job-72e4"
}
```

`202 Accepted` confirms acceptance for processing, **not guaranteed success**. `Location` points to the status resource, and `Retry-After` suggests when the client should poll next. Never return `200 OK` with fake export data before completion.

Client polls:

```http
GET /v1/report-jobs/job-72e4 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "job-72e4",
  "state": "SUCCEEDED",
  "createdAt": "2026-11-18T09:30:00Z",
  "finishedAt": "2026-11-18T09:31:42Z",
  "result": {
    "href": "/v1/report-jobs/job-72e4/result",
    "expiresAt": "2026-11-19T09:31:42Z"
  }
}
```

The result endpoint must authenticate/authorize **the same tenant and read permissions** before streaming or issuing a short-lived signed download URL. Never expose permanent public URLs. Once results expire, define `404`/`410 Gone` per retention policy; never treat an old URL as proof of ownership.

### 6.2. State machine and cancellation

```mermaid
stateDiagram-v2
    [*] --> QUEUED: accept + reserve
    QUEUED --> RUNNING: worker lease
    QUEUED --> CANCELED: cancel before start
    RUNNING --> SUCCEEDED: commit result
    RUNNING --> FAILED: terminal failure / exhausted retries
    RUNNING --> CANCEL_REQUESTED: owner cancel
    CANCEL_REQUESTED --> CANCELED: worker checks cancellation
    CANCEL_REQUESTED --> SUCCEEDED: finished before cancel took effect
    RUNNING --> QUEUED: lease expires + retry (bounded)
    SUCCEEDED --> EXPIRED: retention TTL
    FAILED --> EXPIRED: retention TTL
    CANCELED --> EXPIRED: retention TTL
    EXPIRED --> [*]: cleanup
```

For `POST /v1/report-jobs/{id}/cancel` or `DELETE /v1/report-jobs/{id}`, clarify contract semantics: **requesting cancellation** does not guarantee the worker has stopped or side effects rolled back. Cancellation takes effect only when workers poll cancel flags and abort safely. Return `409 Conflict` on invalid transitions if contracted, and define idempotent retry behavior for cancel calls.

### 6.3. Admission, queue, and worker budgets

Illustrative policy:

| Scope | Example limits |
|---|---|
| Per tenant | Max 5 `QUEUED` jobs and 2 `RUNNING` jobs. |
| Cluster-wide | Max 500 queued jobs, 40 concurrent running jobs. |
| Queue wait | Expires if queued > 30 minutes, with a clear failure code. |
| Execution time | 10-minute wall-clock deadline plus dedicated CPU/DB query budget. |
| Output | Max 100 MiB, 24-hour retention, lifecycle cleanup. |
| Transient failures | Bounded retries with exponential backoff + jitter, capped count and total deadline. |
| Idempotency | Bound to key + request fingerprint + tenant/subject; matching retries return the same job. |

Quota checks and job insertion must be **atomic**: if two concurrent requests both see “1 tenant slot left,” they must not both exceed the cap. Use DB transactions with row locks, atomic Redis/DB counters, or partitioned queue admission; verify consistency and crash recovery.

**Never return `202` before durable persistence/enqueue**, or restarts right after the response lose the job. With an outbox, persist job and outbox event in one transaction so a publisher relays to the queue; workers must be idempotent against duplicate delivery, backed by storage unique constraints against double side effects.

Workers should enforce:

- **Lease/visibility timeouts** with heartbeats and fencing tokens/attempt numbers so stale and new workers never both commit.
- **Classified retries:** network/`503` failures can retry boundedly; bad inputs/permission errors are terminal and never retried infinitely.
- **Per-step deadlines, cancellation checks, and checkpoints** for big jobs; never hold DB transactions open for minutes.
- **Fair scheduling** across tenants/priorities and downstream concurrency caps so one tenant cannot monopolize all workers.
- **Retention/cleanup** for statuses, outputs, temp files, incomplete multiparts, and idempotency records.
- **Observability:** queue wait, active count, wall time, retries, cancel latency, output bytes, and tenant budget usage (without logging sensitive data).

When queues are full, return an explicit **rejection response** with error code and retry guidance—never return `202` and pile work into an unbounded queue.

### 6.4. Java/Spring: job creation endpoint

```java
package example.reports.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import java.net.URI;
import java.time.LocalDate;

record ReportRequest(
    @NotNull LocalDate from,
    @NotNull LocalDate to,
    @NotNull String format
) { }

@RestController
@RequestMapping("/v1/report-jobs")
class ReportJobController {
    private final ReportJobService jobs;

    ReportJobController(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @PostMapping
    ResponseEntity<JobAccepted> create(
            @Valid @RequestBody ReportRequest body,
            @RequestHeader("Idempotency-Key") String key,
            Authentication authentication) {

        // enqueue must validate from<=to, max date range, format allowlist,
        // scope/tenant, cost quota, queue capacity, atomic idempotency,
        // and durable persistence before returning.
        JobAccepted job = jobs.enqueue(authentication, key, body);

        return ResponseEntity.accepted()
            .location(URI.create("/v1/report-jobs/" + job.id()))
            .header(HttpHeaders.RETRY_AFTER, "3")
            .cacheControl(CacheControl.noStore())
            .body(job);
    }
}
```

`ReportJobService` and `JobAccepted` are domain interfaces to implement; queuing and transaction details depend on infrastructure. Simply invoking in-process `@Async` and returning `202` loses jobs on restart and lacks durable idempotency/quotas. `@Async` works for lightweight tasks, but **is not a durable job queue**.

Validate date ranges before reserving quota: a 10-year report should be rejected or routed to an appropriately budgeted job class. Once created, clients poll at guided intervals; **rate-limit the status polling endpoint too** so jobs do not trigger thousands of polls per second.

## 7. Backpressure and HTTP handling when limits are exceeded

Limits work well only when errors clearly tell clients whether to **fix the request**, **try later**, or **stop**.

| Condition | Typical HTTP status | Client behavior |
|---|---|---|
| Malformed/out-of-range query parameter or cursor | `400 Bad Request` | Fix request; do not retry unchanged. |
| Unauthenticated / unauthorized resource access | `401 Unauthorized` / `403 Forbidden` | Fix auth/permissions; never “retry” around access rules. |
| Body/upload exceeds limit | `413 Content Too Large` | Shrink payload or split using supported protocol. |
| Unsupported media type | `415 Unsupported Media Type` | Switch media type/format. |
| Valid JSON violating business rules (e.g., invalid batch) | `422 Unprocessable Content` if contracted | Fix business inputs/preconditions. |
| Same idempotency key with different payload | `409 Conflict` | Never reuse a key for a new intent. |
| User/tenant rate or quota exceeded | `429 Too Many Requests` | Back off per `Retry-After`/quota schedule; never rotate keys to evade. |
| Cluster-wide system/queue temporary overload | `503 Service Unavailable` | Bounded retries after suggested wait; circuit break. |
| Proxy/gateway timed out waiting on upstream | `504 Gateway Timeout` | Check status/idempotency before retrying writes. |
| Async job accepted successfully | `202 Accepted` | Poll status resource; not yet complete. |

Codes must align with server role and API contract: `408 Request Timeout` means the server did not finish receiving the request in time and **should not** represent DB query timeouts. `429` (RFC 6585) fits caller quota exhaustion; `503` fits system-wide lack of capacity. `413` may carry `Retry-After` if a limit is transient, yet clients must not blindly resend oversized files unchanged.

Example rate/quota response using Problem Details (RFC 9457):

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/quota-exceeded",
  "title": "Workload limit exceeded",
  "status": 429,
  "detail": "Tenant query budget exceeded for the current window.",
  "retryAfterSeconds": 30
}
```

`Retry-After: 30` gives seconds (or an HTTP-date); it is a **wait hint**, not a guarantee of admission in 30 seconds under contention. If emitting `RateLimit` headers per your chosen spec, define units and windows explicitly; **never** expose tokens or another tenant's quota details.

### 7.1. Spring: mapping limit errors

Example using Spring Framework 6 `ProblemDetail`:

```java
package example.common.api;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class ResourceLimitAdvice {

    @ExceptionHandler(TenantQuotaExceeded.class)
    ResponseEntity<ProblemDetail> quota(TenantQuotaExceeded ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.TOO_MANY_REQUESTS,
            "Resource usage temporarily exceeded allocated budget");
        p.setTitle("Quota exceeded");
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .header(HttpHeaders.RETRY_AFTER, "30")
            .cacheControl(CacheControl.noStore())
            .body(p);
    }

    @ExceptionHandler(QueueCapacityExceeded.class)
    ResponseEntity<ProblemDetail> queueFull(QueueCapacityExceeded ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "System cannot accept additional work right now");
        p.setTitle("Capacity exhausted");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header(HttpHeaders.RETRY_AFTER, "10")
            .body(p);
    }
}
```

`TenantQuotaExceeded` and `QueueCapacityExceeded` are internal exceptions to define; this mapping is illustrative. `413` errors at gateways or Servlet multipart parsers often fire **before controllers/advice**, so configure matching error handling at the gateway and container layers too. If connections drop before Problem Details arrives, edge limits, logs, and metrics still need to capture them.

### 7.2. Retries must not amplify overload

On `429`/`503`, clients should use **exponential backoff with jitter**, honor `Retry-After`, and cap retry count and overall deadline. For batch/job/upload `POST`s, preserve the same **`Idempotency-Key`**/upload session ID for the same intent. After a timeout, never assume the server did not write data: query job/status/idempotency records before resending.

```text
request -> 503 -> wait with jitter -> retry at most N times
         \-> deadline exceeded -> surface a controlled failure

POST creates job -> client timeout -> GET known status / retry with SAME key
                                   -> same job id, never duplicate work
```

Separate input errors (`400`/`413`/`422`), which should not retry unchanged, from transient errors (`429`/`503`), which may retry boundedly. Never let gateway, client, and worker each multiply retries independently into hundreds of calls.

## 8. Multitenancy, security, and resource fairness

### 8.1. Choosing the right quota unit

APIs serve multiple tenants, users, API keys, and plans:

- **Per-tenant** prevents one customer from consuming excessive capacity even with many tokens.
- **Per-user/client** prevents one user from starving teammates inside a tenant.
- **Per-IP** helps curb unauthenticated abuse, though it penalizes shared NATs and can be bypassed via proxies; never use IP alone for authorization or business quotas.
- **Per-resource class** separates cheap GETs from batch writes, uploads, and heavy report jobs.
- **Global pools** keep aggregate load within DB, queue, and object-storage capacity.

Derive identity from the **verified security context**, never trusting `tenantId` from request bodies, query params, or self-asserted headers. When gateways pass identity headers, block external callers from spoofing them via authenticated links/trusted proxy rules. Enforce quotas across all replicas using shared atomic primitives.

### 8.2. Preventing budget evasion by splitting requests

A customer might split a 10,000-item batch into 100 batches of 100 items. **Per-request caps still need per-window cost quotas.** Likewise, users can page to page 100,000, spawn thousands of jobs, or upload many small files to exhaust storage.

Enforce “accepted + queued + running cost” per tenant and endpoint. For jobs, **reserve** budget at enqueue, **release/settle** on success/failure/cancel per policy, and run **reconciliation** when workers crash or messages redeliver. Incrementing counters only on completion lets thousands of queued jobs blow past budgets.

### 8.3. Data protection and integrity

- Batch items, file uploads, job statuses, and outputs all require **object-level authorization** and tenant isolation.
- Never leak cross-tenant object existence through inconsistent `403`/`404` responses; apply a uniform visibility policy.
- Untrusted uploads must undergo content inspection, file-type verification, malware scanning, and post-decode size checks; guard against zip slip, path traversal, CSV formula injection, and XXE as applicable.
- Never interpolate query filters/sorts into raw SQL, never let report jobs read out-of-scope data, and never serve private objects via unbounded public URLs.
- Never log raw files, tokens, PII, or sensitive query parameters; keep metric labels low-cardinality.
- Quotas never replace authorization: an in-quota request can still be `403`, and an over-quota admin request must not automatically bypass limits unless explicitly governed.

### 8.4. Client-to-downstream deadlines

Illustrative time budget:

```text
Client deadline:                  5.0 s
  Gateway ingress/TLS/dispatch:   0.5 s
  API validation/auth:            0.2 s
  DB query timeout:               2.0 s
  Downstream call timeout:        1.0 s
  Serialization + network slack:  1.3 s
```

In practice operations are not always strictly sequential; configure timeouts matching your actual call graph and propagate **remaining deadline** downstream. Never set 30-second downstream timeouts when the client waits only 5 seconds, leaving zombie tasks holding resources after client abort. Propagate cancellation where libraries support it, while **never** assuming a TCP disconnect automatically rolls back DB transactions.

## 9. Realistic testing: limits must hold under contention

A unit test for `@Max(100)` does not prove DoS resilience. Test from gateway/parsers down to the database, distributed quotas, and workers.

### 9.1. Test case matrix

| Category | Input / scenario | Expectation |
|---|---|---|
| Query | `limit=0`, `limit=101`, tampered tenant/filter cursor. | 400; no heavy DB query executed. |
| Query | Very deep `offset` or 1,000-`OR` filter. | Rejected per contract or routed to job; no unbounded DB scan. |
| Query | `limit=100` with oversized fields. | Response bytes/projection bounded; no heap exhaustion. |
| Query | DB slower than deadline, missing index. | Bounded timeout, connections released, metric recorded. |
| Batch | 0, 100, 101 items; oversized body. | Item count and byte caps enforced at the right layers. |
| Batch | Duplicate IDs, one item from another tenant. | Rejected/partial per contract; zero unauthorized side effects. |
| Batch | Two concurrent POSTs with same `Idempotency-Key`. | Applied once; returns same result/job, no double charge. |
| Batch | Timeout after DB commit before response. | Retry with same key never duplicates side effects. |
| Upload | Chunked upload lacking `Content-Length`, >20 MiB stream. | Rejected by actual byte count; temp files cleaned. |
| Upload | 2 MiB zip unpacking to 10 GiB; oversized pixel dimensions. | Blocked post-decode, quarantined, no OOM. |
| Upload | Filename `../../secret`, spoofed MIME, virus payload. | No traversal; unscanned file never published. |
| Upload | Multiple aborted uploads. | Concurrency/storage quotas and TTL cleanup work. |
| Job | 6 queued jobs/tenant; cluster queue full. | Proper 429/503; never returns fake `202`. |
| Job | Worker crashes post-commit, lease expires and retries. | Idempotency, fencing/checkpoints prevent double commit. |
| Job | Cancel while RUNNING racing with SUCCEEDED. | Deterministic state transition; never claims canceled if succeeded. |
| Job | Client polls every 10 ms. | Poll quota/backoff protects status DB. |
| Tenant | 20 replicas accepting at remaining limit boundary. | Atomic quota; no race-induced overshoot. |
| Resilience | Exhausted DB pool, downstream 503, lagging worker queue. | Backpressure, bounded retries, zero resource leaks. |
| Security | Valid token reading another tenant's job/file. | 403/404 per policy; zero result leakage. |

### 9.2. MockMvc verification example

Using Spring MVC + Bean Validation and a real security filter chain to verify `limit` rejection:

```java
// Test skeleton with @SpringBootTest + @AutoConfigureMockMvc.
// Assumes test user and mocked OrderQueryService are configured.
@Test
void rejectsOversizedPageBeforeRunningQuery() throws Exception {
    mockMvc.perform(get("/v1/orders")
            .param("limit", "101")
            .with(jwt()))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(orderQueryService);
}
```

Here `jwt()` comes from `spring-security-test` and creates a mock `Authentication` for unit/integration policy tests—**it does not verify real JWT signatures**. Test validators, sessions, and authorization separately against real security settings. For batches, run parallel requests against real test DB/Redis instances to prove quota/idempotency hold under races; in-memory mocks prove nothing about multi-replica safety.

### 9.3. Performance and chaos tests

Build load profiles separating **light GETs**, **heavy filters**, **batch writes**, **uploads**, **job enqueues**, **job execution**, and **status polls**. Measure p50/p95/p99 latency, queue wait, rejection counts, peak memory, CPU, DB rows scanned, lock waits, transaction duration, temp multipart bytes, storage, and job retries. A well-protected system under overload may emit more `429`/`503`s while keeping **accepted-request latency within budget**; never optimize solely for maximum 2xx percentage.

Run chaos drills: kill a worker post-commit, disconnect the Redis quota store, slow object storage, fill queues, drop client uploads mid-stream, send unbounded chunked bodies, and restart multiple replicas simultaneously. Verify zero lost accepted jobs, zero duplicate side effects, working cleanup, and non-negative/non-exceeded quotas. Enforce fail-closed behavior on sensitive operations when quota or authorization checks fail; low-risk endpoints may degrade only per explicit policy, **never defaulting to allow** when state stores fail.

## 10. Design and implementation exercises

### Exercise 1 — Search API budget

`GET /v1/orders` supports date, status, and customer filters plus sorting over 50 million orders and 200 tenants. Design OpenAPI parameters, default/max limit, signed cursor, filter/sort allowlists, indexes, and timeouts. Explain why `limit=100` fails under deep offsets or `COUNT(*)`. Build a test matrix for tampered cursors and cross-tenant reads.

### Exercise 2 — Partial-result batch

Design `POST /v1/orders/batches` capped at 100 operations and 256 KiB. Specify atomic vs. per-item boundaries, `200`/`202`/`409`/`413`/`429` mappings, and `Idempotency-Key` semantics. Prove two concurrent POSTs with the same key run only once; propose DB state persistence and post-commit timeout handling.

### Exercise 3 — Safe uploads

Design multi-tenant 20 MiB image uploads supporting direct-to-object-storage. Detail every guard: gateway bytes, multipart limits, upload session TTL, presigned policies, checksums, MIME sniffing, pixel caps, scan/quarantine, tenant storage quotas, complete/abort, and cleanup. Test a tiny ZIP that unpacks huge and identify which layer blocks it.

### Exercise 4 — 10-minute report jobs

Design `POST /v1/report-jobs`, `GET /v1/report-jobs/{id}`, cancellation, and result downloads. Cap tenants at 5 queued and 2 running jobs, and cluster at 40 running jobs. Provide the state machine, durable enqueue, leases, retries, backoff, cancellation, and idempotency. Explain why `202 Accepted` differs from “completed.”

### Exercise 5 — Load test and overload behavior

Simulate 1,000 concurrent clients: 70% light GETs, 20% batches, 10% export jobs. Define per-tenant and global budgets, request cost model, `429`/`503`/`Retry-After`, circuit breakers, and SLO verification. Include Redis outage and worker post-side-effect crash cases proving no fail-open and no duplicates.

### Self-check questions

1. Does a 100 requests/minute rate limit protect against `limit=1_000_000`? Why or why not?
2. Why cannot `Content-Length` be the sole upload size limit?
3. Why does a 100-item batch limit still need a total byte cap and cost quota?
4. Can a DB transaction wrap external email/payment services to make a batch atomic?
5. Does `202 Accepted` mean a job completed successfully?
6. If a worker crashes after committing and the queue redelivers the message, how do you prevent duplicate side effects?
7. Why can IP-based rate limiting unfairly block multiple users behind NAT?
8. When should an endpoint return `429`, `503`, or `413`?
9. Why must jobs cap status polling, status storage, and output TTLs?
10. What hazard remains in a file upload that passes size limits yet holds a 500-megapixel image?

**Pass criteria:** Every endpoint defines **size/complexity thresholds**, **identity-based quotas**, **concurrency/deadlines**, **HTTP error contracts**, **idempotency and data lifecycles**, **authorization**, and tests for limit breaches, races, and failures. One rate-limit number alone is never enough.

## 11. Summary and references

For **queries**, bound page size, filter cost, rows/bytes, offsets, and DB timeouts; for **batches**, bound items/bytes/cost and clarify atomicity/idempotency; for **uploads**, block bytes from gateway through parsers, scan/quarantine, and manage storage/cleanup; for **long jobs**, return `202` after durable enqueue and manage queues, workers, leases, cancellation, retries, and retention. These controls integrate with authentication, authorization, OpenAPI contracts, resilience, and testing across the REST API.

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 202, 400, 413, 503, 504, methods, and headers.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — 429 Too Many Requests.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — standardized error bodies.
- [OWASP API Security Top 10 (2023): Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/) — API cost limits.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — file types, sizing, storage, and content inspection.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — defending against resource exhaustion.
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html) — Bean Validation.
- [Spring Boot — Multipart Support](https://docs.spring.io/spring-boot/reference/web/servlet.html) — Servlet multipart configuration.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — `ProblemDetail` and exception handling.
