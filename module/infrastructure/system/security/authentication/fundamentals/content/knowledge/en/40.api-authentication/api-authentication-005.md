# Gateway authentication — Authenticating requests at the API gateway

A mobile application calls APIs through an API gateway. The gateway terminates HTTPS, routes requests to backend services, and applies rate limits. If the gateway merely checks whether a request contains an `Authorization` header without verifying the token, any client can supply a forged string. If the gateway verifies the token but forwards client-sent `X-User` and `X-Role` headers untouched to the backend, an attacker can impersonate another user. If the backend is directly reachable from the Internet, an attacker can bypass the gateway altogether.

**Gateway authentication** is the verification of client, workload, or user identity at the API gateway before forwarding a request upstream. The gateway can validate API keys, OAuth access tokens, JWTs, opaque tokens, or client certificates, and then attach the verified identity to internal request context using a trustworthy mechanism.

The gateway is a critical enforcement point at the API boundary, yet gateway authentication does not replace all backend security decisions. The gateway can verify the caller and apply shared policies; the backend must still enforce object-level permissions, business state, tenant isolation, and specific actions. If the backend cannot trust the transport channel or metadata from the gateway, verified identity can be spoofed on the next hop.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson equips learners to design API gateway authentication, distinguish API keys from access tokens and mTLS, properly validate JWTs/opaque tokens, protect identity header propagation, establish gateway-to-upstream trust, handle multi-tenancy, manage caching/revocation, handle auth errors, and operate keys safely. The goal is a clear authentication boundary from client to API without weakening downstream service controls.

## 1. What is gateway authentication?

An API gateway typically sits in front of one or more API services. It may terminate TLS, verify credentials, route requests, enforce rate limits, write access logs, and forward traffic. Acting as an authentication enforcement point, the gateway must answer:

- Who is calling the API: a user, application, service, or workload?
- Is the authentication evidence valid and issued by a trusted issuer?
- Is the credential intended for this API?
- Is the credential still valid, unrevoked, and compliant with the required method?
- How will verified identity be propagated upstream?
- Can the backend verify the request truly came from a trusted gateway?

Gateway authentication is never simply "is a token present?". Every request must be validated against trust configuration and policy before acceptance.

### 1.1. Distinguishing authentication and authorization

| Activity | Question | Example |
| --- | --- | --- |
| Authentication | Who is the caller or which credential possession is proved? | Verify JWT, introspect opaque token, validate client certificate |
| Coarse-grained authorization | Is the caller permitted to call this API or endpoint group? | Scope `invoice.read`, role `billing-service` |
| Resource authorization | Is the caller permitted on this specific record/resource? | User A reads only invoices belonging to tenant A |
| Business policy | Is the action valid given the business state? | Disallow editing a locked invoice |

The gateway can handle authentication and coarse-grained authorization. The backend typically holds the data context and business rules needed for resource authorization. Never treat a valid token as proof that the caller may read every object.

### 1.2. The gateway is an enforcement point, not an identity source

The gateway verifies credentials issued by an identity provider, authorization server, CA, or other trusted authority. The gateway never turns client-asserted headers into trusted identity.

For example, a client sending `X-User-Id: admin` does not make the caller an admin. The gateway must strip client-supplied identity headers, verify the real credential, and generate internal metadata under a security contract. The backend trusts that metadata only when requests arrive over an authenticated gateway channel.

## 2. Trust boundaries and architecture

A typical architecture includes:

- **External client:** browser, mobile app, partner, or external service.
- **Edge/load balancer:** accepts connections, filters traffic, and forwards requests to the gateway.
- **API gateway:** verifies credentials, enforces shared policies, and routes traffic.
- **Identity provider / authorization server:** issues tokens, manages clients, and provides introspection/JWKS.
- **Upstream API:** executes business logic and enforces resource permissions.
- **Internal service mesh:** secures east-west communication between workloads.
- **Audit/monitoring:** records authentication outcomes, policy decisions, and request references.

~~~mermaid
flowchart LR
    C[External client] -->|HTTPS + credential| E[Edge / Load balancer]
    E --> G[API gateway]
    G <-->|JWKS / introspection| I[Authorization server]
    G -->|mTLS + trusted identity context| U[Upstream API]
    U --> D[(Business data)]
    G --> A[Audit / monitoring]
    U --> A
