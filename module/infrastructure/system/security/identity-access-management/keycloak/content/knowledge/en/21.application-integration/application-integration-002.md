# Server-Side Web Applications and Internal Sessions

## 1. Two Distinct Sessions in a Single Login

A server-side web application typically renders HTML or provides a same-origin backend for the browser. When integrating with Keycloak via OpenID Connect, the application can let the server perform the token exchange and use a separate session cookie for requests coming from the browser.

In this model, two independent sessions exist:

| Session | Managed By | Purpose |
| --- | --- | --- |
| SSO session at Keycloak | Keycloak | Allows users to log in centrally and reuse SSO state when switching applications |
| Internal application session | Application backend and session store | Identifies the user across requests to the application, maintains state, and enforces its own expiration |

The continued existence of an SSO session does not mean the application session must stay alive indefinitely. Conversely, deleting the session at Keycloak does not automatically cause every application cookie and session record to vanish immediately without an appropriate synchronization mechanism.

Running example:

```text
Keycloak: https://sso.example.com/realms/company
Application: https://portal.example.com
Callback: https://portal.example.com/oidc/callback
```

This lesson uses the OIDC Authorization Code flow for an application with a trusted backend. Principles regarding cookies, session stores, and lifetimes are also important in other integration models, though each protocol has its own requirements.

## 2. Architecture: Browser Holds Cookie, Server Holds Tokens

```mermaid
flowchart LR
    B[Browser] -->|Opaque session cookie| WEB[Web backend]
    WEB --> S[Shared session store]
    B <-->|Login redirects| KC[Keycloak]
    WEB <-->|Code exchange and token refresh over HTTPS| KC
    WEB -->|Target-scoped access token| API[Downstream API]
```

The session cookie contains a random identifier; it does not need to contain access tokens, refresh tokens, or the full user profile. The backend uses that identifier to look up the session in the store.

Components to keep clearly separated:

- **Browser:** performs navigation and sends the session cookie to the application.
- **Web backend:** an OIDC client capable of safeguarding credentials; verifies login results and manages application sessions.
- **Keycloak:** authenticates users, manages SSO, and issues tokens per configuration.
- **Downstream API:** receives an appropriate access token and independently checks permissions for its data.

Do not place client secrets in HTML, JavaScript, or configurations downloaded to the browser. An internal session also does not automatically become a token that can be sent to every API. The portal's session cookie is meaningful only to the component managing that session.

## 3. Client Configuration for the Backend

In the appropriate realm, create an OIDC client representing the web application. Options to check include:

| Item | Guidance |
| --- | --- |
| Client authentication | Enable so the backend authenticates using the chosen method |
| Authorization Code flow | Enable the standard flow used for login |
| PKCE | Use `S256` and configure corresponding enforcement |
| Redirect URI | Register the exact trusted callback |
| Post logout redirect URI | Register the post-logout return destination if used |
| Unused grants | Disable when not serving an actual need |
| Client scopes and mappers | Include only necessary information and roles in tokens |

UI field names may vary across versions. The core principle is that the backend application can authenticate as a client, accepts only valid callbacks, and does not expose extra authentication flows outside the design.

A confidential client should still use PKCE. Client authentication proves the backend's identity at the token endpoint; PKCE binds the code exchange to the initiated login request. The two mechanisms serve distinct purposes.

Avoid overly broad redirect URIs if unnecessary. A poorly controlled callback can allow login results to be redirected to unintended destinations.

Web Origins relate to CORS and do not replace Valid Redirect URIs. If the browser does not directly call endpoints requiring CORS at Keycloak, do not open a wildcard merely to "avoid errors."

## 4. Endpoint Discovery from a Trusted Issuer

The backend should be configured with a trusted issuer, for example:

```text
https://sso.example.com/realms/company
```

The realm's OIDC discovery document has the form:

```http
GET /realms/company/.well-known/openid-configuration HTTP/1.1
Host: sso.example.com
```

From the metadata, the OIDC library can obtain the authorization endpoint, token endpoint, JWKS URI, and other supported endpoints.

Do not choose an issuer or key URL from an arbitrary user-supplied parameter. If supporting multiple realms or tenants, the backend must have a mechanism to map to a set of accepted issuers while keeping each login transaction's context isolated.

Use an OIDC library appropriate for your platform to handle the protocol. Do not hand-roll token checks merely by decoding a JWT and reading `sub` or `email`.

