# 304 Responses and Reusing Stored Representations

> **Module:** DATA_CACHING · **Chapter:** HTTP Caching
>
> When a browser or CDN has already stored an HTTP representation of a resource, re-downloading the entire body can waste bandwidth and time. **Conditional requests** let the client ask the server: "Is the representation I already hold still usable?" When conditions hold, the server returns **`304 Not Modified`** instead of re-sending the body; the HTTP cache reuses **its previously stored body**, updates applicable metadata, and delivers the result to the user. Crucially: **`304` contains no new representation, is not proof the resource never changed, and never replaces freshness controls, access checks, or source transactions**.

In DATA_CACHING, the HTTP cache is a layer outside Caffeine, Redis, and the database: it saves transfer bytes and can offload origin when paired with proper freshness policies, yet carries risks of serving stale copies, wrong variants, leaking user data, and misreporting operational effectiveness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **`304 Not Modified`** and the prerequisites for reusing a **stored response/representation**.
2. Distinguish a **fresh cache hit** (no request sent), **validation via 304** (request sent, normally no response body), and **`200` with a new body**.
3. Properly use `ETag`/`If-None-Match` and `Last-Modified`/`If-Modified-Since`; know the difference between strong and weak validators.
4. Explain `If-None-Match` precedence over `If-Modified-Since`, and why `304` primarily concerns conditional GET/HEAD rather than write methods.
5. Choose `Cache-Control`, `Vary`, private/shared levels, and validators by content characteristics, auth, tenant, locale, compression, and mutability.
6. Design Spring MVC endpoints checking metadata/version before building bodies; distinguish deep ETags from `ShallowEtagHeaderFilter`.
7. Test the `200` → conditional GET → `304` → body reuse → source change → `200` lifecycle, plus validator errors, stale metadata, and permissions.
8. Monitor `200`/`304` counts, bytes saved, RTT, origin QPS, CDN hits, response age, and freshness violations instead of looking only at the 304 ratio.

**Central question:** Upon receiving `304`, **exactly which stored body is the client reusing, for which variant, and what guarantees reuse remains valid for permissions and business freshness?**

## 2. HTTP Cache Is a Different Layer from Application Cache

~~~mermaid
flowchart LR
    U["Browser / Mobile HTTP client"] --> B["Browser private HTTP cache"]
    B --> C["CDN / Reverse proxy shared HTTP cache (if any)"]
    C --> S["Spring API / Origin"]
    S --> L1["Caffeine inside JVM"]
    L1 --> L2["Redis cache"]
    L2 --> DB["DB / origin API"]
~~~

Tiers do not synchronize automatically. For instance, Redis L2 may evict a product after commit while the CDN holds a permitted HTTP response until freshness expires; or the browser holds a cached response from an earlier call and serves it without touching Redis or Spring.

| Tier | Stored unit | Reuse decision |
| --- | --- | --- |
| Browser HTTP cache | Stored HTTP response: status, header metadata, representation data | Request method, URI, `Vary`, freshness, validators, directives |
| CDN/Reverse proxy | Stored HTTP response shared across clients per cache key/policy | Cache key, request headers, privacy, TTL, revalidation, purge |
| Spring Cache/Caffeine/Redis | Value/DTO per application key | `@Cacheable`, TTL, eviction, invalidation, version |
| DB/Origin API | Authoritative data | Transactions, isolation, revision, authorization |

**Example:** `GET /api/catalog/products/982?lang=vi` returns a JSON product card. The HTTP ETag of the JSON representation **does not have to match** a Redis key revision or DB version: it must reflect the **selected representation** the HTTP client holds, including all dimensions affecting emitted content.

## 3. Three Paths: Fresh Cache, 304 Response, and Fresh 200

### 3.1. Cache Still Fresh: No Origin Check Needed

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: "product-982-v7-json-vi"
Content-Type: application/json
Vary: Accept-Language, Accept-Encoding

{"id":982,"name":"Bàn làm việc","revision":7}
~~~

During this response's 60-second freshness window under this policy, an eligible HTTP cache can serve the stored copy immediately for an equivalent request **without sending a conditional GET**. Factors such as `Age`, resident time, response date, cache directives, and intermediary policies can leave less than 60 seconds of real freshness remaining at a given hop.

### 3.2. Cache Stale or Validation Required: Conditional GET Receives 304

~~~http
GET /api/catalog/products/982?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "product-982-v7-json-vi"
~~~

If the currently selected representation at origin still has a matching ETag per `If-None-Match` rules:

~~~http
HTTP/1.1 304 Not Modified
Date: Sat, 05 Dec 2026 03:00:00 GMT
ETag: "product-982-v7-json-vi"
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
~~~

`304` **sends no representation body**. The cache locates the corresponding stored response, reuses the stored `revision=7` JSON body, and updates metadata per HTTP caching rules. If the browser lacked an eligible stored body beforehand, `304` alone **cannot reconstruct the product content**.

### 3.3. Source Changed: Conditional GET Receives 200 with New Body

~~~http
GET /api/catalog/products/982?lang=vi HTTP/1.1
Host: api.example.test
If-None-Match: "product-982-v7-json-vi"
~~~

~~~http
HTTP/1.1 200 OK
ETag: "product-982-v8-json-vi"
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json

{"id":982,"name":"Bàn làm việc mới","revision":8}
~~~

Once the selected representation's ETag changes, the server must send the normal matching response, usually `200 OK` with the new body for a successful GET. Other statuses like `404`, `403`, or `500` can still occur per resource/auth/error contracts; never assume every conditional request yields only `200` or `304`.

### 3.4. Visual Timeline

~~~mermaid
sequenceDiagram
    participant B as Browser HTTP Cache
    participant O as Spring / Origin
    participant D as DB
    B->>O: GET /products/982
    O->>D: Load revision 7
    D-->>O: Body rev7 + metadata
    O-->>B: 200 + ETag "v7" + body
    Note over B: Cache stores selected response
    B->>B: Cache fresh: serve immediately, no HTTP request
    Note over B: Cache stale or validation required
    B->>O: GET + If-None-Match "v7"
    O->>D: Check current revision
    D-->>O: Still revision 7
    O-->>B: 304 + metadata, no body
    B->>B: Merge metadata and reuse body rev7
    Note over D: Writer commits revision 8
    B->>O: GET + If-None-Match "v7"
    O->>D: Check revision
    D-->>O: Revision 8
    O-->>B: 200 + ETag "v8" + new body
~~~

**Benefit of `304`:** saves body bytes when the resource is unchanged. Yet a conditional request still pays **network RTT, request processing, and potentially a source version check**. To cut DB QPS, evaluate whether origin can verify versions more cheaply than regenerating bodies; `304` does not make source lookups free.

## 4. How Is a Stored Representation Reused?

### 4.1. `304` Is a Metadata-Update Signal, Not a Replacement Body

A compliant HTTP cache retains prior response state:

~~~text
Primary cache key:
  GET https://api.example.test/api/catalog/products/982?lang=vi
Secondary selection:
  Accept-Language: vi
  Accept-Encoding: gzip

Stored response:
  status: 200
  Content-Type: application/json
  Content-Encoding: gzip  (if actually storing encoded variant)
  ETag: "product-982-v7-json-vi-gzip"
  Cache-Control: public, max-age=60
  Vary: Accept-Language, Accept-Encoding
  body: <bytes stored from 200 response>
~~~

When the cache sends `If-None-Match` and receives `304`, it must:

1. **Locate the exact stored response** associated with the validated condition; never grab an arbitrary body sharing the URI yet differing in variant.
2. **Update stored response header fields/metadata** per HTTP cache validation rules, incorporating applicable headers from the `304` response.
3. **Recompute freshness/age** from effective metadata (e.g., `Date`, `Age`, `Cache-Control`), never assuming "`304` = always fresh for another hour."
4. **Serve the stored representation body** for the matching request; the server need not retransmit it.

An HTTP client lacking an appropriate stored response/representation **cannot render JSON from `304` alone**. If a custom client constructs `If-None-Match` from a separately saved token after losing the body, it must fall back to an unconditional GET or clear recovery strategy.

### 4.2. Caches Do Not Store Only the ETag

An ETag **is not** the body and does not replace response metadata. Saving only the ETag in `localStorage` while discarding the cached response body leaves insufficient data to return to callers on `304`. Store the **complete matching representation**, or let the browser/CDN HTTP cache manage it.

### 4.3. Multiple Stored Responses Can Exist for One URI

