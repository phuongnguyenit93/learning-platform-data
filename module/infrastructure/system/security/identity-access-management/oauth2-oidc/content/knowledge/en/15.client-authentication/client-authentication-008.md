# Distinguishing client authentication from user authentication

## Context and objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Client Authentication** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication; explore authorization codes, PKCE, scopes, access tokens and ID tokens; and cover token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

In OAuth 2.0 and OpenID Connect (OIDC), the term **authentication** can refer to two completely different things:

- **Client authentication** proves which application/client is calling a back-channel endpoint. For example, a web application's backend uses registered credentials to authenticate with the Authorization Server at the Token Endpoint.
- **End-User authentication** verifies who the person using the application is. This usually happens at the OpenID Provider (OP), using passwords, passkeys, MFA, or another method per OP policy.

Both may occur in the same sign-in flow, yet they verify two different principals. Client authentication does not prove that a user has logged in; a successful user login also does not prove that the application calling the Token Endpoint is a valid confidential client.

After this lesson, learners can:

- Distinguish the client principal from the End-User principal.
- Identify where client authentication takes place and where user authentication takes place in the Authorization Code Flow.
- Distinguish public clients from confidential clients and understand why `client_id` is not a secret.
- Recognize client authentication methods and choose one suited to the platform.
- Explain why PKCE is not client authentication and an ID Token is not a client credential.
- Avoid putting client secrets into SPAs/mobile apps, protect private keys, and prevent replay/downgrade attacks.

## Two distinct principals

OAuth/OIDC can handle at least two independent identities:

| Subject | Question to answer | Identifier/credential examples |
|---|---|---|
| OAuth client | Which application is requesting tokens or calling a back-channel endpoint? | `client_id`, client secret, private key, client certificate. |
| End-User | Who is signing in and granting authorization to the application? | User account, passkey, password, MFA; OIDC identifies the user via `iss` and `sub`. |

`client_id` is a public identifier so the Authorization Server knows which client registration a request belongs to. It is not a password and does not prove the sender possesses a secret. Only a protected client secret or private key can prove control of a confidential client's credential.

An End-User can log in successfully to the OP while the client is still rejected at the Token Endpoint due to invalid client authentication. Conversely, a confidential client can authenticate successfully at the Token Endpoint, yet an authorization request still requires the user to sign in and grant consent if the flow involves user interaction.

## User authentication occurs at the OP

In OIDC, the RP redirects the user agent to the OP's Authorization Endpoint. The OP performs user authentication according to its policy: checking SSO sessions, requiring a password, passkey, MFA, or step-up authentication. Upon completion, the OP issues an authorization response.

When the RP receives the ID Token, the RP verifies the signature and OIDC claims such as `iss`, `aud`, `exp`, `iat`, `nonce`, and other conditions before trusting the identity. `sub` identifies the End-User within the issuer's scope. The ID Token is proof of the user authentication result intended for the RP; it is not a client secret and does not replace client authentication at the Token Endpoint.

Pure OAuth 2.0 does not define an ID Token or a user authentication protocol. An access token merely represents permissions granted to the client for a resource server per the token's contract. Never assume an access token proves a user has logged in or carries a user identity.

## Client authentication occurs on the back-channel

Client authentication is normally performed when a confidential client calls the Token Endpoint to exchange an authorization code, use a refresh token, or request tokens via an appropriate grant. The Authorization Server verifies the credentials against the client registration and proceeds only if the authentication method is correct.

Certain other back-channel endpoints, such as introspection or revocation endpoints, may also require client authentication depending on configuration and applicable standards. The client must use the exact method registered for that endpoint.

In the Authorization Code Flow, the two steps are separated as follows:

```mermaid
sequenceDiagram
    participant U as End-User
    participant B as Browser / User Agent
    participant RP as OAuth Client / RP
    participant OP as OP / Authorization Server
    U->>B: Start sign-in
    B->>OP: Authorization request with client_id
    OP->>U: Authenticate user and handle consent
    U->>OP: Complete authentication
    OP-->>B: Redirect back to RP with authorization code
    B->>RP: Send code and state to callback
    RP->>OP: Token request with code + PKCE verifier
    Note over RP,OP: Confidential client also authenticates client here
    OP->>OP: Verify client credentials, code, redirect URI, and PKCE
    OP-->>RP: Access token and ID Token (if OIDC)
    RP->>RP: Verify ID Token and create user session
```

