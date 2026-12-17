# Fixing HTTP Response Body Leaks and Bounding Downloads

An HTTP response body is a lifecycle-managed resource. For streaming responses, the body often holds a socket or connection-pool slot until the data is consumed or the stream is closed. If code reads only a portion and returns, discards the body on error branches, or gets cancelled midway without closing the stream, connections may not be reused and resources accumulate with request count.

Another bug is loading an entire response into heap without bounds. An endpoint returning a large file, an abnormally large error response, or a compromised server can spike heap, create GC pressure, or cause an `OutOfMemoryError`. This lab fixes both issues: **every response body must have an explicit owner and close path; every download must enforce real byte limits, time limits, concurrency limits, and storage capacity**.

## 1. Lab Objectives

After this lab, you will be able to:

- Identify forgotten response bodies on success, error, retry, and cancellation paths.
- Distinguish streaming bodies from fully buffered bodies.
- Close bodies per lifecycle and preserve connection reuse where possible.
- Stream file downloads with real byte caps.
- Avoid blindly trusting `Content-Length`.
- Bound duration, concurrent downloads, and total disk budget.
- Clean up partial files on error, timeout, or cancellation.
- Test for leaks using repeated requests while monitoring resource metrics.

## 2. Common Failure Pattern

An HTTP client receives a successful status response, reads part of the body, and returns:

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() == 200) {
    return response.body().readNBytes(1024);
}
return new byte[0];
~~~

This snippet has two bugs:

1. `InputStream` is not closed after reading 1 KiB.
2. Non-200 status branches drop the body completely without closing it.

The body can continue holding transport resources or prevent connection reuse. The bug rarely manifests on a single request; it accumulates across traffic and shows up as pending connections, climbing sockets/FDs, or rising acquisition latency.

## 3. Why Is a Response Body a Resource?

With a streaming body, the client may hold a connection while receiving or consuming data. Depending on HTTP version and client implementation, the body also ties into streams, sockets, buffers, decompression state, and connection-pool slots.

Closing the response body signals to the client that the caller has finished or abandoned reading. The client may reuse the connection if the body was consumed per protocol and implementation rules; if closed early, the client may have to discard the connection rather than reuse it.

Do not assume a body stream closes itself just because a partial-read method returned.

## 4. Code Paths Prone to Leaking Bodies

Audit every exit path:

- Success paths that read all or only part of the body.
- Non-2xx paths throwing an exception before closing the body.
- Early-return validation paths.
- Mid-stream JSON/XML parsing failures.
- Retries issuing new requests before closing the previous response.
- Timeouts/cancellations occurring while reading the stream.
- Async callbacks not running because the future was cancelled.
- Downloads exceeding byte limits.
- File write failures or disk exhaustion.
- Intermediate redirect or authentication-challenge responses.

Every response must have one owner responsible for consuming or closing it. Do not leave that responsibility up to callers guessing whether the body is still in use.

## 5. Identifying the API in Use

Body management depends on the HTTP client:

| Client/API | Typical Management Pattern |
|---|---|
| JDK `HttpClient` with `BodyHandlers.ofInputStream` | Close `InputStream` via `try-with-resources` |
| JDK `HttpClient` with `ofByteArray`/`ofString` | Body already buffered; watch heap limits |
| `HttpURLConnection` | Close input/error streams and disconnect per lifecycle |
| Apache HttpClient classic | Close response/entity stream; consume body to reuse connection |
| Async/reactive clients | Consume, cancel, or release per publisher/client contract |

Do not mix examples from one library with the semantics of another. Verify exact versions, especially for async APIs and connection pools.

## 6. JDK HttpClient: Using try-with-resources

With `BodyHandlers.ofInputStream()`, the response body is an `InputStream` provided by the client. Wrap the stream in `try-with-resources` so it closes upon full read, parse failure, early return, or exception.

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException(
                "Unexpected HTTP status: " + response.statusCode());
    }

    return body.readAllBytes();
}
~~~

This example fixes lifecycle closing but is still unsafe for large bodies because `readAllBytes()` can allocate an array the size of the entire response. Only buffer the full body in memory when a small, trusted size limit is enforced before/during reading.

## 7. Do Not Use ofByteArray or ofString for Unbounded Downloads

`BodyHandlers.ofByteArray()` and `ofString()` retain the entire body in heap before the application processes it. For large responses, concurrent requests can inflate heap as:

~~~text
heap pressure
    ~= concurrent downloads
       x average buffered response size
       + parsing/object overhead