## 5. End-to-End Login Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web backend
    participant K as Keycloak
    participant S as Session store

    B->>W: Open page requiring login
    W->>S: Store temporary transaction: state, nonce, PKCE, return target
    W-->>B: Redirect to authorization endpoint
    B->>K: Authorization Code + PKCE request
    K->>K: Authenticate or reuse SSO
    K-->>B: Redirect callback with code and state
    B->>W: Call callback
    W->>S: Match and consume temporary transaction
    W->>K: Exchange code with client auth and code_verifier
    K-->>W: Token response
    W->>W: Verify OIDC result
    W->>S: Create new internal session
    W-->>B: Set-Cookie and redirect to valid page
```

### Initiating the Transaction

The backend generates `state`, `nonce`, and a PKCE verifier using an appropriate cryptographic random source. `code_challenge` is computed from the verifier using `S256`.

The temporary transaction is short-lived and bound to the exact browser or initial session-binding mechanism. It also stores the validated return destination.

- `state` correlates the callback with the initiated request and protects the redirect flow per the library's design.
- `nonce` binds the ID token to the login transaction.
- PKCE binds authorization code exchange to the transaction's verifier.

Do not use a static value for all users. Do not reuse the same `state` indefinitely.

### Receiving the Callback

The backend verifies that the callback belongs to a still-valid transaction, matches the expected issuer, and has not already been processed per the library's mechanism. Both success callbacks and error callbacks must be handled; an error parameter is not a reason to skip transaction correlation checks.

Next, the backend exchanges the code directly with Keycloak over HTTPS. The client secret or authentication key is used strictly on the server side. The callback URL must be consistent with the initial request and registered configuration.

An authorization code is not an application session. Do not use the code as a login cookie or store it for long-term reuse.

### Verifying Tokens and Creating the Session

The library verifies the ID token per OIDC requirements, including signature, issuer, audience, timestamps, and nonce, along with any additional rules applicable to the flow in use.

Only after verification succeeds does the backend construct the principal and internal login session. If calling UserInfo is needed, subject consistency with the OIDC result must be verified per the protocol.

If the code exchange fails or the result cannot be verified, do not create a login session. Network errors leaving the outcome ambiguous must be handled in a controlled manner; do not endlessly retry a code that may already have been consumed.

## 6. Identity Mapping and Preventing Session Fixation

Application user identification should rely on the verified issuer and subject pair:

```text
external_identity = (iss, sub)
```

Email and username can change, are not always unique across realms, and should not automatically serve as a trusted account-linking key.

If the application already has internal accounts, linking requires an explicit policy. Do not automatically merge two accounts just because tokens return the same email without an appropriate verification process.

After successful login, create or rotate the internal session identifier using the framework's secure mechanism. Do not keep reusing a pre-login session ID unchanged, as pre-authentication state may have been known or fixed beforehand.

This principle is also critical when switching accounts or stepping up authentication. Avoid accidentally carrying sensitive data from a previous user into a new user's session.

If multiple concurrent login tabs are allowed, design the temporary transaction store so one tab does not overwrite another tab's `state`, `nonce`, or PKCE verifier. Each transaction needs its own identifier, expiration, and consumption state according to the library's capabilities.

## 7. Session Cookies and Server-Side Stored Data

Cookie example:

```http
Set-Cookie: __Host-portal_session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Meaning:

| Attribute | Purpose |
| --- | --- |
| Opaque random value | Avoids placing user data or tokens in the session cookie |
| `Secure` | Sent only over HTTPS connections per browser rules |
| `HttpOnly` | Restricts JavaScript from directly reading the cookie |
| `SameSite` | Reduces certain cross-site cookie transmissions per the selected mode |
| `Path=/` | Path scope of the cookie |
| `__Host-` prefix | Enforces host-only cookie constraints when supported by the browser; omits `Domain` and requires matching attributes |

`SameSite=Lax` is an example suitable for many GET navigation callbacks, not the right choice for every flow. If using a response mode or architecture involving cross-site POSTs, check how the transaction cookie is sent. Do not fix issues by arbitrarily loosening cookie attributes while losing callback binding.

`HttpOnly` does not prevent all harm from XSS: malicious code running in the same origin can still send requests within the user's session. Output encoding, content security controls, and application hardening remain necessary.

A server-side session record may include:

```text
Session lookup identifier
Internal principal
Verified issuer and subject
OIDC session sid if provided and used
Creation time, last activity, absolute expiration
Revocation status or session version
Anti-CSRF data
Required server-protected tokens
```

Keep only truly necessary tokens. For instance, if there is no need to call downstream APIs after login, the application does not necessarily need to store access tokens beyond the flow's immediate need.

