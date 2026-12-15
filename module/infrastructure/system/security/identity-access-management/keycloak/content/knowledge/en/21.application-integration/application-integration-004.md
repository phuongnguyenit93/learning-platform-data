# Mobile Applications and Protected Callbacks

## 1. Why Does Mobile Login Need Dedicated Design?

A mobile application is installed on a user-controlled device. The installation package can be analyzed; values embedded inside the app can be extracted. Consequently, a native app is typically a **public client** in OAuth/OIDC: it cannot safeguard a shared client secret the way a trusted backend can.

The appropriate model for user login with Keycloak is the Authorization Code flow combined with PKCE, using the system browser or an OS-provided authentication session. After authentication, the browser redirects to a callback that the application is authorized to handle.

Three boundaries must be protected:

1. The login transaction must be bound to the exact application and initiated request.
2. The callback must be delivered to the right destination without being intercepted or spoofed.
3. Post-login tokens must be stored and used with a secure lifecycle on the device.

Running example:

```text
Issuer: https://sso.example.com/realms/company
Client ID: training-mobile
Preferred callback: https://links.example.com/oidc/callback
```

The HTTPS callback in the example must have OS-level app linking configured; simply registering the URL in Keycloak is not enough for the OS to open the right application.

## 2. System-Browser Login Architecture

```mermaid
sequenceDiagram
    participant App as Mobile app
    participant OS as System browser or OS auth session
    participant KC as Keycloak
    participant API as Business API

    App->>App: Generate state, nonce, and PKCE verifier
    App->>OS: Open authorization request
    OS->>KC: Authenticate or use existing SSO
    KC-->>OS: Redirect callback with code and state
    OS-->>App: Deliver linked callback
    App->>App: Validate transaction and callback
    App->>KC: Exchange code using code_verifier
    KC-->>App: Token response
    App->>App: Verify OIDC result and store needed tokens
    App->>API: Access token to API
```

Prefer native OIDC libraries and platform authentication mechanisms. Do not build a password input screen and send the user's password directly to the token endpoint just to avoid switching to a browser.

An external browser or OS authentication session isolates credentials from the application, supports multi-factor authentication steps, and can reuse SSO according to platform behavior.

A WebView embedded and controlled by the application does not share the same trust boundary. The application can observe contents or interact with the login page, and complex authentication flows may behave inconsistently. Do not choose an embedded WebView as the default for native OIDC flows.

The SSO session in the browser and the login state inside the application are two distinct states. Deleting the app's tokens does not necessarily end the SSO session at Keycloak.

## 3. Configuring a Public Client in Keycloak

Create a dedicated OIDC client for the native application and deployment environment. Key options:

| Item | Guidance |
| --- | --- |
| Client type | Public client; do not rely on a secret embedded in the app |
| Authorization Code flow | Enable the standard flow used for login |
| PKCE | Use `S256`, enforce accordingly in supported settings |
| Redirect URI | Register the application's specific callback |
| Post logout redirect URI | Register logout callback if used |
| Unused grants | Disable per actual needs |
| Scopes and claims | Request only necessary information and permissions |

UI field names may vary across versions. A public client ID is a public identifier, not an application authentication secret.

Do not work around a "secret required" configuration by hiding a secret in resources, encrypting it with a key also inside the app, or splitting it into multiple strings. Those techniques do not turn a native app into a confidential client.

If the architecture includes a backend that holds secrets, redefine the backend's role and delegation flow. Do not ship that secret down to the device for the device to act on the backend's behalf.

Separate clients and callbacks for development, staging, and production environments. Avoid letting a debug build receive production callbacks due to shared schemes or overly broad link configurations.

## 4. Choosing the Callback Type

### App-Linked HTTPS Callbacks

On supported platforms, Android App Links or iOS Universal Links can be used so the OS verifies the association between an HTTPS domain and the application.

Example:

```text
https://links.example.com/oidc/callback
```

Must be configured together:

- An HTTPS domain controlled by the organization.
- Platform-required app association files.
- Domain and path declarations in the app.
- Matching app identifier and signing information.
- Matching Redirect URI in Keycloak and SDK configuration.

