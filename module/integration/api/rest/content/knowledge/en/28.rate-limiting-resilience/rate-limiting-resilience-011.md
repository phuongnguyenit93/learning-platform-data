# Graceful degradation and conditions for returning reduced data

## 1. Context: not every dependency is equally critical

In the **INTEGRATION_API_REST** module, APIs need clear URIs, HTTP methods, status codes, data contracts, caching, authentication, and authorization. Yet an endpoint often aggregates data from multiple services: when **a secondary source fails**, must it break the entire response?

Consider **GET /api/v1/products/{id}/overview** in an e-commerce system:

- **Product Core**: ID, name, active price, currency, tenant visibility.
- **Ratings Service**: average rating and review count.
- **Recommendation Service**: behavior-based product suggestions.
- **Inventory Service**: stock counts used to confirm orders, not something that can be guessed arbitrarily.

If Ratings or Recommendation is overloaded, the UI can still show the **verified name and price** while hiding ratings/recommendations. That is **graceful degradation**. Conversely, if the system cannot verify the real price or product visibility permissions, returning a guessed price, unauthorized stale prices, or skipping permission checks is **semantically wrong and dangerous**.

**Learning outcomes:**

1. Classify **required data, optional data, staleness-permitted data, and non-fallback data** per operation.
2. Design conditions for returning **FULL**, **REDUCED**, **STALE**, or **UNAVAILABLE** without confusing errors with legitimate empty results.
3. Choose contract-compliant HTTP statuses, JSON metadata, headers, cache policies, and OpenAPI 3.1 schemas.
4. Place timeouts, circuit breakers, bulkheads, retry budgets, and feature flags on the right dependencies.
5. Write Java/Spring examples that keep authentication/authorization and core data consistent when optional dependencies fail.
6. Test degraded behavior, stale data, races, revoked permissions, cache isolation, and UI/client impact.

**Core thesis:** return a reduced response only when **all mandatory invariants still hold**, missing parts are explicitly flagged per contract, and clients are built to handle the reduced variant safely.

## 2. Distinguishing graceful degradation, fallback, and fail-closed

| Concept | Meaning in REST APIs | Example |
| --- | --- | --- |
| **FULL** | All required and optional sections in the contract succeeded completely | Product + ratings + recommendations |
| **REDUCED** | Preserves required data, omits certain optional capabilities with notice | Product + accurate price, no recommendations |
| **STALE** | Serves previously stored data within an allowed age policy, with source timestamp | Cached ratings from 2 min ago, within a 5-min limit |
| **FALLBACK** | Mechanism substituting a failing source with defined backup data/behavior | Ratings from cache instead of live service |
| **FAIL CLOSED** | When mandatory/safety conditions cannot be verified, **reject** rather than assuming allowed | Cannot verify access permission → do not return product |
| **UNAVAILABLE** | Cannot meet the contract's minimum viable representation; return error | Product Core down → 503 |
| **PARTIAL SUCCESS** | Independent operations in a group yield mixed outcomes | Batch item updates; not the same as a REDUCED representation |

**Subtlety:** a response can be both **REDUCED** (missing recommendations) and contain **STALE** ratings. Model **completeness** and **freshness** independently rather than cramming everything into a single boolean.

For optional lists, a **valid empty array** differs from **failed to load array**:

~~~json
{"recommendations":[]}
~~~

This can mean the engine ran and found **0** suggestions. If the dependency is down, returning the same empty array **without signaling degradation** misleads clients into believing computation finished. Explicitly signal omitted/unavailable sections in payload metadata.

## 3. Deciding what may degrade by business semantics

You cannot label a dependency “optional” globally across every endpoint. **The same data can be optional on a detail page yet mandatory in another operation.**

| Operation | Mandatory | Can degrade? | When mandatory data is missing |
| --- | --- | --- | --- |
| **GET /products/{id}/overview** | ID, name, publishable price/currency, read permission | Ratings, recommendations | 503 or exact auth/permission/not-found error |
| **GET /products/{id}/recommendations** | Recommendation results are the primary content | Never fake `[]` when service is down | 503 or contract-defined status |
| **POST /orders** | Verified price/tax/stock, idempotency, order permission, payment rules | Non-essential analytics/tracking | Never create orders with fake prices or stock |
| **GET /orders/{id}** | Owner/tenant ACL and accurate order state | Auxiliary graphics/suggestions if contracted | 401/403/404 or 503; never bypass ACL |
| **GET /dashboard** | Scope/tenant and defined core metrics | Secondary charts if flagged missing | 200 reduced or error if full fidelity is required |
| **POST /refunds** | Refund permission, amount, transaction state | Telemetry/marketing events unrelated to commit | Fail-closed; never simulate success |

**Classification rules:**

