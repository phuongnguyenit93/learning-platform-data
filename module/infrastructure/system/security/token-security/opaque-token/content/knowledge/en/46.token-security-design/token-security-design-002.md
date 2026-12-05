# Choosing the Token Type

## 1. The problem: choosing tokens based on security and operational requirements

A platform has multiple APIs: orders-api, billing-api, profile-api, and admin-api. The development team wants to use JWTs so they do not have to call the Authorization Server (AS) on every request. The security team, however, wants opaque access tokens so they can revoke them centrally and limit exposed data. The operations team cares about latency, AS availability, caching, and cost as traffic grows.

There is no single optimal token type for every system. The right choice depends on:

- **Revocation requirement:** how quickly must a token stop being accepted?
- **Availability:** must the API continue authenticating when the AS or network to the AS fails?
- **Privacy:** is the token allowed to carry claims that the Client/Resource Server can read?
- **Trust distribution:** can the RS safely manage signing keys, JWKS refresh, and key rotation?
- **Performance:** what is the cost of remote introspection, signature verification, and state lookup?
- **Operational maturity:** can the organization operate caches, event invalidation, key lifecycles, and incident response?
- **Resource boundaries:** which APIs, scopes, and Clients is each token intended for?

The lesson **“Choosing the Token Type”** belongs to the chapter **“Token Security Design”** of the module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The module objective is to understand opaque access tokens in OAuth 2.0, distinguish them from JWTs and how the Resource Server verifies validity via introspection; and design scope, audience, expiration, revocation, caching, and resilience.

**Expected outcome:** decide between opaque/reference tokens or JWT/self-contained access tokens for each resource, explain tradeoffs, define the AS–RS contract, and state the test evidence required before production.

## 2. First, distinguish token type and token format

OAuth 2.0 defines token roles and usage; JWT is a format for representing claims. “OAuth token” and “JWT” should not be viewed as completely opposing categories.

| Concept | Role |
| --- | --- |
| Access token | Credential the Client sends to the Resource Server to access protected resources |
| Refresh token | Credential the Client sends to the AS token endpoint to request a new access token |
| ID token | OIDC assertion for the Client about an authentication event/user; does not replace an access token |
| Opaque/reference access token | Token string that does not carry claims verifiable by the RS; RS typically asks the AS via introspection |
| JWT access token | Access token using JWT claims; RS verifies signature and claims per trust contract |
| JWS | Signed or MACed JWT; payload is usually readable, not encrypted by itself |
| JWE | Encrypted JWT; confidentiality depends on encryption profile/key handling |

An opaque token may look like a random string, but “unreadable” is not proof that it is secure. A three-part JWT is also not guaranteed to be a valid access token. **A format classifier only selects the validator; the validator decides trust.**

### Do not confuse the three credentials

- Client sends the **access token** to the API.
- Client sends the **refresh token** to the AS token endpoint.
- Client processes the **ID token** per the OIDC authentication flow.

Sending an ID token to an API or a refresh token to a Resource Server violates the contract, even if the token string looks like a JWT.

## 3. Opaque/reference access token model

An opaque/reference token is a reference to token state managed by the AS. The RS does not decode the token itself to extract permissions; the RS sends the token to a trusted configured introspection endpoint.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: Authorization grant
    A-->>C: Opaque access token T1
    C->>R: API request + Bearer T1
    R->>A: RFC 7662 introspection(T1)
    A-->>R: active + scope + aud + exp
    R->>R: Validate resource policy
    R-->>C: Protected response
```

The AS is the authoritative source for token state. The RS must still verify that the response comes from the right AS, matches the audience/resource, has required scopes, is within expiration, and satisfies business authorization.

**Opaque does not mean “no validation needed”.** It shifts the token-state verification part to the AS; the RS still enforces policy.

## 4. JWT/self-contained access token model

A JWT access token typically contains claims about issuer, subject, client, audience, scope, and expiration. The RS uses trusted public keys to verify the signature and claims without calling the AS on every request.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant J as JWKS endpoint
    participant R as Resource Server
    C->>A: Authorization grant
    A-->>C: Signed JWT access token
    R->>J: Fetch trusted public keys (startup/refresh)
    J-->>R: JWKS
    C->>R: API request + Bearer JWT
    R->>R: Verify signature, issuer, audience, time, profile
    R->>R: Check scope and business authorization
    R-->>C: Protected response
```

The RS needs to trust an allowlisted issuer and a trusted configured JWKS URI. Do not fetch keys from arbitrary URLs provided by the JWT header. A valid signature does not by itself prove audience, token profile, scope, or current revocation state.

**JWT offline validation does not automatically know when the AS just revoked a token.** If fast revocation is needed, a denylist, online state check, event invalidation, or an equivalent mechanism must be added.

## 5. Comparing opaque and JWT access tokens

