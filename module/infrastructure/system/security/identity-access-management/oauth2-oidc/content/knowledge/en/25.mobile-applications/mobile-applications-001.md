# Native Apps Are Public Clients

Native mobile applications are typically installed on the user's device and run in an environment where the user or other software on the device can inspect, copy, and analyze the application package. Therefore, an application cannot keep a shared secret with the authorization server reliably the way a controlled backend service can. In OAuth 2.0, a native app is considered a **public client**.

This directly affects how login is designed. A native app should use the Authorization Code Flow with Proof Key for Code Exchange (PKCE), open the system browser or an external user-agent for the user to authenticate, and then receive the authorization response via a registered redirect URI. The application must not embed a client secret in its binary and must not build its own login screen to collect the user's password.

Within the scope of OAuth 2.0 and OpenID Connect (OIDC), this lesson focuses on how native apps perform secure authorization and authentication, manage tokens on the device, handle redirects, and terminate sessions. This is general guidance for iOS, Android, and other native platforms, independent of Java, Spring, or any specific framework.

After this lesson, learners will be able to:

- Explain why a native app is a public client and why a client secret embedded in the app cannot be kept secret.
- Describe the Authorization Code Flow with PKCE and the role of each parameter.
- Explain why an external user-agent is used instead of an embedded WebView.
- Choose an appropriate redirect URI and defend against another app hijacking the redirect.
- Distinguish access tokens, ID tokens, and refresh tokens in mobile applications.
- Store, refresh, revoke, and delete tokens according to a secure session lifecycle.

## 1. Why Is a Native App a Public Client?

OAuth classifies clients based on their ability to keep their own client credentials confidential. A confidential client can protect a client secret in a controlled server environment. A native app distributed to many devices does not share that property.

Users can:

- Unpack the application package and search for strings embedded in resources or configuration.
- Analyze the binary, inspect memory at runtime, or monitor network traffic.
- Run the application in a tampered environment, an emulator, or a compromised device.
- Copy a client secret from one installation and use it outside the original application.

Obfuscation, string encryption, or integrity checks can raise the cost of analysis, but they do not turn a secret embedded in an application into a server-side secret. If all installations share the same client secret, once a single installation is analyzed, that secret can be abused at scale.

Therefore, native apps are usually registered as public clients. `client_id` is a public identifier so the authorization server recognizes the client configuration; it is not a password. If a protocol or library requires a `client_secret` field in configuration, a secret packaged inside the app must not be treated as trustworthy proof of client authentication.

PKCE helps bind the authorization code to the transaction initiated by the application. PKCE **does not turn a public client into a confidential client**, nor is it a mechanism to authenticate the identity of the app installed on a device.

## 2. Recommended Login Flow

Native apps should use the Authorization Code Flow with PKCE. This flow separates credential entry and consent into an external user-agent, while the application only receives an authorization code via the redirect URI and exchanges the code for tokens.

Key components:

- **Native app:** initiates the request, generates the PKCE verifier, receives the redirect, and manages tokens.
- **External user-agent:** usually the system browser or a platform-provided authentication session where the user interacts with the authorization server.
- **Authorization server / OpenID Provider:** authenticates the user, handles consent, and issues the authorization code or tokens.
- **Resource server:** the API that receives the access token, validates the token, and enforces resource access permissions.

### 2.1. Overall Sequence

~~~mermaid
sequenceDiagram
    participant A as Native app
    participant B as System browser
    participant AS as Authorization server
    participant API as Resource API

    A->>A: Generate code_verifier and code_challenge
    A->>B: Open authorization request + state + PKCE
    B->>AS: Authorization request
    AS->>AS: User authentication and consent
    AS-->>B: Redirect URI + authorization code + state
    B-->>A: Deliver redirect back to app
    A->>A: Verify state
    A->>AS: Token request + code_verifier
    AS->>AS: Verify PKCE and authorization code
    AS-->>A: Access token, ID token (if OIDC), refresh token (if issued)
    A->>API: Call API with access token
    API->>API: Validate token and authorization
    API-->>A: API response
~~~

### 2.2. Step 1 — Create the Transaction and PKCE

