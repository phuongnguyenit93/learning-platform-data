# Caching, Revalidation, and Reducing Transferred Content

In an HTTP request–response journey, a fast request does not necessarily mean the server has to resend the entire dataset. If a browser, application, or intermediate cache already has a representation of a resource, HTTP can **reuse a fresh copy**, **ask the server whether the old copy has changed (revalidation)**, or **transfer only the bytes that are actually needed**. These are three important mechanisms that reduce latency, bandwidth, and server load while preserving data semantics.

For example, an application loads an 800 KB JavaScript file and calls a 50 KB catalog API on every page load. A JavaScript file with a hash in its filename that does not change between releases can be served directly from cache. A catalog that changes over time can be cached short-term; when it expires, the client sends a conditional check and only receives a **304 Not Modified** response if the data has not changed. Even when new content must be downloaded, response compression also reduces the number of bytes transferred over the network.

## 1. Learning Objectives and Big Picture

After this lesson, you will be able to:

- Distinguish between browser cache, shared cache (proxy/CDN), and origin server; explain cache keys, freshness lifetime, and why a response is or is not reused.
- Read the **Cache-Control**, **Expires**, **Age**, **ETag**, **Last-Modified**, **If-None-Match**, **If-Modified-Since**, and **Vary** headers in an HTTP exchange.
- Distinguish a **cache hit**, **successful revalidation (304)**, and **re-downloading content (200)**.
- Choose how to reduce transferred data: caching, body compression, requesting a byte range, or appropriate payload design.
- Spot common pitfalls such as caching private data by mistake, misusing **no-cache**, missing **Vary**, or confusing **Content-Encoding** with **Transfer-Encoding**.

Reading a resource can pass through multiple layers:

~~~text
Client (browser / application)
  | 1. Suitable fresh copy available? -> use immediately, no network call
  v
Intermediate cache (proxy / CDN)
  | 2. Suitable fresh copy available? -> serve from cache
  v
Origin server
     3. Return 200 + content, or 304 if conditional check confirms old copy is still valid
~~~

Caching can avoid a network round trip altogether. If revalidation is required, it can still save most of the body size; however, a network request and wait time still occur.

## 2. What Does an HTTP Cache Store and Reuse?

A **cache** stores an HTTP response to serve subsequent requests when reuse conditions are satisfied. A cache entry typically consists of the status, relevant headers, the response body, and timing metadata.

Two types must be carefully distinguished:

| Cache Type | Who Uses It? | Examples | What to Watch Out For |
|---|---|---|---|
| **Private cache** | A single user or a single client | Browser cache | May store client-specific resources if policy allows. |
| **Shared cache** | Multiple clients | Reverse proxy, CDN, organizational proxy | Must prevent reusing a response containing one user's private data for another user. |

A **cache key** is at minimum tied to the target URI and appropriate method; the cache must also consider fields indicated by **Vary** along with response selection rules. Therefore, two requests to the same path do not necessarily share the same cache entry. The query string is part of the URI: **/items?page=1** and **/items?page=2** are not the same target resource.

Not every response can be stored arbitrarily. Caches must consider the method, status code, cache directives, authorization rules, and reusability. **GET** is the classic case; **HEAD** also has caching rules. Some status codes such as **200**, **301**, and **404** may be cached when rules are met; do not assume "only 200 is cached" or "every GET is cached". A response to a request containing **Authorization** is restricted from reuse in a shared cache, except where permitted by HTTP rules. Personalized responses should carry explicit policies rather than expecting caches to infer sensitive data on their own.

### Fresh, Stale, and Revalidation

- **Fresh**: the cache entry is still within the allowed reuse period; the cache can serve the content without asking the origin.
- **Stale**: the freshness lifetime has elapsed; normally the cache must revalidate or fetch a new response, unless rules allow serving a stale copy.
- **Revalidation**: the cache puts the stored copy's validator into a conditional request. The origin returns **304** if that copy is still valid, or a new response (typically **200**) if it has changed.

