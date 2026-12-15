# Separating the Authorization Server From the Resource Server

> **Chapter:** Authorization server
> **Module:** `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`
> **Context:** Token security in OAuth 2.0/OIDC: trust models, JWT and opaque tokens, access/refresh tokens, validating claims, issuer, audience, scope, storage, revocation, and preventing theft or replay.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authorization server (AS)**, **resource server (RS)**, **OAuth client**, and **resource owner/end user** by security responsibility.
2. Explain the token issuance and usage flow when the AS and RS are separate components, including Authorization Code + PKCE, API access, and refresh tokens.
3. Explain why **token issuance, token validation, and resource authorization** are three distinct steps.
4. Design trust boundaries based on `iss`, `aud`, signatures or introspection, lifetimes, `scope`, and business permissions.
5. Choose JWT access tokens or opaque access tokens based on operational, revocation, performance, and risk requirements.
6. Build a simple RS configuration with Spring Security and identify flaws to test before deployment.

## 2. Problem Statement: Should an API Handle Logins and Issue Tokens Itself?

Suppose a sales system has three components:

- **Web application** used by staff.
- **Identity service** dedicated to handling login, multi-factor authentication, consent, and token issuance.
- **Orders API** managing order data.

When a user clicks "View orders," the application needs proof of authorization to call the API. However, **Orders API does not need to know passwords, execute login flows, or mint tokens itself**. Those functions belong to the AS role. Orders API only needs to receive an appropriate access token, validate it, and decide which orders the requester may view.

```mermaid
flowchart LR
    U[User] --> C[OAuth client: Web / BFF / SPA]
    C -->|Log in, request permission, exchange code for token| AS[Authorization Server]
    AS -->|Access token| C
    C -->|Bearer access token| RS[Resource Server: Orders API]
    RS -->|Verify JWT via JWKS or introspect opaque token| AS
    RS -->|Check scope and order permissions| DB[(Orders DB)]
```

The arrow from the RS to the AS represents a **trust relationship or token check depending on implementation**, not necessarily a network call on every request: with JWTs, the RS typically verifies signatures and claims **locally** using public keys fetched/cached from the AS; with opaque tokens, the RS may need to call the introspection endpoint.

**Core idea:** The AS decides *which tokens to issue* according to authorization mechanisms and policies; the RS decides *whether a token is accepted for a specific API request*. The AS and RS may be operated by the same team, yet their responsibilities remain distinct.

## 3. Roles Under OAuth 2.0/OIDC

| Role | Primary Responsibility | What It Should Not Do by Default |
| --- | --- | --- |
| **Resource owner** | Entity authorized to grant access to resources (usually a user) | Issue access tokens itself |
| **OAuth client** | Requests permission, executes appropriate flows, obtains and uses access tokens | Assert that its own tokens are trustworthy |
| **Authorization server (AS)** | Authenticates subjects when required by the flow; manages clients and authorization grants; issues access tokens, and optionally refresh tokens and ID tokens per OIDC | Decide per-record business permissions on behalf of the RS |
| **Resource server (RS)** | Protects APIs; validates access tokens; checks scope, audience, tenant, and resource permissions | Collect user passwords or issue refresh tokens in place of the AS |

**An authorization server is not strictly synonymous with a user store.** It can delegate login to another identity provider, read from an external user directory, or perform federation. OIDC extends OAuth 2.0 to support user authentication and **ID tokens**, while APIs continue to rely on appropriate access tokens to protect resources.

### Three Questions That Must Never Be Conflated

1. **Who is the user?** The AS/IdP authenticates the user per policy and can place identifying info into appropriate tokens/claims.
2. **What permissions was the application granted?** The AS evaluates client, flow, requested/granted scopes, and consent, then issues an access token per policy.
3. **Is this request allowed to access this order?** The RS validates the token, then checks scope, tenant, role, ownership, and actual data.

An access token with a valid signature does not automatically prove the user may view *every* order in the system.

## 4. Standard Flow When AS and RS Roles Are Separated

### 4.1. Authorization Code + PKCE to Obtain an Access Token

Consider an SPA public client using the Authorization Code Flow with PKCE. If the app uses a BFF, the backend holds the session and performs the token exchange under the corresponding confidential client model.

