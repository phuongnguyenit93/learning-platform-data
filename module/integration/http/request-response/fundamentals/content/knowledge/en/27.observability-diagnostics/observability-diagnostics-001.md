# Recording HTTP Method, Path, Status, Size, and Processing Duration

A customer reports: "The invoice download API takes 12 seconds and occasionally returns errors." The dashboard shows HTTP status `200` and controller processing time of only `80 ms`. Is the customer mistaken? Not necessarily: a proxy could be waiting on upstream, the client could be downloading a large file over a slow network, the response could be truncated after `200` headers were sent, or the controller metric simply does not measure the full HTTP journey.

To diagnose accurately, every request–response needs **an observation record with clear semantics**: HTTP method, handled path or route, final observed status, byte sizes at a well-defined measurement point, and the duration measured between explicit start and end boundaries. This record is commonly called an *HTTP access log* or *request summary event*. It complements metrics and distributed tracing rather than replacing them.

This lesson belongs to the **Observability and Diagnostics** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, which aims to explain the HTTP request–response journey via URLs, methods, status codes, headers, bodies, protocol versions, and connections, while analyzing caching, redirects, content negotiation, and transport errors. The focus here is not just "logging five values," but **defining, collecting, protecting, and interpreting those five signal groups to explain real client–server behavior**.

After this lesson, you will be able to:

- Design a structured HTTP record for **method, route/path, status, byte counts, and duration**.
- Distinguish **raw URL**, **path**, **query string**, **route template**, and **upstream path**; avoid leaking sensitive data or exploding metric cardinality.
- Distinguish **sent status**, **application-intended status**, **informational `1xx`**, proxy-level states, and transport errors without a final status.
- Understand why `Content-Length` does not always equal actual bytes received/sent, especially with streaming, compression, `206`, or dropped connections.
- Measure per-segment latency, and read p50/p95/p99, request rate, and error rate without conflating different measurements.
- Use proxy access logs, Spring MVC request logs, Micrometer, and OpenTelemetry in their proper per-layer roles.
- Apply correlation IDs, trace/span IDs, sampling, redaction, and cardinality limits.
- Build an investigation matrix and test cases for `200`/`206`/`304`/`404`/`500`, timeouts, redirects, cache hits, and client disconnects.

## 1. Why Must the Meaning of an HTTP Record Be Standardized?

Consider the following log line:

```text
GET /v1/files/f-42/download 200 1048576 12000
```

It appears to provide all five values, yet leaves essential questions unanswered:

- Is `GET` the method the client sent to the gateway, or the method the proxy used when calling the origin?
- Is `/v1/files/f-42/download` the original path or a rewritten path?
- Is `200` the status the client actually received, or merely the status the controller **intended** to return?
- Is `1048576` request bytes, response bytes, original file size, decompressed payload, or total wire bytes?
- Is `12000` **microseconds**, **milliseconds**, or another unit? Measured from when to when?
- Is this the record of **one request**, or does it aggregate multiple retries/hops?
- Did the client receive the entire body, or disconnect midway after the server flushed headers?

Without a defined schema and measurement point, dashboards can display syntactically valid numbers with wrong meanings.

### 1.1. Minimal Definition of a Request Summary

| Group | Example system-defined field | Definition that must be published |
|---|---|---|
| Method | `http.method` | Method of the request **received by this hop**. |
| Route | `http.route` | Matched **route template**, e.g. `/v1/files/{id}`; may be undefined. |
| Path | `url.path` | Actual handled/redacted request path; may contain sensitive IDs. |
| Status | `http.response.status_code` | Final HTTP response status **observed** at the measurement hop, if any. |
| Request bytes | `http.request.body.bytes_received` | Actual request content bytes received at the **stated measurement point**. |
| Response bytes | `http.response.body.bytes_sent` | Actual response content bytes sent from the **stated measurement point**. |
| Duration | `http.server.duration_ms` | Elapsed interval from a **defined start milestone to a defined end milestone**. |
| Correlation | `trace_id`, `request_id` | Used to join related events; not a substitute signal for status. |

Names like `http.request.body.bytes_received` in the table are **internal schema examples**, not a claim that all are official OpenTelemetry attributes. When using OpenTelemetry semantic conventions, follow the **exact schema version** and attribute names supported by your instrumentation.

### 1.2. Logs, Metrics, and Traces Answer Different Questions

| Form | Where is it strongest? | What to watch out for |
|---|---|---|
| **Structured access log** | Investigating individual requests, viewing multiple fields together. | High volume, sensitive data; requires retention and search controls. |
| **Metrics** | Request rate, latency distributions, error rates, byte throughput over time. | Never attach raw URLs/user IDs as labels, which causes cardinality explosion. |
| **Distributed tracing** | Linking gateway → service → database → object storage. | Traces may be sampled; does not replace complete metric counts. |
| **Application events** | Business states like upload accepted/committed. | Cannot infer full HTTP body delivery from a business event alone. |

A well-operated system combines all three: **metrics detect**, **traces locate**, **logs explain**. Do not cram entire bodies and headers into logs just to "have all the data."

### 1.3. One Request Can Produce Multiple Records Across Hops

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / CDN
    participant A as Java API
    participant D as Database / Storage
    C->>G: GET /v1/files/42
    G->>A: GET /internal/files/42
    A->>D: Read metadata/content
    D-->>A: Object data
    A-->>G: HTTP 200 + body
    G-->>C: HTTP 200 + body
    Note over G: gateway access log
    Note over A: HTTP server log + app spans
```

The gateway and API can record **the same logical transaction** as two different requests from their respective vantage points; proxy retries can also generate **multiple requests to the origin** for a single client request. Thus gateway and origin counts **do not have to match**.

## 2. Recording the HTTP Method Accurately

The method is part of request semantics, not just a decorative string. `GET` typically retrieves a representation; `HEAD` retrieves metadata without sending response content; `POST` may trigger an action; `PUT`/`PATCH` mutate state per the API; `DELETE` requests deletion. The same path with different methods can map to different handlers, quotas, and SLOs.

### 2.1. Record the Method Actually Received by the Observing Hop

For example, the gateway receives:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"A-10","quantity":1}
```

The gateway should record `method=POST`. If the request gets redirected and the client issues a new request to another URL, **the subsequent record** may carry a different method depending on the redirect status and user-agent behavior. Never mutate the first request's method just because a follow-up request was created.

### 2.2. Methods Are Case-Sensitive

HTTP methods are **case-sensitive** tokens under RFC 9110; standard methods are uppercase. Never silently normalize arbitrary unknown methods to `GET` or treat a `get` request as guaranteed equivalent to `GET`.

### 2.3. Avoid Confusing the Wire Method with an "Overridden" Method

Some web applications use conventions such as `X-HTTP-Method-Override` or form fields to simulate `PUT`/`DELETE`. If a system supports this, separate them:

```json
{
  "wire_method": "POST",
  "application_effective_method": "DELETE",
  "route": "/v1/items/{id}"
}
```

Do not merge both meanings into a single ambiguous field. If the system has no override mechanism, do not assume one exists.

### 2.4. `HEAD` and `GET` Do Not Have Identical Body Bytes

`HEAD /files/report.pdf` can return `Content-Length: 1048576` describing the content size of a corresponding GET, yet a **HEAD response has no message content**. If the access log records 1 MiB of "bytes sent" for HEAD simply by reading `Content-Length`, egress metrics are wrong.

### 2.5. Do Not Attach Unbounded Methods to Metrics

For standard methods, the method label has a small value set. For requests sending unknown/custom method strings, instrumentation should enforce a cardinality-bounding policy (such as `_OTHER` or an allowlist) rather than creating unbounded time series from client-controlled tokens. In logs, validated/escaped methods can still be stored within appropriate security boundaries.

## 3. Paths: Raw URL, Path, Query, and Route Template

An HTTP target has multiple representations and may be transformed by proxies and servers. For a typical request:

```http
GET /v1/users/573/orders?limit=20&token=SECRET HTTP/1.1
Host: api.example.test

```

We must distinguish:

| Value | Example | What should it be used for? |
|---|---|---|
| Scheme | `https` | Distinguishing transport/origin when needed; requires trusted proxy boundaries. |
| Host/authority | `api.example.test` | Identifying virtual host; check trust if using forwarded headers. |
| **Path** | `/v1/users/573/orders` | Tracing a specific request; may contain IDs/PII. |
| **Query string** | `limit=20&token=SECRET` | May contain secrets; **do not log verbatim by default**. |
| **Route template** | `/v1/users/{userId}/orders` | Grouping metrics, SLOs, and logs with low sensitivity and low cardinality. |
| Rewritten upstream path | `/internal/orders/user/573` | Valid only at the hop after rewriting; not the original target. |

### 3.1. Prefer Route Templates for Metrics

If clients request:

```text
/v1/users/1/orders
/v1/users/2/orders
/v1/users/99881/orders
```

and the metric label uses the raw path, every user ID creates a separate time series. Large systems will lose control of cardinality. Instead:

```text
http_route="/v1/users/{userId}/orders"
```

This lets one route aggregate request rate, p95 latency, 4xx/5xx, and bytes without exposing individual user IDs.

### 3.2. What If No Route Template Matches?

A 404 request may match no route at all; a request blocked by WAF/ingress never even reaches Spring MVC. Do not guess a route by replacing digits with `{id}` or fall back to raw URLs in metrics.

Depending on the schema, you can **leave route unset**, use a bounded label like `unmatched`, or use the gateway-applied route name. In **protected security access logs**, a sanitized path may be kept if needed for investigation and risk-assessed.

### 3.3. Know Where the Path Was Decoded/Normalized

These values differ:

```text
/files/a%2Fb
/files/a/b
/files//a
/files/../admin
```

Proxies, servlet containers, and routers may apply different decoding, canonicalization, and normalization rules. **Do not assume all of these strings represent the same route**, and never make authorization decisions from a logged path instead of actual route/access checks.

If the system logs paths for security investigation, clearly specify whether the field is the **raw request target**, **normalized URI path**, or **route pattern**. Never keep a field named `path` whose meaning varies across teams.

### 3.4. Query Strings, Signed URLs, and Sensitive Data

Query parameters can contain:

- OAuth codes, or token/session identifiers in legacy flows;
- Signed URLs or access signatures;
- Emails, phone numbers, filenames, or account numbers;
- Search text, addresses, or health information;
- Business filters revealing internal data.

Therefore **logging raw `?query` by default is risky**. Prefer route templates, or allowlist non-sensitive parameter **names** if truly required, without dumping all values. Never log `Authorization`, `Cookie`, `Set-Cookie`, or request bodies just to solve method–path–status logging.

### 3.5. Redirects Create Multiple Paths and Can Change Methods

For example, a client sends GET:

```text
GET /downloads/latest   → 302 Location: /downloads/v8
GET /downloads/v8       → 200 full content
```

