# Revalidating with ETag and If-None-Match

A user opens a product page at 10:00 and reopens it at 10:01. If the product details **have not changed**, resending the entire JSON payload wastes bandwidth, serialization CPU, and transmission time. Yet if the page merely keeps an old copy under a very long TTL, the user may **miss new updates**. HTTP addresses a major part of this problem with **conditional revalidation (conditional requests)**: the client retains the old content alongside an **ETag**, and next time sends `If-None-Match` to ask the server whether that representation is still suitable.

If the validator still matches, the server can return **`304 Not Modified` without a response body**, letting the client/cache reuse the stored copy. If the representation changed, the server returns **`200 OK` with the new content and new ETag**. This does not mean the system has automatically reduced PostgreSQL reads: to decide `304`, origin still has to know the current state of the data. Thus a sound design connects **HTTP revalidation** with **Caffeine, Redis, TTLs, invalidation, versioned data, and effectiveness monitoring**.

The lesson **"Revalidating with ETag and If-None-Match"** belongs to the **HTTP Caching** chapter of the **DATA_CACHING** module. The goal is to understand exact ETag/conditional GET semantics, distinguish **strong and weak validators**, implement safely in Spring, combine HTTP caching with application caches, handle permissions and multi-tenancy, and measure **latency, bandwidth, source load, and freshness**. There are no extra prerequisites for this lesson.

## 1. The Problem: Resending Unchanged Payloads

Suppose an endpoint:

```http
GET /api/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

Returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: private, max-age=30
ETag: "product-v3-vi-r42"
Vary: Accept-Language

{"id":"p-42","name":"Balo","priceMinor":250000}
```

Here:

- `200 OK` carries a **representation** of a product.
- `ETag` is an **entity tag** representing the server-selected representation version.
- `Cache-Control: private, max-age=30` allows a private cache to keep the response and treat it as fresh under HTTP freshness rules for the corresponding window.
- `Vary: Accept-Language` indicates request language affects the representation, so caches must not arbitrarily serve the Vietnamese copy for another language.

If the user requests again after the response becomes stale, the client can use the stored ETag:

```http
GET /api/products/p-42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
If-None-Match: "product-v3-vi-r42"
```

If the server confirms the **current representation still matches**:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v3-vi-r42"
Cache-Control: private, max-age=30
Vary: Accept-Language
Date: Sat, 05 Dec 2026 03:00:30 GMT

```

The response **has no message body**. The client/cache combines the new metadata with **its previously stored body** rather than re-downloading JSON. ETag values and timestamps here are illustrative, not live API output.

**Key point:** `304` is only useful for reusing an existing copy. A client **without the original content body** cannot display the product from a `304` alone.

## 2. What Is ETag and What Is It Not?

**ETag** is an HTTP response header carrying an **opaque validator**: a server-chosen string used to test whether a current representation matches a known one.

Syntactically valid examples:

```http
ETag: "rev-42"
ETag: "sha256-opaque-abcdef"
ETag: W/"rev-42"
```

An ETag **does not have to be a content hash**. It can come from a content hash, a read-model revision, or another version identifier, **as long as validator semantics hold for the representation**.

An ETag does not by itself:

- Act as a digital signature or tamper-proof integrity check against attackers.
- Prove the latest database state was read.
- Perform authentication/authorization.
- Set TTLs, eviction policies, or memory budgets.
- Serve as a distributed lock or PostgreSQL optimistic transaction.
- Create Caffeine/Redis cache hits if the app has not designed them.
- Guarantee two formats, languages, or compression variants share identical bytes.

### Most Crucial Requirement When Generating Validators

If the server returns `304` even though the **actual representation changed**, clients can show stale data. Therefore, a system **must never reuse the same ETag for two representations that are not equivalent under the declared validator semantics**.

Conversely, if the server emits a new ETag even when the body did not change, clients receive an unnecessary `200`: wasteful for performance, yet usually far less severe for correctness than a **false 304**.

## 3. Strong ETag vs. Weak ETag

HTTP defines two kinds of entity tags.

| Kind | Syntax | General meaning |
| --- | --- | --- |
| **Strong ETag** | `"rev-42"` | Validator for representations **strong enough for byte-level equivalence of representation data** |
| **Weak ETag** | `W/"rev-42"` | Representation is considered semantically equivalent per server policy, without promising byte-for-byte identity |
| **No ETag** | Header omitted | Client cannot use an entity tag from this response to revalidate |

Example:

```http
ETag: "product-v3-vi-r42"
ETag: W/"product-v3-vi-r42"
```

`W/` **must sit outside the double quotes**. `ETag: "W/rev42"` is not a weak ETag; it is a strong tag containing the characters `W/` inside the string.

### Strong Is Not Simply "Has a DB Revision"

A source revision qualifies as a strong validator only if **every change affecting the emitted representation's bytes** changes the validator as well. Factors to examine:

- DTO/schema version and projection.
- Locale/translations.
- Date/time/currency formatting.
- Permission-based field masking.
- Media type/representation.
- `Content-Encoding` such as gzip vs. identity.
- Derived data outside the primary row's revision.

If the same `product.revision=42` yields different JSON bytes across two serializations, reusing a **strong ETag** can be wrong. You can choose a **hash of the actual serialized representation** or a version covering the full representation variant.

### When Does Weak Fit?

Weak validators are useful when byte differences do not matter to **representation semantics**, such as minor formatting differences leaving business content intact. Never equate a weak ETag with a promise of **"always fresh,"** and never use a weak validator in write preconditions requiring **strong comparison**.

## 4. Which Comparison Does `If-None-Match` Use?

For **`GET` and `HEAD`**, servers use **weak comparison** when evaluating `If-None-Match`. That means two ETags sharing the same opaque tag match even if one carries `W/`.

Illustration:

| Current ETag | Client header | Matches `If-None-Match` on GET? |
| --- | --- | --- |
| `"r42"` | `"r42"` | Yes |
| `"r42"` | `W/"r42"` | Yes |
| `W/"r42"` | `"r42"` | Yes |
| `W/"r42"` | `W/"r42"` | Yes |
| `"r43"` | `"r42"` | No |

**Weak comparison does not permit returning `304` arbitrarily for changed copies.** It only defines how **two properly generated validators** are compared.

### List of Multiple ETags

Clients may send:

```http
If-None-Match: "r40", W/"r41", "r42"
```

The server checks whether **any of the sent tags** matches the current entity tag under the appropriate comparison. Never treat the header as a single flat string compared 1:1 against the outgoing `ETag`.

**Never hand-parse with `split(",")` and `replace("\"", "")`** in production apps. HTTP entity-tag grammar and header lists have specific rules; prefer an HTTP framework or compliant parser.

## 5. `If-None-Match: *` Is a Special Case

Besides a tag list, a request can send:

```http
If-None-Match: *
```

The `*` wildcard has a distinct meaning: the condition requires **no current representation of the target resource to exist** under HTTP semantics.

- For `GET` or `HEAD`, if a current representation exists and other conditions hold, `If-None-Match: *` evaluates to **false**, and the conditional result can be `304 Not Modified` instead of sending the representation.
- If no current representation exists, the condition does not block normal request handling; the endpoint can still return `404`.
- For **non-GET/HEAD methods**, a failed condition typically yields `412 Precondition Failed`, not `304`.

Example create-if-absent:

```http
PUT /api/products/p-42 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"name":"Balo"}
```

If the resource already exists, the server can reject with `412`. This is a **write precondition**, not a GET caching strategy.

**Never use a Redis cache miss to infer you can CREATE.** On writes, existence must be checked atomically at the authoritative source so two writers do not both observe a cache miss and create duplicates.

## 6. `If-None-Match` Differs from `If-Match` in Purpose

Their names look similar yet solve different problems:

| Header | Typical use | Entity-tag comparison | If condition fails |
| --- | --- | --- | --- |
| `If-None-Match` | GET/HEAD revalidation, or create-if-absent | **Weak comparison** | GET/HEAD usually `304`; other methods usually `412` |
| `If-Match` | PUT/PATCH/DELETE preventing overwriting changed data | **Strong comparison** | Usually `412 Precondition Failed` |
| `If-Modified-Since` | Timestamp-based GET/HEAD revalidation | HTTP-date comparison | Possibly `304` |
| `If-Unmodified-Since` | Timestamp-based write constraint | Time comparison | Possibly `412` |

Optimistic update example:

```http
PUT /api/products/p-42 HTTP/1.1
If-Match: "product-v3-vi-r42"
Content-Type: application/json

