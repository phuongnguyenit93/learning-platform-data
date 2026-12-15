# Request size limit

## 1. Why is request size a security requirement?

An API can authenticate and authorize properly yet still suffer resource exhaustion when ingesting oversized payloads. Before reaching business logic, a request may already consume proxy buffers, temporary file space, decompression memory, and parser memory. Afterward, data continues converting into strings, JSON trees, or Java object graphs.

**Request size limit** is an enforceable boundary on the size and structure of data an API operation accepts. The goal is keeping ingestion costs within the designed budget, rejecting out-of-contract data, and preventing side effects from partial processing.

An unclear example:

> The API must limit requests to 1 MB.

This requirement lacks many decisions: how many bytes MB represents, whether the limit includes headers or body only, whether it applies before or after decompression, how multipart is handled, and what the system must do when exceeding the threshold.

A more concrete requirement:

> For the report import v1 operation, total body size after removing HTTP framing and before `Content-Encoding` decoding must not exceed 1,048,576 bytes; post-decoding body size must also not exceed 1,048,576 bytes. The service must verify actual byte counts while reading, even when `Content-Length` is absent. Requests exceeding either limit must create neither report records nor successful import jobs.

Size limits are part of availability protection, not the complete anti-DoS solution. Limiting total requests, avoiding input-driven allocations, and controlling read durations are measures discussed in the [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html).

## 2. Specify which data layer is being measured

### 2.1. Bytes at each boundary are not the same

A request can pass through these stages:

```text
Client
  -> HTTP server handles framing / DATA frames
  -> body still with Content-Encoding, if present
  -> Content-Encoding decoder
  -> content bytes fed into parser
  -> JSON / multipart / business object structure
```

For this lesson, use these quantities:

- `B_encoded`: body byte count after HTTP framing handling, before `Content-Encoding` decoding.
- `B_decoded`: content byte count after `Content-Encoding` decoding, before parsing JSON or another application format.
- `S_parsed`: size and complexity of the post-parse structure, controlled by separate limits.

Two independent conditions are:

```text
B_encoded <= L_encoded
B_decoded <= L_decoded
```

If the request is uncompressed, the two byte counts may match across these boundaries. If gzip is used, a small body can decompress into far larger content. Even when setting both limits to the same value, checks are still required at both locations if compression is supported.

Body limits do not encompass all protocol costs. Request targets, query strings, headers, trailers, and frame or chunk counts have separate budgets suited to the HTTP server and protocol in use. Do not call a body limit a "total request" limit if those other parts are excluded from measurement.

### 2.2. Bytes do not equal characters

With UTF-8 and Java strings, you may encounter:

| Value | Unicode code points | UTF-16 code units in Java | UTF-8 bytes |
| --- | --- | --- | --- |
| `A` | 1 | 1 | 1 |
| `ế` precomposed | 1 | 1 | 3 |
| `🙂` | 1 | 2 | 4 |

Beyond field values, JSON also includes quotes, field names, delimiters, and whitespace. A value can also be represented with escapes in the source document. Thus, `String.length()` of a field is not the byte size of the request body.

Requirements should state exact byte counts or unambiguous units:

```text
1 KiB = 1,024 bytes
1 MiB = 1,048,576 bytes
```

If an organization uses decimal MB, explicitly state the corresponding byte count. Do not let the proxy use one interpretation, client documentation another, and tests compare by character count.

## 3. Turn risks into a limit profile

### 3.1. Illustrative scenario

Suppose the platform has a JSON report import API:

```http
POST /v1/report-imports
Content-Type: application/json
```

The system may accept uncompressed or gzipped requests per contract. Callers must hold import permission, yet that permission does not allow exceeding the resource budget. All figures below are illustrative choices, not production configuration.

| Quantity | Illustrative limit | Enforcement boundary |
| --- | --- | --- |
| Body before content coding decoding | 1,048,576 bytes | Upon body ingestion at ingress and applicable service entry paths |
| Body after decoding | 1,048,576 bytes | Decoder output, prior to parser |
| Content coding | Uncompressed or exactly one gzip layer | Metadata inspection and decoding path |
| Reports in a single request | 1,000 | Parser or validation before business processing |
| JSON depth | 32 levels per chosen parser's convention | During parsing |
| Body reception duration | Max 15 seconds total | Clock starting from beginning of body reception phase |
| Idle stall interval | Max 3 seconds per operational contract | Reader layer or HTTP server with suitable mechanism |