These are **two HTTP requests** with two distinct status records. If a metric counts 302 under "successful downloads," document that definition explicitly; to measure user experience *from clicking download to receiving all bytes*, use an end-to-end or client-side measurement, not just the first redirect request's latency.

## 4. HTTP Status: Which Status to Log and From Which Hop?

A status code is an **HTTP response** signal, not a comprehensive business verdict. `200` means the request succeeded in HTTP semantics when the response was generated, not necessarily that the client received the full body or that a file passed checksum validation. `404` could originate from a router, API, or CDN. The same error can become a different status at the gateway.

### 4.1. Log the Final Status, Not `100 Continue` as the Outcome

An upload might receive:

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Content-Type: application/json

{"id":"f-42"}
```

`100 Continue` is an **informational response**, whereas `201 Created` is the **final response status**. In an HTTP access summary, the primary status should reflect **`201`**, while informational `100` events can be tracked separately if needed.

### 4.2. Group Statuses While Keeping the Exact Code

| Group | Examples | Observational meaning |
|---|---|---|
| `1xx` | `100 Continue`, `103 Early Hints` | Informational; not a normal final outcome. |
| `2xx` | `200`, `201`, `204`, `206` | HTTP success; still verify business outcome and transfer completeness. |
| `3xx` | `301`, `302`, `304`, `307`, `308` | Redirect or cache validation; `304` carries no response content. |
| `4xx` | `400`, `401`, `403`, `404`, `408`, `413`, `416`, `429` | Client request or precondition/policy; not all are user errors. |
| `5xx` | `500`, `502`, `503`, `504` | Server/gateway unable to fulfill; correlate emitting hop and timing. |

In practice you must **analyze by individual status**: `404` from crawler scans differs from `429` quota limits, `416` out-of-bounds Range, or `401` expired tokens.

### 4.3. Application-Intended Status and Observed Status Can Differ

Scenarios:

1. Controller returns `200`, but gateway times out and the client receives `504`.
2. Origin returns `500`, gateway replaces it with a custom error page per policy.
3. Application sends `200` headers, then body streaming aborts due to an I/O error; status **cannot be changed to `500`** in the already-committed response.
4. Client cancels before a response; access logs may record a **proxy-specific code** (such as nginx `499`), which is not a standardized HTTP status.
5. TLS handshake fails before any HTTP request: **there is no final HTTP status** to log.

Hence you should include **`observer=ingress|origin|client`** or equivalent. Never combine statuses across hops without attributing their source.

### 4.4. When There Is No Final Status: Use a Separate Outcome Field

A log might record:

```json
{
  "method": "GET",
  "http_route": "/v1/files/{id}",
  "response_status": null,
  "transport_outcome": "connection_reset_before_headers",
  "observer": "client"
}
```

`null` and `transport_outcome` are **application schema**, not new HTTP status codes. Do not invent `status=0` or `500` and fold it into the HTTP `500` error rate unless your system defines an explicit non-protocol label separate from HTTP status.

### 4.5. Same Request, Different Status Upstream

```text
Client → Gateway: GET /v1/reports
Gateway → Origin: GET /internal/reports
Origin → Gateway: 200 after 3 seconds
Gateway → Client: 504 after 2-second deadline
```

Depending on implementation and timeout configuration, the gateway may stop waiting before the origin finishes. **A gateway `504` log and an origin `200` log do not contradict each other**: they measure two different responses at two hops with different deadlines. Use correlation/trace IDs and timestamps to connect the context.

## 5. Which "Size": Declared Header or Actual Bytes?

A single request–response can involve many sizes: request line + headers, request body, decoded request body, response headers, response body, full representation, network framing, and bytes actually written by the application. **A single `size` field cannot represent all of them.**

### 5.1. Define Distinct Size Measurements

| Illustrative field | Byte scope and measurement point | What to avoid |
|---|---|---|
| `request_content_length_declared` | Request `Content-Length` value, if valid and present. | Do not call this "actual bytes received." |
| `request_body_bytes_received` | Request content bytes actually received/de-framed at the measuring hop. | Do not add request headers implicitly. |
| `request_total_bytes_received` | If supported by instrumentation: request line/headers/body at a defined boundary. | Do not equate with decoded body. |
| `request_body_bytes_decoded` | Bytes after application content decoding, if applicable. | Do not treat as wire bytes when gzipped. |
| `response_content_length_declared` | Response `Content-Length`, if present and meaningful. | Do not use as actual egress. |
| `response_body_bytes_sent` | Content bytes measured as sent at proxy/server. | Do not assume the client saved them all. |
| `response_total_bytes_sent` | Response bytes including whichever components the implementation measures. | Do not compare directly with app body bytes. |
| `representation_total_bytes` | Total bytes of the selected representation when known. | For `206`, do not confuse with this response's partial body length. |
| `client_file_bytes_written` | Bytes successfully written to file by the client application. | Do not equate with bytes the server intended to send. |

The names in the table are a **suggested schema**. For consistent reporting, every size measurement must use **bytes** and state a **clear measurement point**: edge, origin, or client; pre- or post-decompression; pre- or post-HTTP framing; actually received, actually sent, or merely declared.

### 5.2. `Content-Length` Is Not a Transfer Completion Counter

For example, the server sends:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576

[server intends to send 1 MiB, but the connection drops after 262144 bytes]
```

`Content-Length: 1048576` is the **declared content length** of the complete response. If the connection drops, the client may receive only **262,144 bytes**. An access log that merely records `response_content_length_declared=1048576` does not prove the transfer completed.

Therefore, diagnosing a truncated download requires:

- **Expected length** from `Content-Length`/`Content-Range` if present.
- **Actual bytes written/received** from an observer able to measure them.
- **Outcome** indicating stream completion, client cancellation, or transport reset.
- **Integrity** or file checksum when required by contract.

### 5.3. `HEAD` and `304`: Metadata Does Not Mean a Body Was Sent

`HEAD` may return `Content-Length` indicating the size of the corresponding GET content, yet a `HEAD` response **has no content**. `304 Not Modified` likewise **carries no message content**, though it may include metadata for the cached representation under HTTP conditions.

If a dashboard calculates response egress from `Content-Length` instead of actual byte counts, HEAD/304 requests can inflate reported downloads by GiB.

### 5.4. `206 Partial Content`: Slice Length Differs from Total Representation

Example:

```http
GET /files/archive.zip HTTP/1.1
Host: api.example.test
Range: bytes=400-999

```

Response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/zip
Content-Range: bytes 400-999/1000
Content-Length: 600

[exactly 600 bytes of the selected representation]
```

| Parameter | Value | Semantics |
|---|---|---|
| `Content-Range` total | 1,000 bytes | Total length of the **selected representation**. |
| `Content-Range` interval | 400–999 | Exact selected byte range. |
| `Content-Length` | 600 bytes | Length of **this response's content**. |
| `response_body_bytes_sent` | May be 600 if fully sent | Bytes recorded as sent by the measuring hop. |

If a `206` response returns multiple ranges using `multipart/byteranges`, the **response body also includes MIME boundaries and part headers**; body length is not simply the sum of the payload slices.

### 5.5. `416`: Resource Total Differs from Error Body

A response might be:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`1000` describes the length of the selected representation, while `0` describes the error response's content. If an egress or request-size metric takes `Content-Range` total as bytes sent, the dashboard is wrong.

### 5.6. Compression Creates Multiple Valid Sizes

Suppose the server has an identity representation of **100 KiB**, compressed to a gzip representation of **20 KiB**:

| Observation layer | Hypothetical bytes | Why does it differ? |
|---|---:|---|
| Identity bytes before content coding | 102,400 | Uncompressed data. |
| Gzip representation bytes | 20,480 | Content-encoded. |
| Response headers/framing bytes | Additional overhead | HTTP fields and version-specific framing. |
| Bytes received by client app after auto-decompression | Possibly 102,400 | Client library decodes before handing data to code. |

Do not compare `Content-Length` of a gzip response with **decompressed** bytes and conclude "80 KiB missing" when the system actually transferred the entire gzip representation. Conversely, if a decompressor expands 1 MiB compressed into 10 GiB, enforce **decoded byte limits** to prevent compression bombs; encoded bytes in access logs do not reflect that cost.

### 5.7. HTTP/1.1 Chunked and HTTP/2/3 DATA Frames

HTTP/1.1 can send responses with `Transfer-Encoding: chunked`; chunk sizes, CRLFs, and trailers are **framing**, not bytes of the representation after decoding transfer coding. HTTP/2/3 use DATA frames and **do not use `Transfer-Encoding: chunked`**.

Consequently:

- Application body byte counts **do not necessarily equal** network/proxy byte counts.
- `Content-Length` may be absent even when content is transmitted completely.
- Origin and CDN counters can differ when a proxy changes content coding, caches, or adds headers.
- Never infer response completeness solely from status `200` or DATA frame counts.

### 5.8. How Do `Content-Digest` and `Repr-Digest` Help?

RFC 9530 defines `Content-Digest` for **message content** and `Repr-Digest` for the **selected representation**. They help verify integrity when supported and applied to the right byte set. For `206`, the message content digest may cover only the delivered slice rather than the full file.

**Digests do not replace byte counts in access logs**: hashes validate content under an appropriate contract, while byte metrics track traffic, quotas, and transfer failures. Nor should an unauthenticated digest from an untrusted source be treated as a publisher signature.

## 6. Processing Time: Defining Start and End Milestones

Knowing `method`, `path`, `status`, and `bytes` still does not answer "where is the API slow?" You must define the **start and end points** of `duration` at each hop.

### 6.1. A Latency Journey Has Many Segments

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant E as Gateway
    participant A as Java API
    participant S as Database / Storage
    C->>E: Network + TLS + request headers/body
    E->>A: Forward request
    A->>S: Query / load object
    S-->>A: Data
    A-->>E: Response headers + streaming body
    E-->>C: Response headers + body
    Note over C,E: TTFB and transfer time depend on network
    Note over A,S: Origin processing, downstream spans
```

A request can take **12 seconds end-to-end** while the controller runs in **80 ms** because most of the time went into a large download over a slow link, queueing, gateway buffering, or client DNS/TLS.

### 6.2. Intervals to Distinguish

| Measurement name | Milestones | Question it answers |
|---|---|---|
| **Client total time** | Client request start → completion/abort. | How long did the user wait? |
| **DNS/connect/TLS** | Client lookup/connect/handshake. | What was the connection setup cost? |
| **Time to first byte (TTFB)** | Client request start → first response byte received. | How long until the first response arrived? |
| **Gateway request duration** | Proxy receive → request send/close completion per implementation. | How long did the proxy hold the request? |
| **Upstream response time** | Time proxy interacted with origin per config. | Was the upstream hop slow? |
| **Origin handler duration** | Entry/exit of handler or middleware. | How long did HTTP handler code take? |
| **Database/storage span duration** | Start → end of downstream operation. | How long did the dependency call take? |
| **Response transfer duration** | Start sending content → finished or aborted. | How long did sending the body take? |
| **Queue wait** | Enqueued → processing started. | Was there backlog/throttling? |

