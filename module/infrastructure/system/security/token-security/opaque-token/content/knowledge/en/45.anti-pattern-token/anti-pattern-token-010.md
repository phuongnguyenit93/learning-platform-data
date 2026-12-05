# Using Opaque Tokens Without Justification

> **Chapter:** Token Anti-Patterns  
> **Lesson:** Using Opaque Tokens Without Justification  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Context:** Designing OAuth 2.0 Resource Servers and Authorization Servers, choosing access-token representation between opaque tokens, JWTs, and hybrid models.  
> **Objective:** Identify the anti-pattern of choosing opaque access tokens merely because they "sound safer", "nobody can read the token", "we need instant revocation", or copying another architecture without specific requirements. Properly evaluate trade-offs in introspection, availability, latency, caching, revocation lag, scale, privacy, audience, and operations; determine when opaque tokens truly fit, when JWTs or hybrid models offer advantages; and base decisions on threat models, SLOs, costs, and test evidence.

## 1. Anti-pattern: choosing opaque tokens before understanding the problem

Opaque access tokens are a valid choice in OAuth 2.0. The anti-pattern appears when an engineering team decides to use opaque tokens **without identifying what requirement needs solving**, without comparing against JWTs, and without accounting for the cost of Resource Servers querying the Authorization Server via introspection.

Commonly heard reasons:
- "JWT exposes claims, so all tokens must be opaque."
- "Opaque cannot be decoded, so it is definitely more secure."
- "We need instant revocation, just turn on introspection."
- "Microservices should use opaque because an Authorization Server already exists."
- "Smaller tokens mean using opaque, no need to benchmark."
- "Another company uses opaque so this system should too."

These reasons are insufficient for a decision. They ignore the threat model, how tokens are stored/transmitted, audience and scope, revocation requirements, latency budgets, AS capacity, cache semantics, number of Resource Servers, and operational costs.

**Principle:** Choose the token representation after defining the trust model and system requirements. Opaque tokens are not automatically safer than JWTs; JWTs are not automatically more suitable than opaque tokens.

### 1.1. Common consequences

- Adds a remote dependency onto every request requiring validation.
- API p95/p99 depends on AS latency and availability.
- The AS gets overloaded by introspection traffic or token spraying.
- Caching lowers latency yet creates revocation lag the design team did not anticipate.
- An AS outage causes requests without verified state to be denied.
- Multiple Resource Servers must manage caller credentials, TLS, timeouts, retries, and monitoring.
- Operations teams must operate both the API fleet and the introspection service.
- Audience/scope/domain authorization may still end up missing, raising costs without improving security invariants.

### 1.2. What must a sound decision answer?

1. Which specific risk needs reducing?
2. Why does JWT local validation fail to meet that requirement?
3. At what latency/QPS/availability can the AS serve introspection?
4. How quickly must revocation take effect?
5. Will caching defeat the revocation goal?
6. Must the API operate when the AS is unavailable?
7. How many Resource Servers exist and in which network zones do they sit?
8. Which token metadata must stay confidential, and are there other ways to reduce disclosure?
9. Do implementation/operational costs match the benefits?
10. Which tests/metrics prove this choice actually solves the problem?

## 2. Opaque tokens and JWTs: understanding both representations properly

### 2.1. Opaque access tokens

An opaque token is a credential whose value the Resource Server treats as not self-interpretable into claims under a trusted format. The RS typically sends the token to a trusted Authorization Server via an introspection endpoint to receive metadata and active status.

Example request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders-api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS introspects:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.internal.example.vn
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Example response per profile:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Metadata beyond `active` depends on the AS/profile. RFC 7662 does not require all of these fields in every response; if the RS requires `aud`/`exp`/tenant/token class, specify it explicitly in the AS–RS contract.

### 2.2. JWT access tokens

A JWT represents claims in a JSON structure and is usually signed with JWS. The RS can verify signatures and claims locally if it trusts the right issuer/key/profile. JWTs are not encrypted by default; Base64URL encoding does not hide claims.

Illustrative payload example:

~~~json
{
  "iss": "https://issuer.example.vn",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 4102444800
}
~~~

Never trust a payload merely because decoding succeeds. The RS must verify the signature, algorithm allowlist, issuer, audience, expiration, token class, and other profile conditions.

### 2.3. Two formats do not create two fixed security tiers

JWTs can be deployed securely with signature validation, key rotation, audience restriction, and short lifetimes. Opaque tokens can be deployed poorly if introspection caller credentials leak, endpoints lack protection, caches last too long, or the RS skips domain authorization.

| Question | Opaque token + introspection | JWT local validation |
|---|---|---|
| Does RS read claims from token? | Does not rely on token string; reads verified introspection metadata | Can read claims after signature verification |
| Must call AS on every cache miss? | Usually yes | No if local validation suffices |
| AS revoke state | Can be reflected via `active=false` | Does not update inside an already-signed token |
| Request-time dependency | AS/network or verified cache | JWKS/key distribution; local CPU |
| Latency | Adds remote call on cache miss | Typically lower on local key cache hit |
| Offline operation | Hard if fresh introspection is required | Possible while trusted keys/config stay valid |
| Token disclosure | Contains no directly readable claims in token | Claims can be read if JWT is unencrypted |
| Instant revocation | Only within propagation/cache bounds | Needs denylist, short lifetime, or another mechanism |
| Operational burden | AS capacity, caller auth, caches, network resilience | Key lifecycle, validators, issuer/audience policies |
| Best fit | Central state/control is a critical requirement | Distributed verification/low latency/offline is a critical requirement |

### 2.4. Opaque is not "encrypted JWT"

An opaque token is usually a reference/handle to server-side state. It is not automatically an encrypted JWT, lacks a standard secret payload structure for the RS to decode, and does not guarantee data confidentiality everywhere. To protect data in transit over the network, use TLS. To keep claims confidential inside a self-contained token, consider a JOSE encryption profile (JWE) with an appropriate threat model and key management; that is a separate decision.

## 3. Why can opaque tokens be the right choice?

Opaque tokens add value when server-side state and centralized validation solve a measurable requirement.

### 3.1. Need for centralized token state

The AS must decide whether a token is still active or revoked based on current state. Examples:
- User disabled or session terminated.
- Consent/grant revoked.
- Client locked.
- Risk engine requests stopping a token.
- Access permissions changed and policy requires re-checking.

Opaque introspection helps the RS receive fresher AS state than local JWT verification, yet outcomes still depend on caching, propagation, and AS availability.

### 3.2. Reducing claims disclosure to the holder

An opaque string carries no payload claims the Client can decode. This helps when you do not want PII, roles, tenant membership, or internal metadata inside the access token. However, introspection responses still hold metadata for the RS; restrict caller permissions and never log responses.

### 3.3. AS manages dynamic policies

If access rights change frequently and RSs must reflect new state within a clear freshness budget, introspection is a fitting mechanism. Design TTLs/invalidations per risk level rather than assuming every request is instantaneous.

