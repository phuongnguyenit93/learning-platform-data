# Choosing JWT vs. opaque token

## 1. The design problem: self-contained token or reference token?

When designing OAuth 2.0/OIDC, an important decision is whether an access token will be represented as a **JWT** or an **opaque token**. This choice affects how the Resource Server verifies the token, the speed of permission revocation, operational capability when the Authorization Server is disrupted, the degree of information exposure, and key management costs.

Two concepts need to be distinguished:

- **JWT (JSON Web Token)** is a structured token format. A JWT is usually signed as a JWS so that the Resource Server can verify the signature and read claims. A JWT can also be encrypted as a JWE, but common JWT access tokens are usually digitally signed JWS, not encrypted data.
- **Opaque token** is a token that carries no meaningful structure to the client or Resource Server. It is usually an unpredictable random string, mapped by the Authorization Server to server-side state and permissions. The Resource Server usually verifies it via introspection or another trusted lookup mechanism.

JWT and opaque describe **how a token is represented/looked up**, not two different types of permissions. Both can be OAuth 2.0 access tokens. Access tokens are used to call APIs; OIDC ID tokens provide authentication information for the client. Do not use an ID token in place of an access token just because both can be JWTs.

**A JWT is not inherently more secure than an opaque token, and an opaque token is not inherently easier to revoke if the system caches improperly.** The decision must be based on requirements for revocation, latency, availability, privacy, scale, and operational capability.

## 2. Two operating models

### JWT access token

The Authorization Server issues a token containing claims such as issuer, subject, audience, scope, and expiration time, then signs it with a private key. The Resource Server retrieves the public key from a trusted configured JWKS, verifies the signature, and checks claims locally.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>AS: Request access token
    AS->>AS: Authenticate client/user and policy
    AS-->>C: JWT access token
    C->>RS: API request + Bearer JWT
    RS->>RS: Retrieve public key/JWKS
    RS->>RS: Verify signature, iss, aud, exp, scope
    RS-->>C: API response
```

In the normal path, the Resource Server does not need to call the Authorization Server on every request. This reduces latency and network dependency, but an already-issued token may continue to be accepted until expiration if there is no additional state check.

### Opaque access token

The Authorization Server issues a string containing no claims that the client can read on its own. The Resource Server sends the token to the introspection endpoint using an authenticated client identity. The Authorization Server looks up the state and returns the necessary metadata, such as whether the token is still active, audience, scope, and expiration time.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>AS: Request access token
    AS-->>C: Opaque access token
    C->>RS: API request + Bearer token
    RS->>AS: Introspection + RS authentication
    AS->>AS: Look up token and current state
    AS-->>RS: active, aud, scope, exp, client_id...
    RS->>RS: Check endpoint permissions
    RS-->>C: API response
```

Each request can incur an additional introspection call. Results can be cached to reduce load, but caching creates a delay between revocation and the time the Resource Server recognizes the new state.

## 3. JWT: strengths and limitations

