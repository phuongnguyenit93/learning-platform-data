# HTTP Caching: Freshness, Revalidation, and Invalidation

HTTP caches store copies of responses to serve subsequent requests faster, reduce origin server load, and save bandwidth. Browsers, reverse proxies, and CDNs can all act as caches. However, a cached copy can only be used safely when the cache understands which requests the response applies to, whether it is fresh or stale, whether it must check back with the origin, and when the copy must be discarded.

The three core concepts are:

- **Freshness:** the period during which a response can be reused without checking back with the origin, provided other conditions match.
- **Revalidation:** sending a request with a validator to ask the origin whether the stored representation is still equivalent. The origin may return `304 Not Modified` or a new response such as `200 OK`.
- **Invalidation:** marking a stored response as no longer usable, for instance after a cache observes a successful state-changing request or receives a purge command from a CDN control plane.

An expired response is not necessarily wrong; it is simply no longer eligible to be served as a fresh response. Conversely, a response can be invalidated before expiring if the underlying data has changed. Distinguishing these two cases helps design caches correctly and avoid unintentionally serving stale data.

## 1. Where do HTTP caches sit on the request path?

A request may pass through multiple cache layers before reaching the origin:

```mermaid
flowchart LR
    U[Browser / client] --> B[Browser cache]
    B -->|Cache miss or needs revalidation| C[CDN / shared cache]
    C -->|Cache miss or needs revalidation| P[Reverse proxy]
    P -->|Cache miss or needs revalidation| O[Origin server]
    O --> P
    P --> C
    C --> B
    B --> U
```

- **Private cache:** dedicated to a single user or client, typically a browser cache.
- **Shared cache:** shared across multiple users, such as a forward proxy, reverse proxy, or CDN.
- **Origin server:** the authoritative source generating responses for a resource.

Each cache can store a response and decide whether to reuse it according to HTTP caching semantics. Caches closer to the client usually reduce latency; CDN caches can cut requests reaching the origin across broad geographic regions.

HTTP caching is not synonymous with database caching or application caching. HTTP caches follow request/response metadata such as `Cache-Control`, `Date`, `Age`, `ETag`, and `Vary`; application caches may use their own keys, TTLs, and invalidation rules.

## 2. Cache key: which request is a response stored for?

A cache must determine whether a new request can reuse a stored response. That concept is called the **cache key**.

A typical HTTP cache starts with at least the method and target URI, where the URI includes scheme, authority/host, path, and query. In practice, many caches primarily store responses for `GET`; `HEAD` has standard rules relating to the `GET` representation.

For example, these two URIs normally form two distinct cache keys:

```text
https://example.test/products?page=1
https://example.test/products?page=2
```

Query strings can alter representation content, so stripping queries from the cache key when the application actually uses them to filter data can cause the cache to return the wrong content.

### Vary expands cache matching

A response may declare:

```http
Vary: Accept-Encoding, Accept-Language
```

This indicates the representation depends on the `Accept-Encoding` and `Accept-Language` request headers. The cache must distinguish requests whose corresponding header values differ when looking up stored responses.

Example:

| Request | `Accept-Language` | Matching representation |
| --- | --- | --- |
| A | `vi` | Vietnamese content |
| B | `en` | English content |
| C | `vi` | Can reuse the Vietnamese copy if other cache conditions match |

If the origin varies content by a header without declaring a corresponding `Vary`, a cache may serve one representation to an incompatible request. This is a correctness bug and sometimes creates a data leak risk.

`Vary: *` does not match any subsequent request in the normal way, so such a response cannot be reused via standard cache key matching.

Do not arbitrarily put every request header into `Vary`. That creates massive cache fragmentation, lowers the cache hit ratio, and can render the cache nearly unusable.

## 3. Freshness lifetime and when a response expires

A **fresh** response can be reused by a cache without revalidating with the origin. A **stale** response has exceeded its freshness lifetime; the cache must normally revalidate before reusing it, unless directives or extensions permit serving stale under specific conditions.

Freshness lifetime can be specified via response headers:

- `Cache-Control: max-age=N`: the response is fresh for N seconds from the response generation time per HTTP cache age calculation rules.
- `Cache-Control: s-maxage=N`: freshness lifetime for shared caches; takes precedence over `max-age` and `Expires` at shared caches.
- `Expires: <HTTP-date>`: absolute timestamp at which the response expires.
- Heuristic freshness: a cache may estimate freshness when a response lacks an explicit freshness lifetime and standard conditions allow.

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=300
Content-Type: application/json

