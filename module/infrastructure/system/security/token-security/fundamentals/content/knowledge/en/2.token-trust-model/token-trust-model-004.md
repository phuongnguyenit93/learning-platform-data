# Which Keys or Introspection Endpoints Does a Resource Server Trust?

## 1. The Core Problem: Trust an Issuing Authority, Not a Token String

In OAuth 2.0, a **resource server** is the API holding protected resources, such as `orders-api`. A client sends an **access token** to request access to the API. The token may be a self-contained JWT carrying claims, or an **opaque** string that the API cannot interpret locally. In either case, the first security question is:

> **Who is authorized to assert that this token is valid and intended for my API?**

The resource server must have a **pre-established trust configuration**: which authorization server (AS) is allowed to issue access tokens for the API, which issuer is accepted, which public keys/JWKS belong to that issuer, or which introspection endpoint is the authoritative source of truth. This configuration comes from deployment configuration, cross-system contracts, or verified metadata discovery—never from an address supplied by the client in the request.

Two common verification approaches:

| Access Token | Source Trusted by Resource Server | How Verification Works |
| --- | --- | --- |
| **Signed JWT** | Approved issuer and the **public key/JWKS** set published by that issuer | Verify the signature **at the API**, then check `iss`, `aud`, timestamps, token type, and permissions |
| **Opaque token** | Configured **introspection endpoint** of the authoritative AS | Send the token to the endpoint over a protected connection, authenticate the resource server itself, and use the `active` response along with resource/permission constraints |

A JWT with a valid signature from *some* arbitrary key is not trustworthy. An `active: true` response from *some* arbitrary URL is not trustworthy either. **The identity and authority of the verification source** is the decisive link.

### Learning Objectives

- Identify the issuer, JWKS, and introspection endpoint a resource server is permitted to trust.
- Distinguish JWT signature verification from token status verification via introspection.
- Explain why `kid`, `alg`, `iss`, `jku`, or `x5u` inside a token do not establish trust by themselves.
- Design audience, scope, lifetime, token revocation, and business authorization checks for a real-world API.

## 2. Trust Boundary Diagram

~~~mermaid
flowchart TB
    C["Client sends access token"] --> RS["Resource server: orders-api"]
    CONF["Trust configuration managed by deployment team"] --> RS
    RS --> MODE{"Verification mode"}
    MODE -->|"Signed JWT"| JWKS["JWKS of allowed issuer"]
    JWKS --> LOCAL["Verify signature + claims at API"]
    MODE -->|"Opaque token"| INTRO["Allowed introspection endpoint"]
    INTRO --> REMOTE["Verify active + claims/constraints at API"]
    LOCAL --> POLICY["Check scopes and resource permissions"]
    REMOTE --> POLICY
    POLICY --> DECISION{"Allow access?"}
    DECISION -->|"Conditions met"| YES["Return resource"]
    DECISION -->|"Conditions unmet"| NO["Reject"]
~~~

This flow has **two decision layers**:

1. **Authentication/token validation**: did the token originate from a trusted source, is it still valid, is it intended for `orders-api`, and is it genuinely an access token?
2. **Authorization**: does the token carry the required scopes/roles, and is the subject permitted to act on the specific order?

A valid signature or `active: true` only clears part of the first layer; neither grants permission to read every order.

## 3. Where Does the Initial Trust Anchor Come From?

Suppose a system has:

- API: `orders-api`.
- Approved authorization server: `https://auth.example.test`.
- Expected issuer: `https://auth.example.test`.
- Issuer JWKS URI: `https://auth.example.test/oauth2/jwks`.
- Issuer introspection URI: `https://auth.example.test/oauth2/introspect`.
- Audience accepted by the API: `orders-api`.

These addresses are **configuration examples**, not OAuth defaults. Real AS deployments may use different endpoints. The resource server learns these values from its trust configuration or verified metadata, such as an OpenID Connect / OAuth Authorization Server Metadata discovery document. When using discovery, verify that the `issuer` field in the metadata matches the expected issuer exactly before accepting the `jwks_uri` published by that metadata.

**Valid trust chain:**

