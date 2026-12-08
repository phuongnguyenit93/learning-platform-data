# Download bomb

## Lesson objectives

After this lesson, you can:

- Explain download bombs and distinguish resource exhaustion via repeated downloads, oversized files, and archive/decompression bombs.
- Identify impacts on browsers, user devices, servers, CDNs, bandwidth, and extraction systems.
- Design size, rate, concurrency, and processing-time limits on both client and server.
- Serve files with authentication, authorization, safe filenames, and appropriate headers.
- Handle untrusted archives with limits on decompressed size, entry count, depth, time, and paths.
- Test download bomb defenses using bounded mock data without exhausting environment resources.

## 1. What is a download bomb?

A download bomb is the abuse of a file download flow to exhaust resources or disrupt operations. Impacts can occur on the browser, user device, application server, storage backend, CDN, or post-download file processing steps. No single format represents a download bomb; it is a class of scenarios exploiting downloading, saving, or extracting data beyond what the system expects.

Common forms:

| Form | How impact occurs | Affected resources |
| --- | --- | --- |
| Repeated downloads | A page or endpoint continuously triggers many downloads, windows, or files. | Disk, bandwidth, browser UI, file count, and user attention. |
| Oversized file download | A response has huge or prolonged size, causing unintended downloads for the user. | Network, disk, battery, memory, and CDN/server costs. |
| Concurrent downloads | One account or multiple clients issue many simultaneous download requests. | Connection pools, file descriptors, CPU, storage I/O, and egress. |
| Archive/decompression bomb | A small compressed file expands into massive data or an extreme entry count. | CPU, RAM, disk, inodes, processing time, and file scan queues. |
| Nested archive | An archive contains many nested archive layers, causing prolonged recursive processing. | CPU, disk, file open counts, and processing time. |
| Range/request abuse | Clients request many byte ranges or repeat partial requests to consume resources. | Bandwidth, CPU, cache, and connections. |

An archive with a high compression ratio is not inherently malicious. Backups, images, or scientific datasets can compress very well. Evaluate total decompressed size, entry count, depth, time, and business purpose rather than relying on a single compression-ratio threshold.

## 2. Threat model and resource boundaries

A download flow involves multiple components:

```mermaid
flowchart LR
  U[User / Browser] --> WEB[Web application]
  WEB --> API[Download API]
  API --> AUTH[Authentication / Authorization]
  API --> STORE[Object storage]
  STORE --> CDN[CDN / edge]
  U --> EXTRACT[Local archive tool]
  API --> SCAN[File inspection / extraction worker]
  SCAN --> QUAR[(Quarantine storage)]
```

Risks can arise at different points:

- The browser is asked to download many files or oversized files, filling the disk or making it hard for users to control downloaded content.
- The API generates files synchronously inside the request, holding workers and connections too long.
- The CDN serves a massive file to many clients or mistakenly caches private responses.
- The file-ingestion system extracts untrusted archives without bounding output size or entry count.
- The application saves files to user-controlled paths and accidentally overwrites other files.
- Antivirus scanning, preview, or thumbnail generation opens files without resource limits.

Defenses require placing limits at every boundary. The browser cannot protect the server from repeated download requests; the server cannot completely prevent users from opening downloaded files themselves; and HTTP headers cannot control every extraction program running on a device.

## 3. How does the browser handle downloads?

A web page can initiate a download by navigating to a URL, via an anchor with the `download` attribute, form submission, or JavaScript calling Fetch and creating a Blob. The server typically tells the browser that content should be downloaded using the `Content-Disposition` header.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="bao-cao.csv"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.csv
Content-Length: 4096
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

`Content-Disposition: attachment` asks the browser to treat the response as a downloadable file rather than displaying it inline when supported and appropriate for the response type. `filename` and `filename*` provide suggested names; the browser may still normalize the name, append an extension, or ask the user where to save. Server-sent filenames must be built from validated data—never concatenate untrusted strings directly into headers.

Modern browsers may throttle automatic downloads, require user activation, or prompt the user before letting an origin download multiple files. Specific mechanisms vary by browser, settings, and context. This is a client-side abuse-reduction layer, not a reliable download limit for the backend. Attackers can still call endpoints via scripts, HTTP tools, or multiple sessions.

### 3.1. Do not create automatic download loops

