# Fallbacks, Stale Data, and Conditions for Accepting Degraded Results

When a dependent service slows down or goes offline, an HTTP client does not always have to fail the entire application feature. A catalog page can still display cached entries; an aggregation page can return the available sections; a non-essential recommendations widget can temporarily hide itself. Those choices are **fallbacks** and **degraded responses**.

However, returning stale data can be more dangerous than returning an explicit error. Stale stock prices/quantities can cause overselling; stale permissions can grant access after revocation; stale account balances can lead users to wrong financial decisions. Consequently, a fallback is only sound when the application knows **which data is allowed to be stale, how old it may be, who may receive it, and how degradation must be communicated**.

This lesson belongs to the **Circuit Breakers and Isolation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. It situates fallbacks within reliable HTTP client design: circuit breakers, timeouts, caches, secondary data sources, business constraints, security, observability, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish fallbacks, stale caches, default values, partial responses, and secondary data sources.
2. Explain how a circuit breaker blocks calls to a failing upstream without deciding the fallback itself.
3. Define freshness budgets and maximum staleness per data category.
4. Design degraded-result contracts carrying provenance, data age, and reason metadata.
5. Identify which errors permit fallbacks and which must fail fast.
6. Prevent fallbacks from crossing tenant, authentication, authorization, or business-consistency boundaries.
7. Compose caches, timeouts, retries, and circuit breakers in the right order.
8. Test stale data, cache misses, cache failures, open circuits, cancellation, and upstream recovery.

## 2. What Is a Fallback—and What Is It Not?

A **fallback** is behavior substituting for a dependency call's result when the primary outcome cannot be delivered as requested. Fallbacks can draw from caches, secondary sources, default data, or explicitly defined partial results.

~~~text
                         Caller
                            |
                            v
                     Integration service
                            |
                            v
                     Circuit breaker
                            |
                 +----------+----------+
                 |                     |
              CLOSED                OPEN
                 |                     |
                 v                     v
          Call upstream          Skip upstream call
                 |                     |
           +-----+------+              |
           |            |              |
        Success    Error/timeout       |
           |            |              |
           v            v              |
       Fresh data    Fallback policy <-+
                        |
                +-------+-------+
                |       |       |
              Cache  Secondary  Default/
              stale   source    partial
                |       |       |
                +-------+-------+
                        |
                        v
               Check acceptance rules
                        |
                 +------+------+
                 |             |
               Accept        Reject
                 |             |
                 v             v
          Degraded result   Fail explicitly
~~~

| Concept | Meaning | Example |
| --- | --- | --- |
| **Fallback** | Replacement strategy when primary result is unavailable | Reading cache when catalog API times out |
| **Stale data** | Data from a valid origin that is older than current time | Catalog snapshot fetched from upstream 90 seconds ago |
| **Default value** | Business-contract fallback value | Hiding the recommendations section when recommendation API fails |
| **Partial response** | Returning only sections successfully retrieved | Dashboard displays catalog while omitting analytics |
| **Secondary source** | Independent data source or backup replica | Reading a read-only replica when primary fails |
| **Degraded result** | Result explicitly marked degraded, with metadata | Stale data, cache source, 90-second age |

**Fallback does not mean "swallow the exception and return HTTP 200."** Callers need to know whether results are complete and fresh. If a contract returns only a plain DTO, consumers can mistake cached snapshots for freshly verified data.

## 3. Circuit Breakers and Fallbacks Have Two Separate Responsibilities

A circuit breaker tracks dependency call outcomes and adjusts its state:

- **CLOSED:** permits calls to upstream and records outcomes.
- **OPEN:** fails fast on new calls during the wait period, sparing the failing upstream further load.
- **HALF_OPEN:** lets a limited number of probe calls through to check whether upstream has recovered.

A circuit breaker **does not know** which cache is appropriate, which data may be stale, or which defaults are safe. Those decisions belong to the fallback and business layers.

~~~text
Caller
  |
  v
Fallback policy
  |
  v
Circuit breaker
  |
  v
Upstream API

If circuit OPEN or upstream fails:
Fallback policy -> Cache / secondary / partial / explicit error
~~~

Order matters:

1. Request passes through the circuit breaker.
2. If permitted, the HTTP client calls upstream.
3. Circuit breaker records success or failure per configuration.
4. Outer layer decides whether to apply fallback upon eligible failures.

If fallback sits **inside** what the circuit breaker measures, upstream failures can turn into successful fallback values before the breaker ever sees them. Then the breaker never opens despite persistent upstream failures. Normally, let the breaker observe raw failures first, then apply fallback outside.

## 4. Fallback Types and Usage Conditions