1. Operations configures one accepted issuer, or an explicit list of issuers for multiple tenants.
2. The resource server accesses that issuer's metadata/JWKS or introspection endpoint over HTTPS with proper TLS certificate validation.
3. The resource server verifies tokens and accepts claims strictly according to **API policy**.

**Broken trust chain:**

1. A client sends a JWT with header `jku: https://evil.example/keys.json`.
2. The resource server downloads keys from this URL and observes a valid signature.
3. The resource server accepts the token even though it never trusted the issuer controlling that URL.

In the broken case, an attacker can generate a key pair and sign their own token. Signature verification succeeds mathematically, yet it **proves no issuing authority**. General rule: **a token is untrusted input until completely verified**.

## 4. The JWT Branch: Which Keys Does the Resource Server Trust?

### 4.1. Trusted Keys Are Those Bound to an Allowed Issuer

A signed JWT typically has three parts: `header.payload.signature`. The header may contain:

~~~json
{
  "alg": "RS256",
  "kid": "prod-key-2026-11",
  "typ": "at+jwt"
}
~~~

`kid` is solely an **identifier for selecting a key** within an already-trusted key set. It is neither a certificate nor proof of a valid issuer. Two independent issuers may use the same `kid`; key caches must be partitioned by issuer or trust configuration.

With asymmetric signatures like RSA/ECDSA, the AS holds the **private key** to sign; the resource server retrieves the **public key** from JWKS to verify. Never share private keys with APIs. With HMAC/symmetric keys, the verifier also holds a secret capable of signing tokens; that widens who can issue tokens, requiring tighter trust agreements and making it poorly suited for many independent resource servers.

A JWK can carry `kty`, `kid`, `use`, `alg`, and key parameters such as `n`, `e` for RSA. These fields are used to select and interpret a key **within a trusted JWKS**, not to expand the list of issuers.

### 4.2. Safe JWT Verification Sequence

1. **Define API policy**: which issuers are permitted, which audiences are valid, and which access token type and signing algorithms are accepted. For multi-tenancy, unverified `iss` may serve as a *lookup hint into an allowlisted issuer table*, but must never be used to contact an arbitrary new server.
2. **Fetch keys from a fixed/verified source**: the `jwks_uri` belonging to a trusted issuer over valid HTTPS. Never automatically follow `jku`/`x5u` URLs in the token.
3. **Check header within policy limits**: `alg` must be in the allowlist; reject `none` or RS256/HS256 algorithm confusion. `kid` may only be matched within the key set of the right issuer and compatible algorithm/key type.
4. **Verify signature with a trusted security library**. Never implement JWT cryptography yourself. If a matching key is not found, you may refresh the JWKS under rate limits; still reject the token if verification fails.
5. **Validate claims**: `iss` matches the issuer; `aud` contains `orders-api`; `exp` is not expired; `nbf` is not in the future; apply a small clock-skew allowance and check `iat`/token age if required. Check `typ`/token profile when applicable (e.g., JWT access tokens per RFC 9068).
6. **Verify intended purpose**: the API accepts only proper **access tokens**; never use OIDC ID tokens or refresh tokens to call APIs.
7. **Check permissions**: scopes, roles, tenant, resource owner, and business rules. A scope in a token is AS-asserted data; it does not replace record-level authorization checks.

You cannot conclude that a JWT **has not been revoked** from its signature, `exp`, and claims alone. An offline-verified JWT can continue to appear valid until expiration unless revocation or status-checking mechanisms exist.

### 4.3. Differences Between `iss`, `aud`, `kid`, and `scope`

| Field | Question It Resolves | Usage Rule |
| --- | --- | --- |
| `iss` (issuer) | Who claims to have issued the token? | Must match the **trusted configured issuer** after verification |
| `aud` (audience) | Which API/service is the token intended for? | Must contain a resource identifier accepted by this API |
| `kid` (key ID) | Which public key in the issuer's JWKS should be selected? | Used only to look up a key in an already-trusted key set |
| `alg` | Which signature algorithm? | Must match the allowlist and key type; never let the token dictate policy |
| `exp`, `nbf`, `iat` | During which time window is the token valid? | Check expiration, not-before time, and age limits per policy |
| `scope` or `scp` | Which API permissions were delegated? | Normalize per issuer contract, then check endpoint permissions |
| `sub`, `client_id` | Which subject and client are involved? | Interpret per token semantics and enforce business authorization |

