# Login CSRF and Session Fixation

Logins via OAuth 2.0 or OpenID Connect can still be attacked even when the Authorization Server authenticates the user correctly and tokens are validly signed. Two distinct risks to differentiate are **login CSRF** and **session fixation**. Login CSRF tricks the victim's browser into completing a login transaction initiated by an attacker, potentially logging the victim into the attacker's account. Session fixation causes the application to continue using a session identifier already known to the attacker after the victim logs in, allowing the attacker to hijack the authenticated session.

An OAuth/OIDC client must bind the authorization response to the exact transaction initiated by that same browser/session. Applications must also rotate the session identifier when authentication state or privilege level changes. `state`, PKCE, and OIDC `nonce` protect different parts of the flow; secure cookies, session rotation, and old session invalidation protect the session lifecycle. No single mechanism replaces all other controls.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and services. The content covers general protocol and architectural security knowledge; framework-specific details exclusive to Java, Spring, or Spring Security are omitted.

## 1. Distinguishing the Two Threats

| Attribute | Login CSRF | Session Fixation |
|---|---|---|
| Primary weakness | The application fails to prove that the authorization response belongs to the login transaction initiated by the current browser. | The application retains the same session ID that existed prior to authentication or privilege elevation. |
| Attacker's goal | Force the victim to log into an attacker-controlled account, or bind the wrong identity to the victim's session. | Know or pre-control a session ID, then reuse that ID after the victim logs in. |
| Broken boundary | Link between browser, authorization transaction, and returned identity. | Link between session identifier and authentication/privilege state. |
| Core controls | Random `state` bound to initiating session; PKCE; OIDC `nonce`; issuer and callback verification. | Generate a new session ID after login/step-up, invalidate the old ID, protect cookies and session store. |
| Additional controls | Reject unsolicited callbacks, validate redirect URI, one-time transactions, prevent code exposure. | Prevent session adoption, do not pass session ID in URLs, proper timeouts and logout. |

Login CSRF differs from classic CSRF on an already-authenticated session. In login CSRF, the victim may not have an authenticated session yet; the login callback itself is attached to the wrong browser. Session fixation targets a session identifier preserved across login or privilege changes.

## 2. What is Login CSRF in OAuth/OIDC?

Login CSRF occurs when a relying party (RP/OIDC client) accepts an authorization response without verifying that it belongs to a transaction initiated by the current browser. A typical scenario:

1. The attacker opens the RP application and starts logging in with their own account.
2. The Authorization Server authenticates the attacker and issues an authorization response for that transaction.
3. The attacker tricks the victim's browser into opening the RP callback carrying the authorization response from the attacker's transaction.
4. If the RP fails to bind the callback to a transaction stored in the victim's browser/session, the RP may complete login into the attacker's account inside the victim's browser.
5. The victim believes they are using their own account and may enter data, upload documents, or link sensitive information to an account controlled by the attacker.

The outcome is that the identity at the RP does not match the user's intent. This is a transaction and session binding flaw, even though the authorization code or ID token may have completely valid signatures and lifetimes.

```mermaid
sequenceDiagram
    actor A as Attacker
    actor V as Victim
    participant RP as RP Application
    participant AS as Authorization Server
    A->>RP: Start login in A's browser
    RP-->>A: Authorization request
    A->>AS: Log in with A's account
    AS-->>A: Authorization response from A's transaction
    A-->>V: Trick victim into opening A's callback/response
    V->>RP: Victim's browser sends response not belonging to V's transaction
    Note over RP: Without state/PKCE bound to browser V,
    Note over RP: RP may create a session for account A in browser V
```

Applications must never treat "a callback containing a code" as sufficient proof to create a session. The code must match a transaction created by the RP, bound to the right browser/session, and still valid.

## 3. Impact of Login CSRF

Login CSRF typically does not allow the attacker to log into the victim's account. Instead, the victim may be logged into the attacker's account. This can lead to:

- The victim entering personal or business information into the attacker's account.
- The victim uploading documents, images, or private data into an attacker-controlled space.
- The victim linking third-party accounts, payment methods, or devices to the wrong account.
- The victim performing actions believing they are acting on their own account while actually modifying the attacker's account.
- Data created by the victim being readable later by the attacker.

The risk is particularly notable in applications with "connect account" flows, identity linking, single sign-on, onboarding, or automatic account provisioning after callbacks. Seeing the Authorization Server's login page must not be treated as proof that the RP properly bound the browser to the response.

## 4. `state`: Binding the Callback to the Initiating Transaction

OAuth `state` is a value generated by the client and sent in the authorization request. When the Authorization Server returns a response, the client checks whether the `state` value matches a pending transaction.

To defend against login CSRF, `state` must:

- Be generated using a cryptographically secure random number generator (CSPRNG) so it is sufficiently unpredictable.
- Be bound to the browser/session that initiated the transaction, not merely stored in a global pool shared across all users.
- Be short-lived and accepted only once.
- Be compared exactly against the stored value; reject missing, empty, or mismatched values.
- Be consumed/marked complete upon a valid callback to prevent replay.
- Contain no sensitive information or data that could be exploited if exposed in URLs or logs.

Example RP-side logic:

```text
onLoginStart(browserSession):
    state = secureRandom()
    transaction = {
        stateHash: hash(state),
        browserSessionId: browserSession.id,
        createdAt: now,
        status: PENDING
    }
    store(transaction)
    redirectToAuthorizationServer(state)

onCallback(browserSession, response):
    transaction = findPendingTransaction(hash(response.state))
    if transaction is missing:
        rejectCallback()
    if transaction.browserSessionId != browserSession.id:
        rejectCallback()
    if transaction.expired or transaction.status != PENDING:
        rejectCallback()
    consumeTransactionAtomically(transaction)
    continueWithCodeExchange(response.code)
```

This is illustrative pseudocode. In practice, you must protect the transaction store, handle multiple concurrent tabs/transactions, and consume transactions atomically. Do not merely check that `state` exists; verify that it matches the generated value and is bound to the right session.

## 5. PKCE Binds the Authorization Code to the Client Transaction

PKCE (RFC 7636) adds `code_verifier` and `code_challenge` to the Authorization Code Flow. The client generates a secret verifier for the transaction, sends the challenge in the authorization request, and then sends the verifier when exchanging the code at the token endpoint. The Authorization Server only accepts the code if the verifier matches the challenge.

PKCE mitigates authorization code interception and is a critical defense layer for public clients. When a response/code from an attacker-initiated transaction is fed into a victim's browser, the victim's RP/browser lacks the corresponding verifier to exchange the code for tokens.

Implementation rules:

- Use `code_challenge_method=S256`; do not use `plain` for new implementations.
- Generate a separate verifier for each authorization transaction.
- Store the verifier bound to the exact `state`, issuer, redirect URI, and browser/session.
- Never reuse verifiers across users, tabs, or transactions.
- Delete the verifier after the transaction completes or expires.
- Never send the verifier in the authorization request or URL; send it only in the token request.

PKCE does not replace `state`. `state` lets the client correlate the callback with the browser transaction that initiated it; PKCE protects the exchange of the authorization code. Both must be used according to proper OAuth/OIDC design.

## 6. OIDC `nonce`: Linking the ID Token to the Authentication Request

In OpenID Connect, the client can send a `nonce` in the authentication request. The OP embeds this value in the ID token; the client checks that it matches the stored transaction's `nonce`. `nonce` helps prevent ID token replay or attaching an ID token from another transaction to the current session.

Clearly distinguish these three values:

| Value | Purpose | Where Checked |
|---|---|---|
| OAuth `state` | Links the authorization response to the transaction initiated by the browser/client; prevents login CSRF and response injection. | Callback handler of the OAuth client/RP. |
| PKCE `code_verifier` | Proves the party exchanging the authorization code possesses the verifier corresponding to the challenge. | Token endpoint of the Authorization Server. |
| OIDC `nonce` | Links the ID token to a specific authentication request; mitigates ID token replay/mix-up. | OIDC client when validating the ID token. |