~~~

This is only an estimate, excluding temporary copies, decoders, TLS buffers, and object graphs. Do not use `ofByteArray`/`ofString` for large downloads or sizes controlled by untrusted sources.

## 8. ofFile Does Not Enforce Download Bounds Automatically

`BodyHandlers.ofFile()` writes the body directly to a file, reducing heap pressure. However, it does not automatically enforce business maximum download sizes. A server can send many gigabytes and fill the volume.

Use `ofFile` when quotas are enforced at another layer or with a custom `BodySubscriber` enforcing byte limits. When precise control is needed, streaming `InputStream` through a bounded copy loop is straightforward to verify.

## 9. Closing the Body on HTTP Error Branches

Do not close the body only on 2xx statuses. On 4xx/5xx responses, a server may still send large bodies, stack traces, or HTML error pages.

If the error payload is unneeded, close the body immediately after checking status. If a diagnostic snippet is needed, read only a small byte cap under a timeout and then close the stream. Never read an error body unboundedly just to stuff the entire content into an exception message.

Do not log raw error bodies verbatim; responses may contain user data, tokens, or internal details.

## 10. Example Handling Bodies on Both Success and Error

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    int status = response.statusCode();

    if (status < 200 || status >= 300) {
        throw new IOException("Remote service returned HTTP " + status);
    }

    return parseResponse(body);
}
~~~

The body is always closed whether parsing succeeds or fails. If `parseResponse()` returns an object backed by a lazy stream, ownership must be transferred explicitly; do not close the stream before the consumer finishes.

## 11. Do Not Return a Stream Without Transferring Ownership

An API may return an `InputStream` for the caller to read later. In that case, the method must not close the stream before returning, but must transfer ownership explicitly and require the caller to close it.

~~~java
public InputStream openResponse(URI uri) throws IOException, InterruptedException {
    HttpResponse<InputStream> response =
            client.send(buildRequest(uri),
                    HttpResponse.BodyHandlers.ofInputStream());

    if (response.statusCode() != 200) {
        response.body().close();
        throw new IOException("Unexpected status " + response.statusCode());
    }

    return response.body(); // Caller owns the returned stream.
}
~~~

The contract must clearly state that the caller owns the stream and must close it. A safer design for internal APIs is accepting a callback/consumer so opening, reading, and closing stay within the same scope.

## 12. Prefer Scoped Consumption APIs

A callback API keeps ownership in a single place:

~~~java
public <T> T withResponseBody(
        URI uri,
        Function<InputStream, T> consumer)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response =
            client.send(buildRequest(uri),
                    HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException("Unexpected status " + response.statusCode());
        }

        return consumer.apply(body);
    }
}
~~~

Abbreviated example; if the consumer needs to throw checked exceptions, define an appropriate functional interface. Do not allow the consumer to retain the stream after the callback returns.

## 13. Distinguishing Full Consumption from Early Close

Reading the full body generally helps HTTP clients reuse connections better. Closing early still releases ownership at the application layer, though the client may have to reset the stream or discard the connection depending on protocol and implementation.

For large unneeded bodies, downloading everything solely to reuse a connection is unnecessary. Balance bandwidth, time, and connection reuse. Closing early can be the right choice if the response has no remaining value.

## 14. Content-Length Is Only an Early Hint

`Content-Length` can:

- Be absent on chunked/streamed responses.
- Differ from the byte count after decompression.
- Be misreported by a server/proxy.
- Not reflect payload size after application-layer transforms.

If `Content-Length` exceeds the limit, you can reject early. However, if the header is missing or smaller than actual data, the application must still count bytes while reading and stop if the cap is exceeded.

Do not rely on this header as the sole safeguard.

## 15. Enforcing Actual Byte Limits While Streaming

Maintain a counter incremented by bytes actually read. Before writing a new chunk, check whether the chunk would exceed the maximum:

~~~java
private static long copyBounded(
        InputStream input,
        Path target,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[8192];
    long total = 0;

    try (OutputStream output = Files.newOutputStream(target)) {
        while (true) {
            long remaining = maxBytes - total;
            int requestSize = (int) Math.min(
                    buffer.length,
                    remaining < buffer.length ? remaining + 1 : buffer.length);
            int count = input.read(buffer, 0, requestSize);
            if (count == -1) {
                break;
            }

            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedIOException("Download interrupted");
            }

            if ((long) count > remaining) {
                throw new IOException("Download exceeds configured byte limit");
            }

            output.write(buffer, 0, count);
            total += count;
        }
    }

    return total;
}
~~~

