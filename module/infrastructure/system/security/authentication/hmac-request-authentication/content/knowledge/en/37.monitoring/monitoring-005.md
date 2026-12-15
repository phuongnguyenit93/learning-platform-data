# Timestamp Failure Metrics in HMAC Authentication

## 1. Why Measure Timestamp Failures?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, client and server use a **shared secret** to compute and verify an HMAC over an agreed **canonical request**. Depending on the contract, the canonical request contains the method, URI, signed headers, and/or a body digest. This mechanism authenticates integrity and possession of the secret; timestamp and nonce add anti-replay protection, while resource access permissions are checked at the **authorization** layer.

In the **Monitoring** chapter, the **Timestamp Failure Metrics** lesson focuses on turning timestamp validation results into explainable, alertable operational metrics. A request with a valid HMAC signature can still be rejected if its timestamp is too old or too far in the future. Causes may include client clock skew, requests queued too long at a gateway/proxy, clients reusing previously signed requests on retry, invalid timestamp formats, or forged traffic.

Example request:

~~~http
POST /api/signed/payments HTTP/1.1
X-Key-Id: merchant-a-v2
X-Timestamp: 2026-11-28T03:20:00Z
X-Nonce: 401c8f19-e01c-4bbc-bfa3-91b2412682a6
X-Signature: <base64-hmac-sha256>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

Suppose the contract uses UTC timestamps and an accepted window of **±5 minutes**. If the service clock is `03:30:00Z`, the timestamp in the example will be rejected as too old. The ±5-minute figure is an **example only**, not a universal HMAC default. Actual windows must be agreed upon, balancing network latency, clock drift, and replay risk.

After this lesson, learners will be able to:

1. Precisely define a *timestamp failure* and distinguish it from signature failures, nonce replays, and infrastructure errors.
2. Design **counter**, error rate, and latency metrics along with bounded-cardinality labels.
3. Integrate Micrometer into Java/Spring Security without logging sensitive values or unverified labels.
4. Use Prometheus/Grafana to distinguish client clock errors, gateway changes, and forged request attacks.
5. Test time boundaries, counter increments, HTTP statuses, and behavior across multiple serving replicas.

## 2. Where Does Timestamp Failure Occur?

An HMAC authenticator typically performs the following steps:

~~~mermaid
flowchart TD
    A[Request enters HMAC-protected API] --> B[Check required headers, syntax, and limits]
    B --> C{Timestamp valid per server clock?}
    C -- Missing/malformed/old/future --> D[Count timestamp rejection]
    D --> E[Generic 401; stop request]
    C -- Valid --> F[Look up active key and verify canonical HMAC]
    F -- Invalid --> G[401 credential failure]
    F -- Valid --> H[Atomic nonce claim]
    H -- Already used --> I[401 replay failure]
    H -- Nonce store error --> J[503, fail closed]
    H -- Accepted --> K[Authenticated principal]
    K --> L{Sufficient authority / right resource?}
    L -- No --> M[403]
    L -- Yes --> N[Business handler]
~~~

This is **one illustrative processing order**, where timestamp checks run early to discard expired requests and reduce key-lookup/HMAC cost. Other systems may choose to verify the MAC first and evaluate the timestamp afterward to change security and observability properties. **What is mandatory is defining the order clearly, scoping metrics accordingly, and keeping external responses consistent.**

If the timestamp is checked **before HMAC verification**, client-supplied timestamp and key ID values are still **untrusted**. A forged request with a bad timestamp will also increment the counter. Do not treat a `TOO_OLD` error at this stage as proof that a specific partner's clock is skewed. If checked after MAC verification, the metric measures a different request set: only requests passing signature checks enter the measurement. Dashboards and alerts must know which set is being measured.

**Only after signature verification** should nonces be claimed, preventing forged requests from consuming real requests' nonces. A valid timestamp **does not equal** authenticated; canonical signature, key validity, and anti-replay must still be checked. Nor does a valid HMAC mean the principal has permission to call the endpoint.

## 3. Classifying Timestamp Errors with Finite Codes