| Type | When suitable | Required conditions |
| --- | --- | --- |
| **Stale cache** | Slowly changing reference data tolerating bounded staleness | Timestamp/version, max staleness, properly scoped cache key |
| **Secondary read source** | Independent replica or backup source available | Known replication lag, consistency guarantees, and access permissions |
| **Static/default value** | Non-critical feature has a safe default | Clear business meaning; never impersonates real live data |
| **Partial result** | Aggregation across multiple independent services | Per-section status, completeness, and explicit error reporting |
| **Graceful rejection** | No safe replacement result exists | Understandable error allowing callers to retry later |

### Suitable Examples

- A product page showing cached descriptions and images briefly.
- An internal dashboard showing recent figures labeled "updated at…".
- A recommendations panel hiding itself when the recommendation service is unavailable.
- A reporting job returning a partial result clearly flagging incomplete sources.

### Usually Unsuitable Examples

- Using stale inventory counts to confirm an order is definitely in stock.
- Using cached permissions to bypass current authorization checks.
- Using stale balances to approve a payment or money transfer.
- Using an old shipping address right after the user updated it.
- Returning default "success" for a write operation when server outcome is unknown.

**Rule:** whenever stale data could alter irreversible decisions, permissions, money, stock commitments, or transaction state, prioritize authoritative verification or explicit failure.

## 5. Freshness Budgets and Maximum Staleness

Avoid one global TTL for every cache. Each data category needs a **freshness budget** (how long data is considered fresh) and **maximum staleness** (the upper age limit still acceptable in fallback).

Illustrative examples:

| Data | Desired freshness | Max fallback staleness | Rationale |
| --- | ---: | ---: | --- |
| Product description | 5 minutes | 24 hours | Rarely changes, low risk |
| Categories/tags | 1 minute | 1 hour | Safely displayed temporarily |
| Reference exchange rate | 10 seconds | 60 seconds | Must display indicative/reference warning |
| Display-only stock | 5 seconds | 30 seconds | Informational only; never confirms checkout |
| Access permissions | Per auth policy | **Never use stale to grant access** | Access may have been revoked |
| Balance/payment state | Per transaction | **Never use stale for write decisions** | Financial correctness |

Numbers above are discussion examples, not universal standards. Business and data owners must approve limits based on stale-data impact.

### Computing Data Age

Given a snapshot fetched from origin at `fetchedAt`, data age is:

\[
\text{age} = \text{now} - \text{fetchedAt}
\]

Baseline condition to serve stale cache:

\[
0 \leq \text{age} \leq \text{maximumStaleness}
\]

If `fetchedAt` lies in the future due to clock skew, timestamps are missing, or metadata is corrupt, never treat it as fresh. Flag it untrusted or reject fallback per policy.

**Data age is not the same as replication lag.** A replica read just now may still hold hours-old data. For secondary sources, track data metadata/versions or replication lag rather than replica connection time alone.

### Cache TTL and Stale Fallback Need Not Match

A cache may distinguish:

- **Fresh TTL:** duration considered fresh for normal responses.
- **Stale retention:** how long stale snapshots are retained for outage fallbacks.
- **Maximum staleness:** final business cutoff; older snapshots must be rejected.

For example, data stays fresh for 5 minutes, cached up to 24 hours for diagnostics/refresh, yet eligible for fallback only up to 1 hour. Past 1 hour, it must never be returned as a business result.

## 6. Degraded Result Contracts Must Tell the Truth About Provenance

A bare DTO like `ProductCatalog` cannot convey whether data came from upstream or stale cache. Wrap results in an envelope:

~~~java
import java.time.Duration;
import java.time.Instant;

public record DataResult<T>(
        T data,
        boolean degraded,
        String source,
        String origin,
        Instant observedAt,
        Duration age,
        String degradationReason) {
}
~~~

Two example payloads:

~~~json
{
  "data": {"productId": "P-42", "name": "USB-C adapter"},
  "degraded": false,
  "source": "catalog-api",
  "origin": null,
  "observedAt": "2026-12-11T09:00:00Z",
  "age": "PT0.2S",
  "degradationReason": null
}
~~~

~~~json
{
  "data": {"productId": "P-42", "name": "USB-C adapter"},
  "degraded": true,
  "source": "cache",
  "origin": "catalog-api",
  "observedAt": "2026-12-11T08:58:00Z",
  "age": "PT2M",
  "degradationReason": "UPSTREAM_UNAVAILABLE"
}
~~~

Field names and JSON formats must follow your real API contract. Here `observedAt` is when the snapshot came from the origin, not when the fallback read the cache. Add `fetchedAt`, `version`, `completeness`, or `correlationId` if consumers need them.

### Minimum Recommended Metadata

- **`source`:** upstream, cache, secondary replica, or default.
- **`degraded`:** whether the response is degraded.
- **`age`/`fetchedAt`:** when data was updated and how old it is.
- **`reason`:** timeout, circuit open, rate limited, secondary source lag…
- **`completeness`:** full or partial.
- **`version`/`ETag`:** when version comparison matters.

