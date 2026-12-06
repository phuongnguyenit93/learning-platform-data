# Conditions for Storing a Response and Conditions for Reusing It

A client calls `GET /catalog` and receives:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
ETag: "catalog-v7"
Content-Type: application/json

{"version":7,"items":[]}
```

A CDN can **store** this response and use it for the next GET. But if the response has `Cache-Control: no-cache`, the cache **may still store it** yet **must not reuse it before successful validation**. If the response has `Cache-Control: private`, the browser may store it while a shared cache generally **must not store it**. If the second request selects a different language and the response has `Vary: Accept-Language`, the Vietnamese entry is **not suitable** for the English request, even while still fresh.

The crux of HTTP caching is **two independent decisions in order**:

1. **May this response be stored?** (*storage eligibility*)
2. **Once stored, may it be used to answer the current request?** (*reuse eligibility*)

This lesson belongs to the **Caching** chapter in module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, aiming to understand the HTTP request–response journey through URL, method, status code, headers, body, protocol versions, connections, caching, redirects, content negotiation, and transport errors. The topic **“Conditions for storing a response and conditions for reusing it”** connects all of these elements: a response must be eligible to enter the cache; a subsequent request may receive a stored response only when **the resource matches, the variant matches, permissions match, and freshness or revalidation is satisfied**.

After this lesson, you can:

- Distinguish the steps **cacheability → store → select matching response → freshness/revalidation → reuse**.
- Explain why `public`, `private`, `no-store`, and `no-cache` are not interchangeable.
- Evaluate the effects of **request method, response status, Authorization, Cookie, TTL, and cache key/Vary**.
- Explain cases of **fresh HIT**, **stale revalidation returning 304**, **conditionally permitted stale responses**, **MISS**, and **uncacheable**.
- Distinguish a **private browser cache** from a **shared CDN/reverse-proxy cache** when making store/reuse decisions.
- Practice reading headers, sending conditional GETs, and verifying results with `curl`/Java, without confusing revalidation with a cache HIT.
- Diagnose incidents involving **data leaks, wrong variants, stale data, cached redirects/404s, and disappointing offload**.

## 1. The two gates of an HTTP cache

### 1.1. First gate: store

An HTTP cache can be thought of as a store of **stored responses** together with metadata:

- The request method and **target URI** to which the response corresponds.
- The HTTP response status and necessary fields.
- Representation/body if present; some statuses/responses carry no body.
- Headers such as `Cache-Control`, `Date`, `Age`, `ETag`, `Last-Modified`, `Vary`, `Expires`.
- Receipt timestamp and internal metadata for age calculation, capacity control, cache keys, and validation.

When a new response arrives, the cache must ask: *“Do method/status permit caching? Is there a no-store directive? Did a shared cache encounter `private` or a request `Authorization` requiring special rules? Is there a valid basis for cacheability/freshness?”* Only when eligible is storing considered.

**Eligibility to store does not guarantee it was stored:** a cache can skip a cacheable response due to exhausted storage quota, configuration rules, excessive size, unsupported format, or eviction strategy. A `Cache-Control: public` header does not force a CDN to produce a HIT.

### 1.2. Second gate: reuse

When a new request arrives, having a stored response is **not enough** to select it. The cache must also ask:

- Does the request **match target URI/method** and fit the cache key?
- Do the fields in `Vary` match?
- Do request/response directives forbid reuse without validation?
- Is the stored response **fresh** based on `current_age` and freshness lifetime?
- If stale or `no-cache`, is there **successful validation** or a permitted stale exception?
- Are there authorization conditions, request preconditions, Range, status, or cache-implementation policies that apply?

**Reusability** is a decision made for **a specific request at a specific point in time**, not an immutable property of an entry.

### 1.3. Overall decision diagram

```mermaid
flowchart TD
    A["New response from upstream"] --> B{"Eligible to STORE in this cache?"}
    B -- "No" --> C["Forward response; do not create stored entry"]
    B -- "Yes" --> D["Cache may store response + metadata"]
    D --> E["Next request"]
    E --> F{"Stored response matching method, URI, Vary, and policy?"}
    F -- "No" --> G["MISS: ask upstream"]
    F -- "Yes" --> H{"Directly reusable? Fresh and not forced to validate?"}
    H -- "Yes" --> I["Fresh HIT: answer from cache"]
    H -- "No" --> J{"Permitted stale exception?"}
    J -- "Yes" --> K["Serve stale within limits/policy"]
    J -- "No" --> L["Revalidate or fetch anew"]
    L --> M{"Upstream response"}
    M -- "Valid 304" --> N["Update metadata, use stored body"]
    M -- "200/other" --> O["Process new response and re-evaluate STORE"]
```

This diagram is a learning model, not a replacement for the full ordering of checks in the specification. A caching proxy may also have to evaluate authorization, request `Cache-Control`, `Range`, representation selection, transformations, and operator policies. **Serving stale** is not automatically permitted whenever freshness expires; there must be a valid basis without violating other constraints.

### 1.4. Example of “storable, yet not immediately returnable”

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "v12"
Content-Type: application/json

{"version":12}
```

A cache can retain the body and ETag. Yet `no-cache` on the **response** forces the cache **not to reuse the stored response to satisfy another request without successful validation with the origin**. With a suitable validator, it can send `If-None-Match: "v12"`; if it receives a valid `304 Not Modified`, the cache keeps using the old body. Thus `no-cache` **is not synonymous with `no-store`**.

## 2. Which cache layer is deciding?

### 2.1. Private and shared caches have different permissions

```mermaid
flowchart LR
    U["User / browser"] --> P["Private HTTP cache"]
    P -->|"Local MISS or revalidation"| S["CDN / shared HTTP cache"]
    S -->|"Shared MISS or revalidation"| O["Origin HTTP server"]
    O --> DB[("Database")]
    P -. "Fresh local HIT" .-> U
    S -. "Shared fresh HIT" .-> P
```

| Property | Private HTTP cache | Shared HTTP cache |
| --- | --- | --- |
| Example | Browser memory/disk cache | CDN, forward/reverse caching proxy |
| Users served | One user/private context per cache model | Multiple clients with matching requests |
| `private` response | May store if other conditions allow | **Must not store** full response per applicable rules |
| `no-store` response | Must not store per semantics | Must not store per semantics |
| `s-maxage` | Does not set freshness for private cache | Used when applicable, overrides `max-age` |
| What does a HIT save? | Can skip network request for the resource | Skips one or more upstream origin hops |
| Risks | Content lingering on device/logout, stale data | Cross-user/tenant leaks, cache poisoning |

**A private cache does not mean encrypted storage.** `private` is a caching directive, not a substitute for HTTPS, authentication, authorization, or clearing application state on logout.

### 2.2. Whichever hop holds the cache decides at that hop

A client may speak HTTPS/HTTP/3 to the CDN, the CDN HTTP/2 to a gateway, and the gateway HTTP/1.1 to the app. **HTTP caching semantics still depend on response metadata**, unchanged by QUIC, HPACK, QPACK, or TLS termination.

- **Browser fresh HIT:** may generate no HTTP network request.
- **CDN fresh HIT:** browser still sends GET; CDN returns body without calling origin for that request.
- **CDN revalidation:** CDN may send a conditional request upstream and reuse its cached body.
- **App/Redis cache HIT:** app still receives the HTTP request; this is not an HTTP response cache.

**Keeping a TCP/QUIC connection** and **keeping an HTTP response** are two different things. Connection reuse reduces handshake overhead; response caching can eliminate origin requests and processing altogether.

### 2.3. Always record the observation point

Absence of a request in origin logs could be a browser/CDN HIT, or it could be a WAF, different routing, or log sampling. A `200` observed by the client could come from browser, CDN, or origin. When reporting a “HIT,” specify **which cache**, **at which hop**, and **whether upstream was contacted**.

