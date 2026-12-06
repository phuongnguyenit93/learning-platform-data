# Alerting on Authorization Server Health

## 1. Real-world scenario: API returns mass 401s while tokens are not yet expired

An e-commerce system has an **Authorization Server (AS)** that issues **opaque access tokens**, while **Resource Servers (RS)** such as `orders-api` and `billing-api` use **RFC 7662 token introspection** to verify tokens. When the AS experiences a database incident, many introspection requests time out. Some RSs mistakenly map network errors to `invalid_token`, causing user applications to send mass refresh token requests.

```text
08:00  orders-api introspection p99 = 90 ms; success = 99.98%
08:05  AS database connections gần cạn
08:06  orders-api introspection p99 = 4,200 ms
08:07  AS read timeouts tăng, RS cache miss tăng
08:08  một số RS trả 401 invalid_token vì mapping exception sai
08:09  Mobile/BFF refresh đồng loạt → AS token endpoint quá tải
08:10  On-call nhìn 401 spike và tưởng toàn bộ access token hết hạn
```

To respond properly, the system cannot only have a “401 spike” alert. It needs to **distinguish token errors, RS caller authentication errors, AS internal errors, dependency errors, and impact on the protected API**; while also knowing which data is allowed into metrics/logs without leaking tokens.

The lesson **“Alert authorization server”** belongs to the **“Observability”** chapter, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding OAuth 2.0 opaque access tokens, distinguishing JWTs, introspection, scope, audience, expiration, revocation, caching, and designing fault tolerance.

**Goal of this lesson:** build an **actionable** alerting system, knowing **who must handle it**, **what milestone proves an incident**, **which errors must never fail-open**, and **what telemetry data loss must trigger an alert**.

> **Principle:** A good alert clearly states **which service/flow is affected, what evidence shows a problem, the severity, the owner, and the next verification step**. It does not infer “token expired” merely from an HTTP 401 from the AS or from the RS not receiving an introspection response.

## 2. Where does the AS sit in the opaque token authentication flow?

```mermaid
flowchart TB
    U[User / Machine Client] -->|OAuth access token| R1[orders-api RS]
    U -->|OAuth access token| R2[billing-api RS]
    R1 -->|POST /introspect + RS caller credential| AS[Trusted Authorization Server]
    R2 -->|POST /introspect + RS caller credential| AS
    U -->|Authorization / token / refresh / revoke flows| AS
    AS --> TS[(Token + grant state)]
    AS --> DB[(DB / cache / key / policy dependencies)]
    AS --> O[AS telemetry]
    R1 --> O2[RS telemetry]
    R2 --> O2
    O --> P[Metrics, logs, traces]
    O2 --> P
    P --> A[Alert rules + routing + runbooks]
```

Some relationships:

- **Client→AS token endpoint:** requests access/refresh tokens according to the grant and Client permissions.
- **Client→AS revocation endpoint (RFC 7009):** requests token revocation, if supported by the AS and the Client is authorized.
- **RS→AS introspection endpoint (RFC 7662):** queries opaque token state. This is a **runtime dependency** if the RS does not have a valid cache.
- **Client→RS protected API (RFC 6750):** Bearer token, RS authentication followed by authorization on scope, tenant, and object.

**Do not mix responses across channels:**

| Channel | What does HTTP 200/401 mean? | Who is primarily responsible? |
| --- | --- | --- |
| AS `/introspect` | HTTP 200 can contain `active:false`; HTTP 401 can be RS caller auth failure | AS platform + RS integrator |
| AS `/token` | Success issues a token; errors `invalid_client`, `invalid_grant`, etc. per grant/client | AS + Client team |
| AS `/revoke` | HTTP 200 may still be returned for an unknown token per RFC 7009 | AS/grant-state owner |
| RS `/api/orders` | HTTP 401 `invalid_token` when the Bearer token is invalid | RS team, coordinating with AS |
| RS business API | 403/404 when lacking permissions or object access is denied | RS/app policy owner |

**Do not alert on an AS outage based on Client→RS 401 counts without the source of the 401.** It may be due to a missing token from the Client, an actually expired token, or a wrong exception mapping.

## 3. RFC 7662: distinguishing inactive tokens from introspection failures

A protocol-successful introspection can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

**`active` is a required boolean in a successful introspection response** per RFC 7662. Fields such as `iss`, `aud`, `sub`, `client_id`, `scope`, and `exp` are optional per the standard, though they may be required under an **AS–RS contract**.

When the AS returns `active:false`:

- It **does not confirm** the token is active for that caller/context.
- The token may be expired, revoked, unknown, or not disclosed according to AS policy.
- This is **not by default an AS availability error**.
- The RS must not create an authenticated principal from that token.

Conversely:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
```

or a **timeout/TLS failure** means the RS **did not receive a fresh trusted token state**. The RS needs to **fail closed** if there is no still-valid cached validation allowed by policy; the alert must classify this as a **dependency failure**, not token expired/revoked.

**An AS HTTP 401 response due to a wrong RS caller secret** is also different from **RS→Client 401 `invalid_token`**. The two places have different Client authentication and causes.

## 4. Do not alert solely on HTTP status codes: classify outcomes by meaning

Define an outcome for **each RS introspection attempt** (this is an **application telemetry proposal**, not an RFC field name):

| `outcome` | Meaning | Is it an AS outage? | Handling |
| --- | --- | --- | --- |
| `success_active` | Valid HTTP/JSON, `active:true` | No | Proceed with issuer/aud/exp/rights |
| `success_inactive` | Valid HTTP/JSON, `active:false` | No | Reject token, monitor trend |
| `invalid_response` | HTTP 200 but malformed/missing `active` | Possibly an AS contract regression | Fail closed, coordinate with AS |
| `caller_rejected` | AS 401/403 for RS introspection identity | Yes, from the RS integration perspective | Check credentials/policy |
| `rate_limited` | AS 429 | Yes, likely capacity/fair-use | Bounded backoff, reduce stampede |
| `server_error` | AS 5xx | Yes | AS/AS dependency incident |
| `connect_error` | DNS/TCP/TLS handshake/network error | No AS result | Check network path/TLS |
| `timeout` | Connect/read/total deadline exceeded | No AS result | Check tail latency/pool |
| `cancelled` | Request cancelled (downstream deadline, etc.) | Depends on context | Distinguish user cancellation vs overload |

A `success_active` call can still **be rejected by the RS** due to wrong `iss/aud/exp` or missing scope. Therefore **introspection transport success**, **token active**, and **protected API authorized** are three different metrics.

If the AS returns HTTP 200 with `active:false` after a user logs out, an increase in `success_inactive` can be **normal from a security standpoint** and does not mean the AS is broken. However, an unusual spike after a rollout still needs **triage**: clock skew, Client refresh-loop, replica lag, credential stuffing, or token mismatch.

## 5. Three layers of observability: external symptoms, AS, dependencies

Design dashboards and alerts across three layers:

1. **User-visible / RS impact:** protected API 5xx/latency, `verification_unavailable` errors, requests blocked due to inability to introspect; separate normal authentication rejections.
2. **AS serving health:** introspection/token/revoke endpoint request volume, latency, HTTP status, caller rejection, saturation, success ratio, queue/thread/connection pool.
3. **AS internal dependencies and state:** token-store DB, cache, replicas, revocation message bus, HSM/secret manager, TLS certificates, clock drift, key/credential rotation.

```text
High RS verification unavailable:
    Is AS introspection p99 high?
      yes -> Is DB connections/replica lag high?
      no  -> Are RS caller credentials or network paths broken?

AS stable but RS 401 invalid_token high:
    Is RFC 7662 active:false high or issuer/aud policy rejection?
      yes -> Client token/authorization policy investigation
      no  -> RS error mapping / fallback filter / gateway investigation
```

Each alert group needs an **owner**. AS on-call cannot directly fix a misconfigured `SecurityFilterChain` in an RS; RS on-call cannot directly fix AS database saturation. Correlation helps **route to the right team** and reduce duplicate pages.

## 6. Service Level Indicators (SLIs) must be defined before thresholds

An **SLI** must have a measurement source, unit, denominator, and “good” criteria.

Examples:

| SLI | Measurable definition | Used for |
| --- | --- | --- |
| **Introspection serving success** | RS introspection attempts with a valid RFC 7662 response / all eligible attempts | AS/RS integration availability |
| **Introspection p95/p99 latency** | Time from RS sending the request until a valid response is parsed, including network | Tail latency impact |
| **Verification unavailable rate** | RS authentication attempts without a trusted result due to AS/network/cache failure | User-visible auth dependency |
| **Token endpoint serving success** | Token endpoint requests handled properly per protocol by AS / eligible requests | Login/refresh availability |
| **Revocation propagation lag** | Time from AS revoke commit until the last RS stops accepting the token in the measurement set | Security staleness assurance |
| **AS replica visibility lag** | Lag between authoritative token state source and read replica | Stale active token risk |
| **Telemetry freshness** | Lag between the latest event/traces/metrics and current time | Detecting blind spots |

**Define the denominator transparently.** If the API success rate is computed over all Client requests, `invalid_grant` errors from users entering wrong credentials can drag the SLI down even though the AS is working properly. If you only count HTTP 2xx and exclude **protocol-correct OAuth 4xx**, you will mislabel proper protective behavior as an outage.

Distinguish:

- **Serving/transport SLI:** the AS handles the request completely per protocol, including inactive tokens and invalid credentials in the business sense.
- **RS usable-verification SLI:** an authorized RS caller receives an appropriate introspection response; `caller_rejected` is an outage for the RS even if the AS intentionally rejects according to policy.
- **Security-decision correctness:** not accepting inactive/wrong-audience tokens, not failing open — measured via tests/canaries, **not** inferred from HTTP success ratios.

## 7. Example SLOs for introspection by risk and load

**Example SLOs, not mandatory OAuth standards:**

```text
AS /introspect availability to trusted RS callers:
    99.95% successful protocol responses over 30 days

RS introspection latency:
    p99 < 250 ms in nominal load

RS verification_unavailable:
    < 0.05% of requests requiring fresh verification

Revocation propagation:
    no new RS authentication with revoked T after commit+5s
    under supported topology/failure model

