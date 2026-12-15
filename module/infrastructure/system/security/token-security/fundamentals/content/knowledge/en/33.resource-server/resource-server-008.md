# Audience and Issuer Validation at the Resource Server

## 1. Why Must a Resource Server Validate Both Issuer and Audience?

In OAuth 2.0/OIDC, the **Authorization Server (AS)** issues access tokens to clients; the **Resource Server (RS)** receives tokens from clients to decide whether to grant API access. An RS may receive self-contained JWTs or opaque tokens requiring validation via introspection. Regardless of format, the RS must never conclude "the token looks valid" and stop there: the token must **originate from a trusted issuer** and **be intended for the specific resource/API receiving it**.

The two core checks are:

- **Issuer validation (`iss`):** Was the token issued by an AS that the API trusts?
- **Audience validation (`aud`):** Was the token issued for use at this specific API?

For example, suppose an organization runs two APIs:

- Orders API: `https://api.example.com/orders`
- Payments API: `https://api.example.com/payments`

A token issued by a trusted AS for **Orders API** does not automatically grant access to **Payments API**, even if the JWT has a valid signature and carries a similarly named scope. If Payments API validates only signature and expiration while skipping audience, the token can be used against the **wrong recipient** (*token substitution* or *cross-resource token replay*).

Conversely, if a token has `aud` matching Payments API, yet `iss` is an AS not authorized to issue tokens for Payments API, the RS must reject it. A matching audience cannot compensate for an untrusted issuer.

**Lesson goals:** configure trust toward the AS properly, validate `iss`/`aud` for JWT and opaque access tokens, spot confusion between ID Tokens and access tokens, design multi-issuer/multi-tenant policies, and test cross-API token misuse cases.

## 2. Understanding Both Claims Accurately

### 2.1. `iss`: An Issuer Is an Identifier, Not Just a Hostname

The `iss` claim in a JWT is the string identifier of the **token issuer**. In OAuth/OIDC systems, the issuer is usually an HTTPS URL tied to an AS or a specific realm/tenant, for example:

```text
https://identity.example.com/realms/production
```

The RS must compare against the **issuer configured as trusted** for that application or endpoint. Never replace this check with expressions like:

```java
// WRONG: checks only a prefix or domain substring.
issuer.startsWith("https://identity.example.com")
issuer.contains("example.com")
```

For example, `https://identity.example.com/realms/other` might be another tenant's issuer that must not be authorized for the same API. Path suffixes, schemes, ports, and exact character sequences can all carry distinct meaning. Compare according to profile rules and the registered issuer identifier rather than "normalizing to match" by stripping paths, altering slashes, or reducing to a hostname.

Public keys for verifying JWT signatures are typically fetched from a **trusted JWKS endpoint**, which may be discovered via metadata/discovery of an allowed issuer. Verifying a signature with some key and trusting an issuer are **two separate conditions**.

### 2.2. `aud`: Audience Identifies Permitted Token Recipients

The `aud` claim names the **intended recipients**. For an API access token, the audience must contain the **resource indicator/identifier of the API** represented by the RS, per the convention agreed between AS and RS.

Example:

```json
{
  "iss": "https://identity.example.com/realms/production",
  "sub": "user-42",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "client_id": "web-client",
  "iat": 1893455400,
  "exp": 1893456000
}
```

The timestamps above illustrate structure only and do not represent a real issued token. In JWTs per RFC 7519, `aud` can be either **a single string** or **an array of strings**. APIs should use a standard JWT parser capable of accepting both forms, then check for the expected audience identifier.

For Orders API, the evaluation might look like:

```text
expectedIssuer   = "https://identity.example.com/realms/production"
expectedAudience = "https://api.example.com/orders"

iss == expectedIssuer               → PASS
aud contains expectedAudience       → PASS
```

Sending that same token to Payments API:

```text
expectedAudience = "https://api.example.com/payments"
aud contains expectedAudience       → FAIL → reject
```

**Audience is not scope.** `aud` answers "which API is this token for?", whereas `scope`/permissions answer "what may this token do at that API?". **Both** must be verified.