Never leak internal hostnames, stack traces, tokens, PII-bearing cache keys, or raw exception messages in public responses. Consumers need stable reason codes, not infrastructure internals.

## 7. Conditions for Accepting Stale Data

Before returning stale data, verify every applicable condition:

1. **Operation type:** approved read paths only; never use stale data to confirm mutations.
2. **Age:** non-negative and within the data type's maximum staleness.
3. **Scope:** cache keys include tenant, user/permission scope, locale, version, and result-shaping filters.
4. **Authorization:** current permissions verified; stale business data never replaces authorization checks.
5. **Consistency:** no newer version or recent transaction change invalidated the cached view.
6. **Completeness:** payload holds all fields required for the current action.
7. **Provenance:** cache/replica comes from a trusted origin, not corrupted or invalidated entries.
8. **Expiration:** data has not exceeded legal, regulatory, or retention limits.
9. **Contract:** consumers understand degradation flags and handle them safely.
10. **Deadline:** reading fallback and returning still fits inside the caller's deadline.

### Decision Matrix

| Scenario | Fallback? | Behavior |
| --- | --- | --- |
| GET catalog, 30s cache, 5m max stale | Possible | Return degraded result with age/source |
| GET catalog, 2h cache, 5m max stale | No | Return upstream/degraded unavailable error |
| GET catalog, user permission just revoked | No | Current authorization governs; never use stale data to grant access |
| POST create order, upstream timeout | Never fake result from stale data | Reconcile via idempotency key |
| GET display-only stock, 10s cache | Possible per contract | Label "indicative"; never confirm checkout |
| GET balance for funds transfer | No | Requires fresh authoritative data |
| Content recommendations fails, default is hide | Possible | Return default marked degraded if needed |
| Cache missing or corrupt | No | Fail explicitly or use verified alternate source |

## 8. Which Errors Should Trigger Fallbacks?

Fallbacks must depend on **error classification**, never a blanket `catch (Exception)`.

| Error group | Example | Stale fallback usually appropriate? |
| --- | --- | --- |
| Upstream timeout | Identified read/response timeout | Possible, if data tolerates staleness |
| Circuit open | Circuit breaker rejects new request | Possible, if cache is fresh enough and properly scoped |
| Connection refused/reset | Upstream temporarily unreachable | Possible per policy |
| HTTP 503 | Service unavailable | Possible; respect `Retry-After` and retry policy |
| HTTP 429 | Rate limit | Possible for reads; honor `Retry-After`, do not retry immediately |
| HTTP 502/504 | Gateway/upstream failure | Possible for reference data; verify origin |
| HTTP 400/422 | Invalid request or validation | Never mask with stale data; fix request |
| HTTP 401/403 | Authentication/authorization failure | No; handle security failure |
| HTTP 404 | Not found | Usually no; stale cache can resurrect deleted resources |
| Decode/schema error | JSON violates contract | No by default; alert on upstream contract drift |
| Caller cancellation | User closed page/deadline cancelled | Never start a new fallback |
| Programming bug | Unexpected `NullPointerException`, `IllegalStateException` | No |

**Note on 404:** some APIs exhibit transient 404s or eventual consistency; any fallback there must be explicitly defined by contract. Never map every 404 to "serve stale cache," which can expose deleted or unauthorized resources.

**Note on cancellation:** fallbacks must never launch new work once the caller cancels, unless it is an independent background refresh with its own managed lifecycle.

## 9. Stale-If-Error and Stale-While-Revalidate

Two strategies often mentioned together have different aims:

### Stale-If-Error

When fetching fresh data fails, serve an older snapshot if still within allowed age bounds.

~~~text
Caller -> Fresh API
             |
          Timeout
             |
             v
        Read stale cache
             |
       Age <= maxStale?
          /       \
        Yes        No
        |           |
        v           v
   Return stale  Return error
   + metadata
~~~

This is an outage fallback. Serving stale data must be decided at the business layer with bounds and observability.

### Stale-While-Revalidate

Return cached data immediately to lower latency while triggering an asynchronous background refresh. This serves a different goal: **upstream may be completely healthy**, yet the application prioritizes fast responses.

~~~text
Caller -> Freshness check
             |
          Cache stale
             |
       +-----+-----+
       |           |
       v           v
  Return cache   Bounded background refresh
  immediately    -> Upstream -> update cache
~~~

Background refreshes require:

- Concurrency limits and per-key active refresh caps.
- Single-flight/coalescing so 100 callers do not trigger 100 identical refreshes.
- Dedicated deadlines and timeouts.
- Retry budgets, rate limits, and circuit breakers.
- Lifecycle/cancellation decoupled from the already-answered request.
- Version ordering checks so slow old refreshes do not overwrite newer snapshots.

