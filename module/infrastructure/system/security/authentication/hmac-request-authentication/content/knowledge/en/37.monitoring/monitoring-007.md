# HMAC Latency Metrics

## 1. Why Measure HMAC Authentication Latency?

Authenticating an HTTP request with **HMAC (Hash-based Message Authentication Code)** proves the sender possesses the shared secret and the signed data was not altered. In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, the signing contract may include the HTTP method, URI, signed headers, and SHA-256 of the body. The receiver must also verify key ownership/lifecycle, timestamp, anti-replay nonce, and separate authentication from authorization.

**The `Mac.doFinal` operation is not necessarily the slowest part.** A request may take tens of microseconds to compute HMAC-SHA-256 yet tens of milliseconds to look up the key catalog, Vault/KMS, or Redis replay store. If dashboards only record `http.server.requests`, it is also hard to tell whether latency comes from authentication or the business database.

Example:

```text
Client → Gateway → API HMAC Filter → Controller → Database
                    |    65 ms     |      380 ms    |
                    |              HTTP request ~445 ms
                    |
              body read:       8 ms
              canonicalize:   1 ms
              key lookup:    35 ms
              secret access:  9 ms
              MAC verify:   0.1 ms
              freshness:    0.1 ms
              nonce reserve:  9 ms
              overhead:     2.8 ms
```

These figures are **illustrative only**, not a performance benchmark. Reporting `HMAC latency = 0.1 ms` measures only the **cryptographic primitive**, not full request authentication. Reporting `HMAC latency = 445 ms` mixes in business processing.

This lesson **"HMAC Latency Metrics"** belongs to the **Monitoring** chapter. After this lesson, learners can define measurement boundaries, record Micrometer `Timer`s and histograms, analyze p50/p95/p99, build PromQL dashboards/alerts, instrument Spring MVC and WebFlux with proper lifecycles, avoid leaking secrets through metric labels, and test simulated KMS/Redis timeouts, key rotation, proxies/gateways, and replays.

**Paramount rule:** measurement must never alter authentication verdicts. When key, MAC, timestamp, or nonce has not been verified, **do not grant an authenticated principal**, even if the metrics backend fails.

## 2. Defining `auth_total` and Stage Latencies

```mermaid
flowchart TD
    A[HTTP request enters HMAC security boundary] --> B[Bounded body read]
    B --> C[Parse & canonicalize request]
    C --> D[Lookup credential record]
    D --> E[Access shared secret / KMS]
    E --> F[Compute & compare full HMAC]
    F --> G[Check timestamp & key state]
    G --> H[Atomic nonce reserve]
    H --> I{Authentication result}
    I -- Pass --> J[Set SecurityContext]
    I -- Reject --> K[401/400/413]
    I -- Unavailable --> L[503 fail closed]
    J --> M[Authorization]
    M --> N[Business endpoint]
```

Define the metric contract **before writing code**:

| Metric / Stage | Start | End | Excluded |
| --- | --- | --- | --- |
| `auth_total` | HMAC boundary begins reading/checking request | Verdict known: verified/rejected/unavailable | Authorization, controller, business |
| `body_read` | Start reading `Flux<DataBuffer>` or servlet body | Full body bytes read or error/over limit | JSON decode for business logic |
| `canonicalize` | Parse signed fields/canonical input | Canonical byte sequence and body digest ready | Remote key lookup |
| `key_lookup` | Query scoped key record | Found/not found/error | MAC operation |
| `secret_access` | Read Vault/KMS/HSM or cache | Owned key/material/result retrieved | Body upload |
| `mac_verify` | Canonical bytes and key ready | Full tag + strict decode/constant-time compare done | Vault network RTT |
| `freshness` | Parse/check timestamp/key applicability | Pass/reject | Redis |
| `nonce_reserve` | Send atomic insert-if-absent | Returns true/false/error | Business idempotency ledger |

`auth_total` records **one sample per authentication attempt**, including attempts that fail inside the security boundary. Requests blocked by a CDN before reaching the backend **produce no `auth_total` on the backend**; maintain separate ingress metrics.

### 2.1. Stages Can Overlap

If an implementation runs lookup and another operation concurrently, `sum(stage duration)` can be **greater** or **less** than elapsed `auth_total` due to scheduling, retries, and overlap. Even sequentially, **p95(A) + p95(B) does not equal p95(A+B)**: percentiles are distinct observations.

### 2.2. Valid HMAC Yet HTTP 403

If a principal authenticated via HMAC lacks the `payments:create` permission, record `auth_total{outcome="success"}`. The authorization layer records denial and returns **403**. Never flip authentication success to rejected merely because of the HTTP status.

### 2.3. Fast HMAC Rejections Are Still Failures

A wave of `BAD_MAC` errors from a proxy path rewrite can cause p95 authentication latency to **drop** (early rejection) while no users can complete requests. Always view latency alongside **accepted rate, rejected rate, unavailable rate, and HTTP 5xx**.

## 3. Which Clock Should Be Used?

**Measuring duration:** `System.nanoTime()` or Micrometer `Timer.Sample` backed by a monotonic clock abstraction.

```java
long start = System.nanoTime();
try {
    verifySignedRequest();
} finally {
    long elapsedNanos = System.nanoTime() - start;
    // Unit: nanoseconds; not epoch time.
}
```

**Checking signed timestamps:** `Instant.now(clock)` or `Clock.instant()` to compare Unix epoch seconds against the freshness window.

```java
java.time.Instant now = serverClock.instant();
long timestampSeconds = Long.parseLong(signedTimestamp);
java.time.Instant signedAt =
    java.time.Instant.ofEpochSecond(timestampSeconds);
boolean fresh =
    !signedAt.isBefore(now.minusSeconds(300))
    && !signedAt.isAfter(now.plusSeconds(60));
// Example: up to 300 s past, 60 s future.
// Parser must still reject out-of-grammar/overflow timestamps.
```

Never take caller-supplied `timestampSeconds` as the start time for measuring latency. It can be skewed by 30 seconds or spoofed by an attacker.

**Do not use `System.currentTimeMillis()` for elapsed time** because NTP/wall-clock adjustments can make durations inaccurate or negative. Do not use `System.nanoTime()` to sign timestamps, as it does not represent UTC epoch time.

### 3.1. Clock Skew Is a Separate Metric

If a client timestamp differs from the server by 40 seconds, that is **signed timestamp skew/request age**, not MAC computation latency. Observe absolute skew using a `DistributionSummary` and fixed reason counters for `STALE_TIMESTAMP`. Specify units clearly and avoid putting raw timestamps or nonces into labels.

### 3.2. On Which System Is Latency Measured?

- Server `auth_total`: time consumed inside the security boundary.
- Gateway duration: routing, TLS, WAF, rewrites, queuing.
- Client-observed latency: network + gateway + backend auth/business.
- Per-dependency duration: Vault/KMS, catalog, Redis.

Do not add overlapping durations together without inspecting correlated trace spans.

## 4. Micrometer: Which Meter Should Be Used?

| Meter | What It Is Used For | Caution |
| --- | --- | --- |
| `Timer` | Auth total and stage durations; count/sum/histogram | Choose consistent boundaries and units |
| `Counter` | `BAD_MAC`, `STALE`, `REPLAY`, `KEY_REVOKED`, `DEPENDENCY_DOWN` | Labels must be fixed enums |
| `DistributionSummary` | Body bytes, absolute clock skew | Do not confuse milliseconds with seconds |
| `Gauge` | In-flight verifications, queue depth, pool saturation | Instantaneous value; do not substitute for Counter |
| `LongTaskTimer` | Long-lived streamed/spooled uploads | Unnecessary for a brief MAC |
| HTTP server observations | End-to-end HTTP status/latency | Not synonymous with HMAC latency |
| Tracing spans | Investigate slow requests with correlation | Sampling, scrubbing; does not replace histograms |

In this lesson, logical Micrometer names:

```text
hmac.auth.duration
hmac.auth.stage.duration
hmac.auth.rejections
hmac.auth.backend.unavailable
hmac.auth.inflight
hmac.auth.body.bytes
```

When exported to Prometheus, a `Timer` named `hmac.auth.duration` typically produces series such as:

```text
hmac_auth_duration_seconds_bucket
hmac_auth_duration_seconds_count
hmac_auth_duration_seconds_sum
```

Exact names/labels depend on the registry and Micrometer version; verify actual series on the project's Prometheus endpoint.

## 5. Labels Must Be Finite and Free of Credentials

A suggested **allowlist**:

| Label | Allowed Values | Do NOT Use |
| --- | --- | --- |
| `route` | `payments_create`, `webhook_ingest`, `other` | Raw URI containing tenant/order ID |
| `stage` | `body_read`, `canonicalize`, `key_lookup`, `secret_access`, `mac_verify`, `freshness`, `nonce_reserve` | Automatic function names from stack traces |
| `outcome` | `success`, `rejected`, `unavailable`, `error`, `cancelled` | `Throwable.getMessage()` |
| `dependency` | `catalog`, `secret_store`, `replay_store` | Redis/Vault URL/host/token |
| `profile` | `v1`, `v2` from server config | Raw signed header values |

**Never put** `sharedSecret`, key bytes/Base64/hex, `expectedMac`, supplied `X-Signature`, `Authorization`, nonce, raw body, `X-Client-Id`, or `X-Key-Id` into metric labels.

### 5.1. Why Are Tenant/Client/KeyId Unsuitable as Default Labels?

They can take millions of values and are **untrusted lookup hints** prior to MAC checks. Attackers can send arbitrary `X-Client-Id`s causing a **high-cardinality DoS** on the metrics backend while exposing credential inventory on dashboards.

Use **server-controlled route enums**. If per-client investigation is needed, use restricted audits/tracing with authenticated identities and dedicated retention/ACLs rather than unbounded per-customer histograms.

### 5.2. Route Labels Must Come from a Trusted Matcher

```java
enum HmacRouteV1 {
    PAYMENTS_CREATE("payments_create"),
    WEBHOOK_INGEST("webhook_ingest"),
    OTHER("other");

    final String label;

    HmacRouteV1(String label) {
        this.label = label;
    }
}
```