Do not use free-form messages like `"Timestamp 2026-... for merchant-a expired"` as a label. Define fixed outcomes:

| Internal Code | Condition | Operational Meaning |
|---|---|---|
| `valid` | Timestamp parsed and within allowed window | Timestamp step passed |
| `missing` | Required timestamp header absent | Client missing credential or forged traffic |
| `malformed` | Invalid format, duplicate header, oversized, or invalid value | Client SDK contract bug, gateway anomaly, or malicious input |
| `expired` | Timestamp older than lower bound | Slow client clock, stale retry, long-queued request, or replay |
| `future` | Timestamp newer than upper bound | Fast client clock, wrong timezone, serialization bug, or forged traffic |

Name metrics and labels so their meanings remain stable over time. For instance, a new version might rename `expired` to `too_old`, in which case dashboards, alerts, and long-term analytics must be updated by version; avoid silent renames during rollouts.

### Distinguishing from Other Failures

| Symptom | Counted as Timestamp Failure? | Related Event |
|---|---|---|
| Expired timestamp | **Yes** | `hmac.timestamp.rejected`, reason `expired` |
| Malformed timestamp syntax | **Yes** if metric definition includes format errors | `malformed` |
| Wrong HMAC signature with valid timestamp | **No** | Signature/credential failure |
| Previously used nonce with valid timestamp | **No** | Replay failure |
| Nonce store unavailable | **No** | Verification unavailable |
| Old key revoked during key rotation | **No** | Credential/key failure |
| Valid HMAC but principal lacks `payments:write` | **No** | Authorization denied, 403 |
| Proxy alters URI/header/body causing MAC mismatch | **No**, unless timestamp itself was altered and fails check | Canonical/signature failure |

**Never diagnose a "timestamp failure" solely from HTTP 401.** An API may intentionally return the same 401 across multiple authentication failures to minimize information leakage. Only the checker that knows the result may emit the corresponding internal reason.

## 4. Clocks, Acceptance Windows, and Time Boundaries

Let:

- `now` be the time read from the **service's trusted clock** at check time.
- `ts` be the parsed request timestamp.
- `W` be the allowed skew per contract.

Illustrative rule:

~~~text
ts < now - W    => expired
ts > now + W    => future
otherwise       => valid
~~~

Both boundaries `now - W` and `now + W` are considered **valid** in this example. If an API uses exclusive bounds, document that clearly and test consistently. The clock should be a synchronized UTC source; never substitute client/gateway-claimed timestamps for the service's current time. Injecting the clock enables deterministic time in tests.

### Common Clock Issues

**Client clock skew.** A partner machine lacks time synchronization or has misconfigured timezones. For example, a client outputs local time with a trailing `Z` as if UTC, creating hours of offset. The server must parse strictly per signed contract and not "guess" timezones to fix it.

**Gateway/proxy delays.** Requests may sit in queues, be retried across intermediate hops, or traverse regions, causing timestamps to expire before service validation. Measuring gateway and service timings helps locate bottlenecks; do not blindly pad the window for queue time without evaluating the replay window.

**Server clock skew across replicas.** The same request may be accepted by replica A and rejected by replica B if their clocks differ. Monitor time-sync health, test across multiple replicas, and enforce a uniform policy `W`.

**Overly wide time windows.** Increasing `W` reduces latency-driven rejections, but extends the duration a signature can be replayed; nonce store TTL must be adjusted accordingly. Never widen the window simply because dashboards show many `expired` errors without finding the root cause.

**Confusing wall-clock time with elapsed time.** Use `Clock.instant()` to validate UTC timestamps; use a monotonic clock (such as `System.nanoTime()`) to measure processing duration. Never use `System.currentTimeMillis()` to compute latency across system clock adjustments.

## 5. Safe and Consistent Metric Design

Maintain a counter measuring **each execution of the timestamp check** and its classified result:

~~~text
hmac_timestamp_checks_total{
  service="payment-service",
  route="payments.create",
  outcome="rejected",
  reason="expired"
}
~~~

