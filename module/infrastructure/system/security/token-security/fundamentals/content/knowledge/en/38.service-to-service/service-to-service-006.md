# Audience per Downstream Service

## 1. The Problem: One Token Crossing Multiple Services

In a microservices architecture, a single request often passes through multiple hops: `api-gateway` receives the request, `order-api` processes the order, `payment-api` handles payment, and `notification-api` sends notifications. Each hop has a different **Resource Server** (API receiving tokens). Even if services reside in the same cluster, never assume a token used for the first service can be used at every downstream service.

**Audience (`aud`)** indicates *which recipient/resource a token was issued to be used at*. For an OAuth 2.0 access token, the audience typically identifies the target API or Resource Server. An access token meant for `order-api` is not automatically valid at `payment-api`. Resource Servers validating audience prevents tokens from being used in the wrong place—also known as **token substitution** or a form of **confused deputy** when an intermediary service is tricked into misusing privileges.

Ordering system example:

- Trusted issuer: `https://auth.prod.example`.
- Order API audience: `urn:service:order-api`.
- Payment API audience: `urn:service:payment-api`.
- Notification API audience: `urn:service:notification-api`.

These identifiers are illustrative only. In practice, audience is determined by contract between the Authorization Server (AS) and Resource Server (RS); it can be a URI, URN, or another stable identifier, provided **token issuance and token verification use the exact same value**.

### Audience Differs from Issuer, Scope, and Identity

| Field | Answers the Question | Example | When to Check? |
|---|---|---|---|
| `iss` (issuer) | Who issued the token? | `https://auth.prod.example` | Every RS accepts only pre-configured trusted issuers |
| `aud` (audience) | Which API is the token meant for? | `urn:service:payment-api` | Every RS must verify the token is intended for itself |
| `scope` / `scp` | Which operations was the client granted? | `payments.create` | When checking endpoint access permissions |
| `sub` (subject) | Who is the subject represented by the token? | `order-worker-prod` | When enforcing subject-based policies |
| `client_id` / `azp` (per profile) | Which client requested or received the token? | `order-worker-prod` | When policies need to restrict the calling client |
| `exp`, `nbf` | Is the token currently within its time validity? | Unix timestamps | On every token validation |
| `cnf` (if present) | Which key/certificate is the token bound to? | DPoP key or mTLS certificate | When the RS validates sender-constrained tokens |

**Scope cannot replace audience.** A token with `payments.create` but `aud=urn:service:order-api` still must not be accepted to call Payment API. Conversely, a token with the right audience but lacking `payments.create` must also be rejected for payment creation. Likewise, a valid signature is insufficient: if the issuer is not in the API's trusted list or the token is expired, the API must reject it.

## 2. Per-Hop Audience Issuance and Verification Flow

Suppose `order-api` needs to call `payment-api`, and then `notification-api`. Tokens should be issued according to the intended destination of each hop:

```mermaid
sequenceDiagram
    actor U as User
    participant G as api-gateway
    participant O as order-api
    participant AS as Authorization Server
    participant P as payment-api
    participant N as notification-api

    U->>G: Place order request
    G->>O: Access token with aud=order-api
    O->>O: Verify iss, aud, exp, scope
    O->>AS: Authenticate client / request token for payment-api
    AS-->>O: T_payment (aud=payment-api)
    O->>P: POST /payments + T_payment
    P->>P: Verify aud=payment-api and payments.create permission
    P-->>O: Payment result
    O->>AS: Request token for notification-api
    AS-->>O: T_notify (aud=notification-api)
    O->>N: POST /notifications + T_notify
    N->>N: Verify aud=notification-api and notifications.send permission
    N-->>O: Notification result
```

In this diagram, `order-api` acts **under its own service identity** when requesting downstream tokens. If business logic requires preserving user authorization, token acquisition follows *token exchange/on-behalf-of* or an equivalent delegation mechanism supported by the AS (see Section 5).

| Call Hop | Required Token | Token That Must Be Rejected |
|---|---|---|
| Gateway -> Order API | `aud=urn:service:order-api`, sufficient permissions to create order | Token issued only for `payment-api` |
| Order API -> Payment API | `aud=urn:service:payment-api`, scope `payments.create` | Token issued for `order-api` even if it has payment scope |
| Order API -> Notification API | `aud=urn:service:notification-api`, scope `notifications.send` | Token issued for `payment-api` |
| Staging -> Production | Valid token/issuer/audience per **production** policy | Token valid only for the staging environment |

