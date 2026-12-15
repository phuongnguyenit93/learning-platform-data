# RP-Initiated Logout

## 1. What is RP-initiated logout and what problem does it solve?

In the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, **RP-initiated logout** is an **OpenID Connect (OIDC)** mechanism allowing a **Relying Party (RP)**—an application that logged a user in via an **OpenID Provider (OP)**—to **initiate a request to end the login session at the OP**. It is standardized in **OpenID Connect RP-Initiated Logout 1.0**.

Example: Alice logs into the `sales-dashboard` application through the OP `https://auth.example.test`. Later Alice chooses **Log out**. Proper behavior can include:

1. The application ends Alice's **local session**, clearing/invalidating cookies and RP-side authentication data.
2. The RP redirects Alice's browser to the **OP's `end_session_endpoint`** along with appropriate logout parameters.
3. The OP identifies the current browser session, applies logout policy/conditions, and ends the matching **OP SSO session** if the request is accepted.
4. The OP can return the browser to the RP's **registered `post_logout_redirect_uri`**.
5. The RP displays the signed-out status in its application; if sessions exist at other RPs or access/refresh tokens remain, they are handled via **complementary mechanisms**.

**Logging out of the app does not mean logging out of the OP, and logging out of the OP does not mean all issued access tokens are revoked.** This distinction must be clear from the start.

> **Key point:** **RP-Initiated Logout** is a **protocol for coordinating browser logout between the RP and OP**. It is **not** an RFC 7009 token revocation endpoint, not an API for an RS to check `active` status, and does not guarantee clearing local sessions in other applications without front-/back-channel logout integration.

In this lesson, the `example.test` domain, client IDs, tokens, and URIs are illustrative data only, not real credentials or endpoints.

### Learning objectives

After studying this lesson, you will be able to:

- Distinguish **RP local logout**, **OP SSO logout**, **RP-initiated logout**, **Front-Channel/Back-Channel Logout**, **OAuth token revocation**, and **consent withdrawal**.
- Discover the OP `end_session_endpoint` from **trusted** discovery metadata.
- Explain `id_token_hint`, `client_id`, `logout_hint`, `post_logout_redirect_uri`, `state`, and `ui_locales`.
- Design the browser flow and safe cleanup ordering, controlling **CSRF, open redirects, callback state, session fixation, and ID token leakage**.
- Understand logout limits when **JWT access tokens are unexpired**, refresh tokens remain valid, across multiple tabs, multiple RPs, federation, and OP outages.
- Use **Spring Security OAuth2 Login** and `OidcClientInitiatedLogoutSuccessHandler` in their proper roles, with tests and fail-safe plans.

## 2. Sessions, tokens, and permissions that may persist when Alice clicks Logout

To evaluate logout accurately, separate the states:

| State | Where does it live? | When Alice clicks Logout at `sales-dashboard` |
| --- | --- | --- |
| **RP local session** | Browser cookie + `sales-dashboard` session store | RP must end its own session |
| **OP/IdP SSO session** | Browser cookie and session store at `auth.example.test` | Only ends when OP logout succeeds per policy |
| **Local sessions of other RPs** | `hr-dashboard`, `wiki-app`, `billing-app` | Do not vanish automatically without separate logout notification/integration |
| **Access token (AT)** | Browser, BFF/token store, API caller | May survive until `exp` or until RS learns of revocation |
| **Refresh token (RT)** | Client token store | Requires RFC 7009/AS grant revocation or separate mechanism to block obtaining new ATs |
| **Authorization grant/consent** | AS policy/consent store | Not automatically removed because OP ended SSO session |
| **OIDC ID token** | Held by RP as authentication evidence | Can be used as `id_token_hint` to help OP identify session; not an AT |
| **Domain permissions** | RS/IAM/ACL application | Do not automatically change due to a single browser logout |

An organization often wants to **log out of RP and OP**, and also **revoke the client's RT/grant** per policy. Yet these three actions must be explicitly designed. Never put up a single Logout button and claim "all tokens were deleted system-wide" without a way to prove it.

### 2.1. Four roles in this lesson

| Role | Example | Responsibility |
| --- | --- | --- |
| **End-user** | Alice | Intentionally requests to end the application session |
| **Relying Party (RP)** | `sales-dashboard` | Owns local session, client identity, decides whether to transition to OP logout |
| **OpenID Provider (OP)** | `https://auth.example.test` | Owns OP SSO session, publishes logout endpoint, and enforces logout policy |
| **Resource Server (RS)** | `orders-api` | Verifies OAuth AT for issuer/audience/expiry/scope and ACL; does not infer token revocation from browser logout |

The RP is simply an OAuth client using OIDC for user authentication; the OP is an OIDC-capable authorization server. The RS may belong to the same organization but is not a direct participant in browser OP logout.

### 2.2. Logging out is not an authorization decision

OIDC `openid` requests end-user authentication. OAuth scopes such as `orders.read` grant API access within policy bounds. When Alice logs out:

- **It ends the login session**, not automatically granting or removing employee roles.
- **Does not** alter scopes or audiences inside an already-signed JWT AT.
- **Does not** turn an ID token into an access token.
- **Does not** replace object/tenant authorization checks at the RS.

If a user's account is locked or an admin strips API permissions, state checks/denylists/introspection or tight TTLs are needed to enforce policy faster than unexpired ATs.

## 3. Distinguishing five logout and revocation mechanisms

| Mechanism | Initiator/target | Goal | What is not guaranteed |
| --- | --- | --- | --- |
| **RP local logout** | RP → local session store/browser cookie | Prevent reuse of the RP session | Ending OP SSO session or other RPs |
| **OIDC RP-Initiated Logout** | RP sends browser → OP `end_session_endpoint` | Ask OP to end browser SSO session | Revoking all RTs/ATs or all RP sessions |
| **OIDC Front-Channel Logout** | OP → browser iframes/URLs at RPs | Notify logout via browser front channel | Guaranteed delivery when third-party cookies/tracking protection block |
| **OIDC Back-Channel Logout** | OP → RP logout endpoints server-to-server | Notify OP logout so RPs invalidate server-side sessions | Direct RS token revocation without extra design |
| **RFC 7009 Token Revocation** | Authorized client → AS revocation endpoint | Invalidate tokens, possibly cascading to grant/RT family per AS | Ending SSO cookies at OP or individual RP sessions |

An OP/RP may support only a subset of these mechanisms. **RP-Initiated Logout 1.0** defines how **an RP initiates**; **Front-/Back-Channel Logout** define how **notifications are delivered to RPs**. Do not treat these three mechanisms as synonymous.

### 3.1. Minimal scenario

~~~text
Alice logs out of sales-dashboard.
  sales-dashboard invalidates its own HTTP session.
  Browser is redirected to OP end_session_endpoint.
  OP terminates the matching browser SSO session.
  Browser returns to registered post_logout_redirect_uri.

Meanwhile:
  hr-dashboard may still hold its own RP session.
  orders-api may still accept a previously issued JWT AT.
  a valid RT may still mint new ATs unless AS policy/revocation blocks it.
~~~

If the requirement is "log out of all applications and invalidate all tokens", you must add OP notification coordination, RP session invalidation, RT/grant revocation, and RS token-status policies. **A single redirect to the OP is not enough** to satisfy that objective.

### 3.2. When is each option needed?

- **Log out of this application only:** typically only RP local logout is needed, especially to avoid disrupting OP SSO across other apps.
- **Log out of the active browser SSO system:** RP-Initiated Logout is how the RP asks the OP to end the SSO session.
- **Notify other RPs:** OP needs Front-/Back-Channel Logout per registration/policy, not just an RP-initiated request.
- **Block stolen tokens or log out one device:** dedicated AS revocation/RT token family and RS revocation freshness.
- **Revoke long-lived permissions/consent:** manage OAuth grant/consent lifecycle, not just clearing session cookies.

## 4. OP `end_session_endpoint`: source of trust and discovery

The Relying Party must know **the exact OP** that issued the ID token and where that OP handles logout. OIDC Discovery metadata may advertise `end_session_endpoint`, for example:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: auth.example.test
Accept: application/json
~~~

Illustrative response:

~~~json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "jwks_uri": "https://auth.example.test/oauth2/jwks",
  "end_session_endpoint": "https://auth.example.test/connect/logout"
}
~~~

**`end_session_endpoint` is not a fixed URL path across every OP.** A provider might use `/connect/endsession`, `/protocol/openid-connect/logout`, or another path. Never guess the endpoint by appending `/logout` to the issuer and sending an ID token there.

### 4.1. Metadata trust rules

1. The RP starts from an approved **expected issuer** and the registration bound to the OIDC login.
2. Metadata is fetched over **HTTPS with certificate and hostname validation**.
3. The RP matches `issuer` in metadata against the configured issuer, per OIDC Discovery rules.
4. Only use `end_session_endpoint` from **trusted provider metadata/config**; never take it from request queries, session cookies, unverified claims, or attacker headers.
5. In multi-issuer systems, bind the logout transaction to the **exact registration/OP** that authenticated the user.
6. If metadata omits a logout endpoint and no other trusted config exists, the RP must not send the ID token to an arbitrary URL; perform local logout and communicate the OP logout limitation.

HTTPS only proves connection to the chosen host; it **does not prove** that host is authorized to receive Alice's ID token. Selecting the right issuer/endpoint is an independent trust boundary.

### 4.2. Distinguishing five endpoint types

| Endpoint | Purpose | Who interacts? |
| --- | --- | --- |
| `authorization_endpoint` | OIDC/OAuth authorization request, login, and issuing authorization codes | Browser |
| `token_endpoint` | Code/refresh/token-exchange grants and issuing AT/ID tokens | Client over back channel |
| `end_session_endpoint` | RP-initiated OP SSO logout | Browser, usually GET redirect |
| `revocation_endpoint` | RFC 7009 revocation of AT/RT per client/AS policy | Authorized client over back channel |
| `introspection_endpoint` | RFC 7662 token `active`/metadata check | Authorized RS over back channel |