`nonce` does not replace `state` because `nonce` resides inside the ID token and is only available after the token response step; `state` protects callback correlation earlier. Nor does `state` replace PKCE because `state` does not prove the party exchanging the code owns the verifier. The three mechanisms complement one another.

## 7. Verifying the Issuer and Redirect/Callback

In systems with multiple Authorization Servers, the callback must be bound to the issuer selected by the client prior to redirecting the browser.

The client must:

- Store the expected issuer in the server-side transaction.
- Verify `iss` in the authorization response if the provider supports RFC 9207 and the profile requires it.
- If using JARM, verify the JWT response and issuer/audience per the JARM profile.
- Exchange the code only at the token endpoint belonging to the selected issuer.
- Match the redirect URI exactly against the registered URI; avoid wildcards or request-determined redirect URIs.
- Reject callbacks missing `state`, having the wrong issuer, wrong transaction, or conflicting response parameters.

Do not use a shared callback and select the token endpoint based on unverified browser-supplied data. Authorization Server mix-up can cause the client to send codes or credentials to the wrong endpoint.

## 8. Blocking Unsolicited Callbacks and Enforcing Single-Use Callback Processing

An OAuth/OIDC callback should only be accepted when a corresponding pending transaction exists. The RP should:

1. Create the transaction before redirecting the browser.
2. Store `state`, PKCE verifier, `nonce` (if OIDC), issuer, redirect URI, creation timestamp, and session binding.
3. Use a random internal transaction ID; do not let clients supply their own transaction record.
4. When the callback arrives, verify the browser cookie/session and `state`.
5. Confirm the transaction is not expired, not yet consumed, and belongs to the expected issuer/client.
6. Atomically consume the transaction before proceeding, preventing concurrent callbacks from reusing the same transaction.
7. If the code exchange fails, do not reopen the consumed transaction to retry another response; initiate a new transaction per policy.

If the RP receives a callback with no pending transaction, it must reject it or send the user into a fresh login flow. Never automatically establish a session based solely on a received code or ID token.

## 9. What is Session Fixation?

Session fixation occurs when an application accepts a session identifier that existed before login and continues using that same identifier after the user authenticates. If an attacker knows or controlled this identifier beforehand, they can use it once the session state is elevated to authenticated.

A conceptual model:

1. The application creates an unauthenticated session with ID `S-OLD`.
2. The attacker learns or forces the victim to use `S-OLD` via a session adoption/injection path.
3. The victim logs in successfully.
4. The application retains `S-OLD` and attaches the authenticated state/user identity to that session.
5. The attacker uses `S-OLD` while it remains valid and can access the authenticated session.

```mermaid
sequenceDiagram
    actor A as Attacker
    actor V as Victim
    participant RP as Application
    A->>RP: Obtain/learn a pre-authentication session ID
    A-->>V: Force browser to use that session ID
    V->>RP: Log in successfully
    Note over RP: Weak design retains old session ID
    RP-->>V: Authenticated session still uses old ID
    A->>RP: Reuse known session ID
    RP-->>A: Risk of accessing victim's session
```

The attacker does not necessarily need to know the password or steal OAuth tokens. The flaw lies in the application elevating the privileges of a session identifier already known to the attacker.

## 10. Paths Leading to Session Fixation

Session fixation can arise when an application:

- Allows a session ID to be selected from a URL or request parameter.
- Accepts a client-supplied session identifier without regenerating it upon login.
- Passes the session ID in a query string, fragment, or shared URL.
- Preserves the same session cookie when a user logs in, switches accounts, or elevates privileges.
- Implements uncontrolled session adoption, such as binding an unauthenticated session to an identity after a callback.
- Uses predictable or low-entropy session IDs.
- Fails to invalidate the old session after issuing a new one.
- Shares session stores across environments or tenants without proper boundaries.

`SameSite`, `HttpOnly`, or HTTPS must not be treated as substitutes for session rotation. Cookie attributes mitigate certain transport or script-access risks, but they do not automatically refresh the session identifier upon login.

