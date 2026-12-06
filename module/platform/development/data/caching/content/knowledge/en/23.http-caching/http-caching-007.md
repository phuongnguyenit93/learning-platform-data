# Revalidating with Last-Modified and If-Modified-Since

> **Chapter:** HTTP Caching  
> **Module:** `DATA_CACHING`

## 1. Why Is a `304 Not Modified` Response Useful?

An e-commerce application has a public endpoint:

```http
GET /api/catalog/products/P42 HTTP/1.1
Host: shop.example
Accept-Language: vi
```

The server returns a product representation, such as JSON, along with when the content was last modified:

```http
HTTP/1.1 200 OK
Date: Mon, 15 Jun 2026 08:10:05 GMT
Content-Type: application/json
Cache-Control: public, max-age=30
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Vary: Accept-Language

{"id":"P42","name":"Bàn học","version":8}
```

A browser or intermediate cache can retain **both body and metadata** for the permitted lifetime. Once the copy is stale and requires revalidation, the client sends a conditional request:

```http
GET /api/catalog/products/P42 HTTP/1.1
Host: shop.example
Accept-Language: vi
If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT
```

If the selected representation **has not changed since the queried timestamp**, the server can return:

```http
HTTP/1.1 304 Not Modified
Date: Mon, 15 Jun 2026 08:11:00 GMT
Cache-Control: public, max-age=30
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Vary: Accept-Language

```

**`304` has no response body.** The client/cache keeps the previously stored JSON, updates metadata/freshness per HTTP caching rules, and reuses the valid copy. If the product changed, the server returns **`200 OK` with the new representation** and updated `Last-Modified`.

The primary benefit is **reducing bytes sent over the network and body-generation work**, not automatically eliminating all requests to origin. A revalidation still may need to check metadata on the server or DB.

In the **DATA_CACHING** module, we cover cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching, and Caffeine/Redis/Spring Cache. **HTTP conditional requests** sit at the client/CDN–server boundary: they can cooperate with JVM or Redis caches to cut latency and source load, yet must preserve **correctness, freshness, and authorized read scope**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of **`Last-Modified`**, **`If-Modified-Since`**, `200`, and `304`.
2. Describe the relationship between **freshness** (`Cache-Control`) and **revalidation** (conditional requests).
3. Apply modification-date comparisons using **seconds, UTC, and the selected representation**.
4. Know when a server must **ignore `If-Modified-Since`**, especially when `If-None-Match` is present.
5. Distinguish **`Last-Modified`** from `ETag` and recognize multiple updates within the same second.
6. Handle `Vary`, tenant/language-scoped content, and sensitive data.
7. Implement and test conditional GET in **Spring MVC**, avoiding unnecessary body construction.
8. Combine source metadata with **Caffeine/Redis** without falsely returning `304` for changed data.
9. Design metrics, test matrices, and multi-tier cache operations.

## 2. Two Roles: Response Validator and Client Request Condition

### 2.1. `Last-Modified` Is Response Metadata

`Last-Modified` states when the origin server believes the **selected representation** was most recently modified.

```http
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
```

Key points to remember:

- The value is an **HTTP-date**, typically formatted in IMF-fixdate using `GMT`.
- Expressed resolution is **one second**, not nanoseconds or milliseconds.
- It timestamps the **representation**, not necessarily when the primary database row was last written.
- Servers must obtain timestamps from an explainable/verifiable source; **never substitute `Instant.now()` on every HTTP response**.
- `Last-Modified` may be omitted if no reliable modification time can be determined.

### 2.2. `If-Modified-Since` Is a Request Condition

`If-Modified-Since` effectively says: *"I have a copy from this timestamp. Send the body again if the current representation changed after that time; otherwise, you may return 304."*

```http
If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT
```

In typical revalidation, clients send the `Last-Modified` value received earlier. This header **is not a command asking the server to modify data**, nor an expiry time, nor proof that the client still holds the exact body.

### 2.3. Comparison Table

| Component | Direction | Purpose |
| --- | --- | --- |
| `Last-Modified` | Server → client | Supplies last modification time as a validator |
| `If-Modified-Since` | Client → server | Requests body if representation is newer than known timestamp |
| `Cache-Control: max-age` | Server → cache | Defines how long the copy is considered fresh per policy |
| `ETag` | Server → client | Validator via opaque entity tag |
| `If-None-Match` | Client → server | Revalidation via ETag, **taking precedence over `If-Modified-Since` when both exist** |
| `Vary` | Server → cache | Identifies request fields affecting representation selection |
| `Date` | Server → client | Message origination timestamp helping caches compute age |

**Freshness and validity are two separate questions.** Allowing reuse of a copy for 30 seconds does not mean the underlying source is guaranteed unchanged for 30 seconds; it is a **policy-accepted stale window**. Once freshness expires, validators check **whether changes occurred** without re-downloading the body if unchanged.

## 3. Flow from `200` to `304`

```mermaid
sequenceDiagram
    participant U as Browser / client
    participant C as Browser cache / CDN
    participant S as Origin Spring API
    participant DB as Data source
    U->>C: GET /products/P42
    C->>S: GET /products/P42 (cache miss)
    S->>DB: Read representation + metadata v8
    DB-->>S: v8, lastModified=08:10:00
    S-->>C: 200 + body + Last-Modified + max-age
    C-->>U: Body v8
    Note over C: After max-age, copy becomes stale
    U->>C: GET /products/P42
    C->>S: GET + If-Modified-Since 08:10:00
    S->>DB: Check representation metadata
    DB-->>S: Still v8, modified=08:10:00
    S-->>C: 304, no body
    Note over C: Update metadata; reuse body v8
    C-->>U: Body v8 from cache (per cache semantics)
```

### 3.1. Three Outcome Paths

1. **Fresh cache hit:** cache serves the copy **without calling origin**, subject to request/cache directives.
2. **Stale, revalidation succeeds:** request reaches origin; origin returns **`304` with no body**; cache reuses stored representation.
3. **Stale, content changed:** origin returns **`200` and new body**; cache replaces stored copy and validator.

If **no valid stored body exists**, a client receiving `304` has nothing to render even though the server saved bytes. Hence the standard flow assumes client/cache retains the representation. An HTTP client manually sending `If-Modified-Since` without storing the body must explicitly handle `304`.

### 3.2. `304` Is Not "Empty Response Body Because Product Does Not Exist"

- `304 Not Modified`: validator confirms stored representation is reusable; **no body transmitted**.
- `200 OK` with JSON `[]`: body is genuinely an empty list.
- `204 No Content`: semantically no content for a successful request.
- `404 Not Found`: server did not find the target resource in the current context.
- `503 Service Unavailable`: source/service error, **not** not-modified.

Never funnel database errors, timeouts, or missing permissions into the `304` branch just to avoid building a response body.

