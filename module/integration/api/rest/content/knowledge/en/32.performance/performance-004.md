# Payload Size, Field Selection, and Response Compression

## 1. The Problem: An Accurate Response That Is Too Heavy

In the **INTEGRATION_API_REST** module, a REST API contract goes beyond resources, URIs, HTTP methods, and status codes. A functionally correct response can still degrade user experience if the **payload is too large**, inflating network transfer time, JSON parsing, memory allocation, and UI rendering.

Consider a SaaS Product API:

- **GET /api/v1/products?limit=20&cursor=...** returns one page of a collection.
- **GET /api/v1/products/{id}** returns product details.
- **GET /api/v1/products/{id}?fields=id,name,priceMinor,currency** fetches only an authorized subset of fields.
- **POST /api/v1/products** and **PATCH /api/v1/products/{id}** mutate data under validation and authorization rules.
- Clients may be a browser SPA, a Java HTTP client, or a mobile app behind an API gateway.

If every list item includes long descriptions, hundreds of images, reviews, and internal metadata, a single 20-item page can weigh several megabytes even when the UI only renders **id, name, priceMinor, and currency**. Turning on gzip shrinks bytes over the wire, yet **does not fix over-reading in the DB, object churn in the JSON serializer, excess JSON parsing in the browser, or data exposure**.

**Lesson objectives:** you will learn to measure payload sizes and define budgets for list/detail endpoints; design **sparse fieldsets/projections** to avoid overfetching and N+1; configure **Content-Encoding** matching **Accept-Encoding** (gzip, and Brotli where supported); handle caching, ETag, Vary, and HTTP security; and test end-to-end with Java/Spring, HTTP/curl, JUnit, and OpenAPI.

### 1.1. Three Complementary Optimizations That Do Not Replace One Another

| Approach | What changes? | Reduces | Does not solve alone |
| --- | --- | --- | --- |
| **Pagination / bounded collections** | Fewer resources per request | DB work, JSON item count, bytes, parsing | Individual items may still be huge |
| **Field selection / DTO projection** | Fewer fields/associations in the representation | Object materialization, serialization, parsing, wire bytes | Remaining text may still be repetitive and benefit from compression |
| **HTTP compression** | Same logical content, encoded wire bytes | Transfer bytes, network time on slow links | DB queries, overfetching, post-decompression JSON parsing |

Often **pagination + DTO projection + compression** are all needed, yet each carries distinct costs and contract effects. **Sound performance optimization reduces overall work without corrupting data or bypassing authorization.**

## 2. Measuring the Different Types of Size Properly

A JSON response involves at least four distinct numbers:

1. **Source data size:** rows/columns and objects read from DB/cache and upstream services, including any N+1 queries or joins.
2. **Serialized JSON bytes (uncompressed):** UTF-8 bytes after converting DTOs to JSON, including key names, punctuation, escapes, and Unicode strings.
3. **Encoded body bytes (wire body):** bytes after gzip/br or identity encoding; may be streamed in chunks without a known upfront Content-Length.
4. **End-to-end response cost:** headers/TLS/HTTP framing + latency + encode/decode CPU + client JSON parsing + allocations; fewer bytes **do not always lower latency**.

**Illustrative** comparison (not production measurements):

| Option | Uncompressed JSON | Wire body | Remaining costs |
| --- | ---: | ---: | --- |
| Returning bloated object graph | 1,200 KB | 180 KB gzip | DB + serializer + browser parsing of 1,200 KB |
| Selecting only required fields | 150 KB | 48 KB gzip | Smaller DB + serializer + parsing cost |
| Selecting fields, uncompressed | 150 KB | 150 KB identity | Zero gzip CPU; may win on fast networks |
| Very small JSON response | 400 B | May grow larger with gzip | Header/compression overhead dominates |

**Byte reduction ratio** = 1 − (encoded body bytes / uncompressed body bytes). Going from 150 KB → 48 KB is roughly a 68% reduction. Yet that does not prove p95 drops by 68%: requests may spend most of their time waiting on the DB or network RTT.

### 2.1. Metrics Broken Down by Endpoint and Status

Split metrics by **route template + method + status class + representation profile**; avoid raw IDs that cause cardinality explosions.

| Metric | Question answered |
| --- | --- |
| **uncompressed response bytes p50/p95** | How much logical data is the API serializing? |
| **wire response bytes p50/p95** | How much are compression and caching saving on the network? |
| **compression ratio / compression CPU** | Does the byte savings justify CPU cost? |
| **server handler + serialization duration** | Where is the bottleneck before bytes leave the server? |
| **TTFB, download duration, total latency p95/p99** | Is the network or the application slow? |
| **DB rows, query count, N+1, pool pending** | Did field selection reduce I/O or merely strip JSON at the end? |
| **client JSON parse time, heap, long tasks** | Is the payload light enough for mobile/browsers? |
| **Cache hit/miss, 304 rate, CDN hit** | Are transfer savings coming from caching or compression? |

HTTP/2 **HPACK** and HTTP/3 **QPACK** compress **headers**, unlike gzip/Brotli for **response bodies**. Do not assume HTTP/2 automatically compresses JSON bodies.

## 3. Designing Payload Budgets and Representation Tiers

Do not just turn on compression and assume responses are "small". First define a **size budget** per operation matching target devices, networks, and SLOs.

**Hypothetical** budgets for practice:

| Operation | Purpose | Starting budget |
| --- | --- | --- |
| GET /products?limit=20 | List cards | ≤100 KB uncompressed JSON/page |
| GET /products/{id} | Basic detail | ≤40 KB uncompressed JSON |
| GET /products/{id}?include=reviews | Detail with reviews | Reviews paginated separately, never embedded unboundedly |
| POST /products | Resource creation result | 201 + Location + minimal or full body per contract |
| GET /export-jobs/{id}/result | Data export file | Streaming, row/byte quotas, dedicated lifecycle |

