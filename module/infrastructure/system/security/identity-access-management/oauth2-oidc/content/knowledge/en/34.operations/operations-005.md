# Quotas, Rate Limits, and Provider Availability

OAuth 2.0/OpenID Connect applications depend on multiple endpoints hosted by the Authorization Server (AS), OpenID Provider (OP), and Resource Servers: discovery, JWKS, authorization, token, refresh, introspection, revocation, UserInfo, and business APIs. Providers routinely enforce limits per client, tenant, user, IP, endpoint, or time window. Exceeding limits can yield `429 Too Many Requests`; when a provider is overloaded or experiencing an outage, clients can encounter `5xx` errors, timeouts, or dropped connections.

Safe operations require distinguishing quotas, rate limits, and concurrency limits; reusing tokens and metadata when appropriate; honoring `Retry-After`; bounding retries; coordinating token refreshes; applying circuit breakers and bulkheads; and tracking capacity and availability. In particular, token endpoint operations that are single-use or rotating—such as authorization codes and refresh tokens—must never be retried blindly after an indeterminate timeout. During provider failures, systems must preserve verification and authorization checks; never drop signature, audience, or scope validation, or switch to an unapproved issuer.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect for authentication, covers authorization codes, PKCE, scopes, access tokens, and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content provides general security architecture and operational guidance, omitting Java-, Spring-, or Spring Security-specific material.

## 1. Distinguishing Quotas, Rate Limits, and Concurrency Limits

These three terms are often grouped together as “API limits,” but they govern distinct operational dimensions.

| Concept | Meaning | Example |
|---|---|---|
| Rate limit | Caps request velocity within a time window or via token/leaky bucket algorithms. | At most 10 requests/second to the token endpoint for one client. |
| Quota | Total budget over a billing/time period or resource class. | 100,000 introspection calls/month or 1 million API units/day. |
| Concurrency limit | Caps in-flight parallel requests/tasks. | At most 20 concurrent refreshes or 50 concurrent introspection requests. |
| Burst limit | Caps short-term traffic spikes allowed above steady state. | Allow a burst of 30 requests, then sustain 5 requests/second. |
| Payload/cost limit | Caps request size or processing weight. | Limit PAR request payload size, batch item count, or query result count. |

A provider may enforce several limits simultaneously. For instance, a client might have a 50,000 token requests/day quota, a 5 requests/second rate limit, and a concurrency limit of 3. Raising concurrency does not increase quota; raising quota does not eliminate rate limits.

## 2. Where Providers Enforce Limits

Never assume a single uniform limit covers the entire system. Providers can enforce distinct limits on:

- Authorization endpoints and interactive logins.
- Token endpoints: authorization code exchange, refresh tokens, client credentials, and supported grants.
- PAR endpoints if using Pushed Authorization Requests.
- Introspection endpoints when Resource Servers validate opaque tokens.
- Revocation endpoints during client logout or grant revocation.
- JWKS and discovery endpoints.
- UserInfo endpoints.
- Business APIs and high-cost operations.
- Client registration, credential changes, or tenant administration.
- MFA, OTP, email/SMS delivery, risk engines, or directories called internally by the provider.

Limits may be keyed by `client_id`, subject, tenant, IP address, certificate, endpoint, grant type, or combinations thereof. Multi-tenant applications must know whether quotas are shared at the client level or isolated per tenant. Never infer provider quotas from a small manual test; rely on official documentation, dashboards, or service contracts.

## 3. Distinguishing Authorization Server Limits from API Limits

An OAuth/OIDC architecture can encounter two independent quota layers:

| Layer | Managing Component | Example Limits | Action When Exceeded |
|---|---|---|---|
| Identity/token provider | AS/OP | Login volume, token issuance, refresh, introspection, PAR, MFA | Wait per `Retry-After`, throttle requests, coordinate refreshes, or ask user to retry. |
| Resource/API provider | Business API or API gateway | Reads/writes, exports, batches, per-resource cost | Throttle by user/tenant/client, queue, paginate, or shed features. |
| Application infrastructure | BFF, gateway, service | Connection pools, worker pools, CPU, DB connections | Backpressure, bulkheads, circuit breakers, scale, or shed load. |

One business request can consume quota across multiple layers: a BFF receives the request, refreshes a token, calls introspection, and then invokes an API. Measure end-to-end requests alongside actual provider call counts rather than counting browser requests alone.

## 4. Reading and Handling HTTP `429`