~~~

Required boundaries:

1. Clients are untrusted; every header, query, body, and credential must be validated.
2. The gateway trusts only configured issuers, CAs, JWKS endpoints, and introspection endpoints.
3. Upstreams trust identity metadata only from authenticated gateways, never identically named headers from arbitrary sources.
4. Network policies must prevent external clients from reaching upstreams directly when the gateway is the sole entry point.
5. Gateway-to-upstream requires TLS, typically mTLS in multi-workload or high-risk environments.
6. Every upstream still verifies resource and tenant permissions.

### 2.1. Prevent upstream bypass

If the gateway checks tokens while a backend service retains a separate public ingress, attackers can call the backend directly and bypass gateway policies. You must:

- Place upstreams on private networks or allow ingress exclusively from the gateway/service mesh.
- Use firewalls, security groups, Kubernetes `NetworkPolicy`, or equivalent controls.
- Authenticate the gateway at the upstream hop using mTLS or workload identity.
- Never treat an internal IP address as proof of authentication.
- Test direct paths, alternate hostnames, ports, and ingress controllers.

An architecture with a gateway that leaves backends publicly exposed lacks a clear authentication boundary.

## 3. Choosing authentication mechanisms at the gateway

No single mechanism fits every caller. Choose based on client type, assurance level, credential manageability, and delegation needs.

| Mechanism | Typical callers | Strengths | Limitations |
| --- | --- | --- | --- |
| API key | Partner integrations, simple services, or app identification | Easy to issue, distinguishes clients/projects | Usually a bearer secret; does not natively represent users or fine-grained scopes |
| OAuth 2.0 access token | User-facing apps, partners, service-to-service | Explicit scopes, audience, issuer, and lifetime | Requires issuer, token lifecycle, and validation management |
| JWT access token | APIs needing local verification | Signature/claims checked without per-request introspection | Immediate revocation is hard; bearer tokens remain stealable |
| Opaque access token | APIs requiring centralized state | Introspection reflects state changes rapidly | Depends on authorization server or cache |
| mTLS client certificate | Partners/services/workloads | Proves private key possession at TLS layer | Requires PKI, rotation, and identity mapping management |
| DPoP or sender-constrained token | Clients capable of holding private keys | Reduces standalone reuse of copied tokens | Gateway must validate proofs and replay state |

### 3.1. API keys

An API key usually identifies an application, project, or partner. It does not inherently authenticate end users. When keys are bearer secrets, anyone obtaining the key can use it within its granted permissions.

When using API keys:

- Generate with a CSPRNG and high entropy.
- Store hashes/HMACs or secure references server-side; avoid storing raw keys unnecessarily.
- Bind keys to client, tenant, environment, scope, and quota.
- Set expiry or rotation policies; support brief overlap during key transitions.
- Support revocation and track last-used timestamps.
- Transmit only over HTTPS in a dedicated header; never put keys in URLs.
- Never write raw keys to access logs, traces, or analytics.
- Never share a single key across multiple apps, developers, or environments.

API keys suit client identification and quota enforcement, but if an API needs user authentication, delegation, audiences, or assurance, use OAuth/OIDC or an appropriate alternative. Never treat an API key as a substitute user password.

### 3.2. OAuth 2.0 access tokens

The gateway may accept access tokens issued by an authorization server. For user-facing APIs, tokens represent user and client; for service-to-service, tokens represent workload/service principals.

The gateway must verify:

- Issuer matches trust configuration.
- Audience matches the target API or resource.
- Token is valid according to `exp` and `nbf`.
- Signature is valid if the token is a JWT.
- Scopes/roles satisfy endpoint policy.
- Client/tenant/subject fit the API.
- Sender binding if bound to a certificate or DPoP key.

Never accept an ID token in place of an access token simply because both are JWTs. ID tokens are issued for clients to verify login results; access tokens are issued for resource servers to authorize API access. Verify token type, audience, and profile per protocol.

### 3.3. JWT and opaque tokens

JWTs can be verified at the gateway using trusted public keys. Opaque tokens require introspection or state lookup. Both require verifying audience, expiry, scope, and caller status.

