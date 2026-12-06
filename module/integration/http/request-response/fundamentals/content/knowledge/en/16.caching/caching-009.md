# Date, Age, and Expires in Freshness Calculation

A browser receives a response from a CDN at 09:01:30. Among its headers are:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Expires: Sun, 29 Nov 2026 09:02:00 GMT
Content-Type: application/json

{"catalogVersion":12}
```

Is this response **fresh or stale**? Looking at `Expires`, the deadline is 09:02:00 GMT; looking solely at when the browser just received it, someone might assume two full minutes remain. However, **`Age: 90` means the response already has an estimated age of around 90 seconds**, rather than just having been generated at the CDN. When the freshness lifetime is 120 seconds, at receipt time there may be only **around 30 seconds of freshness** left.

In another response:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Expires: Sun, 29 Nov 2026 09:02:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
```

The browser/private cache uses `max-age=60`, so the response is **already stale under the private policy**, whereas the CDN/shared cache can remain **fresh** under `s-maxage=300`. Same body, yet two cache tiers apply different freshness policies. **`Date`, `Age`, and `Expires` must be read in the context of `Cache-Control`, request directives, and HTTP age calculation**, never interpreting any single header in isolation.

This lesson belongs to the **Caching** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The module covers the full HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections; practicing reading messages, analyzing caches, redirects, content negotiation, and transport errors so client and server communicate with accurate semantics. The direct topic here is **"Date, Age, and Expires in Freshness Calculation"**.

## 1. Learning Objectives and Terminology Map

After this lesson, you will be able to:

1. Explain the exact role of **`Date`, `Age`, and `Expires`** in an HTTP response.
2. Distinguish **current age**, **freshness lifetime**, and **remaining freshness**.
3. Calculate `current_age` from `Date`, `Age`, request/response timestamps, and time resident in the cache.
4. Determine `freshness_lifetime` following the precedence order of `s-maxage`, `max-age`, `Expires`, and heuristic freshness.
5. Understand how skewed origin/cache clocks, chained proxies/CDNs, and missing/invalid HTTP-dates affect the calculation.
6. Read directives accurately: `no-cache`, `no-store`, `must-revalidate`, `private`, `max-stale`, `min-fresh`, and request `max-age`.
7. Analyze scenarios involving `ETag`/`304`, redirects, `404`, content negotiation, browser/private caches, and CDN/shared caches.
8. Use `curl`, Browser DevTools, and Java `HttpServer`/`HttpClient` to inspect headers, validators, and freshness calculations without mistaking them for HTTP cache hits.
9. Design, measure, and debug caching issues in real systems without compromising security or business consistency.

### 1.1. Three Headers, Three Questions

| Header | Direction | Primary Meaning | What Must **Not** Be Inferred |
| --- | --- | --- | --- |
| `Date` | Response | Time when the HTTP message was originated per the source clock, formatted as an HTTP-date | That DB data was updated at that exact time or that the body is always fresh |
| `Age` | Response | Estimated age of the response in **seconds** when delivered from a cache; accumulates across hops | Network latency/TTFB in milliseconds or a guaranteed HIT |
| `Expires` | Response | Absolute point in time after which the response is considered stale, **when applicable** per caching precedence rules | That an absolute date always overrides `Cache-Control: max-age` |
| `Cache-Control: max-age=N` | Response | Sets a freshness lifetime of N seconds for applicable caches | That the file will stay on disk for N seconds |
| `Cache-Control: s-maxage=N` | Response | Separate freshness lifetime for **shared caches** | TTL for browser/private caches |
| `ETag` | Response | Validator of the selected representation for conditional requests | Freshness lifetime or permission to store |
| `Cache-Control: no-cache` | Response | May be stored, **must be revalidated before reuse** | Storage prohibition like `no-store` |
| `Cache-Control: no-store` | Response | Prevents HTTP caches from storing the response | Absence of logs/application memory or proof of authorization |

**Three independent checks** before returning a cached response: *is storage allowed?*, *does the stored representation match the request?*, *is reuse allowed at the current age?* `Date`/`Age`/`Expires` participate mainly in the third check; they **do not replace** storage eligibility or access control.

### 1.2. Freshness Differs from Disk Retention Time

```mermaid
flowchart TD
    A["Origin generates response + Date/Expires/Cache-Control"] --> B{"Is HTTP cache allowed to store?"}
    B -- "No" --> X["No stored response available for reuse"]
    B -- "Yes" --> C["Retain body + status + headers + timestamps"]
    C --> R["New matching request"]
    R --> D["Compute freshness_lifetime"]
    D --> E["Compute current_age"]
    E --> F{"current_age < freshness_lifetime?"}
    F -- "Yes" --> G{"Other validation required?"}
    G -- "No" --> H["May reuse fresh response"]
    G -- "Yes" --> V["Validate"]
    F -- "No" --> S["Entry is stale"]
    S --> T{"Is stale reuse permitted?"}
    T -- "Yes" --> U["May serve stale under conditions"]
    T -- "No" --> V
    V --> N["New 304/200 or upstream error"]
```

An entry can **still sit on disk while stale**, and a fresh entry can be evicted due to quota limits. **`Expires` is a freshness deadline**, not a timer that automatically deletes every copy at that exact second.

## 2. The `Date` Header: Timestamp of the HTTP Message

### 2.1. Standard Syntax

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
```

`Date` carries an **HTTP-date** value, usually in IMF-fixdate form (`day-name, DD Mon YYYY HH:MM:SS GMT`). When generating a response, the origin has specific obligations and exceptions under HTTP semantics; some servers/intermediaries may add or handle a missing `Date` according to applicable rules.

In practical interpretation:

- `Date` is when the source generated the response/message, not when the browser received the body.
- `Date` is not the database row timestamp, object creation time, token expiration, or the moment the user clicked a button.
- `Date` should rely on a reasonably accurate, synchronized clock; clock skew distorts age/freshness estimates.
- An intermediary must not arbitrarily rewrite `Date` to make a response look younger when forwarding cached content.
- `Date` can be identical across multiple responses if the server emits them within the same second; it is not a unique request ID.

### 2.2. Why Does `Date` Matter for `Expires`?

Suppose:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

When no higher-priority `s-maxage`/`max-age` applies, the freshness lifetime from `Expires` is determined by the difference:

\[
\text{freshness\_lifetime}=\max(0,\ \text{Expires}-\text{Date})
\]

Here that is 120 seconds. **Do not subtract the client machine's local clock directly from `Expires` while ignoring `Date`/`Age`**, because server and cache clocks may differ, and the response may already have sat in a CDN earlier.

### 2.3. A Fresh `Date` Does Not Mean Fresh Body Content

An origin may generate a response at 09:00:00 GMT:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60
Content-Type: application/json

{"inventoryFromReplica":"old"}
```

The body can still come from Redis/application cache or a lagging database replica. A fresh `Date` only reflects a newly generated HTTP response—it **does not prove the business data is up to date**.

### 2.4. Clock Skew and Future `Date`

If the origin clock runs 5 minutes fast, `Date` may lie in the future relative to the receiving cache. HTTP age calculation uses `max(0, response_time - date_value)` to prevent a negative **`apparent_age`**. Yet merely clamping apparent age at 0 **does not make clock skew harmless**: `Expires`, inferred age, log correlation, and monitoring can still be affected.

Mitigations:

1. Synchronize clocks using proper time synchronization infrastructure.
2. Record request/response timestamps using clocks suited for measuring durations.
3. Monitor discrepancies between `Date` and proxy receive time.
4. Never reset `Age` when crossing a cache hop just to "fix" clock differences.
5. When response metadata looks anomalous, measure at each hop before selecting TTLs.

## 3. The `Age` Header: Accumulated Estimated Age of the Response

### 3.1. Syntax and Unit

```http
Age: 75
```

`Age` expresses a non-negative integer in **seconds**. It helps receivers estimate how long ago the response was generated/validated when coming from a cache. It is an **age duration**, not an HTTP-date and not latency measured in milliseconds.

For example, `Age: 75` means an estimated age of about 75 seconds—not that the browser waited 75 seconds to receive HTTP headers.

### 3.2. Why Must Caches Propagate Accumulated Age?

```mermaid
sequenceDiagram
    participant O as Origin
    participant S as CDN shield
    participant E as CDN edge
    participant B as Browser
    O-->>S: 200, Date 09:00, max-age=180
    Note over S: Held for 40 seconds
    S-->>E: Stored response + Age ≈ 40
    Note over E: Held for another 50 seconds
    E-->>B: Stored response + Age ≈ 90
    Note over B: Freshness does not reset upon receipt
```

If `max-age=180`, when the browser receives it with `Age≈90`, only about 90 seconds of freshness remain in the ideal case, **not a brand-new 180 seconds**.

### 3.3. Missing or Zero `Age` Does Not Prove a MISS

- Response **without `Age`**: may be an origin response, an intermediary that did not emit it, or other cases; **not enough evidence to assert no cache hop existed**.
- Response with **`Age: 0`**: a brand-new response or an age rounded down to whole seconds; it may still have passed through a cache.
- Response with **`Age: 120`**: an age observation; it may indicate an intermediary/cache handled metadata, yet **is not enough by itself to prove this specific request was a fresh HIT**.
- `Via`, `Cache-Status`, and vendor cache headers/logs can help identify hops, though each tool has different scope and reliability.

### 3.4. Why Can Age at the Browser Exceed `max-age` Even When the CDN Returns `200`?

Origin:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

The CDN uses `s-maxage=300`, so at 90 seconds old it can still be fresh and return the stored body. The browser receives `Age: 90` yet has only a 60-second private freshness lifetime → **stale immediately upon receipt**. This is not automatically a CDN bug: **two cache types apply two different lifetimes**.

### 3.5. Age Does Not Reset on a New Network Hop

If a proxy receives a cached response at age 150 seconds and forwards it immediately, it must not treat the response as 0 seconds old merely because the socket just read the headers. A downstream cache must calculate corrected age using the existing `Age`, `Date`, and relevant timestamps.

In a multi-CDN chain, **Age grows with time and hops**; when a cache validly revalidates via `304`, metadata can be updated according to the rules rather than arbitrarily wiping age unconditionally.

### 3.6. `Age` vs. `time_starttransfer`

`curl` might display:

```text
Age: 60
time_starttransfer: 0.024
```

`Age=60`: the response is about one minute old. `time_starttransfer=0.024`: elapsed time from request start to the first byte of the response is about 24 ms. **They measure two completely different axes.**

## 4. The `Expires` Header: Absolute Deadline, When Does It Apply?

### 4.1. `Expires` Is an HTTP-date, Not Seconds

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT
```

`Expires` specifies an **absolute timestamp** after which the response is considered stale, **when no higher-priority freshness directive applies**. In this example, the interval between `Expires` and `Date` is 300 seconds.

It is not:

- A timestamp that automatically deletes the file from browser disk.
- A TTL in seconds (unlike `max-age`).
- Permission to store regardless of method/status/authorization.
- A date capable of overriding `Cache-Control: no-store`.
- A guarantee that every device's clock is accurate or that every cache shares the same current age.

### 4.2. Computing Freshness Lifetime from `Expires`

When `Expires` is valid and not overridden by `s-maxage`/`max-age`, given a valid `Date`:

```text
Date:    Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT

freshness_lifetime = max(0, 09:05:00 - 09:00:00)
                   = 300 seconds
```

At a current age of 100 seconds, remaining freshness is roughly 200 seconds; at 300 seconds, the entry is stale.

**Never simply compute "`Expires` − current browser clock"** and treat it as authoritative in the presence of proxies/CDNs, clock skew, and `Age`. The comparison is between **response age and lifetime**, not the proximity of two potentially skewed clocks.

### 4.3. `Expires` in the Past or Equal to `Date`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 08:59:00 GMT
```

