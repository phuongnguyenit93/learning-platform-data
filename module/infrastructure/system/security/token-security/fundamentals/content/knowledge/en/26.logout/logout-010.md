# Post-Logout Redirect

A user logs into an order management application using **OpenID Connect (OIDC)**. When clicking **Log out**, the application deletes its session and redirects the browser to **https://app.example.org/signed-out**. The screen displays "You have signed out", yet the user clicks **Sign in** again and is immediately authenticated through the Identity Provider without entering a password. What happened?

The application terminated the **Relying Party (RP) local session**, while the **login session at the OpenID Provider (OP)** may still remain. Conversely, a redirect from the OP's logout page back to the application **does not prove** that all access tokens, refresh tokens, or sessions at other applications were revoked. Even worse, if the redirect destination is read straight from a user-supplied **returnUrl** parameter, the system can become an **open redirect** serving phishing attacks.

**Post-logout redirect** is the browser navigation step in the session termination workflow, **not the session/token revocation itself**. A proper implementation must answer three independent questions:

1. **Which state was terminated?** RP session, OP session, tokens/grants, or other sessions?
2. **Who is allowed to decide the redirect destination?** Only configured/registered and verified trusted URIs.
3. **Upon returning, what can the application trust?** Only a callback with valid transaction correlation; it does not by itself prove all system-wide tokens and sessions have expired.

This lesson belongs to the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. Its focus is OIDC **RP-Initiated Logout 1.0**, designing **`post_logout_redirect_uri`**, **`id_token_hint`**, **`state`**, preventing open redirects, logout CSRF, plus the relationship between logout and the lifecycle of JWTs, opaque access tokens, refresh tokens, scopes, audiences, introspection, revocation, and defense against stolen/replayed tokens.

After this lesson, you will be able to distinguish OAuth login redirects from post-logout redirects, design both local logout and OP logout flows, validate callbacks, build allowlist rules, handle failures when the OP does not return, and test security boundaries from the browser down to the Resource Server.

## 1. What operation is a post-logout redirect actually?

**Redirect** is the act of sending the browser from one address to another, usually via HTTP 302/303 or client-side navigation. In logout, it typically serves one of two purposes:

- **Internal navigation after local logout:** after deleting the RP session, the app directs the user to a "Signed out" page or public landing page.
- **Navigation involving the OP:** the RP sends the browser to the **`end_session_endpoint`** resolved from a trusted OP; the OP handles its own session and **may** return the browser to a registered **`post_logout_redirect_uri`**.

| Component | Authority | Function |
|---|---|---|
| **RP/application logout endpoint** | Your application | Ends RP session, cleans local credentials and state |
| **OP `end_session_endpoint`** | OIDC Identity Provider | Processes OP session termination per protocol/policy |
| **`post_logout_redirect_uri`** | RP destination registered with OP | RP page receiving the browser after OP logout |
| **Authorization `redirect_uri`** | RP OAuth login/authorization callback | Receives authorization code/error on authorize completion; **different purpose** |
| **API/Resource Server** | Service protecting resources | Validates access tokens and permissions on every request; never logs out solely via browser redirects |

**A redirect to the right URL does not mean the session was deleted.** For example, a 302 response could be sent before the server-session deletion transaction commits; if the deletion then fails, the user sees a signed-out page while the session remains valid.

Conversely, a network error blocking the post-logout redirect **does not invalidate the already-completed RP session deletion**. Separate **security state transitions** from **navigation UX**.

## 2. Distinguishing four concepts commonly lumped together as logout

| Action | Direct outcome | Does not automatically guarantee |
|---|---|---|
| **Local/RP logout** | Application session cookies and auth state are invalidated | OP SSO session terminated |
| **OP logout** | OP applies policy to end the OP session | Other RPs cleaned their sessions without propagation mechanisms |
| **OAuth token revocation** | AS invalidates designated tokens/grants per policy | Old JWT access tokens rejected immediately by all APIs if validated offline |
| **Federated/Single Logout (SLO)** | Coordinates logout notifications across multiple RPs/OP | Perfect delivery to every client, browser, and device lacking state controls |

**Authentication sessions** and **OAuth authorization grants** are two separate objects. A user's SSO session at the OP may expire while a client's refresh token remains accepted by the AS per policy, or a refresh token may be revoked while the browser login session at the OP stays active.

OIDC adds **ID tokens** and logout coordination protocols with the OP. Yet an **ID token is not an access token to call APIs**; sending it in a logout request as **`id_token_hint`** does not turn it into a Resource Server credential.

### Practical example

A user has **Shop Web** and **Reports Dashboard** open, both logged in via the same OP. Clicking logout in Shop Web can end the Shop Web session. If Shop Web proceeds to invoke **RP-Initiated Logout**, the OP session may end. Whether Reports Dashboard closes its open session depends on **Front-Channel Logout**, **Back-Channel Logout**, session management, or dedicated policies—it does not happen automatically just because Shop Web redirected to a signed-out page.

## 3. End-to-end OIDC RP-Initiated Logout flow

OIDC **RP-Initiated Logout 1.0** describes how an RP requests the OP to end a session and, when valid, redirects the browser back to a registered RP URI.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Application / Relying Party
    participant OP as OpenID Provider
    participant RS as Resource Server
    U->>RP: Click Log out
    RP->>RP: Check session/CSRF per policy
    RP->>RP: Invalidate RP session and local tokens per policy
    RP->>RP: Create logout transaction + random state
    RP-->>B: Navigate to OP end_session_endpoint
    B->>OP: id_token_hint, post_logout_redirect_uri, state...
    OP->>OP: Validate request and registered redirect URI
    OP->>U: Process OP session termination (may ask confirmation)
    alt OP permits returning to RP
        OP-->>B: 302 to registered post_logout_redirect_uri + state
        B->>RP: GET /signed-out/callback?state=...
        RP->>RP: Verify state and transaction, never restore session
        RP-->>U: Signed-out notification page
    else OP does not redirect / user cancels
        OP-->>U: OP UI or error/incomplete
        Note over RP,RS: RP local session may already be ended
    end
~~~

**The diagram illustrates an RP-first design; not every OP is required to follow every step identically.** The OP may demand interaction, refuse to redirect, or lack RP-Initiated Logout support. The RP must manage its own local session lifecycle without depending on a redirect it does not control.

**Separate the two successes:** the RP session was invalidated locally; the OP session was processed by the OP under its own conditions. Never collapse both states into a contextless **`logout=true`** boolean.

## 4. Reading logout request parameters accurately

Example RP requesting OP logout:

~~~http
GET /oidc/logout?id_token_hint=<previous-id-token>&post_logout_redirect_uri=https%3A%2F%2Fapp.example.org%2Fsigned-out%2Fcallback&state=<opaque-random-state> HTTP/1.1
Host: login.example.org
~~~

The `/oidc/logout` path here is just an example. The real endpoint must come from **`end_session_endpoint`** published by a trusted OP; never derive it by appending **`/logout`** to the issuer URL.

| Parameter | Role | Security notes |
|---|---|---|
| **`id_token_hint`** | Hint of the ID token OP issued to RP for the related session | **RECOMMENDED** per OIDC RP-Initiated Logout; must belong to exact OP/client; never log token |
| **`post_logout_redirect_uri`** | Destination for browser return to RP post OP logout | Must match a **registered post-logout URI** and be verified by OP |
| **`state`** | Value used by RP to correlate logout transaction upon browser return | Not proof the OP revoked tokens; must be verified on callback |
| **`client_id`** | Helps OP identify RP, especially when omitting `id_token_hint` in supported cases | Must belong to client registration; never let self-asserted `client_id` bypass URI checks |
| **`logout_hint`** | User/session hint to OP, profile-dependent | Not a password; avoid sending arbitrary PII |
| **`ui_locales`** | Preferred OP UI language hint | Does not affect logout authority or redirect validation |

