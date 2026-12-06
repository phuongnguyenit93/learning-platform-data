# HTTP caching and its latency and load-reduction benefits

When a user opens a product page, the browser may load the logo, CSS, JavaScript, and data from the server. On the next visit, some content **does not need to be re-downloaded from the origin**: the browser uses stored data, or a CDN edge returns a response from a cache closer to the user. That mechanism is called **HTTP caching**.

HTTP caching is not merely a trick of “keeping files in RAM to go faster.” It is part of **HTTP protocol semantics**, based on URL, method, status code, response headers, request conditions, response age, and revalidation rules with the server. Correct caching **reduces wait time, reduces bandwidth, and reduces the number of requests the origin must process**. Incorrect caching can cause stale data, display the wrong content across users, or mask new system changes.

This lesson belongs to the **Caching** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. We will connect HTTP caching to the entire request–response journey: URLs as the basis for resource identification; GET/HEAD and other methods having different cacheability; `200`/`304` carrying different meanings; `Cache-Control`, `ETag`, `Vary`, and `Age` governing the use of stored data; HTTP/1.1, HTTP/2, and HTTP/3 affecting the transport path without changing caching principles. The focus is **mechanisms and latency/load-reduction benefits**, accompanied by measurement examples and safe configurations.

## 1. Learning objectives and foundational concepts

After this lesson, you can:

1. Explain **cache HIT**, **cache MISS**, **fresh**, **stale**, **revalidation**, **cache key**, and **origin server**.
2. Distinguish **browser/private cache** from **shared cache** such as reverse proxies/CDNs and from application/database caches.
3. Read key response headers: `Cache-Control`, `ETag`, `Last-Modified`, `Expires`, `Date`, `Age`, `Vary`.
4. Distinguish `max-age`, `s-maxage`, `public`, `private`, `no-cache`, `no-store`, and the meaning of `304 Not Modified`.
5. Analyze why caching can reduce **RTT, TTFB, bytes transferred over the network, CPU, DB queries, and upstream traffic**, yet is not always faster.
6. Observe responses and conditional requests yourself with `curl`; understand the limits when testing caching with Java `HttpClient` or when no actual cache is present.
7. Recognize bugs such as cross-user caching, stale data, incomplete cache keys, cache stampede, and cache poisoning.

### 1.1. What is a cache?

An **HTTP cache** is a component that stores cacheable HTTP responses and uses them to satisfy subsequent requests **according to HTTP caching rules**.

It typically stores together:

- **Representation/content**: HTML, CSS, JSON, images, binary files, or related data.
- **Response metadata**: status code, headers, validators, receipt time, and information used to compute age/freshness.
- **Lookup information**: URI/method and the request headers specified by `Vary` to distinguish variants.

Example request:

```http
GET /assets/app.6b72a1.js HTTP/1.1
Host: static.example.com
Accept-Encoding: gzip, br

```

A response might be:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Content-Encoding: br
Cache-Control: public, max-age=31536000, immutable
ETag: "asset-6b72a1"
Vary: Accept-Encoding

...JavaScript content after Brotli encoding...
```

The snippet above illustrates the message, omitting `Content-Length`/chunked framing. When the filename includes a content hash and the content truly does not change, allowing long-term caching is usually reasonable. If you change the file's bytes while keeping the same URL and long TTL, users may continue using the old version.

### 1.2. Easily confused terms

| Term | Meaning | Should not be misunderstood as |
| --- | --- | --- |
| **Origin** | Authoritative server/tier generating the representation in the architecture under consideration. | Necessarily the machine receiving the direct TCP connection from the browser. |
| **Cache HIT** | The cache has a matching stored response and can use it to satisfy the request under applicable rules. | Every HIT having zero network traffic (a CDN HIT still has client–CDN traffic). |
| **Cache MISS** | The cache has no usable response for that request. | The origin certainly being slow or the request having failed. |
| **Fresh response** | A stored response that can still be used per its freshness lifetime without revalidating. | Data being guaranteed unchanged in the real world. |
| **Stale response** | The stored response's age exceeds the applicable freshness limit. | Having to be returned immediately or being permanently unusable. |
| **Validation/revalidation** | Asking the server via a conditional request whether a cached representation is still valid. | Re-downloading the entire content. |
| **Cache key** | Information used to determine which request matches a stored response. | Path only, ignoring host/query/`Vary`. |
| **Eviction** | The cache removes an entry due to quota/policy/resource pressure. | The entry definitely having expired its TTL. |

A **fresh** entry can still be evicted from the cache when capacity runs out. A **stale** response can be revalidated with `304` and continue to be used without re-downloading the body. These are different phenomena.

## 2. Where can a cache sit in the HTTP journey?

There can be multiple cache layers for the same URL:

```mermaid
flowchart LR
    U["User"] --> B["Browser HTTP cache"]
    B -->|"MISS or needs revalidate"| E["CDN edge / shared cache"]
    E -->|"MISS or needs revalidate"| G["Gateway / reverse proxy"]
    G -->|"forward if needed"| O["Origin application"]
    O --> DB[("Database")]
    B -. "HIT: served at browser" .-> U
    E -. "HIT: served at edge, no origin call" .-> B
```

At each hop, we must distinguish **caches of HTTP responses** from other caching mechanisms.

### 2.1. Browser/private cache

A browser can keep responses in a memory/disk cache, usually following HTTP policies and browser security isolation mechanisms. For example, `GET /assets/logo.svg` is loaded from the server the first time, and the next time is retrieved from the cache without a new network HTTP request if the entry is still fresh and matches.

- Reduces or eliminates **network RTT** when using a local response.
- Saves bytes downloaded to the device.
- Directly reduces load on CDN and origin when revalidation is not needed.
- Affected by reload semantics, cache partitioning, storage pressure, privacy, and browser behavior.

**`Cache-Control: private` does not mean “keep data secret via encryption.”** It is a directive that the response is intended for a private cache and **must not be stored in a shared cache**. Sensitive data still requires TLS, authentication, authorization, and device controls.

### 2.2. Shared cache: CDN, forward cache, and reverse proxy

A **shared cache** serves multiple users, such as a CDN edge or a caching reverse proxy.

- The browser may still have to connect to the CDN and receive the response body over the network.
- However, the CDN **does not need to call the origin** on a fresh HIT.
- Different clients can receive the same public representation according to policy.
- The origin reduces request counts, DB queries, response serialization, upstream TLS/connection work, and egress bandwidth.
- A shared cache must be especially careful with `Authorization`, `Cookie`, personal data, and `Vary`.

### 2.3. Application cache differs from HTTP cache

An application can cache SQL/Redis data or in-memory objects to speed up handlers, yet **HTTP requests can still reach the origin** and the origin returns `200` because the application found the data in Redis.

| Mechanism | Can skip requests to origin? | What does it store? |
| --- | --- | --- |
| Browser HTTP cache HIT | Yes, at the browser–network hop | HTTP response/representation |
| CDN shared HTTP cache HIT | Yes, at the CDN–origin hop; browser still asks CDN | HTTP response/representation |
| Reverse proxy cache HIT | Yes, at the proxy–app hop | HTTP response/representation |
| Application in-memory/Redis cache HIT | Usually **does not** skip HTTP requests to app | Application/query/result data |
| Database buffer cache | Does not replace HTTP requests by itself | Database pages/index data |

**Service worker cache** or browser offline APIs are separate mechanisms that can intercept fetch. They can satisfy requests per application logic, but they are not synonymous with an automatic HTTP cache and not every HTTP caching rule applies identically.

### 2.4. HTTP version does not decide whether a response is cached

HTTP/1.1, HTTP/2, and HTTP/3 can all carry **the same response semantics** regarding freshness/validation:

- HTTP/1.1 uses a status line, text headers, `Content-Length`/chunked.
- HTTP/2 uses `:status`, HEADERS/DATA frames over TCP/TLS, and HPACK for headers.
- HTTP/3 uses `:status`, HEADERS/DATA over QUIC streams, QPACK for headers.

HTTP/2/3 multiplexing or QUIC can make network requests faster, **yet it is still not as good as avoiding sending a request when the browser already has a valid fresh response**. A cache HIT at the CDN still requires client–edge network traffic, whereas a browser HIT may need no new network request at all.

## 3. Lifecycle of a response in a cache: MISS → HIT → stale → revalidation

A response typically goes through the following logical states:

```mermaid
flowchart TD
    A["Client GET URL"] --> B{"Cache has matching stored response?"}
    B -- "No" --> C["MISS: send to origin/next hop"]
    C --> D["Receive response and evaluate cacheability"]
    D --> E["Store if policy/capability allows"]
    E --> F["Return response to client"]
    B -- "Yes" --> G{"Entry still fresh?"}
    G -- "Yes" --> H["HIT: use cached representation"]
    G -- "Stale" --> I{"Can serve stale per policy?"}
    I -- "Yes, when permitted" --> J["Serve stale / revalidate per applicable mechanism"]
    I -- "No" --> K["Send conditional request if validator exists"]
    K --> L{"Response from origin"}
    L -- "304 Not Modified" --> M["Update metadata, reuse old body"]
    L -- "200 or other status" --> N["Process new response per HTTP semantics"]
