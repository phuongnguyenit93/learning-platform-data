# HEAD and Retrieving Metadata Without Fetching the Response Body

## 1. Why Does an API Need HEAD When GET Already Exists?

In integrated systems, sometimes an application only needs to know **whether a resource exists, whether it has changed, what data type it is, or how large it is** before deciding to download the content. If a PDF file is several hundred MB, calling GET to fetch the entire file just to check its size wastes bandwidth and prolongs response time.

HTTP defines the **HEAD** method to request information about a resource's representation similar to GET, except **the server does not send the response body**. This method helps two systems agree on a metadata-checking step before a data-fetching step, while preserving the meaning of the resource URL.

For example, a document management service provides a ready PDF report. A client wants to check its size, content type, and version before downloading:

```http
HEAD /v1/reports/report_204/file HTTP/1.1
Host: api.example.test
Accept: application/pdf
Authorization: Bearer <access_token>
```

The server can respond:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 245760
ETag: "report-204-v3"
Last-Modified: Wed, 25 Nov 2026 09:00:00 GMT
Cache-Control: private, max-age=60
```

After the blank line ending the headers, **no PDF content bytes are sent**. If the client proceeds to call GET for the same resource under equivalent conditions, it can receive the PDF file; `Content-Length: 245760` in the HEAD response describes the number of content bytes that **the corresponding GET would send**, not the number of body bytes that HEAD transmitted.

HEAD supports thinking about API design as a **communication contract between systems**: the contract must clearly state method semantics, access permissions, headers, status codes, caching, and reliability. It is not merely replacing `GET` with `HEAD` on a URL.

**Lesson objectives:**

- Explain HEAD, safety (*safe*), idempotency (*idempotent*), and differences from GET.
- Read metadata headers accurately, especially `Content-Length`, `Content-Type`, `ETag`, and `Last-Modified`.
- Design HEAD → GET flows, conditional HEAD, authorization, and caching for an integration API.
- Detect HEAD implementations with incorrect semantics or unintended business effects.
- Evaluate the benefits and limitations of HEAD regarding bandwidth, performance, reliability, and compatibility.

## 2. Exact Semantics of HEAD

According to **HTTP Semantics (RFC 9110)**, HEAD has the same semantics as GET, with one mandatory difference: **the server MUST NOT send content in a HEAD response**. HEAD is used to retrieve metadata of the selected representation without transferring that representation over the network. Typically, the server **SHOULD send the same header fields** as the corresponding GET response; the server may omit certain fields if their values can only be determined when actually generating GET content.

### HEAD and GET refer to the same resource

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

GET might receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60

{"id":"p_204","name":"Insulated Bottle","price":249000}
```

The same URL with HEAD:

```http
HEAD /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server might receive and respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

Both requests access the product resource; GET brings back the JSON, while HEAD only brings back the status and headers. In this example, the server does not provide `Content-Length` because the JSON length might only be determined while generating the content. **The absence of `Content-Length` does not mean the resource is empty**.

When comparing HEAD with GET, you must keep **the same URL, representation-selection headers, authentication credentials, and access conditions**. Two calls at different times may receive different ETags or statuses because the data changed between calls; that is not necessarily a HEAD semantics bug.

### HEAD is safe and idempotent

- **Safe:** The client calls HEAD to inspect metadata, not requesting to create an order, modify inventory, pay, send an email, or change business state.
- **Idempotent:** Calling the same HEAD multiple times does not request creating new state-changing effects. Header values can still differ if another actor modified the resource.
- **Cacheable:** HEAD responses can be cached according to HTTP rules when permitted; the specific policy also depends on status code, headers, authentication method, and cache type.

The server can still write access logs, metrics, or traces when serving HEAD. Such operational logging does not turn HEAD into a business-modifying request. However, if `HEAD /v1/orders/o_10` transitions an order to a `VIEWED` state that affects workflow, or generates an invoice, the endpoint has deviated from the method's purpose.

### Response body is always absent, even on error

Not only `200 OK`, but `404 Not Found`, `401 Unauthorized`, and `500 Internal Server Error` responses to HEAD must also **have no response body**. Therefore, the client should not expect an error JSON accompanying HEAD as when using GET. Instead, the client reads the status code and headers (`WWW-Authenticate`, `Retry-After`, `Location` if present) and decides how to handle it.

Distinction:

| Scenario | HTTP Response Content | Meaning |
|---|---|---|
| `GET` returns `200` | Headers and normally a representation body | Read data. |
| `HEAD` returns `200` | Headers, **no body** | Read representation metadata. |
| `HEAD` returns `404` | Headers, **no body** | Resource not found or hidden by policy. |
| Conditional `HEAD` returns `304` | Headers, **no body** | Representation has not changed per the sent condition. |
| `OPTIONS` | Information about communication options for a resource or server | Not a substitute for HEAD to retrieve representation metadata. |

## 3. Reading and Designing Metadata Headers

HEAD is effective when the API contract publishes the meaning of returned headers. Not every header always appears, and some representation-related headers depend on how the server negotiates content.

| Header | What Can Be Inferred | What to Avoid Inferring |
|---|---|---|
| `Content-Type` | Media type of the selected representation, e.g., `application/pdf`, `application/json` | Does not guarantee the body was downloaded or JSON parsed successfully. |
| `Content-Length` | If validly sent, number of octets of content **the corresponding GET would send** | Must not be interpreted as HEAD's body having that many bytes; missing header does not mean size 0. |
| `Content-Encoding` | Selected content coding, such as `gzip` | Do not assume `Content-Length` is the size before decompression. |
| `ETag` | Validator identifying the representation version per HTTP rules | Not a business ID or timestamp; should not parse the string to guess content. |
| `Last-Modified` | Last modification time published by the server for the representation | Does not guarantee millisecond precision or replace ETag in all cases. |
| `Cache-Control` | Conditions under which caches can store and reuse the response | Does not mean content is always fresh or always safe to public-cache. |
| `Vary` | Request headers used when selecting a representation variant | Do not use metadata from one language/encoding for another variant. |
| `Accept-Ranges` | Server advertises support for byte-range GET requests | Does not mean HEAD itself returns `206 Partial Content`. |
| `Content-Disposition` | Hint for display mode or downloaded filename | Does not guarantee a server-sent filename is safe to use directly as a file save path. |

### Key point: HEAD `Content-Length` differs from HEAD body size

A common misconception is: "Since HEAD has no body, `Content-Length` must be 0." This understanding is wrong. `Content-Length` in HEAD, if sent by the server, must correspond **exactly to the number of content bytes that would be sent if the equivalent request were made with GET**. For example, for an uncompressed PDF document, `Content-Length: 245760` indicates that the selected GET would send 245,760 content bytes; HEAD itself does not send that content.

In practice, the length value may not be available before generating data, such as a dynamically aggregated JSON report. The server can **omit `Content-Length`**, rather than providing an estimate or an inaccurate 0. For content with `Content-Encoding: gzip`, the length if present is measured on the encoded representation transmitted over HTTP; it is not identical to the decompressed byte count. When a CDN has multiple variants via `Accept-Encoding` or `Accept-Language`, the client should send the same negotiation conditions for HEAD and GET if it wants to compare metadata.

### `ETag` and `Last-Modified` are version-checking metadata

If the resource changes, the server may change the ETag and/or `Last-Modified` time. Clients should not treat `ETag` as an incrementing version string or a hash that can be analyzed by business logic: HTTP treats a validator as a server-provided opaque value. There can be strong/weak ETags (e.g., `W/"product-v7"`); each type has its own comparison rules. For cache change checking, prefer protocol validators over arbitrarily comparing JSON fields.

## 4. HEAD Flows in Integration

A practical flow for downloading documents might work as follows:

```mermaid
sequenceDiagram
    participant C as Integrated App
    participant A as Document API
    C->>A: HEAD /v1/reports/report_204/file
    A-->>C: 200 + ETag, Content-Length, Content-Type (no body)
    Note over C: Check permissions, file type, size limit
    alt Needs download or version changed
        C->>A: GET /v1/reports/report_204/file
        A-->>C: 200 + PDF content
    else No download needed
        Note over C: Keep valid cached copy
    end
