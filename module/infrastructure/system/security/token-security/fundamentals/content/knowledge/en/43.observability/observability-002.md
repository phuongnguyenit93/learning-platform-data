# Validation Success and Failure Metrics

An API can verify thousands of access tokens per second. When a token is valid, the request proceeds; when a token has an invalid signature, is expired, has the wrong issuer, or has the wrong audience, the system must reject it. Looking only at HTTP status codes or per-request logs makes it difficult for operations teams to know how many tokens were verified successfully, why tokens are being rejected, whether the validator is experiencing dependency failures, and which APIs are affected by an incident.

**Validation success and failure metrics** provide a structured way to measure token verification outcomes, processing duration, and failures in dependencies such as JWKS, introspection, or caches. Metrics help detect misconfigured issuers, rotated signing keys, mass token expirations, token probing attacks, or Authorization Server unavailability.

This lesson belongs to the **Observability** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The topic connects to the trust model and secure token lifecycle: distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; validating claims, scopes, and audiences; storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC.

After this lesson, you will be able to:

- Design metrics for successful validations, rejected tokens, and infrastructure errors.
- Distinguish **authentication/validation** from **authorization** so causes are counted accurately.
- Define metric names and labels with controlled cardinality and without tokens or PII.
- Monitor JWTs, opaque tokens, JWKS, introspection, and caches.
- Write PromQL queries to track rates, counts, latency, and failure trends.
- Set up dashboards, alerts, and tests to ensure instrumentation accurately reflects security decisions.

## 1. What to Measure During Token Verification

A request arriving at a resource server typically passes through these steps:

1. Read the Authorization header and parse the Bearer token.
2. Determine the token type and allowed validation profile.
3. For a JWT: verify signature, issuer, audience, time claims, and required claims.
4. For an opaque token: call introspection or the verification mechanism provided by the Authorization Server (AS).
5. Check revocation status and constraints such as sender constraints, if present.
6. Once the token is valid, perform **authorization** based on scope, route/action, tenant, and resource permissions.
7. Record the outcome, return a response, and forward the request if permitted.

Metrics must accurately reflect each stage:

| Stage | Operational Question | Example Outcomes |
|---|---|---|
| Credential parsing | Is there a structurally valid Bearer header? | missing, malformed, parsed |
| Token validation | Is the credential valid according to the issuer/profile? | accepted, rejected, error |
| Dependency | Are JWKS/introspection/cache working? | success, timeout, unavailable |
| Authorization | Is the principal allowed to invoke this action? | allow, deny |
| HTTP handling | What did the API return? | 2xx, 401, 403, 5xx |

**Do not lump everything into a single `auth_failed` metric.** An expired token is a validation rejection; an introspection timeout is a dependency error; a valid token lacking `orders:write` is an authorization denial. These three situations require different handling and different alerts.

## 2. Distinguishing Validation Failure, Authorization Denial, and Dependency Error

This is the most important rule in metric design:

| Situation | Validation | Authorization | Metric Classification |
|---|---|---|---|
| Token has valid signature, issuer, audience, and time claims | Succeeded | May proceed | outcome=accepted |
| JWT with invalid signature | Rejected | Not executed | outcome=rejected, reason=invalid_signature |
| Expired JWT | Rejected | Not executed | outcome=rejected, reason=expired |
| Wrong issuer or audience | Rejected | Not executed | outcome=rejected, corresponding reason |
| Opaque token introspection returns `active=false` | Rejected | Not executed | outcome=rejected, reason=inactive |
| Introspection timeout | Could not verify | Not granted access | outcome=error, reason=introspection_timeout |
| JWKS cannot fetch required new key | Could not verify | Not granted access | outcome=error, reason=jwks_unavailable |
| Valid token lacking required scope | Succeeded | Denied | Authorization decision=deny, reason=insufficient_scope |
| Valid token with wrong tenant/resource ownership | Succeeded | Denied | Authorization decision=deny, policy-based reason |
| Missing Bearer header | No token to verify | Not executed | Credential parse=missing; do not count as malformed JWT |

`401 Unauthorized` typically corresponds to a missing or unacceptable credential; `403 Forbidden` typically corresponds to an authenticated principal lacking permissions. An API contract may have exceptions, but metrics must record the **exact internal reason**, not merely infer it from the HTTP status code.

