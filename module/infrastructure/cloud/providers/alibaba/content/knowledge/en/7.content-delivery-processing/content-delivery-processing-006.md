# Optimizing Static and Dynamic Content Acceleration

## 1. Why Separate the Two Content Types?

An e-commerce website returns product images, CSS, JavaScript, landing pages, product catalogs, real-time pricing/inventory, and per-user shopping cart data. These differ in **change frequency**, **access permissions**, **shareability**, and **acceptable latency**. Routing every request back to application servers forces distant users to suffer extra round-trips and loads ECS/ALB and databases with repetitive traffic. Conversely, mistakenly caching a shopping cart or newly updated price returns wrong information or leaks private data.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications spanning accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration while ensuring security, scalability, monitoring, and cost control. This lesson in the **Content Delivery and Processing** chapter explains how to select and optimize **Alibaba Cloud CDN, Dynamic Content Delivery Network (DCDN), and Edge Security Acceleration (ESA)** according to content characteristics, paired with OSS, ALB/ECS, or backend APIs.

After this lesson, learners will be able to:

- Distinguish **static**, **shareable dynamic**, and **personalized dynamic** content; identify which requests are safe to cache.
- Explain the **client → edge point of presence (POP) → origin** flow and the difference between cache acceleration and dynamic route/transport acceleration.
- Design TTLs, `Cache-Control`, `ETag`, cache keys, purge/prefetch, and resource versioning strategies.
- Configure image/CSS/JS delivery from OSS and Spring Boot API routing via ALB/ECS through the edge without caching sensitive data.
- Measure latency, TTFB, cache hit ratio, byte hit ratio, origin load, errors, and costs before/after optimization.
- Plan rollouts, testing, and troubleshooting for wrong caches, stale content, origin failures, or cost spikes.

## 2. Classify Content by Characteristics, Not Just File Extensions

| Type | Examples | Cacheable at Edge? | Typical Strategy |
|---|---|---|---|
**Static, versioned** | `/assets/app.a1b2c3.js`, hashed images | Yes, if public and immutable | Long TTL, hashed filenames, cache at browser and POP |
**Static, mutable at same name** | `/logo.png`, `/manual.pdf` | Yes, with freshness policy | Appropriate TTL, purge on publication |
**Dynamic public, rarely changing** | Product catalog, recent articles | Conditionally, if response is identical across clients | Short TTL, accurate key, proactive invalidation on update |
**Dynamic by region/language** | Country pricing, localized content | Yes if cache partitioning is accurate and public | Cache key includes trusted variant, short TTL |
**Dynamic per user** | Profile, cart, order history | **Do not share-cache** by default | Bypass edge cache, `Cache-Control: private/no-store` as required |
**Transactional / state-mutating** | `POST /orders`, checkout, password change | Do not share-cache responses by default | Go to origin, authenticate, idempotency, replay protection |
**Streaming / WebSocket / gRPC** | Live chat, notification streams | Not handled via standard HTTP file caching | Persistent connections / transport optimization if supported |

**Static** does not mean **never changes**. A JavaScript bundle can change on every deploy and still be static. **Dynamic** does not mean **never cacheable**: a catalog page rendered from a database with identical output for millions of users can still be short-cached if business rules permit.

The first question to answer is: **"Does this response contain personalized data or depend on access permissions?"** If yes, bypass shared caches by default until proven otherwise with strict cache-key and authorization bindings.

## 3. Content Delivery Architecture on Alibaba Cloud

### 3.1. Dual-Origin Model: OSS and Dynamic Backend

```mermaid
flowchart TB
    USERS["Web / mobile users across regions"]
    DNS["DNS: static.example.com / api.example.com"]
    EDGE["CDN / DCDN / ESA edge POPs"]
    CACHE{"Request classification and cache policy"}
    OSS[("OSS bucket: images, CSS, JS, files")]
    ALB["ALB / API entrypoint"]
    APP["Spring Boot on ECS / ACK / SAE"]
    DB[("RDS / cache / queue")]

    USERS --> DNS --> EDGE --> CACHE
    CACHE -- "HIT: public resource" --> USERS
    CACHE -- "MISS: static" --> OSS
    OSS --> CACHE
    CACHE -- "Dynamic / bypass" --> ALB --> APP --> DB
    DB --> APP --> ALB --> CACHE
    CACHE --> USERS
```

The diagram shows **two logical flows**; any individual request follows the matching branch. You may configure two separate domains and products or use ESA/DCDN according to plan features and rules. Never assume every Alibaba Cloud edge product supports identical origin types, protocols, cache keys, and security tiers.

**Static flow:**

1. Client resolves the static delivery hostname; DNS/edge directs the request to an appropriate POP.
2. If the POP holds a valid copy (cache HIT), it serves the file from edge, saving the trip to origin.
3. On MISS or EXPIRED, the POP fetches the object from OSS/origin, caches it per policy, and returns it to the client.
4. Subsequent accesses are served from the POP within the TTL; browsers may also cache locally.

**Dynamic flow:**

1. Client invokes an API whose data varies by user or timestamp.
2. Edge classifies the request as cache bypass or dynamic acceleration.
3. ESA/DCDN (when enabled and supported) selects optimized network paths/connections to the origin; the backend processes and returns fresh data.
4. Edge relays the response to the client without storing it in a shared cache when policy forbids.

### 3.2. Distinguishing Edge, Origin, and Database

| Layer | Responsibility | Do Not Confuse With |
|---|---|---|
Browser cache | Stores resources on user's device per headers | Shared POP cache across users |
Edge POP cache | Serves shareable copies near users | Database or authoritative data source |
Dynamic acceleration | Selects better routes/transport for origin-bound requests | Replicating uncacheable business responses |
OSS origin | Stores static objects and metadata | Server executing transactions/business logic |
ALB + backend | Executes APIs/HTTP, auth, mutable data | POP acting only as relay/policy cache |
RDS/Redis | Transactional source of truth and app cache | Public edge cache |