Using `maxBytes - total` avoids addition overflow. Each read requests only the remaining allowance plus at most one probe byte to detect if the body exceeds the cap; the probe byte is never written to disk. Because the buffer is fixed-size, memory usage of the copy loop does not grow with file size.

## 16. Checking Content-Length Before Creating Files

After receiving headers, check declared length if present:

~~~java
long declaredLength = response.headers()
        .firstValueAsLong("Content-Length")
        .orElse(-1L);

if (declaredLength > maxBytes) {
    throw new IOException("Declared response size exceeds limit");
}
~~~

Place this check inside the scope already owning the response body so the body still closes upon rejection. Even when an oversized header is detected, do not return or throw before closing the body.

If declared length is negative or absent, proceed with the streaming counter. If the header understates actual size, the bounded copy loop still enforces the limit.

## 17. Downloading via a Temporary File

Do not write directly to the final destination. If the download fails midway, other consumers could observe an incomplete file.

Safe procedure:

1. Create a temporary file on the same filesystem as the destination.
2. Stream the body into the file with a byte cap.
3. Close the output stream.
4. Verify the body finished normally.
5. Publish using atomic move if supported by the filesystem.
6. If any step fails, delete the temporary file.

Placing the temp file in the same directory makes atomic rename more likely to be supported. If atomic move is unsupported, decide fallback behavior explicitly; do not claim the operation is atomic when using a regular move.

## 18. Example Downloader with Byte Limits and Cleanup

The example below uses JDK `HttpClient` and requires the destination not to exist yet so atomic move has clear semantics:

~~~java
public Path download(
        URI uri,
        Path destination,
        long maxBytes,
        Duration requestTimeout)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(requestTimeout)
            .GET()
            .build();

    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        int status = response.statusCode();

        if (status < 200 || status >= 300) {
            throw new IOException("Download failed with HTTP " + status);
        }

        long declared = response.headers()
                .firstValueAsLong("Content-Length")
                .orElse(-1L);

        if (declared > maxBytes) {
            throw new IOException("Declared size exceeds download limit");
        }

        Path absoluteTarget = destination.toAbsolutePath();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);
        if (Files.exists(absoluteTarget)) {
            throw new FileAlreadyExistsException(absoluteTarget.toString());
        }

        Path temporary = Files.createTempFile(parent, ".download-", ".part");
        boolean published = false;
        Throwable primaryFailure = null;

        try {
            long copied = copyBounded(body, temporary, maxBytes);
            if (declared >= 0 && copied != declared) {
                throw new IOException("Received byte count differs from Content-Length");
            }
            Files.move(temporary, absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return absoluteTarget;
        } catch (IOException failure) {
            primaryFailure = failure;
            throw failure;
        } catch (RuntimeException failure) {
            primaryFailure = failure;
            throw failure;
        } finally {
            if (!published) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(cleanupFailure);
                    } else {
                        throw cleanupFailure;
                    }
                }
            }
        }
    }
}
~~~

The example omits destination policy checks, content-type validation, read deadlines, and concurrency gates to focus on body ownership. Production code must add those limits. The destination must be a unique path reserved by the caller; checking `exists` is an early guard, not a replacement for preventing concurrent writers. If the destination already exists, use a versioned target or an explicit replacement workflow rather than relying on inconsistent replace behavior of atomic moves. If the body is decompressed before copying, do not compare decoded bytes against the compressed representation's `Content-Length`.

## 19. Both Body and Temporary File Must Be Cleaned Up

There are two independent resources in the downloader:

- `InputStream`, owned by the HTTP client and passed to the downloader to read.
- Temporary file/output stream, created and owned by the downloader.

`try-with-resources` closes the body and output stream. `finally` deletes the temp file if unpublished. Do not make file cleanup depend on body close succeeding; the cleanup path must attempt to release both and record errors if either fails.

If deleting the temp file also fails, do not mask the primary download error. Log the cleanup failure separately with a controlled internal path or artifact ID.

## 20. Bounding Downloads After Decompression

If the application receives compressed content and decompresses it, the byte cap must apply to decompressed data because that is the byte volume parsed/written or held in memory.

A small compressed payload can expand into enormous data. In decompression pipelines, consider two bounds:

- Wire/compressed bytes received from the network.
- Decoded bytes after decompression.

