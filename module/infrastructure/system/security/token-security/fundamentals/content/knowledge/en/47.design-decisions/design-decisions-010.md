# Choosing gateway enforcement vs. service enforcement

## 1. Context and objectives

In an API system, access tokens can pass through an API gateway before reaching multiple backend services. The design question is which layer is responsible for verifying tokens and enforcing access permissions: the gateway, each individual service, or a combination of both. This decision directly impacts trust boundaries, direct access to services, latency, policy consistency, and blast radius when a component is compromised.

**Gateway enforcement** places some or most authentication and authorization checks at the gateway before requests enter the backend. **Service enforcement** requires each service to verify tokens itself and make permission decisions for the resources it owns. In practice, systems often need multiple enforcement points (Policy Enforcement Point — PEP), while policies can be managed centrally or distributed from a Policy Decision Point (PDP).

Within **Security Token Security Fundamentals**, this decision must consider JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, issuers, audiences, scopes, tenant contexts, revocation, and replay prevention together. You cannot decide merely based on whether the gateway can decode a JWT or whether a service can read user headers. You must clearly determine which components are trusted, which APIs might be called directly, and which permissions only the service has enough data to decide.

After this lesson, learners can:

- Distinguish authentication, authorization, PEP, and PDP.
- Compare gateway enforcement, service enforcement, and hybrid enforcement models.
- Identify the threat model when requests pass through a gateway to services.
- Properly design forwarding of access tokens, identity contexts, and audiences.
- Choose where to enforce coarse-grained policies and fine-grained business policies.
- Make architectural decisions based on risk, latency, operability, and ownership.
- Write a decision record along with a test matrix for the chosen model.

## 2. Concepts to align on

### 2.1. Authentication and authorization

**Authentication** determines who the caller is or which issuer issued the token. With JWTs, the resource server can verify the signature and claims. With opaque tokens, the resource server usually queries the authorization server via introspection or uses an equivalent state mechanism.

**Authorization** decides whether the caller is permitted to perform an action on a specific resource. A valid token does not mean every request is permitted. The decision can depend on scope, role, tenant, ownership, resource state, relationships between objects, and business policies.

For example: a valid token with scope `documents:read` proves the caller was granted permission to read a category of resources. The Documents Service still needs to check which tenant the document belongs to, whether the user has access to that specific document, and whether the document is in a readable state.

### 2.2. PEP and PDP

- **Policy Enforcement Point (PEP):** the component that intercepts requests, gathers necessary context, and enforces the allow/deny decision. Both gateways and services can act as PEPs.
- **Policy Decision Point (PDP):** the component that evaluates policies based on subject, action, resource, and environment, and returns a decision. The PDP can be a central policy engine or logic embedded inside the service.
- **Policy Administration Point (PAP):** where policies are administered, approved, and distributed if the architecture separates this role.

A remote PDP is not mandatory. What matters is identifying where policies are defined, where decisions are computed, and where requests are blocked. If the gateway and service maintain two different policy sets, clearly specify which policy holds authority for each type of decision.

### 2.3. Gateway and service

**API gateway** is the API entry point typically handling routing, TLS termination, rate limiting, WAF, request normalization, authentication, and partial authorization. A gateway can serve multiple API groups and multiple backends.

**Service** is the component that owns business logic and data. The service understands resource structure, tenants, object states, and detailed business rules. Services can be called from gateways, message consumers, batch jobs, other services, or internal flows.

## 3. Trust boundaries and questions before choosing

Before deciding, map the actual request paths and identify every entry point to the service:

```mermaid
flowchart LR
    C[Browser / Mobile / Partner] --> G[API Gateway - PEP]
    G --> S1[Orders Service]
    G --> S2[Documents Service]
    S1 --> S2
    M[Message Consumer / Batch] --> S1
    I[Internal Service] --> S2
    S1 --> D1[(Orders Data)]
    S2 --> D2[(Documents Data)]
```

Answer these questions:

1. Can the service be accessed from the Internet, internal networks, service mesh, jobs, or consumers?
2. Can the gateway be bypassed via internal DNS, load balancers, service ports, debug endpoints, or admin paths?
3. Who owns each service's data and business policies?
4. Is the token's audience intended for the gateway, backend services, or both?
5. Does the gateway possess sufficient data to decide permissions per object and tenant?
6. Can the service be called by workloads that lack a browser/user token?
7. When the issuer, JWKS, or introspection endpoint fails, how will each layer behave?
8. Is there an audit requirement identifying which service allowed or denied an action?

If all entry paths to a service have not been identified, you cannot conclude the gateway is the sole enforcement boundary. A service is only protected by a gateway when all paths to the service truly go through the gateway and the backend cannot be called via an unintended path.

## 4. Model A — Gateway enforcement

In this model, the gateway verifies access tokens and enforces shared policies before forwarding requests to backends. Services can receive gateway-authenticated requests and consume established identity context over a trusted internal protocol.

### 4.1. Processing flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway / PEP
    participant A as Authorization Server
    participant S as Backend Service
    C->>G: API request + access token
    G->>G: Parse and validate token
    opt Opaque token or state check needed
        G->>A: Introspection / token status
        A-->>G: active + metadata
    end
    G->>G: Check issuer, audience, expiry, scope, and route policy
    alt Invalid / insufficient permissions
        G-->>C: 401 or 403
    else Permitted past gateway
        G->>S: Forward request + trusted identity context
        S->>S: Execute business logic
        S-->>G: Response
        G-->>C: Response
    end
```

The gateway can verify JWT signatures, `iss`, `aud`, `exp`, `nbf`, token type, and scope; or call introspection for opaque tokens. The gateway then enforces policies at the route, API product, client, permission group, or quota level.

### 4.2. Advantages

- Single common configuration point for TLS, authentication, rate limiting, and coarse-grained policies.
- Reduces duplication of issuer, JWKS, introspection, and algorithm configuration across many services.
- Can reject requests early before backends consume resources.
- Easy to enforce uniform policies for public and partner APIs.
- Provides a central place to measure invalid token rates, blocked requests, and traffic per client.

### 4.3. Limitations and risks

- The gateway can become a central point of failure and an overly privileged component.
- If a service can be called directly, an attacker can bypass gateway policies.
- Gateways typically lack complete information to check object-level authorization, tenant membership, or business state.
- If backends trust headers like `X-User`, `X-Role`, or `X-Tenant` without authenticating the sender, clients can spoof identity context.
- Gateway policies may not cover message consumers, scheduled jobs, internal RPCs, or service-to-service calls.
- Gateways can create a false sense that tokens are fully verified even when only route-level scopes were checked.

### 4.4. When is it suitable?

Gateway enforcement fits when uniform edge controls are needed, backends genuinely accept traffic only from the gateway, decisions are primarily coarse-grained, and services still govern core business logic. A gateway-only model should only be used when it is proven that all backend entry paths are protected, identity context is authenticated, and bypass risks are acceptable.

## 5. Model B — Service enforcement

In this model, each service acts as a resource server/PEP and independently verifies tokens or identity assertions issued for it. The gateway may still handle routing, WAF, and rate limiting, but the service does not rely solely on the gateway having authenticated the request.

### 5.1. Processing flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant S as Resource Service / PEP
    participant A as Authorization Server
    C->>G: API request + access token
    G->>G: Routing, TLS, rate limit
    G->>S: Forward token per audience/policy
    S->>S: Validate signature or token profile
    opt Opaque token
        S->>A: Introspection
        A-->>S: active + metadata
    end
    S->>S: Validate claims and business authorization
    alt Deny
        S-->>G: 401 or 403
        G-->>C: Error response
    else Allow
        S->>S: Execute business logic
        S-->>G: Response
        G-->>C: Response
    end
```

Each service configures its own trust: allowed issuers, the service's audience, algorithms, JWKS/introspection, clock skew, token type, scope, and business policies. The service checks resource permissions before executing side effects.

### 5.2. Advantages