## 3. Conditions for storing: basic checklist

To store a response under HTTP caching, checking `status=200` is not enough. Below is a conceptual checklist grounded in core HTTP caching constraints; a cache implementation may still decline to store due to its own policies.

### 3.1. Request method must be understood and support storage

**GET** is the most common retrieval method for HTTP response caches. **HEAD** has metadata semantics and can affect cached GET responses. HTTP defines conditions under which certain **POST responses** can be cached, yet not every POST response is cacheable like GET by default. Never assume that because `PUT`/`PATCH`/`DELETE` returned `200`, a cache can store it and return it instead of executing future mutations.

A cache that does not understand a method must not arbitrarily store its response under an assumed rule. When an unsafe request modifies a resource and traverses a cache, **invalidation semantics** also apply to avoid serving stale copies.

### 3.2. Response status and finality

Only an HTTP response carrying a **final status** is a candidate for storage. `1xx` informational responses such as `100 Continue` or `103 Early Hints` **are not final stored representations** to reuse in place of `200`.

Statuses that can have caching semantics per standard or explicit controls include `200 OK`, `203 Non-Authoritative Information`, `204 No Content`, `206 Partial Content`, `300 Multiple Choices`, `301 Moved Permanently`, `308 Permanent Redirect`, `404 Not Found`, and certain others conditionally. **Not all share identical rules**, especially partial content and error statuses.

`304 Not Modified` is a **validation response with no content**, used to update a matching stored response; never treat it as a new JSON body overwriting the old body.

### 3.3. Must not be forbidden by no-store or scope directives

Explicit prohibitions against storage:

- **Request `Cache-Control: no-store`:** the cache must not store that request or its response per applicable semantics.
- **Response `Cache-Control: no-store`:** the cache must not store the response; never “override” it with a larger TTL.
- **Shared cache seeing a `private` response:** must not store the **full private response** for sharing. A qualified field form exists yet requires exact handling and implementation support.
- **Shared cache and requests containing `Authorization`:** carry special restrictions; do not ignore them just because the URL looks like a public GET.

If a response contains both `Cache-Control: no-store, max-age=3600`, do not use `max-age` to justify storing. Emitting conflicting directives is an API design flaw that should be fixed.

### 3.4. Must have a valid basis allowing caching

Indicators such as explicit freshness (`max-age`, `s-maxage`, `Expires`), `public`, certain `private` cases for private caches, cache extensions, or status codes allowing heuristic freshness can form a basis for a cache to consider storing. **`ETag` alone is a validator, not an automatic TTL**; the cache must evaluate all conditions allowing storage/reuse.

A response **can be storable** without an explicit freshness lifetime; a cache may have to revalidate or apply heuristic freshness when status/context allows. Do not assume “every 200 without max-age defaults to 1 hour” as a universal HTTP rule.

### 3.5. Table: store or not store? (assuming GET status 200)

| Example response/request | Browser private cache | CDN shared cache | Notes |
| --- | --- | --- | --- |
| Response `public, max-age=120`, public data, GET without credentials | May store | May store | Still must check policy, key, and other conditions |
| Response `private, max-age=120` | May store | **Do not store** | Does not prove browser actually stored it |
| Response `no-store` | Do not store | Do not store | Does not replace security outside HTTP cache |
| Request `Cache-Control: no-store` | Do not store that request's response | Do not store that request's response | Request directive applies to the exchange |
| Response `no-cache, ETag: "v1"` | May store; must validate before reuse | May store; must validate before reuse unless otherwise forbidden | Not synonymous with no-store |
| Response `public, max-age=60, s-maxage=300` | May store, freshness per max-age | May store, freshness per s-maxage | Existing age affects remaining freshness |
| GET with `Authorization` + response `private` | May store per policy | **Do not store** | Controls per-user data |
| GET with `Authorization` + valid `public` response, genuinely shareable resource | May store | May store **if all shared caching conditions are met** | Do not equate public with data safety |
| Response `404` with permitted heuristic freshness | Conditional | Conditional | Risk of stale negative caching |
| Response `Set-Cookie` + user data, no explicit policy | Do not assume safely cached | Do not assume safely cached | Needs explicit policy; some vendors decline |

This table describes **eligibility to consider storing**, not a promise that a cache creates an entry. Different caches may **choose not to store** an otherwise cacheable response due to capacity or vendor policy, yet must never store a response forbidden by protocol/policy.

## 4. Conditions for reuse, layer 1: selecting the right stored response

Once stored, a cache cannot serve just any response merely because it is `200 OK` and unexpired. First it must select **a stored response matching the new request**.

### 4.1. Request method and target URI

For HTTP caches, fundamental lookup relies on **request method and target URI**, along with secondary matching via `Vary`. The following requests can differ:

```http
GET /products?page=1 HTTP/1.1
Host: api.example.com

```

```http
GET /products?page=2 HTTP/1.1
Host: api.example.com

```

`https://api.example.com/products?page=1` and `https://api.example.com/products?page=2` must not arbitrarily share the same cached body if pagination query affects the representation. Likewise:

- `https://api.example.com/v1/items` differs from `https://other.example.com/v1/items` even if DNS points to the same IP.
- `http://example.com/a` and `https://example.com/a` have different schemes; a redirect from HTTP to HTTPS does not merge them into a single cached representation.
- `#section` in a URL is a fragment **not transmitted in the HTTP request target**, so it creates no independent origin-visible variant.
- URL normalization, query ordering, and host canonicalization may have custom CDN policies; **never drop business- or security-significant parts** just to boost hit ratio.

A simple learning model:

```text
Candidate lookup:
  request.method
  request.targetURI

Secondary matching:
  request header fields listed in stored response's Vary

Eligibility constraints:
  freshness/validation, credentials, directives, status, cache policy
```

Do not treat this as a mandatory data structure for every CDN. An implementation may partition caches by top-level site/tenant/edge region or customize lookup, yet must respect HTTP cacheability and reuse boundaries.

### 4.2. `Vary`: one URI can have multiple representations

An origin may choose a representation by language:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Language: vi
Vary: Accept-Language
Content-Type: application/json

{"title":"Danh mục"}
```

Another client:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: en

```

The cached Vietnamese body cannot be used by default even though `max-age=300` is still fresh: the `Accept-Language` field differs from the original request declared in `Vary`.

| Field used by origin to choose content | Common `Vary` | Risk if omitted |
| --- | --- | --- |
| `Accept-Encoding` | `Vary: Accept-Encoding` | Sending a compressed body to a client not accepting that coding |
| `Accept-Language` | `Vary: Accept-Language` | Returning the wrong language |
| `Accept` | `Vary: Accept` | Returning HTML when client asked for JSON or vice versa |
| Custom header affecting representation | Appropriate `Vary` and consistent cache-key policy | Wrong representation or info disclosure |
| Session/auth/tenant context | Prefer private/no-store unless proven shared-safe design exists | Cross-user/tenant leak |

**`Vary` is not an authorization mechanism.** It only participates in selecting **a variant of a response already allowed to be stored/reused**. Adding `Vary: Authorization` to balance JSON and enabling `public` does not make the data safe to share.

### 4.3. `Vary: *` has a special effect

```http
Vary: *
```

The `*` value signals that matching cannot be determined by comparing a listed set of request fields. Under HTTP caching semantics, a cache **must not select a stored response with `Vary: *` as a matching response** in the normal selection process.

`Vary: *` **does not mean “store every variant”** and is not a substitute for `no-store` in every use case. Both storage and reuse requirements must be understood.

### 4.4. Matching is not just comparing raw header bytes

HTTP defines `Vary` matching rules with appropriate normalization for field values (for example, equivalent ordering/whitespace per specific semantics). A production caching proxy should not simply run `String.equals()` on every field and claim standards compliance. In a simple lab, narrow matching may be used as long as its limits are stated clearly.

