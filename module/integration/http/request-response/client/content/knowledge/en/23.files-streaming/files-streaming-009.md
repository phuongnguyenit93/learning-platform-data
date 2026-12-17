# Upload Retries, Request Body Replayability, and Limitations of One-Shot Data

> **Chapter:** Files and streaming  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Hands-on practice with JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** File uploads, multipart uploads, and streaming HTTP request bodies; deciding on retries based on **byte replayability**, **business semantics**, and **uncertain processing state**. Examples use Java 17+, JDK HttpClient, Spring Framework 6.1+, and Reactor. Verify transport versions, server contracts, and library documentation before applying in production.

## 1. Opening Scenario: Upload Failure Does Not Mean the File Was Not Saved

An application sends an 800 MiB report file to a partner:

```http
POST /v1/reports HTTP/1.1
Host: files.partner.example
Content-Type: application/octet-stream
Idempotency-Key: report-batch-2026-12-11-42
Content-Length: 838860800

<800 MiB of binary data>
```

After the client sends 790 MiB, the connection resets. From the client's perspective, the operation failed with an exception. Yet the server may have:

- Received zero body bytes.
- Received a partial body and discarded the temporary upload.
- Received the entire file via an intermediate buffering proxy.
- Saved the complete file and inserted a database record, while the response never arrived.
- Already started asynchronous post-processing after writing the file.

If the client retries using **the same nearly exhausted `InputStream`**, the new attempt may send an empty body or only the remaining tail. If the client reopens the file from the beginning and retries `POST` **without deduplication**, the server may save two files or create two jobs.

Therefore, upload retries have **two independent preconditions**:

1. **Transport replayability:** can the exact request body be regenerated with the same logical content, metadata, checksum, and length?
2. **Business safety:** if the first request was already processed by the server, will resending cause an extra side effect?

Only when both conditions hold, the failure is recoverable, and deadline/retry budgets remain should automatic retries be considered.

### 1.1. Learning Objectives

After this lesson, you can:

- Distinguish **replayable**, **one-shot**, and **streaming** request bodies; understand why streaming does not imply one-shot.
- Classify failures across connection, body upload, header wait, and response reading phases.
- Distinguish **HTTP full-request retries** from **offset/chunk-based resumable uploads**.
- Safely regenerate bodies from `byte[]`, file paths, stream suppliers, Spring `Resource`s, and Reactor publishers.
- Use JDK HttpClient `BodyPublishers.ofFile` and `ofInputStream` properly; avoid reusing a consumed stream.
- Understand multipart boundaries, content length, checksums, file mutations, and resource closure.
- Set a stable idempotency key per **logical upload operation**, never per attempt.
- Account for `Retry-After`, jittered backoff, total time, bandwidth, and system load.
- Test real upload bodies via HTTP mock servers, pre-/post-commit server errors, and cancellation cleanup.

## 2. Concepts That Must Not Be Equated

| Concept | Meaning | Example |
| --- | --- | --- |
| **Streaming body** | Data supplied incrementally without necessarily holding all bytes in RAM | Reading a file in 64 KiB chunks |
| **Replayable body** | Capable of regenerating the **full** body for a fresh attempt | Immutable file reopened from offset 0 per attempt |
| **One-shot body** | Data consumable only once from the current source | Stream from a live socket, pipe, or already-opened `InputStream` |
| **Idempotent operation** | Repeating produces the same intended effect as once per contract | `PUT` replacing the same fixed resource version |
| **Idempotency key** | Identifier for a logical operation enabling server deduplication | `POST` creating an upload with the same operation key |
| **Retry** | Re-sending an HTTP request after an error or eligible response | Retrying a `POST` of the whole file |
| **Resume** | Continuing transfer of missing bytes in an upload session | Sending the next chunk at a confirmed offset |
| **Deduplication** | Server detects and handles duplicate requests/chunks per contract | Returning the existing upload ID |
| **Cancellation** | Client attempts to halt transfer/subscription | Cancelling a `Mono`/`CompletableFuture` |

### 2.1. Streaming Can Still Be Replayable

A 10 GiB file read in 64 KiB blocks from disk does not sit completely in RAM, yet if the file stays immutable and each attempt **opens a fresh file handle**, all 10 GiB can be re-sent. This is **replayable streaming**.

Conversely, an `InputStream` from a camera or socket can be read only once. You cannot “seek back to 0” if the source does not support it. This is **one-shot streaming**.

An in-memory `byte[]` is usually replayable because its bytes can be re-read, though if it is a mutable buffer altered between attempts, the logical request still changes.

### 2.2. Replayable Does Not Mean Safe to Retry

An immutable file with a valid checksum **solves only data transmission**. If the endpoint is:

```http
POST /v1/payments/attachments
```

and each `POST` creates a new attachment record, sending the identical file twice can create two records. You need a server-supported idempotency key, upload session, or operation status lookup.

### 2.3. Idempotency Does Not Replace Replayability

The server supports `Idempotency-Key`, yet the first attempt consumed a one-shot `InputStream`. The second attempt still fails to send complete bytes; the server may reject it for body mismatch. An idempotency key **does not rewind a stream**.

### 2.4. Full-File Retry Differs from Resume

```text
Full-request retry:
  attempt 1: bytes 0..699 MiB  -> failure
  attempt 2: bytes 0..799 MiB  -> restarts from 0

Contract-based resumable upload:
  attempt 1: server confirmed bytes 0..699 MiB
  query server-confirmed status/offset
  attempt 2: send bytes 700..799 MiB to the same upload session
```

Never infer offset from the number of bytes the client wrote to a socket; **server ACKs or operation status** are the only reliable source. A successful `OutputStream.write(...)` call only indicates bytes were handed to an I/O layer, not that they are durably stored on the server.

## 3. Classifying Processing State When an Upload Fails

For large uploads, exceptions can occur in multiple phases:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Proxy / gateway
    participant S as Upload server
    C->>P: DNS + TCP + TLS
    C->>P: Request headers
    C->>P: Body chunks 1..N
    P->>S: Forward headers/body
    S->>S: Staging + validation + commit
    S-->>P: 201 / 202 / 4xx / 5xx
    P-->>C: HTTP response
    Note over C,S: Connection can break at any point
```

### 3.1. Three Decision States

| What the client knows | Typical evidence | Meaning for retries |
| --- | --- | --- |
| **Definitely not sent HTTP request** | Pre-connect DNS failure; config error caught pre-call; pool rejection before sending | Retry may be considered if transient and body is replayable |
| **HTTP response received** | 400, 401, 409, 413, 429, 503, 201, 202 | Classify by status and **server contract**, not just exception |
| **Outcome unknown** | Write timeout, mid-body reset, read timeout after upload, lost response | Server may already have staged/committed; needs deduplication/reconciliation |

Note: a `connect timeout` usually means the request did not go over that connection, yet with proxies, connection reuse, auth/redirect follow-ups, or transport-level auto-retries, inspect per-attempt evidence. **Never infer “not sent” solely because an exception lacks an HTTP status.**

### 3.2. Error Matrix and Initial Actions

| Failure / scenario | Retry full request? | Analysis |
| --- | --- | --- |
| Transient DNS before send | Conditional | Body must be replayable; DNS/config recoverable |
| Invalid certificate / hostname mismatch | No | Fix TLS trust/hostname; never disable verification |
| Connect refused/timeout | Conditional | Verify request was not sent; never retry misconfigurations endlessly |
| HTTP 400/415/422 | Usually no | Fix body, `Content-Type`, or payload schema |
| HTTP 401 | Bounded auth follow-up only | Refresh credential for exact audience; **body must still be replayable** |
| HTTP 403 | No | Missing permission; do not replace with retries |
| HTTP 409/412 | Not blindly | Version conflict, upload offset/ETag, or key mismatch |
| HTTP 413 | Do not retry identically | Payload too large; switch contract/chunking if supported |
| HTTP 408/429/502/503/504 | Conditional | Depends on retry policy, `Retry-After`, outcome, and idempotency |
| Reset mid-upload | Not automatically without contract | Partial body may have reached the server |
| Timeout after sending all bytes | Only when safe | Server may already have committed |
| Response JSON decode failure | Usually no | Server may have finished the upload; perform status lookup |
| Upload cancelled by caller | Do not retry silently | Stop further attempts; reconcile if operation has side effects |

**Note on HTTP 5xx:** A `503` does not prove the server never read the body; a `504` from a gateway does not prove the origin never committed. Safe policies depend on both idempotency and replayability.

## 4. HTTP Methods and Semantics for Uploads

### 4.1. `PUT` Is Usually Idempotent in Intended Effect

```http
PUT /v1/files/report-42 HTTP/1.1
If-Match: "file-version-7"
Content-Type: application/octet-stream
Content-Length: 524288

