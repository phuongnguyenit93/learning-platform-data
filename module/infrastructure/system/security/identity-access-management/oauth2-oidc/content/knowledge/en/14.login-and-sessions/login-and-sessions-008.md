# Session Fixation, Login CSRF, and Transaction Binding

In OAuth 2.0 and OpenID Connect (OIDC), login typically spans multiple steps: the application constructs an authentication request, the browser redirects to the OpenID Provider (OP), the user authenticates, the OP sends a response to the callback, and the application verifies the result before creating a login session. Each step must be bound to the right browser, the right transaction, and the right subject. If an application skips this binding, an attacker can force a victim to log into the attacker's account or hijack an authenticated session.

Two risks must be distinguished:

- **Session fixation:** an attacker knows or controls a session identifier before the user logs in, then exploits the application keeping that same identifier after authentication.
- **Login CSRF:** an attacker forces a victim's browser to complete a login transaction initiated by the attacker, logging the victim into the attacker's account.

The core defense is binding the callback to the authentication transaction initiated by that exact browser, using `state`/PKCE/`nonce` in their proper roles, and replacing the session identifier after successful authentication. These controls work together while protecting distinct relationships.

## 1. What is session fixation?

Web applications commonly maintain sessions via a session identifier (session ID) stored in a cookie. A session ID is a bearer credential: whoever holds a valid value can be recognized by the server as the same session. If an application accepts a session ID known to an attacker beforehand and retains it after login, the attacker can reuse that ID to access the authenticated session.

A simple scenario:

1. The attacker obtains or knows an unauthenticated session ID.
2. The attacker tricks the victim's browser into using that session ID, for example via weak cookie configuration, overly broad cookie domain, URL session identifiers, or another application vulnerability.
3. The victim opens the application and logs in successfully.
4. The application keeps the old session ID and merely attaches an "authenticated" flag to the session.
5. The attacker sends the known session ID again and is recognized as the victim's authenticated session.

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim browser
    participant APP as Application
    A->>APP: Obtain/know session ID S
    A->>V: Force browser to use cookie S
    V->>APP: Log in with cookie S
    APP->>APP: Auth succeeds yet keeps S
    APP-->>V: Logged-in session still using S
    A->>APP: Replay cookie S
    APP-->>A: Mistakenly grants authenticated session
~~~

The key prerequisite for session fixation is that the session ID can be preset or known beforehand and the application fails to replace it upon privilege elevation. Simply setting a short session lifetime or using HTTPS does not fix keeping the same session identifier.

## 2. Preventing session fixation

After successful authentication, the application must **rotate the session ID**: generate a fresh, random session ID that cannot be derived from the old ID; invalidate the old ID; and migrate only truly necessary pre-login data to the new session using an allow-list.

Recommended workflow:

1. Validate the callback and verify the OIDC result succeeds.
2. Extract pre-login data to preserve, such as language preference or an anonymous cart, after verifying it contains no permissions or self-asserted client data that could elevate privileges.
3. Generate a new session ID using a secure random source.
4. Create the authenticated session under the new ID and bind it to the right subject.
5. Invalidate the pre-login session or old ID in the server-side session store.
6. Send the new cookie to the browser; expire the old cookie per application mechanism.
7. Ensure the old session ID can no longer access the authenticated session.

Rotate the session ID after login, after switching accounts, after step-up authentication, or whenever session privileges increase significantly. Rotation must not break in-progress transaction correlation: the application should locate and consume the transaction record before replacing the session, or safely carry over only minimal transaction metadata to the new session.

When using a distributed session store, consuming the old session and creating the new session must be atomic or designed so there is no window where both IDs work. Never merely swap the browser cookie while leaving the old session ID valid on the backend.

## 3. What is login CSRF?

Login CSRF occurs when an attacker forces a victim's browser to log into the attacker's account at the RP application. This is an authentication-transaction binding flaw, distinct from post-login CSRF which tricks an already authenticated user into performing unwanted actions.

Example:

1. The attacker opens the RP application and initiates login via the OP using the attacker's own account.
2. The attacker captures a valid authorization response belonging to that transaction.
3. The attacker causes the victim's browser to visit the RP's callback with the authorization code or response from the attacker's transaction.
4. If the RP fails to verify that the response belongs to a transaction initiated in the victim's browser, the RP may create a session for the attacker's account inside the victim's browser.
5. Believing they are in their own account, the victim might enter personal data, upload documents, or link payment methods into the attacker-controlled account.
6. The attacker logs into their account and accesses the data added by the victim.

This is why a validly signed OIDC response alone is insufficient. An ID token can be completely valid for the attacker's account yet not belong to any login transaction initiated by the victim's browser.

## 4. Binding the callback to the right authentication transaction

