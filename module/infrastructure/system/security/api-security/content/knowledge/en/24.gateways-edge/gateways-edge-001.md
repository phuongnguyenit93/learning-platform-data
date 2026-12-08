# API gateway authentication and rate limiting

## 1. Where does the gateway stand in API security?

An API gateway is the entry point that receives and orchestrates requests from clients to backend services. At the edge, the gateway can terminate TLS, route traffic, authenticate credentials, apply rate limits, enforce request size limits, and record telemetry. A properly configured gateway helps enforce common policies consistently before requests travel deep into the system.

However, a gateway does not inherently understand the full business context. The gateway can verify which user or client the caller is, but the service usually knows whether the user owns an invoice, which shipment a partner is allowed to update, or whether a transaction is in a state that permits a refund. Therefore, it is necessary to distinguish:

- **Authentication at the edge:** verifying credentials and establishing the caller's identity.
- **Authorization at the gateway:** restricting routes or coarse-grained capabilities by scope/role if policy fits.
- **Authorization in the service:** checking functional, object, attribute, tenant permissions, and business conditions against actual data.
- **Rate limiting at the edge and in the service:** controlling request velocity and execution cost across multiple layers.

Do not treat the fact that a request passed through the gateway as proof that it has been authenticated or authorized. All backend access paths must be restricted so that edge policies cannot be bypassed, and services still need to verify identity/delegation according to the system's trust model.

## 2. Core security responsibilities of a gateway

| Responsibility | What the gateway typically handles | What the service still needs to do |
|---|---|---|
| TLS and connections | Terminate HTTPS, enforce TLS policy, optionally use mTLS to upstream. | Protect internal connections and verify proxy/workload identity according to the architecture. |
| Authentication | Verify JWTs, introspect opaque tokens, validate API keys or client certificates. | Verify token/delegation if the service does not solely trust the gateway; enforce business-level policies. |
| Route policy | Block routes or feature groups by scope/client. | Check permissions on objects, fields, tenants, and business state. |
| Rate limit/quota | Limit by IP, credential, principal, route, or tenant. | Limit expensive operations, concurrency, resources, and side effects inside the service. |
| Request limits | Limit body size, headers, timeouts, connections, and methods. | Validate schemas, file contents, query complexity, and business limits. |
| Observability | Log request ID, verified principal, route, status, latency, and quota decisions. | Log business audits, object IDs, and relevant authorization decisions. |

A gateway should enforce policies per route and method, not solely by hostname. For example, `GET /api/orders/**` and `POST /api/orders/**` may have different scope requirements, quotas, and business impacts.

## 3. Authentication at the gateway

Authentication determines who or which workload a credential represents. The gateway needs to know the accepted credential types, trusted issuers/CAs, audience, expiration, revocation handling, and how to propagate the verified identity to the backend.

### JWT access tokens

For JWTs, the gateway must verify both the signature and claims according to policy. Simply decoding the payload is not token validation.

Typical checks required:

1. Accept only signing algorithms on a configured allowlist; do not trust the `alg` chosen by the token itself to decide how to verify it.
2. Select the signing key from the configured JWKS/issuer and handle `kid` properly; do not fetch keys from arbitrary URLs embedded in the token.
3. Verify the signature using the appropriate key.
4. Verify `iss` matches a trusted issuer and `aud` includes the current API/gateway resource.
5. Check `exp`, `nbf`, and issuance time within a controlled clock skew.
6. Verify token type/use case, scopes/permissions, and required claims; do not use an ID token in place of an access token to call APIs.
7. Maintain policies for key rotation, issuer outages, revoked tokens, and JWKS caching.

Do not assume claims like `role`, `scope`, or `tenant_id` carry the same meaning across all issuers. Only trust claims issued by an authoritative issuer under a clear contract. A token with a valid signature may still contain stale permissions until it expires; for sensitive actions, the service may need to check current permission state or an appropriate revocation mechanism.

### Opaque tokens and introspection

Opaque tokens do not contain locally verifiable claims. The gateway calls an authorization server/introspection endpoint to check whether the token is active and retrieve associated attributes. This supports centralized revocation but introduces latency and availability dependencies.