If using `GZIPInputStream`, wrap bounded copying around the decompressed stream to bound output. Compressed byte limits belong at the network read layer or corresponding subscriber. Do not trust compressed `Content-Length` to infer decoded size.

## 21. Bounding by Time

Byte caps do not protect against servers trickling bytes very slowly or stalling midway. Configure:

- Connect timeout.
- Request/header timeout.
- Body read/idle timeout.
- Overall download deadline.
- Storage write timeout if the backend can block.

With JDK `HttpClient` and `BodyHandlers.ofInputStream()`, request timeout should not be treated as the sole guarantee for total stream reading time after the response returns. Add an explicit read/deadline mechanism: an async `BodySubscriber` with cancellation, or a client/transport with appropriate read timeouts.

A loop that only checks the deadline after each read cannot stop a read blocked indefinitely. The deadline mechanism must be able to close/cancel the pending operation.

## 22. Cancellation Must Close the Body

When a user cancels a download or the request deadline expires:

1. Mark the operation as cancellation requested.
2. Cancel the network exchange per the client API.
3. Close the response body if already handed to a consumer.
4. Stop writing the file.
5. Close the output stream.
6. Delete the unpublished temporary file.
7. Wait within budget for workers/async children to confirm termination.
8. Record the cleanup outcome.

`Future.cancel(true)` only requests cancellation and may interrupt a worker. It does not prove the body was closed. The stream owner needs an actual close path.

## 23. Races in Async Responses

In async flows, a timeout can fire before response headers arrive. The response may still arrive after the caller stops caring.

When the callback receives a response, it must check the operation state. If the operation was cancelled or has no consumer left, close the body immediately. If handing the body to another task, ownership transfer must be synchronized so only one owner closes it.

Do not merely cancel the outer `CompletableFuture` and ignore a late-arriving response body. Design a small state machine for response ownership: `NOT_RECEIVED`, `OWNED_BY_CONSUMER`, `CLOSING`, `CLOSED`.

## 24. Bounding Concurrent Downloads

Even when each download is capped at 50 MiB, 100 concurrent downloads can still consume gigabytes of disk and bandwidth.

Use a semaphore/bulkhead or bounded executor to bound concurrency. Account for:

- Downloads currently receiving bodies.
- Files awaiting publication.
- Retrying downloads.
- Downloads currently cleaning up.
- Undeleted temporary files.
- Decoded or staging copies.

When slots are exhausted, reject or bound queueing; do not create an unbounded task queue holding thousands of waiting downloads.

## 25. Calculating Aggregate Disk Budget

A conservative estimate:

~~~text
peak_download_storage
    <= max_concurrent_downloads
       x max_bytes_per_download
       + staging_and_retry_reserve
       + existing_artifact_reserve
~~~

Add logs, heap dumps, upload staging, and other temporary files on the same filesystem. Check quota/volume size before starting, bearing in mind that free-space checks are snapshots subject to races with other processes.

Container/volume disk quota is the ultimate boundary. With multiple tenants, enforce fair quotas so one tenant cannot exhaust total capacity.

## 26. Bounding Heap While Processing Responses

Streaming to a file reduces heap pressure but does not eliminate all allocations:

- Fixed copy buffer.
- TLS/network buffers.
- Decompression buffers.
- Parser state.
- Metadata and object graphs if parsed into memory.
- Logging/error snippets.

If the response is a large JSON document, streaming to a file and then parsing the entire file at once can still spike heap. Use a streaming parser or bound size before materializing object graphs.

Do not turn a file-size limit into an assumption that in-heap parsing is safe.

## 27. Handling Response Statuses and Redirects

Validate status codes before publishing files. For downloads, you may need to support `200` or `206` if range requests are supported; do not assume all 2xx codes share identical semantics.

Redirects require an explicit policy:

- Allow only secure schemes such as HTTPS as required.
- Validate target host and port.
- Limit redirect count.
- Do not forward credentials to different origins outside policy.
- Apply byte/time budgets across the entire redirect chain.
- Close redirect response bodies before proceeding if the client API requires caller handling.

Do not let redirects steer downloads to disallowed hosts or trigger request loops.

## 28. Validating Content Type and Filenames

Server-supplied `Content-Type` can be wrong or spoofed. If files will be processed, verify content type per contract and validate signatures/magic bytes if needed.

Never use `Content-Disposition` filenames directly as paths. Filenames can contain path traversal, separators, or unusual characters. Generate internal filenames or extract only a validated basename; keep destinations inside allowed directories.

