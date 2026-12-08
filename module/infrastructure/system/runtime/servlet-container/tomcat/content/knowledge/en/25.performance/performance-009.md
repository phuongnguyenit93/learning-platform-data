# Buffer Sizes, Large Bodies, and Memory Pressure

A Java web application running on **Apache Tomcat** can handle thousands of small requests per second yet suddenly run out of memory when a few hundred users upload images, CSV files, backups, or huge JSON payloads at once. The culprit is not necessarily an undersized heap: the body may be sitting in reverse-proxy buffers, in Tomcat's network buffers, in the multipart parser, in an application-allocated `byte[]`, on temp disk, or in **direct/native memory** outside the Java heap. On the response side, assembling a massive JSON payload in RAM or buffering an entire file before sending creates the exact same pressure.

This topic explains **per-layer buffers**, body limits and Tomcat parameters, how Servlets receive and send large payloads, the difference between **size limits** and **concurrency limits**, and which metrics to watch to prevent heap exhaustion, full temp disks, worker starvation, and denial-of-service (DoS) conditions. The goal is designing data paths with **explicit limits, streaming where appropriate, and backpressure**, rather than simply bumping `-Xmx` until crashes pause temporarily.

Connector, multipart, NIO, and proxy behaviors vary across Tomcat versions, Servlet/Jakarta APIs, implementations, and configurations. Verify every example against your **actual Tomcat branch, JDK, Connector, and reverse proxy** before using in production.

## 1. Where Does a Request Body Travel?

Suppose a browser sends `POST https://upload.example.test/files` with a 40 MiB file; Nginx terminates TLS and forwards to Tomcat on an internal port.

~~~mermaid
flowchart LR
    C[Browser<br/>Upload 40 MiB] -->|TLS/HTTP| N[Nginx<br/>RAM buffer or temp disk]
    N -->|Internal HTTP| T[Tomcat Connector<br/>socket/protocol buffers]
    T --> S[Servlet request<br/>InputStream or multipart parser]
    S --> A[Application<br/>buffer/streaming/validation]
    A --> F[(Temp file / object storage)]
    A --> DB[(Database metadata)]
~~~

Multiple possibilities exist:

1. **Proxy buffering:** Nginx receives the full body and writes it to a temporary file before forwarding to Tomcat. Tomcat may not see any body while the proxy reads from the client.
2. **Proxy streaming:** Nginx streams body chunks to Tomcat as the client uploads. The backend absorbs slow connections, timeouts, and corresponding concurrency.
3. **Tomcat parsing:** when the app calls `getParameter()`, `getParts()`, or multipart APIs, the container parses data and may hold portions in memory or temp disk.
4. **Application buffering:** code calls `readAllBytes()`, `ByteArrayOutputStream`, `StringBuilder`, `getBytes()`, or a JSON/CSV library that loads the entire body into RAM.
5. **Storage:** writing bytes to a file does not end resource pressure—temp disks, inodes, I/O, antivirus scanning, checksums, and uploading to object storage can all become bottlenecks.

**There is no single "Tomcat buffer"** whose adjustment controls the entire pipeline. When investigating, identify which layer currently holds the body at that moment.

## 2. Distinguishing Memory Types and Data Staging Locations

| Location | Example | Resource consumed | Signals to check |
|---|---|---|---|
| Proxy input buffers | Nginx `client_body_buffer_size` and temp disk area | Proxy RAM/disk, not necessarily JVM | Proxy memory, temp files, client upload duration |
| OS socket/kernel buffers | TCP receive/send queues | Kernel memory | Network queues, TCP resets, socket pressure |
| Tomcat Connector/NIO | HTTP parsing buffers, TLS/network I/O buffers | Heap and/or native/direct per implementation | Connector connections, JVM/native memory, GC |
| Servlet request | Input stream, parameter/multipart processing | Heap, temp disk, object metadata | Heap, GC, multipart temp dir |
| Application code | `byte[]`, strings, JSON trees, in-memory caches | Java heap | Allocation rate, live heap, OOM, thread dumps |
| Response buffers | `HttpServletResponse` buffer, framework serializers | Heap and proxy buffers | Latency, memory, flush/commit timing |
| Upload staging | Container multipart temp location, app temp files | Filesystem, quotas, inodes/I/O | `df`/disk usage, cleanup failures |
| Client/library buffers | JDBC, outbound HTTP, compression, TLS | Heap/direct/native | Dependency pools, direct memory, CPU |

**Low heap usage does not guarantee the process has memory headroom.** A JVM also consumes metaspace, thread stacks, code cache, direct buffers, and other native regions. In a memory-capped container, total resident memory can hit the limit and trigger OOM-kill even while heap remains under `-Xmx`.

Conversely, **high heap does not prove all bodies sit in the heap**: a multipart handler may spool temp files to disk while the OS page cache manages disk buffers outside the Java heap. Correlate all measurement sources together.

### 2.1. Three Distinct Ways to "Hold a Body"

- **Buffered in memory:** contents sit in heap or direct buffers; fast for small sizes, dangerous under many concurrent large requests.
- **Spooling to disk:** contents stream into temporary files; lowers peak heap while raising disk/I/O demand and requiring cleanup/quotas.
- **Streaming:** read one chunk and write/forward one chunk; keeps retained memory low, yet holds connections longer and demands backpressure, timeouts, and mid-stream error handling.

Streaming **does not mean zero-copy or zero RAM**; buffers, metadata, and hidden buffering layers may still exist. A downstream library can read everything into memory even when the Servlet gives it an `InputStream`.

## 3. Commonly Confused Limit Parameters

These limits do not mean the same thing and cannot be swapped arbitrarily.

