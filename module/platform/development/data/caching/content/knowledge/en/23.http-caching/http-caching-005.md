# The Role of max-age, s-maxage, Age, and Expires

## 1. Four Headers Determining Whether an HTTP Response Is Fresh

In **DATA_CACHING**, we learn how to design caches to reduce latency and data source load while controlling correctness, freshness, capacity, and operational efficiency. With Caffeine or Redis, TTL is typically configured directly on each entry. At the **HTTP** layer, however, a response may pass through **browser → CDN → reverse proxy → Spring Boot application**, and each cache must determine whether **the response is still *fresh* or already *stale*** before deciding to serve it again.

The four central elements of **HTTP Caching** are:

- **`Cache-Control: max-age=N`**: maximum freshness lifetime of the response in **seconds**; applies to private and shared caches unless overridden by precedence rules.
- **`Cache-Control: s-maxage=N`**: freshness lifetime dedicated **exclusively to shared caches**, such as CDNs and proxies; when present, it takes precedence over `max-age` and `Expires` at shared caches.
- **`Age: N`**: estimated time **since the response was generated or successfully validated at the origin**, in seconds per HTTP caching semantics; not a directive to set a TTL.
- **`Expires: <HTTP-date>`**: an **absolute** timestamp after which the response is considered stale, typically serving as the freshness source when no applicable `max-age`/`s-maxage` exists.

Example:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Expires: Tue, 01 Dec 2026 10:10:00 GMT
Age: 70
Content-Type: application/json

{"id":42,"name":"Bàn học","version":8}
~~~

At the moment of observation, if `Age` is roughly **70 seconds**:

- **Browser/private cache:** `max-age=60`, so this copy is **stale** under its 60-second budget.
- **CDN/shared cache:** `s-maxage=300`, so by age it may still have roughly **230 seconds of freshness** if no other constraints apply.
- **`Expires` at 10:10** does not make the response fresher at those caches: higher-precedence freshness directives are present.
- **`Age` does not add TTL**: it indicates how much of the freshness budget has already been consumed.

This example compares the layers; a response may also be subject to `no-store`, `private`, authorization, `Vary`, status-code cacheability, operational errors, and CDN-specific conditions.

## 2. Seeing the Full Path: Freshness Differs at Every Tier

~~~mermaid
flowchart LR
    B["Browser: private cache"] --> C["CDN: shared cache"]
    C --> P["Reverse proxy: shared cache"]
    P --> S["Spring Boot origin"]
    S --> L["Caffeine / Redis server-side cache"]
    L --> D[("Authoritative data source")]
    S -. "Cache-Control, Date, Expires, ETag" .-> P
    P -. "Age / response" .-> C
    C -. "Age / response" .-> B
~~~

The HTTP layer and application cache layer have distinct responsibilities:

| Tier | Typical cached unit | Freshness policy | What a HIT saves |
| --- | --- | --- | --- |
| Browser | HTTP response by URL and `Vary` | `max-age`, `Expires`, other directives | Network round trip to CDN/origin |
| CDN | Shared HTTP response across eligible users | `s-maxage`, or `max-age`/`Expires` | Round trip from edge to origin |
| Reverse proxy | HTTP response in intermediate infrastructure | Shared-cache directives and proxy config | Application load |
| Spring Cache / Caffeine | Method results/Java objects per JVM | `expireAfterWrite`, capacity/eviction | Computation/lookup and internal network |
| Server-side Redis | Application key/values placed in Redis | Redis TTL/maxmemory/invalidation | Database/source QPS |

**HTTP `max-age` does not adjust Caffeine or Redis TTLs.** A `@Cacheable` method can HIT Redis while the browser sends a new request; conversely, the browser can return a stale response right on the device without contacting Spring Boot at all.

In multi-JVM systems, synchronizing HTTP CDNs and invalidating Caffeine/Redis are separate problems. Response headers govern **HTTP cache** behavior under protocol rules; they do not automatically send Redis `DEL` or heap `invalidate(key)`.

## 3. Fresh, Stale, Retained, and Revalidated Are Four Distinct States

A cached response can be in these states:

1. **Fresh:** still within the freshness lifetime computed from policy and current age; can be served again if other reuse conditions hold.
2. **Stale:** past its freshness lifetime; normally must be **revalidated** or fetched anew before serving, unless protocols/directives allow serving stale.
3. **Retained:** the entry still resides in cache memory/disk despite being stale; **stale does not mean immediately deleted**.
4. **Revalidated:** the cache sends conditions like `If-None-Match` to origin, receives `304 Not Modified`, and updates metadata so it can reuse the stored payload.

~~~mermaid
flowchart TD
    Q["Request reaches HTTP cache"] --> K{"Matching stored response?"}
    K -->|"No"| O["Request to origin"]
    K -->|"Yes"| F{"Response still fresh?"}
    F -->|"Yes"| H["Serve HIT if contract permits"]
    F -->|"No"| R{"Can revalidate?"}
    R -->|"Yes"| V["If-None-Match / If-Modified-Since"]
    V -->|"304"| M["Update metadata, reuse old body"]
    V -->|"200"| N["Replace response with new body"]
    R -->|"No"| O
    O --> N
~~~

**TTL is not an absolute immediate eviction rule on expiration.** Caches can keep stale entries to revalidate, serve under permitted stale rules, or await capacity eviction. Distinguish **freshness decisions** from **storage/reclamation decisions**.

## 4. max-age: Relative Freshness Time Budget

An origin serving a public resource:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=120
ETag: "product-42-v8"
Content-Type: application/json

{"id":42,"version":8}
~~~

`max-age=120` means the response has a **120-second freshness lifetime**, measured by HTTP response age. It **does not** mean each downstream cache gets a fresh 120 seconds from the moment it received the response, regardless of how long the CDN already held it.

If a CDN held the response for 80 seconds and then the browser receives it with `Age: 80`, the browser must not give it **another 120 seconds**. Simplified, remaining freshness is roughly:

\[
\text{freshness remaining}=\max(0,\ 120-\text{current age}).
\]

**`max-age` takes a non-negative integer of seconds**, e.g., `max-age=0`. Zero makes the response typically stale immediately upon reuse unless revalidated; it does not mean "do not store."

### Misconceptions About max-age

| Misconception | Correct understanding |
| --- | --- |
| Every HIT resets another 120 seconds | A HIT does not refresh freshness lifetime |
| `max-age` is Redis `EXPIRE` | They are policies for two different tiers |
| `max-age=0` equals `no-store` | The response may still be stored for revalidation |
| Fresh means DB data surely has not changed | Headers are freshness contracts, not proofs of source immutability |
| Longer `max-age` always saves money | Can raise stale risk and purge costs when source changes |

