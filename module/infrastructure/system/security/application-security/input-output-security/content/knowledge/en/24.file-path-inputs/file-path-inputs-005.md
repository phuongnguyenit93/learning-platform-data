# Size, File Count, and Quota Limits

## Purpose and Scope

File uploads represent an ingestion flow for untrusted data that can simultaneously consume multiple resource types: bandwidth, memory, CPU, temporary disk space, object storage, database metadata, scanning queues, and file-processing capacity. Limiting individual file sizes alone is insufficient. A single request can contain thousands of tiny files; one user can send multiple concurrent requests; a small archive can decompress into massive data; or a size-compliant file can cause an image/PDF parser to consume excessive CPU and RAM.

Limits must be designed across multiple dimensions: total request size, per-file size, files per request, total file count and storage capacity per user/tenant, active concurrent uploads, ingestion rate, post-decompression size, and content-processing budgets. Limits must be enforced consistently across the gateway, application, storage, and processing workers.

This lesson belongs to the **File and path input** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving applications, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. For file inputs, the objective is to prevent uploads from exhausting resources, exceeding quotas, creating uncontrolled duplicates, or monopolizing workers/storage, while maintaining quota integrity under concurrent uploads and retries.

Core principles:

- Enforce limits across multiple layers and measure actual bytes rather than trusting client-declared sizes.
- Distinguish limits for a single request, a single file, a user/tenant, and the entire system.
- Account for in-progress uploads, temporary files, derived artifacts, and decompressed data in the appropriate budgets.
- Use atomic reservation/quota accounting so concurrent uploads cannot exceed limits.
- Release reservations and temporary files when uploads fail, are cancelled, or expire.
- Fail early when limits are exceeded; never wait until the entire file is written or extracted before checking.

## 1. Necessary Limit Layers

An upload system generally requires multiple independent limits. Do not collapse everything into a single `maxUploadSize`.

| Limit | Measurement Scope | Risk Controlled |
| --- | --- | --- |
| Request body limit | Total bytes of the entire HTTP request, including multipart boundaries/headers and all parts | Oversized requests exhaust network buffers, memory, or parsers. |
| Per-file size | Actual bytes of each individual file | A single file is too large. |
| Files per request | Number of file parts in one request | Many tiny files pressure parsers, metadata, and scanning. |
| Aggregate upload size | Total file bytes in one request or batch | Multiple moderate files add up to a large payload. |
| User/tenant storage quota | Total used bytes plus reserved bytes | One principal consumes all storage. |
| File-count quota | Number of stored or in-flight objects per user/tenant | Millions of tiny files strain metadata, listing, and backups. |
| In-flight upload limit | Number of active uploads/sessions | Many concurrent uploads exhaust connections, file descriptors, and temp storage. |
| Rate limit | Bytes/files/requests over a time window | Continuous uploads cause overload or abuse. |
| Expanded-size limit | Bytes after decompression or conversion | Archive bombs, decompression bombs, and files with huge logical sizes. |
| Processing budget | CPU, RAM, wall-clock time, pixel/page/record counts | Parsers or converters consume excessive resources. |

Limits must have explicit units. Use bytes (not characters) for sizes; specify decimal MB versus binary MiB; avoid ambiguous configuration names like `maxSize=10`. Names such as `maxFileBytes`, `maxRequestBytes`, `maxFilesPerRequest`, and `tenantStorageQuotaBytes` are easier to review.

### 1.1. Request Limits Differ from File Limits

Multipart requests carry overhead: boundaries, part headers, text fields, and multiple files. If the per-file limit is 10 MiB but 100 files are allowed, the request body can be far larger. Conversely, a request limit set too low can reject a valid batch even though every individual file is within bounds.

Settings must remain mathematically consistent:

- `maxRequestBytes` must accommodate the maximum file count plus reasonable overhead.
- `maxAggregateFileBytes` must not exceed the request budget after subtracting overhead.
- `maxFileBytes` must not exceed the aggregate limit.
- Gateway/proxy limits must not unexpectedly sit lower than the API contract; otherwise clients receive inconsistent errors depending on routing.

For example, an endpoint might permit up to 5 files, 8 MiB per file, 20 MiB total files, and a 21 MiB request body to leave room for multipart overhead. These figures are illustrative; products must choose values based on file types, infrastructure capacity, and business needs.