These intervals **can overlap** (streaming request while processing, streaming response while reading storage), so **you cannot always sum individual numbers to get total time**.

### 6.3. Use a Monotonic Clock for Durations

When measuring duration inside a Java process:

```java
long begin = System.nanoTime();
try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - begin;
    double durationMillis = elapsedNanos / 1_000_000.0;
    // Record metric/log in the defined unit.
}
```

`System.nanoTime()` is suited for measuring **elapsed duration** within the same process, not as a wall-clock timestamp across machines. Use UTC `Instant.now()` or instrumentation timestamps to order events; never subtract two wall-clock timestamps from different machines assuming accuracy under clock skew.

### 6.4. Milliseconds, Seconds, and Microseconds Must Be Explicit

A raw `12000` could mean **12,000 µs = 12 ms** or **12,000 ms = 12 s**. Include units in field names:

```json
{
  "origin_duration_ms": 80.2,
  "gateway_duration_ms": 11950.4,
  "client_total_duration_ms": 12040.8
}
```

These numbers only **illustrate** three measurements at three points, not an actual measured trace. In metrics systems, use **units consistent with your library**; for example, OpenTelemetry duration instruments commonly report in seconds in metrics, whereas application logs may choose `ms` and state it explicitly in the field name.

### 6.5. `200` After 12 Seconds Does Not Prove a Slow Controller

A 100 MiB download over a network sustaining **10 MiB/s** ideally takes **about 10 seconds to transfer content**, before overhead and processing. If the handler finishes setup in 50 ms and streams incrementally, origin handler timing measured by the framework can **differ** from gateway request completion timing.

For a file-download route, the SLO should clarify whether it measures **latency to headers**, **latency to last byte**, or **throughput/error rate**. Comparing the p95 of a 100 MiB file download with a 2 KiB JSON GET without segmentation is misleading.

### 6.6. Do Not Treat Application Filter Duration as When the Client Received the Full Body

In Servlet/Spring MVC, a filter may finish once the application hands data to the container while the client is still reading over the network; for asynchronous responses, filter dispatch may end **before the response completes**. Therefore:

- Handler timers: tell you whether your code ran slowly.
- Container/proxy completion timers: better show how long the server/proxy held the request open.
- Client RUM/synthetic timings: tell you how long real users actually waited.
- For last-byte timing, measure at a hop that can observe send/completion events and separate client aborts.

### 6.7. p50/p95/p99 Are Distributions, Not Single Requests

Suppose 100 requests complete in a window:

- p50 approximates the median: roughly half of requests are no slower than that threshold.
- p95 approximates the level that roughly 95% of requests do not exceed.
- p99 approximates tail latency of the slowest fraction.

Percentiles depend on calculation/interpolation methods and histogram buckets; they do not always match a single exact observation. One slow 12-second request can shift p99 while barely changing p50.

**Never average per-pod p95 values to produce a cluster-wide p95.** To aggregate percentiles accurately across instances, use compatible distributions/histograms or tooling that supports quantile aggregation, rather than averaging quantiles.

### 6.8. Attach an Outcome to Canceled Request Durations

A client cancels a download after 2 seconds when the server would have streamed for 30 seconds. If the log records duration=2 s with an initial status of `200`, do not treat it as a "fast successful download." Record `outcome=client_cancelled`/`transfer_incomplete` wherever observable, and analyze separately from complete successes.

## 7. Designing a Structured JSON Record

An HTTP summary event should provide **enough to group, compare, and diagnose** without storing full requests/responses. Example of a successful JSON GET at the **origin**:

```json
{
  "timestamp": "2026-11-29T09:00:00.123Z",
  "event": "http_request_completed",
  "service": "file-api",
  "environment": "staging",
  "observer": "origin",
  "request_id": "req-7ca2",
  "trace_id": "9a45c0b62e66438fb036da41d83d8c07",
  "span_id": "e7bd3a8f841b3a91",
  "method": "GET",
  "route": "/v1/files/{id}/metadata",
  "status": 200,
  "status_observed": true,
  "request_content_length_declared": null,
  "request_body_bytes_received": 0,
  "response_content_length_declared": 212,
  "response_body_bytes_sent": 212,
  "duration_ms": 18.7,
  "duration_scope": "origin_request_completion",
  "outcome": "complete"
}
```

**This is an illustrative schema with hypothetical numbers**, not a default format of OpenTelemetry, Java, or Nginx. A Spring Filter **cannot by itself measure** `request_body_bytes_received` or `response_body_bytes_sent` as shown simply by reading `Content-Length`. **Actually received/sent** fields must come from instrumentation capable of measuring at that point, or be left omitted/`null` if unavailable.

### 7.1. Additional Fields Worth Considering

| Field | When useful | Limitations |
|---|---|---|
| `http_version` | Debugging HTTP/1.1, HTTP/2, HTTP/3 differences. | Not a complete explanation for latency. |
| `scheme` | Knowing HTTP vs HTTPS at the observation point. | Behind TLS termination, may differ from end-user scheme. |
| `host_group` | Distinguishing controlled services/domains. | Host header is client-controlled; do not make it an unbounded metric label. |
| `content_type_group` | JSON, image, video, binary. | Avoid arbitrary unbounded MIME strings. |
| `content_encoding` | Explaining bytes after gzip/br. | Clarify whether at final response or origin. |
| `cache_outcome` | Hit, miss, revalidate, bypass. | Depends on cache providing reliable fields. |
| `upstream_service` | Seeing where the gateway routed. | Do not log private IPs/hostnames if policy forbids. |
| `retry_attempt` | Separating one client request into multiple upstream attempts. | Must know which layer performed retries. |
| `request_outcome` | Complete, abort, timeout, reset. | Cannot be inferred from status alone. |
| `error_type` | Controlled failure grouping. | Never use exception messages containing user input as labels. |

### 7.2. Conventions for Units and Null Fields

Standardize:

- Timestamps in **UTC ISO 8601** or epoch per contract.
- Durations named `_ms` if milliseconds, `_seconds` if seconds.
- Sizes as **non-negative integer bytes** when measured.
- `null` means **unknown/no valid measurement**, distinct from `0` meaning **known zero bytes**.
- HTTP status is an **integer** when the hop truly observed a final status.
- Route is a **template** or bounded label, never an unbounded raw dynamic path.
- Include `observer` to identify the emitting hop.

For example, `response_body_bytes_sent=0` on a `204` response can be valid, whereas `response_body_bytes_sent=null` in an application unable to measure bytes means **unknown**, not zero bytes sent.

### 7.3. When Should an Event Be Emitted?

A simple design emits **one request completion event** after the measuring hop knows the final outcome. With streaming or asynchronous operations, hook into the **actual completion callback**, not just "handler method return." Auxiliary events may exist during processing:

```text
http_request_started
http_response_headers_committed
http_request_completed
http_request_aborted
```

You do not have to store all of them: emitting **one completion event** with outcome and timestamps is often enough. Critically, **avoid double-counting a request** due to multiple async dispatches in a filter or gateway retries.

### 7.4. Distinguish Raw Logs from Metric Labels

In protected internal logs, you may need an ID or redacted details to debug a specific request. However, **metric labels must have bounded cardinality**. Never use:

```text
request_id=req-7ca2
user_id=573
file_name=private-report.pdf
path=/v1/users/573/orders
```

as Prometheus labels on a request duration histogram; each request can spawn new time series, driving up memory/storage costs and risking PII exposure.

## 8. Correlation IDs and Distributed Tracing Across Hops

When the gateway logs `504` and the Java API logs `200`, knowing the two lines belong together requires a cross-cutting identifier, while avoiding unconditional trust in client-supplied headers.

### 8.1. Request ID and Trace ID Are Different

- **Request ID:** ID assigned by gateway/app to look up logs of a request or logical operation; format and forwarding policy are system-defined.
- **Trace ID:** ID of a distributed trace linking spans across services, typically via W3C Trace Context `traceparent`.
- **Span ID:** ID of a unit of work within a trace, e.g., an HTTP server span or database query span.
- **Business ID:** Order ID or file ID; may be sensitive, not automatically a correlation ID for public logs.

A logical action can involve **multiple HTTP requests**, each with its own request ID while sharing a trace or parent trace context per propagation policy. Tracing is a correlation tool, not a guarantee that all requests were captured under sampling.

### 8.2. Example of W3C `traceparent`

```http
GET /v1/reports HTTP/1.1
Host: api.example.test
traceparent: 00-9a45c0b62e66438fb036da41d83d8c07-e7bd3a8f841b3a91-01

```

In version `00` structure: version, 16-byte trace ID (32 hex), 8-byte parent ID (16 hex), trace flags. This field serves **trace context propagation**, not authentication. The gateway must validate format, apply sampling/trust policies, and never elevate privileges based on an external `traceparent` header.

### 8.3. Choosing a Trustworthy Request ID

If a client sends:

```http
X-Request-ID: admin-root-secret
```

do not treat it as trusted evidence or use it directly as a metric label. An ingress can **generate a fresh ID** or validate/wrap the external ID in a separate field, then forward the internal ID to services. Never let unconstrained headers cause log injection or create oversized values.

### 8.4. Log Correlation Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as API
    participant O as Object storage
    C->>G: GET /download, trace context
    Note over G: request_id=gw-81; trace_id=t-xyz
    G->>A: Forward, sanitized trace context
    Note over A: server span a-42
    A->>O: Read immutable object
    Note over O: downstream span o-55
    O-->>A: Bytes
    A-->>G: 200 + streaming body
    G-->>C: 200 / aborted or complete