| Criterion | Opaque/reference | JWT/self-contained |
| --- | --- | --- |
| Source of state | AS token state via introspection | Signed claims; additional state if needed |
| Remote call | Usually on cache miss | Not needed per request if offline |
| Revocation | AS can change active state; cache/event lag still exists | Offline RS typically accepts until exp if no state check |
| Availability | Depends on AS/network when introspection is needed | Can verify using cached trusted keys |
| Latency | Network + AS lookup on miss | Parse + signature/claims validation |
| AS load | Increases with introspection misses | Mainly issuance, JWKS refresh, and optional online checks |
| Data exposure | Token string does not reveal claims directly | JWS payload is usually readable |
| Key operations | RS holds introspection caller credential | AS protects private key; RS distributes/caches public keys |
| Cache | Caches introspection result and revocation state | Caches JWKS; denylist/online state if used |
| Failure modes | AS timeout, replica lag, stale positive cache | JWKS outage, unknown kid, key rotation, stale denylist |
| Multi-resource | Introspection response can apply resource-specific policy | Audience must bind the right resource |
| Operational complexity | AS availability, credentials, cache freshness | Signing keys, JWKS, profile validation, revocation strategy |

Neither column is always better. Comparisons must use the same workload, the same security requirements, and the same failure assumptions.

## 6. Decision matrix by system requirement

| Prominent requirement | Usually suitable direction | Mandatory conditions |
| --- | --- | --- |
| Centralized, fast revocation | Opaque/reference | Introspection availability, cache TTL, and propagation SLO |
| RS must verify offline during AS outage | JWT | Trusted JWKS/key cache, expiry, and key compromise plan |
| Sensitive claims should not appear in token | Opaque/reference or minimal-claim JWT/appropriate JWE | Data minimization; do not treat JWS as encrypted |
| Very high API requests, limited AS capacity | JWT may fit | Key lifecycle, issuer/audience/profile validation, and revocation tradeoff |
| AS already has centralized token state and RS is always online | Opaque/reference may fit | AS HA, bounded timeout, circuit breaker, and observability |
| Public Client/mobile, token easily exposed | Either can be used | Short lifetime, secure storage, sender constraint if appropriate |
| Admin/financial operation needing current state | Opaque or JWT + online authorization/revocation check | Check near commit point; do not rely solely on offline signature |
| Multiple independent issuers/resources | Either, decided per resource | Issuer allowlist, audience isolation, and key/credential partition |

**The table is an initial guide, not an automatic rule.** For example, JWT may fit a high-volume read API, while opaque or online state checks fit admin operations in the same system.

## 7. Start from the risk model, not from the framework

Before choosing a token, identify:

1. Protected assets: data, money, records, secrets, admin privileges.
2. Actors: legitimate Client, user, service account, attacker with a stolen token.
3. Threats: bearer replay, token theft, wrong audience, privilege escalation, key compromise, stale revocation.
4. Impact: unauthorized reading, data modification, invalid transactions, cross-tenant access.
5. Required response: maximum time before a revoked token stops being accepted.
6. Failure policy: what does the API do when AS, JWKS, database, event bus, or network fails?

Example:

```text
orders.read:
  impact: medium
  revoke objective: bounded, e.g. 30 seconds
  availability: tolerate short AS outage

admin.user.disable:
  impact: high
  revoke objective: near-real-time
  availability: require current authorization state
```

Numbers are examples only. Security and product owners must agree on risk acceptance before configuring TTLs or caches.

## 8. Revocation requirement is a key driver

Ask precisely what “fast revocation” means:

- From when the user clicks logout?
- From when the AS commits revoke state?
- From when the event is published?
- From when the last RS rejects new requests?
- Does it include requests already authenticated whose transaction has not committed yet?

Define the SLO with measurable milestones:

```text
revocation_staleness =
  last_successful_new_authentication_at_any_RS
  - authoritative_revocation_commit_at
```

Example of a standard read API with an internal 5-second SLO:

```text
AS commit revoke:                12:00:00.000
Last RS pod accepts new request: 12:00:03.200
Observed staleness:              3.2 seconds
SLO:                             <= 5 seconds
Result:                          PASS
```

This is a **system-chosen SLO example**, not a mandatory deadline in RFC 7009 or RFC 7662. A money-transfer/admin API may require stronger online checks; a low-risk read API may accept a different window after threat-model approval.

Opaque tokens are often advantageous when needing to query the AS for current state, but positive caching can cause stale acceptance. Offline JWTs typically have a residual window until exp without state propagation. **Neither type guarantees immediate revocation if the architecture lacks the corresponding mechanisms and tests.**

## 9. Privacy: JWT payloads are not a place to hide data

JWS signs claims to check integrity/authenticity; the payload is usually Base64URL-encoded and readable. Do not put passwords, secrets, other access credentials, unnecessary personal data, or sensitive data into a JWS payload.

Opaque tokens reduce direct exposure of claims in the token string, but:

- Introspection responses still contain sensitive metadata.
- The RS may log or cache responses unsafely.
- The token store and audit logs still require access control/retention.
- The raw token is still a bearer credential and needs protection.

JWE can provide confidentiality if the encryption profile/key management is correct, but increases complexity. **Do not choose JWE just to replace data minimization.** Prioritize including only the claims the resource actually needs.

## 10. Availability: which services can authentication depend on?

For opaque:

- AS introspection endpoint must have HA, TLS, and caller authentication.
- RS needs bounded connect/read timeouts, connection pools, and circuit breakers.
- Positive cache can reduce dependency but introduces revocation staleness.
- When AS cannot verify, errors must not be turned into active=true.

