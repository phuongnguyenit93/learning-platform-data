# Introspection Endpoint Availability

## 1. Role of the Introspection Endpoint

In OAuth 2.0, the **token introspection endpoint** allows a protected resource to query the Authorization Server for a token's active state and metadata. This mechanism is defined in RFC 7662. The Resource Server sends the token to the introspection endpoint via an authenticated request; the Authorization Server returns whether the token is currently active and, if authorized, attributes such as subject, client, audience, scope, and expiration.

Introspection is commonly used with **opaque access tokens**, because Resource Servers cannot locally decode and verify them as signed JWTs. It can also be used for JWTs when an architecture needs centralized state checks or rapid revocation support.

For example, `orders-api` receives a request carrying `Authorization: Bearer T`. Before processing, the API calls `https://auth.example.com/oauth2/introspect` to validate `T`. If a valid response indicates `active=true` with matching audience and scope, the API proceeds to order authorization checks. If `active=false`, the API rejects the credential. If the introspection endpoint is unreachable, the API cannot tell whether the token remains valid; this is an **authentication dependency failure**, which must be handled differently from an inactive token.

The topic **Introspection endpoint availability** focuses on reliable operation of this dependency: high-availability architecture, timeouts, caching, circuit breakers, capacity, monitoring, SLOs, and incident response. Within module SECURITY_TOKEN_SECURITY_FUNDAMENTALS, availability must be balanced against token lifecycle correctness, particularly revocation, audience, scope, and token theft risk.

**Operational principle:** accept requests only with a trustworthy validation decision. Never convert timeouts, network failures, or malformed responses into `active=true`; simultaneously, avoid telling users their token is invalid when the Authorization Server is actually experiencing an outage.

## 2. Request Flow and Distinct Outcomes

```mermaid
sequenceDiagram
    autonumber
    participant C as API Client
    participant R as Orders Resource Server
    participant I as Introspection Endpoint
    participant D as Token Store
    C->>R: API request + Bearer opaque token
    R->>I: POST /introspect (token=T), authenticated client
    I->>D: Lookup token state and metadata
    D-->>I: Active / inactive + claims
    I-->>R: HTTP 200, active=true/false
    R->>R: Validate audience, scope, tenant and resource policy
    R-->>C: 2xx / 401 / 403
```

Three outcome classes must be distinguished:

| Situation | Introspection Result | Resource Server Behavior |
|---|---|---|
| Token missing, expired, or revoked | HTTP 200 with `active=false` per RFC 7662 | Reject token; API typically returns 401 |
| Token active, matching audience, insufficient scope | HTTP 200 with `active=true` and metadata | Deny access; API typically returns 403 |
| Introspection endpoint timeout, DNS/TLS error, or 5xx | No valid decision | Fail closed; report dependency error, typically 503/502 per API contract |
| Resource Server mis-authenticates to introspection endpoint | Typically receives client authentication error, e.g., 401 from Authorization Server | Treat as service configuration/credential error; do not pass raw status through as end-user 401 |
| Response violates schema or lacks `active` | No valid decision | Fail closed and log protocol/dependency error |

**HTTP 200 + `active=false` is not an outage.** The Authorization Server responded validly and confirmed the token is inactive. Conversely, a timeout does not mean the token is inactive; the system simply could not determine state.

For APIs serving users or other services, status mapping should be explicit:

- 401 for missing or invalid credentials.
- 403 for authenticated principals lacking permissions.
- 503/502 for unavailable authentication dependencies or invalid upstream responses, per API contract.

If every introspection failure becomes 401, clients may enter login or refresh loops while the real fault lies in the Authorization Server. If dependency errors become 200, the system risks accepting unverified tokens.

## 3. Introspection Endpoint per RFC 7662

The Resource Server sends an HTTP POST to the introspection endpoint using `application/x-www-form-urlencoded`. The required parameter is `token`; `token_type_hint` may be included as a hint for token type.

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

This is a protocol example with placeholders. In production:

- Call the endpoint over HTTPS and verify hostname/certificate.
- The Resource Server must authenticate to the Authorization Server via a supported method, such as client authentication, mTLS, or `private_key_jwt`.
- Each API/resource server should have its own client identity, least privilege, and credential rotation capability.
- Never place tokens in URLs or query strings.
- Never log request bodies, Authorization headers, or responses containing token metadata.
- Never take introspection URLs from client requests; obtain the endpoint from trusted configuration.

