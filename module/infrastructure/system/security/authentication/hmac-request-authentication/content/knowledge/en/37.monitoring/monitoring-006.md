# Key Lookup Metrics: Safe and Meaningful Monitoring of HMAC Key Resolution

## 1. Context: Why Measure Key Lookup?

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module focuses on HTTP request authentication using **shared-secret HMAC**. Client and server agree on how to construct a **canonical request** from the method, URI/query, headers, and/or body digest; the server must verify the signature, anti-replay timestamp/nonce, lifecycle/key rotation, proxy/gateway behavior, and finally separate **authentication** from **authorization**.

A critical verifier step is **key lookup**: using a key identifier provided by the request to locate candidate metadata/key material in a registry, secret store, or cache. After lookup, the verifier must also check whether the **key is currently permitted for use**, compute/verify the HMAC, and check freshness and nonces; only when everything passes is an authenticated `Authentication` created.

If key lookup is slow or failing, HMAC APIs can suffer elevated latency, return numerous `401`/`503` responses, or fail to authenticate requests. If key lookup continues serving a revoked key due to a stale cache, the system may accept disallowed signatures. Therefore, key lookup must be monitored **without turning the metrics system into storage for key IDs, shared secrets, or request payloads**.

This lesson belongs to the **Monitoring** chapter, focusing specifically on **Key Lookup Metrics**. After this lesson, learners will be able to:

1. Clearly define a single key lookup, lookup outcomes, and states that are **not** HMAC authentication outcomes.
2. Design counters, timers/histograms, cache metrics, and policy-revision metrics with controlled-cardinality labels.
3. Instrument using Micrometer in Spring Boot/Spring Security, covering both synchronous Servlet and asynchronous WebFlux models.
4. Write PromQL queries and alerts for registry errors, latency, caching, rotation, or revoked keys still being accepted.
5. Distinguish key lookup error signals from bad signatures, nonce replays, canonicalization drift, or missing permissions.
6. Test instrumentation, sensitive-data boundaries, and correctness under retries/concurrency.

> Metric names and thresholds in this lesson are an **illustrative observability contract**, not mandatory built-in Spring Security names. Micrometer and Prometheus have name/unit conversion rules: verify actual registry/actuator output on your deployed version.

## 2. Where Does Key Lookup Sit in the Authentication Pipeline?

```mermaid
flowchart TD
    A["HTTP request enters SecurityFilterChain/WebFilterChain"] --> B["Parse and validate key ID from header"]
    B --> C{"Key ID format valid?"}
    C -- "No" --> D["Authentication rejected / 401"]
    C -- "Yes" --> E["Key resolver: cache → registry/vault"]
    E --> F{"Lookup outcome"}
    F -- "NOT_FOUND" --> D
    F -- "ERROR" --> G["Fail closed / 5xx per policy"]
    F -- "FOUND" --> H{"Key state, scope, validity window?"}
    H -- "Invalid" --> D
    H -- "Valid" --> I["Reconstruct canonical request; verify HMAC"]
    I --> J{"Signature, timestamp, nonce valid?"}
    J -- "No" --> D
    J -- "Yes" --> K["Create authenticated Authentication"]
    K --> L{"Authorized for route/resource/tenant?"}
    L -- "No" --> M["403 Forbidden"]
    L -- "Yes" --> N["Controller / service"]
```

These state categories must **be counted separately**:

| Operation | Possible Outcomes | What Does It Prove? |
| --- | --- | --- |
| Parse key ID | `VALID_FORMAT` / `INVALID_FORMAT` | Proves only that the header has an acceptable format |
| Key lookup | `FOUND` / `NOT_FOUND` / `ERROR` | Candidate metadata record exists or not; no authenticated identity yet |
| Key policy | `ACCEPTABLE` / `REVOKED` / `EXPIRED` / `NOT_ACTIVE` / `SCOPE_DENIED` | Whether the key is permitted to verify the current request |
| HMAC signature | `VALID` / `INVALID` | Whether **signed** components match the secret/canonical bytes |
| Timestamp/nonce | `FRESH` / `REPLAY` / `OUT_OF_WINDOW` / `STORE_ERROR` | Whether the request satisfies anti-replay conditions |
| Authorization | `GRANTED` / `DENIED` | Whether the authenticated client is permitted to act |

**FOUND does not mean HMAC succeeded.** The verifier may locate the key yet find a bad signature, a revoked key, an expired timestamp, or a duplicate nonce. A client with a valid HMAC can also be denied **`403`** for lacking authority. Never use `key_lookup_found_total` as the numerator for authentication success rate.

### 2.1. Pre-Lookup Information Safety Rules

`X-Hmac-Key-Id` or `X-Client-Id` in an HTTP request is **not yet a trusted principal**. Attackers can send arbitrary key IDs. Therefore:

- Enforce length, character set, and header count limits on key IDs before querying the registry.
- Reject duplicate/ambiguous security headers per the signing contract; never silently pick the first value.
- Do not log or attach the **candidate key ID** directly to metric labels, trace span attributes, or request logs.
- Do not publicly distinguish "key not found" from "key revoked" if doing so exposes registry state; authentication error responses should stay generic per the API contract.
- Consider rate limiting and lookup costs before verifying requests with bad signatures, preventing outsiders from using the registry as an enumeration/DoS vector.

## 3. Standard Definitions for Key Lookup Metrics

### 3.1. How Is a Lookup Counted?

Before picking metrics, agree on the unit of measurement:

**Logical key lookup:** One request from the HMAC verifier asking the resolver for a candidate key for a request. The resolver may return immediately from cache or call the registry. If a request tries multiple key candidates under a versioned contract, multiple lookups may occur; count per the published definition.

**Physical store lookup:** One actual call to the secret store/database/KMS, which may include retries, cache misses, or fallbacks. Physical call count can be higher or lower than logical lookups depending on caching/batching.

**Authentication attempt:** One request entering the HMAC authentication pipeline. It may be rejected before lookup (malformed header) or trigger multiple store calls. Do not use total lookups as the denominator for all authentication attempts without reconciling the two units.

For example, 1,000 HTTP requests might yield 100 missing-header rejections, 900 logical lookups, 200 cache misses, and 220 physical registry calls due to retries. These are **four distinct counters**, not a contradiction.

### 3.2. Minimum Metric Suite

| Logical Metric Name | Type | Meaning | Recommended Bounded Labels |
| --- | --- | --- | --- |
| `hmac.key.lookup.attempts` | Counter | Logical lookups reaching a terminal outcome | `outcome=found/not_found/error/cancelled`, `stage=logical` |
| `hmac.key.lookup.duration` | Timer/Histogram | Time from start to end of a logical lookup | `outcome`, `stage` (bounded labels) |
| `hmac.key.store.calls` | Counter | Actual calls to key registry/secret store | `backend`, `outcome` |
| `hmac.key.store.duration` | Timer | Physical registry call latency | `backend`, `outcome` |
| `hmac.key.cache.accesses` | Counter | Cache hit/miss/negative-hit | `result=hit/miss/negative_hit`, `cache_tier` |
| `hmac.key.cache.evictions` | Counter | Evictions by TTL/size/invalidation | Allowlisted `reason` |
| `hmac.key.state.rejections` | Counter | Lookup found key but policy disallows use | `reason=revoked/expired/not_active/retiring_expired/scope_denied` |
| `hmac.key.policy.refresh.errors` | Counter | Failed to load/apply key-policy revision | Config-fixed `source` |
| `hmac.key.policy.applied.revision` | Gauge | Revision currently applied by verifier/gateway | Low-cardinality `component`, `region` |
| `hmac.key.policy.refresh.age` | Gauge | Seconds since last successful policy application | `component`, `region` |

**Do not attach every dimension to every metric.** A histogram with many label combinations, buckets, and replicas can consume huge resources. For routes/operations, only add a finite list of defined route templates—never raw URIs/queries.

### 3.3. Outcome Meanings

| `outcome` | Terminal Condition | Final HTTP Is NOT Necessarily |
| --- | --- | --- |
| `found` | Resolver returns candidate key metadata/material | 200; HMAC/authorization can still fail |
| `not_found` | Registry confirms no candidate key found | 403; request is usually unauthenticated, so typically 401 |
| `error` | Cannot reach reliable verdict due to timeout/outage/system error | 401 for "invalid signature"; fail closed and classify as infra |
| `cancelled` | Reactive subscription cancelled before completion | No certain HTTP status; possibly client disconnect |

`error` is **not** "key revoked": a key can be found successfully and then denied by key-state policy. Separating both helps distinguish key registry outages from clients using old keys.

If a system prefers fewer labels, a synchronous resolver can use just three outcomes (`found/not_found/error`); reactive cancellation needs a separate definition. Never create new labels by calling `exception.getMessage()` or using any request-supplied string.

## 4. Cardinality and Secrets: Choosing Metric Labels

### 4.1. Why Not Use `keyId` as a Tag?

This instrumentation is **unsafe**:

```java
// DO NOT DO THIS: keyId comes directly from a caller-controlled header.
registry.counter(
    "hmac.key.lookup.attempts",
    "key_id", request.getHeader("X-Hmac-Key-Id"),
    "outcome", "not_found"
).increment();
```

An attacker can send hundreds of thousands of distinct key IDs, forcing the time-series database to create massive series counts, exhausting CPU/RAM/disk and crippling dashboards/alerts. Beyond cardinality, key names can leak tenant structures, client names, or rotation schedules.