**Audience is also not necessarily the OAuth `client_id`.** Many systems use the client ID as the audience of an **ID Token** because an ID Token is meant for the OIDC client. For an **access token**, the RS needs the API's own identifier per its contract with the AS. Never accept an ID Token at an API merely because its `aud` equals the frontend client ID.

### 2.3. Issuer and Audience Form a Policy Pair

A system may have multiple trusted issuers and multiple valid audiences. A dangerous mistake is storing two independent lists:

```text
allowedIssuers   = {issuer-A, issuer-B}
allowedAudiences = {orders, payroll}
```

If **issuer-A may only issue tokens for Orders** and **issuer-B may only issue tokens for Payroll**, checking "issuer in list" and "audience in list" independently can mistakenly accept `(issuer-A, payroll)`.

A safer policy specifies **explicit pairs or mappings**:

| Trusted issuer | Permitted API/audience | Context |
| --- | --- | --- |
| `https://idp.example.com/realm/customers` | `https://api.example.com/orders` | Shopping customers |
| `https://idp.example.com/realm/staff` | `https://api.example.com/orders` | Staff managing orders |
| `https://idp.example.com/realm/staff` | `https://api.example.com/payroll` | Staff authorized for payroll |

These entries represent **AS trust policies**, not a conclusion that every user in those issuers holds permission. After issuer and audience succeed, the RS must still verify scopes, roles, record-level permissions, and business rules.

## 3. Chain of Trust from Token Issuance to Usage

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant O as Orders Resource Server
    participant P as Payments Resource Server
    C->>A: Request token for audience Orders
    A->>A: Authenticate client/grant, issue scope for Orders
    A-->>C: Access token: iss=AS, aud=Orders
    C->>O: Authorization: Bearer access-token
    O->>O: Verify signature/introspection, iss, aud, exp, scope
    O-->>C: 200 if authorized
    C->>P: Send same token to Payments
    P->>P: Signature and iss match, but aud is wrong
    P-->>C: 401 invalid_token
