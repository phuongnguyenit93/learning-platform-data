# JwtDecoder and Opaque Token Introspection

An Invoice Web application receives an access token to call an Invoice API. There are two common ways to implement a Resource Server (RS):

- **JWT access token:** The Authorization Server (AS) issues a signed token that the API can verify locally using **`JwtDecoder`** and the AS's trusted verification keys.
- **Opaque/reference access token:** The client receives a string containing no self-readable claims; the API sends the token to the AS's **OAuth 2.0 introspection endpoint** to determine whether the token is still `active` and obtain required metadata.

For example: an attacker copies an unexpired access token from logs. If the Invoice API only verifies JWTs offline, it may keep accepting that token copy until `exp` even after the user has logged out and the AS has revoked the refresh token. If the Invoice API uses introspection, the AS can return `active=false` once the access token is revoked, yet **caching, latency, and AS connectivity failures** still affect how quickly reuse is stopped. In both approaches, **`active=true` or a valid JWT signature does not mean the request has permission to access every invoice**.

This lesson is **"JwtDecoder and Opaque Token Introspection"** in the **Resource server** chapter of **Security Token Security Fundamentals**. The goal is to master the AS–Client–RS trust model, choose the right token-verification strategy, configure **Spring Security 6 / OAuth2 Resource Server** with `JwtDecoder` or `OpaqueTokenIntrospector`, validate issuer, audience, scope, expiration, token type, and revocation status, and protect tokens against leakage, replay, downgrade, and confused-deputy attacks.

**Core principle:** **The Resource Server must authenticate the token and enforce authorization at the API's own boundary.** Never rely solely on a gateway/Client claiming "already logged in," a token having three dot-separated segments, or introspection returning HTTP 200.

## 1. Trust Boundaries: The OAuth Client Does Not Decide What the API Allows

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant C as Invoice Web / Client
    participant AS as Authorization Server
    participant RS as Invoice Resource Server
    U->>C: Sign in and request to view invoice
    C->>AS: OAuth 2.0 / OIDC authorization flow
    AS-->>C: Access token A1
    C->>RS: GET /invoices/42 + Authorization Bearer A1
    alt JWT access token
        RS->>RS: JwtDecoder: JWS signature, issuer, time, audience, profile
    else Opaque access token
        RS->>AS: POST introspection(A1) with RS authentication
        AS-->>RS: JSON active + metadata
    end
    RS->>RS: Check scope, client/subject, tenant, and permissions on invoice 42
    RS-->>C: 200 data or 401/403
~~~

| Role | Primary responsibility | Must not be assumed |
|---|---|---|
| **Authorization Server / OpenID Provider** | Authenticates/authorizes per flow, issues access/refresh tokens, publishes trusted metadata/JWKS, optionally provides introspection/revocation | The AS does not replace the RS in checking per-object permissions |
| **OAuth Client** | Receives/stores/sends tokens within grant bounds; with OIDC may process ID tokens for login | The client cannot grant itself permissions on Invoice API via self-asserted claims |
| **Resource Server (API)** | Validates access token, issuer/audience/scope/time/token purpose, sender binding/revocation if needed, and **business authorization** | A valid token does not imply all resources are permitted |
| **Bearer token holder** | Presents token using `Authorization: Bearer` | Anyone holding the Bearer string can try to reuse it; does not prove sender is the original client |

### Access Tokens Differ from ID Tokens and Refresh Tokens

- **Access token:** Credential sent by the client to the **RS**; the token must target the right audience/resource, carry appropriate scopes, and satisfy required checks.
- **ID token:** Issued by an OP to a **Relying Party** to prove authentication under OIDC. **Never use an ID token as an access token at an API**, even if it is also a validly signed JWT.
- **Refresh token:** Sent by the client to the **AS token endpoint** to request a new access token per policy. **Never send a refresh token to an API.**

The client might not be able to read access-token claims: both opaque tokens and JWEs (encrypted for the RS) can make an access token unreadable to the client. **The RS must still verify the proper token profile/issuer/audience**, not merely succeed in decoding or decrypting.

## 2. When to Use `JwtDecoder` vs. Introspection?

| Criterion | `JwtDecoder` for signed JWTs | Opaque token introspection |
|---|---|---|
| **Token format** | Typically compact JWS JWT (3 segments) per profile | Opaque/reference string; structure has no meaning to the RS |
| **Source of truth** | JWS signature + AS trusted keys + claims | AS introspection returning a response to an authenticated RS |
| **AS call per request** | Not needed when valid keys are cached | Usually needed, unless introspection caching is configured with clear policy |
| **Filtering tokens revoked before expiry** | **Not automatic** with offline JWT verification | Can receive `active=false` early if AS updates state and cache is not stale |
| **Resilience during AS outage** | Can verify unexpired tokens using cached keys | Depends on valid cached results; usually must fail closed |
| **Cost/latency** | Cryptographic verification at RS; periodic JWKS refresh | Network RTT, AS capacity, caching, and introspection auth |
| **Claims visible to client/proxy** | JWS payload can be decoded; not confidential | Opaque does not expose claims to clients |
| **RS checks required** | Must check scope/audience/tenant/object even when signature is valid | Must check scope/audience/tenant/object even when `active=true` |
| **Policy changes / revocation** | Existing tokens hold immutable claims; add state if needed | AS can reflect current token/grant status at check time |
| **Protection against copied tokens** | Unexpired Bearer tokens can be replayed | Active Bearer tokens can also be replayed |

**Do not choose based solely on whether a token "looks like a JWT."** A bearer string containing dots could still be an opaque token under contract; an RS configured for opaque tokens need not attempt to parse it as a JWT. Selection should be **registered by issuer, client/resource, and API trust profile**, rather than sniffing tokens sent by attackers.

### Initial Decision Questions

1. Does the AS issue **JWT access tokens or reference tokens** for this audience?
2. Does the RS have the trusted issuer/JWKS and support the corresponding profile and signature algorithm?
3. What is the **revocation SLO**? If blocking before `exp` is required, is offline JWT sufficient?
4. Do the latency, QPS, and availability of the introspection endpoint support all API requests?
5. Could the token carry sensitive claims that browsers, clients, or proxies should not read?
6. From which source does the RS need **scope, audience, tenant, sender binding, and account status**?
7. How must the API fail during an AS outage, JWKS rotation, or introspection timeout?

No single option is "best for every system": JWTs suit efficient offline verification; opaque tokens suit centralized state and revocation while introducing an AS dependency.

## 3. JWT: Distinguishing Decode, Verify, Validate, and Authorize

A compact JWS string typically consists of:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

Illustrative payload (**not a signed JWT**):

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": ["invoice-api"],
  "client_id": "invoice-web",
  "scope": "invoice:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300,
  "jti": "at-unique-example-01"
}
~~~

**Base64URL decoding** only makes claims human-readable; **it does not prove the claims are trustworthy**. Separate four operations:

| Operation | What does it do? | Enough to grant access? |
|---|---|---|
| **Decode** | Decodes Base64URL into JSON/bytes | **No**; an attacker can craft arbitrary JSON |
| **Verify** | Checks JWS signature against allowed algorithms and trusted AS verification keys | Not yet: token could still have wrong issuer/audience/expiry/type |
| **Validate** | Checks profile, `iss`, `aud`, `exp`, `nbf`, `iat`, `typ`/token purpose, binding, and policy | Not yet: specific operation permissions are still needed |
| **Authorize** | Checks `scope`/authorities, tenant, user/client, object ownership, and business rules | Allow only when all relevant conditions pass |

### What Does `JwtDecoder` Actually Handle?

In **Spring Security**, `JwtDecoder` is the interface that turns a token string into a `Jwt` object **after running verification/validation per decoder configuration**. `NimbusJwtDecoder` builds on Nimbus JOSE+JWT for parsing, JWS cryptographic verification, and validators. **Never assume an arbitrary `JwtDecoder` automatically checks audience, token type, tenant, or object permissions.**

~~~text
Request Authorization: Bearer A1
   |
   v
BearerTokenAuthenticationFilter
   |
   v
JwtAuthenticationProvider -> JwtDecoder.decode(A1)
   |
   +-- parse JOSE / verify trusted key and allowed alg
   +-- configured Jwt validators (issuer/time/audience/...)
   |
   v
JwtAuthenticationToken + mapped authorities
   |
   v
SecurityFilterChain authorization + application authorization
~~~

If the decoder verifies signatures without checking audience, Invoice API could accept a valid token issued by the same AS **for Payroll API**. That is a **token substitution / cross-resource authorization bug**.

## 4. Trusted Issuer/JWKS, `alg`, and `kid`

When an RS uses JWS, it must know the **trusted issuer** and verification key set through configuration/registration:

~~~text
Trusted issuer: https://auth.example.test
Trusted JWKS:   https://auth.example.test/oauth2/jwks
Allowed JWS algs for this profile: RS256
Expected token audience: invoice-api
Expected resource-server access-token purpose: OAuth access token
~~~