**Hashing the key ID does not solve cardinality**: even hashed, every new key ID generally creates a new label value. Unkeyed hashes can also be reversed over small key-ID spaces. If key-version correlation is truly needed, use **restricted-access audit events** with controlled opaque references and separate retention; never stuff individual keys into Prometheus labels.

### 4.2. Labels to Use vs. Avoid

| Label | Should Use? | Explanation |
| --- | --- | --- |
| `outcome` | Yes | Server-side finite enum |
| `stage` | Yes if truly needed | Config-driven `logical` / `registry` / `cache` |
| `backend` | Yes at small scale | `cache`, `database`, `vault`; no secret hostnames/URLs |
| `region` | Yes if fixed list | Useful for comparing propagation/revisions across regions |
| `route_template` | Consider | Published routes only, never raw paths |
| `key_id` / `secret_ref` | **No** | Potentially sensitive, high cardinality, caller-controlled |
| `client_id` / `tenant_id` | Avoid by default | Cardinality/sensitivity; only fixed cohorts if reviewed |
| `nonce` / `signature` / `body_hash` | **Never** | Auth material, replay/correlation, or payload-derived |
| `http_request_uri` / `query` | **No** | Arbitrary strings, sensitive data, unbounded cardinality |
| `exception_message` | **No** | Can contain secrets, endpoints, keys, and arbitrary inputs |
| `trace_id` / `request_id` | Not as labels | New series per request; use tracing/exemplars if controlled |

Even `clientId` inside an `Authentication` object does not automatically make it suitable as a metric label. Authenticated principals can appear in controlled audits, yet should not be pushed verbatim into public metrics visible to the entire ops team.

### 4.3. Restricting Access to Metrics Endpoints

`/actuator/prometheus` or equivalent scrape endpoints are not public APIs. Restrict network and authorization access to endpoints/collectors, keep secrets/key IDs out of metric names/help/labels, and never let endpoint exposure create a bypass around the HMAC API's `SecurityFilterChain`.

Metrics are not a client authentication channel. A `found` result recorded in a counter must never be used to create an `Authentication` or grant `GrantedAuthority`.

## 5. Micrometer in Spring MVC: Measuring Lookup Within Scope

Micrometer powers Spring Boot observability. This example measures **one synchronous logical lookup**, suited to Servlet/Spring MVC, deriving labels **solely from fixed constants in code**.

### 5.1. Key Repository Contract

```java
import java.util.Optional;

// Project defines its own class/interface holding internal metadata and material.
// Do not override toString() to print shared secrets or key material.
interface HmacKeyMaterial {}

interface HmacKeyRepository {
    // candidateKeyId is untrusted input: validate bounds beforehand.
    Optional<HmacKeyMaterial> findById(String candidateKeyId);
}
```

The repository may read a cache/registry; only callers passing validation should invoke this method. `HmacKeyMaterial` here is a **placeholder interface** for the example, not a Spring Security API. Real key material must reside in restricted-access components and never enter logs, exception messages, or meter tags.

### 5.2. Instrumented Resolver

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Optional;

public final class MeteredHmacKeyResolver {

    private final HmacKeyRepository repository;
    private final MeterRegistry meters;

    public MeteredHmacKeyResolver(
        HmacKeyRepository repository,
        MeterRegistry meters
    ) {
        this.repository = repository;
        this.meters = meters;
    }

    public Optional<HmacKeyMaterial> find(String candidateKeyId) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "error";

        try {
            Optional<HmacKeyMaterial> result =
                repository.findById(candidateKeyId);
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } finally {
            meters.counter(
                "hmac.key.lookup.attempts",
                "stage", "logical",
                "outcome", outcome
            ).increment();

            sample.stop(
                Timer.builder("hmac.key.lookup.duration")
                    .description("Duration of a logical HMAC key lookup")
                    .tag("stage", "logical")
                    .tag("outcome", outcome)
                    .register(meters)
            );
        }
    }
}
```

Design notes:

- `Timer.Sample` starts **before** calling the repository and stops in `finally`, capturing found, not-found, and error timings.
- `outcome` only takes `error/found/not_found` set by code; it never records `candidateKeyId`, secrets, or exception messages.
- If the repository throws a runtime exception, `outcome=error` and the exception propagates to error handling. The verifier **must not fall back to "key not found" and let requests pass** on store failures.
- This snippet measures **lookup only**; it excludes canonicalization, HMAC CPU, timestamps, nonce stores, and authorization. Those steps require separate metrics.
- If the repository embeds caching, the timer reflects **overall resolver** latency. To observe cache and backing store individually, instrument each layer rather than misreading this timer as database latency.

**Important note:** To prevent unexpected metrics exceptions from altering authentication logic, operate `MeterRegistry`/exporters cleanly and test instrumentation. If metrics infrastructure breaks, the system must never flip to "allow" or skip HMAC verification.

### 5.3. Separating Key-State Rejection from Lookup Outcome

After `find(...)` returns material, the verifier can check metadata:

```java
// Algorithmic example; metadata functions/models are application-defined.
Optional<HmacKeyMaterial> candidate = keyResolver.find(keyId);

