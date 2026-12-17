# Deep Links, App Restarts, and Transaction Recovery

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and understand authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson focuses on transitioning the user from a mobile app to the system browser to sign in, and returning the authorization result to the app via a deep link. This flow can be interrupted when the OS suspends or terminates the process, the user switches apps, the device loses connectivity, or callbacks are delivered more than once.

The app must recover the right pending transaction without confusing callbacks across transactions, accepting replayed authorization codes, or exposing the PKCE verifier. Transaction state must be persisted durably enough to survive app restarts, while sensitive credentials must be protected and deleted as soon as they are no longer needed.

After this lesson, learners will be able to:

- Distinguish verified App/Universal Links from custom URI schemes.
- Select an appropriate redirect URI for a native app and bind it to client registration.
- Explain the roles of `state`, `nonce`, and PKCE in an authorization transaction.
- Persist and recover transactions when the app is suspended or the process is killed by the OS.
- Handle duplicate callbacks, invalid callbacks, late callbacks, and multiple concurrent logins.
- Design token exchange states to avoid blindly resending authorization codes.
- Protect `code_verifier`, authorization codes, and tokens in secure storage.
- Test deep links, app restarts, process death, network failures, and attack scenarios.

The scope covers general protocol and security architecture for native/mobile apps. References may be made to iOS Universal Links, Android App Links, or custom URI schemes, but the lesson does not depend on any specific framework or language. No Java-, Spring-, or Spring Security-specific instructions are used.

## 2. Why Do Mobile Apps Need Deep Links in OIDC?

Native apps should not display the authorization server's login page inside an app-controlled WebView. Best practice for native apps is using an external user-agent, typically the system browser, so users authenticate directly with the OP/authorization server. Native apps are public clients: do not embed a shared client secret in the binary and do not treat `client_id` as a secret. The authorization server relies on PKCE alongside appropriate redirect and client registration checks to protect the code flow.

The Authorization Code Flow with PKCE works as follows:

1. The app creates a new login transaction.
2. The app generates `state`, `nonce`, and a PKCE `code_verifier`/`code_challenge` pair.
3. The app opens the system browser to the authorization endpoint.
4. The user authenticates and grants consent if needed.
5. The authorization server redirects the browser back to the registered redirect URI with an authorization code and `state`, or error details.
6. The OS routes the URI to the app registered to handle the callback.
7. The app validates the callback, matches `state`, and exchanges the code at the token endpoint using `code_verifier`.
8. The app validates the ID token if using OIDC, then stores tokens/sessions according to security policy.

Deep links are the transport mechanism delivering the result from browser to app. They do not authenticate the user, do not replace PKCE, and do not prove a callback is valid. All data received from a deep link must be treated as untrusted input until the transaction and response are verified.

## 3. Redirect URI Types for Native Apps

OAuth 2.0 for Native Apps (RFC 8252) describes suitable ways to use redirect URIs for native apps. Three common categories:

| Routing method | Illustrative example | Characteristics |
|---|---|---|
| Claimed HTTPS URI | https://login.example.com/mobile/callback | Domain is associated with the app via platform verification; generally the preferred choice when deployable |
| Private-use/custom URI scheme | com.example.product:/oauth2redirect | App registers a custom scheme; risk of another app registering the same scheme or hijacking callbacks |
| Loopback interface | http://127.0.0.1:51004/callback | Generally better suited for desktop/native apps running a local listener; requires secure port and binding |

Mobile apps should prefer claimed HTTPS URIs when supported by the platform and authorization server. Custom URI schemes may be needed in certain ecosystems or deployments, but must be combined with PKCE and strict callback validation.

Never select an arbitrary redirect URI at runtime. URIs must be registered and matched per authorization server rules. Do not use broad wildcards or loose prefix checks.

## 4. Verified App Links and Universal Links

Claimed HTTPS links allow a domain to prove its association with an app installed on the device. Naming varies by platform, such as Android App Links and Apple Universal Links. Verification typically relies on an association file served from the domain over HTTPS and the declared app identifier/package; the domain, app signing identity, and callback path must all be managed as part of the redirect configuration.

General concept:

1. The organization controls an HTTPS domain.
2. The domain publishes an association file in the platform's format.
3. The app declares the domain and callback paths it is authorized to handle.
4. The OS verifies the relationship between the domain and the app.
5. When the user opens a matching link, the OS can route the link directly to the verified app.

Advantages over custom schemes:

- Reduces the risk of another app registering the same scheme and receiving the callback.
- The domain can be controlled by the app-publishing organization.
- The link can open a fallback web page if the app is not installed, depending on platform settings.
- Users and the OS have a mechanism to identify which app is linked to the domain.

Verified links do not eliminate the need to verify the OAuth response. Links can be crafted manually, opened from another source, or contain tampered parameters. The app must still verify `state`, issuer, authorization code, transaction expiry, and PKCE.

## 5. Custom URI Schemes and Callback Interception Risk

A custom URI scheme is a scheme registered by the app, for example:

    com.example.product:/oauth2redirect

A device can have multiple apps declaring handlers for the same scheme. Operating systems or platforms may select handlers differently; a malicious app may attempt to register the same scheme as the legitimate app to receive authorization responses.

If an attacker intercepts the authorization code, PKCE remains a critical defense: the attacker lacks `code_verifier` and cannot exchange the code for tokens. However, callback interception can still cause denial of service, metadata leakage, or exploit implementation bugs if the app fails to bind transactions properly.

Mitigations:

- Prefer claimed HTTPS redirect URIs whenever possible.
- If using a custom scheme, pick a unique scheme tied to the organization/app and register it precisely.
- Use the Authorization Code Flow with PKCE using the `S256` method.
- Generate a strong random verifier and keep it confidential inside the app.
- Do not use the Implicit Flow to pass access tokens directly in the URI.
- Do not process tokens or codes merely because a callback has the right scheme.
- Restrict the callback path and validate host/path/scheme against configuration.

PKCE mitigates authorization code theft; it does not protect `code_verifier` if the verifier itself is exposed or if the app suffers from XSS/malware capable of reading secure storage.

## 6. Binding the Redirect URI

The redirect URI is part of client registration and the authorization transaction. The authorization server must validate the URI in the authorization request against the URI registered for the client.

The app should:

- Use the exact URI configured for the current environment and client.
- Never accept callback hosts or paths specified by external data.
- Never automatically redirect to a URL inside a callback parameter.
- Never process a URI with a similar scheme/host/path that fails policy matching.
- Never leave development redirect URIs enabled in production unnecessarily.
- Validate URI scheme, host, path, and port per the registered redirect URI type.

For custom schemes, redirect URI matching may follow specific rules in RFC 8252 and the authorization server. Do not normalize or alter URIs in a way that collapses two distinct URIs into one.

## 7. `state`, `nonce`, and PKCE in Mobile Transactions

These three values serve distinct roles:

| Value | Generated by | Used to | Primary protection |
|---|---|---|---|
| state | Native app/client | Match the authorization response against a pending transaction | CSRF, callback mix-up, and misbinding transactions |
| nonce | OIDC client | Match the `nonce` claim in the ID token against the authentication request | ID token injection/replay in OIDC |
| code_verifier | OAuth client | Sent at the token endpoint to exchange the authorization code | Authorization code interception |

The client computes `code_challenge` from `code_verifier` using `S256` and sends the challenge in the authorization request. The verifier is sent only in the token request. Never place the verifier in redirect URIs, deep links, logs, or analytics.

`state` and `nonce` must be generated from a cryptographic random source, be unpredictable, be tied to a single transaction, and be accepted only once. Never reuse the same `state`/`nonce` across multiple logins.

Do not use `state` in place of `code_verifier`. Do not use `nonce` to replace `state`. Do not treat the callback reaching the right app as proof that these values are valid.

## 8. Persisting the Transaction Before Opening the Browser

The app must persist the transaction before handing off to an external browser. If the transaction lives only in RAM variables, the OS can kill the process and lose `state`, `nonce`, or `code_verifier` before the callback returns.

A conceptual record:

    pending_auth_transaction:
      transaction_id
      state_hash
      nonce
      code_verifier_encrypted
      issuer
      client_id
      redirect_uri
      created_at
      expires_at
      status
      version

Store only necessary data. `code_verifier` is a secret requiring protection; encrypt it at rest and use platform-provided secure storage. `state` can be stored as a hash for matching, provided the app can still verify the callback securely.