The user is authenticated by the OP in the interactive leg. The client is authenticated by the Authorization Server in the back-channel leg if the client is confidential and the registered method requires it.

## Public clients and confidential clients

OAuth classifies clients by their ability to keep credentials secret:

| Client type | Characteristics | Examples | Client authentication with a secret? |
|---|---|---|---|
| Confidential client | Has a controlled environment to keep credentials away from the End-User and unauthorized parties | Web backend, services running in managed server infrastructure | Can and usually must authenticate at the Token Endpoint per registration. |
| Public client | Cannot reliably keep secrets because code and configuration reside on the user's device/browser | Browser-based SPA, user-distributed mobile/desktop apps | Cannot rely on static client secrets to authenticate. Use Authorization Code + PKCE and other appropriate safeguards. |

### Why is `client_id` not a secret?

`client_id` is sent in the authorization request and commonly appears in client-side configurations. It helps the OP look up the client's registration, redirect URIs, and policies. Because this value is designed to be public, knowing `client_id` does not prove the sender is the legitimate application.

### Why never embed a client secret in an SPA or mobile app?

Secrets packaged into JavaScript, bundles, mobile apps, or desktop apps can be extracted by inspecting code, analyzing binaries, debugging at runtime, or inspecting traffic on a user-controlled device. Obfuscation does not turn a broadly distributed secret into a confidential secret.

If an SPA or mobile app sends the same client secret across every installation, anyone who extracts that secret can impersonate the client. At that point, the secret no longer proves client identity. Register the application as a public client and use Authorization Code Flow with PKCE; if tokens/secrets need to stay server-side, consider a Backend for Frontend (BFF) architecture.

## Client authentication methods

The method used must match the client registration and the capabilities of the Authorization Server. Never arbitrarily switch to another method merely because the registered method temporarily failed.

### `client_secret_basic`