The AS publishes public verification keys via JWKS. A public JWK may include `kid`, `kty`, `use=sig`, `alg=RS256`, and RSA public components. **The AS signing private key must never be published in JWKS.**

### `kid` Is Not Trust Evidence

~~~json
{
  "alg": "RS256",
  "kid": "as-sig-v4",
  "typ": "at+jwt"
}
~~~

This header can be written by **any attacker**, so `kid` is only a **lookup hint within a trusted key set**, never an instruction for the RS to fetch a public key from an arbitrary URL.

**Avoid these flawed patterns:**

~~~text
BAD:
  read JWT header
  load key from header.jku / header.x5u / attacker-chosen URL
  verify signature with that key
  accept claims as if AS signed

GOOD:
  choose preconfigured issuer / JWKS authority
  restrict accepted algorithms and key purpose
  select matching kid from trusted JWKS/keyring
  verify signature and required claims
~~~

Headers such as `jku`/`x5u` or embedded `jwk` can introduce **SSRF/key substitution** if handled outside trust policy. Reject the `none` algorithm, block HS256/RS256 algorithm confusion, and never let the `alg` header expand the allowlist.

### Key Rotation

The AS periodically rotates signing keys. Safe workflow:

1. Publish the new public verification key in the **trusted JWKS**.
2. Wait for RS/JWKS caches to pick up the new key before issuing JWTs with the new `kid`, if needed.
3. AS begins signing with the new key; RS accepts valid key versions per policy.
4. Retain the old verification key for **still-valid already-issued tokens** during the migration window, unless the key was compromised.
5. Retire the old key once no valid tokens remain or per incident response.

If the RS caches JWKS too long and misses the new key, valid tokens can be rejected and cause an outage. **Never resolve this by disabling signature verification** or blindly accepting unknown `kid` values.

### `issuer-uri` and `jwk-set-uri` in Spring

- Using **`issuer-uri`** lets the framework/Boot fetch metadata from the **trusted issuer address**, derive the JWKS URI, and apply issuer validation when auto-configured properly.
- Using **`jwk-set-uri`** points directly to the trusted JWKS endpoint; it can reduce startup discovery dependencies, but you must **ensure the issuer validator is still configured** if only JWKS is set.
- Some Spring Boot versions allow specifying both `issuer-uri` and `jwk-set-uri` to avoid startup discovery calls while still validating the issuer. **Check your exact version's configuration contract** rather than inferring from property names.

**Never take `issuer-uri`/`jwk-set-uri` directly from `iss` inside an unverified token**, unless the system enforces a strict multi-tenant trust registry. An RS trusting issuer A must never start trusting issuer B merely because B appears in a payload.

## 5. Claims That Must Be Validated at the Resource Server

| Claim/attribute | What to check | Consequence if omitted |
|---|---|---|
| **`iss`** | **Exact** match to trusted issuer, matching tenant/trust registry | JWTs from other issuers may be misaccepted |
| **`aud`** | Contains **the ID of this RS/target resource** | Tokens for API A used against API B |
| **`exp`** | Token has not expired per RS clock and small appropriate leeway | Old tokens replayed indefinitely |
| **`nbf`** | Token cannot be used before its valid start time | Premature acceptance |
| **`iat`** | Reasonable issued-at time; max-lifetime if required by profile | Overly long-lived or misdated tokens accepted |
| **`typ`/token profile** | Valid OAuth access token per registration, not an ID token | Token purpose confusion |
| **`scope`/`scp`** | Permissions granted by AS, matched using exact tokens | Misread scopes or over-privileged access |
| `client_id` | Client issued the token, especially for M2M/delegation policies | Cannot enforce client-specific policies |
| `sub` | End-user subject or workload subject per grant/profile | Confusing users with service accounts |
| `cnf` / sender binding | DPoP/mTLS proof/certificate matches token | Sender-constrained token used as plain Bearer |
| `jti` / grant status | Audit, denylist, or revocation if required by architecture | Cannot revoke issued JWTs early |
| **Tenant/object context** | Permissions on actual invoice ID/owner/organization | IDOR/BOLA despite valid JWT |

### `exp` and Leeway

JWT NumericDate values are typically **Unix seconds**. With clock tolerance `δ`:

~~~text
if now >= exp + δ:
  reject

if nbf exists and now + δ < nbf:
  reject
~~~

**Leeway extends acceptance past `exp`**, so it must be bounded relative to access-token lifetime. Never pick a 5-minute clock skew for a 2-minute access token. If the profile requires a max lifetime, check `exp - iat` against policy; never trust the browser clock or token response `expires_in` to skip checking `exp` at the RS.

### Audience Is an Authorization Boundary

~~~text
JWT #A:
  iss=https://auth.example.test
  aud=invoice-api
  scope=invoice:read
  -> Invoice API can proceed to further checks.

JWT #B:
  iss=https://auth.example.test
  aud=payroll-api
  scope=invoice:read
  -> Invoice API MUST REJECT wrong audience.
~~~

`scope=invoice:read` **does not replace `aud`**. One issuer can issue identically named scopes across multiple resources; the RS must bind the token to the intended resource.

### Scope Is Not the Final Authorization Decision

A JWT with `scope=invoice:read` authorizes operations in that business class, yet does not automatically let An read **every** invoice:

~~~text
GET /invoices/INV-42
  token.valid = true
  token.scope includes invoice:read
  invoice.owner = user:Binh
  authenticated subject = user:An

Correct outcome:
  deny (unless explicit delegated entitlement exists).
~~~

The RS must still check subject, tenant, and resource ownership. If a route needs admin privileges or cross-tenant delegation, build a **dedicated authorization model** rather than interpreting `scope` as universal data ownership.

## 6. Spring Boot 3 / Spring Security 6: Configuring a JWT Resource Server

Example application properties/YAML for an API **accepting only JWT access tokens**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
          jwk-set-uri: https://auth.example.test/oauth2/jwks
~~~

These are **illustrative URLs**; in real environments, the JWKS URI must match the issuer's discovery/registration. Combined issuer+JWKS properties depend on Spring Boot version; test startup and issuer validation. **Setting these properties does not automatically enforce audience, object permissions, or sender proof.**

