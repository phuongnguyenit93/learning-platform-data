# Choosing Token Lifetimes

Access token lifetime determines how long a credential can be used before the AS itself considers it expired. Choosing a lifetime that is too long increases the window during which an attacker can use an exposed token; choosing one that is too short increases token issuance, refresh, and introspection volume, as well as the risk of disruption when the Authorization Server (AS) experiences issues.

With an **opaque access token**, the token is typically a random reference string; state and metadata such as issuance time, expiration time, subject, client, scope, audience, and revocation status are managed server-side by the AS. The Resource Server (RS) verifies the token via introspection per RFC 7662. This mechanism enables the AS to revoke tokens before expiration, but revocation effectiveness depends on how frequently the RS re-introspects and how long positive caches are retained.

The lesson **“Choosing Token Lifetimes”** belongs to the chapter **Token Security Design** of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The lesson presents how to choose access-token lifetimes by risk level, distinguish access tokens from refresh tokens and session lifetimes, calculate cache/revocation bounds, handle clock skew, balance AS load, configure Resource Servers, test, observe, and operate.

**There is no single TTL number right for every system.** The lifetime must stem from the threat model, resource sensitivity, granted permissions, ability to detect/revoke exposed tokens, tolerance for stale authorization, and AS resilience. OAuth 2.0 does not mandate a fixed access-token lifetime applicable to every deployment.

## 1. What problem does token lifetime solve?

### 1.1. Access-token lifetime is a risk bound

An access token is a credential sent by the client to the Resource Server. If the token is copied from memory, logs, browser extensions, crash dumps, proxy traces, CI output, or a lost device, anyone holding the token can use it within the allowed scope/resource until the token expires, is revoked, or is blocked by another protection mechanism.

A short lifetime limits how long an exposed credential can be used. It does not prevent token theft, does not prevent replay while the token is still active, and does not replace TLS, least privilege, sender-constraining, or secret hygiene.

### 1.2. TTL is not the entire login session duration

Distinguish:

| Concept | Meaning | Primary manager |
| --- | --- | --- |
| Access-token lifetime | Duration for which an access token is accepted | AS and RS per contract |
| Refresh-token lifetime | Duration for which a refresh credential can request new access tokens | AS |
| Login/session lifetime | Duration for which the user's authentication session is maintained | Identity/session system |
| Idle timeout | Inactivity duration before session/credential expires | AS/session policy |
| Absolute session lifetime | Total session time limit even while user remains active | AS/session policy |
| Introspection cache TTL | Duration RS reuses a verification result | RS/cache |
| Revocation propagation time | Time from revocation until all enforcement points reject | AS, event/cache, RS |

For example: a user has a maximum 8-hour login session, an access token living 10 minutes, and a refresh token with a 30-minute idle timeout and an 8-hour absolute lifetime. The user can use the application for many hours by receiving new access tokens; the current access token still lives only 10 minutes.

The numbers in this example are illustrative configurations, not OAuth defaults or requirements.

### 1.3. Opaque vs. JWT does not inherently dictate TTL

Opaque tokens do not inherently have to be shorter or longer than JWTs. Both types need a lifetime suited to the threat model.

The difference is that opaque tokens typically rely on AS-managed state and introspection; JWTs can be verified locally by the RS via signatures/claims. An issued JWT may continue to be accepted until exp if the RS has no denylist/introspection or other revocation mechanism. Opaque tokens allow central state checks, but positive caching at the RS can delay revocation effectiveness.

Do not pick a long TTL just because an opaque token “can be revoked”, nor a short TTL just because a JWT “cannot be revoked”. Measure actual enforcement.

## 2. Factors determining access-token lifetime

### 2.1. Sensitivity of the action

A token with permission only to read public data can tolerate a longer lifetime than a token with permission to alter personal information, export bulk data, issue refunds, grant permissions, disable users, or perform administrative operations.

Classify by **impact when the credential is abused**, not merely by endpoint name:

| Risk tier | Example actions | Lifetime considerations |
| --- | --- | --- |
| Low | Reading low-sensitivity data, no side effects | Longer TTL may be used if scope is narrow and revoke/cache are controlled |
| Medium | Reading personal data, creating/updating records | Moderately short TTL, controlled refresh |
| High | Exporting data, changing permissions, financial operations | Short TTL, very limited positive cache, fast revocation |
| Critical | Admin, issuing credentials, changing security policies | Very short TTL or per-operation re-auth/step-up; consider no caching |

A broad access token can invoke many different actions. Its lifetime should follow the most sensitive action the token is permitted to perform, or it should be split into tokens with smaller scopes.

### 2.2. Scope and audience

The broader the scope, the larger the blast radius if the token is exposed. A token with the right audience but a broad admin scope is still dangerous. A token with a narrow scope but the wrong audience must still be rejected.

Combine:

- Audience/resource limits which RS accepts the token.
- Scope limits coarse-grained actions.
- Tenant/object policy limits specific data.
- Lifetime limits how long the credential can be used.
- Sender constraint reduces the ability to replay a stolen token elsewhere.

Do not use a short TTL to compensate for an overly broad scope. Fix the grant model first.

### 2.3. Revocation capability

If the system can revoke tokens and all RSs check status in near real-time, lifetime can be evaluated differently than in a system relying only on expiry. However, cache TTL, event lag, regional propagation, and in-flight requests must be accounted for.

Ask explicitly: after an admin revokes a token, how soon are new requests at every RS blocked? The answer must rest on tests and telemetry, not on the mere existence of an AS revoke endpoint.

### 2.4. Credential exposure surface

Different clients have different leakage surfaces:

- Browser SPAs risk token capture via XSS or extensions.
- Mobile risks lost devices, root/jailbreak, or insecure backups.
- Backend services can leak tokens through logs, tracing, crash dumps, or environment diagnostics.
- CI/CD workloads can leak tokens through job outputs/artifacts.
- Batch/automation jobs may run long and create pressure to use long-lived credentials.

