# Cache-Control: max-age, s-maxage, public, and private

A REST API serves a product catalog to thousands of customers. Every page load queries the same catalog data, placing unnecessary load on the database and application. The team adds **Cache-Control: public, max-age=300** so browsers and the CDN reuse responses. Performance improves, but soon the team notices the account info API also serves data through the shared cache because the same configuration was copied over. A logged-in user risks receiving someone else's content.

The question is not **whether a REST API should be cached**, but **who may store the response, for how long, for which requests it may be reused, and when data accuracy must be re-verified**. The **max-age**, **s-maxage**, **public**, and **private** directives in HTTP Cache-Control are the core tools for expressing these decisions.

This lesson belongs to the **Caching** chapter of the **INTEGRATION_API_REST** module. It follows HTTP Semantics and HTTP Caching (specifically **RFC 9110 and RFC 9111**), integrating URI/resource design, HTTP status codes, ETags, authorization, Spring Boot, and path testing across browsers, reverse proxies, CDNs, and the origin.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **private caches** such as browser caches from **shared caches** such as proxies/CDNs, along with the conditions for storing and reusing HTTP responses.
2. Independently explain **max-age**, **s-maxage**, **public**, **private**, and how they combine.
3. Calculate freshness from illustrative values of **Date**, **Age**, and freshness lifetime; avoid mistaking TTL for a guarantee that data stays valid forever.
4. Design headers for public catalogs, localized data, user-private resources, order status, and immutable content.
5. Distinguish **no-cache**, **no-store**, **must-revalidate**, **ETag/If-None-Match**, and **304 Not Modified** responses from the core directives.
6. Implement and test Cache-Control in **Java/Spring** across browser and CDN scenarios.
7. Identify risks of **cross-user/tenant data leaks**, incomplete cache keys, stale data, and mismatched cache configurations across tiers.

## 2. Which Layers Does Caching Operate On?

An HTTP cache is a component that **stores a storable response** for reuse on equivalent subsequent requests when conditions permit. In a REST API, a request can traverse multiple caches with different policies.

~~~mermaid
flowchart LR
    U["Browser / mobile HTTP client"] --> B[("Private cache")]
    B --> C[("Shared CDN cache")]
    C --> P["Reverse proxy / API gateway"]
    P --> A["Spring REST API"]
    A --> D[("Database")]
    C -.->|"Valid cache hit"| U
    A -.->|"Response + Cache-Control"| C
~~~

The diagram is logical. A browser cache hit may **send no request over the Internet**; a CDN cache hit may **never touch the origin**. Mobile apps may also use separate HTTP caching libraries; not every client caches automatically like a browser.

### 2.1. Two Cache Types Directly Relevant to This Lesson

| Cache Type | Examples | Trust Characteristics |
|---|---|---|
| **Private cache** | Browser HTTP cache, single-user dedicated cache | Serves a single user or private context; may store content unsuitable for shared caches if policy permits |
| **Shared cache** | CDN, shared forward proxy, multi-user reverse proxy cache | May serve multiple clients; must preserve data isolation and obey storage/reuse restrictions |

A CDN with per-user data protection features **does not automatically become a private cache merely because authentication exists**. It remains a shared cache in the HTTP sense if one cache store serves multiple clients. What matters is the storage/serving scope and the corresponding RFC rules.

### 2.2. Which Requests Can Reuse a Response?

The primary cache key involves the **request method** and **target URI**. Request headers listed in **Vary** can add representation-distinguishing dimensions.

For example:

~~~http
GET /v1/products?category=camera HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
~~~

The URI `/v1/products?category=camera` differs from `/v1/products?category=laptop`. If data depends on language, the response may need **Vary: Accept-Language**. If data depends on account or tenant, arbitrarily adding a parameter or Vary **does not guarantee** the cache isolates data according to security policy.

**Note:** implementations may use custom cache keys/partitioning at the CDN. Provider settings might ignore queries, select specific cookies, or alter origin behavior. Therefore, test the **effective cache key** of the deployed product rather than guessing from a single header.

## 3. The Four Most Important Directives

Cache-Control is an HTTP field containing **cache directives**. In responses, they express storage conditions, freshness duration, and cache scope. Requests also have their own directives; distinguish identical names serving different roles.

| Response Directive | Primary Effect | Target Audience | What Must **Not** Be Inferred |
|---|---|---|---|
| **max-age=N** | Freshness lifetime of at most **N seconds** for the response per cache rules | Private and shared caches unless overridden by another directive | Not a guarantee the backend stays unchanged for N seconds |
| **s-maxage=N** | Freshness lifetime of **N seconds for shared caches**, overriding max-age/Expires at shared caches | Shared caches | Does not apply to browsers/private caches as a separate TTL |
| **public** | Affirms the response may be stored in shared caches, including some normally restricted cases | Primarily shared caches | Does not mean data is truly public or requires no authorization |
| **private** | Response must not be stored by shared caches if unqualified; private caches may still store when other conditions allow | Shared/private caches | Does not mean data is encrypted or forces browsers not to store |

Read these four directives as **two separate questions**:

1. **Who can store/reuse?** → public, private, and other HTTP rules.
2. **How long does a stored copy remain fresh?** → max-age, s-maxage, Age, validation, and other policies.

### 3.1. Sample Headers

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Intent: the response is allowed in shared caches; the browser receives a 60-second freshness lifetime, and shared caches receive a 300-second freshness lifetime (if other storage/reuse conditions allow).

~~~http
Cache-Control: private, max-age=30
~~~

Intent: shared caches **must not store** the response; private caches may keep it fresh for up to 30 seconds under HTTP caching rules.

~~~http
Cache-Control: no-store
~~~

Intent: compliant caches **must not store** request/response content covered by the directive; suitable for many sensitive responses.

### 3.2. Syntax and Units

The values of **max-age** and **s-maxage** are non-negative integers in seconds (delta-seconds). For example:

- **max-age=0**: freshness lifetime of 0; typically causes caches to validate before reusing an aged response.
- **max-age=60**: 60-second freshness lifetime.
- **s-maxage=600**: shared caches have a 600-second freshness lifetime.

Never use `max-age=5m`, `s-maxage="1 hour"`, or syntactically invalid values for duration. Never pick TTLs by gut feeling; base them on business stale-data tolerance, change frequency, and invalidation plans.

## 4. max-age: How Long Is a Response Considered Fresh?

In a response:

~~~http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 10:00:00 GMT
Cache-Control: max-age=120
Content-Type: application/json

{"id":"p-42","name":"Camera A","price":1200000}
~~~

**max-age=120** specifies a 120-second freshness lifetime. A compliant cache may reuse the response while it remains **fresh** and meets other conditions (method, URI, Vary, authorization, etc.).

### 4.1. Fresh Does Not Guarantee Accuracy Against the Latest Data

If a product price changes after 30 seconds while a cache holds a **max-age=120** response, the cache may keep serving the old price for the rest of its fresh window. That configuration reflects **tolerance for stale data**, it does not keep the database price frozen.

If the final price must be strictly accurate at checkout, never trust cached catalog prices. **Re-verify prices and sales terms** at the transaction step per business contracts.

### 4.2. Freshness Lifetime and Current Age

A simple model:

\[
\text{fresh if } \text{current\_age} < \text{freshness\_lifetime}.
\]

**current_age** is not measured solely from when the browser received the response. HTTP caches compute age from processing time, Date offset, resident time, and especially the **Age** header provided by intermediate caches. For exercises, you can use Age and elapsed time as an approximation when clocks are reasonable.

