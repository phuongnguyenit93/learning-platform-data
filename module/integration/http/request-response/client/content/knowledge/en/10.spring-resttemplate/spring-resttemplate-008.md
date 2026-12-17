# execute, RequestCallback, and ResponseExtractor for Large Payloads

## 1. Problem and Objectives

This lesson belongs to the **Spring RestTemplate** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module aims to design reliable HTTP clients for service integration: URI formatting, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.

When calling APIs returning a few KiB of JSON, we typically use `RestTemplate.getForObject(...)` or `exchange(..., String.class)`. Yet when a partner returns a **500 MiB file**, a multi-million-row CSV export, or receives a massive upload, using `byte[]` or `String` as the body type keeps the entire payload on the heap. Just a handful of concurrent requests can trigger heavy GC, out-of-memory errors, or leave partial files that the application mistakes for complete downloads.

`RestTemplate.execute(...)` exposes lower-level access to:

- Write requests incrementally through **`RequestCallback`**.
- Inspect statuses and stream responses through **`ResponseExtractor<T>`**.
- Process the body **within the HTTP response lifecycle**, reducing connection-leak risks.
- Return a **compact result** such as byte count, checksum, or final file path instead of buffering the full body.

After this lesson, you will be able to implement streaming uploads and downloads, distinguish callback vs. extractor responsibilities, design byte limits and cleanup, handle HTTP/I/O failures, and test requests/responses over slow or failing networks.

**Illustrative versions:** Java 17+, Spring Framework 6.x, and Spring Boot 3.x where bean configuration is shown. `RestTemplate` is a **blocking** client even when reading/writing data in chunks. Exact buffering, chunked transfer, and timeout details depend on `ClientHttpRequestFactory` and the HTTP transport; verify against your target version.

## 2. Why Standard `getForObject` and `exchange` Fall Short

Easy to write, risky for large responses:

```java
byte[] pdf = restTemplate.getForObject(
        "/reports/{id}", byte[].class, reportId);

// The entire PDF now sits inside a byte[] on the heap.
Files.write(Path.of("report.pdf"), pdf);
```

A `byte[]` is normally sized to hold the full response body before returning to the caller. If 30 requests download 200 MiB files concurrently, output byte arrays alone consume several GiB of heap—before accounting for copies, buffers, JSON conversions, and other traffic.

Approaches that sound reasonable yet still have flaws:

- `getForObject(..., InputStreamResource.class)` and holding the stream outside the call: `RestTemplate`'s response may already be closed when the method returns.
- `exchange(..., ResponseEntity<byte[]>)` and writing to disk afterward: still buffers the entire body in memory.
- Returning `response.getBody()` straight out of `ResponseExtractor`: the stream belongs to a response managed within `RestTemplate`'s lifecycle; **reading it after `execute()` returns is invalid**.
- Merely increasing heap and connection pools: hides symptoms without governing payload limits or concurrency.

The right approach for large files: use `execute()`, consume the stream **inside** the extractor, write to a temporary file, count bytes, and publish the final file only after completion.

## 3. Understanding `RestTemplate.execute()` Signatures

Common overload:

```java
<T> T execute(
        String url,
        HttpMethod method,
        RequestCallback requestCallback,
        ResponseExtractor<T> responseExtractor,
        Object... uriVariables
);
```

Besides the `String` URL template overload, an overload accepting a prebuilt `URI` is available. With `String` templates, Spring applies the template's `UriTemplateHandler` to expand and encode path/query variables.

Two core functional interfaces:

```java
@FunctionalInterface
public interface RequestCallback {
    void doWithRequest(ClientHttpRequest request) throws IOException;
}

@FunctionalInterface
public interface ResponseExtractor<T> {
    T extractData(ClientHttpResponse response) throws IOException;
}
```

`RequestCallback` prepares the **request before execution**: attaching headers, setting content type, writing the body. `ResponseExtractor<T>` processes the **response while still open**: reading status/headers, streaming the body, and returning result `T`.

```mermaid
sequenceDiagram
    participant S as Service / Gateway
    participant R as RestTemplate
    participant C as RequestCallback
    participant H as HTTP transport
    participant E as ResponseExtractor
    S->>R: execute(url, method, callback, extractor)
    R->>C: doWithRequest(ClientHttpRequest)
    C-->>R: Headers + write request body
    R->>H: Send request
    H-->>R: Receive HTTP response
    Note over R: ResponseErrorHandler handles error statuses
    R->>E: extractData(ClientHttpResponse)
    E->>E: Read stream / write file / compute checksum
    E-->>R: Compact result T
    Note over R: Close ClientHttpResponse
    R-->>S: Return T
```