```mermaid
sequenceDiagram
    autonumber
    actor U as User / Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Open order view feature
    C->>C: Generate code_verifier, code_challenge, and state
    C->>AS: Authorization request (client_id, scope, redirect_uri, PKCE)
    AS->>U: Login / MFA / consent when needed
    U-->>AS: Complete interaction
    AS-->>C: Redirect back with authorization code + state
    C->>C: Verify state and retrieve code_verifier
    C->>AS: POST /token (code + code_verifier)
    AS->>AS: Validate code, client, redirect_uri, PKCE, and policy
    AS-->>C: Access token (and other tokens when granted)
    C->>RS: GET /orders with Bearer access token
    RS->>RS: Verify issuer, audience, signature/status, and permissions
    RS-->>C: Permitted order data
```

In this model:

- **`/authorize` and `/token` belong to the AS.** They are not endpoints of Orders API.
- **`GET /orders` belongs to the RS.** The RS does not process authorization codes or PKCE; it receives issued access tokens.
- **PKCE protects the authorization code exchange**; it does not replace token validation at the RS.
- Login/MFA is an AS/IdP policy. The RS may require specific authentication characteristics when business logic demands them, without re-implementing login flows in every API.
- Browsers are public clients and cannot protect `client_secret`. Confidential clients can authenticate to the AS using a secret or stronger method from a trusted backend.

### 4.2. What Does an API Call Request Look Like?

The client receives an **access token** issued by the AS. Example call to Orders API:

```http
GET /api/orders/ord-001 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

The API must only return the order when the token passes validation **and** the user is permitted to access `ord-001`. Returning response data from the RS does not mint a new access token.

An illustrative JWT access token has the following payload (sample claims, **not a signed token**):

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": ["api://orders"],
  "scope": "orders.read",
  "iat": 1760000000,
  "exp": 1760000900,
  "jti": "token-abc123"
}
```

The RS verifies `iss`, `aud`, expiration, signature, and scope. If `sub=user-123` only has permissions in tenant A, the RS must verify order `ord-001` belongs to tenant A and that the user is authorized to read it. Never treat `sub` alone as permission to access all resources.

### 4.3. Refresh Tokens Go to the AS, Never to the API

When an access token expires, the client can use a refresh token (if issued by the AS) at the **AS token endpoint**:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&client_id=orders-web
```

This is a public client example: whether confidential client authentication is required depends on client type and AS policy. Refresh tokens are highly sensitive credentials; in systems with a backend/BFF, prefer keeping them server-side. For browser-based clients granted refresh tokens, the AS must apply appropriate protections such as **rotation or sender-constraining** and bound lifetimes per security policy.

**The RS must not accept refresh tokens as Bearer access tokens.** Nor does the RS use refresh tokens to "self-renew" in-flight requests; that is the responsibility of the OAuth client and AS.

## 5. When Should AS and RS Be Separated?

This is first and foremost a **logical separation of responsibilities**. Both roles can run in separate processes or within one small system, provided permissions, keys, endpoints, and policies remain cleanly isolated. As architectures scale, separating processes/services typically brings operational benefits.

| Criterion | AS Responsibility | RS Responsibility |
| --- | --- | --- |
| Users / login sessions | Authentication, MFA, federated login, consent when appropriate | Consumes identity after token validation |
| OAuth clients | Registers `client_id`, redirect URIs, grants, and client auth methods | May check client/claims if API policy requires |
| Token issuance | Issues tokens, sets token type, scope, audience, lifetime | Does not issue OAuth tokens |
| Signatures/JWKS | Protects **private signing keys**, publishes public keys in JWKS | Uses only trusted public keys to verify JWTs |
| Opaque tokens | Manages token state; provides introspection when supported | Calls trusted introspection and checks results |
| Data permissions | High-level grant policies, granted scopes | Fine-grained authorization by endpoint, tenant, record |
| Revocation | Revokes tokens/refresh tokens, invalidates sessions per AS mechanism | Stops accepting tokens via status checks, TTLs, or denylists |
| Scalability | Login/token-exchange/refresh load | API request and data-query load |

### Example: Multiple RS Instances Sharing One AS

A company operates `orders-api`, `inventory-api`, and `billing-api`. All three trust one AS, yet **each API must validate its own audience**:

```mermaid
flowchart TB
    AS[Authorization Server / Identity Platform]
    AS -->|Token aud=api://orders| Orders[Orders Resource Server]
    AS -->|Token aud=api://inventory| Inventory[Inventory Resource Server]
    AS -->|Token aud=api://billing| Billing[Billing Resource Server]
    Orders --> O[(Orders DB)]
    Inventory --> I[(Inventory DB)]
    Billing --> B[(Billing DB)]