{"name":"Balo mới"}
```

If that version is no longer current, the server typically returns `412`. **Precondition evaluation must be tied atomically to the authoritative write**; reading an ETag via `GET` and running an unguarded SQL `UPDATE` still has a race.

### Do Not Use Weak ETags for `If-Match`

`If-Match` uses **strong comparison**. A weak validator `W/"r42"` does not satisfy strong comparison against `"r42"`. For concurrency control, issue a strong ETag reflecting source/representation or a suitable revision token, and enforce it inside the DB transaction.

In this lesson, the focus is **`If-None-Match` for HTTP caching**, while `If-Match` is highlighted to avoid mixing up their purposes.

## 7. Conditional GET Flow and Status Codes

```mermaid
flowchart TD
    A[Client sends GET /products/p-42] --> B[Authenticate and check authorization]
    B -->|Invalid| ERR[401/403 or policy response]
    B -->|Valid| C[Select representation: tenant, media type, language]
    C --> D{Resource exists?}
    D -->|No| NF[404 per API contract]
    D -->|Yes| E[Compute or fetch current ETag matching representation]
    E --> F{If-None-Match present?}
    F -->|No| FULL[200 + body + ETag]
    F -->|Yes| G{Any tag matches?}
    G -->|Yes| NOTMOD[304 + metadata, no body]
    G -->|No| FULL
```

This is the simplified typical GET flow. Real HTTP also involves methods, unconditional response statuses, other preconditions, and precedence rules. Crucially, **never return `304` to an unauthorized request** and **never treat a Redis `MISS` as proof the resource does not exist**.

### Outcomes to Distinguish

| Status | Meaning | What should the client do? |
| --- | --- | --- |
| `200 OK` + body + ETag | Sends current representation | Update stored body and validator |
| `304 Not Modified` | Client's copy is still valid | Reuse stored body, update metadata |
| `404 Not Found` | Resource absent/hidden per policy | Handle missing resource; do not assume cache miss |
| `401/403` | Authentication/authorization failed | Never mask error with another user's cached body |
| `412 Precondition Failed` | Request precondition failed | Handle per method/contract, especially writes |
| `5xx` / timeout | Server/source failure | Do not turn into fake `304` or `404` |

A browser may render prior content after a `304` because it **reassembles from its cache**, yet the **network `304` carries no JSON body**. Custom HTTP clients must retain the prior body to reuse it.

## 8. What Does `304 Not Modified` Actually Return?

A `304` is a response **with no message body**. It is NOT:

- `200` with an empty body.
- `204 No Content`.
- "No product found."
- "Redis returned null."
- A backend error.
- Proof the server avoided hitting the database.

Example:

```http
HTTP/1.1 304 Not Modified
Date: Sat, 05 Dec 2026 03:01:00 GMT
ETag: "product-v3-vi-r42"
Cache-Control: private, max-age=30
Vary: Accept-Language

```

Under HTTP semantics, origin should include the current representation's relevant headers in `304`, such as `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location`, and `Vary` **when they belong to headers the server would emit on the corresponding 200 response per protocol rules**.

Never emit a JSON payload like `{"notModified":true}` with `304` expecting clients to parse it. Returning a custom JSON status is a **different API contract** and must not masquerade as HTTP 304.

### How Do Caches Process 304?

A compliant HTTP cache updates its stored response's metadata using applicable headers from `304`, then serves the **old body** to satisfy the current or future requests per caching rules. Not every browser/library exposes raw `304` to application JS; network/proxy tools observe `304` while API callers receive a synthesized cached response.

**A proxy/CDN can revalidate with origin and return 200 to end users from its stored body.** Therefore, measure both origin behavior and every cache layer.

## 9. Freshness and Revalidation: TTL Is Not ETag

HTTP caching asks two questions:

1. **Freshness:** may the stored response still be used without checking with origin?
2. **Revalidation:** when checking is needed, does origin agree the stored representation is still suitable?

`Cache-Control` governs freshness; `ETag` provides validators for revalidation.

```mermaid
flowchart TD
    A[Cache holds stored response] --> B{Still fresh per HTTP policy?}
    B -->|Yes, no forced revalidation| C[Return cached body, usually no origin call]
    B -->|Stale or revalidation required| D[GET + If-None-Match if ETag present]
    D --> E{Origin response}
    E -->|304| F[Update metadata; reuse cached body]
    E -->|200| G[Replace body, ETag, and metadata]
    E -->|Error| H[Handle fallback/stale only if permitted]
```

### Common Directives Table

| Directive | General effect |
| --- | --- |
| `max-age=60` | Defines 60-second freshness lifetime per HTTP age rules |
| `no-cache` | Storable, yet must **revalidate** before reuse |
| `no-store` | Must not store response per HTTP cache policy |
| `must-revalidate` | When stale, must not reuse without successful revalidation per rules |
| `private` | For private caches; shared caches must not store per directive |
| `public` | Allows shared caches to store when other protocol conditions hold |
| `stale-while-revalidate=N` | Allows serving stale within window N under specified conditions while revalidating |
| `stale-if-error=N` | May allow serving stale within limit N on eligible errors |

**`no-cache` does not mean `no-store`.** This is one of the most common mistakes. `no-cache` pairs naturally with ETags to leverage `304`; `no-store` forbids caching responses for reuse.

### `max-age=0` Is Not an ETag

`max-age=0` makes a response stale nearly immediately, typically prompting revalidation on reuse. Yet it **creates no validator**; without a usable ETag/Last-Modified, the next call must re-download the entire body.

### `must-revalidate` Does Not Mean "Every GET Calls Origin"

While fresh, caches may continue serving without contacting origin absent other directives. `must-revalidate` constrains **reusing already-stale responses**, not forcing every fresh GET through origin.

## 10. Timeline Example: 30-Second TTL with ETag

Suppose a response is stored at T=0:

```text
T=0    GET -> 200, ETag "r42", max-age=30, stores body
T=10   GET -> cache still fresh -> returns cached body (no origin call)
T=29   GET -> cache still fresh -> returns cached body
T=35   GET -> stale -> If-None-Match: "r42"
T=35   Origin confirms still r42 -> 304, cache updates metadata
T=40   GET -> can reuse body from cache
T=70   GET -> revalidate; origin now r43 -> 200 + new body + ETag "r43"
```

These timestamps are **simplified** (HTTP age uses `Date`/`Age`, transport delays, and response timing rather than always matching raw wall-clock T). The core idea:

- **Not every request sends `If-None-Match`.**
- Caches use freshness policies to decide when conditional requests are needed.
- After 304, metadata can be updated per rules.
- When the representation changes, 200 fetches the new body.

### What If Data Changes at T=5?

With `max-age=30`, a cache holding a fresh old copy can serve it until ~T=30 without consulting origin, depending on request directives and policy. An ETag **does not notify browsers that the DB just committed at T=5**.

Therefore, **maximum staleness** requirements must be engineered via freshness lifetimes, invalidation/revalidation triggers, event propagation, or bypasses when necessary. Even a perfect ETag cannot improve freshness if caches **never contact origin** during the permitted window.

## 11. `If-None-Match` and `If-Modified-Since` Appearing Together

HTTP has two common validator kinds:

- **ETag**: representation token.
- **Last-Modified**: representation modification time, usually at one-second precision.

A request may carry both:

```http
GET /api/products/p-42 HTTP/1.1
If-None-Match: "product-v3-vi-r42"
If-Modified-Since: Sat, 05 Dec 2026 03:00:00 GMT
```

When `If-None-Match` is present, the recipient must prioritize the entity-tag condition and **ignore `If-Modified-Since` when evaluating preconditions per HTTP rules**. Never write `if (etagMatch || lastModifiedNotLater) return 304`; if the ETag differs while the timestamp falls in the same second, that logic produces a **false 304**.

### Pros and Cons of Last-Modified

```http
Last-Modified: Sat, 05 Dec 2026 03:00:00 GMT
```

Pros: simple, broadly compatible. Cons:

- Cannot distinguish two updates within the same second.
- Fragile when clocks skew or timestamps fail to reflect read models.
- May omit locale/projection/serialization changes.
- Multi-table aggregated resources may lack a single accurate `updated_at`.

ETags generally enable finer-grained validation, provided **tag generation genuinely covers representation changes**.

## 12. One ETag Must Match One Representation Variant

One URL can have multiple representations:

```text
GET /products/p-42, Accept-Language: vi
GET /products/p-42, Accept-Language: en
GET /products/p-42, Accept-Encoding: gzip
GET /products/p-42, Accept-Encoding: identity
GET /products/p-42, Accept: application/json
GET /products/p-42, Accept: application/problem+json
```

Never casually assign the same strong ETag when representation data bytes differ.

### Locale and `Vary`

```http
HTTP/1.1 200 OK
Content-Language: vi
ETag: "p42-v3-vi-r42"
Vary: Accept-Language
```

```http
HTTP/1.1 200 OK
Content-Language: en
ETag: "p42-v3-en-r42"
Vary: Accept-Language
```

`Vary` guides caches in picking the **stored response matching request headers**, preventing variant mix-ups. ETag validates the **selected representation**. Both must be right; `Vary` does not replace ETag, and ETag does not replace `Vary`.

### Compression and Strong ETag

`gzip` and `identity` are differently content-coded representations with different bytes. With **strong ETags**, ensure tags align with actual representation data per content-coding. You can issue distinct tags for gzip vs. identity or adopt a semantically valid weak-validator strategy. Inspect CDNs/reverse proxies that auto-compress bodies so they **do not invalidate strong validator semantics**.

You need not embed the raw `Accept-Encoding` header into the ETag; what matters is the **selected representation** and its consistency.

## 13. Designing ETags from Content Hashes or Versions

Two main strategies:

### Approach A — Hash of Generated Representation

```text
DTO + negotiated locale/media type
  -> deterministic serialization to bytes
  -> hash
  -> content-coding-appropriate ETag