Two requests to `/products/982` may select different content based on `Accept-Language`, `Accept-Encoding`, `Accept`, authorization context, or query params. Never pair an English body with a Vietnamese validator. `Vary` and cache-key strategies must capture all content-negotiation dimensions genuinely affecting the representation.

### 4.4. What If No Stored Response Exists?

If a custom client sends:

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-None-Match: "product-982-v7"
~~~

without storing the v7 body, origin **can legitimately return `304`** if the request precondition matches. The bug is on the client: it **promised it already held a reusable representation** when it had actually lost it. Fix: synchronize validator and body lifecycles; whenever the body is absent, omit conditional headers and request a full response.

## 5. ETag and If-None-Match: Representation-Scoped Validators

`ETag` is an **opaque entity tag** supplied by origin, e.g., `"p982-r7-vi-json"`. Clients need not understand how the server computes it; they simply store it alongside the representation and send it back via `If-None-Match` when validating.

### 5.1. Strong ETag

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p982-vi-json-rev7"
Cache-Control: public, max-age=30

{"id":982,"name":"Bàn làm việc"}
~~~

A strong ETag must guarantee **byte-level equivalence** of the selected representation per HTTP validator semantics. If the server alters bytes significant to strong comparison (e.g., serializer adds fields, changes field order, changes response encoding) while keeping the same strong ETag, clients can get false `304`s.

Hashing the entire body is not mandatory: use a revision/build version guaranteed to change on any change to **representation data**. Account for all dependencies: product, embedded category name in DTO, locale, projection, API schema version, and content coding.

### 5.2. Weak ETag

~~~http
ETag: W/"p982-semantic-rev7"
~~~

The `W/` prefix denotes a **weak validator**. It allows the server to indicate two representations are semantically equivalent for cache validation even when bytes are not strictly identical—for instance, JSON whitespace differences without business changes.

| Criterion | Strong ETag | Weak ETag |
| --- | --- | --- |
| Notation | `"abc"` | `W/"abc"` |
| Strong comparison | Matches if tag and strength match | Never satisfies strong comparison |
| Weak comparison | Matches with identical opaque tag | Matches with identical opaque tag |
| `If-None-Match` on GET/HEAD | Uses **weak comparison** | Uses **weak comparison** |
| `If-Match` to prevent lost updates | Requires **strong comparison** | Weak validator is insufficient |
| `If-Range` for byte ranges | Strong validator appropriate | Weak ETag unsuitable |

**Important:** `If-None-Match` on GET uses weak comparison, so `If-None-Match: W/"abc"` can match current ETag `"abc"`. Yet `If-Match` for optimistic concurrency control serves a different purpose—never conflate them.

### 5.3. If-None-Match Can Carry Multiple ETags

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-None-Match: "p982-v6", W/"p982-v7", "p982-alt-v7"
~~~

Origin identifies the **current selected representation** and tests it against the list using weak comparison. When any tag matches, the `If-None-Match` condition evaluates to **false** ("do not execute normal method because representation matches client's tag"), allowing GET/HEAD to return `304` instead of the body. If no tag matches, process normally.

~~~http
If-None-Match: *
~~~

The `*` form means "if any representation currently exists for the resource," typically used in preconditions for other methods; **never** treat it as a literal object ETag. For GET/HEAD on an existing resource, it can yield `304` per conditional semantics; on writes, it yields `412 Precondition Failed` instead of `304`.

### 5.4. `304` Does Not Prove the DB Has Not Changed

An ETag can track the revision of the **selected HTTP representation**. If a DB row changes an internal column that never affects that representation, the ETag can stay unchanged and validly return `304`. Conversely, a serializer/UI projection change that leaves row revision untouched yet changes JSON bytes may require a new ETag.

Base validators on **API contract output**, rather than assuming a Redis cache version or arbitrary row timestamp automatically suffices.

### 5.5. ETag Is Not a Secret or Security Signature

ETags appear in DevTools, logs, CDNs, and client requests. Never embed tokens, user IDs, emails, secrets, or unvetted privacy-sensitive hashes inside an ETag. An opaque resource/schema version string suffices. ETag is strictly a validator; it **grants zero read authorization**.

## 6. Last-Modified and If-Modified-Since

Another validator mechanism tracks representation update time:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 04 Dec 2026 10:30:00 GMT
Cache-Control: public, max-age=30
Content-Type: application/json

{"id":982,"name":"Bàn làm việc"}
~~~

When verifying:

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-Modified-Since: Fri, 04 Dec 2026 10:30:00 GMT
~~~

If the selected representation has not been modified after that time per HTTP rules, origin can return `304` for GET/HEAD.

### 6.1. Last-Modified Has Limited Resolution

HTTP-dates generally have **one-second** precision, whereas DB records can update multiple times within the same second. Example:

~~~text
10:30:00.100: product rev 7, Last-Modified 10:30:00 GMT
10:30:00.900: product rev 8, Last-Modified 10:30:00 GMT
10:30:01.100: client If-Modified-Since 10:30:00 GMT
~~~

If origin only compares second-truncated `Last-Modified`, it **can falsely return `304`** even though JSON changed within that second. The standard fix is **ETags tied to revision/representation**, using `Last-Modified` only as a secondary validator where useful.

### 6.2. When Both Conditions Are Present

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-None-Match: "p982-r7"
If-Modified-Since: Fri, 04 Dec 2026 10:30:00 GMT
~~~

**`If-None-Match` takes precedence over `If-Modified-Since`**. When `If-None-Match` is present, the recipient must ignore `If-Modified-Since` for evaluating this condition. Thus a **mismatched ETag** must never be turned into `304` just because the timestamp appears unchanged.

### 6.3. Choosing Accurate Timestamps for Composite Resources

If a JSON card embeds product title + brand name + localized price, `product.updated_at` **is insufficient** when a brand renames or price index updates. Use the materialized view revision or a timestamp covering the **entire dependency graph**. Clock skew across services also makes `Last-Modified` harder to trust.

## 7. Precondition Evaluation Order and Status Codes

An origin executes:

1. Identify resource, authorization, and **selected representation** for the request.
2. Evaluate preconditions per HTTP semantics. In standard GET/HEAD paths: evaluate `If-None-Match` first if present; otherwise evaluate `If-Modified-Since`.
3. If conditions indicate an unchanged representation for eligible GET/HEAD, return `304 Not Modified` with required metadata; if changed, handle normally (`200`/appropriate status).
4. For other methods, a false `If-None-Match` typically produces **`412 Precondition Failed`**, **not** `304`. Other preconditions like `If-Match`/`If-Unmodified-Since` follow their own semantics and precedence.

| Request | Current resource | Typical outcome |
| --- | --- | --- |
| GET, unconditional | Readable | `200 OK` and body |
| GET, `If-None-Match` matches | Current representation matches validator | `304 Not Modified`, no body |
| GET, `If-None-Match` mismatches | Selected representation differs | `200 OK` and new body |
| GET, `If-Modified-Since` only, unmodified since time | Valid condition | `304 Not Modified` |
| GET, both headers, ETag mismatches | Old timestamp might still match | Check `If-None-Match`; never return `304` from timestamp |
| HEAD, validator matches | Same validation logic | `304` possible; HEAD also sends no body |
| PUT, `If-None-Match: *` and resource exists | "Create only if absent" condition fails | `412 Precondition Failed` |
| PUT, `If-Match` mismatches | Optimistic precondition fails | `412 Precondition Failed` |
| GET, unauthorized | Not permitted to read representation | `401`/`403`/auth-protecting status; never use `304` to bypass auth |
| GET, resource absent | No current selected `200` representation | Usually `404` per contract, never "`304` because of old token" |

**Note:** This table covers common cases and does not replace full HTTP conditional evaluation (simultaneous preconditions, resource state, specific methods). Use a semantically compliant HTTP framework instead of ad-hoc string comparisons.

### 7.1. If-None-Match Is Not If-Match

`If-None-Match` typically serves **cache revalidation** and certain conditional writes; on GET, a match yields `304`. `If-Match` uses **strong comparison** to guard conditional updates: "update only if the resource is still at the version I saw." On mismatch, the outcome is typically `412`.

~~~http
PUT /api/catalog/products/982 HTTP/1.1
If-Match: "product-982-r7"
Content-Type: application/json

{"name":"Bàn làm việc mới"}
~~~

On writes, the server must check conditions and apply updates atomically at the **authoritative source** (e.g., conditional `UPDATE` by revision). Reading an ETag and running `SET Redis` cannot prevent DB lost updates.

### 7.2. Never Use 304 for Every "Nothing Happened"