**If the origin varies responses by a field the cache ignores**, the wrong content may be selected. If the cache key is too broad (such as including full `User-Agent` or an ever-changing session ID), hit ratio can plummet. The goal is **a key that is accurate enough without useless or sensitive inputs**.

## 5. Conditions for reuse, layer 2: freshness and response age

**Freshness** determines whether a stored response is still allowed to be reused without contacting upstream to verify, provided no other directive forces validation.

### 5.1. `max-age`, `s-maxage`, and `Expires`

| Directive / field | Meaning | Who should care |
| --- | --- | --- |
| `Cache-Control: max-age=120` | 120-second freshness lifetime per age calculation | Private and shared if no higher-precedence directive |
| `Cache-Control: s-maxage=600` | Shared-cache-specific freshness lifetime; overrides max-age/Expires in shared caches per rules | CDN, caching reverse proxy |
| `Expires: <HTTP-date>` | Expiration timestamp when higher-precedence freshness directives are absent | Both types when applicable |
| `Date: <HTTP-date>` | Response creation time metadata | Used in calculating age |
| `Age: 90` | Cache-reported estimated age of response, in seconds | Not latency/request duration |
| Heuristic freshness | Cache infers freshness in statuses/cases allowed by HTTP | Do not arbitrarily assign TTL to every status |

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
ETag: "catalog-v7"
Content-Type: application/json

{"version":7}
```

Suppose the CDN still has freshness under `s-maxage=300`, yet the browser sees a response already at `Age: 90`. The browser **must not assume the content starts at age 0**. With `max-age=60`, this response is already stale for the browser upon receipt, even though the CDN still had a fresh HIT.

### 5.2. `current_age` is not “seconds since this receipt”

A cache must accumulate age across components rather than resetting the clock at every hop. The HTTP caching model uses quantities such as:

```text
apparent_age
response_delay
corrected_age_value
corrected_initial_age
resident_time
current_age
```

Illustration: the origin sends a response at 09:00:00 GMT, the CDN holds it for 90 seconds before sending it to the browser, and the browser receives it near 09:01:30 GMT. The browser cannot add 60 fresh seconds just because it “just downloaded it.” `Date`, `Age`, transit time, and residence time must all be accounted for.

A simplified mental model (illustrative only):

```text
freshness_remaining ≈ freshness_lifetime - current_age
```

In production, **do not replace a real HTTP cache library with this single subtraction**. Clock skew, missing `Age`, multiple intermediaries, `Date`, and network delays all affect the outcome.

### 5.3. Fresh HIT

An entry that is fresh, matching, and not forced to validate by directives can be returned directly from the cache:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog
    K->>K: Key + Vary match; current_age within freshness
    K-->>C: 200 + stored body
    Note over K,O: No new origin exchange for this request
```

With a **browser local HIT**, the client may send no network request. With a **CDN HIT**, the client still pays RTT and downloads bytes from the CDN; only the upstream leg is saved.

### 5.4. Fresh yet still requires validation

A stored response has:

```http
Cache-Control: public, no-cache, max-age=600
ETag: "v7"
```

Although `max-age=600` places the age within the freshness window, `no-cache` requires **successful validation before reuse**. Never skip `no-cache` just because “the TTL has not expired.”

Similarly, a **request directive `Cache-Control: no-cache`** can require validation for the current request even when the entry is fresh. Both **request directives and response directives** must be evaluated.

### 5.5. Heuristic freshness: when no explicit TTL exists

Not every response lacking `max-age` is “strictly uncacheable.” A cache may establish **heuristic freshness** for certain responses whose status/semantics permit it, based on metadata such as `Last-Modified`, under standard constraints.

However:

- Do not treat a “10% of resource age” formula as a mandatory TTL for every server/caching proxy.
- Do not apply heuristic freshness arbitrarily to private-data responses or disallowed statuses/methods.
- If ineligible for fresh reuse, the cache may need revalidation before using the stored response.
- Explicit `no-store`, `private` at shared caches, or other constraints **do not vanish** merely because `Last-Modified` is present.

### 5.6. Expiry differs from eviction

A stored entry whose freshness expired **may remain in storage** to support revalidation and returning the body after `304`. Conversely, a fresh entry may still be evicted due to quota/cache policy. Saying “the entry is on disk” does not prove **it can be reused immediately**; saying “the TTL expired” does not prove **the body was deleted**.

## 6. Conditions for reuse, layer 3: revalidation

Revalidation is how a cache reuses stored content **after verifying it still matches** the resource's state, instead of re-downloading all bytes.

### 6.1. ETag → If-None-Match → 304

First time:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: "catalog-v7"
Content-Type: application/json

{"version":7,"items":[]}
```

Once the entry becomes stale or a request requires validation:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v7"

```

If the selected representation has not changed per the condition, a valid origin/upstream can return:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "catalog-v7"
Cache-Control: public, max-age=60

```

**`304 Not Modified` carries no response content.** The cache keeps its stored body, updates metadata according to the rules for validated stored responses, and can reuse the body for matching requests. If the representation changed, the origin typically returns `200 OK` with the new body, and the cache must re-evaluate store eligibility.

```mermaid
sequenceDiagram
    participant C as Browser
    participant K as CDN cache
    participant O as Origin
    C->>K: GET /catalog
    K->>K: Stored response stale + ETag v7
    K->>O: GET + If-None-Match: "catalog-v7"
    O-->>K: 304 + cache metadata
    K->>K: Update entry, keep old body
    K-->>C: 200 + cached JSON body
    Note over K,O: Full representation not re-downloaded from origin
```

**Two statuses can differ by hop:** origin returns `304` to CDN, and CDN returns `200` with cached body to a client lacking an old copy. If the browser itself holds the body and revalidates directly, tools may show `304` or cached status depending on the observation layer.

### 6.2. Last-Modified → If-Modified-Since

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Last-Modified: Sun, 29 Nov 2026 08:59:00 GMT
Content-Type: text/plain

version seven
```

The cache can send:

```http
GET /notes HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:59:00 GMT

```

If unchanged per the condition, the server can return `304`. `Last-Modified` has second-level precision and its own limitations; `ETag` is typically more flexible for versioning. When both `If-None-Match` and `If-Modified-Since` are present, the server must apply **HTTP precondition precedence**, rather than treating the two conditions as equal.

### 6.3. Strong/weak validators

| Validator | Example | Primary meaning |
| --- | --- | --- |
| Strong ETag | `"version-7"` | Identifies representation with strong semantic equivalence requirements |
| Weak ETag | `W/"version-7"` | May treat as semantically equivalent even if not byte-identical |
| Last-Modified | `Sun, 29 Nov 2026 08:59:00 GMT` | Modification timestamp published by the server |

`If-None-Match` uses weak comparison under HTTP validation rules for GET/HEAD. Yet use cases requiring strict byte identity, such as conditional range with ETag-based `If-Range`, have separate requirements; **do not use a weak ETag to claim bytes are completely identical**.

### 6.4. What if there is no validator?

If an entry is stale and has no usable validator, the cache may need to send an **unconditional request** and receive a new full representation. It can still store the new response if eligible, yet **there is no `304` body-saving optimization** for that round.

A cache cannot know whether a stale entry is still accurate; **do not arbitrarily use a stale body without a permitting basis**. The difference between “stored to check again” and “reusable immediately” becomes especially clear here.

## 7. Stale responses: reuse exceptions must have bounds

When a stored response is **stale**, a cache normally must revalidate or fetch a new representation before reuse. Still, HTTP permits certain cases of **controlled stale serving**, depending on request/response directives, upstream errors, and actual cache support.

### 7.1. `max-stale` is a request directive

Client example:

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=30