<immutable file contents>
```

`PUT` has idempotent semantics in HTTP: sending the same representation to the same resource generally produces the same intended effect as sending it once. However:

- `If-Match` may succeed on attempt 1 and return `412` on attempt 2 because the ETag changed.
- The server may emit audit logs, events, or billing entries on each call; while not duplicate business resources by default, they still carry cost.
- Safety guarantees still depend on the resource contract and provider-implemented side effects.
- The file must be resent with identical bytes/metadata and preconditions per policy.

An idempotent HTTP method **does not** mean every retry returns the exact same HTTP status or body.

### 4.2. `POST` Usually Requires Idempotency / Deduplication

```http
POST /v1/uploads HTTP/1.1
Idempotency-Key: logical-upload-42
Content-Type: application/octet-stream
```

`POST` is not idempotent by default. The server **must publish and enforce** handling for the same key; sending the header alone does not create an exactly-once guarantee.

### 4.3. `PATCH`, `DELETE`, and Upload Sessions

A resumable protocol may use `PATCH` to update bytes at an offset. `PATCH` is not idempotent by default, yet **a session + offset + checksum contract** can specify that resending a chunk at an old offset is validated and not applied twice.

A `DELETE /uploads/{id}` to cancel a session can be idempotent in intended effect; still verify response/cleanup semantics. If the session already finalized and created a resource, deleting the session does not necessarily delete the final resource.

## 5. Which Body Sources Are Replayable?

| Body source | Can regenerate per attempt? | Primary risk |
| --- | --- | --- |
| `byte[]` / immutable byte buffer | Usually yes | High memory; mutable buffers changing |
| `String` / re-serialized DTO | Usually yes | Serializer/timestamp/token/signature changing |
| Immutable `Path`/`File` | Can reopen | File modified/deleted, permissions, symlink/race |
| Already-opened `InputStream` | Not by default | Position advanced, stream closed |
| `Supplier<InputStream>` reopening a file | Yes | Supplier must return a **fresh** stream every call |
| Spring `FileSystemResource` | Usually yes | Reopens from path; file could change |
| Spring `InputStreamResource` | Usually **one-shot** | Designed for an already-open stream |
| Reactor `Flux<DataBuffer>` reading file per subscription | Yes if cold source | File must stay stable; `DataBuffer`/channel cleanup |
| Reactor hot publisher / multicast upload | Usually no | Data emitted prior to resubscription is lost |
| Socket / camera / pipe / live stream | No | One-shot source, cannot seek/rewind |
| Multipart with multiple parts | Only if **every part** is replayable | One `InputStream` part breaks the whole request |

### 5.1. Calling `reset()` on an `InputStream` Is Not Enough

Some `InputStream` implementations support `mark`/`reset`; many do not or impose buffer/read limits. Never assume:

```java
InputStream source = obtainInputStream();
source.reset(); // May throw IOException or fail to rewind to start.
```

Even when reset works, concurrency and close lifecycles remain tricky; a single stream object should never be shared concurrently across two attempts. **Each attempt needs an independent body source**, or a durable upload/session protocol.

### 5.2. A File Path Does Not Guarantee File Immutability

If attempt 1 reads a file at `t=0`, and attempt 2 reopens it at `t=10s` after the file was replaced, bytes can differ while the idempotency key stays the same. You need:

- File staging keyed by operation ID in a protected directory.
- Blocking uncontrolled overwrites/renames for the operation's lifetime.
- Tracking size, hash, and appropriate file identity/version.
- Never relying solely on metadata like `mtime` when strong integrity is needed.
- Using immutable object-storage versions or content-addressed staging where appropriate.
- Cleaning up only after receiving confirmed final status; avoid deleting the source while retries/resumes remain possible.

### 5.3. Streaming + `Content-Length` / Chunked Transfer

In HTTP/1.1, a client can send a body with a known `Content-Length` or `Transfer-Encoding: chunked` when total length is unknown; HTTP/2 uses DATA frames per its own framing. **Chunked Transfer-Encoding is not resumable upload**: it only frames data within one HTTP message and offers no offset to resume after a connection drop.

If upstream requires `Content-Length`, the client must know the size and ensure the stream emits the exact byte count. Never set `Content-Length` to 100 MiB if the file can change or the producer might emit only 99 MiB. With multipart, the HTTP entity includes boundaries, part headers, and CRLFs, so **request** `Content-Length` is not simply the sum of file part sizes.

## 6. Three Strategies When Reliable Uploads Are Needed

### 6.1. Strategy A — Full-Request Retry

Suitable when:

- Files/DTOs are small to medium or retransmission cost is acceptable.
- The source can be reopened from the start.
- The endpoint is an idempotent `PUT` or a `POST` with server-supported idempotency keys.
- Errors are retryable and deadline/retry budgets remain.

Drawback: each attempt may retransmit all bytes, consuming network bandwidth, hashing CPU, and partner capacity.

### 6.2. Strategy B — Server-Protocol Resumable Upload

Suitable when:

- Files are large, networks are unstable, or uploads traverse mobile networks.
- The server supports upload sessions, offsets, parts, checksums, and finalization.
- An API exists to query confirmed progress after a disconnect.

The client resumes only bytes/parts the server has not yet acknowledged. Follow the **provider's protocol**; never compute offsets from local bytes written.

### 6.3. Strategy C — Persist Durable Job, Upload Asynchronously

Suitable when:

- The upload does not need to finish within the inbound HTTP request.
- Files can be stored in durable staging/object storage.
- Backpressure, out-of-band retries, and status tracking are needed.

Example: the API accepts the file and returns `202 Accepted` with an `operationId`; a worker uploads to the partner, checkpoints state, and handles retries/resumes. `202` means only that the operation was accepted, **not proof that the downstream upload completed**.

### 6.4. Comparing Retransmission Costs

Suppose a 1 GiB file fails on the first two attempts after sending ~800 MiB and succeeds on attempt three:

```text
Full-request upload:
  attempt 1: ~800 MiB
  attempt 2: ~800 MiB
  attempt 3: 1024 MiB
  total transmitted: ~2624 MiB, excluding overhead

Resumable upload (if server confirms offsets):
  unique data needed: ~1024 MiB
  possibly a few resent bytes/chunks due to lost ACKs
```

Resuming can sharply cut traffic, yet session state, checksums, finalization, and cleanup add complexity. Never assume resume overhead is zero.

## 7. Designing a Logical Upload Operation

An upload operation should have a clear identity:

```text
operationId    = up-2026-42
destination    = approved-files-service
method         = POST /v1/uploads
payloadSize    = 838860800 bytes
payloadDigest  = sha256:...
contentType    = application/octet-stream
metadata       = { tenantRef, filename, checksum }
idempotencyKey = stable-key-for-up-2026-42
deadline       = monotonic / remaining budget

attempt #1 -> same key, same logical bytes
attempt #2 -> same key, same logical bytes
attempt #3 -> same key, same logical bytes
```

**Never generate a new `Idempotency-Key` inside a retry callback.** A fresh key causes the server to treat it as a brand-new upload.

### 7.1. Server-Side Idempotency Contract Must Be Clear

You need to know at least:

1. Across which principal, tenant, route, and method is the key scoped?
2. How is reusing the same key with a different body/digest/metadata handled?
3. While request 1 is in progress, does a second request with the same key wait, receive `409`, or receive operation status?
4. With what atomicity does the server record the idempotency entry and side effect?
5. How long does the server retain keys? After TTL expiry, can a retry create a duplicate object?
6. Does a retry return the cached response or an operation ID for polling?
7. Is there a reconciliation endpoint by key, upload ID, or checksum?
8. Is there a way to distinguish `staging`, `committed`, `processing`, and `failed`?

If no such contract exists and the server may already have processed the request, **do not blindly retry `POST`**; return an unknown outcome and reconcile via business reference.

### 7.2. Upload Outcomes Should Distinguish States

| Logical state | Meaning |
| --- | --- |
| `NOT_STARTED` | No request sent yet |
| `UPLOADING` | Transmitting bytes |
| `STAGED` | Server received/staged, not yet finalized |
| `COMMITTED` | File saved per contract |
| `PROCESSING` | Post-processing in progress |
| `COMPLETED` | Business workflow finished |
| `FAILED` | Server confirmed failure |
| `UNKNOWN` | Client could not determine outcome |
| `CANCEL_REQUESTED` | Client requested cancellation; server may not have stopped |

Never automatically map a timeout to `FAILED` if the server may have committed, and never map a `202` response to `COMPLETED`.

## 8. JDK HttpClient: Byte Arrays, Files, and Stream Suppliers

JDK HttpClient constructs request bodies via `HttpRequest.BodyPublisher`. How the publisher is constructed—not whether the `HttpRequest` object is immutable—determines whether the body can be re-sent.

### 8.1. Common `BodyPublishers`

| API | Source model | Recommendation |
| --- | --- | --- |
| `BodyPublishers.ofByteArray(byte[])` | Bytes in memory | Small data; protect immutable snapshot |
| `BodyPublishers.ofString(String)` | String encoded to bytes | Small DTOs, fixed JSON |
| `BodyPublishers.ofFile(Path)` | Reads file path | Large staged files guaranteed not to mutate |
| `BodyPublishers.ofInputStream(Supplier<InputStream>)` | Calls supplier per body send | Supplier must return a **fresh stream**, never reuse |
| `BodyPublishers.fromPublisher(Publisher<ByteBuffer>)` | App-supplied reactive publisher | Replayability depends on the **actual publisher** |
| `BodyPublishers.noBody()` | No payload | Not applicable to data uploads |

With `ofFile` and `ofInputStream`, **streaming** avoids buffering the entire file in memory. When replaying requests, ensure the source still exists with identical bytes and the body publisher/stream has proper repeatability semantics.

### 8.2. Uploading from a Fixed File Path

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public final class JdkFileUploadClient {
    private final HttpClient client;
    private final URI target;

    public JdkFileUploadClient(HttpClient client, URI target) {
        this.client = client;
        this.target = target;
    }

    public HttpResponse<String> uploadOnce(
            Path stagedFile, String operationKey)
            throws IOException, InterruptedException {

        if (!Files.isRegularFile(stagedFile)
                || !Files.isReadable(stagedFile)) {
            throw new IOException("Upload source is unavailable");
        }

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(15))
                .header("Content-Type", "application/octet-stream")
                .header("Idempotency-Key", operationKey)
                .POST(HttpRequest.BodyPublishers.ofFile(stagedFile))
                .build();

        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
```

This example sends **one attempt**. It neither auto-retries nor guarantees idempotency: the server must enforce the key. The file must be stabilized before calling; `Files.isRegularFile(...)` is a preflight check and **does not eliminate TOCTOU races** between checking and reading the file.

**Never pass a user-supplied file path straight to the filesystem without validation.** Staging paths require ownership, size limits, access permissions, symlink/path-traversal controls, and post-finalization cleanup.

### 8.3. `Supplier<InputStream>` Must Open a Fresh Source

**Wrong** — a reused stream:

```java
InputStream alreadyOpen = Files.newInputStream(stagedFile);

// Wrong: every supplier invocation returns the same partially read object.
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(
                () -> alreadyOpen);
```

After the first send, the stream position may be at EOF or closed. A retry or authentication follow-up can transmit a truncated body.

**Right** — reopening the file inside the supplier:

```java
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(stagedFile);
            } catch (java.io.IOException ex) {
                throw new UncheckedIOException(
                        "Cannot reopen upload source", ex);
            }
        });
```

Wrapping a supplier in the body publisher lets the JDK open a fresh stream whenever a subscription/attempt is needed. How many times the JDK invokes the supplier depends on send, re-send, protocol, and transport. Therefore:

- Do not place non-idempotent side effects inside the supplier.
- Do not let the supplier return the same object or mutated bytes.
- Do not assume the supplier invocation count equals the exact HTTP attempt count.
- Ensure every stream created by the supplier follows `BodyPublisher` lifecycle/close semantics.
- Track file-open failures separately from network errors; a vanished source is not a transient HTTP failure.

### 8.4. Byte Array API for Small Files

```java
byte[] fixedBytes = Files.readAllBytes(stagedFile);

HttpRequest request = HttpRequest.newBuilder(target)
        .header("Content-Type", "application/octet-stream")
        .header("Idempotency-Key", operationKey)
        .POST(HttpRequest.BodyPublishers.ofByteArray(fixedBytes))
        .build();
```

`readAllBytes` retains the entire payload on the heap; use only when size is small, bounded, and within memory budgets. Never read a 10 GiB file into `byte[]` just to make retries easy. When using a byte array, treat it as logically immutable; never mutate bytes while concurrent attempts may read them.

## 9. JDK HttpClient: Bounded Retry Loop and Unknown Outcomes

This example retries `429`/`503` responses on a `POST` **only when the provider guarantees key-based deduplication**, the file is immutable, retry/deadline budgets suffice, and no lower-layer retry multiplies attempts.

### 9.1. Building a Fresh Request per Attempt

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BoundedUploadRetry {
    private final HttpClient client;
    private final URI target;

    public BoundedUploadRetry(HttpClient client, URI target) {
        this.client = client;
        this.target = target;
    }

    public HttpResponse<String> upload(
            Path immutableStagedFile,
            String fixedOperationKey)
            throws IOException, InterruptedException {

        final int maxAttempts = 3;  // Including initial attempt.

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Fresh BodyPublisher; file remains the same content snapshot.
            HttpRequest request = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofSeconds(6))
                    .header("Content-Type",
                            "application/octet-stream")
                    .header("Idempotency-Key", fixedOperationKey)
                    .POST(HttpRequest.BodyPublishers.ofFile(
                            immutableStagedFile))
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            int status = response.statusCode();

            if (status >= 200 && status < 300) {
                return response;
            }

            boolean retryableStatus = status == 429
                    || status == 503;
            if (!retryableStatus || attempt == maxAttempts) {
                return response;
            }

            long maxBackoffMs = Math.min(
                    1000L, 100L << (attempt - 1));
            long jitterMs = ThreadLocalRandom.current()
                    .nextLong(maxBackoffMs + 1);
            Thread.sleep(jitterMs);
        }

        throw new IllegalStateException("Unreachable");
    }
}
```

**Important:** this is a learning example of an HTTP status loop, **not production-ready**:

- Does not handle `Retry-After`; production code must honor delta-seconds/HTTP-dates, retry budgets, and remaining deadlines.
- Does not auto-retry `IOException`, because write/read/reset exceptions can represent **`OUTCOME_UNKNOWN`**.
- `HttpRequest.timeout` here bounds each attempt, **not** the entire logical upload.
- `Thread.sleep` blocks the worker; never run blocking loops on a Reactor event loop.
- If the resource-creating API only supports non-idempotent `POST`, **never use this example** even if you attach the header.
- Error response bodies must be bounded; huge responses should not use unbounded `ofString`.
- Avoid retrying `429`/`503` if content may have committed while the provider does not enforce the idempotency contract.

### 9.2. Why Not `catch(IOException) -> retry`?

An `IOException` could be transient DNS, pre-send TCP failure, source open error, TLS configuration error, mid-file reset, response read timeout, or a server/proxy that processed the request before failing to return a response. No single boolean `isRetryable(IOException)` fits all cases.

A production classifier should also accept:

```java
enum UploadProcessingState {
    DEFINITELY_NOT_SENT,
    RESPONSE_RECEIVED,
    OUTCOME_UNKNOWN
}

record UploadRetryContext(
        String operationId,
        String idempotencyKey,
        boolean bodyReplayable,
        boolean serverDeduplicatesKey,
        UploadProcessingState processingState,
        int attemptsUsed,
        Duration remainingBudget) {}
```

When `OUTCOME_UNKNOWN` and the server **does not** deduplicate, do not replay `POST`; transition to operation status lookup/reconciliation. Even with an idempotency contract, retries must preserve payload/key, cap attempts, and respect the retention window.

### 9.3. Cancellation of `sendAsync`

`HttpClient.sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`. When the overall deadline expires, the caller can invoke `cancel(true)` to **request** cancellation of the HTTP exchange. However:

- Client-side cancellation can happen after the server already received the full upload.
- Sending part of the body does not guarantee it was persisted.
- `CompletableFuture.cancel(true)` is not a server rollback command.
- With fanned-out futures, cancelling an aggregate future does not automatically cancel child futures; retain handles and cancel explicitly.

Observe request bytes, subscription/future states, server operation IDs, and unknown outcomes separately.

## 10. Spring `RestClient`: `Resource` and Request Factories

`RestClient` is Spring's HTTP facade. Whether uploads buffer or stream, whether sources replay, whether redirects auto-follow, and timeout semantics all depend on the `ClientHttpRequestFactory`: JDK, Apache HC5, or another factory.

### 10.1. `FileSystemResource` to Send a File as the Entire Body

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestClientFileGateway {
    private final RestClient client;

    public RestClientFileGateway(RestClient client) {
        this.client = client;
    }

    public UploadReceipt upload(Path stagedFile, String key) {
        FileSystemResource file =
                new FileSystemResource(stagedFile);

        return client.post()
                .uri("/v1/uploads")
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .header("Idempotency-Key", key)
                .body(file)
                .retrieve()
                .body(UploadReceipt.class);
    }
}
```

`UploadReceipt` is an application DTO. `FileSystemResource` can reopen streams from the path rather than holding a consumed `InputStream`. Still, **never automatically assume it guarantees zero-copy or zero buffering**: test your converter, request factory, Spring version, and connector with large files via integration tests.

### 10.2. Never Use One-Shot `InputStreamResource` for Retries

Anti-pattern:

```java
InputStream stream = Files.newInputStream(stagedFile);
InputStreamResource oneShot = new InputStreamResource(stream);

// If HTTP retry or application retry resends the resource,
// subsequent attempts may lack valid content.
restClient.post()
        .uri("/v1/uploads")
        .body(oneShot)
        .retrieve()
        .toBodilessEntity();
```

`InputStreamResource` wraps an already-open stream; some converters have special behavior around `contentLength()` and stream openness. Do not try calling `contentLength()` or reusing this resource to fake repeatability. If the source is a staged file, use `FileSystemResource` or a re-openable source factory API; if the source is live and non-replayable, **mark it one-shot and forbid automatic retries**.

### 10.3. Multipart with `FileSystemResource`

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> parts =
        new LinkedMultiValueMap<>();
parts.add("file", new FileSystemResource(stagedFile));
parts.add("purpose", "compliance-report");

