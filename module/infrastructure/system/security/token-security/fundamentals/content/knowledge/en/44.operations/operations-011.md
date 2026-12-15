# Rate Limiting the Token Endpoint

The Token Endpoint is a critical security and availability choke point. It can issue access tokens, rotate refresh tokens, and process client credentials. Without proper rate limiting, attackers can brute-force credentials, replay refresh tokens, exhaust signature-verification resources, or overload the Authorization Server.

This lesson belongs to the **Operations** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its goal is to design, implement, and operate rate limiting for the OAuth 2.0 Token Endpoint by grant type and client; respond properly when limits are exceeded; avoid account enumeration and locking out legitimate users; and monitor, test, and tune policies against real traffic.

## 1. Why Does the Token Endpoint Need Rate Limiting?

The Token Endpoint handles operations with high computational cost and security impact:

- Authenticating confidential clients via client secret, private key JWT, mTLS, or other client authentication methods.
- Validating authorization codes, PKCE verifiers, redirect/client bindings, and one-time code status.
- Verifying refresh tokens, performing rotation, updating token families, and checking revocation state.
- Minting access tokens, ID tokens, or other tokens per grant and policy.
- Enforcing permissions, scopes, tenants, audiences, and issuance rules.

A buggy client can send thousands of requests in a retry loop. An attacker can test stolen credentials, client secrets, or refresh tokens. A traffic surge can also strain databases, caches, HSM/KMS devices, introspection services, and key-issuance pipelines.

Rate limiting caps the cost any single request source can impose and protects shared capacity. It is a defense-in-depth layer; it does not replace client authentication, PKCE, refresh token rotation, credential-stuffing detection, policy-based account lockout, or replay protection.

## 2. Identifying the Exact Surface to Limit

Not every endpoint in an Authorization Server shares the same characteristics. Classify flows before setting thresholds:

| Endpoint / Grant | Primary Risk | Appropriate Limit Keys |
| --- | --- | --- |
| Token Endpoint — authorization code | Code retries, misbehaving clients, request bursts | Client, network source, code fingerprint, and time window |
| Token Endpoint — refresh token | Credential theft, refresh token reuse, concurrent retries | Client, subject, refresh token family fingerprint, and network source |
| Token Endpoint — client credentials | Compromised client secret/private key, runaway workloads | Client identity, workload, tenant/resource, and network source |
| Token Endpoint — device code | Polling too fast or clients ignoring `interval` | Device code/session and client; enforce device-flow polling interval |
| Token Endpoint — token exchange | Abuse of delegation/exchange rights, verification and signing load | Client, verified subject/actor, audience/resource, and grant |
| Authorization endpoint / login | Credential stuffing and account enumeration | Network source, normalized account identifier, client, and risk signals |

Rate limiting at the Token Endpoint does not replace dedicated limits for the Authorization Endpoint, login, password reset, revocation, introspection, or business APIs. Each flow has distinct costs, semantics, and risk profiles.

## 3. Designing Multi-Dimensional Rate Limits

IP-only limits are rarely sufficient. Offices, campuses, or ISPs often share NAT gateways; conversely, attackers rotate IPs through proxies. Combine multiple dimensions and pick keys matched to each grant:

| Dimension | Used to Limit | Notes |
| --- | --- | --- |
| `client_id` / authenticated client | Request rate of an OAuth client | For confidential clients, authenticate the client before applying dedicated quotas |
| `subject_ref` | User-tied behavior | Use only once subject is reliably identified; pseudonymize keys |
| `source_ip` or IP prefix | Bursts and scanning from a network source | Account for NAT, IPv6 prefixes, VPNs, proxies, and trusted ingress |
| `grant_type` | Separate budgets per grant | Prevent one grant from starving another grant's budget |
| `refresh_family_ref` | Repeated refreshes on the same token family | HMAC-protected fingerprint; never use raw refresh tokens |
| `tenant_ref` / resource | Client limits scoped by tenant or resource | Use only verified tenant/resource identifiers |
| `workload_ref` | Service-to-service limits | Bind to verified workload identity or client certificate |
| Global capacity | Protecting overall Authorization Server capacity | Can be enforced at gateway and application tiers |