For JWT:

- RS can continue using cached trusted public keys when the JWKS endpoint is temporarily down, per key policy.
- An unknown kid when new JWKS cannot be fetched must be rejected.
- Do not skip signature verification during a JWKS outage.
- If online revocation is needed, the JWT path still depends on a state service/event/denylist.

**JWT reducing remote authentication calls does not mean the system has no dependencies left.** Business authorization, tenant lookup, account status, and revocation may still need online data.

## 11. Performance: comparing costs properly

An opaque request may cost:

```text
Bearer extraction
+ cache lookup
+ (cache miss ? network introspection + AS state lookup : 0)
+ response validation
+ scope/audience/business authorization
```

A JWT request may cost:

```text
Bearer extraction
+ JWT parse
+ signature verification
+ issuer/audience/time/profile validation
+ (revocation/tenant lookup if required)
+ scope/business authorization
```

Benchmarks must measure p50/p95/p99, throughput, CPU, heap/GC, network, AS QPS, JWKS refresh, and revocation staleness. Do not turn off audience/issuer/expiry checks to make JWT faster; do not cache opaque tokens for too long just to lower AS QPS.

## 12. Caching is part of security design

An opaque positive cache stores an active=true snapshot. The longer the TTL, the lower the AS QPS, but the larger the revocation staleness can become. A hard maximum age is required; do not use expire-after-access to extend positive state indefinitely, and check exp on every hit if the AS contract provides expiry.

JWTs typically cache JWKS/public keys. This is a **trust key** cache, not a cache concluding a token is active. It needs a refresh policy, unknown-kid behavior, coalescing to prevent refresh storms, overlap during key rotation, and emergency invalidation on key compromise.

If JWT uses a denylist or account/grant version, that is another cache/state path distinct from JWKS. Do not conflate key freshness with revocation freshness.

## 13. Scope and authority must have the same semantics

Choosing opaque or JWT must not alter the permissions a Client receives:

```text
Opaque introspection:
  active=true
  scope="orders.read orders.write"
  aud=["https://orders.example.test"]

JWT access token:
  iss="https://auth.example.test"
  aud=["https://orders.example.test"]
  scope="orders.read orders.write"
```

The RS needs to map scopes to authorities with the same semantics. Do not escalate orders.read to orders.write, do not use scopes from an ID token, and do not treat Client-side roles as API permissions.

**Successful authentication only creates a verified principal.** Authorization still checks scope, audience, tenant membership, object ownership, and business policy.

## 14. Audience: restricting tokens to the right Resource Server

Each resource should define an expected audience. orders-api must not accept a token intended only for billing-api even with the same issuer or signing key.

For opaque, the AS introspection contract needs to return enough audience/resource metadata for the RS to check. For JWT, the RS verifies the signature and aud claim per exact resource policy.

Do not use broad wildcard audiences to simplify Client migration. If a Client calls multiple APIs, consider separate per-resource tokens or token exchange per architecture.

## 15. Expiration and lifetime: how long does a token live?

Access token lifetime must balance:

- Short lifetime reduces replay time if a token is exposed.
- Opaque introspection allows revocation state to update earlier, though cache/replication still causes lag.
- Offline JWTs can continue being accepted until exp if there is no online state.
- Too-short tokens increase refresh traffic, AS load, and Client UX friction.
- Too-long tokens increase the blast radius of an exposed credential.

The AS must enforce maximum lifetime; the RS must check expiration per contract. exp in JWT uses NumericDate; exp in opaque introspection response is AS metadata if issued. Do not assume RFC 7662 requires every AS to return exp.

## 16. Sender-constrained tokens: when Bearer risk is too high

If a token could be copied/replayed, evaluate:

- **DPoP (RFC 9449):** Client creates a proof bound to a public key; RS verifies proof, token binding, method/URI, time, nonce, and replay policy.
- **mTLS-bound access token (RFC 8705):** token bound to a certificate; enforcement point checks the current certificate and confirmation claim.

Sender constraints can combine with opaque or JWT depending on AS/RS support. They do not replace expiry, scope, audience, or revocation. If the key/certificate is compromised, the token can still be used by an attacker with the corresponding proof.

## 17. When to choose opaque?

Opaque/reference tokens are usually good candidates when:

- The AS needs to keep token state centralized and wants the RS to query current active status.
- Revocation before expiry is a frequent requirement.
- Claims should not be exposed directly to Clients or intermediaries.
- The RS always has trusted connectivity to the AS, or already has a clear cache/failure policy.
- The AS can meet introspection QPS, availability, and latency requirements.
- The resource needs centralized policies that change rapidly with grant/account state.

Conditions for this choice to succeed:

- Introspection endpoint has HA, TLS, and client authentication.
- Clear active, aud, scope, iss, exp contract.
- Timeout/circuit breaker/fail-closed semantics.
- Positive cache TTL within the revocation SLO.
- No raw token logging; HMAC/reference cache keys are protected.
- Multi-region invalidation and replica lag are measured.

## 18. When to choose JWT access tokens?