Spring `RestTemplate` manages **closing `ClientHttpResponse`** when execution finishes, even if the extractor throws an exception. However, the application remains responsible for resources **it opens itself** such as temp files, `OutputStream`, parsers, and executors. Closing the input stream early inside the extractor may prevent connection reuse, though it can be necessary when discarding bodies or aborting on size limits.

### 3.1. `ResponseExtractor<T>` vs. `HttpMessageConverter`

| Call Pattern | How Body Is Handled | Typical Result |
|---|---|---|
| `getForObject(..., byte[].class)` | Converter reads entire body into a byte array | `byte[]` |
| `exchange(..., MyDto.class)` | Converter parses data into a DTO | `ResponseEntity<MyDto>` |
| `execute(..., extractor)` | **Application code** streams body while response is open | `Path`, `Long`, checksum, incrementally built DTO |
| `execute(..., null)` | No extractor handles the response body | Body may be discarded; unsuitable for downloads |

`ResponseExtractor<T>` is a flexible extension point, putting memory, size limits, and error handling during body reads under your control.

### 3.2. `ResponseErrorHandler` Placement Matters

By default, `RestTemplate` uses `DefaultResponseErrorHandler`. It checks status codes and usually **throws an exception before calling the extractor** on HTTP 4xx/5xx. Consequently:

- By default, `404`/`503` will not enter the extractor's file-reading path.
- Unexpected `3xx` or `2xx` codes still require explicit checks.
- The default error handler may **buffer the error body into a `byte[]`** to build its exception. If an upstream can emit huge error bodies, use a **bounded-read error handler** or endpoint-specific design. Streaming the 200 path **does not automatically protect the error path from heap exhaustion**.

If you replace the error handler so it doesn't throw on 4xx/5xx, the extractor itself must check statuses and handle error bodies safely. Never disable error handling on a shared template without updating every caller.

## 4. Configuring a Shared Client Before Handling Large Payloads

Below is a Spring Boot 3.x configuration using Apache HttpClient 5 Classic with an isolated connection pool for large downloads/uploads. This allows configuring **pool lease wait time**, which simple request factories do not always expose.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
class LargeTransferConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient largeTransferApacheClient() {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(30)
                .setMaxConnPerRoute(10)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(3))
                        .build())
                .build();

        var config = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(15))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(config)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestTemplate largeTransferRestTemplate(
            RestTemplateBuilder bootBuilder,
            CloseableHttpClient largeTransferApacheClient) {

        return bootBuilder
                .rootUri("https://partner.example.com")
                .requestFactory(() ->
                        new HttpComponentsClientHttpRequestFactory(
                                largeTransferApacheClient))
                .build();
    }
}
```

The Maven coordinate for Apache Classic 5 is `org.apache.httpcomponents.client5:httpclient5`; let Spring Boot manage the compatible version via its BOM. `RestTemplate` backed by Apache Classic remains **blocking**; a slow download occupies its calling thread, so bound concurrent transfers at the application layer.

**Never read those timeouts as a single 15-second total deadline.** Pool wait, connect, TLS, response wait, and multiple body reads accumulate. For large files, the business deadline should cover **file-writing time** and retries, paired with proper cancellation/cleanup.

Clients/pools should be created once per application scope or upstream and closed on shutdown. Never instantiate `new RestTemplate`/Apache clients per file.

## 5. Large Downloads: `ResponseExtractor` Streaming to a Temp File

### 5.1. Complete Pattern with Byte Cap and Cleanup

Example downloading `GET /reports/{id}` into an application-controlled directory. Only HTTP 200 is accepted for the **complete file**; `206 Partial Content` is rejected unless range reassembly is explicitly implemented.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public final class ReportDownloader {

    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private final RestTemplate restTemplate;

    public ReportDownloader(RestTemplate largeTransferRestTemplate) {
        this.restTemplate = largeTransferRestTemplate;
    }

    public Path download(String reportId, Path directory) throws IOException {
        // directory must be controlled by the app; never take paths directly
        // from Content-Disposition headers or untrusted user input.
        Files.createDirectories(directory);

        // Temp file in the same target directory for easy promotion.
        Path temp = Files.createTempFile(directory, "report-", ".part");
        Path target = directory.resolve("report.bin"); // Fixed filename example.

        try {
            Long transferred = restTemplate.execute(
                    "/reports/{id}",
                    HttpMethod.GET,
                    request -> request.getHeaders().setAccept(
                            java.util.List.of(MediaType.APPLICATION_OCTET_STREAM)),
                    response -> {
                        // 4xx/5xx are normally thrown by error handler first.
                        if (response.getStatusCode().value() != 200) {
                            throw new IOException(
                                    "Unexpected HTTP status: "
                                    + response.getStatusCode().value());
                        }

                        long advertised = response.getHeaders().getContentLength();
                        if (advertised > MAX_BYTES) {
                            throw new IOException("Declared body too large");
                        }

                        long bytes = 0;
                        byte[] buffer = new byte[64 * 1024];

                        try (InputStream in = response.getBody();
                             OutputStream out = Files.newOutputStream(
                                     temp, StandardOpenOption.WRITE,
                                     StandardOpenOption.TRUNCATE_EXISTING)) {
                            int n;
                            while ((n = in.read(buffer)) != -1) {
                                // Count actual bytes received; do not trust Content-Length.
                                if (n > MAX_BYTES - bytes) {
                                    throw new IOException("Response exceeds limit");
                                }
                                out.write(buffer, 0, n);
                                bytes += n;
                            }
                        }
                        return bytes;
                    },
                    reportId
            );

            if (transferred == null) {
                throw new IOException("No response body was extracted");
            }

            // Publish file only after reading completely and closing output.
            // Existing target files require an overwrite/conflict policy.
            Files.move(temp, target);
            return target;
        } finally {
            // Delete partial file on HTTP error, timeout, or write failure.
            Files.deleteIfExists(temp);
        }
    }
}
```