Depth limits must align with how the parser counts root, object, and array nesting; do not state a number expecting every implementation to interpret it identically. Timeouts must also define their start milestone and which steps fall within the deadline.

A request under the byte limit is not necessarily valid in schema or permissions. A request containing 1,001 reports can still be rejected even at only a few hundred KiB. These conditions combine to form the ingestion contract rather than replacing one another.

### 3.2. Requirements assignable to implementation teams

| ID | Requirement | Expected acceptance evidence |
| --- | --- | --- |
| SIZE-01 | Must enforce `B_encoded` by actual byte count, not solely declared length | Bodies with and without known length |
| SIZE-02 | Must halt processing when `B_decoded` exceeds the limit | Small compressed payload whose decompressed output is oversized |
| SIZE-03 | Must apply profile per operation; disallow client-chosen limits | Modifying headers, methods, or equivalent paths |
| SIZE-04 | Requests rejected for size must not commit business changes | Inspect data, jobs, and side effects |
| SIZE-05 | Every permitted entry path to the function must have appropriate controls | Via gateway and actual existing service call paths |
| SIZE-06 | Buffers, temporary files, and read tasks must be released upon rejection | Connection drops, parse errors, and concurrent requests |
| SIZE-07 | Must enforce related structural, timing, and aggregate load limits | Deep JSON, many elements, slow reads, and concurrent load |
| SIZE-08 | Responses and telemetry must identify which limit type was exceeded | Error code, rejection layer, and profile name |

Each requirement needs an owner. For instance, the platform team owns ingress limits; the service team owns post-decoding byte counts and business limits; operations owns temporary storage quotas and alerts. Shared involvement does not mean a requirement can lack a final accountable owner.

## 4. `Content-Length` supports early rejection only

### 4.1. Reject early if possible, yet still count while reading

If valid metadata shows the body definitely exceeds the profile, the ingestion layer can reject before reading everything. This saves resources. However, never use client-declared length to skip actual byte counting or allocate an arbitrarily sized buffer.

Cases to distinguish:

| Case | Contract handling |
| --- | --- |
| Valid declared length exceeding limit | Reject early if ingestion layer has sufficient info |
| Declared length within limit | Still enforce limit during ingestion and decoding |
| Unknown length with valid framing | Count bytes through the stream |
| Invalid length metadata or framing | HTTP layer handles as protocol error; do not pass to business logic as valid body |
| Small pre-decompression body exceeding limit after decompression | Reject at post-decoding limit |

HTTP/1.1 requests may use chunked framing; HTTP/2 transports bodies differently. Limits must cover all supported protocol paths. Do not force applications to manually parse chunks just to count bytes when the HTTP server already handles de-framing.

### 4.2. Framing errors differ from size exceedance

If proxy and backend interpret request boundaries differently, that is a protocol issue potentially involving request smuggling. Do not fix it by ignoring an inconvenient header or trusting the smaller value to let requests pass. Rules on message body length and conflicting cases in HTTP/1.1 are specified in [RFC 9112, Section 6.3](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3).

An implementation policy may reject requests with ambiguous framing metadata at the HTTP layer. That policy must be consistent across hops and use compliant protocol implementations. This is not the responsibility of a JSON reader inside a controller.

Size-exceedance test cases should use validly framed bodies. Tests with malformed `Content-Length` or conflicting metadata should be separated into protocol tests, so teams do not falsely conclude every ingestion error must return 413.

## 5. Place controls before heavy resource consumption

### 5.1. Multiple defense layers, each with measurement points

```text
Ingress / reverse proxy
  - body limit at ingestion edge
  - header, read-timeout, and connection limits
             |
             v
HTTP server / container
  - framing, transport limits, and appropriate multipart limits
             |
             v
Content-coding decoder
  - output byte budget and processing time budget
             |
             v
Parser
  - depth, token / element / field counts per profile
             |
             v
Validation and business logic
  - record count, field lengths, permissions, atomicity
```

If a filter checks length after the framework has already buffered the entire body, it fails to protect the buffering step before it. Similarly, catching an exception in a controller does not prove the multipart parser did not already write huge volumes to disk.

Requirements must state control placement relative to resource-consuming steps. "Check as early as possible" should be made concrete using the stack's actual execution path and evidence.

### 5.2. Take the minimum only when limits measure the same representation layer

If three layers count the same body byte type under the same convention, the effective limit along that path can be the minimum. However, do not compare one layer's pre-compression limit against another layer's post-decompression limit to infer the system is fully protected.