1. **Core** data is anything whose absence would violate business promises, legal/financial accuracy, or safety decisions.
2. **Optional** applies only when omission does not mislead the client about resource state and is documented.
3. **Stale** applies only with explicit max age, provenance, current read-permission checks, and proper invalidation.
4. **Security-critical** checks (JWT, tenant scope, ACL, consent, policy rules, price/payment validation) **must never fail open to “allow.”**
5. **Write side effects** require separate consistency and idempotency guarantees; degraded reads do not justify degraded writes.

### 3.1. Pre-fallback decision matrix

| Question | If “no” |
| --- | --- |
| Is all **mandatory** data fetched and validated? | Do not return reduced representation; error out |
| Are authentication, tenant, and object-level authorization still valid? | Return 401/403/404; no fallback |
| Is the missing section genuinely in the operation's **optional allowlist**? | Cannot omit that section |
| Does the client/contract define how to consume/render when missing? | Do not silently return REDUCED |
| If cached, is data within **staleness + scope** bounds? | Do not use that cache entry |
| Are timeouts, pending load, and fallback cascades bounded? | Fail fast or protect resources before enabling |
| Are metrics, alerts, kill switch, and FULL-recovery tests in place? | Not ready for production |

**Degradation is a conditional product policy**, not a catch-all `Exception` block hiding bugs.

## 4. Designing explicit FULL and REDUCED contracts

The illustrative resource has mandatory core fields:

~~~json
{
  "id": "11111111-1111-4111-8111-111111111111",
  "name": "Mechanical Keyboard",
  "priceMinor": 2590000,
  "currency": "VND"
}
~~~

When all sources succeed:

~~~http
GET /api/v1/products/11111111-1111-4111-8111-111111111111/overview HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "product": {
    "id": "11111111-1111-4111-8111-111111111111",
    "name": "Mechanical Keyboard",
    "priceMinor": 2590000,
    "currency": "VND"
  },
  "ratings": {
    "average": 4.6,
    "count": 123,
    "asOf": "2026-11-18T08:00:00Z"
  },
  "recommendations": [{"id": "SKU-123"}],
  "quality": {
    "completeness": "FULL",
    "omittedSections": [],
    "staleSections": []
  }
}
~~~

If the recommendation service times out while core and ratings are valid:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "product": {
    "id": "11111111-1111-4111-8111-111111111111",
    "name": "Mechanical Keyboard",
    "priceMinor": 2590000,
    "currency": "VND"
  },
  "ratings": {
    "average": 4.6,
    "count": 123,
    "asOf": "2026-11-18T08:00:00Z"
  },
  "recommendations": null,
  "quality": {
    "completeness": "REDUCED",
    "omittedSections": ["recommendations"],
    "staleSections": [],
    "reasonCodes": ["OPTIONAL_DEPENDENCY_UNAVAILABLE"]
  }
}
~~~

**Meaning:**

- **200 OK** is valid because the representation meets the endpoint's **minimum contract** and permits omitting optional fields.
- **recommendations: null + omittedSections** means no result due to an unavailable optional source, distinct from **[]** meaning zero recommendations were computed.
- **reasonCodes** are stable enums revealing no hostnames, stack traces, topology, or other tenants' permissions.
- **ratings.asOf** states the rating source's timestamp, not when the overview response was built; if ratings exceed max staleness under policy, either flag valid STALE or omit.
- Clients must render “Suggestions temporarily hidden” or omit the widget—**never** treat null as “zero suggestions exist” as a business fact.

**Never omit mandatory fields from JSON while still reporting FULL.** If product price cannot be retrieved, return an error—never set `priceMinor = 0` or `currency = null` misleading customers into thinking it is free.

### 4.1. Flexible consumption mode vs. strict full requirement

An API may define:

~~~http
GET /api/v1/products/{id}/overview?completeness=flexible
GET /api/v1/products/{id}/overview?completeness=full
~~~

- **flexible**: allows omitting allowlisted sections; server returns FULL or REDUCED with explicit status metadata.
- **full**: client requires every contracted section; if any is unavailable, **never return 200 reduced**, instead return 503/504 or defined error status with Problem Details.
- **Invalid value**: 400 with an appropriate error code.
- Query parameters produce distinct URIs per variant; if using a header to select mode, include it in **Vary** whenever responses are cacheable.

You can use RFC 7240 **`Prefer: return=minimal`** when requesting compact representations and **`Preference-Applied: return=minimal`** when honored. However, **`return=minimal` does not mean the server may drop optional sections because a dependency failed**. Keep payload optimization separate from failure-induced degradation in contracts rather than conflating `Prefer` with FULL/REDUCED.

## 5. HTTP status: never use 206 for JSON missing sections