Never treat CDN/ESA as durable backup storage: POPs can evict entries or drop caches; authoritative origins and backups must always exist.

## 4. Choosing the Right Service: CDN, DCDN, or ESA

### 4.1. Decision Guidance

| Product / Approach | Best Fit When | What to Evaluate |
|---|---|---|
**Alibaba Cloud CDN** | Majority of traffic is cacheable static files from OSS/web servers | TTLs, cache rules, origin pull, bandwidth, purge/prefetch |
**Dynamic Content Delivery Network (DCDN)** | Both static files and dynamic requests need acceleration over optimized routes | Dynamic acceleration, request classification rules, request fees, origin routing |
**Edge Security Acceleration (ESA)** | Need edge acceleration combining caching, dynamic routing, and modern security/rule policies | Service plans, acceleration regions, cache eligibility, rule quotas, WAF/bot/transport features |
**Dedicated CDN for static + direct ALB for API** | Want simpler initial rollout and API serves regions near origin | Distant API clients still see RTT; must operate two hostnames/configs |
**Global Accelerator or moving origin closer** | Network geography/distance is primary bottleneck for uncacheable services | App type, TCP/UDP/HTTP, product support, and cost |

In principle, **standard CDN optimizes static resources via caching**, while **DCDN/ESA add dynamic origin-path optimization** and configurable edge features. ESA integrates caching, origin routing, network optimization, and security rules; never assume every capability exists in every plan or region.

### 4.2. Decision Workflow

```mermaid
flowchart TD
    REQ["A group of requests needs optimization"]
    SAFE{"Can response be shared across all clients with same cache key?"}
    STATIC{"Data changes rarely and has clear freshness tolerance?"}
    CACHE["Cache at POP: TTL + key + invalidation"]
    DYNAMIC["Bypass shared cache; optimize path to origin"]
    GEO{"Distant users suffer high RTT/transport latency?"}
    ESA["Evaluate DCDN / ESA dynamic acceleration"]
    ORIGIN["Optimize backend / DB / ALB and code"]
    REQ --> SAFE
    SAFE -- "Yes" --> STATIC
    STATIC -- "Yes / bounded" --> CACHE
    STATIC -- "No" --> DYNAMIC
    SAFE -- "No" --> DYNAMIC
    DYNAMIC --> GEO
    GEO -- "Yes" --> ESA
    GEO -- "No or unclear" --> ORIGIN
    ESA --> ORIGIN
```

This model does not eliminate application/database caching: a dynamic endpoint may bypass edge caching while still using Redis in the backend whenever consistency and security permit.

## 5. Understanding HIT, MISS, EXPIRED, BYPASS, and Origin Fetch

### 5.1. Lifecycle of a Resource at a POP

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge POP
    participant O as Origin OSS / API
    C->>E: GET /assets/app.a1b2c3.js
    E->>E: Lookup cache key and TTL
    alt Valid copy exists (HIT)
        E-->>C: 200 from cache
    else Missing / expired (MISS or EXPIRED)
        E->>O: GET object, optionally with revalidation conditions
        O-->>E: 200 / 304 depending on context, cache headers
        E->>E: Store or refresh cached copy if allowed
        E-->>C: Response
    end
```

Across Alibaba Cloud products, cache status indicators can display `HIT`, `MISS`, `EXPIRED`, `BYPASS`, or `DYNAMIC` depending on service and logging format:

- **HIT:** POP holds a valid copy and returns it from the edge.
- **MISS:** POP lacks the resource; must query the origin or an upstream cache tier.
- **EXPIRED:** cached copy exceeded its TTL and requires fetching or revalidating.
- **BYPASS:** rule/policy skips caching to fetch the response directly.
- **DYNAMIC:** content classified as dynamic flow, routed to the origin via acceleration mechanisms.

A request can traverse multiple cache tiers (browser, L1 POP, L2 POP). Therefore, "MISS at one POP" does not always mean "the request reached the origin server." Read logs at the corresponding tier before drawing conclusions.

### 5.2. Why Does the HIT Ratio Matter?

Define:

```text
Request cache-hit ratio = HIT requests / total cache-eligible requests
Origin request reduction ≈ total cache-eligible requests - requests reaching origin
```

Illustrative example: one million static downloads with **80% edge HIT** implies at most roughly **200,000 MISS/EXPIRED events** behind the edge cache; actual requests reaching the origin may be lower due to L2 caching and request coalescing, or higher due to prefetch/revalidation. Never apply this formula mechanically to total HTTP traffic, because bypassed dynamic requests are outside the cache-eligible sample.

**Byte hit ratio** differs from request hit ratio: if 90% of small requests HIT while large video files consistently MISS, origin bytes remain high. Track both **request-hit** and **byte-hit**.

## 6. HTTP Caching: Origin Directives vs. Edge Rules

### 6.1. Important Headers

| Header | Typical Meaning | Practical Notes |
|---|---|---|
`Cache-Control: public` | Response may be shared in intermediate caches per HTTP semantics | Use only for truly public data |
`Cache-Control: private` | Intended solely for client private cache, not shared caches | Consider adding `no-store` for sensitive data |
`Cache-Control: no-store` | Compliant caches must not store the response | Fits sensitive info / tokens |
`Cache-Control: no-cache` | May store, but must revalidate before reuse | **Not synonymous** with `no-store` |
`Cache-Control: max-age=300` | Fresh for 300 seconds in applicable HTTP caches | Edge may override per product config |
`Cache-Control: s-maxage=60` | Freshness for shared caches, taking precedence over `max-age` per HTTP | Verify whether edge honors origin TTL |
`Cache-Control: immutable` | Resource will not change during expected lifetime | Use with versioned/hashed filenames |
`ETag` | Representation version validator | Enables `If-None-Match` revalidation |
`Last-Modified` | Resource modification timestamp | Enables `If-Modified-Since` conditional requests |
`Vary` | Declares request headers that affect representation | Not a guarantee the edge keys on all headers automatically |

Directives like `stale-while-revalidate` and `stale-if-error` can improve UX when origins slow down, yet **support varies across CDN/ESA and rules**. Only enable stale serving where business logic tolerates stale data; never use it for account balances, access permissions, or checkout prices requiring strict consistency.

### 6.2. Three Response Examples

**Hashed JS file:**

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "asset-sha256-example"
```

