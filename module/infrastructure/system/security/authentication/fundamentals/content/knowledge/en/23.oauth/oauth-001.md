# What is OAuth — An Authorization Framework for Applications and APIs

A user wants a work calendar application to read their schedule from another service. The application needs to be granted permissions within a limited scope, without requiring the user to hand over their calendar service password to the application. **OAuth 2.0 solves the problem of delegated authorization:** an authorization server issues a token to a client so the client can access a resource server according to the approved permissions, scope, and lifetime.

OAuth commonly appears in third-party account sign-in, connecting applications with APIs, enterprise integrations, and service-to-service communication. However, a clear distinction must be made: **OAuth 2.0 is an authorization framework, not a complete user identity authentication protocol.** When an application needs to receive a standardized sign-in result, OpenID Connect (OIDC) adds an authentication layer on top of OAuth 2.0.

This lesson belongs to the **OAuth** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The content connects OAuth with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will model trust boundaries, choose the right flow, protect tokens, and defend against phishing, replay, callback spoofing, and privilege abuse.

## 1. Learning Outcomes

After this lesson, learners can:

- Explain what problem OAuth 2.0 solves and distinguish authorization from authentication.
- Identify the four roles: resource owner, client, authorization server, and resource server.
- Distinguish public clients from confidential clients, and authorization grants from access tokens.
- Describe Authorization Code Flow + PKCE and select the appropriate flow for web, SPA, mobile, input-constrained devices, and workloads.
- Explain access tokens, refresh tokens, scope, audience, consent, and lifetime.
- Distinguish OAuth from OpenID Connect; understand the roles of ID tokens, `state`, `nonce`, and issuer.
- Recognize legacy or unsuitable flows, such as Implicit Grant and Resource Owner Password Credentials Grant.
- Design controls for redirect URIs, PKCE, client authentication, token storage, refresh rotation, revocation, and API authorization.
- Write test criteria for code interception, CSRF, token substitution, replay, scope escalation, and cross-tenant access.

## 2. What Problem Does OAuth 2.0 Solve?

Before OAuth, a common integration pattern was to ask the user to provide their source service username/password to a third-party application. This approach creates multiple risks:

- The third-party application can see the password and use it beyond the original intent.
- Users must share their root credentials, making it difficult to restrict permissions per application.
- When wanting to revoke access for one application, the user might have to change their password, affecting other devices/services.
- The source service has difficulty knowing which data an application is accessing and within what scope.

OAuth replaces the password-sharing model with a permission-granting process:

1. The client requests specific access permissions.
2. The authorization server authenticates the resource owner according to its policy and requests consent when needed.
3. The authorization server issues an authorization code or token according to the permitted grant.
4. The client uses the access token to call the resource server.
5. The resource server validates the token and permissions before returning data.

Users can grant permission to read their calendar without handing over their password; later, they can revoke the application's grant without necessarily changing their password.

### OAuth Is a Framework, Not a Login Screen

OAuth does not mandate a specific login UI, nor does it require every system to have a consent screen. It defines roles, grants, tokens, and how a client is authorized. The authorization server can authenticate users with a password, passkey, MFA, certificate, or another mechanism; those authentication methods fall under the authentication system's policy.

An application displaying a "Sign in with X" button usually needs **OpenID Connect**, because the application wants to know who the logged-in user is. If the application only needs API access on behalf of the user, OAuth can be the appropriate layer; however, a separate contract is needed to obtain identity if the business logic requires it.

## 3. Four Roles in OAuth

| Role | Meaning | Example |
| --- | --- | --- |
| **Resource owner** | Entity capable of granting access to a resource; usually a user | Owner of a work calendar |
| **Client** | Application requesting access on behalf of the resource owner or under the client's own identity | Calendar app on a phone |
| **Authorization server (AS)** | Authenticates/authorizes according to policy and issues tokens | Identity/authorization service |
| **Resource server (RS)** | Hosts protected resources and validates access tokens | Calendar API |

A client can be a web application, SPA, mobile app, desktop app, or workload. A system may combine AS and RS in deployment, but their protocol roles remain distinct: AS decides whether to issue a token; RS decides whether to accept the token and allow a specific action.

### Relationship Example

