# OAuth 2.0, OIDC, and Machine-to-Machine

APIs often must serve both users logging in through applications and automated systems calling each other. A web app needs to access an API on behalf of a consenting user; an order-processing service needs to call an inventory service without any user sitting in front of a screen. These two scenarios have different identities, permissions, and credential lifecycles.

OAuth 2.0 provides a framework for granting bounded access via access tokens. OpenID Connect (OIDC) adds a user identity authentication layer on top of OAuth 2.0. For machine-to-machine (M2M) communication, OAuth 2.0 Client Credentials enables an application/service to authenticate itself and obtain a token intended for the target API. Choosing the right protocol and flow helps scope permissions, manage tokens, control acting on behalf of users, and reduce credential exposure risks.

Within the scope of API Security, OAuth/OIDC is one part of security design per endpoint and business flow. A valid token only shows that a caller has been verified or granted access within a certain scope; the API must still check functional permissions, data object permissions, properties, and business state.

After completing this lesson, readers will be able to:

- Distinguish OAuth 2.0 from OpenID Connect and understand the roles of access tokens and ID tokens.
- Identify components of an authorization flow and select the appropriate flow for user-facing applications.
- Describe the Authorization Code Flow with PKCE along with `state`, `nonce`, and redirect URI checks.
- Use Client Credentials for M2M communication, manage service identities, and limit permissions.
- Verify JWT or opaque tokens at the API, manage token lifecycles, and reduce token exposure risks.
- Integrate tokens with endpoint authorization, testing, and monitoring.

## 1. What Problems Do OAuth 2.0 and OpenID Connect Solve?

### 1.1. OAuth 2.0 Is an Authorization Framework

OAuth 2.0 allows a client to obtain limited access to protected resources without knowing the user's password. For example, a user grants a calendar app access to their event list; the app receives an access token with matching scopes to call the Calendar API. The user's password is handled by the authorization system and never shared with the client application.

OAuth 2.0 answers the question: **which resources is the client permitted to access, with what scope of permissions, and for how long?** OAuth 2.0 itself is not a user login protocol and does not define a standardized way for clients to receive user authentication identity information. One should not simply see an access token and conclude the user logged in under a specific authentication protocol.

### 1.2. OIDC Adds an Authentication Identity Layer

OpenID Connect is an identity layer built on top of OAuth 2.0. OIDC defines the ID token, user claims, and the UserInfo endpoint so clients can verify the authentication outcome. When requesting OIDC, clients typically send the `openid` scope along with optional scopes such as `profile` or `email`.

OIDC answers the question: **who is the user that authenticated with the identity provider?** After authentication, the client still uses the access token to call protected APIs. The ID token is issued to the client to prove the authentication event and carries identity information per the OIDC contract; do not use an ID token in place of an access token when calling a resource server.

| Component | Purpose | Typical Consumer |
|---|---|---|
| Access token | Present access rights to an API/resource server | Client sends to API |
| ID token | Carry authentication result and identity claims per OIDC | OIDC client verifies |
| Refresh token | Request a new access token when the old one expires, per authorization policy | Client sends to authorization server |
| Authorization code | Temporary code exchanged for tokens after the user completes the authorization step | Client sends to token endpoint |

Avoid naming variables generically as `token` for all token types. Clearly separating access tokens, ID tokens, and refresh tokens prevents sending the wrong token to the wrong system.

### 1.3. Roles in OAuth 2.0

- **Resource Owner:** typically the user who has the authority to grant access to their resources.
- **Client:** the application requesting access, such as a web app, mobile app, or backend service.
- **Authorization Server (AS):** authenticates clients/users, enforces authorization policies, and issues tokens.
- **Resource Server (RS):** the API protecting resources, receiving tokens and deciding whether requests may proceed.

In enterprise systems, the authorization server is typically an Identity Provider (IdP) or IAM platform. A product may deploy AS and RS within the same infrastructure, but their protocol roles remain distinct.