Suppose:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Age: 80
~~~

The response already has an approximate age of **80 seconds** when the client receives it; at that moment, remaining freshness is roughly **40 seconds**, rather than restarting a fresh 120 seconds upon arrival. Once 40 seconds pass, the response becomes stale and requires revalidation or a fresh fetch per policy.

**Age** represents the response's estimated age under HTTP caching; never treat Age as an absolute clock proving whether backend data has changed.

### 4.3. Request max-age Differs from Response max-age

A client can send:

~~~http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Cache-Control: max-age=0
~~~

This is a **request directive**, stating the freshness limit the client accepts from a cache. It does not set the TTL of responses generated at the origin. For an already aged response, **max-age=0** typically triggers revalidation; however, to instruct a cache to validate a response before using it even while fresh, **Cache-Control: no-cache** is the more direct signal.

**Cache-Control: max-age=0** also **does not mean** do not store data. It differs from a **no-store** response.

### 4.4. max-age Does Not Override Every Condition

A response with:

~~~http
Cache-Control: private, max-age=3600
~~~

is not stored by shared caches simply because max-age is large. A response with:

~~~http
Cache-Control: no-store, max-age=3600
~~~

does not become storable because max-age is present; **no-store** restricts storage. Avoid configuring conflicting or redundant directives that mislead operators about the policy.

## 5. s-maxage: Adjusting Freshness Specifically for Shared Caches

**s-maxage** is a response directive for **shared caches**. It overrides **max-age** or **Expires** when a shared cache determines freshness lifetime. Private caches like browsers do not use s-maxage to override max-age.

For example:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json

{"items":[{"id":"p-42","name":"Camera A"}]}
~~~

Intent:

- **Browser/private cache:** **60-second** freshness lifetime from max-age.
- **CDN/shared cache:** **300-second** freshness lifetime from s-maxage.
- **Origin:** can avoid repeated CDN requests for 300 seconds if cache hits occur, keys are right, and no other policy forces revalidation.

### 5.1. Crucial Detail: Age Propagates Downstream to the Browser

Suppose the CDN held the response for **250 seconds** and returns it to a new browser:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Age: 250
~~~

For the shared cache, the response is still fresh because 250 < 300. For the browser/private cache, however, freshness lifetime is governed by **max-age=60**; that same response **is already stale** according to the age the browser sees. The browser may need to revalidate on subsequent use. Thus, **"CDN caches fresh for 5 minutes, browser caches for 1 minute" does not mean a browser always gets a fresh 1-minute window after every CDN hit**.

This is an important nuance in multi-tier caching: the same response can be fresh at one tier yet stale at another due to how freshness lifetimes are chosen.

### 5.2. s-maxage Also Affects Handling of Stale Responses

Per RFC 9111, **s-maxage** also imposes a **revalidation-when-stale** constraint on shared caches, similar in spirit to proxy-revalidate. A shared cache is not free to serve a stale response simply because the origin is temporarily unreachable, except under specific conditions allowed by HTTP rules and valid extensions.

If you want controlled stale serving during refresh or origin errors, explicitly design directives such as **stale-while-revalidate** or **stale-if-error** and verify real-world support. **s-maxage by itself does not mean "allowed to serve stale for N extra seconds".**

### 5.3. When to Use s-maxage?

- Public catalogs where the CDN can retain responses longer than browsers by policy.
- News/directory content where edge and browser refresh tolerances differ.
- Services with many readers sharing one representation aiming to reduce origin load.
- Cases where the CDN can be invalidated/purged upon critical data changes.

Never use s-maxage to bypass authorization requirements. **Shared caches are safe only when content can genuinely be shared across equivalent requests**, and all content-varying dimensions are verified.

## 6. public: Permitting Shared Cache Storage, Not Declaring Data Non-Sensitive

**public** is a response directive indicating the response **may be stored by shared caches**, even in certain HTTP situations where shared caches are normally disallowed, such as responses to requests with **Authorization** lacking special permitting directives.

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json

{"category":"camera","items":[{"id":"p-42"}]}
~~~

For a catalog identical to everyone, **public** may make sense. However, public **does not encrypt data**, **does not replace access control**, **does not force caches to store**, and **does not set a specific TTL**. Caches still need appropriate storage/reuse conditions, and other directives may restrict storage.

### 6.1. public Differs from Having a Public URL

A URL such as `/v1/products/p-42` could return:

- Product name, image, and description identical for all customers → candidate for public caching.
- Custom enterprise contract pricing → **must not** be marked public just because it shares the URI.
- Inventory levels per permitted store → requires defining cache key/TTL by store and sensitivity.
- Personalized post-login discounts → requires considering private or no-store.

**Cache decisions depend on how shareable the representation is**, not solely on the GET method or the absence of the word "private" in the path.

### 6.2. Be Especially Careful with Authorization

Under HTTP caching rules, shared caches are restricted from using/storing responses to requests carrying **Authorization**, unless the response has an explicitly permitting directive such as **public**, **s-maxage**, or **must-revalidate** per standard conditions.

Therefore:

~~~http
GET /v1/me/profile HTTP/1.1
Authorization: Bearer <access-token>
~~~

must never return:

~~~http
Cache-Control: public, max-age=300
~~~

just to "cache faster". This directive can **open the door for shared caches to store authenticated data**. If the representation is a personal profile, choose **Cache-Control: no-store** or a verifiable private policy, and clarify security requirements. **Never assume that having Authorization makes a public header harmless.**

Even responses with cookies/Set-Cookie require separate analysis. **Set-Cookie by itself is not a universal guarantee that shared caches will refuse to store a response.** Careless `public` configurations can leak responses or metadata across users if cache keys and reuse conditions are wrong.

### 6.3. Must public Always Accompany max-age?

No. `public` expresses **shared cache storability**, while freshness can come from other RFC-defined sources. For example, a response could use Expires, s-maxage, or other freshness mechanisms.

However, for REST APIs seeking consistent and measurable behavior, it is usually best to include an **explicit freshness lifetime**, for instance:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Omitting TTL and relying on heuristic freshness may cause browsers/CDNs to behave unexpectedly. Certain status codes are cacheable by default, yet **public does not mean every response is fresh**.

### 6.4. public Does Not Override no-store

Never send:

~~~http
Cache-Control: public, no-store
~~~

expecting `public` to win or `no-store` to apply only to browsers. That configuration expresses conflicting intents. Compliant caches must honor the **no-store** restriction. Pick one consistent policy per resource and test along the actual CDN path.

## 7. private: Forbids Shared Cache Storage, Yet Still Allows Browsers to Store

A response with:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json

{"theme":"dark","itemsPerPage":20}
~~~

suits UI preference data for **a single user** if the organization accepts short-term storage in a private cache. **Shared caches must not store the response** when `private` is unqualified; browsers/private caches may store and reuse it under other applicable rules.

### 7.1. private Is Not Synonymous with no-store

| Policy | Shared Cache | Private Cache | When to Consider |
|---|---|---|---|
| **private, max-age=30** | Must not store response | May store fresh for ~30 seconds | Low-sensitivity preferences where local storage is acceptable |
| **private, no-cache** | Must not store response | May store, but must revalidate before each use | Private data needing constant state verification while allowing storage |
| **no-store** | Must not store | Must not store | Tokens, sensitive data, transaction info requiring restricted storage |

