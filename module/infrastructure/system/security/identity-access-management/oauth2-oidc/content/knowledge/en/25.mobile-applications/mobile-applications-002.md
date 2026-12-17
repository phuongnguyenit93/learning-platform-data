# System Browser Instead of Embedded WebView

Mobile applications often need to direct users to an Identity Provider (IdP) to sign in via OAuth 2.0 or OpenID Connect (OIDC). The secure implementation approach is to open the **system browser or an external user-agent controlled by the operating system**, rather than embedding the login page inside an app-managed `WebView`. An external browser establishes a clearer security boundary between the application and the authentication page, allowing users to verify the login domain, leverage browser SSO sessions, and limiting the app's ability to read or tamper with credentials.

A native application is a **public client**: binaries installed on user devices cannot hold long-lived client secrets. The appropriate sign-in flow is the Authorization Code Flow with PKCE, using an external user-agent, a registered redirect URI, and full callback validation. PKCE protects the authorization code against interception; `state` binds the callback to the transaction initiated by the app; `nonce` binds the ID token to the OIDC request. These controls complement one another and do not replace each other.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson explains choosing the system browser for mobile applications, transitioning from app to browser and back, and the risks of using an embedded WebView. The content applies generally to mobile apps and is independent of Java, Spring, or Spring Security.

## 1. External User-Agent vs. Embedded WebView

An **external user-agent** is a browser or authentication session provided by the operating system or a standalone browser application. The mobile app hands the user off to it for sign-in and receives the result via a registered redirect URI. Implementation forms include launching the default browser, a browser-provided custom tab, or a dedicated system authentication session.

An **embedded WebView** is a web rendering component embedded inside the application's UI. The application typically controls the WebView's lifecycle, configuration, content, and interaction capabilities. That level of control makes a WebView unsuitable for collecting user credentials at the authorization endpoint.

| Criterion | System browser / external user-agent | Embedded WebView |
|---|---|---|
| Security boundary | Managed by the browser/OS, isolated from the calling app | Runs inside the app's process or control domain |
| User credentials | User enters credentials at the IdP domain in the browser | App can potentially control or observe the input page |
| Cookies and SSO | Can reuse existing browser sessions per browser policy | Usually has an isolated cookie store; does not share SSO with the default browser |
| Domain visibility | Browser displays the domain and familiar security indicators | App can spoof the address bar or hide the domain |
| Content tampering | Calling app cannot arbitrarily read or inject scripts into the auth page | App typically has capabilities to inject JavaScript, inspect URLs, or observe content |
| IdP compatibility | Aligns with sign-in flows designed for browsers | Many IdPs block embedded user-agents due to security risks |
| User experience | Involves context switching between app and browser, but supports SSO better | Appears seamless in-app but weakens the trust boundary |

RFC 8252 recommends that native applications use an external user-agent for authorization requests. Apps must not build a custom IdP-like login screen or ask users to enter IdP passwords into an app-controlled interface.

## 2. Why Not Use an Embedded WebView for Sign-In?

An application embedding a WebView can exercise more control than the user realizes. If the user enters a password, passkey fallback, or MFA code inside a WebView, the app may be able to read form inputs, monitor URLs, capture screen content, or inject scripts depending on configuration and platform. Even when the app developer has no malicious intent, compromised third-party libraries, plugins, or components can leak credentials.

Key risks:

- **Credential interception:** the app or code inside the WebView observes data entered by the user.
- **UI spoofing:** the app can render a browser-like UI while hiding the real domain, making fake pages hard for users to spot.
- **JavaScript injection:** bridges between native code and web content can create unintended data access paths.
- **Cookie isolation:** separate cookie stores prevent SSO from working as users expect and push developers toward handling credentials themselves.
- **Harder-to-detect phishing:** users lack the familiar domain and certificate indicators of an independent browser.
- **IdP policy blocks:** some providers block embedded user-agents to prevent apps from observing credentials.
- **Security update lag:** WebViews, bridges, and browser engines may follow different update lifecycles.

Disabling a JavaScript bridge or hiding certain APIs should not be treated as sufficient to turn an embedded WebView into an external user-agent. The trust model remains different: the application controls the container rendering the login page.

