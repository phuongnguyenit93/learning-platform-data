# must-revalidate and Conditions for Reusing Stale Data

A cache holds a catalog JSON with `Cache-Control: public, max-age=60, must-revalidate`. At second 30, the HTTP response can still be **fresh** and served immediately if no other validation requirement applies. At second 90, the response is **stale**. Right then the origin loses connectivity. May the cache grab the old JSON off disk and return it to the client “to avoid an error”?

**No.** When `must-revalidate` is in effect, the cache **must not reuse a stale response without successful validation under HTTP rules**. If the cache cannot contact the validation authority, it must return an appropriate error response instead of arbitrarily serving the stale copy; when no better error status applies, `504 Gateway Timeout` is commonly used at the cache layer.

This is a critical difference between **“the cache still holds the body,”** **“the response is still fresh,”** and **“the stale response is permitted to be used.”** A file sitting on disk does not automatically grant an HTTP cache reuse rights, and an origin failure does not disable `must-revalidate`.

Example:

```http
GET /catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v5"
Content-Type: application/json

{"version":5,"items":[]}
```

At 09:01:30, the cache can send:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v5"
```

If it receives a valid `304 Not Modified`, the cache updates the stored response and reuses the old body. If the origin returns `200` with a new version, the cache uses the new response per conditions. **If validation fails, never turn stale v5 into a fresh HIT by ignoring the directive.**

This lesson belongs to the **Caching** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, covering the full HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections; practicing caching, redirects, content negotiation, and transport errors for semantically sound client–server communication. Direct topic: **“must-revalidate and conditions for reusing stale data.”**

## 1. Objectives and four terms to distinguish

After this lesson, you can:

1. Explain **fresh**, **stale**, **storage**, and **reuse** of an HTTP cached response.
2. State precisely when `Cache-Control: must-revalidate` begins binding a cache.
3. Analyze outcomes when origin returns `304`, `200`, `503`, times out, or is completely unreachable.
4. Distinguish `must-revalidate` from `no-cache`, `no-store`, `max-age=0`, `proxy-revalidate`, and `s-maxage`.
5. Explain why request `max-stale` cannot override an effective `must-revalidate`.
6. Understand the extensions `stale-while-revalidate`, `stale-if-error`, and limits when mixing with directives prohibiting stale reuse.
7. Identify how browser/private and CDN/shared caches must evaluate age, authority, URI, `Vary`, authorization, and validators.
8. Use curl, Java HttpServer, Java HttpClient, and logging to simulate revalidation, origin outages, and fallback errors.
9. Design TTLs and fail-closed/fail-open behavior suited to business correctness, security, and availability.

### 1.1. Storage differs from reuse

| Concept | Question | Example |
| --- | --- | --- |
| **Store** | May the cache retain status, headers, and body? | `no-store` prevents HTTP caches from storing |
| **Select/match** | Does the stored entry match method + target URI + `Vary` for the new request? | Vietnamese GET does not automatically match English variant |
| **Freshness** | Is the response age within freshness lifetime? | `max-age=60`, current age 30s → potentially fresh |
| **Reuse** | May a matching entry satisfy the new request right away? | Once stale, `must-revalidate` forces validation |
| **Revalidate** | Is the stored representation still valid? | Conditional GET + `304` |
| **Evict/purge** | Does the stored entry still exist in cache storage? | A stale entry can be kept for validation; purge deletes the entry |

**`must-revalidate` does not forbid storage.** A cache can store the response with body and ETag. It restricts **reuse once the response becomes stale**, not deleting the cached response the instant TTL expires.

### 1.2. Fresh vs. stale vs. validated

Suppose a response has:

```http
Cache-Control: public, max-age=120, must-revalidate
ETag: "article-v8"
```

- **Fresh:** current age has not reached the 120-second freshness lifetime, and no other request condition forces validation. The cache can return the stored response if matching and permitted.
- **Stale:** current age has reached/exceeded the 120-second freshness limit. The cache still has the body, yet `must-revalidate` **forbids reuse before successful validation**.
- **Validated:** the cache performs appropriate HTTP validation. On success, the stored response's metadata updates and the cache can use the representation once conditions are re-satisfied.
- **Not stored:** the cache holds no entry at all, or the entry was purged/evicted. Must fetch/return error; there is no stored body to revalidate.
- **Revalidation failed:** origin errors/times out or preconditions cannot be resolved. The cache must not treat that as successful validation.

### 1.3. Why constrain stale data?

Some data **can tolerate an old copy**: public logos, decorative images, non-critical blog posts. Other data **should not be served stale when unconfirmable**: prices requiring consistency, critical notices, frequently changing feature lists, or metadata needing accuracy.

`must-revalidate` lets the origin state: *“Once the response stops being fresh, do not trade correctness to serve stale just because origin is unavailable.”* Yet this directive **does not make the response the latest data inside the freshness window**, does not guarantee strong database consistency, and does not replace authorization.

### 1.4. Overall decision diagram

```mermaid
flowchart TD
    R["Client GET"] --> S{"Matching and permitted stored entry?"}
    S -- "No" --> M["MISS → upstream"]
    S -- "Yes" --> F{"Response still fresh?"}
    F -- "Yes" --> Q{"Request/response forces other validation?"}
    Q -- "No" --> H["May return fresh stored response"]
    Q -- "Yes" --> V["Validate via upstream"]
    F -- "No" --> K{"must-revalidate or stale-ban constraint?"}
    K -- "Yes" --> V
    K -- "No" --> P["Evaluate stale permission under other rules"]
    P --> V
    P --> ST["Serve stale only if genuinely allowed"]
    V --> O{"Validation outcome?"}
    O -- "Valid 304" --> U["Update metadata + use stored body"]
    O -- "New representation 200" --> N["Use new response, re-evaluate store"]
    O -- "Error/unreachable" --> E["Do not serve forbidden stale; return appropriate error"]
```

**Key branching point:** `must-revalidate` **does not force validation while the response is fresh**, unless another request/response directive requires it. It **forces validation before reuse once the response is stale**.

## 2. `must-revalidate` on responses: core semantics

### 2.1. Syntax

```http
Cache-Control: max-age=60, must-revalidate
```

`must-revalidate` is a **response directive** with no time parameter. `max-age=60` sets a 60-second freshness lifetime; `must-revalidate` governs reuse conditions once stale. The two directives complement each other.

For a compliant HTTP cache:

1. If the response is fresh, the request matches, and no other directive forces validation, **reuse is allowed**.
2. If the response is stale, **must not reuse** before successful validation per HTTP rules.
3. If the cache loses connectivity to the validation source, **it must emit an appropriate error response** rather than serving the forbidden stale body. `504 Gateway Timeout` is commonly chosen when the cache cannot satisfy the request due to being unable to reach upstream, unless another error code fits better.
4. A stored entry may remain retained for validation after connectivity recovers, yet must not be used against policy while unvalidated.
5. The directive does not force the cache to store the response; storage still depends on method, status, `no-store`, `private`, auth, `Vary`, quota, and implementation.

### 2.2. A still-fresh response does not need revalidation just for `must-revalidate`

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=300, must-revalidate
ETag: "catalog-v3"

{"version":3}
```

If the cache still matches and current age is ~90 seconds, the entry **can fresh HIT**. `must-revalidate` does not mean “every request must re-ask origin.” That is closer to the role of response `no-cache`.

However, if the **request** carries `Cache-Control: no-cache`, even a fresh entry still requires successful validation before reuse. Evaluate **both request and response directives**.

### 2.3. When TTL expires while origin remains ready

Suppose the response is fresh for 60 seconds; at second 75, the cache holds ETag `"v5"`:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "v5"
```

Origin confirms no change:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:01:15 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "v5"
```

`304` **has no response content**. The cache updates the matching stored response's metadata and can reuse the old body after successful validation. No need to re-download JSON bytes if the body is unchanged.

If content changed, the origin can send `200` with the new representation/ETag. The cache evaluates store/reuse under the new policy; it does not keep stale v5 by default.

### 2.4. When TTL expires while origin errors or loses network

```text
t=0s    Cache stores response, max-age=60, must-revalidate
t=45s   Matching GET → can fresh HIT
t=90s   Matching GET → stale; must validate
t=90s   Origin unreachable/timeout
         → Must not serve stale body due to must-revalidate
         → Appropriate error response, often 504 when unreachable
```

A cache cannot say “origin is erroring, so give the client the old copy to boost uptime” when that violates `must-revalidate`. If the business wants **stale-on-error**, choose **a different deliberate policy**, accept the consequences, and avoid emitting contradictory directives forbidding stale reuse.

### 2.5. Error HTTP statuses do not equal successful validation

- Valid `304 Not Modified` for the matching stored representation → validation succeeded, cache may use stored body.
- `200 OK` with a new representation → use new response and evaluate storing; do not treat old stale entry as valid.
- `503 Service Unavailable`, timeout, closed connection → **not** successful validation of the old body.
- `401`/`403` or redirect from origin → handle response per protocol/authorization/redirect semantics, never “serve old body because origin did not return 304.”
- Cache-generated errors when upstream is unreachable → do not make the stale body legal.

### 2.6. The conservatism of `must-revalidate` is intentional

`must-revalidate` can cause users to **see errors** during origin trouble even though the edge still holds an old body. That is an intentional trade-off: **never present a stale representation as if it were still valid**. If the product genuinely accepts old content to preserve availability, define clear staleness tolerance and a different policy instead of adding `must-revalidate` “just to be safe” and trying to bypass it during errors.

## 3. Response age: when exactly is it stale?