If storing refresh tokens, protect the storage and limit which components can read them. Encrypting stored data helps against certain threats like leaked backups, but does not replace protecting processes that have decryption capability.

Do not log tokens, session IDs, client secrets, or codes. A leaked session cookie can enable session hijacking even if the attacker lacks the Keycloak password.

## 8. Internal Sessions Have Independent Lifecycles

The application should define at least:

- **Idle timeout:** maximum period of inactivity.
- **Absolute timeout:** maximum duration since session creation, even if still active.
- **Re-authentication conditions:** which operations or risk levels require fresh login or step-up authentication.
- **Revocation conditions:** which logouts, suspected hijacking events, or security changes invalidate the session.

These lifetimes differ from the access token lifespan and SSO session limits at Keycloak. Design them together to avoid mismatched expectations.

For example:

```text
Access token: short-lived for calling APIs
Portal session: separate idle and absolute timeouts
SSO session: managed by Keycloak per realm policy
```

Do not let every token refresh automatically reset all absolute limits on the application session. Otherwise, a session could be extended beyond the duration intended by internal policy.

Remember Me in Keycloak does not automatically determine the portal cookie's lifetime. Nor is an offline token by itself a reason to keep an interactive user session alive indefinitely; request those capabilities only when required and design their lifecycles accordingly.

When the portal session expires while SSO remains valid, a redirect through Keycloak may log the user back in without prompting for a password. If an operation requires proof of fresh authentication or a higher authentication level, appropriate protocol mechanisms and configurations must be used, and the actual result verified.

## 9. Calling APIs and Refreshing Tokens Server-Side

When the backend needs to call a downstream API, it uses an access token intended for that API matching the agreed audience and scopes. Do not use an ID token or the portal session cookie in place of an access token.

The browser continues calling the portal using the internal cookie. The backend decides which calls are permitted and must not become an arbitrary proxy allowing the caller to pick a URL and automatically attach tokens.

An outline of the refresh workflow:

```text
If current token is still usable:
    use it per the API contract
If a new token is needed:
    coordinate a single refresh for the session
    call the token endpoint with the current refresh token and client authentication
    verify and atomically store the required result
If refresh is rejected:
    mark the session as no longer able to continue
    require re-login per policy
```

When refresh token rotation or reuse limits are enforced, multiple concurrent requests refreshing the same token can cause errors. Appropriate session-level locking or coordination is needed, especially in multi-node deployments.

If the response includes a new refresh token, update it along with related state consistently. Do not allow one request to overwrite a newer token with an older one read earlier.

Retry only per policy appropriate to the error type. A refresh rejected for authentication failure should not trigger a continuous loop of token endpoint calls. The UI should recognize when the session genuinely requires logging in again.

## 10. CSRF Protection and Redirect Controls

With session cookies, the browser automatically sends cookies according to applicable rules. Consequently, state-changing requests require appropriate CSRF protection, such as token mechanisms and origin checks supported by the framework.

OIDC `state` protects the login transaction per the protocol design; it does not automatically become a CSRF token for every form in the application.

Principles to maintain:

- Do not use GET for data-modifying operations or side-effecting logouts if the contract requires the action to be protected.
- Do not treat `SameSite` as the sole defense for all CSRF cases.
- Enforce authorization and business-state checks on requests even when the CSRF token is valid.
- Apply controls to both HTML forms and background requests using cookies.

The post-login return target must be validated. A parameter like `returnTo=https://attacker.example/` must never automatically become the redirect destination simply because it was sent with the login request.

An approved internal path can be stored in the temporary transaction. Do not rely on "starts with a certain string" to validate hostnames; use proper URL parsing and an allowlist.

When running behind a reverse proxy, configure external hostname and scheme consistently. Trust forwarding headers only from authorized proxies; caller-supplied `Host` or `Forwarded` data must never cause the application to construct callbacks or redirects to arbitrary destinations.

## 11. Running Multiple Nodes: Session Store and Coordination

When an application has multiple instances, callback requests, page requests, and refresh requests may arrive at different nodes.

| Data | What Must Be Guaranteed |
| --- | --- |
| Temporary login transaction | The node handling the callback can find the exact state, nonce, and verifier |
| Internal session | Any node receiving a request can look up a valid session |
| Server-side tokens | Nodes do not use stale state or overwrite new tokens |
| Revocation data | Logout or session locking takes effect across all nodes |
| Data protection keys | Distributed and rotated in alignment with the design |

Sticky sessions can assist routing but do not solve data loss if a node dies. The session store must meet requirements for availability, expiration, consistency, and data protection.

