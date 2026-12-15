# App redirects — Designing secure sign-in callbacks for mobile applications

A user opens a banking app on their phone and chooses to sign in. The app transitions to the identity provider's authentication page in the system browser. After the user authenticates and consents, the browser navigates back to the app using a redirect URI. The app receives an authorization code and exchanges it for tokens. If multiple apps can register the same custom URI scheme, a malicious app can compete to intercept the callback. If the app uses an embedded WebView, it can control the login page or capture credentials. If the app fails to bind the callback to an initiated transaction, a stale response or a response from another login could be accepted.

An **app redirect** is the mechanism that returns the browser or identity provider back to a mobile application after an action such as sign-in, consent, or verification. In OAuth/OIDC, the redirect URI is part of the authorization flow and must be registered and bound accurately to the client. Native apps must protect callbacks from URI hijacking by other apps, response injection, code interception, open redirects, and replay.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson helps learners design redirects for Android/iOS, understand the difference between private-use URI schemes and claimed HTTPS app/universal links, apply OAuth 2.0 Authorization Code Flow with PKCE, bind `state`/`nonce` to the browser transaction, validate callbacks before exchanging codes, and manage session lifecycle after redirect. The goal is to ensure that only the right app, the right transaction, and the right identity provider can complete sign-in.

## 1. App redirects in mobile authentication

Native apps typically should not render the identity provider's login form themselves. Instead, the app opens an external user-agent (usually the system browser or an OS-provided authentication session) so the user authenticates on the identity provider's origin. When the flow finishes, the authorization server redirects the browser to the app's redirect URI.

General flow:

~~~mermaid
sequenceDiagram
    participant A as Mobile app
    participant B as System browser
    participant I as Identity provider
    participant T as Token endpoint
    A->>A: Generate state, nonce, PKCE verifier
    A->>B: Open authorization request
    B->>I: HTTPS authorization request
    I->>I: User authenticates and consents
    I-->>B: Redirect URI + authorization code + state
    B->>A: OS opens app via redirect callback
    A->>A: Validate state and transaction
    A->>T: Send code + PKCE verifier
    T-->>A: Token response
    A->>A: Verify ID token and establish app session
~~~

Each component has a distinct role:

- **Mobile app:** initiates the transaction, creates the PKCE verifier, receives the callback, and exchanges the code.
- **System browser/authentication session:** renders the authentication page in a user-agent isolated from the app.
- **Identity provider / authorization server:** authenticates the user, issues the authorization code, and redirects to the redirect URI.
- **Operating system:** routes the callback to the app declaring the URI scheme or domain association.
- **Token endpoint:** verifies the code, client, and PKCE verifier, then issues tokens.

The redirect is only a transport mechanism delivering the response back to the app. It does not by itself authenticate the user and does not replace checking `state`, PKCE, `issuer`, `audience`, `nonce`, or token signatures.

## 2. External user-agent vs. embedded WebView

For native apps, use an external user-agent per OAuth best practices for native applications. The system browser isolates cookies and login pages from the app's JavaScript environment, enabling the identity provider to control origin, TLS, password managers, and browser sessions.

Do not embed the identity provider's login page inside an app-controlled WebView:

- The app can inspect page content and user interactions.
- Users struggle to verify the real origin and certificate.
- Cookies/sessions may not be shared properly with the system browser.
- The identity provider cannot consistently enforce phishing defenses and session management.
- A customized WebView can break SSO, passkeys, or MFA.

Some SDKs provide a system browser tab or authentication session with an OS-native callback. Use platform-supported APIs and follow the identity provider's guidance. Never build a fake browser UI to display a login page.

### 2.1. Choosing a user-agent

