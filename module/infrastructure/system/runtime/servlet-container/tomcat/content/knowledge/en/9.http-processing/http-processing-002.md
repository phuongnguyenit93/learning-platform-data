# Header, Body Parsing, and Protocol Limits

An HTTP request entering Tomcat consists of a request line or pseudo-headers, headers describing the request, and a body if present. Tomcat must parse the syntax, determine the boundary between headers and body, enforce protocol limits, and only then pass the request to a Servlet. The application then reads the body, converts data into parameters or multipart parts, and produces a response.

Understanding this structure helps diagnose 400, 413, 414, and 431 errors, upload failures, encoding mismatches, proxy rejections, and security issues such as HTTP request smuggling. Limits must be evaluated across the reverse proxy, Tomcat Connector, and application, because each layer controls a different part of the request.

## 1. Structure of an HTTP Request

In HTTP/1.1, a request typically has three parts:

1. Request line: method, request-target, and HTTP version.
2. Header fields: metadata lines describing the request.
3. Body: payload data sent by the client, if the request carries content.

Example:

```http
POST /orders?source=web HTTP/1.1
Host: shop.example.com
Content-Type: application/json; charset=UTF-8
Accept: application/json
Authorization: Bearer example-token
Content-Length: 42

{"productId":42,"quantity":1,"note":"new"}
```

The request line indicates what action the client wants to perform and which resource is targeted. Headers describe the hostname, body format, expected response format, authentication credentials, and connection characteristics. The body carries business payload data.

A request may have no body, such as a typical GET. Conversely, POST, PUT, and PATCH commonly carry a body, though the protocol does not require every request using those methods to include content.

Tomcat reads bytes from the socket, parses HTTP at the Connector/Coyote layer, and constructs the Servlet API request object. Servlets normally interact with `HttpServletRequest` rather than parsing raw HTTP lines directly.

## 2. Headers: Syntax and Interpretation

A header field has the form:

```text
field-name: field-value
```

Header names are case-insensitive in HTTP. For example, `Content-Type`, `content-type`, and `CONTENT-TYPE` represent the same field name. Values follow rules specific to each header; do not assume all header values are case-insensitive.

Common headers:

| Header | Purpose |
|---|---|
| Host | Identifies the hostname/authority of an HTTP/1.1 request |
| Content-Type | Describes the media format and potentially charset of the body |
| Content-Length | Specifies the body length in bytes |
| Transfer-Encoding | Specifies the transfer coding of the body in HTTP/1.1, e.g., `chunked` |
| Content-Encoding | Describes content encoding/compression, e.g., `gzip` |
| Accept | Response media formats accepted by the client |
| Accept-Encoding | Compression encodings supported by the client for the response |
| Authorization | Authentication credentials sent to the server |
| Cookie | Cookies sent back by the client |
| Connection | Hop-by-hop connection management options in HTTP/1.x |
| Expect | Client expectations, commonly `100-continue` |
| Origin | Origin of the page initiating the request, commonly used in CORS |
| Forwarded, X-Forwarded-* | Proxy-added metadata conveying original client or protocol details |

Not every header is consumed directly by the application. The Connector and container may consume or normalize certain headers before a Servlet reads the request.

### Repeated Headers

Some headers may appear multiple times and be interpreted as a list of values. However, not all headers can be folded with commas. For example, `Set-Cookie` in a response must remain separate header fields; folding them into a comma-separated string can corrupt cookie parsing.

Framing-related headers such as `Content-Length` and `Transfer-Encoding` require special handling. Duplicate or conflicting values can cause a proxy and backend to disagree on body boundaries. Do not manually merge or rewrite framing headers inside a Filter without a thorough understanding of HTTP rules.

## 3. How HTTP/1.1 and HTTP/2 Represent Headers Differently

HTTP/1.1 sends the request line and headers as plain text. HTTP/2 uses binary frames and a set of pseudo-headers to convey equivalent metadata.

Example HTTP/2 pseudo-headers:

```text
:method: POST
:scheme: https
:authority: shop.example.com
:path: /orders?source=web
content-type: application/json
```

Pseudo-headers begin with a colon and must precede regular header fields. `:method`, `:scheme`, `:authority`, and `:path` correspond to the HTTP/1.1 method, scheme, authority/host, and request-target.

Key differences:

- HTTP/2 does not use a text-based request line.
- HTTP/2 does not use `Transfer-Encoding: chunked`; bodies are transmitted in DATA frames.
- HTTP/2 multiplexes multiple streams over a single connection.
- Headers are compressed with HPACK; do not inspect HTTP/2 as line-oriented text.
- Header names in HTTP/2 must be lowercase.
- Hop-by-hop HTTP/1.x headers such as `Connection` are not used the same way in HTTP/2.

Tomcat can serve HTTP/1.1 and HTTP/2 depending on the Connector, TLS/ALPN, and version configuration. If a reverse proxy receives HTTP/2 and forwards HTTP/1.1 to Tomcat, the proxy translates the request representation. When troubleshooting, verify the protocol used on both the client-to-proxy and proxy-to-Tomcat hops.

## 4. Body and Common Data Types

The body is the content following the header separator. `Content-Type` indicates how to interpret the body; this is distinct from `Content-Encoding`.

| Content-Type | Common usage | Example |
|---|---|---|
| application/json | JSON APIs | JSON object or array |
| application/x-www-form-urlencoded | Simple HTML forms | `name=Lan&role=admin` |
| multipart/form-data | File uploads and multi-field forms | Files with metadata |
| text/plain | Plain text | Text content |
| application/xml | XML data | XML document |
| application/octet-stream | Binary data | Files or blobs |

`Content-Encoding` describes how the body was encoded or compressed in transit, such as `gzip`. The `charset` parameter in `Content-Type` describes character decoding for text formats that support charsets. Body length is always measured in bytes, not character counts.

For example, a single Unicode character can occupy multiple bytes in UTF-8. Therefore, never calculate `Content-Length` from a Java `String`'s character count without first encoding the string into bytes using the actual charset.

### Reading the Body in a Servlet

The Servlet API provides two ways to read body content:

- `request.getInputStream()` to read raw bytes, suitable for JSON, files, or binary data.
- `request.getReader()` to read character content according to the character encoding.

Do not mix both approaches arbitrarily for the same request. When an application reads the body, choose one reading method and apply it consistently. For URL-encoded forms, calling `getParameter()` can trigger the container to parse the body into parameters; a Filter that reads the body beforehand can leave the content unavailable downstream unless an appropriate caching/wrapping mechanism is used.

Example reading JSON as bytes:

```java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    String contentType = request.getContentType();
    String mediaType = contentType == null
            ? ""
            : contentType.split(";", 2)[0].trim();
    if (!"application/json".equalsIgnoreCase(mediaType)) {
        response.sendError(HttpServletResponse.SC_UNSUPPORTED_MEDIA_TYPE);
        return;
    }

    byte[] body = request.getInputStream().readAllBytes();
    String json = new String(body, StandardCharsets.UTF_8);

    // Parse JSON using the application's library.
}
```

This snippet illustrates the reading approach; in production, enforce a byte limit before buffering an entire body in memory. For large requests, stream the input and enforce size limits at both the proxy and the application.

### Reading the Body as Characters

If using `getReader()`, set the encoding before reading:

```java
request.setCharacterEncoding("UTF-8");

try (BufferedReader reader = request.getReader()) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process each line.
    }
}
```

If the body has already been read or parameters fetched before setting the encoding, changing the encoding afterward may have no effect. Query strings and form bodies can follow different encoding rules; Connector URI encoding and request body encoding must be verified separately.

## 5. Content-Length, Chunked Transfer, and Body Boundaries

In HTTP/1.1, the server must know exactly where the body ends. Two common mechanisms are `Content-Length` and `Transfer-Encoding: chunked`.

### Content-Length

Example:

```http
POST /upload HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

HELLO
```

The value `5` is the body size in bytes. If a client declares a length larger than the bytes actually sent, the server may wait for remaining data until a timeout or connection close. If it declares a smaller length, remaining bytes may be interpreted as part of the next request on a persistent connection or trigger a protocol error.

### Transfer-Encoding: chunked

Chunked encoding transmits the body in multiple chunks. Each chunk starts with its size in hexadecimal, followed by CRLF, the chunk payload, and CRLF. A zero-sized chunk marks the end of the body; optional trailer fields may follow.

Example:

```http
POST /stream HTTP/1.1
Host: api.example.com
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

The decoded body is `Wikipedia`. Servlet applications normally read content already decoded by the Connector; the application does not parse chunk framing itself.

Do not send `Content-Length` and `Transfer-Encoding` together in conflicting ways. Differences in how proxies and backends prioritize these two headers are a common cause of HTTP request smuggling. Proxies should normalize framing and strip invalid headers before forwarding; Tomcat and proxies must be kept patched and configured consistently.

### HTTP/2 Does Not Use Chunked

HTTP/2 determines stream length and termination through protocol framing. `Transfer-Encoding: chunked` is not an HTTP/2 body mechanism. When a proxy translates HTTP/2 to HTTP/1.1, the proxy must generate valid HTTP/1.1 framing for the backend.

## 6. Headers and Size Limits in Tomcat

Oversized headers consume memory, increase parsing cost, and open denial-of-service vectors. Tomcat Connectors expose attributes to limit header size and header count. Attribute names and defaults can vary across Tomcat versions; consult the documentation for your exact running version.

Common limits to review:

| Attribute | Purpose |
|---|---|
| maxHttpRequestHeaderSize | Limits request header size, typically including the request line as counted by the parser |
| maxHttpResponseHeaderSize | Limits response header size |
| maxHeaderCount | Limits the number of accepted header fields |
| maxTrailerSize | Limits trailer field size where supported by protocol/Connector |
| maxParameterCount | Limits the number of parsed request parameters |
| maxCookieCount | Limits the number of cookies where supported by version |

In some older versions or documentation, `maxHttpHeaderSize` appears as a combined header limit. Do not copy configuration from another version without verifying whether the attribute is still supported and how it interacts with separate request/response limits.

Illustrative header limit configuration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="16384"
    maxHeaderCount="100" />
```

These values are illustrative only, not default recommendations. Raising limits to accommodate large cookies or headers increases per-connection memory requirements and can mask header design issues. Identify which header is unusually large before raising limits.

### When Headers Exceed Limits

Depending on the Tomcat version, protocol, and the layer rejecting the request, the client may receive 400 or 431, or the connection may close before a complete HTTP response is sent. If a reverse proxy has a lower limit than Tomcat, the request will be rejected by the proxy before reaching the backend. Inspect logs at both tiers to identify where rejection occurred.

## 7. Body, Parameter, and Multipart Limits

A common misconception is treating `maxPostSize` as a total body size limit. In Tomcat, this attribute controls the amount of POST data the container parses into request parameters in applicable scenarios. It is not a general limit for all JSON, binary, or upload bodies.

Related attributes and mechanisms:

| Attribute / mechanism | Scope |
|---|---|
| maxPostSize | Limits POST data parsed into parameters by the container |
| maxParameterCount | Limits the number of request parameters |
| maxPartCount | Limits the number of multipart parts in supported versions |
| maxPartHeaderSize | Limits per-part header size in supported versions |
| maxSwallowSize | Bytes Tomcat will read and discard when a request is aborted or rejected while body data remains |
| maxSavePostSize | POST data temporarily buffered during authentication mechanisms such as `FORM` or `CLIENT-CERT` |
| maxRequestSize in MultipartConfig | Limits total multipart request size per Servlet configuration |
| maxFileSize in MultipartConfig | Limits the size of a single multipart file |

Example Servlet upload configuration:

```java
@WebServlet("/documents")
@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 10 * 1024 * 1024,
    maxRequestSize = 12 * 1024 * 1024
)
public class DocumentServlet extends HttpServlet {

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException, ServletException {

        Part file = request.getPart("document");
        // Validate file type, filename, and store in a safe storage location.
    }
}
```

These are Servlet API limits for multipart requests. You still need body limits at the reverse proxy and must check related Connector limits. `maxRequestSize` applies to the entire multipart request, including multipart overhead, so it should not be set equal to the maximum file size without accounting for metadata.

### maxSwallowSize Is Not Max Upload Size

When an application rejects a request or a client cancels an upload, Tomcat may need to read and discard the remaining body to reuse a keep-alive connection. `maxSwallowSize` limits how much data is swallowed in that situation. It does not configure the maximum upload size accepted by the application.

If set too low, clients may see the connection closed when the server rejects an upload before finishing reading the body. If set to unlimited, a client could force the server to consume bandwidth and resources swallowing huge bodies. Weigh keep-alive behavior, proxy upload limits, and connection-closing policies.

## 8. Configuring Connector Limits by Purpose

Illustrative configuration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="16384"
    maxHeaderCount="100"
    maxParameterCount="2000"
    maxPostSize="2097152"
    maxSwallowSize="2097152"
    connectionTimeout="20000" />
