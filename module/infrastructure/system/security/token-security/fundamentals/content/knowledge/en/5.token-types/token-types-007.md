# Self-contained tokens — Tokens carrying their own information

A **self-contained token** is a token carrying enough information for **the recipient to verify the token and interpret granted permissions per an agreed contract**, typically without asking the authorization server about the token's contents on **every** request. A common example is a **digitally signed JWT access token**: the API verifies the signature using a trusted key and checks issuer, audience, lifetime, token type, and scope before processing the request.

The *self-contained* property reduces token-status lookups and supports distributed systems, yet it does not guarantee the token by itself proves **all** current business permissions. A valid signature is not enough to grant access to someone else's data; claims can be stale, tokens can be stolen, and early revocation requires additional mechanisms.

In the **Token types** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson places self-contained tokens within the security trust model and token lifecycle: distinguishing JWT from opaque tokens, access tokens from refresh tokens and ID tokens in OAuth 2.0/OIDC; covering issuance, claims verification, scope, audience, storage, revocation, and preventing token theft or replay.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain that self-contained token is **a design characteristic**, distinct from the **purpose** of access/refresh/ID tokens and **formats** like JWT/opaque.
2. Describe signed JWTs (JWS), encrypted JWTs (JWE), and the meaning of claims when verified by an API.
3. Outline how an authorization server issues tokens and how a resource server verifies them with trusted keys.
4. Distinguish token verification from business authorization; pinpoint the issue where permission data changes while a token remains unexpired.
5. Evaluate performance, availability, revocation latency, and data exposure when choosing self-contained versus reference/opaque tokens.
6. Establish policies for lifetime, revocation, key rotation, scope restriction, storage, and anti-replay.
7. Design tests to catch signature, audience, algorithm, token type, scope, and resource-level authorization bugs.

## 2. Understanding "self-contained" properly

### 2.1. What information is self-contained?

A token can contain data such as:

- **Issuer (`iss`)**: the authority that issued the token.
- **Subject (`sub`)**: the principal the token describes, which may be a user or another entity depending on token type.
- **Audience (`aud`)**: the API/recipient permitted to accept the token.
- **Lifetime (`iat`, `nbf`, `exp`)**: issued-at, not-before, and expiration timestamps.
- **Scope/authority**: granted access permissions per the token contract.
- **Approved additional claims**: client ID, tenant, or other attributes genuinely needed by the recipient.

With a **signed JWT access token**, the API can verify the issuer and integrity, then evaluate claims locally using a trusted public key. There is no need to send the raw token back to the authorization server on every call just to learn `sub` or `scope`.

However, "self-contained" **does not mean**:

- The token creates trust on its own; **the recipient must still hold configured trusted issuers, keys, and verification rules**.
- The token is always encrypted; **standard JWS JWTs have readable payloads**.
- The token holds all user details, passwords, or every possible role; it should carry only necessary claims.
- The token is always accepted until `exp`; the system may enforce early revocation mechanisms.
- The token proves permission to access a specific record; the resource server must still check object, tenant, and business conditions.

### 2.2. Three distinct classification axes

| Axis | Question | Examples |
| --- | --- | --- |
| **Purpose** | What is the token used for? | Access token calls API; refresh token exchanges tokens; ID token for OIDC client |
| **Format** | How is the token represented? | JWT, opaque string, other protocol-defined formats |
| **Verification style** | Can the recipient verify info locally or must it look up at the issuer? | Self-contained via signature/claims; reference token via introspection or lookup |

A **JWT access token** is usually self-contained, yet **JWT does not equate to access token**. An OIDC ID token is also a JWT, but is issued to the client to describe authentication, **not as a credential substituting for an access token at an API**. Refresh tokens can use various formats; clients should generally treat refresh tokens as secrets not requiring interpretation.

An **opaque** string gives clients/APIs no internal structure; APIs normally look up validity and metadata at an introspection endpoint. Conversely, even if a system packs data into a JWT, if the authorization workflow forces the API to query server state on every request, the independent verification advantage of JWT decreases. The two designs can be combined due to revocation or live-authorization requirements.

## 3. Self-contained JWT structure: signing differs from encryption

### 3.1. Signed JWT in JWS form

Typically, a JWT in JWS compact serialization consists of three parts:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The **Header** describes verification metadata (e.g., `alg`, `kid`, sometimes `typ`). The **Payload** contains claims. The **Signature** proves integrity and signing origin when verified properly using trusted algorithms, keys, and issuers.