- Only call configured introspection endpoints over TLS using dedicated client credentials.
- Cache results briefly as appropriate to risk; caching too long delays revocation enforcement.
- Never cache `active=true` results past the token's expiration.
- Clearly define behavior when the authorization server is unavailable: fail closed for sensitive routes; any exception must undergo risk assessment.
- Bound timeouts, concurrency, and retries to the introspection endpoint to avoid creating overload cascades.

### API keys

API keys typically identify an application/client or integration, not necessarily an end user. The gateway can validate the key ID, status, scopes, quota, and expiration date.

- Issue separate keys per client/partner and environment; do not share one key across all consumers.
- Store a hash of the key if the system only needs to compare submitted keys; display the full secret only at creation time.
- Include a non-sensitive prefix/key ID for lookup and to support rotation/revocation.
- Bind keys to scopes, tenant/partner, quota, and status; do not treat knowing a key as access to every object.
- Avoid accepting keys in query strings whenever headers can be used, because URLs commonly appear in access logs, proxy logs, and browser history.

### mTLS client certificates

mTLS verifies client certificates at the TLS layer and proves the caller possesses the corresponding private key. The gateway validates the certificate chain, trust anchor, validity period, EKU, SAN, and issuer policy. A certificate may represent a partner or workload.

After the handshake, the gateway must map the certificate to a clear principal. Do not use an arbitrary CN as an administrative role. If the gateway terminates mTLS and forwards requests to the backend, the backend typically only sees the gateway at the TLS layer; the original caller identity must be passed through a protected mechanism and trusted only from an authenticated gateway.

### Combining multiple mechanisms

A route may require mTLS for a partner connection and an OAuth access token to identify the client/scope. The two mechanisms should serve distinct purposes: the certificate authenticates the workload/connection channel, while the token represents API authorization. Do not stack credentials superficially if the system does not verify the relationship between them.

## 4. Propagating verified identity to the backend

Once the gateway authenticates the caller, the backend needs the identity or delegation context to enforce authorization. Two common approaches exist:

- **Token forwarding:** the gateway forwards the verified access token; the backend independently verifies the issuer, audience, signature, expiry, and scopes. The token must carry an audience appropriate for the backend, not only the gateway.
- **Trusted identity assertion:** the gateway creates a signed internal header/token or one protected over mTLS, containing the principal and necessary attributes. The backend trusts assertions only from explicitly configured gateways.

If using headers such as `X-Authenticated-User`, `X-Client-ID`, `X-Partner-ID`, or `X-Tenant-ID`:

- The gateway must strip any client-sent headers with the same names before generating new values.
- The backend must accept these headers only from trusted gateways/proxies; block direct backend access via network policy and proxy authentication.
- The gateway-to-service channel must be protected, ideally with mTLS or an equivalent workload identity mechanism.
- Headers must follow a clear schema; do not use arbitrary values as roles or permissions.
- If requests traverse multiple proxies, explicitly define which hop is allowed to add/modify headers.

Do not trust `X-Forwarded-For` or identity headers set by the client. Extract the client IP only from an explicitly configured trusted proxy chain; otherwise, attackers can spoof IPs to evade rate limits or corrupt audit logs.

## 5. Authentication does not replace authorization

Even after the gateway verifies a token, a request may still be unauthorized. For instance, a token may carry `orders:read` scope, yet the user can only read their own orders; a partner may carry `shipment:update`, yet can only update assigned shipments; a service may hold a valid identity, yet lack permission to issue refunds.

The gateway can enforce coarse-grained route/scope checks:

```text
GET  /api/orders/**       requires orders:read
POST /api/orders          requires orders:create
POST /api/refunds/**      requires refunds:create
DELETE /api/admin/users/** requires users:disable
```

The service must continue checking:

- Does the caller have functional permission for the specific action?
- Does the object belong to an authorized user, partner, or tenant?
- Which fields may be read/written? Is the client sending server-owned fields such as `role`, `ownerId`, `balance`, or `status`?
- Do business state, limits, approvals, and separation of duties permit the action?

Deny by default when policy is missing or the principal cannot be determined. Do not use `permitAll` on sensitive routes simply because the gateway has a global authentication filter; verify that the filter actually executes for the route and method under consideration.

## 6. How do rate limits and quotas differ?

**Rate limits** restrict request velocity over a time interval or burst level. They protect availability and reduce the ability of a single caller to monopolize resources.

**Quotas** limit total consumption over a cycle or business budget, such as 100,000 requests/day, 10,000 emails/month, or 50 GB of data. A caller can stay under per-second rate limits and still exceed a monthly quota.