## 3. Types of External User-Agents on Mobile

Depending on the operating system, an application may use one of the following forms:

- **System browser:** opens the default browser application via OS navigation mechanisms.
- **Browser-provided custom tab/session:** opens a tab or session provided by the browser while retaining browser UI and protections.
- **System authentication session:** an OS authentication API that presents web content in a dedicated managed session with platform-defined cookie and callback rules.

Specific implementations may vary in name and behavior across OSes, versions, and browsers. The essential point is that the authentication page renders inside an external user-agent where the app does not have arbitrary permission to read credentials or control page content.

### Choosing an Appropriate Browser/Session

The application should evaluate:

- Is the user-agent recognized by the platform as an external user-agent for native authorization?
- Does it clearly display the IdP's domain and HTTPS/certificate indicators?
- Does it support redirecting back to the app via a secure mechanism?
- Is the browser session shared with other apps in accordance with policy and SSO expectations?
- Can the user clearly cancel or return to the application?
- Does the mechanism receive security updates alongside the OS/browser?

Do not build a custom browser container and label it a system browser. If an authentication SDK provides a system API, verify that the SDK actually uses an external user-agent per platform guidance and RFC 8252.

## 4. Native Apps Are Public Clients

Mobile applications are distributed to user devices. Users can unpack packages, analyze binaries, inspect network traffic, run rooted/jailbroken devices, or extract configuration. Consequently, any `client_secret` embedded in the application can be extracted.

Principles:

- Register the mobile app as a public client.
- Do not embed a client secret or shared private key in the binary.
- Use the Authorization Code Flow with PKCE `S256`.
- The AS must support and enforce PKCE; do not rely solely on client self-declaration.
- Use a redirect URI appropriate for native apps and register it precisely.
- Do not use the Implicit Flow for new applications.
- Do not use the Resource Owner Password Credentials Grant for the app to collect IdP passwords.
- Use access tokens only for APIs with matching audiences; use ID tokens only to verify OIDC login.

`client_id` is a public identifier, not a secret. Protect client registration by restricting redirect URIs, grant types, scopes, resources, and token policies.

## 5. Authorization Code Flow with PKCE on Mobile

A typical login transaction:

1. The app generates a random `state` to bind the callback to the request.
2. If using OIDC, the app generates a random `nonce`.
3. The app generates a high-entropy random `code_verifier`.
4. Computes `code_challenge = BASE64URL(SHA256(code_verifier))` and sets `code_challenge_method=S256`.
5. Stores `state`, `nonce`, and `code_verifier` with a transaction ID in memory or appropriate short-lived temporary storage.
6. Opens the authorization request in the external user-agent.
7. The user authenticates and grants consent directly at the IdP.
8. The IdP redirects to the registered URI with an authorization code and `state`, or returns an error.
9. The app receives the callback, validates `state`, and confirms the transaction is still valid and unused.
10. The app sends the authorization code along with `code_verifier` to the token endpoint.
11. The app verifies the ID token if OIDC is used, then stores tokens according to the platform's security policy.

```mermaid
sequenceDiagram
    participant App as Mobile App
    participant Browser as System Browser
    participant OP as Authorization Server / OP
    participant API as Resource Server
    App->>App: Generate state, nonce, code_verifier
    App->>App: Compute S256 code_challenge
    App->>Browser: Open authorization request
    Browser->>OP: /authorize + PKCE + state + nonce
    OP->>Browser: Login and consent
    OP-->>Browser: Redirect URI with code + state
    Browser-->>App: Deep link / app link callback
    App->>App: Verify state and transaction
    App->>OP: /token with code + code_verifier
    OP-->>App: ID token + access token
    App->>App: Verify ID token and store tokens securely
    App->>API: API request with access token
    API-->>App: Response per granted permissions
```

Abbreviated example authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=com.example.app%3A%2F%2Foauth2redirect&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

This is an illustrative example. Actual redirect URIs must follow the client registration and selected callback mechanism. Do not send a client secret in token requests from a public native client.

## 6. PKCE, `state`, and `nonce` Protect Against Different Risks

These three values are typically used together, each serving a distinct purpose:

| Value | Purpose | Where is it checked? |
|---|---|---|
| `code_verifier` / `code_challenge` | Binds the authorization code to the client that initiated the transaction, mitigating code interception | The AS verifies the verifier when exchanging the code |
| `state` | Binds the callback to the app-initiated authorization request, preventing CSRF/login CSRF and transaction mismatch | The app verifies the callback matches the transaction |
| `nonce` | Binds the ID token to the OIDC authentication request, preventing replay or misbinding of ID tokens | The app checks the `nonce` claim in the ID token |

PKCE does not replace `state`; `state` does not replace `nonce`; `nonce` does not prove that the authorization code belongs to the client. Applications must implement all controls appropriate for the flow.

Each login attempt must have a fresh `state`, `nonce`, and verifier. Do not reuse a verifier or nonce across transactions, even when the user taps "Retry." The AS should require `S256`; do not downgrade to `plain` merely for compatibility without an evaluated rationale and policy.

## 7. Redirect URIs and Callbacks Back to the App

After the user authenticates in the browser, the authorization server must pass the result back to the native app. The redirect mechanism directly affects which application receives the authorization code.

Common URI types:

- **Claimed HTTPS URI:** an HTTPS domain verified and associated with the app, such as Android App Links or Apple Universal Links. This is generally the best option because the OS can identify the app owning the domain.
- **Private-use URI scheme:** a custom scheme for the app, usually reverse-domain style, e.g., `com.example.app:/oauth2redirect`. Must be registered exactly and paired with PKCE to mitigate interception by another app.
- **Loopback redirect:** typically suited for desktop native apps rather than the default choice for mobile. The app listens on a loopback interface with an appropriately allocated port.

Do not use broad wildcard redirect URIs. The AS must match the redirect URI according to client registration rules. The app must not accept callbacks from arbitrary hosts or paths simply because the query contains `code`.

### Claimed HTTPS Links

Claimed HTTPS links associate a domain with an app via a platform verification mechanism. When the browser redirects to a URL on that domain, the OS can launch the verified app rather than allowing an arbitrary app to claim a scheme.

Advantages:

- Harder for another app to hijack callbacks compared to unprotected custom schemes.
- Users can fall back to opening the URL in the browser if the app is not installed.
- Domain ownership can be verified via OS app-domain association mechanisms.

`state`, transaction checks, and PKCE are still required. Claimed HTTPS links do not replace protocol checks; misconfigured or compromised association files/domains also introduce risk.

### Private-Use URI Schemes

A custom scheme may be registered by another app on the device depending on the OS and handling behavior. If two apps declare the same scheme, the callback may be routed to an unintended app or present an ambiguous app chooser to the user.

PKCE prevents an intercepting app from exchanging the authorization code if it lacks the verifier. However, a malicious app can still cause denial of service, inspect partial callback details, or deceive users. Therefore, use a unique convention-based scheme, an exact redirect URI, and prefer claimed HTTPS links when supported by the platform.

## 8. Secure Callback Verification

When the application receives a deep link or app link, do not immediately trust `code` or create a session. Procedure:

1. Verify the callback matches the registered scheme/host/path.
2. Look up the pending transaction corresponding to `state`.
3. Compare `state` exactly and ensure the transaction has not expired or already been used.
4. If the callback contains `error`, handle the error per protocol; do not call the token endpoint.
5. If `code` is present, exchange it using only the `code_verifier` belonging to that transaction.
6. Delete the transaction after processing, even on error, so replayed callbacks fail.
7. Verify the ID token: signature, issuer, audience, expiration, `nonce`, and OIDC claims.
8. Create or update the user session only after all checks pass.

Never read `code_verifier` from the callback URL. The verifier must come from the transaction initiated and stored by the app before opening the browser. Do not use `state` as a carrier for arbitrary unprotected data.

## 9. SSO Experience and Browser Cookies

One advantage of an external user-agent is reusing an existing login session at the IdP per browser and platform policies. A user who already logged in via the browser for another app may not need to re-enter credentials on the next login.

An embedded WebView typically has its own cookie store and therefore will not necessarily see sessions in the default browser. This forces users to log in again and can tempt developers into copying cookies or credentials across environments. Never copy IdP cookies from the browser into the app or a WebView.

SSO still depends on:

- The IdP's cookie and session policies.
- Which user-agent the OS opens.
- Whether the user chooses an ephemeral/private authentication session.
- Re-authentication, MFA, consent, and `prompt` policies.
- Whether the OP session remains valid and whether the browser sends cookies in that context.

Never guarantee that an external browser will always sign in silently. If the IdP requires re-authentication, consent, or account selection, the application must allow interaction. Do not rely on hidden WebViews or iframes to force silent SSO.

## 10. Verifying the ID Token and Using the Access Token

After exchanging the authorization code, an OIDC app may receive an ID token and an access token. The two tokens serve different purposes:

| Token | Intended recipient | Usage |
|---|---|---|
| ID token | OIDC client/mobile app | Verify the login event and identity per OIDC |
| Access token | Resource server/API | Access APIs matching the granted audience and scopes |
| Refresh token (if issued) | Token endpoint | Obtain new access tokens per the granted authorization |

The app must verify the ID token against the OP configuration: signature, issuer, audience containing the client ID, expiration, `nonce`, and other OIDC rules. Do not simply decode the payload and trust `sub` or `email`.

Access tokens must only be sent to the API/resource server for which they were issued. The API validates issuer, signature or introspection, audience, expiration, scopes, and resource policy. Never send an ID token to an API as a bearer credential.

## 11. Storing Tokens Securely on the Device

After login, the app must protect tokens from other apps, insecure backups, logs, crash reports, and unauthorized device access.

Principles:

- Use OS-provided secure storage for tokens that must persist across launches, such as credential/key stores tied to device protection.
- Do not hardcode client secrets or shared private keys in the app.
- Do not store tokens in logs, analytics, the clipboard, screenshots, or URLs.
- Limit how long access tokens remain in memory and use appropriate lifetimes.
- Consider gating access by device lock state, biometrics, or user presence per product policy.
- Protect backup/restore data; prevent unintended token backup to other devices.
- Clear tokens upon logout or when the account/device is revoked per policy.
- Use refresh token rotation or sender constraints if supported by the AS and permitted for the client.

OS secure storage reduces token extraction risk, but does not offer complete protection if the device is compromised or the running app is instrumented. Threat-model rooted/jailbroken devices, malware, debug builds, and backups.

## 12. Refresh Tokens on Native Apps

Refresh tokens help apps maintain sessions without frequent logins, but they are high-value credentials. For public native clients, follow the OAuth Security Best Current Practice and AS policies:

- If the AS issues refresh tokens, apply rotation or sender constraints as supported.
- When rotation succeeds, update the new refresh token atomically; do not continue using the old token.
- Avoid multiple concurrent requests refreshing with the same token.
- If reuse is detected or `invalid_grant` is returned, stop retrying the old token and trigger fresh authorization when needed.
- Enforce absolute lifetimes and idle timeouts.
- Revoke the refresh token on logout or when a device is lost/revoked per policy.
- Do not assume a valid refresh token means the browser/OP session is still active.

Native apps must not use Client Credentials for user login. Client Credentials are for confidential workloads; mobile apps on user devices cannot protect a shared client secret.

## 13. Logout and Session Revocation on Mobile

Logout can involve several distinct actions:

- Clearing local app session state.
- Removing access tokens and refresh tokens from secure storage.
- Sending the refresh token to the revocation endpoint if supported by the AS and required by policy.
- Ending the OP session through an OIDC logout mechanism if needed.
- Revoking server-side sessions/devices via account management functionality.

Deleting tokens from the device does not automatically revoke tokens at the AS. Revoking a refresh token does not necessarily invalidate already-issued JWT access tokens immediately if APIs only validate signatures and `exp`. Systems need short access token lifetimes, introspection/denylists, or state checks when rapid revocation is required.

For lost devices, users or administrators need a way to revoke sessions/devices from another channel. Do not rely on the lost device's app being able to send a logout request itself.

## 14. App-Browser Transitions and Cancellation Handling

When opening the browser, the app should maintain clear UX state:

- Indicate that the user is being directed to the configured IdP domain.
- Allow returning to the app or canceling login.
- Do not treat the user returning to the app as success without a valid callback.
- Handle error callbacks, browser cancellations, timeouts, and connectivity loss.
- Clean up transaction data on cancellation or expiration.
- If the user restarts, generate a fresh `state`, `nonce`, and PKCE verifier.