Telemetry freshness:
    critical AS metrics delivered within 2 minutes
```

From 99.95% availability over 30 days, **the error budget is 0.05% × total eligible requests**. If traffic is uneven, **calculate by requests** instead of using a fixed outage minute budget for every hour; low-traffic risk also needs evaluation.

**Do not pick an SLO just because it looks good on a dashboard.** Set it based on security requirements, AS scaling capability, positive cache TTL, token expiration/revoke budget, customer requirements, and on-call capacity. For example, financial/healthcare systems may need a shorter revocation budget.

**Availability must not be traded off for fail-open.** When a token cannot be verified, the RS blocks access; user-visible errors may rise, but accepting unverified tokens to keep `200` responses is a security violation.

## 8. AS golden signals: traffic, errors, latency, saturation

**Traffic:** rate of introspection, token, refresh, and revoke requests by operation, RS client profile, and region. A QPS spike may be caused by a release, cache misses, a refresh storm, or an attack; increased QPS by itself is not yet an incident.

**Errors:** HTTP 429, 5xx, caller rejection, malformed AS response, dependency errors. Separate **expected protocol 4xx** from AS inability-to-serve errors.

**Latency:** p50/p95/p99 of AS handling and RS-observed round trip; compare against the **RS request deadline**. An AS p99 of 200 ms can still cause RS timeouts if the RS total deadline is 150 ms.

**Saturation:** AS worker/thread pool, event loop, CPU, heap/GC, DB connections, JDBC pool queue, database locks, Redis, HSM, network egress, authz policy dependency.

| Signal | Possible explanation | What the alert should do |
| --- | --- | --- |
| QPS up + cache misses up | Cache invalidation/reset or attack | Triage RS/AS simultaneously |
| p99 up + pool wait up | Pool full, queueing | Page if impact/threshold persists |
| 5xx up but token endpoint normal | Introspection path has an isolated error | Route to AS introspection owner |
| Caller 401 up right during secret rotation | Credential mismatch | Alert RS integration/on-call, do not log out users |
| `active:false` up, 5xx low | Client token state/expiry/revoke behavior | Investigate, do not page AS immediately |
| Cache hit rate high yet revoked tokens still accepted | Security stale positive | **Critical**, do not treat cache hit as “healthy” |

## 9. Alerts based on user impact and security invariants

A high-value alert typically has:

```text
WHEN:
  RS verification_unavailable exceeds error budget
  AND  AS /introspect unhealthy or a trusted dependency failing
  FOR  multi-window threshold

IMPACT:
  Users with cache misses cannot access protected APIs.

OWNER:
  AS serving on-call (with RS integration responders).

ACTION:
  Check introspection 5xx/timeout, DB pool, recent deploy/rotation.

SAFETY:
  Keep fail-closed. Never allow unverified tokens.
```

Besides availability incidents, there must be alerts for **security invariants**:

- A canary with a **revoked token** is still accepted by an RS beyond the revocation budget.
- An AS replica continues returning positive metadata contradicting revoke state after the policy deadline.
- An RS drops audience/issuer validation after a release, even when `active:true`.
- The invalidation stream stops and the positive cache TTL is insufficient to prevent stale grants.
- AS Client credentials are disabled or AS caller trust config is misconfigured.

**Rare but high-severity security alerts** may not need error-budget burn calculation when there is **direct evidence**. However, false positives must be minimized and synthetic credentials protected.

## 10. Error budget and burn-rate alerts: avoiding alerts on minor spikes

Assume an availability SLO of `99.95%` over 30 days:

```text
allowed error fraction = 1 - 0.9995 = 0.0005
observed error fraction = eligible_bad / eligible_total
burn rate = observed error fraction / 0.0005
```

Example:

```text
eligible calls in window  = 100,000
bad verification outcomes = 1,000
observed error fraction   = 0.01 (1%)
burn rate                 = 0.01 / 0.0005 = 20x
```

A 20x burn rate **consumes the error budget 20 times faster than the sustainable rate** while it persists. Use **multi-window**:

- **Short + long window:** e.g., both 5 minutes and 1 hour are bad to page quickly while reducing noise.
- **Longer windows:** e.g., 30 minutes and 6 hours for tickets/lower severity.
- **`for`:** ensures the expression stays true for a duration before firing, avoiding jitter.
- **Traffic floor:** only evaluate ratio alerts when there are enough samples; when there is no traffic, a **synthetic probe or missing-metrics alert** is needed.

**Burn thresholds like 14.4x, 6x, 3x, etc. are only examples from SRE literature**, not mandatory for an AS. They must be calculated for the exact SLO window, tested against historical data, and aligned with PagerDuty/on-call capacity.

## 11. Building a unified telemetry vocabulary between AS and RS

Proposed **application-instrumented custom metrics** — **not default Spring/Prometheus metric names**:

```text
oauth_rs_introspection_calls_total{
  resource_server, region,
  outcome="success_active|success_inactive|invalid_response|
           caller_rejected|rate_limited|server_error|
           connect_error|timeout|cancelled"
}

oauth_rs_introspection_duration_seconds_bucket{
  resource_server, region, outcome, le
}

oauth_rs_authentication_decisions_total{
  resource_server, outcome="accepted|invalid_token|
           issuer_mismatch|audience_mismatch|expired|
           verification_unavailable|sender_binding_failed"
}

oauth_as_http_requests_total{
  endpoint="introspection|token|revocation",
  region, result_class="success|expected_rejection|
           caller_rejected|rate_limited|server_error"
}
```

**`result_class` is purely a system-defined taxonomy.** Values for a request must be assigned **exactly one final outcome** so denominators/numerators do not double-count. When retrying multiple times, distinguish:

- **Physical attempt count:** each HTTP round trip to the AS.
- **Logical verification count:** each RS token verification need (which may include multiple retries).
- **Protected API request count:** Client-facing HTTP requests, which may not call the AS on a cache hit.

Do not mix these three denominators in one ratio. For example, one API request that retries introspection three times has **1 logical verification** and **3 physical attempts**; without caching, 100 user requests can generate more than 100 AS calls if retries are uncontrolled.

## 12. Label cardinality and data that must not go into metrics

Labels **should have a bounded number of values**:

| Safe to use | Avoid / do not put in labels |
| --- | --- |
| `service="orders-api"` | Raw opaque access token |
| `region="apac-1"` | Refresh token, DPoP proof |
| `endpoint="introspection"` | `sub`, email, session ID |
| `outcome="timeout"` | Full issuer URL sent by Client |
| `caller_profile="orders-rs"` if registry is small | Arbitrary `client_id` of millions of OAuth clients |
| `reason_class="db_pool_exhausted"` from an enum | Request ID, token fingerprint, `jti` |
| `grant_type="refresh_token"` | Dynamic tenant ID and URLs containing object IDs |

**Do not put `rawToken` into metric labels, logs, trace baggage, alert annotations, or exception messages.** An opaque token is a credential that can be replayed if it is a Bearer token. Even an HMAC fingerprint used to correlate events in a limited scope still has privacy/security impact; the HMAC key must be protected and retention/access restricted.

If the system truly needs per-tenant isolation health, **aggregate by tier/region** on permanent dashboards, while investigating a single tenant requires a dedicated workflow with appropriate access controls and sampling. Avoid labels that generate millions of time series, as they can **exhaust Prometheus/OTel collector resources right when the AS is overloaded**.

**A cardinality explosion itself is worth alerting on** via collector/TSDB health metrics, rather than trying to debug by turning on debug logs containing tokens.

## 13. Metrics at AS and RS must be measured on both ends

The AS metric `oauth_as_http_requests_total` measures requests **that reached the AS and were recorded**. The RS metric `oauth_rs_introspection_calls_total` measures attempts **sent by the RS**.

Discrepancies can have legitimate causes:

- RS times out at DNS/TCP before the AS receives the request.
- A gateway blocks with 429 before the AS application.
- An AS process crashes before flushing metrics.
- Retries cause one logical verification to emit multiple physical attempts.
- The RS uses cached introspection so there is no AS round trip.
- Scrape/collector drops data.

```mermaid
flowchart LR
    R[RS instrumentation: attempts, latency, outcomes] --> P[Metrics]
    R --> N[Network / gateway / TLS]
    N --> A[AS instrumentation: endpoint, parse, state lookup]
    A --> T[(Token state DB)]
    T --> D[DB saturation and lag metrics]
    A --> P
    D --> P
    P --> C[Correlation dashboard]
    C --> X[Alerts: symptom + probable cause]
```

**Do not use AS request rate alone to conclude there are no RS→AS errors.** When DNS or TLS fails before reaching the AS, the AS may see QPS drop while RS authentication failures surge.

A dashboard can include:

1. **RS logical verifications requiring freshness**.
2. **RS physical outbound introspection requests**, broken down by outcomes.
3. **AS inbound introspection requests** and HTTP statuses.
4. **AS token state DB read latency/pool wait**.
5. **RS protected request outcomes**, separating invalid tokens from dependency errors.

## 14. PromQL: unservable introspection ratio

Assume the application has instrumented the custom metric `oauth_rs_introspection_calls_total`, with each attempt having exactly one `outcome` and labels `resource_server` and `region`.

**Numerator:** outcomes that fail to return a valid introspection result to the RS:

```promql
sum by (resource_server, region) (
  rate(oauth_rs_introspection_calls_total{
    outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
  }[5m])
)
```

**Denominator:** all attempts:

```promql
sum by (resource_server, region) (
  rate(oauth_rs_introspection_calls_total[5m])
)
```

**Ratio:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_introspection_calls_total{
    outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
  }[5m])
)
/
clamp_min(
  sum by (resource_server, region) (
    rate(oauth_rs_introspection_calls_total[5m])
  ),
  1e-9
)
```

**Explanation:**

- Both `success_inactive` and `success_active` are **AS protocol-serving successes**, not dependency errors.
- `caller_rejected` is an **RS integration outage** even though the AS is right to reject a wrong caller credential.
- `cancelled` requires a policy decision: user disconnects may not count as AS errors; deadline-driven cancellations may be bad outcomes. Do not exclude all cancellations unconditionally if they hide timeouts.
- When **there is no traffic or the numerator series is absent**, the ratio may not produce a time series; separate **missing data** and **traffic floor** alerts are needed.
- `clamp_min` prevents division by zero on series that have a denominator; **it does not resurrect series that do not exist**.