Do not store access tokens or refresh tokens in pending transactions. They appear only after token exchange succeeds and belong in a separate credential store.

### 8.1. Binding the Transaction to Issuer and Client

If the app supports multiple OPs or multiple environments, every transaction must record the selected issuer, client ID, and redirect URI. Callbacks must never dynamically determine the token endpoint or JWKS URI from parameters provided in a deep link.

The issuer must come from trusted app configuration or a choice validated at startup. If authorization response issuer identification is supported, verify the `iss` parameter per RFC 9207. After exchanging the code, the ID token must still be validated against the expected issuer.

### 8.2. Multiple Concurrent Login Transactions

Users may open multiple login flows or the app may support multiple accounts. Never use a single global variable for `state` and verifier.

Each transaction needs its own identifier, `state`, `nonce`, and verifier. Callbacks must look up the matching transaction via verified `state`, never picking the "most recent" transaction or the first item in a list.

## 9. App Restarts and Process Death

Mobile apps can have their process killed by the OS while the browser is open, under low memory, or when the user stays in another app for a while. This is normal in the mobile lifecycle, not a rare edge case.

When the app restarts:

1. Read the list of unexpired pending transactions from secure storage.
2. Restore transaction state and verify version/status.
3. Wait for the OS callback or process the callback delivered to the app on launch.
4. Match the callback against the right transaction.
5. If the transaction does not exist, has expired, or is already completed, reject the callback.
6. Delete the transaction when completed, failed, or expired.

Never recover a transaction by reconstructing `state` or verifier from client ID, timestamps, or guessable data. If required data is lost, initiate a fresh authorization transaction.

### 9.1. Selective Persistence

Persist only the state required to resume. One approach:

- Store transaction ID, state hash, issuer, client ID, redirect URI, `created_at`, `expires_at`, and status.
- Store `code_verifier` in secure storage or encrypted with a platform-protected key.
- Never write credentials to logs, unprotected backups, or insecure shared preferences.
- Delete the verifier once token exchange finishes or the transaction expires.

There is no need to persist the authorization code before the callback arrives. If the callback is received and the process is killed prior to exchange, the app may need to restart the flow if the code was not safely persisted. Do not trade away security by logging the code or writing it to unprotected storage.

## 10. Handling Deep Link Callbacks

Deep link callbacks are external input. The app must parse them using a reliable URI parser rather than splitting strings manually.

Procedure:

1. Verify that scheme, host, port, and path match the expected redirect URI.
2. Parse query or form parameters according to the configured response mode.
3. Check that there are no duplicate parameters or ambiguous structures for `state`/`code`/`error`.
4. Extract `state` and locate the matching pending transaction.
5. Confirm the transaction is unexpired, incomplete, and belongs to the right issuer/client/redirect URI.
6. Check response issuer if provided by the profile/OP.
7. If an error response is present, handle the error after `state` is verified.
8. If `code` is present, transition the transaction to a single-use processing state and exchange the code with the matching verifier.
9. Validate the token response and ID token per the OIDC/OAuth profile.
10. Mark the transaction completed only after tokens/session are durably persisted.

Never display or execute arbitrary parameters in the callback. Never use a deep link to open a URL supplied by the server or callback sender unless it passes an allowlist.

## 11. Preventing Callback Replay and Duplicate Callbacks

The OS may deliver the same deep link multiple times; users may tap a link again; multiple activities/scenes may receive the callback; or another app may try sending a forged URI.

The app should:

- Use random `state` and single-use transaction statuses.
- Atomically transition the transaction from `PENDING` to `CALLBACK_RECEIVED`/`PROCESSING`.
- Reject callbacks if the transaction is already `PROCESSING`, `COMPLETED`, `FAILED`, or `EXPIRED`.
- Mark the callback received before performing side effects.
- Allow only one worker to exchange the code for a transaction.
- Never create a login session from a duplicate callback.
- Log audit references and statuses without logging codes or tokens.

Reading `state` first and writing status afterward still leaves a race window: two concurrent callbacks can both read `PENDING`. Use compare-and-set or a database transaction so only one callback wins.

## 12. Token Exchange and Uncertainty on Lost Responses

