# HEAD: retrieving response metadata without receiving response content

**HEAD** is an HTTP method asking the server to return **the response information corresponding to a GET request**, but **without sending the content (response content/body)**. When you only need to know whether a resource is served, its content type, expected size, cache version, or redirect location, a client can use HEAD to avoid downloading the entire file or document.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. In the request-response journey, the URI identifies the resource, the method expresses intent, request headers describe client conditions/capabilities, while the status and response headers indicate how the server processed the request. HEAD clearly demonstrates that **an HTTP outcome does not live solely in the body**: the client still receives a status code and metadata even without downloading a representation.

After this lesson, you will be able to:

- Explain accurately the relationship between **GET** and **HEAD**, especially the meaning of `Content-Length` when there is no response body.
- Analyze HEAD responses including status code, `Content-Type`, `ETag`, `Last-Modified`, `Cache-Control`, `Location`, and `Vary`.
- Use HEAD to check metadata, assist caching, or detect redirects without drawing false conclusions about resource existence or downloadability.
- Distinguish HEAD from a GET with `Range` and from the pattern of "GET and then discard the body."
- Practice with `curl` and Java `HttpClient`, while distinguishing HTTP-layer errors from connection errors.

## 1. Core semantics: HEAD is GET without receiving response content

Under HTTP Semantics (RFC 9110), HEAD **is identical to GET** in its goal of requesting a resource representation, **except that the server must not send content in the response**. The server should send the same response headers that a corresponding GET would send under the same conditions; however, the server is allowed to omit certain headers that can only be determined after generating the content.

For example, for the same URI `https://static.example.com/downloads/guide.pdf`:

| Characteristic | `GET /downloads/guide.pdf` | `HEAD /downloads/guide.pdf` |
|---|---|---|
| Purpose | Read the file's representation | Read the corresponding response information |
| Status | Yes, e.g., `200 OK` | Yes, e.g., `200 OK` |
| Response headers | Yes | Yes, typically matching GET |
| Response body | Usually contains PDF content on `200` | **None**, even on `200` |
| `Content-Type` | May indicate `application/pdf` | May indicate `application/pdf` |
| `Content-Length` | May indicate the size of the GET content | If present, must reflect the size of the corresponding GET content |
| Suitable for | Downloading, reading, or processing the file | Inspecting metadata before deciding to download |

**Note on "corresponding":** When comparing HEAD and GET, you must use **the same URI, relevant request headers, and equivalent conditions**. For example, if GET receives a `gzip` version while HEAD receives an uncompressed version due to different `Accept-Encoding` values, the size values may differ without necessarily indicating a bug. The server may also modify the resource in the interval between the two requests.

Illustrative diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEAD /downloads/guide.pdf
    S-->>C: 200 OK + Content-Type + Content-Length + ETag (no body)
    Note over C: Decide whether downloading the file is needed
    C->>S: GET /downloads/guide.pdf
    S-->>C: 200 OK + headers + PDF content
```

HEAD does not replace GET when a program genuinely needs an image, HTML, JSON, PDF, or data to parse. HEAD only provides **information describing the response**, not the representation content itself.

## 2. Reading a HEAD request and response at the message level

HTTP/1.1 illustrative example:

```http
HEAD /downloads/guide.pdf HTTP/1.1
Host: static.example.com
Accept: application/pdf

```

A valid response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 12582912
ETag: "guide-v7"
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
Cache-Control: public, max-age=300
Accept-Ranges: bytes

```

In this example:

1. **`HEAD`** is the method; `/downloads/guide.pdf` is the request target; `Host` identifies the host in HTTP/1.1.
2. **`200 OK`** confirms the request was processed successfully; the client must not assume a PDF body will follow.
3. **`Content-Type: application/pdf`** indicates the media type of the corresponding representation.
4. **`Content-Length: 12582912`** describes the content size a corresponding GET would send if accurately provided; that is 12 MiB, **not 12 MiB just transmitted in the HEAD response**.
5. **`ETag`** and **`Last-Modified`** help identify the version/modification time to validate cache or inform download decisions.
6. **`Cache-Control`** defines the caching policy; **`Accept-Ranges`** advertises the Range unit supported by the server for applicable requests.

