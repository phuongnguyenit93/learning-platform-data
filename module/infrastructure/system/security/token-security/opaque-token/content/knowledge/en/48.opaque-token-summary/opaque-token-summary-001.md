# Concept Map

## Learning Objectives

The **“Concept Map”** lesson in the **“Opaque Token Summary”** chapter summarizes the important components, processing flows, and design decisions when building an OAuth 2.0 system using opaque access tokens. This is a map linking the concepts: token format, Authorization Server (AS), Resource Server (RS), introspection, scope, audience, client authentication, token lifecycle, storage, cache, revocation, resilience, replay protection, Spring Security, observability, and operations.

An opaque token is typically an identifier string that does not carry claims that the Client or RS can decode on its own. The AS manages token state; the RS verifies via introspection or a resource-specific mechanism guaranteed by the AS. From there, the system must clearly distinguish **whether the token exists/is active**, **which resource the token is intended for**, **what permissions the token grants**, and **whether the current request is allowed to execute on a specific data object**.

After this lesson, the learner can:

- Draw the OAuth AS–Client–RS architecture and the token issuance/usage/introspection/revocation flow.
- Explain how an opaque token differs from a JWT in validation, state, and operational cost.
- Determine when an opaque token is more suitable than a JWT and the trade-offs that must be accepted.
- Distinguish issuer, subject, client, audience, scope, tenant, expiry, and token state.
- Design AS issuance policy, introspection contract, and the RS validation pipeline.
- Manage the lifecycle of access tokens, refresh tokens, expiration, rotation, and revocation.
- Choose token storage, cache key, cache TTL, and invalidation aligned with the revoke SLO.
- Design client authentication, TLS, least privilege, and sender constraints.
- Classify errors for inactive token, invalid audience, insufficient scope, and AS dependency failure.
- Integrate opaque introspection with Spring Security.
- Define threat model, observability, runbook, migration, and test strategy.

## 1. The Big Picture

### 1.1. Four Core Roles

| Component | Responsibility | What Not to Do |
|---|---|---|
| Resource Owner / User | Grants permission/consent when the flow requires it. | Do not decide claims or permissions at the RS on its own. |
| OAuth Client | Requests tokens and sends the Bearer credential to the resource. | Do not decode/parse the opaque access token; do not self-expand scope/audience. |
| Authorization Server (AS) | Authenticates Client/grant, decides permissions, issues, stores state, introspects, and revokes tokens. | Do not trust resource/scope requested by the Client without authorizing. |
| Resource Server (RS) | Receives requests, verifies token, audience, scope, tenant, and domain policy. | Do not treat an active token as permission to access every API/record. |

### 1.2. Conceptual Architecture

~~~mermaid
flowchart TB
    U["User / Resource Owner"] --> C["OAuth Client"]
    C -->|"Authorization / token request"| AS["Authorization Server"]
    AS -->|"Opaque access token"| C
    C -->|"Bearer token"| RS["Resource Server"]
    RS -->|"Authenticated introspection request"| AS
    AS -->|"active + trusted metadata"| RS
    RS -->|"Audience + scope + domain policy"| API["Protected resource"]
    C -.->|"Refresh / re-auth"| AS
    ADMIN["Admin / Security policy"] -->|"Revoke / disable / rotate"| AS
    AS -.->|"Revocation state / events"| RS
~~~

The Client does not need to know which database, distributed cache, or token store stores the token. The RS does not need to decode the token; it needs a trusted introspection result and clear policy validation.

### 1.3. Three Flows to Separate

1. **Issuance:** The Client authenticates with the AS and requests a token for a specific grant/resource/scope.
2. **Presentation and validation:** The Client sends the token to the RS; the RS introspects and decides whether the request passes authentication/authorization.
3. **Lifecycle control:** The AS expires/revokes/rotates tokens; the RS cache/invalidation policy determines when changes take effect at the resource.

Do not merge the three flows into a single “login succeeded” concept. Token issuance success does not prove the RS is ready; introspection active does not prove scope/tenant/object authorization passes; revoke commit does not prove every RS has stopped accepting the token.

## 2. Token Models: Opaque and JWT

### 2.1. Opaque Access Token

An opaque token is a credential whose internal structure the Client/RS does not rely on to read claims. The token can be a random handle referencing server-side state or a proprietary format of the AS. The string format is not a security proof; what matters is that the AS and RS have a verification contract.

Illustrative example:

~~~text
7qN3...random-looking-token...vP9x
~~~

The Client only stores and sends the token as a Bearer credential. The RS sends the token to the AS introspection endpoint via an authenticated server-to-server request. The AS returns `active` along with metadata permitted to be shared with the RS.

### 2.2. JWT Access Token

A JWT typically has the structure header.payload.signature. The RS can verify the signature, issuer, audience, expiry, and claims using appropriate keys/metadata without calling the AS for each request. JWTs can reduce network dependency, but immediate revocation is harder if the RS only verifies signatures locally.

A JWT is not automatically more secure than opaque; opaque is not automatically more private. Both require audience, scope, lifetime, sender constraints, secure transport, and authorization policy.

### 2.3. Comparison by Architectural Decision

| Criterion | Opaque access token | JWT access token |
|---|---|---|
| Client reads claims | No; treat as an opaque string. | Can decode, but decode is not equivalent to verify. |
| RS validation | Typically introspection to the AS or a trusted validation service. | Typically verifies signature and claims locally. |
| Revocation | The AS can change the active state; effectiveness at the RS depends on cache/propagation. | Local signature validation does not automatically know about revocation without a denylist/introspection/state check. |
| AS dependency | Present on cache miss or per refresh policy. | Can be lower when using local key validation; still needs key discovery/rotation. |
| Latency | Additional network/cache cost. | Typically lower for local validation. |
| Data exposure | Claims are not inside the token string. | Claims are readable by anyone holding the token; the payload is usually unencrypted. |
| Cache design | Needs to cache introspection state, audience, scope, and freshness. | Needs JWKS/key cache and policy for claim validation. |
| Suitable for | Centralized state, revocation, policy changes, and server-side control. | Distributed validation, low latency, reducing runtime dependency. |
| Main risks | AS outage, introspection capacity, cache staleness. | Key/algorithm/config mistakes, stale claims, revoke propagation. |