Do not count AS errors or timeouts as invalid tokens. If the AS does not respond, the system does not yet know whether the token is valid; counting it as invalid distorts rejection rates and hides infrastructure failures.

## 3. Core Metric Set

Start with a small set of metrics with clear definitions and units:

| Logical Metric | Type | Meaning |
|---|---|---|
| security.token.validation | Counter | Number of validation attempts ending by outcome/reason |
| security.token.validation.duration | Timer/Histogram | Validation processing duration |
| security.token.validation.dependency | Counter | JWKS, introspection, or cache dependency failures |
| security.token.introspection.requests | Counter | Number of introspection requests by outcome |
| security.token.introspection.duration | Timer/Histogram | Latency of calling AS introspection |
| security.token.jwks.refresh | Counter | JWKS refresh outcomes |
| security.token.cache.operations | Counter | Hit, miss, error by cache type |
| security.authorization.decision | Counter | Allow/deny decisions after validation |
| security.authorization.decision.duration | Timer/Histogram | Time spent evaluating authorization policy |

Actual exported metric names depend on the library and backend. For example, Micrometer may use dot-separated names, which the Prometheus naming convention then converts to snake_case and typically adds a `_total` suffix for counters.

### 3.1. Validation Counter

A validation metric should have clear outcomes:

```text
security_token_validation_total{
  token_format="jwt",
  outcome="accepted",
  reason="none",
  issuer="company_idp",
  resource_server="orders_api"
} 12500
```

Recommended outcomes:

- accepted: the token satisfied the validation profile.
- rejected: the token is invalid under the validation profile or authentication policy.
- error: verification could not complete due to a dependency/system error.

Reason should be a fixed enum, for example:

| Group | Suggested Reasons |
|---|---|
| Parse | missing, malformed_header, malformed_token |
| Signature/key | invalid_signature, unknown_kid, unsupported_algorithm |
| Issuer/audience | issuer_mismatch, audience_mismatch |
| Time | expired, not_yet_valid, issued_at_invalid, lifetime_exceeded |
| Claim/profile | missing_required_claim, malformed_claim, wrong_token_type |
| Opaque/revocation | inactive, revoked, introspection_invalid_response |
| Dependency | introspection_timeout, introspection_unavailable, jwks_unavailable, cache_error |

Do not use free-form exception messages as labels. Map library errors to defined reason codes so labels cannot produce unbounded values.

### 3.2. Latency Histogram

Measure validation latency to detect:

- Unusually slow JWT validation even when JWKS is cached.
- Increased opaque token latency due to introspection.
- Latency spikes caused by cache misses or JWKS refreshes.
- Issues isolated to a specific issuer/resource server.

Example logical metric:

```text
security_token_validation_duration_seconds_bucket
security_token_validation_duration_seconds_sum
security_token_validation_duration_seconds_count
```

Histograms need buckets suited to system characteristics. Local JWT validation is usually faster than a network introspection call; tracking `token_format` separately prevents mixing two distinct latency distributions.

### 3.3. Dependency Metrics

For opaque tokens, track introspection requests, timeouts, HTTP errors, and latency. For JWTs, track JWKS fetches/refreshes, unknown `kid`s, cache hits/misses, and key verification errors. These metrics help distinguish:

- Users sending invalid tokens.
- The AS returning `active=false`.
- The AS or network failing.
- A gateway holding stale JWKS or failing to find a key.
- A cache being overloaded or failing connections.

Do not record token values, arbitrary raw `kid`s, or token-supplied URLs as labels. If you need to distinguish key rotations, use a finite state such as `refresh_result=success|failure` and log events under proper controls.

## 4. Label Design: Cardinality and Sensitive Data

Labels allow filtering metrics by token format, issuer, resource server, outcome, and reason. However, every label combination creates a time series. If a label accepts arbitrary per-request values, the series count can grow without bound, increasing costs and destabilizing the metrics system.

### 4.1. Labels to Use

| Label | Example Values | Rule |
|---|---|---|
| token_format | jwt, opaque, unknown | Finite set |
| outcome | accepted, rejected, error | Fixed enum |
| reason | expired, invalid_signature, audience_mismatch | Fixed enum, not exception text |
| issuer | company_idp, partner_idp | Configured alias, never arbitrary raw `iss` |
| resource_server | orders_api, payments_api | Configured service name |
| validation_profile | user_access, service_access | Defined profile set |
| dependency | jwks, introspection, cache | Enum |
| dependency_result | success, timeout, unavailable | Enum |
| decision | allow, deny | Enum |
| action | orders_read, orders_create, payments_charge | Finite action catalog |

