# Missing or Mismatched Audience

In token-based authentication and authorization, **audience** identifies **which recipient a token was issued for**. For an access token intended for an orders API, the intended recipient might be `orders-api`; a payments API `payments-api` **must not accept that token** merely because its signature is valid, the token is unexpired, and it carries a valid scope. Conversely, a token **lacking required audience information** leaves the API unable to determine whether the token was actually issued for it.

The guiding principle of this lesson is: **the resource server must verify that the token was issued for that exact resource server** according to the configured token contract. If audience is missing in a profile that requires audience, or if no value matches the current API, the result is **rejection**. Do not use `iss`, `sub`, `client_id`, `scope`, or a valid signature to infer a substitute for audience.

This lesson belongs to the **Audience** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, within the scope of trust models and lifecycles of JWTs, opaque tokens, access tokens, and refresh tokens in OAuth 2.0/OIDC; issuance, claim validation, scope, audience, storage, revocation, and preventing token theft or replay. The focus here is handling **missing or mismatched audience** at both the token issuer and token recipient.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the `aud` claim and distinguish it from issuer, subject, client ID, authorized party, and scope.
2. State clearly when `aud` is required based on **token type and profile**, rather than treating all JWTs under the same rule.
3. Validate string or array `aud` values using **exact matching** against the trusted audience configured at the resource server.
4. Design **fail-closed** behavior when `aud` is missing, empty, wrong, uninterpretable, or not explicitly bound under the token contract.
5. Understand audience differences among **JWT access tokens**, **OIDC ID tokens**, and **opaque access tokens**.
6. Configure audience validation in Java/Spring Security alongside signature, issuer, expiry, and scope checks.
7. Detect **token substitution**, **cross-service token reuse**, and **confused deputy** vulnerabilities caused by ignoring audience.
8. Test both success and failure paths and troubleshoot mismatch incidents in operations.

## 2. What Question Does Audience Answer?

Every token is issued within a specific trust context. For an access token, key attributes include:

| Attribute | Question to Answer | Example |
| --- | --- | --- |
| `iss` — issuer | **Who issued the token?** | `https://auth.example.test` |
| `aud` — audience | **Which API/recipient was the token issued for?** | `https://api.example.test/orders` |
| `sub` — subject | **Which subject is the token about?** | `user-42` |
| `client_id` or equivalent client info | **Which client received or uses the granted permissions?** | `storefront` |
| `scope` | **Which operation scopes were granted?** | `orders:read` |
| `exp`, `nbf` | **Is the token still within its validity window?** | NumericDate timestamps |
| Resource policy | **Does this subject have permission on the specific record?** | Order owner, tenant, state |

These attributes serve **independent** purposes. User A's access token with scope `orders:read` and audience `orders-api` cannot be used at `billing-api`, even if both APIs trust the same authorization server.

An easily confused example:

```text
iss       = https://auth.example.test
sub       = user-42
client_id = storefront
aud       = orders-api
scope     = orders:read
```

The `iss`, `sub`, and `client_id` values might look completely valid when the token is sent to `payments-api`. Yet **`payments-api` must reject it** because it is not in the valid audience. Checking only issuer and signature destroys the boundary between APIs.

### 2.1. Audience Differs from Scope

**Audience** restricts *where* a token is used; **scope** restricts *which operations* were granted in that context. All of the following must hold simultaneously:

```text
token is verified
AND issuer is trusted
AND audience includes current resource server
AND timestamps and token type are valid
AND scope suffices for the action
AND policy permits access on the specific resource/tenant
```

Therefore, adding `payments:refund` to a token with `aud=orders-api` **does not** turn it into a payments access token. Similarly, a token with the right audience but lacking the scope for an operation is still rejected.

### 2.2. Audience Differs from Client Address

In OAuth 2.0, the **client** uses the access token to call an API, while the **resource server** is the recipient of the access token. Hence, an access token's audience normally identifies the **resource server**, not the application name that logged in.

For an **OIDC ID token**, the context is different: the ID token is issued to the **OIDC client**, so the ID token's audience must contain the client's **`client_id`** per OIDC rules. If a business API accepts an ID token merely because it carries a signature from the same issuer, that is a **wrong token type and wrong audience** bug.

## 3. Is `aud` Required in Every JWT?

This must be distinguished according to standards:

1. **General JWT (RFC 7519):** `aud` is a registered claim, though **not required to be present in every JWT**. If the `aud` claim is present, the processing party must identify itself in the audience; otherwise it must reject. An application profile may still make audience mandatory.
2. **JWT access token per RFC 9068:** this profile requires audience so the resource server can determine whether the token was issued for it. A resource server implementing the profile **must reject** an access token lacking a valid audience.
3. **OIDC ID token:** `aud` is a required claim; the client verifies audience contains its own `client_id`, along with other OIDC conditions such as `azp` where applicable.
4. **Opaque access token:** the client/RS cannot read an `aud` inside an opaque string itself. The resource server relies on introspection or a trusted verification contract to verify whether the token is intended for it; presence of `aud` in the introspection response depends on the implementation profile.