## 4. Timestamp Comparison: When `200`, When `304`?

For a valid GET/HEAD request carrying only `If-Modified-Since`, the server compares **the current representation's last modification time** against the request's timestamp.

Simplified model:

```text
If lastModified <= ifModifiedSince:
    representation is no newer than client's timestamp -> 304
Else:
    representation changed after timestamp -> 200 + body (for GET)
```

This decision branch applies to **an existing representation authorized to be served**. It does not bypass authentication, content negotiation, other request preconditions, source errors, or other HTTP semantics.

### 4.1. Illustrative Timeline

Suppose `If-Modified-Since` = `Mon, 15 Jun 2026 08:10:00 GMT`:

| Current `Last-Modified` | Relative to client timestamp | Typical result |
| --- | --- | --- |
| 08:09:59 GMT | Before | `304` |
| 08:10:00 GMT | Equal | `304` |
| 08:10:01 GMT | After | `200` + new body |
| Unreliable/unknown | No valid comparison basis | Never blindly return `304`; emit full response or different validator |

**Never compare Java `LocalDateTime` values from two timezones assuming they represent the same instant.** Store `Instant` or a UTC-normalized time source, converting to HTTP-date at the protocol boundary.

### 4.2. One-Second Granularity Example

```text
t0 = 08:10:00.120: P42 v7 saved
t1 = 08:10:00.820: P42 updated to v8

Last-Modified expressed as HTTP-date:
  v7 -> 08:10:00 GMT
  v8 -> 08:10:00 GMT
```

If a client holds v7 and sends `If-Modified-Since: 08:10:00 GMT`, a second-level comparison treats v8 as "no newer" and returns `304`—**factually wrong for the data**.

**This is the core limitation of timestamp validators:** HTTP-date has **one-second** precision. If the same representation can change multiple times within one second, `Last-Modified` cannot detect all updates; use an appropriate `ETag`/version or force `200` when unchanged state cannot be guaranteed.

### 4.3. Never Use Response Generation Time as Modification Time

Wrong:

```java
return ResponseEntity.ok()
    .lastModified(Instant.now())
    .body(view);
```

Every request produces a new validator even when content never changed, preventing `304` responses and making caches unpredictable. `Last-Modified` must reflect **when the representation changed**, not **when the request was handled**.

## 5. Representations Differ from Database Rows

Suppose a JSON response combines:

```text
product: name / description
price: list price
category: category label
locale: Vietnamese/English translation
promotion: active campaign
```

If the endpoint returns all of this data, using `product.updatedAt` alone as `Last-Modified` can be wrong:

- Price changes while `product.updatedAt` stays unchanged.
- Category is renamed, altering the JSON.
- Vietnamese translation updates while the timestamp tracks only the English row.
- A scheduled promotion activates/expires at midnight without touching product `updatedAt`.
- Caller permissions/context change the returned representation.

### 5.1. Pick Timestamps Based on the Selected Representation

One modeling approach:

```text
lastModified(view) = max(
    product.changedAt,
    price.changedAt,
    category.changedAt,
    localeTranslation.changedAt,
    policyChangedAt
)
```

**Use the max formula only if all components have accurate timestamps updated on change, synchronized clocks, and a complete dependency set.** For time-driven logic like a discount activating at 00:00 without a row write, source timestamps fail to capture **when the representation transitioned**. Model explicit dependency/version/validity intervals or use ETags instead.

### 5.2. Never Mix Different Versions in One Response

A race:

```text
t1: read lastModified metadata for v7
t2: writer commits v8
t3: read body v8
t4: return body v8 with Last-Modified from v7
```

Caches may store a validator **mismatching the body**. Use snapshot transactions, `sourceVersion` checks before publishing, or read both metadata and body from the same immutable version. If separating metadata reads to skip loading bodies on `304`, resolve races between the two reads; speed optimizations must never corrupt validators.

### 5.3. Uncertain → Never Blindly Return `304`

If the metadata/version store fails or cannot prove the representation is unchanged, **never return `304` from a stale Caffeine L1 timestamp** for data requiring strong freshness. Returning a full response from the authoritative source—or a controlled error—is safer depending on the contract.

## 6. Freshness with `Cache-Control` Differs from Revalidation

These two headers often appear together:

```http
Cache-Control: public, max-age=30
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
```

- `max-age=30`: cache can treat the response as fresh for that duration under HTTP rules (computing age from relevant metadata).
- `Last-Modified`: when revalidation is needed, cache can build a conditional request.
- `304`: updates/reconfirms validity of the stored copy per protocol; **transmits no new body**.

### 6.1. Simple Timeline

```text
08:10:05  Receive 200, Cache-Control max-age=30
08:10:10  Cache still fresh -> typically served from local/shared cache
08:10:40  Stale -> send conditional GET
08:10:40  If unchanged -> 304, reuse stored body
08:10:40  If changed -> 200, replace body + validator
```

This is a simplified illustration ignoring `Age`, `Date`, request directives, proxy delays, and multi-hop caches. In practice, HTTP cache freshness calculations follow protocol rules rather than subtracting the `200` receipt time from the client's wall clock.

### 6.2. Cache Directives to Understand

| Directive | Primary meaning | Notes |
| --- | --- | --- |
| `public` | Shared caches may store if other conditions hold | Never apply casually to personal data |
| `private` | Response for private caches; shared caches must not store complete response per directive | Does not replace authorization |
| `max-age=N` | Freshness limit for HTTP caches | Does not keep origin data valid for N seconds |
| `s-maxage=N` | Separate freshness for shared caches when applicable | Use only when CDN/proxy policy is understood |
| `no-cache` | Storable yet **must revalidate before reuse** | **Not synonymous with `no-store`** |
| `no-store` | Instructs caches not to store the response | Appropriate for highly sensitive data |
| `must-revalidate` | Once stale, never serve stale without validating per rules | Consider offline/error scenarios |

**Lacking `Last-Modified` does not disable caching.** Caches still serve responses while fresh. Once stale, lacking validators leaves no timestamp revalidation path, forcing full representation re-downloads.

### 6.3. `Last-Modified` Is Not the Caffeine/Redis TTL

```text
HTTP browser cache: max-age=30 seconds
Caffeine metadata L1: expireAfterWrite=2 seconds
Redis response L2: TTL=60 seconds
```

These three durations are **three policies on three different tiers**. You cannot claim "Redis TTL is 60s so `Last-Modified` is accurate for 60s." If a cached validator in Redis is stale relative to the DB, the server can return a false `304` right when the HTTP cache's `max-age` expires.

## 7. When Both `If-None-Match` and `If-Modified-Since` Are Present

HTTP provides another validator: **`ETag`**.

