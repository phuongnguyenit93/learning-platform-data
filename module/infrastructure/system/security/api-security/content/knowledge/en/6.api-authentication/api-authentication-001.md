# Authentication Identifies Who the Client or User Is

When a request arrives at an API, the server needs to know who is sending that request. The caller may be a logged-in user, a mobile application, an internal service, a partner, or an automated process. **Authentication is the process of verifying identity proof to determine the principal behind a request.** A principal is an entity recognized by the system, such as a user, service account, or client application.

For example, a sales application sends a request:

```http
GET /api/orders
Authorization: Bearer eyJ...
```

The API must verify the accompanying credentials, determine who or which client the token was issued for, and check whether the token is still valid and issued by a trusted party. After successful authentication, the API can create a security context attached to the request. Subsequent authorization steps will decide which orders that principal is allowed to read or what actions it can perform.

This is a critical boundary of API security: **authentication answers "who is calling?"; authorization answers "what is this principal allowed to do?".** Successful login does not imply permission to access every endpoint or every data object.

## 1. Principal, Credentials, and Identity Proof

Three concepts must be distinguished:

- **Identity:** information representing a user, client, or service in the system. For example: `user-42`, `billing-worker`, or `mobile-app`.
- **Credential:** a secret or proof used to prove an identity. For example: password, API key, access token, certificate, or request signature.
- **Principal:** an identity that has been verified by the system and placed into the security context to process the request. A principal can carry verified attributes such as issuer, subject, client ID, authentication time, or authentication method.

A self-asserted string sent by the client such as `X-User-Id: user-42` must not be treated as a principal. That header is merely input data until verified by a trusted mechanism. If an API receives identity headers from an API gateway, it must ensure requests cannot bypass the gateway, the gateway strips any headers of the same name sent by the client, the connection between the gateway and the service is protected, and the service only trusts headers from an authenticated source.

### 1.1. User Authentication and Client Authentication Are Different

A request may represent a user or the application itself:

| Principal Type | Example | What Does the System Want to Verify? |
|---|---|---|
| User | `user-42` | Which account is currently using the application? |
| Client application | `mobile-app` | Which application is sending the request? |
| Service account | `invoice-worker` | Which process or server-side service is calling? |
| Partner integration | `partner-acme` | Which integration partner is using the API? |
| Workload identity | A workload running in a cluster or cloud | Which platform-assigned workload identity did the request come from? |

Client authentication does not automatically authenticate the end user. For example, a mobile app's API key can identify the registered application, but it does not prove that the person holding the phone is `user-42`. Conversely, an access token issued to a user may also carry information about the client that requested the token. The system must clearly define whether it is authenticating a user, a client, or both.

### 1.2. Identities Must Be Stable and Come from a Trusted Source

Do not use email addresses or display names as primary identifiers if the system allows users to change them. With OpenID Connect, the pair `iss` (issuer) and `sub` (subject) forms the basis for identifying a user within the scope of an issuer. Two different issuers can assign the same `sub` value to two different accounts, so comparing `sub` alone is not sufficient.

For machine clients, use a system-managed client identifier or service account. Do not use a process name, hostname, or an arbitrary header as proof of identity unless there is a verification mechanism binding it to a real workload.

## 2. Where Does Authentication Happen in a Request?

An API typically receives credentials at the gateway or resource server. The authentication component validates the credentials and creates a principal context for the request. Only then does the application handle authorization, validation, and business logic.

```mermaid
flowchart TD
    C["Client: user / app / service"] -->|HTTPS request + credential| G[API Gateway or API]
    G --> P[Parse credential type]
    P --> V{Valid credential?}
    V -->|No| E[401 Unauthorized]
    V -->|Yes| I[Create principal / security context]
    I --> A[Authorization: check permissions]
    A --> B[Validation and business rules]
    B --> D[(Data / service)]
```

The authentication workflow can include the following steps:

1. Determine which credential types are accepted by the endpoint, such as bearer access token, API key, or client certificate.
2. Extract the credential from the location specified by the protocol. For bearer tokens, the `Authorization` header is typically used; do not accept tokens arbitrarily from multiple different locations.
3. Verify the proof: signature, secret, certificate chain, token status, or request signature depending on the mechanism.
4. Verify the context: issuer, audience, expiration, client, token type, and other required conditions.
5. Map the result to a stable principal, attach it to the request, and record the required authentication method.
6. If the credential is invalid, expired, revoked, or not intended for this API, reject the request before executing business logic.