Note that **a single service can be both a Resource Server and an OAuth client**: `order-api` validates inbound tokens at its own endpoints, then independently requests and uses appropriate access tokens when calling `payment-api`. These two roles have separate trust boundaries.

## 3. Where Does Audience Appear in an Access Token?

In a JWT access token, `aud` is a token claim. Example token issued to call Payment API:

```json
{
  "iss": "https://auth.prod.example",
  "sub": "order-worker-prod",
  "client_id": "order-worker-prod",
  "aud": "urn:service:payment-api",
  "scope": "payments.create",
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400300,
  "jti": "7a1b2c3d"
}
```

This is an **illustrative payload**, not a complete JWT or a valid token for actual use; signature and issuance rules are outside this example. Claim names, `sub` semantics, `scope` representation, and the actual access token profile are agreed between AS and RS. Never assume `sub` necessarily equals `client_id`.

Per RFC 7519, `aud` can be represented as a **string** or an **array of strings**. Both examples below must be handled if permitted by the token profile:

```json
{ "aud": "urn:service:payment-api" }
```

```json
{ "aud": ["urn:service:payment-api", "urn:service:fraud-api"] }
```

Each Resource Server only checks that its own audience **is present in the audience list signed/verified by the AS**, and enforces its own policies. A valid multi-audience JWT does not mean a service is authorized to call every endpoint across all those APIs.

With an **opaque access token**, the Resource Server cannot read `aud` from the token string itself. It usually must call OAuth 2.0 Token Introspection (RFC 7662) using its own credentials, receive metadata such as `active`, `aud`, `scope`, `client_id`, `exp`, and then apply the same audience validation policy. Exact fields returned by the introspection endpoint depend on the AS and configuration; without verified proof that the token is intended for the current API, never guess audience from string formatting.

### Audience Must Be an Exact Identifier

Never accept matching patterns such as:

- `aud.contains("payment")` or substring matching.
- Prefix matching `https://api.company` and treating all APIs under that domain as equivalent.
- Automatically deriving audience from HTTP `Host` or a client-modifiable header.
- Skipping validation when `aud` is missing or has the wrong data type.
- Accepting tokens from any environment just because service names in URIs match.

If deployments span multiple domains, API versions, or regions, standardize stable **resource identifiers** per system policy. Audience does not have to equal the physical request URL. For example, `https://payments.internal.svc.cluster.local`, `https://payment-api.example`, and `urn:service:payment-api` must not be treated as the same audience simply because they point to the same application, unless AS/RS explicitly configure them as permitted identifiers.

## 4. How to Request a Token for the Right Downstream

### 4.1. Client Credentials for Independent Service Actions

When `order-worker-prod` initiates a payment for its own service task, it can use the OAuth 2.0 **Client Credentials Grant**. The client authenticates with the AS and requests permissions permitted by the AS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.prod.example
Authorization: Basic <credentials-redacted>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments.create&resource=urn%3Aservice%3Apayment-api
```

In this example, `resource` is a **Resource Indicator** per RFC 8707, allowing the client to declare the target API. The AS must still authenticate the client, check whether it may request `payments.create` for Payment API, and issue a token with the appropriate audience per its policy.

**Not every Authorization Server supports the `resource` parameter.** Some systems configure audience on the client registration, API permissions, or a provider-specific parameter. Implementers must follow the specific AS contract; never assume sending `audience` in the request is a universal OAuth 2.0 standard.

Illustrative response:

```json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "payments.create"
}
```

The response may omit `aud`: verify the token was issued for the right audience via the AS contract, validated claims, or introspection. `token_type` specifies how to present the token when calling the API; for bearer tokens, the service typically sends:

```http
POST /payments HTTP/1.1
Host: payment-api.internal
Authorization: Bearer <access-token-for-payment-api>
Content-Type: application/json

