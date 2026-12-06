# Session Creation, Expiration, Logout, and Invalidation

When a user logs into an application, the browser does not "carry the entire session" to the server. Under the **server-side session** model, the browser typically holds only an unpredictable **session identifier (SID)** in a cookie; the server holds authentication state and decides **when to create, extend, expire, or revoke** that session. This is a multi-state lifecycle, not merely adding or deleting a single `Set-Cookie` line.

Example of a successful login over HTTPS:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser can send it back on eligible requests:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-id

```

The backend **must never conclude a user is logged in solely from seeing a cookie**. It must look up the SID, verify the record still exists, is unexpired and unrevoked, map the right identity, and check permission to access `/account`. On logout, the server must **invalidate the credential**, then instruct the browser to delete the matching-scope cookie. Clearing a cookie in one browser alone does not invalidate a stolen SID on another device.

This lesson belongs to the **Cookies and State** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Within the module scope, we connect session lifecycles to the HTTP request–response journey: URLs, methods, status codes, headers, bodies, protocol versions, and connections; caching, redirects, content negotiation, and transport errors. Login and logout operations are treated as **HTTP operations with side effects** that must be distinguished from safe GETs.

After this lesson, you will be able to:

1. Model the state transitions **no session → anonymous session → authenticated → reauthentication required → expired/revoked**.
2. Explain when to create a session, why **SID regeneration/rotation is needed after login or privilege elevation**, and how to prevent session fixation.
3. Distinguish **idle timeout**, **absolute timeout**, **browser cookie expiry**, **token expiry**, and **backend revocation**.
4. Design single-session logout, log out all devices, password changes, and risk-triggered session invalidation.
5. Delete cookies with exact **name, Domain/host-only, Path, and partition context**, while revoking records on the server.
6. Handle concurrent requests, rotation races, refresh–logout races, and multiple application instances sharing a session store.
7. Read `401`/`403`, `303`, `204`, CORS errors, gateway timeouts, and transport failures without confusing them with session expiry.
8. Practice using DevTools, cURL, Java `HttpSession` and `HttpClient`, combined with lifecycle test matrices.

## 1. Distinguish session, SID, and cookie from the start

| Concept | Meaning | Decided Where |
|---|---|---|
| **Session record** | Server-side state: identity, timestamps, auth level, revoke flag… | Server/session store |
| **SID** | Unpredictable credential/handle referencing the session record | Issued by server, held and sent by client |
| **Session cookie** | Cookie without a valid persistent expiry, living per browsing-session policy | User agent/browser |
| **Persistent cookie** | Cookie with valid `Max-Age`/`Expires` | Browser manages cookie age |
| **Server idle timeout** | Session ends after a period without recognized activity | Server |
| **Server absolute timeout** | Maximum session age cap, even while active | Server |
| **Revocation** | Rejecting an SID/session prior to natural expiration | Server |
| **Cookie deletion** | Instructing browser to drop a stored cookie | `Set-Cookie` response or user agent |
| **Business state** | Orders, records, carts, transaction history | Domain database, not SID |

**The label "session cookie" does not mean the server-side session is valid.** Browsers can restore cookies after closing, while the server deleted the session record long ago.

### 1.1. Two cookie directions in HTTP

Server emits:

```http
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax
```

Browser sends:

```http
Cookie: __Host-sid=R1
```

Request `Cookie` **does not carry back** attributes such as `HttpOnly`, `Secure`, `SameSite`, `Path`, `Domain`, or expiry. The server cannot inspect a name/value pair and know the client is truly a policy-compliant browser; custom HTTP clients can send any arbitrary string.

### 1.2. An SID is a bearer credential, not a public identifier

If a privileged SID leaks, whoever holds it can try reusing it over HTTPS. Therefore an SID must be treated as a **secret** equivalent to a credential. Never build SIDs from user IDs, timestamps, sequential counters, or roles; avoid including passwords or avoidable PII.

### 1.3. HTTP connections are not user sessions

A TCP keep-alive connection, HTTP/2 multiplexed connection, or HTTP/3 QUIC connection can serve many requests, even across proxies. **Never bind user identity to a socket/connection ID**; verify the session independently on every protected request.

## 2. Session lifecycle state machine

A helpful representation:

```mermaid
stateDiagram-v2
    [*] --> NoSession
    NoSession --> Anonymous: Create anonymous session if truly needed
    NoSession --> Authenticated: Valid login + new SID
    Anonymous --> Authenticated: Valid login + rotate SID
    Authenticated --> Authenticated: Valid request / extend per policy
    Authenticated --> ReauthRequired: Lost auth level or step-up needed
    ReauthRequired --> Authenticated: Valid reauthentication + rotate per policy
    Authenticated --> Expired: Idle/absolute deadline reached
    ReauthRequired --> Expired: Deadline reached
    Authenticated --> Revoked: Logout/admin/security event
    ReauthRequired --> Revoked: Logout/admin/security event
    Expired --> NoSession: Clear credential / re-login
    Revoked --> NoSession: Clear credential / re-login
```

These branches are a **design pattern**, not an HTTP-mandated state machine. A system might omit anonymous sessions or support multiple authentication/step-up tiers. However, **Expired** and **Revoked** must be treated as **no longer accepted**, even if the browser still holds the SID.

### 2.1. Security invariants

1. The server treats a session as *authenticated* only after **verifying credentials** per policy.
2. Every protected request must verify the SID and resource/operation permissions.
3. An already revoked old SID must never be "resurrected" by a late-arriving refresh.
4. Sessions must never exceed their absolute deadline merely due to periodic requests.
5. Login/privilege elevation must never preserve an untrusted pre-existing SID.
6. Logout is never merely hiding the "Log out" button in the frontend.
7. When the session store loses a record, the server **fails closed** on authentication rather than treating the SID as valid.

## 3. Is creating an anonymous session necessary?

An application may issue an anonymous pre-login session for CSRF tokens, temporary wizard state, or short-lived options. Yet **not every public GET needs a server-side session record**.

For example, viewing the home page:

```http
GET / HTTP/1.1
Host: app.example.com
Accept: text/html

```

If no state is needed, the server can return `200` **with no Set-Cookie**. That reduces session store overhead, cookie headers, and caching/privacy side effects.

### 3.1. An anonymous session must never become authenticated under the old SID

Suppose the browser holds SID `A` for anonymous state:

```text
A -> {anonymous: true, csrfState: ..., createdAt: ...}
```

After valid login, avoid simply updating:

```text
A -> {anonymous: false, userId: "u42"}
```

while **keeping SID=A**. If A was injected or known beforehand by an attacker, that opens **session fixation**. Invalidate/rotate the ID and migrate only verified, necessary, safe anonymous state into the new session.

### 3.2. Avoid creating sessions for bots/invalid requests

In Servlet, `request.getSession(true)` creates a session if absent. On endpoints that only inspect sessions, `request.getSession(false)` avoids creating unneeded anonymous records. Create sessions intentionally per auth flow or business need, not "by default on every page read."

## 4. Login: from request credentials to an authenticated session

### 4.1. HTTP request and authentication outcome

JSON login example:

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json
Origin: https://app.example.com

{"username":"student","password":"demo-only"}
```

This is test data; production requires HTTPS, credential-stuffing/brute-force defenses, MFA where appropriate, rate limiting, and proper secret handling.

After successful verification, the server performs:

```text
verifyCredentials(request)
invalidateOrRotatePreAuthSessionId()
sid = CSPRNG_opaque_session_id()
record = {
  userId,
  authenticatedAt,
  lastQualifiedActivityAt,
  idleDeadline,
  absoluteDeadline,
  authLevel,
  revoked: false
}
persistAtomically(sid, record)
emit Set-Cookie for sid
```

Never emit a valid-looking SID before the corresponding state is successfully persisted in the store. If persistence fails, **never return a fake "login succeeded"** leaving the client with an unbacked credential.

### 4.2. 200 or 303?

Both designs can be valid per API contract:

**Returning JSON for an SPA:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