Examples of components to verify include `assetlinks.json` and app signing certificate fingerprints on Android, or the `apple-app-site-association` file and associated domains configuration on iOS. Structure and distribution rules must follow the exact platform documentation and release tooling in use.

When changing signing keys, release tracks, or associated domains, re-verify the real association on a device. A configuration working on a debug build does not prove a build installed from a distribution channel will receive callbacks.

### Custom URI Schemes

If the architecture and platform use a custom scheme, a callback might look like:

```text
com.example.training://oauth/callback
```

The scheme should be specific to the app and handled consistently by the SDK and OS configuration. However, custom schemes do not carry the same proof of domain ownership as OS-verified HTTPS links. Another application could attempt to register the same scheme.

PKCE helps protect code exchange if a code is misdelivered, but it does not replace all benefits of routing callbacks to the exact right app. Combine proper redirect URIs, state, PKCE, and an appropriate linking mechanism.

Do not use an arbitrary callback URL supplied by a caller. Do not treat broad wildcards as a universal solution for all builds.

### When the App Is Not Installed or the Link Is Not Claimed

An HTTPS callback may open a web page instead of the app if association is misconfigured or the platform does not select the app. The fallback page must not forward codes or tokens to arbitrary destinations, record them in analytics, or load numerous third-party resources before handling.

Do not design a public JavaScript bridge that accepts any token from a query string and forwards it to whichever app requests it. Fallback flows must preserve transaction bindings and restrict receiving targets.

Loopback redirects typically pertain to other native cases such as desktop applications. Do not pick it by default for mobile unless the SDK and platform have an appropriate design for it.

## 5. Building the Authorization Code + PKCE Request

Each time login starts, the app generates:

| Value | Purpose |
| --- | --- |
| `state` | Binds the callback to the initiated transaction |
| `nonce` | Binds the ID token to the OIDC transaction |
| `code_verifier` | Short-lived secret used to exchange the code in the PKCE transaction |
| `code_challenge` | Value derived from the verifier using `S256` |

An illustrative authorization request, shown across multiple lines for readability:

```http
GET /realms/company/protocol/openid-connect/auth?
    response_type=code&
    client_id=training-mobile&
    redirect_uri=https%3A%2F%2Flinks.example.com%2Foidc%2Fcallback&
    scope=openid%20profile&
    state=<random-state>&
    nonce=<random-nonce>&
    code_challenge=<S256-challenge>&
    code_challenge_method=S256
```

Actual requests must be properly URL-encoded by the SDK. The verifier must not be included in the authorization request; only the challenge is sent at this step.

Do not reuse a fixed verifier or state across logins. Do not use predictable values such as a plain timestamp.

The temporary transaction must record issuer, client ID, redirect URI, state, nonce, verifier, and expiration. When supporting multiple tenants or issuers, these values must be bound to the exact transaction to avoid mixing results between two realms.

The in-app screen to open after login is internal app navigation data. It differs from the OIDC redirect URI and must never replace the redirect URI with an uncontrolled URL.

## 6. Validating the Callback Before Exchanging the Code

Callbacks typically contain an authorization code and state, or error information if the user cancelled or authentication failed.

The app must process the callback through the exact component registered with the OIDC library and verify:

1. Scheme, host, and path belong to the configured callback.
2. The callback corresponds to a pending, unexpired transaction.
3. `state` matches the transaction per the library's mechanism.
4. The transaction has not already been consumed or completed.
5. Issuer and protocol context are not mixed with another transaction.
6. Error callbacks are handled as errors without establishing a logged-in state.

Do not trust a callback merely because the OS launched the app. A deep-link receiver can receive data sent by another app or user; transaction-level verification remains mandatory.

Do not skip state checks when the app has just been relaunched. If no valid transaction is found, terminate the flow cleanly and allow initiating a new login.

Watch out for duplicate callbacks, multiple authentication windows, and browser back-navigation actions. A single callback must not create multiple sessions or exchange the code multiple times due to multiple handlers receiving the event.

When multiple concurrent login flows occur, store state per transaction. Avoid a single global variable where a new transaction overwrites an older transaction's verifier.

## 7. Process Lifecycle and Temporary Login Transactions

The OS may background the app or kill its process while the user is authenticating in the browser. The design must define behavior when the callback returns.