JWTs are typically unencrypted. Anyone holding the token can read its payload; avoid placing secrets or unnecessary PII in claims. A JWT signature protects token integrity/authenticity, not against replay or bearer theft.

## 4. Properly validating JWT access tokens

When the gateway receives a JWT, never merely decode the header/payload and trust claims. The gateway must verify the signature and all token profile conditions.

### 4.1. Required checks

1. Accept only algorithms in the issuer/client policy allowlist.
2. Fetch signing keys from the configured JWKS endpoint or trusted cache.
3. Use `kid` to select the right key; never fetch arbitrary URLs from token headers.
4. Verify the signature over the entire token.
5. Check `iss` matches allowed issuers.
6. Check `aud` matches this exact API/resource.
7. Check `exp`, `nbf`, and a small clock skew.
8. Check token type/profile so ID tokens, refresh tokens, or other JWTs are not confused.
9. Check scopes/roles, client, tenant, and subject against endpoint policy.
10. Check `cnf`/certificate/DPoP binding if the token is sender-constrained.

Reject `alg=none`, out-of-policy algorithms, and keys fetched from token-declared URLs. Do not share one overly broad validation rule across all JWT types in the system.

### 4.2. JWKS and key rotation

Authorization servers rotate signing keys. The gateway must:

- Cache JWKS with a reasonable TTL and support refresh when encountering a new `kid`.
- Fetch JWKS only from configured endpoints over TLS with valid trust chains.
- Implement timeouts, retries/backoff, and protection against request storms when many requests encounter a new key.
- Maintain overlap between old and new keys long enough for existing valid tokens to expire.
- Avoid removing old keys prematurely while valid tokens signed by them remain active.
- Maintain an emergency procedure to untrust compromised keys and reject corresponding tokens.

Do not let every request with an unknown `kid` trigger an unbounded JWKS fetch; attackers can DoS the issuer or gateway. Use single-flight coalescing, cooldowns, and refresh limits.

### 4.3. Claims and policy

| Claim | Role | Gateway considerations |
| --- | --- | --- |
| `iss` | Issuer | Exact allowlist |
| `sub` | Subject | Map to principal; never infer roles from string contents |
| `aud` | Intended resource | Verify API audience |
| `exp` / `nbf` | Validity period | Check against server clock |
| `scope` | OAuth permissions | Parse per profile; no substring matching |
| `client_id` / `azp` | Client | Bind to registration where applicable |
| `tenant` | Tenant/realm | Verify tenant is supported by the API |
| `jti` | Token identifier | Use for audit/denylist when stateful; does not prevent replay alone |
| `cnf` | Confirmation key | Verify corresponding proof-of-possession |

Never accept a tenant from a query parameter or header to override the verified tenant from the token or identity mapping. If a user belongs to multiple tenants, enforce an explicit tenant-selection policy and ensure the backend checks resource tenant ownership.

## 5. Opaque tokens and introspection

Opaque tokens contain no locally verifiable claims. The gateway sends the token to a configured introspection endpoint and receives fields such as `active`, `scope`, `client_id`, `sub`, `aud`, or expiry per profile.

The gateway must:

- Authenticate itself to the introspection endpoint.
- Call only trusted endpoints over TLS.
- Verify `active=true`.
- Verify audience, scope, client, subject, and tenant per policy.
- Enforce timeouts and concurrency limits.
- Never send tokens to client-chosen endpoints.
- Cache results keyed by token fingerprint within expiry/revocation policy bounds.

### 5.1. Introspection caching and revocation

Long caches reduce authorization server load but risk continuing to accept revoked tokens. Short caches speed up revocation visibility at the cost of higher latency and central dependency. Choose TTLs by risk:

- High-privilege tokens or sensitive operations: very short cache or frequent introspection.
- Low-risk read APIs: longer caching allowed within token expiry and policy bounds.
- Trigger cache invalidation on revocation events if supported by the architecture.
- When introspection is unavailable, never default to treating tokens as active.

Never cache using raw tokens in loggable keys. Use secure hashes/fingerprints so tokens never surface in cache diagnostics.

## 6. mTLS authentication at the gateway