```

If a billing token is stolen and sent to the orders API, the orders API must reject it because `aud` is not intended for orders, even though both tokens share the same `iss` and a valid AS signature. Without audience binding, this leads to **token substitution/cross-resource replay**.

### Where Does Separation Reduce Risk?

- Token signing keys should be managed at the AS via a secret manager/KMS/HSM or equivalent. The RS needs only public keys or introspection credentials, depending on token format.
- The orders database does not need to share access boundaries with password stores or OAuth credentials.
- The AS can be operated by a dedicated identity team, while each RS team owns its business authorization rules.
- The AS requires hardened protection for login, token issuance, key rotation, and anti-abuse; the RS requires API protection, rate limits, object authorization, and query monitoring.
- Splitting services does not guarantee security automatically: misconfigured `aud`, JWKS, CORS, redirect URIs, or authorization still create vulnerabilities.

## 6. Establishing Trust Between the Two Sides

An RS does not "trust a token" merely because a request carries an `Authorization` header. It must trust **the issuer and specific conditions**.

### 6.1. Mandatory Verification Layers

```mermaid
flowchart TD
    A[Client sends Bearer access token] --> B{Token present, well-formed?}
    B -->|No| X[401 Unauthorized]
    B -->|Yes| C{Issuer in trusted set?}
    C -->|No| X
    C -->|Yes| D{JWT signature valid or introspection active?}
    D -->|No| X
    D -->|Yes| E{Token unexpired and aud matches API?}
    E -->|No| X
    E -->|Yes| F{Valid access token type and policy?}
    F -->|No| X
    F -->|Yes| G{Sufficient scope/permissions on endpoint and data?}
    G -->|No| Y[403 Forbidden]
    G -->|Yes| Z[Allow request]
```

**Issuer check (`iss`)**: exact registered issuer value; never infer using `contains` or domain suffix checks. If supporting multiple issuers, use an allowlist and verify each issuer with its corresponding keys/policy.

**Audience check (`aud`)**: the token must be issued for the current RS. If audience is absent or lacks the expected API identifier, reject per token contract. Sharing an audience across APIs must be an explicit design choice.

**JWT signature check**: use only public keys and allowed algorithms configured by the trusted issuer; never fetch keys from `jku`/`x5u` asserted in the token unless bound by policy. `kid` locates a key within the trusted JWKS set; it does not prove the issuer.

**Time check**: `exp` must be valid, `nbf` must not lie in the future beyond allowed clock skew; check `iat` and maximum token age if required by contract. Never let uncontrolled client clocks extend validity.

**Token type check**: ID tokens are issued for OIDC clients to verify login; refresh tokens are for requesting new tokens; neither may be accepted in place of an access token at the RS. In JWT systems, verify `typ`, required claims, and the JWT access token profile (if used by the AS) to reduce token-type confusion.

**Authorization**: scopes/roles are merely inputs. The RS decides whether the user has rights on the actual record and tenant. For example, `orders.read` does not grant access to every customer's orders.

### 6.2. Distinguishing Verified Information From Client-Supplied Data

AS addresses, JWKS URIs, introspection endpoints, and RS authentication credentials must be managed via **trusted server configuration**.

Avoid the following pattern:

```java
// WRONG PSEUDOCODE: self-declared issuer URL does not prove token origin.
String issuer = parseJwtWithoutVerification(bearerToken).getIssuer();
String jwks = issuer + "/.well-known/jwks.json";
JwtDecoder decoder = buildDecoderFromArbitraryUrl(jwks);
return decoder.decode(bearerToken);
```

Even if the decoder verifies the signature, it may verify the token against keys hosted by an attacker, causing **issuer confusion**; fetching metadata/JWKS from arbitrary URLs can also cause **SSRF**. In multi-issuer setups, an unverified `iss` value may only be used to **look up an issuer already in an allowlist**, followed by full signature and exact `iss` verification.

## 7. JWT or Opaque Access Tokens?

The AS is responsible for issuing the appropriate format; the RS must know how to validate it. Not every OAuth token is a JWT.

| Aspect | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| Form | Self-contained token with Base64-decodable header/payload claims | String requiring no public structure |
| AS side | Signs token, publishes JWKS or provides appropriate public keys | Stores/looks up state and provides introspection when supported |
| RS side | Checks signature, `iss`, `aud`, timestamps, permissions | Calls trusted introspection endpoint or queries state server-side |
| Per-request network dependency | Usually no AS call per request; can cache JWKS | Typically requires AS/introspection; may cache within policy bounds |
| Early revocation | Offline JWT may remain valid until `exp` without denylist/introspection | Introspection can reflect revoked tokens almost immediately, subject to cache |
| Risks to control | Wrong key/issuer, `aud`, algorithm, overly long TTL | Introspection endpoint, RS credentials, timeouts, and AS availability |

### 7.1. JWT: Trust the Signature, Yet Enforce Policy

JWT access tokens can be verified offline by the RS using the AS's JWKS, reducing latency and AS load. However, if the AS revokes a session, already-issued JWTs may still be accepted by the RS **until expiration** if the RS checks only signatures and timestamps.

To reduce the exposure window, consider short-lived access tokens, narrow permissions, sender-constraining (e.g., mTLS or DPoP when supported), revocation/denylists, or additional status checks for high-risk actions. This is a security and operational trade-off that must be agreed upon between AS and RS.

### 7.2. Opaque Tokens: Introspection Is Server-to-Server

For opaque tokens, the RS can call a standard token introspection endpoint (e.g., `POST /oauth2/introspect`) using credentials issued specifically to the RS by the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic <server-side-introspection-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

Illustrative introspection response:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "aud": ["api://orders"],
  "scope": "orders.read",
  "exp": 1760000900
}
```