`Expires` before `Date` ⇒ effective freshness lifetime is 0. The response can be **stored while stale**, if storage eligibility permits. It does not mean `no-store`.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:00:00 GMT
```

Also a freshness lifetime of 0. As soon as the response arrives, current age is non-negative and therefore no longer fresh under `current_age < freshness_lifetime`.

### 4.4. Invalid `Expires`

For example:

```http
Expires: tomorrow at noon
```

This is **not a valid HTTP-date**. Per caching rules, caches must treat an invalid `Expires` as a timestamp in the past according to applicable requirements—**never guess "tomorrow at noon" to derive a TTL**. When `Expires` is present, do not fall back to heuristic freshness to treat an invalid value as making the response fresh.

Similarly, `Expires: 0` is a common legacy value used to force staleness, yet it is **not a valid HTTP-date**. In modern systems, prefer `Cache-Control: no-cache`/`no-store`/`max-age=0` depending on intent, rather than hoping every client interprets a non-date string the same way.

### 4.5. A Distant Future `Expires` Does Not Mean Infinite Retention

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Mon, 29 Nov 2027 09:00:00 GMT
```

A long freshness deadline can be useful for stable assets or versioned URLs; caches can still evict entries due to quota and policy. If the body at a URL changes while a browser holds a fresh entry, users may see old content until the freshness lifetime expires. For immutable assets, **changing the URL when bytes change** is an essential strategy.

HTTP guidelines recommend origins not set `Expires` absurdly far in the future; long-term operations typically use explicit `max-age` paired with appropriate URL versioning.

### 4.6. Does Missing `Expires` Mean "Do Not Cache"?

**No.** A response can be cacheable based on method/status and other directives; freshness can come from `max-age`/`s-maxage` or **heuristic freshness when permitted by HTTP**.

For example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: image/svg+xml

<svg xmlns="http://www.w3.org/2000/svg"></svg>
```

The response can have 120 seconds of freshness **without needing `Expires`**. On the other hand, a `200` lacking `Cache-Control`, `Expires`, and `Last-Modified` must not be assumed to be "fresh for 1 hour by default" across all caches.

### 4.7. Can `Expires` Apply to a Response Without a Body?

Some responses such as `301`/`308` redirects can carry caching semantics and freshness deadlines; browsers/CDNs can store the **redirect response**, not just JSON bodies. The cache then serves the still-fresh redirect so clients initiate a **new request to `Location`**.

`Expires` on a `404` can also keep a negative response fresh for a period; a newly created resource may be masked by a cached 404. Therefore, deadlines must be chosen **according to resource lifecycle**, not only for assets.

## 5. Precedence Order: `s-maxage`, `max-age`, `Expires`, Heuristic

### 5.1. Rules for Selecting Freshness Lifetime

For a storable response with valid metadata, a cache chooses freshness lifetime in priority order:

1. **Shared cache** with applicable response `s-maxage=N` ⇒ use N seconds.
2. Otherwise, if applicable response `max-age=N` is present ⇒ use N seconds.
3. Otherwise, if a valid `Expires` is present ⇒ use `Expires − Date` (clamped non-negative).
4. If no explicit freshness exists and HTTP permits heuristic caching for the response ⇒ compute **heuristic freshness**.
5. If no suitable basis exists ⇒ do not infer a positive fresh lifetime.

```mermaid
flowchart TD
    A["Is the response cacheable/storable?"] --> B{"Shared cache and applicable s-maxage?"}
    B -- "Yes" --> S["freshness_lifetime = s-maxage"]
    B -- "No" --> M{"Applicable response max-age?"}
    M -- "Yes" --> X["freshness_lifetime = max-age"]
    M -- "No" --> E{"Expires field present?"}
    E -- "Yes, valid" --> V["max(0, Expires - Date)"]
    E -- "Yes, invalid" --> Z["Expires treated as past / not fresh via Expires"]
    E -- "No" --> H{"Heuristic freshness permitted?"}
    H -- "Yes" --> T["Compute heuristic lifetime"]
    H -- "No" --> N["Do not assign a positive fresh lifetime"]
```

**This precedence handles lifetime, not everything.** A `no-cache` response still requires successful validation before reuse even when young; `no-store` still forbids storage; `private` restricts shared storage; request `Cache-Control` can add further constraints.

### 5.2. Example with All Three Headers Present

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 11:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=600
Age: 90
```

| Cache Tier | Applicable Lifetime | Assumed Current Age | Fresh? | Reason |
| --- | ---: | ---: | --- | --- |
| Browser/private | 60 s | ~90 s | **Stale** | `max-age` overrides `Expires` |
| CDN/shared | 600 s | ~90 s | **Fresh** | `s-maxage` overrides both `max-age` and `Expires` |

Common mistake: reading `Expires=11:00` and declaring the response fresh for 2 hours **at both cache tiers**, when `Cache-Control` specifies tighter lifetimes.

### 5.3. `Expires` When `max-age` Is Present

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: max-age=30
```

The response freshness lifetime from `max-age` is 30 seconds, **not** 3,600 seconds. `Expires` is still transmitted metadata, yet does not take precedence when computing lifetime here.

### 5.4. `s-maxage` When `Authorization` Is Present

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300

{"user":"A"}
```

This is a **security warning**, not a recommended configuration. In HTTP caching, `s-maxage` and `public` interact with shared-caching conditions for responses to requests carrying `Authorization`. If the body actually depends on user/tenant, faulty cache keys or authorization can serve A's data to B.

**Never add `s-maxage` to "rescue the hit ratio" for a personalized API.** For private data, consider `private` or `no-store` plus proper access control; prioritize security over long lifetimes.

### 5.5. `private` Is Not a TTL

```http
Cache-Control: private, max-age=60
```

Browsers can apply a 60-second lifetime, while shared caches must not store full private responses. `private` governs **which cache types may store**, without granting a freshness lifetime by itself. If only `private` is present without `max-age`/`Expires`, caches evaluate other conditions rather than assuming "`private` is always 60 seconds."

### 5.6. `no-cache` vs. `no-store` When Date/Age/Expires Are Present

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: public, no-cache
ETag: "article-v4"
```

Caches may store when eligible, yet **every reuse requires successful validation**; an unexpired `Expires` does not waive this requirement.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: no-store
```

Caches **must not store the response**; `Expires` cannot turn a prohibited response into a cacheable one.

### 5.7. `must-revalidate` and `proxy-revalidate`

```http
Cache-Control: public, max-age=60, must-revalidate
```

Once the response is **stale**, caches are forbidden from reusing it without successful validation per the rules. `must-revalidate` differs from `no-cache`: it **does not force validation while the entry is still fresh**.

`proxy-revalidate` imposes the stale-reuse restriction specifically on shared caches. `s-maxage` also carries shared-cache stale revalidation semantics. Do not use these directives to override age calculation or make user-specific responses public-safe.

### 5.8. Heuristic Freshness and `Last-Modified`

A response carrying `Last-Modified` without an explicit lifetime may have its freshness **estimated** by caches in situations permitted by HTTP, based on the resource's relative age. Some implementations use a fraction of the elapsed time from `Last-Modified` to `Date` as a heuristic, yet **there is no single mandatory percentage applicable to all resources/statuses**.

Hypothetical example (illustrating only one heuristic a cache might choose):

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sat, 28 Nov 2026 09:00:00 GMT
```

If a cache picks a 10% heuristic over 24 hours, it gets 2.4 hours (8,640 seconds), yet implementation policies and HTTP rules can vary. **Never state "HTTP defaults max-age to 10%" as a universal rule.**

When `Expires` is present yet invalid, do not use heuristics to bypass the presence of `Expires`.

## 6. Three Formulas: Lifetime, Current Age, Remaining Freshness

### 6.1. The General Problem

Every cache needs to determine:

- `freshness_lifetime`: age limit applicable at **this cache tier**.
- `current_age`: estimated current age of the response.
- `remaining_freshness`: `freshness_lifetime − current_age`, if positive.
- If `current_age < freshness_lifetime`, the response is **fresh by age**.
- If `current_age >= freshness_lifetime`, the response is **stale by age**.

```text
freshness_lifetime = chosen via s-maxage / max-age / Expires / heuristic
current_age        = corrected_initial_age + resident_time
remaining          = freshness_lifetime - current_age