Thus, the statement **"every JWT lacking `aud` violates the JWT standard"** is inaccurate. The accurate statement is: **when a resource server's token contract requires audience binding—especially with RFC 9068 JWT access tokens—a missing audience must result in rejection**.

### 3.1. Decision Matrix by Token Type

| Token Type and Context | Intended Recipient | Missing or Wrong `aud` | Handling |
| --- | --- | --- | --- |
| JWT access token per RFC 9068 | Declared resource server | Missing, or does not contain RS ID | Reject |
| JWT access token per custom profile requiring `aud` | Resource server | Missing, or does not match | Reject |
| General JWT not used as access token, profile does not require `aud` | Recipient per dedicated contract | Missing | Handle per profile; **do not** infer it is an access token permitted to call APIs |
| OIDC ID token | OIDC client | Missing or does not contain client's `client_id` | Client rejects |
| Opaque access token with introspection returning audience | Authorized resource server | Does not contain current RS | Reject |
| Opaque access token without `aud` in introspection | RS verifying per AS contract | No other trusted RS-binding data | Reject; only use fallback if AS/RS explicitly defined and enforced it |
| Refresh token | AS token endpoint | Do not compare as an access token at an API | Business APIs must reject refresh tokens |

**Do not invent an exception like "legacy tokens lack `aud`, so let them through."** If legacy tokens must be supported, the system needs an alternative mechanism **with proof of resource server binding**, defined in the issuer/token profile and tested. Avoid letting JWTs with unidentified recipients circulate freely across APIs.

## 4. `aud` Can Be a String or an Array

According to RFC 7519, the `aud` claim can be represented as:

- A **single string** when there is only one audience.
- An **array of strings** when there are multiple audiences.

Single-audience example:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000900
}
```

Multi-audience example:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api", "inventory-api"],
  "scope": "orders:read inventory:read",
  "exp": 1800000900
}
```

These are **illustrative payloads only**, not signed tokens or real access grants.

When `orders-api` checks the second token, it can find itself in the audience list. But that alone is **not** enough: it must check the token profile, granted scopes, and application policies. When `billing-api` checks that token, the result is an **audience mismatch**, so it must reject.

### 4.1. Exact Matching, Not Approximate Matching

The following patterns can cause severe bugs:

```java
// WRONG: a token with aud="orders-api-admin" can also slip past this condition.
boolean accepted = audienceString.contains("orders-api");

// WRONG: accepts audiences sharing a prefix without exact matching.
accepted = audienceString.startsWith("https://api.example.test");

// WRONG: only checks claim existence without verifying RS is in the accepted set.
accepted = audienceClaim != null;
```

With an audience list parsed validly and **verified** by a JWT library, check **exact** membership:

```java
String expectedAudience = "orders-api";  // API-side configuration.
List<String> verifiedAudiences = verifiedJwt.getAudience();

boolean accepted = verifiedAudiences != null
    && verifiedAudiences.contains(expectedAudience);
```

This rule must run **after** the signature/JWT is verified, and the parser must properly handle string or array forms per profile. Never accept an audience sent separately by the client via query/header as `expectedAudience`.

### 4.2. Audience Identifiers Are Exact-Spelling Sensitive

Suppose an API is configured with:

```text
expectedAudience = https://api.example.test/orders
```

The following values are **not automatically equivalent**:

```text
https://api.example.test/orders/
https://API.example.test/orders
https://api.example.test/orders?version=1
http://api.example.test/orders
orders-api
```

Audience identifiers must be compared per the **contract/token profile**; for `StringOrURI` in JWT, string comparison is case-sensitive and does not apply URI canonicalization automatically. Do not strip `/`, alter casing, or accept URLs on the same host. If the system wants to change identifiers, update the AS and RS under a controlled process with a migration window and test suite.

In particular, **audience is an identifier**, not necessarily a reachable URL. `orders-api` can be a valid identifier if the issuer and resource server agree on it and configure it accordingly.

### 4.3. Are Multiple Audiences Really Necessary?

A multi-audience token can be valid per profile and issuance intent, yet it increases the number of parties accepting one token copy. If a bearer token is stolen, an attacker can try using it at **all** audiences granted to the token.

Preferred design:

- Issue tokens targeting the **exact resource server to be accessed**.
- Align scopes with specific audiences; avoid reusing identical scope names across APIs with different meanings.
- If a client needs to call two APIs, consider **separate access tokens** or a controlled issuance/token exchange mechanism.
- Only use multiple audiences when there is a concrete need and both the AS and RSs verify permission boundaries per audience.

**Never create `aud=["*"]` or treat `aud=all-services` as a safe default.** If a shared identifier is used, its meaning and trust scope must be strictly defined; narrow audiences are generally preferable.

## 5. Trust Flow When Audience Is Issued and Checked

An example with three services:

- **AS:** `https://auth.example.test` issues access tokens.
- **Orders API:** identifier `orders-api`, accepts only tokens intended for orders.
- **Payments API:** identifier `payments-api`, accepts only tokens intended for payments.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Storefront client
    participant AS as Authorization Server
    participant ORD as Orders API
    participant PAY as Payments API
    C->>AS: Request token for orders-api with orders:read
    AS->>AS: Authenticate, evaluate permissions, choose aud and scope
    AS-->>C: Access token: aud=orders-api
    C->>ORD: GET /orders/123 + access token
    ORD->>ORD: Verify signature, iss, aud, exp, type, and scope
    ORD-->>C: Return data only if resource policy permits
    C->>PAY: GET /payments/77 + same access token
    PAY->>PAY: aud does not contain payments-api
    PAY-->>C: Reject wrong-audience token