**Concurrency limits** cap the number of operations running simultaneously. This is critical for long-running endpoints, expensive queries, exports, uploads, or external service calls.

These three mechanisms often work together. For example, an export API might allow 2 concurrent jobs per tenant, at most 10 jobs per hour, and a quota of 100 GB of data per month.

## 7. Common rate limiting algorithms

| Algorithm | How it works | Pros | Limitations |
|---|---|---|---|
| Fixed window counter | Counts requests in fixed intervals, e.g., per minute. | Easy to implement, minimal state. | Can allow double bursts across window boundaries. |
| Sliding window log | Stores timestamps of individual requests in a sliding interval. | Accurate across the window. | High memory and operation cost at large traffic volumes. |
| Sliding window counter | Combines previous and current window counters using weighted averages. | Balances cost and accuracy. | An approximation, not strictly exact. |
| Token bucket | Tokens refill steadily up to a maximum; requests consume tokens. | Allows bounded bursts and steady average rates. | Requires state synchronization across multiple gateway instances. |
| Leaky bucket | Requests are processed/drained at a steady rate with a bounded queue. | Smooths out bursts. | Can increase latency; requires queue limits to prevent buildup. |

### Token bucket

Suppose a bucket has a capacity of (B) tokens and a refill rate of (r) tokens/second. On each request, the gateway consumes (c) tokens (typically (c=1), though expensive requests can carry a higher cost). If insufficient tokens remain, the request is delayed or rejected.

```text
tokens = min(B, tokens + elapsed_seconds * r)

if tokens >= request_cost:
    tokens = tokens - request_cost
    allow request
else:
    reject with 429
```

For example, a bucket holding at most 20 tokens and refilling at 5 tokens/second lets a caller send a burst of up to 20 requests when full, then sustain an average of around 5 requests/second. This is a simplified example; real-world configurations must account for cost, burst, and concurrency.

## 8. Choosing the right rate-limit key

Rate limiting is only meaningful when the key reflects the entity being protected. Do not use a single key for all routes and all callers.

| Key | When appropriate | Considerations |
|---|---|---|
| IP/client network | Pre-authentication flood defense or anonymous endpoints. | NAT/proxies cause multiple users to share an IP; IP spoofing/forged headers can bypass policy. |
| API key/client ID | Public developer APIs or partner integrations. | Keys can be shared or stolen; requires revocation and per-key quotas. |
| User/principal ID | Authenticated user-facing APIs. | One user may hold multiple tokens; derive the key from the verified principal. |
| Tenant/partner ID | Resource limits per organization. | Tenant must be derived from identity/policy, never trusted from a caller-chosen header. |
| Route + method | Endpoints with differing cost or risk. | Avoids a shared quota where cheap endpoints are impacted by expensive ones. |
| Credential + route | Per-client limits across specific capability groups. | Requires managing cardinality and state TTL. |
| Global/service budget | Protecting downstream or overall system capacity. | Needs fair allocation so one tenant cannot exhaust the entire budget. |

In practice, multiple layers are combined: IP limits before auth, then principal/client/tenant limits, then per-route limits, and finally global concurrency/budgets. Use verified identities for user/tenant quotas. When a request has no identity, apply pre-auth limits using IP/network signals and other edge signals.

Do not allow clients to submit `X-RateLimit-Key`, `X-Tenant-ID`, or `X-Client-ID` as the key. If the gateway uses forwarded IPs, trust only explicitly declared proxy chains and strip headers supplied by Internet clients.

## 9. Layering limits to protect both gateway and backend

Rate limiting only after authentication may fail to protect the authentication step itself if attackers flood garbage tokens or overload introspection/JWKS. Conversely, rate limiting solely by IP is insufficient to control API abuse by an authenticated user.

A layered design can include:

1. **Edge/pre-auth:** connection limits, request size, header size, handshake rate, and IP/network rate limits for public endpoints.
2. **Authentication service:** dedicated timeouts, concurrency, and rate limits for JWKS, introspection, or credential lookup; safe key caching.
3. **Authenticated caller:** limits by verified client/user/partner/tenant.
4. **Route/method:** distinct limits for login, search, export, upload, reporting, and payment.
5. **Backend operation:** concurrency, query cost, downstream budgets, and business quotas.
6. **Global protection:** circuit breakers, queue limits, connection pools, and service-wide resource caps.

