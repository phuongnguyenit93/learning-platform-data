# Resource Owner Password Credentials and Password-Sharing Risks

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Standards and Legacy Systems** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

Resource Owner Password Credentials (ROPC), also known as the Password Grant, is a historical OAuth 2.0 grant type. In this grant, the user enters their username and password directly into the client application; the client sends those credentials to the Token Endpoint in exchange for an access token. This exposes the user's password to the client and puts the client in a position to collect, log, store, or reuse the credential.

ROPC was included in OAuth 2.0 in RFC 6749 §4.3 for certain high-trust systems that could not use other grants. However, modern OAuth security practice has changed. **The OAuth 2.0 Security Best Current Practice (RFC 9700) specifies that ROPC MUST NOT be used**. ROPC does not fit modern authentication models, especially when MFA, passkeys, federated login, consent, step-up authentication, or adaptive access policies are required.

After this lesson, learners can:

- Describe historical ROPC and recognize a Password Grant request.
- Explain why clients should not collect or share user passwords.
- Distinguish user authentication from client authentication.
- Explain risks involving phishing, credential leakage, MFA, federation, and account recovery.
- Understand why ROPC is not an OIDC Authentication Flow and does not by default return an ID Token.
- Choose Authorization Code + PKCE, Device Authorization Grant, or Client Credentials based on application type.
- Plan the removal of the Password Grant from legacy systems.

## What Is ROPC?

In the Password Grant, the Resource Owner provides login credentials directly to the OAuth client. The client forwards the username/password to the Authorization Server via the Token Endpoint. If authentication succeeds and policy allows, the Authorization Server issues an access token.

Historical flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client application
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Enter username and password
    Note over U,C: Client sees the user's password
    C->>AS: POST /token with grant_type=password and credentials
    AS->>AS: Authenticate user and evaluate policy
    AS-->>C: Access token (possibly refresh token under legacy policy)
    C->>API: Call API with access token
    API-->>C: Response
```

Unlike the Authorization Code Flow, the browser is not directed to the Authorization Server's login page for the user to enter credentials there. The client collects the password directly. This is the broken trust boundary: an application being granted scoped resource access also receives the root credential used to log into the identity system.

### Historical Password Grant request

Illustrative example per RFC 6749:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=password&username=alice&password=<user-password>&scope=profile%20records.read
```

Client authentication in the header applies only if the client is confidential and has registered that method. Public clients might send `client_id` if required by the server, but `client_id` is not a secret and does not prove the client holds a secure credential.

The example above is solely for recognizing a legacy protocol. Do not implement new Password Grants and do not use this example as a login template for modern applications.

### Historical response

A successful response may look like:

```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "profile records.read"
}
```

A refresh token may be issued depending on policy and historical implementation, but it is not guaranteed. The Password Grant does not define an OIDC ID Token. If a vendor adds an ID Token to their proprietary flow, that is vendor-specific behavior and must not be treated as a standard OIDC Authentication Flow.

## Why Is ROPC No Longer Appropriate?

### The client sees the user's password

Client applications can be compromised, reverse-engineered, debugged, or replaced. When a client receives a password, the credential can leak through:

- Application logs, HTTP body logging, crash reports, analytics, or telemetry.
- Process memory, debug traces, clipboards, autofill, or crash dumps.
- Malware, third-party libraries, or scripts running inside the same app.
- Intermediate backends, reverse proxies, gateways, or customer support systems.
- Insecure on-device storage, configuration files, or databases.

TLS protects data in transit, but it does not prevent the client itself, middleware, or logging systems controlled by the client from seeing the password. Clearing the password after exchanging it for a token also cannot guarantee the credential was not copied or logged beforehand.

### Weakens trust boundaries and enables phishing

Users are trained to enter their account passwords into multiple applications instead of only at the identity provider's login page. A rogue application can create a look-alike login form to harvest credentials.

Once a password is exposed, attackers can try reusing it directly against the OP, email, VPN, or other systems if the user reuses passwords. Narrowly scoped tokens do not eliminate the risk of the underlying root credential being stolen.

### Poor support for multi-step and modern authentication

ROPC requires the client to collect credentials and send them straight to the Token Endpoint. This model lacks a standard interactive flow for the OP to orchestrate multi-step challenges such as:

- Multi-Factor Authentication (MFA) with device challenges or approvals.
- Passkeys/WebAuthn and passwordless authentication.
- Account selection, federated login, or redirection to external identity providers.
- Clear consent screens detailing individual resources/scopes.
- Step-up authentication based on risk, assurance level, or transaction.
- Password resets, account recovery, CAPTCHAs, and credential-stuffing defenses.

Some systems bolt custom mechanisms onto the Password Grant, but those extensions do not fix the core flaw: the client still handles the password and sits in the user authentication path.

### Bypasses centralized Authorization Server controls

When users enter passwords inside the client, the Authorization Server no longer fully controls the UI, login page origin, or how the client handles credentials. The OP struggles to consistently enforce interactive policies, device posture checks, federated login, consent, and step-up auth.

This also makes changing authentication methods harder. For example, an OP migrating from passwords to passkeys would have to coordinate changes across every client collecting passwords rather than updating a single centralized login endpoint.

### Increases credential stuffing and password reuse risk

If an application is breached and stores passwords, leaked credentials can be replayed across other services. If applications lack uniform lockout/rate limiting, attackers can target multiple accounts or abuse clients for credential stuffing.

Rate limiting at the Token Endpoint does not fully solve the issue because credentials already pass through the client and can be attacked before reaching the OP.

## How Does ROPC Differ from Client Authentication?

These two types of authentication represent two different principals:

| Mechanism | Whose credential does it represent? | Purpose |
|---|---|---|
| User authentication | End-User | Verifies who is logging in. |
| Client authentication | OAuth client | Verifies which confidential client application is calling the Token Endpoint. |
| ROPC | Client collects End-User credentials | Sends the user's username/password to the Token Endpoint to obtain a token. |
| Client Credentials Grant | Client/service principal | Issues a token for the workload itself, with no user involved in the grant. |

A confidential client can authenticate with a client secret or private key while still sending a user's password via ROPC. Successful client authentication does not make password sharing safe.

Never substitute a client secret for a user password and call it user login. A client secret authenticates the application, not the End-User.

## ROPC Is Not an OIDC Authentication Flow

OAuth 2.0 focuses on authorizing resource access. OpenID Connect adds a standardized user authentication layer on top of OAuth 2.0, with well-defined flows and ID Tokens.

OAuth 2.0 ROPC is not an OIDC Authentication Flow. Therefore:

- Do not assume the Password Grant returns an ID Token.
- Do not use an access token as a substitute for an ID Token to log a user into an RP.
- Do not infer `auth_time`, `nonce`, `acr`, or `amr` from a Password Grant response.
- Do not treat the presence of `sub` in an access token as sufficient to complete an OIDC login.

When user login via OIDC is needed, use the Authorization Code Flow and validate the ID Token per OIDC Core. For browser/native apps, combine with PKCE and use the appropriate browser/system user-agent.

## Modern Alternatives

Replace ROPC with the flow suited to the client type and user interaction model:

| Scenario | Recommended approach | Why |
|---|---|---|
| Web application with backend | OIDC Authorization Code Flow | Users log in at the OP; backend exchanges the code over the back channel. |
| SPA/browser application | Authorization Code + PKCE; consider BFF | Browsers avoid holding client secrets; OP owns the login UI. |
| Mobile/native application | Authorization Code + PKCE via system browser | App does not collect passwords; supports OP SSO and MFA. |
| CLI or input-constrained device | Device Authorization Grant (RFC 8628) | Device shows a code; user authenticates in a browser on another device. |
| Service-to-service without End-User | Client Credentials or workload identity | Authenticates the workload with its own identity rather than an employee password. |
| Service calling API on behalf of user | Authorization Code/delegated token; Token Exchange if downstream audience differs | Preserves user and actor context per policy. |

### Authorization Code Flow with PKCE

This is the standard replacement for ROPC in user-interactive applications:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Browser/App client
    participant OP as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Initiate login
    C->>C: Generate state, nonce, code_verifier
    C->>OP: Redirect /authorize with code_challenge
    OP->>U: Display login/MFA/passkey/consent page
    U->>OP: Authenticate directly at OP
    OP-->>C: Redirect callback with authorization code
    C->>OP: POST /token with code + code_verifier
    OP-->>C: Access token + ID Token (OIDC)
    C->>C: Check state, nonce, and validate ID Token
    C->>API: Call API using access token
    API-->>C: Response