```

`trace_id=t-xyz` in the diagram is just an **illustrative label**, not a valid trace ID to send over `traceparent`. On the wire it must follow W3C format; logs may abbreviate for explanation, but production requires syntactically valid IDs.

### 8.5. Clock Skew and Timelines

Clocks across three machines can drift. If the gateway logs `12:00:01.000Z` and the origin logs `11:59:59.800Z`, do not immediately conclude the request traveled backward in time. You need:

- Synchronized system clocks.
- **Monotonic durations** within each process.
- Trace parent–child context alongside timestamps.
- Caution when comparing span events recorded on different hosts.

Individual span durations are often more reliable than subtracting two timestamps from unsynchronized hosts.

### 8.6. Sampling Must Not Hide Request Volume

If you only collect **10% of traces**, you still need metrics counting requests/errors across the full scope to compute accurate rates. Do not read "2 traces with 500" as "the entire system only had 2 errors." Access logs may also be sampled by policy, in which case record the sampling rate explicitly and avoid treating sampled log counts as exact total requests without adjustment.

### 8.7. Propagation Across Trust Boundaries

Cross-organization calls, public internet, internal services, and browsers have different trust boundaries. Do not send baggage containing PII/tokens by default; never trust `tracestate` or baggage as an authorization source. Correlation serves **diagnostics**, not auth or privacy review.

## 9. Nginx Access Log Example: Understanding Every Variable

Nginx provides useful variables for HTTP access logs. Example placed inside the `http` context of an Nginx config, with an **environment-appropriate log path**:

```nginx
http {
    log_format http_summary escape=json
        '{"timestamp":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"method":"$request_method",'
        '"path":"$uri",'
        '"status":$status,'
        '"request_bytes_total":$request_length,'
        '"response_body_bytes_sent":$body_bytes_sent,'
        '"duration_seconds":$request_time,'
        '"upstream_response_time_raw":"$upstream_response_time"}';

    access_log /var/log/nginx/http_access.json http_summary;

    # server/location/proxy configuration is deployed separately.
}
```

**Configuration example—never deploy directly to production without review.** The `http` block here provides context; if your config already has `http { ... }`, only add `log_format` and `access_log` in the appropriate place rather than nesting two `http` blocks.

### 9.1. What Does Each Variable Measure?

| Nginx variable | Meaning to know |
|---|---|
| `$request_method` | HTTP method Nginx received. |
| `$uri` | Current URI path normalized by Nginx; **not a route template**. |
| `$request_uri` | Original URI with arguments; may contain **query secrets**, so do not log by default. |
| `$status` | Response status from Nginx's perspective; may include custom codes like `499` when the client closes the request. |
| `$request_length` | Total request length including **request line, headers, and request body** per Nginx, not just file bytes. |
| `$body_bytes_sent` | Response body bytes Nginx recorded as sent to the client, **excluding response headers**. |
| `$bytes_sent` | Total bytes Nginx recorded as sent to the client, including headers. |
| `$request_time` | Elapsed time Nginx handled the request from its start measurement to final log write, in **seconds**, at implementation resolution. |
| `$upstream_response_time` | Upstream response time; may be `-` or a list of values on retries/multiple upstreams. |
| `$request_id` | ID generated by Nginx using the mechanism in your active version/build. |

These are **Nginx variables**, not universal field names across all proxies. Nginx may handle client disconnects, rewrites, buffered upstream responses, and retries differently from a Java origin; consult documentation for your exact running version.

### 9.2. `$request_length` Does Not Equal `Content-Length`

`$request_length` includes request line + header fields + request body. A bodyless GET still has `request_length > 0`. If a dashboard labels that field `upload_file_bytes`, you will "measure" many GET requests as uploading data when it is actually header overhead.

### 9.3. `$body_bytes_sent` Does Not Necessarily Equal the Original File

`$body_bytes_sent` is measured at Nginx, so it can reflect:

- Only a `206` slice being sent;
- A response body compressed with gzip/br per config;
- An Nginx-generated error page body;
- Fewer bytes than expected if the client disconnected;
- Zero body on HEAD/`304`/`204`.

It **does not** prove the client successfully wrote every byte to disk.

### 9.4. `$request_time` Is Not Just Controller Duration

Nginx may read the client's request body, wait on upstream, and send the response to the client. Thus `$request_time` can be far larger than Java controller business logic time. Compare with `$upstream_response_time` and origin metrics to see which stage dominates, keeping potential overlap and buffering in mind.

### 9.5. `$uri` Can Contain Sensitive Data

Do not assume omitting query strings makes paths safe. Paths can contain:

```text
/v1/users/alice@example.test/orders
/download/signed-token-in-path
/files/private-customer-name.pdf
```

If an API embeds PII/secrets in paths, you need **redaction**, route allowlisting, or endpoint redesign; metrics should use route templates from the application/router. Nginx does not automatically know Spring's `/v1/users/{id}/orders` route pattern.

### 9.6. Logging After Request End Does Not Imply Full Body Delivery

If the client closes the connection, Nginx still writes an access log with its own outcome. `499` is an **Nginx observation code**, not a standard HTTP status code received by clients. When aggregating HTTP error rates, separate client aborts from backend `5xx`; simultaneously monitor abort rates so failed download experiences are not overlooked.

## 10. Spring MVC: Measuring Method, Route, Status, and Duration in the Application

A Spring Boot app can get built-in HTTP server observations/metrics when configured with appropriate observability libraries. Still, teams sometimes want a minimal application-level summary log. Be clear on **measurement limitations**: a Servlet Filter does not natively know **wire bytes sent**, and for async/streaming responses, dispatch completion is not last-byte delivery.

### 10.1. Illustrative Filter for Synchronous Request Dispatch

Example in Java 17+, Spring Boot 3, and Jakarta Servlet:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerMapping;

@Component
public final class HttpSummaryFilter implements Filter {
    private static final Logger LOG =
            LoggerFactory.getLogger(HttpSummaryFilter.class);

    @Override
    public void doFilter(
            ServletRequest rawRequest,
            ServletResponse rawResponse,
            FilterChain chain) throws IOException, ServletException {

        if (!(rawRequest instanceof HttpServletRequest request)
                || !(rawResponse instanceof HttpServletResponse response)) {
            chain.doFilter(rawRequest, rawResponse);
            return;
        }

        long beginNanos = System.nanoTime();
        boolean threwException = false;

        try {
            chain.doFilter(rawRequest, rawResponse);
        } catch (IOException | ServletException | RuntimeException | Error e) {
            threwException = true;
            throw e;
        } finally {
            double elapsedMs =
                    (System.nanoTime() - beginNanos) / 1_000_000.0;

            Object pattern = request.getAttribute(
                    HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String route = pattern == null
                    ? "unmatched"
                    : pattern.toString();

            boolean asyncStarted = request.isAsyncStarted();
            String status = threwException && !response.isCommitted()
                    ? "unresolved"
                    : Integer.toString(response.getStatus());

            String outcome = asyncStarted
                    ? "async_dispatch_started"
                    : threwException ? "exception"
                    : "synchronous_dispatch_finished";

            // SLF4J parameterized fields; do not append raw query/body.
            LOG.info(
                    "http_dispatch method={} route={} status={} "
                        + "duration_ms={} outcome={}",
                    request.getMethod(), route, status, elapsedMs, outcome);
        }
    }
}
```

This example **logs the end of one synchronous dispatch**, not a complete **HTTP completion logger** for all requests. Key caveats:

- `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` may be absent on 404s, static resources, filter rejections, or certain servlet routes. `unmatched` provides a bounded fallback; **never fall back to raw paths in metrics**.
- Response status may still hold its default `200` when an exception triggers an **error dispatch** after the filter; the example uses `unresolved` if an exception occurs before commit, though you still need integration tests against real error handling.
- If `request.isAsyncStarted()`, the filter records **async dispatch started**, **not final completion**. Measuring streaming/async completion requires an appropriate listener/callback like Servlet `AsyncListener` and proper handling of multiple dispatches.
- When `response.isCommitted()` and an error occurs mid-body, the status may stay `200` despite an incomplete transfer. The `outcome=exception` field prevents misinterpretation.
- **There is no `response_body_bytes_sent` field in this log**, because Servlet response status and `Content-Length` are not network byte counters.
- This logger omits raw URI/query, tokens, headers, request bodies, and filenames. Methods and routes may still require validation/escaping depending on your actual log sink format.

### 10.2. Why Not "Count Body Bytes" by Buffering the Whole Response?

Wrappers like `ContentCachingResponseWrapper` buffer response content so the application can re-read it, which has limited uses. Using it on a 5 GiB file download just to count bytes will **buffer huge payloads on the heap**, defeating streaming.

If application-level byte counting is truly needed, use streaming instrumentation that **counts bytes passing through** without copying the full body, accounting for:

- `write(int)`/`write(byte[], off, len)`/non-blocking write paths;
- `OutputStream` vs `Writer` (character encoding changes byte counts);
- Compression applied by container/proxy **after the wrapper**;
- Response resets, errors, and async completions;
- Bytes written by the app into the container vs bytes actually transmitted to the client;
- Backpressure, partial writes, and client disconnects.

Usually **container/proxy byte counters** are more reliable for egress at that hop. Do not force a Spring Filter to solve every layer via response caching.

### 10.3. `Content-Length` in Servlets Is Declared Metadata

Example:

```java
long declaredRequestBytes = request.getContentLengthLong();
String declaredResponseBytes = response.getHeader("Content-Length");
```

`declaredRequestBytes` can be **-1** when unknown. `declaredResponseBytes` can be `null`, or describe the full representation in context. Do not name these `bytes_received` and `bytes_sent` without actual byte measurement.

### 10.4. Handler Timing, Transaction Timing, and Transfer Timing

A file download API might:

1. Check permissions in 10 ms.
2. Read storage metadata in 20 ms.
3. Return `ResponseEntity<Resource>`.
4. Have the container stream 500 MiB to the client over 30 seconds.

Logging only the handler method duration shows **30 ms**, not 30 seconds. Both numbers can be accurate within their respective scopes. To explain client-perceived slowness, inspect Nginx/gateway completion duration and sent bytes, or measure directly on the client.

### 10.5. Exception Mapping and Multiple Dispatches

Servlet containers and Spring involve filters, controller exception handlers, asynchronous dispatches, error dispatches, and reverse proxies at different points. Hence:

- A controller exception may be translated by `@ExceptionHandler` into `400` or `500` before dispatch ends.
- An exception escaping the filter can cause the servlet container to render an error response **afterward**.
- Asynchronous requests can trigger extra `ASYNC` dispatches; per-dispatch logging can count **one request multiple times**.
- A streaming response with committed headers can fail after the filter has already exited.

For **request count/latency SLOs**, prefer HTTP server instrumentation that handles the full lifecycle, or implement a single completion event and test async/error paths explicitly.

## 11. Micrometer and OpenTelemetry: Measure Requests Instead of Reinventing Everything

Standard instrumentation provides duration metrics, request counts, and attributes for method, route, and status; exact names depend on **framework, version, registry, and semantic conventions**.

### 11.1. Spring Boot / Micrometer Typically Provides HTTP Server Observations

In a Spring Boot app with Actuator/Micrometer and observability configured, you will see HTTP server metrics like `http.server.requests` at the Micrometer layer (exact names/tags vary by version/config), capturing request count and duration.

Do not assume **every Spring Boot app exposes public metric endpoints** or enables histograms: that depends on dependencies, settings, and exporters. Protect Actuator/metrics endpoints with authorization and network policies, as they can reveal internal routes and activity.

### 11.2. OpenTelemetry Semantic Conventions

In semantic convention versions supporting modern names, HTTP server metrics may include:

```text
http.server.request.duration
http.request.method
http.route
http.response.status_code
```