```

Provided all other conditions align, the client indicates it can accept a response stale by up to 30 seconds per the directive. **That does not force a shared cache to serve stale**, and constraints like `must-revalidate` can block such reuse.

Request `min-fresh=60` expresses the opposite idea: the client wants a response with at least an acceptable amount of remaining freshness. `max-age=0` on a request can restrict reusing an aged response; do not equate it strictly with `no-cache` in every situation.

### 7.2. `must-revalidate` forbids ad-hoc “rescue” with stale data

```http
Cache-Control: public, max-age=60, must-revalidate
```

Once the response is stale, the cache must not reuse it before succeeding with validation per rules. Even if the upstream errors out or loses connectivity, **it cannot treat stale data as valid just because it still sits on disk**. `s-maxage` also carries shared-cache revalidation constraints per its semantics.

Comparison:

- `max-age=60`: response can be fresh up to the allowed age; afterward needs revalidation or a valid stale exception.
- `max-age=60, must-revalidate`: stale must not be used without proper validation.
- `no-cache`: requires validation **every time reuse is attempted**, even while still fresh.
- `no-store`: entry must not be stored to be reused at all.

### 7.3. `stale-while-revalidate`

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

A cache supporting this extension may serve stale within the permitted window while initiating background revalidation. This is **not** a promise that the client immediately gets the new version, nor a license to serve stale indefinitely. Once outside the stale window or forbidden by policy, the cache must take another appropriate path.

### 7.4. `stale-if-error`

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

A supporting cache may use a stale stored response within bounds when upstream encounters eligible errors. For public content like product announcements, this policy can reduce user-visible errors; for access rights, balances, payment status, or results requiring accuracy, stale data can **violate the business contract**.

### 7.5. `no-cache` when offline: can a cached copy be displayed?

If a response carries `no-cache` and the browser loses network connectivity, a compliant HTTP cache **must not simply return an unvalidated stored response just because it is offline**. An application can design an **offline-first feature** using a service worker/other storage under a separate contract, yet must not call that valid `no-cache` reuse in the HTTP cache. If the UI chooses to display a “last viewed version,” it must clearly label **stale/offline data** and enforce security boundaries.

### 7.6. Stale usage table

| Entry state | Can return immediately? | Keep in mind |
| --- | --- | --- |
| Matching, fresh, no forced validation | **Yes** | Valid cache HIT subject to remaining conditions |
| Matching, fresh, yet response `no-cache` | **No**, before validation | TTL does not beat no-cache |
| Matching, stale, has ETag | Usually must validate | `304` allows reusing old body |
| Matching, stale, no validator | Usually must fetch anew | Do not guess content is unchanged |
| Stale + request `max-stale` | **May**, if all constraints allow | Does not override must-revalidate |
| Stale + `stale-while-revalidate` | **May**, within window and if supported | Background refresh not guaranteed in every cache |
| Stale + `must-revalidate` | No before successful validation | Do not serve stale on upstream failure |
| Response `no-store` | No valid stored response to reuse | Storage forbidden from the start |

## 8. Authorization, Cookie, and personal data: right user before fast response

### 8.1. Shared caches must account for `Authorization`

Request:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-token-a

```

Shared HTTP caches have special restrictions when a request contains `Authorization`; only suitable conditions and response directives can allow storing/reuse under the protocol. Never assume “GET request, origin returned 200” is enough.

- `private`: shared cache must not store the response.
- `no-store`: neither private nor shared cache may store.
- `public` or certain other directives can allow shared caching per rules, **yet do not certify that the data is genuinely public in business terms**.
- `Vary: Authorization` is not proof that a CDN can safely authenticate users or isolate tenants.

**Safe default:** account-scoped endpoints like `/me`, `/orders/mine`, or `/account/balance` should avoid shared HTTP caching unless a thoroughly verified authorization/cache-key design exists.

### 8.2. Cookie is not an automatic partition key in every cache

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

The origin may render the dashboard by session. Yet a shared cache with a custom rule keying solely by URL may return A's response to B if privacy is ignored. There is no universal HTTP rule stating that **every request with a Cookie automatically disables caching**. Explicit `private`/`no-store` for user content and appropriate CDN policies are necessary.

`Set-Cookie` in a response also **does not automatically forbid every HTTP cache by standard**. Some vendors avoid caching responses with cookies by default, yet never rely on that as a security guarantee.

### 8.3. `Vary: Cookie` does not replace permissions

Selecting stored variants by cookie can cause the cache to store massive numbers of entries and retain private data in shared storage. Even with exact variant matching, **the cache must still be permitted to store/reuse** the response and access control must hold. Never turn on `Cache-Control: public` for a personal page just by adding `Vary: Cookie` or `Vary: Authorization`.

### 8.4. Account switching and logout

A browser private cache can store `Cache-Control: private, max-age=600`. When User A logs out and User B uses the same browser profile, `private` **does not promise the browser automatically deletes stored bodies**. The application must:

- Evaluate whether the data should use `no-store` from the start.
- Clear client state/query caches and session-scoped data on logout.
- Test Back/Forward navigation, bfcache, service workers, offline, and account switching.
- Never assume a CDN purge clears browser local caches.
- Keep authentication/authorization at the origin and every data-reading API.

### 8.5. Multi-tenant shared caching

If a SaaS returns `GET /settings` differently per tenant under the same URL, a URL-only shared cache can leak data.

Before allowing shared caching, ask:

1. Is the tenant identified by **authenticated** information or a client-supplied header?
2. Is the response permitted to be shared across tenants?
3. If shared only within a tenant, are cache keys/partitions tested end-to-end and protected against spoofing?
4. Does the CDN have custom rules bypassing `Vary`/`Cache-Control`?
5. When updating one tenant, is invalidation properly scoped?

Without certain answers, **do not use a shared HTTP cache for per-tenant responses**. Consider a tenant-isolated application data cache with proper access controls instead, which is a separate layer.

## 9. Interactions with method, status, redirect, and resource mutations

### 9.1. Caching is not just `200`

Several status codes are cacheable under applicable semantics, including cached redirects and negative responses. Never assume “only 200 is cacheable”; equally, never assume “every listed status defaults to fresh for one hour.”

| Case | Storing considerations | Reuse considerations |
| --- | --- | --- |
| Public GET `200` | May store if eligible | Must match and be fresh/validated |
| GET `404` | Can be negatively cached per rules | Watch out for newly created resources still getting cached 404 |
| `301` / `308` redirect | Redirect responses can be cached | Freshness/Location must stay accurate; following redirect makes a new request |
| `206 Partial Content` | Caching partial representations has strict rules | Do not splice ranges from two different representation versions |
| `304 Not Modified` | Validation result with no content | Updates/reuses matching stored response |
| `204 No Content` | Has no body, can have caching semantics | Do not parse JSON; handle per semantics |
| `401` / `403` | Permissions and error bodies can be per-user | Do not shared-cache under a generic URL |
| `503` / `504` | Upstream errors per semantics | Do not arbitrarily reuse stale if forbidden by directives/policy |

### 9.2. A cached redirect differs from the destination URL's response

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/docs
Cache-Control: public, max-age=3600

```

A cache can store **the redirect response**. A client following `Location` will execute a **new HTTP request** to another target URI; method/credentials/cache policy for the destination must be evaluated separately. If the redirect target changes early, a still-fresh stored redirect can keep sending clients to the old target.

### 9.3. Mutations and invalidation

Suppose a client previously ran `GET /v1/products/42` and then sends:

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"price":199}
```

When an **unsafe method request passes through a cache** and receives an appropriate non-error response, HTTP defines **invalidation rules** for stored responses of the target URI and certain related URIs under specific conditions. However:

- There is no guarantee every cache on the Internet automatically learns of data changes if the mutation did not pass through them.
- Purging a CDN does not force browser local caches to delete immediately.
- A DB update does not automatically change an ETag if the server builds validators poorly.
- If an API requires strong “read-your-writes,” design mechanisms guaranteeing clients see fresh data rather than hoping for a short TTL.