| Approach to opening login page | Characteristics | Assessment |
| --- | --- | --- |
| System browser | Independent browser, clear session and origin | Common choice for native OAuth |
| Android Custom Tabs | Browser UI provided by the browser provider | Use when integrated UX is needed while staying an external user-agent |
| iOS AuthenticationServices / ASWebAuthenticationSession | OS manages authentication session and callback | Suitable choice for native sign-in |
| Embedded WebView | App owns the rendering context and can control content | Avoid for OAuth authorization requests |

If an app needs login using internal non-OAuth accounts, it must still protect credential entry, origin, session, and callbacks under its own threat model. Never use a WebView to mimic an external IdP interface.

## 3. Choosing a redirect URI: custom scheme or HTTPS app link?

Two callback categories are common:

1. **Private-use URI scheme:** e.g., `com.example.mobile:/oauth2redirect`.
2. **Claimed HTTPS redirect:** e.g., `https://login.example.com/mobile/callback`, linked by the OS to the app via domain verification.

| Attribute | Private-use URI scheme | Claimed HTTPS link |
| --- | --- | --- |
| Example | `com.example.app:/callback` | `https://login.example.com/callback` |
| OS dispatch | Based on app-registered scheme | Based on verified association between domain and app |
| Risk of another app hijacking callback | Can occur if scheme is not exclusive | Substantially reduced when domain association is properly verified |
| Configuration | Scheme/intent filter/URL type | Android App Links or Apple Universal Links |
| Domain dependency | Not necessarily | Yes; requires asset association file and domain control |
| Recommendation | Use only when no suitable claimed HTTPS option exists | Generally preferred for production apps where platform supports it |

Avoid generic custom schemes like `myapp`, `login`, or `auth` when an organization's reverse-domain scheme can be used. Still, long or obscure names do not create exclusivity; another app can declare the same scheme. PKCE is an essential defense when callbacks can be intercepted by another app.

### 3.1. Claimed HTTPS redirects

Android App Links and Apple Universal Links allow the OS to verify the relationship between an HTTPS domain and an application. When the association is verified, the OS can prioritize opening the domain-claimed app instead of showing an arbitrary app chooser.

Benefits:

- Reduces the risk of an unrelated app hijacking callbacks by registering the same URI scheme.
- Users can share the same callback domain across browser and app per configuration.
- Domain association is a verifiable, manageable trust statement.
- The redirect URI remains within an HTTPS namespace registered at the authorization server.

Limitations:

- Compromising the domain or website association file can undermine trust.
- Misconfigured package/bundle IDs or signing fingerprints prevent link verification.
- OS version, browser, and app state can affect dispatch behavior.
- If the app is not installed, the link may open the website; the fallback webpage must not leak codes/tokens.
- Universal/App Links do not replace PKCE, `state`, or exact redirect URI validation.

## 4. Android App Links and intent filters

Android can use intent filters with `android:autoVerify="true"` for HTTPS domains. The website must serve asset links associations confirming the package name and signing certificate fingerprint.

Conceptual intent filter example:

~~~xml
<activity
    android:name=".auth.AuthCallbackActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="login.example.com"
            android:path="/mobile/callback" />
    </intent-filter>
</activity>
~~~

The corresponding domain must serve `/.well-known/assetlinks.json` with the matching package and fingerprint. Always verify fingerprints for actual release signing certificates; debug signing keys must never appear in production associations.

### 4.1. Handling Android callbacks

The callback Activity must treat the intent as untrusted input. Verify:

- Exact scheme, host, port, and path.
- Accept callbacks only for a pending transaction.
- `state` matches the value saved before opening the browser.
- No duplicate or invalid parameters.
- Authorization codes are sent only to the trusted token endpoint.
- PKCE verifier is retrieved from the local transaction, never from the callback.
- The intent does not carry caller-injected tokens/identities that get trusted blindly.

Kotlin example illustrating callback checks:

~~~kotlin
fun handleAuthCallback(intent: Intent) {
    val uri = intent.data ?: return rejectCallback()

    if (uri.scheme != "https" ||
        uri.host != "login.example.com" ||
        uri.port != -1 ||
        uri.path != "/mobile/callback") {
        return rejectCallback()
    }

    val states = uri.getQueryParameters("state")
    val codes = uri.getQueryParameters("code")
    if (states.size != 1 || codes.size != 1) {
        return rejectCallback()
    }

    val tx = pendingTransactions.findByState(states.single())
        ?: return rejectCallback()

    if (tx.isExpired() || tx.isConsumed()) {
        return rejectCallback()
    }

    val claim = pendingTransactions.claimForExchange(tx.id)
        ?: return rejectCallback()

    try {
        val tokens = exchangeAuthorizationCode(
            code = codes.single(),
            codeVerifier = claim.pkceVerifier(),
            redirectUri = claim.redirectUri()
        )
        validateTokenResponse(tokens, claim.expectedIssuer(), claim.expectedNonce())
        sessionStore.commitForTransaction(claim.id, tokens)
        pendingTransactions.markCompleted(claim.id)
    } catch (error: TokenExchangeException) {
        // If it is unclear whether the token endpoint consumed the code, do not reopen the transaction.
        pendingTransactions.markFailedOrOutcomeUnknown(claim.id)
        rejectCallback()
    }
}
~~~

This is pseudocode. Android URI parsing APIs and query-parameter extraction must be implemented carefully to detect duplicate parameters, malformed encodings, and parser discrepancies. Transition the transaction atomically from `pending` to `exchanging` before calling the token endpoint so two concurrent callbacks cannot exchange the same code. If a timeout leaves it unknown whether the authorization code was consumed, do not blindly revert the transaction to `pending`; mark the outcome unknown and require starting a fresh flow if the result cannot be safely recovered. Never log raw codes or verifiers.

### 4.2. Custom schemes on Android

If using a private-use scheme, the intent filter must constrain the specific scheme, host/path, and activity. Avoid broad wildcards. Assume another app can register the same scheme; callbacks must never blindly rely on the OS opening the right app. The PKCE verifier must stay inside the app that initiated the transaction so an intercepted code in another app cannot be exchanged without it.

## 5. iOS Universal Links and URL schemes

Apple Universal Links use an HTTPS domain linked to the app via the Associated Domains entitlement and an `apple-app-site-association` (AASA) file. The OS verifies the association to decide whether to open the app for links on the claimed domain.

Conceptual steps:

1. Configure the Associated Domains entitlement for the app, e.g., `applinks:login.example.com`.
2. Serve the AASA file on the exact domain over HTTPS without improper redirects and with valid content.
3. Declare allowed app identifiers and paths/components that can open in the app.
4. Verify bundle ID/team ID and signing environment.
5. Handle the URL in the `NSUserActivity` or scene lifecycle callback depending on architecture.
6. Verify callback `state`/PKCE/transaction before exchanging the code.

### 5.1. Universal Link callbacks

The app receives the URL in the `NSUserActivity` or scene lifecycle callback depending on architecture. Process the URL only if host/path/scheme exactly match the configured callback.

Swift pseudocode:

~~~swift
func handleUniversalLink(_ url: URL) {
    guard url.scheme == "https",
          url.host == "login.example.com",
          url.path == "/mobile/callback",
          let components = URLComponents(
              url: url,
              resolvingAgainstBaseURL: false
          ) else {
        rejectCallback()
        return
    }

    let stateValues = components.queryItems?
        .filter { $0.name == "state" }
        .compactMap { $0.value } ?? []
    let codeValues = components.queryItems?
        .filter { $0.name == "code" }
        .compactMap { $0.value } ?? []

    guard stateValues.count == 1,
          codeValues.count == 1,
          let transaction = pendingTransactions.find(
              state: stateValues[0]
          ),
          !transaction.isExpired,
          !transaction.isConsumed else {
        rejectCallback()
        return
    }

    exchangeCode(
        codeValues[0],
        verifier: transaction.pkceVerifier,
        redirectURI: transaction.redirectURI
    )
}
~~~