A successful response always requires the boolean `active` field. When active, the Authorization Server may return additional metadata permitted for the introspection client:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "web-client",
  "token_type": "Bearer",
  "exp": 1795400300,
  "iat": 1795400000,
  "sub": "user-1842",
  "aud": ["orders-api"],
  "iss": "https://auth.example.com/"
}
```

This is an illustrative response. Not every server returns every claim; each Resource Server must define which fields are mandatory in its contract. When inactive, RFC 7662 recommends returning only `active=false`, avoiding metadata leaks for tokens not authorized for introspection.

Introspection clients should receive only the metadata needed for verification and authorization. Avoid returning user profile fields, session internals, or sensitive claims unnecessary for the API.

## 4. High-Availability Architecture for Introspection

Introspection often sits on the synchronous path of every API request. If the endpoint or token store goes down, multiple Resource Servers can fail together. An HA architecture must protect both the HTTP layer and the token state data.

Layers to consider:

1. **Multiple introspection instances:** run multiple replicas behind a load balancer, distributed across nodes/availability zones.
2. **HA token state store:** database/cache holding token state with tested replication, backups, and failover.
3. **Connection pools:** bound connections from Resource Servers; avoid fresh TCP/TLS handshakes per request.
4. **Deadline-aware timeouts:** set short connect/read/overall timeouts fitted inside the API request budget.
5. **Circuit breakers and bulkheads:** prevent a failing dependency from exhausting thread/connection pools across the entire service.
6. **Bounded caching:** reduce introspection load when policy permits, without exceeding revocation latency requirements.
7. **Multi-region strategy:** define how replication and revocation propagation operate across regions.
8. **Graceful deployment:** readiness probes admit traffic only once ready; rolling deployments preserve capacity.

Reference diagram:

```mermaid
flowchart TB
    RS1["Orders API replicas"] --> LB["Internal load balancer"]
    RS2["Payments API replicas"] --> LB
    LB --> I1["Introspection instance A"]
    LB --> I2["Introspection instance B"]
    LB --> I3["Introspection instance C"]
    I1 --> TS["HA token state store"]
    I2 --> TS
    I3 --> TS
    TS --> R["Replication / backup / recovery"]
