# How public clients using PKCE differ from confidential clients

In OAuth 2.0, a client is an application requesting that an authorization server issue tokens to access resources. A client can be a web application, an SPA, a mobile app, a desktop program, or a server-side service. An important security distinction is between a **public client** and a **confidential client**: a public client cannot keep application credentials secret, whereas a confidential client has a server-side environment capable of protecting credentials.

PKCE (Proof Key for Code Exchange) adds proof that the party exchanging an authorization code holds the verifier generated at the start of the transaction. PKCE is especially essential for public clients because they lack a trustworthy client secret. However, PKCE is not a type of client authentication and does not turn a public client into a confidential client. Confidential clients still must authenticate using their registered method at the token endpoint, and should also use PKCE in the Authorization Code Flow for added protection.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, distinguishing these two client types helps you choose the right OAuth/OIDC flow, protect authorization codes, and manage credentials according to the execution environment. The principles below apply generally to web, SPA, mobile, and services, independent of Java or Spring Security.

## Public clients and confidential clients

Client type is determined by the practical ability to protect credentials, not by platform name or a label assigned by the development team.

| Characteristic | Public client | Confidential client |
|---|---|---|
| Ability to keep secrets | Cannot protect a static shared credential from end users or anyone controlling the device | Has a controlled environment to store credentials securely, typically a managed backend or workload server |
| Common examples | Browser-based SPA, mobile app installed on user devices, broadly distributed desktop app | Web app with backend, API gateway, or managed backend service |
| Client ID | Public identifier, not a secret | Also an identifier; does not replace authentication credentials |
| Client secret | Cannot use an embedded secret inside the app as trustworthy proof | Can use a secret if stored and rotated safely; can choose stronger methods |
| Authorization Code Flow | Uses PKCE to bind the code to the client's transaction | Authenticates the client at the token endpoint and should additionally use PKCE |
| Where are credentials stored? | Avoid storing shared secrets; protect verifiers and tokens within platform capabilities | Stored in a secret manager, HSM, key vault, or controlled server environment |

An SPA remains a public client even if its JavaScript code is minified or obfuscated. Users can download the code, inspect the bundle, examine requests, or extract strings embedded in the application. Similarly, a mobile app can have its installation package analyzed or run on a rooted/compromised device. A string called a client secret packaged into an application is no longer a secret.

Conversely, a web application with a backend can be a confidential client if the backend holds credentials and performs token exchanges server-side. The browser interacts with the application only via a session cookie; it does not need to know the client secret or refresh token.

## Client ID is not a client secret

Client ID identifies a client registered at the authorization server. This value commonly appears in authorization requests, application configs, and sanitized logs. Knowing the client ID is not enough to prove someone is the legitimate client.

A client secret is a credential used to authenticate a confidential client. If an application embeds a secret in source code distributed to users, every installation can contain the exact same credential. An attacker can extract the secret and impersonate the client. Therefore:

- Never put a client secret in SPA JavaScript, mobile apps, desktop clients, or public repositories.
- Never treat obfuscation, encryption with a key bundled in the same app, or browser-side environment variables as ways to protect a secret.
- Only use a client secret when the component holding it is a controlled backend; restrict permissions, rotate regularly, and revoke on incident.
- Prefer asymmetric-key or certificate-based authentication when appropriate, such as `private_key_jwt` or mutual TLS.
- Never write client secrets, assertions, private keys, or tokens to logs, crash reports, or analytics systems.

## How does PKCE protect the authorization code?

In the Authorization Code Flow, the authorization server returns an authorization code to the redirect URI. The client exchanges the code at the token endpoint to receive tokens. If the code is intercepted or injected into another transaction's callback, an attacker may try to exchange the code in place of the legitimate client.

PKCE creates a pair of values for each transaction:

- **code_verifier**: a random string generated and retained by the client. The verifier must have sufficient entropy; RFC 7636 specifies a length of 43 to 128 characters from the allowed character set.
- **code_challenge**: a value derived from the verifier, sent in the authorization request.
- **code_challenge_method**: the derivation method. `S256` should be used.

With `S256`, the calculation is:

~~~
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

The client sends the challenge to the authorization endpoint, while keeping the verifier on its side. When exchanging the code, the client sends the verifier to the token endpoint. The authorization server computes the challenge from the verifier and compares it with the challenge stored alongside the authorization code. If they do not match, the server refuses to issue tokens.

Consequently, anyone who steals only the authorization code without the corresponding verifier cannot exchange the code for tokens. The verifier must be freshly generated per transaction, bound to the exact `state`/session, and cleared upon completion or failure. Never send the verifier over the front-channel, place it in a URL, or log it.

## Authorization Code Flow with a public client

A public client does not authenticate using a client secret embedded in the app. In the Authorization Code Flow, PKCE is the mechanism proving the client holds the verifier from the initiated transaction.

General workflow:

1. The application generates a random verifier and an `S256` challenge.
2. The application generates a random `state`; with OIDC, it also generates a `nonce` if binding the ID token is needed.
3. The application redirects the user to the authorization endpoint with client ID, redirect URI, scope, response type `code`, `state`, `nonce`, and the PKCE challenge.
4. The authorization server authenticates the user, handles consent, and returns an authorization code to the registered redirect URI.
5. The client verifies `state` and extracts the code from the callback.
6. The client sends the code, redirect URI, client ID, and verifier to the token endpoint over TLS.
7. The authorization server verifies the code, redirect URI, client, PKCE verifier, and related conditions before issuing tokens.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Public client
    participant AS as Authorization server
    C->>C: Generate verifier and S256 challenge
    C->>U: Redirect with client_id, state, challenge
    U->>AS: Authorization request
    AS->>U: Authentication and consent
    AS-->>U: Redirect back to callback with code and state
    U-->>C: Callback
    C->>C: Verify state
    C->>AS: Token request with code and verifier
    AS->>AS: Match PKCE challenge
    AS-->>C: Token response if valid
~~~

PKCE does not replace `state`. `state` helps the client correlate the callback with a pending transaction and defend against CSRF or response mix-ups. With OIDC, `nonce` is verified in the ID token to bind the authentication result to the request. Each value has a distinct purpose.

## Authorization Code Flow with a confidential client

A confidential client has a controlled backend and must authenticate at the token endpoint using its registered method. The client secret or private key must never be sent to the browser or placed in a mobile app.

The flow still uses the Authorization Code Flow. The client generates a PKCE verifier/challenge, sends the challenge in the authorization request, receives the code at the callback, and exchanges the code at the token endpoint. The difference is that the token request includes the client authentication step:

1. The backend generates a verifier and challenge, binding them to the login session.
2. The backend redirects the browser to the authorization endpoint.
3. The authorization server returns the code to the backend's callback.
4. The backend validates `state` and exchanges the code with the verifier.
5. The backend authenticates the client using its registered method, such as `client_secret_basic`, `private_key_jwt`, or mutual TLS.
6. The authorization server validates both client authentication and PKCE before issuing tokens.

PKCE and client authentication protect two different things. Client authentication proves the registered client's credential. PKCE proves the party exchanging the code holds the verifier bound to the authorization request. Using both provides defense in depth and reduces the risk of code theft or injection.

## Confidential client authentication methods

The authorization server and client agree on an authentication method in the client registration. Common options include:

| Method | How it works | Security notes |
|---|---|---|
| client_secret_basic | Client sends client ID and secret via HTTP Basic at the token endpoint | Use only over TLS; store secret in a secret vault, restrict permissions, and rotate |
| client_secret_post | Client sends client ID and secret in the form body | Less preferred because the secret can easily appear in logs or body-capture systems |
| private_key_jwt | Client signs a JWT assertion with a private key; OP verifies with the registered public key | Protect the private key, validate audience, lifetime, `jti`, and prevent assertion replay |
| mutual TLS | Client proves possession of the private key matching a registered TLS certificate | Manage certificate lifecycles, keys, and certificate-to-token binding |

Not every authorization server supports all methods. The client must use the exact registered method matching the OP's metadata and documentation. Never fall back to a weaker method when authentication fails.

Client secrets should not be treated as the only way to authenticate confidential clients. Asymmetric keys avoid sharing a static secret across multiple systems; mutual TLS can bind both the connection and tokens to a certificate. Regardless of the method chosen, credentials still require lifecycle management, access control, and compromise response procedures.

## PKCE does not turn a public client into a confidential client

PKCE only binds an authorization code to a transaction's verifier. It does not create a long-lived secret for the application, nor does it prove client identity the way client authentication does.

Distinguish the following points carefully:

- A public client using PKCE is still a public client; its client ID remains observable and is not a credential.
- A confidential client authenticating at the token endpoint should still use PKCE to protect the authorization code.
- You cannot replace a leaked client secret with a fixed verifier; the verifier must be random and fresh for every transaction.
- Never reuse the same verifier across multiple sessions or persist a verifier long-term for reuse.
- PKCE does not protect access tokens or refresh tokens once issued if tokens are stolen from memory, the device, or logs.
- PKCE does not replace exact redirect URIs, HTTPS, `state`, ID token verification, or authorization checks at the resource server.

## Choosing a model by platform

| Platform/architecture | Typical classification | Recommended design |
|---|---|---|
| Browser-only SPA | Public client | Authorization Code + PKCE `S256`; consider BFF to keep tokens in the backend and reduce token exposure in the browser |
| Mobile application | Public client | Authorization Code + PKCE via the system browser; use registered redirect URIs, preferring claimed HTTPS links where supported by the platform |
| User-distributed desktop app | Public client | Authorization Code + PKCE; do not embed a shared client secret |
| Web app with backend | Confidential client | Authorization Code + PKCE; backend authenticates at the token endpoint and keeps tokens server-side |
| API gateway or backend service | Confidential client | Use an appropriate client authentication method; when executing the Authorization Code Flow, still use PKCE |
| Userless service-to-service | Confidential client | Typically uses Client Credentials or a suitable workload identity mechanism; authenticate client with protected credentials |