## 2. Choosing a Flow by Client Type and Required Identity

A flow is how a client obtains tokens. No single flow suits every application. Determine whether the client has an interactive user, whether the client can keep a secret, and whether the API needs user identity or service identity.

| Scenario | Typically Suitable Flow | Identity / Permissions Represented |
|---|---|---|
| Web app or mobile app with user login | Authorization Code + PKCE, often combined with OIDC | Authenticated user; client granted access per consent/policy |
| SPA calling APIs directly | Authorization Code + PKCE | User; SPA is a public client with no safe client secret |
| Backend service calling API with its own service identity | Client Credentials | Application/service identity, not an end user |
| Service needing to call API on behalf of a user | Suitable delegated flow or token exchange/on-behalf-of per platform | Service identity and user delegation context |
| Input-constrained device without a full browser | Device Authorization Grant when supported by IdP | User completes authentication on another device |

For new applications, prefer Authorization Code Flow with PKCE for user interactions and Client Credentials for M2M. Avoid legacy or high-risk flows such as Implicit Grant and Resource Owner Password Credentials (password grant). Never require clients to collect user passwords directly to exchange them for tokens.

## 3. Authorization Code Flow with PKCE

Authorization Code Flow separates user interaction from exchanging the code for tokens. The browser is redirected to the authorization server; after the user logs in and grants consent, the authorization server redirects back to the registered redirect URI with a short-lived authorization code. The client exchanges the code at the token endpoint over a back-channel.

PKCE (Proof Key for Code Exchange, RFC 7636) adds proof so only the client holding the original `code_verifier` can exchange the authorization code. PKCE is especially critical for public clients like SPAs and mobile apps; it should also be used for confidential clients. Choose the `S256` method and avoid `plain` whenever possible.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>C: Generate state, nonce, and code_verifier
    C->>C: Compute code_challenge = S256(code_verifier)
    C->>A: /authorize + client_id + redirect_uri + scope + state + nonce + code_challenge
    A->>U: Login and request consent
    U->>A: Authenticate / consent
    A->>C: Redirect to callback with authorization code and state
    C->>C: Match state
    C->>A: /token + code + code_verifier (+ client authentication if confidential)
    A->>C: Access token + ID token (+ refresh token if granted)
    C->>C: Verify ID token per OIDC
    C->>R: Call API with access token
    R->>R: Verify token and check permissions
    R-->>C: Resource response
```

### 3.1. Step 1: Generating Request Protection Parameters

Before redirecting, the client generates unpredictable random values:

- `state`: binds the callback response to the initiated login request, mitigating CSRF and response injection.
- `nonce`: a single-use value binding the received ID token to the current OIDC authentication session, reducing replay risk.
- `code_verifier`: a high-entropy random string kept secret by the client until the code exchange step.
- `code_challenge`: a value derived from the verifier and sent to the authorization endpoint. With `S256`, the challenge is the SHA-256 transformation per PKCE rules.

The client stores `state`, `nonce`, and `code_verifier` scoped to the exact transaction session and never shares them across login attempts. Never use a static value across all users.

### 3.2. Step 2: Redirecting the User to the Authorization Endpoint

Illustrative request:

```http
GET /authorize?
  response_type=code&
  client_id=web-portal&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

In practice, parameters are sent on a single encoded URL line. The authorization server checks `client_id`, redirect URI, client type, response type, scopes, PKCE, and related policies. The user authenticates with the authorization server and may be prompted for consent depending on policy and trust relationships.

Redirect URIs must be pre-registered and matched exactly according to authorization server rules. Do not use broad wildcards or accept arbitrary redirect URIs from untrusted parameters, as this can create open redirects and leak authorization codes.

### 3.3. Step 3: Receiving the Authorization Code

After completion, the authorization server redirects to the callback:

```text
https://app.example.com/oauth/callback?code=ONE_TIME_CODE&state=RANDOM_STATE
```