Lifetime must consider how tokens are stored, transmitted, redacted, and protected on each client type.

### 2.5. Re-issuance capability and AS availability

Short TTLs only work well when clients can obtain new tokens on time, the AS has sufficient capacity, and the refresh flow is secure. If the AS is frequently unavailable, an overly short TTL can lock users/services out even without a security incident.

Do not extend TTLs indefinitely to mask weak AS availability. Separate the problems: improve AS HA, connection pools, client backoff, refresh scheduling, reasonable token reuse, and capacity planning.

## 3. Method for choosing TTL based on threat model

### 3.1. Start from the revocation objective

State a concrete requirement:

~~~text
Sau khi token bị revoke:
- request mới tại RS phải bị từ chối trong tối đa bao lâu?
- có cho phép cache positive không?
- có push invalidation không?
- request đang chạy được xử lý thế nào?
- vùng/region mất kết nối có được dùng cache cũ không?
~~~

For example, a system sets an objective that a revoked token must not be usable for new requests after at most 60 seconds. This is a security objective of the system, not an inherent property of opaque tokens.

### 3.2. Identify components of the exposure window

The actual exposure window may include:

- Time from token exposure to detection.
- Time from revoke request to AS state commit.
- Time to propagate to caches/event consumers.
- Time positive caches remain valid at the RS.
- Clock skew and timestamp discrepancies.
- Time an already-authenticated request takes before completing side effects.

Access-token TTL mainly limits credential age; it does not automatically bound all of the above components.

### 3.3. Choose TTL policy by resource and client

Create a policy matrix instead of a single global variable applied to everything:

| Client/resource class | Permissions | Starting TTL for testing | Cache/revoke policy |
| --- | --- | --- | --- |
| User read-only | Narrow read scope | 5–15 minutes | Short cache, expiry-bounded |
| User write | Create/update | 5–10 minutes | Shorter cache or per-operation recheck |
| Privileged/admin | Security/financial changes | 1–5 minutes or step-up | No positive-cache or very short cache |
| Service-to-service | One resource, narrow scope | 5–10 minutes | Client re-acquires token with backoff/jitter |
| Batch job | Specific job/resource | 5–10 minutes, re-issued per phase | Token exchange or phase-based renewal |
| Low-risk public read | Low-sensitivity data | 10–30 minutes if justified | Bounded cache, narrow audience/scope |

These ranges are **starting points for benchmarking and threat-model review**. They are not standards and not recommendations for direct production use. Sensitive systems may need shorter values; systems with constrained clients and strong revocation may choose differently.

### 3.4. Choose TTL according to the strongest permission in the token

If a token contains both orders.read and orders.refund, do not pick the read-only token lifetime. There are two options:

1. Split access tokens by resource/scope/risk tier so each token only holds necessary permissions.
2. If still issued together, choose the TTL according to the highest risk level among the grants.

Splitting tokens generally narrows the blast radius and simplifies policy.

### 3.5. Document the decision

Each lifetime policy should include:

- Policy ID/version.
- Client class and resource/audience.
- Allowed scopes/grant profile.
- Access-token maximum lifetime.
- Refresh-token idle/absolute lifetime if applicable.
- Positive cache maximum TTL.
- Revocation propagation objective.
- Clock-skew allowance.
- AS availability/capacity assumptions.
- Owner, approver, and review date.
- Evidence from tests/load/security review.

Do not let clients pick arbitrarily long lifetimes via request parameters.

## 4. Examples of lifetime and cache calculations

### 4.1. Positive cache bounding formula

If the introspection response includes exp, the RS can bound the cache TTL:

\[
TTL_{positive} =
\max\left(0,\min(TTL_{policy}, exp-now-\Delta_{clock})\right)
\]

Where:

- TTL_policy: maximum cache TTL permitted by security policy.
- exp: expiry time returned by AS per contract.
- now: current time at the RS.
- Δ_clock: conservative clock-skew margin.

If the response has no exp, the RS cannot compute remaining lifetime from metadata. Then an AS–RS contract with bounded token lifetime/cache policy is needed, or do not positive-cache. Do not infer exp by decoding an opaque token.

### 4.2. Revocation bound formula when using polling cache only

If the RS retains positive introspection results and has no push invalidation, a revocation immediately after introspection may not be seen until the cache entry expires.

An approximate bound for new requests:

\[
T_{revoke} \leq T_{cache\ remaining} + \Delta_{clock}
\]

Add the duration of requests already authorized/in-flight if the objective counts until side-effect completion:

\[
T_{effect} \leq T_{cache\ remaining} + \Delta_{clock} + T_{inflight}
\]

This is a simplified model. Real systems must account for event lag, cache replication, region isolation, retries, queueing, and failure modes.

### 4.3. Formula with push invalidation

If reliable revocation events exist:

\[
T_{revoke} \leq T_{event\ delivery} + T_{cache\ invalidation}
\]

However, if events can be lost or consumers partitioned, a fallback bound based on positive TTL is required. Do not base a security guarantee solely on the event bus happy path.

### 4.4. Example 60-second objective

Suppose:

- Target from revoke to rejecting new requests: 60 seconds.
- Clock margin: 5 seconds.
- In-flight request budget is outside the new-request target; if counting to side-effect completion, reserve an extra 10 seconds.
- Do not assume push invalidation always succeeds.

When using polling positive cache only and wanting to bound side effects within 60 seconds:

\[
TTL_{cache} \leq 60 - 5 - 10 = 45\ seconds
\]

A 30-second TTL can be chosen to leave margin. If using reliable push invalidation, measure p99/p999 event delivery + invalidation and still keep an appropriate polling fallback.

### 4.5. Remaining lifetime matters more than configured lifetime

A token is issued for 10 minutes, but a request arrives with 20 seconds remaining. The RS must not cache for 30 seconds. The cache entry may live at most until exp minus skew. A cache hit does not make a token younger.