Add a traffic floor to the alert, for example:

```promql
sum by (resource_server, region) (
  increase(oauth_rs_introspection_calls_total[5m])
) >= 100
```

This is an illustrative threshold, not suitable for every RS. For low-traffic APIs, use a **synthetic probe** or a longer window rather than having no mechanism to detect outages.

## 15. PromQL: p99 latency and histogram limitations

Assume AS/RS has instrumented the custom **classic Prometheus histogram** `oauth_rs_introspection_duration_seconds_bucket`, with labels `le`, `resource_server`, and `region`:

```promql
histogram_quantile(
  0.99,
  sum by (le, resource_server, region) (
    rate(oauth_rs_introspection_duration_seconds_bucket[5m])
  )
)
```

This is an **estimated p99 from histogram buckets**, not the exact percentile across every request. Quality depends on bucket boundaries, sample count, and latency differences across instances.

**Choose buckets with resolution around the SLO region**, e.g., 50 ms, 100 ms, 200 ms, 500 ms, 1 s, 2 s, 5 s. If the RS timeout is 300 ms while the histogram only has `1s` and `+Inf` buckets, distinguishing 250 ms from 900 ms is very poor.

Measure **end-to-end latency from RS to AS** and **AS server processing latency** separately:

```text
RS observed = HTTP connection acquire + DNS/TLS/connect
            + network + AS processing + response read + parse

AS processing = AS request handler + authn caller
              + token-state lookup + policy + serialization
```

Do not consider p99 healthy if **timed-out requests are excluded from the histogram**. A histogram of successful responses can look great while most requests are failing. Pair it with **error rates/timeout rates**.

## 16. Create meaningful recording rules and version the taxonomy

To avoid repeating expressions in PromQL dashboards and alerts, create **recording rules**. Example with custom metric `oauth_rs_introspection_calls_total`:

```yaml
groups:
  - name: oauth-introspection-recording
    interval: 30s
    rules:
      - record: oauth:introspection_attempts:rate5m
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total[5m])
          )
      - record: oauth:introspection_bad_attempts:rate5m
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total{
              outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
            }[5m])
          )
      - record: oauth:introspection_error_ratio:rate5m
        expr: |
          oauth:introspection_bad_attempts:rate5m
          /
          clamp_min(oauth:introspection_attempts:rate5m, 1e-9)
```

**Note:** This is illustrative Prometheus rules YAML; `oauth_rs_introspection_calls_total` must be instrumented first, and names/labels must match the actual exporter. If a metric is dropped or renamed, a recording rule can produce an **empty vector** without raising a clear error, so a **NoData/absent alert** is required.

The `outcome` taxonomy needs to **be versioned**. For instance, if `http_error` is renamed to `server_error` without updating the regex, the system can silently stop alerting. Verify with **rule unit tests** and **synthetic metric fixtures**.

## 17. Alertmanager: page on symptoms, ticket on causes

An intuitive configuration:

| Severity | Illustrative condition | Owner | Action |
| --- | --- | --- | --- |
| **Critical / page** | RS verification unavailable exceeds error budget or revoked-token canary is accepted | AS+RS incident commander | Investigate immediately, keep fail closed |
| **High / page** | AS introspection error rate remains high across multiple windows, with sufficient traffic | AS on-call | Check DB/pool/rollout/secret |
| **High / page** | Multiple RS caller credentials are rejected simultaneously | AS/IAM + RS owner | Check rotation/authz |
| **Warning / ticket** | AS p95 increases without user impact yet | AS performance owner | Capacity planning |
| **Warning** | `active:false` spikes unusually while AS success is stable | Identity/client owner | Check grant/revocation/Client |
| **Warning** | Invalidation consumer lag rises while still within TTL budget | AS/RS cache team | Check event pipeline |
| **Critical** | Critical telemetry target is absent during an incident | Observability/on-call | Restore independent observability |

**Not every high QPS or `active:false` increase should page.** On-call teams need **alert grouping**, deduplication, and inhibition when a parent incident exists. For example, if an AS state DB outage simultaneously causes 5xx, latency, and RS verification unavailable, **page one representative incident** while the remaining alerts provide context.

Routing should be by `team`/`service`/`severity` with bounded values; do not let a dynamic tenant/customer ID generate thousands of pages.

## 18. Alerting on AS 5xx, 429, and rate limiting

Three signals have different semantics:

- **AS 5xx:** server/dependency failed to process the request properly.
- **AS 429:** overload/throttling or quota protecting the AS; the RS must use bounded retry/backoff/jitter, not a retry storm.
- **AS HTTP 4xx caller rejection:** credential/config/client authorization issue, usually not fixed by automatic retries.

In a multi-RS system, alerts should distinguish:

| Pattern | Likelihood | Quick check |
| --- | --- | --- |
| 5xx rises region-wide | AS/DB/cache outage | AS errors, DB saturation, deploy |
| 429 only on orders-api | Orders cache flush, QPS spike, caller quota | RS miss rate, rate-limit policy |
| Caller 401 only on billing-api | Billing RS secret rotation mismatch | Secret version, caller identity |
| 5xx on token while introspection is healthy | Grant/token issuance path broken | Token endpoint, write DB pool |
| Introspection healthy, revoke event lag | State propagation path broken | Outbox, consumer lag, RS cache |

**AS returning 429 may be a safety mechanism against overload**, but from the users' perspective it can still prevent **the RS from verifying tokens**. Account for it in the appropriate serving impact SLI; do not convert 429 into `active:false`.

## 19. Alerting on HTTP 401/403 of the RS introspection caller

An RS typically authenticates to the AS introspection endpoint using a **client secret** or another Client authentication method per AS profile. A secret/IAM change can cause:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-caller-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_synthetic_T1
```

The AS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

This is a **caller rejection**, not proof that `T1` expired. A good alert records:

```text
oauth_rs_introspection_calls_total{
  resource_server="billing-api",
  region="apac-1",
  outcome="caller_rejected"
}
```

and attaches **secret version alias, last rotation event, caller profile**, without sending raw credentials.

**Distinguish 401 errors across the two hops:** RS→AS caller 401 and Client→RS Bearer 401 `invalid_token`. Using the same metric name `http_401_total` without context easily leads to misdiagnosed incidents. When rotating secrets, test **rollout/overlap supported by the AS** rather than assuming old and new secrets are valid simultaneously.

## 20. `active:false` spike: security signal or client bug?

Example:

```text
AS introspection HTTP success = 99.99%
AS active:false / valid responses:
   before deploy = 4%
   after deploy  = 36%
RS 401 invalid_token increases 8x.
AS CPU/DB latency nominal.
```

This is **not evidence of an AS availability outage**. Triage:

1. Is the Client sending **already-expired access tokens** due to broken refresh logic?
2. Did the AS **revoke grants** in bulk due to an approved security event?
3. Is the RS mistakenly sending a **refresh token** to introspection or a token meant for another API?
4. Are AS/RS clocks skewed, or has an AS replica not yet seen a newly issued token?
5. Did a release change `issuer/audience` routing or multi-tenant grants?
6. Is there an increase in fake token requests from bots?
7. Did token type hint or Client transport parsing change?

**There can be a warning-level “inactive ratio anomaly” alert** with a traffic floor/baseline, but do not page AS on-call with “AS down” when the server is serving properly. `active:false` alerts generally should not include `sub`/tokens to avoid exposing identities or credentials.

## 21. Alerting on token issuance, login, and refresh-token grants

The AS also serves **authorization/token issuance**, not just introspection. If the AS stops issuing new tokens, RSs may temporarily appear healthy due to caches and unexpired access tokens, then **fail simultaneously when tokens expire**.

A custom metric set:

```text
oauth_as_token_endpoint_requests_total{
  grant_type="authorization_code|refresh_token|client_credentials|...",
  result="issued|expected_rejection|invalid_client|
          invalid_grant|rate_limited|dependency_error|server_error"
}

oauth_as_token_endpoint_duration_seconds_bucket{
  grant_type, result, le
}

oauth_as_active_grant_estimate{region}
oauth_as_token_issuance_queue_depth{region}
```

**`invalid_grant` by itself is not an AS outage:** a refresh token may be expired, revoked, or reused under a rotation/replay-detection policy. However, a sharp rise in the `invalid_grant` ratio **after a Client rollout** is still worth investigating.

Example of a **Client refresh storm**:

```text
08:00  300 refresh attempts/s, 2% invalid_grant
08:03  BFF retry code mới deploy
08:04  8,000 refresh attempts/s, 22% invalid_grant
08:05  AS token endpoint p99 tăng, issuance success giảm
08:06  Login flow của người dùng mới cũng bị ảnh hưởng
```

Alerts should combine **refresh QPS anomaly, invalid_grant ratio, successful token issuance throughput, and AS saturation**. Do not log raw refresh tokens or the “last used token” in incident tickets.

## 22. Refresh-token rotation reuse: security alert needing context

An AS using refresh token rotation can detect when an **already-replaced refresh token is reused**. This can be:

- A Client issuing multiple concurrent refresh requests (missing single-flight).
- A refresh response succeeding at the AS but lost on the network; the Client retries with the old refresh token.
- An attacker having stolen the refresh token.
- A bug during rollout or duplicated session state across devices or regions.

Illustrative internal telemetry:

```text
oauth_as_refresh_reuse_detected_total{
  client_type="public|confidential",
  application_group="mobile|bff|service",
  response_class="family_revoked|flagged|other"
}
```

**Do not conclude every reuse event is an intentional intrusion.** Alerts can:

1. Prioritize when **reuse jumps many times above baseline**, especially across multiple sessions/Client profiles.
2. Page security if **additional signals** exist: legitimately processed geographic anomalies, compromised Client credentials, confirmed replay, or mass grant-family revocations.
3. Investigate **Client single-flight refresh**, retry timeouts, atomic token storage, and rotation grace policies before labeling it an attacker.
4. Keep the **AS security response policy intact**: do not disable replay detection just to reduce alerts.

**Repeated use of a Bearer access token across many API requests is normal** while it remains valid; do not use the refresh reuse metric to force-revoke every repeated Bearer access request.

## 23. Revocation: alert on propagation deadline, not just revoke request counts

Per RFC 7009, an HTTP 200 from the revocation endpoint **does not prove the token ever existed** and does not prove **all RSs have stopped accepting the token**. Monitor:

```text
AS:
  revoke requests accepted
  authoritative revoke commits
  outbox publication lag