```

**Freshness** and **validation** are two distinct ideas:

- **Freshness:** “The stored response is still within the period allowed for reuse without asking the origin.”
- **Validation:** “The stored response is stale or requires revalidation; ask the origin whether the cached representation is still valid.”

### 3.1. First time: MISS

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN cache
    participant O as Origin
    C->>E: GET /catalog
    E->>E: MISS
    E->>O: GET /catalog
    O-->>E: 200 OK + Cache-Control: public, max-age=120
    E->>E: Store response if eligible
    E-->>C: 200 OK + representation
```

This time the origin must process the request. Whether the response is stored depends on method, status, policy, authentication, cache key, capacity, and each cache's rules.

### 3.2. Calling again while fresh: HIT

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN cache
    participant O as Origin
    C->>E: GET /catalog
    E->>E: Fresh HIT
    E-->>C: 200 OK + cached representation
    Note over E,O: No origin request sent this time
```

**From the client's perspective**, HTTP `200` can still appear. **From the origin's perspective**, the second GET does not generate a new request. However, if **the browser already HIT its local cache**, there might **not even be a GET to the CDN**, unlike the CDN HIT diagram above.

### 3.3. When an entry becomes stale

Suppose `Cache-Control: max-age=120`. When the response is no longer fresh according to its calculated age, the cache typically needs to:

- **Revalidate** if a validator exists and policy permits.
- **Re-fetch** the full representation if it cannot validate, or if the response has changed.
- **Serve stale** only in cases and limits permitted by HTTP semantics/extension directives, such as `stale-while-revalidate` configuration; do not return every expired entry by default.

**An expired TTL does not force the cache to delete the entry immediately**, and **a cache entry still sitting on disk does not mean it is allowed to be used immediately**. Storage retention must be distinguished from freshness lifetime.

## 4. Cache-Control: the main controller of HTTP caching

`Cache-Control` is the header used to convey **cache directives**. Response directives are primarily sent by the authoritative server/intermediary; request directives are sent by the client to express how a cache should handle the request.

### 4.1. Key response directives

| Response directive | Practical meaning | Usage example |
| --- | --- | --- |
| `public` | Allows a shared cache to store the response when remaining conditions are met. Does not guarantee the data is safe to be public. | Static assets or public representations. |
| `private` | Intended only for a private cache; must not be stored by a shared cache. | Personal pages/JSON, if caching on the user's device is still allowed. |
| `no-store` | An HTTP-compliant cache must not store the response (or use it to satisfy another request). | Highly sensitive info, wanting no HTTP cache copy. |
| `no-cache` | May be stored, but **must revalidate with the origin** before using the stored response for a subsequent request. | Content that may change, wanting to save the body when unchanged. |
| `max-age=N` | Maximum freshness lifetime of N seconds per age calculation rules. | `max-age=120` for infrequently changing data. |
| `s-maxage=N` | Freshness specifically for a **shared cache**, taking precedence over `max-age` in shared caches per applicable rules. | CDN keeps data 10 minutes, browser only 1 minute. |
| `must-revalidate` | Once stale, must not be reused without successful validation per rules. | Data that must not be served past freshness expiration. |
| `proxy-revalidate` | Similar stale restriction, but applies to shared caches. | Revalidation policy at proxies. |
| `no-transform` | Intermediaries must not transform the content per directive semantics. | Content requiring the representation to remain intact. |
| `immutable` | Extension indicating a fresh representation will not change during its freshness lifetime. | Assets with a content hash in the URL. |
| `stale-while-revalidate=N` | Extension allowing serving stale up to a window while revalidating per policy when supported and not forbidden by other directives. | Public content prioritizing low latency. |
| `stale-if-error=N` | Extension allowing serving stale within limits when upstream encounters eligible errors, if supported by the cache and permitted by policy. | Maintaining readability of public content during temporary origin errors. |

Some directives are part of core HTTP caching standards, while others are **extensions** supported differently by browsers/CDNs/proxies. Do not assume every cache enforces `immutable`, `stale-while-revalidate`, or `stale-if-error` identically; check the documentation of the exact platform you use.

**Important note:** `no-cache` **does not mean “do not store.”** The “do not store” semantics belong to `no-store`. Even `no-store` is an instruction for compliant HTTP caches, not a promise that malicious proxies, logs, browser history, OS swap, backups, or client code will keep no copy whatsoever.

### 4.2. Examples of three common policies

**A. Asset with a content hash in the URL**

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
ETag: "style-74a9"

...CSS...
```

Only makes sense when the asset `/assets/style.74a9.css` **does not have its bytes changed while keeping the same URL**. When CSS is updated, the build system creates a new name and HTML references the new name. Long-term caching is a risk if the server can change the content at an old URL.

**B. Public JSON with short browser cache, longer CDN cache**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=600
ETag: "catalog-v42"
Vary: Accept-Language

{"version":42,"items":[]}
```

A private cache can treat freshness as 60 seconds; a shared cache can apply `s-maxage=600` seconds if eligible. `ETag` enables revalidation when needed. `Vary: Accept-Language` helps avoid sending the wrong language to a request with a different header.

**C. Sensitive personal data**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountBalance":"..."}
```

In contexts requiring strict privacy, `no-store` is one part of the protection policy. It does not replace HTTPS and authorization, and it does not prevent application code from storing data in the wrong place.

### 4.3. `private`, `public`, and `Authorization`

A shared cache must obey storage/reuse restrictions for **requests containing `Authorization`**. There are certain response directives that permit shared caching in properly designed cases, but **do not casually add `public` to personal JSON just to boost hit ratio**.

For example, an endpoint `GET /v1/profile` returning content by bearer token:

```http
GET /v1/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>

```

A safe response usually needs a **non-shared-cache** policy, such as `Cache-Control: private` or `no-store` depending on data requirements. If server-side caching is used, cache keys and user/tenant boundaries must be controlled separately. **`Vary: Authorization` does not by itself replace safe design for authenticated data**, especially when other headers/credentials are involved.

**`Set-Cookie` does not automatically make every response “forbidden to cache under HTTP.”** If a response contains cookies and personal data, an explicit policy like `private`/`no-store` is required; do not rely on assuming caches will automatically guess sensitive content.

### 4.4. Request Cache-Control differs from response Cache-Control

A client can send:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache

```

In a **request**, `no-cache` tells caches not to satisfy the request with a stored response without successful validation. This is a way to ask for a freshness check while **still being able to receive `304 Not Modified` when the representation has not changed**, without necessarily re-downloading the entire JSON.

`Cache-Control: max-age=0` on a request usually makes a cache avoid using a stored response older than 0 seconds, yet it is **not strictly identical** to every behavior of `no-cache` in all situations. Browsers may set different headers on reload/force reload; inspect the actual request in DevTools.

### 4.5. `Expires`, `Date`, and `Age`

HTTP also supports:

- **`Date`**: message creation time in HTTP-date format, used to help calculate response age.
- **`Expires`**: the time when freshness expires when no higher-precedence directive such as `max-age` is present.
- **`Age`**: estimated age of the response known to the cache, in **seconds**, used in calculating current age at downstream caches.

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Age: 35
Content-Type: application/json

{"items":[]}
```

If a cache returns a response with `Age: 35`, **do not assume there are still a full 120 seconds of freshness starting from when the client receives it**. The response already has an estimated age, so remaining freshness may be smaller. In practice, calculating `current_age` considers `Date`, `Age`, transport delay, and resident time; do not substitute a single manual subtraction for cache rules.

When `max-age` is valid and applicable, it takes corresponding precedence over `Expires` in freshness calculation. Systems should not emit conflicting directives and hope every cache picks the same one.

## 5. Cache key, Vary, and content negotiation

To reuse a response, a cache must determine **which stored response matches the current request**. Looking only at `path` is not enough.

### 5.1. Primary cache key typically includes URI and method

Two requests:

```http
GET /products?page=1 HTTP/1.1
Host: api.example.com

```

and

```http
GET /products?page=2 HTTP/1.1
Host: api.example.com

```

must not arbitrarily return the same body if the page differs. Likewise, different scheme/host/port values can be different origins. Cache implementations may also have normalization rules and custom cache keys, but **they must preserve differences that affect the representation and access rights**.

An illustrative cache key looks like:

```text
primary = (method, scheme, host, port, path, query)
secondary = request header fields named by the response's Vary
```

This is a conceptual model for learning, not a mandatory description of every cache's internal data structure. According to HTTP, **target URI and method** are fundamental to stored response selection; `Vary` participates in distinguishing variants. A URL fragment `#section` **is not sent in the HTTP request target** and is not an independent server-side variant of the representation.

### 5.2. What does `Vary` solve?

Suppose the origin returns JSON by language:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=120
Vary: Accept-Language

{"title":"Danh mục"}
```

When another client calls with `Accept-Language: en`, the cache must recognize that the stored Vietnamese response **does not automatically match**. It can look for another variant or fetch/revalidate according to policy.

Request headers that commonly affect the representation:

| Request header | Kind of variant it can create | Appropriate Vary when origin selects by that field |
| --- | --- | --- |
| `Accept-Encoding` | gzip, br, uncompressed | `Vary: Accept-Encoding` |
| `Accept-Language` | vi, en, fr | `Vary: Accept-Language` |
| `Accept` | JSON, HTML, XML per contract | `Vary: Accept` |
| Custom fields affecting representation | Cacheable content variants | Must design cache key and Vary safely |

Not every response needs `Vary`. Using an overly broad or constantly changing `Vary` list can drive the hit ratio very low. **`Vary: *`** signals that a cache cannot use simple request header comparison to reuse that response under normal rules; it is not a way to create “a variant for every value.”

### 5.3. Content coding differs from HTTP/2/3 header compression

A response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept-Encoding

...gzip bytes...
```

`Content-Encoding: gzip` states that **the representation body has been compressed**. When `Content-Length` is present, it describes the bytes of the transferred content per the rules, usually **post-compression** bytes, not the decompressed JSON size.

**HPACK (HTTP/2) and QPACK (HTTP/3)** compress **header blocks on the wire**, not the JSON body, and do not replace `Vary: Accept-Encoding`. A CDN can serve the same resource over HTTP/3 to one client and HTTP/2 to another; HTTP version is not itself a request representation variant if the content does not depend on version.

### 5.4. Avoid using wrong URL/query as cache key

Risky examples:

- Omitting `tenantId` or user scope when caching JSON that differs per tenant.
- Dropping `?page=` or `?sort=` queries even though the server returns different data.
- Caching by the shared path `/api/me` without isolating users and without `private/no-store`.
- Failing to include language/encoding info in variant selection when the server returns different content for those headers.
- Putting raw access tokens into cache keys/logs without protection, leaking secrets.

**Optimizing hit ratio must never take precedence over correctness and security boundaries.** If an endpoint returns per-session data, it is better not to shared-cache it unless a dedicated, verified design is in place.

## 6. Conditional requests and `304 Not Modified`: saving bytes when cache is stale

When a cache holds an old representation and a **validator**, it can ask the origin whether that copy is still valid without requesting the whole body again.

### 6.1. ETag and `If-None-Match`

The origin previously returned:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"

{"version":42,"items":[]}
```

When revalidation is needed, the client/cache sends:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v42"

```

If the selected representation has not changed per the condition, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v42"
Cache-Control: public, max-age=60
Date: Sun, 29 Nov 2026 09:01:00 GMT

```

**`304` has no response content.** The cache continues using **the stored body**, updates response metadata per rules, and serves the user. **`304` is not “an error because the server forgot the JSON.”**

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog
    K->>K: Stored response stale, has ETag
    K->>O: GET + If-None-Match: "catalog-v42"
    O-->>K: 304 Not Modified + metadata
    K->>K: Revalidate, keep old body
    K-->>C: 200 OK + cached JSON
    Note over K,O: Full JSON not re-downloaded from origin
```

**Observations differ by hop:** Origin returns `304` to the CDN, yet the browser may receive a full `200` from the CDN. If the browser itself performs the conditional GET directly and handles the cache, DevTools may show `304` or a cached status depending on browser behavior. Never use a single status code in logs to conclude the entire path's behavior.

### 6.2. `Last-Modified` and `If-Modified-Since`

If the server returns:

```http
HTTP/1.1 200 OK
Last-Modified: Sun, 29 Nov 2026 08:55:00 GMT
Cache-Control: public, max-age=60
Content-Type: text/plain

version 42
```

The cache can ask:

```http
GET /notes HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:55:00 GMT

```

If the resource has not been modified after that timestamp per applicable rules, the server can return `304 Not Modified`. `Last-Modified` has limited time precision and its own semantics; `ETag` is usually more flexible for versioning.

**When both `If-None-Match` and `If-Modified-Since` are present, the server must evaluate condition precedence according to HTTP**, rather than arbitrarily AND-ing the two conditions. For GET/HEAD, `If-None-Match` takes precedence in the relevant standard cases.

### 6.3. Strong and weak ETag

- **Strong ETag** like `"v42-bytes"` is designed to distinguish representations with meaningful byte differences under strong comparison.
- **Weak ETag** like `W/"catalog-v42"` allows treating representations as semantically equivalent even with unimportant byte changes.

`If-None-Match` uses **weak comparison** to evaluate cache validation per rules, so weak validators can be useful. However, conditions requiring stricter byte identity, such as `If-Range` in ETag-based cases, must apply strong validator rules properly; **do not use a weak ETag as proof that two byte streams are completely identical**.

### 6.4. Revalidation differs from a fresh HIT

| State | Network request sent to origin? | Origin sends full body? | Benefit |
| --- | --- | --- | --- |
| **Fresh cache HIT at CDN** | No, at the CDN→origin hop | No | Avoids origin RTT and request processing |
| **Fresh browser cache HIT** | Possibly no network HTTP request | No | Avoids network transfer for that resource |
| **Stale, validator matches: `304`** | **Yes**, validation request | **No**, cache uses old body | Saves bytes, but still pays validation round trip |
| **Stale, validator mismatches: new `200`** | Yes | Yes | Receives new representation and can update cache |
| **MISS with no stored response** | Yes | Usually yes, if server returns a representation | Can store for subsequent reuse |

**“304 is faster than 200” is not a universal law.** For a 100-byte body and a distant origin, you still pay the RTT and server work; for a 20 MB body, avoiding transfer is usually a huge win. Measure based on actual content and network path.

## 7. How does caching reduce latency and load?

The benefit of caching comes from **avoiding repeated work** at one or more hops: network connections, round trips to the origin, request parsing, authentication/routing along the path, DB queries, HTML rendering/JSON serialization, and transferring bytes upstream.

