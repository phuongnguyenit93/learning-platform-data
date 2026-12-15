# Alerting on Authentication Spikes: Detecting and Handling HMAC Authentication Surges

## 1. Why Alert on Authentication Spikes?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, HTTP requests are authenticated using HMAC with a shared secret and an agreed **canonical request**. The canonical request may protect the method, URI/query, signed headers, and body digest. The server must also verify timestamps, anti-replay nonces, and key states during rotation before establishing an authenticated identity and performing **authorization**.

When thousands of requests suddenly appear, multiple scenarios can produce nearly identical symptoms:

- A partner increases legitimate traffic after a data sync batch.
- A client SDK is released with broken canonicalization, causing massive `401`s from `MAC_MISMATCH`.
- A gateway changed how it rewrites paths/headers or decompresses bodies, turning previously valid signatures invalid.
- A client retries improperly, replaying the same timestamp/nonce and driving up `NONCE_REPLAY`.
- A key was just revoked or its overlap window expired while some clients still sign with the old key.
- An attack sends a flood of requests with missing or forged signatures.
- The key lookup store or nonce store disconnects, causing infrastructure failures rather than invalid credentials.

**Alerting on authentication spikes** means detecting sudden surges in **authentication volume, rejection counts, or failure ratios** relative to baseline, and turning those findings into actionable signals for investigation. A single isolated `401` is rarely enough to alert; what matters are trends, volume, root cause, and business impact.

After this lesson, learners can build HMAC metrics and alerts, distinguish `401/403/429/503`, use Prometheus/Micrometer without exploding cardinality, design thresholds that limit false positives, write runbooks, and test under key rotation, gateway, and replay attack scenarios.

## 2. Clearly Define What "Authentication Spike" Refers To

| Spike Type | Primary Signal | Always a Security Incident? | Initial Action |
| --- | --- | --- | --- |
| Surge in total **authentication attempts** | Requests/s entering HMAC API boundary | No; could be a legitimate peak | Check sync schedules, campaigns, capacity |
| Surge in **authentication failures** | `401` or `failure` outcome at verifier | No; could be SDK/gateway contract change | Inspect internal reason codes and deploy timestamps |
| Surge in **failure ratio** | Failures / total attempts | No; high ratio on tiny sample can be noise | Check minimum sample gate and time window |
| Surge in **nonce replays** | Nonce claim already exists | May be buggy retries or suspicious activity | Inspect SDK retries while checking for abuse |
| Surge in **timestamp invalid** | Timestamps outside allowed window | May be clock drift | Check client/server clocks and NTP |
| Surge in **key unusable** | Key expired, revoked, or wrong lifecycle | May be unsynchronized rotation | Check revocation schedule, caches, client rollouts |
| Surge in **infrastructure errors** | Key registry, nonce store errors, timeouts | Usually an availability issue | Investigate dependencies and fail-closed behavior |
| Surge in **authorization denied** | `403` after valid HMAC | **Not** a signature failure | Check client permissions, tenants, policies |

A common mistake is lumping every non-`2xx` response into "authentication failure." `403` means the identity may already be authenticated yet lacks permission; `429` means rate limiting; `503` can reflect an unavailable dependency. These categories should have **separate metrics and runbooks**.

**Note:** HTTP status is a supporting signal, yet the best source of truth for authentication causes is the **decision result of the HMAC verifier/`AuthenticationManager`**. A `401` produced by another mechanism must not be automatically counted as an HMAC failure.

## 3. Measurement Point Placement and Counting Exactly Once

```mermaid
flowchart TD
    A["Client / partner"] --> B["Gateway: inbound HTTP rate\n+ request correlation"]
    B --> C["HMAC authentication filter"]
    C --> D["AuthenticationManager / HMAC verifier"]
    D --> E{"Final attempt outcome?"}
    E -- "Valid" --> F["attempt outcome=success"]
    E -- "Invalid credentials/freshness" --> G["attempt outcome=failure\nbounded enum reason"]
    E -- "Key/nonce store unavailable" --> H["attempt outcome=error\nfail closed"]
    F --> I["Spring Security authorization"]
    I --> J{"Authorized?"}
    J -- "No" --> K["authz denied metric; 403"]
    J -- "Yes" --> L["Controller / business"]
    G --> M["401; skip business logic"]
    H --> N["Appropriate server error; skip business logic"]
```