## 5. Access token, refresh token, and session lifetime

### 5.1. Access token

An access token is the credential sent to the resource server. It should have a lifetime short enough to limit the exposure window, yet long enough that clients do not have to renew too frequently.

Clients should not decode an opaque token to find its expiry. Use expires_in from the token response and metadata/contracts provided by the AS. The RS verifies status via introspection or a trusted cache.

### 5.2. Refresh token

A refresh token is sent by the client to the AS to obtain a new access token. It is not a credential for calling a Resource Server and must not be forwarded to the RS.

Refresh tokens usually live longer than access tokens, so they require stricter protection:

- Confidential clients authenticate properly.
- Public clients use mechanisms appropriate to the OAuth security profile.
- Rotation/reuse detection per AS capability/policy.
- Idle timeout and absolute lifetime.
- Revocation on logout, compromise, or session termination.
- Never write to logs/traces.
- Do not place in browser storage easily readable by scripts if the architecture has safer options.

Do not extend access tokens just to avoid implementing a proper refresh flow.

### 5.3. Session lifetime

A session can outlive a single access token by issuing new access tokens via refresh/session flows. Nevertheless, an absolute session lifetime still needs a limit. Successful refreshes should not inadvertently extend a session indefinitely if policy requires an absolute cap.

### 5.4. Client credentials

With the client-credentials flow, workloads typically request a new access token via client authentication when the token is near or past expiry. Refresh tokens are usually unnecessary for this flow; AS policy and OAuth profile determine exact behavior.

Do not issue multi-day tokens just to avoid calling the token endpoint. Use protected client credentials, short-lived access tokens, and renewal with jitter/backoff.

### 5.5. Delegation and token exchange

When a service calls downstream on behalf of a user, token exchange/delegation can issue a new token for the target resource. The downstream token's lifetime should be bounded by:

- Remaining lifetime of the subject/delegated credential or session policy.
- Time needed for the downstream action.
- Downstream resource risk.
- Delegation chain/actor constraints.
- AS maximum lifetime policy.

Do not let token exchange create credentials with a longer lifetime than the original authority/session without an explicit policy.

## 6. Absolute lifetime and idle lifetime

### 6.1. Absolute expiration

Absolute expiry is a fixed timestamp calculated from when the token was issued. Each use or introspection does not alter this timestamp.

Example:

~~~text
issued_at = 10:00
expires_at = 10:10
request at 10:08 -> token còn 2 phút
request at 10:09 -> token còn 1 phút
~~~

Do not turn a cache hit into a token-renewal mechanism.

### 6.2. Idle expiration

Idle expiry limits periods of inactivity. It can be applied at the session/refresh-token layer or server-side token state per policy.

If idle timeout is applied to access tokens, clearly define which activities update last_used_at, how multiple RSs synchronize, race conditions, storage costs, and how to avoid turning every request into a write transaction. Do not assume every OAuth deployment has idle expiration for access tokens.

### 6.3. No unintended sliding expiry

Wrong:

~~~text
on every introspection/cache hit:
    token.expires_at = now + configured_ttl
~~~

This can keep a token alive indefinitely if the client sends requests frequently.

Right: an access token has an absolute exp set by the AS. If renewal is needed, perform a new refresh/token issuance per policy, minting a new credential and applying absolute session lifetime limits.

### 6.4. Inactivity does not replace revocation

A user inactive for 30 minutes may hit a session idle timeout, yet a stolen token can still be used by an attacker to generate activity. Thus idle timeout must be combined with revocation, sender binding, device/session risk, and auditing.

## 7. Clock, exp, and boundary behavior

### 7.1. Clock synchronization

The AS, RS, cache nodes, and event consumers need synchronized time. Clock drift can cause the RS to accept expired tokens or reject tokens prematurely.

Use reliable time synchronization, monitor offsets, and alert when drift exceeds thresholds.

### 7.2. Conservative skew margin

A small, approved skew margin can avoid timestamp differences at boundaries. For positive caches, subtract skew from remaining lifetime so entries are not cached past exp:

\[
TTL \leq exp-now-\Delta_{clock}
\]

Do not increase the skew allowance hugely to mask poor clock sync. For sensitive permissions, policy may choose not to accept tokens past exp per the AS contract.

### 7.3. Boundary tests

Test:

- now before exp.
- now at exact exp.
- now after exp.
- now near exp within the skew margin.
- AS clock faster/slower than RS.
- cache node clock drift.
- delayed event timestamps.
- platform leap/clock correction behavior.

### 7.4. exp in introspection is optional metadata

RFC 7662 allows many response attributes to be optional. The RS and AS must agree on whether exp is returned. If the RS needs to compute remaining cache TTL or display expiration time, the contract must provide exp or a reliable equivalent.

If exp is missing, do not decode the opaque token. Cap cache TTL per policy and AS guarantees; on high-risk paths, do not positive-cache.

### 7.5. expires_in and client clock

The token endpoint usually returns expires_in. Clients should compute the renewal time from the response, with a safety margin and jitter; do not infer expiry from token length/prefix. The client clock only assists scheduling, not final authoritative verification.

## 8. Introspection and cache freshness

### 8.1. Opaque tokens do not mean every request must call the AS

The RS can cache introspection responses to reduce latency/load. However, positive caching creates a window where the RS has not yet seen the latest revocation.

Do not choose a cache TTL equal to the access-token lifetime. A 10-minute token with a 9-minute positive cache can still be used for nearly 9 minutes after revocation without invalidation. Short token TTLs cannot compensate for an overly long cache policy.

### 8.2. Positive cache

A positive entry needs at least enough metadata to re-apply policy:

- active.
- issuer/resource context.
- audience.
- scopes.
- exp/absolute expiry if provided by contract.
- required subject/client reference.
- sender-binding information if applicable.
- fetched_at and absolute cache expiry.
- revocation generation/version if provided by architecture.

Do not cache only a Boolean active.