| Parameter / mechanism | Effective scope | Do not interpret as |
|---|---|---|
| Tomcat Connector `maxPostSize` | Bytes of POST data **container parameter/form parsing** will handle per version rules | Global cap for all raw JSON, binary, or streaming uploads |
| Connector `maxSwallowSize` | Limit on unread request body Tomcat reads/discards after upload abort, tied to connection/response handling | Maximum accepted upload file size |
| Connector `maxSavePostSize` | POST bytes saved during certain auth/replay flows | Max size of every POST request |
| `maxParameterCount` and version-specific form/part limits | Number of parameters/parts/headers during parsing | Byte-level replacement for max body size |
| `maxHttpRequestHeaderSize` / header limit | Size of **HTTP request headers** | Upload body size limit |
| Servlet `@MultipartConfig(maxFileSize)` | Size of **each individual file part** in multipart | Total multipart request size |
| Servlet `@MultipartConfig(maxRequestSize)` | Size of **entire multipart request** | Limit on raw JSON/stream requests not parsed as multipart |
| Servlet `fileSizeThreshold` | Threshold of multipart data kept in memory before spooling to disk per implementation | Maximum allowed upload file size |
| Proxy `client_max_body_size` | Public body Nginx accepts per route/context | Limit automatically enforced on Tomcat if bypassed directly |
| Application streaming counter | Bytes counted by app code reading raw streams | Comprehensive cap if other routes bypass that handler |

**Crucial rule:** a limit applies only on the **code path that actually uses it**. If a Servlet calls `request.getInputStream()` for raw binary without invoking parameter parsing, `maxPostSize` is not a wall capping raw body size. If the reverse proxy enforces 20 MiB while Tomcat's port 8080 is directly reachable from the Internet, the proxy cap is bypassed.

### 3.1. `maxPostSize` Is Not a Global Body-Size Firewall

Example Connector:

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxPostSize="2097152"
           maxParameterCount="1000" />
~~~

Here `maxPostSize` sets a 2 MiB cap for Connector **FORM URL parameter parsing**; its effect on other request/parse paths varies by Tomcat branch and implementation. It is not a blanket rule saying "every POST over 2 MiB gets 413".

Paths requiring separate evaluation:

- `application/x-www-form-urlencoded` read via `getParameter()`.
- `multipart/form-data` parsed by the container on `getParts()`/`getPart()`, governed by `MultipartConfig` and part limits.
- `application/json` read via `getReader()` or a framework JSON parser.
- `application/octet-stream` read via `getInputStream()`.
- Chunked HTTP uploads lacking `Content-Length`.

Enforcing large-body protection takes defense in depth: **edge limits**, **API/parser or Servlet limits**, **rate/concurrency limits**, timeouts, and storage guards. Never set limits to `-1` just to allow larger uploads without evaluating risk.

### 3.2. `maxSwallowSize` and Mid-Transfer Rejections

When the server rejects an upload before reading the full body, unread bytes may still arrive on the socket. Tomcat can "swallow" part of that unread data to handle the protocol/connection cleanly. `maxSwallowSize` bounds how much data is swallowed in such cases; exact mechanics depend on the Connector.

If the swallow limit is smaller than the remaining body, the client **may miss the error HTTP response the server tried to send**, because the socket closes mid-body. Conversely, setting `maxSwallowSize="-1"` to swallow infinitely invites network and resource costs from nonstop streams or abusive clients.

When reliable 413 responses are required, test with real HTTP clients sending oversized bodies, chunked uploads, and going through your proxy. Never substitute `maxSwallowSize` for upload size caps and connection timeouts.

### 3.3. Headers, Parameters, and Part Counts Also Cause DoS

A request with a modest body can still pack huge numbers of parameter names, multipart parts, or headers to burn CPU, allocations, and memory. Therefore:

- Bound HTTP header sizes at proxy/Connector to fit real cookies and tracing headers.
- Bound parameter/form field counts via properties supported by **your exact Tomcat version**.
- If your Tomcat branch supports `maxPartCount`, `maxPartHeaderSize`, or related multipart bounds, configure and test them against that branch's documentation.
- Never replace container defaults with an "unlimited" custom multipart parser in app code.
- Allowlist field names, bound each field's size, and cap file counts per API contract.

Parser protection attributes have changed across branches and patch releases. **Read docs for your deployed version** instead of copying an old blog's `server.xml` and assuming it is safe.

## 4. Multipart Form Uploads: File Size, Total Request Size, and Disk Threshold

Multipart is common when users send files alongside form fields. Each part carries its own headers and body; **total request size exceeds the largest file** due to metadata, boundaries, and other parts.

Example upload API allowing a 20 MiB file and 22 MiB total request:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import jakarta.servlet.ServletException;
import java.io.IOException;

@WebServlet("/files/upload")
@MultipartConfig(
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 22L * 1024 * 1024,
    fileSizeThreshold = 1024 * 1024,
    location = "/var/lib/tomcat/upload-tmp"
)
public class MultipartUploadServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp)
            throws ServletException, IOException {
        Part file = req.getPart("file");
        if (file == null) {
            resp.sendError(HttpServletResponse.SC_BAD_REQUEST, "Missing file");
            return;
        }

        try {
            // Metadata illustration only: production must store/scan per policy.
            long bytes = file.getSize();
            resp.setContentType("text/plain;charset=UTF-8");
            resp.getWriter().println("Received bytes=" + bytes);
        } finally {
            file.delete(); // Clean up temp part resources where supported.
        }
    }
}
~~~

**This is an illustrative Servlet only**, not a production file-storage service. It omits real MIME checks, magic-byte signatures, filename validation, malware scanning, authorization, and quotas. On Tomcat 9, Servlet imports use `javax.servlet.*` instead of `jakarta.servlet.*`; JDBC's `javax.sql.DataSource` remains a separate Java SE API.

Key requirements:

1. `maxFileSize` bounds each file part; `maxRequestSize` bounds the total multipart request within the Servlet parser.
2. `fileSizeThreshold` is the memory-vs-disk spooling threshold per container/implementation; it is not the "maximum allowed file".
3. `location` must point to a configured directory with proper permissions and disk space for the Tomcat process. Place it **outside the web root**, unreachable over HTTP.
4. Limit-exceeded errors can throw right inside `getPart()` or `getParts()` as container exceptions, never reaching the `400` branch above.
5. Cleanup can depend on request lifecycle and implementation. Never let the app retain `Part` references in sessions or background tasks past their supported scope.

### 4.1. Handling Oversized Upload Errors

When multipart parsing fails due to size limits, avoid returning generic HTTP `500` if the system can safely classify it as **413 Content Too Large / Payload Too Large**. Still, never catch every `IllegalStateException`/`IOException` and blindly claim "file too large"; it might be an I/O failure, full temp disk, malformed payload, or bug. Use version-appropriate exception mapping and log causes internally.

Clients must tolerate `413` coming from **Nginx**, **Tomcat**, or the **application**, which can vary in payload and timing. If the client is still pushing body bytes when rejected, some clients report a network reset before reading the error body; end-to-end testing is mandatory.