Choose a clear **attempt counting boundary**. For example, each HTTP request entering an HMAC-protected endpoint produces one attempt; once authentication finishes, that attempt receives **exactly one outcome**:

- `success`: MAC, timestamp/nonce, key status, and authentication requirements passed.
- `failure`: missing/wrong credentials, bad signature, replay, invalid timestamp, or disallowed key.
- `error`: unable to authenticate due to system failures like vault/key store or nonce store outages; fail closed.

Do not count a request twice in both `OncePerRequestFilter` **and** `AuthenticationProvider`. If the filter runs again on async/error dispatches or is double-registered across servlet/security chains, ensure the measurement point preserves single-attempt semantics. In Spring WebFlux, never call standalone `subscribe()` to increment counters: authentication must be one publisher inside the request flow.

If a request is blocked by the gateway before reaching the backend, the backend cannot count it. Hence **gateway inbound metrics** and **HMAC verification metrics** measure two distinct request sets; display both instead of expecting counters to match identically.

## 4. Proposed Metric Schema

A sample schema for `order-api`, using Micrometer and Prometheus:

| Metric | Type | Recommended Labels | Meaning |
| --- | --- | --- | --- |
| `hmac_auth_attempts_total` | Counter | `environment`, `service`, `route`, `outcome` | Exactly one outcome per attempt |
| `hmac_auth_failures_total` | Counter | `environment`, `service`, `route`, `reason` | Internal details, counting only `failure` |
| `hmac_auth_verification_seconds` | Histogram/Timer | `environment`, `service`, `route`, `outcome` | Parser, key lookup, MAC, and nonce claim latency |
| `hmac_auth_dependency_errors_total` | Counter | `environment`, `service`, `dependency` | Errors in `key_store`, `nonce_store`, `policy_store` |
| `hmac_authorization_denied_total` | Counter | `environment`, `service`, `route`, `policy_class` | Valid HMAC but insufficient permission |
| `http_server_requests_seconds` | Histogram/Timer per instrumentation | `service`, `route`, `status` | System-wide HTTP impact |

In Prometheus, exported metric names depend on naming conventions/exporters. With Micrometer name `hmac.auth.attempts`, Prometheus typically receives `hmac_auth_attempts_total`; **verify the exact exported series name** before writing PromQL queries or alert rules.

### 4.1. Labels That Must Never Be Added to Counters

Do not attach `request_id`, `trace_id`, `nonce`, raw signatures, raw URLs/queries, raw user agents, unbounded `key_id`s, or per-partner `client_id`s to Prometheus labels. Those values have huge cardinality, inflating storage/query costs and risking identity leakage.

Instead:

- `route` uses a fixed **route template/route key**, such as `integrations.orders.create`, never `/orders/O-948251`.
- `reason` comes from a finite enum such as `mac_mismatch`, `nonce_replay`, `timestamp_invalid`, `key_unusable`, `missing_evidence`.
- `environment`, `service`, and `outcome` come from controlled value lists.
- If client- or key-version investigation is needed, use **access-controlled audit logs** with verified client references; aggregate metrics do not replace audit logs.

### 4.2. Failure Reasons Are Internal

`reason="mac_mismatch"` helps determine whether a `401` surge comes from canonicalization or credentials. Yet client responses need not expose detailed reasons: an HMAC-only API can return `401 Unauthorized` with a generic public code like `INVALID_REQUEST_AUTHENTICATION` to curb key enumeration/oracles.

Even if a key ID exists in the registry, **do not** record an authenticated `client_id` if the MAC fails. An attacker can choose any real partner's key ID. An `Authentication` and its authorities are only trusted after the verifier completes all mandatory checks.

## 5. Java Micrometer Instrumentation Example

Define finite outcome and reason enums:

```java
public enum AuthOutcome {
    SUCCESS, FAILURE, ERROR
}

public enum AuthFailureReason {
    MISSING_EVIDENCE,
    MAC_MISMATCH,
    TIMESTAMP_INVALID,
    NONCE_REPLAY,
    KEY_UNUSABLE
}
```