| Situation | HTTP status | Rationale |
| --- | --- | --- |
| Core accurate, allowed optional missing | **200 OK** | Valid representation with metadata indicating REDUCED |
| Core accurate, optional from policy-compliant cache | **200 OK** | Either FULL + `staleSections` or REDUCED depending on missing parts |
| Core unavailable, no approved fallback | **503 Service Unavailable** | Fails minimum viable contract |
| Gateway request timed out waiting on upstream | **504 Gateway Timeout** | Appropriate when gateway genuinely timed out |
| Client requested `completeness=full` and optional failed | **503** per contract | Never silently return REDUCED when FULL was required |
| Resource not in scope | **404 Not Found** | Do not turn missing permissions/resources into degraded |
| Missing JWT/permission | **401/403** (or 404 to hide existence) | Fail-closed |
| Invalid input data | **400/422** per contract | Do not mask bad input with fallback |
| Async job accepted | **202 Accepted** | Final representation does not exist yet |
| Batch with per-item outcomes | **200** with per-item results | Do not invent arbitrary aggregation statuses |

**HTTP 206 Partial Content is reserved for partial representations delivered under HTTP Range semantics**, paired with headers like **Content-Range** or `multipart/byteranges`; **it is not for JSON missing recommendation or rating fields**. Returning 206 on reduced JSON breaks range caches and HTTP client semantics.

**207 Multi-Status** comes from WebDAV and is not a standard code for returning partial JSON overviews. **202 Accepted** fits deferred async processing, not 200 REDUCED.

When the API fails because it cannot provide core data:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "https://api.example.test/problems/representation-unavailable",
  "title": "Required product data unavailable",
  "status": 503,
  "code": "CORE_DATA_UNAVAILABLE"
}
~~~

Include **Retry-After** only when grounded in retry guidance, without promising exact recovery times. Not every 503 needs `Retry-After`. Moreover, **authn/authz checks must run before calling optional dependencies**, preventing a 403 from turning into a 200 with reduced data.

## 6. Freshness: when is stale data acceptable?

A common fallback is **application-layer stale-while-error**. It is not identical to HTTP cache **`stale-if-error`** (RFC 5861) or CDN behavior: each layer differs in conditions, cache keys, and authorization scope.

An **illustrative policy** requiring product-owner approval:

| Data | Max staleness | Rules |
| --- | ---: | --- |
| Public catalog name/images | 5 minutes per use case | Only if tenant/visibility matches and item wasn't unpublished |
| Rating score | 10 minutes | Explicit `asOf`; never fabricate 0 rating |
| Personalized recommendations | 2 minutes | Same user/tenant/consent/policy version only; consider omitting instead |
| Active price | **No stale** in operations requiring live pricing | Error if authorized source is unavailable |
| Checkout inventory | **No stale** | Never confirm holds from stale snapshots |
| Permissions/consent/tenant scope | **Never stale fail-open** | Verify current permissions; fail-closed |

When reading from cache:

1. Key by **tenant, resource, user/permission/consent context, projection/version**, and relevant parameters—never `productId` alone for private data.
2. Read cached values **only after current authentication and authorization**, never relying on permissions from cache-write time.
3. Verify **age** stays within budget using a trusted source timestamp; if missing, never assume fresh.
4. Distinguish **allowed-stale** data from **missing, corrupted, revoked, or invalid** entries.
5. Return **`asOf`/`staleSections`**, never pretending stale values are live.
6. Invalidate on product deletion, consent revocation, ACL changes, price updates, or tenant transfers.

Once authorized cached data expires, **omit the section or fail**, rather than stretching TTLs endlessly to inflate availability. Private responses can carry **`Cache-Control: private, no-store`** while still using controlled application-side caches; HTTP cache headers do not dictate internal Redis policies.

## 7. Degradation decision order: authorize first, fallback second

~~~mermaid
flowchart TD
    R[GET overview request] --> V[Validate input + authenticate]
    V --> A{Authorize tenant + product?}
    A -- No --> E[401 / 403 / 404]
    A -- Yes --> C[Load required core within deadline]
    C --> D{Core valid, current, and complete?}
    D -- No --> U[503 or permitted error]
    D -- Yes --> O[Fetch optional sources with budgets]
    O --> F{Every optional source succeeded?}
    F -- Yes --> FULL[200 FULL]
    F -- No --> P{Optional failure and fallback allowed?}
    P -- Yes --> S[Use bounded stale or omit optional]
    S --> RED[200 REDUCED / freshness metadata]
    P -- No --> ERR[503 when full required, or policy error]
~~~

**Never catch every exception and return 200.** Degradable errors must belong to an explicit **allowlist** (e.g., transient timeout/503 from recommendation service). **401/403** errors, schema/contract violations, cross-tenant data, integrity errors, and programming bugs are **never** valid triggers for fallback.