`304` has specific meaning for **conditional requests** and stored representations. It is **not** a generic signal for "no new messages in queue," "POST changed no rows," "Redis cache hit," or "DB transaction committed with zero diff." For a GET API returning a valid empty list, status remains `200` with an empty array body; if that empty array is unchanged and the client holds a validator, `304` may apply.

## 8. Cache-Control Decides When Revalidation Is Needed

Validators define **how** to compare content; cache directives form part of the **policy for when** caches may reuse stored entries without asking origin.

| Response header | Key meaning | Relation to 304 |
| --- | --- | --- |
| `Cache-Control: public, max-age=60` | Eligible caches may reuse while fresh, including shared caches if other conditions allow | Once stale, caches may validate with ETag/`Last-Modified` |
| `Cache-Control: private, max-age=60` | For private caches; shared caches must not store | Browsers may store and revalidate once stale |
| `Cache-Control: no-cache` | Caches may store yet **must revalidate** before reuse per directive | Pairs well with validators when checking every reuse |
| `Cache-Control: no-store` | Compliant caches must not store request/response within directive scope | Normally no stored representation exists to pair with `304` |
| `Cache-Control: max-age=0` | Zero freshness lifetime; storable yet immediately stale | Triggers validation, though not strictly identical to `no-store` |
| `Cache-Control: must-revalidate` | Once stale, never reuse arbitrarily without successful validation per rules | Never treat origin errors as permission for unbounded stale |
| `Cache-Control: s-maxage=120` | Dedicated shared-cache freshness lifetime, typically overriding `max-age` there | Browsers/private caches must not treat `s-maxage` as their own |
| `stale-while-revalidate`/`stale-if-error` | Permit limited stale reuse within declared windows under qualifying conditions | Never grant stale rights for sensitive data; cache-support dependent |

### 8.1. no-cache Differs from no-store

~~~http
Cache-Control: private, no-cache
ETag: "profile-v12"
~~~

Private caches may store the response yet must contact origin to **revalidate before reuse**. This enables `304` and body savings, while still paying a network request. Conversely:

~~~http
Cache-Control: private, no-store
~~~

instructs not to store; do not expect `304` body reuse. `no-store` does not retroactively clear copies stored before the new header arrived; when tightening security policies, plan purges/versioning and extra safeguards.

### 8.2. max-age Does Not Promise the Latest Business Data

`max-age=60` permits browsers/caches to serve stored copies during the freshness window. If the DB commits a new product at second 5, browsers may keep showing the old copy for the remainder of the window **without sending a request** where the server could return `304` or `200`.

Thus HTTP caching must follow a **freshness budget**. For read-your-writes or sensitive permissions, use cache bypasses, revision tokens, cache invalidation/purges, or `no-store`/validation per contract. **ETags do not "push" server updates to clients.**

### 8.3. A 304 Can Update Freshness Metadata

Origin returns `304` with `Cache-Control`, `ETag`, `Date`, and applicable headers; caches update the stored response per rules. If a `304` changes `max-age`, the cache must apply the new metadata per semantics rather than keeping old TTLs or resetting with a hardcoded value ignoring `Age` and response date.

### 8.4. Never Let Multi-Tier Caches "Multiply TTLs"

For example, origin sets `max-age=60`, CDN receives it at `Age: 40` and passes it to the browser; the browser must not pretend it just left the oven with a brand-new 60 seconds when age metadata shows 40 seconds already elapsed. Similarly, if a CDN uses custom edge TTL rules, verify they still honor the published contract. Testing `304` revalidation requires observing **each hop**, not just origin headers.

## 9. Vary: Reusing the Exact Selected Representation

HTTP caches inspect more than URI. If origin selects representations based on request headers, `Vary` tells caches which dimensions affected selection.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language, Accept-Encoding
ETag: "product-982-v7-vi-identity"
Cache-Control: public, max-age=60

{"id":982,"name":"Bàn làm việc"}
~~~

If a subsequent client sends `Accept-Language: en`, the cache must not reuse the Vietnamese body merely because path and database revision match. Origin can serve the `en` variant with a different ETag:

~~~http
HTTP/1.1 200 OK
Content-Language: en
Vary: Accept-Language, Accept-Encoding
ETag: "product-982-v7-en-identity"
Cache-Control: public, max-age=60

{"id":982,"name":"Desk"}
~~~

### 9.1. Vary and ETag Must Agree

Two checks carry distinct duties:

- **`Vary`** helps caches pick the **stored response matching request headers**.
- **`ETag`/`Last-Modified`** verifies **the chosen stored response remains equivalent to the current selected representation**.

If `en` and `vi` variants share the same strong ETag yet have different bytes, the server breaks strong validator assumptions. For `gzip` vs. `identity` content codings, whose representation data bytes differ, never share one un-differentiated **strong** ETag; issue distinct validators or an HTTP-compliant weak validator strategy. When configuring CDNs to compress or transform content, inspect actual ETags along the path.

### 9.2. Content Negotiation Can Go Beyond Locale

| Request factor | Variant example | Design |
| --- | --- | --- |
| `Accept-Language` | Vietnamese vs. English | Appropriate `Vary` and per-variant validator |
| `Accept-Encoding` | gzip/br/identity | Never reuse wrong strong validator across content codings |
| `Accept` | JSON vs. XML | Vary on the header used when sharing one URI |
| Query string | `?lang=vi&currency=VND` | URI usually forms part of the primary cache key |
| Tenant/principal | Price, visibility, permissions | Prefer `private`/`no-store`; **never trust `Vary` as access control** |
| Device/experiments | Mobile vs. desktop view, feature variants | Avoid varying on huge-cardinality headers unless necessary |

### 9.3. Vary: * Is Not a Specific Vary Header

`Vary: *` indicates representation selection cannot be determined via standard matching on listed request headers; caches cannot reuse this stored entry for a future request using regular header matching. Never use `Vary: *` as a hack to "cache every variant."

### 9.4. Vary: Cookie Does Not Solve Security

`Vary: Cookie` ties the cache key to the entire `Cookie` header, exploding cardinality and crushing hit rates; it **is neither authentication nor guaranteed leak protection**. For personal responses, use `Cache-Control: private` or `no-store` per contract, enforce auth at origin, and configure CDNs/shared caches not to store or mis-serve them.

## 10. Which Headers Should a 304 Response Contain?

A `304` response must supply enough information for caches to evaluate and update stored responses per HTTP semantics. Typical headers:

~~~http
HTTP/1.1 304 Not Modified
Date: Sat, 05 Dec 2026 03:01:00 GMT
ETag: "product-982-v7-vi-identity"
Cache-Control: public, max-age=60
Last-Modified: Fri, 04 Dec 2026 10:30:00 GMT
Vary: Accept-Language, Accept-Encoding
~~~

### 10.1. Purpose of Those Headers

| Header | Role |
| --- | --- |
| `Date` | Response origination time, required for age/freshness calculation |
| `ETag` | Validator of the confirmed selected representation |
| `Last-Modified` | Timestamp validator, supplementary where meaningful |
| `Cache-Control` | Freshness and storage/reuse rules |
| `Expires` | HTTP-date freshness when used |
| `Vary` | Criteria for picking the right stored response variant |
| `Content-Location` (if applicable) | Selected representation identifier in applicable scenarios |

Not every header is mandatory on every `304`, yet origin should emit headers meaningful for **cache updates** and metadata consistent with the corresponding `200` response per HTTP specifications. Never emit randomly mismatched cache-policy header sets between `200` and `304`.

### 10.2. Absolutely Never Send a JSON Body on 304

~~~http
HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: no-cache
~~~

This is a response without a representation body. Never write:

~~~http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{"id":982,"revision":7}
~~~

expecting clients to parse JSON. HTTP `304` is a **bodyless status**; such payloads have no body meaning under the protocol and break clients/proxies. Never call `ResponseEntity.status(304).body(dto)` or write straight to the output stream as if status were 200.

### 10.3. Content-Length on 304

Do not send `Content-Length: 0` just to signal `304` has no body, and never blindly copy `Content-Length` from another response. HTTP permits `Content-Length` on `304` only under narrow rules: the value must equal the octet count **that would have been sent in the corresponding `200` body**. For simple application APIs, usually **omit this header** on `304` to prevent confusion; frameworks/proxies handle semantically valid representation headers.

### 10.4. Metadata Merging Rules

When a cache receives `304`, it does not just grab the new `Date` and blindly retain all old headers. Metadata fields present in `304` can **replace/update** corresponding fields on the stored response per cache-update rules; if multiple stored responses and validators exist, the cache must pick the exact validated stored responses to update.