For example, the proxy limits gzip bodies to 1 MiB while the application leaves decompressed output unbounded. Having string-length checks after parsing does not protect the decompressor or parser upstream.

When one layer decompresses and forwards content downstream, specify which representation the next layer receives and how metadata is updated. Never let the backend decompress a second time because headers still describe the old representation.

### 5.3. Keep contracts aligned between public and internal paths

If only the gateway enforces limits while the backend remains directly callable, internal paths can become bypasses. Restrict connections so the backend accepts traffic only from authorized sources, or maintain corresponding backend controls per architecture.

Replay tasks, queue imports, or admin tools also need their own data profiles if feeding content into the same parser. Do not assume queued messages or staff-uploaded files are small and trustworthy.

## 6. Decompression: output bounds matter more than a small header

### 6.1. HTTP compression introduces another boundary

A 20 KiB gzip body can decompress to over 1 MiB. If the application decompresses everything into memory before checking, the post-decompression limit arrived too late for that allocation.

Requirements should mandate that decoders or output readers enforce an incremental budget. Upon exceeding the budget, halt the pipeline, cancel related work, and never pass truncated data to business logic.

A conceptual pipeline:

```text
body with content coding
    -> encoded byte counter
    -> selected decoder
    -> bounded decoded byte counter / reader
    -> parser with structural limits
```

Counting output does not by itself guarantee decompression CPU stays small. Add time budgets and proper cancellation support. Also inspect whether the decoder maintains its own internal buffer or read-ahead; a limit at the reading layer does not prove the entire stack touches only an exact byte count.

### 6.2. Compression ratio is only a supplementary control

You can monitor the `B_decoded / B_encoded` ratio, but do not use it to replace absolute limits. Low-ratio data can still be huge if input size is large enough. Conversely, legitimate text can compress extremely well.

If applying a ratio limit, specify how to compute it when initial encoded bytes are tiny, when evaluation occurs, and how multi-member or multi-coding streams behave. Do not deploy an arbitrary division check and treat every rejection as an attack.

The illustrative profile permits only uncompressed payloads or one gzip layer. Other codings or stacked codings are rejected per format contract. Disabling request compression is also a valid choice if business needs do not require it, provided that decision is published to clients.

### 6.3. ZIP files inside the body are a separate problem

`Content-Encoding: gzip` describes HTTP content representation. A ZIP file uploaded via multipart is application data. HTTP post-decoding body limits do not bound total storage after the application unpacks a ZIP archive.