**Budgets are not universal HTTP limits for all endpoints.** File downloads, exports, and media streams have different contracts from JSON APIs. When a payload exceeds budget, never truncate JSON mid-stream; change the representation, pagination, or projection, or return a contract-defined error.

### 3.1. Choosing Endpoints and Shapes That Fit the Screen

Common options:

- **Summary DTO** for collections, **Detail DTO** for single items; do not reuse one full entity across all routes.
- **Sparse fieldsets** when clients genuinely have diverse needs and field sets can be controlled.
- **Sub-resources and pagination** for collections like reviews, comments, and attachments.
- **Allowlisted, budgeted include/expand** to trim round-trips when warranted; expand only authorized relations and never unboundedly.
- **Compression** for sufficiently large text representations after shaping the payload.
- **304 Not Modified** for valid conditional GETs; when the representation is unchanged, send no body at all.

**One giant request is not automatically better than multiple smaller requests.** Balance round-trips, HTTP/2 multiplexing, cache granularity, prefetch policies, and client memory. Measure p95 and actual bytes for every variant.

## 4. Sparse Fieldsets: Designing the Field-Selection Contract

A common pattern uses a **fields** parameter:

~~~http
GET /api/v1/products/11111111-1111-4111-8111-111111111111?fields=id,name,priceMinor,currency HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id":"11111111-1111-4111-8111-111111111111",
  "name":"Bàn phím cơ",
  "priceMinor":2590000,
  "currency":"VND"
}
~~~

Contract questions to settle before implementation:

1. **When `fields` is omitted:** return a stable default representation or all allowed fields? Prefer an **intentional default projection** rather than exposing every new entity column automatically.
2. **Valid fields:** versioned allowlist; mandatory fields such as **id**; never allow selecting `passwordHash`, `privateCost`, or `internalNotes` via query parameters.
3. **Unknown or unauthorized fields:** return **400** for nonexistent fields, and **403/404 or generic 400** per privacy policy for restricted fields; never echo a list of all secret fields in error messages.
4. **Empty vs. unrequested fields:** an omitted field does not mean **null**, an empty collection, or an upstream error. Clients must distinguish them.
5. **Canonical ordering:** `fields=id,name` and `fields=name,id` can map to the same projection to improve cache hits, provided canonicalization is consistent.
6. **Field count, depth, and expand caps:** never let clients turn a field selector into an unbounded graph query.
7. **Documentation:** projections change which properties appear in JSON; generated SDKs may expect required fields. Design schema profiles and contract tests accordingly.

### 4.1. HTTP Semantics of Field Selection

With a `fields` query parameter, each distinct query string can represent a different **selected representation**. Caches must include the full/canonicalized query string rather than keying by path alone. If fields are selected via a custom header such as **X-Fields**, cacheable responses need **Vary: X-Fields** alongside `Accept-Encoding` and other relevant `Vary` headers.

**Field selection is not authorization.** Being allowed to request `id,name` does not imply being allowed to request `id,internalCost`. Enforce **BOLA/BOPLA**: verify resource access and per-property/association read permissions.

### 4.2. Preventing Field Leakage Through Errors and Metadata

Common leaks:

- Returning the full default DTO and hiding fields only in the UI while JSON still ships **email, internalCost, token**.
- Allowing `fields=owner.email,adminNotes` or `expand=tenant.users` without ACL checks.
- Returning a `400` message listing **every selectable field**, including restricted ones.
- Returning counts or facets over out-of-scope data.
- Caching an admin projection and serving it to a reader because the cache key omitted tenant/scope.
- Returning `ETag`, `Last-Modified`, or `Content-Length` of masked sensitive data in ways that create a side channel.

The safe pattern is **role/scope-based field allowlists, resource ACLs, explicit DTOs, and isolated caches**; never serialize raw JPA entities and rely on frontend field filtering for data protection.

## 5. Field Selection Must Reach the DB and Service, Not Just the JSON Serializer

Suppose a table has 50 columns and `Product` links to 1,000 review rows. If the backend still fetches `Product` plus reviews and relies on Jackson to omit fields on output, **wire bytes drop while DB queries, heap, and mapping CPU stay high**.

~~~mermaid
flowchart TD
  A[Client fields=id,name,priceMinor] --> B[Validate fields + principal]
  B --> C[Authorize tenant/resource/property]
  C --> D[Choose allowed projection and bounded filters]
  D --> E[Query only needed columns/relations]
  E --> F[Map explicit DTO]
  F --> G[JSON serialize / optional compression]
  G --> H[HTTP response with cache/ETag policy]
~~~

**Sustainable optimization:** push projections down to repository/index queries when worthwhile while keeping queries **tenant-bound and ACL-bound**.

~~~sql
-- Example SQL for summary with trusted tenant and caller scope.
SELECT p.id, p.name, p.price_minor, p.currency
FROM products p
WHERE p.id = :productId
  AND p.tenant_id = :trustedTenant
  AND p.deleted_at IS NULL
  AND (
    p.visibility = 'TENANT'
    OR p.owner_id = :viewer
    OR EXISTS (
      SELECT 1 FROM product_acl a
      WHERE a.product_id = p.id
        AND a.tenant_id = p.tenant_id
        AND a.user_id = :viewer
        AND a.can_read = TRUE
    )
  );
~~~

**trustedTenant/viewer** come from the authenticated principal; never accept them from query/body to escalate privileges. The SQL ACL predicate illustrates one policy; real systems may enforce field classification, consent, and separate price visibility rules.

### 5.1. Spring Data JPA Projections for Fixed Field Sets

~~~java
public interface ProductSummaryView {
    UUID getId();
    String getName();
    long getPriceMinor();
    String getCurrency();
}

public interface ProductRepository extends JpaRepository<Product, UUID> {
    @Query("""
        select p.id as id, p.name as name,
               p.priceMinor as priceMinor,
               p.currency as currency
          from Product p
         where p.id = :id
           and p.tenantId = :tenantId
           and p.deletedAt is null
        """)
    Optional<ProductSummaryView> findSummaryForTenant(
        @Param("id") UUID id,
        @Param("tenantId") UUID tenantId);
}
~~~