{"authenticated":true}
```

**Post/Redirect/Get for web pages:**

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browsers can process Set-Cookie right on a **303 response**, then navigate via GET to `/account`. No rule says only `200` can set cookies.

### 4.3. Failed login must never accidentally create an authenticated session

On wrong credentials, return an appropriate response like `401` or a form error per contract, with rate limiting. **Never attach user identity to an existing session or emit an authenticated SID.** Avoid leaking whether a username exists via overly detailed errors.

### 4.4. A 303 response does not make POST automatically "idempotent"

PRG avoids certain browser form-resubmission prompts when refreshing result pages, yet **does not guarantee a login/payment POST won't be processed twice** on timeout retries. Every state-changing operation needs its own retry and concurrency rules.

## 5. Issuing a new SID, rotation, and preventing session fixation

**Session fixation** occurs when an attacker gets a victim to use a pre-known SID, and the system elevates that SID to an authenticated session without replacing the ID.

Failure trace:

```text
Attacker knows SID=A
Victim is led into a context holding SID=A
Victim logs in
Server keeps using A and binds userId=u42
Attacker tries using A to access the new session
```

**Primary mitigation:** generate or switch to a **new, unpredictable** SID after login and significant privilege changes.

### 5.1. SID entropy

A safe baseline is at least 128 bits of random entropy from a **CSPRNG** (or higher per policy), never predictable numbers.

```text
16 random bytes -> 128 bits entropy -> 32 hex chars
32 random bytes -> 256 bits entropy -> 64 hex chars
32 random bytes -> unpadded Base64url -> typically 43 chars
```

Encoding adds no entropy. Never put SIDs in URL queries, unnecessary JS-accessible storage, JSON responses, or logs.

### 5.2. Rotation must handle the old record

One model:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: POST /login + anonymous SID=A
    A->>A: Verify login
    A->>S: Invalidate anonymous SID A
    A->>S: Create authenticated SID R2
    S-->>A: Persisted
    A-->>B: 303 + Set-Cookie sid=R2; Secure; HttpOnly
    B->>A: GET /account + sid=R2
    A->>S: Validate R2, expiry, identity, rights
    A-->>B: 200
```

In concurrent systems, invalidation/creation ordering must be designed per threat model to avoid either leaving the old ID reusable or breaking valid in-flight requests.

### 5.3. Changing SID on privilege elevation or reauthentication

Beyond login, consider rotating when enabling admin privileges, completing MFA/step-up authentication, switching sensitive account contexts, or detecting suspected hijacking. Do not rotate the SID blindly on every GET; that triggers races across tabs.

## 6. Cookie attributes for a new session

Example host-only SID with security constraints:

```http
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Purpose | Does Not Replace |
|---|---|---|
| `Secure` | Browser sends only over secure channels, typically HTTPS | Does not encrypt at rest |
| `HttpOnly` | Page scripts cannot read SID via `document.cookie`/Cookie Store API | Does not block XSS from initiating requests |
| `SameSite=Lax` | Limits certain cross-site requests and permits safe top-level navigations | Does not replace CSRF defense |
| `SameSite=Strict` | Stronger cross-site restriction | Does not stop all same-site sibling subdomains |
| `SameSite=None; Secure` | Can support cross-site embedding | Does not bypass third-party cookie blocking |
| No `Domain` | Host-only cookie | Does not enforce server-side authorization |
| `Path=/` | Sends for eligible request paths; required by `__Host-` | Not an authorization boundary |
| `Max-Age`/`Expires` | Browser-side cookie lifetime if set | Does not define server TTL |
| `__Host-` prefix | Requires Secure, Path=/, and no Domain in supporting browsers | Does not prove SID exists/is valid |

### 6.1. Set-Cookie differs from Cookie

Response:

```http
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
```

Request:

```http
Cookie: __Host-sid=R2
```

Attributes are not repeated in the `Cookie` request header. Custom clients can send SIDs regardless of flags; **the server must verify**.

### 6.2. Host-only cookies do not automatically transfer to sibling APIs

`https://app.example.com` and `https://api.example.com` can be same-site yet cross-origin. An SID issued by app **is not sent to the API** when host-only. If the API needs a session, use an API-owned cookie or an appropriate BFF/SSO model; never broaden to `Domain=example.com` just to avoid fixing CORS.

### 6.3. Secure and HttpOnly are two distinct layers

An HttpOnly-only cookie can still go over insecure HTTP if Secure is missing. A Secure-only cookie can still be read by JavaScript if HttpOnly is missing. For authentication SIDs, you typically need **both**, plus HTTPS, SameSite/CSRF, and backend validation.

## 7. Storing session records and defining "active/valid"

A server-side session record may contain:

```text
lookupKey: H(SID)
userId: u42
createdAt: 2026-11-29T09:00:00Z
authenticatedAt: 2026-11-29T09:00:00Z
lastQualifiedActivityAt: 2026-11-29T09:20:00Z
idleExpiresAt: 2026-11-29T09:50:00Z
absoluteExpiresAt: 2026-11-29T21:00:00Z
revoked: false
authLevel: password+mfa
rotationVersion: 3
```

This is a logical structure example, not a mandatory schema. Storing a **cryptographic hash of the SID** as the lookup key reduces raw credential exposure in the store, provided the SID has high entropy. Protect the store, logs, backups, and connections.

### 7.1. Validity checks involve multiple conditions

Pseudocode:

```text
record = lookupSession(request.cookie.sid)

if record == null:
    rejectUnauthenticated()

if record.revoked:
    rejectUnauthenticated()

if now >= record.idleExpiresAt:
    rejectUnauthenticated()

if now >= record.absoluteExpiresAt:
    rejectUnauthenticated()

if accountDisabled(record.userId):
    rejectUnauthenticatedOrForbiddenByPolicy()

authorize(record.userId, requestedResource, operation)
```

**Avoid confusing "session record exists" with "authorized."** The server can recognize the identity and still return `403` if access to a specific resource is denied.

### 7.2. Time sources and consistency

Multi-instance systems need consistent timekeeping to avoid clock skew and mismatched timeout configs. Store TTL is only one layer; sensitive systems may need explicit deadline/revocation checks independently to handle replication lag or eviction.

## 8. Idle expiration and absolute session age

Two primary rules:

- **Idle timeout**: if no valid activity occurs within a window, the session expires.
- **Absolute timeout**: even if the user remains active, the session must expire or require reauthentication after a hard maximum mark.

Illustrative timeline (not HTTP-mandated durations):

```text
09:00  Login R2
       idle deadline     = 09:30
       absolute deadline = 21:00

09:20  GET /account succeeds, counted as user activity
       idle deadline -> 09:50

09:55  GET /account with cookie R2
       idle deadline passed -> 401/reauth flow

20:55  Assuming session still alive and user has valid activity
       idle deadline can shift, absolute deadline stays = 21:00

21:01  Request after absolute deadline
       server rejects or requires reauth per policy
```

### 8.1. Polling is not necessarily user activity

An app might automatically call `GET /notifications` every 15 seconds. Refreshing idle TTL on every request lets an open tab keep a session alive forever. Define **qualified activity** or user-presence checks per threat model, paired with an absolute cap.

### 8.2. Expiration must be enforced server-side

Cookie `Max-Age` does not force the server to delete records; JavaScript countdown timers are not security controls. The server must check deadlines/revocation on incoming requests and reject expired sessions.

## 9. Cookie expiration, session expiration, and token expiration are three clocks

Suppose the server returns:

```http
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

The browser may retain the cookie for ~**7 days**, while the session store enforces a **30-minute** idle timeout and **12-hour** absolute timeout. The browser can still send the SID after 2 days, and the server rejects it because the record expired.

| Browser Cookie | Server Record / Token | Proper Behavior |
|---|---|---|
| Alive | Valid, authorized | Can serve request |
| Alive | Idle-expired | Reject, require login/reauth |
| Alive | Absolute-expired | Reject, even if user polled continuously |
| Alive | Revoked | Reject |
| Deleted/expired | Record remains | Request normally lacks SID |
| Alive | Embedded JWT `exp` expired | Reject per token validation |
| Host/Path/SameSite mismatch | Record valid | Browser may omit SID |

### 9.1. Session cookies do not mean "log out as soon as a tab closes"

Without a valid persistent expiry, a cookie is a **session cookie** per browser. Some browsers restore session cookies after restarts/session restore; closing one tab does not necessarily end the browsing session. **Never rely on closing a tab to revoke server sessions.**

### 9.2. Max-Age and Expires

Cookie `Max-Age` is measured in **relative seconds**; `Expires` is an absolute GMT HTTP-date timestamp. When both are present and Max-Age is valid, **Max-Age wins** per cookie rules. `Max-Age=0` requests immediate deletion, yet **does not revoke the server record**.

### 9.3. Token exp lives inside the credential, not as a cookie attribute

If a JWT is placed inside a cookie, the token has its own `exp`. If the cookie lasts 7 days while the JWT expires after 15 minutes, the backend must reject the expired JWT. Signed JWTs normally **do not encrypt payloads**; never put avoidable secrets/PII into claims.


## 10. Extending sessions: refreshing TTL, refreshing cookies, and rotating SIDs are three distinct tasks

Suppose the user holds an active session R2. An active request can trigger three kinds of updates:

1. **Refresh server idle deadline:** push back how long the backend accepts the record.
2. **Refresh cookie expiry:** return a new `Set-Cookie` so the browser recalculates `Max-Age`/`Expires`.
3. **Rotate SID:** issue R3 replacing R2; update record and cookie, revoking or retiring R2 per policy.

These three happen independently. A request `Cookie: sid=R2` **does not automatically** perform any of them at the HTTP layer.

### 10.1. Sliding idle session example

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: GET /api/me + Cookie sid=R2
    A->>S: Lookup R2; check idle/absolute/revoke
    S-->>A: Valid
    A->>S: Atomic update idle deadline per policy
    S-->>A: Updated
    A-->>B: 200 JSON profile
    Note over B: No new Set-Cookie in response
```