Applications should initiate downloads after an explicit user action, such as clicking a "Download report" link. Do not programmatically generate batches of `<a>` tags, open multiple popups, or repeatedly navigate to download files. These actions strip control from the user and can trigger automatic download blockers.

Direct download link example:

```html
<a href="/api/reports/current/download">Download report</a>
```

The endpoint must authenticate the user and verify download permissions on the server. Download navigation does not report progress to JavaScript or confirm the browser saved the file. If job status is needed, create separate file-preparation and status-checking endpoints. Never claim a download succeeded simply because the browser started navigation. The server must still rate limit because users can click repeatedly or call URLs directly.

### 3.2. Avoid loading large files into RAM with Blob

With `fetch()` followed by `response.blob()`, the application usually has to consume the entire body before creating the Blob. Large files can cause memory pressure, especially on mobile devices. For large files, prefer direct navigation to a download endpoint so the browser manages the download stream. If Fetch is needed to process responses, set size limits, support cancellation, and avoid holding multiple large Blobs simultaneously.

Example for a bounded small file:

```js
const MAX_BYTES = 5 * 1024 * 1024;
const controller = new AbortController();

async function downloadSmallExport() {
  const response = await fetch("/api/export/small", {
    credentials: "same-origin",
    cache: "no-store",
    signal: controller.signal
  });

  if (!response.ok) throw new Error("Unable to download file.");

  const declaredLength = Number(response.headers.get("Content-Length"));
  if (Number.isFinite(declaredLength) && declaredLength > MAX_BYTES) {
    controller.abort();
    throw new Error("File exceeds browser download limit.");
  }

  const blob = await response.blob();
  if (blob.size > MAX_BYTES) {
    throw new Error("Actual file exceeds allowed limit.");
  }

  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = "export.csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}
```

This is an illustrative pattern for small files. `Content-Length` may be absent or may not reflect decoded size after content encoding; checking `blob.size` occurs after the body is already loaded into memory, so it is not a complete RAM guard. For large files, real limits must be enforced on the server and download navigation/streaming should be used instead of buffering the entire body into a Blob.

## 4. Limiting downloads on the server

The server is where quotas and authorization can be enforced reliably. Key controls include:

- Authenticating the user/session before serving files.
- Checking permissions on the specific file, report, tenant, and business state; never treat file IDs as proof of permission.
- Setting maximum size limits per file type and user role.
- Rate limiting by user, tenant, IP, and endpoint; avoid relying solely on IP since multiple users may share NAT.
- Limiting concurrent downloads and active file-generation jobs.
- Limiting processing time, connection hold duration, and download link lifetime.
- Enforcing egress/storage quotas to protect CDN and object storage costs.
- Logging metadata and download outcomes without logging tokens or sensitive data in URLs/logs.
- Supporting job cancellation or stopping streams when the client disconnects.

### 4.1. Checking files before streaming

If the file already exists in object storage with reliable metadata, check its size before starting the response. Never accept arbitrary filesystem paths from clients; clients send only an ID, and the server looks up metadata and storage keys from the database.

Illustrative Express example:

```js
const MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024;

app.get(
  "/api/files/:fileId/download",
  noStoreSensitiveResponse,
  authenticateSession,
  rateLimitDownloads,
  async (req, res, next) => {
    try {
      const file = await fileRepository.findById(req.params.fileId);
      if (!file) return res.sendStatus(404);

      await policy.require({
        principal: req.user,
        action: "file.download",
        resource: file
      });

      if (file.sizeBytes > MAX_DOWNLOAD_BYTES) {
        return res.status(413).json({ error: "file_too_large" });
      }

      const stream = objectStorage.createReadStream(file.storageKey);
      res.set({
        "Content-Type": "application/octet-stream",
        "Content-Disposition": makeSafeAttachmentHeader(file.displayName),
        "Content-Length": String(file.sizeBytes),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store"
      });

      stream.on("error", (error) => {
        if (res.headersSent) {
          res.destroy(error);
        } else {
          next(error);
        }
      });
      res.on("close", () => {
        if (!res.writableEnded) stream.destroy();
      });
      stream.pipe(res);
    } catch (error) {
      next(error);
    }
  }
);
```