mTLS requires both client and server to present certificates during the TLS handshake. The gateway can use client certificates to authenticate partners or workloads.

The gateway must verify:

- Certificate chain to a configured CA/trust bundle.
- Validity dates `notBefore`/`notAfter`.
- Appropriate Key Usage and Extended Key Usage for client authentication.
- SAN/URI/DNS identity mapped to a partner or workload principal.
- Certificate serial/fingerprint not revoked or denylisted.
- Trust domain/CA scope is not overly broad.

Validating the certificate chain alone is insufficient. A valid certificate for workload A does not grant permission to call every API or impersonate workload B.

### 6.1. TLS termination and client identity

Gateways typically terminate client TLS and open a separate TLS connection upstream. In that setup:

- The gateway verifies the client certificate on the outer leg.
- The gateway maps the certificate identity to a verified principal.
- The gateway establishes mTLS upstream using the gateway's own identity.
- The gateway passes the client principal via a protected, source-authenticated metadata channel.
- The backend accepts that metadata only from authorized gateway identities.

Never forward raw `X-Client-Cert` headers and trust them in the backend if clients can send the same header. If certificate identity must be passed, use gateway-overwritten internal headers, signed assertions, or a defined identity propagation protocol.

## 7. API keys, OAuth, and mTLS: choosing by use case

| Use case | Typically suitable mechanism | Notes |
| --- | --- | --- |
| Public API for user applications | OAuth/OIDC access tokens | User authentication occurs at IdP; gateway validates access tokens |
| Partner server-to-server | OAuth client credentials, mTLS, or both | Dedicated client identity, audience, and scope |
| Internal cluster workloads | Workload identity, mTLS/SPIFFE, or token exchange | Avoid shared static secrets |
| Simple project-quota API | API key plus supplementary policy | Never treat API keys as user identity |
| Financial/privileged API | Narrow-scope OAuth token, mTLS/DPoP, appropriate step-up | Defense in depth and auditing |
| Inbound webhooks | Signature + timestamp/event ID or mTLS | Replay protection and idempotent handling |

Mechanisms can be combined. For example, a gateway may require an access token and an mTLS client certificate: the token specifies subject/scope/audience, while the certificate proves possession of the bound private key. When combining, verify the binding between token and certificate rather than merely checking two independent credentials.

## 8. Propagating header identity upstream

After verifying the caller, the gateway often needs to pass identity to the backend. This is error-prone because HTTP headers are client-controlled unless sanitized.

### 8.1. Principles

1. Strip or overwrite any identity headers a client could forge, such as `X-Authenticated-User`, `X-User-Id`, `X-Roles`, `X-Tenant-Id`, `X-Client-Cert`.
2. Generate new metadata strictly from the verified principal and gateway policy mapping.
3. Protect gateway-to-upstream traffic with mTLS or a private network paired with workload identity.
4. Backends trust identity headers only when the connection is authenticated as coming from a valid gateway.
5. Disallow direct upstream access from untrusted clients.
6. Bound header contents, encoding, and role/scope counts to prevent header injection or request smuggling.
7. Avoid passing raw access tokens to every upstream unnecessarily.

Example internal metadata:

~~~http
X-Authenticated-Subject: user-opaque-482
X-Authenticated-Client: mobile-app-prod
X-Authenticated-Tenant: tenant-17
X-Authenticated-Scopes: invoice.read
X-Authentication-Method: oauth2
X-Authentication-Context: ctx-opaque-91
~~~

These header names are illustrative only. They are trustworthy only if the gateway always strips client values, writes verified values, protects the upstream leg, and the backend verifies the caller is the gateway. If a service receives requests from multiple gateways or services, enforce an explicit identity allowlist.

### 8.2. Propagating identity via internal tokens

Instead of discrete headers, the gateway can:

- Use token exchange to trade an external access token for an internal token scoped to the upstream audience.
- Issue short-lived signed identity assertions for upstreams.
- Use service mesh/workload identity to authenticate the gateway alongside signed or context-bound request metadata.

Internal tokens need explicit issuer, audience, subject, expiry, scope, and policy. Never sign JWTs with a shared secret known to every service; if any service can sign tokens, any compromised service can impersonate every principal.