Authorization codes are normally single-use. When the app sends a code to the token endpoint, the authorization server may have already consumed the code and issued tokens even if the response is lost in transit.

Scenarios:

- The app sends the request, but the network drops before the server receives it.
- The server receives and processes the code, but the response is lost.
- The server returns the token response, but the OS kills the app before it saves tokens.
- The app replays the callback and tries exchanging the same code a second time.

When it is unknown whether the server processed the request, do not assume the code is still usable. Resending the code may return `invalid_grant` because the code was already consumed; there is no guarantee retrying is safe.

### 12.1. Exchange States

Transactions can be managed with a state machine:

| Status | Meaning | Action |
|---|---|---|
| PENDING | Browser opened, awaiting callback | Accept valid callback matching `state` |
| CALLBACK_RECEIVED | Callback matched to transaction | Prepare exchange |
| EXCHANGING | Token request started | Prevent other callbacks from using the same code |
| TOKENS_RECEIVED | Token response received | Persist token set safely |
| COMPLETED | Tokens/session durably stored | Delete verifier and temporary transaction |
| FAILED | Server returned deterministic error or invalid response | Clean up temporary data per policy |
| UNCERTAIN | Unknown whether code was consumed | Do not replay code; start a new flow absent a recovery protocol |
| EXPIRED | Transaction expired | Reject callback and delete data |

### 12.2. If the App Is Killed Mid-Token Exchange

If the process is killed after the request may have reached the authorization server but before the app saves the response, the app may have no way to retrieve the issued tokens. Unless the authorization server provides a documented recovery mechanism, the safe course is discarding the old transaction and starting a new login.

Do not recover by resending the code indefinitely. Do not use partial token responses or stale cached data to build an inconsistent session.

### 12.3. Saving the Token Response

Upon receiving a successful response:

1. Validate the response against the token endpoint contract.
2. Verify the ID token if using OIDC.
3. Atomically persist access token, refresh token, expiry, and required metadata in secure storage.
4. Mark the transaction `COMPLETED` only after storage succeeds.
5. Delete `code_verifier` and temporary transaction data.

If saving fails after tokens were issued, mark the status `UNCERTAIN`/`RECOVERY_REQUIRED`. Never pretend login succeeded if the app failed to store the necessary credentials.

## 13. Protecting `code_verifier` and Tokens on the Device

Native apps are public clients. Never embed a shared client secret in the binary. PKCE protects the authorization code with a per-transaction verifier, yet the verifier itself must remain protected.

Practices:

- Use a cryptographic random source to generate verifiers, `state`, and `nonce`.
- Prefer PKCE `S256`; do not use `plain` if the server supports `S256`.
- Store the verifier in secure storage or encrypted with an OS-protected key.
- Restrict read permissions on transaction data to the exact app/process needed.
- Delete the verifier after exchange or when the transaction expires.
- Store access/refresh tokens in appropriate secure storage; keep them out of logs, clipboard, notifications, or URLs.
- Do not use unprotected cloud backups for credentials.
- Consider protecting sensitive data with device lock/biometrics per policy, without confusing biometric unlock with OP re-authentication.

Secure storage reduces extraction risk while the device is locked or the app is inactive. It does not provide absolute protection if the device is rooted/jailbroken, has high-privilege malware, or the running app is instrumented.

## 14. Deep Links Are Untrusted Input

Apps can receive deep links from browsers, emails, QR codes, other apps, notifications, or manual user entry. Not every link pointing to the callback path is a valid OAuth callback.

Checks:

- Scheme/host/path/port must match the configured redirect URI.
- `state` must resolve to an active, unexpired pending transaction.
- Issuer must match the transaction and trust configuration.
- Accept only response parameters defined in the flow.
- Reject duplicate parameters that introduce parser ambiguity.
- Never trust a next URL, tenant, user ID, or resource ID passed by an arbitrary link.
- Never perform business operations solely because the app was opened by a deep link.

If the app supports multiple deep-link types, isolate routers and policies per route. OIDC callbacks should have a dedicated path, not sharing routes used for unrelated content navigation.

## 15. Error Responses and Login Cancellation

The authorization server can return an error instead of a code, such as `access_denied` when the user declines consent. Error responses must still carry the `state` matching the initial request per protocol.

The app should:

1. Verify the redirect URI and `state`.
2. Locate the right transaction.
3. Confirm the transaction is incomplete and unexpired.
4. Handle the error according to the protocol-supported error list.
5. Delete the verifier and temporary transaction upon completion.
6. Display an appropriate message without exposing internal details or raw callback URLs in the UI.

Do not treat a callback carrying an `error` parameter without a valid `state` as the outcome of an app-initiated transaction. Log the invalid callback event and ignore it.

## 16. Multiple Accounts and Multiple Authorization Transactions

An app may support multi-account login, account switching, or connecting to multiple OPs. Transactions must be bound to a specific account/client context.

Design:

- Each transaction has its own ID and `state`.
- Store issuer, client ID, redirect URI, `nonce`, and verifier per transaction.
- Never use a single global `currentVerifier` across all requests.
- Never allow a callback for account A to complete a transaction for account B.
- When the user cancels or removes an account, mark related transactions canceled.
- On logout, prevent stale callbacks from recreating an ended session.

If multiple pending transactions share the same redirect URI, `state` is the primary lookup key to find the right transaction. Never rely on most recent creation timestamp or callback order.

## 17. Crash Recovery: Reference Procedure

When the app starts:

    loadPendingTransactions()
    for each transaction:
        if transaction.expired:
            mark EXPIRED
            delete verifier and temporary data
        else if transaction.status == PENDING:
            wait for matching callback
        else if transaction.status == CALLBACK_RECEIVED:
            resume only if code and verifier are safely available
        else if transaction.status == EXCHANGING:
            mark UNCERTAIN if request outcome cannot be proven
            do not replay authorization code blindly
        else if transaction.status == TOKENS_RECEIVED:
            finish secure atomic persistence if response is recoverable
        else if transaction.status in [COMPLETED, FAILED, CANCELLED]:
            delete temporary transaction data

This is conceptual logic. The app needs to persist status before and after each network side effect to know at which stage the process stopped. If it cannot be determined whether the token endpoint request was sent, choose the safe path and initiate a new transaction when needed.

Do not keep pending transactions indefinitely. Set short expirations aligned with the authorization flow duration and purge expired transactions.

## 18. End-to-End Flow Example

    Native App
       |
       | generate state, nonce, verifier
       | persist pending transaction safely
       |
       | open external user-agent
       v
    System Browser
       |
       | Authorization Code + PKCE S256
       v
    Authorization Server / OP
       |
       | user authentication + consent
       |
       | redirect URI: code + state
       v
    OS Link Dispatcher
       |
       | verified app link / custom scheme
       v
    Native App
       |
       | validate URI, state, issuer, expiry
       | atomically claim transaction
       |
       | POST code + code_verifier
       v
    Token Endpoint
       |
       | access token + ID token (+ refresh token if issued)
       v
    Native App
       |
       | validate ID token
       | atomic secure storage
       | mark transaction COMPLETED
       v
    Authenticated App Session

If the app process is killed after the browser opens, the app restores the pending transaction from secure storage. If the callback is delivered twice, only one handler claims the transaction. If the token exchange outcome is unknown, the code is not blindly replayed.

## 19. Common Implementation Mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Using a common custom scheme | Another app can register the same scheme and intercept callbacks | Prefer claimed HTTPS links; otherwise use a dedicated scheme and PKCE |
| Trusting a callback just because the path matches | Forged deep links can inject arbitrary `code`/`state` | Verify redirect URI, `state`, issuer, and transaction |
| Omitting PKCE | Intercepted codes can be exchanged for tokens | Enforce PKCE `S256` for native public clients |
| Keeping the verifier only in a RAM variable | Process death loses the transaction | Persist the transaction durably and protect the verifier |
| Using one `state`/verifier for multiple logins | Callbacks can be matched to the wrong transaction | Create an independent transaction for each login |
| Processing callbacks multiple times | Code sent for exchange multiple times, races, and session bugs | Atomic one-time transaction claim |
| Retrying the code after a timeout | The code may already have been consumed | Mark `UNCERTAIN` and never replay blindly |
| Logging codes/verifiers | Credentials leak via telemetry | Redact and never log credentials |
| Saving tokens in URLs or clipboard | Tokens leak via history or other apps | Use secure storage and transmit over proper channels |
| Trusting issuer/endpoint from a deep link | Token exchange or validation gets diverted to an attacker server | Use trust configuration stored in the transaction |
| Not purging expired transactions | Increases replay surface and data exposure | TTLs, cleanup, and one-time statuses |
| Stale callback recreating a session after logout | Ended session unexpectedly restored | Bind transactions to session generation and account state |

