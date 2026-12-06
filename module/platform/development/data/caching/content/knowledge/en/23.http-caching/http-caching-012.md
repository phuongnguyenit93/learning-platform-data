# CDN Content Invalidation and Resource Versioning

> **Chapter:** HTTP Caching  
> **Module:** DATA_CACHING  
> **Focus:** Designing content lifecycles across browsers, CDNs, reverse proxies, and Spring Boot origins; using purges/invalidation, surrogate tags, and versioned URLs so users receive accurate resources when sources change, while optimizing hit rates, latency, DB load, and operational costs.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **purge**, **invalidation**, **hard purge**, **soft purge**, **revalidation**, **expiration**, and **changing URLs/versioned resources**.
2. Explain why a CDN can continue serving stale content—or immediately re-cache old content—right after a purge completes.
3. Choose among purging by URL, by tag/surrogate key, by prefix, by hostname, and purging everything, controlling blast radius.
4. Design **content-hashed** or **revisioned** asset names for safe frontend/static asset rollouts with long TTLs and rollback support.
5. Synchronize the DB commit → L1/L2 cache → origin → CDN → browser chain using revisions/generations, outboxes, invalidation, and read checks.
6. Configure `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and stale policies so purges and revalidations work as intended.
7. Recognize risks from query variants, multi-tenancy, `Cookie`/`Authorization`, cached `404`s, CDN origin shields, and cache poisoning.
8. Estimate purge volumes, impacts on hit rates/origin QPS, batch rate limits, stampedes, and freshness SLOs.
9. Apply Spring Boot, Caffeine, and Redis in publication paths, run canary/fault-injection tests, measure propagation lag, and write recovery runbooks.

## 1. Why Is "Clearing the CDN Cache" Not Simple?

An e-commerce website serves three groups of content:

- Product images and JavaScript/CSS bundles, nearly immutable after build.
- Category pages and public APIs that change as merchandise updates.
- Accounts, checkout prices, or access rights returned only to a specific user.

When the DB commits a new value, users sometimes keep seeing old data even though the origin API is updated. The cause may lie at:

```mermaid
flowchart LR
    B["Browser HTTP cache"] --> E["CDN edge PoP"]
    E --> S["CDN shield / proxy"]
    S --> A["Spring Boot origin"]
    A --> C["Caffeine L1"]
    C --> R["Redis L2"]
    R --> DB["Source DB"]
    UP["DB commit / outbox"] -. "Invalidation / publication" .-> C
    UP -. "Invalidation / publication" .-> R
    UP -. "Purge / version switch" .-> E
```

This diagram is a conceptual model; L1/L2 tiers do not always sit linearly or talk to the DB automatically. Origin decides when to read caches vs. sources.

**A CDN purge does not delete browser caches, does not fix Redis, and does not make DB commits atomic with HTTP caches.** Furthermore, CDNs span many edge locations and potentially a separate origin shield cache.

This lesson focuses on **cross-tier content change management**, not merely calling a delete-key API.

## 2. Six Concepts to Distinguish

| Concept | Meaning | Changes URL? |
| --- | --- | --- |
| **Expiration / TTL** | A cached response's freshness period ends | No |
| **Revalidation** | Cache queries origin via ETag/`Last-Modified`; origin returns `304` or `200` | No |
| **Invalidation** | Renders entries unusable under old state; scope depends on mechanism | Not required |
| **Hard purge** | Deletes/drops cached mapping per provider operation | No |
| **Soft purge** | Typically marks entries stale for revalidation/refresh and optional provider-permitted stale serving | No |
| **Versioned URL** | Changes resource path/filename when representation changes | Yes |

**Purge/invalidation acts on cache state.** **Versioned URLs change the HTTP resource's identity**, so new URLs never match old entries cached under old URLs.

Vendors name features differently; there is **no universal CDN purge API** across all providers. Match routes, APIs, job statuses, and semantics to your actual vendor during implementation.

## 3. TTL Controls Freshness Only—It Does Not Announce Data Changes

Origin might emit:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
ETag: "catalog-rev-42"
Content-Type: application/json

{"revision":42,"items":[...]}
```

Here:

- Browser/private caches can use `max-age=30` when eligible.
- Shared CDNs can use `s-maxage=300`, depending on cacheability and provider config.
- ETag aids revalidation yet emits no event when the DB changes.
- When the DB commits revision 43 right after rev42 is cached, the CDN may treat rev42 as **fresh** for the remainder of the 300 seconds.

**HTTP freshness does not equal data freshness from DB commit.**

Three solutions depending on requirements:

1. Short enough TTLs so worst-case staleness fits business limits.
2. Actively purge/invalidate affected cached representations when content changes.
3. Use versioned URLs or versioned pointers to request new resources post-publication.

Real systems usually combine all three.

## 4. Request Flow on a CDN Cache Hit

```mermaid
sequenceDiagram
    participant U as Browser
    participant E as CDN edge
    participant O as Spring Boot origin
    U->>E: GET /public/catalog
    alt Fresh cache hit
        E-->>U: 200 from cache, Age increments
    else Miss or validation required
        E->>O: GET /public/catalog [If-None-Match]
        alt Content unchanged
            O-->>E: 304 Not Modified
            E-->>U: Stored body + updated metadata
        else Content changed
            O-->>E: 200 new rev body
            E-->>U: 200 new body
        end
    end
```

A CDN hit can skip Spring Boot, Caffeine, Redis, and DB completely. Therefore, **invalidating Redis alone does not guarantee users see new copies** while the CDN holds fresh HTTP responses.

Conversely, purging the CDN alone sends edges racing to origin while origin Redis still lacks the new revision.

### Two Kinds of "Latency"

- **Request latency:** how many ms until the browser receives a response.
- **Publication lag:** after source commit, how long until every read path serves the new revision.

A sub-10 ms CDN HIT can still breach freshness SLOs; a 200 ms CDN MISS can still return the right fresh version.

## 5. Purge by URL: Precise Yet Easily Misses Variants

A purge-by-URL typically asks the provider to evict/mark stale cached representations matching a specific URL or cache key.

Example resource:

```text
https://shop.example.com/public/products/p17
```

When DB updates product `p17`, the app requests purging that URL post-publication, depending on the CDN.

Yet one URL can have multiple representations:

```text
/public/products/p17?locale=vi&currency=VND
/public/products/p17?locale=en&currency=USD
/public/products/p17?locale=vi&currency=USD
```

Output may also vary by:

- `Accept-Language` or `Accept`.
- `Accept-Encoding` (compressed variants).
- Hostname or subdomain.
- Device type, edge geolocation, or A/B experiment if policy-enabled.
- Custom CDN cache-key headers.
- Query canonicalization and sort/filter/page parameters.

**Purging one URL may miss variants** depending on vendor, cache-key config, and purge API mode. Verify exactly how your provider defines "URL" and "all variants."

### URL Purge Checklist

1. Are URLs and hostnames normalized identically to edge cache keys?
2. Which query parameters are kept, stripped, or sorted?
3. Are there header/`Vary` variants?
4. Does the CDN separate HTTP vs. HTTPS or host aliases?
5. Are there origin shields or multiple CDNs requiring separate invalidation?
6. Does the purge API report "job accepted" or completed propagation?
7. Can browser caches still retain fresh copies?

## 6. Purge by Tag or Surrogate Key: Clearing Dependency Groups

One source record can appear across many URLs:

```text
/public/products/p17
/public/categories/laptops?page=1
/public/search?q=ultrabook
/public/home/trending
/public/sellers/s7/items
```

Updating `p17` and purging only the product detail URL leaves stale data on category, search, and homepage views.

Many CDNs offer **cache tags**, **surrogate keys**, or equivalents to group representations by dependency. Header names and purge APIs are **vendor-specific**.