Adapt pseudocode to actual Swift/SDK APIs. `URLComponents` provides structured parsing, yet the app still needs exact callback validation, duplicate parameter handling, `state` binding, expiry, and atomic consumption. Never send full callback URLs to analytics/crash reports.

### 5.2. Custom URL schemes on iOS

URL types can register custom schemes in the app bundle. This scheme does not grant exclusive ownership; another app can declare the same scheme. If a callback lands in the wrong app, PKCE prevents that app from exchanging the authorization code without the verifier. Prefer Universal Links whenever reliable domain association can be managed.

## 6. OAuth Authorization Code Flow with PKCE

Native apps are public clients: binaries and data installed on user devices cannot hold client secrets like confidential servers. Never embed static client secrets in an APK, IPA, or source code. Use Authorization Code Flow with PKCE.

### 6.1. Initiating the transaction

Before opening the browser, the app generates:

- `code_verifier`: high-entropy random string kept strictly within the app transaction.
- `code_challenge`: `BASE64URL(SHA256(code_verifier))`.
- `state`: random value bound to the transaction/browser session.
- `nonce`: random value for OIDC, verified in the ID token.
- `redirect_uri`: exact registered URI.

The app stores the transaction in suitable storage with an expiration and `pending` status. Never log verifiers or tokens. Avoid storing verifiers where other apps can read them.

### 6.2. Authorization request

Conceptual request example:

~~~http
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=https%3A%2F%2Flogin.example.com%2Fmobile%2Fcallback&
  scope=openid%20profile&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<base64url-sha256>&
  code_challenge_method=S256
Host: id.example.org
~~~

The authorization server must exact-match the redirect URI against client registration, require `S256` PKCE for native public clients, and disallow redirects to arbitrary domains. Never use `plain` PKCE when `S256` is supported.

### 6.3. Callback and token exchange

When the app receives the callback:

1. Verify exact scheme/host/port/path.
2. Parse query/form response per protocol; reject duplicate or malformed parameters.
3. Look up the pending transaction by `state` and confirm `state` matches.
4. Verify the transaction is unexpired, unconsumed, and belongs to the right app/client.
5. Handle OAuth error responses safely if present.
6. Send authorization code, `code_verifier`, `client_id`, and exact `redirect_uri` to the token endpoint over HTTPS.
7. Validate the token response and OIDC ID token: `issuer`, `audience`, signature, expiry, `nonce`, and required claims.
8. Atomically claim the transaction via `pending -> exchanging` before token exchange; after verifying the response, save the session and mark `completed`.
9. Delete the verifier/`state` from transaction memory upon completion.

PKCE stops another app from using an authorization code captured at the callback if it lacks `code_verifier`. `state` binds the response to the initiated transaction and prevents response injection/login CSRF. OIDC `nonce` binds the ID token to the authentication request. None of these mechanisms fully replaces another.

## 7. Redirect URI registration and validation

The authorization server must manage redirect URIs per client registration. Never let a client submit an arbitrary new redirect URI in a request and treat it as a valid destination.

### 7.1. Exact matching

- Register specific URIs for each app/environment.
- Match scheme, host, port, path, and query rules per protocol.
- Disallow broad host/path wildcards.
- Reject `userinfo` or fragments unless explicitly permitted by the profile.
- Avoid automatic normalization that makes two distinct URIs unexpectedly resolve to the same callback.
- Never redirect based on `return_to`, `next`, or URLs asserted in callback query parameters.

For custom schemes, register exact reverse-domain schemes and callback paths per policy. For claimed HTTPS redirects, register exact origin/path and maintain domain associations.

### 7.2. Dev/staging/production environments

Avoid sharing redirect URIs and signing associations across all environments whenever possible. A compromised debug or staging build must never be able to receive production callbacks. Separate client IDs, redirect URIs, signing fingerprints, and trust configurations.