Never construct a principal from unverified claims. Being able to decode a JWT does not mean its signature is valid or its contents are trustworthy.

## 3. Common Authentication Methods

Each method has a different trust model, operational behavior, and limitations. Choosing a mechanism should be based on the client type, data sensitivity, ability to store secrets, and credential revocation requirements.

### 3.1. API Key

An API key is a credential string issued by the system to an application or partner. The client sends the key in a designated header, for example:

```http
GET /api/catalog
X-API-Key: ak_live_7f...
```

The API looks up the key, identifies the owning client, and checks the key's status. API keys are suitable for certain simple machine-to-machine integrations, identifying a project, or applying per-client quotas. However, an API key is typically a bearer secret: anyone who obtains the key string can use it.

Principles for protecting API keys:

- Generate keys with high entropy using a cryptographically secure random number generator; do not use sequential IDs or predictable values.
- Display the full secret only upon creation; store it securely and prefer storing a hash/HMAC digest so it can be compared without keeping the plaintext secret.
- Use a non-secret key ID or prefix to look up the record; do not use that prefix in place of the secret.
- Bind the key to a specific client, scope, quota, environment, and expiration; apply least privilege.
- Transmit the key over HTTPS in a header; do not put the key in the URL, query string, frontend source code, or logs.
- Support disabling, rotating keys, and viewing usage history. When key exposure is suspected, revoke the old key; removing it from current files does not invalidate an exposed key.

API keys embedded in JavaScript or mobile apps should not be considered secret. Users can extract the key from the bundle, memory, or traffic of their own device. For public clients, a key may help identify the application or enforce quotas, but it cannot independently prove the end user's identity and does not replace user login.

### 3.2. HTTP Basic Authentication

Basic authentication sends a Base64-encoded username/password pair in a header:

```http
Authorization: Basic dXNlcjpwYXNzd29yZA==
```

Base64 is only encoding, not encryption. Anyone who can read the header can recover the username and password. If Basic authentication is used, it must be protected by TLS, avoided in credential logs, and considered only in controlled environments, typically simple integrations or legacy systems.

For password-based login, the server must compare the password against a password hash generated by a dedicated password hashing algorithm such as Argon2id, bcrypt, scrypt, or PBKDF2 with appropriate parameters. Each password needs a random salt; do not encrypt passwords reversibly, and do not use a fast hash like plain SHA-256 to store passwords. Brute-force rate limiting, credential stuffing detection, and a secure password reset flow are required.

### 3.3. Session Cookie

In a session-based model, after a user logs in successfully, the server creates a session and sends a session identifier in a cookie:

```http
Set-Cookie: __Host-session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

On subsequent requests, the browser automatically sends the cookie. The server uses the session ID to look up session state and identify the user. A session ID is a bearer credential; if stolen, an attacker can hijack the session.

Required measures include:

- Use `Secure`, `HttpOnly`, appropriate `SameSite` configuration, and restricted `Path`/`Domain`; the `__Host-` prefix can help bind the cookie to the host according to browser rules.
- Generate random, sufficiently long session IDs; do not put user information or permissions inside the session ID value.
- Rotate the session ID after login or authentication step-up to prevent session fixation.
- Enforce idle and absolute timeouts; revoke sessions on logout, password change, or detected risk.
- For state-changing requests using automatically sent cookies, implement appropriate CSRF protection. `SameSite` is helpful, but it should not be assumed to be the sole protection for every architecture.

Session cookies suit web applications with backend-managed sessions or the Backend for Frontend (BFF) pattern. If an API is called by multiple client types, clearly define which clients authenticate via session cookies and how CSRF is mitigated.

### 3.4. OAuth 2.0 and OpenID Connect

OAuth 2.0 is an authorization framework that allows a client to obtain an access token to call a resource server. OpenID Connect (OIDC) adds a user identity layer on top of OAuth 2.0, in which an ID token provides user authentication information to the client.

Common roles:

- **Resource Owner:** typically the user who owns the data.
- **Client:** the application requesting access.
- **Authorization Server / OpenID Provider:** authenticates the user or client and issues tokens.
- **Resource Server:** the API that receives the access token and validates it before serving the request.

#### Authorization Code Flow with PKCE

This is the common choice for user-facing applications, including web apps, native apps, and public clients. PKCE binds the authorization code exchange step to the client that initiated the flow, reducing the risk of a stolen code being reused.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client App
    participant AS as Authorization Server
    participant API as Resource API
    U->>C: Start login
    C->>AS: Authorization request + code_challenge
    AS->>U: Authenticate user and request consent if needed
    U->>AS: Complete authentication
    AS-->>C: Authorization code via redirect URI
    C->>AS: Code + code_verifier
    AS-->>C: Access token (and ID token if OIDC)
    C->>API: Request + access token
    API->>API: Verify token and build principal
    API-->>C: API response
```