The client sends the client ID and client secret in the HTTP Basic `Authorization` header. Under OAuth, the two values are form-URL-encoded, joined in Basic format, and Base64-encoded.

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&code_verifier=<verifier>
```

Base64 is not encryption and does not protect secrets if traffic is intercepted. Clients must send credentials only over TLS and never log the header.

### `client_secret_post`

The client sends `client_id` and `client_secret` in the form body of the token request. This method is defined in the spec, but it is generally discouraged because bodies can be logged by proxies, middleware, or application logging. Use it only when required/supported by the Authorization Server with strict log controls; prefer stronger or cleaner methods such as Basic or asymmetric methods.

### `client_secret_jwt`

The client creates a JWT client assertion and signs it with the shared client secret. The Token Endpoint verifies the signature and assertion claims per configuration. Assertions typically include:

- `iss` and `sub` identifying the client per profile requirements.
- `aud` identifying the Authorization Server or Token Endpoint receiving the assertion.
- `exp` setting a very short lifetime.
- `jti` as a unique identifier to detect and reject replayed assertions if the server implements replay detection.

The signing secret must still be protected as a credential capable of authenticating the client. Never use a long-lived JWT assertion or reuse one arbitrarily.

### `private_key_jwt`

The client signs a JWT client assertion with its own private key. The Authorization Server verifies the signature using a registered public key or one published via a trusted mechanism. This method avoids sharing a client secret between the client and OP.

The client must store the private key in a secret store, HSM, or suitable key management system; restrict key usage permissions; set a short `exp`; generate a unique `jti`; verify exact `aud`; and maintain key rotation/revocation processes. Never place private keys inside SPAs or mobile apps distributed to users.

Illustrative client assertion payload example:

```json
{
  "iss": "project-backend-client",
  "sub": "project-backend-client",
  "aud": "https://identity.example/token",
  "iat": 1893452700,
  "exp": 1893452760,
  "jti": "assertion-unique-7f91"
}
```

This is only an example. The `aud` value, signing algorithm, required claims, and public key registration method must follow the profile supported by the Authorization Server.

### Mutual TLS (mTLS)

With mTLS, the client proves control over the private key of an X.509 certificate during the TLS handshake. The Authorization Server maps the certificate or registered subject/key identity to the corresponding client.

mTLS can be used to authenticate confidential clients and, under RFC 8705, to bind access tokens to the client certificate. When tokens are certificate-bound, the resource server checks that requests use the matching certificate, reducing the value of a stolen token if an attacker lacks the corresponding private key.

Deploying mTLS requires managing certificate lifecycles, CAs/trust stores, certificate revocation, proxy termination, and reliably forwarding TLS identity. Never trust client certificate headers forwarded by an uncontrolled proxy.

### No client authentication for public clients

Public clients cannot keep static secrets. The client still sends `client_id` to identify the registration, but the Authorization Server does not treat `client_id` as authentication proof. With the Authorization Code Flow, public clients must use PKCE to bind the code to the transaction initiation and protect the code from theft or injection.

## PKCE is not client authentication

Proof Key for Code Exchange (PKCE) generates a random `code_verifier` on the client and sends the corresponding `code_challenge` in the authorization request. When exchanging the code, the client sends the verifier; the Authorization Server checks that the verifier matches the stored challenge.

PKCE proves that the party exchanging the authorization code holds the verifier bound to the initiated transaction. It protects the authorization code against certain interception/injection attacks. PKCE **does not prove** that the application is a confidential client and does not replace client authentication when registration requires a confidential client to authenticate.

| Mechanism | What does it prove? | What does it NOT prove? |
|---|---|---|
| `client_secret_basic` | The caller holds the registered client secret | Does not prove an End-User is logged in. |
| `private_key_jwt` | The caller holds the private key matching the client's registered public key | Does not prove a specific user is operating the client. |
| mTLS client authentication | The caller holds the private key of a trusted client certificate | Does not prove a user has completed OIDC authentication. |
| PKCE | The party exchanging the code holds the verifier bound to the authorization request | Does not authenticate a confidential client with a registered secret/key. |
| ID Token | The OP issued an End-User authentication result to the RP per token claims | Not a credential for the client to authenticate to the Token Endpoint. |

For public clients, PKCE is an essential safeguard in the Authorization Code Flow. For confidential clients, client authentication and PKCE address different risks and can be used simultaneously.

## Client authentication in common grants

### Authorization Code Flow

The OP authenticates the End-User at the Authorization Endpoint. When the client exchanges the code at the Token Endpoint:

- A confidential client authenticates using its registered method while also sending the code, redirect URI, and PKCE verifier if the flow uses PKCE.
- A public client sends `client_id` along with the code and PKCE verifier; it does not send a secret presumed confidential.

The Authorization Server must check that the code is valid, unused, bound to the right client/redirect URI, and has a valid PKCE verifier. Client authentication does not replace these checks.

### Client Credentials Grant

The Client Credentials Grant is for a client accessing resources under the client's own permissions, with no End-User participating in the grant. The confidential client authenticates with the Token Endpoint and receives an access token representing the client/service per granted scopes and policies.

In this flow, client authentication is the step that verifies the principal of the request. Never interpret a Client Credentials access token as proof that a user has logged in; there is typically no ID Token because there is no OIDC End-User authentication in this grant.

### Refresh Token Grant

When a confidential client sends a refresh token to the Token Endpoint, the Authorization Server may require client authentication per registration. The refresh token identifies the grant/authorization being refreshed; client authentication identifies the client requesting the operation. These two checks are independent.

Public clients cannot use a static client secret to authenticate. The Authorization Server must enforce refresh token policies suited to public clients, such as refresh token rotation and reuse detection where supported. Never add a secret to a client-side app to bypass this limitation.

## Distinguishing credentials from tokens

| Value | Purpose | Is it client authentication? |
|---|---|---|
| `client_id` | Identifies the client registration | No; it is a public identifier. |
| `client_secret` | Shared secret to authenticate a confidential client or sign client assertions | Yes, when used per the registered method. |
| Private key | Signs assertions or proves control of a certificate | Yes, in methods such as `private_key_jwt` or mTLS. |
| `code_verifier` | Completes PKCE for an authorization code | No; it proves possession of the PKCE transaction. |
| Authorization code | Short-lived artifact exchanged for tokens | No; the code must be validated alongside client, redirect URI, and PKCE. |
| Access token | Grants permission to access resources | Not a credential for client authentication at the Token Endpoint. |
| ID Token | Carries the End-User authentication result for the RP | No; it is not a client credential. |
| Refresh token | Requests a new access token under an existing grant | Does not authenticate the client on its own; may need to be paired with client authentication. |

Never put client secrets, private keys, or refresh tokens in URLs, browser history, analytics, or logs. Never repurpose user tokens as client authentication credentials.

## Choosing a method by platform

| Platform | Typical client type | Implementation guidance |
|---|---|---|
| Web with backend | Confidential client | Keep secrets/private keys on the server; use client authentication at the Token Endpoint; browser receives only a session cookie or required data. |
| Browser-based SPA | Public client | Authorization Code + PKCE; do not embed client secrets; consider BFF to keep tokens and credentials on the backend. |
| Native mobile | Public client | Use the system browser and Authorization Code + PKCE; do not embed shared secrets in the binary. |
| User-distributed desktop app | Public client when credentials cannot be protected | Use Authorization Code + PKCE, registered callbacks, and store tokens in OS secure storage. |
| Service-to-service | Confidential client/workload | Use `private_key_jwt`, mTLS, or platform-supported methods; manage keys/certificates and least privilege. |

A backend is not automatically confidential merely because it runs on a server. You must evaluate who can access the environment, deployment pipelines, secret read permissions, tenant isolation, and key operations. Conversely, a native app with a secure enclave still should not distribute a single static client secret shared across all installations; per-device keys can support sender-constrained tokens or per-device enrollment, but that is a different credential model.

## Protecting credentials and preventing replay

Client authentication is meaningful only if credentials are protected and the Authorization Server verifies the exact context.

- Store client secrets/private keys in a secret manager, HSM, or controlled secret vault; restrict read and usage permissions.
- Never hardcode credentials in source code, public container images, CI logs, mobile binaries, JavaScript bundles, or client-side config files.
- Use TLS for all back-channel connections; Basic is only Base64 encoding and never replaces TLS.
- Prefer asymmetric methods when appropriate to avoid sharing secrets across multiple systems.
- With JWT client assertions, verify signature, issuer/client, audience, `exp`, `jti`, and reject reused assertions within the replay detection window.
- With mTLS, verify the certificate chain/identity and manage revocation, rotation, and proxy boundaries.
- Rotate secrets/keys/certificates systematically; support safe transitions and revoke compromised credentials.
- Configure one explicit authentication method per client/endpoint; never fall back automatically to a weaker method when a strong method fails.
- Return authentication errors without leaking secrets, signatures, or internal details; log audit events without credentials.

### Avoiding client authentication downgrade

Suppose a client is registered for `private_key_jwt`, and a request fails signature verification. The client should not retry by sending a client secret in the body if that is not an approved method. The Authorization Server likewise must not accept multiple arbitrary methods without binding them to registration. A configuration error should be handled as an error, not a reason to downgrade security protections.

## End-to-end example

A company runs a human resources web application. The web backend is a confidential client; the browser interface is the user agent. Users sign in through the company's OP.

1. The browser opens an authorization request with `client_id`, redirect URI, scope `openid profile`, `state`, `nonce`, and a PKCE challenge.
2. The OP authenticates the employee via passkey/MFA per policy and handles consent. This is End-User authentication.
3. The OP redirects the authorization code to the backend's callback.
4. The backend sends the code, redirect URI, and PKCE verifier to the Token Endpoint while authenticating the client with `private_key_jwt`.
5. The Authorization Server verifies the client assertion, code, redirect URI, and PKCE verifier. If all conditions pass, the server returns an access token and ID Token.
6. The backend verifies the ID Token (`iss`, `aud`, signature, `exp`, `nonce`, and required claims) to establish the employee's session. Successful client authentication does not replace verifying the ID Token.
7. When the backend calls the HR API, the resource server verifies the access token and permissions/scopes. The API does not rely on the ID Token to authorize access.

If the same product were deployed as a pure SPA, the application would be a public client with no trustworthy client secret. The SPA would still use `client_id`, `state`, `nonce`, and PKCE; the OP would authenticate the user; and the Token Endpoint would not treat PKCE as proof of a client secret. A BFF architecture can shift holding credentials/tokens to a confidential backend client.

## Key principles to remember

- Client authentication verifies the application/client; End-User authentication verifies the person signing in. These are two distinct principals.
- OIDC authenticates users at the OP and delivers an ID Token to the RP; confidential clients can authenticate separately at the Token Endpoint.
- `client_id` is a public identifier, not a secret. SPA/mobile/desktop public clients cannot safely hold a shared client secret.
- `client_secret_basic`, `client_secret_jwt`, `private_key_jwt`, and mTLS are methods for confidential clients per registration; `client_secret_post` carries log-exposure risk and is generally discouraged.
- PKCE binds an authorization code to the transaction's verifier; it does not replace client authentication.
- ID Tokens confirm End-User authentication results; access tokens grant access to resources; refresh tokens request grant renewal. Never use them in place of client credentials.
- Client Credentials Grant authenticates the client/service principal, not a user.
- Protect secrets/private keys/certificates, check assertion replay, enforce TLS, and never downgrade authentication methods automatically.