### Response max-age and Request max-age Play Different Roles

Response header:

~~~http
Cache-Control: public, max-age=120
~~~

is the freshness policy **issued by the origin**. A request header such as:

~~~http
GET /products/42 HTTP/1.1
Cache-Control: max-age=0
~~~

is a client requirement regarding the response age it will accept; it **does not modify the TTL declared by the server**. Many clients send `Cache-Control: no-cache` to demand revalidation before reuse, subject to intermediary policies.

## 5. s-maxage: Freshness Dedicated to Shared Caches

`s-maxage` (*shared max age*) targets **shared caches** such as CDNs and reverse proxies. Private browser caches normally do not use it in place of `max-age`.

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=30, s-maxage=300
Content-Type: application/json
~~~

Interpretation:

- **Browser:** freshness lifetime is **30 seconds** per `max-age=30`.
- **CDN/shared proxy:** freshness lifetime is **300 seconds** per `s-maxage=300`.
- Allows serving a public resource from the CDN longer than in browsers while keeping browsers checking the CDN more frequently.
- When a CDN serves a HIT, check **current Age**. If `Age` is already 280 seconds, the CDN only has about 20 seconds of freshness left, not a fresh 300 seconds.

`s-maxage` **takes precedence over both `max-age` and `Expires` at shared caches**. Under HTTP caching semantics, `s-maxage` also carries a stale revalidation requirement equivalent to `proxy-revalidate` for shared caches, unless a protocol- and policy-permitted stale serving mechanism applies. Do not treat it as a guarantee that every CDN deletes entries the instant `Age` crosses the threshold.

### When to Use s-maxage Different from max-age?

For example, a public product description page needing:

- Browsers to pick up updates fairly often: `max-age=15`.
- CDN to offload origin: `s-maxage=180`.
- When product names/images change, origin/CDN has **purge or versioned URLs** so updates do not wait 180 seconds if the SLA demands prompt display.

**If price, inventory, access rights, or personal data change rapidly**, raising `s-maxage` to boost hit rates can break the contract. Separate cacheable resources (public descriptions, versioned-URL images) from transactional decision data.

## 6. Age: Consumed Response Age, Not Bonus TTL

When an HTTP cache sends a stored response, it normally supplies `Age` to convey an **estimate of response age**. Units are non-negative seconds.

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=120, s-maxage=300
Age: 95
~~~

`Age: 95` means the response has accumulated roughly 95 seconds since origin creation or successful validation per HTTP calculation. It **does not** mean 95 seconds remain, nor does it mean "configured TTL is 95 seconds."

With the headers above:

| Evaluator | Freshness lifetime | Observed Age | Remaining freshness (simple subtraction) |
| --- | ---: | ---: | ---: |
| Browser/private cache | 120 s | 95 s | ~25 s |
| CDN/shared cache | 300 s | 95 s | ~205 s |

In transit from cache to client, network latency and additional resident time increase **current age**. The subtraction in the table gives useful intuition; strict HTTP evaluation may account for `Date`, upstream `Age`, response delay, and resident time.

### Age Aids Diagnostics, Yet Does Not Prove Everything

- Increasing `Age` across requests signals a response is being reused at an intermediate cache.
- `Age` near 0 does not prove origin just queried the database: origin may have HIT Caffeine/Redis.
- A response lacking `Age` does not prove there are no caches on the path; it could be an origin response, a non-standard intermediary, or unobserved hop.
- `Age` can be updated after **revalidation** without changing the payload body.
- `Age` exceeding `max-age` shows the response is stale under that policy, yet can appear when a cache is permitted to serve stale under specific conditions or is misconfigured.
- Never use `Age` to verify **`sourceVersion`** or access-control constraints.

## 7. HTTP Age Calculation: Date, Age, and Resident Time

An HTTP caching semantics model uses these variables:

- `request_time`: when the cache sent the request upstream.
- `response_time`: when the cache received the response from upstream.
- `date_value`: timestamp in the response's `Date` field.
- `age_value`: value of the `Age` field if present (defaulting per algorithm if absent).
- `now`: time at which freshness is evaluated.

The steps to compute **`current_age`** are typically summarized as:

\[
\begin{aligned}
\mathrm{apparent\_age}
 &=\max(0,\mathrm{response\_time}-\mathrm{date\_value}),\\
\mathrm{response\_delay}
 &=\mathrm{response\_time}-\mathrm{request\_time},\\
\mathrm{corrected\_age\_value}
 &=\mathrm{age\_value}+\mathrm{response\_delay},\\
\mathrm{corrected\_initial\_age}
 &=\max(\mathrm{apparent\_age},\mathrm{corrected\_age\_value}),\\
\mathrm{resident\_time}
 &=\mathrm{now}-\mathrm{response\_time},\\
\mathrm{current\_age}
 &=\mathrm{corrected\_initial\_age}+\mathrm{resident\_time}.
\end{aligned}
\]

This explains the standard HTTP caching age algorithm (RFC 9111). Typical applications **do not need to reimplement** it; browsers, CDNs, and proxies implement it. Operations teams must understand it to avoid misreading a single `Age` header.

**Quantitative example:** cache receives a response at 10:02:00 with upstream `Date` 10:01:45 and `Age: 10`; the prior request started at 10:01:59; at 10:02:20 the cache re-evaluates.

- `apparent_age = 15` seconds.
- `response_delay = 1` second.
- `corrected_age_value = 10 + 1 = 11` seconds.
- `corrected_initial_age = max(15, 11) = 15` seconds.
- `resident_time = 20` seconds.
- **`current_age = 35` seconds**.

With `max-age=60`, roughly 25 seconds of freshness remain by age. A downstream cache must never just compute `60 - 10 = 50` from upstream `Age` while ignoring `Date` and resident time.

## 8. Expires: Absolute Deadline Expressed as HTTP-Date

`Expires` differs from `max-age` by specifying **a point in time** rather than a duration:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Expires: Tue, 01 Dec 2026 10:05:00 GMT
Content-Type: text/css
~~~

When no higher-precedence relative directive applies, `Expires - Date` yields an **ideal freshness lifetime of about 300 seconds**. When an intermediary receives a response already at `Age` 120 seconds, it must not add another 300 seconds.

Notes:

1. `Expires` uses a valid HTTP-date, normally GMT, not an integer number of seconds.
2. If `Expires` is before or equal to `Date`, the response is generally stale immediately in terms of freshness.
3. If `Expires` has an invalid value, caches follow invalid-date rules; **never assume it means infinite lifetime**.
4. Origin and intermediary clocks may drift; `Date` and the age algorithm enable relative HTTP evaluation rather than relying blindly on the client's clock.
5. If an applicable `Cache-Control: max-age` is present, **`Expires` is ignored for freshness determination**.
6. For shared caches when `s-maxage` is present, **`s-maxage` takes precedence**.
7. `Expires` passing does not mean the payload was physically deleted immediately or that the source data changed.

**New applications should prefer explicit `Cache-Control`** to express duration and scope. `Expires` still matters for legacy systems, static assets, and intermediaries; when sending both, avoid conflicting values that complicate diagnostics.

## 9. Freshness Precedence Table: Who Listens to Which Header?

| Headers in response | Browser/private cache | CDN/shared cache | Notes |
| --- | --- | --- | --- |
| `max-age=60` | 60 s | 60 s | Same budget per standard if no other conditions apply |
| `s-maxage=300` and `max-age=60` | 60 s | 300 s | `s-maxage` takes precedence only in shared caches |
| `max-age=60` and `Expires` in 1 hour | 60 s | 60 s | `max-age` overrides `Expires` |
| `s-maxage=300` + `Expires` in 1 hour, no `max-age` | Per `Expires` or applicable freshness rules | 300 s | Browser ignores `s-maxage` |
| Only `Expires` 5 minutes after `Date` | 5 min, minus age | 5 min, minus age | No fresh timer granted per hop |
| Only `Age: 90` | Creates no freshness lifetime | Creates no freshness lifetime | `Age` is age, not TTL policy |
| `no-store, max-age=300` | Must not store per `no-store` | Must not store per `no-store` | `no-store` is not overridden by `max-age` |
| `private, max-age=300` | May store privately under conditions | Must not shared-cache full response | Keeps private data out of CDN |

**Short rule:**

- Shared cache: **`s-maxage` → `max-age` → `Expires`**, when directives/headers are present and valid per standard.
- Private cache: **`max-age` → `Expires`**, ignoring `s-maxage` as an override.
- **`Age` is used at every step** to evaluate remaining freshness; it does not sit inside the *freshness lifetime* precedence chain.
- `no-cache`, `no-store`, `private`, `must-revalidate`, and storage/reuse rules can alter the outcome; **fresh does not guarantee safe shared reuse**.

## 10. Two-Tier HTTP Remaining-Time Problem

Given an origin emitting a response at 10:00:00 GMT:

~~~http
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=45, s-maxage=240
Expires: Tue, 01 Dec 2026 10:20:00 GMT
ETag: "catalog-v8"
~~~

The CDN receives and serves the response when it already has **Age approximately 100 seconds**:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=45, s-maxage=240
Age: 100
ETag: "catalog-v8"
~~~

**Question 1:** May the CDN consider the response fresh by age?

- Yes, because `s-maxage=240` applies to shared caches; roughly `240 - 100 = 140` seconds remain.
- Do not use `Expires` at 10:20 to extend it; `s-maxage` takes precedence.

**Question 2:** May a browser receiving this response use it offline without revalidating for another 45 seconds?

- **No.** The browser applies `max-age=45`, yet the age is already ~100; the received copy is stale for the browser.
- The browser may still **store** the response for later revalidation if other conditions permit. Do not confuse stale with immediate deletion.

**Question 3:** If changed to `s-maxage=80`, how does the CDN handle Age 100?

- The response is **stale for the shared cache** absent stale-serving rules; normally requires revalidation or fetching a new response before reuse.
- A valid `ETag` allows conditional revalidation to receive `304` instead of downloading the full body.

**Question 4:** What if only `Expires` and `Date` remain?

- Freshness lifetime is roughly 20 minutes; after 100 seconds of `Age`, roughly 1,100 seconds remain by simple subtraction—not a fresh 20 minutes per tier.

## 11. Whether a Response Is Cacheable: TTL Is Not Everything

Do not treat `max-age=300` as a blanket license to share every response. Storage and reuse depend on many factors:

| Factor | Question to verify |
| --- | --- |
| HTTP method | GET/HEAD are common; POST is conditionally cacheable per standard and real support |
| Status code | Is it among statuses storable/reusable per rules or explicit directives? |
| `Cache-Control` | Are `no-store`, `private`, `no-cache`, `must-revalidate` present? |
| `Authorization` request | Is the shared cache permitted to store/reuse under special rules? |
| `Vary` | Does the representation depend on `Accept-Encoding`, `Accept-Language`, or other request headers? |
| Cookies/session | Is the response personalized by session yet mistakenly marked `public`? |
| Cache key | Does the CDN include path, query, host, and required dimensions in the key? |
| CDN policy | Do custom cache rules override origin headers, drop queries, or clamp TTLs? |
| Correctness contract | Is an HTTP response fresh for up to 300 seconds acceptable to business logic? |

For requests with `Authorization`, shared HTTP caches are restricted by default from storing/reusing responses, **except when explicit standard-qualifying directives** such as `public`, `s-maxage`, or `must-revalidate` apply in permitted contexts. Never see `s-maxage` and slap `public` onto access-controlled data.

**`Set-Cookie` itself is not a universal cache-control directive forbidding storage**, so never rely on it to protect personal data. If a response contains private profiles, tokens, identifiers, or account state, set proper `private`/`no-store` policies and test shared cache configuration.

## 12. no-cache, no-store, private, public: Easily Confused with max-age

~~~http
Cache-Control: no-cache
~~~

**`no-cache` does not mean "do not store"**: caches may store it yet must not reuse the response to satisfy subsequent requests without successful origin revalidation under applicable conditions.

~~~http
Cache-Control: no-store
~~~

**`no-store`** directs caches not to store the response per HTTP caching policy. This is usually the right choice for sensitive data that must not persist in browsers/CDNs, though other layers like logs and server-side caches still need protection.

~~~http
Cache-Control: private, max-age=60
~~~

**`private`** states the response is for private caches (e.g., browsers) and **shared caches must not store the full response** per the non-field-list directive. Suitable for user data cacheable locally within allowed bounds, not reusable across users at CDNs.

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

**`public`** allows shared caches to store under appropriate conditions, yet does not replace security, authentication, variation, source freshness, or other cacheability constraints.

**Core distinction:** `max-age`/`s-maxage` determine *how long fresh*, whereas `no-store`/`private` and other rules govern *whether and within what scope it may be stored and reused*. `Age` reports *how old*, and `Expires` expresses *an absolute deadline* when needed.