A policy typically includes at least three layers:

1. **Coarse limit:** caps total requests by network source and route, blocking massive bursts before heavy processing.
2. **Identity limit:** caps requests by authenticated client, subject, or workload so one identity cannot monopolize capacity.
3. **Operation limit:** applies dedicated caps for refreshes, code exchanges, device polling, or token exchanges based on operation cost and risk.

A single request may need to clear multiple buckets. Processing proceeds only if all required buckets hold remaining quota. Deducting across multiple buckets should be atomic or have explicit compensation to prevent consuming one bucket while failing another.

## 4. Grant-Specific Policies

### 4.1. Authorization Code Grant

An authorization code is short-lived and single-use. The Token Endpoint must verify the code belongs to the matching client, redirect URI, issuer/session, and PKCE verifier where applicable. Rate limits can key on:

- Authenticated client or client ID in the request.
- Client IP/prefix from trusted ingress.
- Authorization code fingerprint to throttle repeated attempts on the same code.
- `invalid_grant` error rate per client and source.

Never return details revealing which account owns a code or which client already redeemed it. Once a code is used, duplicate requests must be rejected under one-time-use rules; rate limiting never replaces server-side code replay state.

### 4.2. Refresh Token Grant

Refresh tokens are typically long-lived and able to mint new access tokens. Limit simultaneously by client, subject/session, refresh token family, and request source. When refresh token rotation is enabled, reusing an old rotated token is a distinct security signal and must trigger reuse detection workflows.

Do not simply raise quotas to hide retry storms. Clients should serialize refreshes, avoid concurrent threads using one refresh token, persist successor tokens atomically, and never resend an old token once a new one is received.

### 4.3. Client Credentials Grant

Client credentials usually represent workloads or services. Quotas should bind to the authenticated client or workload identity and may further segment by tenant and audience/resource. If a high-volume service needs higher throughput, provision quotas per contract and capacity plan rather than giving all clients an oversized global quota.

If client authentication fails repeatedly, throttle by client identifier and network source at the appropriate layer. Prevent attackers spoofing a `client_id` from exhausting the legitimate client's quota; pre-authentication buckets must stay separate from authenticated-client buckets.

### 4.4. Device Authorization Grant

Device clients must poll according to the `interval` returned by the Authorization Server. If polling arrives too fast, apply device authorization flow `slow_down` semantics and increase the interval as specified rather than treating it solely as a generic 429 error. Still keep coarse rate limits by client and source against abuse.

### 4.5. Token Exchange

Token exchange can involve actor tokens, subject tokens, audiences, and resources. Rate limits should key on authenticated client, grant, verified actor/subject, and target resource. Never use unverified caller-asserted actor or subject strings as authoritative identity keys prior to validating their tokens.

## 5. Choosing Rate-Limiting Algorithms

### Token Bucket

A token bucket tracks available quota tokens and a refill rate. Each request consumes one unit (or weighted cost); if the bucket lacks sufficient tokens, the request is delayed or rejected.

- Pros: permits brief bursts while enforcing a steady average rate.
- Cons: requires sizing capacity and refill rate; misconfiguration can admit bursts larger than backend capacity.
- Best fit: token APIs with bursty demand and defined average throughput.

### Fixed Window Counter

Counts requests within a fixed interval, e.g., 60 seconds. Simple and memory-efficient, but susceptible to boundary bursts: a client can spend full quota at the end of one window and spend another full quota immediately at the start of the next.

### Sliding Window

Sliding logs or sliding counters evaluate requests over a rolling window. They dampen boundary bursts at the cost of extra memory or approximation. Ideal when smoother, fairer real-time enforcement is required.

### Leaky Bucket / Queue

A leaky bucket smooths output rates by queuing requests. Useful for deferrable workloads, whereas the Token Endpoint typically needs fast responses and should not hold long queues for authentication requests. Under overload, early rejection is usually safer.

