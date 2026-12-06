# Cache-Control: max-age, s-maxage, and Freshness Lifetime

A server returns a product catalog with:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json
ETag: "catalog-v12"

{"version":12,"items":[]}
```

If a browser reloads the catalog after one minute, must it ask the origin? If a CDN has already held the response for two minutes, does a browser receiving it through the CDN still get **60 brand-new seconds**? If a product price changes at second 20, must the server immediately push a new body to every client?

To answer accurately, separate a stored response's **freshness lifetime** from its **current age**. `Cache-Control: max-age` and `s-maxage` do not count down from each user's last read. They set the **freshness lifetime**, while caches use `Date`, `Age`, and residence time to decide whether a response may still be reused without revalidating.

This lesson belongs to the **Caching** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Along the HTTP request–response journey through URL, method, status code, headers, body, and HTTP/1.1–HTTP/3 versions, freshness governs whether a browser/CDN can return a stored representation while avoiding network requests or origin processing. Direct topic: **“Cache-Control: max-age, s-maxage, and freshness lifetime.”**

**After this lesson, you can:**

1. Distinguish **response `max-age`**, **response `s-maxage`**, and **request `max-age`**.
2. Compute and reason about **freshness lifetime**, **current age**, and **remaining freshness** using `Date`, `Age`, and `Expires`.
3. Explain why **browser (private cache)** and **CDN (shared cache)** can have different freshness periods for the same response.
4. Distinguish **fresh HIT**, **stale**, **revalidation via ETag/304**, **MISS**, **permitted stale**, and **not stored**.
5. Understand interactions between `max-age`/`s-maxage` and `no-cache`, `no-store`, `private`, `must-revalidate`, `immutable`, and request directives.
6. Read multi-hop HTTP examples, compute age when an upstream response has already been stored for 90 seconds, and avoid wrong “TTL resets.”
7. Use `curl`/DevTools and a self-contained Java lab to verify headers, timings, and conditional requests without mistaking `304` for a cache HIT.
8. Choose freshness aligning with business correctness, user/tenant security, and origin offload.

## 1. What is freshness, and how does it differ from storage retention?

### 1.1. Two different clocks

An HTTP cache can hold a stored response in memory/disk, yet **it is not always immediately usable**.

- **Freshness lifetime:** the age span during which a response is considered fresh enough per applicable policy. For example, `max-age=120` specifies 120 seconds measured against **response age**.
- **Current age:** the estimated age of a stored response **at the moment reuse is evaluated**. This age accumulates across upstream caches, transit time, and time spent in the current cache.
- **Remaining freshness:** the remaining span before the response ceases to be fresh, often visualized as `freshness_lifetime - current_age`.
- **Storage retention:** a cache can keep a stale response to revalidate; it can also evict a fresh response due to quota exhaustion. Time sitting on disk **is not** freshness lifetime.
- **Origin freshness/data actuality:** real state in the database/origin can change **before** a cache entry expires freshness. HTTP freshness is **a policy accepting prior copies**, not proof the origin data has not changed.

For instance, a response allowed to be fresh for 120 seconds at a cache that is already 80 seconds old has **roughly 40 seconds** of remaining freshness, not “120 seconds from the user's latest receipt.”

### 1.2. Fresh, stale, validated, evicted

| State | Description | May cache satisfy a request immediately? |
| --- | --- | --- |
| **Fresh** | Current age is within the applicable freshness lifetime | May, if entry matches and no directive forces validation |
| **Stale** | Current age has reached/exceeded the freshness limit | Usually must revalidate/fetch anew; stale exceptions only when permitted |
| **Validated** | Cache just checked a stored response with a valid conditional request | May reuse stored body if `304` fits and other conditions hold |
| **Evicted** | Entry deleted from storage due to quota/purge/policy | No stored response to reuse |
| **Not stored** | Policy like `no-store` or other condition forbids storage | No valid cache HIT exists from that entry |
| **Bypassed** | Cache skips lookup/storage per rule/request | Request goes upstream; do not assume body is uncacheable |

**Fresh is not enough to reuse** if `Vary`/URI mismatches or `no-cache` requires validation. **Stale does not mean the entry has been deleted.**

### 1.3. Browser and CDN see the same response

```mermaid
flowchart LR
    B["Browser / private HTTP cache"] -->|"MISS or needs validation"| E["CDN edge / shared HTTP cache"]
    E -->|"MISS or needs validation"| O["Origin server"]
    O --> DB[("Data source")]
    B -. "Fresh local HIT" .-> B
    E -. "Fresh shared HIT" .-> E
    O -->|"Cache-Control: max-age=60, s-maxage=300"| E
    E -->|"Age + stored response"| B
```

For a public catalog:

- The browser can apply **`max-age=60`**.
- The CDN can apply **`s-maxage=300`**.
- A browser fresh local HIT can avoid a network HTTP request for that resource.
- A CDN fresh shared HIT still returns an HTTP response to the browser, without needing to call the origin.
- The longer the CDN holds the entry, the larger **`Age`** becomes on the response returned to the browser. The browser has no right to treat that response as freshly created.

### 1.4. Do not confuse freshness with HTTP connections

HTTP/1.1 has persistent TCP connections; HTTP/2 multiplexes requests over TCP/TLS; HTTP/3 uses QUIC/UDP streams. Those mechanisms reduce handshake and transport overhead, yet **do not change the meaning of `max-age`/`s-maxage`**.

- **Connection reuse:** can still send a new GET to the origin, saving only connection setup.
- **Response reuse:** an HTTP cache reuses a stored representation, potentially avoiding an origin request.
- **Application/Redis cache:** the app receives the HTTP request and pulls data from RAM/Redis; not synonymous with a browser/CDN HTTP cache HIT.

When measuring latency, always note the **cache tier** and **whether an upstream request actually happened**, rather than only noticing a faster second GET.

## 2. Response `max-age`: maximum age at an eligible cache

### 2.1. Syntax and units

```http
Cache-Control: max-age=120
```

In a **response**, `max-age=N` sets the freshness lifetime to **N seconds** under HTTP age rules. Examples:

| Response header | Behavioral guidance when other conditions allow |
| --- | --- |
| `max-age=0` | Response has no useful fresh window; reuse usually needs validation |
| `max-age=30` | Fresh within 30 seconds of age |
| `max-age=120` | Fresh within 120 seconds of age |
| `max-age=3600` | Fresh within one hour of age |
| `max-age=86400` | Fresh within one day of age |

These examples do not mean the cache **must store** the response or that the origin promises the representation will stay unchanged. `max-age` is a freshness directive; it does not replace method/status cacheability, `Vary`, `Authorization`, storage policy, or invalidation.

### 2.2. A public GET with max-age

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Content-Type: application/json
ETag: "catalog-v12"

{"version":12,"items":[]}
```

If the browser receives it right as it is created, with negligible transfer delay and the entry remains fresh, a matching GET ~20 seconds later **can** be a browser local HIT. After 125 seconds, the entry is typically stale and the browser needs validation or a fresh fetch.

**Note:** a client pressing reload/hard reload can send request directives forcing revalidation even while fresh. `max-age=120` does not force every browser to ignore reload requests.

### 2.3. `max-age=0` differs from `no-cache`

Example:

```http
Cache-Control: public, max-age=0
ETag: "catalog-v12"
```

The cache can store the response, yet because its freshness lifetime is 0, the entry will not be fresh enough for later reuses; it typically needs revalidation before use.

```http
Cache-Control: public, no-cache
ETag: "catalog-v12"
```

`no-cache` in a **response** directly instructs the cache **not to use the stored response to answer a subsequent request without successful validation**, even if another freshness directive suggests the entry is still fresh.

In practice both can lead to conditional GETs, yet **their semantics are not identical**. Never use the two headers as synonyms across all situations, especially regarding request directives, age calculation, and stale handling.

### 2.4. `max-age` does not guarantee the server keeps data identical

The catalog updates prices at second 25 while CDN/browser still hold a `max-age=120` response. A policy-compliant cache can keep serving the prior copy until it becomes stale or proper invalidation/validation happens.

That is not automatically a “cache bug”: **the freshness contract may simply misalign with the business contract**. Distinguish:

- Content **tolerant of staleness** (images, intro articles, browsable catalogs).
- Content **needing immediate accuracy** (prices used for charging, balances, access rights, binding transaction states).
- Data with **read-your-writes requirements** where a client just modified a resource and must read the new copy.

If staleness within the policy window is unacceptable, choose shorter TTLs, `no-cache`/revalidation, `no-store`, purges/versioned URLs, or other consistency mechanisms per context.

## 3. Response `s-maxage`: freshness dedicated to shared caches

### 3.1. The “s” stands for shared

```http
Cache-Control: public, max-age=60, s-maxage=300
```

`s-maxage=N` is a **response directive for shared caches** like CDNs or caching proxies. When applicable, it **takes precedence over `max-age` and `Expires`** to determine freshness lifetime at shared caches. For private/browser caches, `s-maxage` **does not set a freshness lifetime**; the browser uses other applicable rules, typically `max-age` here.

| Cache tier | Applicable freshness directive in this example |
| --- | --- |
| Browser/private HTTP cache | `max-age=60` |
| CDN/shared HTTP cache | `s-maxage=300` |
| Origin application data cache | Not governed by these directives; has its own contract/cache |

If `s-maxage` is present without `max-age`, the browser **must not treat `s-maxage` as its own TTL**; it evaluates remaining directives, `Expires`, or heuristic freshness when allowed. For example, `public, s-maxage=600` **does not promise the browser 600 fresh seconds**.

### 3.2. Picking two TTLs for two different needs

Suppose the CDN should serve a public catalog near users for 10 minutes to reduce origin load, while browsers should check more often after 1 minute:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=600
Vary: Accept-Language
ETag: "catalog-vi-v12"
Content-Language: vi

