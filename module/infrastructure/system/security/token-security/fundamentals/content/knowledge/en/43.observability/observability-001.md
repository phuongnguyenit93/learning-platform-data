# Measuring Token Issuance Activity

## 1. Why Are Metrics Needed for Token Issuance?

The Authorization Server is a critical component in the token lifecycle. It receives requests from clients, authenticates the client or grant, evaluates scopes/resources, issues access tokens, and in some flows may issue refresh tokens or ID tokens. When the token endpoint becomes slow, experiences increased errors, or grants the wrong type of permissions, downstream services may be unable to access APIs or risk being granted permissions outside policy.

**Token issuance metrics** help operations teams answer key questions:

- How many requests arrive at the token endpoint, how many succeed, and how many are rejected?
- How do the issuance success rate and token issuance latency vary by grant type or client group?
- Do errors originate from client authentication, scope/resource policy, the token signing system, the data store, or external dependencies?
- Are there request spikes or token issuances for an unusual flow or resource?
- After deploying a new version, has the quality of the token endpoint degraded?

In the token security module, metrics must provide visibility into both the availability and the security behavior of the issuance process. However, metrics are only aggregated data. They do not replace signature verification, introspection, membership checks, audit logs, or the investigation of a specific token. In particular, do not include tokens, refresh tokens, subjects, or sensitive identifying data in metric labels.

## 2. Defining Measurement Boundaries

A request to the token endpoint can end in several ways: the client is authenticated and a token is granted; the client is invalid; the grant is unsupported; the scope/resource is denied; the authorization code or refresh token is invalid; or the server encounters an internal error. It is important to distinguish between **request attempts** and the **actual number of tokens issued**.

For example, an OIDC request may return both an access token and an ID token; some grants may also issue a refresh token. If you only count HTTP 200 responses, the system does not know how many token artifacts were created or of what kind. Conversely, if you only count issued tokens, you lose visibility into rejected or failed requests.

| Boundary | Measured Event | Meaning |
| --- | --- | --- |
| Token endpoint receives request | A request arrives at the endpoint | Measures traffic volume and serves as the denominator for outcome ratios. |
| Authentication and policy complete | Client/grant/scope/resource are evaluated | Distinguishes input errors from service errors. |
| Token issuance committed | A token artifact is created and the system confirms issuance | Measures the number of access/refresh/ID tokens actually issued. |
| Response returned | Server completes the HTTP response | Observes latency and transport errors; does not always prove the client received the token. |
| Resource Server uses token | API verifies the token and makes a decision | Belongs to Resource Server validation/authorization metrics, not issuance. |

Record the request at the entry of the token endpoint and increment the issuance counter only after the token creation step succeeds according to the system's commit boundary. If a token has already been created but the connection drops before the client receives the response, issuance metrics and response delivery metrics may differ; this should be clearly defined in operational documentation.

## 3. Core Metric Set

The metric names below are illustrative conventions for an application. You may change the prefix to match your system, but you must keep the semantics, units, instrument types, and labels consistent across versions.

| Metric | Type | Suggested Labels | Meaning |
| --- | --- | --- | --- |
| `oauth_token_endpoint_requests_total` | Counter | `grant_type`, `client_class`, `outcome`, `error_code` | Total number of requests to the token endpoint, categorized by outcome. |
| `oauth_tokens_issued_total` | Counter | `grant_type`, `token_kind`, `token_format`, `resource_class` | Number of token artifacts issued. |
| `oauth_token_endpoint_request_duration_seconds` | Histogram | `grant_type`, `outcome` | Processing duration of requests at the token endpoint, in seconds. |
| `oauth_token_endpoint_inflight_requests` | Gauge | `grant_type` (if the number of types is small) | Number of requests currently in flight at the time of measurement. |
| `oauth_token_policy_denials_total` | Counter | `reason`, `grant_type` | Number of times policy denies an issuance request. |
| `oauth_token_signing_failures_total` | Counter | `signing_key_class`, `failure_class` | Number of token signing failures by normalized cause group. |
| `oauth_token_introspection_requests_total` | Counter | `outcome` | Introspection traffic if the Authorization Server exposes this endpoint. |
| `oauth_token_revocation_requests_total` | Counter | `outcome`, `token_kind` | Volume and outcome of token revocation requests. |