**`id_token_hint` is not strictly mandatory in every implementation**, though recommended; when missing or unable to pinpoint a valid RP, the OP may require other verification or ask user confirmation. **Post-logout redirection must never occur if the OP lacks grounds to verify the legitimacy of the requesting RP** per protocol/policy.

**`state` must be echoed verbatim when the OP redirects back to the RP** if supplied in the request. The RP needs a way to verify `state` even after deleting the login session, such as a **server-side logout transaction with TTL** paired with a short-lived correlation cookie.

## 5. `post_logout_redirect_uri` differs from authorization `redirect_uri`

OIDC and OAuth have **two opposite types of callbacks**:

~~~text
Authorization Code + PKCE:
  /authorize  -> redirect_uri -> /oauth/callback
  carries authorization code + state or authorization error

RP-Initiated Logout:
  end_session_endpoint -> post_logout_redirect_uri -> /signed-out/callback
  carries state to correlate logout transaction if sent
~~~

| Question | Authorization redirect URI | Post-logout redirect URI |
|---|---|---|
| When is it used? | Completing an authorization request | OP finishes logout and returns to RP |
| What does it normally receive? | Authorization code/error and state | State if used |
| Should it exchange codes here? | Yes, per flow/PKCE | **No** |
| Does it establish a login session? | Yes, after token exchange and ID token validation | **Never solely from a valid logout callback** |
| Registered separately with provider? | Yes, per client registration | Yes, via **`post_logout_redirect_uris`** or OP equivalent |

Never assume a URI registered as a login **`redirect_uri`** is automatically permitted as a **`post_logout_redirect_uri`**; they are two separate allowlists/purposes. Some OPs let you configure both in a portal, yet **the contract must still be verified separately**.

An RP might register:

~~~text
login redirect:
  https://app.example.org/oauth/callback

post-logout redirect:
  https://app.example.org/signed-out/callback
~~~

Keep logout callbacks **separate from endpoints accepting authorization codes** to minimize protocol mix-ups, login/logout CSRF, and state confusion.

## 6. Where to obtain `end_session_endpoint`?

A multi-IdP application will encounter OPs with varying logout paths. Never hardcode URLs like:

~~~text
issuer + "/logout"
~~~

In OIDC, the RP can read **OP metadata** from a trusted discovery/config source, containing for example:

~~~json
{
  "issuer": "https://login.example.org",
  "authorization_endpoint": "https://login.example.org/connect/authorize",
  "token_endpoint": "https://login.example.org/connect/token",
  "end_session_endpoint": "https://login.example.org/connect/endsession"
}
~~~

The JSON is **illustrative configuration**, not a specific service's metadata. The RP must validate **`issuer`** and metadata consistency per discovery rules, TLS, allowed IdPs, and network policies. Never accept an `end_session_endpoint` URL passed by a user in **`returnUrl`**, **`idp`**, or an unverified JWT without allowlist validation.

### Why does issuer configuration matter?

Suppose a user holds a session at OP-A, yet the app routes to **OP-B's `end_session_endpoint`** because it read the wrong provider from a query param. OP-B may log out an unrelated session or redirect to the wrong RP. Worse, an attacker-controlled endpoint could harvest **`id_token_hint`** and session details.

**Logout requests must bind to the exact issuer/client that created the real session**, not merely a hostname supplied at logout time. In multi-tenant/multi-issuer apps, capture the **trusted issuer ID and client registration** from the session/transaction before deleting it.

## 7. Exact redirect URI validation to block open redirects

An **open redirect** happens when an application lets callers choose arbitrary redirect targets while presenting links under a trusted domain. Attackers can distribute:

~~~text
https://app.example.org/logout?returnUrl=https://evil.example/phish
~~~

If the app logs out and redirects straight to **`evil.example`**, victims see the URL begin on the legitimate domain and may be tricked into a fake page. It is even more dangerous if the app forwards **state, tokens, ID tokens, or account details** in the URL.

### Wrong approach: prefix checking

~~~java
// WRONG: domain "app.example.org.evil.test" still starts with this prefix.
if (returnUrl.startsWith("https://app.example.org")) {
    response.sendRedirect(returnUrl);
}
~~~

Confusing strings:

~~~text
https://app.example.org.evil.test/signed-out
https://app.example.org@evil.test/signed-out
//evil.test/phish
%2F%2Fevil.test%2Fphish
https://app.example.org/signed-out%0d%0aLocation:%20https://evil.test/
~~~

For applications, **never reflect arbitrary `returnUrl` parameters**; ideally redirect to a **fixed server-configured URI**. For OPs, **`post_logout_redirect_uri` must match the exact client's registered URI list**, avoiding wildcard domains, suffix matches, prefix matches, or open redirects via nested query params.

### Safe validation pattern

~~~text
registered_post_logout_uris:
  - https://app.example.org/signed-out/callback

requested URI:
  https://app.example.org/signed-out/callback

decision:
  accept only if contract-equivalent/exact registered URI
  belongs to the authenticated/validated RP
~~~

This describes the policy. For OAuth/OIDC redirects, prefer **exact string matching** per profile/registration; if a library performs canonicalization, understand its rules and test anomalous inputs. Never "normalize" an attacker URL into an allowed URI and redirect without security review.

## 8. `state` in logout to bind the exact returning transaction

When the RP sends **`state`** to the OP logout endpoint, the OP echoes it in the post-logout redirect. The RP uses it to recognize the browser callback as the continuation of the **initiated logout transaction**.

Example:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.org/signed-out/callback?state=<opaque-random-state>
~~~

**Never use static state** like `logout`, email, `client_id`, `userId`, or predictable timestamps. Use a **CSPRNG value with sufficient entropy**, store its **hash/HMAC** server-side, and bind it to the necessary context.

~~~text
logout_transaction:
  state_hash: HMAC(server_key, opaque_state)
  issuer_ref: op-main
  client_id: shop-web
  expected_post_logout_uri: https://app.example.org/signed-out/callback
  initiating_browser_binding: short-lived correlation cookie
  created_at: trusted timestamp
  expires_at: short TTL
  consumed: false
~~~

### What must the callback verify?

1. **`state`** exists, has valid format/length, and matches an unused transaction.
2. Transaction is **unexpired**, and does not belong to another browser if browser binding is enforced.
3. Transaction **issuer and client** match the OP/RP configured before logout.
4. Callback hits the exact **registered post-logout route**, not a login callback.
5. Transaction is **consumed once**; refreshing or replaying the callback causes no auth state changes.
6. UI confirms only outcomes **that can be proven**; never assume all tokens were invalidated.

**`state` is not an OP signature.** A callback with a matching state correlates the return with an RP-initiated transaction under state-control rules; it does not guarantee the OP wiped all sessions or RSs rejected tokens. Never use callback results to create a new login session.

## 9. Deleting the session before redirecting: what to keep, what to erase?

A practical tension: the RP wants to delete the server session to log out, yet **`id_token_hint`** and callback-state context might sit inside that very session. If deleted too early without preserving needed context, the RP cannot build the logout request or verify the callback. If kept too long, the user can still call APIs.

### Sound RP-first design

