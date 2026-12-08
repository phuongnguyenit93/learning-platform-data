# Request Size, Upload, and Resource Consumption Limits

Java applications running on Apache Tomcat routinely receive client data through URLs, headers, forms, JSON bodies, and multipart uploads. Without proper limits, a client can send oversized requests, excessive parameters, excessive parts, continuous file uploads, or many very slow connections. The consequences extend beyond HTTP errors to **heap exhaustion, full temp disks, worker thread saturation, increased latency, or disruption of other applications** sharing Tomcat.

Conversely, tightening limits improperly breaks business workflows: valid files receive 413, multi-field forms lose parameters, JSON requests are blocked by a proxy before reaching the Servlet, or browsers fail to see error responses when Tomcat closes the connection before reading the full upload.

This lesson belongs to the **Server Hardening** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. Its goal is to design limits across **edge/proxy → Tomcat Connector → Servlet/multipart parser → application → memory/disk and downstream**, then verify them with real requests, logs, and metrics. Attribute names and default limits can change across Tomcat branches and patch levels; the configurations below are deliberate examples to verify against documentation for your exact version.

## 1. Threat model and processing boundaries

A large request consumes resources across multiple layers, sometimes **before application code has any chance to inspect the data**:

~~~mermaid
flowchart TD
    C["Client / script / browser"] --> E["CDN, WAF, rate limit"]
    E --> P["Reverse proxy / ingress"]
    P --> T["Tomcat Connector and Coyote"]
    T --> M["Catalina Host, Context, Filter"]
    M --> S["Servlet parser / MultipartConfig"]
    S --> A["Application validation"]
    A --> D["Storage / database / service"]
    T -.-> N["Sockets, buffers, worker threads"]
    S -.-> R["RAM / temp files / file descriptors"]
    A -.-> W["CPU, scan, quotas, downstream"]
~~~

Each layer should have clear responsibilities:

1. **Edge/WAF** limits raw requests, rates, and untrusted access sources.
2. **Reverse proxy** rejects oversized bodies and slow clients as early as possible, per route type.
3. **Connector** limits request line/headers, parameter counts, certain body parse/swallow behaviors, and connection resources.
4. **Servlet multipart parser** limits individual files, total multipart request size, and temp-file spill thresholds.
5. **Application** validates file types, business rules, ownership, cumulative quotas, upload counts, and access rights.
6. **Storage/OS** limits disk capacity, inodes, file permissions, process/file descriptor counts, and container resources.

This is a **defense in depth** strategy. Setting `maxPostSize` on the Connector does not replace JSON body caps, storage quotas, or processing deadlines. Likewise, a proxy limit is insufficient if an attacker has a direct path to the backend.

## 2. Quantities that must be capped independently

| Quantity | Example | Why separate it? |
|---|---|---|
| Request line/URL | URL with long query | Not identical to body size |
| Total request headers | Huge Cookie or Authorization | Can fill buffers or exceed parse limits before the Servlet |
| Header count | Thousands of tiny headers | Small byte total does not imply low parse cost |
| Parameter count | Many key/value pairs in query/form | Each parameter consumes memory/CPU |
| Form size parsed as parameters | `application/x-www-form-urlencoded` | Governed by `maxPostSize`; not all body types |
| Total request body | JSON, binary, multipart | Needs proxy limits or streaming caps by body type |
| Single uploaded file size | 10 MiB file | Not identical to total multipart request |
| Part count and part headers | Many tiny files/fields | Increases metadata and memory despite small files |
| Concurrent requests/connections | 500 simultaneous uploads | Governs total RAM, disk I/O, and threads/connections |
| Upload speed/duration | Client drips slowly over minutes | Ties up sockets, buffers, and intermediate resources |
| Long-term storage volume | One user uploads 1,000 files | Per-request limits do not stop cumulative disk exhaustion |
| Post-processing size | Small compressed archive expands huge | Small network bytes can amplify CPU/RAM/disk |

**MiB and MB are not the same:** 1 MiB equals 1,048,576 bytes, whereas 1 decimal MB equals 1,000,000 bytes. Tomcat attributes generally take **bytes**, while reverse proxies may use size suffixes like `m`. When testing near boundaries, account explicitly for units and multipart boundary/header overhead.

### Defining policy from real requirements

Suppose `/orders/upload` allows **one file up to 10 MiB**, small metadata, and a total request around 12 MiB. Do not use this requirement to allow every route to accept 100 MiB bodies. Regular JSON routes may need far smaller limits, while data import routes may need dedicated limits.

A sound policy specifies together: maximum size, applicable methods/URLs, enforcing layer, rejection status/body, timeouts, user quotas, and acceptance tests. Usually **no single number fits every layer**.

## 3. Key limits on the Tomcat HTTP Connector

In `server.xml`, HTTP/1.1 or HTTP/2-capable Connectors include several size and resource settings. Note their scope:

| Representative attribute | Function | Should not be mistaken for |
|---|---|---|
| `maxHttpRequestHeaderSize` | Limits bytes of request line and headers per implementation | Limit on JSON bodies or multipart files |
| `maxParameterCount` | Limits parameters parsed by Tomcat from query and certain body types | Total keys in every JSON object |
| `maxPostSize` | Limits POST body bytes processed **when Tomcat converts data into request parameters** | General byte cap for all POST/PUT/JSON/binary uploads |
| `maxSwallowSize` | Limits body bytes Tomcat may read and discard after an aborted/rejected upload | Permitted upload size or total request body |
| `maxConnections` | Limits concurrent connections accepted by the Connector per protocol/implementation | Concurrent running requests in all cases |
| `acceptCount` | Queue depth for incoming connections once active capacity is reached | Unbounded business queue |
| `maxThreads` | Limits processing threads when Connector uses its internal thread pool | Memory or request body cap |
| `connectionTimeout` | Timeout related to receiving data on the connection | Absolute deadline for an entire upload |
| `keepAliveTimeout` / `maxKeepAliveRequests` | Caps idle time or requests reusing a connection | Protection against all slowloris or overload patterns |