| Algorithm | Burst Handling | Complexity | When Appropriate |
| --- | --- | --- | --- |
| Token bucket | Controlled | Low | APIs needing short bursts with bounded average rate |
| Fixed window | Possible boundary bursts | Low | Simple quotas where boundary variance is acceptable |
| Sliding window | Curbs boundary bursts | Medium/High | Fair rolling-window enforcement needed |
| Leaky bucket | Smoothed rate | Medium | Workloads that can queue and drain evenly |

No single algorithm fits every grant. You can combine token buckets for client quotas, sliding counters for brute-force mitigation, and global concurrency limits to protect databases and HSMs.

## 6. Distributed Implementation and Atomicity

In multi-instance deployments, in-memory process-local rate limiters fail to reflect aggregate traffic. Across 10 instances each allowing 100 requests/minute, evenly balanced clients can reach nearly 1,000 requests/minute.

A distributed limiter typically relies on Redis or a dedicated quota service:

1. Normalize identity keys and operation names.
2. Derive bucket keys from verified dimensions.
3. Read state, compute refill, and deduct quota in a single atomic operation.
4. Return `allowed`, `remaining`, and retry timing.
5. Emit metrics/events without exposing raw identity keys.

Example pseudonymized keys:

~~~text
rl:v2:token:client:<HMAC(client_id)>:refresh
rl:v2:token:source:<HMAC(ip_prefix)>:all
rl:v2:token:family:<HMAC(refresh_family_id)>:refresh
rl:v2:token:global:issue
~~~

Never put raw IPs, emails, subjects, or refresh tokens in Redis key names. Manage the HMAC key as a versioned secret for rotation and never share it with token-signing keys.

Token bucket pseudocode:

~~~text
function allow(key, capacity, refill_per_second, cost, now):
    state = atomic_read(key)
    elapsed = max(0, now - state.updated_at)
    tokens = min(capacity,
                 state.tokens + elapsed * refill_per_second)

    if tokens < cost:
        retry_after = (cost - tokens) / refill_per_second
        atomic_write(key, tokens, now)
        return DENY(retry_after)

    tokens = tokens - cost
    atomic_write(key, tokens, now)
    return ALLOW(tokens)
~~~

This illustrates the algorithm; distributed implementations must wrap reading, refill calculation, and writing inside an atomic script or transaction. Account for clocks, key TTLs, numeric precision, burst capacity, `Retry-After` rounding, and multi-bucket checks.

### Choosing Fail-Open vs. Fail-Closed

If Redis or the quota service fails, the system must apply a predefined policy:

- **Fail-closed:** reject or return temporary errors whenever quotas cannot be verified. Stronger protection against abuse, though a limiter outage can halt the Token Endpoint.
- **Bounded fail-open:** continue allowing traffic within a small local emergency budget alongside gateway coarse limits and concurrency caps. Improves availability while partially trading off abuse protection.

Do not default to unbounded fail-open on Redis failures. Equally, do not fail-closed everywhere without fallback if that makes the rate limiter a single point of failure. Choose policy by grant, client, and risk; add circuit breakers, local emergency budgets, and alerts for degraded mode.

## 7. Ordering Limiters in the Request Pipeline

~~~mermaid
flowchart TD
    A["Receive HTTPS request at ingress"] --> B["Coarse limit by route and source"]
    B -->|Exceeded| R["429 Too Many Requests"]
    B -->|Allowed| C["Validate request structure and grant_type"]
    C --> D["Authenticate OAuth client if required by grant"]
    D --> E["Identity limit by verified client/workload"]
    E -->|Exceeded| R
    E --> F["Validate code/refresh token/grant and permissions"]
    F --> G["Operation limit by subject/family/resource"]
    G -->|Exceeded| R
    G --> H["Issue or rotate token"]
    H --> I["Emit audit/security events and metrics"]
    I --> J["Return token response"]
~~~