The client must validate `state` to prevent CSRF in the redirect flow and use `nonce` when applying OIDC to bind the ID token to the login request. Redirect URIs must be registered precisely; avoid broad wildcards or arbitrary redirects.

#### Client Credentials Flow

Client Credentials is used when a server-side application calls an API using its own identity, not representing an interactive user. The client authenticates with the authorization server using an appropriate mechanism, such as a client secret, private key, or certificate, and receives an access token with restricted scope/audience.

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

Client secrets must not be placed in frontends, mobile apps, or any public client where they can be extracted. Where supported by the workload, consider private-key JWT, mTLS, or workload identity instead of a long-lived static secret.

#### Access Tokens and ID Tokens Are Not Interchangeable

- **Access token:** issued for a client to call a resource server. The API must verify that the token is intended for that specific API.
- **ID token:** issued by OIDC so the client knows which user logged in. The client validates the ID token per OIDC; a resource API should not accept an ID token as an access token.

Not every access token is a JWT. An access token may be an opaque string requiring introspection at the authorization server. Nor should one assume that any JWT was issued by OAuth/OIDC; the API must rely on its contract and configured issuer.

### 3.5. JWT and Opaque Access Tokens

JWT (JSON Web Token) is a format for representing structured claims. A signed JWT typically consists of a header, payload, and signature. The payload is only Base64URL-encoded; it is not automatically encrypted and can be read by recipients. Do not put passwords, API secrets, or sensitive data into the payload unless the token is encrypted using an appropriate mechanism.

