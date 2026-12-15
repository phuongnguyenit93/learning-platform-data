# Token-Issuing Authorization Server

## 1. Objectives and Scope

The **Authorization Server (AS)** is the OAuth 2.0 component responsible for evaluating authorization requests and **issuing tokens** for clients to access protected resources. In systems with OpenID Connect (OIDC), the AS also acts as the **OpenID Provider**, authenticating users and issuing an **ID token** to the client when required by the OIDC flow.

After this lesson, you will be able to:

- Describe how an AS receives requests from a client, authenticates the parties, evaluates permission scopes, and decides to issue tokens.
- Distinguish **authorization code**, **access token**, **refresh token**, and **ID token** by recipient, purpose, and lifecycle.
- Explain the **Authorization Code + PKCE**, **Client Credentials**, and **Refresh Token Grant** flows across OAuth 2.0 endpoints.
- Determine how the AS configures `issuer`, `audience`, `subject`, `scope`, expiration, signatures, and revocation state for JWT or opaque tokens.
- Design protections when issuing, storing, rotating, verifying, and revoking tokens; know how to test scenarios involving stolen or replayed tokens.

This lesson focuses on the **token issuance responsibility of the authorization server**, within the context of a secure trust model and token lifecycle. The resource server (API) receives and validates the access token; the client receives and sends tokens according to their intended purpose. The components collaborate, yet they **do not share the same responsibility**.

## 2. Where Does the AS Fit in OAuth 2.0/OIDC?

An example: the order management application `orders-web` needs to call `orders-api` to view a user's orders.

| Component | Responsibility |
| --- | --- |
| **Resource owner** | The entity with authority over the data, typically the end user in an interactive flow. |
| **Client** | The application that requests authorization and holds/uses tokens according to policy, e.g., `orders-web`. |
| **Authorization server** | Authenticates the client when required, authenticates the user according to the flow, verifies the request/consent, and issues tokens. |
| **Resource server** | The service holding the data, e.g., `orders-api`, which validates the access token and enforces permissions on each resource. |

```mermaid
flowchart LR
    U["User"] -->|Login, grant permission| AS["Authorization server"]
    C["Client orders-web"] -->|Authorization request / code exchange / refresh| AS
    AS -->|Authorization code, access token, and other tokens per grant| C
    C -->|Authorization: Bearer access_token| RS["Resource server orders-api"]
    RS -.->|JWKS or introspection per configuration| AS
    RS -->|Data if authorized| C
```

**Trust boundaries are critical:**

- The AS only issues tokens after **verifying the client and the corresponding grant conditions**. For public clients (browser/mobile apps), `client_id` is an identifier, **not a secret or self-sufficient proof to authenticate the client**.
- A user logging in to the AS does not mean the client gets full access to every API. The AS must still enforce user permissions, client policy, granted scopes, and the token's intended recipient.
- The resource server does not trust a token merely because it was sent by the client. The RS must verify the token from a trusted issuer, and check audience, scope, and permissions on the specific resource.
- Clients must never receive the AS's private signing key. If access tokens are asymmetrically signed, the RS uses the **public key** to verify while the AS retains the **private key** for issuance.

The AS may authenticate users itself or federate with an external login system. Regardless of the login method, the AS's ultimate responsibility is to issue tokens only in accordance with policy, for the right recipient, and within the right scope.

## 3. What Must the Authorization Server Know Before Issuance?

Tokens cannot be safely issued based solely on a `username` or a `scope` string sent by the client. The AS requires a **client registration record** and an **issuance policy**.