Do not execute freshly downloaded files. If scanning is needed, route through a separate inspection pipeline before publishing to consumers.

## 29. HttpURLConnection: Closing Both Input Stream and Error Stream

With `HttpURLConnection`, non-2xx responses can make `getInputStream()` throw `IOException`; the error body may be in `getErrorStream()`. Close the appropriate stream and disconnect in `finally`:

~~~java
HttpURLConnection connection =
        (HttpURLConnection) url.openConnection();

try {
    connection.setConnectTimeout(3_000);
    connection.setReadTimeout(5_000);

    int status = connection.getResponseCode();
    InputStream raw = status >= 400
            ? connection.getErrorStream()
            : connection.getInputStream();

    if (raw != null) {
        try (InputStream body = raw) {
            if (status < 200 || status >= 300) {
                throw new IOException("HTTP status " + status);
            }
            copyBounded(body, temporaryPath, maxBytes);
        }
    } else if (status < 200 || status >= 300) {
        throw new IOException("HTTP status " + status);
    }
} finally {
    connection.disconnect();
}
~~~

This example focuses on stream lifecycle; production code still needs temporary-file publishing, `Content-Length` prechecks, total deadlines, and aggregate concurrency budgets. Read timeouts typically bound waits between reads, not overall deadlines.

## 30. Apache HttpClient Classic: Closing Responses

With Apache HttpClient classic, wrap `CloseableHttpResponse` in `try-with-resources` and close the entity stream if reading directly:

~~~java
try (CloseableHttpResponse response = client.execute(request)) {
    int status = response.getCode();
    HttpEntity entity = response.getEntity();

    if (status < 200 || status >= 300) {
        throw new IOException("HTTP status " + status);
    }

    if (entity != null) {
        try (InputStream body = entity.getContent()) {
            copyBounded(body, temporaryPath, maxBytes);
        }
    }
}
~~~

API names differ between HttpClient 4.x and 5.x; the example illustrates a classic blocking client. Closing the response ensures resource ownership ends; consuming the entity fully generally enables connection reuse. If a body is too large and aborted early, the client may have to close the connection rather than reuse it.

## 31. Reactive/Async Bodies Must Be Consumed or Cancelled

In reactive clients, response bodies are typically publishers/streams. Subscriptions must be consumed, cancelled, or released per the library's contract.

Common bugs:

- Failing to subscribe, leaving the body unhandled by the expected lifecycle.
- Subscribing without handling error/cancel signals.
- Calling `collectList`/aggregate to buffer the entire body.
- Downstream timing out while upstream subscription keeps running.
- Cancelling an outer publisher without releasing buffers or file channels.
- Multiple subscribers trying to consume a non-replayable body.

Use operators with byte bounds, timeouts, and cancellation propagation. Check the exact client's release/discard API; do not call manual release if the framework already transferred ownership to another operator.

## 32. Retries Must Not Abandon Old Responses

Before retrying on status or transient error, the prior attempt's response must be consumed/closed per policy. Retrying immediately while the old body remains open can leave each attempt holding a connection.

Retry policies should bound:

- Attempt count.
- Total deadline.
- Total bytes received across all attempts.
- Concurrent downloads.
- Backoff and jitter.
- Retryable statuses/errors.

If the response body is unneeded, close it before scheduling a retry. Do not retry byte-cap violations or policy errors such as disallowed hosts.

## 33. Range/Resume Downloads Also Need Byte Accounting

HTTP Range can download parts and resume after errors. When doing so, verify:

- Status `206` and `Content-Range` match expected offsets.
- Total assembled file never exceeds `maxBytes`.
- `ETag`/`If-Range` or validators ensure parts belong to the same representation.
- Partial temp files follow retention/quota rules.
- Retries do not overwrite wrong offsets.
- Each range response body is closed.

Do not concatenate bytes from two different file versions merely because the server returned a success status.

## 34. Observing Response Body Lifecycles

Metrics should distinguish:

| Metric | Meaning |
|---|---|
| `http_response_bodies_open` | Body streams currently owned by the application |
| `http_response_bodies_closed_total` | Count of closed bodies |
| `http_response_body_close_failures_total` | Close errors if exposed by the client |
| `http_response_body_bytes_total` | Actual bytes read |
| `http_download_rejected_total` | Downloads rejected by policy |
| `http_download_active` | Active downloads |
| `http_download_temp_bytes` | Current total staging bytes |
| `http_download_cleanup_failures_total` | Temp file deletion failures |
| `http_download_duration_seconds` | Download duration |
| `http_download_cancelled_total` | Cancelled downloads |