The client must compare the received `state` against the value stored in the session that initiated login. If missing or mismatched, reject the response and do not exchange the code. Authorization codes are short-lived, single-use, and bound to the client, redirect URI, and PKCE challenge. Do not log the code or full callback URL.

### 3.4. Step 4: Exchanging the Code for Tokens

The client sends a request to the token endpoint over HTTPS:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=ONE_TIME_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
client_id=web-portal&
code_verifier=ORIGINAL_CODE_VERIFIER
```

Confidential clients must also authenticate using their registered method, such as `client_secret_basic`, `private_key_jwt`, or mutual TLS. Public clients cannot keep a client secret safe; never embed secrets in JavaScript code, mobile binaries, or desktop apps and treat them as confidential.

If successful, the token endpoint may return an access token, ID token, and refresh token depending on scopes, client type, and policy. Clients must handle `invalid_grant`, expired codes, reused codes, or mismatched PKCE verifiers properly; never retry code exchange requests in an infinite loop.

### 3.5. Step 5: Verifying the ID Token and Calling the API

With OIDC, the client verifies the ID token before using identity information. Core checks include signature, `iss` matching the trusted issuer, `aud` containing the client ID, `exp` still valid, and `nonce` matching the login session value if sent. When multiple audiences exist, check `azp` per OIDC rules. Never merely decode a JWT and trust its claims, as JWT payloads are readable and not inherently verified.

When calling the API, the client sends the **access token**:

```http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

The resource server verifies the access token per the API contract and continues checking scopes, functional permissions, object permissions, and business rules. An API should not accept an ID token merely because it is also a JWT issued by the same IdP.

## 4. OIDC: User Authentication and Handling ID Tokens

OIDC defines how clients request authentication and receive identity claims. The `openid` scope is required to request OIDC; scopes like `profile`, `email`, `address`, or `phone` can request corresponding additional claims depending on the provider and consent.

### 4.1. Common Claims in ID Tokens

| Claim | Meaning |
|---|---|
| `iss` | Issuer that issued the token |
| `sub` | Stable identifier of the subject within the issuer's scope |
| `aud` | Audience, typically containing the client ID receiving the ID token |
| `exp` | Expiration time |
| `iat` | Issued-at time |
| `nonce` | Value binding the token to the authentication request when used |
| `auth_time` | Time when the user authenticated, if present |
| `acr` / `amr` | Information about authentication level or methods, if issued by the provider |
| `azp` | Authorized party when identifying the authorized client is needed |

Do not use email as the sole unique key if the system needs a stable identifier. Email addresses can change or be verified under varying policies. Combining `iss` and `sub` is generally the right subject identifier pair in OIDC; the uniqueness scope of `sub` depends on the issuer.

### 4.2. An ID Token Is Not an Access Token

An ID token targets the OIDC client and has the client as its audience. An access token targets the resource server/API and has a corresponding audience or resource per the authorization contract. The two tokens have different purposes and validations.

| Criterion | ID Token | Access Token |
|---|---|---|
| Used for | Client verifying authentication event and identity claims | Client accessing protected APIs |
| Audience | OIDC client | API/resource server |
| Primary verifier | OIDC client | Resource server |
| Content | Identity claims per OIDC | Permission or identity info per AS token profile |
| Sent to API as Bearer | No | Yes, if the API accepts that token type |

An API accepting an ID token in place of an access token may mistakenly accept a token whose audience is not intended for that API. This is an audience validation and token-type distinction failure, not just a signature verification issue.

### 4.3. UserInfo and Profile Data

The OIDC UserInfo endpoint returns claims about the user when the client sends a valid access token. The client must verify that `sub` in UserInfo matches `sub` in the session's ID token. Request and store only claims genuinely needed for functionality; do not assume `profile` or `email` scopes entitle the app to store all data indefinitely.

OIDC standardizes authentication and claim exchange, but business data access permissions are still decided by the API and application policies. Having an email or role claim in an ID token does not automatically prove the user may read all orders.

## 5. Machine-to-Machine with Client Credentials