Conceptual example:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Surrogate-Key: product-p17 category-laptops seller-s7
```

This illustrates **one header convention on certain systems**, not a guarantee every CDN understands `Surrogate-Key`. Other providers use different headers or purge APIs.

### Workflow

1. When origin renders a response, attach permitted dependency tags.
2. CDN records tag → cached object associations.
3. When DB commits a dependency change, the event lists affected tag(s).
4. Invalidation worker calls the CDN's purge-by-tag API.
5. Worker confirms the job and tracks propagation/visibility.
6. Verify **actual response revisions**, not just HTTP 2xx from the purge API.

### Limitations

- Max tag counts, lengths, and allowed characters vary by provider.
- High-cardinality tags add storage/indexing overhead.
- Overly broad tags cause purge avalanches.
- Tags must mirror true dependencies; missing tags cause staleness, excessive tags lower hit rates.
- Avoid putting tenant IDs or sensitive data in public client-facing headers unnecessarily; use security-reviewed identifiers.

## 7. Purge by Prefix, Hostname, and Purge-All: Blast Radius

Some providers support purging by path prefix, hostname, or the entire cache:

```text
URL:       /public/products/p17
Tag:       product-p17
Prefix:    /public/products/
Hostname:  shop.example.com
Purge all: entire zone/distribution
```

Scope escalates rapidly:

| Scope | Advantage | Risk |
| --- | --- | --- |
| Single URL/variant | Minimal hit loss, targeted | Misses derived dependencies |
| Single product tag | Groups related URLs | Missing/buggy tag logic |
| Path prefix | Convenient for route groups | Can wipe thousands of URLs |
| Hostname/zone | Useful for major migrations | Origin suddenly absorbs huge miss surge |
| Purge all | Simple to trigger in emergencies | Cache avalanche, DB outages, and cost spikes |

**Purge-all is not a default troubleshooting step.** Require blast-radius approval, cap refill QPS, and ensure source headroom. Zone-wide purges trigger multi-key stampedes even when each key uses single-flight within a JVM.

## 8. Hard Purge: Drops Old Copies and Risks Miss Storms

Hard purge means the provider removes cached mappings or makes them unavailable for cache serving.

Timeline:

```text
t0 CDN holds /catalog rev41, fresh.
t1 DB COMMITs rev42.
t2 Worker triggers hard purge /catalog.
t3 Edge A receives purge, deletes rev41.
t4 10,000 clients GET concurrently.
t5 Edge A must query origin; origin/Redis/DB take added load.
```

Pros:

- Minimizes chance the edge keeps serving old cached copies post-propagation.
- Fits content that must never serve stale after critical updates **provided** the entire path has the new source.

Cons:

- Loses stale fallback availability if origin fails.
- Concurrent edge refills create bursts.
- Does not fix stale copies at origin.
- Does not clear copies stored in browsers or downstream private caches.
- Purge propagation across PoPs may not be simultaneous.

**Never treat a successful purge HTTP response as proof every user sees the new revision.** Measure propagation and read paths.

## 9. Soft Purge: Marking Stale, Balancing Availability and Freshness

Some CDNs support *soft purge*, marking cached objects stale instead of immediately deleting them. On subsequent requests, the CDN can:

1. Serve the stale copy per policy.
2. Revalidate or fetch anew from origin.
3. Swap in the new object once origin responds.
4. Keep serving stale on certain errors within configured windows.

```text
Hard purge: old mapping dropped -> requests may MISS.
Soft purge: old mapping marked STALE -> requests may REVALIDATE,
            or serve stale within supported limits.
```

**This is an operational concept, not an HTTP-standard purge primitive.** Providers differ in TTLs, validators, stale windows, and whether purges hit shields/edges.

Use soft purge when:

- Public data tolerates brief staleness to avoid latency spikes.
- Origin needs protection when many URLs update simultaneously.
- Stale responses are vetted as safe to serve.

Never use soft purge for:

- Permission revocations requiring immediate denial.
- Sessions/tokens and sensitive personal data.
- Checkout prices or limits at transaction commit.
- Any response whose business contract forbids staleness.

## 10. Versioned URLs: Changing Identity Instead of Deleting Caches

Instead of keeping a static filename:

```text
/assets/app.js
```

each build generates a content-hashed URL:

```text
/assets/app.9f8d12a4.js
/assets/app.b31ec970.js
```

When JS bytes change, the hash changes, so browsers/CDNs request the **new URL**. Old URLs stay cached safely because old content never changed.

Typically:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
```

**Safety condition:** hashed URLs must be genuinely immutable. Overwriting bytes at an existing fingerprinted URL keeps clients stuck on wrong assets indefinitely without revalidating.

### Benefits

- Eliminates purging millions of asset URLs on every frontend build.
- High cache hit rates, low origin bandwidth.
- Cleaner side-by-side rollouts of old and new builds.
- Rollbacks just point the HTML manifest back to old URLs.
- CDNs/browsers cache long-term with zero collision risk.

### Costs

- Requires build manifests mapping logical names to fingerprinted URLs.
- Retains more historical artifacts on CDN/storage within retention windows.
- HTML/entry points must pick up new manifests promptly.
- Missing asset uploads or premature cleanup trigger 404s for older clients.
- Inter-asset references must preserve consistent dependency graphs.

## 11. Fingerprints, Semantic Versions, and Revisions Differ

| Strategy | Example | Meaning |
| --- | --- | --- |
| **Content hash** | `app.3d4c9a2.js` | Name changes whenever bytes/representation change per build |
| **Build ID** | `/assets/build-451/app.js` | Group of artifacts belonging to one build |
| **Semantic version** | `/static/v2.4.1/app.js` | Release version managed by pipeline |
| **Source revision** | `/public/config/rev-128.json` | Business data snapshot at revision |
| **Query version** | `/assets/app.js?v=451` | Query acts as identity only if cache-key policy keeps it |

### Query-String Versioning Pitfall

CDNs may:

- Ignore query strings in cache keys.
- Allowlist only specific query params.
- Normalize/sort queries.
- Apply custom keys dropping `v`.

Thus `app.js?v=451` **is not automatically guaranteed to be a distinct key** on all CDNs. Content-hashed file paths are generally clearer for static assets.

### Semantic Versions Also Need Immutability Discipline

If release `v2.4.1` is overwritten with different bytes, `/static/v2.4.1/app.js` is no longer immutable. Content hashes minimize risk, yet pipelines must still forbid publishing two different payloads to one URL.

## 12. HTML Shells and Manifests Must Use Different Policies from Assets

A typical frontend includes:

```text
/index.html
/asset-manifest.json
/assets/app.9f8d12a4.js
/assets/app.113bd92c.css
```

Fingerprinted assets can cache long-term; **HTML shells or manifests pointing to them must update rapidly**.

Example:

```http
GET /index.html
Cache-Control: no-cache
ETag: "html-build-451"
```

`no-cache` lets browsers store HTML bodies while requiring revalidation before reuse. If HTML pages contain personalized or sensitive data, apply `private`/`no-store` per policy.

### Two-Phase Deployment

1. Upload all new assets under their new hashed URLs.
2. Verify new assets return `200` with exact expected bytes.
3. Publish the new HTML shell/manifest referencing the new URLs.
4. Invalidate or revalidate HTML/manifest per policy.
5. Keep old assets during active client and rollback windows.
6. Delete old assets only after measured, confirmed retention windows.

**Never reverse the order** by deploying new HTML before uploading new JS: users load HTML pointing to missing URLs and hit 404s.

## 13. Why Must Old Assets Be Retained During Rollback?

Suppose:

```text
t0 Browser A holds HTML build 450 -> app.old.js.
t1 Deploy build 451, new HTML -> app.new.js.
t2 Browser B loads HTML 451.
t3 Bug found; rollback HTML to 450.
t4 Browser B still runs build 451's page/worker and requests app.new.js.
```

If rollback immediately deletes build 451's assets, Browser B hits 404s when lazy-loading chunks. Conversely, if a fresh deploy deletes build 450, Browser A fails to load remaining chunks.

Best practices:

- Retain old and new assets across a window covering sessions, Service Workers, and lazy chunks.
- Treat asset paths as immutable/content-addressed.
- Decouple **rolling back the HTML pointer** from **deleting artifacts**.
- Keep chunk manifests consistent per build.
- Monitor 404s by asset URL and referer/build.
- For Service Workers, maintain explicit update/activation policies; never conflate Service Worker Cache Storage with browser HTTP caches.

A simple code rollback fails if browsers already hold a dependency graph from the other build.

## 14. Cache-Control, ETag, and 304 After Purges

A public response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
ETag: "product-p17-rev42"
Content-Type: application/json