A JWT access token following an appropriate profile can have an illustrative payload:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "user-204",
  "aud": ["urn:service:orders-api"],
  "client_id": "web-store",
  "scope": "orders.read orders.update",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "at-7f81",
  "tenant_id": "acme"
}
```

These are mock claims for illustration. Claim names and semantics must conform to the token profile and the contract between the issuer and the Resource Server. Do not put secret data into the payload just because the JWT is signed: JWS typically only Base64URL-encodes the content and does not keep the content confidential.

### Advantages

- **Local verification:** The Resource Server can verify the signature using a trusted public key without calling the AS for each request.
- **Low latency:** Suitable for high-traffic systems or many services across multiple network zones.
- **Reduced runtime dependency on the AS:** APIs can still verify tokens when the introspection service is temporarily unreachable, provided the JWKS/key cache is still valid and policy permits.
- **Claims carry context:** Issuer, subject, audience, scope, client, and certain authorization context can be provided with the token.
- **Supports multiple Resource Servers:** Public keys can be distributed via JWKS, enabling services to verify independently.

### Limitations and risks

- **Immediate revocation is harder:** A signed JWT may remain valid until `exp` if the RS only verifies offline.
- **Claims can become stale:** Role, membership, or tenant state changes after the token is issued, yet the token still contains the old values.
- **Metadata exposure:** Anyone holding the token can read the JWS payload; do not place sensitive information or unnecessary personal data in claims.
- **Complex key management:** Requires rotation, JWKS propagation, overlap windows, private key protection, and compromise handling.
- **Tokens can be large:** Many claims increase header/request size, transmission overhead, and the risk of exceeding proxy limits.
- **Harder global state synchronization:** Denylists, token versions, or supplementary introspection reintroduce partial stateful behavior into the architecture.

JWT is suitable when the system accepts a finite validity window, needs distributed verification, and has a solid signing key management process. If permission changes must take effect almost immediately, an additional state mechanism is required; you cannot rely solely on the JWT signature.

## 4. Opaque token: strengths and limitations

An opaque token typically takes the form of a random string, for example:

```text
v2_8mQxJf4sTn9kR3pLw7cA...
```

The value above is only an illustrative string, not a usable token. The Resource Server does not decode the string to extract claims; it queries the AS or looks up a protected state store.

### Advantages

- **Permissions are kept server-side:** Scope, audience, revocation state, and metadata can be changed without waiting for the token to expire naturally, provided the RS checks sufficiently fresh state.
- **Convenient revocation:** The AS can mark a token inactive or revoke a grant/token family according to policy.
- **Less metadata exposed to the client:** The token does not self-reveal claims such as subject, tenant, or scope when observed as a string.
- **Easier dynamic policy enforcement:** The AS can check user, membership, tenant, risk signals, or session state at introspection time.
- **No need for Resource Servers to manage JWT signing keys:** The RS uses the introspection endpoint and authenticates with the AS; the AS still needs to protect internal keys if any.

### Limitations and risks

- **Introspection dependency:** If the AS/introspection is unavailable, the RS may be unable to determine whether a token is active.
- **Latency and load:** Each request can add a network round trip and state lookup.
- **Caching slows revocation:** Caching `active=true` for too long allows revoked tokens to remain accepted during the cache period.
- **Introspection endpoint must be protected:** The endpoint must authenticate the Resource Server, restrict metadata visibility, and prevent abuse.
- **Hard to scale if lookups are inefficient:** Requires designing caching, databases, sharding, rate limits, and capacity planning.
- **Opaque does not mean single-use token:** The same bearer opaque token can still be used for multiple requests until expiration or revocation.

Opaque tokens are suitable when centralized control and rapidly changing state are needed, and the system can operate introspection reliably, has a clear cache policy, and accepts the additional latency.

## 5. Comparison by design criteria

| Criterion | JWT access token | Opaque access token |
|---|---|---|
| Verification method | Signature, issuer, audience, expiration, and claims | Introspection or trusted lookup |
| AS dependency per request | Not required if verified offline | Usually yes, unless using cache/replica |
| Request latency | Usually lower | Can be higher due to network lookup |
| Early revocation | Requires denylist, version check, introspection, or short TTL | AS can mark inactive; effectiveness depends on cache |
| Permission changes | Old token retains old claims if state is not checked | Returned metadata can reflect new permissions |
| Operation during AS outage | Can continue verifying if key cache is still valid | Depends on cache and fail policy |
| Claim privacy | JWS payload is readable | Token string does not self-reveal claims |
| Key management at RS | Must trust issuer/JWKS and handle rotation | Must authenticate connection to introspection; no public signing key needed to read token |
| Token size | Varies with number of claims | Usually shorter, depending on format |
| Scaling across many RSs | Distribute public keys and verify locally | AS/introspection must handle load or use cache/replica |
| Centralized control | Lower if offline-only | Higher when introspection is called frequently |
| Auditability | Can correlate jti, kid, issuer, and request | Can correlate token reference/fingerprint and introspection event |

Neither column always wins. For example, a JWT can be introspected for early revocation; an opaque token can be cached to reduce latency. Additional measures alter the initial trade-offs and must be factored into the decision.

## 6. The most important decision: how fast must revocation be?

Start with the question: when an admin disables a user, revokes membership, or detects a stolen token, how quickly must the Resource Server stop accepting the token?

### Offline-verified JWT

If a JWT has a 10-minute TTL and the RS does not check state, the usable window after disabling can be nearly equal to the remaining lifetime of the token. A short TTL limits the window but does not provide immediate revocation.

Additions can include:

- **Denylist:** The RS checks `jti` or token fingerprint against revocation state.
- **Authorization version:** The token contains a version; the RS compares it with the current version of the user, tenant, or membership.
- **Introspection:** The RS queries the AS for sensitive endpoints or requests.
- **Revocation event:** The AS emits events to update caches/denylists at gateways and RSs.
- **Short TTL:** Reduces the period during which old tokens remain accepted.

Each mechanism requires checking availability, consistency, cache TTL, and failure modes. If the status store is unreachable, the system must have a clear policy: fail closed for sensitive actions, or accept an approved risk window.

### Opaque with introspection

When the AS revokes a token, introspection can return:

```json
{
  "active": false
}
```

When the token is still valid, the response can contain metadata such as:

```json
{
  "active": true,
  "scope": "payments.authorize",
  "client_id": "order-api",
  "sub": "user-204",
  "aud": ["urn:service:payment-api"],
  "exp": 1795400300,
  "iss": "https://auth.example.internal"
}
```

The response is an illustrative example; the set of returned claims depends on the AS and policy. The RS must check `active`, `audience`, `scope`, and required constraints; do not treat `active=true` as sufficient to allow every endpoint.

If the RS caches an `active=true` response for 60 seconds, the token can continue to be accepted for up to the remaining cache validity period after revocation, depending on how caching and invalidation work. A shorter TTL means faster revocation but higher introspection load.

### Set the SLA before choosing

| Requirement level | Potentially suitable approach |
|---|---|
| Acceptable for token to remain valid until short TTL expires | Offline JWT with short access token TTL |
| Revocation within tens of seconds | Opaque + short introspection cache or JWT + status/version propagation |
| Near-immediate for high-risk operations | Online state/denylist check with strong consistency at enforcement point |
| Very high-volume read API, infrequently changing permissions | Offline JWT, narrow audience, and minimal scope |
| Frequently changing tenant/membership permissions | Opaque introspection or JWT with tenant/membership version check |

These are reference design directions. The actual SLA must be measured in the deployment environment, including event emission time, invalidation, cache propagation, and in-flight requests.

## 7. Validating JWT access tokens properly

A Resource Server should not just decode a JWT and trust the payload. A verification workflow needs to:

1. Accept only explicitly configured algorithms; do not choose the algorithm from an arbitrary value in the token header.
2. Retrieve keys from a trusted issuer/JWKS; handle missing `kid` safely.
3. Verify the signature and token type according to the accepted profile.
4. Check that `iss` matches the exact issuer.
5. Check that `aud` contains the current API.
6. Check `exp`, `nbf`, and clock skew according to policy.
7. Check scope/authority for the endpoint.
8. Check `sub`, `client_id`, tenant, actor, or authorization version if required by policy.
9. If the token is sender-constrained, verify the DPoP proof or mTLS certificate binding.
10. Do not log raw tokens and do not use an ID token in place of an access token.

RFC 9068 describes the JWT Profile for OAuth 2.0 Access Tokens. When using this profile, the Resource Server must verify the profile's requirements properly, including the appropriate `typ`, issuer, audience, signature, and required claims. RFC 8725 provides general best practices to avoid algorithm confusion and token substitution.

### Spring Security configuration example for JWT

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.internal";

    NimbusJwtDecoder decoder = JwtDecoders.fromIssuerLocation(issuer);

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        if (jwt.getAudience().contains("urn:service:orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Invalid audience", null)
        );
    };

    OAuth2TokenValidator<Jwt> withIssuer =
        JwtValidators.createDefaultWithIssuer(issuer);

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(withIssuer, audienceValidator)
    );

    return decoder;
}
```

