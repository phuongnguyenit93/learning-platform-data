# Monitoring Introspection

> **Chapter:** Operations  
> **Lesson:** Monitoring introspection  
> **Scope:** OAuth 2.0 opaque access token, RFC 7662 Token Introspection, Authorization Server (AS), Resource Server (RS), Spring Security, Micrometer, Spring Boot Actuator, OpenTelemetry, alerting, and incident response.  
> **Objective:** Design observability so the operations team can answer: is the RS calling the right AS, is the AS responding accurately and promptly, is an inactive token distinguished from a dependency failure, is caching hiding revocation, and are rejected requests genuinely blocked from accessing data?

## 1. Why must remote introspection be monitored?

With an opaque access token, the Resource Server usually does not determine token state by decoding its content. The RS sends the token to the AS via the introspection endpoint, receives metadata such as `active`, `scope`, `aud`, `exp`, and then applies the authorization policy.

```mermaid
flowchart LR
    C[Client] --> G[Gateway]
    G --> R[Resource Server]
    R --> I[Bearer filter / Introspector]
    I --> A[Authorization Server]
    A --> T[Token state / policy]
    T --> A
    A --> I
    I --> R
    R --> P[Audience / scope / tenant / ACL]
    P --> D[Business data]
    D --> R
    R --> C
```

When users report "slow API" or "all requests return 401", the operations team must distinguish:

- RS does not receive the request or routes incorrectly.
- RS cannot extract the Bearer token.
- RS does not call introspection due to a cache hit.
- RS calls the wrong AS/caller credential.
- AS returns `active:false` for the token.
- AS returns 429/5xx/timeout.
- AS response has an invalid schema or cannot be parsed.
- Audience/scope/tenant policy denies after the token is active.
- DB/ACL is slow or denies domain access.
- Gateway alters the status/header after RS returns the result.

**No single "auth failures" metric is sufficient to diagnose all of these cases.**

## 2. Observability consists of metrics, logs, traces, and events

| Signal | Answers the question | Example |
| --- | --- | --- |
| Metrics | How many, fast/slow, what trend? | AS p99, inactive ratio, cache hit rate |
| Logs | Why did a specific event happen? | Caller registration B received HTTP 401 from AS |
| Traces | Which layers did a request traverse and where was time spent? | Gateway → RS → introspection → DB |
| Events | When did operational/security state change? | AS credential rotated, tenant disabled, breaker opened |

The four signals complement each other. Metrics detect widespread anomalies; logs explain a specific event via correlation ID; traces pinpoint the dependency/span causing latency; events provide context on deployments, secret rotations, failovers, or revoke events.

Do not use metric labels as a log database, and do not record the full token introspection response into traces to "make debugging easier".

## 3. Distinguishing token outcomes from service health

RFC 7662 allows the AS to return HTTP 200 with `active:false` when a token is not usable for the caller. This is **a valid introspection response**, not an AS outage.

| Observation | Internal classification | Is the token invalid? | Counts as an AS availability error? |
| --- | --- | --- | --- |
| HTTP 200 `active:true` | `TOKEN_ACTIVE` | No | No |
| HTTP 200 `active:false` | `TOKEN_INACTIVE` | Yes, for that caller/context | No |
| HTTP 401 from AS | `AS_CALLER_AUTH_FAILURE` | Not proven | Yes, per dependency contract |
| HTTP 403 from AS | `AS_CALLER_POLICY_FAILURE` | Not proven | Yes/contract failure |
| HTTP 429 | `AS_RATE_LIMITED` | Not proven | Yes, capacity/rate signal |
| HTTP 5xx | `AS_SERVER_FAILURE` | Not proven | Yes |
| Timeout/connection reset | `AS_NETWORK_FAILURE` | Not proven | Yes |
| TLS trust/hostname failure | `AS_TRUST_FAILURE` | Not proven | Yes |
| Malformed response | `AS_PROTOCOL_FAILURE` | Not proven | Yes |
| Audience/scope policy deny at RS | `RS_AUTHZ_DENY` | Token may be active | Not an AS outage |

This is an example taxonomy; the team must align on the actual exception mapping in their Spring Security version/app. **Do not catch every exception and log "invalid token"**: it hides AS outages and can trigger a client refresh storm.

## 4. Defining the right SLIs for introspection

A useful set of SLIs:

1. **Introspection request rate:** number of actual HTTP calls the RS sends to the AS, including retries.
2. **Introspection latency:** time from when the client HTTP call starts until the response is received/parsed.
3. **Introspection availability:** ratio of attempts that receive a valid response per the dependency contract.
4. **Token inactive ratio:** ratio of HTTP 200 `active:false` responses.
5. **AS protocol failure ratio:** responses that are malformed/missing required fields/invalid type per the strictness policy.
6. **Cache hit ratio:** L1/L2 hits over eligible lookups.
7. **Cache age/freshness:** age of a positive entry when used.
8. **Revocation visibility lag:** time from revoke event/AS state change until RS denial per policy.
9. **Authentication outcome:** accepted/inactive/dependency error.
10. **Authorization outcome:** scope/tenant/owner/ACL deny after authentication.
11. **Pool saturation:** active connections, pending acquire, acquire timeout.
12. **Retry amplification:** number of HTTP attempts per logical cache miss.

Do not lump `TOKEN_INACTIVE` into `AS_UNAVAILABLE` in the availability SLI. The AS returning `active:false` successfully means the dependency is responding; a rejected user token is a different security outcome.

## 5. Example SLO for the introspection dependency

An illustrative SLO:

> Over a 30-day window, at least 99.95% of logical introspection lookups **that need to call the AS** complete with a valid response within 150ms; exclude `active:false` from availability errors while counting AS 429/5xx/timeout/protocol failures; do not accept a positive cache entry past `exp`; revocation visibility does not exceed 5 seconds per policy; zero unauthorized successes.

Distinguish between the dependency SLO, RS authentication SLO, API SLO, and security invariants. The numbers above are examples only; choose them based on risk, AS contract, topology, token TTL, revocation requirements, and customer commitments.

**Do not define availability solely by API HTTP 2xx**: a valid API 401 may be a success in authentication behavior even though it is not a business success.

## 6. Logical lookup differs from HTTP attempt

A request may result in an L1 hit, L2 hit, cache miss calling the AS, retry after a transient failure, or waiting on a single-flight call. Therefore, the counters must be defined separately:

```text
logical_introspection_lookups_total
  = authentication lookups reaching introspector

introspection_cache_accesses_total
  = cache operations by layer and result

introspection_http_attempts_total
  = actual outbound HTTP requests to AS, including retries

introspection_http_responses_total
  = actual AS HTTP responses by status class

authentication_results_total
  = final RS authentication result

authorization_decisions_total
  = post-authn scope/tenant/ACL decisions
```