{"productId":"p17","revision":42}
```

When soft-purged or past freshness, the CDN can send:

```http
GET /public/products/p17 HTTP/1.1
If-None-Match: "product-p17-rev42"
```

If origin holds rev43, it must return `200` with the new ETag/body. If origin returns `304` because it validated against Redis L2 still holding rev42 while DB already had rev43, the CDN legally **refreshes cached body rev42**—the bug lies in origin freshness, not `304` protocol mechanics.

**ETags must reflect actual representations, and validator paths must be fresh enough to assert unchanged state.**

### Caveats

- `304` carries no new representation body; CDNs/browsers must hold the old body to reuse it.
- ETag need not equal DB revision; it can be a content hash or opaque representation ID.
- If responses vary by locale/currency/variant, ETags must identify the variant or use appropriate validators.
- Weak ETags fit semantic validation; byte-for-byte/range operations need strong validators.
- An origin computing ETags by rendering full DB payloads saves bandwidth yet saves zero source QPS.

## 15. Vary and CDN Cache Keys: Purges Must Cover Every Variant

The same URL can yield multiple representations:

```http
GET /public/catalog HTTP/1.1
Accept-Language: vi
Accept-Encoding: gzip
```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
```

When English, Vietnamese, gzip, Brotli, or query parameters change output, HTTP caches must partition them properly. CDNs may apply custom keys or normalization rules, so verify:

- Does purge-by-URL delete all `Vary` variants?
- Are queries like `page=2&sort=price` in the cache key?
- Does the CDN strip specific query keys, alter casing, or normalize paths?
- Do ETags reflect **representation variants** rather than just record IDs?
- Are there caches across origin shields, regional edges, and multiple hostnames?
- Does the CDN support purging single variants vs. groups, and what status does the job API report?

**Never use `Vary: Authorization` or `Vary: Cookie` as a substitute for access control.** Personalized resources should normally use `private` or `no-store` and CDN bypass per security policies.

## 16. DB Commit to CDN: Four Latency Windows

A product update passes through:

```text
t0: DB COMMITs revision 52.
t1: Outbox consumer receives event.
t2: Redis/Caffeine/origin can serve revision 52.
t3: CDN edges/origin shields apply purge or pick up new URL version.
t4: Browser/client starts receiving revision 52.
```

Multiple independent latencies exist:

\[
L_{\text{publication}} = t_2 - t_0
\]

\[
L_{\text{cdn-propagation}} = t_3 - t_2
\]

\[
L_{\text{visible}} = t_4 - t_0
\]

Only sum these into an upper bound if each segment **is genuinely bounded** and no other refill path returns stale data. Lost outbox events, CDN API errors, un-purged edges, or fresh browser copies can all stretch visibility lag past expectations.

### Timestamps/Markers Needed in Traces and Metrics

- DB commit event ID / source revision.
- Outbox event age and retry count.
- Actual source revision emitted by origin.
- Returned Redis/Caffeine revision or generation.
- Purge job ID and accepted/completed status where provider-supported.
- CDN response revisions across multiple edge locations.
- Real `Age`/`Cache-Control` observed by browsers/proxies.

**CDN purge accepted is not proof of end-to-end freshness.**