### 4.2. Never Use Client-Provided Filenames as Storage Paths

`part.getSubmittedFileName()` is untrusted metadata. It can contain path separators, special characters, collisions, or excessive lengths. Never do:

~~~java
// UNSAFE: using client filename directly as an arbitrary write path.
// part.write("/srv/uploads/" + part.getSubmittedFileName());
~~~

Instead, generate server-controlled random storage names, enforce size and type policies, write to a least-privilege staging zone, and validate/scan before publishing. Store the original name only as sanitized metadata per privacy policy.

## 5. Raw JSON, Binary Bodies, and Application-Enforced Limits

Not every large request is multipart. APIs can send tens of MiB of `application/json` or `application/octet-stream` from IoT devices. When reading raw `ServletInputStream`, **count bytes explicitly** and stop when exceeding the limit; never rely solely on `Content-Length`, as requests may use chunked transfer, omit headers, or have framing altered by a proxy.

Jakarta Servlet example reading raw bodies in chunks with a small fixed buffer:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@WebServlet("/files/raw")
public final class RawUploadServlet extends HttpServlet {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private static final Path TMP_DIR =
        Path.of("/var/lib/tomcat/upload-tmp");

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp)
            throws IOException {
        long declared = req.getContentLengthLong();
        if (declared > MAX_BYTES) {
            resp.sendError(413, "Request body exceeds limit");
            return;
        }

        Path tmp = Files.createTempFile(TMP_DIR, "raw-", ".part");
        long bytes = 0;
        boolean rejected = false;
        try {
            try (InputStream in = req.getInputStream();
                 OutputStream out = Files.newOutputStream(tmp)) {
                byte[] chunk = new byte[64 * 1024];
                int n;
                while ((n = in.read(chunk)) != -1) {
                    if (bytes > MAX_BYTES - n) {
                        rejected = true;
                        break;
                    }
                    out.write(chunk, 0, n);
                    bytes += n;
                }
            }

            if (rejected) {
                resp.sendError(413, "Request body exceeds limit");
                return;
            }

            // Production: verify type, scan, authorize, then promote.
            resp.setStatus(HttpServletResponse.SC_OK);
            resp.setContentType("text/plain;charset=UTF-8");
            resp.getWriter().println("Received bytes=" + bytes);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }
}
~~~

This snippet illustrates **streamed byte counting** and cleanup. It intentionally deletes the file after the request and is not a complete storage service. The temp directory must exist beforehand with proper quotas and permissions; `Files.createTempFile` and writes can fail on a full disk. `resp.sendError(413)` also interacts with connection timing and unread body bytes; test alongside `maxSwallowSize` and proxy settings using very large and slow uploads.

**Never load every upload into a `byte[]`** just to pass it to a storage SDK. If a downstream SDK only accepts `byte[]`, fix the SDK choice or pipeline rather than assuming reading `InputStream` in the Servlet makes the system end-to-end streaming.

### 5.1. `Content-Length` and Chunked Transfers

- `Content-Length` is the client/proxy-declared byte count; checking it enables **early rejection** when trustworthy within protocol context, but never replaces counting while reading.
- `Transfer-Encoding: chunked` in HTTP/1.1 may have no upfront body length.
- HTTP/2 uses different framing than HTTP/1.1; apps must still enforce byte limits on actual read bodies.
- Proxies can buffer and re-send requests with a different `Content-Length` than the browser sent; keep edge and backend caps consistent.

### 5.2. Streaming and Backpressure

The `in.read(chunk)` → `out.write(chunk)` loop streams incrementally, yet when disk or downstreams slow down, `write` blocks the thread, exerting **natural I/O backpressure**. If slow uploaders tie up Tomcat workers for long spans, throughput drops sharply. For high upload concurrency, evaluate Servlet async/non-blocking I/O per API/implementation support, or direct-to-object-storage uploads with short-lived scoped tokens and server-side validation.

**Servlet async does not turn blocking code into non-blocking I/O.** Moving blocking reads/writes onto an unbounded Executor merely shifts pressure to another thread pool. Bound task counts, queues, timeouts, and cleanup on client disconnects.

## 6. Reverse Proxy: Reject Early or Stream to Backend?

When Tomcat sits behind Nginx, separate two choices:

- **Public body limit:** Nginx `client_max_body_size` rejects oversized requests before they reach the backend.
- **Buffering strategy:** `proxy_request_buffering` determines whether Nginx attempts to read/buffer the full body before forwarding upstream or streams chunks incrementally per config.

Example upload API capped at 20 MiB while keeping other routes stricter:

~~~nginx
server {
    listen 443 ssl;
    server_name upload.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/private.key;

    location /files/ {
        client_max_body_size 22m;
        client_body_buffer_size 128k;

        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $remote_addr;

        # Example buffering choice, not mandatory for every workload.
        proxy_request_buffering on;
        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
~~~

**This is an illustrative config only**; add trust boundaries, route limits, rate limits, TLS hardening, logging, auth, and topology-appropriate timeouts. Nginx and Tomcat may run on separate hosts; never trust a proxy merely because it sets headers.

Here Nginx rejects bodies above 22 MiB with `413`. Note that `client_body_buffer_size 128k` does **not** cap uploads at 128 KiB; it sizes the in-memory read buffer. Larger bodies spool to temporary files per config. Never mount that temp dir on a tiny filesystem without monitoring.

### 6.1. Buffering On: Benefits and Costs

With `proxy_request_buffering on` where supported:

- Nginx can receive and size-check the full body before handing the request to Tomcat.
- The backend is partly shielded from very slow client uploads.
- Backend connection hold time during client upload shrinks.
- The proxy needs adequate RAM/temp disk, I/O, quotas, and cleanup for aggregate traffic.
- Time before the app begins processing rises, notably on large uploads.
- Oversized requests get blocked at the edge without producing Tomcat access logs.

### 6.2. Buffering Off: Benefits and Costs

When streaming uploads through the proxy:

~~~nginx
location /files/raw {
    client_max_body_size 22m;
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_request_buffering off;
    proxy_read_timeout 60s;
}
~~~

Nginx forwards body chunks to Tomcat while the client uploads. As a result:

- Tomcat can begin reading the body before the client finishes sending.
- Every slow upload holds a backend connection and resources for the full upload duration.
- Retrying or failing over to another upstream **after body streaming starts** becomes restricted since the proxy lacks the full buffered body.
- Check HTTP/1.1 chunked behavior, Nginx version/proxying details, and framing; never assume `off` guarantees end-to-end streaming in every scenario.
- Measure client upload duration, backend worker occupancy, and timeouts together.

**Choose on/off per use case:** huge uploads into a streaming Tomcat handler may benefit from buffering off when backend concurrency is bounded. Conversely, small uploads from slow mobile networks often prefer proxy buffering. Never apply one global setting blindly across all routes.

## 7. Response Buffers: `setBufferSize`, Commit, and Flush

Memory pressure is not limited to requests. A controller building a 200 MiB JSON report, a Servlet loading a huge file via `toByteArray()`, or a template engine building full HTML in a `String` all inflate heap.

Servlets provide a response buffer whose size can be tuned before writing or committing:

~~~java
@Override
protected void doGet(HttpServletRequest req, HttpServletResponse resp)
        throws IOException {
    resp.setContentType("text/plain;charset=UTF-8");
    resp.setBufferSize(16 * 1024); // Before obtaining writer or writing content.

    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(
                 java.nio.file.Path.of("/srv/reports/export.txt"))) {
        java.io.OutputStream out = resp.getOutputStream();
        byte[] buf = new byte[64 * 1024];
        int n;
        while ((n = in.read(buf)) != -1) {
            out.write(buf, 0, n);
        }
    }
}
~~~

This example illustrates response flow only; **never** read files from unverified request paths or expose unauthorized reports. It streams via `OutputStream` with a 64 KiB buffer instead of `Files.readAllBytes()`. The Servlet container and proxy still hold their own buffers, and writing to slow clients can still tie up workers.

### 7.1. What Does "Response Committed" Mean?

Once the response buffer fills or the app invokes `flushBuffer()`/flushes, status and headers can be **committed** onto the wire. Afterward you can no longer cleanly swap `200` for `500` or rewrite headers as before commit. If reading the file fails mid-stream, the client receives a **partial response** before the socket closes; log errors and pair with retry/range/integrity strategies.

Setting the response buffer too large delays commit/streaming and multiplies memory across concurrent responses. Setting it too small increases flush/write syscalls and hurts I/O batching. Benchmark to pick a sensible size—rarely "as big as possible".

### 7.2. Proxies Can Buffer Responses Even After Servlet Flush

In Nginx, `proxy_buffering` controls buffering of upstream HTTP responses. An SSE endpoint needing immediate event delivery can set `proxy_buffering off` on its specific route; if enabled, the proxy may hold chunks rather than pushing events promptly.

Conversely, response buffering shields backends from slow clients and speeds up static/batch transfers. Never disable response buffering site-wide just to fix one SSE route without measuring impact.

### 7.3. Streaming Applies Beyond File Downloads

Candidates for streaming large responses:

- CSV exports: fetch DB batches and stream rows via a bounded `Writer`.
- JSON sequences/NDJSON: emit each object/record incrementally instead of building one gigantic JSON array.
- SSE: send events and heartbeats rather than buffering until session end.
- Large static files: use `DefaultServlet`/static serving and Connector/OS sendfile **where supported**, instead of copying files into app heap.
- Server-to-server transfers: use HTTP clients supporting streaming request/response bodies with backpressure.

A serializer can still materialize an entire object graph before writing; inspect **every layer** (serialization library, framework adapter, compression, proxy) to prove no hidden buffering occurs.

## 8. Budgeting Memory by Concurrency

No single formula fits every JVM, yet a practical planning model is:

\[
M_{\mathrm{pressure}}
\approx N_{\mathrm{active}}\times
\left(B_{\mathrm{app}}+B_{\mathrm{parser}}+B_{\mathrm{response}}\right)
+M_{\mathrm{shared}}+M_{\mathrm{overhead}}
\]

Where:

- `N_active`: requests executing concurrently on **code paths holding those allocations**, not total HTTP requests/s.
- `B_app`: byte arrays, object graphs, and parser buffers held simultaneously by app code.
- `B_parser`: heap retained by multipart/JSON/form parsers.
- `B_response`: live response buffers and output objects.
- `M_shared`: caches, sessions, framework metadata, and shared state.
- `M_overhead`: JVM thread stacks, allocation overhead, GC metadata, and ancillary costs.

This formula **omits native/direct memory, kernel buffers, and temp disks**; budget each separately. Never multiply a "max buffer" across every layer and every connection if buffers allocate on demand; the goal is spotting allocations that scale linearly with concurrency.

### 8.1. Dangerous Example: `readAllBytes()` on Uploads

Suppose a handler reads an 8 MiB file into a `byte[]` before parsing. With **200 concurrent uploads** hitting that code:

\[
200 \times 8\ \mathrm{MiB}=1600\ \mathrm{MiB}\approx1{,}56\ \mathrm{GiB}
\]

That covers only raw bytes. Once code creates `String`s, JSON trees, array copies, or base64 strings, peak heap climbs much higher. Inside a 2 GiB JVM heap container, this workload alone starves app objects, caches, sessions, and GC headroom.

Switching to **64 KiB** chunk reads where each request holds one `byte[]` during processing:

\[
200 \times 64\ \mathrm{KiB}=12{,}5\ \mathrm{MiB}
\]

The drop in **application buffer** memory is massive. Still, never claim total process footprint is 12.5 MiB: multipart parsers, proxies, socket/TLS buffers, metadata, native memory, worker stacks, and storage still consume resources. This strictly illustrates the payoff of real streaming.

### 8.2. Pressure Scales Beyond Raw Body Size

Even a small request body can explode memory if a JSON parser builds hundreds of thousands of objects or compressed input decompresses to gigabytes. Consider bounding:

- **Pre- and post-decompression sizes**, abnormal compression ratios, and structural element counts.
- JSON/XML nesting depth, string/field sizes, array/part counts, and parameters.
- Archive contents: total uncompressed size, entry count, nested archives, and path traversal.
- Parser CPU/GC cost, not just incoming body bytes.
- Algorithms with poor time/space complexity on untrusted input.

Never assume bodies under 20 MiB are memory-safe if a parser can expand them into gigabytes or millions of objects.

## 9. Heap, Direct Memory, Native Memory, and Container Limits

Some operators see `OutOfMemoryError: Java heap space` and raise `-Xmx`; others hit `OutOfMemoryError: Direct buffer memory` or container `OOMKilled`. Each points to a different cause:

| Symptom | Likely cause | Evidence to inspect |
|---|---|---|
| `Java heap space` | Large bodies/object graphs/caches, memory leaks, allocation spikes | Heap usage, GC logs, protected heap dumps |
| `GC overhead limit exceeded` or rising GC pauses | Excessive allocation rate, heap pressure | GC logs, live set, allocation profile |
| `Direct buffer memory` | Direct buffer cap for NIO/native I/O, TLS/network libs | NIO/direct buffer metrics, native memory, JDK flags |
| Container `OOMKilled` | Total RSS/native+heap exceeded cgroup limit | Container memory/limits, OOM events, process RSS |
| `unable to create native thread` | Too many threads or exhausted native memory/OS limits | Thread count, stack size, PID limits, native memory |
| Temp disk full | Upload spooling, missing cleanup, too many files | Disk usage/inodes, temp directory, proxy/container logs |
| 503/504 yet heap looks normal | Connector/worker/DB/disk/network saturation | Busy threads, upstream timeouts, pool waiters |

`-Xmx` bounds **Java heap**, not total JVM process memory. In containers, leave budget for:

- Direct/native buffers, code cache, and metaspace.
- Thread stacks and GC internal structures.
- HTTP/TLS libraries and native components.
- OS/container overhead.
- Temp disk if mounted on a **memory-backed volume**: temp files count against memory limits per container runtime rules.

An `emptyDir`/tmpfs, Docker `tmpfs`, or `/dev/shm` uses memory-backed storage; spooling uploads there increases **memory pressure** instead of offloading to persistent disk. Know the actual filesystem backing your temp paths.

### 9.1. GC Is a Signal, Not a Self-Healing Cure

High allocation rates from allocating/discarding large `byte[]` arrays cause frequent GC runs and long pauses. Enlarging heap may delay pauses temporarily without fixing pipelines that buffer entire bodies or copy them repeatedly. Priority order:

1. Identify classes/methods allocating heavily (profile in staging or controlled production).
2. Measure large-body request counts and per-endpoint concurrency.
3. Replace unnecessary buffering with bounded streaming/batching.
4. Verify multipart temp cleanup and bounded queues.
5. Only then tune heap/GC/direct memory alongside load testing.

## 10. Concurrency, Worker Threads, and Slow Uploads

A Tomcat NIO Connector does not hold a thread per **idle connection**, yet a request running blocking code ties up a worker while reading/writing data, waiting on DB, or processing files. If clients trickle 1 MiB over 5 minutes while app code reads blocking streams, occupied workers rise even with low CPU.

Key Connector settings to understand:

- `maxThreads` or shared Executor: workers able to run tasks concurrently.
- `maxConnections`: connections the Connector manages concurrently per version/implementation.
- `acceptCount`: backlog/accept behavior when unable to admit more connections, **not current queue depth**.
- `connectionTimeout` and upload-related timeouts: bound wait stages at the Connector.
- Servlet async/non-blocking: avoids holding workers while waiting on data, yet requires proper code and backpressure.

### 10.1. Why Raising `maxThreads` Does Not Solve Large Uploads

Suppose 300 concurrent uploads each hold a 1 MiB buffer and a worker for a long period. Raising `maxThreads` from 200 to 500 admits more uploads—simultaneously multiplying live `byte[]` buffers, file descriptors, temp disk load, and DB pressure. For network/disk-bound workloads, throughput rarely improves.

Instead, define a **dedicated concurrency budget for upload endpoints**, avoid holding JDBC connections during uploads, enforce per-user/account quotas, and consider direct object-storage uploads where warranted.

### 10.2. Bounded Concurrency and Backpressure

An upload pipeline can use a semaphore or bounded queue so 500 heavy processing jobs never run simultaneously. At capacity:

- Reject early with policy-aligned responses (such as `429` or `503` with sensible retry guidance).
- Enforce bounded queues and overall deadlines rather than infinite waits.
- Separate legitimate users from abuse using authentication, quotas, and rate limits.
- When returning `202 Accepted` for async file processing, persist **durable staging/queues** and clear job state; never return 202 and delete the temp file.
- When DB/storage/downstreams slow down, bound queued tasks and retry windows.

Never spin up an unbounded `Executor` to "dodge" Tomcat worker pressure; that only moves the bottleneck to heap, queues, or storage.

## 11. How to Choose Chunk and Buffer Sizes

Buffers of **8 KiB, 16 KiB, 64 KiB, 128 KiB** are test points, not universal optima. Best sizes depend on APIs, filesystems, TLS, network RTT, CPU, concurrency, and parser design.

| Buffer too small | Buffer too large |
|---|---|
| More `read/write` calls or syscalls; higher overhead | High peak memory when many requests hold buffers |
| Lower throughput if implementation doesn't batch I/O | Can increase GC/heap pressure |
| Overly frequent small header/response flushes | Data buffered longer; higher streaming latency |
| Higher context/callback overhead | Wastes memory even when payloads are tiny |

**The right method** measures throughput, latency, GC allocations, RSS, disk I/O, and concurrency across candidate buffer sizes. A 64 KiB application buffer is an easy-to-follow illustrative choice, not a mandatory rule for every Servlet.

### 11.1. Connection/TLS Buffers Can Allocate On Demand

`maxConnections=10000` does not mean 10,000 1 MiB request-body buffers are preallocated upfront. NIO, TCP, TLS, and Servlet parsers allocate and release differently. To estimate memory, inspect **allocation profiles** or implementation docs rather than multiplying `maxConnections × maxPostSize` as if both were fixed buffers.

Conversely, application code allocating `new byte[10 * 1024 * 1024]` per active upload *does* scale memory linearly with concurrency reaching that line.

## 12. Temporary File Storage: Which Filesystem, Quota, and Cleanup?

When multipart parsers or app code spool request bodies, temp files must be managed as a **production resource**.

### 12.1. Separate Storage Locations

- Servlet/Context temp dir / `@MultipartConfig(location=...)`.
- Java process temp directory (`java.io.tmpdir`), possibly configured separately.
- Nginx client body temp directory on the proxy host.
- Dedicated staging directory prior to scanning and promoting to primary storage.
- Container ephemeral storage, PVC, tmpfs, or object store.

These **are not always the same location**. When Nginx and Tomcat run on separate hosts/pods, Nginx filling its temp disk returns 500/502 while Tomcat stays completely healthy. Conversely, Tomcat filling its temp dir breaks `getPart()` even while the proxy receives uploads fine.

### 12.2. Calculating Temp Disk Budgets for Uploads

Suppose an instance allows 50 concurrent uploads up to 20 MiB each, and proxy/app can spool the full payload:

\[
50 \times 20\ \mathrm{MiB}=1000\ \mathrm{MiB}
\]

This is the **minimum budget assuming one full temp copy**. If two copies (proxy temp and app staging) share one volume, double the estimate and add room for metadata, scanning, retries, uncleaned leftovers, and system headroom.

Never provision disk equal to that exact product because spikes, concurrent retries, filesystem overhead, and post-response retention raise peak usage. Bound **concurrent uploads** and **temp file lifetimes**.

### 12.3. Cleanup Must Survive Exceptions, Timeouts, and Crashes

A robust workflow includes:

1. Creating temp files with server-generated names and least-privilege permissions.
2. Streaming body to temp while counting bytes and checking quotas.
3. Verifying checksums/types/security before promotion.
4. On success, moving or uploading to durable storage per contract.
5. On failure, closing streams and deleting temp files in `finally`.
6. Running an age-aware janitor job to reap orphans left by crashes or kills.
7. Never deleting files still owned by an active request/job; use explicit ownership, locks/leases, or markers.

For async processing, store durable file metadata and state; never pass an expiring Servlet request/`Part` object to a background worker running minutes later.

## 13. Upload Security and Defending Against Resource-Exhaustion DoS

An endpoint accepting large bodies is a resource-exhaustion attack surface even behind authentication. Risks go beyond "oversized file":

- **Slow upload/slow request:** holds connections and workers long while sending minimal bandwidth.
- **Multipart field/part explosion:** huge numbers of parts/headers driving allocations and parser CPU.
- **Zip bombs/decompression expansion:** tiny compressed payloads expanding into huge outputs.
- **Oversized JSON/XML:** parsers building deep graphs, heavy recursion, or huge element counts.
- **Request amplification:** one upload triggers repeated scans, forwards, thumbnails, or DB writes.
- **Disk exhaustion:** uncleaned temp files, undersized volumes, or inode exhaustion.
- **Unbounded retries:** clients/LBs resending large files during backend slowdowns, multiplying load.
- **Stored content hazards:** spoofed file types, malware, path traversal, polyglots, sensitive content.

Defenses:

1. Enforce size caps at **public edge**, app parsers/handlers, and storage pipelines.
2. Bound total request size, per-file size, part count, nesting depth, decompressed size, and concurrency.
3. Enforce authentication, per-user quotas, rate limits, and abuse detection—even on "internal" services.
4. Never store uploads inside `webapps/` or public static paths without authorization checks.
5. Validate file types by content/magic signatures per policy; both `Content-Type` and filenames are untrusted.
6. Decouple uploads from long DB transactions; avoid holding DB connections during client uploads.
7. Manage read/upload timeouts, network trust, TLS, and disk quotas across every hop.
8. Use scanning/quarantine where business rules require before exposing files.
9. Protect logs; never log raw bodies, access tokens, session cookies, or personal data.

**Proxy limits do not protect Tomcat's backend port if accessed directly.** Firewalls, bind addresses, security groups/network policies, and trusted proxy rules are part of the design.

## 14. Monitoring: Metrics That Expose Buffer Pressure

Combine **client experience** with proxy, Tomcat, JVM, temp storage, and dependency telemetry.

| Layer | Metrics / logs needed | What it detects |
|---|---|---|
| Public edge | Request body size distribution, `413`/`4xx`, `5xx`, upload duration | Oversized payloads, slow clients, edge rejections |
| Proxy | Temp storage bytes/files, disk full, client body buffering, upstream latency | Heavy proxy spooling, disk I/O/space pressure |
| Tomcat Connector | Open connections, busy threads, request time, resets/errors | Uploads tying up backend and workers |
| JVM heap | Used after GC, allocation rate, pause p95/p99, `OutOfMemoryError` | Buffers/object graphs/JSON parsing causing GC pressure |
| JVM native | RSS, direct buffer memory, metaspace, thread count | Process OOM before heap hits max |
| Multipart/app | Size histograms, active uploads, TTFB, temp bytes, failures | Large files vs. concurrency vs. cleanup bugs |
| Temp filesystem | Free bytes, free inodes, write latency, file age | Disk exhaustion and crash leftovers |
| Database/downstream | Connection pool active/wait, storage upload latency/retries | Bottlenecks downstream of reading the body |
| Client SLIs | Upload success %, p95/p99 latency, timeouts, `413`/`429`/`503` | Real user impact |

JMX metric names and Connector buffer attributes vary by version and exporter. **Never assume similarly named example metrics exist out of the box**: inspect live metrics and map them explicitly. For uploads, an app histogram tracking uploaded bytes and end-to-end duration reveals far more than `requestCount` alone.

### 14.1. Distinguishing Memory Leaks from Valid Peaks

A burst of large uploads makes heap spike and drop after GC—that is allocation burstiness. A leak shows **rising post-GC live set** over time even after traffic subsides. Even so, dropping heap does not prove temp files were deleted or native direct buffers were freed.

Correlate:

- Upload concurrency and body sizes over time.
- **Post-GC** heap used, allocation/GC pauses, and RSS.
- Retention lifetime of `byte[]`/`Part`/`InputStream` references.
- Temp file counts/ages and disk usage.
- Thread/connection counts after clients disconnect.

Never write heap dumps to public storage: dumps can hold secrets, sessions, and user data. Capture only through authorized workflows with strict access control and retention.

## 15. Common Error Symptoms and Investigation Paths

| Symptom | Priority hypothesis | First check |
|---|---|---|
| `413` occurs immediately at proxy | `client_max_body_size` or edge policy | Check proxy access/error logs and route config |
| Large multipart fails in `getParts()` | `maxFileSize`/`maxRequestSize`, parser limits, or temp disk | Inspect exception cause, `MultipartConfig`, and storage |
| 100 MiB JSON reaches app despite `maxPostSize` 2 MiB | `maxPostSize` does not cap raw JSON bodies | Inspect `getInputStream()`/parser and app cap |
| Client sees reset instead of `413` | Unread body remaining, `maxSwallowSize`/proxy abort behavior | Check every hop, raw HTTP client, and Connector logs |
| `Java heap space` during concurrent uploads | `readAllBytes()`, base64/JSON materialization, array copies | Allocation profile, heap, active upload count |
| `OOMKilled` while heap has free room | Direct/native memory, tmpfs, process RSS/container limit | Cgroup memory, RSS, native memory/direct buffers |
| Disk full despite failed requests | Multipart/temp files not cleaned up | Check temp path, file ages, janitor/`Part` lifecycle |
| Slow upload, low CPU, high busy threads | Blocking reads/writes, slow clients/storage | Thread states, throughput, per-hop timeouts |
| Fast upload to Nginx, slow to Tomcat | Proxy buffering, upstream read/write/disk | Proxy request time, temp disk, upstream timings |
| CSV response truncated mid-download | Client disconnect, proxy timeout, post-commit storage error | Response logs, bytes sent, `isCommitted()`, app exceptions |
| SSE events arrive in delayed bursts | Proxy/framework response buffering | Check real flushes and route `proxy_buffering` |
| One node OOMs while peers stay healthy | Config/version drift, skewed traffic, or temp volume | Compare builds, heap, upload rate, resource limits |
| Uploads exhaust DB pool | Holding JDBC connections across entire upload/scan | Trace borrow-to-return duration and DB locks |
| Many HTTP `500`s while temp volume is non-empty | Filesystem write failure or permissions | Free bytes/inodes, volume type, app/container logs |

### 15.1. Recommended Investigation Order

1. Identify request path, `Content-Type`, body size, client, route, and TLS/proxy hops.
2. Determine whether failure occurred **before Tomcat** or inside the app (via request IDs/access logs).
3. Check all limit layers: proxy size, Connector parameter limits, multipart limits, app streaming caps.
4. Check active uploads, busy threads, open connections, and request latency.
5. Inspect post-GC heap, RSS/direct memory, GC pauses, and temp filesystems.
6. Audit app code for read-all/full-body copies, parsers building huge object graphs, or background tasks retaining references.
7. Isolate disk, DB, storage service, network, or slow-client bottlenecks.
8. Fix at the right layer, run bounded load tests, canary, and check **user-facing SLIs** afterward.

Never start by raising `maxThreads`, `maxPostSize`, heap, and proxy buffers simultaneously: changing multiple variables destroys causal evidence and widens DoS exposure.

## 16. Hands-On: Measuring Buffering and Concurrency Impact

Load tests should use **non-sensitive** data in staging with safe CPU/disk/bandwidth caps. Design at least these scenarios:

| Scenario | Test variation | What to measure |
|---|---|---|
| A — Baseline | 1–5 uploads at 1 MiB | Latency, CPU/heap, temp disk, success rate |
| B — Large file | 1–5 uploads at 20 MiB | 413 behavior, peak memory, proxy/temp usage |
| C — Concurrent | 50–100 uploads within quota | Concurrency, GC p99, busy threads, disk I/O, queues |
| D — Slow client | Bandwidth-throttled uploads | Worker occupancy, timeouts, proxy buffering, cleanup |
| E — Many-part multipart | Many small parts within bounds | Parser CPU/heap, parameter/part limits |
| F — Interruption | Mid-upload client abort or node drain | Temp cleanup, error logs, response/reset behavior |

Numbers are illustrative only. Never test 100 concurrent uploads in production without explicit budget; scale down if staging is smaller. Record **config revision**, JDK/Tomcat versions, size distributions, concurrency, filesystem types, and proxy buffering modes for reproducibility.

### 16.1. Sending Test Files with `curl`

Assuming a `sample.bin` test file and an authorized endpoint:

~~~bash
# Multipart upload per application contract.
curl --fail-with-body --show-error --silent \
  -F "file=@sample.bin" \
  https://upload.example.test/files/upload

# Raw body upload bypassing multipart parser.
curl --fail-with-body --show-error --silent \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @sample.bin \
  https://upload.example.test/files/raw
~~~

Illustrative commands only. `--fail-with-body` requires compatible curl versions; on older builds, check HTTP status appropriately. Never print responses/bodies holding secrets to public terminals/logs. Test via proxy and internal backend only when authorized, never opening backend ports publicly.

### 16.2. Testing Policy-Overrun Behavior

To confirm `413` handling, send a test file **just slightly above** the approved cap (e.g., 21 MiB for a 20 MiB API) rather than multi-GiB payloads. Verify:

- Proxy returns the expected status.
- Whether the backend received the request (separating edge vs. app limits).
- Whether the client read the error response or hit a reset, and why.
- Temp files are cleaned up after failure.
- App logs/metrics leak no bodies or credentials.
- Service heap/FDs/GC do not spike abnormally merely from rejected requests.

### 16.3. Controlled Buffering On/Off Comparison

When testing `proxy_request_buffering`, toggle on one route/canary only and measure:

- Time from client upload start until backend begins reading.
- Peak Nginx RAM and temp disk usage.
- Backend connections/worker occupancy during uploads.
- Upload success/timeout rate on slow networks.
- Retry/failover behavior when upstreams fail.
- SLO latency and infrastructure cost, not throughput alone.

If no measurable benefit appears, keep the simpler, safer production setting.

## 17. Operational Scenario: OOM After Raising Upload Limit to 50 MiB

Suppose a service previously capped uploads at 5 MiB, then a release raised it to 50 MiB. An endpoint reads multipart via `part.getInputStream().readAllBytes()` to parse it, then base64-encodes the payload before calling a storage API.

A wave of 60 users uploading 30 MiB files concurrently produces:

~~~text
60 uploads × 30 MiB raw bytes = 1,800 MiB
+ base64 representation ≈ ~33% extra data before other overhead
+ byte array copies, parser objects, application heap
+ TLS/network/Servlet buffers, GC, and dependencies
~~~

This estimates **only part of the data**, not total process footprint. Yet it explains why a modest JVM heap hits OOM after raising an upload cap: **code retaining/copying full bodies** scales pressure linearly with concurrency, rather than `maxPostSize` "filling heap" directly.

Remediation:

1. **Mitigation:** lower upload quotas/concurrency, canary-roll back the new code path, or shed upload traffic to protect other features.
2. **Root cause:** confirm heap allocations/retained objects and the `readAllBytes()`/base64 path.
3. **Refactor:** stream bodies to staging/storage with byte counting, scan/validate incrementally, and avoid full in-memory buffers.
4. **Dependency:** if the storage SDK demands a full byte array, switch to multipart/streaming upload APIs supporting retries and checksums.
5. **Infrastructure:** size proxy temp disk, Tomcat temp disk, and memory/cgroup quotas for target concurrency.
6. **Validation:** re-test 1/20/50 MiB, concurrent, and slow-client uploads; verify peak heap/RSS/GC/temp/5xx and user upload experience.
7. **Long-term:** alert on active uploads/concurrency, heap/GC, and disk headroom alongside user upload success SLIs.

Raising `-Xmx` can buy temporary breathing room in assessed cases, yet fails sustainably while every request still duplicates entire payloads unboundedly.

## 18. Architectural Patterns for Large Uploads/Downloads

### 18.1. Through Tomcat When Business Logic Requires It

~~~mermaid
flowchart TD
    C[Client] --> E[Edge: auth, size, rate limits]
    E --> P[Tomcat: bounded request admission]
    P --> S[Stream + byte counter]
    S --> T[(Quarantined staging storage)]
    T --> V[Validate MIME, checksum, malware policy]
    V -->|PASS| D[(Durable object storage)]
    V -->|FAIL| R[Delete / reject + audit]
    D --> M[DB metadata commit per business contract]
~~~

This keeps validation, auth, and workflows centralized in the app while Tomcat and the proxy still handle incoming bytes. Avoid holding JDBC transactions across client uploads or virus scans. If scanning runs asynchronously, track explicit `PENDING_SCAN` state, access controls, and durability.

### 18.2. Direct-to-Object-Storage Uploads

For very large files, Tomcat can authenticate the user, issue a short-lived scoped upload token/URL, and let the client upload directly to object storage:

~~~mermaid
flowchart LR
    U[Browser] -->|1. Request upload permission| T[Tomcat API]
    T -->|2. Temporary authorized upload token/URL| U
    U -->|3. Upload bytes directly| O[(Object storage)]
    O -->|4. Event / status callback| W[Validation worker]
    W -->|5. Persist approved metadata| D[(Database)]
    U -->|6. Poll/confirm status| T
~~~

This keeps bulk bytes off Tomcat and prevents large uploads from saturating Connectors/workers. Still audit signed-URL security, byte/type constraints, multipart completion, checksums, ACLs, expiration, orphan uploads, lifecycle policies, and trusted event callbacks. A completed client upload **never** proves the file is safe or accepted by the app.

Choose between the two models based on cost, data control, security, and SLOs; not every app needs direct uploads.

## 19. Checklist Before Raising Body Limits in Production

### A. APIs and Limit Layers

- [ ] Classified `application/json`, raw binary, and multipart paths with matching parsers/handlers.
- [ ] Enforced public body caps at proxy/ingress plus app-level size enforcement.
- [ ] Verified `maxPostSize`, `maxSwallowSize`, `maxSavePostSize`, and header/parameter/part limits **for your exact Tomcat version**.
- [ ] Configured `@MultipartConfig` `maxFileSize`, `maxRequestSize`, `fileSizeThreshold`, and `location` per contract.
- [ ] Raw streams count bytes explicitly, even when `Content-Length` is absent.
- [ ] Enforced limits on part counts, field sizes, JSON depth, extracted archive sizes, and file types.

### B. Memory, Storage, and Concurrency

- [ ] Measured peak concurrent uploads, average/tail sizes, and p95/p99 latency.
- [ ] Eliminated unnecessary `readAllBytes()`/`ByteArrayOutputStream`/base64 copies on large bodies.
- [ ] Budgeted heap, native/direct RSS, file descriptors, and thread stacks; `-Xmx` leaves headroom inside cgroup memory.
- [ ] Separated persistent disk storage from `tmpfs`; temp disks enforce quotas, inode checks, and janitor cleanup.
- [ ] Bounded upload concurrency, rate limits, per-user quotas, queues, and retries.
- [ ] No JDBC connections or transactions held during client uploads.
- [ ] Verified proper `413`/`429`/`503` responses plus client disconnect/retry behavior.

### C. Proxy, Responses, and Lifecycle

- [ ] Verified `client_max_body_size` and `proxy_request_buffering` per route.
- [ ] Sized proxy temp disk as well as Tomcat temp disk.
- [ ] Response streaming avoids materializing full bodies in memory and accounts for commit timing.
- [ ] SSE/streaming routes set proper response buffering policies.
- [ ] Verified upload/read/send timeouts and TLS/backend trust boundaries.
- [ ] Staging files never served publicly before validation; client filenames never trusted as paths.
- [ ] Temp files cleaned up on success, errors, timeouts, client aborts, and crashes.

### D. Monitoring and Validation

- [ ] Tracking upload success ratio, HTTP `413`/`5xx`, request-size distributions, latency, and concurrency.
- [ ] Tracking heap/GC, process RSS/native/direct memory, Tomcat busy threads, and open connections.
- [ ] Tracking proxy and Tomcat temp disk bytes, inodes, file ages, and disk write latency.
- [ ] Tested oversized payloads, high part counts, slow clients, and storage failures.
- [ ] Verified per-backend/canary before raising body limits cluster-wide.
- [ ] Rollback plan ready in case of OOM, full disks, or degraded latency.

## Conclusion

In Apache Tomcat, **buffer size** is a per-layer read/write implementation detail; **body limits** are policies on specific request paths; and **memory pressure** comes primarily from how much data is retained concurrently, concurrency levels, parser/object graphs, and actual memory or temp disk backing them. `maxPostSize` does not automatically block every raw request body, `maxSwallowSize` is not an upload cap, and `fileSizeThreshold` is not a maximum file size.

Effective designs enforce caps at the edge **and** in the application, configure multipart cleanly where used, stream large payloads in chunks, bound concurrency, keep temp storage clean, and monitor Java heap, native memory, GC, disk, Connector metrics, and user SLIs together. When an upload change triggers Tomcat OOMs or errors, locate **which buffer holds the body, for how long, and multiplied by how many concurrent requests**—rather than blindly bumping heap, workers, or every limit at once.