### SecurityFilterChain and Route Policies

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
class InvoiceApiSecurity {
    @Bean
    SecurityFilterChain invoiceJwtChain(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/api/invoices/**")
            // ONLY for APIs receiving Bearer headers; do NOT accept
            // session/refresh cookies as credentials on these routes.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoice:read")
                .requestMatchers(HttpMethod.POST, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoice:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(withDefaults()));
        return http.build();
    }
}
~~~

With **pure JWT Bearer tokens in the `Authorization` header**, endpoints do not rely on ambient browser cookies for authentication, so the CSRF threat model differs from session-cookie apps. If the same application also serves BFF cookie-authenticated routes, **never disable CSRF globally just because Resource Server is configured**. Proper multi-chain configuration requires verifying matcher order and the default catch-all chain.

### Mapping Authorities

By default, Spring Security usually maps scopes (from `scope` or `scp` per converter) to authorities like `SCOPE_invoice:read`. However:

- The AS may use a different claim or custom format; configure **`JwtAuthenticationConverter`/`JwtGrantedAuthoritiesConverter`** when the actual profile differs.
- Never match scopes via substring: `invoice:read-all` is **not equivalent** to `invoice:read`.
- Some issuers place roles/permissions in nested claims; never blindly map every unvetted role into `ROLE_ADMIN`.
- Path-based authorities still do not replace object-level authorization in services or repositories.

**Spring class names and configs are examples for Spring Security 6.x**; check your project's actual dependencies and versions before copying verbatim.

## 7. Customizing `JwtDecoder`: Issuer, Audience, and Clock Skew

This section focuses on a commonly missed step: **the default decoder usually does not know Invoice API's specific audience**.

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class TrustedInvoiceJwtDecoderConfig {
    private static final String ISSUER =
        "https://auth.example.test";
    private static final String JWKS =
        "https://auth.example.test/oauth2/jwks";
    private static final String AUDIENCE = "invoice-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience() == null ||
                !jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Unexpected audience",
                        null));
            }
            return OAuth2TokenValidatorResult.success();
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtIssuerValidator(ISSUER),
                new JwtTimestampValidator(Duration.ofSeconds(10)),
                audienceValidator));
        return decoder;
    }
}
~~~

### Reviewing Each Layer of the Example

1. **Trusted JWKS URI** is fixed in configuration, never read from client-supplied JWT `iss`/`kid`.
2. **`jwsAlgorithm(RS256)`** restricts verification to the profile's chosen algorithm; ignore headers requesting `none` or HS256.
3. **Issuer validator** matches `iss` against the registered issuer.
4. **Timestamp validator** checks lifetimes; the 10-second clock skew here is illustrative, **not a mandatory standard number**.
5. **Audience validator** requires the token to target `invoice-api`; a validly signed JWT for `payroll-api` is rejected.
6. **Token-purpose validation** (such as `typ=at+jwt` under RFC 9068) and max issued lifetime may need **dedicated validators/JOSE header policies**. This snippet does not automatically enforce all RFC 9068 requirements.
7. **OAuth scope mapping** and object authorization occur **after decoding**; do not conflate them with "signature verification."

**Warning:** Calling `setJwtValidator` can **overwrite** the decoder's default validator chain. Declare and test the **full** set of validators your application needs; never add an audience validator alone and accidentally drop issuer or expiry checks. The example explicitly declares issuer and timestamp validators, and production must also enforce profile, purpose, and tenant policies.

## 8. Opaque Token Introspection per RFC 7662

An **opaque token** is a string whose internal meaning the RS **must not assume**. It may be a reference to a grant/token record at the AS or another AS-understood value. The RS typically queries the AS via **OAuth 2.0 Token Introspection (RFC 7662)**.

### Request from RS to AS

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-introspection-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<percent-encoded-opaque-access-token>&token_type_hint=access_token
~~~

- **`token`** is **required**; the RS submits the exact token presented by the client, URL-encoded in the **form body**, never in the query string.
- **`token_type_hint`** is **optional**; a value like `access_token` only helps the AS optimize lookup and is **not proof** of the token's actual type.
- The RS **must be authorized by the AS to call the introspection endpoint** using appropriate client authentication, IAM, or registration. Basic auth is one illustration; mTLS or other AS-supported schemes may be used.
- Use **HTTPS/TLS** and verify the AS endpoint/certificate. The introspection request carries a **raw bearer token**; never log the URL, body, or HTTP `Authorization` credential.
- **Never use the caller's own token as credentials to call introspection** when the AS profile requires dedicated RS authentication.

### Response for an Active Token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "client_id": "invoice-web",
  "token_type": "Bearer",
  "scope": "invoice:read invoice:export",
  "aud": ["invoice-api"],
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300,
  "jti": "token-reference-illustrative-001"
}
~~~

**`active` is the mandatory JSON boolean member per RFC 7662**; other fields depend on the AS and RS permissions:

| Member | Type/meaning | How to check or use? |
|---|---|---|
| **`active`** | Boolean: whether the AS currently considers the token active | **Only literal `true`** proceeds; `false` → reject |
| `scope` | **Space-separated** string of scopes | Split into exact tokens; never match substrings |
| `client_id` | OAuth client issued the token | Enforce client policy if required by API |
| `username` | Display name/username, optional | **Do not use as primary subject authority** when `sub`/issuer model differs |
| `token_type` | Token type, typically `Bearer` | Validate against profile; **do not** treat every token as an eligible access token |
| `exp`/`iat`/`nbf` | NumericDate, usually Unix seconds | Check expiry/not-before/max lifetime when present and per contract |
| `sub` | Subject scoped to the issuer | Distinct from client ID; bind user/tenant |
| `aud` | Audience; may be a **string or array of strings** | Invoice API accepts only audience targeting itself |
| `iss` | Issuer/token authority, if supplied by AS | Match expected issuer when present; trust pinned endpoint beforehand |
| `jti` | Token ID optionally supplied by AS | Audit, revocation/denylist when needed; not a CSRF token |

Fields like `cnf` (proof-of-possession binding), roles, tenant, consent, or custom entitlements are **not guaranteed** in an RFC 7662 response. Rely on them only under an explicit AS/RS **schema and trust contract**.

### Response for an Inactive Token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The two HTTP responses above **do not prescribe caching policies** so as to focus on `active`. In real deployments, **obey `Cache-Control` headers and the AS contract**: if the AS specifies `no-store`, the RS must not cache responses; consider caching only when policies/HTTP directives permit and without exceeding `exp` or revocation SLOs.

The AS should avoid disclosing sensitive claims for inactive tokens. A token may be **nonexistent**, **expired**, **revoked**, **belonging to another authority**, or no longer considered active by AS policy.

**An HTTP 200 from introspection does not mean the token is permitted.** The decision depends on **`active` and metadata/authorization checks**:

~~~text
HTTP 200 + {"active": false}  -> REJECT TOKEN.
HTTP 200 + {"active": true}   -> CHECK issuer/audience/scope/time/permissions.
HTTP 401 from introspection   -> RS authentication/config error; NOT "active".
HTTP 500/timeout              -> validation unavailable; FAIL CLOSED.
Malformed JSON / no active    -> REJECT / operational error, NEVER default true.
~~~

Per the RFC, invalid/inactive tokens yield `active=false`; **the AS has no obligation to reveal why**. Never leak "this token previously existed and belonged to account X" from token lookups to unauthorized callers.

## 9. Introspection Responses Are Bounded Trusted Facts, Not Final Authorization

An RS may trust **only responses from the pinned AS introspection endpoint** after TLS and RS credentials have been verified. **Even when `active=true`**, the RS must still evaluate what the token means for the API:

~~~text
AS says:
  active = true
  scope = invoice:read
  aud = invoice-api
  sub = user:an

Invoice API request:
  GET /api/invoices/INV-42

Business data:
  invoice INV-42 owned by user:binh, tenant=other-org

Result:
  DENY because object-level permission not granted.
~~~

### Separating Authentication, Authorization, and Token State

| Question | Mechanism | Who answers? |
|---|---|---|
| Was the token issued by the right issuer? | JWS signature/issuer or AS introspection trust | RS and AS |
| Is the token still accepted by the AS? | JWT expiry + state if any, or introspection `active` | RS and/or AS |
| Is the token intended for this API? | `aud`/resource policy | **RS** |
| Which scopes does the token carry? | Verified JWT/introspection `scope` | Issued by AS, interpreted by RS |
| Is the caller allowed to view Invoice 42? | ACL/tenant/ownership/business policy | **RS** |
| Can a copied token be reused? | Sender binding, replay protection, revocation | RS/AS per profile |

**Never equate `client_id` with `sub`:** in a client credentials grant, the token represents a service/workload rather than an end user. In a user-delegated grant, `sub` may be the user while `client_id` is the authorized application; the RS must enforce proper actor and delegation semantics.

### Never Assume Every Introspection Response Includes `aud`/`iss`

RFC 7662 leaves many metadata fields optional; an AS may return `active=true` with `scope` while omitting `aud` and `iss`. The RS must establish a **prior security contract**:

- If the API requires **audience isolation**, require the AS to supply/enforce audience in a verifiable way. **Never treat a missing `aud` as a system-wide wildcard.**
- If `iss` is absent, the RS still calls only the **pinned AS endpoint** and may treat the issuer as implied by that trusted endpoint/registration **if permitted by contract**; never infer it from the token string or caller headers.
- If `scope` or a route-required claim is missing, **never grant default permissions**. Deny or apply narrowly bounded mapping per defined policy.
- Never assume `username`, `tenant`, or `role` semantics outside contract when a provider's custom claims lack a stable schema.

### Audience and Scope Formats

~~~json
{
  "active": true,
  "aud": "invoice-api",
  "scope": "invoice:read invoice:export"
}
~~~

and:

~~~json
{
  "active": true,
  "aud": ["invoice-api", "search-api"],
  "scope": "invoice:read"
}
~~~

are both **possible metadata shapes**. Validators must inspect `aud` **per actual schema** and check exact membership rather than running `contains("invoice")` on arbitrary JSON or strings. For scope, tokenize by spaces into **exact values** rather than authorizing with `scope.contains("read")`.

## 10. Spring Boot 3 / Spring Security 6: Opaque Token Resource Server

For an API **accepting only opaque access tokens**, Spring Boot can be configured with:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: invoice-resource-server
          client-secret: <secret-from-secure-deployment-configuration>
~~~

**Never put real client secrets in YAML committed to Git.** The value above is a documentation placeholder; production should use a secret manager, IAM, or protected environment injection. Introspection credentials belong to the **RS calling the AS**, not Invoice Web's public `client_id`.

### SecurityFilterChain for Opaque Tokens

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class OpaqueInvoiceApiSecurity {
    @Bean
    SecurityFilterChain opaqueInvoiceChain(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/opaque-api/invoices/**")
            // Safe ONLY when routes do NOT use browser cookie auth.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/opaque-api/invoices/**")
                    .hasAuthority("SCOPE_invoice:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(withDefaults()));
        return http.build();
    }
}
~~~

When the resource server handles a Bearer request, Spring Security uses an **`OpaqueTokenIntrospector`** to call the AS / verify the token per configuration. Results are usually mapped to an authenticated principal and authorities (such as `SCOPE_invoice:read`), though **claim schemas vary across AS implementations** and must be verified.

**Configuration note:** If you run **multiple Resource Server chains in the same app**, Boot auto-configuration and introspector/decoder beans may require explicit wiring; the `jwt` and `opaqueToken` examples here show **two separate API styles**. Do not copy both classes into one app and assume bean discovery, matcher precedence, and catch-all chains automatically work together.

### When a Custom Introspector Is Needed

A custom `OpaqueTokenIntrospector` or decorator typically needs to:

1. Call the **trusted AS endpoint** with RS credentials and proper TLS policy.
2. Accept only `active=true` responses matching the expected JSON schema.
3. Enforce audience, issuer, timestamps, token type, and missing-metadata policies per security contract.
4. Map scopes/authorities according to the AS/RS agreement.
5. Cache within TTL/revocation SLO limits, protect cached response data, and fail closed on errors.
6. For sender-constrained tokens, verify proof/certificate **on the current request**, not just inspect `cnf`.

Never turn a custom introspector into a **Base64 JWT decoder** and trust its claims blindly. For opaque tokens, the AS is the authority on token state; for offline JWTs, trusted cryptographic verification is the foundation.

## 11. How Do Spring `JwtAuthenticationToken` and Opaque Principals Differ?

Spring Security separates **validation** from **representation of the authenticated principal**:

~~~text
JWT pipeline:
  BearerTokenAuthenticationFilter
     -> JwtAuthenticationProvider
     -> JwtDecoder
     -> JwtAuthenticationToken

Opaque pipeline:
  BearerTokenAuthenticationFilter
     -> OpaqueTokenAuthenticationProvider
     -> OpaqueTokenIntrospector
     -> BearerTokenAuthentication (principal attributes/authorities)
~~~

### Avoid Coupling Business Code to the Wrong Token Format

For example, a controller might use:

~~~java
// Suitable only when the route truly uses JwtAuthenticationToken.
// For opaque tokens, the principal object has a different type.
// @AuthenticationPrincipal Jwt jwt
~~~

If the same service hosts **both JWT and opaque endpoints**, avoid having business logic read `Jwt` or `BearerTokenAuthentication` directly everywhere. Convert the authentication result into a strongly typed **domain identity**:

~~~java
record VerifiedCaller(
    String issuer,
    String subject,
    String oauthClientId,
    String tenantId,
    java.util.Set<String> scopes
) {}
~~~

A **trusted adapter** extracts fields from the verified JWT or introspection result, enforces mandatory attributes, and constructs `VerifiedCaller`. Controllers and services use that identity for ownership/permission checks rather than reading browser-supplied `subject` or `tenant` query parameters.

### Do Not Conflate Meanings

- `Authentication.getName()` may derive from `sub` or another claim depending on converter config, **and is not proof of tenant/user ownership**.
- `JwtAuthenticationToken` and `BearerTokenAuthentication` only mean the token passed the **configured authentication pipeline**, not that business permission is granted.
- `SCOPE_invoice:read` is an authority derived from scopes; custom mappings may alter prefixes. Security reviews must ensure mapping never silently "widens" permissions.
- **Raw access token secrets** may reside inside authentication objects or logs if you serialize the entire object. Never log raw credentials.

## 12. Introspection Caching: Latency, Revocation, and Multi-Node Consistency

Calling AS introspection on every request adds latency and load. Caching `active=true` improves performance, yet opens a **window where a revoked token continues to be accepted by the RS**.

### Timeline Example

~~~text
10:00:00 AS issues opaque access token A1 (expires 10:05:00).
10:00:30 RS introspects A1 -> active=true.
10:00:30 RS caches active=true for 30 seconds.
10:00:35 User/security team revokes A1 at AS.
10:00:40 Attacker replays A1 against RS.
         RS may use cached active=true until 10:01:00.
10:01:01 RS introspects again -> active=false.
         RS rejects A1.
~~~

**RFC 7662 allows an RS to cache introspection responses with security considerations**, but **never past the token's `exp` when `exp` is provided**. Never use unbounded caches or extend TTL during an AS outage.

### Illustrative TTL Policy

\[
TTL_{\mathrm{cache}} =
\max\left(0,\min\left(
TTL_{\mathrm{configured}},
T_{\mathrm{exp}} - T_{\mathrm{now}} - \Delta
\right)\right)
\]

`Δ` is a safety margin for clock skew and network delay; if the AS omits `exp`, enforce a **token-type/issuer-specific policy** with a conservative TTL. Cache duration must match your **revocation propagation SLO**: if revocation must take effect within 10 seconds, caching `active=true` for 60 seconds without invalidation **fails the requirement**.

### Factors That Must Be Included in Cache Scope

~~~text
IntrospectionCacheKey {
  tokenDigest: HMAC(cacheSecret, accessTokenBytes)
  trustedAs: "https://auth.example.test"
  rsIdentity: "invoice-api"
  tokenProfile: "opaque-access-v1"
  policyVersion: "v3"
}
~~~

- Never use the **raw access token** as a cache key exposed in logs or metrics.
- Introspection may return **different claims depending on the calling RS's privileges**; partition caches by AS/RS identity and contract.
- Positive caches (`active=true`) store sensitive data (`sub`, scopes, tenant) and need ACLs, encryption at rest where required, TTLs, and auditing.
- Negative caching (`active=false`) can help defend against DoS, yet should not be cached excessively if the system has activation semantics or risk policies against it; avoid turning it into an oracle for attackers.
- If a revocation event reaches the RS while an earlier HTTP response is still in flight, prevent **a stale `active=true` from overwriting the terminal revoked state**.

### Cache Expiry Differs from Token Expiry

~~~text
Token expires at 10:05.
Cache active response expires at 10:01.

After 10:01:
  RS must introspect again (or reject if policy requires fresh status).

After 10:05:
  RS must reject even if stale cache incorrectly says active=true.
~~~

If a request starts right before expiry and runs long, transaction authorization may need re-evaluation at commit depending on business rules; **token `exp` does not automatically roll back an in-progress business operation**.

## 13. Error Handling: `401`, `403`, `429`, `503`, and `active=false`

Rejecting a token and denying permission are two distinct events. In many cases:

| Situation | Appropriate RS action | Explanation |
|---|---|---|
| Missing Bearer token on a protected route | **401 Unauthorized** with Bearer challenge | Authentication required |
| Invalid JWT signature / disallowed `alg` | **401 `invalid_token`** | Invalid token |
| Expired JWT `exp` / `nbf` not yet reached | **401 `invalid_token`** | Timing validation failed |
| JWT with wrong `iss`/`aud`/token type | **401 `invalid_token`** | Token not meant for this RS |
| Opaque introspection returns `active=false` | **401 `invalid_token`** | AS does not consider token active |
| Valid JWT/introspection, missing scope | **403 `insufficient_scope`** when appropriate | Authenticated, insufficient privileges |
| Authenticated, lacks permission on object/tenant | **403** or **404** per privacy/resource policy | Avoid exposing another user's resource |
| AS introspection returns 401 due to wrong RS secret | **Fail closed**, usually upstream/`503` error and alert | **Never** treat an RS credential error as an inactive or active token |
| AS introspection 429/timeout/5xx | **Fail closed**, `503` if validation unavailable per API contract | Never let requests pass due to AS failure |
| JWKS unavailable while cached key remains valid | May continue verifying JWTs with trusted cache per policy | Never fetch arbitrary keys |
| New JWKS/key not yet visible | Reject unverified token, alert rotation issue | Never skip JWS verification |
| Missing/invalid DPoP/mTLS proof | Reject per sender-constrained profile | Active access token alone is insufficient |

### Bearer Challenge

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="invoice-api", error="invalid_token"
Cache-Control: no-store
~~~

For insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="invoice-api", error="insufficient_scope", scope="invoice:read"
~~~

Headers follow **RFC 6750**; in practice, servers should avoid exposing excessive account/token details and adhere to API security policy. If the introspection service fails, **never report that the token was revoked** without `active=false` evidence; classify it as validation unavailable and alert operations.

### Why `active=false` Differs from HTTP 401 from the AS

~~~text
Introspection HTTP 200:
  {"active": false}
  -> AS evaluated token and says inactive.

Introspection HTTP 401:
  RS failed to authenticate to AS, or unauthorized to introspect.
  -> No trustworthy token state obtained.
  -> Must NOT infer active or inactive solely from this HTTP status.
~~~

Both AS and RS need sensible retry/backoff, rate limiting, and circuit-breaker designs. Retries must be bounded, never store raw tokens in retry queues or logs, and never extend stale `active=true` TTLs beyond security policy.

## 14. Java/Spring: Checking Audience and Issuer from Introspection Principals

Spring Security separates **obtaining the introspection result** from the **RS's authorization policy**. Once a delegate introspector contacts the AS and handles `active`, the RS can wrap it in a decorator to enforce claims required by **Invoice API**'s contract.

### Illustrative `OpaqueTokenIntrospector` Decorator

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class InvoiceClaimsCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    InvoiceClaimsCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate must authenticate with the right AS and reject active=false.
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        // Example contract: AS must return iss, aud, and exp.
        Object issuer = principal.getAttribute("iss");
        Object audience = principal.getAttribute("aud");
        Object expires = principal.getAttribute("exp");

        if (!"https://auth.example.test".equals(issuer)) {
            throw invalidToken("Unexpected token issuer");
        }
        if (!containsAudience(audience, "invoice-api")) {
            throw invalidToken("Unexpected token audience");
        }

        Instant expiry = normalizeExpiry(expires);
        if (expiry == null || !clock.instant().isBefore(expiry)) {
            throw invalidToken("Expired or unbounded token");
        }

        // Delegate / framework mapping may provide SCOPE_...;
        // service/controller must still check invoice ownership.
        return principal;
    }

    private static boolean containsAudience(
            Object value, String expected) {
        if (value instanceof String s) {
            return expected.equals(s);
        }
        if (value instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }

    private static Instant normalizeExpiry(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Number numericDate) {
            return Instant.ofEpochSecond(numericDate.longValue());
        }
        return null;
    }

    private static OAuth2AuthenticationException invalidToken(
            String detail) {
        return new OAuth2AuthenticationException(
            new OAuth2Error("invalid_token", detail, null));
    }
}
~~~

**This is an adapter example, not a full introspection implementation.** It assumes a **specific AS contract** where `iss`, `aud`, and `exp` are all present (even though RFC 7662 allows some claims to be optional). If the AS does not return them, **fix the contract or use another authoritative mechanism** rather than skipping audience/isolation checks just to make requests pass.

### Boundaries to Verify Carefully

1. **`delegate.introspect(token)` must actually call the right AS using TLS, RS authentication, and reject `active=false`**. Never write a delegate returning a fake principal from client JSON.
2. **Numeric `exp` uses Unix seconds**; depending on version/framework, the claim may already be normalized to `Instant`, a numeric type, or another type. **Never parse arbitrary strings into timestamps** without an explicit schema.
3. `normalizeExpiry` here is illustrative; if a provider sends fractional NumericDates, handle schema, precision, and overflow more strictly.
4. This code does not check route `scope`, `token_type`/`client_id`, tenant, proof-of-possession, or late revocations after caching. Those checks must be added.
5. If leeway is needed, AS/RS must agree on a contract and clock synchronization; this example intentionally uses **strict `now` before `exp`** rather than adding unbounded grace periods.
6. Detailed exception messages are illustrative only; production may need generic `invalid_token` responses for callers while logging sanitized causes for auditing.
7. A custom `OpaqueTokenIntrospector` bean must be wired cleanly into Spring OAuth2 Resource Server; **avoid circular bean references** when wrapping the default bean. Ensure no stray JWT filter chain captures the wrong routes.

### What Should the Adapter Handle vs. the Authorization Layer?

~~~text
Introspector/decorator:
  token active, issuer, audience, exp, token class,
  trusted claims normalization, optional client policy.

SecurityFilterChain method authorization:
  SCOPE_invoice:read, SCOPE_invoice:write.

Application service/repository:
  invoice belongs to subject/tenant;
  actor delegation matches business rules;
  transaction allowed under domain policy.
~~~

**Never cram all invoice authorization logic into the introspection HTTP client.** Token validation should stay reusable across routes, whereas object/business permissions vary per request and resource.

## 15. How to Design an App Accepting Both JWT and Opaque Tokens?

Common scenario:

~~~text
/api/public-invoices/**:
  JWT access token issued by AS A.

/api/payroll/**:
  opaque reference token issued by AS B.

Same Spring process:
  2 trust profiles; different issuer, audience, token format,
  scopes, introspection endpoint and authorities.
~~~

**Never write "if token has 3 segments ⇒ decode offline; else introspect" as your default authentication policy.** An attacker controlling the token string could force a request down a more permissive validation branch (**format/downgrade confusion**).

### Option A: Separate Services/Routes and `SecurityFilterChain`s

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class TwoTokenProfiles {
    @Bean
    @Order(1)
    SecurityFilterChain jwtRoutes(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/jwt-api/**")
            // Only for Bearer-header-only routes without cookie auth.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(rs -> rs.jwt(withDefaults()));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain opaqueRoutes(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/opaque-api/**")
            // Do not apply if any route uses session/refresh cookies.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(rs -> rs.opaqueToken(withDefaults()));
        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain remainingRoutes(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
        return http.build();
    }
}
~~~

**Illustrative routing structure only.** Each chain needs appropriate **scope/role** policies, session/CSRF handling, CORS, rate limits, and the right decoder/introspector beans. An application **genuinely running both profiles** may need explicit `JwtDecoder` and `OpaqueTokenIntrospector` beans instead of relying on Boot auto-configuration; carefully verify matcher precedence and avoid conflicts with existing security chains.

### Option B: Selection via Trusted Issuer/Resource Registration

In a multi-issuer API gateway or token-validation service, the verifier can be chosen via **trusted context routing** or an **allowlisted issuer registry**:

~~~text
Trusted route /api/invoice/**:
  expected issuer AS-A
  expected token profile JWT RS256
  expected audience invoice-api

Trusted route /api/payroll/**:
  expected AS-B introspection endpoint
  expected token profile opaque reference
  expected audience payroll-api

Caller cannot choose validation mode by:
  ?tokenType=opaque
  X-Validation-Mode: skip-jwt
  JWT header alg/kid from untrusted token
~~~

If **multiple issuers must share the same route**, use Spring/OAuth architecture such as `AuthenticationManagerResolver` with a **trusted issuer allowlist** and clear grant/policy isolation; never let an attacker supply an arbitrary issuer and have the RS fetch JWKS or introspection endpoints from the internet.

### Two Token Validation Modes Do Not Mean Two Security Levels

JWT issuer A and opaque issuer B may have different metadata claims and semantics. Never map:

~~~text
AS-A scope "admin"  ==  AS-B scope "admin"
~~~

unless a unified permission policy has been formally reviewed. Normalize into domain permissions per issuer, client, and resource rather than blindly copying authority names across security domains.

## 16. DPoP and mTLS: `JwtDecoder`/Introspection Alone Does Not Stop Bearer Replay

**A valid JWT signature** and **introspection `active=true`** can both succeed for a **copied Bearer access token**. If an attacker steals the token string, they can reuse it during its validity window unless the RS demands sender proof.

~~~text
10:00 AS issues access token A1, expires 10:05.
10:01 Attacker obtains A1 from a diagnostic log.
10:02 Attacker sends Authorization: Bearer A1.

JWT RS offline:
  signature/claims valid -> may accept without sender proof.

Opaque RS introspection:
  AS returns active=true -> may accept without sender proof.
~~~

### DPoP (RFC 9449)

With a **DPoP-bound token**, the AS can bind the token to a public key thumbprint via `cnf.jkt`. The RS verifies a DPoP proof **on every HTTP request**:

~~~http
GET /api/invoices/INV-42 HTTP/1.1
Host: invoice.example.test
Authorization: DPoP <access-token>
DPoP: <signed-proof-jwt>
~~~

The RS must verify:

- The DPoP proof signature against the public key whose thumbprint matches `cnf.jkt` in the token or introspection metadata.
- `htm` matches the HTTP method and `htu` matches the target URI per normalization rules.
- `iat` is fresh, `jti` has not been reused within the replay window, and `nonce` matches if required by the server.
- `ath` matches the hash of the access token presented to the RS.
- The access token itself still satisfies issuer, audience, expiry, scope, and object permissions.

**Spring Security's JWT decoder or opaque introspector handles only part of token validation.** Never assume merely enabling `oauth2ResourceServer().jwt()` or `opaqueToken()` automatically enables **DPoP proof verification**. Dedicated extensions/components matching your profile and security framework version are required.

### mTLS Certificate-Bound Tokens (RFC 8705)

When the AS binds a token to a client certificate, `cnf.x5t#S256` records the certificate thumbprint. The RS must verify that **the certificate actually presented during TLS client authentication**—or protected metadata asserted by a **trusted ingress**—matches the token's binding.

If TLS terminates at a gateway, the backend must never trust an `X-Client-Cert` sent by a public client; the gateway must **strip/overwrite headers**, authenticate the certificate, and protect the backend hop with a strict trust boundary.

### Short Lifetimes and Revocation Remain Necessary

DPoP/mTLS mitigates **leaked standalone token strings**, yet does not cure XSS or leaked signing keys, does not expand permissions, and does not replace `exp` or revocation policies. A sender-constrained access token can still be abused if an attacker compromises both the token and the matching private key or certificate.

## 17. JWKS Cache vs. Introspection Cache

Both caches look like ways to "reduce calls to the AS," yet they **store different data and carry different risks**:

| Cache | What does it hold? | Primary issue |
|---|---|---|
| **JWKS public key cache** | AS public verification keys and trusted metadata | Missing new keys on rotation, or trusting a compromised key for too long |
| **Introspection response cache** | Token `active` status and corresponding claims/scope/audience | Revoked tokens still treated as `active=true`; sensitive claims cached too long |
| **Authorization decision cache** | Decisions on whether a user/client may access an object/action | Ownership, roles, tenant, or payment policies change while cache stays stale |

### JWKS Cache Does Not Invalidate JWTs

When the AS revokes a JWT access token in its token store while the RS verifies signatures offline using a **JWKS cache**, the RS does not automatically learn that `jti` was revoked. Fetching JWKS on every request **does not** help either while the public signing key remains valid: **key trust is not token state**.

### Introspection Cache Does Not Protect Without Audience

An RS caching `active=true` globally across APIs could accidentally accept tokens belonging to another audience. Cache keys and trust contexts must bind **AS, RS, token digest, and policy**; even on a cache hit, verify metadata and route authorization.

### Authorization Decision Cache Does Not Replace Token Validation

Even if a system caches `user:an canReadInvoice:42=true`, a request presenting a token past `exp` or revoked must be denied. Business ACL caches need separate TTLs/eviction and must correlate with subject, tenant, and decision time.

## 18. Optimizing Performance Without Breaking the Security Contract

An RS handling 10,000 requests/second faces distinct trade-offs:

~~~text
JWT offline:
  validate signature/claims locally
  cache trusted JWKS, not raw credentials
  cost: crypto CPU, key rotation and revoke propagation

Opaque introspection:
  validate token at AS
  cost: network RTT, AS capacity, auth and caching
  benefit: central token state at check time
~~~

### Techniques

1. **JWT:** Use a vetted cryptography library; allowlist algorithms; cache trusted JWKS per metadata/policy; never fetch JWKS on every request.
2. **Opaque:** Use HTTP client connection pooling, timeouts, concurrency limits, rate limits, and retry budgets; keep tokens out of telemetry.
3. **Introspection cache:** Short TTL bounded by `exp` and aligned with revocation SLOs; invalidate on revocation events and protect cached claims.
4. **Resilience:** Circuit breakers and error budgets, yet **never fail open** when the AS returns no trustworthy response.
5. **Load shedding:** Cap introspection concurrency so an attacker sending thousands of nonexistent bearer strings cannot overload the AS.
6. **Consistent authorization:** Run scope, tenant, and object checks after token authentication, even on cache hits.
7. **Testing:** Benchmark p50/p95/p99 across token types, and test key rotation, AS outages, and revoked-token acceptance windows.

### Never Assume JWTs "Never Touch the AS"

A JWT decoder still contacts the AS/JWKS endpoint when keys are not yet loaded, caches expire, or issuer keys rotate. "Offline validation" means **no per-token state lookup to the AS on the normal request path**, not **zero dependency on key distribution**.

### Never Use Introspection to Return Full User Profiles

Return only the claims the RS needs for token validation and authorization; the AS should not return full PII, consent history, or credentials. Introspection endpoints can restrict responses based on the calling RS's authorization; logs and caches must obey data minimization.

## 19. Mistakes That Cause Resource Servers to Accept Dangerous Tokens

| Mistake | Possible attack/bug | Fix |
|---|---|---|
| Base64-decoding JWT only without verifying signature | Attacker forges `sub=admin` | Real `JwtDecoder` with trusted algorithms and keys |
| Using `alg` from token to pick any verifier | Algorithm confusion / downgrade | Pin allowed algorithms from registration |
| Fetching JWKS from `jku` in token | SSRF / key substitution | Trusted JWKS URI / issuer allowlist |
| Comparing `iss` via substring/suffix | Lookalike issuer accepted by mistake | Exact issuer matching |
| Skipping `aud` check | Token for another API accepted | Exact expected audience membership |
| Skipping token-purpose check | ID token used as API access token | Profile/`typ`/issuer/token-class validation |
| Trusting `scope` from body/query | Attacker escalates privileges | Use only verified JWT/introspection claims |
| Matching scopes via substring | `invoice:read-all` falsely matches `invoice:read` | Split scopes and match exact tokens |
| Expired JWT accepted via large leeway | Old tokens replayed too long | Clock sync, tight skew, and boundary tests |
| Trusting `active=true` alone | Wrong audience/object/tenant let through | Enforce RS authorization checks |
| Treating HTTP 200 introspection as active | AS returning `{"active":false}` accepted | Parse boolean `active` strictly |
| Treating HTTP 401 introspection as simple invalid token | Masks AS credential/config failure | Fail closed + operational alert |
| Allowing requests on AS timeout | Drops authentication under load/outage | Valid policy-bounded cache or 503 |
| Caching `active=true` past `exp` | Expired tokens still accepted | Cap cache TTL by `exp` |
| Cross-audience introspection cache | Token for another RS reused | Include trusted RS context in cache key |
| Turning negative introspection into a principal | Forged principal created | Build authenticated principals only from `active=true` |
| Treating `client_id` as `sub` | Workload impersonates user | Distinguish grant, actor, and user delegation |
| Skipping owner/tenant/object checks | IDOR/BOLA | Enforce object-level authorization |
| One shared decoder trusting any issuer on the internet | Unknown issuers accepted / SSRF | Allowlisted issuer registry |
| JWT route falling back to opaque introspection by token shape | Token format downgrade | Route profiles from trusted config |
| Hard-coding RS introspection secret | Exposure of AS access credentials | Secret manager, IAM, rotation |
| Raw Bearer tokens in logs/cache keys | Token theft/replay | Redaction, HMAC digests, secure cache |
| Accepting DPoP token as plain Bearer | Proof-of-possession bypassed | Enforce mandatory DPoP-bound checks |
| Reading mTLS thumbprint from caller HTTP header | Client spoofs certificate binding | Trusted ingress + TLS client auth |
| Assuming cookie logout kills access tokens | Offline JWT stays valid | Lifecycle revocation/denylist/introspection policy |
| RS fails to handle key rotation | New tokens get 401; outage | Trusted JWKS refresh and rollout planning |
| Adding custom `JwtDecoder` that drops default validators | Issuer/expiry bypassed | Compose full validator chain |
| Accidentally applying Spring `permitAll()` to API routes | Unauthenticated API access | Deny-by-default route security |
| Cookie token and Bearer header coexisting unchecked | CSRF / auth confusion | Clear credential source and CSRF guard |
| Rate-limiting solely on unverified `sub` | Attacker controls `sub` / DoS | Verify first; use trusted keys/identities |

**A single flaw at the token-validation boundary can undermine the entire authorization layer.** Include negative tests proving attacker-controlled input never turns into authority.

## 20. Test Matrix for JwtDecoder and Opaque Introspection

Test setup:

~~~text
Trusted Authorization Server: https://auth.example.test
Trusted JWKS:                 https://auth.example.test/oauth2/jwks
Resource Server:              invoice-api
Required read scope:          invoice:read
User:                         user:an
Invoice owner:                user:an

JWT profile:
  accepted alg: RS256
  expected issuer: https://auth.example.test
  expected audience: invoice-api
  access token max lifetime: 5 min (illustrative policy)

Opaque profile:
  introspection-uri: https://auth.example.test/oauth2/introspect
  RS client credential: securely provisioned
  expected active=true, aud=invoice-api, issuer trusted
  positive cache TTL: 20 s (example)
~~~

| Test case | Data/scenario | Expected outcome |
|---|---|---|
| **Valid JWT per profile** | Valid RS256/JWKS, `iss/aud/exp/scope` | Passes authentication; proceeds to object authorization |
| **JWT missing signature** | Attacker sends 2 segments or `alg=none` | Reject; never accept unsigned JWT |
| **JWT invalid signature** | Alter one byte of payload | Reject `invalid_token` |
| **JWT signed with another key** | Attacker-supplied public key | Reject |
| **`kid` absent from trusted JWKS** | Header references unknown key | Reject; no remote fetch from input |
| **Attacker `jku`/`x5u`** | Header contains unlisted URL | No SSRF / never use attacker key |
| **HS256 `alg` in RS256 profile** | Algorithm confusion attempt | Reject |
| **Malformed JWT header** | Invalid JSON structure | Reject |
| **Unexpected JWT segment count** | 4 or 5 segments when JWS expected | Reject per token profile; never fall back to opaque |
| **JWE sent to JWS route** | Encrypted token where JWT decoder unsupported | Reject / route per profile; never skip verification |
| **JWT wrong `iss`** | Different issuer even if signature matches wrong key | Reject on exact issuer |
| **Lookalike JWT `iss`** | `https://auth.example.test.evil.invalid` | Reject; no substring match |
| **JWT wrong `aud`** | `payroll-api` | Reject |
| **JWT multi-entry `aud`** | Array containing `invoice-api` per allowed profile | Accept audience if contract allows; continue other checks |
| **JWT missing `aud`** | Payload omits resource audience | Reject |
| **JWT missing `exp`** | Token has no expiry in access-token profile | Reject per contract |
| **Expired JWT** | `now >= exp`, skew=0 | Reject |
| **Future JWT `nbf`** | Not-before not yet reached | Reject |
| **Invalid future JWT `iat`** | Issued-at outside tolerance | Reject per policy |
| **Overly long JWT lifetime** | `exp - iat` exceeds 5 minutes | Reject per max-lifetime policy |
| **Clock skew across replicas** | RS A accepts, RS B rejects same token beyond skew | Test fails; synchronize clocks |
| **OIDC ID token used as access token** | `aud=invoice-web` or wrong `typ` | Reject token purpose/audience |
| **Refresh JWT sent to API** | Different token type carrying claims | Reject token type |
| **JWT valid scope** | `invoice:read` present | Passes scope check; proceeds to object ACL |
| **JWT missing scope** | Only `invoice:export` | `403 insufficient_scope` |
| **JWT substring scope** | `invoice:read-all` vs. `invoice:read` | Must not match substring |
| **Scope injected in body** | Caller sends `{"scope":"admin"}` | Never elevate permissions from input |
| **JWT wrong subject** | Binh's token accessing An's invoice | Reject via object-level permission |
| **JWT wrong tenant** | `tenant=B` on tenant A request | Reject |
| **JWT client credentials** | Service token with no end user | Apply workload authorization only; do not invent fake user |
| **Revoked but unexpired JWT** | Offline RS without revocation state | Test measures acceptance window; add mechanism if SLO requires |
| **New JWT JWKS key** | AS rotates keys properly | RS refreshes trusted JWKS and verifies |
| **Compromised old JWT key** | RS still caches public key | Incident policy locks trust and revokes/denylists as needed |
| **JWKS unreachable** | Cached trusted key still valid | Verify per cache/key policy; never fail open for unknown `kid` |
| **Active opaque token** | AS returns valid `active=true` + required claims | Passes authentication then checks permissions |
| **Opaque `active=false`** | AS HTTP 200 inactive body | Reject 401 |
| **Unknown opaque token** | Introspection returns `active=false` | Reject; do not disclose whether token existed |
| **Expired opaque token** | AS returns `active=false` or expired `exp` | Reject |
| **Revoked opaque token** | AS updates token state | Fresh introspection returns inactive; RS rejects |
| **Opaque `active="true"`** | JSON string instead of boolean | Reject schema; never coerce string to true |
| **Opaque missing `active`** | AS JSON omits field | Reject; never default to true |
| **Opaque `active=null`** | Not boolean | Reject |
| **Malformed opaque response** | HTML / invalid JSON / wrong `Content-Type` per contract | Reject / operational error |
| **Opaque HTTP 200** | Body `active=false` | Never equate HTTP 200 with active token |
| **Opaque introspection HTTP 401** | Wrong RS credentials | Fail closed, alert config, block request |
| **Opaque introspection HTTP 403** | RS not authorized to introspect | Fail closed, alert permissions |
| **Opaque introspection 429** | AS throttling | Fail closed or valid policy cache, backoff |
| **Opaque introspection 5xx** | AS error | Never turn error into `active=true` |
| **Opaque introspection timeout** | Unknown token status | Fail closed / 503 per contract |
| **Opaque TLS/certificate failure** | MITM or invalid AS certificate | Fail closed |
| **Leaked RS opaque credential** | Attacker gets introspection client secret | Rotate/contain, restrict privileges, audit |
| **Opaque wrong audience** | `active=true` yet `aud=payroll-api` | Reject |
| **Opaque missing mandatory audience** | AS omits `aud` while route requires it | Reject or fix AS/RS contract |
| **Opaque issuer mismatch** | `iss` differs from trusted issuer | Reject |
| **Opaque omitting issuer by contract** | AS omits `iss`, endpoint pinned in registry | Allowed only if contract/trust policy defines explicit substitute |
| **Opaque scope string** | `"invoice:read invoice:export"` | Split exact tokens |
| **Opaque malformed scope** | Array when contract requires string | Reject or normalize per explicit contract |
| **Opaque `aud` string** | `"invoice-api"` | Exact match |
| **Opaque `aud` list** | `["invoice-api","search-api"]` | Exact membership and multi-aud policy |
| **Opaque `exp` wrong type** | ISO string instead of expected NumericDate/Instant | Reject schema; do not guess |
| **Opaque cache still `active=true` after revoke** | 20 s cache TTL | Measure revocation lag and SLO; never claim instant |
| **Opaque cache past `exp`** | RS tries to accept expired token via cache | Reject; test fails if accepted past `exp` |
| **Cross-RS opaque cache** | RS B reuses cached decision for RS A | Reject; isolate cache key/context |
| **Stale opaque response race** | Revoke event arrives, then delayed active response lands | Revoked state must not be overwritten by `active=true` |
| **Opaque cache leaking info** | Claims/raw token in metrics or shared Redis | Security/privacy test fails |
| **Opaque token on JWT route** | Token lacks JWS signature | Reject per profile |
| **JWT on opaque-only route** | Route's AS introspection rejects it | Reject; never fall back to local decode |
| **DPoP-bound token without proof** | Valid token missing proof | Reject |
| **Reused DPoP proof** | Duplicate `jti` within proof replay window | Reject |
| **DPoP `ath` mismatch** | Proof belongs to token A2, request sends A1 | Reject |
| **Wrong mTLS certificate** | Token bound to another cert | Reject |
| **BFF cookie route without CSRF** | Browser auto-sends session cookie | Security test fails; add CSRF guard |
| **401 vs. 403** | Invalid token vs. insufficient scope | Proper error taxonomy; no leaked claims |
| **Object authorization** | Valid token, user lacks access to Invoice 42 | Reject in service/repository |
| **Token in logs** | `Authorization` header appears in APM | Redaction test fails |
| **Unknown multi-tenant issuer** | Token self-declares new issuer | Never auto-fetch JWKS; reject |
| **Wrong JWT converter mapping** | `role=admin` blindly mapped to `ROLE_ADMIN` | Reject / map per issuer trust profile |

### Concurrency and Failover Tests

~~~text
Test A — introspection revoke race:
  T0: RS starts introspection for A1.
  T1: AS revokes A1, RS receives revoke event.
  T2: earlier HTTP response active=true arrives.
  Assert: old response cannot overwrite terminal revoke state.

Test B — JWT key rotation across replicas:
  T0: AS publishes new key K2.
  T1: RS-1 cached K2; RS-2 still has K1 only.
  T2: AS starts signing K2.
  Assert: rollout strategy prevents unexpected valid-token outage.

Test C — introspection AS outage:
  T0: RS cache has active=true with TTL 10 seconds.
  T1: AS unreachable.
  T2: cached entry expires.
  Assert: RS does not extend active=true indefinitely.

Test D — cross-audience cache:
  T0: RS-A introspects A1 under its credentials.
  T1: RS-B receives same A1 but expected audience differs.
  Assert: RS-B cannot blindly reuse RS-A decision.
~~~

### What Must Integration Tests Verify?

Beyond HTTP status codes, verify that **data is not modified** when a token is rejected, no downstream calls fire when authentication fails, raw tokens never enter logs, and latency/key-rotation/revocation SLOs are met. A test asserting only `401` while the API already wrote to the database **is inadequate**.

## 21. Practical Scenario: Invoice API Migrates from JWT to Opaque Tokens

An enterprise runs:

~~~text
AS: https://auth.example.test
Invoice API: audience invoice-api
Invoice Web: client_id invoice-web
Required scope: invoice:read
Access-token TTL: 5 minutes
Authorization logic: tenant + invoice owner

Before migration:
  AS issues RS256 JWTs, RS JwtDecoder verifies offline.

After migration:
  AS issues opaque reference tokens, RS introspects via RFC 7662.

Security requirement:
  Logout/account lock must block tokens at the API within at most 15 seconds.
~~~

**Q1. Why couldn't `JwtDecoder` alone satisfy the 15-second revocation SLO?**

Because JWT signatures and `exp` **carry no dynamic revocation state**. A 5-minute JWT can still pass offline RS verification until expiration. A denylist, introspection, event enforcement, or token redesign is required.

**Q2. Does switching to opaque tokens guarantee instant revocation?**

No. The AS returns `active=false` after revocation, yet the RS might still cache `active=true`. With a 60-second cache TTL and no invalidation, **it still misses the 15-second SLO**. Tune cache policy/event push and measure in practice.

**Q3. If introspection returns HTTP 200 with `{"active":false}`, what should the API do?**

Reject the access token, usually with `401 invalid_token`. Never treat HTTP 200 as confirming an allowed token.

**Q4. If AS introspection returns HTTP 401 because the RS client secret expired, should the user's token be marked invalid?**

No token state can be inferred. RS-to-AS authentication failed, so the API must **fail closed**, raise a credential/config alert, and return an appropriate service error per contract.

**Q5. If the AS returns `active=true` and `scope=invoice:read`, yet `aud=payroll-api`, can it be accepted?**

No. The RS must validate that audience matches Invoice API. Scope does not replace resource binding.

**Q6. What if the AS returns `active=true` without `aud`?**

Under RFC 7662, that metadata can be optional. However, if Invoice API's security contract requires audience, **never treat a missing `aud` as a universal token**. Fix the AS contract or use a registered authoritative alternative.

**Q7. What if user An holds a valid token and requests Binh's invoice?**

Deny unless delegation or an entitlement exists. `JwtDecoder` or introspection authenticates only the token; **per-object** permissions are enforced by Invoice API.

**Q8. Should tokens containing dots go to `JwtDecoder` automatically while others are introspected?**

No. Format sniffing on attacker input invites **downgrade/confusion**. Route validation based on trusted issuer/resource/token-profile registration or separate `SecurityFilterChain`s.

**Q9. If an attacker copies an active opaque access token, does introspection stop the attacker?**

Not automatically. With a **Bearer** token, the attacker can reuse the copy until revoked or expired unless the RS requires sender binding. Being opaque hides claims, not replayability.

**Q10. How does DPoP help when an attacker only copies the token string?**

The token carries `cnf.jkt` and requests require a valid DPoP proof, so an attacker lacking the private key cannot sign fresh proofs. The RS must validate the proof **in addition to** the decoder or introspector.

**Q11. Can introspection responses be cached until `exp` to reduce AS load?**

Not automatically. Long caches can violate **revocation-lag SLOs**. TTL must simultaneously respect token expiry, security SLOs, `Cache-Control`/AS contracts, and invalidation capabilities.

**Q12. A JWT arrives with a new `kid` before the RS fetches the updated JWKS: can signature checking be skipped for one minute?**

No. Reject unverified tokens and fix trusted key rollout/discovery. Never fetch keys from attacker-controlled URLs or fail open.

**Q13. What does Spring map scope `invoice:read` to?**

Typically authority `SCOPE_invoice:read` under default mapping when claims follow the expected format. Verify your actual converter and still enforce tenant/object checks.

**Q14. After migration, logs are recording the entire HTTP body of introspection requests: what is the risk?**

The body contains the **raw access token**; if logs leak, attackers gain replayable credentials. Redact/stop logging payloads, audit APMs and proxies, and trigger revocation/incident response for exposed tokens.

**Q15. The BFF uses a session cookie from the browser and sends a Bearer token to Invoice API. Does CSRF disappear?**

No. Invoice API may accept only Bearer headers, yet the **BFF receives auto-sent browser cookies** and needs CSRF protection before calling the API. The Resource Server still validates audience, scope, and subject on its own.

## 22. Implementation Checklist for `JwtDecoder` and Opaque Introspection

1. **Define token contract:** Explicitly register JWT access token, opaque reference, or JWE between AS and RS—never guess by dots.
2. **Trusted issuer:** RS maintains an exact per-resource/tenant issuer allowlist and never trusts self-asserted `iss`.
3. **Trusted JWKS URI:** Obtained from trusted registration/discovery, blocking SSRF via `kid`/`jku`/`x5u`.
4. **JWS algorithm allowlist:** Reject `none`, unexpected algorithms, and algorithm confusion; enforce key usage.
5. **Real signature verification:** Use `JwtDecoder`/JOSE libraries, never Base64 decode alone.
6. **Issuer validation:** `iss` matches the registered AS; multi-issuer setups use an explicit trust registry.
7. **Audience validation:** `aud` contains this RS; tokens for other APIs are rejected.
8. **Expiry/time:** Validate `exp`, `nbf`, `iat`, and clock skew; enforce max issued lifetime if required by policy.
9. **Token purpose/profile:** Never accept ID tokens or refresh tokens at RS; validate `typ`/RFC 9068 per contract.
10. **Scope mapping:** Validate `scope` or `scp` schema, map `SCOPE_*` accurately, and prevent substring/role escalation.
11. **Client/subject semantics:** Distinguish user-delegated grants from `client_credentials`; never treat `client_id` as an end-user identity.
12. **Object authorization:** RS enforces tenant/owner/ACL/business permissions at the API boundary.
13. **Opaque introspection HTTPS:** POST form body, never pass token in URL, enforce strict AS TLS verification.
14. **Introspection credentials:** RS authenticates to AS via authorized mechanism with secret manager/IAM/rotation and audit.
15. **Strict boolean `active`:** Accept only boolean `true`; reject `false`/missing/null/string.
16. **Opaque metadata schema:** Check audience string/list, scope string, NumericDate, issuer, and token type per AS contract.
17. **Never default optional claims:** Missing `aud`/`exp`/`scope` fails per policy or uses an explicit authoritative substitute.
18. **Do not trust HTTP 200 blindly:** Parse the body; introspection 401/403/429/5xx must never treat tokens as active.
19. **Fail-closed outages:** Never skip token checks when AS/JWKS is unavailable; use only valid policy-bounded cached entries.
20. **Safe introspection cache:** Positive TTL bounded by `exp` and revocation SLO, per-RS policy key, revocation invalidation, and stale-race guards.
21. **JWKS rotation:** Publish new keys before signing, retire old keys per lifetime/incident, never skip verification during outages.
22. **Denylist/introspection for JWTs if needed:** Offline JWTs cannot learn early revocation on their own; measure security SLOs.
23. **DPoP/mTLS sender binding:** When `cnf` is present, RS verifies request proof/certificate rather than token signature/active status alone.
24. **Bearer transport:** Prefer `Authorization` header over TLS; keep raw tokens out of URLs, logs, analytics, and error traces.
25. **Never select JWT/opaque from caller input:** Drive validation mode from trusted route/issuer/resource policy.
26. **Accurate Spring `FilterChain` matchers:** Isolate JWT/opaque routes, set explicit order, add catch-all deny, avoid unintended `permitAll()`.
27. **CSRF matched to credential transport:** Bearer-header-only routes differ from BFF/cookie routes; never disable CSRF on cookie routes.
28. **Custom decoders retain validators:** `setJwtValidator` preserves issuer, timestamp, audience, and purpose checks per security requirements.
29. **Proper custom introspector trust:** Delegate checks `active`/AS auth; decorator maps only trusted claims and enforces policy.
30. **Error taxonomy:** 401 invalid token, 403 insufficient permissions, 503 validation unavailable; never leak token existence.
31. **Resilience/QPS:** Verify JWKS caches, introspection connection pools/timeouts/backoff/rate limits, and AS capacity.
32. **Mandatory negative tests:** Wrong alg/kid/iss/aud/exp, wrong token type, `active=false`, malformed JSON, outages, stale cache, DPoP replay, cross-tenant.
33. **Monitoring/privacy:** Log reason/category, issuer alias, and correlation ID under ACLs; never log tokens, introspection secrets, or unnecessary PII.
34. **Incident playbook:** Maintain runbooks for key compromise, AS downtime, token theft, refresh/revocation propagation, and cross-API token replay.

**Key takeaway:** **`JwtDecoder` verifies JWT access tokens using signatures and configured validators; `OpaqueTokenIntrospector` asks the Authorization Server whether a reference token is still `active` and what metadata it carries.** JWTs favor efficient offline verification but **do not know about revocations before `exp`** on their own; introspection reflects fresher token state while trading off **latency, caching, and availability**. Both must enforce **issuer, audience, expiry, token purpose, scopes, and sender binding where required**. Final **tenant, object, and business permission decisions belong to the Resource Server**, not the token format.

### Standards and References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access/refresh tokens, AS/Client/RS roles, grants, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `invalid_token`, `insufficient_scope`, 401/403, and token leakage risks.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `POST`/`token`/`token_type_hint`, `active` boolean, optional claims, confidentiality, caching, and introspection endpoint authorization.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation and its impact on RS verification when state updates exist.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `nbf`, `iat`, `jti` claims and NumericDate.
- **RFC 7515 — JSON Web Signature (JWS):** compact serialization, JOSE headers, signature verification, and key selection.
- **RFC 7517 — JSON Web Key (JWK):** JWKS, `kid`, public verification keys, and key purposes.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms, key types, and algorithm security policy.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT confusion, key/algorithm attacks, substitution, and explicit validation rules.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `at+jwt`, claims/typing, and Resource Server verification requirements.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft, sender constraints, audience restriction, replay, and refresh token security.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** issuing tokens targeting the intended audience/resource.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-bound tokens, `cnf.jkt`, `jti`/`htm`/`htu`/`ath`, and nonces.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** `cnf.x5t#S256` and token-certificate binding.
- **OpenID Connect Core 1.0:** ID token vs. OAuth access token, issuer/audience, authentication events, and client validation.
- **Spring Security Reference — OAuth 2.0 Resource Server JWT:** `JwtDecoder`, `NimbusJwtDecoder`, `JwtAuthenticationProvider`, validators, scope authorities, and key discovery.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Token:** `OpaqueTokenIntrospector`, introspection URI/credentials, principal authorities, and customization.
- **OWASP OAuth 2.0 Cheat Sheet, Authorization Cheat Sheet, and API Security Top 10:** bearer security, access-control boundaries, BOLA/IDOR, logging, and secure token lifecycles.