### 2.4. When to Choose Opaque?

Consider opaque when:

- The AS needs centralized control over token state.
- Revocation and policy changes need to be reflected relatively quickly at the RS.
- You do not want to put claims directly into the token.
- You can operate AS introspection capacity, network security, and cache freshness.
- Resource Servers can use a unified introspection contract.

Consider JWT when:

- The RS needs local validation with low latency.
- The AS and RS have reliable key distribution/rotation.
- Claims can tolerate staleness until expiry or have a revocation overlay.
- The system can operate strict issuer/audience/algorithm policies.

Both formats can coexist, but routing must be deterministic and the validator must be strict. Do not try JWT and fall back to opaque on failure or vice versa; such fallback creates a format-confusion/downgrade surface.

## 3. Identity and Permission Map

### 3.1. Fields Not to Equate

| Concept | Meaning | Example |
|---|---|---|
| `iss` | Authorization Server that issued the token. | `https://auth.example.test` |
| `sub` | Subject represented by the token. | `user-42` or service identity |
| `client_id` | OAuth Client that requested the token. | `orders-worker` |
| `aud` | Intended Resource Server to receive the token. | `orders-api` |
| `scope` | Group of granted actions. | `orders:read` |
| `tenant` | Data/customer boundary. | `tenant-17` |
| `exp` | Expiration time. | Unix timestamp |
| `active` | Token state per the AS introspection profile. | Boolean |

Client identity does not replace subject; subject does not replace audience; audience does not replace scope; scope does not replace object-level authorization.

### 3.2. Four Control Layers

~~~mermaid
flowchart TB
    A["1. Token state<br/>active, expiry, revoke"] --> B["2. Resource binding<br/>issuer + audience"]
    B --> C["3. Permission<br/>scope + client/subject policy"]
    C --> D["4. Data authorization<br/>tenant + object + relationship"]
    D --> E["Allow operation"]
~~~

A request is only allowed when all required layers pass. An active token may have the wrong audience; a correct audience may lack scope; a correct scope may still not allow reading an object belonging to another tenant.

### 3.3. Authentication and Authorization

- **Authentication/token validation:** Is the credential verified by a trusted AS and accepted for the current resource?
- **Authorization:** Is the subject/client permitted to perform the specific action on this resource object?

Do not use a single `authenticated=true` flag as the final decision for every route.

## 4. Opaque Access Token Issuance Flow

### 4.1. Token Request

Example Client Credentials with resource indicator:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders:read&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

The AS must authenticate the Client and validate the grant, resource, scope, and policy. The `resource` parameter per RFC 8707 is a request from the Client, not proof that the Client has permission.

### 4.2. AS Issuance Decision

~~~text
authenticate client
validate grant / subject / consent
validate requested resource against client and grant policy
intersect requested scopes with allowed scopes
apply tenant, risk, lifetime and sender-binding policy
persist token state
return opaque token only after successful commit
~~~

The AS should not issue a token just because request syntax is valid. Resource, scope, and expiry must be authorized according to Client registration, subject/grant, tenant, and risk policy.

### 4.3. Token Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The Client receives `expires_in` from the token response and manages expiry according to trusted metadata. The Client does not decode the access token to look for `exp`, `aud`, role, or tenant.

### 4.4. What the Client Needs to Do

- Store the token in secure storage appropriate for the platform.
- Only send via `Authorization: Bearer` over TLS for typical HTTP APIs.
- Do not put access/refresh tokens in query, URL, fragment, logs, analytics, or tickets.
- Do not self-expand scope or change audience.
- Handle 401/403 with bounded retry; do not create a refresh loop.
- Keep OIDC ID token handling separate from access tokens.
- Refresh tokens have independent lifecycle and rotation semantics.

## 5. Introspection: The Bridge Between Opaque Token and RS

### 5.1. RFC 7662 Request

The RS sends the token to the AS introspection endpoint over TLS and authenticates the RS itself:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

The introspection credential is the RS's credential to call the AS; it is different from the user/client's access token. Do not use a browser/mobile Client secret as the introspection credential.

### 5.2. Introspection Response

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://api.example.test/orders"],
  "client_id": "orders-worker",
  "sub": "service-orders",
  "scope": "orders:read",
  "exp": 1893492600
}
~~~

Illustrative example of an AS profile. RFC 7662 defines `active`; additional metadata depends on the AS/profile, caller permissions, and contract. The RS must know which fields are required for a security decision.

### 5.3. Introspection Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    participant DB as Token Store

    C->>R: Request + Authorization: Bearer token
    R->>R: Parse Bearer credential
    R->>A: Authenticated POST /introspect
    A->>DB: Lookup token and evaluate state
    DB-->>A: Token record / grant / expiry / revoke state
    A-->>R: active + permitted metadata
    R->>R: Validate issuer, audience, expiry, scope
    R->>R: Tenant and object authorization
    R-->>C: Protected response or denial
~~~

### 5.4. `active:true` Is Not Sufficient Authorization

The RS still needs to check:

1. Response comes from a trusted AS and authenticated channel.
2. `active` is Boolean `true`.
3. Issuer/trust context is valid.
4. Audience includes the current RS/resource itself.
5. Expiry is still valid per clock policy.
6. Scope is sufficient for the action.
7. Token class and sender binding are correct if applicable.
8. Tenant/object/domain policy permits the request.