{"title":"Danh mục"}
```

After 90 seconds:

- The **CDN** can still be fresh under `s-maxage=600`.
- The **browser** cannot treat a 90-second-old copy as fresh under `max-age=60`.
- The browser can send a conditional GET to the CDN.
- The CDN can handle the request from its stored response when HTTP semantics allow, **without necessarily calling the origin**.
- If the CDN forwards revalidation to the origin and receives `304`, the CDN can keep the body, update metadata, and return `200` with content to a browser lacking a prior copy.

Never confuse “browser revalidates” with “origin is always called.” An intermediate cache can itself be a valid upstream for the downstream exchange.

### 3.3. `s-maxage` also carries revalidation constraints for shared caches

`s-maxage` is not merely a TTL override. Under HTTP caching, for shared caches it also carries effects tied to **requiring revalidation when stale**, similar to constraints associated with `proxy-revalidate` within its applicable scope.

Furthermore, when other conditions are satisfied, **`s-maxage` belongs to the group of response directives that can allow shared caching for a request carrying `Authorization`** under HTTP rules. This is **critical for security**:

- Never attach `s-maxage` to bearer-token JSON just to “let the CDN hold it longer” if the response is not genuinely shareable.
- `Authorization` is not an automatically safe partition key in every CDN.
- For profiles, orders, balances, and per-user results, prefer `private` or `no-store` per data and contract.
- If designing a shared cache for per-tenant/user data, prove key, permissions, token handling, invalidation, and edge policies end-to-end.

**Do not treat `s-maxage` as “longer CDN TTL with zero impact on caching policies for authorized requests.”**

### 3.4. Comparing typical policies

| Response header | Browser/private cache | Shared/CDN cache |
| --- | --- | --- |
| `public, max-age=120` | 120s freshness | 120s freshness if applicable |
| `public, max-age=60, s-maxage=600` | 60s freshness | 600s freshness |
| `public, s-maxage=600` | Does not take 600 as private TTL; evaluates other directives/heuristics | 600s freshness |
| `private, max-age=60` | May store/fresh 60s | Must not store full private response |
| `no-store` | Do not store response in HTTP cache | Do not store response in HTTP cache |
| `no-cache, max-age=300` | May store, must validate before reuse | May store if policy allows, must validate before reuse |
| `public, max-age=0, s-maxage=300` | Usually needs validation on reuse | May be fresh 300s |
| `public, max-age=300, s-maxage=0` | May be fresh 300s | Shared entry has no useful fresh window |

This table assumes method/status/cacheability and other constraints all align. **Cacheable** does not mean a cache implementation stored it, nor that it is reusable immediately when `Vary`/URI mismatch.

## 4. `Date`, `Age`, and current age calculation

A freshness lifetime only has meaning when knowing how long a response has existed. HTTP caching specifies a way to estimate **response age** combining time before cache receipt, transit time, and time spent inside the cache.

### 4.1. `Date` is HTTP-date, `Age` is in seconds

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
Content-Type: application/json

{"version":12}
```

- `Date` indicates the time associated with message origination under HTTP semantics; formatted as **HTTP-date in GMT**, not local timezone.
- `Age: 90` indicates the **estimated age in seconds** of the response according to cache info.
- `Age` is not “90 ms TTFB,” not DB query runtime, and not self-sufficient proof of “definite cache HIT at this exact hop.”
- A response traversing **multiple shared caches** can arrive with `Age` already reflecting upstream age. Downstream caches must **not erase this age** when forwarding further.
- `Age` can be absent or adjusted by implementations/intermediaries; real diagnostics must combine `Date`, timings, and logs.

### 4.2. Four timestamps and six quantities

To visualize the `current_age` algorithm, define:

| Symbol | Meaning | Where does the data come from? |
| --- | --- | --- |
| `request_time` | Time the cache initiated the upstream request | Cache's clock |
| `response_time` | Time the cache received the upstream response | Cache's clock |
| `now` | Time the cache evaluates reuse | Cache's clock |
| `date_value` | Response's `Date`, if present | Response metadata |
| `age_value` | Response's `Age` value, if present, defaulted per rules | Response metadata |
| `freshness_lifetime` | Age span considered fresh per policy | `s-maxage`/`max-age`/`Expires`/heuristics |

In the HTTP caching age algorithm model, quantities are computed in order:

```text
apparent_age = max(0, response_time - date_value)

response_delay = response_time - request_time

corrected_age_value = age_value + response_delay

corrected_initial_age =
    max(apparent_age, corrected_age_value)

resident_time = now - response_time

current_age = corrected_initial_age + resident_time
```

This model assumes valid `Date`/`Age` values handled per standard cache rules; missing metadata, clock skew, or framing errors require full HTTP compliance rather than writing a production cache from an illustrative formula alone.

**Why add response delay?** A response takes time to travel from upstream to the cache. The `Age` supplied by upstream reflects what it knew when sending, so the downstream cache must also add the request–response transit interval plus the time it holds the entry itself.

### 4.3. Exercise 1 — fresh origin, one local cache

Suppose:

```text
request_time  = 09:00:00.000
response_time = 09:00:00.120
Date          = 09:00:00.000
Age           = 0
now           = 09:00:20.120
max-age       = 60
```

For illustration, assume `Date` has resolution close to these timestamps (wire HTTP-date only carries seconds):

```text
apparent_age          = 0.120 s
response_delay        = 0.120 s
corrected_age_value   = 0.120 s
corrected_initial_age = 0.120 s
resident_time         = 20.000 s
current_age           ≈ 20.120 s

freshness_lifetime    = 60 s
remaining_freshness   ≈ 39.880 s
```

If the entry still matches and is not forced to validate by `no-cache` or other constraints, the cache **can** serve the representation now.

**Precision note:** Wire `Date` is whole seconds, whereas clock `request_time`/`response_time` can be higher resolution; thus detailed numbers are illustrative. Do not judge a real HTTP cache “right/wrong” on a few milliseconds without reviewing full timestamp handling.

### 4.4. Exercise 2 — CDN already held for 90 seconds before browser receives

Origin emits `Cache-Control: public, max-age=60, s-maxage=300`. CDN receives the response near creation and returns it to the browser 90 seconds later:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
ETag: "catalog-v12"

{"version":12}
```

When the browser receives it:

- **Response age is at least ~90 seconds**, plus timing/downstream delays.
- **Browser freshness lifetime is 60 seconds**, so the entry is **not fresh** for the browser under `max-age`.
- **CDN freshness lifetime is 300 seconds**, so the entry **can still be fresh at the CDN**.
- The browser can store the body to revalidate, yet **must not consider it fresh for another 60 seconds from download**.

This is a very common pitfall:

```text
Wrong: Browser just received → reset max-age=60 → fresh for 60s more

Right: Browser computes current_age ≈ 90 s;
       max-age = 60 s; entry is already stale under private policy.
```

### 4.5. Exercise 3 — two caches in series

Suppose origin → tier-1 CDN → tier-2 regional proxy → browser.

```mermaid
sequenceDiagram
    participant O as Origin
    participant C1 as CDN shield
    participant C2 as CDN edge
    participant B as Browser
    O-->>C1: 200, Date 09:00, max-age=60, s-maxage=300
    Note over C1: Holds response 40 s
    C1-->>C2: Cached body, Age approx 40
    Note over C2: Holds 50 s more
    C2-->>B: Cached body, Age approx 90
    Note over B: Browser sees age ~90, does not reset 60
```

Tier 2 **does not get 300 fresh seconds starting on receipt** when `s-maxage=300` is the lifetime against current age. It must inherit prior age. While both tiers remain fresh per policy, each tier can serve HITs semantically; yet **total age accumulates**.

### 4.6. Limitations of remaining freshness subtraction

For rough estimation:

```text
remaining_freshness ≈ freshness_lifetime - current_age
```

If `current_age >= freshness_lifetime`, the response is stale. If remaining freshness nears 0, the cache may need to validate on the next request. Yet simple subtraction cannot replace:

- Request directives like `no-cache`, `max-age`, `min-fresh`.
- Response directives `no-cache`, `must-revalidate`.
- `Vary`/URI matching and authentication.
- Exceptional stale policies.
- HTTP clock/timing rules, age math, and stale warnings/metadata.

**Freshness is a necessary condition for a fresh HIT; it is not always sufficient for reuse.**

## 5. Freshness precedence: `s-maxage`, `max-age`, `Expires`, and heuristics

### 5.1. Algorithm for selecting freshness lifetime

When determining freshness lifetime for a storable response, the decision model is:

```mermaid
flowchart TD
    A["Response eligible to cache"] --> B{"Is this a shared cache with valid s-maxage?"}
    B -- "Yes" --> S["freshness_lifetime = s-maxage"]
    B -- "No" --> C{"Valid max-age present?"}
    C -- "Yes" --> M["freshness_lifetime = max-age"]
    C -- "No" --> D{"Valid Expires present?"}
    D -- "Yes" --> E["freshness_lifetime from Expires and Date per rules"]
    D -- "No" --> H["May use heuristic freshness when status/context allows"]
    S --> Q["Compare current_age with freshness_lifetime"]
    M --> Q
    E --> Q
    H --> Q
```

This is a conceptual order for explicit/heuristic freshness, not the entire cacheability workflow. A cache still must check `no-store`/`private`, method/status, `Authorization`, and `Vary`; never fabricate a stored response just because `Expires` is present.

### 5.2. `Expires`: absolute HTTP-date

Before `Cache-Control: max-age` became widespread, origins could specify freshness expiry via:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

Under valid conditions, this sets a freshness window of ~**120 seconds**. Yet if you also add:

```http
Cache-Control: max-age=30
```

then the `max-age` directive takes precedence accordingly; `Expires` does not let a private cache keep it fresh for 120 seconds. For a shared cache with a valid `s-maxage`, `s-maxage` takes even higher precedence than `max-age`.

**Do not mix HTTP-dates across timezones or treat `Expires` as a client-side JavaScript millisecond timestamp.** Wire HTTP-date has specific semantics and formatting.

### 5.3. Question: “What if the response has no max-age?”

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Wed, 25 Nov 2026 09:00:00 GMT
Content-Type: text/html

<html>...</html>
```

A cache may use **heuristic freshness** under HTTP-permitted conditions—for instance, based on the interval from `Last-Modified` to `Date`. However:

- Heuristic lifetime **has no mandatory universal number** like “all GET 200s are fresh for 1 hour.”
- Some statuses are heuristically cacheable by default; other statuses/contexts are not.
- If an origin wants predictable behavior across browsers/CDNs, emit explicit freshness appropriately.
- Never override `no-store`, `private`/shared, auth constraints, or other directives via heuristics.

Some caches may use a fraction of resource age as an estimate, yet **the specific ratio is a policy/implementation choice**, not a universal rule to apply blindly.

### 5.4. Negative caching and redirects also have freshness

Caching is not only for `200` bodies. `301`/`308` redirects or `404 Not Found` responses can be stored/reused under suitable conditions:

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=60
Content-Type: application/problem+json

{"title":"Not Found"}
```

If the resource is created 5 seconds after this response, a still-fresh cache can keep serving the stored `404` until revalidation/invalidation occurs. This is **negative caching**; HTTP freshness correctness does not automatically satisfy the business expectation “the new file is live.”

Likewise, a cached redirect with a long TTL can keep sending clients to the old target URL after the origin changes `Location`. Weigh TTL/rollback, not only `200`s.

### 5.5. `immutable` does not extend freshness lifetime

```http
Cache-Control: public, max-age=31536000, immutable
```

`immutable` is an extension/hint stating that the representation will not change **while it remains fresh**. It does not create a TTL if a suitable freshness policy is missing, nor does it prevent entry eviction. Best used with **content-hashed URLs**, e.g., `/assets/app.6b4d.css`. If bytes change at that exact URL, long-term caches may retain the old copy for a long time.

### 5.6. `Expires` in the past and `max-age=0`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 08:59:00 GMT
```

Without a higher-precedence explicit freshness directive, a past `Expires` timestamp generally yields no useful freshness lifetime. Yet `Expires` is overridden by valid `max-age`/`s-maxage` within their respective scopes. Never emit contradictory directives hoping every CDN/browser resolves them identically.