### 7.1. Defining the minimum viable representation

Before implementation, write a **minimum data contract** per operation:

- List of **required fields and invariants** (price, currency, visibility, identifier).
- **Optional sections** allowed to be absent and how omission/empty/stale is represented.
- **Max age**, ownership/consent checks, and consistency with core data.
- HTTP behavior when clients request **full**.
- Time budgets for core, optional, total operation, and retries.
- Storage/cache/tracing rules and feature-flag rollback controls.

An endpoint lacking an explicit minimum data contract **should not auto-degrade** merely because a dependency went down.

## 8. Java/Spring: composing accurate core with bounded optional data

Skeleton uses **Spring Boot 3 / Java 17+** to clarify boundaries and policies; repositories, gateways, and exceptions represent domain classes to implement in a real project.

### 8.1. DTOs separating real, reduced, and stale data

~~~java
public record ProductCore(
        UUID id, String name, long priceMinor, String currency) {}

public record Ratings(
        Double average, int count, Instant asOf) {}

public record Recommendation(
        UUID id, String label) {}

public record RepresentationQuality(
        String completeness,
        List<String> omittedSections,
        List<String> staleSections,
        List<String> reasonCodes) {}

public record ProductOverview(
        ProductCore product,
        Ratings ratings,
        List<Recommendation> recommendations,
        RepresentationQuality quality) {}
~~~

DTO invariants: **product** is always present; **ratings/recommendations** may be null **only when** the corresponding name appears in `omittedSections`. An empty recommendations list **[]** is a valid computed result, not a dependency failure. **`Ratings.average = null`** with count 0 can represent genuinely zero reviews, distinct from omitting ratings altogether.

Add **JSON Schema/Bean Validation** and integration tests to ensure serialization upgrades never break these invariants.

### 8.2. Service classifying failures before fallback

~~~java
@Service
public class ProductOverviewService {
    private final AuthorizedProductReader productReader;
    private final RatingsGateway ratingsGateway;
    private final RecommendationGateway recommendationGateway;

    public ProductOverviewService(
            AuthorizedProductReader productReader,
            RatingsGateway ratingsGateway,
            RecommendationGateway recommendationGateway) {
        this.productReader = productReader;
        this.ratingsGateway = ratingsGateway;
        this.recommendationGateway = recommendationGateway;
    }

    public ProductOverview load(
            Caller caller, UUID productId, boolean requireFull) {

        // MANDATORY step: check permissions and read scoped core.
        // Any auth/core error propagates out; NO fallback.
        ProductCore core =
            productReader.requireCurrentVisible(caller, productId);

        List<String> omitted = new ArrayList<>();
        List<String> reasons = new ArrayList<>();
        Ratings ratings = null;
        List<Recommendation> recommendations = null;

        try {
            ratings = ratingsGateway.fetch(caller, productId);
        } catch (OptionalDependencyUnavailableException ex) {
            omitted.add("ratings");
            reasons.add("OPTIONAL_DEPENDENCY_UNAVAILABLE");
        }

        try {
            recommendations = recommendationGateway.fetch(
                caller, productId);
        } catch (OptionalDependencyUnavailableException ex) {
            omitted.add("recommendations");
            if (!reasons.contains("OPTIONAL_DEPENDENCY_UNAVAILABLE")) {
                reasons.add("OPTIONAL_DEPENDENCY_UNAVAILABLE");
            }
        }

        if (requireFull && !omitted.isEmpty()) {
            throw new RequiredRepresentationUnavailableException();
        }

        return new ProductOverview(
            core, ratings, recommendations,
            new RepresentationQuality(
                omitted.isEmpty() ? "FULL" : "REDUCED",
                List.copyOf(omitted),
                List.of(),
                List.copyOf(reasons)));
    }
}
~~~

**Contracts to implement:**

- **AuthorizedProductReader.requireCurrentVisible** must read core **after authentication/tenant/ACL checks** from an authoritative source, returning 401/403/404 per privacy policy. Never fetch core from an unscoped cache or swallow 404.
- **RatingsGateway/RecommendationGateway** must bound timeouts, connection pools, and fallback budgets; for private data, pass verified delegated context or invoke services per policy rather than trusting userId in bodies.
- Catch only **OptionalDependencyUnavailableException** explicitly mapped by the gateway from policy-allowed transient timeouts, open circuits, or 503/429s. **Never catch generic `Exception`** and return 200: schema failures, 401/403 auth errors, cross-tenant data, bugs, and integrity violations must be surfaced and investigated.
- If policy permits cached ratings, the gateway can return **Ratings** with freshness metadata, and the service must populate **staleSections** (rather than always returning `List.of()` as in this cacheless skeleton).
- Sequential calls are easy to read yet add latency when both optional services lag; run them in parallel with a **shared deadline**, cancellation, and concurrency caps once tested.
- Price, currency, and view permissions must follow **the same consistency contract**. If Product Core fails verification, never substitute `priceMinor = 0`.