Illustrative payload example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1795005000,
  "nbf": 1795001400,
  "iat": 1795001400,
  "client_id": "web-store",
  "scope": "orders.read"
}
```

An API must trust claims only after verifying the signature and required conditions. Claims such as `sub`, `client_id`, `scope`, or `tenant` have no security meaning if the token has not been verified. `scope` often participates in permission decisions, but checking scopes belongs to authorization and cannot replace object-level permission checks.

Opaque tokens do not allow clients to read claims directly. The resource server can call a token introspection endpoint to check whether the token is active and retrieve verified metadata. This centralizes token revocation but adds a network dependency and requires caching with an appropriate TTL.

### 3.6. Mutual TLS (mTLS)

With standard TLS, the client verifies the server's identity using a certificate. With mutual TLS, the server also requires the client to present a certificate to verify the client's identity at the connection layer.

mTLS is useful for service-to-service integrations, partner APIs, or environments with a well-managed PKI. Requirements include:

- Trust only certificate chains from configured CAs; verify validity period, key usage, and identity in the certificate according to policy.
- Manage certificate issuance, renewal, revocation, and rotation.
- Bind the certificate to a specific client/workload; do not accept a request merely because "a certificate is present."
- Ensure gateways or proxies forward verified certificate details to downstream services over a trusted channel, preventing clients from spoofing subject headers.

mTLS authenticates the client at the transport connection layer, but it does not automatically authenticate the end user or grant permissions across all endpoints. mTLS can be combined with OAuth access tokens to verify both the workload and the token context.

### 3.7. Request Signing with HMAC or Asymmetric Signatures

Some partner APIs or webhooks use signatures over the request content. The client and server share an HMAC secret or use a signing/verification key pair. The server recomputes the signature and compares it with the received signature.

A request signing design typically includes components such as HTTP method, path, canonicalized query, body hash, timestamp, and nonce in the signature. The timestamp bounds the time window; a unique nonce or request ID helps detect replayed requests. Signing only the body while omitting the method/path may allow an attacker to forward a valid payload to another endpoint or action depending on the protocol design.

Conceptual example:

```text
canonical = method + "\n" + path + "\n" + timestamp + "\n" + nonce + "\n" + sha256(body)
signature = HMAC_SHA256(shared_secret, canonical)
```

The server must canonicalize the request identically to the client, validate the timestamp within the allowed window, reject previously used nonces, and compare signatures in constant time. Secrets must be stored and rotated securely. With asymmetric signatures, the server holds the public key for verification; the private key resides only on the signing client.

### 3.8. Multi-Factor Authentication and Passkeys

For users, assurance can be increased by requiring multiple independent factors: something the user knows (password or PIN), something they possess (security key or device), and device-supported biometrics. Entering a password twice in a row is still a single factor type; MFA must combine different factor categories.

Passkeys based on WebAuthn/FIDO2 use a public-private key pair bound to the relying party. The device signs a server challenge; the server verifies the signature using the registered public key and checks the challenge, origin, RP ID, and related conditions. The private key is never sent to the server. When properly implemented, this mechanism offers stronger phishing resistance than passwords or manually entered OTPs.

APIs typically do not render MFA screens themselves. The Identity Provider authenticates the user and can include the assurance level or authentication methods in the ID/access token according to contract, such as `acr`, `amr`, or `auth_time`. For sensitive operations, the application can require step-up authentication or verify recent authentication time; the resource API must enforce verified claims according to its policy.

## 4. How to Choose an Authentication Mechanism

No single mechanism fits all client types. Use the following guidance:

| Scenario | Commonly Considered Mechanism | Key Notes |
|---|---|---|
| User logging into web/mobile app | OIDC Authorization Code + PKCE | Authenticate user at Identity Provider; API receives access token |
| Web app with backend/BFF | Server-side session cookie or tokens held on backend | Protect cookies, CSRF, and session lifecycle |
| Backend service calling backend service | Client Credentials, workload identity, or mTLS | Authenticate service account, narrow scope/audience, bounded credential lifecycle |
| Simple partner integration | Scoped API key or OAuth client | Can add mTLS, quota, rotation, and audit |
| Webhooks from providers | HMAC signature or asymmetric signature | Verify timestamp, nonce/replay, and body integrity |
| Legacy systems or restricted internal tools | Basic over TLS or API key | Control scope, secret storage, and upgrade plan |

Before choosing, determine:

1. Is the client public or confidential? Can it keep a secret safe?
2. Do we need to authenticate the user, the client, or both?
3. Who issues the credential, and which issuer or CA does the API trust?
4. How is the token scoped to the exact API, client, lifetime, and environment?
5. When a credential is exposed or a user leaves the organization, how quickly can it be revoked?
6. Are there requirements for auditing, identity federation, multi-factor authentication, or higher assurance levels?

## 5. Verifying Access Tokens Properly

For JWT access tokens, the resource server must use a trusted issuer configuration and explicit validation rules. A common checklist includes:

- **Signature:** verify the signature using an appropriate key from a trusted source; allow only configured algorithms, and never select algorithms arbitrarily from untrusted token data.
- **Issuer (`iss`):** must match the exact trusted issuer for the API or tenant.
- **Audience (`aud`):** must contain this resource API's identifier; tokens intended for other applications must be rejected.
- **Expiration (`exp`):** reject expired tokens; allow only small, controlled clock skew.
- **Not Before (`nbf`):** do not accept tokens before their valid-from time.
- **Issued At (`iat`):** can be checked to detect anomalous tokens or tokens exceeding maximum token age policies.
- **Token type and required claims:** verify the token has the right type and includes `sub`/`client_id` or required claims per contract.
- **Key ID (`kid`) and key rotation:** handle unknown keys safely; refresh JWKS in a controlled manner and never fetch keys from a URL specified inside the token itself.

Illustrative pseudo-code:

```pseudo
function authenticateBearer(request):
    token = extractBearerToken(request.authorizationHeader)
    if token is missing:
        return AuthenticationFailure

    header, claims = parseJwtWithoutTrustingIt(token)
    key = trustedKeySet.find(header.kid)
    if key is missing:
        refreshTrustedKeySetSafely()
        key = trustedKeySet.find(header.kid)

    if key is missing:
        return AuthenticationFailure
    if header.alg not in configuredAlgorithms:
        return AuthenticationFailure
    if not verifySignature(token, key, configuredAlgorithms):
        return AuthenticationFailure
    if claims.iss != configuredIssuer:
        return AuthenticationFailure
    if not audienceContains(claims.aud, thisApiAudience):
        return AuthenticationFailure
    if claims.exp is missing or now >= claims.exp + allowedClockSkew:
        return AuthenticationFailure
    if claims.nbf exists and now + allowedClockSkew < claims.nbf:
        return AuthenticationFailure
    if not requiredTokenClaimsPresent(claims):
        return AuthenticationFailure

    return Principal(issuer=claims.iss, subject=claims.sub,
                     clientId=claims.client_id, claims=claims)