### 9.4. Cached responses must honor the new request's semantics

A GET with `Range`, `If-None-Match`, or other conditional fields may require `206`, `304`, or `200` depending on the conditions. A cache must not simply hand back an old body while ignoring request semantics.

Similarly, a HEAD request does not want a stored GET response body; a compliant caching implementation must construct a response suited to **HEAD** (metadata, no content) if reusing a permitted stored response. Do not confuse “GET and HEAD share the same URI” with “both send the same body.”

### 9.5. HTTP/2 and HTTP/3 do not bypass conditions

HTTP/1.1 has text requests/headers, HTTP/2 has `:method`/`:authority`/`:status` with HEADERS/DATA, and HTTP/3 has QUIC streams and QPACK. Those framing/transport differences **do not allow a shared cache to ignore `private`, `no-store`, or `Vary`**.

Likewise, **HTTP connection reuse** can make requests faster while still sending them to the origin; only **response reuse** can avoid an origin exchange. When evaluating hit ratio, keep these mechanisms distinct.

## 10. Observing whether a response was stored or reused

**Response headers alone do not prove a cache HIT.** They indicate eligibility and constraints; whether a cache actually stores or reuses must be observed at the relevant cache tier.

### 10.1. Key signals

| Signal | Which decision does it inform? | What cannot be inferred |
| --- | --- | --- |
| `Cache-Control: no-store` | **Store:** storage forbidden per semantics | That data does not exist in logs or app state |
| `Cache-Control: private` | **Store:** shared cache must not store | That browser definitely cached it |
| `Cache-Control: public` | **Store:** eligible for shared caching if other conditions met | That data is truly public or CDN definitely HIT |
| `Cache-Control: no-cache` | **Reuse:** must validate before reuse | That it cannot be stored |
| `max-age`/`s-maxage` | **Reuse:** freshness lifetime | That response is fresh starting from client receipt, ignoring `Age` |
| `Date`/`Age` | **Reuse:** contributes to computing current age | That the server took that many seconds to process |
| `ETag`/`Last-Modified` | **Revalidation:** enables conditional requests | That the cache actually revalidated |
| `Vary` | **Reuse:** defines secondary matching | That the server enforced authorization properly |
| `Cache-Status` | Observes cache behavior if implemented | That every cache tier emits the same header |
| `Via`/vendor `X-Cache` | Intermediary/implementation trace | That a `HIT` status means the exact same thing across all vendors |
| Browser DevTools cache source | Distinguishes local HIT from network transfer | Whether the CDN had a HIT on that request |
| Origin access logs | Shows which requests actually reached the origin | That absence from origin logs always means a cache HIT |

### 10.2. Three curl commands, three different questions

Suppose you are permitted to call `https://example.com/` (documentation address; actual output depends on reality).

**Inspect response headers (GET):**

```bash
curl -i https://example.com/
```

**Request HEAD instead of GET:**

```bash
curl -I https://example.com/
```

`-I` actually sends `HEAD`; never assume HEAD shares the exact same processing path or caching behavior as GET.

**Measure TTFB and transfer time:**

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:** use `curl.exe` to avoid the PowerShell `curl` alias:

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

**Do not conclude:** two curl runs both returning `200` with the second faster means an HTTP cache HIT occurred. Speed can differ due to network, TLS session resumption, proxy pools, server load, or another cache layer. Ordinary `curl` **does not retain a response cache** across invocations like a browser.

### 10.3. Sending `If-None-Match` does not create automatic caching

Suppose a real endpoint returned `ETag: "v7"`. You can send:

```bash
curl -i -H 'If-None-Match: "v7"' \
  https://example.com/catalog
```

The server may return `304` if the ETag matches and the representation has not changed. However, `curl` does not retrieve an old body for you after `304`; a cache implementation or client code **that already stored the representation** and handles valid reuse is needed. The `/catalog` path is illustrative only and does not claim such an endpoint exists on `example.com`.

### 10.4. Browser DevTools for observing private cache

A workflow:

1. Open DevTools → **Network**, keeping **Disable cache** unchecked for normal observation.
2. Pick a cacheable static asset; note `Cache-Control`, `Vary`, `Age`, `ETag`, transferred size, and source.
3. Reload while the entry is fresh; check for “from memory cache/disk cache” indicators.
4. Try normal reload/hard reload and inspect request directives/conditional headers; browser behavior can vary by version.
5. If a CDN is present, record the edge cache status for requests the browser **actually sent over the network**, and cross-check origin access logs.
6. For private/no-store endpoints, test with dummy accounts and never share tokens/logs containing sensitive data.

Service workers, bfcache, browser cache partitioning, and connection reuse can change measurements. Do not equate every type of browser cache with the **automatic HTTP cache**.

### 10.5. KPIs separating storage and reuse

- **Store rate / eligibility:** how many responses are storable, and how many are actually stored?
- **Fresh HIT ratio:** how many matching requests are answered immediately without calling upstream?
- **Revalidation rate and 304 ratio:** how many requests require upstream validation, and how many avoid re-downloading the body?
- **Byte hit ratio:** what fraction of bytes are served from stored data per the cache's definition?
- **Origin request offload:** how many origin exchanges are eliminated, factoring in all cache tiers?
- **Latency p50/p95/p99:** TTFB and total download broken down by cache status and response size.
- **Eviction/expiry:** entries deleted for quota differ from stale entries whose body is still retained.

If `GET /profile` has `no-store` and CDN HITs equal 0, that is **the desired safe outcome**, not a bug needing a higher hit ratio.

## 11. Java Lab: four distinct store/reuse policies

This lab uses **JDK 11+** with `com.sun.net.httpserver.HttpServer`, bound to `127.0.0.1:8093`. It is an **illustrative origin server**, not a caching proxy or a full implementation of RFC HTTP caching.

Four endpoints:

| Endpoint | Response policy | What to observe |
| --- | --- | --- |
| `GET /public` | `public, max-age=30, s-maxage=120` + `Vary: Accept-Language` + ETag | Storable in both private/shared; variant must match |
| `GET /revalidate` | `public, no-cache` + ETag | Storable, yet reuse requires validation |
| `GET /private` | `private, max-age=30` + `Vary: Authorization` | Private cache may store; shared cache must not |
| `GET /no-store` | `no-store` | HTTP caches must not store |

Warning: `Bearer demo-a` and `demo-b` are two **mock strings** in this exercise, not production authentication. The lab has no HTTPS, real authorization, rate limiting, broker, database, or durable storage. Run only on loopback and never use real data.

### 11.1. Code `CacheStoreReuseLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;