{"service":"catalog","version":3}
```

`max-age=300` lets the cache consider the response fresh for 300 seconds, absent other conditions forcing revalidation or prohibiting reuse.

### Freshness precedence

For shared caches, `s-maxage` takes precedence if provided. Otherwise, `max-age` is used before `Expires`. If no explicit freshness lifetime exists, the cache may apply heuristics where allowed.

`Expires` is an absolute date/time. `max-age` is a relative duration and is usually easier to operate because it does not rely directly on the client clock as an absolute reference. Even so, HTTP age calculation still accounts for `Date`, `Age`, and transmission delays.

## 4. Date, Age, and how caches calculate response age

`Date` indicates when the message was generated according to the sender's clock. `Age` gives an estimate in seconds of how long the response has existed since it was generated or revalidated at the origin. When a response traverses multiple caches, `Age` prevents downstream caches from mistakenly thinking a response was just generated merely because it just arrived from an upstream cache.

Example:

```http
Date: Sun, 29 Nov 2026 10:00:00 GMT
Age: 120
Cache-Control: max-age=300
```

The response is already roughly 120 seconds old. Absent other timing factors, it only has about 180 seconds of freshness remaining, not a fresh 300 seconds starting from when the current cache received it.

HTTP caching calculates age more accurately by considering the age derived from `Date`, the received `Age` value, request/response network transit time, and how long the response has sat in the cache. A general model:

\[
\text{current age} \approx \text{corrected initial age} + \text{resident time}
\]

Here `resident time` is the time the response has resided in the current cache. Thus, never simply subtract `Date` from the current time while ignoring `Age` or transit delay.

If `Age` already equals or exceeds the freshness lifetime, the response is stale the moment the cache receives it. The cache may store it for future revalidation, but must not treat it as fresh merely because it just arrived.

## 5. Heuristic freshness

If a response lacks `max-age`, `s-maxage`, and `Expires`, a cache may sometimes estimate a freshness lifetime. This is **heuristic freshness**.

A commonly cited heuristic takes a small fraction of the interval between `Last-Modified` and `Date` (e.g., 10%). However, this is only an example of an implementable heuristic, not a mandatory fixed TTL for all caches. Each cache may apply its own rule within HTTP tolerances.

Example:

```http
Date: Sun, 29 Nov 2026 10:00:00 GMT
Last-Modified: Sun, 22 Nov 2026 10:00:00 GMT
```

If a cache uses a 10% heuristic, the seven-day span can yield a freshness lifetime of roughly 0.7 days. Another cache might pick a different policy or decline heuristic caching for that response.

For frequently changing content or sensitive data, applications should send explicit cache directives rather than relying on heuristics. Heuristics are no substitute for intentional freshness design.

## 6. Cache-Control: important directives

`Cache-Control` is the primary header controlling cache behavior. A response may include multiple comma-separated directives.

| Directive | Primary meaning |
| --- | --- |
| `max-age=N` | Maximum freshness lifetime of N seconds for caches in general. |
| `s-maxage=N` | Freshness lifetime for shared caches; overrides `max-age` and `Expires` at shared caches. |
| `public` | Allows shared caches to store the response in cases where it might otherwise be restricted. |
| `private` | Response is intended for private caches only; shared caches must not store it. |
| `no-cache` | May store the response, but must revalidate before reusing it. |
| `no-store` | Caches must not store the request/response within the directive's scope. |
| `must-revalidate` | Once stale, caches must revalidate before reuse; must not serve stale on their own. |
| `proxy-revalidate` | Revalidation rule upon staleness applying to shared caches. |
| `immutable` | Extension signaling the representation will not change while fresh; support depends on cache. |
| `stale-while-revalidate=N` | Extension allowing stale responses to be served for a bounded window while revalidating in the background. |
| `stale-if-error=N` | Extension allowing stale responses to be used for a bounded window when the origin returns eligible errors. |

`s-maxage` also carries the effect of `proxy-revalidate`: shared caches must revalidate the response once stale before reusing it. Therefore, do not think of `s-maxage` as merely a CDN-specific TTL; it also imposes a requirement against serving stale from shared caches without validation.

### `no-cache` does not mean do not store

`Cache-Control: no-cache` is often misunderstood as forbidding caching. Its actual meaning is that a cache must check back with the origin before reusing a stored response. The cache can still store the body and validator to issue conditional requests later.

### `no-store` differs from `no-cache`

`Cache-Control: no-store` instructs caches not to store the request or response per the directive. Use it for sensitive data when HTTP caches must not retain copies. However, `no-store` does not guarantee erasing copies everywhere and does not replace encryption, access control, logging policies, or endpoint protection.

### `private` differs from `no-store`

`private` forbids shared caches from storing a response, while private caches like browser caches may store it if other conditions allow. `no-store` instructs caches not to store the response at all.

Example of a private response that can be stored in a browser cache:

```http
Cache-Control: private, max-age=60
```

Example of a response that should not be stored in HTTP caches:

```http
Cache-Control: no-store
```

## 7. Choosing directives by content type

The configurations below are directional examples; applications must pick TTLs and scopes suited to their actual data.

### Static assets with versioned URLs

```http
Cache-Control: public, max-age=31536000, immutable
```

Long durations can be used if the URL changes whenever content changes, e.g., `app.8f31c2.js`. When releasing new content, the application generates a new URL so clients fetch the new representation. `immutable` is an extension and does not replace URL versioning.

### Frequently changing HTML

```http
Cache-Control: no-cache
ETag: "page-v42"
```

The browser can store the HTML and validator, but must revalidate before reusing it. If content has not changed, the origin can return `304` to save transmitting the body.

### Shareable public API

```http
Cache-Control: public, max-age=30, s-maxage=120
```

Browsers get a 30-second freshness lifetime; shared caches can use 120 seconds per `s-maxage`. Ensure the response is genuinely identical across users sharing the corresponding cache key/`Vary`.

### API containing personal data

```http
Cache-Control: private, no-cache
```

The response may be stored by a private cache but must revalidate before reuse. If policy requires not storing data in HTTP caches at all, use `no-store` rather than just `private` or `no-cache`.

## 8. Validators: ETag and Last-Modified

When a response goes stale, a cache can ask the origin whether the representation has changed. To do so efficiently, responses should provide a **validator**.

Two common validators:

- **ETag:** an opaque identifier representing a version of the representation generated by the server.
- **Last-Modified:** a timestamp indicating when the server reports the representation was last modified.

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: max-age=60
ETag: "catalog-v17"
Last-Modified: Sun, 29 Nov 2026 09:55:00 GMT
Content-Type: application/json

{"items":["keyboard","mouse"]}
```