### 5.5. Missing Metadata

If the RS requires audience but the AS does not return `aud`, do not infer it from the Host header, Client ID, or request parameter. An AS–RS contract providing the required metadata or a resource-specific introspection binding enforced by the AS is needed. When there is no proof of resource binding, protected requests must fail closed.

## 6. Audience and Scope: Two Different Axes

### 6.1. Audience Identifies the Resource Recipient

Audience answers: which Resource Server was the token issued for? For example:

~~~text
orders-api
payments-api
inventory-api
profile-api
~~~

The RS must obtain the expected audience from trusted configuration/catalog and check exact match according to the AS–RS contract. Do not take expected audience from the Host header, query parameter, arbitrary request header, or unverified token.

### 6.2. Scope Identifies Permission

Scope answers: which actions does the token permit within the resource context?

~~~text
orders:read
orders:write
payments:read
payments:refund
inventory:read
inventory:adjust
~~~

Correct audience but missing scope must still deny the action. Correct scope but wrong audience must still reject the token.

### 6.3. Tenant and Object Authorization Are the Next Layer

A token may have audience orders-api and scope orders:read, yet still not be allowed to read every order. The RS needs to verify tenant context, subject/client relationship, object ownership, and business policy.

### 6.4. Single Audience and Multiple Audiences

Single-audience tokens generally reduce cross-resource replay and simplify cache/authorization. Multi-audience is only appropriate when the APIs belong to the same trust boundary, scope semantics are clear, and a threat review has been conducted. Do not use wildcards like all-apis for convenience.

### 6.5. Resource Indicators

RFC 8707 defines resource for the Client to indicate the intended resource. The AS still must authorize the Client/grant/resource/scope and bind the token to the granted resource. The Client sending resource is not proof that permission was granted.

### 6.6. Token Exchange and Downstream Calls

If Orders needs to call Payments on behalf of the user, do not forward a token with audience orders-api. You can use token exchange per RFC 8693 if the AS supports it and delegation policy permits; or use workload identity/service credential. The exchanged token needs audience/scope dedicated to the downstream resource and must not exceed the original permissions.

## 7. Token Lifecycle: From Issue to Revoke

### 7.1. General Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Issued: AS authorizes and commits
    Requested --> Denied: policy rejects
    Issued --> Active: token usable
    Active --> Cached: RS introspection result
    Cached --> Active: cache hit within freshness
    Active --> Expired: exp reached
    Active --> Revoked: AS revoke / grant disabled
    Cached --> Revoked: invalidation or TTL expiry + recheck
    Expired --> [*]
    Revoked --> [*]
    Denied --> [*]
~~~

The states in the diagram are a mental model. An AS's actual state machine may add pending, rotated, suspended, compromised, or grant-family states.

### 7.2. Access Token and Refresh Token

| Token | Purpose | How Used |
|---|---|---|
| Access token | Call Resource Server. | Bearer header or sender-constrained presentation per profile. |
| Refresh token | Request a new access token. | Only sent to the AS token endpoint; never sent to the RS. |
| ID token (OIDC) | Authentication information for the OIDC Client. | Validate per OIDC; do not use in place of an access token. |
| One-time ticket | Narrow handshake/use case if designed. | Very short TTL, single-use, audience/path bound; does not replace a long-lived access token. |

### 7.3. Expiration

The AS sets expiry based on risk, grant, resource, client type, and session policy. The Client takes expiry from trusted token response metadata such as expires_in; the RS checks expiry from introspection metadata or contract. Clock skew must be bounded and operated consistently.

Do not set TTL too long just to reduce introspection traffic. Token lifetime is part of blast-radius control, though it does not replace revoke, audience, scope, or sender constraints.

### 7.4. Revocation

RFC 7009 defines the token revocation endpoint. The AS can revoke a token or grant/family per policy. However, effectiveness at the RS also depends on:

- Positive cache TTL.
- Cache invalidation event/propagation.
- Replica/read-after-write consistency.
- In-flight introspection responses.
- Multi-region lag.
- RS outage/failover behavior.

Measure revoke latency from AS commit to the last time the RS still accepts the token, not just HTTP 200 of the revoke endpoint.

### 7.5. Rotation and Refresh Token Reuse

Refresh token rotation typically issues a new token and invalidates the old token per AS policy. It is necessary to handle:

- Persisting the new token atomically.
- Concurrent refresh from multiple threads/workers.
- Retry after response timeout.
- Client crash between response and secure storage update.
- Reuse detection and token family revocation.
- Session logout/disable.
- Recovery without creating a refresh storm.

Do not assume refresh retry is always idempotent; semantics must be checked per the AS.

### 7.6. Replay Protection

A Bearer token can be replayed by any party possessing a valid token. Controls include:

- TLS, secure storage, and not logging credentials.
- Short lifetime, narrow audience, and least-privilege scope.
- Revocation/rotation and anomaly detection.
- DPoP or mTLS-bound tokens when appropriate.
- Nonce/jti/replay cache per sender-constrained protocol.
- Not putting tokens into URLs, queries, referrers, logs, or tickets.

The opaque format does not inherently prevent replay. An unreadable token can still be used as a Bearer credential.

## 8. Token Storage and Transport

### 8.1. AS Storage

The AS needs to store or manage enough data to introspect and revoke. A logical record may attach:

~~~text
token_identifier / safe lookup key
token_hash_or_hmac
issuer
client_id
subject / grant reference
audience / resource
granted scopes
tenant context (if required)
issued_at
expires_at
revocation / status
sender binding (if used)
key or record version
~~~

This is a conceptual schema, not an RFC requirement. Do not store plaintext tokens if not needed; if using hash/HMAC, key rotation, lookup semantics, entropy, and constant-time comparison must be managed appropriately.