fresh by age  <=> current_age < freshness_lifetime
stale by age  <=> current_age >= freshness_lifetime
```

`remaining <= 0` only means freshness has elapsed; the stored body can still be kept and revalidated, or served stale in **specific permitted cases**. Never infer "expired ⇒ deleted from disk" or "origin error ⇒ allowed to serve stale."

### 6.2. Factors Outside the Formulas That Still Govern Reuse

Even when `fresh` by age, the cache must verify:

- Are method/status allowed to be stored/reused?
- Do target URI/query/host/scheme and `Vary` match?
- Does `Authorization`, `Cookie`, or tenant/session context affect the selected representation?
- Does response `no-cache` mandate validation?
- Do request directives `Cache-Control: no-cache`, `max-age`, `min-fresh` impose constraints?
- Does `no-store` or `private` forbid storage at this tier?
- Do Range/`206`, redirects, or special conditional semantics apply?

**Freshness is a necessary condition on the fresh-HIT path, not a license to bypass HTTP caching/security rules.**

## 7. Standard Calculation of `current_age` from Timestamps

### 7.1. Why Not Simply Use `now − Date`?

A response traverses multiple intermediaries. It may have sat in an upstream cache, spent time crossing the network, and then resided in a downstream cache. Taking only `now − Date` can miss `Age` reported upstream or be distorted by unsynchronized host clocks.

HTTP caching uses **request/response timestamps at the cache** together with `Date` and `Age` for a more reliable age estimate.

### 7.2. Five Core Inputs

| Variable | Meaning | Unit |
| --- | --- | --- |
| `request_time` | Time when the cache sent the corresponding upstream request | Timestamp |
| `response_time` | Time when the cache received the upstream response | Timestamp |
| `date_value` | Parsed value of response `Date` | HTTP-date timestamp |
| `age_value` | Seconds in response `Age`, or appropriate default if absent | Seconds |
| `now` | Time when the cache evaluates the entry | Timestamp |

These timestamps must be implemented with an appropriate clock/timing strategy. In the illustrations below, seconds are used as the unit.

### 7.3. Six Calculations Under HTTP Caching

```text
apparent_age          = max(0, response_time - date_value)
response_delay        = response_time - request_time
corrected_age_value   = age_value + response_delay
corrected_initial_age = max(apparent_age, corrected_age_value)
resident_time         = now - response_time
current_age           = corrected_initial_age + resident_time
```

**Component breakdown:**

1. **`apparent_age`** — difference between response arrival at the cache and `Date`. If `Date` is in the future, clamp to 0 rather than using a negative age.
2. **`response_delay`** — elapsed time between sending the upstream request and receiving the response; the response must not look younger just for spending time in transit.
3. **`corrected_age_value`** — upstream-reported age (`Age`) plus delay to reach this cache.
4. **`corrected_initial_age`** — picks the larger of `apparent_age` and `corrected_age_value` so the cache **does not underestimate age** when the two age signals diverge.
5. **`resident_time`** — duration the response has lived in the local cache since receipt/appropriate validation.
6. **`current_age`** — estimated age at the moment reuse is decided.

**Do not confuse `response_delay` with `time_starttransfer` measured on a different client**; measurement times, paths, and exchanges can differ. This calculation belongs to the **cache managing the stored response**.

### 7.4. Example A: Origin Response, No `Age`

Suppose a cache sends a request at 09:00:00.100 and receives the response at 09:00:00.300:

```text
request_time  = 09:00:00.100
response_time = 09:00:00.300
Date          = 09:00:00.000
Age           = absent -> 0
now           = 09:00:30.300
max-age       = 60
```

Calculation:

```text
apparent_age          = max(0, 0.300)       = 0.300 s
response_delay        = 0.300 - 0.100       = 0.200 s
corrected_age_value   = 0 + 0.200           = 0.200 s
corrected_initial_age = max(0.300, 0.200)   = 0.300 s
resident_time         = 30.000 s
current_age           = 0.300 + 30.000      = 30.300 s
remaining             = 60.000 - 30.300     = 29.700 s
```

The entry is **fresh by age** at `now`, provided other reuse conditions are valid.

### 7.5. Example B: Upstream CDN Reported `Age: 50`

```text
request_time  = 09:01:00.000
response_time = 09:01:00.250
Date          = 09:00:00.000
Age           = 50 s
now           = 09:01:20.250
max-age       = 120 s
```

Calculation:

```text
apparent_age          = max(0, 60.250)       = 60.250 s
response_delay        = 0.250 s
corrected_age_value   = 50 + 0.250           = 50.250 s
corrected_initial_age = max(60.250, 50.250)  = 60.250 s
resident_time         = 20.000 s
current_age           = 80.250 s
remaining             = 120 - 80.250         = 39.750 s
```

Here `Date`/local timing says ~60.25 seconds old, which is **greater than** upstream `Age+delay` (~50.25 seconds). The formula picks the larger number to avoid treating the response as too young.

### 7.6. Example C: `Age` Larger Than Elapsed Time Since `Date`

```text
request_time  = 09:01:00.000
response_time = 09:01:00.400
Date          = 09:00:30.000
Age           = 90 s
now           = 09:01:10.400
max-age       = 120 s
```

Calculation:

```text
apparent_age          = 30.400 s
response_delay        = 0.400 s
corrected_age_value   = 90 + 0.400 = 90.400 s
corrected_initial_age = 90.400 s
resident_time         = 10.000 s
current_age           = 100.400 s
remaining             = 19.600 s
```

Here `Age` is the larger signal; never ignore `Age` simply because `Date` looks "newer."

### 7.7. Example D: `Date` in the Future

Suppose the origin clock is fast and the response reaches the cache at 09:00:00.200 while `Date` says 09:05:00:

```text
request_time  = 09:00:00.000
response_time = 09:00:00.200
Date          = 09:05:00.000  (future relative to cache clock)
Age           = 0
now           = 09:00:10.200
max-age       = 60
```

```text
apparent_age          = max(0, negative) = 0 s
response_delay        = 0.200 s
corrected_age_value   = 0.200 s
corrected_initial_age = 0.200 s
resident_time         = 10.000 s
current_age           = 10.200 s
```

**This is no excuse to ignore clock synchronization.** If both `Expires` and `Date` come from the same skewed origin, their difference might still align, yet logs, request timing, and cache age estimates require inspection.

### 7.8. Mistake of Adding `Age` and `now − Date`

An incorrect formula:

```text
current_age = Age + (now - Date)
```

This formula can **double-count age**: `Age` already includes part of the time elapsed since the response was generated/validated. The proper rule uses `max(apparent_age, corrected_age_value) + resident_time`, rather than blindly summing two age signals.

Similarly, never add `Age=60` to `Expires−Date=120` to claim a 180-second lifetime. **`Age` is elapsed age; lifetime is the allowed limit.**

### 7.9. Equality Boundary

If `freshness_lifetime=60` and `current_age=59.9`, the response is **fresh by age**. If `current_age=60.0`, it is **stale**, because freshness requires `current_age < freshness_lifetime`.

**Do not use `<=`** to grant an extra second right at the deadline. On production systems, timestamps, rounding, one-second resolution, and corrected age must be handled consistently.

## 8. Combined Problems with `Date`, `Age`, and `Expires`

### 8.1. Case 1: Response Has Only `Expires`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 40
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

Assuming corrected age on receipt ~40 seconds and the cache held it another 25 seconds:

```text
freshness_lifetime = 120 s
current_age        ≈ 40 + 25 = 65 s
remaining          ≈ 55 s
→ Fresh if permitted to store/reuse and validation is not forced.
```

### 8.2. Case 2: `Expires` in the Past

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 08:59:00 GMT
```

`Expires−Date=-60` ⇒ lifetime 0. The stored response can still exist yet is immediately stale. Past `Expires` **does not equal `no-store`**; the cache can revalidate if eligible.

### 8.3. Case 3: `Expires` Longer Than `max-age`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 30
Expires: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
```

Freshness lifetime = **60 seconds**, not 3,600 seconds. At age ~30, roughly 30 seconds remain (before residence time and delay), not nearly an hour.

### 8.4. Case 4: `s-maxage` Longer Than `max-age`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Expires: Sun, 29 Nov 2026 09:10:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
```

| Cache Tier | Lifetime | Assumed Current Age | Conclusion |
| --- | ---: | ---: | --- |
| Browser/private | 60 s | ~90 s | Stale |
| CDN/shared | 300 s | ~90 s | Potentially fresh |
| Another CDN after 250 more s | 300 s | ~340 s | Stale; check validation/reuse rules |

**`s-maxage` carries shared-cache revalidation restrictions once stale**; stale entries must not be served arbitrarily just because another tier has a shorter lifetime.

### 8.5. Case 5: `no-cache` with Future `Expires`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, no-cache
ETag: "article-v10"
```

Even though `Expires` gives a one-hour lifetime, **a `no-cache` response still requires validation before reuse**, even when its age is below one hour.

### 8.6. Case 6: `no-store` with `Age = 0`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 0
Cache-Control: no-store
```

Regardless of how small the age is, HTTP caches must not store the response. **Being fresh by age does not create storage permission.**

### 8.7. Case 7: `must-revalidate` When Upstream Fails

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v7"
```

At current age 90 seconds, the response is stale. If the origin is unreachable, the cache must not serve the unvalidated stale body. It must return an appropriate error response (typically `504` when failing to reach upstream), rather than replaying the cached `200` body.

### 8.8. Case 8: `Age: 0` from a CDN Does Not Prove Origin MISS

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 0
Cache-Control: public, max-age=300
```

The response may have just been stored by the CDN, or `Age` may be rounded down to whole seconds. Distinguishing HIT/MISS requires `Cache-Status`/vendor logs, origin correlation, and cache tier metadata.

### 8.9. Case 9: Calculating Age of a Cached Redirect

```http
HTTP/1.1 308 Permanent Redirect
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:10:00 GMT
Location: https://new.example.com/v2
```

If the redirect is eligible for caching and unrestricted, the lifetime from `Expires` is 10 minutes. When a client follows `Location`, that is **a new request** to the destination URL with its own cache key/lifetime. Overly long cached redirects can break rollbacks after a migration.

### 8.10. Case 10: Error / Negative Caching

```http
HTTP/1.1 404 Not Found
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Content-Type: application/problem+json

{"title":"Not found"}
```

If the response is cacheable, browsers/CDNs can keep `404` fresh for that window; a resource newly created at the origin may stay hidden behind the cached `404`. `Date`/`Age` only compute freshness; **business workflow** decides whether the TTL makes sense.

### 8.11. Case 11: Server Emits Invalid `Expires`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: next Monday
```

Do not treat `next Monday` as a valid HTTP-date or calculate 8 days. Caches must treat invalid `Expires` as in the past, without using heuristics to rescue it. Response generation on the server needs fixing.

### 8.12. Case 12: Fresh `Date`, Stale Representation

The origin emits the current `Date` and `max-age=60`, yet reads the body from an uninvalidated Redis cache. The HTTP response may be fresh by age despite **business data being stale**.

The fix lies in Redis/application cache invalidation, replica consistency, and data contracts; it cannot be fixed merely by recalculating `Age` or shortening `Expires`.

## 9. Revalidation and `304`: How Does Response Age Change?

### 9.1. Stored Representation and Validator

A stored response:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "product-v4"
Content-Type: application/json

{"id":42,"version":4}
```

Once the entry becomes stale, the cache can send:

```http
GET /products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-v4"
```

If the representation has not changed, upstream can return:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "product-v4"
Cache-Control: public, max-age=60, must-revalidate
```

`304` **contains no response content**. The cache must match the exact stored response, apply metadata updates per HTTP rules, and recalculate freshness/age accordingly. Body v4 is retained for reuse once validation succeeds; no full JSON retransmission is needed.

### 9.2. Do Not Treat `304` as a Brand-New Body

```mermaid
sequenceDiagram
    participant B as Browser with no local body
    participant E as CDN holding stale product v4
    participant O as Origin
    B->>E: GET /products/42
    E->>O: If-None-Match: "product-v4"
    O-->>E: 304, new Date, ETag v4, no body
    E->>E: Update metadata on exact stored entry
    E-->>B: 200 + stored JSON body v4
```

Origin logs show `304`, while the browser sees `200`. These are **two distinct exchanges**, not a contradiction. If the browser also has a valid stored body, the browser itself can receive `304` and reuse its local body.

### 9.3. Why Can't TTL Always Be Mechanically Reset From "Now" After `304`?

Validation metadata from `304` is **merged with the stored response per rules**; the cache must recompute updated response age using the newly applicable metadata and timing. There is no blanket rule "set Age=0 and add max-age from the instant `304` arrived" for all cases.

For example, a `304` carrying a fresh `Date` and valid `Age` can mark the cached representation as revalidated, yet request/response delays, cache hops, and corrected age still matter. Never write Java code like:

```java
// WRONG: oversimplified model missing many HTTP conditions
boolean fresh = System.currentTimeMillis() <
        last304Millis + maxAgeSeconds * 1000;
```

and treat it as standard HTTP caching. Production behavior needs proper metadata merging and current-age calculation.

### 9.4. A New `200` Can Change the Policy

If the origin changes the body and sends:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:02:00 GMT
Cache-Control: no-store
ETag: "product-v5"
Content-Type: application/json

{"id":42,"version":5}
```

The new response is a different representation and **must not be stored** under `no-store`. The cache must evaluate the new response's policy rather than inheriting v4's TTL to keep reusing v5.

### 9.5. `304` When the Cache Has No Body

If a client manually sends `If-None-Match` via `curl` and gets `304`, it **does not gain body v4** from an HTTP response cache. Conditional requests are a protocol feature; an actual matching stored representation must exist for a cache to reuse it.

For example:

```bash
curl -i -H 'If-None-Match: "product-v4"' \
  https://example.com/products/42
```

This illustrative endpoint is not guaranteed to exist. If only `304` headers arrive, **do not try to parse a JSON body on `304`**.

### 9.6. `Last-Modified` and `If-Modified-Since`

A response can carry a time-based validator:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Cache-Control: public, max-age=60
```

The cache sends:

```http
GET /articles/42 HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT
```

If unchanged under conditional semantics, the origin can return `304`. `Last-Modified` usually has one-second resolution, making it less precise for rapid updates. If a request carries both `If-None-Match` and `If-Modified-Since`, the origin must follow **precondition precedence**, rather than treating them as an arbitrary OR.

### 9.7. Strong/Weak ETags and Content Coding

- `ETag: "v4"` is a strong validator.
- `ETag: W/"v4"` is a weak validator.
- For conditional GET, `If-None-Match` uses weak comparison per the rules.
- For Range/`206`/`If-Range`, strong validator and byte-representation rules apply.
- `Vary: Accept-Encoding` helps caches distinguish gzip, br, and identity representations when needed.
- HTTP/2 HPACK and HTTP/3 QPACK compress **header blocks**, without changing content coding or `ETag` semantics.

### 9.8. What If There Is No Validator?

Suppose a cache holds a stale entry whose response lacked `ETag`/`Last-Modified`. To obtain valid fresh data, the cache may have to send a normal GET and receive `200` with a full body; it **must not fabricate a `304`** merely because the URI matches.

Inefficient validation does not mean the response is uncacheable. It is an operational trade-off to weigh when choosing TTL and validator strategies.

## 10. Request Directives That Modify Reuse Conditions

Response freshness is not the only factor: **clients can add constraints in the request**. The headers below are request directives; they do not automatically rewrite the origin's response `Cache-Control`.

### 10.1. Request `max-age=N`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=30
```

