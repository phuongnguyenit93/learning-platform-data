# Resource Server with Multiple Issuers

> **Chapter:** Resource server
> **Module scope:** `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` — trust models and token lifecycles in authentication, authorization, and OAuth 2.0/OIDC; distinguishing JWT/opaque tokens and access/refresh tokens; issuing and validating claims, scopes, audiences, storage, revocation, and defending against token theft or replay.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what an **issuer** is and why a resource server may need to accept access tokens from multiple authorization servers.
2. Design a **trusted issuer allowlist** and verify each token using the configuration and keys of the exact issuer that issued it.
3. Distinguish **token authentication** (`iss`, signature, `exp`, `aud`) from **resource access authorization** (scope, role, tenant, data owner).
4. Configure Spring Security Resource Server to accept multiple JWT issuers in a controlled way, including per-issuer audience validation.
5. Handle differences between **JWT** and **opaque access tokens**, as well as confusion risks across tokens, users, and tenants.
6. Design negative tests, monitoring, and a process for revoking trust when an issuer is decommissioned or compromised.

## 2. Real-World Problem

An `orders-api` is used by two systems:

- Internal users sign in through **Issuer A**, e.g., `https://login-a.example.test/realms/employees`.
- Partner users sign in through **Issuer B**, e.g., `https://login-b.example.test/realms/partners`.

Both authentication systems can issue **access tokens** that the API needs to accept. Token A is signed with A's keys; token B is signed with B's keys. The two issuers may differ in login methods, signing keys, claim schemas, scopes, and lifetime policies.

```mermaid
flowchart LR
    CA[Employee Client] --> ASA[Authorization Server A]
    CB[Partner Client] --> ASB[Authorization Server B]
    ASA -->|Access token iss=A| API[Resource Server: orders-api]
    ASB -->|Access token iss=B| API
    API --> POL[Check audience, scope, tenant]
    POL --> DATA[(Order data)]
```

The challenge is not merely loading multiple sets of public keys. The API is **expanding its trust boundary**: accepting identities and permissions asserted by multiple token-issuing organizations or systems. That expansion must be an explicit governance decision.

### Terms to Distinguish

| Term | Role |
| --- | --- |
| **Authorization Server (AS)** | Component issuing access tokens under OAuth 2.0; may simultaneously act as an OpenID Provider (OIDC). |
| **Issuer (`iss`)** | Exact identifier of the token issuer; typically an HTTPS URL. |
| **Resource Server (RS)** | API protecting resources and evaluating tokens and permissions on every request. |
| **Client** | Application requesting tokens; an application's client ID/secret does not replace RS token verification. |
| **Audience (`aud`)** | Target resource/service for which the token is intended; prevents cross-API token misuse. |
| **Subject (`sub`)** | Principal referenced by the token; carries full meaning only within the scope of its issuer. |
| **Scope/permission** | Permissions the token is authorized to express; the RS must still apply its own data policies. |

**An issuer is not a tenant.** One issuer may serve many tenants, and one tenant may trust multiple issuers during a migration. Define explicit relationships among issuer, tenant, audience, and permissions rather than inferring a 1-to-1 mapping from URLs.

## 3. Resource Server Trust Model

A single-issuer RS typically declares `issuer-uri`, fetches metadata/JWKS from a trusted address, and verifies tokens. With **multiple issuers**, configuration expands into a set of independent policies:

```text
Trusted issuer A
  issuer = https://login-a.example.test/realms/employees
  jwks   = configured discovery/JWKS for A
  audience = api://orders-internal
  RS-recognized scopes = orders.read, orders.write
  tenant/data group = internal

Trusted issuer B
  issuer = https://login-b.example.test/realms/partners
  jwks   = configured discovery/JWKS for B
  audience = api://orders-partner
  RS-recognized scopes = orders.read
  tenant/data group = registered-partner

Issuer C / any other URL
  not in trusted list -> reject
```

This is a **policy example**, not a rule that every system must use distinct audiences. If two issuers both issue for the same resource identifier, sharing `aud` can also be valid, provided appropriate data boundaries and permissions are still enforced.

Principles:

1. **Explicit allowlist:** accept only `iss` values that have been reviewed and governed. Never add issuers dynamically from request inputs or unverified tokens.
2. **Isolate trusted keys:** tokens from A must be verified with A's keys. Never try every JWKS until one succeeds while skipping issuer validation.
3. **Exact issuer matching:** `https://id.example.test/a` differs from `https://id.example.test/b`; trailing slashes, paths, schemes, and ports can identify distinct issuers. Match against registered identifiers, not substrings or domain suffixes.
4. **Audience binding:** accept only tokens meant for this API. Login tokens for other apps or tokens for other APIs are not valid here.
5. **Independent authorization:** a valid signature does not grant a client or user access to arbitrary orders or tenants.
6. **Trust lifecycle:** add or remove issuers via approved deployment/change processes; revoking trust should have predictable impact on active users.

## 4. Multi-Issuer Token Processing Flow

```mermaid
flowchart TD
    A[Request with Bearer token] --> B{JWT token?}
    B -->|Yes| C[Read unverified iss solely to select config]
    C --> D{iss in allowlist?}
    D -->|No| X[401 Unauthorized]
    D -->|Yes| E[Select decoder and JWKS bound to issuer]
    E --> F{Signature, alg, iss, exp, nbf valid?}
    F -->|No| X
    F -->|Yes| G{aud matches this API?}
    G -->|No| X
    G -->|Yes| H[Enforce scope, role, tenant, object-level policy]
    H --> I{Authorized for resource?}
    I -->|No| Y[403 Forbidden]
    I -->|Yes| Z[Return permitted data]
    B -->|No or opaque| O[Select introspection policy via trusted context]
    O --> P{Token active and valid issuer/audience?}
    P -->|No| X
    P -->|Yes| H
```

### 4.1. Selecting the JWT Issuer: Unverified Data

A JWT access token typically has the form `header.payload.signature`. To know which key set to use, the resolver may read `iss` from the payload **before signature verification**.

This is strictly a **routing step toward a trusted configuration**, not accepting the `iss` claim as true. An attacker can craft a JWT claiming `iss` is A, yet the token still has to pass signature verification with A's keys and all of A's validators. If `iss` is absent from the allowlist, the request must be rejected **before fetching any arbitrary metadata**.

**Critical mistake:**

```java
// WRONG PSEUDOCODE: lets any unverified issuer drive discovery!
String issuer = parseUnverifiedJwt(token).getIssuer();
JwtDecoder decoder = JwtDecoders.fromIssuerLocation(issuer);
return decoder.decode(token);
```

This approach can introduce **issuer confusion**, cause the RS to trust an attacker-controlled AS, or trigger SSRF by making the server fetch arbitrary URLs depending on how discovery is invoked. Even if the decoder verifies the signature, the signing key would come from an issuer the system never decided to trust.

### 4.2. Per-Issuer JWT Validation

After selecting the known configuration, the resource server checks at minimum:

- **Signature** is valid under an allowed key and algorithm of **that exact issuer**; reject `alg: none` and never follow arbitrary `jku`/`x5u` headers from the JWT. `kid` only looks up a key inside the configured issuer's key set.
- `iss` matches the **exact trusted issuer**; do not check only a shared host.
- `exp` has not expired; `nbf` is not in the future beyond allowed clock skew; enforce `iat` and other timing constraints per token contract.
- `aud` contains the expected API identifier according to the issuer's policy; `aud` can be a string or an array in JWTs.
- The token belongs to a **type accepted by the RS** (access token). If the issuer follows a JWT access token profile, validate `typ` per that profile; do not assume all JWT access tokens share the same `typ`.
- Additional claims (client, tenant, organization, assurance) are checked per the trust contract **after** authentication succeeds.

### 4.3. Checking Request Permissions

Only after token authentication succeeds does the RS evaluate:

- Do `scope` / `scp` grant the required operation permissions?
- Is the user allowed to access the **tenant** in the URL and this data record?
- Does the principal belong to the right organization, group, or ownership relationship for the object?
- Do scopes from two issuers share identical semantics, or must they map to separate internal permissions?

For example, `orders.read` from B does not imply permission to read A's internal orders. Returning `403 Forbidden` after authentication can be the right outcome even for a valid JWT.

## 5. Spring Security Resource Server Configuration Example (JWT)