## 13. When Stale: ETag and Last-Modified Save Payload Bytes

A stale response does not necessarily require re-downloading the body from scratch. Origin can emit validators:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=30, s-maxage=180
ETag: "product-42-v8"
Last-Modified: Tue, 01 Dec 2026 09:50:00 GMT
Content-Type: application/json

{"id":42,"name":"Bàn học","version":8}
~~~

When the CDN considers the response stale, it can revalidate:

~~~http
GET /api/public/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v8"
~~~

If the representation has not changed, origin can return:

~~~http
HTTP/1.1 304 Not Modified
Date: Tue, 01 Dec 2026 10:03:10 GMT
Cache-Control: public, max-age=30, s-maxage=180
ETag: "product-42-v8"
~~~

After processing `304` under HTTP semantics, the cache **reuses the stored 200 body** and updates relevant metadata. `304` carries no JSON body itself; nor does it mean "cache cleared" or "every 304 resets browser Age to exactly 0."

If the representation changed to v9, origin returns **200 with the new body and new validator**:

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:03:10 GMT
Cache-Control: public, max-age=30, s-maxage=180
ETag: "product-42-v9"
Content-Type: application/json

{"id":42,"name":"Bàn làm việc","version":9}
~~~

**`ETag` must represent the exact returned representation**, not just a database row. If the body changes by locale, permissions, schema, encoding, or projection, the validator must reflect those differences.

### How Does ETag Differ from Last-Modified?

| Validator | Mechanism | Warning |
| --- | --- | --- |
| `ETag` | Token comparing representation/version per HTTP semantics | Build accurately per response variant; strong/weak validators exist |
| `Last-Modified` | Modification timestamp as HTTP-date | Coarse resolution; may miss updates close together |
| `If-None-Match` | Request asking origin if ETag still matches | Under HTTP, takes precedence over `If-Modified-Since` when both are present |
| `If-Modified-Since` | Condition based on modification time | Weaker than version/ETag for rapidly changing content |

**Freshness** and **validation** differ: `max-age` dictates how long a cache serves without asking; `ETag` enables cheap checking once revalidation is needed. For critical APIs, validator/revalidation must still check an authoritative source rather than merely comparing against a stale server-side cache entry.

## 14. stale-while-revalidate and stale-if-error: When High Age Still Yields HIT

Beyond the main four headers, HTTP caching provides extensions for serving stale under permitted conditions:

~~~http
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=20, stale-if-error=60
~~~

Concepts:

- `stale-while-revalidate=20`: when a response just became stale, a supporting cache may serve the prior copy within a **permitted stale window** while performing revalidation.
- `stale-if-error=60`: when upstream hits policy-defined errors, the cache may serve the stale copy for an extra window to mitigate failures.
- Numbers represent **extension durations after freshness lifetime**, not directives modifying `Age` or resetting freshness.
- Execution depends on cache implementation, HTTP semantics, and restricting directives (e.g., mandatory revalidation, data safety); never assume every CDN/browser supports or applies them identically.

For example, if a CDN applies `s-maxage=120`, at age 125 seconds the response is stale in terms of freshness, yet may fall within `stale-while-revalidate` if policy allows. Seeing `Age > s-maxage` and concluding "definitely a CDN bug" is premature, yet never treat it as proof the data is fresh.

### Do Not Use stale-if-error for Every Decision Type

Serving a product image description 60 seconds stale during an origin outage can be acceptable. Checkout prices, newly revoked permissions, or "in stock" reservations **cannot be safeguarded solely by stale responses**. Freshness/correctness SLOs must be set per endpoint.

## 15. Vary: HTTP Cache Keys Must Reflect Representation Versions

Suppose the same URL returns different content by language:

~~~http
GET /api/public/products/42 HTTP/1.1
Accept-Language: vi-VN
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=180
Vary: Accept-Language
Content-Language: vi
~~~

If another caller sends `Accept-Language: en-US`, the shared cache must not reuse the Vietnamese representation as if the response had not changed. `Vary` identifies which **request header fields** affect selection of stored responses.

Dimensions to consider:

| What changes the representation | How to manage |
| --- | --- |
| `Accept-Encoding` | `Vary: Accept-Encoding` is usually vital with gzip/br |
| `Accept-Language` | `Vary: Accept-Language` if origin truly varies by language |
| URL path / query | Cache key must retain data-affecting query parts; CDN defaults may differ |
| Host/domain | Never collapse responses across distinct hosts/tenants |
| Session/cookie | Avoid shared caching for personal data; `Vary: Cookie` is not a safe default fix |
| Authorization/permission | Use `private`/`no-store` or explicit auth contracts; never use `Vary` as authorization |

**`Vary` does not fix misconfigured CDN keys**, such as a CDN stripping tenant-filtering query parameters or ignoring critical headers during key construction. Moreover, varying arbitrarily on cookies creates too many variants, lowers hit rates, and introduces security risks.

The `Age` of one variant does not prove another variant has the same age. Debug by URL, method, `Vary` fields, and request headers that genuinely affect content.

## 16. HTTP Caching for Personal Content: Preventing Cross-User Leaks

For account data:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":"...","balance":"..."}
~~~

Setting `private, no-store` is a conservative default for sensitive responses. `no-store` expresses the intent not to store; `private` reinforces that it is not for shared caches. The system must still secure TLS, sessions, authorization, logs, tokens, and server-side caches.

Dangerous if you write:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600, s-maxage=3600
Set-Cookie: session=...
Content-Type: application/json
~~~

when the body actually depends on user/cookie. **`public` can make shared caches treat the response as cacheable where permitted**, risking one user reading another's body if cache keys/`Vary`/policies fail. Cookies do not guarantee HTTP caches won't store the response.

Where public and personalized APIs mix, **split endpoints/payloads**, for example:

- `GET /public/products/42`: public product description, HTTP-cacheable at CDN.
- `GET /me/cart`: private cart data, never served by shared caches.
- `POST /checkout/confirm`: authoritative source transaction; never rely on stale browser/CDN responses.

Freshness headers must never be used to decide whether a user has access permissions.

## 17. Spring Boot Example: Explicitly Publishing max-age and s-maxage

In Spring MVC, you can build response headers directly with `ResponseEntity`. Example for a **session-independent public representation**:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicProductController {
    private final ProductQueryService query;

    public PublicProductController(ProductQueryService query) {
        this.query = query;
    }

    @GetMapping("/api/public/products/{id}")
    public ResponseEntity<ProductView> find(@PathVariable long id) {
        ProductView view = query.publishedView(id);
        String etag = "\"product-" + view.id()
                + "-v" + view.representationVersion() + "\"";

        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL,
                        "public, max-age=30, s-maxage=180")
                .header(HttpHeaders.VARY, "Accept-Language")
                .eTag(etag)
                .body(view);
    }
}
~~~