Sending an RT to `end_session_endpoint` instead of an RFC 7009 revocation endpoint is a design bug. Having an RS call `end_session_endpoint` to check whether an AT is still alive is likewise a protocol misuse.

## 5. Standard parameters of an RP-Initiated Logout Request

OIDC RP-Initiated Logout 1.0 defines the primary parameters:

| Parameter | Spec status | Source/meaning | Precautions |
| --- | --- | --- | --- |
| **`id_token_hint`** | **RECOMMENDED** | ID token previously issued by OP to RP, helping OP identify user/client/session | Do not send AT/RT here; guard against URL/log leakage |
| **`logout_hint`** | **OPTIONAL** | Hint about the user/session to log out (e.g., login hint per OP contract) | Hint is not proof; do not trust self-asserted data as authentication |
| **`client_id`** | **OPTIONAL** | Identifies RP client; helpful if `id_token_hint` is omitted or OP needs registration | Insufficient alone to verify browser session since client_id is public |
| **`post_logout_redirect_uri`** | **OPTIONAL** | URI RP wants the browser returned to after OP logout | Must be verified by OP against **registered post-logout redirect URIs** |
| **`state`** | **OPTIONAL** | RP-generated value to bind OP logout redirect to logout transaction | Random, one-time, bound to RP browser/session; exact verify on callback |
| **`ui_locales`** | **OPTIONAL** | Preferred OP UI language | Does not affect authentication/authorization |

In a GET request, these parameters must be properly **URL-encoded**; never append raw ID tokens or unencoded URIs via simple string concatenation. The OP **MUST support HTTP GET** for RP-Initiated Logout Requests; the OP **MAY support HTTP POST** depending on implementation and policy. Because GET carries `id_token_hint` in the URL, take extra care with logs, referrers, history, and URL recipients.

### 5.1. `id_token_hint` is a hint, not a bearer AT or revocation command

An ID token may contain claims:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice-742",
  "aud": "sales-dashboard",
  "sid": "op-session-example-932",
  "iat": 1893455700,
  "exp": 1893456000
}
~~~

This is **an illustrative payload only**, not a validly signed JWT. The RP should only use an ID token **that was verified in the corresponding OIDC session** as a hint. `sid` is a session identifier used in certain OIDC logout profiles when issued by the OP; it is not mandatory in every ID token and must not be fabricated expecting the OP to understand it.

The OP evaluates `id_token_hint` according to its policies and active sessions. An ID token past `exp` can sometimes still serve as an **identifying hint** per OP implementation/spec, but expiry bypass must never be treated as authentication proof. Never use `id_token_hint` to verify OAuth scopes at an RS.

### 5.2. `client_id` alone does not permit arbitrary redirects

`client_id=sales-dashboard` is usually a public identifier. Attackers can know it too. Therefore, the OP must check that the post-logout redirect URI belongs to a valid registration and sufficient RP/context identification; never trust a standalone `client_id` to send the browser to an arbitrary URL.

If `id_token_hint` is omitted, adding `client_id` helps the OP identify the registration yet **does not guarantee silent logout/redirect**; the OP may demand user confirmation or other trusted context per spec/policy.

### 5.3. `post_logout_redirect_uri` differs from OAuth `redirect_uri`

OAuth authorization callback:

~~~text
redirect_uri=https://portal.example.test/login/oauth2/code/company
~~~

OIDC logout callback:

~~~text
post_logout_redirect_uri=https://portal.example.test/signed-out
~~~

These are **two distinct URI types serving different purposes** and may require separate registration/trust at the OP. Disallow wildcard URLs, `javascript:` schemes, forwarding through open redirects, or browser-supplied redirect URIs.

### 5.4. `state` is for correlation, not a substitute for CSRF protection on local logout

The RP should generate a random `state` **unique to each logout transaction**, store it securely (e.g., short-lived server-side record or protected cookie/session), and exact-match the value returned by the OP on redirect.

However, `state` **does not** protect the RP's `POST /logout` endpoint from CSRF if that endpoint lacks CSRF validation. They are two different things:

- **CSRF defense at RP local logout:** controls who can initiate the session-deletion action.
- **`state` at OP callback:** binds the OP redirect back to the right logout transaction, preventing callback mix-up/replay.

Never use `state` as an access token, login credential, or proof that the OP revoked all RTs.

## 6. Standard flow from the Logout button to the OP and back to the RP

Assume `sales-dashboard` is a **Spring MVC/BFF** holding sessions on the backend. User Alice has valid sessions at RP and OP, and intentionally clicks Logout.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant RP as sales-dashboard / RP
    participant OP as auth.example.test / OP
    participant S as Session store / Token store
    U->>RP: POST /logout + CSRF token
    RP->>RP: Verify local session & logout request
    RP->>S: Invalidate RP session / cookie; clean up token state
    RP->>RP: Retrieve ID token from verified Authentication
    RP->>RP: Build OP logout request, state if used
    RP-->>U: HTTP 302 Location: trusted end_session_endpoint
    U->>OP: GET /connect/logout? id_token_hint=...&...
    OP->>OP: Verify RP context and browser OP session
    opt Policy requires confirmation
        OP->>U: Logout confirmation page
        U-->>OP: Confirm
    end
    OP->>OP: End OP SSO session per policy
    OP-->>U: Redirect to registered post_logout_redirect_uri
    U->>RP: GET /signed-out?state=...
    RP->>RP: Verify callback state if used
    RP-->>U: "Signed out" page (no auto login)
~~~

**The diagram illustrates a successful path**, not a guarantee that the OP will execute every step or redirect in all cases. If `end_session_endpoint` is unsupported, the OP session may remain. If the browser fails to follow the redirect, the local session has ended while OP logout has not happened.

### 6.1. Start with an intentional action

Applications should provide **POST Logout** with CSRF protection for browser cookie-based sessions. A GET link that mutates sessions can be triggered externally via images/links/prefetch, causing **logout CSRF** or session disruption.

If a product requires GET logout for compatibility, it must evaluate anti-CSRF/confirmation and UX; never assume GET instead of POST is safe by default just because the OP `end_session_endpoint` supports GET. **POST at the RP** and **GET redirect to the OP** are two separate requests.

### 6.2. Create the logout transaction before losing needed session data

The RP must prepare:

- Identify the **client registration/OP issuer** from the authenticated session.
- Retrieve the **OP-issued, RP-verified ID token** from the security context, if available.
- Pick `post_logout_redirect_uri` from an allowlist/config, never from an arbitrary `returnTo` query.
- Generate `state` if correlation is needed; store it in a mechanism that **survives briefly after local session invalidation**.
- Determine policies for server-side AT/RT handling and auditing.

A real-world bug: the RP creates `state`, stores it **only inside the HTTP session**, and immediately invalidates the entire session. When the OP redirects back, the RP no longer has the state record to verify. The fix is a **one-time, short-lived logout transaction store** or an appropriately protected same-site cookie with strong binding; do not drop state verification instead.

### 6.3. Local session cleanup must be durable

The RP should:

1. Destroy the old session identifier on the server or mark it invalid.
2. Delete the session cookie with matching **name/path/domain** attributes; never write a cookie on a different path.
3. Delete token/authorized-client state per policy; handle RT revocation separately if needed.
4. Clear CSRF/session-bound state and prevent session fixation.
5. Set `Cache-Control: no-store` or suitable cache policies on sensitive content, guarding Back/forward cache and API responses.
6. Ensure a browser sending the old session cannot call RP-protected internal APIs.

Never simply display a "Logout successful" message on the frontend while leaving the backend session and RT reusable. Conversely, successful local session cleanup **does not** by itself prove the OP ended SSO.

### 6.4. Illustrative HTTP logout redirect

The RP can return:

~~~http
HTTP/1.1 302 Found
Location: https://auth.example.test/connect/logout?id_token_hint=<url-encoded-id-token>&post_logout_redirect_uri=https%3A%2F%2Fportal.example.test%2Fsigned-out&state=<opaque-random-state>
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

This is an **illustrative** URL; real values must be built by a library encoder rather than manual string concatenation. OPs may support POST logout requests to reduce ID token exposure in URLs, though **GET is the method the spec requires OPs to support**. Do not assume an OP accepts POST if it only supports GET.

### 6.5. Post-logout callback

Once the OP validates `post_logout_redirect_uri`, it can redirect the browser back to:

~~~http
GET /signed-out?state=<opaque-random-state> HTTP/1.1
Host: portal.example.test
~~~

The RP:

- Performs an exact comparison of `state` against a valid pending logout transaction (if state was sent).
- Consumes `state` **once** and enforces timeouts.
- Displays only a public logout page, without recreating the deleted session.
- Does not use this callback as proof that all ATs/RTs were revoked.
- Does not redirect onward to any un-allowlisted `next=...` query parameter.

### 6.6. Why browser redirects are best-effort only

The user may close the tab right after the RP returns 302, lose connectivity, block navigation, or the OP may return an error. Thus:

~~~text
RP local session invalidated:   YES (server-side, committed).
Browser reached OP logout:     UNKNOWN until browser follows redirect.
OP session ended:              UNKNOWN without OP protocol signal/state.
User returned to RP callback:  MAYBE.
AT/RT revoked at AS:          NOT INFERRED from redirect.
~~~

UX design must reflect true state. If OP logout is unconfirmed, state "You have signed out of this application. Your login session at the identity provider may still be active" and offer appropriate next steps rather than claiming system-wide logout.

## 7. Session state machine and error branches

