# Server-Side Sessions and Identifiers Stored in Cookies

HTTP operates via independent **request–response** exchanges. In a web system with login, the server needs to recognize whether different requests belong to **an issued authenticated session**. A very common architecture **stores session state on the server** (*server-side session*) and puts only **an unpredictable session identifier** (*session ID*, abbreviated **SID**) into the browser's cookie. When the browser sends the cookie on the next request, the server looks up the SID in the session store, verifies the session is still valid, and then checks the caller's permissions.

Example:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

A subsequent request may be:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-session-id

```

The server looks up a corresponding record in the store:

```text
SID: opaque-random-session-id
  -> userId: u42
     authenticatedAt: ...
     lastActivityAt: ...
     absoluteExpiresAt: ...
     revoked: false
     authenticationLevel: ...
```

**The SID in the cookie is not the entire session record.** It is a *handle* referencing server-controlled state. A browser might hold an expired SID or send a forged SID; **the presence of `Cookie` does not prove login, does not prove permission, and does not obligate the server to accept the request**.

This lesson belongs to the **Cookies and State** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's goal is understanding the complete HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing reading messages, analyzing caching, redirects, content negotiation, and transport errors for semantically accurate client–server communication. The direct topic here is **storing identifiers in cookies and managing session state on the server**, including security and HTTP-layer effects.

After this lesson, you will be able to:

1. Distinguish `session cookie`, `session ID`, and `server-side session`, avoiding confusing cookie expiration with session expiration.
2. Describe the complete **login → Set-Cookie → Cookie → session lookup → authorization → logout** flow.
3. Explain how to generate **high-entropy** SIDs, why they usually need to be opaque values, and why they must not contain user IDs/roles.
4. Configure `Secure`, `HttpOnly`, `SameSite`, `Path`/`Domain`, and `Max-Age`/`Expires` for their right purposes.
5. Distinguish **session fixation**, **session hijacking**, **CSRF**, **XSS**, and their corresponding mitigations.
6. Design idle/absolute timeouts, session rotation, revocation, multi-device sessions, and secure logout.
7. Understand storing sessions in process memory, Redis/databases, sticky sessions, and concurrency issues when scaling across servers.
8. Diagnose `401`, `403`, CORS, redirects, caches/CDNs, and network failures without blindly blaming cookies.
9. Observe with browser DevTools, cURL, and Java `HttpClient`/Jakarta Servlet without exposing real SIDs.
10. Contrast server-side sessions with tokens/JWTs and long-lived login patterns.

## 1. Stateless HTTP and the concept of session state

HTTP defines the semantics of a request and response, yet **does not automatically provide a mandatory user login session**. A server can serve public pages from the URL alone, or require a credential to access private resources.

Several kinds of state commonly appear:

| State Type | Example | Primarily Managed By |
|---|---|---|
| **Cookie jar** | `sid=opaque-id`, `locale=vi` | Browser/HTTP client |
| **Server-side authentication session** | User ID, login timestamp, expiry, revoke flag | Server/session store |
| **Business state** | Orders, records, carts, workflows | Business database |
| **HTTP cache entry** | Fresh GET response | Browser cache, proxy, CDN |
| **TLS/QUIC connection state** | Keys, connection IDs | Transport endpoints |
| **UI state** | Active tab, unsaved form data | Frontend/UI layer |

**These states are independent.** Having a cookie does not mean a user session exists; having an open HTTP/2 connection does not prove a user is logged in.

### 1.1. Why use server-side sessions?

Suppose a user visits their account page, then creates an order:

```text
GET /account
POST /orders
GET /orders/42
POST /logout
```

The app needs to identify the caller on each request. By keeping the SID in a cookie and the session record on the server, the backend can:

- Revoke a session immediately from the server side.
- Adjust timeout policies or require reauthentication.
- Track login timestamps, authentication levels, or devices per policy.
- Bind a credential to a verified identity.
- Avoid putting all identity/permission data into cookies.
- Manage independent sessions across multiple devices.

The trade-off is that each authenticated request normally accesses the session store or a trusted state-verification/caching mechanism.

### 1.2. Server-side session does not mean "every request hits the same process"

A session can be stored in one process's RAM, a distributed cache, a database, or a centralized session service. **Storage location does not define the concept**: server-side session means **the server controls the state used to verify the session** rather than relying solely on a plaintext value asserted by the client.

## 2. An SID is an opaque handle, not a user ID or permission

An SID should be an **unpredictable string generated by a cryptographic random source**, with sufficient length and entropy per security design. It must not expose predictable structure such as account numbers, email addresses, or timestamps combined with counters.

Illustrative example:

```text
RIGHT MINDSET:
  sid = random(128+ bits)
  store[hash(sid)] -> SessionRecord(userId, expiry, revocation, ...)

WRONG:
  sid = "user-" + userId
  sid = "admin-" + timestamp
  sid = sequentialCounter
```

The notation `random(128+ bits)` expresses only the entropy requirement; production code must use the platform's **CSPRNG** and an encoding compatible with cookie syntax. A **128-bit** random value takes roughly **22 unpadded Base64url characters**; 256 bits takes roughly **43 characters**. Encoding does not create entropy; entropy comes from the initial random bytes.

### 2.1. SIDs typically carry bearer-credential semantics

In many systems, **anyone holding a valid SID can present it and claim the corresponding rights** until the session expires/is revoked, subject to additional security checks. Thus SIDs must be treated as **secrets**, not harmless public identifiers.

### 2.2. Never embed roles or passwords in an SID

Wrong:

```http
Set-Cookie: sid=user42-admin-password123; Path=/
```

Even with `HttpOnly` and `Secure`, cookies can still appear in logs or be accessed on a compromised client/device. `HttpOnly` does not encrypt the value, and `Secure` does not encrypt cookies on disk. **Keep the SID opaque, and store identity/authorization data on the server** or look it up from a verified authorization source.

### 2.3. Should SIDs be hashed in the session store?

A system can use a **cryptographic hash of the SID** as the lookup key to limit damage if store data is read unauthorized. If the SID has high entropy, an appropriate hash avoids storing the raw bearer credential where it could leak. However, this carries lookup, rotation, and operational trade-offs; **it does not replace database access controls, connection encryption, and revocation**.

```text
Browser cookie: sid = R (secret, random)
Server lookup: hash(R) -> sessionRecord
```

Never rely on a simple hash function to "make an SID unpredictable" when the input source has low entropy; generate unpredictable SIDs **from the start**.

## 3. Two storage locations and two header directions

In the core architecture:

```mermaid
flowchart LR
    B["Browser cookie jar: sid=R"] -->|"HTTPS GET /account + Cookie: sid=R"| A["Application server"]
    A -->|"lookup hash(R) or R"| S["Session store"]
    S -->|"userId, expiry, revoked"| A
    A -->|"Verify identity and resource permissions"| D["Domain data"]
    A -->|"HTTP response"| B
```

**`Set-Cookie`** is sent by the server in a **response** to instruct the user agent to create/update/delete a cookie. **`Cookie`** travels in a **request**, carrying name/value pairs chosen by the user agent based on URL and policies.

### 3.1. Cookie-setting response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

{"authenticated":true}
```

### 3.2. Subsequent request sending back the cookie

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-id

```

**Request `Cookie` does not carry `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, or `Expires` as attributes.** The browser evaluates those metadata fields before sending. A custom HTTP client can send an invalid SID, so the server must never trust the header's mere presence.

### 3.3. Why not fold multiple Set-Cookie headers?

Correct:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Secure; Max-Age=2592000; SameSite=Lax
```

Do not combine into a single comma-separated response field. `Set-Cookie` differs from standard HTTP list headers; `Expires` even contains a comma inside its date syntax.

## 4. Complete login flow: request, session creation, and redirect

Suppose the user opens the website over HTTPS.

### 4.1. Sending credentials for authentication

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json

{"username":"student","password":"demo-only"}
```

This uses **synthetic data** for illustration, not recommending putting passwords in real source code examples. Production systems require TLS, brute-force protection, risk-based MFA, and proper secret management.

### 4.2. Server verifies and creates the session

After verifying credentials, the server essentially performs:

```text
1. Verify identity.
2. Prevent session fixation (invalidate/rotate old SID).
3. Generate unpredictable SID via CSPRNG.
4. Persist session record with user ID, creation time, idle/absolute expiry.
5. Emit Set-Cookie with Secure + HttpOnly + SameSite + tight scope.
6. Return success response; optionally redirect to /account.
```