In M2M, a service calls an API using its own identity. For example, `order-service` calls `inventory-service` to check stock levels. There is no end user directly granting consent on every request; the authorization server issues a token based on the registered client identity and system policy.

The Client Credentials Grant uses `grant_type=client_credentials`. The client authenticates at the token endpoint with its registered credential while requesting needed scopes.

```mermaid
sequenceDiagram
    participant S as order-service (Client)
    participant A as Authorization Server
    participant I as inventory-service (API)
    S->>A: POST /token (client authentication, grant_type=client_credentials, scope=inventory.read)
    A->>A: Verify client and issuance policy
    A-->>S: Access token intended for inventory API
    S->>I: GET /inventory/sku-100 (Bearer token)
    I->>I: Verify token, audience, scope, and policy
    I-->>S: Inventory result
```

### 5.1. Client Credentials Request

Illustrative example when a client uses HTTP Basic to authenticate at the token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_ID_AND_SECRET
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

The authorization server verifies the client ID and credential, checks whether the client is permitted to use this grant, and checks whether the scopes fall within the issuance policy. The response typically contains an access token and `expires_in`; Client Credentials normally does not issue a refresh token. When the token expires, the client re-authenticates to request a new access token.

### 5.2. Service Identity Differs from User Identity

An access token from Client Credentials represents the client/service. It does not prove that a specific user logged in or consented to the operation. If `order-service` uses its own token to call inventory, the target API must understand these are the permissions of `order-service`.

If business logic requires `order-service` to perform an operation on behalf of user A, preserve the user's authorization context via a delegated flow or platform-supported token exchange/on-behalf-of mechanism. Do not replace user context with a broad-permission M2M token and assume the action still carries that user's permissions.

### 5.3. Limiting Permissions Between Services

Each service should have its own client identity, minimum scopes, and audience matching the target API. Example:

| Client Identity | Target API | Granted Scopes |
|---|---|---|
| `order-service` | Inventory API | `inventory.read`, `inventory.reserve` |
| `reporting-service` | Orders API | `orders.read` |
| `notification-service` | Profile API | `profile.contact.read` |

Do not use a single shared client ID/secret across all microservices. If one credential leaks, distinct identities allow revoking it or limiting blast radius. The target API must still check scopes and object/tenant permissions; the `orders.read` scope does not necessarily allow reading all orders.

## 6. Client Authentication and M2M Credential Management

Client authentication verifies that the application requesting a token is a registered client. It differs from user authentication via OIDC. Choose a method suited to the client type and infrastructure capabilities.

| Method | Description | Security Notes |
|---|---|---|
| `client_secret_basic` | Client sends ID/secret via HTTP Basic at token endpoint | Use only over TLS; secrets must have high entropy, be stored in a secret manager, and rotated |
| `client_secret_post` | Client sends secret in form body | Limit usage if stronger client auth methods exist; avoid logging bodies |
| `private_key_jwt` | Client signs a JWT assertion using a registered private key | Private key is never sent; manage `kid`, assertion expiry, and key rotation |
| Mutual TLS | Client proves possession of client certificate during TLS handshake | Requires certificate lifecycle management and consistent proxy/TLS layer config |

For workloads running on cloud or Kubernetes, prefer workload identity/federation or short-lived credential issuance when supported by the platform. This reduces reliance on static secrets embedded in images or config files. If secrets must be used, store them in a secret manager with narrow read permissions, rotate them periodically, and maintain a revocation process for suspected leaks.

Never put client secrets in repositories, Docker images, browser JavaScript variables, mobile apps, or CI logs. A public client cannot keep a secret confidential merely through encryption or code obfuscation.

## 7. Access Tokens: JWT and Opaque Tokens

OAuth 2.0 does not mandate that access tokens use the JWT format. An authorization server can issue self-contained JWTs or opaque tokens—strings without a client-readable claim structure.

### 7.1. JWT Access Tokens

