# Resource Server Runbook

A **Resource Server (RS)** protects APIs using OAuth 2.0 Bearer access tokens. When a token is **opaque**, the RS cannot read and verify claims itself like a JWT access token under its corresponding profile. The RS typically calls the **Authorization Server (AS)** via **Token Introspection (RFC 7662)**, or uses verified metadata that is still fresh according to the cache/revocation policy.

In production, incidents can manifest as mass 401 API responses; slow or timing-out AS introspection; RS connection pool exhaustion; RS credentials rejected by the AS after rotation; cache retaining an active state after a token has been revoked; one tenant impacting another tenant; or Spring Security mapping dependency errors in a way that causes clients to retry continuously.

The lesson **“Resource Server Runbook”** belongs to the **Operations** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. This document provides investigation and recovery procedures for operations, SRE, platform, security, and application teams. Its scope covers RFC 7662 introspection, token state, scope, audience, expiration, revocation, cache, AS caller authentication, TLS, connection pools, Spring Security Servlet/WebFlux, gateway, multi-tenant isolation, telemetry, and incident response.

**Overarching principle:** an AS connection error does not prove a token is invalid; HTTP 200 does not prove a token is active; an active token does not prove the audience/scope is appropriate; a cache hit does not prove a token has not been revoked. When the RS lacks trustworthy verification evidence under policy, the RS must **fail closed**: do not create a principal, do not grant permissions, and do not execute business operations.

> **Use this runbook in an authorized environment.** URLs, tokens, client IDs, traces, commands, and data in the examples are all synthetic. Do not put bearer tokens, refresh tokens, client secrets, or raw introspection bodies into terminal history, tickets, chat, logs, traces, or dashboards.

## 1. Scope and operational objectives

The runbook applies when:

- The API is protected by an OAuth 2.0 opaque access token.
- Spring Security Resource Server uses OpaqueTokenIntrospector or ReactiveOpaqueTokenIntrospector, or an equivalent implementation.
- The RS calls the AS over a trusted configured HTTPS introspection endpoint.
- There may be a positive/negative cache, trusted revocation deny overlay, event bus, and multiple RS instances/regions.
- The API has policies for scope, audience/resource, issuer, tenant, expiration, DPoP, or mTLS binding.

Incident response objectives:

1. Restore service within security policy boundaries.
2. Distinguish invalid tokens from AS/network/RS integration failures.
3. Do not fail open when a token cannot be verified.
4. Prevent stale positive cache from allowing a revoked token.
5. Bound retries, concurrency, and blast radius.
6. Protect credentials/PII throughout the entire investigation.
7. Confirm system recovery with synthetic probes and metrics.
8. Record root cause, corrective actions, and regression tests.

### 1.1. Components in the flow

~~~mermaid
flowchart LR
    C["Client / BFF"] --> G["Gateway / Ingress"]
    G --> R["Resource Server<br/>Spring Security"]
    R --> K["L1/L2 token cache<br/>trusted deny overlay"]
    R -->|cache miss| H["HTTP client pool"]
    H --> A["Authorization Server<br/>RFC 7662 endpoint"]
    A --> DB["AS token state / database"]
    A --> BUS["Revocation event outbox"]
    BUS --> K
    R --> P["Scope / audience / tenant / ACL"]
    P --> API["Business API"]
    R -.-> O["Metrics / traces / audit"]
    A -.-> O
~~~

### 1.2. Division of responsibilities

| Component | Primary responsibility | Signals to observe |
| --- | --- | --- |
| Client/BFF | Send Bearer token for the right resource, handle 401/403/503 | Missing/invalid header, refresh loop |
| Gateway | Route, TLS, deadline, rate limit | 401/403/429/502/503/504, retries |
| Resource Server | Extract token, introspect, validate, authorize | Auth decisions, pool, cache |
| HTTP client | Call AS and manage connections/timeouts | DNS/TCP/TLS/read/pool |
| Authorization Server | Authenticate RS caller, check token state, return metadata | Caller errors, active/inactive, DB |
| Cache/deny store | Hold verified metadata and revoke markers | Freshness, TTL, lag, eviction |
| Event bus | Distribute trusted revocation events | Publish/consumer lag/gaps |
| Platform/SRE | Network, runtime, capacity, observability | Pod/region, DNS, CPU, saturation |
| Security/IAM | Token policy, caller permissions, rotation, revocation | Issuer/aud/scope, secret lifecycle |

### 1.3. What the runbook does not allow

- Do not disable authentication or change protected routes to permitAll to restore traffic.
- Do not accept stale active:true outside approved policy.
- Do not treat timeouts/HTTP 503 as active:false.
- Do not fabricate ROLE_ADMIN, SCOPE_*, or a fallback principal.
- Do not send raw tokens to an untrusted configured issuer/AS.
- Do not disable TLS certificate/hostname verification.
- Do not share principals/authorities across different tokens.
- Do not delete deny markers or negative state just to reduce 401s without identifying the root cause.

## 2. Standard authentication flow and error semantics

### 2.1. RFC 7662 single-token request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
~~~

RFC 7662 defines a single token parameter for the token being introspected. token_type_hint is a hint; it does not replace token type checking and is not a batching mechanism.

### 2.2. AS returns active