Here **server TTL changes yet the browser cookie was not renewed**. If the cookie is persistent with a shorter lifetime than the session, the browser can stop sending the SID before the server's deadline.

### 10.2. Renewing the cookie

If the application wants to renew a persistent cookie:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store

{"authenticated":true}
```

`Max-Age=1800` asks the browser to retain the cookie for ~30 minutes from this new response. **The server must still manage its own deadlines.** Never rely on `Max-Age` to determine session authorization.

### 10.3. Do not extend on every polling request

Background calls like notification refreshes, analytics, or heartbeats can keep idle sessions alive forever if every GET refreshes them. Define qualified activity criteria and an absolute deadline, and consider refresh thresholds to reduce store writes and Set-Cookie headers on every response.

### 10.4. Safe SID rotation across multiple tabs

A browser can have tabs A and B active simultaneously:

```text
Tab A GET /profile sends R2
Tab B GET /settings sends R2
Server handles A, rotates R2 -> R3
Tab B is still in flight with R2
Response B may arrive AFTER response A
```

Rotation requires a strategy:

- Track transition/rotated-to state and expiry.
- Optionally allow a **very brief, controlled grace window** for the old request if your threat model allows; never accept R2 indefinitely.
- Never let a stale Set-Cookie response overwrite the newer SID.
- For sensitive actions, never skip authorization/revocation checks merely to avoid `401`s.
- Never rotate SIDs continuously on every GET without good reason.

**HTTP provides no guarantee that responses across tabs arrive in logical order.**

## 11. Session expiration: how does the server detect and respond?

There are at least two ways a session record expires:

1. **Store-driven expiry**: Redis/cache key TTL expires, and backend lookup finds no record.
2. **Application-driven expiry**: record remains yet `now >= idleDeadline` or `now >= absoluteDeadline`; backend actively rejects.

Some systems combine both to clean up records and enforce deadlines. **Never check key existence alone** when revocation or absolute deadlines also need verification.

### 11.1. A protected GET after expiration

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=R2

```

An appropriate API response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Authentication required","status":401}
```

`401` here means the request lacks valid credentials per the authentication scheme/application contract. **RFC 9110 requires a `401` response to include a `WWW-Authenticate` field with an appropriate challenge.** The `Bearer` example applies **only if the API actually supports Bearer authentication alongside session cookies**; an SID cookie does not automatically become a Bearer token. For cookie-only endpoints, design a matching authentication challenge or redirect/login contract instead of inventing a Bearer header just to satisfy the header requirement. Never assume every `401` means "the cookie definitely expired": revoked sessions, wrong SIDs, unsent cookies, or failed token validation also yield `401`.

### 11.2. 401 differs from 403

| HTTP Status | Typical Situation | Client Behavior |
|---|---|---|
| **`401 Unauthorized`** | No valid identity or reauthentication needed | Direct to login/reauth per contract |
| **`403 Forbidden`** | Identity known yet unauthorized for action on resource | Do not retry login infinitely; show missing permission |
| **`404 Not Found`** | Resource absent or hidden per policy | Never infer valid session from this status |
| **`429 Too Many Requests`** | Rate limit on login/session endpoints | Respect `Retry-After` if present |
| **`500/502/503/504`** | Server/gateway/availability error | Do not assume session expired or logout succeeded |

Status is **the outcome of a request**, not a replacement for inspecting cookie jar, session store, and authorization.

### 11.3. Web page login redirects vs JSON APIs

An HTML application may choose:

```http
HTTP/1.1 303 See Other
Location: /login?next=%2Faccount
Cache-Control: no-store

```

Whereas APIs typically return `401` with a JSON/problem body. Never assume browser Fetch will automatically distinguish "redirect to login page" as an auth error: `fetch` may follow the redirect and return **`200` HTML login page**, breaking frontend JSON parsing. Build an explicit API contract.

### 11.4. Should the server clear an expired session's cookie?

It can include:

```http
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

so the browser stops sending the dead SID. Yet that is **client cleanup**, not a substitute for checking session expiry. For requests carrying anonymous/nonexistent SIDs, avoid letting a late response overwrite a newly created session's cookie; handle rotation/concurrency per policy.

## 12. Logout: an endpoint with side effects requiring server revocation

Logout must ensure **the current SID is no longer accepted by the server**, while telling the browser to delete the matching-scope credential.

Illustrative request:

```http
POST /logout HTTP/1.1
Host: app.example.com
Origin: https://app.example.com
Cookie: __Host-sid=R2
Content-Length: 0

```

When handling this, the server:

1. Identifies the current SID and request context.
2. Enforces CSRF/Origin checks per policy for session-bound actions.
3. Invalidates the session record on the backend, ensuring refresh races cannot resurrect it.
4. Emits an expiring Set-Cookie with matching cookie identity/scope.
5. Returns an appropriate response and forbids sensitive caching.
6. Frontend clears cached auth UI state, stops using session data, and navigates appropriately.

### 12.1. 204 response for SPAs

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

`204` has no response body. The frontend reads the status and transitions the UI to logged-out state. **Never return a JSON body after 204.**

### 12.2. 303 response for web forms

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

The browser processes Set-Cookie and GETs the login page. Redirects do not themselves revoke the session: the server performs revocation.

### 12.3. Why not GET /logout?

GET is defined as a **safe method** under HTTP semantics: it must not signify a caller-requested state-changing action like revoking a session. A `GET /logout` URL is easily triggered by link previews, prefetchers, crawlers, image tags, or external pages, causing **logout CSRF**. Use POST or an appropriate state-changing method with CSRF/Origin protection per threat model.

### 12.4. Repeated logouts and business idempotence

Servers can design `POST /logout` so calling it again never restores credentials: **revoked stays revoked**. Depending on contract, the API can return `204` on repeat calls or `401` once no session remains. Do not conclude from this that all POSTs are idempotent by default.

### 12.5. Clearing UI state differs from revoking a server session

A logout button that only clears `localStorage` or flips `loggedIn=false` fails if the backend still accepts the SID. Conversely, revoking server-side while leaving the dead cookie in the browser can cause repeated `401`s; combine revocation and cookie deletion.

## 13. Deleting cookies properly: Max-Age=0, name, Path, and Domain

To instruct the browser to delete a cookie:

```http
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Never send `Set-Cookie: sid=; Path=/` thinking "empty cookie equals deleted": that can leave an existing cookie holding an empty string.

### 13.1. Delete with matching Path

Original cookie:

```http
Set-Cookie: sid=R2; Path=/app; Secure; HttpOnly
```

A `Path=/` deletion command **may fail to delete** the `Path=/app` cookie:

```http
Set-Cookie: sid=; Path=/; Secure; HttpOnly; Max-Age=0
```

Issue the command with the matching scope:

```http
Set-Cookie: sid=; Path=/app; Secure; HttpOnly; Max-Age=0
```

### 13.2. Delete with matching Domain/host-only

A host-only cookie of `app.example.com` has no Domain. A cookie with `Domain=example.com` has a different scope. The system must remember what it used when setting the cookie; never blindly add `Domain=example.com` to deletion headers.

### 13.3. __Host- prefix when deleting

A cookie named `__Host-sid` must obey prefix constraints in supporting browsers: **Secure, `Path=/`, and no Domain**, even on deletion. Otherwise, the browser may reject the deletion Set-Cookie.

### 13.4. Partitioned cookies have their own context

For `Partitioned` cookies in supporting browsers, the partition key/context affects which cookie is updated/deleted. Deleting on one top-level site does not automatically delete across other partitions; check client policies and specific flows.

### 13.5. Clear-Site-Data is not a universal "logout everything" button

Some browsers support `Clear-Site-Data` to wipe specified data types within scope, yet the blast radius across cookies/storage can be **broader than a single SID** and support varies. Never use it as a default replacement for session revocation + scope-matched Set-Cookie; weigh impacts on preferences and same-site apps if deployed.

### 13.6. JavaScript must not be used to delete HttpOnly SIDs

The frontend can call `POST /logout`, yet `document.cookie` is not a reliable way to edit/delete an existing HttpOnly cookie via non-HTTP APIs. The server must emit the deleting `Set-Cookie`, and the backend must revoke.

## 14. Current-session logout vs logging out all devices

A user may own multiple sessions:

```text
User u42
  R2: Laptop Chrome, created 09:00, valid
  R3: Mobile Safari, created yesterday, valid
  R4: Tablet, revoked after password reset
```

**A Session ID is a single session's credential**, not a permanent user identifier. Logging out on a laptop does not automatically log out mobile unless the app enforces a revoke-all policy.

### 14.1. Log out current session

```text
POST /logout
  -> revoke R2
  -> Set-Cookie deletes R2 on current browser
  -> R3 unchanged, if policy permits
```

### 14.2. Log out all sessions

```text
POST /sessions/revoke-all
  -> authorize caller + reauthenticate if needed
  -> revoke all active sessions of user u42
  -> clear cookie on current browser
  -> other browsers rejected on their next request
