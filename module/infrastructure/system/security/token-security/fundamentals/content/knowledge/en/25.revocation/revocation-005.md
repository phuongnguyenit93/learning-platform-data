# Logout and Revocation Are Different

User An signs into a web application using OpenID Connect (OIDC), then clicks **Log out**. The application clears the session cookie and redirects to the home page. However, a previously copied access token can still call the API until it expires; a refresh token on another device can keep requesting new access tokens; and the Single Sign-On (SSO) session at the Identity Provider may also remain active.

This scenario demonstrates that **logout** and **token revocation** are **two distinct mechanisms**. They can be coordinated to achieve "secure logout," yet must never be conflated:

- **Logout** primarily terminates a user's **login session** or authentication state at one or more parties such as the Relying Party (RP) and OpenID Provider (OP).
- **Revocation** is the action that causes a **token or grant** to no longer be accepted by the Authorization Server (AS) per policy, typically via **OAuth 2.0 Token Revocation (RFC 7009)**.
- A **Resource Server (RS)** only rejects a revoked access token when **the RS's verification mechanism knows about and enforces that state**. With offline JWTs, changes at the AS do not propagate to all RSs immediately on their own.

The lesson **"Logout and Revocation Are Different"** belongs to the **Revocation** chapter of module **Security Token Security Fundamentals**. Its goal is to precisely distinguish browser sessions, SSO sessions, access/refresh tokens, JWT/opaque tokens, OAuth 2.0/OIDC, revocation scopes, and preventing token reuse after a user has logged out.

## 1. Four Objects Often Lumped Together as a "Login Session"

| Object | Example | Where Is It Stored? | Action That Invalidates It |
|---|---|---|---|
| **Application session (RP session)** | Session ID in `app_session` cookie | Browser holds cookie; backend holds session | Invalidate session server-side, delete cookie with matching attributes |
| **SSO session at OP/IdP** | Login cookie on `login.example.test` | Browser and OP | OP logout per supported mechanism/capability |
| **OAuth access token** | JWT or opaque token to call Invoice API | Client, BFF, or runtime; received by RS | `exp` passes, AS/RS revoke/denylist/introspection or other policy |
| **OAuth refresh token** | Credential to request new access tokens | Client/BFF/device, stored securely | Expiration, revocation, rotation/reuse detection, or grant invalidation |

Additionally, there may be **remember-me cookies**, multi-device sessions, sessions across different RPs, and distinct authorization grants.

**A UI action labeled "Log out" does not automatically clear every object in this table.** The application must explicitly define its behavioral scope and execute each verifiable step.

### Terms to Distinguish

- **RP (Relying Party):** application using OIDC to authenticate users.
- **OP (OpenID Provider):** authentication/SSO system, often sharing the AS role that issues tokens.
- **AS (Authorization Server):** issues OAuth tokens and may support revocation/introspection.
- **RS (Resource Server):** API receiving access tokens; must validate tokens and permissions itself.
- **Grant:** delegated authorization managed by the AS, from which access/refresh tokens can be issued.
- **Local logout:** terminates the session at **one application only**.
- **Federated/single logout:** attempts to terminate related sessions across multiple RPs/OP.
- **Revocation:** changes token/grant state managed by the AS, requiring a mechanism for RSs to observe it.

## 2. Quick Comparison: Logout, Token Revocation, Grant Revocation

| Property | Local Logout | OIDC OP / Federated Logout | OAuth Token Revocation |
|---|---|---|---|
| **Direct target** | Terminates RP session | Ends/syncs session state at OP and/or RPs | Invalidates a token or related tokens/grant per AS policy |
| **Managed objects** | Session store, application cookies | OP session, RP sessions, logout notifications | AS token/grant store, revocation state |
| **Common standards** | Application session/framework mechanisms | OIDC RP-Initiated Logout, Front-Channel Logout, Back-Channel Logout | **RFC 7009** |
| **Browser required?** | Usually yes, though backend can invalidate | RP-initiated/front-channel require browser redirects; back-channel is server-to-server | Not necessarily; typically server-to-server POST |
| **Automatically kills issued access tokens?** | **No** | **Must not be assumed** | Only per token type/revocation scope, AS capability, and RS verification |
| **Automatically clears sessions on other devices?** | **No** | Depends on session/OP scope, participating RPs, and delivery | Depends on grant/token family and policy |
| **Immediately stops stolen bearer tokens?** | **No** | **Not guaranteed** | Only when RSs check revocation state promptly |

### Three Questions to Ask When Designing a "Log Out" Button

1. **Which sessions end?** Only this tab/device, all RP sessions, the OP SSO session, or every device?
2. **Which tokens are revoked?** Current refresh token, entire refresh-token family, issued access tokens, or the full grant?
3. **How soon do RSs stop accepting access tokens?** Immediately via introspection/denylist/events, after cache TTL, or waiting until JWT `exp`?

Without clear answers, promising "immediate logout from all devices" is very easy to get wrong.

## 3. Trust Model Before and After Logout

Suppose Finance Web uses a **Backend For Frontend (BFF)**:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as Finance Web / BFF
    participant OP as OpenID Provider / AS
    participant RS as Payment API
    U->>B: Open logged-in application
    B->>RP: RP session cookie
    RP->>RS: Bearer access token A1
    RS-->>RP: Permitted data
    U->>B: Click Log out
    B->>RP: POST /logout + CSRF protection
    RP->>RP: Invalidate session, purge tokens from storage
    opt AS supports it and policy requires
        RP->>OP: POST /revoke refresh token R1 (RP client auth)
        OP->>OP: Revoke R1/grant per policy
    end
    RP-->>B: Clear RP cookie, redirect/return response
    Note over B,OP: OP SSO session may still remain
    Note over RP,RS: A1 may still be accepted by RS until expiration or RS sees revocation
~~~

In the diagram, the BFF's `/revoke` request to the AS **is not a mandatory step of every local logout**. When an application commits to revoking refresh tokens, it must genuinely make that request and handle the outcome. Clients must never report **"revoked tokens across all APIs"** when they merely deleted a cookie.

### Distinguishing Sources of Truth

~~~text
RP session store:
  session S1 = invalidated

OP session store:
  SSO session O1 = active (if no OP logout occurred)

AS grant/token store:
  refresh token R1 = active/revoked per step

Payment API:
  access token A1 = accepted/rejected per JWT/introspection/cache check
~~~

These states **can diverge temporarily**. Designs must account for "eventual consistency" and the maximum acceptable revocation lag for each API.

## 4. Local Logout: Ending the Application Session

A proper local logout typically comprises:

1. Identify the **current user's session** via an authenticated session cookie/request.
2. **Invalidate the session server-side**; never merely delete the cookie in the browser.
3. Clear the session cookie using the exact **`Name`, `Path`, and `Domain`** originally set; combine `Secure`, `HttpOnly`, and `SameSite` per architecture.
4. Clear/halt sensitive client-side state (in-memory tokens, pending OAuth transactions, SDK login state) **within controllable boundaries**.
5. If tokens/grants must be revoked per policy, perform **revocation** independently of session invalidation.
6. Communicate what scope actually completed and any conditions still pending.

### Deleting the Cookie Alone Is Not Enough

~~~http
HTTP/1.1 200 OK
Set-Cookie: app_session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

That header only **instructs the browser to delete the cookie matching those attributes**; if the backend still accepts the old session ID from a stolen copy, logout did not truly end the session. The server session must be invalidated; if using stateless self-verified JWT session cookies, use short lifetimes or a denylist/session version to enforce logout before `exp`.

**Cookie deletion applies only within the relevant browser/domain.** Application A cannot arbitrarily delete an `HttpOnly` cookie belonging to the OP on domain B via JavaScript.

### CSRF Protection and the Logout Endpoint

Logout mutates session state. Use **POST with proper CSRF protection** when browsers use cookies/sessions, rather than a GET request where any image/link can force a logout. XSS can control the application within its origin, so script injection defenses, proper CSP, and session hygiene are also necessary.

If a session is already invalidated, logout can be UX-idempotent (calling again leaves the user logged out), yet **never treat any HTTP 200 as proof that tokens were revoked at the AS**.

### Re-Logging In After Local Logout

If the **OP SSO session** stays alive, starting a new OIDC authorization flow may bring the user back to the RP **without re-entering a password**, because the OP still honors its SSO cookie. This is not necessarily a bug: local logout and OP logout have different scopes. If "log out of IdP too" or "forced reauthentication" is required, use appropriate OIDC/OP mechanisms and policies rather than just clearing the RP cookie.

## 5. OAuth 2.0 Token Revocation Under RFC 7009

**RFC 7009** defines a **token revocation endpoint** that authorized clients can call to ask the AS to invalidate a token.

Example BFF/confidential client request:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<percent-encoded-refresh-token>&token_type_hint=refresh_token
~~~

| Parameter | Required | Meaning |
|---|---|---|
| **`token`** | **Required** | Token the client wants to revoke, URL-encoded in the form body |
| `token_type_hint` | Optional | Hint `access_token` or `refresh_token` for AS lookup; **not proof** |
| Client authentication | Per client registration/AS policy | Verifies client is authorized to revoke the token; never use public `client_id` in place of a secret |

An AS supporting confidential clients must enforce client authentication and verify the token belongs to the client/grant the caller is authorized to revoke. Never allow a **public client knowing another client's token string** to arbitrarily revoke a victim's grant against security policy.

### Success Response May Be HTTP 200 with an Empty Body

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Under RFC 7009, the server returns **HTTP 200** for accepted revocation requests even if the submitted token is **invalid/non-existent**, preventing a token-validity oracle. Consequently:

- **HTTP 200 does not prove the token previously existed**.
- **HTTP 200 does not prove every access token across Resource Servers immediately became unusable**.
- Repeated revocation of a token can typically be treated **idempotently** by the client toward its goal.
- Client authentication failures, unsupported token types, and operational errors must still be handled distinctly.

If the AS does not support revoking that token type, RFC 7009 specifies the `unsupported_token_type` error. Never treat 4xx/5xx errors as success.

### Revocation Differs from OAuth Introspection

~~~text
POST /revoke:
  "Please invalidate this token/grant per policy."

POST /introspect:
  "Is this token currently active, and what claims am I allowed to see?"

GET/POST protected API:
  "Here is an access token; am I authorized to perform this action?"
~~~

Revocation is a **write/mutation** at the AS; introspection is a **read/check** letting RSs ask the AS whether a token is still active. RSs still check audience, scope, issuer, and data permissions.

## 6. Revoking Refresh Tokens and Access Tokens Is Asymmetric

A single refresh token can typically mint **many access tokens** over time. When revoking one token, effects on other tokens must be explicitly designed.

~~~text
Authorization grant G1
    |
    +-- Refresh token R1
    |      |
    |      +-- Access token A1
    |      +-- Access token A2
    |
    +-- Refresh token R2 after rotation
           |
           +-- Access token A3
~~~

### If You Revoke a Refresh Token

Once `R1` is marked revoked by the AS, it **cannot be used again** to obtain new access tokens. **Whether access tokens issued under the same grant are also invalidated** depends on AS support for access-token revocation and configured policy. RFC 7009 states that when a **refresh token** is revoked and the AS supports access-token revocation, the AS **SHOULD** also invalidate access tokens issued under the same authorization grant.

Never deduce "all A1/A2/A3 are definitely rejected immediately by every RS" from a single HTTP 200 response. Know how **RSs check revocation**, introspection caches, denylists, and JWT expiries.

### If You Revoke an Access Token

When the AS invalidates `A1`, whether `R1`/`R2` are also revoked **is not uniform mandatory behavior across all ASs**. RFC 7009 allows the AS (**MAY**) to revoke the corresponding refresh token when an access token is revoked.

If the goal is to **lock the entire session or prevent new token issuance**, revoking only one access token **may fall short** while the refresh token/grant can still mint others.

### Refresh Token Rotation and Families

An AS implementing refresh token rotation can issue `R1 → R2 → R3` sequentially while detecting reuse of consumed tokens. Upon detecting reuse, the AS can **revoke the entire refresh-token family/authorization grant** per policy to contain parallel use by someone who stole a token.

**Do not assume** calling RFC 7009 with `R2` automatically revokes the whole family unless the AS documents that policy. Integration docs must clarify: specific token, descendants, which grant, whether issued access tokens are rejected, and maximum lag.

## 7. JWT and Opaque Access Tokens After Revocation

| Access Token Kind | How RS Verifies Token | Is "Immediate" Revocation Possible? |
|---|---|---|
| **Opaque/reference token** | RS calls AS introspection or state-check mechanism | Can be near real-time, **provided RS does not use overly long stale caches** and AS state updated |
| **Self-contained JWT, offline validation** | RS checks signature/JWKS, issuer, audience, `exp`, scope | **Not built-in** real-time revocation; issued JWTs remain valid until `exp` |
| **JWT + introspection** | RS verifies token and queries AS state per contract | Can reject early, subject to introspection cache and availability |
| **JWT + denylist/session version** | RS compares `jti`/grant/session version against trusted state/events | Can revoke before expiry if all RSs receive updates and use proper fail policies |