```

Multiple HTTP instances are insufficient if all depend on a single-point database. Monitor capacity and failure domains across token stores, key services, networking, DNS, certificates, secret managers, and load balancers.

### 4.1. Stateless Endpoint and Stateful Dependency

The introspection application itself can run statelessly for easy horizontal scaling, but determining `active` generally requires querying token/session state or caches. Bottlenecks can therefore shift from web nodes to databases, Redis, revocation stores, or downstream identity services.

Measure latency and error rates separately for each dependency. Measuring only overall HTTP responses can hide whether failures originate in connection pools, the token database, replication lag, or KMS.

### 4.2. Readiness, Liveness, and Startup

- **Liveness:** confirms the process is alive and able to continue running; avoid tying liveness to deep token-database queries that cause mass container restarts during brief DB blips.
- **Readiness:** determines whether an instance can accept traffic; may verify essential dependencies using appropriate timeouts and cached state.
- **Startup probe:** for applications needing startup time to load configuration, keys, or connection pools.

Never use a public health endpoint to introspect real tokens. Health checks should verify component health without issuing or exposing credentials.

## 5. Timeouts, Retries, and Circuit Breakers

Introspection is a synchronous dependency. Overly long timeouts pin requests and connections in waiting states; overly short timeouts trigger false outages under normal latency variance. Choose timeouts from latency percentiles and overall API deadlines.

Example budget:

```text
API request deadline:             1500 ms
Introspection connect timeout:     150 ms
Introspection response timeout:    350 ms
Policy evaluation budget:          100 ms
Remaining time for business work:  900 ms
```

These numbers are purely illustrative to show budget allocation; production targets must be measured and chosen against system SLOs.

**Retry carefully:**

- Retry only clearly transient network/5xx/429 errors, with very few attempts and remaining deadline budget.
- Never retry `active=false` as if it were a network fault.
- Never repeatedly retry `invalid_client`, `invalid_request`, or configuration errors.
- Honor valid `Retry-After` headers without exceeding request deadlines.
- Use exponential backoff with jitter; avoid synchronized retry storms from thousands of Resource Servers.
- Introspection POST requests are operationally safe to retry because lookup does not mutate tokens, yet retries still amplify load; keep them strictly bounded.

**Circuit breakers** open when a dependency crosses error/latency thresholds, preventing requests from piling onto a struggling Authorization Server. When open, the Resource Server cannot validate uncached tokens; default behavior must fail closed and return a dependency error. Never use an open circuit breaker as a pretext to accept unverified tokens.

**Bulkheads** isolate thread/connection pools for introspection from other outbound dependencies. An Authorization Server outage must not exhaust worker threads or HTTP connections across the entire application.

## 6. Caching Introspection: Trading Availability Against Revocation Latency

Caching is a common way to cut introspection call volume, yet caching `active=true` means Resource Servers may keep accepting a token after the Authorization Server has revoked it.

Example:

```text
t0: introspection returns active=true
t1: Resource Server caches result for 60 seconds
t2: Authorization Server revokes token
t3: Resource Server receives same token on another request
t4: cached active=true may still be used until cache expires
```

Cache TTL must therefore tie directly to the **revocation SLA**. If revoked tokens must stop working within 20 seconds of revocation, positive caches cannot use a 5-minute TTL. Account for replication delay, clock skew, invalidation propagation, and in-flight requests as well.

### 6.1. Recommended Caching Rules

- Positive TTL must never exceed remaining time until `exp`.
- Positive TTL must stay within the stale-authorization budget approved by the security owner.
- If a token lacks a clear `exp` or required contract metadata, do not cache long; reject the token if the field is mandatory.
- Very short negative caching of `active=false` may reduce repeated lookups, provided tight cache keys prevent cross-token collisions.
- Never cache timeouts/5xx as `active=false`; those are dependency failures, not token outcomes.
- If the Authorization Server emits revocation events, invalidate caches early; still retain a maximum TTL as a backstop if events are dropped.
- Never key a shared cache solely by `sub` or `client_id`; state must bind to the specific token and trust context.

### 6.2. Never Store Raw Tokens as Observable Cache Keys

Internal caches must distinguish tokens without exposing raw tokens in key logs, metrics, or dashboards. Compute an HMAC with a server-side secret over the token to derive a cache-key fingerprint. Never use unkeyed hashes on low-entropy tokens or roll custom token encryption.

Cached values may include `active`, audience, scope, and expiry; enforce read permissions, encryption at rest per requirements, TTLs, and eviction. Never share caches across issuers/resource servers with different policies unless keys include the full trust context.

### 6.3. Local JWT Validation vs. Opaque Introspection

| Criterion | Locally Verified JWT | Opaque Token + Introspection |
|---|---|---|
| Per-request dependency | Normally no AS call once JWKS is cached | Normally requires introspection on cache miss |
| Revocation | Requires denylist/status mechanism or waiting for expiry | Centralized state checking available |
| Availability | Low online introspection dependency | Depends on endpoint and token store |
| Latency | Usually low once keys are cached | Adds network round trip |
| Metadata | Claims embedded inside verified token | Metadata returned by introspection |
| Key trade-off | Harder to revoke instantaneously | Requires HA, caching, and introspection capacity |

Neither option fits every system. JWTs suit high-traffic APIs with short token lifetimes; opaque tokens suit centralized state control. A system can also combine both approaches based on resource sensitivity.

## 7. Securing the Introspection Endpoint

The introspection endpoint is a sensitive API: unprotected endpoints allow attackers to probe tokens or generate heavy load.

Key requirements:

- Only Resource Servers/authorized clients may call it; authenticate clients per trusted configuration.
- Enforce TLS; consider mTLS for service-to-service communication.
- Scope authorization per client: each client may introspect only relevant tokens/issuers/resources.
- Enforce rate and concurrency limits per client, IP/network zone, and globally.
- Bound request body size, form fields, and processing timeouts.
- Never leak token metadata to unauthorized introspection clients.
- Never log `token`, `Authorization`, client secrets, or raw responses.
- Use internal endpoints/network policies where appropriate; still authenticate clients even inside private networks.
- Introspection endpoint URLs must come from static configuration or trusted issuer metadata, never caller-controlled input.
- Rotate introspection client credentials and TLS certificates on schedule.

Protect introspection client credentials like any service credential. If `orders-api`'s credentials leak, attackers can probe tokens within that client's scope. Avoid sharing one client secret across all microservices when separate identities can contain blast radius.

## 8. Response Handling and Fail-Closed Semantics

Resource Servers should classify introspection responses before constructing an Authentication object:

| Response/Exception | Meaning | Handling |
|---|---|---|
| HTTP 200, `active=true`, valid schema | Token confirmed active | Proceed to validate issuer/audience/scope/tenant per contract |
| HTTP 200, `active=false` | Token inactive | 401 |
| HTTP 200 missing `active` or wrong types | Non-compliant response | Fail closed; log introspection protocol error |
| HTTP 401 from introspection (bad client auth) | Resource Server credential/config fault | Report dependency/configuration error; do not blame end user |
| HTTP 429 | Rate limited | Follow bounded retry policy; if no decision, fail closed |
| HTTP 5xx, timeout, DNS/TLS error | Dependency unavailable | 503/502 per API contract |
| `active=true` with wrong audience or missing required metadata | Token unsuitable for resource server or incomplete response | Reject; classify authn/authz per policy |
| Malformed response body | No trustworthy decision | Fail closed |

**Fail closed** means never granting access to data if the token cannot be verified. It does not mandate returning 401 for every dependency error; in practice, 503 is often more accurate so clients know to retry after recovery.

Never use a fallback like "if introspection fails, accept any parseable token." Opaque tokens have no offline validation basis. For JWTs, if an offline local validation fallback is desired, design it explicitly as an audited mode reviewing trust keys, revocation lag, audience, and lifetimes—never enable it casually on endpoint timeouts.

## 9. Spring Security Resource Server with Opaque Tokens

Spring Security supports opaque token introspection. An illustrative Spring Boot configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-api
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Property names and capabilities vary across Spring Boot/Spring Security versions. Inject secrets from a secret manager or equivalent protection—never commit them to YAML.

The Resource Server uses an introspector to extract principals/authorities from the response. Confirm:

- `active=false` is treated as an invalid token.
- `scope` maps to authorities per contract.
- `aud`/`iss` and tenant claims are validated; never assume every introspector enforces application audience automatically.
- Timeouts, connection pools, and error mappings are configured.
- Dependency failures are not converted into end-user 401s when the API contract distinguishes 503.
- Logs/traces omit form bodies and Bearer tokens.

### 9.1. Custom Introspector and Dependency Error Handling

If custom timeouts, retry budgets, caching, or error mapping are needed, wrap `OpaqueTokenIntrospector` with a dedicated adapter. Distinguish:

- Inactive/invalid token → authentication failure.
- Authorization Server unavailable or protocol error → authentication service/dependency failure.
- Active token lacking authorities → access denied.

In Spring Security, a custom `AuthenticationEntryPoint`/exception handler may be needed to map authentication infrastructure failures to 503 per API contract. Never catch all exceptions and emit an identical 401. Test the exact implementation through the live security filter chain of your version.

## 10. Capacity Planning for Introspection Traffic

If every API request calls introspection, requests to the Authorization Server track API cache misses. Across microservices, both the Gateway and downstream services might introspect the same token, multiplying load quickly.

A simple estimate:

```text
introspection_RPS =
    API_RPS × fraction_of_requests_requiring_lookup
