# Migrating from JWT to Opaque Tokens

**Migrating from JWT to opaque access tokens** means changing how a Resource Server (RS) verifies an access token: from typically validating the signature and claims locally to querying the **Authorization Server (AS) via token introspection under RFC 7662**, or using verified introspection metadata cached within policy limits. This is a change to authentication architecture, operations, performance, and the contract between the AS, RS, clients, gateways, and observability systems.

The goal of migration is not to replace a dot-separated token string with a random string. The goal is to choose a token model better suited to requirements for **revocation, metadata confidentiality, scope/audience governance, centralized state, and operability**, while keeping APIs, clients, and workloads running throughout the transition.

This lesson belongs to the **Migration** chapter, **Migrating from JWT to Opaque Tokens** topic, of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module helps you understand the opaque access token mechanism in OAuth 2.0, distinguish it from JWT, understand how the RS verifies validity via introspection, and manage scope, audience, expiration, revocation, caching, and fault tolerance to design a secure authentication system.

> **Migration principle:** Every accepted access token must be verified by **one explicitly configured trust path**. An unknown token, introspection timeout, or AS error must never automatically turn into an authenticated principal. Do not guess token type by parsing the string or relying on caller-supplied headers; do not fall back to a JWT decoder when introspection fails; do not skip issuer, audience, expiry, scope, tenant, or sender proof to make the migration "smooth."

**Scope:** OAuth 2.0 access tokens, AS/RS, Spring Security Servlet Resource Server, and phased rollout. The configuration/Java examples are illustrative and must be adapted to the actual Spring Security/Boot version and AS contract. OIDC ID tokens, refresh tokens, session cookies, and API keys are different credential types; do not automatically change them at the same time just because the access token is being migrated.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between a JWT access token and an opaque access token in how the RS verifies them.
2. Decide when migration brings benefits and when introspection costs outweigh the benefits.
3. Build an inventory for issuers, clients, APIs, gateways, token consumers, claims, and integrations.
4. Design an AS that issues opaque tokens, authenticates RS callers, and provides RFC 7662 introspection.
5. Allow legacy JWTs and new opaque tokens to coexist during the transition period without creating bypass paths.
6. Configure Spring Security for opaque tokens and preserve correct audience/scope/tenant authorization.
7. Plan for token lifetime, refresh, revocation, cache TTL, and propagation.
8. Execute canary, phased rollout, rollback, and handle tokens issued before cutover.
9. Monitor latency, AS QPS, cache hit, introspection errors, token acceptance, and security freshness.
10. Test positive/negative cases, outages, wrong audience, revoked tokens, cross-tenant access, and side effects.
11. Distinguish access tokens, refresh tokens, ID tokens, and token exchange when changing formats.
12. Define migration completion criteria and remove the legacy JWT path with evidence.

## 2. How Do JWT Access Tokens and Opaque Access Tokens Differ?

A **JWT** (usually a JWS-signed access token) carries a set of claims in the token structure. The RS can verify the signature using a trusted key/JWKS, and then check claims such as issuer, audience, expiration, and scope according to the profile.

An **opaque access token** is a credential for which the RS does not rely on parsing claims from the token string itself to verify. The RS sends the token to the AS introspection endpoint or uses a verified/cached result permitted by policy. The AS returns metadata such as `active`, `scope`, `client_id`, `sub`, `aud`, `exp` according to the contract and caller permissions.

| Aspect | JWT access token | Opaque access token |
|---|---|---|
| Form | Usually has header.payload.signature | Reference/identifier string without needing a public claims structure |
| RS verification | Signature + issuer/audience/expiry/claims | Introspection or verified cache |
| AS dependency on request | Usually does not require calling the AS for every token validation | Yes on cache miss/revalidation |
| Early revocation | Requires denylist/introspection/state check or short token lifetime | AS can return inactive; effectiveness depends on cache/propagation |
| Metadata privacy | Claims in JWT are readable if not encrypted; signature does not hide content | Token string does not self-disclose claims; metadata can still leak via introspection/logs |
| Latency | Usually local crypto/claims validation | Cache lookup or network + AS processing |
| AS outage | Can verify locally with cached keys, depending on key/trust state | Cache miss/expired usually cannot be verified |
| Revocation freshness | Depends on state/invalidation mechanism | More centralized, but cache TTL creates a stale window |
| Operations | Key rotation/JWKS, claims validation, clock skew | AS capacity, credentials, introspection, timeouts, caching |
| Token leakage | A Bearer JWT is still a replayable credential | An opaque Bearer token is also a replayable credential |

**Neither type is automatically safer in every situation.** A JWT can be abused if audience/issuer/scope are not checked; an opaque token can cause an AS dependency outage or stale cache if poorly designed. Opaque does not mean encrypted, unreplayable, or instantly revocable.

## 3. Why Do Organizations Consider Migrating to Opaque?

Valid reasons may include:

- **Centralized revocation:** The AS can mark a token inactive and the RS learns about it at the next introspection after cache expiration/invalidation.
- **Metadata minimization:** No need to put all internal claims into a bearer token that multiple components may read.
- **Centralized permission changes:** The AS can update scope/entitlement metadata without depending on claims signed at issuance time, according to system semantics.
- **Reduced JWT logic across many RSs:** RSs share an introspection contract and resource policy.
- **Token control by resource/client:** The AS returns metadata appropriate for the authenticated RS caller.
- **Support for dynamic token state:** Inactive, expiry, revoke, and client/subject context can be evaluated centrally.

### New costs

- Every cache miss can generate an outbound AS call.
- The AS becomes a critical dependency of the authentication path at the RS.
- Must manage RS introspection credentials, TLS, timeouts, rate limits, and availability.
- Cache TTL creates a trade-off between latency/AS load and revocation freshness.
- Multi-RS/multi-tenant cache keys and audience binding are complex.
- Debugging must distinguish an inactive token from an AS caller 401, timeout, 5xx, or malformed response.
- Capacity planning must account for total introspection traffic from all RSs.

**Migration only makes sense when its benefits solve an identified requirement and the organization is capable of operating AS introspection at the required reliability level.**

## 4. When Should You Not Migrate Immediately?

Consider keeping JWT or choosing a hybrid model if:

- The RS needs to operate offline for extended periods and AS connectivity is unreliable.
- The latency budget is too tight, the AS cannot meet the required QPS/p99, and caching cannot satisfy the revoke policy.
- There is no AS HA, introspection caller authentication, or observability mechanism.
- External consumers only support JWT claims and cannot be changed in a suitable timeframe.
- The API needs a trust model independent of AS runtime, such as workloads on partitioned networks.
- A unified audience/scope/issuer contract cannot be defined.
- There is no inventory yet of services that decode JWTs directly.
- Business requirements around revocation are unclear; opaque tokens do not solve this automatically if the RS caches positive state for too long.

One option is **JWT with a short access-token lifetime, audience restriction, key rotation, and a revocation strategy**; another option is **opaque for APIs needing centralized revocation, JWT for offline workloads**. Clearly document each profile and do not accept cross-profile credentials outside the contract.

## 5. Distinguishing Access Tokens, Refresh Tokens, and OIDC ID Tokens

Migrations often fail when teams replace every token in the system with a single format.

| Credential | Purpose | Changes during access token migration? |
|---|---|---|
| OAuth 2.0 access token | Calling a Resource Server | **Primary target** of this lesson |
| OAuth 2.0 refresh token | Requesting a new access token from the AS | May already be opaque; keep lifecycle/rotation/reuse detection under its own policy |
| OpenID Connect ID token | Authentication assertion for the client/RP | **Do not automatically change** to opaque; OIDC ID tokens are usually JWT per the OIDC contract |
| Authorization code | Exchanged at the token endpoint | Not an access token; single-use, short-lived |
| Session cookie | Session between browser and BFF | Does not automatically change just because the access token changes format |
| API key | API/client credential under a separate contract | Migrate separately; do not call it an OAuth access token |
| Token exchange result | New access token for a downstream audience | Must have correct audience/scope/delegation; may be opaque per AS policy |

**Do not pass an opaque access token where an OIDC ID token is expected**, or vice versa. A client application may need an ID token to verify user login in the RP; an API resource server needs an access token to authorize requests. These are two different trust contracts.

### Refresh tokens

If the AS already issues opaque refresh tokens, a JWT→opaque access token migration **does not necessarily require changing the refresh token**. However, check:

- Refresh response `token_type`, access token lifetime, scope, and audience.
- Refresh token rotation, reuse detection, and revocation family.
- Client secure token storage and refresh concurrency handling.
- Never put a refresh token into an API `Authorization` header.
- Never log the token response body.
- Token refresh must return the right audience/resource per AS policy.
- Logout/revoking access tokens and refresh tokens have separate semantics.

## 6. Pre-Migration Inventory: Finding Every Place Consuming JWTs

This is the most important step. You cannot migrate safely without knowing who is parsing, verifying, caching, logging, or forwarding JWTs.

### Inventory to build

| Component | Questions to answer |
|---|---|
| Authorization Server | Who currently issues JWTs? Can it issue opaque tokens? Does it support RFC 7662 introspection? |
| OAuth clients | Which clients request access tokens? Grant types? Any hard-coded JWT parser? |
| Resource Servers | Which services verify JWKS/local claims? Framework/library/version? |
| API gateway/ingress | Are there JWT plugins/policies checking claims before the RS? |
| BFF/mobile/web | Do they read access token claims to render UI/tenant/role? |
| Downstream services | Do they forward raw access tokens? Do they verify independently? |
| Batch/worker jobs | Do they store long-lived JWTs in queues/job payloads? |
| Service mesh/sidecar | Do authorization policies decode JWTs? |
| Audit/security tools | Do they parse JWTs to extract subject/audience? Do they log full tokens? |
| Cache/session | Do they key by subject, audience, or expiration from JWT payload? |
| Test fixtures | Are there tests that only generate signed JWTs? Contract mocks assuming JWT claims? |
| External partners | Do they depend on the JWT format per API contract? |

### Searching methodically

Use code search, config review, dependency inventory, and runtime telemetry within authorized scope to find:

- JwtDecoder, JwtAuthenticationConverter, JWKS URI, JWK cache.
- Authorization header parsing, splitting by dots, Base64URL decoding.
- claims, subject, audience, issuer, scope, expiration read from the access token.
- Gateway policies like jwt-auth, validate-jwt, JWT authorizer.
- Log patterns containing common JWT prefixes or token payloads.
- Custom Authentication/principal converters.
- Client-side access token parsing.
- Token cache keys/claim-dependent routing.

**Do not rely on regex searching for JWT strings as the sole inventory**: a consumer may use a library without containing the letters jwt in source. Both runtime configuration and external integrations must be verified.

## 7. Mapping the Current and Target Contracts

Before editing code, document a **migration contract** for each API/resource profile:

| Attribute | Current JWT | Target opaque | Compatibility decision |
|---|---|---|---|
| Issuer | Trusted AS issuer | Same or allowlisted new issuer | Keep issuer? |
| Audience | orders-api | orders-api | Keep same resource identity if appropriate |
| Subject | subject claim | Introspection subject | Stable mapping, do not change identity semantics |
| Client | authorized party/client ID per profile | Introspection client ID | Define canonical field |
| Scope | scope claim or scp | Introspection scope | Standardize mapping and case |
| Tenant | tenant_id claim/custom | Introspection attribute or domain lookup | Trusted source, required/optional |
| Expiration | exp | exp metadata | Same time unit/clock policy |
| Roles/permissions | Custom claims | Scope/entitlement/permission lookup | Do not automatically map roles to scopes |
| Sender binding | cnf/mTLS/DPoP | Introspection metadata + request proof | Verify current request proof |
| Revocation | Existing strategy | AS inactive/cache invalidation | Set freshness SLO |
| Cache | JWT/JWK cache | Introspection positive cache | TTL/exp/revoke policy |
| Error semantics | Invalid signature/claims | Inactive vs unknown AS failure | Public error mapping |
| Client auth | JWKS public key validation | RS authenticates to introspection endpoint | mTLS/private_key_jwt/Basic per policy |

**Do not assume JWT claims and introspection responses are identical.** RFC 7662 allows metadata to depend on AS policy; audience, issuer, expiration, and tenant metadata may be absent if the AS does not issue/support them. If the RS needs a field to authorize, the contract must require it and the validator must check it; missing required fields must fail closed.

## 8. Target Architecture: AS Issues Opaque, RS Introspects

```mermaid
flowchart TD
    CLIENT["OAuth client / BFF"] --> TOKEN["AS token endpoint"]
    TOKEN --> OPAQUE["Opaque access token"]
    CLIENT --> API["Resource Server"]
    API --> FILTER["BearerTokenAuthenticationFilter"]
    FILTER --> CACHE{"Verified introspection cache"}
    CACHE -- "fresh hit" --> POLICY["Validate resource policy"]
    CACHE -- "miss/expired" --> INTROSPECT["Authenticated introspection request"]
    INTROSPECT --> AS["Trusted Authorization Server"]
    AS --> RESPONSE["active + scope + aud + exp + subject metadata"]
    RESPONSE --> VALIDATE["Strict issuer/audience/expiry/tenant checks"]
    VALIDATE --> AUTH["Authentication + SCOPE authorities"]
    AUTH --> ACL["Method security / object ACL"]
    ACL --> DATA["Business resource"]
    AS --> REVOKE["Revoke / expiry / token state"]
    REVOKE --> CACHE
```

### Responsibilities

**AS:**

- Issue tokens with sufficient entropy, without carrying claims that must be kept confidential in the token string.
- Store/look up token state securely; protect tokens at rest per implementation.
- Authenticate RS introspection callers.
- Return only necessary metadata per the resource-server contract.
- Return `active:false` when the token is inactive/unavailable for the caller context.
- Have appropriate capacity, rate limiting, availability, and revoke semantics.

**RS:**

- Only call the configured trusted AS endpoint.
- Authenticate the RS caller (e.g., mTLS, private_key_jwt, or client auth per deployment).
- Validate response type/schema and resource binding.
- Map scopes to `SCOPE_...` using an agreed converter.
- Cache verified metadata per context/TTL policy.
- Fail closed when state is unknown.
- Enforce authorization at API/method/domain/object layers.

**Client:**

- Treat the access token as an opaque credential; do not decode claims to make permission decisions.
- Send the Bearer token only to the intended resource server.
- Do not log, persist, or expose the token unnecessarily.
- Handle refresh, logout, and error semantics per the OAuth contract.

## 9. RFC 7662 Introspection: The RS–AS Contract Must Be Clear

The RS sends the token to the configured endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <test-resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<synthetic-opaque-token>
```

Illustrative active response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-842",
  "client_id": "web-bff",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "exp": 1956528000
}
```

Minimal inactive response:

```json
{
  "active": false
}
```

**Values are synthetic examples only.** RFC 7662 defines active as the required response member; other metadata depends on the AS and token/profile. active=true does not by itself prove the token is valid for every RS. The RS must check audience/resource, issuer, expiration, scope, tenant, client/subject, and sender constraints per contract.

### AS HTTP 401 vs. active:false

- HTTP 200 with active=false: AS returned a conclusion that the token is inactive/unavailable in the caller context.
- HTTP 401 due to invalid RS introspection credentials: AS rejected the **RS caller**, not proving the user token is expired/revoked.
- HTTP 429/5xx, DNS/TLS/connect/read timeout: token state is **unknown**.
- Malformed JSON schema or active not being a boolean: protocol error; do not create a principal.

## 10. Authenticating the RS Caller to the Introspection Endpoint

Opaque migration turns the AS into a runtime dependency of the RS. The introspection endpoint **is not a public unauthenticated token lookup**.

Client authentication options depend on the AS deployment:

- Mutual TLS client authentication (and possibly certificate-bound token profiles).
- private_key_jwt client authentication.
- Client secret Basic or POST per AS registration when permitted; secrets must be managed/rotated securely.
- Workload identity/service credentials per platform contract.

### Requirements

1. Each RS has its own identity or appropriate security boundary.
2. The AS only allows introspecting tokens within the caller's authorized scope.
3. HTTPS endpoint with managed certificates/trust chain.
4. Do not obtain the introspection URI from the access token, untrusted issuer, query, or caller headers.
5. Credential rotation has an overlap/rollout plan and checks for HTTP 401 errors.
6. Rate limits/quotas per RS profile; prevent one RS from exhausting the AS.
7. Audit who introspects, with appropriate purpose and resource scope; do not log raw tokens.
8. Secrets/certificates/private keys must not be in source code, container images, or logs.

**Do not forward an unknown token to multiple AS endpoints to "see who accepts it."** That can leak the Bearer credential and turn the RS into a confused deputy/SSRF vector.

## 11. Coexistence Strategy: Old JWTs and New Opaque Tokens Coexisting Safely

Migration rarely switches all clients, the AS, and RSs at a single point in time. A **compatibility window** is usually needed in which:

- The AS still validates/maintains JWTs issued before cutover until expiry/revocation policy.
- The AS begins issuing opaque access tokens for selected clients or resource profiles.
- The RS supports only the configured trust paths.
- Gateways, BFFs, downstream services, and test fixtures are upgraded on schedule.
- Metrics separate legacy JWT traffic from new opaque traffic to track progress.

### Four coexistence strategies

| Strategy | Description | When appropriate | Risks/conditions |
|---|---|---|---|
| **API version split** | /api/v1 uses legacy JWT, /api/v2 uses opaque | Can change route/client contract | Route must be trusted config; do not let caller choose verifier arbitrarily |
| **Separate RS/resource profile** | Legacy RS and new RS have separate trust policies | Can deploy side-by-side/blue-green | Duplicate infrastructure, downstream routing, and data migration |
| **Trusted AS introspection for both** | RS calls a configured AS introspection endpoint; AS can introspect both legacy JWT and new opaque | AS supports it and a single validation boundary is desired | Must understand AS semantics and capacity; not all ASs support this |
| **Explicit token/issuer profile routing** | Server-side policy selects the authentication manager by trusted resource/client profile | Multiple issuers/grants/resource profiles | Do not route based on unverified headers/queries/claims |

### Avoiding format sniffing

Do not write logic like:

```java
// Anti-pattern: token shape is not a trust decision.
if (token.split("\\.").length == 3) {
    return jwtDecoder.decode(token);
}
return opaqueIntrospector.introspect(token);
```

This has multiple problems: the shape is caller-supplied, JWT shape does not prove valid signature/issuer/audience, opaque tokens can have any characters/format, and routing logic is easily extended beyond the trust profile.

**If coexistence is needed, choose the trust path via server-side configuration**: API version/resource profile, AS-managed client registration/grant policy, or a single introspection endpoint with a clear contract. Every legacy JWT must still verify signature + issuer + audience + expiry + claims; every opaque token must be introspected and its response validated. Never use "try JWT first, if it fails then introspect" or "on introspection timeout decode JWT" as a fallback.

## 12. Designing Rollout by API/Resource Profile, Not by Token String

A simple and safe rollout can separate resource profiles:

```mermaid
flowchart TD
    REQ["Incoming protected request"] --> ROUTE["Trusted API/resource profile"]
    ROUTE --> OLD["Legacy profile: JWT validator"]
    ROUTE --> NEW["New profile: opaque introspector"]
    OLD --> J["Signature + issuer + aud + exp + scope checks"]
    NEW --> I["AS introspection + issuer/aud/exp/scope checks"]
    J --> ACL["Same domain authorization + tenant ACL"]
    I --> ACL
    ACL --> DATA["Business resource"]
```

**Route/resource profile is server-side configuration**, not a client-sent X-Token-Type header forcing a verifier. For example:

- /api/v1/** is the legacy API, accepting only JWTs under a specific issuer/audience profile.
- /api/v2/** is the new API, accepting only opaque tokens from a registered AS profile.
- An internal gateway route maps to the right RS/chain.
- When a client switches API versions, it requests an access token with the target resource's audience.

If the same endpoint must accept both token formats, use an **explicit server-side authentication manager strategy** with clear profile/issuer binding and exhaustive tests; do not write heuristic parsers. One option is AS introspection supporting both token families so the RS uses a single introspection trust path; other options require dedicated design with security review.

### Do not change business authorization

Whether JWT or opaque, the same API resource must keep:

- Same required scope/authority semantics.
- Same tenant binding, owner/ACL and domain rules.
- Same method-security policy.
- Same error confidentiality and audit semantics.
- Same idempotency and side-effect behavior for writes.

If the opaque response lacks a claim that the legacy JWT had, **do not automatically grant a default role**. You must explicitly decide whether that claim becomes a scope, a domain lookup, AS metadata, or is removed after security review.

## 13. Spring Security: Configuring an Opaque Resource Server

In Spring Security Servlet, an opaque token can be configured with an introspection URI and RS client credentials:

```java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(resourceServer -> resourceServer
                .opaqueToken(opaque -> opaque
                    .introspectionUri(
                        "https://auth.example.test/oauth2/introspect"
                    )
                    .introspectionClientCredentials(
                        settings.clientId(),
                        settings.clientSecret()
                    )
                )
            );

        return http.build();
    }
}
```

**Note:** The API DSL and overloads may vary by Spring Security version. If configured via Spring Boot properties, opaque token properties are typically placed under the resource-server opaquetoken namespace. Secrets must be resolved from a secret manager/environment binding, **never stored as literals in the repository**. The snippet above illustrates structure, not a paste-and-run config for every version.

### Scope mapping

Spring Security Resource Server typically maps OAuth scopes to authorities prefixed with SCOPE_, for example:

```text
scope: "orders:read orders:write"
  -> SCOPE_orders:read
  -> SCOPE_orders:write
```

Verify exact mapping and behavior when the AS response has no scope. **Do not automatically map all roles from JWTs to all scopes**; roles and scopes have different semantics. If a custom converter is needed, write tests for empty, duplicate, unknown, case mismatch, and separator formats.

### Configuring legacy JWT during the compatibility window

A separate filter chain can keep the JWT validator for legacy APIs, with explicit trusted issuer/JWK and audience validators. Only configured routes/profiles enter this chain. Illustrative structural example:

```java
@Bean
@Order(1)
SecurityFilterChain legacyJwtApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/v1/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain opaqueApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/v2/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

**This is a skeleton**: a real app must configure the decoder/introspector, issuer/audience validators, method security, CSRF/CORS/session policies, and a fallback chain. Check @Order, securityMatcher, and route coverage; a request not matching the intended chain may fall into another chain. Add tests ensuring /api/v1 does not accept opaque tokens and /api/v2 does not accept legacy JWTs, unless the contract explicitly permits it.

## 14. Spring Boot Properties for Opaque Tokens

A common property configuration form:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: <injected-from-secret-manager>
          client-secret: <injected-from-secret-manager>
```

These are **illustrative properties**; verify the exact property names, prefix, secret binding, and behavior of the project's Spring Boot version. Do not commit real secrets into YAML. If using a custom HTTP client to configure connect/read/pool timeouts, TLS, mTLS, or observation, ensure the custom introspector is actually wired into the SecurityFilterChain.

### Required configuration beyond properties

- Trusted AS URL/issuer/resource profile.
- RS client authentication and credential rotation.
- Strict introspection response validation.
- Required audience/resource identifier.
- Clock and expiration policy.
- Scope converter and method authorization.
- Positive cache TTL/max size/key context.
- Timeouts, retry budget, circuit breaker/bulkhead.
- Metrics/log redaction.
- Fail-closed error mapping.

## 15. Transitioning from JWT Claims to Introspection Metadata

A JWT may have custom claims read directly by services. When moving to opaque tokens, there is no guarantee that AS introspection will return all of those claims.

### Mapping example

| Current JWT claim | Target opaque introspection/domain | Decision |
|---|---|---|
| iss | iss or trusted AS profile | Verify exact issuer |
| sub | sub | Keep subject identity stable |
| aud | aud or resource binding from AS profile | Required if RS uses audience validation |
| exp | exp | Do not accept expired; cache must not exceed exp |
| scope | scope | Map to SCOPE_... |
| client_id / azp | client_id | Distinguish client from user |
| tenant_id | Introspection attribute or authoritative domain lookup | Do not take from caller header |
| roles | Domain entitlement/permission service or explicit scope policy | Do not automatically map broad roles to scopes |
| groups | Domain lookup/AS metadata if needed | Evaluate privacy/cardinality |
| email | Usually not needed for API authorization | Minimize PII |
| cnf | Sender binding metadata | Verify mTLS/DPoP proof on every request |
| jti | Token reference/internal identifier if contract needs | Do not log raw value as a label |

### How to transition properly

1. Identify where each claim is used and why.
2. Classify claims as serving **identity**, **authorization**, **routing**, **display**, or **audit**.
3. Identity claims like subject must have stable mapping.
4. Authorization claims convert into tested scope/entitlement or domain policies.
5. Routing claims must not be used before verifying trust context.
6. Display/UI claims can move to UserInfo/profile APIs if needed; do not make API authorization depend on email.
7. PII is returned only to RSs that truly need it, following least privilege.
8. Check missing/unknown claim fail behavior; never default allow.

**Do not try to recreate the entire JWT payload in the introspection response** if those claims are not needed for authorization. Opaque token migration is an opportunity to reduce data exposure.

## 16. Audience/Resource Binding Must Be Preserved Across Migration

A legacy JWT having audience orders-api does not mean the opaque target only needs active=true. AS introspection must provide resource context or an equivalent trustworthy contract so the RS can verify the token was issued for it.

### Test matrix

| Token | Receiving RS | Expected |
|---|---|---|
| aud=orders-api | Orders | May allow if active/scope/ACL pass |
| aud=billing-api | Orders | Deny |
| aud=orders-api | Billing | Deny |
| Multi-audience allowed by AS policy | One RS in audience | Allow only per scope/resource policy |
| Missing audience when RS contract requires | Orders | Fail closed |
| Unknown issuer | Orders | Deny, do not introspect arbitrary AS |
| Correct audience, wrong tenant | Orders tenant A | Deny per tenant binding/ACL |

If the AS uses resource indicators (RFC 8707), clients can request tokens for specific resources; the RS must still check resource binding per profile. **Audience does not replace scope**, and scope does not replace object ACLs.

## 17. Scope Migration: Do Not Escalate Privileges When Changing Converters

A common bug is when the old JWT converter reads roles=[ADMIN] and grants ROLE_ADMIN, whereas the opaque response only has scope=orders:read. If the team wants to preserve admin permissions, semantics must be defined explicitly rather than mapped implicitly.

### Rules

- Scope represents permissions granted to a client/resource/action per the AS contract.
- Role is usually a grouping/organizational assignment; not implicitly equivalent to scope.
- SCOPE_orders:read does not include SCOPE_orders:write unless explicit policy states so.
- ROLE_ADMIN does not automatically cross tenant boundaries.
- M2M client scope does not equal delegated user permission.
- Missing scope must deny actions requiring that scope.
- Unknown scope must not grant permissions just because the parser does not understand it.
- Normalization (case, whitespace, separator) requires a contract and tests.
- API method security must remain intact or be reviewed during migration.

### Compatibility table

| Legacy JWT authority | Target opaque authority | Can keep as-is? |
|---|---|---|
| SCOPE_orders:read | SCOPE_orders:read | Yes if semantics match |
| SCOPE_orders:write | SCOPE_orders:write | Yes if AS issues for right resource |
| ROLE_ADMIN | ROLE_ADMIN from domain identity | Only with explicit policy |
| Custom permissions claim | Explicit permission lookup/scope | Needs mapping + tests |
| Tenant admin claim | Tenant-scoped entitlement | Must not be globalized |

## 18. Handling JWTs Issued Before Cutover

A cutover does not make existing JWTs disappear automatically. You must define **when issuance stops**, **when acceptance stops**, and **when the legacy validation path is deleted**; these three milestones may differ.

### Token overlap plan

1. AS begins issuing opaque tokens for canary clients/profiles.
2. AS continues validating/maintaining already-issued legacy JWTs during the compatibility window.
3. RS accepts legacy JWTs only on configured profiles and performs full checks on signature, issuer, audience, expiry, and algorithm/key policy.
4. Clients refresh/reauthorize to obtain opaque access tokens per AS policy.
5. Monitor remaining legacy JWT usage by bounded client/resource class; do not record raw tokens.
6. When the last JWT expires/is revoked and consumers have migrated, disable legacy issuance.
7. After the approved grace period, remove the legacy acceptance path.
8. Remove old JWKS/key configuration only when no other consumers depend on them and rotation/retention policies allow.

### Token lifetime and grace period

If legacy JWTs have a maximum lifetime of 30 minutes, stopping issuance at T0 **does not mean** validation can be turned off at T0. Account for:

- Actual maximum access-token lifetime (not just the config value).
- Permitted clock skew/leeway.
- Refresh-token lifetime and client refresh behavior.
- Batch/job/deferred requests that may hold tokens longer.
- Mobile/BFF clients that do not update simultaneously.
- Legacy revocation/blacklist semantics.
- Gateway/mesh caches and rollout propagation.

**Do not extend JWT lifetime just to reduce refresh count during migration.** If legacy acceptance must be kept longer, document the risk window and removal deadline.

## 19. What About Already-Issued Opaque Tokens During a Rollback?

Rollback is more complex than turning the JWT decoder back on. During the canary, clients may have received opaque tokens and stored/refreshed them. If the RS reverts to JWT-only, valid in-flight opaque tokens will be rejected.

### Rollback options to design in advance

- Keep AS opaque issuance and the RS introspection path while rolling back business deployments, if the bug is in service code rather than the trust architecture.
- Roll back the RS release while **maintaining a compatible authn configuration** if the previous version supports it; verify beforehand.
- The AS can pause issuing opaque tokens to canary clients, but already-issued opaque tokens still must be handled until expiry/revocation per policy.
- The AS introspection endpoint can validate both legacy JWTs and opaque tokens if the AS supports it, via a compatible RS version.
- Only switch clients back to JWT issuance if the AS still supports the JWT profile and clients can refresh/reauth safely; **you cannot turn an already-issued opaque token into a JWT by changing config**.
- If opaque tokens must be revoked, use AS revocation/state policy; do not let the RS assume a token is invalid just because it cannot parse it.
- If no compatible path remains, user/client reauthentication and refresh token handling per the incident plan may be required.

### Rollback decision tree

```mermaid
flowchart TD
    ISSUE["Opaque migration issue detected"] --> TYPE{"Issue category?"}
    TYPE -- "Business release bug" --> KEEP["Keep trusted opaque auth path; rollback business code"]
    TYPE -- "RS introspection adapter bug" --> COMPAT["Deploy last known compatible RS introspection version"]
    TYPE -- "AS issuance/config issue" --> PAUSE["Pause new opaque issuance; retain state for already-issued tokens"]
    TYPE -- "AS outage" --> RES["Use verified cache only within approved TTL; cache miss fails closed"]
    TYPE -- "Security compromise" --> REVOKE["Revoke affected token/client family; deny compromised credentials"]
    KEEP --> VERIFY["Re-test active/inactive/audience/expiry and side effects"]
    COMPAT --> VERIFY
    PAUSE --> VERIFY
    RES --> VERIFY
    REVOKE --> VERIFY
    VERIFY --> DONE["Resume only after explicit release gate"]
```

**Do not use rollback to lower security controls**: do not fall back to unauthenticated, do not accept opaque tokens as API keys, do not trust subject/tenant from headers, and do not skip audience checks.

## 20. Client Migration: Stop Decoding Access Tokens on the Client

A client may currently be decoding the JWT payload to:

- Display name/email/user ID.
- Read tenant or roles to toggle UI buttons.
- Calculate expiration time locally.
- Choose an API endpoint by audience.
- Save profile data to local storage.
- Decide whether the user has admin privileges.

Opaque access tokens do not provide self-readable claims; moreover, **the client should never be the place making authorization decisions even when the old token was a JWT**.

### Client changes

- Treat the access token as an uninterpretable credential string.
- Use responses from login/UserInfo/profile APIs to display user identity, per OIDC/application contracts.
- Use server-side API responses/feature policies for UI; the server still enforces permissions.
- Store tokens in platform-appropriate secure storage; do not put tokens in analytics/crash reports.
- Use expires_in/token response metadata for client scheduling if provided by the AS; do not decode the access token.
- Refresh per token endpoint and rotation policy; handle refresh concurrency.
- Send the token only to the granted resource/audience.
- Handle 401/403/dependency errors per semantics; do not refresh infinitely on missing scope.
- Do not pass access tokens in URLs/query strings.
- Do not use opaque tokens as user IDs/session IDs.

### Mobile clients and offline behavior

If a mobile app needs offline profile/permissions, provide separate offline data with clear expiry/version/signature semantics; **do not turn the access token into UI data**. While offline, the UI can display cached data, but server-side authorization still governs online actions. Opaque token introspection does not make AS online availability optional for RS cache misses.

## 21. Phased Migration Process

A safe rollout has independent phases, each with entry criteria, exit criteria, telemetry, and a rollback plan. **Do not turn on opaque tokens for all clients before the RS and AS are ready.**

| Phase | Work | Exit criteria |
|---|---|---|
| 0. Discovery | Inventory consumers, JWT claims, API/gateway rules, issuers, grants, clients | No critical unknown token consumers remain; contract map approved |
| 1. AS readiness | Opaque issuance, token storage/state, RFC 7662, RS client auth, revocation | AS contract/integration tests pass; capacity and HA envelope known |
| 2. RS readiness | Introspector, response validation, scope/aud mapping, cache, timeouts | RS tests pass; no fail-open; observability and runbook ready |
| 3. Compatibility | Legacy JWT + target opaque paths coexist by trusted profile | Route/profile isolation and negative tests pass |
| 4. Client canary | Select small client/resource group to receive opaque | Canary success, no security regression, AS load within envelope |
| 5. Progressive rollout | Expand by client/tenant/resource cohorts | Each cohort meets SLO and authorization correctness |
| 6. Stop legacy issuance | AS stops issuing new JWTs for migrated profiles | Issuance metrics confirm no new legacy tokens |
| 7. Drain legacy acceptance | Wait for legacy JWTs to expire/revoke, handle remaining consumers | No valid legacy traffic remains in grace window |
| 8. Remove legacy | Remove decoder/JWKS/config/dependencies per ownership | Tests confirm legacy path is gone; rollback window closed |

### Phase 0 — Discovery

- Assign owners for the AS, each RS, client/BFF, gateway, and downstream consumers.
- Classify JWT access tokens by issuer, audience, signing algorithm, client/grant, and lifetime.
- Identify where custom claims, roles, tenant, subject, and client ID are used.
- Determine whether partners or service mesh verify JWTs outside application code.
- Record traffic baselines and token issuance/validation volumes.
- Define security requirements: revoke freshness, offline needs, p95/p99, AS availability.
- Select API/resource profiles suitable for migration; document retained JWT exceptions.

### Phase 1 — AS readiness

- Configure opaque token issuance per server-side client/resource policy.
- Ensure token entropy, uniqueness, lifecycle, expiration, revocation, and secure storage.
- Enable authenticated introspection with per-RS client identities.
- Define the response metadata contract: active, issuer, audience, scope, expiry, client, subject, and tenant/sender binding when needed.
- Test active false, malformed tokens, caller auth failures, rate limits, and outages.
- Capacity test the AS and datastore with synthetic tokens.
- Set up audit/metrics and secret/certificate rotation.
- Do not issue opaque tokens to a cohort if the AS does not yet meet introspection/availability requirements.

### Phase 2 — RS readiness

- Add OpaqueTokenIntrospector or an adapter that validates responses.
- Configure trusted endpoint, RS caller auth, and finite connect/read/overall deadlines.
- Check audience/issuer/expiry/tenant and scope mapping.
- Design cache TTL per expiration and revoke SLO.
- Configure circuit/bulkhead/retry as fail-closed.
- Instrument remote attempts, logical verification, cache, errors, and latency.
- Check method security/object ACLs and side effects.
- Test raw Bearer through the filter to an AS stub, not just mocked Authentication.
- Prepare dashboards/runbooks/rollback.

## 22. Choosing Canary Cohorts and Feature Flags Properly

A good canary must be **small, representative, and isolatable**. For example, select an internal BFF client, one API resource, and a group of synthetic/test tenants first; then open to a group of internal clients with clear owners.

### Cohort criteria

- Identifiable by **server-side client registration/profile**.
- Has test coverage for the cohort's grant types and scopes.
- Has an owner/rollback contact.
- Does not include un-upgraded external partners.
- AS has dedicated capacity or a clear quota.
- Can halt opaque issuance for the cohort without breaking other cohorts.
- Has sufficient telemetry to distinguish legacy JWTs from target opaque tokens.

### Feature flags

- Flags reside only in trusted server/AS configuration or deployment control planes.
- Do not take flags from untrusted request parameters/headers.
- Flags determine **token issuance policy/profile**, not permissions by themselves.
- Flags have an owner, audit trail, effective time, and rollback procedure.
- Do not enable globally for all clients via a single config without a canary.

### Is there an OAuth standard for a parameter selecting token format?

OAuth 2.0 core does not define a mandatory universal parameter for a client to request a "JWT" or "opaque" access token. An AS may have an extension/vendor parameter, which must be documented and security-reviewed. It is usually better to select format via **AS-side client/resource registration policy** so callers cannot arbitrarily force a different trust model.

## 23. Dual-Run/Shadow Validation: Useful, but Must Be Bounded

You may want to compare legacy JWT decisions and opaque introspection decisions before cutover. This is only useful if **the AS can introspect legacy JWTs** or there is a trusted shadow verifier, and if shadow traffic is permitted.

### Shadow principles

1. The primary authentication path remains the legacy JWT validator during the shadow phase.
2. Shadow introspection only produces telemetry/decision comparisons; **do not replace Authentication, do not grant permissions, do not write side effects**.
3. Only send tokens to a configured AS introspection endpoint authorized to receive them.
4. Do not invoke shadow on every request if the AS lacks capacity; sample under a bounded policy.
5. Do not log tokens, raw introspection responses, or principal PII.
6. Compare required attributes: active/inactive, audience, scope, expiry, subject/client identity, tenant.
7. Classify mismatches: contract gap, converter difference, clock skew, AS policy, stale state.
8. Stop shadow when mismatches are not understood or AS load exceeds budget.
9. Shadow results must not be used to "compensate" for the primary path on errors.
10. Once sufficient evidence is gathered, switch the canary cohort to the opaque primary path and test directly.

### Do not do this

- Send JWT/opaque tokens to multiple unauthorized ASs.
- If JWT validation fails, introspect as a "retry" with unclear issuer/resource.
- If introspection fails, "retry" the JWT decoder with an unknown token.
- Choose JWT/opaque verifier by counting dots.
- Let shadow decisions alter authorization without a release gate.

## 24. Client Canary: Switching Issuance Without Unexpected Semantic Changes

The AS can issue opaque access tokens for a client registration/resource profile. Clients typically still receive a token response per the OAuth contract, but the access token string can no longer be decoded.

### Client canary checklist

- Client uses the token as a Bearer credential without parsing the payload.
- Token endpoint responses retain required contract fields such as token_type, expires_in, scope when returned by the AS.
- Resource/audience requests target the right API.
- Refresh token lifecycle/rotation does not change outside approved scope.
- Client does not store access tokens in analytics/crash logs.
- Client handles 401 invalid_token, 403 insufficient_scope, and dependency errors properly.
- Client does not enter a refresh loop when AS introspection caller credentials are wrong.
- Client does not send tokens to APIs with a different audience.
- BFF/downstream does not forward access tokens to the wrong resource.
- UI identity/profile comes from OIDC/UserInfo or app API contracts, not from decoding access tokens.

### Canary acceptance

A cohort is expanded only when:

- Valid request success/latency meets targets.
- Expected invalid/inactive/wrong audience/scope cases are all denied.
- AS introspection QPS/latency/error rate stays within the capacity envelope.
- Cache/revocation freshness meets SLO.
- Zero cross-tenant data/side effects.
- Zero credential/PII leaks in logs/metrics/traces.
- No unknown consumers causing incidents.
- Rollback has been tested in a test environment.

## 25. Progressive Rollout: Conditional Cohort Expansion

There is no need for a single all-or-nothing canary. Expand through cohorts that can be rolled back independently:

```text
Cohort 0: internal synthetic/test client
Cohort 1: internal BFF + one API resource
Cohort 2: small internal user group
Cohort 3: selected low-risk tenants
Cohort 4: broader tenant/client population
Cohort 5: all eligible clients for resource profile
```

Percentages, if used, should be based on client/traffic counts and isolation capability. **Do not randomize per request** causing the same client/token to alternate between two token formats if client and RS state do not support it; prefer pinning by client/resource cohort for stable behavior.

### Gates between cohorts

| Gate | Condition to proceed |
|---|---|
| Token issuance | Opaque issued to the right cohort, right audience |
| RS validation | Introspection active/inactive/unknown classified properly |
| Authorization | Scope/tenant/ACL unchanged outside contract |
| Performance | AS QPS, p95/p99, cache hit, pool within capacity |
| Revocation | Revoke-to-deny within SLO |
| Resilience | AS outage/cache miss fails closed |
| Privacy | No token/secret/PII leaks |
| Support | Client errors/support tickets within threshold |
| Rollback | Fallback path tested and does not orphan opaque tokens |

If a gate fails, **hold the current cohort or roll back the specific profile**; do not expand just to "gather more data" while a security bug exists.

## 26. Gateways, Service Mesh, and Policy Engines Must Migrate Too

A system may have migrated RS code to opaque while the gateway still verifies JWTs before requests reach the RS. Then opaque tokens get rejected at the edge, or a legacy gateway accidentally continues accepting JWTs beyond the plan.

### Components to check

- API gateway authentication plugins/policies.
- Ingress controllers and WAF rules.
- Service mesh authorization policies/sidecars.
- API management platforms.
- Edge token cache/introspection integrations.
- Internal service-to-service authn.
- Rate limiters keyed by subject/client.
- Audit and fraud systems that read JWT claims.

### Options

1. **Gateway introspection:** Gateway calls AS introspection; needs cache, caller auth, timeouts, capacity, and revocation freshness equivalent to the RS.
2. **Gateway pass-through:** Gateway only protects transport/rate limits; RS verifies opaque tokens. Ensure the gateway does not trust caller-supplied identity headers.
3. **Dedicated auth service:** An internal service introspects/validates; requires designing trust between gateway and auth service, signed/secured internal context, replay and audience constraints.
4. **Separate legacy/new routes:** JWT gateway policy applies only to the legacy profile; opaque routes go to the right RS/auth path.

**Do not let the gateway accept an opaque token just because it cannot parse a JWT.** Do not remove JWT verification at the edge if the RS is not actually protected yet; also do not let both the gateway and RS call introspection on every request without accounting for load/cache.

### Identity headers

If a gateway injects headers like subject, client ID, tenant, or scope after authn, those headers must be protected by network trust/mTLS, overwrite any client-sent values, and the RS must only trust the authenticated source. During opaque migration, clients must not be allowed to send forged headers to replace introspection metadata.

## 27. Downstream Service Calls and Token Exchange

An old JWT may have been forwarded across multiple services. After migration, forwarding an opaque token **is not automatically valid**: the token may only have the first API's audience.

### Checking each call graph

```text
Client -> Orders API -> Billing API -> Ledger API
        T_orders      ?              ?
```

If T_orders has audience Orders, do not forward it to Billing or Ledger just because legacy JWTs previously had broad aud claims. Determine:

- Which API is the token's resource audience.
- Which service acts as an OAuth client when calling downstream.
- Whether there is a delegation/on-behalf-of requirement.
- Whether RFC 8693 Token Exchange is used.
- Whether scope/resource is minimized per least privilege.
- Downstream token lifetime/revocation/actor chain.
- Do not turn a user token into a client-credentials token in a way that loses actor semantics.
- Do not log raw tokens in distributed traces.

### Token exchange

A service can exchange an incoming token for a new token for a downstream resource, if the AS supports it and policy permits. The new token needs the right Billing/Ledger audience, narrow scopes, and clear subject/actor delegation. Token exchange is an **authorization protocol**, not copying/renaming an opaque string.

**Do not introspect another AS's token using Orders RS credentials** unless trust federation and authorization contracts permit. Each trust domain/resource must have a configured profile.

## 28. Refresh Tokens and Client Concurrency During Migration

When multiple requests simultaneously receive 401 or the access token is near expiry, a BFF/mobile client may send multiple concurrent refresh requests. Opaque access tokens do not solve this race automatically.

### What to design

- Single-flight refresh per session/client/token family.
- Refresh token rotation and reuse detection per AS policy.
- Atomic persistence: only one new refresh response is written.
- Handle stale responses arriving after newer responses.
- Client retries of the original request must be bounded and idempotent.
- Do not refresh on 403 insufficient_scope; the user/client needs different consent/authorization policy.
- Do not refresh infinitely when the RS's AS introspection endpoint is unavailable.
- Do not write refresh/access tokens into app logs/crash telemetry.
- Clear logout/revoke family and multi-device semantics.
- If refresh tokens are opaque, maintain separate storage/expiry/revocation rules.

### Migration compatibility

If the refresh response switches from JWT access tokens to opaque access tokens while the client still decodes tokens, deploy client support first or in a controlled order. For older mobile apps that cannot update quickly, JWT issuance may be retained for that profile during the compatibility window; do not force opaque and let apps crash or fall back to unsafe auth.

## 29. Cache Design While JWT and Opaque Coexist

During coexistence, the RS may have two independent caches:

| Cache | Key/data | Freshness |
|---|---|---|
| JWT/JWK cache | Signing keys, issuer metadata | Key rotation/refresh policy |
| JWT revocation/state cache (if any) | Denylist/revocation state | Legacy revocation SLO |
| Opaque positive introspection cache | Verified metadata | min(config TTL, exp, revoke/policy deadline) |
| Opaque negative cache | Verified inactive result | Short, bounded TTL; do not cache unknown timeouts |
| Client/profile config cache | Trusted issuer/AS/resource profile | Config revision/rollout policy |
| Domain entitlement/ACL cache | Membership/owner/policy | Domain freshness contract |

### Cache invariants

- Do not cache active=true before validating issuer/audience/expiry/required attributes.
- Do not cache AS timeouts/HTTP 401/429/5xx as inactive.
- Do not use an opaque cache entry for the JWT path or vice versa if keys/context differ.
- Cache keys must distinguish AS profile, RS/audience, and tenant/policy context when they affect the verdict.
- Positive TTL must not exceed token expiration or the revoke freshness SLO.
- Cache invalidation/revision must handle races with delayed active responses.
- Do not let a cache outage cause a fallback to a JWT parser.
- Bounded size/eviction and cardinality must be measured.
- Sender proof mTLS/DPoP is verified per current request.
- Domain ACL/membership may need re-checking even while token introspection is cached.

### Negative caching

Only cache **verified inactive** results per a valid AS response and policy allowance. Timeouts are unknown and must not be stored in the negative cache as invalid tokens; doing so prevents AS recovery from restoring active tokens during the bogus TTL. Also do not cache inactive infinitely; newly issued/refreshed tokens could be rejected.

## 30. Revocation, Expiry, and Policy Freshness Must Be Defined Before Cutover

Opaque tokens allow the AS to provide dynamic state, but the RS may not see it immediately while a positive cache entry remains valid.

### Three distinct timestamps

- **Token expiration:** the time when the token is no longer valid per exp/AS contract.
- **Revocation effective time:** the time when the AS considers the token/family revoked.
- **RS enforcement time:** the time when each RS begins rejecting the token.

Security freshness typically cares about the gap from revocation effective time to enforcement across all target RSs.

### How to design

1. Choose max positive cache TTL matching the revoke SLO.
2. TTL must not exceed exp.
3. If revocation event push exists, authenticate the event source and ensure ordering, idempotency, and replay protection.
4. Use revision/fencing so a stale active response cannot overwrite a newer revoke event.
5. Test multi-region propagation and disconnected RSs.
6. Define policy for event bus lag/outage: cache TTL remains a hard ceiling.
7. Test refresh token family revocation and related access tokens.
8. Determine whether session logout revokes access tokens or only the refresh family.
9. Measure max revoke-to-deny lag, not just average.
10. Do not advertise "immediate revocation" if the system actually only revalidates after TTL.

## 31. AS Outages and Error Semantics During Migration

The RS needs to distinguish a **token verdict** from a **dependency failure**:

| Result | Meaning | RS handling |
|---|---|---|
| AS 200, active=true, valid metadata | Token active per contract | Continue resource/authorization checks |
| AS 200, active=false | Token inactive/not available to caller | Reject credential |
| AS HTTP 401 due to wrong RS credentials | RS caller authentication/config error | No principal; alert operator |
| AS 429 | Throttling | No principal on cache miss; bounded retry per policy |
| AS 5xx | AS dependency error | No principal on cache miss |
| Connect/read/overall timeout | Token state unknown | No principal on cache miss |
| Malformed response | Protocol/adapter error | No principal |
| Wrong issuer/audience/tenant | Resource policy rejection | Deny |
| Missing required scope | Authorization denial | 403/appropriate policy |
| Object ACL deny | Authenticated but lacks object permission | Deny; no side effect |

### HTTP 401 or 503?

Spring Security by default may map authentication failures to 401 via the entry point; applications can have custom mappings to distinguish dependency unavailable as 503. **Do not assume 503 is the default**. Lock down the public contract with API clients, gateways, and retry policies:

- invalid_token only when there is evidence the token is invalid/inactive under the trust path.
- insufficient_scope when the token is valid but lacks permissions.
- Dependency unknown should not be misrepresented as token expired; can map to safe 503 or handler-specific response.
- Do not echo the AS response, client secret, internal introspection URI, or raw token.
- Client retries must be bounded, jittered, and idempotency-aware.

## 32. Observability to Track Migration Progress

Metrics should distinguish legacy JWT and opaque paths using bounded profile labels, never token/subject labels.

| Metric | Question |
|---|---|
| Token issuance by format/profile | Which cohorts is the AS still issuing JWTs to? |
| RS accepted tokens by trust path | Where is legacy JWT vs opaque traffic? |
| Legacy JWT validation outcome | Signature/issuer/audience/expiry failures? |
| Introspection remote attempts/s | How much actual load is the AS bearing? |
| Logical opaque verification outcomes | active/inactive/unknown timeout? |
| Cache hit/miss/expired | AS load and freshness trade-off? |
| AS p95/p99, 401/429/5xx | Dependency capacity/caller auth? |
| RS authn p95/p99 | User-facing authentication cost? |
| Revocation-to-deny lag | Is security freshness met? |
| Scope/audience/tenant denial | Any mapping/consumer migration mismatch? |
| Client error/support rate | Consumer compatibility? |
| Raw token/PII leakage scans | Privacy/security regressions? |

### Do not use raw format heuristics as metrics

Do not classify tokens by prefix/length/dot count to measure migration. Measure **the trust path selected by server config** and issuer/resource profile. Labels should be jwt_legacy, opaque_canary, opaque_general managed by deployment/AS configuration.

### Minimum dashboard

- Issuance trend: legacy vs opaque by client/resource cohort.
- Validation trend: JWT success/deny vs opaque active/inactive/unknown.
- Introspection latency/attempts/errors/cache hits.
- AS saturation/connection pool/circuit state.
- Revoke freshness and stale cache.
- API valid-request SLO and expected negative-test outcomes.
- Tenant/audience mismatches, unauthorized side effects.
- Migration cohort rollout timeline and deployment annotations.

## 33. Capacity Planning Before Expanding

Opaque migration shifts part of the validation cost from RS CPU/JWKS to RS network/cache/AS compute/storage. You cannot equate API RPS with AS introspection QPS.

Estimate:

\[
\lambda_{AS} \approx \lambda_{API} \times k \times (1-H) \times A
\]

Where:

- lambda API: protected API requests/s.
- k: average logical verifications/request.
- H: verified introspection cache hit ratio.
- A: average remote attempts per cache miss, including retries.

Illustrative example: 1,000 API requests/s, 1.05 checks/request, 92% cache hit, 1.1 attempts/miss:

\[
1000 \times 1.05 \times 0.08 \times 1.1 = 92.4
\]

Roughly 92 remote attempts/s is an **estimate** and must be measured in practice via RS client and AS inbound metrics. During cold starts, token sprays, or TTL expiry bursts, the hit ratio can be much lower.

### Checking capacity

- AS token lookup/storage QPS and latency.
- RS HTTP connection pool/queue/in-flight.
- AS client auth validation cost (mTLS/private_key_jwt/secret).
- Cache memory, eviction, stampede/singleflight.
- Aggregate traffic from all RSs/regions.
- Retry amplification and 429/5xx.
- AS database/indexes/replication.
- Network RTT/TLS handshake.
- Failover/region capacity headroom.
- Cold cache after deployment and rolling restarts.

**Do not increase cache TTL indefinitely to reduce AS QPS** if doing so violates revoke freshness. Capacity must be solved through AS scaling, indexing, cache topology, pool/rate limiting, and workload design.

## 34. Migration Performance Testing: Fair Comparison and Keeping Security Gates

Comparing JWT vs opaque should use the **same API, payload, authorization policy, network topology, data, client concurrency, and request mix**. If the JWT test only does local validation while the opaque test hits a cold-cache remote AS, the two numbers are not on the same boundary; that still shows real-world cost, but it is not a pure algorithm benchmark.

### Test profiles

1. Legacy JWT warm JWK cache.
2. Opaque warm introspection cache.
3. Opaque cold cache/unique tokens.
4. Opaque cache expiry/revalidation.
5. Opaque AS slow/timeout/5xx/429.
6. Mixed legacy JWT + opaque canary traffic.
7. Multi-RS aggregate AS load.
8. Revocation under sustained load.
9. High-cardinality inactive-token workload in an authorized environment.
10. Spike after rolling deployment/cache cold start.

### Comparison conditions

- Same valid request success requirement.
- Same issuer/audience/scope/tenant/object ACL.
- Same p50/p95/p99 boundary (end-to-end API or logical authn).
- Same token lifetime/revoke freshness target.
- Account for AS QPS, retries, cache hits, memory, and CPU.
- Separate expected 401/403 from negative tests from service availability failures.
- Zero unauthorized access/side effects.
- No token/secret/PII leakage.
- Clearly report cold vs warm, cache TTL, AS region and topology.

## 35. Stopping Legacy JWT Issuance

Once the opaque cohort is stable, the AS can stop issuing JWTs for migrated client/resource profiles. **Stopping issuance does not mean stopping acceptance immediately.**

### Conditions to stop issuance

- All clients in the cohort support opaque tokens.
- All RS/gateway/downstream consumers have verified the opaque trust path.
- No consumers remain parsing JWT access tokens outside the approved inventory.
- AS introspection availability/capacity and RS failure handling meet SLO.
- Token refresh/rotation and user reauthentication have been tested.
- Client support/operations have received cutover notice.
- The rollback plan remains viable for already-issued opaque tokens.

### After stopping issuance

- Monitor legacy JWT acceptance by resource profile.
- Monitor maximum token lifetime and active refresh sessions.
- Handle offline clients/long-running jobs with a clear policy.
- Do not extend JWTs just because one old client has not migrated; handle exceptions with an owner/deadline.
- Once legacy traffic hits zero within the grace window, prepare to remove the path.
- If unexpected legacy JWT traffic appears, halt removal and investigate the missed consumer.

## 36. Controlled Removal of Legacy JWT Acceptance

Removing the legacy path is an independent release requiring evidence:

1. AS no longer issues JWTs for the migrated profile.
2. Remaining valid legacy JWTs have expired/been revoked per contract.
3. No consumers/gateways/sidecars still need the JWT path.
4. Runtime telemetry records no legacy traffic over a sufficiently long period.
5. External partners have signed off on migration or have an exception policy.
6. Tests confirm legacy JWTs are rejected on the opaque-only profile.
7. JWKS/key configuration is decommissioned only when no other service uses it.
8. Old dependencies, configs, secrets, alert rules, and runbooks are cleaned up under proper ownership.
9. Do not delete keys that may be needed to verify audit artifacts or token evidence under retention/legal policy.
10. Have a rollback/recovery record in case removal reveals a missed consumer.

### Do not remove shared keys by mistake

A signing key may be used for multiple clients/resources or OIDC ID tokens. **Do not delete signing keys just because access tokens moved to opaque** if ID tokens, partner integrations, other services, or audit verification still use them. Key lifecycle must be based on an inventory of the entire trust domain.

## 37. Data and Cache Migration Is Not Just Changing the Token String

A JWT may have no server-side token record, whereas an opaque token usually references state managed by the AS. Consider:

- Issued token records, expiration, client/subject/resource metadata.
- Revocation lists/families and refresh token relationships.
- Token lookup indexes and hashed/HMAC reference storage.
- Session-to-token mapping.
- Audit events and correlation records.
- Cache entries at RS/gateway/mesh.
- Job queues, scheduled tasks, retry payloads.
- Client persisted credentials.
- Data retention/deletion policies.

### Does token migration require migrating records?

Depends on AS implementation. Some ASs can keep legacy JWTs in the state/revocation store while creating new opaque records; some cannot "convert" existing tokens. Do not assume you can take JWT claims and generate an equivalent opaque token while preserving the exact grant/consent/revocation semantics.

**Do not store plaintext raw access tokens in the database just to make migration easier.** The AS must design token references, storage protection, lookup, and rotation per its threat model. If a legacy JWT must be revoked, use the supported legacy mechanism; do not try to introspect a token if the AS has no mapping.

## 38. Common Security Pitfalls During Migration

| Pitfall | Why it is dangerous | Defense |
|---|---|---|
| Format sniffing | Caller controls token shape; heuristics are not trust | Explicit server-side profile |
| Introspection timeout → JWT decode fallback | Unknown token accepted via another path | No fallback; fail closed |
| active=true without audience check | Token can be used on another resource | Strict audience/resource validation |
| Default scope when missing | Privilege escalation | Missing required scope = deny |
| Mapping ROLE_ADMIN to all scopes | Role and scope semantics differ | Explicit permission contract |
| Taking tenant from request header | Caller chooses their own tenant | Trusted AS/domain context |
| Cache key using only token string | Cross-RS/tenant/policy reuse | Context-bound cache key |
| Positive TTL too long | Revoked token continues to be used | TTL/revoke SLO/invalidation |
| Caching timeout as inactive | AS recovery does not restore valid state | Cache only verified outcomes |
| Sharing one RS credential everywhere | Poor blast radius/attribution | Per-RS identity and rotation |
| Public unauthenticated introspection | Token existence/state enumeration | Authenticate RS caller |
| Client decoding opaque tokens | UI/flows crash or infer permissions wrongly | Client treats token as opaque |
| Changing ID token to opaque | Breaks OIDC client contract | Migrate access token only |
| Gateway still JWT-only | Opaque requests rejected or bypassed | Inventory and route policy |
| Downstream forwarding wrong audience | Confused deputy/lateral movement | Token exchange/resource-bound token |
| Logs containing raw tokens | Bearer credential replay | Redaction and canary scans |
| Using shadow introspection decision to authorize | Unreviewed secondary path | Shadow is telemetry only |
| Rolling back to JWT-only after opaque issuance | New tokens cannot be parsed | Preserve compatible auth path/reauth plan |
| Stale active response after revoke | Cache reinserts stale grant | Version/fencing/invalidation |
| AS fail-open fake principal | Authentication bypass | Typed unknown + no principal |

## 39. Test Strategy: Testing the Migration, Not Just the Config

Migration needs testing at multiple layers.

### A. AS contract tests

- Opaque issuance for the right client/resource profile.
- Token uniqueness/entropy and token response contract.
- RFC 7662 active true/false schema.
- RS caller authentication and authorization.
- Required metadata: issuer/audience/scope/expiry/tenant/sender binding.
- Revocation and expiration.
- Refresh token rotation/reuse behavior.
- AS 401/429/5xx/timeout/malformed responses.

### B. RS unit/integration tests

- Scope converter and authority semantics.
- Issuer/audience/expiry/tenant validation.
- Cache TTL, context key, invalidation and races.
- Timeout, retry, circuit breaker, bulkhead fail-closed.
- Spring Security filter chain actually uses the configured introspector.
- Method security and object ACLs.
- Negative cases have no database/event/payment side effects.
- Legacy JWT path validates signature/issuer/audience/expiry properly.

### C. Compatibility tests

- /api/v1 legacy JWT path accepts only the allowed JWT profile.
- /api/v2 opaque path accepts only the introspected opaque profile.
- Wrong-format tokens are denied.
- No route falls into an unintended default chain.
- No token-format header/query can choose the trust path.
- Mixed clients do not cross audience/resource boundaries.
- Gateway, mesh, BFF, and downstream propagation are consistent.
- Existing JWT tokens remain valid only until policy says stop.
- Opaque tokens issued during canary remain supported during rollback.

### D. End-to-end and load tests

- Warm/cold cache, unique tokens, retry amplification.
- Multi-RS aggregate AS QPS.
- Revocation under load and multi-region.
- AS outage and recovery.
- Expiration boundaries.
- Token spray and rate limits in an isolated environment.
- DPoP/mTLS proof under cache hit/miss.
- Latency, throughput, p95/p99, error budget.
- No unauthorized 2xx/writes and no token leakage.

### E. Security regression

- Introspection URI SSRF/redirect protection.
- RS client credential rotation and least privilege.
- No AS fail-open or JWT fallback.
- Cross-tenant/resource isolation.
- Error response privacy and telemetry redaction.
- Cache poisoning and stale-result races.
- No bearer token in URL/query/logs.
- No privilege expansion from missing/unknown claims.

## 40. JWT/Opaque Coexistence Test Scenarios

During the compatibility window, this matrix can be used:

| Request route/profile | Credential | Expected |
|---|---|---|
| Legacy API profile | Valid legacy JWT right issuer/aud/exp | Allow per scope/ACL |
| Legacy API profile | Expired JWT | Deny |
| Legacy API profile | Opaque token | Deny, unless contract explicitly dual |
| Opaque API profile | Active opaque, correct audience/scope | Allow per ACL |
| Opaque API profile | Legacy JWT | Deny, unless dual introspection contract is approved |
| Opaque API profile | Active opaque, wrong audience | Deny |
| Opaque API profile | Inactive opaque | Deny |
| Opaque API profile | Introspection timeout | Unknown, no principal |
| Either profile | Token from unknown issuer/profile | Deny without arbitrary AS routing |
| Either profile | Missing scope | Deny action |
| Either profile | Correct scope, wrong tenant/owner | Deny object |
| Either profile | Caller-supplied X-Token-Type header | Header ignored for trust selection |

### Token confusion tests

- A forged JWT with a payload like an active token but invalid signature.
- An opaque string shaped like a JWT that does not belong to the JWT issuer/profile.
- A token with a valid signature but wrong audience.
- A token active at the AS, but client/resource is not authorized.
- An AS response with active true missing required metadata.
- A timeout after the legacy JWT decoder has already failed.
- A token misrouted to a different AS profile.
- An opaque token used on a legacy API route.
- A legacy JWT used on an opaque-only route.
- A stale active response arriving after a revoke event.

**Every test must prove the verifier is chosen by configured profile and there is no unintended fallback path.**

## 41. Runbook When Migration Fails

### Scenario A — Client gets 401 immediately after switching to opaque

1. Confirm the token request was issued by the AS per the right client/resource profile.
2. Check the token type response and whether the client still decodes JWTs.
3. Determine whether the RS/gateway routed the request to the opaque profile.
4. Check introspection caller HTTP status: AS 401 may mean wrong RS credentials.
5. Check whether the AS returned active false or a transport/protocol failure occurred.
6. Check audience, issuer, expiry, and required metadata.
7. Check scope converter and expected authorities.
8. Check stale/negative cache entries and policy revision.
9. Do not log raw tokens or introspection form bodies.
10. Do not temporarily enable JWT fallback as a "quick fix."

### Scenario B — AS QPS spikes after canary

- Compare logical verifications against remote attempts.
- Check cache hit/miss/expired, cold starts, and evictions.
- Check token uniqueness/reuse distribution of the cohort.
- Check whether retries in HTTP client, mesh, and application are nested.
- Check singleflight/coalescing and connection pools.
- Check multi-RS aggregate traffic.
- Check BFF/client refresh storms.
- Slow cohort expansion or pause issuance per plan.
- Do not increase TTL past the revoke SLO just to cut QPS.
- Ensure cache misses/AS failures still fail closed.

### Scenario C — Wrong audience or scope denials increase

1. Check that the client requests tokens for the right resource/audience.
2. Check AS profile/resource indicator mapping.
3. Compare legacy JWT claim semantics with the introspection response.
4. Check scope separator/case/authority converter.
5. Check which API route/resource profile was selected.
6. Check client credentials vs delegated user actor.
7. Check that tenant/resource ACLs were not mapped to global roles.
8. Distinguish expected negative tests from valid-client failures.
9. Do not remove audience/scope validators to reduce 403s.
10. Update contracts/tests before expanding the cohort.

### Scenario D — Revoked token is still accepted

- Determine revoke effective time and each RS's enforcement time.
- Check positive cache TTL/exp and cache key context.
- Check revocation event delivery, ordering, retries, and consumer lag.
- Check whether a stale active response can reinsert after invalidation.
- Check whether gateway/mesh has its own cache outside the RS.
- Check domain membership/role cache freshness.
- Check multi-region AS replica propagation.
- Check that DPoP/mTLS binding is not bypassed by cache.
- Hold or shrink the cohort, halt rollout if security SLO fails.
- Do not claim immediate revoke if only waiting on TTL.

### Scenario E — Rollback after opaque tokens have been issued

- Identify which clients received opaque tokens and related refresh token families.
- Confirm the AS still has introspection state/endpoint for those tokens.
- Keep a compatible RS authentication path in the rollback release.
- If pausing opaque issuance, do not delete active token records.
- If clients must reauthenticate, notify and handle refresh/revoke per policy.
- Do not force RS JWT-only while opaque tokens are still being sent by clients.
- Test rollback in staging before using the production runbook.
- Record token cohorts, expiration, revoke status, and cleanup deadline.

## 42. Case Study A — Mobile Client Decodes JWT and Crashes After Cutover

**Hypothetical scenario:** The AS switches a mobile client's access token to opaque. The API works, but the app crashes when running Base64URL payload decode code to read email and tenant.

### Cause

The client treated the access token as a profile document. That depended on the JWT format, not the OAuth access-token contract. Meanwhile, having the UI read roles from the JWT may have created the illusion of client-side authorization.

### Remediation

1. Pause the mobile cohort rollout; do not roll back the entire API if the RS opaque path is working properly.
2. Fix the client to treat the access token as an opaque credential.
3. Obtain identity/profile from OIDC ID token/UserInfo/app profile API per contract.
4. Remove client-side role checks from the security boundary; server enforces scope/ACL.
5. Check refresh token responses and secure storage.
6. Test old/new app versions, offline behavior, and refresh concurrency.
7. Keep JWT issuance for old clients during the compatibility window if they cannot be safely updated yet.
8. Do not put the ID token in the API Authorization header to replace the access token.

**Lesson:** Migration must inventory client-side consumers; opaque tokens should never have been used as UI data in the first place.

## 43. Case Study B — JWT Fallback on Introspection Timeout Creates a Bypass

**Hypothetical scenario:** An RS tries the JWT decoder first; on parse error or introspection timeout, it falls back to the legacy decoder. A random opaque token is sent to an endpoint, an exception is caught generically, and the code creates a default principal.

### Cause

The two trust paths were not separated by server-side profile. Exception handling turned an unknown state into an allow. Token format and failure mode were used to select the verifier.

### Remediation

- Select the profile by trusted route/resource/client config.
- Legacy JWT path only accepts JWTs with valid signature/issuer/audience/expiry.
- Opaque path only accepts introspection active true with passing resource checks.
- Timeouts, AS 401, 429/5xx, and malformed responses must never create a principal.
- Test random token + AS outage + no cache; business handler count must equal zero.
- Test invalid JWT signature on legacy path must not switch to opaque to try another AS.
- Test opaque token on JWT-only path must be rejected.
- Remove catch-all fallback and add regression tests.

**Lesson:** Coexistence means two managed trust contracts, not a fallback chain trying each parser in turn.

## 44. Case Study C — Gateway Switched, Service Mesh Still JWT-Only

**Hypothetical scenario:** The API gateway passes an opaque Bearer token to the RS, but the sidecar policy still parses JWTs. Some requests get 401 before reaching the application; the app team sees no introspection metrics.

### Investigation

- Compare gateway accepted requests with sidecar upstream authorization denials.
- Check service mesh JWT issuer/JWKS configuration.
- Check traffic path and mTLS identity between gateway, sidecar, and RS.
- Distinguish sidecar denials from the Spring Security entry point.
- Verify raw Bearer tokens are not logged at the proxy.
- Check sidecar policy rollout/versions by deployment.

### Fix

1. Add policy for the opaque path per the designed trust boundary.
2. If the sidecar does not support introspection, allow pass-through to the verified RS or use a dedicated security-reviewed auth integration.
3. Do not disable all mesh authorization without replacement controls.
4. Test gateway→sidecar→RS raw Bearer end-to-end.
5. Monitor metrics at each hop and roll out by service cohort.

**Lesson:** Inventory must include infrastructure outside application code.

## 45. Case Study D — Opaque Token Has Valid Scope but Wrong Tenant After Cache Hit

**Hypothetical scenario:** The RS caches introspection by raw token string. A valid token for tenant A is used in a request to tenant B's route; the cache returns a verified principal, but tenant context is not rebound.

### Cause

The cache key and validation contract did not bind the appropriate resource/tenant/policy context; scope was treated as sufficient permission to access the object.

### Fix

- Partition the cache key by AS profile/resource/audience/tenant/policy revision whenever it affects the verdict.
- Obtain tenant context from verified AS metadata or authoritative domain policy.
- Route tenant ID is only the requested resource, not caller identity.
- Method security/object ACLs and repository predicates must enforce tenant/owner.
- Test the same token T_A on tenant A and tenant B for both cache miss and cache hit.
- Assert no unauthorized data and no side effects.
- Do not use raw tenant IDs as unbounded metric labels.

**Lesson:** Cache correctness is part of authorization correctness.

## 46. Matrix of 100 Test Cases for JWT-to-Opaque Migration

This is a **test plan** to be implemented for your specific environment and versions, not a claim that the cases have already run. Some tests are AS contract/unit, some are RS integration, gateway, client, load, revocation, and security regression. Each case needs fixtures, expected outcomes, and evidence.

| # | Scenario | Expectation |
|---:|---|---|
| 1 | AS issues opaque for canary client | Token response matches contract |
| 2 | Non-canary client | Still receives legacy format per policy |
| 3 | Client requests Orders resource | Token audience/resource matches Orders |
| 4 | Client requests Billing resource | Does not receive token meant only for Orders |
| 5 | Opaque token entropy/uniqueness | Non-predictable/non-colliding per AS design |
| 6 | Token response missing token_type | Contract test catches it |
| 7 | Old client decodes access token | Compatibility test fails/holds cohort |
| 8 | New client treats token as opaque | Does not parse payload |
| 9 | Refresh token rotation | Family/reuse semantics preserved |
| 10 | Concurrent refresh requests | Does not overwrite newer token state with stale state |
| 11 | OIDC ID token consumer | ID token contract keeps working |
| 12 | Refresh token sent to API | Deny; not treated as access token |
| 13 | Authorization code sent to API | Deny |
| 14 | API key sent to Bearer route | Deny unless separate contract |
| 15 | Legacy JWT with valid signature | Accepted only on legacy profile |
| 16 | Legacy JWT invalid signature | Deny |
| 17 | Legacy JWT wrong issuer | Deny |
| 18 | Legacy JWT wrong audience | Deny |
| 19 | Legacy JWT expired | Deny |
| 20 | Legacy JWT wrong algorithm/key policy | Deny |
| 21 | Legacy JWT still active after stop issuance | Accepted only within grace policy |
| 22 | Legacy JWT after legacy acceptance deadline | Deny |
| 23 | Opaque token on JWT-only route | Deny |
| 24 | JWT on opaque-only route | Deny |
| 25 | Caller sends X-Token-Type header | Header does not decide trust path |
| 26 | Token shaped with three segments but not trusted JWT | Do not parse/fallback by shape |
| 27 | Opaque token containing dots | Not misclassified by format heuristics |
| 28 | Unknown issuer token | Deny; do not introspect arbitrary AS |
| 29 | JWT validator fails then AS timeout | Do not fall back to issue principal |
| 30 | Introspection timeout | Unknown, no principal on cache miss |
| 31 | AS returns active true and valid metadata | Can authenticate and proceed to ACL |
| 32 | AS returns active false | Reject; not counted as network timeout |
| 33 | AS HTTP 401 due to wrong RS credential | Dependency/caller error; no principal |
| 34 | AS HTTP 429 | Throttling; no principal on cache miss |
| 35 | AS HTTP 500/503 | Fail closed |
| 36 | AS response active string instead of boolean | Protocol reject |
| 37 | AS response missing active | Protocol reject |
| 38 | AS response missing required aud | Fail closed |
| 39 | AS response untrusted issuer | Deny |
| 40 | AS response past exp | Deny |
| 41 | AS response missing scope | Do not grant default authority |
| 42 | AS response missing tenant when required | Deny |
| 43 | RS introspection caller credential rotation | Overlap/rollout causes no fail-open |
| 44 | RS caller unauthorized to introspect token | AS denies |
| 45 | Introspection URI from request header | Ignored; trusted config only |
| 46 | Redirect introspection to unfamiliar host | Blocked per transport/allowlist policy |
| 47 | Untrusted AS TLS certificate | Fail closed |
| 48 | Raw token in introspection request log | Privacy scan fails |
| 49 | Scope orders:read mapping | Exact SCOPE_orders:read |
| 50 | Scope billing:read calling Orders | Deny |
| 51 | Read-only token calling write | Deny, no side effect |
| 52 | Write-only token calling read | Deny if read not granted |
| 53 | ROLE_ADMIN from legacy converter | Does not auto-map all scopes |
| 54 | Missing role/scope | Deny protected action |
| 55 | Unknown scope | No privilege escalation |
| 56 | M2M scope used for user-only operation | Deny per actor policy |
| 57 | Delegated user calling M2M-only operation | Deny per actor policy |
| 58 | Same subject from two issuers | Identities not merged |
| 59 | Tenant A token calling tenant B route | Deny |
| 60 | Correct tenant, wrong object owner | Object ACL deny |
| 61 | Cache hit for Orders token at Billing | Deny wrong audience |
| 62 | Tenant A cache hit used for tenant B | Deny |
| 63 | Cache TTL exceeds exp | Do not use stale entry |
| 64 | AS timeout cached as inactive | Test fails; unknown not negative-cached |
| 65 | AS timeout cached as active | Critical fail-open |
| 66 | Delayed active response after revoke | Does not reinsert stale result |
| 67 | Revocation event lost/lagged | Freshness alert/policy ceiling |
| 68 | Multi-region revoke propagation | Max revoke-to-deny within SLO |
| 69 | Refresh family revoked | Descendant tokens denied per policy |
| 70 | Sender-bound token invalid proof | Deny even on cache hit |
| 71 | mTLS cert mismatch | Deny |
| 72 | DPoP replay | Deny per replay policy |
| 73 | Gateway still JWT-only | Integration test catches opaque request blocked |
| 74 | Sidecar/mesh JWT-only | End-to-end path detects it |
| 75 | Gateway injects subject header | Client-supplied header overwritten/ignored |
| 76 | Downstream Orders token forwarded to Billing | Deny wrong audience |
| 77 | RFC 8693 token exchange | Downstream token has right audience/scope/actor |
| 78 | BFF tenant A/B tabs | No cross-tenant token/cache reuse |
| 79 | Client offline profile | Does not use access token as UI claims |
| 80 | Client refresh concurrency | Single-flight/atomic persistence |
| 81 | Opaque cache cold start | AS QPS within capacity envelope |
| 82 | Hot-token warm cache | Hit ratio and latency measured separately |
| 83 | Unique-token workload | AS capacity measured |
| 84 | AS slow/read timeout | Logical unknown, no principal |
| 85 | Circuit breaker open | No remote attempt; logical failure measured |
| 86 | Retry amplification | Remote attempts accurate; deadline not exceeded |
| 87 | AS 401 retry storm | No infinite retries |
| 88 | Multi-RS aggregate traffic | AS capacity/quota not exceeded |
| 89 | High-cardinality invalid token spray | Rate limit/bounded memory |
| 90 | Positive cache TTL increased | Revoke SLO still met |
| 91 | Shadow introspection | Does not affect authorization/side effects |
| 92 | Shadow mismatch | Alert/hold canary; no silent fallback |
| 93 | Canary client rollout | Per-cohort gate passes |
| 94 | Stop legacy issuance | No new JWTs for cohort |
| 95 | Legacy token still active | Accepted until policy deadline |
| 96 | Remove JWT decoder | No remaining consumers; regression passes |
| 97 | Rollback after opaque issuance | Already-issued opaque tokens still have a path |
| 98 | AS outage during rollback | Verified cache only; misses fail closed |
| 99 | Cross-tenant request returns 200 | Critical security fail |
| 100 | Migration report p99 good but revoke lag fails | Overall migration gate FAIL |

### General acceptance criteria

- Valid requests succeed only if the token is verified on the right trust path and permitted by domain ACLs.
- Invalid/inactive/wrong audience/wrong tenant/insufficient scope must be rejected per contract.
- Timeouts/unknowns do not create principals.
- Denied writes produce no DB, queue, payment, or notification side effects.
- Cache hits do not skip expiry, audience, tenant policy, or sender proof.
- Legacy JWTs exist only within the approved compatibility window.
- No raw tokens, refresh tokens, RS secrets, or PII in responses/logs/metrics/traces.
- Every mismatch and exception has an owner, severity, and rollout gate.

## 47. Production Checklist for Migration

### Discovery and contract

- [ ] Inventory exists for AS, RS, OAuth clients, gateway, mesh, BFF, mobile, workers, partners, and telemetry.
- [ ] Every place parsing JWT access tokens or depending on claims is known.
- [ ] Access tokens, refresh tokens, OIDC ID tokens, sessions, and API keys are distinguished.
- [ ] Migration contract exists for issuer, audience, subject, client, scope, tenant, exp, and sender binding.
- [ ] Required introspection metadata is confirmed by the AS.
- [ ] Revoke freshness, AS availability, latency, and offline requirements are defined.
- [ ] Owners/security reviewers exist for each resource profile.

### AS and RS readiness

- [ ] AS issues opaque tokens for the right client/resource policy.
- [ ] AS has an RFC 7662 endpoint with the right response schema.
- [ ] RS introspection caller authentication is enabled, with per-RS identity/least privilege.
- [ ] Trusted endpoint/TLS/cert/secret rotation has a plan.
- [ ] RS validates active, issuer, audience, expiry, scope, tenant, and sender binding.
- [ ] Scope converter and method/domain ACLs are tested.
- [ ] Timeouts/retries/circuit/bulkhead and fail-closed are configured.
- [ ] Cache key/context/TTL/size/invalidation are reviewed.
- [ ] Observability, dashboards, alerts, and runbooks are ready.
- [ ] No token-format sniffing, arbitrary AS routing, or error fallbacks.

### Compatibility and rollout

- [ ] Legacy JWT path and opaque path are separated by trusted server-side profile.
- [ ] No caller-supplied token-format header/query is used to choose the verifier.
- [ ] No trying JWT then introspection or introspection then JWT as fallback.
- [ ] API/gateway/mesh routes are tested end-to-end.
- [ ] Canary clients have removed access token decoding.
- [ ] ID token and refresh token contracts are kept separate.
- [ ] Existing JWT expiry/grace/revocation windows are defined.
- [ ] Opaque token rollback compatibility has been tested.
- [ ] Cohort rollout has gates and stop conditions.
- [ ] Stop issuance and stop acceptance are two separate milestones.

### Cache, revocation, and resilience

- [ ] Positive cache stores only verified metadata.
- [ ] Cache TTL does not exceed exp or revoke freshness policy.
- [ ] Timeouts/AS errors are not negative-cached as inactive.
- [ ] Cache context distinguishes AS/RS/audience/tenant/policy.
- [ ] Revocation event ordering/fencing/replay are tested.
- [ ] Multi-region revoke-to-deny is measured.
- [ ] AS outage/cache misses fail closed.
- [ ] Circuit open/bulkhead rejections are observed separately.
- [ ] mTLS/DPoP proofs are checked per request.
- [ ] AS capacity suffices for cold caches, retries, and aggregate RS load.

### Security and release

- [ ] No cross-tenant/resource access.
- [ ] No privilege expansion when mapping claims/roles/scopes.
- [ ] No unauthorized write/queue/payment side effects.
- [ ] No token/secret/PII leaks in responses/logs/metrics/traces.
- [ ] Wrong audience, expired, revoked, unknown issuer, and AS outage have negative tests.
- [ ] Gateway/mesh/BFF/downstream token propagation has the right audience.
- [ ] Rollback has been exercised in a test environment.
- [ ] Legacy consumers are confirmed drained or have an exception owner/deadline.
- [ ] JWT key removal occurs only after checking other consumers/ID tokens/audit.
- [ ] Results are classified PASS/FAIL/INCONCLUSIVE per gate; not just by p99.

## 48. 30 Self-Check Questions

**1. What is the core difference between a JWT access token and an opaque access token?**

A JWT is typically verified locally by the RS via signature/claims; an opaque token is verified by the RS via introspection or a verified cache.

**2. Is an opaque token always safer than a JWT?**

No. Opaque tokens help with centralized state/metadata minimization but add AS dependency, latency, cache/revocation, and availability risks.

**3. Why is an inventory needed before migration?**

Because clients, gateways, meshes, downstreams, jobs, logs, and tools may parse/verify JWTs outside the main RS code.

**4. Should OIDC ID tokens be changed to opaque alongside access tokens?**

Not automatically. ID tokens have a separate OIDC contract and are usually JWTs; this lesson migrates only OAuth access tokens.

**5. Does RFC 7662 active true automatically grant permission to every API?**

No. The RS still checks audience/resource, issuer, expiry, scope, tenant, sender binding, and object ACLs per contract.

**6. Does an AS HTTP 401 due to wrong RS credentials mean the user token is invalid?**

No. That is an RS introspection caller error; token state is unknown and requires operator action.

**7. Can an AS timeout fall back to a JWT decoder?**

No. Timeout is unknown; do not create a principal and do not switch verifiers on error.

**8. Should the verifier be chosen by counting dots in the token?**

No. Caller-sent token shape is not a trust signal. Use server-side resource/client profiles.

**9. Why must legacy JWTs be kept during a compatibility window?**

Already-issued JWTs may still be valid; clients and consumers do not cut over simultaneously. Stopping issuance does not mean stopping acceptance.

**10. How can coexistence be done safely?**

API/resource profile split, separate RS, or a single AS introspection endpoint contracted to support both, with clear server-side trust routing.

**11. Is there a universal standard OAuth parameter for clients to choose JWT or opaque?**

OAuth core defines no such universal parameter; an AS may have an extension, but selection should go through server-side registration policy.

**12. Why must audience be preserved when switching formats?**

Audience identifies the intended resource recipient; a token with the right scope for the wrong resource must still be rejected.

**13. Do scopes replace tenant/object ACLs?**

No. Scopes express action permissions; tenant membership/owner/object ACLs decide permissions on specific data.

**14. Are roles automatically equivalent to scopes?**

No. ROLE_ADMIN and SCOPE_orders:write have different semantics; mapping requires explicit policy and tests.

**15. Does opaque introspection require authenticating the RS caller?**

Yes. The endpoint is not a public token lookup; the AS must authenticate and authorize resource-server clients.

**16. Do AS introspection responses always contain aud, iss, exp, and tenant_id?**

No. Fields beyond active depend on the AS contract/profile; the RS must require and validate needed metadata.

**17. What must positive response caching be bounded by?**

Configured TTL, token exp, and revoke/policy freshness deadline; cache keys must bind the right AS/resource/tenant/policy context.

**18. Can timeouts be cached as inactive?**

No. Timeout is unknown, not verified inactive; negative caching applies only to verified inactive results per policy.

**19. Is rolling back after clients receive opaque tokens as simple as re-enabling the JWT decoder?**

No. Opaque tokens cannot be parsed as JWTs; a compatible introspection path or a reauth/issuance plan must be retained.

**20. Should an Orders token be forwarded to Billing?**

Only if the audience/resource/delegation contract allows it; usually token exchange or a token with the right downstream audience is needed.

**21. Should clients decode opaque access tokens to get the user profile?**

No. Use ID tokens/UserInfo/profile APIs per OIDC/application contracts; the server still decides authorization.

**22. Do gateways and service meshes need migration?**

Yes if they verify JWTs or read claims. Inventory the entire request path, not just the application RS.

**23. Can shadow introspection replace Authentication?**

No. Shadow is only telemetry/comparison; it does not authorize and creates no side effects.

**24. What if introspection returns active true but the wrong audience?**

Deny at resource policy; do not treat it as a valid token for that RS.

**25. When should legacy JWT issuance stop?**

After AS/RS/clients/consumers are ready, canary gates pass, rollback has been tested, and the contract is approved.

**26. When should the JWT decoder/JWKS be removed?**

After no valid legacy JWTs or consumers remain needing them; check shared keys used for ID tokens/partners/other services.

**27. How is revocation freshness measured?**

The interval from revoke effective time to when each target RS begins denying; max lag should be checked against the SLO.

**28. How must AS outage and cache misses be handled?**

Do not create an authenticated principal; fail closed, report dependency outcome safely, and do not pretend the token is inactive or active.

**29. Why do opaque load tests need cold-cache and multi-RS scenarios?**

Because AS QPS depends on cache misses, token diversity, retries, and aggregate traffic; a single hot-cache RS does not represent capacity.

**30. What are the completion conditions for migration?**

Opaque path meets contract, all consumers migrated, legacy issuance/acceptance removed with evidence, revocation/SLO/authorization met, no fail-open/leaks, rollback window closed, and owners sign off.

## Key Takeaways

**Migrating from JWT to opaque is a trust architecture migration, not just changing a token format.** First inventory every consumer and claim dependency; define issuer, audience, subject, client, scope, tenant, expiry, sender binding, and revocation contracts; prepare AS introspection with RS caller authentication; then roll out by cohort with clear telemetry and rollback.

**Old JWTs and new opaque tokens can coexist**, but every token must pass through a server-configured trust path. Do not sniff token shape, do not let client headers select the verifier, do not fall back on introspection timeout, and do not drop audience/scope/tenant/ACLs. Already-issued JWTs may need a grace period; opaque tokens issued during canary must remain supported during rollback.

**Opaque tokens deliver revocation benefits only when caching and propagation meet security freshness.** AS active false differs from an RS caller HTTP 401, timeout/5xx/429, and malformed response. Caches hold only verified outcomes, TTL never exceeds exp/revoke policy, sender proofs are checked per request, and AS outage/cache misses fail closed. Remove the legacy path only after every consumer, gateway, mesh, partner, ID token, and audit key dependency has been verified.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, authorization grants, refresh tokens, and token endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, active metadata, resource-server caller authorization, and caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transmission and error semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, replay/token handling, and security recommendations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint semantics.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access-token profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience selection.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/downstream token exchange.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-bound token requests and replay prevention.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token and UserInfo contracts.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection configuration and authorities.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoder, issuer/JWK, and validation.
- [Spring Security — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): ordered SecurityFilterChain and request matchers.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): method-level authorization and ACL policy.
- [Spring Boot — OAuth2 Resource Server Configuration](https://docs.spring.io/spring-boot/reference/security/oauth2.html): application properties and auto-configuration.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth threat mitigations and implementation guidance.

**Technical note:** The routes, YAML properties, Java DSL, response claims, and migration phases in this lesson are illustrative. Verify exact details against your Spring Security/Boot version, AS implementation, OAuth client SDK, gateway/mesh, and resource contract. No codebase-specific build/load tests were run during authoring. This lesson completes **STEP 4**; it does not replace **STEP 6 specialist Content QA**.