**Do not conflate the two strategies:** stale-if-error uses stale data only when fresh retrieval fails; stale-while-revalidate proactively serves stale data while refreshing.

### HTTP Cache Directives Do Not Replace Business Policies

HTTP caching defines directives like `Cache-Control: max-age`, `must-revalidate`, and extensions like `stale-while-revalidate`/`stale-if-error` in RFC 5861. These govern protocol-level HTTP caches. Application caches (Redis/Caffeine/DB snapshots) still need business policies covering tenants, authorization, versioning, data sensitivity, and mutation safety. Never infer from "HTTP cache allows stale" that any business operation may safely use old data.

## 10. Fallbacks Must Preserve Security Boundaries

One of the deadliest bugs is omitting partitioning attributes from cache keys. Suppose a catalog entry is cached by `productId` alone while responses depend on tenant or internal pricing permissions. On upstream failure, fallback can leak tenant A's data to tenant B.

Cache keys must capture every dimension that changes the output:

~~~text
catalog:
  tenant={tenantId}
  permissionScope={scopeVersion}
  locale={locale}
  catalogVersion={version}
  product={productId}
~~~

Not every app needs every field above; the rule is that **keys must fully represent data context**. If permissions are revoked, bumping `scopeVersion` or invalidating entries must prevent access to old cached snapshots.

### Never Cache Credentials Alongside Business Data

- Never store access tokens, refresh tokens, or `Authorization` headers in snapshots.
- Never embed raw PII/secrets in cache keys exposed via metrics or logs.
- Encrypt and restrict access to caches holding sensitive data.
- Never use stale caches to skip caller authentication.
- Keep public caches strictly separate from user/tenant-scoped caches.

## 11. Java Example: Snapshot Cache with Maximum Staleness

This example models a synchronous local cache to clarify data-age checks. In reactive apps or remote Redis caches, replace the interface with non-blocking async APIs; never block event loops reading remote caches.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

public record Snapshot<T>(
        T data,
        Instant fetchedAt,
        String source,
        String version) {
}

public record DegradedResult<T>(
        T data,
        boolean degraded,
        String source,
        String origin,
        Instant observedAt,
        Duration age,
        String reason) {
}

public interface SnapshotCache<T> {
    Optional<Snapshot<T>> find(String key);
    void put(String key, Snapshot<T> snapshot);
}

public final class StalePolicy {
    private final Clock clock;

    public StalePolicy(Clock clock) {
        this.clock = clock;
    }

    public <T> Optional<DegradedResult<T>> fallback(
            Snapshot<T> snapshot,
            Duration maxStaleness,
            String reason) {

        Instant now = clock.instant();
        Duration age = Duration.between(snapshot.fetchedAt(), now);

        if (age.isNegative() || age.compareTo(maxStaleness) > 0) {
            return Optional.empty();
        }

        return Optional.of(new DegradedResult<>(
                snapshot.data(),
                true,
                "cache",
                snapshot.source(),
                snapshot.fetchedAt(),
                age,
                reason));
    }
}
~~~

Key points:

- `fetchedAt` records when the snapshot came from the origin, not when written to cache.
- Negative ages are rejected because future timestamps signal clock skew or corrupt metadata.
- `maxStaleness` is a per-data-type policy, not the cache's storage retention TTL.
- `reason` is a stable application-defined code; never expose raw exceptions in API responses.
- For distributed caches, account for origin timestamps and clock skew across nodes.

### Never Overwrite Newer Cache Entries with Older Data

If two refreshes run concurrently, request A may start earlier yet finish after request B. If A writes an older snapshot after B, the cache regresses. Verify versions/ETags/sequences or use compare-and-set:

~~~text
Refresh A: version 10 ----------- finishes late
Refresh B:       version 11 -- finishes early, writes cache

If A overwrites unconditionally:
cache version 11 -> version 10 (regression)

Correct:
write snapshot only if version/sequence is newer
~~~

Wall-clock timestamps alone are unreliable across unsynchronized clocks. When upstreams expose monotonic versions, ETags, or sequences, prefer those metadata fields.

## 12. Spring WebClient: Circuit Breaker Inside, Fallback Outside

With Spring WebClient and the Resilience4j Reactor module, wrap the HTTP publisher with the circuit breaker first, then apply `onErrorResume` outside to decide fallback:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.core.Exceptions;
import java.util.concurrent.CancellationException;

public final class CatalogService {
    private final WebClient webClient;
    private final io.github.resilience4j.circuitbreaker.CircuitBreaker breaker;
    private final SnapshotCache<Catalog> cache;
    private final StalePolicy stalePolicy;
    private final Duration maxStaleness = Duration.ofMinutes(5);
    private final Clock clock;

    public CatalogService(
            WebClient webClient,
            io.github.resilience4j.circuitbreaker.CircuitBreaker breaker,
            SnapshotCache<Catalog> cache,
            Clock clock) {
        this.webClient = webClient;
        this.breaker = breaker;
        this.cache = cache;
        this.clock = clock;
        this.stalePolicy = new StalePolicy(clock);
    }