### 3.4. Keeping tokens small and less coupled to claims schemas

Opaque reference tokens can shrink credential size and reduce coupling between Client/RS and claims layouts. Yet token size should be measured on the wire; minimal JWTs can also be small. Opaque tokens do not eliminate the need to version the AS–RS response contract.

### 3.5. The AS is a central authority with sufficient operational capability

Opaque fits when the organization has AS HA, introspection capacity, TLS/caller authentication, reliable network paths, cache policies, observability, incident response, and clear owners. Without those capabilities, adding an opaque path can worsen availability.

## 4. Why can opaque tokens be the wrong choice?

### 4.1. API needs ultra-low latency and AS calls sit on the critical path

If every cache miss calls an AS in a distant network zone, API p95/p99 directly depends on AS latency. When API SLOs are tighter than combined network/introspection latency, the architecture fails requirements.

### 4.2. RS must operate without AS connectivity

Edge services, mobile-connected gateways, industrial networks, or disaster recovery zones may operate while disconnected from the AS. Without fresh verified state and without accepting bounded caches, opaque introspection can make requests unverifiable.

### 4.3. AS lacks sufficient HA or capacity

A small AS serving token issuance may not handle thousands of extra introspection requests/second from all RSs. Scaling up RS replicas can increase cache misses without automatically scaling the AS.

### 4.4. Fast revocation is not actually needed

If access tokens have very short lifetimes, permissions rarely change, and risk assessment accepts tokens living until `exp`, local JWT validation can be simpler. Adding introspection just to revoke a few seconds sooner while cache TTL remains long may bring no benefit.

### 4.5. Organization is not ready to operate two trust boundaries

Every RS must know how to authenticate when calling the AS, protect secrets/keys, validate TLS, enforce timeouts, retries, rate limits, and separate invalid tokens from AS unavailability. Without these controls, an opaque path introduces new failure modes.

### 4.6. A single simple API adds a distributed dependency

An internal service with infrequently changing rights, high availability needs, and a trusted issuer/JWKS may not need remote introspection. Choosing opaque merely to "align with the platform" must be weighed with concrete cost/benefit analysis.

## 5. Anti-pattern 1 — "Opaque is automatically safer than JWT"

### 5.1. Flawed thinking

"Clients cannot decode opaque tokens, so attackers cannot exploit them. JWTs expose claims so they are insecure."

### 5.2. Why is this wrong?

Token format does not replace foundational controls:
- Stolen Bearer tokens can still be replayed until expiry/revocation takes effect.
- Opaque tokens can still be brute-forced if entropy is low or token generators are broken.
- Introspection endpoints can be abused if caller auth/rate limits are weak.
- The RS can accept an active token with the wrong audience or missing scopes.
- Opaque caches can retain revoked permissions for too long.
- Properly signed JWTs can be secure with minimal claims, strict audiences, and good key management.

### 5.3. Flawed implementation example

~~~text
Opaque token:
  random-looking value
  AS introspection caller shared secret in config file
  endpoint reachable from public Internet
  no caller rate limit
  RS accepts active=true without audience/scope checks
~~~

A random-looking token string does not fix bugs at trust boundaries and authorization.

### 5.4. The right approach

- Threat-model token theft, replay, disclosure, and AS abuse.
- Use high-entropy token generation and secure transport/storage.
- Protect introspection with TLS, RS caller authentication, and least privilege.
- Enforce `active` + audience + expiration + token class + scope.
- Domain authorization still checks tenant/ownership.
- Bounded caches and revoke-lag budgets.
- Rate-limit and observe the AS introspection endpoint.

### 5.5. Proving test

An opaque token with `active=true` yet `aud=payments-api` presented to `orders-api` must be rejected. An active token with right `aud` yet missing `orders:cancel` must get 403. A revoked token must be denied within the published revoke-lag budget. If these tests fail, the opaque format does not save the system.

## 6. Anti-pattern 2 — Using opaque tokens merely to "hide" claims

### 6.1. Flawed thinking

"The JWT has user ID, role, and tenant in the payload. Let's switch to opaque so the data disappears."

### 6.2. The real problem

Distinguish:
- Claims inside the access token that Clients can decode.
- Metadata the AS returns to Resource Servers via introspection.
- Data in API responses/logs/traces.
- Data stored in the AS database/cache.
- Identity/authorization data fetched by the app from domain services.

Opaque tokens only reduce claims carried directly inside the credential. They do not remove PII from the AS, introspection responses, logs, or downstream APIs.

### 6.3. Less costly solutions may suffice

- Strip unnecessary claims from the JWT.
- Do not embed email, address, tenant lists, or sensitive role details.
- Include only minimal `sub`, `aud`, `exp`, `scope`.
- Use reference IDs that do not reveal PII.
- Keep authorization details in the API/AS backend.
- Never log tokens/claims.
- If tokens require confidentiality, evaluate JWE or opaque references per the threat model.

### 6.4. Do not treat Base64 as encryption

JWT JWS payloads are usually Base64URL-encoded; anyone holding the token can decode the payload. If claims must not be readable, do not treat Base64 or "minified JSON" as a security control.

### 6.5. When opaque is genuinely useful

Choose opaque if, beyond reducing claims disclosure, there are clear needs such as centralized active state, token revocation freshness, or server-side authorization metadata. Document data classification and precisely who is allowed to introspect.

## 7. Anti-pattern 3 — Choosing opaque for "instant" revocation

### 7.1. Flawed thinking

"JWTs cannot be revoked. Opaque introspection has `active=false` so revocation is instantaneous."

### 7.2. Reality

The RS may cache `active=true` responses. If a token is revoked after caching, the RS can continue accepting the token until the entry hits its hard TTL. Network partitions, event propagation, and multiple replicas can lengthen delays beyond expectations.

~~~text
t0  AS trả active=true; RS cache 10 giây.
t2  Admin revoke token.
t3  RS cache hit; request vẫn có thể được chấp nhận.
t10 Cache hết hạn.
t11 RS introspects; AS trả active=false.
~~~

In this example, revocation does not take effect instantaneously. Revocation lag is the duration from revocation until RSs actually deny.

### 7.3. The right approach

- Set a revoke-lag budget per action risk.
- Hard cache TTL, non-sliding and never exceeding `exp`.
- Use `no-cache` or fresh validation for especially sensitive operations if needed.
- Add invalidation events/targeted purges if the architecture supports them with consistency guarantees.
- Measure revoke propagation via synthetic probes.
- Document semantics clearly with product/security owners.

### 7.4. Comparing JWT alternatives

JWTs can support short access-token lifetimes, denylists/`jti` lookups, revocation events, or an introspection overlay for sensitive operations. Each solution has its own cost and latency. Never claim JWTs cannot be revoked; more accurately, **local JWT signature verification does not automatically know new server-side revocation state**.

## 8. Anti-pattern 4 — Enabling introspection without an AS availability plan

