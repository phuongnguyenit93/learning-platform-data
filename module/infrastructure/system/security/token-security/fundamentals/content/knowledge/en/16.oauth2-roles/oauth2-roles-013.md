# Metadata endpoint

Suppose the `orders-web` application wants to use OAuth 2.0/OpenID Connect (OIDC) with an identity server whose **issuer** is `https://id.example.test`. The application needs to know where to send users to sign in, where to exchange authorization codes, and which public keys verify ID tokens. Meanwhile, the `orders-api` API must verify access tokens without **blindly trusting an arbitrary key or issuer asserted inside the token**.

The **metadata endpoint** addresses **configuration discovery**: a JSON document publishing the endpoints and capabilities of an authorization server (AS) or OpenID Provider (OP). It **does not grant user permissions, issue access tokens, or validate JWTs on its own**. You must start from a trusted issuer, fetch metadata over a protected connection, match the issuer, and then execute each protocol's own rules.

This lesson belongs to the **OAuth2 roles** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on the roles of client, AS, and resource server when using **RFC 8414** and **OIDC Discovery**, distinguishing metadata from JWKS/introspection/revocation, connecting JWT vs. opaque tokens, issuer–audience–scope, caching/key rotation, Spring Security implementation, and security scenarios.

## 1. Which roles does the metadata endpoint serve?

In OAuth 2.0, distinguish four roles:

| Role | Responsibility | Example |
|---|---|---|
| **Resource owner** | Entity holding rights over resources and participating in granting access per grant/policy. | User owning orders. |
| **Client** | Requests access permissions and uses access tokens to call resource servers. | `orders-web` or mobile app. |
| **Authorization server (AS)** | Processes grants, issues access/refresh tokens, publishes metadata, JWKS, and related services. | `https://id.example.test`. |
| **Resource server (RS)** | Verifies access tokens, checks scope/audience, and enforces resource permissions. | `orders-api`. |

In OIDC, the **OpenID Provider (OP)** supplies the identity login layer over OAuth 2.0, and the **Relying Party (RP)** is the client consuming ID tokens. An OP is typically also an authorization server, yet **ID tokens** and **access tokens** serve different purposes.

```mermaid
flowchart TD
    U[Resource Owner] --> C[OAuth Client / OIDC RP]
    C -->|Discovers configuration from trusted issuer| M[AS/OP Metadata Endpoint]
    M -->|Authorization, token, JWKS URIs| C
    C -->|Authorization Code + PKCE| AS[Authorization Server / OP]
    AS -->|Access token, ID token when OIDC| C
    C -->|Bearer access token| RS[Resource Server]
    RS -->|JWKS or introspection from trusted AS| AS
    RS -->|Checks object permissions| DATA[(Protected resource)]
```

**The AS/OP publishes metadata**; OAuth/OIDC clients use it to discover authentication flows, while RSs may use metadata and JWKS to validate access tokens per profile. Metadata is fetched/cached as needed—there is no requirement for the RS to re-fetch metadata on every HTTP request.

## 2. Metadata endpoint definition and two common standards

**OAuth 2.0 Authorization Server Metadata (RFC 8414)** defines the JSON metadata document for an AS. For an issuer without a path:

```text
Issuer:
https://id.example.test

OAuth AS metadata:
https://id.example.test/.well-known/oauth-authorization-server
```

**OpenID Connect Discovery 1.0** defines the OP configuration document:

```text
OIDC provider configuration:
https://id.example.test/.well-known/openid-configuration
```

Both are **well-known endpoints** for discovering configuration, yet their documents and mandatory fields are not identical.

