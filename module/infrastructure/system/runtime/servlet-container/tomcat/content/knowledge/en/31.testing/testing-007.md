# Testing Large Uploads, Slow Clients, and Client Disconnects on Apache Tomcat

## 1. Objectives and Scope

An application running on **Apache Tomcat** may work fine with small requests yet fail when users upload files of hundreds of MB, send data over slow connections, or close the connection mid-transfer. These scenarios often expose bugs in request limits, timeouts, worker thread management, memory, temporary disk storage, logging, and resource cleanup. Testing must examine both client-visible behavior and Tomcat's state after the failure.

After this lesson, learners will be able to:

- Distinguish individual file size limits, total multipart request limits, socket timeouts, and application processing time.
- Design test cases for valid uploads, oversized uploads, steady slow uploads, stalled uploads, and abrupt client disconnects.
- Use a sample Servlet, `curl`, and a small TCP client to reproduce these scenarios in a test environment.
- Correlate HTTP responses, logs, JMX metrics, busy threads, and temporary storage usage to determine outcomes.
- Verify that the system recovers without retaining partial files or leaked resources after a client disconnects.

The primary scope is **Tomcat acting as a servlet container for Java web applications** (for example, Tomcat 10.1 using `jakarta.servlet`). Different versions and deployments may alter status codes, log messages, and connection-closing behavior; check the actual configuration before finalizing pass/fail criteria.

## 2. What Happens When an Upload Request Enters Tomcat?

```mermaid
flowchart LR
    C[Client sends HTTP body] --> P[Proxy / Load Balancer if present]
    P --> T[Tomcat HTTP Connector]
    T --> R[Read request body / parse multipart]
    R --> S[Servlet processing]
    R --> TMP[(Temporary storage)]
    S --> OUT[(File destination)]
    S --> RESP[HTTP response]
```

A request may pass through a reverse proxy before reaching Tomcat. A proxy can buffer the entire request body before forwarding it to the backend. In that case, a disconnect between browser and proxy **does not necessarily** produce an aborted request at Tomcat; the proxy may have already received all bytes. Therefore, run two test groups: send **directly** to Tomcat to test the container, and send **through the proxy** to verify end-to-end behavior.

For a Servlet receiving `multipart/form-data`, calling `request.getPart("file")` or `request.getParts()` can trigger multipart parsing. Data may be written to temporary storage according to `@MultipartConfig` before application file-handling code executes. For a Servlet reading `request.getInputStream()`, application code consumes the body stream directly. These two approaches consume resources at different points and must be clearly distinguished in each test.

Distinguish four commonly confused phenomena:

| Phenomenon | What to Test | Typical Signals |
|---|---|---|
| **Large upload** | Are file size and total request size within limits? Does it exhaust disk/heap? | Success, rejection for exceeding limit, or socket closed before full body is sent |
| **Steady slow client** | Can Tomcat sustain long upload durations and concurrent slow connections? | Long processing time; increased active threads, connections, or temporary storage |
| **Client stalls mid-body** | Does the no-data read timeout take effect? | Timeout, socket closed, sometimes HTTP 408 depending on path |
| **Client disconnects abruptly** | Are partial request resources cleaned up and can the server handle subsequent requests? | EOF, connection reset, broken pipe, `ClientAbortException`, or incomplete/missing response |

**Note on timeouts:** A client sending a small but *steady* stream of bytes can bypass timeouts based on idle intervals without data. `connectionUploadTimeout` is not a total elapsed-time cap for an upload.

## 3. Choosing Limits and Preparing the Test Environment

Use an isolated environment matching key production settings: Tomcat version, Java version, HTTP/1.1 or HTTP/2 connector, reverse proxy, memory, temporary directory, and storage policy. Before testing, verify access to logs, JVM/OS monitoring tools, and test-data cleanup procedures.

Example test budget for `POST /demo/upload`:

| Component | Illustrative Threshold | Meaning |
|---|---:|---|
| Individual multipart file | 200 MiB | `@MultipartConfig(maxFileSize)` |
| Total multipart request | 210 MiB | `@MultipartConfig(maxRequestSize)`, including multipart overhead |
| Multipart disk spill threshold | 1 MiB | `@MultipartConfig(fileSizeThreshold)` |
| Read timeout when upload stalls | 10 seconds | Experiment with `disableUploadTimeout=false` and `connectionUploadTimeout=10000` |
| Remaining body swallow limit after abort | 2 MiB | Example `maxSwallowSize=2097152` |

**The thresholds above are test configurations only**, not defaults or fixed production recommendations. When defining criteria, align limits across proxy, Servlet, container, application, and storage.

### 3.1. Connector Settings to Understand

The following example illustrates an HTTP/1.1 Connector in `conf/server.xml`. Use only in an appropriate test environment and confirm attribute support on the running Tomcat version:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="10000"
    maxSwallowSize="2097152" />
```

- `connectionTimeout` is the connector timeout waiting for data in protocol connection/request phases; **do not interpret it** as the total allowed time to upload a file.
- When `disableUploadTimeout="false"`, `connectionUploadTimeout` can be used while reading the request body. It controls **read operation wait time**, unlike a total duration cap.
- `maxSwallowSize` governs how much remaining request body Tomcat tries to read and discard after processing has rejected or aborted reading. If too much body remains, Tomcat may close the socket before the client receives the full HTTP response. Setting `-1` allows unlimited swallowing, which has resource implications and must be weighed carefully.
- `maxPostSize` primarily limits POST data that Tomcat parses into **request parameters** in supported scenarios. It is **not** a universal limit for all uploads, all `Content-Type`s, or raw `ServletInputStream` reads.
- `maxThreads`, `maxConnections`, and the executor determine capacity; open connection count does not equal busy thread count. With synchronous Servlets, blocking body reads can hold worker threads.

If a proxy is present, check its body size limits and timeouts as well (such as Nginx `client_max_body_size`, client body read timeout, or request buffering mode). A `413` error may originate at the proxy before the request ever reaches Tomcat.

### 3.2. Test Inputs and Observations

Prepare files of 1 MiB, 199 MiB, and 205 MiB. You can create files of specific logical sizes using Python 3 on the test machine:

```python
from pathlib import Path

for size_mib in (1, 199, 205):
    target = Path(f"upload-{size_mib}MiB.bin")
    with target.open("wb") as f:
        f.truncate(size_mib * 1024 * 1024)
    print(target, target.stat().st_size)
```

`truncate` may create sparse files; when `curl` reads the file, its full logical byte count is still transmitted. To verify content integrity and checksums after saving, also use a file with non-uniform data and compare SHA-256 hashes.

Record the **request path** (direct or via proxy), HTTP version, configured limits, free space in the temp directory, baseline thread/connection counts, and start time. Never use sensitive files as test payloads.

## 4. Sample Servlet to Reproduce and Measure Uploads

This example uses the Jakarta Servlet API compatible with Tomcat 10.1+. Package it in a WAR with context path `/demo` and multipart field name `file`. The Servlet writes the upload to the webapp's temp directory, counts actual bytes read, and deletes the test file. This is a test probe endpoint, not a production file-storage design.

```java
package example;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

@WebServlet("/upload")
@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 200L * 1024 * 1024,
    maxRequestSize = 210L * 1024 * 1024
)
public class UploadProbeServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {
        long start = System.nanoTime();
        Part part = null;
        Path temporary = null;