```mermaid
flowchart LR
    U[Resource owner] -->|Sign in / consent| AS[Authorization server]
    C[Client application] -->|Authorization request| AS
    AS -->|Access token| C
    C -->|Token + API request| RS[Resource server]
    RS --> D[(Protected resource)]
    AS -. authenticates per policy .-> U
```

The client does not receive the resource owner's root password in the Authorization Code Flow. The client receives a code and exchanges it for a token; the token carries permissions and a lifetime governed by the AS.

## 4. Public Clients and Confidential Clients

A client's ability to keep secrets affects how the client is authenticated:

- **Confidential client:** has a server-side environment capable of protecting client credentials, such as a web backend or service. It can authenticate at the token endpoint using a method supported by the AS.
- **Public client:** cannot maintain long-term secrets, such as an SPA running in a browser, or a mobile or desktop application distributed to users. Any secret embedded in source code/installation packages can be extracted.

| Client Type | Example | Principle |
| --- | --- | --- |
| Server-side web app | Website backend/BFF | Keep client credentials on the server; use Authorization Code + PKCE; protect session/token store |
| SPA | JavaScript running in a browser | Treat as a public client; do not embed client secrets; use Authorization Code + PKCE |
| Mobile/desktop | Application installed on a device | Treat as a public client; use PKCE and platform-appropriate redirect URIs |
| Service/workload | Backend calling an API on behalf of the workload itself | Can be a confidential client; use strong client authentication or workload identity |

A `client_id` is not a secret. A client secret in an SPA or mobile package does not turn a public client into a confidential client. PKCE is also not a client secret; it binds the authorization code to a specific initiation.

## 5. Authorization Code Flow + PKCE

For user-interactive applications, **Authorization Code Flow + PKCE** is the standard and recommended model for both public clients and confidential clients. This flow separates redirecting the user to the AS from exchanging the authorization code for a token.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Request to connect account
    C->>C: Generate state, code_verifier, code_challenge
    C->>AS: Authorization request + code_challenge
    AS->>U: Authenticate and request consent per policy
    U->>AS: Complete
    AS-->>C: Redirect with authorization code + state
    C->>C: Verify state
    C->>AS: Token request + code + code_verifier
    AS->>AS: Validate code, client, redirect URI, PKCE
    AS-->>C: Access token (possibly with refresh token)
    C->>RS: API request + access token
    RS->>RS: Verify token and permissions
    RS-->>C: Permitted data
```

### 5.1. Generating PKCE Verifier and Challenge

The client generates a random `code_verifier` with sufficient entropy and retains it only for the ongoing transaction. The client computes `code_challenge` by applying SHA-256 and then Base64url encoding using the `S256` method.

```text
code_verifier  = random high-entropy string
code_challenge = BASE64URL-ENCODE(SHA256(code_verifier))
code_challenge_method = S256
```

The client sends the challenge in the authorization request, then sends the verifier when exchanging the code at the token endpoint. The AS only issues a token if the verifier matches the challenge stored for that authorization code. An attacker who intercepts the authorization code without the verifier cannot exchange the code for a token.

Do not use `plain` when `S256` can be used; do not use a fixed, predictable, or cross-transaction shared verifier. Each authorization request requires a new verifier.

### 5.2. Illustrative Authorization Request

```http
GET /authorize?response_type=code
    &client_id=calendar-client
    &redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback
    &scope=calendar.read%20profile
    &state=<random-state>
    &code_challenge=<base64url-sha256-challenge>
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
```

This is a condensed example; in a real request, the query string is properly encoded and on a single line. `redirect_uri` must be registered and matched according to AS policy. Never take an arbitrary redirect URL from a user parameter.

### 5.3. Illustrative Token Request

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&
client_id=calendar-client&
code_verifier=<original-code-verifier>
```

A confidential client must also authenticate itself using its registered method, such as a server-protected client secret or private-key client authentication. A public client does not have a trustworthy client secret; PKCE is the necessary code-binding layer.

### 5.4. Role of State

`state` is a random value generated by the client and held for the transaction; the client matches the state received at the callback against the pending transaction. This helps prevent CSRF/login CSRF and binding a callback to the wrong session. State should be:

- Sufficiently random and unpredictable.
- Bound to the exact browser/session and initiating transaction.
- Given a TTL and single-use only.
- Free of sensitive data or unvalidated arbitrary URLs.

PKCE and state address related bindings, but neither should be omitted just because the other is implemented; follow protocol and library best practices.

## 6. Common Grants and Flows

OAuth 2.0 has multiple grants serving different client types and scenarios. Choose a grant based on who is requesting permission, whether a user is interacting, and how well the client can protect credentials.

| Grant/flow | Scenario | Security Notes |
| --- | --- | --- |
| **Authorization Code + PKCE** | Web, SPA, mobile, desktop apps needing permissions on behalf of a user | Standard choice; protect redirect, state, PKCE, and tokens |
| **Client Credentials** | Workload/client accessing an API under the client's own permissions | Does not represent a user; protect client authentication and scope |
| **Device Authorization Grant** | Input/display-constrained devices like TVs or IoT devices | User authenticates on a second device; defend against phishing and user-code abuse |
| **Refresh Token** | Client requests a new access token after the access token expires | A token re-issuance mechanism, not a new user login grant |
| **Token Exchange** | A service exchanges a token for one suited to another audience/actor per policy | Must control delegation, actor, audience, and chain of trust |
| **Implicit Grant** | Legacy flow returning access tokens via the front-channel | Should not be used for new applications; Authorization Code + PKCE is safer |
| **Resource Owner Password Credentials** | Client directly collects the user's username/password | Should not be used; incompatible with MFA/passkeys/federation and expands password exposure |

### 6.1. Client Credentials Grant

Used for machine-to-machine communication when a client accesses resources using its own identity and permissions:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: <client-authentication-method>

grant_type=client_credentials&scope=inventory.read
```

The AS authenticates the client and issues an access token according to configured permissions. There is no interactive resource owner in this flow. The token represents the client/workload; APIs must not assume an end user exists. If a request needs both client identity and user context, an appropriate delegation model must be used instead of stuffing an arbitrary `user_id` into the body.

### 6.2. Device Authorization Grant

An input-constrained device can request a device code and a user code. The user opens a verification URL on another device, enters the user code, signs in, and approves the permissions. The original device polls the token endpoint at the interval and limits specified by the AS.

Key controls:

- The user code must be sufficiently unpredictable and short-lived.
- Rate limit user code attempts and clearly display the requesting application/device.
- The device must only poll according to the interval; handle `slow_down`, expiration, and denial per protocol.
- Users must verify the exact client name/scope before approving.
- Do not allow attackers to use social engineering to trick users into entering a code for another device session.

### 6.3. Implicit Grant and Password Grant

Implicit Grant was previously used for browser apps, but returns access tokens directly via the front-channel, increasing token exposure risk through browser history, redirects, and client components. For new applications, use Authorization Code + PKCE.

Resource Owner Password Credentials Grant requires the client to collect the user's password. It weakens the boundary between the client and the authorization server, struggles to support MFA/passkeys/federation, and increases credential exposure risk. Do not design new systems based on this grant.

## 7. Access Token, Refresh Token, Scope, and Audience

### 7.1. Access Token

An access token is a credential presented by a client to a resource server to access resources. The token can be:

- **Opaque:** a string that does not self-describe claims; the resource server looks it up or introspects it with the AS.
- **JWT:** a token with structured claims and a signature/MAC; the resource server can verify it locally if the profile permits.

OAuth does not mandate that every access token be a JWT. Clients should treat access tokens as opaque strings: do not parse claims themselves to make authorization decisions or display information, unless explicitly specified by the protocol/profile.

### 7.2. Refresh Token

A refresh token is sent to the authorization server to obtain a new access token. It typically lives longer than an access token and is high-value because it can maintain access:

- Never send refresh tokens to a resource API.
- Store on the backend or in appropriate secure storage.
- Protect from logs, URLs, insecure browser storage, and insecure backups.
- Use refresh token rotation and reuse detection when supported by the AS.
- Revoke the token/family on logout, credential reset, risk detection, or user grant revocation.

A refresh token is not an "infinite login session." The AS must bound its lifetime, client, scope, and grant status.

### 7.3. Scope

Scope represents the permissions a client requests or is granted, for example:

```text
calendar.read
calendar.write
profile
files.read
```

Clients should only request needed scopes. The AS may grant fewer scopes than originally requested; clients must handle cases where a scope is not granted. The resource server enforces scope per endpoint and still must check permissions per resource/tenant.

### 7.4. Audience

Audience specifies which resource server a token is intended for. A token issued for `calendar-api` should not be accepted at `payments-api` merely because it was signed by the same issuer. Narrow audiences reduce token substitution and confused deputy risks.

OAuth 2.0 core does not mandate a single JWT claim structure for all access tokens. How audience, scope, subject, and token type are represented depends on the token profile/AS; the RS must follow the configured contract.

### 7.5. JWT Access Token Example

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-248",
  "aud": "calendar-api",
  "exp": 1900003600,
  "iat": 1900000000,
  "scope": "calendar.read",
  "jti": "at-4f7c"
}
```