For example, origin changes `Cache-Control` from `max-age=300` to `max-age=30` while still returning `304` because representation bytes did not change: the cache must apply the new freshness policy instead of continuing to serve for 5 minutes simply because the body stayed identical.

### 10.5. HEAD and GET: Reuse Only What Exists

`HEAD` fetches metadata matching `GET` without transferring the body. A `HEAD` response can validate/update a cached `GET` response when conditions permit under HTTP caching rules, yet `HEAD` **supplies no new body**. If the browser has not stored an eligible body, `HEAD` or `304` alone cannot display the data.

## 11. Spring MVC Endpoint Design: Check Version Before Building Body

For APIs with heavy bodies, checking ETag via **cheap metadata** before serializing full JSON yields the biggest gains. The example below assumes Java 17, Spring MVC, and a primary database authoritative for `revision` and `updatedAt`.

### 11.1. Key, Snapshot, and Repository Contract

~~~java
// ProductKey.java
public record ProductKey(
        long tenantId,
        long productId,
        String locale
) {}
~~~

~~~java
// ProductCard.java
public record ProductCard(
        long productId,
        String name,
        String locale,
        long revision
) {}
~~~

~~~java
// ProductVersion.java
import java.time.Instant;

public record ProductVersion(
        long revision,
        Instant lastModified
) {}
~~~

~~~java
// ProductHttpRepository.java
import java.util.Optional;

public interface ProductHttpRepository {
    // Authoritative source; scope/visibility checked separately.
    Optional<ProductVersion> findVersion(ProductKey key);

    // Must read the exact validated snapshot/revision
    // or retry if revision changed.
    Optional<ProductCard> findCardAtRevision(
            ProductKey key, long revision);
}
~~~

**Crucial contract:** `findVersion` and `findCardAtRevision` must enforce tight enough semantics to avoid source changes between validator check and body read. If the repository cannot read by revision, the service needs a consistent snapshot transaction or retries metadata/body on mismatch.

### 11.2. Generating a Stable Validator for the Selected Representation

~~~java
// ProductHttpValidators.java
public final class ProductHttpValidators {
    private ProductHttpValidators() {}

    public static String etag(ProductKey key, long revision) {
        // Strong validator ONLY valid if revision changes
        // on every byte change of this JSON representation.
        String opaque = "card-json-v3-"
                + key.tenantId() + "-"
                + key.productId() + "-"
                + key.locale() + "-r" + revision;
        return "\"" + opaque + "\"";
    }
}
~~~

Including `tenantId` in the opaque tag illustrates scoping; in production, avoid exposing sensitive identifiers/PII inside validators. Use an opaque, non-reversible identifier or per-resource version token instead. `json-v3` is the serializer/projection contract version; if bodies also vary by currency/content negotiation, the validator must reflect those dimensions too.

### 11.3. Controller Handling Conditional GET

~~~java
// ProductHttpController.java
import java.time.Instant;
import java.util.Optional;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
public final class ProductHttpController {
    private final ProductHttpRepository repository;

    public ProductHttpController(ProductHttpRepository repository) {
        this.repository = repository;
    }

    @GetMapping(
        path = "/api/public/products/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> getCard(
            @PathVariable("id") long id,
            @RequestHeader(value = "Accept-Language",
                           defaultValue = "vi") String locale,
            WebRequest webRequest) {

        // Illustrative public API; if tenant/auth applies, resolve
        // from trusted security context before checkNotModified.
        ProductKey key = new ProductKey(1L, id, locale);
        Optional<ProductVersion> found =
                repository.findVersion(key);
        if (found.isEmpty()) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).build();
        }

        ProductVersion version = found.get();
        String etag = ProductHttpValidators.etag(
                key, version.revision());
        long lastModified = version.lastModified().toEpochMilli();

        CacheControl policy = CacheControl.maxAge(
                java.time.Duration.ofSeconds(30))
                .cachePublic();

        // Spring WebRequest checks If-None-Match /
        // If-Modified-Since per HTTP conditional semantics.
        if (webRequest.checkNotModified(etag, lastModified)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                    .eTag(etag)
                    .lastModified(lastModified)
                    .cacheControl(policy)
                    .varyBy("Accept-Language", "Accept-Encoding")
                    .build();
        }

        ProductCard card = repository.findCardAtRevision(
                key, version.revision()).orElseThrow(
                () -> new IllegalStateException(
                        "Snapshot changed during representation read"));

        return ResponseEntity.ok()
                .eTag(etag)
                .lastModified(lastModified)
                .cacheControl(policy)
                .varyBy("Accept-Language", "Accept-Encoding")
                .body(card);
    }
}
~~~

**Assumptions to make explicit before using this pattern:**

1. The endpoint illustrates **public** data. For private user/tenant data, authenticate and authorize **before** evaluating validators, and use appropriate `private`/`no-store` policies. Never hardcode tenant `1` in a real multi-tenant app.
2. Reading `locale` from the request header is simplified; production must normalize locales, restrict accepted values, and map accurately to representations. If the API fixes language via query param instead, `Vary` differs.
3. `ProductHttpRepository` here is an **interface** without an implementation; it must ensure version and card come from the same snapshot. Without revision-based reads, consider snapshot transactions or reading and hashing the object—though reading the object lowers CPU savings from `304`.
4. Java classes `ProductKey`, `ProductCard`, `ProductVersion`, validator, repository, and controller belong in separate files when compiled. Spring Web dependency must be present.
5. Strong ETags derived from revisions are valid only if **every byte-level representation variant** sharing that tag is fully versioned. HTTP compression/serialization/proxy transformations may require adjusting ETag and `Vary` strategies.
6. `WebRequest.checkNotModified` avoids mis-implementing precedence or weak comparison. Real integration tests are needed to confirm response headers/statuses on your Spring version.

### 11.4. Why Not Just Query DB for Body and Hash It?

If an API builds a 5 MB JSON report across multiple queries before generating an ETag, origin still incurs most CPU/DB work; `304` only saves network bytes. For large representations with reliable revision metadata, checking revision first **avoids serialization and certain source reads**.

### 11.5. Watch Out for Races Between Version Check and Sending Body

~~~text
t0 GET metadata -> revision 7
t1 Writer COMMITs revision 8
t2 Controller reads body revision 8
t3 Server returns 200 body rev8 yet ETag "rev7"
~~~

If `findCardAtRevision` does not actually hold the snapshot, this breaks the HTTP validator: next time the client can get a false `304` from a tag that never matched the stored body. Read in the same transaction snapshot, use revision-specific reads, or recheck version after building the body with bounded retries. **HTTP 304 does not replace database consistency.**

## 12. Deep ETag vs. ShallowEtagHeaderFilter in Spring

Distinguish two common ETag generation styles by **actual cost saved**:

| Option | How it works | Trade-off |
| --- | --- | --- |
| **ETag from revision/metadata** | Determine validator before building body; return `304` early on match | Requires accurate revision/snapshot source covering all representation changes |
| **Shallow ETag** | Framework generates body then computes ETag on output to decide whether to skip transmitting body | Saves bandwidth yet still pays controller, DB, and serialization costs |

### 12.1. Illustrative Spring ShallowEtagHeaderFilter

~~~java
// ShallowEtagConfig.java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.ShallowEtagHeaderFilter;

@Configuration
public class ShallowEtagConfig {
    @Bean
    FilterRegistrationBean<ShallowEtagHeaderFilter>
    shallowEtagRegistration() {
        FilterRegistrationBean<ShallowEtagHeaderFilter> registration =
                new FilterRegistrationBean<>();
        registration.setFilter(new ShallowEtagHeaderFilter());
        registration.addUrlPatterns("/api/public/legacy/*");
        registration.setOrder(100);
        return registration;
    }
}
~~~

This is an **example scoped to a legacy prefix**. Never turn on a blanket filter for every endpoint—especially streaming responses, huge files, sensitive APIs, or endpoints already emitting metadata-based ETags.

**General mechanism:** `ShallowEtagHeaderFilter` requires the response output content to compute the hash/validator; hence it normally **does not avoid DB queries** or controller body construction. It saves wire body bytes on repeated responses at the cost of memory buffering and CPU hashing. With compression filters/proxies, test processing order and validators across content-coding variants rather than assuming compressed bytes still match the same strong ETag.

### 12.2. When Is a Deep ETag Genuinely Valuable?

Consider a JSON report aggregated across many tables where each snapshot gets an atomically committed `reportSnapshotId`. If reading the snapshot ID from a cheap metadata table suffices while building a new report takes 500 ms, origin can return `304` on conditional GETs without building the report. If `reportSnapshotId` fails to guarantee all dependencies updated, this optimization risks false `304`s.