## 11. Session Rotation After Login and Privilege Changes

The core defense against session fixation is issuing a new session ID after successful authentication or when a session is elevated to a higher privilege level.

Procedure:

1. Authenticate the user successfully.
2. Generate a new session ID using a CSPRNG with sufficient entropy.
3. Transfer permitted session attributes to the new session; do not copy untrusted data or unnecessary pre-auth state.
4. Attach the verified identity and authentication context to the new session.
5. Immediately invalidate the old session ID in the server-side store.
6. Send the new cookie to the browser with appropriate security attributes.
7. Clear or rotate CSRF tokens and secrets tied to the old session.
8. Ensure subsequent requests only accept the new session ID.

Session rotation should also be considered when:

- The user switches accounts.
- The user completes step-up/MFA or administrative elevation.
- A session transitions from anonymous to authenticated.
- The user changes credentials or recovery factors per policy.
- There are signs of session compromise or a need to rebind a device.

ID rotation must accompany invalidation of the old ID. Issuing a new cookie while leaving the old session valid does not eliminate fixation risk.

## 12. Secure Session Cookies

Cookies containing session IDs should be configured appropriately:

```http
Set-Cookie: __Host-rp_session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes:

- `Secure`: browser sends the cookie only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite=Lax` or `Strict`: reduces automatic cookie transmission on certain cross-site requests; must be tested against actual callback flows.
- `Path=/`: required for the `__Host-` prefix.
- Omit `Domain` when using `__Host-`, locking the cookie strictly to the issuing host.
- Cookie value is an opaque random ID, containing no user ID, access token, or refresh token.

`SameSite=Strict` can prevent the session cookie from being sent on certain returns from the Authorization Server. `SameSite=Lax` is generally more compatible with top-level GET callbacks, whereas callbacks using `response_mode=form_post` may require dedicated cookie/CSRF design because they are cross-site POSTs. Do not weaken `SameSite` arbitrarily just to "fix login"; understand the response mode and test target browsers. If `SameSite=None` is necessary, `Secure` and additional CSRF defenses are required.

## 13. Session IDs Must Never Appear in URLs

Never transmit session IDs in:

- Query strings or path parameters.
- URL fragments.
- Shared links, emails, or bookmarks.
- `Referer` headers or analytics events.
- Access logs, traces, and error messages.

URLs can be recorded in browser history, proxy logs, analytics, screenshots, and `Referer` headers. Cookies are a more suitable mechanism for browser sessions when configured securely. When a session ID is exposed, rotation/revocation must be able to invalidate the old ID.

## 14. Session Lifecycle and Logout

An authenticated session needs a clear lifecycle:

- **Idle timeout:** expires after a specified period of inactivity.
- **Absolute timeout:** caps total session lifetime, even with continuous activity.
- **Reauthentication/step-up:** requires reauthentication for risky actions or after a certain elapsed time.
- **Logout:** invalidates the session in the server-side store and clears the cookie on the browser.
- **Account disable/revoke:** invalidates related sessions per policy when an account is locked or an incident occurs.

Clearing the browser cookie while leaving the server-side session valid is insufficient. Conversely, deleting the server-side session without clearing the cookie should also ensure the old cookie no longer references a valid session. Logout must be idempotent and emit safe audit events.

## 15. Binding OAuth Transactions to Browser Sessions

The RP should store a transaction record for each login attempt:

| Field | Purpose |
|---|---|
| `state_hash` | Looks up the transaction from the callback `state` without storing raw `state` if the design uses hashing. |
| `pre_auth_session_id` or session binding | Binds the transaction to the browser that started the login. |
| `code_verifier` | Completes PKCE at the token endpoint. |
| `nonce` | Verifies the ID token belongs to the right authentication request. |
| `issuer` | Ties the response to the chosen Authorization Server. |
| `redirect_uri` | Ensures the code is exchanged with the registered callback URI. |
| `created_at`/`expires_at` | Limits transaction lifespan. |
| `status` | Ensures the transaction is processed only once. |