Before opening the browser, the application generates a random `code_verifier` with high entropy and sufficient length per the PKCE specification. The application keeps the verifier strictly for the in-progress transaction and does not share it across logins.

From the verifier, the application computes:

\[
\text{code\_challenge} =
\operatorname{BASE64URL}(\operatorname{SHA256}(\text{code\_verifier}))
\]

The application sends `code_challenge` and `code_challenge_method=S256` in the authorization request. Do not choose the `plain` method when `S256` can be used.

Example key parameters:

~~~text
response_type=code
client_id=mobile-client-123
redirect_uri=https://login.example.com/mobile/callback
scope=openid profile orders:read
state=<random-transaction-value>
nonce=<random-oidc-value>
code_challenge=<base64url-sha256-of-verifier>
code_challenge_method=S256
~~~

Where:

- `state` binds the authorization response to the login request initiated by the application, helping detect unexpected or injected responses in the flow.
- `nonce` is used in OIDC to bind the received ID token to the initial authentication request and reduce the risk of ID token replay.
- `code_challenge` is derived from the verifier, allowing the authorization server to bind the code to the application holding the verifier.
- `scope` defines the requested scopes. `openid` indicates the client is using OIDC; other scopes should be limited as needed.

The application stores the transaction state including `state`, `nonce`, and `code_verifier` in an appropriate location in memory or secure temporary storage. Do not write these values to logs. If the application is closed mid-flow, the transaction can expire and the user should restart rather than restoring an untrusted transaction.

### 2.3. Step 2 — Open the External User-Agent

The application opens the authorization URL using the system browser or a platform authentication API that uses an external user-agent. The user enters credentials directly at the authorization server, where MFA, passkeys, SSO session management, and consent can be applied.

Do not render the authorization server's login page inside an app-controlled WebView. An embedded user-agent introduces risks:

- The application can observe or tamper with login content.
- Users have difficulty identifying the true origin of the authentication page.
- Cookies and SSO state are not shared consistently with the system browser.
- Malicious applications can spoof the login UI or harvest credentials.

An external user-agent lets users see the authorization server's domain in a familiar browser interface and leverage existing login sessions. Using a browser does not eliminate all risks, but it establishes a clearer trust boundary between the native app and the authentication page.

### 2.4. Step 3 — Receive the Authorization Response

After successful authentication and consent, the authorization server redirects the browser to the registered redirect URI, along with the authorization code and `state`. The application only proceeds if the received `state` matches the pending transaction's `state` exactly.

Example:

~~~text
https://login.example.com/mobile/callback
  ?code=<one-time-authorization-code>
  &state=<original-state>
~~~

The application must also handle error responses, such as `access_denied`, and delete temporary transaction data upon completion. Do not treat simply receiving a callback URL as proof that the user logged in successfully.

An authorization code is sensitive, single-use, and short-lived. Do not write the code to logs, analytics, the clipboard, or notifications. Even if the code is misdirected to another application, PKCE still requires the party exchanging the code to possess the corresponding verifier.

### 2.5. Step 4 — Exchange the Code for Tokens

The application sends a token request directly to the token endpoint over TLS:

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-client-123&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Flogin.example.com%2Fmobile%2Fcallback&
code_verifier=<original-code-verifier>
~~~

The authorization server checks that the code is valid, unused, and belongs to the corresponding client and redirect URI, while verifying that `code_verifier` matches the previously received challenge. If all conditions are valid, the server issues tokens according to its authorization policy.

A public native client does not send a client secret embedded in the app to prove identity. The client ID is sent as the client identifier; PKCE provides proof that the party exchanging the code holds the transaction's verifier.

## 3. What Does PKCE Protect Against?

PKCE is designed to reduce the risk of an authorization code being intercepted by another application and exchanged for tokens. On mobile devices, multiple applications can register to handle the same custom URI scheme. If a malicious application receives the redirect containing the code, it still cannot exchange the code for tokens without the original transaction's `code_verifier`.

How it works:

1. App A generates a secret verifier for the transaction.
2. A sends a challenge derived from the verifier in the authorization request.
3. The authorization server associates the challenge with the authorization code.
4. The application receives the code and sends the verifier in the token request.
5. The authorization server recomputes the challenge and exchanges the code only if the values match.