A simple recorder:

```java
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Locale;

public final class HmacAuthMetrics {
    private final MeterRegistry registry;
    private final String environment;
    private final String service;

    public HmacAuthMetrics(
            MeterRegistry registry, String environment, String service) {
        this.registry = registry;
        this.environment = environment;
        this.service = service;
    }

    public void record(
            String routeKey,
            AuthOutcome outcome,
            AuthFailureReason reason) {

        // routeKey MUST come from an internal route allowlist,
        // never from raw client-sent URIs.
        String safeRoute = KnownHmacRoutes.requireKnown(routeKey);
        String outcomeLabel =
                outcome.name().toLowerCase(Locale.ROOT);

        registry.counter("hmac.auth.attempts",
                "environment", environment,
                "service", service,
                "route", safeRoute,
                "outcome", outcomeLabel)
                .increment();

        if (outcome == AuthOutcome.FAILURE && reason != null) {
            registry.counter("hmac.auth.failures",
                    "environment", environment,
                    "service", service,
                    "route", safeRoute,
                    "reason", reason.name().toLowerCase(Locale.ROOT))
                    .increment();
        }
    }
}
```

`KnownHmacRoutes` is an application-defined helper, e.g., mapping requests to `integrations.orders.read` or `integrations.orders.create`. `environment` and `service` are finite server configuration values. Never pass `request.getRequestURI()` directly as a label.

At a single authentication orchestration point, call `record(...)` **once** after the outcome is determined. Avoid also incrementing counters in the filter, provider, exception handler, and controller for the same attempt. Infrastructure exceptions map to `ERROR`; client authentication failures map to `FAILURE`. `AUTHORIZATION_DENIED` is a separate event after `SUCCESS` and does not alter the HMAC attempt outcome.

In high-throughput applications, pre-register/cache meters per finite label combination to reduce overhead. Inspect the real metrics endpoint, Actuator/Micrometer configuration, and access permissions; never expose sensitive metrics publicly.

## 6. Core Alerting Queries: Volume, Failure Rate, and Failure Ratio

Assume the exporter provides:

```text
hmac_auth_attempts_total{
    environment="prod",
    service="order-api",
    route="integrations.orders.create",
    outcome="failure"
}
```

### 6.1. Authentication Attempts Per Second

```promql
sum by (service, environment) (
  rate(hmac_auth_attempts_total{environment="prod"}[5m])
)
```

`rate(...[5m])` computes the 5-minute average per-second rate of a counter, handling counter resets per Prometheus semantics. `sum by` aggregates across instances and routes while preserving service/environment labels. When an API spans groups with distinct traffic profiles, consider also grouping by a **finite route key**.

### 6.2. Authentication Failures Per Second

```promql
sum by (service, environment) (
  rate(hmac_auth_attempts_total{
    environment="prod", outcome="failure"
  }[5m])
)
```

This is **absolute failure rate**. It can rise when valid traffic grows even if the error ratio stays constant. Therefore, alerts should combine failure ratio and capacity context.

### 6.3. Authentication Failure Ratio

```promql
sum by (service, environment) (
  rate(hmac_auth_attempts_total{
    environment="prod", outcome="failure"
  }[5m])
)
/
clamp_min(
  sum by (service, environment) (
    rate(hmac_auth_attempts_total{environment="prod"}[5m])
  ),
  0.001
)
```

`clamp_min` avoids dividing by zero or tiny denominators. However, **it does not fully solve low-traffic noise**: if only one request arrives and fails signature verification, the ratio hits 100%. Include a **minimum attempts** gate inside the window.

### 6.4. Attempts in 5 Minutes

```promql
sum by (service, environment) (
  increase(hmac_auth_attempts_total{environment="prod"}[5m])
)
```

`increase` estimates the counter increase over 5 minutes; results may be non-integers due to Prometheus extrapolation. Here it serves to verify sample size, not as financial evidence or exact request accounting.

## 7. Example Prometheus Alert Rules

These are **illustrative thresholds for learning and experimentation**, not production defaults to copy verbatim. Before deploying, calibrate using per-service baselines, traffic cycles, capacity, error budgets, and business priority.