Example response:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

`303 See Other` fits the **Post/Redirect/Get** pattern: after POST, the client navigates via GET to the result page. Cookies can also be processed by user agents on **3xx responses**, without waiting for a 200 response.

### 4.3. Browser sends the cookie on the next request

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id
Accept: text/html

```

Backend:

1. Parse `Cookie` carefully.
2. Look up SID/session store.
3. Verify the session exists, is unexpired, and is not revoked.
4. Verify the identity's permission to read `/account`.
5. Return the appropriate response.

If the session is valid and authorized:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store

<html><body>Your account</body></html>
```

### 4.4. Why doesn't the frontend need to read the SID?

`HttpOnly` cookies are attached automatically by the browser on eligible requests. JavaScript can call `GET /api/me` and receive a **verified profile**. There is no need to echo the SID in JSON or store it in `localStorage` just to make fetch work.

## 5. Distinguishing cookie lifetime from session record lifetime

The two clocks are normally independent:

| Concept | Where It Applies | Example |
|---|---|---|
| **Session cookie** | Browser without valid persistent expiry | `Set-Cookie: sid=R; Path=/` |
| **Persistent cookie** | Browser with `Max-Age`/`Expires` | `Max-Age=604800`, roughly 7 days |
| **Server idle timeout** | Session store | Expires after 30 minutes of inactivity |
| **Server absolute timeout** | Session store | Expires 12 hours after login |
| **Explicit revocation** | Server | Logout, password reset, security incident |
| **Authentication level/step-up expiry** | Server | MFA stale for sensitive transaction |

### 5.1. Cookie alive yet session expired

Example:

```http
Set-Cookie: sid=R; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

The browser asks to hold the cookie for ~7 days. Yet the backend may enforce a 30-minute idle timeout. After 2 days, the browser can still send `Cookie: sid=R`, yet the server finds no valid session in the store and returns `401` or redirects to login.

**Never treat `Max-Age` as the authoritative source of session validity.**

### 5.2. Session store entry remains yet cookie was deleted

If the browser clears site data or the cookie expires early, the server may still have the session record. The browser stops sending that SID, so requests lack credentials and normally require logging in again. The server should run cleanup/TTL to avoid retaining unneeded records.

### 5.3. Session cookies can be restored by the browser

A cookie without a valid `Max-Age`/`Expires` is a **session cookie**, yet browsers can restore it when session restore is enabled. Never rely on "closing a tab/browser" to end a server-side session. Server-side timeouts and revocation are required.

## 6. SID security: randomness, secrecy, and lifecycle

A strong SID must be:

- Generated via **CSPRNG** on the server; unpredictable from user ID, timestamp, or sequence.
- Sufficiently high entropy for the threat model—modern designs typically aim for **at least 128 bits of random entropy** for new SIDs.
- Encoded safely for cookie syntax, e.g., unpadded Base64url or hex; **encoding does not add entropy**.
- Bounded to a reasonable lifetime; revocable and rotatable.
- Never placed in URL queries, referrers, public HTML, or unprotected logs.
- Never returned by a JSON endpoint just so frontend scripts can read it back.
- Paired with appropriate rate limits/monitoring/step-up authentication.
- Verified on **every protected request**, never trusting a client-sent `authenticated=true` cookie.

### 6.1. Base64url, hex, and entropy

| Source | Reference Encoding | Unpredictability |
|---|---|---|
| 16 random bytes from CSPRNG | 32 hex chars or ~22 Base64url chars | 128 bits of entropy |
| 32 random bytes from CSPRNG | 64 hex chars or ~43 Base64url chars | 256 bits of entropy |
| `user42-2026-11-29` | Readable string | Insufficient secrecy |
| Timestamp + counter | Guessable | Unsuitable for SIDs |

Cookie size is also constrained by user agents and HTTP header limits; SIDs are typically **short and opaque**, rather than holding full session state.

### 6.2. Tight cookie scope as additional defense

For `__Host-sid`, prefix-aware browsers require **Secure, `Path=/`, and no Domain** set from a secure origin. This prevents sharing the SID with unneeded sibling subdomains. Still, **prefixes do not create signatures** and do not replace server validation.

## 7. Session fixation: attacker fixes SID before user logs in

**Session fixation** happens when an attacker gets a victim to use a known SID, and after the victim logs in, the system **keeps associating that same SID with the authenticated session** without rotating. The attacker can then try reusing that SID to hijack access.

Failure flow example:

```text
1. Attacker causes victim's browser to carry SID=A.
2. Victim logs in.
3. Server keeps SID=A and flips session A to authenticated.
4. Attacker reuses A because they already knew that SID beforehand.
```

**Primary mitigation: rotate/regenerate the SID upon login**, after privilege escalation, or on authentication-level changes per policy.

### 7.1. Never "upgrade" an unchanged anonymous SID

Flawed logic:

```text
session = lookup(request.cookie.sid)
if passwordCorrect:
    session.userId = u42
    // KEEPS SAME SID if one already existed pre-login.
```

Better:

```text
if passwordCorrect:
    invalidateOrRotateOldSession()
    newSid = secureRandom()
    store[newSid] = authenticatedSession(u42, ...)
    Set-Cookie: sid=newSid; Secure; HttpOnly; SameSite=Lax; Path=/
```

In frameworks, use dedicated session-ID replacement APIs rather than manually emitting extra SID cookies out of sync with the session store.

### 7.2. Do not rotate only at logout

Rotating at login is the vital control **before the session gains privileges**. Changing the cookie only on logout is too late to stop an SID fixed before/during login.

## 8. Session hijacking: attacker steals a valid SID

Unlike fixation, **session hijacking** happens when an attacker obtains a valid SID after the session is authenticated—for instance from logs, misconfigured site/cookie scope, a compromised device, XSS reading a non-HttpOnly cookie, or plain HTTP traffic lacking TLS.

### 8.1. Mitigation layers

1. `Secure` and HTTPS/TLS with certificate validation.
2. `HttpOnly` reducing direct script SID reads.
3. `SameSite=Lax` or `Strict` per flow, combined with CSRF controls.
4. Host-only cookies, avoiding broad `Domain`; `__Host-` where suitable.
5. Never logging Cookie/Set-Cookie/Authorization; controlling telemetry/HAR files.
6. High-entropy SIDs, rotation/revocation as needed, and session expiry.
7. Reauthentication/step-up MFA for sensitive operations.
8. Limiting side effects and enforcing per-resource operation authorization.

**No cookie attribute makes an already-exposed SID useless.** An attacker holding an SID can manually send it to HTTPS endpoints; the server needs expiry/revocation/detection mechanisms.

### 8.2. Trade-offs of binding SIDs to IP or User-Agent

Hard-binding a session to IP/UA can curb certain reuse yet easily causes false logouts for mobile users, NAT/proxy users, network switches, or browser updates; meanwhile IP/UA are not secrets. Use device/risk signals only as part of a **risk-based policy**, not replacing random SIDs or login validation.

## 9. Cookie flags for server-side sessions

Session cookies should be configured to match their context:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Purpose | Cannot Do |
|---|---|---|
| `Secure` | Stops compliant browsers from sending over plain insecure HTTP | Does not encrypt cookie on disk |
| `HttpOnly` | Stops JavaScript `document.cookie`/Cookie Store API from reading SID | Does not stop XSS from calling same-origin APIs |
| `SameSite=Lax` | Restricts some cross-site requests, permits top-level safe navigations | Does not replace CSRF tokens |
| `SameSite=Strict` | Tighter cross-site navigation restriction | Does not block every same-site sibling subdomain |
| `SameSite=None; Secure` | May be needed for cross-site embedding | Third-party blocking may still block it |
| No `Domain` | Host-only cookie | Does not replace server authorization |
| `Path=/` | Broad path scope on that host; required for `__Host-` | Not a security boundary |
| `Max-Age`/`Expires` | Browser cookie lifetime | Does not replace backend session TTL |
| `__Host-` prefix | Requires Secure, Path=/, no Domain in supporting browsers | Does not require HttpOnly or verify SID |

### 9.1. Session IDs should be issued by the server

`document.cookie` is the wrong place to create HttpOnly SIDs: non-HTTP cookie APIs cannot attach HttpOnly per standard. The server or framework should emit `Set-Cookie`, while scripts call an API like `GET /api/me` to fetch verified user details.

### 9.2. Secure and localhost

Some browsers apply localhost exceptions when testing Secure/secure-context rules. Never rely on those exceptions when designing for production. Use valid HTTPS hostnames/certificates in integration environments and avoid dropping Secure to "fix" deployment issues.

## 10. Domain and Path affect where the SID is sent, not identity

If a response from `https://app.example.com` sets:

```http
Set-Cookie: sid=R; Path=/account; Secure; HttpOnly; SameSite=Lax
```

this cookie is host-only because **Domain is omitted**, and is sent only for paths like `/account` and `/account/profile` per path-match; it is not automatically sent to `/cart`, `/api/me`, or `api.example.com`.

### 10.1. Session cookies might not go to sibling APIs

`https://app.example.com` and `https://api.example.com` are usually **same-site yet cross-origin**. Same-site **does not bypass host-only matching**. For an API to receive cookies, the API can issue its own host-only cookie, or use BFF/SSO; sharing a Domain is not mandatory.

### 10.2. Domain=example.com sends the SID to multiple servers

```http
Set-Cookie: sid=R; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Strict
```

this cookie can be sent to `docs.example.com` or `preview.example.com` when eligible. **HttpOnly does not hide the SID from servers receiving Cookie**, and Strict can still be sent on same-site requests. Avoid broad credential sharing if subdomains have differing trust levels.

### 10.3. Ports are not cookie boundaries

`https://app.example.com:443` and `https://app.example.com:8443` are two origins with different ports, yet **cookies do not isolate by port like origins do**. A host-only cookie can be selected for HTTPS on both ports if other conditions match. Never use separate ports to isolate SIDs.

### 10.4. Path is not an authorization boundary by itself

`Path=/admin` does not stop a custom client from sending `Cookie: sid=R` to `/public` or forging a Cookie header over HTTP. The backend must still verify identity and operation permissions on every resource.


## 11. Idle timeout, absolute timeout, and renewal timeout

Because state resides on the server, applications can enforce multiple timeout types:

- **Idle timeout**: session expires after a policy-defined period of inactivity.
- **Absolute timeout**: even if the user remains active, the session must expire or require reauthentication after a fixed maximum duration from creation/authentication.
- **Renewal/rotation policy**: after an interval, the server may issue a new SID or require reauthentication.
- **Revocation**: session is invalidated early by logout or incident detection.

These are **server-side rules**, not attributes the browser sends in the `Cookie` header.

### 11.1. Example timeline

```text
09:00  User logs in. Server creates SID=R1.
       idle deadline = 09:30
       absolute deadline = 21:00

09:20  GET /account verified.
       Under sliding idle policy, idle deadline becomes 09:50.

09:55  GET /account.
       With no intervening valid activity, session is idle-expired.
       Browser may still send Cookie sid=R1, yet backend rejects.

20:59  User is active.
       Idle deadline can be extended, yet never past 21:00.

21:01  Session no longer valid due to absolute deadline.
       Login/reauthentication required per policy.
```

Each application selects timeouts based on risk. HTTP imposes no universal fixed 30-minute or 12-hour number.

### 11.2. "Activity" must be defined

If a website automatically polls `GET /notifications` every 10 seconds, counting every poll as user activity can keep the idle timeout alive forever. Some systems only extend on meaningful user interactions, or maintain a browser-activity deadline capped by an absolute limit.

**Never conclude the user is actively interacting merely because the `Cookie` request header appeared.**

### 11.3. Server TTL and cookie Max-Age do not auto-sync

```http
Set-Cookie: sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600
```

The cookie asks to persist for ~1 hour, while the Redis record may have a 30-minute TTL. Refreshing one side does not automatically refresh the other:

| Browser Cookie | Server Session | Outcome |
|---|---|---|
| Alive | Alive, authorized | Request can succeed |
| Alive | TTL expired | Backend rejects |
| Expired/deleted | Record remains | Request usually lacks SID |
| Alive | Revoked | Backend rejects |
| Alive yet request URL wrong Path/Domain | Alive | SID not sent on that request |

### 11.4. Clocks and time sources

Server stores can enforce TTL via infrastructure clocks, while applications store absolute deadlines. Across multiple nodes, **clock skew** can diverge validation without consistent time sources and rules. Pick an explicit policy and synchronize clocks; avoid relying solely on client-evaluated `Expires` to enforce backend deadlines.

## 12. Extending a session differs from renewing a cookie and rotating an SID

Separate **three operations**:

1. **Extend server-side session TTL**: update deadline in Redis/DB/session store.
2. **Renew browser cookie lifetime**: emit a new `Set-Cookie` response with updated `Max-Age`/`Expires`.
3. **Rotate SID**: generate credential R2, replace R1, and adjust session mapping/revocation.

Example:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Store
    B->>A: GET /api/me + Cookie sid=R1
    A->>S: Lookup R1, check idle/absolute expiry
    S-->>A: Valid
    A->>S: Extend idle TTL per policy
    opt Persistent cookie and wanting to renew browser
        A-->>B: Set-Cookie sid=R1; Max-Age=1800
    end
    A-->>B: 200 JSON profile
```

### 12.1. Renewing via Set-Cookie must be explicitly designed

If `GET /api/me` simply returns `200` without a new `Set-Cookie`, the browser does not reset Max-Age on every request. The backend can extend store TTL while the browser cookie still expires on its old schedule.

### 12.2. Rotation and in-flight requests

Suppose tab A receives new SID R2 while tab B already sent a request with R1. If the server revokes R1 immediately, tab B can get `401` even though the user was active. Systems need a concurrency strategy:

- Control when rotation happens and when clients receive Set-Cookie.
- Never allow both R1 and R2 to extend privileges indefinitely.
- Consider a **strictly bounded grace interval** or transition state check if your threat model permits.
- Prevent older responses arriving out of order from overwriting the newer cookie.
- For sensitive operations, prioritize security correctness and clear auth flows over "masking every 401."

HTTP provides no guarantee that responses across multiple tabs arrive in business order.

### 12.3. Unconditional repeated refreshing has downsides

Emitting `Set-Cookie` and extending session TTL on every background poll adds load, defeats idle timeouts, creates races, and interferes with caches/proxies. Define qualified activity and refresh thresholds (e.g., near deadline, after user interaction, based on trust level).

## 13. Logout: deleting cookies and revoking sessions are two separate tasks

Proper logout requires **server-side invalidation** plus instructing the client to drop the cookie in the matching scope.

Illustrative request:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1
Origin: https://app.example.com

```

Server:

1. Identify/locate the SID if present, and revoke or delete the corresponding record.
2. Ensure session invalidation applies across all required nodes.
3. Emit an expiring `Set-Cookie` matching name/Path/Domain/partition context and prefix rules.
4. Return an appropriate response, e.g., `204 No Content` or `303 See Other` to login, forbidding sensitive caching.

Example:

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

### 13.1. Why is deleting only the cookie insufficient?

If SID R1 was copied to another client, clearing R1 in the primary browser does not stop the other client from using it. **The server must mark/remove the session record**, or check revocation per architecture.

### 13.2. Why is deleting only the session record insufficient for UX?

If the browser keeps cookie R1, it keeps sending a dead SID to the server, causing repeated `401`s. The cookie-deletion directive stops the client from sending the stale credential; also clear frontend auth state and any cached sensitive UI data.

### 13.3. Deleting with the wrong scope fails to remove the cookie

If the cookie originally had `Path=/app`, deleting with `Path=/` targets a different cookie and leaves the old one behind. If `Domain=example.com` was used, match that domain scope. For `__Host-`, deletion still requires `Secure`, `Path=/`, and **no Domain**.

### 13.4. Logout also needs CSRF consideration

Logout endpoints mutate state. External pages triggering logout cause **logout CSRF** or disrupt workflows. Use an appropriate method and Origin/CSRF protections; never bind sensitive actions to GET merely for click convenience.

## 14. Multiple devices, multiple tabs, and "log out everywhere"

One user can hold multiple server-side sessions:

```text
user u42
  session R1 -> laptop Chrome  (valid)
  session R2 -> mobile Safari  (valid)
  session R3 -> tablet browser (revoked)
```

**Each browser/profile's cookie jar holds its own SID** per flow. User ID is the entity; SID is the specific credential for one session/device/browser.

### 14.1. Log out current session vs log out all sessions

- **Current logout:** revokes only the active SID and deletes the current browser's cookie.
- **Log out all devices:** revokes all active sessions associated with the user per policy, optionally excluding dedicated admin sessions if specified.
- **Password/MFA changes:** decide whether to revoke all, some, or none based on risk/contract.
- **Account lock:** the backend must verify account status or apply effective revocation, never trusting an active SID blindly.

