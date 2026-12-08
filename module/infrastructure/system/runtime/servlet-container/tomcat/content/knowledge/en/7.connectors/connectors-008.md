# Header Size, Body Size, and Request Parsing Limits

Apache Tomcat must parse HTTP data sent by clients before handing a request off to a Servlet. A request may contain a request line, multiple headers, query parameters, form fields, multipart parts, and a large body. Without sensible limits, a single request can consume excessive memory, CPU, buffers, or processing time; if limits are too low, legitimate clients can hit errors when sending large cookies, long tokens, multi-field forms, or file uploads.

When configuring Tomcat, distinguish **header limits**, **parameter parsing limits**, **multipart limits**, **body limits enforced by the application**, and **how much data Tomcat discards when aborting a request**. These limits address different problems. For example, `maxPostSize` is not a general cap on all JSON bodies, and `maxSwallowSize` is not an accepted upload size limit.

## 1. Parts of an HTTP request

An HTTP/1.1 request typically consists of a request line, header fields, a blank line separating headers, and an optional body depending on method/content:

~~~http
POST /orders?source=web HTTP/1.1
Host: app.example.com
Content-Type: application/json
Authorization: Bearer <token>
Content-Length: 32

{"orderId":"A-100","quantity":2}
~~~

Each part has a distinct role:

| Component | Example | Role |
|---|---|---|
| Request line | `POST /orders HTTP/1.1` | Method, request target, and HTTP version |
| Header fields | `Host`, `Content-Type`, `Authorization`, `Cookie` | Metadata and request control information |
| Query string | `?source=web` | Parameters embedded in the URL |
| Body | JSON, form data, multipart file | Application payload submitted |
| Multipart part headers | `Content-Disposition`, `Content-Type` | Metadata for each part in a multipart body |

Tomcat parses the request line and headers before the application reads the body. Parsing of query strings and form parameters can occur when the container or application accesses the parameter map. Multipart payloads are handled per Servlet configuration and corresponding APIs. Thus, no single attribute controls every byte of a request.

## 2. Four limit groups to understand

| Group | Example attributes / mechanisms | Purpose |
|---|---|---|
| Headers and request line | `maxHttpRequestHeaderSize`, `maxHeaderCount` | Limit header data size and header count |
| Request parameters | `maxParameterCount`, `maxPostSize` | Limit parameter count and POST data parsed into parameters |
| Multipart uploads | `maxPartCount`, `maxPartHeaderSize`, `multipart-config` | Limit part count, per-part headers, file size, and total request size |
| Discarding body on aborted requests | `maxSwallowSize` | Limit body bytes Tomcat reads and discards to clean up a connection after the app stops reading |

Beyond Connector attributes, reverse proxies or API gateways can enforce their own limits. Applications can also check body size while streaming. Production configs must coordinate across all of these layers.

## 3. Request line and HTTP header limits

### 3.1. maxHttpRequestHeaderSize

`maxHttpRequestHeaderSize` sets the maximum size of the request line and request headers accepted by the HTTP Connector. Attribute naming and support depend on the Tomcat branch; some older versions use `maxHttpHeaderSize` or compatibility aliases. Consult the Connector documentation for your exact running version.

This limit is usually measured in bytes, not visible character count. Headers with multibyte characters, large cookies, long JWTs, or many tracing headers can push the total size up quickly.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384" />
~~~

A value of 16384 equals 16 KiB. This is only an illustrative example; measure real requests before selecting a value. Raising limits carelessly can increase memory allocated per connection, especially under high concurrency.

The request line also consumes this budget. An overly long URL caused by a large query string can be rejected even if header fields are tiny. If errors occur only on long URLs, inspect the request target, proxy, and how the application passes data.

### 3.2. maxHeaderCount

`maxHeaderCount` limits the number of header fields the Connector parses for a single request. A request can have a small total byte count yet contain huge numbers of tiny headers; therefore, a count limit complements the byte-size limit.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100" />
~~~

The number 100 is merely a configuration example. Check your Tomcat version because defaults and support scope can change. When exceeded, the request can be rejected during parsing; the exact HTTP status and log message depend on the protocol implementation and version.

### 3.3. Headers that commonly bloat requests

- `Cookie`: numerous cookies or cookies storing too much client-side state.
- `Authorization`: long tokens or verbose authentication metadata.
- Forwarded headers: proxies may append `X-Forwarded-For`, `Forwarded`, `X-Forwarded-Proto`, and routing headers.
- Tracing: `traceparent`, `baggage`, and observability headers.
- Custom headers: applications sending unnecessary large metadata.