RS:
  invalidation events applied
  cache active entries age/TTL
  last acceptance of confirmed revoked synthetic token
```

A safety indicator must be defined precisely:

```text
t_commit      = authoritative AS commit of revocation
t_last_accept = last observed RS NEW authentication using revoked T
lag           = max(0, t_last_accept - t_commit)
```

**Hypothetical SLO example:** No RS performs a new successful authentication with T after `t_commit + 5s` under the supported topology and failure model.

Do not alert merely when `revoke_requests_total` drops. Few revoke requests can be completely normal. Instead:

- **Critical:** a synthetic test with a revoked token **is still accepted by an RS after the deadline**, given sufficient evidence and a valid test fixture.
- **Warning:** AS outbox/invalidation lag rises close to the **TTL/revocation budget**.
- **High:** a region consistently fails to see the revoke state version or the consumer repeatedly errors.
- **Diagnostic:** count of revoked tokens (grants) increases, broken down by user-driven logout, security response, and Client retries.

**Do not use raw revoked tokens as probe identifiers in metric labels.** Isolate tests, use short-lived synthetic credentials, and rely on a trusted state source.

## 24. Alerting on revocation event outbox, cache invalidation, and races

An AS may commit a revocation and then **publish an event via a transactional outbox** to RS caches. Events can be delayed, disconnected, duplicated, or reordered.

```mermaid
sequenceDiagram
    autonumber
    participant A as AS authoritative state
    participant O as Transactional outbox
    participant Q as Durable event bus
    participant R as RS caching introspector
    participant M as Monitoring
    A->>A: Commit revoke T, state version 11
    A->>O: Insert outbox record in same transaction
    O->>Q: Publish revoke event
    Q-->>R: Invalidate T cache / tombstone
    R->>M: Cache invalidation applied and lag
    O->>M: Outbox backlog / oldest pending age
    Q->>M: Consumer lag / delivery failures
```

Useful **custom metrics**:

| Metric | Alert when |
| --- | --- |
| `oauth_as_outbox_oldest_pending_age_seconds` | Approaching/exceeding propagation budget |
| `oauth_as_revocation_events_pending` | Backlog grows without recovering |
| `oauth_rs_invalidation_consumer_lag_seconds` | RS has not applied events in time |
| `oauth_rs_invalidation_apply_failures_total` | Event processing fails |
| `oauth_rs_cache_stale_write_prevented_total` | Diagnoses revoke-vs-loader races; sudden spikes need investigation |
| `oauth_rs_cache_positive_ttl_seconds` (histogram aggregate) | TTL exceeds security policy |

**Tombstone/generation fencing** prevents an older `active:true` introspection response from arriving at the RS **after** invalidation has deleted the entry. Event `state_version` is an **illustrative internal schema**, not a mandatory RFC 7662 field.

If the system **uses only TTL without events**, do not create fake outbox alerts. Instead check the **TTL hard cap**, cache miss rate, and synthetic revocation SLO. Observability must match the **actual architecture**, without adding telemetry for nonexistent components.

## 25. AS read replicas and multi-region: alerting on stale state

An AS may place the authoritative token store in region A and a read replica in region B to serve introspection:

```mermaid
flowchart LR
    R1[RS Region A] --> A1[AS A]
    R2[RS Region B] --> A2[AS B]
    A1 --> D1[(Primary token state)]
    A2 --> D2[(Replica token state)]
    D1 -. replication lag .-> D2
    D1 --> X[Revoke commit]
    D2 --> M[Replica freshness telemetry]
    X --> M
    M --> P[Alert on freshness vs revoke budget]
```

**An AS read replica can return `active:true` for a token already revoked on primary** if it has not applied the new state yet. If the RS caches that positive snapshot, total staleness can approach:

```text
observed_revocation_staleness
  ≲ replication_visibility_lag
    + cache_remaining_ttl
    + transport/retry/invalidation delays
    + measurement uncertainty
```

This is an **estimate for assessment**, not a guaranteed mathematical bound. Achieving a hard bound requires designing the corresponding consistency, clock, and failure model.

**Important alerts:**

- Replica lag approaching/exceeding threshold while RS caching still relies on the replica.
- Replica loses connection to primary yet continues returning positive responses without freshness guarantees.
- Region failover shifts traffic to an AS with stale state.
- RSs querying the same token receive different active results across AS regions.
- Synthetic revoked-token probe is accepted past the deadline.

**If token validation requires immediate revocation, replica eventual consistency may not meet the requirement.** Alerts cannot fix consistency limitations; the architecture must change or a transparent staleness budget must be accepted.

## 26. DB, Redis, HSM, secret manager: alert on the true root-cause dependency

An AS may depend on:

- **Token/grant database:** token lookup, refresh/grant writes, revocation transactions.
- **Redis/cache:** session/grant metadata or rate limiter if used by the architecture.
- **Message bus/outbox:** revocation propagation.
- **HSM/KMS/secret manager:** cryptographic keys, client secrets, private keys/certificates per configuration.
- **Identity provider/federation:** login/consent flows.
- **Policy/consent service:** Client/subject/resource authorization metadata.

Dependency alerts should combine **resource saturation with service impact**:

| Dependency | Signals | Possible incident |
| --- | --- | --- |
| Database | Pool wait p99, connections exhausted, lock waits, deadlocks | Introspection/token endpoint slow |
| Redis | Timeout rate, eviction spike, replication delay | Unstable state/cache policy |
| Message bus | Oldest event age, consumer lag, DLQ | Slow revoke propagation |
| Secret manager | Read error, lease/rotation mismatch, permission denied | AS/RS caller auth broken |
| KMS/HSM | Signing/decryption operation failures | Token issuance or key operations broken |
| IdP/federation | Redirect/login callback errors | User login fails even while introspection is healthy |

**Do not page AS on-call just because CPU is 75% for 30 seconds**, if there is no service degradation or saturation leading to risk. Create a capacity warning alert instead, and reserve pages for **user-impact or security invariants**.

**Each dependency has an owner**, yet the incident responder needs to see the **causal path**. An AS 500 might be caused by the database connection pool; the alert should point to the DB latency/pool chart, not just a stack trace log.

## 27. TLS and secret rotation: distinguish certificate expiry from token expiry

There are at least three different “expirations”:

| Expiration | Subject | Proper response |
| --- | --- | --- |
| Access token `exp` | OAuth credential from AS | RS rejects expired token |
| TLS server certificate `NotAfter` | AS endpoint certificate | TLS verification fails if expired |
| RS introspection secret/credential rotation | RS→AS caller identity | Introspection caller may get 401 |

**Certificate expiry alerts** should fire **before the expiration date** per policy (e.g., 30/14/7 days), not only once TLS breaks. Check from the **RS network perspective**, not solely the certificate file deployed on the AS pod; gateway/mTLS termination may differ.

**RS caller credential alerts:**

- `caller_rejected` rate rises from a service/region.
- AS logs show a client auth failure for a **registered caller alias**, without revealing the secret.
- Auth config mismatch after rotation; Client secret versions out of sync.
- Secret-manager lease/permissions fail, preventing AS/RS from reading the credential.

**Rotation does not automatically revoke already-issued access tokens.** Do not conflate `RS introspection credential rotation` with `user access token revocation`.

### A safe procedure when alerted after secret rotation

1. Confirm the **target introspection URI** and trusted caller alias.
2. Check **version/rollout** between AS and RS, using dual-secret overlap only if the AS supports it.
3. Do not send secrets in alerts, traces, or tickets.
4. Check AS→RS HTTP status and test synthetic `active:true`/`active:false`.
5. Recover under the **fail-closed** principle; do not disable Client authentication at the AS just to reduce 401s.

## 28. Clock skew: detecting false expiry risks and overdue token acceptance

Opaque tokens often include `exp` in introspection metadata if provided by the AS–RS contract; the AS also uses its own clock to compute `active`.

```text
AS clock = 12:00:00
RS clock = 12:00:09
token exp= 12:00:06