if (candidate.isEmpty()) {
    throw new BadCredentialsException("Invalid HMAC credentials");
}

// keyPolicy is an application component reading trusted metadata from registry.
if (keyPolicy.isRevoked(candidate.get())) {
    meters.counter(
        "hmac.key.state.rejections",
        "reason", "revoked"
    ).increment();
    throw new BadCredentialsException("Invalid HMAC credentials");
}

// If key is not revoked, continue checking other states,
// canonical request, HMAC signature, timestamp, and nonce.
```

This snippet illustrates **where to emit the metric when a key is genuinely revoked**: in a full program, the `revoked` branch sits inside metadata validation. Never increment `revoked` for every found key or for signature mismatches. Classification into `revoked/expired/retiring_expired/not_active/scope_denied` must rely on server policy, not client-asserted headers.

### 5.4. Histograms: Supporting p95/p99 Without Too Many Series

`Timer` normally exports sample counts and total duration; to get Prometheus `_bucket` series for `histogram_quantile`, intentionally **enable histogram/SLO buckets** on timers with finite tags:

```java
Timer.builder("hmac.key.lookup.duration")
    .description("Duration of a logical HMAC key lookup")
    .tag("stage", "logical")
    .tag("outcome", "found") // Example for one tag combination.
    .publishPercentileHistogram()
    .register(meters);
```

In real applications, configure histograms via `MeterFilter` or shared Micrometer/Actuator config to avoid registering the same meter with conflicting histogram settings. Histograms multiply series by buckets × tag combinations × instances; enable them when p95/p99 queries or latency alerts genuinely need them.

## 6. Spring WebFlux: Measuring Lookups Without Blocking the Event Loop

Spring WebFlux uses reactive pipelines; `ReactiveSecurityContextHolder` propagates authentication through **Reactor Context**, rather than relying on `ThreadLocal` across threads. Key lookups should use reactive drivers/clients whenever possible.

If a resolver calls a synchronous SDK on the Netty event loop, even well-metered code can stall the entire service. Never call `block()` inside an authentication `WebFilter`. When blocking SDKs cannot be replaced yet, isolate them on an appropriate scheduler, cap concurrency, and measure queue/wait times separately if needed.

### 6.1. Instrumenting `Mono` Per Subscription

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Mono;

interface ReactiveHmacKeyRepository {
    // Mono.empty() means not found, Mono.error() means error.
    Mono<HmacKeyMaterial> findById(String candidateKeyId);
}

public final class MeteredReactiveHmacKeyResolver {

    private final ReactiveHmacKeyRepository repository;
    private final MeterRegistry meters;

    public MeteredReactiveHmacKeyResolver(
        ReactiveHmacKeyRepository repository,
        MeterRegistry meters
    ) {
        this.repository = repository;
        this.meters = meters;
    }

    public Mono<HmacKeyMaterial> find(String candidateKeyId) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(meters);
            AtomicReference<String> outcome =
                new AtomicReference<>("cancelled");

            return repository.findById(candidateKeyId)
                .doOnNext(key -> outcome.set("found"))
                .doOnSuccess(key -> {
                    if (key == null) {
                        outcome.set("not_found");
                    }
                })
                .doOnError(error -> outcome.set("error"))
                .doFinally(signalType -> {
                    String result = outcome.get();
                    meters.counter(
                        "hmac.key.lookup.attempts",
                        "stage", "logical",
                        "outcome", result
                    ).increment();

                    sample.stop(
                        Timer.builder("hmac.key.lookup.duration")
                            .tag("stage", "logical")
                            .tag("outcome", result)
                            .register(meters)
                    );
                });
        });
    }
}
```

`Mono.defer(...)` initializes `Timer.Sample` **upon subscription**. `doOnSuccess(null)` captures empty completion, while `doOnError` captures store failures. `doFinally` records metrics once on any termination signal, including **cancel** if the client disconnects or downstream cancels the subscription.

If `retry(...)` or multiple subscriptions occur, each new subscription triggers **an actual lookup** and increments again. That is accurate when the metric is defined *per lookup attempt*, though it differs from HTTP request counts. Never call standalone `subscribe()` inside a `WebFilter` just to update metrics, and never call `block()` to "wait for a counter."

The `cancelled` label does not mean lookup failed due to credentials. When measuring latency and error ratios, analyze cancellations separately or use well-defined windows/outcome subsets.

### 6.2. Why Not Use Reactive SecurityContext as a Label Source?

When lookup runs, the request is **not yet authenticated** and Reactor Context holds no trusted principal yet. Even after the verifier constructs `Authentication`, avoid using principal/tenant as tags due to cardinality and privacy. Reactive authentication serves authorization decisions; metrics should classify using **infrastructure and fixed policy metadata**.

