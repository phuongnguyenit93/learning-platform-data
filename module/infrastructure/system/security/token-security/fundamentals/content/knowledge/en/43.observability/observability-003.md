# 401, 403, and 5xx Metrics

In a token-based authentication and authorization system, HTTP status codes **401, 403, and 5xx** indicate different request outcome categories. Tracking them with metrics helps operations teams identify login failures, access-permission denials, and service outages; pinpoint which API or dependency is experiencing issues; and evaluate the impact of token policy changes.

Metrics are only meaningful when the system classifies causes accurately. `401 Unauthorized` generally indicates that the request has not been validly authenticated; `403 Forbidden` indicates that the request was understood but the action is not permitted; `5xx` indicates that the server or an intermediary could not complete the request due to a server-side failure. In OAuth 2.0 Bearer Token usage, RFC 6750 further distinguishes `invalid_token` from `insufficient_scope`, helping align HTTP status codes with authentication and authorization outcomes.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, these metrics provide operational signals across the token lifecycle: expired tokens, wrong issuer/audience, missing scopes, revoked tokens, unresponsive authorization servers, or resource server errors must all be observable in an analyzable way without exposing tokens or sensitive data.

## 1. Meaning of 401, 403, and 5xx

### 401 Unauthorized: Authentication Failed

HTTP `401` indicates that the request did not provide valid authentication credentials for the requested resource. With Bearer Tokens, common causes include:

- No access token in a request to an endpoint requiring authentication.
- Malformed or unparseable token.
- Invalid JWT signature or `kid` not found in JWKS.
- `iss` does not match a trusted issuer.
- `aud` is not intended for the handling resource server.
- Token has expired per `exp` or is not yet valid per `nbf`.
- Opaque token introspection returned `active: false`.
- Token was revoked or is no longer valid per the state checked by the resource server.

With HTTP authentication, a `401` response typically includes a `WWW-Authenticate` challenge informing the client of the required authentication scheme. For Bearer Tokens, the server may return an error code such as `invalid_token` in the challenge per RFC 6750. The API should adhere to its contract and avoid placing sensitive internal details in `error_description`.

Some public endpoints may allow requests without a token. Therefore, do not assume every request lacking an `Authorization` header is an error. Record `401` only when a request is actually rejected with that status; you may add metrics for rejection reasons if the application uses a safe classification.

### 403 Forbidden: Authenticated but Insufficient Permissions

HTTP `403` indicates that the server understood the request but refuses to authorize the action. In token-based systems, common causes include:

- Valid access token lacking the required scope.
- Principal lacks the role or permission for the action.
- User lacks valid membership in the resource's tenant.
- Policy denies access based on attributes, resource state, or business conditions.
- Tenant is suspended or disabled by policy.
- Client is authenticated but not allowed to access a specific API or resource.

RFC 6750 specifies `insufficient_scope` as a Bearer Token condition that can lead to `403`. This signal differs from `invalid_token`: the token may be valid for authentication yet lack sufficient permissions to access the resource. Applications should keep this boundary clear so clients know when to re-authenticate versus when to request appropriate permissions.

Do not automatically turn every authorization failure into a `401`. Doing so can cause clients to refresh tokens or re-login repeatedly even though the principal's permissions have not changed. Conversely, returning `403` when a token is actually invalid can mask authentication problems and mislead clients.

### 5xx: Server Could Not Complete the Request

The `5xx` family indicates an error while the server or gateway was processing the request. Codes commonly observed include:

| Code | Common Meaning | Example in a Token System |
|---|---|---|
| `500 Internal Server Error` | Unexpected error inside the application. | Unhandled exception in JWT validation, policy engine, or claim processing. |
| `502 Bad Gateway` | Gateway received an invalid response from upstream. | Gateway called the authorization service or introspection endpoint and received a malformed response. |
| `503 Service Unavailable` | Service temporarily unavailable. | Authorization server, JWKS endpoint, or dependency overloaded or under maintenance. |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream. | Introspection or token service exceeded the timeout. |