Classification depends on where credentials are protected. An application with a web UI where all OAuth operations run on the backend can use a confidential client. A desktop application installed on corporate machines can still be a public client if users control the environment and can extract credentials.

## Client Credentials is not the Authorization Code Flow

The Client Credentials Grant is typically used when a service accesses APIs under its own workload identity, with no end user involved in an authorization request. In this case, the service authenticates directly with the token endpoint using its registered client authentication method and receives an access token.

PKCE is designed for the Authorization Code Flow, where an authorization code is returned via redirect and later exchanged at the token endpoint. Client Credentials has no authorization code to bind, so it does not use a `code_challenge`/`code_verifier` pair like the Authorization Code Flow. The service must still protect client credentials, restrict scopes/audience, and safeguard access tokens.

Do not use Client Credentials to impersonate users or bypass consent in a flow that requires user-delegated permissions. If a service needs to act on behalf of a user, the architecture must define explicit delegation/token exchange mechanisms and corresponding policies.

## Credential management and client lifecycle

For confidential clients:

- Store secrets or private keys in a secret manager, HSM, or controlled key vault.
- Grant least-privilege read access only to workloads that need the credential.
- Rotate secrets/certificates/keys per policy; support transition windows when permitted by the OP.
- Revoke old credentials immediately when compromise is suspected or a client is decommissioned.
- Separate credentials across development, staging, and production; never reuse one secret across all environments.
- Monitor failed client authentications and anomalous activity without logging raw credential values.

For public clients:

- Never fabricate a shared client secret assumed to be confidential.
- Use PKCE `S256` for the Authorization Code Flow and a distinct verifier per transaction.
- Protect tokens in memory/storage appropriate to the platform.
- Restrict scopes and audience; use access tokens with appropriate lifetimes.
- For refresh tokens, apply rotation or sender constraints per OP policy and current security guidance.
- Update client registrations and redirect URIs when the app changes domains, packages, or platforms.

## Common implementation mistakes

- Embedding a client secret in an SPA or mobile app and treating it as a confidential client.
- Treating a client ID as if it were authentication proof.
- Assuming PKCE replaces client authentication for confidential clients.
- Skipping PKCE because a confidential client already has a secret.
- Using PKCE with the `plain` method when `S256` is supported.
- Reusing verifiers or deriving verifiers from fixed values.
- Failing to verify `state` at the callback or failing to bind the verifier to the exact transaction.
- Exchanging a code without enforcing redirect URI validation as required by the authorization server.
- Using `client_secret_post` unnecessarily or logging request bodies containing secrets.
- Using Client Credentials for actions requiring user identity and consent.
- Sharing credentials across multiple environments or multiple client registrations.
- Assuming PKCE protects tokens after they have been issued.

## Example: the same product with an SPA and a backend

A project management product has an SPA frontend and a backend API. There are two ways to structure it:

**SPA performing OAuth directly:** The SPA registers as a public client and uses Authorization Code + PKCE `S256`. The browser receives the callback, checks `state`, exchanges the code with the verifier, and protects tokens within browser capabilities. No client secret exists in the bundle. The design must mitigate XSS risks and prevent tokens from being read out of the JavaScript environment.

**Backend-for-frontend (BFF):** The browser interacts only with the BFF via a protected session cookie. The BFF registers as a confidential client, executes Authorization Code + PKCE server-side, and authenticates the client at the token endpoint. Access tokens and refresh tokens remain on the backend; the browser never receives them directly. The BFF still needs CSRF protection for session cookies, user authorization checks, and must not act as an open proxy to arbitrary URLs.

The two models carry different risk surfaces. Choosing between them depends on operational capability, data sensitivity, UX requirements, and backend protection capabilities. Whichever model you choose, never rely on a secret embedded in an SPA to classify a client as confidential.

## Self-check

1. Why are SPAs and mobile apps typically public clients even if they contain a string labeled client secret?
2. How does a client ID differ from a client secret?
3. What does PKCE prove when a client exchanges an authorization code? Does it replace client authentication?
4. Why should confidential clients use PKCE alongside client authentication?
5. Name two confidential client authentication methods besides `client_secret_basic` and the risks that must be managed.
6. Why does Client Credentials not use PKCE the way the Authorization Code Flow does?
7. When does a BFF help reduce token exposure in an SPA, and which credentials is the backend responsible for protecting?

Learners master this lesson when they can classify clients based on their ability to keep secrets, accurately describe the roles of PKCE and client authentication, select a method suited to each platform, and identify the credentials requiring protection throughout their lifecycle.