This is an illustrative skeleton; `noStoreSensitiveResponse`, `authenticateSession`, `rateLimitDownloads`, `policy`, `objectStorage`, and `makeSafeAttachmentHeader` are components that must be implemented. `file.sizeBytes` metadata must come from a trusted source and be verified against the actual object at ingestion. For storage streams, handle client aborts to stop reading and free resources. If the stream fails after headers are sent, you cannot replace the response with a JSON error; close the stream and log the error on the server.

### 4.2. Limits when streaming dynamically generated data

Reports or exports may be generated from large queries. You should not keep an HTTP request open for a long time running unbounded queries. Use asynchronous jobs instead:

1. The API verifies permissions and expected size limits.
2. The server creates a job with CPU, RAM, time, and output size quotas.
3. A worker builds the file in a dedicated temporary area, tracking actual byte count.
4. If limits are exceeded, the worker stops and deletes incomplete artifacts.
5. Upon completion, the server stores the file in object storage and issues a short-lived, scoped download link.
6. When the job expires, temporary files and artifacts are deleted per retention policy.

For large datasets, pagination or batched exports reduce pressure on databases and workers. Never allow clients to trigger an unbounded export simply by omitting filter parameters.

## 5. Protecting download endpoints from abuse

### 5.1. Rate limits and concurrency

Rate limits cap request counts within a time window. Concurrency limits cap how many tasks run simultaneously. Both are necessary: a user might send few requests while holding each connection open for a long time, or send many small requests causing heavy overhead.

Design limits across multiple dimensions:

| Limit dimension | Example policy |
| --- | --- |
| User/account | Download count or total bytes within a time window. |
| Tenant | Total bandwidth or concurrent exports for an organization. |
| IP/network | Curb abnormal bursts, accounting for NAT/proxies and false positives. |
| File/job | Concurrent downloads, retry counts, and job retention duration. |
| System | Total active streams, workers, temp disk, and egress in use. |

Return `429 Too Many Requests` when rate limits are exceeded, optionally with `Retry-After`. For concurrency limits, queuing or failing fast avoids holding countless pending connections indefinitely. Limits must be enforced on the server or gateway; disabling buttons in the frontend only improves UX.

### 5.2. Signed URLs

Object storage/CDNs can issue short-lived signed URLs for direct file downloads, offloading the application server. A signed URL is a bearer credential: anyone possessing the URL can use it during its validity window within the signed permissions.

Principles:

- Issue URLs only after authenticating and authorizing the exact resource.
- Restrict object key, method, expiration time, and allowed headers.
- Never sign wildcards or bucket-wide access when only one file is needed.
- Never record query signatures in logs, analytics, referrers, or support tickets.
- Use short lifetimes suited to file size and download experience.
- Plan to revoke or invalidate objects/links if a file is deleted or permissions change.
- If single-use is required, enforce one-time tokens at the gateway/server; pure signed URLs can usually be reused until expiration.

With HTTP `Range`, a large file may need multiple requests to resume downloading. One-time URLs can break resuming if only one request is permitted. Define clear policies for ranges, retries, and resuming; consider tokens bound to a download session rather than a single request.

### 5.3. Range requests

HTTP `Range` lets clients request a slice of a representation, often used for resuming or media playback. Supporting ranges improves UX, but can be abused if the server processes many small or complex ranges.

The server should:

- Support ranges only when needed and with a tested implementation.
- Limit the number of ranges per request and reject invalid ranges.
- Apply rate/concurrency limits to `206 Partial Content` requests as well.
- Avoid creating file copies or expensive storage queries per range when direct streaming is possible.
- Verify permissions on every range request; never assume the first request granted permanent access.
- Consider CDNs/object storage with battle-tested safe range handling.

## 6. Archive bombs and decompression bombs

An archive bomb occurs when a compressed file has a small input size yet expands into massive data, huge file counts, or prolonged processing work upon extraction. Decompression bombs can also appear in compressed formats beyond ZIP, such as compressed image data or structured documents.

Risks go beyond high compression ratios. An archive can contain:

- A single entry with an enormous decompressed size.
- Hundreds of thousands of tiny entries straining inodes, metadata, and filesystem operations.
- Many nested archive layers causing workers to recurse continuously.
- Entries declaring sizes or checksums that mismatch actual data.
- Special files, symbolic links, or paths crafted to write outside the destination directory.

### 6.1. Extraction limits