### 8.3. Negative cache

active=false can be cached briefly to reduce repeated introspection for bad tokens. However, do not cache network errors/timeouts/caller-auth failures as inactive. Negative caching requires bounded keys/contexts and must not turn a resource-specific audience mismatch into global token revocation.

### 8.4. Cache key

The cache key should bind to the trusted issuer and resource-server context, plus a token fingerprint/HMAC:

~~~text
cache_key =
  issuer_alias
  + resource_server_alias
  + caller_auth_profile
  + HMAC(cache_secret, raw_token)
~~~

Do not put raw bearer tokens into Redis keys, metrics, or debug output if the system can expose keys.

### 8.5. Cache hits do not refresh absolute expiry

Each hit only reads previously verified metadata. Do not push absolute cache expiry further out on each hit. If the AS returns exp, cache expiry must not exceed exp minus skew.

### 8.6. Cache and revocation races

If revocation occurs while an active=true introspection is in-flight, the late response must not overwrite a newer deny marker. Use generation/fencing or conditional writes per architecture. Simple cache eviction alone may be insufficient if the old response can still be written back.

## 9. Choosing lifetimes with multiple Resource Servers

### 9.1. Each RS has different risk

Orders read and Billing refund should not automatically share the same policy just because they share an AS. Token lifetime may depend on resource, scope profile, client type, and risk tier.

### 9.2. Per-client/per-resource policy

The AS should apply maximum lifetimes by client/resource/grant profile. For example, a client may request tokens for Orders read up to 15 minutes, but tokens for Billing refund up to 3 minutes. Clients must not self-elevate lifetimes.

### 9.3. Do not use gateway lifetime for downstream

Gateway tokens and downstream tokens have different recipients. Downstream tokens issued via token exchange/delegation must have lifetimes suited to the downstream action and original authority.

### 9.4. Multi-region consistency

If the AS issues tokens in one region and the RS introspects in another, define:

- Token state replication lag.
- Revocation propagation objective.
- Cache namespaces and invalidation.
- Clock synchronization.
- Behavior during inter-region network partitions.
- Region failover and AS failover.

A short TTL will not save the system if a partitioned region continues serving unbounded stale positive caches.

## 10. Choosing TTL by client type and workload

### 10.1. Browser SPA

SPAs may keep access tokens in memory and refresh per authorization architecture. XSS can capture tokens while the app runs; short TTLs reduce reuse windows but do not stop an attacker operating within a compromised session.

Consider Backend-for-Frontend (BFF) to keep OAuth tokens server-side where appropriate. If the browser holds tokens, minimize scopes, avoid unnecessary persistent storage, enforce CSP/XSS defenses, and refresh per policy.

### 10.2. Mobile application

Mobile apps can store credentials in secure platform storage, yet lost or compromised devices remain a risk. Use short access tokens, protected/rotated refresh tokens, device/session revocation, and sender-constraining if supported by the ecosystem.

### 10.3. Backend service

Service-to-service tokens should target a single resource or approved resource set, narrow scopes, and short lifetimes. Services acquire new tokens via client authentication; do not use a single shared admin token to call every API.

### 10.4. Batch job

Batch jobs may run longer than the access-token TTL. Split jobs into phases, issue short tokens per phase, or exchange tokens per resource/action. Do not embed multi-hour/multi-day tokens in job arguments, logs, or persisted queue messages.

### 10.5. Long-lived connection

WebSockets, server-sent events, and streaming requests can outlive an access token. Policies are needed for:

- Authentication at handshake.
- Maximum connection lifetime.
- Re-auth/reconnect before expiry.
- Authorization recheck for sensitive messages/actions.
- Close/revoke behavior.
- In-flight message semantics.

Do not assume an expired token automatically closes a socket or cancels a transaction if the framework does not do so.

## 11. Estimating load generated by short TTLs

### 11.1. Token issuance rate

If each session/workload requests a token once per TTL, shortening the TTL increases token-endpoint traffic. Rough estimate:

\[
R_{issue} \approx \frac{N_{active\ sessions}}{T_{effective}}
\]

This simple formula ignores token reuse, concurrency, refresh jitter, and grant-specific flows; use it for initial estimation, then measure in practice.

### 11.2. Renewal synchronization

If thousands of clients start simultaneously and all renew at 80% of lifetime, the AS may receive a large burst.

Use randomized jitter, bounded backoff, and client-profile refresh scheduling. Do not retry continuously or synchronously after an AS outage.

### 11.3. Introspection load differs from issuance load

The RS may introspect every request, every cache miss, or per another policy. Short access-token TTLs make clients request tokens more often; they do not directly dictate introspection count. Token reuse and cache hit ratio directly affect introspection QPS.

### 11.4. Capacity model

Monitor:

- Token endpoint requests/second.
- Introspection requests/second.
- Cache hit/miss ratio.
- Active token count and token state storage.
- Refresh successes/failures.
- AS p95/p99 latency.
- Connection pool saturation.
- Retry/backoff volume.
- Revocation event lag.

Do not pick a TTL first only to discover the AS lacks capacity.

## 12. Client renewal and failure behavior

### 12.1. Renew before expiry

Clients can start renewal a safety margin before expiry. The margin must account for network latency, AS p99 latency, clock skew, and retry budget.

For example, clients renew when about 20% of lifetime remains, plus jitter. This is a scheduling example; not a mandatory standard.

### 12.2. Keep old token during renewal

If the old token is still active, the client may continue using it until expiry while the new token is being issued. Once the old token expires, the client must switch to the new token. Do not make the old token live longer by modifying expires_in locally.

### 12.3. AS outage

When the AS cannot issue new tokens:

- Use the current token only until expiry and per policy.
- Do not fabricate tokens or decode opaque tokens to bypass checks.
- Back off with jitter.
- Avoid refresh storms.
- Once the token expires, the RS fails closed.
- Security-critical operations do not use stale credentials past bounds.