### 8.2. Token Lookup

Opaque tokens need fast lookup, enumeration resistance, and must not leak token existence. The design must consider:

- High-entropy token generation.
- Hash/HMAC index and key versioning.
- DB/cache consistency.
- Atomic revoke/update.
- Rate limits for invalid/random tokens.
- Timing/error behavior that does not reveal state.
- Backup/restore not resurrecting revoked tokens.

### 8.3. Client Storage

The Client stores access/refresh tokens according to the platform security model:

- Backend: secret manager or protected server-side store.
- Mobile: OS secure storage/keystore/keychain per platform capabilities.
- Browser: consider BFF session to keep tokens server-side; avoid persistent JS-readable storage if the threat model does not accept it.
- Worker: workload identity/secret manager, rotation, and restricted process access.

Do not store tokens in source code, local logs, crash reports, analytics, or shared files.

### 8.4. Transport

Standard HTTP APIs use:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Do not use the query parameter access_token. URLs can appear in browser history, Referer, proxy/CDN/WAF logs, APM, analytics, and support tickets. EventSource/WebSocket needs BFF/session, fetch streaming, or a threat-reviewed one-time ticket; do not put long-lived access tokens in URLs.

### 8.5. TLS and Hop Security

- TLS and hostname verification between Client–RS, RS–AS.
- Separate introspection caller credential, least privilege.
- Internal service hops with mTLS when appropriate.
- Do not forward the Authorization header to an untrusted redirect origin.
- Redact headers, URLs, bodies, and exception context at every observability layer.
- Do not treat the internal network as the sole trust boundary.

## 9. Client Authentication and Introspection Authorization

### 9.1. Two Different Credential Types

- OAuth Client authentication: Client proves identity to the AS when requesting a token.
- Introspection caller authentication: RS proves identity to the AS when introspecting a token.
- Access token: credential representing authorization to the RS.

Do not mistakenly use a Client secret as an access token, or use a browser/mobile secret to authenticate introspection.

### 9.2. Client Authentication Methods

The AS may support client secret basic/post, private_key_jwt, mTLS, or other methods per profile. Choose according to threat model, platform, and AS capability. Secrets must be unique per Client, least privilege, rotated, and audited.

Do not send client secrets in URLs. Do not share one secret across multiple unrelated Clients because it loses isolation/rotation capability.

### 9.3. Introspection Endpoint Protection

The introspection endpoint must:

- Require an authenticated caller.
- Authorize the caller to only introspect tokens within the appropriate scope.
- Use TLS and clear trust configuration.
- Rate-limit/bound request size and timeout.
- Not return more metadata than necessary.
- Not log sensitive token/request body/response.
- Have monitoring for caller auth failures, latency, 429, and 5xx.

### 9.4. Credential Rotation

RS introspection secret/certificate needs rotation with an overlap window and rollback plan. Verify all RS instances/regions use the new credential revision before retiring the old credential. If the AS returns 401/403 to the caller, this may be an integration/config failure, not an inactive token.

## 10. Cache and Performance

### 10.1. Why Is Caching Needed?

Introspection on every request can create AS load, network latency, and dependency. Caching positive/negative results reduces traffic but creates a freshness/revocation trade-off.

### 10.2. Cache Key

A cache entry should be bound to at least:

- Trusted issuer/AS.
- Safe token identity (do not log raw token).
- Resource/audience context.
- Introspection caller/policy context if it affects visibility.
- Metadata/policy version.
- Expiry/freshness deadline.
- Revocation/invalidation generation when available.

Do not cache only by subject, client ID, or scope. The same subject can have multiple tokens with different audiences, scopes, and expiries.

### 10.3. Hard TTL

Positive cache TTL must be bounded:

~~~text
cache_deadline = min(
    introspection_time + configured_ttl,
    token_expiration,
    revocation_freshness_deadline
)
~~~

Do not reset hard expiry via a sliding TTL on every cache hit. A cache TTL longer than the revoke SLO increases the time a revoked token remains accepted.

### 10.4. Negative Caching and Technical Errors

- AS returns active:false: may short-negative-cache per policy.
- Timeout, DNS/TLS, 429, 5xx: technical failure, not inactive.
- AS caller 401/403: caller credential/authorization failure.
- Malformed response/missing required metadata: contract failure.
- Do not cache a dependency error as a negative token result.

### 10.5. Load Model

If the RS receives N requests/s, the opaque token share is P, and the cache hit ratio is H:

~~~text
introspection_misses_per_second
    = N * P * (1 - H)
~~~

AS store reads may be lower than introspection misses if the AS has its own cache; actual load also depends on token churn, cold cache, concurrency, retries, and multi-region routing.

### 10.6. Stampede and Resilience

Use bounded concurrency, connection pool, timeout, circuit breaker, bulkhead, backoff/jitter, and single-flight/cache coalescing when appropriate. Retries must not amplify an AS outage. A cache miss when the AS is unavailable must fail closed; only use a fresh cached result within the approved freshness budget.

### 10.7. Multi-Region

Cache invalidation, replica lag, config drift, and failover must be tested. Region B cannot assume Region A has already revoked or updated the audience policy. DR restore must not make revoked tokens active again.

## 11. Resilience and Error Semantics

### 11.1. Distinguishing Outcomes

| Outcome | Meaning | RS behavior |
|---|---|---|
| Introspection 200, active false | AS confirms token is inactive per profile. | Reject credential. |
| active true, wrong audience | Token is active but intended for another resource. | Reject credential. |
| active true, missing required audience | Insufficient evidence of resource binding. | Fail closed/contract error. |
| Correct audience, insufficient scope | Authentication passes; permission is lacking. | Deny action. |
| AS caller 401/403 | RS credential/authorization is wrong. | Integration alert; do not treat user token as inactive. |
| AS 429 | Rate limited. | Bounded backoff; do not fail open. |
| AS timeout/5xx/TLS/DNS | Dependency cannot be verified. | Fail closed when there is no fresh proof. |
| Malformed JSON/type | Contract/protocol error. | Reject and alert. |