A **stale** entry is not necessarily different from the latest content. "Stale" refers to the **cache's trust window**, whereas "changed" refers to the **actual state of the resource**. Revalidation determines that difference.

## 3. Cache-Control Headers

**Cache-Control** is the primary way for origins and clients to describe storage and reuse policies. For example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
ETag: "style-7e4c"

/* CSS content */
~~~

Commonly used directives:

| Directive | Practical Meaning |
|---|---|
| **max-age=60** | Maximum freshness lifetime is 60 seconds, measured by the age of the response; not "60 seconds from each time it is read from cache". |
| **s-maxage=300** | In a shared cache, use a 300-second freshness lifetime, overriding **max-age** or **Expires** for that cache. |
| **public** | Allows a shared cache to store the response when other conditions are met; by itself it does not guarantee a cache hit. |
| **private** | A shared cache must not store the response; a private cache may store it if no other directive forbids it. |
| **no-store** | Caches must not store the request/response within the directive's scope; suitable when sensitive data storage must be restricted. |
| **no-cache** | **May be stored**, but must not be reused without validating with the origin. Its name is often confused with **no-store**. |
| **must-revalidate** | Once an entry is stale, the cache must validate before reusing it according to applicable rules; must not arbitrarily serve a stale copy. |
| **immutable** | Indicates the content does not change during its freshness lifetime, useful for versioned or hashed URLs. |
| **stale-while-revalidate=30** | If supported by the cache, may temporarily serve stale content within the allowed window while revalidating. |
| **stale-if-error=60** | If supported by the cache, may temporarily serve a stale copy within limits when encountering corresponding origin/network errors. |

Extensions such as **stale-while-revalidate** and **stale-if-error** depend on support by each cache; you cannot assume every client and CDN handles them identically.

The **Expires** header specifies the freshness expiration timestamp in HTTP date-time format, for example:

~~~http
Date: Sun, 29 Nov 2026 10:00:00 GMT
Expires: Sun, 29 Nov 2026 10:05:00 GMT
~~~

When **Cache-Control: max-age** is also present, **max-age** takes precedence over **Expires**. The **Age** header added or updated by an intermediate cache indicates the estimated age of the response in seconds; **Date**, **Age**, and stored time all affect how long a response remains fresh. You should not compute freshness solely from the browser's local clock.

### Choosing Policies Based on Resource Characteristics

**Static resources with hashed filenames**: when content changes, the URL also changes, so they can be cached long-term.

~~~http
GET /assets/app.7e4c19.js HTTP/1.1
Host: static.example.com

HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: text/javascript
ETag: "7e4c19"
~~~

**Public data that changes periodically**: can use short freshness and revalidation. A shared cache may keep it longer than a private cache if that fits update requirements.

~~~http
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-v12"
~~~

**Account data, shopping carts, sensitive information**: should actively restrict storage. For data you do not want cached at all, use:

~~~http
Cache-Control: private, no-store
~~~

Note: **private** alone still allows a private cache to store it; **no-store** instructs caches not to store it. **Set-Cookie** by itself is not a mechanism that guarantees a shared cache will not store a response. For personal content, set explicit cache policies and verify CDN/proxy configuration.

## 4. ETag, Last-Modified, and Conditional Requests

When a cache entry becomes stale, a client can ask: "I have this version; has it changed?". HTTP solves this with **validators**.

### 4.1. ETag and If-None-Match

An **ETag** identifies a version of a resource representation issued by the server. The client stores the ETag along with the received content; when it needs to revalidate with GET, it sends **If-None-Match**.

**First request — receiving content:**

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
ETag: "catalog-v12"
Content-Type: application/json

{"version":12,"items":[{"id":1,"name":"Book"}]}
~~~

**After freshness expires — revalidating:**

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: public, max-age=60
ETag: "catalog-v12"
~~~