- Services protect data and business logic right where they are owned.
- Supports object-level, tenant-level, and relationship-based authorization.
- Internal calls, message consumers, or direct service calls can apply the same policies if identity context is properly propagated.
- Reduces dependence on the gateway as a single point of trust.
- Services can require dedicated audiences and scopes, limiting token misuse across APIs.

### 5.3. Limitations and risks

- Configuration of issuers, JWKS, introspection, key caches, and token validators can be duplicated.
- Services may implement inconsistent policies or run different library versions.
- Increases CPU/network cost, especially when multiple services introspect the same opaque token.
- Changing trust policies, algorithms, or issuers may require rolling out across many services.
- If each service writes its own token parsing/validation logic, inconsistent security bugs easily emerge.

### 5.4. When is it suitable?

Service enforcement fits when backends can be invoked through multiple channels, each service owns distinct business policies, data is highly sensitive, or the system follows a zero-trust architecture. This model is especially critical for internal APIs with object-level authorization and service-to-service calls.

## 6. Model C — Hybrid enforcement

Hybrid places controls at both the gateway and services. The gateway enforces common policies at the edge; services continue verifying tokens/identity and enforcing business permissions on resources.

```mermaid
flowchart TD
    C[Client] --> G[Gateway PEP]
    G -->|Coarse-grained: issuer, token, route, rate| S[Service PEP]
    S -->|Fine-grained: object, tenant, ownership, state| P[PDP / Policy logic]
    P --> D[(Service-owned data)]
    S --> R[Response]
    R --> G
    G --> C
```

### 6.1. Division of responsibilities

| Control | Gateway | Service |
| --- | --- | --- |
| TLS termination, WAF, request size | Primary | May require mTLS from gateway to backend. |
| Edge access token verification | Common | Still verifies matching token or trust assertion. |
| Issuer/audience/token type | Checks token used at edge | Checks audience and profile intended for the service. |
| Rate limiting by client/IP/API | Primary | Can add business quotas. |
| Route-level scope | Can reject early | Re-checks exact permissions needed for the action. |
| Object-level authorization | Should not be sole enforcer | Primarily enforced by the service owning the resource. |
| Tenant isolation | Can check basic tenant claim | Verifies tenant membership and that resource belongs to tenant. |
| Service-to-service identity | Checks ingress | Verifies workload identity or service-targeted token. |
| Auditing business decisions | Logs edge decisions | Records decisions on resources and side effects. |

### 6.2. Why is hybrid usually a strong default?

The gateway filters out invalid traffic and standardizes common controls. The service remains the final authority over the data and actions it owns. When the gateway is misconfigured or an alternate internal call path exists, the service can still reject invalid tokens or unauthorized actions.

Hybrid does not mean duplicating every policy in two places. Draw a clean boundary: the gateway handles coarse-grained controls; the service handles fine-grained authorization. If both decide the same business permission using different data, outcomes can conflict and become hard to debug.

## 7. Designing tokens and identity context when forwarding

This is frequently overlooked when choosing enforcement. The gateway verifying a token does not mean it can send arbitrary identity data downstream.

### 7.1. Forwarding the original access token

Only forward the original access token when the token was issued for an audience matching the receiving service. If the token's `aud` is only for the gateway, backend services should not accept it as a token meant for them. If multiple services accept an overly broad audience, token exposure at one service widens the accessible surface.

Rules:

- Never forward ID tokens or refresh tokens to resource servers.
- Never forward bearer tokens to services outside the intended audience/resource.
- Never turn a client token into a service-to-service credential without proper bindings.
- Use TLS, and consider mTLS between the gateway and backends.
- Services still check `iss`, `aud`, expiry, token type, signature, and scope per their policies.

### 7.2. Token exchange / on-behalf-of

When a gateway or backend needs to call another service with user-delegated permissions, consider OAuth 2.0 Token Exchange (RFC 8693) or an equivalent delegation mechanism. The authorization server can mint a new token with audience/resource and scope restricted to the downstream service.

Example:

```text
Client access token (aud = api-gateway)
             |
             v
Gateway verifies token and determines Documents API call is needed
             |
             v
Token exchange / delegation at Authorization Server
             |
             v
Downstream token (aud = documents-api, scope = documents:read)
             |
             v
Documents Service verifies token and checks document permissions
```

Token exchange does not automatically grant additional permissions. The AS must enforce delegation policies, limit audience/scope, and preserve actor/subject relationships per the profile used. Services must understand whether a token represents a user or a workload, and must not confuse `act`/actor context with the user subject.

### 7.3. Forwarding identity context via headers

Some gateway architectures forward `X-Authenticated-User`, `X-User-Id`, `X-Roles`, or `X-Tenant-Id`. This data can be spoofed if a service receives requests directly from clients or untrusted workloads.

If using identity headers:

1. The gateway must strip any same-named headers sent by the client before generating internal values.
2. Backends only accept requests through the gateway or channels with workload authentication such as mTLS/service identity.
3. Network policies/firewalls/service meshes must block unauthorized bypass paths.
4. Services must verify the gateway's identity or the signature of the assertion/context by design.
5. Headers carry only necessary data; do not pass all JWT claims by default.
6. Tenant and resource authorization are still checked by the service against authoritative data.

Never use a plain header like `X-User-Role: admin` as proof of authorization if the sender is unauthenticated. If identity context is signed, you must manage keys, audiences, expiry, replay protection, and rotation just like any other security assertion.

## 8. JWT, opaque tokens, and where validation happens

### 8.1. JWT access tokens

A gateway or service verifying JWTs must check at minimum:

- Signature using a key from a trusted issuer and an allowlisted algorithm.
- `iss` matches configured issuer.
- `aud` includes the resource server handling the request.
- `exp` is unexpired and `nbf` is effective; clock skew is bounded.
- Token type/profile matches API access tokens.
- Scope/roles and claims required for authorization.

Decoding a JWT is not validating a JWT. Never grant authentication merely because headers/payload parse cleanly. Never fetch arbitrary `jku` or `x5u` URLs from a token to establish new trust.

### 8.2. Opaque access tokens

Opaque tokens usually require introspection. If both the gateway and services call introspection, one request can trigger multiple round trips to the AS. This can be optimized with safe caching, provided TTL stays within expiry and revocation SLAs.

Options:

- Gateway introspects and services also introspect: stronger independent defense, higher load/latency.
- Gateway introspects, and services receive a signed internal assertion with service-specific audience: avoids repeated introspection while adding trust assertion management responsibilities.
- Services introspect directly: services have access to the AS and decide token state themselves.

Caching must never turn an introspection error into `active=true`. When the AS is unavailable, decisions must follow the defined fail-closed policy; cache exceptions are permitted only within explicit, auditable bounds.

### 8.3. Revocation and key rotation

With self-verified JWTs, resource servers may not know a token was revoked before `exp` without a denylist, introspection, session version, or equivalent mechanism. The gateway checking revocation does not protect a backend if the backend accepts tokens independently without updated state.

With opaque tokens, introspection usually reflects active state at the AS. When caching across multiple layers, measure and control propagation latency. During JWKS key rotation, both the gateway and services must update key sets under the overlap policy; do not assume one layer updating means the other layer updated too.

## 9. Coarse-grained vs. fine-grained authorization

A useful division of responsibilities:

| Decision | Example | Suitable place |
| --- | --- | --- |
| Edge/client admission | Is client registered? Is token valid? Is API product permitted? | Gateway and/or service. |
| Route-level permission | Does token have scope `orders:read` to call order-read routes? | Gateway can reject early; service still checks the specific action. |
| Object-level permission | May User A read document 123? | Service owning the document. |
| Tenant isolation | Does document belong to the verified context's tenant? | Service/data access layer. |
| State transition | Can a shipped order be canceled? | Business service. |
| Delegation | May Service A call Service B on behalf of the user? | Authorization server/token exchange and receiving service. |
| Workload permission | Is the batch worker allowed to run the job? | Service verifying workload identity or service token. |