### 8.3. Never forward tokens indiscriminately

An external access token whose audience is the gateway/API A should not automatically be forwarded to services B, C, and D. Forwarding expands the blast radius if a downstream service is compromised and can enable confused deputy attacks. Use token exchange or audience-specific credentials; forward the original token only when the protocol and trust model explicitly permit it.

## 9. Gateway-to-upstream authentication

Verifying the client at the edge addresses only the client-to-gateway leg. The gateway must also authenticate to the upstream so the backend knows requests come from an authorized gateway/workload.

Options:

- mTLS with a dedicated certificate for the gateway workload.
- Service mesh identity / SPIFFE SVID.
- OAuth client credentials token with the upstream's audience.
- Short-lived internal signed assertions with managed keys.

The backend should:

- Verify the gateway principal.
- Accept only permitted routes or client identities.
- Validate gateway-generated identity metadata per contract.
- Enforce resource and business-state authorization.
- Log both original caller and gateway actor for auditing.

If the gateway calls an upstream using a shared service account, the backend may see only the gateway without distinguishing end users. When user-level audit/authorization is needed, pass the verified subject via an integrity-protected mechanism, keeping user subject distinct from gateway/service actor.

## 10. Multi-tenancy and audience isolation

Multi-tenant gateways must prevent tokens or API keys belonging to tenant A from accessing tenant B's data.

Controls:

- Bind tokens/API keys explicitly to tenants or client registrations.
- Validate audience and issuer before routing.
- Never allow clients to select internal tenants via routes or upstream mappings.
- Validate token tenant against the target resource and route.
- Never cache authorization results keyed solely by subject across differing tenants/scopes.
- Never share API keys across tenants.
- Enforce object-level tenant authorization in the backend.
- Record consistent tenant references in logs/audits for investigation.

A request with a valid tenant A token targeting `/tenants/B/...` must be rejected unless the principal is authorized for tenant B. Never rely on client-sent route prefixes to establish tenant context.

## 11. Authentication errors and response contracts

The gateway must return consistent responses without leaking excessive details about tokens or accounts.

| Scenario | Typical response | Notes |
| --- | --- | --- |
| Missing credential on protected endpoint | 401 Unauthorized | May include appropriate `WWW-Authenticate` |
| Invalid token signature/format | 401 Unauthorized | Never disclose key or claim details |
| Expired token/invalid issuer | 401 Unauthorized | Client must refresh credentials or handle error |
| Valid token missing scope | 403 Forbidden | Authentication succeeded, authorization failed |
| Invalid/revoked API key | 401 Unauthorized | Never reveal whether key exists |
| Untrusted client certificate | TLS handshake failure or policy rejection | Never silently downgrade to password fallback |
| Introspection/issuer timeout | 503 Service Unavailable or policy error | Never treat dependency failures as valid tokens |
| Rate limit | 429 Too Many Requests | May include `Retry-After` |
| Upstream unavailable | 502/503 per gateway contract | Do not confuse with credential errors |

Never return stack traces, signing keys, full sensitive claims, complete introspection payloads, or detailed internal rejection logic. Distinguishing 401 from 403 tells clients whether credentials were rejected or permissions were insufficient.

### 11.1. CORS is not authentication

CORS is a browser policy determining which origin's JavaScript may read responses. CORS does not authenticate callers or block non-browser clients. Never substitute a CORS allowlist for token validation, mTLS, or authorization.

### 11.2. CSRF and cookie-based APIs

If browsers automatically send session cookies to the gateway, state-changing endpoints require appropriate CSRF protections. Bearer tokens attached to the `Authorization` header by JavaScript carry a different CSRF profile but still face XSS/token theft risks. Never treat `SameSite` cookies as the sole control across all flows.

## 12. Rate limiting, abuse controls, and pre-authentication

Gateways can apply rate limits before and after authentication:

- Pre-authentication: throttle by network source, connection, request size, and endpoint to protect resources.
- Post-authentication: throttle by client, subject, tenant, scope, route, or operation.
- For token issuance, recovery, or introspection endpoints: apply dedicated policies to prevent enumeration, brute force, and DoS.