```yaml
groups:
  - name: hmac-authentication-alerts
    rules:
      - alert: HmacAuthenticationTrafficSpike
        expr: |
          (
            sum by (service, environment) (
              rate(hmac_auth_attempts_total{environment="prod"}[5m])
            )
            >
            3 * clamp_min(
              sum by (service, environment) (
                rate(hmac_auth_attempts_total{environment="prod"}[1h])
              ), 0.1
            )
          )
          and
          sum by (service, environment) (
            rate(hmac_auth_attempts_total{environment="prod"}[5m])
          ) > 10
        for: 10m
        labels:
          severity: warning
          team: identity-platform
        annotations:
          summary: "HMAC authentication traffic spiked abnormally"
          description: "Service {{ $labels.service }} attempt rate exceeded baseline."

      - alert: HmacAuthenticationFailureRatioHigh
        expr: |
          (
            sum by (service, environment) (
              rate(hmac_auth_attempts_total{
                environment="prod", outcome="failure"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, environment) (
                rate(hmac_auth_attempts_total{environment="prod"}[5m])
              ), 0.001
            )
          ) > 0.20
          and
          sum by (service, environment) (
            increase(hmac_auth_attempts_total{environment="prod"}[5m])
          ) > 200
        for: 5m
        labels:
          severity: warning
          team: identity-platform
        annotations:
          summary: "HMAC authentication failure ratio exceeded 20%"
          description: "Service {{ $labels.service }} has a high failure ratio with sufficient traffic."

      - alert: HmacAuthenticationReplayBurst
        expr: |
          sum by (service, environment) (
            rate(hmac_auth_failures_total{
              environment="prod", reason="nonce_replay"
            }[5m])
          ) > 1
        for: 3m
        labels:
          severity: warning
          team: identity-platform
        annotations:
          summary: "Sudden nonce replay spike in HMAC verifier"
          description: "Check retry policies and replay indicators on {{ $labels.service }}."

      - alert: HmacAuthenticationDependencyError
        expr: |
          sum by (service, environment) (
            rate(hmac_auth_attempts_total{
              environment="prod", outcome="error"
            }[5m])
          ) > 0.1
        for: 5m
        labels:
          severity: critical
          team: identity-platform
        annotations:
          summary: "Infrastructure error during HMAC authentication"
          description: "Check key registry, nonce store, and timeouts."
```

**Reading the rules:**

1. `TrafficSpike` detects when the 5-minute attempt rate exceeds 3× the 1-hour average **and** stays above 10 requests/s across `for`. Because the 1-hour window includes the recent 5 minutes, this is a simple baseline rather than full anomaly detection.
2. `FailureRatioHigh` requires both a ratio over 20% **and** at least ~200 attempts in 5 minutes to curb low-traffic alerts.
3. `ReplayBurst` isolates `nonce_replay`. Never assume this automatically proves an attack: misconfigured retries show the same shape.
4. `DependencyError` separates key/nonce store failures from bad client MACs; in this case, the verifier must **fail closed**.

The `and` operator matches on `service, environment` label pairs. If metric labels across groups differ, alerts may silently fail to match. `for` requires the condition to persist across multiple evaluations, not an exact stopwatch if the evaluation interval changes.

**Important:** an unscraped metric or completely missing series can yield an empty expression rather than reporting "0 errors." Maintain separate alerts for scrape targets down, absent metrics, or missing telemetry; never treat silence as good security.

## 8. Choosing Thresholds: Avoiding Both False Alarms and Missed Incidents

A fixed threshold like "over 100 `401`s/min" can be far too high for a 10-req/min endpoint and far too low for a service handling tens of thousands of req/min.

Combine multiple signals:

- **Absolute failure rate:** how many requests fail per second/minute, and what is the overall impact?
- **Failure ratio:** percentage of failed attempts out of total attempts, filtering small-sample noise.
- **Traffic anomaly:** how much did total attempts jump compared to an appropriate baseline?
- **Reason composition:** are errors concentrated in `MAC_MISMATCH`, `NONCE_REPLAY`, `TIMESTAMP_INVALID`, or `KEY_UNUSABLE`?
- **Dependency health:** p95/p99 verification latency, nonce store/key registry timeouts, pool/CPU/memory saturation.
- **Customer impact:** did successful valid requests drop, and are business APIs affected?