UploadReceipt receipt = restClient.post()
        .uri("/v1/report-attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .header("Idempotency-Key", fixedKey)
        .body(parts)
        .retrieve()
        .body(UploadReceipt.class);
```

Multipart metadata/boundaries may be regenerated on serialization. Two attempts can carry **the exact same file bytes and fields** while having different raw HTTP bodies because boundaries differ. If server idempotency hashes the **entire raw multipart encoding** byte-for-byte, understand that contract and make the payload canonical/stable as required; it is far better when the server computes semantic digests over files and fields.

**Never share a multipart map containing an already-open stream across attempts.** Use only re-openable part sources. If any part is a live stream, the entire multipart request may be non-replayable.

### 10.4. Hidden Redirects and Retries from the Request Factory

A transport can execute follow-ups for redirects, authentication, or connection recovery outside the application retry loop. With `POST`/multipart:

- `307/308` preserve method/body on redirect (when following is allowed), which may require a replayable body.
- `301/302/303` change methods depending on client/spec; never assume uploads preserve semantics.
- Never forward sensitive `Authorization` or `Idempotency-Key` headers to unapproved origins via redirects.
- Egress/URI policies must validate every target; disable redirects by default for uploads when unneeded.
- Assert actual wire request counts on a mock server, not just Java method invocation counts on `RestClient`.

## 11. Spring `WebClient`: Every Subscription Needs a Valid Body Source

`WebClient` returns a cold publisher for a typical HTTP exchange. When subscribed to, a new request executes. `retryWhen` typically **resubscribes** to the source, issuing a fresh HTTP attempt.

### 11.1. `FileSystemResource` + `Mono.defer`

```java
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class ReactiveUploadGateway {
    private final WebClient client;

    public ReactiveUploadGateway(WebClient client) {
        this.client = client;
    }

    public Mono<String> uploadReport(
            Path immutableStagedFile, String operationKey) {
        Mono<String> attempt = Mono.defer(() ->
                client.post()
                        .uri("/v1/uploads")
                        .header("Idempotency-Key", operationKey)
                        .contentType(
                                MediaType.APPLICATION_OCTET_STREAM)
                        .body(BodyInserters.fromResource(
                                new FileSystemResource(
                                        immutableStagedFile)))
                        .retrieve()
                        .bodyToMono(String.class));

        return attempt
                .retryWhen(Retry.backoff(
                                2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(error ->
                                error instanceof WebClientResponseException ex
                                && (ex.getStatusCode().value() == 429
                                    || ex.getStatusCode().value() == 503)))
                .timeout(Duration.ofSeconds(12));
    }
}
```

In this example:

- `Mono.defer` rebuilds the request spec and `FileSystemResource` for every subscription/attempt.
- `retryWhen` retries only HTTP 429/503 responses, up to **two retries after the initial attempt** (three attempts total).
- The outer `timeout` bounds **the total publisher duration** in the example.
- The file must stay immutable throughout the operation, the key must stay constant, and **the server must enforce a deduplication contract** for `POST`; otherwise do not enable this retry.
- Write timeouts and response resets are not auto-retried because the example cannot classify the outcome.
- `Retry-After` is not parsed here; production code must coordinate that header with backoff, deadlines, and rate limits.
- Connect/response timeouts, pooling, and body size limits must still be configured on `ClientHttpConnector`.

The example never calls `block()` or `subscribe()` inside the gateway. A Spring WebFlux controller returns the `Mono` so the framework manages its lifecycle.

### 11.2. `Mono.defer` Does Not Magically Turn One-Shot into Replayable

Anti-pattern:

```java
InputStream alreadyOpen = Files.newInputStream(stagedFile);

Mono<String> request = Mono.defer(() ->
        webClient.post()
                .uri("/v1/uploads")
                .body(BodyInserters.fromResource(
                        new InputStreamResource(alreadyOpen)))
                .retrieve()
                .bodyToMono(String.class));
```

`Mono.defer` recreates the request spec, yet every attempt still reuses **the exact same `InputStream`**. The byte source is not replayable. Never attach `retryWhen` expecting the stream to rewind itself.

### 11.3. Cold `Flux<DataBuffer>` Can Reopen the File per Subscription

When chunk size needs explicit control, a source reading the file as `DataBuffer`s:

```java
import java.nio.file.Path;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<DataBuffer> fileBytes = Flux.defer(() ->
        DataBufferUtils.read(
                stagedFile,
                new DefaultDataBufferFactory(),
                64 * 1024));

Mono<String> upload = Mono.defer(() ->
        webClient.put()
                .uri("/v1/files/{id}", fileId)
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(BodyInserters.fromDataBuffers(fileBytes))
                .retrieve()
                .bodyToMono(String.class));
```

`DataBufferUtils.read(Path, DataBufferFactory, int)` opens a file read stream per subscription and closes resources per the utility's termination/cancellation contract; buffer transfer/release still depends on the sink/connector. Any `DataBuffer` discarded or untransferred must be released per Spring's rules; never `cache()` or share Netty pooled buffers across multiple subscriptions.

**Important:** a cold `Flux` only **re-runs the reading process**, not guarantee that file contents stayed identical. For HTTP retries, preserve an immutable snapshot and semantic deduplication.

### 11.4. Why Can Hot Streams and One-Time Processors Not Be Retried?

```java
// Source emits data only as the device produces it; past data is not replayed.
Flux<DataBuffer> liveSource = receiveFromLiveSensor();

Mono<String> upload = webClient.post()
        .uri("/v1/live-stream")
        .body(BodyInserters.fromDataBuffers(liveSource))
        .retrieve()
        .bodyToMono(String.class);
```

If the subscription cancels or the transport resets, a new subscription sees only **future data**, losing past bytes. `retryWhen` on a hot publisher cannot recover already-emitted bytes. If the business requires zero data loss, the producer must persist to a durable log/file/object store with sequences/checkpoints before sending.

### 11.5. Multipart `WebClient`

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

Mono<String> sendMultipart = Mono.defer(() ->
        webClient.post()
                .uri("/v1/attachments")
                .header("Idempotency-Key", operationKey)
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(BodyInserters.fromMultipartData(
                        "file", new FileSystemResource(stagedFile)))
                .retrieve()
                .bodyToMono(String.class));
```

In a multipart request, verify that every part (files, JSON, streamed parts) can be regenerated. Boundaries may vary between attempts; server and client may need checksums over **file bytes** rather than hashing the raw multipart entity.

### 11.6. Cancelled Response Does Not Prove Upload Rollback

If an outer `Mono.timeout(...)` fires:

- Reactor cancels the upstream subscription.
- The connector may abort the HTTP exchange, close the connection, or release buffers.
- The server may still have received and committed the file.
- Retries/callbacks outside the publisher (if manually `subscribe()`d) can keep running as orphan work.

Never treat receiving a `TimeoutException` as a signal to generate a new operation key. Record the result as outcome unknown whenever the server could have processed the request.

## 12. Apache HttpClient 5 and OkHttp: Repeatability Is a Property of the Entity/Body

Outside JDK/Spring, the same rule holds: **the body publisher/entity must regenerate bytes**, and the operation must be safe to retry.

### 12.1. Apache HttpClient 5

In Apache HC5, request entities expose repeatability:

- File-based entities can generally reopen the file per entity/transport contract.
- `InputStreamEntity` over an already-open stream is usually **non-repeatable**.
- Custom entity implementations may declare `isRepeatable()` per their own logic.

When configuring automatic retries in HC5, check the handler, entity class, and HC5 version:

1. Does the entity's `isRepeatable()` match its actual byte behavior?
2. Had the request already started sending or been accepted by the server before the reset?
3. Could the client retry a non-idempotent `POST`?
4. Do redirect or authentication retries issue follow-ups outside the application retry loop?
5. Is the response entity consumed/closed so the connection manager reuses connections properly?

Never force `isRepeatable() = true` on a one-shot entity just to slip past a retry filter; doing so produces empty or truncated bodies rather than fixing the failure.

### 12.2. OkHttp

In OkHttp (version-dependent), `RequestBody.isOneShot()` informs the client that a body cannot be re-sent after transmission. A custom body streaming from a live `InputStream` should accurately declare itself one-shot rather than defaulting to repeatable.

Key points:

- **One `Call` executes/enqueues only once**; to send a new attempt, create a fresh `Call` via `OkHttpClient.newCall(request)` per contract.
- A `RequestBody` reading an immutable file can regenerate; one reading an already-open stream cannot.
- OkHttp may perform automatic follow-ups or connection recovery depending on settings; verify actual HTTP request counts in tests.
- `retryOnConnectionFailure` and `isOneShot` do not replace an idempotency key.
- HTTP responses must be closed; leaking response bodies exhausts the connection pool.
- Authenticator/redirect follow-ups must never forward credentials to unapproved origins.

Never equate `isOneShot() == false` with “safe to retry the operation”. It describes only the byte source/body, not whether a `POST` has side effects.

## 13. Multipart: Replaying Bodies and Hard Cases

A multipart request usually contains multiple parts:

```http
POST /v1/attachments HTTP/1.1
Content-Type: multipart/form-data; boundary=BOUNDARY123
Idempotency-Key: op-42

--BOUNDARY123
Content-Disposition: form-data; name="document"; filename="report.csv"
Content-Type: text/csv

<file bytes>
--BOUNDARY123
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"category":"report"}
--BOUNDARY123--
```

**To replay multipart safely**, ensure:

- Every file part has a re-openable source; never use a stream already read once.
- JSON/metadata fields remain stable per logical upload operation.
- Filenames are sanitized without leaking absolute local filesystem paths to the server.
- Content types are checked per contract rather than blindly trusted from file extensions.
- Multipart boundaries and CRLFs are generated cleanly by the serializer rather than concatenated manually unless strictly necessary.
- Entity `Content-Length` is never hardcoded to file length alone.
- If the server verifies a digest over the entire request, check whether changing boundaries breaks it.
- Per-part/file checksums can be computed independently of multipart serialization.
- All temporary resources and file handles close on complete/error/cancel.
- Retries run only when the server deduplicates operations or the endpoint is idempotent per contract.

### 13.1. A Single One-Shot Part Makes the Entire Multipart Non-Replayable

Suppose a multipart upload carries a file from `Path` plus a photo from a live camera `InputStream`. The file can reopen, yet the camera cannot. Retrying the whole multipart **cannot reconstruct the original request**. Stage the camera stream first or switch to an upload-session protocol.

### 13.2. Large Multipart Uploads Are Not Cloud Object Storage Multipart APIs

`multipart/form-data` is the format of **a single HTTP entity** with multiple parts. Cloud object storage “multipart upload” consists of **multiple HTTP operations** keyed by upload ID, part number, checksums, and a finalize manifest. They are two distinct concepts.

To resume mid-upload, you need a provider-supported upload session/chunk protocol; a single huge `multipart/form-data` request does not automatically resume mid-stream.

## 14. Resumable Upload: Server Decides the Offset and ACKs

For huge files or flaky networks, retrying the entire request wastes bandwidth. A resumable protocol lets the client ask how far the server has confirmed and send only the remainder.

### 14.1. Session Model

```mermaid
sequenceDiagram
    participant C as Upload client
    participant S as Upload server
    C->>S: Create session (size, metadata, key)
    S-->>C: Upload ID + offset=0
    C->>S: Upload bytes [0..chunk A)
    S-->>C: ACK confirmed offset=A
    C->>S: Upload bytes [A..chunk B)
    Note over C,S: Connection reset; client unsure if chunk B persisted
    C->>S: Query session offset
    S-->>C: Confirmed offset=B
    C->>S: Upload bytes [B..end)
    S-->>C: ACK offset=total
    C->>S: Finalize / commit (if required by protocol)
    S-->>C: Final resource ID / accepted operation ID
```

In this diagram, offset B is returned by the **server** after the client queries; never take it from a counter of bytes written to a socket. The server may have saved more or fewer bytes than the client thinks.

### 14.2. A Concrete Protocol: tus-Style Idea

Some providers support the [tus resumable upload protocol](https://tus.io/protocols/resumable-upload). Illustrative message exchange **for tus 1.0.0** (creation/finalization/extension details depend on the server):

```http
POST /files HTTP/1.1
Tus-Resumable: 1.0.0
Upload-Length: 1000000

HTTP/1.1 201 Created
Location: /files/upload-42
```

When querying progress:

```http
HEAD /files/upload-42 HTTP/1.1
Tus-Resumable: 1.0.0

HTTP/1.1 200 OK
Upload-Offset: 655360
Upload-Length: 1000000
```

Uploading the remainder from the **server-confirmed offset**:

```http
PATCH /files/upload-42 HTTP/1.1
Tus-Resumable: 1.0.0
Upload-Offset: 655360
Content-Type: application/offset+octet-stream

<bytes from offset 655360>

HTTP/1.1 204 No Content
Upload-Offset: 1000000
```

This is **not** mandatory syntax for all upload APIs. Some partners use proprietary `Content-Range` protocols, some use multipart upload/session IDs, and tus versions/extensions have their own rules. Use only headers, statuses, and offsets specified in your signed server contract.

### 14.3. Offset Mismatches Are a Consistency Problem

If the client sends offset `655360` while the server already persisted `786432`, the server may return a conflict per protocol. Do not blindly re-send the old chunk assuming the server will ignore it. Procedure:

1. Stop sending bytes.
2. Query session state / confirmed offset.
3. Verify operation ID, file size/digest, and session validity.
4. Seek to the server-confirmed position on the **immutable file copy**.
5. Continue if allowed by protocol and remaining deadline.
6. If the server already finalized, look up the final resource instead of starting a new upload.

### 14.4. Chunk-Level Retries and Integrity

When the server accepts individually identified chunks:

- Attach `uploadId` and `chunkIndex` or `offset` per contract.
- Send the exact same bytes and checksum for the same chunk on retry.
- Server must process duplicate chunks idempotently.
- Ensure chunks cannot be assembled out of order, missing, or duplicated.
- Verify the final whole-file digest/length on completion.
- Never treat an ACK for one chunk as confirmation that the entire file committed.

Per-chunk checksums catch chunk corruption; a **whole-file checksum** ensures the finalized file matches the intended content.

### 14.5. Cloud Object Storage Multipart APIs

On providers like S3-compatible storage, a typical flow creates a multipart upload, uploads parts while tracking part numbers/ETags, and completes with a manifest. Note:

- Header names, statuses, ETags, and checksums vary by provider and version.
- Never assume `ETag` is the MD5 of the entire object, especially with multipart uploads or encryption.
- Re-uploading the same part number may overwrite the prior copy depending on protocol; verify the contract.
- If the complete response is lost, run a `HEAD`/status lookup on the object or operation before calling complete again.
- Abandoned sessions/parts incur storage costs and need garbage collection / lifecycle rules.

Never use HTTP `multipart/form-data` rules to infer object-storage multipart API semantics.

## 15. Integrity: Checksums, Sizes, and File Snapshots

Upload retries require not just “a body that can be sent again”, but **the exact intended body**.

### 15.1. Lock Down a Snapshot Before Uploading

A safe workflow:

```text
Receive original upload
  -> validate size/type/tenant quota
  -> write to durable staged file/object version
  -> close writer; seal immutable content
  -> compute SHA-256 + size
  -> create operationId/idempotencyKey
  -> perform network attempts or resumable session
  -> verify server ACK/final digest
  -> mark COMPLETED
  -> cleanup staged data by retention policy
```

Never let thread A modify a file while thread B retries reading that same file when immutable bytes are required. For live sources that cannot be stored in full, accept a “no-retry” contract or design a durable segmented log.

### 15.2. SHA-256 on the Staged File

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path path) throws IOException {
    try {
        MessageDigest digest =
                MessageDigest.getInstance("SHA-256");

        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException(
                "SHA-256 unavailable in runtime", ex);
    }
}
```

This reads in blocks without loading the entire file onto the heap. Compute the digest once from staging and keep the snapshot immutable. Re-verifying before every attempt when sources can mutate adds massive read overhead and still leaves a race between digesting and reopening; versioned immutable storage is far better.

### 15.3. Checksum Headers Must Follow the Provider's Contract

Digests/sizes can be sent in metadata, request headers, or session-creation payloads, yet header names, encodings (hex/base64), and hash scopes (raw file, transformed bytes, multipart entity) **vary by API**.

Never attach an arbitrary `Content-MD5` or `ETag` and assume it provides SHA-256 verification. Instead:

1. Use an algorithm supported by the provider.
2. Confirm **which bytes** are hashed.
3. Send in the exact expected encoding/metadata format.
4. Verify the server's checksum response or query the final object.
5. Never ignore size/hash mismatches just because HTTP returned 200/201.

### 15.4. TOCTOU, Symlinks, and Path Traversal

If a user supplies an upload source path, the file could be swapped between validation and reopening. Always:

- Copy/stream into a staging directory writable only by the application.
- Decouple logical names from filesystem paths.
- Never use multipart `filename` values to build arbitrary target paths.
- Restrict owners/permissions and reject unexpected symlinks.
- Inspect content types based on bytes/contracts, not just extensions.
- Enforce quotas/disk watermarks and run virus scanning on untrusted data.

**Same idempotency key + mutated file** is a dangerous combination: sending different bytes under the same key causes conflicts and complicates reconciliation.

## 16. Retry Budgets, Backoff, and Total Upload Deadlines

### 16.1. Three Independent Limits

An upload retry policy should cap:

- **Attempts:** initial attempt plus retries, e.g., maximum 3 attempts.
- **Total time:** logical upload deadline covering queue wait, network, backoff, token refreshes, status checks, and finalization.
- **Total traffic / bandwidth:** bytes allowed to be retransmitted and service/partner-wide retry budgets.

If uploading 10 GiB requires re-sending everything on each reset, allowing 5 attempts can multiply network traffic severalfold. Pair **resumable protocols with rate/concurrency controls**.

### 16.2. Exponential Backoff and Jitter

One formula:

\[
cap_n = \min(D_{max}, D_{base}\,2^{n-1})
\]

\[
delay_n \sim Uniform(0, cap_n)
\]

With `D_base = 250 ms`, `D_max = 4 s`:

| Retry number | Backoff cap | Full-jitter range |
| ---: | ---: | --- |
| 1 | 250 ms | 0–250 ms |
| 2 | 500 ms | 0–500 ms |
| 3 | 1,000 ms | 0–1,000 ms |
| 4 | 2,000 ms | 0–2,000 ms |
| 5+ | 4,000 ms | 0–4,000 ms |

Jitter prevents synchronized retry storms when an upstream recovers. For `429`/`503` with `Retry-After`, honor the server-requested delay per policy instead of retrying sooner just because local backoff is shorter.

### 16.3. `Retry-After` May Exceed Remaining Time

`Retry-After` can be delta-seconds or an HTTP-date. If the server asks to wait 30 seconds while the inbound request has 3 seconds of deadline left:

- **Do not sleep 30 seconds** and retry for an already-expired SLA.
- Do not ignore `Retry-After` and retry after 100 ms.
- Return an appropriate rate-limited/deferred status, or continue via a durable background workflow if allowed by business rules.
- Never leave an orphaned async retry running after the caller cancelled unless explicitly owned and persisted as a durable job.

### 16.4. Monotonic Deadline Clock in the JVM

```java
import java.time.Duration;

public final class UploadDeadline {
    private final long beginNanos = System.nanoTime();
    private final long budgetNanos;

    public UploadDeadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget <= 0");
        }
        this.budgetNanos = budget.toNanos();
    }

    public Duration remainingOrZero() {
        long left = budgetNanos -
                (System.nanoTime() - beginNanos);
        return left <= 0
                ? Duration.ZERO
                : Duration.ofNanos(left);
    }
}
```

`System.nanoTime()` measures elapsed time within a single process and **must never be sent directly over the network**. Production code should guard `Duration` against overflow, propagate remaining budgets across services via explicit protocols, and account for clock skew if passing absolute wall-clock deadlines.

### 16.5. Estimating Bandwidth Budgets

Before retrying, consider:

- Remaining bytes or full file size to retransmit.
- Observed and p95/p99 throughput.
- Handshakes, proxy/pool leases, checksums, and finalization time.
- `Retry-After` plus backoff.
- Total concurrent uploads and tenant/provider bandwidth caps.

For a 5 GiB file at 20 MiB/s, a single full transmission alone takes ~256 seconds. A 5-second synchronous HTTP upload deadline is clearly impossible. Switch to async durable jobs and resumable uploads instead of cranking up retry counts to overcome physical transfer time.

## 17. HTTP/2, Proxies, `100 Continue`, and Redirects Cannot Rescue One-Shot Bodies

### 17.1. `Expect: 100-continue`

An HTTP client can use `Expect: 100-continue` to wait for server approval before sending a large body. This can avoid transmitting bytes when the server rejects early on auth or size, **yet does not guarantee the server skipped processing if the connection drops**.

In JDK HttpClient:

```java
HttpRequest request = HttpRequest.newBuilder(target)
        .expectContinue(true)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(stagedFile))
        .build();