This shows the exported Prometheus format. In Micrometer, register the counter with logical name `hmac_timestamp_checks`; Prometheus normally appends `_total` for counters.

### 5.1. Defining the Sample Set

A **timestamp check** is one entry of a request into the timestamp check function where it concludes with an outcome (`valid`, `missing`, `malformed`, `expired`, `future`). Increment the counter **exactly once** per concluded check, even if the client disconnects afterward.

If a request is rejected for body size or by WAF before reaching the timestamp step, it **does not belong in the denominator** of `hmac_timestamp_checks_total`. Thus, an additional metric may be needed:

~~~text
hmac_auth_requests_total{route="payments.create",outcome="accepted|rejected|unavailable"}
~~~

This counter measures attempts at a separately defined authentication boundary. Never mix two different denominators into one ratio. In particular, a request can pass the timestamp check and then fail MAC verification; the timestamp counter records `valid` while the authn counter records `rejected`, and that is **not a contradiction**.

If a filter performs internal retries to fetch keys or write nonces, do not increment the timestamp check multiple times just because one HTTP request is retrying dependencies. Count one attempt at the check boundary, or record dependency call counts separately if needed.

### 5.2. Which Labels Should and Should Not Be Used?

| Label | Recommendation | Rationale |
|---|---|---|
| `service`, `environment` | Yes, from server config | Finite value set |
| `route` | Yes, server **route ID/template** | Compare endpoints without leaking raw URIs |
| `outcome` | Yes, `accepted` or `rejected` | Restricted to two values |
| `reason` | Yes, enum `valid/missing/malformed/expired/future` | Shows error trends |
| `deployment_version` | Consider, if version count stays small | Aids release correlation but risks cardinality growth |
| `key_id`, `client_id`, `tenant_id` | Avoid on general counters | Risks leaking identifiers and raising cardinality |
| `timestamp`, `nonce`, `signature` | **No** | Per-request values, sensitive or attacker-controlled |
| `request_id`, `trace_id`, `raw_path`, `raw_query` | **No** | Nearly unbounded cardinality and info-leak risk |
| `client_ip`, `user_agent` | Avoid on this metric | Hard to bound values, easily spoofed |

When partner-level investigation is needed, use access-controlled logs with an identifier verified after authentication, or dedicated dashboards with explicit data and cardinality policies. **Never use `X-Key-Id` from unauthenticated requests as a metric label.** Attackers can send millions of random values to exhaust metric memory.

### 5.3. Supplementary Metrics

Beyond the main counter, consider:

- `hmac_auth_verification_duration_seconds` as a histogram/timer by controlled route and outcome, to spot slow verifiers.
- Server NTP/clock synchronization health metrics from trusted infrastructure, kept separate from client-sent timestamps.
- Ingress-to-service latency if reliable cross-hop measurement exists; do not directly subtract two unsynchronized clocks.
- Separate counters for `replay_rejected`, `signature_invalid`, and `verification_unavailable` for correlation.
- Timestamp rejection rate alongside actual traffic volume; raw counts alone are easily misread when QPS fluctuates.

For clock skew inferred from `ts - now`, avoid feeding unauthenticated deltas into default histogram metrics without value clamping. Attacker-crafted headers can distort distributions; measure only in appropriate scopes, clamp absolute values, and clearly note whether a valid MAC is required.

## 6. Testable Java 17+ Timestamp Check Example

To avoid real-time flakiness in unit tests, separate the validator from the HTTP filter and inject `Clock`.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Objects;

public final class HmacTimestampValidator {
    public enum Result {
        VALID, MISSING, MALFORMED, EXPIRED, FUTURE
    }

    private final Clock clock;
    private final Duration allowedSkew;

    public HmacTimestampValidator(Clock clock, Duration allowedSkew) {
        this.clock = Objects.requireNonNull(clock);
        this.allowedSkew = Objects.requireNonNull(allowedSkew);
        if (allowedSkew.isNegative() || allowedSkew.isZero()) {
            throw new IllegalArgumentException("allowedSkew must be positive");
        }
    }