```

The client can decide not to download if the size exceeds the receiving system's quota, the format is unsupported, or the validator matches a stored copy. If content is needed, the client performs GET. However, note that the resource **can change between HEAD and GET**: the size or ETag observed in HEAD is not a version-locking transaction. When consistency matters, check the validator of the actual GET received, or use conditional requests such as `If-Match`/`If-None-Match` with agreed semantics.

### Use GET directly when the goal is to fetch data

HEAD is not a substitute for GET to find the total number of orders if the API does not expose that number via headers. If `GET /v1/orders` returns `{ "items": [...], "total": 127 }` in JSON while HEAD has no corresponding metadata field, HEAD **cannot** give the client the `total` value in the same way. Design must decide clearly which metadata truly needs to be exposed via headers, whether it is consistent with GET data, and whether computing that metadata is expensive.

A quick selection table:

| Need | Usually Suitable Method | Reason |
|---|---|---|
| Read an order's contents | GET | Needs the JSON body. |
| Check file type and size before downloading | HEAD (if API supports it) | Avoids transferring unnecessary content. |
| Check version of a stored report copy | HEAD with ETag or conditional GET | Read validator or revalidate cache. |
| Download part of a file | GET with `Range` if supported | `Range` is defined for GET; do not use HEAD to retrieve byte ranges. |
| Get list of supported methods | OPTIONS or contract docs/`Allow` | HEAD is not defined for listing methods. |
| Change order status, send notification | Appropriate write-semantics method, such as POST/PATCH | HEAD is a safe method. |

## 5. Conditional HEAD and Caching

A data-sync application might already hold a product copy with ETag `"product-p_204-v7"`. To check whether the representation still matches that validator without re-downloading JSON, it can send:

```http
HEAD /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-p_204-v7"
```

If the representation has not changed, the server can respond:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

If it has changed, the server returns `200 OK` with the new version's metadata, **still without sending a body**:

```http
HTTP/1.1 200 OK
ETag: "product-p_204-v8"
Content-Type: application/json
Cache-Control: public, max-age=60
```

At this point, the client needs GET if it wants the new JSON. `304` means the HTTP condition confirmed the representation has not changed in that request's context, not a promise that data will never change.

Another option is **conditional GET** with `If-None-Match`: when unchanged, receive `304` and download no body; when changed, receive `200` with the new body right away. If the system wants the content immediately upon update, conditional GET can avoid an extra HEAD → GET round trip. If it only needs to check metadata or wants to decide whether to download based on size, HEAD is more advantageous.

### How can caches use HEAD information?

HEAD responses can be stored according to HTTP caching rules. In addition, a cache can use HEAD information to **refresh metadata or invalidate a stored GET entry** when validator and length comparison conditions match caching rules. Do not assume a cache can construct a new GET body from HEAD alone, because **HEAD provides no body**. When content has changed, the client or cache still needs GET to retrieve the new copy.

For personalized content, headers like `Cache-Control: private` or `no-store` must be chosen according to security requirements. In particular, metadata itself can be sensitive: an ETag, filename, size, or last-modified timestamp can reveal information about a resource. Do not use `public` caching for identity-dependent content without proper isolation mechanisms and HTTP rules.

## 6. Status Codes and Compatibility

Like GET, HEAD uses HTTP status codes to report outcomes. The biggest difference is that the client must handle success or failure **without depending on a response body**.

| Status | Typical Meaning with HEAD | Client Reaction |
|---|---|---|
| `200 OK` | Resource has a retrievable representation; returns metadata | Read headers, evaluate whether GET is needed. |
| `301`/`302`/`307`/`308` | Resource is redirected | Check `Location`, authentication, and redirect policy; ensure client continues using the appropriate method. |
| `304 Not Modified` | `If-None-Match` or `If-Modified-Since` condition is met | Can reuse a valid cached copy per cache rules. |
| `400 Bad Request` | Malformed request, header, or query | Fix request, do not retry verbatim. |
| `401 Unauthorized` | Missing or invalid credentials | Handle authentication; inspect `WWW-Authenticate` if provided. |
| `403 Forbidden` | Not permitted to access | Check permissions, do not probe resources. |
| `404 Not Found` | Resource not found or not disclosed | Do not conclude for certain the resource does not exist at the business layer. |
| `405 Method Not Allowed` | Resource may exist but does not support HEAD | Check `Allow` header and API docs; may use GET if permitted and data is truly needed. |
| `429 Too Many Requests` | Rate limit exceeded | Reduce frequency, respect `Retry-After` if present. |
| `500`/`503` | System error or service unavailable | Retry with limits, backoff, and appropriate timeout. |

According to HTTP, general-purpose servers must support GET and HEAD. Even so, a specific application, routing library, or API gateway may return `405` if HEAD is not configured for the resource, or `501` if the server does not recognize/implement the method. Do not assume every existing GET endpoint already runs HEAD accurately; **HEAD support must be specified and tested in the API contract**.

In multi-component systems, a common bug is `GET /v1/products/p_204` returning `200`, while `HEAD /v1/products/p_204` returns `404` because the router or middleware only registered GET. This case should be checked and handled in router/gateway configuration if the API intends to support HEAD. Conversely, when HEAD is not officially supported, clients should not assume that repeatedly sending HEAD will create that support.

## 7. Security, Performance, and Reliability

### HEAD must also be authenticated and authorized

Having no body does not mean there is no sensitive data. Consider `/v1/customers/c_50/contracts/latest`: merely returning `200` instead of `404`, along with `Content-Length` or `Last-Modified`, can reveal that the contract exists and was recently modified. Therefore, HEAD must be subject to the **same authentication and resource-level authorization policies** as the corresponding GET.

Some design practices:

1. Protect the transport channel with HTTPS and check object read permissions before disclosing metadata.
2. Do not place access tokens in the URL or query string; prefer standard authentication mechanisms in headers.
3. Apply cache policies appropriate for private data; verify how CDNs and reverse proxies handle authorization headers.
4. Set rate limits and guard against overly expensive queries, even when the request transfers no content.
5. Limit metadata disclosure beyond what is intentionally defined in the integration contract.

### HEAD is not guaranteed to be cheap on CPU

HEAD usually saves **response bandwidth**, but does not guarantee saving backend computation time. For example, if a framework runs the entire GET logic to generate a heavy report and merely drops the body before sending, the client avoids downloading data yet the backend still performed the expensive work. If metadata can be fetched quickly from a document management table, the HEAD implementation should read that metadata directly. Conversely, never skip authorization checks or silently return stale metadata just to cut cost.

In distributed systems, metadata can change between two requests; HEAD does not create a snapshot or lock data. If a CDN, replica, or origin system has synchronization lag, expectations about metadata **freshness** must be published. For sensitive transactions such as payments or inventory confirmation, HEAD data is purely observational; the transaction execution step must still check conditions at the authoritative business source.

### Retries and monitoring

HEAD is safe/idempotent so it can be retried after transient connection errors with **timeouts, bounded attempts, backoff, and jitter**. Do not retry infinitely or retry `400`/`401`/`403` errors verbatim. Link-checking and monitoring applications can use HEAD if the API supports it, but a HEAD `200` only confirms the metadata access path is working; it does not prove that order creation or all downstream dependencies are healthy.

## 8. Implementation Pitfalls and Testing Rules

| Wrong Understanding/Implementation | Practical Problem | How to Handle |
|---|---|---|
| "HEAD must return `Content-Length: 0`." | A value of 0 misdescribes the GET representation if content is non-empty. | Send the exact length of the corresponding GET content when known; if unknown, omit the header. |
| "HEAD can return `{}` or a small error JSON." | Violates the no-response-body requirement; can cause HTTP clients to misread message boundaries. | Do not send a body with any HEAD status code. |
| "HEAD skips permission checks because it returns no data." | Metadata can still leak resource information. | Apply authn/authz and cache policies just as with GET. |
| "Adding HEAD is free because no JSON is transmitted." | Backend may still generate the full JSON before discarding the body. | Fetch metadata efficiently if possible and measure actual cost. |
| "Every HEAD returns the same headers as GET." | Some fields are only determined during content generation, data may change, and variants exist. | Ensure consistency under identical conditions; document optional fields. |
| "HEAD is how you fetch part of a file with `Range`." | The `Range` header is defined for GET; servers must ignore it for other methods. | Use GET with `Range` when a byte range is needed. |
| "If HEAD returns `200`, the next GET will always download that exact version." | The resource can change between the two requests. | Check the GET validator, and use conditional requests if needed. |
| "Missing `Content-Length` means the file is 0 bytes." | Many dynamic responses do not know the size beforehand. | Treat the size as unknown, or use GET when exact size is needed. |

### Using `curl` to test a HEAD endpoint

Against an authorized test environment:

```bash
# Send HEAD; curl prints response headers
curl -I --max-time 10 \
  -H 'Accept: application/pdf' \
  'https://api.example.test/v1/reports/report_204/file'