| Attribute/Policy | Example | Role |
| --- | --- | --- |
| `client_id` | `orders-web` | Identifies the client; by itself it does not prove the identity of a public client. |
| Client type and auth method | Public + PKCE, or confidential + `client_secret_basic`, private_key_jwt, mTLS | Specifies what proof is required when calling the token endpoint. |
| Registered `redirect_uri` | `https://orders.example.test/callback` | Restricts the destination receiving the authorization code, validated by exact matching per standard policy. |
| Allowed grants | `authorization_code`, `refresh_token`, or `client_credentials` | Blocks clients from using unauthorized flows. |
| Allowed scopes | `orders:read`, `orders:write` | Caps the maximum permissions a client can request. |
| Allowed resources/audiences | `orders-api` | Prevents issuing tokens usable on APIs outside the permitted boundary. |
| Token lifetimes and format | Access 10 minutes, refresh 7 days (example) | Determines exposure risk, operational load, and revocation capability. |
| Consent/user permission policy | Allows user to consent to viewing orders, checks organization policy | Ensures granted scopes match proper authority. |
| Token protection policy | Rotate refresh tokens, DPoP/mTLS binding if supported | Reduces the risk of stolen tokens being reused. |

A **public client** cannot keep a long-term secret in a truly confidential place: JavaScript running in a browser and mobile apps distributed to users are examples. A **confidential client** such as a backend can keep credentials in a server environment and must authenticate with the AS using its registered mechanism. PKCE protects the **authorization code** against interception/injection attacks; PKCE does not turn a public client into a confidential client.

The AS should determine the **effective granted scopes** as the intersection of multiple conditions: registered client scopes, requested client scopes, resource owner permissions, and policy/consent. A request asking for `orders:*` does not automatically grant that permission if the client or user is not authorized.

## 4. Common Flow: Authorization Code + PKCE

The Authorization Code Flow separates user interaction/login in the browser from exchanging the code for tokens at the **token endpoint**. PKCE (Proof Key for Code Exchange, RFC 7636) binds the code request to the party exchanging the code, which is essential for public clients and also recommended for confidential clients.

### 4.1. Step-by-Step Walkthrough

```mermaid
sequenceDiagram
    autonumber
    participant U as User (browser)
    participant C as Client
    participant AS as Authorization server
    participant RS as orders-api
    C->>C: Generate code_verifier, code_challenge, state
    C->>U: Redirect to authorization endpoint
    U->>AS: GET /authorize with client_id, scope, redirect_uri, PKCE
    AS->>AS: Validate client, redirect_uri, grant, scope
    AS->>U: Prompt for login and consent if needed
    U->>AS: Complete authentication / consent
    AS->>AS: Issue short-lived, single-use authorization code
    AS-->>U: Redirect back to client with code, state
    U-->>C: callback?code=...&state=...
    C->>C: Verify state against initial session
    C->>AS: POST /token: code + code_verifier + client auth if required
    AS->>AS: Verify code, PKCE, client, redirect_uri, expiration
    AS-->>C: access_token (+ refresh_token/id_token if eligible)
    C->>RS: Send access_token matching audience
    RS-->>C: Result if token is valid and authorized
```

**Step 1 — The client generates per-request transaction values.** The client generates an unpredictable `code_verifier` using a cryptographically secure random source; from it, it derives `code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))` for the `S256` method. The client keeps `code_verifier` private for the transaction and sends `code_challenge` in the authorization request. The client simultaneously generates an unpredictable `state` bound to the session to prevent CSRF/callback flow confusion. In OIDC, if `nonce` is sent, the client must verify it against the received ID token.

**Step 2 — The client requests authorization.** Example URL wrapped across lines for readability:

```http
GET /oauth2/authorize?response_type=code
    &client_id=orders-web
    &redirect_uri=https%3A%2F%2Forders.example.test%2Fcallback
    &scope=openid%20orders%3Aread
    &state=<RANDOM_STATE>
    &code_challenge=<S256_CHALLENGE>
    &code_challenge_method=S256
HTTP/1.1
Host: auth.example.test
```

This illustrates the parameters; an actual HTTP request must be a valid URI on **a single line** with proper URL encoding. The `openid` scope turns the request into an OIDC flow; for a pure OAuth request that does not need an ID token, omit `openid`. Audience selection can come from the client registration policy, the `resource` parameter per Resource Indicators (RFC 8707) if supported by the AS, or another documented mechanism; never infer audience solely from scope names.