### 8.1. Short Windows vs. Long Windows

`[1m]` or `[5m]` detect quickly yet are noisy. `[30m]` or `[1h]` smooth trends yet delay detection. Combine multiple windows, `for`, time-of-day/day-of-week baselines, or multi-tier alerts for strongly seasonal workloads.

For instance, do not equate 200 errors in an hour with 100,000 attempts against 200 errors in an hour with 220 attempts. Ratios reflect very different situations despite identical absolute counts.

### 8.2. Do Not Treat a 100% Ratio from One Request as a Major Incident

A low-traffic service receiving a single bad-signature request in 5 minutes shows a 100% failure ratio. Minimum-attempt gates and `for` cut false positives. For very low-volume systems where every request is critical, alert on **impacted key customer events** or dedicated severity rules rather than forcing generic ratio thresholds.

### 8.3. Scope Alerts by Route or Partner Cohort When Needed

An order-creation route is more sensitive than a read endpoint. Splitting by fixed `route` keys helps isolate endpoint-specific issues. Never put tens of thousands of `client_id`s into metric labels; when identifying who is impacted, query **access-controlled audit logs** via request ID/verified client reference, or approved finite partner cohorts.

## 9. Separating Authentication Errors from Authorization Errors on Dashboards

The HMAC verifier decides **authentication**; Spring Security and services decide **authorization**. Dashboards should separate them:

| Measurement | Event/Metric | Typical HTTP | Meaning |
| --- | --- | --- | --- |
| Invalid signature | `reason=mac_mismatch` | `401` | MAC or canonical bytes mismatch |
| Missing HMAC evidence | `reason=missing_evidence` | `401` | Request lacks valid proof |
| Invalid timestamp | `reason=timestamp_invalid` | `401` | Clock skew, delay, replay window |
| Nonce replay | `reason=nonce_replay` | `401` | Nonce already used within protected scope |
| Key unusable | `reason=key_unusable` | `401` | Rotation/revocation/registry policy |
| Missing `ORDER_CREATE` permission | `hmac_authorization_denied_total` | `403` | Signature may be valid yet lacks authority |
| Cross-tenant read | `authz.denied` event or domain denial | `403/404` | Ownership/tenant disallowed |
| Auth store unavailable | `outcome=error`, dependency errors | Typically `503` | Infra unable to finish verification |

Never grant permissions solely because a key ID exists. Across MAC, key, and freshness failures, clients may receive **the same generic public error code**, while detailed reasons stay in internal logs/metrics.

Dashboard `401`s should be filtered to the **HMAC security chain**; an app also supporting Basic Auth/Bearer can produce `401`s for unrelated reasons. If inconsistent error handlers cause HTTP statuses and outcome metrics to diverge, investigate rather than adding both as two separate errors.

## 10. Connecting Metrics to Logs and Distributed Tracing

A metric spiking on `MAC_MISMATCH` becomes far more actionable with request correlation:

```text
Monitoring alert:
    service=order-api
    environment=prod
    reason=mac_mismatch
    window=5m

Security audit event:
    event=hmac.auth.failure
    request_id=req-751a
    trace_id=4bf92f3577b34da6a3ce929d0e0e4736
    route=integrations.orders.create
    client_ref=unknown
    reason=MAC_MISMATCH
    status=401
```

In metrics, **never** include `request_id`/`trace_id` as labels. In audit logs, use both IDs to pinpoint a request; only populate `client_ref` after the verifier establishes a trusted principal. If the signature fails, log `client_ref=unknown`, avoiding inferring identity from Internet-supplied `X-Key-Id` or `X-Client-Id`.

Never write shared secrets, raw signatures, canonical requests containing sensitive bodies, raw URIs/queries, or nonces into logs/trace spans. Reason codes come from finite enums; never use raw `Exception.getMessage()` as a reason label. Metrics and traces also need proper access controls, retention, and redaction.

For HMAC requests blocked at the gateway, the backend may lack any trace span. Maintain **gateway metrics** with separate ingress counts and denial classes, linked via trusted request IDs or sanitized tracing contexts.