```http
HTTP/1.1 200 OK
ETag: "product-P42-v8-vi"
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Cache-Control: public, max-age=30
```

A client may send:

```http
GET /api/catalog/products/P42 HTTP/1.1
If-None-Match: "product-P42-v7-vi"
If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT
```

If the current representation has ETag `"product-P42-v8-vi"`, `If-None-Match` **does not match**, so for GET/HEAD the server returns `200`, **even though the timestamps look identical**.

**Crucial rule:** when a request contains `If-None-Match`, the origin server must **ignore `If-Modified-Since`** when determining the conditional outcome per HTTP precondition precedence. Never write code evaluating IMS first and returning `304` despite an ETag mismatch.

### 7.1. Why Is ETag Better for Rapid Updates?

| Scenario | Last-Modified | Version/representation ETag |
| --- | --- | --- |
| Unchanged since yesterday | Can confirm unchanged | Also works |
| Changed multiple times in 1 second | May miss updates | Properly updated version/hash detects changes |
| JSON joining multiple tables | Requires exact composite timestamp | Computed cleanly from aggregate version or representation |
| Two language variants | Needs per-variant timestamps | Needs per-variant ETags |
| Optimistic write concurrency | IMS is unsuitable | Use `If-Match` with suitable ETag per API contract |

**ETags must also be designed properly.** An entity tag based only on `productId` never changes when content updates. An ETag using DB version while ignoring locale, currency, or transformations fails to represent the full response.

### 7.2. Weak vs. Strong ETags

`ETag: "v8"` is syntactically a strong entity tag; `ETag: W/"v8"` is a weak entity tag. Whether an ETag is genuinely strong depends on representation equivalence and comparison rules, not just omitting `W/`.

`If-None-Match` uses comparison semantics tailored to revalidation; update preconditions like `If-Match` use different semantics. Never take a version ETag that ignores variant byte differences and label it "strong" casually.

### 7.3. If the Client Only Sends `If-Modified-Since`

If the request lacks `If-None-Match` and carries a valid IMS for GET/HEAD, the server can evaluate `Last-Modified` to choose `304`/`200`. Not every endpoint is required to emit ETags; however, if data can change multiple times per second or has complex dependencies, prefer ETags over timestamps alone.

## 8. When Must `If-Modified-Since` Be Ignored?

A compliant HTTP implementation is not merely `parse date → compare` on every request.

| Situation | Conceptually correct behavior |
| --- | --- |
| GET/HEAD, valid IMS, no `If-None-Match` | Evaluate IMS against current representation |
| Request includes `If-None-Match` | **Ignore IMS**, apply ETag precondition per HTTP |
| Malformed HTTP-date in IMS | **Ignore IMS**; process request normally |
| Unparseable IMS header | Never try to "guess dates" from arbitrary strings |
| Method other than GET/HEAD | Do not evaluate IMS to produce `304` like GET |
| Resource absent/unauthorized | Handle `404/403` and security before confirming `304` |
| No trusted `last-modified` metadata | Never guess timestamps to return `304` |
| Other request conditions present | Obey HTTP precondition ordering and scope |

### 8.1. Conditional GET Is Not Conditional Update

If a client wants to **write only if the resource has not changed**, APIs typically use `If-Match` with ETag, or `If-Unmodified-Since` when appropriate.

```http
PUT /api/catalog/products/P42 HTTP/1.1
If-Match: "product-P42-v8-vi"
Content-Type: application/json

{"name":"Tên mới"}
```

When an update precondition fails, the response normally involves **`412 Precondition Failed`** (or protocol concurrency semantics), **not `304 Not Modified`**.

`If-Modified-Since` must not act as an optimistic lock for source transactions, and `Last-Modified`'s one-second resolution easily misses concurrent updates.

### 8.2. Request Headers Are Untrusted Without Validation

Clients can craft:

```http
If-Modified-Since: Fri, 01 Jan 2100 00:00:00 GMT
```

Never treat request values as proof that data is public, that the user is authorized, or that the source has not changed. Parse/evaluate valid conditions per protocol; on abnormal values, never blindly return `304` from a client-supplied date string.

## 9. `Vary`: Validators Must Belong to the Right Representation Variant

One resource URL may have multiple representations:

```http
GET /api/catalog/products/P42
Accept-Language: vi
```

and:

```http
GET /api/catalog/products/P42
Accept-Language: en
```

If Vietnamese and English bodies differ, caches must recognize which request headers affect representation selection. The server can emit:

```http
Vary: Accept-Language
```

### 9.1. Same URL Does Not Mean Same Validator

| Variant | Body | Valid validator |
| --- | --- | --- |
| `Accept-Language: vi` | `"Bàn học"` | Modification time/ETag for `vi` |
| `Accept-Language: en` | `"Study desk"` | Modification time/ETag for `en` |
| `Accept-Encoding: gzip` | Content-coded representation | Header negotiation/ETag must fit semantics |

If `Last-Modified` uses only `product.updatedAt` and ignores translation edits, `vi` clients can falsely get `304` after the Vietnamese copy changed.

### 9.2. `Vary` Does Not Replace Access Control

A personal data endpoint:

```http
GET /api/me/orders
Authorization: Bearer ...
```

**Never** turn this response into `public, max-age=3600` just because you added `Vary: Authorization`. Shared caching of authenticated/sensitive content has strict constraints; the safe path is typically `private` or `no-store` depending on sensitivity, paired with server-side authentication/authorization.

Even in private caches, validator values should not expose sensitive versions/timestamps to unauthorized callers. Before deciding `304`, routes must make a **properly scoped access-control decision**.

## 10. What Metadata Must `304` Return?

A `304 Not Modified` response **has no message body**, yet must not omit essential headers.

Important headers from the `200` response that may need to appear/update in `304`:

- `Date` so HTTP caches compute age per protocol rules.
- `Cache-Control` and `Expires` when applicable.
- `ETag` if the endpoint uses entity tags.
- `Vary` when content negotiation affects cache keys.
- `Content-Location` if the corresponding `200` response would send it.
- `Last-Modified` when the server emits this validator and keeps it consistent.

Per HTTP rules, headers such as `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location`, and `Vary` carry specific requirements on `304` whenever they would appear on `200`. Let a **standards-compliant HTTP framework/proxy** build the response rather than hand-crafting `"HTTP/1.1 304"` strings and forgetting metadata.

### 10.1. Never Turn `304` into a Response Containing Empty JSON

Wrong:

```http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{}
```

`304` must not carry response content. If you intend to return `{}` as a new representation, that is a **`200` with body**, not `304`.

### 10.2. Never Reset Last-Modified to Revalidation Time

When content is unchanged, the server returns `304` with a new `Date`, while `Last-Modified` remains the **older content modification timestamp**. Updating `Last-Modified = now` on every `304` renders the validator meaningless.