{ "orderId": "order-123", "amount": 100000, "currency": "VND" }
```

Never embed tokens in query parameters, URLs, logs, error bodies, or events. Tokens must be protected while held in memory or caches and issued with short lifetimes suited to system requirements.

### 4.2. Do Multiple Downstreams Require Multiple Tokens?

**By default, issue one token per target Resource Server** when permission requirements or trust boundaries differ. A token for Payment API carries audience `urn:service:payment-api` and scope `payments.create`; a token for Notification API carries audience `urn:service:notification-api` and scope `notifications.send`.

A **multi-audience** token can still be an intentional design when the AS allows it and the RSs agree on policy. However, evaluate the trade-offs:
 
| Approach | Advantages | Trade-offs |
|---|---|---|
| One token/audience per API | Easy to limit blast radius if leaked; clear auditing and policies | Client must manage/cache multiple tokens |
| One token containing multiple audiences | Reduces token requests in certain specialized flows | One leaked token can be used across multiple APIs; harder to constrain permissions and revoke separately |
| Audience representing an API group | Simplifies identification within a unified trust domain | Must prove all APIs share the same security domain and appropriate policies |

Do not use wildcards like `aud=*` or an “all-services” audience just to avoid requesting downstream tokens. For sensitive APIs like payments, dedicated audience identifiers are typically easier to control.

### 4.3. Caching and Renewing Tokens by Audience

To avoid using the wrong token, clients should cache under at least the following logical key:

```text
(issuer, client_identity, target_audience/resource, scopes, auth_context)
```

`auth_context` includes necessary constraints if any—such as user identity in delegation flows, tenant, bound certificate/key, or grant type. When switching audience from Payment API to Notification API, fetch the matching token and store it under a separate cache entry.

Only reuse a token when sufficient remaining lifetime exists and system policy permits; handle clock skew within bounds and avoid concurrent requests requesting duplicate tokens simultaneously. With Client Credentials, clients normally re-authenticate to obtain a new access token instead of relying on refresh tokens.

## 5. Downstream on Behalf of a User: Never Forward Tokens Arbitrarily

Distinguish two scenarios:

1. **Pure service-to-service:** `order-api` has independent authority to call `payment-api` for a backend task. The token for Payment API represents the machine identity/caller's permissions, typically via Client Credentials.
2. **Action on behalf of a user:** `order-api` needs to perform an operation whose outcome also depends on the end user's permissions. The token for Payment API must represent the appropriate authorization context; simply using machine identity permissions could create a privilege escalation vulnerability.

Suppose a user calls `order-api` with a token containing `aud=urn:service:order-api`. `order-api` **must not forward that same token** to `payment-api` expecting Payment API to ignore the audience mismatch. Even if the token contains the `payments.create` scope, the audience is still wrong.

One approach when supported by the AS is **OAuth 2.0 Token Exchange** (RFC 8693). `order-api` authenticates with the AS, submits the original proof/token, and requests a new access token intended for Payment API:

```http
POST /oauth2/token HTTP/1.1
Host: auth.prod.example
Authorization: Basic <credentials-redacted>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=%3Credacted-existing-access-token%3E&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=urn%3Aservice%3Apayment-api&scope=payments.create
```

The AS must evaluate exchange eligibility and constrain the resulting token by source token, intermediary client, target API, scope, and user policy. Depending on policy, the new token may represent **delegation** (authorization including actor) or **impersonation** (acting under the subject's identity). RFC 8693 defines the token exchange mechanism but **does not guarantee** a specific authorization model or that every implementation supports token exchange.

If the AS does not yet support token exchange, design another trustworthy mechanism to propagate user context. Never trust `X-User-Id`, `X-Roles`, or claims self-constructed by external clients solely because they travel over an internal network. If a gateway or intermediary service issues a new assertion, that assertion must have an explicit issuer, audience, lifetime, signature/channel proof, and clear authorization policy.

**OpenID Connect ID tokens do not replace access tokens:** ID tokens typically have the OIDC client as their audience and communicate an authentication event, not authorization to call Payment API. Even if the payload contains `sub` or `email`, Resource Servers must never accept it as an access token.

## 6. Where Must the Resource Server Validate Audience?

In a `gateway -> order-api -> payment-api` call path, validation at the gateway is useful but **not enough**. `order-api` must validate tokens meant for it; `payment-api` must validate tokens sent to itself. This rule matters because services can be called directly, via jobs/queues, or over network paths bypassing the gateway.

### Recommended Verification Flow

1. Extract the access token from the agreed location and scheme, typically `Authorization: Bearer ...` over HTTPS.
2. Verify the pre-registered origin/issuer. For JWTs: verify the signature using trusted AS keys and restrict allowed algorithms; for opaque tokens: call introspection over a secure, authenticated channel.
3. Check the token type against the active profile, avoiding accepting ID tokens, refresh tokens, or JWTs meant for other purposes as access tokens.
4. Check `exp`, `nbf`, `iat` per policy, permitting only a small, well-defined clock skew.
5. **Mandate exact audience matching** confirming inclusion of the current API's resource identifier.
6. Check `scope`/`scp`, allowed client/identity, tenant, and permissions on the specific resource.
7. If the access token is sender-constrained (mTLS/DPoP), verify the current request's proof and correlate it with the `cnf` claim in the token.
8. Only after all required checks succeed may business logic proceed.

`401 Unauthorized` is typically used for missing, expired, or invalid tokens; `403 Forbidden` is used when the token is valid but lacks sufficient permissions. Never expose raw tokens, secrets, or sensitive details in error messages.

### Concrete Example: Spring Security Resource Server Configuration

Suppose Payment API uses Spring Boot/Spring Security in JWT Resource Server mode. Configuring `issuer-uri` sets up the issuer and library-level JWT checks, yet **you must ensure audience is validated** according to your Spring Security version/configuration.

The example below creates a `JwtDecoder` with an explicit set of validators. This Java snippet omits `package` and `import` statements; replace URIs with your deployment's actual values:

```java
@Configuration
@EnableMethodSecurity
public class PaymentApiSecurity {