The blank line after the headers marks the **end of the HEAD response**. In HTTP/1.1, even if a server sends `Content-Length: 12582912` in a HEAD response, the client must still know there is no response content per HEAD semantics and must not wait to read 12 MiB. The server must terminate the header section properly so the client recognizes the end of the message.

### Why can HEAD still have a Content-Length greater than 0?

`Content-Length` is not simply "the number of bytes following the blank line in every response." For HEAD, the standard permits a server to send `Content-Length` **only if its value equals the number of octets of content that a corresponding GET would send**.

Comparison:

```text
GET  /downloads/guide.pdf → 200, Content-Length: 12582912, body: 12582912 bytes
HEAD /downloads/guide.pdf → 200, Content-Length: 12582912, body: 0 bytes
```

This is normal. Scenarios requiring caution:

- **Absence of `Content-Length` does not mean the file has size 0.** The server is allowed to omit this header, for example with dynamic content where a representation has not been generated.
- **`Content-Length: 0` is not mandatory for HEAD.** Do not replace it with 0 merely because HEAD sends no body.
- **Size can depend on the representation.** If the corresponding GET uses `Content-Encoding: gzip`, the length refers to the encoded representation content sent rather than necessarily the uncompressed file size.
- **The value can become stale.** After HEAD, the representation might change before a subsequent GET is processed; to detect changes, use an appropriate validator.

Other headers are likewise not guaranteed to appear in every HEAD response. RFC 9110 allows servers to omit fields whose values can only be determined when actually generating the content, such as certain metadata for dynamically generated content.

### Same meaning in HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 do not transmit a text request line like `HEAD /... HTTP/1.1`. They convey the method and URI through pseudo-headers, such as:

```text
:method = HEAD
:scheme = https
:authority = static.example.com
:path = /downloads/guide.pdf
```

HTTP/2 uses streams/frames over a TCP connection; HTTP/3 uses QUIC. A HEAD response still carries status and headers, **and contains no response content data**, regardless of differing framing or transport protocols. The absence of a body is **HTTP semantics**, not a client read failure.

## 3. Is HEAD safe, idempotent, and cacheable?

HEAD shares key properties with GET:

| Property | Does HEAD have this property? | Meaning |
|---|---|---|
| **Safe** | Yes | The client only asks to read metadata, not asking the server to change business state |
| **Idempotent** | Yes | Repeating the same HEAD does not accumulate business effects requested by the method |
| **Cacheable** | Yes, conditionally | HEAD responses can participate in caching, which does not mean every HEAD is always stored or reused |

The server can still write access logs, update statistical counters, or measure performance. Such side effects do not make HEAD lose its safe semantics, provided the client **does not request** a business state-changing action.

Conversely, an endpoint `HEAD /orders/9/confirm` that confirms an order just by being called is flawed design. Link checkers, monitors, and metadata crawlers can proactively send HEAD; such calls must never trigger a transaction.

Idempotent also does not mean metadata is always identical:

```text
09:00 HEAD /prices/today → ETag: "prices-v12"
09:10 HEAD /prices/today → ETag: "prices-v13"
```

The resource changed due to another operation; HEAD remains a read operation. When retrying due to network errors, still enforce timeouts, retry limits, and respect rate limits, because HEAD can trigger resource-intensive work on the server.

### Does a HEAD request have a body?

Similar to GET, **HTTP defines no general semantics for content in a HEAD request**. Clients should not generate a body for HEAD unless specifically agreed upon with the origin server; intermediaries may reject it or interpret it inconsistently. In normal applications, use URI/query and request headers to pass parameters needed to read metadata.

## 4. When is HEAD useful?

### 4.1. Checking metadata before downloading

Suppose an application needs to decide whether to download a large file:

```text
Step 1: HEAD /downloads/archive.zip
         200 OK
         Content-Length: 734003200
         Content-Type: application/zip
         ETag: "archive-v5"

Step 2: Application inspects size, file type, and version

Step 3: If data is needed → GET /downloads/archive.zip
```