For example, `/login` needs credential-stuffing protection by IP and account; `/search` needs query complexity/page size limits; `/export` needs per-tenant concurrency and quotas; `/payments` needs idempotency and business controls so retries do not create duplicate transactions.

## 10. Rate limiting across multiple gateway instances

If each gateway instance maintains counters solely in local memory, total allowed traffic scales with the number of instances. With 5 instances, a limit of 100 requests/minute per instance could allow nearly 500 requests/minute for the same caller.

Options:

- **Local limiter:** very fast with no shared state store dependency; suitable for per-instance protection or pre-auth defense, but total limits are inaccurate when scaling horizontally.
- **Distributed store:** Redis or a datastore using atomic/Lua/script operations to update shared counters/buckets; requires handling latency, failover, eviction, and hot keys.
- **Gateway control plane:** the gateway platform provides distributed rate limiting; requires understanding consistency, replication delay, and behavior when nodes disconnect.
- **Hierarchical limits:** combines local burst protection with distributed global/tenant quotas.

Explicitly define the required consistency. DoS mitigation can tolerate minor drift; billing quotas or transaction limits require higher accuracy and auditability. Avoid non-atomic read-then-write patterns, since concurrent requests can bypass the limit simultaneously.

### When the rate-limit store is unavailable

There is no single fail-open/fail-closed choice that fits every route:

- Public read routes may fall back to local emergency limits to preserve availability.
- Resource-intensive routes or those with financial side effects typically require failing closed or enforcing very strict fallback limits.
- Login/introspection endpoints need explicit policies so datastore outages neither enable brute force nor take down authentication entirely.

Decisions must be documented in risk-based policies with metrics and alerts. Never let Redis errors silently disable all rate limits.

## 11. Responses when limits are exceeded

When a caller exceeds a rate limit, the gateway typically returns `429 Too Many Requests`. It may include `Retry-After` to indicate when to retry. `RateLimit-*` or `X-RateLimit-*` headers depend on platform contracts; choose a consistent standard and avoid leaking sensitive internal details.

Example response:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "detail": "Request limit exceeded. Retry after the indicated interval."
}
```

Clients should honor `Retry-After`, apply exponential backoff with jitter, cap retry attempts, and reuse the same idempotency key for the same logical operation if supported by the endpoint. Do not retry immediately in a tight loop upon receiving `429`; that worsens system overload.

Distinguish error codes:

- `401 Unauthorized`: missing or invalid credentials; client must re-authenticate per contract.
- `403 Forbidden`: identity is verified, but lacks permission.
- `429 Too Many Requests`: applicable rate limit/quota exceeded.
- `503 Service Unavailable`: gateway/backend unavailable; may include `Retry-After` per policy.

Do not substitute `403` for `429` across the board, as clients and observability systems will struggle to distinguish permission errors from limit errors. Returning `404` instead of `403` may be used in resource-hiding policies, but that is a separate authorization decision.

## 12. Example gateway policy configuration

The YAML example below illustrates a vendor-neutral conceptual policy, not a specific vendor's configuration schema:

```yaml
routes:
  - id: public-search
    match:
      method: GET
      path: /api/search
    authentication:
      mode: oauth-jwt
      issuer: https://identity.example.com/
      audience: catalog-api
      required_scopes: [catalog:read]
    rate_limits:
      - key: client_id
        requests: 60
        window: 60s
      - key: global
        requests: 2000
        window: 1s

  - id: partner-shipment-update
    match:
      method: PATCH
      path: /partner/shipments/{id}
    authentication:
      mode: mtls-and-oauth
      audience: logistics-api
      required_scopes: [shipment:status:update]
    rate_limits:
      - key: verified_partner_id
        requests: 300
        window: 60s
      - key: route_concurrency
        maximum: 40

  - id: internal-report-export
    match:
      method: POST
      path: /internal/reports/export
    authentication:
      mode: workload-jwt
      audience: reporting-api
      required_scopes: [report:export]
    rate_limits:
      - key: verified_service_identity
        requests: 5
        window: 60s
      - key: tenant_concurrency
        maximum: 2