Do not rely solely on single-process in-memory locks to prevent concurrent refreshes if the same session can be handled across multiple nodes. Choose coordination or conditional update mechanisms appropriate to the store in use.

If the session store is unavailable, the backend must not infer that a user is logged in from an unverified cookie. Return an error or transition to an explicitly designed behavior that preserves authentication and authorization boundaries.

## 12. Local Logout and SSO Logout

### Application Session Logout

When a user logs out of the portal, the backend must revoke or delete the corresponding session record and clear the cookie with the exact scope used when creating it.

Do not merely clear the cookie in the browser while a leaked session ID can still access an active session record.

A connection error to Keycloak must not leave the portal keeping the internal session active when the user requested logout. Local termination must be handled explicitly and safely.

### Logout at Keycloak

If ending SSO is desired, the application uses the OIDC logout mechanism supported by Keycloak, typically via the discovered and properly configured end session endpoint. Parameters such as `id_token_hint`, return destination, and logout `state` must adhere to the protocol contract.

Register and validate post-logout redirect URIs. Do not redirect users to an arbitrary URL received from a request.

Logout protocol parameters may contain sensitive data; configure logs and telemetry to avoid leaking them. Access tokens and refresh tokens should not be arbitrarily placed in navigation URLs.

Local logout and SSO logout are distinct behaviors and must be accurately reflected in product design. Ending the SSO session also does not automatically prove that every internal session across all applications has been revoked.

## 13. Receiving Logout Notifications from Keycloak

If Keycloak needs to proactively notify the portal to terminate sessions, back-channel logout can be integrated according to version and library capabilities.

The backend receives a logout token at a configured endpoint. This is a dedicated protocol message; do not treat any arbitrary POST request or access token as a valid logout request.

Processing must validate per the specification and configuration, including issuer, audience, signature, timestamps, event type, session or subject information, and appropriate replay protection.

The application needs a mapping to locate internal sessions from the issuer and OIDC session identifiers like `sid` when used, or subject per flow rules. If a user has multiple sessions, understand whether the notification requests ending a specific session or a set of sessions.

After revocation in the shared store, all nodes must stop accepting the corresponding session. A logout endpoint that accepts requests without updating the session store has not completed ending the application session.

Test cases where notifications are delayed, duplicated, or never arrive. Session timeouts and supplementary checks must still be designed, without relying absolutely on a notification always arriving on time.

## 14. Permission Changes While a Session Still Exists

Principals or roles cached in a session can become stale after an administrator modifies permissions. Issued tokens may also carry claims as of issuance time.

Determine:

- Are permissions read from the current token, a cache, or fresh authorization data?
- When roles change, how long does it take for the portal and APIs to reflect the update?
- When an account is disabled or session hijacking is suspected, how is the application session revoked?
- Do sensitive operations require re-evaluation or fresh authentication?

Do not assume disabling an account or performing SSO logout immediately causes every request carrying locally verified tokens to be rejected. Actual enforcement behavior must be tested.

The portal may use roles to render UI elements, but the API owning the data must still enforce permissions at its boundary. Do not send all sensitive data down to the browser and merely hide it in the UI based on session roles.

## 15. Integration and Session Testing Matrix

| Test Case | Expected Result |
| --- | --- |
| Successful fresh login | Correct principal and new internal session ID created |
| Callback with wrong or missing state per contract | No session created |
| Nonce or ID token verification fails | No session created |
| Replayed callback | Does not create extra sessions or hijack a session |
| Opening two login tabs | Transactions handled independently without mixing verifiers or identities |
| ID token from another issuer | Rejected if outside trusted configuration |
| `returnTo` outside allowlist | Does not redirect to that target |
| Concurrent requests needing refresh | Does not lose or overwrite the new refresh token |
| One node dies mid-login | Behavior matches transaction and session store design |
| Portal session idle or absolute timeout | Cannot continue using session past the limit |
| Portal logout | Cookie and session record processed; old ID no longer usable |
| Keycloak logout or back-channel logout | Relevant internal sessions terminated per verified configuration |
| Permissions or account status change | Observed effect matches documented timing policy |
| State-changing form missing valid CSRF | Rejected by protection mechanism |
| Session store or Keycloak fails | Does not auto-confirm login or grant access to bypass the error |

Beyond functional outcomes, inspect actual cookies in responses, cookie transmission scope, whether logs contain credentials, and multi-node behavior.

A sound session model preserves three clear boundaries: Keycloak manages identity and SSO; the backend manages application sessions and server-side tokens; APIs check permissions for the data they own. Integration is complete when login, refresh, timeout, and logout all uphold those boundaries.