### 11.2. Fail Closed Does Not Mean Merging All Errors

The RS does not grant access when it cannot verify the token. However, error classes must be preserved for operations:

- Invalid token: token inactive, expired, wrong issuer/audience, or malformed.
- Insufficient scope: token valid for the resource but lacks permission for the action.
- Dependency failure: AS unavailable or caller auth wrong.
- Contract failure: required metadata missing/wrong type.
- Domain denial: tenant/object/business policy denies.

Do not turn timeout into active:false; do not negative-cache technical errors.

### 11.3. Timeouts and Retries

- Set connect/read timeouts aligned with the SLO.
- Limit retries, with backoff and jitter.
- Do not retry every 4xx.
- Do not create a retry storm from each RS instance.
- Use bulkhead/connection pool isolation.
- Circuit breaker opens when dependency degrades.
- Distinguish a valid cache hit from a cache miss needing the AS.
- When cache misses and the AS is unavailable, fail closed.

### 11.4. Circuit Breaker and Cached State

A circuit breaker protects the AS from retry storms; it does not turn a token into trusted. When the breaker is open:

- Cache entries are only used if still within the approved freshness/expiry budget.
- Without a fresh entry, protected requests must fail closed.
- Do not fall back to a JWT decoder if the token is not permitted by routing/validator.
- Emit dependency error metrics and alerts.
- Recovery must avoid a cold-cache stampede.

### 11.5. Revocation While a Request Is In Flight

There may be a race between an introspection active response, a revoke event, and a cache write. Use generation/version/fencing or invalidation semantics so a stale response does not overwrite a newer state. Clearly define the consistency boundary and in-flight request behavior in the revoke SLO.

## 12. Spring Security: Composing Validation Layers

### 12.1. Resource Server Opaque-Token Support

Spring Security provides opaque token support via an introspector. Conceptual configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(introspector)));

    return http.build();
}
~~~

This configuration illustrates authentication and scope authorization. The application still needs to check audience/issuer/tenant/domain policy if not already enforced in the introspector or authorization layer.

### 12.2. OpaqueTokenIntrospector

The introspector is an extension point that receives a token and returns an authenticated principal/attributes/authorities after verification. It can be wrapped/decorated to add:

- Expected audience exact match.
- Required issuer/resource contract.
- Strict metadata type validation.
- Token class check.
- Tenant/sender binding.
- Metrics and safe reason codes.

Do not let exceptions contain the raw token or full introspection response.

### 12.3. Validation Order

A pipeline may be:

~~~text
1. Resolve Bearer token from Authorization header
2. Call trusted AS introspection (or approved cache)
3. Require active == true
4. Validate issuer and token class
5. Validate expected audience
6. Validate expiry and clock policy
7. Map scopes to authorities
8. Validate sender constraint if used
9. Apply tenant and domain/object authorization
10. Execute business action
~~~

Steps may be enforced across multiple components, but order and trust boundaries must be clear. Do not let controller/business code decode opaque tokens on its own.

### 12.4. Token Resolver and Transport

Standard HTTP APIs only accept Bearer tokens in the Authorization header. Disable URI query parameter and form body token transport unless there is a reviewed exception. Do not accept multiple credential transports simultaneously; do not fall back to query when the header is malformed.

### 12.5. Filter Chain and Multiple Resources

If one deployment serves multiple logical resources, expected audience must be mapped by trusted route/resource boundary. You can separate service/FilterChain or use a resolver/manager with clear policy mapping. Do not take expected audience from a caller-controlled header or untrusted Host header.

### 12.6. Unit and Integration Tests

- Valid active token, correct audience/scope.
- Inactive, expired, wrong issuer/audience.
- Missing/malformed audience.
- Insufficient scope.
- Tenant/object mismatch.
- AS timeout/caller 401/429/5xx.
- Cache hit/miss/revoke invalidation.
- Query token rejected.
- Exception/log redaction.
- Multiple Resource Servers sharing an issuer with different audiences.

## 13. Threat Model: Risks to Remember

### 13.1. Credential Theft and Replay

An opaque token is still a Bearer credential. Anyone possessing the token can replay it within its allowed lifetime and audience/scope. Protect the token at every point: issuance response, Client storage, transport, logs, traces, cache, support workflows, and backups.

### 13.2. Cross-Resource Replay / Confused Deputy

If an RS only checks active or a wildcard audience, a token intended for one API may be accepted at another API. Exact audience validation, least privilege, token exchange, and downstream policy help maintain the resource boundary.

### 13.3. Token Leakage via URL/Logs

Do not put access/refresh tokens in query, path, fragment, redirect, or analytics. URLs can appear in browser history, Referer, proxy/CDN/WAF logs, APM, and tickets. Use the Authorization header over TLS and redaction at the source.

### 13.4. Introspection Abuse

If the introspection endpoint does not require caller authentication or returns overly broad metadata, an attacker can enumerate token state or obtain PII/permission metadata. Use authenticated RS identity, authorization, rate limiting, response minimization, and monitoring.

### 13.5. Cache Poisoning/Staleness

A cache key missing issuer/resource context can cause privilege bleed. Overly long TTL slows revocation; mistakenly negative-caching technical errors can cause an outage. Bind cache to token/resource/policy and a hard freshness deadline.

### 13.6. Client Secret Compromise

A secret shared across multiple Clients enlarges the blast radius. Each Client/RS caller needs its own credential, least privilege, rotation, audit, and secret manager.

