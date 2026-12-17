# Web Server, SPA, Native App, and Automated Workload

In OAuth 2.0, a **client** is an application or software component requesting access to resources. In OpenID Connect (OIDC), a client performing an OIDC sign-in flow is also called a **Relying Party (RP)**. Client registration defines which application is permitted to communicate with the Authorization Server or OpenID Provider (OP), which flow types it may use, where it may redirect, and how it must authenticate when exchanging an authorization code or requesting tokens.

Deployment models such as web servers, Single-Page Applications (SPAs), native apps, and automated workloads have different capabilities for protecting credentials. Therefore, the same OAuth/OIDC protocol requires configuring the client, grant, and authentication method appropriate to the runtime environment. This topic falls under cross-platform identity and access security: OAuth 2.0 serves authorization, OIDC adds user authentication; web, mobile, and service applications must protect authorization codes, tokens, sessions, and client credentials according to their trust boundaries.

## 1. What Is a Client and What Is Client Registration For?

A client is the software that initiates requests to the Authorization Server. A client may represent an application with an interactive user or an automated running service. `client_id` identifies the client within the scope of the Authorization Server; it typically appears in authorization requests and is not a password. Some clients also have credentials to prove the client's own identity at the token endpoint.

Client registration creates the configuration that the Authorization Server uses to control requests. Registration information typically includes:

| Attribute | Meaning |
| --- | --- |
| `client_id` | Identifier issued or accepted by the Authorization Server for the client. |
| `client_secret` | Secret used to authenticate a confidential client in secret-based methods; not every client has this field. |
| `redirect_uris` | Callback addresses permitted to receive authorization responses. |
| `grant_types` | Grant types the client is allowed to use, such as `authorization_code`, `refresh_token`, or `client_credentials`. |
| `response_types` | Supported authorization response types, such as `code` in the Authorization Code Flow. |
| `scope` | Permission scopes the client may request; registering a scope does not automatically grant permission for every request. |
| `token_endpoint_auth_method` | How the client authenticates at the token endpoint, such as `client_secret_basic`, `private_key_jwt`, mTLS, or `none`. |
| `jwks_uri` | Address of the client's public key set, commonly used when the client authenticates with `private_key_jwt` or a key-based mechanism. |
| `client_name`, `logo_uri`, `contacts` | Information helping users and administrators identify the application, depending on provider policy. |

Registration identifies the client and constrains technical configuration. It does not replace user consent, authorization decisions at the Resource Server, or per-resource permission checks. The Authorization Server can still reject a request due to scopes, user policies, client status, or security conditions.

### 1.1. Static Registration and Dynamic Registration

**Static registration** is typically pre-configured by an administrator or developer in the identity provider's console. The application receives a `client_id`, declares callbacks, and chooses grants along with the authentication method. This approach suits internal applications, applications with clear release lifecycles, or integrations with a known set of OPs.

**Dynamic Client Registration** allows software to register client metadata via an endpoint published by the OP. Depending on policy, the endpoint may require an initial access token, a software statement, or administrator approval. Dynamic registration is useful when there are many tenants, many applications, or a frequently changing client ecosystem. The registration endpoint must be protected because attackers could abuse it to create rogue clients, declare malicious callbacks, or consume resources.

Regardless of how registration is performed, the client lifecycle must be managed: who owns it, which environment uses it, which redirect URIs remain valid, which credentials are active, expiration dates, and the revocation process when the application is decommissioned or compromised.

## 2. Distinguishing Public Clients and Confidential Clients

OAuth 2.0 classifies clients based on the ability to keep credentials secret in the deployment environment:

| Client type | Characteristics | Common examples |
| --- | --- | --- |
| **Confidential client** | Has a controlled environment to protect credentials from end users and unauthorized parties. | Web applications with a backend, services running on servers, workloads in managed infrastructure. |
| **Public client** | Cannot protect a shared credential from users or software that controls the device. | SPAs running in a browser, mobile or desktop applications installed on user devices. |