### 8.1. Flawed thinking

"The AS already exists to issue tokens, so introspection is always available too."

### 8.2. Token issuance and introspection are different workloads

Token issuance may happen only at login/refresh. Introspection can lie on the path of vast numbers of API requests. A system able to handle tens of token requests/second may collapse under thousands of introspection requests/second.

### 8.3. Outage behavior

When the AS times out:
- The RS has no fresh authoritative active state.
- Uncached tokens or entries past freshness must not be accepted.
- Timeouts must never turn into `active=false`.
- Must never fail open or create default principals.
- May return a dependency error such as 503 per the API contract.

### 8.4. Capabilities needed before production

- AS HA and capacity plan.
- Introspection endpoint authentication/authorization.
- TLS trust and DNS/failover.
- Connect/response/total timeouts.
- Connection pools, concurrency limits, bulkheads.
- Bounded retries, circuit breakers, and load shedding.
- Cache policies matching the revocation budget.
- Alerts separating AS unavailability from invalid tokens.
- DR/failover tests.

### 8.5. Do not turn health probes into outage amplifiers

Liveness probes should not restart all RS pods during an AS outage. Readiness requires careful thought to avoid making the whole fleet unready. External health probes must be rate-limited and never use live user tokens.

## 9. Anti-pattern 5 — Calling introspection at every service without measuring fan-out

### 9.1. Flawed thinking

"Opaque tokens are lightweight. Every microservice can just introspect to protect itself."

### 9.2. Fan-out cost

A Client request may pass through Gateway, Orders, Pricing, Inventory, and Payments. If each service introspects the same token, one business request triggers multiple AS calls. Local caching helps, yet cold starts, unique tokens, and multi-region traffic drive load up.

~~~mermaid
flowchart TD
    C["Client request"] --> G["Gateway"]
    G --> O["Orders service"]
    O --> P["Pricing service"]
    O --> I["Inventory service"]
    O --> Y["Payment service"]
    G --> A["Authorization Server"]
    O --> A
    P --> A
    I --> A
    Y --> A
~~~

If each component introspects independently, calls equal roughly the sum of cache misses across the whole path, not just one call at the edge.

### 9.3. Capacity estimate

\[
Q_{\text{AS}} \approx \sum_{i=1}^{n} R_i \times m_i
\]

Where \(R_i\) is the request rate needing authentication at service \(i\), \(m_i\) is the cache miss ratio, and \(n\) is the number of Resource Servers. Retries, stampedes, cold caches, and unique-token sprays can push QPS higher.

### 9.4. The right approach

- Define trust boundaries: which services must verify end-user tokens themselves?
- Avoid redundant introspection within one request if the architecture already has trusted verified identity propagation.
- If using Gateway-issued internal identities, enforce authenticated hops, signed assertions/tokens, dedicated audiences, short expiry, and anti-spoofing.
- Cache by token/trust context, not by subject/client ID.
- Capacity-test both per-service and aggregate AS QPS.
- Never trust arbitrary forwarded `X-User`/`X-Scope` headers from untrusted callers.

### 9.5. Do not choose centralized validation to bypass zero-trust

A gateway can reduce fan-out, yet backends must still be protected from direct access or verify internal credentials. Network location alone does not prove identity.

## 10. Anti-pattern 6 — Choosing opaque without an audience/resource policy

### 10.1. Flawed thinking

"The AS returned `active=true` so this token is valid at every API."

### 10.2. Why is this wrong?

`active=true` answers token status within the AS/introspection context. It does not prove the token was intended for the Resource Server receiving the request. A token meant for `payments-api` must not be accepted at `orders-api` merely because both understand scope `read`.

### 10.3. Example

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

If Resource Server `orders-api` checks only `active` and `scope`, it can accept a wrong-resource token.

### 10.4. The right approach

- The AS–RS contract mandates audience metadata.
- The RS exact-matches its expected resource ID.
- Never take audiences from request headers/queries.
- Partition caches by AS/resource/policy context.
- Test missing/wrong/multiple audiences per profile.
- Scope authorization runs after audience validation.

### 10.5. Audience does not replace scope

A token with `aud=orders-api` yet only `orders:read` must not cancel orders. Audience identifies the resource; scope identifies grants; tenant/ownership identifies the data boundary.

## 11. Anti-pattern 7 — Using opaque yet still neglecting scope and domain authorization

### 11.1. Flawed thinking

"Introspection is centralized now; the AS knows the user so the RS only needs `active=true`."

### 11.2. Missing multiple authorization layers

A secure request requires separate decisions:
1. Token is active and belongs to the right profile.
2. Audience/resource matches the API.
3. Token is unexpired and sender binding matches if applicable.
4. Scope suffices for the operation.
5. Subject/client is permitted to use the feature.
6. Tenant membership and object ownership match.
7. Domain state permits the action.

### 11.3. Example

A token has `active=true`, `aud=orders-api`, `scope=orders:read`, yet the request attempts to access an order belonging to another tenant. The RS must still deny. Opaque tokens do not automatically prevent Broken Object Level Authorization.

### 11.4. Exact scope matching

Wrong:

~~~java
authority.startsWith("SCOPE_orders:")
~~~

Right:

~~~java
"SCOPE_orders:cancel".equals(authority)
~~~

Do not let `orders:read`, `orders:cancel-preview`, or out-of-profile wildcards match automatically.

### 11.5. The right approach

Separate authentication from route-scope policies and domain authorization. Use least privilege, deny by default, tenant-filtered repository queries, and no-side-effect tests.

## 12. Anti-pattern 8 — Conflating invalid tokens with unavailable introspection

### 12.1. Flawed thinking

"The AS call failed, so the token is invalid; just return 401."

### 12.2. Three distinct outcomes

| Outcome | Meaning | Behavior |
|---|---|---|
| HTTP 200, `active=false` | AS confirmed token inactive | `401 invalid_token` |
| HTTP 200, `active=true` yet missing scope | Token valid, authorization lacks grant | `403 insufficient_scope` |
| Timeout/TLS/429/5xx/caller error | RS could not verify fresh state | Fail closed; dependency mapping |

### 12.3. Consequences of lumping errors together

Clients may refresh/re-login during an AS outage, creating extra token-endpoint load. Dashboards report invalid user tokens instead of a broken AS caller secret/network. On-call may needlessly rotate user sessions.

### 12.4. The right approach

Typed exceptions, distinct metrics, separate alerts for AS caller 401/403, `active=false` tokens, and network unavailability. A 503 error mapping is an API contract decision; test through the actual Spring Security filter chain.

## 13. Anti-pattern 9 — Caching opaque tokens by subject or Client ID

### 13.1. Flawed thinking

"Same user means identical introspection metadata; cache by `sub` to save space."

### 13.2. Why is this wrong?