| Situation | Required Behavior |
| --- | --- |
| Process still alive | Find pending transaction and continue via SDK |
| Process restarted, valid saved transaction | Restore exact unexpired transaction and continue with validation |
| Transaction or verifier missing | Do not exchange code by skipping PKCE; restart cleanly |
| User cancels login | Clear temporary state per policy, do not create a session |
| Transaction expired | Do not accept a late callback as a fresh login |

If persisting the verifier or transaction state across restarts is required, use platform-appropriate protected storage with a short expiration. Do not store them indefinitely in public configuration or logs.

Clean up transactions after completion or cancellation, and ensure an in-flight callback cannot have its context hijacked by another flow. Prefer native library handling that already supports platform lifecycles.

## 8. Exchanging the Code and Verifying the OIDC Result

A public client code exchange request may look like:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=training-mobile&code=<code>&redirect_uri=<same-redirect-uri>&code_verifier=<original-verifier>
```

Actual values must be properly form-encoded. Do not append an app-embedded secret to imitate a confidential client.

`redirect_uri` must be consistent with the initial transaction and server configuration. Differences in path, trailing slashes, or URI construction can cause the flow to fail; do not fix this by opening up all redirect URIs.

After receiving the token response, the library verifies the ID token per OIDC: signature from trusted issuer, issuer, audience, timestamps, nonce, and flow-relevant rules.

Decoding the JWT alone is insufficient. Do not take an issuer or key URL from arbitrary callback data and trust it immediately. Metadata and keys must originate from trusted configuration.

Stable identity should rely on the verified `(iss, sub)` pair. Email or display name is not a safe key for automatically linking accounts across realms.

The ID token represents the login result. When calling APIs, use an access token with the audience and permissions suited to the API. Do not send the ID token as an access token merely because it contains user info.

## 9. Storing Tokens on the Device

The app should retain the minimum necessary data:

- Access token in memory when possible, with an appropriate lifecycle.
- Refresh token only when maintaining login is required by design.
- Necessary identity or session configuration data, without duplicating full tokens across multiple stores.

On supported platforms, use secure storage and OS-protected keys. For example, Keychain can store sensitive data with appropriate accessibility attributes; Android Keystore typically protects cryptographic keys so the app can encrypt token data in its corresponding store.

Do not interpret "using Keystore" as meaning every token string is automatically protected if it still sits in plaintext in another file.

Also review:

| Potential Leak Location | What to Avoid |
| --- | --- |
| Standard preferences/config store | Storing plaintext refresh tokens |
| Network and debug logs | Printing Authorization headers or token responses |
| Analytics and crash reports | Sending callback URLs, codes, verifiers, or tokens |
| Clipboard | Copying tokens to pass between screens |
| Backups and data sync | Including token data in inappropriate backup scopes |
| Navigation URLs | Attaching access tokens or refresh tokens to query strings |

Select accessibility, backup, and locked-device availability attributes per application policy. Do not broaden background accessibility just to avoid explicit session state handling.

Secure storage reduces certain storage risks; it does not turn a fully compromised device into a trusted environment. APIs must still validate tokens and enforce permissions server-side.

## 10. Refresh Tokens and Concurrent Requests

An app may fire multiple requests when resuming from the background. If all notice the access token is near expiration and refresh concurrently, a system enforcing refresh token rotation may encounter conflicts or reuse an old token.

Coordination pattern:

```text
If access token is still usable:
    proceed with request
If a refresh is already in flight for this session:
    wait for that same result
If none is in flight:
    perform a single controlled refresh
    consistently save the newest result
    proceed or prompt re-login based on the outcome