public class CacheStoreReuseLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8093), 0);
        server.createContext("/", CacheStoreReuseLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8093");
    }

    private static void handle(HttpExchange exchange)
            throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(exchange, 405, "{\"error\":\"use_get\"}");
                return;
            }

            String path = exchange.getRequestURI().getPath();
            switch (path) {
                case "/public":
                    publicCatalog(exchange);
                    break;
                case "/revalidate":
                    mustValidate(exchange);
                    break;
                case "/private":
                    privateProfile(exchange);
                    break;
                case "/no-store":
                    noStore(exchange);
                    break;
                default:
                    exchange.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(exchange, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            exchange.close();
        }
    }

    private static void publicCatalog(HttpExchange exchange)
            throws IOException {
        String acceptLanguage = exchange.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = acceptLanguage != null
                && acceptLanguage.toLowerCase(Locale.ROOT)
                                 .startsWith("vi");
        String etag = vi ? "\"catalog-vi-v1\"" : "\"catalog-en-v1\"";
        String json = vi
                ? "{\"title\":\"Danh muc\",\"items\":[]}"
                : "{\"title\":\"Catalog\",\"items\":[]}";

        exchange.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30, s-maxage=120");
        exchange.getResponseHeaders().set(
                "Vary", "Accept-Language");
        exchange.getResponseHeaders().set("ETag", etag);

        if (etag.equals(exchange.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            exchange.sendResponseHeaders(304, -1);
            return;
        }
        sendJson(exchange, 200, json);
    }

    private static void mustValidate(HttpExchange exchange)
            throws IOException {
        String etag = "\"always-validate-v1\"";
        exchange.getResponseHeaders().set(
                "Cache-Control", "public, no-cache");
        exchange.getResponseHeaders().set("ETag", etag);

        if (etag.equals(exchange.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            exchange.sendResponseHeaders(304, -1);
            return;
        }
        sendJson(exchange, 200, "{\"mode\":\"must_validate\"}");
    }

    private static void privateProfile(HttpExchange exchange)
            throws IOException {
        String token = exchange.getRequestHeaders()
                .getFirst("Authorization");
        String user;
        if ("Bearer demo-a".equals(token)) user = "A";
        else if ("Bearer demo-b".equals(token)) user = "B";
        else {
            exchange.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            sendJson(exchange, 401, "{\"error\":\"unauthorized_demo\"}");
            return;
        }

        exchange.getResponseHeaders().set(
                "Cache-Control", "private, max-age=30");
        exchange.getResponseHeaders().set(
                "Vary", "Authorization");
        sendJson(exchange, 200,
                "{\"user\":\"" + user + "\",\"profile\":\"demo\"}");
    }

    private static void noStore(HttpExchange exchange)
            throws IOException {
        exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");
        sendJson(exchange, 200, "{\"value\":\"demo-sensitive\"}");
    }

    private static void sendJson(
            HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

Run in your terminal:

```bash
javac CacheStoreReuseLab.java
java CacheStoreReuseLab
```

If a modular JDK environment requires it, add `--add-modules jdk.httpserver` when compiling/running. If port 8093 is occupied, change the port in the source and test URLs.

### 11.2. What the lab proves and does not prove

The origin code can return `304` when `If-None-Match` **exactly equals the lab's single ETag**. This is a deliberately simplified conditional parser. Production HTTP must handle ETag lists, weak comparisons, wildcard `*`, precondition precedence, method semantics, and exact representation selection.

The lab **does not implement a cache**. It does not decide whether a browser/CDN actually stores responses or HITs. `Cache-Control` is a protocol instruction; the actual cache performing storage/reuse is what must be verified in implementation.

`Content-Length` is set by the server library from `bytes.length` when sending a body; `304` uses the no-body path. Never use Unicode character counts or socket read counts as standard content framing.

## 12. Hands-on four branches: store, validate, deny, and variant mismatch

With the Java lab running, open another terminal. Use **`curl.exe` on Windows PowerShell** to avoid the `curl` alias in some versions.

### 12.1. Public response: eligible to store, yet does not prove HIT

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8093/public

curl -i -H 'Accept-Language: en' \
  http://127.0.0.1:8093/public
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8093/public"
curl.exe -i -H "Accept-Language: en" "http://127.0.0.1:8093/public"
```

Expected:

- Both return HTTP `200 OK` and `Cache-Control: public, max-age=30, s-maxage=120`.
- The vi response has `ETag: "catalog-vi-v1"`; en has `ETag: "catalog-en-v1"`.
- `Vary: Accept-Language` indicates the vi body must not be chosen automatically for the en request.
- These are **two exchanges to the lab origin**; there is no CDN in the architecture, so shared cache HITs cannot be measured from these two commands.

### 12.2. `no-cache`: storable, yet not reusable before validation

**Linux/macOS:**

```bash
# First time: 200 response, body and ETag
curl -i http://127.0.0.1:8093/revalidate

# Conditional GET: 304 response because ETag matches
curl -i -H 'If-None-Match: "always-validate-v1"' \
  http://127.0.0.1:8093/revalidate
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8093/revalidate"
curl.exe -i -H 'If-None-Match: "always-validate-v1"' "http://127.0.0.1:8093/revalidate"
```

**Detailed explanation:**

- `Cache-Control: public, no-cache` does not forbid storing.
- For a compliant cache to reuse the stored body on a later request, **successful validation is required**.
- The lab responds `304` because the validator matches; a `304` body is not an empty JSON body to parse.
- `curl` **does not automatically store representations** across commands. You manually sent the ETag in the second command; that tests a **conditional request**, not end-to-end HTTP caching.
- When a real cache receives `304` and holds a matching stored body, it updates metadata and then reuses per rules.

### 12.3. `private`: same URI yet two users

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8093/private

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8093/private

curl -i http://127.0.0.1:8093/private
```

On Windows, switch to `curl.exe` and use double quotes for URLs/headers as shown earlier.

Expected:

| Request | Status | Policy | Meaning |
| --- | --- | --- | --- |
| `Bearer demo-a` | `200` | `private, max-age=30` | Response for A; shared cache must not store |
| `Bearer demo-b` | `200` | `private, max-age=30` | Response for B; shared cache must not store |
| No bearer | `401` | `no-store` | Denial response; do not store in HTTP cache |

`Vary: Authorization` assists matching in caches **permitted to store** the response; it **does not turn `private` into `public`**. This example strictly does not depict a production authentication model.

### 12.4. `no-store`: no stored response may be created

```bash
curl -i http://127.0.0.1:8093/no-store
```

The response has:

```http
Cache-Control: no-store
```

Even though the body content is static in the lab, a compliant HTTP cache **must not store** it just because the method is GET and status is `200`. An HTTP cache does not evaluate “this content doesn't change” to override `no-store`.

### 12.5. Request `Cache-Control: no-store` also governs storing

```bash
curl -i -H 'Cache-Control: no-store' \
  http://127.0.0.1:8093/public
```

The origin can still return `200` with `Cache-Control: public, max-age=30, s-maxage=120`, because the lab **does not implement a cache**. Yet the request directive `no-store` means a compliant cache **must not store that exchange's request/response** per semantics. Never claim the origin was forced to emit `Cache-Control: no-store`: request and response `Cache-Control` live in **two different messages**.

### 12.6. Expected result matrix

| Test | Storable in browser? | Storable in shared CDN? | Directly reusable? |
| --- | --- | --- | --- |
| `/public` normal GET, matching variant | May | May | Only if entry stored, fresh, and not forced to validate |
| `/public` GET vi with stored en variant | Stored en still exists | Stored en still exists | **Do not serve en for vi** when `Vary` mismatches |
| `/revalidate` first GET | May | May | **No** before successful validation on reuse |
| `/revalidate` conditional GET, receives `304` | May update stored entry | May update stored entry | May reuse old body matching validator |
| `/private` bearer A | May | **No** | Browser must match exact request context/policy |
| `/no-store` | **No** | **No** | No valid stored entry |
| `/public` request sending `no-store` | Do not put this exchange's response in cache | Do not put this exchange's response in cache | Do not use this exchange's result to answer later requests |

**Note:** “May” in the table still requires meeting all conditions, storage policy, and facing no additional restrictions. A response may be eligible to store yet actually skipped due to unsupported cache features, exhausted quota, or bypass rules.

## 13. Java HttpClient: simulating manual validation rather than having a built-in HTTP cache

Java 11+ `java.net.http.HttpClient` supports connection pooling and HTTP/1.1/2 depending on client/server, yet **does not automatically provide a browser-style persistent HTTP response cache** just by creating an `HttpClient` object. The snippet below stores a body and ETag manually in application variables and then performs a conditional GET.

Create `ManualValidationClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualValidationClient {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
                "http://127.0.0.1:8093/revalidate");

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest firstRequest = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                firstRequest, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200, got " + first.statusCode());
        }

        String storedBody = first.body();
        String etag = first.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("Initial status: " + first.statusCode());
        System.out.println("Stored ETag: " + etag);
        System.out.println("Stored body: " + storedBody);

        HttpRequest validationRequest = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("If-None-Match", etag)
                .GET()
                .build();

        HttpResponse<String> next = client.send(
                validationRequest, HttpResponse.BodyHandlers.ofString());

        if (next.statusCode() == 304) {
            System.out.println("304: reuse previous stored body");
            System.out.println(storedBody);
        } else if (next.statusCode() == 200) {
            storedBody = next.body();
            System.out.println("200: new representation");
            System.out.println(storedBody);
        } else {
            System.out.println("Unexpected status: "
                    + next.statusCode());
        }
    }
}
```

Run:

```bash
javac ManualValidationClient.java
java ManualValidationClient
```

**Limitations and lessons:**

1. The variables `storedBody` and `etag` are manual storage managed by **the code itself**, not a compliant cache.
2. `304` contains no new JSON content; the program prints `storedBody` again.
3. If the server changes the resource and ETag, it must return `200` with the new representation per condition; real caching code must update both ETag and metadata (the demo only prints the new body).
4. A production HTTP cache also needs `Vary`, `Date`/`Age`, freshness, status/method, `Authorization`, `no-store`, content coding, eviction, validators, and concurrency control. Never copy a two-variable demo into a multi-user HTTP cache.
5. Reusing the same `HttpClient` can reuse the connection, yet the second request **still travels over the network to the lab server**. Connection reuse is not response reuse.
6. The lab server checks ETag via exact string equality for **a single validator**, lacking full support for weak/list/wildcard; this limitation is stated explicitly to avoid confusing it with production protocol handling.

### 13.1. When an actual cache is needed

To verify real cache HITs and private vs. shared behavior, use a browser HTTP cache or deploy/place an **authorized caching proxy** in front of the origin lab. Then inspect each layer's telemetry, such as `Cache-Status` if supported or vendor HIT/MISS logs, and cross-check origin access logs. Never claim `curl -i` alone created a shared cache just because the response has `public`.

## 14. Case studies: why can “stored” still mean “not returnable”?

### 14.1. Response has ETag yet `no-store`

```http
HTTP/1.1 200 OK
Cache-Control: no-store
ETag: "secret-v1"
Content-Type: application/json

{"note":"demo"}
```

**Analysis:** `ETag` is only a validator; it does not make storing a `no-store`-prohibited response valid. A compliant HTTP cache creates no stored entry for that exchange.

### 14.2. `no-cache` still saves bytes on 304

A browser has stored a `Cache-Control: private, no-cache` and `ETag: "profile-v3"` response. The next GET revalidates and the origin returns `304`.

**Analysis:** **Storable** in the private cache, **reuse requires prior validation**. Upon valid validation, the stored old body can be used, avoiding re-downloading the whole payload. Shared caches still must not store because of `private`.

### 14.3. Fresh public entry yet wrong language

The CDN holds Vietnamese `/catalog`, `max-age=300` still valid, response has `Vary: Accept-Language`. A new request sends `Accept-Language: en`.

**Analysis:** The entry is still fresh yet **does not match** the request. The Vietnamese copy must not be returned just because the URL matches; find an en variant or contact upstream.

### 14.4. Browser stale while CDN still fresh

Origin emits `Cache-Control: public, max-age=60, s-maxage=600`. The CDN delivers a response with `Age: 120`.

**Analysis:** The CDN may still be fresh under `s-maxage` while the browser treats the response as stale under `max-age`. Do not reset age to 0 when passing from CDN to browser. A new GET/revalidation can be answered by the CDN without needing the origin.

### 14.5. Request `no-cache` hits a fresh stored entry

The CDN holds a `max-age=300` entry at age 20 seconds, yet the client sends `Cache-Control: no-cache`.

**Analysis:** The cache must evaluate the directive **in the request** and validation semantics rather than looking only at response TTL and returning an unvalidated entry. This is **not a cache purge command**; the entry can still be retained.

### 14.6. CDN gets a HIT on User A's profile

A caching proxy is configured to ignore `Cache-Control: private` and cache `GET /v1/me` by URL. User B requests the same URL and receives A's body.

**Analysis:** Violates both store/reuse and user boundaries—a security incident. Disable the cached route, purge entries, investigate impact scope, fix auth/cache policy, and test multiple identities.

### 14.7. Server changes body yet forgets to change ETag

Origin updates JSON from version 7 to 8 while still emitting ETag `"v7"`. A cache revalidates stored v7 and receives an erroneous `304`.

**Analysis:** The cache may keep serving the stale body because the origin gave a wrong validator. Update ETag/version accurately whenever the representation changes; caches do not automatically detect DB mutations.

### 14.8. Cached `404` after file is created

A client GETs `/reports/42` before the job finishes; origin returns `404` and the cache stores it per rules. Seconds later the file appears, yet the cache keeps returning the still-fresh negative response.

**Analysis:** Status `404` can have caching semantics; if a resource is created later, use a low TTL, invalidation, or a clear job-status contract. Never infer from a cached 404 that the origin currently lacks the file.

### 14.9. `301` or `308` still redirects to old target

Origin previously returned a cached redirect `Location: /old-target`, later switched to another target.

**Analysis:** **A redirect response** can be a stored response. A cache is allowed to reuse it when eligible, while the client following it makes a new HTTP request to the target. Freshness and a rollback/invalidation plan are needed.

### 14.10. Shared HIT yet file still downloads slowly

CDN fresh HIT on a 500 MB file with great TTFB, yet client network is slow.

**Analysis:** Shared caching avoids origin transfer, not CDN→client transfer bytes. Measure both TTFB **and** total download; consider HTTP Range/`206` under proper conditions instead of merely raising TTL.

### 14.11. Stale `must-revalidate` entry during origin downtime

An entry exceeds freshness, the response carries `must-revalidate`, and upstream is currently unreachable.

**Analysis:** The stale copy must not be used as fresh without successful validation. The cache still holding the body on disk grants no right of reuse.

### 14.12. Curl measures fast over HTTP/3 despite `no-store`

A client connects via QUIC/HTTP/3 to the CDN and gets `200` in 40 ms; the response carries `Cache-Control: no-store`.

**Analysis:** Fast connection/route **does not prove a cache HIT**. HTTP/3 does not alter store/reuse conditions; inspect actual cache telemetry.

## 15. Self-check questions

### Q1. Once a cache has stored a response, is a subsequent GET always allowed to serve it?

**No.** Method/URI/`Vary` must match, permissions must match, and it must be fresh or have successful validation / a valid stale exception.

### Q2. Does `no-cache` mean “do not store”?

**No.** It may be stored, yet must validate before reuse.

### Q3. Can `no-store` be overridden by `max-age=3600`?

**No.** A response forbidden from storage must not be stored just because it carries another TTL.

### Q4. Does `private` allow a CDN to store the response for a single user?

**No under standard shared HTTP cache semantics.** `private` prevents shared caches from storing full responses; private browser caches may store if eligible.

### Q5. Does `public` guarantee the data contains no PII?

**No.** It is a caching directive, not a security audit result.

### Q6. Does `Vary: Accept-Language` allow a cache to serve a vi copy to an en request?

**No.** It requires matching the variant by that field.

### Q7. Does `Vary: *` mean automatically caching every request header combination?

**No.** It prevents selecting a stored response as an ordinary matching variant.

### Q8. Is `ETag` a TTL?

**No.** ETag is a validator for revalidation, not a freshness lifetime.

### Q9. Does `304 Not Modified` carry a new JSON body?

**No.** The cache uses the matching stored body after valid validation.

### Q10. Can a fresh response with `no-cache` be reused immediately?

**No.** Validation is still mandatory before reuse.

### Q11. Can a stale response with `must-revalidate` be returned when the origin is down?

**Not arbitrarily.** Validation must succeed under the directive's constraints.

### Q12. Can `404 Not Found` be cached?

**Yes**, under applicable conditions, yet care is needed for newly created resources.

### Q13. Does `Set-Cookie` automatically forbid every HTTP cache from storing the response?

**There is no such absolute blanket rule.** Vendor policy may restrict it; private data needs an explicit appropriate policy.

### Q14. Does a request `Cache-Control: no-store` force the origin to emit a `no-store` response?

**No.** The request directive binds cache behavior for that exchange; it does not rewrite response headers.

### Q15. Do both browser HIT and CDN HIT eliminate client–CDN network transfer?

**No.** A browser HIT may stay off the network; a CDN HIT still transfers the response to the browser.

### Q16. Does HTTP/2 connection reuse mean response reuse?

**No.** Connection pooling is transport-level; response caching is HTTP content-level.

### Q17. Do `Age: 90` with `max-age=60` give the browser 60 fresh seconds starting on receipt?

**No.** The response already has age; the browser must compute current age.

### Q18. Does manually sending `If-None-Match` via curl prove curl cached the body?

**No.** That is a conditional request; application code or a caching layer must store body and metadata separately.

### Q19. Is shared caching per-tenant data safe using only `Vary: Authorization`?

**No.** Eligibility, identity, key, backend authorization, and isolation must be controlled; default to private/no-store until proven safe.

### Q20. Does purging the CDN clear every browser local cache?

**Not guaranteed.** Each cache tier has its own lifecycle; versioned URLs are useful for immutable assets.

### Q21. Is a cacheable response guaranteed to be stored by the cache?

**No.** A cache can skip it due to capacity, policy, or capability.

### Q22. Does a cache entry sitting on disk mean it can be reused right away?

**No.** A stale or `no-cache` entry may need successful validation before reuse.

## 16. Operational checklist in STORE → REUSE order

### 16.1. When a new response arrives: check STORE

1. **Cache tier:** is this a private browser cache or a shared CDN/reverse proxy?
2. **Method:** is the request method understood and does it have appropriate caching semantics?
3. **Final status:** does the status code belong to cases allowing caching under applicable conditions?
4. **Request directive:** is `Cache-Control: no-store` forbidding storing this exchange?
5. **Response directive:** is `Cache-Control: no-store` present?
6. **Private/shared:** did a shared cache receive a `private` response?
7. **Authorization:** does the request have `Authorization` imposing shared caching restrictions?
8. **Content:** does the response carry cookies, personal accounts, tenant scope, or tokens needing `private/no-store`?
9. **Basis for cacheability:** is there an explicit directive, `Expires`, or suitable allowed status/heuristic?
10. **Variants:** are `Vary`, URI/query, and content negotiation properly reflected?
11. **Implementation:** could the cache store it yet be blocked by quota, size, vendor policy, or bypass rules?
12. **Evidence:** does telemetry confirm the entry was actually stored, or did you only see a `public` response?

### 16.2. When a new request arrives: check REUSE

1. Does a stored response match **method and target URI**?
2. Do `Vary`, scheme, authority, query, and partition match the new request?
3. Do credentials/identity/tenant make the response unsuitable for this recipient?
4. Does the request carry `no-cache`, `max-age`, `min-fresh`, or specific preconditions?
5. Does the stored response carry `no-cache` or a directive forcing validation?
6. Is `current_age` within freshness per `max-age`/`s-maxage`/`Expires`?
7. If fresh, are all conditions for direct reuse satisfied?
8. If stale, is there a **permitted stale exception**, or must it revalidate/fetch anew?
9. If validation is needed, is there a usable `ETag`/`Last-Modified`?
10. Was `304` applied to the right stored representation and was metadata updated?
11. If upstream returned a new representation, were **STORE conditions** re-evaluated?
12. If the request is HEAD, Range, or conditional, did the cache generate a semantically valid response?
13. If body transfer failed, did you avoid marking an incomplete response as a successful cache HIT?
14. Does the cache tier have logs/`Cache-Status`/DevTools proving actual HIT, MISS, or revalidation?

### 16.3. Policy selection table for common endpoints

| Content type | Reference response policy | Store conditions | Reuse conditions |
| --- | --- | --- | --- |
| Hashed JS/CSS in URL | `public, max-age=31536000, immutable` | May private/shared | Fresh and exact URL; change URL when bytes change |
| Public catalog | `public, max-age=30, s-maxage=300, Vary: Accept-Language` | May private/shared | Exact variant and freshness/validation |
| Low-sensitivity profile | `private, max-age=30` | May private, **not shared** | Matches browser context and still fresh |
| Profile needing fresh check each time | `private, no-cache` + ETag | Private may store | Must validate before reuse |
| Balances or tokens | `no-store` | Do not store in HTTP caches | No valid stored response |
| Public JSON always validated | `public, no-cache` + ETag | May private/shared | Validation before reuse |
| Deliberate `404` negative caching | Suitable TTL + update control | May if eligible | Avoid cached 404 masking newly created resource |
| `Vary: *` | Subject to all other storage conditions | Do not assume storage forbidden by default | Must not be re-selected as a normal matching variant |
| Stale `must-revalidate` entry | May remain in storage | Not a deletion issue | Do not reuse before successful validation |

Every “May” cell implies **all specific HTTP and policy conditions must be satisfied**, not that the cache may ignore security.

### 16.4. Investigating a cache returning wrong data

1. Pause the suspect cached route/purge per runbook; prioritize **correctness and security**.
2. Compare origin direct, CDN edge, and browser local for **the same request identity and URI**.
3. Inspect key/`Vary`/query/authority and uncontrolled inputs.
4. Check whether `private`/`no-store` was overridden by CDN rules.
5. Check whether ETag/Last-Modified updates properly when the representation changes.
6. Look for cached `301`/`308` and `404` with stale-causing TTLs.
7. Check browser logout/user switch and multi-tenant isolation.
8. Write regression tests across multiple users, variants, requests, and statuses.

### 16.5. Investigating a cache that is not fast enough

Measure separately **fresh HIT, stale revalidation, MISS, bypass, response body bytes, origin request offload, TTFB, and p95/p99**. Many entries may be stored without matching requests; or CDN HITs occur while clients still download huge files slowly. Never attribute speedups from TCP/TLS/QUIC reuse to HTTP cache HITs.

## 17. Summary: two decisions in the exact order

**Conditions for storing (store)** determine whether an HTTP response may be placed into this cache. They are governed by request method, response status, request/response cache directives, private/shared scope, authorization, personal data, and implementation policies. **A cacheable response does not mean the cache actually stored it.**

**Conditions for reusing (reuse)** determine whether a stored response may be returned for the current request. They require matching method/URI/`Vary`, proper permission scope, sufficient freshness or successful validation, plus stale constraints and message semantics. **Having a stored response does not mean it can be used right away.**

Principles to remember:

- **`no-store` forbids storage; `no-cache` allows storage under eligible conditions yet forces validation before reuse.**
- **`private` prevents shared caching; `public` does not by itself prove data is genuinely public.**
- **A fresh entry with the wrong URI/variant/identity must not be reused.**
- **A stale entry may remain in storage to revalidate; `304` sends no new JSON body.**
- **`max-age`, `s-maxage`, `Date`, and `Age` create age semantics**, rather than resetting TTL at each hop.
- **Stale may be used only under permitted conditions; `must-revalidate` and request `no-cache` must be respected.**
- **Browser HIT, CDN HIT, connection reuse, and application cache are distinct mechanisms.**
- **HTTP/1.1, HTTP/2, and HTTP/3 do not change core store/reuse rules.**
- **Cacheability differs from actual storage; storage differs from reuse.** Measure and verify both.

To optimize without introducing bugs, always ask in sequence: **“May this response be stored in this cache?”** and **“May this stored response be used to answer this specific request right now?”**. Answering both clearly lets you reduce latency and origin load while avoiding stale data, wrong representations, and information leaks across the HTTP client–server journey.