This classification is based on the actual capability of the environment, not merely on the platform name. A web application with a backend can be a confidential client because the backend holds credentials; if all OAuth logic runs in the browser, it is a public client. An automated service running in untrusted infrastructure or distributed to customers should also not be treated as confidential just because it lacks a user interface.

**A public client cannot be turned into a confidential client by embedding `client_secret` in source code.** Secrets placed in JavaScript downloaded to the browser, mobile installation packages, configuration files, or binaries can be extracted. That value is no longer a private secret of the application. Public clients typically use `token_endpoint_auth_method=none` and prove authorization code exchange eligibility using PKCE.

## 3. Web Server Application

A web server application has a backend running on servers controlled by the organization. The browser interacts with the application, while the backend is responsible for exchanging tokens with the OP. This is the typical model of a confidential client.

### 3.1. Appropriate Configuration and Flow

- Use the Authorization Code Flow; enable PKCE to protect the authorization code even when the client can authenticate at the token endpoint.
- Register specific HTTPS callbacks, for example `https://portal.example.com/oidc/callback`.
- Authenticate the client at the token endpoint using a method supported by the OP. `private_key_jwt` or mTLS can be used when key-based authentication is needed; `client_secret_basic` may suit simpler systems if the secret is well protected.
- Store private keys or secrets in a secret manager, key vault, or server platform credential management mechanism. Restrict which people and processes can read credentials.
- The backend receives tokens and manages the application session. The browser typically receives only a session cookie with appropriate security attributes, rather than having to hold full OAuth tokens.

### 3.2. Exchange Sequence

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant W as Web server / Client
    participant OP as Authorization Server / OP

    U->>B: Open app and choose sign in
    B->>W: Request sign in
    W->>W: Generate state, nonce, and PKCE verifier/challenge
    W-->>B: Redirect to authorization endpoint
    B->>OP: Authorization request
    OP->>U: Authenticate and handle consent if needed
    OP-->>B: Return authorization code to callback
    B->>W: Send callback with code and state
    W->>W: Verify state
    W->>OP: Exchange code, send PKCE verifier and client authentication
    OP-->>W: Return ID token and access token (if issued)
    W->>W: Verify ID token, create local session
    W-->>B: Set secure session cookie
```

### 3.3. Protection Points

The backend must validate `state`, verify the ID token against issuer, audience, signature, expiration, and nonce; and authenticate the client using the registered method. The Redirect URI must match the registered URI according to the OP's rules. Do not use wildcards or arbitrary user-supplied callbacks.

Session cookies should have `Secure`, `HttpOnly`, and `SameSite` attributes appropriate for the navigation flow. The application needs CSRF protection for state-changing operations, session lifetime management, and session identifier rotation after login. Do not write authorization codes, access tokens, refresh tokens, secrets, or private keys into logs, URLs, error reports, or browser analytics systems.

If the backend calls APIs on behalf of the user, bind the access token to the correct Resource Server and scopes. Do not use the ID token as a bearer credential for APIs. When the application only needs to confirm sign-in, the access token can be kept on the backend or omitted from storage if authorized API calls are not needed.

## 4. Single-Page Application (SPA)

An SPA runs most UI logic in the browser using JavaScript. Source code is downloaded and executed on the user's device, so the user can view, modify, or extract any value embedded in the application. Therefore, an SPA is a public client.

### 4.1. Appropriate Configuration and Flow

- Use the Authorization Code Flow with PKCE (`S256`), without relying on a client secret.
- Register exact callbacks, for example `https://app.example.com/auth/callback`.
- Set `token_endpoint_auth_method` to `none` if the SPA exchanges the code directly at the token endpoint.
- Request only necessary scopes and configure token endpoint CORS for the application's specific origin if the OP supports direct browser calls.
- Verify `state`, nonce, and OIDC results before creating logged-in state in the application.

PKCE protects the authorization code by requiring the party exchanging the code to supply the `code_verifier` corresponding to the challenge sent at the start. It does not protect the access token after the token has been issued and does not prevent malicious JavaScript running in the same origin from reading data accessible to the application.