When the response expires, the cache can send a conditional request using `ETag` or `Last-Modified`.

### Strong ETag vs. weak ETag

A strong ETag typically looks like:

```http
ETag: "asset-abc123"
```

A weak ETag carries a `W/` prefix:

```http
ETag: W/"page-v17"
```

A strong validator indicates that representation data matches under HTTP's byte-level comparison requirements. A weak validator allows the server to consider two representations semantically equivalent without necessarily being byte-for-byte identical.

`If-None-Match` uses weak comparison when evaluating GET/HEAD conditions, so a weak ETag can be used for cache revalidation. `If-Match` uses strong comparison; `If-Range` also requires a strong validator if using an ETag. Therefore, weak ETags suit normal cache revalidation but not every write precondition or range operation.

An ETag does not have to be a content hash. A server can derive it from a version, metadata, or another representation identifier, as long as the validator has correct semantics and is not improperly reused.

### Last-Modified has limited resolution

`Last-Modified` is an HTTP-date timestamp, typically with one-second resolution. If content changes multiple times within the same second, this validator cannot distinguish every version. `ETag` is usually more suitable when exact version checks are needed.

## 9. Conditional requests with If-None-Match

When a cache holds an `ETag` for a stored response, it can send:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"
```

The origin compares the validator against the current representation:

- If the representation still matches the validator, the origin returns `304 Not Modified`.
- If the representation has changed, the origin returns a new response, typically `200 OK`, with the new body and new validator.

`304 Not Modified` contains no representation body. The cache retains the stored body and updates metadata per the 304 response and HTTP rules, then serves the stored representation as a freshly revalidated response.

Example:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: max-age=60
ETag: "catalog-v17"
```