### Illustrative Timeline

~~~text
10:00:00  AS issues JWT access token A1, exp=10:15:00.
10:01:00  Attacker copies A1.
10:02:00  User logs out at Finance Web.
10:02:01  BFF clears RP session, revokes refresh token R1.
10:02:02  AS commits revocation successfully.
10:03:00  Attacker sends A1 to Payment API.

If Payment API only verifies JWT offline:
  A1 may still be accepted until 10:15 per policy.

If Payment API checks revocation promptly:
  A1 can be rejected soon after RS receives revocation state.
~~~

**Revocation propagation lag** is a measurable architectural requirement, not a guarantee delivered automatically by RFC 7009. Systems combine **short access-token TTLs**, appropriate introspection TTLs, denylists, and revocation events to meet SLOs.

### Deleting the Access Token on the Client Does Not Delete the Attacker's Copy

~~~text
Browser/BFF deletes A1 -> A1 gone from benign client.
Attacker copied A1      -> attacker still holds A1.
AS revokes A1           -> effective only when RS knows and enforces it.
~~~

With **bearer access tokens**, anyone holding the token string can call APIs while it remains accepted. To prevent copied-token use, consider **DPoP (RFC 9449)** or **mTLS certificate-bound tokens (RFC 8705)**; logout and revocation still serve distinct roles.

## 8. What Order Should Token Revocation Follow After Logout?

In a BFF app with session cookies and server-side refresh tokens, a sound workflow is:

1. **Receive the logout request** from the valid session over a CSRF-protected endpoint.
2. **Stop allowing new requests** using that session/token: invalidate the session or mark logout-in-progress immediately server-side.
3. **Snapshot permitted revocation metadata** (token handle/credential/issuer) in a secure server-side area before wiping the session completely.
4. Send **RFC 7009 revocation** to the AS if policy requires; ensure the request is authenticated and targets the right client/token.
5. **Clear tokens from client/BFF storage**, cookies, and pending transactions; never leave raw tokens in logs/job queues.
6. If **OP logout** is required, proceed with the appropriate OIDC logout step and handle browser redirects.
7. Record step-by-step outcomes and uncertain states (if revocation is unconfirmed), never claiming broader scope than actually achieved.

### No Automatic Distributed Transaction Across RP, AS, and RS

~~~text
RP session invalidated?     YES
Refresh token revoked?      TIMEOUT / UNKNOWN
OP SSO logout?              NOT REQUESTED
Access token denied by RS?  MAY STILL BE ACCEPTED
~~~

If the AS errors during revocation, **do not restore the logged-out RP session** just to wait for a retry. Instead, keep the safe invalidated state and use a credential-protected, bounded, audited remediation/retry mechanism with explicit outcomes. When using a task queue for retries, never put **raw refresh tokens into shared queues or unprotected logs**.

### What Should "Logout Successful" Mean?

Define this clearly in UX and APIs:

- **"Logged out of this application"**: RP session invalidated.
- **"Token revocation requested"**: revocation request sent; not synonymous with RSs updated.
- **"Access revoked across all devices"**: promised only when the system enforces full grant/session scope, has sufficient confirmation, and meets a measured SLO.

**Never turn user-experience wishes into technical claims you cannot guarantee.**

## 9. OIDC RP-Initiated Logout: Asking the OP to End SSO

**OpenID Connect RP-Initiated Logout 1.0** describes how a **Relying Party (RP)** asks an **OpenID Provider (OP)** to log the user out at the OP, typically by redirecting the browser to the OP's published `end_session_endpoint`.

Example RP browser redirect:

~~~http
GET /connect/endsession?id_token_hint=<redacted-id-token>&post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Flogged-out&state=<random-logout-state> HTTP/1.1
Host: login.example.test
~~~

This is an **illustrative example**; actual endpoints and supported parameters follow OP metadata/profiles. In production, `id_token_hint` is sensitive data that may contain user details; minimize URL logging, browser history, and referrer leaks, evaluating OP-supported mechanisms and risks of passing ID tokens in query parameters.

| Parameter | Role | Controls |
|---|---|---|
| `id_token_hint` | Hints to the OP which session/client/end-user to log out | RP uses only an ID token from a trusted session; OP verifies contract and never treats hints as unconditional commands |
| `post_logout_redirect_uri` | Where OP may send the browser post-logout | Must match a registered URI/policy at the OP, preventing open redirects |
| `state` | Lets RP correlate the post-logout response with the initiated request | Use an unpredictable transaction-bound value; verify and consume once |
| `client_id` | Helps OP identify the RP when needed per profile | Public identifier, not proof of client authentication |
| `logout_hint` / `ui_locales` | Session/UX hints if supported by OP | Never grants authority to delete arbitrary users' sessions |

**RP-Initiated Logout is a protocol for ending SSO/browser sessions, not an RFC 7009 token revocation request.** An OP may log out cleanly while access tokens remain accepted by offline RSs; applications must separately handle revoking refresh/access tokens.

### Does Logging Out at the OP Automatically Log Out Other RPs?

**Not by default.** For other RPs to learn about and end their sessions, the OP and RPs must support corresponding **front-channel/back-channel logout** mechanisms or centralized session policies. An unintegrated RP will not automatically know the OP logged out.

### Post-Logout Redirects Must Be Allowlisted

~~~text
Registered post_logout_redirect_uri:
  https://app.example.test/logged-out

Unsafe:
  https://attacker.invalid/capture
  https://app.example.test.evil.invalid/logged-out
  https://app.example.test/redirect?next=https://attacker.invalid
~~~

Never use host wildcards or open `next` parameters pointing to arbitrary domains. Prevent attackers from abusing logout flows for open redirects or phishing redirects.

## 10. OIDC Front-Channel Logout: Browser-Mediated Notifications

**OpenID Connect Front-Channel Logout 1.0** lets the OP use the browser user agent to notify registered RPs of logout, typically by loading **front-channel logout URIs** inside iframes or profile-specified navigation mechanisms.

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant OP as OpenID Provider
    participant A as RP A
    participant C as RP C
    B->>OP: User performs OP logout
    OP->>OP: End OP SSO session
    OP-->>B: Logout page rendering front-channel notifications
    B->>A: GET frontchannel_logout_uri (if browser permits)
    B->>C: GET frontchannel_logout_uri (if browser permits)
    A->>A: Identify matching RP session and invalidate
    C->>C: Identify matching RP session and invalidate
~~~