## 11. Reducing Body Transfers Differs from Reducing Source Load

Suppose:

```text
10,000 HTTP GET /products/P42 in one minute
Response body ~50 KiB
Once stale, 40% of requests revalidate and receive 304
```

In an ultra-simplified model, if 4,000 revalidations **would have returned full bodies** yet now return `304`, saved payload bytes are roughly:

```text
4,000 × 50 KiB = 200,000 KiB ≈ 195.3 MiB
```

This omits headers, compression, CDN fan-out, and HTTP/2 multiplexing. **It does not mean saving 4,000 DB queries**: origin may still read metadata 4,000 times to verify whether anything changed.

### 11.1. Separate the Two Optimizations

- **HTTP revalidation:** avoids re-sending bodies when clients already hold an identical copy.
- **Server-side caching:** Caffeine/Redis avoids recomputing representations/querying DB when metadata or bodies remain valid.

A well-optimized system can:

1. Use a reliable metadata/version cache to return `304` quickly.
2. When returning `200`, read the exact representation from Caffeine/Redis if still valid.
3. On writes, invalidate/advance versions post-commit.
4. Monitor TTLs, source QPS, p99, and consistency across JVMs.

**Yet step 1 is dangerous if the metadata cache goes stale**: returning validator v7 when origin already has v8 can keep clients stuck on old copies across repeated `304`s.

## 12. Spring MVC: Implementing Conditional GET via `WebRequest`

Spring MVC supports conditional request evaluation via `WebRequest.checkNotModified(...)`. This helps check **trusted metadata first**, skipping body loading/serialization when `304` applies.

### 12.1. Endpoint Data Model

```java
import java.time.Instant;

// DTO and service are application-defined contracts.
record ProductMeta(
    Instant lastModified,
    String sourceVersion,
    String etag
) {}

record ProductView(
    String id,
    String displayName,
    String sourceVersion
) {}

interface ProductHttpService {
    ProductMeta metadata(String productId, java.util.Locale locale);

    // Load exact version chosen by metadata; if data changed,
    // signal conflict/controlled retry instead of returning v7 metadata
    // paired with a v8 body.
    ProductView loadVersion(
        String productId, java.util.Locale locale, String sourceVersion);
}
```

`sourceVersion` and `etag` are illustrative; real repositories/adapters must define how metadata and body are read **from the same snapshot**. Without ETags, `etag` can be `null`, and the server can still use `Last-Modified` if reliable.

### 12.2. Controller Checking Metadata Before Body

```java
import jakarta.servlet.http.HttpServletResponse;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.util.Locale;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/api/catalog/products")
class ProductHttpController {
    private final ProductHttpService service;

    ProductHttpController(ProductHttpService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProductView> find(
            @PathVariable String id,
            Locale locale,
            WebRequest request,
            HttpServletResponse servletResponse) {

        // Must enforce authentication/authorization, representation
        // selection, and locale resolution before revalidation.
        ProductMeta meta = service.metadata(id, locale);
        if (meta == null) {
            return ResponseEntity.notFound()
                .cacheControl(CacheControl.noStore())
                .build();
        }

        long modifiedMillis = meta.lastModified()
            .truncatedTo(ChronoUnit.SECONDS)
            .toEpochMilli();

        // Both 200 and 304 need consistent cache metadata.
        servletResponse.setHeader(
            HttpHeaders.CACHE_CONTROL, "public, max-age=30");
        servletResponse.setHeader(
            HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE);

        // Framework evaluates ETag if present and Last-Modified
        // following proper HTTP precondition precedence.
        if (request.checkNotModified(meta.etag(), modifiedMillis)) {
            return null;  // Spring MVC already handled conditional response.
        }

        ProductView view =
            service.loadVersion(id, locale, meta.sourceVersion());

        ResponseEntity.BodyBuilder response = ResponseEntity.ok()
            .lastModified(modifiedMillis)
            .cacheControl(
                CacheControl.maxAge(Duration.ofSeconds(30)).cachePublic())
            .varyBy(HttpHeaders.ACCEPT_LANGUAGE);
        if (meta.etag() != null) {
            response.eTag(meta.etag());
        }
        return response.body(view);
    }
}
```

**Example scope:** this is a Spring MVC Servlet-stack pattern using `WebRequest`; it is not complete production code for authentication, domain 404 mapping, version conflicts, or global error handling. In Spring MVC, when `checkNotModified` returns `true`, the controller can return `null` so the framework completes the conditional response without serializing a body. Write integration tests to confirm exact status/headers on your Spring version.

### 12.3. Key Design Decisions in the Code

1. **Metadata before body:** on `304`, skips `loadVersion` and JSON serialization.
2. **Resolve locale first:** `Last-Modified` and ETag must match the requested Vietnamese/English representation.
3. **`Last-Modified` truncated to seconds:** preserves HTTP-date precision; does not pretend to detect two versions within the same second.
4. **Pass both ETag and timestamp** when both exist: lets the framework enforce `If-None-Match` precedence properly.
5. **Consistent `Cache-Control/Vary` headers** on both `304` and `200`; hand-building `304` without them breaks proxy caching.
6. **Never use metadata outside authorized scope:** another user's copy must never be reused just because timestamps match.
7. **Body by `sourceVersion`:** avoids pairing one version's body with another's validator, provided the adapter truly supports versioned loads.
8. **Never put `public` on private APIs:** `/api/catalog` is public data. Session/account endpoints require different policies.

### 12.4. If Supporting Only Last-Modified Without ETag

Use the overload:

```java
if (request.checkNotModified(modifiedMillis)) {
    return null;
}
```

For endpoints **emitting no ETag**, this directly evaluates `If-Modified-Since`. Yet if you add ETags later, **switch to the overload accepting both ETag and `Last-Modified`**: evaluating IMS ahead of ETag causes false `304`s when representations change multiple times in one second.

### 12.5. What If You Must Load the Body Before Metadata?

A simpler pattern loads the full snapshot and returns `ResponseEntity` with `lastModified`:

```java
ProductSnapshot snapshot = service.loadSnapshot(id, locale);

return ResponseEntity.ok()
    .lastModified(snapshot.lastModified().toEpochMilli())
    .cacheControl(CacheControl.maxAge(Duration.ofSeconds(30)).cachePublic())
    .body(snapshot.view());
```

When Spring MVC/framework handles the conditional response, the body may not be written over the wire. However, **the DB query and object mapping already ran** before `ResponseEntity` returned. This cuts **network bytes**, not server-side representation loading costs.

**Switch from the simple approach to metadata-first only when you have a fast, accurate metadata source with matching consistency guarantees.** An inaccurate metadata query is worse than re-sending a few KiB of body.

## 13. Testing Spring MVC with MockMvc