Each login attempt needs its own transaction record. When starting the flow, the client generates random values and stores them bound to the initiating session/browser. Upon callback, the client must locate the matching transaction, verify the binding values, and consume the transaction only once.

A transaction record may include:

| Field | Role |
|---|---|
| Transaction ID | Internal identifier for the pending login attempt. |
| State (or hash of state) | Looks up and verifies the callback belongs to the initiated transaction. |
| Browser/session binding | Binds the transaction to the pre-login browser session. |
| PKCE code_verifier | Short-lived secret used when exchanging the authorization code. |
| OIDC nonce | Value that must match the `nonce` claim in the ID token if `nonce` was sent. |
| Expected issuer | The OP to which the client redirected the user. |
| Client ID and redirect URI | Registered client and callback context. |
| Created time and expiry | Time window for accepting the response. |
| Response mode | How callback receives parameters, e.g., query or form_post. |
| Status | States such as pending, processing, consumed, or expired. |

Transaction records must be stored where appropriate for the client type. Web backends typically store them in a server-side store tied to a pre-login session cookie. SPA/native clients must maintain per-transaction data and protect the verifier from exposure. Never use a single global variable like `current_state` or `current_verifier` across all tabs and login attempts.

## 5. Roles of `state`, PKCE, and `nonce`

Three mechanisms frequently appear together in OIDC Authorization Code Flow, yet they are not interchangeable:

| Mechanism | Where sent? | Verifying party | Relationship protected |
|---|---|---|---|
| `state` | Authorization request; OP returns it in the callback. | Client. | Callback belongs to the client-initiated transaction; helps defend against CSRF and response injection. |
| PKCE challenge/verifier | Challenge in authorization request; verifier in token request. | Authorization Server. | Authorization code can only be exchanged by the holder of the transaction's verifier. |
| `nonce` | Authentication request; OP echoes it into the ID token `nonce` claim. | OIDC client. | ID token belongs to the specific authentication request; mitigates replay or ID token swapping. |

### State

The client generates a fresh `state` via CSPRNG for every authorization request. The value must be unpredictable, single-use, and bound to the browser session/transaction that initiated login. When the callback arrives, the client compares the received `state` against the pending transaction. Missing, mismatched, expired, or already-used `state` must cause the callback to be rejected.

`state` should be an opaque value or a random handle pointing to server-side stored data. Never embed arbitrary URLs, personal data, or access permissions inside `state` and trust them again on callback. If post-login redirection is needed, store a validated internal path inside the transaction record.

`state` enables callback correlation and defends against login CSRF. However, `state` is only effective when bound to the right session/browser and checked before processing codes or errors. A random `state` shared across users or not persisted per transaction fails to protect the callback.

### PKCE

The client generates a new `code_verifier` per transaction, computes `code_challenge` using S256, and sends the challenge in the authorization request. Upon receiving the code, the client sends the verifier in the token request. The Authorization Server exchanges the code only if the verifier hashes to the challenge bound to that code.

PKCE mitigates code interception and code injection. When the Authorization Server enforces PKCE and the client binds the challenge properly to the transaction, PKCE also provides CSRF protection per OAuth Security BCP guidance. Even so, `state` remains valuable for correlating callbacks to transactions, handling authorization error responses, and preserving navigation context. Clients must follow the profile and ensure PKCE is enforced rather than silently skipped or downgraded.

### Nonce

In OIDC, the client can send `nonce` and the OP embeds the matching value in the ID token. The client must verify the signature, issuer, audience, expiration, and match `nonce` against the stored transaction if `nonce` was sent. `nonce` does not replace `state` because it is checked inside the ID token after receiving the token response; `state` locates and validates the callback immediately at the redirect boundary.

## 6. Secure callback flow

An Authorization Code Flow with PKCE can be structured as follows:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    RP->>RP: Create transaction, state, nonce, and PKCE verifier
    RP-->>B: Pre-login session cookie + redirect to OP
    B->>OP: Authorization request + state, nonce, S256 challenge
    OP->>OP: Authenticate user
    OP-->>B: Redirect callback + code + state
    B->>RP: Callback with session cookie
    RP->>RP: Locate transaction and check state, issuer, expiry
    RP->>OP: Token request + code + code_verifier
    OP->>OP: Verify PKCE and authorization code
    OP-->>RP: ID token and access token
    RP->>RP: Verify ID token, nonce, and claims
    RP->>RP: Consume transaction; rotate session ID
    RP-->>B: New authenticated session cookie
~~~

Callback validation sequence:

1. Accept callbacks only at the exact registered redirect URI.
2. Locate the pending transaction in the matching browser session or transaction store.
3. Verify exact `state` match, and confirm the transaction is neither expired nor already consumed.
4. Check the response issuer if the `iss` parameter or profile issuer binding is used; reject responses from unexpected OPs.
5. If the response contains an error, still verify `state` and the transaction before displaying or handling the error.
6. If an authorization code is present, exchange it with the redirect URI and `code_verifier` stored for that exact transaction.
7. Verify the ID token: signature, issuer, audience, expiration, and `nonce` if sent.
8. Atomically mark the transaction consumed; prevent replayed callbacks from reusing the transaction.
9. Rotate the session ID, create the new authenticated session, and clean up temporary transaction data.