In this example, the origin confirms the copy matching the ETag has not changed. The **304 response contains no content body**. The cache updates appropriate metadata and uses the stored body to serve the request; thus the user still sees the JSON even though the origin did not resend the JSON. If the content has changed, the origin typically sends **200 OK** with the new body and ETag.

There are two forms of ETag:

- **Strong ETag**, e.g., **"catalog-v12"**: used for strong comparison of a representation; suitable when byte-for-byte equivalence must be guaranteed, such as byte-range checks.
- **Weak ETag**, e.g., **W/"catalog-v12"**: indicates two representations are semantically equivalent even though their bytes may differ. Can be used for GET revalidation with **If-None-Match**, but cannot replace a strong validator in scenarios requiring exact byte matching.

An ETag is an **opaque** value to the client: do not infer that it is a checksum, modification time, or sequential version. If compression produces representations with different bytes, each representation's strong ETag must reflect that difference.

### 4.2. Last-Modified and If-Modified-Since

The origin may also provide the last modification timestamp:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 08:30:00 GMT
Cache-Control: public, max-age=60
~~~

When revalidating:

~~~http
GET /docs/http HTTP/1.1
Host: docs.example.com
If-Modified-Since: Fri, 27 Nov 2026 08:30:00 GMT
~~~

If there have been no changes since that time, the origin can return **304**. **Last-Modified** has limited time resolution (usually to the second), so it may fail to distinguish closely spaced updates or encounter clock issues. **ETag** is usually the preferred validator when properly supported by the server.

If the client sends both **If-None-Match** and **If-Modified-Since**, **If-None-Match** takes precedence under HTTP semantics. **If-Match** and status **412 Precondition Failed** serve a different class of conditional problems, such as preventing overwriting a modified version; do not confuse them with the GET **304** flow.

### 4.3. Distinguishing 200, 304, and Cache Hits

| Scenario | Network Exchange | Resource Body Sent from Origin? | Meaning |
|---|---|---|---|
| Cache has a valid fresh copy | May require no request to origin | No | Saves both a round trip to origin and bandwidth. |
| Cache stale, validator still matches | Conditional GET → **304** | No | Costs one check and headers, but avoids resending the body. |
| Cache lacks a matching entry or resource changed | GET → **200** | Yes | Transfers the new representation and updates cache if allowed. |
| Need a slice of content | GET + **Range** → **206** if accepted | Only requested range | Useful for resuming downloads or seeking in large content. |

**304 does not mean "no response"**. It is a real HTTP response with a status line and headers, just no body. **304 also differs from 204 No Content**: **204** indicates an operation succeeded with no content to return, whereas **304** confirms the condition to reuse an existing representation.

### 4.4. Cache Decision Flow

~~~mermaid
flowchart TD
    A["Client needs to GET a resource"] --> B{"Does cache have a suitable, usable entry?"}
    B -- "No" --> C["Send GET to origin"]
    C --> D["Receive new response, usually 200"]
    B -- "Yes" --> E{"Is entry still fresh?"}
    E -- "Yes" --> F["Use cached copy immediately"]
    E -- "No" --> G{"Has validator?"}
    G -- "No" --> C
    G -- "Yes" --> H["GET with If-None-Match or If-Modified-Since"]
    H --> I{"What does origin return?"}
    I -- "304" --> J["Update metadata, use stored body"]
    I -- "200 or other response" --> K["Handle new response per HTTP"]
~~~

The diagram shows the typical flow; directives allowing stale responses, error handling, or special cache policies may alter certain branches.

## 5. Vary and Content Negotiation: Avoiding Caching the Wrong Variant

The same URI can have multiple **representations** depending on request headers. For example, a server supports gzip, Brotli, or uncompressed bodies, or returns content by language.

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
Accept-Language: vi
Accept-Encoding: br, gzip

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: br
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300
~~~

**Vary** informs caches that when looking up cached entries, the corresponding request header fields must be checked. A cache must not mistakenly serve a Vietnamese Brotli version to a request that does not support Brotli or is requesting a different representation. **Vary: Accept-Encoding** is especially important when compressed and uncompressed variants coexist.