Do not rate-limit solely by IP because NAT, proxies, and mobile carriers group many legitimate users. Nor solely by subject because attackers can spray across many accounts. Combine multiple dimensions and baselines.

Rate limiting does not replace authentication. A request below the rate limit still needs valid credentials if the endpoint requires them.

## 13. Caching, availability, and fail-closed behavior

Gateways can cache JWKS, introspection results, API key metadata, and policies to reduce latency. Caches must reflect risk:

- JWKS caches only from trusted issuers, with refresh and rotation overlap.
- Introspection caches never exceed token expiry and must satisfy revocation SLAs.
- API key metadata caches must invalidate upon key revocation.
- Authorization caches must key on tenant, audience, scope, and necessary resource context.
- Cache keys must never expose raw tokens or secrets in diagnostics.
- Use single-flight coalescing and backoff to prevent thundering herds.

If the identity provider/introspection is unavailable:

- Never automatically accept unverified or unknown-state tokens.
- Valid, previously verified JWTs may still be accepted if policy allows offline verification.
- Never serve stale opaque tokens beyond defined cache TTLs for sensitive endpoints.
- Return temporary errors when a trustworthy decision cannot be reached.
- Emit metrics and alerts for dependency failures.

Fail-closed does not require blocking every endpoint during every outage. Public health endpoints or low-risk resources can be defined separately, provided degraded modes never widen access beyond policy.

## 14. Java/Spring: validating tokens at the gateway

The examples below illustrate concepts using Spring Cloud Gateway and Spring Security Resource Server. Configuration keys, dependency versions, and implementations must match your actual application; prefer maintained standard libraries over custom JWT parsers.

### 14.1. Resource server configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.org/realms/prod
~~~

Configuring `issuer-uri` enables discovery of metadata/JWKS for the trusted issuer. You still must add an audience validator, scope mappings, and API-appropriate policies.

### 14.2. Illustrative audience validator

~~~java
OAuth2TokenValidator<Jwt> audienceValidator(String expectedAudience) {
    return jwt -> {
        if (jwt.getAudience().contains(expectedAudience)) {
            return OAuth2TokenValidatorResult.success();
        }
        OAuth2Error error = new OAuth2Error(
            "invalid_token",
            "Token audience is not accepted by this API",
            null
        );
        return OAuth2TokenValidatorResult.failure(error);
    };
}
~~~

Combine this validator with the framework's issuer/timestamp validators, algorithm allowlists, scope mappings, and sender-binding validators when using DPoP/mTLS. Never replace all default validation with an audience-only validator.

### 14.3. Gateway filter and identity propagation

Filter pseudocode:

~~~java
public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
    ServerHttpRequest original = exchange.getRequest();

    // Strip identity headers self-sent by external clients.
    ServerHttpRequest sanitized = original.mutate()
        .headers(headers -> {
            headers.remove("X-Authenticated-Subject");
            headers.remove("X-Authenticated-Client");
            headers.remove("X-Authenticated-Tenant");
            headers.remove("X-Authenticated-Scopes");
        })
        .build();

    return authenticationService.authenticate(sanitized)
        .flatMap(principal -> {
            ServerHttpRequest trustedRequest = sanitized.mutate()
                .headers(headers -> {
                    headers.set("X-Authenticated-Subject", principal.subjectRef());
                    headers.set("X-Authenticated-Client", principal.clientId());
                    headers.set("X-Authenticated-Tenant", principal.tenantRef());
                    headers.set("X-Authenticated-Scopes",
                        String.join(" ", principal.scopes()));
                })
                .build();

            return chain.filter(
                exchange.mutate().request(trustedRequest).build()
            );
        });
}
~~~

This pseudocode illustrates execution order. In production:

- Run authentication within the standard security filter chain and handle 401/403 per contract.
- Construct the principal only after full credential verification.
- Enforce mTLS/workload identity gateway-to-upstream; if the backend can be reached directly, headers cannot be trusted.
- Limit propagated scopes/claims and avoid oversized headers.
- Never log raw tokens.
- Never let filters arbitrarily forward client headers matching internal metadata names.
- Backend must still enforce resource authorization and tenant ownership.

### 14.4. Never implement manual JWT verification