### 13.7. Multi-Tenant Isolation

A correct audience does not prove a correct tenant. The RS must obtain tenant identity from a trusted context and check the tenant/object relationship; do not trust caller-selected headers.

### 13.8. Sender-Constrained Tokens

DPoP or mTLS can reduce replay by binding the token to a proof/certificate. This is an additional control; it does not replace audience, scope, expiry, or authorization. The RS must verify proof/binding according to the protocol.

### 13.9. Security Controls by Layer

| Layer | Key Controls |
|---|---|
| AS issuance | Client/grant/resource authorization, least scope, expiry, sender binding. |
| Token store | High entropy, safe lookup, atomic revoke, encryption/access control. |
| Client | Secure storage, header transport, no logging, bounded refresh. |
| RS | Introspection, issuer/audience/scope/exp, tenant/object authorization. |
| Network | TLS, hostname verification, mTLS where appropriate. |
| Cache | Resource-bound key, hard TTL, invalidation/fencing. |
| Observability | Redaction, bounded labels, no raw tokens. |
| Operations | Rotation, revoke runbook, incident response, DR validation. |

## 14. Observability: Measuring What Needs to Be Measured

### 14.1. Suggested Metrics

| Metric | Type | Meaning |
|---|---|---|
| oauth_introspection_total | Counter | Introspection count by bounded outcome. |
| oauth_introspection_duration_seconds | Histogram | AS dependency latency. |
| oauth_introspection_errors_total | Counter | Timeout/caller-auth/429/5xx/malformed. |
| oauth_token_cache_total | Counter | Cache hit/miss/expired/invalidation. |
| oauth_audience_validation_total | Counter | Match/mismatch/missing/malformed. |
| oauth_scope_authorization_total | Counter | Allow/deny by action class. |
| oauth_revocation_detection_seconds | Histogram | Revoke propagation to RS. |
| oauth_token_issued_total | Counter | Issuance by bounded grant/resource cohort. |

Metric names are illustrative conventions; choose naming according to your telemetry platform. Labels must be bounded and not contain raw tokens, subjects, arbitrary tenants, or full URLs.

### 14.2. Separating Authentication and Authorization Metrics

Do not merge audience mismatch, inactive token, insufficient scope, and business denial into a single authentication failure. Separating outcomes helps distinguish security attacks, Client misconfiguration, AS outages, and domain policy.

### 14.3. PromQL Examples

~~~promql
sum by (resource_server) (
  rate(oauth_introspection_errors_total[5m])
)
~~~

Audience mismatch ratio:

~~~promql
sum by (resource_server) (
  rate(oauth_audience_validation_total{result="mismatch"}[5m])
)
/
clamp_min(
  sum by (resource_server) (
    rate(oauth_audience_validation_total[5m])
  ),
  0.000001
)
~~~

Only use the query when the metric records one final outcome per attempt, label cardinality is controlled, and scrape freshness is monitored.

### 14.4. Logs and Traces

Only log safe metadata: service/resource alias, bounded outcome, status class, duration, config revision, and correlation ID. Do not log raw tokens, Authorization headers, introspection request bodies, full responses, or stable token fingerprints.

Redaction should happen at the SDK/source before export, followed by defense-in-depth at the collector/backend. Dashboard masking does not guarantee raw data has disappeared from queues, archives, and backups.

### 14.5. Synthetic Probes

Use synthetic credentials/test identities to verify:

- Active token with correct audience is accepted.
- Wrong audience is rejected.
- Missing/malformed audience is rejected.
- Revoked token is rejected within the SLO.
- AS outage/cache miss fails closed.
- Cache hit does not cross-resource.
- No raw token in logs/traces.
- All regions/instances use the right config.

Do not use production bearer tokens to test telemetry redaction.

## 15. Operations and Runbook

### 15.1. Before Production Rollout

- AS introspection endpoint and caller authentication tested.
- Resource catalog/audience and scope mapping have owners.
- RS validation pipeline complete.
- Cache TTL/revoke freshness budget finalized.
- AS/DB/connection pool capacity has headroom.
- Timeout/retry/circuit breaker/bulkhead configured.
- Metrics/dashboards/alerts and on-call runbook ready.
- Synthetic negative tests pass.
- Log/trace redaction proven.
- Rollback and DR recovery rehearsed.

### 15.2. When RS 401 Responses Spike

1. Distinguish invalid token from AS dependency/caller-auth failure.
2. Check token acquisition/expiry/refresh and Client transport.
3. Check issuer, audience, scope, tenant, and clock skew.
4. Check AS introspection endpoint/credentials/TLS.
5. Check cache staleness, negative cache, and replica lag.
6. Check config revision/filter chain.
7. Keep fail closed; do not turn off auth or widen scope for a quick fix.
8. Run synthetic tests and verify all regions.

### 15.3. When Revoke Does Not Take Effect on Time

- Confirm AS revoke commit and token/grant/family semantics.
- Check positive cache TTL and invalidation event.
- Check L1/L2 cache, replica lag, and in-flight response.
- Check multi-region propagation and stale cache restoration.
- Measure last RS acceptance and last rejection.
- Invalidate/fence per policy; do not reset TTL.
- If the SLO is violated, stop rollout/high-risk usage and handle as an incident.

### 15.4. During an AS Outage

- Circuit breaker/bulkhead protects the AS.
- Cache hits are only used within the approved freshness/expiry budget.
- Cache miss/expired without trusted proof fails closed.
- Do not fall back to a JWT validator if the token format/route is not permitted.
- Do not turn timeout into active:false.
- Do not cause a retry storm.
- Monitor recovery and cold-cache load.

### 15.5. When a Token Leaks