This is an illustrative payload, not a usable token. Do not trust claims just because the JSON can be decoded. The resource server must verify signature/issuer/audience/expiry/profile and required state; then check permissions on the specific calendar.

## 8. OAuth Is Not Synonymous with OpenID Connect

OAuth answers the question: **which resources is the client allowed to access?** OIDC adds an authentication layer so the client knows who the authenticated user is and receives identity claims according to a standard protocol.

| Component | OAuth 2.0 | OpenID Connect |
| --- | --- | --- |
| Goal | Authorize resource access | Authenticate users built on OAuth 2.0 |
| Access token | Used to call resource servers | May be issued alongside OIDC; still used for APIs per audience |
| ID token | Not a core OAuth concept | JWT carrying the authentication result for the OIDC client |
| `openid` scope | Not a special OAuth core scope | Enables the OIDC request |
| Nonce | Not a core OAuth parameter | Binds the ID token to the authentication request |
| UserInfo endpoint | Not defined by OAuth core | Provides user claims using an access token |

### 8.1. Do Not Use an ID Token in Place of an Access Token

An ID token is issued to the OIDC client to prove the authentication result. An access token is issued for a resource server to access an API. An API must not accept an ID token merely because it has a valid signature and contains `sub`.

### 8.2. Role of Nonce

`nonce` is a value generated by the client in an OIDC authentication request and returned inside the ID token. The client checks the nonce to bind the ID token to the initiated transaction, helping prevent replay/token injection. Nonce does not replace state; each value must be randomly generated, bound to the exact transaction, and verified once.

### 8.3. When to Use OAuth and When to Use OIDC?

- Integration app needing to read a user's calendar: OAuth delegated authorization.
- App needing "Sign in with corporate account" and standardized identity: OIDC.
- Backend service calling an API with workload permissions: Client Credentials or suitable workload identity.
- App needing both sign-in and API calls: OIDC for authentication, and an access token with the appropriate audience/scope to call the resource server.

## 9. Consent, Scope, and Grant Governance

Consent is the decision to allow a client to access data/permissions according to policy. Some systems prompt users for consent every time or on first use; enterprise systems may pre-grant permissions via administrator consent or policy. Either way, the application must be transparent about:

- Which client is requesting permissions.
- What data or actions will be accessed.
- Whether permissions have a time limit or require a refresh token.
- How users/administrators can view and revoke the grant.

Do not describe a scope vaguely as "full access" if actual permissions include reading, modifying, deleting, or sharing data. Scopes should have clear semantics and be sufficiently narrow.

### Granted Permissions vs. Current Permissions

A token may reflect permissions at the time of issuance. If a user is removed from a group or tenant, the API needs a mechanism to reflect that change per revocation requirements. Do not assume old access tokens update automatically when group membership changes.

## 10. Securing Redirects, Callbacks, and Authorization Codes

The authorization endpoint and callback are sensitive boundaries. Essential controls include:

- Register exact redirect URIs and match according to AS requirements; no arbitrary domain/path wildcards.
- Do not create open redirects from user-controlled callback or `returnTo` parameters.
- Use HTTPS for production redirect URIs; loopback redirects for native apps only under appropriate rules.
- Use a random state with a TTL, bound to the session, and consumed once.
- Use PKCE `S256` to bind the authorization code to the initiating client instance.
- Keep authorization codes short-lived, single-use, and bound to the client and redirect URI.
- Verify the selected issuer/AS to prevent authorization server mix-up when supporting multiple IdPs.
- Never write codes, verifiers, tokens, or secrets into logs.
- Handle error callbacks, user denials, and concurrent tabs without relaxing verification.

### Why Must Redirect URIs Match Strictly?

If an AS allows a client to register an overly broad or wildcard redirect URI, an attacker can cause the authorization code to be sent to a domain/path they control. PKCE reduces the risk of a code interceptor exchanging the code for a token, but redirect URI validation remains a critical control and must not be skipped.

## 11. Protecting Tokens and Clients

### 11.1. Protecting Tokens on the Client

- Web backends/BFFs should keep access/refresh tokens server-side; the browser keeps a protected session cookie.
- An SPA is a public client; do not embed client secrets. If keeping tokens in the browser, consider an XSS threat model, short TTLs, limited persistence, and revocation mechanisms.
- Mobile/desktop apps use Authorization Code + PKCE, platform-appropriate redirect URIs, and secure storage for long-lived tokens if needed.
- Workloads use a secret manager/KMS or short-lived credentials; separate secrets by environment and permissions.

Do not store access/refresh tokens in URLs, logs, analytics, or crash reports. An `HttpOnly` cookie prevents JavaScript from reading the cookie directly, but cookies are sent automatically, so CSRF protection is still required.

### 11.2. Protecting the Token Endpoint and Client Authentication

Confidential clients must authenticate using their registered method; never send a client secret through the frontend. Prefer mechanisms suited to deployment capabilities, such as private-key JWT or mTLS for high-assurance environments when supported by the AS. Static secrets must be managed, rotated, and revoked.

Public clients cannot authenticate using embedded secrets. PKCE protects the authorization code; it does not turn a public client into a confidential client and does not by itself protect the access token after issuance.

### 11.3. Access Token TTL and Refresh Rotation

Access tokens need a TTL aligned with risk and refresh cost. Refresh token rotation can issue a new token on every refresh and invalidate the old token. If an old token is reused, the AS can detect signs of compromise and revoke the entire token family/grant per policy.

The design must handle concurrent refresh requests to avoid falsely blocking legitimate clients, without opening too wide a replay window. Logout must revoke refresh tokens; already-issued access tokens may remain valid until `exp` if the RS does not perform state checks.

## 12. OAuth Threats and Controls

| Threat | How It Arises | Control |
| --- | --- | --- |
| Authorization code interception | Code exposed via redirect, app link, or proxy | PKCE S256, exact redirect URI, short-lived/single-use code |
| Login CSRF / state injection | Callback not bound to the original browser transaction | Random state, session binding, TTL, and one-time use |
| Open redirect | Return URL or redirect URI allows external domains | Strict allowlist/registration, normalized internal return paths only |
| Authorization server mix-up | Multi-AS client accepts a response from a different issuer | Bind AS/issuer to the transaction; verify issuer per profile |
| Token leakage | Token exposed via URL, storage, logs, XSS, or malware | TLS, BFF, secure storage, log redaction, TTL, and revocation |
| Token substitution | Using an ID token or an access token from another API | Validate token type/profile, audience, issuer, and scope |
| Replay | Code, refresh token, or bearer token is reused | One-time code, PKCE, refresh rotation, sender constraint, replay detection |
| Scope escalation | Client requests or API interprets overly broad scopes | Scope allowlist, clear consent, server-side authorization |
| Confused deputy | API uses its own permissions for arbitrary client-requested resources | Narrow audience, principal mapping, and object/tenant authorization checks |
| Refresh token theft | Long-lived token stolen from browser/storage/device | Secure storage, rotation, reuse detection, and family revocation |
| Consent phishing | User tricked into granting broad permissions to a fake app | Clear client/permission display, app governance, admin consent policy |
| Public client secret extraction | Secret embedded in SPA/mobile package | Treat client as public; do not embed secrets, use PKCE |
| Weak device flow | User code guessed or user tricked into entering a code | Rate limits, code TTL, client/scope confirmation, polling interval |