Hand-rolled JWT parsers easily miss algorithm confusion, key rotation, issuer, audience, expiry, token type, and canonicalization checks. Use Spring Security Resource Server or a maintained JOSE/OAuth library; explicitly configure issuer, audience, allowed algorithms, and clock skew. Unit tests must validate both valid tokens and malformed/invalid cases.

## 15. Auditing and monitoring at the gateway

The gateway is well positioned to log authentication and policy outcomes, provided logs never contain credentials.

### Audit fields

| Field | Purpose |
| --- | --- |
| Request/correlation ID | Correlate edge, gateway, and upstream |
| Timestamp | Time-based investigation |
| Client/subject reference | Verified principal, pseudonymized if needed |
| Tenant reference | Analyze tenant isolation |
| Authentication method | API key, OAuth, JWT, mTLS, DPoP |
| Issuer/audience/key ID | Identify trust configuration |
| Route/resource/action | Identify which API was invoked |
| Outcome/reason code | Success, invalid token, expired, scope denied |
| Upstream identity | Gateway principal or service mesh identity |
| Policy version | Reconstruct the applied decision |

Never log `Authorization` headers, API keys, raw JWTs, opaque tokens, private keys, client secrets, cookies, or full DPoP proofs. Safely derived token fingerprints/`jti` values may be logged for correlation without turning fingerprints into bearer secrets.

### Metrics and alerts

- Authentication success/failure by route, client, tenant, and method.
- Token signature/issuer/audience/expiry failures.
- Invalid/revoked API keys and rotation events.
- mTLS handshake failures, certificate expirations, and SAN mismatches.
- Introspection latency/failures and cache hit/miss rates.
- JWKS refreshes, unknown `kid` counts, and signing-key rollovers.
- 401/403 spikes by client or tenant.
- Header spoofing attempts and direct-to-upstream access attempts.
- Sender-binding/DPoP replay failures.
- Gateway-to-upstream mTLS failures and identity mapping errors.

Never create unbounded-cardinality metric labels containing raw user IDs, emails, tokens, or request IDs. Use aggregate labels and controlled trace references.

## 16. Common design mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Checking only that `Authorization` exists | Forged tokens forwarded upstream | Verify credentials per protocol |
| Decoding JWT without signature verification | Attackers forge claims | Use standard resource server validators |
| Skipping audience validation | Tokens from other APIs accepted at gateway | Exact audience validation |
| Accepting ID tokens as access tokens | Misused token types call APIs | Check token type/profile and audience |
| Trusting client `X-User`/`X-Role` headers | User/role spoofing | Strip client headers; generate metadata after auth |
| Exposing backend on public ingress | Gateway bypass | Network isolation and gateway-to-upstream mTLS |
| Unauthenticated gateway-to-upstream | Internal callers spoof gateway | mTLS/workload identity |
| Forwarding external bearer tokens everywhere | Larger blast radius, confused deputy | Token exchange or audience-specific tokens |
| Caching introspection too long | Revoked tokens remain accepted | TTL aligned to revocation SLA plus invalidation |
| Unbounded JWKS fetches | DoS on unknown `kid` | Trusted URL, single-flight, cooldown |
| Relying solely on API keys for user auth | No clear user identity/assurance | OAuth/OIDC or proper user auth |
| Sharing API keys across tenants | Poor revocation/audit, cross-tenant impact | Dedicated keys per client/tenant/environment |
| Treating internal IPs as identity | Lateral movement or bypass | Workload identity and mTLS |
| Treating CORS as authentication | Non-browser clients bypass it | Independent credential validation |
| Putting all authorization in gateway | Object-level/business policies missed | Backend checks resources and tenants |
| Logging raw tokens for debugging | Bearer credential leakage | Redaction and safe correlation |

## 17. Gateway authentication test matrix