These are **example semantic convention names**, not a guarantee your exporter/agent emits all of them. Older instrumentation may use different names; OpenTelemetry also has stability/migration mechanisms for semantic conventions. Always verify your **actual instrumentation version** before building dashboards.

### 11.3. Avoid Unbounded Metric Labels

Good:

```text
service="file-api"
method="GET"
route="/v1/files/{id}/download"
status_code="206"
```

Dangerous:

```text
user_id="573"
raw_uri="/v1/files/f-42/download?sig=SECRET"
request_id="req-7ca2"
filename="private-report.pdf"
```

Labels in the second example can generate unbounded time series and leak secrets. Traces and logs can store redacted IDs under proper retention; metric labels must remain bounded.

### 11.4. Histograms Are the Right Choice for Latency Distributions

To track p95/p99 across instances, use **histogram buckets** aligned with your SLO. Recording only the latest `duration_ms` in a gauge cannot compute latency distributions across thousands of requests.

Histogram buckets also trade off resolution against storage cost. A JSON route with a 300 ms SLO needs buckets around 100–300 ms; a long video download needs a different distribution. **Do not rely blindly on default buckets** without observing actual traffic.

### 11.5. Illustrative PromQL—Verify Against Actual Exporter Names

Suppose an environment exposes Prometheus HTTP server metrics shaped as `http_server_requests_seconds_*` with a `status` label:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

Meaning: **`5xx` request ratio over a 5-minute window**, assuming a non-zero denominator. This is an **example**—it will not run verbatim if your exporter uses different metric or label names.

Example p95 from a histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

In Micrometer, `uri` is typically the route/template tag when HTTP instrumentation is active. If `uri` is misconfigured as the raw path, **do not run that query across millions of series**. Verify label names and histogram settings against real Prometheus data.

### 11.6. Do Not Infer Egress Bytes from Latency Metrics

Duration/count metrics **do not automatically measure sent bytes**. To track throughput, use well-defined counters from the proxy/container (e.g., response body bytes at ingress) or dedicated instrumentation. Never multiply `Content-Length` by request count to claim exact byte transfer when HEAD, `206`, gzip, caching, or truncated streams exist.

## 12. From Five Core Signals to Useful Dashboards

A standard HTTP dashboard groups by **request rate, errors, and duration** (often called RED signals), plus **bytes/throughput** and upload/download completion outcomes when handling large files.

### 12.1. Request Rate

Requests received/completed per second:

\[
\operatorname{RPS} =
\frac{\text{requests in measurement window}}{\text{seconds in measurement window}}.
\]

For instance, **3,000 requests in 60 seconds** gives **50 req/s** by simple division. Still, specify:

- Measured at the **gateway** or **origin**?
- Does an origin retry count as an extra request?
- Are health checks, bots, and `OPTIONS` preflights included?
- Are only completed requests counted, or aborted/timed-out requests as well?
- Are time units and route/method/status labels consistent?

Never compare origin RPS with gateway RPS while forgetting cache hits and retries.

### 12.2. Error Rate

A commonly used definition:

\[
\text{5xx rate} =
\frac{\text{HTTP final responses in 5xx}}
{\text{HTTP final responses with a status}}
\times100\%.
\]

With 1,000 final responses and 25 `5xx` responses, the rate is **2.5%** over that dataset.

However, maintain auxiliary panels for:

- **Client aborts** that did not receive the full response;
- **Pre-response timeouts** and network errors;
- **4xx broken down by code** (especially `401`, `403`, `404`, `413`, `416`, `429`);
- **Business errors** inside `200` responses if an API uses improper contracts or custom semantics;
- **Unavailable resources** and upstream/proxy errors;
- **Retry attempts** that might mask errors at the calling layer.

Do not lump all `4xx` responses into server errors. `429` may represent **working** rate limiting, though excessive occurrences hurt user experience.

### 12.3. Duration Percentiles

Separate latency by route/method, and often by response type:

```text
GET  /v1/users/{id}            → small JSON
GET  /v1/files/{id}/download   → may stream multiple GiB
POST /v1/files                 → upload multiple GiB
```

Computing one combined p95 across all three lets download/upload traffic shifts distort the percentile even when JSON APIs have not slowed down.

### 12.4. Bytes and Throughput

Suppose ingress measures **150 MiB of response body bytes** over **30 seconds**:

\[
\text{body throughput} = 150\ \mathrm{MiB}/30\ \mathrm{s}
=5\ \mathrm{MiB/s}.
\]

This is throughput **at ingress** for that traffic set, not an individual user's bandwidth or the bytes origin read from storage. With CDN hits, the origin may not handle the request; with gzip, identity bytes may exceed wire response bytes.

Distinguish:

- Inbound request body throughput;
- Outbound response body throughput;
- Decoded body throughput if the service actually decodes;
- Storage read/write throughput;
- Cache hit/miss by route;
- Per-tenant quotas if needed, **without putting unbounded tenant IDs into metric labels**.

### 12.5. Place SLOs at the Right Measurement Point

An example SLO might be:

> 99% of JSON GETs on `/v1/profile` return a non-5xx final status with origin duration not exceeding 300 ms, over a defined measurement window.

That is **not** an SLO measuring "the user finished receiving the video." Large downloads may need **transfer completion rate**, TTFB, throughput percentiles, checksum success, or client-observed completion time.

An SLO must specify **population**, **observer**, **unit**, **success condition**, **window**, and how aborts, cache hits, and retries are handled.

### 12.6. Histogram Buckets and Cardinality

Tag selection:

```text
service, environment, method, route_template, status_class
```

has far lower cardinality than:

```text
request_id, raw_url, user_id, exact_filename, arbitrary_error_message
```

The number of time series roughly equals the product of possible values across labels, multiplied by bucket count and metric types. A 20-bucket histogram across hundreds of thousands of raw paths is prohibitively expensive. Use route templates and bounded status/exception groups.

### 12.7. Dashboards Should Enable Drill-Down Without Logging Sensitive Data

A panel showing "5xx spike on `POST /v1/files`" can link to traces/logs by **trace_id/request_id** or time window/service. Protect logs and traces with RBAC and retention limits. You do not need bodies, tokens, or raw queries in logs to investigate a 413/500 spike.

## 13. Client Side: Using `curl` to Cross-Check Access Logs

Proxy metrics explain the server side, but only the client knows how long the user actually waited from request initiation. `curl` can measure per-phase timings and sizes from its own vantage point.

### 13.1. Measuring Status, Bytes, and Timing from a Single Request

Test against a **hypothetical endpoint you control**:

```bash
curl --silent --show-error \
  --dump-header ./probe.headers \
  --output ./probe.body \
  --write-out 'status=%{http_code} bytes=%{size_download} dns_s=%{time_namelookup} connect_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  'https://api.example.test/v1/files/example/download'
```

`--dump-header` saves response headers separately; `--output` saves the response body separately. `curl`'s `time_*` values are in **seconds**, usually measured from the start of the libcurl transfer to each milestone—not independent durations you can freely add. `size_download` is the downloaded byte count per libcurl semantics; **it is not synonymous with bytes durably flushed to disk** or application-decoded bytes across all configs.

If the server returns `401` or `500`, `probe.body` may contain an **error body**. Always inspect status rather than assuming every output file is a valid downloaded file.

### 13.2. Explaining `curl` Milestones

| `curl` variable | General description |
|---|---|
| `time_namelookup` | Time until name lookup completes. |
| `time_connect` | Time until the connection to the remote peer is established. |
| `time_appconnect` | Time until TLS/application connect setup completes, when applicable. |
| `time_starttransfer` | Time until the first response byte begins arriving; close to TTFB per `curl` milestones. |
| `time_total` | Total transfer time observed by `curl`. |
| `size_download` | Downloaded bytes per `curl`'s counter. |
| `http_code` | Final HTTP response code if `curl` received one. |

The time variables are typically **cumulative milestones from the same start point**, not independent intervals. Estimating a single phase requires knowing the exact milestones and accounting for connection reuse, redirects, proxies, and skipped DNS/TLS steps.

### 13.3. Example of Two Requests During a Redirect

```text
GET /downloads/latest  → 302 Found
GET /downloads/v8      → 200 OK
```

If the client follows redirects automatically, `time_total` may cover multiple steps while `http_code` reflects the **final response**. Meanwhile, gateway access logs will show **one row per HTTP request**. Do not look at a single final status and assume the system processed only one HTTP request.

### 13.4. Distinguishing TTFB from Body Transfer

Hypothetical example:

```text
status=200
ttfb_s=0.080
total_s=10.200
bytes=104857600
```

A large gap between TTFB and total time may reflect **body transfer duration** or post-first-byte factors, rather than proving the controller spent 10 more seconds running. Combine proxy bytes, origin spans, and client network conditions before concluding.

### 13.5. Comparing Client, Nginx, and Spring on the Same Request

| Measurement point | Hypothetical example | How to read it |
|---|---|---|
| Client `curl` `time_total` | 10.20 s | Total transfer time observed by `curl`. |
| Nginx `$request_time` | 10.11 s | Request time at Nginx, depending on network/buffering. |
| Nginx `$upstream_response_time` | 0.12 s | Upstream phase per Nginx; may differ with streaming/retries. |
| Spring handler timer | 0.08 s | Handler execution time; not necessarily through the last byte. |
| Nginx `$body_bytes_sent` | 100 MiB | Response body bytes Nginx recorded as sent. |

These numbers depict a **hypothetical scenario**, not an empirical benchmark. If numbers diverge, analyze milestone boundaries, buffering, proxy cache hits, and measurement points before assuming a bug.

### 13.6. Using `curl -I` to Check HEAD, Not as a File Download

```bash
curl --head --dump-header - \
  'https://api.example.test/v1/files/example/download'
```

HEAD has no response content. `Content-Length`, if present, may describe the corresponding GET representation, not bytes downloaded by `curl`. When reconciling metrics, record that the client sent **HEAD**, not GET.

### 13.7. When There Is No Final HTTP Response

DNS/TLS failures, pre-response resets, or timeouts can cause `curl` to exit with an error and no final HTTP status. Do not "fill in" `500` on client-side dashboards just because transport failed. Track a separate **network_error** category and keep `curl` exit codes/diagnostics within safe logging bounds.

## 14. Diagnostic Scenarios Using Method, Route, Status, Bytes, and Duration

### 14.1. JSON API Slow After Database Calls

Suppose logs show:

```json
{
  "observer": "origin",
  "method": "GET",
  "route": "/v1/users/{id}/orders",
  "status": 200,
  "response_body_bytes_sent": 2450,
  "duration_ms": 1850,
  "outcome": "complete"
}
```

The body is only **2,450 bytes**, yet origin duration is **1.85 seconds**. A huge payload is unlikely to be the cause; trace downstream spans:

- Did a database query take 1.5 seconds?
- Was there connection pool wait?
- Was there lock contention or rate limiting?
- Were other services called?
- Did serializing an unexpectedly complex JSON structure take long?

**Do not conclude the database is the cause from five fields alone**: they identify the request and symptom, while traces and profiles pinpoint the bottleneck.

### 14.2. Slow File Download with Fast App Logic

Example:

```text
gateway: GET /v1/files/42/download, 200, body=100 MiB, duration=12.0 s
origin:  GET /v1/files/{id}/download, 200, handler=35 ms
client:  total=12.2 s, downloaded=100 MiB
```

Where to check:

1. Client network throughput and ingress bandwidth;
2. Proxy buffering/throttling and egress limits;
3. Whether file streaming is I/O-bound;
4. CDN caching behavior and TLS overhead;
5. Difference between handler return and last byte.

Do not tune SQL queries just because users report "the API is slow" when the bulk of the time is **transferring 100 MiB over the network**.

### 14.3. Origin `200` Yet Client Receives `504`

```text
gateway: GET /v1/reports, status=504, duration=2.00 s
origin:  GET /internal/reports, status=200, duration=3.20 s
```

This is likely a **2-second gateway timeout**, while the origin finished after 3.2 seconds. Use traces/correlation IDs for the same request to verify. Options include speeding up processing, adopting an async job API, or adjusting deadlines **with SLO review**—not blindly raising timeouts forever.

### 14.4. `304` Making Byte Metrics Look "Too Small"

```text
GET /assets/logo.png → 304 Not Modified
response Content-Length: may be absent/metadata per semantics
response_body_bytes_sent: 0
duration: 4 ms
```

If the client's cache is valid, there is no need to resend image bytes. Lower egress as `304` rises indicates caching is working, **not that the server suddenly dropped file bytes**. However, `304` cannot supply data to a client lacking a complete cached representation.

### 14.5. `206` Range Requests Have Small Byte Counts

```text
GET /files/movie.mp4
Range: bytes=0-999
Response: 206 Partial Content
Content-Range: bytes 0-999/2000000000
body bytes sent: 1000
```

`1,000` bytes sent is expected for a partial response; do not count the **2,000,000,000** representation total as egress. To evaluate video traffic, look at Range request counts and summed bytes sent, rather than multiplying every request by the full video size.

### 14.6. `416` on Resume Has No Content

```text
GET /files/object
Range: bytes=1000-
Response: 416 Range Not Satisfiable
Content-Range: bytes */1000
response_body_bytes_sent: 0
```

The server returns an error because offset 1000 does not exist in a 1,000-byte representation. `416` is not `413` (request body too large), nor does it mean 1,000 error bytes were sent. The client should check its local file version/integrity rather than appending the error response.

### 14.7. Upload `413`: Ingress vs. App Request Bytes Differ

```text
gateway: POST /v1/files, 413, request_length=12 MiB
origin:  no matching HTTP access log
```

The gateway likely enforced a limit before forwarding the body to the origin. **Absence of an origin log does not mean the request never reached the system.** Check ingress access/error logs, max-body-size config, WAF policy, and declared/received bytes.

If the API advertises 100 MiB uploads while ingress rejects at 10 MiB, align the contract and configuration across hops. Do not try to fix it by increasing Java heap size.

### 14.8. Controller Logs `200`, Client Cancels Stream

```text
origin handler: returned 200 in 40 ms
gateway: status may remain 200 or record a proxy-specific abort outcome
gateway response_body_bytes_sent: 7 MiB
expected representation size: 100 MiB
outcome: client_disconnected / transfer_incomplete
```

Once `200` headers are committed, the status **cannot validly change to `500`** mid-body. Thus dashboards relying solely on status codes will count this transfer as a success. Add **outcome/bytes-completion** from an observing hop and combine with client-side checks.

### 14.9. Many `404`s Across Varying Paths

If raw path labels create hundreds of thousands of series like:

```text
/admin/guess-1
/admin/guess-2
/admin/guess-3
...
```

this may be a crawler or scanner. In metrics, bucket them as `route="unmatched"` with `status=404`; in protected security logs, retain **sanitized paths** or hashes/samples for investigation. Never allow stranger-supplied request paths to become unbounded metric labels.

### 14.10. `429` Spikes During Byte-Range Polling

A downloader firing thousands of 1-byte `Range` requests can hit rate limits even when response body bytes are tiny. Inspect request rate, CPU/IO, bytes, and `429` status together; looking only at response bytes hides per-request overhead.

### 14.11. Gateway Cache Hits Reduce Origin RPS

```text
gateway: 1000 GET /assets/app.js, 200/304, cache hit
origin:  30 GET /assets/app.js
```

When a CDN serves from cache, the origin does not receive every request. Compare gateway and origin RPS to measure cache hits/misses, but do not call the 970 requests "lost" if they were validly served at the edge.

### 14.12. One Client Event Generates Multiple Origin Attempts

Conversely, a gateway may retry a request across two upstream servers; origin logs show multiple attempts while the client sees one response. Use `attempt_id`/retry metadata and correlation/trace IDs. Never sum log lines across all hops to count unique users.

### 14.13. Many `502`s Differ from `500`s

`500` is typically a final error response emitted by a server that failed to finish processing; `502 Bad Gateway` means the gateway received an invalid response from upstream per HTTP semantics. From access logs, check **which hop emitted the status**, upstream status, resets, TLS, and connection health; do not assume every `502` stems from an exception inside a business controller.

### 14.14. `204` With 0 Body Bytes Is Valid

A DELETE can return `204 No Content`. A zero body byte count **is not an error**. If a server erroneously emits `Content-Length`/body on `204`, fix the server implementation; monitoring should not fire alerts claiming "every 0-byte response lost data."

## 15. Security, Privacy, and Reliability of Logs

HTTP access logs are valuable operational data, yet can easily become a store of tokens and customer records. Logging "everything for debugging" usually introduces more risk than benefit.

### 15.1. Data Not to Log Verbatim by Default

| Source | Example risk | Approach |
|---|---|---|
| `Authorization` | Bearer tokens, API keys. | Do not log; record only auth state and normalized credential type. |
| `Cookie`/`Set-Cookie` | Session secrets. | Redact; omit from metrics and traces. |
| Query string | Signed URLs, OAuth codes, emails. | Do not log raw queries; allowlist non-sensitive keys if needed. |
| Path | User IDs, invoice numbers, filenames. | Prefer route templates; sanitized paths only in controlled security logs. |
| Request/response body | PII, binary files, passwords. | Never dump; log only size/type/outcome when appropriate. |
| User-Agent/Referer | Can hold uncontrolled input. | Cap length, sanitize, and review before logging. |
| `X-Forwarded-*` | Spoofable from the Internet. | Trust only after a trusted ingress and sanitization. |
| Exception message | Can embed SQL, URLs, tokens, or raw input. | Group by exception type/error code; redact messages. |

### 15.2. Access Logs Must Defend Against Log Injection

If a decoded path contains newlines or control characters, concatenating the raw string into plain text logs can forge **fake log lines**. Use structured JSON logging with proper escaping, field length limits, and avoid interpolating raw user-supplied values into unsafe formats.

Nginx `log_format ... escape=json` escapes JSON strings, **but does not automatically strip PII or tokens**. Redaction is still required.

### 15.3. Correlation Headers Are Untrusted Input

A user can send an oversized `X-Request-ID` or crafted payload. Never use it as an unbounded query key, access control check, or metric label. For correlation across public boundaries, generate an internal ID, enforce size/trust rules, and store validated external IDs in a separate field.

### 15.4. Trusted Proxies and Source IPs

`X-Forwarded-For` or `Forwarded` can help identify the real client network **only when** backed by a trusted proxy chain and proper sanitization rules. Never take the first element of a caller-supplied header as a trusted client IP for security or rate-limit logs.

Even real IP addresses may constitute personal data requiring proper retention and access controls. Never place raw IPs in metric labels.

### 15.5. Logs Can Be Dropped or Duplicated

Async dispatch, app restarts, log pipeline retries, sidecar forwarding, and network failures can drop or duplicate log events. If you need **byte-accurate billing**, build a reliable accounting source with idempotency, reconciliation, and provenance; general access logs are usually only one corroborating source.

### 15.6. Access Control and Retention for Observability

Define:

- Who can read access logs, traces, and metrics?
- How long are logs retained, and is policy-driven deletion enforced?
- Are PII and tokens stripped before reaching external observability vendors?
- Are size caps and sampling enforced during log bursts?
- Are alerts configured if telemetry pipelines drop data or stall?
- Are TLS and access controls enforced on collectors and retention storage?

Never paste logs containing signed URLs, bearer tokens, file contents, or personal data into public tickets or chat channels for support.

### 15.7. High Cardinality and Cost/DoS

An attacker can send millions of random paths. If every path becomes a metric label or logs capture massive headers, the observability pipeline itself can be overwhelmed **via telemetry**. Enforce label value caps, record size limits, ingestion quotas, sampling, and cardinality budgets.

### 15.8. HTTP `Server-Timing` for Client-Side Diagnostics

When appropriate, a server can return:

```http
Server-Timing: app;dur=37.5, db;dur=12.0
```

Per the Server Timing specification, `dur` values here are in **milliseconds**, helping browser/developer tools see server-reported stages. However, this is **server-declared metadata**, not client-verified proof, and can expose architecture or sensitive timing details. Only emit reviewed metrics; avoid exposing internal database names or secrets unnecessarily.

## 16. Testing the Accuracy of HTTP Records

This topic requires **integration tests**, not just logger unit tests. Producing valid JSON is insufficient if the logger captures the wrong status after an exception or wrong byte count after compression.

### 16.1. Core Test Matrix