This demonstrates a **tenant-scoped projection**, which is not sufficient for every ACL rule: services/repositories must add owner/ACL/visibility predicates matching real policy **before** returning rows. Never check only tenant in the query and assume accessing another user's private object is acceptable.

**JPA projections** avoid hydrating full entities in many cases; with joins/collections, still watch out for duplicate rows, N+1 queries, and pagination over fetch joins. **Do not fetch-join collections and paginate in memory** just to build a small response.

### 5.2. Dynamic SQL Must Never Concatenate Raw Field Names

~~~java
// UNSAFE:
// String sql = "SELECT " + request.getParameter("fields")
//     + " FROM products WHERE ...";
~~~

Column names cannot be bound like standard SQL parameter values. If **dynamic SQL projections** are genuinely needed, map each contract field name to a **fixed server-defined SQL fragment** from an allowlist; filter and tenant values still use prepared parameters. For simpler endpoints, **2–3 static DTO projections** are usually safer and easier to optimize than an arbitrary query DSL.

## 6. Spring MVC: Validating Fields and Returning Explicit DTOs

Illustrative **Spring Boot 3 / Java 17+** example. Assumes application-defined **CallerResolver**, **AuthorizedProductReader**, and field permissions.

~~~java
public record Caller(UUID userId, UUID tenantId, Set<String> scopes) {
    public boolean can(String scope) {
        return scopes.contains(scope);
    }
}

public record ProductRow(
    UUID id, String name, long priceMinor, String currency,
    String description, String internalCost) {}

@Service
public class ProductProjectionService {
    private static final Set<String> PUBLIC_FIELDS =
        Set.of("id", "name", "priceMinor", "currency", "description");

    private final AuthorizedProductReader reader;

    public ProductProjectionService(AuthorizedProductReader reader) {
        this.reader = reader;
    }

    public Map<String, Object> get(
            Caller caller, UUID id, String requestedFields) {

        // Must enforce tenant + object ACL at DB/service layer.
        ProductRow row = reader.requireVisible(caller, id);

        Set<String> fields;
        if (requestedFields == null || requestedFields.isBlank()) {
            fields = Set.of("id", "name", "priceMinor", "currency");
        } else {
            fields = Arrays.stream(requestedFields.split(",", -1))
                .map(String::trim)
                .collect(Collectors.toSet());

            if (fields.isEmpty() || fields.contains("")
                    || fields.size() > 8
                    || !PUBLIC_FIELDS.containsAll(fields)) {
                throw new InvalidFieldSelectionException();
            }
        }

        // Contract-required field is always included.
        Set<String> selected = new HashSet<>(fields);
        selected.add("id");

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("id", row.id());
        if (selected.contains("name")) {
            result.put("name", row.name());
        }
        if (selected.contains("priceMinor")) {
            if (!caller.can("products:price:read")) {
                throw new AccessDeniedException("Price field denied");
            }
            result.put("priceMinor", row.priceMinor());
        }
        if (selected.contains("currency")) {
            result.put("currency", row.currency());
        }
        if (selected.contains("description")) {
            result.put("description", row.description());
        }

        // internalCost is not in the allowlist and can never be serialized.
        return result;
    }
}
~~~

Controller example:

~~~java
@RestController
@RequestMapping("/api/v1/products")
public class ProductController {
    private final ProductProjectionService projections;
    private final CallerResolver callerResolver;

    public ProductController(
            ProductProjectionService projections,
            CallerResolver callerResolver) {
        this.projections = projections;
        this.callerResolver = callerResolver;
    }