You do not need to create every metric from the start. A useful minimal set typically includes the request counter, issued-token counter, and duration histogram. Add policy denial, signing failure, introspection, or revocation metrics when the system supports those flows and needs to operate them.

### 3.1. Counting Requests and Outcomes

`oauth_token_endpoint_requests_total` increments once for each processed HTTP request, regardless of whether it succeeds or fails. The `outcome` label should have a finite set of values, such as:

- `success`: the request completed with a successful outcome.
- `client_error`: the request was rejected due to an invalid client, grant, credential, scope, or input.
- `server_error`: an internal or dependency error prevented the server from completing the request.

`error_code` must contain only standardized OAuth error codes such as `invalid_client`, `invalid_grant`, `invalid_scope`, `unsupported_grant_type`, `invalid_request`, `server_error`, or `none`. Do not put arbitrary `error_description` content into labels. If an error is not in the allowlist, group it under `other`.

### 3.2. Counting Issued Tokens

`oauth_tokens_issued_total` increments by the **number of token artifacts** issued, not the number of responses. `token_kind` may include `access`, `refresh`, `id`; `token_format` may include `jwt`, `opaque`, `other`. If a single response creates one access token and one ID token, the counter increments twice with the two corresponding `token_kind` values.

Only use the `resource_class` label from a stable configuration catalog, such as `orders_api`, `inventory_api`, or `identity_api`. Do not use arbitrary resource URLs or client-supplied audiences directly if their values could be unbounded.

### 3.3. Processing Latency

The `oauth_token_endpoint_request_duration_seconds` histogram measures from the moment the server receives the request until token endpoint processing completes. Use seconds as the unit with the `_seconds` suffix; choose buckets aligned with the service's latency targets, for example:

```text
0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5
```

These buckets are only a starting point. If signing or policy lookup has distinct latency characteristics, tune the buckets based on actual data and SLOs. Histograms should have low-dimensional labels; avoid multiplying buckets across hundreds of clients or thousands of tenants.

## 4. Choosing Safe Labels and Controlling Cardinality

Labels determine metric analytical power, but they also determine the number of time series and the risk of information leakage. A label with many distinct values creates high cardinality; the metrics system can consume excessive memory, incur higher query costs, or become overloaded.

| Label | Recommendation | Reason |
| --- | --- | --- |
| `grant_type` | Use an allowlist | OAuth grants are usually few in number and useful for analysis. |
| `client_class` | Use fixed groups such as `service`, `web`, `mobile`, `partner` | Lower dimensionality than client ID and sufficient for operational overview dashboards. |
| `client_id` | Use only if the client catalog is small, stable, and controlled; otherwise avoid | Clients may be created dynamically or grow over time. |
| `outcome` | Use a fixed enum | Distinguishes success, client error, and server error. |
| `error_code` | Normalize against an allowlist; map unknown codes to `other` | Prevents free-form error strings from creating new series. |
| `token_kind` / `token_format` | Use a fixed enum | Distinguishes access, refresh, ID, and JWT/opaque. |
| `resource_class` | Use internal IDs from a finite configuration | Avoids arbitrary URLs/audiences as labels. |
| `tenant_id`, `sub`, `jti`, email, username | Do not use | Values have very high cardinality and may be personal data. |
| Token, refresh token, client secret, assertion, raw scope | Never use | These are secrets or data that can leak permissions. |
| IP, user-agent, request ID, trace ID | Do not use as metric labels | High variance; use access-controlled logs/traces if investigation is needed. |

A good control is to classify clients and resources at configuration time, then emit only normalized labels. If you need to inspect a specific client, use access-controlled audit logs or traces instead of expanding metric labels without bound.

### Example of Safe Metric Data