1. Receive intentional logout action, verify **RP session/CSRF** per policy.
2. From the authenticated session, capture **issuer ID, client registration, ID token hint if present, and token references to handle**.
3. Create a **logout transaction independent of the login session**, short TTL, CSPRNG state, browser binding, and expected redirect.
4. **Invalidate the RP session on the server**, revoke/delete credentials per logout policy; prevent subsequent requests from reusing the logged-out session ID.
5. Clear browser session cookies with **exact name/path/domain/SameSite/Secure settings**.
6. Redirect browser to the **trusted OP `end_session_endpoint`** with configured/encoded parameters.
7. On callback, check the independent transaction and render a public page; never restore the old session.

~~~mermaid
flowchart TD
    A["User POST /logout"] --> B{"Valid session/CSRF?"}
    B -->|No| X["Reject or handle already-logged-out per contract"]
    B -->|Yes| C["Snapshot required issuer/client and ID token hint"]
    C --> D["Create independent logout transaction, short TTL"]
    D --> E["Invalidate RP session + clean tokens per policy"]
    E --> F{"OP supports RP-Initiated Logout?"}
    F -->|Yes| G["Redirect trusted end_session_endpoint"]
    F -->|No| H["Render local signed-out page"]
    G --> I{"Valid post-logout callback?"}
    I -->|Yes| J["Validate state, consume, render public page"]
    I -->|No| H
~~~

Exact steps may vary by architecture and policy, yet the rule holds: **never keep a session valid merely while waiting for an OP redirect**. If the RP invalidated the session and OP logout later fails, the RP must clearly state **local logout succeeded while OP session may remain**; never silently revive the session.

## 10. Session cookies, browser caches, and the Back button after logout

A redirect to **`/signed-out`** does not erase RP cookies or private browser data. Distinguish:

- **Server-side session invalidation:** the session ID is rejected by the RP even if an old cookie is resent.
- **Cookie deletion:** response sets expired cookies with **exact Path/Domain**; prefer **Secure, HttpOnly, SameSite** cookies per architecture.
- **Access/refresh token cleanup:** if the BFF stores them server-side, delete and revoke per policy; if stored in the browser, run matching storage cleanup.
- **Browser cache and BFCache:** hitting Back may reveal a snapshot of an earlier page, yet the server must **serve no fresh data** once the session ended.
- **Cross-tab state:** other tabs may hold UI or in-flight requests; synchronize local logout where possible.

Example returning private content:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: text/html; charset=utf-8
~~~

**`Cache-Control: no-store`** curbs caching of sensitive responses, yet does not substitute for server-side session validation and token revocation. **`Clear-Site-Data`** can help in supporting browsers to clear origin-scoped data, though check browser support/impact (clearing data for sibling apps on the same origin) rather than applying blindly.

For **SPAs**, clear cache state, optimistic UI, and local tokens across tabs/workers per architecture. APIs must still validate tokens/sessions without depending on JavaScript finishing cleanup in every tab.

## 11. RP session and OP session: redirect does not guarantee Single Logout

An OP may hold an SSO session at **`login.example.org`**, while two RPs use separate cookies:

~~~text
OP SSO session:
  login.example.org   -> op_session_1

RP sessions:
  shop.example.org    -> shop_session_9
  reports.example.org -> reports_session_7
~~~

When Shop RP initiates logout:

| Milestone | Shop RP | OP | Reports RP |
|---|---|---|---|
| Before logout | Session active | SSO active | Session active |
| After Shop local logout | Session invalid | May stay active | May stay active |
| After OP processes logout | Session invalid | SSO may be ended | **Not necessarily** invalid |
| After reliable SLO propagation | Session invalid | SSO ended | Invalid if Reports RP received/processed logout |

**A browser redirect traverses only the browser and OP**, rather than sending session-deletion commands to every RP. Achieving **Single Logout** requires coordination mechanisms and dedicated failure/retry handling.

### Do not confuse SSO with API authorization

Ending the OP session can block **silent login** on future interactions, yet an already-issued bearer access token can still be accepted by an RS if issuer/audience/scope/exp match and it remains unrevoked under the system's model. **RP logout, OP logout, and token revocation require separate success criteria**.

## 12. Front-Channel Logout and Back-Channel Logout differ from post-logout redirect

OIDC provides distinct logout coordination mechanisms:

| Mechanism | Transport channel | Purpose | Critical limitation |
|---|---|---|---|
| **RP-Initiated Logout** | Browser goes RP → OP, optionally returns to RP | RP asks OP to end session and navigate | Does not guarantee all RPs receive logout |
| **Front-Channel Logout** | Browser/iframes navigate to RPs' logout URIs | OP notifies RPs of logout via browser | Third-party cookies, iframe restrictions, closed browsers can block |
| **Back-Channel Logout** | OP sends server-to-server request to RP | Browser-independent logout signal via Logout Token | Must verify signature/claims/replay, identify sessions, handle retries/lag |
| **OAuth Token Revocation** | Client calls AS revocation endpoint | Terminates token/grant validity per policy | Does not clear browser sessions across RPs |

**`post_logout_redirect_uri` is neither `frontchannel_logout_uri` nor `backchannel_logout_uri`.** A URI receiving the browser after RP-Initiated Logout must not be reused as a logout-notification endpoint without its own protocol contract and validation.

With **OIDC Back-Channel Logout 1.0**, the OP sends a **Logout Token** JWT per profile. The RP must verify **issuer, audience, expiry/issued-at, signature, logout events, `jti` anti-replay, and `sid`/`sub` per contract**; never treat a Logout Token as a login ID token or API access token. A browser callback carrying **`state`** cannot replace those server-to-server checks.

**A Logout Token is an event-notification token**, distinct from an **ID token** used as `id_token_hint` and distinct from an **access token** granting API access.

## 13. Logout redirects cannot replace OAuth Token Revocation

Suppose Shop RP holds:

~~~text
OP / Authorization Server:
  issuer = https://login.example.org

Client:
  client_id = shop-web

Tokens:
  ID token  -> RP verifies login
  AT-1      -> access token, aud=orders-api, scope=orders:read
  RT-1      -> refresh token used at token endpoint if issued
~~~

When the user logs out, redirecting to the OP resolves only part of the **login session** state. To **prevent the application from continuing to refresh access tokens**, RP/BFF must handle **RT-1 at the revocation endpoint** per policy. **RFC 7009** specifies how clients request token revocation; a valid revocation request can return **HTTP 200** even for already-invalid tokens, yet HTTP 200 does not guarantee every RS rejects all grant access tokens immediately.

| Credential/state | What to check after local/OP logout? |
|---|---|
| **RP session cookie** | Did the server actually invalidate the session ID and clear cookies with matching scope? |
| **OP SSO session** | Did the OP process logout per protocol/policy? Was user confirmation involved? |
| **Refresh token** | Deleted from RP and revoked at AS per contract? |
| **Opaque access token** | Does AS introspection return `active=false` once revoked? How long do RS caches hold old `active`? |
| **Self-contained JWT access token** | Does RS have denylist/epoch/introspection, or only signature, exp, and policy checks? |
| **OIDC ID token** | Never use as API Bearer; do not assume OP logout "revokes ID tokens" like access tokens |
| **Authorization grant/consent** | Does logout truly disconnect the app or only end the browser session? |

**Refresh tokens and access tokens do not share automatic cascading invalidation.** An AS may revoke a refresh token while an existing JWT access token stays accepted by RSs until expiration. If requirements say "logout stops all APIs immediately", the system needs a **separate revocation/freshness model**.

### Replay window of stolen access tokens