## 7. Measuring Cache Hits/Misses, Negative Caching, and Stale Keys

Key lookups commonly use caches at the verifier or gateway. Caching improves latency but can extend how long a **`REVOKED`** key remains accepted if invalidation fails.

### 7.1. Cache Metric Suite

| Metric | Meaning | How to Interpret |
| --- | --- | --- |
| `hmac.key.cache.accesses{result="hit"}` | Served from positive cache | Cache efficiency; does not prove key is still valid |
| `hmac.key.cache.accesses{result="miss"}` | Had to query backing store | Sudden spikes can load the registry |
| `hmac.key.cache.accesses{result="negative_hit"}` | Cache returned "not found" | May reflect probing traffic or stale negative cache |
| `hmac.key.cache.evictions{reason="ttl"}` | Cache entry expired | Track TTL/invalidation behavior |
| `hmac.key.cache.evictions{reason="revocation"}` | Entry removed on revoke event | Shows invalidation signal arrived, not that every node updated |
| `hmac.key.policy.applied.revision` | Applied policy revision | Check consistency across nodes/gateways |
| `hmac.key.policy.refresh.age` | Age since last policy application | Alert on stale policies / desynchronization |

Be sure to separate **cache hit** from **lookup found**: a cache can store negative entries, or a cache hit can return a key record that key-state policy still rejects.

### 7.2. Cache Hit Ratio with the Right Denominator

Assuming outcomes are strictly `hit`, `miss`, and `negative_hit`, the positive cache hit ratio is:

```text
positive_hit_ratio =
  cache_accesses(result="hit") /
  (cache_accesses(result="hit") +
   cache_accesses(result="miss") +
   cache_accesses(result="negative_hit"))
```

Explicitly document whether **`negative_hit`** counts as a hit. If the goal is reducing backing-store calls, positive + negative hits both avoid store calls; if the goal is resolving valid keys, examine negative hits separately. Never report "99% cache hit" without publishing the definition.

### 7.3. Negative Caching and Key Rotation

A newly staged/activated key may have been queried before existing. If the backend caches `not_found` for too long, clients switching to the new key suffer persistent 401s even after the registry updates. Conversely, caching an old key past revocation causes false accepts.

Safeguards:

1. Enforce TTLs/invalidations aligned with key-state policy; never retain negative caches indefinitely.
2. On activation/revocation, emit trackable revisions/invalidations, or enforce tight registry re-read policies.
3. The data plane must **fail closed** if key freshness cannot be verified when policy demands current state.
4. Instrument **revision lag, refresh errors, and old-key acceptance after revocation**; cache hit ratios alone miss security bugs.
5. Avoid uncontrolled full-cache flushes that trigger "cache stampedes" and overload the key registry.

## 8. Key Lookup Metrics During Key Rotation

Key rotation typically defines an overlap window between old and new key versions. Key IDs only select candidate secrets; each version needs explicit status, owner/scope, effective time, and acceptance deadline.

### 8.1. Scenarios to Observe

| Timing | Observed Signal | Possible Interpretation |
| --- | --- | --- |
| Before activation | `not_found`/`not_active` for new key in test env | Client started using new key early, or registry has not published it |
| Right after activation | `not_found` rises in one region | Stale negative cache or propagation lag |
| During overlap | Both versions accepted by verifier per policy | Normal if same key family/scope and unexpired |
| Entering retirement | Client traffic not yet migrated | Needs rollout/client outreach; do not auto-extend past policy |
| After revocation | `revoked` rejections climb | Old clients still using old key; healthy if verifier rejects |
| After revocation yet old key still authenticates | Critical signal | Stale cache/policy, bypass path, or deployment bug |
| Registry/secret store error | `outcome="error"` and high store latency | Lookup infrastructure issue; do not blame clients |

A `found` lookup on a revoked key **is not an incident** if key-state policy subsequently rejects it; the incident is when the verifier still authenticates requests using the revoked key. Combine:

- Lookup and cache metrics.
- `hmac.key.state.rejections` metrics.
- Key lifecycle/audit events with `rotation_id`/`config_revision`.
- Authentication success/rejection metrics (without raw key IDs).
- Applied policy revision telemetry on verifiers/gateways.

### 8.2. Do Not Put Raw Key IDs in Metrics to Track Rollouts

Operations teams often want to know how much traffic uses v2 vs. v3. Use only a **finite, controlled version cohort from the registry post-authentication**, such as `key_generation=current/retiring` after privacy and cardinality review; never use client-supplied `X-Hmac-Key-Id`.

For investigating specific key versions, rely on a **separate audit stream** with opaque references, retention, and strict access controls. Do not turn Prometheus into a per-key log store.

### 8.3. Proxies/Gateways Change Verdicts, Not Just Lookups

Gateways may rewrite paths, normalize headers, or alter bodies. When lookup is `found` yet signatures fail to match, causes may include:

- Client signed external URI while verifier uses internal URI.
- Gateway merged or stripped signed headers.
- Body was decompressed or JSON-reserialized.
- Canonicalization versions drifted between parties.

In that case, `key_lookup_found` remains normal while `hmac.authentication.rejected{reason="signature_invalid"}` spikes. Do not conclude the registry is broken or rotation failed merely because total 401s climbed. Send contract-signed test vectors through the real proxy.

## 9. Prometheus/PromQL: Dashboards and SLI-Based Alerting

Assuming a Prometheus registry exports Micrometer counter `hmac.key.lookup.attempts` as `hmac_key_lookup_attempts_total`, and timer `hmac.key.lookup.duration` as `hmac_key_lookup_duration_seconds_count`, `_sum`, and `_bucket` (when histograms are enabled). **Confirm actual names at the scrape endpoint** before deploying production queries.

### 9.1. Lookup Rate by Outcome

```promql
sum by (outcome) (
  rate(hmac_key_lookup_attempts_total{stage="logical"}[5m])
)
```

Dashboards display `found`, `not_found`, `error`, and `cancelled` separately. Rising `not_found` may indicate clients using stale key IDs, negative-cache issues, or probing—do not automatically assume a key registry outage.

### 9.2. Lookup Error Ratio

```promql
sum(increase(hmac_key_lookup_attempts_total{
  stage="logical",outcome="error"
}[5m]))
/
clamp_min(
  sum(increase(hmac_key_lookup_attempts_total{stage="logical"}[5m])),
  1
)
```

This is the **lookup infrastructure error ratio**, distinct from 401 or `not_found` rates. At low traffic, a single error yields a high ratio; pair with a minimum sample gate to avoid noisy alerts.

Illustrative alert condition (thresholds must be tuned to SLOs):

```promql
(
  sum(increase(hmac_key_lookup_attempts_total{
    stage="logical",outcome="error"
  }[5m]))
  /
  clamp_min(
    sum(increase(hmac_key_lookup_attempts_total{stage="logical"}[5m])),
    1
  )
) > 0.02
and
sum(increase(hmac_key_lookup_attempts_total{stage="logical"}[5m])) > 100
```

When partitioning by region/service, compute numerator and denominator over identical label sets rather than dividing one region's errors by all regions' requests. Use an appropriate `for` clause and correlate with secret store health.

### 9.3. p95 Latency