```

Conclusion: **a signature from the same AS does not grant permission to use the token at every API**. The AS may be a shared issuer, but each resource server must protect its own boundary.

### 5.1. Authorization Server Responsibility for Issuing the Right Audience

The AS should determine audience based on:

1. Which resource servers the registered client is permitted to access.
2. Which resource the request actually asks for, per protocol and policy.
3. Grant type, subject identity, and consent where applicable.
4. Approved scopes **within that resource's scope**.
5. Token profile, lifetime, and required protection policies.

**The client cannot fill in an arbitrary audience and demand the AS sign it**. Any resource/audience value requested by a client must be validated and checked against policy. Conversely, resource servers should not be forced to accept an overly broad audience simply because the AS only issues one kind of token.

### 5.2. Resource Indicators and Token Exchange

When a client calls multiple APIs, appropriate OAuth mechanisms can be used to obtain tokens for the right recipients:

- **RFC 8707 — Resource Indicators for OAuth 2.0**: the client sends the `resource` parameter to specify the intended target resource; the AS applies policy when issuing the access token and binds the token to the appropriate resource.
- **RFC 8693 — OAuth 2.0 Token Exchange**: in supported architectures, a component can request exchanging a token for a new token with an allowed audience/resource/scope per AS policy.

`resource` and `audience` parameters in relevant protocols are **proposals for the AS to evaluate**, not evidence the resource server must trust. The API only trusts results inside a **verified access token** or trusted introspection metadata.

A proper flow when `storefront` calls orders and then needs payments:

```text
1. Client is issued access token A by AS for orders-api.
2. Client calls orders-api using token A.
3. When payments is needed, client requests or exchanges for token B for payments-api.
4. Payments API verifies token B's aud is payments-api.
5. Payments API still checks scope and specific transaction permissions.
```

Do not forward token A as-is to payments and ask payments to **skip audience checks** to make it work.

## 6. What Risks Do Missing or Mismatched Audiences Create?

### 6.1. Cross-Service Token Reuse

An order-reading application uses an access token with `aud=orders-api`. If `billing-api` checks only signature and `exp`, it may accidentally accept that token. If the client or token is compromised, an attacker can use permissions granted only for orders to attack billing.

The problem becomes severe when two APIs:

- Share an issuer and public key set.
- Share scope names like `read` or `admin` with different meanings.
- Skip the `aud` claim thinking a valid signature suffices.
- Let a token dictate how scopes are interpreted depending on the receiving endpoint.

**Prevention:** verify audience at **each API** before scope and business policy checks, and use clearly namespaced scopes.

### 6.2. Confused Deputy

A *confused deputy* occurs when a higher-privileged component unintentionally uses its authority to serve a request lacking proper context. In a token system, an API that mistakenly accepts a token issued for elsewhere can execute actions outside its intended authorization.

For example, `reporting-api` trusts a token with `aud=orders-api` signed by the same issuer, and then uses its internal privileges to read sensitive reports. The client only held a token to read orders, yet the reporting system mistook that token for authorization proof for itself.

**Checking `aud` is a layer against target confusion**, and must be combined with scope checks and resource-level authorization. No single claim prevents every confused deputy variant by itself.

### 6.3. ID Token Substitution

Upon OIDC login, the client receives an **ID token** whose audience is `client_id`. If an API accepts this ID token as an access token, vulnerabilities can arise because:

- ID tokens are designed for clients to inspect authentication results, **not** for APIs to grant resource access.
- `aud` in an ID token targets the client, unlike an access token's recipient.
- An ID token may lack API scopes or an access token profile.

**APIs must reject ID tokens** even when signature, `iss`, `sub`, and timestamps are all valid. Beyond audience, **token type/profile** must be verified to block token substitution.

## 7. Handling JWT Access Tokens: Never Trust Claims Before Verification

With JWS-based JWTs, the payload can be decoded via Base64URL without any key. However, **being able to read `aud` does not mean the claim is trustworthy**: an attacker can craft arbitrary JSON and attach it to a JWT-like string.

Secure verification flow:

1. **Extract token** from the allowed location, usually the `Authorization: Bearer ...` header; do not take `aud` from client-supplied queries/custom headers.
2. **Verify token type and signature** using a trusted JOSE library. Configure trusted issuer, algorithms, and JWKS; never let an unverified token dictate where to fetch keys.
3. **Verify issuer, audience, and timestamps** per profile. If required `aud` is missing, mismatched, or has an unsupported data type, reject.
4. **Verify scope and client/subject context** corresponding to the action.
5. **Verify permissions on the specific object** from authoritative data: owner, tenant, state, policy.
6. **Enforce revocation if designed**: denylist, session state, dynamic policy, or other mechanisms; do not assume a JWT with a valid signature still retains active permissions.

```mermaid
flowchart TD
    A[API receives access token] --> B{Valid signature/issuer/time/type?}
    B -->|No| X1[401: invalid token]
    B -->|Yes| C{aud present per profile?}
    C -->|No| X1
    C -->|Yes| D{aud contains this API's ID?}
    D -->|No| X1
    D -->|Yes| E{Sufficient scope for operation?}
    E -->|No| X2[403: insufficient permissions]
    E -->|Yes| F{Resource/tenant policy allows?}
    F -->|No| X2
    F -->|Yes| G[Execute operation]
```

### 7.1. Do Not Trust Algorithms or Key URLs from the Token

A JWT has a protected header containing `alg` and `kid`, and sometimes parameters like `jku`. This is still **untrusted** data prior to verification. The resource server must:

- **Allowlist algorithms** matching the token profile; reject `alg=none` if tokens must be signed.
- Fetch JWKS from a **pre-configured issuer**, never fetching arbitrary key URLs supplied by the token itself.
- Use `kid` only to select a key within the trusted set, verifying matching key type/algorithm.
- Handle JWKS caching, key rotation, and network errors safely; **never bypass verification** when the key infrastructure encounters failures.

A valid audience **does not compensate** for a bad signature. Conversely, a valid signature **does not compensate** for a wrong audience.

### 7.2. JWTs with an Array `aud`

Creating a JWT with `aud=["orders-api","inventory-api"]` does not mean it should be accepted at any system with a similar name. The resource server:

1. Parses the claim per token profile using a type-validating library.
2. Compares the verified audience list against the **locally configured** identifier.
3. Rejects if the list is empty, lacks that identifier, or fails other profile audience constraints.
4. Checks scope and resource policy after audience passes.

**Never compare the entire list to a string via `toString()` conversion** or comma-separated substring matching.

## 8. Java Spring Security Example: Validating Issuer and Audience

Spring Security Resource Server supports JWT verification with `JwtDecoder`. The following example configures a trusted issuer/JWKS and the `orders-api`-specific audience. This is an **architectural pattern**; example values must be replaced with real values and completed with full token profile validation per system.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class OrdersSecurityConfig {

    private static final String ISSUER = "https://auth.example.test";
    private static final String JWKS_URI =
        "https://auth.example.test/.well-known/jwks.json";
    private static final String EXPECTED_AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS_URI)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            boolean matches = jwt.getAudience() != null
                && jwt.getAudience().contains(EXPECTED_AUDIENCE);

            return matches
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Access token audience is missing or invalid",
                        null
                    )
                );
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime,
                audience
            )
        );
        return decoder;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Meaning of each layer:

- **`JwtDecoder`** checks signature according to configured keys and algorithm.
- **`JwtValidators.createDefaultWithIssuer`** checks issuer and standard time-related attributes per library version.
- **Audience validator** rejects tokens missing `aud` or not containing `orders-api`.
- **HTTP authorization** requires read scope; other routes are denied by default.
- **Business layer** must additionally check order owner and tenant.

**Profile note:** if implementing JWT access tokens under RFC 9068, additional required profile attributes must be checked, including **distinguishing access tokens from ID tokens** as specified by the issuer/profile. Do not treat the snippet above as a complete profile validator. Imports, issuer configuration, JWK endpoint, and Spring Security version must match the actual project.

### 8.1. Do Not Hardcode Expected Audience from Request Data

Wrong example:

```java
// WRONG: any client can choose an audience it wants checked.
String expectedAudience = request.getHeader("X-Expected-Audience");
boolean accepted = jwt.getAudience().contains(expectedAudience);
```

If both the token and `X-Expected-Audience` are chosen by an attacker, the comparison is meaningless. `EXPECTED_AUDIENCE` must come from **trusted API configuration or an approved route/resource mapping**, never directly from untrusted data.

### 8.2. Object Policy Check After Audience Passes

Suppose `orders-api` receives a valid JWT with `aud=orders-api`, `scope=orders:read`. When the client calls `GET /api/orders/501`, it must check whether order 501 belongs to the authorized subject and tenant.

```java
boolean canReadOrder(
    Jwt verifiedJwt,
    Order order,
    String requiredTenant
) {
    String subject = verifiedJwt.getSubject();
    String tokenTenant = verifiedJwt.getClaimAsString("tenant_id");

    return subject != null
        && tokenTenant != null
        && tokenTenant.equals(requiredTenant)
        && tokenTenant.equals(order.getTenantId())
        && subject.equals(order.getOwnerId());
}
```

This illustrative snippet assumes the JWT **has already been verified** and another layer checks scope `orders:read`. `requiredTenant` must come from a trusted context, not merely an arbitrary client-supplied parameter. In practice, enforce policy close to data queries/operations to avoid missing non-HTTP callers.

## 9. Opaque Tokens: How Is Audience Verified?

Opaque tokens have no structure the RS can interpret directly. The resource server typically checks the token via the AS's **introspection endpoint** under OAuth 2.0:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "storefront",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000900
}
```

This is an **illustrative** response, not a real token or introspection response. Under RFC 7662, `aud` in introspection is an optional field that may be provided; the response field set and how the AS binds resource servers depend on the profile/implementation.

For safe RS usage:

1. Call a **trusted introspection endpoint**, authenticating the RS per the deployment mechanism and using TLS.
2. Relying only on the authenticated response, check `active` and required attributes per contract.
3. If `aud` is returned, verify it contains **the current resource server**.
4. If `aud` is not returned, accept only when there is **another clearly defined, verifiable resource-server binding mechanism agreed between AS and RS**, such as dedicated metadata/checks from an introspection endpoint scoped by the AS to the calling RS. Never assume `active: true` automatically means the token works at every API.
5. Continue verifying scope and resource policy.
6. Handle introspection errors **fail closed**; do not assign a default audience when data is missing.

### 9.1. Introspection Can Be Cached, Requiring Latency Bounds

Caching can reduce AS calls, yet introduces a window before token/audience/permission revocation becomes visible at the RS. Choose TTL according to business risk, scope cache keys by token/RS, and never use **API A's** introspection data as proof a token is valid at **API B** without corresponding audience controls.

### 9.2. A Refresh Token Is Not an API Access Token

A refresh token is sent to the AS's token endpoint to obtain a new access token within policy limits. A business API must never accept a refresh token to "make up for" an access token missing audience. On refresh, the AS must issue an access token with **the approved audience and scope for the current request**; refreshing never lets a client widen permissions on its own.

## 10. Audience in OIDC ID Tokens

An OIDC ID token typically has an illustrative payload like:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-42",
  "aud": "web-client-123",
  "exp": 1800000900,
  "iat": 1800000000,
  "nonce": "example-nonce"
}
```

Here **`web-client-123` is an OIDC client ID**, not an API. The OIDC client must validate the ID token per specification: signature/issuer, `aud` containing client ID, timestamps, and conditions like `nonce` and `azp` where applicable.

Two symmetrical mistakes:

- **An OIDC client receives an ID token with another client's audience:** must reject, even if validly signed.
- **Orders API receives an ID token with web-client's audience:** must reject, because an ID token is not an access token for orders.

The `azp` (authorized party) claim in OIDC serves a specific role under ID token rules. Never use `azp` instead of `aud` to accept an ID token at a client or an access token at an API when audience is missing/wrong. Details of checking `azp` must follow the context and requirements of the specification/profile.

## 11. Wrong Audience: Distinguishing 401, 403, and Configuration Incidents

For a bearer-protected API:

| Scenario | Common Appropriate Status Code | Interpretation |
| --- | --- | --- |
| Missing token | `401 Unauthorized` | Missing required credential |
| Wrong signature, issuer, audience, or expiration | `401 Unauthorized` | Token is invalid for the API |
| ID token/refresh token used instead of access token | `401 Unauthorized` or corresponding auth rejection | Wrong token type |
| Valid token lacking scope for action | `403 Forbidden` | Insufficient permission scope |
| Right audience/scope but wrong owner/tenant | `403 Forbidden` or `404` per resource-hiding policy | Object permissions not met |
| JWKS/introspection unavailable | Deny access; error code per contract, possibly `503` | Must not skip validation |

A response for wrong audience might be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Do not return the full `aud`, token, sensitive claims, or internal policy details to clients in production errors. Client-facing messages should suffice for handling without leaking information useful for probing configuration. In internal security logs, a reason code like `invalid_audience` can be used for clearer diagnostics.

**Audience mismatch is not a missing-scope error.** Do not return a hint like "please request `orders:read`" for a token that was issued to call payments; the client needs an **access token for the right resource**, not just an extra scope.

## 12. Real-World Case: Token Issued for API A Sent to API B

Suppose:

```text
Authorization Server: https://auth.example.test
Client:               storefront
Access token:
  iss   = https://auth.example.test
  sub   = user-42
  aud   = orders-api
  scope = orders:read
  exp   = valid