## 20. Implementation Checklist

- [ ] Use an external user-agent for native OAuth/OIDC flows.
- [ ] Prefer claimed HTTPS redirect URIs with verified domain-app association.
- [ ] If using a custom URI scheme, ensure it is sufficiently unique and the redirect URI is registered accurately.
- [ ] Authorization Code Flow uses PKCE `S256`.
- [ ] `state`, `nonce`, and `code_verifier` are randomly generated separately for each transaction.
- [ ] Transactions are persisted before opening the browser.
- [ ] Verifier is protected in secure storage or appropriate encryption.
- [ ] Transactions bind to trusted issuer, client ID, and redirect URI.
- [ ] Callbacks are parsed with a URI parser; scheme/host/path/port are verified.
- [ ] `state` matches a pending, unexpired, unused transaction.
- [ ] Error responses are also bound to `state`.
- [ ] Duplicate callbacks are blocked by atomic state transitions.
- [ ] Only one token exchange runs per transaction.
- [ ] Authorization codes are never replayed when the exchange outcome is uncertain.
- [ ] Token responses are verified and persisted atomically before completing the transaction.
- [ ] Verifiers and temporary data are deleted after success/failure/expiry.
- [ ] Logout or account removal cancels relevant pending transactions.
- [ ] Authorization codes, verifiers, tokens, and session credentials are never logged.
- [ ] Tests exist for app restarts, process death, duplicate callbacks, network timeouts, and link interception.

## 21. Practice Exercises

1. An app uses a custom URI scheme. Another app registers the same scheme and receives the authorization code. Explain how PKCE prevents code exchange and what risks remain.
2. A user starts signing in; while the browser is open, the OS kills the process. Design the data to persist so the app resumes the right transaction upon restart.
3. Two identical callbacks arrive nearly simultaneously. Design an atomic claim operation so only one callback exchanges the code.
4. The app sends a code to the token endpoint and hits a timeout. Why should it not immediately resend the code? Describe the `UNCERTAIN` state.
5. A deep link has the right host, but the `state` does not exist. How must the app handle it?
6. An app supports two OPs and receives a callback from the first OP. Describe how to bind the issuer, token endpoint, and JWKS to the right transaction.
7. Compare claimed HTTPS links with custom URI schemes in terms of ownership, callback interception, and operations.
8. Build a test matrix covering process death before callback, after callback, during token exchange, and after receiving the token response but before saving.

## 22. Key Terms to Remember

| Term | Meaning |
|---|---|
| Deep link | URI that can navigate to in-app content or features |
| Claimed HTTPS URI | HTTPS redirect/link associated with an app via domain-app verification |
| Universal Links / App Links | Claimed HTTPS link mechanisms on mobile platforms |
| Custom URI scheme | Custom scheme registered by an app to receive callbacks |
| External user-agent | Browser or user-agent outside the app used for OAuth/OIDC |
| Authorization code | Short-lived, single-use code exchanged for tokens |
| PKCE | Mechanism binding a code to `code_verifier` |
| `state` | Value binding the response to the authorization transaction |
| `nonce` | Value binding the ID token to the OIDC request |
| Process death | OS termination of the app process |
| Secure storage | Credential store protected by platform/keys |
| Atomic claim | Atomic operation ensuring only one handler claims processing rights for a transaction |
| UNCERTAIN | State where it is unknown whether the token endpoint consumed the code |
| Token exchange | Exchanging an authorization code for tokens at the token endpoint |
| Replay | Re-sending a previously used callback, code, or credential |

A deep link is merely the path bringing the callback back to the app. The security of mobile OIDC depends on binding the callback to the right redirect URI and transaction, using PKCE `S256`, securely storing `state`/`nonce`/verifier, and processing callbacks exactly once. App restarts must restore persisted state rather than guessing transactions; when it is unknown whether the authorization server consumed the code, never blindly replay it. If safe recovery is impossible, start a new authorization transaction.