`active=true` does not replace RS checks on `aud`, scope, and business permissions. If the AS does not return sufficient fields to validate, establish an explicit introspection/token contract. **Never spray an opaque token across multiple unrelated AS endpoints** to see which returns `active=true`; doing so leaks a bearer token to services that should not see it.

The RS keeps introspection credentials strictly on the **server**, never in JavaScript or mobile apps.

## 8. Implementation Example With Spring Security

### 8.1. AS Side: Contract to Provide

This is a **configuration description**, not a directly runnable Spring Authorization Server file. A typical AS requires:

```yaml
# PSEUDOCONFIG: Authorization Server configuration contract
issuer: https://identity.example.test
clients:
  - client_id: orders-web
    type: public
    grant_types: [authorization_code]
    require_pkce_s256: true
    redirect_uris: [https://app.example.test/callback]
    allowed_scopes: [orders.read]
  - client_id: orders-bff
    type: confidential
    grant_types: [authorization_code, refresh_token]
    secret_source: server-side-secret-manager
    redirect_uris: [https://bff.example.test/login/oauth2/code/orders]
    allowed_scopes: [orders.read, orders.write]
resource_indicators_or_audiences:
  - api://orders
signing_keys:
  private_key: protected-server-side
  public_jwks: https://identity.example.test/oauth2/jwks
token_policy:
  access_token_lifetime: short-and-risk-based
  refresh_token: rotation-and-revocation-policy
```

Depending on the AS product, how **audience/resource indicators**, token claims, and PKCE are configured can differ significantly. Never assume adding a single YAML key will automatically cause the AS to emit `aud=api://orders`. Inspect **actual tokens** and client registration policies.

The AS manages authorization endpoints, token endpoints, key signing, client registrations, and refresh/revocation/introspection if provided; it may publish discovery metadata. Protect private keys and confidential client credentials.

### 8.2. RS Side: Spring Boot 3 / Spring Security 6

Example Orders API validating only **JWT access tokens** issued by `https://identity.example.test`, requiring `aud=api://orders` and per-API scopes. Code illustrates the servlet stack.