**Illustrative** payload example, not a signed token and unusable for accessing services:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "example-access-token-5e7a",
  "client_id": "storefront",
  "scope": "orders:read orders:create"
}
```

In many JWT access token profiles, `typ` in the protected header can identify the token as an access token, such as `at+jwt` per the corresponding profile. **The exact deployed token profile** must be verified, because not all providers use identical claims/headers for all token types.

**Base64URL does not protect content confidentiality.** Anyone holding a JWS token can read the payload without the signing key. Therefore, never embed passwords, password hashes, refresh tokens, private keys, OTPs, or unnecessary personal data into payloads.

### 3.2. Encrypted JWT in JWE form

JWTs can be encrypted with JWE. Compact JWE normally has **five parts**, unlike three-part JWS. JWE provides confidentiality against parties lacking the decryption key; however, the API must still verify conditions regarding issuer, recipient, timestamps, and permissions, along with integrity/authentication requirements of the JWE configuration.

**Self-contained tokens do not have to be JWS, and JWE does not make a token unconditionally safe.** Parties authorized to decrypt can still view the payload. Designs should avoid putting unnecessary secrets into tokens and relying on encryption to mitigate fallout.

### 3.3. Data in a token is a "snapshot" at issuance time

Suppose a token carries `role: manager` with `exp` 15 minutes later. Five minutes later, the user's manager role is revoked in the database. If the API relies **solely** on the role inside the signed JWT, the old token will continue asserting manager rights until expiration.

This is not a signature bug: the JWT proves that the claim was **issued** by the issuer and has not been altered, **not** that the claim reflects the **current** business state.

For permissions that may need urgent revocation, choose one or more mechanisms: short lifetimes, dynamic permission lookups, denylists, permission/session versions, or introspection. The choice depends on revocation requirements and system load.

## 4. Trust model in OAuth 2.0/OIDC

Common roles include:

- **Resource owner**: typically the user or data owner.
- **Client**: application requesting and using access rights.
- **Authorization server (AS)**: authenticates/authorizes per appropriate flow and issues tokens.
- **Resource server (RS)**: API protecting resources, verifying access tokens, and enforcing authorization policies.
- **OIDC client / relying party**: validates ID tokens to learn identity authentication results per OIDC rules.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Request access to orders
    C->>AS: Authorized OAuth 2.0/OIDC flow
    AS->>AS: Authenticate and determine permission scope
    AS-->>C: Signed access token with aud=orders-api
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Verify signature, iss, aud, exp, and token type
    RS->>RS: Check scope and order permissions
    RS-->>C: Permitted result or rejection
    Note over AS,RS: API can cache public signing keys; no per-request introspection needed
```

**Main point:** A self-contained JWT can be verified locally at the RS, yet the RS **never trusts arbitrary keys provided by the token**. The RS must configure trusted issuers and fetch keys from corresponding metadata/JWKS over a protected channel.

### 4.1. What does "no need to call the AS on every request" mean?

Once the RS caches the appropriate public key set, it can verify signatures and claims locally. Periodically the RS still needs to:

1. Fetch or refresh JWKS when keys rotate.
2. Synchronize issuer/audience configurations and token profiles.
3. Look up dynamic business permissions at a service or database.
4. Query session/token status if the system enforces online revocation controls.

Hence, never advertise self-contained tokens as "never needing the network." The practical benefit is **reducing dependency on a centralized token-checking point on every request path**, subject to policy.

### 4.2. Trust boundaries that must be clearly defined

```mermaid
flowchart LR
    AS[AS: holds private signing key] -->|Issues JWT access token| C[Client holds bearer token]
    C -->|Sends JWT| API[Resource Server / API]
    AS -->|Publishes public key via trusted JWKS| API
    API --> V{Token verification succeeded?}
    V -->|No| X[Reject]
    V -->|Yes| P{Scope and resource policy allow?}
    P -->|No| X
    P -->|Yes| OK[Return permitted data]
```

Digital signatures allow APIs to verify tokens using a **public key**, while the authorization server guards the **private key**. With symmetric signatures like HMAC, verifiers must hold the same secret used for signing, so the risk of expanding token-minting ability across many services must be weighed. Do not select algorithms purely for speed; choose based on trust model and key management capability.

## 5. Self-contained access token issuance flow

A typical token issuance workflow:

1. **Authenticate client/subject** per an appropriate OAuth 2.0/OIDC grant (e.g., Authorization Code + PKCE for user-facing apps; Client Credentials for service-to-service when appropriate).
2. **Evaluate permissions**: determine which audience and scope the client is granted; never blindly accept client-declared scopes.
3. **Select minimal claims**: issuer, subject/client, audience, timestamps, scope, and attributes strictly needed per token contract.
4. **Limit lifetime**: set `exp` proportional to risk; consider `nbf`, `iat`, `jti` per profile.
5. **Sign with a securely managed key**: algorithm in the allowlist, key having proper lifecycle and stable ID.
6. **Return the right token to the right client** over TLS; refresh tokens and ID tokens are issued separately if the flow and policy require.
7. **Log issuance events safely**: record only metadata needed for investigation; never log raw tokens.

Self-containment should not turn a token into a "user data bag": do not serialize an entire `UserEntity`; do not put passwords/hashes, secret keys, addresses, transaction histories, or all future permissions in a token just to save queries.

### 5.1. Example of changing scope and audience

Suppose client `storefront` needs to display an order list. The AS can issue an access token for audience `orders-api` with scope `orders:read`. When the client wants to call `billing-api`, the billing RS must **reject** that token for wrong audience, even if the JWT was signed by the same issuer.

To call billing, the client must be issued an access token **intended for billing** via an AS-permitted mechanism, with appropriate scopes. Avoid minting "all-API" tokens simply to reduce token count when the risk is unacceptable.

### 5.2. Access token, ID token, and refresh token have different roles

| Token | Primary recipient | Function | Relation to self-contained |
| --- | --- | --- | --- |
| **Access token** | Designated resource server/API | Access authorized resources | Can be a self-contained JWT or opaque/reference |
| **ID token** | OIDC client | Describes user authentication result | Is a JWT, yet **not an access token for APIs** |
| **Refresh token** | AS token endpoint | Requests new access tokens within policy limits | Can have various formats; clients should not decode it to make permission decisions |

The RS must enforce rules distinguishing accepted token types. Using an ID token instead of an access token is **token substitution/token confusion** and can cause an API to accept a token issued for another recipient.

## 6. Validating self-contained JWTs at the resource server

Never write signature verification by "decoding the first two parts and comparing strings." Use a battle-tested library configured per specific issuer and token profile.

### 6.1. Per-request verification checklist

| Check | Meaning | If skipped |
| --- | --- | --- |
| **Issuer `iss`** | Trust only configured AS | Accepting tokens from another issuer |
| **Algorithm and signing key** | Only permitted algorithms/key types; valid signature | Algorithm confusion, bypassing verification, or using forged keys |
| **Audience `aud`** | Token intended strictly for this RS | Using API A's token to call API B |
| **Expiration `exp`, `nbf`** | Accept only within validity window | Using expired or premature tokens |
| **Token type/profile** | Distinguish JWT access tokens from ID tokens and other profiles | Token substitution |
| **Client/subject context** | Principal matches request/grant flow | Treating service permissions as user permissions |
| **Scope/authority** | Granted required permission for action | Invoking actions outside granted scope |
| **Resource-level policy** | Matching owner, tenant, and state | Accessing other objects' data despite valid scope |
| **Revocation, if applicable** | Token/session still accepted per policy | Locked/revoked tokens remain usable |

Notes:

- `iat` (issued at) and `jti` (JWT ID) **do not prevent** replay on their own; they are only useful if the system enforces corresponding checks.
- Not every claim is mandatory for every format. Mandatory conditions are set by the profile/issuer/RS.
- *Clock skew* should only be tolerated within a small, configurable bound; never skip expiration checks.
- Never obtain the issuer, JWKS URL, or trusted algorithm set directly from an unverified token.
- When parsing headers, `kid` must only select a key **from the trusted key set**; never allow tokens to arbitrarily point `jku` or `x5u` to unknown servers.
- Never accept `alg: none` or algorithms outside the allowlist for tokens requiring digital signatures.

### 6.2. Decision processing flow

```mermaid
flowchart TD
    A[API receives request] --> B{Access token in expected location?}
    B -->|No| Z1[401: missing authentication]
    B -->|Yes| C{Signature, issuer, audience, time, profile valid?}
    C -->|No| Z2[401: invalid token]
    C -->|Yes| D{Scope/authority sufficient for action?}
    D -->|No| Z3[403: forbidden]
    D -->|Yes| E{Data, tenant, owner policy valid?}
    E -->|No| Z3
    E -->|Yes| F[Execute operation]
```