### 1.2. File Count Matters Just as Much as Byte Count

Many very small files can still generate:

- Numerous metadata rows, object keys, and permission records.
- Repeated antivirus/content scanner invocations.
- Exhaustion of file descriptors and filesystem operations.
- Numerous thumbnail/preview/conversion jobs.
- High listing, backup, replication, and retention costs.

Therefore, bound the file count per request, total files per user/tenant, pending-scan file count, and concurrent processing jobs. Never limit total bytes alone.

## 2. Measuring Size Properly

### 2.1. Do Not Trust `Content-Length` or Client Metadata

Clients can declare inaccurate `Content-Length`, multipart part headers, or file metadata. With transfer encoding or streaming requests, the total body length may also be unknown upfront. The server must count actual bytes while reading the stream.

Rules:

- Configure the HTTP server/proxy to limit total request body size at the framing layer.
- Configure the multipart parser with separate limits for total request size, part count, header bytes, and individual file parts.
- Count actual bytes in the stream while writing; halt immediately upon exceeding `maxFileBytes` or `maxAggregateFileBytes`.
- Never use client-sent `File.size` in JSON as the authoritative quota figure.
- Verify size after receiving all bytes and before transitioning the file to a ready state.
- For compressed formats or archives, also account for post-decompression/conversion size.

`Content-Length` is useful for rejecting early when a valid header already exceeds the request limit, yet actual bytes must still be counted. If the header is missing, falsified, or the body is streamed, limits must operate identically.

### 2.2. Multipart Parsers Also Need Bounds

File payloads are not the only part consuming resources. Multipart requests can contain numerous text fields, huge part headers, or excessive part counts. Parser configuration must limit:

- Total request bytes.
- Total part count and file part count.
- Text field count and per-field size.
- Part header length and filename parameter length.
- Individual file size and aggregate file bytes.
- Request receive duration and idle timeouts between chunks.

Never parse the entire multipart body into RAM before checking sizes. Prefer a streaming parser writing to a quota-bound temporary area, applying backpressure and aborting immediately when limits are exceeded.

### 2.3. Count Bytes After Serialization/Conversion

For server-generated artifacts such as thumbnails, PDF previews, transcoded videos, or normalized images, output size can differ from the original file. Storage quotas should charge actual bytes of persisted objects; processing quotas should account for both input and temporary outputs during execution.

Do not assume output images are always smaller than input images or optimized PDFs are always smaller than originals. Enforce dedicated output limits at each conversion step and abort if budgets are exceeded.

## 3. Designing Quotas per User, Tenant, and System

Quotas answer who is allowed to occupy how many resources over a time window or across the entire data lifecycle. A multi-tenant system typically requires quotas at several tiers:

| Scope | Example Quota | Purpose |
| --- | --- | --- |
| Request | 20 MiB and max 5 files | Bounds a single upload operation. |
| User | 500 MiB and 2,000 stored files | Prevents one user from exhausting the tenant's share. |
| Tenant/workspace | 50 GiB and 100,000 files | Caps total customer resources. |
| Organization/account | Total capacity across workspaces | Enforces contract or billing limits. |
| System | Storage budget, ingest rate, queue depth | Protects platform-wide capacity. |

Quotas can track total capacity, object count, pending-processing capacity, concurrent uploads, hourly/daily upload rates, or total retained storage. Clearly define what counts: active files, quarantined files, soft-deleted files, older versions, thumbnails, previews, archive expansions, and backups.

### 3.1. Used Capacity and Reserved Capacity

Checking only `used_bytes < quota_bytes` before an upload lets multiple concurrent requests see available space and all write simultaneously. The result exceeds the quota even though each individual request passed the check.

Example: a tenant has 10 MiB remaining; two concurrent requests each want to write 8 MiB. If both read `used=90 MiB` against a 100 MiB quota before updating, both can be accepted and the final total becomes 106 MiB.

The solution is atomic quota reservation:

- `used_bytes`: bytes of committed objects currently charged to the quota.
- `reserved_bytes`: bytes allocated to uncommitted uploads/processing.
- Accept a reservation only if `used_bytes + reserved_bytes + requested_bytes` stays within quota.
- Upon upload completion, convert the corresponding reservation to used bytes inside a transaction.
- Upon failure, cancellation, or expiration, release the reservation.