Right after the user sees the **signed-out** page, an attacker holding a stolen **Bearer access token** can still call APIs within its audience, scope, and expiry absent early revocation enforcement. To mitigate risk:

- Give access tokens tight TTLs, restricted audiences, and narrow scopes.
- Store tokens safely; keep them out of URLs, logs, or unnecessary browser storage.
- Configure early RS revocation policies if risk demands.
- Consider **sender-constrained access tokens** like DPoP or mTLS when AS/RS/clients support them; RP-Initiated Logout **does not turn bearer tokens into proof-of-possession tokens**.

**Never place refresh tokens into logout URLs or post-logout callbacks** to "ask the OP to delete them". Credentials must go only through their dedicated authenticated endpoints.

## 14. `id_token_hint` and token leakage risks in URLs

In OIDC RP-Initiated Logout, **`id_token_hint`** is recommended to help the OP recognize the session and RP. Yet an ID token is a JWT that can contain **identifying subject and user claims**; a standard JWS is **signed rather than encrypted**, so its payload is readable.

If the RP sends via **GET redirect**:

~~~text
https://login.example.org/connect/endsession
  ?id_token_hint=<signed-id-token>
  &post_logout_redirect_uri=<registered-return-uri>
  &state=<random-state>
~~~

the **`id_token_hint`** value appears in the URL sent to the OP. It can be captured by:

- Browser history, crash reports, or browser extensions.
- Reverse proxy/gateway/access logs at the OP.
- APM, tracing, or HTTP debug loggers at RP or OP.
- Referrer headers to external resources if the OP page lacks strict policies.
- Support systems when users paste screenshots/URLs.

**Do not treat an ID token as a password or access token**, yet protect it because it holds private claims and session-related assertions.

### Mitigations

1. **Prefer POST to the OP when the OP supports** POST RP-Initiated Logout per protocol/profile. Never switch blindly to POST if the endpoint doesn't support it.
2. Configure **redaction** for queries containing **`id_token_hint`, `logout_hint`, `state`**, and avoid logging raw logout URIs.
3. Set appropriate **`Referrer-Policy`** headers on OP/RP-managed pages; strip unnecessary third-party resources on logout pages.
4. Never put **access tokens, refresh tokens, session cookies, `code_verifier`, or `client_secret`** in logout URLs.
5. Keep the ID token hint in memory/server-side session or secure vault **only until initiating logout**, avoiding retaining raw tokens long in logout transactions.
6. Enforce **HTTPS/TLS** on all hops and never redirect via attacker-controlled URLs.

**Note:** POST reduces query-parameter URL leakage yet **does not stop request bodies from being logged**. Protect bodies, telemetry, and access controls on both sides.

## 15. Dynamic `returnUrl`: restrict to route IDs or approved paths

Apps often want to return users to the page they visited prior to logout. Never let callers supply arbitrary URLs:

~~~text
POST /logout?returnUrl=https://evil.example/login
~~~

Risks include phishing, logout confusion, data leaks via redirects, and **redirect chains**: a seemingly trusted URI that itself open-redirects elsewhere.

### Simplest and safest approach

Always use a fixed URI:

~~~text
post_logout_redirect_uri =
    https://app.example.org/signed-out/callback
~~~

When the callback passes, the RP renders a public page with **Sign in again** or **Go home** links. No arbitrary pre-logout **`returnUrl`** is needed.

### If the product requires multiple destinations

Use **internal IDs** mapped server-side to configured public routes:

~~~text
return_target = "home"      -> /
return_target = "help"      -> /help
return_target = "signedout" -> /signed-out
~~~

Never map **`return_target`** directly to external URLs; never forward arbitrary lists into **`post_logout_redirect_uri`**. The OP must still confirm **`post_logout_redirect_uri` belongs to that exact client's registration**.

If the application genuinely uses multiple tenant hostnames, register exact URIs per RP/client/environment or route through a **shared callback** picking targets from a **server-side allowlist** after validating state. Never let new tenants self-register callback domains via an unverified logout query.

### Rules to prevent open redirects

| Mistake | Risk | Right approach |
|---|---|---|
| **`startsWith("https://app.example.org")`** | Accepts **`app.example.org.evil.test`** | Exact registered URI match |
| Checking only hostname contains **`example.org`** | Accepts attacker-controlled subdomains | Exact host validation and clear policy |
| Allowing **`//evil.test`** as relative URL | Browsers resolve scheme-relative URL to external host | Permit only vetted route IDs/paths |
| Decoding URLs multiple times before redirecting | Double-encoding bypass | Limit dynamic targets; canonicalize once cleanly |
| Accepting any HTTPS URI | Attackers have HTTPS too | Only registered/allowlisted URIs |
| Using **`next`** param to swap OP endpoint | Leaks `id_token_hint` to another endpoint | OP endpoint strictly from trusted issuer config |
| Putting raw user URL inside **`state`** | State exposed, tampered, redirect abuse | Opaque state + server-side transaction |

**HTTPS is a transport requirement, not proof that a logout target belongs to your application.**

## 16. Logout CSRF: logout must not be triggered by stray images or links

An endpoint like:

~~~http
GET /logout HTTP/1.1
Host: app.example.org
Cookie: session=<browser-session-cookie>
~~~

that destroys sessions and triggers OP logout automatically can be embedded or navigated by external sites. Attackers may not steal data directly, yet can **force logout**, disrupt UX, create account confusion, or push users into phishing login sequences.

**Logout CSRF** relates closely to login CSRF and session fixation. Design **user-initiated RP logout** with:

- **POST** from authenticated UI instead of a side-effecting GET.
- **CSRF tokens or anti-CSRF controls** alongside SameSite/Origin/Referer policies.
- If already logged out, handle repeats safely without letting public requests trigger OP logout for another session.
- Record a new logout transaction only after valid verification.
- Provide confirmation when risk is high or multiple sessions/accounts exist.

**Do not mix these rules with Front-Channel/Back-Channel Logout.** OP-to-RP callbacks follow **separate protocols** and cannot require user form CSRF tokens; protect them using **issuer/source validation, logout token/event validation, session ID binding, and trust contracts**.

### Idempotence of local logout

If a browser sends **POST /logout** twice after a timeout:

~~~text
logout(session ACTIVE)  -> INVALID
logout(session INVALID) -> INVALID
~~~

The session must not **resurrect**, and the second request must not start a new login session. However, only the first valid request should initiate an OP logout transaction; retries must still satisfy CSRF/auth contracts. Idempotent local logout **does not mean external logout notifications should fire uncontrollably**.

## 17. Multi-issuer, multi-client, and multi-tenancy

An app can accept logins from **OP-A** and **OP-B**, each with:

~~~text
OP-A:
  issuer: https://login-a.example.org
  client_id: shop-a
  end_session_endpoint: https://login-a.example.org/endsession
  registered post_logout_redirect_uri: https://app.example.org/signed-out/a

OP-B:
  issuer: https://login-b.example.org
  client_id: shop-b
  end_session_endpoint: https://login-b.example.org/oidc/logout
  registered post_logout_redirect_uri: https://app.example.org/signed-out/b
~~~

The RP must take **issuer/client from the authenticated session**, never letting the user choose arbitrarily via:

~~~text
/logout?issuer=https://attacker.example&post_logout_redirect_uri=https://evil.test
~~~

If the RP sends an **`id_token_hint` signed by OP-A** to OP-B, OP-B must not trust it as proof of an OP-B session. Even without an ID token hint, the OP must verify RP legitimacy and post-logout URI per contract before redirecting.