```

An RS receiving a bearer token should perform these steps at the trust boundary:

1. **Receive the token over a supported channel:** typically `Authorization: Bearer ...` over HTTPS; avoid tokens in query strings because URLs leak into logs and browser history.
2. **Determine the API policy:** which issuer and audience the endpoint or service requires; never let the token dictate the RS's trust policy.
3. **Verify the token:** for JWTs, verify signature, algorithm, and keys from a trusted AS; for opaque tokens, perform introspection via a trusted endpoint.
4. **Match `iss`:** must equal an allowed issuer under the policy for this resource.
5. **Match `aud`:** must contain the audience defined for that API.
6. **Check timestamps and token type:** `exp`, `nbf`, and other profile conditions; accept only appropriate access tokens and avoid accepting ID Tokens or refresh tokens.
7. **Check permissions:** `scope`/authorities, subject, client identity, tenant, and permissions on individual records or operations.
8. **Check additional sender constraints if present:** DPoP/mTLS proofs must match the bound key or certificate; then apply rate limits and business-level replay defenses.
9. **Return appropriate errors and log safely:** never log raw tokens or leak keys or sensitive contents.

For invalid tokens, the RS must **fail closed**: never fall back to a "default issuer," skip audience checks when the claim is absent, or redirect to another API based on token contents.

## 4. JWT Access Tokens: A Valid Signature Alone Is Insufficient

A JWT consists of a header, payload, and signature. For example, a JWT access token header under the RFC 9068 profile might look like:

```json
{
  "alg": "RS256",
  "kid": "prod-key-2026-01",
  "typ": "at+jwt"
}
```

The payload might contain:

```json
{
  "iss": "https://identity.example.com/realms/production",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "web-client",
  "scope": "orders:read",
  "iat": 1893455400,
  "exp": 1893456000,
  "jti": "example-unique-token-id"
}
```

Note that this is **explanatory JSON data**, not a signed JWT string. Representing `aud` as a string remains valid under the JWT model when the profile/AS uses that representation.

### 4.1. Signatures Must Be Verified Using a Pre-Established Trust Anchor

The RS configures trusted issuers and JWKS endpoints/metadata ahead of time. The JWT verifier picks keys by `kid` within the **trusted key set**, rather than fetching arbitrary keys from payload or header fields controlled by the sender.

Common mistakes include:

- Using the `alg` self-declared by the token without restricting allowed algorithms; accepting `none` or confusing symmetric and asymmetric keys.
- Fetching an arbitrary `jku`/`x5u` URL supplied in the JWT header without restriction, letting an attacker choose the key source.
- Reading `iss` from an **unverified** claim and automatically running discovery to trust any JWKS from that issuer.
- Checking only that the signature matches *some* key in the system without binding **which issuer owns that key**.
- Failing to validate `typ` when accepting a JWT Access Token profile that requires `at+jwt` or `application/at+jwt`, risking **cross-JWT confusion** with other JWT types.

With RFC 9068, the RS must enforce the profile's validation rules, including the format and `typ` of JWT access tokens. Do not rely on a simple `aud`-checking snippet to claim the library enforces all profile requirements. If your system uses JWT access tokens outside RFC 9068, specify token-type rules explicitly with the AS.

### 4.2. Each Check Blocks a Different Failure Class

| Condition | Token is rejected when | Why it is needed |
| --- | --- | --- |
| Signature, algorithm, key | Self-signed with an untrusted key, invalid signature, or disallowed algorithm | Blocks forged tokens |
| `iss` | Unknown issuer, wrong realm/tenant, or mismatched configured identifier | Blocks unauthorized issuers |
| `aud` | Token intended for another API or missing required audience | Blocks cross-Resource-Server token misuse |
| `exp`, `nbf` | Token is expired or not yet valid | Narrows usage window |
| Token type/profile | Confusing ID Tokens, other internal JWTs, or refresh tokens | Blocks cross-token confusion |
| `scope`/permission | Required permissions are missing | Blocks access beyond granted scope |
| Data-level authorization | User/token lacks permission for the specific order or resource | Blocks IDOR and business authorization flaws |
| `cnf` and proof (if present) | Sender-constrained token lacks matching key/certificate proof | Mitigates reuse of stolen tokens |

**`jti` does not automatically prevent bearer token replay.** When token or proof reuse detection is needed, the RS must implement appropriate stateful checks and time windows. DPoP proofs have their own `jti` with replay-prevention requirements under RFC 9449.

## 5. Opaque Access Tokens and Introspection

An opaque token is a string that the RS **should not decode to infer claims**. Typically, the RS queries the AS via **OAuth 2.0 Token Introspection** (RFC 7662) over an authenticated HTTPS connection with appropriate access rights.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Trusted Introspection Endpoint
    C->>R: Bearer opaque access token
    R->>A: POST /introspect with token + RS authentication
    A-->>R: active, aud, iss, exp, scope, sub, ...
    R->>R: Verify active, AS source, aud/iss per contract, expiry, scope
    R-->>C: Allow or deny
```

Example introspection response **containing fields the AS has committed to return**:

```json
{
  "active": true,
  "iss": "https://identity.example.com/realms/production",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "web-client",
  "scope": "orders:read",
  "token_type": "Bearer",
  "exp": 1893456000
}
```

**Two practical points:**

1. `active: true` is meaningful only when the response comes from a **trusted introspection endpoint**, over TLS, with proper RS authentication. Never accept an "introspection" JSON payload sent by the client itself.
2. In RFC 7662, attributes such as `iss` and `aud` are **protocol-optional**. If your application requires audience binding, the AS and RS must agree on a contract so the RS can verify audience—or use another **reliable, unambiguous** resource-binding mechanism. Never assume "no `aud` means the token works for every API."

With multiple AS instances, the **introspection endpoint is preconfigured per trust domain**; never guess a URL from strings inside an opaque token. An `active: false` result or introspection error/timeout must be rejected per policy rather than "temporarily letting it through" for availability.

**Introspection caching:** short-lived caches can reduce latency, but delay when token revocation takes effect during the cache lifetime. Bound caches by expiration, trust domain, and security policy; never cache tokens or sensitive responses in insecure stores.

## 6. Designing a Spring Security Resource Server

In Spring Security, configuring OAuth2 Resource Server with JWT usually checks signatures, timestamps, and basic decoder rules automatically; **the API's specific audience must be configured explicitly** per your contract with the AS.