HTTP `429 Too Many Requests` is defined in RFC 6585. Servers may send `Retry-After` indicating when the client should retry. `Retry-After` may express seconds to wait or an HTTP-date per HTTP semantics.

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/json

{
  "error": "rate_limited",
  "error_description": "Request limit exceeded"
}
```

Clients should:

1. Parse `Retry-After` if present and valid.
2. Honor the wait duration; never retry early merely because the UI wants faster feedback.
3. If `Retry-After` is absent, use exponential backoff with jitter and a retry budget.
4. Cap attempt counts and total retry duration.
5. Never retry business or credential errors that waiting cannot fix.
6. Throttle or queue work rather than letting all clients retry at once.

Some providers send RateLimit fields per RFC 9331 or proprietary headers. Consult provider docs; never assume every API uses identical header names or semantics. Rate-limit headers are operational signals, not authorization grants.

## 5. Exponential Backoff, Jitter, and Retry Budgets

If many clients retry after a fixed delay, they create a “thundering herd”: all return at the exact same instant and overload the provider again. Exponential backoff stretches intervals; jitter spreads retry timestamps.

A common full-jitter formula:

\[
  d_n = U\left(0,\min(d_{max},d_{base}\cdot 2^n)\right)
\]

where `U(0, x)` is a uniform random value between 0 and `x`, `n` is the retry index, `d_base` is the base delay, and `d_max` is the ceiling. When `Retry-After` is present, obey it per contract and optionally add slight jitter past the allowed time to avoid synchronized bursts.

Pseudocode example:

```text
retry(operation, deadline, maxAttempts):
    for attempt in 0 .. maxAttempts - 1:
        response = operation()
        if response.success:
            return response

        if not isRetryable(response):
            return response

        if response.status == 429 and response.retryAfter is valid:
            delay = parseRetryAfter(response.retryAfter)
        else:
            cap = min(MAX_DELAY, BASE_DELAY * 2^attempt)
            delay = random(0, cap)

        if now + delay > deadline:
            return temporaryFailure

        wait(delay)

    return retryExhausted
```

This illustrates control flow only; do not apply identical retry rules to all requests. Before retrying, account for idempotency, server-side commit state, token rotation, and transaction deadlines.

### Retry Budgets

A retry budget caps the total proportion or volume of retry traffic generated over a time window. Once exhausted, clients stop retrying and return a temporary failure instead of amplifying an incident. Budgets can be scoped by service, tenant, endpoint, or dependency. Every retry loop needs an end-to-end deadline; a request must not retry forever just because each individual delay is brief.

## 6. Never Retry Blindly at the Token Endpoint

The token endpoint differs from an ordinary read API. Authorization codes are single-use credentials; refresh token rotation consumes old tokens and issues new ones. If a client sends a `POST` and times out, it may not know whether the server already processed it.

| Request | Retry Risk | Handling |
|---|---|---|
| Discovery/JWKS `GET` | Generally idempotent; bounded retries allowed | Backoff, caching, and refresh-storm limits. |
| Introspection `POST` | Safe to repeat for the same token, yet consumes quota and relies on provider | Policy-driven caching, single-flight, bounded retries on transient errors. |
| Revocation `POST` | Per RFC 7009, designed so repeated revocation has safe semantics; still consumes quota and needs provider checks | Bounded retries when appropriate; never log tokens. |
| Authorization code exchange | Single-use code; server may have consumed code before response dropped | Do not replay blindly; follow provider recovery contract or start a new authorization transaction. |
| Refresh token rotation | Server may have invalidated old token and issued a new one before response dropped | Outcome unknown; do not repeatedly resend old token. Use recovery/idempotency only if provider-supported. |
| Client credentials | May mint a new token per call; retries generate load and redundant tokens | Cache access tokens per client/audience/scope and refresh before expiry. |

An explicit `429` signals rate limiting, yet clients must still honor provider contracts. On timeouts, connection resets, or `5xx` errors after a `POST` was sent, never assume the server did not process it. If the provider documents idempotency keys or recovery endpoints, use them precisely; never invent custom headers assuming support.

## 7. Coordinating Token Refreshes to Prevent Request Storms

If every incoming API call triggers a refresh token request, Authorization Server load climbs rapidly. Multiple browser tabs, BFF instances, or workers refreshing the same token simultaneously also trigger race conditions.

Mitigations:

- Reuse the current access token until close to expiration, per policy.
- Use single-flight: at most one active refresh operation per token/session at a time; other callers await its result.
- Across multiple instances, use distributed locks/leases or compare-and-set/versioning so only one instance updates the token pair.
- Store new access and refresh tokens atomically when the provider rotates refresh tokens.
- Add jitter to early refresh thresholds so sessions do not all refresh simultaneously.
- Bound concurrency and queue depths for refresh jobs.
- Do not refresh indefinitely in the background to keep sessions alive forever; obey absolute and inactivity lifetimes.
- On receiving `invalid_grant`, stop retrying and trigger reauthentication/recovery per policy.

Example: if 10,000 sessions hold access tokens expiring together at 09:00, synchronized refreshes can blow through quotas. When issuing/storing tokens, set a jittered refresh threshold ahead of expiration while checking that the token has sufficient remaining validity for the upcoming request.

## 8. Context-Aware Access Token Caching

Token caching cuts token endpoint traffic, but flawed cache keys can leak privileges across users, tenants, or APIs.

A logical cache key may include:

```text
(issuer, client_id, subject_or_workload, tenant,
 audience/resource, normalized_scope, authorization_context)
