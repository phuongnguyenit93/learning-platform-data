# Distinguishing no-cache from no-store

An API returns JSON data. One developer wants the data **always checked again before being used**, yet still wants to save bandwidth when content is unchanged. Another wants **no HTTP cache whatsoever to store the response** because it holds sensitive information. Those two goals are completely different — even though in everyday speech both get mistakenly called “turning off cache.”

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v3"
Content-Type: application/json

{"version":3,"items":[]}
```

With this response, an HTTP cache **may store** the body and metadata. However, before **using the stored response to answer another request**, it must **revalidate successfully**. If the representation is unchanged, a `304 Not Modified` response allows the cache to reuse the old body without re-downloading the JSON.

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accessToken":"demo-only"}
```

With the second response, a compliant HTTP cache **must not store** the response for reuse. There is no valid stored body to “check again and keep using.” `no-store` does not mean the backend cannot save data to a database, nor does it guarantee bytes will not appear in logs, memory, or other storage mechanisms.

**Core message: `no-cache` = storable, yet must validate before reuse; `no-store` = must not be stored in HTTP caches.** The naming is misleading because `no-cache` does **not** mean “do not store.”

This lesson belongs to the **Caching** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The module scope covers the full HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections; practicing caching, redirects, content negotiation, and transport errors for semantically accurate client–server communication. This lesson focuses directly on **“Distinguishing no-cache from no-store.”**

## 1. Learning objectives and key vocabulary

After this lesson, you can:

1. Explain the difference between **storage** and **reuse** of an HTTP response.
2. Read `Cache-Control: no-cache` and `Cache-Control: no-store` accurately **on responses**, and distinguish both directives **on requests**.
3. Understand why a `no-cache` response can still create a stored entry and why `ETag`/`304` avoids re-downloading the body.
4. Distinguish `no-cache` from `max-age=0`, `must-revalidate`, `private`, and `no-store`.
5. Choose policies for public JSON, user profiles, account balances, logins, static assets, and personalized HTML.
6. Predict behavior of browser/private caches, CDN/shared caches, and proxies when online, offline, and when revalidation fails.
7. Verify behavior via `curl`, Browser DevTools, Java HttpServer, and Java HttpClient without inferring a cache HIT solely from status `200` or `304`.
8. Identify cross-user leak risks, stale data, and the real-world security limits of HTTP cache directives.

### 1.1. Four terms not to confuse

| Term | Question it answers | Example |
| --- | --- | --- |
| **Store** | May the cache retain this response? | `no-store` forbids storing |
| **Select / match** | Which stored response fits the new request? | Method + URI + `Vary` |
| **Reuse** | May the selected stored response be used immediately? | `no-cache` forces validation before reuse |
| **Revalidate** | Is the stored representation still valid? | Conditional GET + `304` |

To reuse successfully, **all applicable constraints** must pass, not merely finding an entry with the same URL. A `no-cache` response can be stored yet **not reusable** for a new request without validation. A `no-store` response must not create a stored HTTP entry at all.

### 1.2. Short model: two distinct branches

```mermaid
flowchart TD
    O["Origin returns HTTP response"] --> D{"Response Cache-Control?"}
    D -- "no-store" --> N["Do not store in HTTP cache"]
    D -- "no-cache" --> S["May store status, headers, body, validator"]
    S --> R["A new GET arrives"]
    R --> M{"Matching URI, method, Vary, and scope?"}
    M -- "No" --> F["Fetch like cache MISS"]
    M -- "Yes" --> V["Mandatory revalidation before reuse"]
    V --> C{"Validation result?"}
    C -- "Valid 304" --> U["Update metadata; use stored body"]
    C -- "New 200" --> W["Use new response; re-evaluate storing"]
    C -- "Error/failure" --> X["Do not serve old copy against no-cache"]
```

The diagram depicts the principle; a cache may still decline storing `no-cache` due to method/status, `private`, `Authorization`, quota, or policy. `304` is only useful if a **matching stored response** exists.

### 1.3. One-minute distinction table

| Aspect | Response `no-cache` | Response `no-store` |
| --- | --- | --- |
| May create stored HTTP entry? | **May**, if other conditions allow | **Must not** |
| May retain body + ETag? | May | Must not store for reuse |
| Reusable directly on a new request? | **No**, before successful validation | No valid stored body to reuse |
| Can save body bytes via `304`? | **Yes**, with matching stored body | Not via HTTP body stored from this exchange |
| Does remaining `max-age` freshness change the requirement? | No; still must validate | No; still must not store |
| Browser/private HTTP cache | May store, must validate | Do not store |
| CDN/shared HTTP cache | May store if eligible, must validate | Do not store |
| When upstream is offline | Must not reuse unvalidated copy | Must not use response forbidden from storage |
| Prevents logs, screenshots, JavaScript state? | No | **Also no** |
| Typical goal | Prioritize up-to-date data while keeping conditional reuse | Keep sensitive data out of HTTP caches |

**The word “may” is critical.** `no-cache` does not force browser/CDN to store. Likewise, `no-store` does not forbid the server from processing requests or returning normal `200` responses.

## 2. `no-cache` on responses: storable, yet must revalidate

### 2.1. Reading a response accurately

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json

```

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, no-cache
ETag: "catalog-v7"
Content-Type: application/json; charset=utf-8

{"revision":7}
```

An eligible HTTP cache can store the representation. Yet when the next matching GET arrives, `no-cache` requires **successful validation before using the stored response**. This holds **even if the entry appears fresh under another freshness directive**.

The path can be:

1. First time: origin sends `200` and body.
2. Cache stores body, metadata, and `ETag: "catalog-v7"`.
3. Next time: cache sends a conditional request `If-None-Match: "catalog-v7"` to the appropriate upstream/origin for validation.
4. If origin confirms the representation is unchanged via a valid `304`, cache updates metadata and can use the **stored body**.
5. If origin returns a new `200`, cache processes the new representation and must re-evaluate storage conditions.
6. If validation fails, **never return the old body** as though it were validated.

### 2.2. Why does the name “no-cache” not mean “do not store”?

In `no-cache`, the meaning is do not **reuse a stored response while skipping validation**, rather than forbidding storage. That enables a particularly useful model:

- Network latency to send the validation request still exists.
- Origin/upstream cache still processes a conditional request.
- If the body has not changed, the entire HTML/JSON/image bytes do not have to be retransmitted.
- If the body changed, the client receives the new representation.
- For very large, infrequently changing responses, **bandwidth** savings can be substantial.
- For tiny responses, RTT/CPU for revalidation can still account for most latency.

**`no-cache` prioritizes freshness verification over avoiding network requests.** It is not how to make a browser offline-friendly while obeying HTTP cache semantics when upstream cannot validate.

### 2.3. `no-cache` can combine with `private`

```http
Cache-Control: private, no-cache
ETag: "profile-v13"
```

The two directives **do not conflict**:

- `private`: shared caches must not store the full response; browser/private caches may store if eligible.
- `no-cache`: a private cache that stored it still must validate before reuse.

This can suit a user profile **not sensitive enough to ban local HTTP storage**, yet requiring validation on reuse. For password reset tokens, session credentials, sensitive balances, or APIs that simply need the latest result without browser cache retention, consider `no-store`.

### 2.4. `no-cache` can combine with `public`, provided it is genuinely public-safe

```http
Cache-Control: public, no-cache
ETag: "news-v42"
```

A shared CDN can store if other conditions hold, yet **must validate before reuse**. Thus `public, no-cache` does not cut **origin request counts** as sharply as fresh HITs with positive `max-age`; it can save **origin body bytes** when upstream frequently replies `304`.

Never put `public` on per-user/tenant data just because `no-cache` is present. A CDN storing User A's response with broken validation/cache-key logic can still leak data; **revalidation is not authorization**.

### 2.5. Do not treat `ETag` as mandatory for `no-cache`

A `no-cache` response does not have to carry `ETag` or `Last-Modified`. A cache can still store when appropriate, yet without a usable validator, revalidation may need to **fetch a new full representation**, typically `200`. Never guess “same GET URI means content is unchanged.”

`ETag` makes **validation efficient**; it does not define `max-age`, grant shared-caching permission, or prove a body is safe for other users.

## 3. `no-store` on responses: must not be stored in HTTP caches

### 3.1. Storage semantics

```http
GET /v1/account/balance HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-token-a

```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json; charset=utf-8