    @GetMapping("/{id}")
    public ResponseEntity<Map<String, Object>> get(
            @PathVariable UUID id,
            @RequestParam(required = false) String fields,
            Authentication authentication) {

        Caller caller = callerResolver.require(authentication);
        Map<String, Object> body =
            projections.get(caller, id, fields);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

**Intentional limitations of this skeleton:**

- **AuthorizedProductReader**, exceptions, and **CallerResolver** are abstractions to implement; this snippet is not a standalone runnable project.
- The service loads a **full ProductRow** before picking fields; it demonstrates **serialization allowlist safety**, **not DB I/O savings yet**. Production code should switch to repository projections from section 5 once measured.
- Price permission is checked before returning price; if users can read a product without reading price, align the default projection with permissions. For example, a default including price would return 403 for readers lacking price scope; consider scope-aware defaults to avoid surprises.
- Never allow `fields` to expose **tenantId, ownerId, passwordHash, internalCost**, and never trust client-asserted permissions.
- For collections, apply **limit + authorized query** prior to projection; compute item totals and cursors under the same ACL rather than filtering permissions after `LIMIT`.
- For APIs with a few fixed variants, prefer **record DTOs** or specific Jackson views; avoid reflection-based getter invocation from client-supplied names.

## 7. Pagination, Include, and Preventing Unbounded Graph Expansion

Sparse field selection addresses **columns**, but does not automatically cap **rows, associations, or nesting depth**. An endpoint can still be overwhelmed by:

~~~http
GET /api/v1/products?limit=100000&include=reviews,images,variants
GET /api/v1/products/{id}?include=reviews.comments.author
GET /api/v1/products/{id}?fields=id,variants.reviews.comments
~~~

**Defenses:**

- Enforce default and hard-capped limits; prefer **cursor/keyset pagination** on large, concurrently updated datasets.
- Use a **separate allowlist** for `include/expand`, capping relationship count and nesting depth; never recurse arbitrarily on user-provided field names.
- Paginate child collections independently; link to `/products/{id}/reviews?limit=...` rather than embedding thousands of reviews.
- Enforce **per-relation authorization**; permission to read a product does not grant access to private reviews, owner contacts, or internal notes.
- In the DB, prevent N+1 via batch fetching/projections; never fetch-join multiple collections and paginate in memory.
- Rate limits and response-size guards must consider **query cost**, not merely final response bytes. Compression cannot rescue an SQL query scanning millions of rows.

**Contract example:** `GET /products?limit=20` returns summary DTOs; `GET /products/{id}` returns bounded details; allow `include=images` only when needed and with image quotas. Large payloads like exports should use **asynchronous jobs/streaming** rather than widening list endpoints indefinitely.

## 8. Content Negotiation and HTTP Response Compression

HTTP payload compression is a **content coding** negotiated between server and client via **Accept-Encoding**; responses declare the chosen coding with **Content-Encoding**. This is distinct from **Accept** (media types like JSON/XML) and **Transfer-Encoding** (per-hop message framing).

The client advertises supported codings:

~~~http
GET /api/v1/products?limit=50 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: br, gzip;q=0.9, identity;q=0.5
Authorization: Bearer <token>
~~~

If the origin/gateway supports Brotli and selects **br**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: private, no-store

(binary Brotli-encoded JSON body)
~~~

If the system supports only gzip and selects gzip:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-store

(binary gzip-encoded JSON body)
~~~

**Both responses convey the same logical JSON, yet carry different wire bytes.** Clients decode according to `Content-Encoding` **before** parsing JSON. A server must never send `Content-Encoding: gzip` while actually transmitting uncompressed UTF-8 JSON; browsers and Java clients will fail decoding.

### 8.1. q-Values and Identity

- **Accept-Encoding: gzip, br**: the client accepts gzip/Brotli; the server picks an algorithm it supports and the client accepts.
- **Accept-Encoding: gzip;q=1, br;q=0.8**: the client prefers gzip by weight if both are available; the server also considers available algorithms and policy.
- **Accept-Encoding: identity**: requests uncompressed data.
- **Accept-Encoding: gzip;q=0, identity;q=1**: rejects gzip, allows identity.
- Unless **identity** is explicitly disallowed, a server may ordinarily return an uncompressed body; sending `Accept-Encoding` does not obligate the server to compress.
- When a client **rejects identity and all available codings**, handle according to negotiation/HTTP semantics—such as returning **406 Not Acceptable** where appropriate—never forcing a coding the client forbade.

In browsers, **Accept-Encoding** is normally controlled by the browser itself; frontend `fetch` code should not try to override browser decompression. For Java `HttpClient`, check the API/version to confirm whether it automatically requests or decodes content codings.

### 8.2. Common Algorithms and Trade-Offs

| Coding | Common advantages | Costs / risks |
| --- | --- | --- |
| **identity** | Zero compression CPU; ideal for tiny or pre-compressed payloads | More bytes for repetitive JSON |
| **gzip** | Wide support, strong ratios for JSON/text | Encode/decode CPU; high gzip levels raise CPU cost |
| **br (Brotli)** | Often compresses text better than gzip | Higher encode cost at some levels; support varies by gateway/container |
| **zstd** | Fast compression/decompression on many workloads; supported in some stacks | Use only when client, server, and CDN genuinely support that content coding |

**Do not assume every servlet container supports br/zstd just because clients send `Accept-Encoding`.** Many Spring Boot apps enable gzip in the embedded container while Brotli, if used, is handled by a reverse proxy/CDN. Measure on the real runtime artifact.

For **JPEG, PNG, MP4, ZIP, or gzip files**, data is already compressed; re-compressing yields little benefit and can even increase size and CPU. **SVG, HTML, CSS, JSON, and text/plain** typically compress well. PDFs vary depending on embedded compressed streams; measure instead of compressing blindly.

## 9. When to Compress and Where Compression Belongs

Compression is not "always turn it up to maximum": base it on **Content-Type, payload size, CPU budget, client devices, and gateway topology**.

| Scenario | Recommended choice |
| --- | --- |
| 200–500 B JSON | Usually prefer identity due to gzip header/CPU overhead |
| Multi-KB JSON with repeated keys | Test gzip and measure ratio/CPU/latency |
| Static HTML/CSS/JS assets | Can precompress and edge-cache where appropriate |
| Already-compressed images/video/ZIP | Skip or benchmark first |
| Real-time SSE/streams | Avoid middleware compression buffering that delays events |
| Files downloaded via byte ranges | Preserve Range/Content-Range semantics for the selected representation |
| Responses combining secrets with attacker-controlled input | Evaluate compression side channels before enabling |
| Small error responses | Measure/enforce threshold; do not gzip a 200-byte error |

### 9.1. Pick One Primary Owner for Compression

Two common deployment models:

**Compress at Spring/embedded server:** Spring Boot configures the container, checking `Accept-Encoding` and response type/size; the gateway forwards headers/body transparently without re-compressing.

**Compress at gateway/CDN:** the backend returns identity, and the gateway applies gzip/br per client and cache policy. This centralizes logic and leverages edge caching, but the gateway must handle **Vary, Content-Length, ETag, CORS, and 4xx/5xx errors** correctly.

**Anti-pattern:** compressing twice while emitting `Content-Encoding: gzip` once, or having the gateway alter bytes while leaving a stale **Content-Length** or strong **ETag** for the wrong representation. Never strip `Content-Encoding` while the body remains encoded.

### 9.2. Spring Boot 3: Configuring gzip on the Embedded Container

Example **application.yml** using common Spring Boot properties:

~~~yaml
server:
  compression:
    enabled: true
    mime-types:
      - application/json
      - application/problem+json
      - text/plain
      - text/html
      - text/css
      - application/javascript
    min-response-size: 2KB
~~~

Notes:

- **enabled** turns on response compression supported by the container; it does not guarantee Brotli.
- **mime-types** lists media types eligible for compression.
- **min-response-size** prevents compressing tiny responses; measure your threshold rather than treating 2KB as universally optimal.
- Actual behavior depends on the embedded container, compression level defaults, transfer handling, upstream gateway, and status codes. Always **test over a real HTTP socket** rather than relying solely on YAML inspection.
- If your deployment compresses at ingress/CDN, **do not stack compression** without verifying negotiation and validators.

**Never compress manually inside a controller with `GZIPOutputStream`** and set arbitrary headers/`Content-Length`. Standard containers and proxies manage streaming, flushing, transfer framing, and ETags far more reliably when configured consistently.

### 9.3. Spring WebClient/RestClient Receiving Compressed Responses

When calling upstreams, HTTP clients may advertise `Accept-Encoding` and/or auto-decode depending on transport:

- **RestClient + Apache HttpClient 5**: check Apache client's content compression behavior under your exact configuration, especially if content decoding was disabled or an intermediary proxy sits in between.
- **WebClient + Reactor Netty**: inspect compression/decoder options and enforce post-decompression size limits at the right layer.
- **JDK HttpClient**: do not assume adding `Accept-Encoding` makes Java auto-decompress every coding; verify with binary-body tests and use an appropriate decoding stream when needed.
- Clients must neither parse raw gzip bytes as JSON when the transport **did not decompress**, nor decompress twice when the transport already decoded them.

Enforce a **max response body size after decompression**. A small wire payload can still expand into massive JSON on the heap; compressed byte limits and decoded byte limits are separate safeguards.

## 10. Caching, Vary, and ETags Across Variants

A single URL may be served as **identity, gzip, or br** depending on **Accept-Encoding**. Intermediate caches must know which cached response applies to which request.

~~~http
GET /api/v1/products/123 HTTP/1.1
Accept-Encoding: gzip
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "product-123-fields-default-gzip-v8"
Cache-Control: public, max-age=60

(compressed representation)
~~~

**The ETag format above is illustrative**, not mandatory, and is unsuitable for private data without a cache authorization policy. **Vary: Accept-Encoding** lets caches key variants by request header. If the API also negotiates on `Accept`, language, or a field-selector header, combine `Vary` values accordingly.

### 10.1. ETags Must Reflect the Selected Representation

A **strong ETag** identifies a representation byte-for-byte closely enough for strong comparison. Because **gzip** bytes differ from **identity** bytes, do not share the **same strong ETag** across differently encoded representations—especially dangerous with **Range** and caches. Compute distinct validators for encoded variants.

A **weak ETag** (prefixed with `W/`) can express semantic equivalence where appropriate, yet **must not be used as a strong validator for `If-Match`** or byte ranges. If an API supports `PATCH` with `If-Match` to prevent lost updates, distinguish the **representation validator** from the **business resource version** to keep concurrency contracts sound.

For `fields=id,name` versus `fields=id,name,priceMinor`, the JSON representations differ: one's ETag does not apply to the other. Beyond content encoding, ETags depend on projection, locale, visibility, and policy whenever those alter selected content.

### 10.2. Conditional GET and 304

~~~http
GET /api/v1/products/123?fields=id,name HTTP/1.1
Authorization: Bearer <token>
Accept-Encoding: gzip
If-None-Match: "fields-id-name-gzip-v8"
~~~

When the selected representation is still valid and the caller is **still authorized to read it**:

~~~http
HTTP/1.1 304 Not Modified
ETag: "fields-id-name-gzip-v8"
Vary: Accept-Encoding
Cache-Control: private, max-age=0, must-revalidate
~~~

This 304 example assumes the endpoint **permits private caches to store the representation and requires revalidation**. For responses marked `no-store` due to sensitivity, browsers and shared caches should not store representations for reuse; do not design 304 caching around `no-store` responses. A **304 response carries no message body**. Never use 304 to skip authentication, tenant ACL checks, or serve one user's cache to another. Measure **compressed 200** and **bodyless 304** responses separately rather than counting 304 as a 0-byte JSON compression win.

### 10.3. Caching Respecting Caller Permissions

For a SaaS Product API containing private pricing, contracts, or role-restricted data:

- Use **Cache-Control: private, no-store** for sensitive responses where appropriate.
- If using an application/Redis cache, key by **tenant, user/permission context, fields, locale/filter, and version**, not `productId` alone.
- Never serve an admin variant to a reader sharing the same URI with a different `Authorization` header.
- Never let users change `fields` while a CDN caches by path alone and ignores query strings.
- Never accidentally cache private 401/403/404 responses under a public caching policy.

**`no-store` does not forbid controlled internal server caches**, yet HTTP cache directives never enforce DB/Redis authorization policies for you.

## 11. Compression, Range, HEAD, Streaming, and HTTP Errors

Each endpoint shape has distinct semantics:

| Scenario | What must remain valid |
| --- | --- |
| **HEAD /products/{id}** | Metadata matching the selected GET representation, with no body |
| **304 Not Modified** | No body; include required validator/cache headers |
| **204 No Content** | No message body; never emit an empty gzip stream to "compress" it |
| **206 Partial Content** | Used for byte Ranges of a representation, not sparse JSON fields |
| **Response streaming** | Do not buffer the entire payload in RAM just to compute length before streaming |
| **SSE** | Prevent compressor buffering that delays events; flush appropriately |
| **Binary/file downloads** | Check `Content-Disposition`, `Range`, checksums, and already-compressed formats |
| **Error responses** | `application/problem+json`, status, and headers stay intact when compressed by gateway |
| **CORS** | Browsers can read responses for allowed origins; compression does not alter CORS rules |

When a client sends **Range: bytes=...**, byte ranges apply to the selected HTTP representation. When content coding alters representation bytes, **Content-Range, Content-Length, and validators** must match the exact variant. For pre-compressed media/video/downloads, systems often **skip gzip** to keep Range handling straightforward, though choices should be verified end-to-end.

**Transfer-Encoding: chunked** is HTTP/1.1 message framing, not gzip. **Content-Length**, when present, gives the byte length of the encoded body on the wire; when streaming, it may be unknown upfront and omitted. Whenever a proxy compresses or decompresses, it must update or remove any invalidated `Content-Length` and preserve integrity.

## 12. Security Risks in Field Selection and Compression

### 12.1. BOLA/BOPLA: Field Selection Grants No Extra Permissions

Suppose user A can read a product, yet lacks permission for **internalCost**. Request:

~~~http
GET /api/v1/products/123?fields=id,name,internalCost HTTP/1.1
Authorization: Bearer <token-reader>
~~~

The request must be rejected or restricted to allowed fields **with clear contract behavior**. Never return `internalCost`, even if present in the entity or cache. Search, sort, facets, and `include` must likewise enforce **permission-scoped allowlists**, because filtering or sorting on a hidden field can still leak its values.

**Never use arbitrary reflection**, such as mapping requested field names directly to entity getters for serialization: that introduces both BOPLA risks and unbounded object-graph traversal costs.

### 12.2. Compression Side Channels

If a response **simultaneously contains a secret returned to the browser (e.g., CSRF token or session data) and attacker-controlled strings**, compressed body length can leak secret bytes across repeated observations (**BREACH-style compression oracle** attacks). Actual exploitability depends on the origin/app model and length observability, not every gzipped JSON API.

Mitigations depending on threat model:

- Avoid mixing **secrets and attacker-controlled inputs** in the same compressed response; split responses where feasible.
- For highly sensitive responses, consider **disabling compression** or reducing length observability; do not assume lowering compression level eliminates the side channel.
- Apply proper CSRF protections, cookie attributes, origin/authorization checks, and token design; **CORS does not eliminate all length-observation channels**.
- Never reflect raw untrusted inputs near secrets in errors, logs, or bodies.
- Check **compression at CDN/gateway** too: disabling gzip in Spring while leaving it active at the edge leaves the risk intact.

### 12.3. Compression Bombs and Request Bodies

If an API accepts **Content-Encoding: gzip** requests (when explicitly supported), a 1 MB compressed body can expand into hundreds of megabytes of JSON. Enforce limits on **compressed bytes, uncompressed bytes, nesting depth, collection counts, CPU, and decompression time**. If the server does not support the request's content coding, return an error like **415 Unsupported Media Type** per contract instead of parsing compressed binary as JSON.

Compressed responses from upstreams likewise need a decoded-size cap to prevent heap exhaustion. Never infer from a small **Content-Length** that the decoded payload is small. Configure parser safety limits independently of transport.

## 13. How Compression Affects Latency and CPU

On slow networks, sending 50 KB instead of 200 KB can sharply cut download time. Yet when server CPU nears saturation, compressing thousands of JSON responses per second at high compression levels can **worsen p99**, increase GC/thread contention, and build queues.

A simple performance mental model:

~~~text
Response total time
  = DB/service time
  + serialization time
  + compression CPU/queue time
  + transfer/network time
  + client decompression + JSON parse + render
~~~

Stages can **overlap, pipeline, or stream**, so components cannot simply be summed rigidly for every request. Measure separately across CPU-bound, network-bound, and mobile-bound scenarios.

### 13.1. Test Multiple Combinations Rather Than Just Toggling gzip

| Variant | Optimization tested |
| --- | --- |
| Full DTO + identity | Current baseline |
| Full DTO + gzip | Pure compression impact |
| Summary DTO + identity | Benefit of trimming data before the network |
| Summary DTO + gzip | Combined projection and compression |
| Summary DTO + br (if supported) | Compare br vs. gzip for CPU, wire bytes, and p95 |
| Summary DTO + conditional GET 304 | Cache validation benefit for unchanged data |

Compare under **identical route, fixture, user permissions, and load profile**. Record both averages and **p95/p99**, uncompressed/wire bytes, CPU, memory, DB queries, and client decode/parse cost. Gzip can win on bytes while losing on latency when CPU is saturated; in that case lower compression level, raise the size threshold, offload compression to the edge, or skip compression for certain types/responses.

**Measure only when the load generator sustains the target arrival rate**; if VUs or generator CPU saturate, server numbers will mislead. Separate warm vs. cold caches, HTTP/1.1 vs. HTTP/2, network RTT, and TLS reuse.

## 14. Testing Compression and Field Selection Over Real HTTP

**MockMvc** exercises routing, validation, controllers, and Spring Security, yet typically **bypasses the embedded HTTP connector** that applies gzip. Use **@SpringBootTest(webEnvironment = RANDOM_PORT)** or a staging endpoint behind the gateway to verify actual encoded bytes on the wire.

### 14.1. JUnit 5 + JDK HttpClient Testing gzip

Seed a product fixture with a long, stable, compressible description exceeding the 2 KB threshold. This example uses JDK HttpClient with an explicit `Accept-Encoding` header to inspect binary bytes:

~~~java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class CompressionHttpIT {
    @LocalServerPort
    int port;

    @Autowired
    TestTokenFactory tokens;

    @Test
    void gzipDecodesToSameRepresentationAsIdentity()
            throws Exception {
        String url = "http://localhost:" + port
            + "/api/v1/products/" + TestIds.LARGE_PRODUCT;
        String token = tokens.readerWithPriceScope();
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest gzip = HttpRequest.newBuilder(
                URI.create(url))
            .header("Authorization", "Bearer " + token)
            .header("Accept-Encoding", "gzip")
            .GET().build();

        HttpResponse<byte[]> zipped = client.send(
            gzip, HttpResponse.BodyHandlers.ofByteArray());
        assertEquals(200, zipped.statusCode());
        assertEquals("gzip", zipped.headers()
            .firstValue("Content-Encoding").orElse(""));

        byte[] raw;
        try (GZIPInputStream stream = new GZIPInputStream(
                new ByteArrayInputStream(zipped.body()))) {
            raw = stream.readAllBytes();
        }

        HttpRequest identity = HttpRequest.newBuilder(
                URI.create(url))
            .header("Authorization", "Bearer " + token)
            .header("Accept-Encoding", "identity")
            .GET().build();
        HttpResponse<byte[]> plain = client.send(
            identity, HttpResponse.BodyHandlers.ofByteArray());

        assertEquals(200, plain.statusCode());
        assertArrayEquals(plain.body(), raw);
        assertTrue(zipped.body().length < raw.length);
    }
}
~~~

**TestTokenFactory/TestIds** are project-defined test fixtures; add imports for JUnit, SpringBootTest, `java.net.http`, `ByteArrayInputStream`, and `GZIPInputStream`. The test assumes **identical JSON content across both GETs** and actual server compression; if JSON includes per-request timestamps or is below the threshold, byte comparison fails.

Some HTTP libraries **auto-decompress**; know how to retrieve raw encoded bytes to verify wire payloads. Verify JDK HttpClient/transport behavior under your active runtime version and config rather than assuming from headers alone.

### 14.2. REST Assured Testing Fieldsets and BOPLA

~~~java
@Test
void sparseFieldsetDoesNotExposeHiddenData() {
    Response response = given()
        .spec(api())
        .auth().oauth2(readerToken)
        .queryParam("fields", "id,name")
    .when()
        .get("/products/{id}", productId)
    .then()
        .statusCode(200)
        .contentType(ContentType.JSON)
        .extract().response();

    Map<String, Object> body = response.jsonPath().getMap("$");
    assertEquals(productId, body.get("id"));
    assertTrue(body.containsKey("name"));
    assertFalse(body.containsKey("priceMinor"));
    assertFalse(body.containsKey("internalCost"));
}
~~~

Test with a reader token **lacking `products:price:read`** requesting `fields=id,priceMinor` and verify `403` as designed in section 6. For a product in another tenant, verify `403/404` and **no sensitive metadata leaks**. Correct response JSON alone does not prove SQL projections are optimal; verify DB query counts, rows, and heap too.

### 14.3. Inspecting with curl and Browsers

~~~bash
curl -i --compressed \
  -H 'Authorization: Bearer <test-token>' \
  'https://api.example.test/api/v1/products/123?fields=id,name'

curl -i \
  -H 'Accept-Encoding: identity' \
  -H 'Authorization: Bearer <test-token>' \
  'https://api.example.test/api/v1/products/123?fields=id,name'
~~~

**`curl --compressed`** advertises encodings curl supports and typically auto-decompresses output for display, so the printed body is **not raw gzip bytes**. To measure exact wire bytes, capture/download without auto-decoding and note whether headers, TLS, or framing are included. In browsers, `fetch` hands **decompressed** content to JavaScript; never treat JS string length as wire byte count.

## 15. HTTP, Performance, and Security Test Matrix

| ID | Scenario | Criteria |
| --- | --- | --- |
| P01 | GET default projection | Only contract-defined default fields |
| P02 | `fields=id,name` | No `price` or `internalCost` |
| P03 | Unknown, empty, or over-limit fields | `400`/contract error, no unbounded query |
| P04 | Secret field or missing price scope | Zero BOPLA leakage |
| P05 | Cross-tenant resource | No data leaked, `403/404` per policy |
| P06 | Pagination + fieldsets | Valid limit/cursor/ACL, no N+1 |
| P07 | Deeply nested `include/expand` | Bounded or cleanly rejected |
| C01 | Large JSON, `Accept-Encoding: gzip` | `Content-Encoding: gzip` and decoded JSON matches |
| C02 | `Accept-Encoding: identity` | Gzip not sent |
| C03 | Tiny JSON or already-compressed media | No pointless gzip |
| C04 | Client supports only `br`, backend only `gzip` | Never send a coding the client disallowed |
| C05 | Both gateway and Spring configure compression | No double gzip or broken `Content-Length` |
| C06 | `Vary: Accept-Encoding` + cache | Never serve the wrong cached variant |
| C07 | Strong ETag: gzip, identity, different fieldsets | Validator matches selected representation |
| C08 | 304 / 204 | Zero message body |
| C09 | Range / 206 for files | Consistent `Content-Range`, bytes, and validators |
| S01 | User A / admin cache accessed by user B | Never replay unauthorized data |
| S02 | Tiny compressed JSON expanding hugely | Decoded size, depth, and CPU caps hold |
| S03 | Secret alongside attacker-controlled input | Compression side-channel review |
| M01 | Full vs. summary + identity/gzip | Compare raw/wire bytes, p95, CPU, DB work |
| M02 | HTTP/1.1 vs. HTTP/2; warm vs. cold cache | Results separated per configuration |
| M03 | High load / CPU saturation | Compression does not push p99 past SLO |

Test cases should use **synthetic data, multiple tenants/roles, and varied body sizes**, and assert error responses as well as happy paths. For compression, assert **encoded bytes, decoded content, and headers**.

## 16. OpenAPI 3.1: Contract for Sparse Fields

OpenAPI documents requests, responses, and security, yet does not enforce field permissions or optimize SQL by itself:

~~~yaml
openapi: 3.1.0
info:
  title: Catalog API
  version: 1.0.0
paths:
  /api/v1/products/{id}:
    get:
      operationId: getProduct
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
        - in: query
          name: fields
          description: >
            CSV of allowed field names; id is always present.
            Unauthorized fields are rejected.
          schema: { type: string, maxLength: 150 }
          example: id,name,priceMinor,currency
      responses:
        '200':
          description: Product matching authorized projection
          headers:
            ETag:
              schema: { type: string }
            Vary:
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProductProjection'
        '400': { description: Invalid field selector }
        '401': { description: Unauthenticated }
        '403': { description: Unauthorized for field or resource }
        '404': { description: Product not visible }
        '406': { description: No acceptable representation }
        '429': { description: Quota exceeded }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    ProductProjection:
      type: object
      required: [id]
      additionalProperties: false
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        priceMinor: { type: integer, format: int64, minimum: 0 }
        currency: { type: string }
        description: { type: string }
~~~

With flexible projections, **id** is required while other fields may be omitted because the client did not request them. If a list endpoint always returns a fixed summary, define a **dedicated tighter `ProductSummary` schema**. JSON Schema never replaces server-side field-level permissions.

**`Accept-Encoding`/`Content-Encoding` are HTTP mechanisms**, not required query parameters. OpenAPI does not enforce valid compression, ETags, or caching on its own. Production specs should also include error schemas, cursor collection schemas, role scopes, conditional request headers, and compressed/uncompressed examples.

## 17. Benchmarking: Comparing Projection and Compression with Real Data

A reproducible benchmark requires identical **fixtures, identity, method, routing, load profile, and cache state**:

1. Seed small, medium, and large products (e.g., 1 KB / 10 KB / 100 KB raw JSON), covering both repetitive and incompressible text.
2. Measure **Full DTO + identity**, **Full DTO + gzip**, **Summary DTO + identity**, **Summary DTO + gzip**, and `br` where supported.
3. Warm up adequately, then drive a **steady arrival-rate** load, recording achieved RPS and dropped iterations.
4. Capture **DB rows/query count, uncompressed JSON bytes, wire body bytes, server CPU, p95/p99, and browser/mobile decode/parse time**.
5. Test a constrained network latency/bandwidth profile separately; compare HTTP/1.1 vs. HTTP/2 and cold vs. warm caches.
6. Repeat on the same git commit/config and archive artifacts/reports; never extrapolate production p99 from one brief run.

| Variant | Raw KB | Wire KB | p95 ms | CPU% | DB queries | Assessment |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Full + identity | — | — | — | — | — | Baseline |
| Full + gzip | — | — | — | — | — | Compression alone |
| Summary + identity | — | — | — | — | — | Data reduction |
| Summary + gzip | — | — | — | — | — | Combined |
| Summary + br | — | — | — | — | — | Only where supported |
| Summary + 304 | — | 0 body | — | — | — | Conditional cache |

**Never average p95s across pods and report it as system-wide p95.** Aggregate histograms/distributions properly; and never declare compression a win when bytes shrink while CPU and p99 get worse. Confirm the load generator actually met target offered load before concluding.

## 18. Common Anti-Patterns

| Mistake | Harm | Fix |
| --- | --- | --- |
| Serializing full JPA entities | Overfetching, BOPLA leaks, N+1 | Explicit summary/detail DTOs |
| Treating `@JsonIgnore` as a DB projection | DB still reads unused columns | Repository projections |
| Turning `fields` into raw SQL | SQL injection, schema disclosure | Server-defined column allowlist |
| Unbounded `include/expand` | Query and JSON graph explosion | Cap depth, page size, and quotas |
| Gzipping every tiny response | Extra CPU and byte overhead | Enforce thresholds and MIME types |
| Re-gzipping ZIP/PNG/MP4 | Minimal gain, wasted CPU | Skip already-compressed formats |
| Double gzip in Spring and gateway | Broken `Content-Encoding`/`Content-Length` | Single clear compression owner |
| Sharing strong ETag across gzip/identity | Broken Range requests and caches | Per-variant validators |
| Forgetting `Vary: Accept-Encoding` | CDN serves wrong encoding | Negotiation-aware caching |
| Keying cache by `productId` without tenant | Private data leakage | Scope- and permission-aware cache keys |
| Turning off gzip only in Spring for BREACH | Edge may still compress | Audit the entire delivery path |
| Testing gzip only with MockMvc | Bypasses server compression layer | `RANDOM_PORT` / raw byte checks |
| Measuring only `Content-Length` | Chunked/streaming/proxies distort it | Measure actual bytes per layer |

## 19. Hands-On Exercise: Safely Optimizing the Product API

**Context:** Spring Boot 3 + PostgreSQL + gateway; a multi-tenant Product API exposes `id/name/price/currency/description/reviews/images`. The list view needs only four fields yet currently loads full entities, producing huge 20-item responses.

**Tasks (100 points):**

1. **Design – 25:** define list/detail payload budgets, distinguishing JSON vs. wire bytes; select summary/detail DTOs, limits/cursors, and a fieldset allowlist.
2. **Java/Spring – 30:** implement GET detail with `fields`, enforcing tenant + object ACL + field permissions; use repository projections to cut DB work rather than merely hiding JSON properties.
3. **HTTP/Security – 25:** configure gzip threshold and gateway ownership; demonstrate identity/gzip, `Vary`/`ETag`/`Cache-Control`, and 304 vs. 206; test unauthorized fields, cache isolation, and sensitive compression.
4. **Measurement/Testing – 20:** implement at least 12 tests from section 15, comparing Full/Summary × identity/gzip across bytes, p95, CPU, and DB queries; explain why fewer bytes do not guarantee better p99.

**Hint:** prioritize bounded collections and SQL projections first, then evaluate gzip for sufficiently large JSON. Field selectors must return only permitted fields and never `internalCost`. ETags and caches must align with representation and caller scope; avoid shared caches for private data. Never claim optimization success if queries still exhibit N+1 or compression CPU degrades latency.

## 20. Checklist and References

- [ ] Measure DB work, raw JSON bytes, encoded body bytes, p95/p99, and client parse cost separately.
- [ ] Use summary/detail DTOs and DB projections; avoid N+1 queries.
- [ ] Enforce limits/cursors on collections; cap depth and size on `include/expand`.
- [ ] Enforce allowlists, required IDs, and field-level ACLs on sparse fieldsets.
- [ ] Negotiate compression accurately via `Accept-Encoding`/`Content-Encoding`, MIME types, and size thresholds.
- [ ] Prevent double compression and mismatched headers across Spring, gateway, and CDN.
- [ ] Align `Vary`, `ETag`, conditional GET/304, and Range/206 per variant.
- [ ] Avoid forcing gzip on small streams or already-compressed images/video/ZIPs.
- [ ] Protect against compression side channels and decompression bombs.
- [ ] Test over real HTTP, checking raw/decoded bytes, multiple tenants, and quotas.
- [ ] Run repeatable benchmarks capturing CPU, latency, bytes, and DB cost.

**Remember:** eliminate unnecessary data first, then compress appropriately. A fast API must still satisfy **HTTP contracts, authorization rules, and verifiable improvements**.

**References:** RFC 9110 (Content-Encoding, Accept-Encoding, Range, 206/304), RFC 9111 (HTTP Caching, Vary), Spring Boot Server Compression/Spring MVC/Data/Security documentation, OpenAPI 3.1, MDN Content Negotiation/Content-Encoding, OWASP API Security (BOLA/BOPLA/resource consumption), and literature on BREACH/compression side channels.