Valid only when Prometheus histogram buckets are enabled on the timer:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(hmac_key_lookup_duration_seconds_bucket{stage="logical"}[5m])
  )
)
```

Prometheus timer units are typically **seconds**. Never enter millisecond thresholds against second values; e.g., `0.050` represents 50 ms. Cluster-wide p95 aggregates across buckets, **never averaging per-instance p95s**.

If lookups exhibit a bimodal distribution from fast cache hits and slow misses, inspect histograms/timers for **physical store calls** and cache misses separately rather than relying solely on overall logical p95.

### 9.4. Cache Hit Ratio

With `hmac_key_cache_accesses_total` and fixed `result` values:

```promql
sum(rate(hmac_key_cache_accesses_total{result="hit"}[5m]))
/
clamp_min(
  sum(rate(hmac_key_cache_accesses_total[5m])),
  0.000001
)
```

This measures the **positive-hit fraction** provided `result` only contains `hit`/`miss`/`negative_hit` and increments once per cache access. With multi-tier caches, pick the target tier rather than summing L1 and L2 counts for the same request.

### 9.5. What Should a Useful Dashboard Include?

| Panel | Operational Value |
| --- | --- |
| Key lookup QPS by outcome | Reveals volume and client behavior shifts |
| Lookup error ratio + dependency health | Detects key registry/secret store outages |
| Logical lookup p50/p95/p99 | Spots slowdowns impacting authentication |
| Physical store p95, timeouts, retries | Isolates latency inside registry/vault |
| Cache hit/miss/eviction/negative-hit | Tracks efficiency and stale-cache risks |
| Key-policy applied revision + age | Detects nodes/gateways lagging during rotation |
| Authn 401 by reason, authz 403 separately | Distinguishes auth errors from missing permissions |
| Rotation audit timeline | Correlates deploys, activations, and revocations with metrics |

## 10. Alert Playbook: Detecting and Resolving Root Causes

### 10.1. Rising Key Lookup Errors

**Signal:** `outcome=error` and store latency rise; possibly accompanied by HTTP 5xx. Inspect dependency saturation, DNS/TLS, connection pools, circuit breakers, retry storms, and secret store errors.

**Action:** Ensure the verifier **fails closed**, never converts store outages into `Optional.empty()` labeled `not_found`, and never disables signature checks to preserve availability. Throttle synchronized retries, isolate failing regions, and verify recovery before reopening traffic.

### 10.2. Rising `not_found` Right After Rotation

**Signal:** `not_found` or `negative_hit` jumps in one region while the registry holds an `ACTIVE` new key.

**Action:** Check distribution/activation revisions, negative cache TTLs, key ID mappings, and whether gateways/edges forward headers accurately. Verify using test fixtures with dummy secrets; never dump raw key IDs and signatures into metrics/logs.

### 10.3. Rising Key-State Rejections After Revocation

**Signal:** `hmac.key.state.rejections{reason="revoked"}` or `retiring_expired` climbs; authn 401s climb.

**Action:** Compare key transition timing against client rollout schedules; if requests genuinely use the old key past deadline, those rejections are **correct**. Resist extending acceptance windows just to silence 401s, especially when revoking due to suspected compromise.

### 10.4. Revoked Key Still Authenticating Requests

**Signal:** Authentication successes from a key version marked revoked in trusted truth, with node revisions lagging the control plane.

**Action:** Treat as a high-priority security incident; inspect stale caches and policy propagation, key registry truth, gateways performing their own HMAC verification, bypass paths, clock/effective times, and revocation enforcement. A `found` lookup metric alone **does not prove** prohibited keys succeeded in authentication.

### 10.5. Lookups Normal Yet 401s Climb

**Signal:** `found` steady, store latency low, signature/timestamp/nonce rejections rising.

**Action:** Inspect canonical requests across client/gateway/backend, clock skew, duplicate headers, raw body digests, nonce stores, and protocol versions. Never rotate keys or enable debug secret logging simply because lookup metrics do not explain 401s.

### 10.6. HMAC Succeeds Yet 403s Climb

**Signal:** Authentication successes remain high while authorization denials climb.

**Action:** Inspect authority changes, tenant scopes, policy deploys, and client→role mappings. This is not a `key lookup error`. An `ACTIVE` key and valid signature **do not** automatically grant resource creation/deletion rights.

## 11. Testing Instrumentation and Data Privacy

### 11.1. Unit Testing with `SimpleMeterRegistry`

Example based on `MeteredHmacKeyResolver` in Section 5 and declared placeholder interfaces:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MeteredHmacKeyResolverTest {

    @Test
    void recordsFoundAndNotFoundWithoutKeyIdLabel() {
        var meters = new SimpleMeterRegistry();

        HmacKeyRepository repository = candidateId ->
            "allowed-test-key".equals(candidateId)
                ? Optional.of(new HmacKeyMaterial() {})
                : Optional.empty();

        var resolver = new MeteredHmacKeyResolver(
            repository, meters
        );
        resolver.find("allowed-test-key");
        resolver.find("UNTRUSTED_KEY_ID_SENTINEL");

        assertEquals(
            1.0,
            meters.get("hmac.key.lookup.attempts")
                .tags("stage", "logical", "outcome", "found")
                .counter().count()
        );
        assertEquals(
            1.0,
            meters.get("hmac.key.lookup.attempts")
                .tags("stage", "logical", "outcome", "not_found")
                .counter().count()
        );

        boolean secretLabelPresent = meters.getMeters().stream()
            .flatMap(meter -> meter.getId().getTags().stream())
            .anyMatch(tag -> tag.getValue().contains(
                "UNTRUSTED_KEY_ID_SENTINEL"
            ));
        assertFalse(secretLabelPresent);
    }
}
```

This test verifies counters/labels on a stubbed resolver and **does not** prove HMAC signature correctness. Integration tests must verify the verifier uses real key material from fixtures, computes HMAC over canonical requests, and enforces nonce/key-state policies.

### 11.2. Metric Test Matrix

| Scenario | Lookup Metric | Related Metrics | Security Expectation |
| --- | --- | --- | --- |
| Key found, valid signature | `found +1` | Authn success, authorization per permissions | Authenticates only when all checks pass |
| Key does not exist | `not_found +1` | Authn rejected | Never attach principal from self-claimed key ID |
| Malformed key ID | Lookup skipped if blocked by parser | Header-validation rejection | No series created from input |
| Key found but revoked | `found +1` | `state_rejections{revoked} +1` | Revoked key cannot authenticate |
| Key `RETIRING` past deadline | `found +1` | `retiring_expired +1` | Rejected outside overlap |
| Wrong signature, key found | `found +1` | `signature_invalid +1` | No `Authentication` created |
| Expired timestamp / nonce replay | Lookup per verifier order | Timestamp/replay rejection | 401, no authn success |
| Registry timeout/network error | `error +1`, timer finishes | Dependency error/5xx | Fail closed |
| Reactive publisher cancelled | `cancelled +1` | HTTP client disconnect | Not treated automatically as 401 |
| Cache hit | `found` or `not_found` per result | `cache hit/negative_hit` | Cache never bypasses key-state checks |
| Cache miss with store retries | One logical lookup | Multiple physical calls | Do not confuse attempts with HTTP requests |
| New key activation | `found` under new policy | Policy revision, activation audit | Clients use new key when eligible |
| Old key revoked across 2 instances | Lookup may be `found` | Revision/applied and state rejection | Both nodes reject old key |
| Proxy alters signed URI/header | Lookup may be `found` | Signature rejection | Never auto-adjust keys to ignore mismatches |
| Valid HMAC lacking authority | Lookup `found` | Authn success + authz denied | 403, not recorded as lookup error |
| Thousands of distinct key IDs tried | `not_found` climbs, labels stay finite | Rate limit/security alert | Zero cardinality explosion |