    public Mono<DegradedResult<Catalog>> getCatalog(
            String tenantId, String catalogId) {

        String cacheKey = tenantId + ":" + catalogId;

        Mono<Catalog> remote = webClient.get()
                .uri("/v1/catalogs/{id}", catalogId)
                .header("X-Tenant-ID", tenantId)
                .retrieve()
                .bodyToMono(Catalog.class)
                .timeout(Duration.ofSeconds(2))
                .transformDeferred(CircuitBreakerOperator.of(breaker));

        return remote
                .map(catalog -> {
                    Snapshot<Catalog> snapshot = new Snapshot<>(
                            catalog, clock.instant(), "catalog-api", null);
                    cache.put(cacheKey, snapshot);
                    return new DegradedResult<>(
                            catalog, false, "catalog-api", null,
                            snapshot.fetchedAt(),
                            Duration.between(snapshot.fetchedAt(), clock.instant()),
                            null);
                })
                .onErrorResume(this::isAvailabilityFailure,
                        error -> staleCatalog(cacheKey, error));
    }

    private boolean isAvailabilityFailure(Throwable error) {
        Throwable unwrapped = Exceptions.unwrap(error);
        if (Exceptions.isCancel(unwrapped)
                || unwrapped instanceof CancellationException) {
            return false;
        }
        if (unwrapped instanceof CallNotPermittedException) {
            return true;
        }
        if (unwrapped instanceof java.util.concurrent.TimeoutException) {
            return true;
        }
        if (unwrapped instanceof WebClientRequestException requestError) {
            Throwable cause = requestError.getCause();
            // Accept only identified connection/I-O faults; do not fall back on TLS/misconfiguration.
            return cause instanceof ConnectException
                    || cause instanceof SocketException
                    || cause instanceof SocketTimeoutException
                    || cause instanceof UnknownHostException;
        }
        if (unwrapped instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 429 || status == 502
                    || status == 503 || status == 504;
        }
        return false;
    }

    private Mono<DegradedResult<Catalog>> staleCatalog(
            String cacheKey, Throwable originalError) {
        return Mono.defer(() -> {
            Optional<Snapshot<Catalog>> cached = cache.find(cacheKey);
            if (cached.isEmpty()) {
                return Mono.error(originalError);
            }
            Optional<DegradedResult<Catalog>> stale =
                    stalePolicy.fallback(
                            cached.get(), maxStaleness,
                            "CATALOG_UPSTREAM_UNAVAILABLE");
            return stale.<Mono<DegradedResult<Catalog>>>map(Mono::just)
                    .orElseGet(() -> Mono.error(originalError));
        });
    }

    public record Catalog(String id, String displayName) {}
}
~~~

**Structural notes for production readiness:**

- `SnapshotCache` here assumes a non-blocking local cache; never call blocking Redis directly on the event loop.
- `tenantId` must come from a verified security context, never trusted blindly from arbitrary caller headers.
- The cache key includes tenant and catalog ID; add locale or permission/version if outputs depend on them.
- `clock` is injected for testability. Production snapshots should prefer origin timestamps/versions where available.
- `WebClientRequestException` is not always transient; this code permits only specific connect/socket/DNS faults while excluding TLS certificate, hostname, URI, or configuration bugs.
- Cancellations are excluded from the classifier so they never trigger new fallbacks.
- The circuit breaker wraps the upstream publisher; fallback sits **after** it so the breaker still records raw failures.
- HTTP 429 may include `Retry-After`; even when serving stale data instead of waiting, new requests and background refreshes must obey rate policies.

### Distinguishing Upstream Errors from Cache Errors

If reading the cache throws an exception, never report that stale data was returned. Emit dedicated cache logs/metrics and return either the original error or a contract-appropriate fallback-unavailable error. Never let cache errors obscure the circuit breaker's root cause.

## 13. Fallbacks Must Never Make Circuit Breakers Record False Success

These two orderings behave differently:

~~~java
// Sound idea: breaker observes upstream errors before fallback.
remoteCall
    .transformDeferred(CircuitBreakerOperator.of(circuitBreaker))
    .onErrorResume(error -> useFallback(error));
~~~

~~~java
// Caution: fallback sits inside what the breaker measures.
remoteCall
    .onErrorResume(error -> useFallback(error))
    .transformDeferred(CircuitBreakerOperator.of(circuitBreaker));
~~~

In the second pattern, if fallback emits a successful value, the circuit breaker observes success and ignores upstream errors. When the breaker is meant to protect the **dependent service**, that placement is usually wrong. If the breaker intentionally guards the whole workflow including cache, semantics differ—name metrics and policies accordingly.