The same subject can hold multiple tokens:
- Token `T1` has `orders:read`.
- Token `T2` has `orders:read` and `orders:cancel`.
- Token `T3` was revoked.
- Token `T4` belongs to another audience.
- Token `T5` was issued for another tenant.

Caching by subject/client ID can let `T2`/`T3`/`T4` borrow authorities from `T1`.

### 13.3. Cache keys must bind the credential and trust context

~~~text
key = HMAC-SHA256(
  protectedCacheKey,
  trustedAS + RSCaller + resourceAudience
  + profileVersion + policyVersion + rawToken
)
~~~

HMAC fingerprints are also sensitive/correlatable data; never log them or place them in metric labels. Cache entries must be bounded, hard-TTLed, and never outlive token expiration/revocation budgets.

### 13.4. Cache hits do not skip policy checks

Every request must still check `exp`/freshness, required scopes, tenant/ownership, and sender proofs. Caches store only verified evidence from the AS, never permanent authorization decisions.

## 14. Anti-pattern 10 — Sliding TTLs defeating revocation

### 14.1. Flawed thinking

"Frequently used tokens should keep cache entries alive longer to cut AS traffic."

### 14.2. The flaw

If expire-after-access resets hard freshness on every cache hit, a hot token can stay `active=true` long after revocation. This produces unbounded stale authorization.

### 14.3. Computing TTL

~~~text
positiveTTL = min(
  configuredHardMaxTTL,
  tokenExpiration - now - safetyMargin,
  approvedRevocationLagBudget
)
~~~

If the result is non-positive, or `exp` is required yet missing/malformed, do not create a positive cache entry.

### 14.4. The right approach

- Hard TTL measured from AS verification time.
- Cache hits never extend the security freshness deadline.
- Check `exp` on every hit.
- Targeted invalidation if revoke events carry guarantees.
- `no-cache`/fresh validation for high-risk operations if needed.
- Synthetic revoke probes measuring reality.

## 15. Anti-pattern 11 — Opaque tokens without token entropy/storage design

### 15.1. Flawed thinking

"Tokens are just random-looking strings; using a UUID or timestamp is fine."

### 15.2. Risks

Opaque tokens are usually bearer credentials. If values are guessable, encode user IDs/timestamps, or have low entropy, attackers can guess and probe tokens. The opaque format does not hide token enumeration when the generator is weak.

### 15.3. The right approach

- Generate tokens using a CSPRNG with sufficient entropy per the threat model.
- Avoid sequential IDs, timestamps, usernames, or predictable encodings.
- Tokens contain no PII/secret metadata.
- The AS stores token references/digests per storage design; protect lookup indexes and databases.
- Constant-time comparisons where appropriate for the implementation.
- Rate-limit introspection and token endpoints.
- Rotate/revoke when suspecting token database/secret compromise.

### 15.4. Do not confuse token hashing with password hashing

High-entropy tokens can use keyed digest/hash lookups depending on design; slow password-hashing KDFs solve low-entropy passwords. Choose storage schemes based on token entropy, lookup performance, and breach models; never copy password storage recipes mechanically.

## 16. Anti-pattern 12 — Using opaque for APIs requiring offline/edge operation

### 16.1. Flawed thinking

"Use one format across all services; edge nodes can introspect just like the backend."

### 16.2. Unsuitable contexts

- Edge gateways operating across network partitions.
- Industrial devices with unstable connectivity.
- Mobile/desktop offline workflows.
- Disaster recovery regions temporarily lacking AS connectivity.
- Workloads whose latency budgets are smaller than an introspection round trip.

### 16.3. Choosing alternatives

If offline verification is required, local JWT verification with trusted key distribution/short lifetimes may fit better. Hybrids are possible:
- JWTs for low-latency/offline read paths.
- Opaque tokens for high-risk operations needing centralized state.
- Short-lived internal credentials after token exchange for service-to-service calls.
- Local policy/denylist synchronization with a documented consistency budget.

Never accept infinitely stale tokens to compensate for network partitions. When freshness fails, decisions to fail closed or degrade operations must be grounded in risk tiers.

## 17. Anti-pattern 13 — Making all tokens opaque without audience-specific profiles

### 17.1. Flawed thinking

"The AS only needs one shared opaque token across all APIs."

### 17.2. Risks

Tokens can be replayed cross-resource; a broad scope set enlarges blast radius upon leakage. Multi-tenant systems also risk one Client/resource misusing metadata from another context.

### 17.3. The right approach

- Issue resource-specific tokens/audiences per OAuth resource indicator design where applicable.
- Grant minimal scopes per resource.
- RS exact-matches audience.
- Partition cache keys by resource audience.
- Domain-level tenant/object authorization.
- Never use an "all APIs" token unless the threat model, audience semantics, and resource server boundaries explicitly permit it.

## 18. Anti-pattern 14 — Choosing opaque without defining who may introspect

### 18.1. Flawed thinking

"The introspection endpoint sits on a private network, so strong authentication isn't needed."

### 18.2. Why is this wrong?

Introspection responses can disclose token active state, subject, Client, scopes, audience, and custom metadata. An unauthenticated endpoint becomes a token probing/oracle surface. A private network does not automatically authenticate workload identity.

### 18.3. The right approach

- Authenticate RS callers using AS-supported methods.
- TLS hostname/certificate validation.
- Least-privilege introspection permissions.
- Separate caller identities per resource/zone when needed.
- Rate limits, quotas, and anomaly monitoring.
- Never let Clients choose the token introspection URL.
- Never log `Authorization` headers/form bodies.
- AS returns only the minimal metadata the RS needs.

### 18.4. Caller mTLS differs from sender-constrained tokens

RS->AS mTLS authenticates the Resource Server calling introspection. It does not bind the user's access token to a Client->RS certificate. If using DPoP/mTLS-bound tokens, the RS must verify proofs/certificates per profile on actual requests.

## 19. Anti-pattern 15 — Choosing opaque without an error budget/timeout

### 19.1. Flawed thinking

"Default HTTP client timeouts are good enough; if the AS errors, the framework handles it."

### 19.2. Risks

A hanging introspection call can tie up Servlet threads or reactive pending work, spiking queues and memory. Unbounded retries amplify load when the AS is already overloaded.

### 19.3. The right approach

- Connect/response/total deadlines.
- Bounded connection pools and pending queues.
- Bounded retries with jitter, strictly for transient failures.
- Circuit breakers and bulkheads.
- No retries for `active=false`, wrong audience, or missing scopes.
- Non-blocking reactive clients with WebFlux.
- Distinguish invalid tokens from unavailable validation.
- Load-test AS QPS, pool waits, and p95/p99.

### 19.4. Never set timeouts exceeding the API deadline

Total introspection budget must fit within the request deadline after subtracting gateway, domain/database, and response overhead. Test cancellation when callers disconnect; never continue batches of unneeded remote calls.

## 20. Anti-pattern 16 — Choosing opaque without an operational owner