Conceptual SQL example:

```sql
UPDATE tenant_quota
SET reserved_bytes = reserved_bytes + :reservation_bytes
WHERE tenant_id = :tenant_id
  AND used_bytes + reserved_bytes + :reservation_bytes <= quota_bytes;
```

The application must verify the updated row count. One row means reservation succeeded; zero rows means insufficient quota or a nonexistent tenant. The operation must execute under appropriate database transactions/locking. Never run separate `SELECT` and `UPDATE` statements without concurrency control.

### 3.2. Reserving When Size Is Unknown

For streaming uploads lacking a trustworthy length, two approaches are common:

- Reserve the maximum permitted size per request/file upfront, then adjust the reservation down to actual bytes upon completion.
- Reserve per chunk/segment atomically, halting the stream immediately if cumulative reserved bytes exceed quota or per-file limits.

The first approach is simpler but ties up more capacity than necessary; it requires TTLs and prompt release on client disconnects. The second uses capacity more tightly but demands consistent per-chunk accounting and careful retry/idempotency handling.

Never reserve using a client-declared number and then skip counting actual bytes. A reservation is a maximum write allowance, not proof that the file actually has that size.

### 3.3. Atomic Finalize and Release

When an upload succeeds, quota state and object metadata must transition consistently:

1. Verify the upload session is still valid and belongs to the right tenant/user.
2. Verify actual total bytes do not exceed the reservation and all other limits.
3. Commit the object/metadata to pending-scan or active status per workflow.
4. Move reserved bytes to used bytes via a transaction or safely retryable state machine.
5. Mark the upload session complete and emit an audit event.

If object storage and the database lack shared transactions, use an idempotent state machine and a reconciliation job. Never let a finalized retry charge quota twice. A unique operation ID, explicit states, and reconciliation against actual objects are required.

## 4. Quotas for Concurrent and Resumable Uploads

Concurrent uploads can originate from multiple tabs, devices, or client retries. Limiting requests per connection alone is insufficient.

Account for:

- Active upload sessions per user/tenant.
- In-flight/reserved bytes.
- Concurrent chunks per session.
- Total chunks received and total chunks accepted.
- Session expiration and temporary chunk retention.
- Retry counts and idempotency keys.
- Pending scan/conversion jobs.

### 4.1. Resumable/Chunked Uploads

For chunked uploads, the server should issue a random/unpredictable session ID bound to the authenticated owner and tenant. Every chunk must be verified:

- The session exists, has not expired, and is not yet finalized.
- The current actor is authorized to write to the session.
- Chunk index/offset adheres to the contract; never overwrite another tenant's chunk.
- Chunk bytes do not exceed the per-chunk limit.
- Cumulative bytes do not exceed the per-file limit and quota reservation.
- Retries of the same chunk are handled idempotently without double-charging quota.

At finalize, the server verifies chunk count, offsets, total bytes, and checksums if present. Never trust a client-supplied total size at finalize; recompute it from the actual chunks.

### 4.2. Releasing Abandoned Sessions

Upload sessions can be abandoned when browsers close, networks drop, or clients omit finalize. Set TTLs on sessions and temporary chunks; background cleanup must:

- Delete data only for expired sessions no longer held by active leases/workers.
- Release the reservation exactly once.
- Execute idempotently so cleanup retries never subtract quota multiple times.
- Never delete committed objects or active sessions.
- Emit metrics for stale sessions, temporary bytes, and cleanup errors.

Do not rely on clients calling a cancel endpoint; the server must reclaim resources automatically after TTL.

## 5. Archives, Decompression, and Post-Extraction Size

Compressed files can be small during upload yet expand to gigabytes or contain hundreds of thousands of entries. If the application extracts ZIP/TAR files or handles compressed formats, enforce quotas on both compressed and decompressed data.

Enforce separate limits on:

- Original archive size.
- Number of entries/files inside the archive.
- Total decompressed bytes.
- Maximum size of each individual entry.
- Nested archive depth if permitted.
- Maximum compression ratio or expansion ratio as an auxiliary signal.
- CPU, memory, and wall-clock time for extraction.

Do not rely solely on expansion ratios: a large archive with a normal ratio can still blow past absolute quotas. Bounding total expanded bytes is mandatory when extracting to storage or memory.