### 8.3. Controller and HTTP response

~~~java
@RestController
@RequestMapping("/api/v1/products")
public class ProductOverviewController {
    private final ProductOverviewService service;
    private final CallerResolver callerResolver;

    @GetMapping("/{id}/overview")
    public ResponseEntity<ProductOverview> getOverview(
            @PathVariable UUID id,
            @RequestParam(defaultValue = "flexible")
                String completeness,
            Authentication authentication) {

        boolean requireFull;
        if ("full".equals(completeness)) {
            requireFull = true;
        } else if ("flexible".equals(completeness)) {
            requireFull = false;
        } else {
            throw new InvalidCompletenessModeException();
        }

        Caller caller = callerResolver.require(authentication);
        ProductOverview result =
            service.load(caller, id, requireFull);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(result);
    }
}
~~~

**`Caller`, `CallerResolver`, and custom exceptions are defined in the real application.** `SecurityFilterChain` must verify Bearer JWTs before reaching the controller; method/object permissions are also enforced in `productReader`. Missing tokens must never reach optional sources or return cached products as 200.

Implement **`@RestControllerAdvice`** mapping `RequiredRepresentationUnavailableException` to **503 Problem Details** so clients distinguish full-mode failures rather than getting 200 REDUCED. Avoid a catch-all handler that turns **`AccessDeniedException`** into 503.

## 9. Where do timeouts, circuit breakers, bulkheads, and retries belong?

Fallback only works when failures are **detected within bounded time and resources**. For example, an endpoint with a **700 ms** total budget might allocate ~350 ms to core and **200–300 ms max** to parallel optional ratings and recommendations. These are load-test assumptions, not universal presets.

| Mechanism | Purpose | Cannot do alone |
| --- | --- | --- |
| **Timeout/deadline** | Avoids waiting indefinitely on optional upstreams | Cannot roll back already-committed upstream transactions |
| **Circuit breaker** | Temporarily stops calling failing sources by threshold | Cannot prove cached data is valid or caller is authorized |
| **Bulkhead** | Prevents optional dependencies from exhausting threads/connections | Cannot fix core consistency |
| **Bounded queue/pool acquisition timeout** | Reduces overload and queue waits | Does not replace retry budgets |
| **Retry + jitter** | Recovers brief transient glitches | Risks amplifying load when upstream is down |
| **Feature flag/kill switch** | Disables non-essential widgets/adapters | Must never disable security checks |
| **Fallback cache** | Serves bounded stale data per policy | Does not guarantee current permissions or prices |

**Mental ordering:** validate/auth → mandatory core → check remaining deadline → call optional via bulkhead/timeout/circuit → on classified optional failure, apply approved fallback → compose representation/metadata → enforce cache/HTTP contract. Exact framework decorator order varies, yet these invariants stay fixed.

### 9.1. WebClient recommendation call with target timeout

~~~java
public Mono<List<Recommendation>> getRecommendations(UUID productId) {
    return webClient.get()
        .uri("/internal/products/{id}/recommendations", productId)
        .retrieve()
        .bodyToFlux(Recommendation.class)
        .collectList()
        .timeout(Duration.ofMillis(250));
}
~~~

This reactive snippet **illustrates timeout only**, omitting service-to-service auth, bulkheads, exception mapping, and response size caps. On timeout, `Mono` signals an error—**which does not mean the server canceled business execution**. In Spring MVC, blocking must occur behind measured thread budgets; never block event loops. With Resilience4j, configure **separate instances per optional dependency** so failing recommendations never trip Product Core's circuit breaker.

**Never write unconditional `onErrorResume(error -> Mono.just(Collections.emptyList()))`**, which collapses timeouts, 401, 403, 500, JSON errors, and missing permissions into an empty list. Instead, translate only approved **transient** faults into `OptionalDependencyUnavailableException` so the service marks the section omitted.

### 9.2. Choosing upstream-safe retries

- Optional read GETs may retry **at most once** on transient faults if deadline and bulkhead capacity remain. Use backoff/jitter, honoring `Retry-After` on 429/503 where appropriate.
- Never retry 400/401/403 or schema errors as if they were transient network glitches; these need investigation rather than masking.
- Multi-layer retries (gateway, service client, SDK) invite **retry storms**. Cut attempts when circuits open; size retry budgets across **queue wait + timeouts + backoff**.
- For order-creating POSTs, never fake “201 from queue” without proper async/idempotency contracts; `202 Accepted` applies only when work was genuinely accepted for deferred processing.

### 9.3. Fallbacks must not trigger a heavier dependency