A JWT typically consists of a header, payload, and signature. The payload can be decoded without any secret, so never place passwords, private keys, or confidential data in claims just because the token is signed. Signatures protect integrity; they do not automatically encrypt contents.

The resource server must verify at least:

- Valid signature per trusted issuer and key; allow only configured algorithms, and reject `alg=none` or algorithms chosen arbitrarily by the token.
- `iss` matches the configured issuer.
- `aud` contains the exact API/resource server processing the request.
- `exp` is not expired, and `nbf` is already effective if that claim is used.
- Token type/profile, client, or subject matches the endpoint type and policy.
- Scopes/authorities are sufficient for the operation; required claims have valid types and values.

When using JWKS, the API fetches public keys from a trusted endpoint configured per issuer, selects the matching key via `kid`, and caches it per policy. Never trust `jku`, `x5u`, or key URLs provided by an untrusted token. Handle key rotation, cache misses, and key refresh timeouts properly.

### 7.2. Opaque Access Tokens and Introspection

With opaque tokens, the resource server typically calls the authorization server's introspection endpoint to check whether the token is active and receive metadata such as subject, client, scope, or audience per the system's profile. The introspection endpoint must be protected by client authentication and allow queries only from registered resource servers.

Introspection results can be cached briefly to reduce load, but long TTLs delay token revocation. Balance latency, availability, and revocation requirements. When the AS is unreachable, the API needs a fail-closed policy aligned with resource sensitivity.

### 7.3. Do Not Confuse Decode with Validate

Being able to read a JWT payload does not prove the token is valid. For instance, code that only calls `decode()` and reads `sub` or `scope` without verifying signature, issuer, audience, and expiration allows attackers to forge payloads. Always use vetted libraries and configure explicit validators.

## 8. Scopes, Audience, and Business Permissions

Scopes express the range of permissions granted to a client in relation to an API. For example `orders.read`, `orders.create`, or `inventory.reserve`. Scopes should be named after actions and resources, accurately documented, and adhere to least privilege.

A scope is not necessarily equivalent to a user role. Someone with the `MANAGER` role in an app might still receive only the `orders.read` scope for a particular client; conversely, a service with `inventory.reserve` can only perform that action within the data scope permitted by policy.

Audience restricts which resource server a token is intended for. If a token is issued for the Orders API, the Inventory API should not accept it merely because the signature was issued by the same issuer. Configure appropriate audience/resource indicators and check `aud` at the API.

After verifying the token, the API must continue evaluating:

1. Functional permissions: does the caller have the scope/authority to call the endpoint?
2. Object permissions: does the caller have rights over the specific record, tenant, account, or resource?
3. Property permissions: which data fields may the caller read or modify?
4. Business rules: does the current state allow the action, and are separation of duties or additional conditions satisfied?

Do not pack all administrative permissions into long-lived tokens just to save lookup calls. Permissions can change while a token remains valid; for sensitive operations, consider re-checking current policies at the resource server.

## 9. Token Lifecycle and Token Protection

### 9.1. Short-Lived Access Tokens

Bearer access tokens can be used by whichever party possesses them. Keep token lifetimes appropriately short relative to risk and UX; exact lifetimes depend on sensitivity, architecture, and token refresh capability. Do not issue broad-scoped, long-lived tokens when a client needs only a minor operation.

Self-contained JWTs are difficult to revoke immediately if APIs only verify signatures offline. Risk mitigation strategies include short lifetimes, `jti` denylists for urgent revocations, introspection, or sender-constrained tokens. Understand the trade-offs between availability and revocation latency.

### 9.2. Refresh Tokens

Refresh tokens are used to request new access tokens without requiring the user to log in again immediately. They are high-value credentials requiring stricter protection than access tokens:

- Issue only to clients and scenarios allowed by policy; do not assume every client needs a refresh token.
- Store securely, limit scope/resources, and bind to the corresponding client and session/grant.
- For public clients, apply refresh token rotation or appropriate sender-constrained mechanisms; detect reuse of old refresh tokens to identify potential theft.
- Revoke refresh tokens when the user logs out, revokes consent, the account is locked, or an incident occurs per policy.
- Never record refresh tokens in logs, analytics, URLs, or error reports.

