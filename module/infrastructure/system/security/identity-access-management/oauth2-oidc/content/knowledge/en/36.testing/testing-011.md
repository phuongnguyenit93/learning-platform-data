# Testing Provider Outages, Timeouts, and Rate Limits

OAuth 2.0 and OpenID Connect (OIDC) depend on the authorization server or OpenID Provider (OP) at multiple points across the session lifecycle. Users cannot sign in when the authorization endpoint is down; backends cannot exchange authorization codes when the token endpoint is overloaded; resource servers cannot verify new JWTs when the JWKS endpoint is unreachable; and APIs may reject opaque tokens when the introspection endpoint is disrupted.

These failure modes must be tested intentionally. A system may perform well when the provider is healthy yet cascade into failure when latency spikes, connections drop, 429 responses appear, or many requests retry simultaneously. Conversely, overly broad fallback mechanisms can keep a service running by skipping token verification or accepting expired permissions.

Resilience testing must answer two questions simultaneously: what functionality does the system preserve when the provider degrades, and which security controls remain strictly enforced? This lesson focuses on testing provider outages, timeouts, and rate limits across web apps, mobile apps, backends, and resource servers.

After this lesson, learners will be able to:

- Map OAuth/OIDC endpoints and identify the impact when each endpoint is disrupted.
- Design fault injection for timeouts, connection resets, DNS/TLS failures, HTTP 5xx, and 429 rate limits.
- Distinguish transient infrastructure errors from OAuth errors that cannot be fixed by retrying.
- Choose timeouts, deadlines, retries, backoff, and jitter suited to each endpoint's semantics.
- Test JWKS caches, introspection caches, circuit breakers, and bulkheads.
- Safely handle single-use authorization codes and refresh token rotation when responses are lost.
- Verify the system preserves token verification and authorization while the provider is unavailable.
- Measure, log, and rehearse incident handling without exposing credentials.

## 1. Provider Dependency Map

Not every request in an OAuth/OIDC application needs to call the provider. Before testing, identify which endpoint is called when and which component is responsible for calling it.

| Endpoint or Component | Calling Component | Function | Impact When Disrupted |
|---|---|---|---|
| Discovery metadata | OAuth client or backend | Fetch issuer, endpoints, and capabilities | Cannot bootstrap config or refresh metadata |
| Authorization endpoint | Browser/external user-agent | Login and consent | Users cannot initiate or complete login |
| Token endpoint | Client/backend | Exchange codes, refresh tokens, or execute grants | Cannot obtain new tokens |
| JWKS endpoint | Client or resource server | Fetch public keys to verify JWTs | May be unable to verify tokens using uncached keys |
| Introspection endpoint | Resource server | Check opaque token status | Cannot verify token status once cache is no longer fresh |
| Revocation endpoint | Client/backend | Request token revocation | Cannot confirm revocation from authorization server |
| UserInfo endpoint | OIDC client | Fetch profile claims | Features depending on UserInfo may degrade |
| Logout endpoint | Browser/client | End session at OP | SSO session may remain active |

Some systems also place gateways, service meshes, DNS resolvers, proxies, or cache stores in between. The dependency map must record caller, target hostname, environment, timeouts, authentication mechanism, caching, and operational owner.

### 1.1. Distinguishing Interactive vs. API Functions

The authorization endpoint is typically invoked in a browser or external user-agent. When this endpoint goes down, users cannot start new logins, yet existing application sessions can continue working if their sessions and access tokens remain valid per policy.

The token endpoint affects exchanging codes or refreshing tokens. While the current access token remains unexpired, the application can keep calling APIs as long as the resource server verifies tokens locally or via trust mechanisms without calling the provider per request.

JWKS and introspection endpoints fail differently:

- For JWTs, the resource server can verify signatures using cached keys if those keys belong to a trusted issuer and remain permitted by policy. Tokens carrying an unknown `kid` cannot be accepted without fetching a trusted key.
- For opaque tokens, resource servers typically need introspection. Without a sufficiently fresh `active` result per policy, the resource server must reject the request or apply an explicitly approved degraded state.

Never treat "the provider is failing" as justification to accept unverified tokens, skip audience checks, or trust client-supplied permission claims.

## 2. Testing Goals and Principles

A test campaign needs concrete objectives, such as:

- Measure how quickly users receive a clear notice when the login provider is unavailable.
- Confirm APIs validating JWTs with cached keys continue operating per policy during a brief JWKS outage.
- Confirm APIs reject tokens with unknown keys when JWKS cannot be fetched.
- Measure error rates and recovery time when the token endpoint returns 429.
- Verify refresh token rotation is not broken by concurrent requests.
- Confirm local logout completes even when the revocation endpoint is unresponsive.
- Confirm retries do not amplify load while the provider is overloaded.

Principles to uphold:

1. Use test environments, test tenants, and synthetic accounts; never inject destructive load against production providers.
2. Define failure rates, injection duration, test traffic, and abort criteria beforehand.
3. Break only the specific dependency under test so outcomes remain explainable.
4. Measure behavior across client, gateway, authorization server, and resource server.
5. Never disable signature validation, TLS validation, audience validation, or authorization to make tests pass.
6. Test recovery after the provider returns to health, not only behavior during the outage.
7. Never include access tokens, refresh tokens, authorization codes, client secrets, or private keys in test reports and logs.

### 2.1. Fault Types to Simulate

| Fault Type | Example | Testing Goal |
|---|---|---|
| Latency | Provider responds slower than normal | Timeouts, deadlines, and resource bounds |
| Timeout | No response before deadline | Uncertain-state handling and retries |
| Connection failure | DNS failure, refused, reset | Distinguish transport errors from protocol errors |
| TLS failure | Invalid certificate, handshake failure | Preserve TLS verification |
| Server failure | HTTP 500, 502, 503, 504 | Backoff and recovery |
| Rate limit | HTTP 429 and `Retry-After` | Respect limits, prevent retry storms |
| Partial failure | Token endpoint healthy while JWKS fails | Dependency and feature isolation |
| Bad response | Malformed JSON, missing fields, wrong issuer | Reject invalid responses |
| Key rotation | New `kid` appears during JWKS outage | Safe caching and signature verification |
| Recovery | Provider becomes healthy again | Reset breakers, refresh caches, ramp traffic |

## 3. Preparing the Fault-Injection Environment

You can use a mock provider, a test tenant of a real provider, or a test proxy capable of controlled fault injection. Each fits different goals.

**Mock provider** works well for testing exact OAuth/OIDC responses such as 429, `invalid_grant`, JWKS missing keys, or metadata with wrong issuer. It yields repeatable tests independent of external vendor state.

**Test tenant of a real provider** works well for verifying real interactions like discovery, TLS, client authentication, published rate limits, and refresh token behavior. Respect provider testing limits.

**Fault-injection proxy** works well for injecting latency, resetting connections, or blocking specific hostnames. Place the proxy inside the test environment and scope it strictly to assigned flows.

### 3.1. Pre-Run Controls

Before injecting faults, record a baseline:

- Success rates for login, token exchange, refresh, and API requests.
- p50, p95, and p99 latency per endpoint.
- Concurrent requests and throughput.
- JWKS/introspection cache hit ratios.
- Token validation failures by cause.
- Retry counts and actual requests hitting the provider.
- Clock synchronization and network health.

Define upfront:

- Fault injection duration.
- Error rate or injected latency level.
- Maximum traffic volume.
- SLO or abort thresholds.
- Responsible observers and rollback owners.
- Verification that no test credentials or synthetic data leak or remain behind.

Do not break multiple endpoints simultaneously if the goal is isolating a single endpoint's impact. Only after individual failures are understood should controlled combinations be tested.

## 4. Testing Outages Per Endpoint

### 4.1. Authorization Endpoint

Simulate the authorization endpoint returning 503, timing out, failing DNS, or failing TLS handshakes.

Verify:

- Browser displays a clear temporary login-unavailable message.
- Client does not create an authenticated session without valid authentication results.
- Users can retry once the provider recovers.
- Clicking sign-in does not spawn excessive duplicate authorization transactions.
- `state`, `nonce`, and PKCE verifier of failed transactions are consumed or cleared per policy.
- An existing application session is not logged out unintentionally merely because a new login fails.
- Client does not silently fall back to another issuer or untrusted login page without explicit configuration and selection.

Never fall back automatically to a weaker local account mechanism during an SSO outage if that could bypass tenant authentication policy. Any fallback identity provider must be separately configured and tested with equivalent issuer, audience, and policy verification.

### 4.2. Token Endpoint

The token endpoint can become slow, return 429/5xx, or close connections after receiving a request.

Test two distinct cases:

**Authorization code exchange:** Codes are short-lived and single-use. If the client times out after sending the token request, the server may have consumed the code and issued tokens while the response was lost. The client cannot tell whether the code remains usable.