### Important Limitations

- Browsers may **block third-party cookies/iframes**, tracking prevention may interfere, or networks may drop; front-channel delivery **is not guaranteed to reach every RP**.
- RP cookies may not be sent inside iframes, leaving the RP unable to tell which session to end.
- Using `iss`/`sid` in notifications, if supported by profile, must be validated against **trusted OP and session bindings**; browser-carried URL queries are not standalone cryptographic proof.
- Each RP must handle logout idempotently, never accepting blind GET requests that wipe arbitrary sessions solely from self-declared query strings.
- **Never rely on front-channel logout as the sole revocation mechanism** when fast, reliable access-token revocation is required.

Front-channel fits many federated logout UX cases, yet **its delivery guarantees and integrity differ from back-channel logout**.

## 11. OIDC Back-Channel Logout: Server-to-Server and Logout Tokens

**OpenID Connect Back-Channel Logout 1.0** allows the OP to send a **logout token** directly to a registered RP backend endpoint **without relying on browser iframes**. A logout token is a **security-event JWT**, **not an access token for calling APIs** and not a refresh token.

### Illustrative Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant OP as OpenID Provider
    participant RP as Finance RP
    U->>OP: SSO logout
    OP->>OP: Identify affected RP sessions
    OP->>RP: POST backchannel_logout_uri with logout_token JWT
    RP->>RP: Verify signature, iss, aud, iat, jti, events, and sub/sid
    RP->>RP: Locate matching session(s), invalidate idempotently
    RP-->>OP: HTTP acknowledgement per profile
~~~

### Illustrative Logout Token Payload

~~~json
{
  "iss": "https://login.example.test",
  "aud": "finance-web",
  "iat": 1800000000,
  "jti": "logout-event-unique-id-01",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user:an",
  "sid": "op-session-789"
}
~~~

This is an **illustrative, unsigned JWT payload**. Under OIDC Back-Channel Logout, a logout token must contain required claims such as `iss`, `aud`, `iat`, `jti`, and `events` with the exact event identifier; **at least one of `sub` or `sid` must be present** for the RP to identify the appropriate session(s). Logout tokens **must not contain `nonce`**; they differ from ID tokens and cannot substitute for access tokens.

**Do not assume `sid` is the RP's session cookie ID**: `sid` is issued by the OP representing the session per profile; the RP must persist a mapping among `iss`, `sub`/`sid`, and its **internal session** at login time.

### Validating a Logout Token Before Acting

1. **Verify signature/`alg`/JWKS** from the registered OP; reject unsigned JWTs or self-declared keys inside tokens.
2. Check **`iss` matches** the trusted OP and `aud` contains the **RP's client ID**; verify `iat` within an allowed window.
3. Verify `jti` has not already been processed; **prevent replay** by storing event identifiers for a suitable TTL without widening invalidation scope on duplicates.
4. Check `events` contains **`http://schemas.openid.net/event/backchannel-logout`** with profile-valid structure, and confirm **no `nonce` is present**.
5. Validate **`sub` and/or `sid`**, mapping to matching sessions; never wipe all users' sessions on a missing mapping.
6. Invalidate the targeted RP session(s) and purge RP-side tokens per policy; return an acknowledgement **containing no tokens/PII**.
7. If refresh tokens must be revoked, also invoke RFC 7009 or AS token/grant controls per contract; **a back-channel logout token does not itself revoke access tokens at all RSs**.

### Back-Channel Is Not Guaranteed Delivery

The OP may retry, the RP may experience downtime, or server-to-server connections may fail. Thus the RP endpoint must be **idempotent, retry-safe, logged/audited, and resilient**. Missing a back-channel notice must not leave the RP assuming the user is safely logged in forever if session policy demands freshness; use session TTLs, heartbeats, or state checks.

## 12. Logging Out One Device, All Devices, and All Apps

A user may simultaneously hold:

~~~text
User An:
  Phone -> App A, session SA, refresh token RA
  Laptop -> App A, session SB, refresh token RB
  Tablet -> App B, session SC, refresh token RC
  Browser at OP -> OP SSO session O1
~~~

### Three Common Scope Levels

| UX Action | Desired Scope | Must Be Clarified |
|---|---|---|
| **Log out of this device** | Session/tokens of one device or client instance | Do not delete other grants/sessions unless policy requires |
| **Log out of all App A sessions** | All user sessions at RP A; related refresh tokens | Requires a session index/identity binding and grant mapping |
| **Log out of all apps and devices** | OP SSO + participating RPs + grants/tokens per global policy | Needs OIDC logout signals, revocation/session management, coverage, and clear SLO |

A **refresh token** can represent one device/session/grant, yet the mapping is **not guaranteed 1:1** on every AS. Verify token issuance policies and granularity before designing "revoke all sessions."

### Over-Broad Scope Also Carries Risk

If a user clicks "Log out on laptop" and the app revokes **all grants on the account**, other devices suffer unexpected disruption. Conversely, if a user reports account takeover and clicks **"Log out everywhere,"** deleting only the current cookie is dangerously insufficient.

**Product messaging must match technical enforcement**, avoiding a single vague button.

## 13. Session Logout, Consent Revocation, and Account Disablement

Beyond logout and token revocation sit related actions:

| Action | Purpose | Must Not Be Equated With |
|---|---|---|
| **Logout** | Ends one or more login sessions | Revoking every issued token |
| **Revoke refresh token** | Blocks using that credential to mint new access tokens | Existing access tokens immediately dying |
| **Revoke access token** | Causes AS/RS to reject a specific access token per policy | Ending the entire OP SSO session |
| **Withdraw consent / revoke grant** | User/AS removes authorization for a client | Simply deleting local cookies |
| **Disable account** | Locks identity/account per security/admin policy | Automatically reaching offline JWT RSs without a mechanism |
| **Delete app / remove device** | Removes local client or device from inventory | Copies already exfiltrated off the device |

For sensitive systems, **disabling an account** may require **killing active sessions + revoking grants/refresh tokens + updating RS denylists or introspection**. That is security orchestration larger than a `/logout` endpoint.

### Logout Does Not Erase the Audit Trail

When purging sessions and tokens from clients, **retain valid audit metadata** for logins, logouts, revocation requests, outcomes, and timestamps per compliance/retention policy. Never store raw access/refresh tokens in audits; use opaque event IDs, sanitized session IDs, or protected token fingerprints when needed.

## 14. Revocation Latency and Caching: Calculate with Evidence