If Recommendation fails and its fallback immediately calls Search, then Analytics, then User Profile, degradation causes a **dependency cascade** and failure amplification. Fallbacks must be **cheaper, bounded, and side-effect-free**—such as omitting the widget or reading a scope- and TTL-checked cache. If the fallback itself fails, omit the section per policy rather than looping.

## 10. Is reduced mode triggered by system state or client preference?

There are two triggers:

**Proactive degradation (load shedding):** the system monitors upstream p95, queue depth, saturation, or circuit state and **skips optional work** before it stalls core—without waiting for every request to time out. Requires clear thresholds, hysteresis/cooldowns, and controlled recovery to avoid second-by-second FULL ↔ REDUCED flapping.

**Reactive degradation:** an optional call timed out, returned 503, or hit an open circuit, so the service omits the section or uses policy-compliant cache. Every failure must emit metrics rather than hiding behind silent 200 successes.

**Client preferences** can narrow allowed modes:
- `flexible`: server may return reduced when optional fails.
- `full`: missing optional must return **503** per contract, never 200 even if core succeeded.
- Clients may also request fewer sections to save bandwidth (**projection/minimal**) when healthy. Never confuse **client didn't ask for it** with **server failed to provide it**.
- If legacy clients cannot parse reduced mode, migrate safely via **API versioning, media-type profiles, or opt-in** rather than abruptly turning required fields nullable.

### 10.1. Metadata flags without leaking topology

Helpful fields for frontends and telemetry:

| Field | Example | Rule |
| --- | --- | --- |
| `quality.completeness` | FULL / REDUCED | Describes current representation |
| `quality.omittedSections` | ["recommendations"] | Published enum/allowlist |
| `quality.staleSections` | ["ratings"] | Only when stale data is policy-permitted |
| `ratings.asOf` | ISO-8601 timestamp | Source data timestamp |
| `quality.reasonCodes` | OPTIONAL_DEPENDENCY_UNAVAILABLE | Stable code; no internals leaked |
| `X-Request-Id` | Request ID for audit/tracing | Not a secret or authorization proof |
| `Retry-After` | On 503/429 when grounded | Never promise guaranteed recovery |

Never return **cluster names, backend IPs, internal circuit breaker details, other accounts' userIds, or internal S3 paths**. Frontends need to know what is missing, not infrastructure topology.

## 11. Security in degraded mode

The gravest vulnerability is **failing open when a security dependency is down**. Example:

~~~java
// WRONG: an authorization service error does not mean allow.
try {
    policy.requireCanRead(caller, productId);
} catch (Exception ignored) {
    return cachedProduct; // Can leak another tenant's data.
}
~~~

Security invariants:

1. **JWT/session stays verified**; never skip token validation because a gateway/AuthZ service is overloaded.
2. **Tenant + BOLA/BOPLA** apply across core and every optional source; caches must never return another caller/tenant's data.
3. If personalization consent is revoked, **cached recommendations must stop serving** even during gateway failures.
4. **Reduced schemas grant no extra permissions**: data classification applies identically to FULL and REDUCED.
5. **Load-shedding feature flags** toggle only optional widgets/tasks—never validation, security auditing, rate limits, or mandatory fraud checks.
6. Any fallback to **public recommendations** must not leak personal data; verify source/publicness and policy.
7. **Cookie-based** APIs still require CSRF protection on unsafe methods; CORS does not grant authorization.
8. Errors and telemetry must never echo access tokens, other users' profiles, sensitive amounts, or raw requests.

### 11.1. Never let HTTP caching serve unauthorized variants

- Private and multi-tenant data: **`Cache-Control: private, no-store`** for sensitive payloads.
- For cacheable public data, cache keys must include **projection, mode (full/flexible), locale, authorization scope if any, and freshness version**.
- Never let a CDN cache a REDUCED response under a shared URL and keep serving degraded payloads to everyone after upstream recovers without proper TTL/invalidation.
- **ETag** must reflect the exact variant representation and publication state; never reuse FULL's ETag for a REDUCED body.
- **304 Not Modified** applies only when the validator matches the selected representation and passes current authorization/cache rules—never use 304 to bypass permissions.
- Never return **206 Partial Content** for JSON missing sections, as it corrupts range caches.

## 12. Observability, SLOs, and activation thresholds

Returning 200 REDUCED keeps aggregate HTTP 2xx high even as users lose features. Measure **core availability** and **FULL-experience availability** separately.

