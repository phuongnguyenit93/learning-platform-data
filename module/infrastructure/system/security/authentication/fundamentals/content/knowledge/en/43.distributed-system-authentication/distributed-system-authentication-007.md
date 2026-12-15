# Partial Failure

## 1. What is Partial Failure?

**Partial failure** occurs when one part of a distributed system malfunctions while other components continue working. A login or authorization request may pass through a browser, gateway, authentication service, Identity Provider (IdP), token service, session store, policy service, and target application. If a single dependency times out or returns erroneous data, the entire flow can fail even though the remaining components are healthy.

For example, a user holds a valid access token and sends a request to the Orders API. The API can verify the JWT signature locally using cached public keys, yet the introspection service or policy engine has lost connectivity. A routine page-read request might still proceed under a defined policy; a funds transfer or admin privilege change may have to be rejected because revocation status or current policy cannot be verified.

Partial failure differs from a total system outage. A service may fail for a subset of requests, one network zone, one tenant, or one credential type while other requests succeed. Therefore, designing authentication in distributed systems must assume dependencies can be slow, unreachable, return stale data, or only partially recover.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, partial failure is a core concern when authenticating across services, federations, tokens, sessions, and authorization boundaries. Designs must specify when to proceed using verified evidence, when to reject safely, and how to recover without introducing new vulnerabilities or triggering retry storms.

## 2. Why is Authentication Prone to Partial Failure?

An authentication flow typically depends on multiple components with distinct lifecycles and failure domains:

| Component | Possible Failure Modes | Impact |
| --- | --- | --- |
| DNS/service discovery | Name fails to resolve, returns stale endpoints. | Cannot locate IdP or target service. |
| Network/TLS | Timeouts, resets, expired certificates, or broken trust chains. | Cannot establish a trusted channel. |
| Identity Provider | Connectivity loss, overload, or a region unavailable. | Cannot perform new logins or complete federation. |
| Token endpoint | Times out after processing request, returns 5xx or rate limits. | Unknown whether a token was issued. |
| JWKS endpoint | Fails to fetch new keys or cache expired. | Cannot verify tokens with unknown key IDs. |
| Introspection/revocation service | Cannot query opaque token status. | Cannot determine if a token is active or revoked. |
| Session store | Lost connection, replication lag, or write errors. | Cannot properly create, read, or revoke sessions. |
| Policy/authorization service | Timeouts or unsynchronized policy data. | Cannot evaluate current permissions. |
| MFA provider | Push/SMS/TOTP backend errors or slow responses. | Cannot complete additional factor. |
| Database/credential store | Verifier read failures, lock contention, or failovers. | Cannot verify credentials or account status. |
| Message broker | Slow queues, stopped consumers, or duplicate messages. | Permission grant/revocation tasks delayed. |
| Clock/NTP | Clocks skewed across nodes or regions. | Tokens wrongly treated as not yet valid or expired. |

The more synchronous dependencies a flow has, the more likely it is to fail when one dependency slows down. For example, if every API request calls the IdP to introspect tokens and also calls a policy service, both services become direct dependencies on the request path.

## 3. Distinguishing Errors, Timeouts, and Indeterminate Outcomes

Not all errors carry the same meaning:

- **Definite rejection:** the server explicitly returns that the credential/token is invalid or policy denies access.
- **Dependency unavailable:** unable to connect, or the dependency returns a transient error.
- **Timeout with unknown outcome:** the caller receives no response; the request may never have reached the server, may still be processing, or may have completed with the response lost.
- **Stale response:** structurally valid data is received, yet it is no longer fresh relative to actual state.
- **Partial response:** some data or dependencies return results while others fail.

A timeout does not mean the request was never executed. For instance, a token endpoint may have already consumed an authorization code and issued a token, yet the response was lost in transit. If the client blindly retries the same code, the authorization server may reject it as already used. Similarly, a timeout on a revoke call does not indicate whether revocation succeeded; status checks or idempotent operation IDs are required.

Systems must distinguish genuine authentication failures from infrastructure failures. Never record every timeout as "wrong password," as this skews metrics, triggers false lockouts, and masks dependency incidents.

## 4. Design Principles Under Partial Failure

A fault-tolerant authentication architecture requires:

1. **Intentional timeouts:** every dependency and the overall request must have explicit deadlines.
2. **Bounded retries:** retry only on transient failures, with backoff and jitter; never retry indefinitely.
3. **Prevent retry amplification:** use circuit breakers, bulkheads, and quotas so one failing dependency cannot collapse the entire system.
4. **Action-based fail policies:** distinguish low-risk reads from funds transfers, credential changes, or administrative operations.
5. **Bounded caching:** cache keys, metadata, and policies with TTLs; explicitly account for stale data impact.
6. **Preserve verified evidence:** avoid forcing users to re-authenticate needlessly when a dependency is merely slow and the current session/token remains valid per policy.
7. **Never lower assurance:** never skip MFA or authorization merely to preserve availability.
8. **Design idempotency and reconciliation:** handle duplicate requests and indeterminate outcomes.
9. **Monitor by dependency and trust boundary:** detect errors by region, tenant, issuer, resource, and credential type.
10. **Recovery workflows:** when dependencies return, sync state, drain queued events, and inspect changed permissions.

Availability is important, yet cannot be achieved by accepting every request when identity or permissions cannot be verified. Policies must define what data may be cached, for how long, and which actions are allowed when dependencies are unavailable.

## 5. Fail Closed vs. Fail Open

Two common approaches are cited:

- **Fail closed:** if a mandatory security condition cannot be verified, reject the request.
- **Fail open:** if a dependency fails, still allow requests under a fallback rule.

Never apply a single blanket choice across the entire system. Evaluate sensitivity, revocability, cache durations, token types, and the consequences of false acceptance.

| Scenario | Typically Appropriate Handling | Reason |
| --- | --- | --- |
| New login when password/MFA cannot be verified | Fail closed. | Sufficiently trustworthy authentication evidence does not exist yet. |
| Valid JWT verified with cached key, IdP temporarily unreachable | Can proceed within token and policy limits. | No need to call IdP on every request if the token is fully verified. |
| Opaque token needing introspection when introspection is unavailable | Usually fail closed; use cached responses only within approved TTL/policy. | Cannot determine latest active/revoked state. |
| Policy service fails during low-sensitivity read | Can use most recent policy snapshot if approved and unexpired. | Preserves availability within explicit bounds. |
| Policy service fails during transfer or admin role change | Fail closed. | Decision requires current policy and live state. |
| Session store fails for opaque session | Fail closed or use pre-designed fallback. | Cannot verify session/revocation state. |
| MFA provider fails | Never skip MFA; use approved backup factor or temporarily reject. | Avoids authentication downgrade. |
| Audit sink fails | Write to durable local/outbox buffer per policy; never drop critical events. | Investigation and traceability must be preserved. |

Fail open must be a deliberate mode bounded by resource, action, duration, and assurance. Never use "the authentication service is down" as an excuse to bypass authentication or authorization automatically.

## 6. JWT Validation During IdP or Network Disruptions

With JWT access tokens, resource servers can verify tokens locally if trusted public keys are present and tokens remain valid. This reduces per-request runtime dependence on the IdP.

Verification steps that must still run:

- Signature under an allowlisted algorithm and trusted key.
- Configured issuer match.
- Audience targeting the current resource server.
- Correct token type/profile for the purpose.
- Time claims `exp`, `nbf`, and clock skew within limits.
- Required `scope`/role/tenant and mandatory claims per policy.
- Sender constraint or confirmation binding if required by the token.

If the IdP temporarily goes down while cached JWKS keys remain trusted, already-issued tokens can continue to be verified until expiration. This is intentional resilience, with a trade-off: revoked tokens or locked accounts may not be detected immediately if the resource server lacks a state update channel.

### 6.1. Safe JWKS Caching

Resource servers should cache JWKS per configured issuer with appropriate TTLs. When encountering an unknown key ID:

1. Attempt to refresh JWKS from the configured issuer; never fetch keys from URLs asserted by the token itself.
2. Coalesce concurrent refresh requests so a burst of unfamiliar tokens does not trigger thousands of fetches.
3. Cap refresh attempts and timeouts.
4. If the key is still absent or the endpoint is unreachable, reject that token.
5. Never accept an unverified signature merely because the JWKS endpoint is failing.

When the JWKS endpoint fails, previously cached keys can be used during a defined `stale-if-error` period if they remain within trust policy. Never keep old keys indefinitely; enforce bounded stale windows, alerts, and key compromise procedures.

### 6.2. Key Rotation and Overlap

Issuers should publish new public keys before signing tokens with them, and keep old keys in JWKS long enough for resource servers to refresh and verify in-flight tokens within their lifetimes. Rotation requires a reasonable overlap window and an emergency process to remove compromised keys.