### 14.2. "Log out everywhere" requires user-level lookup

If you store only `SID -> record` without a `userId -> active session IDs` index or user-level version/timestamp revocation, revoking all sessions quickly is difficult. Some architectures track a per-user **session generation** or **not-before timestamp**, rejecting sessions issued earlier. Ensure consistency and query efficiency.

### 14.3. Session lists must not trust unverified metadata

Device name, recent IP, or User-Agent can be useful on an "Active devices" screen, yet these are **observational data**, not proof of identity. Avoid exposing unnecessary IP/device details and protect permission to view/revoke sessions.

## 15. Session stores: process memory, Redis, or database

A server-side session can reside in several places:

| Storage | Pros | Risks / Notes |
|---|---|---|
| **Single application process RAM** | Simple, fast access | Lost on restart; multiple instances do not share state |
| **Distributed cache like Redis** | TTL and cross-instance sharing | Availability, replication consistency, eviction, network latency |
| **Relational database** | Durability, transactional controls | Read/write overhead, cleanup/TTL logic, indexes |
| **Centralized session/auth service** | Centralized policy management | Service/network dependency; latency/failure modes |
| **Framework-managed session abstraction** | Reduces custom bugs | Requires understanding framework store/serializer/config/security |

No HTTP rule mandates Redis. Pick a store matching scale, revocation needs, availability, and your threat model.

### 15.1. Single instance

```mermaid
flowchart LR
    B["Browser sid=R"] --> A["App instance 1"]
    A --> M["Local in-memory sessions"]
```

Easy in development, yet restarts lose sessions; if a load balancer routes the next request to another instance, that instance lacks the record. The browser still holds the cookie yet gets `401`.

### 15.2. Multiple instances sharing a store

```mermaid
flowchart LR
    B["Browser sid=R"] --> L["Load balancer"]
    L --> A1["App 1"]
    L --> A2["App 2"]
    A1 --> S["Shared session store"]
    A2 --> S
```

Both instances query the same session ID and must enforce the same expiry/revocation/authorization policy. Requests can hit different nodes without losing login due to local process state.

### 15.3. Sticky sessions are an option with trade-offs

A load balancer can use **session affinity/sticky routing** to send a browser's requests to the same backend. This allows process-local sessions in certain architectures, yet creates issues on node death, scaling, and rolling deploys. **Sticky routing cookies also have their own semantics** and are not necessarily the application SID itself.

When clean revocation and failover matter, a shared store usually fits better, though replication/consistency must still be evaluated.

### 15.4. Never let the session store become an SID leak source

Protect store access, use TLS/mTLS where appropriate, encrypt secrets/sensitive data if needed, audit, secure backups, and limit logging. Avoid serializing bloated objects containing passwords, full card numbers, or unnecessary data into session records.

## 16. Concurrency and consistency in session stores

Two concurrent requests from one user can interleave:

```text
Tab A: GET /account         -> reads session R1
Tab B: POST /logout         -> revokes R1
Tab A: continues processing -> still allowed to return data?
```

**HTTP guarantees no simple ordering.** If the authorization check occurs before revocation, an in-flight request might finish after logout. Systems must define their target consistency; for sensitive transactions, re-checking or managing transaction/authorization close to commit may be necessary.

### 16.1. Race between refresh and revoke

```mermaid
sequenceDiagram
    participant A as Refresh request
    participant S as Session Store
    participant B as Logout
    A->>S: Read SID=R1 (valid)
    B->>S: Revoke/delete R1
    S-->>B: Revoke complete
    A->>S: Write extended TTL for R1?
    Note over S: Must not accidentally resurrect revoked session
```

If refresh logic reads then writes without atomic checks, it can **recreate or extend a logged-out session**. Use atomic compare-and-update or a monotonic revocation model:

- In Redis, use appropriate primitives/transactions/scripts for **atomic status checking and extension**.
- Never let a stale request's "cache write" resurrect a revoked SID.
- Define ordering of expiry/rotation when concurrent requests arrive.
- Different applications may tolerate different consistency levels, yet sensitive transactions must be protected.

### 16.2. Eviction does not equal idle timeout

A Redis key can be evicted due to memory pressure, restarts, or cache failover—not because the user hit an idle timeout. When the session record disappears, the backend must ask the user to log in again. Monitor store health, memory policies, persistence, and failover.

### 16.3. Never use sessions in place of business transactions

Operations like creating orders, deducting inventory, or processing payments need **database transactions**, idempotency/unique constraints, and domain authorization. Sessions identify the caller and context; they do not guarantee atomic commits or exactly-once execution.

## 17. SPA frontends and cross-origin APIs: which host owns the cookie?

Example:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

If the API manages its own session authentication, a valid flow lets **the API issue a host-only cookie belonging to the API host**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

This response must come from `https://api.example.com` under conditions where the user agent accepts cookies. When the frontend calls the API:

```javascript
const response = await fetch("https://api.example.com/me", {
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // Missing or session not recognized by API.
} else if (response.ok) {
  const me = await response.json();
  console.log(me.displayName);
}
```

### 17.1. Same-site differs from same-origin

Two HTTPS subdomains sharing a registrable domain are normally **same-site yet cross-origin**. A `SameSite=Lax` cookie can be sent because the request is classified same-site, yet `fetch`'s default `same-origin` credentials mode blocks cross-origin credentials in that scenario. `credentials: "include"` is required **when wanting the browser to consider sending cross-origin cookies**.

### 17.2. API needs CORS so the frontend can read responses

Example response allowing a specific origin:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` to let scripts read credentialed responses under standard CORS. **Successful CORS does not prove the SID is valid or the caller is authorized**; the API still checks session and authorization.

### 17.3. SameSite, Secure, and policies still govern sending

`credentials: "include"` does not override host-only/Domain, Path, Secure, SameSite, expiry, partitioning, or third-party cookie blocking. If the SID belongs only to `app.example.com`, it will not travel to `api.example.com` just because they are same-site. Never switch every cookie to `Domain=example.com` merely to "fix" a CORS issue.

### 17.4. Preflight does not count as a login session

A succeeding `OPTIONS` CORS preflight permits the actual request, yet **does not prove a login session exists or PATCH/POST permissions are granted**. Preflight cache `Access-Control-Max-Age` differs from cookie `Max-Age` and server-side session TTL.

## 18. CSRF: session cookies are ambient credentials

Browsers automatically attach SID cookies to eligible requests. Attackers do not need to read the SID if they can trick the browser into firing a request to a sensitive endpoint; that is the core of **CSRF**.

### 18.1. SameSite mitigates some cases, does not replace CSRF protection

`SameSite=Lax`/`Strict` cookies limit cross-site requests, yet:

- Lax can be sent on **top-level cross-site GET navigations**; GET must remain safe.
- Cookies omitting SameSite can trigger compatibility relaxation in some browsers.
- A same-site yet lower-trust subdomain can issue **same-site requests**.
- Some flows require `SameSite=None`.
- Same-origin XSS bypasses many origin-only layers.

### 18.2. Protecting unsafe methods

- Use **CSRF tokens** or equivalent measures suited to your authentication model.
- Check `Origin`, `Referer`, or Fetch Metadata where sensible.
- Never use GET to change emails, cancel orders, or mutate state with unsafe side effects.
- Check user permissions for each resource rather than relying solely on "has SID."
- Never treat CORS as a general anti-CSRF defense.

### 18.3. A CSRF token is not an SID

An application can keep the SID in an HttpOnly cookie while delivering a CSRF token via HTML/JSON or a safe channel for JS to include on unsafe requests. **You do not need to drop HttpOnly on the SID for the frontend to read and send a CSRF token.**

## 19. XSS: HttpOnly curbs direct SID reads, yet does not stop session riding

If a session cookie lacks HttpOnly, XSS can read `document.cookie` and exfiltrate the SID. `HttpOnly` prevents page scripts from reading the SID via ordinary cookie APIs.

However, XSS **can still call `fetch("/api/me")` or a state-mutating API**, and the browser automatically attaches the HttpOnly SID when eligible. Same-origin malicious script can also read responses allowed by the web security model. Therefore:

1. Prevent XSS with context-aware output encoding/escaping and DOM-injection controls.
2. Use CSP and Trusted Types as defense in depth where suitable.
3. Enforce server authorization and least privilege.
4. Avoid returning SIDs or sensitive tokens unnecessarily in JSON responses.
5. Gate sensitive actions with reauthentication/MFA when needed.
6. Never use `HttpOnly` to claim "all session data is safe."

### 19.1. Never expose raw server-side session records to the browser

If a session object stores internal metadata, downstream access tokens, or business flags, the backend should return a **minimal representation** through verified APIs rather than serializing the whole `SessionRecord` to JSON.

## 20. Redirects, SSO, and BFF in a server-side session architecture

### 20.1. Login redirects

A login response can be:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax

```