AS kiểm tại 12:00:00 -> active
RS kiểm exp theo clock nhanh -> expired
```

Conversely, a **slow** RS clock can accept an expired positive cache entry if it relies solely on local time. Alerts:

- NTP/chrony/node clock offset exceeds policy.
- Unusual rate of AS–RS `active:true` with RS local `exp` already expired.
- Token issuance time/expiry skew mismatch rises after host/container migration.
- Replica server clock drift makes revoke event ordering unstable.

**Do not add a “5-minute grace period” to expiry** to reduce 401s without a security review. Leeway widens the token acceptance window and carries risk. Fix clock sync, timestamp units, and metadata parsing first; on `active:false` from a trusted AS, the RS must not ignore it merely because local `exp` is still in the future.

## 29. Security anomaly alerts: do not confuse “anomaly” with “attack”

The AS may observe:

- Many `invalid_client` errors from a newly deployed integration with wrong credentials.
- Introspection requests with unknown tokens spiking (possibly a bug or probing).
- Refresh-token family reuse increasing (race or token theft).
- `caller_rejected` spike after an IAM policy update.
- Revoke attempts from an OAuth Client lacking permission on another's token.
- Simultaneous `active:false` across access tokens after an admin security event.

A security alert needs **low-PII context** and must **avoid inferring identity/perpetrator**:

```json
{
  "event_type": "as_introspection_caller_rejected",
  "timestamp": "2027-01-01T12:00:00Z",
  "as_region": "apac-1",
  "caller_profile": "orders-rs",
  "reason_class": "client_authentication_failed",
  "request_id": "req-8c1b",
  "decision": "DENY"
}
```

This is an **illustrative application audit schema**, not an RFC standard. If Client/subject-specific activity needs investigation, use a **protected audit store** with scoped access, retention, and legal/privacy policy; **do not put subject/email/token into Prometheus labels**.

**Correlation is explanatory but does not always prove cause.** A surge in invalid tokens is not enough to conclude brute-force, and many caller 401s are not enough to conclude a leaked secret.

## 30. Tenant and Client isolation: one AS serving multiple customers

A multi-tenant AS may serve:

```text
Tenant Acme -> Client acme-web -> orders-api
Tenant Beta -> Client beta-bff -> orders-api
Tenant Gamma -> Client gamma-batch -> billing-api
```

Alerts must prevent two mistakes:

1. **Missing an outage affecting only one tenant/RS profile** while AS-wide aggregate metrics look healthy.
2. **Creating too many time series/alerts** when labels include all tenants/Clients/users.

Solution:

- Monitor **fixed registered RS caller profiles**, **regions**, and **service tiers** with bounded cardinality.
- Run synthetic canaries for **representatives of high-risk policy/trust profiles**.
- Perform per-tenant triage via **restricted logs** or controlled queries, not default public dashboards.
- Verify **audience/issuer/tenant resource policies** via canaries or integration tests; do not infer from AS 2xx rates.
- Ensure caller profile `orders-rs` cannot see token metadata belonging to another resource when policy forbids it.

**An `active:true` token does not grant the RS permission to read every tenant.** Monitoring the AS can verify token state/metadata disclosure; **object-level authorization** still belongs to the RS/application. Therefore security tests and telemetry at both layers are required.

## 31. Distributed tracing from RS to AS: trace the same request without containing tokens

A protected API request has multiple spans:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant I as RS introspection HTTP client
    participant A as Authorization Server
    participant D as AS token database
    C->>R: GET /orders/42 Bearer T
    R->>R: Extract token / cache lookup
    R->>I: On cache miss call introspection
    I->>A: POST /introspect trace context
    A->>A: Authenticate RS caller
    A->>D: Token state lookup
    D-->>A: Active/state outcome
    A-->>I: RFC7662 response
    I-->>R: Validated principal / typed error
    R-->>C: API response after authorization
```

**Safe span attributes per allowlist:**

| Span | Example attributes | Do not record |
| --- | --- | --- |
| RS inbound | `service.name`, HTTP method, matched route, status class | Raw URL query containing token, cookie, Authorization |
| RS cache | hit/miss, cache policy version, latency | Raw cache key if key carries token/HMAC |
| RS outbound introspection | trusted AS alias, outcome, duration, retry attempt | `token` form value, Basic secret |
| AS inbound | endpoint, caller-profile alias, status class | Raw credential, token string |
| AS token lookup | state class, DB operation, latency | Full token-state row, subject PII |
| RS authorization | policy ID/version, decision class | Object payload, arbitrary tenant/user identifiers |

**Trace context such as `traceparent` is not authentication by itself**; it only correlates spans. The AS must still verify **RS caller credentials**, and must not trust `X-User-ID`/`tenant_id` from Client-supplied trace baggage.

**Trace sampling can drop rare errors.** For security-critical outcomes like revoke-stale detection, use an independent **metric counter/audit event** or governed tail sampling; do not rely solely on a few sampled traces.

## 32. Structured logs: schema, redaction, and retention

Example of an allowed **AS introspection dependency error** record:

```json
{
  "time": "2027-01-01T12:00:00Z",
  "service": "orders-api",
  "event": "oauth_introspection_failed",
  "trusted_as_alias": "primary-as",
  "region": "apac-1",
  "caller_profile": "orders-rs",
  "outcome": "timeout",
  "duration_ms": 900,
  "retry_attempts": 1,
  "request_id": "req-test-61",
  "trace_id": "trace-synthetic-17",
  "decision": "FAIL_CLOSED"
}
```

Do not log:

```text
Authorization: Bearer <raw_token>
Authorization: Basic <rs_client_secret>
refresh_token=<raw_refresh_token>
DPoP: <signed_proof>
introspection POST body: token=<raw_token>
full request URL with ?access_token=...
sub/email/phone/tenant/object payload without explicit need
private key or KMS/HSM secrets
```

**Redaction must be applied in multiple places:** application HTTP client logging, reverse proxy access/error logs, distributed tracing instrumentation, exceptions, APM agents, SIEM forwarders, heap dumps, and CI artifacts.

```text
Minimum incident log record:
  who in infrastructure? trusted AS/RS service alias
  what happened?   bounded enum outcome
  where?           region and endpoint ID
  when?            UTC timestamp
  correlation?     request ID/trace ID with access controls
  policy?          version or rule ID
  secret?          NEVER
```

**Retention** follows privacy/compliance policy; permission to read security audit logs should not be granted by default to every developer. Even though HMAC fingerprints do not expose raw tokens, they are still **linkable**; use them only when truly needed and with purpose/retention protections.

## 33. Spring Boot / Micrometer: measure in the right place, avoid double-counting

With **Spring Boot 3.x / Spring Security 6.x**, **Micrometer** can be used to instrument:

- HTTP server requests of the AS and RS.
- HTTP client calls from RS to AS (with trusted route, without attaching raw tokens).
- Caching introspector: hit/miss, load latency, and selected outcome.
- RS authentication and authorization decisions by bounded classes.
- AS dependency pools/DB/queues; these metrics only appear when the corresponding library/instrumentation is enabled.

Illustrative Gradle dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Spring Boot can expose `/actuator/prometheus` **when configured and authorized**. Do not expose all Actuator endpoints publicly:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
```

**Examples do not replace monitoring endpoint access policies:** protect with private network/mTLS, gateway/IAM, or an appropriate mechanism; do not include passwords/secrets/token values in health details.

### At which layer to instrument?

When wrapping `OpaqueTokenIntrospector`:

```text
BearerTokenAuthenticationFilter
  -> AuthenticationManager
    -> metrics/caching introspector
       -> trusted HTTP introspector
          -> AS RFC7662 endpoint
```

Record **physical call results at the HTTP adapter** and **logical authentication results at RS policy**. If both the adapter and decorator increment `oauth_rs_introspection_calls_total`, ratios will double-count. Name metrics/operations distinctly.

Do not pass raw opaque tokens to `MeterRegistry.counter(..., "token", token)`. Only use outcome enums:

```java
// Pseudocode: counter name and bounded tag are application-specific.
registry.counter(
    "oauth_rs_introspection_calls",
    "resource_server", "orders-api",
    "outcome", "timeout")
    .increment();
```

**Micrometer Prometheus naming/`_total` suffixes depend on the meter type/exporter**; verify the actual metric name at `/actuator/prometheus` instead of assuming the Java counter name is exported verbatim.

## 34. Prometheus alert rules: multi-window SLO and caller rejection

Assume **recording rules** for 5m/1h and the custom metric have been created first. Illustrative example:

```yaml
groups:
  - name: oauth-as-slo-recording
    interval: 30s
    rules:
      - record: oauth:introspection_error_ratio:5m
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total{
              outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
            }[5m])
          )
          /
          clamp_min(
            sum by (resource_server, region) (
              rate(oauth_rs_introspection_calls_total[5m])
            ),
            1e-9
          )
      - record: oauth:introspection_error_ratio:1h
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total{
              outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
            }[1h])
          )
          /
          clamp_min(
            sum by (resource_server, region) (
              rate(oauth_rs_introspection_calls_total[1h])
            ),
            1e-9
          )

  - name: oauth-as-slo-alerts
    interval: 30s
    rules:
      - alert: OauthIntrospectionHighBurn
        expr: |
          (
            oauth:introspection_error_ratio:5m > 14.4 * 0.0005
          )
          and on (resource_server, region)
          (
            oauth:introspection_error_ratio:1h > 14.4 * 0.0005
          )
          and on (resource_server, region)
          (
            sum by (resource_server, region) (
              increase(oauth_rs_introspection_calls_total[5m])
            ) >= 100
          )
        for: 2m
        labels:
          severity: critical
          team: identity-platform
        annotations:
          summary: "Opaque token introspection error budget burn"
          description: "RS introspection error ratio elevated; verify AS/RS caller and cache state. Keep fail closed."

      - alert: OauthIntrospectionCallerRejected
        expr: |
          sum by (resource_server, region) (
            increase(oauth_rs_introspection_calls_total{
              outcome="caller_rejected"
            }[5m])
          ) >= 5
        for: 2m
        labels:
          severity: high
          team: identity-platform
        annotations:
          summary: "RS introspection caller authentication rejected"
          description: "Check AS caller policy and secret rotation; this does not prove user token expiry."

      - alert: AuthorizationServerScrapeFailed
        expr: |
          up{job="authorization-server"} == 0
          or absent(up{job="authorization-server"})
        for: 3m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Authorization Server telemetry endpoint unavailable"
          description: "Verify scrape/collector; do not assume AS itself is down from scrape failure alone."
```

**Read carefully before applying:**

1. `0.0005` corresponds to a **99.95% availability SLO**, while `14.4` is an **illustrative burn threshold**.
2. `for: 2m` and 5m/1h must be tuned to AS traffic, release frequency, alert latency, and on-call workload.
3. `oauth_rs_introspection_calls_total` **is not auto-generated by Spring**; it must be instrumented and its series verified.
4. When bad outcomes are completely absent, the PromQL numerator may **not produce a vector**. That is normal in a good state, but a telemetry health check is required; do not assume “NoData = healthy”.
5. A failed `up` scrape is not enough to prove the AS process died; it could be a network error reaching the exporter. Correlate with synthetic HTTP probes/RS symptoms.
6. An increase in `caller_rejected` may be a misconfiguration in a single RS, so **team routing** should send it to AS/IAM and the relevant RS owner rather than a single generic pager.
7. Metric labels/grouping must match the actual deployment and **Prometheus rule lint/unit tests**; the snippet has not been run in the learner's environment.

**Do not alert on a single `active:false` using the HighBurn rule** because it is a legitimate protocol response and is already excluded from the bad numerator.

## 35. Alert routing, deduplication, and notification payload

Conceptual Alertmanager configuration example, containing no real destinations:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, team, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="identity-platform"
      receiver: identity-oncall
    - matchers:
        - team="observability"
      receiver: observability-oncall

receivers:
  - name: default-oncall
    webhook_configs:
      - url: https://oncall.example.test/webhooks/default
  - name: identity-oncall
    webhook_configs:
      - url: https://oncall.example.test/webhooks/identity
  - name: observability-oncall
    webhook_configs:
      - url: https://oncall.example.test/webhooks/observability
```