### 3.1. Freshness lifetime is not time spent inside one cache

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120, must-revalidate
Age: 50
```

A cache receiving a response already carrying `Age: 50` **must not reset a full 120 seconds from receipt time**. Response age already accumulated upstream. If current age is ~50 seconds, remaining freshness is only ~70 seconds.

For `must-revalidate`, the critical boundary is **`current_age` vs. `freshness_lifetime`**, not how many minutes the file sat on this single cache's disk.

### 3.2. Conceptual age formula per HTTP caching

Quantities:

| Symbol | Meaning |
| --- | --- |
| `request_time` | Time cache sent upstream request |
| `response_time` | Time cache received upstream response |
| `date_value` | Timestamp from `Date` in response |
| `age_value` | Upstream-declared `Age` value, in seconds |
| `now` | Time cache evaluates reuse |
| `freshness_lifetime` | Age span considered fresh per policy |

How an HTTP cache estimates current age in the standard model:

```text
apparent_age          = max(0, response_time - date_value)
response_delay        = response_time - request_time
corrected_age_value   = age_value + response_delay
corrected_initial_age = max(apparent_age, corrected_age_value)
resident_time         = now - response_time
current_age           = corrected_initial_age + resident_time

fresh (by age)        = current_age < freshness_lifetime
stale                 = current_age >= freshness_lifetime
```

This is an **illustrative model** for valid timestamps; HTTP-date, `Age`, clock skew, missing metadata, and rounding have rules/edge cases. Never write a production cache using only a simple subtraction.

### 3.3. Exercise: 120s TTL, upstream Age 50

Assume negligible network delays for clarity:

```text
max-age                  120 s
Age on cache receipt      50 s
Resident time in cache    40 s

current_age ≈ 50 + 40 = 90 s
remaining freshness ≈ 120 - 90 = 30 s
→ Entry can still be fresh; must-revalidate does not bind yet.
```

After the cache holds it 31 seconds longer:

```text
current_age ≈ 121 s
→ Stale
→ must-revalidate: must validate before reuse.
```

If origin goes offline, the stale response **must not be served** even though the body is intact.

### 3.4. `Date`, `Expires`, and `s-maxage`

In cache-eligible responses:

- `max-age=N` sets an N-second freshness lifetime for applicable caches.
- `s-maxage=N` targets **shared caches**, overrides response `max-age`/`Expires`, and carries revalidation semantics when stale for shared caches.
- `Expires` is an absolute HTTP-date deadline when no higher-precedence freshness directive exists.
- Without explicit freshness, heuristic freshness applies only in standard-permitted cases; never default a single TTL across all GETs.
- `Age` (seconds) reflects accumulated age, not request latency.

Example:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300, must-revalidate
Age: 90
```

Browser/private cache has a 60s freshness lifetime → response is already stale by age. CDN/shared cache has a 300s lifetime → can still be fresh. `must-revalidate` binds **each cache once the response turns stale under that cache's own applicable policy**.

### 3.5. Two cache tiers, no age reset

```mermaid
sequenceDiagram
    participant O as Origin
    participant S as CDN shield
    participant E as CDN edge
    participant B as Browser
    O-->>S: 200, Date 09:00, max-age=60, s-maxage=300
    Note over S: Holds ~40 seconds
    S-->>E: 200 cached, Age approx 40
    Note over E: Holds ~70 seconds more
    E-->>B: 200 cached, Age approx 110
    Note over B: Browser sees age ~110 > max-age 60
    Note over E: Shared lifetime 300, entry may still be fresh
```

A downstream cache must not “add 300 seconds” while forgetting upstream `Age`. Once the shared entry turns stale, `must-revalidate` (and constraints from `s-maxage` when applicable) mandates validation before reuse.

### 3.6. Status alone does not determine freshness

Statuses `200`, `301`/`308`, or `404` can have caching semantics under appropriate conditions; freshness cannot be inferred from status alone. A stale cached `404` with `must-revalidate` must also not be arbitrarily served when origin is unreachable, and a stale redirect must not keep serving an old `Location` when policy forces validation.

**Freshness calculation precedes stale-reuse decisions; storage eligibility and variant selection still must hold.**

## 4. Comparing `must-revalidate` with `no-cache`, `no-store`, and `max-age=0`

All of these can prevent a cache from using a stored response in some situation, yet why and when differ.

### 4.1. Core comparison table

| Response directive | Storable? | While fresh | Once stale | Origin disconnected |
| --- | --- | --- | --- | --- |
| `public, max-age=60` | May | May reuse if matching | Check rules; some stale cases allowed | May have stale exceptions if not forbidden |
| `public, max-age=60, must-revalidate` | May | May reuse if matching | **Must pass successful validation before reuse** | **Must not serve forbidden stale**; return appropriate error |
| `public, no-cache` | May | **Must validate before reuse**, even while fresh | Must validate | Do not reuse unvalidated stored body |
| `no-store` | **No** | No valid stored body | No valid stored body | No stored response for fallback |
| `public, max-age=0` | May | Lifetime 0 so usually not fresh after store | Evaluate stale rules if no must-revalidate | Not automatically synonymous with `must-revalidate` |
| `private, max-age=60, must-revalidate` | May in private cache | Private cache can fresh HIT | Private cache must validate | Private cache must not serve forbidden stale |
| `public, s-maxage=300` | May in shared cache if eligible | 300s shared lifetime | Shared cache faces revalidation constraint like proxy-revalidate | Shared cache must not arbitrarily serve stale |
| `public, max-age=60, proxy-revalidate` | May | May reuse while fresh | **Shared cache** must validate; private cache follows other rules | Shared cache must not use forbidden stale |

This table assumes other conditions (method/status/URI/`Vary`/Authorization/request headers) align. **“May store” does not mean the cache is forced to store.**

### 4.2. `no-cache`: validation even while fresh

```http
Cache-Control: public, max-age=600, no-cache
```

Even at a current age of 10 seconds, the cache **still must pass successful validation before reuse** due to `no-cache`. This differs from:

```http
Cache-Control: public, max-age=600, must-revalidate
```

At age 10 seconds, the entry can fresh HIT without validation; only once stale does `must-revalidate` bind.

**Never use `must-revalidate` when the intent is “check origin/upstream on every visit.”** To get that semantics, use `no-cache` with a suitable validator.

### 4.3. `no-store`: forbids storage, completely different from reuse

```http
Cache-Control: no-store
```

A compliant HTTP cache must not store this response, so no stored entry from that exchange exists to serve stale or revalidate. `must-revalidate` permits storing the body and reusing it while fresh; **`no-store` forbids storing from the start**.

Emitting:

```http
Cache-Control: no-store, must-revalidate, max-age=60
```

creates confusing intent: caches must still honor `no-store`, leaving no valid entry to apply `must-revalidate`. Fix it into a concise, unambiguous policy.

### 4.4. `max-age=0`: zero freshness does not forbid all stale allowances

```http
Cache-Control: public, max-age=0
```

A zero freshness lifetime usually makes the response stale immediately on the next use. Yet it is an **age limit**, not an explicit prohibition against every HTTP-permitted stale scenario like `must-revalidate`.

```http
Cache-Control: public, max-age=0, must-revalidate
```

Across many subsequent GETs, the cache will need validation before reuse. Even so, **do not treat this config as an absolute synonym for `no-cache`** because the directives carry independent scope and semantics; when needing “validate before every reuse,” emit `no-cache` explicitly.

### 4.5. `private`: restricts cache tier, does not permit stale

```http
Cache-Control: private, max-age=60, must-revalidate
```

- **Shared cache:** unqualified `private` prevents storing the full response.
- **Browser/private cache:** may store and use fresh responses within limits.
- Once the private stored response turns stale, `must-revalidate` forces successful validation before reuse.
- `private` does not auto-delete browser caches on logout or account switches.

`private` and `must-revalidate` complement each other: one governs **where it may be stored**, the other governs **when it may be reused**.

### 4.6. `must-revalidate` does not replace authorization

An origin must never return personalized JSON with:

```http
Cache-Control: public, max-age=60, must-revalidate
```

and trust that caches will verify tokens once stale. **Before turning stale**, a shared cache can return the stored body if allowed to store and matching by design; missing identity partitioning/access control can cause cross-user leaks right while fresh. `must-revalidate` is not an authorization mechanism.

## 5. `proxy-revalidate` and `s-maxage`: shared-cache limits

### 5.1. What is `proxy-revalidate`?

```http
Cache-Control: public, max-age=60, proxy-revalidate
```

This response directive requires **shared caches** to revalidate once stale before reuse. `proxy-revalidate` has an effect close to `must-revalidate`, yet **its scope is shared caches**.

| Directive | Private/browser HTTP cache | Shared/CDN HTTP cache |
| --- | --- | --- |
| `must-revalidate` | Constrains stale reuse | Constrains stale reuse |
| `proxy-revalidate` | Does not impose the same shared-specific constraint | Constrains stale reuse |
| `s-maxage=N` | Not used as private freshness lifetime | Sets shared freshness lifetime N and imposes stale revalidation effect |
| `max-age=N` | Freshness lifetime N when applicable | Freshness lifetime N unless overridden by `s-maxage` |

If a CDN receives `proxy-revalidate` or `s-maxage`, never casually serve stale just because a private browser cache might have a different policy.

### 5.2. `s-maxage` is more than a longer TTL

```http
Cache-Control: public, max-age=30, s-maxage=300
```

- Private/browser cache evaluates `max-age=30`.
- Shared/CDN cache evaluates `s-maxage=300`.
- `s-maxage` also carries **stale validation constraints** in shared caches, similar in scope to `proxy-revalidate`.
- At the CDN, when `current_age >= 300` seconds, do not serve stale without successful validation per the applicable restriction.

Thus in shared caches, adding `proxy-revalidate` alongside `s-maxage` is usually **redundant regarding stale revalidation**. Still evaluate cacheability, methods, authorization, and other policies.