Do not do this:

```java
// WRONG: raw path and keyId from HTTP request
registry.timer(
    "hmac.auth.duration",
    "path", request.getRequestURI(),
    "keyId", request.getHeader("X-Key-Id"));
```

### 5.3. Even Finite Labels Need a Histogram Budget

Series count approaches `routes × outcomes × buckets × pods × regions`. A setup with 3 routes × 5 outcomes × 30 buckets × 50 pods already creates tens of thousands of series for this single metric. Conduct capacity reviews and enforce `MeterFilter.maximumAllowableTags`/resource controls per your version.

## 6. SLOs: Measuring Distributions Properly with Sufficient Samples

A latency **SLI** is a contracted measurement; an **SLO** is its target over a defined window. **Hypothetical example, not a standard threshold**:

```text
Route class: payments_create
Eligible observations: successful HMAC authentication attempts
SLO: 99% auth_total <= 100 ms over rolling 30 days
Secondary:
  HMAC rejection/unavailable rate
  all-attempt p95/p99
  key_lookup/nonce_reserve p95
  HTTP end-to-end latency and 5xx
```

Report **availability** alongside latency: if every attempt fails very fast, latency looks great while the service gets no work done.

### 6.1. Percentiles

- p50: median.
- p95: 95% of samples do not exceed the estimated bound.
- p99: 99% of samples do not exceed the estimated bound.

A p99 computed from 20 samples is noisy. Pair with **sample count** and time windows; never make precision commitments under low traffic.

### 6.2. Never Average p99 Across Pods

`(p99_A + p99_B) / 2` **does not equal service-wide p99**. Aggregate histogram buckets and apply `histogram_quantile` to bucket rates across pods.

### 6.3. Buckets Around the SLO and Units

For a 100 ms SLO, boundaries at 10, 25, 50, 75, 100, 200, 500 ms, and 1 s are far more informative than buckets clustered at 5–30 seconds. Classic histograms report `le` in seconds—for instance, `le="0.1"` is 100 ms. Histogram quantiles are **estimates whose error depends on bucket width**.

## 7. Java 17 + Micrometer: Simple, Auditable Metric Helper

The class below accepts only **route/stage/outcome enums**, never client IDs, key IDs, or raw paths.

```java
import java.time.Duration;
import java.util.Objects;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class HmacLatencyMetricsV1 {

    public enum Route {
        PAYMENTS_CREATE("payments_create"),
        WEBHOOK_INGEST("webhook_ingest"),
        OTHER("other");
        final String label;
        Route(String s) { label = s; }
    }

    public enum Stage {
        BODY_READ("body_read"),
        CANONICALIZE("canonicalize"),
        KEY_LOOKUP("key_lookup"),
        SECRET_ACCESS("secret_access"),
        MAC_VERIFY("mac_verify"),
        FRESHNESS("freshness"),
        NONCE_RESERVE("nonce_reserve");
        final String label;
        Stage(String s) { label = s; }
    }

    public enum Outcome {
        SUCCESS("success"),
        REJECTED("rejected"),
        UNAVAILABLE("unavailable"),
        ERROR("error"),
        CANCELLED("cancelled");
        final String label;
        Outcome(String s) { label = s; }
    }

    private final MeterRegistry registry;

    public HmacLatencyMetricsV1(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public Timer.Sample start() {
        try {
            return Timer.start(registry);
        } catch (RuntimeException telemetryError) {
            // Monitoring failures must never alter HMAC outcomes.
            // Track registry health through a separate channel.
            return null;
        }
    }

    public long stopTotal(
            Timer.Sample sample, Route route, Outcome outcome) {
        if (sample == null) return 0L;
        try {
            return sample.stop(totalTimer(route, outcome));
        } catch (RuntimeException telemetryError) {
            return 0L; // Best effort observability only.
        }
    }

    public long stopStage(
            Timer.Sample sample, Route route, Stage stage) {
        if (sample == null) return 0L;
        try {
            return sample.stop(stageTimer(route, stage));
        } catch (RuntimeException telemetryError) {
            return 0L; // Never change verification decision.
        }
    }

    public Timer totalTimer(Route route, Outcome outcome) {
        return Timer.builder("hmac.auth.duration")
            .description("One HMAC authentication attempt")
            .tags("route", route.label,
                  "outcome", outcome.label)
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(10),
                Duration.ofMillis(25),
                Duration.ofMillis(50),
                Duration.ofMillis(75),
                Duration.ofMillis(100),
                Duration.ofMillis(200),
                Duration.ofMillis(500),
                Duration.ofSeconds(1))
            .register(registry);
    }

    public Timer stageTimer(Route route, Stage stage) {
        return Timer.builder("hmac.auth.stage.duration")
            .description("Duration of one HMAC verifier stage")
            .tags("route", route.label,
                  "stage", stage.label)
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(1),
                Duration.ofMillis(2),
                Duration.ofMillis(5),
                Duration.ofMillis(10),
                Duration.ofMillis(25),
                Duration.ofMillis(50),
                Duration.ofMillis(100),
                Duration.ofMillis(250),
                Duration.ofSeconds(1))
            .register(registry);
    }
}
```

### 7.1. `Timer.Sample.stop` Must Run Exactly Once

Calling `stop` in both `catch` and `finally` double-counts the attempt. Pick **one single stop point**: in Servlet typically the verifier's `finally`; in Reactor, `doFinally` inside the subscription.

### 7.2. Timer Units

`Timer` manages units internally in the registry. Recording `Timer.record(5, TimeUnit.MILLISECONDS)` differs from `record(5, TimeUnit.NANOSECONDS)` by a factor of one million. Prefer `Timer.Sample` to avoid millisecond/nanosecond mistakes.

### 7.3. Histograms Carry Overhead

`Timer.builder(...).register(registry)` with identical meter IDs returns the registered meter, yet lookup/tags/histograms still have overhead. On hot paths, cache timers for defined enum combinations and benchmark; never use request IDs as meter names or tags.

## 8. Timing Individual Synchronous Stages with `try/finally`

```java
import java.util.Objects;
import java.util.concurrent.Callable;
import io.micrometer.core.instrument.Timer;

public final class HmacStageTimingV1 {
    private final HmacLatencyMetricsV1 metrics;

    public HmacStageTimingV1(
            HmacLatencyMetricsV1 metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> T timed(
            HmacLatencyMetricsV1.Route route,
            HmacLatencyMetricsV1.Stage stage,
            Callable<T> operation) throws Exception {

        Timer.Sample sample = metrics.start();
        try {
            return operation.call();
        } finally {
            metrics.stopStage(sample, route, stage);
        }
    }
}
```

Applying to the verifier:

```java
var keyRecord = timing.timed(route,
    HmacLatencyMetricsV1.Stage.KEY_LOOKUP,
    () -> keyCatalog.lookup(scopedClient, keyId));

byte[] expectedTag = timing.timed(route,
    HmacLatencyMetricsV1.Stage.MAC_VERIFY,
    () -> hmac.compute(keyRecord, canonicalBytes));

// Do NOT return an authenticated principal yet:
// must still check key state, timestamp, full tag, and atomic nonce.
```

Failed stages still record duration via `finally`. A `Vault timeout` can make `secret_access` take 2 seconds before failing closed; measuring only successes would hide this incident.

**Warning for reactive code:** if `operation.call()` merely returns a lazy `Mono`, the timer measures **publisher assembly time**, not I/O time. Instrument Reactor per subscription as shown later.

## 9. Outcome Classification: `success`, `rejected`, `unavailable`, `error`, `cancelled`

An authentication attempt must be classified **exactly once**:

| Outcome | Condition | Possible HTTP Observed | Authenticated? |
| --- | --- | --- | --- |
| `success` | Full MAC, key policy, timestamp, nonce pass | 2xx, 403, or downstream 5xx | Yes |
| `rejected` | Invalid signature, revoked key, stale timestamp, replay | 401; 400/413 per input policy | No |
| `unavailable` | Vault/KMS/catalog/Redis timeout | 503 | No |
| `error` | Unexpected verifier bug/invalid config | 500 | Must not grant |
| `cancelled` | Reactive subscription cancelled before decision | May have no response | No |

If HMAC passes yet `@PreAuthorize` returns 403, `auth_total{outcome="success"}` **remains success**. Authorization denied is a separate meter. If the backend rejects very fast due to a proxy URI rewrite or `BAD_MAC` flood, p95 can look unusually low while acceptance rate drops. Monitor **counts, outcomes, and latency** together.

### 9.1. Unexecuted Stages Have No Samples

A request with invalid Base64 signature may be rejected before `key_lookup` or `nonce_reserve`. Lack of samples in those stages **does not mean the stages failed**. Use `auth_total` counts as the denominator for attempts entering the boundary.

### 9.2. Infrastructure Failures Differ from Bad MACs

A Redis timeout during nonce reservation cannot confirm replay uniqueness. Never fall back to a local `HashSet` in multi-node environments; record `unavailable` and return **503/fail closed**. Metrics must never authorize authentication if storage fails to respond.

## 10. Measuring Total in a Servlet Filter Without Counting the Controller

A verifier contract:

```java
import java.security.Principal;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.GrantedAuthority;

public interface HmacRequestVerifierV1 {
    record Verified(
            Principal principal,
            List<GrantedAuthority> authorities,
            HttpServletRequest replayableRequest) {

        public Verified {
            if (principal == null || authorities == null
                    || replayableRequest == null) {
                throw new IllegalArgumentException(
                    "Incomplete verified identity");
            }
            authorities = List.copyOf(authorities);
        }
    }

    // Only return after verified credential/key lifecycle,
    // full HMAC, timestamp and atomic nonce reservation.
    Verified verify(HttpServletRequest request);
}
```

Safe exceptions containing no raw secrets or tags:

```java
public final class HmacVerifierFailuresV1 {
    private HmacVerifierFailuresV1() {}

    public static final class Rejected
            extends org.springframework.security.core.AuthenticationException {
        public Rejected() {
            super("HMAC authentication rejected");
        }
    }

    public static final class Unavailable
            extends RuntimeException {
        public Unavailable() {
            super("HMAC verifier backend unavailable");
        }
    }
}
```