| Criterion | RFC 8414 | OIDC Discovery |
|---|---|---|
| Focus | OAuth authorization server capabilities and endpoints. | OpenID Provider configuration for OIDC login. |
| Common well-known path | `/.well-known/oauth-authorization-server` | `/.well-known/openid-configuration` |
| Typical details | `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, grant/response capabilities. | Similar fields plus `userinfo_endpoint`, `subject_types_supported`, `id_token_signing_alg_values_supported`. |
| Consumers | OAuth clients, RSs, and integration tooling. | OIDC relying parties and components handling OIDC profiles. |
| Grants permissions itself? | No. | No. |

Depending on the provider, an issuer may support both well-known locations; never assume every AS supports OIDC. If an API uses only opaque access tokens, metadata does not automatically replace an explicit introspection contract.

## 3. RFC 8414 response example

HTTP request:

```http
GET /.well-known/oauth-authorization-server HTTP/1.1
Host: id.example.test
Accept: application/json
```

Illustrative returned document:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/oauth2/authorize",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "jwks_uri": "https://id.example.test/oauth2/jwks",
  "response_types_supported": ["code"],
  "grant_types_supported": [
    "authorization_code",
    "refresh_token",
    "client_credentials"
  ],
  "code_challenge_methods_supported": ["S256"],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ],
  "scopes_supported": ["orders.read", "orders.write"],
  "introspection_endpoint": "https://id.example.test/oauth2/introspect",
  "revocation_endpoint": "https://id.example.test/oauth2/revoke"
}
```

This is an **illustrative configuration** for a hypothetical AS. Real ASs may support different grant types, scopes, PKCE methods, or endpoints. Some fields are optional per profile; never guess unpublished endpoints without an explicit configuration contract.

**`response_types_supported`, `grant_types_supported`, and `scopes_supported` describe AS capabilities**, not what every client is allowed to use. Client `orders-web` cannot request `client_credentials` or arbitrary scopes just because metadata advertises AS support.

## 4. OIDC Discovery example

An OpenID Provider might return:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/oauth2/authorize",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "jwks_uri": "https://id.example.test/oauth2/jwks",
  "userinfo_endpoint": "https://id.example.test/oidc/userinfo",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email", "orders.read"],
  "claims_supported": ["sub", "iss", "aud", "exp", "iat", "email"]
}
```

Here, `userinfo_endpoint` returns user information per access token and OIDC policy, **distinct from the metadata endpoint**. `claims_supported` describes claims the OP can support, **not a guarantee every token or response contains all of them**.

In OIDC, clients validate the **ID token** for `iss`, `aud` matching client ID, signature, timestamps, and `nonce`/`azp` conditions where applicable. Business APIs accept only **access tokens with matching audience**, never substituting ID tokens even if signed by the same OP.

## 5. Issuers with paths and constructing well-known URIs

When the issuer is `https://id.example.test`, both well-known URLs are straightforward. However, an issuer may include a per-tenant path:

```text
https://id.example.test/tenant-a
```

Under **RFC 8414** URI rules, the well-known path is inserted between the host and the issuer's path. Example:

```text
https://id.example.test/.well-known/oauth-authorization-server/tenant-a
```

Under common **OIDC Discovery** rules, the well-known suffix is appended after the issuer path:

```text
https://id.example.test/tenant-a/.well-known/openid-configuration
```

These two patterns **must not be swapped**. Discovery libraries must construct URLs matching the standard/profile they implement. With multi-tenant issuers, verify that `issuer` inside the fetched JSON **matches the configured issuer exactly**, preventing one tenant's tokens from inheriting another tenant's trust anchor.

Never construct a trusted issuer from arbitrary client-supplied query parameters or headers and fetch those URLs.

## 6. Key metadata fields