`ProductQueryService` and `ProductView` are illustrative application types. **Add `Vary: Accept-Language` only if the representation actually depends on request language**; real code must pass/resolve locale explicitly. The ETag name here is also illustrative: **`representationVersion`** must change whenever any significant byte or semantic aspect of the body changes, including locale/schema; never use just `productId` or DB version if other factors alter the response.

Real applications must handle 404/403, status caching, ETag validator matching, and `304 Not Modified` via Spring `WebRequest`/conditional request support or verified mechanisms. **Adding an ETag on 200 does not mean this controller automatically optimizes all conditional GETs into 304.**

### For Private Data

~~~java
@GetMapping("/api/me/preferences")
public ResponseEntity<UserPreferences> preferences() {
    UserPreferences value = preferencesService.forAuthenticatedUser();
    return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(value);
}
~~~

This example omits principal extraction and authorization; in real systems, user identity must come from a trusted security context. Never add `public` or `s-maxage` just to raise hit rates on private content.

## 18. HTTP Caching and Spring Cache @Cacheable: Two Separate Contracts

A service can be cached inside the JVM/Redis:

~~~java
@Service
public class ProductQueryService {
    @Cacheable(
        cacheNames = "publishedProduct",
        key = "#p0"
    )
    public ProductView publishedView(long id) {
        return repository.readPublishedView(id);
    }
}
~~~

While the controller emits:

~~~http
Cache-Control: public, max-age=30, s-maxage=180
~~~

Here:

- `@Cacheable` only orchestrates reading results from `CacheManager` by key and provider.
- HTTP caching only orchestrates **responses** at browsers/CDNs/reverse proxies.
- Redis may have a 300-second TTL, Caffeine 20 seconds, and the HTTP CDN 180 seconds. **No automatic rule forces the three TTLs to match.**
- An HTTP response HIT at the CDN **never calls Spring Boot**, so server-side `@CacheEvict` does not know a cached copy exists out on the CDN.
- A stale Redis HIT can cause origin to emit a fresh 200 **with a new `Date` and fresh `max-age`**, inadvertently letting HTTP caches hold business-stale data longer.
- A short `max-age` cannot fix a stale source: the browser asks again and receives the same outdated data from Redis.

**TTLs must be designed across the end-to-end data flow**, not by tuning each tier in isolation. When the source changes, you may need to invalidate DB-derived caches across Spring, Redis, and CDN accordingly, or accept a measured stale budget.

## 19. When Multi-Tier TTLs Stack Up to Create Longer Stale Windows Than Expected

Suppose:

- Redis server-side cache retains snapshot v7 for **300 seconds** from an earlier load.
- CDN applies `s-maxage=180`.
- Browser applies `max-age=30`.

Around second **299**, origin receives a request from the CDN and **HITs Redis v7**, even though the DB already has v8. Origin emits a new HTTP response with current `Date` and `s-maxage=180`. The CDN stores it and can serve v7 for almost the **next 180 seconds**. Near the end of the CDN window, a browser receives v7 and might keep using it up to **30 seconds** if fresh under browser policy (subject to `Age` and `s-maxage`/`max-age`).

**Important:** in an example with `max-age=30` and `s-maxage=180`, a browser receiving from CDN around second ~179 sees `Age≈179`, so the response is **already stale per `max-age=30`** and does not mechanically add 30 seconds. To illustrate full browser TTL stacking, you would consider a case where the browser receives a fresh response with low `Age` (e.g., right after valid CDN revalidation with origin) or a different design. The key takeaway is that **one tier can refresh *HTTP age* while reading a stale payload from a downstream tier**, because a fresh response `Date` does not verify the DB version.

Simple timeline:

~~~text
T0     Redis L2 loads v7, TTL=300s.
T250   DB changes to v8, yet Redis invalidation lags.
T299   Origin HITs Redis v7, returns fresh HTTP 200 with Date=T299.
T299   CDN caches response v7, s-maxage=180s.
T479   CDN needs to revalidate/refresh per policy, having potentially
       served v7 long after the original Redis entry expired.
~~~

This example assumes no purges/version checks and that `s-maxage` applies. Never assume the stale window always equals the **sum of TTLs** or is always capped by the smallest TTL: it depends on fill/revalidation order, invalidation, and each cache's policy.

**Correctness-driven solutions:**

1. When the source commits v8, delete or version-gate Redis/Caffeine before the HTTP origin issues new responses.
2. Purge/invalidate CDN by cache tag or URL post-commit when rapid visibility is needed; handle eventual delivery.
3. Attach source version to the representation/ETag and verify it on read paths requiring high freshness.
4. Use immutable versioned URLs for deploy-time static assets so long TTLs are safe.
5. For data needing immediate fresh reads, never rely on shared HTTP caches as the decision source.

## 20. CDN Purge, URL Versioning, and Expires Have Distinct Roles

**Purge** instructs caches to evict existing entries; **freshness** determines how long responses can be reused without asking origin; **versioned URLs** change resource identity whenever content changes. These three mechanisms are not fully interchangeable.

| Approach | Fits when | Limitations |
| --- | --- | --- |
| `max-age=30` | Browsers must check back frequently | Increases CDN requests; does not guarantee fresh source |
| `s-maxage=180` | Shared caches absorb origin QPS for public content | CDN may hold stale copies within allowed window |
| CDN purge by URL/tag | Reducing stale windows after updates | Depends on delivery, CDN provider, and multiple PoPs |
| Hashed/versioned URL `/assets/app.a1b2.js` | Content-immutable assets | HTML referencing the new URL still needs refreshing |
| Future `Expires` | Legacy caching/resource compatibility | Overridden by `max-age`/`s-maxage`; hard to invalidate early |
| `no-cache` + ETag | Storable yet requires revalidation before reuse | Still needs reliable origin/validators |
| `no-store` | Responses must not be stored in HTTP caches | Sacrifices HTTP reuse benefits |

**Purges do not clear origin Caffeine/Redis**, just as server-side `@CacheEvict` does not purge the CDN. Across multiple PoPs, purge coordination incurs latency; test and measure from the edge rather than inferring from a purge API ACK that all users instantly see v8.

## 21. Expires and Clock Skew: Why Not Just Subtract Client Local Time?

Suppose an HTTP response has:

~~~http
Date: Tue, 01 Dec 2026 10:00:00 GMT
Expires: Tue, 01 Dec 2026 10:04:00 GMT
Age: 150
~~~

If `Expires` is the governing freshness policy, `Expires - Date` is roughly **240 seconds**. Accumulated age is ~150 seconds, leaving **roughly 90 seconds of freshness** by simple subtraction, ignoring other factors.

Never do:

~~~text
expiresLocal = parse(Expires)
remaining = expiresLocal - clientWallClockNow
~~~

and treat it as exact across all topologies. Origin/CDN/browser clocks can skew, `Date`/`Age` capture network delays, and HTTP defines a full current-age algorithm. Compliant caching tools follow HTTP semantics rather than naive application-level subtraction.

**If `Expires` is a past date**, the response is typically stale immediately unless a higher-precedence freshness directive applies. Never emit a past `Expires` alongside `max-age=300` expecting `Expires` to force refreshes: **`max-age` takes precedence**.

## 22. Inspecting Responses on the Command Line Without Guessing Cache HITs

HTTP observation commands in a test environment:

~~~bash
# View headers and body of a GET.
curl -si 'https://api.example.test/api/public/products/42'

# Print only response headers; still sends GET.
curl -sS -D - -o /dev/null \
  'https://api.example.test/api/public/products/42'

# Request revalidation from intermediate caches per semantics.
curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  'https://api.example.test/api/public/products/42'

# Test conditional request with ETag from prior response.
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "product-42-v8"' \
  'https://api.example.test/api/public/products/42'
~~~

These URLs are **hypothetical examples**, not live endpoints to access. Each call should compare these headers:

- `Date`, `Age`, `Cache-Control`, `Expires`.
- `ETag`, `Last-Modified`, `Vary`.
- HTTP status `200` vs. `304`.
- `Cache-Status` (where present, per standard) and non-standard headers such as `X-Cache`/`CF-Cache-Status` when provided by the provider.
- Observed across **multiple edges/regions and multiple timestamps**, not from a single response.

`curl -I` sends `HEAD` rather than `GET`; some infrastructures apply different rules to `HEAD`, so when diagnosing a specific `GET` response, use `-D - -o /dev/null` with `GET`.

**A large `Age` does not by itself prove a cache HIT of the right version**, and `X-Cache: HIT` is usually a signal from one named layer, not proof that browser/Redis/Caffeine all HIT. Correlate request IDs, source versions, origin metrics, and cache status at the right layer.

## 23. Common Error Signs When Comparing Headers in Production

| Symptom | Hypothesis to Check | What Not to Conclude Immediately |
| --- | --- | --- |
| `Age` is always 0 | Frequent revalidation, cache bypass, fresh response, or intermediary behavior | "The CDN is definitely not running" |
| `Age` rises even though origin just deployed | CDN not purged yet or origin returned the same cached representation | "The DB hasn't updated yet" |
| `Age > max-age` | CDN obeys `s-maxage`; stale serving; policy override | "The CDN is violating the RFC" |
| `Expires` is far in the future yet browser revalidates | Shorter `max-age`; `no-cache`; request policy | "The browser ignores all headers" |
| CDN HITs yet origin QPS does not drop | Cache hits occur on other resources or too many `Vary` variants | "Redis is broken" |
| Two users receive the same profile | Misconfigured shared cache key/`Cache-Control`/authorization | "Just increase the TTL" |
| Response returns wrong language | `Vary`/cache key misses a representation dimension | "Adding `Age` will fix it" |
| Redis key TTL expired yet CDN still serves data | Response was stored separately by the CDN under its own policy | "The CDN is reading Redis" |
| Many `304` responses appear | Revalidation is working, possibly due to an overly short TTL | "Every response loads a full body" |
| One region still stale after CDN purge | Purge propagation, local browser cache, or service-side staleness | "Purge ACK = globally up to date" |

Diagnostics must distinguish **freshness dictated by HTTP policy** from **business freshness dictated by source/invalidation**. A system with high cache HITs that returns wrong permissions or wrong prices is a design failure despite low latency.

## 24. Choosing Policies by Endpoint Group

| Endpoint | Example Response Header | Intent |
| --- | --- | --- |
| Content-hashed assets | `public, max-age=31536000, immutable` | Cache long because URL changes with content |
| Public product descriptions | `public, max-age=30, s-maxage=180` | Browsers check back sooner, CDN cuts origin load |
| Public news pages updated minutely | `public, max-age=15, s-maxage=60` | Controlled latency-performance trade-off |
| Resources needing validation every time | `no-cache` + `ETag` | Allows storage, yet requires origin confirmation |
| Personal profile/account | `private, no-store` | Disallow HTTP cache storage per policy |
| Checkout pricing/inventory lock | `no-store` on decision responses | Never decide from stale responses |
| Health/readiness endpoint | Dedicated policy, usually avoid shared caching | Measure live state, not old copies |

**The numbers above are illustrative starting points, not standard SLAs.** TTLs must be chosen based on update frequency, purge capability, source versioning, acceptable staleness, and origin cost. Never pick `s-maxage=3600` for selling prices merely to boost CDN hit rates and then charge the wrong price at checkout.

For `immutable` assets, changing content while keeping the same URL can cause very long-lived bugs; hashed/versioned paths must genuinely change whenever body bytes change.

## 25. When `max-age`, `s-maxage`, or `Expires` Is Absent

Not every HTTP response carries explicit freshness directives. Some caches may apply **heuristic freshness** for responses that are **cacheable under protocol rules**, for example based on `Last-Modified` and HTTP caching rules; the computed duration is chosen by the cache and may differ between browsers and CDNs.

~~~http
HTTP/1.1 200 OK
Date: Tue, 01 Dec 2026 10:00:00 GMT
Last-Modified: Tue, 01 Dec 2026 08:00:00 GMT
Content-Type: text/html
~~~

**Never assume** "no `Cache-Control` guarantees no caching" or conversely "HTTP 200 caches forever by default." Cacheability depends on method, status, response headers, and applicable rules/cache policies.

For APIs with specific freshness requirements, **do not rely on heuristics**. Explicitly emit one of these policies:

- `Cache-Control: public, max-age=...` for cacheable public content with time-bounded freshness.
- `Cache-Control: public, max-age=..., s-maxage=...` when differentiating browser and CDN lifetimes.
- `Cache-Control: no-cache` with `ETag` when revalidation is required before reuse.
- `Cache-Control: private, no-store` for private content that should not be retained in HTTP caches.

**Heuristic freshness is not a database change-detection mechanism.** A response can remain valid under HTTP freshness yet be business-stale if the origin inadvertently served stale data from Redis/Caffeine.