Simple flow:

```mermaid
sequenceDiagram
    participant C as Browser / Cache
    participant O as Origin
    C->>O: GET /catalog + If-None-Match: "catalog-v17"
    O->>C: 304 Not Modified (no body)
    Note over C: Keep stored body, update metadata and freshness
    C->>C: Return stored representation to application
```

`304` saves bandwidth by avoiding resending the body, though it still incurs a request/round trip to the origin or upstream cache.

## 10. Conditional requests with If-Modified-Since

If a response has `Last-Modified`, the cache can send:

```http
GET /manual.pdf HTTP/1.1
Host: docs.example.test
If-Modified-Since: Sun, 29 Nov 2026 09:55:00 GMT
```

If the representation has not been modified after that timestamp, the server can return `304 Not Modified`. If modified, the server returns the new representation.

When a request contains both `If-None-Match` and `If-Modified-Since`, `If-None-Match` takes precedence in condition evaluation under HTTP rules; the server must not fall back to `If-Modified-Since` as a substitute when an ETag is present.

`If-Modified-Since` works for GET/HEAD revalidation, though it is less accurate than `ETag` due to timestamp resolution and potential clock or timestamp skew.

## 11. When to return 304 and when to return 200?

| Scenario | Origin response | Action taken by cache |
| --- | --- | --- |
| Validator still matches | `304 Not Modified` | Retain stored body, update metadata and freshness. |
| Representation changed | `200 OK` with new body | Replace old representation with new response. |
| No validator available | Typically sends full request | Receive new response if origin returns representation. |
| Invalid or unprocessable validator | Depends on condition and method | May receive full response or corresponding error. |

`304` is the normal outcome of a matching conditional GET/HEAD. It is not an error response and carries no new body to replace cached content.

If the origin returns `200 OK` after revalidation, the cache must process the new response per cache directives, validators, `Vary`, and storage rules. Never assume a new response is always cacheable: `no-store`, `private`, status codes, authorization, and other conditions still apply.

## 12. Revalidation does not mean reloading all data

Revalidation checks the validity of a stored copy. If the representation is unchanged, `304` lets the body be reused. If the representation has changed, the cache receives the new response.

Revalidation can be triggered in several ways:

- Response `Cache-Control: no-cache`: the cache must revalidate before reuse.
- Request `Cache-Control: no-cache`: instructs caches not to serve a stored response without revalidating for that request.
- Request `Cache-Control: max-age=0`: caps acceptable freshness at 0, typically triggering revalidation if a stored response exists.

`Pragma: no-cache` is a legacy compatibility mechanism supported by some clients/proxies; in modern HTTP, use `Cache-Control`.

Revalidation may terminate at an upstream cache rather than the origin if that upstream cache holds a matching response and can validate it. Thus, "revalidating" does not necessarily mean the request travels all the way to the final application server.

## 13. Request Cache-Control directives

Clients can also include directives in requests to control how caches handle them:

| Request directive | General meaning |
| --- | --- |
| `no-cache` | Do not use a stored response without revalidating first. |
| `no-store` | Instructs caches not to store the request and associated response. |
| `max-age=N` | Client only accepts responses whose age does not exceed N seconds. |
| `min-fresh=N` | Client requires a response with at least N seconds of remaining freshness. |
| `max-stale=N` | Client permits receiving a stale response by up to N seconds if other rules allow. |
| `max-stale` without value | Client accepts a stale response of any staleness unless mandatory directives forbid it. |
| `only-if-cached` | Client wants the cache to return a stored response; if unable, the cache may return `504 Gateway Timeout`. |

Request directives do not override security requirements or mandatory response directives. For example, `max-stale` does not permit a cache to ignore `must-revalidate`, `proxy-revalidate`, or `s-maxage` revalidation requirements at shared caches.

## 14. Invalidation: when must a cached copy be invalidated?

Freshness and invalidation answer two different questions:

- Freshness: is the copy still within the window where it can be used without asking the origin?
- Invalidation: has an event occurred making the copy no longer usable, even if its TTL has not expired?

An HTTP cache receiving a request with an unsafe method and observing a non-error response from the origin must invalidate stored responses for the target URI per HTTP rules. Examples of methods that can change state are `PUT`, `POST`, `PATCH`, and `DELETE`; which ones actually alter data depends on the application.

