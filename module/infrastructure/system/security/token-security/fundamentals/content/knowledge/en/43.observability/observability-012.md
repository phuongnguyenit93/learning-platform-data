# Scope Usage Dashboards in Token Security Systems

## 1. What Does a Scope Usage Dashboard Answer?

In OAuth 2.0, **scope** represents the permission boundaries granted in an access token for a client to call resource servers. For example, a token with `orders:read` may be permitted to read orders under API policy; a token with `orders:write` may create or update orders. However, a scope appearing inside a token **does not prove that permission is actually used**, nor does it mean every endpoint permits an action simply because the scope is present.

A **Scope usage dashboard** is a set of dashboards and observability metrics that help operations, security, and product teams understand:

- Which scopes are being granted to clients/workloads.
- Which scopes are actually used by API requests and accepted by policy.
- Which scopes are frequently denied or no longer needed.
- Which clients, APIs, tenants, or workloads tend to hold broader permissions than required.
- Whether policy changes, token issuance changes, or rollouts increase 401/403 errors.
- Whether anomalies exist, such as spikes in sensitive scopes, cross-tenant denials, or tokens used with the wrong audience.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this dashboard connects the access token lifecycle with actual permission usage: the issuer grants scopes, the Gateway/resource server verifies tokens, the authorization policy decides each request, and telemetry records sanitized outcomes.

**Distinguish three concepts before measuring:**

1. **Granted scope:** scopes issued by the Authorization Server inside a token.
2. **Requested scope:** scopes or permissions requested by the client when calling an API, if explicitly identifiable by the API contract.
3. **Used/evaluated scope:** scopes/permissions checked for a specific action and the resulting policy decision.

Do not treat these three sets as identical. A token may carry 10 scopes while a client calls only 2 APIs; the dashboard should help spot excess permissions without jumping to the conclusion that remaining scopes are unused until sufficient time and business workflows have been observed.

## 2. Scope Observability Data Model

An API request traverses these steps:

```mermaid
flowchart LR
    I["Authorization Server<br/>Granted scopes"] --> T["Access token"]
    T --> V["Resource Server<br/>Validate iss/aud/exp"]
    V --> P["Authorization policy<br/>Required scope + resource rule"]
    P --> D["Allow / Deny"]
    D --> O["Safe telemetry event"]
    O --> M["Metrics + Logs + Traces"]
    M --> B["Scope usage dashboard"]
```

The dashboard should draw data from **actual authorization decisions**, combined with aggregated issuance data from the Authorization Server. Raw JWTs never need to enter observability platforms.

An internal event may contain:

| Field | Example | Purpose |
|---|---|---|
| `service.name` | `orders-api` | API/service receiving the request |
| `route.id` | `orders-read` | Normalized route or operation |
| `client.type` | `web-app`, `workload` | OAuth client/workload category |
| `client.id` | Classified or pseudonymous client ID | Controlled client analysis |
| `scope.required` | `orders:read` | Scope required by policy |
| `scope.decision` | `granted`, `missing` | Scope check result |
| `authz.outcome` | `allow`, `deny` | Final decision |
| `authz.reason` | `missing_scope`, `tenant_mismatch` | Reason classification |
| `token.format` | `jwt`, `opaque` | Token category, never token value |
| `token.issuer_id` | `corp-auth` | Normalized issuer |
| `token.audience_class` | `orders-api` | Target resource group |
| `tenant.tier` | `standard`, `enterprise` | Non-identifying grouping |
| `request.id` / trace ID | Correlation ID | Per-request investigation |

These field names are a **suggested schema**, not mandatory OpenTelemetry conventions. Standardize attribute names across your organization and bound value sets for dashboards.

### 2.1. Do Not Count Every Scope Inside the Token

If a request carries a token with `orders:read orders:write inventory:read admin:users`, and the route is `GET /orders/{id}`, recording all four scopes as “used” is inaccurate. The system should record the scope/permission **evaluated for that specific route** (e.g., `orders:read`) alongside the allow/deny outcome.

Conversely, some policies use roles, ACLs, ABAC, tenant membership, or resource ownership rather than mapping one-to-one to OAuth scopes. Dashboards can include a `policy.type` or `authorization.mode` dimension so every decision is not mislabeled as a scope check.

## 3. Core Indicators