## 26. Testing the Four Headers at Reproducible Timestamps

To avoid test flakiness from sleeps or network jitter, use a **fake clock** for the modeled cache freshness calculation layer or a time-controlled HTTP test proxy. Distinguish **unit tests of age arithmetic** from **integration tests of real browser/CDN behavior**.

| Scenario | Header and Assumptions | Key Expectation |
| --- | --- | --- |
| Browser before deadline | `max-age=60`, current age 20 s | Fresh if other reuse conditions hold |
| Browser past deadline | `max-age=60`, current age 65 s | Stale; typically needs revalidation/refetch |
| Shared with `s-maxage` | `max-age=60, s-maxage=300`, `Age` 90 s | CDN fresh, browser stale |
| `Expires` overridden | `max-age=20`, `Expires` 1 hour ahead | Freshness is 20 s, not 1 hour |
| `Expires` only | `Date` 10:00, `Expires` 10:05, `Age` 30 s | Roughly 270 s remaining (simplified) |
| `Age` without TTL | Only `Age: 60`, no freshness policy | `Age` does not grant lifetime by itself |
| `max-age=0` | `max-age=0`, `Age` 0 s | Do not equate to `no-store`; revalidation is common |
| `no-cache` | `no-cache, max-age=300` | Must not reuse without policy validation |
| `no-store` | `no-store, s-maxage=600` | Must not be stored for reuse |
| `private` | `private, max-age=300` | Private caches may store; shared caches must not store full responses |
| `Vary` | `Vary: Accept-Language`, multiple locales | No mixed representations returned |
| `304` | Validator matches after expiry | Reuse body if metadata/conditions remain valid |
| Conditional `200` | `ETag` changes | Cache receives new body/version |
| SWR | `Age` slightly over lifetime within stale window | Serve stale only if implementation/policy allows |
| Client request `no-cache` | Request demands validation | Does not alter origin response policy itself |

### Testing Spring MVC Response Headers

Illustrative MockMvc example against `PublicProductController` from section 17:

~~~java
mockMvc.perform(get("/api/public/products/{id}", 42L))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=30, s-maxage=180"))
        .andExpect(header().exists(HttpHeaders.ETAG));
~~~

This snippet assumes MockMvc is configured, beans/services return a valid `ProductView`, and MockMvc static imports are present. **This test only verifies the origin emits the right headers**; it does not prove CDNs or browsers enforce TTLs or cache keys accurately.

### Testing a Real HTTP Proxy/Cache

1. Call GET to warm the CDN cache; record response status, `Date`, `Age`, `ETag`, `Vary`, and `Cache-Status` if present.
2. Call again within the freshness window; check CDN/origin metrics, not just headers.
3. Let the response exceed `s-maxage` and observe conditional requests and `304` or `200`.
4. Test two languages and two differing URL queries; verify payloads never mix.
5. Test requests with cookies/authorization; private responses must never be shared outside allowed bounds.
6. Change source data and execute a purge; measure time until all probed edges see the new version.
7. Simulate origin failure; confirm `stale-if-error` applies only where policy and endpoint type permit.
8. Also test while Spring's Redis/Caffeine still holds v7 to verify **HTTP revalidation does not automatically fix a stale backend**.

## 27. Case Study: Catalog API with CDN, Redis, and Spring Boot

An e-commerce platform has:

- **Browsers** receiving public product info.
- **CDN** in front of multiple Spring Boot replicas.
- **Redis L2** as a shared cache across replicas, plus Caffeine L1 for less sensitive data.
- **Database** as the authoritative data source.

Current issue: product pages are fast, yet some users still see old names after updates. The team spots these headers:

~~~http
Cache-Control: public, max-age=30, s-maxage=300
Age: 250
ETag: "product-42-v7"
Expires: Tue, 01 Dec 2026 12:00:00 GMT
~~~

**Tier-by-tier analysis:**

1. The CDN can treat the response as **fresh** because `s-maxage=300` and `Age` is 250, leaving ~50 seconds; it does not use the future `Expires` to extend.
2. A browser receiving `Age: 250` **does not get another 30 seconds** of freshness from `max-age=30`; the browser must consider the response stale.
3. Users may still receive v7 because **the CDN is permitted to serve v7 for its advertised lifetime** if unpurged and allowed by the freshness contract.
4. Once the CDN revalidates, origin may still HIT Redis v7; a newly emitted `ETag` built from the stale snapshot could falsely confirm v7 **relative to the source**.
5. If one Spring Boot instance has local Caffeine v7, running Redis `DEL` alone does not evict that instance's copy.
6. Another response with `Age=0` yet body v7 does not prove the app read the database; origin may have generated a new HTTP response from stale Redis.

**Controlled remediation plan:**

1. Classify endpoints: public descriptions may be cached; checkout/stock-lock prices must never rely on stale HTTP responses.
2. When the source commits v8, emit invalidation events to Redis/Caffeine and CDN purges or version gates within required bounds.
3. On public GET endpoints, set ETag from a reliable **`representationVersion`**, with `Vary` planned for locale/schema.
4. Trial `max-age=20`, `s-maxage=120` for content tolerating two-minute staleness; these are illustrative values requiring measurement.
5. Establish end-to-end freshness bounds and test stale-loader races re-publishing v7.
6. Monitor `Age`, CDN HIT/MISS, 304 revalidations, source QPS, Redis QPS, p95/p99, and stale-read/version mismatches.
7. Test purge failures, unconverged CDN PoPs, Redis failovers, and app restarts; ensure zero private data leaks.
8. Increase TTLs only when QPS/latency gains are proven and stale budgets remain satisfied.

**Never pick a single `max-age` number to "solve consistency"**: invalidation/validation paths and source versioning matter just as much.

## 28. Operational Monitoring Table for HTTP Caching

| Metric | Observed at which layer? | Question |
| --- | --- | --- |
| Browser request/revalidation rate | Client/RUM or test harness | Are browsers using private freshness or calling too frequently? |
| CDN HIT/MISS/bypass | CDN edge | Is `s-maxage` reducing origin QPS? |
| CDN `Age` histogram | Edge response samples | How old are served responses typically? |
| Conditional GET and `304` | CDN → origin | Do ETags save bodies when stale? |
| `Cache-Status`/provider header | Proxy/CDN | How were responses handled (HIT, miss, stale, revalidated)? |
| Origin HTTP QPS | Spring Boot load balancer | Is the CDN reducing application work? |
| Redis GET/MISS/timeout | Redis/driver | Is the server-side backend cache causing staleness or source load? |
| Caffeine hit/eviction/GC | JVM | Is the local cache pressuring heap? |
| Source DB QPS | Database | Are misses/304s causing unnecessary source queries? |
| Stale-read/source version mismatch | Endpoint + source sampling | Is v7 served past SLA after v8 commits? |
| CDN purge success/lag | Control plane/edge probes | How fast do PoPs transition to new versions? |
| API p95/p99 and 5xx | End-to-end | Performance gains and errors during cache outages? |