**Illustrative** example for an internal HTTP Connector behind a proxy:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           address="127.0.0.1"
           maxHttpRequestHeaderSize="16384"
           maxParameterCount="1000"
           maxPostSize="2097152"
           maxSwallowSize="2097152"
           maxConnections="2000"
           acceptCount="100"
           maxThreads="150"
           connectionTimeout="20000"
           keepAliveTimeout="15000" />
~~~

In this example, `maxPostSize` is 2 MiB for the parameter parser scope; it **does not** mean a 10 MiB multipart file upload is always rejected by Tomcat. `maxHttpRequestHeaderSize` is 16 KiB for request headers/request line, not the body. Address `127.0.0.1` makes sense only when proxy and Tomcat share a host; in container setups or remote-proxy architectures, bind the appropriate internal interface and use firewall/network policies to block direct Internet access.

If Tomcat uses a shared **Executor**, thread pool attributes on the Connector may no longer govern worker threads in the usual way; verify the Executor and protocol handler in use. Concurrency limits also mean different things between HTTP/1.1 and HTTP/2 multiplexing.

### Note on default values

Do not take default values from an old article into operations without checking your Tomcat patch level. Several parser, multipart, and HTTP/2 limits have changed in security updates. When configuring values, verify **the attribute is supported** on your Tomcat branch, its units, and check startup logs for unrecognized property warnings.

## 4. maxPostSize: true scope and common pitfalls

`maxPostSize` is the most commonly misunderstood attribute. It governs how much data Tomcat processes when **parsing a request body into parameters** (typically URL-encoded forms, and form parts of multipart requests under supported conditions), not a universal body-size gate.

Three cases to distinguish:

**URL-encoded form**

~~~http
POST /orders/form HTTP/1.1
Content-Type: application/x-www-form-urlencoded

name=A&quantity=10&comment=...
~~~

When code calls `request.getParameter(...)`, Tomcat may parse the form body and enforce `maxPostSize`. Beyond parsed bytes, also check `maxParameterCount`.

**JSON body**

~~~http
POST /orders/api/import HTTP/1.1
Content-Type: application/json

{"items":[...]}
~~~

If a Servlet/framework reads `request.getInputStream()` and parses JSON itself, `maxPostSize` **does not** guarantee JSON is capped at that byte count. Enforce total body limits at the proxy/gateway and in the application streaming parser.

**Multipart upload**

~~~http
POST /orders/upload HTTP/1.1
Content-Type: multipart/form-data; boundary=...

[multipart headers, form fields, file bytes]
~~~

`maxFileSize`/`maxRequestSize` in `MultipartConfig` or your framework's multipart parser are the limits designed for files and total multipart bodies. `maxPostSize` can still affect form-field data converted to parameters, but do not rely on it alone to claim file uploads are protected.

### HTTP 413 does not always come from maxPostSize

Requests rejected by a proxy based on `Content-Length` or body bytes may return 413 before reaching Tomcat. Conversely, Servlet parameter parsing failures may surface as exceptions, 400, or application/framework-mapped statuses depending on version. Always verify **which layer rejected the request** via proxy logs, Tomcat logs, and exceptions rather than concluding from a status code alone.

## 5. Limiting multipart uploads with the Servlet API

With the Servlet API, applications can declare per-Servlet multipart settings via **`@MultipartConfig`** or the `multipart-config` element in `web.xml`:

| Setting | Meaning | Points to note |
|---|---|---|
| `maxFileSize` | Max bytes for **a single part** treated as a file by the Servlet parser | Many small files can still exceed total request size |
| `maxRequestSize` | Max bytes for the **entire** multipart request | Includes multipart overhead, not just file payload |
| `fileSizeThreshold` | Threshold to spill part data from memory to temp file per implementation | Not a cap on allowed upload size |
| `location` | Directory container uses for temporary parts | Needs minimal permissions, enough capacity, and must stay outside webroot |

A value of `-1` on some `MultipartConfig` attributes denotes **unlimited** per the Servlet contract; do not use it to strip protections in production without an equivalent control. Exactly when the parser writes to disk, how many parts are kept, and how temp files are cleaned can vary by version and implementation.

### Example with annotation

Suppose the app allows one document up to **10 MiB** and total multipart request up to **12 MiB**:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/upload")
@MultipartConfig(
    fileSizeThreshold = 256 * 1024,
    maxFileSize = 10L * 1024 * 1024,
    maxRequestSize = 12L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Handler shown in the next section.
}
~~~

This example targets **Tomcat 10.1/11** using the `jakarta.servlet` namespace. On Tomcat 9, applications use `javax.servlet`. The 12 MiB cap leaves headroom for multipart framing/form fields and avoids a 10 MiB file plus oversized metadata. These numbers are illustrative: size them based on real files, field counts, boundary overhead, and business needs.

### Equivalent configuration in web.xml

If the Servlet is registered via deployment descriptor:

~~~xml
<servlet>
    <servlet-name>UploadServlet</servlet-name>
    <servlet-class>com.example.upload.UploadServlet</servlet-class>
    <multipart-config>
        <file-size-threshold>262144</file-size-threshold>
        <max-file-size>10485760</max-file-size>
        <max-request-size>12582912</max-request-size>
    </multipart-config>
</servlet>

<servlet-mapping>
    <servlet-name>UploadServlet</servlet-name>
    <url-pattern>/upload</url-pattern>
</servlet-mapping>
~~~

You do not need both annotation and `web.xml`. If using both, understand Servlet metadata merging/override rules by version and deployment so you do not configure conflicting thresholds in two places. The elements above are a `web.xml` excerpt, not a complete XML file.

### Other multipart parsers

If the app uses an external upload library or framework-specific multipart handling, determine **which parser actually reads the request** and which limits apply. `@MultipartConfig` should not be treated as a reliable barrier for a framework reading raw bodies and parsing a different format itself. An upload endpoint behind a reverse proxy, filters, and a framework may traverse multiple distinct limits; test end-to-end.

## 6. Beyond file bytes: part counts and per-part headers

Multipart allows many parts, each with its own headers, holding files or fields. An attacker can send **many tiny parts**, creating numerous objects, temp files, and parsing overhead even when total bytes remain modest.

On supporting Tomcat versions, the Connector or parser provides limits such as **`maxPartCount`** and **`maxPartHeaderSize`**. However, exact attribute names, scope, and support vary across Tomcat 9, 10.1, 11, and patch releases; consult the **HTTP Connector documentation for your exact version** and verify startup logs show no invalid property warnings.

Barriers to consider:

1. Cap total multipart bytes in `MultipartConfig`.
2. Cap bytes per file and per part in the parser mechanism.
3. Cap part/file/field counts at the container or framework where supported.
4. Cap `maxParameterCount` for parameters recognized by Tomcat.
5. Cap sizes of business field values, not only file bytes.
6. Enforce rate limits and upload count quotas per user/tenant.

A 12 MiB body containing tens of thousands of empty parts behaves very differently from one 12 MiB file. If running a Tomcat version without `maxPartCount`, enforce limits via an appropriate parser/framework and apply edge limits; never add an unsupported attribute and assume protection is active.

### Oversized headers and header count

`maxHttpRequestHeaderSize` controls total size of the request line and headers per HTTP Connector config; it does not necessarily cap headers **of individual multipart parts** inside the request body. Those are two separate parser layers.

A request with a huge cookie or JWT may be rejected **before reaching the application**, whereas a multipart request with hundreds of part headers requires control at the multipart parser. Distinguish the originating layer when investigating 400/431/413.

## 7. Example upload handler that does not trust client filenames

An endpoint that checks only file size and writes using the browser-supplied name remains exposed to path traversal, spoofed file types, malicious payloads, or quota abuse. In the following example, storage is a directory **outside webroot**, pre-provisioned with proper permissions; the server-side filename is freshly generated instead of using client input.

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

@WebServlet("/upload")
@MultipartConfig(
    fileSizeThreshold = 256 * 1024,
    maxFileSize = 10L * 1024 * 1024,
    maxRequestSize = 12L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    private static final Path PRIVATE_DIR =
            Path.of("/srv/orders-private/uploads");

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws IOException, ServletException {
        // Authentication, authorization, and rate-limit checks
        // must happen before saving the file.

        final Part part;
        try {
            part = request.getPart("file");
        } catch (IllegalStateException sizeLimitViolation) {
            response.sendError(413, "Upload exceeds configured limit");
            return;
        }

        if (part == null || part.getSize() == 0) {
            response.sendError(400, "Missing file");
            return;
        }

        Path target = PRIVATE_DIR.resolve(
                UUID.randomUUID().toString() + ".pending");

        try (InputStream input = part.getInputStream()) {
            Files.copy(input, target);
        } finally {
            part.delete();
        }

        // Proceed to type validation, scan/quarantine, checksum,
        // owner metadata persistence, and moving to safe storage.
        response.setStatus(HttpServletResponse.SC_CREATED);
    }
}
~~~

**Scope limitations of this example:** This is instructional code showing how to combine `MultipartConfig` with private storage; **it is not production-ready on its own**. It still lacks quota enforcement, content-signature validation, virus/malware scanning, transactional/audit logging, cleanup on write failure, tenant/ownership verification, symlink/race protection, and retention management. Handlers should report success only after validation/commit completes. Parsing errors may also be thrown by the container/framework as `ServletException` or `IOException` rather than only `IllegalStateException`, so proper exception mapping is required.

Never use `part.getSubmittedFileName()` as a storage path, even after extracting the basename; treat client filenames strictly as sanitized metadata if business logic needs them. Never let users download files directly from webroot without authorization and content controls. Files may carry HTML, SVG, scripts, or hazardous content; control `Content-Type` and `Content-Disposition` when serving.

### Do not use request.getBytes() for large uploads

Application APIs or frameworks may offer methods that load the entire body into a byte array. If 50 MiB uploads are buffered in RAM per request, just a few dozen concurrent uploads create heavy heap and GC pressure. For large payloads, prefer **bounded streaming**, controlled temporary storage, and a byte counter while reading.

Still, streaming is not free: it holds sockets, threads, I/O, and can fill disks without quotas, timeouts, or rate limits. Never treat "it streams" as proof that resources are protected.

## 8. Temp files, disk quotas, and per-upload resources