| Field | Meaning | Considerations |
|---|---|---|
| `issuer` | AS/OP identifier. | Exact match with trusted issuer; verify token `iss` during validation. |
| `authorization_endpoint` | Where clients initiate authorization flows. | Redirect URI, `state`, PKCE, and mix-up defenses remain mandatory. |
| `token_endpoint` | Where clients exchange codes/refresh tokens/grants. | Never send secrets or authorization codes to untrusted hosts. |
| `jwks_uri` | URI publishing public JWK keys. | Never private keys; keys must belong to the issuer and allowed algorithms. |
| `response_types_supported` | Response types the AS can support. | Does not mean every client is allowed them. |
| `grant_types_supported` | OAuth grants supported by AS. | AS capability differs from granted client rights. |
| `code_challenge_methods_supported` | PKCE methods supported by AS. | Prefer S256 when using Authorization Code + PKCE. |
| `token_endpoint_auth_methods_supported` | How clients can authenticate at the token endpoint. | Browser/mobile public clients cannot safeguard backend-style client secrets. |
| `scopes_supported` | Scopes advertised as supported by AS. | Not the scopes currently granted to a token. |
| `introspection_endpoint` | Token checking endpoint per RFC 7662 when supported. | Requires resource server authentication and authorization. |
| `revocation_endpoint` | Where clients can request token revocation. | Does not automatically invalidate all issued JWT access tokens immediately. |
| `registration_endpoint` | Dynamic client registration when allowed by AS. | Never self-register and receive secrets outside policy. |
| `userinfo_endpoint` (OIDC) | Returns user claims. | Distinct from metadata and business resource APIs. |
| `claims_supported` (OIDC) | Claims the OP may provide. | Not the claims actually granted per user. |
| `subject_types_supported` (OIDC) | Subject identifier types. | Not the user's OAuth roles. |
| `id_token_signing_alg_values_supported` (OIDC) | ID token algorithms supported by OP. | Not automatically sufficient as a JWT access token allowlist. |

Additionally, extensions may add metadata for PAR, request objects, mTLS aliases, or security policies. Applications should consume only fields whose semantics and validation they fully understand.

### Supported does not mean granted

Suppose metadata advertises:

```json
{
  "scopes_supported": [
    "orders.read",
    "orders.approve",
    "payments.charge"
  ]
}
```

Never conclude that:

- Client `orders-web` has been granted `payments.charge`.
- User `user-123` holds role `ORDER_MANAGER`.
- The current access token contains `orders.approve`.
- `orders-api` can skip tenant, owner, or limit checks.
- Every user will receive a refresh token simply because the AS supports `refresh_token`.

Always validate **actual tokens and grants**, never making authorization decisions from capability lists.

## 7. Metadata endpoint vs. the remaining endpoints

A metadata document may contain URLs, yet **the document itself is not** those services.

| Endpoint | Purpose | Typical access pattern |
|---|---|---|
| AS metadata / OIDC discovery | Publishes JSON configuration. | Usually publicly readable over HTTPS. |
| JWKS URI | Publishes public keys. | Usually public; trust anchors must be constrained. |
| Authorization endpoint | User authorization interaction. | Browser redirect; authentication/consent per AS. |
| Token endpoint | Issues access/refresh/ID tokens per grant. | Client/grant validation, client auth when needed, TLS. |
| Introspection endpoint | Queries `active` and token metadata. | Authorized RS/caller only; never open for anyone to probe tokens. |
| Revocation endpoint | Requests AS revoke tokens. | Appropriately identified/authenticated client, TLS. |
| UserInfo endpoint | Returns OIDC claims. | Valid access token and claims policy. |

**JWKS contains public keys**, never private keys, refresh tokens, or client secrets in metadata. Knowing the `introspection_endpoint` URL grants no anonymous client permission to inspect arbitrary access tokens.

## 8. Trust chain of an OAuth/OIDC client

The client is preconfigured with:

```text
trustedIssuer = "https://id.example.test"
```

Only then does it discover metadata:

1. Build the well-known URL per RFC 8414 or OIDC Discovery.
2. Connect over HTTPS, verify TLS, and enforce timeouts, redirects, JSON size, and host trust policies.
3. Parse metadata and match `issuer` in the response against `trustedIssuer`.
4. Extract required endpoints and capabilities.
5. Run Authorization Code + PKCE with `state`, registered redirect URIs, and mix-up defenses.
6. If OIDC, validate ID tokens with keys/claims per OP profile.
7. Send **access tokens** targeting the resource server's audience when calling business APIs.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth/OIDC Client
    participant M as AS/OP Metadata
    participant AS as Authorization Server
    participant API as Orders Resource Server
    C->>C: Configures trustedIssuer
    C->>M: GET well-known metadata over HTTPS
    M-->>C: issuer, endpoints, jwks_uri, capabilities
    C->>C: Matches issuer and resolves trusted endpoints
    C->>AS: Authorization request with PKCE/state
    AS-->>C: Authorization code
    C->>AS: POST token endpoint + code_verifier
    AS-->>C: Access token, ID token when OIDC
    C->>API: Bearer access token
    API->>API: Issuer, audience, type, time, scope, and resource policy
    API-->>C: PERMIT or DENY