```yaml
# application.yml: resource server configuration
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test
```

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {

    private static final String ISSUER =
        "https://identity.example.test";
    private static final String AUDIENCE = "api://orders";

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated()
        );

        // RS only validates bearer access tokens; do not mint tokens here.
        http.oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    org.springframework.security.oauth2.jwt.JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> base =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience() != null && jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Access token is not intended for Orders API",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(base, audience)
        );
        return decoder;
    }
}
```

**Conditions and limitations of the example:**

- The AS must issue JWT access tokens matching RS expectations. Both `issuer-uri` and the custom decoder point to the trusted issuer.
- `JwtValidators.createDefaultWithIssuer(ISSUER)` and the `audience` validator check **issuer, expiration, and audience** (along with default validation per library version). Signatures are checked by `NimbusJwtDecoder`; only allow algorithms and JWKS meeting system policy.
- Spring Security typically maps scopes in `scope`/`scp` to `SCOPE_orders.read`; if the AS uses `roles` or different claim names, configure a vetted authority converter.
- `hasAuthority` is an endpoint-level check and **does not replace tenant/object-level checks** in services or databases. Query orders scoped by tenant and ownership after the principal is authenticated.
- To prevent **ID tokens from being accepted as access tokens**, the RS must share a token-type/profile distinction contract with the AS (e.g., mandatory token type/header/claims). Checking only `iss`, `aud`, and signature may not suffice if the AS can issue ID tokens with overlapping audiences.
- For APIs relying purely on bearer headers without cookie sessions, CSRF handling differs from cookie-based web apps. Never disable CSRF globally if the application also uses cookie-based authentication.
- When deploying, specify how the RS fetches JWKS (caching, timeouts, key rotation, fail-closed) and never expose AS token/secret configuration endpoints via the API.
- This example does not cover full production security, notably rate limiting, auditing, replay controls, and object authorization.

### 8.3. Record-Level Authorization: The Commonly Missed Step

Business authorization logic should mirror:

```text
principal = authenticatedAccessToken()
require(principal.hasScope("orders.read"))
tenant = resolveTenantFromTrustedMembership(principal.issuer, principal.subject)
order = orderRepository.findByIdAndTenantId(orderId, tenant)
if (order == null || !canView(principal, order)) {
    denyAccess()
}
return order
```

Never use `sub` as a global user key across multiple issuers; typically identify users by **`(iss, sub)`**. Never trust a client-supplied tenant ID without verifying membership.

## 9. Lifecycle and Ownership of Each Token Type

| Artifact | Issued/Renewed By | Used At | Required Policies |
| --- | --- | --- | --- |
| **Authorization code** | AS after authorize step | OAuth client exchanges at `/token` | Single-use, short TTL, redirect URI binding, PKCE |
| **Access token** | AS | RS/API via Bearer or appropriate sender-constrained mechanism | `iss`, `aud`, `exp`, scope, transport/storage security, and revocation |
| **Refresh token** | AS when permitted by policy | OAuth client at AS token endpoint | High protection, rotation/sender-constraining, revocation |
| **ID token (OIDC)** | OpenID Provider / AS | OIDC client verifies login | `iss`, `aud`, `nonce` when required, signature, expiration |
| **BFF session cookie** | Backend/BFF | Browser calling backend | `HttpOnly`, `Secure`, `SameSite`, CSRF, session timeout |

Never equate **session logout** with **revoking all access tokens accepted by RS instances**. Depending on token format and how the RS validates, access tokens may remain usable for some time after logout.

### Impact of Revocation on AS and RS

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Revoke refresh token / end session
    AS-->>C: Updated state on AS side
    Note over RS: Already-issued JWTs may remain valid until exp
    C->>RS: Request with old JWT
    RS->>RS: Signature, iss, aud, exp still valid?
    RS-->>C: May be accepted without revocation state checks
    Note over AS,RS: Opaque + introspection or denylist can block earlier
```

If "immediate revocation" is required, the architecture needs a concrete mechanism: token introspection, distributed denylist, short-lived tokens paired with supplemental checks, or sender-constrained tokens where appropriate. Saying "the AS revoked it" is insufficient if the RS only checks JWTs offline.

## 10. Anti-Patterns When Separation Is Unclear

### 10.1. Orders API Mints JWTs With Its Own Key, and Every API Trusts It

A business API accidentally becomes a second AS without issuer governance, audience controls, client registration, or key rotation. If that key leaks, blast radius spreads across other APIs.

**Proper approach:** designate an official AS, trusted issuer, and JWKS; authorize only designated systems to issue tokens. If an internal service truly needs to mint internal tokens, design it as a governed issuer with explicit audiences, lifetimes, and trust boundaries.