Not every authentication-related error should be a `5xx`. Expired tokens or missing scopes are usually expected business outcomes and should be represented by `401` or `403` per the API contract. A connection failure to the authorization server may prevent the request from being verified; if the application returns `503` or `5xx`, metrics must reflect a dependency outage. The exact behavior depends on the fail-closed policy and system design.

## 2. Distinguishing Authentication Failure, Authorization Denial, and Server Failure

A useful classification is to ask three questions in order:

1. **Could identity or credentials be verified?** If not, the request may end with `401`.
2. **Does the authenticated principal have permission to perform the action?** If not, the request may end with `403`.
3. **Can the system complete the decision and process the request?** If not due to an internal or dependency error, the response may be `5xx`.

```mermaid
flowchart TD
    A[HTTP request] --> B{Credential required?}
    B -->|No| C[Continue public access policy]
    B -->|Yes| D{Token valid?}
    D -->|No| E[401 Authentication failure]
    D -->|Yes| F{Authorization policy allows?}
    F -->|No| G[403 Authorization denial]
    F -->|Yes| H{Processing/dependencies healthy?}
    H -->|No| I[5xx Server failure]
    H -->|Yes| J[Success response]
```

This diagram shows the general logic; real systems may check dependencies before or during authentication/authorization. What matters is that metrics distinguish intentional policy rejections from technical errors that prevent a decision from completing.

For example: if introspection returns `active: false`, this is usually an authentication failure and the API returns `401`. If the introspection endpoint times out, the application does not know whether the token is active; it may return `503` under a fail-closed policy. Do not record this timeout as `401 invalid_token`, as doing so corrupts token-quality statistics and masks an authorization server outage.

## 3. Core Metrics to Collect

Start with a small set of metrics with stable definitions, then expand as investigation needs grow.

| Logical Metric | Type | Question Answered |
|---|---|---|
| Total HTTP requests | Counter | What is the request volume passing through the service? |
| Requests by HTTP status | Counter | How many requests end with 2xx, 4xx, or 5xx? |
| Authentication failures | Counter | How many token authentication checks failed? |
| Authorization denials | Counter | How many times did policy deny access? |
| Server/dependency errors | Counter | How many processing or dependency errors occurred? |
| Request duration | Histogram | How long do successful and failed requests take? |
| Dependency duration | Histogram | How fast do JWKS, introspection, token endpoint, or policy services respond? |
| In-flight requests | Gauge | How many requests are currently being processed? |
| JWKS refresh / cache misses | Counter | How often do signing keys have to be fetched or refreshed? |
| Token validation result | Counter | For which defined reasons are tokens being rejected? |

Exact metric names depend on the system and conventions in use. For example, Prometheus setups may use `http_server_requests_total`, `http_server_request_duration_seconds`, `authn_failures_total`, `authz_denials_total`, and `oauth_dependency_requests_total`. Avoid creating multiple metrics with the same meaning but different names or calculation rules across services.

### Counter, Gauge, and Histogram

- **Counter** increases monotonically with event counts. Use it for requests, 401s, 403s, 5xxs, refresh failures, and dependency errors. When analyzing over time, use `rate()` or `increase()` instead of reading raw cumulative totals.
- **Gauge** represents a value at the current instant. Use it for in-flight requests, queue depth, or worker counts. Do not use a gauge for total cumulative requests.
- **Histogram** records value distributions such as latency. You can compute p50, p95, p99, or the proportion of requests exceeding a threshold from buckets, counts, and sums.

For request metrics, increment the counter once per completed request at a consistent observation point. If both the gateway and application emit metrics, recognize them as two distinct perspectives; do not add them together as if they were a single request.

## 4. Instrumentation in the Authentication and Authorization Flow

Metrics must be emitted where the outcome is accurately known. Instrumentation can be separated by layer:

1. **HTTP server/gateway:** records request, route template, method, final status code, and overall latency.
2. **Authentication middleware:** records credential/token check results such as valid, missing, expired, invalid signature, or introspection inactive.
3. **Authorization layer:** records policy decisions such as allow, insufficient scope, role denied, or tenant inactive.
4. **OAuth dependency client:** records requests to discovery, JWKS, introspection, revocation, or token endpoints, including latency, timeouts, and HTTP results.
5. **Background processing:** records token errors when workers process messages or call downstream services.

Each layer has its own responsibility. For instance, a single API request may produce one `401` at the HTTP server and one authentication failure in middleware. These are two views of the same execution—do not add the two counters together and call it total failures. Name metrics clearly and designate which metrics drive request dashboards versus root-cause analysis.

### Authentication Outcome Classification Table

| Internal Outcome | Typical HTTP Response | Metric Category |
|---|---|---|
| Missing credential on an endpoint requiring login | 401 | Authentication failure: missing credential |
| Invalid JWT signature or issuer | 401 | Authentication failure: invalid token |
| Expired token | 401 | Authentication failure: expired token |
| Opaque token inactive | 401 | Authentication failure: inactive token |
| Introspection/JWKS timeout | 5xx per fail-closed policy | Dependency/server failure |
| Missing scope | 403 | Authorization denial: insufficient scope |
| Invalid membership or role | 403 | Authorization denial: policy denied |
| Tenant inactive | 403 or contract-defined code | Authorization denial: tenant inactive |
| Unhandled exception in policy engine | 5xx | Server failure |

The values in the HTTP column are common conventions and do not replace the API contract. For example, an API may return `404` to avoid disclosing the existence of a resource; in that case, dedicated policy-decision metrics are needed so denials are not inferred solely from status codes.

## 5. Label Design and Avoiding Cardinality Explosion

Labeled metrics enable breakdowns by service, route, or status. However, each label combination creates a time series. If labels contain continuously varying values such as user IDs, tokens, session IDs, or raw URLs, time series count can grow rapidly, increasing storage costs and degrading query performance.

### Low-Cardinality Labels

Commonly useful labels:

- `service`: service name from a finite list.
- `method`: GET, POST, PUT, PATCH, DELETE, or normalized method group.
- `route`: route template like `/api/orders/{orderId}`, not a URL with an actual ID.
- `status_code`: HTTP status code or status class.
- `auth_result`: success, missing, invalid, expired, inactive.
- `auth_reason`: standardized, bounded set of reasons.
- `dependency`: jwks, introspection, token_endpoint, policy_service.
- `environment`: dev, staging, production.

Example series you can use:

```text
http_server_requests_total{
  service="inventory-api",
  method="GET",
  route="/api/items/{itemId}",
  status_code="401"
}
```

### Labels to Avoid

Do not put the following values into metric labels:

- Raw access tokens, refresh tokens, authorization codes, or cookies.
- `sub`, email, username, session ID, or client secret.
- Request ID, trace ID, correlation ID, or `jti`.
- Raw tenant IDs if the number of tenants is large or unbounded.
- Full URLs with query parameters or concrete path IDs.
- Arbitrary error messages, exception text, or client-controlled strings.

These values can contain sensitive data or create virtually unbounded cardinality. To investigate a specific request, use traces/logs with proper access controls and retention rather than turning every identifier into a metric label. For tenants, group by plan, region, or tier with finite counts, or use aggregated dashboards for approved groups.

### Normalizing Reason Codes

Instead of using exception messages as labels, map errors to a fixed enum:

```text
INVALID_SIGNATURE
ISSUER_MISMATCH
AUDIENCE_MISMATCH
TOKEN_EXPIRED
TOKEN_NOT_ACTIVE
INSUFFICIENT_SCOPE
MEMBERSHIP_DENIED
TENANT_INACTIVE
JWKS_UNAVAILABLE
INTROSPECTION_TIMEOUT
INTERNAL_ERROR
```