```

Pros: if computed over representation bytes with negligible collision risk, yields an accurate strong validator. Cons:

- Computing the ETag may require **serializing the entire body**.
- If DB loads are needed to build the body, `304` **saves no representation-building work** at origin.
- Unstable JSON field ordering/formatting can alter ETags even when logical data is unchanged.
- Must account for `Content-Encoding` and every relevant byte/variant.

### Approach B — Version/Revision of Read Model

```text
tenant + productId + schemaVersion + locale
  + publishedRevision
    -> ETag "p3-vi-r42"
```

Pros: fast check when revision lives in a metadata cache/index. Cons: you must prove **every change capable of altering the representation** changes the validator.

If a product name updates without bumping revision, or view v3 adds a field while reusing v2's ETag, the server can return a false `304`. Therefore:

- Include **representation/schema version** in the validator or namespace.
- Cover changes from joined/derived data.
- Avoid incomplete `updatedAt` timestamps on composite views.
- Plan for delete/recreate recycling of IDs (generations).
- Source metadata from the **same snapshot** as the returned body under concurrency.

### Design Principle

\[
\text{Representation changed in validator terms}
\Rightarrow \text{ETag must change}
\]

The converse is optional: changing the ETag unnecessarily causes redundant body downloads, yet is usually far safer for correctness.

## 14. False 304: A Worse Bug Than False 200

**False 304:** server claims "not modified" even though the current representation differs from the client's stored copy.

```text
T0 Client stores {"priceMinor":250000} with ETag "r42"
T1 DB updates price to 270000
T2 ETag generator still emits "r42" because it only checks product.nameRevision
T3 Client sends If-None-Match: "r42"
T4 Server returns 304
T5 Client keeps showing 250000 despite source having 270000
```

A validator bug **hides updates**. By contrast, a false `200` merely re-sends the body unnecessarily, mostly wasting resources.

### Causes of False 304

- Tag derived from one table while representation joins multiple tables.
- Revision not incremented when background enrichment or localization updates.
- Unversioned schema/serializer changes.
- Stale strong ETag kept after proxy compression/transformation.
- Emitting ETag from stale cached metadata rather than the current source view.
- ID reuse resetting revisions without a generation counter.
- Ignoring tenant/role/locale during representation selection.
- Using overly coarse timestamp precision.

**ETag is part of the correctness contract, not merely a networking optimization.**

## 15. Separating "ETag Matches" from "Source Data Is Current"

A subtle bug:

```text
Redis holds ProductCard rev17 + ETag "r17"
PostgreSQL already COMMITted rev18
Redis missed invalidation

GET If-None-Match: "r17"
Server reads only Redis rev17
-> returns 304 "r17"
```

Relative to the **existing cache entry**, the tag matched. Yet if the contract requires reflecting DB commit rev18 sooner, origin just validated against a **stale data tier**. The HTTP protocol itself cannot detect source consistency gaps.

### Proper Validation Requires a Contract-Valid "Current Representation"

Origin may only return `304` based on a **representation it is authorized to consider current** under freshness/consistency policies.

Options:

1. Read metadata/version from the authoritative source.
2. Use Redis version metadata reliably updated via events/CDC with explicit staleness limits.
3. Use cached snapshots when business **permits staleness** up to a hard deadline.
4. Bypass application caches for transactional endpoints requiring strong consistency.

No single answer fits all. Crucially, **never upgrade "Redis still holds the key" into "the DB surely has not changed."**

## 16. Spring MVC: Conditional GET Example Following HTTP Conventions

A controller can use `WebRequest.checkNotModified(etag)` so Spring evaluates HTTP preconditions instead of manually parsing `If-None-Match`.

Example:

```java
import java.time.Duration;
import java.util.Locale;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
class ProductHttpController {
    private final ProductQueryFacade facade;

    ProductHttpController(ProductQueryFacade facade) {
        this.facade = facade;
    }

    @GetMapping("/api/products/{id}")
    public ResponseEntity<ProductDto> get(
        @PathVariable UUID id,
        Locale locale,
        WebRequest request) {

        // Facade authenticates/authorizes and picks snapshot
        // with proper version; DB I/O not yet optimized here.
        ProductSnapshot snapshot = facade.readAuthorizedSnapshot(id, locale);

        String etag = "\"product-v3-"
            + locale.toLanguageTag()
            + "-r" + snapshot.revision() + "\"";

        CacheControl policy = CacheControl.maxAge(
            Duration.ofSeconds(30)).cachePrivate();

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .eTag(etag)
                .cacheControl(policy)
                .varyBy("Accept-Language")
                .build();
        }

        ProductDto dto = mapToDto(snapshot, locale);