    public Result check(String rawTimestamp) {
        if (rawTimestamp == null) {
            return Result.MISSING;
        }
        if (rawTimestamp.isBlank() || rawTimestamp.length() > 40) {
            return Result.MALFORMED;
        }

        final Instant signedAt;
        try {
            // Example accepts Instant.parse format (UTC/offset ISO-8601).
            // If contract strictly requires 'yyyy-MM-ddTHH:mm:ssZ' only,
            // use a corresponding strict parser/validation.
            signedAt = Instant.parse(rawTimestamp);
        } catch (DateTimeParseException invalid) {
            return Result.MALFORMED;
        }

        Instant now = clock.instant();
        if (signedAt.isBefore(now.minus(allowedSkew))) {
            return Result.EXPIRED;
        }
        if (signedAt.isAfter(now.plus(allowedSkew))) {
            return Result.FUTURE;
        }
        return Result.VALID; // Both bounds are inclusive.
    }
}
~~~

**Example scope:** this function only evaluates time; it does not prove the header was HMAC-signed. The HTTP adapter must handle **duplicate**, missing, oversized, wrong-charset/format headers and check the contract, after which the verifier validates the signature, key state, and nonce.

If timestamps strictly require `2026-11-28T03:20:00Z` with no fractional seconds or non-Z offsets, `Instant.parse` accepts broader formats than desired. Enforce strict formatting **before** returning `VALID`. Specifically, never parse with the JVM's default timezone or append `Z` when a client omits timezone info.

### 6.1. Counting Outcomes with Micrometer

This Micrometer example pre-creates five `Counter` instances with finite labels. `routeId` must be a value **selected from the server configuration registry**, never the raw URL string or client-supplied header:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.EnumMap;
import java.util.Map;

public final class HmacTimestampMetrics {
    private final Map<HmacTimestampValidator.Result, Counter> counters =
            new EnumMap<>(HmacTimestampValidator.Result.class);

    public HmacTimestampMetrics(
            MeterRegistry registry, String serviceId, String routeId) {
        for (HmacTimestampValidator.Result result :
                HmacTimestampValidator.Result.values()) {

            String outcome = result == HmacTimestampValidator.Result.VALID
                    ? "accepted" : "rejected";
            String reason = result.name().toLowerCase(java.util.Locale.ROOT);

            counters.put(result, Counter.builder("hmac_timestamp_checks")
                    .description("HMAC timestamp validation outcomes")
                    .tag("service", serviceId)
                    .tag("route", routeId)
                    .tag("outcome", outcome)
                    .tag("reason", reason)
                    .register(registry));
        }
    }

    public void record(HmacTimestampValidator.Result result) {
        counters.get(result).increment();
    }
}
~~~

After each `check` call, an orchestrating component increments the counter once:

~~~java
HmacTimestampValidator.Result result =
        timestampValidator.check(singleTimestampHeader);
timestampMetrics.record(result);

if (result != HmacTimestampValidator.Result.VALID) {
    // Generic 401 response; prevent business execution.
    authenticationEntryPoint.commence(request, response, invalidCredentials);
    return;
}

// Continue with key/canonical HMAC verification and atomic nonce claim.
// Create Authentication only after full authentication succeeds.
~~~

This is **orchestration-layer pseudocode** for Servlet/Spring Security; `request`, `response`, and `invalidCredentials` come from the actual filter. In WebFlux, the equivalent flow must return `Mono<Void>`, avoid `block()`, and propagate security context via Reactor Context.

Attach the metric at **a single location** right after the timestamp validator decision. Do not simultaneously increment counters in the filter, verifier, entry point, and global exception handler; otherwise one request could increment multiple times. When a filter skips a route that does not require HMAC, do not record `MISSING` simply because the route lacks the header.

**Depending on the framework**, you can pass results as a record/evaluation object carrying `Result` instead of throwing exceptions for every branch; this delivers exact reasons to metrics while keeping the external response a generic 401.

## 7. Reading Results in Prometheus