If the gateway queries business databases to decide object ownership, the gateway is absorbing service logic and coupling. This usually makes policies hard to maintain and risks data inconsistency. Let services own decisions that depend on internal data.

## 10. Decision matrix

Evaluate these factors per API domain; you do not have to pick a single model across the entire system.

| Criterion | Gateway enforcement | Service enforcement | Hybrid |
| --- | --- | --- | --- |
| Strictly controlled single entry point | Suitable | Not required | Suitable |
| Service has direct/internal call paths | Risky without other controls | Suitable | Suitable |
| Permissions depend on object/tenant/business state | Gateway lacks sufficient context | Suitable | Best fit when gateway filters early and service makes final decision. |
| Many services and many issuers | Easy to centralize config | Requires standardizing libraries/policies | Centralize shared trust; services keep dedicated audiences/policies. |
| Opaque token introspection latency | Once at gateway | Each service may call separately | Requires cache/assertion/delegation to avoid redundant round trips. |
| Service-to-service and background jobs | Not naturally covered by gateway | Suitable | Suitable with per-workload identities. |
| Independence when gateway fails/misconfigured | Backend may lack defense layer | Service can still defend itself | Service retains core enforcement. |
| Policy complexity | Fewer enforcement points, though gateway risks business bloat. | Many deployment points requiring governance. | Requires clear responsibility boundaries. |

### 10.1. Choosing by risk level

**Gateway-only** can be considered for simple APIs, low-sensitivity data, zero bypass paths, and no object-level decisions. Must have proof of network isolation, header sanitization, and reliable identity propagation.

**Service-only** can suit internal services called through multiple channels, with standardized resource server middleware, where the gateway is not the primary security boundary. The gateway should still handle edge controls like WAF/rate limiting when needed.

**Hybrid** usually fits API platforms with multiple services, diverse caller types, and business data needing protection. The gateway enforces shared policies; services verify tokens/audiences and make final resource permission decisions.

### 10.2. Example scoring rubric

The architecture team can score each criterion from 1 to 5 according to organizational weights. For example: data sensitivity 25%, bypass likelihood 20%, object/tenant authorization needs 20%, caller diversity 15%, introspection latency/cost 10%, policy operational capacity 10%. Scores do not replace threat modeling; a single critical risk criterion can disqualify gateway-only despite a high total score.

## 11. Implementation example with Spring Security

### 11.1. Service verifying JWT itself

A Spring Security resource server can configure issuer and audience to verify tokens at the service. Illustrative configuration example, to be adjusted for your Spring Security version and token profile:

```java
@Bean
JwtDecoder jwtDecoder() {
    NimbusJwtDecoder decoder = JwtDecoders
            .fromIssuerLocation("https://issuer.example.test");

    OAuth2TokenValidator<Jwt> issuerValidator =
            JwtValidators.createDefaultWithIssuer("https://issuer.example.test");

    OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains("documents-api")
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                            new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            issuerValidator, audienceValidator));
    return decoder;
}
```

This snippet illustrates only issuer/audience validation. Real configurations also need algorithm/key-type allowlists, token type/profile checks, scope mapping, clock skew, and matching policies. Never use a default decoder without audience verification if the API requires a dedicated audience.

### 11.2. Gateway filtering scope on routes

The gateway can check scopes to reject unsuitable requests early. However, scope checks at the gateway do not replace the service checking permissions on objects. For example, `documents:read` only indicates the token was granted general document-reading permission; the service must still verify document ID and tenant.

### 11.3. Service using opaque tokens

With Spring Security Resource Server Opaque Token, the service can configure an introspection URI and client credentials to verify tokens. Introspection secrets must be stored in a secret manager, and the service should only be granted introspection permissions per policy. If the gateway also introspects, evaluate cost and consistency before enabling multi-layer caching.

Never use `@WithMockUser` or mock `JwtDecoder` to claim real JWT signature/introspection verification was tested. Those helpers are useful for testing authorization rules, yet integration tests passing through the filter chain with real test tokens/AS are needed to verify security boundaries.

## 12. Operations and availability

### 12.1. Latency and caching