### 4.2. Labels to Avoid

Do not put the following values into Prometheus labels or metric tags:

- Access tokens, refresh tokens, raw JWTs, opaque tokens, or per-request token fingerprints.
- `sub`, `jti`, email, username, session ID, or client-generated request IDs.
- IP addresses, user-agents, or full URLs containing dynamic IDs.
- Tenant IDs if the tenant count is large or grows over time; use access-controlled logs/tracing or group tenants into a finite classification if truly needed.
- Raw issuer URLs, arbitrary audiences, or externally supplied `kid`s if unbounded.
- Exception messages, SQL errors, or data taken directly from headers/requests.

A system with 50,000 tenants and 20 reasons can create millions of series if tenant IDs are attached to every counter. Metrics are aggregated data; use access-controlled logs/events to investigate a specific tenant or request.

### 4.3. Distinguishing Metrics and Logs

| Data | Appropriate Place | Example |
|---|---|---|
| Total accepted/rejected validations | Metric | outcome=accepted |
| Enum rejection reason | Metric | reason=expired |
| Request ID/correlation ID | Log or trace | request_id=req-8321 |
| Specific subject/client | Access-controlled audit log | client_id=billing-worker-prod |
| Raw token/refresh token | Never log | Must not be collected |
| Dependency error stack trace | Redacted technical log | Introspection timeout error |

If you need to link metrics to traces, you can use exemplars containing a trace ID where supported by the backend; do not use tokens or subjects in exemplars.

## 5. Measuring JWTs and Opaque Tokens Separately

### 5.1. JWT Validation

JWT access tokens are usually verified offline once the gateway/resource server obtains public keys from JWKS. Metrics should record:

- Signature verification result.
- Whether issuer, audience, and token type are valid.
- Expiration/not-before and claim profile checks.
- Unknown `kid`, JWKS refresh, and key retrieval errors.
- Validation duration, separating cache hits/misses if applicable.

A JWT with a valid signature but wrong `aud` must be counted as `rejected`, reason `audience_mismatch`. An expired JWT is `rejected`/`expired`, not a dependency error. If the JWKS endpoint times out and the validator lacks the required key, the result is `error`/`jwks_unavailable`.

**A JWKS cache hit does not equal successful token validation.** Every request must still verify signature, issuer, audience, expiry, and policy; caching keys only avoids refetching public keys.

### 5.2. Opaque Tokens and Introspection

Opaque tokens typically require AS introspection or a state lookup mechanism:

```text
security_token_introspection_requests_total{
  result="active"
}
security_token_introspection_requests_total{
  result="inactive"
}
security_token_introspection_requests_total{
  result="timeout"
}
security_token_introspection_duration_seconds
```

Distinguish carefully:

- `active=false`: the AS responded that the token is inactive; this is a token rejection outcome.
- Timeout/5xx/unreadable response: verification could not be completed; this is a dependency/system error.
- `active=true` but missing essential audience/scope/expiry: the response does not satisfy the contract; do not allow automatically.
- Cache hit `active=true`: this is not a fresh introspection call. Record a separate cache metric; do not miscount it as the AS having just verified the token.

If using an introspection cache, track hits/misses and TTL/freshness per policy. Cache entries must expire before token expiry and bound revocation propagation delay. Do not use sliding expiration that allows `active=true` to persist indefinitely.

## 6. Defining a Metric Contract

Before instrumenting code, development and operations teams should agree on a metric contract:

| Property | Proposed Convention |
|---|---|
| Metric name | security.token.validation |
| Type | Counter |
| Unit | Validation attempts |
| When incremented | Whenever a validation attempt completes |
| Outcome | accepted, rejected, error |
| Reason | Bounded enum |
| Scope | One resource server/validation profile |
| Excluded | Raw token, subject, request ID, arbitrary tenant ID |

For the latency metric:

| Property | Proposed Convention |
|---|---|
| Name | security.token.validation.duration |
| Type | Timer/Histogram |
| Unit | Seconds |
| Start point | Before the validation step |
| End point | Upon accepted/rejected/error |
| Recorded for | All started attempts |
| Breakdown | token_format, outcome, issuer, resource_server |

Do not measure duration only for successful requests; if timeout errors are excluded from latency recording, p95/p99 will look artificially healthy right when the system is failing.

### Standardized Outcome Model

An internal enum can look like:

```java
public enum ValidationOutcome {
    ACCEPTED,
    REJECTED,
    ERROR
}

public enum ValidationReason {
    NONE,
    INVALID_SIGNATURE,
    ISSUER_MISMATCH,
    AUDIENCE_MISMATCH,
    EXPIRED,
    NOT_YET_VALID,
    MALFORMED_CLAIM,
    WRONG_TOKEN_TYPE,
    INACTIVE,
    INTROSPECTION_TIMEOUT,
    JWKS_UNAVAILABLE,
    CACHE_ERROR,
    INTERNAL_ERROR
}
```

`INSUFFICIENT_SCOPE` does not belong in validation reasons because it is an authorization denial after the token has been verified. Maintain separate enums for `AuthorizationDecision` and `AuthorizationReason`.

## 7. Instrumentation Example with Micrometer

The example below illustrates how to record a counter and timer in Java. Labels are passed from controlled enums/configurations:

```java
public final class TokenValidationMetrics {

    private final MeterRegistry registry;

    public TokenValidationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample start() {
        return Timer.start(registry);
    }

    public void record(
            Timer.Sample sample,
            String tokenFormat,
            ValidationOutcome outcome,
            ValidationReason reason,
            String issuerAlias,
            String resourceServer) {

        Tags tags = Tags.of(
            "token_format", tokenFormat,
            "outcome", outcome.name().toLowerCase(Locale.ROOT),
            "reason", reason.name().toLowerCase(Locale.ROOT),
            "issuer", issuerAlias,
            "resource_server", resourceServer
        );

        registry.counter("security.token.validation", tags).increment();
        sample.stop(registry.timer("security.token.validation.duration", tags));
    }
}
```

This example follows the Micrometer API; adapt it to the version and metric naming conventions used in your project. Call `record` **once per completed attempt**. Do not record `accepted` in the decoder and then record `accepted` again in a filter for the same request, or the counter will double-count. Choose a single clear instrumentation boundary, such as the final validation outcome at the resource server.

For authorization, use a separate metric:

```java
registry.counter(
    "security.authorization.decision",
    Tags.of(
        "decision", "deny",
        "reason", "insufficient_scope",
        "action", "orders_create",
        "resource_server", "orders_api"
    )
).increment();
```

Do not take the raw request URI directly as a label because paths can contain dynamic IDs. Map routes/actions to fixed catalog names.

## 8. Prometheus Queries for Success and Failure

Assume the exporter produces the counter:

```promql
security_token_validation_total
```

### 8.1. Validation Rate by Outcome

```promql
sum by (outcome) (
  rate(security_token_validation_total[5m])
)
```

This chart shows the per-second rate of `accepted`/`rejected`/`error` over a 5-minute window.

### 8.2. Rejection Ratio Among Completed Attempts

```promql
sum(rate(security_token_validation_total{outcome="rejected"}[5m]))
/
clamp_min(
  sum(rate(security_token_validation_total{outcome=~"accepted|rejected"}[5m])),
  1e-9
)
```

The denominator excludes `error` because those are requests where token validity could not be determined. Track the error rate separately:

```promql
sum(rate(security_token_validation_total{outcome="error"}[5m]))
/
clamp_min(sum(rate(security_token_validation_total[5m])), 1e-9)
```

An increased rejection ratio does not automatically mean the system is broken: it could be token probing bots, clients sending expired tokens, an audience misconfiguration, or a deployment that changed the issuer. Inspect the `reason`, traffic, and dependency metrics.

### 8.3. Failures by Reason and API

```promql
sum by (reason, resource_server) (
  rate(security_token_validation_total{outcome="rejected"}[5m])
)
```

A spike in `audience_mismatch` isolated to `payments_api` may mean a client is sending tokens with the wrong audience. A widespread rise in `expired` after a deployment may relate to clock skew or token lifetime. A rise in `invalid_signature` after key rotation may point to JWKS refresh/caching.