Upon a valid callback, the RP consumes the transaction and creates a new authenticated session with a rotated session ID. Do not promote the pre-auth session ID into the authenticated session ID.

## 16. Overall Secure Login Flow

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as OAuth/OIDC client
    participant AS as Authorization Server
    U->>B: Open application
    B->>RP: Unauthenticated request
    RP->>RP: Create pre-auth session and transaction
    RP->>RP: Generate state, PKCE verifier/challenge, nonce
    RP-->>B: Redirect authorization request
    B->>AS: Authorization request
    AS->>U: Authentication and consent
    AS-->>B: Callback with code + state (+ iss)
    B->>RP: Callback with browser cookie/session
    RP->>RP: Verify state, session binding, issuer, expiry, one-time use
    RP->>AS: Token request with code + PKCE verifier
    AS->>AS: Verify PKCE and issue tokens
    AS-->>RP: Token response
    RP->>RP: Verify ID token, nonce, iss, aud, exp
    RP->>RP: Rotate session ID, invalidate old session
    RP-->>B: Set-Cookie with new session ID
```

The key point is that the callback is accepted only if the transaction is bound to the current browser. After verifying the identity, the RP creates a new session. Never keep the pre-auth session ID and never take a session ID from a URL.

## 17. Callback Handling and Session Rotation Pseudocode

```text
handleOidcCallback(request):
    browserSession = loadPreAuthSessionFromSecureCookie(request)
    if browserSession is missing:
        reject()

    tx = loadTransactionByState(request.query.state)
    if tx is missing or tx.status != PENDING:
        reject()
    if tx.browserSessionId != browserSession.id:
        reject()
    if tx.expired:
        reject()
    if responseIssuer(request) != tx.expectedIssuer:
        reject()

    consumeTransactionAtomically(tx)
    tokens = exchangeCodeAtExpectedIssuer(
        code = request.query.code,
        codeVerifier = tx.codeVerifier,
        redirectUri = tx.redirectUri
    )

    idToken = validateIdToken(tokens.idToken)
    if idToken.nonce != tx.nonce:
        reject()

    newSessionId = generateSecureSessionId()
    createAuthenticatedSession(newSessionId, idToken.subject)
    invalidateSession(browserSession.id)
    clearPreAuthSecrets(tx)
    setSecureSessionCookie(newSessionId)
    return success