### 5.7. `Date`, `Last-Modified`, and `ETag` have different roles

| Field | Role |
| --- | --- |
| `Date` | Response timestamp metadata; participates in current age and freshness calculations |
| `Expires` | Absolute-time freshness lifetime when applicable |
| `Age` | Cache-declared estimated age |
| `Cache-Control: max-age` | Response freshness lifetime in delta-seconds |
| `Cache-Control: s-maxage` | Shared-cache freshness lifetime in delta-seconds |
| `Last-Modified` | Modification-time validator; can signal heuristic freshness under eligible conditions |
| `ETag` | Representation validator, **not a TTL** |
| `If-None-Match` / `If-Modified-Since` | Request preconditions used for validation |
| `304 Not Modified` | Validation response **carrying no content**, used to update a matching stored response |

**ETag does not make a response fresh for another 300 seconds.** It lets the cache check whether the representation changed when validation is required.

## 6. Request `Cache-Control: max-age` differs from response `max-age`

Two headers share **the same directive name** yet appear on opposite sides of the HTTP exchange:

- **Response `Cache-Control: max-age=N`:** origin/response source specifies the response's freshness lifetime for caches.
- **Request `Cache-Control: max-age=N`:** client asks caches **not to satisfy the request with a stored response older than N seconds** per applicable semantics.

They are not two ways of writing the same action.

### 6.1. Client asks for a copy no older than 30 seconds

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=30

```

Suppose the CDN holds a stored response with freshness lifetime `s-maxage=300` and current age 90 seconds. The entry may still be **fresh per the response's shared-cache policy**, yet **fails this request's `max-age=30` constraint**. The cache must process the request per rules (typically going upstream/revalidating/fetching appropriately), rather than ignoring the client request just because CDN TTL remains.

In another case, with a stored response aged 20 seconds, response lifetime 300 seconds, and matching `Vary`/URI, the cache can reuse it because **20 is not greater than 30** and all other conditions hold.

### 6.2. `max-age=0` in requests and reload

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=0

```

This request constrains the acceptable age of a stored response. In practice, many browsers/proxies send it on reload to avoid receiving an appreciably aged representation; however, **never claim it is always identical to `Cache-Control: no-cache`** in every scenario.

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache

```

Request `no-cache` instructs caches **not to serve a stored response without successful validation**, even if the response still has a small age under `max-age`. Browser normal reload, hard reload, and “Disable cache” can emit different requests/lookups depending on product/version. Always inspect actual headers in DevTools.

### 6.3. `min-fresh=N`: requiring enough remaining freshness

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: min-fresh=30

```

The client states it wants a response with **at least ~30 seconds of remaining freshness** per policy. Example:

```text
Stored response freshness lifetime = 120 s
current_age                         = 100 s
remaining freshness                 ≈ 20 s

Request min-fresh=30
→ Does not satisfy required remaining freshness.
```

Even though the entry is **not yet stale**, it can still fail the client's specific constraint. The cache must perform appropriate validation/fetching.

### 6.4. `max-stale`: client accepts bounded staleness

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=30

```

The client indicates willingness to accept a stored response stale by up to 30 seconds, **if other constraints allow**. This does not force a CDN to serve stale, and must not override `must-revalidate` or other prohibiting policies.

Example:

```text
freshness_lifetime = 60 s
current_age        = 75 s
staleness          ≈ 15 s
request max-stale=30
→ Can fall within tolerance, if policy allows.
```

Yet if `must-revalidate` applies, never serve stale per this example while bypassing required validation.

### 6.5. `only-if-cached`: do not ask upstream

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: only-if-cached

```

This directive asks the cache to answer only from a stored response when valid per rules, **without forwarding upstream**. If it cannot satisfy the request from a matching cached response, a cache handling the directive can return `504 Gateway Timeout` instead of going to the origin. Useful for certain client modes, yet **does not make a `no-store` response suddenly storable**, and implementation support/context varies.

### 6.6. Request `no-store` affects storing the exchange

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store

```

Request `no-store` instructs caches **not to store that exchange's request or response** under HTTP semantics. It **does not make the origin automatically rewrite its response header** to `Cache-Control: no-store`, nor is it a command purging all prior entries across every CDN.

### 6.7. Comparison table of request directives

| Request directive | Requirement on stored response | What it does not mean |
| --- | --- | --- |
| `max-age=30` | Do not satisfy from a response aged over 30s | Origin response TTL is definitely only 30s |
| `max-age=0` | Accept response aged at most 0s per semantics | Strictly synonymous with `no-cache` in every case |
| `min-fresh=30` | At least 30s of freshness remaining | Extends the stored entry's freshness lifetime |
| `max-stale=30` | Permits a stale window if all policies allow | Overrides any `must-revalidate` |
| `no-cache` | Must pass successful validation before using stored response | Deletes stored entry or forbids storage |
| `no-store` | Do not store this exchange's request/response | Automatically purges old cache or alters response headers |
| `only-if-cached` | Ask not to go upstream | Forces origin to always return `200` |

**To debug accurately, always inspect `Cache-Control` on both request and response.** Reading only response headers is insufficient to predict behavior when users reload or clients send special request directives.

## 7. `no-cache`, `no-store`, `must-revalidate`, and stale extensions

`max-age`/`s-maxage` **do not exist in isolation**. When paired with other directives, evaluate all of them to determine storage and reuse.

### 7.1. `no-cache` does not forbid storage, yet forbids unvalidated reuse

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "article-v8"
Content-Type: text/html

<html>Article v8</html>
```

A cache can store the body and validator. On the next GET, even if the entry is not old, it must revalidate before returning the old body:

```http
GET /article HTTP/1.1
Host: example.com
If-None-Match: "article-v8"

```

If the origin returns a valid `304`, the cache can use the old body without re-downloading HTML. If the validator mismatches, the origin can send `200` with the new representation.

**Key takeaway:** `no-cache` is not a directive to “always GET the full body again.” It usually leads to **conditional GETs** when the cache holds a validator.

### 7.2. `no-store` and privacy

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":"demo"}
```

Compliant HTTP caches must not store the response for reuse. This is an appropriate policy when a response holds sensitive info, yet:

- Does not replace HTTPS/TLS.
- Does not authenticate or authorize.
- Does not wipe all logs, application state, backups, browser history, or memory outside HTTP response caches.
- Does not prevent a client application from writing the body to an unsafe file itself.

`no-store` is an **HTTP caching constraint**, not a complete data-protection system.

### 7.3. `private` differs from `no-store`

```http
Cache-Control: private, max-age=60
```

A **private cache** like a browser may store and consider it fresh per `max-age=60` if other conditions permit. A **shared cache** like a CDN must not store the full private response. Use for low-sensitivity per-user content only when logout/account-switching and local-state management are properly designed.

For sensitive profiles, balances, tokens, and permission decisions, `no-store` is typically the more cautious choice. **`private` does not promise the browser auto-deletes data on logout.**

### 7.4. `must-revalidate`: no arbitrary stale reuse

```http
Cache-Control: public, max-age=60, must-revalidate
```

While fresh and unless otherwise required, the cache can still HIT. Once the entry becomes stale, the cache **must not** reuse it without successful validation under `must-revalidate` semantics. If upstream is temporarily down, the cache must not say “the body is still on disk so serve it anyway,” violating policy.

`proxy-revalidate` imposes the corresponding revalidation constraint on shared caches. `s-maxage` also entails shared-cache stale reuse restrictions when applicable. Never apply an arbitrary stale extension to bypass effective directives forbidding stale reuse.

### 7.5. `stale-while-revalidate`

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

A cache supporting this extension **may** serve the stale stored response within the permitted extra window while performing background revalidation/refresh per implementation. This reduces latency right as a hot entry loses freshness, yet:

- It **does not** extend `max-age` to 90 “fresh” seconds.
- It **does not** permit serving stale indefinitely.
- Not all browsers/CDNs support it identically.
- Other constraints—especially `no-store` or prohibitions against stale—must still be honored.
- For checkout prices or access permissions, stale data may violate the business contract.

### 7.6. `stale-if-error`

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

A supporting cache can choose a stale stored response within limits if origin/upstream hits eligible errors. For public, stale-tolerant content, this can raise availability; for account balances or access rights, it can turn an outage into **dangerous wrong data**.

**Never combine stale extensions with `must-revalidate` assuming mandatory validation can be bypassed.** When two policies appear contradictory, redesign clearly and verify semantics + actual implementation.

### 7.7. `immutable`

```http
Cache-Control: public, max-age=31536000, immutable
```

`immutable` helps some clients skip unnecessary revalidation during the fresh window of a content-hashed URL asset. It **does not** override `no-store`, create an infinite TTL, or alter shared/private cache rules.

If content at an old URL can change, using `immutable` + long TTL invites long-lived staleness. On deploy, **change the URL by content hash** rather than hoping a CDN purge wipes every local browser copy.

### 7.8. Policy matrix

| Response policy | May cache store? | Reusable before validation? | When stale |
| --- | --- | --- | --- |
| `public, max-age=60` | May in private/shared | May if matching and fresh | Validate/fetch or eligible stale exception |
| `public, max-age=60, s-maxage=300` | May private/shared | Browser ~60s; shared ~300s by age | Apply each tier's rules |
| `private, max-age=60` | Private cache only if eligible | May fresh HIT at private | Revalidate/fetch per policy |
| `public, no-cache` | May | **No** before successful validation | Validation mandatory |
| `no-store` | **No** | No valid stored entry | No cached body to reuse |
| `max-age=60, must-revalidate` | May if not otherwise forbidden | May while fresh | Do not reuse before successful validation |
| `max-age=60, stale-while-revalidate=30` | May if not otherwise forbidden | May while fresh | Bounded stale if extension supported |
| `max-age=60, stale-if-error=300` | May if not otherwise forbidden | May while fresh | Stale on eligible error when permitted |
| `max-age=31536000, immutable` | May for immutable assets | May while fresh, client support varies | Revalidate or new versioned URL |

Every “May” row assumes **method/status, cache key, `Vary`, Authorization, and eligibility** are handled properly. An HTTP cache can still **choose not to store** a cacheable response due to quota or vendor policy.

## 8. Does revalidation “refresh” a response?

Revalidation is not just sending `If-None-Match`; it is the process by which a cache verifies whether a stored representation remains valid against current state.

### 8.1. `ETag` and `If-None-Match`

Origin returned:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

When a shared cache holds a stale entry, it sends:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

If the representation has not changed per condition:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"

```

`304` **contains no response content**. The cache must have a matching stored body, update metadata per HTTP rules, and re-evaluate freshness/age for the validated stored response. **Do not treat a `304` body as empty new JSON**, and never arbitrarily reset age just because some request returned `200`.

### 8.2. Timeline before and after `304`

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN
    participant O as Origin
    O-->>E: 200, Date 09:00, ETag v12, s-maxage=300
    Note over E: After 5 minutes entry is stale
    B->>E: GET /catalog
    E->>O: GET + If-None-Match: v12
    O-->>E: 304, Date 09:05, ETag v12
    E->>E: Update metadata per validation
    E-->>B: 200 + stored body v12
    Note over E,B: Content bytes not re-downloaded from origin