{"balance":"100000","currency":"VND"}
```

A compliant HTTP cache must not store this response, or use it to satisfy a later request. Under response `no-store` semantics, the cache should also not store the associated request part of that exchange as cache storage.

This applies to:

- Browser/private HTTP caches.
- Shared CDNs/forward proxies/reverse proxies **when acting as HTTP caches**.
- Intermediate HTTP cache tiers between client and origin obeying the directive.

`no-store` does not mean **do not display** the response; the browser still receives and processes the body per protocol, and Java/JavaScript applications can still read the returned data.

### 3.2. Why does `no-store` fit sensitive data?

If a response contains access tokens, one-time codes, personal financial balances, or authorization decisions, keeping a stored response in browser/CDN can:

- Expose data when switching accounts in the same browser profile.
- Create shared-cache leak risk if the CDN is misconfigured.
- Cause clients to reuse old authorization outcomes after permissions changed.
- Extend the lifetime of secret-bearing responses on local disk.

`no-store` narrows one specific risk: **HTTP response caching storage**. Real-world security still requires HTTPS/TLS, authentication, authorization, CSRF/session security where applicable, log redaction, application state cleanup, and storage protections.

### 3.3. `no-store` is not synonymous with “erase all copies”

**Do not infer** from `no-store` that:

- The response never entered RAM/socket buffers.
- JavaScript variables, Redux stores, custom service worker code, or application databases cannot contain the data.
- Logs, analytics, error reporting, crash dumps, and automatic backups lack the data.
- Browser history, bfcache, screenshots, or UI snapshots are guaranteed deleted.
- HTTPS/TLS is enabled, the token is valid, or the API verified permissions.
- A non-compliant or compromised HTTP cache will definitely respect the directive.
- Stored entries from **older responses prior to the policy change** are wiped on every device.

`no-store` is a **rule for compliant HTTP caches**; it is not a remote deletion API, encryption guarantee, or system-wide data-retention policy.

### 3.4. Presence of ETag does not make `no-store` cacheable

```http
HTTP/1.1 200 OK
Cache-Control: no-store
ETag: "balance-v5"
Content-Type: application/json

{"balance":"demo"}
```

Even with ETag, an HTTP cache must not store this response as a stored entry for later reuse. ETag is a **validator**, with no authority to override `no-store`.

An application can send conditional requests on its own under suitable API conditions, yet without a valid stored body in an HTTP cache, `304` **does not reconstruct JSON by itself**. When wanting clients to always get a full body, design request/conditional handling cleanly rather than firing a random `If-None-Match`.

### 3.5. Avoid combining `no-store` with opposing directives

```http
Cache-Control: public, max-age=3600, no-store
```

`no-store` still forbids storage. `public` and `max-age` cannot legitimize a prohibited cached entry. This header is **contradictory in intent**, easily misleading developers/caches; fix the server to emit unambiguous policy.

If data must not be stored, a clear policy suffices:

```http
Cache-Control: no-store
```

Other security headers may be added per app requirements, without tacking on a long TTL “just in case” to the same response.

## 4. In requests: `no-cache` and `no-store` are directives from the client

The same directive names can appear **in requests** or **in responses**, yet must not be read identically in both directions. Request headers express client instructions **to HTTP caches handling that exchange**; response headers are policy about the response from its source.

### 4.1. Request `Cache-Control: no-cache`

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache
Accept: application/json

```

Request `no-cache` instructs caches **not to use a stored response to satisfy this request without successful revalidation**. Even if the cache holds a fresh body with `max-age=600`, it must honor this revalidation requirement.

**It does not mean:**

- Deleting existing stored entries.
- Forbidding storing the new exchange's response if other conditions allow.
- Forcing the origin to emit response `Cache-Control: no-cache`.
- Forcing re-downloading the **entire** body every time.
- Forcing every later request from other users to revalidate as well.

This mechanism is useful when a client wants refreshed data while still letting caching layers use conditional validation.

### 4.2. Request `Cache-Control: no-store`

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store

```

Request `no-store` instructs caches **not to store any part of this exchange's request or response** under HTTP semantics. Distinguish carefully:

- It does not rewrite `Cache-Control` in the origin's response.
- It is not a purge command for existing stored entries of the same URI.
- It does not declare the resource private-only from now on.
- It does not stop an application itself from writing data to logs/DB.
- It is not the sole measure ensuring network privacy.

The origin response may still legitimately be:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120

{"catalog":"demo"}
```

What matters is that **the cache processing the request** honors request `no-store` for that exchange, not that the origin must change its header.

### 4.3. Four request/response combinations

| Request Cache-Control | Response Cache-Control | How a compliant HTTP cache interprets it |
| --- | --- | --- |
| Absent | `no-cache` | May store response, yet must validate before reuse |
| Absent | `no-store` | Must not store this response |
| `no-cache` | `public, max-age=600` | This request cannot be answered by an **unvalidated** stored response; new response may be stored if eligible |
| `no-store` | `public, max-age=600` | Do not store request/response **of this exchange**, even though response policy says public |
| `no-cache` | `no-cache` | May store if eligible; reuse needs successful validation |
| `no-store` | `no-store` | Must not store exchange/response |
| `no-cache` | `no-store` | Request forces validation if considering a stored response; this response must not be stored |
| `no-store` | `no-cache` | Do not store this exchange; response `no-cache` does not lift request constraint |

**Note:** A real cache still evaluates method, status, `Authorization`, URI/`Vary`, storage scope, response freshness, and other constraints. The table focuses on how the two directives differ.

### 4.4. Who has authority to issue which directives?

- **Client** sends `Cache-Control` in the request to influence how a cache handles that request.
- **Origin/response source** sends `Cache-Control` in the response to dictate permitted storing and reuse for the response.
- **CDN/proxy** must obey HTTP caching rules; if vendor overrides exist, evaluate compatibility and safety.
- **Server application** must not rely on client request `no-store` in place of response `no-store` when wanting all clients/caches not to store sensitive resources.

A malicious client cannot turn a private response public by sending:

```http
Cache-Control: public
```

in the request. `public` has response-directive semantics; servers and caches must never treat a request-supplied header as authoritative data classification.

## 5. Revalidation: the mechanism that makes `no-cache` useful

### 5.1. Timeline when content is unchanged

Suppose the origin returns a 200 KB JSON body with an ETag and `no-cache` response:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "catalog-v8"
Content-Type: application/json

...200 KB JSON...
```

The cache can store the body. The next matching request arrives:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v8"

```

If the representation remains equivalent per the condition:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v8"
Date: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: public, no-cache

```

`304` **carries no new response content**. The cache updates metadata per HTTP rules and can reuse **the stored 200 KB body** to satisfy the request. On the next use, since `no-cache` still applies, it must revalidate before reuse again.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as HTTP cache
    participant O as Origin
    B->>C: GET /catalog
    C->>O: MISS: GET /catalog
    O-->>C: 200 + no-cache + ETag v8 + body
    C-->>B: 200 + body
    Note over C: May keep body + ETag
    B->>C: Next GET /catalog
    C->>O: GET + If-None-Match v8
    O-->>C: 304 Not Modified
    Note over C: Validation succeeded
    C-->>B: 200 + matching stored body
```

The diagram shows an intermediate cache and a browser lacking its own stored copy on the second request; downstream status can differ in real architectures. If the browser itself holds the cached body, it can also receive `304` directly and use its local body.

### 5.2. If the origin updated the representation

Old stored body and ETag:

```text
body: {"revision":8}
ETag: "catalog-v8"
```

Origin updates content to revision 9. A conditional GET with ETag v8 will not be confirmed as “not modified”; origin can return:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "catalog-v9"
Content-Type: application/json

{"revision":9}
```

The cache must **re-evaluate storage eligibility for the new response**, replacing/updating the stored response per implementation rather than reusing v8 just because the URI matches.

### 5.3. `ETag` is not a TTL or cache key

`ETag` describes a **representation validator**; it does not set freshness lifetime or replace the primary cache key. Selecting a stored response still requires method/target URI and request headers listed in `Vary`.

For example, the origin has:

```http
Vary: Accept-Language
ETag: "catalog-vi-v8"
Content-Language: vi
```

An `Accept-Language: en` request needs an appropriate en representation. Never use the vi variant's ETag to treat en as certainly unchanged. If the server transforms gzip/br/identity, validator management for coded representations must also follow accurate semantics.

### 5.4. Weak and strong ETags

Two forms:

```http
ETag: "product-v5"
ETag: W/"product-v5"
```

The first line illustrates a strong ETag, the second a weak ETag; **they are two separate response examples, not an instruction for a server to emit two ETag fields at once**.

In HTTP conditional GET/HEAD, `If-None-Match` uses weak comparison per rules. Scenarios requiring stronger byte identity, such as `If-Range` with partial content, must be careful with weak validators. Never use `W/"..."` to conclude two byte streams are byte-for-byte identical.

### 5.5. `Last-Modified` and `If-Modified-Since`

Without an ETag, origin can emit:

```http
Last-Modified: Sun, 29 Nov 2026 08:30:00 GMT
Cache-Control: public, no-cache
```

The cache can send:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:30:00 GMT

```

If the server evaluates the representation as unchanged, it can return `304`. Yet `Last-Modified` usually has second-level precision and can struggle to distinguish rapid updates; the server must maintain validators consistent with data.

If a request carries both `If-None-Match` and `If-Modified-Since`, **HTTP defines precedence**; servers must not combine both conditions arbitrarily.

### 5.6. A `304` carries no JSON for the client to parse

You can run:

```bash
curl -i -H 'If-None-Match: "catalog-v8"' \
  https://example.com/v1/catalog
```

`example.com/v1/catalog` is an illustrative URI, with no guarantee this endpoint exists. If `304` returns, `curl` **does not hold the old body** from a persistent HTTP response cache. A cache/client application that stored a valid prior body is required to reconstruct the representation.