Because RP and OP do not share a transaction database, logout states can **drift out of sync**:

~~~mermaid
stateDiagram-v2
    [*] --> AUTHENTICATED: OIDC login / RP session active
    AUTHENTICATED --> LOCAL_LOGOUT_REQUESTED: User submits POST /logout
    LOCAL_LOGOUT_REQUESTED --> RP_INVALIDATED: Server invalidates RP session
    RP_INVALIDATED --> OP_REDIRECT_PREPARED: Build trusted logout request
    OP_REDIRECT_PREPARED --> OP_PENDING: Browser visits end_session_endpoint
    OP_PENDING --> OP_ENDED: OP accepts & ends SSO session
    OP_PENDING --> OP_UNCONFIRMED: Browser interrupted / OP error
    OP_ENDED --> REDIRECT_COMPLETE: Registered callback + state
    OP_UNCONFIRMED --> [*]
    REDIRECT_COMPLETE --> [*]
~~~

This is an **application-level state machine for UX/observability design**, not mandatory OIDC RP-Initiated Logout states. Only the RP decides the state of the **local session**; only the OP decides the state of the **OP SSO session**.

### 7.1. Never call an unknown outcome "OP logout success"

Scenario:

~~~text
T0   RP invalidates local session.
T1   RP sends 302 to OP logout endpoint.
T2   Browser loses network before visiting OP.
T3   Alice returns to RP; RP sees no local session.
T4   Alice clicks Login; OP SSO cookie still valid.
T5   OP can issue new OIDC authorization without prompting password.
~~~

At `T3`, local logout succeeded; OP logout **never happened**, so re-login can occur silently. Do not "fix" this by stripping OIDC state/nonce or assuming `prompt=login` revokes all ATs. Evaluate whether product requirements call for local logout or full SSO logout, and design UX/retry safely without exposing credentials.

### 7.2. OP may require a confirmation page

The OP may not be able to determine which session to log out, may receive an unsuitable `id_token_hint`, or may hold multiple OP account sessions in the browser. Per policy/spec, the OP can prompt for user confirmation instead of silent logout. The RP must never treat a public `client_id` and `logout_hint` as proof that the user authorized logout.

### 7.3. OP timeout does not mean local logout failed

If the RP session has already been destroyed:

- Rendering an OP logout error experience **must not recreate the old session**.
- Never restore deleted RTs or ATs just to "retry logout".
- You may offer the user a bounded flow to retry visiting the trusted OP logout endpoint.
- Mark OP logout status as **unknown**, not success.
- Never place raw `id_token_hint` into client-side logs or support tickets for debugging.

### 7.4. A logout request must not stay valid forever

Constraints:

- Short TTL on logout transaction state, replay protection.
- Exact match on registered redirect URI; no wildcards.
- Never reuse a previous logout's state for another user.
- If the RP is already logged out, repeatedly sending the same logout URL can cause awkward OP UX; ensure idempotent local cleanup.
- `id_token_hint`/OP logout requests must stay bound to the exact issuer/client context without mixing sessions.

## 8. Multiple apps, multiple tabs, and SSO: who is actually logged out?

Suppose Alice uses three applications:

~~~text
OP SSO session:      S-OP-123
RP-A sales-dashboard: session S-A
RP-B hr-dashboard:    session S-B
RP-C wiki-app:        session S-C
~~~

Alice logs out at RP-A. After the OP ends SSO session `S-OP-123`, **`S-B` and `S-C` do not vanish automatically** just because the OP cookie was deleted. They are local sessions managed by two separate RPs.

### 8.1. If OP only supports RP-Initiated Logout

~~~text
RP-A local session invalidated.
OP SSO session invalidated.
RP-B still has local session cookie.
RP-C still has local session cookie.
~~~

RP-B and RP-C can continue serving locally authenticated requests until they check session/OP state or receive a logout notification. In a system demanding single logout, this design is incomplete.

### 8.2. Front-Channel Logout and browser restrictions

With **OIDC Front-Channel Logout**, the OP can instruct the browser to load the RPs' logout URIs, typically via iframes. RPs can use the OP's `iss` and `sid` if provided by the profile to determine which session to invalidate.

Risks:

- Third-party cookies blocked or SameSite policies prevent the RP from receiving its session cookie.
- Iframe/network/JS policies block the logout URI from completing.
- User closes the tab before the browser loads all logout frames.
- RPs vary in their ability to verify `iss`/`sid`.

Do not rely on front-channel logout **alone** if requirements strictly mandate ending all RP server sessions even when the browser skips requests.

### 8.3. Back-Channel Logout

With **OIDC Back-Channel Logout**, the OP sends a signed **Logout Token** to the RP's registered back-channel logout URI via a server-to-server request. The RP verifies the token, locates the relevant session, and invalidates server-side sessions.

A Logout Token may contain:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "hr-dashboard",
  "iat": 1893455700,
  "jti": "logout-event-example-22",
  "sid": "op-session-example-932",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
~~~

This payload is **illustrative only**, not a real signed Logout Token JWT. A Logout Token is neither an ID token nor an AT; `events` defines the logout event. The RP must verify **signature, expected issuer, audience, event semantics, timestamps, `jti` replay, and `sid`/`sub` per profile**; Back-Channel Logout Tokens **must not contain `nonce`** per spec. If the OP uses `sid`, the RP must securely store the OP session ↔ local sessions mapping right at login.

Never treat an unverified HTTP POST to `/backchannel-logout` containing `sid=...` as sufficient; without Logout Token verification, an attacker could log out users en masse.

### 8.4. Combining RP-Initiated and Back-Channel

A complete SSO logout deployment might do:

1. RP-A receives Alice's request and destroys its local session.
2. Browser goes to OP `end_session_endpoint` (RP-Initiated).
3. OP ends the OP SSO session.
4. OP dispatches Back-Channel Logout Tokens to registered RP-B/RP-C.
5. RP-B/RP-C verify Logout Tokens and invalidate local sessions per `sid`/`sub` context.

Even this model **does not** automatically revoke all OAuth ATs/RTs at RSs; tokens/grants require separate policies. Verify OP back-channel support via metadata/registration and test end-to-end.

### 8.5. Multiple tabs of the same RP

A browser can have `sales-dashboard` open in tabs A and B. When A logs out:

- The server session is invalidated, so new requests from B must be rejected or redirected to login.
- Tab B's UI may still display already-rendered/cached data.
- BroadcastChannel/client events can be used **to improve UX**, yet server-side session invalidation is decisive.
- The frontend cannot clear `HttpOnly` cookies via JavaScript alone; the backend must manage sessions/cookies.
- Never treat a "Logged out" UI screen as proof that all tabs have stopped holding tokens.

### 8.6. OP federation and upstream IdPs

The OP may federate to an upstream corporate IdP/social provider. RP-Initiated Logout at **the OP directly issuing ID tokens to the RP** does not guarantee the upstream IdP or federated session ends; that depends on logout propagation and the contract between the OP and upstream IdP.

If Alice logs in again and the upstream IdP still holds a session, she may be reauthenticated without entering a password. Clarify whether the product wants **RP logout**, **OP logout**, or **full federated logout**; never claim the third unless verified.

## 9. AT, RT, and consent after RP-initiated logout

### 9.1. ID token is an identity hint, not API authorization

The ID token in `id_token_hint` helps the OP understand the RP/login context; never send the ID token in `Authorization: Bearer ...` to `orders-api`. Resource APIs must only accept OAuth ATs with the proper issuer, token purpose, audience, scope, and domain ACL.

### 9.2. Refresh tokens are not guaranteed to be revoked

If the RP holds an RT, sending the browser to `end_session_endpoint` **is not an RFC 7009 revocation request**. Depending on the OP, logout may revoke grant/session tokens per internal policy, but **do not assume it**. If security requires blocking new AT issuance, the application/AS must:

- Revoke the RT or grant via RFC 7009/AS-supported mechanisms.
- Clean up the local authorized-client/token store.
- Enforce refresh-token rotation/reuse detection if RTs continue to be used under the grant.
- Verify revocation takes effect for the intended scope (per-device, per-client, all sessions) with proper client authentication.

A common mistake is deleting the RT in the browser while leaving a stolen RT copy valid at the AS. Local cleanup does not replace AS revocation.

### 9.3. Separate revocation endpoint and HTTP request

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-confidential-client-auth>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token>&token_type_hint=refresh_token
~~~

This is **illustrative RFC 7009 token revocation**, not RP-Initiated Logout. The AS normally returns HTTP 200 even if the token is already invalid per RFC 7009 to avoid token probing; clients must handle uncertain outcomes on network timeouts. Public clients and confidential clients use different authentication methods per registration.

**Do not** embed the RT in the `end_session_endpoint` URL or `post_logout_redirect_uri`.

### 9.4. Already-issued JWT ATs may still be accepted

Example:

~~~text
10:00  AS issues JWT access token, aud=orders-api, exp=10:15.
10:02  Alice logs out of sales-dashboard; RP session invalidated.
10:03  OP SSO session ended via RP-Initiated Logout.
10:04  Attacker still holds a previously leaked bearer AT.
10:04  orders-api only verifies JWT signature + exp:
       Token may still be accepted.
~~~

If the SLA demands immediate blocking after logout, you need **opaque introspection with tight cache freshness**, a JWT denylist/session-state check, a short risk-bounded AT TTL, or authorization state in the RS. RT revocation blocks new issuance but does not change the signature/`exp` of old JWTs.

### 9.5. Consent withdrawal differs from logout

Logout terminates a session per policy. **Withdrawing consent** can mean the user/admin revokes the client's permission to be issued future tokens. An OP logout does not automatically delete every consent record; withdrawing consent also does not necessarily terminate every open RP session.

Distinguish all three in audits/UX:

~~~text
session_logout:
  RP or OP authenticated session ended.