Tests must assert both **HTTP status** and **service call paths**. Asserting `304` while still calling `loadVersion` fails the "avoid building the body" optimization.

### 13.1. Unchanged Case: Returns `304` and Skips Loading Body

JUnit 5 + Spring MVC Test outline:

```java
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.Instant;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class ConditionalGetTest {
    private final ProductHttpService service =
        mock(ProductHttpService.class);
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new ProductHttpController(service))
        .build();

    @Test
    void notModifiedSkipsBodyLoad() throws Exception {
        Instant modified = Instant.parse("2026-06-15T08:10:00Z");
        when(service.metadata(eq("P42"), any(Locale.class)))
            .thenReturn(new ProductMeta(modified, "v8", null));

        mvc.perform(get("/api/catalog/products/P42")
                .locale(Locale.forLanguageTag("vi"))
                .header(HttpHeaders.IF_MODIFIED_SINCE,
                    "Mon, 15 Jun 2026 08:10:00 GMT"))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE));

        verify(service, never())
            .loadVersion(eq("P42"), any(Locale.class), anyString());
    }
}
```

This is an **illustrative test method**; you can add assertions for `Cache-Control`/`Last-Modified`, negative cases, and context wiring. `MockMvcBuilders.standaloneSetup` does not test security filters, CDNs, or Redis; real permission/locale behavior requires Spring application context integration tests.

### 13.2. Modified Case: Returns `200`

```text
Arrange:
  metadata(P42, vi) = lastModified 08:10:01 GMT, version=v9
  body(P42, vi, v9) = new JSON

Request:
  If-Modified-Since: 08:10:00 GMT

Assert:
  status = 200
  body contains version v9
  Last-Modified = 08:10:01 GMT
  loadVersion(P42, vi, v9) called exactly once
```

### 13.3. Testing ETag Precedence

```text
Current representation:
  ETag: "P42-v9-vi"
  Last-Modified: 08:10:00 GMT

Request:
  If-None-Match: "P42-v8-vi"
  If-Modified-Since: 08:10:00 GMT

Expected:
  200 + body v9
```

This is a **crucial test**: timestamps match yet ETags differ; the server must **prioritize `If-None-Match`** rather than returning `304` via IMS.

### 13.4. Separating Integration and Unit Tests

| Test layer | Verifies |
| --- | --- |
| Metadata policy unit test | Computes `lastModified` when product/price/locale change |
| MockMvc | Status, headers, body skip/return, GET/HEAD methods |
| Spring context test | Security, locale resolver, exception advice, cache interceptors |
| Redis/Caffeine integration | Metadata TTL, eviction, invalidation, version races |
| CDN/browser test | `Vary`, revalidation, proxy header preservation, cache partitioning |
| Load test | Bytes, origin QPS, p95/p99, and conditional request volume |

## 14. HEAD Requests: No Body, Still Needs Proper Semantics

HTTP `HEAD` returns metadata equivalent to `GET` **without a response body**. With a valid `If-Modified-Since` and validator, the server can evaluate conditional HEAD and return `304` if unchanged; if changed, return HEAD `200` (still bodyless).

Never use "HEAD has no body" to claim `304` works; **both `200 HEAD` and `304` have no body**, yet differ in status and validators. Verify status code, `Last-Modified`, ETag, and `Vary` explicitly.

### 14.1. Spring Must Route HEAD Cleanly

Spring MVC supports `HEAD` automatically for many `@GetMapping` handlers, yet verify controller/filter chains and response metadata on real endpoints, especially when using:

- Interceptors loading `lastModified` from DB.
- Compression/content negotiation.
- Security filters.
- CDNs/proxies handling HEAD directly.

Never assume every `@GetMapping`/custom response writer across all versions preserves exact semantics if code streams bodies or writes raw servlet responses directly.

## 15. Where Does Revalidation Happen: Browser, CDN, API Gateway, or Origin?

```mermaid
flowchart TD
    B[Browser cache] --> C[CDN / shared cache]
    C --> G[API gateway / edge]
    G --> O[Spring origin API]
    O --> L1[Caffeine metadata/body L1]
    L1 --> L2[Redis L2]
    L2 --> DB[(Database / source)]
```

An HTTP request may pass through **multiple cache tiers**:

- Browsers may hold private user responses.
- CDNs may hold public responses keyed by URL, `Vary`, and policy.
- API gateways may apply caching/proxy headers.
- Spring origin uses Caffeine/Redis to speed up metadata/body reads.

**There is no guarantee a request hits origin on every GET.** While browser/CDN are fresh, origin sees nothing. Once stale, the CDN may send a conditional GET to origin and then serve the body from the edge.

### 15.1. Impact on Origin Request Rate

```text
100,000 GETs from browsers
  ↓
80,000 served fresh by browser/CDN
  ↓
20,000 reach origin/revalidation
  ↓
12,000 return 304; 8,000 return 200
```

In this example:

- **80,000** requests can avoid origin entirely.
- **12,000** origin requests still occur, yet avoid returning full bodies.
- **8,000** require a new representation or full response.

Do not equate `304 ratio` with `origin avoidance ratio`. Instrument edge/client and origin over the same scope/window without adding overlapping counters.

### 15.2. Origin `304` Is Not Always `304` to End Users

A CDN receiving `304` from origin can reuse its stored body and serve the client `200` (or handle the client's conditional request separately). Thus Spring logs and browser logs can show **different status codes for the same cache transaction**, both completely valid.

When measuring, record which tier emitted `304`; never translate every `304` in origin logs as "users received empty responses."

## 16. What Metadata Can Caffeine/Redis Cache?

A reasonable metadata read model might hold:

```java
record RepresentationMeta(
    String scopedResourceKey,
    String representationVersion,
    Instant lastModified,
    String etag
) {}
```

where `scopedResourceKey` accounts for representation variants such as tenant, locale, format, and access permissions if output depends on them.

### 16.1. Caffeine L1 Metadata Cache

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<RepresentationKey, RepresentationMeta> metaCache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(2))
        .recordStats()
        .build(repository::readRepresentationMeta);
```

`RepresentationKey` and `repository` are application concepts. **A 2-second TTL is only an example**, meaning a change may go unseen by L1 during a brief stale window without invalidation/version checks.

For public resources tolerating eventual consistency of a few seconds, short metadata caching can be considered. For responses requiring **strong freshness**, never assume a local cache timestamp is trustworthy for `304` right after a write on another JVM.

### 16.2. Redis L2 Metadata

Redis can share metadata across JVMs, yet still faces:

- TTL/eviction or key deletion.
- Replication lag and stale replica reads.
- Redis outages/timeouts leaving metadata uncertain.
- Races between old loaders and DB write invalidations.
- Schema/serializer mismatches across deploys.

**The same Redis key does not guarantee fresh metadata after DB commit.** If Redis holds v7 after the DB updated to v8, the HTTP origin can falsely return `304` to a client holding v7.

### 16.3. Never Return `304` on a Metadata Cache Hit Merely Because "Cache Hit"

```text
L1 metadata = lastModified(v7) = 08:10:00
DB committed v8     = 08:10:01
Client IMS          = 08:10:00

