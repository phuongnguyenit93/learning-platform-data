# Session Termination: Safely Ending Login Sessions in OAuth 2.0/OIDC

A user opens a financial management app on a shared computer, logs in via **OpenID Connect (OIDC)**, views some invoices, and then selects **"Log out"**. The web page displays "Logged out", yet an old tab can still call APIs, a WebSocket connection still receives data, and when the user clicks "Log in" again, the OpenID Provider (OP) lets them into the app without entering a password. Is this a security bug?

The answer depends on **which session actually terminated**. A logout action might only delete the **Relying Party (RP)** cookie, might ask the OP to end the **Single Sign-On (SSO) session**, might send notifications to other applications, and might—or might not—**revoke refresh tokens, access tokens, or grants**. Without clearly defining those boundaries, a "Log out" button easily creates a false sense of security.

**Session termination** is the process of **ceasing to accept an authentication or application session** and cleaning up associated state within a defined scope. In an OAuth 2.0/OIDC system, it requires coordination across the **browser, RP/BFF, OP/authorization server (AS), resource server (RS), token store, and long-lived sessions**.

This lesson belongs to the **Logout** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content connects directly to trust models, JWTs and opaque tokens, access tokens and refresh tokens, OAuth 2.0/OIDC, `iss`/`aud`/`exp`/`scope` validation, storage, revocation, and defense against stolen or replayed tokens.

> **Principle:** clearing the UI or cookies **does not automatically** revoke every token. Logging out of an RP **does not mean** logging out of the OP; logging out of the OP **does not guarantee** every RP has received the notification. Each scope must have its own **termination mechanism and verification evidence**.

## 1. Multi-layer model: which "session" exists?

In an OIDC Authorization Code + PKCE flow, the following can exist simultaneously:

| Layer | Who holds/directly checks it? | Example | What needs to happen on logout? |
| --- | --- | --- | --- |
| **RP browser session** | RP/BFF and browser | Cookie `__Host-rp-session` containing session ID | Invalidate server session, expire cookie with matching attributes |
| **OP SSO session** | OP and browser | OP cookie at `login.example.test` | Use OP logout protocol if ending SSO is desired |
| **Client-local UI state** | SPA/native app | User profile and in-memory auth state | Clear sensitive data, stop API calls, update UI navigation |
| **Access token** | Client stores, RS checks | JWT or opaque token calling `orders-api` | Expire or revoke/denylist/introspect per policy |
| **Refresh token** | Client/BFF stores, AS checks | Token family minting new access tokens | Revoke and clear token storage per logout scope |
| **OAuth grant/consent** | Managed by AS | Client permission to read user's calendar | Only revoke if logout contract demands it; this is a separate decision |
| **Long-lived connection** | RS/gateway/client | WebSocket, SSE, gRPC stream | Terminate or re-authorize when the session is revoked |
| **Other RPs using the same OP** | Each RP | Mail, Calendar, Admin Portal | Receive front-/back-channel logout if implemented; does not happen automatically |

**A session ID and a token are not the same thing.** An RP's session cookie may simply be an opaque handle; a JWT token has claims and a signature, and many tokens do not carry `sid`. On logout, you must know which party uses which artifact to grant access.

### 1.1. Three commonly confused scopes

1. **Local logout:** ends the session of **one application/RP**. The OP SSO cookie may remain.
2. **Single Logout (SLO):** coordinates ending the OP session and notifying related RPs, depending on protocol/capabilities. Not every RP can receive or process it.
3. **Logout all devices / revoke sessions:** terminates multiple sessions/token families of a user based on defined criteria, including on other devices if the backend can enforce it.

**Logout all devices must not be assumed solely from calling the OP `end_session_endpoint` once.** It requires state management and token/session mapping by user/issuer/client, proper authorization, and clear propagation times.

### 1.2. Trust boundary illustration

```mermaid
flowchart LR
    B["Browser / Native Client"] --> RP["RP / BFF<br/>Local Session Store"]
    B --> OP["OpenID Provider<br/>SSO Session"]
    RP --> AS["AS / Token Endpoint<br/>Refresh Grant"]
    RP --> RS["Resource Server<br/>Access Token Validation"]
    OP -. "Logout protocol" .-> RP
    AS -. "Revocation / introspection" .-> RS
    RP -. "Session invalidate / event" .-> RS
```

Dashed lines represent **architecture-dependent notifications/options**, meaning a logout action does not automatically propagate everywhere. An RS must never trust an `X-Logged-Out: true` header sent by an Internet client; it needs session/token state and verified evidence.

## 2. Session termination vs. access-token/refresh-token revocation

### 2.1. RP session

For a web app using server-side sessions, a cookie may hold an opaque value:

```http
Set-Cookie: __Host-rp-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The RP looks up the session ID in server/Redis/DB to determine the authenticated subject. For logout to take effect **on the server**, mark the session **invalid/revoked** or delete the record so every instance rejects that ID. Deleting the cookie in the browser only stops the current browser from sending the cookie; a copy of the session ID stolen earlier can still be used if the server fails to invalidate it.

### 2.2. Access token

Access tokens are used at the **resource server**, and do not necessarily pass through the RP session store. After local logout:

- **JWT access tokens** can still be verified offline by the RS until `exp` if the RS has no denylist/online session check.
- **Opaque access tokens** can be marked inactive by the AS; the RS observes this via introspection and cache freshness.
- **Sender-constrained access tokens** (DPoP/mTLS) also require proof, though a compromised private key remains a risk.
- A token stolen before logout does not lose its validity simply because the browser was redirected to the login page.

**Do not say "logging out revoked all access tokens" if the RS only checks JWT signature and `exp`.** Near-real-time revocation requires online state/denylist/session version mechanisms or an appropriately bounded TTL.

### 2.3. Refresh token

Refresh tokens are used with the AS to obtain new access tokens within a grant's scope. Logout design should decide:

- Should the **currently used refresh token** be revoked?
- Should the **entire token family** involved in rotation be revoked?
- Should **all tokens for this client on this device** or **all devices** be revoked?
- If revocation fails due to an AS outage, how will the server handle it?
- When a token is replayed, does the AS have reuse detection to invalidate the family?

**Deleting the refresh token in the browser/BFF does not replace revocation at the AS.** If an attacker already holds a copy of the refresh token and the AS still accepts it, the attacker can mint more access tokens.

### 2.4. Consent/grant

A user clicking "Log out" normally does not intend to **revoke consent** granted to the application. In some products, "Disconnect app", "Revoke data access", and "Log out" are three separate actions. If a product wants logout to also revoke grants, it must communicate, implement, and test that explicitly; do not unexpectedly wipe consent globally.

### 2.5. Comparison table

| Action | RP session | OP SSO | Issued access token | Refresh token | Consent |
| --- | --- | --- | --- | --- | --- |
| Clear UI state | May look like logout | Unchanged | Unchanged | Unchanged at AS | Unchanged |
| Delete RP cookie, server not invalidated | Browser stops sending cookie | Unchanged | Unchanged | Unchanged at AS | Unchanged |
| Invalidate RP session server-side | RP must reject that session | Not by default | May still be valid | Policy-dependent | Not by default |
| RP-Initiated Logout to OP | RP must self-invalidate; OP may log out SSO | Yes if OP succeeds | Revocation not guaranteed | Revocation not guaranteed | Not automatic |
| RFC 7009 token revocation | Does not delete RP session | Does not delete OP session | Depends on token type and AS/RS policy | Can block refresh | May not remove grant |
| Revoke all user sessions | Per RP administration | Per OP authority | Only if token/RS policy supports | Per family/grant scope | Product-dependent |

**Conclusion:** logout is **a multi-step workflow**, not a single HTTP redirect.

## 3. Local logout at RP/BFF: safe sequence

For a web app with server-side sessions, the workflow should:

1. Accept the logout request from an **active authenticated session**, checking CSRF/Origin per framework.
2. Identify the exact **session to terminate**, user, issuer, RP client ID, device, and associated token handles.
3. Mark the server session **revoked/invalid** consistently across all instances; prevent session ID reuse.
4. Clear SecurityContext/request context, sensitive data caches, and tokens stored under **session scope**.
5. Revoke the refresh token/token family at the AS per policy; treat failures as **requiring follow-up**, never claiming revocation succeeded without a result.
6. Delete cookies via `Set-Cookie` using the exact **name, path, domain** set originally; clear related CSRF/session state by design.
7. Close long-lived connections and emit invalidation events to dependent services if they rely on session state.
8. Return a non-cached logged-out page and, **if the user requested SSO logout**, initiate RP-Initiated Logout to the OP.

### 3.1. Logout at the RP should use POST

Request example:

```http
POST /logout HTTP/1.1
Host: app.example.test
Cookie: __Host-rp-session=<opaque-session-id>
Content-Type: application/x-www-form-urlencoded
Origin: https://app.example.test