```

Example:

```text
API traffic:                         8,000 requests/second
Cache hit ratio:                     90%
Requests needing introspection:        10%
Expected introspection traffic:        800 requests/second
```

This is only an illustrative sizing example; production planning must include bursts, retries, token exchanges, background jobs, cold caches, and multi-hop verification.

Capacity planning requires:

1. Measuring normal and peak RPS per Resource Server client.
2. Measuring cache hit/miss ratios and TTLs.
3. Measuring p50/p95/p99 latency, CPU, memory, connection pools, and DB query latency.
4. Testing load during cold caches or simultaneous Resource Server restarts.
5. Testing node/AZ and token store failovers.
6. Bounding concurrency, request size, and per-client rates.
7. Leaving headroom for key rotation, incident response, and traffic surges.
8. Checking retry amplification when the Authorization Server returns 429/503.

Do not scale solely on introspection web-node CPU; token databases and networks can saturate first. Load-test with both valid and inactive token fixtures to exercise both branches without using real production tokens.

## 11. Observability: Metrics, Logs, and Traces

Monitor introspection availability with aggregate signals:

| Metric | Meaning |
|---|---|
| `oauth_introspection_requests_total` | Introspection request count by client/outcome/status class |
| `oauth_introspection_duration_seconds` | Request processing latency |
| `oauth_introspection_errors_total` | Timeouts, 5xx, TLS/DNS, protocol errors |
| `oauth_introspection_active_total` | Count of `active=true` results |
| `oauth_introspection_inactive_total` | Count of `active=false` results |
| `oauth_introspection_client_auth_failures_total` | Resource Server client authentication failures |
| `oauth_introspection_cache_hits_total` | Cache hit count |
| `oauth_introspection_cache_misses_total` | Cache miss count triggering endpoint calls |
| `oauth_introspection_cache_staleness_seconds` | Age of cached metadata when used |
| `oauth_token_store_query_duration_seconds` | Token state store query latency |
| `oauth_introspection_inflight_requests` | Current in-flight requests |

Restrict metric labels to bounded values such as `resource_server`, `region`, `outcome`, `status_class`, `error_type`, and `token_format`. Never place raw tokens, `jti`, subjects, emails, session IDs, or Authorization headers into metric labels.

Logs may record:

```json
{
  "event": "oauth_introspection",
  "resource_server": "orders-api",
  "outcome": "dependency_timeout",
  "status_class": "timeout",
  "duration_ms": 351,
  "region": "ap-southeast",
  "trace_id": "trace-123"
}
```

This is an illustrative event. Never log request bodies containing `token`, client secrets, full responses, or raw JWTs. When auditing a specific token is required, use a dedicated, access-controlled correlation/audit identifier that cannot act as a credential.

### 11.1. Availability SLI/SLO

One useful SLI measures the proportion of eligible Resource Server introspection requests receiving a **valid protocol decision**:

```text
introspection_decision_availability =
    valid_protocol_responses (active=true or active=false)
    / eligible_introspection_requests