Add a reason only when it can be classified reliably. If a reason is rare or unreliable, group it into `OTHER` to keep the value set finite.

## 6. Calculating 401, 403, and 5xx Rates

Absolute counts show volume, while ratios allow comparison across periods with different traffic levels.

Common definitions:

```text
request_rate = requests / time_window

401_rate = 401_requests / all_requests * 100
403_rate = 403_requests / all_requests * 100
5xx_rate = 5xx_requests / all_requests * 100
```

The denominator must be clearly defined. When measuring an API's error rate, total requests within the same service/route/method and time window are typically used. For authentication failures, you can also measure the rate over requests to endpoints requiring authentication; avoid dividing by all traffic including public endpoints if that dilutes the signal.

Example over 5 minutes:

| Outcome | Requests |
|---|---:|
| Total requests | 100,000 |
| 401 | 2,000 |
| 403 | 500 |
| 5xx | 300 |

The corresponding rates are 2% for 401, 0.5% for 403, and 0.3% for 5xx. These rates should not be summed into a single failure metric because 401/403 may be expected policy outcomes, whereas 5xx generally reflects service failures.

A login endpoint may see many 401s due to wrong passwords or expired tokens; that is not necessarily an outage. An admin endpoint experiencing a sudden jump in 403s may indicate a policy change, revoked membership, or a client calling with wrong scopes. Set thresholds based on route and normal application behavior.

## 7. Prometheus and PromQL Examples

Assume the application exports `http_server_requests_total` with labels `service`, `route`, `method`, and `status_code`.

### Overall Request Rate

```promql
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

### 401 Rate by Service

```promql
sum by (service) (
  rate(http_server_requests_total{status_code="401"}[5m])
)
```

### 403 Percentage by Route

```promql
100 *
sum by (service, route) (
  rate(http_server_requests_total{status_code="403"}[5m])
)
/
clamp_min(
  sum by (service, route) (rate(http_server_requests_total[5m])),
  1e-9
)
```

### 5xx Percentage by Service

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{status_code=~"5.."}[5m])
)
/
clamp_min(
  sum by (service) (rate(http_server_requests_total[5m])),
  1e-9
)
```

`clamp_min` prevents division by zero when there is no traffic. Metric and label names in examples must be adapted to match your actual instrumentation. If metrics are emitted by both the gateway and the application, do not cross-sum both sources if they count the same request.

### Request p95 Latency

With a histogram whose buckets are in seconds:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Observe overall latency and dependency latency separately. If the API's p95 rises alongside introspection's p95, the dependency may be the root cause. If API latency increases while introspection remains stable, investigate the application, database, or policy engine.

### Introspection Error Rate

```promql
sum by (dependency) (
  rate(oauth_dependency_requests_total{dependency="introspection", result="error"}[5m])
)
```

The dependency counter should have a finite `result` definition, such as `success`, `oauth_error`, `timeout`, `http_error`, `invalid_response`. Do not lump `active=false` into network errors: that is an inactive-token outcome, not a dependency failure.

## 8. Dashboards for Token Security Operations

A dashboard should answer three questions: what does traffic look like, why are requests being rejected, and are dependencies affecting security decisions?

### Overview Row

- Request rate by service.
- 401, 403, and 5xx rates by service.
- p50/p95/p99 latency.
- In-flight request count and timeout rate.
- Availability or success rate of critical dependencies.

### Authentication Row

- 401s by route and auth reason.
- Token expired, invalid signature, issuer mismatch, audience mismatch, and introspection inactive.
- JWKS cache hits/misses, refresh count, and refresh errors.
- Rate of requests missing credentials on endpoints requiring authentication.

### Authorization Row

- 403s by route and policy reason.
- Insufficient scope, role denied, membership denied, and tenant inactive.
- Denial rate on sensitive endpoints.
- Sudden shifts correlated with application versions or policy releases.