### 12.3. For Static Assets Already Having Content Hashes in URLs

~~~text
/assets/app.4d9fa1e2.js
/assets/app.92b74c1d.js
~~~

When the fingerprinted filename changes on every byte change, you can use:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

for truly immutable assets containing no personal data. Browsers normally skip revalidating during the freshness interval; this is a different optimization from **frequent `304`s**. If a deploy alters bytes at a URL already marked `immutable`, clients stay stuck on the old copy for a long time. Use only when the pipeline guarantees URLs change with content/builds.

## 13. How Do Browsers, CDNs, and Reverse Proxies See 304?

A browser holds a private cache; a CDN is a shared HTTP cache. A single request can involve more than **one** revalidation step:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN
    participant O as Origin Spring
    Note over B: B holds stored rev7, needs revalidation
    B->>C: GET + If-None-Match "rev7"
    Note over C: CDN holds rev7 yet is also stale
    C->>O: GET + If-None-Match "rev7"
    O-->>C: 304 + cache metadata
    Note over C: CDN validates stored rev7
    C-->>B: 304 + appropriate metadata
    Note over B: Browser reuses stored body rev7
~~~

This is **one valid sequence** when each cache tier holds a matching stored response. The CDN might also return **`200`** from a still-fresh copy, or query origin and return `200` to the browser; actual status codes and headers depend on cache keys, freshness, validators, and each hop's policies. Therefore, never infer from `304` at origin that the browser also saw `304`, or vice versa.

### 13.1. `304` Saves Bandwidth Yet Does Not Always Cut Origin QPS

If a CDN edge cache goes stale every 10 seconds and many clients revalidate concurrently:

- The CDN may coalesce some requests per implementation policy, yet never **assume** every client collapses into one origin request.
- Origin still processes version lookups or validation logic.
- `304` cuts body payload to the CDN; from CDN to browser depends on browser validators and freshness.
- HTTP/2/HTTP/3 multiplexing reduces some network overhead, yet does not turn a conditional GET into a local cache hit.

To reduce source QPS, distinguish **origin requests** from **database requests**; a metadata ETag lookup can be lightweight, whereas running multi-table `SELECT`s on every validation still loads the system.

### 13.2. CDN Purge Does Not Clear Stored Browser Caches

~~~text
DB commits rev 8
Redis cache invalidated
CDN purges /products/982 -> done
Browser response rev 7 is still fresh (40 seconds max-age left)
Browser may serve rev 7 without contacting CDN
~~~

This complies with the published HTTP freshness policy. If business demands immediate visibility of new revisions, browsers need bypass strategies, versioned URLs, minimum-revision checks, or tighter cache directives upfront; **CDN purges cannot force browsers to forget already-cached responses immediately**.

### 13.3. Edge Cache Keys Are Not URI-Only When Variants Exist

If a CDN omits language, currency, or required dimensions from its cache key/`Vary` matching, it can serve wrong representations. Some CDNs normalize query params, strip request headers, or apply custom cache keys; audit real configuration instead of assuming "sending `Vary` means the edge automatically gets it right."

### 13.4. Body Transformations Can Break ETags

A CDN may apply gzip/br compression, image optimization, or response edits. If client-received bytes differ from origin's strong ETag, verify how the edge adjusts/strips/updates validators. `Cache-Control: no-transform` can be used per contract when intermediaries must not alter representation data, yet does not substitute for testing compression/ETags and proper CDN settings.

## 14. Access Control and Personal Data When Using 304

**`304` does not replace authorization.** A client sending a matching `If-None-Match` does not prove it still holds permission to read the stored body.

### 14.1. A Critical Vulnerability

~~~text
t0  User A has access, caches profile response ETag "profile-v7".
t1  Admin revokes A's permission.
t2  User A sends GET + If-None-Match "profile-v7".
t3  Origin checks ETag only and returns 304, skipping auth.
t4  Browser keeps reusing stored profile body.
~~~

**Security defect:** the server must authenticate/authorize per contract **before confirming a representation may be reused**. A client holding an old copy may still view previously saved memory/cache contents; `304` cannot "wipe a client's memory." For data requiring restricted storage, use `no-store` and proper session/permission revocation from the start.

### 14.2. Policy Selection by Response Type

| Data | Reasonable starting policy | Notes |
| --- | --- | --- |
| Images/logos, immutable hashed JS/CSS URLs | `public`, long `max-age`, `immutable` | Genuinely immutable content; no PII |
| Public catalog, tens-of-seconds staleness acceptable | `public, max-age=30` + ETag/version | CDN/shared caching valid when `Vary` is accurate |
| Private profile, browser storage allowed yet checked each time | `private, no-cache` + validator post-auth | Browser may retain body; no shared cache |
| Sensitive payment/token/session info | `no-store` | Never expect `304` body reuse; still enforce auth |
| Revoked permissions / security config | Typically `no-store` or strong minimum-revision policy | Never use `304` to skip live checks |
| Display prices | TTL/validators matching stale budget | Final checkout prices still verified at source |

### 14.3. Authorization and Shared Caches

HTTP shared caches impose dedicated restrictions on responses to requests with `Authorization`; certain directives permit shared storage/reuse under HTTP rules, yet **never public-cache user data just because origin emits an ETag**. For personal data, prefer `private` or `no-store` as required. If a public resource must be shared-cached even when clients send auth headers, explicitly strip auth effects from the representation, set proper policy headers, and verify zero leaks across users.

### 14.4. ETags Can Leak Side-Channel Metadata

Predictable ETags built from `userId`, edit counts, and profile types can expose metadata or enable unwanted tracking. Never use ETags as cross-domain/cross-session tracking identifiers, never embed PII/secrets into tags, and consider `no-store` for sensitive subjects.

### 14.5. CORS and 304 Must Stay Consistent with Security Policies

A `304` in a CORS flow must still comply with browser HTTP/CORS rules and origin/edge configs. When access-control headers change, keep metadata/cache variants consistent; never use `304` to bypass `Origin` checks or current security policies.

## 15. 304 and Consistency: Where Is Staleness and Who Owns It?

An HTTP representation can change the instant after a validator check; returning `304` does not constitute a transactional promise that "the server will never change." Freshness is a **client-accepted observation-lag contract**.

### 15.1. Observation-Time Principle

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant O as Origin
    participant D as DB
    B->>O: GET If-None-Match "rev7"
    O->>D: Check revision
    D-->>O: rev7
    Note over D: Writer commits rev8 right after checked snapshot
    O-->>B: 304 rev7 matching checked snapshot
    Note over B: Browser reuses body rev7
    B->>O: Next validation
    O->>D: Check new rev
    D-->>O: rev8
    O-->>B: 200 body rev8
~~~

If HTTP GET properly evaluated snapshot rev7 prior to commit rev8, `304` fits that **processing instant**. Yet if business requires linearizable / read-your-writes visibility for a just-committed change, clients need minimum-revision enforcement and strong read consistency rather than relying solely on current cache ETags.

### 15.2. HTTP Revalidation Cannot Rescue Stale Redis/Caffeine Sources

~~~text
DB primary: revision 8
Redis L2:   revision 7
Caffeine:   revision 7
HTTP ETag:  "revision-7"
Browser:    stored body revision 7
~~~

If origin checks ETag against **stale Caffeine L1**, it can return `304` even after the DB committed revision 8. The HTTP server validated against an **insufficiently fresh source**; no HTTP mechanism automatically knows DB revision 8 exists. You need cross-tier versioning/epochs/invalidation, authoritative checks per freshness contract, or bounded staleness within published limits.

### 15.3. Stale Repopulation Risk in Application Caches

~~~text
Reader A: DB SELECT rev7 (paused right before cache put)
Writer B: DB COMMIT rev8 and invalidates Redis
Reader A: puts rev7 into Redis post-invalidation
HTTP controller: GET revision from Redis -> rev7
Origin: returns 304 to browser holding rev7
~~~

Every HTTP step may look faithful to the **snapshot origin saw**, yet the application cache regressed data. Where stricter guarantees are needed, enforce revision fencing, versioned keys, source-version conditional writes, and barrier-based race tests. `304` does not fix stale-write races.

### 15.4. Representation Changes Are Not Single-Row Changes

A product JSON embeds category name, rating summary, and localized currency. Origin builds `ETag: "product-rev8"` solely from the `products` row; category gets renamed without bumping product revision. Clients send `If-None-Match: "product-rev8"` and falsely get `304` even though the **JSON body should differ**.

For meaningful validators, track materialized projection revisions, dependency version vectors, consistent-snapshot content hashes, or computations guaranteeing any output-affecting change alters the tag. Absent such metadata, never emit strong ETags from fields that omit dependencies.