If you count logical lookups instead of HTTP attempts, a retry storm can be hidden. If you count cache hits as AS requests, the dashboard misestimates AS load.

## 7. Measuring latency at the right boundaries

```text
RS request duration
  ├─ Bearer token resolution
  ├─ introspector duration
  │    ├─ cache lookup
  │    └─ AS HTTP client duration
  │         ├─ connection pool wait
  │         ├─ DNS/connect/TLS
  │         ├─ request write
  │         ├─ AS queue + token lookup
  │         └─ response read/parse
  ├─ scope/audience/tenant authorization
  ├─ business DB/service
  └─ response serialization
```

A timer placed around `OpaqueTokenIntrospector.introspect` can measure the entire introspector including cache + delegate. An HTTP client timer inside the delegate measures the outbound call. The two metrics can differ; that is intentional.

Do not label a timer that includes Redis L2 and local cache lookups as "AS latency".

## 8. Do not infer total p99 by summing per-layer p99s

For example, AS client p99=120ms, DB p99=80ms, and gateway p99=30ms **do not prove** API p99=230ms. The percentile of a sum depends on the distributions and correlation between layers. Use end-to-end traces/histograms on the same traffic to measure actual API p95/p99.

When AS p99 rises but API p99 does not, cache hit rate may be high. When API p99 rises while AS p99 is stable, check DB, Redis, thread/pool queues, CPU/GC, or gateway.

## 9. Minimum metric set and definitions

The names below are **custom application metrics**, not names that Spring Boot exports by default:

| Metric | Type | Meaning |
| --- | --- | --- |
| `oauth_introspection_lookups_total` | Counter | Logical lookups |
| `oauth_introspection_http_attempts_total` | Counter | Outbound HTTP attempts, including retries |
| `oauth_introspection_http_responses_total` | Counter | AS responses by status/outcome |
| `oauth_introspection_duration_seconds` | Histogram/Timer | Introspector end-to-end duration |
| `oauth_introspection_http_duration_seconds` | Histogram/Timer | AS HTTP client duration |
| `oauth_introspection_inflight` | Gauge | Calls currently in-flight |
| `oauth_introspection_pool_pending` | Gauge | Requests waiting for a connection |
| `oauth_token_cache_accesses_total` | Counter | L1/L2 hit/miss/expired |
| `oauth_token_cache_entry_age_seconds` | Histogram | Entry age when used |
| `oauth_authentication_results_total` | Counter | Accepted/inactive/dependency error |
| `oauth_authorization_denials_total` | Counter | Scope/tenant/ACL denials |
| `oauth_introspection_retries_total` | Counter | Retry attempts |
| `oauth_revocation_visibility_seconds` | Histogram | Revoke-to-deny lag if measurable |

Metrics must have help/description, unit, owner, label schema, and reset/aggregation behavior. Avoid creating multiple similar metrics with different definitions.

## 10. Label cardinality: do not turn Prometheus into an identity store

Do not use raw bearer tokens, token fingerprints, `sub`, username, email, client session ID, order ID, invoice ID, request ID, trace ID, full URLs containing resource IDs, or AS response bodies as metric labels.

Bounded labels that can be used:

```text
environment = prod|staging|dev
issuer_group = primary|regional-a|regional-b
resource_server = orders|billing|profile
as_outcome = active|inactive|caller_401|rate_limited|server_error|timeout|protocol_error
cache_layer = l1|l2|none
cache_result = hit|miss|expired|stale_rejected
http_method = GET|POST|PUT|DELETE|OTHER
route = /api/orders/{id}
```

`tenant_tier`/`region_group` should only be used if values are bounded, whitelisted, and serve a clear operational purpose. Investigate specific tenants via access-controlled logs/traces/audit with retention/RBAC; do not push IDs into every time series.

## 11. Micrometer Timer wrapper around introspector

Example wrapper measuring `introspect` duration:

```java
final class TimedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    TimedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            outcome = "accepted";
            return principal;
        } catch (BadOpaqueTokenException inactive) {
            outcome = "inactive";
            throw inactive;
        } finally {
            sample.stop(Timer.builder("oauth.introspection.duration")
                .description("Duration of opaque token introspection")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

Imports for Spring Security/Micrometer appropriate to the version are required. This is a **custom Timer**, not a guaranteed built-in metric.

Limitations:
- `BadOpaqueTokenException` must match the exception taxonomy/version.
- If a network error is also wrapped in the same exception, the `inactive` tag will be wrong; classify the error source more clearly.
- A wrapper outside the cache measures hit+miss; a wrapper inside the delegate measures the other part.
- Do not tag token, `sub`, email, or tenant ID.
- Do not swallow exceptions or create a dummy principal so the timer avoids recording errors.

## 12. Separating HTTP client metrics from introspector metrics

Spring Boot provides HTTP client observations depending on client implementation and auto-configuration/version. OpenTelemetry stable conventions include `http.client.request.duration`, in seconds; the inbound counterpart is `http.server.request.duration`. The Micrometer registry may export different names through an exporter.

Check actual series:

- Normalized HTTP method/route, no token query.
- Status code or low-cardinality outcome.
- Client/server address at service name/group level.
- Duration histogram.
- Retry count/attempt.
- Connection pool wait/active/pending if provided by the client.

**Do not assume Spring automatically instruments every custom HTTP client/connection pool**. If the library lacks instrumentation, add custom observations/metrics.

## 13. Minimum operational dashboard

A dashboard should organize panels into:

1. **Traffic:** API received/completed/useful RPS, logical introspection lookups, outbound AS attempts/s.
2. **Latency:** introspector p50/p95/p99, AS HTTP p50/p95/p99, API p95/p99.
3. **Outcome:** active, inactive, AS 401, 403, 429, 5xx, timeout, malformed.
4. **Cache:** L1/L2 hit/miss, entry age, expired/stale reject, eviction, occupancy.
5. **Capacity:** AS in-flight, RS outbound pool active/pending, pool timeouts, AS CPU/DB saturation if shared.
6. **Resilience:** retries, circuit state, bulkhead rejects, queue depth.
7. **Security:** audience/issuer/scope/tenant/ACL denies, revoke-to-deny lag, unauthorized success indicator (must remain zero).
8. **Change context:** deployments, AS credential rotations, config/policy version, failovers.

The dashboard must help the operator move from **symptom → dependency → request sample/log/trace**.

## 14. PromQL: measuring AS error ratio without counting inactive as outage

Suppose custom counter `oauth_introspection_http_responses_total` has labels `outcome`, `issuer_group`. Illustrative dependency error ratio:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome=~"caller_401|caller_403|rate_limited|server_error|timeout|protocol_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Separate inactive ratio:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome="inactive"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Do not include `inactive` in the dependency error numerator. Metric/label names are an **example schema**; align with actual instrumentation and avoid division by zero.

## 15. PromQL: p99 introspection duration

If the metric is custom histogram `oauth_introspection_http_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, issuer_group) (
    rate(oauth_introspection_http_duration_seconds_bucket[5m])
  )
)
```

And end-to-end RS p99:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

The second name is only **an exporter mapping example**. Spring Boot/Micrometer may export `http.server.requests` or another name; OTel stable metric convention uses `http.server.request.duration`. Check the real registry before using the query.

Histograms need buckets close enough to the latency SLO (for example 50ms, 100ms, 150ms, 250ms, 500ms, 1s) without causing unbounded cardinality/series growth.

## 16. PromQL: cache hit ratio

Suppose counter `oauth_token_cache_accesses_total` has labels `layer` and `result`:

```promql
sum(rate(oauth_token_cache_accesses_total{result="hit"}[5m]))
/
clamp_min(
  sum(rate(oauth_token_cache_accesses_total{
    result=~"hit|miss"
  }[5m])),
  1
)
```

Separate L1 and L2. If an L2 hit is counted after an L1 miss, the denominator may be **cache lookups per layer** rather than logical token lookups; document clearly to avoid mis-summing.

An abnormal spike in hit ratio may indicate a wrong cache key, cross-caller projection reuse, or double-counted metrics instrumentation. Compare hit ratio with AS request count and test correctness.

## 17. PromQL: retries and in-flight

Retries per logical lookup:

```promql
sum(rate(oauth_introspection_retries_total[5m]))
/
clamp_min(sum(rate(oauth_introspection_lookups_total[5m])), 1)
```

In-flight gauge:

```promql
max(oauth_introspection_inflight)
```

Pending pool gauge:

```promql
max(oauth_introspection_pool_pending)
```

A high in-flight value is not automatically an incident; compare against capacity, p99, AS concurrency, and queue wait. A rapidly rising retry ratio alongside rising AS error rate signals retry amplification. Gauges must be updated/cleaned up properly across the lifecycle so counts do not get stuck when requests are canceled.

## 18. Alerting on symptoms and impact

Do not alert just because AS 503 appears once. Alerts should consider:

- Error ratio and absolute volume.
- Duration and persistence.
- Impact on API SLO/useful RPS.
- Whether cache freshness is still safe.
- Number of affected RS pods/tenants/regions.
- Whether it can self-recover or requires on-call action.

Example alert policy:

| Alert | Illustrative condition | Severity |
| --- | --- | --- |
| AS introspection error ratio high | >2% over 5 minutes with sufficient samples | Warning |
| AS caller auth failure | Any significant spike by caller group | Critical config/security |
| AS p99 high | >150ms over 10 minutes | Warning |
| Pool acquire timeout | Rising continuously with high pool pending | Critical if impacting API |
| Retry amplification | Attempts/lookup >1.2 over 5 minutes | Warning |
| Cache stale rejection spike | Abnormal increase | Warning/security investigation |
| Revocation visibility SLO breach | p99 exceeds approved budget | Critical |
| Unauthorized success | >0 confirmed | Critical security incident |
| AS inactive ratio changed | Large deviation from baseline | Investigate traffic/token issuer |

Thresholds must follow the SLO, baseline, and error budget. A tenant-specific burst may be normal usage or an attack; bounded tenant tier context and access-controlled logs are needed.

## 19. Multi-window burn-rate alerts for SLO

If the SLO is 99.95%, the error budget ratio is 0.0005. Burn rate:

\[
\text{burn rate} =
\frac{\text{observed error ratio}}{\text{allowed error ratio}}
\]

For example, error ratio 0.5% = 0.005:

\[
0{,}005/0{,}0005=10
\]

That means consuming budget 10 times faster than the allowed rate. Short and long windows can be combined to avoid noise, e.g., 5m/1h for paging and 30m/6h for ticketing, though the actual policy depends on the SLO.

**Do not treat `active:false` as an availability error** if the AS responds per protocol. For the user-facing API SLO, client-visible request failures may be measured separately, but the definition must be stated clearly.

## 20. Structured logs for a failed introspection

A redacted internal event might look like:

```json
{
  "event": "oauth_introspection_failed",
  "timestamp": "2026-12-05T10:15:30.120Z",
  "service": "orders-resource-server",
  "environment": "production",
  "issuer_group": "regional-a",
  "resource_server": "orders",
  "caller_registration": "orders-rs-prod",
  "outcome": "as_timeout",
  "upstream_status": null,
  "attempt": 1,
  "duration_ms": 180,
  "cache_layer": "miss",
  "trace_id": "access-controlled-correlation-id",
  "deployment_version": "2026.12.05.2"
}
```

No `Authorization`, raw token, token hash, Basic secret, `sub`, email, or full AS response. `trace_id`/correlation ID must not be used as a metric label.

Logs must tell the operator **service/caller/issuer group, outcome, latency, attempt, and version** to determine scope; if a specific token must be investigated, use a separate audit flow with access controls.

## 21. Do not log arbitrary exception messages

Dangerous examples:

```java
log.error("Introspection failed for token {}", token);
log.error("AS error: {}", exception.getMessage());
```

`exception.getMessage()` may contain URIs, bodies, user input, or data injected by the HTTP library. Better:

```java
log.warn("OAuth introspection failed: outcome={}, caller={}, traceId={}",
    outcome, callerRegistration, traceId);
```

Log only the exception class/category and sanitized diagnostic code after checking its contents. Stack traces may be kept in restricted telemetry per policy, but require redaction and retention. **Do not turn logs into credential storage**.

## 22. Traces: a span for the introspection HTTP call

Span structure:

```text
HTTP GET /api/orders/{id}             SERVER
  oauth.bearer.resolve                INTERNAL
  oauth.introspection                 INTERNAL
    cache.lookup                      INTERNAL
    HTTP POST /oauth/introspect       CLIENT
  authz.scope                         INTERNAL
  authz.tenant_owner_acl              INTERNAL
  SELECT orders                       CLIENT/DB