If both the gateway and services introspect opaque tokens, latency can multiply with the number of layers. Consider:

- Caching introspection at an authoritative layer and issuing short-lived identity assertions downstream.
- Token exchange to issue service-specific audiences/scopes.
- Limiting concurrency, timeouts, and connection pools.
- Keeping cache TTL within expiry and revocation SLAs.
- Measuring remote introspection latency, cache hit/miss rates, and end-to-end request latency separately.

Never share unbounded active caches across services because doing so delays detection of revoked tokens. If using a shared cache, control access permissions, keying, TTL, tenant separation, and invalidation.

### 12.2. Fail-closed and dependency outages

When JWKS or introspection endpoints fail, the gateway and services need consistent policies. Never turn timeouts into authentication success. Some systems can continue using validly cached public keys to verify JWTs; that differs from skipping signatures. For opaque tokens, without a reliable active result, default to rejecting requests or applying a bounded, approved cache policy.

### 12.3. Policy drift

When policies live at both the gateway and services, manage versioning and ownership:

- Maintain a shared schema for issuer, audience, scope, and claim mappings.
- Maintain a shared library or middleware so services do not roll their own validators.
- Maintain shared policy tests and gateway-service contract tests.
- Monitor active policy versions and key sets.
- Roll out policy changes observably with safe rollback capability.

## 13. Anti-patterns to avoid

- **Gateway verifies once and backend trusts all headers:** headers can be spoofed if bypass paths exist or the gateway fails to strip client-sent headers.
- **Checking only whether JWT parses:** parsing does not verify signature, issuer, audience, or expiry.
- **One audience for all APIs:** tokens leaked at one service can be used at another.
- **Forwarding refresh tokens to backends:** refresh tokens should only go to the authorization server/token endpoint per protocol.
- **Using ID tokens to call APIs:** ID tokens are for OIDC clients, not substitutes for access tokens.
- **Gateway deciding object ownership:** gateways usually do not own object data and policies.
- **Services opening internal ports without caller authentication:** an internal network is not automatically a trust boundary.
- **Each service configuring arbitrary algorithms:** creates inconsistency and algorithm confusion vulnerabilities.
- **Unbounded active caching:** revoked tokens can remain accepted.
- **Using mock authentication to prove token validation:** tests bypass actual cryptographic or introspection steps.
- **Gateway and services applying conflicting policies without ownership:** produces inconsistent outcomes and difficult troubleshooting.

## 14. Architecture decision workflow

A decision record should document:

1. **Context:** request path diagram, callers, services, data owners, and potential bypass paths.
2. **Security requirements:** token types, issuers, audiences, scopes, revocation SLA, tenant/object policies, and auditing.
3. **Options:** gateway-only, service-only, hybrid; state clearly where PEP/PDP reside.
4. **Threat analysis:** token theft, replay, forged headers, direct service access, confused deputy, and issuer/JWKS outages.
5. **Decision:** chosen model per API domain and rationale.
6. **Consequences:** latency, cost, ownership, policy drift, operations, and migration.
7. **Controls:** network isolation, mTLS, token exchange, audience, caching, key rotation, and logging.
8. **Validation:** integration tests, penetration tests, bypass tests, negative authorization tests, and DR tests.
9. **Review triggers:** adding new callers, opening direct service access, changing issuers, adding tenant models, or changing token profiles.

Decision example:

```text
Decision: Hybrid enforcement

Gateway:
- Validate external token profile at edge.
- Apply WAF, rate limit, client admission and route-level scope checks.
- Remove client-supplied identity headers.

Service:
- Accept traffic only from authenticated workloads/gateway paths.
- Validate service-specific audience and token profile.
- Enforce object ownership, tenant isolation and business permissions.
- Record authorization outcome for sensitive operations.

Delegation:
- Use audience-restricted downstream token when a service calls another service
  on behalf of a user.
```