```

Metadata **is not a guarantee a token will be accepted**. The resource server still runs its own validation.

## 9. Resource server using JWKS from metadata to verify JWTs

The RS trusts issuer `https://id.example.test`. An AS may publish:

```json
{
  "issuer": "https://id.example.test",
  "jwks_uri": "https://id.example.test/oauth2/jwks"
}
```

Abbreviated public JWKS example:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "EXAMPLE_MODULUS_NOT_A_REAL_KEY",
      "e": "AQAB"
    }
  ]
}
```

`n`/`e` are the public parts of an RSA key; the data above **is not a usable key**. JWKS must never contain private signing key material.

A profile-compliant JWT access token might carry:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

**This payload is illustrative only**, not a signed JWT. RS validation must verify:

- **Trust anchor:** issuer is in the allowlist; keys are fetched only from sources bound to that issuer.
- **JOSE:** cryptographic signature, allowlisted algorithm, key type/use, `kid` within trusted key set.
- **Claims:** `iss`, `exp`, `nbf` if present, token type/profile per RFC 9068 when applicable.
- **Audience:** `aud` targets this receiving resource server, not another API.
- **Scope:** scopes actually granted to the access token, never taken from `scopes_supported`.
- **Object authorization:** owner/tenant/role/business permissions after validation.

```mermaid
flowchart TD
    T[Receive access token] --> I{Issuer in allowlist?}
    I -- No --> D[401 / Reject token]
    I -- Yes --> J[JWKS from trusted issuer metadata]
    J --> S{Valid signature, alg, key?}
    S -- No --> D
    S -- Yes --> C{Valid token type, iss, time?}
    C -- No --> D
    C -- Yes --> A{Audience matches this API?}
    A -- No --> D
    A -- Yes --> P{Scope sufficient for endpoint?}
    P -- No --> F[403 / Deny action]
    P -- Yes --> R{Owner, tenant, policy permit?}
    R -- No --> F
    R -- Yes --> OK[Allow]
```

**Never trust arbitrary `kid` or `jku` values in a JWT.** `kid` only selects a key already present in a trusted JWKS; `jku`/`x5u` in headers must never trigger fetching new key sources specified by callers. A `kid` can collide across issuers; namespace key caches by issuer, algorithm, and profile.

## 10. Opaque tokens: metadata points to introspection, not self-validation

With **opaque access tokens**, the RS cannot extract claims from the token string itself. If the AS publishes `introspection_endpoint`, an authorized RS can query it per RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic RS_CREDENTIAL_PLACEHOLDER

token=OPAQUE_ACCESS_TOKEN_PLACEHOLDER&token_type_hint=access_token
```

Illustrative result:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

**HTTP 200 does not prove the token is active.** The AS may also return `{"active": false}`. The RS must trust the configured introspection endpoint, authenticate as caller, use TLS, verify `active` and required metadata (audience, scope, token type, expiry where applicable), and enforce object-level authorization.

Fields beyond `active` in introspection are optional per RFC; when mandatory evidence is missing, the RS **must not infer permissions**. Advertising an introspection URL in metadata does not make that URL open to unauthorized callers.

## 11. AS metadata differs from Protected Resource Metadata

Alongside RFC 8414, **RFC 9728** defines **OAuth 2.0 Protected Resource Metadata** published by the **resource server**. The two metadata documents are not identical.

| Difference | AS Metadata — RFC 8414 | Protected Resource Metadata — RFC 9728 |
|---|---|---|
| Publisher | Authorization server. | Protected resource / resource server. |
| Primary identifier | `issuer`. | `resource` identifier. |
| Purpose | AS endpoints and capabilities. | Resource details, usable ASs, and scopes supported by the resource. |
| Example fields | `authorization_endpoint`, `token_endpoint`, `jwks_uri`. | `resource`, `authorization_servers`, `scopes_supported` when supported. |
| Grants trust to tokens itself? | No. | No. |

Illustrative resource metadata:

```json
{
  "resource": "https://api.example.test/orders",
  "authorization_servers": ["https://id.example.test"],
  "scopes_supported": ["orders.read", "orders.write"]
}
```