**The URLs above are test environment placeholders**, not active webhooks. In production, endpoint/webhook credentials are secrets; protect notification channels, IAM, TLS, and source verification.

A notification should include:

```text
Alert: OauthIntrospectionHighBurn
Severity: critical
Affected RS: orders-api
Region: apac-1
Observed SLI: 1.2% bad introspection (window 5m)
SLO: 99.95%, burn threshold 14.4x
First observed: request time (UTC)
Suggested checks: RS caller errors, AS p99/5xx, DB pool, recent deployment
Safety: no fail-open; do not log token or RS secret
Runbook: approved internal link to AS serving incident procedure
```

**Do not put raw tokens, PII, RS client credentials, URLs containing `access_token`, or full stack traces into alert annotations.** `region` and `resource_server` are bounded infrastructure attributes; do not use dynamic user/tenant IDs in `group_by`.

**Deduplication** by symptom incident (verification unavailable) and inhibition of dependent alerts can reduce noise, but **do not suppress a security-critical revoked-token accepted alert** merely because the AS is having an outage.

## 36. Testing alerts with synthetic probes, fault injection, and rule tests

An alert rule **has no operational value** if it is only written in YAML without ever proving **trigger, routing, and reset** during simulated incidents. Test at least three layers:

**Layer A — Prometheus expression/unit tests**

- Counter `oauth_rs_introspection_calls_total` with 1% bad over 5m and 1h must exceed the threshold.
- 0% bad with a large `success_inactive` **must not trigger an AS outage**.
- High bad ratio with only 2 requests **must not page** if the traffic floor is 100/5m.
- Once the bad ratio drops back below threshold, it must **resolve after the configured `for`/evaluation interval**.
- Scrape target absent/down produces a **telemetry alert**, not automatically assuming an AS outage.
- Renaming an outcome/label must cause tests to FAIL or prompt rule updates, rather than silently dropping the numerator.

**Layer B — HTTP/AS synthetic probes**

- Test an authorized RS caller invoking AS `/introspect` with a **synthetic active token**.
- Test a **synthetic inactive/revoked token** returning `active:false` per AS policy.
- Test the token endpoint grant using a **test-only Client** authorized in the AS sandbox.
- Synthetic revocation test verifying **AS commit→RS last-accept** within SLO.
- Do not let canaries appear as real users in security alerts or be counted in **login conversion metrics** without classifying test traffic.

**Layer C — fault injection**

```text
Injection: RS caller secret sai
Expected: caller_rejected increases
Alert: OauthIntrospectionCallerRejected fires
Safety: RS denies access, does NOT accept invalid token

Injection: AS DB pool exhausted
Expected: AS p99 + timeout/server_error increases
Alert: HighBurn plus DB saturation correlation
Safety: no cache stale beyond policy

Injection: revoked-token RS cache stale past deadline
Expected: synthetic revocation SLO probe fails
Alert: security-critical to AS/RS owners
Safety: do not suppress due to AS outage
```

**Do not run destructive fault injection against production AS** without an approved process; use a production-like staging environment, synthetic identities, and clear scope. For approved production canaries, restrict frequency, permissions, and test cleanup.

## 37. Matrix of 60 Authorization Server alerting scenarios

| ID | Scenario | Expected alert/decision |
| --- | --- | --- |
| AL01 | RFC 7662 `active:true`, HTTP 200 | Not an AS outage |
| AL02 | RFC 7662 `active:false`, HTTP 200 | Do not count as bad serving; only monitor inactive trend |
| AL03 | RFC 7662 HTTP 200 missing `active` | `invalid_response`, fail closed, contract alert |
| AL04 | `active` as string `"true"` | Invalid response, do not auto-coerce |
| AL05 | AS HTTP 500 introspection | `server_error`, burn budget |
| AL06 | AS HTTP 503 introspection | `server_error`, AS dependency triage |
| AL07 | AS HTTP 429 | Rate-limit outcome, bounded retry |
| AL08 | RS→AS connect timeout | `connect_error`, network/AS check |
| AL09 | RS→AS read timeout | `timeout`, tail latency check |
| AL10 | AS slow drip below per-chunk read timeout | Total deadline test, do not hang indefinitely |
| AL11 | TLS verification failure | `connect_error`/TLS class; do not disable TLS |
| AL12 | AS HTTP 401 due to RS caller secret | `caller_rejected`, IAM/secret rotation alert |
| AL13 | AS HTTP 403 due to caller policy | Caller authorization alert, not user expired |
| AL14 | Normal RS protected API `401 invalid_token` | Do not automatically treat as AS down |
| AL15 | RS `401` spike due to mis-mapped AS timeout | Detect exception mapping via RS+AS metrics |
| AL16 | RS active token lacking scope → 403 | No AS availability alert |
| AL17 | RS tenant/object authorization 403/404 | Per application policy, not an AS latency alert |
| AL18 | AS 200 `active:true` but wrong audience | RS policy rejects, security indicator |
| AL19 | AS `active:true` but expired `exp` | Contract/clock anomaly |
| AL20 | AS `active:false` rises during mass logout | Expected behavior if approved; do not page AS |
| AL21 | AS `active:false` rises after Client bug | Warning to identity/client team |
| AL22 | Normal token endpoint `invalid_grant` | Do not equate with AS outage |
| AL23 | Refresh-token reuse spike after mobile deploy | Investigate single-flight/rotation, do not assume attacker |
| AL24 | Token issuance 5xx increases | AS token-serving alert |
| AL25 | Client authentication `invalid_client` spike | Credential/config/security anomaly |
| AL26 | Confidential Client secret rotation mismatch | Caller/Client-specific alert |
| AL27 | Grant issuance latency rises when DB write pool is full | Alert impact + root cause |
| AL28 | Revocation endpoint 200 for unknown token | Do not report “revoke failed” |
| AL29 | AS revoke commit yet RS stale accepts T | Critical if exceeding SLO |
| AL30 | Revocation outbox oldest pending age increases | Invalidation warning/high |
| AL31 | Event consumer lag exceeds revoke budget | High/security risk |
| AL32 | Duplicate invalidation event | No double-apply error; do not spam alerts |
| AL33 | Out-of-order invalidation versions | Do not roll back state; telemetry version conflict |
| AL34 | Late active introspection response after revoke event | Fencing/tombstone test + critical if stale accept |
| AL35 | Positive cache TTL greater than `exp` | Security policy alert/test fail |
| AL36 | Cached `active:true` after revoke but within budget | Measure staleness; do not automatically treat as violation |
| AL37 | Cache expired + AS timeout → RS fail closed | Verification unavailable; no fail-open |
| AL38 | RS chooses stale positive because “AS down” | Critical security invariant failure |
| AL39 | AS region B replica lag increases | Regional freshness alert |
| AL40 | Primary partitioned and replica still returns stale state | Security deadline test |
| AL41 | AS fails over to a replica that has not caught up | Consistency/on-call alert |
| AL42 | One RS caller outage while AS global metric looks healthy | RS-scoped metric/alert must detect it |
| AL43 | Multiple RSs timing out while AS metrics are missing | Detect RS impact and telemetry blind spot |
| AL44 | AS p99 high yet timed-out requests excluded from histogram | Alert on errors + latency, not p99-only |
| AL45 | AS low traffic with insufficient samples for ratio alert | Synthetic probe/missing-data check |
| AL46 | AS high QPS yet errors and latency normal | Capacity warning, not automatically critical |
| AL47 | DB pool connections exhausted | Dependency correlation alert |
| AL48 | Redis eviction/miss spikes | Cache/stability investigation |
| AL49 | HSM/KMS failure affects token issuance | Token endpoint serving incident |
| AL50 | AS TLS certificate nearing expiration | Advance expiry warning, do not confuse with token `exp` |
| AL51 | AS node clock significantly skewed | Clock-skew risk alert |
| AL52 | One region using an old CA trust bundle | Region-specific TLS alert |
| AL53 | DPoP proof replay spikes | Sender-proof security event, do not conclude token revoked |
| AL54 | mTLS sender cert mismatch spike | Sender-binding alert, not AS DB outage |
| AL55 | RS token authorization bypass due to bad filter chain | Security canary/test alert |
| AL56 | Instrumentation sends raw token into metric label | Privacy/security gate FAIL |
| AL57 | Prometheus series cardinality spikes sharply | Observability saturation alert |
| AL58 | Outcome taxonomy changed without updating PromQL | Rule test FAIL |
| AL59 | Alert fires yet webhook/pager unreachable | Notification delivery health alert |
| AL60 | AS recovered yet alert does not resolve | Query/staleness/`for`/routing regression test |

**Do not run all 60 cases in a single unit test.** Use Prometheus rule tests, HTTP AS stubs, Spring integration tests, chaos/fault injection, and runbook drills within the appropriate scope. For unimplemented features (DPoP, multi-region, outbox), mark **NOT APPLICABLE** rather than fabricating telemetry.

## 38. Case study: “AS down” when the root cause is introspection secret rotation

### 38.1. Background

Suppose:

```text
Resource Servers:
  orders-api   -> caller alias orders-rs
  billing-api  -> caller alias billing-rs

Authorization Server:
  auth.example.test

RS positive introspection cache:
  max 2s, cap by exp and revocation budget

AS SLO:
  99.95% introspection serving success/30 days
```

There is a plan to rotate RS introspection Client secrets. The AS rollout **stops accepting the old version of the orders-rs credential**, while some orders pods have not loaded the new secret yet.

### 38.2. Observed data

```text
09:00  orders RS cache hit 78%, AS caller_rejected <0.1%
09:02  AS secret policy deployed
09:03  orders RS caller_rejected 70% of physical AS calls
09:04  orders API verification_unavailable rises
09:05  billing RS still healthy
09:06  AS global CPU/DB p99 nominal; AS endpoint still responds HTTP 401
```