### 8.4. Latency p95/p99

```promql
histogram_quantile(
  0.95,
  sum by (le, token_format) (
    rate(security_token_validation_duration_seconds_bucket[5m])
  )
)
```

Track p95/p99 separately for JWTs and opaque tokens; opaque introspection has network latency characteristics different from local JWT validation. If your exporter uses a different metric name, substitute the actual name in your registry.

### 8.5. Introspection Timeouts

```promql
sum(rate(security_token_introspection_requests_total{result="timeout"}[5m]))
```

Also track the timeout ratio over total introspection requests and p95 latency to avoid alerting solely on absolute counts as traffic fluctuates.

## 9. Operational Dashboards

A token validation dashboard should include these panels:

| Panel | Data | Purpose |
|---|---|---|
| Validation volume | accepted/rejected/error rate | Understand traffic and outcomes |
| Reject reasons | expired, invalid signature, issuer/audience mismatch, malformed claim, inactive | Identify rejection causes |
| Validation latency | p50/p95/p99 by token format | Detect performance degradation |
| JWT key health | JWKS refresh success/failure, unknown kid, cache hit/miss | Detect key rotation issues |
| Opaque/introspection health | request rate, timeout, 4xx/5xx, latency, active/inactive | Detect AS or network failures |
| Authorization decisions | allow/deny by action/reason | Distinguish valid tokens lacking permissions |
| HTTP results | 2xx/401/403/5xx by route/service | Correlate API impact |
| Dependency health | AS, cache, network errors | Pinpoint error sources |

The dashboard should support filtering by issuer alias, resource server, token format, and environment. Avoid dashboard dropdowns containing tens of thousands of tenants, subjects, or token fingerprints.

### Success Rate Is Not the Only Goal

A high validation success rate can be a good sign, or it can mean the validator accidentally failed open and is accepting invalid tokens. A high rejection rate can mean the defense mechanism is working properly against a probing wave.

Therefore:

- Track `accepted`/`rejected`/`error` separately.
- Measure dependency availability/latency independently.
- Test that invalid tokens are still rejected while the AS/cache is failing.
- Track authorization denials separately to detect clients lacking scopes or attempting out-of-bounds actions.
- Cross-check metrics with audit events and HTTP outcomes rather than optimizing a single success-rate number.

## 10. Alerting: Alert on What Needs Investigation

| Signal | Possible Meaning | Investigation Action |
|---|---|---|
| Sudden rise in `error` | AS, JWKS, cache, or network unavailable | Check dependencies, timeouts, deployments, and circuit breakers |
| Sharp rise in `invalid_signature` | Tampered tokens, key mismatch, or wrong issuer/JWKS config | Check key rotation, `kid`, issuer, and issuing source |
| Rise in `audience_mismatch` on one API | Client sending tokens meant for another resource server | Check client registration, token exchange, and routing |
| Widespread rise in `expired` | Token lifetime, clock skew, or refresh flow issues | Check NTP, AS clock, and refresh behavior |
| Continuous rise in `unknown_kid` | AS rotated keys or fake `kid` flood | Check JWKS and rate-limit forced refreshes |
| Rise in introspection timeout/p95 | Slow AS or network | Check AS saturation, DNS, TLS, and connection pools |
| Rise in `inactive` | Tokens revoked/invalidated or client reusing old tokens | Check logout, revocation, and refresh flows |
| Rise in authorization `insufficient_scope` | Client calling actions without granted permissions | Check scope mapping, releases, and client behavior |
| Validation latency up while dependencies stable | CPU/parser/crypto/cache contention | Profile validator, token size, and concurrency |

Alerts should use thresholds tied to traffic baselines, time windows, and impact severity. For example: alert when the introspection timeout ratio exceeds a threshold over 5 minutes with a sufficient minimum request count; avoid paging on a single timeout in low-traffic systems.

### Availability SLI for the Validator

You can define availability for the validation step based on completed verifications, separate from the valid-token ratio:

```text
validation_completion =
  accepted + rejected

validation_dependency_error =
  error caused by unavailable dependency
```

Example SLI:

```promql
1 -
(
  sum(rate(security_token_validation_total{outcome="error"}[5m]))
  /
  clamp_min(sum(rate(security_token_validation_total[5m])), 1e-9)
)
```