~~~json
{
  "active": true,
  "sub": "synthetic-user",
  "client_id": "orders-client",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
~~~

active=true is a necessary condition, not the entire authorization decision. The RS must also validate metadata against the AS–RS contract and policy: issuer, audience/resource, expiration, scopes, tenant, sender constraint, route, and domain ACL.

### 2.3. AS returns inactive

~~~json
{"active": false}
~~~

HTTP 200 with active:false is a valid introspection response for an inactive/unrecognized/not-visible token under policy. The RS typically rejects the Bearer token with 401 invalid_token. Do not treat this as an AS outage.

### 2.4. No conclusion from AS

Examples:

- DNS/connect/TLS/read timeout.
- HTTP 429 or 5xx.
- Wrong RS caller credential (AS HTTP 401/403).
- Malformed/truncated JSON.
- Redis deny lookup unreachable.
- Circuit breaker OPEN and no fresh trusted cache.

This is an **unknown/dependency failure** state. The RS must fail closed, though the HTTP response may be mapped to 503/504 according to the API contract and Spring Security exception handling. Do not automatically convert it into active:false or insufficient_scope.

### 2.5. Quick triage table

| Observation | Meaning | Common client-facing decision |
| --- | --- | --- |
| AS HTTP 200 + active:true, valid metadata | Token active per AS | Proceed to scope/domain checks |
| AS HTTP 200 + active:false | Token inactive | 401 invalid_token |
| AS active but missing scope | Token valid, insufficient permissions | 403 insufficient_scope |
| AS active but wrong audience | Token not intended for this RS | Deny, typically 401/403 per contract |
| AS active but expired | Token expired | 401 invalid_token |
| AS HTTP 401/403 due to RS caller | RS→AS integration/credential failure | Dependency failure; not an invalid user token |
| AS HTTP 429 | AS rate limit | Bounded retry/fail closed |
| AS HTTP 5xx/timeout | No conclusion on token | Fail closed, typically 503/504 |
| JSON missing/invalid active | Protocol error | Fail closed |
| Trusted deny marker | Token revoked | Deny immediately |

## 3. Initial response procedure: first 5–15 minutes

### 3.1. Step 1 — Determine impact scope

Collect **non-sensitive** information:

- API/service alias and route template.
- Environment, region, cluster, pod/instance.
- Start time and recent changes (deploy, AS config, secret rotation, network policy).
- HTTP status distribution 401/403/429/503/504.
- Auth decision metrics: verified, invalid, dependency_unknown.
- AS attempt latency/status, cache hit/miss, retry count.
- Issuer alias/resource alias, not raw issuer URLs sent by clients.
- Number of affected tenants/services by trusted bounded tier.

Do not ask users to paste Bearer tokens into tickets/chat. If a request needs to be identified, use a trace ID/request ID that is approved for sharing.

### 3.2. Step 2 — Locate the failure boundary

~~~mermaid
flowchart TD
    A["Auth failures reported"] --> B{"AS active:false increased?"}
    B -->|Yes| C["Check token lifecycle / expiry / revocation / wrong resource"]
    B -->|No| D{"AS 401/403 caller errors?"}
    D -->|Yes| E["Check RS credentials / caller permissions / rotation"]
    D -->|No| F{"AS 429/5xx/timeouts?"}
    F -->|Yes| G["Check AS health, network, pool, retry and deadlines"]
    F -->|No| H{"Cache/deny/event store errors?"}
    H -->|Yes| I["Check cache freshness and revocation propagation"]
    H -->|No| J["Check RS validator, scope mapping, gateway and domain ACL"]
~~~

### 3.3. Step 3 — Confirm fail-closed behavior

Use authorized synthetic probes or integration checks:

- AS unavailable + cache miss → no authenticated principal.
- Token inactive → denied.
- Token active but wrong audience → denied.
- Token active missing scope → denied with scope semantics.
- Revoked token + trusted deny marker → denied.
- Controller/service/repository must not run when authentication has not succeeded.

If a request is found to be allowed without a trusted token state, handle it as a **security incident**, not just a performance incident.

### 3.4. Step 4 — Open an incident and assign owners

Assign an Incident Commander (IC), RS owner, AS/IAM owner, platform/network owner, and security representative depending on severity. One person coordinates; each owner provides evidence at their boundary. Avoid multiple teams modifying configs concurrently without a rollback record.

### 3.5. Step 5 — Preserve evidence safely

Save trace IDs, metric snapshots, timestamps, pod/region, status classes, deployment versions, and safe error enums. Redact Authorization headers, form bodies, client secrets, raw AS responses, and PII before sharing.

## 4. Severity and escalation criteria

| Level | Example | Response |
| --- | --- | --- |
| SEV-1 Security | Revoked token ALLOWED; wrong audience/tenant granted access; fail-open | Immediate security incident, isolate, preserve evidence |
| SEV-1 Availability | Widespread auth dependency unavailability, protected APIs unusable | IC + AS/Platform/RS owners, fail-closed mitigation |
| SEV-2 | Single region/tenant tier failing, p99 exceeding SLO, sustained AS 429/503 spike | Regional mitigation, capacity/network/AS investigation |
| SEV-3 | Caller credential failure on a single service or cache degradation with safe fallback | Service owner + IAM, monitor blast radius |
| SEV-4 | Metrics/alert/dashboard issue without impacting auth correctness | Observability owner, handle via backlog |

### 4.1. Escalate immediately when

- There is evidence that stale active:true was used past the revoke bound.
- A deny marker is lost or an event consumer gap renders a cache namespace untrusted.
- Token/audience/tenant/scope isolation is bypassed.
- Raw bearer tokens/client secrets appear in logs, traces, metrics, tickets, or chat.
- TLS trust is bypassed or tokens are sent to an untrusted AS.
- The RS creates a fallback principal or exhibits fail-open behavior.

### 4.2. Do not over-escalate

An increase in active:false does not by itself prove the AS is down. A wave of token expirations/revocations, a client refresh bug, or token spraying can raise the inactive ratio while the AS is healthy. Distinguish security signals from dependency health.

## 5. Minimum telemetry to inspect

### 5.1. Key metrics

| Metric | Question |
| --- | --- |
| oauth_token_verification_requests_total | How many inbound auth attempts? |
| oauth_token_verification_decisions_total | Verified/invalid/dependency_unknown? |
| oauth_introspection_http_attempts_total | How many outbound attempts, including retries? |
| oauth_introspection_http_duration_seconds | AS attempt latency p95/p99? |
| oauth_introspection_response_total | Active/inactive/protocol error? |
| oauth_introspection_transport_failures_total | Pool/DNS/connect/TLS/read/overall timeout? |
| oauth_introspection_retry_attempts_total | Retry amplification? |
| oauth_introspection_inflight | Pending AS calls? |
| oauth_introspection_pool_pending | Is the pool queue growing? |
| oauth_introspection_cache_lookup_total | Fresh positive/negative/deny/miss/expired/error? |
| oauth_revocation_consumer_lag_seconds | Is the event channel stale? |
| oauth_revocation_stale_write_blocked_total | Late active results fenced? |
| oauth_revocation_stale_allow_violations_total | Was any revoked token ALLOWED? |
| oauth_revocation_stable_deny_seconds | How long from AS commit to stable deny? |
| http_server_requests_seconds | Public route status/latency? |

These are illustrative custom names; verify the actual metric names in the registry/exporter. Do not assume Spring Security creates all RFC 7662 metrics automatically.

### 5.2. Safe labels

Use bounded values: issuer_alias, resource_alias, region, environment, outcome, phase, status_class, route_template, cache_result. Do not use raw token, refresh token, HMAC fingerprint per token, email, sub, object ID, client secret, or arbitrary X-Tenant-Id.

### 5.3. Quick-check PromQL

Outbound attempts:

~~~promql
sum by (issuer_alias, resource_alias) (
  rate(oauth_introspection_http_attempts_total[5m])
)
~~~

Auth dependency unknown ratio:

~~~promql
sum(rate(oauth_token_verification_decisions_total{
  decision="dependency_unknown"
}[5m]))
/
clamp_min(
  sum(rate(oauth_token_verification_decisions_total[5m])),
  1
)
~~~

P99 AS attempt latency (if histogram is enabled):

~~~promql
histogram_quantile(
  0.99,
  sum by (le, issuer_alias, region) (
    rate(oauth_introspection_http_duration_seconds_bucket[5m])
  )
)
~~~

These queries only run if the app is instrumented with the exact metric names/labels/buckets. Do not average per-pod p99s; aggregate histogram buckets first.

### 5.4. Tracing

Safe span attributes can include issuer.alias, resource.alias, outcome, phase, attempt, cache.result, region, and trace ID. Do not capture Authorization headers, POST form bodies, raw introspection JSON, Basic secrets, or token fingerprints. Trace sampling does not replace counters for total event counts.

## 6. Runbook: AS introspection timeout or unavailable

### 6.1. Symptoms

- AS response/read timeouts or connect timeouts increase.
- RS final dependency_unknown increases.
- HTTP 503/504 increases on protected APIs.
- Pool pending/inflight increases, cache misses cannot be verified online.
- AS HTTP QPS may spike (retry storm) or drop (circuit breaker OPEN).

### 6.2. Triage

1. Identify whether the timeout is at pool acquire, DNS, TCP connect, TLS handshake, write, response headers, response body, or total operation.
2. Check actual AS HTTP status: 429/500/502/503/504 differs from socket timeout.
3. Compare RS outbound latency against AS handler latency using paired traces; do not subtract p99 aggregates to infer network latency.
4. Check DNS resolution, egress policy, proxy route, TLS cert chain, and hostname verification.
5. Check pool active/idle/pending, acquire timeout, and leaked connections.
6. Check AS DB/token-store/KMS pools and rate limiting.
7. Check whether gateway/service mesh retries are multiplying AS attempts.
8. Check circuit breaker/bulkhead state and global retry budget.
9. Check cache freshness and deny store availability.
10. Verify no stale positive is accepted against policy.

### 6.3. Safe mitigation

- Keep fail closed for cache misses/expired entries when there is no trusted active result.
- Use fresh verified cache only when issuer/audience/exp remain valid and the deny/revocation channel is sufficiently trustworthy per policy.
- Reduce concurrency or apply bounded bulkhead/rate limiting to protect the AS.
- Stop unhelpful retries; enforce total deadline and backoff.
- If a region loses both the AS and revoke channel, apply the approved degraded-mode policy; consider bypassing cache/failing closed for sensitive routes.
- Restore AS capacity/network via the appropriate owner; do not arbitrarily change the AS URL.
- Do not increase positive TTL or allow stale-if-error just to reduce 503s without security approval.

### 6.4. Do not

- Do not convert AS timeouts into active:false.
- Do not negative-cache timeout/503 as a revoked token.
- Do not pick an AS replica/issuer based on token prefix.
- Do not disable TLS verification.
- Do not create an admin principal/fallback scope.
- Do not send tokens to a public endpoint to test whether it responds.
- Do not retry POSTs indefinitely across app, gateway, and service mesh.

### 6.5. Recovery verification

- Valid AS probes respond within budget.
- HTTP attempts/status and p95/p99 return to baseline.
- Pool pending/inflight drains.
- Breaker transitions HALF_OPEN to CLOSED per policy.
- Valid synthetic tokens pass; inactive/expired/wrong-audience tokens are still rejected.
- Timeouts are no longer present in negative cache.
- Revoked synthetic tokens remain denied across RS instances/regions.
- Business side effects only occur after successful authentication/authorization.

## 7. Runbook: sudden 401 spike

### 7.1. Classify first

Client-facing 401 may be caused by:

- Missing Bearer header.
- Malformed Authorization header.
- AS returning active:false.
- Token expired/revoked/unknown.
- Wrong issuer/audience/token kind.
- Gateway rejecting the request itself.
- RS caller authentication error mistakenly mapped as an invalid user token.

### 7.2. Investigation steps

1. Compare http 401 against oauth_introspection_response token_state=inactive.
2. Compare outbound AS HTTP 401/403 against inbound client HTTP 401.
3. Check issuer/resource aliases and rollout config.
4. Check token expiry/clock skew and AS token lifecycle changes.
5. Verify the client sends the access token for the right resource; do not use an ID token/refresh token as a Bearer access token.
6. Check secret rotation if AS caller 401s spike.
7. Check audience validation and custom principal/authority mapper.
8. Check whether a gateway auth plugin/filter runs before the RS.
9. Use synthetic known-valid/known-invalid tokens to determine correctness.
10. Do not relax scope/issuer/audience checks to lower the 401 rate.

### 7.3. When inactive increases while AS is healthy

This may indicate a revoke/expiry event, a client refresh loop, token spraying, or clients using the wrong token. Investigate client lifecycle and AS audit within authorized access. Do not guess which token was revoked solely from aggregate metrics.

## 8. Runbook: sudden 403 spike

### 8.1. Separate scope denial from domain denial

- **403 insufficient_scope:** token is active but lacks the required scope.
- **Domain/tenant/object ACL denial:** token has the scope, but the user/client lacks permission for the resource.
- **AS caller HTTP 403:** RS caller is not permitted to introspect the token under AS policy.
- **Gateway 403:** WAF/network/policy layer may block before the RS.

### 8.2. Investigation

1. Check the response origin using safe trace/route logs.
2. Check the route's required scope and SCOPE_* mapping.
3. Check the AS metadata scope delimiter/mapping contract.
4. Check audience/resource and tenant context.
5. Check domain ACL/policy deployment.
6. Check whether a private mapper unions authorities from different tokens.
7. Check AS caller permissions separately from user token authorization.
8. Use synthetic test tokens for read/write scopes.
9. Do not add ROLE_ADMIN or broader permissions as a workaround.

## 9. Runbook: AS HTTP 401/403 caused by RS caller credentials

This is a common integration error after secret rotation, client migration, or AS permission changes.

### 9.1. Symptoms

- Outbound introspection HTTP 401/403 increases.
- Many different user tokens fail within the same RS.
- AS logs show an invalid/unauthorized caller.
- RS inbound 401/503 increases depending on exception mapping.

### 9.2. Checks

1. Identify the affected service/resource alias and deployment version.
2. Check credential version/secret reference via secret manager metadata; do not read/write raw secrets into tickets.
3. Verify client_id matches AS registration and introspection permissions.
4. Check Basic auth encoding/form or mTLS client identity.
5. Check secret rotation overlap/grace period and pod rollout consistency.
6. Check AS caller authorization by resource/tenant.
7. Verify DNS/TLS/endpoint point to the right AS.
8. Test synthetic integration credentials in an authorized environment.
9. Coordinate with the IAM/AS owner to update/roll back credentials per procedure.
10. Monitor metrics to confirm caller errors return to baseline.

### 9.3. Do not

- Do not paste client secrets into shell command history, chat, or logs.
- Do not share an admin client credential across all RS instances if policy requires per-resource identity.
- Do not retry indefinitely with the same bad credential.
- Do not cache all user tokens as inactive.
- Do not disable introspection caller authentication.

### 9.4. Post-rotation

- Verify all pods use the expected secret version.
- Verify the AS accepts the new credential and the old credential is retired per policy.
- Check that no old pods retain the expired credential.
- Check that traces/logs do not print the Authorization Basic header.
- Verify active and inactive token controls.
- Update secret rotation audit and ownership metadata.

## 10. Runbook: HTTP 429/5xx and retry storm

### 10.1. Distinguish causes

| Response | Likelihood | Action |
| --- | --- | --- |
| 429 | AS rate limit/quota | Check Retry-After, caller/tenant budget |
| 500 | AS internal failure | AS logs/DB/KMS |
| 502 | Proxy/upstream connection | Gateway/network/AS |
| 503 | AS overload/maintenance/dependency | Capacity, breaker, bounded retry |
| 504 | Proxy/upstream timeout | Identify which hop timed out |

### 10.2. Triage retry amplification

1. Compare inbound auth requests/s against outbound AS attempts/s.
2. Count retries from the RS application, HTTP client, gateway, and service mesh.
3. Check whether retries repeat requests that already returned active:false.
4. Check backoff/jitter and total deadline.
5. Check retry budget/global concurrency.
6. Check AS rate-limit identity; a shared caller secret can concentrate quota usage.
7. Reduce retry amplification via approved config, not by failing open.

### 10.3. Retry classifier

| Result | Retry? |
| --- | --- |
| HTTP 200 active:false | No |
| Valid HTTP 200 active:true | Not needed |
| Token missing scope/wrong audience/issuer/exp | No |
| AS caller 401/403 | Do not retry with the same credential |
| TLS certificate verification failure | Do not retry blindly |
| AS HTTP 429/502/503/504 | Bounded/backoff/Retry-After possible |
| TCP connect/read timeout | Bounded possible if policy permits |
| AS malformed JSON | Do not retry blindly; protocol incident |

### 10.4. Deadline bounds

If the authentication budget is 800ms, the sum of pool wait + connect/TLS + attempts + backoffs + parse/validation must fit within the budget. A per-attempt timeout of 800ms plus three retries is not an 800ms total deadline. Stop retrying once the inbound request expires; do not let a late response create a principal after timeout.

## 11. Runbook: connection pool, DNS, TLS, and network

### 11.1. Pool acquire timeout

Symptoms: AS is healthy, yet the RS cannot obtain a connection; pool_pending and acquire timeouts increase.

Check:

- Max connections, pending queue limit, and acquire timeout.
- Are requests holding onto response bodies/connections?
- Do retries start when the pool is already saturated?
- Are blocking calls occupying worker threads?
- Are there connection leaks after cancellation?
- Is a pool inappropriately shared across AS issuers/resources?

Mitigation: reduce inflight concurrency, fix resource leaks, separate bulkheads if needed, and set a bounded pending queue. Do not simply increase pool size without evaluating AS capacity.

### 11.2. DNS/connection timeout

- Check DNS resolver, TTL, service discovery, and egress/network policy.
- Distinguish NXDOMAIN/connection refused from TCP blackhole timeout.
- Check whether the AS hostname changed after deployment.
- Do not use an AS URL passed from a request header/client.
- Do not fall back to an unverified, unapproved IP/HTTP endpoint.

### 11.3. TLS failures

- Check certificate chain, SAN/hostname, truststore, expiry, and clock.
- Check mTLS client certificate if the RS caller uses certificate auth.
- Verify certificate rotation overlap.
- Do not disable hostname verification or enable trust-all.
- Do not switch to cleartext HTTP for temporary testing in production.

### 11.4. Response body/read timeout

HTTP 200 headers are not enough. The RS must receive the complete body, parse JSON to the expected schema, and verify the active Boolean. Partial JSON, wrong content-type, oversized body, or mid-stream connection close must fail closed. Set appropriate response/body/overall deadlines.

### 11.5. HTTP client cancellation

When a client disconnects or the outer deadline expires, the transport should release resources per client contract. Inspect pool metrics after multiple timeout/cancel cycles. Do not use fire-and-forget subscribe to authenticate and let the controller run before the result arrives.

## 12. Runbook: cache freshness and stale positive

### 12.1. Cache state types

| State | Meaning | Decision |
| --- | --- | --- |
| Fresh positive | AS-verified active:true metadata, TTL remaining | Use per policy, still check request authorization |
| Fresh negative | AS confirmed inactive | Deny per policy |
| Trusted deny marker | Revocation state takes precedence | Deny |
| Expired positive | Freshness deadline passed | Do not use as evidence of active |
| Cache miss | No entry present | Introspect AS |
| Cache error | Unable to read cache | Online AS or fail closed |
| Dependency timeout | No new trusted conclusion | Do not negative-cache |
| Stale write blocked | Old active response fenced | Safety success |

### 12.2. Positive TTL

If the AS provides a trustworthy exp:

\[
TTL_{\mathrm{positive}}=
\max(0,\min(TTL_{\max},exp-now-skew)).
\]

If metadata has no exp, use a finite TTL per the AS–RS contract or do not positive-cache. Do not refresh absolute TTL on every cache hit; continuous attacker replay must not extend token lifetime.

### 12.3. When AS is down but cache is still fresh

Only use a fresh positive entry if:

- Issuer/resource/tenant/caller context matches.
- TTL has not expired and does not exceed exp.
- Trusted deny overlay is operational and sufficiently fresh.
- Revocation event channel does not exceed lag/gap threshold.
- No policy requires online revalidation for sensitive routes.
- Metadata scope/audience/holder binding matches the contract.

If any of these conditions are not guaranteed, bypass cache/revalidate or fail closed under the degraded-mode policy.

### 12.4. When cache is stale or event channel lags

Do not accept stale positive entries to maintain availability. Measure consumer_lag, deny store availability, expired positive rejects, stale writes blocked, and synthetic stable-deny. A high cache hit ratio does not prove revocation correctness.

### 12.5. Timeout is not a negative cache

Wrong:

~~~text
catch TimeoutException:
    cache[token] = active:false
~~~

Right: store dependency failures separately if circuit/short-lived operational backoff is needed, but do not alter the authoritative token state. After AS recovery, valid tokens must have the opportunity to be re-introspected.

## 13. Runbook: revocation not propagating or revoked token still ALLOWED

This is a **security incident** if it exceeds the revoke-to-deny requirement.

### 13.1. Triage

1. Verify whether the AS has committed an authoritative revoke.
2. Record the commit timestamp using a trusted clock source.
3. Check outbox publish, event bus offsets, consumer group lag, and gaps.
4. Check whether the deny marker has been durably applied.
5. Check L1/L2 caches and gateway/CDN/service caches.
6. Check for in-flight introspection returning an old active:true after revocation.
7. Check conditional cache write/generation fencing.
8. Probe each protected RS/region/route with a synthetic revoked token.
9. Identify first deny and stable deny; first deny does not mean stable deny.
10. Preserve audit/traces safely; do not copy raw tokens.

### 13.2. Deny-wins invariant

~~~mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant EV as Revocation Consumer
    participant K as Cache

    RS->>AS: Introspect T (in-flight)
    Note over AS: Commit revoke(T)
    AS->>EV: Publish trusted revoke event
    EV->>K: Apply deny marker/generation
    AS-->>RS: Old active=true response arrives
    RS->>K: Conditional cache write
    K-->>RS: Rejected: newer deny generation
    RS-->>RS: Do not authenticate T
~~~

Simply evicting cache is insufficient if an old response can overwrite it again. A deny marker/version/generation and atomic conditional writes are required per architecture.

### 13.3. Mitigation

- Isolate the RS/region/route experiencing stale allow.
- Bypass unsafe positive cache or disable the cache path per approved change.
- Fail closed when the deny store/event channel is untrustworthy.
- Restore event consumers/Redis consistency.
- Do not delete revoke events or reset offsets arbitrarily.
- Do not lower TTL/deny policy without understanding impact; a shorter TTL may help, but does not replace the authoritative revoke path.
- If a token leaked, coordinate with AS/security to revoke the token/grant and execute incident response per policy.

### 13.4. Recovery validation

- Synthetic revoked token is denied across all RS paths/regions.
- New valid tokens continue to work.
- Old active responses do not recreate the cache entry.
- Consumer lag/gap returns to baseline.
- Deny marker persists for the required retention window.
- Stable deny latency meets the security SLO.
- No business side effects occurred after revocation.

## 14. Runbook: issuer, audience, scope, and tenant mismatch

### 14.1. Wrong issuer

An opaque token does not provide a trustworthy self-contained issuer claim for the RS to parse from the token string. The issuer/AS endpoint must come from trusted configuration/route context. Do not fan out a token to multiple AS instances to find which one accepts it.

### 14.2. Wrong audience/resource

The AS may return active:true for a valid Billing token. The Orders RS must not accept it simply because active is true. Validate the aud/resource indicator per the AS–RS contract. Do not union audiences.

### 14.3. Scope mapping

Spring typically maps scopes to authorities such as SCOPE_orders.read depending on introspector/config. Check:

- The AS returns scope metadata per contract.
- Custom authorities converters parse the delimiter properly.
- Routes require the right scope and HTTP method.
- A read scope does not implicitly include write/admin.
- Authorities are not pulled from a different token in batch/single-flight.

### 14.4. Tenant isolation

- Tenant context comes from verified identity/registry, not raw client headers.
- Cache keys separate tenant/resource/issuer/caller context.
- Do not reuse a cached principal of tenant Alpha for Beta.
- Object-level ACLs are still required after the scope gate.
- Per-tenant rate limiting uses trusted identity/tier.
- Cross-tenant synthetic tests are mandatory when multi-tenancy is present.

### 14.5. When a policy deployment causes a deny spike

Compare version/policy rollouts, synthetic known-good/known-bad tokens, and route-level decisions. Rolling back the policy may be reasonable if the deployment was faulty, but audience/tenant/least-privilege invariants must be preserved.

## 15. Runbook: Spring Security Servlet / MVC

### 15.1. Check the filter chain

Opaque bearer authentication occurs in the Spring Security filter chain before the controller. Therefore, introspection errors typically do not pass through @ControllerAdvice like business exceptions. Verify the correct SecurityFilterChain, AuthenticationEntryPoint, AccessDeniedHandler, and exception translation.

### 15.2. Check bean wiring

- OpaqueTokenIntrospector points to the right AS endpoint.
- RS caller authentication is correct (Basic/mTLS/custom client auth).
- Custom RestOperations/HTTP client timeouts and TLS trust are correct.
- Cache decorator does not turn dependency errors into inactive.
- Authority converter maps scopes properly.
- Audience/issuer validator is attached in the right place.
- No circular bean injection or double instrumentation/retry.

### 15.3. Test through the actual filter chain

MockMvc/WebTestClient must send synthetic Bearer tokens through the actual security filter chain and a mock AS HTTP endpoint. The Spring Security Test helper opaqueToken() creates a fake authentication for authorization tests; it **does not prove** outbound introspection, AS caller auth, or timeout behavior.

### 15.4. Mapping 401 vs 503

An invalid Bearer token is usually 401. An AS dependency timeout may require 503/504 per API contract, yet Spring's default handling does not automatically guarantee that mapping. If differentiation is required, a custom typed exception + entry point/filter-chain handler and integration tests are needed. Regardless of status code, do not create a principal when unverified.

### 15.5. Controller/service boundaries

Controllers receive an Authentication/principal already verified by Spring. Business services enforce their own tenant/object ACLs. Do not propagate raw bearer tokens across multiple services unnecessarily.

## 16. Runbook: Spring WebFlux

### 16.1. Check the reactive introspector

- Does ReactiveOpaqueTokenIntrospector have the right issuer/endpoint/caller credentials?
- Does the WebClient connector have pool/connect/response/body/total timeouts?
- Does Mono.timeout have an outer deadline?
- Does the retry operator have per-attempt and total budgets in the right order?
- Does cancellation propagate and release resources?
- No block() on the Netty event loop.
- Do not use unbounded Mono.cache() for positive auth results.
- Mono.empty() must not be treated as an active principal.

### 16.2. Reactive error classification

An outer timeout can cause upstream to see a cancellation; do not classify every SignalType.CANCEL as a client disconnect. Record timeouts at the boundary that knows the cause. A doFinally timer should measure each subscription, not Mono creation time.

### 16.3. Diagnostics

Use StepVerifier virtual time for retry/timeout operators, and a mock HTTP server for transport behavior. Virtual time does not prove TCP/TLS/connection pool timeouts. Real HTTP integration/network fault tests in a controlled environment are required.

## 17. Runbook: Gateway and client behavior

### 17.1. Status mapping

| Status | Meaning the client should understand |
| --- | --- |
| 401 + invalid_token | Bearer credential missing/invalid/inactive/expired per contract |
| 403 + insufficient_scope | Token authenticated but insufficient scope |
| 403/404 domain | No permission for object/tenant or resource not disclosed |
| 429 | Rate limit; handle retry per contract |
| 503/504 | Dependency/service deadline; conditional retry with idempotency |
| 502 | Gateway/upstream path failure |

Do not allow an AS caller 401 to be proxied as a user invalid_token without diagnostics. Nor should every API dependency error redirect to a login page.

### 17.2. Client retry loop

- 401 invalid token: client may refresh/re-auth per lifecycle; avoid looping when refresh does not help.
- 403 insufficient scope: do not continuously retry with the same token.
- 429: honor rate limit/Retry-After.
- 503/504: retry with bounded exponential backoff/jitter and idempotency for write operations.
- Do not retry unsafe POSTs indefinitely when the outcome is unknown.
- Do not send refresh tokens to the Resource Server.

### 17.3. Gateway deadlines

The gateway deadline should be longer than RS auth budget + business work + network margin. If the gateway times out before the RS, the client may receive 504 while the RS is still processing; trace correlation helps locate the boundary. Cancel downstream work when the request expires if the transport supports it.

## 18. Runbook: suspected token leakage or bearer misuse

### 18.1. Signs

- The same token reference (only inside the protected incident system) appears from multiple unusual client/network locations.
- Token spraying or replay spikes.
- Raw token discovered in logs/traces/CI artifacts.
- AS audit shows an inappropriate client/scope/resource.
- Sender-constrained proof replay/mismatch.
- Unexpected tenant/object access.

### 18.2. Response

1. Confirm evidence via authorized security telemetry; do not paste tokens into chat.
2. Identify the affected token/grant/client and resources using a safe AS-managed reference.
3. Coordinate with the AS/IAM owner to revoke the token or grant per policy.
4. Assess refresh token/client secret exposure separately.
5. Check log/trace/exporter/proxy sources and retention/ACLs.
6. Stop the leak path and rotate affected secrets/keys per the incident plan.
7. Probe revocation propagation/stable deny.
8. Check sender binding/replay controls if using DPoP/mTLS.
9. Determine data access/side effects during the incident window.
10. Preserve evidence and follow the organization's privacy/legal notification requirements.

### 18.3. Do not

- Do not print the token to determine which token it is.
- Do not send the token to jwt.io/online decoders/public sites.
- Do not store the token in tickets, screenshots, terminal transcripts, or Prometheus labels.
- Do not assume an opaque token is non-sensitive because its claims are unreadable.

## 19. Capacity and performance operations

### 19.1. Measurements to correlate

- Inbound auth requests/s.
- AS HTTP attempts/s (including retries).
- Cache miss/hit/fresh-positive/deny ratio.
- AS tokens examined/s and token store DB lookups/s if provided by the AS.
- Auth gate p50/p95/p99.
- AS HTTP attempt p50/p95/p99.
- Pool pending/inflight/connection counts.
- Retry attempts, exhausted budgets, and breaker state.
- Revocation event lag and stable deny p95/p99.
- CPU, memory, GC, thread/event-loop saturation.

### 19.2. Capacity triage

If AS HTTP attempts spike:

1. Check token reuse/cache hit ratio.
2. Check cache key/TTL changes or deployment cache flushes.
3. Check for N+1 introspection inside business loops.
4. Check retries at app/gateway/mesh.
5. Check whether single-flight has the right key/context.
6. Check token churn/client refresh behavior.
7. Compare AS DB lookups; lower HTTP QPS does not necessarily mean lower token-store work.

### 19.3. Capacity mitigation

- Bounded concurrency/bulkhead.
- Keep-alive/connection reuse and HTTP/2 when supported.
- Single-flight for the same token/context.
- Fresh positive cache with TTL ≤ exp and revoke policy.
- Negative-cache only trusted inactive per policy.
- Rate limits for invalid-token spraying.
- Separate issuer/resource pools if needed.
- Tune AS DB/token store indexes/shards via owner.
- Enforce total deadline and retry budget.

Do not use unlimited pools, unlimited queues, stale positive cache, or fail-open to increase capacity.

## 20. Operational inspection commands — synthetic data only

The commands below are illustrative examples; replace aliases/namespaces according to your authorized environment. Do not paste live tokens/secrets into shell history. Prefer protected dashboards and metrics endpoints.

### 20.1. Check pod/service health (Kubernetes example)

~~~bash
kubectl get pods -n synthetic-orders -l app=orders-api
kubectl get endpoints -n synthetic-orders orders-api
kubectl describe deployment -n synthetic-orders orders-api
~~~

Do not dump all environment variables or Secrets into output/tickets.

### 20.2. Check protected metrics endpoint

~~~bash
curl --fail --silent --show-error \
  https://orders-metrics.internal.example/actuator/prometheus \
  -o /tmp/orders-metrics.txt
~~~

Synthetic example; the endpoint must sit behind network/identity controls. Output files may contain topology/operational data—do not automatically make them public or upload them to chat. Delete artifacts per retention policy after investigation.

### 20.3. Check DNS/TLS

~~~bash
nslookup auth.example
openssl s_client -connect auth.example:443 -servername auth.example -verify_return_error
~~~

Only check the trusted configured AS hostname. Do not use this command to accept invalid certificates; verify_return_error helps surface verification errors. Certificate chain/hostname output may be shared after checking that it contains no sensitive details.

### 20.4. Check Prometheus series

~~~promql
sum by (issuer_alias, region, outcome) (
  rate(oauth_introspection_http_attempts_total[5m])
)
~~~

~~~promql
sum by (resource_alias, decision) (
  rate(oauth_token_verification_decisions_total[5m])
)
~~~

~~~promql
max by (issuer_alias, region) (
  oauth_revocation_consumer_lag_seconds
)
~~~

Only works if custom meters are registered properly; metric absence may be an instrumentation/scrape issue, not zero errors.

## 21. Recovery plan and exit criteria

An incident only transitions to monitoring/recovery when:

### 21.1. Functional validation

- Known-valid synthetic token: active, valid issuer/audience/scope/exp → route can succeed.
- Known-inactive synthetic token → 401 invalid token per contract.
- Wrong audience → denied.
- Expired token → denied.
- Insufficient scope → 403 insufficient_scope.
- Wrong tenant/object ACL → denied.
- AS caller credential error classified separately.
- AS timeout + cache miss → fail closed.
- No principal/business side effect when authentication has not succeeded.

### 21.2. Revocation validation

- Synthetic token T revoked by AS.
- Trusted event/deny marker applied.
- All relevant RS instances/regions/paths deny within the security SLO.
- Late active:true responses do not re-cache.
- Cache namespace/consumer lag is trustworthy.
- Zero stale allow violations.

### 21.3. Resilience validation

- AS p95/p99 returns within budget.
- HTTP pool pending/inflight drops back to baseline.
- Retry amplification returns to normal.
- Circuit breaker CLOSED per policy.
- Redis/event channel recovered.
- No remaining orphaned futures/connections.
- Clients are no longer in a refresh/retry loop.

### 21.4. Operational validation

- Alerts cleared based on evidence, not silenced just to turn dashboards green.
- Logs/traces/metrics contain no raw credentials.
- Runbook and owners updated if a new root cause was found.
- Regression tests assigned/attached to the ticket.
- Change/rollback record saved.
- Incident Commander confirms closure.

## 22. Incident timeline and evidence template

### 22.1. Timeline

| Time | Event | Evidence |
| --- | --- | --- |
| T0 | Alert fired | Metric/alert name, region |
| T1 | Incident declared | Severity, IC, owners |
| T2 | Boundary identified | RS/AS/network/cache |
| T3 | Mitigation applied | Change ID, approver |
| T4 | Synthetic validation | Safe test IDs, outcomes |
| T5 | Recovery observed | p95/p99, errors, deny lag |
| T6 | Incident closed | IC decision, follow-up owners |

### 22.2. Evidence to preserve

- Redacted trace IDs/request IDs.
- Deployment/secret version aliases (no secret values).
- AS status classes and timeout phases.
- Auth decision categories.
- Pool/cache/event lag metrics.
- Synthetic probe results.
- Change/rollback references.
- Timeline and scope/blast radius.

### 22.3. Evidence NOT to store in general tickets

- Raw Authorization headers.
- Access/refresh tokens.
- Basic auth client secrets.
- Full introspection JSON containing subject/PII.
- Token HMAC fingerprints without an ACL/retention policy.
- Private keys/cert private material.
- Dumps of all environment variables.

## 23. Safe incident notification templates

### 23.1. Internal status update

~~~text
Service: Orders Resource Server
Impact: Protected API authentication failures in region-b
Observed: AS introspection response timeouts and elevated fail-closed decisions
Security posture: Requests without trusted token state are denied
Mitigation: Bounded concurrency applied; AS/network investigation ongoing
Next update: <time>
Sensitive credentials/tokens: Not included
~~~

### 23.2. Recovery update

~~~text
Service: Orders Resource Server
Status: Recovery validation in progress
Verified: Known-valid and known-invalid synthetic token controls
Revocation: Synthetic revoked token denied across intended paths
Dependency: AS latency and connection pool returned within operating budget
Remaining: Monitor error budget and complete post-incident review
~~~

These are synthetic internal templates; adjust per communications policy. Do not disclose topology/issuer details externally unless necessary.

## 24. Post-incident review

A good review answers:

1. What was the initial trigger?
2. Which boundary actually failed?
3. Why did alerts/dashboards not pinpoint it faster?
4. Was active:false confused with an AS error or vice versa?
5. Did fail-closed behavior work?
6. Was any principal or side effect created while unverified?
7. Did cache freshness/deny overlay meet the revocation SLO?
8. Was there a retry amplification/circuit/pool issue?
9. Was there an issuer/audience/tenant/scope isolation regression?
10. Was there credential/token leakage in telemetry?
11. Did the mitigation introduce another risk?
12. What are the regression tests/owners/deadlines?

### 24.1. Corrective action examples

- Add a metric distinguishing AS caller 401 from client invalid_token 401.
- Add pool acquire timeout/phase classification.
- Add deny-wins fencing for late introspection responses.
- Add synthetic revoke-to-stable-deny probes.
- Fix custom authorities converter/scope mapping.
- Bounded retries/global deadline.
- Fix cache key issuer/resource/tenant context.
- Add secret rotation overlap/tests.
- Redact HTTP body/headers at proxy/OTel.
- Add gateway-to-RS deadline alignment.
- Eliminate N+1 introspection in business loops.
- Add per-tenant bulkheads based on trusted identity.

## 25. Resource Server operational checklist

### Before an incident

- [ ] Know the AS endpoint and issuer alias from trusted config.
- [ ] Know the RS caller identity/auth method.
- [ ] Have assigned AS/IAM/RS/Platform/Security owners.
- [ ] Have dashboards for inbound decisions and outbound AS attempts.
- [ ] Have p95/p99 auth gate and AS HTTP metrics.
- [ ] Have pool/DNS/TLS/read timeout telemetry.
- [ ] Have retry/breaker/bulkhead metrics.
- [ ] Have cache freshness/deny marker metrics.
- [ ] Have revocation lag and stable-deny probes.
- [ ] Have synthetic valid/inactive/wrong-audience/expired/scope test tokens.
- [ ] Have a documented 401/403/503/504 contract.
- [ ] Have a secret rotation runbook.
- [ ] Have credential/token redaction tests.
- [ ] Have rollback/change approvals and on-call owners.

### During an incident

- [ ] Determine scope, region, route, deployment, and time window.
- [ ] Distinguish inbound client 401 from outbound AS caller 401.
- [ ] Distinguish active:false from timeout/5xx.
- [ ] Distinguish insufficient_scope from domain ACL 403.
- [ ] Identify pool/DNS/TCP/TLS/read/total deadline phase.
- [ ] Check retry amplification and breaker state.
- [ ] Check cache freshness, Redis, and revocation event lag.
- [ ] Confirm fail closed when no trusted result is available.
- [ ] Do not paste raw tokens/secrets into incident artifacts.
- [ ] Apply only mitigations approved by owner/IC.
- [ ] Do not disable TLS/auth/audience/scope checks.
- [ ] Verify side effects do not occur before authorization.

### Before closing an incident

- [ ] Known-valid synthetic token accepted per policy.
- [ ] Known-invalid/inactive token denied.
- [ ] Wrong audience/expired token denied.
- [ ] Missing scope returns proper authorization semantics.
- [ ] Tenant/object ACLs continue to function.
- [ ] AS outage/cache miss still fails closed.
- [ ] Revoked synthetic token denied across all RS instances/regions.
- [ ] Late active response does not re-cache.
- [ ] AS/Redis/event bus and connection pool recovered.
- [ ] Retry/breaker/dependency unknown returned to baseline.
- [ ] Telemetry does not leak tokens/secrets/PII.
- [ ] Regression actions have owners and deadlines.
- [ ] IC confirms recovery and monitoring handoff.

## 26. Conclusion

The **Resource Server Runbook** must help operations teams distinguish **invalid tokens**, **authorization denied**, and **inability to verify due to dependency failure**. With opaque access tokens, RFC 7662 introspection is a critical trust boundary; AS HTTP 200 active:false, AS caller HTTP 401, read timeout, wrong audience, and insufficient scope have distinct meanings and require separate handling procedures.

During an incident, preserve the invariants: **without trusted token state, do not create a principal; without matching audience/scope/tenant, do not grant access; deny markers/revocation win over stale positive entries; retries/deadlines/queues are bounded; raw tokens and secrets never appear in telemetry**. Recovery is only considered complete after synthetic valid/invalid controls, revoke-to-stable-deny, pool/AS health, and business side-effect checks all pass.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, clients, scopes and access tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer authentication, invalid_token, insufficient_scope.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token and grant revocation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected endpoint, active and optional token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender proof and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security hardening.
- **RFC 9110 — HTTP Semantics:** HTTP status codes, retry and timeout behavior.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** OpaqueTokenIntrospector, authentication and authorities.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** ReactiveOpaqueTokenIntrospector.
- **Spring Security Test Reference — MockMvc/WebTestClient and opaqueToken():** test authentication vs real introspection.
- **Spring Boot Reference — Actuator and Micrometer:** metrics and protected operational endpoints.
- **Micrometer Reference — Counters, Timers, Gauges and Histograms:** application telemetry.
- **Prometheus Documentation — Instrumentation, PromQL and Alerting:** counters, histograms and alerts.
- **OpenTelemetry Specification — Traces, Metrics, Context Propagation:** distributed diagnostics and safe attributes.
- **Project Reactor Reference — Timeout, Retry and Cancellation:** reactive request lifecycle.
- **Redis Documentation — Expiration, Eviction and Replication:** cache freshness and deny markers.
- **Apache Kafka Documentation — Consumer Groups and Offsets:** revocation event delivery/lag.
- **OWASP API Security Top 10:** authentication, authorization and resource consumption.
- **OWASP Logging Cheat Sheet:** prevent credential/PII leakage.
- **OWASP Secrets Management Cheat Sheet:** caller credentials and key rotation.