Suppose Payment API caches introspection results for **30 seconds**. An access token just revoked at the AS may still be accepted by the RS inside the cache window without invalidation.

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant RS as Payment API
    participant X as Holder of token A1
    RS->>AS: Introspect A1
    AS-->>RS: active=true, exp=10:15
    RS->>RS: Cache active for 30 seconds
    Note over AS: 10:02: AS revokes A1
    X->>RS: Call API with A1 before cache expiry
    RS-->>X: May still accept if cached active remains valid
    Note over RS: Cache expires or receives invalidation
    RS->>AS: Introspect A1 again
    AS-->>RS: active=false
    RS-->>X: Reject token
~~~

### Illustrative SLO

~~~text
Requirement:
  After emergency account lock, all sensitive APIs reject
  affected access tokens within <= 10 seconds.

Current architecture:
  RS introspection cache TTL = 60 seconds.
  No revoke event/denylist.

Conclusion:
  Architecture cannot claim to satisfy <= 10-second revoke SLO.
~~~

To meet the SLO, shorten the TTL, add revocation events/denylists, or revalidate per request, and test latency/multi-node distribution. **Cache TTL must be chosen for revocation requirements, not performance alone.**

### JWT `exp` and Clock Skew

A JWT access token with `exp` 15 minutes from issuance is checked for expiry by the RS (with bounded skew). Without **an early revocation mechanism**, the effective revocation SLO can stretch up to the remaining lifetime. Excessively large clock skew widens the acceptance window. RSs must align on trusted issuers, audiences, token profiles, signing keys, and revocation policies.

### How Should the RS Behave During an Introspection Outage?

When the AS is unreachable:

- The RS **must not fail open** and accept arbitrary tokens merely because status cannot be checked.
- It may use **still-valid cached introspection within TTL/policy** if the revoke-lag SLO allows.
- If no valid data exists, reject requests or return `503` per error taxonomy, **without claiming the user was revoked** when the AS is actually down.
- For more sensitive APIs, use shorter TTLs or require direct live status checks.

**Never extend an `active=true` cache TTL during an AS outage** if doing so violates security policy or the token's `exp`.

## 15. Java / Spring Security: Local Logout and OIDC Logout

Spring Security supports **session logout** and provides components for **OIDC RP-Initiated Logout**. Having a framework handler redirect to the OP **does not automatically revoke refresh/access tokens**.

### 15.1. Example Spring Security 6.x Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
class OidcLogoutConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            ClientRegistrationRepository registrations) throws Exception {

        var successHandler =
            new OidcClientInitiatedLogoutSuccessHandler(registrations);
        successHandler.setPostLogoutRedirectUri(
            "{baseUrl}/logged-out");

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/logged-out").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .logoutSuccessHandler(successHandler));

        // Do not disable CSRF for browser logout using session cookies.
        return http.build();
    }
}
~~~

This example illustrates only the boundary of **RP session invalidation + OIDC logout redirect**:

- Keep Spring Security's CSRF protection and integrate it into the logout form/POST. With CSRF enabled, the logout URL typically requires **POST** per configuration/framework; do not weaken it to an unprotected GET just for clickable links.
- `OidcClientInitiatedLogoutSuccessHandler` requires an OIDC client registration and an OP metadata logout endpoint. Not every OP supports it fully.
- Expanded `{baseUrl}/logged-out` must be a **post-logout redirect URI permitted by the OP**; never construct it from untrusted `Host`/`X-Forwarded-Host` headers.
- `deleteCookies("JSESSIONID")` illustrates only a default cookie name in some session stores. With Spring Session, proxy paths/domains, or custom cookies, configure deletion with matching **name/path/domain**.
- **The code above does not perform RFC 7009 revocation.** If policy requires revoking refresh tokens, integrate secure token storage/revocation services before purging tokens.
- A framework filter chain does not prove Payment API stopped accepting JWT A1. RSs need their own revocation strategy.

### 15.2. Separating Logout and Revocation Logic via Interfaces

The Java 17 code below is an **illustrative application model**, not a complete OAuth SDK. It intentionally separates three decisions: **invalidate RP session**, **send revocation request**, and **report technical outcome**.

~~~java
record LogoutSnapshot(
    String rpSessionId,
    String refreshTokenHandle,
    String trustedIssuer,
    String oauthClientRegistration
) {}

interface RpSessionStore {
    // Authenticate caller session and atomically prevent further use.
    LogoutSnapshot snapshotAndInvalidate(String rpSessionId);
}

interface RefreshTokenRevocationService {
    // Accepts a handle referencing the token in a secure token store.
    // Only the internal adapter reads the real token to POST /revoke over HTTPS.
    void revoke(
        String trustedIssuer,
        String oauthClientRegistration,
        String refreshTokenHandle
    ) throws Exception;
}

enum RevocationOutcome {
    NOT_APPLICABLE,
    CONFIRMED_REQUEST,
    FAILED_OR_UNCERTAIN
}

record LogoutOutcome(
    boolean rpSessionInvalidated,
    RevocationOutcome revocation
) {}

final class LogoutCoordinator {
    private final RpSessionStore sessions;
    private final RefreshTokenRevocationService revoker;

    LogoutCoordinator(
            RpSessionStore sessions,
            RefreshTokenRevocationService revoker) {
        this.sessions = sessions;
        this.revoker = revoker;
    }

    LogoutOutcome logout(String rpSessionId) {
        LogoutSnapshot snapshot =
            sessions.snapshotAndInvalidate(rpSessionId);

        // Never use raw refresh token as request ID or log field.
        if (snapshot.refreshTokenHandle() == null) {
            return new LogoutOutcome(
                true, RevocationOutcome.NOT_APPLICABLE);
        }

        try {
            revoker.revoke(
                snapshot.trustedIssuer(),
                snapshot.oauthClientRegistration(),
                snapshot.refreshTokenHandle());

            return new LogoutOutcome(
                true, RevocationOutcome.CONFIRMED_REQUEST);
        } catch (Exception ex) {
            // RP session stays invalidated; never restore user session.
            // Report uncertain state to secure operations workflow.
            return new LogoutOutcome(
                true, RevocationOutcome.FAILED_OR_UNCERTAIN);
        }
    }
}
~~~

**Invariant:** Once `snapshotAndInvalidate` completes, the caller must not keep using the RP session even if the token endpoint fails. If revocation fails, the system needs a **reliable remediation mechanism** (e.g., a tightly scoped secure operations queue referencing a token handle or operational alert), rather than silently dropping the token after returning `FAILED_OR_UNCERTAIN`.

**Example limitations:**