A useful indicator set distinguishes issuance, evaluation, and outcome:

| Indicator | Meaning | Unit/Type |
|---|---|---|
| `oauth_scope_grants_total` | Scopes granted when issuing access tokens, by scope class/client type | Counter |
| `authz_scope_checks_total` | Policy scope evaluations for API operations | Counter |
| `authz_scope_decisions_total` | Allow/deny decisions by scope and route | Counter |
| `authz_denials_total` | Denied requests by reason group | Counter |
| `authn_failures_total` | Token authentication failures such as invalid signature/issuer/audience/expiry | Counter |
| `access_token_lifetime_seconds` | Lifetime of issued tokens or remaining lifetime at use | Histogram |
| `token_introspection_duration_seconds` | Opaque token introspection latency | Histogram |
| `authorization_decision_duration_seconds` | Time spent evaluating policy | Histogram |
| `jwks_refresh_total` | JWKS refreshes classified by success/error | Counter |
| `scope_grant_count` | Number of scopes per token or grant by client group | Aggregated Histogram/Gauge |

Metric names must follow your metrics system's conventions. Never create separate metrics per user or per token.

### 3.1. Granted Scope Coverage

Measure granted scopes by client group or workload type:

```text
granted_scope_count(client_type, scope_class)
granted_scope_share(scope_class) =
    grants_with_scope_class / all_grants
```

Dashboards can show the share of tokens carrying sensitive scopes such as `admin:*`, `payments:refund`, `users:write`, or `secrets:read`. Use a governed, classified **scope class**, never arbitrary client-supplied wildcards.

### 3.2. Scope Usage Rate

To measure usage, define the denominator clearly. For example:

```text
scope_allow_rate =
    allowed_scope_checks
    / (allowed_scope_checks + denied_scope_checks)
```

This ratio describes **recorded scope checks**, not the share of authorized tokens or user success rates. If events are emitted only when scopes are missing, the denominator will be skewed. Instrumentation must emit metrics for both `allow` and `deny`.

Another measure:

```text
scope_request_rate(scope, route) =
    scope checks for (scope, route) / total requests for route
```

This ratio shows which scopes a route typically requires. Do not treat it as proof that scopes were granted properly or that callers hold resource permissions.

### 3.3. Unused Granted Scopes

You can estimate scopes granted yet never seen evaluated within an observation window:

```text
candidate_unused_scopes =
    granted scopes - scopes evaluated during observation window
```

These are only **candidates** for review, never grounds for automatic revocation. A scope might be used only in month-end reporting, incident workflows, or an infrequently active tenant. Before narrowing scopes, cover a full business cycle and check batch/background jobs, API versions, and rare flows.

## 4. Dashboard Layout: Recommended Panels

An operational dashboard can be organized into rows:

### 4.1. Authorization Overview

- Total scope checks over time.
- Allow/deny rate.
- 401 and 403 counts by API/route.
- Top reason codes: `missing_scope`, `wrong_audience`, `tenant_mismatch`, `resource_denied`.
- p50/p95/p99 authorization decision latency.

The goal is spotting broken policy rollouts, under-privileged API clients, or unexpected downstream shifts.

### 4.2. Granted Scopes

- Top granted scope classes by client type.
- Share of tokens carrying sensitive scopes.
- Grants containing more scopes than baseline.
- Scope grants by issuer and token type.
- Scope grant trends following OAuth client configuration changes.

This reflects the Authorization Server/token issuance perspective; avoid counting refresh responses as new users if metrics track sessions or distinct tokens.

### 4.3. Evaluated and Used Scopes

- Top route/scope combinations by check count.
- Allow vs. deny per scope class.
- Scope checks by service, client type, and tenant tier.
- Scopes granted yet absent from the evaluation window.
- Routes whose policies require new or modified scopes.

This panel must rely on policy evaluation rather than inferring usage from claims inside tokens.

### 4.4. Security and Anomalies

- Spikes in requests requiring sensitive scopes.
- Tokens with wrong audience or issuer.
- High volume of 403s from tenant mismatches.
- Clients calling APIs outside baseline scopes/routes.
- Introspection/JWKS errors.
- Policy denials from unapproved workloads or clients.

Never display raw subjects, JWTs, refresh tokens, session cookies, or sensitive claims on dashboards.

## 5. Designing Metrics with Prometheus