```

**The server cannot reach out from a laptop response to clear cookie jars on other devices.** Yet once the backend globally revokes those records, the other SIDs will no longer be accepted when presented.

### 14.3. How to revoke all SIDs?

Several patterns exist:

- Store an index `userId -> active session IDs`, revoking/deleting each record.
- Use a per-user **session generation/version**; each record stores the version at issuance, and validators reject older versions.
- Use a **not-before timestamp** for sessions after password changes; sessions with `authenticatedAt` earlier than that mark are rejected.
- Combine database/account status with centralized auth checks.

Each approach trades off lookups, replication, clocks, races, and cleanup. Ensure **revoke-all outcomes are consistent**, especially across multiple regions or replicated caches.

### 14.4. Session list UIs are not absolute authentication sources

An "Active devices" screen can show User-Agent, recent IP, and last activity, yet those are observational metadata that can be wrong or change. Never treat IPs/device names as secrets or identity proofs; protect permissions to view and revoke sessions.

## 15. How security events should affect sessions

Beyond user-initiated logout, the server may need to revoke or require reauthentication when:

1. Password is changed or reset.
2. MFA is enabled/disabled, recovered, or authentication factors change.
3. Suspected account compromise or SID exposure is detected.
4. Account is locked, elevated permissions are revoked, or user is removed from a tenant.
5. An admin revokes an employee's session or a lost device.
6. A refresh/remember-me credential shows out-of-policy reuse.
7. Security policy demands an absolute session lifetime or step-up.

**HTTP does not automatically revoke any session when a password changes.** The application must define its policy, enforce it in session/token validators, and notify users appropriately.

### 15.1. Permission changes should not wait for session TTL

If roles/tenant permissions are snapshotted in the session record, a revoked permission can linger until session expiration unless the server invalidates/rechecks. For critical resources, query trusted permission sources and use cache invalidation strategies to shrink stale-authorization windows.

### 15.2. Reauthentication is more than extending a cookie

An operation like a large wire transfer may demand fresh MFA even when the login session is active. The backend can raise `authLevel`/`authTime` after verification and rotate the SID per policy. **Never extend Max-Age alone** and call it reauthentication.

### 15.3. Never log SIDs during incident investigation

Use non-secret session correlation IDs, policy-safe hashes/summaries, or request IDs; avoid putting raw SIDs, Set-Cookie, Authorization, or refresh tokens into tickets/tracing.

## 16. Session revocation in multi-server systems

Common architecture:

```mermaid
flowchart LR
    B["Browser + sid=R2"] --> E["HTTPS gateway / LB"]
    E --> A1["App instance A"]
    E --> A2["App instance B"]
    A1 --> S["Shared session store / Redis"]
    A2 --> S
    S --> D["User and authorization data"]
```

If sessions sit only in instance A's RAM, the next request routed by the gateway to B can get `401` even though the browser carries the cookie. **Sticky sessions** reduce node hops, yet fail to solve node crashes, rolling deploys, or cluster-wide revocation.

### 16.1. Minimum requirements for a shared store

- Availability and failover matched to risk level.
- Valid, monitorable TTL/expiry.
- Atomicity for create/rotate/revoke/refresh.
- Sufficient replication/read consistency for revocations to take effect.
- Transport encryption, secret protection, record security, and log hygiene.
- Preventing "accept all sessions" fallbacks during store outages.
- Cleanup and capacity/eviction controls.

### 16.2. Redis TTL is a cleanup mechanism, not the entire policy

A key can have a TTL. Yet if an absolute deadline must always hold, a TTL refresh must never push past that deadline; and if an account is locked, the validator must reject even if TTL remains.

Pseudocode:

```text
if session.revoked or now >= session.absoluteDeadline:
    reject
else if now >= session.idleDeadline:
    reject
else:
    if isQualifiedActivity(request):
        newIdle = min(now + idleWindow, session.absoluteDeadline)
        atomicUpdateIfStillValid(session, newIdle)
```

**Never run an unconditional refresh first and check revocation afterward**; a race could recreate or extend an invalidated session.

### 16.3. Redis eviction is not an idle timeout

A store can lose keys due to memory eviction, reboots, failovers, or replication failures. The server then **finds no valid session** and normally must ask for re-login. Monitor store health, eviction policies, and latency; never misreport "user was idle too long" when the root cause was infrastructure.

## 17. Races between refresh, logout, and in-flight requests

Suppose:

```text
T1: Request A reads R2, sees valid
T2: Request B logs out, revokes R2
T3: Request A tries extending R2 or emitting Set-Cookie R2
T4: Browser receives responses out of order
```

If the backend refreshes with a **read-old → write-back** pattern without checking the session is still valid, it can **resurrect R2 after logout**. Additionally, an older response carrying Set-Cookie can reinstate a cookie deleted by the logout response.

### 17.1. Atomic compare-and-update

In the session store, refresh needs behavior equivalent to:

```text
atomically:
    record = load(SID)
    if record is missing/revoked/expired:
        return INVALID
    newIdleDeadline = min(now + idleWindow, record.absoluteDeadline)
    update only if version/status still matches
    return VALID
```

Tools like Redis transactions/Lua scripts/conditional writes or database CAS/transactions can support this depending on architecture. **Do not treat the pseudocode as runnable Redis commands**; implement real locking/versioning.

### 17.2. Revocation should be one-way

Once an SID is revoked, a stale refresh request must never revert it to valid. Tombstones/versions can enforce **monotonic** revocation where needed. TTL cleanup must not delete revocation evidence too early if caches/validators might still accept stale entries.

### 17.3. Logout and in-flight requests

Logout cannot roll back a database transaction committed before revocation. If a sensitive request started before logout and reaches commit after logout, define your **consistency guarantee**: whether to re-check authorization/revocation right before commit, enforce transaction boundaries, or support cancellation.

### 17.4. Browser cookie races

One tab can receive `Set-Cookie: sid=R3` while an older response arriving later sets `sid=R2`. Never let both sessions stay valid forever to work around races. Use clear rotation protocols, bounded grace windows, and parallel multi-tab testing.


## 18. Login CSRF, logout CSRF, and requests using session cookies

Session cookies are normally **ambient credentials**: when a request satisfies URL/scope/policy, the browser automatically attaches the SID. Another page can trigger HTTP requests without directly reading the SID. Thus **endpoints changing authentication state** also need a threat model.

### 18.1. CSRF is not only about transferring money

- **Login CSRF:** an attacker forces a victim's browser to log into an attacker-controlled account, causing actions and data to mix under the wrong identity.
- **Logout CSRF:** an attacker logs someone out unexpectedly, e.g., via a side-effecting GET endpoint.
- **Session management CSRF:** an attacker triggers device changes, token revocation, recovery option updates, or similar operations.

Even if a logout action seems to "only reduce privileges," it still disrupts usability, workflows, and security.

### 18.2. SameSite does not replace CSRF defense

`SameSite=Lax` restricts some cross-site requests, yet:

- Lax can travel on **top-level cross-site GETs**; GET must stay safe.
- A lower-trust sibling subdomain sharing a schemeful site still sends **same-site requests**.
- Browsers behave differently on cookies **omitting SameSite**.
- Some flows need `SameSite=None; Secure`.
- Same-origin XSS can call APIs and bypass many origin-only checks.

For unsafe methods, use **CSRF tokens** or equivalent architectural controls, combined with `Origin`/`Referer`/Fetch Metadata checks where suitable, avoiding treating CORS as a CSRF substitute.

### 18.3. CSRF tokens and SIDs are two distinct values

The SID can sit in an **HttpOnly cookie**, while a CSRF token is delivered to the frontend via HTML/JSON to be sent back in a header/body on unsafe requests. Never drop HttpOnly on the SID just so JavaScript can read it.

### 18.4. Never use GET for logout

Wrong:

```http
GET /logout HTTP/1.1
Host: app.example.com