Example: An OIDC ID token validly signed by `https://auth.example.test` with `aud = web-client` is **invalid for** `orders-api`. Even an access token with `aud = billing-api` and `scope = orders.read` must not be accepted at `orders-api`, because the audience does not match.

### 4.4. Key Rotation and Caching

An AS may publish both old and new keys in its JWKS during a transition window. The resource server should cache the JWKS carefully, refresh on expiration, and optionally refresh when encountering an unknown `kid`, while rate-limiting refreshes to prevent abuse/overload.

Typical rollout sequence: **publish new public key → give resource servers time to sync → begin signing with new private key → wait for tokens signed with old key to expire → remove old key**. Emergency revocation of a compromised key may require removing the key faster and rejecting old tokens—a security decision that can affect availability.

JWKS caching does not make arbitrary keys trustworthy. When the JWKS is unreachable, the resource server may verify only using cached keys that still conform to policy; if insufficient basis exists to verify, it must **fail closed (reject authentication)**.

## 5. The Opaque Branch: Which Introspection Endpoint Does the Resource Server Trust?

An opaque access token is a string that the resource server **has no contract to interpret locally**. It may look like a random string or even contain dots, yet format does not dictate verification method. Under the deployment contract, the resource server sends the token to the **authoritative AS's introspection endpoint** (RFC 7662).

This endpoint must be pre-configured or obtained from a trusted issuer's metadata. The resource server uses HTTPS and usually **authenticates itself** with dedicated credentials such as client credentials or another AS-supported method. A client presenting a bearer token to an API **must never choose the introspection endpoint** or supply credentials on behalf of the resource server.

Illustrative request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The AS may respond with:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "web-frontend",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "token_type": "Bearer",
  "exp": 1795403600
}
~~~

This is an **example** response; per RFC 7662, `active` is the core field while many others are optional depending on the AS and access policy. If the AS does not return `aud`, the resource server must still have a **contract guaranteeing that the token was issued/verified for the right resource**; never infer that every `active: true` token works on every API.

Verification sequence:

1. Call only the **fixed endpoint of an allowed AS** over TLS and authenticate the resource server per configuration.
2. If the response is `active: false`, or the AS does not recognize the token for this API, reject.
3. If `active: true`, continue verifying issuer, audience/resource binding, lifetime, token type, scopes, subject, and authorization policy based on AS-returned data and the integration contract.
4. If the introspection endpoint errors, times out, or returns an unverifiable response, **never fail open to allow access**. Choose appropriate operational error codes and observability, while always failing closed.

**Note:** `active: true` is a statement about token status in the context known to the AS, not a final decision that the user is allowed to read order 123.

### 5.1. Introspection Caching and Token Revocation

Calling introspection on every request helps the resource server see status changes faster, at the cost of extra latency and runtime dependency on the AS. Caching responses reduces load, but introduces a **window where a revoked token remains accepted** until the cache entry expires.

Caching policies should weigh endpoint sensitivity, token lifetime, and revocation requirements; cache TTL must never extend past `exp` when present. Never cache `active: true` responses indefinitely. For a stolen token or newly revoked permissions, the difference between caching for seconds versus minutes directly affects blast radius.

Opaque tokens **do not automatically guarantee instant revocation**: that still depends on the AS marking the token inactive, introspection frequency, and cache policy.

## 6. Comparison and Selection by System Requirements

| Criterion | JWT Verified via JWKS | Opaque Verified via Introspection |
| --- | --- | --- |
| Per-request verification | Usually performed locally | Usually requires calling the AS, unless cached |
| Runtime dependency on AS | Primarily when fetching/refreshing JWKS | Higher when live introspection is required |
| Revocation before `exp` | Needs extra mechanisms like denylist, introspection, or short lifetimes | AS can return `active: false`; delay depends on caching |
| Claims readable by token holder | JWT payload is normally readable even when signed | Token string does not inherently expose claims |
| Complexity of protecting trust source | Issuer, metadata, JWKS, algorithms, rotation | Endpoint, resource server auth, timeouts/caching |
| Audience and permission checks | API verifies validated claims itself | API checks introspection data and AS policy |