This is **illustrative metadata** for the orders API, not an AS issuer document. Clients may trust only ASs matching application policy/contracts; never send codes, refresh tokens, or client secrets to an AS merely because an arbitrary resource URL suggested it.

Resource Indicators (RFC 8707) allow clients to indicate the intended token recipient when supported by the AS. However, the RS must still verify **`aud` on the actually issued access token**.

## 12. Roles, scopes, and audiences must never be inferred from metadata

An OP may publish:

```json
{
  "claims_supported": ["sub", "email", "roles"],
  "scopes_supported": ["openid", "orders.read", "orders.approve"]
}
```

You cannot conclude from this JSON that a user holds `ORDER_MANAGER` or that the current token holds `orders.approve`. These are **capabilities**, not an authorization decision.

| Attribute | Proper authoritative source | Mistake to avoid |
|---|---|---|
| Token issuer | Verified token and configured trust anchor. | Trusting any issuer exposing an HTTPS metadata endpoint. |
| Access token audience | `aud` claim or trusted introspection metadata. | Using `client_id` or endpoint URL in place of `aud`. |
| Granted scope | Profile `scope`/`scp` claim or introspection. | Using the issuer's `scopes_supported` list. |
| Role/permission | Verified claims and trusted role-source policies. | Treating `claims_supported` as the user's roles. |
| Resource permissions | RS policy, owner, tenant, record state. | Allowing all data just because a token is valid. |
| ID token audience | Client ID per OIDC validation. | Sending ID tokens to APIs instead of access tokens. |

**OAuth scopes differ from application roles.** An `ORDER_MANAGER` role can map to a Spring Security authority if issuer and claim schema are trusted, yet never arises automatically from metadata. Even an access token with a read scope requires per-record authorization.

## 13. Protecting discovery against SSRF and mix-up

Metadata is **network-fetched data**; treat it as untrusted input crossing a trust boundary.

| Mistake | Risk | Prevention |
|---|---|---|
| Backend fetches discovery from an arbitrary request-supplied `issuer`. | SSRF, internal IP probing, accepting spoofed AS. | Issuer allowlist; never let users pick trust anchors. |
| Failing to match metadata `issuer` against known issuer. | AS/tenant confusion and authorization-server mix-up. | Exact issuer validation per profile. |
| Sending client secrets/codes to an untrusted `token_endpoint`. | Secret/code exposure. | Endpoints bound to issuer contract and redirect/host policy. |
| JWT header `jku` drives JWKS fetching. | Key substitution, SSRF. | Use key sources strictly from configured issuer. |
| Discovery/JWKS redirects to HTTP or private networks. | Downgrade, SSRF, and metadata poisoning. | HTTPS, restrict redirects/hosts/IPs, enforce timeouts. |
| No size bounds on JSON/JWKS. | DoS via huge or deeply nested JSON. | Content-size/depth/time limits and safe parsers. |
| Mixing key sets across multiple issuers. | `kid` collisions cause selecting the wrong key. | Namespace caches by issuer/alg/profile. |
| Allowing unverified tokens when JWKS fetch fails. | Validation bypass. | Fail closed or use valid unexpired verified cache. |

**HTTPS protects transit; it does not grant trust to an issuer.** An attacker can operate a valid HTTPS domain too. Trust comes from **explicit allowlist configuration and issuer checks**, not a successful TLS handshake alone.

For clients supporting multiple ASs, bind authorization responses to the issuer selected at flow start and enforce `state`, PKCE, redirect URI, and mix-up defenses (e.g., RFC 9207 issuer identification where appropriate). Discovery does not prevent AS mix-ups by itself.

## 14. Metadata/JWKS caching and key rotation

An AS can rotate signing keys while `jwks_uri` stays constant:

```text
T0: AS publishes public key K1, signs tokens with kid=K1.
T1: AS adds public key K2 to JWKS.
T2: AS begins issuing new tokens with kid=K2.
T3: RS sees unknown K2 in cache; refreshes JWKS from trusted source.
T4: K1 stays published long enough for old tokens per policy.
T5: Once K1 tokens expire, AS may remove K1.
```