```

Crucially, the client never receives the password. The OP controls the login page and can apply MFA, passkeys, federation, consent, or step-up per policy. The authorization code is short-lived, single-use, and bound to the PKCE verifier.

Key safeguards:

- Use `code_challenge_method=S256`; do not roll weak PKCE or reuse verifiers.
- Generate and validate `state` to bind callbacks to transactions and prevent CSRF.
- For OIDC, generate and verify `nonce` in the ID Token.
- Register exact redirect URIs to prevent open redirects.
- Use a trusted issuer and verify `iss`, `aud`, signature, expiration, and required claims.
- Never log authorization codes, verifiers, access tokens, or ID Tokens.

### Device Authorization Grant for CLIs and constrained devices

Devices lacking a capable browser or convenient input can use the Device Authorization Grant. The client requests a device code and user code, displaying the verification URI and code to the user. The user opens a browser on another device, logs in at the OP, and approves the request. The device polls the Token Endpoint at the specified interval to receive tokens once authorization completes.

This model still leaves password collection and MFA/consent to the OP. The CLI or device never needs to know the user's password.

### Client Credentials for workloads

If a task does not act on behalf of a user, use a workload/service account identity. The client authenticates using its registered method—such as `private_key_jwt`, mTLS, or managed credentials—and requests an access token with minimal scope/resource.

Never use employee usernames/passwords for cron jobs, workers, or service-to-service calls. Never spoof a user's `sub` in Client Credentials to make a request look End-User-authorized.

## Plan to Remove ROPC from Legacy Systems

A legacy system may have multiple applications integrated with the Password Grant. Removal requires an inventory, client classification, and migration plan so an insecure authentication path is not left running inadvertently.

### 1. Build an inventory

Identify all clients sending `grant_type=password`:

- Client ID, owner, application type, and environment.
- Request volume, user count, and active resources/scopes.
- Whether passwords are stored; which proxies, logs, or support systems passwords traverse.
- Whether custom MFA, federation, refresh tokens, or password resets are used.
- Which downstream systems rely on tokens issued via ROPC.

Do not read or export real passwords when building the inventory. Use redacted logs, client registrations, and safe telemetry.

### 2. Classify clients and select replacement flows

| Legacy client | Migration path |
|---|---|
| Web app with backend | Authorization Code Flow; backend holds client credentials and handles callbacks. |
| SPA | Authorization Code + PKCE or BFF; do not embed secrets. |
| Mobile app | Authorization Code + PKCE via system browser. |
| CLI/terminal where direct login is inconvenient | Device Authorization Grant. |
| Background service | Client Credentials/workload identity if no user context; delegated flow/Token Exchange if acting on behalf of a user. |
| Application needing only user authentication | OIDC Authorization Code Flow and ID Token validation. |

### 3. Move login UI back to the OP

Remove username/password forms managed by the client. Replace them with redirects to the OP/Authorization Endpoint. The OP will handle passwords, passkeys, MFA, federation, consent, and account recovery.

If brand consistency is required, customize the UI at the OP using provider capabilities; do not clone the OP login screen into the client and submit credentials via a separate API.

### 4. Migrate token and session handling

Clients must handle authorization codes, PKCE, `state`, `nonce`, callbacks, and token lifecycles. With a BFF, tokens stay on the backend while the browser holds only a session cookie with appropriate `HttpOnly`, `Secure`, `SameSite` flags and CSRF protection.

If the client is an SPA/mobile public client, do not add a static client secret to the bundle or binary. Design storage, refresh token rotation/sender constraints, and logout following platform/provider security guidance.

### 5. Roll out by cohort and monitor

- Pilot with a small client cohort with clear ownership and a rollback plan.
- Verify MFA, passkeys, federation, consent, session renewal, logout, and account recovery.
- Measure authorization callback errors, token exchange errors, login completion, and API authorization.
- Never write passwords, authorization codes, verifiers, or tokens into telemetry.
- Announce Password Grant retirement dates and guide users if re-login is needed.

### 6. Disable the Password Grant

Once clients have migrated:

1. Stop registering the Password Grant for new clients.
2. Reject `grant_type=password` for migrated clients.
3. Monitor remaining requests and contact owners of unmigrated clients.
4. Revoke legacy refresh tokens/sessions per policy and notify users if necessary.
5. Completely disable the Password Grant at the Authorization Server once no legitimate clients depend on it.
6. Verify the token endpoint rejects ROPC and no alternative path continues collecting passwords.

Do not keep ROPC as a silent fallback when Authorization Code Flow fails. If a client cannot migrate immediately, establish a time-bound retirement plan and risk-isolation controls approved by the accountable owner; this does not make ROPC compliant with RFC 9700.

## Temporary Controls During Migration

The goal is to reduce short-term exposure prior to disabling ROPC, not to legitimize keeping it.

- Explicitly restrict which clients may call it; never expose the password endpoint to arbitrary clients.
- Restrict networks and environments calling the Token Endpoint; require TLS.
- Redact passwords from access logs, application logs, traces, APMs, crash reports, and support tooling.
- Never store passwords in databases, caches, analytics, or devices; never pass them in URLs/query strings.
- Rate-limit, detect credential stuffing, and monitor anomalies by account/client/IP.
- Revoke/reset passwords if credential compromise is evidenced; do not merely rotate the client secret.
- Restrict scopes, audiences, and access token lifetimes per risk; do not issue long-lived refresh tokens by default.
- Assign an end date and owner for each client still depending on ROPC.

These controls only partially mitigate impact. They do not resolve the fact that the client still receives passwords and do not replace the requirement to retire ROPC.

## Common Misconceptions

| Misconception | Reality |
|---|---|
| Using HTTPS makes ROPC safe | TLS only protects the transport channel; the client still sees the password and can log or leak it. |
| The client is an internal app so it can handle passwords | Internal apps still have logs, libraries, admins, malware, and supply-chain risks. RFC 9700 prohibits ROPC for new choices. |
| Strong client authentication makes the password grant safe | Client auth verifies the app; it does not eliminate the client receiving user credentials. |
| Password Grant always returns an ID Token | ROPC is a historical OAuth grant; it is not a standard OIDC Authentication Flow. |
| Implementing custom MFA in the app equals OIDC MFA | Custom client MFA does not produce standardized interactive flows or assurance across the OP and other RPs. |
| Simply deleting the password after receiving the token is enough | Credentials may already have been logged, copied, or read from memory before deletion. |
| Client Credentials can replace ROPC in all cases | Client Credentials represents a service/client, not an End-User. |
| ROPC is only dangerous for public clients | Confidential clients still receive user passwords; the architectural risk remains. |
| Keep ROPC as a fallback when SSO fails | A fallback continues training users to share passwords and creates a policy bypass path. |

## End-to-End Example

A legacy records management application has its own username/password screen. Its backend sends credentials to the Token Endpoint using `grant_type=password`, obtains an access token, and calls the Records API.

1. The security team identifies client `legacy-records-ui` as still using the Password Grant and locates the application owner.
2. The team confirms the client collects passwords, has middleware logging request bodies in staging, and lacks support for the OP's interactive passkey/MFA flows.
3. The application is migrated to OIDC Authorization Code Flow. The browser redirects to the OP; the OP handles login, MFA, and consent.
4. The client generates `state`, `nonce`, and PKCE verifier/challenge; the callback verifies `state`, exchanges the code with the verifier, and validates the ID Token.
5. The backend/BFF holds the access token per design; the browser receives no client secret. The Records API receives an access token with the proper audience and minimal scopes.
6. The team rolls out by cohort, monitors callback errors, and helps users enroll in passkeys/MFA.
7. Once clients have migrated, the Authorization Server rejects `grant_type=password`, revokes legacy refresh tokens per policy, and checks logs to confirm zero remaining ROPC requests.

If the application needs to run a background job unrelated to a user, the team creates a dedicated service principal and uses Client Credentials/workload identity. Do not keep an employee's password in a job simply to avoid implementing service identity.

## Key Principles to Remember

- ROPC/Password Grant is a historical grant in RFC 6749 §4.3; RFC 9700 states it must not be used.
- ROPC exposes user passwords to the client; TLS, client authentication, or clearing the password after the request do not fix this core risk.
- Client authentication verifies the application; user authentication verifies the End-User. The two credential types are not interchangeable.
- ROPC is not an OIDC Authentication Flow and does not guarantee ID Token issuance.
- Use Authorization Code + PKCE for user-facing apps; Device Authorization Grant for constrained devices/CLIs; Client Credentials/workload identity for userless service-to-service calls.
- When downstream APIs must be called on behalf of a user, preserve delegation context and use Token Exchange if supported by policy and the Authorization Server.
- Migration requires client inventory, moving login to the OP, updating token/session handling, cohort monitoring, and disabling the Password Grant.
- Interim mitigations during transition do not replace retiring ROPC; never keep it as an indefinite fallback.

## References

- [RFC 6749 §4.3 — Resource Owner Password Credentials Grant](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.3)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html)
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628.html)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