There is no single right choice for every service. Internal APIs needing low latency and tolerating short-lived tokens may favor JWTs; APIs requiring frequent status checks may prefer introspection. An AS can also issue JWTs that a resource server still chooses to introspect if the system contract supports it; **token format** and **verification method** are two distinct decisions.

## 7. Applying This in Java and Spring Security

The examples below illustrate how to bind a resource server to a trusted source. Depending on your Spring Boot/Spring Security version, advanced configuration API names may vary; check the documentation for your version before deploying.

### 7.1. JWT: Issuer and Audience Managed by the API

When the AS exposes standard discovery metadata, Spring Boot can initialize a decoder from the issuer:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Setting `issuer-uri` anchors a specific trust source and lets the framework discover JWKS, validate the issuer, and check standard timestamps. **Audience must still be bound for the API**; do not assume configuring the issuer alone blocks tokens issued for other services.

Example using an explicit decoder restricted to a fixed JWKS, RS256, and an added audience validator:

~~~java
@Bean
JwtDecoder jwtDecoder() {
    String trustedIssuer = "https://auth.example.test";
    String trustedJwks = "https://auth.example.test/oauth2/jwks";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(trustedJwks)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

    OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(trustedIssuer);

    OAuth2TokenValidator<Jwt> correctAudience = jwt -> {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(standard, correctAudience));
    return decoder;
}
~~~

This snippet is a bean method inside a `@Configuration` class; import the corresponding Spring Security classes. For RFC 9068 JWT access tokens or provider conventions like `typ`/`token_use`, you must **add an appropriate token-type check**, rather than treating this example validator as complete for every issuer. Permit only algorithms and profiles agreed upon in the contract with the AS.

Once the token is valid, endpoints still enforce permissions:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll());
    http.oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

The application must further check: is the account in `sub` permitted to read/modify **this specific order**? Configuring `SCOPE_orders.read` is only one gate; it does not replace ownership checks or multi-tenant policies.

### 7.2. Opaque: Configuring Introspection with the API's Own Identity

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: <value-from-secret-manager>
~~~

In real deployments, load secrets from environment variables or a secret manager; never commit real credentials to a repository. A `SecurityFilterChain` using `oauth2ResourceServer(oauth -> oauth.opaqueToken(Customizer.withDefaults()))` uses introspection for bearer token requests as configured. If you need to enforce `aud`, issuer, tenant, or normalize scopes per custom policy, add checks via the appropriate Spring Security extension point.

The `client-id`/`client-secret` in this example represent **the resource server's own credentials when calling introspection**. They are not the logged-in user's identity, do not replace the client's access token, and should not be shared across all APIs if per-resource-server permissions can be isolated.

## 8. Multiple Issuers, Multiple Tenants: A Common Trust Error

Suppose an API serves tenants A and B, each with a different AS:

| Tenant | Trusted Issuer | Trusted JWKS/Introspection |
| --- | --- | --- |
| A | `https://login-a.example.test` | Governed/approved endpoint for A |
| B | `https://login-b.example.test` | Governed/approved endpoint for B |

The resource server needs a governed allowlist or mapping: **issuer → key source/endpoint → audience/tenant rules**. The unverified `iss` field may only select **an existing entry**. Afterward, signature/endpoint, issuer, audience, and tenant must all be verified. Never create a new entry dynamically simply because a token declares an unfamiliar `iss`.

Mistakes to avoid:

- Using `kid` as a global lookup key, causing A's key to be mistakenly applied to B's token.
- Allowing any issuer under a domain without verifying the exact issuer identity.
- Accepting tenant B's token for tenant A's resource just because both have the `orders.read` scope.
- Using a shared introspection endpoint without confirming its authority over the token and requested resource.

If an API only trusts one issuer, a simple static configuration is generally safer than dynamic issuer selection. If the system is genuinely multi-tenant, explicitly test cross-issuer and cross-tenant token substitution cases.