```

This is a conceptual flow; vetted security libraries should perform JWT parsing and verification rather than implementing cryptography manually. Configure the validator according to the actual issuer and token profile. Some access tokens may not use `sub` the same way for users and clients, so principal mapping must follow the token issuance contract.

For opaque tokens, the resource server calls the introspection endpoint over an authenticated channel and checks `active`, issuer/audience or resource binding per contract, expiration, and required attributes. If caching introspection results, the TTL must be shorter than the acceptable risk window, and emergency revocation handling must exist.

### 5.1. Common Token Verification Mistakes

- Merely Base64URL-decoding the JWT and trusting the payload without verifying the signature.
- Accepting any algorithm or allowing weak algorithms declared by the token itself.
- Failing to check `aud`, allowing tokens intended for another API to be used at this endpoint.
- Ignoring `iss`, leading to trusting tokens from unauthorized issuers.
- Failing to check `exp`/`nbf`, or allowing excessive clock skew.
- Fetching public keys from an arbitrary `jku`/`x5u` URL inside the token instead of a configured key source.
- Using an ID token in place of an access token.
- Treating `scope`, `role`, or `tenant` claims as trustworthy before verifying the signature and issuer.
- Failing to handle key rotation, or caching JWKS indefinitely so old keys continue to be accepted.

## 6. Credential and Token Lifecycle

Credentials are not issued once and used forever. The lifecycle must cover creation, distribution, storage, usage, renewal, rotation, revocation, and expiration.

### 6.1. Issuance and Distribution

Issue credentials only to registered clients with a clear owner. Each credential should have a unique identifier, environment, purpose, scope or audience, creation date, expiration date, and accountable owner. Avoid sharing a single key across multiple applications because when one client is compromised, determining impact and revoking accurately becomes difficult.

Credentials must be distributed over secure channels such as a secret manager or protected provisioning mechanism. Do not send secrets via public tickets, inappropriate group chats, unencrypted email, or commit them to repositories. For cloud/cluster workloads, prefer workload identity or short-lived token issuance over long-lived static secrets when supported by the platform.

### 6.2. Access Token and Refresh Token Lifetimes

Access tokens should have lifetimes aligned with risk and user experience. Long-lived tokens reduce token requests but increase the exploitation window if stolen. Short-lived tokens limit the exposure window but require refresh mechanisms and authorization server availability.

Refresh tokens typically carry authority to mint new access tokens and require stricter protection. For public clients, apply refresh token rotation or reuse detection as supported by the authorization server. When an old refresh token is reused after rotation, revoke the token family or require re-authentication according to policy.

### 6.3. Credential Revocation and Rotation

When a user logs out, changes their password, has their account locked, or an API key is exposed, the system must determine which credentials must be revoked. With self-contained JWTs, an API may not immediately know a token was revoked if it only checks signature and `exp`. Options include short-lived access tokens, `jti`-based denylists, introspection, token versioning, or emergency signing key revocation. Each approach involves trade-offs in latency, performance, and blast radius.

Rotating signing keys requires a transition period: the issuer starts signing with the new key, publishes the new public key, resource servers update their JWKS, and the old key is retired once tokens signed with it have expired or been revoked. Do not remove the old key too early while valid tokens are still in circulation; nor should old keys be kept indefinitely.

## 7. Authentication Error Handling and HTTP Responses

APIs must distinguish authentication errors from authorization errors:

| Situation | Typical Response | Meaning |
|---|---|---|
| Missing credential when endpoint requires authentication | `401 Unauthorized` | Client must provide valid credentials |
| Invalid signature, expired token, wrong issuer or audience | `401 Unauthorized` | Credential does not prove an appropriate identity |
| Authenticated, but lacks permission for the action | `403 Forbidden` | Principal is identified, but action is not permitted |
| Resource does not exist or policy hides existence | `404 Not Found` | May be used per API design and information disclosure policy |

When returning `401`, the API must send a `WWW-Authenticate` header describing the required scheme, such as `Bearer`, per HTTP semantics. Do not expose internal details such as "user exists but password is wrong" or "token signature is valid but belongs to another tenant" in public error messages if that aids account or policy enumeration. Investigation details belong in controlled security logs.

Authentication failures must not leak stack traces, tokens, sensitive key IDs, or full claims. Responses should be consistent and include a correlation/request ID to support users and operations.

## 8. Protecting Credentials in Transit and at Rest

HTTPS/TLS is a baseline requirement to protect credentials in transit over the network. TLS prevents eavesdropping and tampering on the wire, but it does not verify that a user is authorized for a resource or that the client is using the credential for its intended purpose.

Practical principles:

- Enforce HTTPS for endpoints receiving credentials; configure modern TLS and manage certificates before expiration.
- Do not send tokens or API keys in URLs because URLs frequently appear in access logs, browser history, proxies, and telemetry.
- Do not log credentials in application logs, traces, analytics, or error reports; mask `Authorization` and cookie headers at the gateway.
- Store server-side secrets in a secret manager or controlled encrypted store; restrict which people and workloads can read them.
- Do not bundle server secrets into frontend bundles, mobile binaries, or source maps.
- Use short-lived tokens, narrow scopes/audiences, and revocation mechanisms; separate credentials across dev, staging, and production environments.
- Monitor system time and clock synchronization to validate `exp`, `nbf`, timestamps, and request signatures accurately.

For systems with an API gateway, determine whether the gateway terminates TLS or forwards TLS. If the gateway authenticates tokens and passes the principal to downstream services, services must trust the gateway over a protected connection and explicit policy. If a service can be called directly from another network, it must authenticate credentials itself or accept only signed/trusted identity assertions from the gateway.

## 9. Practical Scenarios

### 9.1. A User Calls an API Using an Access Token

A user logs in via OIDC Authorization Code + PKCE. The authorization server authenticates the user and issues an access token for `orders-api`. The client sends the token in the header. The API verifies the signature or introspection, issuer, audience, expiration, and required claims, then builds a principal based on the verified subject.

The API knows which user and client the request represents. Next, authorization checks whether the user is permitted to read the specific order. If the token is valid but the user is not allowed to read another person's order, the API must deny access even though authentication succeeded.

### 9.2. A Service Calls an API Using Client Credentials

`invoice-worker` needs to call `billing-api` to fetch payment status. The workload authenticates with the authorization server using its machine identity and receives an access token with audience `billing-api` and required scopes. `billing-api` verifies the token and constructs a service principal with the corresponding client ID.

There is no end user in this flow. Audit logs should record the service principal and request/correlation ID. If tracing an action triggered by a user is needed, the calling service can pass signed business context or record the relationship in an audit event; it must not trust an arbitrary `X-User-Id` provided by any caller.

### 9.3. A Partner Webhook Signed with HMAC

A partner sends a webhook with a timestamp and HMAC signature. The API retrieves the secret associated with that partner, reconstructs the canonical request, validates the timestamp, computes the signature, and performs a constant-time comparison. If the timestamp is too old or the nonce/event ID was already processed, the request is rejected or handled idempotently per contract.

After verifying the signature, the API knows the event came from the partner holding the secret. That does not guarantee the event content is business-valid; the API must still validate the schema, check event IDs, verify transaction state, and prevent duplicate processing.

## 10. Testing Authentication

Testing must verify both valid and negative cases. Do not test only that a good token returns `200`.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Missing credential | Omit required header or cookie | `401`, business logic does not run |
| Invalid credential | Random API key, wrong password, invalid HMAC signature | Authentication rejected, no secret disclosed |
| Expired token | `exp` in the past | `401` |
| Not-yet-valid token | `nbf` in the future beyond clock skew | `401` |
| Wrong issuer/audience | Token from another issuer or API | `401` |
| Invalid signature/algorithm | Modified payload, wrong key, algorithm outside allowlist | `401` |
| Revoked token | Inactive token or revoked credential | Rejected within the revocation mechanism's effective window |
| Wrong token type | Sending an ID token to a resource API | Rejected |
| Public client | Verify no server-side secret exists in the bundle | No shared secret found |
| Session lifecycle | Session fixation, logout, idle timeout, absolute timeout | Old session rotated or invalidated per policy |
| Replay | Resending a used webhook/signed request | Blocked or handled idempotently |
| Key rotation | Tokens signed with new key and old key during transition | Accepted/rejected according to rotation plan |

Beyond unit tests for validators, run integration tests with the authorization server, JWKS rotation, introspection, gateway, and clock skew. Verify that when the authentication service is unavailable, the system handles sensitive endpoints fail-closed; do not bypass authentication to preserve availability.

## 11. Monitoring Authentication in Production

Authentication is a key vantage point for detecting account takeover and credential abuse. Events to observe include:

- Authentication successes/failures by endpoint, client, credential type, and time window.
- Usage of revoked credentials; tokens with wrong issuer/audience or unknown `kid`.
- Repeated attempts with passwords, API keys, or refresh tokens; indicators of credential stuffing, brute force, and replay.
- Unusual token usage by client or workload, where telemetry permits safe evaluation.
- Connectivity errors to the authorization server, introspection endpoint, JWKS, or secret/certificate systems.
- Credential revocation propagation time and key/certificate update lag across components.

Logs must include request ID, verified client ID or principal ID, credential type, outcome, and reason code. Do not log full tokens, passwords, API keys, session cookies, private keys, or replayable signatures. For IP/device data, apply appropriate privacy policies, retention periods, and access controls.

Alerts can be triggered when failure counts spike unusually, a new key is used from an unfamiliar source, a token is rejected across multiple APIs, or revoked credentials continue appearing. Distinguish misconfigurations after a rotation from real attacks by correlating client, issuance time, and change history.

## 12. Endpoint Authentication Design Checklist

Before deploying an endpoint to production, answer:

- [ ] Which principal types does this endpoint allow: user, client, service, or partner?
- [ ] Who issues the credentials, and which issuer/CA does the API trust?
- [ ] Does the authentication mechanism match public/confidential clients and how clients store secrets?
- [ ] Does the API extract credentials from a standard location and reject missing, invalid, or unsupported credentials?
- [ ] Are tokens checked for signature, issuer, audience, expiration, token type, and required claims?
- [ ] Is the principal built from a verified stable identity rather than arbitrary headers or inputs?
- [ ] Do credentials have appropriate scope, audience, lifetime, quota, and least privilege?
- [ ] Are issuance, distribution, storage, refresh, rotation, and revocation processes in place?
- [ ] Are TLS protection, log masking, and secret access controls implemented?
- [ ] Are invalid/expired/wrong-audience tokens, key rotation, replay, session lifecycle, and step-up/MFA (if applicable) tested?
- [ ] Are logging and alerting sufficient to detect brute force, credential stuffing, anomalous tokens, and authentication errors?

## 13. Key Principles to Remember

Authentication verifies identity proof and builds a trusted principal for a request. Credentials can be passwords, session cookies, API keys, access tokens, client certificates, or request signatures; each has distinct limitations and lifecycles.

An API must know whether it is authenticating a user or a client. An application's API key does not prove end-user identity; Client Credentials authenticates a server application; OIDC authenticates a user to a client; access tokens are verified by resource APIs to determine which principal a request represents. ID tokens and access tokens serve different purposes.

Never decode a JWT and trust its payload, never place secrets in frontends, never log credentials, and never let credentials live forever without a way to revoke them. After authentication succeeds, the API must still enforce authorization by endpoint, data object, property, and business workflow.

## References

- RFC 6749 — The OAuth 2.0 Authorization Framework.
- RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE).
- OpenID Connect Core 1.0 — Authentication over OAuth 2.0 and ID Token.
- W3C Web Authentication (WebAuthn) — Web authentication API based on public key credentials.
- RFC 6750 — OAuth 2.0 Bearer Token Usage.
- RFC 7519 — JSON Web Token (JWT); RFC 8725 — JSON Web Token Best Current Practices.
- RFC 7662 — OAuth 2.0 Token Introspection; RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens.
- OWASP Cheat Sheet Series: Authentication, Session Management, Password Storage, Secrets Management, and REST Security.