```

Attach bounded attributes:

- `oauth.issuer_group` (custom, whitelisted).
- `oauth.resource_server`.
- `oauth.introspection.outcome`.
- `oauth.cache.layer`.
- `http.response.status_code` for the HTTP client span.
- `server.address`/`http.route` per semantic conventions.

Do not attach raw tokens, `sub`, PII, request bodies, or Basic headers. Do not put tokens in URLs/queries where tracing collects them automatically.

## 23. Trace sampling must retain rare errors and tail latency

Head-based sampling at 1% drops most normal traces and can also drop rare errors. Tail sampling can retain slow/error traces at the collector, but increases memory/collector requirements.

A policy might:

- Sample a small percentage of successful requests.
- Keep AS timeout/5xx/429 traces.
- Keep requests exceeding a latency threshold.
- Keep some 401/403 traces per security investigation policy, while avoiding floods from random invalid tokens.
- Keep deployment/credential-rotation trace context.
- Redact before export.
- Bound collector queue/storage.
- Benchmark overhead at the chosen sampling level.

Metrics remain the aggregate signal; **do not rely solely on sampled traces** to calculate exact AS QPS or availability SLIs.

## 24. Health checks should not continuously introspect dummy tokens

A liveness/readiness probe running every second and calling AS introspection can:

- Generate extra AS QPS unrelated to users.
- Cause an AS outage to restart all RS pods continuously.
- Amplify outages and create a thundering herd.
- Make health status reflect the dependency in a misleading way.

Separate them:

- **Liveness:** is the process/JVM still alive and are event-loop/thread health OK?
- **Readiness:** can the RS safely receive traffic per deployment policy?
- **Dependency health:** AS/Redis/DB reachability and latency, measured separately.
- **Synthetic authentication probe:** a separate job with a managed test token/test caller/test AS, running at low cadence with independent alerting.

If readiness must depend on the AS, design it so an AS outage does not cause all pods to restart continuously. Liveness in particular must **not** fail merely because the AS is unresponsive.

## 25. What can synthetic monitoring verify?

A synthetic test can send a synthetic token issued in the monitoring environment to a protected health-like route or test-only endpoint and verify:

1. RS receives the Bearer header.
2. The right AS is called with the right caller registration.
3. The AS returns `active:true` for the synthetic token.
4. RS validates audience/scope properly.
5. The route returns the expected result with no sensitive data.
6. Latency stays within threshold.
7. When the AS stub returns `active:false`, the request is denied.
8. When the AS is unavailable, the RS fails closed per contract.

**Do not use production user tokens** in synthetic monitors. Restrict token permissions, use short TTLs, rotation, vault storage, log redaction, and a resource with no side effects.

Synthetic monitoring supplements rather than replaces real metrics; a 1/min cadence does not reflect a 5,000 RPS burst.

## 26. Monitoring cache freshness and revocation visibility

Minimum cache dashboard:

- L1/L2 hits/misses by issuer/RS group.
- Positive entry age distribution when used.
- Remaining lifetime to `notAfter`.
- Entries rejected due to stale/expired.
- Cache invalidation events received/processed/lag.
- Cache eviction, capacity, Redis errors.
- Inflight introspection responses delayed after revoke.
- AS fresh check rate after cache expiry.

To measure revoke-to-deny:

```text
t0 = authoritative revoke timestamp/event
t1 = first RS denial caused by new state
visibility lag = t1 - t0
```

Synchronize clocks and distinguish **first observed denial** from a guarantee that all pods have denied. Across multiple RSs/regions, measure propagation to each deployment group. Do not log raw tokens to correlate; use a controlled test token ID in test environments or opaque event correlation with access controls.

## 27. Distinguishing revocation lag from token expiration

`exp` is the token expiration time per the AS response. Revocation can happen **before `exp`**. The two signals differ:

| Condition | How observed |
| --- | --- |
| Token expired naturally | AS returns inactive/expired or RS rejects per trusted expiry semantics |
| Token revoked | Revoke event/AS state changes, RS denies before exp per SLO |
| Cache stale | RS uses a positive entry verified before revoke within allowed TTL |
| AS outage | No fresh verification result; fail closed on cache miss/expired |
| Clock skew | RS and AS interpret current time differently, affecting expiry/freshness |

Do not assume every `active:false` is a revocation; the AS may return inactive for unknown, expired, revoked, or caller-specific policy reasons. The public API does not need to disclose the detailed reason.

## 28. Alerting on abnormal cache hit ratio increases

Higher cache hits are usually good, but a sudden spike can be caused by:

- Traffic shifting to a few hot tokens.
- Increased TTL/config.
- Cache key missing issuer/RS caller/tenant context.
- Double-counted metrics.
- A pod reading the wrong Redis namespace.
- An AS outage causing code to reuse stale entries beyond policy.

Investigate in parallel:

1. Did AS HTTP attempts/s drop correspondingly?
2. Did cache entry age increase?
3. Are `notAfter`/`exp` still respected?
4. Did revocation visibility exceed the SLO?
5. Is there a token audience/tenant mismatch or cross-caller projection reuse?
6. Are L1/L2 versions/config hashes consistent?
7. Do unauthorized success/security-negative tests report anything?

**Do not automatically increase TTL when hit ratio is low**, and do not treat a high hit ratio as proof of correctness.

## 29. Alerting on AS caller credential failure

AS HTTP 401/403 usually suggests:

- Wrong or rotated client ID/secret.
- New secret not yet mounted on all RS pods.
- Wrong tenant registration using different caller credentials.
- AS client registration disabled/permission changed.
- RS calling the wrong AS endpoint.
- Basic auth header stripped/rewritten by a proxy.
- Secret manager outage or version mismatch.

Quick runbook:

- Check caller registration/issuer group (without displaying the secret).
- Check deploy/rotation events and pod versions.
- Verify endpoint and TLS peer.
- Use a limited-privilege test credential check.
- Do not retry infinitely with the same secret.
- Do not map to user `invalid_token` and force all clients to refresh.
- Fail closed; if API policy defines 503, return the proper dependency error.
- Rollback/rotate through the secret manager per procedure.

## 30. Alerting on AS 429/5xx and retry amplification

An AS 429 spike may be caused by increased RS QPS, cold cache, burst traffic, a single tenant flood, or reduced AS quota. AS 5xx/timeout may be caused by overload, token store, network, or deployment.

Monitor:

- AS calls/s by caller registration.
- Logical lookups/s and attempts/lookup.
- AS status distribution.
- p95/p99 AS duration.
- Pool active/pending/timeouts.
- Cache hit/miss/cold-start.
- Retry budget consumed.
- AS CPU/DB/queue if accessible.
- Per-tenant-tier traffic fairness.
- Client-visible 503/504 and SDK refresh/retry behavior.

If the retry ratio rises while AS error ratio rises, **reducing retry fan-out and bounding concurrency** is usually more important than increasing retry count. Do not disable TLS or fail open to reduce alerts.

## 31. Alerting when revocation visibility exceeds SLO

If the revoke-to-deny budget is 5 seconds, the alert must measure the actual distribution/measurement, not just inspect the cache TTL config.

Signals:
- p99 revocation visibility exceeds the approved budget.
- Event consumer lag increases or invalidation errors occur.
- An RS pod does not receive the revoke event on time.
- Positive cache age exceeds hard policy.
- AS returns inactive yet RS still returns protected 2xx.
- A cache entry is written after the revocation fence.
- Clock skew exceeds the allowed margin.

Unauthorized success is a critical security incident. For low-volume systems, synthetic revoke tests help confirm propagation; do not assume "no alerts" means revocation is working.

## 32. Security monitoring: separate audience/scope/tenant denials

After the AS returns active, the RS may still deny due to audience not matching the API, missing scope, tenant mismatch, revoked membership, owner/ACL deny, inappropriate principal kind, or invalid sender proof.

Illustrative metric taxonomy:

```text
authorization_denials_total{
  reason="wrong_audience|insufficient_scope|tenant_mismatch|owner_denied|principal_kind|sender_proof"
}
```

Do not put resource IDs/subjects into labels. Restricted logs may contain minimal context if policy allows. Alert when patterns deviate from baseline, e.g., a caller group spikes in wrong-audience or tenant mismatch denials.

Do not treat every 403 as an AS failure, and do not reduce alerts by removing authorization checks.

## 33. Unauthorized success must have a real detector

A counter named oauth_unauthorized_success_total is only useful if backed by a reliable oracle. It can be detected via:

- A security canary request expected to deny that receives 2xx.
- Audit policy events detecting a cross-tenant/owner violation.
- Data-access instrumentation seeing a row from a tenant different from the authorization context.
- Gateway/backend identity mismatch.
- Cache projection mismatch.
- Incident response confirmation.

Do not create a metric and leave it always zero without a detector. Define the invariant, event source, alert route, and validation test.

## 34. Spring Boot Actuator and endpoint exposure

Example exposing health/info/prometheus on the internal network:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
```