This is an illustrative snippet; appropriate imports and authority mapping configuration are needed. Endpoints must still check scope, such as `SCOPE_orders.read`. If fast disabling/revocation is needed, add a validator or authorization check that reads status/version; an audience validator does not replace checking user or tenant status.

## 8. Validating opaque tokens and introspection

The Resource Server must authenticate to the introspection endpoint using an appropriate mechanism, typically client authentication. Do not allow external clients to arbitrarily introspect tokens belonging to other users or workloads.

Main steps:

1. Send the token to the introspection endpoint over TLS.
2. Authenticate the Resource Server/client authorized to introspect.
3. Check the `active` field in the response.
4. Check that `audience`/`resource` matches the current API.
5. Check that `scope` is sufficient for the endpoint.
6. Check expiration and `subject`/`client` according to policy.
7. Cache the result with a TTL consistent with the revocation SLA.
8. When the AS/introspection fails, execute the designed fail policy; do not assume the token is active.

### Spring Security example for opaque token

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth -> oauth
            .opaqueToken(opaque -> opaque
                .introspectionUri(
                    "https://auth.example.internal/oauth2/introspect"
                )
                .introspectionClientCredentials(
                    "orders-api",
                    "injected-secret"
                )
            )
        )
        .build();
}
```

This is a Spring Security API example; verify the correct overload for your framework version and retrieve the secret from a secret manager rather than hard-coding it in source code. Configure audience validation on the introspection principal or a custom opaque token introspector if required by the AS response/contract.

### Introspection caching

Caching can reduce load on the AS but slows down revocation. Cache keys must distinguish issuer, token fingerprint, and necessary context; do not log raw tokens as cache keys. Do not cache `active=true` longer than the revocation SLA. `active=false` can be cached for an appropriate period to reduce repeated lookups for already-rejected tokens.

## 9. Privacy and data in tokens

A JWS JWT has a readable payload. Do not put the following information into a JWT unless the Resource Server genuinely needs it:

- Email, phone number, or full address.
- Payment information, health records, or sensitive data.
- Large lists of tenant memberships or fine-grained permissions.
- Business data that can change rapidly.
- Secrets, passwords, API keys, or private keys.

Opaque tokens hide claims from anyone who only sees the token string, but do not make the token automatically safe if stolen. A bearer opaque token is still a credential: whoever possesses it can use it until it expires or is revoked.

If confidential information must be carried in a token, consider the data design and appropriate encryption mechanism; do not confuse JWS signing with JWE encryption. It is usually better to include only minimal identifiers and permissions in the access token, and retrieve sensitive data through an authorized API.

## 10. Performance, availability, and scalability

### Offline JWT

The main cost lies in signature verification, claims checking, and fetching/caching JWKS. When the JWKS endpoint is disrupted, the RS can continue using cached keys if policy permits and the keys are still within their trust validity period. However, if the issuer rotates keys and the RS cannot fetch the new public key, tokens signed with the new key may be rejected.

Things to measure:

- CPU/latency of signature verification.
- JWKS refresh, cache TTL, and behavior with a new `kid`.
- Number of claims and HTTP header size.
- Number of calls to the status/version store, if any.
- Behavior when the AS/JWKS/status service is disrupted.

### Opaque + introspection

The main cost is the network round trip, RS authentication, state lookup, and caching. As traffic grows, introspection can become a hotspot or central point of failure. Things to measure:

- p50/p95/p99 introspection latency.
- Throughput and capacity of the AS.
- Cache hit ratio and revocation delay.
- Timeouts, retries, circuit breakers, and connection pools.
- Partitioning/replication of token state.
- Behavior when introspection returns errors or is unreachable.

Do not retry indefinitely on every API request when introspection is slow; that can amplify an incident. Use short timeouts, limited retries, and a fail policy appropriate for the API's sensitivity.

## 11. Choosing by system type and business domain

| Context | Typically suitable choice | Rationale and conditions |
|---|---|---|
| Many microservices, high traffic, distributed verification | JWT | Reduces central lookups; requires good TTL, audience, and key rotation |
| Admin APIs, frequently changing permissions | Opaque or JWT with status check | Requires fast effective revocation/disabling |
| Sensitive payment/transaction | Combined per threat model; opaque or online status check at decision point | Requires current permission and transaction state; token format does not replace business checks |
| Internal APIs with workload identity | Short-lived JWT or platform-issued token | Choose based on distributed verification capability and identity platform policy |
| Multi-tenant, frequently changing memberships | Opaque or JWT with tenant/membership version | Avoid using stale claims to decide tenant permissions |
| Systems needing to minimize metadata exposed outside to clients | Opaque | Claims are kept at the AS; bearer token must still be protected |
| Edge services needing to operate during AS outage | Offline JWT | RS can verify with key cache; accepts revocation limitations |
| Small system, few APIs, simple operations needed | Based on AS capabilities and SLA | Do not pick JWT just because it is popular or opaque just because revocation is easy |

### Decision tree

```mermaid
flowchart TD
    A[Choose access token representation] --> B{Need near-immediate revoke/disable?}
    B -->|Yes| C{Can operate introspection/status service reliably?}
    C -->|Yes| D[Opaque + introspection]
    C -->|No| E[JWT + status/version check at sensitive points]
    B -->|No| F{Need distributed verification, low AS dependency?}
    F -->|Yes| G[Offline JWT, narrow TTL and audience]
    F -->|No| H[Compare privacy, latency, and operational capability]
    H --> I[Choose opaque or JWT per SLA and threat model]