Without source verification:
  L1 hit v7 -> FALSE 304

With accurate/invalidated metadata:
  lastModified(v8) = 08:10:01 -> fresh 200
```

An entry having remaining TTL does not mean origin hasn't changed. **Freshness contracts must define maximum staleness, invalidation timing, and mandatory bypass cases.**

## 17. Post-Write Invalidation: Harder Than One SQL Statement

A product update operation:

```text
DB Transaction:
  UPDATE product P42 v7 -> v8
  COMMIT

Cache:
  invalidate body cache P42
  invalidate metadata validator P42
  invalidate related variant caches (locale/format)
```

### 17.1. Evicting Before DB Commit Can Repopulate Stale Data

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Metadata/body cache
    participant R as Revalidator
    W->>C: Evict P42 (before commit)
    R->>C: Metadata miss
    R->>DB: Read P42 (v7 before v8 commits)
    DB-->>R: v7
    R->>C: Put validator v7
    W->>DB: COMMIT v8
    Note over C: Cache may keep validator v7
```

**Post-commit** eviction mitigates this risk, yet leaves a brief window where the DB committed while caches are not yet cleared.

### 17.2. Process Crashes and Lost Invalidations

```text
t1: DB COMMIT v8 succeeds
t2: Application crashes
t3: Invalidation events never sent to Redis and L1
t4: Client revalidates; origin reads v7 metadata from cache
```

For data requiring post-commit consistency, consider:

- **Transaction synchronization/after-commit** to avoid invalidating before commit.
- **Transactional outbox** or durable event/replay mechanisms so invalidations survive crashes.
- **`sourceVersion`/generation** inside cached metadata, rejecting stale overwrites.
- **Read-your-writes/`min-version`** for actors that just wrote.
- Cache bypass when checking the authoritative source is mandatory.

Spring Cache's `@CacheEvict`/`@CachePut` do not create distributed transactions across PostgreSQL, Caffeine L1, Redis L2, and HTTP caches.

### 17.3. One-Second Last-Modified Remains a Limitation

Even flawless invalidation cannot fix two writes in the same second when relying solely on timestamp validators. Use **versions/ETags or return full responses** whenever unchanged state cannot be guaranteed.

## 18. Security: Preventing Unauthorized 304s and Shared-Cache Leaks

For a personal endpoint:

```http
GET /api/account/statement
Authorization: Bearer ...
```

A statement response can vary by user/session, permissions, and sensitive data. Before evaluating `If-Modified-Since`:

1. Authenticate caller.
2. Check authorization for the **specific resource**.
3. Select the representation matching caller scope.
4. Apply appropriate `Cache-Control`, usually `private` or `no-store` as required.
5. Only then evaluate validators against the authorized representation.

### 18.1. Why Can `304` Still Leak Information?

A `304` sends no body, yet status codes, `Last-Modified`, ETag, and response timing can reveal whether a resource exists or changed. Hence **"no body" does not mean "no authorization needed."**

### 18.2. Never Mix Public and Private Namespaces

Caffeine/Redis cache keys containing only `resourceId` can leak tenant A's metadata to tenant B. Enforce full key scoping and corresponding invalidation policies.

`Vary` helps HTTP caches pick representations by request headers, **not ACLs**. Never mark a private endpoint `public` merely because you added `Vary: Authorization`.

## 19. When to Use `ETag` Instead of `Last-Modified` Alone?

| Criterion | Last-Modified only | Representation/version ETag |
| --- | --- | --- |
| Implementation complexity | Low if trusted timestamp exists | Requires generating tags and managing variants |
| Detecting multiple updates in 1s | **Unreliable** | Possible if version/hash updates on every change |
| Responses joining multiple sources | Composite timestamps easily miss dependencies | Aggregate-version ETag easier to control when designed properly |
| Validator generation CPU | Cheap if metadata ready | Body hashing can cost CPU; prefer versions when valid |
| Optimistic write preconditions | IMS unsuitable | `If-Match`/ETag per API contract |
| Legacy clients supporting timestamps only | Useful | Can emit both |

### 19.1. Emitting Both Validators

```http
ETag: W/"catalog-P42-vi-v8"
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Cache-Control: public, max-age=30
Vary: Accept-Language
```

This gives clients options, yet **`If-None-Match` still takes precedence when clients send both**. `W/` marks a weak validator; never assume values sharing a version are byte-for-byte identical across all content encodings.

### 19.2. When No Reliable Validator Can Be Built

You are never forced to emit `Last-Modified` just to "boost 304 rates." If content depends on unversioned real-time state, returning `200` with suitable freshness/bypass policies is **better than returning a false `304`**.

## 20. Observability: High 304 Counts Do Not Guarantee Optimality

### 20.1. Suggested Metrics

```text
http_response_total{endpoint,status=200|304|404|5xx}
http_conditional_request_total{endpoint,validator=ims|inm|both|none}
http_revalidation_total{endpoint,outcome=not_modified|modified|error}
http_response_body_bytes{endpoint,status}
http_revalidation_duration_seconds{endpoint}
http_selected_representation_version_mismatch_total{endpoint}
cache_metadata_lookup_total{tier,result=hit|miss|error}
cache_body_lookup_total{tier,result=hit|miss|error}
origin_metadata_read_total{source}
origin_body_read_total{source}
cache_invalidation_delay_seconds{resource_class}
api_request_duration_seconds{endpoint}
```

These are **custom-instrumentation metric suggestions**, not names automatically exported by Spring, Caffeine, Redis, and CDNs. The `endpoint` label must be a **route template**, never raw product IDs, arbitrary queries, or user IDs.

### 20.2. Distinguish Four Ratios

| Ratio | Denominator | Measures |
| --- | --- | --- |
| HTTP cache fresh hit | Requests hitting client/edge cache | How many never reached origin? |
| Revalidation `304` rate | Conditional requests **that reached origin** | How many revalidations saved bodies? |
| Caffeine metadata hit | Lookups hitting Caffeine metadata cache | Did L1 reduce metadata source calls? |
| Redis body hit | Lookups hitting Redis body cache | Did L2 reduce body source calls? |

Never add hit rates with different denominators. A `304` can still run a DB metadata query; on a browser fresh hit, origin never even sees the request.

### 20.3. "Valid 304" Metric