**Public catalog allowing up to one minute of staleness (business assumption):**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=60
ETag: "catalog-revision-184"
```

**Personal shopping cart data:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
```

These responses illustrate **HTTP behavior**—not a default guarantee that Alibaba Cloud CDN/ESA honors every header verbatim. In Alibaba Cloud CDN, **cache expiration rules**, **Honor Origin TTL**, and **Ignore Origin No-Cache Header** have specific precedence orders. Never enable ignoring `no-store` or force-caching personalized APIs.

## 7. Cache Key: Exact Variants, Avoiding Fragmentation and Leaks

The cache key decides which requests may share a stored response. Keys commonly use host, path, and query string; some products support adding specific queries, headers, or cookies. Missing an important dimension **returns wrong content**, while overly granular keys crush cache hit rates.

### 7.1. Common Variants

| URL/Request | Key Considerations | Risk If Misconfigured |
|---|---|---|
`/assets/app.a1b2c3.js` | Host + path; filename hash distinguishes versions | Overwriting same name with long TTL serves stale assets |
`/product/42?ref=ad1` | If `ref` is tracking-only, consider stripping from key | Keeping all `ref` values spawns thousands of identical entries |
`/image/42?w=320&fmt=webp` | Must retain/normalize image params affecting output bytes | Dropping `w`/`fmt` serves wrong size/format |
`/catalog?lang=vi` | Keep locale when response differs | Users receive wrong language |
`/pricing?region=...` | Ensure region is a server/edge-trusted variant | Wrong regional pricing |
`/me` with `Authorization` or session cookie | Bypass shared cache | Cross-user data leakage if cookie/header omitted from key |

### 7.2. Cache Key Design Process

1. Enumerate every dimension that can alter responses: URL, query, headers, cookies, permissions, locale, device type, session.
2. Cache only request groups where you can prove **every client sharing the key is authorized to view the exact same content**.
3. Strip tracking parameters only after confirming they do not alter data, redirects, auth, or URL signatures.
4. Curb unnecessary cardinality: canonicalize queries per supported rules and use hashed filenames.
5. For signed URLs, separate auth parameters from content variants; **never drop signatures from permission validation** just to raise HITs.
6. Test responses across different users/roles/locales before enabling production rules.

**Security warning:** `Vary: Cookie` is not a bulletproof shield across all edge configurations. Verify exactly how Alibaba Cloud CDN/ESA builds cache keys and whether bypass rules match `Cookie` or `Authorization`; private data should route to the origin by default.

## 8. Designing TTL: Freshness, Load Tolerance, and Cost

TTL is a trade-off. Overly short TTLs trigger frequent MISSes; overly long TTLs serve stale content. Choose TTLs based on **change rate** and **staleness impact**, not file extension alone.

| Resource Group | Sample TTL for Discussion | Conditions |
|---|---|---|
Content-hashed JS/CSS | 1 year in browser/POP if supported | New filename per deploy; never overwrite same URL |
Versioned product image URLs | Weeks to months | URL updated whenever image changes |
Logos/files updated at same URL | Hours or days | Purge/revalidate workflow after publishing |
Public catalog | 30–120 seconds | Tolerates slight delay, plus invalidation |
News/articles | Minutes or hours | Depends on editorial frequency |
Checkout prices, final stock checks | 0 in shared cache if real-time accuracy is mandatory | Origin/DB is source of truth |
`/me`, `/orders/{id}`, OTP/tokens | No shared cache | Personal and sensitive data |

These values are **design examples**, not Alibaba Cloud defaults. When setting TTLs, account separately for:

- **Browser TTL:** on-device cache; updating edge rules won't clear fresh browser caches.
- **Edge TTL:** copy at CDN/ESA POPs; may differ from origin `Cache-Control` via rules.
- **Negative cache:** 404/5xx responses may be cached via status-code TTL rules; control to prevent prolonged errors after recovery.
- **Tiered cache:** L1 and L2 have distinct states and fetch behaviors.

For urgent updates, versioned URLs are more reliable than trying to flush every browser and edge cache. For URLs that must stay fixed, run a post-change purge workflow.

## 9. Versioning, Purge, Prefetch, and Avoiding Cache Stampedes

### 9.1. Immutable Assets and Rolling Deploys

Suppose `index.html` references `/assets/app.9d37.js`. The next release builds `/assets/app.a8f0.js`. The old file stays in OSS long enough for clients holding old HTML; the new file has a distinct URL and gets a very long TTL. Meanwhile, `index.html` uses a short TTL or revalidation to point clients to the new asset.

```text
Build A: index.html -> app.9d37.js
Build B: index.html -> app.a8f0.js

Cache policy:
  /assets/*.<hash>.js     -> Long TTL + immutable
  /index.html             -> Short TTL / revalidation
```

Never delete all assets from the prior build while active clients, service workers, or rollback scenarios still need them.

### 9.2. Purge/Invalidate and Prefetch