```

HTTP 200 with `active=false` is a successful availability decision; it is not an endpoint failure. HTTP 200 with a malformed body, timeouts, 5xx responses, or client authentication failures do not yield valid decisions.

Define separate SLIs for latency and token-store dependencies. Concrete SLOs (e.g., 99.9% monthly, p95 below a target) must be set by service owners from business requirements rather than copied from example numbers.

### 11.2. Alerting

Alerts worth considering:

- Sustained rise in timeouts/5xx rates.
- p95/p99 introspection latency exceeding budget.
- Spike in `active=false`—may indicate token issues/revocations or anomalous traffic; investigate rather than assuming outage.
- Rising client authentication failures—often signals botched secret/certificate rotation.
- Rising JWKS/introspection metadata or token store replication lag.
- Sudden drop in cache hit ratio post-deploy.
- Connection pool saturation or rising in-flight requests.
- SLI error-budget burn exceeding thresholds.

Alerts require an owner, severity, runbook, and dashboard link. Never include tokens or sensitive user data in alert notifications.

## 12. Failure Testing and Chaos Scenarios

Availability must be verified via controlled failure injection in test/staging environments.

| Scenario | Expectation |
|---|---|
| One introspection replica stops | Load balancer routes traffic to healthy replicas |
| One availability zone loses connectivity | Service continues within remaining capacity; no full endpoint outage |
| Token database slows down | Timeouts remain bounded; pools do not exhaust indefinitely |
| Token database failover | Failures remain bounded; revoke/active state converges within SLA |
| Introspection DNS fails | Resource Server fails closed and reports dependency error |
| TLS certificate expired/wrong hostname | Connection rejected; TLS verification never disabled as a quick fix |
| Authorization Server returns 429 | Client rate-limits/backs off; no retry storm |
| Endpoint returns 503 | API rejects unverified tokens; surfaces dependency error |
| HTTP 200 `active=false` | API returns 401 per contract, does not retry like an outage |
| HTTP 200 missing `active` | Fails closed, protocol error |
| Wrong Resource Server client secret | Configuration alert fires; not reported as invalid user token |
| Cold cache start | Traffic stays within capacity; single-flight/rate limiting protects STS |
| Cache holds stale active after revoke | Staleness stays within revocation SLA |
| One region experiences revocation lag | Behavior matches consistency policy and is measured |
| Metrics exporter stops | Authentication continues per policy; never fails open |

Tests should assert HTTP responses, latency, retry counts, circuit state, token store calls, and telemetry. Confirming an API returns 503 is insufficient if stale cache entries still let revoked tokens through silently.

## 13. Introspection Endpoint Outage Runbook

When alerts report introspection unavailable:

1. **Determine scope:** single Resource Server, single region, entire Authorization Server, or token store.
2. **Inspect signals:** HTTP 5xx/timeouts, DNS, TLS certificates, load balancer health, connection pools, database latency, and replication.
3. **Separate inactive tokens from dependency errors:** verify whether HTTP 200 `active=false` responses occur; do not cite API 401 counts as proof of an endpoint outage.
4. **Inspect circuit breakers/caches:** circuit state, cache age, hit ratio, and TTLs; never extend stale TTLs arbitrarily.
5. **Relieve pressure:** apply rate limits, temporarily curb retries, and bound concurrency; never disable client authentication or TLS.
6. **Restore dependencies:** failover replicas/stores per runbook, check readiness and connectivity from Resource Servers.
7. **Verify token status:** test with valid canary tokens and revoked tokens per test procedures to confirm accurate active/inactive decisions.
8. **Monitor recovery:** track latency, error rates, cache refreshes, circuit half-open transitions, and API 401/403/503 rates.
9. **Document incident:** record start/end timestamps, scope, root cause, maximum staleness, and actions taken.

During an outage, never change policies to "let all requests through." Any approved degraded mode must be strictly scoped by resource type, audience, token lifetime, cache age, and business risk, with auditing, expiration, and automatic return to normal mode. The default when a token cannot be verified is to deny access.

## 14. Endpoint Testing Example with `curl`

In an authorized test environment, responses can be checked with:

```bash
curl --silent --show-error \
  --connect-timeout 2 \
  --max-time 4 \
  --user "orders-api:${INTROSPECTION_CLIENT_SECRET}" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=${TEST_OPAQUE_ACCESS_TOKEN}" \
  "https://auth.test.example.com/oauth2/introspect"