### 7.3. Error callbacks

OAuth error responses must also bind to the `state` transaction. Never render raw `error_description` values from the authorization server as trusted HTML; escape output and display safe messages. Clear pending transactions when the user cancels or the flow fails per policy so stale `state` values cannot be reused.

## 8. Callback hijacking and code interception

### 8.1. Custom scheme hijacking

Multiple apps can declare the same private-use scheme. The OS may prompt the user, pick a default app, or dispatch per platform rules. An attacker can ship a fake app registering the same scheme to receive authorization codes.

Mitigations:

- Prefer claimed HTTPS redirects (App Links/Universal Links).
- Use PKCE S256; the verifier exists only in the initiating app.
- Use transaction-bound `state` and OIDC `nonce`.
- Never embed client secrets in the app.
- Limit code/token scopes and lifetimes.
- Authorization server exact-matches redirect URIs and enforces PKCE.
- Detect callbacks without a matching transaction; never exchange a code if `state` is wrong.

### 8.2. Authorization code interception

The code is temporary yet sensitive. If an attacker intercepts the code:

- PKCE prevents exchanging the code for tokens without the verifier.
- Authorization codes must be short-lived and single-use.
- The token endpoint must bind the code to the client and redirect URI.
- Never include codes in logs, analytics, or crash reports.
- Never forward codes to other apps/services.

### 8.3. Response injection and login CSRF

An attacker may try injecting a callback from a transaction they initiated into the victim's browser/app. If the app fails to verify `state` and transaction binding, the victim could be logged into the attacker's account or attached to the wrong session.

`state` must be random, unpredictable, bound to a pending transaction, and single-use. Never reuse a fixed `state` across logins. Never treat arrival at the right callback URI as proof that the response belongs to the login the app just opened.

## 9. Deep links and app navigation

Not every deep link is an authentication callback. Apps can receive links opening invoices, profiles, payments, or password resets. Deep links are external input and must be validated like any request.

Controls:

- Allowlist only needed schemes, hosts, paths, and actions.
- Parse URLs with standard libraries; avoid manual string concatenation.
- Never let deep links directly invoke privileged routes or bypass login.
- Verify the current user/session has authorization for the specified resource.
- Never let query parameters override `tenant`, `role`, or user identity.
- Use single-use `state` and expiry checks for reset/verification links.
- Never auto-execute financial or destructive actions just because the app opened via a link.
- For sensitive links, show explicit confirmation and step-up as appropriate.

For example, `https://app.example.com/invoice/123` only asks the app to open the invoice screen. The backend must still verify the user is authorized to read invoice 123. Never infer authorization from a signed link or verified domain.

## 10. Session lifecycle after redirect

After successful token exchange, the app must create a safe local session:

- Store refresh tokens or long-lived credentials in OS secure storage when the flow requires them.
- Short-lived access tokens may stay in memory/cache per policy.
- Never store tokens in logs, clipboards, notification payloads, or analytics.
- Bind the account/session to `issuer`, `subject`, and `client`.
- Rotate refresh tokens if supported by the authorization server and handle reuse detection.
- Clear local sessions on logout; revoke server-side tokens/sessions when needed.
- When switching accounts, clear old account transaction/token caches and avoid mixing state.
- Re-authenticate/step-up prior to sensitive actions based on auth age and risk.

### 10.1. Android secure storage

Android Keystore can generate/hold non-exportable keys; the app can encrypt persisted token data with a protected key. Never store plaintext tokens in `SharedPreferences` or log files. If using encrypted preferences/storage, protect the master key with Android Keystore and handle backup/restore so secrets are not copied unintentionally.

### 10.2. iOS Keychain

iOS Keychain provides OS-managed credential storage. Choose accessibility classes aligned with device-lock, background-access, and sync requirements. Do not enable Keychain sync for sensitive credentials without explicit justification and a threat model. Delete items on logout or account revocation per policy.