| Metric | Meaning |
| --- | --- |
| **response.full.count / reduced.count / error.count** | Breakdown of representation quality |
| **degradation.reason** | Timeout, circuit open, bulkhead reject, stale fallback |
| **omittedSections per endpoint** | Which features are currently missing |
| **optional dependency latency/error/timeout** | Failure source and trend |
| **core latency / total latency p95/p99** | Confirms core is actually protected |
| **stale value age p95/max** | Confirms staleness stays within policy |
| **bulkhead active/queue/rejected** | Confirms queues stay bounded |
| **circuit state transitions** | Detects flapping vs. prolonged outages |
| **client mode full/flexible** | Verifies adherence per caller group |
| **auth denial rate and cache isolation failures** | Confirms security remains intact |

Use metric labels for **route template, optional section, reason code, and environment**—never high-cardinality/PII fields like `productId`, `userId`, tokens, or raw URLs.

**Illustrative operational triggers:**

- If Recommendation p95 or error rate spikes past threshold for a sustained window, enable **`disableRecommendations`** for a targeted traffic slice.
- Keep serving core, watch FULL/REDUCED ratios, and log flag activation with an accountable owner.
- Once upstream stays healthy across consecutive windows, restore gradually via canary with hysteresis to prevent rapid toggling.
- If **core error/latency** climbs or reduced rate breaches product/SLO thresholds, alert and shed load rather than clinging to 200 at all costs.

**Never count REDUCED responses under “100% features healthy.”** Report **core reliability**, **full-fidelity rate**, and **degraded experience rate** separately so outages are never masked.

## 13. OpenAPI 3.1 for FULL and REDUCED

Contracts must show **core is always present**, optional sections are **nullable when omitted**, and **quality metadata is required**. Turning previously required fields nullable breaks older clients; version or opt-in cleanly when evolving contracts.

~~~yaml
openapi: 3.1.0
info:
  title: Product Overview API
  version: 1.0.0
paths:
  /api/v1/products/{id}/overview:
    get:
      operationId: getProductOverview
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
        - in: query
          name: completeness
          schema: { type: string, enum: [flexible, full], default: flexible }
      responses:
        '200':
          description: FULL or REDUCED per quality.completeness
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Overview' }
        '400': { description: Invalid input }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Product not published }
        '503':
          description: Core failure or unable to satisfy full mode
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    Core:
      type: object
      required: [id, name, priceMinor, currency]
      properties:
        id: { type: string, format: uuid }
        name: { type: string, minLength: 1 }
        priceMinor: { type: integer, format: int64, minimum: 0 }
        currency: { type: string, minLength: 3, maxLength: 3 }
    Ratings:
      type: object
      required: [count, asOf]
      properties:
        average: { type: [number, 'null'], minimum: 0, maximum: 5 }
        count: { type: integer, minimum: 0 }
        asOf: { type: string, format: date-time }
    Quality:
      type: object
      required: [completeness, omittedSections, staleSections]
      properties:
        completeness: { type: string, enum: [FULL, REDUCED] }
        omittedSections:
          type: array
          uniqueItems: true
          items: { type: string, enum: [ratings, recommendations] }
        staleSections:
          type: array
          uniqueItems: true
          items: { type: string, enum: [ratings, recommendations] }
        reasonCodes:
          type: array
          items: { type: string }
    Overview:
      type: object
      required: [product, ratings, recommendations, quality]
      properties:
        product: { $ref: '#/components/schemas/Core' }
        ratings:
          anyOf:
            - $ref: '#/components/schemas/Ratings'
            - type: 'null'
        recommendations:
          anyOf:
            - type: array
              items:
                type: object
                required: [id]
                properties:
                  id: { type: string, format: uuid }
            - type: 'null'
        quality: { $ref: '#/components/schemas/Quality' }
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
~~~

**Note:** This schema enforces field types, not the cross-field invariant that **every null section appears in `omittedSections`**; enforce that with validation and contract tests. **`recommendations=[]`** is a valid computed empty result, not a failure. There is no **206** response because HTTP Range is unused. In production, add `Cache-Control`/ETag headers, JSON examples, and actual security scopes.

## 14. Testing degraded mode and recovery

Do not just mock a dependency returning null. Test **real timeouts, open circuits, stale caches, authorization, optimistic consistency**, and gateway/controller HTTP responses.

### 14.1. Unit testing policy with JUnit/Mockito

~~~java
@Test
void recommendationTimeoutKeepsCoreAndMarksReduced() {
    UUID id = UUID.randomUUID();
    Caller caller = validCaller();
    ProductCore core = new ProductCore(id, "Keyboard", 2590000, "VND");

    when(productReader.requireCurrentVisible(caller, id))
        .thenReturn(core);
    when(ratingsGateway.fetch(caller, id))
        .thenReturn(new Ratings(4.6, 123, Instant.now()));
    when(recommendationGateway.fetch(caller, id))
        .thenThrow(new OptionalDependencyUnavailableException());

    ProductOverview result = service.load(caller, id, false);

    assertEquals(core, result.product());
    assertEquals("REDUCED", result.quality().completeness());
    assertNull(result.recommendations());
    assertTrue(result.quality().omittedSections()
        .contains("recommendations"));
}
~~~