The following example uses Spring Security 6+ on Spring Boot 3.x with one issuer, one trusted JWKS URI, and one audience for Orders API. URLs are illustrative only:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersResourceServerSecurity {

    private static final String EXPECTED_ISSUER =
        "https://identity.example.com/realms/production";

    private static final String EXPECTED_AUDIENCE =
        "https://api.example.com/orders";

    private static final String TRUSTED_JWKS_URI =
        "https://identity.example.com/realms/production/keys";

    @Bean
    JwtDecoder jwtDecoder() {
        // Fixed JWK set retrieved from trusted AS configuration.
        // Never take key URIs from JWT headers or request parameters.
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(TRUSTED_JWKS_URI)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(EXPECTED_AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Access token has wrong audience", null
                    )
                );

        // createDefaultWithIssuer preserves default checks such as
        // exp/nbf timing and requiring the trusted issuer.
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(EXPECTED_ISSUER),
            audienceValidator
        ));
        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        );
        http.oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

This example focuses on **issuer + audience**, not a complete production policy. For real deployments:

- Supply issuer, audience, and JWKS URI from vetted configuration rather than hard-coding them as shown. Often, issuer metadata/discovery for a trusted issuer is preferred to resolve the JWKS URI.
- `SignatureAlgorithm.RS256` must match the agreed allowed algorithm; never enable algorithms dynamically from token headers.
- If the AS uses **RFC 9068 JWT access tokens**, add or confirm profile checks such as `typ=at+jwt`, mandatory claims, and distinguishing access tokens from ID Tokens; verify exact behavior for your library version.
- The `SCOPE_orders:read` authority in Spring usually derives from `scope`/`scp` via the default converter; verify your project's converter configuration. Remaining endpoints in the snippet only require `authenticated`: add per-action permissions before production.
- For APIs **only** accepting Bearer headers and not cookie authentication, CSRF configuration may differ from session-based web apps; never disable CSRF globally if cookie endpoints exist.
- Routing across multiple APIs or issuers requires separate validators/policies, not a single global `EXPECTED_AUDIENCE`.

### 6.1. Configuration via Application Properties

In a single-issuer application, Spring Boot supports configuring the issuer and JWKS URI to set up the decoder:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/realms/production
          jwk-set-uri: https://identity.example.com/realms/production/keys
```

This configuration helps verify the issuer and keys per framework behavior, **and you must not assume the RS automatically checks your application's specific audience**. Add an audience validator or compatible audience configuration property for your Spring Boot/Security version.

If your project defines a custom `@Bean JwtDecoder` like the earlier snippet, that bean may override Boot's auto-configured decoder. Avoid defining conflicting issuer/JWKS settings in two places, which causes deployment and operational confusion.

### 6.2. Behavior on Validation Failure

For invalid Bearer tokens (bad `iss`, `aud`, signature, expiry, etc.), the RS typically returns **401 Unauthorized** with `WWW-Authenticate: Bearer` per RFC 6750. For valid tokens with **insufficient scope/permissions**, return **403 Forbidden** per HTTP/OAuth policy.

Conceptual example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Never return raw JWTs, unverified claims, internal JWKS details, or stack traces in responses; log the failure reason minimally with a request ID.

## 7. Multi-Issuer and Multi-Tenant: Explicit Policy Required

An API may serve multiple organizations/tenants, accepting tokens from different issuers. This is where flawed `iss` checks easily introduce vulnerabilities:

- Different issuers can assign **the same `sub` value**. Never identify users globally by `sub` alone; use `(iss, sub)` within a trust domain.
- Two issuers might grant the same scope name `orders:read` with different permission semantics. The RS must bind issuer, tenant, audience, and roles into the authorization context.
- An issuer trusted for system A is not automatically authorized to issue tokens for system B.
- Never select an issuer's JWKS from an unverified `iss` claim **if that issuer is not in a preconfigured allowlist**; an attacker could spin up their own issuer, sign tokens, and point to their own JWKS.

Policy model:

```text
When receiving a JWT:
  - Read "iss" solely to pick a configuration from a static allowlist
    (the unverified value is NOT trusted)
  - Registered issuer not found → REJECT
  - Select the preconfigured decoder/JWKS for that exact issuer
  - Verify signature, algorithm, exp/nbf, and exact iss
  - Check aud matches this API + allowed issuer → audience mapping
  - Enforce scopes, tenant, data permissions, and business rules