### 5.3. Scenario: browser stale while CDN still fresh

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300, must-revalidate
Age: 90
ETag: "catalog-v5"
```

- Browser receives a response ~90 seconds old: **stale** against private `max-age=60`.
- CDN may still be fresh under shared `s-maxage=300`.
- Browser needs validation before reuse due to `must-revalidate`; it can send a conditional request to the CDN.
- If the CDN has a matching stored representation and can resolve the conditional request per HTTP rules, **it does not necessarily have to contact the origin**.
- While fresh, the CDN does not violate its own `must-revalidate`; the browser must evaluate metadata/validation per browser policy.

**Never conclude “must-revalidate always hits the final origin server on every request.”** An upstream/intermediary HTTP cache can resolve conditional requests under its own rules if it holds a matching stored representation and conditions are met.

### 5.4. Constraint scope differs from privacy

`proxy-revalidate` is **not** `private`. A `public, proxy-revalidate` response can still be stored by a CDN if eligible. `s-maxage` also does not mean “CDN internal data only”; it concerns shared-caching capability and freshness, not sensitivity classification.

### 5.5. Authorization: an overlooked detail

HTTP caching places special restrictions on responses to requests carrying `Authorization`. In standard-specified cases, **`must-revalidate`**, **`public`**, or **`s-maxage`** are directives that can permit shared caching when remaining conditions hold.

This is a **security warning**: `must-revalidate` is not a directive ensuring “shared caches will never store token-scoped data.” For bodies scoped to users/tenants or carrying PII:

- Never casually attach `public`/`s-maxage` to boost edge HITs.
- Use `private` or `no-store` depending on sensitivity and requirements.
- Never treat `Vary: Authorization` as an authorization engine.
- If designing identity-scoped partitioning, identity must be authenticated and scope/keys verified end-to-end.
- Test at least two users/tenants, logout, token rotation, and edge config changes.

A shared cache executing revalidation properly yet serving **the wrong recipient** is still a severe incident.

## 6. Request directives: can a client wanting stale override `must-revalidate`?

### 6.1. Request `max-stale`

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=60
```

The client indicates it **can accept** a stored response past freshness by at most 60 seconds, if HTTP rules and response constraints permit. Yet request `max-stale` **does not override** a response's `must-revalidate` prohibition on serving stale.

Example:

```text
Response: Cache-Control: public, max-age=120, must-revalidate
current_age: 145 s
staleness:   25 s
Request:     Cache-Control: max-stale=60

→ Even though stale 25 < 60, the cache MUST NOT reuse without validation.
```

If the response carries no directive forbidding stale reuse and other conditions hold, `max-stale` can allow serving stale within the client's tolerance. A cache may still choose not to do so.

### 6.2. Request `no-cache`: forces validation even while fresh

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache
```

Even if the stored response is:

```http
Cache-Control: public, max-age=300, must-revalidate
```

and current age is only 20 seconds, request `no-cache` **forces validation before reuse**. Response `must-revalidate` itself did not trigger yet because the entry is fresh, yet the request directive adds its own constraint.

### 6.3. Request `min-fresh`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: min-fresh=30
```

The client wants a response with **at least ~30 seconds of freshness remaining**. A stored response with `max-age=120` and current age 100 has ~20s remaining freshness, so it fails the client's requirement even though not stale under origin policy. The cache must satisfy this request per HTTP rules rather than stretching lifetime from 120 to 150.

### 6.4. Request `max-age=0`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=0
```

The client constrains the acceptable response age. In practice this can trigger validation, yet **request `max-age=0` is not response `must-revalidate`** and does not rewrite the origin's response headers.

### 6.5. Request `only-if-cached`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: only-if-cached
```

The client asks the cache not to send an upstream request. If the cache **cannot validly satisfy the request from a stored response**, an implementation handling the directive can return `504 Gateway Timeout` per rules. When a stored entry is stale and `must-revalidate` blocks reuse without validation, `only-if-cached` **does not make the stale body valid**.

### 6.6. Request `no-store` is not a revalidation demand

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store
```

Request `no-store` forbids storing this exchange's request/response per semantics, **not automatically equivalent to request `no-cache`**. If the goal is forcing validation before reuse, use request `no-cache`. Nor should request `no-store` be treated as a purge command for existing cached entries.

### 6.7. Conclusion on permission to serve stale

**A client can express willingness to accept stale data, yet cannot unilaterally override an explicit response directive forbidding stale.** Likewise, CDN vendor settings must not disable `must-revalidate` merely to raise availability without appropriate contract/protocol semantics.

## 7. `stale-while-revalidate`, `stale-if-error`, and outage policies

Sometimes a product wants **higher availability** rather than surfacing errors whenever origin fails to respond. HTTP includes mechanisms permitting bounded stale reuse under defined conditions, yet keep them distinct from `must-revalidate`.

### 7.1. Stale is not permitted automatically

A stale response can only be used when there is a **permitting basis** in HTTP/cache policy and no binding directive forbids it. Relevant contexts include:

- Client sends `max-stale` and the response has no prohibition.
- Origin emits the `stale-while-revalidate` extension to a supporting cache.
- Origin emits the `stale-if-error` extension under supported error conditions.
- Certain disconnected-cache scenarios allowed by rules **in the absence of an explicit prohibition**.
- Vendor-specific policies must not override mandatory restrictions.

If a response carries `must-revalidate` and has gone stale, **never treat an origin error alone as permission to serve the stored body**.

### 7.2. `stale-while-revalidate`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "news-v8"
```

A supporting cache may, within a permitted stale window, **serve the old body** to a request while performing revalidation/refresh. This can lower latency for hot resources right when TTL expires.

Idealized timeline example:

```text
t=0      Response created, max-age=60
t=40     Fresh: can HIT
t=65     Stale 5s: may serve stale per extension if conditions allow
          Concurrently revalidates in background
t=88     Stale 28s: still within window if policy/implementation allows
t=95     Stale 35s: past 30s window; must not serve stale under this extension
```

`stale-while-revalidate=30` **does not turn `max-age=60` into `freshness_lifetime=90`**. At t=65 the entry is still stale; the extension may permit stale responses with caveats, rather than declaring them fresh.

### 7.3. `stale-if-error`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-if-error=300
ETag: "article-v8"
```

A supporting cache can use a stale response within bounds when encountering eligible error conditions, reducing disruption for stale-tolerant public content.

For example, a public guide is 200 seconds old (`max-age=60`, so 140s stale). If origin temporarily returns `503` and `stale-if-error=300` validly applies, the stored body can be served. Yet if policy carries another prohibition, never casually assume every error permits fallback.

### 7.4. Never mix stale extensions with `must-revalidate` and cherry-pick behavior

Misleading header:

```http
Cache-Control: public, max-age=60, must-revalidate, stale-if-error=300
```

`must-revalidate` states stale responses **must not be reused before successful validation**. `stale-if-error` aims to reuse stale on error. In design, **never assume stale extensions override `must-revalidate`**; never use contradictory config as a “require validation yet ignore it on origin error” trick.

Similarly:

```http
Cache-Control: public, max-age=60, must-revalidate, stale-while-revalidate=30
```

Never assume `stale-while-revalidate` overrides `must-revalidate`'s prohibition. If the business wants a stale grace period, emit a **consistent** policy and verify cache implementation, source of truth, and outage behavior.

### 7.5. `s-maxage` and stale extensions at the CDN

`s-maxage` targets shared caches and carries stale revalidation constraints. Therefore never configure a CDN to “always serve stale on error” while blindly ignoring `s-maxage`/`must-revalidate`. Check standard semantics and vendor behavior before promising availability SLAs built on stale responses.

### 7.6. Three business choices

| Goal | Illustrative policy | Trade-off |
| --- | --- | --- |
| Never serve stale when unconfirmable | `public, max-age=60, must-revalidate` | May error during origin downtime |
| Bounded stale while refreshing | `public, max-age=60, stale-while-revalidate=30` | Can serve old content within grace window |
| Serve old copy on origin error within bounds | `public, max-age=60, stale-if-error=300` | Higher availability yet data can be stale |
| Do not store response in HTTP cache | `no-store` | No HTTP cached body for fallback |
| Store yet require check before every reuse | `public, no-cache` + validator | Every reuse needs successful validation |

These policies are examples for **suitable public data**; personalized/sensitive endpoints need separate review. Never pick stale fallback for balances, permission decisions, token validity, or checkout charges just to hide errors.

### 7.7. If fail-open is genuinely desired, publish the contract explicitly

If the service agrees “news feed may be up to 5 minutes stale during origin errors”:

1. Document the content's **staleness tolerance**.
2. Choose response directives **consistent** with desired behavior.
3. Explicitly test `503`, timeouts, connection resets, DNS/proxy outages, and expired stale windows.
4. Determine which caching tiers may serve stale (browser, edge, shield).
5. Monitor stale-served request counts, maximum age, and outage duration.
6. Provide UI/“data may be outdated” notices where appropriate.
7. Never bypass access controls, `Vary`, or `Authorization` constraints.
8. Plan for grace-period expiry: errors, degraded mode, or alternative data sources.

## 8. Revalidation patterns and handling abnormal responses

### 8.1. Revalidation with ETag

Origin has a stored representation:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, must-revalidate
ETag: "product-v10"
Content-Type: application/json

{"version":10,"name":"Example"}
```

Once stale, cache sends conditional GET:

```http
GET /product/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-v10"
```