The browser processes `Set-Cookie` on 303 per policy and follows GET to `/account`; the new request selects cookies by destination URL/context. Never assume cookies are only stored on `200`.

### 20.2. SSO is not sharing one SID across every host

An Identity Provider at `auth.example.com` has its own host-only session cookie, while `app.example.com` creates its own **application session** after completing a verified auth flow like OIDC authorization code per configuration. The IdP's host-only cookie **does not automatically travel to app**, even though same-site.

OAuth/OIDC callbacks must still verify `state`, PKCE/nonce as required, redirect URI, token validation, and related constraints. `SameSite=Lax` fits top-level GET callbacks; cross-site POST callbacks need separate correlation/CSRF design.

### 20.3. Backend for Frontend

A BFF on the frontend host can accept HttpOnly SIDs on browser requests, look up sessions on the server, and call internal APIs with server-to-server tokens. The browser never holds downstream service tokens directly.

```mermaid
flowchart LR
    B["Browser: app.example.com + HttpOnly SID"] -->|"Same-origin HTTPS request"| F["BFF app.example.com"]
    F -->|"Validate session R1"| S["Session store"]
    F -->|"Authorized server-to-server request"| A["Backend APIs"]
    A --> F
    F -->|"Permission-filtered JSON"| B
```

A BFF avoids some CORS complexity and frontend token exposure, yet **does not eliminate XSS/CSRF, does not replace backend authorization, and does not waive cache controls**.

### 20.4. 307/308 redirects and credentials

`307`/`308` preserve method/body when followed; if a login POST carrying a password receives a redirect to an untrusted URL or HTTP downgrade, auto-following clients can **resend sensitive data**. Never rely on HttpOnly cookies to protect POST bodies from dangerous redirects. Check target URIs and client redirect policies.


## 21. Java SecureRandom: generating unpredictable SIDs when building a session manager

**If your framework already generates secure session IDs, prefer its built-in mechanism and avoid issuing a duplicate colliding SID.** The following example illustrates random byte generation for **a custom-designed session manager**:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SessionIdGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SessionIdGenerator() {}

    public static String newId() {
        byte[] bytes = new byte[32]; // 256 random bits.
        RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args) {
        String id = newId();

        // NEVER print real SIDs in production logs.
        System.out.println("Length: " + id.length()); // Typically 43.
    }
}
```

### 21.1. Why not use Random or timestamps?

`java.util.Random` is not designed for authentication secrets. Timestamps, thread IDs, IP addresses, or sequences lack secret entropy. `SecureRandom` generates unpredictable bytes using platform mechanisms; Base64url merely encodes bytes safely for cookie values.

### 21.2. Never put SIDs in URLs

Never create links like:

```text
https://app.example.com/account?sid=secret-session-id
```

SIDs in URLs can leak via browser history, logs, analytics, referrers in some cases, screenshots, and shared links. Use secure cookies or an appropriate auth mechanism; never put SIDs in queries just to debug.

### 21.3. Writing to the store safely

After generating an SID:

```text
sid = secureRandom()
record = {userId, createdAt, idleExpiresAt, absoluteExpiresAt, revoked=false}
store[H(sid)] = record, with appropriate TTL
Set-Cookie: __Host-sid=sid; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is **pseudocode**, not executable Redis commands. `H` is a chosen cryptographic hash; storing hashed SIDs is an architectural choice. The server must handle rare collisions, store failures, write durability, expiry, atomic invalidation, and key management if required.

## 22. Jakarta Servlet: using HttpSession instead of concatenating Cookies manually