Java 17 filter timing **exactly the verifier block**:

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;
import io.micrometer.core.instrument.Timer;

public final class TimedHmacFilterV1
        extends OncePerRequestFilter {

    private final HmacRequestVerifierV1 verifier;
    private final HmacLatencyMetricsV1 metrics;
    private final AuthenticationEntryPoint entryPoint;

    public TimedHmacFilterV1(
            HmacRequestVerifierV1 verifier,
            HmacLatencyMetricsV1 metrics,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.metrics = metrics;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest req,
            HttpServletResponse res,
            FilterChain chain)
            throws ServletException, IOException {

        SecurityContextHolder.clearContext();
        try {
            var route =
                HmacLatencyMetricsV1.Route.PAYMENTS_CREATE;

            Timer.Sample sample = metrics.start();
            var outcome = HmacLatencyMetricsV1.Outcome.ERROR;
            HmacRequestVerifierV1.Verified verified = null;
            HmacVerifierFailuresV1.Rejected rejected = null;
            HmacVerifierFailuresV1.Unavailable unavailable = null;

            // Timer includes verifier (body, catalog, MAC,
            // timestamp, nonce) but NOT controller/writer.
            try {
                verified = verifier.verify(req);
                if (verified == null) {
                    throw new IllegalStateException(
                        "Verifier returned null");
                }
                outcome = HmacLatencyMetricsV1.Outcome.SUCCESS;
            } catch (HmacVerifierFailuresV1.Rejected e) {
                rejected = e;
                outcome = HmacLatencyMetricsV1.Outcome.REJECTED;
            } catch (HmacVerifierFailuresV1.Unavailable e) {
                unavailable = e;
                outcome = HmacLatencyMetricsV1.Outcome.UNAVAILABLE;
            } finally {
                metrics.stopTotal(sample, route, outcome);
            }

            if (rejected != null) {
                // Public 401 generic, no key/exact MAC details.
                entryPoint.commence(req, res, rejected);
                return;
            }

            if (unavailable != null) {
                res.setStatus(503);
                res.setHeader("Cache-Control", "no-store");
                return;
            }

            var token =
                UsernamePasswordAuthenticationToken.authenticated(
                    verified.principal(),
                    null, // Never keep raw HMAC secret/tag.
                    verified.authorities());

            var context =
                SecurityContextHolder.createEmptyContext();
            context.setAuthentication(token);
            SecurityContextHolder.setContext(context);

            // Downstream authz/business is OUTSIDE auth timer.
            chain.doFilter(verified.replayableRequest(), res);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

### 10.1. Boundaries and Limitations

- `Timer.Sample` stops right after the authentication decision, **before** `entryPoint.commence`, `chain.doFilter`, and response streaming.
- If the verifier consumed the body, `Verified.replayableRequest()` must supply exact raw bytes to the MVC controller. Never let the filter sign body A while the controller reads body B.
- Unknown/revoked keys, bad MACs, stale timestamps, and nonce replays reject with 401; oversized bodies can return **413** via additional exception mapping, still without setting context.
- Downstream `AccessDeniedException` must yield 403 via Spring Security, never caught as `BAD_MAC`.
- `SecurityContextHolder` is cleared in `finally` so reused servlet threads never leak principals.
- Assumes a dedicated HMAC chain, not browser cookie-based auth. Never double-register the filter in both the servlet container and security chain.

### 10.2. Instrumentation Must Be Best-Effort

Minimal examples assume Micrometer recorders do not throw. **Production instrumentation must never change authentication results**. A failing registry/custom exporter must not turn a valid HMAC request into HTTP 500 or mask verifier exceptions. Wrap `metrics.start/stop` in a safe best-effort adapter, logging only a **fixed instrumentation category** on recorder failure (no secrets).

This **differs** from key catalog/Vault/nonce store unavailability: those are essential security dependencies and must **fail closed**, never treated as mere monitoring outages.

## 11. Measuring Reactive Latency by Subscription Instead of `Mono` Assembly

Spring WebFlux/Reactor is lazy. Measuring like this is wrong:

```java
long started = System.nanoTime();
Mono<VerifiedCaller> mono = verifier.verify(exchange);
long duration = System.nanoTime() - started;
// Only measures assembly, excluding I/O time upon subscribe.
```

Nor should you call `subscribe()` manually to run the verifier and immediately invoke `chain.filter`; downstream may execute business logic before MAC verification.

### 11.1. Instrumenting with `Mono.defer` + `doFinally`

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class ReactiveHmacTimingV1 {
    private final HmacLatencyMetricsV1 metrics;

    public ReactiveHmacTimingV1(HmacLatencyMetricsV1 metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> Mono<T> authAttempt(
            HmacLatencyMetricsV1.Route route,
            Supplier<Mono<T>> work) {

        return Mono.defer(() -> {
            Timer.Sample sample = metrics.start();
            var outcome = new AtomicReference<>(
                HmacLatencyMetricsV1.Outcome.ERROR);

            return Mono.defer(work)
                .switchIfEmpty(Mono.error(
                    new HmacVerifierFailuresV1.Rejected()))
                .doOnNext(value -> outcome.set(
                    HmacLatencyMetricsV1.Outcome.SUCCESS))
                .doOnError(error -> {
                    if (error instanceof
                            HmacVerifierFailuresV1.Rejected) {
                        outcome.set(
                            HmacLatencyMetricsV1.Outcome.REJECTED);
                    } else if (error instanceof
                            HmacVerifierFailuresV1.Unavailable) {
                        outcome.set(
                            HmacLatencyMetricsV1.Outcome.UNAVAILABLE);
                    } else {
                        outcome.set(
                            HmacLatencyMetricsV1.Outcome.ERROR);
                    }
                })
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        outcome.set(
                            HmacLatencyMetricsV1.Outcome.CANCELLED);
                    }
                    metrics.stopTotal(
                        sample, route, outcome.get());
                });
        });
    }

    public <T> Mono<T> stage(
            HmacLatencyMetricsV1.Route route,
            HmacLatencyMetricsV1.Stage stage,
            Supplier<Mono<T>> work) {

        return Mono.defer(() -> {
            Timer.Sample sample = metrics.start();
            return Mono.defer(work).doFinally(signal ->
                metrics.stopStage(sample, route, stage));
        });
    }
}
```

### 11.2. Why Use `Supplier`?

`Mono.just(blockingVaultLookup())` executes the blocking call before constructing the `Mono`. `Supplier<Mono<T>>` + `defer` defers publisher creation until subscription, though it **does not turn a blocking client into non-blocking**. For blocking Vault/Redis/JDBC clients, switch to reactive clients or isolate via bounded `boundedElastic` with timeouts/bulkheads.

### 11.3. Why `doFinally` Instead of Only `doOnNext`?

- `doOnNext` does not run on errors or cancellations.
- `doFinally` runs on completion, error, or cancellation.
- `Mono.empty()` from a verifier is a **contract violation**, converted into a rejection rather than treated as authentication success.
- Each subscription allocates its own `sample`/`AtomicReference`, avoiding global mutable state.

### 11.4. Exclude Downstream Duration from the Auth Timer

In a custom `WebFilter`, wrap only the **verification publisher**:

```java
return timing.authAttempt(
    HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
    () -> verifier.verify(exchange))
  .flatMap(verified -> {
      // VerifiedCaller has passed HMAC + nonce checks.
      // Adapter builds Authentication from trusted principal.
      return chain.filter(verified.decoratedExchange())
          .contextWrite(
              ReactiveSecurityContextHolder
                  .withAuthentication(
                      makeAuthentication(verified)));
  });
```

`verified.decoratedExchange()` and `makeAuthentication(...)` are **application adapter pseudo-APIs**, not built-in Spring methods. Downstream composes after the verifier, outside `authAttempt`. The body decorator must replay exact verified bytes.

### 11.5. Meter Errors Inside Reactive Hooks

`doFinally` captures cancellations, yet exceptions from the metrics recorder must be caught/sanitized so they do not mask the primary error; track instrumentation health separately. Never wrap `chain.filter` in `onErrorResume(Throwable.class, e -> 401)` because that turns authorization/business errors into HMAC failures.

## 12. WebFlux: Body-Read Duration and Total Boundary

If HMAC signs the raw-body digest, receiving `Flux<DataBuffer>` can take much longer than `Mac.doFinal`. To include body read inside `auth_total`, **wrap both body read + verify**:

```java
return timing.authAttempt(
    HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
    () -> timing.stage(
        HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
        HmacLatencyMetricsV1.Stage.BODY_READ,
        () -> boundedBodyReader.read(exchange.getRequest()))
      .flatMap(bytes ->
        verifier.verify(exchange, bytes)));
```

`boundedBodyReader` and `verifier` are **illustrative application ports**. Placing `authAttempt` **inside `flatMap(bytes -> ...)`** excludes body read from total—a different contract that does not match SLOs claiming "full request authentication."

**Mandatory rules**:
- Enforce body size limits on total bytes, not just per chunk; over-limit payloads reject with **413** before business logic.
- `DataBufferUtils.join(..., maxByteCount)` must release the joined buffer once copied and clean up accumulated buffers on error/cancel per operator semantics.
- Never re-subscribe the source body; downstream receives a `ServerHttpRequestDecorator` replaying exact raw bytes.
- Never send the body to controllers before full MAC/freshness/nonce passes.
- For large uploads, use quota-protected spool/storage + streaming digests + a verify-before-business barrier rather than raising in-memory limits indefinitely.

The stage metric may reflect **network upload** time rather than CPU hashing alone; view `body_read` alongside body-size histograms, gateway latency, and client/network diagnostics.

## 13. PromQL: Service-Wide p50, p95, p99

Assume the exporter emits classic histogram `hmac_auth_duration_seconds_bucket` with `route`, `outcome`, and bucket boundary `le` labels.

**p95 of successful authentications on the payment route across all pods:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(hmac_auth_duration_seconds_bucket{
      route="payments_create",
      outcome="success"
    }[5m])
  )
)
```

**p99:**

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(hmac_auth_duration_seconds_bucket{
      route="payments_create",
      outcome="success"
    }[5m])
  )
)
```

**p50:** replace the first argument of `histogram_quantile` with `0.50`.

**Never** compute `avg(p99_pod)`. Percentiles do not add linearly; for service-wide percentiles, **sum bucket rates by `le` before running `histogram_quantile`**.

### 13.1. Results Are Estimates

Prometheus classic histograms interpolate within buckets. If buckets near the SLO are sparse, p95/p99 accuracy drops. Native histograms or other backends use different schemas and queries. Verify actual series/units in your target environment.

### 13.2. Sample Count Matters

A p99 computed from a few requests has high variance. Dashboards should display request count/rate next to percentiles, and alerts need minimum traffic guards.

## 14. PromQL: Sub-100 ms SLO, Throughput, Unavailable Rate

**Share of successful authentications ≤100 ms** over 30 minutes (assuming bucket `le="0.1"` exists):

```promql
sum(rate(hmac_auth_duration_seconds_bucket{
  route="payments_create",
  outcome="success",
  le="0.1"
}[30m]))
/
sum(rate(hmac_auth_duration_seconds_count{
  route="payments_create",
  outcome="success"
}[30m]))
```

If there are zero success samples, **never treat a zero denominator as 100% SLO attainment**; rely on a separate availability SLI.

**Attempts/sec by outcome:**

```promql
sum by (outcome) (
  rate(hmac_auth_duration_seconds_count{
    route="payments_create"
  }[5m])
)
```

**Unavailable ratio:**

```promql
sum(rate(hmac_auth_duration_seconds_count{
  route="payments_create",
  outcome="unavailable"
}[5m]))
/
sum(rate(hmac_auth_duration_seconds_count{
  route="payments_create"
}[5m]))
```

**Mean latency** (distinct from p95):

```promql
sum(rate(hmac_auth_duration_seconds_sum{
  route="payments_create",
  outcome="success"
}[5m]))
/
sum(rate(hmac_auth_duration_seconds_count{
  route="payments_create",
  outcome="success"
}[5m]))
```

**p95 per stage:**

```promql
histogram_quantile(
  0.95,
  sum by (le, stage) (
    rate(hmac_auth_stage_duration_seconds_bucket{
      route="payments_create"
    }[10m])
  )
)
```

**Never** use `sum(stage p95)` to estimate total p95: each stage observes a different request subset, and stages can overlap.

## 15. Dashboards: Pairing Latency with Outcomes and Dependencies

| Panel | Metric | Question |
| --- | --- | --- |
| Auth total p50/p95/p99 success | `auth_total` by route | Are valid requests slow? |
| Auth total all outcomes | p95 and counts | Is there a `BAD_MAC` flood or timeout? |
| Attempts/sec by outcome | `_count` rates | Are success/reject/unavailable shifting? |
| Stage latency p95/p99 | body, key, secret, MAC, nonce | Where is the bottleneck? |
| Key catalog/cache | Lookup timing + fixed hit/miss labels | Cold cache or slow DB? |
| Vault/KMS | Client RTT, timeouts, quotas | Is key access congested? |
| Redis replay | Reserve RTT/errors | Network or atomic store busy? |
| Body bytes vs. body-read | Summary/timer | Larger payloads or slower client uploads? |
| Key revocation consistency | Propagation lag | Are nodes still verifying revoked keys? |
| Timestamp reject/skew | Fixed error counters | Server/client clock drift? |
| In-flight requests | Gauge/pool saturation | Backpressure or queuing? |
| HTTP p95/5xx | Built-in metrics | Post-auth business bottleneck? |

**Never use `requestId` as a metric label.** Request IDs belong in sampled, restricted logs/traces. Never push entire client/tenant inventories into public Prometheus label sets.

## 16. Alerts: Latency, Failed Auth, and Availability

The thresholds below are **illustrative only**, and must be calibrated to real SLOs/baselines and traffic:

| Signal | Reference Threshold | Action |
| --- | --- | --- |
| Success auth p95 | >100 ms for 10 min with sufficient samples | Break down stage p95 and dependencies |
| Success auth p99 | >250 ms for 15 min | Inspect tail, pools/queues/Vault/Redis |
| Unavailable ratio | >1% with sufficient attempts | Dependency outage, fail closed |
| Traffic present yet success near 0 | Lasts >5 min | Check auth outage/rotation/clocks |
| Nonce reserve p95 | >3× baseline | Check Redis/network/capacity |
| Secret access p95 | >3× baseline | Check Vault/KMS quotas/cache |
| `BAD_MAC`/replay spike | Exceeds baseline | Attack, gateway rewrite, or client bug |
| In-flight/queue saturation | Near/beyond capacity | Backpressure, timeouts |
| Revoked key accepted | Any confirmed event | Immediate security incident |

### 16.1. Never Sacrifice Security to Save Latency

Never disable HMAC, skip Redis nonce reservation, skip key revocation checks, or widen timestamp windows indefinitely to turn dashboards green. An unverified request → **fail closed**, and metrics record `unavailable`.

### 16.2. Keep Availability and Latency SLOs Separate

A service returning 503 for every request in 1 ms has ultra-low rejection latency yet availability = 0. If latency SLOs measure only successes, add availability/throughput alerts and show counts on dashboards.

### 16.3. Time Windows and Sample Thresholds

A p99 over 4 requests is not comparable to 4,000 requests. Enforce minimum volume, alert cooldowns, and evaluate both ratios and absolute rates to avoid false pages at low traffic.

## 17. Supplementary Metrics: Body Size, Failure Reasons, and In-Flight

### 17.1. HMAC Rejection Counters Using Fixed Enums

Latencies tell you how long a request took, not **why it was rejected**. Maintain a separate counter:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class HmacReasonMetricsV1 {
    public enum Reason {
        BAD_MAC("bad_mac"),
        INVALID_CREDENTIAL("invalid_credential"),
        KEY_NOT_ELIGIBLE("key_not_eligible"),
        STALE_TIMESTAMP("stale_timestamp"),
        NONCE_REPLAY("nonce_replay"),
        MALFORMED("malformed");

        final String label;
        Reason(String s) { label = s; }
    }

    private final MeterRegistry registry;

    public HmacReasonMetricsV1(MeterRegistry registry) {
        this.registry = registry;
    }

    public void rejected(
            HmacLatencyMetricsV1.Route route,
            Reason reason) {

        Counter.builder("hmac.auth.rejections")
            .description("HMAC authentication rejection count")
            .tags("route", route.label,
                  "reason", reason.label)
            .register(registry)
            .increment();
    }
}
```