```text
oauth_token_endpoint_requests_total{
  grant_type="client_credentials",
  client_class="service",
  outcome="success",
  error_code="none"
} 12840

oauth_tokens_issued_total{
  grant_type="client_credentials",
  token_kind="access",
  token_format="jwt",
  resource_class="inventory_api"
} 12840
```

The example data contains no client secret, token, user ID, tenant ID, or request-specific value. If you need to add `environment`, `region`, or `issuer_cluster` dimensions, add them only when the list of values is small and managed.

## 5. Measuring Across Grants and Token Lifecycles

Different grants have different behaviors and risks. `grant_type` is an important analytical dimension, but values must be normalized and unverified request input must not be used directly as a label.

| Flow | Metrics to Observe | Signals to Watch |
| --- | --- | --- |
| Authorization Code | Requests, issued access/refresh/ID tokens, latency, `invalid_grant` errors | Spike in code exchange errors, callback or session dependency failures; code replay. |
| Client Credentials | Requests, issued access tokens, latency, `invalid_client` | Wrong secret/key, disabled client still attempting to obtain tokens, unusual service traffic. |
| Refresh Token | Refresh requests, new access/refresh tokens, errors, and reuse detection | Refresh spikes, token family reuse, refresh after session/membership revocation. |
| Token Exchange | Exchange requests, target tokens, resource class, policy denials | Surge in audience/scope exchange requests or unusual exchange denials. |
| Device Authorization | Device code/token issuance requests and polling errors | Overly frequent polling, increases in `authorization_pending` or `slow_down`. |

Values such as `authorization_pending` and `slow_down` can appear in the Device Authorization Flow; they should not be lumped together with client authentication errors. For each flow, define the valid set of error codes and group them into operationally meaningful categories.

For refresh token rotation, metrics can track successful refreshes, detected reuse events, and revoked token families. For token exchange, policy denials can be tracked by cause categories such as `subject_invalid`, `actor_not_allowed`, `scope_denied`, and `resource_denied`. These labels must be server-generated enums, not arbitrary content from the request.

## 6. Instrumentation at the Authorization Server

Measure metrics at the exact processing boundaries so figures are neither undercounted nor double-counted. High-level flow:

```mermaid
flowchart TD
    A[Receive token endpoint request] --> B[Increment request counter and start timer]
    B --> C[Authenticate client and grant]
    C -->|Rejected| D[Classify client error]
    C -->|Valid| E[Evaluate scope and resource policy]
    E -->|Rejected| D
    E -->|Allowed| F[Create token and sign / persist state]
    F -->|Internal error| G[Classify server error]
    F -->|Commit succeeded| H[Increment token issued counter]
    H --> I[Complete response]
    D --> J[Record outcome and observe duration]
    G --> J
    I --> J
```

Illustrative pseudocode:

```java
TokenResponse handleTokenRequest(TokenRequest request) {
    Timer.Sample timer = Timer.start(meterRegistry);
    String grant = normalizeGrantType(request.grantType());
    String clientClass = "unknown";
    String outcome = "server_error";
    String errorCode = "none";

    try {
        AuthenticatedClient client = clientAuthenticator.authenticate(request);
        clientClass = client.classification();
        AuthorizationDecision decision = policy.evaluate(client, request);
        if (!decision.allowed()) {
            outcome = "client_error";
            errorCode = normalizeOAuthError(decision.errorCode());
            throw new OAuthException(errorCode);
        }

        List<IssuedToken> issued = tokenIssuer.issue(client, decision);
        // Record artifacts only after the issuer confirms successful issuance.
        for (IssuedToken token : issued) {
            tokensIssued.increment(grant, token.kind(), token.format(),
                decision.resourceClass());
        }
        outcome = "success";
        return TokenResponse.from(issued);
    } catch (OAuthException ex) {
        throw ex;
    } catch (RuntimeException ex) {
        outcome = "server_error";
        errorCode = "server_error";
        throw ex;
    } finally {
        // Each HTTP request increments the request counter exactly once.
        tokenRequests.increment(grant, clientClass, outcome, errorCode);
        requestDuration.record(timer.stop(), grant, outcome);
    }
}
```