```

Proxies/gateways and servers handle interim responses differently; test against the real stack. Once body transmission starts, handle failure states as in section 3.

### 17.2. HTTP/2 Stream Resets

HTTP/2 multiplexes many streams over one connection. A stream reset/cancel does not close the entire connection, yet the server may already have read DATA frames and committed side effects before the client observes the failure.

Never conclude “`RST_STREAM` means the server never received the `POST`”. Especially across proxies and CDNs, another layer may already have finished ingesting the payload.

### 17.3. `307`/`308` Redirects and Body Repeatability

`307`/`308` redirects preserve the HTTP method when forwarding to a new URI. The client may need to resend the body to the target URL, which fails with one-shot bodies.

For secure uploads:

- Disable automatic redirects unless explicitly authorized by contract.
- Re-validate scheme, host, port, and IP at every hop against SSRF.
- Never forward Bearer tokens, secrets, or idempotency keys to unapproved origins.
- Never downgrade HTTPS → HTTP.
- Keep the same overall deadline; never reset timeouts at a new hop.
- Consider whether redirecting risks two endpoints accepting side effects.

**HTTP `308 Permanent Redirect`** must not be confused with “resume upload” (though some protocols/providers use dedicated statuses/headers for upload sessions). Follow the server contract rather than guessing from status numbers.

### 17.4. Proxy Buffering and Unknown Outcomes

A proxy may:

1. Receive the full request body from the client.
2. Buffer part or all of it.
3. Forward to the origin afterward.
4. Lose connection with the client before the origin responds.

The client sees an error after sending all bytes without knowing whether the origin committed. Conversely, the client may send only partial bytes to a proxy while the origin is already processing via streaming. **Never infer server state from a client-side progress bar.**

## 18. Cancellation, Backpressure, and Cleanup

### 18.1. When the Caller Cancels Mid-Upload

In `WebClient`:

```java
Mono<String> operation = uploadGateway.uploadReport(
        stagedFile, operationKey);