```

A library supporting **multi-tenancy** may provide an issuer resolver backed by a trusted issuer list. Configure both the allowlist and **the exact decoder per issuer**; every issuer-selection path must reject unknown issuers. For opaque tokens, the mapping to an introspection endpoint must likewise come from trusted configuration, never controlled arbitrarily by the token.

### 7.1. Example Bug from Two Independent Allowlists

Suppose:

```text
issuer-A is allowed to issue tokens for orders-api
issuer-B is allowed to issue tokens for payroll-api
```

And the RS checks:

```java
// WRONG when only specific issuer–audience pairs are permitted:
if (allowedIssuers.contains(iss) &&
    allowedAudiences.contains(aud)) {
    allow();
}
```

A token from issuer-A carrying audience `payroll` passes both checks if both A and `payroll` sit in independent sets. Fix this with a **policy mapping** `issuer → set of audiences that issuer may grant for this specific RS`, followed by tenant/resource-level authorization.

## 8. Audience Across Multiple Services and Least Privilege

In microservices architectures, there are often an API Gateway, Orders API, Inventory API, and Payments API. Having all of them accept a shared audience such as `internal-api` widens the blast radius if a single access token is stolen.

Architectural options:

| Pattern | Advantage | Trade-off |
| --- | --- | --- |
| Distinct audience per service | Limits cross-service token misuse | Requires AS support for resource indicators/token exchange and per-RS configuration |
| Distinct audience for a cohesive API group sharing a trust boundary | Simpler across closely related endpoints | Token can be presented to multiple RSs in the group; requires tight scope and permission limits |
| Organization-wide shared audience | Easy initially | Large replay/token-substitution surface; avoid across distinct trust boundaries |
| Token exchange / on-behalf-of with target audience | Service A obtains a token specifically for service B with narrowed permissions | Requires AS support, actor/delegation controls, and token lifecycle management |

**OAuth 2.0 Resource Indicators (RFC 8707)** allow a client to specify the target resource via the `resource` parameter when supported by the AS. The AS decides the appropriate audience and granted scopes; clients **must never alter a token's `aud`**. When a service calls a downstream API, avoid blindly forwarding browser tokens everywhere; consider token exchange or tokens issued specifically for that target resource.

Even when `aud` permits access to an API, `scope` and fine-grained permissions must still be enforced by the RS. For instance, a token for Orders API with scope `orders:read` must never be allowed to delete orders or read another user's orders.

## 9. Distinguishing Access Tokens and ID Tokens During Audience Validation

A very common configuration mistake is mistaking an ID Token for an access token.

### ID Token

- Issued by an OP for an **OIDC client/RP** to verify the authentication result.
- `aud` usually contains the RP's **`client_id`**.
- The client must verify signature, `iss`, `aud`, `exp`, and `nonce` if sent; additional checks like `azp` depend on profile and scenario.
- **Never use an ID Token as authorization proof to call an API** merely because its signature is valid.

### Access Token

- Issued by an AS for a client to access a **Resource Server**.
- `aud` must match the API/resource receiving the token per issuance rules.
- The RS verifies signature/introspection, `iss`, `aud`, timestamps, permissions, and required token type/profile.
- A token may be JWT or opaque, bearer or sender-constrained.

Suppose an API mistakenly validates `aud = web-client` (the frontend's client ID) because someone copied an ID Token validator. Then an ID Token issued to the frontend passes the API's audience check if the API does not validate token type. This is a form of **cross-JWT confusion** that must be prevented by configuring **API-specific audiences** and validating token type/profile.

## 10. Testing and Attack/Defense Scenarios

| Scenario | Issuer | Audience | Other factors | Expected |
| --- | --- | --- | --- | --- |
| Valid token for Orders API | Valid | Contains Orders | Signature/expiry/permissions valid | Allow intended action |
| Validly signed JWT from a different tenant's issuer | Wrong | Orders | Unexpired | **401**, reject |
| JWT from an attacker-hosted issuer claiming Orders audience | Untrusted | Orders | Self-signed by attacker | **401**, never fetch unknown JWKS |
| JWT issued for Payments API sent to Orders | Valid | Payments | Scope looks sufficient | **401**, reject due to audience |
| Missing or empty `aud` when required by policy | Valid | Missing | Otherwise valid | **401**, reject |
| Matching string `aud` | Valid | Orders | Valid claims | Allow if supported by profile |
| Array `aud` containing Orders | Valid | Orders + other audience | Valid claims | Allow only when multi-audience aligns with AS/RS policy |
| Expired JWT or future `nbf` | Valid | Valid | Invalid timing | **401**, reject |
| JWT signed with disallowed algorithm | Matches payload | Valid | Untrusted signature/alg | **401**, reject |
| ID Token for `web-client` used as access token | Trusted OP | Client ID | Wrong token type | **401**, reject |
| Access token with right `iss`/`aud`, missing `orders:write` | Valid | Valid | Missing scope | **403**, do not perform update |
| Opaque introspection `active:false` | Trusted AS | Any | Token inactive | **401**, reject |
| Opaque token missing contract-required audience | Trusted AS | Missing | Active true | **401** or equivalent fail-closed policy |
| Disallowed issuer–audience pair even when each is in a separate allowlist | In list | In list | Pair disallowed | **401**, reject |
| PoP token presented without valid DPoP/mTLS proof | Valid | Valid | Invalid sender constraint | **401**, reject |
| Token with valid `iss`/`aud`/`scope` but user doesn't own the order | Valid | Valid | Wrong data permission | **403** or 404 per anti-enumeration design |

### 10.1. Spring Security Integration Testing

In Spring Security projects, use test tokens with controlled claims to verify that the **audience validator** actually runs; do not test only JWT parsing. Include test groups for:

1. **Issuer failure:** signature may validate against JWKS, but `iss` does not match the application's configured issuer.
2. **Audience failure:** take a token from the trusted AS and change `aud` to another API; confirm the RS returns 401.
3. **Subject and scope:** right `iss`/`aud` but missing permission must be blocked on sensitive endpoints.
4. **Multi-tenant:** a token from tenant A's issuer cannot access tenant B's data even with the same `sub`.
5. **Key rotation:** a JWT signed with a new key published by the trusted AS is accepted after JWKS refresh; unknown keys are rejected without fetching JWKS outside the trust domain.
6. **Introspection:** `active:false`, missing required `aud`, timeouts, and stale caches all fail closed according to policy.

In unit tests, you don't need a real signed JWT just to test an `OAuth2TokenValidator<Jwt>`. However, to verify **end-to-end integration**, ensure the decoder actually wires the new validator and request policies do not bypass it.

### 10.2. Example Standalone Validator Test

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

// Unit test example for the validator only; does not exercise signature verification.
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("https://api.example.com/orders")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "aud mismatch", null));

// Wrong aud case:
Jwt tokenForPayments = Jwt.withTokenValue("test-only")
    .header("alg", "RS256")
    .claim("aud", "https://api.example.com/payments")
    .build();

assertTrue(audienceValidator.validate(tokenForPayments).hasErrors());
```