If representation has not changed:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "product-v10"
Cache-Control: public, max-age=60, must-revalidate
```

Correct result: cache **updates stored response metadata per HTTP rules** and reuses the old body if matching, without parsing `304` as a JSON body.

### 8.2. ETag must belong to the selected representation

Origin has two representations by `Accept-Language`:

```http
Cache-Control: public, max-age=60, must-revalidate
Vary: Accept-Language
Content-Language: vi
ETag: "product-vi-v10"
```

An `Accept-Language: en` request must not get the Vietnamese body after validating “against some ETag.” The cache must choose the exact variant per method/target URI/`Vary` and matching validator.

For `Accept-Encoding: gzip` and `identity`, coded bytes, ETag, and `Vary: Accept-Encoding` management must also align. HTTP/2 HPACK or HTTP/3 QPACK **do not** replace content coding and do not eliminate matching requirements.

### 8.3. `Last-Modified` instead of ETag

```http
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Cache-Control: public, max-age=60, must-revalidate
```

Once stale, the cache can send:

```http
GET /public-notes HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT
```

If origin confirms unchanged, `304` is the validation response. `Last-Modified` usually has second-level resolution, which can miss rapid edits if handled poorly. `ETag` usually expresses versions better for many use cases.

If a request sends both `If-None-Match` and `If-Modified-Since`, the server must follow HTTP **precondition precedence**, rather than evaluating both with an arbitrary OR.

### 8.4. Weak and strong validators

- **Strong ETag** `"v10"`: useful when strong comparison and byte representation identity matter.
- **Weak ETag** `W/"v10"`: used for semantic equivalence where HTTP allows; not proof all bytes match identically.
- `If-None-Match` for GET/HEAD uses weak comparison under HTTP rules.
- `If-Range` and partial content carry separate strong-validation restrictions.

A simple Java lab doing exact string matching **is not a production HTTP conditional parser**.

### 8.5. `304` after validation carries no new body

```mermaid
sequenceDiagram
    participant B as Browser lacking local body
    participant E as CDN with stale entry
    participant O as Origin
    B->>E: GET /product/42
    E->>O: Conditional GET + If-None-Match v10
    O-->>E: 304 Not Modified, headers
    E->>E: Match stored representation + update metadata
    E-->>B: 200 OK + stored body v10
    Note over B,O: Origin does not re-transfer JSON bytes
```

**Origin returning `304` while browser sees `200` is valid** when the browser lacks a stored body while the CDN holds one. Those are two different HTTP exchanges.

If the browser holds a private stored body, the browser can receive `304` from upstream and reuse its local body. Never infer cache behavior at one hop from status at another hop.

### 8.6. If origin sends a new `200`

Suppose ETag moves from `"product-v10"` to `"product-v11"` and body changes. The cache must:

1. Use the new response for the current exchange per semantics.
2. Re-evaluate response eligibility: `no-store`? `private`? status/method/auth?
3. Update/write the entry under exact cache key/`Vary`/metadata if permitted.
4. Never keep v10 as “validated” once the origin stated the representation changed.

### 8.7. If origin returns `500`/`503` or is unreachable

Cache holds a stale `must-revalidate` response. Origin returns an error:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Temporarily unavailable"}
```

A `503` response **is not successful validation** of the old body. The cache can forward/generate an error suited to its role and constraints, yet **must not pull stored v10 to answer `200`** when stale reuse is forbidden by `must-revalidate`.

If upstream is unreachable, the cache can generate `504` or an appropriate error code per rules. Never call a `503` response “validated” just because upstream returned some bytes.

### 8.8. If revalidation receives a redirect or `401`

A conditional GET can receive `301`/`302`/`307`/`308` or `401`/`403` depending on origin/session. The cache must process the new response per HTTP/authorization semantics. It must never treat any non-`304` status as license to serve the stored body.

A redirect with `Location` triggers a **new request** when followed by the client, with its own target URI/cache key. A `401 Unauthorized` may signal expired credentials; **stale cached protected content must never be used to bypass auth errors**.

### 8.9. Stale partial responses and Range

A cache can retain `206 Partial Content` for Range requests, yet reassembly/validation must obey HTTP caching rules so byte ranges from **different representation versions** are never spliced together.

`If-Range` has appropriate strong-validator requirements; never mix a weak ETag from v10 with a Range from v11 and call the file valid. `must-revalidate` does not make `206` safe if validator/Range handling is broken.

## 9. End-to-end timeline: from fresh HIT to error during origin outage

### 9.1. One response, four requests

Suppose:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v5"
```

| Time GMT | Idealized current age | Origin | What the cache should do |
| --- | ---: | --- | --- |
| 09:00:10 | ~10 s | Up | May fresh HIT if entry matches |
| 09:00:50 | ~50 s | Down | May fresh HIT because not yet stale and no other request directive forces check |
| 09:01:10 | ~70 s | Up, content unchanged | Revalidate → receives 304 → use stored body |
| 09:01:30 | Depends on post-304 metadata | Down | Do not guess: compute age after successful validation; if fresh may HIT, if stale do not serve without revalidation |

Timestamp 09:01:30 **cannot** simply be treated as 90 seconds stale from the original `Date` if the cache successfully validated at 09:01:10 and metadata updated properly. Equally, never add “60 seconds from seeing 304” while ignoring metadata/timing rules.

### 9.2. When response is stale yet request carries `max-stale`

```text
Response: max-age=60, must-revalidate
Current age: 90 s
Request: max-stale=600
Result: Do not reuse stale body before successful validation.
```

Client tolerance for stale data **does not invalidate** the origin's restriction.

### 9.3. When origin provides no validator

Cache has a stale body yet the response lacked `ETag`/`Last-Modified`. It may need to send a normal GET to fetch a new representation. `must-revalidate` does not force the origin to emit an ETag, yet **without a validator, a valid `304` cannot be produced**.

### 9.4. When proxy traverses a CDN shield

```text
Browser → CDN edge → CDN shield → Origin
```

The edge is stale per policy, yet the shield may still be fresh and answer the conditional request per HTTP rules; the origin does not necessarily see every validation from the edge. Observe the **specific cache tier and hop** before claiming a request hit the database.

### 9.5. When the cache never stored the response

If the CDN previously bypassed due to `no-store`, `private`, or quota, a new GET is a MISS. `must-revalidate` on an earlier response does not magically create a stored entry. The cache fetches upstream and returns the new response; there is no stored body to serve stale.

### 9.6. When the client wants an offline snapshot

If the business genuinely wants to display an old copy even when upstream cannot validate, design a **separate offline snapshot mode** with clear age/source labels rather than claiming it is HTTP cache reuse honoring `must-revalidate`. For sensitive data, offline storage also needs its own encryption, authentication, and retention policy.

## 10. Operations: balancing correctness, availability, and performance

### 10.1. The cost of forbidding stale

Suppose a public catalog gets 2,000 GETs/second. The CDN caches `max-age=60, must-revalidate`:

- While fresh: edge serves many HITs, cutting origin load.
- Once stale: must validate/fetch before reuse.
- During a prolonged origin outage: cache has no permission to return the stale body due to `must-revalidate`, so errors may surface to many users.
- Once origin recovers: validators/`304` save bytes vs. re-downloading full JSON, yet still generate upstream validation work.

No single policy optimizes both “never stale” and “never error when origin is unavailable.” **This is a trade-off, not something CDN config fixes just by boosting hit ratio.**

### 10.2. Request collapsing when a hot key turns stale

An edge has hot key `/catalog?lang=vi` expire freshness just as thousands of requests arrive. If the cache does not coalesce validations, the origin can face a **thundering herd**.

```mermaid
flowchart TD
    A["Hot cached key"] --> B["Entry turns stale"]
    B --> C["Many concurrent GETs"]
    C --> D{"Cache has request collapsing?"}
    D -- "Yes" --> E["Coalesce upstream validation"]
    E --> F["Distribute valid response per result"]
    D -- "No" --> G["Many conditional GETs"]
    G --> H["Higher origin load / latency"]
    H --> F