The client does not want a stored response whose age exceeds the request's specified limit. A response `max-age=300` does not authorize a cache to ignore the request's `max-age=30`.

**Note:** Request `max-age` and response `max-age` act in **opposite directions**: the request caps the maximum age the client accepts, while the response sets the resource's freshness lifetime.

### 10.2. Request `no-cache`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache
```

The cache must not reuse a stored response for this request **without successful validation**, even if `current_age` is below `freshness_lifetime`. This is not a cache purge command and does not force the origin to emit a `no-cache` response.

### 10.3. Request `min-fresh`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: min-fresh=30
```

The client wants a stored response with **at least 30 seconds of freshness remaining**. If lifetime is 120 seconds and current age is 100 seconds, remaining is only 20 seconds → fails `min-fresh=30`, even though the response is not yet stale under origin policy.

### 10.4. Request `max-stale`

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=60
```

The client may accept a response stale by at most 60 seconds **if HTTP rules and response constraints permit**. This request directive does not override response `must-revalidate` or `no-cache` requiring validation.

Never infer that because a client accepts stale data, a user can see another user's data. Storage scope/authorization/`Vary` must still hold.

### 10.5. Request `only-if-cached`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: only-if-cached
```

The client asks the cache not to contact upstream. If no **validly usable** cached representation is available, a cache handling this directive may return `504 Gateway Timeout`. `only-if-cached` does not turn a stale entry with `must-revalidate` into a reusable one.

### 10.6. Request `no-store`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store
```

Instructs caches not to store the current exchange's request/response per semantics; **it is not a command to delete existing entries**. Nor does it automatically force the origin to alter `Expires`/`Date`/`Age` or response policies.

### 10.7. Response–Request Combination Matrix

| Response State | Request Directive | Cache Action |
| --- | --- | --- |
| Fresh, matching, no other constraints | None | May reuse |
| Fresh, matching | `no-cache` | Revalidate before reuse |
| Fresh with 20 s left | `min-fresh=30` | Do not satisfy from current entry as meeting min-fresh |
| Fresh age 90 s, response lifetime 300 s | Request `max-age=60` | Entry at 90 s does not meet request age limit |
| Stale 20 s, no prohibition | `max-stale=30` | May serve stale per rules |
| Stale 20 s, `must-revalidate` | `max-stale=30` | Do not serve stale without validation |
| Stale, upstream unreachable | `only-if-cached` | Do not contact upstream; error if unable to satisfy validly |
| Response `no-store` | Any request | No valid stored entry exists from that response |

### 10.8. Browser Reload / Hard Reload

Browsers may send `Cache-Control: no-cache` or conditional headers when users reload, depending on browser, version, reload mode, and cache state. Seeing a network GET while the response still has `max-age` **does not necessarily indicate a browser bug**; inspect the **actual request headers** and DevTools mode.

When observing natural caching, ensure DevTools **Disable cache** is turned off.

## 11. Cache Tiers, Security, and Content Negotiation

### 11.1. Browser Private Cache, CDN Shared Cache

```mermaid
flowchart LR
    U1["Browser A - private HTTP cache"] --> E["CDN edge - shared cache"]
    U2["Browser B - private HTTP cache"] --> E
    E --> S["CDN shield - shared cache"]
    S --> O["Origin"]
    O --> D[("App data")]
```

A GET may traverse three tiers: private browser cache, CDN edge, and CDN shield. Each tier must compute the **current age of its stored entry** and its **applicable freshness lifetime**; policies need not match if the response specifies both `max-age` and `s-maxage`.

### 11.2. `public`/`private` and `Authorization` Matter More Than TTL

```http
GET /me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=600
Date: Sun, 29 Nov 2026 09:00:00 GMT

{"user":"A"}
```

This is a **dangerous configuration** if the body is user-specific while a shared cache keys by a shared URL. No matter how accurate `Date`/`Age`/`Expires` are, they **cannot prevent cross-user cache leaks** when storage scope or authorization is wrong.

Distinguish clearly:

- Unqualified `private`: shared caches must not store the full private response; browser/private caches may store if eligible.
- `no-store`: HTTP caches must not store the response.
- `public`/`s-maxage` can enable shared-caching exceptions for responses to `Authorization` requests; they do not guarantee the body is safe to share.
- `Cookie`/`Set-Cookie` do not impose an automatic universal ban on HTTP caching; proper response policies and vendor security configs are required.
- `Vary: Authorization`/`Vary: Cookie` is only secondary matching, **not an authorization engine**.

For profiles, orders, financial balances, and login/session endpoints, prefer `private`/`no-store` based on sensitivity rather than optimizing CDN hits.

### 11.3. `Vary` Selects the Right Language/Encoding

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi
Accept-Encoding: gzip

HTTP/1.1 200 OK
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=120
ETag: "catalog-vi-gzip-v5"
```

A request with `Accept-Language: en` or without gzip support needs the appropriate selected representation. **Even if fresh by `Age`/`Date`/`Expires`, a wrong-variant body must never be reused for another request.**

### 11.4. Query Strings and Authority Are Part of Cache Identity

Two URLs:

```text
https://api.example.com/catalog?page=1
https://api.example.com/catalog?page=2
```

normally must not share a stored response if the query affects content. Custom cache keys may omit only parameters **guaranteed not to affect representation/authorization**. Signed URLs and tenant routing are high-risk cases.

### 11.5. HTTP/1.1, HTTP/2, HTTP/3 Do Not Alter Freshness Semantics

HTTP/1.1 uses textual message framing/connection reuse; HTTP/2 multiplexes streams over TCP/TLS; HTTP/3 runs over QUIC. **`Date`, `Age`, `Expires`, and `Cache-Control` share the exact same meaning at the HTTP layer**, even though header compression and connection setup differ.

A low TTFB over QUIC does not prove a fresh cache hit, and an HTTP/1.1 keep-alive connection does not permit serving a stale body against policy.

### 11.6. Fresh Origin `200` Yet Data Still Stale

Even on an HTTP cache MISS, the origin can return stale data from Redis or a DB replica. A fresh `Date` does not fix stale business data. Inspect application caches, versioning, write/read consistency, and origin invalidation.

### 11.7. CORS Does Not Replace Access Control

If `Access-Control-Allow-Origin` varies by request `Origin`, a cacheable response generally requires `Vary: Origin`. CORS controls which browser origins may read a response in certain contexts—it is **not per-user authorization**. Personal data does not become public-safe just because CORS headers and `Age` are handled properly.

## 12. Observing and Diagnosing `Date`, `Age`, and `Expires`

### 12.1. Collect Data in the Right Order

To tell whether a response is fresh or stale at **a specific cache hop**, collect:

1. Method and target URI, including scheme, authority, path, and query.
2. Key request headers: `Cache-Control`, `If-None-Match`, `Accept-Encoding`, `Accept-Language`, credentials context.
3. Response status, `Date`, `Age`, `Expires`, and `Cache-Control`.
4. `ETag`, `Last-Modified`, `Vary`, and selected representation.
5. Request/response timestamps at that specific cache hop (if available).
6. `Cache-Status` or vendor headers/logs distinguishing fresh HIT, MISS, revalidation, and stale serve.
7. Origin logs confirming whether an upstream request actually arrived.
8. Body/content source to catch stale application data despite a fresh HTTP response.

**Never glance solely at `Date` and your local clock to declare the CDN's TTL wrong.** Clocks, `Age`, multi-tier caches, and request directives can all change the conclusion.

### 12.2. `Cache-Status` and Vendor-Specific Fields

Some caches emit `Cache-Status` to communicate storage/forwarding decisions and related metadata, while vendors use `X-Cache`, `CF-Cache-Status`, or custom names. No single diagnostic field is **emitted identically by every CDN and browser**.

`Age` can clue you into a stored response, yet **missing `Age` does not prove a cache MISS**, and `Age: 0` does not by itself prove an origin fetch. Correlate logs by cache tier.

### 12.3. Measuring Latency Differs from Measuring Age

| Metric | Unit | Meaning |
| --- | --- | --- |
| `Age: 75` | Seconds | Estimated response age |
| `Cache-Control: max-age=120` | Seconds | Freshness lifetime at applicable cache |
| `Expires` | Absolute HTTP-date | Timestamp used to compute lifetime when applicable |
| `Date` | Absolute HTTP-date | Message origination timestamp |
| `curl time_starttransfer` | Seconds | Elapsed time from request start to first byte |
| `curl time_total` | Seconds | Total request duration |
| Origin DB query duration | ms/s | Origin business processing cost |
| CDN hit ratio | % requests | Share of requests served under specific hit categories |

Never subtract `TTFB=0.2` from `Age=90` to judge cache freshness; those metrics measure different quantities.

### 12.4. Quick Diagnostic Table

| Symptom | Hypothesis | Verification Step |
| --- | --- | --- |
| Browser sees stale immediately on receiving `200` from CDN | `Age` exceeds private `max-age`; CDN has longer `s-maxage` | Compare lifetimes across both tiers |
| `Expires` far in future yet response is stale | `max-age`/`s-maxage` took precedence | Inspect `Cache-Control` |
| `Age` jumps unexpectedly high | Already cached upstream, origin clock, multi-hop, revalidation metadata | Check timelines and `Age` per hop |
| `Age: 0` yet CDN reports HIT | Newly stored entry / integer-second rounding | Check CDN `Cache-Status`/logs |
| `Date` in the future | Origin/cache clock skew | Compare clocks/timing |
| Fresh `Date` yet stale body | Redis/app cache/DB replica stale | Query origin directly, inspect data source |
| Unparseable `Expires` | Server emitting invalid HTTP-date | Fix response generation |
| Browser always sends GET despite future `Expires` | Request `no-cache`, response `no-cache`, `Vary` mismatch, or DevTools Disable cache | Inspect request/response headers |
| `304` followed by weird TTL | Flawed metadata merge/current age, wrong validators | Check `304` headers + cache logs |
| CDN MISS despite long public `max-age` | `Authorization`, vendor `Set-Cookie` policy, cache key, size/quota | Check store eligibility |
| Shared cache serves another user's profile | Flawed scope/identity/cache key | **Security: bypass/purge and investigate** |
| Cached `404` persists too long | Negative caching TTL/`Expires` too long | Check `404` policy, `Age`, origin state |
| Cached redirect points to wrong target | `301`/`308` freshness/invalidation | Check `Location`, `Date`/`Age`, purge |

### 12.5. Clock and Time Zone Hazards

HTTP-date values in `Date`/`Expires` use GMT; when rendering in a local UI, **never rewrite header text and compute against local machine time**. Parse into timezone-aware timestamps and compare in UTC/epoch or via a proper date-time library.

- Use `Instant` and `DateTimeFormatter.RFC_1123_DATE_TIME` in Java.
- Avoid timezone-less `LocalDateTime` when handling RFC HTTP-dates.
- Synchronize clocks across origins, reverse proxies, CDN analytics, and observability.
- Distinguish **wall-clock timestamps** from **monotonic elapsed durations** so clock adjustments never create negative durations.

### 12.6. When `Age` Exceeds `Expires − Date`

```text
Date    09:00:00
Expires 09:02:00
Age     150
```

Lifetime from `Expires` is 120 seconds, yet current age is at least around 150 seconds (plus delay/residence time): the entry is **stale**. If origin revalidation succeeds, it may be reused under updated metadata; otherwise, only applicable stale allowances can serve it.

### 12.7. If the Server Changes `Expires` on the Same URL

The origin can update policy on new responses, yet a browser/CDN holding an **older stored response** retains the old metadata until an appropriate exchange/validation/purge occurs. Updating code to emit a new `Expires` **does not remotely delete** existing fresh entries already cached earlier.