- Never blindly retry the same authorization code.
- If transport proves the request was never sent, handle per specific connection logic.
- If uncertain whether the server processed it, treat state as uncertain; surface the error and start a fresh authorization transaction when needed.
- Never create an application session until a valid token response is received and verified.
- Never log codes or token responses for debugging.

**Refresh token exchange:** With refresh token rotation, a single refresh can invalidate the old token and return a new one. If the response is lost after server-side rotation, resending the old refresh token may be flagged as reuse and revoke the token family per provider policy.

- Synchronize refresh requests so at most one refresh is in flight per session.
- Persist new tokens safely in order upon receiving a valid response.
- Never let multiple threads or tabs use the same refresh token simultaneously.
- When refresh outcome is unknown, do not endlessly retry the old token; apply recovery or require re-login per authorization server response and policy.

### 4.3. JWKS Endpoint

Simulate JWKS endpoint timeouts, 5xx responses, DNS failures, or key sets missing a needed `kid`.

Verify:

- Tokens carrying a cached `kid` still verify per cache policy.
- Tokens carrying a new `kid` trigger a single controlled refresh.
- Concurrent requests encountering an unknown `kid` do not cause a JWKS request storm.
- If a trusted key cannot be obtained, the token is rejected.
- Keys are never fetched from arbitrary URLs in JWT headers.
- Keys from another issuer are never used merely because `kid` collides.
- Upon provider recovery, caches refresh and tokens using the new key verify properly.

One case to test explicitly is an issuer removing a key due to a security incident. Long cache TTLs can retain an old key after the issuer wants trust revoked. An emergency key-distrust or invalidation path is required rather than relying solely on normal TTLs.

### 4.4. Introspection Endpoint

For opaque access tokens, simulate introspection endpoint slowdowns, 429/5xx, or unreachable connections.

Verify:

- Resource server uses cached results within permitted freshness if policy allows.
- Caches never extend `active` status beyond approved bounds.
- When cache expires and introspection is unavailable, requests fail safely.
- Resource server does not treat opaque tokens as JWTs or attempt decoding them.
- Introspection responses with wrong issuer, missing `active`, or wrong audience are rejected.
- Upon endpoint recovery, caches and requests resume without traffic spikes.

If a product permits brief degraded operation based on cached introspection results, explicitly define maximum TTL, eligible endpoints, data sensitivity, and the risk of accepting revoked tokens during that window. That is a policy decision, not an automatic fallback.

### 4.5. Revocation Endpoint

Simulate revocation endpoint timeouts, 429s, or 5xx responses when users log out or admins revoke tokens.

Verify:

- The application invalidates the local session immediately per design.
- Local credentials are wiped from appropriate storage.
- The system does not claim remote revocation succeeded without confirmation.
- If server-side retries or queues exist, credentials are protected and retries are bounded.
- Pending revocation state is observable and alerted.
- APIs continue enforcing token expiration, introspection, or designed revocation mechanisms.

Local logout and server-side token revocation are distinct actions. If the revocation endpoint is unavailable, the application must still terminate the local session per policy and report accurately if needed that provider-side revocation remains unconfirmed.

### 4.6. Discovery Metadata and UserInfo

For discovery metadata, test valid caching, refresh timeouts, metadata changing endpoints, and metadata with mismatched issuer. Clients must never adopt new metadata merely because it fetched successfully; `issuer` and endpoints must satisfy trust configuration.

For UserInfo, test timeouts or rate limits separately. If the app already holds minimum claims from a verified ID token and does not need UserInfo for the current decision, UserInfo-independent features can keep working. If policy requires fresh UserInfo data, handle failures per policy and never treat stale profiles as freshly verified.

## 5. Timeouts and Deadlines

A timeout bounds how long one operation waits for a response. A deadline bounds total elapsed time across an entire execution chain, including retries and wait intervals between them.

A token request may span:

1. DNS resolution.
2. TCP connection.
3. TLS handshake.
4. Sending the request.
5. Waiting for the response.
6. Parsing and verifying the response.

Configuring only one overly long total timeout can hold threads indefinitely and exhaust connection pools. Setting timeouts too short can abort valid requests under normal provider load.

### 5.1. Separating Timeouts by Stage

Configure separately:

- DNS timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout.
- Overall request deadline.
- User-facing authorization transaction timeout.

Exact values must reflect latency baselines, SLOs, network placement, and provider limits. No single number fits all systems.

### 5.2. Request-Wide Deadlines