Never extract untrusted archives directly in a request thread or into a shared directory. Use isolated workers/containers with CPU, RAM, disk, file descriptor, and time limits. Enforce these limits together:

| Limit | Purpose |
| --- | --- |
| Input archive size | Prevents oversized compressed files from entering the pipeline. |
| Total actual decompressed bytes | Blocks archives producing output beyond quota. |
| Decompressed bytes per entry | Prevents a single file from consuming the entire disk. |
| Entry count | Curbs archives containing too many empty/tiny files. |
| Compression ratio | An anomaly signal, not the sole criterion. |
| Nested archive depth | Prevents prolonged recursive processing. |
| CPU and wall-clock time | Terminates tasks consuming excessive resources. |
| Disk/inode quota | Prevents filling disks or exhausting inodes. |
| Concurrent archives being processed | Controls overall worker pool load. |

Thresholds should reflect file types and business requirements. For example, an office document system can enforce lower limits than a large backup system. Do not check only the size declared in the central directory; count actual bytes during extraction because metadata can be wrong or deliberately forged.

### 6.2. Streaming extraction

Never load an entire archive or entire output into RAM. Use a maintained archive library that supports streaming and exposes APIs to limit entries/output. Track bytes written per entry and for the overall job; halt immediately when quotas are exceeded.

Defensive pseudocode:

```text
input = open_untrusted_archive_in_isolated_worker()
total_written = 0
limits = {
  input_bytes: MAX_ARCHIVE_BYTES,
  output_bytes: MAX_TOTAL_EXPANDED_BYTES,
  entry_bytes: MAX_ENTRY_BYTES,
  entries: MAX_ENTRY_COUNT,
  depth: MAX_NESTING_DEPTH,
  duration: MAX_PROCESSING_TIME
}

for each entry in input:
    reject_if_entry_count_exceeded()
    reject_if_nesting_depth_exceeded()
    validate_entry_type_and_destination()

    written = 0
    for each chunk in entry.stream:
        written += chunk.size
        total_written += chunk.size
        reject_if_entry_or_total_limit_exceeded()
        write_chunk_to_quarantine_storage(chunk)

    verify_entry_integrity_and_scan()
```

This is pseudocode, not a specific extraction library. Checks must happen during streaming before writing further data. When a limit is exceeded, abort the worker/job, close file handles, and delete unaccepted temporary data.

### 6.3. Compression ratio is only one signal

An approximate ratio can be computed as `expanded_bytes / compressed_bytes`, but do not use it as the sole barrier. Legitimate files can have high ratios, while a low-ratio archive can still cause harm through excessive entry counts or nesting depth. Systems should combine ratio with absolute output bytes, entry count, time, and resource limits.

## 7. Path traversal and special files in archives

Untrusted archives can contain entry names such as absolute paths, paths with `..`, drive letters, or UNC paths. If a program concatenates entry names directly with the extraction directory, files can be written outside the intended directory (Zip Slip/path traversal).

Handling principles:

- Extract only into a dedicated quarantine directory, never into a web root or directory containing executables.
- Canonicalize paths according to the target filesystem and verify they remain inside the extraction root.
- Reject absolute paths, `..`, drive prefixes, UNC paths, and paths with unnecessary control characters.
- Handle symbolic links, hard links, device files, and special entries via an allowlist; reject by default if unneeded.
- Do not allow entries to overwrite existing files or system files.
- Use normalized, length-bounded filenames; never trust extensions to identify file types.
- After extraction, scan and inspect content before promoting files to active areas.

Checking only whether a string contains `../` is insufficient because separators, encodings, and path rules differ across Windows, Linux, and archive libraries. Use safe path APIs, canonicalize per platform, and verify containment after normalization.

## 8. Serving downloadable files safely

Download endpoints are also part of browser security. Downloaded files may be opened directly by the browser or by the user in another application. Distinguish public content, server-generated files, and user-uploaded files.

### 8.1. Content-Type and Content-Disposition

- Use accurate MIME types when formats are known; when file types are untrusted, do not infer them from client-sent extensions.
- Use `Content-Disposition: attachment` for files meant to be downloaded rather than displayed inline.
- Use `X-Content-Type-Options: nosniff` to reduce MIME sniffing in contexts where the browser applies this header.
- Generate safe filenames; strip CR/LF, control characters, path separators, and strings capable of causing header injection.
- Never reflect arbitrary filenames into the `Content-Disposition` header.