Secure storage does not protect tokens from malware or code already running inside the app process while the app uses the token. Minimize token lifetime in memory, limit logging, and protect app integrity.

## 11. Account switching, cancellation, and retries

Mobile apps can run concurrent login transactions: a user opens two tabs, switches accounts, or taps sign-in repeatedly. If the app uses a single global `pendingState` or `currentVerifier`, later transactions overwrite earlier ones.

Design:

- Each login transaction has a unique ID and its own `state`/verifier/`nonce`.
- Callbacks look up the exact transaction by `state`, never the "latest" transaction.
- Each transaction has a TTL and `pending`/`consumed`/`cancelled` status.
- Late callbacks arriving after user cancellation must be rejected.
- Token responses must be tied to the matching transaction and account.
- Atomic consumption prevents two concurrent callbacks from completing the same transaction.
- On retry, generate a fresh transaction and verifier; never reuse stale code verifiers/`state` outside policy.

If the OS kills the app while the browser is open, transactions may need durable secure persistence so the relaunched app can resume. Stored state must be encrypted/protected and expire; never rely solely on RAM variables if UX requires process restoration.

## 12. Java/Kotlin and Swift: callback handling

The examples below are pseudocode illustrating core principles. In production, prefer AppAuth or maintained OAuth/OIDC SDKs alongside platform authentication session APIs.

### 12.1. Android transaction model

~~~kotlin
data class PendingAuthTransaction(
    val id: String,
    val stateHash: String,
    val pkceVerifierEncrypted: ByteArray,
    val nonceHash: String,
    val redirectUri: Uri,
    val expiresAt: Instant,
    val status: TransactionStatus
)

fun beginLogin(): AuthorizationRequest {
    val verifier = secureRandomPkceVerifier()
    val state = secureRandomValue()
    val nonce = secureRandomValue()

    transactionStore.insert(
        createEncryptedTransaction(
            state = state,
            verifier = verifier,
            nonce = nonce,
            redirectUri = configuredRedirectUri,
            expiresAt = clock.instant().plusSeconds(300)
        )
    )

    return buildAuthorizationRequest(
        redirectUri = configuredRedirectUri,
        state = state,
        nonce = nonce,
        codeChallenge = s256(verifier),
        codeChallengeMethod = "S256"
    )
}
~~~

The transaction store must encrypt the verifier, bind it to the app/client, and perform atomic consumption. Never log raw verifiers or `state`.

### 12.2. Callback validation

~~~kotlin
fun completeLogin(callback: Uri): Result<Session> {
    requireExactRedirectUri(callback, configuredRedirectUri)

    val state = requireSingleQueryValue(callback, "state")
    val code = requireSingleQueryValue(callback, "code")
    val tx = transactionStore.findPendingByStateHash(sha256(state))
        ?: return Result.failure(InvalidCallback())

    if (tx.expiresAt <= clock.instant() ||
        tx.status != TransactionStatus.PENDING) {
        return Result.failure(StaleCallback())
    }

    val claim = transactionStore.claimForExchangeAtomically(tx.id)
        ?: return Result.failure(CallbackAlreadyProcessing())

    val tokens = tokenClient.exchangeCode(
        code = code,
        verifier = transactionStore.decryptVerifier(claim),
        redirectUri = claim.redirectUri
    )

    validateOidcResponse(tokens, expectedNonceHash = claim.nonceHash)
    sessionStore.commitForTransaction(claim.id, tokens)
    transactionStore.markCompleted(claim.id)
    return Result.success(sessionStore.findForTransaction(claim.id))
}
~~~

This is pseudocode; production code must handle OAuth error callbacks, duplicate parameters, network retries after token exchange, transaction state transitions, and session commits without creating half-completed states. If the token endpoint consumed the code but the response was lost, retrying the code may fail; never reopen the old transaction and treat that callback as fresh. Standard OAuth/OIDC libraries already handle many protocol nuances and should be preferred.