Example bounded-label metric set:

```text
authz_scope_checks_total{
  service="orders-api",
  route="orders-read",
  scope="orders:read",
  outcome="allow",
  client_type="workload"
}

authz_scope_checks_total{
  service="orders-api",
  route="orders-read",
  scope="orders:read",
  outcome="deny",
  client_type="web-app"
}

oauth_scope_grants_total{
  issuer="corp-auth",
  scope_class="orders-read",
  client_type="web-app"
}

authn_failures_total{
  service="orders-api",
  reason="wrong_audience",
  token_format="jwt"
}
```

Metric labels must form a **small, controlled value set containing no secrets**. Scopes and routes should come from a standardized registry/policy. If the system allows clients to send arbitrary scope strings, map them to `scope_class` groups or record details in access-controlled logs instead of generating thousands of labels.

### 5.1. Cardinality and Identifying Data

Do not use the following values as Prometheus labels:

- Raw JWTs, access tokens, refresh tokens, `jti`, or session IDs.
- User IDs, emails, or individual subjects.
- Request IDs, trace IDs, or correlation IDs.
- Unbounded tenant IDs when tenant count is large and constantly changing.
- Full URLs containing path parameters, query strings, or user data.
- Client-supplied scope strings if they can produce unbounded values.

High-cardinality labels increase RAM, indexing, storage, and query latency, while potentially exposing sensitive identities or activities. To analyze a specific tenant, use an access-controlled log/event store or a dedicated dashboard filtering by pseudonymized tenant ID with query restrictions.

### 5.2. Sample PromQL Queries

Allow/deny rate by service:

```promql
sum by (service, outcome) (
  rate(authz_scope_checks_total[5m])
)
```

Denial ratio over total scope checks:

```promql
sum by (service) (
  rate(authz_scope_checks_total{outcome="deny"}[5m])
)
/
clamp_min(
  sum by (service) (rate(authz_scope_checks_total[5m])),
  1
)
```

Top routes with scope denials:

```promql
topk(10,
  sum by (service, route, scope) (
    rate(authz_scope_checks_total{outcome="deny"}[15m])
  )
)
```

Authentication failure rate by reason:

```promql
sum by (service, reason) (
  rate(authn_failures_total[5m])
)
```

These queries assume metrics and labels are instrumented as shown. In production, verify metric naming, units, scrape intervals, counter resets, and zero-denominator handling. Do not treat an elevated denial rate as a security incident without cross-checking releases, traffic mix, and policy changes.

## 6. Instrumentation at the Resource Server

The best place to measure scope usage is **where policy is actually evaluated**. Measuring only at the Gateway can miss authorization inside downstream services or ownership-based policies.

Illustrative pseudocode:

```java
AuthorizationDecision authorize(
        VerifiedPrincipal principal,
        RoutePolicy policy,
        ResourceContext resource) {

    boolean hasRequiredScope =
            principal.scopes().contains(policy.requiredScope());

    boolean tenantMatches =
            principal.tenantId().equals(resource.tenantId());

    boolean allowed = hasRequiredScope && tenantMatches;

    metrics.counter("authz_scope_checks",
            "service", "orders-api",
            "route", policy.routeId(),
            "scope", policy.scopeClass(),
            "outcome", allowed ? "allow" : "deny",
            "client_type", principal.clientType()
    ).increment();

    return allowed
            ? AuthorizationDecision.allow()
            : AuthorizationDecision.deny(
                    hasRequiredScope ? "tenant_mismatch" : "missing_scope");
}
```

This is pseudocode to explain instrumentation placement. Production code must:

- Use the system's metrics API (Micrometer/OpenTelemetry/Prometheus exporter).
- Never write raw principals or unbounded tenant IDs into labels.
- Distinguish scope failures from tenant/object policy failures.
- Record metrics for both `allow` and `deny`.
- Never invoke metric builders with arbitrary dynamic labels from requests.
- Never significantly slow down or break authorization solely because a telemetry exporter temporarily fails.
- Avoid incrementing the counter multiple times if a request traverses multiple filters evaluating the same policy; establish a single measurement point with clear semantics.

Telemetry is auxiliary; if the metrics backend fails, authorization must continue enforcing policy accurately. Never allow a request simply because recording a metric failed.

## 7. Distinguishing Authentication Failures from Scope Denials