## 11. HMAC Spikes Through Gateways/Proxies: Layer-by-Layer Diagnosis

A sudden `401` spike after a gateway deploy can stem from a **canonical mismatch**, not clients changing secrets:

```text
Client signs:
    POST /public-api/orders?source=partner

Gateway rewrites:
    POST /integrations/orders?source=partner

Backend verifier builds canonical request from internal path:
    MAC_MISMATCH -> 401
```

Also check:

- Gateway modifying `Host`, percent-encoding, query ordering, or signed headers.
- Headers stripped when `Connection` lists `X-Signature` or `X-Timestamp`, or across HTTP/1.1 → HTTP/2/3 translation.
- Bodies decompressed, JSON-reformatted, or byte-altered before the verifier hashes them.
- Request smuggling/framing inconsistencies between proxy and backend needing edge enforcement.
- Whether the gateway verifies HMAC pre-rewrite or the backend verifies post-rewrite, and who manages nonces.

Do not "fix" error rates by dropping method, URI, or body from signatures or expanding timestamp windows indefinitely. Fix the canonicalization contract, trust boundary, or gateway config, then test both happy paths and tampering cases.

## 12. Analyzing Spikes from Nonces, Timestamps, and Key Rotation

### 12.1. Rising Nonce Replays

A retry system may resend **the exact same signed request** multiple times after timeouts. Each attempt hitting the server is a new HTTP request, even though `OncePerRequestFilter` runs once per dispatch. Shared nonce stores must use **atomic insert-if-absent** with an appropriate TTL.

On a `nonce_replay` spike:

1. Confirm the store is healthy, nonces are scoped per client/key, and TTL covers the time window.
2. Inspect SDK retries: when the contract requires it, retries must generate fresh timestamps/nonces and signatures; unconditional replays are unacceptable.
3. Cross-check successful requests against side effects to see if business logic ran multiple times.
4. Check whether multiple instances use isolated nonce stores or hit cache split-brain.

Never substitute `requestId` or `traceId` for nonces, as they are not designed for replay protection.

### 12.2. Rising Timestamp Invalid

Check NTP sync, epoch/ISO-8601 formatting, seconds vs. milliseconds units, timezones, gateway delays, and client clock skew. Only adjust allowed skew under justified security policy: overly large windows expand replay exposure.

### 12.3. Rising Key Unusable After Rotation

Check active key IDs/versions, overlap windows, revocation timestamps, and cache invalidation. If an old key was revoked, the server must keep rejecting requests even if `401`s climb. Reckless rollbacks can re-open revoked credentials; follow key-management procedures and risk reviews before any change.

Keys v1/v2 may map to the same authenticated client, yet **never assume a bad-MAC request claiming v1 belongs to that client**. Use restricted key references in audit logs if investigations require them, never as uncontrolled metric labels.

## 13. Runbook When an Alert Fires

A good alert leads directly to concrete steps:

| Step | Action | Questions to Answer |
| --- | --- | --- |
| 1. Confirm | Open dashboard and compare against baseline traffic | Are metrics fully scraped? When did the divergence start? |
| 2. Group | Compare failure, success, error, `403`, `429` | Is the spike truly authentication or another layer? |
| 3. Check reasons | Inspect share of `mac_mismatch`, `nonce_replay`, `timestamp_invalid`, `key_unusable` | Which failure mode dominates? |
| 4. Isolate | Split by service, route, environment, and deploy window | One endpoint/gateway or system-wide? |
| 5. Check dependencies | Key registry, nonce store, latencies, connection errors | Is infra failure preventing verification? |
| 6. Correlate changes | SDK releases, key rotations, gateway rewrites, security rules | What changed right before the spike? |
| 7. Review controlled audits | Request ID/trace ID, reason codes, verified client refs | Signs of replay/abuse or broken deployment? |
| 8. Remediate safely | Roll back broken config or fix client/proxy, rate-limit per policy | Can we recover without disabling auth or anti-replay? |
| 9. Verify | Watch ratios/latency and run valid/invalid signed test requests | Any false accepts or unintended side effects remaining? |
| 10. Postmortem | Incident timeline, root cause, alert tuning | Which tests, contracts, or runbooks need updates? |