- **Purge** invalidates or removes cached copies so new requests pull updated content from the origin per product semantics.
- **Prefetch** proactively pulls content into cache to reduce origin load ahead of events or campaigns.
- On **Alibaba Cloud CDN**, current docs note prefetch primarily populates the **L2** cache tier—meaning files are not guaranteed to be warm on **every L1 POP** for immediate first-request HITs.
- Purge/prefetch carry quotas, propagation delays, and URL/directory limits. Prefetching a URL does not substitute for a full release pipeline.

Safe release flow:

1. Upload new assets to OSS/origin and verify read permissions.
2. Verify new URLs, checksums, MIME types, CORS, and TLS.
3. Prefetch critical files if preparing a campaign; monitor task status.
4. Publish HTML/manifest pointing to the new versioned URLs.
5. Purge **same-name** URLs if content had to be replaced in place.
6. Monitor MISS spikes, origin traffic, and 404/5xx errors; roll back links/manifests if needed.

### 9.3. Preventing Stampedes on Simultaneous Expiration

If an ultra-popular video or image expires across POPs during peak traffic, MISSes can slam the origin. Mitigations include **request coalescing where supported**, tiered caching, pre-event prefetch, long TTLs on immutable assets, and staggered invalidations. Never trigger arbitrary site-wide purges right before peak hours.

## 10. Accelerating Dynamic Content When Responses Cannot Be Cached

A request like `GET /api/me` must reach the origin to authenticate and read user-specific data. When clients are far from the data center, latency spans DNS, TCP/TLS handshakes, network transit, backend processing, and response transfer. **Dynamic acceleration** optimizes edge-to-origin transport and routing without storing private responses at POPs.

### 10.1. Latency Sources to Separate

```text
Client-observed response time
  ≈ DNS / connection setup (subject to reuse)
    + client-to-edge transit
    + edge ↔ origin path (when origin fetch is needed)
    + app / database processing time
    + response download time
```

This is an analytical breakdown, not a strictly additive formula for every connection (phases can overlap or be reused).

Dynamic acceleration in DCDN/ESA leverages smart route selection, connection reuse, transport tuning, and supported HTTP/HTTPS optimizations. Still, if an RDS query takes 3 seconds, shaving tens of milliseconds off network transit **will not fix slow SQL**. When profiling latency, break out:

- Client **`TTFB`**: time until first response byte arrives.
- **`origin response time`**: application and upstream processing duration.
- **`edge-to-origin connection/RTT`**: transit overhead between POP and origin.
- **`p95/p99`** segmented by country, ISP, device, and endpoint type.

### 10.2. Rule-Based Static and Dynamic Routing

Per Alibaba Cloud DCDN docs, enabling **Dynamic Acceleration** routes dynamic requests over optimized origin paths while static resources cache at POPs per rules. ESA provides unified rule sets for cache eligibility, TTLs, origins, and network optimizations, allowing **Bypass Cache** rules for APIs requiring fresh responses. Capabilities and rule precedence depend on product, plan, and config.

Illustrative strategy:

| Request Match | Edge Behavior | Reason |
|---|---|---|
`/assets/*` with hashed URLs | Long edge cache TTL | Immutable bytes, high HIT |
`/media/public/*` | Cache by version / cache key | Public images |
`/api/catalog/public` | Short cache when business-approved | Fast delivery across many users |
`/api/me`, `/api/orders/*` | Bypass shared cache, dynamic acceleration | Personalized, private |
`/checkout/*`, `/payment/*` | Bypass cache; strict TLS, auth, integrity | Critical transaction state |
`/socket` or streaming | Check WebSocket/gRPC support, custom timeouts | Long-lived connections, not static files |

Never configure `/api/* -> cache everything` as a "quick optimization." **GET requests can carry private data**; HTTP method alone never guarantees safe caching.

## 11. Dynamic Acceleration and Spring Boot Backend Design

An API architecture model:

```mermaid
flowchart LR
    CLIENT["Mobile/Web"]
    ESA["DCDN/ESA edge: Dynamic Acceleration"]
    ALB["HTTPS ALB"]
    APP1["Spring Boot A"]
    APP2["Spring Boot B"]
    CACHE[("Redis / Tair app cache")]
    RDS[("RDS")]
    CLIENT --> ESA --> ALB
    ALB --> APP1
    ALB --> APP2
    APP1 --> CACHE
    APP2 --> CACHE
    APP1 --> RDS
    APP2 --> RDS
```

### 11.1. Per-Endpoint Cache Policy in Spring Boot