### 7.1. Impact on latency

Consider three paths when a client fetches a public resource:

```text
A. Browser cache HIT
   Browser → local cached response
   No request to CDN/origin needed for that resource

B. CDN edge HIT
   Browser → nearby edge → cached response
   Does not go to origin; still has client–edge network

C. Cache MISS
   Browser → edge → gateway → origin → DB
   Response travels back to client, may be stored at edge
```

**Case A** can avoid nearly the entire network RTT for the resource, though the browser still spends work loading/parsing/rendering. **Case B** avoids the RTT to the origin and most server-side work, though it still depends on client–edge connectivity and throughput. **Case C** incurs the full cost on the miss path.

A simple estimation model:

```text
L_avg ≈ hit_ratio × L_hit + (1 - hit_ratio) × L_miss
```

Suppose at the CDN:

- 80% of requests are fresh HITs.
- A cache HIT has an average latency of **35 ms** on the client–edge hop.
- A cache MISS has an average latency of **220 ms** due to calling the origin.

Then:

```text
L_avg ≈ 0.80 × 35 ms + 0.20 × 220 ms
      ≈ 28 ms + 44 ms
      ≈ 72 ms
```

If every request took the miss path and took 220 ms under **these exact model assumptions**, dropping to around 72 ms is a big difference. This is **not an actual SLA forecast**: request sizes, user locations, per-resource-group hit ratios, queues, CDN, TLS/QUIC, payloads, and tails can make the latency distribution very different.

### 7.2. Impact on request count at the origin

Suppose a website receives **10,000 GETs/minute** for public resources arriving at the CDN, and **80% are fresh HITs requiring no revalidation**:

```text
Total requests at CDN: 10,000 / min
Fresh HIT:              8,000 / min
MISS to origin:         2,000 / min

Requests not reaching origin ≈ 8,000 / min (80%)
```

Under this assumption, the origin avoids 80% of requests in that group. If each GET previously triggered DB queries/serialization, the saved work can be large. However:

- **Revalidated stale HITs** can still generate upstream `If-None-Match` requests.
- **Cache warming, purges, prefetching, and retries** can also generate origin requests.
- Some responses like authenticated/private/no-store cannot be shared-cached.
- On a web page, not every endpoint has the same hit ratio.

Therefore **request hit ratio** does not always equal **origin request offload ratio**. A system must separately measure fresh HITs, stale revalidations, MISSes, coalesced requests, and upstream retries.

### 7.3. Byte hit ratio differs from request hit ratio

Suppose 90% of requests HIT, but most are tiny icons, while the 10% MISSes are large videos/files. A **high request hit ratio** can still accompany a **low byte hit ratio** and high origin egress costs.

Example:

| Resource type | Request count | Size per response | Cache HIT? |
| --- | ---: | ---: | --- |
| Icon | 900 | 2 KB | Yes |
| Large report | 100 | 20 MB | No |

The request HIT rate is 900/1000 = 90%. Yet the bulk of bytes comes from the 100 20 MB reports that all MISS. To optimize bandwidth, look at **bytes offloaded** and policies for large resources, not just request counts.

### 7.4. KPIs to monitor

| KPI | What does it tell you? | Pitfall |
| --- | --- | --- |
| **Fresh request hit ratio** | How many requests were served from a stored response without asking the origin? | Does not reveal size or tail latency. |
| **Byte hit ratio** | Proportion of bytes served from cache per system definition. | Calculation methods can differ across CDNs/proxies. |
| **Origin offload** | Requests/bytes the origin did not have to serve thanks to cache. | Revalidation and background refresh still create origin traffic. |
| **TTFB p50/p95/p99** | Response wait experience by percentile. | Cache HITs may improve p50 while p99 MISSes remain bad. |
| **Download/total latency** | Time until the complete response body arrives. | Low TTFB but large files still take long. |
| **Revalidation rate** | Proportion of requests where the cache had to send conditional requests. | `304` saves bytes, yet the origin still does work. |
| **Eviction/expiry rate** | Rate at which entries are evicted/become stale. | Cache capacity and TTL are two different causes. |
| **Cache error rate** | Errors serving stale/wrong variants/poisoned entries. | May not show up in HTTP `5xx`. |

**Caching can improve p50 without improving p99** if 1% of requests still hit a very slow miss path. When reporting gains, break metrics down by endpoint group, geography, size, and cache status.

### 7.5. Reducing origin load does not mean free

CDN/proxy caches consume:

- Storage and memory for entries, metadata, variants.
- CPU for lookup, validation, compression, and TLS at the edge.
- Client–edge bandwidth and CDN service costs.
- Purge/invalidation logic, security filtering, and observability.
- Cache warming/cold-start effort and data consistency handling.

If a response changes every second or contains per-user data, a low hit ratio may not justify the complexity cost of shared caching. Caching is effective when **data is permitted to be reused, is relatively stable, and has enough repeated traffic**.

## 8. Is every HTTP response cached?

**No.** HTTP caching depends on method, status, cache directives, request conditions, and cache implementation capabilities.

### 8.1. GET and HEAD are the two primary cases

- **GET** is the most common retrieval method for stored responses.
- **HEAD** can support updating/evaluating metadata of a cached GET response per rules.
- **POST** is not cacheable by default like GET, though HTTP defines conditions allowing caching of some POST responses when explicit freshness and appropriate information are present.
- **PUT/DELETE** typically modify resources and have invalidation semantics affecting related stored responses, rather than simply “caching responses like GET.”
- **PATCH** is not treated like GET just because the server returns `200`.

### 8.2. Status affects cacheability

Certain statuses can be cached by default or under HTTP-defined conditions; for instance, **`200 OK`** for GET is common. Statuses such as `301 Moved Permanently`, `308 Permanent Redirect`, or `404 Not Found` also have notable caching semantics. **`304 Not Modified` is a validation response with no content**, used to update a matching cached response; do not treat it as a new JSON document to store in place of the representation.

| Response | What to understand |
| --- | --- |
| `200 OK` from public GET | Can be cached if conditions permit; freshness per headers. |
| `204 No Content` | Has no content, yet has conditional caching semantics; do not parse JSON. |
| `206 Partial Content` | Can involve partial response/range caching with strict conditions and validators. |
| `301`/`308` redirect | Redirect responses can be cached per semantics, causing clients to keep using the redirected URL. |
| `304 Not Modified` | Validation result; cache uses previous body if matching. |
| `404 Not Found` | Some caching policies may store `404`; watch out for newly created resources. |
| `401`/`403` and private responses | Do not assume shared-cacheable; credentials/authorization control required. |
| `5xx` upstream errors | Do not treat as a new cacheable representation arbitrarily; `stale-if-error` handling must follow clear policy. |

**Caching of `404` errors** can reduce load when many clients probe a nonexistent URL, but it can also cause “negative caching” where a newly created resource **still appears nonexistent** until the cache revalidates/expires freshness/purges.

### 8.3. Warning about `Set-Cookie` and per-user JSON

An endpoint `GET /dashboard` with `Set-Cookie` or returning a username must not be made shared-cacheable merely by adding `Cache-Control: public`. **The vulnerability is usually not “the cache behaved wrongly,” but that the response issuer declared the response shareable when it actually varies by user.**

Endpoints should be classified:

| Content type | Reference policy | Notes |
| --- | --- | --- |
| Hashed static file | `public, max-age=31536000, immutable` | Do not change content at an old URL. |
| Public catalog | `public, max-age=60, s-maxage=300` | Define stale tolerance and `Vary` if applicable. |
| Personal page allowing local cache | `private, max-age=60` | Prevent shared caches from storing. |
| Balances, tokens, sensitive responses | `no-store` | Supplement with HTTPS/auth and controls on all other storage. |
| Rapidly changing order/operation status | `no-store` or deliberate revalidation | Do not mislead users into treating stale status as latest. |
| Long-lived redirect | Appropriate freshness + invalidation monitoring | Stale redirects can trap users on wrong URLs. |