| Request/test | Response or scenario | What to verify in observability |
|---|---|---|
| `GET /v1/users/42` | `200` + JSON | Method GET, route template, status 200, duration with explicit unit. |
| `POST /v1/users` | `201` | Distinguishes method and status from GET on the same service. |
| `DELETE /v1/users/42` | `204 No Content` | Body bytes 0; no false error from zero bytes. |
| `HEAD /files/report.pdf` | `200` + metadata | Does not count `Content-Length` as sent body bytes. |
| Conditional GET | `304 Not Modified` | Final status 304, body bytes 0. |
| Range GET | `206 Partial Content` | Slice body bytes reported; `Content-Range` total kept separate. |
| Unsatisfiable Range GET | `416` | Does not count `bytes */N` as egress. |
| Oversized POST | `413` | May be blocked at ingress before origin; identify observer. |
| Oversized request headers | `431` | Correct status logged at the rejecting hop. |
| Unmatched route | `404` | Bounded `unmatched` route label; no random raw URL metric labels. |
| Mapped controller exception | `500`/`400` per handler | Access summary records final status after exception mapping when observable. |
| Pre-response exception | No final status at a hop | Separate outcome; no fabricated `500` status. |
| `200` then stream reset | Incomplete body | Status 200 **and** transfer-incomplete outcome at measuring hop. |
| Client disconnect | Nginx may log 499 | Separates proxy-specific abort from standard HTTP statuses. |
| Proxy timeout | Gateway `504`, origin possibly `200` | Two hop logs correlated, not forced to match status. |
| Proxy retry | One client request → multiple origin requests | Request/attempt IDs distinguished; not misaggregated. |
| CDN cache hit | Origin sees no request | Edge logs accurate status/bytes; origin RPS gap explained. |
| Gzip response | Wire body smaller than identity content | Byte counter at right boundary; coding recorded. |
| HTTP/1.1 chunked | No `Content-Length` | Actual bytes still measured, not defaulted to 0. |
| HTTP/2 stream | Multiple DATA frames | Frame count not confused with file ranges. |
| Async `StreamingResponseBody` | Handler returns before stream ends | App dispatch event not misrepresented as final completion. |
| Multipart upload | Request line/headers/parts | Total request bytes distinguished from file-part bytes. |
| Signed URL in query | GET `?signature=...` | Query redacted/omitted; metric route remains bounded. |
| PII in path | `/users/alice@example.test` | Logs follow policy; metrics omit raw path. |
| Malicious newlines | Encoded/decoded path with control chars | JSON log escaped; no forged log lines. |
| Valid W3C `traceparent` | Across gateway/origin | Trace context propagated per policy; not treated as auth. |
| Oversized `X-Request-ID` | Client-supplied | Validated/replaced; bounded cardinality. |
| Sampling | 10% traces, 100% metric counts | Error rates use complete counters, not trace counts. |

### 16.2. Testing Route Templates Instead of Raw Paths

Send three requests:

```text
GET /v1/users/1/orders
GET /v1/users/2/orders
GET /v1/users/12345/orders
```

Expected metric route label (when matched by the router):

```text
/v1/users/{userId}/orders
```

Only one route template series should appear instead of three ID values. Also test an **unmatched** request to confirm the fallback does not generate a new metric label from the raw path.

### 16.3. Testing Byte Counts with `HEAD` and `304`

Create a resource whose GET body is exactly **1 MiB**. Execute:

```text
GET  → 200, body 1 MiB
HEAD → 200, body 0
GET with matching If-None-Match → 304, body 0
```

Never use `Content-Length` as sent bytes for HEAD/304. The same resource yields **different** egress across these cases.

### 16.4. Testing Stream Interruption After Headers Are Sent

In a controlled test environment:

1. Server sends `200`, declaring a 1 MiB body.
2. Server or client intentionally disconnects after 256 KiB.
3. The access log at the byte-measuring hop records **less than 1 MiB** or an incomplete outcome.
4. The client detects an incomplete download rather than reporting success just from `200`.
5. Application logs do not emit a fake `500` response after status commit.

If the observing hop cannot measure transfer completion, explicitly document this **instrumentation limitation** instead of reporting `complete=true` by default.

### 16.5. Testing Proxy Timeout Against a Slow Origin

Configure in an isolated environment:

```text
Gateway deadline: 2 s
Origin handler duration: 3 s
```

The gateway may return `504` or close the connection depending on config and timing; the origin may complete and log another status. Verify **which hop emitted which result**, that trace IDs propagated, and that both durations have clear measurement scopes.

### 16.6. Testing `206` and `416` Byte Arithmetic

Fixture: a file of exactly **1,000 bytes**, no content coding.

| Request | If Range is served | Byte semantics |
|---|---|---|
| `Range: bytes=0-99` | `206`, `bytes 0-99/1000` | 100-byte response body. |
| `Range: bytes=900-1200` | `206`, `bytes 900-999/1000` | 100 bytes, clamped to last byte. |
| `Range: bytes=1000-` | `416`, `bytes */1000` | No bytes satisfiable; error body may be non-zero. |
| No Range | `200` | May send full 1,000 bytes. |

Because a server **may ignore Range**, inspect the actual returned status rather than asserting every request must return the illustrative column status.

### 16.7. Testing Timing and Percentiles

Simulate 100 JSON GETs with latency distribution:

```text
90 requests: 20 ms
 9 requests: 200 ms
 1 request:  5000 ms
```

Mean latency is pulled up by the 5,000 ms request, while the median stays near 20 ms. Computing p95/p99 requires proper percentile and histogram configuration rather than substituting the mean. Verify `ms` to `s` unit conversions in exporters/dashboards to avoid ×1,000 mistakes.

### 16.8. Verify Logging Does Not Break Streaming Downloads

With request logging enabled, download a large test file through a streaming endpoint and compare:

- RAM/RSS before and after enabling instrumentation.
- Throughput, duration, and bytes.
- Downloaded file SHA-256.
- Worker thread counts and temp disk usage.
- Log pipeline load.

If adding a response-caching wrapper makes RAM spike roughly equal to file size, instrumentation **has altered system behavior** and must be fixed.

## 17. Practice Scenarios with Answers

### Exercise 1 — What Are the Five Signals?

What must a minimal HTTP performance request summary record?

**Answer:** Method, semantically clear route/path, final status if observed, byte counts with explicit measurement points, and duration with explicit boundaries and units. Request/trace IDs and outcome aid investigation without replacing the five core fields.

### Exercise 2 — Route Template or Raw Path?

GET `/v1/users/573/orders` matches Spring pattern `/v1/users/{userId}/orders`. Which field is appropriate for latency metric labels?

**Answer:** **Route template** `/v1/users/{userId}/orders`. Raw paths with IDs cause high cardinality and PII risks.

### Exercise 3 — Query String Containing a Token

GET `/download?sig=SECRET`. Should the raw query be logged in default access logs?

**Answer:** No. Queries may carry signed URLs/tokens; strip or redact per policy, and use route templates for metrics.

### Exercise 4 — `GET` vs `HEAD`

HEAD returns `Content-Length: 1048576`. Should the access log record `response_body_bytes_sent=1048576` based solely on that header?

**Answer:** No. HEAD responses have no body; `Content-Length` can describe the corresponding GET, not actual bytes sent for HEAD.

### Exercise 5 — `304` and Egress

The client has a valid cache entry, and the origin returns `304 Not Modified`. Are body bytes equal to the cached resource size?

**Answer:** No. `304` carries no response content; response body egress bytes are 0 at measurable hops regardless of the cached representation's size.

### Exercise 6 — `206` Response with Two Sizes

`Content-Range: bytes 400-999/1000` and `Content-Length: 600`. What is the total representation size?

**Answer:** **1,000 bytes**; this partial response body is **600 bytes** if sent completely.

### Exercise 7 — Status `416`

`416` with `Content-Range: bytes */1000` and `Content-Length: 0`. Did the server send a 1,000-byte error?

**Answer:** No. `1000` is the total selected representation; this response has a 0-byte body per `Content-Length`.

### Exercise 8 — Controller `200` Then Network Drop

Controller returns `200` in 50 ms, yet the client receives only 5 MiB of a 100 MiB file before disconnecting. Can we treat the download as complete because status is 200?

**Answer:** No. Committed headers do not prove the client received the full body. You need transfer outcome, actual byte counts, and integrity checks at appropriate measurement points.

### Exercise 9 — `$request_length` in Nginx

A bodyless GET logs Nginx `$request_length=600`. Did the client upload a 600-byte file?

**Answer:** No. `$request_length` covers request line, headers, and body, so bodyless GETs still have positive request length.

### Exercise 10 — `$body_bytes_sent`

Does Nginx `$body_bytes_sent` include response headers?

**Answer:** **No** under this variable's semantics; `$bytes_sent` is Nginx's total bytes sent including headers per its definition.

### Exercise 11 — What Unit Is `$request_time`?

Nginx logs `$request_time=12.345`. Is this milliseconds?

**Answer:** No. This variable measures **seconds** in Nginx semantics; `12.345` means roughly 12.345 seconds, not 12.345 ms.

### Exercise 12 — Is Nginx `$uri` a Route?

`$uri=/v1/users/573/orders`. Can we use it directly as `http.route` to aggregate p95 metrics?

**Answer:** No. `$uri` is an Nginx-normalized path, not the `/v1/users/{userId}/orders` template; you need proper routing/mapping information.

### Exercise 13 — Missing `$upstream_response_time`

Nginx logs `$upstream_response_time=-` on a cache hit or non-upstream request. Should `-` be parsed as 0 ms and compared with origin latency?

**Answer:** No. It indicates a missing/not-applicable value in context, distinct from a real 0 measurement; store null or an appropriate category.

### Exercise 14 — Status `499`

Nginx logs `499` when a client closes the connection. Is this a standard HTTP status code the client definitely received?

**Answer:** No. `499` is an Nginx-specific code observing client-closed requests, **not a standard HTTP final status**.

### Exercise 15 — Origin `200`, Gateway `504`

Gateway deadline is 2 seconds; origin finishes after 3 seconds. Can both logs with different statuses be accurate?

**Answer:** Yes. The two hops measure two different responses/timeouts; use correlation IDs and scopes to join them.

### Exercise 16 — Multiple Upstream Attempts for One Request

The gateway retries a request across two origin instances. Can we add the two origin log lines and report two user requests?

**Answer:** No. One client request can produce multiple upstream attempts; distinguish correlation, attempt IDs, and observers.

### Exercise 17 — Request ID vs. Trace ID

Must these two IDs share the same format or meaning?

**Answer:** No. Request ID is system-designed to locate request events; trace ID follows trace context to connect spans; each has its own scope and policy.

### Exercise 18 — Is `traceparent` an Auth Token?

A caller sends a valid `traceparent`. Can the server use the trace ID as proof of permission to access a file?

**Answer:** No. Trace context is for observability, not authentication or authorization; validate format and enforce trust boundaries.

### Exercise 19 — Arbitrary `X-Request-ID`

A client sends a tens-of-KiB `X-Request-ID`. Should it be placed directly as a Prometheus label?

**Answer:** No. It is untrusted input causing high cardinality/cost and log-injection risk. Validate/replace it and never use it as a metric label.

### Exercise 20 — Duration Units

A log records `duration=12000` with no unit. Why is that insufficient?

**Answer:** `12000` could be µs, ms, or another unit. The field and schema must specify units, e.g., `duration_ms`.

### Exercise 21 — Which Clock for Duration?

Inside a Java process, should elapsed time use `System.nanoTime()` or the difference of two wall-clock strings from two machines?

**Answer:** Use a **monotonic clock** like `System.nanoTime()` for intra-process elapsed duration; wall clocks across machines suffer from clock skew.

### Exercise 22 — TTFB vs. Total Time

Client measures 80 ms TTFB and 12 s total for a large download. Does this prove the handler took 12 seconds?