If the system must operate offline, design a separate mode with explicit risk acceptance, bounded grace, and extremely narrow authorization scope; do not silently fail open.

### 12.4. Client credentials

Workloads can fetch new tokens using client authentication once the AS recovers. Client secrets/certificates/keys need rotation independent of access-token TTL.

### 12.5. Refresh-token reuse

If the AS supports refresh-token rotation/reuse detection, clients must handle new tokens atomically and prevent multiple threads from using the same old refresh token. A race can cause the AS to treat the refresh token as reused and revoke the token family/session.

### 12.6. Retry semantics

Do not continuously retry refresh with the same credential when receiving invalid_grant/reuse detection. Distinguish transient network errors from invalid/revoked credentials; require re-authentication or incident response as needed.

## 13. Spring Security and lifetime configuration

### 13.1. Lifetime is primarily decided at the AS

Spring Security Resource Server verifies opaque tokens via introspection. It is not where access tokens are issued in a typical architecture. Lifetime policy lives in the AS/token service; the RS configures introspection, validation, caching, and authorization.

### 13.2. Resource Server configuration sketch

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}
~~~

Property names and binding should be checked against the project's Spring Boot/Spring Security version. Use an appropriate secret manager or workload identity to provide the client secret; do not commit secrets to the repository.

### 13.3. Validate expiry per AS contract

The AS must treat expired tokens as inactive. If the introspection response contains exp, the RS can use it to bound caching and can add an expiry guard to protect against faulty metadata/cache contracts. Do not rely on an opaque token being decodable.

### 13.4. Cache decorator

If wrapping OpaqueTokenIntrospector with a custom cache, the cache key needs resource context and token HMAC; cache TTL is bounded by policy and remaining exp; revoke markers must win over positive cache. Test behavior under AS timeouts, malformed responses, and Redis unavailability.

### 13.5. MVC and WebFlux

The Servlet stack uses OpaqueTokenIntrospector. The Reactive stack uses ReactiveOpaqueTokenIntrospector. Do not call block() on the event loop; timeouts/cancellations must not create a principal. Both need the same lifetime, audience, expiry, and revocation contract.

### 13.6. Method security does not replace token lifetime

hasAuthority(SCOPE_orders.read) checks the grant after authentication. It does not replace the AS issuing proper expiry, or the RS checking active status, audience, and tenant/object policies.

## 14. Poor lifetime choices to avoid

1. One global TTL for all clients, resources, and scopes.
2. Admin tokens living as long as read-only tokens.
3. Long-lived opaque tokens assuming revocation is always instant.
4. Positive cache nearly as long as token lifetime despite a short revocation objective.
5. Cache hits pushing exp further out.
6. Tokens without exp and the RS positive-caching indefinitely.
7. Refresh tokens sent to the Resource Server.
8. Access tokens extended to avoid implementing refresh flows.
9. Clients picking expires_in without the AS enforcing a maximum.
10. Infinite session refreshes despite an absolute session limit.
11. Client credentials sharing one admin token for multiple days.
12. Batch jobs storing bearer tokens in queues/artifacts.
13. Synchronized renewals without jitter.
14. Handling AS timeouts by failing open.
15. Increasing clock skew hugely to hide broken time-sync.
16. Lost revocation events without a TTL fallback.
17. Long-lived WebSockets without a re-auth/close policy.
18. Omitting in-flight operations from the revocation objective.
19. Using the same TTL for dev/staging/prod without assessing risk.
20. Not measuring issuance QPS, introspection QPS, and cache freshness.
21. Issuing new tokens while refresh tokens/sessions are not rotated per policy.
22. Downstream token exchange having a longer lifetime than the original authority without approval.
23. Using expires_in from an old response to renew a new token.
24. Logging raw tokens to debug expiry.
25. Lacking tests at the exp boundary or during AS outages.

## 15. Metrics and observability

### 15.1. Suggested metrics

| Metric | Purpose |
| --- | --- |
| oauth_access_token_issued_total | Number of access tokens issued |
| oauth_access_token_lifetime_seconds | Distribution of configured/issued lifetimes |
| oauth_access_token_expired_total | Expired tokens rejected |
| oauth_introspection_requests_total | Introspection request count |
| oauth_introspection_duration_seconds | AS latency |
| oauth_introspection_active_total | Active/inactive results |
| oauth_introspection_errors_total | Network/protocol/caller errors |
| oauth_introspection_cache_hit_total | Cache hits |
| oauth_introspection_cache_age_seconds | Age of positive metadata |
| oauth_revocation_propagation_seconds | Revoke to stable deny |
| oauth_refresh_requests_total | Refresh/renew request count |
| oauth_refresh_failures_total | Refresh failures |
| oauth_refresh_reuse_detected_total | Reuse detection if exposed by AS |
| oauth_token_renewal_lead_seconds | Renewal lead time before exp |
| oauth_clock_offset_seconds | Observed clock offset |

Metric names are a proposed schema, not provided by default in Spring.

### 15.2. Bounded labels

Use resource_alias, client_class, grant_type, environment, result, and region. Do not use raw tokens, token hashes/fingerprints, subjects, emails, or arbitrary audience URLs as labels.

### 15.3. Questions the dashboard must answer

- Do actual token lifetimes by client/resource match policy?
- How many requests arrive when tokens are near exp?
- What are refresh success rates and retry bursts?
- What are introspection p95/p99 and AS error rates?
- Does positive cache age exceed the revocation budget?
- What is revocation propagation p99/p999 in each region?
- How many tokens are rejected as expired/inactive?
- Are any clients continuing to use tokens past expiry?
- Does clock offset exceed the margin?

### 15.4. Illustrative PromQL

Issuance rate:

~~~promql
sum by (resource_alias, client_class) (
  rate(oauth_access_token_issued_total[5m])
)
~~~

Refresh failure ratio:

~~~promql
sum(rate(oauth_refresh_failures_total[10m]))
/
clamp_min(sum(rate(oauth_refresh_requests_total[10m])), 1)
~~~

Cache age p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, resource_alias) (
    rate(oauth_introspection_cache_age_seconds_bucket[5m])
  )
)
~~~

Revocation propagation p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, resource_alias) (
    rate(oauth_revocation_propagation_seconds_bucket[15m])
  )
)
~~~

Queries assume metrics are properly instrumented/exported. Check histogram units and label cardinality before using in production alerts.

## 16. Test strategy

### 16.1. Test dimensions

- Client class: SPA, mobile, confidential backend, workload, batch.
- Resource sensitivity: low, medium, high, critical.
- Token age: new, middle, near-expiry, expired.
- Introspection: active, inactive, timeout, 429, 5xx, malformed.
- Cache: miss, fresh hit, near expiry, expired, stale, unavailable.
- Revocation: before cache fill, after cache fill, in-flight race, event delay.
- Time: normal clock, skew, exp boundary, clock jump.
- Renewal: early, late, concurrent, refresh rotation, reuse detection.
- Network: latency, partition, DNS/TLS, pool saturation.
- Runtime: Servlet, WebFlux, gateway, long-lived connection.

### 16.2. Unit tests

Test lifetime policy calculation, TTL caps, exp/skew handling, client-class policy, scope risk mapping, refresh scheduling jitter bounds, and malformed metadata. Never let parser failures turn into allow.

### 16.3. Integration tests

Use a test AS server/mock HTTP server to verify the actual token endpoint and introspection. Confirm active=false when expired/revoked, exp metadata, caller authentication, error semantics, and cache behavior.

### 16.4. Load tests

Measure token endpoint QPS when reducing TTL; test refresh synchronization, retry storms, introspection concurrency, connection pools, Redis throughput, and AS failover. Use synthetic clients, never production bearer tokens.

### 16.5. Revocation drills

Issue a token, warm the positive cache, revoke the token, and measure time to stable deny at every RS/region. Repeat with event bus delays, dropped events, cache outages, and in-flight introspection responses.

### 16.6. Long-running operation tests

Test token expiration during upload/download/streaming/WebSocket/transactions. Verify whether the operation continues, pauses at a checkpoint, or requires re-auth. Sensitive side effects need explicit policies at commit boundaries.

## 17. Test matrix — 100 cases

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 001 | Newly issued token with 10-minute policy | exp matches AS policy |
| 002 | Client requests lifetime exceeding maximum | AS caps or rejects |
| 003 | Client requests lifetime shorter than maximum | AS handles per contract |
| 004 | Read-only token | Uses approved lifetime profile |
| 005 | Write token | Uses appropriate risk profile |
| 006 | Admin token | Short TTL/step-up per policy |
| 007 | Refund token | High-risk profile |
| 008 | Token with Orders audience | Resource-specific lifetime |
| 009 | Token with Billing audience | Does not inherit Orders TTL if policy differs |
| 010 | Token with broad scope | TTL follows highest-risk grant or splits tokens |
| 011 | Token with narrow scope | Not automatically granted infinite TTL |
| 012 | SPA client | Correct renewal and storage policy |
| 013 | Mobile client | Correct secure storage/session policy |
| 014 | Confidential backend | Correct client authentication and renewal |
| 015 | Client credentials | Re-acquires per policy, does not rely on refresh token by default |
| 016 | Long-running batch job | Re-issued/exchanged per phase |
| 017 | Downstream delegated token | Lifetime does not exceed authority policy |
| 018 | Token exchange | New audience/resource and lifetime verified |
| 019 | Token issued_at | Issuance time recorded accurately |
| 020 | Token expires_at | Accurate absolute expiry |
| 021 | Introspection active before exp | Token proceeds through remaining checks |
| 022 | Introspection active false after exp | Reject |
| 023 | Exp missing in response | Per contract; no guessing/infinite cache |
| 024 | Exp is malformed string | Reject metadata/schema |
| 025 | Exp is valid number | Parse per contract |
| 026 | Exp equals current time | Boundary policy rejects |
| 027 | Exp in the past | Reject |
| 028 | Exp near future within skew margin | Conservative TTL/deny per policy |
| 029 | AS clock ahead | Clock monitoring and boundary test |
| 030 | RS clock behind | Does not accept past exp due to drift |
| 031 | Cache node clock skewed | TTL guard remains bounded |
| 032 | Clock offset exceeds threshold | Alert |
| 033 | Positive TTL smaller than remaining exp | Cache expires per TTL |
| 034 | Positive TTL larger than remaining exp | Clamped to exp minus skew |
| 035 | Cache hit near exp | Does not extend absolute expiry |
| 036 | Cache hit after exp | Reject |
| 037 | Missing exp, no bounded contract | Do not positive-cache |
| 038 | Missing exp, bounded AS contract | TTL does not exceed contract cap |
| 039 | Positive cache TTL exceeds revoke objective | Policy validation fails |
| 040 | Revoke immediately after cache fill | Stable deny within bound |
| 041 | Revoke event arrives on time | Cache invalidated |
| 042 | Revoke event delayed | Fallback TTL holds bound |
| 043 | Revoke event lost | Polling fallback/alert |
| 044 | Late active response after revoke | Deny-wins fencing |
| 045 | Cache store unavailable | Fail closed or re-introspect per policy |
| 046 | Deny marker store unavailable | Do not use stale positive on critical paths |
| 047 | Inactive token negative-cached | Bounded TTL |
| 048 | Network timeout cached as inactive | Error classification test fails |
| 049 | AS caller 401 | Integration incident, not confused with invalid user |
| 050 | AS caller 403 | Caller permission incident |
| 051 | AS 429 | Bounded retry/backoff |
| 052 | AS 5xx | Dependency unknown, fail closed |
| 053 | AS timeout | No new trusted decision |
| 054 | AS DNS failure | Dependency alert |
| 055 | AS TLS certificate failure | Fail closed and alert |
| 056 | Connection pool exhausted | Bounded wait, no retry storm |
| 057 | AS recovery | Clients renew with jitter |
| 058 | Thousands of clients renew together | Jitter spreads load |
| 059 | Concurrent refresh requests | Single-flight/atomic client handling |
| 060 | Refresh token rotates | Client stores new value safely |
| 061 | Old refresh token reused | AS reuse detection policy |
| 062 | Refresh token revoked | Re-auth/session handling |
| 063 | Refresh idle timeout reached | Refresh rejected |
| 064 | Absolute session lifetime reached | No further renewal |
| 065 | Refresh succeeds repeatedly | Absolute session cap still enforced |
| 066 | Client tries to refresh access token at RS | RS rejects wrong endpoint/credential |
| 067 | Refresh token appears in logs | Privacy/security test fails |
| 068 | Access token appears in trace | Redaction test fails |
| 069 | Client renews too late | Expiry/retry behavior defined |
| 070 | Client renews too early | Avoid unnecessary issuance load |
| 071 | Renewal jitter | Values remain inside configured window |
| 072 | Retry uses exponential backoff | No unbounded loop |
| 073 | AS outage while token still active | Use current token only within policy |
| 074 | AS outage after token expiry | Fail closed |
| 075 | Client attempts stale-token fallback | Reject outside approved grace |
| 076 | Offline mode enabled | Explicit risk acceptance and bounded scope |
| 077 | Admin operation during AS outage | Fail closed/re-auth according to policy |
| 078 | Read-only low-risk path during AS outage | Follow explicit stale-cache policy |
| 079 | Token revoked during request | In-flight semantics follow documented boundary |
| 080 | Token expires during long upload | Checkpoint/operation policy applies |
| 081 | Token expires during WebSocket session | Re-auth/close policy applies |
| 082 | Token expires during streaming response | Defined stream behavior |
| 083 | Token expires before transaction commit | Sensitive action recheck policy |
| 084 | Session idle timeout | Session/refresh policy applied |
| 085 | Access token used frequently | Absolute expiry unchanged |
| 086 | Introspection hit updates last_used_at | Does not silently extend exp |
| 087 | Shared token across several RS | Resource-specific cache and policy |
| 088 | Token has wrong audience | Reject regardless of TTL |
| 089 | Token has insufficient scope | 403 after valid authentication |
| 090 | Token belongs to wrong tenant | Domain deny |
| 091 | Token from staging reaches production | Environment trust policy rejects |
| 092 | JWT and opaque token same risk profile | TTL selected by threat model, not format |
| 093 | JWT without revoke mechanism | Exposure window assessed |
| 094 | Opaque token with long positive cache | Revoke bound test fails |
| 095 | Short TTL increases token endpoint QPS | Capacity model catches increase |
| 096 | Introspection per request | AS QPS/load test passes |
| 097 | Cache hit ratio changes | Metrics reflect actual behavior |
| 098 | Multi-region revoke | Stable deny measured in every region |
| 099 | Spring Servlet introspector expires token | Authentication rejected |
| 100 | Spring WebFlux introspection timeout | No principal; reactive failure handled |