Request target: payments-api
Action:         POST /payments/501/refund
```

**Wrong approach:** `payments-api` checks only signature, issuer, and expiry, then looks for a generic role claim to permit a refund. It accepted a token signed by the same AS that was **not intended for payments**.

**Right approach:** `payments-api` checks that `aud` contains `payments-api`; the condition fails, blocking the request before evaluating scope or executing business logic. If a refund is needed, the client must obtain a token issued by the AS for payments with appropriate scope and permissions. Then payments proceeds to check policy/tenant/limits on payment 501.

When an organization runs many microservices, this bug can spread rapidly when APIs copy configurations that validate only `iss` without checking a dedicated `aud`.

### 12.1. Same Issuer Does Not Mean Same Audience

It makes sense for two APIs to trust `https://auth.example.test` for signature verification. However:

```text
orders-api   -> expectedAudience = orders-api
payments-api -> expectedAudience = payments-api
reports-api  -> expectedAudience = reports-api
```

Each RS needs its own audience validator. Never use a shared catch-all default like `aud=all` merely to share decoder configuration.

### 12.2. If an API Gateway Checks Audience, Must Backends Still Check?

If backends **can be called directly** (internal network, jobs, RPC, message consumers, other endpoints), relying solely on the gateway creates a security bypass. Protect according to **real trust boundaries**. Implementations can include:

- The resource server validates the JWT/audience directly.
- The gateway validates and passes a **protected identity context** to the backend over a trusted channel, while the backend trusts only the gateway after service authentication and network controls.
- Non-gateway tasks use an equivalent identity/authorization mechanism.

Never pass a header like `X-Audience-Verified: true` that clients can forge and let backends trust it implicitly. Design a **chain of assurance** across components without leaving any access path unchecked.

## 13. Diagnosing Audience Mismatch in Operations

When an API repeatedly returns `invalid_audience`, the cause is not necessarily an attack. It may be a configuration issue:

| Symptom | Possible Cause | How to Verify and Fix |
| --- | --- | --- |
| All tokens rejected after deployment | AS changed audience identifier while RS was not updated | Cross-check issuer/resource contract with RS config; deploy in sync |
| Only one API reports errors | Client sends token issued for another API | Inspect token request flow and resource indicator |
| Token has array `aud` but RS rejects | Validator supports only strings or compares wrongly | Use parser/validator supporting string/array per profile |
| Similar identifier differing by `/` | AS and RS have mismatched identifiers | Agree on **exact identifier**, avoid arbitrary normalization |
| ID token sent to API | Client picks wrong token from OIDC login | Send proper access token matching API audience |
| Empty/missing `aud` on new JWT access tokens | AS issues wrong profile or client uses different flow | Fix AS, do not relax checks at API |
| Opaque introspection has no audience | Response/profile provides no binding info | Review AS–RS contract; add explicit binding |
| Errors after key rotation | RS fails signature check before reaching audience check | Inspect JWKS cache and `kid`; do not confuse with audience |