**Answer:** No. Body transfer/network likely dominates; inspect gateway/origin spans and byte throughput.

### Exercise 23 — Percentiles Across Instances

Pod A has p95 = 100 ms; Pod B has p95 = 900 ms. Is averaging them to 500 ms guaranteed to be the service-wide p95?

**Answer:** No. Percentiles do not average directly into a global percentile; use properly weighted histograms/distributions.

### Exercise 24 — Mean Hides Tail Latency

99 requests are very fast; 1 request takes 20 seconds. Is tracking only the mean enough to catch outliers?

**Answer:** No. Track percentiles (p95/p99), distributions or slow-request logs, and error counts/types.

### Exercise 25 — Windowed RPS

In 60 seconds, the gateway sees 3,000 requests. What is the average request rate?

**Answer:** **50 requests/second**, from `3000 / 60`. Specify the gateway as observer; retries/caching can make origin counts differ.

### Exercise 26 — 5xx Rate

Out of 1,000 final HTTP responses, 25 are `5xx`. What is the 5xx rate?

**Answer:** **2.5%**, using 1,000 final responses in the same window and measurement scope as denominator.

### Exercise 27 — Count All `4xx` as Server Failures?

An API sees many `404`s from crawlers and `429`s from rate limits. Should all of them be lumped into "server errors"?

**Answer:** No. `4xx` codes have distinct meanings; segment by status, route, caller pattern, and policy. Track UX impact without equating them with `5xx`.

### Exercise 28 — Byte Throughput

Ingress sends 150 MiB total response body over 30 seconds. What is the average?

**Answer:** **5 MiB/s** at ingress for the measured traffic. Do not treat this as single-user bandwidth or origin storage throughput.

### Exercise 29 — Identity vs. Gzip

The app generates 100 KiB JSON; the gateway gzips it to 20 KiB. Do differing byte counters always indicate a bug?

**Answer:** No. They likely measure **bytes before and after content coding**. Specify field names, observer, and representation clearly.

### Exercise 30 — HTTP/1.1 Chunked

Server sends a chunked response without `Content-Length`. Can we conclude body length is 0?

**Answer:** No. The body may be streamed with chunked framing; instrumentation must count actual bytes if needed.

### Exercise 31 — HTTP/2 DATA Frames

A response contains 50 DATA frames. Can we multiply frame count by 16 KiB to get exact file size?

**Answer:** No. DATA frame sizes vary and are not necessarily 16 KiB; framing does not equal selected representation bytes or bytes written to disk.

### Exercise 32 — Declared vs. Sent `Content-Length`

A `200` response declares `Content-Length: 1048576`, but the client disconnects after 262,144 bytes. Which metrics detect this?

**Answer:** Actual byte count at the measurement point, transfer outcome/client disconnect, and client integrity/completion status. `Content-Length` alone is only the expected content length.

### Exercise 33 — Spring `HandlerMapping` Route Attribute

A filter finds no `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` on a 404 request. Should it log the raw path as the metric route?

**Answer:** No. Use a bounded fallback like `unmatched` or omit route per semantic conventions; raw paths can create unbounded series.

### Exercise 34 — Spring Filter and Async Streams

The filter finishes dispatch in 25 ms, while `StreamingResponseBody` streams a file for 30 seconds. Can `duration_ms=25` be labeled "transfer complete"?

**Answer:** No. That is only dispatch time; use async completion/transport instrumentation to measure time to last byte.

### Exercise 35 — Counting Bytes via a Response Caching Wrapper

A team wraps a 5 GiB response in a caching wrapper just to log body length. What is the risk?

**Answer:** It can buffer massive payloads in RAM, causing OOMs and breaking streaming. Use a streaming byte counter or proxy/container instrumentation.

### Exercise 36 — Sampling and Error Rates

The system keeps 10% of traces and finds 2 traces with status 500. Can we conclude there were only 2 `500` responses all day?

**Answer:** No. Traces are sampled; use full-scope request metrics/counters to compute error totals and rates.

### Exercise 37 — Cache Hits

CDN logs 1,000 GETs; origin logs only 30 GETs. Were 970 requests lost?

**Answer:** No. The CDN may have served cached responses at the edge; inspect cache status, routing/retry behavior, and correlation.

### Exercise 38 — `Server-Timing`

Response carries `Server-Timing: db;dur=12.0`. Is `12.0` seconds or milliseconds? Does it prove the client waited only 12 ms?

**Answer:** `dur` uses **milliseconds** in Server Timing; it is only a server-reported stage metric for `db`, not total client latency.

### Exercise 39 — Log Injection

A path containing decoded newlines is concatenated directly into text logs. What is the hazard?

**Answer:** Forging log entries or breaking log parsers. Use structured JSON escaping, length limits, and redaction.

### Exercise 40 — Designing a Complete Record

Describe an event for `POST /v1/files` receiving a 5 MiB body and returning `201` with 120-byte JSON after 80 ms at origin, assuming bytes in/out are **actually measured**.

**Illustrative answer:**

```json
{
  "observer": "origin",
  "method": "POST",
  "route": "/v1/files",
  "status": 201,
  "request_body_bytes_received": 5242880,
  "response_body_bytes_sent": 120,
  "duration_ms": 80.0,
  "duration_scope": "origin_request_completion",
  "outcome": "complete"
}
```

Production also requires timestamp, correlation/trace IDs where present, sampling policy, and a genuinely measured "complete" state. **Never populate those byte counts from `Content-Length` and call them actual measurements.**

## 18. Checklist for Designing HTTP Request–Response Logging

| Question | Desired outcome |
|---|---|
| Is an observer identified per record? | Distinguishes client, CDN, ingress, origin, and upstream attempts. |
| Is the method recorded as actually received? | Yes, not inferred from route or method override. |
| Are methods normalized/cardinality-bounded for metrics? | Unknown methods cannot spawn unbounded label values. |
| Are path and route distinguished? | Route is a template; path may be sensitive input. |
| Is raw query stripped/redacted? | Tokens, signed URLs, and PII are not logged by default. |
| Do host/authority and forwarded headers have a trust policy? | Internet-supplied headers are not trusted blindly. |
| How are unmatched routes handled? | Bounded `unmatched`/absent, never raw path metrics. |
| Do logs capture final status at the measuring hop? | Yes, when actually observed. |
| Are informational `100` and final `201` separated? | `100` is not treated as the upload's final outcome. |
| Are transport errors without final status separated? | No fabricated HTTP `500` or unexplained `status=0`. |
| Can you tell whether error/timeout came from gateway or origin? | Explicit source/observer and correlation. |
| Is proxy-specific `499` separated from standard HTTP statuses? | Yes; not treated as a standard status received by clients. |
| Are request body bytes measured accurately? | Not confused with `Content-Length` or `$request_length`. |
| Are response body bytes measured accurately? | Not substituted with `Content-Length`. |
| Are total response bytes distinguished from body bytes? | Accounts for headers/framing/transport overhead. |
| Are `HEAD`/`204`/`304` treated properly as 0 body bytes? | Metadata length is not counted as egress. |
| Does `206` separate slice bytes from representation total? | Proper `Content-Range` semantics applied. |
| Does `416` separate `bytes */N` from error body? | Total `N` is not counted as error response bytes. |
| Are compression/decompression scoped clearly? | Encoded and decoded bytes are not carelessly compared. |
| Do durations have explicit units? | `_ms`, `_seconds`, or instrument-defined unit. |
| Do durations have explicit start/end boundaries? | Controller, origin, gateway, client, and transfer completion stay distinct. |
| Is a monotonic clock used for intra-process elapsed time? | Cross-machine wall clocks are not subtracted carelessly. |
| Are TTFB and total duration separated? | Accurate measurement points; recognizes download body time. |
| Do histograms/percentiles fit SLOs? | Appropriate buckets; pod p95s are not averaged. |
| Are request rate and 4xx/5xx breakdowns tracked? | Segmented by route/method/observer reasonably. |
| Are client abort/transfer-incomplete metrics tracked? | Header-only `200` is not automatically treated as full success. |
| Are logs and traces correlated? | Request IDs and W3C trace context follow policy. |
| Are async/error dispatches counted once? | Lifecycle instrumentation is integration-tested. |
| Are response-caching wrappers avoided for large files? | Streaming byte counters or container/proxy metrics used instead. |
| Is Nginx `$request_length` known to include headers? | Not mislabeled as "upload bytes." |
| Is Nginx `$body_bytes_sent` known to exclude headers? | Used with exact Nginx scope. |
| Is `$request_time` verified to be in seconds? | Not confused with application milliseconds. |
| Are Micrometer/OpenTelemetry schema versions verified? | Do not assume identical metric names/tags across agents. |
| Have metric labels been cardinality-reviewed? | No raw URL, user ID, request ID, or filename labels. |
| Do logs enforce escaping, redaction, and size limits? | No log injection or secret leaks. |
| Are observability retention and RBAC defined? | Logs/traces accessible only to authorized roles. |
| Are failures before/after response commit tested? | Distinguishes HTTP status from transfer failure. |
| Are proxy timeouts and CDN caches tested? | Origin/gateway log differences are explainable. |
| Are client timings reconciled with ingress durations? | Handler timers are not treated as end-to-end UX. |
| Is the log/metric pipeline itself monitored? | Detects dropped logs, sampling, or stalled exporters. |

## Key Takeaways

**A useful HTTP record must state which hop recorded method, route/path, final status, byte counts, and duration, and with what exact semantics.** Route templates belong in metrics because they omit dynamic IDs; raw paths and queries risk unbounded cardinality and sensitive data leaks. Status logging must separate final responses from informational `1xx`, proxy-specific outcomes, and transport failures that produced no HTTP response at all.

**`Content-Length` is a declared size, not a counter of completed transfer bytes.** For HEAD/`304`, responses carry no body; for `206`, responses carry only a slice; with gzip, chunking, and HTTP/2 frames, byte counts shift per layer. Measure actual bytes at a capable hop, and never assume a `200` response was fully received when the stream drops mid-transfer.

**Duration also depends on the observation point:** controller duration, gateway request time, TTFB, and client total time can differ widely yet all be accurate. Use logs for individual requests, metrics for rate/error/latency distributions, and traces to connect hops; keep units, percentiles, and sampling policies explicit. Instrumentation must **preserve streaming behavior**, avoid leaking tokens/PII, and avoid unbounded metric labels.

**References:** RFC 9110 (*HTTP Semantics*: methods, status codes, conditional requests, Range/Content-Range, content metadata); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 9530 (*Digest Fields*); W3C Trace Context; W3C Server Timing; Nginx access-log variable documentation; Spring MVC/Spring Boot Actuator/Micrometer documentation; and OpenTelemetry Semantic Conventions. Always verify against your **exact framework, proxy, instrumentation version, and measurement points**.