```

This is conceptual pseudocode; callbacks may use query parameters or `form_post` depending on the response mode. OAuth errors, JARM if used, token responses, audience, issuer, and mandatory OIDC claims must all be validated. Do not rotate the session before verifying the identity; likewise, do not retain the old session after creating the new one.

## 18. Common Implementation Mistakes

- **Omitting `state`:** the RP lacks reliable correlation between the callback and the login transaction.
- **Only checking that `state` is present:** fixed values or values unbound to the browser do not prevent login CSRF.
- **Sharing one `state` across all users:** responses can be transferred across browsers/sessions.
- **Using `nonce` instead of `state`:** `nonce` protects the ID token and does not replace callback correlation.
- **Skipping PKCE because the client is confidential:** PKCE remains an important protection for code exchange; apply it per current profile guidelines.
- **Accepting callbacks without a pending transaction:** enables unsolicited login responses.
- **Failing to check issuer when supporting multiple ASes:** risks mix-up and exchanging codes at the wrong token endpoint.
- **Keeping the same session ID after login:** introduces session fixation risk.
- **Issuing a new cookie without invalidating the old ID:** the old session can still be used.
- **Putting the session ID in the URL:** leaks via history, logs, and `Referer`.
- **Assuming `SameSite` replaces `state`/CSRF protection:** `SameSite` is only a mitigation layer and can affect callbacks.
- **Failing to rotate sessions after step-up or account switching:** the old session identifier continues across privilege changes.
- **Failing to enforce single-use transaction consumption:** callbacks can be replayed or processed concurrently.

## 19. Test Matrix

| Test Case | Expected Result |
|---|---|
| Login callback with valid `state`, unexpired transaction, and matching browser binding | Proceeds to code exchange. |
| Callback missing `state` | Rejected; no session created. |
| `state` does not match transaction | Rejected; no session created. |
| `state` created in browser A but callback opened in browser B | Rejected due to session binding mismatch. |
| Callback submitted a second time | Rejected because the transaction was already consumed. |
| Callback without a pending transaction | Unsolicited response rejected. |
| Authorization code from another transaction fed into current browser | PKCE/`state`/session binding prevents completion. |
| ID token with mismatched `nonce` | OIDC authentication rejected. |
| Response issuer differs from selected issuer | Rejected; code not sent to wrong token endpoint. |
| Redirect URI does not match registration | Authorization Server/client rejects per policy. |
| Pre-auth session ID before login is `S-OLD` | After login, browser receives `S-NEW`; `S-OLD` is invalidated. |
| Attempt to reuse `S-OLD` after login | Cannot access the authenticated session. |
| Session ID changes after step-up/elevation | Old ID invalidated; new ID bound to new state. |
| Session ID appears in URL | Test fails; issuing URLs with session IDs disallowed. |
| Cookie missing `Secure`/`HttpOnly` per policy | Configuration test fails. |
| `form_post` callback with `SameSite` cookie policy | Browser sends appropriate cookie/CSRF context per design; valid callback not treated as anonymous. |
| Logout | Server-side session invalidated and cookie cleared/expired. |
| Two concurrent callbacks for the same transaction | Only one request consumes the transaction and creates a session. |

## 20. Implementation Checklist

- [ ] Every authorization transaction has a random, short-lived, single-use `state` bound to the browser/session.
- [ ] Use PKCE `S256` with a dedicated verifier per transaction.
- [ ] OIDC uses a dedicated `nonce` and verifies `nonce` inside the validated ID token.
- [ ] Store issuer, redirect URI, `state`, verifier, `nonce`, and expiry in an appropriate server-side transaction.
- [ ] Reject callbacks missing `state`, having wrong `state`, wrong issuer, or no pending transaction.
- [ ] Consume transactions atomically to prevent replay and concurrent callbacks.
- [ ] Validate exact redirect URIs and use the selected issuer's token endpoint.
- [ ] Generate a new session ID after login, account switching, and step-up/privilege elevation.
- [ ] Invalidate the old session ID immediately upon rotation.
- [ ] Session cookies have `Secure`, `HttpOnly`, appropriate `SameSite`, and no session IDs appear in URLs.
- [ ] Protect the pre-auth session and transaction store; clear verifier/`nonce`/`state` upon completion.
- [ ] Test both GET and `form_post` callbacks against `SameSite`/cookie policies on target browsers.
- [ ] Implement idle timeout, absolute timeout, logout, and revocation/session invalidation.
- [ ] Never write authorization codes, `state`, tokens, or session IDs to logs or analytics.

## 21. Takeaways

Login CSRF occurs when an RP accepts an authorization response that does not belong to a transaction initiated by the current browser; the victim can be logged into an attacker's account. Bind a random, single-use, short-lived `state` to the browser session; combine PKCE to protect code exchange, OIDC `nonce` to link the ID token to the authentication request, and verify issuer/redirect URI. Session fixation occurs when a session ID known prior to login is retained after authentication. After login or privilege changes, generate a new session ID, transfer needed state, invalidate the old ID, and issue secure cookies. Never pass session IDs in URLs; `SameSite` is an additional layer rather than a replacement for `state` or session rotation. Callbacks must only be accepted when a valid transaction is bound to the right browser; every sensitive request must still be independently authorized once the session is established.

## Standards References

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 10.12 Cross-Site Request Forgery.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, CSRF, redirect URI, and authorization code protection.
- OpenID Connect Core 1.0 — Authentication Request, `state`, `nonce`, and ID Token Validation.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- OWASP Cheat Sheet Series — Session Management, Cross-Site Request Forgery Prevention, and Session Fixation.
- OWASP ASVS — Session Management and Authentication Verification Requirements.