This is an illustrative SLI only. Classify errors so that only dependency/system errors count against availability; programming bugs or internal errors can be tracked separately. **Rejected tokens are not availability errors**: the validator completed its job and properly protected the system by rejecting invalid credentials.

## 11. Testing Instrumentation

Metrics are part of security behavior. If metrics are wrong, operations teams can draw wrong conclusions during incidents. Write tests for both outcomes and instrumentation side effects:

| Test Case | Input | Expected Metric |
|---|---|---|
| Valid JWT | Valid signature, issuer, audience, timestamps, and claims | `accepted` increments by 1 |
| JWT with invalid signature | Payload modified after signing | `rejected`/`invalid_signature` increments by 1 |
| Expired JWT | `exp` in the past | `rejected`/`expired` increments by 1 |
| JWT with wrong audience | `aud` does not contain the API | `rejected`/`audience_mismatch` increments by 1 |
| Malformed claim | `exp` has wrong type or missing required claim | `rejected`/`malformed_claim` or specific reason increments by 1 |
| Inactive opaque token | Introspection returns `active=false` | `rejected`/`inactive` increments by 1 |
| Introspection timeout | AS does not respond | `error`/`introspection_timeout` increments by 1; `rejected` does not increment |
| JWKS unavailable | Required key cannot be retrieved | `error`/`jwks_unavailable` increments by 1 |
| Valid token lacking scope | Scope does not permit action | Validation `accepted` increments by 1; authorization `deny`/`insufficient_scope` increments by 1 |
| Token with wrong tenant | Tenant binding does not match resource | Validation may be `accepted`; authorization `deny` increments |
| Missing Bearer header | Request has no credential | Parse `missing`; do not increment malformed JWT |
| Cache hit | Introspection result still fresh | Cache hit increments; do not simulate a new AS introspection |
| One request traversing multiple filters | Same validation attempt | Increment validation counter only once |
| Raw token containing sensitive data | Send test token with canary marker | Does not appear in metric labels, logs, or traces |
| Abnormal labels | Very long `kid`, subject, or URL | Mapped to enum/alias or excluded from labels |

Also verify that the histogram count increments exactly once, the Timer records `accepted`, `rejected`, and `error`, and metrics are still recorded when an exception occurs. Do not let an exception bypass `finally` and leave latency/error attempts unobserved.

### Testing with a Metric Registry in Java

Example testing a counter using Micrometer `SimpleMeterRegistry`:

```java
@Test
void recordsExpiredTokenAsRejected() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    TokenValidationMetrics metrics = new TokenValidationMetrics(registry);

    Timer.Sample sample = metrics.start();
    metrics.record(
        sample,
        "jwt",
        ValidationOutcome.REJECTED,
        ValidationReason.EXPIRED,
        "company_idp",
        "orders_api"
    );

    Counter counter = registry.find("security.token.validation")
        .tags(
            "token_format", "jwt",
            "outcome", "rejected",
            "reason", "expired",
            "issuer", "company_idp",
            "resource_server", "orders_api"
        )
        .counter();

    assertThat(counter).isNotNull();
    assertThat(counter.count()).isEqualTo(1.0);
}
```

This example uses the Micrometer API; adapt it to your project's version and metric naming conventions. Include similar tests for `ERROR` and authorization denials, and verify that no dynamic tags are emitted.

## 12. Securing the Metrics Endpoint

A metrics endpoint can expose topology, issuer aliases, traffic volume, dependency status, and security activity patterns. Do not leave this administrative endpoint public simply because it does not return tokens.

Practices:

- Allow only Prometheus/collectors or monitoring systems to access the metrics endpoint.
- Use internal networks, authentication, and TLS/mTLS where appropriate.
- Do not expose claims, raw tokens, user/tenant identifiers, or detailed exceptions in metrics.
- Separate operational metrics from audit logs containing sensitive data.
- Bound labels/cardinality and protect dashboard/query access.
- Monitor the exporter/collector itself to detect scrape failures, dropped samples, and ingestion lag.
- Do not let metrics instrumentation slow down the token verification path; use bounded registries and label sets.

Metrics can help detect attacks, but they do not replace audit logs, SIEMs, or traces. Aggregated counters are insufficient to investigate a specific request; logs/audits require correlation IDs and dedicated protection policies.