In Step 1, the client avoids downloading 700 MiB of file content. However, HEAD does not by itself guarantee that GET will always succeed, or that the subsequent size will remain unchanged; the resource, access permissions, or content variant may change.

Other useful metadata: `Content-Disposition` suggests a download filename; `Last-Modified` indicates modification time; `ETag` helps detect versions; `Accept-Ranges` hints at partial-download capability. These are only useful if the server actually emits them.

### 4.2. Checking links/paths

A link checker can send HEAD to reduce data transfer. Results must be interpreted cautiously:

| HEAD result | What can be inferred | What cannot yet be concluded |
|---|---|---|
| `200 OK` | The server currently accepts HEAD for this URI | That GET content can be downloaded later or that the body has the expected format |
| `301`, `302`, `307`, `308` | A redirect exists | That the final destination exists and is accessible |
| `401`, `403` | Authentication is required or access is denied | That the resource definitely does not exist |
| `404 Not Found` | The server did not find or will not disclose the resource for this request | That GET necessarily returns 404 if the server implements HEAD improperly |
| `405 Method Not Allowed` | The server disallows HEAD at the target; often includes `Allow` | That the URI does not exist or that GET is also unsupported |
| DNS/TLS/timeout error | No valid HTTP response was received | That this is an HTTP status code |

If a server only supports GET or handles HEAD incorrectly, the tool can perform a **controlled fallback to GET**. To reduce load, use streaming and stop reading once sufficient information has been gathered. Do not assume a GET request with `Range` is guaranteed to download only a few bytes: the server can ignore Range and return the entire resource.

### 4.3. Tracking versions without re-downloading the whole resource

A client that has already downloaded a document can use HEAD to check if `ETag` or `Last-Modified` has changed. If the validator differs, the client considers a new GET. If it matches, not every caching condition is automatically satisfied: you must also evaluate `Cache-Control`, `Vary` variants, authentication info, and cache policy.

Strong validators are preferable when exact byte-matching is required. An `ETag` can be weak, of the form `W/"..."`, indicating semantic equivalence rather than guaranteed byte-for-byte identity; this matters for partial downloads or data reassembly.

### 4.4. Observing redirects, media types, and cache policies

HEAD lets you read `Location` on redirects, `Content-Type` when the server advertises the media type, and `Cache-Control` before deciding to send GET. However, clients that automatically follow redirects may only return the final status; to inspect intermediate hops, disable auto-redirect or use a tool that records the chain.

Do not treat HEAD as an absolute verification mechanism: reverse proxies, CDNs, authentication rules, or per-method handler logic can cause HEAD and GET results to diverge unexpectedly.

## 5. Reading HEAD response headers

| Header | Example | Meaning when seen in HEAD | Notes |
|---|---|---|---|
| `Content-Type` | `application/json` | Media type of the corresponding representation | Does not prove a JSON body was sent in HEAD |
| `Content-Length` | `1048576` | Size of corresponding GET content if provided by server | May be absent; not the number of bytes HEAD downloaded |
| `Content-Encoding` | `gzip` | Selected representation has content coding applied | Representation size may differ from uncompressed version |
| `Content-Language` | `vi` | Language of the representation | Can vary according to `Accept-Language` |
| `ETag` | `"file-v3"` | Validator of the representation | Can be strong or weak |
| `Last-Modified` | `Wed, 21 Oct 2015 07:28:00 GMT` | Modification timestamp announced by server | Does not fully replace a strong validator |
| `Cache-Control` | `private, max-age=120` | Rules for storing and reusing the response | Must consider status, auth, and applicable cache |
| `Vary` | `Accept-Encoding` | Indicates request headers that affect representation selection | Caches must match variants |
| `Location` | `/docs/new` | Target URI when server returns a redirect | Can be a relative URI |
| `Accept-Ranges` | `bytes` | Server advertises byte-range support | Does not make HEAD receive a body |
| `WWW-Authenticate` | `Bearer ...` | Authentication challenge info when appropriate, typically `401` | HEAD must still enforce access control |

**Headers only make sense in context.** For instance, `Content-Type` describes the representation type on GET; `Vary` explains how variants are chosen; `ETag` typically identifies a selected representation; `Cache-Control: no-cache` allows storing but requires revalidation before reuse, whereas `no-store` forbids storing under caching rules.