**Avoid call loops:** fallbacks must never call back into the circuit-broken service over the same route. If a secondary source shares the same failing infrastructure, it is not an independent fallback.

## 14. Fallbacks with Retries and `Retry-After`

Retries and fallbacks are not mutually exclusive. A typical flow:

1. Attempt the primary request.
2. On 429/503 for a replay-safe request, inspect `Retry-After`.
3. If deadline, retry budget, and wait + safety margin fit in budget, wait and retry.
4. When the circuit opens, deadline expires, or attempts run out, check stale cache.
5. If stale cache fails acceptance rules, return an explicit error.

~~~text
Upstream call
    |
    +-- 2xx --> Update cache --> Fresh result
    |
    +-- 429/503 --> Retry-After / retry budget
                       |
                  Can retry?
                    /     \
                  Yes      No
                  |         |
             Retry call   Fallback policy
                              |
                        Valid stale?
                           /    \
                         Yes     No
                         |        |
                      Degraded  Fail explicitly
~~~

If the server asks to wait 60 seconds while the caller has 3 seconds remaining, do not sleep 3 seconds and retry anyway. You may **serve stale** if staleness is permitted and within bounds; otherwise fail. Future requests and background refreshes must still honor `Retry-After`.

## 15. Partial-Data Fallbacks in Aggregated Systems

Suppose a profile page aggregates three services:

- **Profile API:** name and avatar.
- **Order API:** recent orders.
- **Recommendation API:** suggested items.

Not all dependencies carry equal criticality:

| Component | Criticality | Reasonable fallback |
| --- | --- | --- |
| Profile | High | Very short stale cache if permissions remain valid |
| Orders | High for transaction history | Bounded timestamped cache; writes require authoritative reads |
| Recommendations | Low | Hide panel or return empty list marked degraded |

An aggregated envelope:

~~~json
{
  "profile": {
    "status": "FRESH",
    "data": {"displayName": "An"}
  },
  "orders": {
    "status": "STALE",
    "data": [],
    "ageSeconds": 45
  },
  "recommendations": {
    "status": "UNAVAILABLE",
    "data": null
  }
}
~~~

This is an illustrative contract. If callers need to distinguish partial results, give every section explicit status. Never replace a failed recommendations call with `[]` if `[]` means "zero recommendations found"; those carry different semantics.

### Completeness and Interdependent Data

A dashboard may tolerate a missing secondary chart, yet must never combine fresh revenue totals with stale order counts as a unified snapshot. When data shares mathematical relationships, enforce:

- Timestamps or versions per part.
- Maximum skew rules across sources.
- `PARTIAL`/`INCONSISTENT` flags when coherent assembly fails.
- No summing across mismatched snapshot timestamps without explicit disclosure.

## 16. Fail-Closed vs. Fail-Open Conditions

**Fail-open** means continuing to serve an alternative outcome when a dependency fails. **Fail-closed** means rejecting the action when required conditions cannot be verified.

| Domain | Default leaning | Rationale |
| --- | --- | --- |
| Content recommendations, secondary images | Fail-open | Non-core feature with safe defaults |
| Catalog descriptions | Bounded fail-open | Stale text has low risk, still track age |
| Indicative display prices | Contract-dependent, stale-labeled | Must not be used as final checkout price |
| Order-commit inventory | Fail-closed for write decisions | Must verify authoritative stock |
| Authorization/entitlement | Fail-closed | Never grant permissions from stale data |
| Payments/balances | Fail-closed | Financial accuracy and consistency risk |
| Fraud/risk scoring | Per approved security policy | Skipping checks creates high exposure |
| Audit/compliance | Never skip mandatory recording | Missing audit trails violate obligations |

Fail-open does not always mean "return 200." Applications can return degraded status codes, partial payloads, or "temporarily unavailable" states per HTTP and business contracts.

## 17. Cache Misses, Cache Failures, and Nested Fallbacks

Three distinct cases:

1. **Cache miss:** no snapshot exists; stale fallback impossible.
2. **Cache hit but too old:** data exists yet violates max staleness.
3. **Cache backend failure:** snapshot status unknown; never assume cache is empty or safe.

With multi-tier fallbacks (primary -> replica -> cache -> default), bound both depth and deadlines:

~~~text
Primary API
    |
    v
Read replica (150 ms deadline)
    |
    v
Local/remote cache (30 ms deadline)
    |
    v
Approved default/partial
    |
    v
Explicit unavailable
~~~

Each layer must be independent or have well-understood failure modes. If Redis shares a network partition with the failing primary, calling Redis adds latency without helping. Bounded local snapshots may fit certain data better, requiring explicit versioning, sizing, and partitioning.

**Prevent fallback recursion:** cache errors must not re-trigger the same fallback handler endlessly; secondary sources must not route through the same OPEN circuit; defaults must never hide mapping bugs.