**Step 3 — The AS validates before issuing the code.** The AS verifies that the client is registered, the grant/response type is allowed, `redirect_uri` matches a registered URI, and the scopes are valid. Next, the AS authenticates the user, requests consent if needed, and applies policy. The AS creates a **confidential, short-lived, single-use authorization code** bound to `client_id`, `redirect_uri`, `code_challenge`, and the approved permissions. Do not log codes or tokens.

**Step 4 — The client receives the callback.** The AS redirects to the validated `redirect_uri`:

```http
HTTP/1.1 302 Found
Location: https://orders.example.test/callback?code=<AUTH_CODE>&state=<RANDOM_STATE>
```

The client verifies that `state` matches the value stored for the transaction. Reject unexpected callbacks, missing state, or state mismatches.

**Step 5 — The client exchanges the code at the token endpoint.** Example for a public client using PKCE without a `client_secret`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-web&code=<AUTH_CODE>&redirect_uri=https%3A%2F%2Forders.example.test%2Fcallback&code_verifier=<ORIGINAL_VERIFIER>
```

The AS verifies that the code is unexpired, unused, and issued to the corresponding client and redirect URI; it recomputes `code_challenge` from the verifier to match the value bound to the code. A **confidential client**, in addition to PKCE, must authenticate at the token endpoint using its registered method; client secrets must never appear in URLs or browser JavaScript.

**Step 6 — The AS issues tokens.** Typical JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`refresh_token` **may** be present if permitted by the grant, client type, and policy; this does not mean the AS must always issue a refresh token. For a valid OIDC request with `scope=openid`, the token response also includes `id_token` per OIDC. The AS must not return a refresh token or ID token simply because the client declared it wants one while bypassing policy.

### 4.2. Three Easily Confused Protection Layers

| Mechanism | What Bug/Attack Does It Mitigate? | Who Verifies? |
| --- | --- | --- |
| **PKCE (S256)** | Code interception/injection where an attacker without the verifier attempts to exchange the code for tokens. | **The AS** verifies the verifier during code exchange. |
| **state** | CSRF and confusion between the initiated authorization transaction and the received callback. | **The Client** verifies the callback value matches the initiated transaction. |
| **nonce** (OIDC) | Binds the ID token to the authentication request, reducing the risk of ID token substitution/replay. | **The Client** checks `nonce` in the ID token per OIDC. |

PKCE does not replace `state` in all designs, and `state` does not replace PKCE. **An authorization code is not an access token**: the client must not send the code to an API to access data.

## 5. Client Credentials: Issuing Tokens for Service-to-Service Calls

Not every token is issued on behalf of a user. In the **Client Credentials Grant**, a backend application trusted and authenticated by the AS uses the client's own identity to request permission to call an API.

```mermaid
sequenceDiagram
    autonumber
    participant C as orders-worker (confidential client)
    participant AS as Authorization server
    participant RS as inventory-api
    C->>AS: POST /token grant_type=client_credentials + client authentication
    AS->>AS: Authenticate client, verify allowed scope/audience
    AS-->>C: Short-lived access token
    C->>RS: Authorization: Bearer token
    RS->>RS: Verify issuer, audience, scope, and policy
    RS-->>C: Return data if authorized
```

Example token request, with a client registered to use HTTP Basic authentication:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_OF_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

The AS only grants `inventory:read` if this client is permitted to use that scope for `inventory-api`. **Client Credentials do not imply an end-user identity**; `sub` (if present) must be interpreted according to the token profile and machine-to-machine context. The resource server must not infer that a service token represents an action confirmed by any end user.

With Client Credentials, a **refresh token is typically not needed** because the confidential client can re-authenticate and request a new access token. If delegated user access is needed, choose an appropriate grant instead of abusing client credentials to bypass user authorization.

## 6. Refresh Token: Re-issuing Access Without Repeated Logins

An **access token** is used to call APIs; a **refresh token** is used to request new tokens from the **authorization server**. The resource server is not the recipient of refresh tokens. Refresh tokens usually have a longer lifetime than access tokens and therefore require stricter protection.

Example for a client permitted to use the Refresh Token Grant:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
```