**Never convert raw `exception.getMessage()` into a label.** Unknown credentials, revoked keys, and bad MACs can return a generic public HTTP 401 to prevent enumeration; internal reason counters need ACL protection and must not be exposed externally.

### 17.2. Body Bytes Are Not Duration

`DistributionSummary` fits sizes and total counts, without adding raw body payloads, signatures, or body digests as labels:

```java
io.micrometer.core.instrument.DistributionSummary.builder(
        "hmac.auth.body.bytes")
    .baseUnit("bytes")
    .tags("route", "payments_create")
    .register(registry)
    .record(rawBodyByteLength);
```

Ensure recorders only log **non-negative sizes**, and avoid recording the same body multiple times if a filter is double-registered.

### 17.3. In-Flight Verifier Gauge

A gauge can bind to an `AtomicInteger` outliving requests:

```java
java.util.concurrent.atomic.AtomicInteger inFlight =
    new java.util.concurrent.atomic.AtomicInteger();

io.micrometer.core.instrument.Gauge.builder(
        "hmac.auth.inflight",
        inFlight,
        java.util.concurrent.atomic.AtomicInteger::get)
    .register(registry);

// At the boundary:
inFlight.incrementAndGet();
try {
    verify();
} finally {
    inFlight.decrementAndGet();
}
```

Production code must retain a **strong reference** to the gauge-state object so GC does not drop the observed source. In reactive stacks, increment/decrement **inside subscription/`doFinally`**, not at publisher assembly. Gauges show instantaneous in-flight count, not cumulative request counts.

### 17.4. Classifying Unavailable Backends

A fixed enum `dependency=key_catalog|secret_store|replay_store` separates Vault/KMS from Redis. Never place internal hostnames, ports, key locators, or Vault tokens into labels, logs, or traces.

## 18. HMAC Latency Under Key Rotation

A client may hold two versions of the same credential during planned rotation:

```text
tenant-42/client-api
  key A -> VERIFY_ONLY (grace unexpired)
  key B -> CURRENT_SIGNER

Valid HMAC A + verify-eligible key A -> authenticate
Valid HMAC B + verify-eligible key B -> authenticate
Mathematically valid HMAC A but A REVOKED -> 401
```

**Do not measure** rotation by stretching `auth_total` to wait on a background key-rotation job. Measure separately:

- Key catalog lookup latency.
- Secret cache hit/miss and load latency.
- Vault/KMS key provisioning/refresh durations (background ops).
- Revocation propagation lag across regions.
- Success/rejection rates **before, during, and after cutover**.
- Verifier query timeouts/fallback logic.

### 18.1. Avoid `keyId` Tags in Latency Histograms

As clients rotate keys continuously, every key ID as a label grows time series endlessly. To inspect what is slowing down, use fixed `key_phase=current|verify_only|unknown` **only if privacy/cardinality policies allow and sourced from the trusted catalog**, or rely on restricted audits/tracing.

### 18.2. A Revoked Old Key Can Still Compute a Fast MAC

A valid MAC with a revoked key A is an **authentication rejection**, never a success. Low `mac_verify` latency **does not make revocation healthy**. An incident where a revoked key is still accepted requires state-consistency debugging, not performance tuning.

### 18.3. Cache Warmup Shifts Latency Distributions

During rollouts, cold caches raise `secret_access`, which then drops once warm. Dashboards should mark deployment/restart annotations and pre/post baselines instead of concluding the HMAC algorithm changed just because p99 dropped after a few minutes.

### 18.4. Does Key Rotation Change the Principal?

If A and B belong to the same client principal, the `Authentication` business principal stays stable; retries use key B with a new timestamp/nonce/signature while preserving the business `Idempotency-Key`. Do not scope business idempotency ledgers or nonce replay keys by key ID by default when policy demands single-use nonces per principal.