Client Credentials normally does not use refresh tokens; when an access token expires, the service obtains a new token via client authentication.

### 9.3. Reducing Token Theft Risk

- Transmit tokens only over HTTPS using the `Authorization: Bearer` header; never put tokens in URLs.
- Never log tokens in logs, tracing, exceptions, crash reports, or telemetry. Mask sensitive headers at proxies and API Gateways.
- Restrict client-side token storage. For web apps, consider a Backend-for-Frontend (BFF) holding tokens server-side and issuing properly configured `HttpOnly`, `Secure`, `SameSite` session cookies; BFFs still require CSRF protection. If an SPA holds tokens, avoid storing long-lived credentials where JavaScript can read them during XSS.
- For mobile/native apps, use the system browser/external user-agent for login and PKCE; never embed client secrets.
- Consider sender-constrained tokens such as mTLS or DPoP when risk and the ecosystem support them. DPoP binds tokens to a client key at the application layer; mTLS binds them to a client certificate at the TLS layer.
- Maintain detection, revocation, and rotation procedures when tokens/credentials are exposed.

## 10. Integrating OAuth/OIDC with APIs and Spring Security

A Spring Boot resource server is typically configured to verify JWTs issued by a trusted issuer. The configuration below illustrates declaring an issuer and audience; exact details depend on Spring Security version and how the provider issues tokens.

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/issuer
```

The application must add an appropriate audience validator, map scopes to authorities, and enforce endpoint policies. Illustrative example:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    OrderResponse get(@PathVariable UUID id,
                      @AuthenticationPrincipal Jwt jwt) {
        String subject = jwt.getSubject();
        return orderService.getOrderVisibleTo(subject, id);
    }
}
```

`SCOPE_orders.read` illustrates only functional permission mapped from a scope. `orderService.getOrderVisibleTo` must still verify the object, tenant, and business conditions. In real applications, do not assume `sub` is an internal user ID if the issuer may issue subjects under a different namespace; map identities according to the issuer and system conventions.

For opaque tokens, Spring Security can use opaque token introspection instead of a JWT decoder. In that case, configure the client so the introspection endpoint verifies tokens, and ensure the resource server handles timeouts, caching, and AS unavailability per policy.

Do not simply configure `issuer-uri` and consider API security complete. Explicitly verify issuer, audience, algorithms/signatures, expiration, scope mapping, token type, object permissions, and error handling.

## 11. Authentication and Authorization Error Codes

APIs should distinguish authentication errors from authorization errors according to contract:

| Scenario | Typical Response | Meaning |
|---|---|---|
| Missing bearer token or invalid token | `401 Unauthorized` | Request lacks accepted authentication credentials; typically includes `WWW-Authenticate: Bearer` |
| Expired token or wrong audience/issuer | `401 Unauthorized` | Token is invalid for this API |
| Valid token but missing functional scope/permission | `403 Forbidden` | Caller is authenticated but lacks sufficient permissions |
| Has scope but lacks permission on object | `403` or `404` per policy | Access denied; may hide object existence |
| Authorization server temporarily unavailable | Dependency error per policy, typically `5xx` if safe verification is impossible | Verification failure must never be treated as a valid token |

Do not return internal details such as which key failed, sensitive claims, or IdP configuration. Return generic error codes to clients and record sanitized causes in security logs. Never fall back to granting access when introspection or signature verification fails.

## 12. Testing and Monitoring OAuth/OIDC/M2M

Testing must cover both happy paths and forged or expired tokens/requests.

### 12.1. Testing Authorization Code + PKCE and OIDC