An operation can traverse multiple services. If each service picks its own generous timeout, total wait time can far exceed the caller's original deadline.

For example, the browser waits on a BFF, the BFF calls the token endpoint, and a gateway calls internal services. Propagate or compute remaining deadlines so downstream layers stop waiting once the caller has already timed out.

When a deadline expires:

- Cancel safely cancelable work.
- Release connections and threads.
- Record timeouts by endpoint and stage.
- Never infer the provider did not process the request.
- For single-use or rotated credentials, handle uncertain state per protocol.

### 5.3. Testing Timeout Boundaries

Test these cases:

- Response arrives just before deadline.
- Response arrives just after deadline.
- DNS succeeds yet TCP times out.
- TCP succeeds yet TLS handshake times out.
- Request sent yet response drops mid-stream.
- Full response received yet parsing fails.
- One node is slow while others are healthy.
- Caller deadline expires while downstream keeps running.

Specifically verify resource cleanup after timeouts: connection pools, worker threads, pending futures, retry queues, and transaction records must never grow unbounded.

## 6. Retries, Backoff, and Jitter

Retries can overcome transient glitches, yet poorly designed retries amplify incidents. When a provider is overloaded, thousands of clients retrying immediately add load and prolong outages.

### 6.1. Bounded Exponential Backoff

A common strategy increases wait intervals across attempts:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
actual_delay = random(0, delay)
~~~

Random jitter prevents clients from retrying in lockstep. Enforce:

- Maximum retry count.
- Overall deadline.
- Max delay cap.
- Jitter.
- Per-endpoint or per-client retry budget.
- Immediate stop on non-retryable errors.

Never retry infinitely, and never let every layer retry independently without a shared budget. If client, gateway, and backend each retry three times, one logical request can multiply into many provider requests.

### 6.2. Classifying Retryable Errors

| Result | Typical Handling |
|---|---|
| Transient DNS timeout | Bounded retry with backoff if deadline remains |
| Connection reset before sending request | May retry per semantics and transport evidence |
| HTTP 429 | Honor `Retry-After` if present, slow down, and bound retries |
| HTTP 500/502/503/504 | Controlled retry if operation semantics allow |
| TLS certificate invalid | Never retry blindly; fix certificate or trust config |
| Hostname mismatch | Never bypass hostname verification |
| HTTP 400 `invalid_request` | Fix request; never retry verbatim |
| `invalid_client` | Inspect client authentication and config |
| `invalid_grant` | Inspect code/refresh token, expiry, reuse, and transaction; never retry blindly |
| `invalid_scope` | Fix scopes or policy; never retry verbatim |
| `access_denied` | Honor denial; never auto-resend |
| Schema-invalid response | Reject and investigate; never treat missing fields as default permissions |

This table is operational guidance; final decisions must consider endpoint, HTTP method, and protocol semantics.

### 6.3. Authorization Codes Are Not Normal Retryable Requests

Authorization codes can typically be exchanged only once. When the token endpoint times out after receiving a code, the client cannot know whether the server consumed the code.

Never resend codes inside a generic retry loop. Unless transport proves the request was never sent, treat the exchange as uncertain and start a new authorization flow when needed. Create sessions only after receiving and verifying a valid token response.

### 6.4. Refresh Token Rotation Requires Single-Flight

If multiple requests concurrently notice an access token nearing expiration, they may send the same refresh token together. With rotation, at most one can succeed; subsequent requests using the old token risk triggering reuse detection.

Controls:

- Lock or coordinate refreshes per session/credential.
- Allow one active refresh request; other callers wait for its result.
- Update access token and new refresh token as one consistent operation.
- Prevent other tabs or workers from using old tokens once rotation finishes.
- When outcome is uncertain, apply provider-compliant recovery instead of blind retries.
- Emit metrics for refresh collisions and reuse detections without logging tokens.

## 7. Testing Rate Limits and HTTP 429

Rate limits cap request rate or concurrency sent to a provider. Providers may enforce quotas by client, IP, user, tenant, endpoint, or combinations thereof.

When throttled, servers may return HTTP 429 Too Many Requests, often with `Retry-After`. Clients must honor this response, back off, and avoid immediate retries.

### 7.1. Rate-Limit Scenarios to Simulate

- One client exceeds its token endpoint quota.
- Many users in the same tenant refresh simultaneously.
- One resource server generates excessive introspection requests.
- Multiple instances refresh JWKS concurrently on an unknown `kid`.
- One client sends duplicate authorization requests from repeated user clicks.
- A system retries simultaneously right as the provider recovers.
- One client is throttled while other clients retain quota.