## 19. Replay Store as Both Latency Source and Security Correctness Gate

Anti-replay requires **atomic insert-if-absent** (e.g., Redis `SET key value NX EX ...`) across all verifier nodes. Time `nonce_reserve` from dispatch until result:

| Store Result | Meaning | HMAC Authentication | Monitoring |
| --- | --- | --- | --- |
| `true` | Nonce unused, reserved successfully | May proceed with auth | Stage latency + success |
| `false` | Duplicate/replay | Reject 401 | Stage latency + replay counter |
| Timeout/error | Uncertain whether nonce was written | Fail closed 503 | Stage latency + unavailable |
| Local fallback allow | Does not prove multi-node uniqueness | **Must never be implemented** | Never treat as success |

### 19.1. Why Timeouts Still Need Timer Samples

If `nonce_reserve` hangs for 2 seconds and times out, that is a critical tail sample. Recording durations only on successful `reserveOnce` calls blinds dashboards to the worst outages.

### 19.2. Nonce TTL Is Not Latency

TTL comes from the contracted timestamp freshness window + margin, not from `auth_total` p99. A nonce may need retention for hundreds of seconds even though HMAC authentication takes tens of milliseconds.

### 19.3. Replay Spikes and Retry Storms

Clients retrying **exact signed requests** after timeouts reuse old nonces → waves of 401 replays. Proper clients must generate **fresh timestamps/nonces/signatures** on retries while keeping `Idempotency-Key` for the same business intent.

If a retry storm slows Redis, dashboards show `nonce_reserve` p99 rising alongside `replay rejection rate`. Never disable the nonce store to alleviate latency.

### 19.4. Avoid Tagging by Nonce

Nonces typically differ on every request. A metric label on nonces creates cardinality near total request volume, crashing monitoring backends and leaking authentication attempts.

## 20. Timestamp Validation and Spotting Clock-Skew Incidents

Signed timestamps guard against replay, yet `timestamp_age_seconds` and `auth_duration_seconds` mean completely different things:

```text
Server current Unix epoch: T
Signed timestamp: T - 250 seconds
Elapsed MAC verification: 0.08 milliseconds
Elapsed full authentication: 42 milliseconds
```

A request nearing the end of the freshness window passes if within policy. If a client's clock drifts outside the window, rejection rates climb while `mac_verify` stays fast.

### 20.1. Signed Timestamps Are Attacker-Controlled Before MAC

Never put raw client `X-Timestamp` into labels; parsers must check canonical numeric format and range/overflow bounds. Only after MAC passes should signed timestamps be interpreted as authenticated data; prior to MAC, they serve at most as **untrusted format hints** without attributing identity.

### 20.2. Clock Skew Metrics Need Bounds

You can measure **absolute skew** (non-negative) in finite buckets, adding a fixed `future|past|on_time` direction label if needed. Prevent malformed values like `999999999999999999999` from overflowing or writing invalid negative values to summaries.

### 20.3. Multi-Region Server Clocks

When nodes in regions A and B drift apart, the same request can be accepted in one and rejected in another. Monitor server time-sync metrics and freshness rejections per region; never widen timestamp windows endlessly to "fix p99."

## 21. Gateways/Proxies: Where Is HMAC Latency and What Is the Signed Target?

Reverse proxies can rewrite:

```text
Client signed:
  POST /v1/payments?merchantId=m-42

Gateway forwards:
  POST /internal/payments?merchantId=m-42
```

If the canonical contract signs the **public raw path** while the verifier reads the **rewritten internal path**, tags mismatch. The backend returns 401 rapidly and `auth_total` looks "healthy" even while all traffic fails.

### 21.1. Separate Gateway and Backend Metrics

| Component | Measures | What to Check |
| --- | --- | --- |
| CDN/WAF | TLS, body read, rate limits, 413/429 | Header/URI/body mutations |
| API Gateway | Routing/rewrites, upstream RTT | Raw canonical target / signed headers |
| Backend HMAC filter | Verify/`auth_total` stages | HMAC policy/secret/nonce |
| Authorization | Permissions/resource ownership | Post-auth 403/404 |
| Business | DB, payments, idempotency | Post-auth latency |

### 21.2. Do Not Use Untrusted Gateway Metadata as Metric Labels

Internet-client-claimed `X-Forwarded-For`, `X-Original-URI`, or `X-Authenticated-Principal` are not inherently trustworthy. Gateways must strip inbound assertion headers and protect internal metadata. Metrics should use only server-owned route classes/regions, never raw forwarded headers.

### 21.3. Double Verification Creates Fake Replay Incidents

If a gateway already verified HMAC **and reserved the nonce**, the backend must not reserve the same nonce a second time as if it were a fresh attempt. The second check flags a replay, returns 401, and inflates `nonce_reserve` p95. Choose **one trust boundary** or pass a protected internal assertion after gateway verification.

### 21.4. HTTP/1.1 and HTTP/2

Header case-insensitivity, duplicate signed headers, chunking, content encoding, and query percent-encoding all affect canonical bytes. Negative tests must traverse real ingress; testing the `WebFilter` directly misses upstream transformations.

## 22. A Synthetic Golden Fixture Separating Crypto Correctness from Latency

**Never use production keys for benchmarks or test outputs.** With a **test-only HMAC-SHA-256 V1 profile**, you can fix a raw key and canonical bytes to verify MAC correctness before measuring performance.

Assumed fixture:

- Method: `POST`.
- Path: `/v1/payments`.
- Query: `merchantId=m-42`.
- Signed headers: Content-Type, client ID, key ID, timestamp, nonce.
- Raw body bytes: UTF-8 JSON **with no trailing LF**.
- Full HMAC-SHA-256 32 bytes, Base64 Basic padded 44 ASCII chars.

Body **56 UTF-8 bytes**:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

SHA-256 of raw body:

```text
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Test key **32 raw bytes**, in hex:

```text
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
```

Canonical **10 lines, LF between lines, no trailing LF, 236 UTF-8 bytes**:

```text
HMAC-LATENCY-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-api
key-id:k-test-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Expected HMAC:

```text
Raw tag hex:
61bb54dbe85684069ad189d9d589e7550f83b1641d4e4d103f86fcf14bfd5e83

Base64 Basic padded:
YbtU2+hWhAaa0YnZ1YnnVQ+DsWQdTk0QP4b88Uv9XoM=
```

Changing only `amountMinor: 250000 → 250001` changes the body hash to:

```text
db14082abf9cce1c093d31baca5cb661e24b54afe5650eb13f5bef67bb217d28
```

With the updated canonical input, the expected tag is:

```text
QGykiLsO7gLNyocC2J6SJ3tIeEtAG9d5rwip7WhELjY=
```

These values were **independently computed using SHA-256 and HMAC-SHA-256 over raw bytes**. In production, **never** use fixed test secrets, timestamps, or nonces.

### 22.1. Golden Fixtures Are Not Benchmarks

Golden vectors verify **correctness**; runtimes on a developer laptop, CI runner, or emulated clock are not production p99 latency. Never time a single `Mac.doFinal` call and claim an SLO.

### 22.2. Why Include a Fixture in a Monitoring Lesson?

If optimizing canonicalization/caching lowers `mac_verify` p95 while corrupting full tags, that is a **security regression**. Performance testing must run **after** correctness/golden tests pass.

## 23. JUnit 5: Golden HMAC Fixture Independent of Production Secrets

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacLatencyGoldenV1Test {

    static byte[] rawBody(long amountMinor) {
        return ("{\"orderId\":\"O-42\",\"amountMinor\":"
            + amountMinor + ",\"currency\":\"VND\"}")
            .getBytes(StandardCharsets.UTF_8);
    }

    static byte[] canonical(byte[] body) throws Exception {
        String hash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body));

        return String.join("\n",
            "HMAC-LATENCY-V1",
            "POST",
            "/v1/payments",
            "merchantId=m-42",
            "content-type:application/json",
            "client-id:client-api",
            "key-id:k-test-01",
            "x-timestamp:1795856400",
            "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
            hash).getBytes(StandardCharsets.UTF_8);
    }

    static String tagB64(byte[] canonical) throws Exception {
        byte[] key = HexFormat.of().parseHex(
            "00112233445566778899aabbccddeeff"
          + "00112233445566778899aabbccddeeff");

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));

        return Base64.getEncoder().encodeToString(
            mac.doFinal(canonical));
    }

    @Test
    void originalMatchesIndependentGoldenVector()
            throws Exception {

        byte[] body = rawBody(250000);
        assertEquals(56, body.length);
        assertEquals(236, canonical(body).length);

        assertEquals(
            "eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a",
            HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body)));

        assertEquals(
            "YbtU2+hWhAaa0YnZ1YnnVQ+DsWQdTk0QP4b88Uv9XoM=",
            tagB64(canonical(body)));
    }

    @Test
    void bodyTamperChangesExpectedMac() throws Exception {
        assertEquals(
            "QGykiLsO7gLNyocC2J6SJ3tIeEtAG9d5rwip7WhELjY=",
            tagB64(canonical(rawBody(250001))));
        assertNotEquals(
            tagB64(canonical(rawBody(250000))),
            tagB64(canonical(rawBody(250001))));
    }
}
```

This tests signature correctness, not `Timer`s. To verify monitoring, add `MockClock` and integration tests in the next sections.

## 24. JUnit 5 + Micrometer `MockClock`: Testing Durations Without Real Sleeps

Instead of calling `Thread.sleep(100)` and asserting timing, use Micrometer's mock clock to deterministically verify timers, counts, and units:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class HmacLatencyMetricsV1Test {

    @Test
    void aSuccessfulAttemptRecordsExactlyOneSample() {

        MockClock clock = new MockClock();
        var registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock);
        var metrics = new HmacLatencyMetricsV1(registry);

        var sample = metrics.start();
        clock.add(Duration.ofMillis(45));

        metrics.stopTotal(sample,
            HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
            HmacLatencyMetricsV1.Outcome.SUCCESS);

        Timer timer = registry.get("hmac.auth.duration")
            .tags("route", "payments_create",
                  "outcome", "success")
            .timer();

        assertEquals(1, timer.count());
        assertEquals(45.0,
            timer.totalTime(TimeUnit.MILLISECONDS),
            0.0001);
    }

    @Test
    void nonceStageAndAuthTotalHaveDifferentDurations() {

        MockClock clock = new MockClock();
        var registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock);
        var metrics = new HmacLatencyMetricsV1(registry);

        var auth = metrics.start();
        clock.add(Duration.ofMillis(12));

        var nonceStage = metrics.start();
        clock.add(Duration.ofMillis(8));
        metrics.stopStage(nonceStage,
            HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
            HmacLatencyMetricsV1.Stage.NONCE_RESERVE);

        clock.add(Duration.ofMillis(5));
        metrics.stopTotal(auth,
            HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
            HmacLatencyMetricsV1.Outcome.SUCCESS);

        var stage = registry.get("hmac.auth.stage.duration")
            .tags("route", "payments_create",
                  "stage", "nonce_reserve")
            .timer();

        var total = registry.get("hmac.auth.duration")
            .tags("route", "payments_create",
                  "outcome", "success")
            .timer();

        assertEquals(8.0,
            stage.totalTime(TimeUnit.MILLISECONDS),
            0.0001);
        assertEquals(25.0,
            total.totalTime(TimeUnit.MILLISECONDS),
            0.0001);
        assertEquals(1L, total.count());
    }
}
```