csrf_token=<session-bound-csrf-token>
```

**State-changing** logout should use POST + CSRF protection rather than an arbitrary GET triggered by an image, link, or external page. Logout CSRF does not directly grant privileges, but it can force users out, shift login flows, cause session confusion, or disrupt ongoing tasks. `SameSite` reduces some risk but **does not replace** CSRF token/Origin validation.

**Distinction:** OIDC RP-Initiated Logout may use a **top-level browser GET** to the OP logout endpoint per the protocol. The fact that the OP supports GET does not mean **RP local `GET /logout`** should destroy sessions without protection.

### 3.2. Invalidate server-side before deleting cookie

```http
HTTP/1.1 303 See Other
Location: /signed-out
Set-Cookie: __Host-rp-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

`__Host-` cookies require `Secure`, `Path=/`, and **no `Domain`**. If the original session cookie had a different name, `Path`, or `Domain`, you must delete **that exact cookie** (multiple legacy paths may be needed during config migrations). `HttpOnly` does not stop the server from sending `Set-Cookie` to delete it.

**Do not simply redirect to `/login` and hope the session disappears.** If the server session remains active, the browser or an attacker can reuse the old session ID. Setting cookie max-age to 0 only clears a copy in the browser; it does not invalidate the DB/Redis session.

### 3.3. Watch out for caches and the Back button

After logout, the browser might still display private HTML from the **back-forward cache** or HTTP cache in certain cases, even though subsequent API requests return 401. Apply:

- `Cache-Control: no-store` for pages/resources containing sensitive data where appropriate.
- Never embed sensitive tokens in HTML, query strings, browser history, or third-party analytics.
- On `pageshow` if needed by the app, recheck the session before showing private data while handling browser bfcache behavior.
- Never use frontend element hiding as enforcement; the backend must reject old sessions.

A cached page re-rendering does not mean tokens are still valid; however, **sensitive data remaining visible** is still a confidentiality issue to control.

## 4. Java pseudocode: invalidating session, deleting cookie, and cleaning tokens

The code below is **Java-like pseudocode**, not a copy-pasteable Spring Security implementation. `SessionRepository`, `RefreshTokenManager`, and `SessionEventBus` are application abstractions.

```java
LogoutResult logoutCurrentSession(
    AuthenticatedHttpRequest request,
    HttpServletResponse response
) {
    csrfPolicy.requireValidLogoutPost(request);
    BrowserSession current = sessions.requireCurrent(request);

    // 1. Prevent reuse of session ID cluster-wide.
    sessions.invalidateAtomically(current.id(), clock.instant());

    // 2. Clear context in request and local server session.
    request.invalidateServletSessionIfPresent();
    SecurityContextHolder.clearContext();

    // 3. Do not delete tokens of other accounts or other devices.
    TokenHandles owned = tokenStore.takeByRpSessionId(current.id());
    refreshTokenManager.requestRevocation(
        current.issuer(), current.clientId(), owned.refreshTokenHandles()
    );

    // 4. Update dependent systems (WebSocket, session cache).
    eventBus.publishSessionRevoked(current.id(), current.subject());

    // 5. Delete cookie using the exact name/path/domain set originally.
    response.addHeader("Set-Cookie",
        "__Host-rp-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax");
    response.setHeader("Cache-Control", "no-store");
    return LogoutResult.localCompleted();
}
```

**Production clarifications:**

- `invalidateAtomically` must ensure every new request using the old session ID is rejected. If the session store lacks transactions, design appropriate revocation/version state and propagation.
- `takeByRpSessionId` avoids deleting tokens belonging to **other users** or the same user on **other devices**, unless an authorized "logout all devices" was requested.
- `request.invalidateServletSessionIfPresent()` merely represents invalidating the container session; use the actual framework API in practice.
- `SecurityContextHolder.clearContext()` only clears the current thread's context; it **does not replace** invalidating the server/Redis session or revoking tokens.
- `refreshTokenManager.requestRevocation` can fail during an AS outage; secure auditing/retry is needed, and never claim remote revocation completed without confirmation.
- Tokens/secrets must not be placed into event payloads or logs; use internal session IDs/opaque references over protected channels.

### 4.1. Create a new session on next login

After a subsequent successful login, the RP should **rotate the session ID** or create a new session to prevent **session fixation**. Never reuse a revoked ID even if the user logs back into the same account seconds later. New tokens, new state/nonce/PKCE transactions, and new CSRF state must bind to the new login session.

## 5. Why local logout does not equal OIDC SSO logout

Suppose:

```text
Browser:
  app.example.test       -> RP cookie A
  mail.example.test      -> RP cookie B
  login.example.test     -> OP SSO cookie S
```

User logs out at `app.example.test`:

- RP A invalidates session A.
- Browser deletes cookie A.
- RP B and OP may still retain cookies B and S.
- User reopens RP A and selects login: OP sees SSO cookie S and **can reauthenticate immediately** via the authorization code flow without asking for a password.

This may be valid **local logout** behavior, but inappropriate if the product button promises "log out of all applications". Clarify the UX scope and implement OP/cross-RP logout protocols properly.

### 5.1. Which operation is the user choosing?

| Suggested display label | Scope that can be promised | Scope not to promise unless supported |
| --- | --- | --- |
| "Log out of this application" | Invalidate local RP session and clear session-scoped credentials | OP SSO, other RPs, and all access tokens |
| "Log out of SSO account" | RP local logout + request OP to end SSO per protocol | All RPs logged out without full SLO |
| "Log out of all devices" | Revoke all sessions/token families within defined administrative scope | Offline devices / JWT RS without revocation |
| "Disconnect application" | Revoke delegated grants/refresh tokens per policy | Deleting full OP SSO or other app sessions |

**Do not collapse all four actions into a single `loggedOut=true` boolean.** For each action, the backend must know what to invalidate, whom to notify, and what may only complete via eventual consistency.

## 6. OIDC RP-Initiated Logout: RP asks OP to end the session

**OpenID Connect RP-Initiated Logout 1.0** allows an RP to direct the user agent to the **OP logout endpoint**, commonly published via discovery metadata `end_session_endpoint`.

### 6.1. Overall flow

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider

    U->>RP: POST /logout + valid CSRF
    RP->>RP: Invalidate RP session, keep minimal logout transaction
    RP-->>B: Top-level redirect to OP end_session_endpoint
    B->>OP: id_token_hint + post_logout_redirect_uri + state
    OP->>OP: Validate request, end SSO per policy
    OP-->>B: Redirect to registered URI if permitted
    B->>RP: GET /signed-out?state=<original>
    RP->>RP: Correlate logout state, do not auto re-login
    RP-->>U: Signed-out page