When a multipart parser spills parts to disk, it uses the configured temp location or the ServletContext/Container temp directory per implementation. A shared temp disk can fill up even when the final file destination still has free space.

Separate zones by responsibility:

- **Staging/temporary directory:** where parser and application place unverified data; minimal permissions, quotas, and clear cleanup policy.
- **Quarantine directory:** where files await scanning/validation if security checks are required.
- **Durable storage:** stores verified files alongside owner/tenant metadata and retention policies.
- **Logs:** trace requests, storage status, byte counts, and check results; never log raw files or secrets.

On servers or containers, monitor both **capacity (bytes)** and **inode/file counts**. Millions of tiny files can exhaust inodes before byte capacity runs out. If the temp directory and logs share the system partition, an upload spike can disrupt log writing and other services.

### Estimating temp capacity by concurrency

Suppose 30 uploads run concurrently, each allowed to stage up to 20 MiB temporarily. Theoretical temporary data could reach:

~~~text
30 requests x 20 MiB/request = 600 MiB
~~~

This is **not a guaranteed upper bound on memory or disk**. The multipart parser may allocate extra buffers, metadata, multiple temp parts, and copy bytes. Post-parse uploads may also exist simultaneously in quarantine and final storage, multiplying footprint. Add headroom for retries, async processing, and retention when sizing.

A capacity model:

~~~text
peak_temp_bytes
  ~= active_uploads x temporary_bytes_per_upload
     + parser_overhead + in_flight_copies + retry_headroom

durable_storage
  ~= sum(size of accepted files until retention/delete)
~~~

In systems with tight RAM or small ephemeral disks, design a dedicated **concurrent upload cap** instead of merely lowering `maxThreads` across Tomcat. Uploads are I/O-heavy and can starve short API requests if they share the entire thread pool, CPU, filesystem, or connection budget.

### Quotas per user and tenant

A 10 MiB per-file limit does not stop one account from uploading 10,000 files. Implement:

1. Max uploads per user/IP within a window, accounting for NAT/shared IPs.
2. Total stored files and bytes per user/tenant.
3. Pending async scan/conversion jobs.
4. Rules to clean up incomplete, failed, or cancelled files.
5. Volume resource limits and near-full policies.

Quotas should be checked with **atomic reservation** in multi-node environments so parallel uploads do not exceed limits by reading a stale balance simultaneously. When using object storage, also enforce incomplete multipart upload policies and lifecycle cleanup.

## 9. Worker threads, connections, and concurrent requests

Body caps control single-request size, but are **insufficient** to control aggregate load. A client can open many connections or send many uploads just below the threshold.

Resource layers:

| Resource | Consumption mechanism | Recommended barrier |
|---|---|---|
| TCP connections | Keep-alive, slow clients, proxy pooling | `maxConnections`, timeouts, reverse proxy |
| Worker threads | Blocking I/O, parsing, file writes, synchronous scans | `maxThreads`/Executor, concurrency limit, async jobs |
| Heap | Buffers, form fields, in-memory parts, JSON trees | Part/form thresholds, streaming, heap metrics |
| Native/direct memory | Socket buffers, TLS, NIO/direct buffers | Connection limits and cgroup/JVM memory caps |
| Disk I/O | Temp files, renames/copies, scans, storage | Quotas, semaphores, throughput monitoring |
| CPU | TLS, compression, checksums, decoding, antivirus | Rate limits, CPU quotas, isolated queues/workers |
| Downstream | Database inserts, object storage, callbacks | Timeouts, backpressure, retry budgets |

Do not conflate **`maxConnections`** with **`maxThreads`**. An HTTP/1.1 keep-alive connection can sit idle between requests without holding a worker thread continuously; an HTTP/2 connection can carry many concurrent streams. Concurrency limits may reside at the HTTP/2 protocol, Executor, or ingress rather than solely the HTTP/1.1 Connector.

### maxThreads and Executor

If Tomcat uses a shared Executor across multiple Connectors, the Executor manages the thread pool; per-Connector `maxThreads` may no longer apply as expected. Growing the thread pool does not create infinite RAM, CPU, or disk throughput; for blocking upload/scan workloads, adding threads can worsen contention.

Prefer:

- Measuring request latency, queueing, busy threads, and connection counts.
- Offloading slow scan/thumbnail/transcoding jobs to bounded queues/background workers.
- Assigning a dedicated concurrency quota to upload endpoints at the proxy/app.
- Returning 429 or 503 per overload policy when out of capacity; never let queues hang indefinitely.

**Rate limits** control requests over time; **concurrency limits** control simultaneously active requests; **size limits** control bytes per request. All three complement rather than replace one another.

## 10. Slow-upload clients and timeouts

Attackers or unstable networks can trickle headers/bodies very slowly, tying up connections, buffers, or threads for extended periods. Design timeouts per stage:

- **Header/read timeout:** prevents clients from dragging out header transmission indefinitely.
- **Upload body timeout:** restricts clients dripping body bytes too slowly.
- **Application processing timeout:** bounds scanning/storage after receiving the body.
- **Downstream timeout:** bounds calls to storage/databases/services.
- **Idle keep-alive timeout:** reclaims connections sending no new requests.

Tomcat's HTTP Connector includes settings such as `connectionTimeout`, `keepAliveTimeout`, `disableUploadTimeout`, and `connectionUploadTimeout`, though exact semantics and applicability must be checked against your protocol handler and version. Specifically, **`connectionTimeout` should not be treated as an absolute deadline for the entire request body**. A socket continuously sending small chunks can bypass many idle timeouts for long durations.