The AS must verify:

1. The refresh token exists, is still valid, has not been revoked, and has not been reused against policy.
2. The refresh token was issued to the **current client**; confidential clients must authenticate properly, and public clients must apply corresponding protections.
3. Permissions, audience/resource, and scope in the new issuance **must not expand** beyond the previously granted permissions without a new valid authorization flow.
4. Session, user/organization policies, and risk signals may require re-authentication or denial.

**Refresh token rotation** replaces the old refresh token with a new one after each successful use; the old token is invalidated. If the old token reappears, that is a **reuse** signal potentially indicating token theft, and the AS must handle the entire related chain per policy (e.g., revoking the entire token family and forcing re-authorization). Concurrent refresh requests must be processed atomically so two uses cannot both succeed or produce ambiguous results.

```mermaid
flowchart TD
    T0["Valid refresh token RT-1"] --> R1["Client exchanges RT-1 for a new access token"]
    R1 --> C{"AS verifies token and client"}
    C -->|Valid| T1["Issue AT-2 + RT-2"]
    T1 --> X["Invalidate RT-1 in the same transaction"]
    X --> T2["Only RT-2 remains valid"]
    C -->|Invalid / expired / revoked| D["Reject token issuance"]
    X -.->|"RT-1 reused"| I["Detect reuse, handle token family"]
```

Refresh tokens can be bound to a client, device, or key using a sender-constrained token policy. Browsers, backends, and mobile apps have different storage requirements; never put refresh tokens in URLs, logs, repositories, or local storage unprotected against arbitrary scripts.

## 7. What Types of Tokens Does an AS Issue?

The token names describe **purpose**, which is distinct from **format**:

| Value | Where Used | Characteristics / Lifecycle |
| --- | --- | --- |
| **Authorization code** | Exchanged by client at the AS token endpoint | Short-lived, confidential, bound to client/redirect URI/PKCE, single-use. |
| **Access token** | Sent by client to the resource server | Carries permissions/scopes, audience, and expiration; can be JWT or opaque. |
| **Refresh token** | Sent by client to the AS token endpoint | Re-issues access tokens; can be rotated/revoked; usually longer-lived. |
| **ID token (OIDC)** | Verified by client/relying party to confirm login result | Usually a JWT with OIDC claims; primary audience is the client, not business APIs. |

A **JWT** is a format containing claims (typically signed using JWS); an **opaque token** is a string without a self-describing structure for the recipient. Both can represent an **access token**. A standard signed JWT is **not encrypted**: the signature proves integrity and issuer origin when verified properly; claims remain readable by anyone holding the token.