An architecture depending on AS introspection requires owners for:
- AS uptime/capacity/SLOs.
- Caller credential/certificate lifecycles.
- TLS roots, DNS, failover, and network policies.
- Introspection contract/versioning.
- Cache TTL/invalidation/revocation lag.
- Error taxonomy and incident response.
- Metrics, alerts, dashboards, and synthetic probes.
- API/Client compatibility.
- DR and regional recovery.

If nobody owns these responsibilities, opaque tokens introduce a critical dependency with nobody accountable when it fails.

## 21. Comparing full-lifecycle costs, not just token formats

### 21.1. Cost model

| Cost category | Opaque + introspection | JWT local validation |
|---|---|---|
| Initial implementation | AS endpoint + RS adapter | JWT decoder/validators |
| Request-time network | AS call on cache miss | Usually no AS call |
| Availability | Depends on AS/cache/network | Depends on trusted keys/config; local validation can continue |
| Revocation | AS state with cache/propagation limits | Short lifetime/denylist/events/introspection overlay |
| Key management | RS caller credentials, TLS, AS keys | JWT signing keys/JWKS rotation |
| Scaling | AS introspection capacity and caches | RS CPU/key distribution |
| Observability | AS latency/errors/cache/revoke lag | Signature/claim/key refresh failures |
| Privacy | Less token-contained claims | Must minimize visible claims or use JWE |
| Client coupling | Client treats token opaque | Client should also treat access token as opaque |
| Failure modes | Timeout, 429, AS outage, stale cache | Unknown kid, invalid signature, key distribution |
| Operational complexity | Distributed dependency lifecycle | Signing key and validator lifecycle |

### 21.2. Do not compare only implementation effort

An opaque token library might take just a few lines of config, yet production costs include AS availability, caller auth, caches, networking, capacity, telemetry, and incident handling. A JWT decoder can also be a few lines while still needing issuer/audience/algorithm/key rotation hardening.

### 21.3. Total cost of ownership

Evaluate over the system's lifecycle:
- Engineering/build and maintenance.
- AS infrastructure and network egress.
- Cache compute/storage/operations.
- On-call burden and incident frequency.
- Latency/availability SLO impact.
- Migration/client support.
- Security reviews and audits.
- Cost of token leak/revocation incidents.

No complex financial model is required when differences are minor; yet major operational costs must be identified.

## 22. Decision framework: choosing by requirement

### 22.1. Decision questions

| Requirement | If the answer is Yes | Direction to evaluate |
|---|---|---|
| Need centralized active/revoked state with short freshness? | AS must reflect fresh state | Opaque/introspection is advantageous |
| Is AS always reachable with sufficient capacity/SLO? | Remote dependency is feasible | Opaque may fit |
| Need offline/edge verification? | AS is not always reachable | JWT/local verification is advantageous |
| Ultra-low API latency? | Remote calls blow the budget | JWT or cache/hybrid |
| Claims in token contain PII needing disclosure reduction? | Data minimization is required | Opaque or minimal/JWE JWT |
| Permissions change frequently? | Fresh authorization state needed | Opaque or online policy checks |
| Can token revocation wait until `exp`? | Short TTL suffices | Simpler JWT may fit |
| Many RSs across multiple network zones? | Large fan-out and trust operations | Compare costs; consider hybrid |
| AS lacks HA/monitoring? | Introspection is not production-ready | Do not choose opaque before preparing |
| Sender-constrained tokens required? | DPoP/mTLS proof mandatory | Both formats need profile/proof support |

### 22.2. Decision tree

~~~mermaid
flowchart TD
    A["Bắt đầu: yêu cầu gì cần giải quyết?"] --> B{"Cần central active/revocation state<br/>với freshness budget rõ?"}
    B -->|Không| C{"Cần offline/low-latency local validation?"}
    C -->|Có| J["Đánh giá JWT local validation"]
    C -->|Không| H["So sánh minimal JWT / opaque theo cost"]
    B -->|Có| D{"AS introspection đạt SLO,<br/>capacity, HA và security controls?"}
    D -->|Không| E["Nâng cấp AS hoặc chọn phương án khác"]
    D -->|Có| F{"Cache/revoke lag đáp ứng<br/>risk budget?"}
    F -->|Không| G["No-cache/fresh validation hoặc thiết kế khác"]
    F -->|Có| O["Opaque introspection là ứng viên phù hợp"]
    J --> Z["Threat model + benchmark + test"]
    H --> Z
    E --> Z
    G --> Z
    O --> Z
~~~

### 22.3. Do not decide by mechanical scoring

A scorecard helps compare, yet a mandatory security requirement (such as zero tolerance for stale authorization beyond 1 second) cannot be traded away for high performance scores. First eliminate architectures failing hard constraints, then optimize cost.

### 22.4. Document the decision

An Architecture Decision Record (ADR) should state:
- Context and risk to solve.
- Alternatives: local JWT, opaque introspection, hybrid.
- Hard constraints/SLOs.
- Token profiles, audiences, scopes, revocation budget.
- AS capacity/availability assumptions.
- Cache and failure policies.
- Security trade-offs and residual risks.
- Rollout/rollback and review date.

## 23. Alternatives to opaque tokens

### 23.1. Minimal JWTs

Use JWTs with minimal claims, audience restrictions, short lifetimes, strict algorithm allowlists, and key rotation. Reasonable when local verification/low latency matters and revocation lag is acceptable.

### 23.2. JWT + denylist

JWT signatures are still verified locally; token identifiers (`jti`) can look up a denylist for revocations. Account for lookup dependencies, consistency, and storage. When every request requires a lookup, offline benefits shrink.

### 23.3. JWT + revocation events

The AS emits events on revocation; RS/cache subscribers update local denylists or state. Requires ordering, delivery guarantees, replay, multi-region consistency, and behavior during event bus outages.

### 23.4. Short-lived JWT + refresh token rotation

Short-lived access tokens bound how long permissions persist; refresh token rotation controls sessions. Fits when instantaneous access-token revocation is not a hard requirement. Refresh tokens require strict protection and use solely at the AS token endpoint.

### 23.5. Risk-tiered hybrid

- Opaque for high-risk APIs needing active-state freshness.
- JWT for low-latency/read-only/offline services.
- Short-lived internal credentials after token exchange for service-to-service calls.
- Domain authorization lookups for dynamic object/tenant policies.

Hybrids increase complexity: separate profiles, audiences, issuer namespaces, validators, and telemetry must be managed. Use only when benefits are clear and owned.

### 23.6. Online authorization services

A PDP/authorization service can decide policies by subject/resource/action/context. That is an online authorization architecture; it does not mean every access token must be opaque. Authentication token formats and authorization decision services are two separate choices.

## 24. Contextual selection examples

### 24.1. SaaS API with rapidly changing permissions

Context: Users can be disabled/sessions revoked, tenant memberships change, and APIs must reflect new rights within seconds. AS HA, introspection capacity, and network paths already exist.