```

Rules:

- Never share one access token across users if issued in a delegated context.
- Never share tokens across distinct tenants or audiences.
- Never widen scopes on a cache hit; a token grants only what was issued.
- Track `expires_in`/`exp` and clock skew; refresh ahead of expiry with an appropriate margin.
- Never store tokens in public caches, shared browser storage, or logs.
- Cap cache TTLs so they never outlive token expiration or session policies.
- Evict/invalidate on logout, revocation, user disablement, grant changes, or revoked tenant membership per policy.
- Protect server-side caches with access controls, encryption at rest where appropriate, and data partitioning.

Never cache an access token past `exp`. For opaque tokens, rely on metadata returned by the token endpoint or provider contract; never parse opaque strings to guess expiration.

## 9. Caching Discovery and JWKS to Reduce Provider Load

Discovery metadata and JWKS change far less frequently than tokens. Fetching them on every API call wastes quota and couples API availability directly to the provider.

Designs should:

- Cache metadata per allowlisted issuer.
- Cache JWKS per trusted issuer and `jwks_uri`.
- Respect HTTP cache headers within internal policy caps.
- Enforce bounded TTLs and refresh schedules; never refresh on every request.
- On encountering an unknown `kid`, run at most one concurrent refresh (single-flight), rate-limited.
- If no trusted key is found after refresh, reject the token; never skip signature checks.
- Never fetch arbitrary `jku`/`x5u` URLs from JWT headers.
- Maintain old/new key overlap aligned with rotation schedules and token lifetimes.

During brief provider outages, APIs can continue verifying JWTs with cached keys if those keys/metadata remain within trust policy limits and tokens pass full validation. Reject tokens bearing unknown new keys. Never trust stale keys indefinitely or accept unverified tokens.

## 10. Introspection Quotas and Cache Freshness

Opaque access tokens typically need introspection to confirm `active` state, scopes, audience, subject, and expiration. Calling introspection on every API request can turn the AS into a bottleneck.

Introspection responses may be cached briefly, creating a TTL trade-off:

- Short TTL: reflects revocations faster at the cost of higher introspection traffic.
- Long TTL: cuts load and latency, but revoked tokens stay accepted until cache expiration.

Size TTLs to API sensitivity and revocation SLAs. Financial or administrative operations may demand very short TTLs or live state checks. Lower-sensitivity data may allow longer TTLs if accepted by risk owners. Never cache `active=true` past token expiration or policy limits. When introspection is unavailable and no valid cached result exists under policy, fail closed for sensitive requests.

## 11. Client-Side and Resource-Server Rate Limiting

Clients must shield providers from self-inflicted bursts; Resource Servers must also shield their APIs from excessive requests by any client, user, or tenant.

Common algorithms:

| Algorithm | Characteristics | Best Fit |
|---|---|---|
| Fixed window | Counts requests in fixed intervals; simple, yet permits boundary bursts. | Basic quota enforcement. |
| Sliding window | Estimates/counts over a rolling window; smoother than fixed windows. | APIs needing smoother rate limits. |
| Token bucket | Tokens replenish at steady rate; allows bursts up to bucket capacity. | APIs balancing average throughput and bursts. |
| Leaky bucket | Processes at a constant drain rate, smoothing out bursts. | Queues/workers and steady-capacity downstreams. |
| Concurrency semaphore | Caps concurrent active operations. | Introspection, refresh, exports, or heavy operations. |

Partition limits by client, user, tenant, and endpoint. Rate-limiting by IP alone harms users behind shared NATs; limiting by client ID alone lets one noisy tenant exhaust quota for others.

Never trust client-supplied headers like `X-RateLimit-Remaining` or `X-Tenant-ID` as authoritative. Gateways/APIs must derive principals and tenants from verified credentials and trusted administrative records.

## 12. Circuit Breakers, Bulkheads, and Backpressure

### Circuit Breakers

A circuit breaker tracks dependency errors and latency. Once error rates cross a threshold, the breaker opens and halts outbound calls for a cooldown period before testing recovery in half-open state.

Apply to:

- Token and introspection endpoints.
- Discovery/JWKS fetches.
- UserInfo or risk engines.
- Downstream provider APIs.

Circuit breakers stop applications from hammering failing dependencies. They must never convert failure into “allow.” If tokens or policies cannot be verified for sensitive operations, reject or return temporary errors per semantics; never fail open.

### Bulkheads

Bulkheads isolate connection pools, worker pools, or semaphores across distinct dependencies/operations. For example, introspection calls must not exhaust the entire worker pool and stall login callbacks, logouts, or internal APIs. Isolating pools for token endpoints, introspection, and business APIs keeps one failing dependency from taking down the whole application.

### Backpressure and Queues

When arrivals exceed capacity, slow down or shed load safely:

- Bound all work queues; avoid unbounded queues.
- Return `429` or `503` appropriately when capacity is full.
- Apply admission control before calling the provider.
- Cap batch and page sizes.
- Shed non-essential tasks before impacting logins or token verification.
- Enforce end-to-end deadlines so requests do not hold resources indefinitely.

## 13. Handling Provider Outages Without Lowering Security

Provider outages can disrupt new logins, refreshes, introspection, key discovery, or revocation. Differentiate behavior by token type and available state.

| Scenario | Operational Behavior | Security Boundary |
|---|---|---|
| Token endpoint unavailable for new logins | Return temporary error, preserve transaction within reasonable bounds, or prompt restart. | Never skip code exchange/PKCE or reuse another user's token. |
| Refresh endpoint unavailable | Maintain session state safely until access token expires; retry within budget. | Never extend `exp` or self-mint access tokens. |
| JWT access tokens, JWKS temporarily down | Use trusted cached keys and run full validation. | Reject unknown keys or keys outside trust policy. |
| Opaque tokens, introspection down | Use cached entries only within approved TTL/risk policy; otherwise reject. | Never default to `active=true`. |
| Revocation endpoint down | Record revocation pending, retry boundedly; invalidate local session immediately if policy requires. | Never claim provider revocation succeeded before confirmation. |
| UserInfo unavailable | Rely on verified claims in the ID token if sufficient and valid; if fresh data is needed, error/degrade. | Never treat access tokens as ID tokens or trust client-supplied identity data. |
| Unexpected discovery/JWKS metadata changes | Halt auto-updates and alert; follow trust change process. | Never trust new issuers/endpoints/keys solely because a URL returned them. |

For self-contained JWTs, Resource Servers can verify signatures offline with cached JWKS. However, accepting tokens during a provider outage means recent revocations may not yet take effect. Tie this decision to key/metadata TTLs, access-token lifetimes, risk levels, and SLAs; never rely on unbounded caches.

## 14. Failover and Multi-Region Operations

Failing over to a backup region or endpoint must preserve the trust context:

- Same issuer or explicitly configured issuer in the trust registry.
- Signing keys and JWKS synchronized under the rotation plan.
- Compatible client registrations, redirect URIs, audiences, and grant policies.
- Token endpoint preserves refresh rotation and code-consumption semantics.
- Session/token stores have consistency suitable for refresh token families and revocation state.
- DNS, TLS certificates, health checks, and routing are properly governed.

Never fail over to a different Authorization Server merely because the primary endpoint timed out. A different issuer produces different `sub` values, keys, consent/grants, and token audiences. Multi-issuer setups require deliberate federation or migration design, not automatic retry fallback.

## 15. Capacity Planning and Quota Budgeting

Estimate provider load from user behavior and architecture rather than registered user counts alone.

Illustrative estimation formulas:

```text
token_requests_per_hour =
    active_sessions
  * average_refreshes_per_session_per_hour
  + new_login_token_exchanges
  + service_token_renewals