### Dependency Row

- Latency and error rate for JWKS, introspection, token endpoint, and policy service.
- Timeouts, HTTP 429s, 5xxs, and circuit breaker state.
- Token refresh/exchange successes and failures.
- Retry counts and pending requests.

Dashboards should support filtering by environment, service, route template, and application version. Avoid free-form filters on user IDs, tokens, or raw tenant IDs.

## 9. Alerting: Alert on Impact, Not Status Code Alone

A metric crossing a threshold does not always warrant paging. Alerts should combine rate, minimum volume, duration, and scope of impact.

### 5xx Alerts

A rise in 5xx generally takes priority because it can indicate server errors affecting users. Example conditions:

- 5xx percentage exceeds threshold over a sustained window.
- Sufficient request volume to filter out noise from one or two stray requests.
- p95 latency or dependency errors are also rising.
- A critical service or route is affected.

Multi-window alerts can reduce false alarms: a short window detects incidents quickly, while a longer window confirms the error is ongoing. For services with SLOs, tie alerts to error budget burn rates rather than a single status-code threshold.

### 401 Alerts

An increase in 401s can result from:

- Authorization server issuing tokens with the wrong issuer or audience.
- Signing key rotation where JWKS caching/refreshing fails.
- Clock skew causing tokens to appear expired or not yet valid.
- Clients sending invalid tokens or stopping credential transmission.
- A token-probing or credential-testing attack.

401s can also increase because users enter wrong credentials or tokens expire naturally. Therefore, distinguish endpoint, reason code, client category, and baseline before paging. Never include usernames or tokens in alert labels.

### 403 Alerts

An increase in 403s can indicate:

- Scope or role mapping was misconfigured.
- Clients calling an API without required permissions.
- Bulk changes in membership or tenant status.
- A buggy policy engine version deployed.
- A principal repeatedly attempting unauthorized actions.

403 is often an intentional authorization outcome. Alert based on sensitive routes, reason codes, and abnormal spike rates; do not treat all 403s as service outages.

### Example Prometheus Alert Rules

```yaml
groups:
  - name: token-security-http
    rules:
      - alert: HighServerErrorRate
        expr: |
          (
            sum by (service) (rate(http_server_requests_total{status_code=~"5.."}[5m]))
            /
            clamp_min(sum by (service) (rate(http_server_requests_total[5m])), 1e-9)
          ) > 0.05
          and
          sum by (service) (rate(http_server_requests_total[5m])) > 1
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "High 5xx rate for {{ $labels.service }}"
          description: "5xx rate is above 5% for 10 minutes with sustained traffic."

      - alert: IntrospectionDependencyUnavailable
        expr: |
          sum by (service) (
            rate(oauth_dependency_requests_total{dependency="introspection",result=~"timeout|http_error|invalid_response"}[5m])
          ) > 0.1
        for: 5m
        labels:
          severity: page
        annotations:
          summary: "Introspection dependency errors for {{ $labels.service }}"
```

Thresholds `5%`, `1 request/second`, and `0.1 error/second` are illustrative only. Tune them according to each service's traffic, SLO, and criticality. Do not copy sample rules into production without verifying metric names, labels, and baselines.

## 10. Linking Metrics with Traces and Logs

Metrics tell you how often and where an issue occurs; traces follow a single request through the gateway, application, authorization service, and database; logs provide event details. All three signals should correlate while serving distinct roles.

An investigation workflow might look like:

1. Dashboard detects a 401 spike on `/api/orders/{orderId}`.
2. Filtering by `auth_reason` shows `AUDIENCE_MISMATCH` rising after a deployment.
3. Open a related exemplar or trace to see which client sent the token and which verification step failed.
4. Check redacted security logs to identify the issuer/audience configuration.
5. Compare application versions and configuration changes near the onset of the errors.