Scope usage dashboards become misleading if every error is grouped as “scope denied.”

| Outcome | Classification | Dashboard |
|---|---|---|
| Missing token | Authentication failure | 401 / missing credential |
| Invalid JWT signature | Authentication failure | invalid signature |
| Wrong issuer or audience | Authentication failure | invalid issuer/audience |
| Expired or inactive token | Authentication failure | expired/inactive token |
| Valid token lacking scope | Authorization denial | 403 / missing scope |
| Valid token with wrong tenant | Authorization denial | tenant mismatch |
| Sufficient scope but does not own resource | Authorization denial | object policy denial |
| STS/introspection/JWKS timeout | Dependency/verification failure | auth infrastructure error |
| Endpoint lacks a policy | Configuration/security defect | policy missing / deny-by-default |

`401` and `403` have distinct HTTP meanings. Do not include JWT signature errors or audience mismatches in the scope-usage denominator; those are authentication failures. Likewise, a `403` caused by object ownership does not necessarily mean a missing OAuth scope.

## 8. Observing Token Issuance Without Storing Tokens

The Authorization Server can emit metrics when issuing tokens:

- Token issuances by client type, issuer, and scope class.
- Access token refreshes.
- Token exchanges by target audience and scope class.
- Issuance denial rates by reason code.
- Token lifetimes by client/resource group.
- Tokens issued containing sensitive scopes per policy.

**Never record access tokens, refresh tokens, subject tokens, or actor tokens in metrics/logs.** Never store raw JWTs merely to decode them later and populate dashboards. If issuance must be linked to request usage, use correlation IDs or purpose-built pseudonymous grant/session IDs with access controls and retention limits.

With self-contained JWTs, the Authorization Server does not automatically know how many times a token was used after issuance. Usage must be measured at Resource Servers/Gateways. With opaque tokens, introspection shows token status at check time, but does not replace actual API request metrics.

Token exchange also needs dedicated dimensions: target resource/audience, actor type, and scope class. Never use raw request-supplied audiences or scopes as labels.

## 9. Analyzing Scope Over-Provisioning and Excess Permissions

Dashboards help uncover permissions granted more broadly than actual need:

1. List scope classes granted to each client/workload type.
2. Measure per-route scope checks across an observation window covering business cycles.
3. Compare granted scopes against actually evaluated scopes.
4. Flag unobserved scopes as **candidate unused**, never concluding automatically.
5. Review with service owners, OAuth client owners, and business workflow owners.
6. Test policy narrowing in staging, run integration tests, and monitor 401/403s.
7. Narrow scopes incrementally by client group, with rollback and auditing in place.

Example:

| Client Type | Granted Scopes | Observed Scopes | Review Action |
|---|---|---|---|
| `orders-read-worker` | `orders:read`, `orders:write`, `users:read` | `orders:read` | Verify batch/admin flows, then consider removing excess scopes |
| `billing-service` | `payments:read`, `payments:refund` | Both | Retain if refund workflow is legitimate and approved |
| `reporting-app` | `orders:read`, `inventory:read` | `orders:read` | Check inventory reporting cycle before reducing permissions |

Never revoke scopes automatically merely because a dashboard showed zero usage over 7 days. Monthly/quarterly jobs, DR workflows, feature flags, or low-activity tenants may rely on them. Choose observation windows matching business cycles and obtain owner confirmation.

## 10. Alerting: Catching Anomalies Without Noisy Pages

Useful alerts include:

| Alert | Suggested Condition | Response |
|---|---|---|
| Scope denial spike | Denial rate exceeds baseline per service/route across multiple windows | Check policy rollouts, client configs, and traffic shifts |
| Sensitive scope grant spike | Grants carrying sensitive scope classes rise abnormally | Audit OAuth client registrations and approvals |
| Wrong audience spike | Rise in tokens sent to the wrong resource | Check route mappings, token exchange, and clients |
| Tenant mismatch spike | Surge in 403s from tenant mismatch | Check tenant resolution, spoofed headers, and cross-tenant probing |
| Unknown scope | Scopes outside the registry appear | Check client requests or policy drift |
| Introspection latency/errors | p95 or error rate breaches SLO | Inspect Authorization Server, network, and caches |
| JWKS refresh failure | Unable to fetch new keys during rotation | Check issuer metadata, JWKS endpoint, and caches |
| Scope usage drop | Critical route suddenly receives zero requests | Check telemetry, routing, or outages; do not rush to revoke scopes |