**Reading the example:** `execute()` returns `Long` representing bytes written—tiny regardless of file size. `InputStream` is consumed **inside the extractor** while `ClientHttpResponse` is open. The final `Path` is published only after the extractor finishes cleanly.

In production, `target = "report.bin"` is only an example for a single sequential flow. Multi-user systems must generate unique/versioned target names from trusted metadata and define policies when a destination file already exists. `Files.move` here does not specify `ATOMIC_MOVE`; if atomic publication is required, use filesystem-supported options, handle exceptions, and enforce no-overwrite rules.

**Safety checkpoints:**

1. **Size:** check `Content-Length` to reject early if present, yet always count **actual received bytes**, since the header may be absent, wrong, or altered by transfer encoding.
2. **Memory:** allocates only a 64 KiB buffer and small metadata; never builds a `byte[]` holding the entire response.
3. **Content:** status 200 is necessary, not sufficient to trust file format. Verify `Content-Type`, file signatures/magic numbers, or partner-supplied checksums per contract.
4. **Temp files:** every failure path passes through `finally` for cleanup. Never let another component mistake a `.part` file for a finished report.
5. **Permissions:** download paths must be application-controlled; never use raw filenames from `Content-Disposition` or user queries to prevent path traversal.
6. **Disk:** streaming saves heap yet does not automatically enforce disk quotas, inodes, or concurrent file counts; apply storage quotas, concurrency caps, and periodic cleanup policies.
7. **Mid-body failures:** `InputStream.read()` can throw `IOException` after the server sent 200 headers; consider the download successful only after EOF, closing output, and moving the temp file cleanly.

### 5.2. Why Not Return `InputStream` Out of the Extractor?

The following violates lifecycle boundaries:

```java
InputStream stream = restTemplate.execute(
        "/reports/{id}",
        HttpMethod.GET,
        null,
        response -> response.getBody(),
        reportId
);

// WRONG: execute has finished and the response may already be closed.
stream.transferTo(outputStream);
```

`RestTemplate` closes `ClientHttpResponse` once the extractor returns. Streams tied to that response become invalid; reading outside can fail, truncate silently, or violate API contracts.

**Correct approach:** Read/write/parse all data **inside `ResponseExtractor`**, returning a checksum, byte count, or completed file path. For unbounded streams like SSE or pipelines requiring end-to-end backpressure, consider `WebClient` and a suitable reactive architecture.

### 5.3. Computing Checksums Without Holding the Body in RAM