Pay attention to `Authorization`, cookies, or sensitive headers. HEAD sends no response body, yet **headers can still disclose information** such as document type, size, modification time, or accessibility. Therefore, servers must apply appropriate authentication and authorization checks just as for GET.

## 6. Content negotiation: "same URI" does not guarantee the same representation

Suppose an API supports both HTML and JSON at the same URI. The client sends:

```http
HEAD /reports/monthly HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip

```

The server may respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding
ETag: "report-json-vi-gzip-v4"

```

A subsequent GET with `Accept: text/html` or `Accept-Encoding: identity` can receive a different representation, a different `ETag`, and a different length. HEAD cannot by itself tell you the size of *all* representations at the same URI.

When comparing HEAD and GET, check:

1. **Same scheme, host, path, and query** of the URI.
2. **Same request headers determining representation**, especially `Accept`, `Accept-Language`, and `Accept-Encoding`.
3. **Same authentication and permission conditions** to avoid comparing public resource metadata with private content.
4. **Inspection timing** and validators, because resources can change over time.

`Vary` is an important directive so caches do not accidentally reuse metadata/language/format across clients. Do not blindly add every header to `Vary` if the server does not use them to select the representation.

## 7. Status codes: HEAD has a status, even without a body

HEAD statuses carry standard HTTP semantics; the difference is that **a HEAD response contains no content** in any case.

| Status | How to read when sending HEAD | Common handling |
|---|---|---|
| `200 OK` | Server accepts and can provide metadata for the target | Read response headers, do not look for a body |
| `204 No Content` | Request succeeded, response inherently has no content | Read appropriate headers |
| `301 Moved Permanently` / `308 Permanent Redirect` | New address is permanent | Inspect `Location` |
| `302 Found` / `307 Temporary Redirect` | Temporary redirect | Follow or handle redirect |
| `303 See Other` | Directed to another URI for retrieval | Inspect `Location` and client redirect rules |
| `304 Not Modified` | Cache validation condition succeeded meaning representation unchanged | Use stored metadata/representation per cache rules |
| `400 Bad Request` | Invalid request | Check URI and headers |
| `401 Unauthorized` | Missing or invalid authentication credentials | Check `WWW-Authenticate` and credentials |
| `403 Forbidden` | Server denies access | Check permissions/policies |
| `404 Not Found` | Server does not find or will not disclose resource at target | Check URI; compare with GET if suspecting broken HEAD handling |
| `405 Method Not Allowed` | Target does not support HEAD | Check `Allow`, consider GET fallback |
| `406 Not Acceptable` | No representation matches negotiation requirements | Check `Accept` and related headers |
| `429 Too Many Requests` | Rate limit exceeded | Slow down, handle `Retry-After` if present |
| `500` / `502` / `503` / `504` | Server or gateway error | Check logs, dependencies, bounded retry |

An error status like `404` or `500` **does not permit sending an error page in the body of a HEAD response**. The server may send metadata of the error representation, but the client must not expect to read an error message from the body. This is a practical difference when debugging a system that only includes error details inside the JSON response of a GET.

### HEAD redirects

Example:

```http
HEAD /docs/latest HTTP/1.1
Host: example.com

HTTP/1.1 302 Found
Location: /docs/v2

```

The application can continue with HEAD to the new URI if the client supports it and redirect policy permits. `307` and `308` require preserving the method when redirecting; `303` allows retrieving the resource at the other URI via GET or HEAD. How a client automatically handles each redirect type must be verified specifically, especially when the target URI switches to another domain or requires authentication.

HEAD does not follow redirects "for free": there are still additional connection/request-response round trips. Avoid redirect loops, limit redirect count, and verify credentials and destination hosts before forwarding.

## 8. Conditional HEAD, ETag, and relationship with the GET cache

Conditional requests apply to HEAD just like GET. For example, if the server previously returned `ETag: "guide-v7"`, the client sends:

```http
HEAD /downloads/guide.pdf HTTP/1.1
Host: static.example.com
If-None-Match: "guide-v7"