This example uses JUnit `assertTrue(...)` so it does not depend on Java assertions being enabled. OAuth2/JWT classes must be imported from Spring Security per project setup. This tests only the audience validator; it does not assert that the synthetic JWT has a valid signature and does not replace integration tests running through the real decoder.

## 11. Monitoring, Logging, and Safe Responses

Never write raw JWTs, opaque tokens, or signature payloads into logs, because logs can become a distribution vector for bearer tokens.

Minimum audit fields:

- Timestamp, request ID/correlation ID, API, and endpoint.
- Validation outcome: `invalid_signature`, `invalid_issuer`, `invalid_audience`, `expired_token`, `introspection_inactive`, `insufficient_scope`.
- **Verified** issuer and expected audience; if logging an unverified issuer is necessary, mark it clearly as untrusted data and sanitize/encode it to prevent log injection.
- Client ID or subject only after the token has been verified and in line with data minimization.
- JWKS fetch incidents, introspection timeouts, and key-rotation diagnostics without tokens or secrets.

Example:

```text
WARN auth.failure request_id=cb18d9 api=orders
     reason=invalid_audience expected_aud=https://api.example.com/orders
WARN auth.failure request_id=cb18da api=orders
     reason=invalid_issuer issuer_status=untrusted
```

Never "fall back to allowing" when the JWKS endpoint is unavailable. Maintain trusted key caching, lifetimes, and sound key-rotation management; when a token cannot be verified, the RS must deny the request in fail-closed mode.