Example:

```http
DELETE /products/42 HTTP/1.1
Host: api.example.test
```

If a cache observes a successful response for this request, it must invalidate the stored response for the target URI according to invalidation rules. The cache may also invalidate URIs in `Location` or `Content-Location` if they share the same origin and meet standard conditions.

`GET` and `HEAD` are safe methods under HTTP semantics; caches do not infer that a GET changed a resource just because a server has unintended side effects. APIs should adhere to method semantics.

### Invalidation through one cache does not clear all other caches

HTTP invalidation only affects caches that directly observe the unsafe request and corresponding response. Browser caches, CDNs in other regions, or proxies off the request path will not observe the write operation.

Therefore, if an application updates data via an API and wants CDN-cached content to reflect changes immediately, a dedicated CDN purge/invalidation mechanism or versioned URL design is normally required. Never assume a single `DELETE` to the origin clears every distributed copy.

## 15. Purging and invalidation at CDNs

CDNs typically provide APIs or control planes to purge cache by:

- Specific URL.
- URL prefix or group per provider rules.
- Cache tags/surrogate keys attached to multiple representations.
- Entire zone or cache namespace when necessary.

Conceptual workflow example:

1. A user updates product `42`.
2. The backend commits the change successfully.
3. The backend or event system emits a purge signal for URL `/products/42` or tag `product-42`.
4. The CDN evicts or marks matching objects stale.
5. The next request to the CDN fetches the new representation from the origin or upstream cache.

Purge APIs and cache tags are outside core HTTP caching; syntax and semantics depend on the CDN provider. Retries, authentication permissions, rate limits, and event ordering must all be handled.

### Race between update and purge

If a purge occurs before the new data is committed, a subsequent request may reload old data and cache it. Therefore, the safe order is typically to commit data first, then emit the purge. In distributed systems, events may arrive late or duplicate; design idempotency and retry mechanisms accordingly.

## 16. Stale responses and stale-serving extensions

A stale response normally requires revalidation before reuse. However, in some systems, serving slightly outdated data is preferable to returning errors or making users wait.

### stale-while-revalidate

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Once the response exceeds its 60-second freshness, the cache can serve the stale copy for up to 30 seconds while performing background revalidation, if the cache supports this extension and applicable conditions permit.

### stale-if-error

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

If the origin returns an eligible error within the allowed window, the cache can serve the stale response for up to 300 seconds under this extension. It improves availability for content where staleness is tolerable.

Stale extensions do not mean every stale response is safe to serve. Never apply them to access permissions, financial balances, transaction states, or content requiring strong consistency if the product cannot tolerate outdated data.

`must-revalidate` and related requirements can restrict stale serving. Check how directives, cache types, and actually supported extensions interact on your platform.

## 17. Caching responses with Authorization, Cookie, and personal data

Shared caches must be especially careful with responses dependent on user identity.

### Authorization

Under HTTP caching rules, a shared cache must not reuse a response for a request containing `Authorization` unless the response includes explicit directives allowing shared caching, such as `public`, `s-maxage`, or `must-revalidate` under standard conditions. If an API returns personal data, never enable `public` merely to boost cache hit ratios.

### Cookie and Set-Cookie

The presence of `Cookie` in a request or `Set-Cookie` in a response is not automatically an HTTP command forbidding caching in every case. However, if the representation depends on session or user identity, the system must configure cache keys and directives properly. Many applications select `private` or `no-store` for personal responses.

Do not blindly include the entire `Cookie` header in the cache key without evaluation, as cookies often carry varied tracking or session values causing severe cache fragmentation. If content depends on a specific cookie, intentionally design vary/key handling and ensure no cross-user data leakage.

### Other headers

If a response varies by `Origin`, `Accept-Language`, `Accept-Encoding`, or another request header, consider the corresponding `Vary`. If a custom cache ignores a header affecting content, it may serve the wrong representation.

## 18. Cache poisoning and cache key mismatches

**Cache poisoning** occurs when an attacker tricks a cache into storing a response unsuitable for requests that other users will send, typically because the cache key does not fully reflect inputs altering the response.

For example, the origin generates content based on an `X-Forwarded-Host` header, while the CDN omits that header from its cache key or fails to normalize it properly. An attacker can send a malicious value so the poisoned response gets cached and served to subsequent requests.