```

This is a starting decision tree. The final outcome must be confirmed with actual load, threat model, compliance requirements, and operational capability.

## 12. Hybrid model: using different tokens per trust boundary

The entire platform does not have to use only one token format. You can choose per API or per trust boundary:

- Browser/mobile clients receive an access token with an audience intended for the public API.
- The gateway introspects opaque tokens at the entry point if centralized state is needed.
- Internal services receive short-lived JWTs via token exchange, with a separate audience for each downstream service.
- Sensitive admin APIs check user/tenant status online even if the access token is a JWT.
- Workloads use mTLS or DPoP to bind the token to the client's key when the threat model requires it.

For example, a token intended for the Order API should not be forwarded as-is to the Payment API if the audience differs. The Order API can use OAuth Token Exchange to obtain a new token with the Payment API audience and minimal scope. The new token can be JWT or opaque depending on AS capabilities and Payment API requirements.

**Do not use token format as a substitute for authorization.** Whether JWT or opaque, the Resource Server must still check audience, scope, tenant context, and permissions on specific objects/transactions.

## 13. Migration path from JWT to opaque or vice versa

If a system already has an operational token format, changing it requires a compatibility plan.

### JWT to opaque

1. The AS supports issuing opaque tokens for selected clients/resources.
2. The RS is configured with the introspection endpoint, client authentication, audience/scope mapping, and timeouts.
3. Run both token types in parallel during the transition period if contracts allow.
4. Monitor latency, cache hits, introspection errors, and revocation propagation.
5. Update clients, gateways, observability, and runbooks.
6. Stop accepting old JWTs after old tokens expire or according to a defined revocation process.
7. Remove public key/issuer trust only when no consumers remain that need to verify old tokens.

### Opaque to JWT

1. Choose the JWT access token profile, minimal claims, issuer, audience, and signing algorithm.
2. Create signing keys in KMS/HSM and publish public keys via JWKS.
3. Configure RS to verify signature, issuer, audience, expiration, token type, and scope.
4. Define how revocation is handled: TTL, denylist, status/version, or introspection.
5. Run in parallel, monitoring `kid` errors, JWKS cache, token size, and authorization mapping.
6. Decommission opaque introspection once all consumers have migrated and old tokens have expired.
7. Maintain audit logs for issuer/key/consumer changes and rollback capability during the transition.

Do not change token formats without inventorying all Resource Servers, gateways, background workers, jobs, and integration clients. A missed consumer can cause valid tokens to be rejected or create a weaker verification path.

## 14. Pre-decision test matrix

| Test group | JWT | Opaque |
|---|---|---|
| Valid token | Verify signature, issuer, audience, expiration, and scope | Introspection active, correct audience and scope |
| Forged/tampered token | Invalid signature must be rejected | Non-existent token must be inactive |
| Wrong audience | RS rejects | RS rejects mismatched audience metadata |
| Expired | Expired `exp` is rejected | Introspection inactive or expired `exp` is rejected |
| Missing scope | 403 per endpoint policy | 403 per endpoint policy |
| Revocation | Check denylist/version/TTL or supplementary introspection | Introspection inactive within propagation SLA |
| Disable user/tenant | Status/version check or bounded by TTL | AS rejects refresh/introspection per policy |
| AS outage | Verify offline with JWKS cache per policy | Cache/fail policy; do not assume token active |
| JWKS/key rotation | RS picks up new `kid`, still processes old tokens in overlap | Not primary token verification path, but AS still needs to protect internal keys |
| Introspection outage | Only affects if JWT uses status check | Timeout/fail closed or approved policy |
| Token theft | Evaluate bearer risk, DPoP/mTLS, and revocation | Evaluate bearer risk, DPoP/mTLS, and revocation |
| Token substitution | Check issuer, audience, token type, and algorithm | Check issuer/resource/client via introspection contract |
| Cache | JWKS/status cache must not exceed policy | Introspection cache must not exceed revocation SLA |
| Load test | Verify CPU, token size, JWKS refresh | Introspection throughput, latency, and cache hit |
| Logging | Do not log raw JWT | Do not log raw opaque token |

Test success, error, timeout, concurrency, and multi-instance paths. For each token type, measure the time from revocation/disabling to the last rejected request; this is the actual metric to confirm the SLA.

## 15. Example Architecture Decision Record (ADR)

A design decision should clearly document the context and trade-offs, instead of simply stating "chose JWT because it is fast".

```markdown
# ADR: Access token for Orders API