Safe operational practices:

1. Cache metadata and JWKS per cache headers or defined policy, avoiding per-request fetches.
2. On an unknown `kid`, **rate-limit JWKS refreshes** to defend against DoS via fake tokens carrying random `kid` values.
3. Never skip signature verification during transient JWKS timeouts; use valid unexpired verified caches if permitted by policy.
4. Treat changes to `issuer`, `token_endpoint`, or `jwks_uri` as **security configuration changes** requiring governance and testing.
5. Remove compromised keys per incident-response plans; removing a key can reject many older tokens.
6. Monitor cache age, refresh errors, and metadata mismatches without logging secrets.

**JWKS caching is not introspection caching.** A JWT signature can stay valid after a refresh token/grant is revoked; if the RS must know whether an access token was revoked, it needs a denylist, introspection, or another state check. Caching `active=true` introspection results extends revocation detection lag.

## 15. Spring Security Resource Server example: issuer discovery

A Spring Boot resource server can configure an issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: "https://id.example.test"
```

The framework can discover provider configuration/JWKS from the trusted issuer. **`issuer-uri` alone does not mean all API-specific audience and access-token profile checks are configured.**

Spring Security 6.x example with an audience validator:

```java
@Configuration
@EnableMethodSecurity
public class OrdersResourceServerConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.test";
        String audience = "orders-api";

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audValidator = jwt -> {
            boolean correct = jwt.getAudience() != null
                    && jwt.getAudience().contains(audience);

            return correct
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error(
                            "invalid_token", "Invalid audience", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audValidator));

        return decoder;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(requests -> requests
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll()
        );

        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

This example omits imports and surrounding components. **Production apps must also validate JWT access-token profile/type, allowed algorithms, time bounds, JWKS caching, tenant/owner permissions, and appropriate HTTP security settings.** Never pass an issuer extracted from an unverified token or user query into `withIssuerLocation`.

Spring Security typically maps `scope`/`scp` to `GrantedAuthority` entries prefixed with `SCOPE_`; that is a framework convention. Metadata `scopes_supported` **never automatically grants** `SCOPE_orders.read` to any principal.

## 16. Spring OAuth2 client example: provider discovery

A backend web application can declare a provider issuer in Spring Boot:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-login:
            provider: orders-idp
            client-id: "OIDC_CLIENT_ID_FROM_ENV"
            client-secret: "OIDC_CLIENT_SECRET_FROM_ENV"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile
        provider:
          orders-idp:
            issuer-uri: "https://id.example.test"
```

`OIDC_CLIENT_ID_FROM_ENV` and `OIDC_CLIENT_SECRET_FROM_ENV` **are placeholders**, not advice to hardcode secrets into committed configs. In production, use environment variables/secret managers with strict access controls.

This illustrates a **confidential web client**, not a recipe to copy into SPAs/mobile apps. SPAs/mobile apps are usually public clients: use Authorization Code + PKCE, never embed secrets in JavaScript or APK/IPA packages, and never let issuer discovery excuse skipping callback/state checks.

A client framework can use metadata to locate authorization/token/JWKS endpoints, yet must still validate ID tokens per profile and build secure authenticated session and refresh token lifecycles.

## 17. When metadata is missing or infrastructure is unavailable

Not every OAuth server publishes all optional fields. In legacy setups, apps may have to configure endpoints manually per contract without guessing or relaxing trust policies.

| Situation | Handling |
|---|---|
| Unable to fetch metadata at startup. | Fail initialization/configuration or use a designed verified fallback cache—**never** accept tokens blindly. |
| Metadata returns `issuer` differing from config. | Reject metadata and alert on mismatch. |
| Missing `jwks_uri` when RS needs JWT validation. | Use another key source only under an explicit trust contract; never trust arbitrary JWTs. |
| Missing `introspection_endpoint` when RS receives opaque tokens. | Must have another trusted state source; otherwise safe validation is impossible. |
| Token endpoint changes host. | Treat as sensitive config change; verify before sending codes/secrets/refresh tokens. |
| JWKS timeout or new `kid`. | Refresh/rate-limit/cache per policy; never drop signature validation. |
| Valid source token with wrong audience. | HTTP `401` at receiving API. |
| Valid source/audience token lacking scope. | HTTP `403` per Bearer policy where appropriate. |
| Sufficient scope but resource belongs to another tenant. | Deny per policy, potentially `403` or `404`. |

**Never equate discovery failures with per-user authorization errors.** Discovery often runs at startup; bad metadata is a configuration/trust-anchor failure, not evidence of user misconduct.

## 18. Metadata endpoint test matrix

Assume client/RS trusts issuer `https://id.example.test` and API `orders-api` requires scope `orders.read`.