### 10.2. RS Queries the User Database to Check Passwords on Every Request

Turning an RS into a login system increases credential storage surface, coupling, and unnecessary load. The RS should validate **access tokens**, then enforce business permissions. If real-time risk checks are needed, use a dedicated service/policy.

### 10.3. AS Decides All Order-Level Authorization

The AS issues `orders.read` without necessarily knowing which tenant an order belongs to, who it was transferred to, or whether its status permits viewing. Packing volatile business permissions into tokens also causes old tokens to carry stale rights.

**Proper approach:** the AS grants coarse-grained capabilities; the RS enforces current data and ownership rules. The AS may add governed claims, while the RS decides on actual resources.

### 10.4. RS Checks Only That a Token "Has a Valid Signature"

An inventory API token signed by the same AS might be sent to the billing API. Omitting `aud` allows billing to accept it erroneously. Omitting `scope` allows read-only users to write data.

### 10.5. Exposing Private Keys or `client_secret` in the Frontend

The AS holds the private signing key; confidential clients keep secrets on the backend. A browser SPA is a **public client** and should use Authorization Code + PKCE without embedding a client secret in JavaScript. A `.env` file used during frontend builds does not protect a secret once baked into the bundle.

### 10.6. RS Trusts JWKS/Issuer From Self-Declared Headers

Unverified token headers or claims can be forged by attackers. The RS must select pre-configured registered issuers, never load keys from arbitrary URLs. This boundary prevents issuer confusion, key confusion, and SSRF.

### 10.7. Conflating Refresh Tokens With Access Tokens

A refresh token is not authorization to call Orders API. If an RS accepts refresh tokens, attackers can abuse long-lived credentials for direct data access, defeating lifecycle separation.

## 11. Deployment Decision: Physical Separation or Logical Separation Only?

Not every system needs a separate AS cluster on day one. Decide based on scope, load, and ownership.

**Small app with one team:** may use an existing identity/AS product alongside one API; even when co-located in one environment, isolate endpoints, keys, token configs, and business permissions.

**Multiple APIs, multiple teams:** a centralized AS unifies login, client management, refresh, revocation, and key rotation. Each RS maintains its own audience, scopes, and data authorization, allowing independent request scaling.

**Multiple trust domains or partners:** requires contracts for issuers, signing keys, audiences, token formats, tenant mappings, and incident response. Multi-issuer support is a controlled trust-management problem, never trusting whatever issuer a JWT claims.

**Near-real-time revocation requirements:** consider opaque tokens + introspection or short-lived access tokens with supplemental status checks. Design AS availability carefully because introspection adds a network dependency from the RS.

Operationally, define **who owns** the token contract, who approves new scopes, how audiences update as new APIs launch, how keys rotate, and how AS changes roll back.

## 12. Architecture Review Checklist

- [ ] Roles of AS, RS, OAuth client, and IdP (if separate) are clearly documented.
- [ ] Clients use appropriate OAuth/OIDC flows; browser clients use Authorization Code + PKCE; confidential clients keep secrets server-side.
- [ ] AS issues tokens with **issuer, audience, scope, and lifetime** per API contract; private signing keys stay strictly in trusted infrastructure.
- [ ] RS trusts only pre-configured issuers/JWKS or introspection endpoints; never learns key URLs from arbitrary tokens or requests.
- [ ] RS validates access tokens: signature or introspection, `iss`, `aud`, expiry, and token type/profile per contract.
- [ ] RS enforces endpoint permissions **and** tenant/record ownership; never conflates `sub` or `email` across issuers.
- [ ] ID tokens and refresh tokens are rejected by the RS if presented as access tokens.
- [ ] Access tokens never appear in URLs, logs, or analytics; HTTPS and bounded token storage are enforced.
- [ ] Key rotation, refresh token revocation, logout, and offline JWT behavior post-revocation are tested.
- [ ] Monitoring captures `invalid_token`, `invalid_scope`/insufficient permissions, and key-retrieval/introspection errors without logging raw tokens.

## 13. Testing the AS/RS Boundary