        return ResponseEntity.ok()
            .eTag(etag)
            .cacheControl(policy)
            .varyBy("Accept-Language")
            .body(dto);
    }
}
```

This is an **illustrative example**: `ProductQueryFacade`, `ProductSnapshot`, `ProductDto`, `mapToDto`, 404 lookup, and authorization must be implemented by the project. Never copy the snippet verbatim while dropping missing-resource or source-error handling.

### Understanding the Sample Code Accurately

- `WebRequest.checkNotModified(etag)` evaluates preconditions per Spring/WebRequest, avoiding raw header comparisons.
- The example **loads the snapshot before checking ETag**. It saves **body serialization and bandwidth**, yet does not avoid DB queries.
- `facade.readAuthorizedSnapshot` must evaluate permissions **before deciding 304**.
- Ensure `snapshot.revision()` covers every field `mapToDto` emits for that locale.
- If the response changes by permissions/feature flags, keys/validators and cache policies must reflect that.
- Spring/proxies/filters can process conditional responses in certain setups; test raw HTTP so headers/statuses are not applied twice.

**Never treat a passing controller unit test as proof that browsers/edge caches use the ETag.** Observe real `If-None-Match` requests and real `304` responses.

## 17. Common Bug: Raw String Comparison on `If-None-Match`

Incomplete code:

```java
String incoming = request.getHeader("If-None-Match");
if (etag.equals(incoming)) {
    return ResponseEntity.status(304).build();
}
```

Wrong or incomplete because:

- Header may contain a **list of multiple tags**.
- Weak vs. strong comparison must match the method.
- Wildcard `*` exists.
- Other preconditions have precedence rules.
- Resource may not exist or authorization may fail.
- `304` requires valid metadata, not just status.
- Clients may quote/escape validators per standard syntax.

**Use Spring's conditional check APIs or a protocol-compliant HTTP library** instead of a few lines of string equality. If no framework support exists, test a full standard HTTP precondition test suite.

## 18. Spring `ShallowEtagHeaderFilter`: Easy to Enable, Does Not Remove All Costs

Spring MVC provides mechanisms like **`ShallowEtagHeaderFilter`** to generate ETags from the generated response content. Useful for adding conditional caching without modifying every controller.

Crucial caveat: **shallow ETags are computed after the response body is rendered/buffered by the filter**. Thus even when the client receives `304` instead of the body, origin still ran:

- Controller/service execution.
- PostgreSQL queries.
- JSON serialization.
- Buffering the response body to hash the validator.
- Corresponding CPU/RAM usage.

Therefore:

| Goal | Does Shallow ETag help? |
| --- | --- |
| Reduce bytes sent to client when representation is unchanged | Possibly |
| Eliminate origin DB queries | **Not by default** |
| Skip controller JSON rendering | **Not by default** |
| Control TTL | Requires separate `Cache-Control` |
| Enforce tenant/authorization | Remains application responsibility |
| Guarantee accurate version post-DB-commit | Requires dedicated source/invalidation design |

When sources are expensive, **metadata/version-first** to return `304` before loading large bodies is far more effective—provided metadata is reliable and consistency holds.

### Should You Enable the Filter Globally?

No. Weigh body sizes, streaming, compression, authorization, and memory overhead. Large streaming responses must never be buffered blindly just to hash an ETag. If the application already generates strong ETags, verify filter configuration so validators are not overwritten or duplicated.

## 19. Metadata-First Optimization: Saving Body Generation Too

Baseline path:

```text
GET -> DB fetches full ProductSnapshot
    -> computes ETag from snapshot
    -> if matched, returns 304
```

Saves network bytes yet still hits DB snapshots.

Optimized path:

```text
GET + If-None-Match
    -> authorization
    -> read cheap published metadata/version
    -> compare validator
    -> if matched, return 304 without loading body
    -> if unmatched, fetch snapshot at that version
    -> return 200
```

### Conditions for Safe Metadata-First

**A race condition:**

```text
T0 Read metadata: rev42
T1 DB writer COMMITs rev43
T2 Read body: rev43
T3 Response 200 body rev43 yet ETag "rev42"
```

Next time the client sends `If-None-Match: "rev42"`, if the server reads stale rev42 metadata it can make a wrong decision. To avoid this:

- Read metadata and body inside the **same snapshot transaction** where needed.
- Use **version-addressed immutable bodies**, e.g., `loadAtRevision(key, 42)`.
- If body revision differs from metadata, **recompute ETag from the actual body** or perform bounded retries.
- Use generation/source revisions covering all derived representations.
- Separate metadata-unavailable errors from concluding "not modified."

**You do not always need to read the body to validate if revision is trustworthy**, provided you prove the revision corresponds **exactly to the body this endpoint serves**.

## 20. HTTP Cache Combined with Caffeine/Redis: Three Tiers, Different Goals

A common architecture:

```mermaid
flowchart LR
    B[Browser HTTP cache] --> CDN[CDN / reverse proxy]
    CDN --> API[Spring API]
    API --> L1[Caffeine L1]
    L1 --> L2[Redis L2]
    L2 --> DB[(PostgreSQL)]
```

Each tier has **a different kind of hit**:

| Tier | What does a hit mean? | What can it avoid? |
| --- | --- | --- |
| Browser | Uses stored HTTP response while fresh | Avoids network request to origin/edge |
| CDN/reverse proxy | Serves matching representation for clients | Avoids request to Spring origin |
| HTTP 304 | Reconfirms stored copy is still valid | Avoids sending a **new body**, not necessarily origin lookups |
| Caffeine L1 | Value exists in JVM cache | Avoids Redis/DB lookups depending on design |
| Redis L2 | Value exists in remote shared cache | Avoids DB lookups when value is fresh enough |
| PostgreSQL | Authoritative source | Defines true committed state |

**`ETag` does not create a Redis entry**, and `@Cacheable` does not make browsers use ETags. They are **two separate cache protocols**:

- Browser/CDN follow **HTTP headers**.
- Application follows **Caffeine/Redis APIs and keys/values/TTLs**.

### An Optimized Path

```text
Request reaches Spring with If-None-Match
  -> authorize + select representation
  -> read valid metadata/revision from Caffeine or Redis
  -> if validator matches: 304
  -> otherwise: read cached body or DB, return 200
```

Use metadata caches to decide `304` only if **metadata freshness** meets the contract. An un-invalidated version cache can make ETags mask DB changes.

## 21. Never Reset Source Age When Copying Across Tiers

Suppose:

```text
T=0   DB confirms product rev42; Redis L2 stores
      validatedAt=T0, hardExpiresAt=T60

T=55  Spring API reads L2, promotes to Caffeine L1
      expireAfterWrite=30s

T=60  Data no longer meets source hard freshness
T=70  L1 still physically holds the entry
```

If the controller computes ETag `"rev42"` from L1 without checking `hardExpiresAt`, it can return `304` to clients until T=85 even though source policy only permitted T=60.

An envelope supporting multiple tiers:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "variant": {
    "locale": "vi",
    "view": "productCard-v3"
  },
  "payload": {
    "id": "p-42",
    "name": "Balo"
  }
}
```

When copying L2→L1, **never overwrite `validatedAt` with copy time**. For hard deadlines, check the logical deadline on serve or cap L1 physical TTL to remaining time (accounting for clock skew across JVMs).

**Returning `304` does not mean source data validity can be extended indefinitely.** HTTP `max-age` can be refreshed on successful revalidation, yet revalidation must rest on a **policy-trusted current representation**.

## 22. Post-Commit Invalidation and ETags of Updated Data

A writer updates a product:

```mermaid
sequenceDiagram
    participant C as Client holding ETag rev42
    participant API as Spring API
    participant DB as PostgreSQL
    participant W as Writer
    participant R as Redis/Caffeine
    W->>DB: UPDATE product rev43; COMMIT
    W->>R: Invalidation event or raise version floor
    C->>API: GET If-None-Match "rev42"
    API->>R: Read known version
    R-->>API: rev43
    API->>DB: Load body rev43 if needed
    DB-->>API: Product rev43
    API-->>C: 200 + body + ETag "rev43"
```

This is the **ideal flow**. In reality, you also face:

- Delayed or missed Redis invalidations.
- Caffeine L1 on other JVMs still holding rev42.
- Stale readers that read rev42 pre-commit and write to cache post-event.
- DB read replicas still at rev42 when primary is at rev43.
- Product list/search pages depending on multiple rows with separate versions.
- CDNs holding fresh responses and not calling Spring yet.

### Three Freshness Layers to Consider

1. **Source/DB:** committed revision and primary/replica reading.
2. **Application Caffeine/Redis:** invalidation, version guards, hard deadlines.
3. **HTTP browser/CDN:** `Cache-Control`, `Vary`, ETag/conditional revalidation.

One fresh tier does not automatically make the other two fresh.

### Measurable Goal

Define:

\[
\text{commit-to-visible}
= t_{\text{client sees new representation}}
- t_{\text{DB commit}}
\]

Specify when the test request is sent, cache policy, and test client. If the freshness SLO is 10 seconds yet browsers have `max-age=60` without purge, even the strongest ETag cannot meet it.

## 23. Stale Fill: An Old Loader Resurrects an Old ETag

A cache-aside race:

```text
T0 Loader A reads product rev42 from DB
T1 Writer COMMITs rev43
T2 Consumer DELs Redis entry rev42
T3 Loader A finishes and PUTs rev42 into Redis
T4 Client sends If-None-Match "rev42"
T5 API reads Redis rev42 and returns 304
```

The bug is not ETag syntax, but **value rev42 being written back into cache after the newer version committed**.

### Proper Safeguards

- **Version-aware put**: write only if candidate revision is no lower than the known floor.
- **Version floor/generation** remaining active even after the value key is DEL'd.
- **After-commit invalidation** with appropriate durability/retries.
- **TTLs/hard deadlines** limiting bounded staleness where business tolerates it.
- **Read-your-writes tokens** when an actor who just wrote must see at least rev43.
- **Bypass cache** when transactional decisions require the authoritative source.