If headers exceed the limit, do not immediately raise the limit. First identify which header consumes the space, and check for stale cookies, oversized tokens, or proxies duplicating headers. Raise the limit only when the large data is legitimate and clearly needed.

### 3.4. Distinguishing total header size from individual header size

Limiting total request header size does not impose an independent cap on each individual header field. If you need to control a specific header type, enforce policy at a reverse proxy, WAF, or application logic after parsing. Do not assume the Connector exposes a dedicated attribute for every header.

## 4. Request parameter limits

### 4.1. maxParameterCount

`maxParameterCount` limits the number of request parameters Tomcat parses. Parameters can originate from the query string and form-encoded bodies parsed by the container. This limit prevents requests with tens of thousands or millions of key/value pairs from causing high parsing overhead and memory allocations.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxParameterCount="1000" />
~~~

A value of 1000 is an example. A typical order management app may need far fewer parameters; a bulk data-entry app may need more. Set the limit per your API contract and legitimate payloads.

When parameter count exceeds the limit, excess parameters may be ignored rather than the entire request always being rejected. If the application needs to reject requests with parameter-parsing errors, consider Tomcat's `FailedRequestFilter` per your exact version's docs. Test the concrete behavior and ensure the filter is mapped to the right URLs/dispatchers.

### 4.2. maxPostSize is not a general body limit

`maxPostSize` is often mistaken for the maximum size of every POST body. In Tomcat, this attribute limits the amount of POST data the container parses to convert into request parameters, such as `application/x-www-form-urlencoded` and certain multipart form cases. It does not automatically limit every JSON or binary body read by the application via `ServletInputStream`.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxPostSize="2097152" />
~~~

2,097,152 bytes equals 2 MiB. For an endpoint receiving JSON and calling `request.getInputStream()`, do not rely on `maxPostSize` to cap total JSON body size. Enforce limits at the reverse proxy/gateway and in application logic while reading the stream.

### 4.3. Query string and form parameters

Query parameters are extracted from the request target, whereas form parameters can be parsed from the body when `Content-Type` matches. Calling `getParameter()`, `getParameterMap()`, or similar APIs can trigger container body parsing.

If an application reads the body directly via `getInputStream()` or `getReader()`, note that stream reading and parameter parsing can interact. For a form POST, the container may need to consume the body to populate the parameter map; the application should not parse the form one way and then attempt to re-read the same body as a fresh stream.

## 5. Request body limits

### 5.1. No single Connector limit covers every body type

A body can be JSON, XML, binary, form-urlencoded, or multipart. Tomcat does not use `maxPostSize` as a universal cap across all bodies. Identify which path processes the body:

| Body type | Common handling | Appropriate limiting approach |
|---|---|---|
| `application/json` | App reads `InputStream`/`Reader` or framework parses | Limit at proxy/gateway and while app reads the stream |
| `application/xml` | App or XML library parses | Limit bytes before parsing, cap XML depth/complexity, and disable external entities as needed |
| `application/x-www-form-urlencoded` | Container parses into request parameters | `maxPostSize` and `maxParameterCount` |
| `multipart/form-data` | Servlet multipart parser | `multipart-config`, `maxPartCount`, and related Connector limits |
| Binary upload | App reads stream or dedicated endpoint | Streaming limits at proxy and application |

For large bodies, prefer streaming instead of buffering the entire payload into a byte array or `String`. Enforce byte limits while reading, because `Content-Length` may be absent or unreliable in some situations.

### 5.2. Content-Length and chunked transfer

HTTP/1.1 can send bodies with `Content-Length` or `Transfer-Encoding: chunked`. Do not inspect `Content-Length` alone to decide whether a request is within limits:

- Clients can send bodies with chunked transfer coding, omitting `Content-Length`.
- Proxies can buffer and re-frame bodies between hops.
- Requests can abort mid-stream.
- `Content-Length` does not substitute for counting actual bytes read by the application.

Tomcat handles HTTP framing at the Connector. The application should count actual received bytes while reading the stream and stop when exceeding the contract limit. Reverse proxies must also configure appropriate body limits.

### 5.3. Example limiting a JSON body in the application

Example Servlet reading at most 1 MiB and stopping if exceeded:

~~~java
private static final long MAX_BODY_BYTES = 1024L * 1024L;