**Cache-Control: private** does not mean "data is encrypted", "nobody besides the account owner can read it", or "deleted upon logout". Browser caches may retain the response while TTL is valid and policy allows. If the threat model requires **no HTTP cache storage**, use **no-store**.

### 7.2. Permissions and Data Lifetime

Suppose an API returns a shipping address list with:

~~~http
Cache-Control: private, max-age=3600
~~~

After the user logs out, the browser may still retain the stored copy within the private cache scope. Systems need policies covering logout, shared devices, disk storage, and storage across other layers. Setting **private** alone does not solve clearing sensitive data from all storage types.

For balances, tokens, payment details, or highly sensitive profiles, **no-store** is typically easier to defend, even if it increases origin request volume.

### 7.3. Qualified private: An Advanced Case

HTTP supports a **private** variant with a list of response field names, syntactically e.g.:

~~~http
Cache-Control: private="Set-Cookie", max-age=60
~~~

Its standardized meaning is to allow shared caches to store parts of the response under specific conditions **after stripping the listed header fields**, rather than forbidding storage of the entire representation. However, **qualified private** is not consistently supported across caches/proxies and is very error-prone.

For REST APIs serving diverse clients/CDNs, **prefer unqualified private or no-store** when protecting private data; do not rely on qualified private to safeguard sensitive data without verified end-to-end support.

### 7.4. Should public and private Be Combined?

No. For example:

~~~http
Cache-Control: public, private, max-age=60
~~~

expresses two contradictory intents regarding shared storage. Avoid this configuration; instead set explicit policies per resource, authentication state, or representation form.

## 8. Comparing the Four Directives in Practical Scenarios

| Response | Browser/Private Cache | CDN/Shared Cache | Commentary |
|---|---|---|---|
| **Cache-Control: max-age=60** | May store/use for 60s | May store/use if other conditions allow | Does not address per-user risk by itself |
| **Cache-Control: s-maxage=300** | Does not adopt 300s as its own TTL; may need different freshness | 300s if storable/reusable | Shared cache has explicit freshness policy |
| **Cache-Control: public, max-age=60** | May use 60s | May use 60s | Fits shareable content |
| **Cache-Control: public, max-age=60, s-maxage=300** | 60s based on response age | 300s based on response age | Age may make browser see response as stale right after CDN hit |
| **Cache-Control: private, max-age=60** | May use 60s | Must not store entire response | Fits low-sensitivity private data |
| **Cache-Control: private, no-cache** | Stores, must verify before reuse | Must not store | Distinguish from no-store |
| **Cache-Control: no-store** | Must not store | Must not store | Stronger data protection choice |

The table describes **standard intent**; it does not assert every browser enables caching, every CDN stores responses, or a given response is guaranteed eligible for reuse. A response might not be stored due to method, status, Authorization, Vary, other policies, or cache implementation limitations.

### 8.1. Four Configurations by Sensitivity

**Relatively stable public content**

~~~http
GET /v1/categories HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=300, s-maxage=900
Content-Type: application/json
~~~

**Catalog info where browsers should refresh faster than the CDN**

~~~http
GET /v1/products?category=camera HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=180
Vary: Accept-Language
Content-Type: application/json
~~~

**Low-sensitivity personal preferences**

~~~http
GET /v1/me/display-preferences HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json
~~~

**Personal transaction status**

~~~http
GET /v1/me/orders/o-918 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

Input/output responses only **illustrate the headers**; they are not complete HTTP wire messages. Proposed TTLs must be approved by business stakeholders and measured in real environments. Never copy 30/180/300/900-second values to another system without evaluating its stale-data budget.

## 9. How Do no-cache, no-store, Expires, must-revalidate, and Age Relate?

To fully grasp the four main directives, distinguish them from accompanying mechanisms.

### 9.1. no-cache Does Not Mean Do Not Store

~~~http
Cache-Control: no-cache
~~~

Per response semantics, caches may **store** the response, but must not reuse the stored copy for subsequent requests **without successful validation with the origin**. The right reading is **revalidate before reuse**, not "skip caching altogether".

This helps when using ETags to avoid re-transmitting large bodies when unchanged.

### 9.2. no-store Does Not Mean Erasing All Traces

~~~http
Cache-Control: no-store
~~~

Instructs compliant HTTP caches not to store data covered by the directive. Yet no-store **is not a technology that wipes previously stored copies**, does not guarantee non-compliant proxies refrain from logging, and does not stop applications from intentionally writing data to databases or other stores.

For sensitive responses, also control **logging, analytics, app-managed browser storage, proxies, and access permissions**.

### 9.3. must-revalidate and Stale Handling

~~~http
Cache-Control: max-age=60, must-revalidate
~~~

Once stale, a cache must not use the old response to fulfill requests without successful revalidation per applicable rules. This can cause requests to fail if the origin is unreachable, rather than serving stale data.

**must-revalidate** is an important constraint when stale responses must never be served arbitrarily. For **shared caches**, **s-maxage** carries proxy-revalidate-like semantics when stale. Still, stale serving depends on valid extension directives and specific exceptions; do not assume all caches behave identically.

### 9.4. Expires and Date

~~~http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 10:00:00 GMT
Expires: Wed, 18 Nov 2026 10:05:00 GMT
~~~

**Expires** gives the freshness expiration time as an HTTP-date. When a response has a valid **max-age**, max-age generally takes precedence over Expires in freshness calculation; shared caches prioritize **s-maxage** when present. Delta-seconds are usually clearer when systems have differing clocks.

### 9.5. Age and Revalidation

**Age** is provided by intermediate caches to represent the estimated age of the response. When a cache revalidates successfully or receives a new response, headers and age are updated per HTTP rules. Do not measure TTL simply as "how long since the browser received the body" if a CDN sits in between.

### 9.6. Both Requests and Responses Can Carry Cache-Control

| Example | Direction | Meaning |
|---|---|---|
| **Cache-Control: max-age=60** | Response | Freshness lifetime of at most 60 seconds |
| **Cache-Control: max-age=0** | Request | Client only accepts responses meeting age 0, typically requiring validation |
| **Cache-Control: no-cache** | Request | Asks cache to revalidate stored copy before using it |
| **Cache-Control: no-store** | Request | Instructs cache not to store request and corresponding response |
| **Cache-Control: private** | Response | Shared caches must not store complete response |
| **Cache-Control: s-maxage=300** | Response | Shared caches have a 300-second lifetime |

**Never use request Cache-Control as a substitute for origin policies.** For instance, an SPA sending no-store requests does not mean the backend API exposes safe responses to all other clients. The origin must return response headers matching the data's nature.

## 10. Revalidation: ETag, If-None-Match, and 304 Not Modified

A response whose freshness expired does not necessarily require re-downloading the entire JSON. HTTP allows caches to **verify whether their held copy is still valid** with the origin via validators such as **ETag** or **Last-Modified**.

### 10.1. Lifecycle of a GET with ETag

~~~mermaid
sequenceDiagram
    actor C as Browser
    participant E as CDN / Shared Cache
    participant O as Spring API / Origin
    C->>E: GET /v1/products/p-42
    E->>O: GET /v1/products/p-42
    O-->>E: 200 + ETag "product-v7" + max-age=60
    E-->>C: 200 + ETag + Cache-Control
    Note over C,E: Response becomes stale per freshness policy
    C->>E: GET /v1/products/p-42 (conditional)
    E->>O: If-None-Match: "product-v7"
    O-->>E: 304 Not Modified
    E-->>C: Reuse representation per updated policy
~~~