### Mix-up errors

| Bug | Consequence | Defense |
|---|---|---|
| OP-A session yet OP-B `end_session_endpoint` | Logs out wrong provider or fails | Pin issuer inside trusted session context |
| OP-A `client_id` with another client's registered URI | Open redirect or RP mix-up | Bind client ↔ registered URI |
| OP-A state used on OP-B callback | Cross-flow correlation bug | Store issuer/client/URI in transaction |
| Shared callback without issuer binding | Confuses logout flows across tenants | Validate transaction + expected issuer/client context |
| Tenant-A logout deletes tenant-B sessions/tokens against policy | Unauthorized global logout | Isolate actor, account, and grant scopes |
| Single shared JWKS/issuer validation across all OPs | Accepts assertions from wrong source | Per-issuer trust registry with isolated keys/profiles |

**Which account to log out** must come from the authenticated session or a trusted account picker, never a self-declared **email/subject** query param.

## 18. When the OP does not redirect or callback state is invalid

In real systems, browsers can:

- Close the tab while on the OP page.
- Lose network before returning.
- Have the user cancel at the OP, or the OP asks for confirmation.
- Deal with an OP lacking RP-Initiated Logout or disallowing post-logout redirects.
- Arrive at the callback with **missing/wrong/expired/used `state`**.
- Replay an old callback URL from browser history in another tab.

### Handling principles

**Once the RP session is invalidated**, callback errors must never reactivate it. The RP can display a public page:

~~~text
You have signed out of this application.

Sign-out status at your login provider could not be confirmed.
If you are on a shared computer, please close your browser or sign out
at your identity provider as instructed.

[Home]   [Sign in again]
~~~

**The screen above is illustrative UI only**. Never claim **"Signed out of all applications and devices"** without mechanisms confirming that scope.

### Reacting to invalid callback states

~~~text
callback(state):
    tx = lookupAndConsumeValidLogoutTransaction(state)
    if tx missing, expired, wrong browser or already consumed:
        do not authenticate anyone
        do not redirect to a caller-supplied URL
        show generic public signed-out/error page
    else:
        show public signed-out page for the expected RP
~~~

A valid callback state **issues no tokens**, exchanges no codes, and attaches no user accounts; it only concludes the **correlation/UX** phase of logout. When OP logout confirmation is strictly required, use a dedicated protocol/contract instead of relying on a GET callback appearing.

### Should the RP retry OP logout?

If the browser doesn't return, the RP server cannot simulate browser actions at the OP. You can guide users to the official OP logout URL or start an intentional new flow. **Never loop redirects infinitely** or sneak ID token hints to another endpoint.

## 19. Java: building `end_session_endpoint` URLs safely

The Java example below shows how to **use only configured endpoints and redirect URIs**, instead of concatenating user-supplied URLs.

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Set;

public final class OidcLogoutUrlBuilder {
    private final URI trustedEndSessionEndpoint;
    private final Set<String> registeredPostLogoutUris;

    public OidcLogoutUrlBuilder(
            URI trustedEndSessionEndpoint,
            Set<String> registeredPostLogoutUris
    ) {
        if (!"https".equalsIgnoreCase(trustedEndSessionEndpoint.getScheme())
                || trustedEndSessionEndpoint.getHost() == null
                || trustedEndSessionEndpoint.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid trusted OP endpoint");
        }
        this.trustedEndSessionEndpoint = trustedEndSessionEndpoint;
        this.registeredPostLogoutUris = Set.copyOf(registeredPostLogoutUris);
    }