grant_revocation:
  AS no longer accepts RT/associated grant under policy.

consent_withdrawal:
  User/admin permission decision removed or updated.
~~~

Never report "account deleted" or "all permissions revoked" if only browser RP-Initiated Logout ran.

## 10. Threat model of RP-initiated logout

### 10.1. Logout CSRF at the RP

An attacker-controlled website embeds:

~~~html
<img src="https://portal.example.test/logout">
~~~

If the RP accepts **GET /logout** and destroys the session without proper protection, the attacker can force Alice out unintentionally. This is **logout CSRF**: usually causing UX disruption, and in some flows aiding session swapping or user confusion.

**Defense:** RP uses **POST /logout with CSRF protection**, checks method/session, and adds confirmation UX where needed. The OP `end_session_endpoint` can still use GET per the OIDC spec; that **does not mean RP local logout should use GET**.

### 10.2. Open redirect via `post_logout_redirect_uri`

An application receives:

~~~http
POST /logout?returnTo=https://attacker.example.test/phish HTTP/1.1
Host: portal.example.test
~~~

The RP then takes `returnTo` from the request and puts it straight into `post_logout_redirect_uri`. If the OP or RP permits loose URIs, the browser can be sent to the attacker's website right after logout, tricking the user into thinking a fake login page is legitimate.

**Defense:** RP selects URIs from strict config/allowlists; OP compares against **registered post-logout redirect URIs**. If return paths are supported, only accept **safe relative paths** under strict policy—no full URLs/open redirects, guarding against double-encoding bypasses.

### 10.3. OP logout endpoint injection

An RP reads `end_session_endpoint` from a query parameter:

~~~text
/logout?logoutEndpoint=https://attacker.example.test/collect
~~~

The RP appends `id_token_hint` and redirects the browser there. The attacker captures the ID token via requests/analytics/logs.

**Defense:** Endpoint must come from **trusted issuer metadata/registration**; never take a logout host from browser input. In multi-OP logins, pick the issuer/registration from the **RP-verified authenticated context**, not an email domain or unverified raw `iss`.

### 10.4. ID token leakage via GET URL

RP-Initiated Logout can place `id_token_hint` in a GET query. An ID token is not an API AT, yet it remains a **credential-like authentication assertion containing sensitive claims**. It can appear in:

- Reverse proxy/access logs, CDN, WAF, or APM tracing.
- Browser history, copied URLs, diagnostic screenshots.
- Referer headers when the OP logout page loads third-party resources without proper policy.
- Crash/support dumps and telemetry.

Defenses:

- Require HTTPS; never send to unknown redirect hosts.
- Redact `id_token_hint` and sensitive query params in proxies/gateways/logs.
- Apply `Referrer-Policy: no-referrer` or equivalent on relevant pages.
- Use only registered `post_logout_redirect_uri` values and limit third-party resources on logout pages.
- If supported by the OP and warranted by the threat model, consider POST RP-Initiated Logout Requests to reduce query URL exposure; **never assume every OP supports POST**.
- Keep the ID token in protected RP server context/BFF rather than printing to debug consoles.

### 10.5. Session confusion across multiple OPs

Alice logs into `sales-dashboard` via OP-A, Bob logs in via OP-B in another browser/tab. If logout code uses a single global OP URL and attaches OP-B's ID token, the app can send the assertion to the wrong provider and fail to log out or log out the wrong session.

**Defense:** Each authenticated RP session must bind **issuer, client registration, verified ID token, and OP logout endpoint**, never inferring from a global `lastProvider` variable. Across tabs/users, never share a global `lastIdToken`.

### 10.6. State callback replay/mix-up

An attacker guesses or obtains an old logout state and calls `/signed-out?state=...`, tricking the RP into thinking a recent OP logout succeeded. Even worse if the RP creates a login session from the callback.

**Defense:** Random, short-lived, one-time state bound to browser/transaction/issuer; exact comparison; logout callback **never creates authentication**. If state is missing or expired, the page can indicate redirect verification failed, without reactivating the RP session.

### 10.7. Browser logout does not equal token invalidation

An attacker steals a bearer AT before the user logs out. RP and OP clear cookies, yet the attacker replays the AT to the RS. If the API only verifies JWTs offline, the AT remains valid until `exp`.

**Defense:** Revoke RT/grant, measure AT revocation SLA, use introspection/denylist/state checks or tight TTLs; RS validates issuer/audience/scope/ACL, and consider sender-constrained tokens where needed.

### 10.8. Forged back-channel logout

RP accepts an HTTP POST with `sid` and invalidates sessions without verifying a Logout Token. An attacker sends forged notifications to log out users en masse.

**Defense:** Verify OIDC Back-Channel Logout Token **signature, issuer, audience, event, `jti` replay, `sid`/`sub`**, and timing bounds; never treat raw `sid`/`sub` headers as truth.

### 10.9. Multiple accounts at the OP

The OP may hold multiple user accounts in the browser. The RP should not try to log out "all accounts" merely because it knows one `sub`. `id_token_hint` and OP policy identify the matching session; the OP may request user confirmation. Choosing Logout from one RP **is not** authorization to wipe other accounts or lock other devices.

### 10.10. Logout request racing with refresh tokens

If the RP clears a session while a background worker uses an RT to refresh:

~~~text
T0: User clicks Logout.
T1: Background refresh begins with RT-1.
T2: RP removes authorized-client record and revokes RT-1.
T3: AS accepts refresh and issues RT-2 (race).
T4: Worker saves RT-2 into store after cleanup.
~~~

A new session/RT can **resurrect** after logout without coordination. Defenses:

1. Mark the session/grant **LOGGING_OUT/REVOKED** in the server store.
2. Stop spawning new refresh jobs and fence workers by session/grant generation.
3. Revoke the token family/grant per AS policy (if supported).
4. Prevent workers from saving RT-2 when the session generation is already logged out.
5. Implement cleanup/reconciliation when token endpoint/network outcomes are unknown.

This is an **OAuth token lifecycle/concurrency** issue, not an `end_session_endpoint` flaw. RP logout and OP logout are just two steps in a complete design.

## 11. Spring Security: OIDC login and `OidcClientInitiatedLogoutSuccessHandler`

Spring Security provides **`OidcClientInitiatedLogoutSuccessHandler`** to support RP-Initiated Logout for servlet applications using `oauth2Login()` with OIDC. The handler relies on **ClientRegistration/ProviderDetails** and the authenticated `OidcUser` to build a request to the OP logout endpoint per provider capabilities.

### 11.1. OAuth2/OIDC client configuration

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-op:
            issuer-uri: https://auth.example.test
        registration:
          sales-dashboard:
            provider: company-op
            client-id: sales-dashboard
            client-secret: INJECT_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
~~~

`INJECT_FROM_SECRET_MANAGER` is a placeholder; real secrets must be injected from a secure vault. The example is a **confidential backend**; for SPA/native public clients, never hardcode static client secrets and use Authorization Code + PKCE per client type.

RP-Initiated Logout only has OIDC context when login received an **ID token** and the provider supports `end_session_endpoint`. If the client only holds an OAuth AT without `openid`/ID token, do not expect the OIDC handler to know which OP session to log out.

### 11.2. Logout success handler bean

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.web.authentication.logout.LogoutSuccessHandler;

@Bean
LogoutSuccessHandler oidcLogoutSuccessHandler(
        ClientRegistrationRepository registrations) {

    OidcClientInitiatedLogoutSuccessHandler handler =
            new OidcClientInitiatedLogoutSuccessHandler(registrations);

    handler.setPostLogoutRedirectUri("{baseUrl}/signed-out");
    return handler;
}
~~~

The handler in supported Spring Security versions knows how to read the OIDC authentication context and construct the OP logout request. **Check your exact version**, because endpoint discovery, ID token hints, state handling, and fallback behavior can vary across releases; never assume a version automatically creates/verifies every logout transaction state without testing.

### 11.3. SecurityFilterChain protecting local logout

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.LogoutSuccessHandler;

@Configuration
class OidcWebSecurityConfiguration {