Assume the exporter emits `hmac_timestamp_checks_total` with labels `service`, `route`, `outcome`, and `reason`.

### 7.1. Rejected Timestamp Rate

~~~promql
sum by (service, route, reason) (
  rate(hmac_timestamp_checks_total{outcome="rejected"}[5m])
)
~~~

Units are **rejected request checks per second**, averaged over 5 minutes. Inspect `expired`, `future`, and `malformed` separately to spot the dominant failure mode.

### 7.2. Timestamp Failure Ratio

~~~promql
sum by (service, route) (
  rate(hmac_timestamp_checks_total{outcome="rejected"}[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(hmac_timestamp_checks_total[5m])
  ),
  1e-9
)
~~~

The result is a **ratio between 0 and 1** across matching series. Multiply by 100 to display as percentages. `clamp_min` only avoids division by zero when the denominator is tiny; it **does not** make ratios statistically meaningful at low traffic—track sample counts and avoid alerting off a handful of requests.

### 7.3. Total Timestamp Rejections in a Window

~~~promql
sum by (service, route, reason) (
  increase(hmac_timestamp_checks_total{outcome="rejected"}[15m])
)
~~~

`increase` on a counter estimates event counts over a 15-minute window and suits investigative dashboards. When an instance restarts, its in-process counter resets to 0; Prometheus handles resets under counter semantics rather than taking raw differences between two scrapes.

### 7.4. Distinguishing "Client Clock" vs "Gateway Bug"

A dashboard can place side by side:

| Panel | Question |
|---|---|
| Timestamp rejections by `reason` | Is `expired` or `future` rising? |
| Timestamp failure rate by route | Is only one API affected or multiple APIs? |
| Timestamp checks/second | Is volume high enough to draw conclusions? |
| Signature/replay rejections | Do timestamp errors rise alongside MAC or replay errors? |
| Gateway request duration and upstream queue | At which hop did the new delay appear? |
| Clock sync health by instance | Is any replica experiencing clock drift? |
| Deployment/config changes | Did timestamp format, window, proxy, or SDK change? |

If one route spikes in `expired` right after a proxy change, check queuing/retries and request forwarding. If `future` spikes for certain authenticated clients, check client clocks and timezones through safe support channels. If `malformed` spikes system-wide, check SDK versions/parsing contracts as well as forged rejected traffic.

**Do not blame a specific partner solely from an unverified key ID or a 401 chart.** Pre-MAC data can be spoofed by attackers; combine request correlation, authorized internal logs, and verified information.

## 8. Context-Aware Alerting

A timestamp failure alert should combine **ratio + sample count + sustained duration**, rather than firing on a single bad request. Illustrative example for operations teams to tune with real data:

~~~text
Candidate conditions:
- Timestamp failure rate > 2% over 10 minutes
- At least 200 timestamp checks in 10 minutes
- Clear deviation from the same route's baseline
- Labeled with bounded-cardinality route and reason

Do not use these thresholds as a default SLO for every system.
~~~

To reduce noise, alerts can be categorized:

- **Integration alert:** sustained rise in `expired` or `future` after SDK/gateway changes, with legitimate customer impact confirmed via authorized data.
- **Infrastructure alert:** a replica's clock drifts or NTP loses sync, or gateway latency visibly climbs.
- **Suspected abuse alert:** rapid jump in `malformed`/`missing` alongside many requests failing signature checks; cross-reference with rate-limit/WAF without treating it as definitive proof of an attack.
- **Anti-replay alert:** rising `replay_rejected` requires a separate dashboard/metric, as timestamps and nonces are distinct mechanisms.

Overly sensitive thresholds cause on-call fatigue; overly broad ones hide customer failures. Tune to baselines, request frequencies, service hours, and business impact. Avoid putting client IDs/key IDs into alert labels; use route and correlation/traces from authorized log systems when investigating individual cases.

## 9. Testing Timestamp Metrics and HTTP Behavior

Testing spans multiple layers, but suites must verify **both security enforcement and counter values**. An accurate metric cannot compensate for a filter that mistakenly lets an out-of-window request reach the controller.

### 9.1. Unit Testing Time Boundaries with a Fixed Clock

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class HmacTimestampValidatorTest {
    private final HmacTimestampValidator validator =
            new HmacTimestampValidator(
                    Clock.fixed(
                            Instant.parse("2026-11-28T03:30:00Z"),
                            ZoneOffset.UTC),
                    Duration.ofMinutes(5));

    @Test
    void checksBothSkewBoundaries() {
        assertEquals(HmacTimestampValidator.Result.VALID,
                validator.check("2026-11-28T03:25:00Z")); // Lower bound
        assertEquals(HmacTimestampValidator.Result.VALID,
                validator.check("2026-11-28T03:35:00Z")); // Upper bound
        assertEquals(HmacTimestampValidator.Result.EXPIRED,
                validator.check("2026-11-28T03:24:59Z"));
        assertEquals(HmacTimestampValidator.Result.FUTURE,
                validator.check("2026-11-28T03:35:01Z"));
    }

    @Test
    void treatsMissingAndMalformedSeparately() {
        assertEquals(HmacTimestampValidator.Result.MISSING,
                validator.check(null));
        assertEquals(HmacTimestampValidator.Result.MALFORMED,
                validator.check("not-a-timestamp"));
    }
}
~~~

### 9.2. Testing That Counters Do Not Double-Increment

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class HmacTimestampMetricsTest {
    @Test
    void incrementsOnlyTheCorrespondingReason() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            HmacTimestampMetrics metrics =
                    new HmacTimestampMetrics(
                            registry, "payment-service", "payments.create");

            metrics.record(HmacTimestampValidator.Result.EXPIRED);
            metrics.record(HmacTimestampValidator.Result.EXPIRED);
            metrics.record(HmacTimestampValidator.Result.VALID);

            assertEquals(2.0, registry.get("hmac_timestamp_checks")
                    .tag("reason", "expired")
                    .counter().count());
            assertEquals(1.0, registry.get("hmac_timestamp_checks")
                    .tag("reason", "valid")
                    .counter().count());
        }
    }
}
~~~