### 4.2. Risks of Storing Tokens in the Browser

JavaScript in the same origin can access data stored by the application in memory or Web Storage. If an attacker exploits Cross-Site Scripting (XSS), tokens can be read or used on behalf of the user. `localStorage` persists across page opens and can be accessed by JavaScript, so it should not be treated as a secure store for refresh tokens or high-value access tokens. Storing tokens in memory reduces persistence after page reloads but does not eliminate XSS risk while the token remains valid.

Measures that must be combined:

- Apply Content Security Policy (CSP), output encoding, dependency control, and avoid injecting untrusted HTML to reduce XSS risk.
- Keep tokens as narrow in scope and short-lived as possible; avoid putting tokens in URLs, browser history, logs, or telemetry data.
- If the OP issues refresh tokens to public clients, protections such as refresh token rotation or sender-constrained refresh tokens are needed per OP policy; detect reuse of rotated tokens and revoke the token family when necessary.
- Allow only specific CORS origins. CORS controls whether the browser lets JavaScript read cross-origin responses; it is not a client authentication mechanism and does not replace token verification.
- Consider a Backend for Frontend (BFF): the backend holds tokens while the browser uses a session cookie. A BFF reduces OAuth token exposure in JavaScript but still requires proper CSRF protection, XSS defense, and session management.

Do not use the Implicit Flow for new applications. Authorization Code Flow with PKCE is the suitable choice for modern SPAs; if the architecture can include a backend, BFF is an option that reduces the amount of credentials held directly by the browser.

## 5. Native Application: Mobile and Desktop

Native apps are installed on users' devices, such as iOS, Android, or desktop applications. Developers do not have complete control over the device, so native applications are also public clients. Source code can be analyzed and secrets embedded in binaries cannot be considered shared secrets.

### 5.1. Sign-In Flow

Native apps should use Authorization Code Flow with PKCE and open an **external user-agent** (typically the system browser) for the user to authenticate at the OP. The system browser enables leveraging SSO sessions and browser protections; the application should not collect OP passwords inside a web view controlled by the application itself.

The application generates `state`, `nonce`, and the PKCE verifier before opening the browser. After the OP authenticates, the browser passes the authorization code back to the application's redirect URI. The application verifies `state`, sends the code along with the verifier to the token endpoint, and handles tokens according to platform storage policy.

### 5.2. Redirect URI Types

| Callback type | How it works | Security notes |
| --- | --- | --- |
| **App-claimed HTTPS URI** | The operating system associates a verified HTTPS domain with the application, such as Universal Links or Android App Links. | Can reduce the risk of another app intercepting the callback; requires proper domain configuration and verification. |
| **Private-use URI scheme** | Uses an app-specific scheme, typically reverse-domain format, e.g., `com.example.mobile:/oauth2redirect`. | Schemes can be registered in duplicate by other apps; PKCE and state validation are critical. |
| **Loopback redirect** | A desktop app opens a loopback port on the device, such as a localhost address with a dynamic port. | Suitable only for native apps on devices with loopback; follow platform/standard rules for address and port. |

The Authorization Server needs to apply redirect registration rules designed for native apps. Certain details like loopback ports may be handled flexibly under native app standards, but arbitrary domain or path wildcards should not be opened up. When possible, prefer verified app-claimed HTTPS URIs.

### 5.3. Token Storage and Protection

If the application needs to store a refresh token to maintain sessions, use the secure storage provided by the operating system, such as Keychain or Android Keystore-backed storage, and restrict access to the application. Avoid storing tokens in plain text files, logs, clipboard, or unprotected backup areas. Device locks and biometrics can increase protection when accessing local data, but do not replace server-side token verification.

The application must process callbacks only for initiated transactions, avoiding accepting codes arriving from unrelated intents or URLs. PKCE reduces the risk of another app intercepting the authorization code and exchanging it for tokens; `state` binds the callback to the original request. Secrets embedded in native applications are not a reliable client authentication method.

## 6. Automated Workloads and Service-to-Service