```

After successful validation, the response's new metadata can provide a new freshness basis. Yet update rules rely on **the `304` response headers, matching stored response, and current age**, not simply “every 304 always adds exactly 300 seconds from local clock.”

If the origin updated the resource, it returns an appropriate new response, such as `200` with a new body and ETag `"catalog-v13"`. The cache evaluates store/reuse under the new response's policy.

### 8.3. `Last-Modified` and `If-Modified-Since`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Last-Modified: Sun, 29 Nov 2026 08:58:00 GMT
Content-Type: text/plain

catalog version 12
```

The cache can send:

```http
GET /catalog.txt HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:58:00 GMT

```

`Last-Modified` usually has limited precision; two closely spaced edits can be hard to distinguish without careful implementation handling. `ETag` is more flexible across many representation versioning patterns.

When a request carries both `If-None-Match` and `If-Modified-Since`, the server must evaluate **HTTP precondition precedence**, rather than applying an arbitrary AND/OR.

### 8.4. Strong and weak ETag

- **Strong ETag:** e.g., `"v12-bytes"`, used when strong semantic equivalence of the representation is needed.
- **Weak ETag:** e.g., `W/"v12"`, allows treating versions as semantically equivalent even if bytes may differ.

`If-None-Match` uses weak comparison per conditional GET/HEAD rules. Yet cases like `If-Range` and partial content have separate strong-validation requirements; **never use a weak ETag as proof of binary identity**.

### 8.5. What if a request without a stored body receives `304`?

A bare `304` **cannot substitute for a response body** for a client lacking a matching cached copy. If a client manually sends `If-None-Match` via `curl` without saving the old body, it receives `304` and **has no JSON to display**. That is protocol-compliant, yet the client has no cache to reconstruct the representation.

Conversely, a CDN holding a stored body can receive `304` upstream and return `200` + cached body to a browser that never stored the data. Always distinguish **status per hop** when reading logs.

### 8.6. When is revalidation effective?

`304` avoids resending the full body when unchanged, yet still requires a conditional HTTP exchange with an upstream **selected for validation**. If a 100-byte JSON comes from a distant origin, RTT still dominates; if a 30 MB file is unchanged, byte savings can be huge. Monitor:

- **Revalidation request rate** and origin CPU/DB cost.
- **304 vs. 200** on the validated hop.
- **Upstream bytes offload**.
- **Client TTFB/total time**.
- **Fresh HIT ratio** needing no validation.

**Revalidation does not equal a fresh HIT**: a fresh HIT can skip upstream requests; `304` validation still usually asks an eligible upstream.

## 9. Two-tier timeline: when browser is stale yet CDN is fresh

Consider a system with browser → CDN edge → origin, serving a public catalog:

```http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Language
```

Assume the resource does not change, the request is vi, and cache storage is allowed.

### 9.1. Illustrative timeline

| Time GMT | Approx age from origin `Date=09:00` | Browser/private | CDN/shared |
| --- | ---: | --- | --- |
| 09:00:00 | ~0 s | No entry yet or just received, potentially fresh | Just stored, fresh |
| 09:00:30 | ~30 s | If new copy stored near 09:00, still fresh | Fresh |
| 09:01:00 | ~60 s | Reached freshness limit | Fresh |
| 09:01:30 | ~90 s | Entry stale, needs validation/request directives check | Fresh per `s-maxage=300` |
| 09:04:00 | ~240 s | Cannot be used as fresh per `max-age=60` | May still be fresh |
| 09:05:00 | ~300 s | Stale | Shared entry reaches limit |
| 09:05:10 | ~310 s | Stale unless freshly validated | Shared entry needs validation or fresh response |

The table uses **idealized times** to highlight the two 60/300 limits; in real operations, `current_age` also includes network delay, residence time, upstream `Age`, and metadata handling. Exactly at the freshness lifetime boundary, a cache should not treat a response as fresh once `current_age` is no longer strictly below the limit.

### 9.2. Browser sends a conditional request at 09:01:30

The browser already holds the `catalog-v12` body yet the response is now stale per private freshness:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi
If-None-Match: "catalog-v12"

```

The CDN may still be fresh under `s-maxage=300`. If eligible to evaluate `If-None-Match` against its stored representation, it can confirm to the browser with `304` **without calling the origin**. The browser keeps using the old body. Even so, metadata and freshness applied by the browser must obey HTTP rules; `304` does not permit ignoring age or inventing new content.

### 9.3. Browser has no body yet CDN HITs

A new browser GETs the same URI at 09:01:30. The CDN has a fresh stored response and returns:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

The browser receives the full body, yet given `max-age=60` and `Age: 90`, **must not think the body is fresh for 60 more seconds**. A subsequent reuse may need revalidation. The CDN still achieved **origin offload** for this GET.

### 9.4. CDN also becomes stale at 09:05:10

Once current age passes shared freshness of 300 seconds, barring a valid stale exception, the CDN revalidates with the origin:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"
Accept-Language: vi

```

If the origin returns a valid `304`, the CDN updates stored response metadata, keeps the body, and can reuse it under the fresh policy. If the origin returns `200` with v13, the CDN serves the new body and evaluates storing with the new policy/ETag.

**Observation trap:** Origin logs show `304`, while a newly loading browser sees `200` + body. Never infer another hop's status from one hop's status.

### 9.5. Origin changes price before entry becomes stale

Suppose price changes at 09:00:20 while the CDN has `s-maxage=300`. At 09:02, the CDN can still return the old catalog because **the response freshness policy permits it**, even though source data changed.

Depending on business requirements:

- **Reference catalog:** a few minutes of staleness may be acceptable.
- **Final checkout price:** must be re-verified when creating the transaction; never treat a cached catalog as charge truth.
- **Balances/access rights:** usually unsuited to shared stale responses.
- **Recently edited data:** if read-your-writes is required, purges, private bypasses, revalidation, or versioning may be needed.
- **Immutable assets:** change the URL whenever bytes change, e.g., `/assets/app.ab42.js`.

## 10. Choosing TTL: performance, consistency, and security

### 10.1. What does a longer TTL help?

If a response is public, stable, and requested often, a longer shared `s-maxage` can:

- Reduce upstream request counts.
- Reduce origin CPU, DB queries, and serialization/templating work.
- Reduce upstream bandwidth.
- Improve client TTFB when CDN edges have fresh HITs.
- Dampen traffic spikes when many browsers fetch the same public resource.

However, older responses can stay served longer before the cache detects origin changes, unless invalidation/update flows exist.

### 10.2. What does a shorter TTL help and cost?

Shorter TTL reduces staleness duration under normal policy conditions. However:

- Increases revalidation requests or MISSes.
- Increases origin CPU/network latency if validators are unoptimized.
- Can trigger a **cache stampede** when hot entries expire freshness together.
- Browsers can still store responses yet must check back frequently.
- CDNs may still achieve high hit ratios under massive traffic despite short TTLs, though real measurement is required.

**A short TTL does not automatically yield strong consistency.** Multi-region CDNs can still have propagation delays; the app may still cache in Redis/state layers; validators may be buggy.

### 10.3. Suggested classification by data type

| Content type | Reference policy | Risks to manage |
| --- | --- | --- |
| Hashed URL asset | `public, max-age=31536000, immutable` | Never change bytes at an old URL; versioned HTML references |
| Public intro blog | `public, max-age=60, s-maxage=600` | Recently edited content can be stale |
| Public catalog | `public, max-age=30, s-maxage=300` + ETag | Displayed price/stock can be stale; never use as final transaction source |
| Low-churn public status page | `public, max-age=10, s-maxage=30` | Status delayed; may need shorter TTL/validation |
| Low-sensitivity user profile | `private, max-age=30` when local caching allowed | Logout/account switch/read-your-writes |
| Profile requiring fresh check | `private, no-cache` + ETag | Still needs successful validation; no shared-cache |
| Balances, tokens, access decisions | `no-store` | Protect TLS/auth/logging and other storage |
| Public redirect whose target can move | Deliberate TTL, e.g., `max-age=300` | Cached stale Location |
| Report URL currently generating | Policy for pending/404 states | Negative caching masking newly created file |

These are **illustrative options**, not default SLA/TTL values from the HTTP standard. You must determine **staleness tolerance**, response visibility, and the impact of wrong data.

### 10.4. TTL ownership and accountability

An organization should clarify:

- **Product/business owner:** how stale can data be?
- **Backend owner:** does origin emit `Cache-Control`, `ETag`, `Last-Modified` properly?
- **CDN/platform owner:** are there overrides for `s-maxage`/TTL, keys, cache bypasses, stale policies, or vendor-specific caching rules?
- **Frontend owner:** how do browser reloads, SPA query caches, and offline state interact?
- **Security owner:** user/tenant isolation, Authorization/Cookie, and incident runbooks?

**A CDN TTL override does not absolve the origin of freshness semantics responsibility.** If the CDN configures something different from headers, maintain a clear contract and tests; never “crank up TTL” regardless of correctness and access boundaries.

### 10.5. Separating HTTP TTL from application TTL

An endpoint can traverse:

```text
Browser HTTP cache (max-age=30)
→ CDN HTTP cache (s-maxage=300)
→ API application cache (Redis TTL=600)
→ Database
```

If the CDN MISSes and the origin handler pulls stale data from Redis, the response looks HTTP-“fresh” while its body is stale from the application cache. **HTTP freshness does not prove DB freshness.**

When investigating stale data, check **TTLs across all layers** and evaluate end-to-end invalidation rather than only lowering `max-age` on the response.

### 10.6. Revalidation stampede

A very hot catalog has a 60-second freshness window. Right when the entry turns stale, thousands of requests hit the edge and can trigger many upstream requests if the cache lacks coalescing/concurrency control on revalidation.

```mermaid
flowchart TD
    H["Hot catalog key"] --> E["Loses freshness"]
    E --> R["Many concurrent requests"]
    R --> D{"Cache has request collapsing / refresh lock?"}
    D -- "Yes" --> C["Coalesce upstream validation and distribute valid response"]
    D -- "No" --> O["Flood origin with revalidations/MISSes"]
    O --> L["Origin CPU/DB queues spike, p99 degrades"]
```

Mitigations when supported: request collapsing/coalescing, TTL jitter **across different keys**, background refresh, `stale-while-revalidate` **when policy allows**, and origin rate limiting. Never serve stale on endpoints where stale data causes business harm.

### 10.7. Hit ratio alone is insufficient for choosing TTL

A CDN has a 95% request HIT rate, yet the 5% MISSes are 100 MB files or expensive DB queries. **Byte hit ratio, origin egress, and tail latency** can still be poor.

With browser caching, a fresh HIT can avoid network requests altogether. With CDN shared HITs, the browser still receives bytes over client–edge. With `304` revalidation, an upstream request still occurs while skipping the full representation body. Measure separately:

- Fresh HIT ratio by tier and endpoint.
- Stale revalidation rate; `304` ratio.
- Origin request offload and bytes offloaded.
- TTFB p50/p95/p99, total response/download time.
- Eviction rate, cache size, variant count, purge/refresh frequency.
- Mismatch/stale incidents, privacy failures, and unexpected shared caching.

### 10.8. TTL and security

**A response does not become “public” because its TTL is short.** If it contains per-user data, shared caching for even 10 seconds can leak data. Conversely, `private` allows browser storage in certain cases yet does not replace session management.

Dangerous example:

```http
GET /account/balance HTTP/1.1
Authorization: Bearer <demo-user-a>

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=10

{"balance":"demo"}
```

Setting `s-maxage` can allow a shared cache to process responses associated with `Authorization` under specific protocol conditions. If the body is actually per-user, this policy is a **security vulnerability**. Never try to make sensitive data shared-cacheable by shrinking the TTL.

### 10.9. Signed URLs and token expiry

For file downloads using time-limited signed URLs, a shared response remaining fresh longer than the authorization validity window becomes a risk if a cache reuses it without access checks.

- Align cache keys, signed URL validation, and TTLs.
- Never drop `signature`/`expires` from the key arbitrarily.
- Restrict cache scope if content is personal.
- Never log raw tokens or sensitive signature strings.
- Verify revocation policies; purging a CDN edge does not reliably clear browser caches.

**Fresh per HTTP does not mean access rights remain valid under the business security contract.**

## 11. Diagnostics: looking at the right freshness and right cache tier

### 11.1. Useful headers during investigation

| Field | Indicates | Does not prove |
| --- | --- | --- |
| `Cache-Control` | Freshness, store/reuse restrictions | That the response was actually stored |
| `Age` | Cache-estimated response age | HTTP request latency or fresh creation |
| `Date` | Response timestamp metadata | That DB data is up-to-date |
| `Expires` | Absolute freshness deadline if applicable | Overrides `max-age`/`s-maxage` |
| `ETag` | Representation validator | Cache hit or TTL |
| `Last-Modified` | Time-based validator; can inform heuristics | Byte identity in every case |
| `Vary` | Request fields selecting variants | That user authorization was handled |
| `Cache-Status` | Cache behavior if emitted by implementation (hit, forward, ttl...) | That every cache emits it or uses the same format |
| `Via` | Proxy trace per HTTP semantics | Definite fresh HIT |
| `X-Cache`, `CF-Cache-Status`, and custom fields | Vendor-defined cache diagnostics | Uniform meaning across providers |
| `Server-Timing` | Server/edge-published metrics | Origin latency independently verifiable by browser |

### 11.2. Distinguishing five scenarios

| What does the browser see? | What may have happened | What to verify |
| --- | --- | --- |
| Resource from memory/disk cache | Browser fresh local HIT | DevTools Network, cache source |
| HTTP `200` with large `Age` | CDN may have used stored response | CDN cache logs/status and current age |
| HTTP `304` | Conditional request/validation | Whether cache held stored body, which hop returned 304 |
| HTTP `200` after origin `304` | CDN validated then returned cached body | Separate upstream/downstream statuses |
| Very fast HTTP `200`, no Age | Fast origin or vendor cache/connection reuse | Never assume HIT without telemetry |

### 11.3. Symptom table

| Symptom | Causes to evaluate | Check first |
| --- | --- | --- |
| Browser hits network before TTL | Request `no-cache`, hard reload, high incoming `Age`, eviction | DevTools request directives, `Date`/`Age` |
| CDN holds response longer than browser | `s-maxage > max-age` | Response headers, shared/private policy |
| Browser gets an already-stale response from CDN | `Age` exceeds browser `max-age`, CDN still shared-fresh | Compute current age per tier |
| Stale response despite origin update | Long TTL, slow purge, bad validator, app Redis cache | Direct origin vs. CDN vs. browser |
| Origin gets GET burst every minute | Short TTL, revalidation stampede, no-cache | CDN revalidation logs, 304 ratio |
| `304` fails JSON parsing | Client tried reading `304` body | Stored representation/validator |
| `Age: 0` despite suspected CDN HIT | Newly cached/age rounding/vendor handling | Do not conclude MISS from Age alone |
| User B's profile sees A's data | Shared-cache leak or SPA/app-state bug | Disable route/purge first and check auth |
| CDN HIT yet slow download | Client network/large body | TTFB vs. total time, `size_download` |
| CDN MISS despite `s-maxage=600` | Eligibility/key/Vary/auth/vendor config | `private`, `no-store`, `Authorization`, `Set-Cookie` |

### 11.4. `Age` and real time: avoid wrong deductions

If `Age: 120`, that is **120 seconds**, not 120 ms. Never compare `Age` directly against curl's `time_starttransfer` (usually decimal seconds) and conclude the response was 120 seconds slow.

`Date`/`Expires` are GMT HTTP-dates; converting timezones for display only aids readability and **never changes freshness lifetime**. Some browsers or proxies have clock skew, so use HTTP age formulas rather than comparing client machine clocks directly to servers.

### 11.5. A `200` is not proof of a fresh HIT

Status `200` can result from:

- Origin genuinely processing the request.
- CDN returning a fresh stored body.
- CDN revalidating `304` upstream, then returning `200` old body downstream.
- Browser displaying a cached response in DevTools in a UI-specific way.
- Reverse proxy/application building a fresh response from a Redis data cache.

To prove a cache **HIT and skipped the origin request**, inspect **cache tier telemetry** and log correlation. `Cache-Status` can be helpful, yet no single diagnostic header is emitted identically by all providers.

## 12. Hands-on with curl and Browser DevTools

Before writing code, practice reading response metadata from an **authorized endpoint**. `https://example.com` below is only an illustrative URI; there is no guarantee it emits the headers you expect.

### 12.1. Reading headers and status

**Linux/macOS:**

```bash
# Full GET headers and body
curl -i https://example.com/

# Send a real HEAD request, without downloading GET body
curl -I https://example.com/

# Measure status, HTTP version, TTFB, and total time
curl -sS -o /dev/null \
  -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

Record:

- `Cache-Control`: `max-age`? `s-maxage`? `no-cache`? `private`?
- `Date` and `Age`: how old is the response?
- `Expires`: if no higher-precedence directive exists, when is absolute expiry?
- `ETag`/`Last-Modified`: is there a validator to revalidate?
- `Vary`: which request fields must match to reuse?
- `Cache-Status`/`Via`/vendor headers: is there cache tier telemetry?
- Body size, status, HTTP version, and TTFB/total time.

**`curl -I` is a HEAD request**, so never assume it always follows the same caching path as GET. A CDN/proxy may handle HEAD differently from GET. Avoid using HEAD as sole proof of a GET cache HIT.

### 12.2. Observing request `no-cache`

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/
```

This is a **request directive**. A receiving cache must handle the validation requirement before using a stored response per rules. It does not force the origin to return `Cache-Control: no-cache` in the response, nor is it a command purging the entire CDN.

If a CDN revalidates upstream itself and returns `200` with body, the client **will not necessarily see `304`**. If there is no cache layer in front of the origin, the request remains an ordinary `200`.

### 12.3. Request `max-age=0` and `min-fresh`

```bash
curl -i -H 'Cache-Control: max-age=0' \
  https://example.com/

curl -i -H 'Cache-Control: min-fresh=30' \
  https://example.com/
```

These requests express client requirements on stored responses, yet **do not directly set response freshness lifetime**. To verify a cache acts properly, you need a supporting HTTP cache, telemetry, and meaningful response data to analyze.

### 12.4. Manual conditional GET

Suppose an endpoint returned a real ETag `"catalog-v12"` and you have permission to test:

```bash
curl -i -H 'If-None-Match: "catalog-v12"' \
  https://example.com/catalog
```

If the selected representation is unchanged and the condition fits, the server/upstream can return `304`. If changed, you may receive `200` with a new body.

**Important:** a standard `curl` run **does not automatically store the response body in an HTTP cache for future reuse**. Sending `If-None-Match` by hand only tests a **conditional request**; it does not prove a browser/CDN cache HIT occurred. `/catalog` on `example.com` is also illustrative and makes no promise that URI exists.

### 12.5. Browser DevTools for observing local HITs

1. Pick a public resource with `Cache-Control: max-age=...` or a content-hashed asset.
2. Open DevTools → Network; **disable "Disable cache"** to observe normal caching.
3. Load the resource the first time; note `Cache-Control`, `Date`, `Age`, `ETag`, transferred bytes, and status.
4. Reload within the freshness window **in an equivalent context**; observe “memory cache/disk cache” or network transfer.
5. Try normal reload/hard reload; inspect request `Cache-Control` and `If-None-Match` to see whether the browser forces validation.
6. If a CDN is involved, inspect `Cache-Status`/vendor logs and origin logs to separate browser HITs from CDN HITs.
7. After the entry turns stale, see whether the browser/edge issues a conditional request, gets `304`, or fetches a full `200`.
8. Record **cache tier, age, method, URL/query, vary dimensions, response size, and timing**.

Service worker Cache API, bfcache, browser partitioning, application state, and connection reuse can produce different observations. Never equate every browser cache with the **automatic HTTP response cache**.

### 12.6. Separating CDN Age from machine clocks

A sample record table:

| Observation | Record | Meaning |
| --- | --- | --- |
| `Date` | `Sun, 29 Nov 2026 09:00:00 GMT` | Response HTTP-date |
| `Age` | `90` | Response has estimated age of 90 seconds |
| Response `max-age` | `60` | Private freshness lifetime 60 seconds |
| Response `s-maxage` | `300` | Shared freshness lifetime 300 seconds |
| Request `Cache-Control` | `no-cache` or absent | Whether validation is forced for this request |
| `ETag` | `"catalog-v12"` | Validator for selected representation |
| `Cache-Status` | If present, record exact field | What cache tier reports |
| TTFB | e.g., 0.045 s | Not the response's age |

In this example, the browser receives a response over 60 seconds old, so it does not treat it as fresh under private policy, even though the CDN may still be fresh under shared policy.

### 12.7. Comparing HTTP/1.1, HTTP/2, and HTTP/3

If the server supports it and your curl build includes the feature, check the actual HTTP version via:

```bash
curl -sS -o /dev/null \
  -w 'http_version=%{http_version} status=%{http_code}\n' \
  https://example.com/
```

Some builds support `--http2` or `--http3`; do not pass flags if curl lacks support or the server does not offer that protocol. **Changing HTTP version does not alter the meaning of `Cache-Control`**, yet can shift timings via connection setup, multiplexing, and CDN routing. When benchmarking caches, record the protocol to avoid mistaking transport optimization for caching.

## 13. Java Lab: emitting policies and testing ETag/304 on localhost

This lab uses **JDK 11+** with `com.sun.net.httpserver.HttpServer`, bound to `127.0.0.1:8095`. It lets you observe **response directives** and conditional GETs, yet **does not implement an actual HTTP cache**.