**Illustrative** JWT payload issued by the AS for `orders-api`:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "orders-web",
  "scope": "orders:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893453000,
  "jti": "at-unique-4d47b"
}
```

The timestamps above are sample data only, not current timestamps. The AS is responsible for issuing trustworthy, accurate, and minimal claims:

| Claim | What Does the AS Decide? | Dangerous Mistakes |
| --- | --- | --- |
| `iss` | Stable issuer, published via trusted metadata. | Tokens issued from an unfamiliar environment/issuer being accepted by another system. |
| `sub` | Token subject: user or client/service depending on grant and profile. | Assigning a user identity without authentication or confusing service identities. |
| `aud` | Target resource servers permitted to accept the token. | A token for `profile-api` being accepted at `orders-api`. |
| `scope`/`scp` | Approved scope, constrained by client/user/API. | Granting scopes broader than the approved request. |
| `iat`, `nbf`, `exp` | Issuance time, not-before time, expiration time. | Overly long-lived tokens or missing time checks. |
| `jti` | Unique identifier, useful for auditing or denylists. | Assuming `jti` alone prevents replay. |
| `client_id` and `cnf` (if used) | Recipient client and binding to a possessed key/certificate. | Using wrong client info or failing to enforce the corresponding proof. |

A JWT access token following a specific profile (e.g., RFC 9068) also has specific header/claim requirements such as type `at+jwt`; **the AS and RS must agree on the profile**, rather than issuing arbitrary JWTs and leaving the API to guess their meaning. An OIDC ID token has a different profile: the ID token's audience is the client (`client_id`), and the client verifies issuer, audience, timestamps, and `nonce` where applicable. **Do not use an ID token as an access token** at an API.

## 8. JWT Access Token vs. Opaque Access Token: Choosing an Issuance Format

### 8.1. Issuing JWTs

Typically, the AS:

1. Determines the approved policy, subject, scope, audience, and TTL.
2. Constructs the header and claims according to the implemented **access token profile**.
3. Signs the token with a private key and an allowlisted algorithm (e.g., an appropriate asymmetric signature scheme).
4. Publishes the public key via a trusted **JWKS endpoint** so resource servers can verify it.
5. Manages signing key lifecycle: stable `kid` during active use, rotation, co-existence of old keys as needed, and retirement of compromised keys per incident response plan.

Issuing JWTs allows the RS to verify signatures and claims locally, reducing network dependency on the AS per request. However, an unexpired JWT with a valid signature can still be used after logout/revocation if the RS **only** checks locally. Therefore, the system needs an appropriate TTL, and if near-instant revocation is required, it must use introspection, a denylist, revocation events, or a synchronized complementary control.

The AS must never reuse the same uncontrolled private signing key across all environments or distribute the private key to resource servers. Key, algorithm, and issuer configurations must be pinned from a trusted source; never accept `alg=none` or an arbitrary key URL specified by the sender inside the token.

### 8.2. Issuing Opaque Tokens

The AS generates a **cryptographically random, unpredictable value**, e.g., 256 bits of entropy, and stores the mapping between the token and authorization metadata in a protected state store. The resource server uses **token introspection** (RFC 7662) with an authorized identity to determine whether the token is still valid.

Example introspection response for a valid resource server:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893453000
}
```

A value with `active: false` must not be used to grant access. What metadata the AS returns to the resource server must follow the trust contract and least-information principle; never expose the introspection endpoint publicly to arbitrary callers.

The following Java snippet only illustrates an **entropy source** for generating opaque tokens, not a complete OAuth authorization server:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String newToken() {
        byte[] secret = new byte[32]; // 256 bits of entropy
        RANDOM.nextBytes(secret);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(secret);
    }
}
```

In production implementations, prefer **Spring Authorization Server** or a maintained, vetted identity/OAuth provider; do not cobble together a few lines of random token generation and assume authorization, client authentication, revocation, keys, and auditing are fully covered. For reference/refresh tokens, consider storing a secure hash instead of plaintext, and manage indexes and token store access permissions; never write tokens to logs.

### 8.3. Choosing a Format Based on Operational Requirements

| Requirement | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| API must self-verify if AS is temporarily unreachable | Reasonable if JWKS is reliably cached. | Requires introspection or bounded result caching. |
| Fast revocation awareness required | Needs external state beyond signature or short TTL. | Advantageous if introspection is not cached too long. |
| Do not want client to see claims | Plain signed JWT does not hide claims. | Appears only as a random string to the client. |
| Key management and large scale | Requires signing key management and consistent issuer/audience/profile. | Requires high-throughput, low-latency state store and introspection. |

**Neither format inherently protects against Bearer token theft.** Whether self-contained or reference-based, a token still requires proper audience, scope, TTL, and usage rules.

## 9. Metadata, Endpoints, and Enforcement Responsibilities

The URIs below are examples; actual paths depend on the authorization server and deployment metadata.

| Endpoint | Caller | Purpose |
| --- | --- | --- |
| `/oauth2/authorize` | Browser/client via user-agent | Initiates authorization request, authenticates user/consent, returns code. |
| `/oauth2/token` | Client | Exchanges code, refresh token, or client credentials for tokens. |
| `/.well-known/oauth-authorization-server` | Client/RS | OAuth Authorization Server Metadata (RFC 8414) if published by AS. |
| `/.well-known/openid-configuration` | OIDC client | OpenID Provider Configuration if AS supports OIDC. |
| `/oauth2/jwks` | Resource server / eligible client | Public keys used to verify signed JWTs. |
| `/oauth2/introspect` | Authorized resource server | Checks token status and metadata per RFC 7662. |
| `/oauth2/revoke` | Authorized client | Requests token revocation per RFC 7009 and AS policy. |
| `/userinfo` (OIDC) | Client with appropriate access token | Retrieves user claims per OIDC if supported by the provider. |

**Issuance, verification, and revocation** can occur across different endpoints. The AS must implement client authentication controls, rate limiting, auditing, HTTPS, credential leakage prevention, replay protection, and response minimization at each endpoint.

An invalid token request should receive a structured OAuth error. Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant"
}
```