        try {
            part = request.getPart("file");
            if (part == null) {
                response.sendError(400, "Missing multipart field: file");
                return;
            }

            ServletContext context = getServletContext();
            File tempDirectory =
                (File) context.getAttribute(ServletContext.TEMPDIR);
            temporary = Files.createTempFile(
                tempDirectory.toPath(), "upload-probe-", ".bin");

            long bytes = 0;
            try (InputStream in = part.getInputStream();
                 OutputStream out = Files.newOutputStream(temporary)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = in.read(buffer)) != -1) {
                    out.write(buffer, 0, count);
                    bytes += count;
                }
            }

            response.setStatus(HttpServletResponse.SC_CREATED);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println("received=" + bytes);
        } catch (IllegalStateException limitProblem) {
            // Illustrates limit error handling in the test endpoint.
            getServletContext().log("Multipart limit/state failure", limitProblem);
            if (!response.isCommitted()) {
                response.sendError(413, "Upload rejected");
            }
        } catch (IOException ioProblem) {
            // May be caused by client closing socket, disk error, or other I/O failure.
            getServletContext().log("Upload I/O failure", ioProblem);
            throw ioProblem;
        } finally {
            if (part != null) {
                try {
                    part.delete();
                } catch (IOException cleanupError) {
                    getServletContext().log("Failed to delete multipart temp", cleanupError);
                }
            }
            if (temporary != null) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupError) {
                    getServletContext().log("Failed to delete probe file", cleanupError);
                }
            }
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
            getServletContext().log("Upload probe durationMs=" + elapsedMs);
        }
    }
}
```

Calling `getPart` may read almost the entire request before the copy loop starts. Therefore, `durationMs` includes the multipart parsing phase. In practice, Tomcat may reject requests at the connector/parser level before the Servlet is even invoked. Never rely solely on Servlet logs to determine whether a request reached Tomcat.

The `catch (IllegalStateException)` block is a simple demo error response; `IllegalStateException` can also stem from other invalid states. Real systems should classify error sources clearly and standardize error mapping via an exception-handling layer. If the client has already disconnected, `sendError` may fail or never reach the client.

## 5. Designing the Test Matrix

| ID | Scenario | Results to Verify |
|---|---|---|
| U01 | 1 MiB file, normal network | `201`, accurate byte count, resources cleaned up |
| U02 | 199 MiB file below limit | Completes without heap/disk exhaustion; `201` and accurate byte count |
| U03 | 205 MiB file exceeding `maxFileSize` | Rejected; may receive `413` or connection close/reset depending on handling layer |
| U04 | Client sends slowly but continuously | Not conflated with stalled connection; measure total duration, threads, and temp disk |
| U05 | Client sends part of body then stalls past read timeout | Socket handled per timeout; partial request not held indefinitely |
| U06 | Client closes connection mid-POST | No false completed upload; temp files and resources cleaned up |
| U07 | Client reads response very slowly or aborts download | Response write failure recorded; thread and output stream recover |
| U08 | Small group of slow/aborting clients in parallel, followed by normal request | System health recovers; normal request still served promptly |

Exact HTTP codes are not always predictable. For instance, `curl` may report `HTTP=000` if the socket closes before the status line arrives. HTTP `499` is a convention of some reverse proxies (such as Nginx), **not an HTTP status Tomcat is required to return**. Evaluate outcomes using multiple signals rather than requiring every client abort to produce the same status code.

## 6. Executing Normal and Over-Limit Uploads

Adjust the URLs below to match your actual host, port, and context path. Test directly against the connector first:

```bash
curl --http1.1 -v \
  -F "file=@upload-1MiB.bin" \
  -o response-small.txt \
  -w "\nHTTP=%{http_code} uploaded=%{size_upload} time=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload

curl --http1.1 -v \
  -F "file=@upload-199MiB.bin" \
  -o response-large.txt \
  -w "\nHTTP=%{http_code} uploaded=%{size_upload} time=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload

curl --http1.1 -v \
  -F "file=@upload-205MiB.bin" \
  -o response-rejected.txt \
  -w "\nHTTP=%{http_code} uploaded=%{size_upload} time=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload
```

For U01 and U02, verify status `201` and `received=...` in the body. `curl`'s `size_upload` is typically larger than the file size because it includes multipart boundaries and headers. Do not compare `size_upload` directly against `maxFileSize`; `size_upload` counts total HTTP payload sent, whereas `maxFileSize` applies per `Part`.

For U03, capture the response, `curl` stderr, Servlet/Tomcat logs, and network behavior together. When Tomcat stops reading due to size limits, `maxSwallowSize` may cause the connection to close before `curl` receives `413`. Treat this as an explainable outcome, though production applications should aim for clear error responses along their deployment path. If a proxy has a lower limit than 205 MiB, the request may be blocked before reaching Tomcat.

After each run, verify that the temp directory does not grow continuously and subsequent small requests still succeed. Record a failure if test files persist or disk space runs out for the next run.

## 7. Testing Slow Clients

### 7.1. Steady Rate-Limited Upload

The following command limits upload speed to about 64 KiB/s. A 1 MiB file takes roughly 16 seconds theoretically, excluding overhead:

```bash
curl --http1.1 -v \
  --limit-rate 64k \
  -F "file=@upload-1MiB.bin" \
  -w "\nHTTP=%{http_code} total=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload
```

Observe `currentThreadsBusy`, connection counts, active requests, and total duration. With synchronous Servlets, if many requests block waiting to read body bytes, threads may be occupied for a significant time. A request taking longer than 10 seconds **is not sufficient** to conclude that `connectionUploadTimeout=10000` is broken: read timeouts typically reset whenever new data arrives.

### 7.2. Client Sends Partial Body Then Stalls Completely

To verify timeouts caused by **no new bytes arriving**, use a TCP client that controls send timing. This Python 3 example builds a valid multipart request, sends the initial segment, waits 15 seconds, and then attempts to send the rest:

```python
import socket
import time

host, port = "127.0.0.1", 8080
path = "/demo/upload"
boundary = "TestBoundary123"
body = (
    b"--TestBoundary123\r\n"
    b'Content-Disposition: form-data; name="file"; filename="slow.bin"\r\n'
    b"Content-Type: application/octet-stream\r\n\r\n"
    + b"x" * 4096
    + b"\r\n--TestBoundary123--\r\n"
)
headers = (
    f"POST {path} HTTP/1.1\r\n"
    f"Host: {host}:{port}\r\n"
    f"Content-Type: multipart/form-data; boundary={boundary}\r\n"
    f"Content-Length: {len(body)}\r\n"
    "Connection: close\r\n\r\n"
).encode("ascii")

with socket.create_connection((host, port), timeout=5) as sock:
    sock.settimeout(20)
    sock.sendall(headers + body[:256])
    time.sleep(15)  # Longer than the 10s read timeout in the example.
    try:
        sock.sendall(body[256:])
        print(sock.recv(4096))
    except (BrokenPipeError, ConnectionResetError, socket.timeout) as exc:
        print("Socket closed or timed out:", type(exc).__name__)
```

If the Connector applies the 10-second read timeout in this phase, the connection may close while the client stalls. The outcome may be an HTTP error, EOF, or reset depending on implementation. Measure via client timestamps and server logs. Do not assert that every case must return `408`; some cases end without a complete HTTP response.

Repeat with a stall duration **shorter** than the configured threshold, then longer. This distinguishes active timeout enforcement from random network errors. Compare against proxy body buffering when retesting through a proxy.

## 8. Testing Abrupt Client Disconnects

### 8.1. Aborting Mid-POST

Start a large rate-limited upload, wait a few seconds while data is transferring, and press **Ctrl+C**:

```bash
curl --http1.1 -v \
  --limit-rate 256k \
  -F "file=@upload-199MiB.bin" \
  http://127.0.0.1:8080/demo/upload