Java Spring Boot example using `ResponseEntity` to prevent browsers and shared caches from storing user info. This illustrates code structure only; production endpoints must enforce real authentication and authorization via Spring Security or equivalent:

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {
    @GetMapping("/api/me")
    public ResponseEntity<Map<String, String>> currentUser() {
        // Illustrative stub; in real apps, read user from authenticated principal.
        Map<String, String> body = Map.of("status", "authenticated-demo");
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

This sample controller **does not by itself guarantee** production security; real endpoints require authentication, data scoping, and error handling. Application headers must also align **consistently with ESA/DCDN rules** so no edge override accidentally caches a private response.

For public catalogs, you can emit `Cache-Control: public` with controlled TTLs and ETags. Before caching, strip all per-user cookies, sessions, or user-specific pricing from responses and plan invalidation for price/stock updates.

### 11.2. The Backend Remains the Latency Bottleneck

Optimize SQL queries and indexes, size connection pools, apply Tair/Redis caching, eliminate N+1 queries, and offload non-synchronous work to queues/events. If p95 degrades with concurrency while CPU/RDS saturate, edge routing will not fix origin capacity. If p95 is only poor from distant geographies while origin latency stays low, dynamic acceleration is worth testing.

## 12. OSS as an Origin for Static Content

**Object Storage Service (OSS)** excels at hosting images, CSS/JS files, documents, processed images, and data exports. When pairing with CDN/ESA, explicitly design origin read permissions, cache TTLs, MIME types, custom domains, and update workflows.

### 12.1. Suggested Object Key Layout

```text
oss://commerce-static/
  assets/releases/2026-11-29/app.a1b2c3.js
  assets/releases/2026-11-29/site.d4e5f6.css
  images/products/42/main.v3.webp
  images/products/42/thumb-320.v3.webp
  docs/public/guide.v2.pdf
```

With hash- or version-named URLs, each update creates a new key, keeping prior versions available for rollback. Object paths above are illustrative only, not actual OSS endpoint URLs.

### 12.2. Origin Access and Bucket Protection

Do not assume a bucket must be `public-read` just because CDN sits in front of it. Check **private origin access / OSS authorization mechanisms** supported by your CDN/ESA service and region, verifying origin request signing, bucket policies, and RAM permissions. If using a public OSS origin directly, accept that users can bypass the CDN and read objects per bucket permissions; evaluate hotlinking and direct-access risks.

Items to verify:

- **Origin hostname and protocol:** verify Host header, HTTPS back-to-origin, SNI, and certificates; misconfigurations commonly yield 403/404/TLS errors.
- **MIME types and `Cache-Control` metadata:** ensure accurate `image/webp`, `application/javascript`, and `text/css` for browsers.
- **CORS:** if frontends live on another origin hostname, allow needed origins/methods/headers; CORS is not authentication.
- **Signed URLs / token auth:** use for private files; bound TTL and scope, and verify caches never serve private files to unauthorized callers.
- **Byte-range requests:** large videos/installers need `Range`/206; verify how your edge and origin cache segments.
- **Lifecycle/cost:** retain older files per policy and clean up safely; OSS object requests and egress also impact costs.

## 13. Images, Video, and Rich Media

### 13.1. Images Offer Huge Optimization Gains

On catalog pages, images typically dominate downloaded bytes. Techniques to cut latency and bytes:

1. Serve multiple target sizes (thumbnail, card, detail) rather than shipping full-size originals scaled down via CSS.
2. Use modern formats like WebP/AVIF when pipelines, browsers, and image processors support them, with fallbacks.
3. Tune compression quality carefully without blurring critical product detail.
4. Keep dimension/format parameters in the cache key so `?width=320` and `?width=1600` never collide.
5. Cache public versioned images long-term; change URLs on content updates.
6. Lazy-load below-the-fold images and preload only critical above-the-fold hero/LCP images.

On-demand image processing in OSS/edge depends on product capabilities and pricing; at high traffic, weigh on-demand processing against pre-generating variants. Allowing arbitrary client-chosen dimensions risks attackers triggering infinite variants, inflating compute costs and fragmenting caches.

### 13.2. Large Videos and Downloads

Large videos/files require attention to **Range requests**, `206 Partial Content`, segment sizes, content types, and byte hit ratio. Avoid prefetching thousands of huge files right before an event if the origin or budget cannot absorb it. For HLS/DASH streaming, manifests update far faster than media segments; set separate TTLs for playlists vs. chunks and never cache live playlists too long.

## 14. TLS, DNS, Protocols, and Origin Paths

Content acceleration is a **connection chain**: client ↔ edge and edge ↔ origin. Breaking TLS or DNS on either hop breaks delivery regardless of perfect cache rules.

### 14.1. Domain Setup

Example:

```text
static.example.com
  -> CNAME to CDN/ESA per assigned target
  -> OSS origin (HTTPS or valid supported mode)

api.example.com
  -> CNAME to DCDN/ESA per assigned target
  -> ALB / Spring Boot origin (HTTPS)
```

These hostnames are examples; production requires authorized DNS, domain ownership verification, and valid certificates. When using service-provided CNAMEs, never hardcode POP IPs or treat origin IPs as permanent public endpoints.

### 14.2. Common Configuration Pitfalls

| Layer | Question | Misconfiguration Symptom |
|---|---|---|
DNS | Does hostname CNAME to the right edge domain? | Clients hit origin directly; edge request count is zero |
TLS client ↔ edge | Does cert match hostname with valid chain? | SSL handshake errors, browser warnings |
TLS edge ↔ origin | Does origin have valid cert/Host/SNI? | 502/525/526 or product-specific SSL errors |
HTTP version | Are HTTP/2, HTTP/3/QUIC enabled on client edge? | Specific networks/devices fail; check fallback |
Connection reuse | Is keep-alive tuned between edge and origin? | Excessive handshakes, high p95 |
Compression | Are Gzip/Brotli enabled where supported? | Oversized JS/CSS/JSON payloads |
Redirects | Any HTTP→HTTPS or canonical host loops? | 301/302 redirect loops |
Origin path rewrite | Do rules preserve required paths and queries? | 404 from origin or broken signatures |

Never assume HTTP/3 is always faster on every network. Measure errors and p95 by ISP/browser and retain fallback protocols. Enabling compression on responses mixing secrets and attacker-controlled inputs requires side-channel assessment; do not enable blindly on every response.

## 15. Securing Cache and Dynamic Acceleration

A fast system that leaks private content to the wrong user is a critical failure. Security must be designed alongside cache keys and origin authentication.

### 15.1. Primary Risks

| Risk | Example | Mitigation |
|---|---|---|
**Shared-cache data leak** | User A's `/api/me` served as HIT to User B | Bypass shared cache, `private/no-store`, test across two accounts |
**Cache poisoning** | Malicious header/query creates poisoned shared entry | Key only validated dimensions; validate Host, headers, and queries |
**Cache deception** | Sensitive URL interpreted as static asset | Base rules on routes and response semantics, not file extensions alone |
**Signed URL bypass** | Private file cached without per-request auth check | Enforce token auth at edge or proper private delivery controls |
**Origin bypass** | Attackers call ECS/OSS directly, skipping WAF/rate limits | Restrict origin access to edge sources per supported features |
**Hotlinking/scraping** | External sites embed public images, spiking egress | Referer policy, token auth, or rate limits as fit |
**Over-broad purge** | Purging whole site right before major sale | RBAC, approvals, selective prefetch, limit blast radius |
**Stale security response** | Access/policy pages served from stale cache | Never cache sensitive responses; invalidate properly |

### 15.2. Security Checklist

- APIs using `Authorization` or session cookies **bypass** cache by default unless proven safe to cache.
- Origins accept traffic only through intended channels via TLS, RAM/bucket policies, secrets, or origin authentication.
- ESA WAF/bot protection/rate limiting (if included in plan) supplements security, never replacing application authorization.
- Trust client IP headers only when emitted by trusted edge proxies; configure trusted proxies in Spring Boot/ALB.
- Log enough to trace requests and rules without logging URL tokens, cookies, sensitive bodies, or origin secrets.
- Maintain a purge/revocation workflow for mistakenly published content; deleting an OSS object does not immediately clear fresh edge copies.

## 16. Measuring Performance: Pinpointing Real Bottlenecks

### 16.1. Minimum Metric Set

| Metric | Where to Measure | Meaning |
|---|---|---|
Edge requests and bandwidth | CDN/ESA analytics | Total traffic reaching POPs |
Request HIT ratio | Edge cache analytics | Share of cache-eligible responses served from cache |
Byte HIT ratio / origin egress | Edge + OSS/ALB | Whether origin bytes actually dropped |
Origin fetch count/rate | Edge/OSS | Cache efficiency and upstream cost |
TTFB p50/p95/p99 | Browser/RUM, multi-region synthetics | User-perceived latency per request type |
Origin time | ALB/APM/Spring Boot | Backend execution time for dynamic requests |
4xx/5xx by origin/cache status | Edge + backend | Separates rule, client, app, and upstream failures |
Cache HIT/MISS/BYPASS by path | Analytics/logs | Spots URLs with fragmentation or cache-leak risks |
TLS/connection errors | Edge, ALB, synthetics | Protocol/certificate problems |
Cost by service | Billing/tags/budgets | CDN/DCDN/ESA, OSS, ALB, transfer, logging |

Some product metrics lack custom path labels. To compare static vs. dynamic cleanly, group endpoints or run synthetic probes on fixed URLs and read metrics at the matching source. Never assume all CDN/ESA logs include backend processing times or user identities.

### 16.2. Empirical Testing

Measure from at least two network locations: near the origin and far from the origin. Compare before and after:

1. Download a public object on cold and warm runs; record HIT/MISS, response headers, and timing.
2. Record results both with browser cache enabled and disabled (browser HITs reduce CDN requests to zero).
3. Test dynamic endpoint `/api/me` across two distinct users to confirm no shared caching.
4. Measure TTFB p50/p95/p99 and error rates by country/ISP under comparable load and time windows.
5. Check origin CPU, RDS p95, and request counts to separate caching benefits from network-path benefits.
6. Track net changes in egress, request, log, and origin overhead costs.

A single `curl` does not prove production p95; gather sufficient samples across multiple time windows.

## 17. HTTP/DNS and Cache Diagnostic Commands

Illustrative examples; replace hostnames with configured domains you are authorized to manage.

```bash
# Check whether hostnames CNAME to the edge
dig CNAME static.example.com +short
dig CNAME api.example.com +short

# Inspect DNS, TLS, response headers, and status code
curl -I -v https://static.example.com/assets/app.a1b2c3.js

# Repeat to inspect cache behavior (curl has no browser cache)
curl -sS -D - -o /dev/null https://static.example.com/assets/app.a1b2c3.js
curl -sS -D - -o /dev/null https://static.example.com/assets/app.a1b2c3.js

# Verify private API emits anti-shared-cache headers
curl -sS -D - -o /dev/null https://api.example.com/api/me

# Measure cumulative timing milestones of a request
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://static.example.com/assets/app.a1b2c3.js
```

Cache-status header names vary across CDN/ESA and configurations; consult the exact product documentation before interpreting. HTTP `200` alone does not prove a HIT—origins return `200` too. To verify caching, check edge metrics/logs or product-emitted cache headers.

### 17.1. Diagnostic Table

| Symptom | Common Cause | First Checks |
|---|---|---|
No edge traffic observed | CNAME missing/wrong, stale DNS cache, hitting origin directly | `dig`, client DNS, hostname |
Low HIT on JS/CSS | Tracking queries in URL, short TTL, `no-store`, low-traffic objects | Cache key, origin headers, edge rules, URL frequency |
Users see stale files | Unexpired browser/edge TTL, incomplete purge, overwritten same URL | URL/version, `Cache-Control`, purge task status |
API returns another user's data | Sensitive response share-cached, key omits auth/cookie | Halt cache rule, purge safely, audit access/logs |
Origin traffic spikes | Simultaneous cache expiration, over-broad purge, bypass config | MISS/EXPIRED rate, purge history, TTL, L1/L2 |
Origin returns 403 to CDN | OSS policy/token/Host header/signature or access permissions | Origin auth, custom domain, request Host |
502/504 at edge | Origin down, TLS/routing/timeouts, network faults | Isolate edge ↔ origin, ALB/health, SNI |
Dynamic TTFB stays high | Slow backend or unoptimized edge-to-origin route | Origin processing time, traces, network p95 |
Small images transfer too many bytes | Unresized images, uncompressed, wrong format | `Content-Length`, `Content-Type`, image variants |
Costs rise despite high HITs | Higher data egress, verbose logs, excess prefetch, billed requests | Billing breakdown by dimension and byte-hit |
Browser CORS errors | Wrong origin/method/header; edge caching mismatched variant | Preflight, `Access-Control-Allow-*`, cache key |

## 18. Costs: Lower Origin Load Does Not Automatically Mean Lower Bills

CDN/ESA introduces an additional billing layer across plans, bandwidth/data transfer, requests, features, rules, logs, or security. OSS still bills storage, requests, and origin egress per schedule; ALB/ECS/RDS continue running. Optimization should measure **total cost per successful transaction or per delivered GB**, rather than staring at edge pricing alone.

| Group | Cost Drivers | Controls |
|---|---|---|
CDN/DCDN/ESA | Edge traffic, requests, plan/features, route acceleration | Classify static/dynamic; enable only needed features |
OSS | Object storage, GETs, origin transfer, lifecycle | High HITs, versioning, lifecycle policies |
Origin API | ALB, ECS/SAE/ACK, CPU, RDS/cache, outbound | Selective bypass, app and DB optimization |
Prefetch/purge | API tasks, origin fetches, processing requests | Warm only needed assets; avoid gratuitous full-site purges |
Media transforms | Image resizing/encoding, numerous variants | Cap sizes/formats; pre-generate if economical |
Security/observability | WAF, log ingestion/retention, metrics, alerts | Tune features/retention to risk level |
Network geography | Cross-region transfer, Internet egress, distant origins | Weigh origin placement against access paths |

Simple illustrative calculation:

```text
1,000,000 similarly sized static requests
80% edge HIT -> ~800,000 requests avoid hitting downstream tiers
Remaining 20% -> ~200,000 MISS/EXPIRED/BYPASS requests in measured scope

However:
  - 80% request-hit does NOT mean 80% origin byte reduction;
  - real origin requests differ due to L2, revalidation, and prefetch;
  - edge charges still apply to cached responses delivered to clients.
```

Never treat point-in-time prices or quotas as constants. Before production launch, check **region, plan, billing terms, feature support, and expected traffic** in Alibaba Cloud Pricing/Billing.

## 19. Verifiable Rollout and Rollback Process

```mermaid
flowchart LR
    INV["Inventory endpoints & data"]
    TEST["Create test hostname & rules"]
    SEC["Test privacy, TTL, auth, TLS"]
    PERF["Measure HIT/TTFB/origin"]
    PROMO{"Meets targets?"}
    PROD["Update DNS / open prod traffic"]
    OBS["Monitor p95, errors, cost"]
    RB["Controlled bypass/purge/DNS rollback"]
    INV --> TEST --> SEC --> PERF --> PROMO
    PROMO -- "Yes" --> PROD --> OBS
    PROMO -- "No" --> RB
    OBS -- "Incident" --> RB
```

### 19.1. Deployment Phases

1. **Inventory:** list URL patterns, owners, MIME types, public/private status, origins, and freshness targets.
2. **Baseline:** capture current p95, hit ratios, origin load, errors, and per-path costs.
3. **Static first:** deploy a test hostname for OSS public assets with TTL/hash and cache keys; inspect headers and logs.
4. **Dynamic rules:** enable route optimization only on classified APIs; bypass private data by default. Test with at least two distinct accounts/roles.
5. **Traffic promotion:** cut over CNAME/DNS during a change window; monitor client resolver TTLs and origin reachability.
6. **Observe:** segment metrics by cache HIT/MISS, request type, geography, IP version, errors, byte-hit, and origin time.
7. **Rollback:** disable/narrow broken rules, bypass caching on affected endpoints, purge exact URLs if bad content was stored, and revert DNS if necessary.

If a shared cache leaks private data, execute **incident response**: disable the rule, block further exposure, purge affected URLs, audit logs and access records, and follow organizational notification protocols. DNS rollback alone does not clean copies already cached in browsers/edge or address exposed data.

## 20. Lab: Optimizing an E-Commerce Site Using OSS and Spring Boot

### 20.1. Problem Statement

The application includes:

- `/assets/*`: hashed JS/CSS builds stored in OSS.
- `/images/products/*`: versioned, heavily requested product images.
- `/api/catalog/public`: shared catalog for all users, updated every few minutes.
- `/api/me` and `/api/orders/*`: private authenticated user data.
- `/api/checkout`: order creation via POST requiring transactional accuracy.
- Spring Boot backend behind ALB, storing data in RDS.

**Hypothetical targets:** cut static origin fetches by at least 50% during the test window; serve zero private responses from shared caches; verify improved p95 TTFB for distant clients without raising error rates. These are exercise goals, not Alibaba Cloud product guarantees.

### 20.2. Target Design

| URL Group | Origin | Intended Policy | Mandatory Verification |
|---|---|---|---|
`/assets/*` | OSS | Long TTL, hashed files, `immutable` | New builds yield new URLs; old clients still load old assets |
`/images/products/*` | OSS | Long TTL by version, keyed variants | Never mixes image sizes or formats |
`/api/catalog/public` | ALB → Spring Boot | Short shared cache TTL if business allows | Update catalog and measure visibility delay |
`/api/me` | ALB → Spring Boot | Bypass edge cache, `private/no-store` | Two accounts never see each other's data |
`/api/orders/*` | ALB → Spring Boot | Bypass edge cache | Per-order auth/authorization |
`/api/checkout` | ALB → Spring Boot | Bypass cache, process POST per business logic | Idempotency, zero duplicate orders |

### 20.3. Execution Steps

1. Provision a dev/test environment with an OSS bucket holding dummy assets and a Spring Boot API with sample data; never use real customer data.
2. Configure CDN or ESA for the static domain: OSS origin, DNS, HTTPS, TTL/cache-key rules, and access controls.
3. Request assets from two networks/locations; record `HIT/MISS`, TTFB, `Content-Length`, and origin request counts.
4. Upload a new hashed JS file, update the manifest, and verify the page loads the new file; test purging one updated same-name URL.
5. Configure DCDN/ESA dynamic acceleration for the API domain if plan/region supports; add bypass rules for `/api/me`, `/api/orders/*`, and checkout.
6. Log in with two test accounts; repeat requests across both sessions and verify zero shared-cache HITs and zero leakage.
7. Measure dynamic endpoint p95 TTFB alongside backend execution time via APM to separate transit gains from origin offload.
8. Simulate origin disconnect, 403 OSS permission failure, and cache expiry; inspect status metrics/alerts rather than HTTP responses alone.
9. Compute request hit ratio, byte hit ratio, origin fetch reduction, and altered cost lines.
10. Document rule configurations, verify rollback, tear down lab resources, and submit results.

### 20.4. Evaluation Rubric

| Criterion | Passing Standard |
|---|---|
Classification | Public static, public dynamic, and user-private cleanly separated |
Cache key | URL/locale/image variants distinguished accurately; response-altering inputs never dropped |
Freshness | TTLs and versioning/purging match staleness tolerance |
Security | Private APIs and transactions bypass shared cache; origin access controlled |
Dynamic acceleration | Remote p95 tested; edge caching never conflated with dynamic routing |
Reliability | Origin error/TTFB/HIT alerts and rollback plan present |
Efficiency | Origin reduction, traffic bytes, and costs measured |
Operations | Owners, purge/prefetch runbooks, and regression test suite defined |

## 21. Common Misconceptions

| Hasty Assumption | Accurate Understanding |
|---|---|
"All GET requests can be cached." | GETs can return personal data or rapidly changing state; verify auth and shareability |
"Not caching dynamic content means dynamic traffic cannot be accelerated." | Dynamic acceleration optimizes routes/transport to origin without shared caching |
"CDN makes database queries faster." | CDN caching reduces request count; slow DB/app paths still require origin optimization |
"`no-cache` and `no-store` are the same." | `no-cache` forces revalidation; `no-store` forbids compliant caches from storing responses |
"Longer TTLs are always better." | Long TTLs on unversioned URLs serve stale content; weigh freshness |
"Prefetch guarantees instant HITs on every edge POP." | CDN prefetch may populate primarily L2 caches depending on product behavior |
"Purging guarantees browsers drop old files." | Browser caches, service workers, and DNS have independent lifecycles |
"Dropping all query strings boosts HITs with zero risk." | Queries can determine locale, image size, pricing, or auth tokens |
"`Vary` automatically guarantees safe edge keys." | Always verify the service's actual cache-key behavior instead of guessing |
"DCDN/ESA caches or accelerates all protocols identically." | HTTP/WebSocket/gRPC/TCP/UDP support varies by plan and feature |
"Public-read OSS origins are mandatory." | Evaluate supported private origin access mechanisms to prevent bypass |
"High edge HITs always lower bills." | Edge fees, delivered bytes, requests, logs, and origin charges must all be totaled |
"HTTP 200 proves the response came from POP cache." | Check cache status headers or analytics to separate HIT from MISS |
"DNS rollback alone fixes a cache data leak." | You must also disable rules, purge caches, audit exposure, and run incident response |

## 22. Review Questions

1. Contrast static, public dynamic, and private dynamic content using examples from an e-commerce app.
2. Why does CDN excel for images/CSS/JS while DCDN/ESA can improve uncacheable dynamic requests?
3. How do cache HIT ratio and byte-hit ratio differ? Why can they point in opposite directions?
4. What do `Cache-Control: no-cache`, `no-store`, `private`, and `s-maxage` mean?
5. A product has images `?width=320` and `?width=1280`. What cache key is safe?
6. Why do hashed assets permit long TTLs and cut purge frequency during deployments?
7. Can `GET /api/me` be safely share-cached simply by adding `Authorization` to the cache key? What must be weighed?
8. What factors keep dynamic API p95 TTFB high even with dynamic acceleration enabled?
9. When static HITs drop abruptly, in what order do you inspect DNS, queries, origin headers, TTL, and purges?
10. To protect an OSS origin behind CDN, what permissions and origin-bypass risks must you inspect?
11. If two users' shopping carts get cross-cached, what technical and incident-response actions are required?
12. Propose a set of metrics and cost lines to prove an optimization is net beneficial.

## 23. References and Applicability Limits

The Alibaba Cloud resources below document the principles and mechanisms discussed here. Before production deployment, verify your **product plan, region, domain, protocols, feature support, and pricing schedule**:

- [CDN — Cache overview](https://www.alibabacloud.com/help/en/cdn/user-guide/what-is-caching)
- [CDN — Configure cache expiration time](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-cdn-cache-expiration-time)
- [CDN — Purge and prefetch resources](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-prefetch-resources)
- [CDN — Cache troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/cache-troubleshooting)
- [DCDN — Configure acceleration rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/dcdn/getting-started/configure-acceleration-rules)
- [DCDN — Dynamic and static content acceleration rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/dcdn/user-guide/overview-9)
- [ESA — Acceleration services FAQ](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/support/acceleration-related-faq)
- [ESA — Cache overview](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/cache-overview/)
- [ESA — Cache eligibility / bypass](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/cache-bypass)
- [ESA — Cache rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/cache-rules/)
- [ESA — Configure rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/use-rules/)

**Reference date:** November 2026. TTL values in examples are hypothetical design choices, not Alibaba Cloud defaults or SLAs.

An effective content delivery architecture begins by understanding **which data is genuinely shareable**. From there, cache static assets at POPs with accurate keys, TTLs, and versioning; optimize connection paths for origin-bound dynamic requests; safeguard personalized responses; and continuously measure latency, HITs, origin load, errors, and costs. A single website can combine multiple acceleration mechanisms, provided each matches the nature of its content and business rules.