```

If the server invalidates the session, this GET has a user-driven side effect violating safe method semantics. Link previews, crawlers, or prefetching can trigger unexpected logouts. Use POST or an explicit-contract endpoint with CSRF protection and clear responses/statuses.

## 19. XSS, session hijacking, and protecting credentials during revocation

`HttpOnly` reduces page scripts reading the SID directly via `document.cookie`. However, an XSS script running on the same origin can still initiate requests with browser-attached cookies and read responses permitted to that origin.

### 19.1. Do not confuse HttpOnly with protection against all XSS

- Prevent DOM injection via context-accurate escaping/encoding and avoiding untrusted HTML.
- Consider CSP/Trusted Types as defense in depth.
- Limit API side effects and enforce server-side authorization.
- Use reauthentication/MFA for particularly sensitive actions.
- Rotate/revoke SIDs on suspected exposure, without treating rotation as a substitute for patching XSS.

### 19.2. URLs and logs are no place for SIDs

Avoid:

```text
https://app.example.com/account?sid=real-session-secret
```

SIDs in queries risk appearing in browser history, analytics, access logs, screenshots, browser extensions, and referrers depending on policy. Session codes in Cookie headers also need masking in reverse proxies, CDNs, APMs, and logs.

### 19.3. Cookie deletion does not stop someone who already copied the SID

If an attacker got R2 before logout, sending `Set-Cookie: sid=; Max-Age=0` to the victim's browser does not force the attacker to delete their copy. **Server revocation or changing validator acceptance for R2** actually invalidates the credential across all clients.

### 19.4. Binding sessions to IP and User-Agent

IP/UA can serve as risk signals, yet hard-binding an SID to an IP easily logs out mobile users switching networks, NAT/VPN users, or load-balanced traffic. Never treat IP/UA as secrets or identity proofs; if used, pair them with risk-based policies and valid fallbacks.

## 20. SPAs and cross-origin APIs: login/logout via Fetch + CORS

Suppose:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Both hosts can be **same-site yet cross-origin**. An API managing its own sessions can set an **API host-only cookie** on an HTTPS response:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{"authenticated":true}
```

### 20.1. Fetch needs the right credentials mode

```javascript
const loginResponse = await fetch("https://api.example.com/login", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username: "student", password: "demo-only" })
});

if (!loginResponse.ok) {
  throw new Error("Login failed per API contract");
}

// Do not read SID; ask server after login.
const meResponse = await fetch("https://api.example.com/me", {
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (meResponse.status === 401) {
  console.log("Session invalid or withheld by browser");
}
```

`credentials: "include"` allows the browser to consider cross-origin credentials. It **does not bypass** Domain/Path, Secure, SameSite, expiry, partitioning, or privacy/third-party restrictions.

### 20.2. Browsers hide the Set-Cookie response header from scripts

In browser Fetch:

```javascript
console.log(loginResponse.headers.get("Set-Cookie")); // typically null
```

`Set-Cookie` is a **forbidden response-header name** for frontend scripts. `null` does not prove the cookie was ignored; inspect Network/Storage DevTools. `document.cookie` also hides HttpOnly SIDs from scripts.

### 20.3. CORS with credentialed responses

The API typically must return an exact `Access-Control-Allow-Origin`—never wildcard `*` for credentialed CORS responses—and `Access-Control-Allow-Credentials: true`. CORS controls whether frontend scripts can read responses per web policy; **it is not proof of a valid session and does not stop CSRF**.

An `OPTIONS` preflight may be required for JSON POSTs/custom headers, and normally **carries no credentials**. A succeeding preflight does not prove the actual POST has business authorization.

### 20.4. Logout must also send credentials properly

```javascript
const logoutResponse = await fetch("https://api.example.com/logout", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: "{}"
});

if (logoutResponse.status === 204 || logoutResponse.ok) {
  // Clear UI auth state; server must revoke SID per contract.
}
```

If the logout request **omits the cookie** due to credentials mode/host scope/policy, the server will not know which session to revoke. A `204` response is trustworthy only when the API contract specifies logout completed and the backend executed it; never declare success merely because the frontend cleared UI state.

### 20.5. A CORS error after POST does not prove the server skipped processing

The browser can send the login/logout POST to the origin and then block the frontend from reading the response due to CORS. For logout, the client might not know whether the server revoked; for payments, this is even more critical. Design **operation idempotency/reconciliation** and per-endpoint retry policies rather than blindly creating new sessions when login outcomes are unclear.

## 21. Redirects, SSO/OIDC, and application sessions

### 21.1. Login redirects and cookie scope

An app returns:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser processes the cookie on 303, then GETs `/account`. When following redirects, cookies are **re-selected for the destination URL** rather than blindly copying Cookie headers across hosts.

### 21.2. Identity provider sessions differ from app sessions

An IdP like `auth.example.com` maintains its own SID, while `app.example.com` creates an application session after a verified OIDC/OAuth flow. The IdP's host-only cookie **is not automatically sent to the app** even if both share a registrable domain.

The app must verify `state`, PKCE/nonce where applicable, redirect URI, and tokens; **never rely solely on a cookie appearing after a redirect**.

### 21.3. SameSite=Lax GET callbacks vs POST callbacks

- **Cross-site top-level GET callback**: a `SameSite=Lax` cookie can be sent if scope/policies allow.
- **Cross-site form POST callback**: an explicit `SameSite=Lax` cookie normally **does not follow**, needing a compatible flow/correlation policy.
- **SameSite=None; Secure**: can be used when cross-site contexts are truly required, though third-party blocking/CSRF exposure must be assessed.

Never rely on the short-lived "Lax-allowing-unsafe" default exception in some browsers to guarantee OAuth POST callbacks.

### 21.4. Redirect methods protect credential bodies

`301`/`302` have legacy compatibility behavior on POST follow-ups; `303` typically switches to GET to fetch a result resource; `307`/`308` **preserve method/body**. A client auto-following a password-bearing login POST to an untrusted host or HTTP downgrade can leak the body even when cookies are Secure/HttpOnly. Verify destination URIs and redirect policies.

### 21.5. App logout does not necessarily log out the SSO IdP

If the app revokes its local session while the IdP retains its SSO cookie, the user may return and re-login immediately via the IdP. **Application logout**, **IdP logout**, **federated logout**, and **revoking refresh tokens** are distinct actions that must be defined per product/protocol.

## 22. Caching, the back button, and post-logout data

Even after the server revokes a session, the browser may still display DOM rendered before logout or data held in application state. Session revocation **does not erase copies of data already delivered to the client**.

### 22.1. Personal responses need cache policies

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

`private` stops shared caches from storing per rules; `no-store` directs caches not to store the associated request/response. A request carrying `Cookie` or response carrying `Set-Cookie` **does not automatically make every response unconditionally uncacheable**.

### 22.2. The back button differs from the server granting fresh access

After logout, hitting Back may still show old content from browser history/UI/back-forward cache depending on browser and policy. That **does not prove the session is still valid**. Protect content and UX with proper cache policies, clear sensitive in-memory state on logout, revalidate on page restore if needed, and always verify server-side on new requests.

### 22.3. CDN shared caches are a distinct threat

Never let a CDN serve user A's account representation to user B just because the cache key is `/account`. Inspect `Cache-Control`, `Vary`, `Authorization`, Cookie-dependent responses, and specific CDN settings; server authorization remains mandatory.

### 22.4. Cookie Max-Age is not Cache-Control max-age

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`Cache-Control: max-age=60` describes HTTP response freshness (~1 minute); `Set-Cookie: Max-Age=2592000` describes cookie age (~30 days). They **do not renew the server-side session TTL**.

## 23. Content negotiation and non-sensitive cookies

A site can use a preference cookie `locale=vi` and `Accept-Language` to choose a representation:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi; __Host-sid=R2

```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Vietnamese Guide</body></html>
```

The server may prioritize the locale cookie per contract; **HTTP does not mandate a universal precedence order**. Preference cookies are not SIDs and can omit HttpOnly if the frontend needs to edit them. `Vary: Cookie` can create excessive cache variants when each user carries a unique SID; consider language-specific URIs or separate cache keys for public content.

## 24. HTTP/1.1, HTTP/2, and HTTP/3 do not govern app session lifetimes

| Protocol | Transport Mechanism | Relation to Session |
|---|---|---|
| **HTTP/1.1** | Start-line, headers, body; TCP connection may be reused | SID sent via request Cookie |
| **HTTP/2** | Frames/streams, multiplexing over TCP in HTTPS web deployments | Never binds user auth to one stream |
| **HTTP/3** | HTTP messages over QUIC | QUIC connection ID is not an SID |
| **HTTPS/TLS** | Appropriate channel encryption/authentication | Protects transport, does not decide server session expiry |

HTTP/2 request representation:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /api/me
cookie = __Host-sid=R2
```

The browser can open a new connection while keeping its cookie jar; or an old connection stays open while the cookie expired/was revoked. **Never keep a user logged in just because a socket is open**, and never treat a socket reset as logout.

### 24.1. HTTP statuses and transport errors

| Symptom | Has HTTP Status? | What to Check |
|---|---|---|
| `401` | Yes | Missing/wrong/expired credential or authentication required |
| `403` | Yes | User identified yet lacks permission |
| `400` | Yes | Malformed request/cookie syntax or contract |
| `429` | Yes | Rate limit on login/session endpoints |
| `431` | Yes | Headers too large, possibly too many cookies |
| `502`/`503`/`504` | Yes | Gateway/server/store availability; origin may have processed |
| DNS failure | No | Host resolution |
| TLS certificate/handshake failure | Usually no trusted HTTP response yet | Certificate/trust/connection |
| TCP reset or QUIC transport error | Possibly none | Transport timeout/reset; do not fabricate a status |
| Browser CORS error | Server may have returned HTTP response | Inspect Network, credentials, CORS headers |

### 24.2. Retrying session operations and uncertain outcomes

If `POST /logout` times out **after** the server revoked, the browser does not know whether revocation happened. The server should make logout safe to repeat, and the client can check status via an eligible protected GET—yet **never send real SIDs to telemetry for reconciliation**.

### 24.3. An SID is not a business idempotency key

```mermaid
sequenceDiagram
    participant C as Client
    participant A as App
    participant D as Database
    C->>A: POST /orders + sid=R2
    A->>D: Commit order O-101
    D-->>A: Success
    A--xC: Response lost
    C->>A: Retry POST with same sid=R2
    A->>D: May create order O-102