**Never call `response.body()` on a `304` and parse JSON.** With status 304, the body is not a new empty JSON document; it has no response content.

### 5.7. Failed validation and stale bodies

If a cache holds a `no-cache` response and the origin is unreachable, **it must not serve the unvalidated body as a normal response just because it sits on disk**. That is why `no-cache` suits freshness-first needs while **reducing offline usability** unless the app has a separate contract outside the HTTP cache.

If a product wants to display “Last viewed copy — offline,” design dedicated application/offline storage clearly labeled for staleness, yet **never call that valid `no-cache` reuse in the HTTP cache**.

## 6. Freshness directives: `max-age=0` is not a synonym

### 6.1. Response `max-age=0`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=0
ETag: "catalog-v8"

{"revision":8}
```

`max-age=0` sets **freshness lifetime to 0 seconds**. A cache can still store the response; since current age on later reuse is usually >= 0, the entry is normally stale and needs validation/fetch per conditions. Yet semantically it is **not identical to `no-cache`**:

- `max-age=0` is an **age/freshness condition**, not an unconditional validation mandate regardless of age.
- `no-cache` is a **requirement to validate before reuse**, even when another freshness value makes the entry look unexpired.
- Stale-allowance scenarios and request directives carry distinct semantics.
- Never swap `max-age=0` blindly for `no-cache` without checking which behavior the system requires.

### 6.2. Response `no-cache, max-age=600`

```http
Cache-Control: public, no-cache, max-age=600
```

It carries 600-second freshness metadata, yet `no-cache` **still mandates successful validation before reuse**. There is no hard syntax conflict, yet if the goal was “serve immediately for 10 minutes without asking origin,” this config **fails the goal**.

### 6.3. Response `no-store, max-age=600`

```http
Cache-Control: no-store, max-age=600
```

`no-store` **still forbids storage**, so the freshness lifetime here cannot legitimize HTTP cache storage. This is a misleading configuration and should be fixed.

### 6.4. Response `private, no-cache` vs. `private, max-age=0`

| Response policy | May browser/private store? | When attempting reuse |
| --- | --- | --- |
| `private, no-cache` | May | Successful validation **mandatory** |
| `private, max-age=0` | May | Usually stale immediately; evaluate validation/fetch and stale policies per rules |
| `private, max-age=60` | May | Can fresh HIT per current age/conditions |
| `no-store` | No | No valid stored response |

In all three `private` rows, **shared caches must not store the full response**. With `no-store`, neither private nor shared HTTP caches may store.

### 6.5. `must-revalidate` governs the *stale* state, not storage

```http
Cache-Control: public, max-age=60, must-revalidate
```

The entry can be fresh during its freshness lifetime and reused if other conditions match. Once stale, `must-revalidate` **forbids using an unvalidated body**, even if the origin errors. Unlike `no-cache`, it does not force validation while the entry **remains fresh**.

Never substitute `must-revalidate` for `private`: one controls **reuse when stale**, the other controls **storage scope**.

### 6.6. `Expires` and heuristic freshness

A response can have:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

When applicable and absent a higher-precedence freshness directive, `Expires` can yield ~120s of freshness lifetime. `max-age` takes precedence over `Expires`, and `s-maxage` takes precedence for shared caches. Yet `no-cache` **still mandates validation before reuse**; `no-store` **still forbids storage**.

Heuristic freshness applies only under HTTP-permitted conditions; **there is no default rule “every 200 is fresh for an hour”** overriding cache directives.

## 7. How do browser/private caches and CDN/shared caches differ?

### 7.1. Two storage locations, shared `no-cache`/`no-store` semantics

```mermaid
flowchart LR
    B["Browser / private HTTP cache"] --> E["CDN / shared HTTP cache"]
    E --> O["Origin server"]
    O --> D[("Data source")]
    B -. "Local body only when permitted to store" .-> B
    E -. "Shared body only when permitted to store" .-> E
```

| Response policy | Browser/private cache | CDN/shared cache |
| --- | --- | --- |
| `public, max-age=120` | May store and fresh HIT when valid | May store and fresh HIT when valid |
| `private, max-age=120` | May store and fresh HIT | **Must not store full private response** |
| `public, no-cache` | May store; must validate before reuse | May store if eligible; must validate before reuse |
| `private, no-cache` | May store; must validate before reuse | **Must not store full response** |
| `no-store` | **Do not store** | **Do not store** |
| `public, max-age=30, s-maxage=300` | Freshness per `max-age` | Freshness per `s-maxage` |

In `private, no-cache`, the two directives complement each other: one governs **which cache type may store**, the other governs **reuse**. Never infer from the word `private` that the browser guarantees deleting data upon user logout.

### 7.2. `no-cache` can still create upstream network traffic

A CDN storing `public, no-cache` may receive requests from 1,000 users. Every reuse requires appropriate validation. Therefore:

- Can save **representation body bytes** when upstream returns `304`.
- Still spends upstream requests/RTT and validator evaluation.
- Caches may implement conditional request collapsing/coalescing to prevent concurrent duplicate validations.
- Performance differs from `public, max-age=300`, where a fresh shared HIT avoids the origin exchange entirely.

Using `no-cache` on a huge, rarely changing public asset **is not inherently wrong**, yet measure `304` ratio/bytes saved and RTT against whether a short freshness window is acceptable.

### 7.3. `no-store` can increase network/origin cost

If `GET /me` carries `no-store`, whenever the browser genuinely makes an HTTP GET, HTTP caches must not return a stored response for that endpoint. The CDN can still act as a reverse proxy/router with HTTP connection pooling, yet **no valid shared response HIT exists** from those `no-store` exchanges.

However, this **does not force the backend to hit the database every time**; the origin can have an application cache with proper access controls. HTTP response caching and backend data caching are two separate layers.

### 7.4. Difference when the browser already holds the body

Two `no-cache` cases:

- **Browser has stored body:** can send a conditional request, receive `304`, and render the stored body.
- **Browser lacks stored body, yet CDN has stored body:** CDN must revalidate per the `no-cache` response, and on success can return `200` with the cached body to the browser.

Two `no-store` cases:

- Compliant browser/CDN hold no HTTP stored body from the `no-store` response to reuse.
- Origin can still return a fresh `200` body on every needed request, and the browser reads/renders normally.

### 7.5. `Age` and `Date` still matter

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Cache-Control: public, no-cache, max-age=600
```

Even though the response age ~90 seconds is **less than** the 600-second freshness lifetime, `no-cache` still forces validation before reuse. `Age` is age in **seconds**, not request latency.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: no-store
```

Having `Date` still grants no permission to store. `Date` is HTTP metadata, **not cache permission**.

## 8. Browser reload, offline, service workers, and bfcache

### 8.1. Normal reload may send request `no-cache`

When a user clicks Reload, the browser may send:

```http
GET /catalog HTTP/1.1
Host: example.com
Cache-Control: no-cache