```

Record the abort timestamp, bytes `curl` reported sending, and server-side observations. A client that aborts actively usually **does not receive a final response**; do not require `4xx` on the client. On Tomcat, you may see `EOFException`, `ClientAbortException`, `Broken pipe`, or `Connection reset by peer`; the exact message depends on timing, protocol, and OS. Sometimes Tomcat logs no explicit exception at all.

Check temp files created by the multipart parser, partial files written by the application, file descriptors, active requests, and recovery speed. If the application writes to external storage, verify completion markers, transaction rollback, or incomplete-upload cleanup.

**Do not use client-reported bytes sent to claim the server wrote all those bytes.** Data may still sit in TCP buffers, proxy buffers, or parser buffers. Measure on the server side and verify checksums on successful uploads.

### 8.2. Client Reads Slowly or Disconnects Mid-Download

The reverse direction is also worth testing if the application has download endpoints:

```bash
curl --http1.1 -v \
  --limit-rate 32k \
  -o download-test.bin \
  http://127.0.0.1:8080/demo/large-download
```

While the response is streaming, press **Ctrl+C** and verify the Servlet closes its `OutputStream`, file handles, and frees its worker thread. A failure **writing the response** differs from a failure **reading an upload**, even though both may manifest as connection reset. If the server already committed status `200` before the disconnect, the access log may still show `200`; that does not mean the client received the intact file.

### 8.3. Additional Edge Cases to Test

- Disconnect right after headers before body, mid-body, and after the final body byte before the response arrives.
- Bodies with `Content-Length`, chunked bodies (if supported), and multipart requests with multiple `Part`s.
- Requests with `Expect: 100-continue` to observe whether the client sends the body after the interim response.
- HTTP/1.1 keep-alive and HTTP/2, if actually used; verify stream closure vs. full connection closure.
- Client timeout followed by automatic retry: verify file writes are not duplicated. Applications require idempotency or upload IDs when business logic demands it.

## 9. Observability and Root-Cause Identification

Never conclude from a single log line. For each scenario, collect:

| Source | Data to Record | Question to Answer |
|---|---|---|
| Client | Status, socket errors, bytes sent/received, timing, disconnect timestamp | Did the client see a response or a closed connection? |
| Reverse proxy | Request ID, upstream status, bytes, timeouts, buffering | Did the request actually reach Tomcat? |
| Tomcat access log | Timestamp, method/path, status, response bytes, duration | How far did Tomcat process the request? |
| Application/Tomcat logs | Start/completion, exception chain, actual bytes read, cleanup errors | Did the failure happen during parsing, reading, saving, or writing response? |
| JMX/metrics | `currentThreadsBusy`, connection count, request count, error count, processing time | Are resources retained after the request ends? |
| JVM and OS | Heap, GC, CPU, file descriptor/handle count, free disk and inodes | Are memory, temp files, or disk space leaking or exhausted? |

You can enable `AccessLogValve` with fields sufficient for correlation; for example, a pattern using `%D` records request duration in milliseconds:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%h %t &quot;%r&quot; %s %b %D" />
```

If an access log is already configured, update it in a controlled manner instead of declaring a duplicate Valve. For finer investigation, add a request ID across proxy and application, high-resolution timestamps, actual bytes processed by the server, and termination reason. Avoid logging sensitive filenames, request bodies, or credentials.

In JMX, MBeans in the Connector's `ThreadPool` and `GlobalRequestProcessor` groups typically expose useful metrics (such as `currentThreadsBusy`, `requestCount`, `errorCount`, `bytesReceived`). Exact names depend on protocol and configuration; verify against the running instance. Socket closure does not prove all temp files were deleted: inspect the temp directory and application output directory separately.

## 10. Concurrency and Resilience Testing

After single-request tests, run a **bounded** concurrency test in an isolated environment:

1. Measure a baseline with 10–20 small normal requests; record p50/p95 latency, error rate, busy threads, and free disk space.
2. Run a small group of slow clients, e.g., 5 connections, then step up to 10 and 20 if resources allow. Keep a parallel stream of small requests as a control group.
3. Deliberately abort a subset of uploading clients and record abort timestamps. Monitor active requests, `currentThreadsBusy`, and temp files across several observation intervals.
4. Stop the load and rerun the small request group; compare latency, errors, and free disk space against the baseline.
5. Repeat through the reverse proxy; distinguish proxy limits, timeouts, or buffering effects.

Do not launch hundreds of concurrent 199 MiB uploads without budgeting disk, bandwidth, and connection counts. A valid test applies measured pressure with defined stop conditions, recorded configuration, and repeatability.

Sample results table template:

| Run ID | Path / Protocol | Scenario | Client Outcome | Tomcat Outcome | Temp After Test | Threads Recovered | Assessment |
|---|---|---|---|---|---|---|---|
| RUN-01 | Direct / HTTP/1.1 | U01 - 1 MiB | `201` | Received all bytes | Clean | Yes | PASS if all criteria met |
| RUN-02 | Direct / HTTP/1.1 | U03 - 205 MiB | `413` or explained reset | Rejected over limit | Clean | Yes | Verify policy + logs |
| RUN-03 | Proxy / HTTP/1.1 | U06 - abort | Client aborted | Determine how much proxy forwarded | Clean | Yes | Compare to path expectations |

This is an **expected-result template**, not executed results. Never mark PASS before collecting real measurement evidence.

## 11. Common Implementation Bugs Exposed

**Misconfigured size limits.** Increasing `maxPostSize` and assuming 2 GiB uploads are controlled. For multipart uploads, configure `maxFileSize`, `maxRequestSize`, application policy, and proxy limits appropriately. For streaming uploads, the application must count bytes itself and reject once over budget.

**Buffering entire bodies on the heap.** Calling `readAllBytes()` or collecting into a `ByteArrayOutputStream` scales memory consumption with concurrent uploads. Stream with a fixed-size buffer and enforce size/disk limits.

**Failing to clean up partial files.** The client aborts, parsing fails, or saving throws an error, yet the application lacks `finally` cleanup. Tests must inspect both Tomcat's temp path and the application's storage directory. Production systems also need cleanup for files orphaned after a JVM crash.

**Misunderstanding timeouts.** A client steadily sending 1 byte every few seconds may not trigger an idle read timeout. Evaluate rate quotas, concurrent connection caps, overall business-operation deadlines, and appropriate proxy/network protections.

**Confusing client faults with server crashes.** `Connection reset` does not automatically prove Tomcat crashed; a `200` in access logs does not prove the client received the full response. Correlate client traces, proxy traces, application logs, and actual byte counts.

**Retries creating duplicate records.** The client misses the final ACK and retries even though the server completed processing. For business uploads, use upload IDs, explicit completion states, and idempotent handling by design.

## 12. Test Completion Criteria

A test cycle is complete when there is sufficient evidence for the following:

- Valid uploads are processed completely, byte counts are accurate, and checksums match when real file persistence is tested.
- Over-limit uploads are rejected at the expected layer; the response or connection-closure behavior is documented and explained, with no false completed files.
- Steady slow clients and stalled clients are distinguished experimentally alongside actual timeout configuration and observations.
- Upon client abort, the application does not retain partial data beyond defined policy; temp files, handles, threads, and connections return toward baseline after processing ends.
- Under concurrent load, normal requests still meet agreed SLO thresholds; overload, if reached, produces diagnosable responses and logs.
- Results include timestamps, Tomcat/Java versions, topology, limit configuration, client counts, reproduction commands, and log/metric evidence so others can rerun the test.

After completion, remove large fixtures, response artifacts, and test data from the test environment; file a separate report detailing any configuration changes to review. **Limits, timeouts, logs, and cleanup must be tested as an end-to-end chain from client through Tomcat to storage**, because upload failures usually arise at the interactions between these layers.