```

### 6.2. Common parameters

| Parameter | Meaning | Security requirement |
| --- | --- | --- |
| `id_token_hint` | ID token previously issued by OP to hint which RP/user session to log out | Taken from verified session; do not let attacker pick arbitrary token |
| `post_logout_redirect_uri` | URI the browser may be redirected to by the OP after logout | **Must be accepted/registered at OP**; no open redirect |
| `state` | Value used by RP to link the logout response to the initiated request | Random, short-lived, one-time; not an access token |
| `logout_hint` | Hint about user/session supported by OP per profile | Not self-sufficient proof to log out |
| `client_id` | Identifies RP when needed, e.g., when omitting ID token hint per contract | Public identifier, not a secret |
| `ui_locales` | OP UI language preference | Unrelated to authorization decisions |

**`id_token_hint` is recommended in many cases, though not every OP requires the exact same parameter set.** The OP may verify additional conditions or ask the user for confirmation; the RP must read the contract/metadata and avoid claiming OP logout succeeded solely because the browser was redirected.

### 6.3. Illustrative HTTP redirect

```http
HTTP/1.1 302 Found
Location: https://login.example.test/logout?id_token_hint=<prior-id-token>&post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Fsigned-out&state=<random-logout-state>
Cache-Control: no-store
```

The URL is shortened for educational purposes. In real implementations, if `id_token_hint` is sent over the front-channel, account for its appearance in history/logs/referrers and apply exposure-reduction policies. The OP logout endpoint must come from **trusted metadata/registration**, never built from an unverified `iss` or browser-supplied query parameter.

### 6.4. Never take `post_logout_redirect_uri` from an unrestricted query

**Wrong:**

```java
// WRONG: caller decides redirect destination after logout.
String destination = request.query("next");
redirect(opLogout + "?post_logout_redirect_uri=" + destination);
```

Attackers can send users to phishing sites after logout. Better: the RP uses a registered/allowlisted URI, and the OP checks the URI against registration/profile. At the RP, after the callback, do not perform a second open redirect to an untrusted URL either.

### 6.5. Top-level browser redirect is necessary when OP uses cookies

A server-to-server HTTP request from the RP to the OP `end_session_endpoint` **does not carry the browser's OP cookies**; it does not log out the user's browser SSO. If the product needs to end the OP session via the browser, it must navigate the user agent per the OP protocol. Even a browser redirect might not finish if the user closes the tab, blocks navigation, or the OP requires confirmation.

**Do not try to force-delete OP cookies via RP JavaScript.** OP cookies belong to another origin and cannot be deleted by the RP under the same-origin model.

## 7. Logout transaction must outlive the destroyed RP session

A subtle bug: the RP invalidates the session and then intends to check the logout callback `state`, yet **state was stored only inside the just-deleted session**.

Solution:

1. Before invalidating the local session, create a **short-lived logout transaction** containing RP/client, issuer, expected redirect, and random state.
2. Store the transaction in a server store separate from the destroyed session, with an appropriate TTL and binding; do not store raw access tokens.
3. Invalidate the local session.
4. Redirect the browser to the OP logout endpoint with `state`.
5. Upon returning to `post_logout_redirect_uri`, verify state/transaction once, then display the completion page.

`state` from RP-Initiated Logout **is not the `state` of a new OIDC Authentication Request**. Never use the logout callback to create a login session.

### 7.1. Java pseudocode: preparing OP logout

```java
URI beginRpInitiatedLogout(
    AuthenticatedHttpRequest request,
    HttpServletResponse response
) {
    csrfPolicy.requireValidLogoutPost(request);
    BrowserSession session = rpSessions.requireCurrent(request);

    TrustedOidcProvider provider =
        providers.requireConfiguredIssuer(session.issuer());
    URI registeredReturnUri =
        registrations.requirePostLogoutRedirectUri(
            session.clientId(), "https://app.example.test/signed-out"
        );

    String state = secureRandom.urlSafeRandom(32);
    logoutTransactions.saveWithShortTtl(
        hash(state), session.issuer(), session.clientId(),
        registeredReturnUri, session.browserBinding()
    );
    Optional<String> idTokenHint =
        verifiedIdTokenStorage.takeHintIfAllowed(session.id());

    rpSessions.invalidateEverywhere(session.id());
    tokenCleanup.revokeOrSchedule(session.tokenHandles());
    response.addHeader("Set-Cookie",
        "__Host-rp-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax");

    return oidcLogoutUrlBuilder.fromTrusted(
        provider.endSessionEndpoint()
    ).idTokenHint(idTokenHint)
     .postLogoutRedirectUri(registeredReturnUri)
     .state(state)
     .buildEncoded();
}
```

Pseudocode does not replace an OIDC library. In practice, decide the policy on **whether/how to send `id_token_hint`**, protected storage, session cookies, OP semantics, handling OP timeouts/cancellations, and keeping URIs out of logs. **Never send refresh/access tokens as `id_token_hint`**; it has a distinct OIDC purpose.

### 7.2. Logout callback must not perform automatic login

```java
LogoutPage postLogoutCallback(LogoutCallback callback) {
    logoutTransactions.requireAndConsumeOnce(
        hash(callback.requireSingle("state")),
        callback.browserBinding()
    );
    // Never create a new SecurityContext here.
    return LogoutPage.signedOutWithNoStore();
}
```

If the OP does not redirect back or omits state per profile, local logout has already taken effect; UX should show the status accurately and allow **controlled** OP logout retry without restoring the old session.

## 8. Front-Channel Logout: OP notifies via browser

**OpenID Connect Front-Channel Logout 1.0** allows the OP, when a user logs out, to instruct the browser to load registered **front-channel logout URIs** at relevant RPs—typically via iframes on the OP logout page.

### 8.1. Basic flow

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant OP as OpenID Provider
    participant RPA as RP A
    participant RPB as RP B

    U->>OP: Request OP logout
    OP->>OP: End OP SSO session per policy
    OP-->>B: Logout page containing iframes to registered RPs
    par Iframe to RP A
        B->>RPA: GET frontchannel_logout_uri (+ iss/sid if supported)
        RPA->>RPA: Identify local session and invalidate
    and Iframe to RP B
        B->>RPB: GET frontchannel_logout_uri (+ iss/sid if supported)
        RPB->>RPB: Identify local session and invalidate
    end
    OP-->>U: Post-logout page/destination
```

This is a **browser channel**, not a signed back-channel call sent directly by the OP. An RP can receive the signal to clear the **corresponding browser session cookie** and invalidate the session if sufficient context exists.

### 8.2. Front-channel params and session binding

In profiles with session identifiers, the OP may send:

```http
GET /oidc/frontchannel-logout?iss=https%3A%2F%2Flogin.example.test&sid=op-session-7ce2 HTTP/1.1
Host: mail.example.test
```

Here `iss` identifies the OP and `sid` is the **OP session identifier**; it is not necessarily the RP's local servlet session ID. When the request arrives at the RP:

- Do not trust a self-asserted `iss` as cryptographic proof the OP sent the request.
- Cross-check issuer/`sid` against **session-bound context** and the registered OP.
- Only invalidate the **matching session** when safely identifiable; do not let an arbitrary URL log out all user sessions.
- Minimize details returned to the browser; responses should not contain private data.
- Never use front-channel GET as an admin "revoke all user tokens" API based solely on a query `sid`.

### 8.3. Cookie and browser limitations

Because the RP logout URI loads in a **cross-site** iframe, RP cookies with `SameSite=Lax` are typically **not sent** in this context. Browsers can also block third-party cookies, third-party storage, or iframes due to security headers/browser policies.

Consequences:

1. The front-channel iframe may not receive the cookie needed to know which RP session to destroy.
2. An iframe may fail to load or be blocked by browser/ad blockers.
3. The user closes the tab too early, preventing some RPs from receiving callbacks.
4. Switching all session cookies to `SameSite=None` to "fix" logout can increase CSRF/cross-site exposure; `SameSite=None` requires `Secure` and can still be blocked by browsers.

**Do not treat front-channel as a guarantee that all RPs log out in every browser.** Measure coverage and use a stronger channel if security requirements demand guaranteed propagation.

### 8.4. Logout CSRF and fake front-channel requests

An attacker can try opening `/oidc/frontchannel-logout` on the victim's RP to trigger logout. Front-channel is browser-based and has source-trust limits; therefore:

- Use a clearly registered endpoint, avoiding parameters that mutate arbitrary accounts.
- Limit the impact of unauthenticated requests to the current browser session.
- Check `iss`, `sid`, and session mapping per profile when present.
- Never use this GET to delete grants, refresh tokens across all devices, or other accounts just because the caller claims `sub`.
- Consider back-channel signed logout tokens when high-reliability session invalidation is required.

**Logout CSRF is not direct privilege escalation**, yet it causes disruption and enables session-swapping/phishing when products auto-redirect to login flows. Do not dismiss it just because the user is "only logged out".

## 9. Back-Channel Logout: OP sends a Logout Token to the RP

**OpenID Connect Back-Channel Logout 1.0** lets the OP **directly send** a **Logout Token** JWT to a registered RP endpoint. This does not depend on whether the browser sends third-party cookies inside an iframe.

### 9.1. Back-channel flow

```mermaid
sequenceDiagram
    actor U as User
    participant OP as OpenID Provider
    participant RP as Relying Party / Backchannel Endpoint
    participant ST as Distributed Session Store
    participant WS as WebSocket / API Nodes

    U->>OP: Log out OP session
    OP->>OP: Invalidate SSO, identify involved RPs
    OP->>RP: POST logout_token=<signed JWT>
    RP->>RP: Verify signature/iss/aud/iat/jti/events, sub/sid
    RP->>ST: Invalidate session(s) mapped to OP sid/sub
    ST-->>RP: Commit / revocation version
    RP->>WS: Session terminated event (trusted channel)
    RP-->>OP: HTTP 200 after successful processing
    Note over RP,WS: New API/WS requests must check revoked session
```

**Back-channel logout is not OAuth token introspection**, nor is it a request using a refresh token. The payload is **a type of Security Event Token (JWT)** signaling logout, with its own validator.

### 9.2. Example HTTP request

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded

logout_token=<signed-logout-token-jwt>
```

**Never** accept an unsigned form logout event like `sub=user-123&sid=abc` and delete all sessions. The OP must send a token per profile, and the RP must verify cryptographic signature/trust and claims before mutating state.

### 9.3. Illustrative Logout Token payload

```json
{
  "iss": "https://login.example.test",
  "aud": "app-web",
  "iat": 1893456000,
  "jti": "logout-3c973751-5198-4bbd-bc6a-605a0bb6474e",
  "sid": "op-session-7ce2",
  "sub": "user-123",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

This is only an unsigned payload. In **Back-Channel Logout 1.0**:

| Claim | Purpose | RS/RP considerations |
| --- | --- | --- |
| `iss` | OP/issuer issuing the logout token | Must match the configured OP for the RP |
| `aud` | RP client receiving the logout token | Must contain the matching `client_id` |
| `iat` | Time the event was issued | Check age limits/clock skew per policy |
| `jti` | Unique identifier for the logout event | Store to prevent replay over an appropriate window |
| `events` | Specifies the back-channel logout event URI | Must contain the exact event; do not treat arbitrary JWTs as logout |
| `sub` | Subject at the OP | Can be used to look up sessions by issuer+subject |
| `sid` | OP session identifier | Can pinpoint the exact login session involved |
| `nonce` | **Must NOT be present** in Logout Tokens per profile | Do not use a generic ID token validator that accepts `nonce` |

A Logout Token must contain **`sub` or `sid` or both**. `exp` may appear depending on profile/issuer policy, but does not replace checking `iat` and `jti` replay. Do not require optional claims and reject compliant OPs, nor omit required checks.

### 9.4. Separating Logout Tokens from ID tokens

| Characteristic | ID token | Logout Token |
| --- | --- | --- |
| Purpose | RP learns OP authenticated End-User | OP notifies session termination |
| `aud` | RP client ID | RP client ID |
| Back-channel logout `events` | Not a required ID-token claim | **Must have exact event** |
| `nonce` | May be required to bind Authentication Request | **Prohibited** in Logout Token |
| Usage | After Authorization Code/OIDC validation | Server-to-server OP → RP logout endpoint |
| Post-verify action | Can establish a login session per flow | **Destroy session**, never create login |

Never take an ordinary ID token containing `sub` and treat it as a logout command. **Cross-JWT confusion** can let an attacker use a validly signed token for the **wrong purpose** to manipulate sessions.

### 9.5. Replay check before invalidation

The OP may retry sending a Logout Token upon network errors; the RP must handle it **idempotently**. That differs from accepting replayed tokens indefinitely:

- Key `(issuer, audience/client_id, jti)` must track **processed status** with a TTL covering the policy replay window.
- Validate reasonable `iat`; do not accept arbitrarily old events.
- If the token was already received and the session is revoked, return an idempotent protocol response **without repeating side effects**.
- Do not log raw logout tokens; store event ID, issuer, session mapping, and timestamp.
- If `jti` repeats with a different payload, treat it as anomalous and alert.

### 9.6. `sid` vs. `sub`: vastly different termination scopes

| Token event contains | Reasonable scope with proper mapping | Risk if poorly implemented |
| --- | --- | --- |
| `sid` | RP sessions linked to **that OP session ID** | Treating `sid` as a local session ID or skipping issuer check |
| `sub` without `sid` | Sessions of **that subject at the RP** per profile/contract | Failing to isolate issuer/tenant; deleting another account's sessions |
| Both `sub` and `sid` | Verify both subject/OP session bindings and revoke exact session | Failing to verify match lets user A's event destroy user B's session |

In multi-issuer systems, subject `user-123` at OP-A **is not the same** as `user-123` at OP-B. Always key identity minimally by **`(iss, sub)`**, and `sid` by **`(iss, client_id, sid)`** when mapping.

## 10. Storing mappings between OP sessions and local RP sessions

For back-channel logout to destroy the right sessions, the RP should record OP `sid` if provided in the ID token/session context per profile.

Logical schema example:

```text
RpSession {
  rp_session_id,
  rp_client_id,
  issuer,
  subject,
  op_sid_if_available,
  device_id,
  created_at,
  last_activity_at,
  idle_expires_at,
  absolute_expires_at,
  revoked_at,
  session_version
}

TokenLink {
  rp_session_id,
  access_token_handle_or_jti,
  refresh_token_family_id,
  resource_audience,
  token_expires_at
}
```

This is **not a standard OIDC schema**. There is no need to store raw access/refresh tokens for session lookup; if refresh tokens must be kept for use, store them encrypted in an appropriate vault/DB, separated from audits/logs.

### 10.1. Safe mapping keys

```text
By OP session:
  (issuer, client_id, sid) -> set of local rp_session_id

By subject:
  (issuer, client_id, sub) -> set of local rp_session_id

By local session:
  rp_session_id -> state, token handles, connection IDs
```

When a back-channel Logout Token contains only `sub`, the RP may need to revoke sessions of the corresponding subject **per policy and profile requirements**. When `sid` is present, the RP should target linked sessions rather than deleting sessions on other devices solely due to matching `sub` when the event scope is one OP session.

### 10.2. Multi-tenancy and pairwise subjects

OIDC may issue **pairwise subject identifiers** that differ across clients/sectors. Never assume `sub` at RP A equals `sub` at RP B and propagate termination across accounts. Only the OP knows the cross-RP session map; each RP verifies logout events targeted at **its own client_id**.

### 10.3. Concurrent login/logout

Two login flows can complete nearly simultaneously with OP logout:

```text
t0  RP starts login transaction A
t1  OP sends backchannel logout sid=S1
t2  RP invalidates sessions sid=S1
t3  Login callback A reaches RP, containing ID token from OP session S1
```

If the RP only deletes sessions existing at `t2`, callback `t3` could **recreate a session from the just-logged-out OP session**.

Solutions can include:

- Storing a **session revocation tombstone/epoch** for OP `sid` or logout time.
- When completing login, cross-checking session context against OP status/freshness if security policy requires.
- Never creating a session from an expired/cancelled/revoked authorization transaction or an ID token failing `iat`/`auth_time` and binding checks.
- Using generation/version and transactional commits to prevent new sessions from overwriting logout state.

**Do not rely on one-off local cache invalidation** while ignoring races with in-flight callbacks.

## 11. Java pseudocode: validating a Back-Channel Logout Token

The code below illustrates the validation sequence; it is **not a complete JOSE implementation**. Use a battle-tested JWT/OIDC library configured for the **Logout Token** profile; never use unverified decode functions.

```java
BackChannelResult receiveLogoutToken(
    HttpFormRequest request,
    TrustedOidcClientRegistration registration
) {
    requestPolicy.requireFormPostAndBoundedBody(request);
    String rawJwt = request.requireSingle("logout_token");

    // Parser only accepts registered JWT format/alg; never trust
    // attacker-supplied jku/x5u header URLs.
    SignedJwt jwt = strictJoseParser.parseSignedJwt(rawJwt);
    josePolicy.requireAllowedAlgorithm(jwt, registration.opAlgorithms());
    PublicKey key = trustedOpJwks.resolve(
        registration.issuer(), jwt.header().keyId()
    );
    signatureVerifier.requireValid(jwt, key);

    LogoutClaims event = logoutTokenValidator.requireValid(
        jwt.claims(),
        registration.issuer(),   // iss
        registration.clientId(), // aud
        clock.instant()
    );
    // requireValid must also check:
    // iat, jti, exact events URI, sub or sid present,
    // NO nonce, exp if present, clock skew.

    // Atomically record (issuer, client, jti) to prevent replay.
    if (!logoutReplayStore.recordOnceWithTtl(
            event.issuer(), registration.clientId(), event.jti())) {
        return BackChannelResult.alreadyHandled();
    }

    List<RpSessionId> targets = sessionIndex.resolveTargets(
        event.issuer(),
        registration.clientId(),
        event.optionalSubject(),
        event.optionalSid()
    );

    sessionRepository.revokeAllAtomically(targets, event.issuedAt());
    connectionRegistry.disconnectForSessions(targets);
    audit.recordLogoutEvent(
        event.issuer(), registration.clientId(), event.jti(),
        targets.size()
    );
    return BackChannelResult.success();
}
```

**Production requirements:**

1. `issuer` and `aud` match the OP/RP registration; **never read issuer from the JWT to fetch an arbitrary JWKS URL**.
2. **Signature** or profile-defined JWT protection is cryptographically verified; `alg` allowlisted, `kid` never used as a trust anchor.
3. `events` contains the exact URI `http://schemas.openid.net/event/backchannel-logout` with an empty object per profile.
4. `iat` within allowed freshness window; `jti` replay-protected; `sub` or `sid` present; **no `nonce`**.
5. If both `sub` and `sid` are present, mapping must verify **they match the same user/session**, never arbitrarily picking one when they conflict.
6. `recordOnceWithTtl` and session revocation require **idempotency/transactional design**: never mark "processed" and crash before revoking, causing retries to be ignored. Use transactions, event processing states, or durable inbox/outbox patterns.
7. Never let an invalid token trigger logout; never return user/session mapping details in HTTP responses.
8. OP logout events are **session termination signals**, not automatically authorized to revoke OAuth grants at the AS without policy.

### 11.1. Replay store to prevent double-effects

```text
LogoutEventRecord {
    issuer,
    client_id,
    jti,
    token_iat,
    received_at,
    processed_at,
    processing_state,
    failure_class,
    retry_count
}
```

Enforce uniqueness on `(issuer, client_id, jti)`, with retention covering the event acceptance window. If processing is incomplete, retries should **resume** rather than returning fake success. Never put raw Logout Tokens in outboxes/audits without a security justification and proper retention.

## 12. OIDC Session Management and OP session polling

**OpenID Connect Session Management 1.0** describes how an RP can monitor OP session state changes via browser/iframes and session parameters. This is **a distinct mechanism** from:

- RP-Initiated Logout: RP asks OP to log out.
- Front-Channel Logout: OP notifies via browser.
- Back-Channel Logout: OP sends logout JWT directly to RP server.

Session-management iframes/cookies depend on the browser's ability to access/relay OP state from a cross-site context. Third-party cookie restrictions, partitioned storage, and modern browser policies can make polling unreliable for logout propagation.

**Do not rely solely on `check_session_iframe` to guarantee all RPs end sessions within a strict security window.** Systems must choose mechanisms based on OP metadata support, real browsers, risk, and SLAs.

### 12.1. Comparison matrix of OIDC logout mechanisms

| Mechanism | Initiator/transport | Strengths | Limitations |
| --- | --- | --- | --- |
| Local RP logout | Browser → RP local POST | Direct local session control | Does not affect OP/other RPs |
| RP-Initiated Logout | RP/browser → OP logout endpoint | User explicitly requests SSO logout | Depends on browser navigation and OP policy |
| Front-Channel Logout | OP → browser iframe → RP URI | Can notify multiple RPs via browser | Third-party cookies/iframes, unsigned GET, unguaranteed delivery |
| Back-Channel Logout | OP server → RP server, signed Logout Token | No browser cookies needed, has signature/replay controls | Needs network/queue/durable processing, `sid`/`sub` mapping |
| OIDC Session Management | Browser iframe/session-state polling | Detects session changes while active | Browser privacy/cookie restrictions |
| RFC 7009 token revocation | Client/AS token lifecycle | Stops token reuse per AS policy | Does not auto-logout all RPs/browser sessions |

**No single mechanism guarantees every logout objective.** In particular, even when back-channel logout succeeds at the RP, a bearer access token sent directly to an RS may remain valid until expiry if the RS does not bind tokens to RP session/revocation state.

## 13. Refresh token rotation, families, and logout

In backend/BFF applications, refresh tokens can outlive session cookies. On logout, failing to clean up refresh tokens allows the backend to keep using the grant to mint new access tokens.

### 13.1. Revocation scope

```text
Current-device logout:
    RP session S1 revoked
    Refresh family F1 linked to S1 revoked (per policy)
    Other sessions S2/F2 not necessarily revoked

Logout all devices:
    RP sessions S1,S2,S3 revoked
    Refresh families F1,F2,F3 revoked
    OP SSO sessions and other client apps per permissions/contracts
```

Under refresh token rotation, the AS may issue `R2` when the client uses `R1` and invalidate `R1`. Logout must target the **active family/current token** per AS policy; only revoking the already-consumed R1 while R2 remains usable may fail to halt refreshing.

### 13.2. RFC 7009 Token Revocation

Illustrative request:

```http
POST /oauth2/revoke HTTP/1.1
Host: login.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-handle>&token_type_hint=refresh_token
```

Per RFC 7009, token type hint is optional; the revocation endpoint requires client authentication where appropriate, token endpoint policy, and TLS. **A success response for non-existent or already-invalid tokens** can look identical to revoking a valid token to avoid creating an oracle; clients must not over-infer about token families or all access tokens solely from HTTP 200.

If a client **is not authorized by the AS to revoke another client's token**, the endpoint must reject per policy; logout must not exceed client/subject scope merely because the caller says "all devices".

### 13.3. Revocation failure after local logout

```text
Local RP session invalidated: SUCCESS
Browser cookie expired:      SENT
AS refresh revocation:       TIMEOUT
```

Never **restore the RP session** due to an AS revocation timeout. Yet also never report "all tokens revoked" when only local session destruction succeeded. Design pattern:

- Keep the local session revoked.
- Persist a durable **revoke job** with a protected token reference, deadline, and retry/backoff/circuit-breaker.
- Avoid logging raw refresh tokens in logs/job payloads; enforce encryption/access controls if retained for revocation retries.
- Alert if revocation remains incomplete within SLA; provide an option to disable the grant/family at the AS during severe incidents.
- Never retry a refresh-token grant as a way to "check if the token is still alive"; that operation has rotation side effects.

### 13.4. Why local logout does not automatically revoke tokens API-wide

OAuth 2.0 Token Revocation may affect related tokens of the same authorization grant depending on implementation/AS policy. However, an RS verifying JWTs **offline** via signature/`aud`/`exp` does not know about recent revocations. *Immediate invalidation* requires:

- RS introspection or online grant/session checks;
- a `jti` denylist or key/subject/session revocation version;
- sufficiently short access token TTLs paired with enforcement policy;
- testable event propagation and cache invalidation.

Shortening TTL alone does not make revocation immediate; it only **bounds the maximum window a token can still be used** per profile.

## 14. Session termination in multi-instance and multi-region systems

An RP rarely runs on a single Java process. It may have 20 pods behind a load balancer, a Redis session store, multiple regional APIs, and workers holding separate authorization caches.

### 14.1. Deleting a session in one JVM is not enough

```text
Browser cookie S
    |
Load Balancer
    |---------------------------|
    v                           v
RP Pod A                      RP Pod B
Local cache: S active         Local cache: S active
    |                           |
    +-----> Distributed Session Store <-----+
```

If Pod A calls `session.invalidate()` while Pod B still trusts its local cache `S active`, a request hitting Pod B **may still pass**. You need:

- **Shared authoritative state**: session ID/epoch/revocation checked at a common store or via version-enforced artifacts.
- **Cache invalidation events**: Pod B receives an event when S is revoked, or local TTL is short enough for SLA.
- **Race protection**: requests that read a session and act after revocation must be handled per business rules.
- **Monotonic revoked state**: an older session snapshot must never overwrite and resurrect a destroyed session.

Never promise "instant cluster-wide logout" if you have a 30-second session cache TTL without reliable invalidation.

### 14.2. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> Active: Login succeeded
    Active --> IdleExpired: Idle timeout exceeded
    Active --> AbsoluteExpired: Absolute deadline reached
    Active --> Revoking: User logout / OP event / admin
    Revoking --> Revoked: Server state invalidated
    Revoking --> PendingRemoteRevoke: AS/token revoke needs retry
    PendingRemoteRevoke --> Revoked: Remote revoke confirmed
    PendingRemoteRevoke --> Revoked: Deadline/exception, local stays revoked
    IdleExpired --> [*]
    AbsoluteExpired --> [*]
    Revoked --> [*]
```

This is a pedagogical model: the **local** session can already be revoked while remote token revocation remains pending. `Revoked` here means **RP local session is invalidated**, not that every token system-wide is guaranteed inactive.

### 14.3. Rule: "revoked is a terminal state"

For every RP session:

```text
ACTIVE -> REVOKED
ACTIVE -> EXPIRED
REVOKED -X-> ACTIVE
EXPIRED -X-> ACTIVE
```

If the user logs in again, create a new session ID. Never transition `REVOKED -> ACTIVE` by resetting an old DB session row; such rollbacks can allow attackers to reuse stolen session cookies.

### 14.4. Cache versions and logout epochs

A model may use `session_version` or `logout_epoch`:

```text
UserSession:
    user_id = U
    session_id = S1
    session_version = 4
    revoked_at = null

Logout:
    session_version -> 5
    revoked_at = now

Request carrying session_version=4:
    reject
```

This is an example; version/epoch must come from a **trusted server store**, not client-supplied headers. If a validator only verifies a signed version without reading current version from the store/events, old tokens can still pass; document the freshness trade-off clearly.

### 14.5. In-flight requests and side effects

```text
t0  Request A starts, session S1 active
t1  User logs out, S1 revoked
t2  Request A executes payment despite revoked session
```

For highly sensitive operations, policy may demand **re-checking authorization right before commit**, or transaction-level session version checks and lock/cancellation semantics. Not every request started before logout can be rolled back instantaneously; document the consistency contract clearly.

**Especially for payments:** idempotency keys, distributed transactions, and audits remain necessary; never treat logout as an undo mechanism for executed payments.

## 15. WebSockets, SSE, gRPC streams, and background tasks

An application may authenticate the initial HTTP handshake for a WebSocket and then keep the connection open for hours. Simply deleting the cookie **does not close an already-open socket**.

### 15.1. Terminating long-lived connections

1. Bind each connection to a **verified RP session ID or subject/client/issuer context**, never just a frontend-supplied username.
2. When a session is revoked, an event bus notifies the node holding the connection.
3. The node closes the WebSocket/SSE/gRPC stream accordingly or enforces session-state checks at high-risk checkpoints.
4. Before pushing private events, the stream handler can verify session version/entitlement freshness per policy.
5. When disconnected and the client tries to reconnect with the old session ID, the handshake must **reject** it.

```mermaid
sequenceDiagram
    participant B as Browser
    participant RP as RP Logout Service
    participant ST as Session Store
    participant BUS as Trusted Event Bus
    participant WS as WebSocket Node

    B->>RP: POST /logout + CSRF
    RP->>ST: Invalidate S1
    ST-->>RP: S1 revoked
    RP->>BUS: SessionRevoked(S1)
    BUS->>WS: SessionRevoked(S1)
    WS->>WS: Close connections bound to S1
    RP-->>B: Delete cookie + signed-out
    B->>WS: Reconnect with old session
    WS-->>B: Authentication rejected
```

Never put plaintext access tokens or refresh tokens into the event bus, logs, or WebSocket close reasons.

### 15.2. Are background jobs allowed to continue after logout?

A user may trigger a report export and then log out:

- **User-delegated jobs** using the session's access/refresh tokens may need to be cancelled or stopped from acquiring new tokens after logout, per product policy.
- **Service-owned jobs** running under a backend's client credentials may continue because they no longer depend on the user's browser session.
- **Exported data** has its own retention/access policies; logout does not delete downloaded files or previously emitted events.
- If a job requires user permissions at execution time, check grants/sessions/entitlements at start or before sensitive steps as required.

**Never silently switch to a privileged `client_credentials` token to continue acting on the user's behalf after user logout**, unless the business logic explicitly has valid delegated authorization/consent.

## 16. SPA, BFF, native mobile, and shared devices

### 16.1. Pure SPA

An SPA may store access tokens in memory or storage. On logout:

- Stop API requests/retries, delete current tokens from memory/storage by design.
- Cancel refresh timers, reset UI auth state across tabs.
- If a backend/session exists, call the CSRF-protected logout endpoint and invalidate the server session.
- If a refresh token is in the browser, evaluate OAuth public-client protections, rotation/sender-binding, and revocation; **never assume deleting localStorage revokes an attacker's copy**.
- If OP SSO logout is needed, open RP-Initiated Logout via **top-level navigation**, not just an AJAX request to the OP.

**Note:** logout running in one tab alone can leave other tabs using tokens/cached state. `BroadcastChannel` or storage events can help synchronize UI across **same-origin** tabs, but are not authorities for verifying server sessions and do not replace token revocation.

### 16.2. Backend-for-Frontend (BFF)

A BFF can store OAuth access/refresh tokens **server-side**, while the browser only holds an `HttpOnly; Secure` session cookie. This reduces JavaScript exposure to raw tokens, yet:

- XSS can still send requests on the user's behalf while the session is active, requiring CSRF/XSS defenses.
- Logout must invalidate the BFF session **and** clean up token handles/refresh grants per policy.
- `SameSite=Lax` cookies support GET OIDC callbacks, while cross-site `form_post` requires dedicated correlation/CSRF design.
- When the BFF calls downstream APIs with an access token, that token retains the RS's lifetime and revocation behavior.

### 16.3. Native mobile

Native apps can use the **system browser** for OIDC authorization, storing refresh tokens in keychain/keystore:

- Delete local tokens, sensitive data caches, and account bindings.
- Revoke refresh grants via the AS when supported.
- To end the OP SSO session, follow system browser and OP logout protocols; apps cannot arbitrarily delete browser cookies.
- Never embed `client_secret` in public apps.
- If offline during logout: record local session invalidation and retry remote revocation when online **per policy**, without reusing old refresh tokens.

### 16.4. Kiosks, smart TVs, and shared devices

On shared hardware, logout is critical because the next user uses the same physical device:

- Clear profiles, account pickers, personalized media/content caches, local refresh tokens, and PII-bearing screens.
- Revoke device-linked sessions/token grants per AS model.
- Verify the app does not "auto re-login" using a leftover refresh token.
- With OAuth Device Authorization Grant, **device codes/user codes are not long-lived login sessions**; once tokens are issued, manage token lifecycle like other clients.
- If the device is offline, do not promise AS revocation succeeded; enforce local disablement and remote revocation upon reconnection.

### 16.5. Does service-to-service `client_credentials` have logout?

Under the `client_credentials` grant, a service principal may have no user session to log out. Equivalent needs are:

- **Close application connections/sessions** if any.
- **Revoke client credentials**, access tokens, or grants when needed.
- Rotate `client_secret`/private keys/mTLS certs per their own lifecycle.

Do not apply OIDC user logout flows to a headless batch service; likewise, never use service tokens to impersonate user logout or revoke user SSO sessions.

## 17. Session timeouts, idle expiry, and absolute expiry

User-initiated logout is only one way a session ends. Sessions also need independent timeouts:

| Expiry type | Purpose | Where must it be checked? |
| --- | --- | --- |
| **Idle timeout** | Invalidate session after inactivity for a duration | Server-side session store or trusted verifier |
| **Absolute session lifetime** | Prevent session from surviving past a cap even if active | Server-side state/expiration policy |
| **Access token `exp`** | API token cannot be used past expiry | RS validator/introspection |
| **Refresh token expiry** | Caps ability to obtain new tokens | AS refresh grant policy |
| **OP SSO session expiry** | Caps login session at the OP | OP, may differ from RP session |
| **Step-up freshness `max_age`** | Require user reauthentication if authentication is too old | RP/OP using `auth_time` |

**Never use the ID token's `exp` as the sole RP session timeout.** The ID token proves the authentication event at issuance; the RP session has its own idle/absolute expiry. An RP may maintain a session after the ID token expires if policy permits and other checks hold; it may also terminate a session before the access token expires.

### 17.1. Multi-layer policy example

```text
RP idle timeout:          30 minutes
RP absolute lifetime:      8 hours
Access token TTL:         10 minutes
Refresh token max age:     7 days
OP SSO idle timeout:       1 hour
Sensitive action max_age:  5 minutes
```

These numbers are **illustrative only**, not default recommendations or OAuth/OIDC standards. Actual policies depend on risk, device type, revocability, compliance, and UX.

### 17.2. Expiry must be enforced server-side

**Wrong:** JavaScript counts 30 minutes and hides the UI, while the API still accepts session cookie S1. **Right:** the server verifier rejects the session after the idle/absolute deadline; the UI timer only assists UX.

When the user resumes activity, never extend the **absolute deadline** indefinitely by sliding idle expiry. Expired sessions must create a new login session and re-verify authentication per policy.

## 18. Error cases and rollbacks must not cause re-login

Logout is a security operation that often happens during network or system instability. A good design reports **per-step outcomes**, rather than just a `200` response or boolean `success`.

### 18.1. Outcomes to distinguish

```text
LOCAL_SESSION_REVOKED
  |
  +-- RP cookie deletion sent
  +-- RP/BFF token handles removed from active use
  +-- Refresh token revocation: CONFIRMED | PENDING | FAILED
  +-- OP SSO logout: CONFIRMED | PENDING | UNKNOWN | NOT_REQUESTED
  +-- Other RP logout: ACKED | PARTIAL | UNKNOWN
  +-- RS token invalidation: PROPAGATED | BOUNDED_BY_TTL | UNKNOWN
```

These are **logical workflow states**, not standard OIDC/OAuth status names. An application might support only local logout; in that case, never record `otherRpsLoggedOut=true`.

### 18.2. AS revocation timeout

**Scenario:** RP invalidates local session, sends RFC 7009 refresh token revocation, and AS returns `503`.

**Right:** local session stays **invalid**. Maintain durable retry/backoff and alert if remote tokens remain unrevoked. Never reopen the local session to "let the user keep working". If token compromise is suspected, escalate to admin grant/family disablement.

**Wrong:** RP leaves local session active due to remote timeout, or reports "all permissions revoked" without AS confirmation.

### 18.3. Browser OP logout interrupted

**Scenario:** user logs out of RP, browser starts redirecting to OP, and user closes the tab.

**Right:** RP session is already invalidated. Do not promise the OP session closed if OP did not execute. Next login may succeed via SSO if OP session remains active; UX must clarify local vs. global logout.

**Wrong:** holding the RP session active until the OP redirects back before invalidating; the callback may never arrive.

### 18.4. Back-channel JWT with invalid signature

**Scenario:** HTTP POST `logout_token` hits RP, signed with a different issuer's key or wrong `aud`.

**Right:** do not revoke sessions, return protocol-appropriate error, emit security telemetry without raw tokens.

**Wrong:** decoding JWT for `sub` and deleting all sessions of that subject, letting attackers mass-logout users.

### 18.5. Repeated Logout Token

**Scenario:** OP retries the same `jti` after a network timeout.

**Right:** RP checks replay/inbox and completes revocation **idempotently**, without triggering thousands of side effects; if not yet committed, retry continues processing.

**Wrong:** rejecting all retries before checking if the event committed, fooling OP into thinking RP didn't process; or accepting months-old `iat` events without freshness bounds.

### 18.6. An offline device

**Scenario:** user selects "log out all devices", while their phone is offline holding an unexpired JWT access token.

**Right:** AS/RP set server-side revocation state so the next online request is checked within SLA; offline tokens sitting on the phone cannot be remotely wiped before the device receives an event. Upon reconnecting, the app must check state and clear tokens per policy.

**Wrong:** promising instant remote wipe without device management channels or RS revocation enforcement.

### 18.7. Refresh token rotation race

```text
t0  BFF starts POST /token to refresh R1
t1  User POSTs /logout, local session revoked
t2  AS issues R2 for the already-sent refresh request
t3  BFF receives R2
```

If at `t3` the BFF writes R2 to the logged-out session or restarts the refresh timer, logout can be defeated. You need:

- Bind **session generation/version** to token-refresh operations.
- Before saving R2 or using new tokens, **verify the session is still active at the same generation**.
- If revoked, do not write into the active token store; request revocation of R2/family if policy allows.
- Use transactions/inbox/outbox to coordinate side effects; never check `isLoggedIn` only at the start of refresh.

### 18.8. Revoked session still has in-flight API call

If a business request passed auth at `t0` and logout happened at `t1`, whether to cancel the in-flight request is a **consistency/risk** decision. For money transfers or privilege grants, re-check session version at commit or enforce step-up transaction binding. For queries already finished before logout, bytes already sent over the wire cannot be "recalled".

## 19. Case study: enterprise with three OIDC applications

Suppose a user is logged in on the same browser:

```text
OpenID Provider:
  https://login.company.example.test

Relying Parties:
  https://portal.company.example.test
  https://mail.company.example.test
  https://admin.company.example.test

Resource Server:
  https://api.company.example.test

Browser has:
  portal RP cookie P1
  mail RP cookie M1
  admin RP cookie A1
  OP SSO cookie O1
```

### 19.1. Case A: logging out of Portal only

User clicks "Log out of Portal":

1. Portal receives `POST /logout` with valid CSRF.
2. Portal invalidates P1 in the session store, clears P1's credentials, and sends cookie deletion.
3. Portal closes WebSockets bound to P1.
4. If policy requires, Portal revokes P1's refresh token family and audits the result.
5. Mail M1, Admin A1, and OP O1 can remain active.

**Verification:** P1 is rejected on all Portal nodes; M1/A1 are not accidentally deleted; accessing Portal login again may SSO and issue new session P2.

### 19.2. Case B: logging out of SSO

User selects "Sign out of company account":

1. Portal executes local logout for P1.
2. Browser redirects to OP `end_session_endpoint` with a registered URI and state independent of the destroyed session.
3. OP terminates O1 per policy and emits logout signals to registered RPs.
4. If Mail/Admin support **Back-Channel Logout**, OP sends signed Logout Tokens to each RP's endpoint.
5. Mail/Admin validate `iss`, `aud`, `iat`, `jti`, `events`, `sid`/`sub` and invalidate M1/A1.
6. If only Front-Channel Logout exists, clearing M1/A1 may depend on iframe/cookie/browser support.

**Verification:** requests with P1/M1/A1 are blocked within **actual scope and SLA**; OP SSO does not auto-relogin once O1 ended; do not assume all old API access tokens are inactive.

### 19.3. Case C: Admin logged out via Back-Channel

OP emits event:

```json
{
  "iss": "https://login.company.example.test",
  "aud": "admin-web",
  "iat": 1893456000,
  "jti": "logout-event-420d",
  "sub": "user-123",
  "sid": "op-sso-o1",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

Admin RP validates the JWT cryptographically, finds local session A1 bound to `(iss, client_id=admin-web, sid=op-sso-o1)`, revokes A1, closes admin WebSockets, and forbids creating API keys with A1.

**If the event has `aud=mail-web`**, Admin RP must reject it. **If only `sub` is present**, apply a policy identifying sessions logged in for that subject; never use just username/email to delete accounts from another issuer.

### 19.4. Case D: old bearer JWT still presented to API

API token T was issued at 09:00, `exp=09:15`, user logs out of SSO at 09:05:

```text
09:05 OP SSO logout completed
09:05 RP sessions invalidated
09:06 API receives previously issued JWT T
```

If the API only validates JWT signature, `iss`, `aud`, `exp`, and `scope` **offline**, T may still be accepted until 09:15. To make the API stop accepting T earlier, the enterprise must configure **denylists/introspection/session versions/revocation events** and appropriate cache lifetimes. OP logout does not transmit a command that deletes JWTs copied by an attacker.

### 19.5. Case E: "logout all devices" for suspected account compromise

Admin or user via strong authentication initiates logout all devices:

1. AS/RP enumerate sessions and refresh families belonging to the exact allowed issuer/subject/client/scope.
2. Server increments revocation epoch or marks all relevant session IDs revoked.
3. Revoke matching refresh families/grants; do not affect another user sharing an email on a different issuer.
4. Send back-channel/session events to involved RPs if contracted.
5. RS uses online status/denylist or policy TTL to bound already-issued tokens.
6. Alert on token reuse, require reauthentication, and audit anomalies if compromise is suspected.

**Do not call this "just deleting cookies on all devices"**: the system cannot control cookies on offline machines, yet it can block them **at the server** when they reconnect.

## 20. Session termination test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Basic RP logout | Valid POST from browser session P1 | Server invalidates P1, deletes cookie, returns uncached page |
| CSRF logout | POST missing token/anomalous Origin | Rejected per CSRF policy |
| External-site GET local logout | Cross-site link or image | Does not destroy session if route disallows |
| Second logout | Session already revoked | Idempotent/safe response, does not restore session |
| `__Host-` cookie deleted with wrong Path | Cookie set with `Path=/` | Test catches leftover cookie |
| Legacy cookie different Domain | Cookie migration | Deletes each legacy cookie per policy |
| Reused Session ID | Old P1 sent to API after logout | RP rejects |
| Session fixation | Re-login after logout | Creates new session ID P2 |
| Frontend only hides UI | Server session still active | Test exposes flaw; fix with server invalidation |
| Bfcache after logout | Back button renders private page | No-store/session recheck per threat model |
| OP SSO cookie remains | Local RP logout only | SSO re-login possible; UX does not promise global logout |
| Valid RP-Initiated Logout | Trusted `end_session_endpoint` | Browser goes to OP; OP processes per profile |
| OP endpoint URL from query | Attacker modifies host | RP refuses untrusted OP |
| Post-logout redirect outside registration | Attacker host | OP/RP reject |
| RP logout `state` mismatch | Callback outside transaction | RP does not confirm or start login |
| State stored inside deleted RP session | Callback cannot look up state | Test reveals need for separate store |
| Incomplete OP logout | Browser closes tab | RP session stays revoked, OP status unknown |
| OP logout with ID token hint | Hint from verified session | OP handles per policy; never use access token as hint |
| Front-channel with proper cookie | Browser allows, RP maps session | Matching session invalidated |
| Front-channel missing cookie | SameSite/third-party blocked | Must not claim RP logged out |
| Front-channel forged `sid` | Attacker GET | Must not revoke all sessions from self-asserted value |
| Back-channel signed Logout Token | Valid issuer/aud/claims | Revokes exact mapped session(s) |
| Back-channel invalid signature | Forged JWT | Rejected, no side effects |
| Back-channel unknown issuer | `iss` mismatches configured OP | Rejected |
| Back-channel different audience | `aud=other-client` | RP rejects |
| Back-channel missing `events` | Ordinary JWT | Rejected |
| Back-channel wrong event URI | Different purpose | Rejected |
| Back-channel contains `nonce` | Non-compliant Logout Token | Rejected |
| Back-channel missing both `sid` and `sub` | Cannot determine session scope | Rejected |
| Back-channel stale `iat` | Replay event | Rejected per freshness policy |
| Back-channel `jti` replay | Same event sent a second time | No duplicate side effects; idempotent handling |
| Back-channel replay store crash | Marked processed before revoke | Retry can still complete |
| Back-channel `sid` belongs to another user | `sub`/`sid` mismatch | Does not revoke wrong session |
| Multi-issuer identical `sub` | Both OP-A/OP-B have user-123 | Logs out only exact issuer |
| Pairwise subject | RP A/RP B have different `sub` | Each RP maps per its OP, never guesses |
| Back-channel without cookies | Server-to-server POST | Still invalidates via signed token |
| Multi-node session store | P1 cached on Pod B | Pod B rejects within SLA |
| Login callback race after logout | OP sid just revoked | Does not resurrect old session |
| Refresh response returns after logout | R2 minted after local revoke | Does not save R2 into active session; handles revoke |
| Refresh token R1 already rotated | R2 still active at AS | Revokes family/active grant per policy |
| AS revoke timeout | Local logout done, AS 503 | Local stays invalid; remote retry/audit |
| JWT access token within `exp` | RS verifies offline | Records revocation gap, never promises instant |
| Opaque token revoke | AS introspection active=false | RS rejects per freshness policy |
| Stolen DPoP token without key | Missing valid proof | RS rejects |
| mTLS token wrong cert | Token bound to C1, caller C2 | RS rejects |
| Open WebSocket | Session S revoked | Connection closed/session checked |
| SSE/gRPC stream | Logout event propagation | Stops streaming private data |
| Background user job | User logs out mid-task | Stops or checks grant per contract |
| Logout all devices | User re-authed and requested | Revokes exact sessions/families, not other users |
| Offline device | User revokes all, device offline | Server rejects on reconnect; no promise of remote wipe |
| Consent persists | RP/OP logout | Does not delete grants unless requested |
| Separate grant revocation | User picks "Disconnect" | Stops delegated access per revoke policy |
| Multi-tab SPA | Tab A logs out, tab B open | Tab B clears state/refresh and API rejects old session |
| Malicious `X-Logged-Out` | Caller sends forged header | Never trusted as auth event |
| Token in debug logs | HTTP/Logout Token in logs | Redaction detects and blocks |

**End-to-end testing:** requires real OP/RP/RS environments or high-fidelity protocol simulators, OP-signed test JWT keys, browsers with/without third-party cookies, multi-pod session stores, network faults, and fake clocks. Unit tests merely asserting `SecurityContextHolder.clearContext()` do not prove the system has logged out.

## 21. Design and implementation anti-patterns

| Anti-pattern | Consequence | Right approach |
| --- | --- | --- |
| Redirect to `/login` equals logout | Server session stays active | Invalidate session server-side first |
| Delete cookie without revoking session ID | Stolen cookie remains usable | Shared authoritative session state |
| Only `SecurityContextHolder.clearContext()` | Clears only one thread's context | Invalidate session store/Redis |
| Local logout = global SSO logout | OP/other RPs stay logged in | Distinguish scopes, use OIDC logout protocol |
| Call OP logout via backend HTTP GET | Browser SSO cookies omitted | User-agent top-level redirect per profile |
| `post_logout_redirect_uri` taken from `next=` | Open redirect/phishing | Registered allowlist and OP validation |
| Unprotected RP GET logout | Logout CSRF/session disruption | POST + CSRF/Origin protections |
| Logout callback creates new session | Session confusion/re-login | Correlate logout state only, never log in |
| Logout state stored inside deleted session | Callback cannot verify | Independent short-lived transaction |
| Treating front-channel iframe as guarantee | Browser blocks third-party cookies/iframes | Back-channel and measure delivery |
| Trusting front-channel GET with arbitrary `sid` | Attacker forces other sessions out | Context binding; no mass revoke |
| Decoding Logout Token without verification | Forged logout events | Signature/issuer/audience/events validation |
| Using ID token validator for Logout Token | Token confusion, wrong nonce/events checks | Dedicated logout validator |
| Skipping `jti` replay detection | Repeated events/side effects | Durable idempotent processing |
| Mapping sessions by email | Cross-user/issuer confusion | `iss+sub` and `iss+client_id+sid` |
| Assuming OP `sid` = local session ID | Wrong or missed termination | Explicit OP sid ↔ RP session mapping |
| Crashing after marking "event handled" | Retries ignored, session unrevoked | Inbox/transaction/recovery |
| Old login callback resurrects session after logout | Race condition | Revocation epoch and transaction binding |
| Revoking R1 while R2 stays active | New tokens keep getting issued | Revoke family/grant per policy |
| Local token deletion = AS revocation | Attacker keeps using token copy | RFC 7009/revoke/denylist per contract |
| OP logout = all JWTs inactive | Offline RS unaware of revocation | Online check/denylist/TTL |
| Skipping DPoP/mTLS because user logged out | Sender-bound controls weakened | Check proof on every API request |
| Logout revoking consent across all apps | Breaks UX and unrelated grants | Separate logout vs. disconnect |
| Pods caching active sessions without invalidation | Session survives on Pod B | Distributed revocation, bounded cache TTL |
| Only clearing UI state in SPA | Server/tokens stay valid | Server-side invalidation and revocation |
| WebSocket continues streaming after logout | Private data leak | Session binding + disconnect event |
| Caching private pages after logout | Data leaks via Back/bfcache | No-store/session recheck per risk |
| Logout all devices only deleting current cookie | Other devices stay active | Enumerate/revoke server sessions/families |
| Logging raw Logout/access/refresh tokens | Credential/PII exposure | Audit metadata and redaction |

## 22. Production checklist

1. **Define scope:** is the button local logout, OP SSO logout, delegated grant revocation, or all devices? Does UX state only what can be guaranteed?
2. **Session store:** is the RP session ID invalidated server-side across all nodes—not just browser cookies or SecurityContext?
3. **Cookies:** do name/path/domain match creation; `Secure`, `HttpOnly`, `SameSite` properly set; `__Host-` has no Domain and `Path=/`?
4. **CSRF and HTTP:** is local logout a protected state-changing POST; are front-channel endpoints protected from mass-revoking via forged requests?
5. **Session fixation:** is the session ID never reused after logout; do subsequent logins create fresh state/nonce/PKCE and session IDs?
6. **OIDC RP-Initiated:** does `end_session_endpoint` come from trusted metadata, `post_logout_redirect_uri` registered, `state` one-time, and hints appropriate?
7. **Logout transaction:** does state survive briefly independent of the invalidated session, and do logout callbacks never create login sessions?
8. **Front-channel:** are SameSite/iframe/third-party-cookie restrictions understood, without promising 100% delivery or trusting query `iss/sid` as proof?
9. **Back-channel:** is URI registered, verifying signature/issuer/audience/`iat`/`jti`/`events`/`sub`/`sid`, rejecting `nonce`, and guarding against replay?
10. **Back-channel durability:** is processing idempotent via durable inbox/transaction; will retries after crashes succeed without unbounded side effects?
11. **Session mapping:** are `(iss, sub)`, `(iss, client_id, sid)`, and local sessions accurately mapped without mixing issuers/tenants/users/pairwise subjects?
12. **Refresh tokens:** is BFF/client storage cleaned and active tokens/families/grants revoked per policy, handling rotation races and AS outages?
13. **Access tokens:** never claim JWT/opaque access tokens expire immediately unless the RS has revocation enforcement, tight TTL, or introspection SLA?
14. **Sender binding:** does the RS still check DPoP/mTLS proofs; logout does not replace token validation and audience/scope/object authorization?
15. **Multi-node:** do Redis/cache invalidation/revocation epochs and session versions meet SLAs; are in-flight requests and stale login callbacks handled?
16. **Long-lived connections:** are WebSockets/SSE/gRPC closed or revalidated, and do background jobs stop using user grants against policy?
17. **Client types:** are multi-tab SPA, BFF server tokens, native keychain/keystore, kiosk, and offline-device logout behaviors clearly defined?
18. **Session expiry:** are idle/absolute timeouts distinct from token `exp`/OP SSO timeout/`auth_time`, enforced server-side rather than solely via UI timers?
19. **Failure reporting:** do local revocation/OP logout/remote token revocation have separate statuses/audits, never claiming system-wide success if steps failed/pending?
20. **Observability:** track logout started/completed, failed revocations, backchannel signature/replay rejections, propagation lag, and session reuse attempts without logging raw credentials?
21. **Security tests:** test CSRF, open redirects, JWT logout forgery, wrong audience/issuer/sid, races, caching, revocation gaps, and multi-device behavior?

## Summary

**Session termination** is far more than "deleting cookies". With OIDC/OAuth 2.0, you must distinguish **local RP sessions**, **OP SSO sessions**, **other RPs' sessions**, **access tokens at resource servers**, **refresh tokens/grants at the authorization server**, and live connections or background tasks. Terminating one layer **does not by default** terminate the remaining layers.

A safe workflow starts by **invalidating the session server-side**, clearing cookies and UI state, cleaning token handles, handling refresh token revocation per policy, and coordinating with the OP/RPs where needed. **RP-Initiated Logout** directs the user agent to the OP; **Front-Channel Logout** relies on the browser/iframes; **Back-Channel Logout** uses a **signed Logout Token** with issuer, audience, timestamp, event, session/subject, and replay protection. Every mechanism requires explicit mappings and trust boundaries.