## 9. Attack Scenarios and How the Resource Server Responds

| Scenario | Decisive Checkpoint | Safe Behavior |
| --- | --- | --- |
| Attacker self-signs a JWT and sets `jku` to their own JWKS | Key source must be published by a trusted issuer | Never load JWKS from a URL inside the token; reject |
| JWT uses `alg = none` or attempts HS256/RS256 swap | Configured algorithm and key-type allowlist | Reject before accepting signature |
| JWT has valid signature and issuer, but `aud = billing-api` | Audience binding | Reject at `orders-api` |
| ID token used to call an API | Token profile, audience, purpose | Reject despite valid signature |
| Opaque token returns `active = false` | Status at AS | Reject |
| Opaque token has `active = true`, but lacks `orders.read` | Scope and endpoint policy | Deny reading order |
| Introspection timeout | Status source unavailable | Never fail open; return an appropriate operational error |
| Stolen JWT that is not yet expired | Signature cannot detect whether the holder is a thief | Shorten TTL, narrow audience/scope, consider revocation or sender-constrained tokens |
| Old signing key compromised | Key and token lifecycle | Rotate/revoke key, assess impact on already-issued tokens |
| Another tenant's token has the same scope | Issuer/tenant/resource ownership | Deny cross-tenant access |

In HTTP Bearer authentication, missing/invalid tokens typically yield **401** with an appropriate `WWW-Authenticate` header; valid tokens with insufficient scope typically yield **403**. Introspection infrastructure failures should be distinguished operationally from invalid tokens for observability, and in no case should an outage default to granting access.

### Mitigating Token Theft and Replay

**Bearer** access tokens can be used by anyone possessing the token string within its validity window. Resource servers should enforce HTTPS, never log full tokens, protect storage locations, use short lifetimes, narrow scopes/audiences, and monitor abnormal access.

For high-risk systems, use **sender-constrained tokens** such as DPoP (RFC 9449) or mutual TLS (RFC 8705) when supported by AS, client, and resource server. The API must then verify proof binding the token to the sender's key/certificate, not merely inspect the token. `jti`, replay detection, and denylists can assist in specific scenarios, though you should not assume the mere presence of `jti` prevents replay by itself.

## 10. Implementation Checklist and Self-Check Questions

Before exposing an OAuth 2.0–protected endpoint, check:

1. **Trust bootstrap:** Have you precisely defined which AS/issuers may issue access tokens for the API? Do metadata, JWKS, or introspection come from that source?
2. **JWT:** Are algorithms restricted, signatures verified, and `iss`, `aud`, `exp`, `nbf`, and token profile validated? Are token-specified keys/URLs rejected?
3. **Opaque:** Does the API authenticate when calling the right introspection endpoint over HTTPS? Does it reject `active: false`, missing audience/resource binding, and timeouts (fail closed)?
4. **Authorization:** Do endpoints check scopes as well as per-record/tenant permissions? Are ID tokens, access tokens, and refresh tokens kept strictly distinct?
5. **Operations:** Are key rotation, JWKS/introspection caching, emergency revocation, error monitoring, and stolen-token mitigations planned?

**Answer yourself:** (a) If a JWT has a valid signature using a key downloaded from an arbitrary `jku`, should the resource server accept it? (b) If introspection returns `active: true`, does that automatically permit reading every order? (c) If a JWT from issuer A has `aud` targeting API B, will API A accept it?

**Answers:** (a) No—there is no proof the key belongs to a trusted issuer. (b) No—you must check which resource the token is for, its scopes, and business permissions. (c) No—the audience does not match, even if the signature and issuer are valid.

## Standards for Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization server, client, and resource server roles.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending bearer tokens and error codes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` and introspection metadata.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): key and claims model.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer metadata.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): avoiding algorithm, key, and JWT context confusion vulnerabilities.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and purpose validation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.

**Key takeaway:** A resource server trusts **approved issuers and verification sources**. JWTs are verified with keys/JWKS belonging to that issuer; opaque tokens are verified at an authoritative introspection endpoint. After validating the token, the resource server must still independently verify audience, scopes, and resource access permissions.