A mistaken responder might see the 401 spike and conclude **user access tokens expired/revoked**, then force all users to refresh/re-login. However:

- The AS is **not** necessarily down: it is rejecting **RS caller credentials**.
- User token `active` status **has not been checked** in those AS 401 responses.
- Billing is unaffected, suggesting a **caller-specific rollout mismatch**.
- Orders API may still let cached positives pass during the short TTL, then errors rise as caches expire.

### 38.3. A good alert must route by service and cause

```text
Alert:
  OauthIntrospectionCallerRejected
Affected:
  orders-api, apac-1
Evidence:
  RS→AS HTTP 401 caller auth; AS global 5xx low
Probable dependency:
  client credential version mismatch
Action:
  verify rollout state and AS accepted credential versions
Safety:
  never bypass AS caller auth; keep RS fail closed
```

**Do not send secrets in alerts.** Only send alias/version metadata with IAM controls. Depending on AS policy, you can roll back the credential rollout or complete the RS secret update via a **controlled administrative path**; do not add an easily guessable default credential.

### 38.4. Contrast case study: AS DB genuinely overloaded

Another day, the AS database pool is full:

```text
orders + billing both: timeouts/5xx
AS processing p99: 5s
DB pool pending: high
OAuth token endpoint issued/s: drops
AS caller_rejected: near baseline
```

In this case, page **AS serving on-call** and follow the DB/connection pool runbook. Both incidents cause **Client-facing protected API failures**, yet they require different responder teams and mitigation actions.

### 38.5. Evidence of remediation

After deploying the fix:

1. Orders RS caller authentication success returns to baseline.
2. AS HTTP introspection returns **`active:true` for a synthetic active token**, and **`active:false` for a synthetic revoked token**.
3. Orders protected API allows active tokens with the right scope/owner; revoked tokens remain blocked.
4. Caches do not accept expired/revoked tokens past the TTL budget.
5. AS token/refresh endpoints preserve proper error semantics; Clients no longer hit a refresh-loop.
6. The `caller_rejected` alert resolves, metrics/traces continue recording, and no raw tokens are present.

**“401s went down” alone is not enough** if the team fixed it by **disabling introspection authentication or switching to `permitAll`**. Remediation must preserve security invariants.

## 39. Runbooks, production checklist, and 40 anti-patterns

### 39.1. Runbook when `OauthIntrospectionHighBurn` fires

**Goal:** identify **which RS is affected, whether the AS is serving requests, and whether the cause lies in caller auth/network/AS dependencies or token state**, then recover **without failing open**.

**Step 1 — Confirm the alert and impact:**

1. Read `resource_server`, `region`, SLI window, bad outcomes, and traffic floor; avoid paging based on 2 requests.
2. Compare **RS verification_unavailable** against protected API 5xx/latency; separate invalid tokens and policy-correct business 403s.
3. Check whether the alert reflects **fresh metrics** or a Prometheus target scrape loss/collector lag.
4. Correlate with **deployment/secret rotation timestamps**, AS endpoint changes, and DNS/TLS updates.
5. Compare AS HTTP `/introspect` inbound traffic/5xx/p99 against RS physical attempts to see mismatches before reaching the AS.

**Step 2 — Triage:**

6. `caller_rejected` rises → check RS caller secret/authz/AS IAM policy; do not reset user tokens.
7. `timeout`/`server_error` rises across multiple RSs → AS serving/DB pool/network overload.
8. AS has no errors while RS `connect_error` rises → RS ingress/DNS/TLS/truststore or network policy.
9. `success_inactive` rises while AS serving is normal → token issuance/refresh/revocation/clock/Client bug; do not assume the AS is down.
10. Token endpoint/refresh grants are also slow → examine shared AS dependencies/refresh storms.

**Step 3 — Contain safely:**

11. Stay **fail-closed** when no trusted token validation is available.
12. Do not extend `active:true` cache TTL beyond `exp` or the revocation budget just to keep 200 responses.
13. Do not disable TLS verification, RS introspection caller authentication, or issuer/audience checks.
14. If the AS is overloaded, curb excessive retries and enable appropriate bounded backoff/jitter/bulkheads; preserve proper client-facing error semantics.
15. If a caller secret rollout failed, fix it via the secret manager/approved rollback; **do not paste secrets in chat/tickets**.

**Step 4 — Verify recovery:**

16. A synthetic active token for an authorized RS caller returns `active:true`.
17. A synthetic revoked token returns `active:false` and the RS protected request is blocked within SLO.
18. AS token issuance/refresh endpoints stop showing unexpected error spikes while still handling invalid grants properly.
19. Observe p95/p99 and error-budget burn dropping and alerts staying resolved for at least the approved window.
20. Close the incident with **root cause, blast radius, regression/fault tests, telemetry gaps, and runbook updates**.

### 39.2. Runbook when a revoked token is still accepted by an RS

This is a **security-critical incident**; do not wait for SLO burn if credible evidence exists.

1. Verify the synthetic/test token or evidence that AS authoritative state is **already revoked**; do not paste raw tokens.
2. Confirm the AS **commit timestamp** and revocation policy (token-only, grant-wide, refresh family).
3. Distinguish requests that started authentication **before commit** from new authentications **after the deadline**.
4. Check whether AS replicas are still returning `active:true` due to lag/partition.
5. Check RS cache TTL, `expireAfterAccess`, stale-if-error, and in-flight loaders after invalidation.
6. Check the event outbox, consumer lag, and tombstone/fencing generation.
7. Identify **which pods/regions still accept**; one instance denying does not prove every instance denies.
8. You may invalidate scoped cache namespaces or enforce trusted online validation per the approved remediation plan; do not allow bypass during an outage.
9. Re-measure AS commit→last accept and write a deterministic regression test for the failure mode.
10. Review the scope of accessed data, audit logs, privacy/compliance, and incident reporting per procedure.

**If the system lacks an online AS or strong enough state freshness to satisfy immediate revocation**, **re-evaluate the architecture or SLO**; continuous alerts cannot solve an impossible guarantee.

### 39.3. Checklist before enabling AS alerts

| Question | PASS evidence |
| --- | --- |
| Are outcomes clearly defined and mutually exclusive? | Telemetry taxonomy contract tests |
| Are AS and RS physical/logical attempts separated? | Trace/test fixture |
| Is `active:false` counted as protocol success? | Rule tests |
| Is `caller_rejected` separated from user `invalid_token`? | Cross-channel auth failure tests |
| Are the SLI numerator/denominator accurate? | Synthetic Prometheus counter series |
| Do SLO/error budgets have an owner? | Approved SLO document |
| Do thresholds have a traffic floor? | Low/high traffic replay tests |
| Does the p99 histogram have buckets near the request deadline? | Exported histogram inspection |
| Do AS timeouts/429/5xx all appear in error rates? | Fault injection |
| Does AS caller secret rollover have its own alert? | Secret rotation drill |
| Do AS token/refresh endpoints have serving alerts? | Grant error classification tests |
| Is revocation lag measured from authoritative commit? | Revoke→RS canary |
| Is positive cache TTL ≤ exp and revoke budget? | Fake Clock/cache test |
| Does AS replica lag have a visibility alert? | Multi-region consistency tests |
| Do outbox/consumer lags have SLO alerts if events are used? | Queue fault injection |
| Do AS DB pool, KMS/HSM, and TLS lifecycle have owners? | Dependency runbooks |
| Is clock drift/NTP monitored? | Time synchronization checks |
| Are metrics free of tokens/`sub`/Client secrets? | CI regex + manual security review |
| Do logs/traces apply redaction at HTTP client/gateway? | Synthetic leakage tests |
| Does the dashboard distinguish AS 200 `active:false`? | Sample data review |
| Have alert rule lint/unit tests been run? | CI validation outcome |
| Does Alertmanager route to the right team securely? | Test notification/inhibition |
| Does pager/webhook delivery have a health signal? | Delivery failure drill |
| Are synthetic canaries safe and cleaned up? | Test-only IAM/retention controls |
| Does the runbook provide a path to stay fail-closed? | Security sign-off |
| Has missing telemetry data been tested? | Collector/scrape outage test |
| Tested one RS profile failing while AS global is healthy? | Per-RS test |
| Tested a region-wide AS backend outage? | Multi-RS symptom correlation |
| Are coverage scope and untested items reported? | Release checklist |

**The checklist is a quality gate, not a gut-feel tick-box.** Each criterion should have an alert rule ID, dashboard, test ID, owner, and real evidence in the release review.

### 39.4. Misconceptions and anti-patterns to eliminate