Do not put tokens, authorization headers, cookies, client secrets, authorization codes, or refresh tokens into trace attributes or logs. If you need to identify a token in security events, use a safe fingerprint designed for that purpose; never store the raw token. Trace IDs and request IDs belong in logs/traces, not in metric labels.

### OpenTelemetry

OpenTelemetry can record HTTP server/client metrics and span attributes using semantic conventions. When instrumenting applications:

- Record HTTP method, route template, and status code according to the convention in use.
- Record spans for outbound requests to JWKS, introspection, and token endpoints.
- Record authentication/authorization outcomes as attributes with controlled cardinality.
- Do not record credentials or sensitive claims in span events.
- Keep service name, environment, and deployment version consistent across metrics, traces, and logs.

Semantic conventions evolve across versions. Pick one convention version and apply it consistently rather than inventing slightly different custom attribute names.

## 11. Protecting Data and Preventing Metric Abuse

Security metrics can become a source of data leakage or an overload vector if designed without controls.

- Do not record raw tokens or Authorization headers in any metric label.
- Do not use client-controlled input as unbounded labels.
- Bound the value sets of `auth_reason`, `route`, `dependency`, and `client_type`.
- Apply proper retention and access controls to dashboards, logs, and traces.
- Do not return internal details such as signing key names, exception stacks, or other users' states in HTTP error responses.
- Rate-limit and protect metrics endpoints; never leave `/metrics` accidentally public.
- Detect anomalous traffic without creating separate metrics per attacker IP when cardinality is unbounded; use appropriate security analytics systems for identity-level analysis.

When per-tenant auditing is required, consider an event/audit store with explicit access controls and retention. Prometheus-style metrics are suited for aggregated trends, not as a historical store of individual user or token details.

## 12. Real-World Operational Scenarios

### 12.1. 401 Spike Immediately After Signing Key Rotation

Symptoms: `401` increases across multiple routes; `KID_NOT_FOUND` or `INVALID_SIGNATURE` rises; JWKS refresh errors also increase.

Investigation steps:

- Check whether the JWKS endpoint has published the new key.
- Check whether the token `kid` matches a key in JWKS.
- Check cache TTL and refresh behavior upon encountering an unknown `kid`.
- Check whether the issuer and algorithm allowlist changed at the same time.
- Verify that the published public key matches the private key used for signing.

Do not disable signature verification or accept any `kid` to reduce 401s. Remediation must preserve token verification rules.

### 12.2. 403 Spike After Scope Changes

Symptoms: requests still authenticate successfully, but the API returns `403`; `INSUFFICIENT_SCOPE` rises on certain routes.

Investigation steps:

- Compare scopes granted in the token against scopes required by the endpoint.
- Check scope mapping between the authorization server and resource server.
- Check whether the client is requesting the correct scopes.
- Check whether a policy change narrowed scopes unexpectedly.
- Verify that the API gateway forwards the right access token and audience.

Do not resolve this by granting broader scopes to all clients. Adjust permissions following the principle of least privilege.

### 12.3. 5xx Spike When Introspection Slows Down

Symptoms: API p95 latency rises; introspection timeouts increase; 503 or 504 increases concurrently.

Investigation steps:

- Check latency, error rate, and saturation of the authorization server.
- Check connection pools, DNS, TLS handshakes, and client-side timeouts.
- Verify whether introspection caching is configured appropriately and respects revocation requirements.
- Check whether retries are amplifying load on the dependency.
- Confirm the application fails closed without turning dependency timeouts into `invalid_token`.

Do not switch to fail-open to lower 5xxs, because failing to verify tokens can allow unauthorized access. Instead, improve availability, add controlled caching, or adjust verification architecture appropriately.

### 12.4. 401 and 403 Spike in a Single Tenant

To investigate a specific tenant, use access-controlled audit events or security analytics. Aggregated metrics can group by tier/region or a bounded set of tenants. Never add arbitrary raw `tenant_id`s to every metric series.