These values are **design examples**, not mandatory standards for every organization. Decisions must be based on sensitivity, change frequency, and stale impact.

## 9. Stale content: optimizing latency without hiding changes

Once a cache entry is stale, by default it must not be returned while bypassing freshness/validation rules. Certain extension mechanisms allow controlled stale serving.

### 9.1. `stale-while-revalidate`

A response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
Content-Type: application/json

{"items":[]}
```

Once the response passes its 60-second freshness, a cache **supporting this mechanism** can continue serving the stored response for an additional permitted stale window while attempting to revalidate/update in the background. The benefit is that clients can receive a fast response instead of waiting for an origin RTT on every refresh.

**Not every cache performs background revalidation automatically**, and other directives can restrict stale usage. Check how your cache implementation behaves so `stale-while-revalidate` does not turn into “return wrong data forever regardless.”

### 9.2. `stale-if-error`

For non-sensitive, stale-tolerant content, you may have:

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

A cache supporting this directive can serve a stale stored response within limits when the origin encounters eligible errors, instead of exposing `5xx` to many users. **Do not use `stale-if-error` arbitrarily for account balances, access decisions, legally binding checkout prices, or order states requiring instant accuracy.**

### 9.3. Cache stampede/thundering herd

When a hot entry loses freshness, thousands of concurrent client requests can trigger **thousands of upstream validation/miss requests** if the cache does not coalesce/lock duplicate refreshes.

```mermaid
flowchart TD
    A["A very hot public URL"] --> B["Entry loses freshness"]
    B --> C["1,000 requests hit CDN simultaneously"]
    C --> D{"Request collapsing / refresh lock present?"}
    D -- "Yes" --> E["One/few upstream refreshes; remaining requests wait or use stale if policy allows"]
    D -- "No" --> F["Many MISSes/revalidations flood origin"]
    F --> G["Origin queue/DB spikes, p99 TTFB degrades"]
```

Common mitigations:

- **Request collapsing/coalescing:** combine concurrent requests waiting for the same upstream response.
- **TTL jitter:** keep different keys from expiring simultaneously, if configurable in the system.
- **Background refresh/prefetch:** refresh popular items before expiry, aligned with policy.
- **stale-while-revalidate/stale-if-error:** use only when semantics allow.
- **Origin rate limiting/bulkheads:** protect DB/backend during a cache miss burst.

Not every cache provides all of these mechanisms; only by observing **origin request rate around TTL expiry** can you tell whether the real system suffers from stampedes.

### 9.4. Data changes and invalidation

For instance, `/catalog` is cached for 10 minutes, but an admin updates a product price in minute two. Clients receiving the cached response may still see the old price **within the bounds permitted by policy**.

Some strategies:

1. **Short TTL** for frequently changing or high-impact resources.
2. **URL versioning / content hashing** for immutable assets, changing the URL when bytes change.
3. **Purge/invalidation** at the CDN/reverse proxy on update events; understand purge propagation latency across edges.
4. **Revalidation with ETag/Last-Modified** to reduce bytes when querying the origin.
5. **No caching or private/no-store** when data must be accurate and scoped to user permissions.

**Purging only at the CDN does not reliably clear users' browser caches.** If an asset was issued with `max-age=31536000` and keeps the same URL, a CDN purge does not force browsers to re-download. For immutable assets, **changing the URL** is the most effective update mechanism.

### 9.5. Eventual consistency and stale responses

Multi-replica/multi-service data is sometimes already eventually consistent. Caching adds another layer of observation delay, yet **does not invent new business rules**. If an endpoint promises “reading again will see the just-written version,” shared caching can violate read-your-writes without invalidation/consistency design. Clearly define:

- **How long is stale acceptable?**
- **Which endpoints may use stale data?**
- **After a write, must that user's GETs see the new version immediately?**
- **Which ETag/version proves the right representation?**
- **When is an operation considered completed for other readers?**

Low latency is not worth trading for wrong data in access control, payments, or sensitive state transitions.

## 10. HTTP caching and security boundaries

Caching reduces load by **reusing data**, so the critical question is: **is this data permitted to be given to the next request?** An entry returned to the wrong recipient is a security incident, not merely a performance tuning bug.

### 10.1. Do not shared-cache per-user responses without a clear contract

Dangerous example:

```text
GET https://api.example.com/v1/me
Authorization: Bearer TOKEN_ALICE

→ 200 {"user":"alice","balance":100}
→ Proxy stores under cache key consisting only of /v1/me

GET https://api.example.com/v1/me
Authorization: Bearer TOKEN_BOB

→ Proxy reuses Alice's response for Bob  ❌
```

The bug lies in **storing and selecting a response improperly with respect to access rights**, not in HTTP/2/HTTP/3 or TLS. Prevent it by:

- Not shared-caching personal endpoints; use `Cache-Control: private` or `no-store` depending on sensitivity.
- Setting appropriate cache policies at **origin and intermediary**, without dangerous default CDN overrides.
- If designing shared caching with tenant/user isolation, strictly verifying **cache key, authorization, and invalidation**; this is an advanced design, not a default.
- Not treating `Vary: Authorization` or adding a cookie to the key as sufficient security when other sources of variation exist.
- Inspecting responses with `Set-Cookie`, query tokens, and private content before enabling CDN caching.

### 10.2. Cache poisoning and cache deception

**Cache poisoning** occurs when an attacker manipulates a response or representation selection inputs, causing the cache to store wrong content under a key shared by many users. One design root cause is an **unkeyed input**: the response depends on a request header or parameter that the cache key ignores.

For example, an app builds absolute links from an untrusted `Host`/`X-Forwarded-Host`, while the proxy caches by another URI; a response generated with the wrong hostname gets stored and served to other users. Defenses include **validating authority, restricting trusted forwarded headers, segregating cache keys properly, and inspecting output**.

**Cache deception** involves sensitive content being misclassified as static/public content due to inconsistent URL extension/path rules between proxy and application. Test edge-case routes rather than naively assuming “a URL ending in `.css` contains no user data.”

This lesson does not ask for exploit payloads. The design principle is **analyzing every input source that influences the response and enforcing consistent boundaries at both cache and origin**.

### 10.3. Cache-Control does not replace access control

`Cache-Control` does not:

- Encrypt data like TLS.
- Authenticate the API caller.
- Authorize reading orders/profiles.
- Guarantee that all logs, service worker storage, or local app storage are wiped by `no-store`.
- Replace revoking signed URLs or tokens.

Combine **HTTPS, authentication, authorization, logging hygiene, retention policies, and cache headers**. If a resource must disappear immediately upon revocation, a long TTL can delay revocation visibility beyond expectations; design invalidation and access checks per case.

### 10.4. Caching redirects also requires care

A `301` or `308` can be stored and reused per HTTP caching semantics. If misconfigured to redirect to an unsafe hostname, it can keep affecting clients even after fixing the origin. Therefore manage:

- Redirect TTL/freshness.
- `Location` target and HTTPS host identity.
- Policy against forwarding credentials to unintended origins.
- Invalidation and testing during domain migrations.

**The cache may store the redirect response itself**, whereas a browser following `Location` executes a new HTTP request to the target; the two exchanges are not a single response.

## 11. Observing cache HIT/MISS: reading headers and metrics accurately

A common operational question: **“Did this request reach the origin or was it served from cache?”** There is no single response header that always proves this in every environment.

### 11.1. Headers to inspect

| Header | What it is used for | Should not be inferred |
| --- | --- | --- |
| `Cache-Control` | Specifies store/reuse/revalidation policy. | Its presence guarantees a cache actually stored it. |
| `Age` | Indicates estimated response age generated/passed by cache. | `Age: 0` guarantees a MISS or no cache. |
| `Date` | Response time metadata, participates in age calculation. | That it is the timestamp when the entire DB query finished. |
| `ETag` | Validator for conditional requests. | That a cache performed revalidation. |
| `Last-Modified` | Modification-time-based validator. | Guarantees byte-for-byte immutability. |
| `Vary` | Request headers required for variant selection. | That content was cached safely for all users. |
| `Cache-Status` | Standard field for caches to report behaviors like hit/forward/ttl if implemented. | That all caches emit it or use the same layout. |
| `Via` | Forwarding info across proxies per rules. | Proves HIT or MISS on its own. |
| `X-Cache`, `CF-Cache-Status`, custom fields | Vendor/implementation metadata. | Identical meaning across every CDN/proxy. |
| `Server-Timing` | Metrics explicitly published by server/edge. | Server latency independently verifiable by the browser. |

Illustrative `Cache-Status` example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Age: 38
Cache-Status: ExampleCache; hit; ttl=82
Content-Type: application/json

{"version":42}
```