### 11.3. Testing Histograms, Prometheus, and Cardinality

Beyond `SimpleMeterRegistry`, run realistic environment tests with a Prometheus registry:

1. Send thousands of distinct candidate key IDs and verify **time-series counts do not grow with key IDs**; only allowlisted labels are exported.
2. Verify `hmac_key_lookup_attempts_total`, `hmac_key_lookup_duration_seconds_count`/`_sum`, and `_bucket` (if enabled) export with expected names and units.
3. Inject store failures and confirm `outcome=error` with recorded timers; never convert store failures into `not_found`.
4. Verify store retries produce the right **physical call count** and one terminal logical outcome per instrumentation rules.
5. Trigger reactive cancellation and confirm `doFinally` records once per subscription.
6. Verify disabled/down exporters never cause the verifier to accept signatures or leak secrets.
7. Verify metric labels, HELP strings, exemplars, exception logs, and trace attributes never contain `SECRET_SENTINEL_DO_NOT_EXPORT`, `KEY_ID_SENTINEL`, nonces, or raw bodies.

### 11.4. End-to-End Testing with Spring Security

Use `MockMvc` for Servlet and `WebTestClient` for WebFlux, constructing HMAC test vectors with fixed dummy secrets, controlled timestamps, test nonce stores, and explicit permissions. Send properly signed requests through the filter chain and assert:

- Key lookup `found`, verifier signature/timestamp/nonce PASS, right principal, and `hasAuthority(...)` works.
- Bad signatures, expired keys, or duplicate nonces return authentication errors (typically 401); **never** record authn success.
- Valid HMAC lacking permission returns **403** without incrementing lookup `outcome=error`.
- Key registry outages fail closed per policy; never substitute `permitAll()` or forge an `Authentication`.
- Requests traversing a gateway that may alter paths, headers, or bodies; tests separate canonicalization faults from key lookup.

Do not rely solely on `@WithMockUser`, as it constructs test authentication bypassing key lookup and the HMAC verifier.

## 12. Implementation Workflow and Operational Checklist

1. **Lock metric scope:** A logical lookup, physical store call, and authentication attempt are three distinct units.
2. **Define finite outcomes:** `found`, `not_found`, `error`, and `cancelled` if reactive; never fold key status/replay/authority into ambiguous lookup outcomes.
3. **Bound inputs before lookup:** Validate key ID/header format, length, duplicate values, and rate limits; never query the registry with unbounded inputs.
4. **Instrument the resolver boundary:** Counter + timer per lookup, capturing errors in `finally`/`doFinally`; never catch and swallow store errors.
5. **Instrument cache/store separately:** Hits/misses/negative-hits, store latency, timeouts, retries, evictions, and invalidation policies.
6. **Exclude sensitive or unbounded labels:** No key IDs, secrets, request-claimed client IDs, nonces, signatures, raw URIs/queries/bodies, or exception messages.
7. **Track key state and propagation:** Revoked/expired/retiring policies, applied revisions/age at verifiers and gateways—especially during rotation or emergency revocation.
8. **Separate authentication and authorization:** A `found` lookup does not prove a valid HMAC; a valid HMAC does not guarantee resource/tenant access.
9. **Enable histograms deliberately:** Verify units, label cardinality, bucket memory, and p95/p99 queries; calibrate thresholds to SLOs.
10. **Protect metrics channels:** Restrict access to scrape endpoints, telemetry pipelines, retention, and related traces/logs.
11. **Test from unit to gateway:** From `SimpleMeterRegistry` to Prometheus and HTTP integration, covering replays, stale caches, rotation, proxy rewrites, registry errors, and concurrent load.
12. **Pair alerts with playbooks:** High error ratios differ from high `not_found`; 401s from bad HMACs differ from 403s from missing permissions; verify rollout revisions before rotating keys yet again.

**Key takeaway:** **Key lookup metrics** measure the **ability to find and retrieve candidate keys**, not whether a request was authenticated or authorized. A secure HMAC system measures lookup rates, latencies, caching, and registry errors without leaking key IDs or shared secrets, while correlating those signals with key rotation, revocation states, canonical requests, timestamps/nonces, and authorization. Only when each measurement boundary is clearly understood do dashboards and alerts reflect real security risk rather than operational noise.