Exact configuration depends on Spring Boot version and security chain. Actuator endpoints require separate network boundaries and authentication/authorization. Do not expose dependency topology, internal AS URLs, issuer lists, caller registrations, secret versions, or cache contents.

Do not create a health indicator that continuously introspects dummy tokens; dependency checks need their own cadence/budget.

## 35. Health checks should not amplify AS outages

Distinguish:
- Liveness: is the process/JVM still running, event-loop/thread health.
- Readiness: can the pod receive traffic per rollout policy.
- Dependency health: AS/Redis/DB reachability and latency, measured separately.
- Synthetic authentication probe: a low-cadence job using a test token/test caller.

If liveness calls the AS every second, an AS outage can cause all RS pods to restart, creating a thundering herd. If readiness depends on the AS, understand that orchestration will remove pods from service when the AS is down. Liveness should not fail merely due to an AS timeout.

Synthetic monitors must not use production user tokens. Use a least-privilege synthetic token, short TTL, rotation, and redaction.

## 36. Event logs for config/secret/policy changes

Events should correlate with metrics:

```text
resource_server.started
resource_server.deployed
introspection_registration.changed
introspection_secret.rotated
introspection_endpoint.changed
cache_policy.changed
cache_namespace.changed
issuer_trust.changed
audience_policy.changed
tenant_registration.disabled
circuit_breaker.opened
circuit_breaker.closed
revocation_consumer.lagged
```

Log alias/version/actor/change ticket per access policy, without recording secret values. When AS caller 401s start right after a rotation, the event timeline helps pinpoint the cause quickly.

## 37. Monitoring clock skew and expiry

An introspection response may contain exp as NumericDate. Cache/RS need sufficiently accurate clocks:

- NTP/chrony synchronization across RS, AS, Redis, and event consumers.
- Clock offset metrics/alerts.
- Safety margin in expiry.
- Do not cache past exp.
- Test near-expiry tokens and timezone assumptions.
- Measure clock jump/VM suspend behavior.
- Log timestamps in UTC; do not compare local formatted strings.

A slow RS clock can keep a cache entry active too long; a fast clock can cause false rejections. Use epoch seconds and a consistent clock policy.

## 38. Protocol/schema failures need a separate metric

An AS HTTP 200 can still violate protocol/schema:

```json
{"scope":"orders:read"}
```

Missing active must not default to true. Other cases:
- Malformed/truncated JSON.
- Wrong type for active.
- Wrong type for scope/aud per contract.
- exp in milliseconds misinterpreted as seconds.
- Wrong Content-Type or oversized body.
- Unusual encoding.
- Duplicate/ambiguous JSON fields depending on parser behavior.

Strictness must align with RFC 7662 and the Spring Security version. If strict JSON schema validation is needed, check at the appropriate custom response layer. Separate the AS_PROTOCOL_FAILURE metric from TOKEN_INACTIVE.

## 39. Monitoring cache age and stale rejections

Useful metrics:

```text
oauth_token_cache_entry_age_seconds
oauth_token_cache_remaining_ttl_seconds
oauth_token_cache_stale_rejections_total
oauth_token_cache_expired_reads_total
oauth_token_cache_invalidation_lag_seconds
```

Entry age is calculated from a trusted validatedAt. When copying an L2 entry up to L1, do not reset validatedAt. A hit with age 0.5 seconds and a hit with age 4.9 seconds within a 5-second budget carry different risks.

Do not record raw tokens/cache keys into metrics.

## 40. Monitoring retries and circuit breaker state

Illustrative metrics/events:

```text
introspection_retry_attempts_total{reason="timeout|transient_5xx"}
introspection_circuit_state{state="closed|open|half_open"}
introspection_bulkhead_rejections_total
introspection_pool_acquire_timeouts_total
introspection_deadline_exceeded_total
```

Circuit breaker OPEN means no fresh verification. Only use fresh verified cache per policy; otherwise, fail closed. Do not count all invalid tokens as breaker failures, because an attacker could send random tokens to trip the breaker OPEN.

Alert on both state duration and user impact.

## 41. Observability also consumes resources and carries risks

At thousands of RPS:
- Histogram buckets × labels create too many time series.
- 100% tracing increases CPU/collector traffic.
- Debug logging introspection request bodies can record tokens.
- Stack traces on every active:false generate I/O and noise.
- Tenant ID/subject labels cause cardinality explosion.
- Unbounded async logging queues can retain memory or drop logs under overload.

Set an observability budget, benchmark with production-like sampling, and prioritize signals with actionable value. Do not disable mandatory auditing or redaction to save CPU.

## 42. Runbook: all opaque token requests start returning 401