Running `GET revision` then `SET payload` as two separate Redis commands is **not atomic**. Lua/CAS on same-slot keys in Redis Cluster helps, yet still does not replace DB transactions or guarantee Redis state durability across all failovers.

**ETag only reflects the version origin chose**; ensuring origin picks the right version is a data architecture responsibility.

## 24. Access Control: 304 Must Also Pass Through Authorization

A critical vulnerability:

```text
User A can view product:42 -> receives ETag "r42"
User A's permission is revoked
User A sends GET If-None-Match "r42"
Server checks ETag first and returns 304 before checking permission
Client continues using sensitive cached body
```

**Never use ETag to skip authorization checks.** Evaluate authentication/authorization at a boundary that always runs, **before deciding `304`**.

### Shared vs. Private Cache?

| Data | Policy to consider |
| --- | --- |
| Public docs, identical across users | `public` with suitable TTL |
| Shared product view only for tenant A | `private` or verified CDN cache partitioning/authorization design |
| Carts, personal profiles | Typically `private` or `no-store` per security requirements |
| Tokens, secrets, highly sensitive responses | Typically `no-store`; ETag does not replace security |
| Responses with `Set-Cookie` or auth scope | Never blindly mark `public` without analyzing shared-cache rules |

**`private` does not erase bodies already stored in a user's browser upon revocation.** It prohibits shared caching per the directive, yet still requires freshness/revalidation and appropriate sensitive-data policies. For data that must never persist post-logout/revocation, consider `no-store` and client-side cleanup.

### Multi-Tenancy and Roles

An ETag like `"r42"` might collide across tenants; matching **tag strings** alone leaks nothing if representation selection, authorization, and cache partitioning are sound. However, **never use tenant A's tag to confirm tenant B's representation**. If data depends on tenant/actor/role, validators and cache key/variant logic must be scoped accurately.

Never put raw JWTs, emails, phone numbers, or secret permissions inside an ETag; the `ETag` header can appear in logs, browser storage, and middleboxes.

## 25. ETags Can Become Tracking Identifiers

A server can inadvertently emit persistent user/browser-unique ETags and receive them back via `If-None-Match` on later visits, creating a **user-tracking mechanism** via cache validators if abused.

Protective design:

- Never turn ETags into indefinitely persistent user identifiers.
- For personalized content, evaluate `private`/`no-store` and retention.
- Never embed secrets or PII into tags.
- If a validator must be scoped to a representation, compute it from **scoped versions/values**, not tracking IDs.
- Limit logging of personal ETags unless needed.
- Comply with system privacy/security policies.

ETags exist to **test representation equivalence**, not to act as session tokens or authentication identifiers.

## 26. CDN/Reverse Proxy: Where 304 Can Occur

A CDN can:

1. Receive a request from the browser.
2. Return the body immediately while its edge copy is fresh.
3. Once stale, send `If-None-Match` from edge to origin.
4. Receive `304` from origin and keep using the edge's cached body.
5. Return a response to the browser, potentially as a `200` reconstructed from the cached body.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN Edge
    participant O as Spring Origin
    B->>E: GET /products/p-42
    E->>E: Stored response stale
    E->>O: GET If-None-Match "r42"
    O-->>E: 304 + cache headers
    E->>E: Refresh metadata, retain stored body
    E-->>B: Response with body from edge cache