### 7.2. `Retry-After`

When a response includes `Retry-After`, clients should honor the requested delay within caller deadlines and retry policies. Values may specify delay seconds or an HTTP-date.

Test:

- Valid numeric seconds `Retry-After`.
- Valid HTTP-date `Retry-After`.
- Missing or unparseable header.
- Wait duration exceeding caller deadline.
- Multiple clients receiving identical `Retry-After`.
- Client clock skew when parsing HTTP-date.

Never retry earlier than the provider requested merely because UI is waiting. If the delay exceeds the deadline, return a temporary status to the caller or route work to an appropriate workflow.

### 7.3. Concurrency and Request-Rate Limits

Rate limits are not solely requests per second. Providers may restrict concurrent connections or calls to sensitive endpoints. Systems can apply:

- Token buckets or leaky buckets for pacing.
- Semaphores capping concurrent requests.
- Bounded queues absorbing brief bursts.
- Single-flight coalescing identical refresh requests.
- Caching per policy to reduce discovery, JWKS, or introspection calls.
- Per-tenant/per-client fairness so one tenant cannot starve shared quotas.

Queues must be bounded. When full, reject or shed load controllably rather than buffering requests indefinitely in memory.

### 7.4. Preventing Retry Storms and Thundering Herds

When a provider recovers, many clients may retry together. To avoid sudden load spikes:

- Use exponential backoff and jitter.
- Cap concurrent requests.
- Stagger token and cache refresh times.
- Coalesce JWKS refreshes per issuer.
- Avoid retrying the same error at every layer.
- Enforce retry budgets and circuit breakers.
- Track retry requests relative to original requests.

A useful metric is retry amplification:

~~~text
retry_amplification =
    total_provider_requests / original_logical_requests
~~~

If this ratio climbs sharply during provider degradation, retry policies are worsening the load.

## 8. Circuit Breakers, Bulkheads, and Caches

Resilience patterns contain blast radius when providers become unstable. Configure them per dependency and never substitute them for security validation.

### 8.1. Circuit Breaker

A circuit breaker typically has three states:

- **Closed:** requests pass through; failures are tracked.
- **Open:** temporarily stops calling the dependency after exceeding error thresholds.
- **Half-open:** lets limited probe requests through to check whether the provider recovered.

Illustrative flow:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Errors exceed threshold
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

Test:

- Error thresholds and measurement windows.
- Open duration.
- Probe counts in half-open.
- Behavior when multiple instances open breakers together.
- Error classification: 429, 5xx, timeouts, and configuration bugs must not be lumped indiscriminately.
- Recovery without creating request bursts.

An open circuit breaker never means tokens are accepted while the provider is unavailable. Without valid verification evidence, requests must still be rejected.

### 8.2. Bulkhead

Bulkheads isolate resources per dependency so an outage on one endpoint cannot exhaust threads or connection pools across the entire application.

Examples:

- Separate pool for the token endpoint.
- Separate pool for introspection.
- Separate concurrency limit for JWKS refreshes.
- Separate queue for revocation or background tasks.
- Cap on concurrent login requests.

Test hanging introspection calls to confirm the token endpoint and unrelated APIs do not run out of threads. Also verify dedicated pools are not sized so small they trigger false timeouts under normal provider traffic.

### 8.3. JWKS Cache

A JWKS cache lets resource servers verify JWTs during brief JWKS outages, provided you distinguish:

- `kid` already cached and key remains trusted per policy.
- Unknown `kid`, requiring refresh.
- Key urgently removed by issuer.
- Metadata or JWKS cache past maximum age.

Never use keys from unverified sources. If a new key cannot be fetched and signatures cannot be verified, reject the token. Support emergency key distrust when an issuer announces a key compromise.

### 8.4. Introspection Cache

Introspection caches reduce provider load, yet caching `active` allows revoked tokens until the TTL expires.

Define:

- Maximum TTL for `active` results.
- Whether `inactive` results are cached.
- Cache keys binding issuer, token fingerprint, and resource context properly.
- Invalidation behavior on revocation events.
- Behavior when cache expires and introspection fails.
- Sensitive endpoints/actions requiring live state checks.

Never store raw tokens as cache keys when safe fingerprints suffice. Never return `active` simply because the cache backend errored or missed.

## 9. Fail-Safe Behavior When Providers Are Unavailable