## 18. Observability: Seeing When the System Is Degraded

HTTP-200 fallbacks mask upstream outages if you monitor only 200 status rates. Track dedicated metrics:

- **Fallback rate** by dependency, endpoint, and reason.
- **Stale result rate**, p50/p95/p99 age, and freshness-budget breach rate.
- **Cache hit/miss**, cache read/write errors, evictions, and snapshot versions.
- **Circuit breaker state** and OPEN rejections.
- **Primary upstream success/error/timeout** independent of final caller outcome.
- **Degraded response count**, partial completeness, and default usage.
- **Retry attempts**, `Retry-After` waits, remaining deadlines, and exhausted retry budgets.
- **Fallback latency** and overall caller latency.

Logs should record correlation ID, dependency name, reason code, source, and age—never sensitive bodies or PII-bearing raw cache keys. Keep metric tags low-cardinality; avoid `productId`/`userId` tags by default.

Structured log example:

~~~json
{
  "event": "http_fallback_used",
  "dependency": "catalog-api",
  "reason": "CIRCUIT_OPEN",
  "source": "cache",
  "ageSeconds": 82,
  "maxStalenessSeconds": 300,
  "degraded": true,
  "requestId": "req-42"
}
~~~

**Do not count fallback invocations alone.** If fallback rate jumps from 0.1% to 20% while HTTP responses stay 200, operators need immediate alerts—otherwise systems serve stale data for hours behind green summary dashboards.

## 19. Testing Fallbacks and Circuit Breakers

Good tests verify **outcomes**, **metadata**, **upstream impact**, and **resources**.

| Scenario | Simulation | Expectation |
| --- | --- | --- |
| Upstream succeeds | Return 200 and fresh data | Fresh result, cache updated |
| Upstream timeout | Delay past response timeout | Stale returned if within max age |
| Circuit OPEN | Circuit breaker rejects call | Zero HTTP requests sent upstream |
| Half-open succeeds | Probe returns 200 | Circuit returns CLOSED per policy |
| Half-open fails | Probe times out/5xx | Circuit returns OPEN |
| Cache miss + upstream error | No snapshot stored | Fails explicitly, no fake default |
| Cache too old | Age > max staleness | Rejects stale snapshot |
| Future timestamp | Clock skew or corrupt metadata | Never treated as fresh |
| Cache backend fails | Cache read throws | Classified as cache failure, never reported as fallback |
| 401/403 | Upstream auth rejects | Never uses stale data to bypass permissions |
| 404 deleted resource | Upstream returns 404 | Never serves stale resource unless contract allows |
| Caller cancels | Cancels prior to fallback | Launches no new fallback request |
| Tenant isolation | Two tenants share product ID | No cross-tenant cache leaks |
| Permission revoked | Access revoked | Current authorization blocks access |
| Partial response | One dependency fails | Section statuses/completeness accurate |
| Version regression | Old refresh finishes late | Never overwrites newer snapshot |