An automated workload is a process or service calling APIs without an interactive user at the time tokens are obtained. Examples include scheduled data processing jobs, queue workers, backend services calling an internal API, or deployment tasks. In this case, the client represents the workload or service principal, not an end user.

### 6.1. Client Credentials Grant

When a service needs access under its own identity, OAuth 2.0 typically uses the **Client Credentials Grant**. The client authenticates with the token endpoint and requests an access token with granted scopes. There is no authorization code, redirect URI, or interactive user consent in this flow.

```mermaid
sequenceDiagram
    participant S as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server

    S->>AS: Authenticate client and request token (client_credentials)
    AS->>AS: Validate client, credentials, and scope
    AS-->>S: Return access token
    S->>API: Call API with access token
    API->>API: Verify token, audience, and permissions
    API-->>S: Return permitted result
```

The access token needs an audience matching the target API and the minimum necessary scopes. The Resource Server must check the token and access permissions on every operation. A token representing a workload does not equate to an end-user identity; do not use it to assume a logged-in user exists.

### 6.2. Workload Authentication

Common options include:

- **`private_key_jwt`:** the workload uses a private key to sign a JWT client assertion; the Authorization Server verifies using a registered public key or JWKS. The private key must be protected in a key vault or key management service.
- **mTLS:** the workload uses a client certificate to authenticate at the TLS layer. This approach fits when infrastructure can manage certificates, distribution, and key rotation.
- **Client secret:** can be used in simple systems if the secret is randomly generated, stored in a secret manager, access-controlled, and rotated. Do not place secrets in repositories, public images, broadly readable configuration variables, or logs.
- **Workload identity federation:** the workload obtains short-lived identity proof from the execution environment or trusted platform, then uses an exchange mechanism supported by the Authorization Server to receive tokens. This reduces the need to distribute long-lived static secrets; issuer, subject, audience, and trust conditions must be restricted.

A single long-lived credential should not be shared across all services or environments. Each workload should have its own identity, least privilege, specific resource scope, and independent revocability. Prefer short-lived tokens; if it is necessary to prove a token is only used by the client holding a key, consider sender-constrained access tokens such as mTLS or DPoP when supported by the system.

### 6.3. When Not to Use Client Credentials?

If a service calls an API on behalf of a user and access depends on that user's consent or permissions, Client Credentials cannot represent the user by itself. The system needs an appropriate delegated authorization flow, such as Authorization Code Flow at the step where the user grants permission, after which the backend manages issued tokens according to policy. Do not use user passwords in automated jobs and do not use the Resource Owner Password Credentials Grant for new designs.

## 7. Comparison of the Four Client Types

| Criterion | Web server | SPA | Native app | Automated workload |
| --- | --- | --- | --- | --- |
| Execution environment | Organization-managed backend | JavaScript in the browser | User's device | Server, container, job, or service runtime environment |
| Common classification | Confidential | Public | Public | Confidential if environment keeps credentials secure |
| Common flow | Authorization Code + PKCE | Authorization Code + PKCE | Authorization Code + PKCE | Client Credentials or workload identity federation |
| Redirect URI | Registered HTTPS callback | Registered HTTPS callback | App-claimed HTTPS, private-use scheme, or loopback | Usually no redirect URI needed |
| Authentication at token endpoint | Secret, private key JWT, or mTLS | `none`; PKCE protects code exchange | `none`; PKCE protects code exchange | Private key JWT, mTLS, secret, or federation |
| Token storage | Usually on backend | Browser memory or backend via BFF | OS secure storage | Process memory or workload secret/key vault |
| Represented identity | Signed-in user when calling APIs on their behalf | Signed-in user | Signed-in user | The workload/service itself, unless a separate delegated flow exists |

These are common patterns, not classification rules based solely on application names. For example, a product might have an SPA as the UI and a BFF backend as the confidential client; in that case, the browser does not directly hold client credentials or OAuth tokens.

## 8. Secure Client Registration Process

When integrating an application with an OP or Authorization Server, follow this sequence:

1. **Identify principal and purpose:** does the client represent a user or a workload? Does it need to authenticate users, access APIs on behalf of users, or call APIs with the service's own permissions?
2. **Choose client type:** determine whether the environment can actually keep credentials secret. Do not declare a public client as confidential just to use a secret.
3. **Select minimal grants:** use Authorization Code + PKCE for user sign-in; use Client Credentials for workload permissions; avoid enabling grants not used by the application.
4. **Declare exact redirect URIs:** register only callbacks under the application's control; verify scheme, host, port, and path per platform rules.
5. **Select client authentication method:** public clients use `none` combined with PKCE; confidential clients choose a method supported by the OP that matches key protection capability.
6. **Limit scopes and audience:** request only necessary permissions, restrict APIs receiving tokens, and apply appropriate consent/authorization policies.
7. **Protect credentials and tokens:** use a secret manager or key vault, restrict access permissions, do not log secrets, and maintain a rotation process.
8. **Review lifecycle:** track owner, environment, callbacks, grants, credentials, expiration dates, and revoke the client when no longer in use.

Conceptual configuration example for a web server confidential client:

```json
{
  "client_name": "Employee Portal",
  "redirect_uris": ["https://portal.example.com/oidc/callback"],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile"
}
```

Conceptual configuration example for an SPA public client:

```json
{
  "client_name": "Employee Portal SPA",
  "redirect_uris": ["https://app.example.com/auth/callback"],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none",
  "scope": "openid profile"
}
```

These are metadata examples to illustrate design decisions; supported field names, default values, and mandatory conditions may vary by protocol version or provider. Cross-check the OP's metadata and registration documentation before applying.

## 9. Common Design Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Embedding `client_secret` in an SPA or mobile app | The secret can be extracted and used to impersonate the client. | Register as a public client, use Authorization Code + PKCE. |
| Using wildcards or uncontrolled callbacks | Authorization codes can be redirected to an attacker's endpoint. | Register exact redirect URIs and remove legacy callbacks. |
| Letting an SPA hold long-lived refresh tokens without protection | XSS or browser data leaks can hijack sessions long-term. | Consider BFF; if issuing refresh tokens to public clients, apply rotation or sender constraints. |
| Using CORS instead of client authentication | An origin allowed to read responses does not prove a valid application. | Verify client/tokens per protocol; configure CORS only as a browser policy layer. |
| Sharing the same secret across multiple workloads | One compromised service can expose the identity of other services. | Issue separate identities and credentials, limit permissions, and rotate independently. |
| Using Client Credentials to act for a user | APIs do not receive user authorization context and consent. | Use an appropriate delegated flow if actions are performed on behalf of a user. |
| Enabling all grants when registering a client | Increases attack surface and complicates review. | Enable only the grants and scopes the application actually needs. |
| Using Implicit Flow or password grant for new applications | Increases token exposure risk or handles user credentials insecurely. | Use Authorization Code + PKCE or appropriate machine-to-machine flows. |

## 10. Review Checklist

Before putting an integration into use, confirm:

- [ ] The client is classified as public/confidential according to the actual environment's ability to keep credentials.
- [ ] Grants and response types include only what the application needs.
- [ ] Authorization Code Flow uses PKCE; callbacks are registered accurately and `state`/`nonce` are verified.
- [ ] Public clients contain no client secrets; confidential clients store credentials in protected storage.
- [ ] Scopes, audiences, and permissions at the Resource Server are restricted as needed.
- [ ] Tokens are stored and transmitted over appropriate channels; never appear in URLs or logs.
- [ ] Public client refresh tokens have appropriate replay protection measures if issued.
- [ ] Workloads have dedicated identities, short-lived credentials, or federation mechanisms when feasible.
- [ ] Processes exist for credential rotation, revocation, and disabling clients when needed.

When choosing a configuration, start with the question **where does the client run and who can read its credentials?** Controlled backends can protect keys and operate as confidential clients; code running in browsers or on user devices must be treated as public clients; automated workloads require machine-to-machine identities and least privilege. From there, select the appropriate grant, redirect URI, authentication method, and token storage approach.