JWT access tokens are usually good candidates when:

- The RS needs offline verification and does not want introspection per request.
- The AS has a mature signing-key infrastructure.
- Token claims can be minimized and contain no data requiring secrecy.
- A revocation window up to expiry or an additional state mechanism is approved.
- JWKS distribution, key rotation, unknown-kid, and emergency compromise have runbooks.
- The RS can properly enforce issuer, audience, token profile, time claims, and scope.

Conditions for this choice to succeed:

- Private keys are protected by KMS/HSM or an equivalent mechanism.
- Fixed algorithm allowlist, not trusting alg from the token.
- JWKS URI configured trustworthily per issuer allowlist.
- Verify signature, iss, aud, exp, nbf, access-token profile, and scope.
- Have a strategy for revoking/disabling accounts if offline JWTs are insufficient.
- Do not treat ID tokens as access tokens.

## 19. When is hybrid a reasonable decision?

An organization may use **opaque for admin/billing operations** needing current state and **JWT for high-volume read APIs** needing offline validation. The decision must be per resource/audience and risk tier.

```mermaid
flowchart TD
    A[Client requests access token] --> B{Resource risk and operating needs}
    B -->|Current state / fast revoke| O[Opaque reference token]
    B -->|Offline validation / high volume| J[JWT access token]
    O --> I[RS introspection + bounded cache]
    J --> V[RS signature + claims validation]
    I --> P[Common authorization policy]
    V --> P
    P --> D[Scope, audience, tenant, object, sender checks]
    D --> R[Allow or deny]
```

Hybrid does not mean the RS tries every validator on the same token until one accepts. Each cohort/resource must have a clear routing contract; when the selected validator fails, reject—do not fall back.

## 20. Signs you should not choose offline JWT yet

Stop and resolve the following points first:

- No owner for private signing keys.
- No JWKS endpoint/rotation runbook.
- RS does not accurately check audience or issuer.
- Unclear whether a token is an access token or an ID token.
- Immediate revocation is needed, yet there is no denylist/online state/event.
- Claims contain PII/secrets without a privacy review.
- Unknown kid causes JWKS fetching on every request.
- No key compromise/emergency invalidation plan.
- RS uses one generic decoder for multiple issuers without partitioning trust.
- Client can choose issuer/JWKS URL via a request parameter.

**JWT is not automatically more secure than opaque.** It merely shifts where trust sits and part of the operational responsibility from introspection state to signing-key/claim validation.

## 21. Using a scoring model to turn preferences into reviewable decisions

When groups disagree, use a scoring model to state criteria and weights explicitly. The example below illustrates a system with fairly strict revocation requirements:

| Criterion | Weight | Opaque (1–5) | JWT offline (1–5) |
| --- | ---: | ---: | ---: |
| Fast revocation/current state | 30% | 5 | 2 |
| Availability when AS is down | 15% | 2 | 5 |
| Privacy of claims | 15% | 5 | 3 |
| Latency/throughput | 15% | 3 | 5 |
| Current operational maturity | 15% | 4 | 2 |
| Scaling AS/JWKS dependency | 10% | 3 | 4 |

Total score:

```text
score = sum(weight_i * rating_i)

opaque = 0.30*5 + 0.15*2 + 0.15*5
       + 0.15*3 + 0.15*4 + 0.10*3
       = 3.90

jwt    = 0.30*2 + 0.15*5 + 0.15*3
       + 0.15*5 + 0.15*2 + 0.10*4
       = 3.25
```

Scores do not replace security reviews. A hard constraint such as “admin revocation within 2 seconds” cannot be compensated for by good latency in another criterion. Use scoring to make tradeoffs transparent, then check hard constraints separately.

## 22. Decision examples for three different APIs

| Resource | Requirement | Suggested choice | Reason/condition |
| --- | --- | --- | --- |
| orders-read-api | High QPS, read-only, tolerates approved revoke window | JWT access token | Offline validation reduces AS calls; short lifetime and strict audience |
| billing-refund-api | Financial transaction, account/grant state must be current | Opaque or JWT + online authorization check | Check state near transaction commit; not just signature |
| profile-api | Personal data, must limit claims exposure | Opaque or minimal JWT/JWE per contract | Data minimization and privacy review; introspection response still must be protected |

These are design examples, not general recommendations for every billing/profile system. Actual transaction semantics, AS availability, data classification, and revoke SLO must be determined.

**One module can use multiple token profiles.** What matters is that each resource has its own trust contract, not that the entire system must standardize on a single format.

## 23. Decide by resource and audience, not “company-wide”

Create a record for each resource:

```yaml
resources:
  orders-api:
    audience: https://orders.example.test
    access-token-profile: jwt
    issuer: https://auth.example.test
    max-lifetime: 5m
    revocation-mode: short-lived
  admin-api:
    audience: https://admin.example.test
    access-token-profile: opaque
    issuer: https://auth.example.test
    max-positive-cache-age: 2s
    revocation-mode: introspection-plus-invalidation
```

This is an **illustrative decision record**, not a standard OAuth/Spring schema. Values like 5 minutes and 2 seconds are examples only and must come from risk/SLO. Real policies need schema validation, owners, audits, rollout versions, and secrets management.