| Scenario | Expected result |
| --- | --- |
| Uncredentialed request to protected route | 401 |
| Valid JWT, matching issuer/audience, sufficient scope | Proceeds to authorization/backend |
| Invalid JWT signature | 401 |
| JWT using disallowed algorithm | 401 |
| JWT from untrusted issuer | 401 |
| JWT with another API's audience | 401 |
| ID token sent instead of access token | Rejected per token profile |
| Expired JWT or before `nbf` | 401 |
| Valid token missing scope | 403 |
| Inactive opaque token | 401 |
| Introspection endpoint timeout | Not treated as active; returns error per availability policy |
| Revoked token after cache invalidation/TTL expiry | Rejected |
| Valid tenant A API key calling tenant B resource | Rejected by backend/gateway policy |
| Revoked API key | 401 |
| Client sends spoofed `X-Authenticated-Subject` | Stripped by gateway and not forwarded |
| Client sends spoofed `X-Authenticated-Tenant` | Stripped by gateway; tenant resolved from trusted identity/policy |
| Untrusted client certificate chain | TLS/authentication failure |
| Certificate SAN does not map to allowed client | Rejected |
| Expired or revoked certificate | Rejected per PKI policy |
| DPoP proof with wrong method/URI or replay | Rejected |
| JWKS with valid new `kid` | Rate-limited refresh and verification succeed |
| Flood of tokens with random `kid` values | No fetch storm triggered |
| Gateway calls upstream over mTLS | Upstream verifies exact gateway identity |
| Client calls upstream directly | Blocked by network/authentication policy |
| Upstream receives identity headers from non-gateway source | Untrusted or rejected |
| Backend user has scope but does not own object | Rejected by resource authorization |
| Browser cookie session calls mutation missing CSRF | Rejected per CSRF policy |
| Logs inspected | No raw API keys, JWTs, cookies, or secrets |
| Gateway restart or cache flush | Does not fail open; safely refreshes trust state |

### Practical scenario

A gateway verifies JWT signatures but skips audience validation. It then forwards client-received `X-User-Id` and `X-Role` headers upstream. The backend checks only `X-Role=admin` and still exposes a fallback public ingress. An attacker sends a valid JWT issued for a different API, injects a fake admin header, and hits the backend directly via the fallback ingress.

**Task:** identify every broken boundary and propose fixes.

**Analysis guide:**

1. The gateway must validate issuer, exact audience, expiry, token type, scope, tenant, and signature per policy; tokens from other APIs must be rejected.
2. The gateway must strip all client-supplied identity headers before authentication and generate metadata solely from verified principals.
3. The backend must never accept a standalone `X-Role` header as proof; it must authenticate the gateway via mTLS/workload identity and verify metadata provenance.
4. Close the fallback public ingress or enforce the identical trust policy; eliminate bypass paths.
5. The backend must enforce resource authorization, tenant ownership, and business state rather than relying on a coarse role.
6. Forward external tokens upstream only when audience and delegation policies permit; consider token exchange.
7. Add tests for spoofed headers, wrong audience, direct upstream access, and object-level authorization.
8. Audit original caller, gateway actor, route, audience, and policy outcomes without logging raw tokens.

## 18. Self-check questions

1. **What does gateway authentication prove?** It verifies the caller/client/workload using credentials and trust configuration; it does not prove the caller is authorized on every resource.
2. **Is an API key user authentication?** Typically no; it identifies an application or project and acts as a bearer secret.
3. **Why must audience be checked?** So tokens issued for one resource cannot be reused against another API.
4. **Is decoding a JWT sufficient?** No. You must verify signature, issuer, audience, expiry, token type, and policy claims.
5. **Can the gateway trust client-sent `X-User-Id`?** No. It must strip that header and reconstruct it from the verified principal.
6. **Why is gateway-to-upstream mTLS needed?** So the backend verifies requests actually arrive from an authorized gateway/workload and cannot be bypassed with forged headers.
7. **Does the gateway replace backend authorization?** No. The backend still checks object, tenant, and business-state permissions.
8. **What risk arises from caching introspection too long?** Revoked tokens may continue to be accepted until cache expiration.
9. **Should client access tokens be forwarded to every upstream?** No. Use dedicated audiences or token exchange when delegation is needed.

**Key takeaways:** Gateway authentication is one link in the trust chain from client to API. Verify credentials per protocol, validate issuer/audience/expiry/scope and sender bindings where applicable, strip client-sent identity headers, protect gateway-to-upstream hops with mTLS/workload identity, close bypass paths, and let backends enforce resource authorization. The gateway verifies the caller, while the entire system protects the actions and data.