`nosniff` does not turn dangerous files into safe ones and does not prevent users from opening downloaded files. HTML, SVG, or active-content formats can still execute when opened in a suitable context. For user-supplied content, consider serving from a separate origin without application session cookies and disallowing inline execution on the main origin.

### 8.2. Origin isolation for untrusted files

If the application lets users upload and download files, consider storing files on a separate host/domain sharing no cookies with the main application. Never serve user-uploaded HTML/SVG files under an origin with access to the application's APIs or cookies. You can use narrowly scoped, short-lived signed URLs and set `Content-Disposition: attachment` where appropriate.

If the product requires previews, use a separate renderer/sandbox, strict CSP, and strip active content per file type. Never embed untrusted files directly into the main application's DOM.

### 8.3. Filenames and header injection

Filenames may come from databases, upload metadata, or clients. Generate a normalized download name:

- Strip CR, LF, and control characters.
- Disallow `/` or `\` separators from altering directories.
- Limit length and handle empty names.
- Use a library compliant with RFC 6266/RFC 8187 to build `Content-Disposition`, especially for Unicode.
- Keep a separate internal storage key; never use client-sent filenames as storage paths.

## 9. Canceling downloads and freeing resources

Clients can cancel Fetch via `AbortController`, but the server must detect client disconnection and halt corresponding work. For asynchronous file-generation tasks, closing a browser tab does not automatically cancel server-side jobs unless the application designs cancellation linkage.

Steps to consider:

1. When a client aborts or a socket closes, stop the stream if no consumers remain.
2. Cancel queries or workers if the job is incomplete and has no other consumers.
3. Delete incomplete temporary files.
4. Release held file handles, buffers, connections, and quotas.
5. Record a `canceled`/`failed` state so the job cannot be downloaded as a complete artifact.
6. Set automatic timeouts for orphaned jobs and temporary files.

With CDNs/object storage, a client canceling a request might not immediately stop the entire origin transfer if the edge has already buffered enough of the file. Measure and configure cancellation according to infrastructure capabilities.

## 10. Monitoring and responding to download bombs

Track metrics at both user and system levels:

- Counts of downloads started, completed, canceled, and failed.
- Bytes transferred by user, tenant, IP, endpoint, and file type.
- Concurrent downloads, connection hold durations, and retry/range request rates.
- Queued/running export jobs, CPU/RAM/disk usage, and job ages.
- Archive input/output bytes, entry counts, nesting depths, and extraction durations.
- Counts of quarantined archives, quota violations, or scanner flags.
- Egress, cache hit/miss rates, and CDN/object storage costs.

Never write access tokens, full signed URLs, or file contents into logs. If a download must be linked to a security event, use an internal download ID, protected user/session IDs, and credential-free metadata.

When abuse is detected:

1. Rate-limit or temporarily suspend the abused endpoint, user, tenant, or token per policy.
2. Cancel jobs consuming abnormal resources.
3. Isolate input archives/files in quarantine; stop previewing or extracting them.
4. Retain metadata logs needed for investigation without copying credentials or unnecessary sensitive content.
5. Inspect egress, disk, worker pools, and queues to restore service.
6. Tune quotas/rate limits and add regression tests.

## 11. Safe testing

Download bomb testing should use small fixtures, clear bounds, and isolated environments. Never create or run real archives capable of filling disks/RAM, never test in production, and never send traffic floods to live services.

| Scenario | Safe test method | Expected result |
| --- | --- | --- |
| Repeated downloads | Call test endpoint repeatedly within test rate limits. | Rate limit returns `429` or queue rejects per policy. |
| Oversized download | Use fixture metadata declaring a file larger than quota. | Server rejects prior to streaming without heavy egress. |
| Interrupted file stream | Abort client request mid-transfer on a moderate test file. | Server stops stream and frees handles/resources. |
| Concurrent downloads | Use a small number of test clients against concurrency limit. | Active tasks do not exceed limit; excess requests queue or reject. |
| Archive with excessive entries | Use one fixture below entry threshold and one above with tiny total size. | Worker rejects by entry count before creating too many files. |
| Archive exceeding expanded-size limit | Use a test fixture whose output is capped small enough to exceed a test quota. | Worker stops when actual bytes exceed limit and deletes temp output. |
| Nested archive | Use a fixture nested a few layers with a low depth limit. | Worker stops at configured depth. |
| Path traversal entry | Use mock entry names with absolute paths or parent segments, without writing to real filesystem. | Worker rejects entry and never writes outside extraction root. |
| Abnormal filenames | Test names with CR/LF, separators, Unicode, and overly long strings. | Valid headers, no header injection or path manipulation. |
| Authorization | Account A attempts to download B's file. | Server returns 403/404 per policy and streams zero bytes. |
| Expired signed URL | Use test URL past expiration time. | Storage/gateway rejects request. |
| Range abuse | Send several invalid or limit-exceeding ranges in the lab. | Server rejects per policy without spawning heavy work. |

### 11.1. Observing with DevTools

In the Network panel, verify:

1. Whether the download request was initiated by a user action or automated script.
2. Response status, `Content-Length`, `Content-Disposition`, `Content-Type`, `Cache-Control`, and `X-Content-Type-Options`.
3. Number of concurrent download requests and retry/range attempts.
4. Whether aborted requests stop transferring data.
5. For Fetch/Blob, inspect response size and memory usage in Performance/Memory if needed.
6. For signed URLs, ensure URLs and query signatures are not copied into shared reports or logs.

DevTools only observes the browser side. Cross-check server logs, CDN metrics, and worker telemetry to confirm quotas, cancellation, and extraction limits are actually enforced.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying only on browser blocking of automatic downloads | Endpoints can still be called directly or from multiple clients. | Enforce rate limits, quotas, concurrency limits, and authorization on the server. |
| Reading entire large files with `response.blob()` | Browser can consume heavy RAM and freeze the tab. | Use download navigation/streaming; enforce server-side limits. |
| Trusting client- or archive-declared `Content-Length` | Actual size may differ, or header may be missing. | Count actual bytes during streaming/extraction and enforce hard limits. |
| Checking only compression ratio | Misses high-entry-count, deeply nested, or large absolute output archives. | Combine output bytes, per-entry bytes, entry count, depth, CPU, and time. |
| Extracting directly into the web root | Files can overwrite content or execute/serve unexpectedly. | Use separate quarantine, validate paths, and promote only after scanning. |
| Using client-sent filenames in headers/paths | Can cause header injection or path traversal. | Normalize names, use internal storage keys, and use a `Content-Disposition` library. |
| Issuing long-lived or broad-scope signed URLs | Leaked URLs allow downloading many files for a long period. | Scope to one object/method, short TTL, redact logs, and maintain revocation policies. |
| Ignoring client aborts | Server continues streaming or building files after the user cancels. | Propagate cancellation and clean up temporary files/resources. |
| Limiting only requests without limiting bytes | Few requests each downloading huge files still exhaust egress. | Enforce byte quotas, file size limits, and concurrency. |
| Assuming `attachment` or `nosniff` makes files safe | Users can still open malicious files with suitable applications. | Validate/scan files, isolate origins, and sandbox previews. |

## 13. Hands-on exercise

Build a download endpoint in local/staging using small fixture files and low quotas.

1. Create an endpoint requiring a session and verifying permissions on file IDs on the server.
2. Set file size limits, per-user rate limits, and concurrent download limits.
3. Return `Content-Disposition: attachment`, appropriate MIME types, `X-Content-Type-Options: nosniff`, and data-appropriate `Cache-Control`.
4. Stream from storage; abort a request mid-flight and confirm the server frees resources.
5. Build a safe fixture extraction worker enforcing limits on input bytes, output bytes, entry count, depth, and duration.
6. Test path traversal with mock entry names and confirm nothing writes outside the quarantine root.
7. Test rate limits, concurrency limits, and expired signed URLs with a small, controlled number of requests.
8. Verify the browser does not trigger repeated downloads and the UI lets users explicitly start/cancel within flow capabilities.
9. Record metrics and test results without saving signed URLs, tokens, or sensitive file contents.

Complete the exercise when you demonstrate that the server caps download counts, sizes, and concurrency; the worker stops extraction upon exceeding quotas; files cannot write outside the quarantine directory; and downloads are authenticated, authorized, cancelable, and safely logged.