Availability must never come at the expense of skipping authentication or authorization checks. Decide upfront which functions may continue and which conditions must reject.

| Scenario | Policy-Acceptable Behavior | Behavior to Avoid |
|---|---|---|
| Authorization endpoint down | Report login temporarily unavailable; keep valid existing sessions | Creating unauthenticated login sessions |
| Token endpoint down | Keep using valid existing access tokens per policy; prompt re-login when needed | Minting fake tokens or retrying codes infinitely |
| JWKS down, cached `kid` | Verify with cached key if still trusted and policy allows | Skipping signature checks |
| JWKS down, unknown `kid` | Reject token | Trusting decoded payload |
| Introspection down | Use fresh cache if policy allows; otherwise reject | Treating opaque tokens as active by default |
| Revocation down | End local session; mark remote revocation unconfirmed | Reporting remote revocation succeeded without confirmation |
| UserInfo down | Continue if needed claims are already verified and policy allows | Treating stale profile claims as freshly verified |
| Rate limited | Back off, honor `Retry-After`, return temporary status | Continuous retries or switching to untrusted issuers |

For JWTs, local verification can reduce runtime provider dependence briefly, yet signatures, issuer, audience, timestamps, and policies must still be checked. For opaque tokens, without a valid introspection result or active cache entry, the resource server has no grounds to accept.

## 10. Test Matrix for Timeouts, Outages, and Rate Limits

A test matrix ensures each dependency and credential type is exercised separately.

| Endpoint | Fault Injection | Expected Result |
|---|---|---|
| Authorization | 503 | Login fails with clear message; no session created |
| Authorization | Timeout after user authenticated | Client handles expired/uncertain transaction; no fake session |
| Token | 429 + `Retry-After` | Bounded retries honoring requested wait |
| Token | Timeout after sending code | No blind code retries; no session without token response |
| Token | 5xx during refresh rotation | No refresh storm; uncertain state handled safely |
| JWKS | Timeout, cached `kid` | Verify per cache policy |
| JWKS | Timeout, new `kid` | Reject because unverifiable |
| JWKS | 429 | Coalesced refresh, backoff, and bounded concurrency |
| Introspection | 503 | Valid active cache used if policy allows; expired rejects |
| Introspection | 429 | Pace requests and prevent request storms |
| Revocation | Timeout | Local logout succeeds; remote status pending/unknown |
| Discovery | Metadata with wrong issuer | Reject metadata and keep trusted endpoints unchanged |
| UserInfo | Timeout | UserInfo-dependent features degrade cleanly |
| Network | DNS failure | Report dependency error; never fall back to untrusted hostnames |
| TLS | Invalid certificate | Reject connection; never disable validation |

Beyond individual rows, test recovery: provider recovers, breaker closes, caches refresh, queues drain within bounds, and new requests are unaffected by stale failure state.

## 11. End-to-End Testing and Pseudo-Tests

An end-to-end test can simulate the provider returning 429 on the token endpoint while multiple users complete login.

~~~text
test_token_endpoint_rate_limit_does_not_create_retry_storm:

    provider.token_endpoint = respond_429(
        retry_after = 5 seconds,
        for_first = configured_request_count
    )

    start_concurrent_authorization_code_exchanges(test_users)

    assert client_respects_retry_after()
    assert retry_count_is_bounded()
    assert total_deadline_is_respected()
    assert no_unbounded_queue_growth()
    assert no_duplicate_application_sessions()
    assert authorization_codes_are_not_retried_blindly()
    assert no_tokens_or_codes_are_written_to_logs()

    provider.token_endpoint = healthy()

    assert circuit_breaker_recovers()
    assert request_rate_ramps_up_gradually()
    assert new_authorization_transactions_succeed()
~~~

Another test for JWKS:

~~~text
test_unknown_kid_fails_closed_when_jwks_is_unavailable:

    cache.store(trusted_key(kid = "known-key"))

    provider.jwks_endpoint = timeout()

    knownToken = signToken(kid = "known-key")
    unknownToken = signToken(kid = "new-key")

    assert verify(knownToken) == according_to_cache_policy
    assert verify(unknownToken) == rejected
    assert signature_validation_is_never_skipped()
    assert jwks_refresh_is_coalesced()
    assert no_untrusted_key_is_loaded()
~~~

Pseudo-tests must be translated into real tests at appropriate layers. For token rotation tests, use a stateful mock provider tracking refresh tokens to test reuse detection and lost responses rather than mocking a static HTTP 500.