Risk mitigations:

- Trust forwarding headers only when overwritten by trusted proxies; never blindly trust client-supplied values.
- Ensure cache keys/`Vary` capture every header influencing the representation.
- Normalize host, path, query, and headers consistently across CDN, reverse proxy, and origin.
- Do not cache error responses or user-specific responses unless policy explicitly permits.
- Inspect discrepancies in how URLs, query parameters, and headers are parsed across layers.
- Restrict or strip unnecessary headers before forwarding to the origin.

Faulty cache keys not only hurt correctness but can also cause cache poisoning, cache deception, or private data exposure.

## 19. Practical examples with curl

### Inspecting response headers

```bash
curl -sS -D - -o /dev/null https://example.test/assets/app.js
```

`-D -` prints response headers to stdout; `-o /dev/null` discards the body to make cache metadata easy to read.

### Sending a conditional request with ETag

```bash
curl -i https://api.example.test/catalog
```

Suppose the response includes:

```http
ETag: "catalog-v17"
```

Send the next request:

```bash
curl -i \
  -H 'If-None-Match: "catalog-v17"' \
  https://api.example.test/catalog
```

If the representation is unchanged and conditions match, the origin can return `304 Not Modified`.

### Requesting revalidation

```bash
curl -i \
  -H 'Cache-Control: no-cache' \
  https://api.example.test/catalog
```

This request instructs caches not to serve a stored response without revalidating. Actual behavior also depends on caches along the path and their configuration.

### Observing CDN caching

CDNs may add proprietary diagnostic headers such as `Age`, `Via`, `X-Cache`, `CF-Cache-Status`, or similar headers. These headers do not share uniform semantics across providers. Use them to observe hit/miss/revalidation, without treating a specific CDN's header names as a universal HTTP standard.

## 20. Designing a cache strategy around data lifecycle

A practical design approach classifies resources by change frequency and sensitivity:

| Content type | Common strategy | Rationale |
| --- | --- | --- |
| JS/CSS/images with hash in URL | Long TTL, optionally `immutable` | New URLs represent new content. |
| Application HTML | `no-cache` with ETag | Browser stores body but checks freshness on use. |
| Rarely changing public API | Suitable `max-age` and `s-maxage` | Safely shared between clients and CDN. |
| Rapidly changing public API | Short TTL, validators, and purge | Shrinks stale window and saves body when unchanged. |
| Per-user/session responses | `private` or `no-store` per requirements | Prevents shared caches from serving wrong user data. |
| Transactional data requiring freshness | Strict revalidation or no caching | Prevents displaying stale state causing wrong decisions. |

When designing, answer:

1. Which URI components and request headers does the representation depend on?
2. Who may store it: browser, proxy, or CDN?
3. How stale can the data be at most?
4. What validator enables bandwidth-saving revalidation?
5. Which update events require purging or invalidation?
6. When the origin fails, is serving stale acceptable?
7. Does the cache key properly isolate users, languages, encodings, and tenants?
8. How will hits, misses, staleness, revalidation, and purges be observed?

## 21. Common misconceptions

- **"Expired TTL means the data is wrong."** Expired freshness only means the cache must revalidate or follow valid stale policy; the representation itself may still be unchanged.
- **"no-cache means do not store."** `no-cache` allows storage, while requiring revalidation before reuse.
- **"private means do not store."** `private` forbids shared caches from storing; private caches may still store if other conditions permit.
- **"no-store erases all copies across the Internet."** The directive governs HTTP cache behavior within its scope; it does not replace endpoint security, log policies, or other protections.
- **"304 is a useless empty response."** The cache retains its stored body and updates metadata, avoiding re-downloading the payload.
- **"ETag is always a content hash."** ETag is a server-defined validator, not strictly required to be a content hash.
- **"Set-Cookie automatically disables caching."** This header is not a no-cache directive; personal data requires explicit `private`/`no-store` and proper cache keys.
- **"A DELETE to origin automatically purges all CDNs."** Caches only invalidate based on unsafe requests/responses they observe; distributed purging usually needs a dedicated API.
- **"Vary is just metadata."** `Vary` affects how caches match requests and can decide whether the right representation is served.
- **"stale-while-revalidate is always safe."** Use it only when the product tolerates bounded staleness and data does not demand strong consistency.
- **"A cache hit is always good."** A cache hit for the wrong user or wrong variant is a correctness failure and potentially a security incident.