### Testing Age Conditions with a Fixed Clock

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class StalePolicyTest {
    @Test
    void acceptsSnapshotWithinMaximumStaleness() {
        Instant now = Instant.parse("2026-12-11T09:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        StalePolicy policy = new StalePolicy(clock);
        Snapshot<String> snapshot = new Snapshot<>(
                "catalog-v1",
                now.minusSeconds(60),
                "cache",
                "v1");

        var result = policy.fallback(
                snapshot, Duration.ofMinutes(5), "UPSTREAM_TIMEOUT");

        assertTrue(result.isPresent());
        assertTrue(result.get().degraded());
        assertEquals(Duration.ofSeconds(60), result.get().age());
    }

    @Test
    void rejectsSnapshotOlderThanMaximumStaleness() {
        Instant now = Instant.parse("2026-12-11T09:00:00Z");
        StalePolicy policy = new StalePolicy(
                Clock.fixed(now, ZoneOffset.UTC));
        Snapshot<String> snapshot = new Snapshot<>(
                "catalog-v1", now.minusSeconds(600), "cache", "v1");

        assertTrue(policy.fallback(
                snapshot, Duration.ofMinutes(5), "UPSTREAM_TIMEOUT")
                .isEmpty());
    }
}
~~~

These tests verify the data-age policy, not HTTP transport or circuit breakers. Test those separately with fake `ExchangeFunction`/mock servers and Resilience4j state transitions.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Falling back on every exception | Hides bugs, validation, and auth failures | Classify availability failures explicitly |
| Serving stale cache without metadata | Callers mistake stale data for fresh | Degraded envelope, source, and age |
| Using stale data for payments/auth | Wrong transactions or unauthorized access | Fail-closed / authoritative reads |
| No maximum staleness cap | Arbitrarily old data served indefinitely | Per-data-type staleness policies |
| Cache key by ID alone | Data leaks across tenants/permissions | Full key partitioning |
| Fallback inside breaker | Breaker counts fallbacks as success | Wrap upstream with breaker; fallback outside |
| Fallback re-calls same upstream | Recursion or continued load on failing dependency | Choose independent bounded sources |
| Cache read fails yet reports stale success | Masks cache outages | Monitor cache failures and fail cleanly |
| Treating future timestamps as fresh | Clock skew bypasses freshness checks | Reject or handle clock uncertainty |
| Cache refresh overwrites newer version | Snapshot regresses | Compare-and-set / version guards |
| Returning empty list on failed dependency | Confuses "no items" with "unavailable" | Distinguish EMPTY from UNAVAILABLE |
| Falling back after cancellation | Wasted work, pinned resources | Propagate cancellation |
| Not measuring fallback rates | Upstream outages hidden behind HTTP 200 | Dedicated metrics and alerts |
| Using stale data for write decisions | Inconsistent state | Authoritative verification before mutations |

## 21. Pre-Production Fallback Checklist

- [ ] Identified which dependencies allow fallbacks and obtained business owner approval.
- [ ] Separated availability errors from 4xx, auth, validation, decode errors, and bugs.
- [ ] Defined freshness budgets, maximum staleness, and reliable timestamps/versions.
- [ ] Scoped cache keys by tenant, locale, permission, and filters.
- [ ] Kept current authorization enforced; caches never bypass security systems.
- [ ] Included source, age, reason, and completeness in degraded responses.
- [ ] Positioned circuit breakers to observe raw upstream errors before fallback.
- [ ] Kept retry/`Retry-After` and deadlines bounded under fallbacks.
- [ ] Handled cache misses, expired stale hits, and cache backend failures distinctly.
- [ ] Verified secondary sources are truly independent with replication-lag policies.
- [ ] Prevented fallbacks from performing mutations or unintended side effects.
- [ ] Propagated cancellation and released bodies/connections cleanly.
- [ ] Added single-flight, concurrency caps, deadlines, and version guards to background refreshes.
- [ ] Instrumented primary failures, circuit state, fallback rate, stale age, and partial completeness.
- [ ] Tested 401/403, 404, cache miss, stale expiry, tenant isolation, cancellation, and recovery.

## 22. Self-Check Questions

1. Does an OPEN circuit breaker choose the cache fallback itself? Which component decides?
2. Why must fallback sit outside the publisher observed by the circuit breaker?
3. How do fresh TTL and maximum staleness differ?
4. If a snapshot is 10 minutes old while maximum staleness is 5 minutes, may it be returned?
5. Why should future timestamps be rejected or handled specially?
6. Why can keying a cache solely by product ID leak tenant data?
7. Should a 401 response trigger a stale fallback?
8. Why should stale inventory never confirm an order?
9. How does stale-if-error differ from stale-while-revalidate?
10. What metadata does a partial response need so consumers never mistake it for complete?
11. If a caller cancels, should cancellation be caught to serve cache?
12. Why are HTTP 200 metrics insufficient to prove a dependency is healthy?
13. If two refreshes complete out of order, what prevents cache version regression?
14. `Retry-After` is 60 seconds with 3 seconds remaining on deadline: is stale fallback automatically valid?
15. When the cache backend itself fails, how should the application record that event?

**Suggested answers:** (1) No; the fallback policy layer decides. (2) So the breaker records upstream failures instead of replacement results. (3) Fresh TTL is how long data counts as fresh; max staleness is the final limit for fallback usage. (4) No. (5) Indicates clock skew or corrupt metadata. (6) Data can vary by tenant/permission/locale. (7) No; fix authentication/authorization. (8) May confirm outdated quantities and oversell. (9) One uses stale only on fresh fetch error; the other proactively serves stale while refreshing in the background. (10) Per-section status, source, age, and completeness. (11) No; propagate cancellation. (12) Fallbacks can mask upstream failures behind 200 responses. (13) Version/sequence guards or compare-and-set. (14) No; still evaluate age, permissions, and business constraints. (15) Separate metrics/logs, never reporting stale data was served.

## References

- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): state machine, sliding windows, and circuit breaker configurations.
- [Resilience4j — Reactor](https://resilience4j.readme.io/docs/examples-1): combining circuit breakers with reactive publishers.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): request/response lifecycles and reactive body handling.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache freshness, validation, and directives.
- [RFC 5861 — HTTP Cache-Control Extensions](https://www.rfc-editor.org/rfc/rfc5861): `stale-while-revalidate` and `stale-if-error`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, status codes, and `Retry-After`.

**Remember:** Fallbacks are **bounded business decisions**, not a trick to turn every error into success. Accept stale data only when origin, age, tenant/permission scope, completeness, and impact are understood, and mark results degraded. Circuit breakers protect upstreams, caches supply an alternate source, and business policies decide whether to serve that result or fail explicitly.