When integrity verification is required, initialize `MessageDigest` before or inside the extractor, update it per chunk, and return the hex digest (e.g., Java 17 `HexFormat`). Never compute checksums after `getForObject(byte[].class)`, which loads the entire body onto the heap first.

If the downstream sends `ETag`, `Content-MD5`, or a custom checksum header, verify the exact standard/contract and trustworthiness of the metadata; never assume an arbitrary header proves tamper-free integrity. `ETag` is a resource version identifier, **not always a content hash**.

## 6. Large Uploads: `RequestCallback` Writing File to Request Body

In the upload direction, rather than loading an entire file with `Files.readAllBytes()` before POSTing, let the callback stream bytes from the file into `ClientHttpRequest`.

### 6.1. Example File Upload via PUT

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public final class PartnerFileUploader {

    private static final long MAX_UPLOAD_BYTES = 200L * 1024 * 1024;
    private final RestTemplate restTemplate;

    public PartnerFileUploader(RestTemplate largeTransferRestTemplate) {
        this.restTemplate = largeTransferRestTemplate;
    }

    public void upload(Path file, String accessToken) throws IOException {
        if (!Files.isRegularFile(file)) {
            throw new IOException("Upload source must be a regular file");
        }

        long size = Files.size(file);
        if (size > MAX_UPLOAD_BYTES) {
            throw new IOException("Upload exceeds configured size limit");
        }

        restTemplate.execute(
                "/uploads",
                HttpMethod.PUT,
                request -> {
                    request.getHeaders().setContentType(
                            MediaType.APPLICATION_OCTET_STREAM);
                    request.getHeaders().setContentLength(size);
                    request.getHeaders().setBearerAuth(accessToken);

                    // Files.copy(Path, OutputStream) reads/writes in chunks.
                    // Do not close request.getBody(); transport owns the stream.
                    Files.copy(file, request.getBody());
                },
                response -> {
                    // DefaultResponseErrorHandler handles 4xx/5xx first.
                    if (response.getStatusCode().value() != 201) {
                        throw new IOException(
                                "Unexpected upload status "
                                + response.getStatusCode().value());
                    }
                    return null;
                }
        );
    }
}
```

**Meaning of `RequestCallback`:** Spring invokes the callback to configure headers/body before executing the HTTP request. `Files.copy(file, request.getBody())` avoids deliberately allocating a giant byte array; however, **whether bytes actually stream straight to the socket or get buffered by the request factory** depends on the implementation and version. Never claim "zero-copy" or "unbuffered" from source code alone; measure heap usage and wire traffic through the actual factory.

With Spring Framework 6.1+, `HttpComponentsClientHttpRequestFactory` supports streaming request bodies cleanly with Apache Classic; older versions differ in buffering options. When reliable streaming is required, verify your locked Spring/Apache versions for both **known Content-Length** and **chunked** modes.

**If size is unknown upfront:** Omit `setContentLength(size)` and use chunked transfer encoding if supported by the request factory. Never set an estimated wrong length, which corrupts requests or stalls the upstream waiting for missing bytes.

**If the file can change during upload:** `Files.size(file)` beforehand and `Files.copy(...)` afterward may disagree. In production, lock/snapshot/make files immutable during upload or detect mutations—especially for signed requests and large files.

### 6.2. Why Uploads Demand More Retry Care Than GETs

An upload can fail while the client writes the request body, after the server received part of it, or after the server **finished processing yet the response was lost**. For job-creating POSTs, blind retries can create duplicate records or process files twice.

- Retry only when the endpoint contract allows it, the body is replayable, and deadline remains.
- For creation operations, attach a **server-supported idempotency key** and poll reconciliation endpoints when needed.
- Disable or explicitly control lower-level Apache/client automatic retries; never let Apache and Spring/Resilience4j multiply attempts unexpectedly.
- If the callback reads a single-use stream (non-seekable `InputStream`), the request may **not be replayable**. Immutable files can be reopened, yet retries must still evaluate server-side side effects.

Never log bearer tokens or file contents. Across redirects to other hosts, strictly govern whether `Authorization` may be sent.

## 7. `RequestCallback` and `ResponseExtractor` Also Fit Structured Data

Not only binary files: huge CSV or JSON Lines responses can be processed record-by-record inside the extractor as bytes arrive.

Conceptual CSV example:

```java
Long rows = restTemplate.execute(
        "/exports/{id}",
        HttpMethod.GET,
        request -> request.getHeaders().setAccept(
                java.util.List.of(MediaType.valueOf("text/csv"))),
        response -> {
            long processed = 0;
            try (var reader = new java.io.BufferedReader(
                    new java.io.InputStreamReader(
                            response.getBody(),
                            java.nio.charset.StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    // Parse and write each record to a resource-bounded sink.
                    processed++;
                }
            }
            return processed;
        },
        exportId
);
```

**This is only a pattern illustration, not a compliant CSV parser.** `String.split(",")` and `BufferedReader.readLine()` mishandle quoted commas and embedded newlines; `readLine()` can also allocate huge strings if the server sends a single line lacking newlines. In production, use a proper streaming CSV/JSON parser and bound bytes, record counts, record lengths, and ingestion rates.

If persisting records to a database, write in small batches with explicit transactions/checkpoints. A mid-stream failure may have committed partial records; design checkpoints/idempotency or staging tables so partial downloads never pollute final results.

### 7.1. Returning a Compact DTO from a Huge Response

`ResponseExtractor<T>` doesn't have to return a `Path`: it can return a `long` row count, a checksum, valid-record count, or summary metadata. When only aggregates are needed instead of the full body, **do not keep the entire list in memory**; update an accumulator while parsing.

Depending on the problem, return a `ReportSummary` with row count, size, checksum, and elapsed time. If callers need records in real time, evaluate an event/stream architecture outside `RestTemplate.execute` instead of trying to return a Java `Stream<T>` bound to a closed response.

## 8. HTTP Errors, Network Errors, and Cleanup Responsibilities

`execute()` has multiple failure points, and failure type determines retryability.

| Situation | Detection Point | Appropriate Response |
|---|---|---|
| HTTP 200 with wrong `Content-Type` | Extractor/validator | Reject file, delete temp; do not feed wrong format into parser |
| HTTP 206 without requesting Range | Extractor/validator | Reject as incomplete; support Range assembly only if explicitly built |
| HTTP 404/429/503 | Default `ResponseErrorHandler` before extractor | Map status; honor `Retry-After` if policy allows; clean up temp |
| DNS error, connect refused, TLS failure | Transport/`ResourceAccessException` | Preserve cause, classify error; never disable TLS verification |
| Read timeout mid-response | Transport/stream read | Delete partial file, emit metric; retry only if safe and within deadline |
| Disk full or permission denied | `OutputStream.write()` / file I/O | Stop reading, remove temp if possible, fix infra; do not retry HTTP blindly |
| Response exceeds byte cap | Byte counter in extractor | Abort, close stream, delete temp; prevent unbounded server payload |
| Upload interrupted after server receipt | Upload transport | Never assume server didn't process; apply idempotency/reconciliation |
| Caller interrupted/cancelled | Orchestration/transport layer | Stop if possible, preserve interrupt signal, do not retry unconditionally |

In Spring, HTTP errors raised by the error handler are typically `RestClientResponseException` (with status/headers). I/O errors are wrapped in `ResourceAccessException`, with network/timeout/TLS details in `cause`. Failures caused by the extractor or local filesystem must also be distinguished from remote failures; never lump every `IOException` into "upstream returned 500".

One often-forgotten failure branch: **the default HTTP error handler can buffer error bodies**, making a 503 path unexpectedly spike heap even when the 200 path streams. If upstreams are untrusted regarding error body size, apply a bounded-read error handler; collect only status, allowed headers, and a truncated, redacted snippet—never log raw bodies verbatim.

### 8.1. Timeouts Are More Than Connect and Read Timeouts

For a 200 MiB file, a server could trickle one small chunk every few seconds. Every individual read stays below socket read timeout, yet the total download drags on. Therefore:

1. Configure appropriate connect and response/read timeouts.
2. Enforce an **end-to-end deadline** from request start through file write/verification completion.
3. Track bytes transferred, stall duration without progress, and total elapsed time.
4. Enforce quotas/concurrency limits; never let hundreds of huge files starve worker threads.
5. When the deadline expires, close streams, cancel per transport capabilities, clean up temp files, and halt retries.

`RestTemplate` is a blocking API. An `ExecutorService` or virtual threads can change thread resource management, yet they do not make `execute()` non-blocking or add end-to-end backpressure.

### 8.2. Spring Closing Response vs. Application Closing Its Own Resources

Spring closes `ClientHttpResponse` after the extractor exits; the application is responsible for `OutputStream`, temp files, parsers, background jobs, or database transactions it created. Returning an `InputStream`/`Reader`/`Stream` backed by the response out of the extractor violates lifecycle ownership.

On the success branch, close output **before** publishing the file. On error branches, delete temp files in `finally`. If multiple processes/workers exist and crashes can leave orphans, add a periodic `.part` sweeper checking age and transaction state so active workers' temp files aren't deleted prematurely.

## 9. Observability and Practical Testing

Measuring large uploads/downloads requires more than request initiation latency.

| Signal | Why Needed |
|---|---|
| Bytes sent / received | Distinguish small vs. large files, detect truncated bodies, measure throughput |
| Time to headers and time to last byte | Separate slow server response from slow body transfer |
| p50/p95/p99 file completion duration | Measure true SLO including disk I/O and body processing |
| Active transfers, pool pending count | Spot thread/socket/connection-pool saturation |
| HTTP status, connect timeout, read timeout, local I/O error | Distinguish remote failures from local disk errors |
| Retry count, replayed bytes, remaining deadline | Catch retry storms and cost of re-uploading large payloads |
| Uncleaned temp file count | Detect cleanup failures after exceptions/crashes |

Tag metrics by upstream, HTTP method, and **route template**, avoiding raw report IDs or filenames in metric labels to prevent cardinality explosion. Keep `Authorization`, cookies, payloads, and sensitive paths out of logs; evaluate sensitivity before exposing checksums as metadata.

### 9.1. Mocks and Real HTTP Network Tests Verify Different Things

`MockRestServiceServer` works well for testing URIs/headers, statuses, and error handlers at the Spring layer. Yet mocking can replace `ClientHttpRequestFactory`, so it **does not prove request uploads truly stream, pools behave properly, or socket timeouts fire**.

Use WireMock, MockWebServer, or `com.sun.net.httpserver.HttpServer` on localhost with the real request factory to test large bodies, partial responses, and slow networks.

| Test Case | Expectation |
|---|---|
| Download 1 MiB, 100 MiB, and 101 MiB with 100 MiB cap | First two succeed; oversized file is rejected and temp deleted |
| Missing `Content-Length`, chunked transfer | Limit enforced via **actual bytes received** |
| HTTP 404/503 with huge error body | Target file not published; error handler verified not to buffer unbounded error body |
| HTTP 206 or 204 when full file is contracted | Rejected per contract, no empty/partial file published |
| Server sends headers then drops mid-body | No new target file created; `.part` cleaned up; error recorded |
| Server trickles 1 KiB every few seconds long-term | Both read timeout and total deadline verified independently |
| Large file upload via real request factory | Measure heap, request size, `Content-Length`/chunked, and body replayability |
| Upload finishes on server yet response is lost | No duplicate record/task created if idempotency is absent |
| 20 concurrent downloads to route capped at pool 10 | Pool pending/lease timeouts observed; no unbounded threads/sockets |
| Disk full, permission denied, rename failure | Cleanup runs and download does not report success |
| Shutdown/cancel mid-transfer | Closed/cancelled per policy, no orphaned streams/sockets/temp files |

### 9.2. Comparing Memory Empirically

Spin up a local server returning 200 MiB and run both:

```java
// Approach 1: load full body onto the heap.
byte[] data = restTemplate.getForObject("/large", byte[].class);

// Approach 2: use execute() + ResponseExtractor reading in chunks
// and writing to OutputStream as shown in Section 5.
```

Measure peak heap, GC pauses, time to last byte, throughput, and active connections. Both approaches can transfer the same file, yet the second maintains a **small working memory footprint** when the transport truly avoids buffering the entire body. Never draw conclusions solely from `Content-Length` or an unloaded localhost microbenchmark.

## 10. When Is `execute` the Right Choice?

| Need | API to Consider |
|---|---|
| Small JSON, fixed DTO | `getForObject`, `getForEntity`, or `exchange` with converters |
| Large file download needing temp/quota control | `execute` + `ResponseExtractor` streaming to file |
| Large file upload | `execute` + `RequestCallback`, or `Resource` via converter with verified streaming transport |
| Streaming parse of large CSV/NDJSON per record | `execute` + bounded streaming parser |
| Reading metadata after verifying status/headers | `execute` + extractor returning compact result |
| Long-lived event streams, many subscribers, end-to-end backpressure | Consider `WebClient`/reactive pipelines instead of forcing `RestTemplate` streams out of lifecycle |

Spring `RestClient` (Spring Framework 6.1+) is the modern synchronous facade; it also offers low-level response access with a different API and lifecycle contract. Spring `WebClient` uses the reactive model and its own `ClientHttpConnector`. This lesson focuses on using `RestTemplate.execute` effectively in systems committed to blocking clients.

## 11. Comprehensive Practice Exercise

**Scenario:** A document management service integrates with two partner endpoints:

- `GET /export/{id}` returns 10 MiB to 500 MiB ZIP archives; occasionally returns 503/429 or disconnects mid-stream.
- `PUT /import` accepts a large CSV file, requires a bearer token, processes asynchronously on the server, and may lose the response after receiving the file.

**Requirements:** Cap downloads at 500 MiB per request, maximum 5 concurrent downloads, never expose partial files as valid results, log no sensitive data, enforce a 90-second total deadline, and retry only when safe.

Tasks:

1. Build a `RestTemplate` bean from Boot's `RestTemplateBuilder`, configured with Apache 5 request factory, pool, and upstream-tuned timeouts.
2. Implement `download(id, outputDirectory)` using `execute()` and `ResponseExtractor`, validating status, size, and checksum, writing `.part` before renaming to the final name.
3. Implement `upload(file, token)` using `RequestCallback`, streaming chunks, managing `Content-Length` policy, enforcing size caps, and handling `201`/`202` statuses.
4. Test `503` with `Retry-After`, huge error bodies, unexpected `206`, truncated response bodies, ultra-slow transfer speeds, and out-of-disk-space errors.
5. Measure bytes, time-to-headers and time-to-last-byte, active transfers, pool pending counts, and remaining temp files.
6. Define a single retry budget: GET may retry within bounds if deadline remains; side-effecting uploads retry only when upstream supports idempotency/reconciliation and the body is replayable.
7. Demonstrate that cancelling or shutting down a client mid-transfer leaves no lingering connections or temp files.

**Completion criteria:** Full body never loaded onto heap, stream never returned outside `execute`, temp cleaned on all failure paths, HTTP status distinguished from I/O errors, deadline/size/concurrency limits enforced, and verified over real HTTP.

## 12. Common Mistakes and Takeaways

- **Returning `response.getBody()` from the extractor:** The response lifecycle ends when `execute` returns; read the body inside the extractor.
- **Using `byte[].class` for hundreds-of-MiB files:** Spikes peak heap and risks `OutOfMemoryError`.
- **Blindly trusting `Content-Length`:** The header may be missing or differ from actual received bytes; always count bytes.
- **Assuming HTTP 200 means download finished:** Headers arrive first; failures can still occur after writing half the file.
- **Writing directly to the final filename at download start:** Partial files can be mistaken for complete outputs; use temp files.
- **Ignoring status/error handlers:** Default 4xx/5xx handling runs before the extractor and may buffer error bodies; control the failure path too.
- **Claiming `RequestCallback` always streams straight to the socket:** Transports can buffer requests; verify your request factory and version.
- **Treating read timeout as total deadline:** Slow trickle chunks or multiple attempts can still drag past budgets.
- **Blindly retrying side-effecting uploads:** Lost responses do not mean the server didn't process the file.
- **Omitting concurrency/disk caps:** Streaming saves heap yet does not protect threads, sockets, disk space, or downstreams.
- **Using Spring mocks to validate pools/TLS:** Pair with real network-transport tests.

**Key takeaway:** `RestTemplate.execute()` grants lower-level HTTP control. `RequestCallback` prepares and **writes the request body**, `ResponseExtractor<T>` reads and processes the **response body while the connection remains open**, and `RestTemplate` manages closing the response lifecycle. Reliability comes from bounding resources, publishing files only on completion, classifying errors, preventing duplicate retries, and testing abnormal networks.

**Self-check questions:** Why shouldn't you return `InputStream` from `ResponseExtractor`? When an upstream returns 503 with a multi-hundred-MiB error body, what issue can `DefaultResponseErrorHandler` cause? Why doesn't chunked writing inside `RequestCallback` prove the transport doesn't buffer? Which phases must a 90-second deadline account for?