```

or other request directives/conditional headers depending on browser, version, reload type, and cache state. **Never claim every browser always sends the exact same set of headers.**

If the original response was `Cache-Control: max-age=3600` yet the browser sends request `no-cache`, the cache must evaluate the request directive and validation; it cannot say “TTL remains so return immediately without checking.”

### 8.2. Hard reload and Disable cache

Browser DevTools offers modes like “Disable cache,” hard reload, or empty cache and hard reload. Their behavior can bypass or wipe the local HTTP cache, distinct from response `Cache-Control`. Never use a hard reload to conclude a `public`/`no-cache` response is never cached.

**To observe natural HTTP caching, uncheck Disable cache** and record actual request headers, status, transferred size, and origin/cache telemetry.

### 8.3. Offline does not turn `no-cache` into `max-stale`

An HTTP cache holding a `no-cache` body that cannot reach the validation authority **must not arbitrarily serve the unvalidated body** just because the browser is offline. For `no-store` responses, the HTTP cache **must not hold the body** at all.

If an application wants offline-first UX:

- Use a dedicated feature/application storage under a clear contract.
- Display a “Last saved data” state and timestamp; avoid calling it latest data.
- Never serve permissions, authentication, or sensitive balances from a local stale copy without a safe security model.
- Review how the service worker Cache API interacts with HTTP caching and data-protection policy.
- Never assume stale extensions override `no-cache`/`no-store`.

### 8.4. Bfcache is not the HTTP response cache

The **back/forward cache** (bfcache) can preserve page state for restoration on Back/Forward navigation. That **is not the same as** the browser HTTP cache storing responses per `Cache-Control`. If UI shows an old form/profile on Back, the source may be bfcache, SPA state, or another mechanism rather than a `no-cache` violation.

`Cache-Control: no-store` can affect bfcache eligibility in some browsers/versions per current policies, yet **is not a universal guarantee** that no page is ever restored or all app data was cleared.

### 8.5. Service worker Cache API is a separate mechanism

A service worker can implement offline caching via application-facing APIs. Never confuse **service worker Cache API** with automatic HTTP caching. Service worker code and the app's data-retention/authorization policies must be tested directly; never rely on `no-store` as a single switch controlling custom storage created by app code.

If a response is sensitive, client design should **avoid intentional persistence** and clear state per session. HTTP directives are one part of policy, not a substitute for security review.

## 9. Choosing directives by business need: purpose decides

### 9.1. Decision table

| Data / scenario | Reference policy | Why |
| --- | --- | --- |
| Public JS/CSS with hashed URL, unchanging bytes | `public, max-age=31536000, immutable` | Fast fresh HITs; change URL when version changes |
| Public catalog needing fresh check every read | `public, no-cache` + ETag | Allows stored body yet forces validation |
| Public article tolerable 60s stale | `public, max-age=60` + ETag | Fresh HIT within TTL, revalidate once stale |
| Low-sensitivity profile needing check each time | `private, no-cache` + ETag | Browser may store, CDN must not, reuse must validate |
| Low-sensitivity profile allowing short local TTL | `private, max-age=30` | Browser fresh HIT when matching; requires logout handling |
| Sensitive profile, balance, one-time token | `no-store` | Keep out of HTTP caches |
| Login/logout and session-token responses | `no-store` | Avoid stored responses from auth exchanges |
| Public status page always needing fresh check | `public, no-cache` + proper validator | Validation requests still reach upstream |
| Report download permitted for one user only | `private` or `no-store` by sensitivity | Do not shared-cache full user responses |
| API POST mutation | Dedicated method/idempotency design | `no-cache` does not prevent retries from duplicating side effects |

**These are example choices, not a mandate that every product use the exact directive.** Business tolerance, privacy, storage scope, validator reliability, browser behavior, and cache vendor config govern final policy.

### 9.2. When `no-cache` is the right choice

Use `no-cache` when:

1. Content **is permitted to be stored** in one or more HTTP caches.
2. Users require **validation before using a prior copy**.
3. A reliable validator exists, e.g., an `ETag` that updates when the representation changes.
4. Conditional request latency is acceptable.
5. You want to save representation bytes when origin returns `304`.
6. Security/compliance rules do not forbid disk storage.

For instance, a public catalog changes rarely yet users expect updates to appear promptly. If data must be transaction-fresh, HTTP conditional validation alone may still lag if the origin reads a stale app cache; business consistency design is still needed.

### 9.3. When `no-store` is the right choice

Use `no-store` when:

1. Response holds tokens/secrets, sensitive financial data, or per-user info that **should not sit in HTTP caches**.
2. Local/shared storage risk outweighs caching benefits.
3. Authentication/session-bound results must avoid HTTP cache storage.
4. UX accepts new requests fetching fresh responses over the network.
5. Security controls outside HTTP caches cover logs, state, database, and network.

**`no-store` is not a system-wide strong consistency mechanism**: if origin returns old data from Redis or a lagging replica, the fresh HTTP response can still be business-stale.

### 9.4. Consider `private` before using `no-cache`

If a user profile may be private-cached yet must not be shared-cached, emit **`private`** to restrict the cache type. Using `no-cache` alone **does not stop a shared cache from storing** when other conditions permit; a `no-cache` response can still be stored by a CDN. This is a common design mistake.

```http
Cache-Control: private, no-cache
ETag: "profile-user-a-v8"
```

Avoid embedding raw PII, session tokens, or secrets into ETags/logs. ETags should stay stable per representation/version and align with how the origin manages data.

### 9.5. `no-store` does not need an ETag to be “safer”

```http
Cache-Control: no-store
ETag: "token-result-v1"
```

ETag does not make `no-store` safer. It solves no data confidentiality problems and can sometimes leak version/state metadata if poorly designed. For sensitive APIs, decide clearly whether conditional semantics are genuinely needed rather than emitting validators out of habit.

## 10. `Authorization`, Cookie, and shared caching security

### 10.1. Authenticated requests carry special shared caching constraints

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

```

A shared HTTP cache faces restrictions when handling responses to requests containing `Authorization`. Certain response directives like `public`, `s-maxage`, and `must-revalidate` can permit shared caching under HTTP-specified conditions. **Never treat them as proof that user data is safe to share.**

Dangerous configuration:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache, s-maxage=300
Content-Type: application/json

{"user":"A"}
```

`no-cache` **does not make shared storage safe**. A cache can still store an allowed response, and if selection/auth logic breaks, it can validate or serve the wrong identity. For user-specific content, prefer `private, no-cache` or `no-store` based on sensitivity.

### 10.2. Cookie and Set-Cookie do not create an implicit `no-store`

Request:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

Response:

```http
HTTP/1.1 200 OK
Set-Cookie: session=demo-a; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, no-cache

<html>Welcome user A</html>
```

This is a **risk** if the body and session header are actually per-user while a shared cache is allowed to store. Under HTTP, request `Cookie` or response `Set-Cookie` alone **does not create a universal cache ban**. Many CDN vendors apply bypass defaults, yet never rely on them in place of origin policy.

For session-specific content:

- `Cache-Control: private, no-cache` when private storage is allowed.
- `Cache-Control: no-store` when HTTP caches should not store.
- Never emit `public` just to cut origin traffic.
- Test logout, user switching, browser profile sharing, and client-side state.

### 10.3. `Vary: Cookie` does not replace access control

`Vary: Cookie` or `Vary: Authorization` can assist **secondary matching** in caches allowed to store, yet:

- Does not validate credentials.
- Does not restrict delivery solely to authenticated users.
- Does not fix broken app auth/tenant isolation.
- Does not allow `private` to be shared-cached.
- Can spawn massive variant counts and risk logging/keying raw credentials.

**Without a provably safe end-to-end authorization/cache-key design, never use a shared HTTP cache for personalized responses.**

### 10.4. Cross-user leakage via cached `304` must also be checked

Suppose a CDN stores User A's body under `/me` and another client sends a conditional request. If the implementation selects a stored response/validator without matching the proper authentication scope, it can send `304` or the wrong body to B.

**Revalidation is not authorization.** Origin and cache must evaluate HTTP conditional logic on the exact **selected representation of the current caller**. Without proven isolation, do not shared-cache per-user resources. Security tests must use **at least two identities/tenants**, not just a successful GET on one account.

### 10.5. Security limits of `no-store`

A `no-store` response can still:

- Traverse intermediate proxies as **uncached** traffic along a legitimate path.
- Be written to application logs if logging lacks redaction.
- Be persisted into Redis/separate application stores if code does so.
- Be intentionally screenshotted/copied/exported by the client.
- Be exposed by an origin authorization bug.

To protect data, combine **authentication, authorization, TLS, cookie/session security, data minimization, log redaction, and client-state hygiene** with HTTP caching policy.

## 11. Method, status, redirects, and HTTP/1.1–HTTP/3 still must be right

### 11.1. GET is the common case, not every HTTP method

| Method | Relation to `no-cache`/`no-store` |
| --- | --- |
| **GET** | Easiest to observe storing/revalidation with ETag/`304` |
| **HEAD** | Response has no content; metadata can interact with cached GET per rules |
| **POST** | Caching only under special conditions; `no-cache` does not replace idempotency |
| **PUT/DELETE** | Unsafe methods; caches must handle invalidation on suitable responses; never serve cached GET body instead of mutation |
| **PATCH** | Update semantics; a `no-cache` response does not turn PATCH into GET |
| **OPTIONS** | Own semantics; never treat every `200` from OPTIONS as a GET representation |

Same URL across request methods **does not mean the same operation**. If a client sends `POST /payments` and times out, `no-cache` does not prevent a retry from repeating the payment side effect. An **idempotency key** or dedicated transaction/retry contract is needed in the application layer.

### 11.2. Caches do not handle only status 200

Several other HTTP statuses carry caching semantics under appropriate conditions:

| HTTP status | Relation to this lesson |
| --- | --- |
| `200 OK` | May store if eligible; `no-cache` must validate before reuse |
| `204 No Content` | Has no body to parse; caching semantics evaluated separately |
| `206 Partial Content` | Partial caching/reassembly subject to strict validator/range rules |
| `301`/`308` | Redirect responses can be cached; `no-cache` forces validation before reuse |
| `304 Not Modified` | Contains no content; updates matching stored response |
| `404 Not Found` | Can be negatively cached; `no-store` avoids storing sensitive errors |
| `401`/`403` | Error bodies can expose permission info; avoid arbitrary public caching |
| `5xx` | Error/stale handling follows directives; never treat origin errors as license to ignore `no-cache` |

`1xx` informational responses like `100 Continue`/`103 Early Hints` are not final representations to store/reuse like a subsequent `200`.

### 11.3. `Pragma: no-cache` is historical compatibility, not `no-store`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Pragma: no-cache

```

`Pragma: no-cache` is a historical mechanism for HTTP/1.0 **requests**; today prefer `Cache-Control: no-cache` in HTTP/1.1+ to express a request wanting validation. Do not confuse:

- Request `Pragma: no-cache` with response `Cache-Control: no-store`.
- Response `Pragma: no-cache` with a full standard replacement for response `Cache-Control`.
- `Expires: 0` with a standard equivalent to `no-store`.

For modern APIs, **emit clear response `Cache-Control`**. If legacy compatibility is needed, test what browsers/proxies actually require rather than spraying contradictory headers.

### 11.4. HTTP/2 and HTTP/3 do not change directive meanings