If a resource server has not yet loaded a new key and receives a token carrying a new key ID, it must reject that token. Continuing to use an old key to verify a token lacking a matching signature is unsafe.

## 7. Opaque Tokens and Introspection Failures

Opaque access tokens do not carry enough information for resource servers to verify status via signature alone. Resource servers usually call an introspection endpoint or token-checking service.

If introspection times out:

- Never treat a timeout as `active=true`.
- Cached introspection results may be used within a short TTL if permitted by policy and appropriate for risk.
- For high privileges or sensitive data, require successful introspection or reject.
- Track cache age, issuer, audience, token reference, and last check timestamp.
- Never cache `active` responses too long because the token may have been revoked since.

Cached `inactive` states also require sensible TTLs and invalidation; do not hold `inactive` entries forever if a system does not guarantee unique token references upon re-issuance.

## 8. Session Stores and Session Creation/Revocation Failures

With server-side opaque sessions, protected requests typically check the session record or an invalidatable cache.

Cases:

- **Session store read failure:** cannot confirm the session is still active. Do not treat cookie presence alone as sufficient proof.
- **Session creation write failure:** never issue a login-success cookie if the session has not been durably persisted.
- **Session revoke timeout:** outcome is indeterminate; requires operation IDs and state re-checks.
- **Replication lag:** one node revoked while another still reads an older record.

To reduce failures:

- Use random session IDs, never derived from user IDs.
- Durably persist sessions before issuing cookies.
- Rotate session IDs after authentication and step-up.
- Maintain session versions or revocation epochs to revoke by principal.
- Use reliable cache invalidation/events with bounded TTLs.
- For widespread revocation incidents, increment versions or disable principals at the authoritative source.

If the session store fails, do not automatically switch to treating all cookies as valid. A dedicated degraded path can serve public content or low-risk resources, while protected actions obey explicit policies.

## 9. Token Endpoint Timeouts and Indeterminate Outcomes

A request to the token endpoint can time out at several stages:

1. Request never reached the authorization server.
2. Server received the request but has not processed it yet.
3. Server consumed the authorization code and issued tokens, but the response was lost.
4. Server returned the response, but the client never received it due to a network reset.

Clients cannot infer which case occurred from a timeout alone. With the Authorization Code Flow, codes are typically single-use; retrying the same code may be rejected or trigger reuse protections.

Handling guidance:

- Never log authorization codes, access tokens, refresh tokens, or client secrets.
- Never retry the same code endlessly or in parallel.
- If exchange outcome is unknown, follow protocol/provider rules: start a new authorization flow when needed rather than assuming the code remains usable.
- With refresh token rotation, if a response is lost after consuming the old token, use provider-supported recovery/retry semantics; never blindly replay the old refresh token.
- Track correlation IDs and secret-free token request IDs.

Business APIs behind token issuance also need idempotency. Never let retries of a request create duplicate transactions merely because the client missed the first response.

## 10. Timeouts, Deadlines, and Retries

Each request should have an overall deadline and per-dependency timeouts. Dependency timeouts must be shorter than the remaining request deadline so the service has time to return a controlled response.

Conceptual example:

~~~text
Request deadline: 2.0 seconds

JWKS cache lookup: local, non-blocking on cache hit
JWKS refresh: max 300 ms
Policy service: max 400 ms
Session store: max 250 ms
Response reserve: at least 200 ms
~~~

This is only illustrative; actual numbers depend on latency budgets, deployment regions, and SLOs. Never let the sum of independent timeouts exceed the request deadline.

Retries are appropriate only when:

- The error is likely transient, such as certain network errors or 503s.
- The request is safe to retry or carries an idempotency key.
- Time remains within the deadline.
- Retries stay within quotas and do not overload the dependency.

Do not retry deterministic authentication failures such as invalid passwords, invalid signatures, wrong audiences, or expired tokens. Retries can use exponential backoff and jitter, while bounding retry counts and total duration.

### 10.1. Preventing Retry Storms

When a dependency slows down, many callers may retry concurrently, multiplying load and making recovery harder. This is a retry storm.

Mitigations:

- Exponential backoff with jitter.
- Bounded retry counts and retry budgets.
- Circuit breakers when error rates cross thresholds.
- Bulkheads so one dependency cannot exhaust all threads/connections.
- Queuing or load shedding for non-urgent work.
- Valid caching for cacheable public keys/policies.
- Avoid independent multi-layer retries; gateways, SDKs, and services should not each multiply retries.