```

An SID identifies the caller, not a unique operation. You need an `Idempotency-Key` contract if supported, unique constraints, and result reconciliation before retrying unsafe operations.

## 25. Jakarta Servlet: creating, checking, and invalidating HttpSession

In Jakarta Servlet, `HttpSession` lets the framework/container manage server-side sessions and typically emit a session cookie like `JSESSIONID`. The pattern below **calls `afterVerifiedLogin` only after credentials have been verified by an authentication service**; it does not implement password checks or production authorization itself.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

public final class SessionLifecycle {
    private SessionLifecycle() {}

    public static void afterVerifiedLogin(
            HttpServletRequest request,
            HttpServletResponse response,
            String verifiedUserId) {
        // Never upgrade an old anonymous SID into an authenticated SID.
        HttpSession previous = request.getSession(false);
        if (previous != null) {
            previous.invalidate();
        }

        HttpSession session = request.getSession(true);
        session.setAttribute("userId", verifiedUserId);
        session.setAttribute(
                "absoluteExpiresAtMillis",
                System.currentTimeMillis() + 12L * 60 * 60 * 1000);
        session.setMaxInactiveInterval(30 * 60); // Seconds, 30 minutes.

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    public static void protectedGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);

        if (session == null
                || !(session.getAttribute("userId") instanceof String)) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        Long absoluteDeadline =
                (Long) session.getAttribute("absoluteExpiresAtMillis");

        if (absoluteDeadline == null
                || System.currentTimeMillis() >= absoluteDeadline) {
            session.invalidate();
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Add tenant/resource-level authorization here.
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Authenticated request accepted");
    }

    public static void logout(
            HttpServletRequest request,
            HttpServletResponse response) {
        // Caller must pass appropriate CSRF/Origin controls before entering here.
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }

        // Clear JSESSIONID cookie per container's real path/domain.
        // Do NOT assume invalidate() clears cookies in all containers.
        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

### 25.1. Reading the code within scope

- `getSession(false)` **does not create** a new session when only checking.
- `getSession(true)` creates a session if absent, after verified login.
- `previous.invalidate()` prevents reusing an old anonymous/pre-login session ID.
- `setMaxInactiveInterval(int)` uses **seconds**.
- The example manually stores an absolute deadline because the container's idle timeout **does not replace** an absolute timeout.
- `sendError(401)` illustrates a common cookie-session app pattern; for strict HTTP authentication challenges, include an appropriate scheme-matched `WWW-Authenticate`. Never treat this as a complete auth-protocol implementation.
- Logout requires CSRF protection and clearing the browser cookie per container config, not `invalidate()` alone.
- The snippet **omits fine-grained authorization**, input validation, rate limiting, distributed store handling, and session race controls; it is a teaching helper, not production-ready.

### 25.2. Another approach: changeSessionId()

Servlet provides `request.changeSessionId()` to rotate an existing session's ID when needed to prevent fixation. When keeping state from an anonymous session, ensure no untrusted pre-auth data carries over before transitioning state. Never call both `invalidate` and `changeSessionId` on the same invalidated session.

### 25.3. Configuring session cookies via the container

Example `session-config` in `web.xml`:

```xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
        <path>/</path>
    </cookie-config>
</session-config>
```

`session-timeout` in this config is in **minutes**; `setMaxInactiveInterval` is in seconds. `SameSite`, cookie name/Path, reverse-proxy scheme, and distributed-store integration depend on the container/framework. **Never manually emit a second `JSESSIONID` cookie conflicting with the container.**

### 25.4. Clearing container cookies must account for context path

An app deployed under `/portal` may have its container set the session cookie with `Path=/portal`. A `Path=/` deletion may fail to remove it. For clean logout, use the container's real cookie settings as your reference; revoke the server session before emitting a scope-matched deletion Set-Cookie.


## 26. Java 11+ HttpClient: a client-side cookie jar is not a session store

A Java HTTP client can receive `Set-Cookie` and send `Cookie` with `CookieManager`. Yet **session state and logout decisions still live on the server**; the client cookie jar does not verify identity.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SessionLifecycleClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResult = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResult.statusCode());
        // Never print Set-Cookie or real SIDs.

        if (loginResult.statusCode() != 200
                && loginResult.statusCode() != 204
                && loginResult.statusCode() != 303) {
            return;
        }

        HttpRequest profile = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/api/me"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> profileResult = client.send(
                profile,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("Profile status: " + profileResult.statusCode());

        HttpRequest logout = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/logout"))
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();

        // Run logout only when lab endpoint permits and CSRF policy is satisfied.
        HttpResponse<Void> logoutResult = client.send(
                logout, HttpResponse.BodyHandlers.discarding());
        System.out.println("Logout status: " + logoutResult.statusCode());

        HttpResponse<Void> afterLogout = client.send(
                profile, HttpResponse.BodyHandlers.discarding());
        System.out.println("After logout: " + afterLogout.statusCode());
    }
}
```

### 26.1. Scope of the example

- `https://app.example.com` is a syntax URL only; **no guarantee endpoints exist**.
- `CookieManager` is a **client-side** cookie jar, not a server session record.
- Java HTTP clients **do not simulate all** browser SameSite/third-party blocking/partitioning rules.
- `Redirect.NEVER` lets you observe `303` responses instead of auto-following.
- `IOException` can happen before any HTTP response, leaving **no status**.
- The logout call here applies only to **authorized labs** and APIs whose CSRF/auth contract is met. Never skip CSRF checks just for quick testing.
- `401` after logout is a reasonable outcome for a protected endpoint; some apps redirect to login or follow another contract.
- If login failed to persist server-side, the client might still receive Set-Cookie yet fail on protected requests; separate store errors from cookie errors.

### 26.2. Java SecureRandom for session IDs

When **building your own** session manager instead of using a container/framework, SIDs can be sourced from:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SidGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String newSid() {
        byte[] raw = new byte[32]; // 256 bits of random entropy.
        RANDOM.nextBytes(raw);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);
    }
}
```

**Never log SID values**, and avoid rolling your own production session management if a trusted library/framework provides the equivalent. You still need store persistence, expiry, revocation, collision handling, rotation, locking, and authorization—not just random string generation.

## 27. Practicing with cURL: observing creation, resending, and logout

The URLs below illustrate syntax on an **authorized lab**. Never put real SIDs or passwords in commands, logs, or shared jar files.

### 27.1. Reading response headers

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints status/headers/body; inspect `Set-Cookie`, `Location`, `Cache-Control`, and status. GET login **does not necessarily** create a session.

### 27.2. Logging in and saving the cookie jar

```bash
curl -i \
  --cookie-jar lifecycle-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually sends POST. `--cookie-jar` records cURL-accepted cookies. **Real credentials on the command line can leak via history/process lists**; use synthetic demo data only.

### 27.3. Checking a protected resource

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  'https://app.example.com/api/me'
```

If the request carries the cookie yet the server returns `401`, causes may include missing record in store, expiry/revocation, parser issues, or backend routing; **do not blindly conclude cURL failed to send the cookie**.

### 27.4. Letting the cookie jar receive updates

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  --cookie-jar lifecycle-lab.txt \
  'https://app.example.com/api/me'
```

If the server emits a refreshing/rotating `Set-Cookie`, the output jar captures the updated state. If it only extends session store TTL with **no** Set-Cookie, the jar file will stay unchanged.

### 27.5. Sending logout

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  --cookie-jar lifecycle-lab.txt \
  -X POST \
  'https://app.example.com/logout'
```

Real APIs may need body/CSRF tokens/Origin headers. `-X POST` alone **does not** prove the request is eligible or the server revoked. Verify status and backend state with authorized tools.

### 27.6. Verifying after logout

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  'https://app.example.com/api/me'
```

Protected endpoints must no longer permit the revoked credential. If access still succeeds, check **server store invalidation**, remember-me/token auto-login, or the lab setup—not merely whether the jar deleted the cookie name.

### 27.7. Limitations of cURL

cURL lacks the browser's top-level site/iframe/Fetch credentials model and does not enforce CORS like browsers. It does not necessarily replicate SameSite, cookie partitioning, browser session restore, or third-party blocking. Never share raw `curl -v` output in bug reports because it can print Cookie/Set-Cookie/Authorization.