```

If the validator still matches the selected representation, the server can respond:

```http
HTTP/1.1 304 Not Modified
ETag: "guide-v7"
Cache-Control: public, max-age=300

```

`304` signals that stored data remains valid when conditions apply; a `304` response **has no body** by definition of the status code, even for GET. If the representation changed, the server typically returns `200` with new metadata; for HEAD, that response still has no body. Similarly, clients can use `If-Modified-Since` with `Last-Modified`, though `If-None-Match` takes precedence when both are present per HTTP rules.

**HEAD can help update a cache storing GET responses.** For example:

```mermaid
sequenceDiagram
    participant C as Cache or Client
    participant S as Origin
    Note over C: Holds old GET body and ETag "guide-v7"
    C->>S: HEAD /downloads/guide.pdf
    S-->>C: 200 OK + ETag "guide-v7" + metadata (no body)
    Note over C: Check validator/metadata and freshen GET cache if valid
    Note over C: If version differs, GET is needed for the new body
```

Under RFC 9111 caching rules, a HEAD response can help a cache freshen the metadata of a stored GET response when conditions match; if metadata shows the old body is no longer valid, the cache must not arbitrarily splice new headers onto the old body as if they were the same representation. This mechanism **differs** from `304`: a `200` HEAD response can also carry information to help validate a stored GET response.

Do not use HEAD to bypass cache security policies. For instance, `private` restricts shared caches; `no-store` forbids storing per policy; `no-cache` requires revalidation before reuse; responses involving `Authorization` have special rules for shared caches. Cache keys must account for `Vary` and URI, and must not mix data across different access privileges.

### Is HEAD sufficient to guarantee content has not changed?

Not in all cases. HEAD provides whatever validators the server chooses to send; some responses lack `ETag` or `Last-Modified`. Moreover, two requests returning identical results do not rule out changes occurring between requests. When exact byte-level data is required, use GET combined with appropriate validator/condition checks.

## 9. HEAD vs. Range: distinguishing "no body" from "partial body"

These two needs are very different:

- **HEAD:** fetches no content of any part, only reads response status/headers.
- **GET with `Range`:** requests a portion of a representation, such as the first bytes of a file. The response can be `206 Partial Content` **with an actual body**, or `200` if the server ignores Range.

Example using GET to download the first 1,024 bytes:

```http
GET /downloads/guide.pdf HTTP/1.1
Host: static.example.com
Range: bytes=0-1023

HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/12582912
Content-Length: 1024
Content-Type: application/pdf

...1024 bytes of content...
```

Under RFC 9110, **a server must ignore `Range` in non-GET requests**. Thus, `HEAD` with `Range: bytes=0-1023` is not a standard way to obtain `Content-Range` or inspect a byte slice. A `206` GET response with a body is not equivalent to a bodyless `200` HEAD response.

Do not confuse `Accept-Ranges: bytes` (advertising byte-range support) with `Range: bytes=...` (requesting a slice). To safely resume a download across multiple GET requests, use validators and `If-Range` when appropriate to avoid splicing slices from different versions.

## 10. Hands-on with curl

The `example.com` domains in examples are illustrative names and should not be assumed to provide these endpoints.

### Retrieving only status and headers with HEAD

```bash
# -I (or --head) genuinely uses the HEAD method
curl -I 'https://static.example.com/downloads/guide.pdf'

# View detailed HTTP exchange, set timeout
curl -v -I --max-time 10 \
  'https://static.example.com/downloads/guide.pdf'

# Observe the full redirect chain
curl -I -L --max-redirs 5 \
  'https://example.com/docs/latest'

# Test conditional HEAD against a known ETag
curl -I -H 'If-None-Match: "guide-v7"' \
  'https://static.example.com/downloads/guide.pdf'
```

Notes:

- **`curl -I` sends HEAD**. Meanwhile, **`curl -i` defaults to GET** and displays both response headers and body.
- Do not use `curl -X HEAD` instead of `-I` just to see headers; `-X` changes the method name but does not fully configure cURL's "do not expect a body" handling like HEAD mode does.
- In Windows PowerShell 5.1, use `curl.exe` to ensure you invoke real cURL rather than the `curl` alias. Line continuation characters depend on the shell, so each command can be written on one line.
- `curl -L` follows redirects automatically; to inspect intermediate responses, watch verbose output or printed headers for each hop.

### Comparison with GET and Range

```bash
# Standard GET: returns status, headers, and body
curl -i 'https://api.example.com/products/42'