This is pseudocode to explain instrumentation placement, not an actual Micrometer or Spring Security API. The request counter is incremented once in `finally` with the final outcome, even when processing throws an exception. If you need to measure in-flight requests, use a separate gauge: increment on entry and decrement in `finally`; do not mix a `started` state into the outcome counter.

In production implementations, separate `requests_total` (incremented once per request with the final outcome) from `inflight` (incremented on entry, decremented in `finally`). If you need to measure time spent in stages such as client authentication, policy evaluation, signing, or database lookup, create separate per-stage histograms when diagnostic needs require it; avoid creating too many overlapping metrics.

## 7. Dashboards and Prometheus Queries

A token issuance dashboard should show operators traffic, outcome rates, latency, issued token counts, and notable security errors over the same time window. Do not display only total tokens; an increasing total may reflect normal activity or a sign of a client stuck in a retry loop.

### Request Rate

```promql
sum by (grant_type) (
  rate(oauth_token_endpoint_requests_total[5m])
)
```

This chart shows requests per second by grant type. Compare against the same time of day or a baseline to detect spikes.

### Service Success Rate

```promql
sum(rate(oauth_token_endpoint_requests_total{outcome="success"}[5m]))
/
clamp_min(
  sum(rate(oauth_token_endpoint_requests_total{outcome=~"success|server_error"}[5m])),
  1
)
```

This ratio evaluates server-side reliability by excluding requests rejected due to input/client errors from the denominator. If the goal is to monitor the acceptance rate across all requests, display `success / all requests` alongside it; the two numbers answer two different questions. Do not treat `invalid_client` or `invalid_scope` as infrastructure errors when the server is correctly enforcing policy.

### Token Issuance Rate

```promql
sum by (token_kind, token_format, resource_class) (
  rate(oauth_tokens_issued_total[5m])
)
```

This query shows the issuance rate of each token kind. If access tokens surge without a corresponding rise in request rate, verify whether a single request is issuing more artifacts than expected or whether instrumentation is double-counting.

### Latency p95

```promql
histogram_quantile(
  0.95,
  sum by (le, grant_type) (
    rate(oauth_token_endpoint_request_duration_seconds_bucket[5m])
  )
)
```

Read p50/p95/p99 alongside request rate and server error rate. p99 can fluctuate sharply at low traffic; do not rely on a single percentile alone to diagnose an incident.

### Server Error Rate

```promql
sum(rate(oauth_token_endpoint_requests_total{outcome="server_error"}[5m]))
/
clamp_min(
  sum(rate(oauth_token_endpoint_requests_total[5m])),
  1
)
```

You can add a breakdown by `error_code`, using only normalized error codes. When analyzing `client_error`, inspect `invalid_client`, `invalid_scope`, `invalid_grant`, and `unsupported_grant_type` separately to distinguish invalid credentials, misconfigured clients, or probing behavior.

## 8. Alerts and SLOs for the Token Endpoint

Alerts should be based on service impact and security signals. Do not page on every single `invalid_grant` occurrence, because users or clients can send an invalid request during normal operation.

| Signal | Illustrative Alert Condition | Investigation Action |
| --- | --- | --- |
| Elevated server errors | Server error rate exceeds threshold for 5 minutes with sufficient sample requests | Check deployments, signing keys, DB, policy service, and dependencies. |
| High latency | p95 continuously exceeds SLO | Analyze authentication, policy, signing, and storage stages. |
| Unusual traffic spike | Request rate exceeds baseline by grant/client class | Check for retry loops, misbehaving clients, or credential abuse. |
| Elevated `invalid_client` | Rate or count exceeds baseline | Check secret/key rotation, disabled clients, client configuration, and credential probing. |
| Elevated `invalid_scope` / `invalid_target` | Spike by flow or resource class | Check policy changes, client configuration, or attempts to request out-of-scope permissions. |
| Signing failure | Token signing errors above a very low threshold | Check key store, KMS/HSM, key rotation, and access permissions. |
| Refresh reuse detection | Reuse detected according to policy | Revoke the associated token family/session and investigate the incident. |