Typical errors include `invalid_request`, `invalid_client`, `unauthorized_client`, `invalid_grant`, `unsupported_grant_type`, and `invalid_scope`. `invalid_client` typically indicates a client authentication failure and may require `401` with an appropriate challenge. The AS must not leak details such as "whether the user exists", secrets, tokens, datastore internals, or overly specific failure causes that aid attacker enumeration. For the authorization endpoint, only redirect errors to a **verified** `redirect_uri`; an invalid/unregistered URI must be handled locally at the AS rather than redirecting to an arbitrary target.

## 10. Java Example: Configuring Token Issuance Policy in Spring Authorization Server

Spring Authorization Server supports OAuth 2.0/OIDC endpoints, grants, and issuance mechanisms; the application must supply appropriate signing keys, issuer, client repository, login, consent, and token storage configurations. The example below illustrates **registering a confidential web client** with PKCE, allowed grants, and TTL/rotation. This is an **illustrative configuration snippet**, not a standalone runnable server.

```java
@Bean
PasswordEncoder passwordEncoder() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
}

@Bean
RegisteredClientRepository registeredClientRepository(PasswordEncoder encoder) {
    String secret = System.getenv("ORDERS_WEB_CLIENT_SECRET");
    if (secret == null || secret.isBlank()) {
        throw new IllegalStateException("Missing client credential");
    }

    RegisteredClient ordersWeb = RegisteredClient
        .withId(UUID.randomUUID().toString())
        .clientId("orders-web")
        .clientSecret(encoder.encode(secret))
        .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
        .authorizationGrantType(AuthorizationGrantType.REFRESH_TOKEN)
        .redirectUri("https://orders.example.test/callback")
        .scope("orders:read")
        .clientSettings(ClientSettings.builder()
            .requireProofKey(true)
            .build())
        .tokenSettings(TokenSettings.builder()
            .accessTokenTimeToLive(Duration.ofMinutes(10))
            .refreshTokenTimeToLive(Duration.ofDays(7))
            .reuseRefreshTokens(false)
            .build())
        .build();

    return new InMemoryRegisteredClientRepository(ordersWeb);
}
```

The Java types in the example belong to Spring Authorization Server/Spring Security and `java.time`, `java.util`; `import` statements are omitted to focus on policy.