This ordering is a reference model; not every grant includes every step. Coarse limits should run early to shield parsers and cryptographic verification. Identity limits must rely on verified identities—never trust unverified caller-supplied `client_id`, subject, or tenant fields. Distinct limiters can run before and after authentication using separate keys.

If token issuance fails after consuming quota, decide explicitly whether quota is refunded. For brute-force protection, failed requests should still consume quota. For quotas tracking successful token issuance, maintain a separate bucket for successful issuances. Never mix both objectives into a single counter.

## 8. Responding When Rate Limits Are Exceeded

HTTP `429 Too Many Requests` is the proper status code when a client sends too many requests in a given timeframe. Include `Retry-After` to guide retry timing. RFC 9331 defines HTTP RateLimit fields such as `RateLimit-Limit`, `RateLimit-Remaining`, and `RateLimit-Reset`; expose them only when policy permits and ensure values accurately reflect the relevant bucket.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Cache-Control: no-store
Content-Type: application/json

{
  "error": "rate_limited",
  "error_description": "Too many token requests. Retry later."
}
~~~

`rate_limited` above is a system-defined extension error code; OAuth 2.0 does not standardize it across all Token Endpoints. Document it clearly in your API contract. Never mask quota errors as `invalid_grant` or `invalid_client`, as clients will handle them incorrectly and operators lose diagnostic visibility.

Key guidelines:

- Do not expose remaining retry counts for unauthenticated accounts if that lets attackers infer account existence.
- Never leak internal quotas, other clients, or other subjects.
- Set `Cache-Control: no-store` on token responses and error responses that may contain sensitive state.
- Base `Retry-After` on realistic quota recovery times within reasonable bounds.
- If the limiter is degraded, return an appropriate temporary error and fire internal alerts rather than pretending requests were rate-limited during a dependency failure.

### How Should Clients Retry?

Clients must honor `Retry-After`, apply exponential backoff with jitter, and cap total retries. Never hammer immediately upon receiving 429. Never retry indefinitely on `invalid_client`, `invalid_grant`, `invalid_scope`, or malformed requests.

With refresh token rotation, clients must ensure only one refresh flow runs per session/token family. If two concurrent requests send the same refresh token, the second may trigger reuse detection. Use local single-flight locking and persist new tokens atomically before issuing follow-up requests.

## 9. Avoiding Account Enumeration and False Lockouts

Rate limiting defends against abuse, yet attackers can weaponize it into denial of service by exhausting a victim's quota. Policies keyed solely on username/email enable attackers to lock out arbitrary accounts.

Reduce risk by:

- Combining IP/prefix, client, device/risk signals, and verified identity instead of locking strictly on an account identifier.
- Normalizing identifiers before keying to avoid case or Unicode-normalization bypasses.
- Isolating unauthenticated identifiers in separate buckets without revealing account lock or quota status.
- Triggering step-up authentication or challenges on rising risk instead of immediate hard lockouts on weak signals.
- Enforcing aggregate IP/client caps against distributed attacks while handling NAT/VPNs carefully.
- Separating login, token issuance, and refresh quotas so one operation does not block every user flow.
- Providing recovery workflows and audit trails when automated policies misfire.

Never return distinct error messages for "account does not exist" versus "account rate-limited" in flows exposed to identity probing. For authenticated clients, distinct quota contracts can be returned while still shielding other users' data.

## 10. Sample Policy Configuration

The snippet below illustrates configuration structure; tune thresholds to traffic, client classes, and service requirements:

~~~yaml
tokenEndpoint:
  enabled: true
  global:
    capacity: 1200
    refillPerSecond: 20
  coarseBySource:
    capacity: 60
    refillPerSecond: 1
    key: trusted-ip-prefix
  perClient:
    capacity: 300
    refillPerSecond: 5
  grants:
    authorization_code:
      capacity: 30
      refillPerSecond: 0.5
    refresh_token:
      capacity: 20
      refillPerSecond: 0.2
      keyBy: client-subject-family
    client_credentials:
      capacity: 600
      refillPerSecond: 10
      keyBy: authenticated-client
    device_code:
      enforcePollInterval: true
  response:
    status: 429
    includeRetryAfter: true
    cacheControl: no-store
  degradedMode:
    strategy: bounded-fail-open
    emergencyCapacity: 10