Specific thresholds must be chosen from the system's baseline, actual load, and SLOs. For example, a service targeting p95 under 200 ms might alert when p95 exceeds the target continuously for 10 minutes; this number is only an example, not a universal OAuth standard.

SLOs should clearly define:

- **Availability:** the proportion of valid requests processed successfully, excluding client-sent input errors.
- **Latency:** the proportion of requests completing within the time threshold, optionally broken down by grant type.
- **Correct issuance:** tokens are issued with the right scope, audience/resource, token type, and TTL according to policy. Aggregated metrics alone do not prove this; tests, audits, and policy checks are required.
- **Security response:** time to detect and handle signals such as credential abuse, refresh token reuse, or abnormal policy denials.

## 9. Combining Metrics, Logs, and Traces

Metrics reveal trends and magnitude; logs record detailed events; traces connect processing steps within a request. The three telemetry signals complement one another:

```mermaid
flowchart LR
    A[Token endpoint] --> B[Metrics: rate, errors, latency]
    A --> C[Structured logs: decision, error class]
    A --> D[Trace: auth, policy, signing, storage]
    B --> E[Dashboards and alerts]
    C --> F[Audit / investigation]
    D --> G[Dependency analysis]
```

Structured logs can record correlation ID, grant type, a protected client reference, resource class, outcome, error code, and policy decision. Record only necessary information, and apply appropriate access controls and retention periods. Do not log access tokens, refresh tokens, authorization codes, client secrets, private keys, client assertions, or raw request bodies containing credentials.

Traces can attach metric exemplars or correlation IDs to jump from a dashboard spike to a sample trace. Do not put trace IDs into metric labels because each request has a unique value. For trace attributes, apply the same policy: avoid subjects, tenants, tokens, or personal data unless there is a justified need and proper controls. Sampling must be sufficient for incident investigation without exposing secrets.

## 10. Testing Instrumentation

Instrumentation must be tested as part of the application. If metrics count inaccurately, dashboards and alerts will drive wrong decisions.

| Scenario | Metric Assertion |
| --- | --- |
| Valid client requests token and succeeds | Request counter increments by exactly 1 with `outcome=success`; issued counter increments by the number of issued token artifacts. |
| Wrong client secret | Request counter increments by exactly 1 with `client_error` and normalized error code; issued counter does not increment. |
| Scope denied by policy | Policy denial counter increments; no new token artifacts are recorded. |
| Signing service fails | Server error and signing failure increment; issued tokens are not recorded if commit did not succeed. |
| Response fails after token commit | Request/response outcome reflects transport error as defined; issued counter still reflects committed tokens. |
| One OIDC response with access and ID tokens | Issued counter increments for two artifacts with their respective `token_kind` values. |
| Request retried by client | Each HTTP attempt is counted once; multiple attempts are not collapsed into one request. |
| Error description contains arbitrary string | No new label is created; only normalized error codes or `other` are used. |
| Request contains tenant ID, subject, or token | None of these values appear in metric labels or unsafe logs. |
| New client/resource outside catalog | Labels are normalized or grouped, preventing unbounded cardinality growth. |

Conceptual test example with a mock/in-memory registry:

```java
@Test
void successfulClientCredentialsRequestRecordsOneRequestAndOneAccessToken() {
    tokenEndpoint.handle(validClientCredentialsRequest());

    assertCounterValue("oauth_token_endpoint_requests_total",
        Map.of("grant_type", "client_credentials", "outcome", "success"), 1);
    assertCounterValue("oauth_tokens_issued_total",
        Map.of("grant_type", "client_credentials", "token_kind", "access"), 1);
}

@Test
void invalidClientDoesNotRecordIssuedToken() {
    assertThrows(OAuthException.class,
        () -> tokenEndpoint.handle(invalidClientCredentialsRequest()));

    assertCounterValue("oauth_token_endpoint_requests_total",
        Map.of("grant_type", "client_credentials", "outcome", "client_error"), 1);
    assertCounterValue("oauth_tokens_issued_total", Map.of(), 0);
}
```