**Not recommended:** disabling the HMAC filter, skipping nonce checks, accepting all signatures, or logging shared secrets to debug. Under high-volume attacks, shed load at the edge/rate limiter carefully to avoid cutting off legitimate clients.

### 13.1. Prioritize Severity by Impact, Not Percentage Alone

A 60% failure ratio on a low-traffic endpoint may not justify waking on-call at night. A nonce-store outage blocking **100% of valid requests** is critical even at low volume. Base severity on SLOs, affected clients, critical endpoints, error rates, and bypass or replay risks.

With **fail-closed** authentication infrastructure, outages may surface as rising `503`s rather than `401`s. Therefore, alert separately on dependency errors and drops in successful authentications rather than watching client failures alone.

## 14. Minimum Triage Dashboard

An HMAC monitoring dashboard should include:

1. Attempts/s, successes/s, failures/s, and errors/s by service and route.
2. 5-minute and 1-hour failure ratios, paired with total attempts per window.
3. Reason breakdown: `mac_mismatch`, `missing_evidence`, `timestamp_invalid`, `nonce_replay`, `key_unusable`.
4. p50/p95/p99 verification latency and key store/nonce store latency.
5. Gateway inbound request rate, gateway denials, backend HMAC attempts, and `5xx`s.
6. `403`/authorization denied **separate** from `401`/authentication failures.
7. Deployment markers, key rotation/revocation schedules, and gateway contract changes.
8. Links to audit logs/traces scoped by service, route, and alert timeframe.

On ratio charts, display both **numerator and denominator** to avoid misreading traffic drops. When an endpoint has zero traffic, display "no data" or a clear state rather than defaulting to "0% failure" when scrape targets are down.

If traffic follows hourly/daily cycles, comparing `rate[5m]` to a naive 1-hour baseline can false-alarm at the start of batch syncs. Improve baselines with realistic traffic models and use controlled maintenance windows/silences for planned changes.

## 15. Testing Metrics and Alert Rules

A strong HMAC test suite verifies responses, side effects, and telemetry together:

| Test Case | HTTP/Logic | Counter Expected to Change |
| --- | --- | --- |
| Valid signature, fresh nonce, active key | Authenticated; passes to authorization | `attempts{outcome=success}` +1 |
| Wrong signature | `401`, does not reach business logic | `attempts{failure}` and `failures{mac_mismatch}` +1 |
| Missing signature | `401` | `failure` and `missing_evidence` |
| Expired timestamp | `401` | `failure` and `timestamp_invalid` |
| Two HTTP requests with same nonce | Second blocked | One `success` and one `nonce_replay` per scenario |
| Revoked key | `401` | `failure` and `key_unusable` |
| Valid HMAC lacking `ORDER_CREATE` | `403`, order not created | `attempts{success}` +1, `authorization_denied` +1 |
| Key registry/nonce store disconnected | `503` or appropriate server error | `attempts{error}` and dependency errors +1 |
| Double-registered filter or async dispatch | No unintended duplicate auth | One logical attempt increments counter once |
| Gateway blocks request before backend | Backend never sees request | Only gateway counter rises; backend count unchanged |
| Request with unbounded key ID/nonce | No data leaked | No `key_id`/`nonce` label series created |

Example Micrometer counter test with `SimpleMeterRegistry`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