## 13. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Merging invalid tokens and introspection timeouts | Hides AS failures, distorts rejection rates | Separate `rejected` and `error` |
| Counting missing scope as a validation failure | Blurs authn/authz boundary | Separate authorization metric |
| Using HTTP 401/403 as the only reason | Specific cause is unknown | Use internal reason enum |
| Labeling with raw `sub`, `jti`, or token | Huge cardinality and data leakage | Never use per-request identifiers as tags |
| Labeling with exception messages | Every message creates a new time series | Map exceptions to enums |
| Counting validation in multiple filters | Counter double-counts | Choose a single instrumentation boundary |
| Recording metrics only on success | Failures/timeouts go unobserved | Record accepted/rejected/error and duration for every attempt |
| Measuring only success rate | Can hide fail-open bugs or attacks | Dashboard multiple outcomes; add negative tests |
| Counting cache hits as introspection requests | Misestimates AS load | Separate cache and AS request metrics |
| Treating a JWKS cache hit as a valid token | Skips claim validation | Separate key-fetch caching from validation outcome |
| Logging tokens on error | Tokens can be replayed | Redact and use reason codes |
| Unbounded tenant/path labels | Prometheus overloaded | Use finite aliases/route catalogs |
| Alerting on absolute error counts | False positives when traffic grows | Use rates/ratios, baselines, and minimum traffic |
| Failing to test metrics on exceptions | Missing data right during an incident | Put timer/counter in `finally` or a safe wrapper |

## 14. Implementation Checklist

- **Metric contract:** define validation attempt, outcome, reason, latency, and recording point.
- **Layer separation:** parse, token validation, dependencies, authorization, and HTTP response each have dedicated metrics.
- **JWT:** monitor signature/issuer/audience/time/claim failures, unknown `kid`, and JWKS refreshes.
- **Opaque:** monitor active/inactive, introspection latency/timeouts, and cache freshness.
- **Labels:** use only enums, issuer aliases, resource servers, and action catalogs; no tokens, subjects, arbitrary tenant IDs, or dynamic URLs.
- **Latency:** record histograms for accepted/rejected/error, distinguishing JWT and opaque.
- **Dashboards:** volume, outcome, reason, latency, dependency health, authorization denials, and HTTP outcomes.
- **Alerts:** use rates/ratios, baselines, duration windows, and minimum traffic; `rejected` is not treated as an availability error.
- **Instrumentation tests:** confirm each attempt is recorded once, reasons are accurate, cache hits are not miscounted as AS calls, and no secrets appear in telemetry.
- **Metrics endpoint:** restrict access, use appropriate TLS/auth, and control cardinality.
- **Incident response:** combine metrics with redacted logs/audits/traces; do not rely on metrics to look up a specific token.

### Reasoning Exercise

Over 5 minutes, `orders-api` records:

| Outcome/reason | Count |
|---|---:|
| accepted | 9,000 |
| rejected/expired | 500 |
| rejected/audience_mismatch | 300 |
| error/introspection_timeout | 200 |

**Question 1:** What is the rejection ratio among validation attempts that reached a verdict?

**Answer:** There are 9,800 attempts that reached a verdict (`accepted` + `rejected`), of which 800 were rejected. The ratio is approximately **8.16%**. The 200 timeouts are excluded from this denominator because whether the tokens were valid was never determined.

**Question 2:** Can we conclude that 8.16% indicates a system outage?

**Answer:** No. `expired` may be clients sending old tokens; `audience_mismatch` may be client misconfiguration or probing. Analyze the reasons and cross-check releases and traffic.

**Question 3:** Where should the 200 timeouts be tracked?

**Answer:** `outcome=error`, `reason=introspection_timeout`, alongside AS latency/error rate. This is an availability/dependency signal, not an invalid token.

**Question 4:** If a token is valid but lacks `orders:write`, which metrics are recorded?

**Answer:** Validation `accepted`; authorization `deny`/`insufficient_scope`. This preserves the proper boundary between authentication and authorization.

**Core principle:** *Good metrics tell you whether the validator accepted, rejected, or could not complete; they do not expose tokens and never conflate bad tokens with a failing verification system.* When outcomes, reasons, latency, and labels are defined consistently, operations teams can detect incidents while preserving security boundaries.

## Standards and References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/)
- [Micrometer — Timers and counters](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