If a feature processes archives, establish separate budgets for total unpacked bytes, entry count, nesting depth, duration, and storage area. Guidance on file size limits and post-extraction checks is given in the [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

## 7. Multipart requires multiple simultaneous limits

Suppose a dedicated API allows uploading up to two attachments. An illustrative profile might be:

| Component | Illustrative limit |
| --- | --- |
| Total multipart body | 12 MiB, including boundaries, part headers, and text fields |
| Per file | 5 MiB of file data |
| File count | 2 |
| Total part count | 8 |
| Per text metadata field | 16 KiB per specified representation |

Per-file limits do not replace total request limits. Many small files or many text fields can still exhaust the budget. Conversely, total body limits do not replace per-file or part-count policies.

Filenames, part headers, and non-file fields also consume resources. If a parser allows tens of thousands of tiny parts, total bytes might stay modest while object allocation overhead spikes. Check container configurability and add controls where needed.

When multipart uses temporary files, requirements should specify:

- Allowed directory or storage target and corresponding access permissions.
- Total temporary storage budget and concurrent upload limits.
- How already-written data is reclaimed upon limit exceedance or client disconnect.
- Cleanup deadline for leftover data after process crashes.
- Condition to publish files or advance business state only after upload completes.

Do not take client-declared sizes as proof that disk quota suffices. Count actual data and control total active resource consumption. Temporary files from rejected uploads must also never become valid download URLs.

## 8. Java example: bounded decoded body reading

The code below illustrates reading a content stream selected at the right boundary. It suits small bodies contracted for in-memory holding, not a general solution for large uploads.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class LimitedBodyReader {
    private static final int MAX_IN_MEMORY_BYTES = 1_048_576;

    private LimitedBodyReader() {
    }

    public static byte[] readDecodedBody(InputStream decoded, int limit)
            throws IOException {
        Objects.requireNonNull(decoded, "decoded");
        if (limit < 0 || limit > MAX_IN_MEMORY_BYTES) {
            throw new IllegalArgumentException("Invalid body limit");
        }

        ByteArrayOutputStream output = new ByteArrayOutputStream(
                Math.min(8_192, limit));
        byte[] buffer = new byte[8_192];
        long accepted = 0;

        while (true) {
            // Read at most one byte beyond remaining budget
            // to distinguish exact-limit bodies from oversized bodies.
            int wanted = (int) Math.min(
                    buffer.length, (long) limit - accepted + 1L);
            int count = decoded.read(buffer, 0, wanted);

            if (count == -1) {
                return output.toByteArray();
            }
            if (count == 0) {
                throw new IOException("Input stream made no progress");
            }
            if (accepted + count > limit) {
                throw new BodyTooLargeException(limit);
            }

            output.write(buffer, 0, count);
            accepted += count;
        }
    }

    public static final class BodyTooLargeException extends IOException {
        private final int limit;

        public BodyTooLargeException(int limit) {
            super("Decoded request body exceeds the configured limit");
            this.limit = limit;
        }

        public int limit() {
            return limit;
        }
    }
}
```

Properties to understand accurately:

- The method distrusts `Content-Length`; it counts bytes actually read from the passed stream.
- A body exactly equal to `limit` still requires confirming EOF. The method performs a probe read for the remainder rather than truncating the stream and declaring success.
- Excess bytes pushing past the limit are never written into the returned result. It throws an exception instead of returning a truncated body.
- The method does not close the stream; stream lifecycle belongs to the caller or HTTP container per integration contract.
- Budget arithmetic uses `long` to avoid overflowing `limit + 1` in `int`.

This method does not by itself enforce encoded limits, decompression, timeouts, schema validation, or HTTP container resource cleanup. Passing an undecoded gzip stream into it counts gzip bytes, not decoded content. A method name does not alter the stream's actual pipeline position.

The probe read may block if the client has not sent the next chunk or closed the body; hence integration layers need deadlines and cancellation. When wrapping a decoder stream, the decoder may also read ahead or allocate its own buffers. This code bounds only what it accepts into the result buffer, rather than claiming an absolute cap on every byte touching the entire stack.

Do not use `InputStream.available()` to decide total request size: that API reports bytes readable without blocking per implementation, not total content length. Also avoid calling `readAllBytes()` on an unprotected stream and checking length afterward. See the contract in [Java SE 21 InputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html).

For large bodies, design streaming to quota-controlled storage or bounded parsers while keeping the rule never to commit truncated data. Merely switching from a byte array to a disk file without size limits moves the risk from heap to disk.

## 9. Configuration examples and their real scope

### 9.1. NGINX reverse proxy

Example for the report import path:

```nginx
location = /v1/report-imports {
    client_max_body_size 1048576;
    client_body_timeout 3s;
    proxy_pass http://report_service;
}
```

`client_max_body_size` bounds the body at the NGINX layer and can return 413 upon exceedance. A value of `0` disables size checking, rather than forbidding all bodies. `client_body_timeout` sets the interval between consecutive reads, not the total request reception deadline. These behaviors are documented in the [ngx_http_core_module documentation](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size).

These two directives do not prove that post-decompression byte limits, the 15-second total deadline, or JSON depth limits are enforced. Check the actual pipeline, whether modules transform the body, and configs at other layers.

Paths must be managed per actual route. Another location, API alias, or old version may carry a different profile. Do not test one route and conclude the entire import feature is covered.

### 9.2. Spring Boot Servlet multipart

Example expressing per-file and total multipart limits in explicit byte counts:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 5242880B
      max-request-size: 12582912B
      file-size-threshold: 0B
```

These properties belong to Servlet multipart configuration; they do not automatically cap JSON bodies for every request. `file-size-threshold` governs when file data spills to disk, not total storage quota. Property meanings are described in [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html#appendix.application-properties.web).

When applying them, check the Spring Boot version, container, and actual application stack. Do not infer from a container's form POST limit that all JSON bodies or reactive streams are protected. This snippet also excludes part counts, file counts, storage quotas, and cleanup policies.

These snippets only illustrate mapping part of a requirement into technology. They are not acceptance evidence for a project whose actual processing path has not been tested.

## 10. Rejection behavior must be safe and operable

### 10.1. Return errors matching the cause

When the server rejects because content is too large, the appropriate code is `413 Content Too Large`. If the condition is temporary, the HTTP standard recommends `Retry-After` to indicate when to retry. See [RFC 9110, Section 15.5.14](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.14).

With fixed contract limits, merely waiting and resending the same body usually fails; clients must shrink the payload or use a supported upload flow. Do not attach `Retry-After` arbitrarily when the system has no time-based recovery condition.

An application response might look like:

```json
{
  "code": "REQUEST_BODY_TOO_LARGE",
  "message": "Request content exceeds the operation's limit.",
  "requestId": "req-size-example-001"
}
```

If a proxy rejects before the application, the error structure may come from the proxy. Contracts need to decide whether to normalize edge responses or publish supported error formats. Do not require the application to alter a response for a request it never received.

Distinguish 413 from 429 caused by rate or request quotas, 415 from unsupported media types, and protocol errors from bad framing. Status codes help clients react properly; do not map every stream read exception to "body too large."

### 10.2. Never truncate a body and process it as a valid request

A flawed overflow guard reads only the first N bytes and passes them to the parser without detecting trailing data. If those N bytes happen to look valid or the parser accepts the prefix, business logic may process something different from what the client sent.

Requirements must distinguish "read the entire valid body within limit" from "stopped reading because budget ran out." The latter is a rejection, not a partial successful import, unless the product specifies a streaming protocol with per-record semantics.

For the illustrative report import API, create jobs or commit data only after the body completes within limits and passes required validation. Never send notifications, persist official data, or keep success state from a rejected body.

### 10.3. Halt reading and manage connections

Once exceedance is detected, do not drain an unbounded remainder solely to keep the connection open. Let the HTTP server or framework close the connection, perform a bounded drain, or reset the stream per protocol.

On reused connections, unprocessed body bytes must not bleed into the next request due to flawed framing handling. In multiplexed environments, cancellation policy should match stream scope and implementation capabilities. That is why testing through real servers and proxies is needed, rather than testing a reader function solely with a `ByteArrayInputStream`.

`Expect: 100-continue` can assist early rejection in certain flows, yet does not replace actual limits. Clients may omit it, and an intermediary may already handle it before requests reach the application.

## 11. Per-request limits must pair with aggregate budgets

### 11.1. Many valid requests can still exhaust memory

If each decoded body is allowed 1 MiB and 200 requests hold entire bodies in memory simultaneously, raw body data alone occupies roughly 200 MiB—before counting buffer copies, strings, parse trees, domain objects, and framework overhead.

A simple budget model:

```text
Estimated peak memory
  = concurrent requests
      * (body buffer + decoded storage + parse tree + copies)
    + service baseline budget
```

Components must be measured or grounded in estimates on the real stack. `ByteArrayOutputStream.toByteArray()` in the example allocates an additional result array; hence a 1 MiB body limit must not be treated as a 1 MiB per-request heap ceiling.

Coordinate size limits with active read counts, active parse counts, tenant quotas, queues, and admission control. Autoscaling more instances also does not protect shared temporary storage or a dependent service with a global quota.

### 11.2. Small bodies sent slowly still consume resources

A client can trickle a few bytes periodically to keep a connection alive. An idle timeout between two reads is not a deadline for the entire body. If only an idle timeout is configured, a client sending often enough can drag out ingestion.

Timing requirements should separate:

- Header reception duration.
- Stall interval without progress while receiving body.
- Total deadline for the body reception phase.
- Decoding and parsing duration.
- Cancellation and resource reclamation when budget expires.

Values must suit legitimate user network conditions. If a feature truly requires large uploads over slow links, design a dedicated flow with quotas, authentication, and resumable mechanics rather than raising limits unboundedly across all JSON APIs.

## 12. Acceptance plan at boundaries and across the full pipeline

The cases below form a verification plan for the illustrative profile, not claims of tests run on a production system.

| Case | Data or condition | Outcome to observe |
| --- | --- | --- |
| Below limit | Valid body of size `L - 1` | Proceeds to remaining checks |
| At limit | Valid body of size `L` with proper EOF | Not rejected due to off-by-one boundary comparison |
| One byte over | Valid body of size `L + 1` | Rejected, no business commit |
| Large declared length | Valid metadata showing exceedance | Rejected early per ingestion layer capability |
| Unknown length | Validly framed stream without known length | Limit still enforced by actual byte count |
| Many small chunks | Total body exceeds limit across multiple chunks | Counter never resets per chunk |
| HTTP/2 | Oversized body over supported HTTP/2 path | Limit remains effective |
| Small compressed, large decoded | Gzip under `L_encoded`, output exceeds `L_decoded` | Halts at decoded limit without full parse |
| Multi-byte Unicode | JSON with Vietnamese or non-BMP characters | Compared by bytes at boundary, not `String.length()` |
| Overly complex structure | Body under byte threshold yet too deep or too many records | Rejected per appropriate structural limit |
| Multipart multiple files | Each file under limit, total request exceeds | Total request rejected and temp data reclaimed |
| Many small parts | Total bytes under limit, part count exceeds profile | Object allocation overhead remains bounded |
| Slow read | Trickles progress yet exceeds total deadline | Terminated per timing policy |
| Mid-stream disconnect | Client drops after buffers or temp files exist | No successful job created; resources released |
| Concurrency | Multiple in-limit bodies arrive simultaneously | Total budget and other services remain protected |
| Alternate paths | Legacy routes, permitted internal backends, replay tasks | No path bypasses mandatory controls |

### 12.1. Craft test data in exact units

To test byte boundaries, generate valid documents and measure the byte size of the actually transmitted representation. Do not infer from character count or parsed object size. For gzip, record both encoded and decoded sizes separately; for multipart, include body overhead.

The `L` case proves the size limit only if the document is also well-formed. Slicing random JSON at exactly L bytes and receiving a parse error does not prove the system accepts or rejects accurately at the size boundary.

Malformed framing tests must verify protocol behavior separately. Never use a request with conflicting metadata as a substitute for a valid unknown-length stream test.

### 12.2. Observe more than status codes

A 413 response does not prove resources are protected if the proxy already wrote GiB to disk before returning the error. Acceptance evidence should cover:

- Detection layer and applied limit value.
- Byte count observed at the measurement point, noting whether it stopped at the detection threshold.
- Memory, temporary storage, and background work during relevant test cases.
- Business data and queues showing zero out-of-contract side effects.
- Resource reclamation after errors, timeouts, or disconnects.
- Subsequent valid requests still succeed under designed load.

Not every measurement must equal L to the exact byte. Buffering, probe reads, and read-ahead can cause bounded overshoot; define an acceptable overhead budget and prove it does not grow with arbitrary unbounded bodies.

## 13. Telemetry, configuration changes, and exceptions

Rejection events should capture normalized route, profile name, limit type, detection layer, and request ID if available. Record only bytes actually observed; do not attribute a total request size the system never finished reading.

Do not log raw rejected bodies: they may be huge, sensitive, or crafted to exhaust log storage. Metric names should use labels with finite cardinality, such as route template and error type; avoid placing arbitrary URLs or tenants in labels that cause unbounded cardinality growth.

During spikes in size errors, distinguish clients violating the contract, unannounced profile changes, and abusive activity. Correlate rejection rates, temp storage usage, decompression errors, and read durations. Strong protective limits without diagnostic capability can still cause prolonged outages for legitimate clients.

Limit changes must be evaluated across the entire pipeline. Raising the application to 4 MiB while the proxy remains 1 MiB breaks documented functionality; raising the proxy before parser or storage budgets are adjusted opens new risks.

Exceptions for a large import feature require explicit route, allowed identity, duration, quota, and separate capacity evidence. Never use a global "unlimited" setting to solve a rare case, and never let a temporary exception become an unmanaged default.

## 14. A complete requirement ready for design

Example concise profile for the report import feature:

```text
ID: SIZE-IMPORT-001
Scope: POST /v1/report-imports and all permitted entry paths
       delivering equivalent content to the v1 import function.

Limits:
  - Encoded body max 1,048,576 bytes.
  - Decoded body max 1,048,576 bytes.
  - Accept only uncompressed or one gzip layer per contract.
  - JSON structure and record count per published profile.

Enforcement:
  - Valid metadata may trigger early rejection.
  - Must count actual bytes while reading, even without known length.
  - Decoded limit enforced before buffering full content
    or unbounded parsing.

On exceedance:
  - Reject with size error; never process truncated bodies.
  - Create no business data or successful jobs.
  - Halt related work and reclaim temporary resources.

Verification:
  - L-1, L, L+1; multi-chunk streams; gzip; applicable multipart;
    timeouts; disconnects; concurrency; alternate entry paths.

Accountability:
  - Platform: ingress and reception capacity.
  - Service: decoding, parser, validation, and business effects.
  - Operations: aggregate quotas, cleanup, and alerting.
```

The value of a request size limit lies in specifying the exact measured quantity, processing halt point, and post-rejection outcome. When linked to aggregate budgets and acceptance evidence, size limits become enforceable security requirements rather than vague configuration numbers protecting unclear layers.