- `requireProofKey(true)` requires PKCE for this client. The confidential client must still authenticate using the configured `CLIENT_SECRET_BASIC` mechanism during code exchange/refresh.
- `accessTokenTimeToLive` and `refreshTokenTimeToLive` define maximum TTLs per policy, **not a guarantee that every request will be issued a refresh token**.
- `reuseRefreshTokens(false)` specifies creating a new refresh token in the framework; production environments additionally require a durable authorization store, token reuse handling policy, anomaly detection, and revocation. Library defaults do not replace security response design.
- `InMemoryRegisteredClientRepository` is suitable for examples or testing. In real deployments, use a secure client registration store with migration/persistence, secret lifecycle, and auditing. Environment secrets should also be supplied via a secret manager; store only an appropriate hash/encoder for client secrets when matching is needed.
- You also need to configure **issuer**, JWK signing keys (when issuing JWTs), user authentication source, OAuth2 Authorization Server security filter chain, resource/audience mapping, consent, and business authorization. Do not treat this snippet as a complete configuration ready for the Internet.

For pure mobile/browser apps, register a public client with PKCE per framework guidance, and **never embed a confidential client secret** in user-distributed applications. For service-to-service, configure a separate confidential client with only `client_credentials` and the necessary API scopes.

## 11. Token Revocation, Logout, and Lifecycle Management

An access token's lifecycle can be visualized as follows:

```mermaid
stateDiagram-v2
    [*] --> Requested: Client sends valid request
    Requested --> Issued: AS verifies grant/policy
    Requested --> Rejected: AS denies
    Issued --> Active: Token becomes valid
    Active --> Expired: Reaches exp
    Active --> Revoked: Revocation / security condition
    Active --> Compromised: Exposure, replay, or abuse detected
    Compromised --> Revoked: Lock/revoke and handle session
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
```

**Logging out** of a user's login session at the AS does not automatically invalidate every issued JWT access token immediately. **Revoking a refresh token** generally prevents issuing new access tokens; however, unexpired access tokens already issued may still be accepted by an RS if revocation status is not checked. To satisfy an "immediate access cutoff" requirement, design upfront which RS receives revocation events, introspection, denylist, or equivalent controls.

Required operational measures:

- **Least privilege by default:** short-lived access tokens, refresh tokens only when needed, task-specific scopes, and API-specific audience.
- **Sender-constraining when appropriate:** DPoP (RFC 9449) or mTLS-bound access tokens (RFC 8705) require the AS to issue bound tokens and the RS to verify key/certificate proof. A `cnf` claim alone provides no protection if the RS does not verify the proof.
- **Store protection:** the AS keeps signing keys and client credentials in dedicated secure storage with restricted access; clients protect refresh tokens according to app type; the RS must not log full tokens.
- **Key rotation support:** publish new keys prior to use when planned, retain verification capability for old keys as long as required, and maintain an incident response plan if a private key is compromised.
- **Secret-free auditing:** log issuer, client ID, grant, issuance/rejection outcome, and correlation ID; never log authorization codes, access tokens, refresh tokens, verifiers, or client secrets.
- **Endpoint abuse protection:** HTTPS, rate limiting, CSRF and session fixation protection on login/consent, redirect URI controls, and anomalous retry detection.
- **Token source controls:** do not use the Resource Owner Password Credentials Grant for new designs; avoid the implicit flow when Authorization Code + PKCE can be used per modern OAuth security guidance.

Clock skew between AS/RS can affect `nbf` and `exp`; synchronize clocks and allow only a small, controlled clock skew margin rather than arbitrarily extending token lifetimes.