| ID | Scenario | Expected outcome |
|---|---|---|
| M01 | RFC 8414 metadata returns valid JSON, `issuer` matches config. | Allow consuming supported fields. |
| M02 | OIDC Discovery has required OP fields per profile. | RP discovers and proceeds with OIDC token checks. |
| M03 | Malformed metadata JSON, bad Content-Type per policy, or oversized. | Reject/log error without crashing or bypassing. |
| M04 | Metadata `issuer` missing or mismatches trusted issuer. | Reject. |
| M05 | Issuer has path, well-known URL violates RFC construction. | Test catches URL bug. |
| M06 | User passes unknown issuer in query request. | Does not fetch non-allowlisted issuer. |
| M07 | Metadata/JWKS redirects to HTTP or untrusted host. | Block or handle per strict trust policy. |
| M08 | JWT has `jku` pointing to attacker JWKS. | Never fetches from token header. |
| M09 | Two issuers share the same `kid`. | No key mix-up; namespaced by issuer. |
| M10 | JWKS rotation adds new `kid`. | Refreshes from trusted source with rate limit. |
| M11 | Metadata lists `orders.approve` in `scopes_supported` yet token omits it. | Approve endpoint still returns `403`. |
| M12 | Metadata advertises `refresh_token` yet client lacks grant. | Does not issue refresh token automatically. |
| M13 | OIDC ID token `aud=orders-web` sent to `orders-api`. | RS rejects wrong type/audience. |
| M14 | Validly signed access JWT with `aud=payments-api`. | Orders API rejects. |
| M15 | Access token valid aud/scope, user in another tenant. | Rejects object access. |
| M16 | Introspection endpoint exists yet RS has no credentials. | No unauthorized lookup; never trusts token blindly. |
| M17 | Introspection HTTP 200, `active=false`. | RS rejects. |
| M18 | Revocation HTTP 200 while RS validates JWTs only locally. | Does not claim access JWTs revoked instantaneously. |
| M19 | Token endpoint returns `invalid_grant` despite valid discovery. | Client handles grant failure; never treats metadata as success. |
| M20 | Discovery/JWKS timeout, older cache still valid. | Follows cache/fail-closed policy without dropping validation. |
| M21 | Multi-AS authorization response comes from different issuer than request. | Blocks mix-up. |
| M22 | Protected resource metadata suggests AS outside trust policy. | Client does not implicitly trust AS. |
| M23 | Spring configures only issuer without audience validator. | Integration test catches missing check. |
| M24 | `claims_supported` includes `roles` yet user has no role. | Assigns no implicit permissions. |
| M25 | Stolen JWT token with valid signature/aud/scope. | Bearer RS may accept; notes limits and compensating layers. |
| M26 | Discovery/tracing logs raw access token or client secret. | Redaction/security test fails. |
| M27 | AS changes `token_endpoint` to another domain. | Trust configuration change gated and verified. |
| M28 | API adds route with no authorization rule configured. | Default deny; metadata opens no routes. |

**Unit tests** can check JSON parsing, issuer/URL matching, and validator logic. **Integration tests** need a test AS/JWKS with test-environment keys and genuinely signed JWTs to verify signatures, issuer, audience, type, and rotation; opaque tokens use protected mock introspection. Using Spring Security test `jwt()` or mock principals **does not prove the decoder verified JWT signatures**.

## 19. Practice scenarios

### A. Fake HTTPS issuer

A backend receives `/login?issuer=https://attacker.example.test`, fetches OIDC discovery from that URL, and sends authorization codes/client secrets to the indicated AS endpoints.

