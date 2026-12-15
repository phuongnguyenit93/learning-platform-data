# Never Treat Redirects as Proof of Successful Logout

## 1. Common trap: returning to a signed-out page does not mean all sessions ended

In the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, this lesson examines a common design flaw when working with OAuth 2.0 and OpenID Connect (OIDC): **treating an HTTP redirect, a callback, or the user seeing a "Logged out successfully" page as proof that all related sessions and tokens were invalidated**.

Suppose Alice logs into **Shop Web** via an OpenID Provider (OP) at `https://login.example.com`. When she clicks "Log out", Shop Web deletes a local cookie and redirects the browser to the OP's logout endpoint:

~~~text
Shop Web
  |
  | 302 Location: https://login.example.com/oidc/logout?...
  v
OpenID Provider
  |
  | 302 Location: https://shop.example.com/signed-out?state=...
  v
Shop Web displays: "You have signed out"
~~~

**What can be concluded?**

- The browser was **navigated** through those corresponding URLs.
- Shop Web **may** have executed its session-deletion step if backed by server-side evidence.
- The OP **may** have processed the logout request and redirected back per its contract.

**What cannot be concluded from the redirect alone:**

- The OP SSO session definitely terminated across all devices.
- Sessions at all other Relying Party (RP) applications were closed.
- Shop Web's refresh token was revoked at the Authorization Server (AS).
- Unexpired JWT access tokens are rejected by every Resource Server (RS).
- All browser tabs, devices, session cookies, background jobs, and downstream services stopped operating.
- The user cannot be silently logged back in via another still-active session.

**Guiding principle:** *A redirect is a navigation signal on the browser channel; logout success is the outcome of state mutations and enforcement decisions at the right trust boundaries.*

### 1.1. A not-uncommon incident example

~~~text
10:00  Alice logs into Shop Web; RP holds session S1.
10:00  AS issues access token T1 (exp 10:15), refresh token R1.
10:03  Alice clicks Logout.
10:03  Browser gets 302 to OP, then 302 back to /signed-out.
10:04  Shop Web page displays "Signed out".
10:05  R1 remains valid because no AS revocation ran.
10:06  A copy of JWT T1 is still accepted offline by Orders API.
10:15  T1 expires naturally if no early blocking exists.
~~~

The `/signed-out` page cannot detect R1 or T1 merely because the browser arrived there. If the UI claims **"Signed out of all devices and all APIs"**, that promise has no technical foundation.

### 1.2. Learning objectives

After this lesson, you will be able to:

1. Distinguish **local RP logout, OP/SSO logout, OIDC logout notifications, OAuth token revocation, and RS enforcement**.
2. Explain the actual meaning of redirects in OIDC **RP-Initiated Logout**.
3. Understand why `post_logout_redirect_uri`, `state`, and HTTP 302 **are not proof of revocation**.
4. Design safe logout flows covering cookie/session invalidation, CSRF, redirect URI validation, browser back/multi-tab, and network failures.
5. Handle Front-Channel/Back-Channel Logout, JWT logout tokens, session binding (`sid`/`sub`), and replay protection per profile.
6. Assess impacts on access/refresh/ID tokens, JWTs/opaque tokens, audiences, scopes, and refresh-token families.
7. Implement Java/Spring Security with server-side observability rather than marking success solely from callback URLs.
8. Build a test matrix covering partial logouts, distributed failures, timeouts, and re-login flows.

## 2. Defining logout states that must be separated

An OIDC system typically spans **multiple distinct state stores**. "Logging out" is not automatically a single ACID transaction across all of them.

| Boundary | State to terminate | Who controls it? | Is a redirect enough proof? |
|---|---|---|---|
| **RP local session** | HTTP session, server session ticket, related browser cookies | Shop Web/RP | **No**; must inspect RP state |
| **OP session/SSO** | Login session at the OpenID Provider | OP | **No**; OP must actually process it |
| **Other RPs** | Sessions of Helpdesk, Billing, CRM | Each RP and SSO logout mechanism | **No** |
| **Authorization grant** | Permissions AS granted to client for user | AS | **No** |
| **Refresh token/family** | Ability to mint new access tokens | AS token endpoint | **No** |
| **Access token** | Unexpired API credentials | AS/RS and revocation design | **No** |
| **Resource authorization** | User permissions on orders/tenants/actions | RS or policy engine | **No** |
| **Mobile app/other devices** | Separately stored tokens/sessions | Client/AS/OP per policy | **No** |

### 2.1. Authentication session vs. authorization grant

An **RP session** lets Shop Web recognize Alice's browser as logged in. An **authorization grant** lets an OAuth client obtain tokens within authorized limits. These two states can be linked yet **are not identical**.

~~~text
Alice clicks Logout at Shop Web.
    |
    +--> RP deletes session S1: may succeed.
    |
    +--> OP session: depends on RP-initiated logout, policy, and browser.
    |
    +--> AS refresh token R1: depends on revocation call and policy.
    |
    +--> Access token T1 at Orders API: depends on expiry/introspection/denylist.
~~~

Closing session S1 **does not automatically dispatch a cryptographic message** to every Orders API verifying bearer token T1.

### 2.2. Logout, revocation, and expiry produce different outcomes

| Operation | Effect achievable | What must not be inferred |
|---|---|---|
| Delete local cookie | Browser stops sending that session cookie (if handled properly) | Server session invalidated or other tokens revoked |
| Invalidate server-side session | RP stops accepting that session ID | Both OP session and refresh tokens were destroyed |
| RP-Initiated Logout | RP asks OP to end SSO session per profile | All RPs/RSs closed sessions/tokens |
| Front-Channel Logout | OP uses browser to send logout messages to RPs | All iframes/requests arrived and executed |
| Back-Channel Logout | OP sends logout tokens directly to RP backends | Other APIs revoked access tokens |
| RFC 7009 Token Revocation | AS processes request to invalidate token/grant per contract | Every RS immediately learned the new status |
| Natural JWT expiration | `exp` becomes invalid past deadline | Token was blocked before expiry |
| Delete token in browser storage | Client no longer holds credential in that store | Someone who copied the token can no longer use it |

### 2.3. Clearly define "logout succeeded" in the product

Instead of a single global `logoutSuccess=true` variable, define **levels of assurance**:

~~~text
LOCAL_SESSION_ENDED
    RP invalidated current session and verified state.

OP_LOGOUT_REQUESTED
    Browser was redirected or request was initiated.

OP_LOGOUT_CONFIRMED_BY_TRUSTED_MECHANISM
    Trusted signal/state per OP contract exists,
    not merely a callback URL.

REFRESH_GRANT_REVOKED
    AS processed revocation per policy; affects refreshing.

ACCESS_TOKEN_ENFORCEMENT_CONFIRMED
    RS/propagation provided evidence rejecting scoped tokens.
~~~

These names are an **illustrative internal model**, not standard OIDC enums or responses. You may only need two UX states—"ended session on this device" and "sign-out at other services unverified".

## 3. RP-Initiated Logout: what do protocol redirects say?

**OpenID Connect RP-Initiated Logout 1.0** describes how a Relying Party asks an OpenID Provider to end an End-User's session. The RP directs the user agent to the OP's **`end_session_endpoint`** with parameters matching the profile/registration.

### 3.1. Request example

~~~http
HTTP/1.1 302 Found
Location: https://login.example.com/connect/logout?id_token_hint=<ID_TOKEN_HINT>&post_logout_redirect_uri=https%3A%2F%2Fshop.example.com%2Fsigned-out&state=<UNPREDICTABLE_STATE>
Cache-Control: no-store
~~~

Illustrative example only. In real deployments, the client uses trusted OIDC discovery/metadata, a URI builder, validation, and standard logout handlers. Never concatenate raw ID tokens into URLs and log full paths.

- **`end_session_endpoint`**: URL published by OP to receive OP session termination requests.
- **`id_token_hint`**: previously issued ID token at RP, commonly used by OP to identify the associated session/client/end-user; not an API access token.
- **`post_logout_redirect_uri`**: URL RP asks OP to navigate the user agent to **after logout** under OP conditions.
- **`state`**: RP opaque value correlating the redirect response with the original logout request; not proof OP revoked tokens.
- **`client_id`**, **`logout_hint`**, **`ui_locales`**: optional profile-supported parameters, each with specific meaning and OP validation requirements.

Not every OP supports the same parameter set and behavior, so match **actual discovery, client registration, and OP profile**. Never treat an arbitrary `/logout` URL as a standard `end_session_endpoint` just because it looks plausible.

### 3.2. `post_logout_redirect_uri` is a navigation target, not a security receipt

Example browser return:

~~~http
GET /signed-out?state=<UNPREDICTABLE_STATE> HTTP/1.1
Host: shop.example.com
Cookie: ...
~~~

Proper conditions:

1. RP must check `state` matches a pending logout request if state is used.
2. RP must never accept a self-declared `state` as proof the OP invalidated refresh tokens.
3. RP should only display **outcomes verified within boundaries it controls**.

**Critical warning:** an attacker can point a browser straight to `/signed-out?state=...` if they guess or obtain the URL; even a valid `state` **only proves correlation with the request**, never proving all OP/AS/RS states changed.

### 3.3. Why can a redirect happen even when product logout goals failed?

- RP deleted the local session, yet OP logout failed or the user never finished OP interaction.
- OP logged out one OP session while the user holds another session on another device.
- OP returned the user to RP per contract while other RPs missed or failed to process logout notifications.
- OP logged out properly, yet an OAuth client's refresh/access tokens stay alive due to independent token lifecycles.
- Browser blocked cookies/iframes or navigation dropped, leaving OP/RP states ambiguous.
- A callback URL or `/signed-out` page was visited directly rather than arriving as an OP confirmation.

Do not claim every OP redirects when logout fails; exact behavior depends on spec/profile/provider. What is certain is that **a redirect carries no cryptographic proof about all tokens/sessions in the system**.

### 3.4. OIDC authorization callback differs from post-logout callback

Two routes can look similar yet mean completely different things:

~~~text
/login/oauth2/code/shop
    -> Authorization Code callback
    -> has code, state, issuer binding; exchanges code at token endpoint.

/signed-out
    -> Post-logout destination
    -> not an authorization code callback.
    -> state if present is for correlation, not proof of token revoke.
~~~

Never let `/signed-out` mint new tokens, auto-authenticate users from queries, or treat an arbitrary `code` in the URL as a login authorization code.

## 4. Three traps of HTTP redirects