### 11.1. Verifying Post-Error Application State

Do not check only HTTP statuses. Confirm:

- No application session was created when token exchange did not complete.
- Failed authorization transactions expired or were consumed properly.
- No existing valid tokens were overwritten by error responses.
- No newly rotated refresh token was lost to a race condition.
- Queues and caches do not retain credentials past expiration.
- Users receive actionable states such as trying again later or signing in again.
- Tenant and issuer contexts never changed during retries.

## 12. Resilience Observability and Metrics

To know whether retries and fallbacks behave properly, measure both errors and generated load.

Recommended metrics:

| Group | Suggested Metric |
|---|---|
| Availability | Success/error rate by endpoint and issuer |
| Latency | p50, p95, p99; DNS/connect/TLS/response durations |
| Timeouts | Timeout counts and stage where they occurred |
| Rate limits | 429 count, `Retry-After` distribution |
| Retries | Retry count, retry budget consumed, retry amplification |
| Circuit breaker | State, transition count, open duration, probe outcomes |
| Cache | JWKS/introspection hit ratio, age, refresh failures |
| Tokens | Validation failures by signature, issuer, audience, `exp`, `nbf` |
| Refresh | Refresh collisions, rotation failures, reuse detections |
| Resources | Thread/connection pool usage, queue depth, rejected work |
| User experience | Login completion rate, time to login, reauthentication rate |

### 12.1. Safe Logging

You may record:

- Non-authenticating correlation ID or transaction ID.
- Endpoint name, configured issuer ID, and environment.
- HTTP status, OAuth error code, and duration.
- Retry attempt, backoff duration, and circuit breaker state.
- Cache hit/miss, `kid` or public key fingerprint per policy.
- Token validation outcomes as error categories.
- Refresh collision counts or consumed transaction counts.

Never record:

- Authorization codes.
- Raw access tokens, refresh tokens, or ID tokens.
- Client secrets or private keys.
- PKCE verifiers, session cookies, or recovery codes.
- Replayable DPoP proofs.
- Full callback URLs containing codes or state.
- Introspection requests/responses containing raw tokens.

Logs must enable event correlation without becoming a secondary credential store.

## 13. Game-Day Drills and Incident Handling

A solid drill spans preparation, fault injection, observation, recovery, and post-mortem review.

1. Choose a specific dependency and failure scenario.
2. Scope test tenant, client, traffic level, and duration.
3. Capture baseline metrics and notify observers.
4. Enable fault injection at the planned level.
5. Monitor client, mock provider, gateway, and resource server.
6. Confirm security invariants remain intact.
7. Disable fault injection and observe recovery.
8. Inspect caches, queues, connection pools, and breakers.
9. Reconcile metrics/logs and investigate any discrepancies.
10. Update runbooks and automated tests.

### 13.1. Example: Token Endpoint Rate-Limited

An app rollout causes many sessions to refresh near the same time. The provider returns 429 with `Retry-After`. Older clients immediately retry, driving volume higher and prolonging throttling.

Operations team actions:

- Stop unbounded retries.
- Enforce per-client concurrency limits.
- Honor `Retry-After` and add jitter.
- Coalesce concurrent refreshes per session.
- Keep current access tokens only until expiration and per policy.
- Never mint permissions or extend old tokens outside provider-supported mechanisms.
- Monitor 429s, retry amplification, and refresh collisions.
- Ramp load back up gradually once the provider recovers.

The test passes when the system sheds load during throttling, avoids duplicate refreshes per session, leaks no tokens, and recovers without duplicate or misattributed login sessions.

### 13.2. Example: JWKS Endpoint Unavailable

The issuer starts signing tokens with a new key while the resource server cannot reach JWKS. Tokens signed with the cached old key can still verify if policy allows cached keys. New tokens carrying an unknown `kid` must be rejected until a trusted public key is retrieved.

Testing team must confirm:

- Requests using cached keys obey cache policy.
- Requests using unknown `kid` are rejected.
- Concurrent requests do not trigger floods of JWKS fetches.
- Keys are never fetched from JWT headers.
- When JWKS recovers, the new key loads and valid tokens verify.
- If an old key is urgently revoked by the issuer, emergency invalidation takes effect.

## 14. Pre-Release Checklist