### 5.1. Safe Extraction

- Extract into a dedicated, quota-bound temporary area—never into the web root or application directory.
- Count actual bytes while writing each entry; abort immediately when exceeding limits.
- Check entry count and per-entry size before creating files.
- Never buffer the entire archive or entire expanded output in RAM.
- Validate entry paths after canonicalization; reject absolute paths, traversals, and entries escaping the target root.
- Refuse symlinks or hard links from archives unless explicitly permitted by policy.
- Enforce timeouts, CPU/memory limits, and concurrency caps on extraction workers.
- Publish files only after the entire archive passes validation, scanning, and policy checks.

Archive entries can contain malicious paths or duplicate names. Construct destination paths via filesystem APIs, canonicalize them, and verify they remain beneath the extraction root. Never concatenate entry names onto paths and write directly.

### 5.2. Image, PDF, and Media Formats

Archives are not the only source of expansion. An image file can declare massive dimensions; a PDF can hold huge numbers of pages/objects; a video can carry anomalous durations or track counts. Limits must match parser workloads:

- Images: width, height, total pixels, frame count, decoded memory, and output dimensions.
- PDFs: page count, object count, embedded file count, render time, and output size.
- Audio/video: duration, resolution, frame rate, track count, decoded bytes, and transcode time.
- Documents/Office: sheet/page/embedded object counts, archive expansion, and macro policy.

Never inspect file bytes alone. Parsers can decode a tiny file into massive structures in memory.

## 6. Storage Quotas Must Accurately Reflect the File Lifecycle

Explicitly define which states count toward quotas. For example:

| State/Object | Counts Toward Quota? | Design Notes |
| --- | --- | --- |
| Upload in progress | Yes, via reserved/in-flight bytes | Prevents concurrent uploads from exceeding quota. |
| Quarantined/pending-scan file | Typically yes | Data already consumes storage even before becoming public. |
| Active file | Yes | Primary stored capacity. |
| Thumbnail/preview/conversion output | Yes if consuming billable or bounded storage | Can use a dedicated derivative quota or count toward tenant total. |
| Old versions | Per retention/versioning policy | Do not overlook versioned objects. |
| Soft-deleted/trash | Per recovery retention window | Continues occupying space until physically purged. |
| Backup/replica | May fall under a separate system quota | Distinguish user quotas from backup infrastructure. |
| Temporary chunks/failed uploads | Yes via temporary quota and TTL | Must be cleaned up automatically. |

Quota reporting to users should distinguish used space, reserved space, reclaimable space, and maximum limits. Never disclose other tenants' data or internal storage details.

### 6.1. File Deletion and Quota Release

When deleting a file, the object does not necessarily vanish immediately. Object storage may involve soft-deletes, versioning, replication, or lifecycle delays. Decrement `used_bytes` only when quota policy considers the space genuinely released.

Designs should:

- Use `deleting`/`deleted`/`purged` states or ledger events to track progress.
- Decrement quota exactly once when the object qualifies as released per contract.
- Handle delete retries idempotently.
- If trash has a retention period, continue charging storage or display retained usage.
- Periodically reconcile the quota ledger against the object inventory.

Do not decrement quota immediately when an API returns `202` if the object still exists and quota policy does not yet release it. Conversely, do not hold quota indefinitely after the object has been successfully purged.

## 7. Organizing Storage and Temporary Files

Uploads require a staging area to receive, scan, and process files prior to publishing. That area must also enforce quotas and cleanup:

- Use dedicated storage for quarantine/temp; never write unverified files into the web root.
- Enforce filesystem/container volume quotas, inode quotas, and file descriptor limits.
- Use server-generated object names; client filenames remain validated display metadata only.
- Create files with least privilege, non-executable and unreadable by other users.
- Avoid overwriting existing files; use create-new semantics or unique object keys.
- Restrict service account permissions to only the necessary buckets/prefixes.
- Apply lifecycle policies to abandoned multipart uploads and temporary objects.
- Bound temporary file counts and temporary capacity per tenant/system.

Never use client filenames as storage paths. Filenames can collide, contain separators, Unicode confusables, or path traversals. Quotas must tie to stable object IDs/server keys independent of filenames.

### 7.1. Separating User Quotas from Infrastructure Quotas