Illustrative example for a proxy + HTTP/1.1 setup:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           disableUploadTimeout="false"
           connectionUploadTimeout="60000"
           keepAliveTimeout="15000" />
~~~

Values here are in milliseconds per their respective configs, not blanket advice to enforce 60 seconds for every file. On mobile networks, valid uploads can take much longer. If you need a **total upload deadline** or **minimum data rate**, configure appropriate policies at the edge/proxy and test actual enforcement; Tomcat read timeouts do not replace those mechanisms.

When users observe 408, 499 in certain proxy logs, connection resets, or timeouts without an HTTP response, identify which component closed the connection. Do not assume every upload timeout is a Servlet code bug.

## 11. Reverse proxy as the first barrier for raw bodies

Enforcing request body limits near the client stops oversized data **before it consumes Tomcat's disk/parsers/workers**. Illustrative Nginx snippet for an upload endpoint:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    # TLS certificates and security headers are configured separately.

    location /orders/upload {
        client_max_body_size 16m;
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /orders/ {
        client_max_body_size 2m;
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

This is a **configuration excerpt**, not a full production TLS server block. Nginx can return 413 when the request body exceeds `client_max_body_size`. The 16m proxy cap is slightly above the Servlet example's 12 MiB `maxRequestSize`, allowing the Servlet to handle the 12–16 MiB range while anything over 16 MiB is blocked early at the proxy. If you want all oversized bodies on the route rejected at the proxy at the exact business threshold, align close to measured multipart overhead while accounting for how the proxy interprets units.

**Understand routing details:** `location` prefixes, `proxy_pass`, and URI rewrites in Nginx can alter paths. For example, avoid a trailing slash on `proxy_pass` unless intentional rewrite behavior is desired. Real configurations also require proper upstreams, retries, header trust, request buffering, TLS, and timeouts.

### Buffering and temp files at the proxy

Nginx can buffer all or part of the request body to temporary disk before forwarding to Tomcat, depending on `proxy_request_buffering` and related settings. Thus even before Tomcat sees the request, the proxy can incur heavy disk and I/O usage. Monitor the **proxy's temp directory** separately from Tomcat's temp directory.

If request buffering is disabled to stream uploads directly through the proxy to the backend, Tomcat may hold connections/resources longer at the client's upload speed. Do not toggle buffering solely for latency without checking threat model, memory, disk, and retry behavior.

### Backend bypass must be blocked

If Tomcat remains public on port 8080, attackers can call it directly and bypass the proxy's `client_max_body_size`/WAF. Use firewalls, security groups, network policies, and bind address settings so only authorized proxies or management networks reach the Connector.

With multiple instances/nodes, verify proxy and Tomcat configurations **on every node**. One node missing a body limit or running stale config makes cluster enforcement inconsistent.

## 12. Rejecting requests: understanding statuses and maxSwallowSize

Different limits do not necessarily produce the same HTTP status code:

| Status or symptom | Common meaning/scenario | Component to inspect |
|---|---|---|
| **413 Content Too Large** | Request body exceeds policy or parser limit | Proxy body limit, multipart `maxRequestSize`/`maxFileSize`, application |
| **414 URI Too Long** | Request target/URL too long | Edge, reverse proxy, Connector |
| **431 Request Header Fields Too Large** | Request headers exceed processing limit | Proxy or Tomcat HTTP parser |
| **400 Bad Request** | Invalid request or parser rejection; may be form/parameter error | Connector, parameter/multipart parser, framework |
| **408 Request Timeout** | Server did not receive complete request within time limit per semantics | Proxy, Connector, and client network |
| **429 Too Many Requests** | Request rate/quota exceeded | WAF, gateway, or application |
| **503 Service Unavailable** | Overload, maintenance, or backend unready | Proxy, load balancer, Tomcat thread/connection pool |
| **Connection reset/closed** | Client/proxy/Connector closed connection before client received full HTTP response | Timeouts, body swallow, network, process |

The modern standard name for 413 is **Content Too Large**; older clients/logs still display **Payload Too Large** or Request Entity Too Large. Do not infer the full cause from the status name alone.

### What problem does maxSwallowSize solve?

Suppose a client is sending a very large body, yet Tomcat or the Servlet decides to reject it after reading only part of it. If the server sends an error immediately and closes the socket while the client is still transmitting, some clients see **connection reset** instead of receiving a clean HTTP response.

Tomcat may attempt to **swallow** (read and discard) the remaining body to close the connection/deliver the response cleanly, though this consumes extra bandwidth, time, and connection slots. `maxSwallowSize` bounds how much body Tomcat will discard when an upload is aborted or rejected per Connector rules.

**Do not confuse `maxSwallowSize` with max upload size.** An accepted request is not automatically capped by `maxSwallowSize`; conversely, raising `maxSwallowSize` does not make `MultipartConfig` allow larger files.

### Should maxSwallowSize=-1 be used?

A value of `-1` on supporting Tomcat versions can mean unlimited body swallowing. It can help clients receive error responses in certain scenarios, yet against clients sending huge or slow bodies, the server must keep consuming resources to discard data. Avoid `-1` as a default without **reliable upstream body caps and timeouts**.

If clients still see resets after rejection:

1. Determine whether 413 originated at the proxy or Tomcat.
2. Check `Content-Length`/`Transfer-Encoding` and whether the client kept uploading after receiving the response.
3. Inspect Connector logs, reverse proxy logs, and network events.
4. Check `maxSwallowSize`, timeouts, and proxy buffer/body limits.
5. Choose a **controlled early-rejection** policy; never raise swallow indefinitely to mask a misconfigured upload setup.

### Parameter parse errors differ from 413

Tomcat can record parse failures for forms, parameter counts, or multipart, and frameworks may map exceptions to 400/413/500 depending on configuration. An upload endpoint may return 500 if code fails to handle limit-exceeding exceptions cleanly. Validation therefore needs **error mapping** so invalid requests get contract-compliant responses without leaking stack traces.

Never return full exceptions, filesystem paths, or stack traces to clients when thresholds are exceeded. Log technical details to protected internal logs and return a clear, safe message to the client.

## 13. HTTP/1.1, chunked, and HTTP/2: never trust Content-Length alone

Some requests carry `Content-Length`, some use `Transfer-Encoding: chunked`, and HTTP/2 uses DATA frames with stream-specific flow control. Checking only the **`Content-Length` header** in application code is insufficient, as it may be absent or data may arrive via another framing mechanism.

Safe principles:

- Use body-size limits in proxies/Connectors/parsers that **count actual received bytes**.
- When reading streams manually in application code, maintain a byte counter and stop upon exceeding the threshold.
- Let standard HTTP parsers handle framing and reject malformed requests; never combine `Content-Length` and `Transfer-Encoding` with ad-hoc custom logic.
- For HTTP/2, inspect stream/concurrency and header limits on the active Tomcat protocol handler.
- Prevent CDN, proxy, and Tomcat from interpreting request framing differently; inconsistencies can create **HTTP request smuggling** risks.

### Content-Encoding and compressed payloads

If the application or middleware accepts compressed request bodies, the wire size **is not** the decompressed size. A tiny compressed payload can expand into massive data, exhausting CPU/heap/disk.

Enforce all of:

1. Cap on **encoded** bytes received over the network.
2. Cap on **decoded** bytes after decompression.
3. Cap on expansion ratio, nesting depth, entry/file count, and decompression time.
4. Staging disk quotas and concurrent decompression limits.
5. Schema/JSON depth limits, XML entity expansion limits, or parser caps per content type.

If the application accepts ZIP imports, defend against zip bombs, zip slip, symlink entries, and excessive entry counts. Servlet `maxRequestSize` does nothing to stop gigabytes from expanding out of a validly uploaded 10 MiB ZIP.

## 14. Building a threshold-exceedance test suite

Limit policies are trustworthy only when tested along the **real request path**, not just by reading `server.xml` or annotations. Every critical endpoint should have at least these test cases:

| Case | Test input | Expected outcome |
|---|---|---|
| Below threshold | Small file, valid form | Succeeds per business logic and stores properly |
| Exact threshold | File matching `maxFileSize`, valid multipart framing | Handled per policy, no unexpected parser error |
| Over `maxFileSize` | File a few bytes above limit | Rejected; no unapproved file saved |
| Over `maxRequestSize` | Multiple files/fields exceeding total | Rejected; temp files cleaned up per mechanism |
| Over `maxParameterCount` | Many small parameters | Rejected or clear parse error handling |
| Oversized header/URL | Large cookie/header or query | Blocked at appropriate layer; consumes minimal app resources |
| Many small parts | Part count over policy | Blocked by part count/field count controls |
| Large JSON body | `application/json` larger than policy | Capped by proxy or app, **not relying on `maxPostSize`** |
| Missing `Content-Length` | Valid chunked upload or HTTP/2 test | Byte cap still enforced |
| Slow upload | Low-rate body trickle in test env | Timeout/bandwidth policy triggers; does not hold resources indefinitely |
| Many concurrent uploads | N concurrent uploads above threshold | Backpressure/rate limit engages; disk/threads not exhausted |
| Reverse proxy bypass | Direct request to backend port from external network | Connection blocked by network policy |

Run threshold-exceedance or concurrency tests **only in environments with testing authorization and isolated quotas**. Never stress production or send large payloads to live endpoints just to verify a limit without an impact plan.

### Example curl multipart test

Assume valid test fixtures `small-test.bin` and `oversized-test.bin` exist in the test environment:

~~~bash
# Upload a file through the public path and inspect HTTP status.
curl --silent --show-error \
  --output response.txt --dump-header response.headers \
  --write-out 'status=%{http_code}\n' \
  -F 'file=@small-test.bin' \
  https://staging.example.com/orders/upload

# Oversized file: send no sensitive data and never run against production.
curl --silent --show-error \
  --output oversized-response.txt \
  --write-out 'status=%{http_code}\n' \
  -F 'file=@oversized-test.bin' \
  https://staging.example.com/orders/upload
~~~

In this example, the test files already exist and contain no user data. The response may be 413 from proxy/Servlet or another application-mapped status; tests must verify **status, response body contract, rejection-source logs, and remaining resources**, not merely grep for `413`.

### Testing non-multipart bodies

A JSON endpoint needs its own limits. Use valid JSON generated in a fixture:

~~~bash
curl --silent --show-error \
  -H 'Content-Type: application/json' \
  --data-binary @large-request.json \
  --output json-response.txt \
  --write-out 'status=%{http_code}\n' \
  https://staging.example.com/orders/api/import
~~~

Do not let test code generate unbounded giant payloads on shared machines. In CI, use size-controlled fixture files and limit retries. If an API accepts compressed data, add a case verifying **post-decompression size**.

### Testing Tomcat directly to isolate layers

From an authorized management network, send the same test file to the backend while preserving `Host`:

~~~bash
curl --silent --show-error \
  -H 'Host: staging.example.com' \
  -F 'file=@small-test.bin' \
  --output /dev/null \
  --write-out 'backend-status=%{http_code}\n' \
  http://10.0.1.11:8080/orders/upload
~~~

If the public path returns 413 while the backend accepts the request directly, the cause is likely a **proxy body limit**, though account for differences in source IP, TLS, request buffering, and auth. If the backend also rejects it, check the Servlet/parser. Never bypass the proxy for Internet-facing production endpoints; direct backend tests are strictly for authorized operators on internal networks.

## 15. Observing limits and resource load in production

Once limits take effect, confirm via **metrics and logs** that the system rejects offending requests, reclaims resources, and keeps serving valid traffic.

### Metrics to monitor

| Area | Practical metrics to watch | Used to detect |
|---|---|---|
| Edge/proxy | 413/400/408/429/499/503 counts by route, body size, request time | Large upload spikes, slow clients, overload |
| Tomcat Connector | Current connections, busy threads, max threads, request count, error count | Connection/worker exhaustion, backlog |
| JVM | Heap used, allocation/GC pauses, direct/native memory where available | Multipart/JSON parser memory pressure |
| Upload handler | Accepted/rejected bytes, files, reasons, processing latency | Rejection sizes and causes |
| Temporary storage | Used bytes, inodes, I/O latency, lingering temp files | Uncleaned temp files, full disk |
| Durable storage | File count, total bytes per tenant, remaining quota | Abuse/quota exhaustion |
| Background workers | Queue depth, active scans, failure/retry counts | Scan/conversion backlog |
| Cluster | Status rates and config versions per node | Nodes running divergent policies |

In Tomcat, JMX/MBeans for Connector, ThreadPool, and GlobalRequestProcessor can be used alongside JVM metrics. Exact object names/MBeans and metrics vary by protocol handler and version; verify against your live monitoring stack rather than hardcoding one object name for every Tomcat.

### Logs must aid tracing without leaking data

Example structured rejection event:

~~~text
utc=2026-11-28T09:40:12Z
request_id=req-1842
component=upload-handler
route=/orders/upload
decision=REJECT
reason=multipart_request_too_large
limit_bytes=12582912
http_status=413
instance=tomcat-b
~~~

This reveals **the deciding layer, reason, threshold, and node** without storing file bytes, original filenames, Cookies, or Authorization headers. If the proxy rejects before the request reaches the application, the application will have no log entry; that is why a correlation ID between proxy and Tomcat is necessary.

Never enable full request-body logging when investigating uploads, as it can **double disk write volume**, leak data, and trigger further outages. For filenames or metadata that may contain personal data, use controlled identifiers and appropriate masking.

### Upload-related SLIs/SLOs

Do not track 413 counts alone. Important indicators include:

- Valid upload success rate within target latency.
- Requests rejected due to client error vs. server/quota error.
- Time spent per phase: body receive, parse, scan, storage, and response.
- Temporary bytes left behind after failed/cancelled uploads.
- Impact of uploads on short API latency on the same Tomcat.
- Recovery time when a filesystem nears full or a backend loses connectivity.

A high 413 rate might indicate abuse, or simply that product raised allowed file size while the proxy policy stayed behind. Never judge security effectiveness solely by error counts; analyze by route, client type, and cause.

## 16. Incident scenarios and remediation

### Scenario A: an 8 MiB file gets 413 despite a 10 MiB Servlet limit

**Context:** `@MultipartConfig` sets `maxFileSize=10 MiB`, yet a browser uploading an 8 MiB file receives 413. The application logs no upload event.

**Hypothesis:** Nginx/ingress enforces `client_max_body_size=5m` on the route. The request is blocked **before Tomcat**, so raising `maxFileSize` inside the WAR has no effect.

**Verification:** check edge/proxy logs and `upstream_status`; if no corresponding upstream request exists, check the proxy body policy. Send a test request of the same size over an authorized internal backend path, noting differences in auth/Host/protocol.

**Resolution:** align proxy limits with business policy and Servlet multipart limits while keeping tighter caps on other routes; roll out and test files just below and just above the threshold.

### Scenario B: a 30 MiB JSON API payload bypasses maxPostSize=2 MiB

**Context:** operations believed `maxPostSize=2097152` protected all POSTs. A client still sends 30 MiB of JSON and the application loads the entire body into heap objects.

**Cause:** `maxPostSize` is not a universal limit for JSON bodies read as streams. Without a proxy body cap or streaming parser max-size, the application accepts larger payloads.

**Resolution:** configure body limits at the proxy/API gateway; enforce byte caps when reading streams or using streaming parsers; add schema/depth constraints and test both `Content-Length` and chunked bodies. Check memory allocations and avoid reading entire bodies into byte arrays unnecessarily.

### Scenario C: uploads are small yet the temp disk fills up

**Context:** every file is under 10 MiB, yet Tomcat's temp volume fills within hours.

**Hypothesis:** high upload concurrency, parser spilling temporary parts to disk, error paths missing cleanup, or scan/conversion jobs holding temp copies too long. File counts/inodes and logs may also share the same filesystem.

**Verification:** check the running process's actual temp dir, size/file counts, create/delete rates, request concurrency, and processing backlog. Never blindly delete temp files of a live application, which can break active requests.

**Resolution:** cap upload concurrency, enforce quotas and retention, ensure cleanup on failed/cancelled requests, separate temp storage from durable storage if appropriate, and add byte/inode alerts.

### Scenario D: users receive only connection reset on oversized files

**Context:** the Servlet rejects an oversized multipart request, yet the client keeps sending the remaining body and sees a reset connection.

**Hypothesis:** Tomcat stopped swallowing remaining bytes beyond `maxSwallowSize`, the client is still transmitting, or the proxy fails to relay the response cleanly.

**Verification:** inspect Connector logs, proxy status, remaining body size, connection duration, and swallow limits. Test in a controlled environment across sizes.

**Resolution:** prefer rejecting oversized bodies **at the proxy before forwarding**, and tune bounded swallow/timeouts when needed to return clean errors. Never set unlimited swallow without reliable upstream body caps.

### Scenario E: small form fails due to excessive parameters

**Context:** a URL-encoded request is only a few hundred KiB yet holds thousands of key-value pairs; the controller receives missing parameters or fails.

**Possible cause:** `maxParameterCount` was exceeded; the parser rejects or drops parameters depending on configuration and version. Total bytes under `maxPostSize` does not guarantee parameter count is allowed.

**Resolution:** refactor unreasonable form designs, set `maxParameterCount` to match real use cases, enable explicit rejection behavior if supported by your version, and test that handlers never treat missing data as valid input.

### Scenario F: system-wide slowdown after launching upload feature

**Context:** CPU/heap remain moderate yet API latency rises; Connector ThreadPool shows many busy workers and high disk I/O.

**Hypothesis:** blocking uploads/scans share the pool with short APIs. Long-lived requests reduce pool throughput.

**Resolution:** monitor busy threads, I/O wait, and request concurrency; offload scanning/transcoding to quota-bound workers; enforce upload concurrency limits; consider direct-to-object-storage architectures via time-limited URLs with dedicated security/size policies if suitable. Never raise `maxThreads` endlessly to compensate for insufficient disk or scan capacity.

## 17. Pre-production checklist for limits

1. Inventory endpoints accepting forms, JSON, multipart, binary, and file import/download.
2. For each endpoint, document limits on URL, headers, parameter count, body bytes, file bytes, part count, and file count.
3. Identify the enforcing layer for each limit: CDN/WAF, proxy, Connector, Servlet/framework, application, storage.
4. Verify Tomcat version and support for each Connector attribute, especially `maxPartCount`/`maxPartHeaderSize` if available.
5. Never treat `maxPostSize` as a total body limit across all `Content-Type`s.
6. Configure `MultipartConfig` or matching parser for uploads; set `maxFileSize` and `maxRequestSize` separately.
7. Verify temp location, RAM threshold, file counts, inode/byte quotas, and error-path cleanup.
8. Configure rate limits, concurrency limits, timeouts, and backpressure suited to workload.
9. Restrict Tomcat write permissions; store uploaded files outside webroot and scan/validate before use.
10. Restrict direct backend access so proxy body limits cannot be bypassed.
11. Test files at the threshold, one byte over, many small parts, large JSON, chunked encoding, and slow clients in test environments.
12. Verify HTTP 413/400/431/408/429/503 alongside originating-layer logs, not only final status.
13. Check `maxSwallowSize` and client error response behavior on rejected uploads, avoiding unlimited swallow workarounds.
14. Test sessions, authentication, CSRF, and ownership before accepting uploads.
15. Test concurrent resource load: busy workers, connections, heap, temp disk, inodes, and downstream queues.
16. Confirm consistent policies across all nodes, HTTP/1.1 vs. HTTP/2, and public/backend paths.
17. Emit structured logs with request ID, reason, limit, and node; never log bodies or secrets.
18. Add dashboards/alerts for temp disk, lingering file counts, upload reject rates, error spikes, and endpoint latency.
19. Prepare rollback if new thresholds break legitimate features; never roll back by removing all protections.
20. Periodically re-evaluate limits when product, traffic, data formats, frameworks, or Tomcat versions change.

## 18. Reference documentation for operations

- Apache Tomcat 10.1, HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1, HTTP/2 Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http2.html
- Apache Tomcat 10.1, Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1, Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Jakarta Servlet Specification and API (`MultipartConfig`, `Part`): https://jakarta.ee/specifications/servlet/
- HTTP Semantics, RFC 9110 (413, 414, 431, 408, and error responses): https://www.rfc-editor.org/rfc/rfc9110
- Nginx `ngx_http_core_module` (`client_max_body_size`, body buffering): https://nginx.org/en/docs/http/ngx_http_core_module.html

These URLs are starting points for lookup. When editing `server.xml` or proxies in practice, always consult the **documentation for the exact branch and patch level** of Tomcat, framework, and proxy in production. Different Tomcat versions introduce new limits or alter defaults through security updates. Having a property in a config file does not prove it is active; verify startup logs and run boundary request tests.

## Conclusion

Limiting request and upload sizes is a **multi-layer coordination problem**, not a single number configured in Tomcat. `maxPostSize` governs only bodies Tomcat parses into parameters within its supported scope; `maxHttpRequestHeaderSize` and `maxParameterCount` guard separate costs; `MultipartConfig` caps individual files and total multipart requests; `maxSwallowSize` affects how Tomcat discards unread bodies after rejection, not the upload cap. The reverse proxy must reject raw oversized bodies early, while the application must enforce content validation, access control, and quotas. Ultimately, **size limits + rate/concurrency limits + timeouts + RAM/disk monitoring** let the system accept valid uploads while resisting resource exhaustion from large, slow, or malicious requests.