Mono<String> monitored = operation.doFinally(signal -> {
    // SignalType.CANCEL: subscription cancelled on client side.
    // Record metrics/cleanup only; never assume server rolled back.
    recordUploadSignal(signal);
});
```

If an outer `Mono.timeout` expires, it cancels upstream. Reactor Netty may abort/close the exchange and release buffers, yet the server may still keep processing. Never manually `subscribe()` inside a service and return a separate `Mono` to the controller; an orphan subscription will not receive caller cancellations.

### 18.2. Backpressure Prevents Uncontrolled Buffering

Streaming uploads should read from disk/sources at the pace the network/connector can consume:

- Never `Files.readAllBytes` on multi-GiB files.
- Never `collectList()` all `DataBuffer`s before sending.
- Never use `Flux.create` pushing unchecked into an unbounded queue.
- Use `DataBufferUtils.read`/file resources or a backpressure-aware stream publisher.
- Bound concurrent uploads according to disk IOPS, network bandwidth, and pool capacity.
- Measure actual buffering and memory usage—not just Java heap when using Netty direct memory.

Backpressure **does not solve idempotency** or let you rewind an already-emitted live stream.

### 18.3. Resource Lifecycle Across Success, Error, and Cancel

| Resource | Complete | Error / timeout | Cancel |
| --- | --- | --- | --- |
| File `InputStream` | Close | Close | Best-effort close per publisher/transport |
| Reactive `DataBuffer` | Transferred/released per contract | Release untransferred buffers | Release/discard pending buffers |
| HTTP request body publisher | Terminate | Terminate/error | Cancel subscription |
| HTTP response entity | Consume/close | Consume/close or abort per library | Abort/close |
| Pool connection | Return if reusable | Close/evict if corrupt | Release or close per connector |
| Multipart temp file | Retain until confirmed finalization | Retain for retry/reconcile | Retain or clean up per operation state |
| Upload session | Finalize/close | Query/retry/abort if contract supports | Do not assume abort succeeded |
| Bulkhead permit | Release | Release | Release |

### 18.4. Do Not Open File Handles Too Early

If an upload job can sit in a queue for 10 minutes, do not open `FileInputStream` before scheduling; open at attempt/subscription time. That reduces handle leaks while reinforcing the requirement that staged files stay present and immutable throughout the operation.

### 18.5. Cleanup When the Server Committed but the Response Was Lost

If the client deletes the staged file immediately on HTTP failure, it can no longer retry or reconcile if the provider has not finalized. Yet keeping staged files forever fills the disk. Define a lifecycle:

```text
COMPLETED / FAILED confirmed
     -> clean up source/session per retention policy
UNKNOWN
     -> retain operation record + temporary source
     -> reconcile by key/session/status
     -> resolve as completed/failed/compensate
     -> clean up once confirmed or TTL expires
```

Never delete the source merely on timeout, and never retain sensitive data indefinitely.

## 19. Upload Security, Access Control, and Sensitive Data

Uploads often carry sensitive content, credentials, and file metadata. Alongside retries, enforce:

- HTTPS with valid hostname verification/truststore, plus mTLS if required by contract.
- Service-specific OAuth scopes/audiences; avoid broad tokens and never forward on cross-host redirects.
- Destination allowlists and egress policies; never accept arbitrary caller upload URLs without validation at the connect/network boundary.
- Limits on file size, content type, filename, part count, metadata depth, and per-tenant quotas.
- Protection against path traversal, symlink races, and loose local staging permissions.
- Encryption at rest on staging/object storage when mandated by data policy.
- Temp file cleanup after retention without deleting files still undergoing reconciliation.
- Never log raw bodies, signed upload URLs, access tokens, or checksums if checksums are considered sensitive identifiers.
- Never mark files passing through virus/malware scanning as “downloadable” before scanning/validation completes when required by business policy.
- Cap total bandwidth and concurrent uploads against denial-of-service.

For **presigned upload URLs**, URLs often embed credentials in query strings; exclude raw URLs from logs/traces, prohibit redirects outside approved destinations, and honor expirations and signed methods/headers. If a URL expires between retries, request a new URL via an authorized control plane; that does not mean starting a new logical upload.

## 20. Testing Repeatability Against a Real HTTP Server

Unit tests counting Java `Supplier` invocations are insufficient. Count **HTTP requests received by the server**, verify actual body bytes, headers/keys, and business outcomes.

### 20.1. JDK HttpClient: Supplier Returns a Fresh Stream Across Two Sends

Example using JUnit Jupiter and OkHttp MockWebServer 4.x. The test fixture is small to verify bytes; production must still stream large files.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkReplayableBodyTest {

    @Test
    void newInputStreamPerSendPreservesBody() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("busy"));
        server.enqueue(new MockResponse()
                .setResponseCode(201).setBody("stored"));
        server.start();

        try {
            byte[] payload = "fixed-upload-data"
                    .getBytes(StandardCharsets.UTF_8);
            AtomicInteger streamOpens = new AtomicInteger();

            HttpRequest.BodyPublisher publisher =
                    HttpRequest.BodyPublishers.ofInputStream(() -> {
                        streamOpens.incrementAndGet();
                        return new ByteArrayInputStream(payload);
                    });

            HttpRequest request = HttpRequest.newBuilder(
                            server.url("/upload").uri())
                    .timeout(Duration.ofSeconds(3))
                    .header("Idempotency-Key", "operation-42")
                    .POST(publisher)
                    .build();

            HttpClient client = HttpClient.newHttpClient();
            assertEquals(503, client.send(request,
                    HttpResponse.BodyHandlers.ofString()).statusCode());
            assertEquals(201, client.send(request,
                    HttpResponse.BodyHandlers.ofString()).statusCode());

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertArrayEquals(payload,
                    first.getBody().readByteArray());
            assertArrayEquals(payload,
                    second.getBody().readByteArray());
            assertEquals("operation-42",
                    first.getHeader("Idempotency-Key"));
            assertEquals("operation-42",
                    second.getHeader("Idempotency-Key"));
            assertTrue(streamOpens.get() >= 2);
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

The test explicitly executes **two sends** rather than a real retry policy, verifying wire repeatability of the publisher and key. How often the supplier is called depends on the transport, so assert `>= 2` rather than assuming exactly two in every scenario. Verify response bodies, HTTP attempts, and server contracts separately before automatically retrying 503s.

### 20.2. Testing the One-Shot Anti-Pattern

A test might deliberately construct:

```java
InputStream oneShot =
        new ByteArrayInputStream("first-only".getBytes(UTF_8));
HttpRequest.BodyPublisher unsafe =
        HttpRequest.BodyPublishers.ofInputStream(() -> oneShot);
```

After the first send, the second attempt may emit zero bytes or fail depending on framing and client behavior. Avoid writing brittle assertions expecting “second request is always empty”, since implementations may fail fast. The **proper business assertion** is that retry policies disallow retries on single-stream sources, or require replacing them with a fresh-stream supplier before enabling retries.

### 20.3. WebClient: 503 Then 201, Unchanged File Bytes and Key

Example using `FileSystemResource`, WebClient, Reactor Test, and MockWebServer. Tests operate on tiny fixtures and never hit the public Internet.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class WebClientReplayableUploadTest {
    @TempDir Path tempDir;

    @Test
    void twoAttemptsUseSameFileAndSameOperationKey()
            throws Exception {
        Path file = tempDir.resolve("report.bin");
        byte[] expected = "immutable-file-data"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Files.write(file, expected);

        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("temporary"));
        server.enqueue(new MockResponse()
                .setResponseCode(201).setBody("stored"));
        server.start();

        try {
            WebClient client = WebClient.create(
                    server.url("/").toString());

            Mono<String> upload = Mono.defer(() ->
                    client.post()
                            .uri("/upload")
                            .contentType(
                                    MediaType.APPLICATION_OCTET_STREAM)
                            .header("Idempotency-Key", "op-42")
                            .body(BodyInserters.fromResource(
                                    new FileSystemResource(file)))
                            .retrieve()
                            .bodyToMono(String.class))
                    .retryWhen(Retry.fixedDelay(
                                    1, Duration.ofMillis(20))
                            .filter(error ->
                                    error instanceof
                                            WebClientResponseException ex
                                    && ex.getStatusCode().value() == 503));

            StepVerifier.create(upload)
                    .expectNext("stored")
                    .verifyComplete();

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertArrayEquals(expected, first.getBody().readByteArray());
            assertArrayEquals(expected, second.getBody().readByteArray());
            assertEquals("op-42",
                    first.getHeader("Idempotency-Key"));
            assertEquals("op-42",
                    second.getHeader("Idempotency-Key"));
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This test verifies **two actual HTTP attempts** with identical bytes and key. It **does not prove** the partner stores only a single resource; MockWebServer by default just replays two queued responses. To verify idempotency, the test server must include a **server-side deduplication store**.

### 20.4. Testing That 400/413 Do Not Retry

Fixture:

```text
Server returns: HTTP 413 Content Too Large
Client source: replayable FileSystemResource
Retry filter: allowlist only 429/503

Assert:
  - Caller receives HTTP 413 error.
  - HTTP request count == 1.
  - Never auto-splits multipart or retries the same 10 GiB.
  - If the provider offers a resumable API, caller uses that flow per contract.
```

Similarly, `400`/`415`/`422` require fixing the request/schema/content type first; a replayable body does not make those statuses transient.

## 21. Testing Unknown Outcomes: Server Committed Yet Response Lost

### 21.1. The Most Critical Scenario for POST Uploads

To truly verify **business safety**, build an HTTP server fixture backed by an idempotency-key store:

```mermaid
sequenceDiagram
    participant C as Upload client
    participant S as Test upload server
    participant D as Idempotency store
    C->>S: POST full file key=op-42
    S->>D: Store file/operation atomically
    D-->>S: operationId=upload-1
    Note over C,S: Server closes connection before responding
    S--xC: IOException / no 201 received
    C->>S: GET status by operation key / retry same key
    S->>D: Lookup op-42
    D-->>S: upload-1 already committed
    S-->>C: Same operationId / status