| Test | Impact / Expected Outcome | Protection Layer |
| --- | --- | --- |
| Client exchanges authorization code missing `code_verifier` when AS requires PKCE | AS rejects token exchange | AS / PKCE |
| Client uses authorization code with wrong `redirect_uri` | AS rejects | AS / client validation |
| RS receives access token with invalid signature | **401** | RS / signature |
| RS receives token from untrusted issuer | **401** | RS / issuer |
| RS receives valid token with `aud=api://inventory` | **401** | RS / audience |
| RS receives expired token | **401** | RS / lifecycle |
| RS receives ID token used as bearer token | **401** | RS / token type |
| RS receives refresh token used as bearer token | **401** | RS / token type |
| RS receives token with valid `aud` lacking `orders.write` on POST | **403** | RS / scope |
| RS receives token with `orders.read` accessing another tenant's order | **403** or 404 per resource-hiding policy | RS / object authorization |
| AS revokes refresh token, client tries to refresh | AS rejects | AS / revocation |
| Already-issued JWT used after AS revokes session | Result depends on RS strategy; verify actual behavior | AS–RS / revocation contract |
| AS rotates signing key, RS uses JWKS cache | RS accepts valid new keys per policy; never skips signature verification | AS–RS / key rotation |
| Opaque token cannot be introspected due to AS disconnect | RS rejects or returns appropriate service error; **never fail-open** | RS / availability |

**Error code note:** `401 Unauthorized` fits missing or unauthenticated tokens; `403 Forbidden` fits authenticated tokens lacking permissions. The AS uses OAuth token/authorization endpoint errors (`invalid_grant`, `invalid_client`, ...), which should not be conflated with API resource responses.

## 14. Case Study Exercise

A company builds `orders-api` and `billing-api`. Initially, `orders-api` has a `/login` endpoint checking passwords and signing JWTs itself. `billing-api` copies that signing key and accepts any unexpired JWT. Neither API checks audience; both only check the claim `role=USER`.

Complete the following tasks:

1. Assign roles for AS, RS, OAuth client, and user management. Describe the Authorization Code + PKCE flow when staff log in via the web.
2. Propose a token contract: `iss`, `aud=api://orders` or `api://billing`, read/write scopes, TTL, and minimal claims.
3. Redesign validation at each RS: issuer public keys, signature, audience, token type, expiration, scope, and object permissions.
4. Describe how to store refresh tokens, handle logout, and address already-issued JWT access tokens remaining valid after revocation.
5. Plan the migration from the shared signing key to a centrally governed AS, including bounded acceptance of legacy tokens, error telemetry, and conditions to retire the legacy issuer.
6. Write test cases preventing billing access tokens from calling orders and preventing read-only scopes from editing invoices.

**Hint:** The new AS issues tokens with the exact audience and scope; each API operates as an independent RS holding only public keys/JWKS (or introspection credentials if opaque), validating scopes and subject–object relationships. The migration plan must state a bounded transition window for legacy tokens and when legacy trust is revoked, rather than leaving the shared signing key active indefinitely.

## 15. Self-Check Questions

**1. Why should Orders API not require the user's password on every request?**

Because OAuth separates issuing access credentials at the AS from protecting data at the RS. The RS validates access tokens and enforces permissions, reducing distribution of user credentials across services.

**2. The AS granted scope `orders.read`; can the RS skip owner/tenant checks?**

No. Scopes bound the class of operations; the RS must still enforce permissions on each record and tenant.

**3. Can a JWT signed by the right AS with billing's `aud` call orders?**

No. The RS must reject because the token was not issued for it.

**4. After the AS revokes a refresh token, are all already-issued JWT access tokens guaranteed to be rejected immediately by the RS?**

No. Offline-verified JWTs may remain usable until `exp` unless the RS checks revocation status or uses a denylist. This must be agreed upon in the operational contract.

**5. Can the RS pick the JWKS URI from a JWT header?**

No. Only use trusted configured issuers and keys; unverified headers are untrusted input.

**6. Must separating the AS and RS involve two physical servers?**

No. It is a separation of **responsibilities and security boundaries**; they can share infrastructure when justified, but must never mix keys, endpoints, and policies.

---

**Remember:** **The AS issues and manages access rights represented by tokens; the RS accepts only valid access tokens and decides permissions on real resources.** Cleanly separating both roles keeps signing keys, issuers, audiences, scopes, token lifecycles/revocation, and blast radius under control when a component fails or is compromised.