```

Environment variables above are placeholders. Never run commands with production tokens or print secrets into terminals or CI logs. In production, prefer secure client authentication and secret managers; the Basic example illustrates syntax only, not a mandatory auth method.

Checks to verify:

- HTTP status and response schema.
- `active` field is a boolean.
- When active, audience/scope/expiry match the API.
- Connection and response times stay within timeout budgets.
- No tokens or secrets appear in captured outputs/logs.
- Revoked tokens return `active=false` within the revocation SLA.

## 15. Production Deployment Checklist

1. **Secure endpoint:** HTTPS, Resource Server client authentication, least privilege, rate limits, and request-size limits.
2. **Deploy HA:** multiple instances/AZs, load balancing, HA token store, and tested recovery.
3. **Set timeouts:** connect/read/overall timeouts aligned with deadlines; bounded pools and concurrency.
4. **Controlled retries:** retry transient errors only, with jitter/deadlines; never retry `active=false` or `invalid_client`.
5. **Fail closed:** never accept tokens without a valid introspection decision.
6. **Distinguish statuses:** inactive token → 401; insufficient permissions → 403; dependency outage → 503/502 per contract.
7. **Cache per revocation SLA:** TTL within token expiry and stale-authorization budget; never cache errors as inactive.
8. **Protect cache:** keys/fingerprints avoid exposing raw tokens, isolate issuer/resource contexts, and enforce access control.
9. **Monitor:** availability, latency, active/inactive counts, client auth failures, token-store health, cache hit/staleness, and saturation.
10. **Failure testing:** replica/AZ outage, DB failover, DNS/TLS, 429/503, cold caches, revocation propagation, and secret rotation.
11. **Runbooks:** owners, escalation, rollback, degraded-mode approval, and recovery verification.
12. **Telemetry hygiene:** never log tokens, Authorization headers, client secrets, or raw introspection responses.

**Core principle:** The introspection endpoint is part of the security control plane. It must remain highly available so Resource Servers can verify tokens, yet whenever verification is impossible, uncertainty must never turn into access. HA, timeouts, caching, and failover must serve one goal: **ensuring availability while preserving accurate token state and bounded revocation latency**.

### Standard References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection protocol, request, response, and `active`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, token endpoint, and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing Bearer tokens and error handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP statuses, timeout semantics, and responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security recommendations.
- [Spring Security — Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring opaque token introspection.
- [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): instrumenting availability, latency, and error rates.