```

Appropriate measures:

1. **Request collapsing/coalescing:** combine concurrent requests for the same selected representation to share a valid validation outcome.
2. **Origin shield:** reduce validations reaching the final origin when cache layers are configured properly.
3. **Efficient validators:** ETag/Last-Modified that do not require DB queries more expensive than building the body where avoidable.
4. **Avoid synchronized TTLs:** stagger lifecycles across keys where business allows, without altering an individual entry's HTTP semantics arbitrarily.
5. **Scaling/rate control:** prepare origin for revalidation bursts and never emit bogus `304`s.
6. **Deliberate availability policy:** serve stale only when response policy genuinely allows it, never ignoring `must-revalidate`.

### 10.3. Metrics to separate by tier

| Metric | What to measure | Easily confused with |
| --- | --- | --- |
| **Fresh HIT ratio** | Share of requests answered by fresh stored bodies | HTTP status `200` |
| **Stale served ratio** | Share of requests served past freshness when permitted | Fresh HIT |
| **Revalidation rate** | Conditional requests sent upstream | CDN MISS full fetch |
| **304 ratio** | Unchanged validation results at a specific hop | Browser cache HIT |
| **Origin request offload** | Requests kept off origin by cache | Connection reuse |
| **Origin bytes offload** | Body bytes spared from retransmission | Client–edge bytes |
| **Error rate** | `5xx`/timeouts when validation cannot succeed | Stale data from cache |
| **Current age** | Response age when evaluating reuse | Time-to-first-byte |
| **p50/p95/p99 TTFB** | Response latency by cache path | Freshness lifetime |
| **Authorization mismatch incidents** | Cross-user/tenant risk | High hit ratio |

**With `must-revalidate`, 0 unauthorized stale serves** is the compliance target; error rates during origin outages can be higher than in designs allowing stale fallback.

### 10.4. `Cache-Status` and vendor diagnostics

A caching proxy may emit `Cache-Status` or custom headers like `X-Cache`/`CF-Cache-Status` showing HIT, forwarding, TTL, or reasons. However:

- Not every browser/proxy/CDN supports the same fields.
- Multi-cache chains can have different states at each hop.
- `Age` reports estimated response age, **not** binary HIT/MISS.
- `304` at origin does not mean the browser received `304`.
- Status `200` at the client can be an origin response or a cached body after revalidation.

During investigation, log **method + target URI + `Vary`/selected variant + current age + origin status + downstream status + cache tier**.

### 10.5. Fields to log for debugging

```text
request_id
cache_tier
request_method, target_uri (redacted query)
selected_variant, vary_fields
origin_response_policy
current_age_seconds, freshness_lifetime_seconds
revalidation_attempted
validator_type, upstream_status
served_fresh | served_stale | validated_304 | fetched_200 | error
origin_request_count, origin_bytes
downstream_status, ttfb_ms
```

**Never log raw `Authorization`, session cookies, signed URLs, or PII** just to debug cache keys. Use opaque IDs/redaction per security policy. A cached `200` within TTL yet for the wrong identity is a security incident, not an optimization win.

### 10.6. Understanding `504` at the cache properly

If a cache holds a stale `must-revalidate` entry and cannot validate upstream, the cache **must not use the old body to return `200`**. When no other valid response exists, it must generate an error—commonly `504 Gateway Timeout` when upstream cannot be reached; avoid describing `504` as a **mandatory single answer for every root cause**.

- Upstream timeout, proxy lost connectivity → `504` usually makes sense.
- Origin returned an actual `503` → forwarding `503` appropriately works; never treat `503` as validating the old body.
- Access denied due to credentials → handle `401`/`403` and authorization rules, never stale fallback.
- Client cancelled request → handle cancel/connection semantics; never fabricate `200` from a stale body to mask errors.

### 10.7. HTTP connection reuse is not cached response reuse

An HTTP/1.1 keep-alive TCP connection can send a new GET to the origin; HTTP/2 has concurrent streams; HTTP/3 uses QUIC. They cut handshake latency or improve multiplexing, yet **never allow an HTTP cache to violate `must-revalidate`**.

`java.net.http.HttpClient` can also reuse connections across requests, yet without an HTTP response cache implementation, **a network request still occurs** whenever `send` is called.

## 11. Diagnostic guide when seeing stale data or `504` errors

### 11.1. Real-world symptom table

| Symptom | Causes to inspect | Check first |
| --- | --- | --- |
| CDN returns old body despite stale `must-revalidate` | Buggy cache semantics, vendor stale override, wrong `Age`/clock math | Response `Cache-Control`, `Age`, cache logs, upstream status |
| Browser sees `504` despite cached body | Stored entry stale and validation failed | Current age, `must-revalidate`, origin reachability |
| Origin returns `304` while browser sees `200` | Intermediary held body and validated upstream | Origin vs. downstream logs |
| CDN revalidates every request despite long TTL | Response `no-cache` or request `no-cache`, key/validation policy | Both request and response headers |
| Browser hits network while CDN still fresh | Browser private TTL smaller than `s-maxage` | `max-age`, `s-maxage`, `Age` |
| Cached `404` persists after job completes | Negative caching, missing invalidation/policy | `404` `Cache-Control`, `Age`, purge |
| User sees someone else's profile | Shared-cache isolation or app cache bug | **Security priority; bypass/purge** |
| `304` keeps happening despite origin data change | Broken ETag/Last-Modified logic | Compare origin body/version vs. validator |
| `5xx` spikes right after TTL expires | Hot-key stampede, origin unavailable | Revalidation rate, request coalescing |
| Stale data despite `Age` near 0 | Stale application Redis/DB cache | Direct origin and backend source |
| CDN MISS despite cacheable response | `no-store`, `private`, auth, `Vary`, quota, vendor bypass | Store eligibility and cache logs |
| `Age` does not change through CDN | Cached header, rounding, or vendor behavior | Actual cache status, `Date`, timings |

### 11.2. Six-step investigation workflow

1. **Identify the exact resource:** method + scheme/authority/path/query, response status, `Vary`, and selected representation.
2. **Read stored response policy:** `max-age`/`s-maxage`/`Expires`/`must-revalidate`/`no-cache`/`private`/`no-store`. Do not read only the **current** origin response if the edge holds older metadata.
3. **Calculate current age:** `Date`, `Age`, timings, and residence time; determine fresh/stale at the exact cache tier.
4. **Inspect request directives:** are `no-cache`, `max-age=0`, `min-fresh`, `max-stale`, or `only-if-cached` involved?
5. **Trace validation:** did the cache send `If-None-Match`/`If-Modified-Since` to the right upstream? Did it get `304`/`200`/`5xx`/timeout?
6. **Verify outcome:** does the downstream response follow policy? Was forbidden stale served, or was there a session/tenant/validator bug?

### 11.3. Separating HTTP caching bugs from source-data bugs

```text
Browser private HTTP cache
    ↓
CDN edge/shared HTTP cache
    ↓
Origin HTTP handler
    ↓
Application in-memory/Redis cache
    ↓
Database/replica
```

If origin creates a “fresh” `200` from a stale Redis cache, the response `Date` is recent yet **business data is stale**. `must-revalidate` only constrains HTTP cache reuse; it does not invalidate Redis or pick the freshest replica.

### 11.4. During a production outage

Do not blindly disable `must-revalidate` at the CDN to silence all `504`s if the business has not accepted staleness; doing so could serve stale prices, permissions, or transaction data. Better steps:

- Identify which data classes have staleness tolerance.
- If prior response policy forbade stale, handle the outage per the right contract.
- Restore upstream, scale validators, or shift traffic to a healthy origin.
- Monitor error rate, retry surges, and origin readiness.
- When changing policy for **future** responses, remember old stored entries still carry old headers.
- For cross-user/tenant risks, prioritize bypass/purge and scope investigation rather than stale fallback.

## 12. Hands-on with curl and Browser DevTools

### 12.1. Reading response Cache-Control, Date, Age, and ETag

When checking an **authorized endpoint**, inspect headers first:

**Linux/macOS:**

```bash
# GET both headers and body.
curl -i https://example.com/

# Real HEAD, not GET hiding the body.
curl -I https://example.com/

# Track HTTP version, status, TTFB, and total time.
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

`example.com` is an example domain only, with **no guarantee** of returning `must-revalidate`, `ETag`, or `Age`. For verifiable results, use the local Java lab in the next section or a staging CDN you manage.

### 12.2. Always read Cache-Control on both request and response

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/

curl -i -H 'Cache-Control: max-age=0' \
  https://example.com/

curl -i -H 'Cache-Control: max-stale=60' \
  https://example.com/
```

Those headers are **request directives**; they do not automatically rewrite the response's `Cache-Control`.

If a response is fresh with `must-revalidate`, request `no-cache` can still force validation. If a response is stale with `must-revalidate`, request `max-stale=60` does not legalize serving stale without validation.

### 12.3. Manual conditional GET

Once you know the real ETag of the selected representation:

```bash
curl -i -H 'If-None-Match: "article-v1"' \
  https://example.com/article