```

These attributes can differ across Tomcat branches. Before applying:

1. Verify the attribute exists in documentation for your exact version.
2. Identify which limits belong to the Connector, Servlet multipart, and reverse proxy.
3. Choose values based on real valid payloads and server resources.
4. Test both valid requests near the limit and requests exceeding the limit.
5. Observe logs, status codes, memory, connection counts, and keep-alive behavior.

Do not raise every limit at once. If an application needs to accept 20 MB JSON payloads, configure explicit body limits at the proxy and application; raising `maxPostSize` may have no effect because JSON is not parsed into form parameters by the container.

## 9. Parameters, Query String, and Encoding

Servlets can receive data from query strings and form parameters via `getParameter()`, `getParameterMap()`, or related methods. These sources may be parsed by the container under different rules.

Example:

```http
POST /search?page=2 HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded
Content-Length: 33

keyword=%C3%A1o+s%C6%A1+mi&sort=1
```

Determine the encoding used for both the query string and the body. In Tomcat, Connector `URIEncoding` affects how URIs/query strings are decoded; `request.setCharacterEncoding()` affects character body reading and form parsing depending on when it is called. Exact defaults and behavior must be verified per version.

Key practices:

- Set request character encoding before calling `getReader()` or parsing parameters from the body.
- Do not URL-decode multiple times; double decoding can corrupt paths and introduce access control flaws.
- Limit parameter counts to block requests carrying tens of thousands of fields.
- Check duplicate parameter names; do not assume all frameworks pick the first or last value identically.
- Never use client-supplied parameters directly as file paths, class names, or SQL fragments without validation.
- Query strings often appear in access logs; avoid placing secrets or sensitive data in URLs.

## 10. Response Headers and Body

Applications generate responses via `HttpServletResponse`. Before a response is committed, the Servlet can set the status, headers, content type, and encoding. Once buffers flush or the response completes, headers already sent cannot normally be modified.

Example:

```java
response.setStatus(HttpServletResponse.SC_CREATED);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.getWriter().write("{\"id\":42,\"status\":\"created\"}");
```

`Content-Type` describes the response body. `Content-Length` can be determined by the container or set by the application when the byte count is known beforehand; for streaming responses or HTTP/1.1, the container may use chunked transfer coding. Applications should not manually set `Transfer-Encoding` or hop-by-hop headers managed by the container/protocol handler.

Response header limits such as `maxHttpResponseHeaderSize` protect the Connector from oversized response headers. For example, a response emitting thousands of `Set-Cookie` headers or a very long header value can exceed the limit. Inspect cookie sizes, cache metadata, security headers, and proxy-added headers.

Large response bodies require streaming or appropriate file-download mechanisms. Application memory limits, proxy timeouts, and client read speeds can matter more than header limits.

## 11. HTTP Request Smuggling and Malformed Headers

HTTP request smuggling occurs when two components along the request path disagree on request boundaries. The classic case involves `Content-Length` and `Transfer-Encoding`: a proxy may determine body end differently than the backend, causing leftover bytes to be parsed as the next request.

Situations requiring attention:

- A request carrying both `Content-Length` and `Transfer-Encoding`.
- Multiple `Content-Length` headers with conflicting values.
- Syntactically invalid headers or unusual whitespace.
- Proxy normalizing headers differently than Tomcat.
- HTTP/2 translated to HTTP/1.1 without proper framing/header normalization.
- Keep-alive connection reused after an incomplete body read.

Mitigations:

1. Keep Tomcat, reverse proxies, and HTTP libraries on supported, security-patched versions.
2. Use a proxy layer that normalizes request framing before forwarding.
3. Reject requests with conflicting framing or invalid headers per protocol policy.
4. Do not write custom Filters that heuristically patch `Content-Length`/`Transfer-Encoding`.
5. Align header and body size limits between proxy and backend.
6. Test malformed requests in staging, never send attack payloads against production.
7. Monitor parser logs and spikes in 400 errors or connection resets.

Never treat increasing header sizes or allowing malformed characters as a fix for failing requests. Relaxed parser options widen the attack surface and introduce discrepancies across tiers.

## 12. Timeouts and Limits During Body Upload

Headers may arrive quickly while the body is transmitted very slowly. During that time, the request continues holding a connection and resources.

Typical control layers include:

- `connectionTimeout`: wait time during initial request/connection reading stages in the Connector.
- `connectionUploadTimeout`: timeout for reading upload data when upload timeout is enabled per Connector configuration.
- `disableUploadTimeout`: controls whether a separate upload timeout is used as supported by the Connector.
- Timeouts at the reverse proxy/load balancer.
- Body size limits at the proxy and application.
- Rate limits or minimum upload speed thresholds at the edge layer.

Attribute names and interactions must be verified against your Tomcat version. Too short a timeout can break valid uploads on slow networks; too long a timeout lets clients tie up connections and resources.

When designing uploads, define maximum size, maximum duration, concurrent upload limits, temporary disk capacity, and cancellation policies together. Do not restrict only byte size while ignoring transfer time and concurrency.

## 13. Troubleshooting by Status Code and Symptom

| Symptom | Possible cause | What to check |
|---|---|---|
| 400 Bad Request | Malformed request line/headers, invalid framing, or parser rejection | Tomcat Connector logs, proxy logs, raw request in staging |
| 413 Content Too Large | Body exceeds proxy, multipart, or application limit | Compare limits across tiers and actual byte size |
| 414 URI Too Long | Request-target or query string is too long | Shorten query, move payload to body, check request line limit |
| 431 Request Header Fields Too Large | Total headers or a single field is too large | Cookies, `Authorization`, forwarded headers, request header size |
| 415 Unsupported Media Type | `Content-Type` not supported by endpoint | Check client and API contract |
| 408 or timeout | Client sends headers/body too slowly or tier timeouts are misaligned | Connector timeout, proxy timeout, network, and upload rate |
| Empty or truncated body | Wrong framing, stream read multiple times, body already parsed, or client disconnect | `Content-Length`, `Transfer-Encoding`, Filter, and Servlet code |
| Missing parameters | `maxParameterCount`, encoding, `Content-Type`, or body parsing | Query/form source, encoding, parameter limits |
| Upload rejected | Multipart config, `maxFileSize`, `maxRequestSize`, or proxy limit | Check total body and per-part sizes |
| Error writing response headers | Response headers too large or response already committed | `Set-Cookie`, custom headers, response buffer, and write order |

Observed status codes may be generated by a reverse proxy before the request ever reaches Tomcat. Correlate proxy access logs, Tomcat access logs, and application logs using timestamps or correlation IDs.

## 14. Practical Request Inspection Workflow

When an API fails with header/body errors, collect the following:

1. HTTP version on client-to-proxy and proxy-to-Tomcat legs.
2. Method, request-target, `Host`, or `:authority`.
3. Header field names and sizes per field; redact sensitive values.
4. `Content-Type`, `Content-Encoding`, and body framing mechanism.
5. `Content-Length` in bytes or stream details when using chunked/HTTP/2.
6. Actual body size and multipart part count if applicable.
7. Configured limits at the proxy, Connector, and Servlet.
8. Status code, processing duration, and which component generated the response.
9. Parser/Connector logs, access logs, and application logs.
10. Whether the request was retried, redirected, or protocol-converted through a proxy.

Never record `Authorization`, `Cookie`, session IDs, passwords, or personal data in debug reports. If reproducing a request, use sanitized synthetic data in staging.

You can use `curl` to verify valid headers and bodies:

```bash
curl -v \
  -H "Content-Type: application/json" \
  --data-binary '{"productId":42,"quantity":1}' \
  http://localhost:8080/orders