This tests the metric layer and does not replace HTTP integration tests. In real Spring MVC / Spring WebFlux runs, verify that expired-timestamp requests **return 401, do not invoke the handler**, emit one accurate metric event, and do not disclose timestamp/nonce values in the response.

### 9.3. Integration Test Matrix

| Case | HTTP/Behavior | Metric |
|---|---|---|
| Timestamp on exact lower/upper bound | Continues MAC verification; does not auto-pass entire request | `valid` increments once per check |
| Timestamp older than bound | 401; no side effects | `expired` increments |
| Timestamp too far in future | 401; no side effects | `future` increments |
| Missing, empty, or duplicate header | 401 or 400 per policy; stops | `missing` or `malformed` once |
| Bad MAC with valid timestamp | 401; no business execution | Timestamp `valid`, MAC failure in separate metric |
| Bad timestamp **and** bad MAC | Per defined check order; external error remains generic | No MAC result recorded if unverified |
| Nonce replay with valid timestamp | 401 replay | Timestamp `valid`; replay metric increments separately |
| Revoked key during rotation | 401 credential | Not attributed as timestamp failure |
| Nonce/key store failure | 503; fail closed | Separate infra metric, no fake `expired` |
| Valid HMAC without permission | 403; no side effects | Timestamp `valid`; authorization denied separately |
| Gateway queues request past window | 401 `expired` once past window | `expired` rate rises, correlates with gateway latency |
| Replica clock skew | May yield different outcomes per instance | Detected via clock-health metrics/traces |
| Spoofed random key IDs | Rejected if invalid | **Must not generate labels per key ID** |
| 2 replicas receive same nonce concurrently | At most one passes nonce claim | Timestamp may be `valid` for both; replay separate |
| Public route outside HMAC security chain | Per route security policy | Does not increment HMAC timestamp metrics |

### 9.4. Testing Through Gateways/Proxies