### 12.3. iOS authentication session

~~~swift
let session = ASWebAuthenticationSession(
    url: authorizationURL,
    callbackURLScheme: callbackScheme
) { callbackURL, error in
    guard error == nil, let callbackURL = callbackURL else {
        handleCancelledOrFailedAuthentication(error)
        return
    }

    authCoordinator.validateAndComplete(callbackURL)
}

session.presentationContextProvider = presentationProvider
session.prefersEphemeralWebBrowserSession = false
session.start()
~~~

Example illustrating the system API; for claimed HTTPS callbacks, configure callback handling per the SDK/API and OS version in use. `callbackURLScheme` does not automatically verify `state`, PKCE, issuer, or exact path. The auth coordinator must still verify the transaction and token response. Enable ephemeral browser sessions only when SSO/privacy policy requires it; it changes cookie reuse and login UX.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using embedded WebView for OAuth login | App can control or observe the auth page | External user-agent/system browser |
| Generic custom scheme | Another app can register the same callback | Claimed HTTPS link or reverse-domain scheme + PKCE |
| Omitting PKCE | An app receiving the wrong code can exchange it for tokens | Authorization Code + PKCE S256 |
| Skipping `state` checks | Response injection/login CSRF | Random `state`, transaction binding, single-use |
| Omitting OIDC `nonce` | ID token can be spliced from another auth request | Per-request `nonce` verified in ID token |
| Wildcard redirect URIs | Code can be sent to attacker host/path | Exact registration and matching |
| Client secret embedded in app | Secret can be extracted from binary | Public client + PKCE |
| Trusting callback just because OS opened app | Callback could belong to wrong transaction or another app | Validate URI, `state`, expiry, and transaction |
| Accepting duplicate query parameters | Different parsers may select different values | Reject duplicate/ambiguous parameters |
| Using a global pending verifier | Concurrent logins/account switches mix transactions | Store keyed by transaction ID/`state` |
| Logging callback URLs or codes | Exposes authorization codes and metadata | Redaction and URL hygiene |
| Storing refresh tokens in plaintext | Backups/file extraction expose credentials | Keystore/Keychain and rotation |
| Deep link auto-executes actions | External links can trigger sensitive operations | Authorization and explicit confirmation |
| Misconfigured Universal/App Links | App misses links or domain trust is hijacked | Verify association, signing fingerprints, and domain |
| Relying on PKCE without `state` | Still exposed to login CSRF/response mix-up | Use PKCE, `state`, and `nonce` in their respective roles |
| Non-idempotent token exchange retry | Callback can create duplicate sessions/side effects | Transaction state machine and single-use code handling |

## 14. App redirect test matrix

| Scenario | Expected result |
| --- | --- |
| Normal sign-in via system browser | Callback reaches right app and right transaction |
| Callback with mismatched `state` | Rejected, code not exchanged |
| Callback with already-used `state` | Replay rejected |
| Callback for expired transaction | Rejected |
| Another app registers same custom scheme | Cannot exchange code without PKCE verifier |
| Authorization code intercepted at callback | Token endpoint rejects missing/wrong verifier |
| PKCE challenge uses `plain` when policy requires `S256` | Authorization server rejects |
| Redirect URI differs in path/host/port from registration | Authorization server or app rejects |
| Callback with duplicate `code`/`state` | Ambiguous response rejected |
| Callback from unexpected issuer/authorization server | Rejected by issuer/transaction binding |
| Wrong OIDC ID token `nonce` | Authentication result rejected |
| Custom scheme hijacked by rogue app | PKCE/`state` prevents completing transaction |
| Android App Links wrong fingerprint | Domain verification fails; association untrusted |
| iOS AASA missing app identifier/path | Universal Link not verified for route |
| App receives deep link to another tenant's resource | Backend authorization rejects |
| User cancels browser session | Transaction marked cancelled/expired |
| Two concurrent login transactions | Callback completes exact transaction matching `state` |
| Callback arrives after user switches account | Token not attached to another account/session |
| App killed and relaunched | Resume only unexpired, securely persisted transaction |
| Token exchange times out after code may be consumed | Retry/restart per protocol; no ambiguous session |
| Refresh token storage | Uses secure storage; absent from backups/logs outside policy |
| Logout | Session/tokens revoked or deleted per policy; old callback cannot re-login |
| Error callback from IdP | `state` verified; error text escaped |
| Callback URL sent to analytics | Test confirms code/verifier/tokens are omitted |
| Embedded WebView enabled for OAuth | Architecture/test policy detects and rejects |