**Significance:** the 8 ms stage timer and 25 ms total timer have distinct scopes. The test does not claim production Redis always takes 8 ms or that SLOs are guaranteed.

### 24.1. Why `MockClock` Matters

In unit tests, `Thread.sleep` depends on OS schedulers/CI load; assertions like `latency == 100ms` flake easily. `MockClock` tests instrumentation logic, whereas real performance needs benchmarks and load tests.

### 24.2. Limitations of `SimpleMeterRegistry`

`SimpleMeterRegistry` easily verifies counts and recorded durations, yet does not prove Prometheus buckets are exported with expected names/units. Run a **Prometheus registry integration test** or inspect the corresponding HTTP metrics endpoint.

## 25. Never Leak Secrets via Tags, Meter Names, Traces, or Exemplars

A metric must never contain raw secrets even on "internal-only" dashboards.

### 25.1. Canary Test to Detect High-Risk Labels

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class HmacMetricLeakV1Test {

    private static final String TEST_ONLY_SENTINEL =
        "TEST_ONLY_HMAC_SECRET_CANARY_BC72D4";

    @Test
    void hmacMeterNamesAndTagsNeverContainSecret() {

        var registry = new SimpleMeterRegistry();
        var metrics = new HmacLatencyMetricsV1(registry);

        var sample = metrics.start();
        metrics.stopTotal(sample,
            HmacLatencyMetricsV1.Route.OTHER,
            HmacLatencyMetricsV1.Outcome.REJECTED);

        registry.getMeters().forEach(meter -> {
            String name = meter.getId().getName();
            assertFalse(name.contains(TEST_ONLY_SENTINEL));

            meter.getId().getTags().forEach(tag -> {
                assertFalse(tag.getKey()
                    .contains(TEST_ONLY_SENTINEL));
                assertFalse(tag.getValue()
                    .contains(TEST_ONLY_SENTINEL));
                assertNotEquals("keyId", tag.getKey());
                assertNotEquals("signature", tag.getKey());
                assertNotEquals("nonce", tag.getKey());
                assertNotEquals("secret", tag.getKey());
            });
        });
    }
}
```

**Limitation:** this test protects the helper's schema; sentinels must also be injected into **HTTP requests, exception causes, and secret store adapters** in integration tests. If other instrumentation logs raw signed headers, testing the helper alone will not catch it.

### 25.2. Which Details Should Tracing/Exemplars Include?

A trace can carry `traceId`/`spanId` to drill down sampled requests, yet must **never** include:

```text
hmac.secret.raw
hmac.secret.base64
hmac.signature.actual
hmac.signature.expected
hmac.canonical_request
hmac.nonce
http.request.body
vault.secret_path
```

Even `X-Client-Id` or `X-Key-Id` can be sensitive metadata and should not be captured automatically. Traces need **sampling, redaction, ACLs, and retention**.

### 25.3. Do Not Use Client Timestamps as Trace Durations

`http.request.header.x-timestamp` is signed request metadata, not a monotonic clock. Trace spans must use server-side start/end measurements; if two services have skewed wall clocks, inspect causal span chains and synchronize clocks.

## 26. Testing Reactive `Mono.defer`, Cancellation, and Outcomes with `StepVerifier`

In WebFlux, a common bug is **starting the timer when creating the publisher**, rather than on subscription. Unit tests should verify the publisher has not executed before subscription, and that exactly one `Timer.Sample` stops afterward.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveHmacTimingV1Test {

    @Test
    void measuresActualSubscriptionNotMonoAssembly() {
        var clock = new MockClock();
        var registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock);
        var metrics = new HmacLatencyMetricsV1(registry);
        var timing = new ReactiveHmacTimingV1(metrics);
        var subscriptions = new AtomicInteger();

        Mono<String> authPublisher = timing.authAttempt(
            HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
            () -> Mono.defer(() -> {
                subscriptions.incrementAndGet();
                clock.add(Duration.ofMillis(30));
                return Mono.just("verified");
            }));

        // Assembly has not triggered the source.
        assertEquals(0, subscriptions.get());

        StepVerifier.create(authPublisher)
            .expectNext("verified")
            .verifyComplete();

        assertEquals(1, subscriptions.get());

        var timer = registry.get("hmac.auth.duration")
            .tags("route", "payments_create",
                  "outcome", "success")
            .timer();

        assertEquals(1L, timer.count());
        assertEquals(30.0,
            timer.totalTime(TimeUnit.MILLISECONDS),
            0.0001);
    }

    @Test
    void emptyVerifierIsRejectedInsteadOfSuccess() {
        var registry = new SimpleMeterRegistry();
        var timing = new ReactiveHmacTimingV1(
            new HmacLatencyMetricsV1(registry));

        StepVerifier.create(timing.authAttempt(
            HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
            Mono::<String>empty))
            .expectError(
                HmacVerifierFailuresV1.Rejected.class)
            .verify();

        var rejected = registry.get("hmac.auth.duration")
            .tags("route", "payments_create",
                  "outcome", "rejected")
            .timer();
        assertEquals(1L, rejected.count());
    }

    @Test
    void cancellationDoesNotBecomeSuccess() {
        var registry = new SimpleMeterRegistry();
        var timing = new ReactiveHmacTimingV1(
            new HmacLatencyMetricsV1(registry));

        StepVerifier.create(timing.authAttempt(
            HmacLatencyMetricsV1.Route.PAYMENTS_CREATE,
            Mono::<String>never))
            .thenCancel()
            .verify();

        var cancelled = registry.get("hmac.auth.duration")
            .tags("route", "payments_create",
                  "outcome", "cancelled")
            .timer();
        assertEquals(1L, cancelled.count());
    }
}
```

**Limitation:** `SimpleMeterRegistry` tests counts/durations, not the WebFlux HTTP security chain or Prometheus exporter. With real async schedulers, `doFinally` callbacks may execute right around verifier completion; tests should synchronize on signals properly rather than relying on `Thread.sleep`.

### 26.1. Notes on `@WithMockUser`

`@WithMockUser` helps authorization tests, yet **never** proves HMAC MAC/freshness/nonce checks run or are metered properly. Separate:
- HMAC integration tests sending genuinely signed requests with test-only secrets and deterministic clocks.
- Authorization tests injecting trusted principals via test security contexts to check permissions.
- Metric tests verifying attempt/outcome/stage counts independently.

### 26.2. Testing Upstream Errors After Partial Body Reads

Make `Flux<DataBuffer>` emit several chunks and then throw `RuntimeException` or cancel. Verify `body_read` records duration, pooled buffers are released, **no authenticated principal is emitted**, and zero business side effects occur.

## 27. Testing Spring Security Filter Order and Timer Boundaries

You can test the filter directly with `MockHttpServletRequest`/`MockHttpServletResponse` to prove:

1. The verifier runs exactly once.
2. After successful verification, `SecurityContextHolder.getContext().getAuthentication()` holds the principal in the downstream chain.
3. The `auth_total` timer stops **before** downstream starts.
4. When the verifier rejects, downstream is not called and `outcome = rejected`.
5. When the verifier is unavailable, downstream is not called, HTTP 503 is returned, and `outcome = unavailable`.
6. Downstream throwing `AccessDeniedException`/`ServletException` **does not** emit another HMAC timer sample.
7. `SecurityContextHolder` never leaks across two requests on the same thread.

### 27.1. Testing Verifier Success and Downstream Delay

Conceptual pseudo-test:

```text
MockClock = 0 ms
Filter starts auth_timer
Fake verifier advances MockClock +20 ms -> Verified
Filter stops auth_timer (20 ms)
Fake downstream advances MockClock +300 ms
Filter completes

Expected:
  hmac.auth.duration success count = 1
  hmac.auth.duration totalTime = 20 ms
  http end-to-end duration ~320 ms (if HTTP metrics configured)
```

This test is valuable because it proves **authentication latency is unmixed with controller latency**.

### 27.2. Testing Failed Auth and Zero Side Effects

```text
Fake verifier throws Rejected after 11 ms
EntryPoint returns generic 401
Controller must NOT run
Metric: outcome=rejected, 11 ms, count=1
SecurityContext authentication = null
```

Never assert 401 solely via `response.getStatus()` without verifying whether the chain was invoked.

### 27.3. Testing Secret-Manager Timeout

```text
Fake verifier waits/advances 2s, throws Unavailable
HTTP 503, no Authentication
Metric: auth_total unavailable ~2s
Stage: secret_access ~2s
No fallback key/no business side effect
```

Never turn outages into `rejected BAD_MAC`, because incident response requires accurate classification and responses.

### 27.4. Testing the Actual Spring Security Filter Chain