## Status
Accepted

## Context
Orders API has high traffic, multiple instances, and needs to verify tokens when the Authorization Server is temporarily disrupted. Order read permissions change infrequently; sensitive admin operations still need current state checks.

## Decision
Use JWT access tokens per RFC 9068, with a dedicated audience for Orders API, minimal scope, and short TTL. Signing keys are kept in KMS/HSM and public keys distributed via JWKS.

## Revocation
For standard APIs, accept a maximum validity window equal to the TTL. For admin/high-risk operations, check authorization version or online status.

## Consequences
Reduces network lookups on each request. In return, we must operate key rotation, JWKS caching, and a status check mechanism for sensitive operations.
```

An ADR for opaque tokens might choose introspection, a short cache TTL, and a clear fail policy; it should record latency budgets, capacity, availability targets, and how to handle AS unreachability.

## 16. Decision checklist

- Determine whether the token is an access token or ID token; Resource Servers only accept access tokens with the right audience.
- Evaluate revocation/disabling requirements in concrete time bounds, not vague terms like "immediately".
- Measure introspection latency and capacity if choosing opaque.
- Evaluate capability to manage signing keys, JWKS, rotation, and compromise if choosing JWT.
- Define minimal claims; do not put sensitive data in the JWS payload.
- Check issuer, audience, scope, expiration, and token type on every Resource Server.
- Define cache TTL and failure policy for JWKS, introspection, denylist, or authorization version.
- Define how disabling a user, membership, tenant, or client affects existing tokens.
- Test token theft, replay, DPoP/mTLS binding, and revocation.
- Separate audience and scope per downstream service; use token exchange when delegation is needed.
- Check every gateway, service, background job, and integration client before changing formats.
- Write an ADR with rationale, trade-offs, SLAs, owners, and a migration/rollback plan.

## Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of access token, refresh token, client, and Resource Server.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature and integrity of JWT content.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): distribution and representation of public keys/JWKS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token status and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification and preventing token confusion.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security recommendations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying resource/audience when requesting tokens.

**Takeaway:** JWT is suitable when distributed verification is needed and a bounded validity window is acceptable; opaque is suitable when centralized state and fast revocation with well-operated introspection are needed. Choose based on revocation SLA, privacy, latency, availability, and operational capability, then confirm with integration tests and real metrics.