### 4.1. HTTP 302 is only an instruction to change addresses

A `302 Found` and `Location` header specify where the browser **should navigate**, without verifying:

- Whether the target was reached successfully.
- Whether the network dropped mid-flight.
- Whether OP/RP server sessions were invalidated.
- Whether a third party processed back-channel logout.
- Whether OAuth tokens were revoked or rejected by RSs.

### 4.2. HTTP 200 from `/signed-out` is also insufficient

The browser receives a successful HTML page from `/signed-out`, yet that is merely **the RP endpoint's response**. If the endpoint always serves a friendly page without inspecting session state, users can be misled. UX design must reflect the outcomes of executed steps.

### 4.3. `state` prevents response mix-ups, not grant callback authority

Logout `state` can be an unpredictable, short-lived, single-use random value stored in a pending logout transaction. Matching prevents mix-ups/CSRF on callbacks, **without turning callbacks into OP signatures**.

~~~text
state matched: TRUE
local RP session invalidated: TRUE
AS refresh grant revoked: UNKNOWN
RS access token revoked: UNKNOWN

UI should say: "Ended session on this browser"
Do not say: "All tokens across all devices invalidated"
~~~

## 5. Cookies and sessions: what the RP actually controls

### 5.1. Deleting a cookie does not replace server-side session invalidation

Safe local logout typically includes:

1. Pinpointing the user's exact **current session**.
2. Invalidating the server-side HTTP session or session record per app mechanism.
3. Deleting/cancelling matching cookies via `Set-Cookie` with exact **name, path, domain**, and policy attributes.
4. Deleting/revoking related credentials/caches in the BFF or token store if required by logout scope.
5. Preventing sensitive pages from being served again from HTTP/browser caches post-logout.
6. Blocking other requests from recreating the old session via refresh/login races.

Illustrative cookie-deletion response:

~~~http
HTTP/1.1 302 Found
Set-Cookie: SESSION=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Location: /signed-out
Cache-Control: no-store
~~~

**Never conclude a session is blocked merely because the cookie has `Max-Age=0`.** If the old session ID stays active on the server, a stolen cookie copy remains usable. Server-side session invalidation is an independent control.

### 5.2. Cookie attributes and browser quirks

- `Secure` restricts cookies to HTTPS.
- `HttpOnly` reduces JavaScript access to cookies; it does not replace XSS/CSRF defense.
- `SameSite` governs cookie sending in cross-site navigation; pick per flow and threat model.
- Cookie deletion needs **exact domain/path**; deleting `Path=/logout` does not delete an old `Path=/` cookie.
- Browsers can store multiple cookies with the same name under different paths/domains; test explicitly.
- Browser/iframe-based front-channel logout can fail due to cookie restrictions, third-party cookie blocking, or CSP.

Never rely on frontend `document.cookie=''` as the sole fix for `HttpOnly` server-side session cookies.

### 5.3. Multiple browser tabs and session resurrection

~~~text
Tab A: user clicks Logout, RP invalidates session S1.
Tab B: still displays logged-in UI in memory.
Tab B: sends API request with temporarily held token.
Tab B: receives response and may rebuild wrong UI state.
~~~

The app must:

- Block session S1 on the backend.
- Synchronize logout state across tabs if required by product, while keeping **the backend as the source of truth**.
- Clear client memory/tokens properly.
- Handle HTTP 401/403 from APIs post-logout; never auto-refresh tokens from a revoked grant.
- Prevent pre-/post-logout request races and avoid re-rendering secret data from cache.

`BroadcastChannel`, storage events, or framework state assist tab UX sync, yet **are not security proof** and do not replace server enforcement.

## 6. Logout by scope: one tab, one device, one OP, or all devices?

A generic "Log out" button can imply very different technical commitments. Before building, product/security must define **logout scope and enforcement points**.

### 6.1. Scope matrix

| UI action | Target | Systems that must act |
|---|---|---|
| **Log out of this application** | End current RP session | RP server session/cookie/BFF token store |
| **Log out of SSO** | End related OP session | OP end-session flow, RP logout mechanisms per policy |
| **Log out of this device** | End sessions/grants bound to that device | RP, AS device/session binding, and on-device credentials |
| **Log out of all devices** | Invalidate all user sessions/grants within defined scope | AS/OP/RPs, epoch/revocation propagation, other devices |
| **Disconnect third-party app** | Revoke specific client's grants/tokens | AS authorization grant, refresh tokens, and access token enforcement if required |
| **Logout due to suspected takeover** | Block all lingering credentials and sessions | Security epoch, revocation, session invalidation, reauthentication/step-up |

**A single post-logout redirect cannot cover every scope without underlying mechanisms.** Logging out on a laptop, for example, does not automatically log out Alice's mobile app.

### 6.2. Scope of OIDC sessions and clients

A user may be signed into several apps:

~~~text
OpenID Provider:
    OP session P1: Alice on Chrome.

Shop Web:
    RP session S1: Alice on Chrome.

Helpdesk:
    RP session S2: Alice on Chrome.

Shop Mobile:
    RP/OS session M1: Alice on a different phone.
~~~

RP-Initiated Logout from Shop Web can ask to end **P1**, and the OP can notify RPs per supported logout specs/profiles. Yet **M1 on another device** is not guaranteed to end just because a redirect happened in Chrome.

If the system requires "all devices", a **user-wide session/grant revocation policy** enforceable and verifiable across devices/regions is needed.

### 6.3. Logout does not mean deleting user data

Ending sessions and revoking tokens **does not automatically erase** business data like orders, transactions, or profiles. If "delete account/data" is needed, that is a separate workflow with its own permissions, retention rules, and safeguards against accidental loss.

A `/logout` API must not wipe business records or audit logs in the name of "clean logout".

## 7. Local RP logout before redirect: reducing browser dependency

In many web apps with server sessions, a pragmatic policy is **invalidating the local RP session on the server before or when issuing the redirect to the OP**, then sending the browser to the OP end-session endpoint.

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant RP as Shop Web
    participant OP as OpenID Provider
    U->>B: Click Log out
    B->>RP: POST /logout + CSRF token
    RP->>RP: Invalidate local session S1, clear cookie
    RP->>RP: Record local logout result
    RP-->>B: 302 to OP end_session_endpoint
    B->>OP: Navigate logout request (id_token_hint, state...)
    OP->>OP: Process OP session logout per policy
    OP-->>B: Redirect to post_logout_redirect_uri if valid
    B->>RP: GET /signed-out?state=...
    RP->>RP: Correlate state with pending logout transaction
    RP-->>B: Display accurate known status scope
~~~

**Key insight:** if the browser fails to reach the OP, **S1 has still been invalidated by the RP**. The UI should state accurately "This application's session has ended; SSO sign-out status could not be confirmed", rather than reviving S1 or claiming all systems logged out.

### 7.1. Do not store pending logout state inside the just-deleted session contradictorily

A common bug:

~~~text
1. Save logout_state in HTTP session S1.
2. Invalidate S1.
3. Redirect to OP.
4. /signed-out callback needs S1 to compare state.
=> State is gone -> correlation failure.
~~~

Fixes include:

- Store pending logout transactions in a **short-lived server-side store** separate from the destroyed session, using random one-time state.
- Or use a framework-supported correlation mechanism with a short-lived policy-protected cookie.
- Store minimal metadata such as `state`, `issuer`, `client_registration_id`, `started_at`, `local_logout_done`, `expires_at`; **no** raw access/refresh tokens needed.
- Once the callback arrives and passes validation, **consume** state to stop replay.
- If the callback never arrives, expire the pending record **without reviving the RP session**.

**State is not login authority:** a matching pending logout state must never let a user establish a session or access account data.

### 7.2. Use POST for logout intent where appropriate

For local logout at the RP, use **CSRF-protected POST** when web architecture/state-changing endpoints demand it, rather than letting arbitrary GET links wipe sessions.

Because GET can fire via prefetch, link previews, image tags, or third-party pages, an unchecked state-mutating `GET /logout` risks **logout CSRF**. Logout CSRF can cause disruption, login confusion, and in weak designs aid complex attack chains.

Note: the OP `end_session_endpoint` in RP-Initiated Logout can be accessed via browser navigation/GET per profile. **Never confuse** CSRF-protected POST requirements for *local app logout actions* with the protocol method of *OIDC RP-initiated requests*.

### 7.3. Local logout must stay safe even when OP is slow

Error-prone approach:

~~~text
User clicks Logout
  -> RP redirects to OP
  -> Waits for OP callback
  -> Only then invalidates RP session
~~~

If the OP goes offline, DNS fails, or the user closes the browser tab, **the RP session stays alive**. Instead, define local logout transaction boundaries independent of external callbacks.

In specialized products, logout ordering may differ; if so, document the risks explicitly and guard against dropped browser connections leaving sessions un-invalidated.

## 8. Browser navigation can fail or be spoofed

### 8.1. Possible breakpoints

~~~text
RP invalidates S1 -- OK
RP sends 302      -- OK
Browser -> OP     -- NETWORK ERROR
OP logout P1      -- UNKNOWN
Browser -> RP     -- NEVER ARRIVES
~~~

Safe RP outcome:

- Keep S1 **invalidated**.
- Never auto-mark OP/SSO logout as succeeded.
- Never recreate tokens/sessions in a UI retry loop.
- Offer the user an option to retry completing OP logout or follow profile instructions.
- Log non-sensitive error/timeout metadata for diagnostics.

### 8.2. Callbacks can arrive without a logout request

A user or attacker can type directly:

~~~http
GET /signed-out?state=arbitrary HTTP/1.1
Host: shop.example.com
~~~

If the controller only checks path `/signed-out` and sets `logoutSuccess=true`, it has mistaken a **static page** for a **security event**.

Distinguish:

~~~text
No pending logout state
    -> Generic notice page / invalid request.

Valid pending state, RP session invalidated
    -> Proves local RP logout per server state.

OP logout completion
    -> Claim only to the extent OP/protocol signals truly provide.
~~~

### 8.3. Redirecting to an unintended website

If letting callers pick destinations:

~~~http
POST /logout?returnTo=https://attacker.example/fake-login
~~~

and the RP blindly echoes `Location` to that URL, attackers gain an **open redirect** post-logout to spoof login screens. This is critical because users who just logged out are primed to re-enter passwords.

Solutions:

1. Allow only **registered/allowlisted post-logout redirect URIs** per RP/OP contract.
2. For local return paths, allow only **safe internal relative paths** or explicit allowlists; block `javascript:` schemes, protocol-relative `//`, unknown hosts, and ambiguous encodings.
3. Never trust `Host`/`X-Forwarded-Host` from untrusted sources to build return URLs.
4. Never place access tokens, refresh tokens, client secrets, or session cookies in logout URI queries.
5. Monitor redirect failures without logging raw `id_token_hint` or secret queries.

### 8.4. `state` must bind the exact OP/client

If Shop Web supports multiple OPs:

~~~text
pending logout:
    state = random_unguessable
    expectedIssuer = https://login.company-a.example
    clientRegistration = shop-a
    postLogoutRedirectUri = https://shop.example.com/signed-out
    startedAt / expiresAt
    consumed = false
~~~

Never read an arbitrary `issuer` from callback queries to trust that the request belongs to that OP. Sessions/callbacks must bind to a **trusted-source-selected issuer** to prevent mix-ups.

### 8.5. Even a valid `state` has limits

An unsigned browser redirect can be **replayed** unless state is one-time, or someone may grab the URL from history/logs. Make state random, short-lived, single-use, and free of plaintext secrets. Yet even when matched and consumed cleanly, it **is not a certificate proving all apps on the OP logged out**.

## 9. OIDC Front-Channel Logout: browsers are not 100% reliable channels

**OpenID Connect Front-Channel Logout 1.0** uses the user agent/browser to notify RPs of logout, typically via iframes or requests to registered **`frontchannel_logout_uri`** endpoints.

~~~text
OpenID Provider decides to log out OP session
    |
    v
Browser loads OP logout page
    |
    +--> iframe / request RP A frontchannel_logout_uri
    +--> iframe / request RP B frontchannel_logout_uri
    +--> iframe / request RP C frontchannel_logout_uri
~~~

Notified RPs can terminate matching sessions via their own mechanisms. Still, this is **front-channel** and browser-dependent.

### 9.1. Reasons front-channel may not finish

- Browser closes the tab or navigates away before iframes load.
- Third-party cookie restrictions prevent RPs from seeing the session-identifying cookie.
- CSP, sandboxing, content blockers, or privacy modes block iframes.
- Connections to an RP time out or its domain is down.
- User has multiple sessions and the RP cannot pinpoint which to close.
- An RP returns `200 OK` without actually invalidating its session.

**An OP redirect back to another RP cannot prove all logout iframes ran successfully.** If security requires reliable remote session termination, back-channel/session state or another mechanism is needed.

### 9.2. Never trust an arbitrary unauthenticated HTTP GET

A front-channel logout URI can be requested by any browser. RPs must enforce profile-supported **issuer/session/client parameter** constraints to guard against spoofed or unbound requests. If `GET /frontchannel-logout?sid=...` deletes any attacker-supplied session, it turns into a logout/DoS injection endpoint.

Never put raw bearer access tokens into front-channel queries; while profiles may pass `iss` and `sid`, those are not access tokens and still require proper trust boundaries.

### 9.3. When is front-channel helpful?

Front-channel can assist logout UX across browser-based RPs, provided:

- RPs registered exact URLs.
- Handlers are idempotent.
- Session correlation is safe.
- Tested against third-party cookie blocking/multi-tab setups.
- Timeouts, fallbacks, and uncertain logout states are handled.

**Never pick front-channel as sole proof of "all devices logged out immediately"**.

## 10. OIDC Back-Channel Logout: OP-to-RP backend signals

**OpenID Connect Back-Channel Logout 1.0** lets the OP send a **logout token** to an RP's registered endpoint via server-to-server requests, independent of browser iframes.

~~~mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant RP1 as Shop Web backend
    participant RP2 as Helpdesk backend
    participant S as Session Store
    OP->>RP1: POST /backchannel-logout (logout_token)
    RP1->>RP1: Verify JWT claims/signature/issuer/audience/replay
    RP1->>S: Invalidate sessions matching sid/sub + issuer
    S-->>RP1: Durable session state updated
    RP1-->>OP: HTTP success per contract
    OP->>RP2: POST logout_token (RP2 audience)
    RP2->>RP2: Verify + invalidate RP2 sessions
    Note over OP,RP2: Delivery to RP1 does not prove RP2 completed
~~~

**Advantage:** RPs can end sessions even when users aren't loading iframes. **Limit:** every RP must register, receive, verify, and enforce logout; delivery/retry/outage issues can still happen, and logout tokens do not auto-revoke OAuth access tokens at RSs.

### 10.1. Logout tokens have dedicated formats and semantics

**Illustrative** payload:

~~~json
{
  "iss": "https://login.example.com",
  "aud": "shop-web",
  "iat": 1893492000,
  "jti": "logout-event-A83c",
  "sid": "op-session-529",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
~~~

This is an unsigned sample JWT payload. The Back-Channel Logout spec mandates claims/constraints including `iss`, `aud`, `iat`, `jti`, `events`, and at least one of `sub` or `sid` per profile. **Logout tokens must not contain `nonce`**; if `nonce` appears, treat the token as invalid per spec.

An RP must:

1. Verify **signature, issuer, audience, timestamps/context**, and trusted OP algorithms/keys.
2. Verify `events` holds the exact spec-required logout event; never treat an arbitrary JWT with a `sid` field as a logout token.
3. Reject `nonce` in logout tokens per profile.
4. Check `jti` against replay with appropriate TTL/retention.
5. Bind `sid`/`sub` strictly to **issuer and RP-registered/linked sessions**, never using user email or raw self-asserted session IDs as authority.
6. Invalidate exact matching sessions and write audits.
7. Return response only after achieving implementation commit/processing guarantees, rather than acking first and dropping the event.

### 10.2. `sid` is neither a session cookie nor `sub`

- **`sub`**: subject identifier of the End-User at the OP.
- **`sid`**: session identifier per OIDC logout/session profile, identifying RP sessions linked to an OP session.
- **RP server session ID**: Shop Web's internal ID, which may differ from `sid`.

Mapping example:

~~~text
issuer: https://login.example.com
sub: alice-123
sid: op-session-529
    |
    +--> Shop Web local session S1
    +--> Shop Web local session S2 (if profile/session model permits)
~~~

Never use `sid=op-session-529` directly as Alice's DB primary key. Upon receiving a `sid`-based logout token, locate exact linked sessions rather than wiping arbitrary sessions sharing `sid` under another issuer.

### 10.3. Verified back-channel message ≠ revoked access token

Even after Shop Web handles back-channel logout and invalidates every matching session:

~~~text
Shop Web sessions: INVALIDATED
AS refresh tokens: may remain unrevoked
Orders API JWT T1: may remain unexpired
~~~

Thus, if requirements say "logout makes APIs block T1 immediately", add **OAuth revocation/propagation** or RS session/grant state checks.

### 10.4. Do not claim absolute delivery guarantees

The OP sends logout tokens over the network; an RP may be offline or error out. Retries/monitoring per contract and idempotent RP handlers are needed. **Never treat an OP logout success redirect as proof all back-channel logout recipients processed it**, absent dedicated verifiable protocols/acknowledgements.

## 11. OAuth Token Revocation: blocking refresh does not block access JWTs

**RFC 7009** defines a token revocation endpoint at the Authorization Server. Logout UX can invoke revocation if the app holds tokens/grants to terminate per policy.

### 11.1. Client sends revocation request

~~~http
POST /oauth2/revoke HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_AUTH>

token=<URL_ENCODED_REFRESH_TOKEN>&token_type_hint=refresh_token
~~~

- Over HTTPS; never put tokens in URL queries.
- Confidential clients authenticate per registered method; public clients use distinct bindings without long-lived secrets.
- `token_type_hint` is only an AS lookup hint, not a substitute for token ownership/client binding checks.
- Clients must never revoke another client's tokens just by knowing the token value.
- Access/refresh tokens and client credentials must never be logged raw.

### 11.2. What does RFC 7009 HTTP 200 mean?

Example:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
~~~

RFC 7009 returns **HTTP 200** for valid revocation requests even when the token is invalid, avoiding credential-existence disclosure.

**Therefore, never interpret `200` as "all access tokens are rejected by every RS".** It describes AS endpoint processing per contract, not a distributed acknowledgement from Orders API, Billing API, and all gateways.

### 11.3. Refresh token rotation and token families

~~~text
R1 (ACTIVE) --refresh--> R2 (ACTIVE)
R1 (USED)
   |
   +-- reusing R1 after rotation can signal compromise.
~~~

When using refresh-token rotation, logout/revocation may need to invalidate the matching **family/grant**, not just consumed R1. For public clients issued refresh tokens, OAuth 2.0 Security BCP requires rotation or sender constraints per profile to prevent/detect reuse.

Reuse detection demands consistent AS state and atomic concurrency handling; never let refresh retries **resurrect** revoked grants.

### 11.4. Opaque tokens and JWT access tokens post-logout

| Token type/verification | Post-AS revocation | What RS must do to block early |
|---|---|---|
| **Opaque access token, per-request introspection** | Receives `active=false` once state updates | Introspect with matching consistency and check audience/scope |
| **Opaque with positive cache** | Cached `active=true` may linger stale | Cap TTL/invalidate cache |
| **Offline JWT access token** | Signature and `exp` do not auto-change | `jti` denylist, grant/session epoch, state lookup, or wait for `exp` per policy |
| **JWT + revocation events** | AS emits events to RSs | Consumers, cache invalidation, replay/freshness, and fail modes |
| **Sender-constrained access token** | Bare copied string unusable without key/proof | Still need revocation when device/key/grant is compromised |

**Browser logout cannot revoke an already-copied bearer token** while the RS still accepts it. Clearing localStorage tokens is necessary client cleanup, yet does not erase external copies.

### 11.5. OIDC ID token is a login credential, not an access token

`id_token_hint` aids RP-Initiated Logout at the OP, yet **an ID token is neither a refresh nor an access token**, and using it as a logout hint does not automatically revoke OAuth grants.

Never pass an ID token as Bearer to Orders API to "check if logged out"; Orders API must require access tokens with exact issuer/audience/token type.

### 11.6. Revocation scope must be explicit

Suppose Alice uses Shop Web on both a laptop and a phone:

~~~text
laptop grant:  g-L, refresh token R-L
mobile grant:  g-M, refresh token R-M
~~~

If the user asks to "Log out this device", policy can revoke **g-L** while preserving g-M. If asking to "Log out of all devices", revoke **both g-L, g-M**, and any other scoped grants.

Never use `sub=alice` to revoke all client sessions when UX promised single-device logout; conversely, never wipe only one tab's cookie when the user confirmed global logout.

## 12. Revocation propagation: never promise token termination before all RSs update

Once a JWT access token is issued, multiple RSs may validate it offline. To block before `exp`, you can use:

- **Denylist** keyed by `iss + jti`, retained until tokens definitely expire.
- **Grant/session security version** carried in tokens and checked against fresh RS state.
- **Opaque introspection** with tuned cache TTLs/freshness.
- **Event-driven invalidation** via broker/outbox with ordering, idempotency, and replay checks.
- **Short-lived access tokens** capping stale windows alongside blocked refreshes.
- **Hybrid**: online state checks for financial/admin actions, short-TTL offline JWTs for low-risk reads.

~~~mermaid
sequenceDiagram
    actor A as Alice
    participant RP as Shop Web
    participant AS as Authorization Server
    participant E as Event Bus
    participant RS1 as Orders API
    participant RS2 as Billing API
    A->>RP: Request logout and grant revocation
    RP->>AS: POST /revoke or grant revocation per policy
    AS->>AS: Commit grant REVOKED
    AS-->>RP: Revocation response (does not guarantee all RSs)
    AS->>E: GrantRevoked(grantId, version)
    E-->>RS1: Deliver + apply
    RS1->>RS1: Invalidate cache / update deny state
    E-->>RS2: Deliver + apply
    RS2->>RS2: Invalidate cache / update deny state
    Note over RS1,RS2: Only once enforcement completes is there evidence for that scope
~~~

### 12.1. Milestones that must not be equated

~~~text
t0: user clicks Logout
t1: RP session invalidated
t2: AS commits grant revoked
t3: AS publishes revocation event
t4: RS A applies new state
t5: RS B applies new state
t6: probe request rejected across all scoped RSs
~~~

A `/signed-out` screen can appear at **t1** before **t5 happens**. If UI only verified local logout, state just that.

### 12.2. Freshness budgets and validity during network faults

For example, a financial service requires "all approval actions with revoked tokens blocked within the freshness budget".

The system must measure:

- AS commit → event publish latency.
- Broker/consumer lag and state apply per RS.
- Introspection positive cache TTL.
- Replica staleness and multi-region replication.
- Reconnecting RSs/event gaps.
- Behavior when state cannot be verified: fail closed, hard serve-stale window, or risk-accepted fail open.

If a region partitions for 15 minutes and keeps honoring cached `grant=ACTIVE` indefinitely, you cannot promise sub-10-second revocation. Enforce freshness deadlines/readiness/fallbacks **and measure at enforcement points**.

### 12.3. BFF sessions differ from API tokens

With a **Backend for Frontend (BFF)**:

~~~text
Browser:
    holds only session cookie (HttpOnly, Secure...).

BFF:
    stores OAuth tokens in server-side token store.

Orders API:
    receives access tokens from BFF.
~~~

Logout can reliably invalidate browser sessions and wipe the BFF token store. Still, previously leaked access token copies need RS revocation/expiry. The BFF must also prevent races where background refreshes mint new tokens/sessions mid-logout.

## 13. Logout outcomes: evidence-backed states instead of a single boolean

A backend should track **completed steps** distinctly using an internal state machine:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED: User confirms logout
    REQUESTED --> LOCAL_ENDED: RP invalidates session
    LOCAL_ENDED --> OP_REQUESTED: Build RP-Initiated Logout redirect
    OP_REQUESTED --> RETURNED: Browser reaches valid post-logout URI
    OP_REQUESTED --> OP_UNKNOWN: Timeout/browser never reaches OP
    RETURNED --> LOCAL_CONFIRMED: Check pending state + local state
    LOCAL_CONFIRMED --> TOKEN_REVOKE_PENDING: Token/grant revoke unverified
    TOKEN_REVOKE_PENDING --> TOKEN_REVOKE_COMMITTED: AS recorded revoke per contract
    TOKEN_REVOKE_COMMITTED --> RS_PROPAGATED: RS enforcement confirmed if measured
    OP_UNKNOWN --> LOCAL_CONFIRMED: RP session remains invalidated
~~~

This is an **illustrative observability model**, not a standard OIDC state machine. Revocation order can run **before/concurrently** with OP redirects rather than strictly linearly as drawn. Some states may lack verifiable evidence.

### 13.1. Distinguishing `requested`, `observed`, and `verified`

| Artifact | What can be asserted? | What cannot be asserted |
|---|---|---|
| User clicks Logout button | User expressed intent | Session was deleted |
| Backend invalidates S1 and commits | S1 no longer accepted by RP per design | OP session closed |
| Browser receives 302 | RP requested navigation | Destination processed logout |
| Browser returns with matching state | Callback correlates to prior request | All OP/RP/RS processed |
| RP receives valid logout token and commits | RP executed session logout within token scope | AS revoked T1/R1 |
| AS `/revoke` replies success | Revocation request handled per AS contract | Token T1 definitely blocked by Orders API |
| RS probe rejects T1 post-revoke | That RS/probe path blocked T1 | All other paths, regions, and credentials blocked |

### 13.2. UX design that never over-promises

**Evidence-backed message when only local logout completed:**

> You have signed out of Shop Web on this browser. Sign-out status at other applications and devices has not been confirmed.

**When OP logout request did not complete:**

> Your Shop Web session has ended. We could not confirm sign-out at your login provider; you may finish SSO sign-out per instructions.

**When the user chose all-device logout while propagation continues:**

> Your request to sign out all devices has been recorded. Some sessions or tokens are still being invalidated per system policy.

These sentences are **sample copy**, appropriate only when backed by matching states. Never say "completely revoked" solely from an HTTP 302/200.

### 13.3. Never treat `/signed-out` as a "verify logout" API

Wrong:

~~~java
// WRONG: anyone hitting this URL marks everything logged out.
@GetMapping("/signed-out")
public String signedOut() {
    currentUser.setGlobalLogoutSucceeded(true);
    return "All devices logged out";
}
~~~

Because this is an unauthenticated GET with no state validation, attackers/bots can trigger the path, corrupt audits, or mislead users. The endpoint must strictly **render** state already verified by the backend inside a valid pending logout transaction.

### 13.4. An unknown outcome may be the most honest result

If the OP offers no trustworthy confirmation mechanism for the desired logout scope, UI can state **"SSO status could not be verified"**. Representing real uncertainty is sound security UX, not a bug. Never invent `logoutConfirmed=true` just because "the browser visited the OP".

## 14. Java/Spring Security: RP-Initiated Logout does not mean global revocation

Spring Security supports OIDC logout for **OAuth2 Login/Relying Party** apps. `OidcClientInitiatedLogoutSuccessHandler` directs user agents to the OP's `end_session_endpoint` when advertised.

### 14.1. OIDC client registration

~~~yaml
# application.yml - example OIDC client on Shop Web backend
spring:
  security:
    oauth2:
      client:
        registration:
          shop:
            provider: company
            client-id: shop-web
            client-secret: ${OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          company:
            issuer-uri: https://login.example.com
~~~

Example is for a **confidential web backend**; never put client secrets in SPAs/browsers. Production requires verifying issuers, redirect URIs, TLS, Authorization Code + PKCE S256 where applicable, sessions/cookies/CSRF, and token storage.

### 14.2. Configuring the OIDC logout handler

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ShopWebSecurityConfig {

    @Bean
    OidcClientInitiatedLogoutSuccessHandler oidcLogoutSuccessHandler(
            ClientRegistrationRepository registrations) {
        OidcClientInitiatedLogoutSuccessHandler handler =
            new OidcClientInitiatedLogoutSuccessHandler(registrations);

        // Return target after OP processes RP-Initiated Logout.
        // Must have matching registration/allowlist at OP.
        handler.setPostLogoutRedirectUri("{baseUrl}/signed-out");
        return handler;
    }

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            OidcClientInitiatedLogoutSuccessHandler logoutHandler)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public", "/signed-out").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessHandler(logoutHandler)
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

This is an **illustrative configuration** for servlet Spring Security using version-appropriate APIs; check actual dependencies, client logout metadata, and reverse-proxy/base URLs. If using Spring Session's `SESSION` instead of `JSESSIONID`, clean up the **exact cookie name/path/domain** and session store.

**Important note:** this handler performs **OIDC RP-Initiated Logout navigation**. Configuring it **does not mean**:

- The OAuth revocation endpoint was called with refresh tokens.
- All authorization grants were revoked.
- Back-Channel Logout was sent to other RPs.
- Orders API learned JWT access tokens must be blocked.
- The user logged out of all devices.

### 14.3. Observe real local session state

Spring Security includes logout handlers like `SecurityContextLogoutHandler` to clear authentication/invalidate HTTP sessions. Yet apps with custom BFFs, caches, or token stores must clean **their own states**.

Pseudocode design:

~~~java
// Pseudocode: not real Spring Authentication/logout APIs.
LocalLogoutResult endLocalSession(
        VerifiedBrowserSession browserSession,
        LogoutIntent intent) {

    return transaction.run(() -> {
        // Mark session invalid server-side, not just delete cookie.
        sessionStore.revoke(
            browserSession.sessionId(),
            browserSession.securityVersion() + 1);

        // Do not revive session via refresh/login races.
        pendingRefreshStore.disableForSession(
            browserSession.sessionId());

        // Enqueue grant revocation for separate worker if policy requires.
        if (intent.shouldRevokeGrant()) {
            securityOutbox.enqueueGrantRevoke(
                browserSession.grantId());
        }

        return new LocalLogoutResult(
            browserSession.sessionId(),
            true,  // local session ended
            intent.shouldRevokeGrant()  // revoke requested, completion unproven
        );
    });
}
~~~

This sample does not auto-wire Spring LogoutFilter, transactions, or OP redirects. Types are **hypothetical**, yet illustrate the boundary: local session revocation **commits**, grant revocation requests persist durably, and AS/RS progress is tracked separately.

Never destroy the session before grabbing metadata needed for revocation, then call revoke with `refresh_token=null` and **still report global success**. Conversely, never keep a session active merely because a revoke RPC momentarily failed.

### 14.4. A `LogoutSuccessHandler` might only send a redirect

Framework "success handler" naming usually means **action invoked after local logout in the filter chain**, not proof OP logout finished or all tokens were revoked. Often the handler simply writes an HTTP redirect and ends the response.

Never build an "OP logout confirmed" dashboard solely from `OidcClientInitiatedLogoutSuccessHandler` finishing execution; it never waits for all RPs/RSs to confirm.

### 14.5. Backend validates sessions on sensitive endpoints

Example controller permitting only authenticated sessions:

~~~java
@GetMapping("/api/my-orders")
public List<OrderDto> myOrders(Authentication authentication) {
    // Framework authentication must resolve from a still-valid
    // session/credential, never stale UI info held in a tab.
    VerifiedActor actor =
        principalMapper.fromCurrentValidatedAuthentication(authentication);

    return ordersService.findAccessibleOrders(actor);
}
~~~

Once session S1 is revoked, later requests carrying cookie S1 must fail to produce valid authentication. Even with a valid session, the service must still check **tenant/ownership/action**; logout never replaces business authorization.

## 15. Java: Back-Channel Logout handler must verify the logout token

RPs can be configured at the OP to receive Back-Channel Logout over a separate HTTPS endpoint. Requests typically pass **`logout_token`** in a form body, unlike authorization callbacks.

~~~http
POST /oidc/backchannel-logout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

logout_token=<SIGNED_LOGOUT_JWT>
~~~

**Never accept any random JWT carrying `sid`**, and never take `sub`/`sid` directly from an unverified JSON body to delete someone else's session.

### 15.1. Logout token verification pipeline

~~~java
// Pseudocode: types below are application components,
// not built-in Spring Security APIs.
void processBackChannelLogout(
        String rawLogoutToken,
        TrustedOidcRegistration registration) {

    VerifiedLogoutToken logout = logoutTokenVerifier.verify(
        rawLogoutToken,
        registration.expectedIssuer(),
        registration.clientId(),
        registration.trustedSigningKeys(),
        registration.allowedAlgorithms());

    // Verifier must check iss/aud/iat/jti/events and spec constraints;
    // valid sub or sid present; NO nonce.
    require(logout.events().contains(
        "http://schemas.openid.net/event/backchannel-logout"));
    require(logout.subject() != null || logout.sessionId() != null);
    require(!logout.hasNonce());

    transaction.run(() -> {
        if (!logoutReplayStore.markSeenOnce(
                registration.issuer(), logout.jwtId())) {
            return; // duplicate: idempotent
        }

        List<LocalSession> sessions = sessionStore.findMatching(
            registration.issuer(),
            registration.clientId(),
            logout.subject(),
            logout.sessionId());

        for (LocalSession session : sessions) {
            sessionStore.invalidate(session.id());
        }
    });
}
~~~

`verify` must enforce **full** validation per the Back-Channel Logout spec and registered RP profile: signature, issuer, audience, algorithm/key source, events, `iat`/freshness policy, `jti` replay, and `sub`/`sid` semantics; never let app code check only `events` and assume the token is trusted.

### 15.2. Idempotency and consistency across nodes

When the OP retries the same logout token:

~~~text
POST #1: logout_token jti=evt-101  -> invalidates S1.
POST #2: logout_token jti=evt-101  -> replay/duplicate.
~~~

Handlers need replay protection and must avoid repeating dangerous side effects. If the OP timed out after the RP committed, retries must never **reactivate** the session. Session stores/checkpoints require appropriate persistence/consistency across RP nodes.

Never `ack` the request before saving session-state updates unless backed by durable outbox/recovery; crashing right after ack fools the OP into thinking logout succeeded while S1 stays active.

### 15.3. `sid` may be omitted per profile; scope properly

Logout tokens can carry `sid`, `sub`, or both per spec and registration:

- If `sid` is present, RP maps OP session to matching local sessions.
- If only `sub` is present, RP scopes that subject's sessions by issuer/client and profile.
- Never use email as user identity instead of `iss + sub`.
- Never take raw `sid` from public queries as authority to revoke arbitrary local sessions.
- If the RP cannot safely identify affected sessions, **never delete randomly** or claim full execution; log errors/audits and follow policy.

### 15.4. Back-channel blocks RP sessions, yet RS still needs revocation policies

After RP session S1 is invalidated, JWT T1 sent to Orders API may still pass offline validation. Thus, when security requires **immediate access termination**, Back-Channel Logout must trigger AS grant/session revocation or RS state checks by design; never treat a JWT logout token as an automatic expiration command for all OAuth access tokens.

## 16. Avoiding automatic re-login after logout

A confusing UX symptom:

~~~text
Alice clicks Logout in Shop Web.
Shop Web invalidates local S1.
Alice opens /account again.
Shop Web redirects to OP with OIDC authorization request.
OP SSO session P1 remains active.
OP returns new authorization code without asking for password.
Shop Web creates local session S2.
~~~

This is **not necessarily a Spring bug**: local logout and OP SSO sessions are distinct states. Ending only local S1 allows fast re-login if the OP session stays alive.

### 16.1. Separate three user expectations

1. **"Log out of this application"**: S1 ends; revisiting the app may SSO-login if OP keeps a session.
2. **"Log out of login provider"**: requires real OP logout via RP-Initiated Logout/profile.
3. **"Log out all devices"**: requires global session/grant revocation per scope and confirmation policy.

Do not "fix" this by deleting all OP sessions across all devices when the UI only asked to exit one app.

### 16.2. `prompt=login` does not prove old sessions logged out

OIDC defines parameters like `prompt=login` to ask the OP to reauthenticate per profile. Useful in certain flows, yet:

- Does not prove old sessions were revoked.
- Does not revoke issued bearer access tokens.
- Does not automatically block stolen refresh tokens.
- Does not replace RP/session invalidation and resource authorization.

Similarly, a `prompt=none` outcome depends on cookies/browser policies, so **never use it alone as proof of global logout**.

### 16.3. Mobile/SPA and multi-layer logout

For native/mobile apps or SPAs:

- Delete credentials from secure storage or client memory per architecture.
- Revoke refreshes/grants when policy demands and technology supports.
- Launch OP logout through browser/system browser per profile.
- Block sessions/tokens on backend/RS where security requires.
- Keep bearer tokens out of app backups, crash logs, or deep links.

For native apps, the browser/system SSO session and application session can be independent. **A redirect/deep-link back to the app does not prove another browser's cookies were deleted**.

## 17. HTTP statuses and errors: never turn timeouts into fake success

### 17.1. Which signal means what?

| Signal | Valid conclusion | Cannot conclude |
|---|---|---|
| RP `302 Location` to OP | Browser was instructed to go to OP | OP session ended |
| OP `302` back to RP | OP navigated user agent per contract | All RPs and RSs revoked |
| RP `/signed-out` returns 200 | Page rendered successfully | Tokens and OP/RS sessions invalidated |
| RP local session record = REVOKED | RP rejects S1 per its store | R1/T1 were revoked |
| AS `/revoke` returns 200 | Revocation request processed per RFC 7009 | JWT T1 is rejected by all RSs |
| RP back-channel endpoint returns 200 | Handler acked processing per contract | All other RPs processed it |
| RS introspection `active=false` | Token inactive per AS in check context | All other caches updated |
| Orders API rejects T1 post-revoke | One enforcement path blocked T1 | All APIs/regions/credentials blocked |

### 17.2. Network timeout scenario

~~~text
RP calls AS to revoke R1.
AS commits REVOKED.
Return response times out.
RP doesn't know whether AS committed.
~~~

**Never** declare "revocation failed" or "revocation fully succeeded" solely from a timeout. It is an **unknown outcome**. Revoke operations are designed to be idempotent where applicable; clients/backends can perform controlled retries or query status via trusted channels if contracted.

Crucially, a timeout must never **revive the local RP session** or regenerate refresh tokens.

### 17.3. Responses must not leak session info

Never return:

~~~json
{
  "logout_error": "User alice@example.com still has refresh token R1=...",
  "active_session_cookie": "...",
  "access_token": "..."
}
~~~

When informing users of outcomes, use concise descriptions free of raw tokens/refresh tokens/session IDs or details about other devices outside the user's authorized view. Log detailed metadata per security policies.

### 17.4. Enforce local logout even when remote logout is unavailable

A workflow should preserve invariants:

~~~text
If RP committed S1 invalidation
    -> Never re-enable S1 because remote logout failed.

If OP/AS revocation is unverified
    -> Monitor, retry, or alert per policy.

If RS hasn't converged on revocation state
    -> Never promise "all access tokens blocked".
~~~

**Failing open** when AS/RS state cannot be verified lets revoked tokens continue working. Sensitive actions need fail-closed behavior or hard freshness bounds, not just a logout banner.

## 18. Designing safe callbacks and logout states

A post-logout page is normally a **public page** since the user just lost their login session. This makes UX sense yet poses a question: which **security statuses can a public page verify** without relying on an invalidated session?

### 18.1. A pending logout table separate from sessions

Illustrative schema:

~~~sql
CREATE TABLE pending_logouts (
    id VARCHAR(64) PRIMARY KEY,
    correlation_key_hash VARCHAR(128) NOT NULL UNIQUE,
    issuer_id VARCHAR(256) NOT NULL,
    client_registration_id VARCHAR(128) NOT NULL,
    local_session_ref VARCHAR(128) NOT NULL,
    local_session_revoked BOOLEAN NOT NULL,
    op_request_initiated BOOLEAN NOT NULL,
    grant_revocation_status VARCHAR(32) NOT NULL,
    started_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    callback_consumed BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

This is **not a mandatory OIDC schema** and omits full business columns, indexes, consent, or retention. `correlation_key_hash` can be a keyed HMAC over random state; if storing raw state, apply strict access controls/TTLs.

**Never store raw refresh tokens, access tokens, cookies, or ID tokens in this table.** If needed to call revocation endpoints, keep credentials in a separate protected token store managed with a secure lifecycle.

### 18.2. Initiating logout

~~~java
// Pseudocode: types represent illustrative app components.
LogoutRedirect beginLogout(
        VerifiedBrowserSession browser,
        LogoutScope requestedScope) {

    LogoutState state = secureRandomState.create();

    transaction.run(() -> {
        sessionStore.invalidate(browser.sessionId());
        pendingLogoutStore.create(
            state.hmacLookupKey(),
            browser.oidcIssuer(),
            browser.clientRegistration(),
            browser.sessionId(),
            true, // LOCAL_SESSION_ENDED
            requestedScope,
            clock.instant().plusSeconds(180));

        if (requestedScope.includesGrantRevoke()) {
            securityOutbox.requestGrantRevocation(
                browser.grantReference());
        }
    });

    browserCookiePolicy.expireSessionCookie();
    // OP URL comes from trusted discovery/registration, never caller input.
    return oidcLogoutUriBuilder.forTrustedIssuer(
        browser.oidcIssuer(),
        browser.clientRegistration(),
        state.value(),
        browser.idTokenHintReference());
}
~~~

**Do not compile this directly** as Spring APIs. `browserCookiePolicy.expireSessionCookie` behavior on the HTTP response must integrate into the filter/controller pipeline; `idTokenHintReference` references protected data rather than browser-supplied URLs. Application logout layers must ensure local state changes commit before issuing the redirect.

### 18.3. Handling callbacks from post-logout URI

~~~java
// Pseudocode: this GET does not log out additional sessions.
LogoutView postLogoutLanding(String receivedState) {
    if (receivedState == null || receivedState.isBlank()) {
        return LogoutView.genericSignedOutPage();
    }

    PendingLogout tx =
        pendingLogoutStore.findByHmacState(receivedState);

    if (tx == null || tx.isExpired() || tx.callbackConsumed()) {
        return LogoutView.genericSignedOutPage();
    }

    pendingLogoutStore.consumeCallbackOnce(tx.id());

    // Safe to show local success since store holds evidence of local revoke.
    // Callback is not proof OP revoked all grants/tokens.
    return LogoutView.forVerifiedLocalResult(
        tx.localSessionRevoked(),
        tx.grantRevocationStatus());
}
~~~

Safety notes:

- **GET must not re-mark `session=REVOKED` just from receiving state.** Local logout already occurred earlier.
- **Never flip `grantRevocationStatus` to CONFIRMED** solely from the callback.
- Enforce random, one-time, TTL-bounded state; block direct calls and replays.
- Bind issuer, client registration, and request context on the pending record; never trust self-declared issuers from callbacks.
- Avoid exposing other users' sessions on public pages; showing details requires proper authentication/authorization.

### 18.4. Never turn logout status into an oracle

An endpoint:

~~~text
GET /logout-status?sessionId=someone-elses-id
~~~

returning JSON with user email, device lists, refresh-token state, or token IDs leaks data. Even post-logout, session/grant metadata stays sensitive. A status endpoint should:

- Accept only a very short-lived random one-time correlation token.
- Return **minimal** UX metadata, no PII/credentials.
- Guard against enumeration/rate limits over TLS.
- Never let correlation tokens authorize arbitrary session revocation.
- Require **authenticated account settings** rather than public callbacks when users view device/grant history.

### 18.5. Never use callbacks to "confirm full logout"

Clear separation:

~~~text
Local session:
    authoritative RP session store.

OP SSO:
    OP protocol + OP-provided state source per contract.

Refresh grant:
    AS grant/token store and revocation receipt.

Access token:
    RS introspection/denylist/epoch and enforcement observation.

Browser callback:
    navigation/correlation signal only.
~~~

Each boundary requires **its own evidence** if the product truly wants to confirm that status.

## 19. Threat model: when redirects become fake security signals

| Flaw or attack | What happens | Primary control |
|---|---|---|
| **Fake callback** | Attacker visits `/signed-out` directly for fake success | Pending one-time state + server evidence |
| **State replay** | Reusing old callback URL | CSPRNG, TTL, consume-once, request binding |
| **Open redirect** | `/logout?returnTo=evil.example` sends user to fake login | Registered post-logout URIs and local path allowlists |
| **Logout CSRF** | External site triggers `GET /logout` deleting session | State-changing logout intent via POST/CSRF per architecture |
| **Browser navigation failure** | RP 302 never reaches OP | Local session invalidation independent of OP callback |
| **OP session stays alive** | User silently re-logins after local logout | Profile-compliant RP-Initiated Logout, accurate scope UX |
| **Front-channel iframe blocked** | Other RPs miss logout signal | Back-channel/session state/fallbacks, never promise global |
| **Back-channel forgery** | Attacker posts forged JWT/JSON with `sid` | Verify signed logout token and issuer/audience/events |
| **Back-channel replay** | Logout token resent | `jti` replay protection, idempotency |
| **Cross-issuer `sid` collision** | Wrongly logs out another OP's session | Bind `iss + sid/sub + RP client` |
| **Cookie path mismatch** | Browser keeps sending session cookie | Delete exact name/domain/path; server invalidate |
| **Session token cache** | Cookie deleted while BFF retains refresh token | Sync BFF token store/revocation |
| **Unexpired JWT remains valid** | RS keeps accepting stolen access token | Denylist/epoch/introspection or expiry policy |
| **Stale opaque introspection** | Cached `active=true` post-revoke | TTL/invalidation/state freshness |
| **Refresh family stays alive** | Client/attacker keeps obtaining new tokens | AS revokes exact grant/family and reuse detection |
| **Refresh/logout race** | Refresh mints new token post-logout | Atomic grant/session versions and issue-time checks |
| **Logging out whole user for one device** | Over-broad deletion causing DoS | Scope/grant/device binding |
| **Logging out one device when user chose all** | Other sessions persist | Global policy and convergence checks |
| **Key compromise misses JWKS cache** | RS keeps trusting leaked key | Emergency key invalidation + propagation |
| **Cross-tenant logout** | User A requests deleting tenant B session | Caller authority + tenant/session binding |
| **`id_token_hint` leaked in logs** | Metadata/claims in ID token harvested | URL logging redaction, TLS, short token lifetimes |
| **Wrong authorization post-logout** | Active access token reads Bob's data | Token validation and resource-level authorization |

### 19.1. `id_token_hint` and data in logout URLs

In RP-Initiated Logout, `id_token_hint` is often passed in redirects to the OP. **ID tokens are not access tokens**, yet still carry personal claims that can enter browser history, proxy logs, or telemetry if URLs are captured.

Reduce risk:

- Send only to a **trusted OP `end_session_endpoint`** taken from verified metadata.
- Never log full `Location`, query strings, or raw ID token hints.
- Set sensible `Referrer-Policy` headers and omit third-party scripts on sensitive pages.
- Never put access/refresh tokens, client secrets, or session cookies in logout URLs.
- Never let `post_logout_redirect_uri` act as an open redirect.
- Protect tokens in server-side stores rather than pasting into support debug tickets.

Do not arbitrarily drop `id_token_hint` if the OP requires it to identify the exact session/client. Follow the **OP profile and threat model**.

### 19.2. Logout and stolen credentials

If an attacker copied an access token prior to logout:

~~~text
RP cookie invalidated: YES
OP session ended: YES
Attacker still has bearer access token T1: YES
RS validates T1 offline until exp: YES
~~~

As a result, the attacker can still call APIs unless the RS enforces early revocation controls. That is why **logout UI and security incident response cannot replace token lifecycle policies**.

### 19.3. Forbid session resurrection from restore/replication lag

A local session might be revoked at the primary store while a node reading an old replica sees ACTIVE. If logout demands rapid blocking, enforce **consistency/epochs** across session stores and load balancers:

~~~text
Node A: S1 REVOKED version=5.
Node B: replica cache S1 ACTIVE version=4.
Node B receives request with cookie S1.
~~~

Node B must refuse S1 if freshness policy requires version 5. Strategies: read authoritative state, cache invalidation, monotonically increasing security epochs, fail closed on overly stale state.

### 19.4. Never let logout errors grant higher privileges

If a service holds a service token stronger than Alice's, never handle logout cleanup by "temporarily issuing a service token to the browser" for retries. Keep service credentials strictly at the server-side boundary, constrain actions, and audit. **Logout failures never justify bypassing authentication/authorization.**

## 20. Test matrix: browser return cannot be the sole criterion

A sound test suite must verify **actual state** at RP, OP, AS, and RS where observable, rather than asserting `302 Location` or `"Signed out"` HTML alone.

### 20.1. Local RP sessions and cookies

| Scenario | Expected behavior |
|---|---|
| User submits valid POST `/logout` with CSRF token | RP invalidates current server-side session and clears cookie properly |
| Browser fails to reach OP due to network drop post-302 | Local session stays **invalidated** |
| Cookie cleared in browser while server session record stays ACTIVE | **Test fails**: stolen cookie remains usable |
| RP invalidates session yet deletes wrong cookie name/path/domain | Server still rejects old session; fix cookie cleanup |
| Browser resends old S1 cookie post-logout | Protected requests rejected |
| Two tabs share S1; tab A logs out | Tab B cannot access protected APIs with S1 |
| In-flight request in tab B when logout happens | Blocks session/token reactivation violating policy |
| Browser hits Back to cached private page | Does not expose sensitive data against cache policy |
| Local logout invoked twice | Idempotent or handled safely without reviving state |
| External-site GET `/logout` | Executes no state-changing logout violating CSRF policy |
| RP session uses `HttpOnly` cookie | Frontend needs no cookie read access to invalidate |
| User logs out device A | Session B untouched if UX/policy scopes only A |

### 20.2. RP-Initiated Logout and post-logout redirect

| Scenario | Expected behavior |
|---|---|
| OP has trusted `end_session_endpoint` | Handler redirects to discovered/registered endpoint |
| Unregistered `post_logout_redirect_uri` at OP | OP rejects or handles per contract; RP never assumes logout succeeded |
| Direct visit to `/signed-out` callback | Never flags OP/token global success |
| Callback carries mismatched `state` | Never matches pending request |
| Callback reuses consumed state | Correlation/replay rejected |
| Expired state | Never mutates session/grant state |
| Valid state while refresh token unrevoked | UI reports only evidenced status; never claims token revoked |
| Browser gets 302 then closes tab | Local RP session invalidation does not wait on callback |
| OP logout succeeds while redirect callback times out | Local session stays ended; OP status remains unverified at RP |
| OP session remains active post-local logout | UI avoids claiming global logout; subsequent re-login per OP policy possible |
| OP lacks end-session metadata | Uses clearly scoped fallback, never guesses `/logout` |
| Caller passes `returnTo=https://attacker.example` | No open redirect |
| Spoofed untrusted `X-Forwarded-Host` | Never alters trusted post-logout domain |
| ID token hint logged inside full `Location` header | Security/privacy test fails |

### 20.3. Front-channel and back-channel

| Scenario | Expected behavior |
|---|---|
| Browser blocks third-party iframes | Front-channel uncertain to reach RP; no fake global success |
| Front-channel logout URI gets mismatched session/issuer request | Never logs out another user's session |
| Back-channel receives logout token with bad signature | Rejected |
| JWT with untrusted `iss` | Rejected |
| JWT `aud` targeting another client | Rejected |
| Logout token missing spec-valid `events` | Rejected |
| Logout token includes `nonce` | Rejected per Back-Channel Logout spec |
| Logout token missing both `sub` and `sid` | Rejected |
| Logout token invalid/missing `iat` or `jti` | Rejected per spec |
| Logout token has `sid` from another OP | Never invalidates sessions of wrong issuer |
| Valid `sid` logout token | Invalidates exact RP sessions bound to OP session |
| Valid `sub` logout token when profile permits | Handles scoped subject sessions per policy |
| Same `jti` sent twice | Idempotent/replay-safe |
| RP commits logout yet response times out; OP retries | Never revives session, safe retry |
| RP node crashes post-receipt pre-commit | Never reports completion without persisted state |
| One RP misses logout because offline | Retries/monitoring/fallbacks exist; never claims all logged out |

### 20.4. OAuth grants, refresh, and access tokens

| Scenario | Expected behavior |
|---|---|
| RP logs out without revoking R1 | Test confirms R1 may remain valid per policy, never assuming automatic death |
| AS processes R1 revocation | Refreshing with R1 mints no new tokens once revoked |
| RFC 7009 returns 200 for non-existent token | Never infers token existed or RS updated |
| Client A attempts revoking Client B's token | AS blocks cross-client revocation |
| R1 rotated to R2 before logout | Family/grant handled per policy without missing R2 |
| Two refreshes race with logout | Never mints new tokens from revoked grants against policy |
| Unexpired JWT access token after local/OP logout | May stay valid without early revocation control; test matches contract |
| JWT `jti` denylisted | RS rejects within freshness budget |
| Opaque access token `active=false` post-revoke | RS rejects |
| Introspection cache held `active=true` pre-revoke | Cache expires/invalidates within SLA |
| RS in region B misses revocation event | Fails per policy rather than silently allowing past freshness budget |
| `client_credentials` workload token unrelated to user session | Never arbitrarily revoked just because Alice logged out |
| Token with Billing API audience sent to Orders API | Rejected even if not denylisted |
| Valid token yet user lacks permission on order | Rejected per resource authorization |

### 20.5. Distributed and fault testing

1. Create a test user, at least two RP sessions, and two unexpired test access tokens.
2. Call local logout on one RP and verify the server session is inaccessible.
3. Intentionally drop the browser right after HTTP 302 to OP; confirm local logout **still holds**.
4. Simulate OP retaining an SSO session; confirm UX and re-login match profile.
5. Send forged `/signed-out` callbacks or replayed states; verify grants remain unchanged.
6. For Back-Channel Logout, send valid logout token fixtures alongside bad signature/audience/events/sid variants.
7. For grant revocation, confirm refresh tokens are blocked and measure RS access-token rejection time against SLO.
8. Simulate stale positive introspection caches, paused brokers, consumer restarts, and multi-region setups.
9. Verify no internal API route bypasses the gateway to accept revoked bearer tokens.
10. Verify logs/errors/redirects contain no raw access/refresh/ID tokens or session cookies.

Tests must use **dedicated fixtures**—never use production credentials to test replays or log leaks.

## 21. Reasoning exercises

### Scenario A — Returning to the "Signed out" page

Alice clicks logout. Browser arrives at `/signed-out?state=s1` and displays success. Backend lacks a refresh-token revocation step.

**Question:** Can we claim the refresh token is invalidated?

**Answer:** No. Redirects and state do not replace AS token revocation outcomes. Claim only verified states like local session invalidation.

### Scenario B — Cannot reach the OP

Shop Web invalidates S1 and returns 302 to OP, yet the browser loses network connectivity.

**Question:** Should S1 be restored so the user can try logging out again?

**Answer:** No. Terminated local sessions must remain blocked. You may guide the user to retry finishing SSO logout, never reviving an old session because remote logout failed.

### Scenario C — Fake callback

An attacker calls `https://shop.example.com/signed-out?state=random` and an API log marks `globalLogout=true`.

**Question:** What went wrong?

**Answer:** The endpoint trusted an HTTP GET and self-supplied query string to mutate security state. Pending one-time state, server-side evidence, and never treating callbacks as revocation proof are required.

### Scenario D — State matches perfectly

The browser returns with a valid, unused, unexpired state.

**Question:** Does this prove the OP sent logout tokens to every RP?

**Answer:** No. It only correlates the browser return; it confirms neither front/back-channel delivery nor RS token enforcement.

### Scenario E — Two apps sharing SSO

Alice logs out of Shop Web, yet Helpdesk keeps RP session S2 because the browser blocked front-channel iframes.

**Question:** Can this happen?

**Answer:** Yes. Browser-based logout delivery faces third-party cookie/iframe limits. Back-Channel Logout or reliable session-state mechanisms are needed if broader SSO logout is required.

### Scenario F — ID token hint in URLs

Security logging records the full `Location: https://login.example.com/logout?id_token_hint=...`.

**Question:** Should full URLs be logged?

**Answer:** No. ID token hints are not access tokens yet carry sensitive claims; URL query redaction and restricted logging are required. Never place refresh/access tokens or client secrets into logout URLs.

### Scenario G — Cookie already deleted

Browser has no `SESSION` cookie left, yet an attacker holds a copy of the old session cookie and the server store remains ACTIVE.

**Question:** Can the attacker keep using it?

**Answer:** Yes. Browser-side cookie deletion is insufficient. The RP must invalidate the session on the server, enforce versions/epochs where needed, and check every request.

### Scenario H — Another tab still displays Alice's name

Tab A logs out, Tab B keeps showing the dashboard in memory yet APIs return 401.

**Question:** Did logout fail?

**Answer:** The backend likely blocked the session properly; Tab B holds stale UI state/caches. Sync UX and prevent rendering sensitive data post-logout, without concluding the server session is alive solely from stale UI.

### Scenario I — Immediate re-login

Alice performs local logout from Shop Web and reopens the page; OP retains an SSO session and issues a new login.

**Question:** Why was no password prompt shown?

**Answer:** Local RP logout and OP SSO sessions are separate. If UX requires OP logout, run RP-Initiated Logout per profile rather than only deleting the local session.

### Scenario J — ID token sent as Bearer

A developer sends `id_token_hint` to Orders API in the `Authorization: Bearer` header.

**Question:** How should the API react?

**Answer:** Reject for wrong token type/audience. ID tokens verify OIDC login and aid OP logout; they never replace API OAuth access tokens.

### Scenario K — Refresh R1 still works

Alice selects "Log out all devices", yet the backend only deletes session S1.

**Question:** Does this meet the requirement?

**Answer:** No. A global session/grant revocation policy—covering refresh tokens across scoped devices, propagation, and access token handling—is required; UI must state only observed status.

### Scenario L — JWT T1 still alive

OP session ended and refresh token was revoked, yet JWT T1 has 8 minutes left and Orders API verifies offline.

**Question:** Is this a JWT signature validation bug?

**Answer:** No. T1 remains validly signed. This is the early-revocation limit of offline designs; denylists/epochs/introspection or accepting the `exp` window per policy are needed.

### Scenario M — HTTP 200 from `/revoke`

RP gets HTTP 200 when revoking R1.

**Question:** Is it guaranteed R1 existed and all access tokens are blocked?

**Answer:** No. RFC 7009 deliberately avoids disclosing token existence on valid requests; the response is not an RS convergence certificate.

### Scenario N — Back-channel token with `sid`

A caller posts JSON `{"sid":"op-session-529"}` to an RP endpoint asking to delete all sessions.

**Question:** Should the RP obey?

**Answer:** No. Back-Channel Logout uses a **verified** Logout Token JWT checking issuer, audience, signature, events, `jti`/replay, and `sid`/`sub` binding; self-declared JSON is insufficient.

### Scenario O — Logout token containing `nonce`

RP receives a JWT with logout claims plus `nonce`.

**Question:** Should it be accepted as a valid logout token because its signature passes?

**Answer:** No per the Back-Channel Logout spec: logout tokens must not contain `nonce`. Valid signatures still require semantic claim and token profile checks.

### Scenario P — OP fails to reach one RP

OP delivers back-channel logout to Shop Web, while Helpdesk returns 503.

**Question:** Can both RP sessions be marked logged out?

**Answer:** No. Retries/monitoring/fallbacks are needed, and never report Helpdesk succeeded without meaningful confirmation.

### Scenario Q — Client specifies `returnTo`

After logout, the RP redirects to an arbitrary address from `returnTo` in the query. An attacker sends a logout link targeting a fake login site.

**Question:** What bug is this?

**Answer:** Open redirect/phishing. Allow only registered post-logout redirect URIs or vetted safe local relative paths; never trust client host headers/queries.

### Scenario R — Mobile app returns via deep link

After opening the system browser for OP logout, a mobile app receives a deep link back and declares "logged out of all devices".

**Question:** What does the deep link prove?

**Answer:** Only navigation back to the app per flow. It does not prove cookies in other browsers, grants, or access tokens on other devices were invalidated.

### Scenario S — Concurrent refresh/logout

A background refresh reads grant ACTIVE, the user clicks logout and AS commits revoke, yet the old refresh request still mints a new access token.

**Question:** Where must this be fixed?

**Answer:** AS must atomically/re-verify grant version at token issuance, BFF stops refreshes on local logout, and RS applies a revocation strategy. Redirects do not stop races.

### Scenario T — User A has same `sid` as User B at another issuer

Two OPs issue `sid=123`; RP receives logout for OP A and uses `sid=123` to delete OP B's session.

**Question:** Why is this wrong?

**Answer:** Session lookup lacked issuer/client binding. Namespace by trusted issuer and profile/session constraints, never a global raw `sid`.

### Scenario U — Valid token yet resource in another tenant

Token remains valid post-local logout with `scope=orders:read`. Attacker tries reading Bob's order in tenant B.

**Question:** Does revocation replace object permission checks?

**Answer:** No. RS must reject on audience/scope/tenant/ownership policy where appropriate; even an ACTIVE token does not grant access to every order.

### Scenario V — OP logout succeeds while client was compromised

User logged out in the browser, yet an attacker previously grabbed refresh token R1 from a crash report.

**Question:** Does the browser redirect block the attacker from using R1?

**Answer:** No. Refresh/grant revocation and rotation/replay defense at the AS are needed, alongside assessing issued access tokens and credential leaks.

### Scenario W — Mistaking HTTP 503 for `invalid_token`

RP calls AS revoke/introspection, times out, and UI claims "token definitely invalidated".

**Question:** What is a more accurate conclusion?

**Answer:** Remote state is unverified; record pending/retry, apply policy fail modes, and show honest messaging. Network errors reveal neither AS commit nor non-commit.

### Scenario X — Logout after losing a device

Alice loses her phone and selects "Log out all". The current OP browser session closes while Shop Mobile retains tokens.

**Question:** Which layers must be checked?

**Answer:** Device/user grants/refresh tokens, RS access-token revocation, mobile session state, and propagation lag. Closing the OP session on a laptop does not guarantee mobile credentials became invalid.

## 22. Playbook: handling cases where logout showed success yet credentials still work

When support/security discovers a user logged out while sessions/tokens remain unexpectedly active, separate **product promises** from **technical evidence**.

### 22.1. Scoping the issue

Capture protected metadata:

~~~text
logoutRequestId
trustedIssuerId
clientRegistrationId
localSessionReference
OPSessionReference (if provided by profile)
authorizationGrantReference
accessTokenId / HMAC fingerprint (never raw token)
refreshFamilyReference
affectedResourceServerIds
localLogoutCommittedAt
OPLogoutRequestedAt
grantRevokedAt
lastRSRevokeAppliedAt
observedDenyAt
~~~

Never put raw refresh/access/ID tokens, cookies, or client secrets into tickets or logs. To identify a token, use a keyed HMAC fingerprint instead of the raw token.

### 22.2. Investigate along independent questions

1. **Local session:** Did the RP invalidate S1 and reject requests carrying cookie S1?
2. **Browser:** Which redirects did the browser receive? Were there network errors, third-party cookie blocks, or direct callbacks?
3. **OP:** Does the OP support RP-Initiated Logout, was the request valid, and did the scoped OP session end per OP records?
4. **Other RPs:** Did front/back-channel logout messages arrive and process durably?
5. **Authorization grant:** Did the AS revoke the exact grant/refresh family/device?
6. **Access tokens:** Which RSs might accept unexpired JWT/opaque tokens? Are caches stale?
7. **Business actions:** What did the live token do, on which resources/tenants?
8. **Latency:** Was a freshness SLO breached, or did an unprotected path/region bypass the gateway?

### 22.3. Mitigations

- If RP session wasn't invalidated: fix session store/cookie deletion and block old SIDs.
- If OP session didn't log out: inspect endpoints/registration/requests, guide user to finish SSO per policy.
- If an RP missed Back-Channel Logout: controlled replay/retry, verify logout token, invalidate linked sessions.
- If refresh family stayed ACTIVE unexpectedly: revoke at AS and block new issuance.
- If access token leaked or kept being accepted by RS: apply denylist/grant epoch/introspection/emergency policy as supported.
- If signing key or client credential was compromised: run dedicated rotate/revoke playbook and assess blast radius.
- If tokens were used to export data: investigate access and impact, since revocation cannot undo reads.

### 22.4. Never fabricate success in monitoring

A dashboard showing:

~~~text
logout_redirection_success = 99.99%
~~~

says nothing about security logout success. Track distinct operational metrics instead, e.g.:

~~~text
local_session_revocation_committed_rate
rp_initiated_logout_redirect_started_rate
op_logout_signal_processing_rate (if available)
backchannel_logout_token_validation_failure_rate
backchannel_logout_consumer_lag
refresh_grant_revocation_committed_rate
access_token_revocation_enforcement_lag_p99
rp_sessions_active_after_logout_request
api_allows_after_revoked_at_in_test_probes
~~~

Separate **navigation metrics** from **server state/RS enforcement metrics**. Never infer 100% SSO logout success from HTTP 302 counts.

### 22.5. When outcomes cannot be verified

Not every OP/RS exposes reliable endpoints or events to query "have all sessions system-wide ended?". Without measurement, report:

~~~text
local_session = ENDED (verified)
op_session = UNKNOWN (no confirmation)
refresh_grant = REVOKE_REQUESTED (commit unverified)
access_token_enforcement = UNKNOWN
~~~

Then propose adding **audits/state/revocation propagation** if product goals require stronger assurances. "UNKNOWN" is far more honest than an unsupported SUCCESS label.

## 23. Checklist for implementing properly scoped logout

1. **Define UX:** What exact technical meaning and scope do "log out app", "log out SSO", "log out device", or "log out all devices" carry?
2. **Local state:** Server-side session invalidated, cookies cleared accurately, protected endpoints reject old cookies.
3. **Callback independence:** Local logout must not fail simply because the browser drops network en route to the OP.
4. **OP protocol:** Use `end_session_endpoint` from trusted metadata and client registration; never guess logout URLs.
5. **Safe redirects:** Post-logout URIs registered/allowlisted; no open redirects/host-header injection.
6. **State:** Random, single-use, short-lived state for correlation, bound to issuer/client/request; never treat state as revocation proof.
7. **ID token hint:** Use per profile, send only to right OP; never log raw queries carrying hints.
8. **CSRF:** Protect state-changing local logout actions; stop arbitrary GETs from ending sessions.
9. **Front-channel:** Understand browser iframe, third-party cookie, and timeout limits.
10. **Back-channel:** Verify logout JWT (signature, issuer, audience, events, `iat`, `jti`, `sid`/`sub`, no `nonce`), replay protection, and durable session invalidation.
11. **Session scope:** Proper `sid`/`sub`/issuer/client binding; single-device logout must not kill other devices unless policy mandates.
12. **OAuth revoke:** When needed, call RFC 7009 or grant revocation per scope; 200 does not prove RS enforcement.
13. **Refresh families:** Handle rotation, reuse detection, and atomic revocation with token issuance.
14. **JWT/opaque:** Design access-token expiry, introspection, denylists/epochs, or hybrids per freshness SLO.
15. **Distributed systems:** Event propagation, cache invalidation, stale windows, fail-closed/fail-open risks, and recovery.
16. **BFF/client storage:** Clean token stores properly; stop background refreshes from reviving logged-out sessions.
17. **Multi-tab/device:** Sync UI, hide cached private data, do not treat SSO re-login via OP as automatic local logout failure.
18. **Resource authorization:** RS still validates issuer, audience, timestamps, scope, and principal/action/resource/tenant; logout does not replace business permissions.
19. **Error handling:** Never turn timeouts/unknowns into SUCCESS; separate local ended, OP requested, revoke committed, and RS enforced.
20. **Observability:** Log minimal metadata without credentials; track logout enforcement across apps/regions.
21. **Testing:** Cover direct callbacks, state replay, OP timeouts, blocked front-channel, back-channel failures, refresh races, stale JWTs, and logout all devices.
22. **Incident response:** Maintain revoke/disable and data-access audit plans when credentials keep working post-logout.

### 23.1. Practical decision diagram

~~~mermaid
flowchart TD
    A[User requests logout] --> B[RP invalidates local session]
    B --> C{OP SSO logout needed?}
    C -- Yes --> D[RP-Initiated Logout to trusted OP endpoint]
    C -- No --> E[Local logout state = ENDED]
    D --> F{Browser returns via callback?}
    F -- Yes --> G[Verify state and show local status]
    F -- No --> H[OP status UNKNOWN; local stays ENDED]
    G --> E
    H --> E
    E --> I{Policy requires revoking OAuth grants?}
    I -- Yes --> J[AS revokes exact grant/token family]
    I -- No --> K[Do not claim access tokens revoked]
    J --> L{Early access token revocation exists?}
    L -- Yes --> M[RS introspection/denylist/epoch propagation]
    L -- No --> N[Tokens remain valid until exp by design]
    M --> O[Measure enforcement across all scoped RSs]
    O --> P[Report only evidenced level]
    N --> P
    K --> P
~~~

This diagram illustrates **multiple independent branches**; grant revocation order can run concurrently with OP logout depending on the product. The core rule remains unchanged: **a browser callback only proves part of the navigation and correlation path, not other systems**.

### 23.2. One-minute quick recall

~~~text
HTTP 302 / Location
    = Directs the user agent.

post_logout_redirect_uri + state
    = Callback/correlation in RP-initiated flow.
    != Proof of global logout or token revocation.

RP session invalidation
    = Ends local session if backend enforces properly.

OIDC Front-/Back-Channel Logout
    = Mechanisms notifying RP session termination per profile.
    != Automatic revocation of all bearer access tokens.

RFC 7009 revoke
    = AS processes revocation request per contract.
    != Every Resource Server converged on state.

Offline JWT access token
    = Can remain valid until exp absent early revocation.

Resource Server
    = Always verifies token + action + resource + tenant.
~~~

**Conclusion:** A "Signed out" page after a redirect is trustworthy only when backed by **state genuinely verified by the backend**. OIDC RP-Initiated Logout navigates the browser to ask the OP to end its session; Front-Channel/Back-Channel Logout relay logout signals to RPs; RFC 7009 handles token revocation at the AS; RSs must enforce access token status per architecture. **No single `302`, `200`, `state`, or callback URL proves all of those steps completed.** To promise strong logouts like "all devices" or "immediate token invalidation", you must design matching state, confirmation, and convergence latency mechanisms.

## References

- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): `end_session_endpoint`, `id_token_hint`, `post_logout_redirect_uri`, `state`, and RP requesting OP logout.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): browser-mediated logout notifications to RPs and front-channel limits.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Token JWT, `iss`, `aud`, `iat`, `jti`, `events`, `sid`/`sub`, replay, and server-to-server logout.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, OP/RP, subjects, and authentication sessions.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OP metadata, endpoint discovery, and issuer.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, HTTP 200 semantics, and token type hints.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, access/refresh tokens, and client authentication.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): defense against token theft/replay, refresh token rotation, and client security.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` state, introspection protections, and cache considerations.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT signatures, `exp`, `iat`, `jti`, and claim semantics.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, scope, and JWT access token type.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access tokens and resource-server error semantics.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens with DPoP where appropriate.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound access tokens.
- [Spring Security Reference — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout filter, session invalidation, cookie cleanup, and logout handlers.
- [Spring Security Reference — OIDC Logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html): `OidcClientInitiatedLogoutSuccessHandler` and RP-Initiated Logout in servlet apps.
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): access token verification and JWT/opaque token usage.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): token issuance, grant lifecycle, revocation, and AS applications.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session invalidation, cookie protections, and timeouts.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defenses for state-changing actions.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth client/token flows, redirect security, and token protection.