    private static final String ISSUER =
        "https://auth.prod.example";
    private static final String JWKS =
        "https://auth.prod.example/.well-known/jwks.json";
    private static final String AUDIENCE =
        "urn:service:payment-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS)
            .build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token is not intended for payment-api",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard,
                audience
            )
        );
        return decoder;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(
                oauth2 -> oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

Controllers can require scopes per operation:

```java
@RestController
public class PaymentController {

    @PreAuthorize("hasAuthority('SCOPE_payments.create')")
    @PostMapping("/payments")
    public ResponseEntity<Void> create(
            @RequestBody CreatePaymentRequest request) {
        // Check business permissions, customer, transaction,
        // amount limits, and idempotency in the application layer.
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
```

These examples illustrate the authentication and authorization path; dependencies/imports, JWKS endpoint choice, CSRF/session handling, claim converters, token type checks, and production policies must be completed for your project version. `JwtValidators.createDefaultWithIssuer` handles standard checks per Spring Security and the issuer; the custom validator adds the Payment API audience requirement. Spring Security typically maps `scope` to `SCOPE_...` authorities, but adjustments are needed if the AS emits a `scp` claim or another format.

**Do not do this:** using only `.authenticated()` or verifying only the RSA signature and assuming every JWT from the AS is allowed to call Payment API. A valid signature proves the token was not tampered with (under the trusted key), while audience proves the token was issued for the right API.

### When Multiple Issuers or Valid Audiences Exist

Sometimes an API is allowed to accept tokens from multiple tenants or environments. This requires an explicit policy, for example:

```text
allowed_issuers:
  - https://auth.prod.example/tenant-a
  - https://auth.prod.example/tenant-b
expected_audience:
  - urn:service:payment-api
issuer_to_allowed_keys:
  tenant-a: JWKS-A
  tenant-b: JWKS-B
```

The snippet above is an illustrative model, **not** built-in Spring Security configuration. Each issuer must have its own keys/metadata and verification rules. If an issuer is only authorized for a specific tenant, tenant checks must also match. Never accept a token simply because one of several arbitrary JWKS URLs can verify its signature, or merely because its `aud` claim matches.

When multiple audience aliases must be allowed during a transition, list explicit **exact-match values** supported by the AS with a clear transition deadline. Never use `startsWith`, overly broad regexes, or extract allowed audiences from unverified token data.

## 7. Misconceptions That Commonly Cause Security Bugs

### 7.1. “Internal Traffic Doesn't Need Audience”

Internal networks can be reached via SSRF, compromised services, or routing misconfigurations. If a token intended for one API is accepted by every service, incident blast radius expands. mTLS authenticates channels/connections, yet **does not replace** access token audience and business permissions.

### 7.2. “Same Issuer and Same Public Key Is Enough”

An AS often signs tokens for many APIs using the same key set. A JWT signed by the AS may have a completely valid signature yet be issued for `notification-api`. Payment API must reject it based on `aud`.

### 7.3. “Having the Scope Is Enough”

Scope indicates granted permissions, whereas audience restricts where the token may be used. `payments.create` could appear in a token meant for an intermediary API or in a grant with a different context. Never skip audience checks just because the scope name contains `payments`.

### 7.4. “Just Forward the Original Token to Every Service”

Forwarding a narrowly scoped-audience token to another API causes failures or pressures downstream teams to disable audience checks. Instead of relaxing validation, issue target-specific tokens or use token exchange under a trusted policy.

### 7.5. “JWT Is a Secret So Receivers Can't Read It”

A signed JWT payload is typically Base64URL-encoded and readable. Do not put unnecessary sensitive data into tokens; never log tokens or pass them in query strings. Audience is only meaningful as a claim after the token has been fully validated.

### 7.6. “Opaque Tokens Don't Need Audience Validation”

Opaque tokens hide data structure, yet do not eliminate the need to verify the target resource. The Resource Server must check introspection results or use an equivalent internal mechanism that enforces audience per the AS contract.

### 7.7. “A Multi-Audience Token Is Always Wrong”

JWTs allow multiple audiences; it is not inherently an error. The question is whether the AS is authorized to issue tokens for multiple RSs, and whether each RS properly validates audience, scope, client, and business permissions. Multi-audience design should be a deliberate, controlled decision.

## 8. Designing for Production Systems

### 8.1. Assigning Resource Identifiers via Clear Contracts

A pattern that can be applied:

| Environment | Service | Audience |
|---|---|---|
| Production | `order-api` | `urn:prod:service:order-api` |
| Production | `payment-api` | `urn:prod:service:payment-api` |
| Staging | `order-api` | `urn:staging:service:order-api` |
| Staging | `payment-api` | `urn:staging:service:payment-api` |

Systems can separate environments via issuers, client identities, or other trust policies; embedding the environment in `aud` is not mandatory for every design. If reusing identical audiences across environments, you must verify that issuer/key/tenant controls and policies prevent staging tokens from being accepted in production. Distinct environment identifiers facilitate cross-checking, though they do not solve every risk on their own.

### 8.2. Restricting Client Identities and Permissions per Downstream

The AS should enforce an allowlist by **client -> resource -> scope** tuples:

| OAuth Client | Downstream Resource | Maximum Scopes |
|---|---|---|
| `order-worker-prod` | `payment-api` | `payments.create`, `payments.read-status` |
| `order-worker-prod` | `notification-api` | `notifications.send` |
| `report-worker-prod` | `payment-api` | `payments.read-status` |

Reject token requests for audiences or scopes outside the authorized list. At the RS, scope is only one layer: payment transactions still must verify order status, limits, amount validity, duplicate prevention, and corresponding rules.

### 8.3. Handling Stolen Tokens and Replay

A leaked **bearer token** can be replayed while still valid if the holder calls the right audience with sufficient permissions. A narrow audience reduces how many APIs are impacted, but does not prevent replay against the intended target API itself.

Combine:

- Short token TTLs and secure renewal/re-acquisition via strong client authentication.
- Redaction in logs, traces, proxies, and error reports; never store tokens in source code.
- Secret managers, rotating credentials, and workload identity federation where appropriate.
- **Sender-constrained tokens**, such as mTLS-bound tokens per RFC 8705 or DPoP per RFC 9449; APIs must verify the current proof and its link to the token.
- Revocation processes: appropriate introspection/denylists/TTLs, recognizing that disabling a client secret does not automatically revoke already-issued, unexpired JWTs.
- Monitoring normalized metadata fields such as issuer, client, audience, and denial outcomes; do not record raw token strings.

### 8.4. Gateways and Service Meshes

An API gateway can validate JWTs at the perimeter, yet cannot guarantee every internal call passes through it. In a service mesh, mTLS authenticates peers/workloads, while audience and scope define token targets and action permissions. An intermediary layer can enforce policies, but if an RS delegates validation to an intermediary, the trust contract, verified identity source, bypass paths, and failure modes must be explicitly designed.

Having mTLS does not automatically mean a JWT bearer token is certificate-bound. Only when bound token issuance and `cnf`/possession proof validation are properly implemented does a token become certificate-bound.

## 9. Testing Valid and Invalid Cases

Suppose Payment API expects:

```text
trusted issuer = https://auth.prod.example
expected audience = urn:service:payment-api
required scope for POST /payments = payments.create
allowed client = order-worker-prod
```

Minimum test matrix:

| Test Case | Expected Result | Reason |
|---|---|---|
| Properly signed JWT, valid issuer, `aud=payment-api`, valid scope and client | Allowed *if* business logic passes | Meets authentication and authorization requirements |
| Valid JWT but `aud=order-api` | 401 | Token is not intended for Payment API |
| JWT with `aud=["order-api", "payment-api"]` permitted by AS | Can authenticate, then check permissions | Audience contains target; multi-audience policy must be approved |
| JWT missing `aud` | 401 | No proof the token is intended for Payment API |
| JWT with `aud="urn:service:payment-api-extra"` | 401 | Prefix/substring matching must not be used |
| JWT with right audience but missing `payments.create` | 403 | Authenticated but lacks endpoint permission |
| JWT with right audience but blocked client | 403 or policy-based rejection | Client permissions are no longer valid |
| JWT with wrong issuer or invalid signature | 401 | No verified origin |
| Expired JWT or before `nbf` | 401 | Token not yet / no longer valid |
| Staging token calling production | 401/403 per policy | Environment boundary violation |
| Opaque token with introspection `active=false` | 401 | Token is inactive |
| Opaque token `active=true` with different audience | 401 | Token is not intended for current API |
| JWT with right audience but invalid mTLS/DPoP proof | 401 | Sender-constrained token fails sender proof |

Actual HTTP status codes must follow the authentication scheme and implementation error standard; the table uses `401` for token validation failures and `403` for authorization failures. If the issuer or introspection service is unavailable, never fall back to “allow all”; implement appropriate caching, timeouts, circuit breakers, and fail-closed behavior.

### Self-Check Exercises

**Scenario A.** `order-api` receives a JWT with a valid `iss`, `aud=urn:service:order-api`, and scope `payments.create`. Can it forward this JWT directly to Payment API?

**Answer:** No. `aud` does not contain Payment API's audience. `order-api` must obtain a downstream-specific token via the appropriate grant; if user context must be preserved, use permitted token exchange/delegation mechanisms.

**Scenario B.** Payment API currently accepts any JWT signed by the AS without checking `aud`. A token issued for Notification API leaks. What is the risk?

**Answer:** The token can be misused at Payment API if other authorization layers are also flawed or overly broad. Payment API must enforce exact audience matching alongside scope, client identity, and business permissions.

**Scenario C.** `order-worker-prod` caches a token with `aud=payment-api`, then reuses it to call `notification-api` because the token has not expired. Is this an expiration bug?

**Answer:** No. This is a token-selection/audience-caching bug. Caches must key by target resource and scope; Notification API rejects tokens with the wrong audience.

**Scenario D.** Payment API permits audience `urn:service:payment-api` and receives a token whose `aud` array contains both Payment and Fraud audiences. Should it accept?

**Answer:** Potentially yes, *if* the AS intentionally issued the token per policy, Payment API fully validates the token, Payment's audience is in the array, and all other permission checks pass. You must assess the risk of a multi-resource token rather than blindly accepting every multi-target audience.

## 10. Implementation Checklist

- Every downstream API has a clearly defined and managed audience/resource identifier.
- The AS only issues tokens for authorized client–resource–scope tuples.
- Clients request tokens per target API rather than forwarding inbound tokens to APIs with different audiences.
- Token caches key by issuer, client identity, audience/resource, scope, and required authorization context.
- Every RS validates issuer, signature/introspection, token type, lifetime, and **exact audience**.
- Scope, client identity, tenant, and object access permissions are checked in addition to audience.
- Opaque tokens are verified via introspection or a trusted mechanism providing audience metadata.
- When acting on behalf of users, the AS controls delegation/token exchange rather than bypassing audience checks.
- Production/staging boundaries and issuers/keys/tenants are verified as properly configured.
- Automated tests reject tokens missing/mismatching audience, missing scopes, unknown issuers, and revoked tokens.
- Anti-theft, replay, and token revocation mechanisms align consistently with each service's risk profile.

## References

- [RFC 7519 — JSON Web Token (JWT), `aud` section](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.3): definition of the audience claim and string/array representation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting access tokens for target resources.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims profile and JWT access token validation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, access permissions, and Client Credentials.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens for new contexts/resources.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and token state.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation requirements and preventing misuse.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449).
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).

**Key takeaway:** `aud` specifies **which downstream a token is intended for**. When crossing service hops, callers must hold tokens issued for the target resource; receiving services must independently validate audience and authorize actions. Checking issuer, signature, scope, or mTLS is important, yet cannot replace requiring the right audience.