In Jakarta Servlet, the `HttpSession` API provides a server-side session abstraction, normally bound to a container-managed `JSESSIONID` cookie. The helper below **only illustrates what runs after credentials have been verified by an auth service**, not a complete production login servlet:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public final class ServletSessionLifecycle {
    private ServletSessionLifecycle() {}

    // Call ONLY AFTER the auth service verified identity.
    public static void onLoginSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            String verifiedUserId) {

        // Avoid upgrading an anonymous/pre-login SID into an authenticated SID.
        HttpSession oldSession = request.getSession(false);
        if (oldSession != null) {
            oldSession.invalidate();
        }

        // Create new session; container manages session ID/cookie.
        HttpSession session = request.getSession(true);
        session.setAttribute("authenticatedUserId", verifiedUserId);
        session.setMaxInactiveInterval(1800); // Seconds: 30-min idle.

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    public static void writeProfile(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        // false: do not create a new session when the user is unauthenticated.
        HttpSession session = request.getSession(false);

        if (session == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        Object id = session.getAttribute("authenticatedUserId");

        if (!(id instanceof String)) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Still must check permissions before returning specific data.
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Authenticated user available");
    }

    public static void onLogout(
            HttpServletRequest request,
            HttpServletResponse response) {

        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate(); // Revoke session in container/store.
        }

        // Clearing JSESSIONID in browser depends on container cookie config.
        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

### 22.1. Why getSession(false) in protected endpoints?

`request.getSession(true)` creates a new session if none exists. When you only want to **check an existing session**, `getSession(false)` avoids creating floods of anonymous session records when unauthenticated bots/users call APIs. Afterward, still verify the identity/role in the session and resource permissions.

### 22.2. Preventing fixation when transitioning to authenticated

In the example, the old session is invalidated and a new session created. Another approach in Servlet 3.1+ is `request.changeSessionId()` for an existing session needing to keep valid state, after scrubbing untrusted pre-auth data. **Never retain a session ID an attacker could have controlled after login.**

### 22.3. Configuring the JSESSIONID cookie in the container

Example web application configuration in `web.xml` (illustrative Servlet session config syntax):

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

`session-timeout` here is normally in **minutes**, while `HttpSession.setMaxInactiveInterval(int)` uses **seconds**. Cookie `Path=/` may need adjustment if one host runs multiple apps with differing trust levels. `SameSite` is typically configured via container/framework features or matching APIs; never assume every Servlet container/version supports identical config.

**Never add a manual `JSESSIONID` cookie** alongside the container's cookie without full control of the session manager and path. After `invalidate()`, some containers may need an explicit cookie-deletion response depending on deployment settings; never assume `invalidate()` always removes the browser cookie everywhere.

### 22.4. Authorization remains a separate step

In `writeProfile`, the example checks only for an identity in the session—**it does not prove the caller may read a specific invoice**. For `GET /invoices/42`, check tenant/ownership/role/resource rules. Sessions identify the caller; they do not replace authorization.

### 22.5. Framework session stores can be local or distributed

`HttpSession` does not have to live in one process. For multi-instance deployments, configure appropriate framework/container clustering or distributed session stores; test failover, serialization, timeouts, and invalidation. Never assume a session cookie syncs state across backend instances automatically.

## 23. Java 11+ HttpClient: CookieManager is not a session server

A Java client can use `CookieManager` to receive and send cookies, yet this is a **client-side cookie jar** — not a server-side session store.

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

public final class ServerSessionHttpClientDemo {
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

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Never print Set-Cookie or session IDs to logs.

        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> accountResponse = client.send(
                account,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Account status: " + accountResponse.statusCode());

        if (accountResponse.statusCode() == 401) {
            System.out.println("SID missing, expired, or unrecognized.");
        } else if (accountResponse.statusCode() == 403) {
            System.out.println("Insufficient permission for resource.");
        }
    }
}
```

The example uses hypothetical URLs and does not claim endpoints exist. `HttpClient` sends `Cookie` automatically per jar and URI, yet **session validation lives on the server**. Nor should you assume `CookieManager` implements browser SameSite/third-party cookie/partition rules; Java HTTP clients are not Chrome/Safari/Firefox.

### 23.1. What does Redirect.NEVER mean?

If login returns `303`, the client in this example **does not auto-follow** `Location`. You can inspect the status/response, then issue GET to a validated trusted URI. For credentialed POSTs, auto-following 307/308 to an untrusted host can leak bodies even when the SID is HttpOnly.

### 23.2. Java does not make HttpOnly an absolute secret

`HttpOnly` is defined to restrict non-HTTP APIs from page scripts. A Java program holding a reference to a cookie object or jar can inspect its structure per program privileges. **Never assume Java clients share the same security boundaries as browser scripts.**

## 24. Practicing with cURL: cookie jars and server-session lookup

Hosts `https://app.example.com` are syntax illustrations; endpoints may not exist. Test only on **authorized labs** with test credentials. Jar files can hold SIDs; protect and securely delete them.

### 24.1. Observing the post-login response

```bash
curl -i 'https://app.example.com/login'
```

`-i` shows status, headers, and any body. Inspect `Set-Cookie`, `Cache-Control`, and `Location`. Not every GET `/login` issues an SID.

### 24.2. Sending login and saving the jar

```bash
# Lab only: username and password are synthetic data.
curl -i \
  --cookie-jar session-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually sends POST; `--cookie-jar` saves cURL-accepted cookies. **Never pass real passwords on the command line in production**, as they can leak via shell history/process lists.

### 24.3. Resending the session cookie via jar

```bash
curl -i \
  --cookie session-lab.txt \
  'https://app.example.com/account'
```

The client chooses cookies based on URI and cURL-supported rules; the server looks up the record. If cURL sends the SID and gets `401`, the session may be expired/revoked, absent on that backend instance, or invalid.

### 24.4. Observing cookie renewal

```bash
curl -i \
  --cookie session-lab.txt \
  --cookie-jar session-lab.txt \
  'https://app.example.com/account'
```

When the server sends a refreshing Set-Cookie, `--cookie-jar` updates the file with the new state after the response. If the server only refreshes Redis TTL without sending Set-Cookie, the cookie file will not change; **that is not automatically a bug**.

### 24.5. Logout and verifying the old session loses access

```bash
curl -i \
  --cookie session-lab.txt \
  --cookie-jar session-lab.txt \
  -X POST \
  'https://app.example.com/logout'
```

`-X POST` only changes the method; in real apps the endpoint may require CSRF tokens, Origin, or specific headers/bodies. This command does not guarantee logout succeeded unless the API contract is satisfied.

Then:

```bash
curl -i \
  --cookie session-lab.txt \
  'https://app.example.com/account'
```

If the server revoked the session and the browser/client cleared the cookie properly, the protected endpoint should reject unauthenticated access. **Seeing only a cookie-deletion header does not prove the server revoked the session**; inspect backend session state with authorized tools.

### 24.6. Verbose logs and cURL vs browsers

`curl -v` can print `Cookie`, `Set-Cookie`, `Authorization`, and secrets. Never share raw logs; record only cookie names/flags and redacted request IDs. cURL does not enforce CORS like a browser and does not necessarily simulate SameSite, session restore, third-party restrictions, or partitioning. A succeeding cURL request does not prove a browser inside an iframe also sends the cookie.

In Windows PowerShell 5.1, use `curl.exe` if `curl` is an alias; `\` line continuations in examples are Unix shell syntax.

## 25. Browser DevTools: inspecting Set-Cookie, Cookie, and session state

Tab names vary by browser/version, usually including **Network** and **Application/Storage → Cookies**.

1. Open Network before login, preserving logs across redirects if needed.
2. Select `POST /login` and check status, `Set-Cookie` response, `Location`, and `Cache-Control`.
3. Confirm whether the browser **accepted/stored the cookie**; check blocked reasons if rejected for Secure, SameSite, prefix, or privacy policy.
4. Check cookie name, Domain/host-only, Path, expiry, Secure, HttpOnly, and SameSite.
5. Select `GET /account` after redirect and verify whether **request Cookie** includes the SID name (never copy real values).
6. If the request lacks the SID, check host/path/scheme/SameSite/expiry/partition/credentials.
7. If the request **includes the SID** yet returns `401`, check server-side session validation, TTL, revocation, routing, store availability, and rotation.
8. If SID is sent yet `403`, check resource/tenant permissions and business policies.
9. If frontend JS omits the SID in `document.cookie`, confirm `HttpOnly`; that is likely proper security behavior.
10. If `response.headers.get("Set-Cookie")` is `null` in browser Fetch, remember Set-Cookie is a forbidden response-header name for scripts; it does not mean the browser failed to store the cookie.
11. On logout, check whether the server returned a matching-scope deletion Set-Cookie and whether protected APIs reject the old SID afterward.
12. With multiple tabs/components, check SID rotation and out-of-order responses.
13. Behind a load balancer, verify which backend handled the request using redacted correlation IDs.
14. Never screenshot/paste real SIDs into tickets/chat; record only needed metadata and mask all secrets.

### 25.1. A lab test needing no real secrets

Lab server sets:

```http
Set-Cookie: labSid=synthetic-not-authorized; Path=/; Secure; HttpOnly; SameSite=Lax
```

`document.cookie` must hide `labSid`; yet the browser can send `Cookie: labSid=synthetic-not-authorized` to matching host/path/HTTPS endpoints. The protected endpoint must still return `401` because that value **does not represent a valid session**.

### 25.2. Never guess server session state from browser cookie icons

Browser DevTools shows client cookie state, **not directly whether Redis/DB revoked the session**. To confirm, use redacted server logs/metrics or authorized admin tools, plus protected endpoint outcomes.

## 26. Caching, content negotiation, and server-side sessions

### 26.1. Personal responses must not be shared via CDNs

Request:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=R1

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

`private` restricts shared caches; `no-store` instructs caches not to store the associated request/response. **A session cookie does not automatically make a response unconditionally uncacheable**; CDN cache keys/policies must still be configured accurately so user A's data never goes to user B.

### 26.2. Cookie Max-Age and HTTP Cache-Control max-age

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`Cache-Control: max-age=60` specifies response freshness, while `Set-Cookie: Max-Age=2592000` asks the browser to store the cookie for ~30 days. Both differ from **session store TTL**. Never reuse one `max-age` number across all three because their names look alike.

### 26.3. Content negotiation can use preferences, never SIDs

A request:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi; __Host-sid=R1

```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Vietnamese Guide</body></html>
```

Choosing Vietnamese from `locale=vi` is an **application decision**; HTTP does not mandate cookies always outranking `Accept-Language`. `Vary: Cookie` causes cache fragmentation when Cookie includes per-user SIDs; consider language-specific URIs or optimized cache keys for public content.

### 26.4. Session objects do not replace business data stores

Never use a SessionRecord to store entire product lists or account histories as the long-term source of truth. Sessions should carry just enough data to identify the caller and short-term context; business data belongs in databases with proper access controls.

## 27. HTTP/1.1, HTTP/2, HTTP/3, and transport errors

| Protocol | Message Transport | Relation to Session |
|---|---|---|
| **HTTP/1.1** | Start-line, headers, body; reusable TCP connection | SID sent via Cookie per request |
| **HTTP/2** | Pseudo-headers, HEADERS/DATA frames, multiplexed streams | SID is not tied to one stream or TCP connection |
| **HTTP/3** | HTTP semantics over QUIC streams | QUIC connection ID is not a login session |
| **HTTPS/TLS** | Transport channel security | Secure cookie only restricts channel, does not verify SID |

An HTTP/2 representation:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /api/me
cookie = __Host-sid=R1
```

Session stores must never infer identity from two HTTP/2 requests sharing a stream group, socket, or QUIC connection. **Every protected request must verify credentials and permissions.**

### 27.1. HTTP statuses and transport exceptions

| Symptom | How to Read It |
|---|---|
| `401 Unauthorized` | Request lacks valid/unexpired session or needs authentication |
| `403 Forbidden` | Caller is not permitted to access resource/operation |
| `400 Bad Request` | Request contract/cookie syntax may be malformed |
| `431 Request Header Fields Too Large` | Headers too large, possibly too many cookies |
| `502 Bad Gateway` | Gateway/upstream failed to respond validly |
| `504 Gateway Timeout` | Gateway timed out; origin may have processed |
| CORS error in browser | Script may be blocked from reading response even though server processed it |
| DNS/TLS/TCP/QUIC failure before response | **No HTTP status to read** |

**Never blame `401` solely on SameSite or session timeout without inspecting the request Cookie and server validator.** Nor does a `504` after POST prove the transaction rolled back.

### 27.2. Retrying POSTs is not protected by session IDs

```mermaid
sequenceDiagram
    participant C as Client
    participant S as App
    participant D as Database
    C->>S: POST /orders + Cookie sid=R1
    S->>D: Commit order O-101
    D-->>S: Success
    S--xC: Response timed out/lost
    C->>S: Retry POST with same Cookie sid=R1
    S->>D: May create another order O-102
```

An SID identifies the caller/session, **not an operation ID or idempotency key**. When a response is lost, the client does not know if the first request committed; for POSTs with side effects, reconcile the operation and use `Idempotency-Key` if supported, combined with server-side transactions/unique constraints.

### 27.3. Redirects and retries do not automatically extend sessions

A `302`/`303` redirect or gateway retry does not mean the server refreshed idle TTL, cookie Max-Age, or rotated the SID. Those happen only when server/framework logic runs on a validly processed request.


## 28. Server-side sessions vs self-contained tokens like JWTs

Not every cookie-using system uses server-side sessions. You can store an **opaque SID** backed by a store, or carry a **self-contained token with claims** (such as a signed JWT) in a cookie/header. Those are two different design approaches.

| Criterion | Opaque SID + Server-Side Session | Self-Contained Signed JWT / Access Token |
|---|---|---|
| Credential sent by browser | Opaque random string | Structured token with claims and signature |
| Primary location of user session state | Server-controlled store | Token holds claims; server verifies signature and conditions |
| Expiration checks | Server record TTL/deadline and revocation | `exp`/`nbf` and validation policy; optional revoke store |
| Immediate revocation | Generally easier: revoke/delete record | Needs extra state like denylist/version or short token lifetimes |
| Scale | Usually needs session lookup or cache | Can skip per-request store lookup, still needs key/authz checks |
| Client-side metadata/PII | Needs only opaque SID | Claims are readable; **signed does not mean encrypted** |
| Cookie attributes | Secure/HttpOnly/SameSite when holding SID | Also needed if JWT sits in a cookie |
| CSRF | Yes if browser attaches cookie automatically | Yes if browser attaches JWT via cookie |
| XSS | HttpOnly stops SID read, not script API calls | Same risk if JWT is in cookie; JS storage carries other trade-offs |

### 28.1. JWTs in cookies still require server validation

If a cookie has `Max-Age=604800` yet its JWT has `exp` after 15 minutes, the browser can repeatedly send the expired JWT; the backend must **reject it per token validation**. Conversely, if the token is valid yet the browser deleted the cookie, requests lack that cookie's token.

### 28.2. Never equate "stateless" with zero server state

An application still must check resource permissions, account status, signing keys, refresh-token rotation, revocation, or risk signals. Self-contained tokens can avoid one part of auth lookup, yet **never replace domain authorization**.

### 28.3. Session stores can also use structured tokens as lookup keys

There is no rigid rule that "cookie = session" and "Authorization header = JWT." Where the credential travels, what format it takes, and how the server verifies it are **three separate design axes**.

### 28.4. "Remember me" needs a separate credential if long-lived

If users need re-identification after short-lived sessions expire, use a **dedicated remember-me/refresh credential** with strict lifetime/rotation/revocation to issue fresh sessions. Never simply bump SID Max-Age to one year and drop server-side absolute timeouts. For sensitive apps, require reauthentication/MFA for certain actions even when remember-me is valid.

## 29. Troubleshooting server-side session errors layer by layer

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Login returns `200`/`303` yet next request lacks Cookie | Set-Cookie blocked or wrong scope | DevTools blocked reason, Domain/Path/Secure/SameSite |
| Cookie SID present yet `401` | Session record expired/revoked/missing | Check store, TTL, rotation, and validator |
| Cookie SID present yet `403` | Caller lacks resource permission | Check authorization/tenant/role |
| GET `/account` creates a new session every time | Code calls `getSession(true)` on read path | Use `getSession(false)` when only checking |
| After login, attacker still uses old anonymous SID | SID not regenerated/rotated | Prevent session fixation on login |
| Logged out in one tab, another tab still permitted | Backend did not revoke or validation cache stale | Revoke session consistently, check races |
| After logout, browser still sends old SID | Deleted with wrong Path/Domain or container did not clear | Clear exact scope and session store |
| Logged out then "auto-logged back in" | Remember-me/refresh token unrevoked | Check all credential lifecycles |
| Browser holds 7-day cookie yet `401` after 30 minutes | Server idle timeout | Check backend TTL instead of Max-Age |
| Cookie vanishes on browser restart | Cookie/session storage policy | Design login flow; do not depend on restore |
| Request hits node B and gets `401` | Stored in node A's RAM, no shared store/sticky config | Use shared store or appropriate routing |
| Deployment restart logs everyone out | Process-local session state lost | Choose durable/distributed store |
| Redis memory pressure logs users out unexpectedly | Session keys evicted | Monitor memory, persistence/failover |
| Refresh after logout resurrects session | Non-atomic read–modify–write race | Atomic validation/refresh and monotonic revocation |
| Session dies early on one node | Clock skew, mismatched TTL configs | Sync time sources/configs, shared policy |
| Background polling keeps user logged in forever | Every request extends idle TTL | Count only qualified activity, absolute timeout |
| Multi-tab SID rotation triggers random `401`s | Rotation race, stale response overwrites cookie | Transition strategy and response-order handling |
| Cookie header too large, `431` | Too many cookies or bloated SID | Reduce cookie size/count, opaque SIDs |
| SID leaks in server/proxy logs | Unredacted Cookie/Set-Cookie logging | Mask secrets, protect telemetry |
| SID sent to docs subdomain | Overly broad cookie Domain | Host-only/`__Host-`, isolate trust boundaries |
| Session read by JavaScript | Cookie lacks HttpOnly | Emit HttpOnly cookie from server; fix XSS |
| Cookie sent over production HTTP | Missing Secure/HSTS/HTTPS policy | Enforce HTTPS and Secure, check proxy |
| SameSite Strict still receives requests from preview subdomain | Request is same-site | CSRF tokens, Origin checks, subdomain trust |
| SPA calls sibling API yet lacks Cookie | Wrong host-only owner, missing credentials include | API-owned cookie/BFF, Fetch credentials |
| SPA reaches API yet JS gets CORS error | Wrong ACAO/ACAC/cross-origin policy | Configure CORS, inspect actual request |
| OIDC POST callback lacks correlation cookie | Explicit Lax omitted on cross-site POST | Adjust flow/state; never downgrade all SIDs to None |
| CDN serves another user's account | Wrong shared cache key/policy | `private`/`no-store`, cache keys, and authorization |
| `502`/`504` after transaction | Gateway/upstream failure; origin may have committed | Reconcile operation before retrying |
| Java client differs from browser on SameSite | Java CookieManager does not emulate browsers | Test real user agents per context |
| TLS certificate fails | Connection blocked before HTTP response | Fix cert/trust store; never disable validation |
| Session record grows huge | Session abused as business DB | Store only minimal authentication context |

### 29.1. 16-step workflow

1. **Pick the actual failing request**, recording URL scheme/host/port/path and method.
2. Note source context: top-level site, iframe, SPA fetch, redirect, or form.
3. In the login response, read the raw **Set-Cookie**, status, and `Location`.
4. Check whether the browser accepted the cookie, its lifetime, and any blocked reason.
5. Check **host-only/Domain**, `Path`, and `Secure`.
6. Check `HttpOnly`, `SameSite`, partitioning/privacy, and Fetch credentials.
7. In **request Cookie**, verify whether the SID name was sent—**never log the real value**.
8. If SID is absent, pinpoint where browser/proxy/client dropped it.
9. If SID is present, did the backend parse the right cookie (including duplicate names)?
10. Does the session record exist in that backend instance's store?
11. Check idle/absolute deadlines, account disabled status, and revocation/rotation state.
12. Check resource/tenant authorization; separate `401` and `403`.
13. With multiple nodes/tabs, check races, affinity, store consistency, and correlation IDs.
14. With redirects/SSO, check cookie-owning host, callback method, and state validation.
15. With caches/proxies, check `Cache-Control`, cache keys, HSTS/TLS trust, and log redaction.
16. On timeouts/CORS errors after POST, **reconcile the operation before retrying**; never assume failure just from missing responses.

## 30. Self-check questions

**Q1.** Are a server-side session and a session cookie the same thing?

*Answer:* No. A session cookie is how the browser retains a cookie for a browsing session; a server-side session is an authentication record managed by the backend.

**Q2.** Is the SID in the cookie the entire session object?

*Answer:* Not in this model. It is an opaque handle helping the server look up the record; session data stays on the server.

**Q3.** Does having `Cookie: sid=R` guarantee the user is logged in?

*Answer:* No. The server must verify R exists, is unexpired/unrevoked, and the caller is authorized.

**Q4.** Why should an SID have high entropy?

*Answer:* So attackers cannot guess valid SIDs; SIDs are normally bearer credentials.

**Q5.** Should an SID be built from `userId + timestamp`?

*Answer:* No. Too predictable and unsuitable as a secret.

**Q6.** Which Java API should generate secret random bytes for an SID?

*Answer:* `java.security.SecureRandom`; Base64url can be used for encoding.

**Q7.** Does Base64url create entropy on its own?

*Answer:* No. It only encodes input bytes; entropy comes from the CSPRNG.

**Q8.** Should roles/admin be put inside the SID cookie?

*Answer:* No. Keep SIDs opaque; permissions must be checked by the backend from a trusted source.

**Q9.** Which response header sets a cookie?

*Answer:* Response `Set-Cookie`; requests use `Cookie` to send back name/value pairs.

**Q10.** Does request `Cookie` also send `HttpOnly` and `Secure`?

*Answer:* No. The browser evaluates flags before selecting cookies.

**Q11.** Why rotate the SID when a user logs in?

*Answer:* To prevent session fixation, avoiding reusing an SID an attacker might already know pre-authentication.

**Q12.** How does session fixation differ from hijacking?

*Answer:* Fixation forces a victim to log in on a known SID; hijacking steals/abuses an already-valid session SID.

**Q13.** Does `HttpOnly` prevent XSS from calling APIs?

*Answer:* No. It stops scripts from reading the SID via cookie APIs, yet browsers can still attach cookies to script-initiated requests.

**Q14.** Does `Secure` replace HTTPS certificate validation?

*Answer:* No. Secure restricts cookie sending; TLS/certificate validation protects and authenticates the channel.

**Q15.** Does `SameSite=Lax` replace CSRF tokens?

*Answer:* No. Lax has top-level safe-navigation exceptions and does not block all same-site sibling attacks.

**Q16.** Is an app's host-only cookie automatically sent to a sibling API?

*Answer:* No. Host matching is independent of site/origin context.

**Q17.** Two HTTPS subdomains are same-site yet different origins; what does frontend fetch need to send an API cookie?

*Answer:* The cookie must belong to the API/matching scope, Fetch needs `credentials: "include"`, plus appropriate cookie/CORS policies.

**Q18.** When a server receives Cookie from a client, can it trust that cookie was issued with HttpOnly?

*Answer:* Not from request Cookie alone; custom clients can craft headers.

**Q19.** Does a 7-day cookie Max-Age guarantee the server session lasts 7 days?

*Answer:* No. The backend enforces TTL/revocation independently.

**Q20.** How do idle timeout and absolute timeout differ?

*Answer:* Idle counts policy-recognized activity; absolute caps lifetime from a fixed point regardless of ongoing activity.

**Q21.** Does a GET carrying a cookie automatically extend Redis TTL?

*Answer:* No. The backend must execute refresh logic; HTTP Cookie headers do not trigger it automatically.

**Q22.** Does refreshing server TTL automatically extend browser cookie Max-Age?

*Answer:* No. A new Set-Cookie response is needed to renew the cookie.

**Q23.** Is rotating an SID the same as extending TTL?

*Answer:* No. Rotation replaces the credential/ID; extending TTL updates the record's or cookie's deadline.

**Q24.** Why must logout revoke the SID on the backend?

*Answer:* So the old SID is rejected everywhere, even if copied to another client.

**Q25.** Is `Set-Cookie: sid=; Max-Age=0` guaranteed to delete every cookie named sid?

*Answer:* No. It requires matching name, Domain/host-only, Path, and partition context if any.

**Q26.** Does logging out on one device automatically log out all devices?

*Answer:* Not by default. Each device may hold its own SID; a revoke-all policy is needed.

**Q27.** When a user changes their password, does HTTP automatically expire every session?

*Answer:* Not by HTTP itself; the application must actively enforce its security policy.

**Q28.** With 3 application instances using separate local memory, will an SID always work on all instances?

*Answer:* No. A shared session store/replication or proper routing affinity is needed.

**Q29.** Does sticky routing guarantee no login loss if a node dies?

*Answer:* No. State held only in the dead node's RAM is still lost on failover.

**Q30.** Why do refresh and logout need atomic coordination?

*Answer:* To prevent a stale refresh request from accidentally resurrecting a revoked session.

**Q31.** What is the benefit of `request.getSession(false)` in Servlet when checking login?

*Answer:* It avoids creating a new session if none exists, ideal for checking protected endpoints.

**Q32.** Does `HttpSession.setMaxInactiveInterval(1800)` use minutes or seconds?

*Answer:* Seconds — 1,800 seconds is 30 minutes.

**Q33.** What unit does `session-timeout` in `web.xml` normally use?

*Answer:* Minutes per Servlet config; distinguish it from the `setMaxInactiveInterval` API.

**Q34.** Is Java CookieManager a server session store?

*Answer:* No. It is a client-side cookie jar and does not authenticate users on the backend.

**Q35.** Does cURL sending an SID successfully prove a browser cross-site iframe will also send it?

*Answer:* No. Browser CORS/SameSite/third-party cookie policies differ from cURL.

**Q36.** Cookie is present in the request yet the backend returns `403`; what should you check?

*Answer:* Permissions for the resource/tenant/operation, not just cookie scope.

**Q37.** Cookie is present in the request yet the backend returns `401`; what should you check?

*Answer:* SID validation, session expiry, revocation, store/routing, rotation, or account status.

**Q38.** Does a session cookie automatically make profile responses uncacheable?

*Answer:* No. Proper Cache-Control, cache keys, and authorization are required.

**Q39.** Can a QUIC connection ID serve as a user session ID?

*Answer:* No. Transport connections differ from application authentication sessions.

**Q40.** A POST creating an order hits `504` and the client retries with the same SID; is it guaranteed not to duplicate the order?

*Answer:* No. SIDs are not idempotency keys; reconcile operations and handle retries per API contract.

## 31. Key takeaways

**Server-side session = backend-controlled authentication state; SID in cookie = opaque reference handle to locate that state.** Browsers send `Cookie: sid=...` per URL and policy, yet the server **must always verify the record is alive, unrevoked, and the caller is authorized**. Cookies, request headers, hostnames, and ports never prove authentication on their own.

**An SID is a sensitive bearer credential.** Generate it with enough entropy via CSPRNG—never build SIDs from user IDs/timestamps; protect secrets in `Secure`, `HttpOnly`, `SameSite` cookies, preferring host-only/`__Host-`, HTTPS, and log redaction. **Rotate the SID on login** to block fixation; manage expiry, revocation/logout, multi-device sessions, and reauthentication on the server.

**Never conflate three lifecycles:** browser cookie expiration, server idle/absolute TTL, and token/credential rotation. Extending one does not automatically extend another. Across multiple backend instances, design consistent stores/replication or routing, and coordinate logout vs refresh races so revoked sessions never resurrect.

**Separate errors and processing layers accurately.** `401` usually signals authentication, `403` permissions, CORS browser response visibility, `502/504` gateways, while DNS/TLS/QUIC errors may lack any HTTP response. SIDs do not make POSTs idempotent or guarantee exactly-once payments. For personal profiles/responses, configure caching to avoid CDN leaks.

When debugging, trace **request URL/method → Set-Cookie response → browser cookie jar → request Cookie → session lookup/expiry/revoke → authorization → status/body/redirect/cache**, recording redacted request IDs and metadata. Test in real browsers with realistic credentials and domain scopes rather than relying solely on cURL/Java.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Set-Cookie`/`Cookie`, storing/selecting cookies, and Secure/HttpOnly/Domain/Path/expiry attributes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, statuses, authentication semantics, and redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, shared caches, Vary, and private/no-store.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): signed token claims, `exp`/`nbf`, and JWT format.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): session/persistent cookies and browser mechanisms.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure, HttpOnly, SameSite, prefixes, Max-Age, and Expires.
- [MDN — HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status): distinguishing HTTP status groups.
- [Fetch Standard](https://fetch.spec.whatwg.org/): browser credentials mode, CORS, and cookie restrictions.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): `HttpSession`, timeouts, and session cookie configuration.
- [Java SE — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): secure random generation.
- [Java SE — CookieManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html): Java HTTP client cookie management.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SID entropy, rotation, fixation, timeouts, and revocation.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication policies and reauthentication.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defenses.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): XSS defenses complementing HttpOnly.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP transport versions preserving cookie semantics.