If App B intercepts the code but does not have A's verifier, B's token request will fail.

PKCE does not solve every problem:

- It does not protect tokens once issued and stored insecurely.
- It does not prevent XSS or malware from reading tokens if the application environment is compromised.
- It does not replace `state`, `nonce`, or redirect URI verification.
- It does not prove the user logged into the intended account.
- It does not turn a client ID or native app into a confidential client.

Therefore, PKCE must be combined with an external user-agent, secure redirect URIs, response verification, and token protection.

## 4. Choosing and Protecting the Redirect URI

The redirect URI is the handoff point between the browser and the native app. If another application can hijack the callback, the authorization response can be delivered to the wrong destination. Registering an exact redirect URI and choosing an appropriate deep-link mechanism are critical.

### 4.1. Claimed HTTPS Redirect

A strong option is an HTTPS URL with a verified association to the application:

- On iOS, Universal Links use a platform-verified association between a domain and an app.
- On Android, App Links use domain verification with the registered app.
- The authorization server redirects to the registered HTTPS URI.
- The operating system routes the link to the app that has proven domain ownership through the platform mechanism.

Example:

`https://login.example.com/mobile/callback`

The domain must be properly configured with the platform's app-linking mechanism. The application must validate the host, path, and callback parameters per the contract. Having an HTTPS scheme on a URL does not automatically prove it is securely linked to the app.

### 4.2. Private-Use URI Scheme

Some applications use a custom scheme, such as:

`com.example.product:/oauth2redirect`

This requires registering the scheme with the operating system and the authorization server. However, the operating system may allow other apps to register the same scheme. When contention occurs, the application must not assume the callback is guaranteed to reach the legitimate app.

If a custom scheme must be used:

- Choose a namespaced scheme tied to the organization or app, following platform conventions.
- Register the exact redirect URI with the authorization server.
- Use PKCE so an intercepted code cannot be exchanged without the verifier.
- Validate `state` and response parameters.
- Avoid placing access tokens or refresh tokens directly in the redirect URL.

A custom scheme with PKCE mitigates the impact of code interception, though verified claimed HTTPS links generally provide stronger routing guarantees.

### 4.3. Do Not Use Arbitrary Redirect URIs

The authorization server must match the redirect URI against registered values using strict rules. Do not accept a client-supplied URL merely because it appears to belong to a valid domain. Avoid overly broad wildcards, uncontrolled intermediate redirects, and endpoints that can forward to arbitrary domains.

The application must also verify that the callback matches the expected scheme/host/path. Do not parse callbacks via substring matching on the URL; use a proper URI parser and match each component.

## 5. Verifying OIDC Results and Using the Right Token

OAuth 2.0 handles access delegation. OIDC adds the user authentication layer. A native app using OIDC typically requests the `openid` scope and receives an ID token along with an access token in the authorization server response.

### 5.1. ID Token

The ID token is an attestation of the user authentication event intended for the OIDC client. The client must verify the ID token according to OIDC rules, including:

- A valid signature using trusted issuer keys and allowed algorithms.
- `iss` matching the configured issuer exactly.
- `aud` containing the application's client ID.
- `exp` still valid; check other time claims per protocol rules.
- `nonce` matching the value sent in the authorization request.
- Additional profile-specific conditions, such as `azp` when multiple audiences exist.

Do not merely decode the payload and trust the claims. When using a vetted OIDC library, configure the issuer and client ID properly and do not bypass verification steps.

The ID token allows the client to determine the login session under OIDC. It is not a bearer credential for resource APIs. Do not send the ID token instead of an access token when calling an API.

### 5.2. Access Token

The access token is issued for calling resource servers. The API must verify the token according to the mechanism specified by the authorization server, checking audience, expiration, scopes, and resource authorization policies.

An access token may be a JWT or an opaque token. The client should not infer contents or permissions from the token just because it is formatted as a JWT. The client treats the token as sensitive data and uses it only for the intended API and purpose for which it was issued.

### 5.3. Refresh Token