## 18. Practice lab: choosing lifetimes for Orders and Billing

### Step 1 — Build inventory

List Orders read/write/export and Billing read/refund. Record audience, scopes, principal types, and data sensitivity.

### Step 2 — Assign risk tiers

Mark read-only, write, export, and refund. Refund/export may require shorter TTLs than read-only because the impact of token exposure is larger.

### Step 3 — Define revoke objective

For example, set a target that new requests after revocation must be rejected within 60 seconds. State clearly whether in-flight side effects are included.

### Step 4 — Measure cache and event behavior

Measure positive cache TTL, event delivery p99/p999, invalidation time, missed-event behavior, and regional propagation.

### Step 5 — Choose access TTL candidates

Test a short profile for Billing refund and suitable profiles for Orders read/write. Do not use a single number for everything just to simplify configuration.

### Step 6 — Compute cache budget

Use exp-now-skew to clamp positive TTL; cross-check against the revoke objective and in-flight budget. If the cache budget cannot be met, lower the TTL or improve invalidation.

### Step 7 — Check AS capacity

Estimate issuance QPS when lowering TTL, check introspection QPS separately, refresh concurrency, and AS p99 latency.

### Step 8 — Design client renewal

Renew before expiry with a safety margin and jitter. Distinguish transient AS errors from invalid/revoked refresh credentials.

### Step 9 — Configure AS

Set maximum lifetimes by client/resource/scope profile. Do not allow client requests to exceed the maximum.

### Step 10 — Configure RS

Set introspection client credentials, resource context, positive cache cap, expiry clamp, and fail-closed behavior. Store secrets in a secret manager.

### Step 11 — Run expiry boundary tests

Test immediately before, at, and after exp; test skew and cache hits near expiry.

### Step 12 — Run revoke drills

Warm cache, revoke token, measure stable deny across Orders/Billing and all regions. Test event loss and late active responses.

### Step 13 — Load test

Simulate concurrent client renewals, AS 429/503, pool saturation, and recovery. Verify there is no refresh storm.

### Step 14 — Canary

Canary by client/resource/risk tier. Monitor expiry rejections, refresh failures, cache age, AS latency, and revocation propagation.

### Step 15 — Finalize policy

Record policy version, owner, risk rationale, TTL, cache TTL, revoke objective, session/refresh limits, and review date. Adjust once production telemetry is available.

## 19. Runbook: lifetime too short or too long

### 19.1. Symptoms of lifetime too short

- Rising 401 expired errors.
- Sudden spike in refresh requests.
- Rising AS token endpoint QPS/p99.
- Clients failing to renew in time on slow mobile/networks.
- Batch jobs and long-lived connections getting interrupted.
- Brief AS outages causing many clients to lose sessions simultaneously.

### 19.2. Triage for lifetime too short