Tenant quotas do not replace system storage limits. Many tenants uploading concurrently can fill a bucket or filesystem before any individual tenant hits its quota. Provide:

- A system-wide storage budget and capacity alerts.
- Reserved capacity for metadata, logs, quarantine, and recovery.
- Per-tenant quotas for fair allocation.
- Global ingest rate/concurrency limits to protect storage backends.
- Backpressure or early rejection when the storage service nears capacity.

Never let the sum of per-tenant quotas exceed actual capacity plus safe headroom without deliberate overcommitment controls.

## 8. Enforcing Quotas and Limits Layer by Layer

Each layer should enforce limits suited to its position and visibility:

| Layer | Primary Controls |
| --- | --- |
| CDN/WAF/API gateway | Request body bytes, upload rate, connection/time limits, header limits |
| HTTP server/multipart parser | Multipart parts, file count, field size, per-file bytes, aggregate bytes |
| Application/domain service | User/tenant quota, file-count quota, authorization, upload session limits |
| Temporary/quarantine storage | Temp bytes, inode/file count, TTL, storage permissions |
| Archive/media workers | Expanded bytes, entry/page/pixel/duration limits, CPU/RAM/time |
| Object storage | Bucket/prefix capacity, lifecycle, versioning, object count, access policy |
| Background queues | Queue depth, per-tenant concurrency, retry limits, dead-letter policy |

Cross-layer limits require an explicit contract and tests. If the gateway allows 100 MiB while the app allows 20 MiB, clients can transfer 100 MiB across the network before getting rejected by the app. If the gateway limit is too low, the application cannot fulfill its advertised upload size.

Do not rely solely on WAF signatures or `Content-Length` headers. Gateways must count request bytes; apps must count file part bytes; workers must count expanded/decoded workloads.

## 9. Upload States and Error Handling

A secure upload should follow an explicit state machine, for example:

```text
created
  │ reserve quota
  ▼
receiving
  │ body complete + size checks
  ▼
quarantined
  │ scan / inspect / transform
  ▼
ready
  │ publish
  ▼
active

Any failure/cancel/expiry
  └──> rejected or expired -> cleanup -> release reservation
```

Never mark a file active immediately after bytes land on disk. Depending on the system, malware scanning, signature verification, safe parsing, and derivative generation must precede publishing.

### 9.1. Fail Closed When Limits Are Exceeded

When request/file/count/quota/expanded-size limits are exceeded:

- Stop reading/writing additional data as soon as detected.
- Abort multipart parsing or extraction jobs.
- Close or drain the request as supported by the HTTP server; do not leave unread bodies corrupting connection state.
- Delete or isolate temporary objects per workflow.
- Release the quota reservation once.
- Return an error matching the API contract without disclosing other tenants' quotas/usage.
- Emit events/metrics with bounded reason codes; never log entire files.

Never silently truncate a file and treat the upload as successful. Truncated files may be corrupted or misprocessed downstream. If the product supports partial uploads, use a resumable protocol with explicit states and checksums.

### 9.2. Status Codes and Messages

Status codes depend on the layer and API contract:

| Scenario | Suggested Status | Public Message |
| --- | --- | --- |
| Request body exceeds HTTP limit | `413 Content Too Large` | `request_too_large`. |
| File or batch total exceeds upload limit | `413` per endpoint contract | State helpful public limit without exposing internal details. |
| Tenant out of storage quota | `413`, `409`, or standardized domain error per API contract | `storage_quota_exceeded`, optionally with remaining balance if user is authorized to see it. |
| Too many requests/uploads in a short window | `429 Too Many Requests` | `upload_rate_limited`; include `Retry-After` if appropriate. |
| Unsupported media type/file format | `415 Unsupported Media Type` or validation code per contract | `unsupported_file_type`. |
| Storage backend temporarily unavailable | `503 Service Unavailable` | `storage_temporarily_unavailable`; retry only when safe. |

There is no single mandatory HTTP status for all business quota types. Choose statuses semantically and remain consistent. Avoid returning `500` for quota exceeded, as it is an expected condition rather than an unexpected server failure.

### 9.3. Retries and Idempotency

Clients may retry after timeouts even though the server already received the complete file. If every retry creates a new object and charges new quota, quota gets double-counted.