**Content negotiation** is the process of selecting a representation based on headers such as **Accept**, **Accept-Language**, and **Accept-Encoding**. **Vary** describes those selection dimensions to caches; it **does not generate** multiple variants itself and **does not replace** access control.

You should not rely on **Vary: Authorization** as the sole mechanism to protect per-user data; **private/no-store** policies or shared-cache storage controls remain essential. **Vary: \*** indicates that a cached response cannot be selected for reuse by a subsequent request via normal header matching.

## 6. Reducing Bytes with Response Compression

Caching reduces how often a body must be sent; **compression** reduces the body size when it still has to be sent. The client advertises acceptable content codings via **Accept-Encoding**. The server chooses a supported coding and reports it via **Content-Encoding**.

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
Accept-Encoding: br, gzip

HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 2140

[2140 bytes of gzip-compressed JSON]
~~~

If an initially ~10 KB JSON payload compresses to 2.1 KB, the body bytes transferred drop significantly. **Content-Length**, when present, describes the size of the body transmitted in that encoded representation; it should not be read as the size of the JSON after decompression.

Points to remember:

- **gzip** and **br (Brotli)** are typically useful for HTML, CSS, JavaScript, JSON, XML, and text content. Actual results depend on content type, size, and configuration.
- JPEG, PNG, MP4, and many binary formats are already compressed; compressing them again may yield little benefit and waste CPU.
- For very small payloads, processing/metadata overhead can make the benefit negligible. Measure actual size and latency.
- **Content-Encoding** indicates the representation's encoding (e.g., gzip). **Transfer-Encoding: chunked** in HTTP/1.1 is solely a transport framing mechanism, not gzip, and does not exist in the same way in HTTP/2 or HTTP/3.
- If the client does not accept a particular encoding, the server must not arbitrarily send the body in that encoding. Quality values **q** in **Accept-Encoding** describe preference/acceptance levels.

HTTP/2 uses **HPACK** and HTTP/3 uses **QPACK** to compress **header fields**, reducing header overhead across exchanges. This is a different mechanism from gzip/Brotli compressing the **body**. HTTP/2 and HTTP/3 multiplexing of multiple streams over one connection can reduce waiting/setup costs in many scenarios, but they do not replace Cache-Control, validators, or Content-Encoding.

## 7. Downloading Only Needed Parts with Range

For large files such as video or download packages, a client may only need a byte slice or need to resume an interrupted download. HTTP supports **Range** and **206 Partial Content** responses.

~~~http
GET /files/archive.bin HTTP/1.1
Host: download.example.com
Range: bytes=0-999

HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-999/1000000
Content-Length: 1000
Content-Type: application/octet-stream

[first 1000 bytes of the file]
~~~

Here the resource is 1,000,000 bytes long; the server sends only the 1,000 bytes from offset 0 through 999 (inclusive at both ends). The **Accept-Ranges: bytes** header signals that the server supports byte ranges, but clients must still handle cases where a server ignores Range and returns **200** with the full content. If the range is not satisfiable, **416 Range Not Satisfiable** may be returned.

When resuming content that may change, **If-Range** with a **strong ETag** or eligible modification date helps avoid splicing segments from two different versions. If the validator does not match, the server typically sends the full representation via **200** instead of a **206** slice. Range applies to bytes of the selected representation; when **Content-Encoding** is used, pay special attention to the fact that byte ranges apply to the encoded form.

You do not need Range to optimize every small API. It is appropriate when a client genuinely needs part of a large representation; pagination, field selection, and API design are application-layer decisions.

## 8. Combining Caching, Compression, and Payload Design

These techniques help in different situations:

| Technique | Primary Savings | Trade-off / Limitation |
|---|---|---|
| **Fresh cache hit** | Avoids redownloading body and usually avoids round trip to origin | Requires a freshness policy aligned with staleness tolerance. |
| **Revalidation with 304** | Avoids resending body if version unchanged | Still incurs a request, response headers, and network round trip. |
| **gzip/br compression** | Fewer body bytes when fetching new content | Costs CPU and is only effective on suitable content. |
| **Range / 206** | Downloads only needed byte ranges | Must handle versions, ranges, ordering, and server support. |
| **Lean payload / pagination** | Avoids generating and transmitting unnecessary data | Requires clear API design, data contracts, and client behavior. |

A sensible setup can combine multiple mechanisms at once: hashed image and JS URLs cached long-term; public data APIs returning ETag and allowing short-term caching; JSON/HTML compressed when appropriate; long lists paginated; large downloads supporting Range.

**There is no single optimal max-age for every endpoint.** Balance three criteria: how often the data changes, how much staleness the client tolerates, and the cost of calling the origin. If the business requires seeing changes immediately, use a short freshness policy or a dedicated invalidation/update mechanism instead of arbitrarily increasing cache lifetimes.

### When Data Is Updated

When processing state-changing methods such as **POST**, **PUT**, **PATCH**, and **DELETE**, HTTP caching defines rules to invalidate related responses for the target URI under specified conditions. However, a write operation **does not guarantee that every cache/CDN across the system immediately deletes all related entries**. For CDNs, you may need versioned URLs, provider-specific purge/invalidation, or intentionally short TTLs for frequently changing data.

A common mistake is updating a product while the listing API stays cached for a long time. If the list endpoint and individual product endpoint are different URIs, you cannot assume an update request to an individual product will invalidate every aggregate list. Dependencies and invalidation strategies must be designed explicitly.

## 9. Reading Responses and Inspecting with Tools

Browsers typically include a **Network** tab in Developer Tools. When analyzing, observe the URL, method, status, transferred/resource sizes, timing, and request/response headers. A response displaying a body in the tool UI despite a **304** status may be content assembled by the browser from cache; distinguish content already held at the client from bytes actually sent over the network.

Example **curl** commands (illustrative syntax for POSIX shells; on older Windows PowerShell you may need **curl.exe** and adjusted quoting):

~~~bash
# Inspect headers returned by the server for HEAD (HEAD receives no response body).
curl -I https://example.com/assets/app.js

# Inspect headers and body of GET, advertising support for compressed content.
curl -i --compressed https://example.com/api/catalog

# Explicitly send a validator obtained from a previous response.
curl -i -H 'If-None-Match: "catalog-v12"' https://example.com/api/catalog

# Test a byte range (if supported by the server).
curl -i -H 'Range: bytes=0-999' https://example.com/files/archive.bin
~~~

Results depend on the endpoint's actual policy and content: a conditional command **does not guarantee receiving 304** if the ETag no longer matches, the origin does not apply validators, or the endpoint does not support them. **HEAD** is useful for viewing headers but does not fully substitute for observing GET responses, as servers/caches may handle the two methods differently.

When measuring, compare at least three runs: initial load (cold), reload while fresh (warm), and reload when stale with a validator. Record **requests reaching the origin**, **latency**, **actual bytes transferred**, and **data freshness**; looking only at sizes shown in the tool can lead to wrong conclusions.

### Common Diagnostic Scenarios

| Symptom | Likely Causes to Check | Next Steps |
|---|---|---|
| Browser always redownloads full body | **no-store**, TTL of 0, missing validator, or cache not permitted to store | Inspect Cache-Control, response status, request policy, and actual cache rules. |
| Network request sent every time even when response unchanged | **no-cache** or entry is stale, requiring revalidation | If business logic allows, use an appropriate **max-age** to reduce round trips. |
| Stale content served longer than expected | **s-maxage**, **Age**, CDN TTL, stale directives allowed, or invalidation not triggered | Inspect each cache layer and actual freshness rules. |
| One user receives another user's data | Shared cache storing private content or cache key missing distinguishing dimensions | Check **private/no-store**, Authorization/cookies, shared cache config, and access control. |
| Wrong language or compression representation received | Missing **Vary** or incorrect cache key | Return **Vary** with proper negotiation headers; test multiple request variants. |
| Sent If-None-Match but still got 200 | Validator mismatch, representation changed, or origin does not handle conditionals | Compare ETag, encoding, URL, and actual content; 200 may be valid behavior. |
| Response is 304 yet user still sees content | Client uses stored body after origin confirmation | Inspect cache entry and updated headers; this is normal behavior. |