Suppose the API uses **Spring Boot 3 / Spring Security 6** and accepts JWT access tokens from two registered issuers. To make both `iss` and `aud` explicit, we build a separate decoder and authentication manager **for each issuer**.

> This example uses the Servlet stack. Exact imports, packages, and configuration details may vary in specific Spring Security versions; test against your project's version before production use.

```java
package example.security;

import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.authentication.JwtIssuerAuthenticationManagerResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiIssuerResourceServerSecurity {

    private static final String ISSUER_A =
        "https://login-a.example.test/realms/employees";
    private static final String ISSUER_B =
        "https://login-b.example.test/realms/partners";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        // Static map: issuers outside this map receive no AuthenticationManager.
        Map<String, AuthenticationManager> managers = Map.of(
            ISSUER_A, jwtManager(ISSUER_A, "api://orders-internal"),
            ISSUER_B, jwtManager(ISSUER_B, "api://orders-partner")
        );

        AuthenticationManagerResolver<String> trustedManagers = managers::get;
        AuthenticationManagerResolver<HttpServletRequest> resolver =
            new JwtIssuerAuthenticationManagerResolver(trustedManagers);

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth
                .authenticationManagerResolver(resolver)
            );

        return http.build();
    }

    private static AuthenticationManager jwtManager(
        String issuer, String requiredAudience
    ) {
        // Discovery/JWKS initialized only for issuers in the configured allowlist.
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> defaultValidation =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidation = jwt ->
            jwt.getAudience() != null && jwt.getAudience().contains(requiredAudience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Access token is not intended for this resource server",
                        null
                    )
                );

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            defaultValidation,
            audienceValidation
        ));

        JwtAuthenticationProvider provider = new JwtAuthenticationProvider(decoder);
        return provider::authenticate;
    }
}
```

**Important points in this example:**

1. The resolver may read unverified `iss` to look up in the map, yet **only the two configured issuers exist**. No arbitrary client-supplied URL is ever trusted.
2. Each decoder must verify its own signature and `iss`; the extra validator requires **the API's specific audience**. Never assume Spring automatically checks business audience if the application has not configured it.
3. `JwtAuthenticationProvider` by default converts scopes in `scope`/`scp` into `SCOPE_...` authorities. If an AS puts permissions in another claim (`roles`, `permissions`), configure an **approved converter for that issuer**.
4. `hasAuthority("SCOPE_orders.read")` is only a **coarse-grained check**. Real endpoints must still verify tenant, roles, and access rights for individual orders.
5. The decoder may need access to discovery/JWKS at initialization or key refresh. Design startup behavior, timeouts, caching, and IdP disconnect handling; never disable signature checks "to keep the API up."

This example focuses on issuer selection, signature, timestamps, and audience. For an AS capable of issuing **ID tokens and access tokens with overlapping audiences**, enforce **token-type** validation per the AS contract (such as token type/profile and required claims), and explicitly configure allowed signing algorithms. Do not treat this snippet as exhaustive for every JWT profile. For pure Bearer-token APIs without session cookies, configure CSRF appropriately for your architecture; if cookie login is also served on the same app, never disable CSRF on cookie-authenticated flows just to simplify the example.

If you only need default issuer checks across a static set, Spring Security offers APIs like `JwtIssuerAuthenticationManagerResolver.fromTrustedIssuers(...)` in supported versions. However, when per-issuer audience, claims, authority converters, or policies differ, **separating authentication managers** as above keeps boundaries clearer.

### 5.1. Tenant and Ownership Policies Must Be Added

For tenant-partitioned data, business-layer code must bind records to the authenticated principal. Abstract rule example:

```text
Input:
  issuer = verified "iss" claim
  subject = verified "sub" claim
  requestedTenant = tenant in URL or DB record
  permissions = permissions mapped per issuer policy

Check:
  trustBinding(issuer, subject) -> permitted memberships / tenants
  requestedTenant is in memberships
  required permission matches operation and object
  SELECT data with predicate tenant_id = requestedTenant

If any check fails -> 403; never query another tenant's data.
```

In the database, when associating users with issuers, use the logical composite key **`(issuer, subject)`**. Two users from different issuers can both have `sub = 123`; using `sub` alone as a global key causes **identity collisions**. Likewise, never treat matching `email` addresses as the same account without a protected account-linking flow.