```

Production configurations must additionally cover missing/invalid tokens, JWKS refresh, introspection, client identity mapping, route priority, bursts, costs, distributed stores, and failure modes. `verified_partner_id`/`verified_service_identity` must be derived from verified credentials, not free-form headers. The gateway still cannot determine whether a partner is allowed to update a specific shipment ID without relational data; the service must enforce object-level authorization.

### Spring Cloud Gateway and Redis RateLimiter example

With Spring Cloud Gateway, `RequestRateLimiter` can be combined with Redis to share state across instances. Illustrative configuration:

```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: catalog-search
          uri: http://catalog-service:8080
          predicates:
            - Path=/api/search
            - Method=GET
          filters:
            - name: RequestRateLimiter
              args:
                key-resolver: "#{@principalKeyResolver}"
                redis-rate-limiter.replenishRate: 10
                redis-rate-limiter.burstCapacity: 20
                redis-rate-limiter.requestedTokens: 1
```

`principalKeyResolver` should return a key based on the authenticated principal, such as the client/user ID in the security context. For anonymous or pre-authentication requests, use a separate limiter keyed on verified IP/network signals. Configure Redis connections, authentication, TLS, timeouts, and failure behavior per environment; never expose Redis to the Internet.

This example reflects a Spring Cloud Gateway version supporting Redis RateLimiter; property names and configuration syntax can vary across versions. Check the project's version documentation and ensure the authentication filter runs before resolvers relying on the principal. If the key resolver returns `null` or a shared constant across callers, the policy may not behave as intended.

## 13. Common gateway misconfigurations

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Decoding JWTs without verifying signatures | Attackers forge role/scope claims. | Verify signature, issuer, audience, expiry, and token type. |
| Authenticating only at the gateway while leaving backends public | Attackers bypass the gateway and call services directly. | Private networking, mTLS/workload identity, and backend ingress controls. |
| Trusting client-supplied identity headers | Impersonation of users, partners, or tenants. | Strip inbound headers and generate assertions only after verification. |
| Rate limiting solely by IP | NAT impacts other users; attackers distribute IPs or spoof forwarded headers. | Combine principal/client/tenant limits with trusted proxy chains. |
| Pre-auth rate limit only | Fails to distinguish valid vs. invalid clients; credential abuse remains hard to control. | Combine pre-auth limits with authenticated identity limits. |
| Local counters across multiple instances | Total allowed volume multiplies with node count. | Use a distributed store or deliberately sized hierarchical limits. |
| Single limit across all routes | Cheap and expensive endpoints share the same quota; sensitive routes lack adequate protection. | Define policies per route, method, and cost. |
| Gateway returns 429 after backend already started work | Limit is applied too late or side effects occur before the decision. | Place limit filters before upstream calls; services also enforce business/concurrency limits. |
| Unmonitored fail-open on Redis errors | Rate limits are silently disabled. | Per-route failure modes, strict fallbacks, and alerts. |
| Treating scopes as object authorization | Users with broad scopes can access other users' objects. | Services verify ownership, tenant, and property permissions. |
| Infinite JWKS/introspection caching | Key or token revocations do not take effect promptly. | Bounded TTLs, refresh logic, and clear stale-cache handling. |
| Retrying all auth/introspection errors | Causes request storms against the identity provider. | Timeouts, backoff, bounded retries, and circuit breakers. |

## 14. Testing authentication and rate limiting

Testing must cover both allow and deny cases, as well as behavior across multiple gateway instances or dependency failures.

| Test category | Action | Expected result |
|---|---|---|
| JWT signature | Send tokens with invalid signatures, disallowed algorithms, or invalid `kid`. | Rejected; request never reaches backend. |
| Issuer/audience | Token has valid signature but wrong issuer or audience. | Rejected. |
| Expiry/type/scope | Expired token, wrong token type, or missing scope. | Appropriate auth error returned; no side effects. |
| Key rotation | Provider rotates JWKS keys and issues tokens with the new key. | Gateway refresh/cache works; old keys are handled per policy. |
| Opaque token revocation | Revoke token and call again after expected cache window. | Token is rejected within the revocation SLA. |
| API key | Use wrong, expired, revoked, or wrong-environment keys. | Rejected with an appropriate audit event. |
| mTLS | Untrusted, expired, wrong SAN/EKU, or revoked certificates. | Handshake/request rejected per policy. |
| Header spoofing | Send forged `X-Authenticated-User`, `X-Forwarded-For`, `X-Tenant-ID`. | Gateway strips/overwrites them; backend receives identity only from trusted sources. |
| Backend bypass | Attempt to call services directly outside the gateway. | Network/workload policy blocks it or service independently authenticates caller. |
| Rate boundary | Send below, at, and above limits; test bursts around window boundaries. | Behavior matches documented algorithm, burst, and quota. |
| Identity fairness | Multiple users behind one NAT; one user with multiple tokens; multiple tenants. | Limits key on design target; callers are not conflated or allowed past quota. |
| Distributed limits | Route traffic across multiple gateway instances. | Total allowed traffic stays within accepted error margin. |
| Dependency outage | Make Redis/introspection/JWKS endpoints unavailable during tests. | Failure mode matches policy; timeouts/alerts trigger; no unintended fail-open. |
| Retry behavior | Client receives 429/503 and retries. | Honors `Retry-After`, backoff/jitter, and idempotency. |

Verify whether requests actually reach the backend, how many jobs are created, queries executed, downstream calls made, and side effects produced. A `401` or `429` response alone does not prove the backend skipped processing if gateway filters ran out of order.

## 15. Monitoring and operations

The gateway is a vital telemetry source, but logs must avoid storing credentials. You can log verified principal/client ID, route, method, auth decision, policy version, protected rate-limit key, quota decision, status, latency, request ID, and upstream. Do not log access tokens, API keys, cookies, private keys, or full Authorization headers.

Track metrics:

- Authentication successes/failures by route, issuer, client, and credential type.
- JWT validation failures by signature, issuer, audience, expiry, or key lookup.
- Introspection latency/errors, JWKS refresh failures, and cache age.
- Requests allowed/rejected/throttled by route, principal/client/tenant, and status.
- Rate-limit store latency, Redis errors, counter cardinality, hot keys, and evictions.
- Upstream request rate, concurrency, timeouts, 5xx errors, and connection pool saturation.
- Ratio of requests rejected at the gateway that still appear at the backend (when correlated via request ID).
- Revoked credentials still being attempted, new routes lacking policies, and direct backend ingress bypassing the gateway.

Set alerts for auth failure spikes, clients repeatedly exceeding quotas, rate-limit datastore errors, JWKS/introspection unavailability, direct backend access, and out-of-band policy changes. Maintain runbooks to revoke credentials, disable routes, lower quotas, enable emergency limits, or shift traffic based on impact.

Gateway policy changes require code-like review: version control, peer review, staging tests, canary rollouts, before/after metric comparisons, and controlled rollbacks. An overly broad rule or incorrect route/filter ordering can affect the entire API.

## 16. Gateway authentication and rate limit deployment checklist

- [ ] Does every route/method define a clear audience, authentication mode, and policy?
- [ ] Are JWTs verified for signature, issuer, audience, expiry, token type, and scopes?
- [ ] Do JWKS/introspection endpoints have timeouts, cache TTLs, rotation handling, and failure policies?
- [ ] Are API keys/certificates bound to specific clients/partners/workloads and revocable?
- [ ] Does the gateway strip client-supplied identity headers and create assertions only after verification?
- [ ] Is direct backend access blocked outside the intended trust boundary?
- [ ] Do services still enforce function, object, property, tenant, and business state checks?
- [ ] Are pre-auth limits and authenticated limits configured by IP/principal/client/tenant?
- [ ] Do expensive routes have dedicated quotas, concurrency, and cost limits?
- [ ] Are algorithms, bursts, windows, distributed consistency, and failure modes defined?
- [ ] Is there a clear contract for 429/`Retry-After` and client backoff/idempotency?
- [ ] Are there tests for JWTs, API keys, mTLS, header spoofing, backend bypass, and multi-instance gateways?
- [ ] Do logs/metrics avoid leaking credentials while remaining sufficient to investigate auth/rate-limit decisions?
- [ ] Are gateway policies versioned, peer-reviewed, canary-rolled out, and backed by a rollback plan?

An API gateway is a critical edge control layer: it verifies callers, applies route policies, throttles requests, and shields backends from anomalous traffic. Its effectiveness depends on how credentials are verified, how identities cross trust boundaries, how rate-limit keys are selected, and how state is synchronized across instances. Services must still enforce object/tenant authorization and business limits; the gateway cannot replace decisions that require understanding internal application data and state.