**Opaque can fit** if:
- AS returns a stable `active`/`aud`/`exp`/scope profile.
- Positive cache TTL fits within the revoke-lag budget.
- Caller auth/TLS/monitoring are deployed.
- High-risk operations have fresh validation or extra domain checks.

If the cache is 60 seconds while the revocation requirement is 2 seconds, the architecture fails despite using opaque tokens.

### 24.2. Factory edge gateway with network partitions

Context: The gateway can lose AS connectivity for minutes, yet certain read operations must continue working.

Opaque introspection on every request may not fit. JWTs with trusted keys and short lifetimes can enable local verification; risk policy decides when expired keys/configs or offline windows cross thresholds. High-risk mutations can fail closed without fresh authorization.

### 24.3. Internal APIs with tight latency budgets

Context: Multiple services call each other with p99 under tens of milliseconds, while the AS sits in another network zone. If every hop introspects, the request path can blow the budget.

Evaluate local JWT verification, trusted token exchange, or a gateway/broker with authenticated internal identities. Never trust free-form forwarded headers as proof of identity.

### 24.4. Consumer app needing reduced claims disclosure

Context: Do not want Clients decoding access-token claims. Opaque tokens can be used, yet Clients should treat **all access tokens** as opaque per OAuth best practices; the JWT format does not require Clients to decode it. If the sole goal is reducing coupling, minimal JWTs can also suffice.

### 24.5. Multiple independent Resource Servers

Context: Each RS has its own network, SLO, and scaling. Opaque centralizes active state, yet the AS must absorb aggregate QPS. Consider per-resource caller identities, bounded local caches, region affinity, and load tests; if the AS lacks capacity, do not enable introspection fleet-wide.

## 25. Opaque token configuration example — and the missing prerequisites

Spring Boot can configure a Resource Server to use opaque tokens with an introspection endpoint:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: "https://auth.internal.example.vn/oauth2/introspect"
          client-id: "orders-resource-server"
          client-secret: "REFERENCE_FROM_SECRET_MANAGER"
~~~

This is a starter configuration, not proof of production readiness. Also required:
- Secrets injected from a secret manager; never committed.
- HTTPS and hostname verification.
- Proper AS caller authentication/authorization per profile.
- Explicit timeouts/connection pools matching Spring version/HTTP client.
- Strict audience/`exp`/token class/issuer checks if the contract requires them.
- Scope and domain authorization.
- Error taxonomy: `active=false` distinct from timeouts/caller 401s.
- Bounded positive caches and revocation budgets.
- Safe telemetry, load tests, alerts, and runbooks.

### 25.1. When not to copy this config

If the API must work when the AS is unavailable, the p99 budget forbids remote calls, the AS lacks HA, or cache/revocation trade-offs are unacceptable, adding three properties does not make the architecture viable.

### 25.2. No single property replaces a threat model

Frameworks can provide a default introspector; they do not know which business routes require `AND` scopes, which tenant rows belong to a user, or what revoke lag risk owners accept. Those policies require explicit application design.

## 26. Measure before deciding

### 26.1. Current baseline

Measure:
- API request rates and p50/p95/p99.
- JWT verification CPU/time and JWKS refresh rates.
- Token lifetime/refresh cadences.
- Revocation events and actual revoke lag.
- Claims disclosure/data classification.
- RS counts, regions, network latency.
- AS capacity/availability and current token issuance QPS.

### 26.2. Opaque prototype

Measure:
- Introspection p50/p95/p99 by region.
- AS QPS under warm/cold caches.
- Positive cache hit ratio and hard TTLs.
- Actual revocation propagation.
- AS 429/5xx/timeout behavior.
- RS connection pools/threads/memory.
- Failure impact on API p99 and availability.
- Secret rotations, TLS failures, and DR recovery.

### 26.3. Estimating AS QPS

\[
Q_{\text{AS}} \approx R_{\text{API}} \times (1-H)
\]

Where \(H\) is the cache hit ratio. For instance, 2,000 authenticated API requests/second at a 90% cache hit ratio yields roughly 200 introspection requests/second, excluding retries, stampedes, and token sprays.

### 26.4. Compare under the same traffic profile

Benchmark JWT and opaque under identical:
- Region/network topology.
- Request rates/bursts.
- Token lifetimes and scope distributions.
- Warm/cold cache states.
- AS latency/failure injection.
- API handler/domain work.
- Equivalent security checks.

Never compare JWT with audience validation enabled against opaque with audience validation disabled.

### 26.5. Set go/no-go thresholds

Thresholds for p99, AS QPS, revoke lag, error budgets, cache TTLs, and recovery times must derive from SLOs/threat models. Never treat illustrative numbers in this lesson as defaults.

## 27. Checklist: is choosing opaque tokens justified?

### 27.1. Problem and threat model

- [ ] Specific risk exists that opaque/introspection solves.
- [ ] Minimal-claim/short-TTL/key-managed JWTs have been evaluated.
- [ ] Token disclosure is separated from TLS/logging/data privacy.
- [ ] Attackers, token theft, replay, and AS abuse are defined.
- [ ] Resource/audience boundaries are defined.

### 27.2. Revocation and freshness

- [ ] Revocation-lag budget is approved by the risk owner.
- [ ] Cache hard TTL never exceeds `exp`/revoke budget.
- [ ] No sliding TTLs prolong stale authorization.
- [ ] Invalidation/probe strategy exists.
- [ ] High-risk actions have matching freshness policies.
- [ ] AS outages past TTL fail closed.

### 27.3. AS operational readiness

- [ ] AS HA/capacity fits aggregate introspection QPS.
- [ ] Caller authentication and least privilege.
- [ ] TLS/DNS/egress/failover.
- [ ] Timeouts, pools, retries, circuits/bulkheads.
- [ ] Rate limits and token spray protection.
- [ ] SLOs, alerts, on-call owners, and DR plans.

### 27.4. RS security and authorization

- [ ] `active=true` is never treated as sufficient.
- [ ] Audience/`exp`/token class/issuer are strict per profile.
- [ ] Exact scope and domain authorization.
- [ ] Tenant/ownership checks.
- [ ] Sender proof per request if DPoP/mTLS.
- [ ] Unknown/malformed tokens rejected.
- [ ] No fail-open/default principals.

### 27.5. Privacy and lifecycle

- [ ] Token entropy/storage design reviewed.
- [ ] No raw tokens/introspection bodies in logs/traces.
- [ ] AS responses expose only required metadata.
- [ ] Secret/certificate rotation.
- [ ] Clear access/refresh token lifecycles.
- [ ] Migration/rollback and exit criteria.

### 27.6. Evidence

- [ ] JWT vs. opaque benchmark under identical profiles.
- [ ] Load tests for warm/cold caches and unique-token sprays.
- [ ] Revoke propagation probes.
- [ ] AS outage/timeout/429/5xx chaos tests.
- [ ] Wrong audience/scope/tenant negative tests.
- [ ] Telemetry no-leak tests.
- [ ] Architecture Decision Record capturing alternatives and residual risks.