~~~

Numbers here are illustrative placeholders, not production baselines. Run load testing, capacity planning, HSM/KMS/database consumption analysis, and client classification before rollout. Manage policies as versioned configuration with change audits and rollback support.

## 11. Observability for Rate Limiting

Operators must see who the limiter is blocking, on which route, by which bucket, and whether legitimate users are affected. Track:

| Metric | Meaning |
| --- | --- |
| `token_endpoint_requests_total` | Total requests by grant and outcome |
| `token_endpoint_rate_limited_total` | Requests rejected due to quota |
| `token_rate_limit_decision_seconds` | Latency of quota evaluation |
| `token_rate_limiter_errors_total` | Redis/quota service or script errors |
| `token_endpoint_issuance_total` | Successfully issued tokens |
| `refresh_token_reuse_total` | Post-rotation reuse detections |
| `token_endpoint_client_auth_failures_total` | Client authentication failures |
| `token_endpoint_degraded_mode` | Limiter fail-open/fail-closed state |

Keep label cardinality low: normalized `grant_type`, `result`, `reason`, `service`, `client_class`, or `region`. Never place raw client secrets, access tokens, refresh tokens, emails, subject IDs, IPs, or refresh family IDs into metric labels. Use controlled security events to investigate individual cases.

Dashboards should display:

- Request rates and 429 percentages by grant/client class.
- Successful token issuance rates and client authentication errors.
- Refresh token reuse counts and revoked token families.
- Limiter latency, dependency errors, Redis saturation, and degraded mode status.
- Impact on legitimate clients, retry storms, and throttled sources.

Suggested alerts:

- 429 rate rising sharply above baseline or concentrated on one grant.
- Redis/quota service timeouts or latency breaching SLO.
- A single client exhibiting unusual request bursts or surging client authentication failures.
- Rising refresh token reuse, especially paired with new clients/sources.
- Limiter entering degraded mode or global bucket nearing depletion.

Do not alert solely on raw 429 totals; legitimate traffic spikes or buggy client retries also trigger spikes. Group alerts by grant, client class, and reason.

## 12. Testing and Operational Drills

Before enabling production policies, test both quota logic and distributed system effects:

| Scenario | Expected Result |
| --- | --- |
| Requests under quota | Token Endpoint processes normally |
| Request exceeds quota in one bucket | Returns 429 and appropriate `Retry-After` |
| Client waits sufficiently and retries | Request succeeds once bucket refills |
| Two instances receive concurrent requests | Total quota enforced consistently, not multiplied by instance count |
| Two buckets apply simultaneously | Quota deduction is atomic or compensated cleanly |
| Shared IP across many legitimate users | One user exceeding quota does not lock out everyone else |
| Attacker rotates IP while keeping same authenticated client | Per-client quota still throttles them |
| Client spoofs another client's `client_id` | Cannot exhaust the legitimate authenticated client's bucket |
| Redis timeout or failover | Follows degraded-mode policy and fires alert |
| Node clock skew | Does not cause erratic quota resets |
| Refresh token sent concurrently | Client single-flights; server detects/rejects reuse per rotation policy |
| Device client polls faster than interval | Returns `slow_down` per device flow |
| Logs receive Authorization header | Tokens and secrets are redacted |
| 429 response passes through proxy/CDN | Not cached or stripped of `Retry-After` |

### Load and Capacity Testing

Ramp traffic per grant and client class while measuring:

- Requests/second and concurrency at the Token Endpoint.
- CPU, memory, thread pools, connection pools, and garbage collection.
- p50/p95/p99 latency for authentication, databases, HSM/KMS, and limiter.
- Redis command latency, key cardinality, hot keys, and replication/failover behavior.
- 429 rates, auth failures, issuance success, and retry amplification.