## 12. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| AS accepts `redirect_uri` from client without matching registration | Code/token redirected to attacker domain. | Enforce exact URI matching per client; reject redirects to invalid URIs. |
| Omitting PKCE or allowing multi-use codes | Intercepted/injected authorization codes can be exchanged for tokens. | PKCE S256, short code TTL and single-use, client/redirect binding. |
| Trusting `client_id` alone for public clients | Others can claim the same ID. | PKCE, redirect URI, and public-client-specific policies; never treat `client_id` as a secret. |
| Granting scopes as requested by client without approval | Privilege escalation. | Apply intersection of client policy, subject permissions, resource, and consent. |
| Issuing access tokens without restricted audience | Token misused at another service. | Set explicit audience and require RS verification. |
| Using ID token as access token | Resource server receives a token designed for the client. | Issue separate tokens matching exact purpose and profile. |
| Unrotated or improperly bound refresh tokens | Stolen token can mint access tokens for a long period. | Rotation, reuse detection, sender constraint if available, lifetime limits, and revocation. |
| Signing keys/secrets in source code or logs | Attackers can forge tokens or call the token endpoint. | Secret manager, asymmetric keys, least-privilege access, rotation. |
| Assuming JWT revocation takes effect immediately across all APIs | Old tokens continue working until expiration. | Short TTL and status-verification design when fast revocation is required. |
| Unprotected metadata/JWKS/introspection | Resource abuse or sensitive metadata leakage. | Expose minimally where designed to be public; protect sensitive endpoints with rate limits and RS authentication. |

## 13. Testing the Token Issuance System

An integration test suite should cover the **authorization endpoint, token endpoint, metadata/JWKS, introspection/revocation** (if implemented), and verification outcomes at the resource server.

| Scenario | Expected Outcome |
| --- | --- |
| Valid Authorization Code + PKCE, user authorized | AS returns single-use code and tokens with correct scope/audience. |
| `redirect_uri` not in registered list | AS rejects; does not redirect with code to that URI. |
| Missing/wrong `code_verifier` against challenge | Token endpoint returns error, issues no token. |
| Expired or already redeemed code | Cannot be exchanged for tokens again. |
| Invalid `client_id` or client authentication | Issues no token, appropriate error returned. |
| Client requests scope or audience exceeding policy | AS rejects or narrows to policy-permitted set; never silently grants broad permissions. |
| Valid Client Credentials with service scope | Issues access token for the right resource without impersonating an end user. |
| Refresh token of client A presented by client B | Rejected, issues no token. |
| Refresh token reused after rotation | Rejected and triggers corresponding reuse/revocation policy. |
| Refresh request attempts to escalate scope/audience beyond original grant | Rejects the expanded request. |
| AS issues JWT | Signature verifies against published JWKS, `iss`/`aud`/`exp` valid, `kid` managed. |
| AS issues opaque token | Introspection for authorized RS returns accurate `active` and metadata; revoked token returns inactive. |
| OIDC client sends valid `openid` request | Issues ID token matching client profile/audience; client checks nonce if sent. |
| Expiration, logout, revocation, or compromise | New tokens blocked per policy; issued tokens handled according to the designed revocation mechanism. |

During testing, use keys and credentials dedicated to the test environment. Never copy real tokens into fixtures, CI logs, bug reports, or HTTP traffic captures.

## 14. Case Study Exercise

A system has three applications: `orders-web` (user-facing client), `orders-worker` (scheduled backend), and `orders-api` (resource server).

**Requirements:**

1. `orders-web` needs to read a user's orders after they log in.
2. `orders-worker` only needs to read order processing status under the service's own permissions.
3. A user logs out and requires old access to be blocked as quickly as possible.

**Solution Approach:**

- For `orders-web`, use Authorization Code + PKCE, request `orders:read`, verify consent/user permissions, and issue an access token with audience `orders-api`. If using OIDC, also issue an ID token for `orders-web` itself; do not use the ID token to call the API.
- For `orders-worker`, register a separate confidential client and use Client Credentials, granting scopes solely for background jobs without embedding a non-existent end-user identity.
- For logout/fast revocation requirements, do not treat logout as invalidating all circulating JWTs. Limit TTL and choose introspection or an RS-enforced revocation mechanism; handle refresh tokens to prevent minting new tokens.
- For both clients, the resource server continues to verify the access token, audience, scope, and data permissions on the request. The `orders:read` scope alone does not permit reading everyone's orders.

**Key Takeaway:** The authorization server is the decision point that **issues tokens based on verified policy**. An access token's value comes from real permissions, accurate audience, appropriate lifetime, and how the RS validates it; a JWT or opaque string by itself does not turn a token into secure access.