@Test
void failedSignatureHasOneAttemptAndOneReason() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        HmacAuthMetrics metrics =
                new HmacAuthMetrics(registry, "test", "order-api");

        metrics.record(
                "integrations.orders.create",
                AuthOutcome.FAILURE,
                AuthFailureReason.MAC_MISMATCH);

        double attempts = registry.get("hmac.auth.attempts")
                .tag("environment", "test")
                .tag("service", "order-api")
                .tag("route", "integrations.orders.create")
                .tag("outcome", "failure")
                .counter().count();

        double failures = registry.get("hmac.auth.failures")
                .tag("reason", "mac_mismatch")
                .counter().count();

        assertThat(attempts).isEqualTo(1.0);
        assertThat(failures).isEqualTo(1.0);
    }
}
```

This test relies on `KnownHmacRoutes` accepting this route key. For application integration tests, use `MockMvc` (Spring MVC) or `WebTestClient` (WebFlux) so real requests traverse filters, providers, and policies; never mock the HMAC verifier to always succeed when testing failure semantics.

### 15.1. Testing Prometheus Rules and Thresholds

Test alert expressions against synthetic datasets for scenarios: steady traffic, valid traffic growth, failure spikes, single failing request, missing scrape target, counter resets, and scaling up a new instance.

You can use **Prometheus rule unit testing** (e.g., `promtool test rules` in CI) to verify rules transition to firing when data meets thresholds and stay silent when volume is too low.

Do not rely on aggregate `401` counts from unrelated security chains. In integration tests, assert that counters originate from the **HMAC authentication decision** and all metric labels belong to the allowlist.

## 16. Practice Lab: Designing Alerts for a Multi-Client System

Suppose an API exposes:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.
- `reporting-client` belonging to `tenant-a` (read permission); `fulfillment-client` belonging to `tenant-b` (read and create permissions).
- Each client has rotating key versions, with timestamp/nonce signed alongside method, URI, and body digest.

Perform the following:

1. Define a **single measurement point** for each authentication attempt on protected endpoints, with three outcomes: `success/failure/error`.
2. Add bounded reason counters for `mac_mismatch`, `nonce_replay`, `timestamp_invalid`, `key_unusable`, and `missing_evidence`.
3. Build dashboard rates, failure ratios, denominators, and route breakdowns without using client ID, key ID, nonce, or signature as metric labels.
4. Set traffic-spike and failure-ratio alerts with windows, minimum attempts, `for` clauses, and thresholds derived from real baselines.
5. Write tests sending validly signed requests, post-signing tampered bodies, replayed nonces, revoked keys, and authz denials to verify exact counters and statuses.
6. Simulate a misconfigured key rotation, observe `key_unusable` alerts fire, and propose remediation without arbitrarily re-enabling revoked keys.
7. Simulate a gateway path rewrite breaking signatures; use request ID, trace ID, and contract version to isolate the fault without logging secrets or sensitive canonical bodies.
8. Draft a one-page runbook: severity, dashboard link, owner, initial checks, safe rollback, and incident closure criteria.

### Self-Check Questions

**1. Does an "authentication spike" always mean an attack?** No. It can be legitimate traffic, a buggy SDK deploy, gateway rewrite mismatch, retry-driven replays, key rotation, or an infrastructure outage.

**2. Why combine failure ratio with minimum attempts?** A handful of failing requests can produce a nearly 100% ratio despite minimal impact; minimum volume and `for` cut noise.

**3. Should `nonce` or `client_id` be added as Prometheus labels to pinpoint failing callers?** No; they can explode cardinality or leak info. Use controlled audit logs for investigation.

**4. Should a valid HMAC lacking `ORDER_CREATE` increment `hmac_auth_failures_total`?** No. Authentication succeeded and authorization denied; record a separate `authz denied` metric.

**5. If the nonce store goes down, should we return `401` or let requests pass?** Never let them pass. That is an infrastructure error—typically return an appropriate server error and record `outcome=error`; the verifier must fail closed.

**6. If a gateway blocks a request before the backend, will backend metrics see it?** Not necessarily. End-to-end monitoring requires metrics at both gateway and backend with clear semantics.

**7. During key rotation, do multiple key IDs mean different client IDs?** No. Two keys can map to the same authenticated client; key version and client identity are separate concepts.

**8. Why do logs have `request_id` while metric labels do not?** Request IDs trace individual events, yet have high cardinality; metrics require finite labels for aggregation and alerting.

## 17. Takeaways

**Authentication spike alerts must measure the right thing spiking:** total attempts, absolute failure rate, failure ratio, replays, key lifecycle, or infrastructure dependency errors. Design counters at a single measurement point with finite labels, distinguish `401` from `403` and `503`, and set thresholds from real baselines and sample sizes.

Alerts are only valuable when paired with dashboards, audit correlation, and runbooks for remediation. In HMAC systems, never trade security to lower alert noise: **never drop MAC verification, timestamp/nonce checks, key revocation, or authorization**. Use telemetry to locate faults across clients, gateways, verifiers, or data stores, then fix the right trust boundary and re-test both valid and forged requests.