introspection_requests_per_hour =
    protected_api_requests
  * fraction_requiring_uncached_introspection

jwks_fetches_per_hour =
    scheduled_refreshes
  + bounded_unknown_kid_refreshes
```

Variables to measure in practice:

- Active session counts and activity distributions.
- Access-token lifetimes and refresh thresholds.
- New login, refresh, logout, and reauthentication rates.
- Mix of opaque vs. JWT access tokens.
- Introspection cache hit ratio.
- Numbers of issuers, tenants, clients, and key rotations.
- Bursts at workday start, post-deployment, or post-outage.
- Retry amplification and concurrent tabs/workers refreshing.

Reserve headroom for peak traffic, retries, and key rotations; avoid running near 100% average quota utilization. Track separate quota budgets for login, refresh, introspection, PAR, and business APIs if the provider meters them independently.

## 16. Availability, SLIs/SLOs, and Error Budgets

Availability is more than “the endpoint returns HTTP `200`.” Measure the end-to-end journeys users and APIs must complete.

Example SLIs:

| SLI | Measurement | Useful Breakdowns |
|---|---|---|
| Authorization completion rate | Share of valid initiated login transactions that complete | Issuer, client, browser, error class. |
| Token endpoint success rate | Share of successful token/refresh calls, excluding client credential misconfigs | Grant type, issuer, tenant, status. |
| Token endpoint latency | p50/p95/p99 latency | Endpoint, region, grant type. |
| Introspection availability | Share of introspection calls returning valid responses within deadline | Resource Server, issuer, cache status. |
| JWKS freshness | Metadata/JWKS cache age and time to adopt new keys | Issuer, unknown `kid`, refresh outcome. |
| Refresh success rate | Share of valid refreshes succeeding, tracking `invalid_grant` separately | Client, token family state, region. |
| API throttling | Share of requests receiving `429` and quota consumption | Tenant, subject, client, endpoint. |
| End-to-end login availability | Share of users able to complete login and establish a session | Browser/platform, provider, region. |

Align SLOs with owners and provider contracts. Error budgets help decide when to freeze deploys or shed features to prioritize stability. Do not apply a single identical SLO across token, introspection, and UserInfo endpoints if their criticality differs.

## 17. Monitoring and Alerting

Track at minimum:

- Counts of `429`, `5xx`, timeouts, and connection errors by endpoint/provider.
- Rates and latencies of authorization code exchanges, refreshes, introspection, and revocation.
- `Retry-After` distributions, retry counts, retry budget exhaustion, and circuit breaker states.
- Token cache hit ratios, refresh single-flight waiters, and distributed lock contention.
- `invalid_grant`, `invalid_client`, `invalid_scope`, and `invalid_token` grouped by cause.
- JWKS cache age, unknown `kid`, refresh failures, and key rotation events.
- Queue depth, worker utilization, connection pool saturation, and downstream latency.
- Quota consumption, projected exhaustion, and top quota-consuming tenants/clients.
- Session creation failures, login completion rates, and pending logouts/revocations.

Alerts should separate provider outages from client misconfigurations. For example, a sudden jump in `invalid_client` often signals broken credential rotation rather than rate limiting. Rising `invalid_grant` after a deploy may indicate refresh races or redirect/configuration errors.

Never log access tokens, refresh tokens, ID tokens, authorization codes, client secrets, private keys, DPoP proofs, or session cookies. Use request IDs, issuer aliases, client IDs, categorized tenant IDs, and non-sensitive reason codes.

## 18. Runbook for `429` and Provider Degradation

When `429` rates rise:

1. Identify the throttled endpoint and quota dimension (client, tenant, IP, grant, or region) from dashboards and provider responses.
2. Inspect `Retry-After` and quota headers per provider documentation.
3. Check for refresh storms, recent deployments, retry loops, or concurrent tabs refreshing.
4. Enable or tighten single-flight, backoff, jitter, retry budgets, and concurrency caps.
5. Pause non-essential background jobs or shrink batch sizes.
6. Verify whether token caches or introspection caches are being bypassed or using overly short TTLs.
7. If quota nears exhaustion, shed low-priority quota-heavy features; never skip token validation.
8. Communicate status and ETAs based on provider updates; never promise unconfirmed recovery times.
9. As the provider recovers, open circuits gradually via half-open state and ramp traffic slowly.
10. Conduct root-cause analysis, tune capacity budgets, and test recurring scenarios.

During token endpoint or introspection outages:

- Identify token types and offline verification feasibility via cached keys.
- Halt unbounded retries.
- Never establish new sessions without completed authentication/token validation.
- Never extend access tokens by altering `exp` or trusting unverified tokens.
- For opaque tokens, use cached introspection only within approved TTL/risk policies; once cache expires, fail closed on sensitive requests.
- Keep logout/revocation pending states explicit; never report revocation succeeded without provider confirmation.

## 19. Operational Testing Matrix

| Test Case | Expected Outcome |
|---|---|
| Provider returns `429` with `Retry-After` | Client waits the exact duration and avoids retry storms. |
| Provider returns `429` without `Retry-After` | Exponential backoff + jitter and retry budget engage. |
| Multiple instances refresh one token concurrently | Single-flight/lock/CAS prevents uncontrolled refresh races. |
| Refresh `POST` times out after sending | Client marks outcome unknown; does not endlessly replay old token. |
| Authorization code exchange times out | No session created without verified token response; transaction handled per provider contract. |
| JWKS endpoint briefly fails, cached key still trusted | JWT verified offline per policy; validation checks remain intact. |
| JWT carries new `kid` during JWKS outage | Token rejected; no untrusted keys used. |
| Introspection endpoint down and cache TTL expired | Sensitive requests rejected/fail temporarily; never assumed active. |
| Revocation endpoint down | Local session invalidated per policy; provider revocation state recorded as pending. |
| Circuit breaker opens | Requests blocked cleanly; never fails open. |
| Refresh queue reaches capacity | Backpressure/temporary error; no unbounded queue growth. |
| Single tenant consumes heavy quota | Fairness/quota isolation protects peer tenants. |
| Token cache key omits tenant/audience | Tests catch cross-context token leakage risk. |
| Provider fails over to backup region | Issuer, keys, audience, client registration, and token semantics stay valid. |
| New provider has a different issuer | No automatic cutover; requires explicit trust onboarding/federation. |
| Clock skew increases | Alerts fire; token validation does not arbitrarily widen tolerance. |
| Logs/traces during failures | Zero raw tokens, codes, secrets, or cookies present. |

## 20. Operational Checklist

- [ ] Maintain a table of quota/rate/concurrency limits per endpoint/provider/client/tenant.
- [ ] Distinguish provider limits from API limits and internal infrastructure limits.
- [ ] Handle `429` and `Retry-After`; apply backoff, jitter, retry budgets, and deadlines.
- [ ] Never blindly retry authorization code exchanges or refresh rotations after timeouts.
- [ ] Implement single-flight and distributed coordination for refreshes per session/token family.
- [ ] Cache access tokens partitioned by issuer/client/subject/tenant/audience/scope context.
- [ ] Cache discovery/JWKS per issuer; bound unknown `kid` refreshes.
- [ ] Size introspection cache TTL to revocation SLAs and risk levels.
- [ ] Configure circuit breakers, bulkheads, backpressure, and bounded queues.
- [ ] Provider outages never bypass signature, issuer, audience, scope, or object authorization checks.
- [ ] Maintain approved failovers; never switch issuers automatically on provider failure.
- [ ] Reserve capacity budgets/headroom for peaks, retries, refreshes, and key rotations.
- [ ] Establish SLIs/SLOs, dashboards, alerts, and `429`/outage runbooks.
- [ ] Track pending revocations explicitly rather than reporting premature success.
- [ ] Ensure logs/metrics exclude tokens, codes, secrets, proofs, and cookies.
- [ ] Periodically drill outages, quota exhaustion, key rotations, and refresh races.

## 21. Takeaways

Quotas cap total consumption budgets; rate limits cap velocity; concurrency limits cap in-flight tasks. Providers enforce separate limits across authorization, token, refresh, PAR, introspection, revocation, JWKS, UserInfo, and API endpoints. On `429`, honor `Retry-After`; if absent, use exponential backoff, jitter, retry budgets, and deadlines. Never blindly retry authorization codes or refresh token rotations after indeterminate timeouts. Reuse access tokens, cache metadata/JWKS, and coordinate refreshes to reduce load while partitioning caches by issuer, client, subject, tenant, audience, and scope. Circuit breakers, bulkheads, and backpressure protect availability without failing open. For JWTs, trusted cached keys support offline verification per policy; opaque tokens require introspection or valid caches. Never skip verification, switch issuers automatically on outage, or claim revocation succeeded without confirmation. Measure quotas, latency, error rates, cache freshness, and retry amplification for predictable operations.

## Standards References

- RFC 6585 — *Additional HTTP Status Codes*, Section 4: `429 Too Many Requests`.
- RFC 9110 — *HTTP Semantics*, `Retry-After` field and related retry semantics.
- RFC 9331 — *The RateLimit Fields for HTTP*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, token endpoint and refresh tokens.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Discovery, ID Tokens, and UserInfo.