```

If the endpoint exists and the ETag matches, the origin can return `304`. Yet **standard curl has no built-in persistent HTTP response cache across independent calls**. Sending ETag manually tests only conditional protocol, not that a cache stored, HIT, or reused a body.

### 12.4. Browser DevTools

1. Pick a public URL returning `max-age` + `must-revalidate`, or use an equivalent staging CDN.
2. Open Network; **turn off “Disable cache”** to observe normal caching.
3. On first load, record `Cache-Control`, `Date`, `Age`, `ETag`, `Vary`, response status, and transferred bytes.
4. Reload while fresh using a suitable normal fetch/revisit; separate local HITs, network requests, and reload directives.
5. Wait past freshness lifetime and check conditional requests and `304`/`200`.
6. Use a controllable staging origin to simulate timeout/outage; check whether the cache serves forbidden stale copies.
7. If a CDN is present, compare `Cache-Status`/vendor fields with origin logs rather than looking solely at DevTools status.
8. Test multiple `Accept-Language`/encoding variants to prevent wrong matching.
9. For sensitive data, use **mock accounts/tenants only**; never capture real tokens/PII in screenshots.

### 12.5. HEAD can take a different path from GET

`curl -I` sends **HEAD**, which browsers/proxies can treat differently from GET. Never rely solely on HEAD results to prove whether a CDN holds a stored GET body. A cached HEAD response has semantics for updating GET cache metadata under suitable conditions, yet never manufactures a JSON GET body from HEAD.

### 12.6. Do not infer HIT from a fast response

`curl` reporting `time_starttransfer=0.020` seconds does not prove a cache HIT. A localhost origin can reply fast; HTTP/2 multiplexing or HTTP/3 connection reuse also lowers timings without reusing responses.

## 13. Java Lab: origin mutating data or pausing to test revalidation

The lab uses JDK 11+ `com.sun.net.httpserver.HttpServer`, bound strictly to `127.0.0.1:8098`. It provides:

- `GET /article`: public response `Cache-Control: public, max-age=5, must-revalidate` + ETag and `Vary: Accept-Language`.
- `POST /control/version-up`: increments version and changes ETag/body.
- `POST /control/offline-on`: switches simulated origin to return `503` for `GET /article`.
- `POST /control/offline-off`: restores origin operation.
- Control routes return `no-store` and are strictly for controlling the lab.

**Mandatory limitation:** The lab is an **origin**, not an HTTP caching proxy. It **does not implement cache lookup/store/reuse/`current_age`**. To observe a real cache deciding not to serve stale and returning an error, place an **authorized staging test caching proxy** in front of the lab. Direct curl calls alone do not prove browsers/CDNs obey `must-revalidate`.

### 13.1. Create `MustRevalidateLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class MustRevalidateLab {
    private static final AtomicInteger VERSION =
            new AtomicInteger(1);
    private static final AtomicInteger REQUESTS =
            new AtomicInteger();
    private static final AtomicBoolean UNAVAILABLE =
            new AtomicBoolean(false);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8098), 0);
        server.createContext("/article", MustRevalidateLab::article);
        server.createContext("/control/", MustRevalidateLab::control);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8098");
    }

    private static void article(HttpExchange x)
            throws IOException {
        int count = REQUESTS.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Count", Integer.toString(count));

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            if (UNAVAILABLE.get()) {
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 503,
                        "{\"error\":\"origin_unavailable_demo\"}");
                System.out.println("503 /article request#" + count);
                return;
            }

            String preferred = x.getRequestHeaders()
                    .getFirst("Accept-Language");
            boolean vi = preferred != null
                    && preferred.toLowerCase(Locale.ROOT)
                            .startsWith("vi");
            String language = vi ? "vi" : "en";
            int version = VERSION.get();
            String etag = "\"article-" + language +
                    "-v" + version + "\"";

            x.getResponseHeaders().set(
                    "Cache-Control",
                    "public, max-age=5, must-revalidate");
            x.getResponseHeaders().set(
                    "Vary", "Accept-Language");
            x.getResponseHeaders().set(
                    "Content-Language", language);
            x.getResponseHeaders().set("ETag", etag);

            String condition = x.getRequestHeaders()
                    .getFirst("If-None-Match");
            if (etag.equals(condition)) {
                x.sendResponseHeaders(304, -1);
                System.out.println("304 /article " + etag);
                return;
            }

            String json = "{\"language\":\"" + language +
                    "\",\"version\":" + version +
                    ",\"message\":\"demo\"}";
            sendJson(x, 200, json);
            System.out.println("200 /article " + etag);
        } finally {
            x.close();
        }
    }

    private static void control(HttpExchange x)
            throws IOException {
        try {
            x.getResponseHeaders().set(
                    "Cache-Control", "no-store");

            if (!"POST".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "POST");
                sendJson(x, 405, "{\"error\":\"post_only\"}");
                return;
            }

            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/control/version-up":
                    int v = VERSION.incrementAndGet();
                    sendJson(x, 200,
                            "{\"new_version\":" + v + "}");
                    break;
                case "/control/offline-on":
                    UNAVAILABLE.set(true);
                    sendJson(x, 200,
                            "{\"origin_available\":false}");
                    break;
                case "/control/offline-off":
                    UNAVAILABLE.set(false);
                    sendJson(x, 200,
                            "{\"origin_available\":true}");
                    break;
                default:
                    sendJson(x, 404,
                            "{\"error\":\"unknown_control\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

### 13.2. Compile and start

Create `MustRevalidateLab.java` in a **dedicated practice directory**:

```bash
javac MustRevalidateLab.java
java MustRevalidateLab
```

The JDK needs `jdk.httpserver`; in strict modular setups add `--add-modules jdk.httpserver` when compiling/running. If port 8098 is in use, update the source and test URLs. Run in terminal; stop with `Ctrl+C`.

### 13.3. Lab limitations to understand

1. No persistent storage or HTTP cache lookup; every direct curl to the lab is a **new origin request**.
2. `X-Lab-Origin-Count` only counts origin GETs; cached responses in a real proxy can replay the old count value.
3. `Accept-Language` checks only the `vi` prefix, **without full parsing of q-values/regional locales**. Never use this parser in production.
4. `If-None-Match` matches **one exact ETag string**; no support for lists, `*`, weak comparison, or full conditional precedence.
5. The ETag distinguishes **version and language** per the demo model; when body changes, ETag changes.
6. When UNAVAILABLE, origin returns **`503`**, not simulating network timeouts; `503` is still **unsuccessful validation**.
7. Control operations use **POST** instead of GET to avoid treating unsafe mutations as safe/cacheable.
8. Control endpoints **lack production authentication**: bind loopback only and never expose to the Internet.
9. No TLS, CSRF defense, rate limiting, production error handling, concurrency caps, or authentication exist in the lab.
10. `304` is sent with no content; the code does not merge metadata into a stored entry because the server is not an HTTP cache.
11. `Content-Length` is computed from UTF-8 byte count, not character count.
12. `Date` may be generated by the server/framework; the lab origin does not emit `Age` because it **is not a caching intermediary**.

## 14. Hands-on on the Java lab: testing 200, 304, v2, and outage

Assume `MustRevalidateLab` is running at `127.0.0.1:8098`. State changes affect **only the lab's in-RAM state**, never production systems.

### 14.1. First time: fresh `200` response

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8098/article
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8098/article"
```

Expected:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=5, must-revalidate
Vary: Accept-Language
Content-Language: vi
ETag: "article-vi-v1"
Content-Type: application/json; charset=utf-8

{"language":"vi","version":1,"message":"demo"}
```

Other headers, casing, or ordering may vary per Java HttpServer. This is the **response policy from the origin**, not proof a cache stored anything yet.

### 14.2. Conditional GET with matching ETag

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v1"' \
  http://127.0.0.1:8098/article
```

Expect status `304 Not Modified`, still carrying ETag/policy, **with no JSON body**. Curl sends the ETag per your flag rather than pulling it from a persistent response cache.

### 14.3. Changing selected representation

```bash
curl -i -H 'Accept-Language: en' \
  -H 'If-None-Match: "article-vi-v1"' \
  http://127.0.0.1:8098/article
```

The server selects en, ETag `"article-en-v1"`, so it returns `200` with the en body. `Vary: Accept-Language` requires caches to keep response variants distinct.

### 14.4. Bump version to test a new `200` response

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/version-up

curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v1"' \
  http://127.0.0.1:8098/article
```

Origin bumped to v2. The conditional GET with ETag v1 **mismatches**, so it gets `200` with the v2 body and ETag `"article-vi-v2"`. A stale cache must accept the new representation rather than treating v1 as validated.

### 14.5. Enable simulated origin `503` error

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-on

curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v2"' \
  http://127.0.0.1:8098/article
```

Origin returns `503 Service Unavailable`, `Cache-Control: no-store`. **`503` is not successful validation**. If a caching proxy in front of the origin holds stale v2 with `must-revalidate`, it **must not serve stale v2 as a `200` response**. The proxy can forward `503` or generate a suitable error for the condition; unreachable/timeout cases typically yield `504`.

### 14.6. Restore and confirm `304`

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-off

curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v2"' \
  http://127.0.0.1:8098/article
```

Origin is back up and v2 is unchanged, so `304` returns. In a caching proxy holding the matching stored body, successful validation permits updating metadata and reusing per rules.

### 14.7. Windows PowerShell equivalents

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8098/article"
curl.exe -i -H "Accept-Language: vi" -H 'If-None-Match: "article-vi-v1"' "http://127.0.0.1:8098/article"
curl.exe -i -X POST "http://127.0.0.1:8098/control/version-up"
curl.exe -i -X POST "http://127.0.0.1:8098/control/offline-on"
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8098/article"
curl.exe -i -X POST "http://127.0.0.1:8098/control/offline-off"
```

PowerShell uses `curl.exe` instead of `curl` when `curl` is an alias. Control URLs are local demo only; **never copy them into production**.

### 14.8. To verify against an actual cache

If you have an authorized staging test caching proxy in front of the lab:

1. Verify the proxy obeys origin `Cache-Control` and lacks a “serve stale always” rule violating `must-revalidate`.
2. Send first GET, observe MISS/origin forward.
3. Send GET while fresh (~5 seconds), observe fresh HIT in proxy telemetry.
4. Wait until stale and GET again; observe revalidation with ETag.
5. Bump version at origin and revalidate; expect new `200`.
6. While proxy holds a **stale stored body**, trigger outage; send GET and confirm **no stale `200`**.
7. Send request `max-stale=600`; confirm it does not override `must-revalidate`.
8. Check `Age` across multiple cache tiers; confirm no age reset.
9. Confirm error responses are not stored against policy.
10. Cross-check origin logs and proxy `Cache-Status`/vendor diagnostics.

**Direct curl always hits the lab origin**, so it cannot prove browser/CDN compliance with `must-revalidate` solely from a 200/304/503 sequence.

### 14.9. Distinguishing lab observations

| Observation | Proves | Does not prove |
| --- | --- | --- |
| `200` with `must-revalidate` | Origin emits policy | CDN stored it |
| Second curl returns `304` | Demo ETag parser confirmed unchanged | Curl holds a stored response body |
| New `200` after version-up | Validator updates when body changes | All caches are invalidated |
| `503` during outage | Origin simulated failure | Cache failed closed |
| Origin counter increases | Java handler received request | MISS counts at every cache tier |
| Low GET latency | Local origin responded fast | Fresh HTTP response cache HIT |

## 15. Java HttpClient: when validation fails, never pretend stale succeeded

JDK `java.net.http.HttpClient` can reuse network connections, yet **does not automatically create a full persistent HTTP response cache** when calling `send`. This example holds a body and ETag in Java variables, executes a conditional GET, and reuses the old body only on `304`.

### 15.1. Create `ManualMustRevalidateClient.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualMustRevalidateClient {
    private static final URI ARTICLE = URI.create(
            "http://127.0.0.1:8098/article");

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> initial = client.send(
                request(null), HttpResponse.BodyHandlers.ofString());

        if (initial.statusCode() != 200) {
            throw new IllegalStateException(
                    "Initial fetch must be 200, got " +
                    initial.statusCode());
        }

        String storedBody = initial.body();
        String storedEtag = initial.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("Initial: " + storedBody);
        System.out.println("ETag: " + storedEtag);
        System.out.println("Policy: " +
                initial.headers()
                       .firstValue("Cache-Control").orElse("(none)"));

        // Simulates client having a reason to validate.
        // Does not compute current_age like a production HTTP cache.
        HttpResponse<String> validation = client.send(
                request(storedEtag),
                HttpResponse.BodyHandlers.ofString());

        if (validation.statusCode() == 304) {
            System.out.println("Validated unchanged body:");
            System.out.println(storedBody);
        } else if (validation.statusCode() == 200) {
            storedBody = validation.body();
            storedEtag = validation.headers()
                    .firstValue("ETag").orElse("(none)");
            System.out.println("New body:");
            System.out.println(storedBody);
        } else {
            System.out.println("Validation unsuccessful: " +
                    validation.statusCode());
            System.out.println(
                    "Do not serve old body as fresh or validated");
        }
    }

    private static HttpRequest request(String etag) {
        HttpRequest.Builder builder =
                HttpRequest.newBuilder(ARTICLE)
                        .timeout(Duration.ofSeconds(5))
                        .header("Accept-Language", "vi")
                        .GET();

        if (etag != null) {
            builder.header("If-None-Match", etag);
        }
        return builder.build();
    }
}
```

Run after the Java origin lab is active:

```bash
javac ManualMustRevalidateClient.java
java ManualMustRevalidateClient
```

When origin is healthy and version unchanged, the second response is `304`, and the program prints `storedBody` again. This is an **application-held variable**, not an implemented HTTP cache.

### 15.2. Simulating revalidation failure with origin `503`

To exercise the failure branch inside one run, trigger the origin outage **between** the initial fetch and validation. For instance, in your practice directory, add a user-input pause in the Java client before `client.send(request(storedEtag), ...)`; in another terminal run:

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-on
```

Then resume the Java client so it receives `503`. The `else` branch **does not print the old body as a successful response**. Finally return the lab to normal:

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-off
```

Without adding a pause, the program usually finishes both GETs too fast for you to toggle outage in between. Never claim the default code automatically demonstrates the `503` branch.

### 15.3. Not a production HTTP cache yet

The client **does not** implement:

- Store eligibility by method/status and request/response `Cache-Control`.
- Primary key method + target URI, secondary `Vary`/selected representation.
- Private/shared cache partitions, `Authorization`, tenant isolation.
- `Date`/`Age` and corrected age/timing logic.
- Full `max-age`/`s-maxage`/`Expires`/heuristic freshness lifetimes.
- Full `must-revalidate`/`proxy-revalidate`/`no-cache`/stale extensions.
- `304` response metadata merging per HTTP rules.
- Weak/strong ETags, lists, `If-Range`, and partial responses `206`.
- Concurrent requests, request collapsing, eviction, persistence, limits.
- Full origin `503`/`504`, disconnects, redirects, retry/cancel/error handling.

The example illustrates a single rule: **once validation is required, never turn failure into reusing the old body**. When production caching is needed, prefer a standards-tested implementation with careful data/permission configuration.

### 15.4. Two fast requests do not mean a body cache

The same `HttpClient` can reuse HTTP/1.1 or HTTP/2 connections to reduce network overhead, yet each `client.send(...)` still dispatches a request. Never confuse **connection reuse**, **application-held body**, **private HTTP response cache**, and **shared CDN cache**.

## 16. Case studies: `must-revalidate` in real systems

### 16.1. Origin timeout while response is stale

CDN holds `public, max-age=60, must-revalidate`; current age is 95 seconds and origin is unreachable.

**Analysis:** The stale body must not be served as `200` without successful validation. The cache must return an appropriate error, commonly `504` when unreachable/timed out.

### 16.2. Origin down yet cached response is still fresh

Entry has current age 30 seconds, `max-age=60, must-revalidate`; request imposes no other validation constraint.

**Analysis:** Can fresh HIT if matching/eligibility hold. `must-revalidate` triggers its restriction only when **stale**; it does not force network requests on every GET.

### 16.3. Client sends `max-stale=600`

Response is 20 seconds stale and carries `must-revalidate`.

**Analysis:** Request `max-stale` does not override the prohibition. The cache still must pass successful validation before reuse.

### 16.4. Using `must-revalidate` instead of `no-cache`

Team wants every request to check the latest catalog, yet emits `max-age=600, must-revalidate`.

**Analysis:** During the 600 fresh seconds, caches can reuse without validating. To require validation before **every reuse**, `no-cache` is needed.

### 16.5. Using `max-age=0` instead of `must-revalidate`

Team wants to forbid all stale reuse yet emits only `max-age=0`.

**Analysis:** Zero freshness lifetime does not automatically impose all of `must-revalidate`'s restrictions. Pick directives matching the desired semantics.

### 16.6. Origin changes data yet keeps ETag

Cache sends ETag v5; origin already generated v6 yet returns `304`.

**Analysis:** A validator bug can keep the cache serving the wrong body even though revalidation occurred. Add tests for origin ETag/versioning.

### 16.7. CDN “serve stale on any 5xx”

Proxy holds a stale `must-revalidate` entry and a vendor override tries returning stale `200` after origin `503`.

**Analysis:** Violates the constraint if the prohibition applies. Change policy consistently or disable the override rather than assuming this stale fallback is valid by default.

### 16.8. Origin `304`, browser `200`

CDN revalidates a stale entry, receives `304`, and returns a `200` body to a browser lacking a copy.

**Analysis:** Valid because they are two separate HTTP exchanges; `304` carries no content, and the cache uses its matching stored body.

### 16.9. Browser stale while CDN remains fresh

Response `max-age=30, s-maxage=300, must-revalidate` with `Age: 90`.

**Analysis:** Browser is stale against 30s; CDN can still be fresh against 300s. Browser's conditional request can be resolved by the CDN per HTTP rules without hitting the final origin.

### 16.10. User profile public-cached with `must-revalidate`

Origin emits `public, max-age=60, must-revalidate` on `/me` for bearer tokens.

**Analysis:** `must-revalidate` neither blocks storage nor enforces authorization. `private`/`no-store` and proper identity scoping are needed; cache leaks can still happen right while the entry is fresh.

### 16.11. Cached `404` hides newly created file

A `404` was stored and remains fresh, even though the resource now exists at origin.

**Analysis:** `must-revalidate` does not require validation **inside the freshness window**. Use TTL, invalidation, or `no-cache` per workflow.

### 16.12. Cached `308` redirect turns stale

CDN holds `308 Location: /old-target` with `must-revalidate`, and origin is unreachable.

**Analysis:** Must not serve the stale redirect without validation. Redirect responses follow caching semantics too; never assume the old `Location` stays valid forever.

### 16.13. Mixing `stale-if-error` with `must-revalidate`

Response emits `max-age=60, must-revalidate, stale-if-error=300`.

**Analysis:** Never assume stale extensions override an explicit prohibition. Use a consistent policy and check implementation/semantics instead of hoping two opposing goals both win.

### 16.14. Browser offline snapshot

Browser holds a stale stored body yet cannot validate.

**Analysis:** Must not perform HTTP reuse against `must-revalidate`. A dedicated offline app mode can display old copies labeled with source/age, yet must manage data/security independently.

### 16.15. Cache key drops `page` query

CDN uses `/catalog?page=1` entry to answer `?page=2` and validates with the wrong ETag.

**Analysis:** Before evaluating freshness, method + target URI + `Vary` must match. Validation never makes a response for the wrong resource valid.

### 16.16. Vietnamese and English mixed up

Origin has `Vary: Accept-Language`, proxy selects vi body for en request.

**Analysis:** Wrong variant matching; fix `Vary`/custom key, purge, and verify per-representation ETags.

### 16.17. CDN shield still fresh while edge is stale

Edge sends conditional request to shield. Shield holds the matching stored representation, still fresh.

**Analysis:** Final origin does not necessarily receive a request. Inspect each hop rather than claiming every validation hits the database.

### 16.18. Cache keeps stale body on SSD

Team spots a stale response still on disk and thinks it violates `must-revalidate`.

**Analysis:** The directive does not forbid keeping a stale entry for validation; it forbids **reuse prior to successful validation**. Storage retention differs from freshness.

### 16.19. `only-if-cached` hits a stale entry

Client forbids cache from forwarding upstream while the cached entry is stale with `must-revalidate`.

**Analysis:** Cannot serve forbidden stale. The cache must error, commonly `504` when unable to satisfy via valid cache.

### 16.20. Redis stale despite fresh HTTP `Date`

Origin creates a fresh `200` from un-invalidated Redis; `Date` is current, `must-revalidate` is satisfied.

**Analysis:** The directive does not control data freshness in Redis, DB replicas, or app caches. Consistency must be solved at the business tier.

### 16.21. `304` for gzip variant used for identity bytes

Cache fails to match `Vary: Accept-Encoding`, mishandling ETag/strong validators across coded representations.

**Analysis:** Validating the wrong representation can corrupt bodies. Apply caching/ETag/content-coding/Range semantics properly.

### 16.22. `504` lingers after origin recovers

A proxy/vendor application cache accidentally caches the error status, keeping users seeing errors.

**Analysis:** Check HTTP error caching policy, CDN defaults, browser local caches, and actual origin health. Never assume every `504` should be cached long like public content.

### 16.23. Hot key TTL expiry causes stampede

Thousands of concurrent requests force validation when `must-revalidate` turns stale.

**Analysis:** Use request collapsing, origin shields, efficient validators, and capacity planning while still respecting “validate before reuse.”

### 16.24. Fast HTTP/3 despite no cache HIT

Client uses QUIC to edge; stale entry validates upstream and returns quickly.

**Analysis:** HTTP version/connection reuse and response cache reuse differ. Rely on cache telemetry and origin correlation rather than inferring from low TTFB.

## 17. Self-check questions and answers

### Q1. Does `must-revalidate` forbid an HTTP cache from storing the body?

**No.** The cache may store if eligible; the directive forbids **reusing a stale response before successful validation**.

### Q2. Must a fresh response with `must-revalidate` ask origin on every GET?

**No.** It can fresh HIT if URI/`Vary` match and no other request/response directive forces validation.

### Q3. When does `must-revalidate` actually bind?

When the selected stored response becomes **stale** under the cache's applicable freshness policy and reuse is attempted.

### Q4. Stale entry still has body on disk, origin is down: may cache return `200` with old body?

**No**, if `must-revalidate` is in effect and successful validation has not occurred.

### Q5. When origin is unreachable, is the cache always forced to use exact status `504`?

**Not strictly.** It must return an appropriate error instead of the forbidden stale body; `504` is usually appropriate when a cache cannot reach upstream, unless another status fits better.

### Q6. Does origin returning `503` count as successful validation?

**No.** `503` is an error, not confirmation that the stored representation is unchanged.

### Q7. Does `304 Not Modified` carry a new JSON body?

**No.** Cache uses its matching stored body and updates metadata per validation rules.

### Q8. Origin returns `304` while browser receives `200`: is that an error?

**No.** CDN can validate upstream and return stored body `200` downstream; those are two separate exchanges.

### Q9. How does `must-revalidate` differ from `no-cache`?

`must-revalidate` mandates successful validation **once stale**; `no-cache` mandates validation **before every reuse**, even while fresh.

### Q10. How does `must-revalidate` differ from `no-store`?

`no-store` prevents HTTP caches from **storing** the response; `must-revalidate` allows storage yet restricts **stale reuse**.

### Q11. Does `max-age=0` mean the exact same thing as `must-revalidate`?

**No.** `max-age=0` sets freshness lifetime to 0; it does not automatically carry all `must-revalidate` restrictions.

### Q12. Which cache tier does `proxy-revalidate` apply to?

It binds stale reuse at **shared caches**. `must-revalidate` binds both private and shared caches where applicable.

### Q13. Is `s-maxage=N` just a longer TTL for CDNs?

**Not just TTL.** It sets shared freshness lifetime and carries stale revalidation restrictions like `proxy-revalidate` in shared caches.

### Q14. Browser receives `Age: 90` with `max-age=60, s-maxage=300`: is it fresh?

**No** under the 60s private freshness lifetime, even though the shared CDN may still be fresh under `s-maxage=300`.

### Q15. Does a downstream cache reset `Age` to 0 upon receiving a response from an upstream CDN?

**No.** Response age accumulates across hops and resident time; TTL does not restart from scratch.

### Q16. Does request `max-stale=600` override response `must-revalidate`?

**No.** Client stale tolerance cannot overcome an explicit origin prohibition.

### Q17. Does request `no-cache` force validation when a `must-revalidate` response is still fresh?

**Yes.** The request directive imposes its own constraint for this request.

### Q18. Can request `only-if-cached` meeting a stale `must-revalidate` entry serve the old body?

**No** without validation. The cache cannot forward upstream per the request, so it must fail appropriately, usually with an error.

### Q19. Should `stale-if-error` be assumed to override `must-revalidate` by default?

**No.** Never design or interpret contradictory directives that way. For fail-open, use a consistent policy and verify semantics.

### Q20. Does `stale-while-revalidate=30` turn `max-age=60` into a 90-second fresh lifetime?

**No.** After 60 seconds the response is stale; the extension only allows bounded stale serving when permitted.

### Q21. With `Vary: Accept-Language`, can a cache revalidate vi and return en?

**No.** It must match the exact selected representation per `Vary` and validator.

### Q22. Does HTTP/3 change the meaning of `must-revalidate`?

**No.** HTTP caching semantics stay identical across HTTP/1.1, HTTP/2, and HTTP/3.

### Q23. Does having an ETag on a response guarantee the cache holds a stored body?

**No.** ETag is only a validator; the cache might not have stored it or may have evicted it, and `no-store` can forbid storage.

### Q24. Origin returns a fresh `200` yet the body came from stale Redis—can `must-revalidate` fix that?

**No.** The directive governs HTTP response reuse, not making application/Redis caches or DBs consistent.

### Q25. Why can revalidation during origin errors cause a p99 spike?

Hot entries turn stale together, forcing many requests upstream and risking stampedes/timeouts. Request collapsing, shields, validators, and capacity planning are needed.

### Q26. Does `must-revalidate` protect user data if the response is `public` and CDN key is wrong?

**No.** Revalidation does not perform authorization or isolate identities. Personalized data requires proper scope/policy/authorization.

## 18. Operations and design checklist

### 18.1. Before emitting `must-revalidate`

1. **Business need:** Once freshness expires, must data strictly be reconfirmed before use?
2. **Outage behavior:** Does the product accept users seeing `503`/`504` if origin is unreachable?
3. **TTL:** Do `max-age`/`s-maxage` match staleness tolerance and latency targets?
4. **Cache tier:** Which browser/private, CDN/shared, or caching proxy enforces the policy?
5. **Authorization:** Are tokens/cookies/tenant data present? Is the response genuinely share-safe?
6. **Storage:** Do `no-store`/`private`/method/status block storage at the intended tier?
7. **Key:** Are method, target URI, host/query, and `Vary` accurate?
8. **Validators:** Do ETag/Last-Modified update accurately per representation and content coding?
9. **304 handling:** Does the cache merge metadata into the exact stored response?
10. **Origin failure:** How are `503`, timeouts, unreachable upstream, retries, and circuit breakers handled?
11. **Stale extensions:** Are there conflicting configs trying to override explicit prohibitions?
12. **Operational load:** Are request collapsing, origin shields, and validation capacity ready for hot keys?
13. **Monitoring:** Are fresh HITs, revalidations, `304`, stale served, errors, and upstream bytes logged?
14. **Rollout:** Tested in staging across statuses/methods/languages/tenants?
15. **Rollback:** If the policy spikes errors, can you change the contract safely rather than disabling checks blindly?

### 18.2. When seeing a cache return the wrong stale body

1. Verify the response from that **specific cache tier** carries `must-revalidate` or `s-maxage`/`proxy-revalidate`.
2. Compute **`current_age`**, not merely how long the file sat at the edge.
3. Record request method, URI, query, `Vary`, and Authorization context.
4. Check request `Cache-Control: max-stale`/`no-cache`.
5. Verify whether validation actually succeeded (`304` matching or new response).
6. Check `Cache-Status`/vendor logs for stale-on-error overrides.
7. Verify consistent shield/edge policy without resetting `Age`.
8. If a user/tenant leak occurred, **bypass/purge and investigate blast radius immediately**.
9. Never log raw PII/tokens just to prove a key collision.
10. Add regression tests for the stale/outage path after fixing.

### 18.3. When `must-revalidate` causes too many errors

1. Has the response turned stale or are users hitting request `no-cache` forcing validation?
2. Is origin returning `503`/timing out, or is the validator service failing?
3. Can the CDN collapse requests instead of sending thousands of upstream GETs?
4. Is there a lightweight ETag so origin returns `304` cheaply?
5. Can traffic shift to another healthy origin keeping the same representation contract?
6. Are browser, CDN edge, and shield TTLs working properly at each tier?
7. Does this data class truly require fail-closed behavior when stale?
8. If stale-on-error is acceptable, do you have approval/business contract and a new consistent policy?
9. Before altering `must-revalidate`, did you account for responses **already stored with old metadata**?
10. After rollout, did errors/p95/p99/bytes/offload improve without stale mismatches or data leaks?

### 18.4. Minimum staging test matrix

| Scenario | Expected with `max-age=60, must-revalidate` |
| --- | --- |
| Entry fresh, matching URI/Vary | May serve immediately |
| Entry fresh, request `no-cache` | Must validate before reuse |
| Entry stale, origin returns matching `304` | Update metadata, reuse stored body |
| Entry stale, origin returns new `200` | Use new representation, re-evaluate store |
| Entry stale, origin returns `503` | Must not serve forbidden stale body |
| Entry stale, upstream timeout | Must not serve forbidden stale body; appropriate error |
| Entry stale, request `max-stale=3600` | Still must pass successful validation |
| Entry stale, request `only-if-cached` | Must not reuse against policy; may error |
| Same URI, different `Accept-Language` | Only matching selected variant |
| Same path, different `page` query | Never merge wrong target URI |
| Private user A/B | No cross-user cache reuse |
| CDN shield fresh, edge stale | Edge can validate via upstream tier per rules |
| Stored body absent | MISS/fetch, no body to revalidate |
| Response `no-store` | Must not create stored entry |
| Origin emits `304` for wrong ETag | Test must catch validator bug |

### 18.5. Short policy selection table

| Goal | Direction to consider |
| --- | --- |
| Fresh HIT for a period, **never stale when unconfirmable** | `max-age=N, must-revalidate` |
| Store body yet validate before every reuse | `no-cache` + validator |
| Keep out of HTTP caches | `no-store` |
| Only private browser may store | `private`, combined with needed freshness/validation |
| Shared cache gets separate freshness and stale constraint | `s-maxage=N` |
| Shared cache forbids stale while private follows own rules | `proxy-revalidate` |
| Public data tolerable briefly stale during refresh | `stale-while-revalidate` when no prohibition conflicts and cache supports |
| Public data tolerable stale during origin errors | `stale-if-error` when appropriate, no conflicting restrictions |
| Sensitive account/permission/financial data | `private`/`no-store` and dedicated authorization/security contract |

## 19. Summary: once stale, it must be reconfirmed

**`Cache-Control: must-revalidate` does not forbid an HTTP cache from storing a response.** A cache can store body, headers, and validators; while fresh and matching request/representation, it can serve fresh HITs. Yet **the moment the entry becomes stale, the cache must not reuse the old response for another request without successful validation**.

If origin returns a valid `304`, the cache keeps the body and updates metadata. If origin returns a new `200` representation, the cache processes the new content. If origin returns `503`, times out, or is unreachable, **never turn a forbidden stale body into a successful response**; an appropriate HTTP error—commonly `504` when upstream cannot be reached—signals that validation could not complete.

Key principles:

- **Freshness** is computed from current age and freshness lifetime without resetting `Age` at every hop.
- **`no-cache`** forces validation before every reuse; **`must-revalidate`** binds only when stale; **`no-store`** forbids HTTP storage.
- **`max-age=0`** is not automatically `must-revalidate`; **`proxy-revalidate`** restricts shared caches; **`s-maxage`** carries shared TTL and stale revalidation semantics.
- **Request `max-stale` does not override `must-revalidate`**; stale extensions must not be assumed to bypass explicit prohibitions.
- **ETag/`304`** help only when the cache already holds the matching stored representation; `304` carries no response content.
- **`Vary`, URI, and authorization** must hold before evaluating reuse; revalidation does not replace access control.
- **HTTP/1.1, HTTP/2, and HTTP/3** preserve stale/revalidation semantics across differing transports.
- **Origin uptime, request collapsing, and validation performance** are operational concerns that must align with policy.
- **Availability and correctness carry a clear trade-off**: if a product needs stale fallback, pick a consistent policy for genuinely stale-tolerant data instead of ignoring `must-revalidate`.

When you see an aged cached response, ask: **“At which cache tier is it stale?”, “Does any directive forbid reuse before validation?”, and “Has successful validation occurred for the right representation?”**. Answering all three helps you handle HTTP caching when the origin is slow or down while keeping request–response semantics and data boundaries intact.