## 28. Test matrix: detecting "unjustified opaque"

| Scenario | Expected outcome |
|---|---|
| Opaque chosen solely because JWT payloads are Base64 | Review confidentiality needs; consider minimal claims/JWE |
| No central revocation requirement | ADR must explain other benefits or pick simpler JWT |
| AS lacks HA | No-go for introspection critical paths |
| AS p99 blows API budget | No-go or redesign/cache/region placement |
| Short revoke SLA yet long cache TTL | Policy fails; shrink TTL/no-cache or change architecture |
| API needs offline verification | Evaluate JWT/local/hybrid |
| `active=true` yet wrong `aud` | Reject |
| `active=true` yet missing scope | 403 |
| AS timeout | Fail closed; dependency error, not `active=false` |
| AS caller 401/403 | Integration alert, not user `insufficient_scope` |
| Cache key by `sub` | Test catches cross-token authority bleed |
| Sliding TTL | Test proves hard freshness does not change on hits |
| Low/predictable token entropy | Reject token generator design |
| Public/unauthenticated introspection | Security gate fails |
| Unique token spray | Bounded AS QPS/CPU/memory |
| N microservices introspect same token | Measure aggregate fan-out and cache misses |
| Gateway forwards unauthenticated headers | Reject trust design |
| Logs contain tokens/bodies | Security test fails |
| Client decodes opaque tokens | Client compatibility fails |
| Refresh token sent to RS | Reject |
| AS outage after cache expiry | No stale principal |
| Domain tenant mismatch | 403/404, zero side effects |
| Opaque improves no measured requirement | ADR must select alternative or demonstrate real benefit |
| Unowned hybrid | No-go; avoid unowned complexity |

## 29. Case Study 1 — Switching to opaque for instant revocation yet caching for 5 minutes

A payments API requires stopping permissions within seconds when a user is locked. The team migrated from JWT to opaque, yet configured a 5-minute positive cache to reduce introspection traffic.

The AS revokes tokens immediately, yet RSs keep getting cache hits for nearly 5 minutes. The multi-second revocation requirement fails.

**Fix:** Set hard TTLs within the revoke-lag budget, invalidation events if guaranteed, fresh validation for payment operations, and capacity-plan the AS. If the AS cannot handle short TTLs, scale/redesign or revisit SLAs; never extend caches while claiming instant revocation.

**Lesson:** Opaque tokens do not inherently guarantee revocation; cache policies dictate stale windows.

## 30. Case Study 2 — Every microservice introspects, making the AS a bottleneck

A business request flows through Gateway, Orders, Inventory, and Billing. Every service introspects tokens individually; every service has cold local caches after deploys.

AS QPS grows with the sum of request rates across services. Rolling deployments spike cache misses simultaneously, and retries pile on extra load. Rising AS latency pushes API p99 past SLO.

**Fix:** Measure fan-out and aggregate QPS, bound caches per service/resource, scale AS/region affinity, control rollouts, and apply bulkheads/circuits. If using internal identity propagation, protect with authenticated workload hops and audience-specific signed credentials; never trust arbitrary headers.

**Lesson:** Introspection cost depends on the entire topology, not just one RS.

## 31. Case Study 3 — Using opaque to hide PII yet logging introspection responses

JWTs were replaced with opaque tokens to stop exposing email/tenant claims to Clients. An RS HTTP debug interceptor logged the entire introspection response into APM.

PII still appeared in telemetry; tokens could also leak in outbound POST bodies. Changing formats did not fix logging policy.

**Fix:** Disable header/body capture at the source, log only safe enums/statuses/durations, minimize AS metadata, audit access, and purge along data lineage if leaked. Run synthetic canary tests through logs/traces/exporters.

**Lesson:** Privacy is a property of the whole data flow, not just token serialization.

## 32. Case Study 4 — Choosing opaque for an offline edge gateway

A factory gateway loses AS connectivity for several minutes weekly. Read operations must keep working offline, yet every opaque request required fresh introspection.

During partitions, token caches expired; the gateway failed closed and halted all read traffic. The product team was surprised because offline requirements were left out of token design.

**Fix:** Separate operations by risk: JWT/local verification for offline reads if acceptable; high-risk writes require fresh central state and fail closed during partitions. Define maximum offline windows and token lifetimes. Never accept infinitely stale grants.

**Lesson:** Availability/offline requirements must enter before choosing the token format.

## 33. Case Study 5 — Opaque `active=true` without audience validation

The AS returned `active=true` for a `payments-api` token. Orders RS checked only `active` and scope `orders:read`.

The token was accepted cross-resource. The opaque format did not stop confused-deputy behavior.

**Fix:** AS–RS profile requires `aud`; RS exact-matches `orders-api`; partition caches by resource; write wrong-audience tests. Afterward still check scopes and tenant/ownership.

**Lesson:** An active token does not mean a token intended for every Resource Server.

## 34. Additional anti-patterns and how to spot them

| Anti-pattern | Symptom | Counter-question |
|---|---|---|
| Opaque because "more secure" | No threat model | Which risk shrinks, proved by which test? |
| Opaque to hide claims | Still logs introspection bodies | Is data stripped from the whole pipeline? |
| Opaque for instant revoke | Cache TTL unbudgeted | What is the worst-case revoke lag? |
| AS lacks HA | No failover/on-call | What does the API do on AS outage? |
| Every microservice introspects | No fan-out model | What are aggregate QPS/cold-cache loads? |
| Skipping audience checks | Checks only `active` | Which resource is the token for? |
| Skipping scope/domain checks | `active=true` equals allow | Who may act on this object/tenant? |
| Cache by subject | Same subject reuses authorities | Can `T1`/`T2` with differing scopes bleed? |
| Sliding cache TTL | expire-after-access | How long can a revoked hot token still pass? |
| Predictable tokens | UUID/timestamp/sequential ID | What are entropy and enumeration resistance? |
| Public introspection endpoint | No caller auth | Who can probe token state? |
| Missing timeouts | HTTP client defaults | How long can requests hold threads/connections? |
| Fail-open when AS down | Fallback principal | Who approved the bypass? |
| Logging raw tokens | Debug HTTP wire | Can we debug using safe metadata? |
| No owner | Nobody owns AS SLO | Who is on-call during dependency outages? |
| Choosing format by trend | No ADR/benchmarks | What are hard requirements and alternatives? |

### 34.1. Signals that an architecture review should stop

- Nobody can explain why opaque was chosen beyond "security".
- No AS introspection SLO/capacity exists.
- Revoke SLA and cache TTL contradict each other.
- AS unavailability causes fail-open.
- RS skips audience checks.
- Client/RS manually decodes opaque strings.
- Introspection caller secrets are hardcoded.
- No no-token-leak telemetry tests exist.
- No owner or rollback plan exists.

## 35. Final decision checklist

### 35.1. Justification