### 15.5. Conditional GET Is Not Optimistic Concurrency Writing

`If-None-Match` on GET validates cached reads. `If-Match` on PUT/PATCH protects updates against stale snapshots, yet only works if the server checks the precondition and commits **atomically** at the source. Shared revision-based ETag logic can feed both, yet semantics and comparisons differ. Never use `304` to decide a user may overwrite the current version.

### 15.6. Negative Caching and Error Responses Need Policies Too

HTTP `404` can be cached per rules if allowed; if a resource is created right after a browser/CDN stores `404`, users keep seeing old NotFound responses. For frequently created resources, configure appropriate `Cache-Control` on `404`s and never emit ETag/`304` from false NotFound results caused by database replica lag. Never turn `500`/timeouts into `304` or `404` just to boost hit rates.

## 16. Measuring 304 Effectiveness via Bandwidth, Latency, and Source QPS

`304` pays off when **stored representations remain valid** and body savings exceed validation costs. A bare "90% 304 rate" is insufficient for sound caching decisions.

### 16.1. Classify Traffic Before Calculating

| Read type | Reaches origin? | Sends body over examined hop? | Benefit |
| --- | --- | --- | --- |
| Fresh browser cache hit | Does not hit edge/origin for that call | No body download | Saves entire network round trip |
| Fresh CDN hit | Hits CDN, skips origin | CDN may send body to browser | Reduces origin load; not necessarily edge egress |
| Conditional GET → 304 | Validation reaches a hop or origin | No body sent on 304 | Saves body bytes, still pays request/RTT |
| Conditional GET → 200 | Yes | Sends new body | Ensures current representation |
| Unconditional GET → 200 | Yes | Sends body | Cold cache or client omitted validator |
| Cache disabled/`no-store` | Usually hits network | Usually full body per GET | Prioritizes security/freshness per policy |

### 16.2. Conditional Byte-Savings Estimate

Suppose a 180 KB JSON response, where `304` carries a 0 KB **representation body** (headers still take bytes). Across 10,000 conditional requests, 6,000 return `304`:

~~~text
Avoided body retransmission (estimate):
  6,000 × 180 KB = ~1,080,000 KB, i.e., ~1.08 GB (decimal)

However:
  HTTP headers are still transmitted.
  Server still receives and evaluates requests.
  Caching intermediaries affect hop transfers.
  Compression lowers on-wire body size below raw 180 KB.
~~~

These numbers illustrate an **assumed 180 KB size**. Measure real compressed wire bytes per hop and distinguish edge vs. origin egress. `304` saves bandwidth yet avoids zero DB queries if origin builds full bodies to compute validators.

### 16.3. Minimum Metrics

| Group | Metric | Question |
| --- | --- | --- |
| HTTP status | `http_200`/`http_304`/`http_412` per endpoint group | Are clients receiving full bodies or validations? |
| Client/CDN cache | Fresh hits, stale hits, revalidations, cache bypasses | How many requests **avoided origin**? |
| Validator | ETag match/mismatch, Last-Modified-only path | Are conditions mis-evaluated? |
| Body/bytes | Uncompressed size, encoded response bytes, header bytes | How much bandwidth was actually saved? |
| Origin | Request count, controller p95/p99, version lookup latency | Is `304` actually cheaper than `200` on the backend? |
| Source | DB QPS, query/serialization CPU, Redis/Caffeine hit/miss | Did HTTP reduce data source load? |
| Freshness | Source revision vs. observed version, stale duration | Are false `304`s returned post-commit? |
| Security | Authorization decisions, cross-user leakage tests | Are revoked bodies reused? |
| CDN | Edge hit ratio, origin shield requests, `Age`, purge latency | Does shared caching behave properly after publish? |

### 16.4. Never Put Raw ETags/User-Specific URIs in Metric Labels

Labels per `productId`, `userId`, raw path, `tenantId`, or individual ETag create millions of time series and leak info. Use endpoint templates, cache policy classes, status families, tiers, variant groups, and boolean validator-match flags. For debugging single resources, use sampled, anonymized, access-controlled tracing.

### 16.5. Optimizing the Wrong 304 Rate Hurts UX

Setting `Cache-Control: no-cache` on immutable static CSS/JS forces frequent browser revalidation yielding lots of `304`s while still hurting page-load latency with network RTTs. Fingerprinted assets with long `max-age` **make zero requests** and load faster. Conversely, stretching TTLs on sensitive permissions just to reduce `304`s breaks correctness. Optimize **time-to-content, origin load, and freshness SLOs**, not a single ratio.

## 17. Testing Conditional GET and 304

Proper `304` tests confirm **status code + empty body + accurate metadata + skipped body loader when early 304 applies**, plus fresh bodies after revision updates.

### 17.1. Sample Request Sequence with curl

Commands below target a Spring API running in a **test environment** at `localhost:8080`; these are illustrative learner commands, not a live server run by this lesson.

~~~bash
# Initial call: request full response (e.g., returns 200 + ETag).
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  'http://localhost:8080/api/public/products/982'

# Revalidate with stored ETag: if unchanged, receives bodyless 304.
curl -i \
  -H 'If-None-Match: "card-json-v3-1-982-vi-r7"' \
  -H 'Accept-Language: vi' \
  'http://localhost:8080/api/public/products/982'

# Send old ETag after DB bumps revision: receives 200 with new ETag/body.
curl -i \
  -H 'If-None-Match: "card-json-v3-1-982-vi-r7"' \
  'http://localhost:8080/api/public/products/982'
~~~

Using `curl` manually, the second command receives only **bodyless `304`**; `curl` does not maintain a persistent HTTP cache combining bodies like a browser. To verify **reusing stored representations**, test with a real browser/HTTP cache implementation or a test client explicitly retaining both body and validator.

**Do not confuse:** `curl -I` sends a HEAD request, not GET; helpful for inspecting headers, yet never proves GET bodies are cached/reused. Manually sending `If-None-Match` without storing a body can receive `304` with nothing to display as JSON.

### 17.2. MockMvc Test: Matching ETag Returns 304 Without Loading Body

JUnit 5, Mockito, and Spring MVC Test example using `ProductHttpController`, `ProductHttpRepository`, and the records from Section 11. Place classes in appropriate packages/test sources:

~~~java
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

public class ProductHttpCacheTest {
    @Test
    void unchangedRepresentationReturns304WithoutLoadingBody()
            throws Exception {
        ProductHttpRepository repository =
                mock(ProductHttpRepository.class);
        ProductKey key = new ProductKey(1L, 982L, "vi");
        when(repository.findVersion(key)).thenReturn(
                Optional.of(new ProductVersion(
                        7L, Instant.parse("2026-12-04T10:30:00Z"))));
        MockMvc mvc = MockMvcBuilders.standaloneSetup(
                new ProductHttpController(repository)).build();

        mvc.perform(get("/api/public/products/982")
                .header("Accept-Language", "vi")
                .header(HttpHeaders.IF_NONE_MATCH,
                        "\"card-json-v3-1-982-vi-r7\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                    HttpHeaders.ETAG,
                    "\"card-json-v3-1-982-vi-r7\""))
            .andExpect(content().string(""));

        verify(repository).findVersion(key);
        verify(repository, never()).findCardAtRevision(
                any(ProductKey.class), anyLong());
    }
}
~~~

When the application uses security filters, test with a Spring context/slice test including real security, not just standalone MockMvc. This test only verifies status/headers and skipped body loading in an illustrative controller; it does not prove browsers hold the matching stored representation.

### 17.3. Test Mismatched ETag Returns 200 Even When Timestamp Suggests Unchanged

~~~java
@Test
void ifNoneMatchTakesPrecedenceOverIfModifiedSince()
        throws Exception {
    ProductHttpRepository repository =
            mock(ProductHttpRepository.class);
    ProductKey key = new ProductKey(1L, 982L, "vi");
    when(repository.findVersion(key)).thenReturn(
            Optional.of(new ProductVersion(
                    8L, Instant.parse("2026-12-04T10:30:00Z"))));
    when(repository.findCardAtRevision(key, 8L)).thenReturn(
            Optional.of(new ProductCard(
                    982L, "Bàn mới", "vi", 8L)));

    MockMvc mvc = MockMvcBuilders.standaloneSetup(
            new ProductHttpController(repository)).build();

    mvc.perform(get("/api/public/products/982")
            .header("Accept-Language", "vi")
            .header(HttpHeaders.IF_NONE_MATCH,
                    "\"card-json-v3-1-982-vi-r7\"")
            .header(HttpHeaders.IF_MODIFIED_SINCE,
                    "Sat, 05 Dec 2026 03:00:00 GMT"))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.ETAG,
                "\"card-json-v3-1-982-vi-r8\""))
        .andExpect(jsonPath("$.revision").value(8));

    verify(repository).findCardAtRevision(key, 8L);
}
~~~