```

**Server-side assertions:**

- The store holds **one** logical upload for `op-42`.
- If a second request uses the same key with a different digest, the server rejects per contract.
- If retry is allowed, key and payload stay unchanged.
- If the provider lacks key/status lookup, the client **never auto-retries blindly** after a connection reset.
- The client reports `UNKNOWN` whenever commit cannot be confirmed.

This test requires stateful server-side fixture logic; two static `MockResponse`s cannot simulate deduplication semantics.

### 21.2. Never Treat Socket Byte Counts as Server ACKs

In fault injection, have the server read `n` bytes and drop, or read all bytes and drop before responding. On the client:

```text
bytes submitted to local transport = 10,000,000
bytes acknowledged by server protocol = unknown
server committed file = unknown
```

Never claim “the server received 10 MB” just because the client's send counter incremented. To resume, query the server's session state.

### 21.3. Testing Mismatches with the Same Idempotency Key

A proper idempotency store distinguishes:

```text
key=op-42, sha256=A -> first commit
key=op-42, sha256=A -> return same logical operation
key=op-42, sha256=B -> conflict / reject mismatched payload
```

If two distinct business operations share one key, that header cannot prevent duplicates safely. Generate keys at the orchestration layer per logical operation, never randomly per HTTP attempt.

## 22. Test Matrix for Upload Retries, Streaming, and Cleanup

| Scenario | Fixture | Expectation |
| --- | --- | --- |
| Small byte array, 503→201 | 2 responses | Same bytes/key, 2 attempts if contract permits |
| Immutable file, 503→201 | `FileSystemResource` | Reopens file, identical body |
| One-shot `InputStream` | Non-rewindable stream | Retries blocked or fail explicitly; no empty upload |
| Multipart with one-shot part | Live stream + file | Never retries entire multipart |
| File modified between attempts | Staging intentionally replaced in test | Hash/size mismatch -> abort, never reuse key |
| 401 expired token | Auth refresh fixture | Bounded retry only if body is replayable |
| 403 | Denied scope | Do not retry |
| 409/412 | Offset or version conflict | Query/resolve state; never loop blindly |
| 413 | Payload too large | Never retry identically |
| 429/503 + `Retry-After` | Delta/date header | Delay honors server and deadline |
| TCP connect failure | Unlistened test port | Classified as unsent; bounded retries |
| Reset mid-body | Server reads partial then closes | Outcome unknown; never assume uncommitted |
| Reset after commit | Store commits then closes | Deduplication/status lookup -> single operation |
| HTTP 202 | Accepted async job | Track operation ID; do not mark completed |
| HTTP 201 response lost | Server commits, client times out | Query status / reconcile |
| Client cancels mid-file | Cancel Reactor/JDK future | Client cleanup; remote state uncertain |
| HTTP/2 stream reset | H2 test fixture | Do not assume origin received no bytes |
| 307 redirect to other origin | 2 servers | Never arbitrarily forward credentials/body |
| Slow streaming body | Slow trickle | Timeouts, deadlines, and cancellation fire cleanly |
| Chunk retry at same offset | Resumable server | No duplicate bytes; valid checksum |
| Offset skew after lost ACK | Query session | Resume from **server-confirmed** offset |
| Chunk checksum mismatch | Server rejects | Stop/fix source; do not finalize |
| Lost finalize response | Complete then drop response | Query final resource; never start a new session |
| Many parallel uploads | Load test with pool/queue | Concurrency/bandwidth remain bounded |
| Disk full or missing source | Simulated storage error | Separate local I/O errors from upstream errors |
| Huge error body | Server 500 + huge payload | Client bounds decoding/logging |
| Cancellation inside multipart | Client cancels mid-part | Streams, buffers, and permits cleaned up |

### 22.1. Measure at Least Three Separate Points

1. **Logical operation:** each user-requested upload, operation ID, key, and final status.
2. **HTTP attempts:** each request issued by the HTTP connector, method, status/error, and bytes sent/received.
3. **Server-side store/session:** each received operation/file/chunk, offset, and commit state.

Measuring only one point fails to distinguish “two attempts, one operation” from “two duplicate operations” or “client timed out after server committed”.

### 22.2. Avoid Running Huge-File Load Tests Accidentally in Normal CI

Unit/integration tests use small payloads while validating bytes, headers, state machines, and cleanup. Stress tests use large sizes, slow networks, HTTP/2, proxies, and fault injection in dedicated quota-bounded isolated environments. Never upload real sensitive data to mock/public servers for testing.

## 23. Anti-Patterns That Lose Data or Create Duplicate Uploads

### 23.1. Retrying Every `IOException` on `POST`

```java
try {
    return upload(file);
} catch (IOException ex) {
    return upload(file); // Wrong when outcome is unknown and there is no dedupe.
}
```

`IOException` does not tell you whether the server committed. Classify the failure phase, verify idempotency/session contracts, and query status before retrying.

### 23.2. Reusing One `InputStream` Across All Attempts

```java
InputStream in = Files.newInputStream(path);
Supplier<InputStream> bad = () -> in; // Wrong: one-shot stream.
```

Each attempt needs an independent source if replaying. A stream from a socket/camera cannot rewind itself; use staging or an offset-based protocol.

### 23.3. Attaching a Fresh Idempotency Key per Retry

```java
Mono<String> bad = Mono.defer(() ->
        sendFile(UUID.randomUUID().toString()))
        .retry(2);