OAuth does not by itself solve XSS, CSRF, broken authorization, malware, or session hijacking. Application, browser, device, and API defense layers still need dedicated design.

## 13. Modeling Trust Boundaries

```mermaid
flowchart TD
    U[Resource owner] --> B[Browser / User agent]
    B --> C[Client / RP]
    C -->|Authorization request: state + PKCE| AS[Authorization server]
    AS -->|Authenticate: password / passkey / MFA| U
    AS -->|Code via redirect URI| C
    C -->|Token request + verifier| AS
    AS -->|Access token| C
    C -->|Bearer token over TLS| RS[Resource server]
    RS -->|Validate token + authorization| D[(Protected data)]
    C -. token may leak .-> X[Attacker]
    X -. attempts token replay .-> RS
```

When threat modeling, mark:

1. **Client boundary:** where code runs, whether secrets can be extracted, and where tokens are stored.
2. **Browser/device boundary:** redirects, deep links, cookies, extensions, XSS, and malware.
3. **Authorization server boundary:** where credentials are verified, consent, code/token issuance, refresh, and revocation.
4. **Callback boundary:** redirect URI, state, PKCE, nonce (for OIDC), issuer, and code.
5. **Resource server boundary:** token validation, audience, scope, tenant, and object-level authorization.
6. **Federation boundary:** which IdPs/issuers are trusted, which subject mappings are allowed, and how deprovisioning works.

Each boundary needs an accountable owner, data crossing it, verification controls, and failure behavior. Never let the client self-assert `user_id`, `role`, `tenant_id`, or "MFA completed" and have the server trust it directly.

## 14. Pseudocode: Authorization Code + PKCE on the Backend

The following example describes a backend/BFF. Functions are conceptual; real implementations should use a maintained OAuth/OIDC library configured per provider.

```ts
async function startOAuth(req) {
  const provider = trustedProviderFor(req.tenant);
  const transaction = {
    state: secureRandomValue(),
    codeVerifier: securePkceVerifier(),
    nonce: secureRandomValue(), // when using OIDC
    providerId: provider.id,
    expectedIssuer: provider.issuer,
    redirectUri: provider.registeredRedirectUri,
    returnPath: validateLocalPath(req.query.returnTo) ?? "/"
  };

  await pendingOAuthStore.saveBoundToBrowser(
    req.session.binding,
    transaction,
    shortTTL()
  );

  return redirect(provider.authorizationEndpoint, {
    response_type: "code",
    client_id: provider.clientId,
    redirect_uri: transaction.redirectUri,
    scope: "openid profile calendar.read",
    state: transaction.state,
    nonce: transaction.nonce,
    code_challenge: pkceS256(transaction.codeVerifier),
    code_challenge_method: "S256"
  });
}

async function completeOAuth(req) {
  const tx = await pendingOAuthStore.consumeOnce(req.query.state);
  if (!tx || !matchesBrowserBinding(req, tx)) return rejectCallback();

  const provider = trustedProviderById(tx.providerId);
  if (provider.issuer !== tx.expectedIssuer) return rejectCallback();

  const tokens = await oauthClient.exchangeCode({
    provider,
    code: req.query.code,
    redirectUri: tx.redirectUri,
    codeVerifier: tx.codeVerifier
  });

  // For OIDC: verify ID token against issuer, audience, signature,
  // expiry, and nonce before using identity claims.
  const identity = provider.oidc
    ? await verifyOidcIdentity(tokens.idToken, tx)
    : null;

  const accessGrant = await validateExpectedGrant(tokens, provider);
  await establishApplicationSession(identity, accessGrant);
  return redirect(tx.returnPath);
}
```

This simplified example omits many details: callback error handling, client authentication, token validation, multiple tabs, refresh rotation, logout, consent, and principal mapping. With pure OAuth without OIDC, never assume an ID token or user identity exists; the client needs a separate contract if the business logic requires user identity.

## 15. Practical Scenario: Calendar Management Application

A calendar app wants to read a user's schedule from an external calendar service. The app does not need the service's password, only calendar read permission.

### Design