Simplified diagram: a browser and a CDN may perform revalidation at different tiers; both do not always send conditional requests to the origin. When the server returns 304 to a valid conditional request, it indicates the relevant representation **has not changed according to the validator**, allowing the cache to update its stored response per HTTP caching rules.

Typical HTTP exchange:

~~~http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-v7"
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-v7"
Date: Wed, 18 Nov 2026 10:03:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language

~~~

**304 has no response content.** The cache can merge updated metadata with the stored representation to respond to the application without re-downloading the full body. Without a matching stored copy, 304 alone is not a product JSON payload a client can display.

### 10.2. Strong ETag vs. Weak ETag

- **Strong ETag** like `"product-v7"` suits validations requiring strict byte-level representation change detection.
- **Weak ETag** like `W/"product-v7"` allows weak comparison for representations considered semantically equivalent under applicable conditions.
- **If-None-Match** in conditional GET applies weak comparison per HTTP; **If-Match** in write preconditions typically uses strong comparison.

If an application uses ETags for conditional resource updates, do not reuse a weak validator as strong optimistic locking protection without understanding HTTP requirements. Cache validation and concurrency control are related use cases with different goals.

### 10.3. ETag Must Correspond to the Variant

Suppose product JSON varies by **Accept-Language**:

~~~http
Vary: Accept-Language
~~~

If Vietnamese and English yield different byte representations, ETag design must reflect the **selected representation** and validator rules, avoiding falsely reporting "unchanged" for a different variant.

If the origin also compresses payloads per Accept-Encoding, caches may store multiple content-coded versions. ETag generation and revalidation must align with each representation/encoding; do not assume a single database version always suffices as a strong ETag for all wire byte variants.

### 10.4. max-age Does Not Replace Invalidation

When updating a product, several strategies exist:

1. **Short TTL:** tolerate stale data for a small window then revalidate.
2. **Revalidation:** use ETag/Last-Modified to avoid re-transmitting bodies when unchanged.
3. **CDN Purge/invalidate:** proactively remove entries by URL/surrogate key/tag upon changes, depending on provider features.
4. **Versioned URI:** immutable content such as images published under hashed/versioned URIs allows long caching without per-file purging.
5. **No caching:** for transaction state or data requiring strict freshness.

Each involves trade-offs across freshness, origin cost, bandwidth, complexity, and availability during outages. Never claim ETag keeps data always fresh: caches that are still fresh **may not query the origin at all**.

## 11. Vary, Cache Keys, and Data Safety

In REST APIs, many responses are **context-dependent representations**. A single URI can return different data based on request headers, permissions, locale, or other conditions. This is a dangerous source of bugs when using shared caches.

### 11.1. Vary for Localized Content

Two requests to the same URI:

~~~http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

~~~http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept-Language: en
~~~

If the response differs by language, return:

~~~http
Cache-Control: public, max-age=120, s-maxage=600
Vary: Accept-Language
~~~

**Vary** helps compliant caches distinguish requests that select different representations. Omitting Vary can cause English clients to receive JSON with Vietnamese product names, or vice versa.

If a client switches from **Accept: application/hal+json** to **Accept: application/json** and the server produces two distinct representations, consider **Vary: Accept**. If responses vary in encoding by Accept-Encoding, caches/intermediaries must also manage variants properly. Do not arbitrarily add Vary for every header, as it causes **cache fragmentation** and lowers hit ratios.

### 11.2. Separating Cache Keys from Authorization

A shared cache might be configured to ignore **Cookie, Authorization, tenant headers, or query filters**. In that case:

~~~http
GET /v1/reports/current HTTP/1.1
Host: api.example.test
Authorization: Bearer token-for-tenant-A
~~~

and:

~~~http
GET /v1/reports/current HTTP/1.1
Host: api.example.test
Authorization: Bearer token-for-tenant-B
~~~

have the **same URI**, yet data must never be shared. Sending **Cache-Control: public** on responses from this endpoint can be extremely dangerous. For tenant/user data, prefer **private** or **no-store** based on sensitivity, and do not assume a custom Vary guarantees safe isolation across every CDN.

**Security principle:** unless you have proven the shared cache can never serve tenant A's content to tenant B, **do not enable public caching** on resources containing tenant-private data.

### 11.3. Cookie and Set-Cookie

An origin might return:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=...; Secure; HttpOnly
Cache-Control: public, max-age=300
~~~

This configuration requires careful review. **Set-Cookie does not automatically forbid all caches from storing a response** under general rules; do not rely on the presence of Set-Cookie as a protective barrier for personal data. Some CDNs have specific policies to skip caching when Set-Cookie is seen; that is **product/configuration behavior** to verify, not a universal RFC guarantee in every case.

For APIs with cookie-based authentication, it is usually safer to return **no-store** for private data or separate **genuinely public APIs** from session-dependent endpoints.

### 11.4. Query Strings and Sensitive Data

Queries are part of the target URI and generally participate in cache keys, yet **URIs appear in logs, history, analytics, and monitoring**. Never place access tokens or sensitive details in query parameters just to make CDN caching by URI easier. Use **Authorization** and an appropriate storage policy.

When an API filters products using normal queries, configure the CDN to include all content-affecting parameters. For example, excluding `storeId` from the key when prices/inventory differ per store causes mismatches even if the endpoint is nominally public.

### 11.5. Cache Poisoning and Cache Deception Flaws

Risky patterns:

- Origin generates responses using an `X-Store-ID` request header, while the CDN omits that header from the cache key.
- A client injects an unchecked header causing the origin to alter the body, and the CDN caches that response and serves it to others.
- An API returns private HTML/JSON at a path resembling a static asset, and the CDN caches by file extension.
- A shared cache retains error responses or redirects under inappropriate policies.

To prevent these: identify **every source of response variation**, control keys/Vary, limit content customization from untrusted inputs, and test **two users, two tenants, two locales, and two stores** back-to-back through the same cache.

### 11.6. Responses with Authorization: Check Both Storage and Reuse Conditions

A request with Authorization faces special restrictions at shared caches under the RFC. Directives such as **public/s-maxage/must-revalidate** can enable storage/reuse within standard bounds; however, that **does not guarantee application safety**. Ask:

1. Is the content genuinely identical for everyone authorized to hit that URI?
2. Which headers/request attributes select the representation?
3. How are CDN routes/keys/Vary configured?
4. Do any authorization checks happen **before or after cache lookup**?
5. When a user loses permissions or switches tenants, can an old cached copy still be served?

If you cannot answer with certainty, use **private/no-store** instead of optimizing hit ratio with `public`.

## 12. Designing Caching by Resource and Business Requirements

Do not apply a single global Cache-Control header across every controller. Classify by **shareability, rate of change, cost of staleness, and permissions**.

| Resource | Typical Requirements | Starting Policy to Discuss | Notes |
|---|---|---|---|
| **GET /v1/categories** | Public, changes infrequently | public, max-age=300, s-maxage=900 | Can purge on major menu updates |
| **GET /v1/products/{id}** | Public, price/stock change | public, max-age=30, s-maxage=120 | Only if truly shareable; checkout re-verifies |
| **GET /v1/products?category=...** | Public list, filtered by URI | public, max-age=60, s-maxage=300 | CDN key includes required filters; Vary if localized |
| **GET /v1/me/display-preferences** | Private data, low sensitivity | private, max-age=30 | Evaluate shared devices and logout policy |
| **GET /v1/me/orders/{id}** | Single customer's order state | no-store | Prevent unintended personal/transaction storage |
| **GET /v1/payments/{id}** | Sensitive payment info | no-store | Keep tokens/card data out of payloads |
| **GET /assets/app.hash.js** | Content-versioned resource | public, max-age=31536000, immutable | Content change changes URI/hash; verify deploy process |
| **GET /v1/inventory/current** | Point-in-time stock data | Very short TTL or no-store | Must define acceptable discrepancy |
| **POST /v1/orders** | Transaction creation | Do not use public caching for business response | Idempotency, location/status, and order accuracy outweigh hit ratio |