In some APIs, returning `404` instead of `403` avoids revealing resource existence. What matters is that unauthorized access is blocked and causes no side effects.

### 6.3. Verification and authorization pseudocode

```text
handleRequest(request):
    raw = getBearerTokenFromAuthorizationHeader(request)
    if raw is missing:
        return HTTP_401

    claims = trustedJwtVerifier.verify(
        token = raw,
        trustedIssuer = "https://auth.example.test",
        expectedAudience = "orders-api",
        allowedAlgorithms = configuredAlgorithms,
        trustedJwks = configuredIssuerJwks,
        requiredTokenProfile = accessTokenProfile,
        validateTime = true
    )
    if verification failed:
        return HTTP_401

    if not scopeAllows(claims, request.action):
        return HTTP_403

    resource = loadResourceFromAuthoritativeStore(request.resourceId)
    if not policyAllows(claims.subject, claims, request.action, resource):
        return HTTP_403

    return performAuthorizedOperation(resource)
```

This is a logic model, **not a custom cryptographic function to implement manually**. In practice, fetching and verifying JWTs, restricting algorithms, and checking issuer/audience/expiry must rely on tested framework libraries and configurations. Specifically, `trustedJwtVerifier` must **fail safely** if fresh keys cannot be fetched, the token lacks a matching key, or the format is malformed.

## 7. Java Spring Security example: configuring issuer and audience

With Spring Security Resource Server, `JwtDecoder` can be configured to verify tokens from a trusted issuer, validate audience, and accept only appropriate algorithms. The conceptual example below uses a JWKS URL explicitly declared in application config:

```java
@Configuration
@EnableWebSecurity
class ResourceServerSecurity {

    private static final String ISSUER = "https://auth.example.test";
    private static final String AUDIENCE = "orders-api";
    private static final String JWKS =
        "https://auth.example.test/.well-known/jwks.json";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS)           // Trusted configured URI
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Invalid audience", null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(standard, audience)
        );
        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

The illustrative code requires imports and compatible Spring Security versions. `ISSUER`, `JWKS`, audience, algorithms, and scope mappings must match the system's token profile; the example does not cover full application policy. Some profiles require additionally verifying **access token type** (`typ` or a dedicated claim); declare a custom validator matching your actual issuer/profile. Only adjust validators per real token contracts—never disable default protections just to "make the token work."

The `GET /api/orders/**` rule only gates the HTTP layer by read scope. Inside the service, you must still verify **exact order ownership and tenant**; never let scope implicitly allow reading all orders.

Example business authorization control:

```java
public OrderDto getOrderForCaller(
    JwtAuthenticationToken authentication,
    long orderId
) {
    Jwt jwt = authentication.getToken(); // Already passed JwtDecoder
    String subject = jwt.getSubject();
    String tenantId = jwt.getClaimAsString("tenant_id");

    if (subject == null || tenantId == null) {
        throw new AccessDeniedException("Missing required identity context");
    }

    Order order = orderRepository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    if (!subject.equals(order.getOwnerId())
            || !tenantId.equals(order.getTenantId())) {
        throw new AccessDeniedException("Not authorized for this order");
    }

    return orderMapper.toDto(order);
}
```

Classes `OrderRepository`, `OrderNotFoundException`, and `OrderMapper` are hypothetical components. The purpose of the example is to **separate self-contained token validation from record-level authorization decisions**; a valid JWT can never be treated as a blanket license to access all data.

## 8. Self-contained tokens versus opaque/reference tokens

| Criterion | Self-contained JWT access token | Opaque/reference access token |
| --- | --- | --- |
| Carried information | Claims typically inside signed payload | Reference string; metadata at issuer/lookup store |
| Verification method | RS verifies signature and claims locally when keys are available | RS typically uses trusted introspection/lookup |
| Per-request latency | Can be low due to no token-check network round trip | May require network and caching; design-dependent |
| Runtime dependency on AS | Lower for verification step if keys are cached | Higher if querying online |
| Near-real-time revocation | Requires extra mechanisms beyond signature and `exp` | Can update status and reflect via lookup, subject to cache TTL |
| Freshness of claims | Typically a snapshot at issuance | Can return updated metadata depending on system |
| Content exposure if seen | Signed JWT has easily readable payload | Opaque string hides claims, yet remains a bearer credential |
| Wire size | Can be larger due to claims/signature | Typically shorter, implementation-dependent |
| Operational management | Signing keys, JWKS, TTL, revocation, claims profile | Introspection service, state storage, caching, availability |

**Neither token type is universally better.** Choose based on revocation needs, data sensitivity, request frequency, API count, latency budget, and operational capacity.

### 8.1. When self-contained tokens are typically suitable

- Many resource servers must verify against the same issuer without depending on a round trip for every request.
- Permissions can be granted via clear scopes/audiences with short lifetimes and an acceptable, controlled revocation lag.
- Key/JWKS infrastructure and validation are well managed.
- Claims can be minimized without placing secrets or rapidly changing permission data in payloads.

### 8.2. When reference/opaque tokens are worth considering

- Rapid reflection of revocation status is required and a high-availability introspection service exists.
- You do not want to distribute claims across numerous clients, proxies, or resource servers.
- You want the authorization server to centrally control metadata/token status.
- The system accepts the operational cost, latency, and caching trade-offs of online lookup.

**Warning about opaque tokens:** an unreadable string does not mean it cannot be stolen or replayed. If it is a bearer token, anyone holding the string can still call APIs until expiration, unless sender-constraining mechanisms exist.

## 9. Lifecycle, expiration, and revocation of self-contained tokens

### 9.1. Practical lifecycle

```mermaid
stateDiagram-v2
    [*] --> Issued: Authorization server issues token
    Issued --> Active: Client receives and sends token
    Active --> Active: RS verifies each request
    Active --> Expired: Reaches exp
    Active --> Revoked: Revoked early via supplemental mechanism
    Active --> KeyCompromise: Signing key compromised
    KeyCompromise --> Revoked: Isolate key and related tokens
    Expired --> [*]
    Revoked --> [*]
```

With self-contained JWTs, **revocation inside the AS does not automatically invalidate the token's signature** across all APIs. If an RS only validates signature, issuer, audience, and `exp`, signed tokens will keep passing verification until `exp` even after the user logs out or loses permissions.

Common strategies:

| Strategy | Implementation | Trade-offs |
| --- | --- | --- |
| **Short access token TTL** | Keep `exp` close to issuance time | Shrinks abuse window, does not block immediately; needs refresh mechanism |
| **`jti` denylist** | RS/authorizer checks blocked token IDs | Adds state/lookup; must retain denylist entries until token expiry |
| **Session/token versioning** | Token carries version; RS checks against trusted state source | Flexible per-session revocation, yet increases lookup or cache dependency |
| **Dynamic policy/permission lookup** | RS checks current permissions outside claims | Fresher permissions, adds latency and data dependency |
| **Introspection even for JWT** | RS queries issuer for token status | More centralized control; reduces local verification benefit |
| **Sender-constrained token** | Binds token to sender key/certificate | Reduces replay of copied tokens; does not replace permission revocation |

Do not confuse **refresh token rotation** with revoking access tokens. Rotation detects reuse of old refresh tokens and limits minting new access tokens; it **does not inherently invalidate** already-issued JWT access tokens.

### 9.2. How should lifetimes be designed?

No single TTL fits every system. Consider:

1. **Business sensitivity**: reading public data differs from transferring money or modifying permissions.
2. **Early revocation capability**: is there a denylist, introspection, or only waiting for expiry?
3. **Request rate and infrastructure**: overly short lifetimes can overload the token endpoint.
4. **Secure refresh capability**: where are refresh tokens stored, and are rotation/reuse detection enabled?
5. **Permission churn**: how quickly do accounts and roles change?

Illustrative example: a 10–15 minute access token limits post-theft exposure time, yet if **instant locking** upon fraud detection is required, a corresponding server-side mechanism is still mandatory.

### 9.3. Signing key rotation and JWKS

Authorization servers can use asymmetric key pairs and publish public keys in **JWKS** at a trusted endpoint. Rotation requires coordination:

1. Generate a new key in a secure keystore; keep the private key strictly at the issuer.
2. Publish the new public key so RSs can recognize it before the AS starts signing with it.
3. AS issues tokens with the new key and matching `kid`.
4. RS refreshes its JWKS cache per policy; uses `kid` to look up keys within the **trusted set**.
5. Remove the old public key only after tokens signed with it have expired or a suitable transition/revocation strategy is complete.

If a private key is compromised, trigger the incident response plan: disable signing with it, rotate keys, evaluate issued tokens, and decide how RSs block forged tokens. **Removing an old key immediately** may reject legitimate unexpired tokens; weigh and accept this impact during emergencies.

RSs must handle JWKS endpoint outages, expired caches, and unknown `kid` values safely. Never fetch keys from a token-specified URL and never "temporarily skip verification" to avoid downtime.

## 10. Theft, replay, and risk-limiting principles

### 10.1. Self-contained tokens are usually still bearer tokens

If an access token is **bearer**, any party holding it can send it to the API within its validity window unless sender binding exists. A validly signed JWT **does not prove** the request was sent by the original client or user.

Common leak sources:

- Malicious JavaScript (XSS) reading browser-stored tokens or calling APIs in session context.
- Tokens exposed via logs, traces, analytics, URLs, or debugging tools.
- Compromised app/proxy servers, memory dumps, or unprotected backups.
- Compromised mobile devices; tokens copied out of secure storage.

Defense-in-depth mitigations: TLS, keep tokens out of URLs, never log raw tokens, tighten TTL/scope/audience, harden storage, apply proper XSS/CSRF protections per architecture, protect signing keys, monitor anomalies, and revoke per policy.

### 10.2. Sender-constrained tokens

Some architectures use **mTLS** or **DPoP** to bind access tokens to the key holder. With DPoP, the client presents a signed proof binding the request to the key and attributes like HTTP method, URL, and timestamp; the server verifies the proof per profile and matches it against the key bound in the token.

This reduces the risk of **merely copying the token string** and replaying it from another device. Still, proof anti-replay, client key protection, accurate URL/method matching, and time/nonce checks remain required. If an attacker completely controls the client and key, binding is no longer an absolute barrier.

The `jti` claim in a JWT **does not** prevent replay on its own. A system wanting to detect reused tokens/proofs must track/check identifiers, nonces, time windows, or equivalent signals.

### 10.3. Preventing token confusion

Mistakes causing out-of-context token acceptance:

- Using an **ID token** whose `aud` is the client to call an API.
- Accepting a token meant for API A at API B just because they share an issuer.
- Accepting a self-signed well-formed JWT without verifying issuer/keys.
- Allowing tokens to dictate `alg`, `jku`, or key locations outside trusted config.
- Issuing overly broad tokens like `aud = all-services` with unrestricted scopes.

The core barrier is an **explicit token contract per resource server**: issuer, audience, token type, algorithms, required claims, scopes, and business policy.

## 11. Permissions changing while a token remains valid

Consider a multi-tenant admin application:

1. At 09:00, the AS issues a self-contained JWT for `user-42`, with `tenant_id = tenant-A` and `scope = reports:read`.
2. At 09:03, the user's report access is revoked in the database.
3. The token still has a valid signature and `exp` until 09:15.
4. At 09:05, the user sends that token to `GET /reports/quarterly`.

If the API only validates signature, expiry, and scope, the database revocation **may not have taken effect**. Handling options:

- Check current permissions at the report-serving layer, independent of token scopes.
- Use short-lived tokens if business tolerances permit the delay.
- Apply permission versions/denylists checked or synced with sufficiently short caches.
- Use introspection for high-risk endpoints when centralized status is needed.

In all approaches, define the **maximum acceptable revocation latency** and test it, rather than assuming self-contained JWTs auto-update permissions.

### 11.1. Object-level control (BOLA/IDOR)

A token with `orders:read` authorizes an operation category, **not automatically** every order. For request:

```http
GET /api/orders/900 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_DA_CAP>
```

The API must verify that `order 900` belongs to the right user or tenant per authoritative data. This prevents object-level authorization flaws even when the self-contained JWT is fully verified.

## 12. Operations, performance, and observability

### 12.1. Measure benefits rather than assuming JWT is always faster

The main benefit typically comes from avoiding per-request introspection round trips. Still, measure:

- Signature verification latency and JWKS caching at each RS.
- JWT size on the wire, especially with many claims and high API call rates.
- Refresh-token-to-access-token ratio and token endpoint load.
- Number of requests needing dynamic permission lookups despite self-contained tokens.
- Key reload frequency, JWKS cache health, and rotation impact.
- Time until revoked permissions take effect across all APIs.

Avoid stuffing large claims or thousands of permissions into a JWT just to skip one database query if it bloats request sizes, leaks info, and worsens permission staleness.

### 12.2. Safe auditing and logging

Log **metadata** for investigation, such as request ID, API name, normalized issuer, audience, result code, rejection reason, verified `kid`, policy version, verification timing, and policy-safe token ID info.

Avoid logging raw JWTs, refresh tokens, authorization codes, credentials, or payloads containing personal data. Audit logs across gateways, web servers, services, traces, and customer support platforms.

Signals worth monitoring include spikes in `invalid_signature`, `invalid_audience`, `expired_token`, `unknown_kid`, refresh reuse, tokens used from unusual locations, or denials following permission changes.

## 13. Mandatory tests for self-contained JWTs

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Valid token | Matching issuer, audience, signature, profile, and lifetime | Passes verification; proceeds to business authorization |
| Invalid signature | Tampered payload or signed with untrusted key | Reject |
| Wrong issuer | Token issued by a different AS | Reject |
| Wrong audience | Token for `billing-api` sent to `orders-api` | Reject |
| Wrong algorithm | `alg: none` or unconfigured algorithm | Reject |
| Unrecognized key | Unknown `kid`, external key URL | Reject and log safely |
| Expired/not yet valid | `exp` in the past or `nbf` in the future | Reject |
| Wrong token type | ID token/refresh token sent to business API | Reject |
| Insufficient scope | Token has `orders:read`, action is `orders:delete` | Reject |
| Wrong owner | Token has scope but accesses another user's order | Reject |
| Different tenant | Token for tenant A targets tenant B resource | Reject |
| Revoked permission | Permission withdrawn while token remains unexpired | Handled per defined revocation policy; not blindly allowed |
| Key rotation | Token signed by old unexpired key and new key | Behavior matches key transition plan |
| JWKS endpoint unreachable | Required trusted keys unavailable for verification | Do not skip verification; fail safely |
| Token leaked in logs | API errors, gateway traces | Logs contain no raw tokens/credentials |
| Replay | Reusing bearer token or DPoP proof per scenario | Behavior matches chosen binding/anti-replay mechanism |

### 13.1. Repeatable test procedure

In a test environment, generate **mock tokens signed with test keys** and configure an RS with the test issuer/JWKS. Perform:

1. Send a valid token to observe the happy path of verification and authorization.
2. Change `aud` while keeping the token validly signed to ensure the API blocks wrong-audience tokens.
3. Send an invalid-signature token, an expired token, and an ID token to verify each is rejected.
4. Change the resource ID to another user/tenant's data while keeping scope unchanged.
5. Simulate key rotation and JWKS outage; record caching and error-handling behavior.
6. Revoke permissions in the datastore while the JWT remains valid; measure how long before the API stops allowing access.
7. Inspect gateway/service logs after every test to confirm no raw tokens are printed.

Never use production tokens in documentation, online decoders, or test scripts that could leak data.

## 14. Scenario exercises

### Exercise A — Choosing tokens for three APIs

An e-commerce system has:

- `catalog-api` primarily reading public product data.
- `orders-api` handling user/tenant order data.
- `payment-api` executing sensitive operations requiring rapid permission revocation.

Propose whether each API should use **self-contained JWT**, **opaque token**, or **JWT combined with additional status checks**. For each choice, specify issuer, audience, scope, TTL, revocation policy, and where resource permissions are checked.

**Passing criteria:** do not treat JWT as absolute access rights; do not send orders tokens to payment; recognize payment needs stronger current-permission/revocation controls.

### Exercise B — Diagnosing a wrong-audience JWT error

Suppose a signed and signature-verified payload contains:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000900
}
```

The application sends the token to `billing-api`. Answer:

1. Can the API accept it just because the signature is valid?
2. Why doesn't `scope = orders:read` grant permission to call billing?
3. When calling billing is needed, what conditions must the new token meet?

**Hint:** billing must verify it is a valid audience; an access token must be issued by the AS for billing with appropriate scopes, and the API then evaluates business policy.

### Exercise C — Revoking permissions while a token remains valid

An employee's permissions are revoked at 10:00, yet an issued JWT access token remains valid until 10:20. The application requires administrative operations to be blocked immediately after 10:00.

Plan how **the RS sees revocation status on time**: choose denylist/permission versioning/dynamic permission lookup or introspection, weighing latency and caching requirements. Write three tests: right before revocation, right after revocation, and when the state source fails.

**Passing criteria:** plan does not rely solely on `exp`, does not fail open when permission cannot be verified, and states how revocation lag is tested.

### Exercise D — Handling suspected token theft

A web client discovers a JWT access token appearing in logs. Outline:

1. Places that may have received or stored a copy.
2. Properties that help limit blast radius: TTL, audience, scope, sender constraint.
3. Measures to revoke sessions/refresh tokens and block unexpired JWTs.
4. How to remediate the leak source in the gateway, app, and logging system.

**Passing criteria:** distinguish revoking refresh tokens from the validity of already-issued access tokens; never put raw exposed tokens into tickets or reports.

## 15. Self-check questions

**1. Must a self-contained token always be a JWT?** No. Signed JWT is a very common case, yet *self-contained* describes how a token carries and enables verification of info; JWT is a format.

**2. Can a signed JWT payload be read without the private key?** Yes. JWS headers and payloads are usually only Base64URL-encoded, not kept confidential by the signature.

**3. Why can a valid JWT still be rejected?** Because of wrong audience, expiration, wrong token type, insufficient scope, missing policy, or lacking permissions on the specific resource.

**4. Must a self-contained JWT call the authorization server on every request?** Usually not if the RS already has trusted keys and only needs to verify claims; however, the RS may still need JWKS refreshes, permission/revocation lookups, or business data.

**5. Does a token expiring in 15 minutes guarantee revoked permissions take effect immediately?** No. Relying solely on signature and `exp` allows the token to remain accepted until expiration.

**6. Does `jti` alone prevent token replay?** No. Appropriate monitoring/tracking or sender-constrained proofs are required.

**7. Should passwords or full user profiles be added to JWTs so APIs skip database queries?** No. That increases leakage and causes claims to go stale relative to current data. Issue only minimal claims per the token contract.

**8. Does using opaque tokens eliminate theft risk?** No. Opaque bearer tokens can still be abused if copied; they only differ in representation and status verification.

**9. Are signing key rotation and revoking a token the same thing?** No. Key rotation changes signing/verification material and can affect many tokens; revocation targets specific token/session validity per the designed mechanism.

**10. An OIDC ID token is a JWT—can an API accept it instead of an access token?** No. ID tokens are meant for OIDC clients and serve a different purpose. The RS must verify the exact token type and API audience.

## 16. Pre-production checklist for self-contained tokens

- [ ] Clearly defined **token type**, issuer, audience, client, and claims profile for each API.
- [ ] AS has secure issuance/signing; private keys are protected, with key rotation and incident response plans.
- [ ] RS uses a trusted JWT verification library, preconfigured issuer keys/JWKS, and an allowed-algorithms list.
- [ ] RS checks **signature, issuer, audience, lifetime, token type**, and mandatory claims before trusting token data.
- [ ] Scope checks and **resource/tenant-level authorization** are enforced after token verification.
- [ ] Payload contains only necessary claims; no passwords, hashes, refresh tokens, or unnecessary sensitive data.
- [ ] TTL is chosen proportional to risk; suitable session/token renewal and revocation policies exist.
- [ ] Maximum acceptable permission-revocation lag is defined and its mechanism tested.
- [ ] JWKS cache, old/new keys, network errors, and unknown `kid` tokens are handled safely.
- [ ] Tokens are transmitted over TLS, stored suitably for the architecture, and kept out of raw logs/URLs.
- [ ] Anti-replay controls match the risk model; if using DPoP/mTLS, sender bindings are fully verified.
- [ ] Tests cover invalid signatures, wrong issuer/audience, expiration, token confusion, scope, tenant, and revocation.

## 17. Standards for deeper study

- **RFC 7519 — JSON Web Token (JWT):** JWT structure and registered claims such as `iss`, `sub`, `aud`, `exp`.
- **RFC 7515 — JSON Web Signature (JWS):** representing and protecting digital signatures/MACs on content.
- **RFC 7516 — JSON Web Encryption (JWE):** representing and encrypting content.
- **RFC 8725 — JWT Best Current Practices:** avoiding algorithm flaws, token-type confusion, and out-of-context verification.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile, including identification and protocol claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** how resource servers query token metadata/status.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation request mechanism.

**Takeaway:** self-contained tokens help recipients **verify issued information** more independently. To decide whether to permit a request, the system must still verify **right issuer, right recipient, current validity, right token type, sufficient permissions, and right resource**, while having plans for permission changes or token exposure.