- [ ] Concrete requirement exists for centralized active state/revocation freshness or claims minimization.
- [ ] Requirement cannot be met more simply via minimal JWTs, short lifetimes, denylists, or events.
- [ ] Threat model and residual risks are documented.
- [ ] Opaque provides measurable benefits.

### 35.2. Cost and operability

- [ ] AS has HA/capacity/SLOs.
- [ ] Introspection latency fits the request budget.
- [ ] Network/TLS/caller authentication are protected.
- [ ] Cache/revoke lag is approved by the risk owner.
- [ ] Multi-service fan-out is accounted for.
- [ ] Owners/on-call/DR are clear.

### 35.3. Security

- [ ] High-entropy tokens.
- [ ] `active` + audience + `exp` + token class.
- [ ] Exact scope and domain authorization.
- [ ] Tenant/ownership.
- [ ] Caller auth/least privilege.
- [ ] No fail-open.
- [ ] Safe telemetry.
- [ ] Sender proofs if needed.

### 35.4. Evidence

- [ ] JWT/opaque benchmarks under identical policies.
- [ ] AS load/cold cache/unique-token sprays.
- [ ] Revoke lag tests.
- [ ] AS outage/timeout/TLS/429/5xx tests.
- [ ] Wrong audience/scope/tenant tests.
- [ ] Cache hard TTL and key isolation tests.
- [ ] Rollback and incident runbooks.
- [ ] ADR documenting alternatives and review date.

## 36. Self-check questions

1. What is the "using opaque tokens without justification" anti-pattern?
2. Why are opaque tokens not automatically safer than JWTs?
3. Are opaque tokens encrypted JWTs?
4. Does Base64URL encoding hide claims?
5. Does RFC 7662 `active=true` prove the right audience?
6. Why should Clients treat JWT access tokens as opaque too?
7. When is centralized revocation a valid reason to pick opaque?
8. Why does caching reduce revocation freshness?
9. How does a hard TTL differ from a sliding TTL?
10. Can local JWT verification know immediately when a token is revoked?
11. Which options support revoking JWTs?
12. Why does AS token issuance QPS not represent introspection capacity?
13. How do you calculate aggregate introspection QPS across multiple RSs?
14. How does token spraying impact the AS?
15. Why can offline edge operations be ill-suited to opaque tokens?
16. Do opaque tokens need high entropy?
17. What risks can UUID/timestamp tokens create?
18. Why must the introspection endpoint authenticate RS callers?
19. How does RS->AS mTLS differ from mTLS-bound access tokens?
20. How does `active=false` differ from an AS timeout?
21. Why should `401 invalid_token` not be returned when the AS is unavailable?
22. How does scope differ from audience?
23. Why does an active token with right `aud` still need domain authorization?
24. How can cache keys by `sub` cause privilege bleed?
25. Why should you not mechanically introspect every microservice?
26. When are minimal JWTs sufficient?
27. When does a hybrid token architecture make sense?
28. Why is JWE a different decision from opaque tokens?
29. Which metrics should be benchmarked before deciding?
30. What must a token-format decision ADR record?
31. When is no-cache validation necessary?
32. How must AS outages past cache expiry be handled?
33. Why should health probes not generate unbounded introspection load?
34. Why can logging introspection responses break privacy goals?
35. Which conditions should halt an architecture review?

## 37. Practical exercises

### 37.1. Exercise 1 — Critiquing an opaque decision

A team proposes opaque tokens because JWTs can be decoded. The current AS handles 80 token issuance requests/second, has no introspection SLO, and lacks rate limits. Write a review listing questions, risks, and release blockers. Propose a minimal alternative.

### 37.2. Exercise 2 — Calculating introspection capacity

A platform has 3 RSs:
- Orders: 1,000 auth requests/s, 90% cache hit.
- Inventory: 600 auth requests/s, 80% cache hit.
- Billing: 200 auth requests/s, no cache for high-risk actions.

Estimate AS QPS using the formula in the lesson, then add a scenario with 1 retry for 10% transient failures. State the limitations of the estimate and how to load-test unique-token bursts.

### 37.3. Exercise 3 — Checking revocation budgets

The AS revokes a token at t=0. Positive cache TTL is 30s, while the revocation requirement is 5s. Prove the configuration fails. Propose hard TTL/invalidation/no-cache for high-risk routes and a corresponding capacity plan.

### 37.4. Exercise 4 — Choices for offline edge

A gateway needs offline read-only operation for up to 10 minutes, while payment writes must stop when fresh permissions cannot be verified. Design a hybrid policy, token lifetimes, issuers/audiences, and degraded behavior. Specify risk acceptance and tests.

### 37.5. Exercise 5 — Finding token confusion

An RS checks `active=true` yet omits `aud`. Build a token fixture with `active=true`, `aud=payments-api`, `scope=orders:read`. Write a test proving `orders-api` rejects it. Add tests for tenant mismatch and insufficient scope.

### 37.6. Exercise 6 — Reviewing telemetry

An APM trace is capturing the `Authorization` header and full introspection responses. Write a remediation plan: stop capture, restrict access, assess credentials, purge along data lineage, synthetic canary tests, and regression gates.

### 37.7. Exercise 7 — Token selection ADR

Compare opaque, minimal JWT, JWT + denylist/events, and hybrid for a system with 5 Resource Servers, p99 under 100ms, a 3-second revocation requirement, and a multi-region AS. State hard constraints, residual risks, costs, and no-go conditions.

## 38. Conclusion and References

**Opaque access tokens are an architectural tool, not a security badge.** Choose opaque with justification when centralized active state, revocation freshness, or reduced claims disclosure yield measured benefits and the AS has capacity to serve introspection safely. If the system requires offline verification, low latency, the AS lacks HA, or revocation can be met with short-lived JWTs, opaque tokens can add dependencies and operational burden without corresponding risk reduction.

Good decisions require threat models, comparison with alternatives, audience/scope/domain controls, AS capacity/SLOs, hard cache TTLs, revocation lag, timeout/fail-closed semantics, secret management, telemetry hygiene, benchmarks, and ADRs. **Never pick a token format merely because it looks unreadable; pick it because it solves the right requirements and is proven by tests/metrics.**

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, scopes and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling and error semantics.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token semantics.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): signed JWT/JWS structure.
- [RFC 7516 — JSON Web Encryption](https://www.rfc-editor.org/rfc/rfc7516): encrypted JOSE messages.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key distribution.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection response.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): caller mTLS and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [Spring Security — Servlet Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT local validation.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and least privilege.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoid sensitive credential logging.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization and API risks.

**Scope note:** Spring Boot examples, code, TTLs, QPS, and scenarios in this lesson explain trade-offs, not production defaults. Final decisions must rely on your actual system's threat model, AS–RS contract, SLOs, revocation budgets, and benchmarks. This lesson was written in **STEP 4**; specialized Content QA/refactoring in STEP 6 has not been performed.