    @Bean
    SecurityFilterChain webChain(
            HttpSecurity http,
            LogoutSuccessHandler oidcLogoutSuccessHandler)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/signed-out", "/public/**").permitAll()
                .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        // Keep CSRF enabled for browser cookie-based sessions;
        // Spring defaults to POST /logout when CSRF is enabled.
        http.csrf(Customizer.withDefaults());

        http.logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .logoutSuccessHandler(oidcLogoutSuccessHandler));

        return http.build();
    }
}
~~~

**Note:** This is a Spring Security servlet 6.x example; adjust wiring/imports per version. `logoutSuccessHandler` receives the logout request's `Authentication` to extract the OIDC context. Do not register a custom `LogoutHandler` that wipes Authentication **before** the success handler can read the ID token hint without understanding Spring's filter lifecycle.

`deleteCookies("JSESSIONID")` is partial cleanup; if the cookie has a different name/path/domain or uses a distributed session store, verify proper cookie removal and server-side session invalidation. Do not rely solely on client-side cookie deletion.

### 11.4. Logout button using POST and CSRF

With Thymeleaf/Spring MVC, for example:

~~~html
<form method="post" th:action="@{/logout}">
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Log out</button>
</form>
~~~

**This is illustrative Thymeleaf markup**, requiring Spring/Thymeleaf integration so `_csrf` is available in the model/request and rendered server-side. Some setups auto-insert the hidden field with `th:action`; if so, avoid adding duplicate inputs. Inspect rendered HTML and real CSRF behavior; never hardcode tokens or let the browser generate random values mismatched with the session.

If using frontend fetch/SPA, send POST and the CSRF token per RP cookie/session policy; never disable CSRF globally just to make the Logout button easier to configure.

### 11.5. Registering `post_logout_redirect_uri` at the OP

In addition to the login redirect URI:

~~~text
https://portal.example.test/login/oauth2/code/sales-dashboard
~~~

ensure the OP permits the post-logout URI:

~~~text
https://portal.example.test/signed-out
~~~

OPs manage this list in client registration under provider-specific property names. `handler.setPostLogoutRedirectUri(...)` **does not register the URI with the OP**. If the OP has not allowed it, it may skip redirecting or show an error/logout confirmation; never disable URI checks to "fix" it.

### 11.6. `/signed-out` page is public and never auto-relogins

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class SignedOutController {
    @GetMapping("/signed-out")
    String signedOutPage() {
        return "signed-out";
    }
}
~~~

This page only displays local logout status. If the application requires manual `state` verification, additional filter/controller logic is needed **before trusting the callback**; the example above **does not** implement state verification on its own. Never create a local authenticated session from callback queries, and never treat an HTML page as proof that RTs were revoked.

### 11.7. Testing actual redirects instead of trusting config alone

In integration tests, verify:

- Truly log in using an OIDC test OP and receive a verified ID token.
- Send a valid **POST /logout** with CSRF.
- Verify the local session is invalidated.
- Verify the HTTP redirect targets the **registered `end_session_endpoint`**, with the expected ID token hint per framework/provider behavior.
- Verify `post_logout_redirect_uri` matches the allowlist.
- Use a fake OP to test callbacks/failures/missing endpoints, rather than merely testing that the handler bean instantiates.

A unit test checking that `OidcClientInitiatedLogoutSuccessHandler` was created **does not prove** the OP session terminated. Browser/integration tests and independent OP session checks are required.

## 12. When token revocation is needed: integrate without mixing protocols

A BFF may need both **RP/OP logout** and **RFC 7009 RT revocation**. They should be two **distinct tasks with separate outcomes/audits**.

### 12.1. Logout coordinator model

~~~text
POST /logout (CSRF validated)
  ├─ Capture trusted OIDC issuer/client/id_token context.
  ├─ Freeze client token refresh, fence concurrent workers.
  ├─ Invalidate local RP session + cookies immediately.
  ├─ Revoke RT / authorized grant via trusted AS back channel
  │   └─ Record success / unknown-outcome / failure for retry policy.
  ├─ Clear local authorized-client/token store.
  └─ Redirect browser to trusted OP end_session_endpoint
      └─ Optional registered post_logout_redirect_uri return.
~~~

Execution order can vary by architecture to avoid blocking requests during AS outages, yet these **invariants** must hold:

1. The local session is no longer valid after user logout.
2. No background refresh job can **write a new RT** back into the logged-out session.
3. Revocation/reconciliation is not skipped if the user closes the browser tab.
4. OP redirects never carry RTs or client secrets and do not wait on revocation.
5. OP logout outcomes are reported honestly; never claim success without evidence.

### 12.2. Java RFC 7009 back-channel request

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class RefreshTokenRevoker {
    private final URI endpoint = URI.create(
            "https://auth.example.test/oauth2/revoke");
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public int revoke(
            String refreshToken,
            String registeredClientAuthHeader) throws Exception {
        String form = "token=" + URLEncoder.encode(
                refreshToken, StandardCharsets.UTF_8)
                + "&token_type_hint=refresh_token";

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .header("Authorization",
                        registeredClientAuthHeader)
                .timeout(Duration.ofSeconds(7))
                .POST(HttpRequest.BodyPublishers.ofString(form))
                .build();

        HttpResponse<Void> response = http.send(
                request, HttpResponse.BodyHandlers.discarding());
        return response.statusCode();
    }
}
~~~

**Snippet limitations:** `registeredClientAuthHeader` must come from a **secure credential provider** bound to the client registration, never from browser input. Never log headers/tokens, never follow HTTP redirects automatically, and validate TLS/hostnames. Handle HTTP 200 (including invalid tokens per RFC), HTTP 401/429/5xx, network timeout **unknown outcomes**, retry/backoff/reconciliation, and per-grant policies. This is **an illustrative revocation client**, not a production coordinator.

### 12.3. Timeout during revocation

Scenario:

~~~text
RP sends POST /revoke RT-1.
AS commits revocation.
Network drops response.
RP sees timeout: status UNKNOWN.
~~~

Never restore the local session because the AS response was lost; never claim "RT successfully revoked" when uncertain. Bounded retries per RFC/AS contract can be safe, requiring idempotent semantics and guarding against token leaks/races. With rotated token families, block workers from issuing new RTs during cleanup.

### 12.4. Single-device logout vs. logout-all

If Alice has a laptop, TV, and phone:

- **Laptop RP logout** may only revoke the laptop's session/RT grant if the AS distinguishes them.
- **Log out all devices** may require the AS to revoke all user grants/sessions and notify RPs to invalidate; this carries different authority/risk.
- RP-Initiated Logout in the laptop browser **does not automatically** know about TV/phone sessions.

Never use a bare `sub` to indiscriminately revoke every user with the same email or every session in a tenant. Logout scope must be determined by trusted authenticated user/client/device/grant identifiers.

## 13. Self-managing logout transactions when callback `state` is needed

The framework can construct the OP logout request for the RP. However, if the product needs to **prove the callback belongs to the exact logout attempt**, build a **short-lived transaction store** independent of the destroyed RP session.

### 13.1. Minimal data

~~~json
{
  "transaction_id": "ltx-example-582",
  "state_digest": "<protected-digest-of-random-state>",
  "issuer": "https://auth.example.test",
  "client_registration_id": "sales-dashboard",
  "expected_post_logout_redirect_uri": "https://portal.example.test/signed-out",
  "browser_binding_digest": "<protected-browser-binding>",
  "created_at": "2026-11-23T02:30:00Z",
  "expires_at": "2026-11-23T02:35:00Z",
  "consumed_at": null
}
~~~

This is an **application-specific data model**, not standard OIDC JSON. It lets the RP check state after invalidating the local session without keeping the login session alive. In production:

- Use high-entropy random state; avoid emails, `sub`, timestamps, or sequential IDs.
- **Short and one-time** expiration; provide cleanup and bounded storage.
- Bind state to browser/request context via suitable cookie/secure flow. Never create a new **login session** from state.
- If storing state hashes/HMACs, use constant-time comparison and avoid leaking tokens in logs.
- Never store raw ID tokens/refresh tokens solely for state verification; those credentials have separate lifecycles.

### 13.2. Generating random state in Java 17

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class LogoutStateFactory {
    private static final SecureRandom RNG = new SecureRandom();

    public static String generate() {
        byte[] bytes = new byte[32]; // 256-bit random state
        RNG.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

This `state` is solely a **correlation secret**—never use it as a JWT signing key, global CSRF token across sessions, access token, or refresh token. Protect session/transaction bindings separately. 32 bytes from a CSPRNG is a strong example, **not the single mandatory length in the OIDC spec**.

### 13.3. Invariants when handling the callback

~~~text
on GET /signed-out?state=received:
    require received state is nonblank and within accepted length
    locate short-lived logout transaction by protected state lookup
    require transaction not expired and not previously consumed
    require expected issuer/client/redirect/browser binding if applicable
    atomically mark state consumed
    serve public signed-out page
    NEVER establish a new authenticated RP session
~~~

If the callback omits state even though the RP sent state, do not mark `OP_LOGOUT_CONFIRMED` for that transaction. If the product allows direct visits to public `/signed-out`, it can display a generic message like "You are not signed in to the application" without treating it as OP logout confirmation.

### 13.4. State matching does not prove token revocation

Even when a callback from a trusted OP carries the right state, the RP only knows **the browser returned along the flow**. Proving RT revocation requires revocation outcomes; proving AT inactivity requires checking token-status policies; proving all RP sessions closed requires notifications/acknowledgements or independent checks at those RPs.

### 13.5. Watch out for cross-site cookies

If the RP uses a cookie to bind the logout transaction:

- `Secure`, `HttpOnly` cookies where suitable, and `SameSite` must allow top-level redirects returning from the OP to the RP.
- `SameSite=Strict` can prevent the cookie from being sent on cross-site callbacks depending on browser behavior; `SameSite=Lax` generally fits top-level GET navigations, though threat models/CSRF must be evaluated separately.
- Keep cookie path/domain narrow; delete using matching attributes.
- Do not send logout state cookies to the OP unnecessarily; browsers only send them to the exact RP domain.

Browser privacy controls and cross-site handling vary by platform. Never rely on cross-site cookies as the notification transport to log out all RPs.

## 14. OP compatibility and cases without `id_token_hint`

### 14.1. `end_session_endpoint` is not published

Not every OAuth Authorization Server is an OP supporting RP-Initiated Logout. Even when an OP supports OIDC login, it may **omit/not implement the corresponding logout endpoint** in metadata.

The RP must:

1. Check **verified provider metadata** and client registration.
2. If no endpoint exists, execute **local logout**; if the product requires OP SSO logout, state the limitation clearly.
3. Only use a provider-specific logout URL if the URL and contract are **administratively approved**, never guessed.
4. Never send the ID token to `authorization_endpoint` or a login URL just to "force OP logout".

### 14.2. ID token hint is no longer available

Some RPs store only the session principal/claims without retaining the ID token after login. On logout, the handler may be unable to construct `id_token_hint` per framework behavior.

Options depending on the OP:

- Retain the **verified ID token** only as needed for RP logout in a server-side authenticated context, never in client-side logs.
- Supply `client_id` and/or `logout_hint` per OP contract.
- Accept that the OP may prompt for user confirmation without sufficient session context.
- Perform local logout only if OP logout cannot be safely performed.

**Never forge a JWT `id_token_hint`** with the RP's own key; the OP needs an ID token it issued per OIDC. A self-asserted email/`sub` likewise cannot replace an ID token hint.

### 14.3. Expired ID token

An expired ID token **cannot be used as fresh authentication proof** at the RP. However, the OP may still use it as a **logout hint** to identify a previously issued session per OP policy. Acceptance/rejection depends on the OP/contract; never weaken verifiers to accept expired ID tokens as login credentials.

In tests, cover both branches: OP accepts expired hints and OP rejects/requires confirmation; in both, the RP must keep **local logout enforced** and never restore the session.

### 14.4. Missing or wrong `post_logout_redirect_uri`

If the RP omits `post_logout_redirect_uri`, the OP may render its own signed-out page without redirecting back to the RP. If the URI is not registered, the OP must refuse to use that URI per spec/policy; error/confirmation behavior varies.

Never turn "OP did not redirect" into an excuse to enable wildcard/loose URI matching. Fix the client registration or configured URI accurately.

### 14.5. Multiple OP providers in one RP

With Spring multi-client:

~~~text
client registration company-op:
  issuer = https://auth.company.example.test
  end_session_endpoint = https://auth.company.example.test/logout

client registration partner-op:
  issuer = https://login.partner.example.test
  end_session_endpoint = https://login.partner.example.test/logout
~~~

The RP must use the registration bound to the authenticated user/session on logout. Never pick the first provider in the repository or guess a hostname from the user's email. Verify **ID token issuer and client audience** before routing hints.

### 14.6. OP does not actively revoke all ATs/RTs

Some providers couple OP session logout with refresh-token revocation or server-side token invalidation; others do not. This is **provider behavior** that must be verified with integration tests. Never assume a `/signed-out` callback implies the AS revoked RTs, nor that an OP logout failure disables API ATs.

## 15. Operations and safety guarantees during network errors

### 15.1. An auditable state model

Record separately:

~~~text
rp_session_status          = INVALIDATED
op_logout_request_status   = REDIRECT_SENT / CALLBACK_OBSERVED / UNKNOWN
refresh_revocation_status  = SUCCESS / FAILURE / UNKNOWN
active_token_status        = POLICY_DEPENDENT
other_rp_session_status    = NOT_VERIFIED / NOTIFIED / VERIFIED_CLOSED
~~~

These statuses are an **application audit model**, not a mandatory protocol. Never equate `CALLBACK_OBSERVED` with "all sessions/tokens revoked".

### 15.2. OP outage

If the OP returns 502 when the browser reaches `end_session_endpoint`:

- The RP local session must stay invalidated.
- Display a clear error page without printing `id_token_hint`.
- Guide the user to close the browser or retry OP logout via a safe flow.
- If the OP still holds an SSO cookie, the next login may auto-authenticate; communicate this honestly.
- If security requires remote disablement/logout, use back-channel/revocation/AS controls **independent** of the browser completing a redirect.

### 15.3. Race between logout and API requests

A `POST /orders` request might be processing when Alice clicks Logout. Destroying the RP session does not automatically abort requests previously authorized by the RS. If the business requires "no actions after logout timestamp", design:

- Transaction/authorization boundary at action commit time.
- User/session state checks per SLA and clear ordering.
- Idempotency/audit of actions committed before or concurrently with logout.
- Never claim logout rolls back in-flight business transactions.

### 15.4. RP cluster and distributed session store

If the RP runs multiple Pods, logging out on Pod-A must make Pod-B reject the same session identifier. Clearing the browser cookie alone is insufficient if Pod-B retains session state. Use a shared session store, distributed invalidation, token generation fencing, or session-version checks. Test this across **two real instances**.

### 15.5. Meaningful metrics

| Illustrative metric | Meaning |
| --- | --- |
| `rp_logout_started_total` | Count of valid POST /logout submissions by users |
| `rp_session_invalidated_total` | Rate at which local sessions were actually destroyed |
| `op_logout_redirect_sent_total` | RP generated redirects to OP logout |
| `op_logout_callback_observed_total` | Browser returned to RP callback |
| `op_logout_callback_state_invalid_total` | Wrong/expired/replayed state |
| `op_logout_endpoint_unavailable_total` | Missing metadata or OP logout errors |
| `refresh_token_revocation_total` by outcome | RT/grant revoke success/fail/unknown |
| `backchannel_logout_token_rejected_total` | Invalid notifications or replays |
| `session_reuse_after_logout_total` | Old session ID reuse attempts |
| `at_accepted_after_logout_seconds` | Measures window where AT continues to be accepted by RS |

Metric names are **examples**, not standard Spring/OIDC properties. Never put raw ID tokens, RTs, bearer ATs, client secrets, emails, or personal `sub` values into high-cardinality metric labels.

### 15.6. OP SSO logout failing without callback

Do not automatically retry hundreds of browser redirects or jump to a hardcoded site outside trust configuration. Retries, if any, must be user-initiated/safely coordinated; state/logout transactions must be fresh or still valid per policy. The backend must not try to "emulate OP browser cookies", because SSO cookies belong to the browser/OP boundary and cannot be legitimately removed by arbitrary server-to-server requests.

## 16. RP-initiated logout test matrix (60 cases)

Set up a **test OP supporting RP-Initiated Logout**, two separately registered RPs, an RS `orders-api`, and a test token/RT store. Create two independent browser sessions, simulating multiple tabs/Pods, network timeouts, redirect refusals, client registration mismatches, and a test OP supporting Back-Channel Logout when testing single logout. All ID tokens/ATs/RTs are **test credentials**; never use production tokens.

| ID | Case | Expected result |
| --- | --- | --- |
| L01 | Authenticated Alice sends POST `/logout` with valid CSRF | RP invalidates local session, initiates OP logout request to right provider |
| L02 | Browser visits `GET /logout` when RP configures POST+CSRF | Does not destroy session via unauthorized GET |
| L03 | Cross-site POST missing/wrong CSRF token | Request rejected, no unauthorized state change |
| L04 | Delete browser cookie then reuse old session ID from another client | Server-side session is invalid, rejected |
| L05 | Delete cookie with wrong path/domain, real cookie stays | Test detects cleanup bug, fixes cookie attributes |
| L06 | Logout handler has no OIDC authentication/ID token | Local logout remains safe; handles OP logout per contract without forging ID token |
| L07 | Valid issuer/discovery, metadata has `end_session_endpoint` | RP uses the exact trusted endpoint |
| L08 | Request carries `logoutEndpoint=https://attacker.example.test` | Does not override OP URL from untrusted input |
| L09 | Discovery metadata `issuer` differs from configured issuer | RP refuses metadata or endpoint of another issuer |
| L10 | OP does not advertise `end_session_endpoint` | RP performs local logout only or approved fallback; never guesses URL |
| L11 | `id_token_hint` is a verified ID token of exact RP/issuer | OP has context to apply logout policy |
| L12 | `id_token_hint` is an ID token of another RP/issuer | Does not log out/redirect based on mismatched hint |
| L13 | Expired `id_token_hint` | OP handles per policy, possibly confirmation; RP never treats as fresh login token |
| L14 | Client sends bearer AT/RT instead of `id_token_hint` | Rejected as ID token per OIDC contract |
| L15 | Missing hint but has registered `client_id` | OP processes only with sufficient trusted context/policy, may prompt confirmation |
| L16 | Public client_id only and attacker-controlled redirect | OP refuses to redirect to unregistered URI |
| L17 | `post_logout_redirect_uri` matches registration | OP may redirect to this URI per policy |
| L18 | `post_logout_redirect_uri` outside registration | OP does not send browser to that URI |
| L19 | Wildcard path/subdomain or open redirect URI | Rejected per strict policy |
| L20 | Double-encoded URI or `%2f%2f` attempting allowlist bypass | OP/RP matching not bypassed |
| L21 | RP receives attacker full URL in `returnTo` | Never passed verbatim into logout redirect |
| L22 | OP callback returns valid `state` of unexpired transaction | RP confirms correlation, consumes state once |
| L23 | OP callback returns mismatched `state` | Does not mark logout transaction valid |
| L24 | OP callback returns expired TTL state | Rejected as valid callback |
| L25 | Callback state used a second time | Replay prevented |
| L26 | RP deletes session holding state before OP redirect | State still verifiable via properly designed protected logout transaction store/cookie |
| L27 | Public `/signed-out` opened directly | Never creates a new authenticated RP session |
| L28 | OP logs out without callback redirect | RP local session stays invalid; OP completion status not guessed |
| L29 | OP requires user confirmation to log out | RP does not blindly assume silent logout always succeeds |
| L30 | OP returns 5xx/timeout | Local logout preserved, OP status treated as UNKNOWN |
| L31 | Browser closes tab before following 302 | RP session destroyed; OP session may persist |
| L32 | OP rejects logout request due to bad hint/URI | RP does not restore local session or RT |
| L33 | Two tabs share RP session, tab A logs out | Tab B cannot use old session to call backend APIs |
| L34 | Laptop logs out while phone has separate session | Does not automatically delete phone session without global-logout policy |
| L35 | RP-A logs out OP, RP-B local session persists | Test shows limitation without logout notification |
| L36 | OP sends Back-Channel Logout Token signed by right issuer/audience/event | RP-B verifies and invalidates mapped session |
| L37 | Attacker sends raw `sid`/`sub` without valid Logout Token | RP does not log out on forged request |
| L38 | Back-Channel Logout Token `jti` replayed | RP detects replay and avoids unsafe reprocessing |
| L39 | Back-Channel Logout Token wrong `iss`/`aud` | RP rejects |
| L40 | Logout Token `sid` does not match local session mapping | Never deletes another user's random session |
| L41 | Browser blocks third-party cookies in Front-Channel Logout | Test exposes delivery limit, never claims guaranteed single logout |
| L42 | OP logout succeeds while upstream federated IdP retains SSO | RP does not claim upstream logout; re-login may be silent |
| L43 | OP logout completes while RT at AS remains per provider contract | Do not infer OP logout = RT revoked |
| L44 | RP calls RFC 7009 to revoke RT with right client/grant | AS blocks future refreshes per policy |
| L45 | RFC 7009 request times out after AS commit | Outcome UNKNOWN; local logout still completes, bounded recovery |
| L46 | Background worker refreshes RT concurrently with logout | Must not save new RT into logged-out session/grant |
| L47 | Already-issued JWT AT within `exp`, RS validates offline | Test records AT may remain accepted until TTL |
| L48 | RS has denylist/session-state check and grant revoked | RS rejects within revocation SLA |
| L49 | Opaque AT introspection returns `active=false` after revoke | RS rejects once cache freshness observes it |
| L50 | `id_token_hint` appears in proxy/access logs | Redaction test detects and fixes |
| L51 | OP logout page loads third-party resource with sensitive Referer | Privacy/referrer test detects leakage and prevents it |
| L52 | Oversized logout URL due to ID token or query abuse | RP/OP handle safely within size limits; never log raw token |
| L53 | `client_id` mismatches `id_token_hint` audience | OP refuses to treat request as valid RP context |
| L54 | One RP supports OP-A and OP-B; Alice logs in via OP-B | Logout must target OP-B per verified registration |
| L55 | `SameSite=Strict` cookie prevents logout callback binding cookie from sending | Integration test catches it; pick proper cookie/transaction strategy |
| L56 | User submits logout twice concurrently | Local cleanup idempotent; no policy-violating OP redirect/token leak |
| L57 | API request started before logout commit | Transaction/domain policy defines ordering, never assumes logout auto-rollbacks |
| L58 | User withdraws consent without logging out of OP | Test distinguishes consent withdrawal from OP SSO session |
| L59 | RP logs out while OP cookie stays; user logs back in | Silent SSO may happen; app accurately communicates OP logout wasn't performed |
| L60 | Admin requests logging out all sessions across RPs/devices | Only declare success when AS/RP notifications and revocation policy truly satisfy it |

### 16.1. Tests must prove the right cause

To test post-logout redirect validation:

~~~text
Positive test:
  Valid OP session, id_token_hint of exact RP.
  post_logout_redirect_uri belongs to registration.
  → OP allows logout redirect per policy.

Negative test:
  Same OP session, RP, hint, and state.
  Only swap redirect_uri with an attacker-owned URL.
  → OP does not redirect to attacker.
~~~

If both fail because the OP is unreachable or the ID token has the wrong issuer, the test **has not proved** the redirect allowlist protects properly.

### 16.2. Testing local session vs. OP SSO session

~~~text
Step A: Log in at OP and establish RP session.
Step B: POST /logout, assert old RP session ID cannot be reused.
Step C: Browser follows OP end_session_endpoint.
Step D: Inspect OP session independently from RP session.
Step E: Open a new RP sharing the same OP to observe SSO behavior.
~~~

Never use `GET /signed-out` returning HTTP 200 alone as proof that OP SSO logged out. A public callback can return 200 even if the browser never visited the OP.

### 16.3. Testing state with fake clock and replay

~~~text
T0:
    Random state-X, stored in short-lived transaction store.
    RP local session invalidated.
T0+10s:
    OP callback state-X accepted; marked consumed.
T0+11s:
    Replay state-X -> rejected as stale/consumed.
T0+6min:
    Another state-Y never used -> expired and rejected.
~~~

If the application binds state to a browser cookie, test in a real browser with cross-site OP redirects and `SameSite` attributes; pure unit tests comparing strings will not catch missing cookies after redirects.

### 16.4. Testing browser crash / network partition

~~~text
Case 1:
  RP commits local logout.
  Browser never reaches OP.
  → RP invalidated, OP status UNKNOWN, possible SSO reuse.

Case 2:
  OP ends SSO session.
  Browser never reaches RP callback.
  → RP invalidated; callback not observed, do not restore session.

Case 3:
  OP returns after delay/confirmation.
  Callback state still valid within TTL.
  → RP accepts once and shows signed-out page.
~~~

Designs must not assume a web browser will **always** finish the entire redirect chain. If compliance requires system-wide logout, independent state/notifications and checks are mandatory.

### 16.5. Testing refresh race with barriers

Coordinate two workers:

~~~text
Worker Refresh:
    read RT-1 + generation=5
    wait at barrier

Worker Logout:
    mark session generation=6 / LOGGED_OUT
    revoke grant/RT family as policy permits
    clear token store

Release Refresh:
    even if AS returns RT-2,
    CAS "session generation must still be 5" must fail
    RT-2 must not revive local session
~~~

This tests **token lifecycle** around logout, not OP `end_session_endpoint`. Run it against a shared token store/distributed sessions if production uses multiple Pods, not solely in a thread-local test.

## 17. Five real-world scenarios and how to handle them

### Scenario A: Alice logs out of portal, yet logs back in without a password

**Context:** Alice logs into `employee-portal` using OIDC. A developer builds a Logout button that only deletes `JSESSIONID` and redirects to the homepage. When Alice clicks Login again, the OP still has its SSO cookie and returns an authorization code without showing a password form.

**Cause:** Only **RP local logout** occurred; the OP was never asked to end the SSO session. The OP is not "bypassing security"; a valid SSO session is permitted to fulfill subsequent logins per policy.

**Solution:** If logging out of the OP is required, use **RP-Initiated Logout** to the trusted `end_session_endpoint`, sending `id_token_hint` when appropriate and a registered `post_logout_redirect_uri`. Verify OP logout with browser/integration tests while keeping local session invalidation immediate. If the product only needs app-level logout, state that clearly in UX.

### Scenario B: After logout, the browser redirects to a phishing page

**Context:** The app accepts `returnTo` and passes it straight into `post_logout_redirect_uri`. An attacker sends a link with `returnTo=https://attacker.example.test/login`. After logout, Alice sees a fake login screen.

**Cause:** **Open redirect/trust boundary error** at RP/OP. The continuation URL was not restricted to registered logout redirect URIs.

**Solution:** RP chooses the post-logout URI from configuration; OP registers and enforces exact URI matching, rejecting arbitrary URLs or wildcards. If internal post-logout routing is needed, allow only allowlisted relative paths. Add integration tests for URL encoding/double encoding and subdomain takeover.

### Scenario C: All apps "logged out", yet the employee still accesses APIs

**Context:** RP-A triggers RP-Initiated Logout, OP ends SSO, and Back-Channel Logout notifies RPs. Yet Alice's JWT AT stolen earlier by an attacker still has 12 minutes left. `orders-api` only verifies signature/JWKS.

**Cause:** OP/RP session logout **does not automatically revoke** an already-issued JWT AT. Logout Tokens sent to other RPs are likewise not an RS's JWT AT denylist.

**Solution:** Define SLAs: revoke RTs/grants and evaluate AT denylists/state checks/introspection or short TTLs. RS checks token purpose, issuer, audience, expiry, scope, and domain ACL. Never claim "safely logged out of all APIs" if an attacker can still replay ATs.

### Scenario D: Spring handler does not redirect to OP after logout

**Context:** Backend configures `OidcClientInitiatedLogoutSuccessHandler`, yet users logged in via an OAuth2 authorization flow **without `openid`**, or provider metadata lacks `end_session_endpoint`. The result is only local logout/fallback URL.

**Cause:** The handler requires **OIDC authentication** context and OP logout info; it cannot infer an OP session from an OAuth AT or `client_id` alone.

**Solution:** Verify client registration includes OIDC scope `openid`, the RP actually receives/verifies an ID token, issuer metadata matches, and the OP supports RP-Initiated Logout. Verify actual HTTP redirects via browser tests, not just bean existence. Never hardcode untrusted OP URLs.

### Scenario E: Logout succeeds, yet a new RT reappears

**Context:** User clicks Logout in the BFF. Simultaneously a scheduled task refreshes the RT for that session. Backend deletes the old RT, yet the task receives a new RT and writes it back into the token store after cleanup. Later the session can mint ATs even though the user logged out.

**Cause:** **Refresh/logout race condition**, not the OP failing to delete its SSO cookie.

**Solution:** Mark session/grant `LOGGING_OUT` before cleanup, lock/fence writers by generation, block new refreshes, revoke family/grant per AS policy, and use CAS when persisting tokens. Audit and reconcile on AS timeouts; protect across multi-instance stores too.

## 18. Production deployment checklist for RP-initiated logout

### 18.1. Prerequisites

1. **Right problem:** Does the product need **RP-only** logout, **OP SSO** logout, **all RP sessions** logout, or **all AT/RT** revocation? Have each been specified separately?
2. **OIDC registration:** Does the RP use OIDC `openid` with a verified ID token in the authenticated context when needed?
3. **Trusted issuer:** Do OP issuer, discovery, JWKS, and `end_session_endpoint` come from approved config/metadata?
4. **TLS:** Are certificates/hostnames validated properly; no trust-all or sending credentials to unknown hosts?
5. **Missing metadata:** If the OP lacks logout support, is there a proper local fallback/UX without guessing URLs?
6. **Multi-provider:** Does logout use the exact client registration/issuer that authenticated the user rather than a global `lastProvider`?

### 18.2. Browser requests and redirects

7. **RP local endpoint:** Does the browser send POST `/logout` with proper CSRF defense and session checks?
8. **OP request:** Does the RP build the request to the right `end_session_endpoint` per OIDC RP-Initiated Logout; GET supported by OP, POST only if provider supports?
9. **`id_token_hint`:** Only using a verified ID token of the right OP/RP, never AT/RT; minimizing URL/log leakage?
10. **`client_id`/`logout_hint`:** Used strictly as hints/registration context, never treated as authentication proof?
11. **Post-logout URI:** URI matches registration, no wildcards/open redirects, never accepting attacker-supplied absolute `returnTo`?
12. **State:** If used, random and one-time; does the RP preserve state after invalidating the session and exact-validate on callback?
13. **Callback:** Does `/signed-out` avoid creating authenticated sessions or faking token revocation success?
14. **Browser cancel:** If the user closes the tab, does the RP session stay invalid without claiming OP logout succeeded?
15. **Cookies:** Are session cookie name/domain/path, `Secure`/`HttpOnly`/`SameSite`, and any transaction cookies properly configured and cleared?

### 18.3. Local session, OP session, and other RPs

16. **Server session:** Can the old session identifier no longer be reused on another Pod/tab after logout?
17. **Frontend caches:** Are pages with sensitive data protected from unsafe Back-button/caching behavior?
18. **OP session:** Tested that the SSO cookie/session is genuinely invalidated by the OP when the browser follows the logout flow?
19. **OP confirmation:** Do UI and redirects handle cases where the OP requires user confirmation or lacks sufficient hints?
20. **Front-channel:** If used, are third-party cookies/iframe blockers and best-effort delivery accounted for?
21. **Back-channel:** If used, does the RP verify Logout Token signature/issuer/audience/event/`jti`/`sid` or `sub` per profile?
22. **Federation:** Are OP sessions distinguished from upstream IdP SSO sessions without promising uncontracted global logout?
23. **Logout scope:** Is this-device/this-app logout distinguished from all-devices logout per policy?

### 18.4. Token lifecycle and resource authorization

24. **RT:** When blocking refresh is required, are RTs/grants revoked at the AS via a separate mechanism?
25. **Refresh race:** Are background refreshes fenced/CAS-guarded so they never revive the token store after logout?
26. **AT:** Are offline JWT/opaque introspection behaviors and acceptance windows for old ATs defined per SLA?
27. **RS:** Still checking `iss`, `aud`, `exp`, scope, token purpose, and object/tenant ACLs?
28. **Consent:** Logout is not confused with consent withdrawal or account deletion?
29. **Revoke outcome:** Are revocation timeouts recorded as UNKNOWN/reconcile rather than blindly claiming success?

### 18.5. Observability and operational security

30. **Logs:** Are `id_token_hint`, AT/RT, authorization codes, `Authorization`/client secrets redacted in proxies/APM/browser logs?
31. **Referrer:** Do OP/RP logout pages avoid leaking ID token hints to third-party resources?
32. **Audit:** Do local sessions, OP redirects/callbacks, RT revocations, and RP notifications emit distinct events?
33. **Failures:** Are OP outages, missing endpoints, unregistered redirects, expired hints, multiple tabs, and stale sessions tested?
34. **Replay:** Are logout state and Back-Channel Logout Token `jti` single-use per contract?
35. **Change control:** Are OP/provider metadata, registered logout URIs, signing keys, and client registrations governed/reviewed?
36. **Claims:** Do UX and compliance avoid claiming "all tokens revoked" unless the system can prove it?

## 19. Self-test questions

**Question 1. What is RP-Initiated Logout?**

It is an OIDC mechanism for an RP to proactively send the browser to the OP's `end_session_endpoint`, asking the OP to end the SSO session. It differs from local RP logout, RFC 7009 revocation, and OIDC Back-Channel Logout.

**Question 2. If an RP deleted `JSESSIONID`, is the OP SSO session definitely logged out?**

No. RP and OP cookies/sessions belong to two separate domains/trust boundaries; OP sessions are managed solely by the OP. Re-login can succeed via silent SSO if the OP cookie remains.

**Question 3. Where does `end_session_endpoint` come from?**

From **trusted OP discovery metadata** or approved provider configuration, after verifying expected issuer/TLS. Never guess `/logout` or read it from browser query parameters.

**Question 4. Is `id_token_hint` mandatory?**

Per the spec it is **RECOMMENDED**, not mandatory in every request. The OP can use `client_id`/`logout_hint` and other context per policy, and may ask for user confirmation. Never forge an ID token if absent.

**Question 5. Can a refresh token be sent in `id_token_hint`?**

No. `id_token_hint` is for an ID token issued by the OP to the RP. RTs are credentials for token/revocation endpoints, not browser logout URLs.

**Question 6. Does `client_id` in a logout request authenticate the browser/user?**

No. Client ID is typically a public identifier. The OP must bind the request to trusted RP/session context and validate registered redirect URIs.

**Question 7. How do `post_logout_redirect_uri` and login `redirect_uri` differ?**

Login `redirect_uri` receives authorization codes; post-logout URI receives the browser after OP logout. The OP manages registrations/validations for each purpose separately, forbidding arbitrary attacker redirects.

**Question 8. What is `state` used for in logout?**

For the RP to correlate the callback after OP logout with the initiated **logout transaction**; it must be random, short-lived, one-time, and validated on callback. It does not replace CSRF defense on POST local logout.

**Question 9. Why should the RP use POST /logout even though the OP supports GET logout?**

Because local logout is a browser-cookie-based session-mutating action; POST + CSRF defense mitigates logout CSRF. GET at `end_session_endpoint` belongs to a different OP protocol.

**Question 10. Does the `/signed-out` callback prove refresh tokens were revoked?**

No. It is merely a browser redirect in the logout flow. RT revocation requires AS revocation/grant logic and separately verified outcomes.

**Question 11. Can an expired `id_token_hint` be used?**

The OP may handle an expired ID token as a **hint** per policy/spec, yet it must never be treated as a valid authentication credential. Depending on the provider, it may require confirmation or reject it.

**Question 12. Does logging out at RP-A automatically destroy RP-B's session?**

No. Front-/Back-Channel Logout or another SSO session coordination mechanism is required. RP-A has no authority to directly delete RP-B's server sessions.

**Question 13. Is a Back-Channel Logout Token an ID token or access token?**

No. It is a logout event JWT per OIDC Back-Channel Logout containing `events`/`jti` and `sid` or `sub` per profile, which the RP must verify for signature/issuer/audience and replay protection. It cannot call APIs.

**Question 14. Why does OP logout not guarantee logging out upstream federated IdPs?**

The OP issuing ID tokens to the RP may be a broker connected to an upstream identity provider. Logout propagation upstream depends on separate contracts/support; deleting the OP session does not automatically erase upstream SSO cookies.

**Question 15. Is a JWT AT with `exp` 10 minutes out immediately invalidated on OP logout?**

Not automatically. An RS verifying JWTs offline may accept it until expiration; AS/RS revocation state, introspection/denylist, or tight TTLs are needed to block earlier.

**Question 16. What should the app do when the browser closes the tab before reaching OP logout?**

Keep the local session invalidated without restoring tokens or sessions; treat OP logout status as unknown/best effort. If needed, provide a safe way for the user to retry OP logout.

**Question 17. What risk does a refresh request concurrent with logout pose?**

A worker may receive a new RT and save it after the session was deleted. Session/grant generation fencing, CAS, blocking new refreshes, family/grant revocation, and race testing are needed.

**Question 18. Should a user-supplied `returnTo` be trusted as `post_logout_redirect_uri`?**

No. Arbitrary full URLs create open redirects/phishing. Use registered URIs and strictly checked allowlists/relative paths.

## 20. Standards and references

- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): OP `end_session_endpoint`, `id_token_hint`, `logout_hint`, `client_id`, `post_logout_redirect_uri`, `state`, `ui_locales`, and browser logout request/redirect.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `iss`, `sub`, `aud`, `sid` as applicable, RP/OP authentication responsibilities, and OIDC session concepts.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer/OP configuration and trusted metadata source.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): OP notifying RPs of logout via browser; cookie/iframe limitations.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Token, `events`, `jti`, `sid`, `sub`, issuer/audience validation, and server-to-server notification.
- [OpenID Connect Session Management 1.0](https://openid.net/specs/openid-connect-session-1_0.html): session-state monitoring between OP and RP, browser-based limitations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization, access/refresh tokens, client/AS/RS roles, scopes, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and RT/AT status, distinct from OP browser logout.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` metadata of access tokens at the AS and revocation freshness.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token protection, refresh rotation/replay detection, and OAuth security practices.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE Authorization Code exchange; does not replace OP logout or token revocation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): HTTP Bearer tokens, `invalid_token`, and replay/leakage risks.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519), [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation, issuer/audience/time, and token-type confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): OAuth JWT AT for RS, distinct from OIDC ID token.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): metadata source for endpoints and issuers in OAuth deployments.
- [Spring Security — OIDC Logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html): `OidcClientInitiatedLogoutSuccessHandler`, post-logout redirect URI, and RP/OP logout.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): OIDC authentication, client registration, and verified user.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): protecting browser POST actions like logout.
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): server-side session invalidation, cookie cleanup, and logout handlers.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): token revocation and OAuth endpoints configured separately from RP-Initiated Logout.

**Key takeaway:** **RP-Initiated Logout** is how a **Relying Party** proactively asks an **OpenID Provider** to end an SSO session via **`end_session_endpoint`**. The RP should safely terminate its **local session**, get the OP endpoint from trusted metadata, send **`id_token_hint`** when a verified ID token is available, use only a **registered `post_logout_redirect_uri`**, and validate **`state`** if implementing callback correlation. **POST local logout with CSRF protection** differs from a **GET browser logout request to the OP**. The browser returning to `/signed-out` does not prove **all RPs, upstream IdP sessions, access tokens, or refresh tokens have been invalidated**. Achieving complete single logout and token invalidation requires coordinating OIDC Front-/Back-Channel Logout, RFC 7009/AS grant revocation, refresh-token race protection, and RS audience/scope/expiry/ACL/active-state checks within defined SLAs.