| Route | Response policy | Lesson |
| --- | --- | --- |
| `GET /catalog` | `public, max-age=10, s-maxage=60` + ETag | Browser/shared have different freshness lifetimes |
| `GET /validate` | `public, no-cache` + ETag | Storable; reuse requires validation |
| `GET /expires` | `public` + `Expires` 30s after Date | Absolute freshness when max-age is absent |
| `GET /private` | `private, max-age=10`, mock tokens A/B | Prevent shared caches from storing |
| `GET /sensitive` | `no-store` | HTTP caches must not store |
| Non-GET method | `405`, `no-store` | Never treat GET cache as mutation result |

**Security limits:** Bearer tokens `demo-a`/`demo-b` are two mock strings, **not real authentication**. The server has no TLS, production authorization, database, rate limits, or hardening. Use loopback only; never deploy publicly or use real personal data.

### 13.1. Create `FreshnessServer.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.concurrent.Executors;

public class FreshnessServer {
    private static final DateTimeFormatter HTTP_DATE =
            DateTimeFormatter.RFC_1123_DATE_TIME
                    .withZone(ZoneOffset.UTC);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8095), 0);

        server.createContext("/", FreshnessServer::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Freshness lab at http://127.0.0.1:8095");
    }

    private static void handle(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/catalog":
                    conditional(x, "public, max-age=10, s-maxage=60",
                            "\"catalog-v1\"",
                            "{\"catalog\":\"demo\",\"version\":1}");
                    break;
                case "/validate":
                    conditional(x, "public, no-cache",
                            "\"validate-v1\"",
                            "{\"message\":\"must_validate\"}");
                    break;
                case "/expires":
                    expiresExample(x);
                    break;
                case "/private":
                    profile(x);
                    break;
                case "/sensitive":
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 200, "{\"demo\":\"sensitive\"}");
                    break;
                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void conditional(
            HttpExchange x, String policy,
            String etag, String body) throws IOException {
        x.getResponseHeaders().set("Cache-Control", policy);
        x.getResponseHeaders().set("ETag", etag);

        String condition = x.getRequestHeaders()
                .getFirst("If-None-Match");

        if (etag.equals(condition)) {
            // Simulates one exact ETag only: not a full parser.
            x.sendResponseHeaders(304, -1);
            return;
        }
        sendJson(x, 200, body);
    }

    private static void expiresExample(HttpExchange x)
            throws IOException {
        Instant now = Instant.now();
        x.getResponseHeaders().set("Date", HTTP_DATE.format(now));
        x.getResponseHeaders().set(
                "Expires", HTTP_DATE.format(now.plusSeconds(30)));
        x.getResponseHeaders().set("Cache-Control", "public");
        sendJson(x, 200, "{\"expires_in_seconds\":30}");
    }

    private static void profile(HttpExchange x) throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");

        String user;
        if ("Bearer demo-a".equals(token)) user = "A";
        else if ("Bearer demo-b".equals(token)) user = "B";
        else {
            x.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set(
                "Cache-Control", "private, max-age=10");
        x.getResponseHeaders().set(
                "Vary", "Authorization");
        sendJson(x, 200, "{\"user\":\"" + user + "\"}");
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream stream = x.getResponseBody()) {
            stream.write(bytes);
        }
    }
}
```

### 13.2. Compile and run

In a practice directory, create `FreshnessServer.java` and run:

```bash
javac FreshnessServer.java
java FreshnessServer
```

The JDK must include `jdk.httpserver`. If a modular environment requires explicit declaration, pass `--add-modules jdk.httpserver` when compiling/running. If port 8095 is busy, change it in source and test URLs.

### 13.3. Known limitations of the lab

1. `HttpServer` is only an **origin HTTP server**; it does not store/reuse HTTP responses per `Cache-Control`.
2. The Java code does not emit a cache's `Age` because **it does not act as a cache**; to see real `Age`, place an authorized test caching proxy in front of the origin.
3. `/catalog` does not mutate data during the lab; if testing a new version, update both ETag and body to avoid returning a wrong `304`.
4. `If-None-Match` compares **a single exact ETag**, without parsing ETag lists, weak comparisons, wildcard `*`, or conditional precedence. Never copy this logic as a production HTTP conditional parser.
5. Demo tokens only illustrate that bodies can depend on user; `Vary: Authorization` **does not make a private response shared-cacheable**.
6. `Expires` is generated from the current `Instant` in HTTP-date to illustrate absolute freshness; system clocks and header libraries can affect observations.
7. HTTP body length uses UTF-8 `bytes.length`, not character counts or socket read counts.
8. `304` is sent **with no response content**, and the lab implements no CDN/client storage.
9. `Executors.newCachedThreadPool()` is only for demo requests; never treat this setup as production-grade resource control.

### 13.4. Expected policies on direct calls

| Request | HTTP status | Notable response fields |
| --- | --- | --- |
| `GET /catalog` | 200 | `Cache-Control: public, max-age=10, s-maxage=60`; ETag |
| `GET /validate` | 200 | `Cache-Control: public, no-cache`; ETag |
| `GET /expires` | 200 | `Date`, `Expires`, and `Cache-Control: public` |
| `GET /private` + demo-a | 200 | `private, max-age=10`, `Vary: Authorization` |
| `GET /private` + demo-b | 200 | `private, max-age=10`, body B |
| `GET /private` missing token | 401 | `no-store` |
| `GET /sensitive` | 200 | `no-store` |
| `GET /catalog` + matching If-None-Match | 304 | ETag, Cache-Control, **no content** |

**Do not interpret TTLs in headers as proof that curl performed a fresh HIT.** The curl commands below hit the origin directly; testing browser vs. shared caching requires an actual cache implementation in the path.

## 14. Hands-on on the Java lab: testing TTL, validators, and cache types

Open a second terminal while `FreshnessServer` is running. These commands need no Internet or real accounts.

### 14.1. GET public catalog and read max-age/s-maxage

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8095/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8095/catalog"
```

Expect status `200`, JSON body, ETag `"catalog-v1"`, and:

```http
Cache-Control: public, max-age=10, s-maxage=60
```

Explanation: if a browser HTTP cache is allowed to store this response, it uses `max-age=10` for freshness. If an eligible shared cache receives it, it can use `s-maxage=60`. **There is no caching proxy in the lab**, so the origin still processes every curl run.

### 14.2. Send conditional GET to receive `304`

```bash
curl -i -H 'If-None-Match: "catalog-v1"' \
  http://127.0.0.1:8095/catalog
```

Windows PowerShell:

```powershell
curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8095/catalog"
```

The server returns `304 Not Modified` with no response content. That does not prove a cache stored the body; in the example, you sent the ETag yourself. A real cache must retain the representation from an earlier `200` to reuse after successful validation.

Change the ETag:

```bash
curl -i -H 'If-None-Match: "catalog-v0"' \
  http://127.0.0.1:8095/catalog
```

In the lab, the validator mismatches so the origin returns `200` and full JSON.

### 14.3. Comparing `max-age` with `no-cache`

```bash
curl -i http://127.0.0.1:8095/catalog
curl -i http://127.0.0.1:8095/validate
```

| Endpoint | Response policy | How a compliant HTTP cache interprets it |
| --- | --- | --- |
| `/catalog` | `public, max-age=10, s-maxage=60` | May reuse fresh when matching and not forced to validate |
| `/validate` | `public, no-cache` + ETag | May store, yet **must validate before reuse** |
| `/sensitive` | `no-store` | Must not store |
| `/private` | `private, max-age=10` | Browser/private cache may store; shared cache must not |

A second direct curl GET to `/validate` still returns `200` because **curl does not automatically issue conditional GETs from stored ETags**. To see `304`, manually send `If-None-Match: "validate-v1"`.

### 14.4. Inspecting Expires

```bash
curl -i http://127.0.0.1:8095/expires
```

The response has `Date` and `Expires` ~30 seconds apart, `Cache-Control: public`, and no `max-age`/`s-maxage`. A compliant HTTP cache can use `Expires` as the absolute freshness deadline per rules.

If the origin added `Cache-Control: max-age=5`, a private cache would prioritize the explicit 5-second max-age instead of keeping 30 seconds from `Expires`. If `s-maxage=60` were added, a shared cache would use `s-maxage` accordingly. The lab does not intentionally emit conflicting directives; this scenario is a **thought exercise**, not actual output from the current route.

### 14.5. `private` and `no-store`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8095/private

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8095/private

curl -i http://127.0.0.1:8095/sensitive
```

- Both `/private` GETs return different A/B bodies with `Cache-Control: private, max-age=10`; shared caches must not store those responses.
- `/sensitive` has `no-store`, so HTTP caches must create no stored entry even with status `200`.
- Never put `public, s-maxage=60` on per-user responses just to hit a shared cache.

### 14.6. Request directives do not rewrite origin response headers

```bash
curl -i -H 'Cache-Control: max-age=0' \
  http://127.0.0.1:8095/catalog

curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8095/catalog
```

The lab origin still returns `public, max-age=10, s-maxage=60` because it is not a caching proxy and has no logic changing response policies based on request directives. With a real cache in between, those request headers govern **reuse eligibility** per rules.

**A client cannot set the origin's response TTL simply by sending `Cache-Control: max-age=3600` on a request.** It only sends a request directive with its own semantics.

### 14.7. Hand-calculation exercise

Given these responses (assuming matching request and variant, with no other constraints):

| Case | Cache tier | Freshness directive | Current age | Conclusion |
| --- | --- | --- | ---: | --- |
| A | Browser | `max-age=60` | 20 s | Can be fresh HIT |
| B | Browser | `max-age=60` | 90 s | Stale, needs validation handling |
| C | CDN | `s-maxage=300` | 90 s | Can be fresh HIT |
| D | CDN | `s-maxage=300` | 310 s | Stale, needs validation/new response per policy |
| E | Browser | `no-cache, max-age=600` | 20 s | Still must validate before reuse |
| F | CDN | `private, max-age=600` | 20 s | Shared cache must not store private response |
| G | Browser | `no-store` | 0 s | Must not store, no entry to reuse |

From the table, **do not** assume A/C always HIT: there must also be a stored entry, matching URI/`Vary`, and no request directive forcing validation.

## 15. Java HttpClient: holding ETag/body manually to understand `304`

JDK `java.net.http.HttpClient` does not automatically create a **persistent HTTP response cache** just upon instantiation. It can reuse network connections, yet still sends a request whenever `send(...)` is called. The demo below holds an ETag and body manually in Java variables and sends a conditional GET.

### 15.1. Create `ManualFreshnessClient.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualFreshnessClient {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://127.0.0.1:8095/catalog");
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest initial = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                initial, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200, got " + first.statusCode());
        }

        String savedBody = first.body();
        String savedEtag = first.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("First: " + first.statusCode());
        System.out.println("Cache-Control: "
                + first.headers()
                       .firstValue("Cache-Control").orElse("(none)"));
        System.out.println("Date: "
                + first.headers()
                       .firstValue("Date").orElse("(none)"));
        System.out.println("Age: "
                + first.headers()
                       .firstValue("Age").orElse("(none)"));
        System.out.println("ETag: " + savedEtag);

        HttpRequest conditional = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("If-None-Match", savedEtag)
                .GET()
                .build();

        HttpResponse<String> second = client.send(
                conditional, HttpResponse.BodyHandlers.ofString());

        if (second.statusCode() == 304) {
            System.out.println("304: use previously saved body:");
            System.out.println(savedBody);
        } else if (second.statusCode() == 200) {
            savedBody = second.body();
            savedEtag = second.headers()
                    .firstValue("ETag").orElse("(none)");
            System.out.println("200: new representation:");
            System.out.println(savedBody);
            System.out.println("New ETag: " + savedEtag);
        } else {
            System.out.println("Unexpected HTTP status: "
                    + second.statusCode());
        }
    }
}
```

Run after `FreshnessServer` has started:

```bash
javac ManualFreshnessClient.java
java ManualFreshnessClient
```

### 15.2. Do not call this Java snippet a production HTTP cache

The demo uses two variables `savedBody` and `savedEtag` **held manually by application code**. It does not implement:

- Store eligibility by method/status/`Cache-Control: no-store`.
- Freshness calculation via `Date`, `Age`, and request/response timings.
- Browser/shared cache distinction and `s-maxage`.
- `Vary`/URI/tenant/authorization matching.
- Metadata updates from `304` per RFC.
- Partial responses `206`, full weak/strong ETag rules.
- Eviction, cache partitioning, concurrency, and disk persistence.

**Using the same `HttpClient` for two GETs may improve connection reuse, yet does not turn the second GET into a response cache HIT.** The client still sends a conditional request over the network. This is a lesson on validators/`304`, not an HTTP cache library.

### 15.3. Why shouldn't a client compute remaining freshness from a single header?

For instance, you have:

```text
Cache-Control: max-age=60
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 40
```

You could *roughly estimate* 20 seconds of remaining freshness if no other timings apply. Yet a compliant client/cache must compute `corrected_initial_age`/`resident_time` and evaluate request directives, `Vary`, cacheability, `no-cache`, clock handling, etc. **Never put `60 - 40` into Java and call it a standards-compliant HTTP cache.**

When production HTTP response caching is needed, prefer a tested, standards-compliant implementation with clear configuration rather than homegrowing a cache inside controllers.

### 15.4. Where can you see real `Age` and `s-maxage`?

Because the local origin server has no shared cache itself, it **does not emit `Age` like a caching intermediary** for you to observe across reuses. To test realistically:

1. Place a staging caching proxy/CDN **you are authorized to manage** in front of the origin.
2. Verify the proxy obeys origin directives and does not override `no-store`/`private`/Authorization.
3. Send public GETs repeatedly within the shared freshness window.
4. Collect proxy logs/`Cache-Status`/`Age`, verifying **HIT** after the initial MISS.
5. Wait for the entry to become stale/revalidate, confirming whether the origin receives conditional requests.
6. Send `no-cache`/`max-age=0` requests and verify behavior against rules.
7. Verify private/no-store endpoints have **zero shared HITs**.
8. Measure TTFB, origin request rate, and byte offload—not just a `200` status.

Never alter production caches without permission and a rollback plan; test in staging with mock data.

## 16. Case studies: right or wrong TTL across scenarios

### 16.1. CDN keeps catalog long, browser checks frequently

Origin returns `Cache-Control: public, max-age=60, s-maxage=600`. Browser loads initially at t=0; CDN retains the public copy.

**Analysis:** Browser has a 60-second freshness lifetime, CDN 600 seconds. When the browser sends a new request after 90 seconds, the CDN can still have a fresh HIT; if the browser revalidates, the origin does not necessarily get called. Check `Age`/`Date` rather than restarting 60 seconds when the CDN delivers the response.

### 16.2. CDN returns `Age: 90` while `max-age=60`

Response has `max-age=60, s-maxage=300`, `Age: 90`.

**Analysis:** The browser **must not treat the entry as fresh** under `max-age=60`, whereas the CDN can still be fresh under `s-maxage=300`. This is not a bug of two sides having “different content,” but two freshness limits on the same ~90-second-old response.

### 16.3. Origin changes price mid-TTL

Origin updates price at t=20 while the CDN response stays fresh until t=300.

**Analysis:** The CDN can keep returning the old representation within policy bounds. If the business requires exact checkout prices, re-verify at checkout, lower TTL, or use proper invalidation/validation. **HTTP fresh does not mean the DB has not changed.**

### 16.4. `no-cache` response still carries a validator

Origin returns `Cache-Control: public, no-cache` and `ETag: "article-v3"`. Cache stores the body; next time origin returns `304`.

**Analysis:** Valid: **storable**, **reuse requires validation**. `304` saves bytes while still incurring an upstream conditional exchange. Do not swap `no-cache` for `no-store` if you want conditional reuse benefits and the data is non-sensitive.

### 16.5. Hashed asset yet URL gets overwritten

Website serves `/assets/app.ab34.css` with `public, max-age=31536000, immutable`. A deploy overwrites new bytes at that exact URL.

**Analysis:** Browsers can keep using the old copy for a very long time per policy. Do not try to fix it by purging the CDN and assuming every browser re-downloads. **The content hash must change when bytes change**; HTML/build references must point to the new URL.

### 16.6. User logs out yet browser retains private profile

Response `Cache-Control: private, max-age=300` holds User A's profile. A logs out and B uses the same browser profile.

**Analysis:** `private` only stops shared HTTP caches from storing; it **does not clear browser/app state on logout**. Sensitive data should use `no-store` where appropriate, and the app must manage client caches/bfcache/logout.

### 16.7. Shared cache stores Authorization response because of `s-maxage`

An API returns bearer-token JSON yet attaches `Cache-Control: public, s-maxage=60` without safe per-user isolation design.

**Analysis:** `s-maxage` belongs to directives that can permit shared caching on authorized requests under HTTP rules. If content is per-user, that policy is a security risk even at 60 seconds. Never apply `s-maxage` to sensitive data without a proven design.

### 16.8. CDN purged yet browser uses business-stale data

Origin renames a product, operator purges the CDN successfully, yet browsers stored a fresh copy with `max-age=600`.

**Analysis:** Browsers do not necessarily send a new request, so they do not know the CDN was purged. Choose appropriate browser TTLs, versioned asset URLs, client-state invalidation, or business update mechanisms.

### 16.9. Stale `308` redirect breaks migration

Old endpoint emitted `308 Location: https://new.example.com/...` with a long TTL. Later the target changed, yet clients keep following the stored redirect.

**Analysis:** Redirect responses also have caching semantics. A rollback/invalidation design and suitable freshness are needed prior to domain migrations. Following a redirect triggers a new HTTP request to the target URL; do not view it as the same response.

### 16.10. Cached `404` hides newly generated report

Client calls `/reports/42` before a job finishes generating the file and gets a cached `404`. Once the job completes, the client keeps seeing the still-fresh `404`.

**Analysis:** Negative caching can be valid yet ill-suited to async workflows. Use a status resource, short TTL, purge, or result URL/versioning; never use `404` caching as a “processing” state if that misleads callers.

### 16.11. Origin outage right when `must-revalidate` becomes stale

Cache holds a stored body with `max-age=60, must-revalidate`. Entry age reaches 100 seconds, and the origin is unreachable.

**Analysis:** The stale entry must not be reused when successful validation cannot happen under that constraint. There is no “cache already has the body so return it” when policy forbids it.

### 16.12. Looking only at HTTP `200` and assuming a HIT

Browser loads response in 20 ms, status `200`; developer assumes CDN HIT due to low TTFB.

**Analysis:** Origin can also be very fast or reuse connections. Check `Cache-Status`/vendor cache logs, origin correlation, and `Age` if present. `200` is not a hit indicator.

### 16.13. `Age: 0` yet shared cache may still have stored it

A CDN returns a response with `Age: 0`.

**Analysis:** Zero Age does not prove a MISS by itself; the entry could be newly cached or rounded to whole seconds. Check cache status/logs rather than over-inferring from one field.

### 16.14. Request `max-age=0` mistaken for a new server TTL

Client sends `Cache-Control: max-age=0` and sees origin return `Cache-Control: max-age=120`.

**Analysis:** The two headers play different roles. Request `max-age` limits the stored response age the client accepts; response `max-age` sets freshness lifetime. Origin is not forced to alter its policy just because a client requested age 0.

### 16.15. `s-maxage=600` yet shared cache always MISSes

A public response has a long `s-maxage`, yet the CDN keeps MISSing due to rules skipping `Set-Cookie` responses or varying query keys.

**Analysis:** Freshness lifetime helps only **after the response is properly stored**. Check storage eligibility, Authorization, vendor policies, `Vary`/key cardinality, response size, redirects, and CDN bypass flags—not just raising `s-maxage` further.

### 16.16. 99% cache HIT yet huge total download

CDN fresh HIT on a big video file gives low TTFB, yet the client's network is slow.

**Analysis:** CDN saves upstream transfer yet still transmits many client–edge bytes. Measure request hit ratio, byte offload, TTFB, **and total download**. Consider semantically sound Range/`206` if suitable.

### 16.17. Browser sends `min-fresh=30` against entry with 10s left

Stored response freshness lifetime is 120s, current age is 110s; client demands at least 30s of freshness.

**Analysis:** The entry may still be fresh under response policy yet fails the request's `min-fresh=30`. The cache must honor the request directive rather than only checking “not past max-age.”

### 16.18. `Expires` says 2 minutes while `max-age` says 20 seconds

Response has `Date=09:00`, `Expires=09:02`, `Cache-Control: max-age=20`.

**Analysis:** Explicit `max-age` takes precedence over `Expires` when applicable; never pick the longest deadline to inflate HITs. If the shared cache also sees `s-maxage=120`, `s-maxage` applies specifically to the shared cache.

### 16.19. CDN `stale-while-revalidate` returns old body

A public article has `max-age=60, stale-while-revalidate=30`. The CDN supports the extension; entry age is 70 seconds and background refresh is running.

**Analysis:** Serving the stale copy within the window may be permitted by policy, **yet never call it a fresh HIT**. Users can receive old content; measure stale-served rates and verify business acceptance. Constraints like `no-store` or mandatory revalidation must still be honored.

### 16.20. Stale data despite tiny HTTP Age

Origin response has `Age: 0` and a current `Date`, yet the body came from an un-invalidated Redis cache.

**Analysis:** HTTP freshness and application data freshness are separate. Inspect Redis/application TTLs, replication consistency, and origin business logic; lowering CDN `max-age` will not fix stale data inside the app cache.

## 17. Self-check questions

### Q1. Does response `max-age=120` mean the cache keeps the response on disk for exactly 120 seconds?

**No.** That is freshness lifetime, not storage retention. A cache can evict earlier or keep a stale body for later validation.

### Q2. With `max-age=60, s-maxage=300`, which limit do browser and CDN apply?