## 12. Common Design Mistakes

1. **Checking only the JWT signature:** a token from the right AS issued for another API can still be accepted if `aud` is skipped.
2. **Checking only `aud` without checking `iss`:** a rogue issuer can self-sign tokens carrying your API's audience.
3. **Using `client_id` as the RS audience:** easily misaccepts ID Tokens or client tokens not intended for the API.
4. **Checking issuer by prefix/hostname:** risks accepting wrong realms, tenants, or lookalike URLs.
5. **Trusting `iss` to fetch JWKS dynamically from the internet:** turns unverified input into a trust decision and expands SSRF/key-substitution attack surface.
6. **Allowing JWT headers to specify arbitrary `jku`/`x5u`:** loads attacker-controlled keys.
7. **Substituting scope for audience:** identically named scopes across multiple APIs do not ensure a token belongs to the current resource.
8. **Declaring independent issuer and audience allowlists:** omits per-tenant/resource issuer–audience pair constraints.
9. **Skipping `aud` when introspection omits the claim:** allows opaque tokens to be used across APIs.
10. **Accepting an ID Token because it is a valid JWT:** wrong target and intended purpose.
11. **Accepting every JWT algorithm suggested by the token:** misses algorithm allowlists and token-type checks.
12. **Treating issuer/audience validation as sufficient authorization:** scopes, permissions, resource ownership, and sender-constraint checks (if bound) are still required.

## 13. Self-Check Questions

**Question 1.** Orders API receives a token with `iss=https://identity.example.com/realms/production`, `aud=https://api.example.com/payments`, valid signature, and valid `exp`. Allow or deny? Why?

**Question 2.** Two issuers are in the trusted list. One is allowed to issue only for Orders, and the other only for Payroll. Why can checking two independent allowlists fail?

**Question 3.** An API receives an ID Token with `aud=web-client` and the right user `sub`, while the API expects audience `https://api.example.com/orders`. May the ID Token be used to authorize reading orders?

**Question 4.** An RS receives an opaque token. The introspection endpoint returns `active:true` without `aud`. What must be specified in the AS–RS contract before deciding to accept it?

**Question 5.** A client calls Orders API and Payments API. Should it receive one shared-audience token or audience-specific tokens? Consider replay surface, scope, resource indicators, and token exchange support.

**Question 6.** When the AS rotates signing keys, why must the RS update JWKS from a **trusted issuer** rather than using the JWT's `kid` to fetch keys from an arbitrary URL?

## 14. Takeaways

- `iss` identifies the **issuer**; `aud` identifies the **intended recipient**. **Both must accompany** signature or introspection verification, timestamp checks, and token-type policies.
- A JWT with a valid signature **must still be rejected** if its issuer is wrong or its audience does not contain the current API's identifier.
- **Access tokens** can be JWT or opaque. JWTs need a trust anchor/JWKS and claim validation; opaque tokens need introspection from a trusted AS with an explicit audience contract.
- Never use an **ID Token** as an access token or substitute a frontend client ID for an API's `aud`.
- Multi-issuer/multi-tenant designs require **`issuer → audience/resource` mappings**, tenant verification, and issuer-qualified subject identifiers—not just two independent allowlists.
- `aud` determines **which API**, `scope`/permissions determine **what actions**, and business authorization determines **which records**.
- Limit token lifetimes and permissions, manage JWKS/key rotation, keep tokens out of URLs and logs, and verify DPoP/mTLS bindings for sender-constrained tokens to mitigate replay.

**Reference standards:** JSON Web Token (RFC 7519); JSON Web Token Best Current Practices (RFC 8725); OAuth 2.0 (RFC 6749); OAuth 2.0 Bearer Token Usage (RFC 6750); OAuth 2.0 Token Introspection (RFC 7662); OAuth 2.0 Resource Indicators (RFC 8707); JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); OAuth 2.0 Security Best Current Practice (RFC 9700); OpenID Connect Core 1.0; Spring Security — OAuth2 Resource Server JWT and Opaque Token documentation.