If the authorization server issues a refresh token to a native app, the app uses it to obtain new access tokens without requiring the user to log in again every time the access token expires. Refresh tokens are high-value because they can extend sessions; they must be stored securely and sent only to the issuer's token endpoint.

The authorization server may enforce refresh token rotation: each time a refresh token is used, the server issues a new token and invalidates the old one. If the old token is reused, the server can detect potential token theft and revoke the token chain or associated session.

Not every client is issued a refresh token. Issuance depends on the authorization server's policy, trust level, and ability to protect tokens on the device.

## 6. Storing Tokens Securely on the Device

Tokens are bearer credentials in many OAuth configurations: anyone who possesses a token can use it within its granted scope. Therefore, how tokens are stored significantly affects session security.

### 6.1. Use Operating System Secure Storage

Prefer secret storage mechanisms protected by the operating system:

- iOS: Keychain with appropriate accessibility attributes and intentional sync/backup policies.
- Android: Android Keystore to protect encryption keys; the app can encrypt token data and store the ciphertext in app-private storage.
- Other platforms: use OS-provided secure storage and evaluate its protection, backup, and sync policies.

Do not store tokens in plaintext in regular files, unencrypted SharedPreferences, unprotected databases, logs, analytics, or the clipboard. Do not hardcode static tokens in source code or app resources.

Choose a storage policy suited to the user experience and risk level. For example, sensitive data may only be accessible when the device is unlocked. If biometrics or device passcode is used to gate token access, clearly define when re-authentication is required.

### 6.2. Minimize Token Lifetime in Memory

Applications should keep tokens in memory when feasible, restrict where tokens are used, and clear references upon logout or session revocation. Do not put tokens in URLs, deep links, crash reports, or notifications.

Do not log full authorization responses or token responses in debug logs. When troubleshooting errors, log only non-sensitive transaction IDs, error types, and timestamps; redact or omit codes, verifiers, access tokens, ID tokens, and refresh tokens.

### 6.3. Understand the Limits of Compromised Devices

Secure storage improves token protection while the app is not running, but it cannot guarantee absolute safety when a device is rooted/jailbroken, has high-privilege malware, or has its app process controlled. While the app is actively using a token, data can appear in memory.

Device integrity or app attestation can be used as risk signals to determine access levels, but they must not be treated as absolute proof that the device is safe or the user is legitimate. The authorization server and API must still enforce token, permission, and behavioral checks according to policy.

## 7. Refreshing, Expiration, and Session Revocation

Mobile applications often run for long periods, move to the background, get suspended by the OS, and lose network connectivity. Session management must handle these states without leaking refresh tokens or triggering multiple concurrent token exchange requests.

### 7.1. Refreshing Access Tokens

When an access token is about to expire or the API returns an expired-token error per contract, the application can use the refresh token to call the token endpoint. It should:

- Send the refresh token only over TLS to the configured token endpoint.
- Follow refresh token rotation if supported or required by the authorization server.
- Save the new token to secure storage before discarding the old token in a safe order.
- Synchronize refresh requests so concurrent requests do not reuse a rotated refresh token.
- If refresh fails due to an expired, revoked, or otherwise invalid token, clear local session state and prompt the user to log in again.

Do not retry refresh indefinitely when the server returns authentication errors. Distinguish transient network errors from revoked-token errors to avoid loops and avoid continuing to use invalid credentials.

### 7.2. Logout

Logout on mobile can involve multiple layers:

1. Remove the access token, ID token, and refresh token from secure storage and application memory.
2. Call the token revocation endpoint if provided by the authorization server and required by policy to revoke the refresh token.
3. If the SSO session at the identity provider also needs to be terminated, run the appropriate OIDC logout flow via the external user-agent.
4. Clear local login state, cached sensitive user data, and background tasks tied to the session.

Deleting tokens on the device only ends the app's ability to use credentials stored on that device. It does not necessarily end the SSO session in the browser or revoke tokens that were copied earlier. Token revocation and identity provider logout are separate operations that must be designed according to product requirements.

### 7.3. Lost Device or Suspected Token Exposure

If a device is lost or refresh token exposure is suspected:

- Use account management or authorization server mechanisms to revoke the associated session/refresh token.
- If supported by the system, sign out specific sessions or devices.
- Monitor refresh token reuse events and signs of anomalous usage.
- Evaluate access token lifetimes and API revocation capabilities.
- Guide the user to log in again on a trusted device and change credentials if necessary.

Immediate revocation of all issued JWT access tokens cannot be guaranteed if resource servers only validate signatures locally without additional state checks. Token lifetimes, introspection, denylists, or revocation mechanisms must be designed to match the risk level.

## 8. Common Mistakes in Native OAuth/OIDC

### Embedding a Client Secret in the App

**Mistake:** Putting a shared client secret into the binary and using it in token requests.

**Risk:** The secret can be extracted and used to impersonate the client on other devices.

**Fix:** Register the native app as a public client. Use the Authorization Code Flow with PKCE and do not rely on an embedded secret for client authentication.

### Using an Embedded WebView for Login

**Mistake:** Opening the login page inside an app-controlled WebView.

**Risk:** The app can observe credentials, weakens origin identification, and breaks the trust boundary of an external user-agent.

**Fix:** Use the system browser or a platform authentication API backed by an external user-agent.

### Using the Implicit Flow for Native Apps

**Mistake:** Requesting an access token directly in the redirect response.

**Risk:** Tokens pass through the callback URI and can leak in history, logs, or deep-link handlers.

**Fix:** Use the Authorization Code Flow with PKCE. Authorization codes are short-lived and can only be exchanged with the verifier.

### Skipping PKCE or Using a Static Verifier

**Mistake:** Omitting the code challenge, using `plain` when `S256` is available, or reusing a verifier across transactions.

**Risk:** Authorization codes are easier to intercept and exchange; transactions are not independently bound.

**Fix:** Generate a fresh random verifier for each transaction, send an `S256` challenge, and keep the verifier exclusive to that transaction.

### Not Checking `state` or `nonce`

**Mistake:** The app accepts any callback or an ID token not bound to the current transaction.

**Risk:** Responses can be injected into another transaction or old tokens can be replayed in unexpected contexts.

**Fix:** Match `state` in the authorization response; for OIDC, check `nonce` in the ID token and perform full token validation.

### Overly Broad or Hijackable Redirect URIs

**Mistake:** Registering wildcards or generic custom schemes and failing to validate callbacks.

**Risk:** Another app can receive the authorization response.

**Fix:** Prefer verified claimed HTTPS redirects; register exact URIs, validate callbacks, and always use PKCE.

### Storing Tokens in Plaintext

**Mistake:** Writing refresh tokens to files, preferences, or logs.

**Risk:** Tokens can be extracted via backups, malware, logs, or diagnostic tools.

**Fix:** Use OS secure storage, limit token exposure in memory, and never log credentials.

### Using an ID Token to Call APIs

**Mistake:** Sending an ID token as a bearer token to a resource server.

**Risk:** The token has an audience and purpose meant for the OIDC client, not the resource API.

**Fix:** Send an access token issued for the API's audience; the resource server validates the token and scopes.

### Ignoring Refresh Token Rotation and Revocation

**Mistake:** Storing a long-lived refresh token and continuing to use it even after signs of compromise.

**Risk:** Anyone who obtains the token can maintain long-term access.

**Fix:** Follow rotation, detect reuse, revoke sessions when necessary, and bound token lifetimes.

## 9. Implementation Checklist

Before releasing a native app using OAuth/OIDC, the development team should confirm:

| Area | Verification Question |
|---|---|
| Client registration | Is the native app registered as a public client? Is the client ID treated as a public identifier? |
| Grant | Does it use Authorization Code Flow with PKCE S256? |
| User-agent | Does login occur through an external user-agent or platform authentication API? |
| Request | Does each transaction have its own verifier, state, and nonce when using OIDC? |
| Redirect | Is the redirect URI exact and associated with the app using an appropriate platform mechanism? |
| Callback | Does it verify state, handle errors, restrict parameters, and avoid logging the code? |
| Token validation | Is the ID token validated per OIDC; does the API validate the access token by audience and issuer? |
| Storage | Are tokens protected by secure storage, excluded from logs and unintended backups? |
| Refresh | Are rotation, refresh synchronization, and revoked-token errors handled? |
| Logout | Are local tokens cleared, refresh tokens revoked where appropriate, and SSO logout handled per requirements? |
| Incident | Is there a procedure to revoke sessions if a device is lost or token exposure is suspected? |