This is a **test skeleton**: add fixtures, imports, and constructor wiring. Use WireMock/MockWebServer with a 1-second delay against a 250 ms optional budget to verify **the service does not wait the full second**. Use fault proxies for connect stalls and bulkhead saturation, and MockMvc with a real `SecurityFilterChain` for authn/authz and status mapping.

### 14.2. Minimum test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| R01 | All dependencies healthy | **200 FULL** |
| R02 | Recommendation computes empty list | FULL, recommendations **[]**, not omitted |
| R03 | Recommendation times out | **200 REDUCED**, null, accurate `omittedSections` |
| R04 | Ratings fails; cache within TTL and scope | Accurate `asOf`/`staleSections` |
| R05 | Cache past TTL, tenant/consent changed | Unauthorized cache entry is not served |
| R06 | Product Core unavailable | **503**, never fabricates price 0 |
| R07 | `completeness=full`, optional times out | 503, never returns 200 REDUCED |
| R08 | Missing/bad JWT or wrong tenant | **401/403/404**, no fallback served |
| R09 | Optional returns 401/403 or corrupt schema | Not swallowed into empty success |
| R10 | Ratings genuinely has zero reviews | `count=0`, not confused with omitted |
| R11 | Client/cache receives FULL then REDUCED | ETag/cache semantics distinguish variants |
| R12 | Server returns 206 for partial JSON | Test catches contract violation |
| R13 | Circuit open, bulkhead queue full | Fails fast; core p95 stays in budget |
| R14 | Circuit closes after recovery | Returns to FULL with cooldown, no flapping |
| R15 | Retries on optional 429/503 | Attempts and deadline remain bounded |
| R16 | Product/ACL changes after cache write | Stale data never leaks across revoked access |
| R17 | Checkout missing live stock/price | Fails closed; creates no transaction |
| R18 | Error responses/metrics | Never leaks tokens/hostnames/PII |

**Testing across multiple users, tenants, consent revocations, concurrent policy updates, and high load** is essential to prove reduced responses are safe. A high 2xx rate proves neither data isolation nor full feature health.

## 15. Exercise: resilient Product Overview within 700 ms

An API aggregates **Product Core, Ratings, and Recommendations**. Core holds live price; Ratings allows up to **10 minutes** of cache staleness; Recommendations may be omitted. Clients pass **`completeness=full|flexible`**. **`POST /orders`** requires live stock and price and must never degrade either.

**Tasks (100 points):** (1) **Policy – 25:** define minimum contract, optional sections, TTLs, and four mandatory fail-closed conditions. (2) **HTTP/OpenAPI – 25:** write FULL, REDUCED, and 503 responses; explain why null differs from `[]` and why 206 is invalid. (3) **Java/Spring – 30:** design controller/service/gateway with JWT/tenant checks, optional timeout/circuit/bulkhead, no broad `Exception` catch, and full mode. (4) **Security/testing – 20:** at least ten tests covering core errors, timeouts, stale/revoked caches, cross-tenant isolation, recovery, and checkout.

**Solution hints:** always authenticate and load live core first. Optional sources get isolated budgets; failing recommendations are omitted and flagged; cached ratings serve only with matching **scope, asOf, and TTL** and stale marking. Full mode rejects omissions; checkout fails if price/stock cannot be verified. Measure **core latency, full-fidelity rate, reduced rate, and error rate** independently.

## 16. Checklist and references

- [ ] Endpoint defines a **minimum data contract** and allowlist of omittable sections.
- [ ] Core, security, consent, or data-integrity errors never become 200.
- [ ] FULL/REDUCED/STALE are distinct; genuine empty values are not mislabeled as dependency outages.
- [ ] Reduced 200 carries metadata; full mode and 503 are explicit; **never use 206** for partial JSON.
- [ ] Cache TTL, `asOf`, tenant/permission scope, and invalidation are verified.
- [ ] Optional dependencies have independent timeouts, retry budgets, bulkheads, and circuits.
- [ ] Feature flags have guardrails, rollback, and controlled recovery.
- [ ] Responses, errors, and metrics leak no internal details.
- [ ] Fault injection, contract tests, security tests, and load tests exist.

**Remember:** graceful degradation is not **returning 200 at any cost**. Drop only **genuinely optional** parts, preserve business and security invariants, and **explicitly tell the client what was lost or stale**.

**Sources:** RFC 9110 (HTTP Semantics, 206/Range), RFC 9111 (HTTP Caching), RFC 5861 (stale cache extensions), RFC 7240 (Prefer), RFC 9457 (Problem Details); OpenAPI 3.1; Spring Framework/Boot; Resilience4j; and OWASP API Security Top 10.