**Conclusion:** Valid HTTPS and JSON **are not enough**. Backends must pin/allowlist issuers, verify `issuer` inside metadata, and never send credentials to caller-chosen endpoints.

### B. Supported scope mistaken for granted scope

Metadata lists `orders.read` and `orders.approve`, while the access token contains only `orders.read`.

**Conclusion:** The API must reject approval actions requiring `orders.approve`. Metadata grants no scopes to users.

### C. Valid JWT signature yet wrong audience

A JWT signed by the trusted AS private key passes public key verification from `jwks_uri`, yet `aud=payments-api`.

**Conclusion:** `orders-api` must reject the token. Signatures prove origin/integrity, not that the token is intended for this API.

### D. OP returns an ID token containing roles

An ID token has `aud=orders-web` and `roles=["ORDER_MANAGER"]`. The client sends that token to the API to approve an order.

**Conclusion:** The RS rejects ID tokens as access tokens. Clients validate ID tokens per OIDC; APIs accept only valid access tokens and check independent permissions.

### E. JWKS timeout during key rotation

The AS begins signing with K2 while the RS caches only K1. The JWKS endpoint times out.

**Conclusion:** Never decode and trust token scopes without verifying the signature. The RS may retry/use policy-valid cache, never drop validation.

### F. Revoked refresh token while JWT remains unexpired

The client revokes a refresh token at the AS while the RS uses only JWKS to verify an older access JWT.

**Conclusion:** JWKS/metadata provides no per-JWT revocation status. Stopping tokens before `exp` requires a denylist, introspection, or designed state check.

### Self-assessment

1. Who publishes the metadata endpoint and who uses it across OAuth 2.0 roles?
2. Which well-known paths and fields distinguish RFC 8414 from OIDC Discovery?
3. How does an issuer with a path affect well-known URL construction?
4. Why is `scopes_supported` not the access token's scope?
5. How does `jwks_uri` differ from `kid` in a JWT header?
6. Why must JWKS never be fetched from an arbitrary `jku` in a token?
7. How do AS metadata and protected resource metadata differ?
8. Why must APIs check `aud` even when the signature is valid?
9. Where are OIDC ID tokens used, and how do they differ from access tokens?
10. Why does caching JWKS not equal caching revocation status?
11. What must multi-AS clients do to prevent authorization server mix-up?
12. How can you test discovery security against fake issuers or metadata timeouts?

## 20. Key takeaways

- **Metadata endpoints discover AS/OP configuration**; they do not issue tokens, grant roles, or permit skipping authorization.
- **RFC 8414** provides OAuth AS metadata; **OIDC Discovery** provides OP configuration. When an issuer has a path, construct well-known URIs strictly per standard.
- **Trust the issuer first, fetch metadata second.** Match `issuer` against config, constrain URLs/redirects/TLS, and prevent SSRF and mix-up.
- **JWKS holds public keys**, never private signing keys; metadata/JWKS never replace checking signatures, algorithms, lifetimes, token types, `iss`, and `aud`.
- **`scopes_supported` and `claims_supported` express capabilities only**, not actual token or user permissions.
- **Resource servers must verify access tokens**: JWTs via JOSE/JWKS per profile, opaque tokens via introspection/trusted state sources, followed by scope and object-level checks.
- **Protected Resource Metadata** describes the resource server, not the AS.
- **Key rotation, metadata caches, network failures, and revocation** demand explicit operational policies; never allow access when verification fails.
- **Metadata does not stop bearer token theft or replay.** Narrow audience/scope, short lifetimes, token protection, and sender constraints where appropriate remain essential.

### Standard references

- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer, endpoints, well-known URIs, and metadata fields.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OP configuration and discovery.
- [RFC 9728 — OAuth 2.0 Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728): metadata for protected resources.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, and tokens.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): preventing issuer mix-up.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), [RFC 7519 — JWT](https://www.rfc-editor.org/rfc/rfc7519), and [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): keys and JWT validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token issuer, audience, type, and claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token state and revocation.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707): resource identifiers and audience.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): securing authorization flows/tokens and curbing replay.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) and [OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): issuer discovery and JWT/OAuth client integration.