Test both short bursts and sustained load. The goal is proving quotas protect capacity while meeting SLOs for legitimate traffic. Watch for hot keys when a massive client shares a single bucket; sharding or per-workload/tenant quotas may be needed while preserving a global ceiling.

## 13. Runbook When Token Endpoint 429s Spike or Overload Occurs

1. **Scope the incident:** inspect 429s by grant, client class, route, and region; distinguish abuse, client retry storms, and overly tight policies.
2. **Inspect the limiter:** check Redis or quota service latency/errors, replication state, hot keys, and degraded mode.
3. **Protect the platform:** maintain the global ceiling; if necessary, adjust quotas for verified clients via change control within remaining headroom.
4. **Dampen retry storms:** notify client owners through approved operational channels; check `Retry-After`, exponential backoff, and refresh single-flight.
5. **Handle compromise signals:** if credential stuffing or refresh reuse is present, trigger the matching security playbook, revoke token families per policy, and preserve evidence.
6. **Verify recovery:** monitor 429 rates, issuance success, and latency after adjustments; roll back policy changes if unintended impacts appear.
7. **Review:** update baselines, per-client-class quotas, alerts, and capacity plans.

Never raise global quotas immediately when 429s spike. If abuse is the cause, raising quotas worsens the incident; if a client bug is responsible, fix retry behavior and tune that client's dedicated quota.

## 14. Pre-Production Policy Checklist

- [ ] Endpoints and grants classified with risk-aligned separate quotas.
- [ ] Coarse limits run ahead of expensive operations; identity limits run post-authentication.
- [ ] Unverified `client_id`, subject, or tenant fields are never trusted for authoritative buckets.
- [ ] Dimensions combine client, subject/family, network source, and global capacity rather than relying on IP alone.
- [ ] Distributed limiter performs atomic operations with proper TTLs.
- [ ] Explicit fail-open/fail-closed policy and bounded emergency budget are defined.
- [ ] Refresh token rotation/reuse detection remain intact; rate limits never replace them.
- [ ] Device flow enforces polling intervals and `slow_down`.
- [ ] HTTP 429 and `Retry-After` are handled consistently; responses are uncacheable.
- [ ] Account state, other users' quotas, and sensitive client metadata are never leaked.
- [ ] Clients implement backoff/jitter and single-flight refresh locking.
- [ ] Metrics, dashboards, and alerts use low-cardinality labels without tokens/PII.
- [ ] Tests cover concurrency, multi-instance consistency, Redis failures, NAT, spoofed client IDs, and retry storms.
- [ ] Runbooks, owners, policy change audits, and rollback procedures are documented.

## 15. Combined Scenario

A mobile client ships with a bug sending the same refresh request concurrently multiple times. The Authorization Server begins returning 429 on the per-client and token-family refresh buckets. Simultaneously, an unfamiliar IP source tries many different refresh tokens against the same client ID.

Operations teams must separate the two streams: bursts within a legitimate session stem from a client-side race condition, whereas repeated refresh attempts from an unfamiliar source point to abuse. Using client authentication, protected subject/family fingerprints, source network, grant outcomes, and rotation history, the system isolates each dimension independently. The client must be patched to single-flight refreshes and persist new tokens atomically; the unfamiliar source is throttled by coarse limits, and refresh token reuse triggers security policy actions.

**Key takeaway:** Well-designed rate limiting protects the Token Endpoint while preserving legitimate token issuance. Policies must rely on verified identities, multiple dimensions, atomic distributed enforcement, clear retry contracts, and telemetry rich enough to separate client bugs from active attacks.

## 16. Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): Token Endpoint, token requests, and error responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth 2.0 security guidance, including refresh token protection.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): definition of HTTP 429 Too Many Requests.
- [RFC 9331 — The RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9331.html): HTTP header fields advertising quota and rate-limit state.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628.html): polling interval and `slow_down` response in device flows.