When switching policy from a long public TTL to `private`/`no-store` due to sensitive data, **bypass/purge immediately per incident procedures** rather than waiting for browsers/CDNs to pick up new headers organically.

## 13. Hands-On with `curl` and Browser DevTools

### 13.1. Reading GET Headers

**Linux/macOS:**

```bash
# GET both response headers and body.
curl -i https://example.com/

# True HEAD request, not GET hiding the body.
curl -I https://example.com/

# Print headers only via -D, discarding body for readability.
curl -sS -D - -o /dev/null https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -D - -o NUL "https://example.com/"
```

`example.com` is an illustrative domain and is not guaranteed to emit specific `Expires`/`Age` values. For predictable output, use the Java lab in the next section or a staging endpoint you manage.

### 13.2. Measuring Version, TTFB, and Total Time

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

Windows:

```powershell
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

This measures the **timing of a single exchange**, not `current_age` of a stored response. Inspect response `Date`, `Age`, `Cache-Control`, and `Expires` separately to compute freshness.

### 13.3. Sending a `no-cache` Request

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/
```

This request directive forces validation before reusing a stored response for that request. It **does not** force the origin to send `Cache-Control: no-cache` in its response or purge the CDN. The response may still carry `max-age=600`; that is the **response direction**, serving a different role.

### 13.4. Sending Request `max-age=0`, `min-fresh`, and `max-stale`

```bash
curl -i -H 'Cache-Control: max-age=0' \
  https://example.com/

curl -i -H 'Cache-Control: min-fresh=30' \
  https://example.com/

curl -i -H 'Cache-Control: max-stale=60' \
  https://example.com/
```

These express client tolerances for acceptable age/freshness; they do not configure the origin's response TTL. `max-stale` does not override response restrictions like `must-revalidate`.

### 13.5. Sending an `ETag` Manually

If an endpoint actually returns a validator, you can test:

```bash
curl -i -H 'If-None-Match: "demo-v1"' \
  https://example.com/catalog
```

The illustrative endpoint might not exist; use a real ETag from a test resource. **Standard `curl` does not maintain a persistent HTTP response cache across independent runs**, so receiving a bodyless `304` proves neither a cache HIT nor that a JSON copy is cached locally for reuse.

### 13.6. Browser DevTools

1. Pick a public resource with a concrete `Cache-Control: max-age=...` or `Expires`.
2. Open DevTools → Network and **uncheck Disable cache** to observe natural caching.
3. Load once and record `Date`, `Expires`, `Cache-Control`, `Age`, and `ETag`.
4. Reload within the freshness window via normal navigation; check whether it shows "from memory cache/disk cache" or sends a network request.
5. Once stale, inspect conditional `If-None-Match`/`If-Modified-Since` and `304`/`200` status.
6. If behind a CDN, collect cache tier diagnostics and origin logs to separate browser hits from CDN hits.
7. Try varying `Accept-Language`/`Accept-Encoding` to verify `Vary`.
8. Compare normal reload vs. hard reload, reading **request `Cache-Control`**; browser behavior varies by version and reload mode.
9. Verify clocks/time zones, especially if `Date`/`Expires` seem skewed.

**Bfcache, service worker Cache API, and SPA state are distinct from the automatic HTTP response cache.** If stale UI appears after logout or Back/Forward navigation, inspect the right storage layer rather than looking solely at HTTP `Age`.

### 13.7. Why Is `curl -I` Insufficient?

`curl -I` sends a **HEAD request**. Servers/CDNs may handle HEAD differently from GET; HEAD carries no GET body and can interact with updating stored GET metadata under certain rules. **Never use a HEAD response as the sole proof that a GET hit or missed.**

### 13.8. Building a Worksheet by Hand

For each GET, record:

| Field | Example Value | Purpose |
| --- | --- | --- |
| Target URI | `/catalog?lang=vi` | Primary cache key/context |
| Request Cache-Control | `no-cache` or absent | Whether validation is forced |
| Date | `09:00:00 GMT` | Message timestamp |
| Age | `90` | Upstream age in seconds |
| Expires | `09:02:00 GMT` | Fallback lifetime source when applicable |
| Response Cache-Control | `max-age=60, s-maxage=300` | Tier-specific prioritized lifetimes |
| request_time | `09:01:29.800` | Computes `response_delay` |
| response_time | `09:01:30.000` | Computes `apparent_age` |
| now | `09:01:40.000` | Computes `resident_time` |
| Vary | `Accept-Language` | Variant selection |
| ETag | `"catalog-vi-v1"` | Conditional validation |
| Cache tier | Browser/CDN edge/shield | Selects private/shared lifetime |

For the example above:

```text
response_delay        = 0.2 s
apparent_age          = 90.0 s
corrected_age_value   = 90.2 s
corrected_initial_age = 90.2 s
resident_time         = 10.0 s
current_age           = 100.2 s
browser lifetime      = 60 s   → stale
shared lifetime       = 300 s  → fresh by age
```

Because request `no-cache` is present in the worksheet, **even the shared entry that is fresh by age must validate before reuse for this request**.

## 14. Java HttpServer Lab: Emitting `Date`, `Expires`, and Competing TTLs

The lab uses **JDK 11+**, `com.sun.net.httpserver.HttpServer` on `127.0.0.1:8099`. Goal: emit HTTP responses with varying metadata to practice **selecting freshness lifetime** and testing conditional requests.

**Important:** This is an **origin HTTP server, not an HTTP cache**, so the lab **does not generate `Age` like a CDN** and does not store/reuse responses per `Cache-Control`. `Age` typically comes from a caching intermediary. To observe real `Age` from a cache, place a managed HTTP caching proxy following protocol semantics on staging.

### 14.1. Illustrative Routes

| Route | Key Response Headers | What to Learn |
| --- | --- | --- |
| `GET /expires` | `Date`, `Expires=Date+90s`, `Cache-Control: public` | Freshness lifetime from `Expires` |
| `GET /max-age` | `max-age=30`, `Expires=Date+3600s` | `max-age` overrides `Expires` |
| `GET /shared` | `max-age=30, s-maxage=180`, `Expires=Date+3600s`, `Vary: Accept-Language` | Browser/CDN differing lifetimes and variants |
| `GET /validate` | `no-cache`, ETag, future `Expires` | Revalidate before reuse even before `Expires` lapses |
| `GET /expired` | `Expires=Date−60s`, `Cache-Control: public` | Zero positive fresh lifetime from `Expires` |
| `GET /no-store` | `Cache-Control: no-store` | Must not be stored even if JSON never changes |
| `POST /control/version-up` | `no-store` | Increments ETag/body across demo routes |

**Warning:** Control endpoints have no production authentication. Bind strictly to loopback, never deploy to the Internet/public networks, and never use real tokens or user data.