| Area | Question to Confirm |
|---|---|
| Dependency map | Are discovery, authorization, token, JWKS, introspection, revocation, and UserInfo inventoried? |
| Fault injection | Can timeouts, resets, 429s, 5xxs, and DNS/TLS failures be simulated safely? |
| Timeouts | Are DNS, connect, TLS, response, and overall deadlines configured? |
| Retries | Are retry budgets, backoff, jitter, and error classification enforced? |
| Authorization codes | Are blind code retries disabled when exchange state is uncertain? |
| Refresh rotation | Are single-flight, lost-response handling, and reuse detection present? |
| JWKS | Are caching, refresh coalescing, unknown `kid`, and emergency key distrust tested? |
| Introspection | Do active caches have bounded TTLs and fail-safe expiry handling? |
| Rate limits | Are `Retry-After` headers honored and concurrency/queues bounded? |
| Circuit breakers | Are thresholds, half-open probes, and controlled recovery configured? |
| Bulkheads | Does one endpoint outage avoid exhausting system-wide resources? |
| Fail-safe | Are signature, issuer, audience, expiration, and authorization never bypassed? |
| Logout | Are local logout and remote revocation clearly separated? |
| Observability | Do metrics cover latency, timeouts, 429s, retries, caches, and breakers? |
| Secret handling | Are logs and reports free of tokens, codes, secrets, and verifiers? |

## 15. Self-Check

**Scenario 1:** The token endpoint times out after the client sent the authorization code. Should the client retry the code three times with exponential backoff?

No. The server may have consumed the code and issued tokens while the response was lost. The client must handle the uncertain state; unless it can prove the request was never sent, it may need to start a fresh authorization transaction. Never create a session without a valid token response.

**Scenario 2:** The provider returns 429 with `Retry-After` of 10 seconds. Should the client retry immediately because the user is waiting?

No. The client must honor the server-requested delay within deadline bounds. If it cannot wait, return a temporary state or prompt the user to retry later; never hammer the endpoint.

**Scenario 3:** The JWKS endpoint is unreachable while a JWT uses a cached `kid`. Must all tokens be rejected immediately?

Not necessarily. You may verify using a trusted cached key if the cache remains valid and policy permits. However, tokens using an unknown `kid` or a distrusted key must be rejected.

**Scenario 4:** The introspection endpoint fails and an opaque token has no fresh active cache entry. Can the resource server assume the token is valid because the client signed in earlier?

No. Without sufficiently trusted token status evidence per policy, the resource server must reject. Never assume an opaque token is active.

**Scenario 5:** Two requests concurrently refresh a rotated refresh token. Both receive errors, or one succeeds while the other gets `invalid_grant`. Should the old token be retried?

Never retry blindly. Single-flight coordination is needed to prevent races; if a race occurs, determine which token is the newly issued one and handle reuse per provider policy. Re-authentication may be required.

**Scenario 6:** The revocation endpoint times out during user logout. Should the app keep the local session active until revocation succeeds?

No. The app should terminate the local session and delete credentials per design. Record that remote revocation is unconfirmed rather than claiming provider-side revocation succeeded.

**Scenario 7:** A circuit breaker opens because the introspection endpoint is failing. Can all requests be permitted to preserve availability?

No. A circuit breaker merely halts calls to a failing dependency. It does not manufacture proof of token validity. Use an in-policy active cache if present; otherwise fail closed safely.

**Scenario 8:** The provider recovers after a one-minute outage. Should the system let all clients retry simultaneously?

No. Apply jitter, concurrency limits, retry budgets, and gradual ramp-up to prevent a thundering herd.

## 16. Principles to Remember

- Test each OAuth/OIDC endpoint separately because outages at authorization, token, JWKS, introspection, and revocation have distinct impacts.
- Fault injection must have explicit scope, traffic bounds, and stop conditions.
- Separate timeouts by stage and enforce an overall deadline; timeouts do not prove the server never processed a request.
- Retries require error classification, attempt caps, backoff, jitter, and retry budgets.
- Single-use authorization codes must never be blindly retried after timeouts.
- Refresh token rotation requires single-flight coordination and uncertain-state/reuse handling.
- HTTP 429 requires honoring `Retry-After` and limiting concurrency to prevent retry storms.
- JWKS caches may be used strictly within policy; unverifiable unknown keys must be rejected.
- Introspection caches require explicit TTLs; opaque tokens without active evidence must not be accepted.
- Circuit breakers, bulkheads, and caches improve resilience without replacing token verification and authorization.
- Local logout must complete even when remote revocation fails; report remote status accurately.
- Measure latency, timeouts, 429s, retry amplification, caches, and breakers to improve resilience without weakening security.