Browser/private cache uses `max-age=60`; CDN/shared cache uses `s-maxage=300`, when other conditions allow.

### Q3. When `s-maxage` is present without `max-age`, does the browser get a TTL equal to `s-maxage`?

**No.** `s-maxage` does not set private cache freshness; the browser checks `Expires` or heuristics where allowed, plus other policies.

### Q4. Is `Age: 90` measured in milliseconds?

**No.** `Age` is in **seconds**.

### Q5. A CDN receives a response with Age 40 and holds it 50s more. Can downstream reset Age to 0?

**No.** Estimated age accumulates across hops; downstream may see an age around 90 seconds plus transit/residence adjustments.

### Q6. Browser receives `Age: 90` with `max-age=60`—is it considered fresh for 60 more seconds?

**No.** The entry already exceeds private freshness lifetime based on current age.

### Q7. A response is still fresh yet has `no-cache`—can the cache reuse it immediately?

**No.** `no-cache` in a response requires successful validation before reuse.

### Q8. Are `no-store` and `no-cache` identical?

**No.** `no-store` forbids HTTP caching storage; `no-cache` allows storage yet mandates validation before reuse.

### Q9. Does `ETag` automatically keep a response fresh for 5 minutes?

**No.** ETag is a validator; freshness lifetime comes from cache directives/`Expires`/appropriate heuristics.

### Q10. Does `304` carry a new JSON body?

**No.** The cache reuses the stored old body on valid validation and updates metadata.

### Q11. Origin returns `304` while browser receives `200`—is that contradictory?

**No.** Origin can return 304 to the CDN, and the CDN uses its stored body to return 200 downstream to a browser lacking the body.

### Q12. Does request `max-age=0` set `max-age=0` on the server's response?

**No.** Request directives and response directives play different roles.

### Q13. Is request `no-cache` a purge of all CDN edges?

**No.** It requires validation before reusing a stored response for this request, without deleting cache entries network-wide.

### Q14. When both `Expires` and `max-age` appear, which takes precedence?

`max-age` takes precedence when valid and applicable. At a shared cache with a valid `s-maxage`, `s-maxage` takes even higher precedence.

### Q15. `max-age=60, must-revalidate` is stale and origin is down—can the cache return the old body?

**No**, per `must-revalidate` constraints, because successful validation has not occurred.

### Q16. Does `stale-while-revalidate` make a stale response fresh again by itself?

**No.** It allows bounded stale serving when policy/support permit, without turning the entry's status into fresh.

### Q17. Can a CDN shared cache store a `private, max-age=60` response?

**It must not store the full private response** per semantics, even if the TTL is long. Private browser caches can store if other conditions allow.

### Q18. Is `public, s-maxage=60` automatically safe on a bearer-token API?

**No.** `s-maxage` interacts specially with shared caching of authorized requests; per-user responses need strict security/cache-key design and usually belong under `private`/`no-store`.

### Q19. Does a recent `Date` guarantee the latest DB content?

**No.** The origin may have generated a fresh response from a stale application/Redis cache.

### Q20. Does a fresh CDN HIT mean the client downloads no body over the network?

**No.** A CDN HIT skips the origin hop, yet still transfers the body CDN→client. Only a browser local HIT avoids network HTTP requests for the resource.

### Q21. Does heuristic freshness default to one hour for every `200`?

**No.** HTTP allows heuristics in permitted cases; the duration depends on policy and metadata, not a universal rule for all `200`s.

### Q22. Why does `Vary: Accept-Language` still matter while a response is fresh?

Because freshness does not make a Vietnamese copy valid for an English request. The cache must pick **the right representation** before deciding reuse.

### Q23. Can `immutable` replace `max-age`?

**No.** It does not define a freshness lifetime by itself and is not an infinite TTL directive.

### Q24. Does `Age: 0` prove a CDN MISS?

**No.** The response may have just been cached or reflect rounding/vendor behavior; cache-tier telemetry is needed.

## 18. Freshness deployment and operations checklist

### 18.1. Before emitting `Cache-Control`

1. **Resource visibility:** is the response truly public or scoped per user/tenant/session? Does it involve `Authorization`, `Cookie`, `Set-Cookie`, PII, or secrets?
2. **Business tolerance:** how old can the response be while still honoring the contract? Do prices, permissions, or payment states demand immediate accuracy?
3. **Cache tier:** browser/private, CDN/shared, reverse proxy, or Redis/application cache? Each layer has its own policy.
4. **Method/status:** is the response from GET/HEAD/redirect/404 or a mutating operation? Does status have matching caching semantics?
5. **Storage eligibility:** do `no-store` or `private` forbid shared-cache storage? Does `Authorization` impose special restrictions?
6. **Primary key/`Vary`:** are method, scheme/host/path/query, and variant-selecting request headers properly distinguished?
7. **Private freshness:** is `max-age` tuned to acceptable browser staleness?
8. **Shared freshness:** does `s-maxage` need to differ from browser TTL, and are there risks with authorized requests?
9. **Fallback freshness:** is `Expires` suitable when `max-age` is absent? Any unintended heuristic behavior?
10. **Validators:** do `ETag`/`Last-Modified` change accurately when representations change? Do compression/variants have proper validators?
11. **Stale rules:** are `must-revalidate`, `no-cache`, `stale-while-revalidate`, or `stale-if-error` set without contradicting business correctness?
12. **Invalidation:** when a resource changes, do we need CDN purge, URL versioning, browser/client invalidation, or app cache invalidation?
13. **Performance:** have HIT/MISS/revalidation, origin offload, bytes, TTFB p95/p99, and cold/warm edge behavior been measured?
14. **Security tests:** have two users/tenants, credentials, logout, signed URLs, and cache-key collisions been tested?
15. **Rollback:** if a response is wrong or stale too long, can you safely bypass cache/purge within scope and investigate?

### 18.2. When browsers do not seem to use cache

1. Does the response have an appropriate `max-age > 0`, or `no-store`/`no-cache`?
2. Did incoming `Age` already exceed private `max-age` before the browser received it?
3. Does the entry match URI, method, `Vary`/partition/context?
4. Does the browser have Disable cache, hard reload, or a service worker enabled?
5. Did the request carry `Cache-Control: no-cache`, `max-age=0`, or `min-fresh`?
6. Was the entry evicted due to quota/privacy partitioning?
7. Does the resource have a storable status/method?
8. Does DevTools show a local HIT or a network HTTP request to the CDN?
9. Is there an `ETag` to revalidate once stale?
10. Are measurements confusing connection reuse with HTTP response reuse?

### 18.3. When CDN does not seem to reduce origin load

1. Does the response carry a valid `s-maxage` and is the CDN actually permitted to store it?
2. Are `private`/`no-store`/Authorization/`Set-Cookie` vendor policies causing bypasses?
3. Is hit ratio low due to query/key/`Vary` creating too many variants?
4. Does `Age`/freshness lifetime force the edge to revalidate too often?
5. Are hot keys stampeding upon TTL expiry?
6. Do ETag/Last-Modified avoid full bodies on revalidation?
7. Do logs separate **fresh HIT**, **upstream 304**, **MISS**, and **bypass**?
8. Do multiple CDN regions/tiers, origin shields, or prefetching create separate upstream traffic?
9. Did client TTFB and origin CPU/DB/bandwidth improve as targeted?
10. Would a longer TTL violate business/security requirements?

### 18.4. When stale responses cause business bugs

**Prioritize correctness and security.** Pause the cached route or run a controlled purge per runbook; separate browser/CDN/application caches. Compare requests with identical URI, method, credentials, and `Vary` across:

- Direct origin and data source.
- Serving CDN/edge.
- Browser/private cache and application/SPA state.

Capture `Date`/`Age`/`Cache-Control`/`ETag`, verify validators updated when representations changed, identify key/variant/region, check invalidation propagation, then add regression tests. Never just raise `max-age` for prettier HIT dashboards.

### 18.5. Quick decision table

| Goal | Policy direction to evaluate | Easily forgotten detail |
| --- | --- | --- |
| Immutable URL static asset | Long `public, max-age`, `immutable` when appropriate | Must change URL when bytes change |
| Heavily read public content | `max-age` and possibly longer CDN `s-maxage` | Origin updates need freshness/invalidation contract |
| Browser checks often, CDN offloads origin | Short `max-age`, longer `s-maxage` | `Age` does not reset at browser |
| Keep cached body yet verify every time | `no-cache` + ETag | `304` still incurs a request; not a fresh HIT |
| Never let HTTP caches store data | `no-store` | Still need TLS, auth, logs, app state hygiene |
| Personalized yet local cache permitted | Suitable `private, max-age` | Logout/switch-user and client state |
| Origin outage and public stale acceptable | Bounded stale extensions when eligible | Never override `must-revalidate`/security |
| Seeing stale cached 404/redirect | Short TTL/purge/revalidation/URL versioning | Negative/redirect caches also impact UX |
| Need read-your-writes | Invalidation, versioning, bypass/revalidation per contract | Short TTL is not strong consistency |

## 19. Key points to remember

**Freshness lifetime** is a representation's permitted age span; **current age** is the estimated actual age at the cache evaluating reuse; **remaining freshness** is the time left to reuse as fresh if other conditions match.

- **Response `max-age=N`:** sets freshness lifetime to N seconds for applicable caches.
- **Response `s-maxage=N`:** for **shared caches**, overrides `max-age`/`Expires` within shared cache scope; not a browser TTL.
- **`Date` and `Age`:** enable caches to accumulate age across hops; never reset TTL when a response reaches a new cache.
- **Request `max-age=N`:** constrains stored response age accepted by the client, unlike response `max-age`; request `no-cache` forces validation before reuse.
- **`no-cache` differs from `no-store`:** storable yet must validate, versus forbidden from HTTP cache storage.
- **`private` differs from `public`:** shared caching has data boundaries; `s-maxage` on authorized responses requires extra care.
- **`Expires` and heuristic freshness:** alternative mechanisms when higher-precedence directives are absent; never assign an arbitrary “default 1-hour” TTL.
- **`ETag`/`Last-Modified` and `304`:** verify a representation remains valid and skip resending the body; `304` contains no new body.
- **`must-revalidate` and stale extensions:** govern when entries past the freshness window may be used; stale does not become valid automatically on origin errors.
- **Browser fresh HIT differs from CDN fresh HIT differs from `304` revalidation:** saving network, upstream requests, and bytes to different extents.
- **HTTP/1.1, HTTP/2, and HTTP/3 preserve caching semantics**, despite differing transport/framing and connection reuse.
- **TTL is both a product and operational choice**, weighing correctness, staleness cost, security, invalidation, and empirical measurements.

Always ask: **“How old is this response per `Date`/`Age`?”, “Should this cache tier use `max-age` or `s-maxage`?”, and “Does the entry match the request and have permission for reuse without validation?”**. Answering those three questions accurately lets you design freshness that **reduces latency, offloads origin traffic, and keeps HTTP client–server communication semantically accurate**.