- `RpSessionStore.snapshotAndInvalidate` must verify the session belongs to the caller, invalidate atomically, and snapshot revocation info per policy. The snippet shows the interface only, **not** a session store implementation.
- `RefreshTokenRevocationService` must use HTTP form encoding, HTTPS, client authentication, and token ownership per RFC 7009; the snippet omits HTTP/OAuth error details.
- `CONFIRMED_REQUEST` means the **AS accepted the revocation request per contract**, not proof the token existed or every RS received revocation state.
- Never log raw refresh/access tokens, `id_token_hint`, or client secrets.
- For safe retry after timeout, the secure token store must retain a **protected token/handle** sufficient for retry without letting the logged-out session access the credential again during remediation.
- OP logout must still be orchestrated through an OIDC logout flow outside this interface.

### 15.3. Revoking a Token via HTTP (Illustrative Format)

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-authorized-client-credential-redacted>
Content-Type: application/x-www-form-urlencoded

token=<form-encoded-refresh-token>&token_type_hint=refresh_token
~~~

Never implement revocation via `GET /revoke?token=...`. Query URLs leak into browser history, proxy logs, referrers, and APM. An AS may also use `private_key_jwt` or mTLS instead of Basic authentication; follow your system's client registration.

## 16. Implementation Mistakes That Make "Logout" Insecure

| Mistake | Risk | Remedy |
|---|---|---|
| Only clearing local cookie | Server-side session or copied token remains usable | Invalidate RP session and handle tokens per policy |
| Only clearing SPA `localStorage` | Tokens in other tabs or attacker copies stay alive | Storage policy, revoke if needed, check RSs |
| Only revoking access token A1 | Active refresh token can obtain A2 | Revoke refresh/grant per objective |
| Only revoking refresh token R1 | Issued access tokens may stay valid | Revoke access tokens/denylist/introspection or short TTL |
| Treating RFC 7009 HTTP 200 as "logged out everywhere" | Overstates scope/propagation guarantees | Separate request accepted from RS enforcement |
| Leaving RP session active on revocation timeout | User keeps using session after clicking logout | Fail-safe local invalidation prior/independent of revoke |
| Restoring session after revocation failure | AS outage reverses logout | Keep session invalidated; handle remediation separately |
| Treating OP logout as revoking all tokens | RSs still accept bearer/JWTs | Separate token lifecycle and RS revocation policies |
| Relying solely on Front-Channel Logout | Browser blocks iframes/cookies | Back-channel/session TTLs, fallback plans |
| Skipping validation of back-channel logout JWT | Attacker sends fake events to kill sessions | Verify signature/`iss`/`aud`/`events`/`sub`/`sid`/`jti`/`iat` |
| Unchecked `jti` reuse | Replay of logout events, unreliable audit | Idempotency and replay protection |
| Open `post_logout_redirect_uri` | Open redirect, post-logout phishing | Exact URI allowlist per OP registration |
| GET logout without CSRF protection | External site forces unwanted logout | POST + proper CSRF defense |
| Logging out 1 device revokes all grants | Unexpected loss of other sessions | Session/grant binding and clear UI scope |
| "Log out all devices" invalidates 1 cookie only | Other devices stay active | Central session index, grant revocation, multi-RP signals |
| Long JWT `exp`, RS verifies strictly offline | Stolen token works until expiry | Short TTL, denylist/introspection, or sender-constraining |
| Introspection cache TTL too long | Revoked tokens keep being accepted | TTL/invalidation matching revoke SLA |
| Scrubbing tokens from logs post-incident and stopping | Attacker still holds a copy | AS/RS revocation + audit + containment |
| Conflating ID tokens and access tokens | Wrong audience and token purpose | RP checks ID tokens, RS checks access tokens |
| Sharing one logout handler across issuers without mapping | Affects sessions/tokens of other issuers | Bind issuer, client, `sub`/`sid`, and session policy |

## 17. Incident Scenario: Token Stolen Before Logout

Suppose:

~~~text
10:00  An's browser signs into Finance Web.
10:01  BFF holds access token A1 (Bearer, exp=10:16) and refresh R1.
10:02  Attacker obtains A1 via unredacted logs.
10:03  An clicks logout on Finance Web.
10:03  RP session invalidated; refresh token R1 revoked.
10:04  Attacker calls Payment API using A1.
~~~

### Three RS Enforcement Models

| Payment API Design | Outcome for A1 at 10:04 |
|---|---|
| Offline JWT checking signature/`exp` only, no revocation state | **May still be accepted** if other authorization checks pass |
| Opaque/introspection where AS revoked A1 and RS has no stale cache | **Rejected** when `active=false` |
| JWT + denylist/event revocation, RS received event promptly | **Rejected** if `jti`/grant is in denylist per policy |

**Conclusion:** Local logout + refresh token revocation blocks issuing new tokens, yet does not guarantee A1 is blocked at all RSs. Sensitive systems therefore need **revoke-lag SLOs and realistic tests**.

### What Should Incident Response Do?

1. Stop the leak source: redact access tokens/`Authorization` headers, restrict APM, secure logs.
2. Identify **issuer, token class, client, subject, audience, scope, `exp`** from trusted sources and determine blast radius.
3. Revoke tokens/grants/refresh families at the AS where supported; update RS revocation state/denylist if policy requires.
4. Invalidate related sessions, potentially OP/back-channel logout for account compromise.
5. Audit API usage and token issuance/reuse without exposing raw tokens in tickets.
6. Reduce TTLs and narrow scopes/audiences; consider DPoP/mTLS to curb bearer theft fallout.

**Never rely on `id_token_hint` or unverified JWT payloads to pinpoint exactly which token leaked**, and never run a broad "revoke all" outside policy merely because a username appeared in logs.

## 18. Logout and Token Revocation Test Matrix

Test fixture assumptions:

~~~text
OP/AS: https://login.example.test
RP A: Finance Web, client_id=finance-web
RP B: Report Portal, client_id=report-portal
Resource Server: Payment API, aud=payments-api

Browser A:
  RP session S1, OP SSO O1
  refresh token R1
  access token A1 (JWT, expires in 15 minutes)

Phone:
  RP/native app session S2, refresh token R2, access token A2

RS introspection cache TTL (if used): 30 seconds
~~~