Never create a login session solely because a callback contains a code or ID token. Complete all transaction-scoped checks and verifications first.

## 7. Handling multiple tabs and concurrent logins

Users can open multiple tabs, sign into multiple accounts, or restart a flow while another tab is waiting on the OP. Each flow must have its own transaction record with distinct `state`, `nonce`, verifier, issuer, and expiration.

Example:

| Transaction | State | Nonce | PKCE verifier | Status |
|---|---|---|---|---|
| Tab A | state-A | nonce-A | verifier-A | pending |
| Tab B | state-B | nonce-B | verifier-B | pending |

If Tab B's callback returns first, the client must consume transaction B specifically. Tab A's later callback must still find transaction A. Never use a single `current_state` variable overwritten when Tab B starts logging in; doing so can cross-wire codes with verifiers or cause the client to accept the wrong response.

The transaction store should support atomic single-consume operations. Two concurrent callbacks carrying the same `state` must never both succeed. Expired transactions must be rejected even if the authorization code is still valid at the OP.

If the application supports switching among multiple OPs, store `expected_issuer` in the transaction and verify the response issuer. This is part of preventing authorization server mix-up. Never choose the issuer based solely on unverified callback data.

## 8. Session cookies and browser binding

For web apps with backends, a session cookie is typically how the browser binds to the transaction record and application session. Cookies must be tightly configured:

- **Secure:** send only over HTTPS.
- **HttpOnly:** JavaScript cannot directly read the cookie; this reduces cookie theft via certain XSS vectors, though it does not stop malicious scripts from performing actions on the user's behalf.
- **SameSite:** choose Lax, Strict, or None depending on response mode and navigation flow. Lax generally fits top-level GET callbacks; `form_post` is a cross-site POST and may not carry Lax cookies. If None is required, the cookie must have Secure and the application must still verify state/transaction.
- **Host-only and narrow Path:** avoid sharing session cookies across unnecessary subdomains; consider the `__Host-` prefix where appropriate.
- **Never put session IDs in URLs:** URLs can leak into browser history, logs, Referer headers, and observability systems.

`SameSite` is a cookie defense layer, not a substitute for `state` or CSRF tokens on post-login state-changing operations. Cookie configuration must be tested against the OP's actual response mode, especially when using `form_post`.

For SPAs, BFF session cookies can avoid keeping access/refresh tokens in JavaScript. If an SPA handles callbacks directly, `state`, `nonce`, and verifier must be stored per transaction and protected from XSS. For mobile/desktop apps, transaction binding must tie to the system browser invocation and matching callback URI; never use one global value for every login.

## 9. Login CSRF vs. post-login CSRF

These two attack classes have different objectives:

| Criterion | Login CSRF | Post-login CSRF |
|---|---|---|
| Timing | During login session establishment. | After the victim already holds a login session. |
| Goal | Force the victim to log into an attacker-controlled account. | Cause the victim's browser to send unwanted actions using their active session. |
| Example | Callback containing a code from an attacker-initiated transaction. | Malicious site triggers an email change or money transfer request. |
| Primary control | Transaction correlation via flow-scoped `state`/PKCE/`nonce`; callback and issuer checks. | CSRF tokens, SameSite cookies, Origin/Referer validation, and re-confirmation for sensitive actions. |

`state` in OAuth/OIDC protects the authorization response transaction. Once the session is created, the application must still protect state-changing endpoints with appropriate CSRF mechanisms. Never assume verifying `state` at the callback protects all subsequent forms or APIs in the session.

## 10. Common implementation mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Keeping the same session ID after login | Attackers can use a pre-known ID to access the authenticated session. | Rotate ID after authentication and invalidate old ID server-side. |
| Accepting callbacks without valid `state` or transaction | Vulnerable to login CSRF or response injection. | Generate fresh `state`, bind to browser transaction, and validate before processing. |
| Using one shared `state`/verifier/`nonce` across all tabs | Callbacks can be cross-wired across transactions. | Persist per-transaction records, single-use, with expiration. |
| Checking only the ID token signature | A valid token for another account can still be attached to the current session. | Verify transaction, `state`, issuer, and `nonce` per request. |
| Omitting or bypassing PKCE | Authorization codes can be intercepted or injected into another transaction. | Use PKCE S256, store verifier per transaction, and require AS enforcement. |
| Trusting issuer from unverified callback data | Vulnerable to authorization server mix-up. | Store `expected_issuer` in the transaction and verify response issuer. |
| Accepting duplicate/replayed callbacks | One response could create multiple sessions or replay transactions. | Consume transactions atomically and reject already-used states. |
| Using URLs to store session IDs or sensitive state | Values leak via history, logs, or Referer headers. | Use secure cookies and transaction stores; make `state` a random handle. |
| Relying on `SameSite` as the sole defense | Callbacks or app actions remain vulnerable under other configurations. | Combine `state`, PKCE, CSRF tokens, and origin checks per context. |
| Allowing untrusted subdomains to set session cookies | Enables cookie tossing or session fixation. | Use host-only cookies, narrow domains, and strict cookie attributes. |