Do not let the app process a stale callback simply because the OS redelivered a deep link when relaunching the app. Transactions require single-use state, deadlines, and `state` binding.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using an embedded WebView for the login page | App can observe credentials, cookies, and page content | Use an external user-agent per RFC 8252 |
| Embedding a client secret in the binary | Secret can be extracted | Register as a public client and use PKCE |
| Using the Implicit Flow | Tokens appear in redirects and are harder to protect | Authorization Code Flow + PKCE |
| Omitting PKCE or arbitrarily using `plain` | Authorization code can be intercepted and exchanged | Use `S256`, with the AS enforcing PKCE |
| Not checking `state` | Callback can be bound to the wrong transaction or CSRF | Random `state`, exact single-use verification |
| Not checking `nonce` | ID token can be replayed/bound to the wrong transaction | Fresh `nonce` verified against the ID token claim |
| Shared or overly common custom scheme | Another app can hijack the callback | Claimed HTTPS link when possible; unique scheme and PKCE |
| Trusting a callback just because `code` is present | Forged deep links can trigger invalid handling | Verify scheme/host/path, `state`, and transaction |
| Logging verifiers or tokens | Credential leakage | Redact logs, store temporarily, and delete after transaction |
| Using an ID token to call APIs | Token audience is the client, not the API | Use an access token with the proper audience |
| Copying cookies from browser to app/WebView | Violates session boundaries and exposes credentials | Let the browser manage cookies; use redirect callbacks |
| Using Client Credentials in a mobile app | Secret cannot be kept confidential | Authorization Code + PKCE for user login |
| Concurrent refreshes with the same token | Can trigger reuse detection | Single-flight refresh and atomic successor storage |
| Only deleting local tokens on logout | Server-side tokens may remain active | Server-side revocation and session management per policy |

## 16. Implementation Checklist

- Does the app use an external user-agent/system browser instead of an embedded WebView?
- Is the IdP domain clearly displayed in an independent browser?
- Is the app registered as a public client with no embedded client secret?
- Does the Authorization Code Flow use PKCE `S256`, and does the AS enforce verifier validation?
- Does each transaction have a fresh `state`, `nonce`, and verifier?
- Is the redirect URI registered accurately and appropriate for the platform's callback mechanism?
- Are claimed HTTPS links prioritized when supported by the platform?
- If using a private-use scheme, is the scheme sufficiently specific and is the callback protected by PKCE?
- Does callback handling verify scheme/host/path, `state`, transaction expiry, and one-time status?
- Are error/cancel callbacks handled without creating a bogus session?
- Is the ID token verified for signature, issuer, audience, expiration, and `nonce`?
- Is the access token sent only to resource servers matching its audience?
- Are tokens stored in OS secure storage without logging or unintended backups?
- Does refresh token handling include rotation/sender constraints, lifetimes, and reuse handling?
- Does logout delete local tokens and revoke sessions/tokens per policy?
- Have tests been run for app-link hijacking, forged callbacks, code interception, `state` mismatch, `nonce` mismatch, browser cancellation, and lost devices?

## 17. Reference Standards

- **OAuth 2.0 for Native Apps – RFC 8252:** requires external user-agents for native apps and specifies redirect URI forms.
- **OAuth 2.0 – RFC 6749:** Authorization Code Grant, public clients, and the token endpoint.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** binds authorization codes to the transaction-initiating client.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** current recommendations on PKCE, redirects, refresh tokens, and protecting OAuth clients.
- **OpenID Connect Core 1.0:** authentication requests, ID tokens, `nonce`, and identity verification.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking tokens at the authorization server.

An external user-agent keeps the authentication page inside the browser/OS boundary rather than letting the native app control credentials. Combining the system browser with the Authorization Code Flow, PKCE `S256`, `state`, `nonce`, and secure redirect URIs reduces the risk of credential interception, code interception, and forged callbacks. After returning to the app, create a session only once the callback and tokens have been fully verified; access tokens, refresh tokens, and sessions continue to be protected throughout their respective lifecycles.