Counting `304`s is insufficient. Verify a sample of revalidations against **`sourceVersion`/ETag** or sampling to detect **false not-modified**—returning `304` when the representation actually changed. Even a tiny error rate is critical when affecting prices, permissions, or transactions.

### 20.4. Cache Stampede from Revalidation

A multi-PoP CDN or many browsers expiring freshness together can fire many conditional GETs for one hot resource. Each request still requires metadata verification, potentially spiking origin.

Consider:

- Suitable TTL contracts and edge request coalescing if provider-supported.
- Fast yet reliable metadata lookups with versioning/invalidation.
- Per-key single-flight and source bulkheads.
- Throttling prewarm/revalidation spikes and timeout budgets.
- Monitoring origin metadata QPS and p99 under traffic surges.

**ETag/`Last-Modified` only avoid sending bodies**, not thousands of concurrent metadata reads or request bursts.

## 21. HTTP Conditional Request Test Matrix

| Case | Request / setup | Expected |
| --- | --- | --- |
| No validator | Normal GET | `200` with body and metadata if valid |
| IMS equals `Last-Modified` | Conditional GET | `304`, no body |
| IMS newer than `last-modified` | Conditional GET with valid date | Typically `304` absent other conditions |
| IMS older than `Last-Modified` | Conditional GET | `200` with new body |
| Malformed IMS | GET with unparseable date | Ignore IMS; do not return 304 from bad string |
| Both INM and IMS, ETag matches | GET | `304` per INM |
| Both INM and IMS, ETag mismatches | GET | `200` even if IMS equals `last-modified` |
| 2 changes in 1 second | IMS-only in same second | Test exposes limit; use ETag/version |
| `Last-Modified` unchanged yet price changed | Composite representation | Must not return false `304` |
| Only `vi` copy changed | `Accept-Language: vi/en` | Per-variant validator, `Vary` preserved |
| Conditional HEAD, unchanged | HEAD + IMS | `304`, no body |
| Unconditional HEAD | HEAD | `200` HEAD, no body |
| POST/PUT with IMS | Wrong method | Do not use IMS to generate `304` like GET |
| Resource absent | GET + IMS | `404`/appropriate status, never `304` |
| Unauthorized | GET + IMS | Never bypass auth/authorization |
| DB metadata timeout | GET + IMS | Never use stale metadata to return `304` against contract |
| `304` through CDN | Edge receives `304` from origin | Edge reuses body/headers per HTTP caching rules |
| Metadata cache TTL remains yet DB changed | GET + IMS | Invalidation/version/bypass blocks false `304` |
| Spring loaded body before check | Conditional GET | May save bytes, not body build cost |
| Version changed between metadata and body | GET | Snapshot check/retry never mixes v7 metadata with v8 body |
| Caffeine/Redis failover | Conditional GET | Never masks error as false `304` |
| Multiple instances with differing caches | Repeated GETs across JVM A/B | Validators never conflict beyond consistency budget |

### 21.1. One-Second Boundary Test

```text
08:10:00.100 -> v7, Last-Modified 08:10:00
08:10:00.900 -> v8, Last-Modified 08:10:00
Client IMS = 08:10:00
```

The test must demonstrate the chosen design:

- Differing ETag/`sourceVersion` ⇒ uses ETag to return fresh `200` when needed.
- No reliable validator ⇒ refuses to conclude `304`.
- Timestamp-only with unchanged second ⇒ reveals potential **false not-modified**, to be acknowledged/fixed before production if contract demands.

### 21.2. Variant Recognition Test

```text
1. GET P42 with Accept-Language: vi -> store Vietnamese body + vi validator
2. GET P42 with Accept-Language: en -> store English body + en validator
3. Update Vietnamese translation
4. Conditional GET vi -> must receive new version / revalidate properly
5. Conditional GET en -> may return 304 if English copy unchanged
```

Verify more than body differences; verify `Vary: Accept-Language` and exact cache key scopes on client/CDN as well as Caffeine/Redis.

### 21.3. Error and Concurrency Tests

Inject a DB write between `metadata()` and `loadVersion()` using latches/barriers; verify consistent body/version or controlled error. During Redis outages, test cache error handlers, bounded fallbacks, and never assuming cached timestamps remain true. Avoid long `Thread.sleep` calls "hoping to catch a race."

## 22. Hands-On with cURL and Test Endpoints

Suppose a test server exposes `http://localhost:8080/api/catalog/products/P42`.

### 22.1. First Request

```bash
curl -i \
  -H 'Accept-Language: vi' \
  http://localhost:8080/api/catalog/products/P42
```

Record `Last-Modified`/`ETag` (if present) and `Cache-Control`/`Vary`.

### 22.2. Conditional Request Using IMS Only

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT' \
  http://localhost:8080/api/catalog/products/P42
```

If the test metadata timestamp matches and the representation has not changed, expect `304` **with no body**. If actual metadata differs, `200` is returned; never hardcode assertions to a timestamp that mismatches the source.

### 22.3. Request with Both ETag and IMS

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "product-P42-v7-vi"' \
  -H 'If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT' \
  http://localhost:8080/api/catalog/products/P42
```

If the current ETag is `"product-P42-v8-vi"`, expect `200` even though IMS looks equal. This test verifies the framework/controller does not prioritize modification date out of order.

### 22.4. Do Not Use `-I` Instead of GET When Checking Bodies

In cURL, `-I` issues a `HEAD` request. `HEAD` has no body **even on `200`**. To test `304` on conditional **GET**, use `curl -i -H ...` as shown above. Never assume status is `304` just because JSON output is absent after running `HEAD`.

### 22.5. Observe Three Metric Tiers

Record before/after:

- `status=200/304` at origin and client (if proxied).
- Response body bytes and compression ratio.
- Execution counts of `metadata` and `loadVersion`.
- DB/Redis/Caffeine lookup counters.
- API p95/p99, source QPS, Redis errors, and cache invalidation delay.

If `304`s appear often while DB metadata QPS does not drop, the test achieved **byte savings**, not **source read reduction**. Report both optimizations separately.

## 23. Common Mistakes

**Mistake 1: "`Last-Modified` is a TTL."** It is the representation's modification timestamp; freshness is governed by `Cache-Control` and HTTP caching rules.

**Mistake 2: "`If-Modified-Since` is sent by the server."** Server sends `Last-Modified`; client sends IMS.

**Mistake 3: "`304` contains empty JSON."** `304` has no response body; caches/clients use stored representations.

**Mistake 4: "`304` proves no request reached origin."** Revalidation can hit origin; only fresh hits avoid origin completely.

**Mistake 5: "`Last-Modified = Instant.now()` on every response."** The validator changes even when content does not, destroying stability and benefit.

**Mistake 6: "HTTP-date keeps milliseconds so all updates are detected."** Precision is one second; multiple updates in one second can cause false `304`s.