long total = 0;
byte[] buffer = new byte[8192];
try (var input = request.getInputStream()) {
    int read;
    while ((read = input.read(buffer)) != -1) {
        total += read;
        if (total > MAX_BODY_BYTES) {
            response.sendError(413, "Request body too large");
            return;
        }
        // Pass the buffer read to a streaming parser/consumer.
    }
}
~~~

This snippet illustrates byte counting; in real code, ensure the parser consumes only the valid portion read, avoids holding the entire body in memory, and handles response/connection state properly if the request is rejected mid-stream. If your framework provides built-in streaming limits, use them rather than making an in-memory copy of the body.

## 6. Multipart upload limits

### 6.1. Multipart and parts

A `multipart/form-data` request can contain multiple parts. Each part has its own headers, such as `Content-Disposition` and `Content-Type`, along with a text field or file payload. An upload request can consume resources due to:

- Large total body size.
- An excessively large single file.
- Too many parts.
- Oversized headers on individual parts.
- Many concurrent upload requests.
- Temp files filling the disk or temp directory.

Therefore, limiting only total body size is insufficient. Control part count, per-part headers, file size, total request size, temporary storage capacity, and concurrency.

### 6.2. multipart-config in web.xml

Servlets support per-Servlet multipart configuration. Example:

~~~xml
<servlet>
    <servlet-name>uploadServlet</servlet-name>
    <servlet-class>com.example.UploadServlet</servlet-class>
    <multipart-config>
        <location>/var/tmp/tomcat-upload</location>
        <max-file-size>10485760</max-file-size>
        <max-request-size>12582912</max-request-size>
        <file-size-threshold>1048576</file-size-threshold>
    </multipart-config>
</servlet>
~~~

Meaning:

| Attribute | Meaning |
|---|---|
| `location` | Directory for storing temporary files when the parser spills to disk |
| `max-file-size` | Maximum size of a single file part |
| `max-request-size` | Maximum total size of the multipart request |
| `file-size-threshold` | Memory threshold before part content is written to the temp location |

The example values correspond to 10 MiB per file, 12 MiB for the entire request, and 1 MiB for the spill threshold. The `location` directory must exist or be creatable per configuration, and the Tomcat service account needs write permissions. Do not place the temp upload directory somewhere publicly servable as web content.

A Servlet can declare multipart config using the `@MultipartConfig` annotation instead of `web.xml`. Do not declare two conflicting configurations without understanding Servlet container precedence rules.

### 6.3. maxPartCount and maxPartHeaderSize

Tomcat provides Connector limits related to multipart:

- `maxPartCount` limits the number of parts in a multipart request.
- `maxPartHeaderSize` limits the header size of each individual part.

Illustrative example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxPartCount="50"
    maxPartHeaderSize="512" />
~~~

Default values and configurability of these attributes depend on the Tomcat version. If clients submit forms with many files or fields, check `maxPartCount` alongside application limits. Do not set unlimited caps just to work around an undiagnosed upload error.

## 7. maxSwallowSize: discarding body bytes after aborting a request

`maxSwallowSize` is one of the most frequently misconfigured attributes. It limits how much of a request body Tomcat will read and discard (swallow) after the application or container decides not to continue processing the request body.

For example, a Servlet starts receiving an upload, detects an invalid file, and returns an error before reading the rest of the body. The client may still be transmitting the remaining body. Tomcat can swallow a bounded amount of data to keep the HTTP/1.1 connection reusable. If the remaining data exceeds `maxSwallowSize`, Tomcat can close the connection instead of reading endlessly.

`maxSwallowSize` **does not limit the body size accepted for processing**. It controls how much data is drained to clean up an aborted request. To cap uploads or JSON bodies, use proxy/gateway limits, `multipart-config`, or streaming checks in the application.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxSwallowSize="2097152" />
~~~

A 2 MiB value is only an example. Setting `-1` allows unlimited swallowing under this attribute; that can force Tomcat to consume huge amounts of client data after a request was already rejected. Only use it after evaluating risks and ensuring other protective layers exist.

If a client receives an error response and the connection closes, check `maxSwallowSize` and remaining body state. That can be connection-cleanup behavior rather than a Servlet bug.

## 8. maxSavePostSize and authentication

`maxSavePostSize` controls how much of a POST body Tomcat retains during certain authentication flows that need to preserve the request until authentication completes, such as FORM authentication or CLIENT-CERT depending on configuration. It is not a general body limit for business endpoints.