When separating resources:

- Each RS has a specific expected audience.
- Each issuer is allowlisted separately.
- Opaque introspection caller credentials are separated per RS/resource.
- JWKS caches are partitioned by issuer, not only by kid.
- Scope names and semantics are governed per API contract.
- Retiring opaque on one resource must not accidentally disable introspection for another resource.

## 24. Multi-issuer and multi-tenant: do not merge trust just because of same format

A system may receive tokens from multiple ASs:

```text
orders-api:
  trusted issuer: auth-customer
  audience: orders

partner-api:
  trusted issuer: auth-partner
  audience: partner-api

admin-api:
  trusted issuer: auth-workforce
  audience: admin
```

Principles:

- Only trust allowlisted configured issuers.
- Do not take arbitrary issuer/JWKS URIs from untrusted requests to fetch keys.
- The same kid across two issuers does not mean the same public key.
- JWT decoders/JWKS caches must be separated by issuer.
- Opaque introspection must call the right AS and use the right RS's credentials.
- Tenant claims must be verified from a trust source; authorization still checks tenant membership and object ownership.
- Do not let Clients pick tenant/audience via headers to elevate privileges.

**Format does not create a trust relationship.** A JWT validly signed by an issuer not on the allowlist must still be rejected.

## 25. Write the token contract before implementation

AS and RS need to agree on a versioned contract:

| Field | Opaque introspection | JWT access token |
| --- | --- | --- |
| Issuer | AS identity/configured endpoint | iss claim and trusted issuer |
| Subject | sub if provided by AS | sub claim |
| Client | client_id per AS contract | client_id or agreed profile claim |
| Audience | aud/resource metadata | aud claim |
| Scope | scope metadata | scope claim |
| Expiration | exp if required by contract | exp claim |
| Token profile | AS endpoint/contract | typ/profile claims per access-token profile |
| Sender binding | cnf/binding metadata if supported | cnf claim per profile |
| Revocation | AS active state | TTL/denylist/online check/event |

The contract must define:

1. Exact issuer value and trust configuration.
2. Audience semantics: string/array, matching rules, and resource aliases.
3. Scope delimiter, case sensitivity, naming, and mapping.
4. Subject/client identity semantics.
5. Required/optional claims and data types.
6. Clock skew, expiration, and maximum lifetime.
7. Access-token profile, e.g. RFC 9068 if AS/RS applies it.
8. Revocation behavior and SLO.
9. Sender-constraining behavior if any.
10. Versioning, backward compatibility, and deprecation.

**Do not leave the RS guessing claim names or scope mappings.** If the AS changes the contract, controlled versioning and rollout are required.

## 26. Choose a JWT profile and minimal claims

If choosing JWT access tokens, pick a specific profile. **RFC 9068** defines the JWT Profile for OAuth 2.0 Access Tokens. An OIDC ID token is a different token type with a different purpose; do not substitute it for an access-token profile.

Claims commonly worth reviewing:

| Claim | Purpose | Guard |
| --- | --- | --- |
| iss | Who issued the token | Exact trusted issuer |
| sub | Subject represented by token | Clear identity semantics |
| aud | Resource receiving the token | Expected audience |
| exp | Expiration deadline | Reject when expired |
| nbf | Not valid before timestamp | Validate with bounded skew |
| iat | Issuance timestamp | Lifetime/age policy if needed |
| jti | Token identifier | Only useful for denylist if state exists |
| client_id | Client that requested token | Do not confuse with sub |
| scope | Granted permissions | Map to authorities under control |
| cnf | Sender binding | Verify proof/certificate on every request |

Do not stuff email, phone, address, full profile, or business data into a JWT just for convenient access. Claims can be read by anyone possessing the token. If the resource needs rapidly changing data, query the domain service instead of using stale claims as the source of truth.

## 27. Spring Security 6: configuring an opaque Resource Server

Example properties configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: secret-manager-injected-at-runtime
```

Secrets must be provided via an appropriate secret manager/workload identity, not committed to the repository. Real configurations require TLS verification, timeouts, connection pools, credential rotation, and error mapping.

Filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersOpaqueSecurity {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> {}))
        .build();
  }
}
```

This is a Servlet API pattern for a stateless API receiving Bearer tokens via the Authorization header; only disable CSRF when the API does not rely on browser cookies/sessions. If cookie-based authentication exists, retain and configure CSRF appropriately. The chain only matches orders paths; the application needs another chain to protect the rest.

Default authority mapping from scopes must be verified against the AS response. If claim formats or scope mappings differ, use a tested custom introspector/converter. Do not create an Authentication when introspection times out or returns inactive.

## 28. Spring Security 6: JWT decoder must check issuer and audience

Example decoder using a fixed JWKS URI, RS256 allowlist, issuer validator, and audience validator:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

@Configuration
class OrdersJwtConfiguration {
  private static final String ISSUER = "https://auth.example.test";
  private static final String AUDIENCE = "https://orders.example.test";