## 22. Workflow for diagnosing stale cached data

When clients receive outdated content or do not see a newly deployed change, check in order:

1. Identify whether the response is served from browser cache, service worker, reverse proxy, or CDN.
2. Inspect `Cache-Control`, `Date`, `Age`, `Expires`, `ETag`, `Last-Modified`, and `Vary`.
3. Compute whether the response is still fresh or stale; do not look solely at the TTL configured on the origin.
4. Check if the request includes `If-None-Match` or `If-Modified-Since` and whether the origin returns `304` or `200`.
5. Verify the cache key contains the right host, path, query, and headers declared in `Vary`.
6. Confirm the data update committed before the purge ran.
7. Verify the purge reached the right zone, URLs, tags, and all necessary POPs per provider policy.
8. Check whether another upstream cache is still holding an old response.
9. If responses depend on user/session, check `private`, `no-store`, Authorization, Cookie, and tenant isolation.
10. After fixing, test first requests, repeated requests, revalidation, and `Vary` variants.

A single `curl` from one machine does not necessarily represent all CDN POPs or browser caches. Observe from the relevant locations and cache layers.

## 23. Self-check exercises

### Exercise 1: Remaining freshness

A response has `Cache-Control: max-age=600` and arrives at a cache with `Age: 240`. Ignoring minor timing factors, roughly how many seconds of freshness remain?

**Solution:** (600 - 240 = 360) seconds. The 600-second clock does not restart from when the cache received the response.

### Exercise 2: Choosing directives

A JavaScript file has a content hash in its filename and its URL changes whenever content changes. What caching strategy can be chosen?

**Solution:** A long TTL, such as `Cache-Control: public, max-age=31536000, immutable`, provided the build process guarantees a new URL for new content and never overwrites old URLs.

### Exercise 3: no-cache vs. no-store

An HTML page can be stored in the browser, but must verify the latest content before being displayed again. Which directive should be considered?

**Solution:** `Cache-Control: no-cache` paired with an ETag or Last-Modified so the browser revalidates. `no-store` would instruct the cache not to store the response at all.

### Exercise 4: Conditional request

A cache stores a body with `ETag: "v7"`. A revalidation request sends `If-None-Match: "v7"`; the origin confirms the representation has not changed. What is the appropriate response and what does the cache do?

**Solution:** The origin returns `304 Not Modified` without a body. The cache retains the stored body, updates metadata/freshness, and reuses that representation.

### Exercise 5: Vary

The origin returns content based on `Accept-Language` without sending `Vary: Accept-Language`. What is the risk?

**Solution:** A cache could treat Vietnamese and English responses as the same variant and serve the wrong language. Declare `Vary` or design an equivalent cache key.

### Exercise 6: Invalidation

The backend updates a product in the database, then a client sends `DELETE /products/42` to the origin. Can we conclude that every CDN has cleared the product cache?

**Solution:** No. Only caches observing the unsafe request and response perform HTTP invalidation per rules. CDNs elsewhere usually need purging through a dedicated mechanism.

## Key takeaways

- HTTP caches use cache keys to match responses to requests; `Vary` expands matching across request headers.
- Fresh responses can be reused without revalidation; stale responses normally need revalidation or permitted stale policies.
- `max-age`, `s-maxage`, `Expires`, `Date`, and `Age` determine freshness and response age; `Age` must not be ignored when receiving responses from upstream.
- `no-cache` allows storage but requires revalidation; `no-store` prohibits storage; `private` forbids shared caches from storing responses.
- `ETag` and `Last-Modified` are validators; conditional requests use `If-None-Match` or `If-Modified-Since`.
- `304 Not Modified` sends no new body; the cache keeps the stored body and updates metadata upon revalidation.
- Invalidation after unsafe methods affects only caches observing the request/response; CDN purging typically needs a separate mechanism.
- `stale-while-revalidate` and `stale-if-error` are extensions allowing bounded stale serving; use only when staleness is acceptable for the data.
- Responses depending on user/session need appropriate `private`, `no-store`, cache keys, and `Vary` to prevent data leaks.
- When diagnosing stale data, check each cache layer, freshness, validators, `Vary`, cache keys, purges, and commit-before-purge ordering.