When debugging:

1. Log **request ID**, API name, reason code, and configuration version; avoid logging raw bearer tokens.
2. In a safe environment, use **test tokens** to inspect issuer, audience, token type, and expiry; never paste production tokens into public decoder websites.
3. Cross-check the **audience value the AS commits to issuing** against the RS's expected audience, including string/array formats.
4. Check the client's token request flow: did it pick the right resource, or confuse an ID token with an access token?
5. Fix **only the issuance contract or RS configuration in a controlled way**; never set `skipAudienceValidation=true` as a quick fix.
6. Add regression tests and monitor audience error counts before and after deployment.

Distinguish internal error codes such as `missing_audience`, `audience_mismatch`, `invalid_signature`, `expired_token`, and `token_type_mismatch`. This aids diagnosis without exposing sensitive data in responses.

## 14. Relationship to Expiration, Revocation, and Replay

Audience is a **recipient restriction**, yet does not guarantee a token is always safe:

- **Expiration:** `exp` limits how long a token is accepted. A token with the right audience that is expired is still rejected.
- **Revocation:** a signed JWT access token may remain accepted until `exp` if the RS lacks a denylist, session lookup, or early revocation check. Audience does not solve revoked-permission issues.
- **Refresh:** refresh tokens are used at the AS to obtain new access tokens; the AS must issue tokens with the audience/scopes permitted at that time.
- **Theft and replay:** a stolen bearer token can still be used at the valid audience during its active window. Restricting audience **reduces the scope of abuse**, yet does not stop all replay.
- **Sender-constrained tokens:** mTLS/DPoP can bind a token to the sender's key to reduce the ability to copy and reuse it from elsewhere; they **do not replace audience validation**.
- **Storage:** use TLS, avoid tokens in URLs and logs, protect cookies/secret stores per client type; plain signed JWTs do not encrypt payloads.

Good design requires **narrow audience + minimal scope + reasonable token lifetime + resource checks + appropriate revocation and leak prevention**.

## 15. Audience Test Matrix

### 15.1. JWT Access Token Cases

Suppose the RS has:

```text
trustedIssuer    = https://auth.example.test
expectedAudience = orders-api
tokenProfile     = JWT access token
requiredScope    = orders:read
```

| Test Case | `aud` or Scenario | Expected Result |
| --- | --- | --- |
| Valid token | `"orders-api"` | Passes audience check; still check scope/policy |
| Array including RS | `["orders-api","inventory-api"]` per allowed profile | Passes audience check; still check other constraints |
| Missing claim | `aud` absent | **Reject** per JWT access-token profile |
| Empty string | `""` | **Reject** |
| Empty array | `[]` | **Reject** |
| Different audience | `"payments-api"` | **Reject** |
| Array excluding RS | `["payments-api","billing-api"]` | **Reject** |
| Lookalike prefix | `"orders-api-admin"` | **Reject** |
| Wrong casing | `"Orders-API"` | **Reject** if expected ID is `orders-api` |
| URI ID differing by `/` | `"https://api.example.test/orders/"` vs ID without `/` | **Reject** if contract uses exact matching |
| Wrong data type | `aud: 123` or object | **Reject** per schema/profile |
| Duplicate `aud` | Two `aud` properties in JSON claims | Should reject ambiguous input under strict parser |
| Client-chosen header | `X-Expected-Audience: payments-api` | Does not affect RS's expected audience |
| Bad signature with valid `aud` | Tampered token | **Reject** before trusting claims |
| Wrong issuer with valid `aud` | Untrusted AS | **Reject** |
| Expired token with valid `aud` | `exp` in past | **Reject** |
| ID token with client ID `aud` | Wrong token type | **Reject** at API |
| Missing scope with valid `aud` | No `orders:read` | **Reject** at permission step |
| Sufficient scope, wrong resource owner | Order belongs to another user | **Reject** at resource policy |
| Sufficient scope, revoked token | Per designed AS/RS mechanism | Deny access violating revocation policy |