```

If the server returns a new refresh token, update state atomically so other requests do not overwrite it with an old copy. Account for background workers or other components that may share the same session.

Distinguish transient network errors from rejected refreshes. Do not retry indefinitely, and do not treat authentication failures as a reason to keep using an invalidated token.

When a network response is lost after a refresh, rotation state may be ambiguous. Recovery design must align with server configuration; never assume an old token can always be retried forever.

Do not request `offline_access` just to avoid handling re-login. Long-lived access carries its own lifecycle and risks, requiring specific justification and corresponding revocation capabilities.

## 11. Logout, Account Switching, and Device SSO

Local logout must clear the app's login state, tokens, and session-bound sensitive data per policy. Cancel or coordinate in-flight requests so they do not continue using tokens from the ended session.

If ending SSO at Keycloak is desired, use the supported OIDC logout mechanism and configure the logout callback properly. Local logout does not guarantee the browser has lost its SSO cookie.

This explains the scenario:

```text
User logs out of the app
App deletes tokens
User logs in again
Browser still holds SSO, so Keycloak can quickly log in the same account
```

If the product requires switching accounts or prompting fresh authentication, use parameters and capabilities supported by the server and SDK, and verify the resulting authentication outcome. Do not attempt to wipe all browser cookies on the device as a substitute for protocol design.

Logout callbacks must also be bound to the proper transaction. Do not allow a spoofed deep link to trigger a successful login or arbitrary redirect. Register post-logout redirect URIs and keep login contexts separate from logout contexts.

If using a token revocation endpoint per deployment capabilities, still understand which tokens are affected and when revocation takes effect. Do not assume deleting a refresh token on a device or rotating a setting immediately invalidates all issued access tokens at APIs verifying JWTs independently.

## 12. The API Remains the Authority on Data Permissions

The app may hide screens based on roles or capabilities, yet callers can send requests outside the UI. APIs must check the access token, audience, scopes, or resource permissions as well as boundaries such as tenant.

A valid token for the profile API does not automatically work for the payments API. A user logged into the right realm is not automatically authorized to modify another user's data.

Do not pass an arbitrary API URL from a deep link into a token-injecting helper and automatically send tokens there. Target backends and issuers must belong to trusted configuration.

When the device is offline, the app may provide local data functionality per its own policy. Offline status does not permit bypassing API authorization once requests are sent back.

## 13. Diagnosing Callback and Protocol Errors

| Symptom | Points to Check |
| --- | --- |
| Browser does not open the app | Association, scheme, path, platform config, and actual signing build |
| Debug build works, release build fails | App identifier, signing certificate, association file, and environment config |
| Callback returns but state mismatches | Overwritten transaction, process restart, stale callback, or spoofed request |
| Token endpoint reports `invalid_grant` | Expired code, already used code, wrong verifier, or inconsistent redirect URI |
| Continuous login loop | Failure to persist tokens, token validation failure, refresh error, or navigation logic |
| Still auto-logs in same account after logout | Browser SSO session remains or logout behavior does not match needs |
| API rejects despite successful login | Wrong audience, missing permissions, or wrong token type used |

Do not fix a state mismatch by disabling state validation, nor fix a PKCE failure by switching to a weaker challenge method. Find the root cause breaking transaction correlation.

Diagnostic logs should use dedicated correlation IDs and step statuses. Do not log full callback URLs, codes, verifiers, or real tokens into error reports.

## 14. Real-Device Testing Matrix

| Test Case | Expected Result |
| --- | --- |
| Fresh login with Authorization Code + PKCE | Receives tokens for exact client, issuer, and user |
| User cancels or presses back | No phantom session or login loop |
| App backgrounds or process is killed | Restores valid transaction or restarts safely |
| Callback with wrong state | Rejected |
| Callback with wrong scheme, host, or path | Not processed as a valid login result |
| Replayed callback | Does not create unauthorized login state |
| Code intercepted by a process without verifier | Cannot exchange code per PKCE binding |
| Two overlapping login transactions | Does not mix state, nonce, or verifier |
| Universal Link or App Link on release build | Opens exact app and handler route |
| App not installed or association misconfigured | Does not leak data via fallback page |
| Concurrent requests needing refresh | Does not lose new refresh token |
| Logout then reuse old session data | Does not resume ended local session |
| Account switch | Does not mistakenly retain previous account's data or tokens |
| Expired token, wrong issuer, or wrong audience | Rejected at the exact validation layer |
| User lacking permission calls API directly | API does not return or modify unauthorized data |

Test fresh installs, upgrades, associated domain configurations, distribution channels, and unstable network conditions. A callback path working in development does not prove the release configuration is secure.

Secure native login requires an intact chain: a public client using a trusted browser, PKCE binding code exchange to the transaction, exact callback validation, verified and protected tokens on the device, and APIs enforcing data permissions. Dropping a single link can weaken the remaining controls even when the login screen appears to work normally to the user.