This is pseudocode; assertion helpers and the metric registry depend on the project's library. In real tests, reset the registry or use a separate registry per test so data from earlier tests does not affect results.

## 11. Common Observability Pitfalls

1. **Counting only HTTP 200 responses:** fails to distinguish request counts, token artifact counts, and responses dropped after token commit.
2. **Folding client errors into server availability:** degrades SLOs when clients send bad input even though the Authorization Server is functioning properly.
3. **Using raw client ID, tenant ID, or scope as labels:** increases cardinality and can leak internal data.
4. **Double-counting a request:** incrementing the counter on entry and incrementing the same counter again on success/error.
5. **Inconsistent latency measurement:** some code paths fail to observe the timer in `finally`, or the timer stops before token signing/storage.
6. **Not distinguishing token artifacts:** an OIDC response may contain multiple tokens while the dashboard only counts once.
7. **Treating issued token count as active token count:** tokens may have expired, been revoked, or no longer be accepted by the Resource Server.
8. **Not normalizing errors:** `error_description` or exception messages create thousands of labels and leak information.
9. **Missing dependency metrics:** you only see that the token endpoint is slow without knowing whether KMS, DB, introspection, or the policy service caused it.
10. **Alerting on small sample sizes:** error rates can spike sharply when there is only a single request; require minimum traffic or an appropriate time window.

In particular, the `oauth_tokens_issued_total` counter is a cumulative count of issued tokens. It does not indicate how many tokens are currently valid. To know active state, you need an authoritative lifecycle data source such as introspection or a token state store; do not infer it by subtracting total revoked tokens from total issued tokens unless the system fully accounts for expiration and other states.

## 12. Implementation Checklist

- [ ] Clearly define boundaries for request receipt, policy decision, token commit, and response delivery.
- [ ] Have a counter for token endpoint requests with normalized outcomes.
- [ ] Have a separate counter for token artifacts by kind and format.
- [ ] Have a latency histogram using seconds and buckets aligned with the SLO.
- [ ] Distinguish client errors from server errors when calculating availability.
- [ ] Use enums or finite configuration catalogs for labels; enforce cardinality controls.
- [ ] Exclude tokens, secrets, subjects, tenants, `jti`, raw scopes, IPs, and request IDs from labels.
- [ ] Dashboards include request rate, success/error rate, issuance rate, and p95/p99 latency.
- [ ] Alerts have baselines, minimum traffic conditions, and clear investigation runbooks.
- [ ] Logs/traces support investigation without recording secrets or unnecessary sensitive data.
- [ ] Tests verify metrics increment exactly once, the issued counter does not increment on issuance failure, and no labels leak.
- [ ] Document metric semantics so dashboards, alerts, and service versions interpret them consistently.

**Key takeaway:** Token issuance observability must separately measure request counts, processing outcomes, latency, and issued token artifacts. Use low-dimensional, normalized labels that contain no secrets. Combine metrics with logs, traces, audits, and tests to detect incidents while protecting tokens and identities.

## References

- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: token endpoint, grant types, client authentication, and error responses. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 7662 — OAuth 2.0 Token Introspection**: querying token state from a Resource Server. <https://www.rfc-editor.org/rfc/rfc7662>
- IETF, **RFC 7009 — OAuth 2.0 Token Revocation**: token revocation requests. <https://www.rfc-editor.org/rfc/rfc7009>
- Prometheus, **Metric types**: counter, gauge, histogram, and summary. <https://prometheus.io/docs/concepts/metric_types/>
- Prometheus, **Naming and labels**: metric naming conventions and label usage guidelines. <https://prometheus.io/docs/practices/naming/>
- OpenTelemetry, **Metrics concepts**: instruments, aggregation, and metric telemetry model. <https://opentelemetry.io/docs/concepts/signals/metrics/>