```

Inspect response headers:

```bash
curl -sS -D - -o /dev/null http://localhost:8080/health
```

When testing limits, increment header or body size gradually in a test environment and record exactly which tier rejects it. Never increase production limits before identifying the root cause.

## 15. Pre-Production HTTP Limits Checklist

- [ ] Identify HTTP versions on client, proxy, and Tomcat hops.
- [ ] Cap request header size and header field count.
- [ ] Size response headers appropriately for cookies and security headers.
- [ ] Bound parameter counts and container-parsed form data.
- [ ] Set multipart limits for total request, individual files, and part count.
- [ ] Enforce general body limits at the reverse proxy and application layer.
- [ ] Understand `maxPostSize` and `maxSwallowSize`; do not treat them as general upload limits.
- [ ] Configure explicit encoding for URIs and request bodies.
- [ ] Verify duplicate header and `Content-Length`/`Transfer-Encoding` handling.
- [ ] Align timeouts across client, proxy, Connector, and dependencies.
- [ ] Test HTTP/2 behavior and HTTP/2-to-HTTP/1.1 translation if applicable.
- [ ] Test valid requests near limits and requests exceeding limits.
- [ ] Monitor 400/413/414/431 errors, log volume, heap, and connection counts.
- [ ] Do not log tokens, cookies, or sensitive data.

Tomcat must accurately establish the boundary between headers and body before a request reaches a Servlet. Header size, header count, parameter count, multipart limits, body limits, and timeouts each protect distinct resources. When configured consistently across the reverse proxy, Connector, and application—and tested for framing and encoding—the system can handle valid large requests while safely rejecting malformed or oversized ones.