```

Ensure proper configuration of:

- `Cache-Control` policies for shared caches.
- `Vary` for language/encoding/representations.
- Authorization/cookie/tenant scopes.
- Separation of public and private data.
- Purges/invalidation when freshness SLOs are tighter than TTL.
- Ensuring the edge does not improperly alter `Content-Encoding`/ETag.
- Monitoring hit/miss/revalidation at both **edge and origin**.

**Browsers not seeing raw `304`s does not mean ETag isn't working**: revalidation may occur between CDN and origin. Conversely, high `304` counts at origin do not prove user p99 improved if the edge still waits on origin often.

## 27. Conditional HEAD: Same Validators, No Body

`HEAD` returns GET metadata without a response body. Clients/proxies can use it to check metadata/validators without downloading the representation.

```http
HEAD /api/products/p-42 HTTP/1.1
If-None-Match: "product-v3-vi-r42"
```

If matched, origin can return `304` per GET/HEAD rules; if unmatched, the appropriate `HEAD` response still **carries no body**.

**Spring implementation note:** whether supporting `HEAD` automatically from GET mappings or writing custom handlers, test headers/statuses and avoid unnecessary heavy work. Never assume `HEAD` is free: the app may still query the DB or render metadata. Checking metadata is not equivalent to downloading bodies or guaranteeing source correctness.

## 28. What If the Client Has an ETag Without a Stored Body?

Scenario:

```text
Client saved ETag "r42"
Yet body cache was evicted, lost, or unreadable
Client sends If-None-Match: "r42"
Server returns 304
Client has no ProductCard to display
```

**Clients must hold a reusable representation body** when using validators for revalidation. If the body is missing:

- Issue a `GET` **without `If-None-Match`** to fetch a fresh representation.
- Or rely on the browser/framework HTTP cache so body+validator are managed as one unit.
- Never feed `304` into business logic and return `null`/empty JSON as if the product did not exist.

Especially in custom network caches, **never store ETags and bodies in two unsynchronized stores without a recovery path**.

### Can Conditional Requests Mutate DB State?

GET/HEAD must follow HTTP safe semantics; conditional requests must never trigger mandatory business side effects (beyond permitted observability like logs/metrics). If a GET API updates inventory or deducts quota, caching/revalidation can skip or shift those side effects. Fix the HTTP method and API contract before optimizing ETags.

## 29. `304` and Negative Caching of `404`

ETag/304 primarily serves to reuse a prior representation. A **`404 Not Found`** can be cached under certain HTTP conditions, yet that is **negative caching** with its own freshness/invalidation lifecycle.

Do not equate:

```text
Redis MISS -> no cache entry
HTTP 304   -> client already has valid representation
HTTP 404   -> resource absent/hidden per policy
HTTP 204   -> successful request, no response content
JSON []    -> successful list query returning empty
DB timeout -> source unavailable
```

If a previously missing resource is created, a cached `404` can hide it until freshness expires. Use short negative TTLs, plus purges/invalidation when earlier visibility is required.

An ETag on a cached `404` does not prove the resource is still absent unless origin checks current state. Even with `If-None-Match`, evaluate status preconditions per resource and response semantics rather than returning `304` simply because a negative-cache marker string matches.

## 30. HTTP Cache Headers for Frequently Changing Resources

Public API policy example:

```http
Cache-Control: public, max-age=20
ETag: "catalog-v3-r42"
Vary: Accept-Language, Accept-Encoding
```

Account-scoped response policy:

```http
Cache-Control: private, no-cache
ETag: "account-view-v5-r42"
Vary: Accept-Language
```

Highly sensitive response policy:

```http
Cache-Control: no-store
```

These examples are purely illustrative. In practice, evaluate:

- Data classification and auth scope.
- Which responses browsers/shared caches actually store.
- Maximum acceptable staleness.
- Whether CDN purges are needed after writer commits.
- Whether origin can handle revalidation QPS.
- Disconnect/stale error handling.
- Whether business permits `stale-while-revalidate`.

**Never put `public, max-age=3600` on responses carrying personal info** just to raise CDN hit rates.

## 31. `304` Saves Bandwidth Yet Does Not Automatically Cut Database Load

Assume an endpoint's average JSON body is **40 KiB**, and a `304` status+headers response is roughly **0.5 KiB** for illustration.

Across 1,000 ETag-matching revalidations:

\[
B_{200}=1,000\times40=40,000\text{ KiB}
\]

\[
B_{304}\approx1,000\times0.5=500\text{ KiB}
\]

\[
\Delta B\approx39,500\text{ KiB}\approx38.57\text{ MiB}
\]

This is a **simplified network payload + headers estimate**, omitting TLS/TCP/HTTP2/3 framing, gzip, CDN, and real cache headers. Under heavy compression, actual wire savings may be smaller.

Yet if each revalidation still runs one DB query:

```text
1,000 conditional GETs
1,000 304 responses
1,000 DB metadata queries
```

Bandwidth drops sharply, yet **DB QPS has not dropped**. Reducing DB load may require:

- Version metadata updated via invalidation/CDC and cached within freshness bounds.
- Caffeine/Redis holding snapshots/revisions for conditional checks.
- Origin/edge response freshness avoiding requests altogether.
- Coalescing concurrent revalidations for the same key.
- Precomputed/published read models.
- Proper query indices when authoritative version checks are mandatory.

**A dashboard with a high 304 rate does not prove source load was reduced.**

## 32. Using ETags to Save Origin CPU

Three performance optimization levels:

| Level | Approach | Benefit / trade-off |
| --- | --- | --- |
| **A: hash after render** | Build full body then hash; return 304 if matched | Saves network, origin still renders |
| **B: metadata-first snapshot** | Read reliable revision; return 304 early before render | Saves serialization, may still run metadata query |
| **C: cached authoritative-enough version** | Read version from policy-maintained Caffeine/Redis | Cuts DB reads, raises invalidation/consistency demands |

Level C is not automatically "best": if the version cache goes stale, it causes false 304s. Choose by **freshness SLO**, not raw speed benchmarks alone.

### An ETag Can Also Be CPU-Expensive

Hashing a 15 MiB payload on every request (even when returning `304`) spikes CPU/memory/GC. Precompute validators during snapshot materialization, store them alongside bodies in Redis, or derive them from verified read-model revisions.

**Never hash bodies twice** (once in controller, once in filter) unnecessarily. Check whether CDNs/reverse proxies regenerate ETags after compression.

## 33. Concurrent Revalidation and Cache Stampede

A hot key sees 5,000 requests go stale at refresh time:

```text
Client/CDN A -> If-None-Match "r42"
Client/CDN B -> If-None-Match "r42"
Client/CDN C -> If-None-Match "r42"
...
Origin must verify current version
```

**`304` does not coalesce thousands of version checks automatically.** If each conditional GET runs the same DB query, origin still suffers a stampede despite small response bodies.

Mitigations:

- **Caffeine `Cache.get(key, loader)` / `LoadingCache`** coalesces version lookups per JVM.
- **Redis L2** shares versions or snapshots across JVMs.
- **Distributed single-flight** when source queries are expensive and multiple JVMs miss together.
- **Soft refresh / TTL jitter** to avoid synchronized expiry across keys.
- **Origin request coalescing** at CDN/proxy if supported and contract-safe.
- **Bulkheads/rate limits** protecting DB/metadata sources.
- **Bounded retries** when loaders/Redis fail.

Across 20 JVMs, even with perfect per-JVM same-key coalescing, a miss wave can still trigger **~20 source loads**, not necessarily 1. `ETag` and `If-None-Match` are not a distributed lock.

### Do Not Extend Stale Indefinitely on Refresh Failure

If business enforces a hard freshness deadline and metadata sources cannot be verified past the deadline, **never return `304`** merely because local cache still holds an old ETag. Use documented degraded/error responses or explicitly time-bounded stale policies.

## 34. HTTP `Vary` and Cache Variant Explosion

If responses vary across three dimensions:

```text
Locale: 3 languages
Content-Encoding: 2 encodings
Product view: 4 representation levels
```

Theoretical variants per resource can reach:

\[
3\times2\times4=24
\]

Across 10,000 products, that is up to **240,000 stored variants** if all are cached. This is a **combinatorial upper bound**; CDNs do not necessarily store every combination.

### Impact on Key/ETag Design

- HTTP shared caches separate variants via `Vary` and related conditions.
- Application Caffeine/Redis keys must include **dimensions affecting the payload**.
- ETags must match the selected representation.
- Avoid arbitrary `Vary: User-Agent` that explodes cardinality.
- Avoid varying on unnormalized cookies when public/private partitioning is cleaner.
- Admit only genuinely reused variants (cache admission).
- Measure hit rates per locale/variant, not just overall averages.

**If ETag is right yet Redis keys lack scope, origin returns wrong content.** If keys are right yet `Vary` is missing, CDNs/browsers mix responses across requests.

## 35. Spring WebFlux and Reactive: Check Before Returning 304

In WebFlux, methods may return `Mono<ResponseEntity<ProductDto>>` or other reactive types. HTTP rules match MVC:

1. **Authorization**.
2. Select representation/variant.
3. Fetch current eligible metadata/revision.
4. Evaluate `If-None-Match` via the framework's HTTP API.
5. Match → `304` without body.
6. Mismatch → load/build body, return `200`.

### Reactive Flow Sketch

```java
// WebFlux design pseudocode, not a complete controller.
Mono<ResponseEntity<ProductDto>> read(
    UUID productId, Locale locale, ServerWebExchange exchange) {

    return authorization.assertCanRead(productId)
        .then(revisionService.current(productId, locale))
        .flatMap(rev -> {
            String tag = etagFor(rev, locale);

            // Use official framework conditional request API.
            if (exchange.checkNotModified(tag)) {
                return Mono.just(
                    ResponseEntity.status(304)
                        .eTag(tag)
                        .varyBy("Accept-Language")
                        .build());
            }

            return productService.readAtRevision(productId, rev)
                .map(body -> ResponseEntity.ok()
                    .eTag(etagFor(body.revision(), locale))
                    .varyBy("Accept-Language")
                    .body(toDto(body, locale)));
        });
}
```

This is **directional pseudocode**, not compile-ready: align `Mono<Void>` authorization types, `ServerWebExchange` version, `ProductDto`, 404 handling, `Cache-Control`, and real snapshot revision definitions. Call `exchange.checkNotModified(...)` **before the response is committed**, per framework contract.

### Reactor Context Warning

Tenant/actor info in Reactor Context may not be ready at Java method invocation time. If `@Cacheable` keys only on `productId` while authorization sits inside the returned `Mono`, a cache hit can skip creating the authorization check publisher. Separate an authorization facade **executing on every subscription** from cached readers, and include full scope in keys.

**WebFlux does not turn blocking SQL into non-blocking I/O.** If checking revisions via JDBC, use an appropriate executor, timeouts, and bulkheads; never block the event loop.

## 36. Manual Testing with `curl`

A test script observing raw responses:

### Step 1 — Unconditional GET

```bash
curl -i \
  -H 'Accept-Language: vi' \
  'https://api.example.test/api/products/p-42'
```

Verify response includes:

```http
HTTP/1.1 200 OK
ETag: "product-v3-vi-r42"
Cache-Control: private, max-age=30
Vary: Accept-Language
```

### Step 2 — Send Matching ETag

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "product-v3-vi-r42"' \
  'https://api.example.test/api/products/p-42'
```

If current copy matches and request is authorized, expect:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v3-vi-r42"
Vary: Accept-Language
```

**Do not expect a JSON body in `304`.** `curl` is not a browser cache retaining bodies; save the body from step 1 separately if reusing it.

### Step 3 — Send Old ETag

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "product-v3-vi-r41"' \
  'https://api.example.test/api/products/p-42'
```

If current representation is r42, expect `200 OK` with body and ETag r42.

### Step 4 — Test Weak Validator

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: W/"product-v3-vi-r42"' \
  'https://api.example.test/api/products/p-42'