    public URI create(
            URI registeredPostLogoutUri,
            String idTokenHint,
            String opaqueState
    ) {
        // Registered URI comes from server config, NOT request returnUrl.
        if (!registeredPostLogoutUris.contains(
                registeredPostLogoutUri.toASCIIString())) {
            throw new IllegalArgumentException("Unregistered logout redirect");
        }
        if (idTokenHint == null || idTokenHint.isBlank()
                || opaqueState == null || opaqueState.isBlank()) {
            throw new IllegalArgumentException("Missing logout context");
        }

        String query = "id_token_hint=" + encode(idTokenHint)
                + "&post_logout_redirect_uri="
                + encode(registeredPostLogoutUri.toASCIIString())
                + "&state=" + encode(opaqueState);

        String base = trustedEndSessionEndpoint.toASCIIString();
        String separator = trustedEndSessionEndpoint.getRawQuery() == null
                ? "?" : "&";
        return URI.create(base + separator + query);
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
~~~

**Java 17+**. This illustrates **request URL construction**, not a full OIDC SDK or security middleware:

- **`trustedEndSessionEndpoint`** must come from **verified OP configuration/discovery**, not any user-supplied HTTPS URI. The constructor's HTTPS check is only secondary.
- **`registeredPostLogoutUris`** comes from RP config and must genuinely be registered at the OP. Presence in the RP's Set **does not replace OP registration checks**.
- The example assumes **`id_token_hint` is available**; if absent, follow an OP-supported flow/profile rather than forging tokens or skipping trust conditions.
- **`opaqueState`** must come from a CSPRNG, live in an independent logout transaction, and be validated on callback. This snippet neither generates nor validates state.
- **`URLEncoder`** applies form URL-encoding to query values. In production, use your framework's URI builder with clear contracts to prevent double-encoding/canonicalization surprises.
- If endpoint metadata already contains queries, the builder appends parameters illustratively; it does not cover every exotic URI, userinfo, or redirect chain. Validate metadata strictly at config load.
- Output puts **`id_token_hint` in the URL** for GET: **never log the returned URI**. If the OP supports POST, consider it to cut URL leakage.

### Blocking arbitrary `returnUrl`

~~~java
// WRONG:
URI postLogout = URI.create(request.getParameter("returnUrl"));

// RIGHT IN PRINCIPLE:
URI postLogout = URI.create(
        trustedRpConfig.getRegisteredPostLogoutRedirectUri()
);
~~~

If supporting multiple URIs, pick from a **server-configured enum/route ID**, never an arbitrary URL string from the HTTP request.

## 20. Java: `state` and callback after RP session deletion

A design must not store **logout state solely inside the login session** and then delete that session before the browser returns. Use a short-lived, replay-protected transaction store.

Example CSPRNG state generation:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class LogoutStateGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String generate() {
        byte[] bytes = new byte[32]; // 256 random bits
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

### Spring MVC/BFF pseudocode

~~~java
// PSEUDOCODE: Not a copy-paste production endpoint.
@PostMapping("/logout")
public RedirectView logout(
        AuthenticatedSession session,
        CsrfValidatedRequest request,
        HttpServletResponse response
) {
    // Capture trusted context before deleting session.
    TrustedOpRegistration op = registrations.forIssuer(session.issuer());
    String idTokenHint = session.idTokenForLogout();

    String state = LogoutStateGenerator.generate();
    logoutTransactions.saveShortLived(
            hmac(state),
            op.issuer(),
            op.clientId(),
            op.postLogoutRedirectUri(),
            browserCorrelationCookie(response)
    );

    // Server-side invalidation must be real, not just Set-Cookie maxAge=0.
    invalidateRpSession(session);
    clearRpCookies(response);
    revokeAndEraseCredentialsAccordingToPolicy(session);

    URI opLogout = logoutUrlBuilder(op).create(
            op.postLogoutRedirectUri(), idTokenHint, state
    );
    return redirectWithSeeOther(opLogout); // HTTP 303, framework-dependent
}

@GetMapping("/signed-out/callback")
public ModelAndView logoutCallback(
        @RequestParam(required = false) String state,
        HttpServletRequest request
) {
    LogoutTransaction tx = logoutTransactions.consumeIfValid(
            hmacIfWellFormed(state),
            browserCorrelationCookie(request)
    );
    // Never create a login session or issue tokens from logout callback.
    return tx == null
            ? renderPublicLogoutNotice("NOT_VERIFIED")
            : renderPublicLogoutNotice("CORRELATED_RETURN");
}
~~~

Class, function, and method names above are **pseudocode**; real controllers must enforce error/transaction contracts, CSRF, BFF token storage, issuer validation, cookie scoping, network timeouts, auditing, logout propagation, and OP support.

### Three easy mistakes when turning pseudocode into production

**1. An independent transaction is insufficient if browser binding fails.** A leaked state replayed from another browser can trigger logout callback confusion; use a short-lived **`Secure, HttpOnly, SameSite=Lax`** cookie compatible with top-level cross-site returns, check it alongside the transaction, and consume once. Never assume **`SameSite=Strict`** will be sent on OP callbacks.

**2. Never keep the RP session active just because the revocation endpoint is down.** If policy permits local logout, invalidate the RP session and record that revocation is uncertain. For complex transactional guarantees, add durable server-side retries without exposing raw tokens; never report "all tokens revoked" from a timeout.

**3. Never log `idTokenHint` or redirect URLs.** For auditing, log **trusted `issuer_ref`, `client_id`, request ID, logout transaction reference, local/OP attempt status**, and standardized reason codes.

In practice, **capture token references to revoke before invalidating the session**, while keeping raw tokens out of audits and long-lived callback transactions. When setting a correlation cookie, ensure **`clearRpCookies`** clears only the old session cookie without **accidentally wiping the newly created correlation cookie**; keep response cookie operations atomic and verify with integration tests. Never turn pseudocode into a call-order race.

## 21. BFF, SPA, and native apps: how do redirects differ?

Not every OAuth client keeps sessions and tokens in the same place. Identify **who holds credentials** before designing redirects.

| Architecture | Primary state | Logout and redirect considerations |
|---|---|---|
| **Server-rendered confidential RP** | Server session cookie; tokens server-side | Invalidate session, revoke tokens per policy, RP-Initiated Logout, public callback |
| **BFF for SPA** | Browser holds only RP session cookie; BFF holds tokens | Browser POSTs BFF/logout with CSRF, BFF cleans tokens and invalidates session, redirects to OP |
| **Pure public SPA** | App state/browser token storage per design | Clean local, navigate OP per supported profile, never embed client secret in JavaScript |
| **Native/mobile public client** | OS secure storage; system browser/external user-agent | Delete local credentials, revoke per AS policy, use profile-compliant registered callbacks/deep links |
| **Desktop/CLI** | Local token store and browser interaction if any | Revoke/erase local tokens; when OP logout is requested, remember browser sessions aren't fully CLI-owned |
| **Multiple apps on one origin** | Cookies, storage, and sessions may overlap | Clean only exact scope or coordinate deliberately to avoid breaking sibling apps |

### BFF: browser redirects must never carry access tokens

With a BFF, the backend can hold **refresh tokens and access tokens** server-side. On logout:

~~~text
Browser -> POST /logout (cookie + CSRF)
BFF -> invalidate session / revoke token per policy
BFF -> 303 to OP end_session_endpoint
OP -> 302 to registered post_logout_redirect_uri
Browser -> GET /signed-out/callback (state)
~~~

Never return access tokens or refresh tokens to the browser just to perform a redirect. If the OP asks for **`id_token_hint`**, the BFF can supply the OP-issued **ID token** for that session using an OP-supported method while controlling exposure.

### Native/mobile: not every deep-link URL is safe

Native apps can use app/universal links for callbacks when supported and registered at the OP. Verify **URI ownership, package/app association, client registration, and app-opening mechanics**. Custom URI schemes lack the ownership guarantees of HTTPS claimed links in some ecosystems; prevent malicious apps from hijacking callbacks merely by claiming the scheme name.

**Never assume HTTP localhost, custom-scheme, or wildcard `post_logout_redirect_uri` values are accepted by every OP.** Follow the profile and registered URIs supported by your provider.

## 22. UX design: state logout scope truthfully

After local logout, users need to know what finished rather than just staring at a redirect spinner.

### Sample local signed-out page

~~~text
You have signed out of Shop Web.

You may close this tab or return to the homepage.
If using a shared computer, verify you have signed out of your
login provider and other applications as needed.

[Home]  [Sign in again]
~~~

### Sample warning when OP logout is unconfirmed

~~~text
Your session in Shop Web has ended.

We could not confirm sign-out at your login provider. If using
a shared device, check your SSO session at the provider before
leaving the device.

[Go to provider login page]  [Home]
~~~

The link to the OP in the sample must point to a **trusted configured URL**, never from a query string. Never render ID tokens or session identifiers on error pages.

### Messages never to display without proof

- **"Signed out of all accounts and devices"** when only the RP session was invalidated.
- **"All tokens expired/invalidated"** while AS revocation is incomplete or RS uses offline JWTs.
- **"OP logout succeeded"** solely because the browser returned to a callback with valid state.
- **"Completely safe to close tab"** when browsers retain private data in extensions/session replay or on public machines.
- **"Removed application access"** when only the login session ended while grants/refresh tokens remain.

When UX separates multiple outcomes, track **local logout completed**, **OP logout requested**, **OP return observed**, **token revoke confirmed**, and **revocation propagation pending** as distinct technical states, surfacing only what helps the user.

## 23. Five real-world scenarios about post-logout redirects

### Scenario A — User logs out and logs back in immediately

User logs out of Shop Web, lands on the signed-out page, and clicks **Sign in**. The OP session stays active, so a fresh Authorization Code + PKCE Flow completes without asking for a password. **This does not prove local logout failed**; it proves the **OP session or reauthentication policy still satisfied the request**.

If the product wants OP logout too, use **RP-Initiated Logout** to `end_session_endpoint` and evaluate OP state per contract; never use an internal redirect to fake OP logout.

### Scenario B — Attacker exploits `returnUrl`

Attacker sends:

~~~text
https://app.example.org/logout?returnUrl=https://evil.test/support-login
~~~

The RP logs out and redirects the victim to **`evil.test`**, which mimics a login page. The victim assumes they are still in the legitimate app flow. **Fix:** POST logout with CSRF, fixed URIs or internal route IDs, registered `post_logout_redirect_uri` enforcement, and never reflecting caller URLs.

### Scenario C — RP session deleted, OP callback fails

Shop Web invalidates the server session and sends the browser to the OP, yet the network drops before callback. **Local logout still holds**. If the user hits APIs from an old tab, the server must reject the invalidated session cookie; never wait for the callback before deleting the session.

The app should provide a safe public route for users to proceed without OP confirmation, rather than hanging on "Signing out..." or reviving the old session.

### Scenario D — Session logged out, yet stolen access token still works

Shop Web cleared its session and the OP redirected back. Yet an attacker holds **Bearer AT51** with **`aud=orders-api, scope=orders:read`** and 10 minutes left. If Orders API only checks signature, exp, aud, and scope, the token continues working absent early revocation. **The fix does not live in `post_logout_redirect_uri`**, but in **access token lifetimes, revocation/denylists/introspection, sender-constraining, and Resource Server policies**.

### Scenario E — Same user has Shop and Reports open

Shop logs out cleanly, OP SSO session ends. Reports retains its own server session. If Reports does not participate in Front-/Back-Channel Logout or miss the logout event, Reports' session remains valid. Never claim **"full single logout"** without tested browser/RS coordination.

## 24. Post-logout redirect test matrix

A test suite should use a **mock/test OP** with exact registered logout URIs and controllable responses, paired with a test Resource Server to observe whether old tokens stay accepted.

| ID | Scenario | Outcome to verify |
|---|---|---|
| **S01** | User submits valid POST logout with RP session and CSRF | RP session invalidated, old cookie unusable |
| **S02** | OP supports RP-Initiated Logout; RP has `id_token_hint` and registered URI | Browser routed to exact trusted `end_session_endpoint` |
| **S03** | OP returns callback with valid state | RP consumes transaction and renders public signed-out page |
| **S04** | OP lacks RP-Initiated Logout support | Local logout finishes and renders safe fallback |
| **S05** | End-user logs out in BFF holding tokens server-side | BFF cleans local tokens and revokes per policy; no RT/AT in browser URLs |
| **F01** | POST logout missing/invalid CSRF when CSRF required | Unexpected logout blocked |
| **F02** | External site embeds GET `/logout` as image/link | RP session untouched if design requires POST |
| **F03** | `returnUrl=https://evil.test/phish` | No redirect to `evil.test` |
| **F04** | `returnUrl=https://app.example.org.evil.test` | Prefix-match bypass blocked |
| **F05** | `returnUrl=https://app.example.org@evil.test` | Userinfo not confused for host |
| **F06** | `returnUrl=//evil.test` or encoded variants | No navigation to external host |
| **F07** | Unregistered `post_logout_redirect_uri` at OP | OP refuses post-logout redirection per policy |
| **F08** | OP cannot verify RP, yet request demands redirect | No untrusted post-logout redirection |
| **F09** | RP sends OP-A's `id_token_hint` to OP-B | Issuer/session mix-up rejected |
| **F10** | Request overrides `end_session_endpoint` with caller input | RP ignores untrusted endpoint |
| **F11** | RP session invalidated while old cookie resent | Server rejects old session |
| **F12** | Cookie deleted with wrong Path/Domain | Test detects lingering valid cookie |
| **F13** | User hits Back to private page post-logout | No fresh private data from old API/session; browser cache checked |
| **F14** | Other tab retains stale state | APIs reject invalidated sessions/tokens per policy |
| **F15** | Callback missing state | Does not restore session; shows appropriate public page |
| **F16** | Callback state mismatches created transaction | Correlation rejected; no dynamic redirect |
| **F17** | Callback state expired | Old transaction rejected |
| **F18** | Identical state callback arrives twice | Transaction consumed once; no new side effects |
| **F19** | Valid state yet mismatched browser correlation cookie | Callback rejected as belonging to another browser per policy |
| **F20** | Logout state saved inside login session before deletion | Test shows correlation fails; requires separate storage |
| **F21** | OP skips redirect or user closes tab | RP session stays invalid; security state never hangs |
| **F22** | OP redirects without ending all sessions | UX avoids falsely claiming full-system logout |
| **F23** | OP sends Back-Channel Logout Token with bad signature | RP rejects untrusted notification |
| **F24** | Back-Channel Logout Token replays `jti` | RP blocks replay per profile |
| **F25** | Front-channel logout blocked by browser iframe/cookie policy | Test catches partial SLO, never assumes all RPs invalidated |
| **F26** | OP logout callback accidentally routed to login code handler | Never exchanges authorization codes or creates sessions from logout callbacks |
| **F27** | GET redirect holds `id_token_hint` with proxy debug logging | Test catches raw token in logs/telemetry |
| **F28** | Logout URL holds `access_token` or `refresh_token` | Test catches and blocks credential leak |
| **F29** | RP logout succeeds while refresh token remains server-side | Deleted/revoked per declared logout policy, or limitation documented |
| **F30** | AS revokes RT while RS accepts unexpired JWT AT | Test reflects actual revoke/TTL model rather than assuming instant |
| **F31** | Opaque AT revoked, RS caches `active=true` | Rejection delay stays within revocation freshness policy |
| **F32** | Multi-issuer callback uses another OP's state | Issuer/client/URI contexts stay isolated |
| **F33** | Multi-tenant logout for tenant-A accidentally deletes tenant-B grant | Affects only user/policy-authorized scope |
| **F34** | URL has CRLF/double-encoding or lookalike Unicode hostnames | No header injection/open redirect via parsing |
| **F35** | OP outage after RP local logout | Session not revived; uncertain OP status communicated |
| **F36** | Browser hits signed-out page repeatedly | Creates no login state or privilege shift; idempotent UI |
| **F37** | Attacker embeds GET logout URL in email/chat | Cannot force RP logout bypassing CSRF policy |
| **F38** | User A logs out while browser holds account B at OP | Never assume OP deleted the right account without verification per OP |
| **F39** | Mobile app uses unregistered custom-scheme post-logout URI | Reject unregistered or ambiguous app-ownership callbacks |
| **F40** | 303 after POST logout followed by GET | Browser does not replay POST body carrying session/CSRF across redirect |
| **F41** | APM logs logout state and user claims | Redaction and retention guard correlation/PII data |
| **F42** | User clicks sign-in immediately post-OP logout | New login goes through OIDC authorization/PKCE; never reuses logout callback |

**For every negative test, verify both real backend state and the HTTP response.** A 302 pointing to the right host does not prove the server session is invalid; likewise, a "Signed out" page does not prove refresh tokens were revoked or APIs reject unexpired JWT access tokens.

## 25. Integration tests for three critical boundaries

### Test A — Preventing open redirects and logout CSRF

~~~text
Given:
  RP has ACTIVE session A.
  Only registered post-logout URI:
    https://app.example.org/signed-out/callback
When:
  Cross-origin browser sends GET /logout?returnUrl=//evil.test.
Then:
  Logout must not trigger because GET is disallowed.
  No 302/303 Location to evil.test.
  Session A follows pre-unauthorized-request policy.

When:
  RP receives valid POST /logout with CSRF and session A.
Then:
  RP invalidates session A and chooses fixed registered URI.
  Ignores any browser-supplied returnUrl.
~~~

### Test B — Callback state after login session deletion

~~~text
Given:
  RP session A authenticated by OP-A.
  RP generates logout state S1 in short-TTL server-side transaction store.
  RP invalidated session A.
When:
  OP-A redirects browser back to registered callback with state S1.
Then:
  RP validates S1, browser binding, and consumes once.
  RP displays public signed-out page.
  Never recreates session A or issues new tokens.

When:
  Attacker sends wrong state S2 or replays S1 in another browser.
Then:
  RP refuses correlation.
  Never restores session or redirects to attacker-supplied URL.
~~~

### Test C — Separating logout UX from actual revocation

~~~text
Given:
  RP holds RT1 and AT1 for Orders API.
  AT1 has 10 minutes left, aud=orders-api, scope=orders:read.
When:
  User logs out; RP invalidates session and requests RT1 revocation.
  Browser redirected by OP to signed-out callback.
Then:
  RP session must be invalid and RT1 cannot refresh if AS revoked.
  API behavior on AT1 must match active AS/RS revocation policy.
  If AT1 is self-contained JWT without denylist, test records
  its continued acceptance until exp.
  Never use successful callback as assertion that AT1 is guaranteed invalid.
~~~

**For "immediate logout across all devices"**, add tests for multiple RPs, multiple browser sessions, Back-Channel Logout delivery, event retries, Redis/introspection caches, grant revocation, and token families. Never add a single redirect loop and call it sufficient proof for global logout.

## 26. Post-logout redirect design checklist

1. **Goal:** Are local RP logout, OP SSO logout, Single Logout, and OAuth token revocation clearly separated?
2. **Trusted OP:** Does `end_session_endpoint` come from verified OIDC configuration/issuer allowlists instead of arbitrary queries?
3. **Session context:** Are issuer, client ID, and ID token hint captured from the exact authenticated account session?
4. **Local logout:** Is the server-side session truly invalidated before showing success, and cookies deleted with matching name/path/domain?
5. **CSRF:** Do intentional actions use POST/CSRF so external GETs/images/links cannot force logout?
6. **Registered URI:** Is `post_logout_redirect_uri` registered for that client and enforced by the OP?
7. **No open redirects:** Avoid arbitrary `returnUrl`, prefix matches, wildcards, or scheme-relative redirects?
8. **Separate callbacks:** Are login `redirect_uri` and post-logout redirect URIs configured on separate routes?
9. **State:** CSPRNG, short TTL, transaction stored independently of login session, browser binding, and one-time consumption?
10. **OP request:** Are `id_token_hint`/`client_id`/`logout_hint` sent per profile without turning them into bearer API credentials?
11. **Privacy:** Never log ID token hints, access/refresh tokens, logout URLs, correlation cookies, or unnecessary PII?
12. **Transport:** Proper TLS and HTTP encoding; consider POST to OP when supported?
13. **RP and OP:** Fallbacks ready if OP lacks support, skips redirects, or user closes tab?
14. **UX:** Communicate exact logout scope without claiming "all devices" lacking evidence?
15. **Cookies/caches:** Handled browser Back, BFCache, cross-tab UI state, and `no-store` for sensitive data?
16. **SLO:** Are Front-/Back-Channel Logout or server-side session invalidation monitored/measured if required?
17. **Revocation:** Are RT/AT/grants handled per dedicated logout policy, and does RS know real revocation latency?
18. **Token validation:** Do APIs still verify issuer, audience, expiry, scope, and object permissions, rejecting ID/refresh tokens as ATs?
19. **Multi-issuer:** Does the logout transaction pin the exact OP/client/post-logout URI/tenant to avoid mix-ups?
20. **Mobile/SPA/BFF:** Are credentials and callbacks tailored to each client type's security capabilities?
21. **Failure tests:** Tested wrong state, expired state, replay, wrong URI, OP outage, token leaks, and open-redirect fuzzing?
22. **Audits:** Distinguish RP session invalid, OP request sent, callback correlated, and token revocation confirmed without saving raw credentials?
23. **Operations:** Prepared for OP metadata/`end_session_endpoint`, signing key, or registered URI changes?
24. **User guidance:** Provide instructions for lingering SSO sessions on shared devices or sibling applications?

## 27. Self-assessment questions

**1. Does a post-logout redirect automatically delete sessions?** No. Redirecting is navigation; RP/OP must explicitly invalidate sessions per policy.

**2. Is `post_logout_redirect_uri` the same as the `redirect_uri` receiving authorization codes?** No. They serve separate purposes and have separate registration/validation.

**3. Where does `end_session_endpoint` come from?** From **trusted, verified OP metadata/configuration**, never guessed URLs or arbitrary browser endpoints.

**4. Is `id_token_hint` an access token for calling APIs?** No. It is an ID token sent as a hint to the OP in logout requests and must be protected in browser transit.

**5. What does `state` in a post-logout callback prove?** It lets the RP correlate an initiated transaction; it does not prove full OP logout or token revocation.

**6. Why not check `returnUrl` using `startsWith` on the app's domain?** Prefix matching is bypassed via longer hostnames, userinfo syntax, scheme-relative URLs, encoding tricks, and URL parser quirks.

**7. If the OP does not redirect back, should the RP session stay active?** Never depend on the OP callback; once local logout succeeds, the RP session must stay invalid.

**8. Does logging out of one RP automatically log out all other RPs on the same OP?** Not by default. Single Logout mechanisms like front/back channel or separate coordination policies are required.

**9. Does revoking a refresh token make all old JWT access tokens immediately rejected by RSs?** Not automatically. Status checks/denylists/introspection or accepting remaining TTL per policy are needed.

**10. Why use POST for local logout actions?** Mitigates logout CSRF triggered by GETs/links/images; pair with proper CSRF protection/session validation.

**11. Can raw refresh tokens be placed into `post_logout_redirect_uri` for the OP to process?** No. Refresh tokens belong strictly to authorized AS token/revocation flows; never expose credentials in URLs.

**12. Should a valid callback state create a new login session?** No. Logins happen strictly via verified authorization/OIDC flows; logout callbacks serve public post-session pages.

**13. How do Front-Channel Logout and Back-Channel Logout differ?** Front-channel traverses the browser and can be blocked by browser policies; back-channel uses server-to-server notifications with Logout Tokens requiring validation.

**14. If a user logs out, clicks Sign in again, and immediately authenticates at the OP, was local logout broken?** Not necessarily. The OP SSO session may remain active while the RP local session was properly deleted.

**15. In multi-issuer setups, which user-supplied parameter decides which OP to log out?** None—never let arbitrary params decide; use the **trusted issuer/client bound to the session**.

**16. What is the single most important test to conclude "post-logout redirects are secure"?** Verify **RP session invalidation**, **registered URIs with zero open redirects**, **valid/replay-safe callback state**, **no credential leakage**, and accurate representation of **OP/token/RS revocation**.

## 28. Standards and summary

Key specifications to consult when designing for a specific OP:

- **OpenID Connect RP-Initiated Logout 1.0:** parameters and flows for an RP requesting OP logout, including **`id_token_hint`, `post_logout_redirect_uri`, and `state`**.
- **OpenID Connect Front-Channel Logout 1.0:** browser-mediated logout notifications between OP and RPs.
- **OpenID Connect Back-Channel Logout 1.0:** server-to-server notification via **Logout Token**; RP must check signature, claims, and anti-replay per profile.
- **OpenID Connect Discovery 1.0:** metadata enabling the RP to discover the OP and advertised endpoints when supported.
- **RFC 6749 / OAuth 2.0:** AS/RS/client roles and authorization flows; **authorization `redirect_uri`** has a distinct purpose.
- **RFC 7009 / Token Revocation:** client token revocation requests and response semantics.
- **RFC 7662 / Token Introspection:** RS verifying token status at the AS; cache freshness limits.
- **RFC 8725 / JWT Best Current Practices:** context-aware JWT validation, preventing algorithm/token-type confusion.

During implementation, **cross-check OP documentation, client type, actual registration, and supported profile versions**. Not every OP offers RP-Initiated Logout, supports POST, requires identical parameters, or implements Front-/Back-Channel Logout identically.

**Takeaway:** **Post-logout redirects navigate between trust domains; they are not proof that sessions and tokens have been invalidated.** The RP must **truly invalidate sessions**, the OP must validate **`end_session_endpoint`/registered `post_logout_redirect_uri`**, and callbacks need **transaction-bound CSPRNG `state`, short TTLs, and replay defense**. Never accept arbitrary **`returnUrl`** values, never leak ID/access/refresh tokens via URLs or telemetry, and never confuse **local logout, OP logout, Single Logout, and OAuth token revocation**. Finally, Resource Servers must continue verifying **issuer, audience, expiry, scope, and resource permissions**, because a user viewing a "Signed out" page does not stop a stolen access token from being replayed.