1. Verify the Authorization header and routing to the right SecurityFilterChain.
2. Check the outcome split: inactive, missing/malformed, AS caller 401/403, timeout, protocol failure.
3. Check AS HTTP attempts/s and caller registration/issuer group.
4. Compare deploy/secret rotation/config change events.
5. Verify caller credentials through a restricted-access procedure without printing secrets.
6. If the AS returns active:false, inspect token/issuer/resource caller behavior.
7. If AS HTTP 401, fix RS caller config; do not refresh all end-user tokens.
8. If cache namespace/context is wrong, rollback/purge under control; do not use stale global cache.
9. Stay fail closed; do not create a default principal.
10. After fixing, run synthetic valid/inactive/AS-down tests and canary checks.

## 43. Runbook: API p99 increases while AS p99 is normal

1. Separate L1 hit, L2 hit, and AS miss requests.
2. Check pool acquire wait, Redis RTT, L1 lock/contention.
3. Check RS CPU throttling, GC pauses, thread starvation/event-loop lag.
4. Check DB/ACL/tenant membership query latency.
5. Check response serialization/payload size/network egress.
6. Check gateway queues/rate limits.
7. Check tracing/logging overhead and metric cardinality.
8. Correlate same-request spans; do not sum per-layer p99s.
9. Do not increase cache TTL if the bottleneck is DB/serialization.
10. Canary each optimization; preserve audience/scope/tenant/owner tests.

## 44. Runbook: AS p99/429/503 increases

1. Check AS caller QPS/attempts and retries per logical lookup.
2. Check token cache hit/miss/eviction/cold-start.
3. Check newly deployed RS replica counts and global AS concurrency.
4. Check AS token store DB, threads/queues, autoscaling, and rate quotas.
5. Check connection pool churn/TLS handshakes/DNS.
6. Reduce retry amplification; apply backoff+jitter and bounded attempts.
7. Enable bulkheads/load shedding per documented policy.
8. If failing over the AS, verify issuer/credential/audience/trust domain.
9. Fresh cache may only be used within approved bounds; expired/missing cache fails closed.
10. After recovery, verify attempts/lookup and p99 return to baseline.

## 45. Runbook: sudden cache hit spike or slow revocation

1. Compare hit rate with AS HTTP attempts; determine whether L1 or L2.
2. Check cache TTL/config/policy version changes.
3. Check age/remaining TTL and exp.
4. Check key namespace: issuer, RS caller, resource projection, tenant context.
5. Check Redis snapshot restore/replication/invalidation lag.
6. Check for stale active response races written back after revoke.
7. Run a controlled revoke-to-deny synthetic test.
8. If cache poisoning is suspected, rollback/purge per procedure.
9. Do not flush the entire cache arbitrarily if it causes an AS stampede; ramp within concurrency budget.
10. Declare a security incident if a revoked/wrong-audience token is ALLOWED.

A pretty cache hit rate is not a reason to skip investigation.

## 46. Runbook: AS caller HTTP 401 after secret rotation

1. Identify the failing caller registration/issuer group.
2. Compare deployment version and secret version on each RS pod.
3. Verify the AS credential is active, along with its permissions and endpoint.
4. Check secret mount/reload semantics.
5. Check whether a proxy strips/modifies the Basic Authorization header.
6. Do not dump the Basic header into logs/traces.
7. Run a controlled test call with a synthetic token.
8. If rolling back the secret, follow the AS dual-secret overlap/rotation procedure.
9. Stay fail closed while caller auth is not working.
10. Add post-rotation alerts and synthetic checks.

Do not force users to refresh tokens because of a caller credential error between RS and AS.

## 47. Multi-tenant/issuer monitoring and fairness

A shared AS can serve multiple issuers/clients/RS registrations. Dashboards need bounded grouping: issuer_group, resource_server, caller_registration (if bounded in count), tenant_tier, AS outcome, and latency.

Monitor for noisy neighbors: is one caller/tenant tier increasing invalid-token floods or cache misses and driving up AS queues and p99 for other tenants? If tenant-specific drill-down is needed, query restricted logs/audits rather than putting IDs into global metric labels.

Do not let one tenant saturate the shared AS pool for the entire service if fairness/budgets can be enforced.

## 48. Monitoring multiple Resource Servers and per-caller projection

The same token may receive different responses depending on the protected-resource caller. Metrics should be separated by bounded resource_server and caller_registration:
- Orders active ratio/latency.
- Billing active ratio/latency.
- Profile active ratio/latency.
- Per-caller 401/403 configuration failures.
- Cache hit/miss by projection.
- Wrong audience/scope denials after introspection.

If Orders cache hits increase while Billing AS calls drop abnormally, investigate a shared cache key. One caller's projection must not be reused for another caller just to reduce AS QPS.

## 49. Example alert rules with Prometheus

Suppose custom counter oauth_introspection_http_responses_total has outcome labels. An illustrative alert:

```yaml
groups:
  - name: oauth-introspection
    rules:
      - alert: IntrospectionDependencyErrorsHigh
        expr: |
          (
            sum(rate(oauth_introspection_http_responses_total{
              outcome=~"caller_401|caller_403|rate_limited|server_error|timeout|protocol_error"
            }[5m]))
            /
            clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
          ) > 0.02
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "OAuth introspection dependency errors are elevated"
          description: "Check AS caller credentials, rate limits, latency and pool saturation."

      - alert: IntrospectionCallerAuthenticationFailed
        expr: |
          sum(rate(oauth_introspection_http_responses_total{
            outcome="caller_401"
          }[2m])) > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "AS rejected Resource Server introspection credentials"

      - alert: IntrospectionRetryAmplification
        expr: |
          (
            sum(rate(oauth_introspection_retries_total[5m]))
            /
            clamp_min(sum(rate(oauth_introspection_lookups_total[5m])), 1)
          ) > 0.2
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Introspection retry amplification is elevated"
```

This is a **Prometheus rule example**, not copy/paste production thresholds. Metric names/labels must exist, counters must share consistent definitions, and scrape intervals must fit. The caller 401 alert may need a minimum sample/rate threshold to avoid one test request with a bad credential creating paging noise.

## 50. Alerting on active:false ratio shifts requires investigation, not automatic paging

A baseline query:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome="inactive"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

An increasing inactive ratio can be caused by mass user token expiration, a logout/revocation campaign, issuer/tenant/caller projection changes, clients sending the wrong audience/token type, bots sending random tokens, or AS policy/replication changes.

It does not by itself prove the AS is unavailable. Cross-check issuer/caller groups, token issuance rate, client deployments, login/refresh metrics, and controlled synthetic tests.

## 51. Structured logs and correlation IDs: keep traceability without keeping credentials

A redacted internal event:

```json
{
  "event": "oauth_introspection_failed",
  "timestamp": "2026-12-05T10:15:30.120Z",
  "service": "orders-resource-server",
  "environment": "production",
  "issuer_group": "regional-a",
  "resource_server": "orders",
  "caller_registration": "orders-rs-prod",
  "outcome": "as_timeout",
  "upstream_status": null,
  "attempt": 1,
  "duration_ms": 180,
  "cache_layer": "miss",
  "trace_id": "access-controlled-correlation-id",
  "deployment_version": "2026.12.05.2"
}
```

No Authorization header, raw token, token hash, Basic secret, sub/email, or full AS response. Trace/correlation IDs must not be used as metric labels.

Logs must tell the operator the service/caller/issuer group, outcome, latency, attempt, and version. If a specific token must be investigated, use a separate audit flow with access controls.

## 52. Do not log arbitrary exception messages

Dangerous examples:

```java
log.error("Introspection failed for token {}", token);
log.error("AS error: {}", exception.getMessage());
```

Exception messages may contain URIs, bodies, user input, or data inserted by the HTTP library. Better:

```java
log.warn("OAuth introspection failed: outcome={}, caller={}, traceId={}",
    outcome, callerRegistration, traceId);
```

Log only the exception class/category and sanitized diagnostic code. Stack traces may be kept in restricted telemetry per policy, but require redaction and retention. Do not turn logs into credential storage.

## 53. Traces: a span for the introspection HTTP call

```text
HTTP GET /api/orders/{id}             SERVER
  oauth.bearer.resolve                INTERNAL
  oauth.introspection                 INTERNAL
    cache.lookup                      INTERNAL
    HTTP POST /oauth/introspect       CLIENT
  authz.scope                         INTERNAL
  authz.tenant_membership              INTERNAL
  db.orders.select                    CLIENT/DB
```

Attach bounded attributes such as issuer group, resource server, introspection outcome, cache layer, HTTP status code, and normalized route. Do not attach raw tokens, sub, PII, request bodies, or Basic headers. Do not put tokens in URLs/queries where tracing collects them automatically.

Trace sampling must retain slow/error traces while staying within the collector budget. Metrics remain the aggregate signal; do not rely solely on sampled traces to calculate exact AS QPS/availability.

## 54. Incident severity and ownership

| Incident | Primary owner | Collaborators |
| --- | --- | --- |
| AS 5xx/latency/429 | AS platform/on-call | RS platform, SRE |
| AS caller 401 after rotation | Identity/credential owner | RS deploy owner |
| RS filter/config regression | RS application team | Security platform |
| Wrong audience/issuer acceptance | Security owner | AS + RS teams |
| Cache stale/revocation delay | RS cache owner + AS revocation owner | SRE |
| Tenant cross-access | Security incident lead | Product/data owners |
| Redis/DB pool saturation | Data/cache platform | RS team |
| Gateway strips Bearer challenge | Edge/gateway team | RS owner |

Wrong-tenant unauthorized success is a **security incident candidate**, not a routine performance ticket. Preserve redacted evidence and follow the incident process.

## 55. Operational readiness before production

- AS endpoint/caller registration and secret rotation owner defined.
- AS SLOs, quotas, rate-limit behavior, and escalation path defined.
- RS timeouts, pool limits, retries, and fail-closed policy defined.
- Error taxonomy separating active:false vs AS errors vs RS authorization denials.
- Dashboards for latency, attempts, outcomes, cache freshness, and pools.
- Alerts with clear routing/severity/owner.
- Least-privilege synthetic test token/route.
- Runbooks for AS outage, caller credential failure, cache stale, and p99 regression.
- Redaction tests on logs/traces/APM.
- Revocation visibility SLO and practical verification method.
- Capacity plan for cold cache, pod scaling, and failover.
- Canary/rollback and config versioning.

Do not treat a green health endpoint as proof that introspection, cache, and revocation semantics are working properly.

## 56. Matrix of 48 observability test scenarios

| # | Scenario | What must be proven |
| --- | --- | --- |
| 1 | AS returns active:true | Accepted outcome metric and accurate trace |
| 2 | AS returns active:false | Token inactive separately, does not increase dependency error |
| 3 | AS HTTP 401 caller credential | Caller failure alert, no secret logged |
| 4 | AS HTTP 403 caller policy | Dependency/policy failure separated |
| 5 | AS HTTP 429 | Rate-limited metric and retry budget |
| 6 | AS HTTP 503 | Server error/availability alert |
| 7 | AS connect timeout | Timeout metric and fail closed |
| 8 | AS read timeout | Duration/timeout and no principal |
| 9 | AS malformed JSON | Protocol failure metric |
| 10 | Missing active field | No implicit active:true |
| 11 | Wrong active type | Strictness policy and protocol outcome |
| 12 | Cache L1 hit | Cache metric; no AS attempt |
| 13 | Cache L2 hit | L2 metric; no AS attempt |
| 14 | Cache miss | Accurate AS HTTP attempt count |
| 15 | Retry transient failure | Logical lookup differs from HTTP attempts |
| 16 | Retry active:false | No retry |
| 17 | Single-flight 100 callers | Logical lookup and actual HTTP call differ |
| 18 | AS p99 increases | Reflected in AS span/histogram |
| 19 | API p99 increases, AS p99 stable | Dashboard identifies DB/Redis/CPU |
| 20 | Pool acquire timeout | Pool pending/timeout metric |
| 21 | Circuit breaker opens | Accurate event/gauge, no fallback principal |
| 22 | Bulkhead rejects | Bounded reject metric |
| 23 | Cache hit ratio spike | AS attempts and cache age corroborate |
| 24 | Cache entry near expiry | Accurate remaining TTL/age |
| 25 | Cached token passes exp | Must be rejected/stale metric |
| 26 | Revoke event published | Event timestamp/correlation recorded |
| 27 | Revoke event delayed | Visibility lag alert |
| 28 | Inflight active response after revoke | No stale cache resurrection |
| 29 | Clock skew | Offset metric/alert |
| 30 | Caller secret rotated | Change event and per-pod version |
| 31 | One pod has old secret | Caller 401 localized to pod/version |
| 32 | AS endpoint migrated | Endpoint/config version event |
| 33 | Wrong audience token | RS authz denial metric, not AS outage |
| 34 | Insufficient scope | 403 classification and no side effect |
| 35 | Tenant mismatch | Security denial, no tenant ID metric label |
| 36 | Owner ACL deny | Domain authz signal, not token inactive |
| 37 | Orders/Billing same token projection | Caller-scoped cache metrics/results |
| 38 | Multi-tenant noisy neighbor | Bounded tier fairness visibility |
| 39 | Liveness probe while AS down | RS not restarted in loop |
| 40 | Readiness policy with AS outage | Documented rollout behavior |
| 41 | Synthetic valid token | Correct caller, scope, audience, latency |
| 42 | Synthetic inactive token | Denied with expected challenge |
| 43 | Synthetic AS outage | Fail-closed contract |
| 44 | Trace sampled out | Metrics still count exact attempts |
| 45 | Trace/log redaction | No raw bearer/Basic secret/PII |
| 46 | Metric label cardinality attack | Untrusted values not labels |
| 47 | Actuator endpoint public | Security/network exposure test fails |
| 48 | Unauthorized success canary | Critical alert reaches correct owner |