**Mistake 7: "`product.updatedAt` alone suffices for multi-table JSON."** Prices, translations, categories, or policies can alter the response.

**Mistake 8: "When both INM and IMS are present, check IMS first."** `If-None-Match` must take precedence per HTTP precondition semantics.

**Mistake 9: "`Vary` doesn't matter when the URL stays fixed."** Locale/encoding and representation selection factors can produce different bodies.

**Mistake 10: "Adding `Vary: Authorization` lets you cache personal responses as `public`."** `Vary` is not an ACL; use proper privacy/caching directives.

**Mistake 11: "Unauthorized caller sends IMS with an old timestamp, so return `304`."** Authorization must be evaluated for the selected representation.

**Mistake 12: "Metadata in Caffeine still has TTL, so source surely didn't change."** L1 can be stale after a DB commit from another instance.

**Mistake 13: "`@Cacheable` automatically handles HTTP `304`."** Spring Cache is a key/value abstraction; HTTP conditionals need web-layer protocol handling.

**Mistake 14: "`ResponseEntity.lastModified` always avoids DB loads."** If the body was loaded beforehand, `304` only avoids transmitting the body.

**Mistake 15: "Evicting before commit guarantees new data appears."** Another loader can refill pre-commit DB data before commit completes.

**Mistake 16: "Invalidating Redis after commit covers every Caffeine L1."** Each JVM maintains an independent L1; use events/versions/TTLs per contract.

**Mistake 17: "On DB timeout, return `304` so clients keep old copies."** Never claim not-modified without evidence and proper policy; handle source errors explicitly.

**Mistake 18: "HEAD has no body, proving the server returned `304`."** HEAD `200` also has no body; inspect status and headers.

**Mistake 19: "High 304 rate proves the cache is correct."** Verify false-not-modified, freshness, permission scopes, and origin QPS.

**Mistake 20: "`Cache-Control: no-cache` means strictly do not store."** `no-cache` allows storage yet requires revalidation; `no-store` forbids storage.

**Mistake 21: "Simple ETag equal to product ID is enough."** Validators must change whenever the selected representation changes and handle variants cleanly.

**Mistake 22: "If a client sends an IMS far in the future, just return `304`."** Untrusted input never proves data is unchanged and never bypasses auth/protocol checks.

## 24. Self-Check Questions

**Q1.** What are the different roles of `Last-Modified` and `If-Modified-Since`?

*Hint:* One is a response header supplying modification time; the other is a request header asking whether the representation is newer than that timestamp.

**Q2.** Why can `Cache-Control: max-age=30` and `Last-Modified` appear together?

*Hint:* 30 seconds of freshness plus a validator to revalidate when needed.

**Q3.** If `lastModified` is 08:10:00 and IMS is 08:10:00, what is the typical GET response absent ETag/other conditions?

*Hint:* `304 Not Modified`, no body.

**Q4.** If `lastModified` is 08:10:01 and IMS is 08:10:00, what is the response?

*Hint:* `200` with the new representation.

**Q5.** Why are two updates at 08:10:00.100 and 08:10:00.900 hard to distinguish using `Last-Modified` alone?

*Hint:* HTTP-date expresses seconds, without milliseconds.

**Q6.** When a request contains both `If-None-Match` and `If-Modified-Since`, which takes precedence?

*Hint:* `If-None-Match`; IMS is ignored during condition evaluation.

**Q7.** If `product.updatedAt` is unchanged yet `price.updatedAt` changed, can `product.updatedAt` serve as `Last-Modified` for a JSON response containing price?

*Hint:* Unreliable; validators must cover all dependencies of the representation.

**Q8.** Why does `Vary: Accept-Language` matter for translated products?

*Hint:* `vi`/`en` are distinct selected representations.

**Q9.** Should `304` be returned to an unauthenticated caller if timestamps match?

*Hint:* No; authentication and permission scope still apply.

**Q10.** Why does origin returning `304` not guarantee saving a DB query?

*Hint:* The server may still read metadata to verify whether modifications occurred.

**Q11.** In Spring MVC, why can calling `WebRequest.checkNotModified(...)` before loading the body be beneficial?

*Hint:* Can return `304` without invoking body loaders/serializers.

**Q12.** If metadata and body are read twice asynchronously, what race can occur?

*Hint:* Metadata v7 paired with body v8, or returning `304` from stale metadata.

**Q13.** A Caffeine metadata cache has a 5-second TTL; does that guarantee never returning a false `304` after a DB write?

*Hint:* No; can remain stale until invalidation/version check.

**Q14.** Should `304` include `{}` as a body? Why or why not?

*Hint:* No; `304` has no message body.

**Q15.** How do `Cache-Control: no-cache` and `no-store` differ?

*Hint:* Store-and-force-revalidation vs. forbid storage.

**Q16.** Why doesn't `@Cacheable` automatically handle conditional GET/`304`?

*Hint:* It is a backend key/value abstraction, not an HTTP validator protocol.

**Q17.** What can a CDN return to browsers after receiving `304` from origin?

*Hint:* Can serve its stored body as a representation per request/cache semantics; browsers need not see `304`.

**Q18.** If many browsers revalidate the same hot key, does `Last-Modified` prevent cache stampedes at origin?

*Hint:* No; many requests can still read metadata concurrently.

**Q19.** For price-sensitive APIs, what should you do when reliable `version`/`lastModified` cannot be determined?

*Hint:* Never guess `304`; check the authoritative source or return an appropriate error/bypass.

**Q20.** Name three key metrics to evaluate revalidation besides `304 rate`.

*Hint:* Bytes saved, origin metadata/body QPS, p95/p99, and stale/false-304 rate.

## Remember

**`Last-Modified` is the representation's last modification time emitted by the server; `If-Modified-Since` is the condition sent by the client requesting revalidation of its copy.** For valid GET/HEAD requests, when the representation is **no newer** than the client's known timestamp, origin can return **`304 Not Modified` with no body**; when changed, it returns **`200` with the new representation**. `Cache-Control` governs freshness, while conditional requests avoid re-downloading bodies when revalidation is needed. When `If-None-Match` is present, **prioritize ETag and ignore IMS** in condition evaluation.

**HTTP-date precision is only one second**, so `Last-Modified` can miss multiple updates within the same second; for data with complex versions/variants, use ETags/versions or return full responses when uncertain. `Vary`, authorization, and selected representations must be accurate; `304` is never a way to mask source errors. In **DATA_CACHING**, Caffeine/Redis can accelerate metadata/body reads, yet local TTLs **never prove the source has not changed**. Test Spring conditional GET/HEAD, post-DB-commit invalidation, `sourceVersion`, CDN/browser behavior, **bytes saved, origin QPS, p95/p99, and false-not-modified** to cut load and latency **without retaining stale copies**.