Each row is an **architectural pattern**, not a universally right default. For instance, **GET /v1/products/{id}** is unsuitable for `public` if prices depend on customer tiers or personalized discounts. **immutable** is an extension directive supported by many caches for versioned assets; it does not make bytes at a URI immutable if the deployment team overwrites old content in place.

### 12.1. Splitting Public and Personal Responses

If a product page displays public name/images alongside **favorited state**, **personal price**, or **account eligibility**, consider:

- A public catalog endpoint shared via CDN.
- A user-specific endpoint like **/v1/me/favorites** returning private/no-store.
- The frontend combining both sources once authenticated.

This design may increase request count, yet it **separates trust boundaries** and raises cache hits for genuinely shareable data. Combining everything into a single user-dependent response and marking it `public` sharply increases leak risk.

### 12.2. Caches Are Not the Authoritative Source for Transactions

The catalog may serve prices from 30 seconds ago; the checkout API must verify price, promotions, and inventory per business rules. A **cache hit** is a performance optimization win, not proof that data is fresh enough to commit a transaction.

For write operations, HTTP response caching does not replace transactions, idempotency, optimistic locking, or concurrency control. Distinguish GET response caching from **application/data caching** like Redis for business objects: the two layers have distinct policies and consistency risks.

### 12.3. Private Caches Do Not Automatically Isolate Multiple Accounts in One Browser

A subtle point: an HTTP **private cache** generally means a cache dedicated to a single user agent/context, **not automatically safely namespaced per login session**. If two accounts use the same browser profile sequentially, a fixed URL such as `/v1/me/display-preferences` risks seeing old data if caching and authentication are not coordinated.

Therefore, in login/logout or account-switching flows, evaluate **identity changes, cache partitioning, cache invalidation, Vary, and no-store**. For important personal data, **no-store** is generally easier to enforce privacy with than `private, max-age=30`.

## 13. Java/Spring Boot: Returning Cache-Control by Resource Type

Spring Web MVC allows setting Cache-Control headers using **ResponseEntity** and the **CacheControl** builder. Examples use Spring Framework 6/Spring Boot 3 and Java 17, focusing on response headers. Service classes are illustrative dependencies to be implemented in a real project.

### 13.1. A Shareable Catalog Endpoint

~~~java
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record ProductItem(String id, String name, long price) {}
record CatalogPage(
        java.util.List<ProductItem> items,
        String versionTag) {}

interface CatalogService {
    CatalogPage listPublicProducts(String category, Locale locale);
}

@RestController
@RequestMapping("/v1/products")
class CatalogController {
    private final CatalogService catalog;

    CatalogController(CatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<CatalogPage> list(
            @RequestParam(required = false) String category,
            Locale locale) {

        // REQUIRED: this result contains no account-specific data.
        CatalogPage page = catalog.listPublicProducts(category, locale);

        CacheControl policy = CacheControl
                .maxAge(Duration.ofSeconds(60))
                .sMaxAge(5, TimeUnit.MINUTES)
                .cachePublic();

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .cacheControl(policy)
                .varyBy(HttpHeaders.ACCEPT_LANGUAGE)
                .eTag("W/\"catalog-" + page.versionTag()
                        + "-" + locale.toLanguageTag() + "\"")
                .body(page);
    }
}
~~~

On a successful response, the aim is to emit headers equivalent to:

~~~http
Cache-Control: max-age=60, s-maxage=300, public
Vary: Accept-Language
ETag: W/"catalog-v17-vi"
Content-Type: application/json
~~~

Directive ordering inside Cache-Control can vary without changing meaning; **do not write tests demanding a fixed string order** when verifying semantics.

**Design explanation:**

- **maxAge** sets freshness for caches in general; **sMaxAge** alters freshness at shared caches.
- **cachePublic()** is appropriate only because the service returns a list **independent of account/tenant**.
- **varyBy(Accept-Language)** is needed because product names here depend on locale.
- **ETag** uses a **weak validator** combining data version and locale, avoiding a single shared strong ETag across distinct representations. **versionTag** must be managed to change when corresponding content changes.
- **category** is a query parameter: the CDN must include content-affecting query filters in its effective cache key.

In practice, verify your Spring version and message converter configuration to confirm proper conditional GET/304, encoding, and ETag handling. Do not assume merely attaching an ETag optimizes every request case; add integration tests.

This code illustrates **response headers and cache contracts**, without implementing authentication, authorization, validation, pagination, DB, exception mapping, metrics, or CDN config. If additional language/encoding variants exist, design validators matching each actual representation.

### 13.2. A Private Resource Suitable for Short-Term Browser Storage

~~~java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record DisplayPreferences(String theme, int itemsPerPage) {}

interface PreferencesService {
    DisplayPreferences forCurrentUser();
}

@RestController
class PreferencesController {
    private final PreferencesService preferences;

    PreferencesController(PreferencesService preferences) {
        this.preferences = preferences;
    }

    @GetMapping("/v1/me/display-preferences")
    ResponseEntity<DisplayPreferences> get() {
        return ResponseEntity.ok()
                .cacheControl(
                        CacheControl.maxAge(Duration.ofSeconds(30))
                                .cachePrivate()
                )
                .body(preferences.forCurrentUser());
    }
}
~~~

Intended header:

~~~http
Cache-Control: max-age=30, private
~~~

This is appropriate only when product/security **accepts temporary browser HTTP cache storage of preferences** and safely handles account switching within the same user agent. Never apply it to tokens, balances, medical records, sensitive info, or transactions needing strict freshness.

### 13.3. A Sensitive Resource That HTTP Caches Must Not Store

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record OrderSummary(String id, String status, long total) {}

interface OrdersService {
    OrderSummary getOrderVisibleToCurrentUser(String id);
}

@RestController
@RequestMapping("/v1/me/orders")
class OrdersController {
    private final OrdersService orders;