  @Bean
  JwtDecoder ordersJwtDecoder() {
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/.well-known/jwks.json")
        .jwsAlgorithm(SignatureAlgorithm.RS256)
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains(AUDIENCE)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token",
                    "Required audience is missing", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        issuerAndTime, audience));
    return decoder;
  }
}
```

This is an example for JWT JWS RS256. Production requires checking the Spring Security version, bounded JWKS HTTP timeouts, cache/refresh policy, access-token profile, and required claims per contract. The default issuer/time validator does not replace the audience validator.

In the filter chain:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(jwt -> jwt.decoder(ordersJwtDecoder)));
```

**A valid signature with the wrong audience must be rejected.** For access-token profiles like RFC 9068, add an appropriate profile/type validator; do not accept an ID token just because it is also a JWT signed by the same issuer.

## 29. Hybrid deployment: separate routes/managers and no fallback

If the same application needs dual acceptance during migration, prefer separating routes/resources or using a resolver with trusted routing rules. Do not let Clients send arbitrary query parameters or headers to select the validator.

```text
Trusted routing decision:
  orders-v1 cohort -> configured opaque manager
  orders-v2 cohort -> configured JWT manager
  unknown/ambiguous -> reject

After manager selected:
  validation success -> continue
  validation failure -> reject
  never try the other manager as fallback
```

Candidate selection is not validation. Do not just count dots in the token to decide to trust JWT; opaque tokens can contain dots. If classification by token string is required, the classifier only picks one allowlisted validator, rejects ambiguous tokens, and grants no permissions.

When migration ends, remove unused managers/credentials and test that legacy tokens are rejected across all filter chains/gateways.

## 30. Failure policy: design behavior before an outage occurs

| Dependency/failure | Opaque | JWT offline |
| --- | --- | --- |
| AS introspection timeout | Cache miss: do not create principal; fail closed | Does not affect signature path if no online state needed |
| AS returns active=false | Reject | Only known if online/denylist path exists |
| JWKS endpoint down | Not directly relevant | Use cached trusted keys per policy; reject unknown kid |
| Revocation event lag | Positive cache may be stale | Denylist/version state may be stale |
| Local cache cold | Introspection calls increase | Signature verification and possibly JWKS fetch |
| Clock drift | Affects exp check if present | Affects exp/nbf/iat validation |
| Region partition | Introspection availability/replica policy | Cached keys may keep verifying; online state may fail |

Set connect/read timeouts, circuit breakers, bulkheads, and bounded retries. Avoid retry storms when the AS is down. **Fail closed** means granting no permissions when verification per policy is not possible; the error response can be 401 invalid_token or dependency-unavailable per contract, without faking token status.

## 31. Key management and JWKS: the cost accompanying JWT

If choosing JWT:

- Private signing keys stay only within the AS signing boundary/appropriate KMS/HSM.
- RS only needs public keys; do not distribute private keys to Resource Servers.
- Algorithm allowlist is fixed in configuration.
- JWKS URI comes from issuer trust configuration, not from untrusted token headers.
- K1/K2 rotation has overlap: publish K2, RS fetches, AS switches signer, keep K1 until K1 JWTs drain.
- Unknown kid triggers refresh with coalescing and rate limiting.
- Key compromise has an emergency invalidation/incident runbook.
- Key caches are partitioned by issuer.

**Key rotation is not equivalent to per-token revocation.** Revoking a key can invalidate every token signed with that key, causing a large blast radius. To revoke a specific JWT, a denylist/online state or waiting for exp is required.

## 32. Client handling: token format does not change storage principles

Clients need to:

1. Send access tokens only to the right resource/audience.
2. Keep refresh tokens in storage protected appropriately for the Client type.
3. Never store tokens in URLs, logs, analytics, or crash reports.
4. Never use ID tokens in place of access tokens.
5. Never decode a JWT themselves and trust claims to decide API permissions.
6. Refresh with single-flight/rotation handling to prevent races.
7. Handle 401 invalid_token differently from 403 insufficient_scope.
8. Do not retry refresh indefinitely on AS errors.
9. When changing token profile, obtain new tokens from AS; do not alter headers/claims.
10. Delete local credentials on logout and call server-side revocation per policy.

Public Clients cannot protect client secrets the way confidential Clients do; use authorization code with PKCE and appropriate measures. Token format does not replace proper Client authentication/authorization flows.

## 33. Observability: measuring choice quality after production

Suggested metric taxonomy (names defined by application):

```text
oauth_rs_authentication_attempts_total{
  resource_server, token_profile, outcome, reason_class
}

oauth_rs_introspection_latency_seconds{
  resource_server, outcome
}

oauth_rs_introspection_cache{
  resource_server, result="hit|miss|expired|invalidated"
}

oauth_rs_jwks_refresh_total{
  issuer_profile, result
}

oauth_rs_unknown_kid_total{issuer_profile}
oauth_rs_revocation_staleness_seconds{resource_server, region}
```

Do not put raw tokens, subjects, emails, session IDs, secrets, or dynamic tenant IDs into metric labels. Use bounded, privacy-reviewed labels. Dashboards need:

- p50/p95/p99 auth latency by token profile.
- Introspection QPS, AS errors, cache hit/miss, and positive entry age.
- JWKS refresh, unknown kid, key age, and signature failures.
- Revocation staleness across all regions.
- 401 invalid_token separated from 403 insufficient_scope.
- Wrong issuer/audience/profile rejections.
- Dependency availability and circuit breaker state.

**Do not use a single token-profile metric alone to conclude security is good.** Rising JWT acceptance could hide a skipped audience validator; negative tests/probes and audits are needed.

## 34. Test strategy: testing both positive and negative contracts

### Opaque test vectors

- Active token, right issuer/audience/scope.
- active=false after revocation.
- Expired token or missing expiry if required by contract.
- Wrong audience/issuer.
- Missing scope.
- AS timeout, 429, 5xx, invalid caller credential.
- Replica lag, stale positive cache, duplicate/lost invalidation event.
- In-flight loader completing after revocation.
- Independent token U still works after revoking T1.

### JWT test vectors

- Valid signature with trusted key.
- Modified signature or key not in JWKS.
- Unknown kid and JWKS outage.
- Wrong issuer, wrong audience.
- Expired, nbf in the future, iat/lifetime violating policy.
- ID token in place of access token; wrong profile/type.
- Algorithm outside allowlist or alg none.
- Missing scope, tenant/object mismatch.
- jti denylist/online revoke path.
- Key rotation K1/K2 and emergency compromise.

### Parity tests

With the same test grant/identity, compare:

| Field | Opaque result | JWT result |
| --- | --- | --- |
| Issuer | AS metadata | iss |
| Subject | sub | sub |
| Client | client_id | client_id/profile claim |
| Audience | aud/resource metadata | aud |
| Authorities | scope mapping | scope mapping |
| Expiry | exp per contract | exp |
| Sender binding | binding metadata | cnf/profile claim |

Do not compare display names/emails to conclude two principals share the same identity. If subject semantics differ, an identity mapping contract is needed.

## 35. Benchmark: comparing under identical production conditions

The workload needs:

- Realistic cold/warm pods and cache hit/miss distributions.
- Representative request concurrency, bursts, and QPS.
- Realistic token payload size/claim count.
- Multiple issuers/audiences and key rotation.
- AS introspection latency/replica lag/outage.
- JWKS timeout/unknown kid/key refresh.
- Revoke event/denylist lookup if JWT needs online state.
- Business database/tenant authorization latency.

Measure p50/p95/p99, throughput, CPU, heap/GC, network, AS QPS, JWKS traffic, error rate, and revoke staleness. Do not benchmark by disabling issuer/audience/expiry validation or increasing token lifetime outside security policy.

**Results must include both performance and security freshness.** A faster JWT path that fails to meet the revoke SLO is not a satisfactory choice.

## 36. Migration and coexistence: changing one resource at a time

A safe migration typically includes:

1. Inventory Client, AS, RS, gateway, issuer, audience, and grants.
2. Finalize token contract, revocation SLO, privacy, and failure policy.
3. Prepare JWT signing/JWKS or opaque introspection HA.
4. Test positive/negative vectors and principal/scope parity.
5. Enable the token profile for a small cohort.
6. Dual acceptance during overlap with clear routing and no fallback.
7. Stop legacy issuance, drain old tokens per lifetime/revoke/cache budget.
8. Stop legacy acceptance by cohort.
9. Remove unused credentials/caches/dependencies only when no consumers remain.
10. Keep rollback window, dashboards, and owners.

Do not retire introspection globally if other resources still use opaque tokens. Do not stop accepting old tokens before announcing and having an approved cutoff, unless a security incident requires hard revocation.

## 37. Incident response: handling by token type

### Opaque token exposed or revocation ineffective

1. Revoke token/grant at AS per required scope.
2. Confirm authoritative commit.
3. Invalidate/tombstone all positive caches and event consumers.
4. Probe all RSs/gateways/regions.
5. Measure last successful new authentication and compare against SLO.
6. If stale acceptance exceeds budget, handle as a security incident.

### JWT signing key compromised

1. Activate emergency key response.
2. Stop signing with the compromised key.
3. Publish trust/key status update and make RS refresh/invalidate via the designed mechanism.
4. Identify affected tokens/issuers/resources.
5. Rotate key and check unknown-kid/JWKS cache.
6. Re-issue tokens/reauthenticate per incident policy.
7. Do not re-enable a compromised key/path just to reduce outage.

### Specific JWT needs revocation

If an offline RS only checks signature and exp, the token may continue being accepted until exp. Use a jti denylist, grant/account version, or online state check if security requirements need early revocation. Do not revoke a shared signing key to block a single token without assessing blast radius.

## 38. Anti-patterns in choosing tokens