Use `@SpringBootTest` + `@AutoConfigureMockMvc` or `MockMvcBuilders.webAppContextSetup(...).apply(springSecurity())` to verify:
- The HMAC filter is registered exactly once.
- `ExceptionTranslationFilter` handles downstream 403s.
- APIs cannot be accessed using old sessions/cookies when the current request lacks HMAC.
- New HMAC routes are not missed by security matchers.
- HTTP metrics do not automatically record raw headers/signatures/key IDs as tags.

## 28. Real Performance Measurement: MAC Benchmarks and Full-Pipeline Load Tests

### 28.1. Unit Test Durations Are Not Performance Benchmarks

`MockClock` deterministically checks `count=1` and `duration=45ms`, yet 45 ms is **simulated**. It says nothing about how long real JCA `Mac` takes on production CPUs.

### 28.2. Crypto Microbenchmarks

If you genuinely need to measure HMAC-SHA-256 cost:
- Use **JMH** or an equivalent benchmark harness for proper warmup/forking/measurement.
- Use test-only keys and body fixtures across representative payload sizes.
- Prevent JIT dead-code elimination; consume results.
- Measure `Mac.getInstance/init` separately from `doFinal` if the implementation reuses controlled per-thread instances.
- Never share a mutable `Mac` instance across threads; `Mac` is not thread-safe.
- Never log raw HMAC outputs/keys in benchmark results.
- Never plug microbenchmark p99 directly into API SLOs.

This is **guidance**, not a claim of running JMH.

### 28.3. Full Security Pipeline Load Testing

Run validly signed requests across multiple concurrency levels through the real gateway, verifier, KMS/cache, and Redis replay backend. Measure:
- p50/p95/p99 `auth_total`.
- Throughput, reject/unavailable counts, and stages.
- Heap/direct memory, blocked event-loop time, GC, connection pools.
- KMS/Vault quotas and Redis latency.
- Fresh nonce/timestamp per attempt (do not accidentally create a replay storm from the load generator).
- Business idempotency on retries (no real charges, or use a sandbox ledger).
- Latency under cold caches, key rotation, and multi-region traffic.

**Never** put production shared secrets in benchmark fixtures or publish real authentication proofs in logs.

### 28.4. Measuring Instrumentation Overhead

Compare load tests with histograms enabled vs. disabled under the same workload to measure overhead. Reduce bucket counts/labels sensibly if cost is high; **never disable authentication** to meet latency goals. When tracing requires sampling, aggregate histograms should still record full observations within registry capacity.

## 29. HMAC Monitoring Test Matrix

### 29.1. Unit Tests for the Metric Contract

| ID | Scenario | Expected |
| --- | --- | --- |
| U01 | One successful auth | One `auth_total success` sample |
| U02 | Auth `BAD_MAC` reject | One `rejected` sample, zero success |
| U03 | Unknown credential reject | Generic auth rejection, fixed reason |
| U04 | Revoked key | Reject even with valid MAC |
| U05 | Stale timestamp | Reject and timestamp reason counter |
| U06 | Nonce replay | Reject and replay reason counter |
| U07 | Redis reserve timeout | `unavailable`, zero success |
| U08 | Vault timeout | `unavailable`, zero success |
| U09 | Verifier unexpected exception | `error`, unauthenticated |
| U10 | Verifier returns null in Servlet | Error/fail closed, timer stopped |
| U11 | `Mono.empty()` from reactive verifier | Reject/fail closed |
| U12 | Reactor subscriber cancel | `cancelled` sample, zero success |
| U13 | Mono assembled without subscribe | Zero latency samples |
| U14 | Mono subscribed once | One sample |
| U15 | Downstream controller takes 300 ms | 300 ms excluded from `auth_total` |
| U16 | MAC stage 1 ms, Vault 50 ms | Stage metrics distinguish both |
| U17 | Body read 200 ms, MAC 0.1 ms | `auth_total` includes body if contract requires |
| U18 | Body exceeds MAX | 413/no auth, metric per policy |
| U19 | Exact body limit | Read/verify or reject per policy |
| U20 | Request with tampered signed body | Bad MAC, no business execution |
| U21 | Golden original fixture | Full tag matches |
| U22 | Golden changed amount | New tag differs |
| U23 | `MockClock` advances 45 ms | Total timer 45 ms |
| U24 | `MockClock` stage 8 ms, total 25 ms | Two independent timers |
| U25 | Timer sample double-stopped | Test catches count > 1 |
| U26 | Timer units ms vs. ns | Avoid 1e6 factor mistakes |
| U27 | Metric labels contain raw key/signature | Test must fail |
| U28 | Unknown meter route | Assigned fixed `other` |
| U29 | Random `X-Client-Id` flood | No new labels created |
| U30 | `Exception.getMessage()` holds Vault URL | Never attached to labels |
| U31 | Auth success, authz denied 403 | Auth outcome stays `success` |
| U32 | HTTP business 500 after auth passes | Do not record second auth error |
| U33 | Sample count = 0 | Never treat percentile/ratio as meeting SLO |
| U34 | Registry instrumentation throws | Does not alter authentication decision |
| U35 | `inflight` after exception | Gauge returns to baseline |
| U36 | `DataBuffer` cancellation | Properly released, metric `cancelled` |

### 29.2. Integration / Operational Tests

| ID | Scenario | Expected |
| --- | --- | --- |
| I01 | Real signed request via `MockMvc` | Auth timer + HTTP metric at exact boundaries |
| I02 | Real signed request via `WebTestClient` | Timing starts on subscribe |
| I03 | Double-registered HMAC filter | Detect double counting / double nonce reserve |
| I04 | Cookie request A, unsigned request B | B gets 401, auth metric `rejected` |
| I05 | Two pods same nonce | At most one authenticated, replay metrics |
| I06 | Redis p99 degraded | `nonce_reserve` and total p99 rise |
| I07 | Secret-store cold cache | `secret_access` stage rises |
| I08 | Key rotation A→B | Outcomes stable while both verify-eligible |
| I09 | A emergency revoked | Rejected + revocation consistency alert |
| I10 | Stale key cache in one region | SLO propagation test, no bypass |
| I11 | Cross-tenant identical `keyId` text | Scoped lookup safe, metrics leak-free |
| I12 | Gateway rewrites signed path | 401 spike, backend auth latency may drop |
| I13 | Gateway 413/429 before HMAC | Backend has no auth sample; ingress counts |
| I14 | HTTP/2 duplicate signed header | Rejected at ingress, generic response |
| I15 | Client retries exact same nonce | Replay count rises, no business duplication |
| I16 | Retry fresh nonce with same `Idempotency-Key` | No double payment |
| I17 | Vault timeout/circuit breaker | 503, metrics `unavailable`, no auth |
| I18 | Redis timeout after MAC passes | 503 fail closed |
| I19 | Client cancels mid-body | No auth/business, buffer cleanup |
| I20 | Client cancels after nonce reserve | Correct retry semantics, no blind nonce delete |
| I21 | High request concurrency | Memory/CPU/bulkheads within SLO |
| I22 | HMAC metrics exporter outage | Does not affect verdicts |
| I23 | External APM auto-captures headers | Never leaks signatures/secrets |
| I24 | Prometheus classic bucket schema | PromQL returns right units/labels |
| I25 | Multi-pod percentile aggregation | Sums buckets before `histogram_quantile` |
| I26 | Low sample count | Alerts enforce volume guard |
| I27 | Deployment/cache warmup | Dashboard highlights restarts/cold caches |
| I28 | Degraded network gateway→backend | Gateway/server timers diverge logically |
| I29 | Authorization 403 wave | Never misreported as HMAC verification failure |
| I30 | Full load test with test-only credentials | p95/p99 + throughput + error ratios |

### 29.3. High-Value Fault Injections

```text
F1. Vault read timeout 2 seconds.
F2. KMS quota exceeded.
F3. Key catalog database slow query.
F4. Redis insert-if-absent timeout (unknown commit).
F5. Redis returns nonce already present.
F6. HMAC key revoked yet one region cache stale.
F7. Client timestamp outside freshness window.
F8. Gateway rewrites signed public path.
F9. Gateway strips/sorts signed headers differently.
F10. Body upload slows down; MAC CPU stays fast.
F11. Body exceeds MAX by exactly 1 byte.
F12. Reactor subscription cancelled mid-body.
F13. Verifier throws unexpected RuntimeException.
F14. Micrometer registry throws at start/stop.
F15. App filter is registered twice.
F16. HMAC tag truncated or malformed Base64.
F17. Attack sends unique X-Client-Id per request.
F18. Error cause contains a test-only secret canary.
F19. Controller database takes 3 seconds after auth.
F20. One region's server clock drifts.
F21. Monitoring backend drops histogram buckets.
F22. Query accidentally averages p99 across pods.
F23. JVM heap/direct-memory pressure during burst.
F24. KMS/Redis connection-pool exhaustion.
```

Evaluate every injection across **HMAC correctness, HTTP status, `SecurityContext`, `auth_total`/stage latency, resource usage, and leak-free labels/logs**. Never rely on p99 alone to declare a system safe.

## 30. Runbook: Sudden HMAC p99 Spike

### 30.1. Classify the Source First

1. Check `auth_total success p95/p99`, window, sample volume, and deployment annotations.
2. Check `outcome` counts across `success`/`rejected`/`unavailable`/`cancelled`.
3. Compare against `http.server.requests` and gateway durations to isolate auth vs. business/network.
4. Inspect p95/p99 across stages: `body_read`, `key_lookup`, `secret_access`, `mac_verify`, `nonce_reserve`.
5. Inspect cache hit/miss, KMS quotas, Redis latency, connection pools, and queues/in-flight.
6. Check traffic mix: body sizes, route classes, multi-region, retries/clock skew.
7. Use sampled traces/approved audit correlations to drill down without logging raw keys/signatures.

### 30.2. If `secret_access` Is Slow

- Check Vault/KMS health, quotas, network, IAM/RBAC backend, and client connection pools.
- Distinguish rollout/rotation cache misses from real outages.
- Consider warmed trusted caches with an explicit **revocation SLA/TTL**; never retain revoked keys verify-eligible indefinitely.
- Cap concurrent KMS calls; avoid unbounded retry loops causing thundering herds.
- If keys cannot be verified, **503 fail closed**, never falling back to another secret.