### Practical scenario

An Android app uses the custom scheme `companyauth://callback`. It omits PKCE because the developer believes the scheme belongs exclusively to the company's app. It keeps a single global `pendingState` and `pendingVerifier`. A user taps login twice for two accounts. Another app on the device also registers that scheme and receives the first callback. The backend authorization server accepts a wildcard redirect URI for any path under the scheme.

**Task:** identify the flaws and redesign.

**Analysis guide:**

1. Custom schemes do not grant exclusive ownership; another app can receive callbacks.
2. Migrate to a claimed HTTPS App Link if domain control exists; otherwise use a reverse-domain private scheme and PKCE S256.
3. Authorization server must exact-match redirect URIs, enforce PKCE for public clients, and forbid wildcards.
4. Each login gets its own `state`, verifier, `nonce`, and transaction ID; persist securely with a TTL and single-use consumption.
5. Callbacks verify exact URI, single `state`/`code`, pending transaction, and expiry prior to token exchange.
6. Token endpoint verifies code, client, redirect URI, and verifier; app validates ID token `issuer`/`audience`/signature/`nonce`.
7. Never embed a client secret; never log code/`state`/verifier/tokens.
8. Cancel stale transactions on user cancel/account switch; prevent late callbacks from creating sessions after switching accounts.

## 15. Self-check questions

1. **What is an app redirect?** The mechanism by which the browser/IdP returns the user to a native app via a registered URI after an authentication or consent step.
2. **Why should native apps use an external user-agent?** It keeps the authentication page in a trusted browser/OS context, reduces app credential observation, and supports SSO.
3. **What risk do custom URI schemes carry?** Another app can register the same scheme and receive the authorization response.
4. **How do claimed HTTPS App Links/Universal Links help?** The OS verifies the domain-app relationship, reducing the risk of unrelated apps hijacking callbacks.
5. **What does PKCE protect?** An intercepted authorization code is insufficient to exchange for tokens if the attacker lacks `code_verifier`.
6. **How do `state` and `nonce` differ?** `state` binds the callback to the client transaction; OIDC `nonce` binds the ID token to the authentication request.
7. **Why must redirect URIs be exact-matched?** To prevent authorization codes from being sent to unintended hosts/paths.
8. **Should a client secret be stored in an APK/IPA?** No. Native apps are public clients; use PKCE and appropriate client controls.
9. **Does a verified deep link automatically grant permission to read a resource?** No. The backend must still verify user/session, tenant, and object authorization.
10. **Why does each login transaction need its own verifier?** To prevent one login's callback from using another login's `state`/verifier or session.

**Key takeaway:** App redirects form a sensitive authentication boundary across the browser, OS, and native app. Use an external user-agent, Authorization Code Flow with PKCE S256, exact-match redirect URIs, prefer claimed HTTPS App Links/Universal Links, and bind callbacks with per-transaction `state`/`nonce`. Treat every deep link as untrusted input, store verifiers/tokens in suitable secure storage, process callbacks once, and prevent other apps or stale callbacks from completing sign-in on a user's behalf.