Here the cache **self-reports** a hit and remaining TTL, yet because multiple caches may sit in the chain, the response at one hop only gives information per that hop's configuration. When investigating incidents, combine **edge logs, origin access logs, and request correlation IDs** where authorized.

### 11.2. Distinguishing two observations: browser HIT vs. CDN HIT

If the browser HTTP cache HITs:

- DevTools may show source “memory cache,” “disk cache,” or equivalent.
- Certain connection/TTFB timing fields may be absent compared to normal network requests.
- Origin and CDN may **see no new HTTP request**.

If the CDN HITs while the browser MISSes:

- The browser sends an HTTP request to the CDN.
- The CDN returns the response with status, headers, and body from cache.
- CDN→origin has no new request, yet the client still sees a network transfer.
- If browser and CDN HIT on different runs, latency measurements cannot be compared directly without separating the HIT type.

### 11.3. A cache HIT is not always `200`

A cache can handle:

- Stored redirects `301`/`308`.
- Stored negative responses like `404` under eligible conditions.
- Conditional requests resulting in `304`.
- Range/partial responses if supported by the cache and applicable conditions hold.

Thus **counting `200` responses is not how to calculate hit ratio**. Accurate measurement requires cache telemetry, status grouping, and lookup/validation policies.

### 11.4. Analyzing TTFB and total download

Client **TTFB (Time to First Byte)** typically includes parts or all of DNS/connect/TLS, sending the request, cache lookup/proxy, upstream processing, and network time. On a CDN HIT, origin processing disappears for that exchange, yet client–edge RTT remains. On a browser HIT, there may be no normal network TTFB at all.

**Total transfer time** also includes response body download. A cache HIT for a 100 MB file still transfers 100 MB from edge to client; on a slow client network, total time remains long despite low TTFB.

Distinguish:

| Scenario | Client TTFB | Body download | Origin load |
| --- | --- | --- | --- |
| Browser local HIT | Usually avoids network RTT for resource | Read from local storage/memory | No new request |
| CDN fresh HIT | Has client–CDN RTT and edge work | Over client–CDN network | No new upstream request |
| CDN MISS | Adds upstream RTT/processing | Through edge from origin | Origin request/response occurs |
| CDN revalidation `304` | Has upstream conditional request | Edge holds cached body; sends to client per semantics | Validation request occurs, saving origin bytes |
| No-cache/no-store endpoint | Network round trip each time (barring other layers) | Receives actual response | Usually more origin work |

Do not automatically assume every request with HTTP caching is faster: **a cache MISS still has lookup overhead**, cache revalidation still incurs RTT, and stale responses can impact business correctness.

## 12. Hands-on with curl and Browser DevTools

The commands below use `https://example.com` as an illustrative address. Actual headers/statuses may vary by origin, CDN, connection, or time. **Only test against APIs you are authorized to access**, and do not log secrets in verbose output.

### 12.1. Inspecting response headers

**Linux/macOS:**

```bash
# Print headers and content of GET
curl -i https://example.com/

# Request HEAD only (does not download GET body)
curl -I https://example.com/

# Capture HTTP timings, status, and protocol
curl -sS -o /dev/null \
  -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i https://example.com/
curl.exe -I https://example.com/
curl.exe -sS -o NUL -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' https://example.com/
```

Note that `-I` sends a **HEAD request**, not a GET with the body hidden. A CDN/origin may handle HEAD differently from GET; do not rely solely on HEAD to prove a GET cache HIT.

**Headers to look for:** `Cache-Control`, `ETag`, `Last-Modified`, `Date`, `Age`, `Vary`, `Cache-Status`, `Via`, or CDN-specific headers. Not every endpoint emits them.

### 12.2. Sending a manual conditional GET

Suppose the server returned an actual ETag `"catalog-v42"` for a resource. Send:

**Linux/macOS:**

```bash
curl -i -H 'If-None-Match: "catalog-v42"' \
  https://example.com/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i -H 'If-None-Match: "catalog-v42"' "https://example.com/catalog"
```

If the ETag matches the resource and it is unchanged, the server may return `304`. If the URI/ETag does not match or the resource changed, you may receive `200`/`404` or another response. **Do not expect the `example.com/catalog` example to exist**; use an endpoint and ETag from a system you are permitted to test.

**Important: `curl` does not provide an ordinary persistent HTTP response cache across independent invocations.** Sending `If-None-Match` manually with curl is **testing conditional protocol behavior**, not proof that curl cached the previous body or that a CDN HIT occurred. The client must retain the body/metadata itself to reuse it after `304`.

### 12.3. Requesting cache revalidation from the client

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/
```

This is a **request directive** asking caches not to use a stored response without successful validation. The server/CDN may respond according to its configuration and HTTP semantics; there is no guarantee you will see `304` at the client or that the origin ran its handler. If the cache revalidates upstream and returns a full body, the client may still see `200`.

Do not treat `curl -H 'Cache-Control: no-cache'` as a “command to purge every edge cache.” **Revalidating one request** and **deleting stored entries from the system** are two different actions.

### 12.4. Observing directly in Browser DevTools

A hands-on workflow:

1. Open a page with a static asset bearing appropriate `Cache-Control`, go to the **Network** tab.
2. Keep **Disable cache** **unchecked** if you want to observe normal caching (in some browsers, opening DevTools with this option enabled alters behavior).
3. Load the page the first time, recording status, `Size/Transferred`, `Timing`, `Cache-Control`, and `ETag` of the asset.
4. Reload once more and observe “memory/disk cache” source, transfer size, and whether a new network HTTP request was issued.
5. Try normal reload vs. hard reload; note that the browser may send `Cache-Control: no-cache` or different conditional headers.
6. Observe a third request after the entry becomes stale: do `If-None-Match`/`If-Modified-Since` and `304` appear?
7. Compare **content-hashed assets** against a `Cache-Control: no-store` endpoint; note the exact differences.
8. With a CDN, combine edge logs/headers to distinguish a browser HIT from a CDN HIT.

Do not assume DevTools UI looks identical across all browser versions. Service workers, cache partitioning, and extensions can alter the path; verify against the actual data source.

### 12.5. Tips to avoid wrong conclusions when benchmarking

- Do not compare a **cold browser cache** first run against a **warm CDN + warmed connection** second run and credit all gains to a single cause.
- Over HTTPS, the second request can be faster solely due to **TCP/TLS/QUIC connection reuse**, even when the response is uncached.
- A cache HIT on a URL with a different query or `Accept-Language` may be a different variant; check `Vary`.
- Testing from one edge geography does not prove all CDN locations are warm.
- In measurements, record **cache status + HTTP version + connection reuse + body size + latency** rather than just a single `time_total` number.
- `Age` is only an indicator of a stored response, not a substitute for origin request logs.

## 13. Java Lab: ETag, conditional GET, and HTTP client limits

The following lab demonstrates **a server providing cache metadata/validators** and **a client manually sending revalidation**. It **does not implement an actual CDN or HTTP response cache**. Java's `java.net.http.HttpClient` does not automatically create a persistent HTTP response cache simply upon instantiation; **reusing a TCP connection differs from reusing a response body**.

### 13.1. Server returning `200` or `304`

Create `CacheValidationServer.java` with JDK 11+:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class CacheValidationServer {
    private static final String ETAG = "\"catalog-v1\"";
    private static final byte[] BODY =
            "{\"version\":1,\"items\":[\"coffee\",\"tea\"]}"
                    .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8090), 0);
        server.createContext("/catalog", exchange -> {
            try {
                serveCatalog(exchange);
            } finally {
                exchange.close();
            }
        });
        server.start();
        System.out.println("GET http://127.0.0.1:8090/catalog");
    }

    private static void serveCatalog(HttpExchange exchange)
            throws IOException {
        if (!"/catalog".equals(exchange.getRequestURI().getPath())) {
            exchange.sendResponseHeaders(404, -1);
            return;
        }
        if (!"GET".equals(exchange.getRequestMethod())) {
            exchange.getResponseHeaders().set("Allow", "GET");
            exchange.sendResponseHeaders(405, -1);
            return;
        }

        exchange.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30");
        exchange.getResponseHeaders().set("ETag", ETAG);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        String condition = exchange.getRequestHeaders()
                .getFirst("If-None-Match");

        if (ETAG.equals(condition)) {
            exchange.sendResponseHeaders(304, -1);
            System.out.println("Conditional GET -> 304");
            return;
        }

        exchange.sendResponseHeaders(200, BODY.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(BODY);
        }
        System.out.println("GET -> 200, body bytes=" + BODY.length);
    }
}
```