| Test Case | Scenario | Expected Result |
|---|---|---|
| **Standard local logout** | Browser A sends valid POST logout | Server-side session S1 invalidated; cookie expired |
| **Cookie cleared only** | Server session S1 stays active | Test flags bug: old session ID must not be accepted |
| **Wrong cookie Path/Domain** | Cookie not deleted in right scope | Test fails; fix matching attributes |
| **Logout CSRF** | External site sends GET/POST without CSRF proof | Arbitrary logout blocked per browser policy |
| **Repeated logout** | Browser POSTs logout twice | Session not restored; idempotent, safe handling |
| **Session theft** | Attacker holds pre-logout session ID | Server rejects old session ID post-invalidation |
| **OP SSO still alive** | Local logout only, O1 untouched | Re-login may use OP SSO; UI never promises global logout |
| **RP-initiated logout** | RP calls OP logout per metadata | OP handles SSO per profile; do not assume ATs revoked |
| **Valid post-logout redirect** | Registered URI | OP redirects only to valid URI |
| **Unknown post-logout redirect** | `https://attacker.invalid` | OP rejects / refuses redirect to untrusted host |
| **Bad logout state** | Browser returns with `state` outside transaction | RP does not treat response as trusted completion |
| **Front-channel blocked** | Browser blocks iframes/cookies | Other RPs may remain logged in; session TTL/fallback per policy |
| **Spoofed front-channel URL** | Attacker calls logout endpoint with self-declared `sid` | No broad invalidation without valid session/OP binding |
| **Valid back-channel JWT** | OP sends signed logout token with right issuer/audience/events/sub/sid | RP invalidates designated sessions |
| **Back-channel bad signature** | Forged JWT | RP rejects, deletes no session |
| **Back-channel foreign issuer** | `iss` differs from trusted OP | RP rejects |
| **Back-channel wrong audience** | `aud` belongs to another RP | RP rejects |
| **Back-channel missing sub/sid** | Cannot identify session | RP rejects per profile |
| **Back-channel with nonce** | Logout token includes `nonce` | RP rejects per OIDC Back-Channel Logout |
| **Back-channel missing events** | Missing required event identifier | RP rejects |
| **Back-channel replay** | Same `jti` resent | Does not expand invalidation scope; handled idempotently |
| **Delayed back-channel delivery** | RP downtime then receives notice | Session state/retry policy handles safely, proper audit |
| **RFC 7009 revoke refresh** | Valid client sends R1 | AS accepts request; R1 cannot refresh further |
| **RFC 7009 revoke unknown token** | Token does not exist | HTTP 200 per RFC, existence not disclosed |
| **RFC 7009 bad credentials** | Client fails authentication | AS rejects client; do not treat as successful revoke |
| **Revoke another client's token** | Client A tries revoking Client B's grant | AS enforces permissions/ownership, prevents cross-client abuse |
| **Wrong `token_type_hint`** | Hint mismatches actual token | AS applies protocol/policy, never uses hint as proof |
| **Refresh token still alive** | Only A1 revoked, R1 unrevoked per AS policy | R1 may still get A2; exposes insufficient revocation scope |
| **Offline JWT post-revoke** | AS revokes A1, RS checks signature/exp only | A1 may still be accepted; evaluate revoke-lag SLO |
| **Opaque + introspection** | AS returns `active=false` | RS rejects token |
| **Stale introspection cache** | RS caches active for 30 s | Measure revoke lag; never promise instant revocation |
| **Introspection outage** | AS 503, no valid cache | RS fails closed, rejects |
| **Excessive clock skew** | RS allows JWT well past `exp` | Rejected; skew policy must be bounded |
| **Sender-constrained access token** | Attacker holds token string only, lacks DPoP key/mTLS cert | RS rejects for missing proof |
| **Single-device logout** | An logs out Laptop S1 | S2 affected only if policy explicitly specifies; no mistaken cross-revoke |
| **Log out all devices** | User triggers global feature | Sessions/grants of all in-scope devices handled; measure coverage |
| **Account locked** | Admin disables user | Sessions, grants, RS state coordinated per incident policy |
| **Revoke timeout** | RP invalidates session, AS times out | Session stays invalidated; revocation flagged uncertain and remediated |
| **Token leaked in logs** | Raw Bearer/refresh token appears in APM | Security test fails; enforce redaction and retention |
| **Wrong audience** | Token A1 intended for another API | RS rejects even while SSO stays active |
| **Missing scope** | A1 active yet lacks approval rights | `403`/insufficient_scope, unrelated to logout |
| **Cross-tenant access** | A1 valid yet object belongs to another tenant | RS rejects per object-level authorization |

### Special Concurrency Tests

~~~text
Test A — Logout vs. API request:
  T0: API request using session S1 begins.
  T1: Logout invalidates S1.
  T2: Older API request continues.
  Expected: policy explicitly defines in-flight handling;
            no NEW requests allowed with S1.

Test B — Revoke vs. refresh:
  T0: refresh R1 is executing.
  T1: revoke R1/grant runs on another AS node.
  Expected: AS keeps consistent state;
            no silent issuance of refresh descendants post-terminal revoke.

Test C — Revocation event vs. introspection cache:
  T0: RS has active=true cache entry A1.
  T1: A1 revoke event reaches RS, deletes/marks entry.
  T2: stale active=true introspection response arrives late.
  Expected: stale response never overwrites newer revoke state.

Test D — Back-channel logout duplicate:
  T0: OP POSTs logout JWT jti=J1, RP invalidates S1.
  T1: OP retries same J1 after lost acknowledgement.
  Expected: RP handles idempotently, never deletes another user's session.
~~~

## 19. Practical Scenario: Three Devices and One Copied Token

An is logged into Finance Web on a laptop via OIDC, and also has Finance Mobile on a phone and Report Portal on a tablet. Finance Web uses a BFF, while Payment API accepts JWT access tokens. An attacker copied A1 from logs before An clicked **"Log out."**

~~~text
Laptop:
  Finance Web RP session S1
  OP SSO browser session O1
  access token A1, exp=10:15
  refresh token R1

Phone:
  Finance Mobile session S2
  refresh token R2

Tablet:
  Report Portal session S3

Event at 10:03:
  An selects "Log out of Finance Web on laptop".
~~~

**Q1. After local logout, can S1 still be used?**

**No**, provided the RP properly invalidated the session server-side. Both clearing the cookie and destroying the session must happen; stolen copies of S1 must be rejected by the backend.

**Q2. Can the browser automatically log back in without a password?**

**Possibly**, if the OP SSO session O1 remains active and the OP permits SSO. Local logout does not automatically end O1.

**Q3. Does revoking R1 invalidate R2 on the phone?**

**Cannot be concluded without knowing grant/family policy.** If R1/R2 belong to separate grants/device sessions, the AS may revoke only R1. If security policy is a global account lock, revoking all grants may be needed. Never infer account-wide scope from a "log out this device" UI.

**Q4. The attacker holds unexpired A1—can they call Payment API?**