This method goes inside `ProductHttpCacheTest` using the previous test's imports. It intentionally supplies an `If-Modified-Since` that would yield `304` **if ETag were ignored**, proving `If-None-Match` precedence. In production, the selected representation's version must also change whenever bytes change; timestamps alone fail on sub-second updates.

### 17.4. Full Lifecycle Test of Validator and Stored Body

~~~text
Step 1: Unconditional GET -> 200, ETag "rev7", body rev7.
        HTTP cache stores body, status, headers, variant.

Step 2: GET while response still fresh -> cache serves body rev7
        with no new request sent to origin.

Step 3: Cache stale, GET + If-None-Match "rev7".
        Origin -> bodyless 304, with relevant metadata.
        Client reuses the exact stored body rev7.

Step 4: DB COMMITs rev8.
        While client retains freshness budget, may not query origin yet.

Step 5: On validation, If-None-Match "rev7".
        Origin -> 200, ETag "rev8", body rev8.
        Client replaces stored response accordingly.
~~~

Step 2 and body reassembly in Step 3 require a **real HTTP cache** (browser, proxy/cache integration) or a test client implementing cache state. `MockMvc` merely invokes the controller without proving private/browser caches reuse stored bodies.

### 17.5. Edge-Case Test Matrix

| Case | Expected |
| --- | --- |
| No stored body yet client sends ETag | Server may return `304`; client must never treat it as full JSON |
| ETag matches | `304`, no body, accurate cache metadata |
| ETag mismatches | Successful GET returns `200`/new body per selected representation |
| Both `If-None-Match` and `If-Modified-Since` | `If-None-Match` wins; never false `304` from timestamp |
| `If-Modified-Since` only | `304` when time condition genuinely satisfied |
| Two updates within one second | ETag revision increments; never rely on `Last-Modified` alone |
| Weak vs. strong ETag | GET/`If-None-Match` uses weak comparison; `If-Match` uses strong |
| PUT/`If-None-Match: *` on existing resource | `412`, not `304` |
| GET Vietnamese vs. English | `Vary`/validators never mix the two languages' bodies |
| gzip vs. identity encoding | Strong ETag never shared across byte-different representations |
| Different user / revoked permission | Never return `304` confirming cached body no longer authorized |
| Resource `DELETE`d after client cached `200` | Never return `304` from deleted object's ETag |
| CDN purged yet browser still fresh | Browser may skip requesting; test matches stale budget |
| Proxy alters `Cache-Control` on `304` | Stored response updates metadata properly |
| Shallow ETag filter | `304` saves wire bytes yet controller/DB may still execute |
| Out-of-order revision: Redis stale | Origin never emits stale validators past allowed limit |
| Conditional HEAD | Sends no body; headers/status follow semantics |
| Response with `no-store` | Compliant caches do not store body for reuse |
| Large streaming files | Never apply blanket shallow buffering/filters |

### 17.6. Do Not Misread DevTools

In Chrome/Firefox DevTools, reload, hard reload, disable cache, Service Workers, and proxies alter request headers and cache behavior. When seeing `304` in the Network tab, inspect **request headers** (`If-None-Match`, `If-Modified-Since`), response cache headers, `Age`, and **transferred bytes**. The UI may preview the cache-reassembled payload even though the network response was `304`; never interpret that as `304` sending a JSON body over the wire.

To verify a browser fresh hit, check whether any network request left for origin; to verify `304`, check the request went out and the response had no body; to verify an edge hit, inspect CDN diagnostics/metrics. None of those three measurements substitutes for the others.

## 18. Practice Scenarios: Explaining 304 and Choosing Policies

### A. API Returns 304 Yet Frontend Reports "No JSON"

The frontend stored ETag `"v7"` in a local variable, sent `If-None-Match`, yet discarded the v7 body. The server returned `304`; `fetch` code tried parsing JSON from the `304` response and failed on an empty body.

**Analysis:** `304` relies on a **stored representation** the client is expected to hold, never carrying new JSON. If managing caches manually, persist body + ETag + key/variant/expiry together, or omit conditional headers when the body is missing. For browser HTTP caches, let the browser manage body reuse instead of reading `304` as `200`.

### B. Data Unchanged Yet Every Request Hits the Server

Origin sets `Cache-Control: no-cache` + ETag. On every page navigation, browsers send conditional GETs and receive `304`. Seeing a high `304` rate, the team assumes optimization is maxed out.

**Analysis:** `no-cache` allows storage yet forces revalidation before reuse, keeping requests/RTTs alive. If public data tolerates 30 seconds of staleness, consider `max-age=30` for zero-network fresh hits. Conversely, if validation is mandatory every time, `304` is an intentional trade-off.

### C. 200 Returns Gzip, 304 Returns Identity Validator

Origin computed a strong ETag from the uncompressed body, while the CDN gzipped the body and preserved the tag. Clients hold gzipped bytes, verify the ETag, yet the validator fails to reflect the actual representation data bytes.

**Analysis:** Strong validators must match the selected representation, including content coding where applicable. Check compression settings, `Vary: Accept-Encoding`, per-variant ETags, and CDN behavior. Never assume a strong ETag for identity JSON stays strong for gzipped JSON.

### D. User Switches Language Yet Still Sees Vietnamese Body

The API serves `Accept-Language: vi` and `en` on the same URL without `Vary: Accept-Language`. Browsers/proxies reuse the cached `vi` response when `en` requests arrive.

**Analysis:** Emit `Vary` matching content negotiation, generate variant-specific ETags, and test both `vi → en` and `en → vi` ordering. If language sits in the URL/query, verify URI normalization in cache keys too.

### E. Admin Updates Product Yet Browsers Keep Showing Old Copy

DB and Redis hold revision 8; CDN purge succeeded; yet browsers still hold a fresh `max-age=300` response for rev 7. Browsers send no requests, so origin cannot return `200` or `304`.

**Analysis:** CDN purges cannot force private browser caches to expire early. When immediate visibility is needed, use URL versions/epochs, tighter cache directives, or post-mutation bypass/revision-aware requests. Never just add ETags, since ETags do not push invalidation to browsers.

### F. Only Category Name Changes Yet Product ETag Stays Unchanged

Product JSON embeds `category.name`, yet the ETag uses only `product.updated_at`. Renaming a category leaves product timestamp unchanged, so the server returns `304` for a changed representation.

**Analysis:** Validators must cover every dependency affecting the body. Use materialized snapshot revisions, dependency versions, or consistent-snapshot hashes rather than an incomplete single-row timestamp. Caffeine/Redis app caches must also invalidate derived entries properly.

### G. Two Updates Within One Second Share the Same Last-Modified

Product rev 7 and rev 8 commit within the same second. `Last-Modified` rounds to seconds, so requests with the old `If-Modified-Since` receive `304` despite the new body.

**Analysis:** Use revision-based ETags, ensure `If-None-Match` takes precedence, and test consecutive sub-second updates. One-second timestamps are too weak for rapidly written data.

### H. Client Uses If-None-Match for Source Updates

A developer wants to prevent lost updates on PUT and copies GET logic: if validator matches, return `304`; if not, write to DB.

**Analysis:** That reverses the semantics. PUT typically uses strong-validator `If-Match` ("write only if version still matches"), returning `412` on mismatch. `If-None-Match: *` creates only if absent, failing with `412`. Enforce atomic updates at DB/source.

### I. Matching ETag Yet User Lost Permission

A user was authorized for profile version 7, then permission was revoked. The user sends `If-None-Match: "profile-v7"`; origin skips authorization and returns `304`.

**Analysis:** `304` is not proof of current authorization. Authenticate/authorize **before** selecting representations and evaluating conditional headers. For sensitive data, consider `no-store` and session/credential revocation rather than treating ETag as a security token.

### J. CDN Serves Stale JSON While Origin Has Newer Revision

Origin DB is at revision 42, yet a service reads Caffeine L1 at revision 41 to generate the ETag. Browsers holding rev 41 get `304` from origin. HTTP headers look valid while business data is stale.

**Analysis:** The fault lies in the validator's source. Use source-of-truth revision checks, hard staleness bounds, multi-pod invalidation, or consistent conditional reads; `304` cannot fix Redis/Caffeine consistency bugs.