1. **Choosing JWT because it is “faster” without accounting for revocation.** Can violate the security SLO.
2. **Choosing opaque because it is “more secure” without operating AS HA.** Introspection becomes a point of failure.
3. **Treating JWT payload as encrypted.** JWS payloads are usually readable.
4. **Using ID tokens for APIs.** Wrong token purpose/profile.
5. **Checking only signature.** Skipping issuer/audience/time/profile.
6. **Trusting alg/JWKS URL from the token.** Creates algorithm/key injection risk.
7. **Wildcard audience for all APIs.** Increases blast radius.
8. **Caching opaque active=true for too long.** Revocation staleness increases.
9. **Failing open on AS timeout.** Cannot verify yet still granting permissions.
10. **Offline JWT while claiming instant revocation.** No state propagation exists.
11. **Using one token for all resources.** Difficult to maintain audience boundaries.
12. **Choosing token type company-wide without assessing each API's risk.** Can choose wrong for admin/financial paths.
13. **No issuer allowlist.** Trust can be controlled from the request.
14. **Using one kid as a global key identity.** Kid only has meaning within an issuer/JWKS context.
15. **No key rotation overlap.** K2 rollout can cause outages.
16. **No emergency key compromise plan.** No containment plan when private key is exposed.
17. **Putting PII/secrets into JWTs.** Leaks data via the token.
18. **Using subject as cache key.** Mixes token scope/audience/state.
19. **Allowing validator fallback when validation fails.** Token confusion.
20. **Evaluating solely by latency benchmarks.** Ignoring privacy, revocation, availability, and operations.

## 39. Self-check questions and design exercise

### Self-check questions

1. How do OAuth access tokens and JWTs differ conceptually?
2. Why does JWT not automatically equate to an access token?
3. How does an RS verify an opaque/reference token?
4. What does RFC 7662 active represent?
5. Which trust inputs does JWT offline validation need?
6. Why is a valid signature not enough to authorize?
7. Is a JWS payload encrypted by default?
8. When might JWE be necessary?
9. Why does an opaque token not automatically guarantee immediate revocation?
10. Why can an offline JWT continue to be accepted after revocation?
11. How does positive caching affect the revoke SLO?
12. How does JWKS cache differ from introspection cache?
13. Why must issuer/audience be checked separately?
14. Why can the same kid across two issuers not share trust?
15. When should opaque be chosen for an admin API?
16. When is JWT suitable for a high-volume read API?
17. When is hybrid reasonable?
18. Why must hybrid not fall back between validators?
19. How does a refresh token differ from an access token?
20. Which threats do DPoP/mTLS reduce and which threats do they not solve?
21. Which failure modes must be in the token decision record?
22. How to measure revocation staleness end-to-end?
23. When must positive cache fail closed?
24. What goal does the RFC 9068 token profile address?
25. Which test vectors prove audience isolation?

### Exercise: choose tokens for three resources

Assumptions:

```text
AS:
  issuer=https://auth.lab.example
  supports RFC 7662 introspection
  supports JWT access tokens and JWKS

Resource servers:
  catalog-api: read-only, high QPS
  payment-api: refund and transfer operations
  admin-api: disable account and rotate credentials

Requirements:
  catalog can tolerate a bounded 30-second revoke window
  payment/admin need current authorization at transaction commit
  no API accepts a token for another audience
  no raw token or PII in logs
  JWKS and introspection failures have explicit behavior
```

**Submit 8 deliverables:**

1. Token choice for each resource and rationale.
2. Risk matrix/threat model.
3. Issuer/audience/scope/token profile contract.
4. Expiration and revocation SLO.
5. Cache/failure policy for opaque and JWT paths.
6. Key lifecycle/JWKS plan if using JWT.
7. Spring Security configuration/test vectors for each RS.
8. Decision record with tradeoffs, assumptions, owners, and review conditions.

## 40. Decision checklist and takeaways

### Checklist before finalizing

| Question | Required evidence |
| --- | --- |
| Is the token an access token or ID/refresh token? | OAuth/OIDC flow contract |
| Which resource receives the token? | Exact audience |
| Which issuer is trusted? | Allowlist and key/AS configuration |
| How fast must revocation be? | SLO from AS commit to last RS acceptance |
| How is an AS outage handled? | Timeout/circuit/fail-closed policy |
| Is JWT signing/JWKS mature? | Key custody, rotation, emergency runbook |
| Do claims expose sensitive data? | Data minimization/privacy review |
| Is scope mapping consistent? | AS–RS contract and parity tests |
| Is cache within the freshness budget? | Hard TTL, invalidation, expiry guard |
| Is sender binding needed? | Threat model and proof tests |
| Are there multiple issuers/resources? | Partition trust by issuer/audience |
| Is performance measured properly? | Comparable p95/p99 + revoke freshness |
| Are rollback/migration clear? | Cohort, drain, no-fallback, owner |

### Takeaways

**Choosing the token type is an architectural decision based on risk, revocation, availability, privacy, performance, and operational capability.** Opaque/reference tokens let the RS query the AS for current token state via introspection, but introduce remote dependency and cache/replica staleness. JWT access tokens allow the RS to verify offline using trusted public keys, but require signing-key/JWKS lifecycle, issuer/audience/profile/time validation, and an additional revocation strategy if early blocking is needed. A JWT is not inherently an OAuth access token; ID tokens and refresh tokens have distinct purposes. **No option is safe by format alone**: every resource must have an audience/scope contract, token lifetime, failure policy, privacy controls, and test evidence. Hybrid approaches can be used per resource/risk tier, but routing must be explicit with no fallback between validators. Lock in hard constraints first, benchmark second, and revisit the decision when traffic, threat model, or operations change.