1. The client registers with the AS with a fixed redirect URI and scope `calendar.read`.
2. When the user chooses to connect, the client generates state and a PKCE verifier/challenge.
3. The AS authenticates the user via a provider-supported method (such as passkey or MFA), then displays the requested permissions.
4. The AS redirects the authorization code to the registered URI along with state.
5. The client verifies state, exchanges the code with the verifier, and authenticates as a client if it is a confidential client.
6. The client stores access/refresh tokens in a location appropriate to the architecture.
7. The client calls the Calendar API using the access token; the API validates issuer, audience, expiry, scope, and calendar access permissions.
8. The user can revoke the grant; the AS invalidates the refresh token and the RS stops accepting the access token per the revocation/TTL mechanism.

### Mistakes to Avoid

- The app asks for and stores the calendar service password.
- A wildcard redirect URI allows codes to be sent to a spoofed domain.
- The client skips state or PKCE.
- The client uses an ID token to call the Calendar API.
- Tokens are stored in URLs or logs.
- Scope `calendar.write` is requested when only read access is needed.
- The API trusts the scope without checking which user/tenant owns the calendar.
- Logout only deletes tokens in the browser while the refresh token remains valid.

## 16. Acceptance and Testing Criteria

| Scenario | Expected Result |
| --- | --- |
| Valid Authorization Code Flow with PKCE S256 | Code exchanges for tokens for the correct client/redirect |
| Intercepted code without verifier | Token endpoint rejects |
| Missing, wrong, expired, or already-used state | Client rejects callback, does not create session |
| Redirect URI does not match registration | AS rejects authorization/token request per policy |
| Callback to a domain outside the allowlist | No redirect; no code/token leakage |
| Token with an untrusted issuer | RS/client rejects according to respective role |
| Access token has another API's audience | Resource server rejects |
| ID token sent to an API | API rejects due to wrong token type |
| Scope not granted | Client handles properly; API does not execute ungranted permissions |
| Rotated/revoked refresh token reused | AS rejects and handles reuse per policy |
| Public client contains client secret in bundle | Test fails; secret must be removed/rotated |
| Client Credentials token used as user identity | API does not infer user identity; applies workload policy |
| Device code brute-forced or polled too fast | Rate limit/interval/expiry enforced |
| User revokes consent/grant | Refresh rejected; access token blocked per SLA |
| User disabled at IdP | Local session/token revoked per policy and committed timeframe |
| API receives valid token for another tenant's resource | API rejects per object/tenant authorization |

### Operational Metrics

Track authorization success/failure rates, callback errors by cause, PKCE code exchange failures, token refreshes/reuse, revoked grants, granted scopes vs. requested scopes, rejected redirects, and time from deprovisioning to API access block. Never log authorization codes, verifiers, client secrets, or raw tokens.

## 17. Self-Check Exercise

A company builds a task management application. The application has an SPA for employees, a backend calling internal APIs, and a scheduled sync job. Users need to sign in via SSO; the SPA needs to read task lists; the sync job needs read permission for assigned workspaces.

Tasks:

1. Select the OAuth role for each component and determine which clients are public/confidential.
2. Design flows for the SPA and sync job; explain why password grant is not used.
3. List required parameters in Authorization Code + PKCE and how callbacks are validated.
4. Choose audience/scope for the API and describe workspace-level permission checks.
5. State how access/refresh tokens are stored, logged out, and revoked when an employee leaves.
6. Distinguish information needed from an OIDC ID token vs. an access token used to call APIs.
7. Write test cases for code interception, state mismatch, redirect abuse, token substitution, and scope escalation.

**Evaluation hint:** A good answer must distinguish authentication from authorization, choose flows based on client type, describe state/PKCE/redirect URI, separate ID tokens and access tokens, and check authorization at the resource server. Do not treat an OAuth token as default proof of every identity or permission.

---

**Key Takeaway:** OAuth 2.0 is an **authorization** framework: the client receives a scoped token to access a resource server according to granted permissions. Authorization Code + PKCE is the primary flow for interactive apps; Client Credentials is for workloads; tokens must be protected and validated for exact issuer, audience, scope, and state. When standardized user identity authentication is needed, use **OpenID Connect** and validate ID tokens in their proper role. Security depends on redirect URIs, state, PKCE, token management, revocation, and API authorization.