### 15.2. Unit Testing the Validator in Spring Security

Example unit test verifying audience logic, not replacing real signature tests:

```java
@Test
void rejectsJwtWithoutAudience() {
    Jwt jwt = Jwt.withTokenValue("test-only")
        .header("alg", "RS256")
        .issuer("https://auth.example.test")
        .subject("user-42")
        .claim("scope", "orders:read")
        .build();

    assertThat(audienceValidator.validate(jwt).hasErrors()).isTrue();
}

@Test
void rejectsJwtForAnotherResourceServer() {
    Jwt jwt = Jwt.withTokenValue("test-only")
        .header("alg", "RS256")
        .issuer("https://auth.example.test")
        .audience(List.of("payments-api"))
        .build();

    assertThat(audienceValidator.validate(jwt).hasErrors()).isTrue();
}

@Test
void acceptsAudienceMembershipButNotOtherAuthorizations() {
    Jwt jwt = Jwt.withTokenValue("test-only")
        .header("alg", "RS256")
        .issuer("https://auth.example.test")
        .audience(List.of("orders-api", "inventory-api"))
        .build();

    assertThat(audienceValidator.validate(jwt).hasErrors()).isFalse();
    // Scope/policy steps must still be checked separately.
}
```

This is **illustrative code**: `audienceValidator` is a bean/object taken from project code, and imports/library versions must be supplied. Tests constructing `Jwt` directly only test the validator **post-parse**, not proving production tokens carry valid signatures. Integration tests with `JwtDecoder`, test key pairs, and actually signed tokens are necessary.

### 15.3. Integration Testing Across Resource Servers

With **test** signing keys and test APIs:

1. Mock AS issues a JWT with right issuer, right audience `orders-api`, and scope `orders:read`. Orders API lets it pass verification, then checks owner/tenant.
2. Send **that exact token** to Payments API. Must reject because `aud` lacks `payments-api`.
3. Issue a JWT with same issuer and scope but **omit `aud`**. Orders API must reject per profile.
4. Issue a token with `aud=["orders-api","payments-api"]` if policy allows; verify each API enforces proper scope and policy without cross-granting.
5. Issue an ID token for `web-client-123` and send it to Orders API: rejected for wrong type/audience.
6. Simulate an opaque token `active:true` whose audience excludes RS; API rejects.
7. Simulate introspection returning status without any trusted resource binding; do not pass by assigning a default audience.
8. Simulate JWKS/introspection failure, expired tokens, and revoked permissions; system does not open access merely because verification failed.

Tests must verify **no sensitive service/repository is invoked** when the token has the wrong audience. Returning `401` after executing business logic is too late.

## 16. Practice Exercises

### Exercise A — Read the Token and Choose Which APIs May Accept It

Given payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-15",
  "aud": ["catalog-api", "orders-api"],
  "scope": "catalog:read orders:read",
  "exp": 1800000900
}
```

Assume signature, issuer, and timestamps have been verified successfully. Build a table:

- Can `catalog-api` pass the audience check?
- Can `orders-api` pass the audience check?
- Can `billing-api` pass the audience check?
- For `GET /orders/200`, which conditions beyond audience and scope must still be checked?

**Guiding answer:** catalog and orders are in the audience set; billing is not. Viewing order 200 still requires owner/tenant policy and other business conditions.

### Exercise B — Find the Bug in "Same Issuer Means Shared Token"

Three microservices use the same AS. Security configuration declares only issuer and signature verification, with no audience validator. A developer proposes:

```text
if (signatureValid && !expired) {
    authorizeByScope(token.scope);
}
```

Point out the token substitution and confused deputy risks; rewrite the policy so each API requires exact `aud`, exact type, scope, and resource permissions. Simulate an orders token sent to payments to prove the fix blocks it.

**Pass criteria:** API audience comes from trusted configuration; not permitted from client request; wrong audience is blocked **before** operations.

### Exercise C — Migrating Audience Identifier

The AS currently issues `aud=orders-api`, while the new RS configures `aud=https://api.example.test/orders`. After deployment, all requests are rejected. Propose a migration plan:

1. Select the target identifier and publish the shared AS/RS contract.
2. If forced to support both old and new during a brief window, configure an **explicit allowlist** and cap the transition period; do not use prefix matching.
3. Ensure the AS issues each identifier only for the right resource without unintended permission expansion.
4. Measure remaining valid old tokens, test wrong-audience cases, and remove the old alias once finished.

**Pass criteria:** throughout the transition window, no token intended for another API is mistakenly accepted.

### Exercise D — Opaque Introspection Lacking `aud`

`payments-api` receives an opaque token. Introspection returns:

```json
{
  "active": true,
  "scope": "payments:read",
  "client_id": "storefront",
  "exp": 1800000900
}
```

Answer:

1. Is there sufficient basis to conclude the token was issued for `payments-api`?
2. What information or resource-binding mechanism must AS/RS agree upon?
3. How must the request be handled when no verified binding mechanism exists?

**Guiding answer:** `active:true` and valid scope do not suffice to prove audience; binding per trusted profile is needed. If it cannot be determined that the token is intended for payments, reject.

### Exercise E — Token Leak Incident

An access token with `aud=["orders-api","inventory-api"]` and 12 minutes remaining lifetime is written into gateway logs. Assess the blast radius, replay potential at both APIs, scope impact, and token/session revocation measures; explain why audience **limits the abuse surface** yet does not automatically invalidate a stolen token.

**Pass criteria:** distinguish audience from TTL, scope, and sender constraint; do not include the raw leaked bearer token in the report.

## 17. Pre-Deployment Checklist

- [ ] Every resource server has an **explicit audience identifier**, agreed upon with the authorization server.
- [ ] JWT access tokens under profiles requiring audience are **rejected** if `aud` is missing, empty, wrong type, or does not contain the current RS.
- [ ] Validator handles string or array `aud` per profile, using **exact matching**, no substring/prefix.
- [ ] Audience identifier comes from **trusted configuration**, not client-supplied headers, body, or query parameters.
- [ ] Issuer/signature/JWKS/algorithm, expiry, and token type/profile are verified alongside audience.
- [ ] `iss`, `sub`, `client_id`, `azp`, or `scope` are never used as substitutes for audience.
- [ ] Business APIs do not accept OIDC ID tokens or refresh tokens in place of access tokens.
- [ ] For opaque tokens, introspection or another trusted mechanism binds the token to the resource server; `active:true` alone is insufficient.
- [ ] When multiple audiences exist, AS and RSs understand permission scope, bearer token copying risk, and per-API policies.
- [ ] Only AS-granted scopes are accepted, followed by checks for owner, tenant, state, and policy.
- [ ] Tokens are transmitted/stored securely without logging raw tokens in logs or URLs; TTL and revocation policies exist.
- [ ] Tests cover missing/wrong/string/array audience, ID tokens, bad signatures, wrong issuers, expiry, BOLA, and opaque introspection.
- [ ] Diagnostics for `missing_audience` and `audience_mismatch` are defined without leaking sensitive data.
- [ ] Changes to `aud` identifiers are rolled out across AS/RS with an alias plan and old-alias removal.

## 18. Self-Check Questions

**1. An API receives a JWT with a valid signature, but `aud` is another API. Should it be allowed?** No. The resource server must identify itself in the audience per the token contract.

**2. Does every JWT without `aud` violate RFC 7519?** No. General JWTs do not require `aud` in all cases; however, JWT access tokens under RFC 9068 and profiles requiring audience **must reject** when it is missing.

**3. Can `aud=["orders-api","payments-api"]` be valid?** Yes, if the AS and profile intentionally target multiple resource servers; each RS must still check scope, policy, and other conditions.

**4. May `audienceString.contains("orders-api")` be used?** No. `orders-api-admin` could also match. Exact matching against a valid audience element is required.

**5. Why is `scope=orders:read` not enough when a token is sent to `orders-api`?** Correct audience, valid signature/issuer/timestamps/type, and permissions on the specific resource are all required.

**6. Can `client_id` replace `aud`?** No. Client ID identifies the client; audience identifies the party authorized to process the token. In OIDC ID tokens, `aud` typically contains client ID per ID token rules, but that is no reason for APIs to use client ID instead of audience.

**7. An opaque token has `active:true` and the right scope, but no audience. Can the API pass it?** Only if the AS–RS contract enforces another **trusted resource-binding mechanism**. If it cannot be determined that the token is intended for the API, reject.

**8. Should a wrong-audience token return 401 or 403?** Typically **401** because the token is invalid for the resource server; **403** is more appropriate when the token authenticated properly yet lacks permissions for the operation.

**9. Do JWT access tokens and OIDC ID tokens share the same audience interpretation?** No. Access token audience targets the resource server; ID token audience targets the OIDC client per profile.

**10. Does the right audience prevent a bearer token from being stolen and replayed?** Not completely. It limits where the token is accepted; token protection, narrow scope/TTL, revocation, and sender constraints where appropriate are still needed.

## 19. Related Standards

- **RFC 7519 — JSON Web Token (JWT):** `aud`, representations, and general JWT audience handling rules.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile, audience binding, and token type.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** roles of authorization server, client, resource server, and granted permissions.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how bearer access tokens are sent and returning `invalid_token`/`insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** mechanism for verifying opaque token status/metadata, including audience where applicable.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** selecting intended target resources in authorization/token requests.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens for a different audience/resource per policy.
- **RFC 8725 — JWT Best Current Practices:** preventing token-type confusion, validating audience, and algorithms/keys.
- **OpenID Connect Core 1.0:** `aud` and `azp` rules when clients validate ID tokens.

**Closing principle:** a token only has validity within **the context for which it was issued**. If a required audience is missing or mismatched, the resource server must **reject**, even if the signature is valid and scopes look sufficient. Only when **issuer, audience, lifetime, token type, scope, and policy on the specific resource** all satisfy requirements may the API execute the operation.