### 5.2. Different Permissions per Issuer

If A issues `scope=orders.write` for staff while B issues the same scope name for resellers, the RS must apply the appropriate policy:

| Request | Issuer | Scope | Additional business condition | Result |
| --- | --- | --- | --- | --- |
| Read internal employee order | A | `orders.read` | Employee has permission on the order | May be allowed |
| Read partner tenant's order | B | `orders.read` | `sub` is bound to the matching tenant and order | May be allowed |
| Read internal order with partner token | B | `orders.read` | No internal tenant permission | Reject **403** |
| Create order with read-only partner token | B | `orders.read` | Lacks write permission | Reject **403** |
| Call orders API with token meant for inventory | A | `inventory.read` | `aud` is not intended for orders API | Reject **401** |

Scope is a permission claim asserted by the AS. The RS makes the final authorization decision on **specific resources**.

## 6. How Do JWT and Opaque Tokens Differ in Multi-Issuer Setups?

| Feature | JWT access token | Opaque access token |
| --- | --- | --- |
| Can `iss` be read from an unverified token? | Usually yes, though **untrusted** until verified | Usually **no**; the token string exposes no readable claims |
| Token verification | Signature + claim validators with issuer keys | Introspection or lookup managed by trusted AS/RS |
| Issuer selection | Read `iss` **solely to look up the allowlist**, then verify | Based on **preconfigured and bound context** (API/tenant/client/trusted gateway) |
| Revocation | Offline JWTs are hard to revoke immediately without extra mechanisms | Introspection can reflect active/revoked state |
| Primary risks | Trusting wrong issuer/key, missing `aud`, tenant mix-ups | Calling wrong introspection endpoint, leaking introspection credentials, trusting under-specified responses |

### 6.1. Opaque Tokens: Never Guess the Issuer from the Token String

An opaque token may be an unstructured string. The RS **cannot read `iss` from a payload** as with a JWT. Some systems attach custom routing prefixes to tokens, yet a prefix by itself does not prove the issuer unless guaranteed by an AS security contract.

Instead, the architecture should:

1. Determine the AS/introspection policy from **configured route, hostname, tenant context, or registered mapping**. If a caller supplies a selection hint, verify it against tenant permissions; never trust an arbitrary client-supplied header like `X-Issuer`.
2. Call only the corresponding AS **introspection endpoint** over HTTPS using backend credentials, with appropriate timeouts and rate limits.
3. Verify `active=true`, expiration, audience, scope, and client/issuer/tenant where provided. If the AS omits `iss`, bind the response to the **AS endpoint selected via trust policy**.
4. Never "try every issuer in turn" by spraying the same bearer token across multiple authentication servers. That creates uncontrolled load and leaks tokens to systems that should never see them.
5. Never accept ID tokens, refresh tokens, or arbitrary strings as access tokens merely because introspection returns a generic active flag; require a token-type and intended-audience contract.

### 6.2. Accepting Both JWT and Opaque Tokens

The RS must define clear rules stating **which issuer issues which token format and which route accepts which type**, along with dedicated verification per type. Never rely on "having two dots" to skip JWT validation or fall back to unbounded introspection.

For example, an API may expose separate endpoints for internal users and partners, each accepting tokens under a configured policy. Regardless of verification mechanism, **post-authentication business authorization logic** must remain consistent.

## 7. Access Tokens, ID Tokens, and Refresh Tokens

In OAuth 2.0/OIDC, these three credential types are never interchangeable:

- **Access token:** Used by the RS to authenticate API requests per issuer, audience, lifetime, and granted permissions. May be JWT or opaque.
- **ID token:** Used by an OIDC client to receive user authentication session details. An ID token's audience is typically the **RP's `client_id`**, not a resource server. APIs **must never accept ID tokens as access tokens**, even with a valid signature and `sub`.
- **Refresh token:** Used by an OAuth client to obtain new access tokens from the AS. **The RS must never use a refresh token to grant API access.** Rotation, sender constraining, and revocation rules for refresh tokens belong to the AS/client lifecycle.

A resource server does not directly validate PKCE: **PKCE** protects the OAuth client's authorization-code exchange step. The RS validates access tokens and enforces authorization on incoming API requests. Client Credentials is likewise a flow for **issuing tokens**; the RS simply validates access tokens with the right audience and scope.