## 11. Circuit Breakers and Bulkheads

A **circuit breaker** temporarily stops calling a dependency when it fails repeatedly, preventing the system from piling load onto a degraded service. Common states:

- **Closed:** requests flow normally; failures are counted.
- **Open:** temporarily rejects or falls back when errors exceed the threshold.
- **Half-open:** lets a limited number of probe requests through to test recovery.

**Bulkheads** isolate resources per dependency or request class. For example, an IdP connection pool must never exhaust all connections needed by the Orders API.

Circuit breaker fallbacks must still obey authentication policy. If the introspection circuit is open, never assume all opaque tokens are active. Approved cached results may be used within limits, or requests requiring introspection must be rejected.

## 12. MFA and Partial Failure

MFA flows have multiple failure points: generating challenges, sending push/SMS, receiving callbacks, checking OTPs, recording factor state, and completing sessions.

Principles:

- Challenges must have random IDs, expiry, purpose, and binding to the login transaction.
- Never spawn unbounded challenges when a provider is slow.
- Never interpret a push provider timeout as user denial or user approval.
- Never skip mandatory factors when an MFA provider is unavailable.
- Use enrolled backup factors permitted by policy; never arbitrarily lower assurance.
- Consume successful OTPs/challenges once using atomic operations.
- Track pending/verified/expired states explicitly to handle late or duplicate callbacks.

If a push callback arrives after the login transaction has expired, the server must refuse to finalize a session from that transaction. Never use an old callback to start a new login flow.

## 13. Policy Service Unavailability

Authorization services may depend on policy stores, relationship graphs, or entitlement data. When dependencies fail, classify policies:

- **Static, low-risk policies:** signed or versioned snapshots can be cached for bounded durations.
- **Dynamic resource policies:** require checking ownership, record state, or live relationships; long caches risk wrong permissions.
- **High-impact policies:** funds transfers, data deletion, permission changes, sensitive exports; typically require live data and fail closed when unevaluated.

Policy caches should track version, source, timestamp, expiry, and scope. Never cache a single global `allow` decision across tenants/resources. When policy versions increment or permissions are revoked, invalidation or bounded stale windows are required.

If the policy service returns a partial response, never interpret missing pieces as `allow`. For example, if SoD constraints or tenant ownership cannot be retrieved, deny or route to review depending on the action.

## 14. Clock Skew and Time-Bound Tokens

JWTs, TOTP, certificates, and session timeouts rely on clocks. If nodes drift out of sync:

- Valid tokens may be rejected due to `exp` or `nbf`.
- Expired tokens may be accepted for too long.
- TOTP codes may mismatch time steps.
- Certificates may appear not yet valid or expired.
- Audit timelines across services may become inconsistent.

Mitigations:

- Synchronize clocks via trusted NTP/time services.
- Monitor offsets and alert above thresholds.
- Use consistent clock sources and UTC in logs.
- Allow only small, policy-defined clock skew.
- Never widen skew excessively just to mask clock issues.
- In TOTP, cap time windows and enforce replay protection even when allowing a one-step offset.

Clock skew tolerances must never extend tokens indefinitely. Account for skew across issuers, gateways, and resource servers combined.

## 15. Revoking Credentials When Event Propagation Is Delayed

In distributed systems, revocation events may be broadcast via a message bus to multiple services. Some nodes may receive events late or disconnect, allowing revoked credentials to remain temporarily accepted.

Mitigations:

- Give events unique IDs, versions/sequences, and timestamps.
- Consumers process idempotently and persist offsets/checkpoints durably.
- Periodically reconcile against authoritative state sources.
- Keep short TTLs on authorization and session state caches.
- For urgently locked principals, maintain a priority deny/kill-switch channel.
- Never treat successful event publication as proof every resource server has applied the revocation.

Systems must know their maximum revocation propagation lag. For sensitive operations, if freshness cannot be guaranteed, introspection or direct version checks may be required.

## 16. Controlled Degraded Mode

Degraded mode is a restricted operating mode when certain dependencies are unavailable. It must be designed upfront, never improvised during an incident.

Example:

| Feature | When Dependency Fails | Acceptable Degraded Behavior |
| --- | --- | --- |
| Public content | Session store error | Continue serving content that requires no authentication. |
| Low-sensitivity profile read | Policy service error | May use recent, tenant-matched, unexpired policy snapshot if approved. |
| New logins | IdP/credential store error | Temporarily reject and display service error; never skip authentication. |
| Payments | Policy/introspection error | Reject or hold pending; never execute automatically. |
| Enrolling new factors | Session/re-auth service error | Disallow factor changes when session/re-auth cannot be verified. |
| Session revocation | Session store error | Record durable revoke request and trigger emergency path; never claim completion before confirmation. |
| Auditing | Log collector error | Write to outbox/durable buffer per policy with capacity limits and alerts. |

Every degraded mode must define:

- Activation conditions and affected dependencies.
- Permitted and prohibited actions.
- Maximum duration and automatic exit criteria.
- Trusted cache sources and TTLs.
- Who is authorized to activate it manually.
- Auditing, notification, and rollback procedures.

## 17. Observability and Diagnostics

To detect partial failures, track more than overall login success rates. Measure per dependency and per flow:

- p50/p95/p99 latency for IdP, JWKS, introspection, session store, and policy service.
- Rates of timeouts, 5xx responses, connection resets, TLS errors, and DNS errors.
- Token invalidity rates by cause: signature, issuer, audience, expiry, unknown key.
- JWKS cache hits/misses, refresh failures, and key cache age.
- Session create/read/revoke errors and replication lag.
- MFA challenges pending/expired/duplicate callbacks.
- Token refresh failures and indeterminate authorization code exchanges.
- Policy cache age/version mismatches and decision failures.
- Revocation event lag, consumer backlog, and reconciliation mismatches.
- Retry counts, circuit breaker states, bulkhead saturation, and shed requests.

Logs must carry request ID, correlation ID, issuer, resource, tenant, and dependency name as permitted. Never log passwords, OTPs, authorization codes, bearer tokens, refresh tokens, session cookies, or private keys.

User-facing error messages should distinguish "invalid credentials" from "login service temporarily unavailable" without leaking sensitive details. This prevents users from unnecessarily resetting passwords and helps operators spot dependency failures.

## 18. Pseudocode Example: Verifying Tokens with a JWKS Cache

~~~ts
async function verifyAccessTokenWithCachedKeys(token, issuerConfig) {
  const header = readAndValidateJwtHeader(token);
  if (!issuerConfig.allowedAlgorithms.includes(header.alg)) {
    throw new UnauthorizedError();
  }

  let key = await jwksCache.find(issuerConfig.issuer, header.kid);

  if (!key) {
    try {
      await jwksCache.refreshSingleFlight(issuerConfig.issuer, {
        timeoutMs: 300,
        maxAttempts: 1
      });
      key = await jwksCache.find(issuerConfig.issuer, header.kid);
    } catch (error) {
      metrics.increment("jwks.refresh.failure");
    }
  }

  if (!key) {
    throw new UnauthorizedError();
  }

  const claims = verifyJwtSignatureAndClaims(token, key, {
    issuer: issuerConfig.issuer,
    audience: "orders-api",
    allowedAlgorithms: issuerConfig.allowedAlgorithms,
    clockSkewSeconds: 30
  });

  return claims;
}
~~~

This is illustrative pseudocode. Never read a JWKS URL directly from the JWT header; issuers and endpoints must come from trusted configuration. Refresh functions must coalesce concurrent refreshes. If the key ID remains unknown after refresh, reject the token. Using cached keys during JWKS failures is valid only within a policy-approved stale window and with no compromise signals.

## 19. Example: IdP Disruption During Peak Hours

A commerce system comprises a Web Portal, Orders API, and Payments API. A regional IdP suffers a 10-minute network outage.

**Situation:**

- New users cannot complete login or MFA.
- Several already-issued JWT access tokens remain valid with verifying keys in the JWKS cache.
- Some APIs use opaque tokens requiring introspection.
- The policy service remains operational, though certain policy caches are stale.

**Handling:**

1. The gateway detects IdP failures and opens the circuit breaker for requests calling the token endpoint.
2. New logins and new MFA flows report temporary unavailability; factors are never skipped.
3. Orders API continues verifying JWTs with valid issuer, audience, signature, and expiry using cached keys within the approved stale window.
4. Payments API rejects opaque tokens when introspection yields no valid result or cached `active` entries exceed TTL.
5. High-risk transactions require current policy; if policy caches have expired, requests are rejected or held pending.
6. Non-urgent requests are load-shed; retries use backoff and jitter.
7. When the IdP recovers, circuit breakers transition through half-open to closed after successful probes.
8. Systems refresh JWKS, verify token refreshes, and drain backlogged revocation events.
9. Reconcile sessions/grants and inspect pending requests with indeterminate outcomes.
10. Operations verifies SLOs, revocation lag, token issuance, and rejection counts before closing the incident.