### 14.2. Creating `DateAgeExpiresLab.java`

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
import java.time.temporal.ChronoUnit;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class DateAgeExpiresLab {
    private static final AtomicInteger VERSION =
            new AtomicInteger(1);
    private static final AtomicInteger REQUEST_COUNT =
            new AtomicInteger();

    private static final DateTimeFormatter HTTP_DATE =
            DateTimeFormatter.RFC_1123_DATE_TIME
                    .withZone(ZoneOffset.UTC);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8099), 0);
        server.createContext("/", DateAgeExpiresLab::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("Lab: http://127.0.0.1:8099");
    }

    private static void handle(HttpExchange x) throws IOException {
        int count = REQUEST_COUNT.incrementAndGet();
        Instant now = Instant.now()
                .truncatedTo(ChronoUnit.SECONDS);

        x.getResponseHeaders().set(
                "Date", HTTP_DATE.format(now));
        x.getResponseHeaders().set(
                "X-Lab-Origin-Count", Integer.toString(count));

        try {
            String path = x.getRequestURI().getPath();

            if ("/control/version-up".equals(path)) {
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");

                if (!"POST".equals(x.getRequestMethod())) {
                    x.getResponseHeaders().set("Allow", "POST");
                    sendJson(x, 405, "{\"error\":\"post_required\"}");
                    return;
                }

                int next = VERSION.incrementAndGet();
                sendJson(x, 200,
                        "{\"new_version\":" + next + "}");
                return;
            }

            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_required\"}");
                return;
            }

            String policy;
            long expiresOffset = 0;
            boolean hasExpires = true;

            switch (path) {
                case "/expires":
                    policy = "public";
                    expiresOffset = 90;
                    break;

                case "/max-age":
                    policy = "public, max-age=30";
                    expiresOffset = 3600;
                    break;

                case "/shared":
                    policy = "public, max-age=30, s-maxage=180";
                    expiresOffset = 3600;
                    break;

                case "/validate":
                    policy = "public, no-cache";
                    expiresOffset = 300;
                    break;

                case "/expired":
                    policy = "public";
                    expiresOffset = -60;
                    break;

                case "/no-store":
                    policy = "no-store";
                    hasExpires = false;
                    break;

                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"unknown_route\"}");
                    return;
            }

            x.getResponseHeaders().set("Cache-Control", policy);
            if (hasExpires) {
                x.getResponseHeaders().set(
                        "Expires",
                        HTTP_DATE.format(now.plusSeconds(expiresOffset)));
            }

            if ("/no-store".equals(path)) {
                sendJson(x, 200, "{\"demo\":\"do_not_store\"}");
                return;
            }

            String language = "en";
            if ("/shared".equals(path)) {
                String requestedLanguage = x.getRequestHeaders()
                        .getFirst("Accept-Language");
                if (requestedLanguage != null
                        && requestedLanguage.toLowerCase(Locale.ROOT)
                                .startsWith("vi")) {
                    language = "vi";
                }
                x.getResponseHeaders().set(
                        "Vary", "Accept-Language");
                x.getResponseHeaders().set(
                        "Content-Language", language);
            }

            int version = VERSION.get();
            String etag = "\"" + path.substring(1) +
                    "-" + language + "-v" + version + "\"";
            x.getResponseHeaders().set("ETag", etag);

            if (etag.equals(x.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                // Only compares one exact ETag, NOT a full RFC parser.
                x.sendResponseHeaders(304, -1);
                return;
            }

            String json = "{\"route\":\"" + path +
                    "\",\"language\":\"" + language +
                    "\",\"version\":" + version + "}";
            sendJson(x, 200, json);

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

### 14.3. Compiling and Running

In the **learner's own practice directory**, create `DateAgeExpiresLab.java`, then:

```bash
javac DateAgeExpiresLab.java
java DateAgeExpiresLab
```

The JDK must include the `jdk.httpserver` module; in specialized modular environments you may need `--add-modules jdk.httpserver` during compilation/execution. Stop with `Ctrl+C`. If port 8099 is in use, change the port in the source code and all test URLs.

### 14.4. Note on `Date` in Java HTTP Server

The lab sets `Date` from the current clock alongside `Expires` to **demonstrate freshness from HTTP-dates consistently**. An HTTP server/framework may also auto-generate or normalize `Date` depending on implementation. When running, **inspect the actual headers** rather than relying strictly on a static example.

The program **does not emit `Age`** because it acts solely as an origin. If you see `Age` when querying through a real proxy, check which proxy/cache hop added it and how it computed age.

### 14.5. Technical Limitations and Caveats

1. The lab is **not a caching proxy**: it stores no status/body, performs no key lookups, computes no current age, and makes no HIT decisions.
2. `Date`/`Expires` use `Instant.now()` and `DateTimeFormatter.RFC_1123_DATE_TIME`; system clock accuracy still matters.
3. `ETag` updates when `VERSION` changes and carries a language suffix on `/shared`, yet the demo validator only checks **one exact ETag string**.
4. Production HTTP conditional parsers must handle weak comparison, ETag lists, `*`, precondition precedence, and method semantics.
5. `/shared` supports Vietnamese only via simple prefix matching; it **does not fully parse `Accept-Language` quality values**.
6. `304` has no response content; the lab updates no stored cache metadata because it has no HTTP cache.
7. Negative `Expires` on `/expired` illustrates a freshness lifetime of 0, **not `no-store`**.
8. `X-Lab-Origin-Count` is a custom header to observe origin requests; if a proxy cache replays headers, an older value can be served verbatim.
9. No production authentication, HTTPS, CSRF protection, rate limits, request collapsing, disk persistence, or CDN integration.
10. The four-thread Java pool is a demo choice, not production capacity sizing.
11. JSON body lengths use UTF-8 `bytes.length`, not Java `String.length()`.
12. All endpoints serve mock data only. Never place real bearer tokens, PII, or secrets into logs or exercises.

## 15. `curl` Practice Against the Java Lab: Testing Each Policy

Open a second terminal while `DateAgeExpiresLab` runs on `127.0.0.1:8099`. The commands below **need no Internet** and access only the local demo origin.

### 15.1. `Date` and `Expires` Separated by 90 Seconds

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8099/expires
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8099/expires"
```

Inspect actual headers:

```http
Cache-Control: public
Date: <HTTP-date near request time>
Expires: <HTTP-date ~90 seconds after Date>
ETag: "expires-en-v1"
```

This is an **example with placeholders**, not literal output at all times. Without `max-age`/`s-maxage`, freshness lifetime can be derived from `Expires−Date≈90 seconds` when other conditions permit.

**Seeing no `Age` is normal** when calling the origin directly. `curl` does not turn every GET into an automatic HTTP response cache.

### 15.2. `max-age=30` Overrides `Expires=Date+3600`

```bash
curl -i http://127.0.0.1:8099/max-age
```

Observe:

```http
Cache-Control: public, max-age=30
Date: <now>
Expires: <now + 3600 seconds>
```

A compliant HTTP cache applies a **30-second freshness lifetime** from `max-age`, not 3,600 seconds from `Expires`. At current age 35 seconds, the response is stale even though absolute `Expires` has not arrived.

### 15.3. `s-maxage=180` vs. Private `max-age=30`

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8099/shared

curl -i -H 'Accept-Language: en' \
  http://127.0.0.1:8099/shared
```

Expected policy:

```http
Cache-Control: public, max-age=30, s-maxage=180
Vary: Accept-Language
```

Body and ETag vary by language. **Private/browser caches** use `max-age` 30; **shared/CDN caches** use `s-maxage` 180. If the response already has `Age≈60`:

- Browser: stale by age.
- CDN: can remain fresh by age.
- Caches must still pick the **right variant** per `Vary: Accept-Language`.

### 15.4. Past `Expires`, Yet Response Remains Storable

```bash
curl -i http://127.0.0.1:8099/expired
```

Headers:

```http
Cache-Control: public
Date: <now>
Expires: <now - 60 seconds>
```

Upon receipt, lifetime from `Expires` is 0. The stored response has no positive fresh lifetime from `Expires`, yet can **still be stored** if storage conditions hold, for instance for later validation. Do not confuse a past `Expires` with `Cache-Control: no-store`.

### 15.5. `no-cache` Despite Future `Expires`

```bash
curl -i http://127.0.0.1:8099/validate
```

Response contains:

```http
Cache-Control: public, no-cache
Expires: <now + 300 seconds>
ETag: "validate-en-v1"
```

Caches can store when eligible, yet **must validate before reuse**. Send a manual conditional request:

```bash
curl -i -H 'If-None-Match: "validate-en-v1"' \
  http://127.0.0.1:8099/validate
```

The origin lab returns `304` with no JSON body. A real HTTP cache needs a matching stored body to merge metadata and reuse it.

### 15.6. Changing Version: Old ETag No Longer Matches

```bash
# Bump version via POST control; never use GET to mutate.
curl -i -X POST \
  http://127.0.0.1:8099/control/version-up

# Send old validator after content changed.
curl -i -H 'If-None-Match: "validate-en-v1"' \
  http://127.0.0.1:8099/validate
```

If version was 1 and bumped once, the origin returns `200` with `ETag: "validate-en-v2"` and body version=2. If bumped multiple times, version will be higher; **read the actual ETag/body** instead of assuming v2.

### 15.7. `no-store`: Age/Expires Cannot Rescue Storage

```bash
curl -i http://127.0.0.1:8099/no-store
```

`Cache-Control: no-store` prevents HTTP caches from storing the response. Even though the server returns static mock JSON, direct `curl` still receives the body to fulfill the current request; **receiving a response does not imply creating a stored HTTP cache entry**.

### 15.8. Combined Windows PowerShell Commands

```powershell
curl.exe -i "http://127.0.0.1:8099/expires"
curl.exe -i "http://127.0.0.1:8099/max-age"
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8099/shared"
curl.exe -i "http://127.0.0.1:8099/validate"
curl.exe -i -H 'If-None-Match: "validate-en-v1"' "http://127.0.0.1:8099/validate"
curl.exe -i "http://127.0.0.1:8099/expired"
curl.exe -i "http://127.0.0.1:8099/no-store"
curl.exe -i -X POST "http://127.0.0.1:8099/control/version-up"
```

On PowerShell, use `curl.exe` instead of `curl` if the shell aliases it. Control endpoints are **strictly for the localhost lab**.

### 15.9. What Direct `curl` Cannot Prove

| Observation on Origin Lab | Proves | Does Not Prove |
| --- | --- | --- |
| `Date`/`Expires` 90 s apart | Origin emits consistent HTTP-dates | Browser stored the response |
| `max-age=30` and `Expires +3600` | Competing metadata emitted | CDN picked the right TTL |
| `304` after manual `If-None-Match` | Origin conditional logic matches exact ETag | `curl` cached a body / hit |
| `X-Lab-Origin-Count` increments | Origin received another request | CDN HIT ratio |
| Missing `Age` | Lab is an origin, not a cache | No proxy sits anywhere on paths |
| Low TTFB | Local server/network is fast | Response was a fresh HTTP HIT |
| `no-store` response | Origin emits storage prohibition | No app logs retain data |

**To verify accumulated `Age` and real HIT/MISS behavior**, place a standards-compliant caching proxy in front of the lab on staging, inspect proxy configuration and telemetry, or use browser HTTP caching with DevTools. Never fake an `Age` header at the origin just for testing.

## 16. Java: Simulating Age Formulas and Reading Headers with `HttpClient`

### 16.1. Why Use Two Separate Java Examples?

`DateAgeExpiresLab` is an origin and therefore does not know how long a response sat in an upstream CDN earlier. Meanwhile, a **pure calculation tool** can take assumed `request_time`, `response_time`, `Date`, `Age`, and `now` values and compute current age using the formulas.

Separating them avoids a pedagogical mistake: **making an origin fake `Age: 90` and treating it like a real CDN**. `Age` is managed by caching intermediaries under caching semantics.

### 16.2. Creating `AgeCalculationDemo.java`

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

public class AgeCalculationDemo {
    public static void main(String[] args) {
        String dateHeader = "Sun, 29 Nov 2026 09:00:00 GMT";
        String expiresHeader = "Sun, 29 Nov 2026 09:02:00 GMT";

        Instant date = ZonedDateTime.parse(
                dateHeader, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();
        Instant expires = ZonedDateTime.parse(
                expiresHeader, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();

        Instant requestTime =
                Instant.parse("2026-11-29T09:01:29.800Z");
        Instant responseTime =
                Instant.parse("2026-11-29T09:01:30.000Z");
        Instant now =
                Instant.parse("2026-11-29T09:01:40.000Z");

        double ageValueSeconds = 90.0;

        double apparentAge = Math.max(
                0.0, secondsBetween(date, responseTime));
        double responseDelay =
                secondsBetween(requestTime, responseTime);
        double correctedAgeValue =
                ageValueSeconds + responseDelay;
        double correctedInitialAge = Math.max(
                apparentAge, correctedAgeValue);
        double residentTime =
                secondsBetween(responseTime, now);
        double currentAge = correctedInitialAge + residentTime;

        double fromExpires = Math.max(
                0.0, secondsBetween(date, expires));
        double privateLifetime = 60.0;
        double sharedLifetime = 300.0;

        System.out.printf("Expires lifetime: %.1f s%n",
                fromExpires);
        System.out.printf("apparent_age: %.1f s%n", apparentAge);
        System.out.printf("response_delay: %.1f s%n", responseDelay);
        System.out.printf("corrected_age_value: %.1f s%n",
                correctedAgeValue);
        System.out.printf("corrected_initial_age: %.1f s%n",
                correctedInitialAge);
        System.out.printf("resident_time: %.1f s%n", residentTime);
        System.out.printf("current_age: %.1f s%n", currentAge);
        System.out.printf("private fresh: %s%n",
                currentAge < privateLifetime);
        System.out.printf("shared fresh: %s%n",
                currentAge < sharedLifetime);
        System.out.printf("Expires fresh: %s%n",
                currentAge < fromExpires);
    }

    private static double secondsBetween(
            Instant earlier, Instant later) {
        return Duration.between(earlier, later)
                .toMillis() / 1000.0;
    }
}
```

Compile and run:

```bash
javac AgeCalculationDemo.java
java AgeCalculationDemo
```

Matching manual output:

```text
Expires lifetime: 120.0 s
apparent_age: 90.0 s
response_delay: 0.2 s
corrected_age_value: 90.2 s
corrected_initial_age: 90.2 s
resident_time: 10.0 s
current_age: 100.2 s
private fresh: false
shared fresh: true
Expires fresh: true
```

**Reading the output properly:** `Expires fresh: true` is merely an age check against the *candidate lifetime* from `Expires`. If the actual response also includes `max-age=60, s-maxage=300`, **caches do not prioritize `Expires`**: the private tier is stale, while the shared tier can remain fresh by age.

### 16.3. Assumptions of the Demo Calculator

1. All times are hypothetical timestamps in matching units; not sampled from a live cache hop.
2. `Duration.toMillis()/1000.0` suffices for illustration; a production cache must guard precision, overflow, and clock corrections.
3. `Age` is assumed to be 90 seconds; **not** emitted by the Java origin.
4. `Date` and `Expires` parse via RFC 1123 format; do not use timezone-naive `LocalDateTime`.
5. `max-age`/`s-maxage` lifetimes 60/300 are hardcoded inputs; the code is **not a full `Cache-Control` parser/engine**.
6. `private fresh`/`shared fresh` results check **age freshness only**, ignoring `no-cache`, storage eligibility, `Vary`, or authorization.
7. If `current_age` goes negative due to bad inputs, inspect clocks/timing; never silently treat it as a cache HIT.
8. A production HTTP cache also requires `304` metadata updates, request directives, stale allowances, resource keys, and multihop logic.

### 16.4. Creating `HeaderReader.java` to Inspect Real HTTP Responses

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HeaderReader {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:8099/shared"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept-Language", "vi")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Date: " +
                response.headers().firstValue("Date")
                        .orElse("(absent)"));
        System.out.println("Age: " +
                response.headers().firstValue("Age")
                        .orElse("(absent)"));
        System.out.println("Expires: " +
                response.headers().firstValue("Expires")
                        .orElse("(absent)"));
        System.out.println("Cache-Control: " +
                response.headers().firstValue("Cache-Control")
                        .orElse("(absent)"));
        System.out.println("Vary: " +
                response.headers().firstValue("Vary")
                        .orElse("(absent)"));
        System.out.println("ETag: " +
                response.headers().firstValue("ETag")
                        .orElse("(absent)"));
        System.out.println("Body: " + response.body());
    }
}
```

Run:

```bash
javac HeaderReader.java
java HeaderReader
```

`HttpClient` may reuse network connections, yet **does not automatically provide a persistent HTTP response cache** merely by reusing one instance. Therefore, every `send` in the demo triggers an HTTP request; a new `Date` from the origin does not prove anything about response caching.

### 16.5. Observing `Age` in a Real Cache

A solid staging workflow:

1. Stand up/place an **HTTP caching proxy** in front of the origin lab in an environment you control.
2. Ensure the proxy obeys `Cache-Control`, `Vary`, method/status, and authorization constraints.
3. Send public GET requests repeatedly within the freshness window.
4. Use cache logs/`Cache-Status` and `Age` to confirm the response is stored/reused.
5. Let time pass; verify `Age` increases and remaining freshness shrinks.
6. On `/shared`, verify differing private/shared lifetimes and language variants.
7. On `/validate`, verify conditional revalidation on every reuse.
8. On `/no-store`, confirm zero shared stored response HITs.
9. Check origin counters/logs: which GETs actually reached the origin?
10. Never use production traffic or sensitive data to test caching behavior.

## 17. Case Studies: Consequences of Getting `Date`/`Age`/`Expires` Wrong

### 17.1. Browser Receives CDN Response Whose `Age` Exceeds Private `max-age`

Response `max-age=60, s-maxage=300, Age: 90` from CDN.

**Analysis:** The shared cache is fresh under 300 seconds, while the browser is stale under 60. Do not blame the CDN just because the browser lacks a fresh local HIT. If the browser wants to reuse a cached body, it must validate according to policy.

### 17.2. CDN Resets `Age` on Every Forward

Upstream shield held the response for 100 seconds; edge receives it, emits `Age: 0`, and starts the TTL over.

**Analysis:** Response age is underestimated, risking serving stale content as fresh. Check corrected age and never reset age between hops.

### 17.3. Origin Clock Is 5 Minutes Ahead

Origin emits `Date` in the future. Cache sees `response_time − Date` as negative.

**Analysis:** `apparent_age = max(0, ...)` prevents negative age; `corrected_age_value` can still be positive. Fix clock synchronization and audit metadata instead of letting age go negative or resetting `Age`.

### 17.4. Future `Expires`, Yet Short `max-age`

Origin sends `Expires=Date+1h` and `max-age=30`. Users see content changing every minute.

**Analysis:** `max-age` takes precedence with a 30-second lifetime. `Expires` does not turn it into a one-hour fresh window.

### 17.5. Shared `s-maxage` Shorter Than Private `max-age`

Response `max-age=300, s-maxage=30`; `Age: 45`.

**Analysis:** Browsers may stay fresh under 300, while shared caches are stale under 30 and must handle revalidation per `s-maxage` restrictions. Never assume CDNs always have a longer TTL than browsers.

### 17.6. Past `Expires`, Yet Cache Keeps the Body

Cache retains an entry whose `Expires` precedes `Date`.

**Analysis:** Storage retention differs from freshness; stored entries can sit stale, useful for conditional revalidation if permitted. Never assume the cache violated `no-store`.

### 17.7. Missing `Age` and 10 ms Browser TTFB

A developer concludes "the origin took 10 ms, no CDN involved."

**Analysis:** Missing `Age` does not prove a MISS; low TTFB can come from network proximity/path/connection reuse. Check cache logs and origin correlation.

### 17.8. `Age: 0` Yet Vendor Cache Logs HIT

CDN just cached the asset; the next request gets `Age: 0` because age is under one second.

**Analysis:** Completely valid; `Age` is reported in integer/rounded seconds. Do not use `Age=0` alone to contradict cache logs.

### 17.9. Origin Emits Invalid `Expires`

`Expires: next week`.

**Analysis:** Not an HTTP-date. Caches must not parse natural language into a TTL; fix the server/formatter to output a valid HTTP-date.

### 17.10. Far-Future `Expires` on Unversioned Static URL

`/assets/app.js` has a one-year TTL, yet deployment overwrites new bytes at the same URL.

**Analysis:** Browsers may keep using the stale version for a long time. Use **content-hashed URLs** and update references when bytes change; CDN purges do not delete fresh local browser entries.

### 17.11. Cached `404` Masks Newly Created Resource

A `404` has `Expires=Date+5min`. A job creates the file 30 seconds later, yet the browser still sees cached `404`.

**Analysis:** Negative caching may follow protocol rules yet hurt UX. Design freshness, status endpoints, and validation/invalidation around the workflow.

### 17.12. Cached `308` Keeps Old `Location` After Rollback

A permanent redirect has a long `Expires`. The team changes the target, yet caches have not gone stale.

**Analysis:** Redirect responses obey caching semantics. Check TTL/`Date`/`Age`, prepare purge/rollback plans, and remember clients follow `Location` with **a new request**.

### 17.13. Fresh `Date`, Yet Stale JSON from Redis

HTTP response generated today with `Age: 0`, yet the body came from uninvalidated Redis.

**Analysis:** HTTP freshness does not guarantee fresh business data. Debug Redis/application caches, replica lag, and transaction/business consistency.

### 17.14. Cache Sums `Age` and `now − Date`

With `Age=90` and `now − Date=90`, the cache calculates `current_age` as 180 seconds.

**Analysis:** This can double-count age. Use `corrected_initial_age` as the **max** of `apparent_age` and `corrected_age_value`, then add `resident_time`.

### 17.15. Cache Uses Future `Date` as Negative Age

Origin `Date` is ahead of local clock; the cache records `current_age = -120` seconds and treats the response as fresh for 120 extra seconds.

**Analysis:** Age must never be negative; `apparent_age` uses `max(0, ...)`. Apply corrected age and clock hygiene.

### 17.16. `304` Causes CDN to Reset TTL Wrongly

Origin returns `304`, yet the CDN discards `Age`/`Date` metadata or updates stored headers improperly, making the entry appear artificially brand-new.

**Analysis:** `304` metadata updates must follow HTTP rules and the cache must recompute age properly post-validation. Never reset unconditionally just because a `304` arrived.

### 17.17. `304` for Vietnamese Applied to English Body

Origin emits `Vary: Accept-Language`; CDN picks the wrong stored variant and uses the English validator to validate Vietnamese.

**Analysis:** Cache key/`Vary`/selected representation matching must be right before evaluating freshness or `304`. No valid `Age` can fix selecting the wrong body.

### 17.18. `max-age=0` Misread as `no-store`

Response `Cache-Control: max-age=0` includes an `ETag`. A developer claims the browser cannot store it.

**Analysis:** `max-age=0` typically makes the response immediately stale for reuse, yet it can still be **stored** and revalidated. `no-store` is what forbids HTTP caches from storing.

### 17.19. `no-cache` with `Expires` One Hour Ahead

Response `no-cache`, `Expires=Date+1h`. A proxy looks at `Expires` and serves a fresh HIT without validating.

**Analysis:** Wrong. `no-cache` mandates successful validation before reuse even when another freshness lifetime remains positive.

### 17.20. Stale `must-revalidate` When Origin Errors

Response `max-age=60` is 120 seconds old with `must-revalidate`; origin loses connectivity.

**Analysis:** Never serve the unvalidated stale body. Return an appropriate error instead of a cached `200`, even if the client sent `max-stale`.

### 17.21. Cached Response Leaks Token Despite Accurate TTL Calculation

Shared CDN has `Age=10`, `s-maxage=300`, and user A's body; CDN returns it to B due to a flawed cache key.

**Analysis:** This is a **cross-user cache leak**. Accurate freshness math cannot replace authentication; bypass/purge, investigate, and configure `private`/`no-store`, keys, and authorization properly.

### 17.22. Assuming `Set-Cookie` Prevents Caching by Default

Origin serves a public page with `Set-Cookie`. The team relies on one CDN's default behavior to guarantee no shared cache ever stores it.

**Analysis:** HTTP has no universal prohibition triggered solely by `Set-Cookie`; vendor defaults vary. If session/body data is sensitive, use explicit response policies and test actual edge behavior.

### 17.23. CDN Shield Fresh, Browser Stale

Shield has `s-maxage=600`, while browser receives `Age=90` with `max-age=60`.

**Analysis:** Browser needs validation, yet the upstream shield can answer the conditional request under HTTP rules **without hitting the origin**. Measure per hop.

### 17.24. HTTP/3 Speed Mistaken for a Cached Response

Client uses QUIC/HTTP/3 with low TTFB; operations claims `Age` must be 0 and it was a CDN HIT.

**Analysis:** Transport latency and response age are independent. HTTP/3 does not change `Date`/`Age`/`Expires` semantics; check telemetry at the right layer.

### 17.25. Browser Switches Accounts While Keeping Private Cache

User A logs out, user B logs into the same browser profile. Profile endpoint had `Cache-Control: private, max-age=300`.

**Analysis:** `private` blocks shared storage yet does not wipe browser/app state upon logout. Identity transitions must be handled explicitly; sensitive data typically needs `no-store`, session clearing, and proper authorization.

### 17.26. Optimizing Hit Ratio Only by Increasing `Expires`

Product extends `Expires` from 5 minutes to one day even though product prices change frequently.

**Analysis:** This boosts HITs while creating prolonged business staleness. Define stale tolerance, invalidation, validator strategy, and verify prices at checkout. Hit ratio is never the sole objective.

## 18. Self-Check Questions and Answers

### Question 1. Does `Date` in an HTTP response mean the database row was updated at that time?

**No.** `Date` belongs to the HTTP message, not directly to when the underlying source data was updated.

### Question 2. Is `Age: 90` 90 milliseconds or 90 seconds?

**90 seconds.** `Age` is a duration in seconds.

### Question 3. Does `Expires` hold a TTL in seconds or an HTTP-date timestamp?

**An absolute HTTP-date.** When applicable, lifetime is typically calculated as `max(0, Expires − Date)`.

### Question 4. If `Date=09:00` and `Expires=09:05`, what is the lifetime from `Expires`?

300 seconds (5 minutes), assuming `Expires` is valid and no higher-priority directive applies.

### Question 5. If `Date=09:00` and `Expires=08:59`, must the cache delete the stored body right away?

**No.** Lifetime from `Expires` is 0, making the entry stale. It can still be stored for revalidation if storage eligibility allows.

### Question 6. A response has both `max-age=60` and `Expires=Date+600`; which takes precedence?

`max-age=60` when applicable, giving a 60-second lifetime rather than 600.

### Question 7. A shared cache sees `s-maxage=300` and `max-age=60`; which does it use?

The shared cache uses `s-maxage=300` when valid/applicable; browser/private caches use `max-age=60`.

### Question 8. With `Age: 90` and `max-age=60`, is the response fresh at the browser?

**No** by age freshness; current age is typically at least ~90 seconds, already exceeding 60.

### Question 9. If `Age: 0` is present, is the request guaranteed to be a MISS from the origin?

**No.** The entry may have just been stored or its age rounded to whole-second resolution. Cache telemetry is needed.

### Question 10. If `Age` is absent, is it certain no proxy/CDN exists?

**No.** Absence of the header is not conclusive evidence about the cache path.

### Question 11. Is `corrected_initial_age` calculated by summing `apparent_age` and `corrected_age_value`?

**No.** Take **`max(apparent_age, corrected_age_value)`**, then add `resident_time` to obtain `current_age`.

### Question 12. Why is `response_delay` needed?

The response can spend time in transit from upstream; `corrected_age_value = Age + response_delay` prevents underestimating response age.

### Question 13. If `Date` lies in the future, can `apparent_age` be negative?

**Not under the formula.** Use `max(0, response_time − date_value)`.

### Question 14. When is a response stale under the age formula?

When `current_age >= freshness_lifetime`.

### Question 15. If lifetime is 120 s and current age is 100 s, what is remaining freshness?

20 seconds, before considering request directives and other constraints.

### Question 16. If a response has `no-cache` and a future `Expires`, can it be served as a fresh HIT without validation?

**No.** `no-cache` mandates successful validation before reuse, even when the lifetime from `Expires` remains positive.

### Question 17. If a response has `no-store` and low `Age`, may a cache store it?

**No.** `no-store` forbids HTTP caches from storing; low age never overrides a storage prohibition.

### Question 18. Does `must-revalidate` force validation while the response is still fresh?

**Not by itself.** It forbids reusing a stale response without successful validation. Request `no-cache` or another rule can still force validation while fresh.

### Question 19. Does request `max-stale=60` override response `must-revalidate`?

**No.** Client stale tolerance does not override explicit stale prohibitions.

### Question 20. Does `ETag` automatically set a 60-second freshness lifetime?

**No.** `ETag` is a representation validator, not a TTL.

### Question 21. Does `304 Not Modified` carry a new JSON body?

**No.** The cache must hold a matching stored body and update metadata properly before using it.

### Question 22. The browser sees `200` while origin logs show `304` — is that a contradiction?

**No.** A CDN can receive `304` from the origin and return the `200` stored body to the browser; they are two separate exchanges.

### Question 23. Is `Expires: tomorrow` valid?

**No.** It is not an HTTP-date. An invalid `Expires` must not be interpreted intuitively as a positive TTL.

### Question 24. Does missing `Expires` mean the response is uncacheable?

**No.** It may use `max-age`/`s-maxage` or heuristic freshness where permitted, while storage still depends on other conditions.

### Question 25. Can a response that is fresh by age still be unusable for reuse?

**Yes.** `Vary` mismatch, `no-cache`, request `no-cache`, `Authorization` scope, or `no-store` can all prevent reuse.

### Question 26. Browser receives `Age: 90` with `max-age=60`, CDN sees `Age: 90` with `s-maxage=300` — outcome?

Browser is stale; CDN can stay fresh by age if shared caching and other conditions permit.

### Question 27. Why not use `now − Date` as the entire `current_age` in a multi-hop CDN?

Because upstream `Age`, network delay, and cache resident time can indicate a different age; the HTTP age algorithm combines multiple signals to take a safe corrected age.

### Question 28. Does a fresh `Date` guarantee product prices come from newly updated data?

**No.** The origin could be building a new response from stale Redis, replicas, or application caches.

### Question 29. Does HTTP/3 change how `Age` is calculated?

**No.** `Date`/`Age`/`Expires` keep their HTTP semantics regardless of QUIC/HTTP/3 transport.

### Question 30. Why separate `fresh HIT` from `revalidated 304`?

A fresh HIT can avoid any upstream exchange completely; a `304` revalidation still incurs an upstream request/response round-trip while saving body bytes. Both optimizations have different cost profiles.

## 19. Implementation, Testing, and Diagnostic Checklists

### 19.1. Before Emitting `Date` and `Expires`

1. **Clock:** Is the origin using accurate/synchronized time? Are time zones converted properly to HTTP-date/GMT?
2. **HTTP-date format:** Are you using a standard formatter rather than an arbitrary locale date string?
3. **Date semantics:** Does `Date` reflect message origination time rather than DB `updated_at`?
4. **Expires policy:** Is it derived from business tolerance rather than solely chasing hit ratio?
5. **Relative lifetime:** Do higher-priority `max-age`/`s-maxage` directives exist?
6. **Invalid dates:** Could legacy code emit `Expires: 0` or invalid strings?
7. **Public vs. private:** Does the response hold user/tenant data? Is shared storage permitted?
8. **Validators:** Do `ETag`/`Last-Modified` change whenever the selected representation changes?
9. **Release/invalidation:** Are URL versioning or purges ready for long TTLs?
10. **Testing:** Have actual response headers been verified against expected timestamps on origin/staging?

### 19.2. When Building an HTTP Caching Layer

1. Parse `Date` and `Expires` using a proper HTTP-date library, preserving UTC/epoch timestamps.
2. Read response `Age` in seconds; never interpret it as milliseconds.
3. Record accurate `request_time`/`response_time` at the cache under consideration.
4. Compute `apparent_age`, `response_delay`, `corrected_age_value`, `corrected_initial_age`, and `resident_time`.
5. Compute `current_age` without resetting to 0 upon receipt from an upstream cache.
6. Select lifetime by shared `s-maxage` → `max-age` → `Expires` → heuristic when permitted.
7. If `Expires` is invalid, never fabricate positive heuristic freshness by ignoring the field.
8. Check freshness with `current_age < freshness_lifetime`.
9. Enforce `Cache-Control: no-cache`, `must-revalidate`, `no-store`, request directives, and stale rules.
10. Check method + target URI + `Vary` before reusing any stored entry.
11. Ensure `Authorization`/tenant/session scope and cache keys never leak data.
12. When returning a stored response, emit an updated `Age` reflecting accurate age per HTTP rules.
13. Upon receiving `304`, merge metadata into the exact stored representation and recalculate freshness/age.
14. Handle weak/strong ETags, `Last-Modified`, `206`/Range, and `HEAD` per protocol.
15. Measure clock skew, rounding/precision, and invalid/future `Date` values.
16. Test skewed origin clocks, chained caches, and revalidation errors thoroughly.
17. Never build a production shared cache as a naive `Map<URL, Response>` bypassing protocol rules.

### 19.3. When Investigating a Suspected Stale Response Bug

1. Pinpoint the exact **cache tier** returning the response (browser, edge, shield, proxy).
2. Capture the **previously stored** response policy, not just the latest origin policy.
3. Record `Date`, `Age`, `Expires`, `max-age`, and `s-maxage`.
4. Record request `Cache-Control`, `If-None-Match`, and `Vary` context.
5. Compute `freshness_lifetime` for the **current tier**.
6. Compute `current_age` including upstream `Age` and resident time.
7. Determine fresh/stale by age, then apply reuse restrictions.
8. If `304`, check matching stored body/ETag and metadata update behavior.
9. If origin returns `503`/timeout, check whether `must-revalidate`/`no-cache` forbids stale reuse.
10. If it was a browser local HIT, do not confuse it with a CDN HIT.
11. If status `200` still holds old data, inspect application/Redis/DB freshness.
12. If user-specific data was shared-cached, **prioritize security: bypass/purge and investigate impact**.

### 19.4. Staging Test Matrix

| Test | Simulated Input | What to Verify |
| --- | --- | --- |
| Fresh Expires | Date 09:00, Expires 09:02, Age 30 | Lifetime 120, potentially fresh |
| Stale Expires | Date 09:00, Expires 09:02, Age 150 | Stale |
| Max-age override | Date 09:00, Expires 10:00, max-age 30 | Lifetime 30 |
| Shared override | max-age 30, s-maxage 180, Age 90 | Private stale, shared fresh |
| Future Date | Date > response_time | Non-negative `apparent_age` |
| Large upstream age | Age > response_time − Date | `corrected_initial_age` uses `Age + delay` |
| Network delay | `response_delay` 0.5 s | Corrected age accounts for delay |
| Invalid Expires | Expires not an HTTP-date | No positive freshness from invalid date |
| Negative Expires | Expires < Date | Lifetime 0 |
| Response no-cache | max-age 3600, no-cache | Must validate before reuse |
| Response no-store | Future Expires, no-store | Must not store |
| Request no-cache | Stored entry still fresh | Must still validate before reuse |
| Request min-fresh | 10 s remaining, min-fresh 30 | Entry does not satisfy request |
| Request max-stale | Stale 20 s, no prohibition | May serve stale if rules allow |
| Must-revalidate | Stale, origin timeout | Must not serve prohibited stale |
| 304 update | Stored entry + matching validator | Metadata updates exact body |
| Vary mismatch | vi vs. en | Never serve wrong variant |
| Auth scopes | User A vs. user B | Zero cross-user response reuse |
| HTTP/3 | Same response over h3 | Semantics unchanged |
| Cached 404 | Resource newly created | Proper negative cache policy |

### 19.5. Policy Quick Reference

| Goal | Configuration Direction | Note |
| --- | --- | --- |
| Public versioned asset in URL | `public`, long `max-age`, `immutable` when appropriate | Change URL when bytes change |
| Public content fresh within 1 min | `public, max-age=60` + validator | Accepts business staleness within TTL |
| Short browser, long CDN | `max-age=30, s-maxage=300` | Age accumulates; TTL does not reset |
| TTL via absolute HTTP-date | Valid `Date` and `Expires` | `Cache-Control` takes priority if present |
| Verify on every reuse | `no-cache` + ETag/`Last-Modified` | Body may still be stored |
| Do not store HTTP response | `no-store` | Does not remove logs/app state |
| No stale reuse when origin is down | `must-revalidate` after explicit TTL | May return error if validation fails |
| Public content allowing stale-on-error | Consistent stale extensions when permitted | Never overrides explicit prohibition |
| User profile | `private` or `no-store` by sensitivity | Logout/tenant isolation |
| Requires read-your-writes | Contracted invalidation/validation | TTL and `Date` do not guarantee DB freshness |

## 20. Summary: Freshness Depends on **Age** and **Lifetime**, Never One Header Alone

Three critical questions:

1. **What does `Date` tell you?** An HTTP-date marking when the message was generated; it is **not** when the CDN/browser just received the body and does not prove database data is latest.
2. **What does `Age` tell you?** Estimated response age in **seconds**, including time spent in upstream cache hops. Downstream caches must never treat an already-aged response as brand new.
3. **What does `Expires` tell you?** An absolute deadline establishing freshness lifetime **when applicable**, overridden whenever matching `s-maxage`/`max-age` exist.

Reference formulas:

```text
freshness_lifetime:
    shared cache + s-maxage → s-maxage
    otherwise max-age      → max-age
    otherwise Expires      → max(0, Expires - Date)
    otherwise heuristic    → only when permitted by HTTP

apparent_age          = max(0, response_time - Date)
response_delay        = response_time - request_time
corrected_age_value   = Age + response_delay
corrected_initial_age = max(apparent_age, corrected_age_value)
resident_time         = now - response_time
current_age           = corrected_initial_age + resident_time

fresh by age <=> current_age < freshness_lifetime
remaining    = freshness_lifetime - current_age
```

When `Age`/`Date`/timing data is missing or skewed, **never declare the response has a brand-new TTL**. Check cache logs, metadata, clock synchronization, and tier responsibility. These formulas form the age foundation of HTTP caching; production implementations must honor all standard boundary cases.

Principles never to forget:

- **`Age` is not latency**; `Age: 120` means ~120 seconds old, not 120 ms TTFB.
- **`Expires` is an absolute HTTP-date**; an invalid `Expires` must never be "guessed" into the future.
- **`Cache-Control` takes precedence** in setting freshness lifetime; CDN `s-maxage` and browser `max-age` can yield different outcomes.
- **Fresh does not mean unconditionally reusable**; method/URI/`Vary` matching, `no-cache`, request directives, authorization, and storage scope still apply.
- **Stale does not mean deleted**; caches can hold bodies for revalidation via `ETag`/`Last-Modified`.
- **`304` carries no new JSON body**; it validates a matching stored representation and updates its metadata.
- **`no-store` forbids HTTP storage**, while `must-revalidate` forbids unvalidated stale reuse; directives cannot be swapped casually.
- **Clock skew and multi-hop caches affect age**; never reset `Age` or double-count `Age + (now − Date)`.
- **HTTP/1.1, HTTP/2, and HTTP/3 share identical HTTP caching semantics**; transport/connection reuse is not a response cache hit.
- **A fresh HTTP response does not guarantee fresh business data** if application/Redis/DB replicas are stale.
- **Security outranks hit ratio**; responses carrying user/tenant data must never be shared-cached simply because lifetime remains positive.

When reading any cached response, ask in order: **"Am I looking at a browser or shared cache?", "Does the applicable lifetime come from `s-maxage`, `max-age`, `Expires`, or heuristic?", "How much `current_age` has accumulated across hops?", "Does the response match and remain permitted for reuse on this request?"**. Answering all four systematically is the foundation for analyzing **`Date`, `Age`, and `Expires` in freshness calculation** while keeping HTTP request–response communication semantically sound.