- Use an upload session ID/idempotency key bound to the actor and tenant.
- Retrying the same operation should return the current state or resume the same session rather than creating unintended reservations.
- Finalize, cancel, and cleanup must be idempotent.
- Verify checksums/offsets to avoid accepting duplicate or altered chunks.
- Set TTLs on idempotency records and upload sessions per business needs.

## 10. Quota Enforcement Examples

### 10.1. Enforcing Multiple Limits in One Request

```ts
const limits = {
  maxRequestBytes: 21 * 1024 * 1024,
  maxFileBytes: 8 * 1024 * 1024,
  maxAggregateFileBytes: 20 * 1024 * 1024,
  maxFilesPerRequest: 5
};

async function receiveFiles(parts, actor) {
  let fileCount = 0;
  let aggregateBytes = 0;

  for await (const part of parts) {
    if (!part.isFile) {
      validateSmallTextField(part);
      continue;
    }

    fileCount += 1;
    if (fileCount > limits.maxFilesPerRequest) {
      throw uploadLimitError("too_many_files");
    }

    const stored = await streamToQuarantine(part.stream, {
      maxBytes: limits.maxFileBytes,
      onBytes: async (delta) => {
        aggregateBytes += delta;
        if (aggregateBytes > limits.maxAggregateFileBytes) {
          throw uploadLimitError("aggregate_size_exceeded");
        }
        await quota.consumeReservation(actor.tenantId, delta);
      }
    });

    await registerQuarantineObject(actor, stored);
  }
}
```

This is pseudocode illustrating layered checks; real implementations must ensure reservations are created upfront, `consumeReservation` is atomic, and mid-stream exceptions abort writes and release reservations exactly once. The parser must also enforce request bytes and field/part counts before entering the loop.

### 10.2. Quota Reservation with Transactions

Domain flows can use atomic operations:

```ts
async function reserveUpload(tenantId, reservationBytes, uploadId) {
  return database.transaction(async (tx) => {
    const changed = await tx.execute(
      `UPDATE tenant_quota
       SET reserved_bytes = reserved_bytes + ?
       WHERE tenant_id = ?
         AND used_bytes + reserved_bytes + ? <= quota_bytes`,
      [reservationBytes, tenantId, reservationBytes]
    );

    if (changed.rowCount !== 1) {
      throw quotaExceeded();
    }

    await tx.insert("upload_reservation", {
      upload_id: uploadId,
      tenant_id: tenantId,
      reserved_bytes: reservationBytes,
      state: "reserved"
    });
  });
}
```

This pseudocode requires a unique constraint on `upload_id` and appropriate transaction isolation/locking. In practice, handle cases where reservation insertion fails after update, retries of the same upload ID, and competing finalize/release calls. Update quota and insert the reservation row within the same transaction; never commit one step separately.

### 10.3. Reconciliation

Run periodic reconciliation jobs comparing:

- Quota ledger (`used_bytes`, `reserved_bytes`, object count).
- Unexpired upload sessions and reservations.
- Actual object inventory in buckets/prefixes.
- Quarantine/temp objects and lifecycle statuses.
- Derivatives, versions, and soft-deleted objects per quota policy.

Jobs should detect orphaned reservations, objects lacking metadata, metadata pointing to missing objects, and byte count discrepancies. Never automatically delete or alter data from a single reconciliation pass; use explicit states, auditing, and retryable repair workflows.

## 11. Monitoring and Operating Quotas

Useful metrics:

- Upload request/file counts and byte counts by route/tenant tier.
- Active reservation counts, reserved bytes, and reservation hold durations.
- Count of tenants/users approaching or exceeding quota.
- Pending-scan file counts, queue depth, and oldest job age.
- Temp/quarantine storage bytes, object count, and inode usage.
- Archive expanded bytes, expansion ratios, parser durations, and failure reasons.
- Rejection rates for 413/429/quota exceeded.
- Cleanup success/failure counts and unreleased expired sessions.
- Object store capacity, error rates, and latency.

Metric labels should use tenant tiers or policy-controlled IDs rather than filenames, raw paths, or arbitrary user input. Operational dashboards must not expose one tenant's quota information to unauthorized users.

Configure alerts before the system fills up—for example, on storage/quarantine/queue thresholds and growth trends. Global capacity can run out before any tenant hits its quota; implement circuit breakers/backpressure and contingency plans when storage backends stop accepting new objects.