Alerts should specify **baseline thresholds, sustained duration, severity, and owner**. A single `403` is not necessarily an attack; clusters of `403`s across the same tenant/route/client or sudden shifts warrant investigation.

Never build alerts on raw user IDs or tokens. When investigating a specific request, use controlled trace IDs/correlation IDs in the log/tracing backend.

## 11. OpenTelemetry: Coordinating Metrics, Logs, and Traces

The three signals play distinct roles:

- **Metrics:** aggregated trends and ratios suited for dashboards and alerts.
- **Logs/events:** structured details for investigating a specific decision; must be redacted and retention-bounded.
- **Traces:** connect requests across Gateways and downstream services, identifying which layer produced a `401`/`403` and authorization latency.

Spans may include safe attributes such as:

```text
service.name = "orders-api"
http.route = "/api/orders/{id}"
authz.outcome = "deny"
authz.reason = "missing_scope"
authz.scope_class = "orders-read"
token.format = "jwt"
token.audience_class = "orders-api"
```

Never add raw `Authorization` headers, JWT payloads, refresh tokens, `jti`, emails, or full subjects to spans. If a principal must be traced across services, use a pseudonymous identifier with a rotation/retention policy, strictly inside access-controlled tracing backends.

Consider sampling carefully: trace sampling can drop rare yet important requests. Metric counters should still record every authorization decision; logs/audits for critical security events may have dedicated sampling policies or no sampling depending on requirements.

## 12. Dashboards for JWTs and Opaque Tokens

A shared dashboard should distinguish verification mechanisms:

| Dimension | JWT | Opaque |
|---|---|---|
| Signature validation | Can be verified locally with public keys/JWKS | Not applicable as an opaque token |
| Issuer/audience | Read from claims after verification | Retrieved from introspection or metadata per contract |
| Expiry | `exp` claim after verification | `exp`/TTL metadata from introspection |
| Revocation | May require denylist/status or waiting for expiry | Usually introspectable via `active` status |
| Key rotation | JWKS refreshes, unknown `kid`, overlap | Not directly tied to opaque tokens; depends on STS authentication |
| Latency | Mostly local once keys are cached | Depends on network/introspection |
| Metrics to watch | Signature failures, wrong `iss`/`aud`, unknown `kid` | Introspection latency, inactive tokens, dependency errors |

Do not collapse all failures into a single `token_invalid_total` metric without a standardized `reason` dimension. Nor should token internals be placed in metrics. Dashboards should make clear the difference between **invalid credentials** and **policy denying an action**.

## 13. Privacy, Security, and Retention

Scope usage can reveal user behavior or system architecture. Even without token values, scopes such as `medical:record:read`, `payroll:write`, or `secrets:read` can be sensitive.

Handling principles:

- Use normalized scope classes/namespaces; avoid embedding personal or tenant data inside scope names.
- Never collect raw JWTs, opaque tokens, refresh tokens, cookies, or client secrets.
- Restrict dashboard visibility by role; per-tenant dashboards require strict tenant isolation.
- Never expose sensitive request details or subjects on shared dashboards.
- Set separate retention periods for metrics, logs, traces, and audit events.
- Use pseudonymization/aggregation for clients/tenants when detailed analysis is needed.
- Protect dashboards, data source credentials, and exports; dashboards themselves are sensitive data surfaces.
- Never put dynamic scopes/tenants/users into unbounded labels.
- Define data deletion/anonymization procedures upon tenant offboarding per retention policy.

Metrics are typically retained longer than traces/logs in aggregated form. However, aggregation does not automatically anonymize data; combinations of service, route, tenant tier, and timestamp can still identify specific activities.

## 14. Testing Scope Usage Dashboards

Dashboards must be tested using requests with known outcomes:

| Scenario | Request | Expected Metric/Event |
|---|---|---|
| Token with sufficient scope | `orders:read` calls GET | Scope check `allow` increments by 1 |
| Token lacking scope | Lacks `orders:write` calls POST | Scope check `deny`, reason `missing_scope` |
| Token with wrong audience | Inventory token calls orders | Authentication failure `wrong_audience`; do not count scope check `allow` |
| Expired JWT | `exp` in the past | Authentication failure `expired_token` |
| Inactive opaque token | Introspection `active=false` | Authentication failure `inactive_token` |
| Tenant mismatch | `tid` mismatches request tenant | Authorization denial `tenant_mismatch` |
| Object ownership mismatch | Alice reads Bob's order | Authorization denial `resource_denied` |
| Unregistered scope | Client sends undeclared/ungranted scope | Policy/configuration event per contract |
| KMS/JWKS/introspection error | Dependency timeout | Dedicated infrastructure failure; do not fold into missing scope |
| Telemetry backend failure | Metrics exporter unavailable | Authorization continues working; requests handled per policy |
| Canary token in request | Send special test token | Raw value never appears in logs/traces/metrics |
| Very large tenant count | Many simulated tenants | Cardinality does not grow per tenant if dimension is disallowed |

Test dashboard queries against low traffic, zero requests, counter resets, deployments/restarts, and missing data. Ratios must handle zero denominators cleanly without displaying misleading `NaN`/`Inf`. Test label cardinality by simulating many clients/tenants and measuring time-series growth.

## 15. Example: Reading the Dashboard and Taking Action

Suppose the dashboard shows:

- `orders:write` grants increased 40% after registering a new OAuth client.
- `orders:write` `allow` checks did not rise proportionally.
- `users:read` continues appearing in tokens for workloads calling only Orders API.
- `wrong_audience` spiked on `inventory-api` after a Gateway rollout.
- 403 `tenant_mismatch` surged within a single tenant tier.

Investigation steps:

1. Correlate timestamps of OAuth client registration changes and the Gateway release.
2. Check whether grant policy accidentally issued overly broad scopes to the new client.
3. Inspect route → audience mappings and token exchange responses; tokens for Inventory must carry the right audience.
4. Check tenant resolution at the Gateway and downstream services, especially client-supplied headers.
5. Confirm whether infrequently used scopes belong to batch jobs/features that have not run during the observation window.
6. Test narrower policies in staging, run integration/security tests, and roll out per client group.
7. Monitor 401/403s, business errors, latency, and rollback thresholds.

Dashboards do not automatically decide which scopes to revoke. They provide evidence for **service owners, security owners, and OAuth client owners** to review under least privilege.

## 16. Production Implementation Checklist

1. **Define semantics:** separate granted scope, requested scope, evaluated scope, and authorization outcome.
2. **Measure at the right point:** instrument at the issuer for grants; at the resource server/policy engine for usage and allow/deny.
3. **Standardize reasons:** `missing_scope`, `wrong_audience`, `expired_token`, `tenant_mismatch`, `resource_denied`, `dependency_error`.
4. **Design low-cardinality metrics:** service, route, scope class, client type, outcome; avoid user/token/request IDs and unbounded dynamic tenants.
5. **Protect data:** never log tokens, refresh tokens, `Authorization` headers, raw claims, or secrets.
6. **Separate JWT/opaque:** measure JWKS/signature and introspection/inactive status via their respective mechanisms.
7. **Contextual dashboards:** grants, usage, denials, latency, sensitive scopes, and release trends.
8. **Baseline-driven alerts:** scope denial spikes, sensitive grant spikes, audience mismatches, tenant mismatches, and dependency errors.
9. **Review unused scopes:** observe full business cycles, confirm with owners, test in staging, and maintain rollback plans.
10. **Test observability:** allow/deny events, exporter outages, cardinality, redaction, zero-denominator queries, and retention.
11. **Dashboard access control:** tenant isolation, RBAC, access auditing, and appropriate retention.
12. **Never fail open:** telemetry failures must never alter authorization decisions.

**Core principle:** A scope usage dashboard is meaningful only when it accurately measures the gap between **granted permissions** and **permissions actually evaluated on API calls**. Data must suffice to surface excess privileges and anomalies without containing tokens or sensitive identifiers and without compromising cardinality or privacy.

### Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access tokens, and authorization grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport and authentication/authorization errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` status and token metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and expiration.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security recommendations.
- [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metric instruments and aggregation.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): conventions for traces, metrics, and attributes.
- [Prometheus — Naming](https://prometheus.io/docs/practices/naming/): metric and label naming conventions.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): instrumenting applications and avoiding high metric cardinality.