1. Identify affected client classes/resources/scopes.
2. Check AS exp/expires_in and client renewal scheduling.
3. Check clock offset, network latency, and safety margins.
4. Check refresh rotation/concurrency.
5. Check AS rate limits, pools, and p99 latency.
6. Check batch/streaming semantics.
7. Distinguish truly expired tokens from introspection dependency errors.

### 19.3. Mitigation for lifetime too short

- Fix client renewal scheduling and jitter.
- Increase AS capacity/connection pools if a bottleneck is confirmed.
- Adjust TTL per risk tier after security review.
- Maintain scope/audience least privilege.
- Never remove expiry validation or fail open on AS errors.

### 19.4. Symptoms of lifetime too long

- Exposed tokens remain usable long after an incident.
- Revocation objective is missed.
- Positive cache age is too high.
- Sessions do not terminate per absolute policy.
- Clients retain tokens in storage/logs for too long.
- Broad scopes persist longer than needed.

### 19.5. Mitigation for lifetime too long

- Reduce maximum access-token lifetime by resource/client policy.
- Narrow scopes/audiences.
- Enable refresh rotation/reuse detection if appropriate.
- Reduce positive cache TTL.
- Improve revocation event propagation.
- Revoke compromised tokens/grants per incident procedure.
- Verify stable deny across all RSs/regions.

### 19.6. Recovery criteria

- Issued exp is within approved policy.
- Clients renew successfully without creating bursts.
- Expired tokens are rejected.
- Revoke propagation meets objective.
- Cache does not exceed exp/revocation budget.
- AS outages do not cause fail-open behavior.
- Long-running operations follow policy.
- Metrics and alerts reflect actual status accurately.

## 20. Production checklist: choosing token lifetimes

### Threat model and policy

- [ ] Lifetime is chosen by risk tier, not a single global default.
- [ ] Every client/resource/scope profile has an owner.
- [ ] Token scopes and audiences are restricted.
- [ ] Privileged actions have dedicated TTL/step-up policies.
- [ ] Token format is not used as an excuse for arbitrarily long TTLs.
- [ ] Access token, refresh token, and session lifetimes are distinguished.
- [ ] Idle timeouts and absolute lifetimes are defined.
- [ ] Long-running operations have expiry/re-auth semantics.
- [ ] Revocation objective is defined and measured.
- [ ] Policy has version, approver, and review date.

### AS issuance and client renewal

- [ ] AS enforces maximum access-token lifetime.
- [ ] Clients cannot self-elevate expires_in beyond policy.
- [ ] AS returns expires_in per contract.
- [ ] exp/introspection metadata contract is defined if RS needs it.
- [ ] Refresh tokens are not sent to the RS.
- [ ] Refresh token idle/absolute lifetimes are clear.
- [ ] Rotation/reuse detection is tested where applicable.
- [ ] Clients renew before expiry with a safety margin.
- [ ] Renewals have jitter/backoff.
- [ ] Concurrent refreshes are handled safely.
- [ ] Batch/service workloads have a renewal strategy.

### RS, cache, and revocation

- [ ] AS returns active=false when expired/revoked per contract.
- [ ] RS does not decode opaque tokens to infer exp.
- [ ] Positive cache TTL does not exceed remaining exp minus skew.
- [ ] Missing exp does not create an infinite cache.
- [ ] Cache hits do not extend absolute expiry.
- [ ] Cache keys separate issuer/resource contexts.
- [ ] Cache values store required metadata, not just Boolean active.
- [ ] Revocation is deny-wins against in-flight responses.
- [ ] Event loss/lag has a fallback bound.
- [ ] Critical routes have an explicit stale-cache policy.
- [ ] AS/cache failures do not create implicit fail-open.

### Time, capacity, and observability

- [ ] AS/RS/cache clocks are synchronized and monitored.
- [ ] Skew margin is small and approved.
- [ ] Expiry boundary tests pass.
- [ ] Token issuance QPS is estimated and load tested.
- [ ] Introspection QPS is measured separately.
- [ ] Refresh bursts/jitter are tested.
- [ ] AS p95/p99, cache age, and error rates are dashboarded.
- [ ] Revocation propagation p99/p999 is measured per region.
- [ ] Metric labels are bounded; raw tokens are not logged.
- [ ] Lifetime/AS outage/revocation runbooks are up to date.

## 21. Conclusion

**Choosing token lifetimes** is a security architecture and operations decision. Access-token lifetime limits how long a credential can be used; refresh/session lifetime governs session continuity; introspection cache TTL decides how long an RS can reuse a prior active decision. These three layers must be designed together.

With opaque access tokens, the AS manages state centrally and can revoke before exp, yet the RS only sees revocations at the cadence of introspection or invalidation mechanisms. Therefore, positive caching, event lag, clock skew, and in-flight requests must be factored into the revocation objective. Token expiration does not automatically stop a previously authorized operation if the application lacks checkpoint/recheck policies.

Choose TTLs based on sensitivity, scope, audience, client type, credential exposure, revocation bounds, and AS capacity. Use short lifetimes for strong privileges, split grants by resource, renew with jitter, clamp caches to exp, protect refresh tokens, and fail closed when a trusted token decision is unavailable. TTL numbers are only meaningful once tested, measured, and approved against the actual threat model.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access-token response, expires_in, refresh-token and grant semantics.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer credential use and error handling.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint and token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and optional exp/token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource-specific token requests.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream token issuance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay mitigation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security hardening and refresh-token protection.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection and authenticated principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** reactive introspection.
- **Spring Boot Reference — OAuth2 Resource Server Configuration:** property configuration and externalized credentials.
- **OWASP OAuth 2.0 Cheat Sheet:** OAuth implementation security guidance.
- **OWASP Secrets Management Cheat Sheet:** protection and rotation of AS client credentials.
- **OWASP Logging Cheat Sheet:** avoiding exposure of tokens and sensitive authentication data.