```

On GET, weak comparison permits matching tags. Absent failed auth checks and assuming r42 is still current, the server can return `304`.

**`api.example.test` is hypothetical**, not a live service. When a CDN is present, test **origin directly** via an authorized path to distinguish edge-generated `304`s from Spring-generated `304`s.

## 37. Integration Testing in Spring MVC

Verify HTTP status/body/headers using `MockMvc`.

Sample:

```java
@Test
void returns304WhenEtagMatchesCurrentRepresentation() throws Exception {
    UUID id = UUID.randomUUID();

    // Test fixture sets up snapshot rev42 for locale vi.
    stubProductSnapshot(id, "vi", 42L, "Balo");

    mockMvc.perform(get("/api/products/{id}", id)
            .header("Accept-Language", "vi"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "ETag", "\"product-v3-vi-r42\""))
        .andExpect(jsonPath("$.name").value("Balo"));

    mockMvc.perform(get("/api/products/{id}", id)
            .header("Accept-Language", "vi")
            .header("If-None-Match", "\"product-v3-vi-r42\""))
        .andExpect(status().isNotModified())
        .andExpect(header().string(
            "ETag", "\"product-v3-vi-r42\""))
        .andExpect(content().string(""));
}
```

This is an **illustrative test fixture**; Spring Test/JUnit static imports, `mockMvc`, and `stubProductSnapshot` must be supplied by the project. If the app uses JWT/CSRF or authorization, tests must populate a valid security context; never disable security and claim `304` cannot bypass permissions.

### Other Crucial Tests

- Wrong ETag → `200` + current body.
- Weak ETag matching current strong tag on GET → `304`.
- ETag list with one matching tag → `304`.
- `If-None-Match: *` on existing resource → handled per GET precondition.
- Two locales with differing representations → accurate tags/bodies/`Vary`.
- `404` resource → never return `304` just because client sent an old tag.
- Revoked user → return `401/403` or policy response, **never `304` from cached tag**.
- DB update rev43 → ETag changes and GET with rev42 returns `200`.
- Caffeine/Redis holding rev42 → handled per freshness policy, no SLO-violating false 304s.
- GET and HEAD emit proper metadata, **with no body on `304`**.

## 38. Protocol and Consistency Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| GET without `If-None-Match` | `200` + body + ETag if resource valid |
| GET with exact matching tag | `304` when current representation matches |
| GET weak tag `W/"r42"` vs. strong `"r42"` | `304` if permitted and same opaque tag |
| GET non-matching tag | `200` + current body |
| GET tag list `"r41", "r42"` | `304` possible if r42 is current |
| GET `If-None-Match: *`, resource exists | `304` per precondition |
| GET `If-None-Match: *`, resource missing | No fake `304`; handle missing resource |
| PUT `If-None-Match: *`, resource exists | `412` on failed precondition |
| PUT with mismatched strong `If-Match` | `412`, never overwrites newer version |
| GET with both ETag and `If-Modified-Since` | Prioritize `If-None-Match` when evaluating preconditions |
| `304` response | No message body; proper metadata |
| Client lost stored body yet kept ETag | Unconditional GET/recovery, no fake empty display |
| ETag hashed from body, gzip response | Strong validator reflects exact coded representation |
| `vi`/`en` locales | Cache variants and ETag/`Vary` never mixed |
| Schema v3→v4 | ETag/namespace updated for new representation |
| DB commits rev43, Redis metadata still rev42 | Never return false `304` past freshness SLO |
| Reader rev42 writes cache after rev43 invalidation | Version guard or bounded stale policy |
| Caffeine L1 copies L2 near hard deadline | Never extends source age unconditionally |
| 20 JVMs stale simultaneously on one hot key | Coalescing/bulkhead present; never assume 1 cluster-wide loader |
| CDN revalidates origin, browser sees `200` | Edge/origin metrics confirm behavior |
| Redis timeout during version check | No fake `304`/`404`; proper fallback or error |
| User permission revoked | Authorization still runs before `304` decision |
| Personalized response marked `public` | Test catches and blocks shared-cache leak |
| `no-cache` with ETag | Stored yet revalidated before reuse |
| `no-store` | Caches forbidden from storing response per policy |
| `must-revalidate` while entry still fresh | Does not hit origin every call merely due to this directive |
| Shallow ETag filter | `304` saves bandwidth yet source may still be queried |
| Same strong ETag reused for byte-different bodies | Test catches invalid validator lacking matching semantics |
| `304` omitting `Vary`/`Cache-Control` | Test fails to prevent corrupted metadata updates |
| Same URL, different permission/tenant | Never reuse validator/body across scopes |

Tests must traverse the **real HTTP stack** (Spring MVC/WebFlux, serializer, security, proxy/CDN if any) to observe post-filter headers. A unit test calling only `etagFor(revision)` does not prove end-to-end revalidation works.

## 39. Metrics: Measuring Both 304s and Source Work

Tracking only `http_304_total` can hide high DB load and freshness regressions.

| Metric/signal | Question |
| --- | --- |
| `http_responses_total{status="200/304/404/412"}` | What is the status distribution? |
| `http_conditional_requests_total` | How many requests carried `If-None-Match`? |
| `http_etag_match_total` | How many validators matched? |
| `http_response_bytes` by status/route | How much body bandwidth was saved? |
| `http_request_duration_seconds` p95/p99 | Do `304`s lower user latency? |
| `cdn_hit_ratio` and revalidation rate | Did the edge cut requests to origin? |
| `origin_etag_metadata_load_total` | Does every `304` query the DB? |
| `source_db_qps`, query latency/pool wait | Did DB load actually drop? |
| `caffeine_l1_hit`, `redis_l2_hit` | Are application caches effective? |
| `cache_invalidation_lag` | How fast do post-commit events reach caches? |
| `cache_revision_gap` / false-304 sampling | Are revalidations using overly stale metadata? |
| `commit_to_visible_lag` | How long after commit until users see new versions? |
| Bounded `etag_variant_cardinality` | How many variants do locale/encoding/schema create? |
| JVM heap/GC, Redis memory/eviction | What is the cache/value/validator memory cost? |

Never use **raw ETags, product IDs, user IDs, or tenant IDs** as unbounded metric labels. Log request IDs under access control and use sampled tracing for hot keys while protecting privacy.

### Revalidation Success Rate

An illustrative ratio:

\[
R_{304}=
\frac{N_{304}}
{N_{\text{eligible conditional GET/HEAD}}}
\]

The denominator must be cleanly defined: only authorized GET/HEAD requests with valid preconditions, excluding 401/403/404/5xx. When `R_{304}` rises, check whether **source QPS and latency** actually fell or merely shifted from body transfer to metadata lookups.

### Bandwidth Saved

Compare actual body bytes sent against a reasonable 200 payload baseline, yet never count every `304` as **saving the full uncompressed body size** if CDN/browser compression and dynamic variants apply. Measure actual wire bytes per hop for accuracy.

## 40. Common Incidents and How to Investigate

### 40.1. Never Seeing Any 304

Check:

1. Does the 200 response include an `ETag`?
2. Do browsers/CDNs store both the body and ETag?
3. Does `Cache-Control: no-store` block storage?
4. Is the cache still fresh and thus **not sending requests to origin**?
5. Is the client sending `If-None-Match`?
6. Does the ETag change every call due to random timestamps or unstable JSON field order?
7. Do locale/encoding/`Vary` headers select a different representation?
8. Does middleware/proxy strip or rewrite `ETag`?
9. Did authorization/redirects intercept before conditional evaluation?
10. Are you inspecting a browser-synthesized response rather than raw origin?

**Seeing zero 304s does not mean HTTP caching is broken.** If caches always hit while fresh, origin may receive no requests at all.

### 40.2. Seeing 304s Yet PostgreSQL Remains Overloaded

The controller may be loading the full body before hashing, or a shallow filter is rendering the entire response. Measure **metadata lookup queries and loader invocations**. Consider version-first checks, properly invalidated Caffeine/Redis metadata caches, fresh CDN caching, coalescing, and faster read models.

### 40.3. Seeing 304 for Already-Changed Data

This is a top-priority correctness incident:

- Check whether ETag generation covers all fields/variants.
- Check Redis/Caffeine invalidation.
- Check DB replica lag.
- Check schema/version updates.
- Check races where old loaders finish post-commit.
- Check proxy ETag rewrites or missing compression differentiation.
- Check which stored body clients/CDNs currently hold.
- Shorten or disable caching on affected sensitive endpoints until fixed.

### 40.4. 304 Treated as an Empty Body

Custom client code might write:

```javascript
const response = await fetch(url, {headers});
const data = await response.json(); // Unsafe if raw response is 304.
```

`304` has no body. Browser `fetch` may use the HTTP cache transparently to present a synthesized response in some setups, yet never rely on that as a contract across **every HTTP client**. When managing `If-None-Match` manually, explicitly fall back to your **stored body** on `304`.

### 40.5. ETag Contains a New Timestamp on Every Request

If the ETag changes even when data does not, clients cannot reuse stored copies. Separate **request timestamps** from **data revisions** and stabilize serializers/variants. Never add random UUIDs to "bust cache" when your goal is HTTP revalidation.

## 41. Runbook When Enabling ETag on a New Endpoint

### Before Writing Code

- Confirm the endpoint is safe GET/HEAD with a cacheable representation.
- Classify public/private/sensitive and tenant/role scope.
- Define freshness SLOs and suitable HTTP cache lifetimes.
- Identify authoritative sources, primary/replicas, and revision models.
- Enumerate all variants: locale, media type, encoding, view schema.
- Choose strong/weak validators with accurate semantics.
- Determine where cached bodies/ETags are stored and updated.

### During Implementation

- Run auth before comparing validators.
- Use framework APIs for preconditions and responses.
- Emit ETag consistently on `200` and `304`.
- Emit `Cache-Control`/`Vary`/`Date` and related headers per protocol.
- Never attach a message body to `304`.
- Preserve `hardExpiresAt` across L1/L2.
- Enforce invalidation/version guards when read models change.
- Never let JSON serializer changes break strong ETags without changing the validator.

### During Testing

- `curl -i` for `200`, `304`, stale ETag, and weak tag.
- Test locale/encoding, revoked auth, 404, tag lists, wildcard `*`.
- Test source commits while metadata cache is stale.
- Test concurrent revalidation and Redis/Caffeine cache misses.
- Test CDN/proxy behavior and performance.
- Confirm `304` carries no body.
- Measure saved bytes, DB QPS, p95/p99, and event lag.

### During Rollout

- Enable per canary/endpoint.
- Record baseline body bytes, conditional request rate, and DB QPS.
- Monitor false-304 sampling and commit-to-visible lag.
- Keep a kill switch to disable conditional optimization or switch sensitive endpoints to `no-store` on bugs.
- Avoid purging all CDN/Caffeine/Redis caches simultaneously and triggering an unnecessary cold miss storm.

## 42. Exercise: Designing Conditional GET for a Multi-Tenant Catalog

An e-commerce platform has:

```text
20 Spring Boot API instances
Caffeine L1: local, TTL 10s
Redis L2: shared, TTL 60s
PostgreSQL: authoritative source