Metric names are suggestions. The open-body gauge should increment when ownership begins and decrement when the body closes, not merely increment on request dispatch.

## 35. Leak Symptoms in Production

Signals that often appear together:

- Connection pool leased/active counts climb without matching request rate increases.
- Pending acquisitions and acquisition p95/p99 climb.
- Socket or FD counts climb over time.
- Many connections sit in `CLOSE_WAIT` or connection churn rises.
- HTTP request timeouts appear after a period of steady load.
- Heap grows if bodies are buffered in full.
- Temp files and disk usage grow if downloads fail to clean up.
- Thread dumps show many workers blocked in body reads or waiting on pools.

Do not conclude from a single metric. Compare body-open gauges, bytes, close counts, connection-pool metrics, and request traces.

## 36. Regression Testing for Body Leaks

Create an HTTP test server with endpoints that:

- Return a small successful body.
- Return status 500 with a body.
- Return a body larger than the byte limit.
- Return a chunked body without `Content-Length`.
- Trickle a body slowly.
- Drop the connection mid-stream.
- Return redirects.
- Return an empty response.

Invoke repeatedly and verify open body count returns to 0, the connection pool never exhausts, FDs/sockets do not grow monotonically, and the temp directory accumulates no leftover files.

A single-call test is insufficient to catch cumulative leaks.

## 37. Testing Byte Caps and Partial-File Cleanup

Tests should verify:

1. A body of exact size `maxBytes` is accepted.
2. A body one byte larger than `maxBytes` is rejected.
3. Missing `Content-Length` is still bounded by actual bytes.
4. Understated `Content-Length` with an oversized body is still blocked.
5. `Content-Length` exceeding the cap is rejected early.
6. Truncated bodies fail the download.
7. Disk write exceptions close the body and delete the temp file.
8. Cancellation closes the body and deletes the temp file.
9. The final destination never appears on failed downloads.
10. Atomic publish occurs only after the body completes and output closes.

Use a dedicated test filesystem directory and clean it after tests. Do not test by downloading arbitrarily large files onto a developer disk.

## 38. Testing Concurrency and Aggregate Budgets

Run concurrent downloads at max concurrency, then attempt one more request. Verify excess requests queue within bounds or reject per policy.

Check that peak staging bytes stay within budget. When a download fails/cancels, concurrency slots and byte reservations must be returned exactly once.

If using semaphores, release in `finally` and only when acquisition succeeded. If a queued task is cancelled before starting, any reservation held at submission time must also be returned.

## 39. Review Checklist

- [ ] Every streaming response body has a single owner.
- [ ] Bodies are closed on success, non-2xx, parse failure, and early return.
- [ ] Retries never start while the prior attempt's body is abandoned open.
- [ ] Cancellation/timeouts close the body and stop the consumer.
- [ ] Late-arriving async responses are still closed if no consumer remains.
- [ ] `ofByteArray`/`ofString` are never used for large unbounded bodies.
- [ ] `ofFile` is not treated as a byte cap.
- [ ] `Content-Length` is used only for early rejection.
- [ ] Actual bytes are counted during streaming.
- [ ] A post-decompression cap exists if decompressing.
- [ ] Downloads have appropriate connect, request, read, and overall deadlines.
- [ ] Concurrent downloads and queues are bounded.
- [ ] Aggregate disk budget accounts for staging/retries and other artifacts.
- [ ] Temporary files are created in controlled directories.
- [ ] Partial files are deleted on error/cancel.
- [ ] Destinations are published only after download completion.
- [ ] Redirects, hosts, schemes, content types, and filenames are validated.
- [ ] Error response bodies are bounded or closed immediately.
- [ ] Metrics reflect body ownership, byte counts, and cleanup.
- [ ] Regression tests cover statuses, sizes, chunked, slow, truncated, and cancellation.
- [ ] Repeated runs do not grow outstanding bodies, FDs, sockets, or temp files.

A streaming HTTP response body must be consumed or closed within the operation's lifecycle. For downloads, check `Content-Length` to reject early yet always count actual bytes, stream through a fixed buffer, bound time and concurrency, write to a temporary file, and publish only upon completion. When errors or cancellations occur, the body, output stream, temporary file, and reservations must all be released; load tests must prove balances return to baseline across many cycles, not merely that a single download succeeds.