## 11. Pseudocode example for transaction correlation

The example below illustrates conceptual logic; adapt it to your client type, response mode, and protocol library:

~~~text
start_login(browser_session):
    tx = {
        state: random_value_from_CSPRNG(),
        nonce: random_value_from_CSPRNG(),
        code_verifier: random_value_from_CSPRNG(),
        expected_issuer: configured_issuer,
        redirect_uri: registered_redirect_uri,
        expires_at: now + short_transaction_lifetime,
        status: "pending"
    }
    tx.code_challenge = BASE64URL_NOPAD(SHA256(tx.code_verifier))
    transaction_store.save(
        browser_session_binding = browser_session.id,
        transaction = tx
    )
    redirect_to_authorization_endpoint(tx)

handle_callback(browser_session, response):
    tx = transaction_store.find_by_state_and_browser(
        response.state,
        browser_session
    )
    if tx is missing or tx.status != "pending" or tx.is_expired():
        reject_callback()
    if issuer_parameter_is_used and response.issuer != tx.expected_issuer:
        reject_callback()
    atomically_mark_processing(tx)
    tokens = exchange_code(response.code, tx.code_verifier, tx.redirect_uri)
    verify_id_token_signature_issuer_audience_time(tokens.id_token)
    verify_nonce(tokens.id_token, tx.nonce)
    atomically_consume(tx)
    rotate_session_identifier()
    create_authenticated_session(tokens.subject)
~~~

The pseudocode highlights critical checkpoints. Real implementations must also handle error responses, issuer parameters per OP support, client authentication for confidential clients, token endpoint errors, timeouts, and transactions stuck in `processing` if interrupted mid-flight. Never mark a transaction successful before ID token verification completes.

## 12. Security testing

Test the following cases before putting the login flow into production:

- Pre-login session ID changes after successful login; the old ID no longer grants access.
- Session cookie cannot be set from untrusted subdomains and never appears in URLs.
- Callbacks with missing `state`, wrong `state`, expired `state`, or reused `state` are rejected.
- An authorization response initiated by another browser cannot create a session in the current browser.
- Wrong or missing PKCE verifier is rejected by the OP; the client never downgrades to `plain` or omits PKCE.
- An ID token with a wrong `nonce` or from another transaction is rejected.
- Callbacks from an unexpected issuer are rejected.
- Two concurrent login tabs each complete properly with their own transactions.
- Two concurrent callbacks for the same `state` allow only one callback to consume the transaction.
- Error callbacks like `access_denied` still require matching `state`/transaction before processing.
- Cookie `SameSite` behaves properly with query GET and `form_post` per configured response mode.
- Application CSRF tokens continue protecting state-changing actions after login.

When inspecting logs, record only internal transaction IDs, timestamps, configured issuer, and validation outcomes. Never log authorization codes, access tokens, refresh tokens, ID tokens, PKCE verifiers, or full session IDs.

## 13. Principles to remember

1. Session fixation occurs when an application retains an attacker-known session ID across authentication or privilege elevation.
2. Rotate the session ID after login and privilege changes; invalidate the old ID server-side.
3. Login CSRF forces a victim into the attacker's account using an authorization response initiated by the attacker.
4. Every login attempt requires a separate transaction record bound to browser session, issuer, redirect URI, and expiration.
5. `state` binds the callback to the transaction; PKCE binds the authorization code to the verifier; `nonce` binds the ID token to the authentication request.
6. Check `state` before processing codes or errors; consume transactions once and prevent callback replay.
7. Verify issuer and `nonce` per OIDC; a valid signature does not prove a token belongs to the current browser's transaction.
8. `Secure`, `HttpOnly`, `SameSite`, and host-only cookies help protect sessions but do not replace transaction correlation or CSRF protection.
9. Handle multiple tabs via separate transactions, never global `state`/verifier/`nonce` values.
10. After a valid callback, create a new session with a fresh session ID before granting access to authenticated resources.

A secure OIDC flow must prove three things: the callback belongs to a transaction started by that browser, the authorization code is exchanged using that exact transaction's verifier, and the post-authentication application session uses a newly minted session ID. When these bindings are explicitly verified, applications dramatically reduce the risk of login CSRF, response injection, and session fixation.