## 8. Common Security Pitfalls

### 8.1. Accepting Issuers by Domain Suffix

```java
// WRONG: matching a trailing domain does not prove the same issuer.
if (issuer.endsWith("example.test")) {
    return trustToken();
}
```

Never use `startsWith`, `contains`, or loose regexes that match unintended paths or domains. Compare only exact registered issuer identifiers.

### 8.2. Sharing a Single JWKS Across All Issuers

JWT headers can carry `kid`; `kid` is meaningful only within the selected key set. If the system searches keys across all issuers by `kid`, or accepts arbitrary `jku`/`x5u` URLs from tokens, attackers can induce key confusion or SSRF against internal networks. Pin trusted `issuer → JWKS` mappings and enforce strict algorithm policies.

### 8.3. Checking Signature Only and Skipping `aud`

A JWT validly signed by issuer A might be intended for **inventory-api**. If **orders-api** accepts it merely because it shares the AS and has a valid signature, **token substitution / cross-resource token replay** occurs. Bind audience strictly to each API.

### 8.4. Treating `iss` + Scope as Sufficient for Tenant Access

Suppose both issuers A and B include `scope=orders.read`. If filters check only scope, a B user could try calling `/api/tenants/internal/orders`. Enforce tenant membership and object-level permissions. Never merge users across issuers by `sub` or `email` alone.

### 8.5. Registering Issuers Dynamically from Requests

```text
GET /orders
X-Auth-Issuer: https://attacker.example.test

Server fetches discovery/JWKS from that URL -> WRONG
```

Never accept issuer URLs, JWKS URLs, or introspection endpoints from clients as trusted configuration. When onboarding a new partner, the onboarding workflow must document the issuer, metadata, audience contract, permissions, revocation process, and configuration owner.

### 8.6. Over-Reliance on Offline JWT Verification

Offline JWTs reduce AS calls, yet an RS may keep accepting issued tokens until `exp` even after the AS closes a session. For higher-risk operations, require short access-token lifetimes, status/denylist checks, or sender-constrained access tokens where supported. Never use refresh tokens as a workaround to re-check token status at an API.

## 9. Operations and Incident Handling

**Adding a new issuer:**

1. Identify the legal entity/system owning the AS and who has approval authority.
2. Register the exact `iss`, discovery/JWKS, allowed algorithms, audience, mandatory claims, and token policies.
3. Bind the issuer to role/scope mappings and allowed tenants; check for collisions in `sub`, `email`, and scopes.
4. Run positive and negative tests before adding to the deployment allowlist.
5. Monitor 401/403 rates, JWKS/introspection errors, and anomalous activity per issuer (without logging bearer tokens).

**Issuer key rotation:** valid JWKS key sets evolve over time. Caches need appropriate TTLs, timeouts, and refresh handling on new `kid` values (per library capabilities). Never disable signature verification when key rotation is out of sync; investigate configuration errors and coordinate with the issuer.

**Issuer outage:** JWTs may continue validating against cached JWKS within policy limits; opaque tokens usually depend on introspection. Fail closed on tokens that cannot be verified; configure retries, timeouts, and circuit breakers for stability, **and never default to allowing access**.

**Issuer compromised or decommissioned:** remove it from the allowlist, invalidate verification paths for old and new tokens at the RS once the update rolls out, block affected accounts/tokens per system policy, review audits, and notify stakeholders. Separate revocation of refresh tokens/sessions at the AS may require coordination with the issuer.

**Migrating from A to B:** temporarily trust both A and B for a bounded transition window, plan migration of principals from `(A, sub)` to `(B, sub)` via authenticated account linking, monitor remaining traffic on A, and then remove A. Do not keep dual-issuer trust open indefinitely just for convenience.

## 10. Mandatory Trust-Boundary Testing