- Unregistered or partially mismatched redirect URIs must be rejected.
- Missing, wrong, or reused `state` must not create a valid login session.
- A `code_verifier` that does not match `code_challenge` must cause token exchange to fail.
- Expired or already-used authorization codes must not be exchangeable again.
- ID tokens with invalid signatures, issuers, audiences, expirations, or nonces must be rejected.
- ID tokens must not be accepted as access tokens at the resource server.
- Verify logout, refresh token rotation, reuse detection, and policy-based revocation.
- Verify callbacks do not create open redirects and do not leak codes/tokens via logs or referrers.

### 12.2. Testing Client Credentials

- Wrong client ID/secret, revoked secrets, or invalid assertions/certificates must be rejected.
- Clients not registered for the Client Credentials grant cannot use that grant.
- Out-of-policy scopes, wrong audiences, or tokens intended for other APIs must be rejected.
- Service A cannot use service B's credentials or service B's permissions.
- M2M tokens must not be treated as end-user identities.
- Credential rotation and revocation take effect within the expected window.

### 12.3. Testing the Resource Server

- JWTs with invalid signatures, disallowed `alg`, nonexistent `kid`, wrong issuer/audience, or expired timestamps are rejected.
- Inactive opaque tokens or introspection errors are handled fail-closed per policy.
- Valid tokens missing scopes, targeting the wrong tenant, or accessing another user's object are still rejected.
- Tokens with read scopes cannot perform write/delete/approve operations.
- The API does not leak tokens, sensitive claims, or `Authorization` header contents in logs and responses.

### 12.4. Monitoring

Track failed token exchange rates, `invalid_client`/`invalid_grant` errors, refresh token reuse counts, signature/audience errors, `401`/`403` requests, clients/services calling out-of-scope endpoints, and introspection timeouts. Logs should record controlled client IDs or service identities, issuer, audience/route, scope decisions, request ID, and outcome; never log raw access tokens, refresh tokens, client secrets, or assertions.

When credential exposure is detected, identify affected clients/services, revoke or rotate credentials, restrict scopes/audiences, assess how long issued tokens remain valid, and inspect access logs. For incidents involving refresh tokens, consider revoking the entire associated token chain/grant as supported by the authorization server.

## 13. Design and Review Checklist

- [ ] Determined whether the API requires user identity, service identity, or both.
- [ ] Uses OAuth 2.0 for authorization and OIDC when the client needs user authentication.
- [ ] Uses Authorization Code + PKCE for interactive apps; avoids Implicit or password grant for new systems.
- [ ] `state`, `nonce`, and `code_verifier` are randomly generated and validated against the proper session.
- [ ] Redirect URIs are pre-registered and matched exactly; callbacks do not create open redirects.
- [ ] ID tokens are verified only by OIDC clients; APIs use access tokens intended for the exact audience.
- [ ] M2M uses Client Credentials or suitable workload identity; each service has its own client identity.
- [ ] Client authentication uses an appropriate method; secrets/private keys are not in source code or images.
- [ ] Least-privilege scopes and audiences are restricted to the right resource server.
- [ ] Resource server verifies signature/issuer/audience/exp/nbf/token type and scopes per contract.
- [ ] Opaque token introspection has proper authentication, timeouts, and caching.
- [ ] Refresh tokens are protected, with rotation/reuse detection/revocation designed where needed.
- [ ] Tokens do not appear in URLs, logs, tracing, or telemetry.
- [ ] API still checks functional, object, property permissions, and business state after token verification.
- [ ] Tests exist for invalid tokens, missing permissions, wrong audiences, M2M tokens, and revocation scenarios.
- [ ] Monitoring covers token exchange, refreshes, authentication failures, and anomalous service behavior.

## Conclusion

OAuth 2.0 provides bounded access delegation; OIDC adds user identity verification for clients; Client Credentials provides application identity for M2M communication. Authorization Code + PKCE suits interactive user flows, while M2M requires separate credentials, least-privilege scopes, and API-specific audiences. Regardless of the flow used to issue a token, the resource server must still verify the token and enforce policies by endpoint, data object, property, and business workflow. This turns tokens into one layer of an API security architecture rather than treating tokens as absolute access.