Sign timestamps and canonical requests on the client, send through real ingress or equivalent test gateways, and verify:

1. The gateway preserves the signed timestamp header even when rewriting public paths; the service uses agreed signed inputs.
2. Duplicate timestamp headers or headers added by intermediate hops are handled per contract; never arbitrarily pick first/last values.
3. Requests delayed/timed out past the window receive 401; `expired` increments and the handler does not execute.
4. Proxies cannot "fix" timestamps by rewriting a new value without a valid new signature.
5. Client retries use new timestamps/nonces and recomputed signatures; use separate idempotency keys for writes to avoid duplicate transactions.

## 10. Common Implementation Pitfalls

**Setting `reason` from exception text.** A message like `"timestamp for merchant-a is 600 seconds old"` is unfit as a metric label: it increases cardinality and risks leaking identifiers. Use finite enums and protected logs when details are needed.

**Using client time as the reference clock.** The timestamp header is client-supplied data and cannot act as "trusted current time." The server must read its own clock; only consume forwarded metadata within verified boundaries.

**Lumping all 401s into timestamp failures.** Invalid signatures, nonce replays, or revoked keys are separate causes. Only the timestamp step's recorder should record timestamp outcomes.

**Double counting across retries or multi-layer filters.** If gateway and service emit identically named/labeled metrics over different sample sets, dashboards sum incomparable attempts. Separate namespaces or fixed `component` labels, and clearly define where an event is counted.

**Putting key ID/nonce/raw path into labels.** Attackers controlling inputs can create unbounded time series and leak client/tenant details. Only use trusted route IDs/templates and fixed reasons.

**Widening the timestamp window to silence alerts.** Wider windows cut `expired` rejections but enlarge replay exposure and demand longer nonce TTLs; investigate clocks/proxies first.

**Storing nonces before verifying the MAC.** Forged requests could pre-occupy nonces belonging to legitimate requests. Nonces must be claimed atomically within trusted client/key scope **after HMAC succeeds**.

**Confusing 403 with timestamp errors.** An authenticated principal lacking API permissions is an authorization failure; the timestamp metric may still be `valid`.

**Ignoring service clock drift.** Skewed replicas can reject batches of legitimate requests. Monitor clock health and verify NTP/time-sync behavior in multi-region deployments.

## 11. Operational Checklist

- [ ] Clearly define HMAC signing contract, timestamp format, timezone, window bounds, and pre/post-MAC check ordering.
- [ ] Use server-side `Clock` to evaluate timestamps and unit-test time boundaries.
- [ ] Timestamp validator returns a fixed enum: `valid/missing/malformed/expired/future`.
- [ ] Counter increments **once** per check, with documented scope and denominator.
- [ ] Route/service/reason/outcome come from server config or enums; never put headers/key IDs/nonces/timestamps/raw URLs in metric labels.
- [ ] Generic 401 for invalid credentials/timestamps, 403 for permission errors, 503 when unable to verify; no secret/canonical leakage.
- [ ] A valid timestamp never creates an `Authentication` on its own; still verify HMAC, active key, and atomic anti-replay nonce.
- [ ] Dashboard displays request counts, error ratios, reason breakdowns, and clock/gateway health.
- [ ] Alerts combine ratio, volume, baseline, and sustained duration; never infer root cause from counters alone.
- [ ] Tests cover both window edges, clock skew, proxy traversal, multi-replica, key rotation, and nonce-store failure fallbacks.
- [ ] Every rejected request skips business execution; prevent double counting across filters/layers.
- [ ] Metrics, logs, and traces comply with cardinality caps, sensitive-data rules, and retention policies.

**Key takeaway:** timestamp failure metrics are only useful when there is a **precise definition of when measurement occurs and which request set is measured**. Finite error codes help uncover clock skew, delayed requests, and malformed inputs; however, pre-HMAC data is client-claimed and spoofable. Proper observability must pair with canonical request, signature, nonce, key rotation, and authorization checks to both diagnose integration faults and preserve security boundaries.