HTTP/1.1 uses text request/status lines. HTTP/2 expresses messages via HEADERS/DATA with pseudo-fields like `:method`/`:status`. HTTP/3 uses QUIC streams and QPACK. **`Cache-Control: no-cache` and `no-store` keep the exact same HTTP semantics.**

HTTP/2 HPACK and HTTP/3 QPACK compress **header blocks** on the wire; they do not mean the browser/CDN cached the response body. HTTP/3 connection reuse does not permit shared-caching a `no-store` response.

### 11.5. Redirects create new requests

Origin may return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/new-path
Cache-Control: no-cache

```

A cache can store the redirect response conditionally, yet **must validate before reuse**. The client then follows `Location` with a **new request** having its own target URI and caching policy. If the redirect response changes to `no-store`, a compliant cache must not store that redirect.

Cached redirects can keep sending users to old destinations after a deploy, so TTL/validators/invalidation must be managed like other resources.

### 11.6. `no-cache` does not guarantee accuracy if origin validators are wrong

If the origin modifies JSON without updating its ETag (or mishandles `If-None-Match`) and returns `304` despite a changed body, caches can keep serving the old representation. **Validation semantics are accurate only when the origin implements them properly.**

With strong ETags, representation content coding and selected variants must align. Never reuse one strong validator across two differing byte representations without respecting content-coding semantics.

## 12. Observing with curl and DevTools without confusing policy with cache HIT

### 12.1. Reading response headers

**Linux/macOS:**

```bash
# GET: view both response headers and body.
curl -i https://example.com/

# Real HEAD, not GET hiding the body.
curl -I https://example.com/

# Measure timings and bytes (does not measure response age).
curl -sS -o /dev/null \
  -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

`example.com` is illustrative only, with no promise of `no-cache` or `no-store` in its response. For deterministic results, use the localhost lab below or an authorized test endpoint.

**`-I` sends HEAD**, so never use a HEAD response as solid proof of a GET cache HIT.

### 12.2. Sending request `no-cache`

```bash
curl -i -H 'Cache-Control: no-cache' https://example.com/
```

If a cache holds a stored entry, it must honor request `no-cache` by validating before reuse. Origin is **not forced** to return `Cache-Control: no-cache` in its response. If no caching intermediary is present, the request hits the origin like an ordinary GET.

### 12.3. Sending request `no-store`

```bash
curl -i -H 'Cache-Control: no-store' https://example.com/
```

The directive instructs caches not to store **the current exchange**, without purging prior entries. The response may still display `public` if the origin emitted it; those are two separate sides. Never conclude a CDN violated the rule just because the response header did not change.

### 12.4. Sending a conditional GET does not mean curl has an HTTP cache

```bash
curl -i -H 'If-None-Match: "catalog-v3"' \
  https://example.com/catalog
```

The server can return `304` if the resource and matching ETag exist. Yet ordinary `curl` **does not retain a persistent HTTP response cache across independent calls**. Manually sending an ETag does not prove the client ever saved JSON, does not prove a CDN HIT, and gives no full body from `304`.

### 12.5. Reading four groups of headers

| Header/observation | What it tells you | What cannot be inferred |
| --- | --- | --- |
| Response `Cache-Control: no-cache` | May store, must validate before reuse | That no copy sits in browser/CDN |
| Response `Cache-Control: no-store` | HTTP cache must not store | That no logs, JS state, or bfcache exist |
| Request `Cache-Control` | Client instruction to caches | That origin response header will change |
| `ETag` / `Last-Modified` | Validators | That cache holds a stored body or had a HIT |
| `If-None-Match` / `If-Modified-Since` | Conditional request | That client has a persistent response cache |
| `304 Not Modified` | Validation response with no content | That all hops received `304` |
| `Age` | Estimated age of response (seconds) | Latency, DB duration, or certain HIT |
| `Date` | Response metadata timestamp | Latest database state |
| `Vary` | Request fields used to select stored variants | That response is safe for all users |
| `Cache-Status` (if present) | Cache hop may report forward/hit/TTL | That all caches support/format it identically |
| Vendor `X-Cache` or equivalent | Implementation-specific cache diagnostic | Universal standard across all products |
| Browser “from memory/disk cache” | Local browser HTTP cache served it | That CDN also HIT on the same request |

### 12.6. Browser DevTools: observing differences on two endpoints

A workflow:

1. Use two public test endpoints: one emitting `no-cache` + ETag, one emitting `no-store`.
2. Open DevTools → Network, **uncheck Disable cache** so the browser can use normal caching.
3. Load the `no-cache` endpoint the first time; note response status, `ETag`, `Cache-Control`.
4. Reload; check for a conditional request and `304`, or whether origin returned full `200`.
5. Load the `no-store` endpoint; expect the browser HTTP cache not to create a valid stored entry for this response.
6. Try normal reload/hard reload; inspect how request `Cache-Control` differs.
7. If a CDN exists, check telemetry to verify whether it stored the `no-cache` response and revalidated upstream.
8. Record `Vary`, `Age`, origin logs, and response sizes; never draw conclusions from a single status.

**Different browsers can handle navigation reload, cache partitioning, and bfcache differently.** Rely on actual requests, cache logs, and policy rather than treating a few reloads as an absolute rule.

### 12.7. When testing CDN/staging

Test only against authorized origins/edges. Verify:

- Proxy never overrides `no-store` or `private`.
- `no-cache` endpoint can be stored yet every reuse validates properly.
- `no-store` endpoint produces zero shared stored entries/HITs.
- Variants under `Vary` never mix.
- Per-user/tenant responses are never wrongly shared-cached.
- Logs never record raw tokens/PII when debugging cache keys.
- Cache telemetry measures **store, HIT, revalidation, and origin offload** at the right hop.

If a shared cache ever returns User A's response to B, that is a **security incident**: prioritize disabling the route/purging and investigating rather than continuing to tune HIT ratio.

## 13. Java HttpServer Lab: two endpoints, two opposing policies

The lab runs on JDK 11+ and `com.sun.net.httpserver.HttpServer` bound to loopback `127.0.0.1:8097`. This is an **origin HTTP server**, not a browser/CDN/reverse proxy cache. The lab only emits response headers and simulates simple conditional validation.

Endpoints:

| Route | Response policy | What to observe |
| --- | --- | --- |
| `GET /catalog` | `public, no-cache` + `ETag` | HTTP cache may store, yet must revalidate before reuse |
| `GET /sensitive` | `no-store` | HTTP cache must not store response |
| `GET /profile` | `private, no-cache` + mock user ETag | Only private cache may store; must validate before reuse |
| `GET /fresh` | `public, max-age=60` | Contrast with a response carrying freshness lifetime without no-cache |
| `GET /missing` | `404` + `no-store` | Avoid negative caching of demo errors |
| Non-GET method | `405` + `no-store` | Do not confuse GET cache with unsafe methods |

**Security limits:** `Bearer demo-a` and `Bearer demo-b` are two **mock strings**, not production authentication or authorization. No TLS, identity provider, token verification, rate limits, full request/header parsing, or persistent data exist. Run on localhost only and use mock data.