This degraded mode keeps low-risk operations running on still-valid evidence while protecting operations requiring current state.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Failing open for all requests when IdP fails | Attackers gain access without fresh evidence. | Classify by resource/action and fail closed on mandatory conditions. |
| Calling introspection on every request without timeouts | Slow dependencies exhaust threads/connections. | Deadlines, TTL caching, circuit breakers, and bulkheads. |
| Caching JWKS indefinitely | Revoked/compromised keys remain trusted. | TTLs, stale windows, rotation, and emergency key removal. |
| Accepting tokens when key ID is missing | Skips signature verification. | Bounded JWKS refresh, then reject if key remains absent. |
| Retrying token exchange indefinitely | Retry storms or authorization code reuse. | Deadlines, retry budgets, and protocol-compliant unknown-outcome handling. |
| Issuing cookies before persisting sessions | Browser holds nonexistent session ID or inconsistent state. | Durably persist sessions before issuing cookies. |
| Treating revoke timeouts as completed | Sessions/tokens may remain active. | Operation IDs, status checks, and reconciliation. |
| Caching allow decisions too long | Revoked permissions remain usable. | Versioning, TTLs, invalidation, and risk-based policies. |
| Skipping MFA when provider fails | Downgrade lowers assurance. | Approved backup factors or temporary rejection. |
| Retrying at multiple layers simultaneously | Amplifies load when dependencies fail. | Single retry owner, retry budgets, jitter, and circuit breakers. |
| Ignoring clock skew | Tokens/TOTP wrongly accepted or rejected. | NTP, monitoring, and small skew tolerances. |
| Treating revocation publish as system-wide revocation | Slow consumers still accept old credentials. | Track lag, acks, versions, and reconcile. |
| Collapsing timeouts into invalid credentials | Users locked out or resetting passwords needlessly. | Distinguish auth rejections from dependency failures. |
| No pre-defined degraded modes | Ad-hoc incident decisions. | Runbooks by action, TTL, owner, and rollback conditions. |

## 21. Checklist for Partial-Failure-Resilient Authentication

Before deploying distributed systems to production, check:

1. Are dependencies listed for login, tokens, sessions, MFA, federation, and authorization?
2. Does each dependency have appropriate timeouts and an overall request deadline?
3. Are invalid credentials, unavailable dependencies, timeout unknown outcomes, and stale responses distinguished?
4. Is fail-closed/fail-open defined per action and resource?
5. Can JWT validation run locally with trusted cached keys when the IdP fails?
6. Does JWKS refresh enforce issuer allowlists, timeouts, single-flight, stale windows, and safe unknown-key handling?
7. Does opaque token introspection have TTL caching, timeouts, and unavailability policies?
8. Does the session store persist durably before issuing cookies and support revocation/versioning?
9. Do token endpoint/refresh flows handle timeouts and indeterminate outcomes per protocol?
10. Do retries have bounds, backoff, jitter, idempotency, and retry budgets?
11. Do circuit breakers and bulkheads protect dependencies and thread/connection pools?
12. Do MFA provider errors preserve assurance without arbitrary downgrades?
13. Do policy caches track version, timestamp, TTL, and tenant/resource/action scoping?
14. Are clock/NTP, token expiry, TOTP, and certificate validity monitored?
15. Do revocation events carry IDs/versions, idempotent consumers, lag monitoring, and reconciliation?
16. Do degraded modes specify scope, TTL, owners, auditing, and rollback?
17. Do logs/traces carry sufficient correlation without passwords, tokens, cookies, or secrets?
18. Are IdP outages, JWKS rotations, unknown keys, introspection timeouts, session store failures, delayed revocations, clock skew, duplicate callbacks, and retry storms tested?

**Conclusion:** Partial failure is a normal condition to anticipate in distributed authentication: IdPs, JWKS, introspection, session stores, MFA, and policy services can fail independently or return slow/stale results. Systems need timeouts, bounded retries, TTL caching, circuit breakers, idempotency, and risk-based degraded modes. JWTs verified via cached keys can continue operating within limits; opaque tokens or sensitive actions needing live state may have to reject when dependencies are unavailable. Never use fail-open to bypass authentication or authorization, and only declare revocation complete after verifying actual state.