### K. Shallow ETag Cuts Bandwidth Yet DB Load Stays High

A Spring API builds a 3 MB JSON report via 15 DB queries. Enabling `ShallowEtagHeaderFilter` turns many responses into `304`, yet CPU/DB QPS barely move.

**Analysis:** The filter must still wait for the full body to hash it; it saves wire transfer yet keeps all body-building work. To offload the source, move authoritative revision/snapshot ID checks ahead of queries/serialization with a deep ETag to return `304` early where appropriate.

### L. 304 Response Contains JSON, Breaking Client Parsers

A controller returns `ResponseEntity.status(304).body(dto)` trying to "keep response format uniform." Proxies drop the body or clients fail on framing errors.

**Analysis:** `304` has no representation body. Emit required metadata headers like `ETag`, `Date`, `Vary`, and `Cache-Control` per contract. Bodies belong only on appropriate statuses like `200 OK`; if a JSON status payload is needed, design a separate API representation instead of `304`.

### M. Browser Sees Only 304, Yet URL Has No Stored Body

An app saves ETags in `localStorage` to cut post-reload calls, yet the browser HTTP cache was cleared. The server still returns `304` for the manually sent ETag.

**Analysis:** Manage validators and bodies on the same lifecycle. When the body is gone, issue an unconditional GET. Never treat `304` as "empty JSON means unchanged" without the prior copy.

### N. Cache-Control Changed on 304 Yet CDN Keeps Old TTL

Origin lowered `max-age` from 300 to 30 because catalog updates sped up. The CDN receives `304` with the new `Cache-Control`, yet custom edge logic updates only the ETag and skips freshness metadata.

**Analysis:** HTTP caches must apply updated header metadata from `304` per caching rules. Audit `Date`, `Age`, `Cache-Control`, and edge overrides rather than assuming "unchanged body means unchanged TTL."

### O. CDN Serves User A's Content to User B

An API uses `Cache-Control: public` on an authenticated profile endpoint with URL-only CDN keys, assuming `Vary: Cookie` secures it. User B receives A's representation.

**Analysis:** This is a data leak. Classify private data properly, emit `private`/`no-store`, exclude the endpoint from shared caching, and verify auth on every request. Never replace authorization with `ETag`/`Vary`. Test across multiple users, tokens, and logout flows.

### P. Valid 304 Header Yet Cached Body Uses Old Schema

API v4 changed its JSON schema while still building ETags solely from `productId + rowRevision`. Browsers holding v3 for the same revision get `304` from origin and keep reusing v3 even though frontend JS expects v4.

**Analysis:** ETags must reflect the **selected representation**, not merely the database row. Whenever serializer/schema changes affect bytes or semantics, bump the representation version in validators/URLs and plan cache migrations. Test mixed-version rolling deploys across pods.

## 19. Design and Testing Checklist for HTTP 304

### 19.1. Stored Representations and Validators

- [ ] A matching **stored response body** exists; never retain only the ETag after losing the body.
- [ ] Understand fresh cache hits send zero network requests, while `304` always involves a conditional request/response at the examined hop.
- [ ] On ETag match, GET/HEAD returns bodyless `304` with proper metadata; on mismatch, returns current representation.
- [ ] ETags derive from the selected representation, reflecting schema, locale, projection, encoding, and dependency changes.
- [ ] For strong ETags, byte-level equivalence is verified; use weak ETags when only semantic equivalence holds.
- [ ] `If-None-Match` uses appropriate weak comparison and takes precedence over `If-Modified-Since`.
- [ ] `Last-Modified` covers the full representation and accounts for sub-second multi-updates.
- [ ] Never substitute GET `If-None-Match` for strong-precondition `If-Match` on PUT/PATCH.
- [ ] Issue full GETs whenever clients lose stored bodies; never parse `304` as JSON.

### 19.2. Freshness, Metadata, and Vary

- [ ] `Cache-Control` clearly separates `public`/`private`, `no-cache`/`no-store`, and `max-age`/`s-maxage`/`must-revalidate`.
- [ ] `Vary` covers request headers affecting representation; never mixes locales, encodings, or content types.
- [ ] CDN query parameters/cache keys are canonicalized without stripping body-affecting dimensions.
- [ ] `200` and `304` emit compatible metadata: `ETag`, `Last-Modified`, `Date`, `Cache-Control`, `Vary` per rules.
- [ ] HTTP caches merge metadata from `304`, compute age via `Age`/`Date`, and never reset TTLs arbitrarily.
- [ ] CDN/publishers plan purges/versioning; team recognizes fresh browser caches can still serve after CDN purges.
- [ ] Fingerprinted static assets use `immutable`/long TTLs instead of constant revalidation.
- [ ] Shallow ETag filters are not enabled on streaming or huge payloads without measuring memory/CPU costs.

### 19.3. Spring/API and Source Consistency

- [ ] Spring endpoints verify authorization, resource existence, and selected representation before conditional validation.
- [ ] `WebRequest.checkNotModified`/framework APIs handle semantics properly instead of naive raw string comparisons ignoring weak/strong rules.
- [ ] When returning `304` early, revision metadata sources are trustworthy and cover every body dependency.
- [ ] Body and ETag on `200` come from the same snapshot/revision; tested under concurrent writes.
- [ ] Tests verify ETag precedence when GET sends both `If-None-Match` and `If-Modified-Since`.
- [ ] `304` responses carry no JSON body; never blindly force `Content-Length=0`.
- [ ] If using `ShallowEtagHeaderFilter`, verify whether repository/serialization still execute.
- [ ] Redis/Caffeine/DB maintain invalidation/epochs within stale budgets; origin never issues `304` from expired app caches.
- [ ] Never use `304` instead of source transactions/CAS; PUT/PATCH enforce `If-Match`/proper preconditions.

### 19.4. Security, Observability, and Testing

- [ ] Private user/tenant data uses `private`/`no-store` appropriately; shared caches never leak responses.
- [ ] Servers never confirm ETags with `304` once callers lose permission; authorization runs before cache validators.
- [ ] ETags contain no PII, secrets, or unwanted tracking IDs.
- [ ] Tested browser `200` → stored body → `304` → body reuse → update → new `GET 200`.
- [ ] Tested sub-second `Last-Modified`, gzip/identity, `vi`/`en`, weak/strong `If-None-Match`, `HEAD`, and PUT/`412`.
- [ ] Tested `404`/`401`/`403` and source errors preserve proper semantics instead of turning into `304`s.
- [ ] Tested CDN purge while browser remains fresh, edge cache keys, and reverse proxy header updates.
- [ ] Separately measure browser fresh hits, CDN hits, origin conditional requests, `200`/`304` counts, compressed bytes, and source DB QPS.
- [ ] Metrics/tracing monitor stale violations, revision gaps, and p95/p99 without high-cardinality raw ETag/user-URI labels.
- [ ] Clear owner and rollback runbook for cache headers/validators if staleness or data leaks emerge post-deploy.

## 20. Summary: Reading the True Meaning of "Not Modified"

A correct conditional GET requires **three layers of understanding**:

~~~text
1. What does the HTTP cache hold?
   Stored response body + headers + cache key/variant + ETag.

2. What does origin verify?
   Does the current selected representation still match
   the validator under HTTP precondition semantics?

3. If 304?
   No new body. The cache applies updated metadata
   and reuses the previously stored body, if eligible for reuse.

If representation changed -> 200 with new body/validator.
If no old body exists -> cannot use 304 as data.
If unauthorized -> never use 304 to bypass authorization.
If application cache source is stale -> HTTP validators can lie.
~~~

### 20.1. Four Most Common Misconceptions

| False statement | Accurate statement |
| --- | --- |
| "304 has an empty JSON body meaning empty data" | `304` carries no body; clients reuse the stored `200` body |
| "ETags notify browsers immediately when data changes" | ETags are checked only during validation requests; fresh copies skip contacting origin |
| "Lots of 304s means zero DB cost" | Origin still receives requests; if computing validators is costly, DB/CPU stay high |
| "ETag matches so permission check isn't needed" | `304` grants no access rights; security runs before validation |

**Remember:** `304 Not Modified` is a mechanism to **confirm a stored representation remains reusable**, not an event-driven data synchronization protocol. To make it pay off, emit variant- and snapshot-accurate validators, pair them with proper `Cache-Control`/`Vary`, send zero body on `304`, and ensure browsers/CDNs retain matching stored responses. Across Caffeine, Redis, and Spring, control staleness across the **entire data path from DB to client**. Measure success by **latency, bandwidth, source load, access control, and freshness**, never by `304` ratio alone.