Endpoint:
  GET /api/products/p-42
  ProductCard JSON body: 40 KiB average
  2 locales: vi, en
  Both identity and gzip encodings

Traffic:
  Hot product: 5,000 GET/s
  70% of requests hold stored body and ETag for revalidation
  25% of revalidations reaching origin yield 304

Business rules:
  ProductCard allows staleness within published SLO
  Checkout price must be verified at source
  Tenant A and B may share the same product ID
  User permissions can be revoked at any time

Timeline:
  T=0 Redis holds product rev42
  T=10 Writer COMMITs rev43
  T=11 Invalidation event reaches Redis
  T=12 An old loader attempts to write rev42 after invalidation
  T=15 Browser sends If-None-Match: "rev42"
```

### Questions

1. Must the ETag necessarily be a SHA-256 hash of the body?
2. If product revision increments yet JSON does not change, does returning 200 with a new ETag break correctness?
3. If JSON changes yet ETag does not and the server returns 304, what is the consequence?
4. Does `If-None-Match: W/"r42"` match current `ETag: "r42"` on GET?
5. When does the server return `304`, `200`, `404`, and `412`?
6. How does `If-None-Match: *` differ in purpose from `If-Match: "r42"`?
7. Which `Vary` headers are needed for locale and encoding? What must strong ETags watch out for?
8. Does `max-age=60` tell browsers about a DB commit rev43 at T=10?
9. If a user's permission is revoked before T=15, may `304` be returned before authorization?
10. When application caches still hold rev42 while DB has rev43, should `304` be returned immediately? Which contract governs this?
11. If an old loader writes rev42 at T=12 after invalidation, which mechanism prevents it?
12. If `304` saves 40 KiB bodies yet origin still queries the DB, what was achieved and what was not?
13. Does `ShallowEtagHeaderFilter` avoid PostgreSQL queries automatically?
14. If 20 JVMs revalidate a hot key simultaneously, does ETag collapse that into one DB metadata query automatically?
15. If a browser lost its body yet still holds an ETag, what must it do upon receiving `304`?
16. If origin returns `304` to the CDN, will browsers necessarily see a raw `304`?
17. If responses contain tenant-specific pricing, can `Cache-Control: public` be used by default?
18. If L1 copies an entry from L2 at T=55 with hard deadline T=60, may it serve until T=65 merely due to L1's 10s TTL?
19. Which metrics prove both byte savings and DB QPS reduction without rising stale reads?
20. When should you pick a weak ETag, and why must weak tags never be used for `If-Match`?

### Quantitative and Design Hints

With **5,000 GET/s** and 70% carrying validators to revalidate:

\[
Q_{\text{conditional}}\approx5,000\times0.70
=3,500\text{ requests/s}
\]

Assuming **only 25% of conditional GETs actually reaching origin** yield `304` (temporarily ignoring browser/CDN fresh hits, blocked requests, or requests never reaching origin), an illustrative figure is:

\[
Q_{304}\approx3,500\times0.25
=875\text{ responses/s}
\]

If each `304` saves roughly a **40 KiB body**, body bytes saved under these assumptions:

\[
875\times40=35,000\text{ KiB/s}
\]

\[
35,000/1,024\approx34.18\text{ MiB/s}
\]

This is strictly an **estimation exercise**; if many conditional GETs never reach origin or bodies are gzipped, use traffic/byte sizes at the right hop and actual denominators. Crucially, 875 `304` responses **do not prove 875 DB queries were avoided**.

**Correctness design:** controller must authorize before `304`, select representations by tenant/locale/encoding, compute tags from meaningful revisions, ensure rev43 invalidation, and block late stale fills of rev42. For checkout pricing, never rely on HTTP `304` or product caches for final transactional decisions.

### Acceptance Checklist

- [ ] Understands ETag is an opaque validator, not necessarily a hash.
- [ ] Distinguishes strong `"tag"` from weak `W/"tag"`.
- [ ] Knows `If-None-Match` uses weak comparison for GET/HEAD.
- [ ] Understands tag lists and `*` wildcard.
- [ ] Does not confuse `If-None-Match` with `If-Match` for update concurrency.
- [ ] Returns `304` without a body and with proper metadata.
- [ ] Client/cache retains stored body for reuse on `304`.
- [ ] `Cache-Control` freshness and ETag revalidation are designed separately.
- [ ] Does not confuse `no-cache` with `no-store`.
- [ ] Does not let `If-Modified-Since` override `If-None-Match` precedence.
- [ ] `Vary`/representation variants and ETags are generated accurately.
- [ ] Never reuses identical strong ETags across byte-different coded representations.
- [ ] Spring controllers use proper conditional request APIs instead of raw string equality.
- [ ] Authorization/tenant scoping runs before `304`.
- [ ] Redis/Caffeine version metadata stays fresh enough for the SLO.
- [ ] Post-commit invalidation, plus stale-fill/version guards where needed.
- [ ] Never resets hard freshness when promoting L2→L1.
- [ ] Tests cover GET, HEAD, 200, 304, 404, 412, wildcard, weak, and locales.
- [ ] Tests CDN/origin separately and inspects raw HTTP headers.
- [ ] Measures saved body bytes **and** source DB QPS.
- [ ] Verifies false-304, commit-to-visible, and security.

## Conclusion

**ETag and `If-None-Match` allow HTTP caches to revalidate a representation already stored by a client.** For GET/HEAD, the server compares validators under appropriate rules; **on match, it can return `304 Not Modified` without a body**, and on mismatch it returns **`200 OK` with the new representation** when the resource can be validly served. Strong/weak ETags, tag lists/wildcards, `Vary`, `Cache-Control`, and precondition precedence must be implemented accurately to prevent **false 304s** that leave users looking at old data.

**HTTP revalidation does not replace application caches and does not automatically cut PostgreSQL load**. Browsers/CDNs save network trips or body downloads; Caffeine/Redis save source load; and origin may declare "not modified" only when metadata/versions truly satisfy the **freshness and consistency contract**. With Spring, use framework conditional request support, authorize before `304`, guard source revisions/invalidation, preserve hard deadlines across L1/L2, and measure **`304` rate, response bytes, DB QPS, p95/p99, and commit-to-visible** together. A strong DATA_CACHING system reduces transmission costs without sacrificing correctness, access control, or data freshness.