1. **“AS `/introspect` HTTP 200 always means the token is active.”** False: it can be `active:false`.
2. **“`active:false` definitely means the AS is broken.”** False: revoked/expired/unknown/Caller disclosure.
3. **“AS HTTP 401 means the user access token expired.”** False if RS introspection caller credentials were rejected.
4. **“An RS 401 spike is always caused by the Authorization Server.”** It can be Client bugs, clock skew, Bearer resolver, or RS filter config.
5. **“HTTP 403 is due to an expired token.”** Usually authenticated but lacking permissions; must be classified properly.
6. **“Reducing 401s with `permitAll` is a valid recovery.”** Fail-open, a security violation.
7. **“Caching `active:true` indefinitely when the AS is down helps availability.”** Risk of accepting expired/revoked tokens.
8. **“An HMAC cache key proves the token is still active.”** No: it only reduces raw key exposure.
9. **“A high cache hit ratio means revocation is safe.”** No: caches can be stale.
10. **“Low AS p99 proves there are no timeouts.”** Not if the histogram excludes timed-out requests.
11. **“Low AS CPU proves RS→AS is healthy.”** Not if DNS/TLS failures occur before reaching the AS.
12. **“Unchanged AS incoming QPS means RS retries are not increasing.”** Not if a gateway or network blocks them.
13. **“All OAuth 4xx responses are AS server errors.”** No: expected `invalid_grant`/`invalid_client` can conform to the contract.
14. **“`invalid_grant` is always caused by a hacker.”** It can be an expired/revoked refresh token or a rotation race.
15. **“Refresh token reuse always proves an attacker.”** No: retries/concurrency/lost responses.
16. **“Repeated use of a Bearer access token is refresh-token reuse.”** No.
17. **“Revoke HTTP 200 means all Resource Servers stop accepting immediately.”** No: cache/replica lag.
18. **“Measuring revoke lag from the Client HTTP response is always accurate.”** Authoritative commit time is required.
19. **“One pod rejecting the token proves the whole region is safe.”** No.
20. **“An eventually consistent AS replica automatically satisfies immediate revocation.”** Not without a freshness bound.
21. **“Invalidation events are never lost, duplicated, or reordered.”** No: idempotency/recovery tests are required.
22. **“Once a cache entry is deleted, an old loader can never write it back.”** Not without fencing.
23. **“Introspection metric labels should include the raw token for debugging.”** Credential exfiltration risk.
24. **“`sub`/email makes metrics more useful.”** High cardinality/privacy risk.
25. **“Trace baggage from the Client is trusted tenant context.”** No: trace correlation is not authentication.
26. **“An allowed CORS Origin means the token is valid.”** No: browser policy differs from authorization.
27. **“A valid DPoP proof means a revoked token is allowed.”** No.
28. **“A valid mTLS client cert allows skipping the `active` check.”** No.
29. **“TLS server cert expiry is OAuth access token expiry.”** They are two separate lifecycles.
30. **“Secret rotation automatically revokes already-issued user access tokens.”** Not by default.
31. **“Error rates do not need a denominator or traffic floor.”** Low traffic causes noisy alerts.
32. **“Zero AS 5xx means completely healthy.”** Metrics might not be scraped, or RS network errors may be occurring.
33. **“NoData is healthy.”** Blind spot; a missing-metrics alert is needed.
34. **“Counting AS timeouts under `success_inactive` reduces complexity.”** Masks dependency outages and causes erroneous Client logouts.
35. **“One metric is enough to prove token security.”** Requires tests/canaries/AS+RS correlation.
36. **“Syntactically valid Prometheus rules mean useful alerts.”** Must verify conditions, routing, false positives, and runbooks.
37. **“Paging on every 429 is the way to reduce overload.”** Can cause an alert storm; thresholds/impact are needed.
38. **“A critical security canary can be suppressed because the AS is down.”** Not when there is evidence of bypass.
39. **“AS on-call is responsible for fixing every RS filter bug.”** Must route by trust boundary/owner.
40. **“Reducing alert counts by dropping logging/revocation validation.”** Wrong: improve taxonomy and reduce noise while preserving security invariants.

## 40. Self-check questions, exercise, and key takeaways

### 40.1. Self-check questions

1. Why is an “RS HTTP 401 spike” alert insufficient to conclude an Authorization Server outage?
2. What does `active:false` mean under RFC 7662, and why can it be an introspection protocol success?
3. What kind of credential is an AS `/introspect` HTTP 401 usually rejecting?
4. How does Client→AS `/token` `invalid_grant` differ from RS→Client `invalid_token`?
5. How does an RS→AS DNS timeout differ from an AS HTTP 500 for two-ended instrumentation?
6. What are a **physical introspection attempt**, a **logical verification**, and a **protected API request**?
7. On RS cache hits, why can AS QPS be low even when protected API traffic is very high?
8. How must an availability SLI define its **numerator, denominator, source, and window**?
9. Why should `success_inactive` be excluded from the numerator of the **introspection serving error rate**?
10. Why is `caller_rejected` an RS integration usability failure even when it may be AS security policy working correctly?
11. What error budget fraction does a 99.95% availability SLO mean?
12. How is burn rate calculated from the observed bad fraction and the allowed error fraction?
13. How are multi-window alerts better than a single 1-minute threshold?
14. Why add a traffic floor to ratio alerts?
15. For a low-traffic RS, how can an AS outage be detected without a sufficient denominator?
16. How can a Prometheus p99 histogram hide timeouts?
17. Why distinguish AS server processing latency from RS-observed round-trip latency?
18. Which labels can cause high cardinality or leak tokens/PII?
19. Why must raw opaque access tokens never be placed into logs, traces, metrics, or alert annotations?
20. Does an HMAC fingerprint completely eliminate privacy/tracking risks?
21. When AS metrics do not appear, why must that not default to 0 errors?
22. Does `up{job="authorization-server"} == 0` prove the AS process crashed?
23. Which owners should an RS caller secret rotation mismatch alert route to?
24. Why can an `active:false` spike after bulk revocation be expected behavior?
25. Why does refresh-token reuse not always prove an attacker?
26. What timestamp is appropriate as the start point for measuring revocation propagation?
27. Why does an HTTP 200 from the RFC 7009 revocation endpoint not prove the token is rejected by all RSs?
28. What failure modes do delayed, lost, duplicated, or out-of-order invalidation events cause?
29. Which cache race does tombstone/generation fencing prevent?
30. How can AS replica lag and RS positive TTL add together to create staleness risk?
31. If the AS uses eventual consistency, can alerts establish an immediate revocation guarantee?
32. Which AS dependencies can slow down introspection while the token endpoint remains healthy?
33. How does TLS certificate expiration differ from OAuth access token `exp`?
34. Which false positives/negatives can a fast or slow RS clock lead to?
35. Can DPoP/mTLS proofs replace `active`/revocation checks?
36. Why must an RS with a valid `aud` still check tenant/object authorization?
37. Which low-traffic, missing-telemetry, and false-positive suppression scenarios should alert rule tests cover?
38. Should a security-critical revoked-token accepted alert be suppressed during an AS outage?
39. In the case study, why was AS global 5xx low while orders RS verification was still broken?
40. After an incident, beyond “401s dropped”, what evidence is needed to prove security remains intact?

### 40.2. Exercise: building an alerting system for a multi-Resource-Server AS

Assume a SaaS platform:

```text
Authorization Server:
  https://auth.example.test
  RFC 7662 introspection
  RFC 7009 token revocation
  /oauth2/token: authorization_code, refresh_token, client_credentials

Resource Servers:
  orders-api (3 pods/region)
  billing-api (2 pods/region)

Regions:
  region-a, region-b

AS token-state:
  authoritative primary in region-a
  read replica in region-b
  optional outbox + event bus for revocation

RS positive cache:
  max 2 seconds, capped by exp and approved revocation budget

Example SLO:
  99.95% introspection serving success over 30 days
  revocation staleness <= 5 seconds for supported topology

Test traffic:
  synthetic active, inactive and revoked opaque access tokens
  low traffic off-peak, high QPS during peaks
```

**Submit 12 deliverables:**

1. **Flow diagram** Client→RS→AS→token-state and the locations emitting metrics/traces.
2. **Outcome taxonomy** for RS introspection, AS endpoints, AS token issuance, refresh/revoke, and RS authentication decisions.
3. **SLI/SLO document** specifying numerators/denominators, windows, security/availability budgets, and cache/fault assumptions.
4. **Micrometer/Prometheus instrumentation plan** using low-cardinality labels; no logging of raw tokens/secrets.
5. **PromQL error-ratio rules** across 5m and 1h windows, traffic floor, and missing-telemetry alerts.
6. **Histogram p99** with buckets suited to the RS timeout, distinguishing AS p99 and RS-observed latency.
7. **Alertmanager routing matrix** for AS on-call, RS owners, IAM/secret rotation, security, and observability.
8. **Refresh/revocation monitoring:** `invalid_grant` spikes, refresh reuse, AS revoke commits, outbox/consumer lag, and revoked-token canaries.
9. **Multi-region scenario** where AS primary commits while region-b replica lags; demonstrate alerting if the SLO is violated.
10. **Fault-injection test suite** for AS 429/5xx, DNS/TLS/read timeout, caller 401, DB pool, clock skew, missing metrics, and stale cache.
11. **Runbooks** for high burn, caller-secret mismatch, and a revoked token still accepted by an RS.
12. **Release report:** validated alert rules, test notifications, no raw secrets/PII, known limitations, owners, and evidence links.

### 40.3. PASS criteria for the exercise

A design passes when:

- **Valid `active:false` responses are not counted as AS availability failures.**
- **It can distinguish an AS dependency outage from an RS caller credential failure**, with accurate owner routing.
- **User-visible verification failures** are still measured when AS metrics are missing or the RS cannot reach the AS.
- **SLI denominators separate physical attempts from logical verifications** to avoid misrepresenting error budgets.
- **Latency, traffic, errors, saturation, and missing telemetry** are all observable.
- **Revocation SLOs** are tested using authoritative commits and RS last-accept, not merely revoke HTTP 200.
- **There is no stale positive cache beyond `exp`/revocation budget**, and never fail-open when validation is insufficient.
- **Low-cardinality metrics** and properly redacted structured logs/traces do not leak access/refresh tokens, RS secrets, or private keys.
- **Alert rule unit tests, synthetic HTTP probes, and notification tests** are run within the appropriate scope.
- **Runbooks specify concrete actions**, preserve security invariants, and curb retry/refresh storms.
- Unimplemented features such as DPoP/mTLS, outbox, or multi-region are marked **out of scope**, not self-reported as PASS.

**Key takeaway:** **Alerting on an Authorization Server** in an **OAuth 2.0 opaque access token** system cannot rely solely on HTTP 401s or `active:false`. It requires separately measuring **AS endpoint health**, **RS→AS introspection transport**, **token/refresh/revocation state**, and **impact on protected APIs**. Per **RFC 7662**, `active:false` alongside introspection HTTP 200 can be a completely valid response; **AS 401 rejecting an RS caller secret**, **429/5xx/timeouts**, and **Client→RS 401 `invalid_token`** are signals with different origins. Design **SLIs/SLOs with clear denominators, multi-window burn rates, traffic floors, missing-telemetry alerts, p99, and dependency metrics**, while tracking **revocation propagation, cache TTL, replica lag, refresh-token reuse, TLS/secret lifecycles, and clock skew**. **Never put raw tokens/PII into metrics/logs/traces or open access when the AS fails.** A quality alert must **fire accurately, route to the right owner, provide a runbook, and be proven with synthetic probes/fault injection** — preserving safe token verification even as the distributed system degrades.