## 15. Architecture test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| ENF-01 | Valid token calls API through gateway. | Gateway and service accept per respective policies. |
| ENF-02 | Token with invalid signature. | Rejected at verification layer; business logic does not run. |
| ENF-03 | Untrusted issuer. | Request rejected. |
| ENF-04 | Gateway-only audience token calling service directly. | Service rejects. |
| ENF-05 | Token missing route scope. | Gateway can reject early; service also disallows the action. |
| ENF-06 | Token has general scope, but user does not own object. | Service denies object-level authorization. |
| ENF-07 | Client-supplied tenant header differs from tenant claim/context. | Gateway strips forged header; service verifies tenant from trusted source and denies cross-tenant access. |
| ENF-08 | Calling service via internal IP/port bypassing gateway. | Network policy blocks or service verifies token/identity itself and denies if invalid. |
| ENF-09 | Sending `X-User-Role: admin` directly to service. | Forged header creates neither authentication nor authorization. |
| ENF-10 | Gateway verified token, but backend receives tampered header. | Service verifies context source or token; request rejected. |
| ENF-11 | ID token sent to API. | Resource server rejects if not an appropriate access token. |
| ENF-12 | Refresh token forwarded to backend API. | Design blocks; refresh tokens go only to token endpoint. |
| ENF-13 | Inactive opaque token. | False introspection result leads to rejection. |
| ENF-14 | Introspection timeout. | Do not fail open; apply explicit cache/fail-closed policy. |
| ENF-15 | Token revoked while active cache still exists. | Detected within revocation SLA bounds. |
| ENF-16 | JWKS key rotation. | Both gateway and service verify tokens during overlap; old key retires on schedule. |
| ENF-17 | Service A calls Service B on behalf of user. | Uses appropriate token/audience/delegation; Service B checks actor and subject. |
| ENF-18 | Background job calls service. | Verifies workload identity/service token; never spoofs arbitrary users. |
| ENF-19 | Gateway outage or bypass path emerges. | Service retains core enforcement per chosen architecture. |
| ENF-20 | Policy versions differ between gateway and service. | Contract/policy tests detect drift; final decision follows designated owner. |
| ENF-21 | Mock user in unit test. | Not counted as proof of real signature/introspection verification. |
| ENF-22 | Auditing sensitive actions. | Decision recorded at service without storing raw tokens. |

Bypass tests must run from networks and identities equivalent to real attackers: public ingress, private subnets, service mesh, node ports, debug ports, and internal workloads. Testing routing at the gateway alone does not prove services cannot be called directly.

## 16. Pre-finalization checklist

- [ ] Enumerated all callers and access paths to services.
- [ ] Identified PEP, PDP, and policy owner for each decision.
- [ ] Gateway enforces token/route policies suited to edge duties.
- [ ] Services protect the data and business actions they own.
- [ ] `iss`, `aud`, `exp`, `nbf`, token type, and algorithms are properly verified.
- [ ] Access tokens are forwarded only to matching audiences; ID/refresh tokens are not used as access tokens.
- [ ] Client-supplied identity headers are stripped; gateway-to-service channels are authenticated.
- [ ] Object-level and tenant-level authorization execute where authoritative data resides.
- [ ] Service-to-service and background workloads have dedicated identities.
- [ ] Caching, introspection, revocation, and key rotation have clear SLAs.
- [ ] Fail-closed policies exist when issuer/JWKS/introspection experiences incidents.
- [ ] Integration tests and bypass tests cover both public and internal paths.
- [ ] Service-level auditing captures sensitive actions without logging raw tokens.
- [ ] An owner and process exist to manage policy drift.

**Takeaway:** The gateway is the right place to standardize and reject early at the edge. Services are the right place with sufficient context to protect data, tenants, and business actions. Choose gateway-only only when all backend entry paths are truly locked down and identity context is protected; for multi-service systems or object-level permissions, hybrid enforcement usually establishes clearer trust boundaries.

## Reference documents

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to pass and handle bearer access tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT, algorithm, issuer, and audience verification.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation and issuing tokens for other audiences/resources.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security practices.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): principle of never implicitly trusting based on network location.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): per-object authorization risks.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): verifying JWTs at resource servers.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection in Spring Security.