```

Two retries will be treated by the server as two brand-new uploads. Generate the key **before** retry orchestration and keep it constant throughout the logical operation.

### 23.4. Using `Mono.defer` with a Still-One-Shot Body

`Mono.defer` only defers/re-invokes publisher creation; it cannot rewind an already-open `InputStream`. Tests must verify **the bytes of every HTTP attempt**, not just subscription counts.

### 23.5. Buffering Large Files in Heap Just to Enable Retries

```java
byte[] hugeFile = Files.readAllBytes(path); // Can exhaust heap.
```

For large files, use file-based streaming/staging, concurrency limits, and resumable uploads. Heap is not the only resource limit; direct buffers, disk I/O, and network bandwidth also need management.

### 23.6. Treating HTTP Chunked Transfer as Resume

`Transfer-Encoding: chunked` frames a single HTTP message; it **does not** create an upload ID or confirmed offset. If the connection dies, you cannot resume from where the client stopped writing unless the server exposes a resume contract.

### 23.7. Retrying After HTTP 413 Without Changing Anything

The payload exceeded server/proxy limits. Repeating the identical body only adds load. Check file-size limits and media types, switch to a server-supported upload session/chunk protocol, or return an error to the caller.

### 23.8. Treating “Wrote All Bytes” as “Server Completed”

Reading `InputStream` to EOF and completing socket writes do not equal server persistence, commit, virus scanning, or finalization. Wait for the response/status/checksum and handle lost responses properly.

### 23.9. Assuming Timeout/Cancel Rolls Back the File

When the caller times out, the server may already have created the object or job. Never start a new operation before reconciling, and never delete the staged source prematurely.

### 23.10. Sharing a Multipart Map Holding an `InputStreamResource`

One one-shot part renders the whole multipart non-replayable. Use `FileSystemResource`/fresh-stream suppliers, or mark the entire operation non-retryable.

### 23.11. Retrying `429`/`503` Immediately Without an Overall Deadline

Repeatedly re-uploading full files can overwhelm the upstream. Honor `Retry-After`, exponential backoff with jitter, max attempts, retry budgets, and remaining deadlines. Once the caller's request deadline expires, stop silent retries.

### 23.12. Failing to Close Responses/Streams After Errors

Unclosed response bodies hold connections; unreleased pooled `DataBuffer`s leak direct memory; uncleaned temporary staging files fill disks. Test complete, error, and cancel paths.

### 23.13. Logging Raw Upload Bodies or Presigned URLs

Files can hold PII/secrets; presigned URLs carry credentials in query parameters. Log operation IDs, approved service aliases, sizes, digests where policy allows, byte/attempt counters, and error classes; never log raw tokens or bodies.

### 23.14. Uncoordinated Multi-Layer Retries

The HTTP transport, client adapter, gateway, and service mesh may each retry. If every layer allows 3 attempts, a single user action amplifies requests multiplicatively. Assign retry ownership based on **upload semantics**, and measure attempts at both connector and server.

### 23.15. Abandoned Upload Sessions

Resumable/multipart uploads create temporary parts. On client crashes/timeouts, enforce TTLs, abandoned-session cleanup, and reconciliation. Never assume temporary parts vanish automatically after `cancel`.

## 24. Case Scenarios and Solution Guidance

### Scenario A — File Stream Lost Mid-Way

A client uses `ofInputStream(() -> existingStream)`. Attempt 1 sends 60% of the file and resets. Attempt 2 sends an empty body.

**Guidance:** The supplier returns the same stream. Switch to `ofFile(stagedPath)` or a supplier opening a fresh `Files.newInputStream(...)` per attempt after ensuring an immutable file snapshot. Still verify operation idempotency.

### Scenario B — Upload Committed, Yet `201` Response Never Arrived

The server persisted the file and upload record, then the gateway timed out before returning the response. The client wants to retry `POST`.

**Guidance:** Outcome unknown. Query the operation by key/upload ID. If the provider deduplicates matching keys and payloads, you can retry with the same key within the retention contract; otherwise do not retry blindly.

### Scenario C — File Modified Between Two Attempts

A staged file is overwritten by another worker after attempt 1. The client retries with the same key and different bytes.

**Guidance:** Violated invariant. Use immutable versioned / content-addressed staging, verify hash/size, and reject mismatched payloads under the same key. A meaningful file change is a distinct logical upload operation.

### Scenario D — Multipart with Two Files and One Live Stream

Files A and B come from disk (replayable), while part C comes from a live camera `InputStream`. The upload resets.

**Guidance:** The whole multipart request **is non-replayable** because of the single one-shot part. Stage the live source first or use a checkpointed stream/session protocol; disable automatic retries for the multipart call.

### Scenario E — `429` Response with `Retry-After` Longer Than Deadline

The provider asks to wait 60 seconds while the caller has 4 seconds left.

**Guidance:** Do not retry inside the current operation. Return a rate-limited/deferred status; if background processing is desired, persist a durable operation and schedule per `Retry-After` outside the inbound request.

### Scenario F — Idempotent `PUT`, Yet `If-Match` Returns `412`

Attempt 1 `PUT` succeeded, response lost. Attempt 2 with the stale `If-Match` ETag gets `412`.

**Guidance:** Do not treat `412` as a transient network error. Query the resource/version and verify content/digest; attempt 1 may already have succeeded. Never blindly fetch the new ETag and overwrite a newer version without a business decision.

### Scenario G — Client Sent 700 MiB, Server ACKs 512 MiB

The client thinks it uploaded 700 MiB and plans to resume at 700 MiB.

**Guidance:** Resume from the **server-confirmed offset 512 MiB** per protocol, not from local write progress. Resend any chunk whose ACK was lost with its key/offset/checksum so the server deduplicates.

### Scenario H — Can `multipart/form-data` Be Resumed?

A 5 GiB multipart request disconnects inside part three. A developer wants to resume sending the HTTP body right after the broken boundary.

**Guidance:** A single `multipart/form-data` HTTP message has no upload-offset protocol. Use a provider-supported resumable/chunked multipart API, or re-send the whole request only when replayable and idempotent.

### Scenario I — `WebClient` Retrying on a Hot Publisher

A `Flux<DataBuffer>` from Kafka/live sensors emitted data before a retry. `retryWhen` subscribes again, yet earlier bytes are gone.

**Guidance:** Hot/one-shot publishers do not replay history. You need a durable offset-based log, file staging, or a replayable source factory. Never expect `Mono.defer` to recreate lost bytes.

### Scenario J — Body Checksum Differs on Re-Upload

File contents match, yet multipart boundaries differ across attempts; the server verifies SHA-256 over the whole multipart HTTP entity and reports a mismatch.

**Guidance:** Distinguish logical file digests from wire multipart digests. The idempotency/checksum contract must define a canonical payload; if whole-multipart hashing is mandatory, the serializer must emit deterministic bytes or the server must support semantic checksums. Never simply disable integrity checks.

### Scenario K — 10 GiB Upload Inside a 3-Second HTTP Deadline

The real connection delivers 25 MiB/s. Someone configures three retries with a 3-second per-attempt timeout.

**Guidance:** Even a single full transfer takes hundreds of seconds. Move to an async durable job and resumable upload; separate the SLA for accepting the job from the SLA for completing the upload. Never add retries to solve missing physical transfer time.

### Scenario L — Cancel After 100% Upload: What About the Server?

The client finishes sending the file and cancels while waiting for virus scanning. The UI displays “cancelled”.

**Guidance:** You only know the client stopped waiting. The server may have saved the file and still be scanning. Separate `CANCEL_REQUESTED` from confirmed `CANCELLED`/`COMPLETED`; if an abort API exists, call it per contract and query status.

### Scenario M — Source Deleted After Timeout

An upload job times out, and cleanup immediately deletes the staged file. Later reconciliation confirms the server never committed and retry is needed.

**Guidance:** You cannot replay once the source is gone. Staging lifecycles must preserve bytes across `UNKNOWN`/reconciliation states until resolved or retention expires. Prevent unbounded growth via TTLs and storage quotas.

### Scenario N — HTTP Client Upgrade Suddenly Increases Retries

After upgrading the library, the transport follows redirects / recovers connections more aggressively. The app still retries twice, yet the origin sees six attempts.

**Guidance:** Audit transport auto-retries, redirects, authentication follow-ups, gateway/service-mesh retries, and `retryWhen`. Count actual wire requests; never equate Java method calls with HTTP attempts.

### Scenario O — `202 Accepted` Yet Upload Not Ready

The server returns `202` and an operation ID. The client immediately marks the upload `COMPLETED`.

**Guidance:** `202` means accepted for processing only. Poll or await callbacks on the operation ID for final status, verifying checksums and business outcomes. Never re-POST just because the background job is still running.

## 25. Checklist Before Enabling Upload Retries in Production

### Semantics and Server Contract

- [ ] Know whether the endpoint is `PUT`/`POST`/`PATCH` and the side effects of each call.
- [ ] Classify failures: definitely not sent, HTTP response received, outcome unknown.
- [ ] Have an idempotency/deduplication contract before retrying any `POST` that might have been processed.
- [ ] Keep the same operation ID/key, payload, and metadata across attempts.
- [ ] Know key scope, retention window, concurrent-key behavior, and mismatch policy.
- [ ] Have a status-lookup API or reconciliation workflow for unknown outcomes.
- [ ] Handle `200`/`201`/`202`/`204`, `409`/`412`, `413`, `429`/`503`/`504` per contract.
- [ ] Never treat a single chunk ACK as final business completion.

### Body Source and Data

- [ ] Verify the body source is replayable, not merely labeled “streaming”.
- [ ] `InputStream` suppliers open a **fresh stream** per attempt; never reuse objects.
- [ ] File/`Path` sources are staged and immutable across the whole operation.
- [ ] Size, digest, content type, and metadata remain stable.
- [ ] Any one-shot part disables automatic retries for the entire multipart request.
- [ ] Never use `readAllBytes` for large payloads that pressure heap.
- [ ] Never enable retries merely because `Mono.defer` wraps a one-shot underlying source.
- [ ] Never `cache()` or share pooled `DataBuffer`s without an explicit lifecycle.
- [ ] Have a strategy for live streams: durable logs/staging or no retries.
- [ ] Enforce per-tenant quotas, staging permissions, and temp file cleanup.

### HTTP Client, Transport, and Security

- [ ] Use JDK `ofFile`/`ofInputStream` per their repeatability contract.
- [ ] Verify streaming/buffering behavior of real `RestClient` converters and request factories.
- [ ] Ensure `WebClient` body publishers are cold, create fresh sources per subscription, and support backpressure.
- [ ] Configure Apache HC5 entities / OkHttp `RequestBody` `isOneShot` accurately.
- [ ] Test `100 Continue`, HTTP/2, redirects, proxies, and auth follow-ups against the real stack.
- [ ] Never follow cross-origin redirects with tokens/bodies without a target approval policy.
- [ ] Enforce HTTPS/TLS verification, mTLS, OAuth scopes, and egress policies.
- [ ] Close/release response/error bodies and data buffers on complete/error/cancel.
- [ ] Bound size, stream length, time, and concurrent uploads.

### Retry Policy and Budgets

- [ ] Allowlist statuses/errors per API; never retry every `IOException`.
- [ ] Never blindly retry `400`/`403`/`413`/`415`/`422`.
- [ ] Bound `401` token refreshes and require a replayable body.
- [ ] Honor `Retry-After` on `429`/`503`; apply jittered backoff otherwise.
- [ ] Define max attempts unambiguously as **total attempts** vs. retries.
- [ ] Enforce a total deadline covering upload, backoff, token refresh, retries, and finalization.
- [ ] Never launch a new attempt once the caller cancels or the operation deadline expires.
- [ ] Enforce retry budgets and bandwidth/concurrency controls against retry storms.
- [ ] Prevent transport, app, gateway, and service mesh from stacking uncoordinated retries.
- [ ] Keep identical logical bytes/key across retries rather than creating random new operations.

### Resumable Uploads and Cleanup

- [ ] For large files, evaluate resumable sessions over full-file retries.
- [ ] Obtain offsets/part state from **server-confirmed ACKs**, never local `bytesWritten`.
- [ ] Attach IDs/offsets and checksums to chunks per contract.
- [ ] Configure upload session TTLs, finalization, abort/reconciliation, and abandoned-part cleanup.
- [ ] Never treat timeouts/cancellations as server rollbacks.
- [ ] Retain staged sources during `UNKNOWN` outcomes until reconciled or retention expires.
- [ ] Verify final digest/size and server operation status.

### Testing and Operations

- [ ] Test two attempts on a replayable file: identical wire content and key.
- [ ] Test one-shot streams either forbid retries or fail explicitly.
- [ ] Test `503→201`, no-retry `413`, bounded `401` follow-up, and `429 Retry-After`.
- [ ] Test mid-body resets, post-commit resets, and lost responses.
- [ ] Test idempotency deduplication: two attempts yielding one logical upload.
- [ ] Test rejecting mismatched digests under the same key.
- [ ] Test resume offset skew, duplicate chunks, and lost finalize responses.
- [ ] Test cancellation releasing streams, connections, buffers, permits, and temporary resources.
- [ ] Separate metrics for logical operations, HTTP attempts, bytes sent, upload offsets, retries, and unknown outcomes.
- [ ] Exclude raw file contents, tokens, presigned URLs, and PII from logs/traces.
- [ ] Configure alerts for repeated upload failures, bandwidth amplification, disk fullness, and orphan upload sessions.

## 26. Technical Decision Summary

Before enabling upload retries, follow this order:

```mermaid
flowchart TD
    A["Upload failure / uncertain response"] --> B{"HTTP response received?"}
    B -- "Yes" --> C["Classify status + provider contract"]
    B -- "No" --> D{"Definitely not sent?"}
    D -- "Unclear" --> E["OUTCOME_UNKNOWN"]
    D -- "Definitely not sent" --> F["Check transient failure"]
    C --> G{"Retryable per contract?"}
    F --> G
    E --> H{"Idempotency / status lookup available?"}
    H -- "No" --> X["STOP: reconcile / return UNKNOWN"]
    H -- "Yes" --> I["Query status or retry same key per contract"]
    G -- "No" --> Y["STOP: fix input/auth/state or return error"]
    G -- "Yes" --> I
    I --> J{"Body replayable?"}
    J -- "No" --> K{"Resumable upload supported?"}
    K -- "Yes" --> L["Query server offset and resume"]
    K -- "No" --> Z["STOP: restage or require fresh source"]
    J -- "Yes" --> M{"Deadline, attempts, retry budget remaining?"}
    M -- "No" --> X
    M -- "Yes" --> N["Retry same logical bytes + key, with backoff"]
    N --> O["Verify server ACK/final status/checksum"]
    L --> O
```

**Conclusion:** For files and streaming, retry decisions are sound only when all three layers align: **(1) the body can be replayed completely**, **(2) the operation is safe to repeat or backed by an idempotency/resume contract**, and **(3) deadline, attempt, and bandwidth budgets remain**. File-based streams can be replayable when opening fresh handles from an immutable snapshot; `InputStream`s, live publishers, or multipart requests with any one-shot part may not be. When connections reset or responses vanish, the server may already have committed: **never infer business failure from a transport error**. For large uploads, prefer resumable protocols with server-confirmed offsets and checksums over re-sending whole files; always test real wire bytes, HTTP attempt counts, operation IDs, and resource cleanup.