**Be careful when testing:** DevTools has a **Disable cache** option, hard-reload modes, or interfering extensions; these can make test requests behave differently from normal users. Document the environment and cache mode when measuring.

## 10. Practical Scenario

A bookstore site has three groups of resources:

1. **/assets/main.ab12cd.js** only changes when a new version is released. Choose **Cache-Control: public, max-age=31536000, immutable** and change the URL when content changes. Users do not have to redownload the old file on subsequent visits.
2. **/api/books?category=java** is a public catalog updated every few minutes. You can set **Cache-Control: public, max-age=30, s-maxage=120**, return an **ETag**, and support **If-None-Match**. Clients or CDNs reuse the fresh copy; when stale, they can get **304** if data is unchanged. The exact TTL depends on real freshness targets.
3. **/api/me/orders** contains per-user orders. Use **Cache-Control: private, no-store** if storage and shared caching must be avoided. Compressing JSON when appropriate **does not** replace cache protection and access control.

If the catalog API has 100,000 rows, **304 only saves bandwidth when data has not changed**. When data changes and 200 must be returned, pagination or field filtering is still needed to avoid oversized payloads. If a large file is partially downloaded, **Range** is more useful than resending the entire file. Choose mechanisms based on real access patterns, not just header names.

## 11. Self-Check

**Question 1.** A response returns **Cache-Control: no-cache** and **ETag: "v3"**. Can the client store the body? Can it reuse it directly next time without asking the server?

**Answer:** It may store it if other rules allow, but it must not reuse it without validation. The client can send **If-None-Match: "v3"**; if it still matches, it will receive **304**.

**Question 2.** A client first downloads a 600 KB resource. Five minutes later, the client revalidates and receives **304 Not Modified**. How many body bytes of the resource did the origin send back in the 304 response?

**Answer:** **0 body bytes**; there is still the cost of the request and response headers. The client uses the body from its own cache.

**Question 3.** A CDN caches an endpoint with **Cache-Control: public, max-age=20, s-maxage=90**. What freshness lifetimes apply to a private cache and a shared cache?

**Answer:** According to the respective directives, a private cache uses **max-age=20** seconds; a shared cache uses **s-maxage=90** seconds. Effective response age also depends on **Age** and freshness rules, rather than resetting to zero on every cache read.

**Question 4.** A server returns Vietnamese when the request has **Accept-Language: vi** and English when it is **en**. What should the server declare so caches pick the right version?

**Answer:** **Vary: Accept-Language**; if compression options also vary, add **Accept-Encoding** as appropriate. For private resources, proper cache protection policies are still required.

**Question 5.** One response has **Content-Encoding: gzip**, while another HTTP/1.1 response has **Transfer-Encoding: chunked**. Do these two headers serve the same purpose?

**Answer:** No. **gzip** is representation body encoding/compression; **chunked** is a message framing mechanism in HTTP/1.1. They operate at two different layers.

## References

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): storage rules, freshness, stale handling, revalidation, and shared caches.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, validators, Content-Encoding, Vary, Range, and status codes.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate and stale-if-error.
- [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246): meaning of immutable.

**Takeaway:** Fresh cache hits avoid sending requests to the origin; revalidation checks the stored copy and can return **304 with no body**; compression and Range reduce bytes when data still needs to be transferred. To optimize properly, always read cache policies alongside status codes, validators, Vary, body encoding, and the privacy characteristics of the resource.