If a POST request loses its payload after an authentication step, inspect the authentication type, `maxSavePostSize`, and how the client submits the body. Raising this value increases memory needed for requests awaiting authentication; set it only high enough for real use cases.

## 9. Combined configuration for an HTTP/1.1 Connector

The following example illustrates attributes commonly considered together:

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100"
    maxParameterCount="1000"
    maxPostSize="2097152"
    maxPartCount="50"
    maxPartHeaderSize="512"
    maxSwallowSize="2097152"
    maxSavePostSize="4096"
    connectionTimeout="20000" />
~~~

This is an illustrative configuration, not a universal optimal value set. Verify supported attributes in your exact Tomcat version. Multipart limits such as `maxFileSize` and `maxRequestSize` should still be declared in the Servlet's `multipart-config` or `@MultipartConfig`; `maxPostSize` does not replace them.

| Attribute | Group | Main effect |
|---|---|---|
| `maxHttpRequestHeaderSize` | HTTP request parsing | Limits request line and header data |
| `maxHeaderCount` | HTTP request parsing | Limits number of header fields |
| `maxParameterCount` | Parameter parsing | Limits number of request parameters |
| `maxPostSize` | Form parameter parsing | Limits POST data parsed into parameters |
| `maxPartCount` | Multipart parsing | Limits number of parts |
| `maxPartHeaderSize` | Multipart parsing | Limits header size of each part |
| `maxSwallowSize` | Connection cleanup | Limits body bytes Tomcat swallows when a request is aborted |
| `maxSavePostSize` | Authentication | Limits POST body retained for certain auth flows |
| `connectionTimeout` | Connection/protocol | Timeout during connection read phases per Connector semantics |

Do not copy the example verbatim into production without measuring legitimate requests and concurrency. Settings must reflect API contracts, memory capacity, connection counts, and reverse proxy policies.

## 10. HTTP/2 and header limits

HTTP/2 uses frames and multiplexes multiple streams over one TCP connection. Header fields are encoded with HPACK and may be transmitted as compressed header blocks. Consequently, HTTP/2 header limits also involve uncompressed header size, header/trailer counts, and protocol-implementation-specific caps.

Do not assume HTTP/1.1 attributes like `maxHttpRequestHeaderSize` represent the entire header-protection policy for HTTP/2. Tomcat has separate HTTP/2 settings under the HTTP/2 `UpgradeProtocol`; check exact attribute names and defaults for the deployed version.

When enabling HTTP/2, review:

- Limit on header size after decompression.
- Count of header fields and trailer fields.
- Concurrent stream count and stream execution limits.
- Flow control and buffered data volume.
- Frame limits and read/write timeouts.
- Reverse proxy policies if HTTP/2 terminates at the proxy and the backend uses HTTP/1.1.

A proxy may receive HTTP/2 from clients and forward HTTP/1.1 to Tomcat. In that case, the two hops have different limits; verify settings at both the edge and backend.

## 11. Coordinating limits across reverse proxy and application

A request typically traverses multiple layers:

~~~mermaid
flowchart LR
    C[Client] --> P[WAF / Reverse proxy]
    P --> T[Tomcat Connector]
    T --> A[Servlet / Framework]
    A --> D[Database / Object storage]
~~~

Each layer should enforce suitable limits:

| Layer | Appropriate controls |
|---|---|
| WAF / Reverse proxy | Total request body, request headers, upload timeout, rate limit, and URL length |
| Tomcat Connector | Header parsing, parameter count, multipart parts, and connection cleanup |
| Servlet / Framework | Actual body bytes read, file size, validation, authorization, and streaming |
| Storage | Capacity, quotas, file types, antivirus/scanning, and lifecycle |

Limits should stay consistent so downstream layers do not accept data larger than upstream layers intend. However, some internal requests may have different limits than public APIs; separate routes or Connectors intentionally when needed.

If a reverse proxy returns 413 before forwarding to Tomcat, Tomcat's access log will not contain that request. If the proxy forwards it and Tomcat rejects it during header parsing, Tomcat logs may record a protocol error while the application logs nothing. If the application reads the body and rejects it mid-transfer, inspect both the response and connection-close/swallow behavior.

## 12. Choosing limits by endpoint type

Do not apply a single body limit to every API. For example:

| Endpoint | Design reference limit | Notes |
|---|---|---|
| GET search | Small URL/headers, low parameter count | Avoid passing large lists via query string |
| POST JSON order creation | e.g., 1 MiB | Count bytes while streaming and validate schema |
| POST bulk import | e.g., 10 MiB | Consider batch APIs, pagination, or file upload |
| Single document upload | e.g., 10 MiB/file | Use `multipart-config` and validate file contents |
| Multi-file upload | Total request and part count limits | Guard against many empty parts or oversized headers |
| Binary stream API | Quota- and storage-based limits | Never buffer the entire body on the heap |

Numbers in the table are examples illustrating differences across endpoints, not Tomcat defaults. API contracts must specify units, maximums, error responses, and behavior when clients exceed thresholds.

## 13. Symptoms and diagnosis

| Symptom | Possible cause | What to check |
|---|---|---|
| Request rejected before entering Servlet | Request line/headers exceeded limits or invalid syntax | Check `maxHttpRequestHeaderSize`, `maxHeaderCount`, and Connector logs |
| Long URL cannot invoke API | Request target/query string too large | Check URL length at proxy and Tomcat |
| Large cookies trigger HTTP 400 | `Cookie` header pushes total headers over limit | Measure `Cookie` header, prune stale cookies, and check proxy |
| Some form fields missing | `maxParameterCount` or `maxPostSize` truncated parameter parsing | Check parameter count, POST form size, and `FailedRequestFilter` |
| Large JSON passes despite small `maxPostSize` | Application reads JSON as a body stream | Enforce limits at proxy and streaming logic |
| Multipart upload fails | `maxFileSize`, `maxRequestSize`, `maxPartCount`, or part headers exceeded limits | Check `multipart-config` and Connector |
| Upload rejected and socket closes | Remaining body exceeded `maxSwallowSize` | Check `maxSwallowSize` and client/proxy retries |
| Uploaded files fill the disk | Multipart temp directory lacks quota or cleanup | Check `location`, permissions, disk space, and temp files |
| Proxy returns 413 with no Tomcat log | Proxy rejected request before forwarding | Check edge access/error logs |
| Frequent timeouts on slow uploads | Proxy/Connector timeout or slow client transfer | Compare timeouts and upload speeds across each hop |

### 13.1. Checking header sizes

Use `curl` to observe actual requests:

~~~bash
curl -v https://app.example.com/api/orders
~~~

To test large headers in a test environment, construct a header of known size and send it to a test endpoint. Never send oversized stress requests against production. Compare reverse proxy logs with Tomcat logs to determine which hop rejected the request.

### 13.2. Testing multipart

Example sending one file:

~~~bash
curl -v -F "file=@sample.pdf" https://app.example.com/upload
~~~

Test boundary conditions: below the limit, equal to the limit, and above the limit. Test both single files and multi-part requests with multiple fields/files.

### 13.3. Testing parameter count

In a test environment, send forms or queries with increasing parameter counts to confirm behavior past `maxParameterCount`. Verify whether the app silently misses parameters or a filter returns a clear error. Do not rely on HTTP status alone; verify server-side logs and the parameter map.

## 14. Safety principles when configuring

- Set the smallest limits that satisfy valid API contracts.
- Measure actual request sizes before raising header/body limits.
- Never set `maxSwallowSize` or other limits to unlimited just to fix a single upload issue.
- Cap JSON/binary bodies at the reverse proxy and during application stream reading.
- Use `multipart-config` to cap individual files, total request size, and spill thresholds.
- Cap `maxParameterCount` to guard against requests with excessive parameters.
- Monitor heap, GC, connection count, request duration, disk usage, and temp file counts.
- Protect upload endpoints with authentication, authorization, quotas, and content validation.
- Align limits and timeouts across WAF, proxy, Tomcat, and application.
- Re-verify after upgrading Tomcat because attribute names, defaults, and error handling can change.

## 15. Summary

When controlling request sizes in Tomcat, clarify exactly which data needs limiting:

- **Request line and headers:** use header size and header count limits.
- **Query/form parameters:** use `maxParameterCount` and `maxPostSize` for their intended purpose.
- **Multipart:** use `maxFileSize`, `maxRequestSize`, `maxPartCount`, and `maxPartHeaderSize`.
- **JSON or binary bodies:** enforce limits at the proxy/gateway and while the application reads the stream.
- **Remaining body after aborting a request:** use `maxSwallowSize` to control how much Tomcat drains.
- **Body retained during certain auth flows:** check `maxSavePostSize`.

No single Connector number replaces a system-wide sizing policy. A solid configuration sets explicit limits aligned with API contracts, tested at each layer, and monitored in production.