### 30.3. If `nonce_reserve` Is Slow

- Check Redis latency, CPU, memory, network, cluster redirects, connection pools, and blocked clients.
- Ensure atomic insert-if-absent with TTL matching the signed timestamp window.
- On timeouts, never assume the nonce is unused; never accept the request.
- Check retry storms: clients must use **fresh timestamps/nonces/signatures** while keeping business `Idempotency-Key`.
- Verify gateway and backend are **not both reserving the nonce**.

### 30.4. If `mac_verify` Is Slow

- Check body digest/canonical byte sizes and CPU/GC.
- Benchmark the primitive with test-only keys and representative body sizes.
- Check per-request `Mac`/`SecretKeySpec` instantiation, JCA provider overhead, and serialization.
- Never share a mutable `Mac` instance across threads to "optimize."
- Never switch to non-contract truncated MAC tags or drop constant-time comparison.
- Check full-tag length and strict canonical Base64 parsing.

### 30.5. If `body_read` Is Slow

- Check client networks, gateway buffer settings, compression/decompression rules, and body size distributions.
- Enforce body limits, read timeouts, and backpressure; spool large uploads to storage.
- WebFlux pooled `DataBuffer` leaks, direct memory pressure, and event-loop blocking can stretch latency.
- HMAC must verify only once **full raw body bytes** per contract are obtained, with zero prior business side effects.

### 30.6. If p99 Drops While Success Rate Plunges

This is a critical warning sign. Possible causes:
- Gateway rewrites URIs, causing fast HMAC mismatches.
- Key A was just revoked or rotation rollout broke.
- Timestamp skew rejects many requests early.
- An attacker floods invalid requests, shifting the all-attempt distribution.
- CDN blocks traffic ahead of backend, leaving only fast requests in the auth histogram.

Never conclude "latency is fixed" if authenticated successes or HTTP business successes fell.

## 31. Code and Dashboard Review Checklist

### 31.1. Accurate Measurement

- [ ] `auth_total` has clear start/end boundaries excluding controller/business logic.
- [ ] If the contract includes body in auth, body read sits inside total.
- [ ] Each stage has its own timer; errors/timeouts/cancellations do not drop samples.
- [ ] Uses `System.nanoTime`/Micrometer, never client timestamps for duration.
- [ ] Server `Clock` for timestamp freshness is independent of monotonic latency clocks.
- [ ] One attempt gets at most one total outcome; no double `stop`.
- [ ] `Mono.defer` starts timers on subscription; `doFinally` handles errors/cancellations.
- [ ] Servlet filter stops the timer before `chain.doFilter`.
- [ ] Body readers and pooled buffers follow clean release semantics.
- [ ] Signed request full tag/nonce/key lifecycle remains fully enforced.
- [ ] Metrics backend outages never alter authentication decisions.

### 31.2. Data Safety

- [ ] Meter names/labels never contain secrets, signatures, nonces, raw bodies, or expected MACs.
- [ ] `route`/`outcome`/`stage`/`dependency` come from trusted fixed enums.
- [ ] Never use raw `X-Client-Id`/`X-Key-Id`/`X-Original-URI` as metric labels.
- [ ] Never attach `exception.getMessage()` or Vault paths to tags.
- [ ] Prometheus/APM/traces enforce ACLs, retention, and scrubbing.
- [ ] Server-generated `requestId` stays in appropriate traces/logs, never as a metric label.
- [ ] Canary tests verify exporters, gateways, and logs do not leak key material.

### 31.3. SLOs and Operations

- [ ] Histogram buckets bracket the latency SLO and query units are seconds.
- [ ] p95/p99 aggregate across buckets rather than averaging per-pod quantiles.
- [ ] Minimum sample guards/windows match traffic profiles.
- [ ] Latency SLOs and auth availability SLOs remain independent.
- [ ] Dashboards show success/rejected/unavailable rates alongside latency.
- [ ] Stage p99 is never confused with total p99 or `sum(stage p99)`.
- [ ] Ingress metrics track requests rejected by WAF/gateway before the backend.
- [ ] Monitor Vault/KMS/Redis quotas, queue depths, cache hits/misses, and retries.
- [ ] Key rotation/revocation propagation is tested multi-region.
- [ ] Clear runbooks exist for `nonce_reserve`/`secret_access` slowdowns or outages.

## 32. Practice Exercise: Designing an HMAC Latency Dashboard

A Java 17 payment system runs Spring Security, a Redis replay store, Vault secret manager, an API gateway, and 3 regions. Clients sign requests over method/URI/headers/SHA-256(raw body). Every authenticated request must pass full HMAC verification, timestamp freshness, nonce reservation, and the `payments:create` permission.

**Questions:**

1. How does `Mac.doFinal` latency differ from `auth_total`?
2. Why is HTTP endpoint latency not HMAC latency?
3. Should `auth_total` stop before or after the controller?
4. Which `outcome` should a valid HMAC lacking permission receive?
5. Which `outcome` and HTTP status should a Vault timeout map to?
6. How does Redis reserve returning `false` differ from a Redis timeout?
7. What is `System.nanoTime()` used for? What is `Clock` used for?
8. Why not measure elapsed time using signed `X-Timestamp`?
9. How do Timer, Counter, and Gauge differ?
10. Why is `body_read` part of latency even before MAC computation?
11. When a body arrives in chunks, how is the body stage measured?
12. Why not call `subscribe()` manually to run the verifier in parallel?
13. How do `Mono.defer`/`doFinally` help time stages in WebFlux?
14. Why must `Mono.empty()` from a verifier be rejected?
15. Which outcomes belong on `auth_total`?
16. Why should `X-Client-Id` and `X-Key-Id` not be metric labels?
17. What do percentiles p50/p95/p99 represent?
18. Why not average p99 across pods?
19. With SLO ≤100 ms, what does bucket `le="0.1"` mean?
20. If there are zero samples in 30 minutes, does the SLO ratio count as 100% met?
21. Is a service returning 503 for everything with low reject p95 healthy?
22. Why separate the `key_lookup` stage from `secret_access`?
23. When key A is `VERIFY_ONLY` and B is `CURRENT_SIGNER`, what can raise latency?
24. Key A is `REVOKED` yet the MAC is valid—may the server grant a principal?
25. When `nonce_reserve` p99 climbs, which components should be checked?
26. Why does `Idempotency-Key` not replace nonces?
27. A gateway path rewrite spikes 401s while latency drops—how do you diagnose it?
28. Why use JMH for MAC microbenchmarks yet `MockClock` for timer unit tests?
29. Should golden HMAC fixtures use production keys?
30. What kind of bug is a secret sentinel appearing in a Prometheus label?
31. If the instrumentation recorder throws, should the authentication result change?
32. Name 5 negative/fault-injection tests for HMAC monitoring.

### Answer Hints

1. `Mac.doFinal` is crypto only; `auth_total` includes body, catalog, secret, timestamp, and nonce.
2. HTTP also includes gateway/authorization/controller/DB.
3. Before the controller, once the authentication decision is reached.
4. `success`; 403 authorization is separate.
5. `unavailable`/503 fail closed.
6. `false` is a confirmed duplicate; timeout does not prove uniqueness.
7. `nanoTime` measures elapsed time; `Clock` validates signed epoch timestamps.
8. It is client-supplied data, not monotonic duration.
9. Timer measures durations; Counter counts occurrences; Gauge reads instantaneous values.
10. Body-signing HMAC must read all bytes before verifying.
11. Measure from subscription/read start until full bytes/error/cancel; enforce total byte limits.
12. Downstream may run before verification, creating an authentication bypass.
13. Start on subscribe; stop on complete/error/cancel.
14. Empty provides no proof of verification.
15. Success, rejected, unavailable, error, cancelled.
16. High cardinality and leaking metadata/untrusted inputs.
17. Percentiles of the duration distribution.
18. Percentiles do not add linearly; aggregate histogram buckets.
19. Bucket for durations ≤0.1 seconds = 100 ms.
20. No; a zero denominator means zero observations.
21. No; availability is zero.
22. Distinguishes catalog lookups from Vault/KMS/cache latency.
23. Cold caches, key-store calls, catalog version checks, revoked-state propagation.
24. No; key state overrides mathematically valid tags.
25. Redis, network, cluster redirects, connection pools, queues, retry storms.
26. Nonces block HTTP replays; idempotency blocks business duplicates.
27. Compare canonical public target against backend view, gateway metrics, and `BAD_MAC` rates.
28. JMH measures real performance; `MockClock` tests instrumentation deterministically.
29. No; use test-only keys exclusively.
30. A secret leak and metric-cardinality/privacy breach; revoke if a live production key leaked.
31. No; instrumentation is best-effort while auth decides independently.
32. Vault timeout, Redis timeout, duplicate nonce, oversized body, subscriber cancel, gateway rewrite, metric recorder throw.

## 33. Summary

**HMAC latency metrics** must state explicitly whether they measure **raw MAC crypto, a single stage, the full authentication boundary, or the entire HTTP endpoint**. Without clear boundaries, p95/p99 look falsely good on fast rejections or falsely inflated by slow controllers.

Use **monotonic `Timer`s** for durations, **server `Clock`** for signed timestamp freshness, histogram buckets to aggregate percentiles across pods, and fixed enum labels to prevent leaking shared secrets, full HMAC tags, client/key IDs, or nonces. Measure **success, rejected, unavailable, error, and cancellation** alike; keep latency SLOs paired with **availability and security correctness**.

In Spring MVC, stop timers when the verifier finishes **before authorization/controllers**. In WebFlux, start timers at **subscription via `Mono.defer`** and stop on termination via `doFinally`; include body-read latency whenever the `auth_total` contract mandates it. When Vault/KMS/Redis time out, **fail closed** without creating an authenticated principal, regardless of impact on p99.

A strong production setup combines **JCA golden vectors, Micrometer `MockClock` unit tests, Servlet/WebFlux integration tests, Prometheus/trace dashboards, multi-region key rotation/replay/concurrency fault injections, and runbooks**. Success means **requests are authenticated securely, latency is measured accurately, telemetry leaks no secrets, and operational decisions rest on trustworthy data**.