- Stop the source generating the leak.
- Identify token/grant/resource/scope/lifetime and where it was stored.
- Revoke token/grant/family per incident scope.
- Rotate refresh token/client secret/key if involved.
- Verify all RS/regions reject.
- Lock down, redact, and purge logs/exports/backups per retention/legal policy.
- Check replay and resource actions using safe correlation.
- Reissue credential/session and update regression tests.

## 16. Migration from JWT to Opaque

### 16.1. Migration Is an End-to-End Change

Migration involves:

- AS token issuance format and per-client/issuer capability.
- Client libraries/SDKs and everywhere access tokens are parsed.
- RS validation paths, introspection clients, and authorization policy.
- API Gateway, service mesh, and downstream consumers.
- Cache, DB, AS capacity, and revocation.
- Observability, alerting, runbooks, and incident response.
- Partner/mobile versions, rollout owners, and rollback.

Do not assume the AS supports per-client format switching; this capability depends on implementation/vendor. Verify the contract before designing cohorts.

### 16.2. Rollout Steps

~~~mermaid
flowchart TD
    I["Inventory Clients and consumers"] --> A["Verify AS format capability"]
    A --> R["Deploy RS opaque validation"]
    R --> T["Test audience/scope/cache/revoke"]
    T --> C["Upgrade Client: opaque handling"]
    C --> K["Internal canary"]
    K --> G{"Security and SLO gates pass?"}
    G -->|No| B["Freeze / rollback issuance"]
    G -->|Yes| W["Promote next Client cohort"]
    W --> D{"All cohorts and token lifetimes drained?"}
    D -->|No| W
    D -->|Yes| L["Retire legacy path with review"]
~~~

### 16.3. Client Inventory

Record every Client, grant, owner, audience, scope, token lifetime, RS consumers, traffic, regions, JWT parsing, shared libraries, mobile/partner version, and rollback owner. Clients without an owner or with unclear consumers should not enter a cohort.

### 16.4. Coexistence

The RS must support required formats before the AS issues the new format. Routing must be deterministic by trusted issuer/route/config. If a validator fails, do not fall back to another validator. Common authorization policy must preserve equivalent audience/scope/tenant semantics.

### 16.5. Canary and Promotion Gates

Canary must go through token issue, API calls, refresh, expiry, and revoke. Monitor auth success/denial, audience/scope correctness, introspection latency/errors, cache hit/miss, AS/DB load, revoke SLO, and Client crash/retry. Do not promote when traffic/sample is insufficient, before completing a lifecycle cycle, or when telemetry is unreliable.

### 16.6. Rollback

Rolling back issuance does not mean removing the validator. If opaque tokens have been issued and are still active, the RS still needs to validate them until they expire/revoke/drain. Keep the JWT path for legacy tokens/ID tokens still in use. Remove validators/keys only after inventory, token lifetime, refresh sessions, and consumer coverage prove there is no remaining dependency.

## 17. Anti-Patterns to Avoid

| Anti-pattern | Why Dangerous | Right Approach |
|---|---|---|
| Client decodes opaque access token | Violates opaque contract and creates coupling. | Treat token as a Bearer credential; use API/ID token for its proper purpose. |
| RS only checks active | Skips audience/scope/tenant. | Full validation and domain authorization. |
| No audience check | Cross-resource replay/confused deputy. | Expected audience exact match. |
| Scope replaces audience | Permission is used on the wrong resource. | Two independent axes. |
| Wildcard audience | Excessively wide blast radius. | Narrow resource identifiers. |
| Token in query parameter | Browser/log/referrer leakage. | Authorization header over TLS. |
| Forwarding token with wrong audience | Downstream receives a credential not intended for it. | Token exchange or workload identity. |
| Validator fallback on error | Format confusion/downgrade. | Deterministic routing, fail closed. |
| Cache key by subject | Cross-token/resource privilege bleed. | Bind token, issuer, resource, policy context. |
| Cache TTL too long | Slow revocation. | Hard TTL per exp/revoke SLO. |
| Cache timeout as inactive | Confuses dependency error with token state. | Separate error class. |
| Introspection callers share secret | Wide blast radius/hard rotation. | Unique credential, least privilege. |
| Logging raw token/introspection response | Credential/PII exposure. | Redaction at source, safe metadata. |
| Client refresh loop | AS overload and token family revoke. | Bounded retry, concurrency coordination. |
| Rollback immediately removes validator | Still-living old tokens are rejected or fall back wrongly. | Drain/revoke before retiring. |
| Treating internal network as trust | Lateral movement and token forwarding. | TLS/mTLS, audience, least privilege. |

## 18. Architectural Decisions: Guiding Questions

### 18.1. Choosing Token Format

- Does the AS need centralized token state/revocation?
- Can the RS tolerate introspection latency and dependency?
- Does the AS have sufficient capacity, availability, and multi-region consistency?
- Can JWT local validation accept stale claims until expiry?
- Are sender-constrained tokens or policy updates needed?

### 18.2. Designing Audience and Scope

- Which Resource Server is the intended recipient?
- What is the canonical resource identifier and who is its owner?
- Does the AS authorize resource indicators?
- Does introspection return audience or enforce resource-specific binding?
- What are the scope namespace and action mapping?
- Where is tenant/object policy enforced?
- Is multi-audience truly necessary?

### 18.3. Designing Lifecycle

- How long is the access token lifetime per risk?
- What are the refresh token rotation/reuse semantics?
- Revoke token, grant, or family?
- What is the revoke freshness SLO?
- Do cache TTL/invalidation meet the SLO?
- How do logout/disable/compromise affect regions?

### 18.4. Designing Resilience

- What are the timeout/connection pool/retry/bulkhead/circuit breaker budgets?
- What is AS outage and cold-cache behavior?
- Does cache miss fail closed?
- How are replica lag/invalidation loss detected?
- How does DR restore preserve revoked state?
- How does on-call distinguish inactive from dependency error?