### 13.1. Create `NoCacheNoStoreLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class NoCacheNoStoreLab {
    private static final AtomicInteger REQUESTS =
            new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8097), 0);
        server.createContext("/", NoCacheNoStoreLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8097");
    }

    private static void handle(HttpExchange x) throws IOException {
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

            switch (x.getRequestURI().getPath()) {
                case "/catalog":
                    x.getResponseHeaders().set(
                            "Cache-Control", "public, no-cache");
                    x.getResponseHeaders().set(
                            "ETag", "\"catalog-v1\"");

                    if (etagMatches(x, "\"catalog-v1\"")) {
                        noContent304(x);
                    } else {
                        sendJson(x, 200,
                                "{\"catalog\":\"demo\",\"version\":1}");
                    }
                    break;

                case "/sensitive":
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 200,
                            "{\"one_time_code\":\"demo-only\"}");
                    break;

                case "/profile":
                    profile(x);
                    break;

                case "/fresh":
                    x.getResponseHeaders().set(
                            "Cache-Control", "public, max-age=60");
                    x.getResponseHeaders().set(
                            "ETag", "\"fresh-v1\"");
                    sendJson(x, 200,
                            "{\"resource\":\"public\",\"version\":1}");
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

    private static void profile(HttpExchange x)
            throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");
        String user;

        if ("Bearer demo-a".equals(token)) {
            user = "A";
        } else if ("Bearer demo-b".equals(token)) {
            user = "B";
        } else {
            x.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            sendJson(x, 401,
                    "{\"error\":\"demo_authorization_required\"}");
            return;
        }

        String etag = "\"profile-" + user + "-v1\"";
        x.getResponseHeaders().set(
                "Cache-Control", "private, no-cache");
        x.getResponseHeaders().set(
                "Vary", "Authorization");
        x.getResponseHeaders().set("ETag", etag);

        if (etagMatches(x, etag)) {
            noContent304(x);
        } else {
            sendJson(x, 200,
                    "{\"user\":\"" + user +
                    "\",\"displayName\":\"Demo\"}");
        }
    }

    private static boolean etagMatches(
            HttpExchange x, String expected) {
        String provided = x.getRequestHeaders()
                .getFirst("If-None-Match");
        // Compares one strong ETag string only, not an RFC parser.
        return expected.equals(provided);
    }

    private static void noContent304(HttpExchange x)
            throws IOException {
        x.sendResponseHeaders(304, -1);
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

### 13.2. Compile and start

In your practice folder:

```bash
javac NoCacheNoStoreLab.java
java NoCacheNoStoreLab
```

The program runs until stopped manually, e.g., `Ctrl+C` in the terminal. In modular Java environments requiring explicit modules, pass `--add-modules jdk.httpserver` when compiling/running per JDK config. If port 8097 is occupied, change the port in code and test URLs.

### 13.3. Intentional limitations of the Java lab

1. **No HTTP response cache implemented**: the server does not implement store/lookup/reuse/eviction or act on request `Cache-Control` like a caching proxy.
2. `If-None-Match` compares a single exact string. Production HTTP must support weak comparisons, lists, wildcard `*`, conditional precedence, and method semantics.
3. `304` is sent with no content; it is a validation response, not empty JSON.
4. `/profile` only simulates two-user content with fake tokens; there is no security-grade authentication.
5. `Vary: Authorization` illustrates secondary matching yet does not allow shared-caching the profile because the response is `private`.
6. `Content-Length` is set from UTF-8 `bytes.length` when sending response bodies; Unicode character counts are not transmitted byte counts.
7. `X-Lab-Origin-Count` is a **custom** diagnostic header; if a proxy stores a response, it can replay the exact old count value. It is not a CDN hit counter.
8. `Executors.newCachedThreadPool()` is only for demos, not production resource control.
9. Loopback server has no TLS; never use real credentials/data or deploy publicly.

### 13.4. Why doesn't the lab itself prove `no-cache` was stored?

Because there is no browser HTTP cache or caching proxy in `curl`'s path, **every direct curl request reaches the origin**. The second command gets `304` **solely because you sent `If-None-Match`**, not because the Java server or curl persisted a stored body.

To observe actual storage, use a browser HTTP cache or a staging caching proxy configured per semantics and inspect that cache's own logs/status.

## 14. Running curl against the Java lab and predicting outcomes

### 14.1. First `no-cache` response

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8097/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8097/catalog"
```

Expected:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
Etag: "catalog-v1"
Content-Type: application/json; charset=utf-8

{"catalog":"demo","version":1}
```

Header ordering and casing may vary per the Java HTTP server implementation. Body and `X-Lab-Origin-Count` may also appear; the snippet shows the key fields.

**Read accurately:** caches may store the response, yet must validate before reuse. This is not a directive forcing the Java origin to **keep the body itself**.

### 14.2. Sending conditional GET and receiving 304

```bash
curl -i \
  -H 'If-None-Match: "catalog-v1"' \
  http://127.0.0.1:8097/catalog
```

Windows:

```powershell
curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8097/catalog"
```

Expect status `304 Not Modified` with ETag and `Cache-Control: public, no-cache`, **no JSON body**. This tests a conditional GET, not proof of a stored response in curl.

Try a wrong validator:

```bash
curl -i \
  -H 'If-None-Match: "catalog-v0"' \
  http://127.0.0.1:8097/catalog
```

The lab server returns `200` and v1 JSON because the ETag mismatches.

### 14.3. `no-store` must not be stored

```bash
curl -i http://127.0.0.1:8097/sensitive
```

Expected:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json; charset=utf-8

{"one_time_code":"demo-only"}
```

A compliant HTTP cache must not store this response. Even though the body stays constant across GETs in the lab, **static content does not override `no-store`**.

### 14.4. `private, no-cache` with two users

```bash
curl -i \
  -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8097/profile

curl -i \
  -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8097/profile

curl -i http://127.0.0.1:8097/profile
```

Expected:

| Request | Status | Response policy | Body |
| --- | --- | --- | --- |
| Bearer demo-a | `200` | `private, no-cache`, ETag `"profile-A-v1"` | `{"user":"A","displayName":"Demo"}` |
| Bearer demo-b | `200` | `private, no-cache`, ETag `"profile-B-v1"` | `{"user":"B","displayName":"Demo"}` |
| No bearer | `401` | `no-store` | Error JSON |

**Never use a shared cache for these two private responses.** In a private cache, reuse still must validate and match the right identity/variant.

### 14.5. User A's validator does not match User B

```bash
curl -i \
  -H 'Authorization: Bearer demo-a' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8097/profile

curl -i \
  -H 'Authorization: Bearer demo-b' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8097/profile
```

User A with ETag A gets `304`; User B with ETag A gets `200` and B's body. The lab's simple comparison intentionally ties the ETag to the demo user to highlight that **validators must belong to the selected representation**, never applying one account's ETag to another account.

### 14.6. `max-age=60` response for comparison

```bash
curl -i http://127.0.0.1:8097/fresh
```

Expect `public, max-age=60` and `200` JSON. A real HTTP cache can fresh HIT a matching GET within the freshness window, **unlike** `public, no-cache` requiring validation on every reuse.

**Direct curl still hits origin every time**, since the lab has no cache layer. Never mistake faster JVM execution for an HTTP cache HIT.

### 14.7. Request `no-cache` and `no-store` to the lab origin

```bash
curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8097/fresh

curl -i -H 'Cache-Control: no-store' \
  http://127.0.0.1:8097/fresh
```

Both still receive `Cache-Control: public, max-age=60` because **the origin does not rewrite response policy from request `Cache-Control`**.

When a real HTTP cache receives the request:

- For request `no-cache`, it does not serve a stored response without successful validation.
- For request `no-store`, it does not store **the current exchange's** request/response; this is not a command deleting all existing stored entries.
- Origin still processes the GET and returns an appropriate body if the request reaches it.

### 14.8. Windows PowerShell equivalents

```powershell
curl.exe -i "http://127.0.0.1:8097/catalog"
curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8097/catalog"
curl.exe -i "http://127.0.0.1:8097/sensitive"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8097/profile"
curl.exe -i -H "Authorization: Bearer demo-b" "http://127.0.0.1:8097/profile"
curl.exe -i "http://127.0.0.1:8097/fresh"
```

All tokens in these commands are fake/demo. Never paste real access tokens into examples, logs, or screenshots.

### 14.9. Origin counter and cache tier observation

Run:

```bash
curl -sS -D - -o /dev/null http://127.0.0.1:8097/catalog
curl -sS -D - -o /dev/null http://127.0.0.1:8097/catalog
```

`X-Lab-Origin-Count` increments because both GETs hit the Java origin. When placing a real caching proxy in front of the lab:

- `no-cache` can be stored yet every reuse must validate, so the origin counter usually continues climbing due to conditional validations.
- `no-store` must not be stored, so no valid shared response HIT exists.
- `max-age=60` can produce fresh shared HITs without calling the origin when other conditions align.
- The origin counter can be **replayed as a cached header**, so cross-check origin logs and proxy cache diagnostics rather than reading only the displayed value.

## 15. Java HttpClient: holding body manually to understand `304`, without creating an HTTP cache

JDK `java.net.http.HttpClient` can reuse **network connections**, yet does not automatically provide a persistent HTTP **response cache** like a browser. The example below uses Java variables to hold `/catalog`'s body and ETag and manually sends a conditional GET.

Create `ManualNoCacheClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualNoCacheClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
        URI uri = URI.create("http://127.0.0.1:8097/catalog");

        HttpRequest get = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                get, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200; got " + first.statusCode());
        }

        // Application memory, NOT a standard HTTP cache.
        String storedBody = first.body();
        String storedEtag = first.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("First status: " +
                first.statusCode());
        System.out.println("Cache-Control: " +
                first.headers()
                     .firstValue("Cache-Control").orElse("(none)"));
        System.out.println("ETag: " + storedEtag);

        HttpRequest validate = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("If-None-Match", storedEtag)
                .GET()
                .build();

        HttpResponse<String> second = client.send(
                validate, HttpResponse.BodyHandlers.ofString());

        if (second.statusCode() == 304) {
            System.out.println(
                    "304: representation unchanged");
            System.out.println(storedBody);
        } else if (second.statusCode() == 200) {
            storedBody = second.body();
            storedEtag = second.headers()
                    .firstValue("ETag").orElse("(none)");
            System.out.println("200: new body");
            System.out.println(storedBody);
        } else {
            System.out.println("Unexpected status: " +
                    second.statusCode());
        }

        // Received no-store; do not create a cached body for this endpoint.
        HttpRequest secretGet = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:8097/sensitive"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> secret = client.send(
                secretGet, HttpResponse.BodyHandlers.ofString());

        System.out.println("Sensitive status: " +
                secret.statusCode());
        System.out.println("Sensitive policy: " +
                secret.headers()
                      .firstValue("Cache-Control").orElse("(none)"));
        // Never print or persist sensitive response bodies.
    }
}
```

Run after `NoCacheNoStoreLab` starts:

```bash
javac ManualNoCacheClient.java
java ManualNoCacheClient
```

Expected:

- First `GET /catalog` returns `200` + `ETag: "catalog-v1"`.
- Second GET sends `If-None-Match`, and the lab origin returns `304`.
- Java prints `storedBody` again because `304` has no new JSON.
- `GET /sensitive` returns `no-store`; the example deliberately avoids putting that endpoint's body into an application cache.
- **All three HTTP requests reach the origin**, even if the connection is reused.

### 15.1. This is a validation demo, not a production cache

The two variables `storedBody` and `storedEtag` do not implement storage eligibility, URI/method/`Vary` matching, private/shared scope, freshness via `Date`/`Age`, `max-age`/`s-maxage`, Authorization, `304` metadata merging, `206` partial content, HEAD, encoding, eviction, concurrency, or persistent storage.

Never turn this snippet into a shared multi-user cache. When production HTTP caching is needed, prefer an implementation tested against HTTP semantics plus session/tenant isolation configuration.

### 15.2. Does `BodyHandlers.ofString()` violate `no-store`?

**Not automatically.** Reading a response into RAM to **process the current request** does not equal creating a persistent HTTP response cache entry. Still, the application must avoid intentionally writing/printing sensitive data into logs or custom storage if security requirements forbid it.

`no-store` does not replace HTTPS/TLS or authorization checks. This exercise uses fake data only; never put real tokens/PII in terminal output.

## 16. Real-world scenarios: what goes wrong with the wrong directive?

### 16.1. Large public JSON, rarely changes, yet checked every time

Origin emits `Cache-Control: public, no-cache` + ETag. CDN stores the 2 MB body; most validations are answered by origin with `304`.

**Analysis:** Saves upstream body bytes while still paying conditional requests/RTT. Unlike a positive-`max-age` fresh shared HIT that can avoid the origin exchange altogether.

### 16.2. 20 MB public image given `no-store` just to avoid staleness

Browser/CDN cannot store the response; many requests keep re-downloading the image.

**Analysis:** If storage is not forbidden by privacy/compliance, `no-cache` + ETag or an appropriate TTL saves far more bandwidth. Never pick `no-store` merely because it “sounds stronger.”

### 16.3. Login token returned with `no-cache`

Server returns an access token with `no-cache`, and the developer believes the browser will not store the token.

**Analysis:** Wrong. An HTTP cache may store a `no-cache` body for future validation. To forbid HTTP caches from storing tokens, use `no-store` alongside TLS/auth/log hygiene.

### 16.4. Low-sensitivity profile needing checks on reuse

`Cache-Control: private, no-cache` + ETag.

**Analysis:** Private cache can retain the body; shared cache must not store the full response; reuse requires validation. Logout/user-switch state management is still required.

### 16.5. Request `no-cache` yet origin responds `max-age=3600`

Client sends `Cache-Control: no-cache`; origin returns `Cache-Control: public, max-age=3600`.

**Analysis:** The two directives point in different directions. The cache needs validation before reuse for **this request**; response policy defines freshness for future exchanges if validly stored.

### 16.6. Request `no-store` treated as a CDN purge

Client sends `Cache-Control: no-store` expecting every CDN edge to delete old stored copies.

**Analysis:** Request `no-store` forbids storing the current exchange, not purging prior entries. Use invalidation/URL versioning when old stored entries must be cleared.

### 16.7. Offline with a stored `no-cache` body

Browser already holds the body yet cannot revalidate due to lost connectivity.

**Analysis:** HTTP cache must not serve an unvalidated body under a `no-cache` response. An offline-first app may display an old copy from separate storage clearly marked stale/offline per contract, yet that is not valid HTTP reuse.

### 16.8. CDN stores user profile due to `public, no-cache`

Origin serves `/v1/me` by bearer token yet emits `public, no-cache`; CDN stores by URL and returns A to B.

**Analysis:** `no-cache` does not forbid storage and does not perform authorization. This is a security incident: bypass/purge, investigate affected users, fix policy, cache key, and access control.

### 16.9. Origin changes body yet keeps old ETag

Cache holds v7 and validates; origin already updated to v8 yet returns `304` for ETag v7.

**Analysis:** Origin's validator is broken. The cache will keep serving the old body; add ETag/representation regression tests.

### 16.10. Java client parses JSON from `304`

Client receives `304` and treats `response.body()` as new JSON.

**Analysis:** `304` has no response content. A matching stored body from a cache or valid saved application state is required.

### 16.11. Hard reload bypasses fresh `max-age`

Asset has `max-age=600`, yet browser hard reload still sends a network request.

**Analysis:** Reload modes and request `Cache-Control` can force validation or bypass local cache. Inspect DevTools request headers rather than reasoning solely from TTL.

### 16.12. CDN always MISSes despite `public, no-cache`

CDN bypasses due to `Set-Cookie` vendor policy, too many variants, or quota.

**Analysis:** “Permitted to store” does not mean the cache actually stores. Check method/status/auth, `Vary`, cache key, and vendor diagnostics.

### 16.13. `no-store` response still returns stale data

Origin receives a fresh GET, emits `no-store`, yet pulls the body from a stale Redis application cache.

**Analysis:** HTTP cache storage differs from backend data caching. Fix Redis TTL/invalidation/replication; `no-store` does not keep databases fresh.

### 16.14. Cached `404` masks newly created resource

`GET /reports/42` while a job is incomplete returns a cacheable `404`. The file is generated, yet clients keep seeing cached `404`.

**Analysis:** Negative caching can be valid; design TTL, validators, `no-cache`/`no-store`, or a job-status resource to fit the business workflow.

### 16.15. Cached redirect sends users to old URL

Origin returned `308`, later deployed a new `Location`, yet clients still hold the cached redirect.

**Analysis:** Redirect responses carry caching semantics. `no-cache` forces validation before reuse; `no-store` stops storing new responses. Old entries may need purging.

### 16.16. `Pragma: no-cache` used as response `no-store`

Team drops `Cache-Control` and emits `Pragma: no-cache` on responses.

**Analysis:** Legacy `Pragma` is mainly request-oriented and does not replace response `Cache-Control: no-store`. Emit proper response policy and test caches.

### 16.17. HTTP/3 is very fast despite `no-store`

Client speaks QUIC to CDN with low TTFB; developer assumes CDN HIT.

**Analysis:** Connection reuse and good network paths can be fast even when origin handles requests. `no-store` keeps identical meaning across HTTP versions. Check cache telemetry.

### 16.18. Switching `public` to `no-store` while browser holds old entry

Origin previously emitted `public, max-age=3600` and browsers cached it. Today origin switches to `no-store`.

**Analysis:** Browsers may keep reusing the fresh entry **per old metadata** until a new network exchange occurs. Changing headers does not remotely delete every cached copy; purges/versioning and incident response are needed if sensitive.

### 16.19. Using `max-age=0` instead of `no-cache` on every API

Team treats them as completely equivalent, even when stale allowances apply.

**Analysis:** `max-age=0` sets freshness lifetime to 0, whereas `no-cache` demands successful validation before reuse. Do not swap them carelessly.

### 16.20. Old stored entry meets request `no-store`

Client requests a URI that already has a stored body, sending request `Cache-Control: no-store`.

**Analysis:** Request `no-store` dictates **not storing the current exchange**, without deleting previously stored responses. To force validation before reuse, use request `no-cache` semantics; never assume the two directives are identical.

### 16.21. Using `must-revalidate` in place of `private`

Server emits `Cache-Control: must-revalidate, max-age=60` on a user profile to “forbid CDN storage.”

**Analysis:** `must-revalidate` governs reuse when stale; it does not replace `private` or `no-store`. `Authorization` has its own shared caching rules requiring proper security review.

### 16.22. `Age: 90` with `no-cache, max-age=600`

Cache sees age 90s and lifetime 600s, yet the response also carries `no-cache`.

**Analysis:** Even though the entry is fresh by age, `no-cache` still mandates validation before reuse. `Age` is not cache permission.

## 17. Self-check questions and answers

### Q1. Is a `no-cache` response forbidden from being stored in the browser HTTP cache?

**No.** A cache may store it when eligible; only **reuse prior to successful validation** is forbidden.

### Q2. Which question distinguishes response `no-store` from `no-cache`?

`no-store` answers **whether it may be stored** (no), whereas `no-cache` mainly answers **whether it may be reused without validation** (no).

### Q3. Does `no-cache` mean the client must always re-download the entire JSON?

**No.** If the cache holds the body and a valid validator, `304` lets it reuse the old body after validation without resending the JSON.

### Q4. If a `no-store` response has an ETag, can the cache retain the body?

**No.** Validators do not override the directive forbidding HTTP storage.

### Q5. Does `304 Not Modified` contain a new JSON body?

**No.** It has no response content; the cache uses the matching stored body.

### Q6. Does sending `If-None-Match` manually via curl prove curl has a persistent HTTP cache?

**No.** That is only a conditional HTTP request. A caching implementation must store a valid body to reuse.

### Q7. Are `private, no-cache` contradictory directives?

**No.** `private` restricts storage to private caches; `no-cache` forces validation before reuse.

### Q8. Can `public, no-cache` be stored by a CDN/shared cache?

**Yes, potentially**, if method/status/Authorization/cacheability conditions hold, yet it must validate before reuse.

### Q9. Does `no-store` force the origin to return an error instead of `200`?

**No.** Origin can still process GETs and return `200` bodies; the directive controls HTTP cache storage.

### Q10. Does a `no-store` response forbid JavaScript from reading the returned JSON?

**No.** It does not forbid processing the current request's response, yet logging, state, and sensitive data must still be managed.

### Q11. Does `no-store` automatically delete all logs or screenshots?

**No.** HTTP caching policies do not replace logging/data-retention controls.

### Q12. Does request `no-cache` force the origin to emit response `no-cache`?

**No.** Request directives do not rewrite response headers created by the origin.

### Q13. Is request `no-store` a command deleting previously cached entries?

**No.** It stops storing the current exchange; purging/invalidation must be handled separately.

### Q14. Is `max-age=0` strictly synonymous with response `no-cache`?

**No.** One sets freshness lifetime to 0; the other mandates validation before reuse. Differences appear under stale conditions and policies.

### Q15. Does `no-cache, max-age=600` allow HITs without validation for 600 seconds?

**No.** `no-cache` still requires successful validation before reuse.

### Q16. Does `no-store, max-age=600` let the cache store for 600 seconds?

**No.** `no-store` forbids storing; this config is misleading and should be fixed.

### Q17. How does `must-revalidate` differ from `no-cache`?

`must-revalidate` forbids reuse **when stale** before validation; `no-cache` mandates validation **before every reuse**, even if freshness metadata remains unexpired.

### Q18. Does a `Pragma: no-cache` response fully replace `Cache-Control: no-store`?

**No.** `Pragma` is a request-oriented historical mechanism; emit clear response `Cache-Control`.

### Q19. Can an unvalidated stored body for a `no-cache` response be returned when offline?

**No** under HTTP cache semantics. An offline app may have a dedicated feature labeled stale, yet that is not valid HTTP reuse.

### Q20. Can a `no-store` response still be stale from Redis?

**Yes.** Origin can generate a fresh response from a stale application cache; HTTP `no-store` does not control Redis data freshness.

### Q21. With `Vary: Accept-Language`, can a cache serve the vi copy to an en request?

**Not arbitrarily.** Variants must match; validation does not change request selection meaning.

### Q22. Does `Age: 90` mean 90 milliseconds TTFB?

**No.** `Age` is the estimated response age in **seconds**.

### Q23. Is a CDN HIT on `/v1/me` a performance win?

**Cannot conclude that.** If per-user data was wrongly shared-cached, that is a security incident despite a high hit ratio.

### Q24. Does HTTP/3 alter the semantics of `no-cache`/`no-store`?

**No.** Transport/HTTP versions differ, yet HTTP caching semantics still apply.

### Q25. Can a browser locally store `no-store` to revalidate next time?

**No.** To retain the body for revalidation, use a cacheable response like `no-cache` (with other conditions satisfied), not `no-store`.

### Q26. Can a `no-cache` response still leak data through a CDN?

**Yes.** It does not forbid shared storage, perform authorization, or guard cache keys against cross-user errors. Private data needs `private`/`no-store` and security controls.

## 18. Design and diagnostic checklist

### 18.1. Before choosing `no-cache`

1. **Permitted to store?** Do body/headers contain tokens, PII, or info that should stay out of HTTP caches?
2. **Scope:** Public resource or user/tenant-specific? Is `private` needed to block shared storage?
3. **Validator:** Do ETag/Last-Modified match the selected representation and change whenever content changes?
4. **Method/status:** Do GET/HEAD and response status have appropriate caching semantics?
5. **Cache key:** Do Method + target URI + `Vary` properly separate language, coding, and identity?
6. **Latency:** Is a conditional network request acceptable on every reuse?
7. **Bytes:** Is the body large/stable enough to benefit from `304`?
8. **Offline:** Does the app need offline reads, and is there a dedicated offline storage contract?
9. **Auth:** Are `Authorization`/Cookie/sessions protected from shared caching?
10. **Observability:** Are revalidation rate, `304` ratio, upstream bytes, and p95 latency measured?

### 18.2. Before choosing `no-store`

1. **Purpose:** Must HTTP caching genuinely be prohibited in both private and shared caches?
2. **Data:** Tokens, balances, session-sensitive payloads, permissions, or sensitive PII?
3. **Client:** Does any state/service worker/offline code deliberately persist data outside the HTTP cache?
4. **Network:** Are HTTPS/TLS, auth, and session protection right?
5. **Logging:** Do server/edge/client logs redact data, tokens/queries/cookies?
6. **Consistency:** Does origin still pull stale data from application/Redis caches?
7. **Performance:** Acceptable to have no HTTP cache HITs or conditional body reuse?
8. **Legacy:** Are there non-compliant caches/proxies or vendor overrides to verify?
9. **Migration:** Were public/private responses previously cached at this URL; is purge/versioning needed?
10. **Tests:** Tested through browser, CDN, and direct origin in staging?

### 18.3. When suspecting `no-cache` is being “ignored”

- Inspect request/response `Cache-Control` at **the exact hop**, not just DevTools response summaries.
- Check `Cache-Status`/vendor logs: did the cache actually store, revalidate, HIT, or MISS?
- Check origin logs/conditional `If-None-Match`/`304`; did requests reach origin/upstream?
- Inspect `Vary`, URI/query, status, request `Authorization`, and validator correctness.
- Separate **fresh HIT** from **revalidated reuse**; both can return `200` down to the browser.
- If origin received no request, check whether an authorized upstream cache validated it or vendor behavior applies.
- Check stale extensions and response directives conflicting with validation requirements.
- Never jump to conclusions from low TTFB, `Age: 0`, or browser GET returning `200`.

### 18.4. When suspecting `no-store` is being violated

1. Confirm the `Cache-Control: no-store` response **actually reached the cache tier** under review.
2. Check whether the stored entry came from an **older response prior to the policy change**.
3. Separate HTTP cache from service worker Cache API, SPA state, bfcache, Redis, and logs.
4. If a shared proxy genuinely stored a `no-store` response, **bypass/disable the cached route** and investigate immediately.
5. Purge exact keys/variants/regions; never treat request `no-store` as a purge.
6. Check vendor cache-everything/overrides and operator permissions.
7. Test cross-user reuse with two mock users/tenants.
8. Review sensitive response types: `200`, `401`, `403`, `404`, redirects, error bodies.
9. Review logging/PII retention and session logout/client cleanup.
10. Add regression tests for storage/response headers after remediation.

### 18.5. Quick selection table

| Goal | Response policy to evaluate | Warning |
| --- | --- | --- |
| Keep body yet verify every time | `no-cache` + validator | Still pays validation latency |
| Allow only browser storage, yet must validate | `private, no-cache` | Logout/switch-user still needs client hygiene |
| Allow public CDN storage yet must validate | `public, no-cache` | Public-safe data only; proper auth/cache-key |
| Prevent browser/CDN from storing body | `no-store` | Does not forbid logs/app state |
| Fresh HIT for 60 seconds | `max-age=60` (plus `public` if shared-safe) | Can serve old data during freshness window |
| Block reuse once stale | `must-revalidate` with freshness policy | Differs from no-cache while entry is fresh |
| Restrict response per user | `private` or `no-store` | `Vary: Authorization` is not security by itself |
| Avoid unvalidated existing entry on current request | Request `Cache-Control: no-cache` | Does not delete entry |
| Prevent storing current exchange from client | Request `Cache-Control: no-store` | Does not purge existing entries |
| Let browser read offline copy | App-level offline policy clearly marked stale | Never call it valid HTTP no-cache/no-store reuse |

## 19. Summary: choose by asking “store or reuse?”

**Response `Cache-Control: no-cache`** does not forbid an HTTP cache from storing status, headers, body, and validators when other conditions permit. It requires **successful validation before using the stored response to answer another request**. When the origin confirms unchanged content with `304`, the cache can reuse the old body and avoid re-downloading the entire representation.

**Response `Cache-Control: no-store`** instructs HTTP caches **not to store the exchange's request/response for reuse**. It fits when you want to keep sensitive data out of HTTP caches, yet does not wipe old copies, stop logging, solve stale Redis data, or replace authentication/authorization.

Quick takeaways:

- **`no-cache`: storable yet not reusable without validation.**
- **`no-store`: must not be stored in HTTP caches.**
- **Request directives and response directives with the same name do not share the same role.**
- **`max-age=0` is not strictly synonymous with `no-cache`; `must-revalidate` applies once stale.**
- **`private` restricts shared storage; `public` does not turn per-user data into public-safe.**
- **`ETag` is a validator; `304` carries no response content.**
- **Browser local HIT, CDN shared HIT, `304` revalidation, and connection reuse are four distinct phenomena.**
- **HTTP/1.1, HTTP/2, and HTTP/3 do not alter core caching semantics.**
- **Security requires TLS, auth, proper scope/cache keys, logging hygiene, and client-state controls**, not just one header.

When torn between the two directives, ask specifically: **“Do I allow HTTP caches to keep this body?”** If **yes** yet it must be rechecked before every use, consider `no-cache` with a suitable validator. If **no**, use `no-store` and continue controlling storage outside HTTP caches. That is the foundation for saving bandwidth while keeping HTTP request–response communication semantically accurate and properly scoped.