Run:

```bash
javac CacheValidationServer.java
java CacheValidationServer
```

**Explanation:**

- `BODY.length` is the actual UTF-8 byte count sent, matching the response length rather than counting characters.
- The server returns `ETag: "catalog-v1"` and `Cache-Control: public, max-age=30` to support freshness/validation in a compliant cache.
- `304` is sent **with no response content**; the client/cache must retain the body from the prior response.
- The lab compares **a single ETag string** for ease of learning. Production code must properly parse ETag lists, weak comparison, wildcard `*`, request conditions, and methods.
- If `BODY` changes, the ETag must be updated. Continuing to emit the same validator when the body differs can cause the server to return `304` erroneously and make clients use stale data.
- This local server is an HTTP/1.1 lab on loopback with no TLS, authentication, CDN, or durable storage.

### 13.2. Testing with curl

In a second terminal:

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8090/catalog

curl -i -H 'If-None-Match: "catalog-v1"' \
  http://127.0.0.1:8090/catalog

curl -i -H 'If-None-Match: "catalog-v0"' \
  http://127.0.0.1:8090/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8090/catalog"

curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8090/catalog"

curl.exe -i -H 'If-None-Match: "catalog-v0"' "http://127.0.0.1:8090/catalog"
```

Expected output:

| Request | HTTP status | Body |
| --- | --- | --- |
| GET without condition | `200 OK` | Full JSON |
| `If-None-Match: "catalog-v1"` | `304 Not Modified` | No content |
| `If-None-Match: "catalog-v0"` | `200 OK` | Full JSON |

**Do not confuse:** all of these curl commands **send a request to the server**; `304` only proves the server handled the conditional GET and matched the validator—**it does not prove curl cached anything itself**. Ordinary curl does not persist response bodies/metadata across runs like a browser HTTP cache.

### 13.3. Java HttpClient keeping the old body upon receiving 304

Create `CacheValidationClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CacheValidationClient {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://127.0.0.1:8090/catalog");
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest initial = HttpRequest.newBuilder(uri)
                .GET()
                .build();
        HttpResponse<String> first = client.send(
                initial, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200, got " + first.statusCode());
        }

        String savedBody = first.body();
        String etag = first.headers().firstValue("ETag")
                .orElseThrow(() -> new IllegalStateException("Missing ETag"));

        HttpRequest conditional = HttpRequest.newBuilder(uri)
                .header("If-None-Match", etag)
                .GET()
                .build();
        HttpResponse<String> second = client.send(
                conditional, HttpResponse.BodyHandlers.ofString());

        if (second.statusCode() == 304) {
            System.out.println("304; reuse saved body: " + savedBody);
        } else if (second.statusCode() == 200) {
            System.out.println("200; new body: " + second.body());
        } else {
            System.out.println("Unexpected status: "
                    + second.statusCode());
        }
    }
}
```

Run:

```bash
javac CacheValidationClient.java
java CacheValidationClient
```

In the code, the two variables `savedBody` and `etag` are **held manually by the application itself**, not by an automatic HTTP cache. A production cache must fully handle keys/`Vary`, freshness, `Age`, metadata, ETag comparisons, response statuses, methods, authorization, capacity, eviction, and storage.

Using **the same HttpClient** may enable connection reuse, yet the second request still goes over the network. Upon receiving `304`, the client **must use the old body**; `second.body()` contains no new JSON.

### 13.4. Observing the browser HTTP cache with the lab

Because the server returns `max-age=30`, you can open `http://127.0.0.1:8090/catalog` in a browser and try:

1. Open DevTools Network and ensure **Disable cache** is turned off.
2. Load the first time, recording `ETag`, `Cache-Control`, `Size`, and HTTP status.
3. Navigate/fetch again while the entry is fresh, checking whether local HIT indicators appear.
4. Try reloading and waiting until stale to observe conditional `If-None-Match`/`304`, if the browser issues it.
5. Compare with enabling Disable cache or performing a force reload.

Browsers may apply their own reload semantics, cache partitioning, or eviction, so **not every reload is guaranteed to be a local HIT**. To inspect a CDN HIT, you need an actual caching reverse proxy along with its telemetry; the Java server in the lab only supplies response headers/validators.

## 14. Case studies: HTTP cache performance and correctness

### 14.1. Hashed static asset: long TTL yet correct updates

A website serves `/assets/app.6b72a1.js` with `Cache-Control: public, max-age=31536000, immutable`. A new deployment generates `/assets/app.c91f32.js` and HTML points to the new URL.

**Analysis:** Changing the URL creates a new cache key; the old copy can still be used on pages still referencing it. This is a common way to cache long-term without deleting data at the old URL. The condition is **never changing bytes while keeping the same hashed asset name**.

### 14.2. CDN HIT while browser still sends request

The browser has no local entry, yet the CDN has a fresh `GET /catalog`. The client receives `200`, and the origin records no GET this time.

**Analysis:** This can be a CDN HIT rather than a browser HIT; client–edge network traffic still occurs. Check CDN telemetry or cache status, not just status `200`, to draw conclusions.

### 14.3. Returning the wrong language due to missing `Vary`

The server chooses Vietnamese for `Accept-Language: vi` and English for `Accept-Language: en`, yet the response lacks `Vary: Accept-Language`.

**Analysis:** The cache may reuse the wrong variant. Fix `Vary` and the cache key, then invalidate the wrongly stored entry. Do not fix it by disabling content negotiation altogether if the API still needs multi-language support.

### 14.4. `no-cache` misunderstood as “do not store”

The origin returns `Cache-Control: no-cache` and `ETag: "v8"`. The browser stores the body; the next GET sends `If-None-Match` and receives `304`.

**Analysis:** This can be completely valid: the cache revalidated before reuse. If HTTP cache storage must be prohibited for sensitive data, use `no-store` and control other storage layers as well.

### 14.5. Alice's `/v1/me` cached and served to Bob

A gateway/CDN caches responses carrying `Authorization` or cookies under a shared URL without isolating users, causing a private response to be reused.

**Analysis:** This is a security incident. Stop shared caching on the endpoint, purge stored entries, review impact scope, fix auth/policy/cache keys, and add negative tests. **Never boost hit ratio by adding `public` to personal JSON.**

### 14.6. Price updated yet users still see the old price

The catalog uses `s-maxage=600`. Two minutes later the origin updates prices; the shared cache keeps serving the representation fresh per TTL.

**Analysis:** The cache may be obeying the header properly; the policy itself does not match business requirements. Lower the TTL, purge on events, revalidate, or avoid caching pricing pieces needing exact accuracy. Do not assume cache freshness promises origin data has not changed.