Check tenant status, membership, authorization version, and token issuance timestamps. Older tokens may still have valid signatures yet no longer be accepted if the tenant or membership has been revoked.

## 13. Process for Building Metrics from Scratch

An implementation workflow can follow these steps:

1. **Define the HTTP contract:** agree on when to return 401, 403, and 5xx, and whether internal error codes are needed.
2. **Identify instrumentation points:** HTTP layer, authentication middleware, authorization policy, OAuth dependency client, and background workers.
3. **Define metrics:** name, type, unit, labels, semantics, and emission point.
4. **Standardize reason codes:** define a finite value set; never use exception messages as labels.
5. **Check cardinality:** estimate label combinations at realistic traffic and service counts.
6. **Build dashboards:** total requests, 401, 403, 5xx, latency, and dependency health.
7. **Set alerts by SLO/baseline:** separate service failures from normal business denials.
8. **Link traces/logs safely:** support investigation without storing tokens or secrets.
9. **Test instrumentation:** simulate valid tokens, expired tokens, wrong audiences, missing scopes, introspection timeouts, and server errors; verify metrics increment in the right categories.
10. **Review post-deployment:** compare metrics against live traffic, and tune labels and thresholds to eliminate noise.

## 14. Metric Testing Matrix

| Test Scenario | Expected HTTP | Metrics to Increment |
|---|---:|---|
| Request without token on endpoint requiring auth | 401 | HTTP request 401; authentication failure missing credential. |
| JWT with invalid signature | 401 | HTTP request 401; authentication failure invalid signature. |
| JWT with wrong issuer or audience | 401 | HTTP request 401; corresponding reason. |
| Expired JWT | 401 | HTTP request 401; reason expired token. |
| Opaque token introspection `active=false` | 401 | HTTP request 401; inactive token. |
| Valid token lacking scope | 403 | HTTP request 403; authorization denial insufficient scope. |
| Revoked membership | 403 per API policy | Authorization denial membership denied. |
| Disabled tenant | 403 or defined contract | Authorization denial tenant inactive. |
| JWKS endpoint timeout | 5xx per fail-closed policy | Dependency timeout; HTTP 5xx. |
| Introspection endpoint returns 503 | 5xx per policy | Dependency HTTP error; HTTP 5xx. |
| Policy engine throws exception | 5xx | Server failure; do not record as 403. |
| Successful request | 2xx | HTTP request counter; latency histogram. |
| Public route not requiring a token | Per business logic | Do not automatically increment authentication failure solely for missing token. |

Tests should verify not only status codes but also metric labels, counter increments, and histogram observations. Each test must reset or use delta counters to prevent pollution from previous tests. If requests traverse both a gateway and an application, clarify which metric source is under test.

## 15. Conclusion

401, 403, and 5xx metrics provide visibility into three distinct dimensions: credential authentication, authorization decisions, and server processing capability. For numbers to be trustworthy, applications must accurately classify `invalid_token`, `insufficient_scope`, and dependency errors; use counters for counts and histograms for latency; standardize low-cardinality labels; and link metrics with traces/logs without exposing tokens or personal data.

Dashboards and alerts should rely on baselines, routes, sensitivity levels, and SLOs. 401/403 can be expected security outcomes, whereas 5xx generally signals a technical failure. Understanding this difference helps operations teams resolve incidents faster while upholding token verification and least-privilege principles.

## References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): defines Bearer Token errors `invalid_token` and `insufficient_scope`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, scopes, and OAuth error responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token status via the `active` attribute.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): time claims and JWT structure.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): counter, gauge, histogram, and summary.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): practices for instrumenting applications and designing metrics.
- [Prometheus — Naming](https://prometheus.io/docs/practices/naming/): metric and label naming rules.
- [OpenTelemetry — HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/): standard attributes for HTTP server/client metrics and spans.