    OrdersController(OrdersService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderSummary> get(@PathVariable String id) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(orders.getOrderVisibleToCurrentUser(id));
    }
}
~~~

**OrdersService** must actually enforce order permissions. **no-store is not an authorization mechanism**: an API returning the wrong order to an unauthorized caller remains a vulnerability even if the response is uncached.

### 13.4. Why Should You Not Set One Global Header for Every Endpoint?

Suppose an application-wide filter adds:

~~~text
Cache-Control: public, max-age=600
~~~

If that filter runs on `/v1/me/orders` or admin pages, it may open the door for shared caches to store personal data. Conversely, setting **no-store** across all static assets, catalogs, and non-sensitive content reduces cache hits and increases origin load.

In real projects, choose **policies by route/resource/data classification**, using a safe default for sensitive APIs and an explicit allowlist for public caching. Combine with tests checking final responses after all filters, interceptors, proxies, and CDNs have added or modified headers.

### 13.5. ETags in Spring and Personalized Data

Never build a strong ETag solely from a **database version** when the response varies by locale, permissions, customer-tier pricing, or encoding. Validators must reflect the representation they validate. If computing an accurate ETag is impossible or too costly, **omit the ETag** for that endpoint; a simple accurate caching strategy beats a broken validator.

When using ETags on personal data, appropriate **private/no-store** policies are still required; an ETag does not turn permission-gated data into a public resource.

## 14. CDNs, Reverse Proxies, and API Gateways Can Alter Results

Even when controllers emit exact Cache-Control headers, production paths have many layers of configuration:

- CDNs generally cache only GET/HEAD and may restrict cacheable statuses or content types.
- CDNs may be configured to **ignore origin Cache-Control** or enforce custom edge TTLs.
- API gateways may inject/override Vary, Cache-Control, or strip headers in a policy.
- Reverse proxies may cache by URL while dropping needed queries, cookies, or headers.
- Some CDNs have options to cache responses with Authorization or ignore Set-Cookie; check exact policies.
- Browsers retain responses across different mechanisms; service workers/app caches do not necessarily obey default HTTP caching if app code explicitly persists data.

Therefore, when enabling caching, draw a **request path map** from client to origin and identify where responses are actually stored.

### 14.1. A CDN Configuration Checklist for Catalogs

| Item | Question to Verify |
|---|---|
| **Cacheable routes** | Are only approved catalog/asset routes enabled, or is `/v1/me` also caught? |
| **Cache key** | Does it include required path, query filters, host, and locale/variants? |
| **Authorization** | Do requests with Authorization bypass cache or follow a dedicated policy? |
| **Cookies** | Which cookies alter responses; does the cache forward/strip cookies properly? |
| **Cache-Control** | Does the CDN obey public/private/no-store and s-maxage? |
| **Invalidation** | Who purges when prices change, products are deleted, or policies update? |
| **Age and hit/miss** | Are logs/metrics sufficient to observe HIT, MISS, REVALIDATED, BYPASS? |
| **Error responses** | Can 404/5xx be cached too long or leak across users? |
| **Security** | Have cross-user/tenant, locale, store, role, and sensitive path tests passed? |
| **Observability** | Are traces/correlations present to distinguish CDN hits from origin requests? |

If the CDN uses a **custom-configured edge TTL** instead of the origin's s-maxage, document who owns the primary configuration, how deploys stay synchronized, and test for conflicts. Never conclude headers emitted by Spring are the effective headers at the CDN layer.

### 14.2. Testing HEAD Alongside GET

HEAD retrieves the metadata of the corresponding GET **without sending response content**. If the origin returns different Cache-Control/ETag between GET and HEAD, cache validation or clients may behave inconsistently.

When HEAD is supported, verify required metadata matches the GET of the same variant. If **Content-Length** is present on HEAD, its value must reflect the content length of the corresponding GET response per HTTP rules, not the zero body bytes sent in HEAD.

### 14.3. Writes and Invalidation

HTTP caching defines rules to invalidate stored responses upon valid responses to **unsafe** methods (such as PUT, POST, DELETE) for related URIs. However:

- CDNs might not see write requests if they follow a separate path.
- APIs may update multiple related URIs that caches cannot infer automatically.
- Application/Redis caches do not automatically obey full HTTP rules.
- Cache purges can take time to propagate, especially across multiple regions/edges.

If a product price change must take effect within 5 seconds, design a **purge/invalidation mechanism with measurable SLAs**, or an appropriate TTL; do not rely solely on origin database commits.

### 14.4. Watch Out for Error Caching

Some HTTP statuses such as **404** can be cached under rules/heuristics when no directive forbids it; error responses can also be cached under explicit policies. If an API returns per-user errors or temporary dependency failures, define explicit error caching behavior—typically **no-store** for sensitive or volatile responses.

**Cache-Control on success responses does not automatically apply safely to gateway-generated errors.** A 502/503 generated by the CDN never passes through Spring, so verify error caching at the CDN itself.

## 15. OpenAPI and Cache Contracts

OpenAPI does not replace HTTP caching rules, yet it can document **which headers the API returns**, freshness semantics, and client assumptions. Abbreviated example:

~~~yaml
openapi: 3.0.3
info:
  title: Catalog API
  version: 1.0.0
paths:
  /v1/products:
    get:
      summary: List public catalog products
      parameters:
        - name: category
          in: query
          required: false
          schema:
            type: string
        - name: Accept-Language
          in: header
          required: false
          schema:
            type: string
            example: vi
      responses:
        '200':
          description: Public catalog data
          headers:
            Cache-Control:
              description: >
                Public response; browser max-age 60 seconds,
                shared cache s-maxage 300 seconds, subject to HTTP rules.
              schema:
                type: string
                example: public, max-age=60, s-maxage=300
            ETag:
              description: Validator for the selected representation
              schema:
                type: string
                example: W/"catalog-v17-vi"
            Vary:
              description: Representation can vary by language
              schema:
                type: string
                example: Accept-Language
          content:
            application/json:
              schema:
                type: object
        '304':
          description: Not modified for a valid conditional request
          headers:
            ETag:
              schema:
                type: string
        '400':
          description: Invalid request parameters
~~~

Key points to note:

- **Cache-Control** and **ETag** here are **response headers**, not query parameters.
- **304 Not Modified** declares no response content. Clients or caches must hold an eligible stored copy to reuse.
- TTL numbers are **application contract decisions**; changing them alters how stale data clients may see and update SLAs.
- **Age** is generally added by intermediate caches when serving stored copies; do not assume the origin always sends Age.
- OpenAPI can document headers yet **does not prove the CDN obeys them**; verify in deployment tests.

If the same API has user-private responses, document separate policies for those operations instead of assuming a shared security scheme implies every post-login endpoint is uncached.

## 16. End-to-End Cache Testing Process

A sound test strategy observes **which requests reach the origin, which responses reach the client, and which cache actually stores them**. Controller tests check headers only; they do not prove system safety across cache tiers.

### 16.1. Calling the Endpoint to Inspect Headers

CLI example:

~~~bash
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  'https://api.example.test/v1/products?category=camera'
~~~

Inspect **Cache-Control, Vary, ETag, Date, Age**, and any CDN-supported cache diagnostic headers. The name `api.example.test` is a placeholder, not a live endpoint.

To test conditional GET:

~~~bash
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: W/"catalog-v17-vi"' \
  'https://api.example.test/v1/products?category=camera'
~~~

If the validator still matches the variant and the cache/origin handles conditional requests, you can receive **304**. Never assume an illustrative ETag in documentation exists on an actual server; fetch the real ETag from the first response and send it back.

### 16.2. Essential Test Matrix

| Scenario | Action | Outcome to Observe |
|---|---|---|
| **Browser TTL** | Fetch catalog, then re-fetch while fresh | Can serve from cache without hitting origin; check response age |
| **Shared cache TTL** | Call same public URI through CDN from two clients | CDN hits cache when valid; no personal data present |
| **s-maxage override** | Response max-age=60, s-maxage=300; test around age 120 | CDN may remain fresh while browser sees stale by age |
| **Age forwarding** | Receive CDN response with high Age | Browser must not add a brand-new full max-age from arrival time |
| **Vary by locale** | Request vi, then en, then vi | Does not serve wrong translation |
| **Query key** | Request category=camera then laptop | Does not return wrong filtered data |
| **Two tenants** | Request same private URI with tenant A token then B | No data leaks or invalid cache hits |
| **Cookie/session** | Request `/v1/me` across two accounts in one browser | Does not use prior account's private data upon session switch |
| **private** | Call preferences route via CDN | Shared cache does not store response; browser obeys contract |
| **no-store** | Call order/payment endpoint | Compliant HTTP caches do not store response |
| **Conditional GET** | Send If-None-Match with real ETag | 304 without body if unchanged; 200 with new body if changed |
| **Cache invalidation** | Change price, purge, check across CDN edges | New data appears within committed window |
| **404/5xx errors** | Trigger controlled error in staging | Errors not cached beyond policy or causing prolonged outage |
| **Authorization** | Call private API via CDN, verify bypass policy | Does not store/serve improperly across callers |
| **Response overwrite** | Call Spring directly, through gateway, and through CDN | Final headers correct; no unexpected override policy |
| **Concurrent requests** | Burst of requests right upon cache expiry | No origin overload stampede or corrupted data |

In live environments, every test must record **route, owner, test data, timestamp, build version, CDN edge location, and evidence**. A cache hit without Age or diagnostic headers can still occur depending on product; combine access logs and metrics rather than inferring from one header alone.

### 16.3. Distinguishing HIT, MISS, and REVALIDATED

Many CDNs expose debug headers or metrics:

- **HIT:** served from a stored copy without fetching the full response from the origin.
- **MISS:** no usable stored copy found, must proceed upstream/to origin.
- **REVALIDATED:** stored copy existed and was verified with origin, possibly returning 304.
- **BYPASS:** policy skips cache usage (e.g., sensitive route or matching bypass condition).

These names **are not mandatory standard HTTP values** and vary by provider. Some products also emit **STALE, UPDATING, EXPIRED**. Consult actual provider docs/logs before computing hit ratios.

### 16.4. Checking with Spring MockMvc

The example below checks **CatalogController** response headers assuming a CatalogService/stub bean returning public data:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CatalogCachingTest {
    @Autowired
    MockMvc mvc;

    @Test
    void publicCatalogHasExpectedCacheDirectives() throws Exception {
        mvc.perform(get("/v1/products")
                .param("category", "camera")
                .header("Accept-Language", "vi"))
           .andExpect(status().isOk())
           .andExpect(header().string(
                "Cache-Control",
                org.hamcrest.Matchers.allOf(
                    org.hamcrest.Matchers.containsString("max-age=60"),
                    org.hamcrest.Matchers.containsString("s-maxage=300"),
                    org.hamcrest.Matchers.containsString("public")
                )
           ))
           .andExpect(header().string(
                "Vary",
                org.hamcrest.Matchers.containsString("Accept-Language")
           ))
           .andExpect(header().exists("ETag"));
    }
}
~~~

This test **cannot run standalone** without CatalogService, fixture data, and application configuration. Moreover, string matchers check directives inside the header string rather than proving browsers/CDNs honor TTLs. Supplement with integration tests using real proxies/caches and cross-tenant security tests.

### 16.5. Account-Switching Test

This is a key test for both **private** and **no-store**:

1. Log in as account A and call **GET /v1/me/display-preferences**.
2. Log out, then log in as account B **in the same browser profile**.
3. Call the same URI and verify the data belongs to B, not A.
4. Repeat with back/forward navigation, reload, tab switching, and SPA cache layers.
5. Test via CDN to verify the shared cache did not store the response.

If content gets mixed up, simply lowering max-age is not enough. Identify **which cache mechanism reused the response**, and consider no-store, user-scoped URLs/keys, session-change invalidation, and separating public/private data.

## 17. Exercise: Choosing Cache-Control for a Retail REST API

An e-commerce platform uses Spring Boot behind a CDN with these endpoints:

| Endpoint | Data | Change Frequency |
|---|---|---|
| **GET /v1/categories** | Product categories identical for all customers | A few times/day |
| **GET /v1/products/{id}** | Public name, image, list price | A few times/hour |
| **GET /v1/products/{id}/my-price** | Account-specific discounted price | Can change per login session |
| **GET /v1/me/display-preferences** | Theme and items per page | Occasionally |
| **GET /v1/me/orders/{id}** | Personal status, address, total | Can change minute by minute |
| **GET /assets/app.v42.js** | Resource with versioned URI | Unchanged for released URI |

Management wants the CDN to reduce origin load, but user B must never receive user A's data. The system tolerates catalog staleness up to a few minutes; checkout must still verify prices/orders at processing time.

### 17.1. Practical Tasks

1. Select Cache-Control for each endpoint and explain **public/private/no-store** choices.
2. Choose max-age and s-maxage for categories and products, state stale-data tolerance, and plan purging for major updates.
3. With **public, max-age=60, s-maxage=300**, the CDN returns a response with **Age: 240**. Is it still fresh at the CDN? Can a new browser consider it fresh?
4. With **private, max-age=30**, a browser switches from account A to B within 10 seconds. What risk exists even though the CDN does not store it?
5. If the catalog has vi/en versions, what header must the server add? What happens if it is omitted?
6. If the origin returns **304** when If-None-Match matches, must the client re-download the full JSON?
7. Write a test capable of detecting if a shared cache ignores **storeId** in the query when each store has different prices.
8. Propose how to track hits/misses and measure saved requests without putting 5xx codes or personal data into cache keys.

### 17.2. Suggested Answers

| Endpoint | Policy Suggestion | Explanation |
|---|---|---|
| **Categories** | public, max-age=300, s-maxage=900 | Public content, fairly stable; purge on taxonomy updates |
| **Product public** | public, max-age=60, s-maxage=300 | Allows stale within approved budget; checkout re-verifies |
| **My price** | no-store | Do not share, carries account-switch risk; requires freshness |
| **Display preferences** | private, max-age=30 **if local storage accepted**; else no-store | Assess multi-account risk on same browser |
| **My orders** | no-store | Personal data and transaction status |
| **Versioned JS** | public, max-age=31536000, immutable | Only when asset is never overwritten at same URI |

With **Age: 240**, the shared cache remains fresh in this example since **240 < 300**; the browser/private cache checks **max-age=60**, so that response **is already stale** upon arrival. It does not automatically get 60 fresh seconds. If reused, the browser must apply its revalidation/fetch policy.

With **private, max-age=30**, the CDN does not store it, yet the browser's private cache may still hold account A's response. Safer policies include no-store or a designed, verified session-scoped caching mechanism. Logout and account switching **are not automatically solved by the word private**.

For language versions, use **Vary: Accept-Language** when content differs by header; otherwise caches may return vi copies to en clients. With ETag, clients/caches can leverage **304 Not Modified** to avoid re-sending bodies when data is unchanged, provided an eligible copy is stored.

To catch **storeId** bugs, call the same URI path with `?storeId=A` and `?storeId=B` through the CDN and compare body/prices and cache logs. If the CDN strips storeId from the cache key, store A's price may appear in response B. Do not rely solely on "queries are cache keys by default"—test the actual setup.

### 17.3. Advanced Exercise

From these requirements, draft a **Cache Policy ADR** covering:

- Which routes allow public caching and who approves them.
- Each route's **TTL, stale-data budget, and invalidation strategy**.
- How URL/query/header variants and sensitive data classifications are separated.
- How Age, hit ratio, origin request rate, cache pollution, and error response caching are monitored.
- Conditions triggering policy changes when personalized pricing or multi-tenancy is introduced.
- Rollback steps for CDN configuration if private data is suspected of leaking from shared caches.

A strong ADR demonstrates **trade-offs between cost/bandwidth/latency and correctness/security**, rather than merely copying TTL numbers.

## 18. Common Design Errors and Anti-Patterns

### 18.1. "If max-age Is Set, the CDN Must Cache It"

**Where is it wrong?** max-age primarily defines freshness duration, not every storage condition. A private response cannot be shared merely because max-age is large; requests with Authorization carry special constraints; the CDN might not cache that route or status.

**Improvement:** check **cacheability + freshness + cache key** plus product policies. Test both browser-to-origin and CDN-to-origin requests.

### 18.2. "s-maxage Means Browsers Cache for N Extra Seconds"

**Where is it wrong?** s-maxage targets shared caches; browsers apply max-age or their own freshness rules. Responses through a CDN also carry **Age** and do not reset TTL from scratch.

**Improvement:** measure Age and evaluate freshness **at each tier**, rather than drawing two independent timers starting when each tier receives data.

### 18.3. "public Means the Resource Is Protected"

**Where is it wrong?** `public` allows shared caches to store responses; if the response is personal, that is a security risk. Data with tokens/cookies is not automatically safeguarded by the word `public`.

**Improvement:** enable `public` only for **genuinely shareable** representations. Separate public catalogs from private data and run cross-tenant/user tests.

### 18.4. "private Means Browsers Do Not Store It"

**Where is it wrong?** `private` generally **allows private caches** to store unless restricted elsewhere. Shared devices face risks when switching accounts.

**Improvement:** when storage must be prohibited or personal data kept out of HTTP caches, use **no-store** and also audit application storage/logging.

### 18.5. "no-cache and no-store Are the Same"

**Where is it wrong?** no-cache allows storage but requires verification before use; no-store restricts storage. Systems pairing ETag with no-cache can still save bandwidth via 304.

**Improvement:** choose based on **revalidate** vs. **do not store**, not directive names alone.

### 18.6. "Set-Cookie Automatically Makes Responses Uncacheable"

**Where is it wrong?** Set-Cookie is not a universal negative rule across all HTTP caches. Careless `public` configurations can cause shared caches to store single-user responses.

**Improvement:** apply proper Cache-Control, auth controls, and cache keys; test against the real CDN rather than relying on observed defaults.

### 18.7. "Vary: Authorization Guarantees No Account Leaks"

**Where is it wrong?** Vary is a variant-selection mechanism in compliant caches, not an access control system, and is not guaranteed to work safely across custom CDN setups.

**Improvement:** use private/no-store for private data, check permissions at the backend, and test across multiple accounts/tenants.

### 18.8. "A Cache Hit Means Data Is Always Accurate at Checkout"

**Where is it wrong?** prices and stock can change after caching. A cache hit only shows the response was eligible for reuse per policy, not that the current database matches.

**Improvement:** re-verify transaction conditions and handle concurrency at checkout.

### 18.9. "Just Increase TTL to Cut Costs"

**Where is it wrong?** excessively long TTLs can serve stale catalogs, wrong orders, incorrect maintenance notices, or revoked data. Customer support costs, transaction risks, and purge times are costs too.

**Improvement:** measure hit ratio, origin RPS, bytes saved, stale-response rate, and business risk per endpoint.

### 18.10. "Spring Returning the Right Header Means Done"

**Where is it wrong?** gateways/CDNs may override Cache-Control, drop query keys, or cache errors they generate themselves.

**Improvement:** compare headers directly from Spring against responses across the full production-like path; check per-tier logs and config change records.

### 18.11. "ETag Always Prevents Serving Stale Data"

**Where is it wrong?** caches still fresh may skip revalidation. A miscomputed ETag or one invariant across locales/encodings can yield incorrect 304s.

**Improvement:** manage ETags per representation, distinguish strong/weak validators, and verify upon data changes.

### 18.12. "Enable Caching on All GET Responses Since GET Is Safe"

**Where is it wrong?** GET can return private data, ultra-fresh state, or authorization-gated responses. HTTP method safety **does not imply every GET response may be shared-cached**.

**Improvement:** classify data and freshness needs per resource; place cacheable routes on an approved allowlist.

## 19. Cache-Control Review Checklist for REST APIs

- [ ] Identified every cache in the request path: browser, proxy, CDN, API gateway, application cache.
- [ ] Classified data as **public, personal, tenant-scoped, sensitive, and transactional state**.
- [ ] Used **max-age** in valid seconds with TTL grounded in a stale-data budget.
- [ ] Used **s-maxage** when separate shared-cache freshness is needed; understood Age impact.
- [ ] Applied **public** only when the response can genuinely be reused safely by shared caches.
- [ ] Used **private** to forbid shared storage while allowing private caching; used **no-store** if storage is disallowed.
- [ ] Avoided mixing public/private or arbitrarily conflicting with no-store.
- [ ] Distinguished **no-cache, no-store, max-age=0, and must-revalidate** in both requests and responses.
- [ ] Identified request headers/URIs/queries altering representations and configured **Vary/cache keys** properly.
- [ ] Checked impact of **Authorization, Cookie, Set-Cookie**, login/logout, and account switching.
- [ ] Designed ETag/Last-Modified strategy and conditional GET/304 handling if revalidation is needed.
- [ ] Aligned validators and Vary consistently for multi-variant responses.
- [ ] Planned purge/invalidation for fast updates; aligned TTLs with SLAs.
- [ ] Checkout APIs still verify prices/stock/business rules rather than treating catalog caches as authoritative.
- [ ] Verified CDN does not unintentionally override Cache-Control; explicit policies exist for error responses and sensitive routes.
- [ ] Added integration tests covering **two users, two tenants, two locales, two filters/stores**, and at least two cache hops where applicable.
- [ ] Tracked Age, cache hit/miss, origin traffic, latency, invalidation delay, and stale response rates.
- [ ] Documented policies in Spring MVC/OpenAPI; TTL or cache key changes undergo security and data review.
- [ ] Maintained a cache config rollback runbook and incident response procedure for suspected leaks or cache poisoning.

## 20. Reference Standards

- **RFC 9111 — HTTP Caching**: storage and reuse rules, freshness, Age, Cache-Control response/request directives, Authorization, Vary, and validation; https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 9110 — HTTP Semantics**: methods, status codes, representations, ETag, conditional requests, and related headers; https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 8246 — HTTP Immutable Responses**: immutable directive for representations on immutable URIs; https://www.rfc-editor.org/rfc/rfc8246.html
- **RFC 5861 — HTTP Cache-Control Extensions for Stale Content**: stale-while-revalidate and stale-if-error; https://www.rfc-editor.org/rfc/rfc5861.html
- **RFC 9457 — Problem Details for HTTP APIs**: HTTP error format for controlling private responses and error caching policies; https://www.rfc-editor.org/rfc/rfc9457.html
- **Spring Framework — CacheControl API**: builders for maxAge, sMaxAge, cachePublic, cachePrivate, noStore, noCache; https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html
- **Spring Framework — ResponseEntity**: crafting HTTP responses with headers, status, ETag, and Cache-Control; https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html
- **OpenAPI Specification**: documenting headers in response contracts; https://spec.openapis.org/oas/latest.html

**Conclusion:** **max-age** specifies how long a response is considered fresh; **s-maxage** adjusts that duration for shared caches; **public** permits sharing in shared caches; **private** forbids shared caches from storing the response while permitting private caches. To optimize REST APIs correctly and safely, combine **freshness + cacheability + cache key/Vary + authorization + invalidation + end-to-end testing**. A cache hit is only valuable when the response goes to **the right person, for the right resource, within the business's acceptable staleness bounds**.