On Windows PowerShell 5.1, `curl` may be an alias; use `curl.exe` for real cURL. `\` line continuations in examples are Unix shell syntax.

## 28. Browser DevTools: inspecting both state locations accurately

Browsers show only **client cookies** and HTTP traffic; they do not directly reveal full session records in Redis/DB.

### 28.1. 12-step workflow

1. Open **Network** before login; preserve logs across redirects if needed.
2. Select `POST /login`, inspect status and `Set-Cookie` response.
3. Check whether the cookie has `Secure`, `HttpOnly`, `SameSite`, Domain/Path, and Max-Age/Expires.
4. Check whether the browser **accepted** Set-Cookie; look for blocked reasons in Network/Issues.
5. Open **Application/Storage → Cookies** to inspect cookie jar and scope.
6. Select `GET /api/me`/`GET /account`, and check whether **request Cookie** includes the SID name.
7. If Cookie is missing, check URL scheme/host/path, SameSite/partitioning, expiry, and Fetch credentials.
8. If Cookie is present yet `401`, check backend store/TTL/revocation/session rotation using authorized tools.
9. If `403`, verify resource permissions rather than tweaking cookies to "bypass permissions."
10. On logout, inspect the deleting `Set-Cookie` response and verify the next request is rejected by the backend.
11. Check across multiple tabs/redirects for stale responses reinstating a deleted SID.
12. Mask SIDs, passwords/tokens in HARs, screenshots, logs, and bug reports.

### 28.2. document.cookie is not a session check

`HttpOnly` keeps JavaScript from reading the SID via `document.cookie`, yet the browser still sends request Cookies. `response.headers.get("Set-Cookie")` in browser Fetch normally returns `null` because the response header is filtered from scripts. **Never remove HttpOnly or expose SIDs via JSON just to debug.**

### 28.3. Cookie remains yet session was revoked

For example, browser Storage still displays `__Host-sid` and requests still send it, yet the backend returns `401`. That can be a sign that **revocation is working properly**; the remaining gap is cookie cleanup/UX. Never confuse "cookie exists" with "session is still valid."

## 29. Session lifecycle test matrix

Use **synthetic accounts and unprivileged SIDs on real systems**, simulating short durations in a timeout-configurable lab. Each test should verify both **HTTP outcome and backend session state**.

| Test | Scenario | Expectation |
|---|---|---|
| T1 | Public GET before login | Does not create authenticated session |
| T2 | Login with wrong password | Does not create authenticated SID |
| T3 | Successful login | Creates record + issues new SID |
| T4 | Pre-login anonymous SID A | Post-login uses an SID different from A |
| T5 | Protected request with valid SID | Server verifies and returns authorized content |
| T6 | Protected request missing SID | `401` or auth flow per contract |
| T7 | Client sends self-crafted SID | Server rejects |
| T8 | Cookie expired while backend record remains | Browser usually omits cookie |
| T9 | Cookie alive while server idle timeout hit | Server rejects |
| T10 | User active near idle deadline | TTL extends only for qualified activity |
| T11 | Continuous background polling | Does not push past absolute deadline |
| T12 | Absolute deadline passed | Server rejects despite live cookie |
| T13 | Current session logout | R2 revoked and matching-scope cookie deleted |
| T14 | Repeated logout | Does not resurrect session |
| T15 | Reuse old SID from another client post-logout | Rejected |
| T16 | Logout-all with multi-device R2/R3 | All SIDs revoked per policy |
| T17 | Password change | Revokes/step-up per defined security policy |
| T18 | Refresh concurrent with logout | Session is not resurrected |
| T19 | Two tabs both rotate SID | Does not leave two SIDs valid forever or overwrite wrongly |
| T20 | Node A/B after login | Both validate via shared session store if configured |
| T21 | Session store outage | Fails closed; does not accept arbitrary SIDs |
| T22 | Same-site cross-origin API | Credentials/CORS and cookie host aligned |
| T23 | CSRF on POST logout | Unauthorized request blocked per policy |
| T24 | Pressing Back after logout | Cannot use cached UI as server access permission |
| T25 | Transaction POST hits `504` | Reconcile before retrying; no duplicates |
| T26 | Post-revoke or wrong-resource returns `403` | Separate authn and authz; check contract |

### 29.1. Safe timeout experiment

In a lab, configure a short idle timeout, e.g., 30 seconds, and an absolute cap of 90 seconds. Create a test session, test activity at second 20, then retry at second 35 and second 95. Exact outcomes depend on **qualified activity** rules, clocks, and the session store; never treat these lab numbers as universal rules for all apps.

### 29.2. Measuring logout effectiveness accurately

Do not stop at seeing the browser delete the cookie. Try sending **a synthetic SID issued in the lab** from another HTTP client after server-side revocation to confirm the protected endpoint rejects it. Never perform this against real accounts/credentials outside authorized scope.

### 29.3. Race test without production credentials

Issue concurrent refresh/logout requests in a lab with redacted trace IDs. The goal is proving that **once revocation commits, a late refresh cannot re-grant access**. Minimize SID logging.

## 30. Troubleshooting table for creation, expiration, logout, and revocation

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Login succeeds yet next request gets `401` | Cookie not stored/sent or record unpersisted | Network Set-Cookie/Cookie, store write |
| Wrong login yet still authenticated | Reused old session or broken auth-failure flow | Transition/rotation logic |
| User logs in on attacker's pre-known SID | Session fixation | Rotate SID on login/privilege elevation |
| Predictable SID | Timestamp/counter/Random | Use CSPRNG, sufficient entropy |
| Cookie present yet `401` after 30 minutes | Server idle timeout | Session TTL and qualified activity |
| Cookie lasts 7 days yet session dies in 12 hours | Server absolute expiry | May be intended policy |
| Tab open all day never times out | Background polling refreshes TTL | Absolute cap and activity policy |
| Browser loses cookie while Redis record stays | Two independent lifetimes | Cleanup/store TTL |
| Sessions lost on deploy | Process RAM store | Shared/durable store or auth flow |
| One node accepts, another rejects | Unshared session store/skewed config | Shared store, clocks, and routing |
| Redis memory pressure triggers mass logouts | Session keys evicted | Capacity/eviction monitoring |
| After logout, API still returns `200` | Revocation ineffective, caching, or re-login | Validator, revoke propagation, cache |
| Cookie still sent after logout | Deleted wrong Path/Domain, browser missed response | Set-Cookie scope, blocked reason |
| JavaScript fails to delete HttpOnly SID | Non-HTTP cookie API cannot modify HttpOnly | Server logout response |
| Immediately re-logged in after logout | Remember-me/IdP refresh credential still active | Distinguish app logout vs federated logout |
| Logout-all fails to clear mobile | Missing revoke-all/global version | Session index/generation |
| Refresh request makes SID valid again | Non-atomic refresh/revoke race | CAS/transaction/tombstone |
| Role changed yet old privileges persist | Session caches stale permissions | Authorization source, invalidation |
| Authenticated user receives `403` | Lacks resource/tenant permission | Check authorization |
| Anonymous user receives `401` | Missing credential | Appropriate auth flow |
| Login POST hits CORS error | CORS blocks reading response; server may have processed | Network, credentials, origin |
| Cross-origin API lacks SID | Wrong host-only scope or credentials mode | API-owned cookie/BFF, include |
| `SameSite=Lax` POST callback lacks cookie | Cross-site POST excluded from Lax exception | Flow/correlation state |
| CDN shows another user's profile | Wrong shared cache policy/key | Private/no-store, authz |
| Pressing Back still shows old page | DOM/history/BFCache | Revalidate when needed, server authz |
| `504` after POST then retry creates two orders | SID is not an operation key | Idempotency/reconciliation |
| Browser JS cannot read SID | HttpOnly working | Never drop HttpOnly |
| Browser JS cannot read Set-Cookie | Forbidden response header | DevTools Network/Storage |
| Cookie `__Host-sid` rejected on deletion | Deletion lacks Secure/Path=/ or includes Domain | Keep prefix constraints |
| Staging users always get `401` | Secure cookie blocked over HTTP | HTTPS/TLS/cert and proxy |
| Proxy drops Secure flag at TLS termination | Backend infers scheme from HTTP hop | Secure config/trusted proxy headers |
| Client timeout has no status | DNS/TLS/TCP/QUIC error | Investigate transport; never assign `500` |

### 30.1. Ordered root-cause checklist

1. **Which method/URL** created, extended, logged out, or used the session?
2. Which host/scheme returned the Set-Cookie response?
3. Did the browser store the cookie; are scope, expiry, and flags right?
4. Does the next request carry Cookie; if not, which condition blocked it?
5. If Cookie arrived, did the backend pick the right name/value and handle duplicate names?
6. Does the store record exist on that backend instance?
7. Are idle/absolute deadlines, authLevel, and account status still valid?
8. Are there revoke flags, session versions, global not-before timestamps, or rotation states?
9. Did the backend verify resource permissions?
10. On logout, was revocation committed before returning success?
11. Across tabs/nodes, could stale reads or late refreshes resurrect the session?
12. Did cookie deletion match exact name/Domain/Path/prefix/partition?
13. With SSO/remember-me, did another credential auto-login again?
14. For personal responses, are cache policy/Cache-Control/Vary/CDN accurate?
15. For cross-origin requests, do credentials/CORS/SameSite match?
16. On gateway/transport errors, is there an HTTP status; did the operation commit?
17. Record only **redacted metadata and correlation IDs**, never real SIDs/tokens.

## 31. Self-check questions

**Q1.** Are a session cookie and a server-side session the same thing?

*Answer:* No. One is a browser-side cookie storage lifetime; the other is an authentication record managed by the backend.

**Q2.** Does `Cookie: sid=R2` mean authentication succeeded?

*Answer:* Not necessarily. The server must look up, check expiry/revocation/identity, and check permissions.

**Q3.** Why not generate SIDs from user ID + timestamp?

*Answer:* Predictable and low entropy; SIDs are typically bearer credentials requiring a CSPRNG.

**Q4.** Should a server session be created on every public GET?

*Answer:* Not by default; create only when business logic needs state to avoid wasted storage/cookies.

**Q5.** Should an anonymous SID be kept unchanged after login?

*Answer:* No. Regenerate/rotate it to prevent session fixation.

**Q6.** Are authentication success and authorization success the same?

*Answer:* No. Having an identity still requires checking permissions per resource/operation.

**Q7.** Does `Max-Age=604800` force the server to accept an SID for 7 days?

*Answer:* No. Backend TTL, absolute deadlines, and revocation are independent.

**Q8.** Is a session cookie guaranteed to vanish when closing one tab?

*Answer:* No. Browsing sessions and session restore depend on the browser.

**Q9.** How do idle timeout and absolute timeout differ?

*Answer:* Idle tracks recognized activity; absolute caps total age even under continuous activity.

**Q10.** Does a GET carrying an SID automatically extend the server session?

*Answer:* No. The backend must explicitly refresh per policy.

**Q11.** Does refreshing Redis TTL automatically extend cookie Max-Age?

*Answer:* No; a new Set-Cookie response is needed to renew a persistent cookie.

**Q12.** Is rotating an SID the same as refreshing TTL?

*Answer:* No. Rotation replaces the credential; refreshing updates the deadline.

**Q13.** Why can background polling render an idle timeout useless?

*Answer:* If every poll counts as activity, the session never goes idle; use qualified activity and an absolute cap.

**Q14.** Why must logout revoke server-side?

*Answer:* So the SID stops working everywhere, even if copied to another client.

**Q15.** Does clearing a browser cookie alone log out all devices?

*Answer:* No. Backend user-level revoke-all is needed.

**Q16.** Does `Set-Cookie: sid=; Path=/` guarantee cookie deletion?

*Answer:* No. An empty value is not an expiry; `Max-Age=0`/past Expires and matching scope are required.

**Q17.** Does deleting `Path=/` guarantee deleting a `Path=/app` cookie?

*Answer:* No. Path scope must match the stored cookie.

**Q18.** What does the `__Host-` prefix require when deleting?

*Answer:* Secure, Path=/, and no Domain on Set-Cookie in prefix-aware browsers.

**Q19.** Can the frontend reliably delete an HttpOnly SID via `document.cookie`?

*Answer:* No. Call the logout endpoint and let the server emit the deleting Set-Cookie.

**Q20.** Why not use `GET /logout`?

*Answer:* Logout is state-changing; GET must stay safe, and GET logout is vulnerable to link previews/prefetching/logout CSRF.

**Q21.** Should calling logout twice revive the session?

*Answer:* No. Revocation must be monotonic/one-way; repeated logouts never restore credentials.

**Q22.** If logout returns `204`, does the response have a JSON body?

*Answer:* No. `204 No Content` has no response body.

**Q23.** Does logging out of an app automatically log out of the OIDC IdP?

*Answer:* No. Application logout, IdP logout, and federated logout are distinct flows.

**Q24.** Does resetting a password automatically revoke sessions via HTTP?

*Answer:* No. The application must enforce its security policy and validators.

**Q25.** When multiple instances use local RAM, why do requests to another node return `401`?

*Answer:* The other node lacks the record; a shared store/replication or sticky routing is needed.

**Q26.** Does sticky routing prevent session loss if a node crashes?

*Answer:* No. Process-local state is still lost during failover.

**Q27.** Why do refresh and logout need coordination?

*Answer:* To stop a refresh reading an old record and writing it back as valid after revocation.

**Q28.** Does logout automatically roll back an earlier committed database transaction?

*Answer:* No. Define consistency/transaction checks for in-flight operations.

**Q29.** Are Secure and HttpOnly cookies enough to stop CSRF?

*Answer:* No. Browsers still automatically attach credentials; SameSite/CSRF/Origin controls are needed.

**Q30.** Can an XSS script trigger requests even if it cannot read the HttpOnly SID?

*Answer:* Yes. The browser can still attach cookies to script-initiated requests.

**Q31.** What does an SPA calling a cross-origin sibling API need for the browser to send API cookies?

*Answer:* Cookie owned by the right API host/scope, Fetch `credentials: "include"`, and permitting cookie/security policies.

**Q32.** Does a CORS error after a logout POST prove the backend did not revoke?

*Answer:* No. The server may have processed it while blocking the browser from reading the response.

**Q33.** How do `401` and `403` differ in the session lifecycle?

*Answer:* `401` usually means missing valid credentials; `403` means caller is identified yet lacks permission.

**Q34.** During a session store outage, should guessed/cached SIDs be allowed through?

*Answer:* Never arbitrarily. Design fail-closed with a clear consistency/threat model.

**Q35.** Does Java `request.getSession(false)` create a new session?

*Answer:* No. It returns `null` if no session exists.

**Q36.** What unit does `setMaxInactiveInterval(1800)` use?

*Answer:* Seconds; 1,800 seconds = 30 minutes.

**Q37.** A cookie exists in browser Storage yet the backend returns `401`; can that be right behavior?

*Answer:* Yes. The SID expired/was revoked or does not exist; cookie existence does not prove auth.

**Q38.** Can a QUIC connection ID replace a login SID?

*Answer:* No. Session identity belongs to the application, not a connection ID.

**Q39.** Is cookie `Max-Age` the same as `Cache-Control max-age`?

*Answer:* No. Cookie storage, HTTP response freshness, and server session TTL are separate.

**Q40.** An order-creation POST times out and is retried with the same SID; does that prevent duplicate orders?

*Answer:* No. Idempotency keys/operation reconciliation and constraints are needed.

## 32. Key takeaways

**Create sessions** only when business workflows need state; **create authenticated sessions** after credentials are verified and an SID is securely generated/rotated. Browsers retain only an opaque SID in an eligible cookie; the backend owns the record, expiry, revocation, and authorization. A Cookie request carrying an SID is never enough to grant permissions without server verification.

**Expiration** has multiple layers: browser cookie `Max-Age`/`Expires`, server idle/absolute deadlines, token `exp`, and security revocation. These lifecycles do not auto-extend or delete one another. For critical sessions, enforce absolute caps, qualified activity, and multi-tab/race-handling policies.

**Logout** is a state-changing operation: use an appropriate method (typically POST), enforce CSRF defense, **revoke the SID on the backend**, emit an expiring `Set-Cookie` with matching name/Path/Domain/partition/prefix, and clear auth UI state. Current-session logout differs from revoke-all and from IdP/federated logout. Revocations must never be resurrected by late refresh requests.

**In distributed systems**, ensure session store consistency/replication/atomicity and fail-closed behavior; never trust sticky routing as a guarantee. On every request, verify session and permissions; on `401`/`403`, CORS/`502`/`504`, or DNS/TLS errors, diagnose by layer instead of guessing everything is an expired cookie. SIDs are not idempotency keys for business POSTs.

The most effective debugging flow is **request method/URL → Set-Cookie response → browser jar/blocked reason → Cookie request → session lookup → idle/absolute/revoke → authorization → status/body/redirect/cache**; record only redacted metadata, never logging real SIDs. This lets you analyze login/logout systems as an end-to-end HTTP request–response journey rather than merely checking whether a cookie is visible or missing.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie/Cookie, Domain/Path, Max-Age/Expires, Secure/HttpOnly.
- [HTTPbis — draft-ietf-httpbis-rfc6265bis](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): updated cookie/SameSite algorithms; check current version when implementing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, safe/idempotent semantics, authentication/statuses, and redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, private/no-store, shared caches.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): token `exp`/`nbf` and claims.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): session/persistent cookies, browser lifecycle.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): flags, cookie deletion, prefixes, expiry, and SameSite.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, forbidden response headers.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): HttpSession, invalidation, and cookie/session config.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): Java 11+ HTTP client.
- [Java SE — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): secure SID generation source.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, fixation, rotation, timeouts, and logout.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, login security, and logout policies.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF on login/logout and unsafe operations.
- [OWASP — XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): XSS defenses complementing HttpOnly.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP semantics independent of connection/session.