| Test case | Expected result | Purpose |
| --- | --- | --- |
| JWT from A, valid A signature, `aud=api://orders-internal`, right scope and tenant | **200** or business success | Valid flow A |
| JWT from B, valid B signature, `aud=api://orders-partner`, right scope and tenant | **200** or business success | Valid flow B |
| Self-signed JWT claiming `iss=A` | **401** | Never trust claims before signature verification |
| Valid JWT from unlisted issuer C | **401** | Accept only registered issuers |
| Valid JWT from A with `aud=api://inventory` | **401** | Reject wrong-audience tokens |
| Expired JWT / future `nbf` | **401** | Enforce token lifetime |
| Token with `alg=none` or key from wrong issuer | **401** | Prevent forgery / key confusion |
| ID token used as bearer token on `orders-api` | **401** | Do not equate ID and access tokens |
| Valid JWT from A/B lacking required scope | **403** | Enforce operation permissions |
| Token from B with `orders.read` querying A's internal tenant data | **403** | Enforce tenant/object permissions |
| Two issuers with identical `sub=42` representing different people | Isolated identities | Prevent identity collisions |
| Opaque token routed to wrong issuer's introspection | **401** | Enforce AS-to-token binding |
| Token specifying `jku` pointing to an arbitrary URL | **401** or ignore header per profile | Never fetch keys outside trust config |

Status codes reflect error categories: **401 Unauthorized** for missing, malformed, or unverified tokens; **403 Forbidden** when an authenticated token lacks permissions. Resource-hiding policies may return 404 to avoid disclosing data existence; apply such policies consistently.

You can add integration tests backed by **controlled mock JWKS** for issuers A/B to exercise each key set, claim, audience, and tenant. Also test colliding `kid` values between two issuers to confirm the decoder never mixes key sets.

## 11. Self-Check Questions

**Question 1. If `iss` is unverified, why may the resolver read it to choose a decoder?**

Because it serves solely as an **allowlist-bounded routing hint**, not an authentication criterion. The selected decoder must still verify the signature and exact `iss`.

**Question 2. Once the signature is verified with A's JWKS, why must `aud` still be checked?**

The signing key proves a valid issuer, not that the token was issued for the current API. `aud` prevents tokens meant for other APIs from being accepted.

**Question 3. If two issuers both issue `sub=42`, are they the same person?**

No. Identity must be keyed by `(iss, sub)` or an internal identifier established via a verified account-linking workflow.

**Question 4. May an API use a frontend-supplied `X-Issuer` header to decide which issuer to trust?**

No. Self-declared headers are not trust evidence. You can route to a registered configuration and then **fully verify the token and tenant binding**, but never turn a header into a JWKS source or trust list.

**Question 5. Why is multi-issuer support harder with opaque tokens than with JWTs?**

Opaque tokens do not carry a readable issuer claim; the system must determine the introspection endpoint via trusted policy mapping, then verify status, permissions, and target audience.

**Question 6. Is `SCOPE_orders.read` alone enough to let user B read all data?**

No. Scope must be combined with issuer policy, tenant membership, and per-record permission checks.

## 12. Practice Exercise

An operations team is opening a shared API gateway for three groups: internal staff (issuer A), delivery partners (issuer B), and enterprise customers (issuer C). The API exposes `GET /tenants/{tenantId}/orders/{orderId}` and `POST /tenants/{tenantId}/orders`. Each issuer has its own JWKS and audience.

Design:

1. A trust configuration table for A, B, and C: issuer, audience, permission claims, tenant mapping, owner, and revocation rules.
2. A JWT request validation policy: issuer allowlist, per-issuer signature/key checks, `iss`, `exp`, `aud`.
3. An authorization policy: who can read/create orders for which tenant, how scopes combine with actual permissions, and how `sub` collisions across issuers are prevented.
4. At least **six negative test cases** covering a forged A token, valid issuer with wrong audience, ID token, expired token, missing scope, and B token reading tenant A.
5. A phased migration plan from issuer A to C, when to stop trusting A, how to monitor, and how to roll back if the new configuration causes errors.

**Design hint:** use a server-defined allowlist; dedicated JWT decoders per issuer and audience; store identities as `(iss, sub)`; enforce tenant/object policies; audit with issuer and denial reason codes without ever logging raw bearer tokens. Require approval to add issuers, and ensure removing an issuer immediately stops the RS from accepting its tokens.

---

**Key takeaway:** A multi-issuer resource server is a **system managing multiple trust boundaries**, not simply a JWT decoder loaded with extra keys. **Select the right issuer → verify the token against that issuer's configuration → check audience and lifecycle → authorize data and tenant** is a mandatory sequence where no step may be skipped.