```

If the API requires authentication, supply credentials through the test environment's secure mechanism, such as an `Authorization` header managed by a secret tool. Avoid inserting real tokens into commands recorded in shell history. `curl -I` performs HEAD; using `curl -X HEAD` is not equivalent in client body-handling behavior in all situations. When redirects occur, check carefully how the client follows redirects and whether the method is preserved; `-L` can be used if policy allows.

To test conditional requests, use the received ETag:

```bash
curl -I --max-time 10 \
  -H 'If-None-Match: "report-204-v3"' \
  'https://api.example.test/v1/reports/report_204/file'
```

Contract checks to perform on a protected endpoint in a test environment:

1. **Successful HEAD:** appropriate status, no response body; metadata aligns meaningfully with GET for the same URL and representation-selection headers.
2. **Non-existent or unauthorized HEAD:** appropriate status (`404`, `401`, `403` depending on policy), no response body, and no unauthorized metadata leak.
3. **Conditional HEAD:** matching ETag yields `304` when the server applies the condition; non-matching ETag yields the appropriate response still with no body.
4. **Representation variants:** check `Accept`, `Accept-Encoding`, `Vary`, `Content-Encoding`, and consistency of `Content-Length` if sent.
5. **GET/HEAD on the same resource:** compare results under stable conditions; verify no business side effect is created simply by calling HEAD multiple times.
6. **Performance and reliability:** test size limits, timeouts, rate limits, and evaluate server-side processing cost if HEAD is called frequently.

## 9. Scenario Exercise: Syncing Partner Product Profiles

An e-commerce marketplace syncs product images and profiles from a supplier's API. The partner has two endpoints:

```text
A. GET  /v1/products/p_204/image
B. HEAD /v1/products/p_204/image
```

Business requirements: the application only re-downloads the image when it changes, does not download images over 5 MB, and must respect the supplier's access permissions. Sample response for B:

```http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Content-Length: 3850291
ETag: "p_204-image-v9"
Cache-Control: private, max-age=60
```

**Questions:** (1) What can the application conclude from response B? (2) If it already has an image with ETag `"p_204-image-v9"`, is it mandatory to call GET? (3) What if the `Content-Length` header is absent? (4) What happens if the image changes between HEAD and GET?

**Suggested answers:**

- **(1)** The selected representation is `image/jpeg`; if `Content-Length` is valid, the corresponding GET image is roughly 3.85 million bytes and under the problem's 5 MB threshold (the contract must specify MB vs. MiB). ETag allows version comparison. HEAD has transferred zero image bytes.
- **(2)** If the stored image copy is valid and the validator matches, the application does not have to re-download; when cache revalidation is needed, conditional HEAD or conditional GET can be used. The decision must consider cache expiration and representation variants.
- **(3)** Do not conclude the image is empty; the system must choose between a bounded download, enforcing size limits while streaming GET, or using separate metadata if provided by the contract. Do not bypass safety limits just because the header is missing.
- **(4)** HEAD does not lock the version. GET may return a new ETag and size; the client must re-check metadata on the actually received response and enforce the download limit. HTTP preconditions can be added to avoid accepting the wrong version when consistency is required.

## 10. Summary

**HEAD is a request to read a resource's metadata with GET semantics without retrieving the response body.** It is safe, idempotent, and often useful when checking file type, size, version, or access status before downloading data. However, its primary benefit is avoiding body transmission; HEAD does not by itself guarantee cheap backend processing, always-fresh metadata, or that the resource will not change before the next GET.

In an integration API contract, clearly state whether an endpoint supports HEAD, which headers are provided, authentication/authorization rules, caching, status codes, processing limits, and version verification. **Never return a body for HEAD under any circumstances**, and do not use HEAD for operations that cause business state changes.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (GET/HEAD methods, headers, conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching, revalidation, and refreshing stored entries with HEAD).