## 17. Race: Purging Before Origin Updates

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant C as CDN
    participant O as Spring origin
    participant R as Redis L2
    W->>DB: COMMIT rev53
    W->>C: Purge /public/products/p17
    C-->>W: Accepted
    C->>O: Refill after purge
    O->>R: GET p17
    R-->>O: rev52 (invalidation hasn't arrived)
    O-->>C: 200 rev52, s-maxage=300
    Note over C: CDN re-caches stale copy for another 300s
    W->>R: Invalidate rev52 / publish rev53
```

**This is a publication ordering bug**, not a broken purge API.

Mitigations:

1. DB commit must finish before invalidation begins.
2. Ensure origin reads rev53 on refill or rejects rev52 via a source revision floor.
3. Trigger CDN purge only after origin readiness, or place read guards on every refill.
4. `ETag`/`304` paths must never confirm "unchanged" from Redis rev52 once DB committed rev53 and requests require rev53.
5. Handle duplicate/out-of-order events using source revisions and conditional publishing.
6. Run reconciliation to catch origin/CDN stuck on old revisions post-purge.

**Never rely solely on "call Redis DEL first, then CDN PURGE"** for correctness, since other JVMs' L1s or in-flight loaders can still re-populate rev52.

## 18. Transactional Outbox for CDN Invalidation

You cannot wrap a DB commit and an HTTP purge API call into one ACID transaction using Spring `@Transactional` alone.

A more reliable pattern:

1. Inside the DB transaction, update the product and insert `ProductChanged(rev54)` into an outbox table.
2. Commit.
3. Workers claim outbox events with leases/retries.
4. Workers perform version-aware Redis/Caffeine invalidation/publication and confirm origin-readiness.
5. Workers issue purge-by-tag/URL calls via a provider adapter.
6. Workers record accepted/completed outcomes per provider semantics.
7. Alert and reconcile when jobs fail or staleness exceeds SLO.

```mermaid
flowchart TD
    T["DB transaction"] --> U["Update product rev54"]
    T --> E["Insert outbox ProductChanged rev54"]
    U --> K["Commit"]
    E --> K
    K --> W["Idempotent worker"]
    W --> R["Origin L1/L2 invalidation + revision fencing"]
    R --> P["CDN purge URL/tag"]
    P --> V["Visibility probe / reconcile"]
    V --> M["Record metrics and status"]
```

**Outbox limitation:** atomicity spans only the DB update and outbox row. Redis invalidation, purge calls, PoP propagation, and browser refreshes remain downstream steps capable of failing, duplicating, and reordering.

## 19. Idempotency, Out-of-Order Events, and Generation Fencing

Example:

```text
DB COMMIT rev54
DB COMMIT rev55
Worker B processes rev55 first
Worker A processes rev54 late
```

If A runs an unconditional `SET` for rev54 after B published rev55, Redis regresses and post-purge CDN refills load wrong data.

Requirements:

- Monotonic source revision per aggregate or generation/incarnation ID.
- Cached values store source revision and schema version.
- Atomic version-aware Redis updates; reject lower revisions.
- Protection when keys are evicted/`DEL`ed while old loaders remain alive (revision floors/versioned keys).
- L1/L2 read paths reject revisions below minimum floors when business demands.
- ETags generated from current representations, never stale revisions.
- Every purge carries an `operationId` for deduplication/batching and idempotent retries.

A duplicate purge rarely breaks correctness yet lowers hit rates and raises origin QPS. Deduplication cuts cost, while **revision fencing protects data integrity**.

## 20. One DB Update Affects Multiple HTTP Representations

Product `p17` can appear in:

```text
/public/products/p17
/public/categories/laptops?page=1
/public/search?q=ultrabook
/public/sellers/s7/items
/public/home/trending
```

Backend Redis keys and Caffeine entries may also back these views. Purging only the detail URL leaves category/search/home stale.

### Dependency Strategy

- Product details tagged by product.
- Category pages tagged by category or projection version.
- Search results—whose full dependencies are hard to enumerate—can use index generations, short TTLs, and controlled invalidation.
- Homepages tagged by slot/content campaign.
- One change can purge multiple tags, yet **avoid** an overly broad global tag on every product edit.
- Events must carry enough tenant/scope/category/revision data to derive tags/keys.
- Never leak PII or credentials into public tag headers.

### Suggested Table

| Representation | Suggested dependency | Invalidation method |
| --- | --- | --- |
| Product p17 | `product:p17` | Purge detail tag/URL |
| Category laptops | `category:laptops`, `index:rev` | Tag or generation |
| Seller listing | `seller:s7` | Tag or tight TTL |
| Search results | `search-index-generation` | Version/pointer/short TTL |
| Public site configuration | `config:rev129` | Immutable version URL + current pointer |

**The dependency graph is an application responsibility.** CDNs cannot deduce from a DB row update which URLs to purge unless you supply the dependency metadata.

## 21. Overly Broad and Overly Narrow Tags Both Cause Problems

A tag like `all-products` is easy to purge, yet every price edit wipes the entire catalog and triggers thousands of edge misses.

A tag `product:p17` covers only detail pages unless list pages also carry it or reference other dependencies. Pick granularity by measuring:

- Average representations invalidated per update.
- Post-purge requests/s hitting origin.
- Complexity and completeness of the dependency graph.
- Tag-per-object and purge-call quotas.
- Source update frequency and bursts.
- Freshness requirements per page type.
- Stale error rates from missed tags.

You can attach flat projection tags even if the provider lacks tag hierarchies:

```text
catalog:global
category:laptops
seller:s7
product:p17
```

An HTML page can carry multiple tags, or a service maps events → tags. Normalize tag formats, version schemas, and test for collisions.

## 22. CDN Purge APIs Are Vendor-Specific

Illustrative **internal invalidation adapter**, not a universal CDN endpoint:

```http
POST /internal/cdn-purge/jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <service-credential>

{
  "operationId": "product-p17-rev55",
  "scope": "public-catalog",
  "mode": "tag",
  "tags": ["product:p17", "category:laptops"],
  "minimumRevision": 55
}
```

The adapter should:

1. Validate callers, zones, domains, and tags/URLs against allowlists.
2. Normalize URLs/queries identically to real CDN cache keys.
3. Call provider APIs using tokens from a secret manager.
4. Distinguish HTTP accepted vs. propagation completed if job tracking exists.
5. Enforce retry budgets, backoff+jitter, rate limits, and circuit breakers.
6. Batch purges within limits to avoid exploding job counts during write bursts.
7. Deduplicate `operationId` to skip redundant purges.
8. Emit metrics/traces without logging secrets, raw PII, or user access tokens.
9. Run visibility probes verifying actual returned values.
10. Never fall back to `purge-all` on a malformed tag name.

**Transport-level purge API success does not prove the CDN serves the new source revision.**

## 23. Java Worker Pseudocode: Execution Invariants

```java
public record ProductChanged(
    String tenantId,
    String productId,
    long sourceRevision,
    String eventId
) {}

public interface CdnInvalidationPort {
    void purgeTags(String operationId, List<String> tags);
}

public final class ProductCdnInvalidationWorker {
    private final OriginCacheCoordinator origin;
    private final CdnInvalidationPort cdn;
    private final OutboxStore outbox;

    public void handle(OutboxMessage message) {
        ProductChanged event = parseEvent(message);

        // Block old loaders and mark origin ready only when invariants hold.
        origin.ensurePublishedOrInvalidated(event);

        // Send via provider adapter with quotas, deadlines, and idempotency.
        cdn.purgeTags(event.eventId(), origin.tagsFor(event));

        // Mark handled per agreed delivery semantics.
        outbox.markHandled(message.id());
    }
}
```

This is **architectural pseudocode**: classes/interfaces/methods are application-defined and require imports/config, retry/leases, transaction state, and crash recovery.

### What Does "Origin Ready" Mean?

- Redis invalidation succeeded and subsequent DB loaders are guaranteed to read a valid version; **or**
- Read paths enforce reliable `minimumRevision`/generation guards; **or**
- Versioned representations are published immutably at a new URL before pointers switch.

If a worker merely "broadcasts invalidation to 12 JVMs" without knowing they processed it, origin is not yet ready. A lagging L1 or late loader can still return stale data.

## 24. Spring Boot: Public Versioned Resource Endpoint

For public snapshots immutable per revision:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicConfigController {
    private final PublicConfigSource source;

    public PublicConfigController(PublicConfigSource source) {
        this.source = source;
    }

    @GetMapping("/public/config/{revision}")
    public ResponseEntity<ConfigSnapshot> byRevision(
            @PathVariable long revision) {
        ConfigSnapshot snapshot =
            source.loadImmutableSnapshot(revision);

        return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofDays(365))
                    .cachePublic()
                    .immutable())
            .eTag("\"config-rev-" + revision + "\"")
            .body(snapshot);
    }
}
```

`PublicConfigSource`/`ConfigSnapshot` are application types. Verify APIs against your Spring Framework version; production needs 404 policies, auth/public classification, serializer/content variants, and source timeouts.

**Requirement:** `/public/config/128` must always return the same representation, never querying "latest config" and returning revision 129 under URL 128. If content also varies by locale/tenant, put those in the URL/key or add `Vary` with proper private/public classification.

## 25. Current Pointer: Where Clients Learn New Versions

You can structure:

```text
/public/config/current
/public/config/128
/public/config/129
```

Response for the current pointer:

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "config-pointer-129"
Content-Type: application/json

{"revision":129,"url":"/public/config/129"}
```

Browsers can store the pointer yet must revalidate before reuse. Upon receiving revision 129, they fetch the new URL; rev128 may linger safely in browser/CDN caches.

If `current` had a 10-minute CDN TTL, clients wouldn't learn about the new revision for 10 minutes despite the versioned snapshot URLs. **A new URL does not "push" itself to users.**

### Notes

- Publish the pointer **only after the new revision artifact is ready**.
- Pointer ETag changes whenever the mapping changes.
- Rolling back the pointer does not require deleting the newer version immediately.
- Explicit CDN purges on pointer URLs/tags may be needed for tight update deadlines.
- If pointers hold tenant-private configs, never default to public caching.
- Event/order generations must prevent old workers from regressing pointers.

## 26. Static Assets: Manifests and Safe Release Workflows

A build manifest might look like:

```json
{
  "buildId": "451",
  "entry": "/assets/app.a3fbc121.js",
  "styles": ["/assets/app.91d33fb2.css"],
  "chunks": {
    "checkout": "/assets/checkout.09ce46de.js",
    "catalog": "/assets/catalog.c77d5318.js"
  }
}
```

Workflow:

1. Deterministic build using lockfiles/pipelines.
2. Attach content hashes (or build IDs with strict immutability controls).
3. Upload all new JS/CSS/chunks/icons first.
4. Verify HTTP `200`, bytes, `Content-Type`, and cache headers on all new URLs.
5. Publish HTML/manifest pointing to the new hashed assets.
6. Purge or force revalidation on **HTML/manifest**, never purging every hashed asset.
7. Canary and watch JS errors, 404s, edge hit/miss, and origin QPS.
8. Retain old assets for rollback/older clients; clean up per retention policy.
9. On rollback, point HTML back to the old build without deleting the new build immediately.

**Never release new HTML before all referenced assets are reachable**, because an edge MISS on a new JS file can cache a `404` and break early visitors.

## 27. Dynamic APIs: Combining CDN and Redis/Caffeine Revisions

Example:

```text
GET /public/products/p17
  CDN -> Spring Boot
          Caffeine L1 -> Redis L2 -> DB
  HTTP 200, ETag "p17-rev56", body.sourceRevision=56
```

Committing DB rev57 requires:

- Source read paths enforce minimum revision 57 when business demands.
- L1/L2 invalidate or conditionally publish rev57.
- CDN purges URL/tag or waits out an acceptable freshness window.
- Origin never returns `304` for ETag rev56 once the representation changed.
- Edge probes/metrics verify rev57 is actually served across routes/PoPs.

Read-guard **pseudocode**:

```java
ProductSnapshot readWithFloor(ProductKey key, long minRevision) {
    ProductSnapshot a = caffeine.getIfPresent(key);
    if (acceptable(a, key, minRevision)) return a;

    ProductSnapshot b = redis.find(key);
    if (acceptable(b, key, minRevision)) return b;

    try (SourcePermit permit = sourceBudget.acquireOrReject()) {
        ProductSnapshot fresh = db.loadAtLeastRevision(key, minRevision);
        publishIfRevisionCurrent(key, fresh);
        return fresh;
    }
}
```

This is not a complete framework API: handle MISS/ERROR/NEGATIVE_HIT, deadlines, tenant auth, loader races, and revision floors when keys do not exist.

## 28. Never Apply Versioned URLs Mechanically to Every Resource

| Resource type | Suitable starting strategy |
| --- | --- |
| Fingerprinted JS/CSS | Content-hash URL + long TTL/`immutable` |
| Versioned static images | Hashed URL or immutable upload path |
| HTML shell | `no-cache` + ETag / targeted purge |
| Public config snapshots | Versioned URL + current pointer |
| Continuously updated product details | Fixed URL + ETag/TTL/purge |
| Category/search listings | Tags/generation + TTL |
| Accounts/permissions | `private`/`no-store`, no arbitrary shared cache |
| Checkout amounts | Source-authoritative, never stale CDN decisions |

An API changing on every DB write would spawn endless versioned URLs. If clients still have to poll a current-version endpoint every time, the cost hasn't vanished. Conversely, keeping one URL and appending `?v=now()` per request destroys cache hits—and CDNs stripping queries break versioning anyway.

**Choose versioned URLs when resources are genuinely immutable and clients have a reliable way to discover new pointers.** Choose purges/validation for resources with stable identities and mutable representations.

## 29. Cache-Control and CDN Stale Behavior After Invalidation

A response might emit:

```http
Cache-Control: public, max-age=20, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-rev57"
```

For shared CDNs, `s-maxage=120` can set a 120s freshness lifetime when eligible. After expiry, `stale-while-revalidate=30` lets caches serve stale inside that window while running background revalidation, **if CDN-supported and unforbidden**.

### After Soft Purge

Soft purge marks items stale **ahead of TTL**. Whether the cache serves stale or waits on origin depends on provider config, directives, origin health, and soft-purge semantics. There is no universal "soft purge always serves stale for 30s" rule across all CDNs.

### After Hard Purge

Once mappings are evicted, caches retain no old body for stale fallback or `304` reuse on that mapping. Multi-edge refills spike origin load.

### must-revalidate / no-cache

- `no-cache`: never reuse stored responses without successful revalidation.
- `must-revalidate`: never reuse stale responses without successful revalidation.
- `stale-while-revalidate` and `stale-if-error`: stale extensions under specific conditions; never assume they override strict anti-stale directives.
- `no-store`: never stored in HTTP caches, so purges normally do not apply to compliant responses.

**Align stale policies with business rules and test on the actual CDN**, instead of piling up directives "just in case."

## 30. Negative Response Caching: 404s Can Also Be Stored

A newly created entity:

```text
t0 CDN caches GET /public/products/new -> 404.
t1 DB COMMITs product new rev1.
t2 Origin returns 200 rev1.
t3 CDN still considers cached 404 fresh (if policy permits).
t4 Users see 404 even though DB has the record.
```

Some `404` responses can be cached explicitly or heuristically when eligible. Never design purges solely for `200` responses.

### Questions to Ask

- Do routes have explicit negative-cache policies or rely on defaults?
- Does the CDN apply dedicated edge TTLs to `404`/`410`/`5xx`?
- On CREATE/RESTORE, do events purge affected URLs/tags?
- On DELETE, are cached `200` listings/details invalidated?
- Do negative `404`s carry tenant/permission context?
- Could DB timeouts turn into `404`s and get falsely cached?
- Do browsers receive proper `Cache-Control` on error responses?

For new asset URLs, publishing HTML before uploading assets can make CDNs cache `404`s for the assets, delaying visibility even after upload. **Upload assets → publish HTML** prevents this.

## 31. DELETE, RESTORE, and Resource Incarnation

A product API may undergo:

```text
rev8:  product p17 exists.
rev9:  product p17 is DELETEd.
rev10: product p17 is RESTOREd or recreated.
```

If the cache key is only `product:p17` and a lagging loader holds rev8, it can write rev8 back after rev9 deleted it. If DELETE only runs `DEL` in Redis, Redis retains no marker saying rev9 is the minimum revision.

Consider:

- Tombstones or generation tokens retained longer than load/retry windows.
- Resource incarnation IDs whenever revisions reset on recreate.
- Conditional Redis/cache writes checking revision/generation.
- Post-commit invalidation across detail, listing, search, and cached `404`s.
- CDN tag/URL purges on both DELETE and RESTORE events.
- Never letting edges serve old `200`s when DELETE affects privacy/access.
- For sensitive resources, `no-store`/authoritative validation instead of `stale-if-error`.

**A clean purge still fails if origin revives rev8 from an old loader.** That is why invalidation must pair with version fencing.

## 32. CDN Purge Propagation: Eventual Consistency Across PoPs

CDNs operate many Points of Presence (PoPs), regional caches, shield layers, and internal queues.

```text
Purge accepted at t0.
PoP A applied at t0+0.1s.
PoP B applied at t0+1.8s.
Shield C processed at t0+3.4s.
Browser D still holds fresh private cache until its own policy triggers revalidation.
```

These timings **are purely illustrative**, not SLAs for any vendor.

A purge involves:

- Network acceptance time.
- Job queueing time.
- Edge propagation time.
- Refill/revalidation time.
- Time until the **new source revision is actually served**.

Never equate HTTP `200 OK`/`202 Accepted` from a purge API with completion latency if the vendor returns an asynchronous job ID. Never infer global edge freshness from one GET in your local region.

### Realistic SLO

Example: "99.9% of public catalog updates become visible across a defined set of PoPs within 20 seconds after DB commit, subject to documented data classification and failure policies."

Measure actual source revisions in responses rather than only checking `Age` headers or purge job status.

## 33. Multi-CDN and Origin Shield: Multiple Layers Need Policy

An architecture might be:

```text
Browser -> CDN A or CDN B
        -> regional shield
        -> reverse proxy
        -> Spring Boot origin
        -> Caffeine L1 / Redis L2 / DB
```

If traffic shifts between CDN A and B while purging only A, CDN B keeps stale copies. If a shield caches under different rules than edges, edge misses pull old revisions from the shield.

To prevent divergence:

1. All CDNs share compatible cache-key schemas and response policies.
2. Invalidation workers target all active providers/zones.
3. Track purge state independently per provider.
4. Versioned assets are uploaded and reachable across **all origin buckets/CDNs** before HTML points to them.
5. Handle recovery when one provider's API is unreachable.
6. Run read probes across every route/provider.
7. Never shift traffic weights before verifying schema/version readiness.

**Multi-CDN boosts redundancy yet multiplies cache copies and invalidation paths.**

## 34. Quotas, Rate Limits, and Batch Purges

CDN purge APIs impose limits by API key, zone, URLs/tags per batch, or requests/minute. Limits vary by vendor, tier, and time—verify against your live contract.

If an app updates 2,000 products/s and each update fires 5 purge calls:

\[
Q_{\text{purge-attempt}}=2,000\times5=10,000/s
\]

This generates unnecessary load, rate-limit errors, and backlogs even when origin is healthy.

### Throttling Techniques

- Deduplicate `operationId` and collapse consecutive updates with rising revisions on the same product.
- Coalesce multiple updates sharing dependency tags within a short window if freshness SLO allows.
- Batch within provider quota/size limits.
- Rate-limit per zone/provider with bounded queues.
- Retry only retryable errors using exponential backoff with jitter.
- Prioritize correctness-critical invalidations over marketing content if policy allows.
- Monitor queue age and deadlines; alarm/escalate overdue jobs instead of silently dropping events.
- Never fall back to purge-all whenever an API returns rate-limit errors.

**Coalescing also needs revision guards:** keeping only the newest event must still preserve all dependencies/affected URLs from intermediate events.

## 35. Purge-All Can Trigger a Cache Avalanche

Suppose:

- Traffic to CDN: 40,000 GET/s.
- Normal edge hit rate: 95%, leaving ~2,000/s at origin.
- After purge-all, edge hit rate temporarily drops to 30% for 10 seconds.
- Source DB has a limited refill budget.

Origin QPS jumps:

\[
Q_{\text{origin,normal}}
=40,000(1-0.95)=2,000/s
\]

\[
Q_{\text{origin,after-purge}}
=40,000(1-0.30)=28,000/s
\]

Origin request rate jumps **14x**. If origin Redis L2 also misses from simultaneous invalidation, the DB faces up to ~28,000/s instead of baseline—a severe cache avalanche.

### Safeguards

- Purge precisely by URL/tag, avoiding global purges unless necessary.
- Enable CDN origin shield/request collapsing if supported.
- Budgeted prewarming for hot URLs.
- Keep valid Caffeine L1/Redis L2 or use version-aware refills.
- Per-key single-flight and global DB bulkheads/source QPS caps.
- TTL jitter where appropriate to stagger expirations.
- Retry limits, circuit breakers, load shedding.
- Soft purge/stale fallback only where domain-permitted.

**Never try to "fix staleness" by wiping caches globally repeatedly.** Simultaneous cold misses spike p99 and error rates.

## 36. Cutting Purges Using Versioned Resources

If a frontend deploy produces 2,000 asset files, purging every asset URL via API on every deploy is unnecessary when all URLs are content-addressed and immutable.

Instead of:

```text
Purge /assets/app.js
Purge /assets/vendor.js
Purge /assets/style.css
...
```

emit:

```text
/assets/app.9f8d.js
/assets/vendor.b771.js
/assets/style.aa23.css
```

and refresh/purge only:

```text
/index.html
/asset-manifest.json
```

With 2,000 immutable assets and manifests in two logical URLs, invalidation drops from thousands of URLs to a couple of pointers while preserving high hit rates on both old and new assets.

**Changing URLs does not automatically switch HTML shells.** Pointer URLs still need short TTLs/revalidation/targeted purges; never skip that part.

### Trade-Offs of Versioning

- Storage retains multiple generations.
- First fetch to each new URL misses at the CDN.
- Build pipelines must never emit identical filenames with differing bytes.
- Retention/rollback and dependency graphs require management.
- HTML manifests must remain readable under frontend offline/Service Worker modes if used.

## 37. Security: Purge APIs Are High-Privilege Surfaces

An internal CDN purge endpoint can cause denial of service if abused:

- Purging an entire zone subjects origin to a miss storm.
- Purging other users' resources destroys hit rates or leaks activity.
- Accepting arbitrary URLs can trigger proxy routing bugs or SSRF in custom adapters.
- Unnormalized tags can wipe unintended data groups.
- Leaked purge credentials let attackers disrupt multiple domains.

### Protection Required

1. Scope credentials per zone/provider with least privilege.
2. Restrict purge-all permissions separately, never granting them to routine workers.
3. Allowlist hostnames, paths, and tag schemas.
4. Validate/normalize URLs; never fetch arbitrary user-supplied URLs.
5. Audit-log `operationId`, scope, actor/service, and affected object counts if reported.
6. Rate-limit/bulkhead invalidation requests.
7. Rotate secrets and never log tokens.
8. Alert on purge-all or abnormal purge volumes.
9. Require human review for broad purges.
10. Never expose a webhook or public API as an unauthenticated direct purge endpoint.

**Even a cache holding zero sensitive data can be weaponized for overload via repeated purges.**

## 38. Vary, Authorization, Cookie, and Cache Poisoning

A personalized response:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Set-Cookie: session=...
Content-Type: application/json

{"userId":"A","role":"admin"}
```

is dangerous if the CDN stores and serves it to other users. `Cookie` or `Set-Cookie` does not guarantee shared caches refuse storage; explicit public directives, edge rules, or custom keys can override assumptions.

For private data:

```http
Cache-Control: no-store
```

or `private` when browser private caching is explicitly approved.

### Cache Poisoning When Keys Omit Inputs

Origin builds links from `X-Forwarded-Host` or `locale` queries while the CDN omits that input from its cache key. A request with a malicious or mismatched variant poisons the CDN entry for subsequent visitors.

Solutions:

- Trusted proxy header handling and canonical host allowlists.
- Cache keys include every input affecting public representations.
- Audit `Vary` and edge config together.
- Test across two users/tenants/locales.
- Never public-cache responses differing by auth/permissions.
- Never just purge after cache poisoning: **fix the key/response policy** so it cannot recur.

### If Data Was Already Shared-Cached by Mistake

When exposure is suspected, immediately halt shared reuse, execute targeted purges as supported, audit access logs, and initiate security incident response. CDN purges cannot delete copies already delivered to clients or logs.

## 39. Checking with curl: Know Which Layer You Are Measuring

Testing a public response through a CDN:

```bash
curl -sS -D - -o /dev/null \
  "https://shop.example.com/public/products/p17"

curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "product-p17-rev57"' \
  "https://shop.example.com/public/products/p17"

curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  "https://shop.example.com/public/products/p17"
```

Observe:

- HTTP status `200`/`304`.
- `Cache-Control`: `max-age`/`s-maxage`/`no-cache`.
- `ETag`, `Date`, `Age`, `Vary`.
- CDN-specific `HIT/MISS/REVALIDATED/BYPASS` indicators if emitted.
- Origin public revision headers if exposed for testing.
- Confirm traffic actually routes through the CDN rather than bypassing straight to origin.

**Important:** `curl` by default **does not maintain a browser HTTP cache across runs**. Two consecutive `curl` runs do not prove browser hits, yet reveal CDN behavior and conditional responses. To test browsers, use DevTools or cache-capable automation, toggling "Disable cache" intentionally per test.

### Before and After Purge

1. Issue GET so the CDN caches the URL; record ETag/Age/body revision.
2. Update source to revision `R` in staging.
3. Confirm CDN-bypassed origin already serves `R`.
4. Trigger purge job and save `operationId`/job status.
5. Issue GETs through the CDN from multiple probe points if available.
6. Assert revisions below `R` stop appearing within the SLA window.
7. Check post-purge hit rates and source QPS.
8. Never run purge-all tests against production zones.

## 40. Deterministic Testing: Never Use sleep to Measure Propagation

A test like this is flaky:

```text
Update DB rev58
sleep(100ms)
GET CDN
assert rev58
```

because propagation, outbox delivery, edge refills, and network transit have no guaranteed 100 ms bound.

### Better Test Structure

- **Invalidation planner unit test:** `ProductChanged(rev58)` produces exact tags/URLs with tenant and variant scopes.
- **Outbox integration test:** DB `UPDATE` and event share one commit; rollbacks commit no events.
- **Worker idempotency:** duplicate delivery neither downgrades Redis nor triggers purge storms.
- **Out-of-order events:** rev59 handled before rev58; source/cache revision never regresses.
- **Origin readiness:** post-purge CDN refills see at least the minimum revision or fail per policy.
- **Cached 404 CREATE:** 404 cached before CREATE; post-CREATE invalidation returns 200 properly.
- **HTML-before-assets guard:** manifests publish only when all referenced assets exist.
- **Rollback:** HTML/manifest reverts to old build while both old and new assets remain accessible.
- **Provider failures:** purge API timeouts/429/5xx; worker retries with bounded queue and keeps event.
- **Edge propagation:** measured against published windows/SLAs rather than arbitrary ms assertions.
- **Security variants:** two users/tenants/locales never receive mixed responses.
- **Cache avalanche:** batch/broad purges simulated under bounded source capacity.

For loader vs. DB write races, use `CountDownLatch`/controlled `Future`s to pause the rev58 loader, commit rev59, then release the loader and assert revisions never regress.

### Meaningful Definition of Pass

An **HTTP 200 purge test** is not enough. Verify:

- Invalidation targets the full scope.
- Origin meets minimum source revision.
- CDN reloads the right representation.
- API stays within source load/latency budgets.
- All failure paths retain or report events for retry/reconciliation.

## 41. Measuring "Purged" Differs from Measuring "Fresh"

At least three metric groups exist:

| Group | Examples | Interpretation |
| --- | --- | --- |
| **Control plane** | Purge requests/accepted/completed/failed; provider job queue age | Is the invalidation control plane healthy? |
| **Data plane** | CDN HIT/MISS/BYPASS, `Age`, `304`, origin fetches, response bytes | Which path served the response? |
| **Business freshness** | Source commit → response revision visibility, stale-served age, mismatches | Are users receiving fresh business data? |

Suggested metrics:

- `cdn_purge_requested_total`, `cdn_purge_failed_total` by scope/mode.
- `cdn_purge_api_latency_seconds`; retry/rate-limit counters.
- `cdn_purge_outbox_age_seconds` and backlog size.
- `cdn_propagation_seconds` where measurable from provider/probes.
- `cdn_http_hit_ratio` and origin request rate.
- `cdn_304_revalidation_total` / response body bytes.
- `cdn_response_source_revision` on controlled probes (avoid high-cardinality labels).
- `source_commit_to_visible_seconds` by region/cache group.
- `cache_origin_stale_rejected_total`.
- `redis_l2_hit_ratio`, `caffeine_l1_hit_ratio` (conditional).
- `db_fallback_qps`, DB pool wait/timeout, API p95/p99.

**Never use `Age` as the sole measure of post-DB-commit staleness.** An edge response with `Age=0` can still hold an old revision if origin returned a stale value that the CDN just cached.

### Low-Cardinality Labels

Use cache group, route template, invalidation mode, provider, zone class, and outcome. Never put raw cache keys, emails/user IDs, tokens, or millions of product IDs into metric labels.

## 42. Cost Math: From Hit Rate to Origin QPS

A site has:

- 25,000 GET/s through CDN.
- Normal edge HIT rate: 96%.
- Redis L2 HIT rate: 90% on requests reaching origin.
- A batch invalidation drops edge HIT rate to 40% for 30 seconds.
- DB handles at most 2,000 additional source reads/s during incidents.

Normal state:

\[
Q_{\text{origin}}=25,000(1-0.96)=1,000/s
\]

\[
Q_{\text{DB}}=1,000(1-0.90)=100/s
\]

After batch invalidation:

\[
Q_{\text{origin,batch}}=25,000(1-0.40)=15,000/s
\]

If Redis L2 keeps 90% HITs:

\[
Q_{\text{DB,batch}}=15,000(1-0.90)=1,500/s
\]

This stays below the 2,000/s **additional budget** in simple terms, yet Spring Boot/Redis CPU and network must still handle 15,000 origin requests/s. If Redis is also cold at a 50% HIT rate:

\[
Q_{\text{DB,both-cold}}=15,000(1-0.50)=7,500/s
\]

Now the DB far exceeds budget. Test **simultaneous CDN purge and L2 misses**, not just warm edge caches.

This simplified model ignores 304s, prefetches, refreshes, per-key contention, and dynamic variants. Production-like benchmarks must use realistic distributions.

## 43. Case Study: Catalog Changes Across Many URLs

Context:

- Product `p17` updates 50 times/day.
- `p17` appears on detail, category, seller listing, and search pages.
- Public API uses Redis L2 and Caffeine L1.
- CDN sets `s-maxage=300` on categories.
- Business expects updates visible within a published time budget.
- Some users have custom price tiers.

### Analysis

1. Public details must never mix custom price tiers into shared cached bodies.
2. Origin cache envelopes carry source revision and schema/tenant/locale.
3. DB commits emit new-revision outbox events.
4. Consumers invalidate/update origin and send CDN purges by product/category tags.
5. Read paths reject old loader results.
6. Search indices have their own lag: purging search before the index updates only re-caches old results.
7. If categories need faster revalidation, consider shorter TTLs or index-generation pointers.
8. Custom price tiers / private responses use `private`/`no-store` or separate routes, never public CDN policies.

### Target Outcomes

- Updates affect only dependent URLs/projections.
- CDN purges never refill from stale Redis.
- Zero cross-user/tenant leaks.
- Outbox/purge failures retry and alert before major SLO breaches.
- DB QPS never spikes unexpectedly during multi-product update bursts.

**The hardest part is usually dependency graphs + publication ordering**, not purge command syntax.

## 44. Case Study: Frontend Deployment and Rollback

SPA build 451 uses:

```text
/index.html -> /assets/app.a3fbc121.js
             /assets/catalog.c77d5318.js
```

Build 452 uses:

```text
/index.html -> /assets/app.6d920f11.js
             /assets/catalog.19ea50bc.js
```

### Safe Release

1. Upload all 452 assets.
2. Verify all new URLs exist and bytes match hashes.
3. Publish HTML 452 and purge/revalidate `/index.html`.
4. Monitor 404s, chunk load errors, and HTTP HIT rates.
5. Retain 451 assets for clients still running HTML 451.

### Rollback

1. Repoint HTML/manifest back to 451.
2. Purge/revalidate HTML/manifest.
3. **Do not delete 452 assets immediately**, as clients running 452 may lazy-load chunks.
4. Track client-version distribution and errors.
5. Clean up generations per defined retention window.

### Easy-to-Miss Bugs

- CDN cached `404` for asset 452 because HTML published before assets.
- Service Worker retained HTML/assets contrary to expected HTTP policies.
- Browser back/forward cache showing old state (not HTTP cache staleness).
- HTML pointing to a deleted old JS chunk URL.
- CDN ignoring query-string cache keys if builds use `?v=452` instead of content-hash paths.

**Versioned assets effectively eliminate asset purges yet still require managing pointers and retention.**

## 45. Comprehensive Exercise

Given:

- CDN receives 30,000 GET/s.
- Normal edge HIT rate: 95%.
- Spring Boot origin uses Caffeine L1 with 75% hit rate on origin requests.
- Redis L2 hits 90% on L1 misses.
- DB safely tolerates 500 additional reads/s.
- CDN tags include `product:p17` and `category:laptops`.
- DB commits product `p17` revision 81 at `t=0`.
- Redis still holds revision 80 until `t=2s`; an L1 pod holds 80 until `t=10s` without version guards.
- CDN tag purge is accepted at `t=1s`.
- 2,000 JS assets use content hashes; HTML shell updates per deploy.

### Questions

1. How many requests/s reach origin normally?
2. How many source loads/s reach DB in an ideal model?
3. If purge runs at `t=1s` and CDN refills at `t=1.5s`, can rev80 get re-cached?
4. Does setting Redis TTL to 1 second fix L1 rev80 and stale CDN re-caching?
5. If edge HIT drops to 30% after a purge-all, what is origin requests/s?
6. Assuming L1/L2 hit rates hold steady, what is DB reads/s then? Does it breach budget?
7. When `p17` appears on a category page, is purging only the product tag enough?
8. Why can an ETag still at `"p17-rev80"` returning `304` after DB commit cause bugs?
9. To deploy 2,000 newly built JS assets, should you purge 2,000 URLs every deploy?
10. If new HTML goes live yet a new chunk returns 404, which deploy step failed?
11. If the purge API returns `202 Accepted`, can you mark the visibility SLO met immediately?
12. If a product page displays user-specific pricing, how must the CDN policy change?

### Solution Hints

**1. Origin QPS:**

\[
30,000(1-0.95)=1,500/s
\]

**2. DB loads across two tiers:**

\[
1,500(1-0.75)(1-0.90)=37.5/s
\]

This is an average under probabilistic hit-rate assumptions, not an integer count in any single second.

**3. Re-caching rev80:** yes. Redis holds rev80 until `t=2s`; origin can also read rev80 from L1 until `t=10s`. CDN purge accepted does not guarantee origin freshness.

**4. Redis TTL:** insufficient. L1 and CDN maintain separate TTLs/versions; source revisions, invalidation ordering, and read guards are needed.

**5. Origin after purge-all:**

\[
30,000(1-0.30)=21,000/s
\]

**6. DB loads if L1/L2 hit rates hold:**

\[
21,000(1-0.75)(1-0.90)=525/s
\]

Compared to baseline 37.5/s, *additional* load ≈487.5/s, right against the **500 additional reads/s** budget; if either tier is cold, it easily breaches. Monitor p99/CPU/network even before DB saturates.

**7. Tags:** uncertain. The category page needs the right dependency tag or a generation/TTL ensuring invalidation.

**8. `304`:** if validators rely on stale origin rev80, the CDN retains the old body despite source rev81.

**9. Assets:** use content-hashed URLs + long TTL/`immutable`, revalidating/purging only HTML/manifest pointers when needed.

**10. Ordering:** upload/verify assets before publishing new HTML; cached `404`s may need targeted invalidation.

**11. `202`:** usually confirms only job acceptance; track vendor completion and real visibility.

**12. Private pricing:** never shared-cache personalized responses; use `private` or `no-store` per contract, split public routes/projections, and check authorization.

## 46. Runbook When the CDN Still Serves Stale Content

When users report DB edits are not live on the page, **never start with purge-all**.

### Step 1 — Verify Source State

1. Verify which revision the DB transaction committed.
2. Check business contract: requires latest, read-your-writes, or bounded staleness?
3. Read/trace origin via a CDN-bypassing path with proper authorization.
4. Compare source revisions in DB, Redis L2, and Caffeine L1 on live pods.
5. Check outbox/event lag, loader races, or DB read-replica lag.

If origin still returns the old revision, purging the CDN only **refills stale content**. Fix the source cause first.

### Step 2 — Verify CDN Cache State

1. Capture exact URL, host, query, normalized cache key, and request headers.
2. Inspect `Cache-Control`, `Age`, `ETag`, `Vary`, and provider HIT/MISS/REVALIDATED status.
3. Identify CDN zone/PoP/origin shield and active CDN providers.
4. Inspect purge `operationId`, API response, job status, and quota/rate-limit errors.
5. Cross-check URL/tag/prefix scope against the response's dependency graph.
6. Check variants such as language, currency, content encoding, or `404` caches.

If a purge job was accepted yet another PoP still returns the old revision, investigate propagation/visibility and vendor support rather than spamming purges blindly.

### Step 3 — Bounded Recovery

1. Shield DB/sources via circuit breakers, source QPS budgets, and single-flight.
2. Fix stale origin sources/ETags and source revision guards.
3. Send targeted purges for exact affected URLs/tags/variants.
4. If broad purges are unavoidable, estimate origin QPS, prepare prewarming/traffic ramping, and approve blast radius.
5. Verify response revisions across multiple routes/PoPs post-purge.
6. If freshness SLO still fails, lower cached TTLs or bypass the CDN **on affected routes only** until stabilized.
7. Never enable `stale-if-error` on stale-prohibited data to mask an incident.
8. Document remediation outcome, stale duration, and affected scope.

### Step 4 — Postmortem

- Was root cause in DB publication, L1/L2, validators, CDN cache keys, purge API, or browsers?
- Was a variant missed during purging?
- Did duplicate/out-of-order events occur?
- Did negative `404` caching or stale-content refills happen?
- Was source capacity sufficient for broad purges?
- Which tests must be added to prevent recurrence?

**"CDN cache cleared" is insufficient for an incident report** without verifying user-visible revisions and privacy boundaries.

## 47. Decision Table: Purge vs. Versioned URL?

| Case | Try first | Reason |
| --- | --- | --- |
| Content-hashed JS/CSS | Immutable URL + long TTL | No need to purge individual assets |
| HTML shell and asset manifest | `no-cache`/ETag + targeted purge | Points to new build |
| Clearly versioned public images | Versioned URL or immutable path | Avoids stale image caching |
| Public API at fixed URL updating from DB | Tag/URL purge + TTL/ETag | Stable identity, changing data |
| Category/search spanning many entities | Dependency tags or generation + TTL | Many URLs affected |
| Public config snapshots | Immutable revision URL + current pointer | Easy rollback and version checks |
| Account/session data | `no-store`/`private` per data policy | No shared caching |
| Revoked access permissions | Authoritative policy, fail closed | Never serve stale |
| Emergency fix for wrong public data | Dependency-targeted purge | Limits blast radius |
| Cache poisoning from tenant-less keys | Halt shared reuse, fix keys/config, purge affected | Purging alone recurs |
| Switching CDNs/zones | Multi-CDN versions/invalidations + probes | Multiple cached copies exist |

One system combines multiple techniques. For example, HTML manifests use ETag/`no-cache`; hashed assets cache long-term; catalogs use purge tags; Redis/Caffeine use revision fencing. **Never enforce one global policy across every HTTP GET.**

## 48. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Purging CDN right on DB commit while origin is stale | CDN re-caches old copy | Origin readiness + revision guards |
| Getting HTTP 202 from purge API and declaring "fresh" | PoPs may not have applied it yet | Track job completion and visibility |
| Purging product detail yet skipping category/search | Stale data in derived views | Dependency tags/generations |
| Purge-all on every update | Origin/DB avalanche | Targeted purges, batching |
| Adding Redis replicas hoping to fix CDN staleness | Replication does not control HTTP caches | Proper HTTP invalidation/TTLs |
| Raising Caffeine/Redis TTLs when CDN p99 degrades | Extends source staleness | Measure bottleneck, enforce source revisions |
| Overwriting bytes at `app.js` with `immutable` | Clients keep broken old code long-term | Content-hashed URLs |
| Publishing HTML before uploading JS chunks | Cached `404`s / broken page loads | Assets first, pointer second |
| Deleting old assets right at deploy | Old clients/lazy loads hit `404` | Retention/rollback policies |
| `?v=build` query while CDN ignores queries | Versioned key has zero effect | Path fingerprints or verify cache keys |
| Appending random timestamps on every request | Hit rate drops near zero | Deterministic content versioning |
| Comparing ETag by product ID without locale/schema | `304` for wrong representation | Output-variant validators |
| Treating `Vary: Cookie` as enough for private data | Leaks possible via CDN config | `no-store`/`private` + security checks |
| Logging purge API tokens | Leaks cache-busting credentials | Secret manager/redaction |
| Non-idempotent worker retries | Purge storms / regressive cache writes | Operation IDs + source revisions |
| Handling DELETE via plain `DEL` without generations | Old loaders resurrect deleted entities | Tombstones/revision fencing |
| Unconditional parallel CDN purge and Redis invalidation | Refill race | Ordered publication/read guards |
| Using SWR/SIE on permissions/checkout | Serves stale against business rules | Fail closed / authoritative source |
| Testing one PoP and claiming global propagation | Unsupported conclusion | Representative probes + provider jobs |
| Running `curl` twice to test browser caching | `curl` keeps no HTTP cache by default | Browser DevTools/integration proxies |
| Never testing cached `404`s | Newly created entities stay `404` | Negative-cache policy + CREATE purges |
| Ignoring post-purge DB QPS | Undetected cache avalanches | Source budgets/metrics |
| Falling back to purge-all on every purge failure | Huge blast radius | Scope-limited retries/escalation |

## 49. Acceptance Checklist for CDN Invalidation and Resource Versioning

### Content Contract and Security

- [ ] Every HTTP route is classified as public, private, sensitive, or transaction-related.
- [ ] Personalized responses never receive unauthorized shared caching.
- [ ] `Authorization`/`Cookie`/`Set-Cookie`/`Vary` tested across two users and tenants.
- [ ] Clear source of truth, revision/generation, and max-staleness contracts exist.
- [ ] HTTP `max-age`/`s-maxage` distinguished from Redis/Caffeine TTLs.
- [ ] `no-cache`, `no-store`, `private`, and `public` applied accurately.
- [ ] SWR/SIE/soft purges used only when domain allows staleness.
- [ ] `ETag`/`Last-Modified`/`304` reflect exact representation variants.

### Purge Plan

- [ ] Exact hostnames, routes, queries, and cache-key rules verified.
- [ ] Behavior of URL purges across `Vary`/variants understood.
- [ ] Tags/surrogate keys or dependency mappings cover all source changes.
- [ ] Narrowest purge scope sufficient for the update chosen.
- [ ] Purge API credentials scoped/rotated and never logged.
- [ ] Workers are idempotent with rate limits, batching, retry/backoff, and bounded queues.
- [ ] Accepted/in-progress/completed states distinguished where provider-supported.
- [ ] Job reconciliation and user-visible source revision verification exist.
- [ ] Broad purges require approval and origin/DB load forecasting.
- [ ] CDN shields, multiple PoPs, and multi-CDN setups accounted for.
- [ ] Fresh browser copies handled via valid policies rather than assuming CDN purges clear browsers.

### Asset Versioning

- [ ] Static assets use deterministic fingerprints/content hashes or immutable build paths.
- [ ] Versioned URLs are never overwritten with differing bytes.
- [ ] Long/immutable `Cache-Control` applies only to genuinely immutable resources.
- [ ] HTML shells and manifests have fast revalidation/targeted purges.
- [ ] Assets uploaded and verified before publishing pointers/HTML.
- [ ] All referenced chunks exist across every active origin/CDN.
- [ ] Retention for old/new artifacts covers rollback and lazy loading.
- [ ] Asset 404s, negative caching, and Service Worker behaviors tested.
- [ ] Query-string versioning verified against real CDN cache keys if used.

### Origin, Redis, and Caffeine

- [ ] DB commits emit outbox events with reliable revisions.
- [ ] Origin read paths enforce minimum revisions when business requires.
- [ ] Caffeine L1/Redis L2 block regressive revision writes from late loaders.
- [ ] CDN purges never run while origin still serves stale copies without read guards.
- [ ] `ETag`/`304` never relies on stale cache entries violating source contracts.
- [ ] CREATE/DELETE/RESTORE handle cached `404`s and old `200` responses.
- [ ] Cache timeouts never masquerade as `MISS`/`NOT_FOUND`.
- [ ] Per-key coalescing and global source load budgets are active.

### Operations and Testing

- [ ] Metrics track purge API/job queues, failures, propagation, and visibility.
- [ ] Dashboards monitor CDN HIT/MISS, `Age`, `304`, origin QPS, Redis/Caffeine hits, DB QPS, and p95/p99.
- [ ] Alerts catch source commit → response freshness breaches exceeding SLO.
- [ ] Duplicate jobs, out-of-order events, and purge API errors tested.
- [ ] Race where purge fires before origin is fresh tested.
- [ ] Multi-PoP/multi-CDN behavior tested within controllable bounds.
- [ ] Broad purges tested under simulated load with circuit breakers/source bulkheads.
- [ ] Canaries, manifest rollbacks, and asset retention tested.
- [ ] Targeted-purge runbooks exist without defaulting to `FLUSHALL` or purge-all.
- [ ] Incident response procedures exist for cache poisoning/cross-user leaks.
- [ ] Architectural decisions, assumptions, limits, and measurement plans documented.

## Conclusion

**CDN invalidation and resource versioning solve two different kinds of change.** Purges/invalidation help when **the same URL** must receive a new representation; versioned/content-hashed URLs excel for **immutable resources**, permitting long caching without purging hordes of assets on every deploy. HTML/manifests or current pointers still need updates/validation so clients learn new versions exist.

In DATA_CACHING, a reliable pipeline connects **DB commits and source revisions**, **outboxes and version-aware invalidation in Caffeine/Redis**, **CDN purges across exact URLs/tags/variants**, **`Cache-Control`/ETags and browser policies**, plus **source-load budgets and propagation measurement**. Coordinated properly, the system cuts latency, bandwidth, and source load while keeping freshness, capacity, privacy, and deploy/rollback risks under control.