A system with 98% CDN HITs yet SLA-breaching stale reads or leaked user data **is not a good caching system**. Measure **freshness, correctness, privacy, and cost** together.

Never put raw tokens, user IDs, account IDs, or sensitive queries in metric labels; use controlled tracing/sampling instead of high-cardinality metrics.

## 29. Design Checklist for max-age, s-maxage, Age, and Expires

~~~yaml
# Illustrative design sheet, not directly executable Spring/CDN config.
service: DATA_CACHING
chapter: Cache HTTP
endpoint: /api/public/products/{id}
classification: public-representation
freshness:
  browser: max-age=30
  shared: s-maxage=180
  expires: not-required-when-max-age-present
  age: propagated-and-observed
  staleReuse: only-when-explicitly-allowed
validators:
  etag: representation-version-aware
  conditionalGet: supported-and-tested
cacheKey:
  url: include-relevant-query-and-host
  vary: include-representation-dependent-request-fields
  tenantAuthorization: do-not-share-private-data
backend:
  caffeine: independent-ttl-and-invalidation
  redis: independent-ttl-and-invalidation
  source: authoritative-database
onSourceChange:
  sourceCommit: first
  publishInvalidation: reliable-when-required
  cdnPurge: when-freshness-contract-demands
  oldLoader: version-guard-when-required
measure:
  - current-age-and-freshness
  - cdn-hit-miss-and-304
  - origin-and-source-qps
  - api-p95-p99
  - stale-read-rate
  - purge-propagation-lag
  - privacy-isolation
~~~

Be ready to answer:

1. Is this a **public or personalized response**? May the CDN store it?
2. How much freshness do browsers need vs. CDN? Are differing lifetimes acceptable?
3. Is `Age` evaluated using **`current_age`** along with `Date`/upstream headers?
4. Does `Expires` actually participate in freshness, or is it overridden by `max-age`/`s-maxage`?
5. Are there `Vary` or query/host/tenant dimensions needed in the cache key?
6. Does the ETag change properly whenever representation, locale, or schema changes?
7. After source commit, have **all tiers requiring invalidation** been identified?
8. What is the CDN purge convergence time? Can events be lost or reordered?
9. Could Redis/Caffeine return stale entries causing origin to issue fresh HTTP responses?
10. Are `max-age=0`, `no-cache`, and `no-store` clearly distinguished in code and tests?
11. Is `304` revalidation needed to save bandwidth while keeping suitable freshness?
12. On origin errors, are `stale-while-revalidate` or `stale-if-error` appropriate for this endpoint class?
13. Have `Age`/hit rates, p99, origin/source QPS, stale reads, and data leak cases been measured?

## 30. Self-Check Questions

1. Does `max-age=120` mean the browser gets an extra 120 seconds from the moment it receives a response from the CDN? Explain using `Age`.
2. Does `s-maxage` apply to browsers or shared caches? When both `s-maxage` and `max-age` are present, which takes precedence in which tier?
3. For a response with `max-age=60, s-maxage=300, Age=90`, is it still fresh at the CDN and at the browser?
4. How does `Expires` differ from `max-age` in units and how freshness lifetime is determined?
5. With `max-age=30` and `Expires` one hour in the future, which directive takes precedence?
6. Why cannot `Age: 90` alone tell you "the response still has 90 seconds of freshness"?
7. What roles do `Date`, `apparent_age`, `response_delay`, and `resident_time` play in `current_age`?
8. How does `max-age=0` differ from `no-cache` and `no-store`?
9. Is a stale response deleted from disk/CDN immediately? When can it revalidate?
10. How do `ETag`, `If-None-Match`, and `304 Not Modified` work together to save body bytes?
11. Why can a `304` from an origin hitting stale Redis still cause a business error?
12. How does `Vary: Accept-Language` affect response reuse?
13. Why should `Set-Cookie` not be relied upon as absolute protection against shared caching?
14. If an account page is marked `public, s-maxage=600`, what is the main risk?
15. When CDN `Age=250`, `s-maxage=300`, and `max-age=30`, does the browser receive another 30 seconds?
16. Why doesn't Spring's `@Cacheable` automatically apply `Cache-Control` to HTTP responses?
17. Why do a 300-second Redis TTL and 180-second CDN `s-maxage` not let you conclude source staleness is capped at 180 seconds?
18. Once a CDN purge finishes, what may still remain cached in browsers, Caffeine, or Redis?
19. When should you prefer URL hashing and `immutable` over purging assets?
20. Which metrics besides HIT rate evaluate whether an HTTP caching configuration is truly effective?
21. Design a test verifying locale-specific responses are never mixed and private data never appears in the CDN.
22. Explain a case where `Age > max-age` yet a shared cache still considers the response fresh under `s-maxage`.

## 31. Conclusion: Separating Freshness Lifetime, Response Age, and Correctness

**`max-age`** defines a response's **relative freshness lifetime**; **`s-maxage`** sets a separate lifetime taking precedence for **shared caches**; **`Age`** reports accumulated response age to compute remaining freshness; and **`Expires`** supplies an **absolute deadline** when not overridden by relative directives. All four govern reusing **HTTP representations**—they do not directly set Caffeine/Redis TTLs or guarantee source data correctness.

Expired freshness does not mean an entry must be immediately deleted: caches can revalidate with ETag/`304`, replace the response, or serve stale under permitted policies. Conversely, an HTTP-fresh response can still be **business-incorrect** if origin read stale data from Redis/Caffeine or if a shared cache lacked `Vary`, key, or permission dimensions.

In **DATA_CACHING**, tie HTTP headers to **endpoint classification**, implement accurate cache keys/TTLs/eviction/invalidation across all tiers, use source versioning and purges when needed, and measure **Age, CDN HIT/MISS, conditional requests, source QPS, p95/p99, and stale reads**. Business decisions requiring strong correctness must be verified at the **authoritative source**, never inferred from a cache HIT.

**A sound HTTP caching strategy does not just make responses faster: it can explain how old a response is, why reuse is permitted, and when validation against the source is required so users receive accurate data.**