### 18.5. Designing Client and Operations

- Does the Client parse/decode the access token?
- Where is the token stored, and who can read it?
- Does the token appear in URLs/logs/traces/analytics?
- Does Client refresh have concurrency/idempotency handling?
- Are inventory, owners, migration state, runbook, and rollback plan in place?
- Have synthetic tests proven wrong audience/revoke/AS outage behavior?

## 19. Comprehensive Exercises and Self-Check Questions

### 19.1. Conceptual Questions

1. What is an opaque access token and how must the Client handle it?
2. How does opaque differ from JWT in validation, revocation, and data exposure?
3. How do the four roles Resource Owner, Client, AS, and RS differ?
4. How do issuer, subject, client ID, audience, scope, tenant, expiry, and active differ?
5. Why does active true not mean the request is allowed?
6. How does the introspection endpoint differ from the access token's audience?
7. What information does RFC 7662 provide and which fields depend on the AS profile?
8. What does an RFC 8707 resource indicator help with?
9. Why does a Client requesting a resource not mean the AS must grant it?
10. Why can refresh tokens and ID tokens not be used in place of access tokens?

### 19.2. Security and Lifecycle Questions

11. Why must audience and scope be checked independently?
12. When can multi-audience be acceptable?
13. Why should an Orders token not be forwarded to Payments?
14. What problem does token exchange solve?
15. What race conditions can refresh token rotation create?
16. How does revoke commit differ from last RS rejection?
17. Why do opaque tokens still carry replay risk?
18. How do DPoP/mTLS help reduce replay and which controls do they not replace?
19. Why should tokens not be transmitted in a query string?
20. Why does an AS introspection caller need a separate credential?

### 19.3. Operational Questions

21. Which contexts must a cache key bind to?
22. Why not cache by subject/client ID?
23. Which deadlines must bound the hard TTL?
24. Distinguish active false, caller 401, timeout, 429, and 5xx.
25. What behavior is required for AS outage/cache miss?
26. How to avoid retry storms/cold-cache stampedes?
27. Which metrics indicate the introspection dependency is degrading?
28. Why does zero audience mismatch not prove the validator works?
29. When a token leaks, what containment/revoke/purge steps must be taken?
30. Why does rolling back issuance differ from rolling back validation?

### 19.4. Practice Exercise A — Draw the System Map

A system has a browser BFF, mobile Client, Orders API, Payments API, AS, and two regions. Draw token issuance, introspection, audience, scope, refresh, revoke, cache, and downstream calls. Clearly mark trust boundaries, secrets, and where tokens can be stored.

### 19.5. Practice Exercise B — Classify Request Outcomes

Given a token introspection response with active true, audience payments-api, scope payments:read. Classify the outcome when:
- Calling Payments GET.
- Calling Payments refund.
- Calling Orders GET.
- Calling Payments GET with a tenant mismatch.
- Calling Payments GET when the AS cache entry has exceeded the freshness deadline.

Explain authentication, audience, scope, tenant, and dependency behavior separately.

### 19.6. Practice Exercise C — Capacity and Cache

An RS receives 8,000 requests/s, 25% of requests use opaque tokens, and cache hit ratio is 92%. Calculate introspection misses/s under the simple model. Then evaluate cold start, token churn, concurrent misses, retries, and multi-region load.

### 19.7. Practice Exercise D — Revocation Incident

A token has been revoked at the AS, yet one region still accepts it from cache. Identify cache TTL, invalidation, replica lag, in-flight writes, config generation, and how to measure last RS rejection. Write a runbook and regression tests.

### 19.8. Practice Exercise E — Migration

A legacy Client decodes JWTs to extract role and tenant; the AS can issue opaque tokens. Build an inventory, refactor the Client, deploy RS coexistence, test audience/scope parity, canary, roll back issuance, and drain tokens. State the conditions before removing the JWT path.

## 20. Summary of the Concept Map

~~~mermaid
flowchart TB
    FORMAT["Token format<br/>Opaque vs JWT"] --> ISSUE["AS issuance<br/>client + grant + resource + scope"]
    ISSUE --> STATE["Token state<br/>store + exp + revoke + rotation"]
    STATE --> PRESENT["Client presentation<br/>secure storage + Bearer transport"]
    PRESENT --> VALIDATE["RS validation<br/>introspection + issuer + audience"]
    VALIDATE --> PERMISSION["Authorization<br/>scope + tenant + object policy"]
    PERMISSION --> API["Business operation"]
    VALIDATE --> CACHE["Cache / resilience<br/>key + TTL + invalidation"]
    CACHE --> VALIDATE
    STATE --> OBS["Observability / operations"]
    VALIDATE --> OBS
    PERMISSION --> OBS
    OBS --> MIGRATE["Incident / migration / rollback"]
~~~

A secure opaque token system relies on overarching principles:

1. The AS decides and stores token state; the Client treats the access token as an opaque credential.
2. The RS introspects over an authenticated channel and checks active along with issuer/resource metadata.
3. Audience and scope are two separate axes; tenant/object policy continues to be enforced.
4. Expiry, revoke, rotation, and replay protection must have clear semantics/SLOs.
5. Caching reduces load but must preserve resource context and a hard freshness deadline.
6. AS dependency failure must not be turned into active false or fail open.
7. Tokens, secrets, and introspection metadata must not leak into URLs/logs/traces.
8. Gateways/microservices do not forward tokens with the wrong audience; use token exchange or workload identity.
9. Spring Security is the framework enforcement point; business authorization still belongs to the domain layer.
10. Migration/rollback must account for already-issued tokens, refresh sessions, and active validation paths.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/)