# GET with Range; write received content to part.bin
curl -D - -o part.bin -r 0-1023 \
  'https://static.example.com/downloads/guide.pdf'
```

When using `-r`, check the status: `206` indicates the server applied Range; `200` may mean the server sent the full data into `part.bin`. Do not assume the output file is always 1,024 bytes without verifying status and headers.

## 11. Sending HEAD with Java HttpClient

In Java 11+, `java.net.http.HttpClient` lets you explicitly choose the HEAD method and require no request body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HeadExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://static.example.com/downloads/guide.pdf"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/pdf")
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
                response.headers().firstValue("Content-Type").orElse("(absent)"));
        System.out.println("Content-Length (corresponding GET): " +
                response.headers().firstValue("Content-Length").orElse("(unknown)"));
        System.out.println("ETag: " +
                response.headers().firstValue("ETag").orElse("(absent)"));
        System.out.println("Location: " +
                response.headers().firstValue("Location").orElse("(none)"));
    }
}
```

Code explanation:

1. **`method("HEAD", BodyPublishers.noBody())`** creates a HEAD request with no request body. Java `HttpRequest.Builder` has no convenience `.HEAD()` method like `.GET()`.
2. **`BodyHandlers.discarding()`** clearly expresses that the program does not need a response body; the result is typed as `HttpResponse<Void>`.
3. **`Redirect.NEVER`** lets you directly observe `3xx` responses and `Location` instead of only seeing the final result; choose a different policy when the application needs to follow redirects automatically.
4. **`firstValue(...).orElse(...)`** handles missing headers, especially `Content-Length`.

This example focuses on how to invoke the request and cannot run against the illustrative URI unless an origin serves that endpoint. In real integrations, handle `IOException`, `InterruptedException`, timeouts, retries, and authorization. If DNS, connection, or TLS fails before an HTTP response is received, `send(...)` may throw an exception: **in that case no HTTP status code exists** to inspect.

If you need content after inspecting HEAD, send a separate GET and process the body according to `Content-Type`; do not take data from HEAD's `response.body()`. For large files, use streaming on GET and enforce appropriate size/path limits.

## 12. Diagnosing unexpected HEAD results

| Symptom | Likely valid interpretation | Handling |
|---|---|---|
| `HEAD 200` and `Content-Length: 12582912`, yet no body | Standard behavior: header describes corresponding GET | Do not wait to read 12 MiB from HEAD |
| HEAD lacks `Content-Length` | Server did not supply size, possibly due to dynamic content | Treat size as unknown, do not assume 0 |
| HEAD returns `405` while GET returns `200` | Server does not support HEAD on that endpoint | Check `Allow`; use bounded GET fallback if needed |
| HEAD returns `404` while GET returns `200` | Possible implementation bug, routing mismatch, proxy issue, or differing auth rules | Compare with identical URI/headers, check origin, proxy, and logs |
| HEAD shows a different `ETag` than GET | Different representation, timing, or negotiation | Check `Vary`, `Accept-Encoding`, permissions, and version updates |
| HEAD sends `Range` but does not receive `206` | `Range` only applies to GET | Send GET with Range if bytes are needed |
| HEAD returns `304` and no body | Conditional request matched; `304` inherently has no body | Validate cache/validator, do not parse JSON |
| HEAD returns `302` yet app only sees `200` | Client may be auto-following redirects | Disable auto-redirect to inspect intermediate hops |
| HEAD returns `401`, GET includes JSON error message | HEAD sends no content even on errors | Read status/headers and check permissions |
| No status, only timeout/TLS error | No HTTP response received yet | Diagnose DNS, network, proxy, TLS, and timeouts |

When debugging, check in order:

1. **URL and method:** Are `HEAD`, scheme, host, path, and query correct? Did you confuse `curl -i` with `curl -I`?
2. **Connectivity:** Did DNS/TCP/QUIC, proxy, and TLS succeed? Without a response, do not label it `500`.
3. **Status and redirect chain:** Are there `3xx`, `Location`, `405`, or auth errors? Is the client auto-following redirects?
4. **Metadata:** Are the headers actually present? Understand `Content-Length` as corresponding GET size rather than bytes received by HEAD.
5. **Content negotiation:** Do `Accept`, `Accept-Language`, `Accept-Encoding`, `Vary`, and credentials match the GET being compared?
6. **Cache and version:** Are `ETag`, `Last-Modified`, `If-None-Match`, `Cache-Control`, or stale entries involved? Is the cache serving the wrong variant?
7. **Intermediary path:** Do CDN, reverse proxy, API gateway, and middleware forward HEAD properly and preserve required headers?

In browsers, JavaScript may encounter CORS restrictions when reading cross-origin responses; the absence of a HEAD body does not bypass CORS rules. Information about content type, size, or validators can still be sensitive; servers must check authorization before exposing metadata.

## 13. Self-check scenarios

**Scenario 1.** The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Length: 734003200

```

The client just sent HEAD. Did it download 700 MiB of the ZIP file?

*Answer:* No. `Content-Length`, if accurately provided, is the length of the corresponding GET content. A HEAD response has no body.

**Scenario 2.** A link checker receives `405 Method Not Allowed` from HEAD. Should it delete the link assuming the resource definitely does not exist?

*Answer:* No. `405` says the method is not allowed, not that the resource is absent. Inspect `Allow` and consider a controlled GET fallback.

**Scenario 3.** A client runs HEAD with `Accept-Encoding: gzip` and reads `Content-Length: 10240`, while GET with `Accept-Encoding: identity` receives 40000 bytes. Is the server definitely violating the spec?

*Answer:* No. The two requests may select representations with different encodings. Compare negotiation headers and `Vary`, and ensure equivalent comparison conditions.

**Scenario 4.** A client sends `HEAD /movie.mp4` with `Range: bytes=0-1023` to download the first 1,024 bytes, but receives no data slice. Why?

*Answer:* HEAD receives no response content. `Range` only applies to GET under HTTP Semantics; to fetch a byte slice, send GET with Range and check for `206`.

**Scenario 5.** A cache holds an old GET body with `ETag: "v1"`. A new HEAD returns `200` and `ETag: "v2"`. Can it keep the v1 body and just swap the headers to v2?

*Answer:* No. The new metadata no longer matches the validator of the old content. The cache must follow HEAD handling rules and fetch the new GET representation when needed, rather than mismatches across versions.

**Scenario 6.** A server restricts reading invoices via GET, yet lets anyone send HEAD and view `Content-Length`, `ETag`, and `Last-Modified`. Is that acceptable because HEAD is "safe" and thus needs no authentication?

*Answer:* No. Safe means the client is not requesting a business state change; it does not exempt authentication or security. Metadata can also be sensitive, so HEAD must enforce appropriate access control.

## 14. Key takeaways

**HEAD = retrieve the status and metadata of the corresponding GET response without receiving response content.** HEAD is safe, idempotent, and able to participate in caching; servers should return the headers corresponding to GET though they may omit fields determinable only when generating content. `Content-Length` can be greater than 0 even though HEAD has no body, because it expresses the size of the corresponding GET content.

When using HEAD, verify the full URI, representation variants, status, headers, caching, redirects, access control, and connection state. HEAD helps decide **whether to send a subsequent GET**; when you need actual bytes or need to confirm the real content, the client must still use GET and process the response according to its semantics.

### Standards for reference

- [RFC 9110 — HTTP Semantics, Section 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2): definition of the HEAD method, relationship with GET, and response content restrictions.
- [RFC 9110 — Section 8.6 Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6): requirements for `Content-Length` in HEAD responses.
- [RFC 9110 — Section 14.2 Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.2): applying `Range` to GET.
- [RFC 9111 — HTTP Caching, Section 4.3.5 Freshening Responses with HEAD](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.3.5): how HEAD contributes to validating/updating stored GET responses.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): representation of HTTP messages across protocol versions.