The matrix includes unit tests for the classifier, integration tests with an HTTP AS stub, observability contract tests, synthetic probes, and controlled fault injection. Do not just mock Timer and claim production metrics work.

## 57. Dashboard and alert review checklist

### Dashboard
- [ ] Received/completed/useful API RPS separated.
- [ ] Logical introspection lookups and outbound attempts separated.
- [ ] Active/inactive/AS errors/RS authorization denies separated.
- [ ] AS HTTP latency and full introspector duration separated.
- [ ] API p95/p99 displayed by normalized route.
- [ ] Cache L1/L2 hit/miss/age/remaining TTL.
- [ ] Pool active/pending/timeouts and retry amplification.
- [ ] Revocation visibility lag and invalidation consumer lag.
- [ ] Deployments, secret rotation, AS endpoint/policy changes annotated.
- [ ] Labels bounded, containing no tokens/PII/resource IDs.

### Alerts
- [ ] Dependency error ratio has minimum traffic and duration.
- [ ] AS caller 401 has a dedicated owner/escalation.
- [ ] AS 429/5xx/timeout alerts by user impact.
- [ ] Retry amplification has an alert.
- [ ] AS p99/pool wait/cache stale have alerts.
- [ ] Revocation visibility breach has security severity.
- [ ] Unauthorized success canary has a critical route.
- [ ] Active:false ratio spike is an investigation signal, not auto-paged as an outage.
- [ ] Alerts include runbook and dashboard links.
- [ ] Test notifications/routes before production.

### Privacy/security
- [ ] Raw Bearer tokens not in logs, traces, or metrics.
- [ ] Basic introspection secrets not in logs/traces.
- [ ] AS response PII minimized/redacted.
- [ ] Actuator endpoints protected.
- [ ] Audit/log access has RBAC and retention.
- [ ] Correlation IDs validated, not credentials.
- [ ] Metric label cardinality bounded.

## 58. Self-check questions

**1. Why is active:false not an AS outage?**  
Because HTTP 200 active:false is a valid introspection response for a token that is not usable for the caller.

**2. Why separate logical lookup and HTTP attempts?**  
A lookup may be a cache hit, single-flight, or multiple retries; HTTP attempts represent the actual load sent to the AS.

**3. What does a Timer around OpaqueTokenIntrospector measure?**  
The entire delegate/wrapper within the timer's scope, which may include cache and HTTP calls.

**4. How do you measure AS HTTP latency separately?**  
Instrument the HTTP client inside the delegate, separate from the outer introspector timer.

**5. Should metric labels contain sub or raw token hashes?**  
No; cardinality/privacy risk. Use bounded labels and restricted audit logs if drill-down is needed.

**6. Why does API p99 not equal the sum of per-layer p99s?**  
The percentile of a sum depends on distributions and correlation; measure end-to-end.

**7. What does AS caller HTTP 401 after rotation indicate?**  
Possible RS-to-AS credential/config failure; it does not prove the user token is invalid.

**8. Should a health probe introspect a token every second?**  
No; it easily creates AS load and restart storms. Use separate dependency telemetry/synthetic cadence.

**9. Is an increasing cache hit ratio always good?**  
No; it may be caused by token reuse, TTL changes, or wrong cache keys/cross-caller projection.

**10. From where to where is revocation visibility lag measured?**  
From the authoritative revoke timestamp/event to RS denial per policy; clocks must be synchronized and pod scope defined.

**11. Which unit does OpenTelemetry HTTP client duration use?**  
Seconds, per semantic convention.

**12. Why does trace sampling not replace metrics?**  
Sampled traces do not count all requests/attempts; metrics are the aggregate signal.

**13. Should you alert immediately when one token is inactive?**  
Normally no; inactive is a normal outcome. Alert on patterns/baselines/attack indicators.

**14. What else should be monitored on AS 429?**  
Caller QPS, attempts/lookup, cache misses, retry amplification, and tenant fairness.

**15. When the AS is down, should a failing liveness probe restart the pod?**  
It should not restart-loop merely because a dependency is unavailable; separate liveness from dependency health.

**16. Why log secret rotation events?**  
To correlate when AS caller 401s start with pod/secret version/config rollouts.

**17. Should the full introspection response be logged for debugging?**  
No; the response may contain sensitive PII/scope/audience/subject data.

**18. How do you prove the unauthorized success detector works?**  
Create canary/negative tests expected to deny that trigger an alert to the right owner if ALLOWED.

**19. When API p99 rises while AS p99 is stable, what should you check?**  
Redis/cache, pool wait, JVM/GC, DB/ACL, gateway, payload, and observability overhead.

**20. What is the core principle of monitoring introspection?**  
Separate token outcomes from dependency health, measure at the right boundaries, and preserve privacy; never let AS outages or stale cache turn into authenticated success.

## 59. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state, caller authorization, cache and privacy.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form-urlencoded request.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, caller-specific metadata.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): cache freshness, exp and revocation.
- [RFC 7662 `5 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-5): protect introspection metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer challenges and error semantics.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and authentication behavior.
- [Spring Security — Servlet Resource Server Architecture](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): Bearer filter/provider flow.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics and HTTP observations.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and access.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): HTTP server/client duration metric conventions.
- [OpenTelemetry — HTTP Spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): server/client spans and attributes.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): aggregation and rule definitions.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert conditions, labels and annotations.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile queries and bucket design.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data redaction and log access.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): golden signals and actionable monitoring.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budget and burn-rate alerting.

> **Remember:** Monitoring introspection must distinguish **token inactive** from **AS unavailable**, **authentication** from **authorization**, **logical lookup** from **HTTP attempts**, and **introspector duration** from **AS HTTP duration**. Use metrics to see trends/SLIs, redacted logs to investigate events, traces to find bottlenecks, and events to connect deploys/rotations/revokes. Track cache age, exp, and revoke-to-deny; alert on AS 401/429/5xx, retry amplification, pool saturation, and unauthorized success. **Do not log bearer tokens/Basic secrets/PII, do not let health probes amplify AS outages, and do not use stale cache or a default principal to preserve availability.** A well-observed system must help operators diagnose quickly while preserving fail-closed behavior, audience/scope/tenant/ACL enforcement, and privacy.