**Possibly**, if A1 is a Bearer token with valid audience/scope, the RS verifies JWTs offline, and it lacks revocation state. BFF logout and cookie deletion do not destroy the attacker's copy of A1.

**Q5. If the app calls RFC 7009 and gets HTTP 200, is the attacker definitely blocked?**

**No.** HTTP 200 indicates the revocation request was accepted by the AS per protocol (even for non-existent tokens), not that RSs have updated. Verify actual enforcement and lag.

**Q6. If An chooses "Log out of all apps and devices," what must happen differently?**

The design must coordinate **OP session logout, per-app RP sessions, refresh tokens/grants, and RS access-token revocation state**, backed by back-channel/notification mechanisms and measurable SLOs. In practice an RP may not participate or an endpoint may fail; report remaining gaps honestly.

**Q7. An RP receives a back-channel logout JWT without `sid`, carrying `sub=user:an`—is that usable?**

Depends on profile and mapping: Back-Channel Logout requires **`sub` or `sid`**; with `sub`, the RP can locate matching sessions for that subject/issuer per policy. Still verify JWT signature, `iss`, `aud`, `iat`, `jti`, `events`, and replay defenses before invalidating, without touching other users' or issuers' sessions.

**Q8. What if the OP includes `nonce` in a logout JWT to "boost security"?**

Non-compliant with the profile: **Logout Tokens must not contain `nonce`** under OIDC Back-Channel Logout. The RP should reject the malformed token instead of silently ignoring it.

**Q9. If Payment API returns `403 insufficient_scope` post-logout, does that mean the token was revoked?**

**No.** `403` from missing scope/permissions can happen even when a token is active. `401 invalid_token` typically signals an unacceptable token; distinguish authentication, authorization, and revocation state.

**Q10. Should a client secret or R1 be sent in an email/ticket to "verify revocation"?**

**No.** Use audit metadata/correlation IDs or secure token handles per policy. Investigations must access token stores and logs under strict control rather than broadcasting raw credentials.

## 20. Logout and Revocation Implementation Checklist

1. **Define logout scope:** local RP, OP SSO, single device, all client sessions, or full account?
2. **Server-side session invalidation:** old session IDs/cookies rejected, not just clearing browser storage?
3. **Correct cookie attributes:** `Name`/`Path`/`Domain` match, appropriate `Secure`/`HttpOnly`/`SameSite`?
4. **CSRF/XSS:** logout over protected POST endpoints, no uncontrolled GET logouts; script injection defenses?
5. **Distinguish OP and RP:** local logout never advertised as ending OP SSO if not executed?
6. **OIDC RP-Initiated Logout:** OP endpoints/metadata supported, `id_token_hint` and post-logout redirects handled safely?
7. **Front-channel limits:** browser cookie/iframe restrictions understood, never assuming all RPs receive notices?
8. **Back-channel JWT validation:** `iss`, `aud`, `iat`, `jti`, `events`, `sub`/`sid`, signature checked; no `nonce`?
9. **Back-channel replay/idempotency:** duplicate notifications neither delete wrong sessions nor replay arbitrarily?
10. **RFC 7009 contract:** form POST `token`, optional `token_type_hint`, client authentication, TLS; handle HTTP 200/`unsupported_token_type`/AS outage?
11. **Understand token scope:** impacts of revoking access token, refresh token, family, and grant clear per AS profile?
12. **Plan for issued access tokens:** offline JWT, opaque introspection, and RS denylist differences addressed?
13. **Revoke-lag SLO:** maximum duration RSs may still accept revoked tokens defined and measured via real tests?
14. **No fail-open caches:** introspection cache TTL/expiry/invalidation meets SLO; AS outages never extend tokens indefinitely?
15. **Prevent token theft:** short-lived access tokens, narrow scopes/audiences, sender-constrained when needed, no raw tokens logged?
16. **Multi-device/grant binding:** "log out one device" spares other devices; "log out all" has proper coverage?
17. **Revocation and session races:** no errant refresh descendants issued post-grant-revocation; in-flight request policy defined?
18. **Never confuse authn and authz:** RS still enforces issuer, audience, expiry, scope, and tenant/owner/object checks regardless of logout?
19. **Transparent partial failures:** invalidated RP session during AS revoke timeout logged as uncertain and remediated?
20. **Audit and privacy:** no raw tokens, client secrets, or `id_token_hint` in logs/tickets; retain event IDs/metadata per policy?
21. **Negative tests:** cross-client revocation, invalid token 200, POST logout CSRF, forged OIDC logout tokens, stale JWTs, RS caches, and multi-issuer?

**Key Takeaway:** **Logout ends a session; revocation alters token/grant validity; Resource Servers must actually observe that state to block access tokens.** Local RP logout does not automatically end OP SSO, and OIDC logout notifications do not automatically revoke all access/refresh tokens. With **offline-verified JWTs**, stolen tokens remain usable until `exp` without denylist/introspection/event policies; with **opaque tokens**, revocation speed still hinges on caching and availability. Any system claiming "log out everywhere" must **define scope, coordinate all parties, and measure revocation lag**.

### Standards and References

- **RFC 7009 — OAuth 2.0 Token Revocation:** `/revoke`, request/response, `token_type_hint`, client authentication, impact on same-grant tokens, and security considerations.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, protected introspection endpoints, caching, and metadata disclosure limits.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, client authentication, and authorization grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer tokens and `invalid_token`/`insufficient_scope`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, token theft, replay, and access token security.
- **OpenID Connect RP-Initiated Logout 1.0:** `end_session_endpoint`, `id_token_hint`, `post_logout_redirect_uri`, and `state`.
- **OpenID Connect Front-Channel Logout 1.0:** browser-based logout notifications, `iss`/`sid`, and browser constraints.
- **OpenID Connect Back-Channel Logout 1.0:** signed logout tokens, `events`, `sub`/`sid`, `jti`, and replay protection.
- **OpenID Connect Session Management 1.0:** OP/RP session state monitoring mechanisms where supported by profile.
- **RFC 7519 — JSON Web Token (JWT):** signature context and `iss`, `aud`, `exp`, `jti` claims.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token purpose, JWT claims, and RS validation.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens and per-request proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding tokens to client certificates.
- **Spring Security Reference — Logout and OAuth2 Login/OIDC Logout:** session invalidation, CSRF logout, and OIDC RP-Initiated Logout handlers.
- **OWASP Session Management Cheat Sheet, Authentication Cheat Sheet, and OAuth 2.0 Cheat Sheet:** cookie/session security, logout, token storage, and incident handling.