Security testing should cover:

1. An authorization code intercepted by another app without the verifier.
2. A callback with a mismatched or missing `state`.
3. An ID token with an invalid issuer, audience, expiration, or nonce.
4. A redirect URI differing from the registered value.
5. A duplicate custom scheme registered by another app.
6. Signing key rotation by the authorization server.
7. Reuse of an old refresh token after rotation.
8. Tokens absent from logs, crash reports, URLs, or unprotected backups.
9. Expired access token and revoked refresh token scenarios.
10. API rejection of an ID token sent instead of an access token.

## 10. Real-World Scenario

A company releases a mobile app allowing employees to view reports and approve requests. The first version embedded a shared client secret in the app, opened the login page in a WebView, and stored the refresh token in standard preferences. The team assumed the secret was obfuscated and therefore could not be extracted.

During an assessment, the team realized the binary could be analyzed and the WebView made the app part of the credential-harvesting surface. The refresh token was also not protected at a level appropriate for sensitive data. If a device was compromised, the token could be extracted and used to maintain a session.

The team redesigned the flow:

- Registered the app as a public client and removed the embedded client secret.
- Used the Authorization Code Flow with PKCE S256, generating a unique verifier per login.
- Opened the authorization URL in the system browser.
- Used a verified claimed HTTPS app link as the redirect URI.
- Validated `state` and verified the ID token for issuer, audience, expiration, and nonce.
- Stored the refresh token in OS secure storage; kept access tokens short-lived and scoped to the relevant API.
- Implemented refresh token rotation, reuse handling, and session revocation when a device is lost.

When an employee approves a request, the app sends the access token to the API. The API independently validates the token and checks the scope and the employee's permissions on the specific request. The app does not make authorization decisions solely from unverified claims or UI state.

## 11. Self-Check

**Scenario 1:** Can a client secret be embedded in an Android or iOS app if the binary is obfuscated?

No. Users or software with inspection privileges on the app can analyze the binary or memory to extract the secret. Native apps are public clients; obfuscation does not turn an embedded secret into a server-side secret.

**Scenario 2:** Another app intercepts an authorization code from a custom URI scheme. Can that app exchange the code for tokens?

Not if the flow is properly implemented with PKCE and the intercepting app does not have the original transaction's `code_verifier`. The authorization server will reject any token request that cannot prove possession of the matching verifier.

**Scenario 3:** Why should a native app open the system browser instead of an embedded WebView?

An external user-agent keeps the authentication page within the browser boundary managed by the OS, allowing users to recognize the domain and leverage SSO sessions. An app-controlled WebView can observe or tamper with login content.

**Scenario 4:** Can an API accept an ID token just because the ID token is validly signed?

No. An ID token is intended for the OIDC client and carries the client as its audience. A resource API requires an access token issued for the API's audience and validates that token independently.

**Scenario 5:** A user uninstalls the app from their device. Does that guarantee the refresh token has been revoked?

No. Uninstalling the app may remove local data per OS behavior, but the authorization server does not necessarily receive a revocation request. Terminating the server-side session requires an appropriate revocation or session management mechanism.

## 12. Key Principles to Remember

- Native apps are public clients because a shared secret cannot be kept confidential inside binaries distributed to user devices.
- Use the Authorization Code Flow with PKCE S256 and an external user-agent.
- Generate a fresh verifier, state, and nonce for each transaction; verify callbacks and ID tokens.
- Prefer HTTPS redirect URIs linked and verified with the app; register exact URIs.
- Use ID tokens for OIDC client authentication and access tokens for resource APIs.
- Protect refresh tokens with OS secure storage, minimize logging, and enforce rotation/revocation.
- Verify tokens and enforce authorization at the API for every request; UI state is not proof of permission.