## 12. Common Design Mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Limiting only individual file size | Many small files or concurrent requests can exceed total budgets. | Add request, aggregate, count, and tenant quotas. |
| Trusting client-sent `Content-Length` or file size | Clients can spoof values or omit headers. | Count actual bytes while streaming. |
| Checking quota before upload with `SELECT` alone | Concurrent requests share and overrun remaining quota. | Atomic reservation/transaction. |
| Excluding in-progress uploads | Multiple in-flight uploads overrun quota together. | Track reserved bytes and in-flight sessions. |
| Not limiting file count | Metadata, inodes, scanners, and queues get overloaded. | Per-request and per-tenant file-count limits. |
| Limiting only compressed archive bytes | Small archives can decompress into huge payloads. | Expanded-byte, entry-count, depth, and processing limits. |
| Extracting into the web root | Path traversal or unverified files may be served directly. | Dedicated quarantine/temp root and path validation. |
| Buffering entire uploads in RAM | Memory exhaustion under concurrent requests. | Streaming, backpressure, and disk/object temp quotas. |
| Not cleaning up abandoned uploads | Temp storage and reservations accumulate. | TTLs, idempotent cleanup jobs, and reconciliation. |
| Retries creating new reservations/objects | Quota is double-charged or files are duplicated. | Idempotency keys and upload state machines. |
| Decrementing quota immediately on soft-delete | Storage remains occupied during retention/trash windows. | Release only when space is actually freed per policy. |
| Ignoring thumbnails/versions/previews | Actual usage exceeds reported quota figures. | Define explicit derivative and version accounting. |
| Using filenames as object keys | Collisions, traversal, and unstable quota accounting. | Server-generated object IDs/keys. |
| Returning `500` for quota exceeded | Clients mistake an expected condition for a server outage. | Consistent status/domain errors per API contract. |

## 13. Review Checklist

- [ ] Request body limits exist at gateway and server; multipart parser bounds parts/headers/fields.
- [ ] Max file bytes, aggregate file bytes, and files per request are enforced.
- [ ] Bytes are counted from the actual stream; `Content-Length` is used only for early rejection, not authoritative quota.
- [ ] Per-user/per-tenant storage quotas, file-count quotas, and global capacity budgets exist.
- [ ] Quotas explicitly account for used, reserved, pending/quarantine, versions, derivatives, trash, and temporary objects.
- [ ] Concurrent uploads use atomic reservations; never `SELECT` then `UPDATE` alone.
- [ ] Reservations have unique IDs, TTLs, and idempotent finalize/release operations.
- [ ] Resumable uploads verify session owner, chunk index/offset, actual bytes, checksums, and retries.
- [ ] Archive extraction limits expanded bytes, entry count, per-entry size, depth, CPU/RAM/time, and paths.
- [ ] Image/PDF/media processing bounds pixels/pages/duration/object counts and output size.
- [ ] Temp files live in quarantine/temp storage with byte/inode quotas, permissions, and cleanup.
- [ ] Client filenames are never used directly as storage paths/object keys.
- [ ] Files are published only after scanning/validation/processing succeed per policy.
- [ ] Exceeding limits halts streams/jobs, cleans up, and releases reservations; no silent fallback or truncation.
- [ ] Status codes and error codes distinguish size, quota, rate limit, format, and storage outages.
- [ ] Retries use idempotency; delete/cleanup/finalize never charge or credit quota twice.
- [ ] Reconciliation runs between the quota ledger and object inventory.
- [ ] Metrics/alerts monitor reserved bytes, temp storage, queues, expanded sizes, quotas, and cleanup failures.

## Conclusion

Effective upload limits combine request bytes, per-file size, aggregate size, file count, user/tenant quotas, in-flight concurrency, and post-upload processing costs. Count actual bytes, bound multipart requests and archives directly while streaming, and use atomic quota reservations to prevent races across concurrent uploads. Account for quarantine files, temporary chunks, thumbnails, versions, and decompressed data under an explicit policy; abandoned sessions require TTLs and idempotent cleanup. When limits are exceeded, stop processing, reclaim resources, and return errors per the API contract. Quota ledgers, object inventories, queues, and storage capacity must be reconciled and monitored so published limits always reflect real resources.