### 14.7. Origin returns `304`, client receives `200`

A CDN with a stale response sends a conditional GET to the origin and gets `304`; the CDN uses its stored body and returns a full `200` to the browser.

**Analysis:** Statuses at **two different hops** can differ while still being correct. `304` carries no JSON body; the cache must hold the corresponding stored representation.

### 14.8. Cached `404` masks a newly created resource

A report URL has no file yet, so the server returns `404`; the cache stores the negative response. Soon a worker creates the file, yet clients still see `404` during the freshness period.

**Analysis:** Certain statuses like `404` can be cached under appropriate semantics. Async jobs should have a clear operation state/result URL and a policy for not-ready states rather than letting stale `404`s hide results by default.

### 14.9. Stampede after expiry

A very hot public key expires its TTL right as thousands of GETs arrive, hitting the origin with many revalidation/miss requests.

**Analysis:** Measure origin request spikes and evaluate request collapsing, refresh locks, TTL jitter, or `stale-while-revalidate` when policy permits. A high average hit ratio does not rule out spikes at p99.

### 14.10. Low TTFB yet a 500 MB file still takes long

A CDN HIT on a large file has a 30 ms TTFB, yet the client's network takes several minutes to download it.

**Analysis:** Caching removes the origin hop, not the bytes the client must receive. Evaluate throughput, `Content-Length`, `Content-Encoding`, download/resume, and `206 Partial Content` with appropriate `Content-Range`/validators.

## 15. Self-check questions

### Q1. Does a cache HIT mean zero network usage?

**No.** A browser local HIT may involve no network request, while a CDN HIT still has client–CDN transfer without calling the origin.

### Q2. Are `no-cache` and `no-store` the same?

**No.** `no-cache` allows storing but requires validation before reuse; `no-store` instructs HTTP caches not to store per semantics.

### Q3. Does `private` mean the data is encrypted?

**No.** It is a directive about cache scope, not TLS or access control.

### Q4. Does `max-age=120` mean the origin is guaranteed not to change for 120 seconds?

**No.** It is a freshness policy; if the origin changes earlier, cached clients may still see old data until revalidation/purge is needed.

### Q5. Does `304` contain a new JSON body to parse?

**No.** It carries no response content; the cache uses the stored body and updates metadata per rules.

### Q6. What does `Vary: Accept-Encoding` solve?

It helps distinguish representations returned by content coding such as gzip/br/identity, avoiding serving the wrong variant.

### Q7. Can `?page=2` be omitted from the cache key to increase HITs?

**No**, when the query affects the response. Merging distinct representations returns wrong data.

### Q8. Does a 90% request HIT rate guarantee 90% of bytes offloaded?

**No.** The MISSes might be huge files. Also measure byte hit ratio and origin egress.

### Q9. Does HTTP/3 make responses automatically cacheable?

**No.** Transport/framing differ, while caching semantics still rely on method, status, headers, and policy.

### Q10. Do two `200` curl runs prove the second one was a cache HIT?

**No.** Standard curl does not persist an HTTP response cache across runs; browser/CDN/proxy telemetry is needed.

### Q11. Does `If-None-Match` returning `304` prove a CDN HIT?

**No.** It only shows conditional validation was handled; the origin itself might have returned it directly.

### Q12. Do `Age: 35` and `max-age=120` mean freshness starts fresh when the client receives it?

**No.** The response already has an age; remaining freshness must be computed from `Date`, `Age`, and relevant rules.

### Q13. Does purging the CDN guarantee clearing local browser caches for an old URL?

**No.** Browsers may keep their own fresh entries. Asset versioning/content hashes transition clients to new URLs.

### Q14. Does `Set-Cookie` automatically forbid every HTTP cache from storing?

**There is no such universal rule.** Responses with private data need explicit `private`/`no-store` or an equivalent safe design.

### Q15. Is it possible to have a 95% cache HIT rate while p99 TTFB remains poor?

**Yes.** Expensive MISSes or slow upstream paths can dominate tail latency; measure HIT/MISS and percentiles separately.

### Q16. Does `stale-while-revalidate` allow serving stale forever?

**No.** It is bounded by time, support, and policy; it does not allow sensitive data to stay stale indefinitely.

### Q17. Can an HTTP cache leak information even while reducing latency?

**Yes.** Misconfigured authorization or a cache key missing user/tenant variants can serve one user's data to another.

### Q18. Why does `304` usually save bandwidth without eliminating origin work?

The conditional request can still reach the origin to check the validator; only **the full body** is spared from retransmission when the representation is unchanged.

## 16. Checklists and summary

### 16.1. Before enabling HTTP caching

1. **Resource type:** static/public GET or personal/business-state data?
2. **Scope:** browser/private or CDN/shared; are Authorization, Cookie, or Set-Cookie present?
3. **Key/variant:** full scheme, authority, path/query, method, and request headers in `Vary`?
4. **Freshness:** how long is stale acceptable? Are `max-age` and `s-maxage` appropriate?
5. **Validators:** do ETag/Last-Modified update properly whenever the representation changes?
6. **Invalidation:** TTL, purge, versioned asset URLs, and impact on browser caches?
7. **Stale policy:** allow `stale-while-revalidate` or `stale-if-error`, and for which data?
8. **Performance:** measuring request HIT, byte HIT, origin offload, TTFB p50/p95/p99?
9. **Resources:** cache capacity, eviction, stampedes, hot keys, and origin protection?
10. **Security:** verified user/tenant isolation, authority, unkeyed inputs, and cache poisoning?
11. **Verification:** browser cache, CDN cache, conditional requests, and response statuses tested separately?
12. **Rollback:** if caching goes wrong, is there a way to disable the policy/purge and restore correct data?

### 16.2. When caching underperforms expectations

Do not look only at `HTTP 200`. Check **HIT/MISS/revalidation per layer**, cache key, `Vary`, freshness, request directives, browser Disable cache, response body size, HTTP version, and connection reuse. Measure origin requests/bytes before and after, plus latency percentiles. A CDN HIT still has client–edge RTT; a browser HIT may need no network request.

### 16.3. When a cache returns wrong data

Prioritize **correctness and security**: stop serving the faulty entry, inspect cache key and authority, auth/user scope, `Vary`, ETag, stale policy, purge, and edge–browser propagation. Retest across different users, languages, queries, updated responses, and `no-store`/`private` before re-enabling shared caching.

### 16.4. Key takeaways

- **HTTP caching stores and conditionally reuses responses**, reducing network RTT, upstream bytes, and origin work.
- **Browser HIT, CDN HIT, and application data cache HIT are three distinct mechanisms**; benefits occur at different hops.
- **Freshness is not validation**: `max-age`/`s-maxage` manage staleness window, while `ETag`/`If-None-Match`/`304` avoid resending the body when checking with the origin.
- **`no-cache` differs from `no-store`**, and `private` differs from `public`; do not use these headers as substitutes for auth/TLS.
- **Cache key, `Vary`, and content negotiation determine which representation matches a request**; missing any component can cause wrong content or data leaks.
- **Request hit ratio differs from byte hit ratio**; monitor origin offload, bandwidth, TTFB, and tail latency.
- **Expiry, invalidation, versioned URLs, and stale policies** determine the visibility delay of updates.
- **HTTP/1.1, HTTP/2, and HTTP/3 preserve core HTTP caching semantics** even though frame/stream transport differs.
- **`304` carries no content**; sending a conditional GET via curl does not prove an HTTP cache HIT occurred.
- **Security and business semantics must be right before optimizing hit ratio.**

The final mindset comes down to three questions: **“Is this response allowed to be reused for the current request?”, “Is it still fresh or properly validated?”, and “If reused, how many round trips, bytes, and how much work did we actually save at which hop?”**. Answering those three questions clearly lets you apply HTTP caching to **reduce latency, reduce load, and keep client–server communication semantically sound**.
