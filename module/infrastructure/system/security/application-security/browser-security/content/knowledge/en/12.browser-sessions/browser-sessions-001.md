# Browser session

> **Chapter:** Browser Sessions  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

When a user opens a website, logs in, navigates across multiple pages, and closes a tab, the browser must manage several kinds of state: cookies, per-tab storage, per-origin storage, and server-maintained login state. These states are often grouped together under the term "session", yet they have different lifecycles and security boundaries.

Understanding **browser sessions** requires distinguishing the browser's browsing session, the application's authentication session, a session cookie, and `sessionStorage`. Confusing them can lead an application to delete a cookie while leaving the server session active, assume that closing a tab logs the user out, or store credentials where JavaScript can read them if XSS occurs.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish between a browser/browsing session, an authentication session, a session cookie, and `sessionStorage`.
2. Describe how HTTP requests carry cookies so the server can identify a logged-in session.
3. Explain why a session cookie expiring in the browser does not mean the server session has been revoked.
4. Compare cookies, `sessionStorage`, `localStorage`, and JavaScript memory by scope, lifecycle, and risk.
5. Analyze the impact of origin, site, tab, profile, and private mode on session data.
6. Design a session lifecycle covering creation, rotation, expiration, logout, and revocation.
7. Relate session management to XSS, CSRF, SOP, CORS, `HttpOnly`, `Secure`, and `SameSite`.
8. Verify session behavior using DevTools in a test environment.

## 2. "Session" has multiple meanings

In web development, the word *session* is often used for several different concepts. Naming them accurately is necessary to determine who manages the data and when that data ends.

| Concept | Managed by | Typical scope/lifecycle |
| --- | --- | --- |
| **Browser session / browsing session** | Browser and profile | The period during which a user uses a browser context/profile; may span multiple tabs and windows |
| **Top-level browsing context (tab/window)** | Browser | A tab/window with its own navigation history and per-origin `sessionStorage` |
| **Authentication session / server session** | Server application | The login state, identity, expiration, and permissions of a server-verified session |
| **Session cookie** | Browser cookie store | A cookie without `Expires`/`Max-Age`; browsers typically treat it as bound to the browsing session |
| **`sessionStorage`** | Browser Storage API | Data scoped by origin and top-level browsing context, typically ending when the tab/window closes |
| **JavaScript memory state** | Page JavaScript runtime | Variables, objects, and state in the document/runtime; typically lost when the document is replaced or reloaded |

These concepts are related but not identical. For example, a user can open multiple tabs in the same browser session, each with its own `sessionStorage`, while all tabs share a single authentication session through a shared host cookie.

## 3. Why do applications need sessions?

HTTP is fundamentally a request/response protocol that does not automatically remember login state between requests. The server needs a way to recognize that subsequent requests belong to the same user session.

A common model is a **server-side session**:

1. The user submits login credentials over HTTPS.
2. The server verifies the credentials and creates a session record.
3. The server generates a random, unpredictable session identifier that contains no inferable personal data or permissions.
4. The server sends the identifier in a cookie with security attributes.
5. The browser stores the cookie and automatically sends it on matching requests.
6. The server looks up the session, checks its state, and identifies the user for the current request.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Web server
    participant DB as Session store
    U->>B: Submit login credentials
    B->>S: POST /login over HTTPS
    S->>S: Verify credentials
    S->>DB: Create new session
    DB-->>S: Session ID / record
    S-->>B: Set-Cookie: session=...; HttpOnly; Secure
    B-->>U: Logged-in page
    B->>S: GET /account + Cookie
    S->>DB: Look up and validate session
    DB-->>S: Valid session
    S-->>B: Response for session identity
```

A cookie typically carries only the **session identifier**. Data such as the user ID, expiration time, revocation status, or current permissions should be managed and checked by server-side design. With self-contained tokens, the server can verify a signature instead of querying a session store on every request, though an appropriate expiration, revocation, and permission-update strategy is still required.

## 4. A session cookie is not an authentication session

A cookie is called a **session cookie** when it has no `Expires` or `Max-Age`. The browser typically stores it in the cookie store for the current browsing session and deletes it when the browser session ends. A cookie with `Expires` or `Max-Age` is typically called a persistent cookie.

Session cookie example:

```http
Set-Cookie: session_id=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Persistent cookie example:

```http
Set-Cookie: session_id=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

However, there is a critical distinction: **a browser session cookie does not set the server-side authentication session lifetime**. The server may expire or revoke a session after 15 minutes of inactivity even while the cookie remains in the browser. Conversely, a session cookie may be deleted by the browser when the browsing session ends, while the server-side session record remains until its timeout expires or it is cleaned up.

In addition, many browsers have session-restore features after closing and reopening. Some browsers can restore session cookies along with tab state when the user chooses to restore. Therefore, the absence of `Max-Age` should not be relied upon as a guarantee that a cookie always disappears immediately when the browser window closes.

| Event | Cookie in browser | Authentication session on server |
| --- | --- | --- |
| Closing a tab | Usually remains in the cookie store | Usually remains valid |
| Closing the browser completely | Session cookie usually ends; may be restored depending on the browser | Not automatically revoked |
| Cookie `Max-Age`/`Expires` elapses | Browser stops sending the expired cookie | Server session may still exist |
| Server revokes the session | Cookie may still remain in the browser | Server rejects that session |
| User logs out properly | Server requests cookie deletion | Server invalidates the session by design |

Therefore, enforce timeouts and logout on the server; do not depend on cookie lifecycle alone to protect sessions.

## 5. How does the browser store and send cookies?

The browser manages cookies in its cookie store. When preparing a request, the browser evaluates conditions such as:

- Host-only status or the `Domain` attribute.
- The cookie's `Path`.
- The `Expires`/`Max-Age` lifetime.
- `Secure` and the request's scheme/connection.
- `SameSite` and the request's site context.
- Third-party cookie policies, partitioning, and browser privacy settings.
- The credentials mode of the request API, such as Fetch.

If a cookie matches, the browser attaches it in the request's `Cookie` header. JavaScript cannot manually set the `Cookie` header via `fetch`; it is a forbidden request header managed by the browser. For an `HttpOnly` cookie, JavaScript also cannot read its value via `document.cookie`, though the browser can still send that cookie.

Cookies are not partitioned by port. Two applications on `https://example.com:443` and `https://example.com:8443` have different origins, yet cookies do not use the port as a scoping component. This is an important difference to remember when designing multiple applications on the same host.

## 6. Cookies, sessionStorage, localStorage, and memory

Client-side state storage mechanisms have distinct characteristics:

| Storage | Primary scope | Sent automatically in HTTP requests? | Readable by JavaScript? | Lifecycle |
| --- | --- | --- | --- | --- |
| Cookie | Host/domain, path, and cookie policies | Yes, when matching | Yes, except `HttpOnly` cookies | Session cookie or persistent cookie |
| `sessionStorage` | Origin + top-level browsing context | No | Yes | Per page session/tab; typically lost when the tab/window closes |
| `localStorage` | Origin within the corresponding storage partition | No | Yes | Persists across reloads and browser restarts unless cleared or storage policy changes |
| JavaScript memory | Page runtime/context | No | Yes within context | Typically lost when the document/runtime is replaced |
| IndexedDB | Corresponding origin/storage partition | No | Yes | Persists until deleted, evicted, or the storage partition ends |

Do not store sensitive session IDs in `localStorage` just to keep users logged in longer: any script running on the same origin can read that data, including an XSS script. `sessionStorage` can also be read by XSS; the word "session" does not create a security boundary against malicious scripts.

### 6.1 Per-tab `sessionStorage`

`sessionStorage` is partitioned by origin and top-level browsing context. Two tabs both open to `https://app.example.com` normally have two independent `sessionStorage` areas:

```js
sessionStorage.setItem("wizard-step", "2");
```

Reloading the page in the same tab does not necessarily clear the data. When a new tab is opened via `window.open` with an opener, the browser may initialize the new tab's `sessionStorage` with a copy of the opener's initial state; thereafter, the two storage areas are independent. If opened with `noopener`, the opener relationship is severed and no copying occurs that way.

`sessionStorage` is useful for temporary per-tab state such as wizard progress, filters, or unsent form data. Do not use it as a server-side authentication mechanism: the server does not automatically receive this data in requests, and same-origin JavaScript can read and modify it.

### 6.2 Cookies shared across tabs

Matching cookies are stored in the profile's cookie store and can be used by multiple tabs sharing the host/path, without being scoped per tab. As a result, when a user logs out in one tab, other tabs can lose their session once the server revokes the session and the cookie is cleared. However, the UI in an already-open tab may still display previously loaded data; the application should handle `401`/`403` responses, update login state, and avoid treating data in memory as valid indefinitely.

## 7. Origin, site, tab, and browser profile

Browser mechanisms enforce different boundaries:

- **Origin** is `scheme + host + port`; SOP and CORS are primarily origin-based.
- **Site** in the schemeful model is typically based on scheme and registrable domain; `SameSite` cookies use site context.
- **Cookie scope** is based on host/domain, path, and cookie attributes; port does not create a cookie boundary.
- **`sessionStorage`** is based on origin and top-level browsing context.
- **`localStorage`** is based on origin within the corresponding storage partition.
- **Browser profile/private context** can have separate cookie stores and storage.

For example, `https://app.example.com` and `https://api.example.com` can be same-site yet cross-origin. Two tabs on those two hosts can share a `Domain=example.com` cookie if cookie conditions match, but JavaScript in `app` still cannot read API responses by default due to SOP/CORS. Conversely, two tabs on the same origin can share `localStorage` while each tab has its own `sessionStorage`.

Private/incognito mode typically uses a separate storage area and clears temporary data when the private session ends according to browser policy. Browsers also increasingly apply partitioning to certain third-party storage and cookies. Do not assume all browsers or profiles share one cookie jar or follow identical storage policies.

## 8. Authentication sessions and the login lifecycle

An authentication session needs an explicit lifecycle, not merely a cookie sitting in the browser.

### 8.1 Session creation

After successful authentication, the server should generate a new session ID from a secure random source with sufficient entropy and unpredictability. Do not use a username, timestamp, sequential number, or client-chosen value as a session ID.

Response example:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

The `__Host-` prefix requires the cookie to have `Secure`, `Path=/`, and no `Domain` in supporting browsers. This constrains the cookie to the issuing host, though it does not replace server-side session checks.

### 8.2 Rotating the session ID

The server should generate a new ID after events that change the trust level, such as:

- The user logs in successfully.
- The user elevates privileges or completes multi-factor authentication.
- The user changes their password or recovers their account.
- The session transitions from anonymous to authenticated state.

Rotating the ID mitigates **session fixation**, where an attacker tries to make the victim use a session ID that the attacker already knows or controls. When rotating, the server must invalidate the old ID per policy and issue the new cookie.

### 8.3 Validating the session on every request

The server must verify that the session still exists, has not expired, has not been revoked, and is bound to the appropriate identity. Resource access permissions must still be checked separately; holding a valid session does not mean a user is authorized to read every piece of data.

### 8.4 Expiration and revocation

It is usually necessary to distinguish:

- **Idle timeout:** the session expires after a period without valid activity.
- **Absolute timeout:** the session expires after a maximum total time since creation, even with continuous activity.
- **Revocation:** the server actively invalidates the session, such as on logout, password change, compromise detection, or administrator revocation.

Timeouts must be enforced on the server. A surviving browser cookie cannot extend an expired session; conversely, deleting a cookie client-side without revoking the server session does not guarantee a stolen session ID is invalidated.

## 9. Proper logout

Logout should follow a logical sequence:

1. Verify that the logout request is valid, with CSRF protection if auto-sent cookies are used.
2. Invalidate the session/token on the server or place it on a revocation list according to the architecture.
3. Return a cookie-deletion response with the matching name and scope (`Path`, `Domain`/host-only).
4. The frontend clears temporary UI data and transitions to the logged-out state.
5. Other tabs handle `401`/`403` responses on subsequent requests and synchronize UI state if needed.

Example of deleting a host-only cookie:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

If the original cookie had a different `Domain` or `Path`, the deletion response must match that scope so the browser removes the right cookie. If only one cookie is deleted in the browser while the server session remains active, a copy of the session ID elsewhere can continue to be used until the server expires or revokes it.

Logout should be a state-changing operation, not a plain GET request. CSRF protection for logout should also be considered because an attacker could force a user to log out unexpectedly.

## 10. Browser sessions and multi-tab management

Multiple tabs can share a single authentication session via cookies while each tab maintains separate UI state and `sessionStorage`. This creates cases that must be handled:

- The user logs out in tab A; tab B still displays stale data until it calls an API or receives a sync signal.
- The user changes their password or their session is revoked; the next request from an open tab must receive `401`/`403` and transition to the appropriate state.
- One tab's session expires while another tab has an unsent form; the application must preserve user input safely and not blindly resend sensitive operations.
- Two tabs update the session/token simultaneously; the rotation design must prevent race conditions where a legitimate tab accidentally uses a revoked ID.

UI state can be synchronized across tabs using `BroadcastChannel`, the `storage` event, or a server push mechanism. However, notifications from another tab are strictly UI signals; **the server remains the source of truth for whether a session is valid**. Never trust a client-side message to re-grant permissions.

## 11. Browser sessions and CORS

When the frontend and API are on different origins, the session cookie may need to be sent via Fetch with:

```js
const response = await fetch("https://api.example.com/session", {
  credentials: "include",
});
```

The API must return appropriate CORS response headers if frontend JavaScript needs to read the response:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

At the same time, the cookie must satisfy domain/path, `Secure`, `SameSite`, and browser cookie policies. CORS does not automatically send cookies and does not create sessions. `credentials: "include"` also does not bypass cookie rules.

For credentialed responses, do not use `Access-Control-Allow-Origin: *`. Allowlist specific origins. Preflights usually do not carry session cookies; the server must handle `OPTIONS` without requiring an authenticated session. The actual request must still be authenticated and authorized.

**Do not confuse cross-origin with cross-site:** `https://app.example.com` calling `https://api.example.com` is cross-origin but typically same-site. SOP/CORS still apply because the hosts differ; `SameSite` cookies may classify the request as same-site. Cookie and CORS configurations must be verified independently.

## 12. XSS, CSRF, and session security

Sessions are high-value targets because they represent a user's identity. Browser vulnerabilities can impact sessions in different ways.

| Threat | Impact on session | Related defense layers |
| --- | --- | --- |
| XSS | Same-origin scripts can use the session to call APIs; if the cookie lacks `HttpOnly`, they can read its value | Output encoding, safe DOM APIs, CSP, Trusted Types, `HttpOnly` |
| CSRF | An external site causes the browser to send a request carrying the session cookie | `SameSite`, CSRF tokens, `Origin`/`Referer` checks, Fetch Metadata |
| Session fixation | Victim logs in with an ID known to the attacker | Generate a new ID and rotate after authentication/privilege changes |
| Session hijacking | Attacker uses an exposed session ID | HTTPS, `Secure`, `HttpOnly`, minimizing credential exposure, rotation/revocation |
| Clickjacking | User is tricked into acting inside a logged-in application | CSP `frame-ancestors`, sensitive action confirmation, CSRF protection |
| Token theft from storage | XSS reads tokens from `localStorage`/`sessionStorage` | Avoid storing readable credentials unnecessarily; mitigate XSS; use short-lived tokens |

### 12.1 HttpOnly reduces ID exposure but does not block actions

An `HttpOnly` cookie does not appear in `document.cookie`, yet XSS can still call same-origin endpoints and the browser will attach the cookie. Therefore, do not treat `HttpOnly` as a fix for XSS; it only mitigates one credential exfiltration path.

### 12.2 SameSite is not the sole CSRF protection

`SameSite=Lax` or `Strict` can reduce cookie transmission in cross-site contexts. However, a different-origin yet same-site subdomain can issue same-site requests. If a subdomain is taken over or hosts untrusted content, CSRF tokens and proper request-origin checks are required.

### 12.3 Clickjacking can abuse an active session

If an application allows sensitive pages to be embedded in an iframe, a user can be tricked into clicking on an authenticated UI. Use CSP `frame-ancestors` to restrict where embedding is permitted; `X-Frame-Options` can be added for legacy compatibility. Critical operations still require confirmation and server-side authorization checks.

## 13. Security headers and cookie attributes supporting sessions

| Mechanism | Role in session protection | Limitations |
| --- | --- | --- |
| `Set-Cookie: ...; HttpOnly` | Blocks scripts from reading the cookie | Does not prevent session riding via XSS |
| `Secure` | Sends the cookie only over HTTPS | Does not enable site-wide HTTPS or fix TLS misconfigurations |
| `SameSite` | Reduces sending cookies in many cross-site requests | Does not stop all CSRF and does not isolate same-site subdomains |
| `__Host-` prefix | Enforces host-only, `Secure`, `Path=/` in supporting browsers | Does not prevent XSS on the host itself |
| HSTS | Instructs the browser to use HTTPS per stored policy | Does not replace `Secure` on cookies; first visit requires considering preload/HTTPS |
| CSP | Restricts script sources and content loading/execution behavior | Does not automatically fix all XSS; loose policies can lose effectiveness |
| Trusted Types | Reduces untrusted strings reaching certain DOM sinks | Does not sanitize data automatically; browser support varies |
| CSP `frame-ancestors` | Restricts sites allowed to embed the application | Does not prevent phishing outside iframes or user-confirmed actions |
| `Cache-Control: no-store` | Reduces caching of sensitive responses | Does not clear data already in memory/DOM or user screenshots |

Login response example:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
```

CSP and other headers must be tailored to real resources and embedding flows. Do not copy sample policies into production without verifying scripts, styles, iframes, login popups, and third-party resources.

## 14. Common browser session management mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Equating a session cookie with a login session | Assuming closing the browser automatically logs out on the server | Enforce idle/absolute timeouts and server-side revocation |
| Assuming closing a tab deletes cookies | Other tabs still share the cookie store | Understand cookie scope and manage centralized logout |
| Only deleting the cookie on logout | Copied session IDs can remain valid | Revoke the server session first, then delete the cookie |
| Using `sessionStorage` for authentication | XSS can read it; the server does not automatically receive storage data | Use an appropriate server-side authentication mechanism |
| Storing session IDs in `localStorage` | Same-origin scripts can read/exfiltrate them | Consider `HttpOnly` cookies with proper CSRF design |
| Not rotating the session after login | Increases session fixation risk | Issue a new ID after authentication/privilege elevation |
| Assuming `HttpOnly` stops XSS from using the session | XSS still calls APIs with auto-sent cookies | Defend against XSS and limit privileges/session lifetime |
| Relying on `SameSite` to stop all CSRF | Same-site subdomains can still send same-site requests | Use CSRF tokens and request-origin validation |
| Relying solely on cookie expiry | Server sessions may still be alive or already revoked | Synchronize timeouts and state on the server |
| Failing to handle multiple tabs after logout | Other tabs keep displaying stale data | Handle `401`/`403`, synchronize UI, and enforce server checks |

## 15. Lab verification exercises

Perform these on a local application or test domain that you control. Use dummy accounts and dummy data; never read or export cookies/sessions of real users.

### Lab A — Session cookies vs. persistent cookies

Set two lab cookies from the server:

```http
Set-Cookie: browser_session=lab-a; Path=/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: persistent_lab=lab-b; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=3600
```

In DevTools → Application/Storage → Cookies, observe the `Expires`/`Max-Age` attributes. Close one tab and reopen the same site; continue inspecting the cookies. To test ending the browser session, use a lab profile and note the browser's session-restore behavior.

**Expected:** Closing a single tab does not delete the session cookie. Behavior after closing the browser depends on how the browser ends/restores sessions. The persistent cookie shows an explicit expiration time.

### Lab B — `sessionStorage` across two tabs

In the Console of tab A:

```js
sessionStorage.setItem("lab-step", "A");
localStorage.setItem("lab-shared", "shared");
```

Open tab B on the same origin via an independent new-tab action. Read both storages in tab B, then modify each value and switch back to tab A.

**Expected:** `sessionStorage` across the two top-level browsing contexts is independent; same-origin `localStorage` is shared within the corresponding storage partition. If tab B is opened via `window.open` with an opener, observe the browser-specific initial `sessionStorage` copy behavior; afterward, changes do not sync between the two storage areas.

### Lab C — `HttpOnly` cookies are still sent

Log in with a lab account and have the server issue an `HttpOnly` cookie. Run:

```js
console.log(document.cookie);
const response = await fetch("/api/session-info");
console.log(response.status, await response.json());
```

Inspect Network and server logs. Do not log raw cookie values.

**Expected:** The cookie does not appear in `document.cookie`, yet the browser sends it to matching endpoints and the server identifies the session.

### Lab D — Logout and session revocation

1. Log in on two tabs within the same profile.
2. Log out in tab A via a CSRF-protected endpoint.
3. Call an authenticated endpoint in tab B.
4. Verify that the cookie was deleted with the right scope and the server session was revoked.

**Expected:** Subsequent requests from tab B are no longer accepted with the revoked session, even if tab B still shows stale UI data. The application should handle `401` and switch the UI to the logged-out state.

### Lab E — Server-side timeouts

In the lab environment, configure a short idle timeout and a longer absolute timeout. Log in, send a request to refresh valid activity, then leave the session idle. Afterward, test calling the API before and after the expiration boundary.

**Expected:** The server rejects the session after the idle timeout even though the cookie remains in the browser. Separately test the absolute timeout to confirm that continuous activity does not extend the session beyond the maximum limit.

## 16. DevTools session inspection workflow

When debugging a login session, check in this order:

1. **Network → login response:** confirm `Set-Cookie` has the right name, `HttpOnly`, `Secure`, `SameSite`, `Path`, `Domain`/host-only setting, and lifetime.
2. **Application/Storage → Cookies:** check whether the browser stored or rejected the cookie; inspect warnings about `SameSite`, `Secure`, or third-party cookies.
3. **Network → subsequent requests:** verify the cookie is sent to the right host/path and the request uses the expected credentials mode.
4. **Server logs/session store:** verify the session record is active, unrevoked, and linked to the right user; avoid logging raw session IDs.
5. **Response status:** distinguish `401` (unauthenticated/invalid session) from `403` (authenticated but disallowed by policy), per API conventions.
6. **Multiple tabs:** test logout, expiration, or privilege changes in one tab, then call the API from another tab.
7. **CORS:** if the frontend and API are cross-origin, check `credentials`, cookie policies, and CORS response headers separately.

Do not share DevTools screenshots containing cookies, `Authorization` headers, or personal data. When reporting bugs, redact credential values before sending logs.

## 17. Browser session design checklist

- [ ] Clearly distinguish browser session, session cookie, authentication session, and `sessionStorage` in documentation/design.
- [ ] Session ID is sufficiently random, opaque, and contains no personal information or guessable privileges.
- [ ] Authentication cookies use appropriate `HttpOnly`, `Secure`, and `SameSite` attributes.
- [ ] Scope cookies by host/path; consider host-only and `__Host-`.
- [ ] Do not store sensitive credentials in `localStorage`/`sessionStorage` without justification and risk analysis.
- [ ] Rotate the session ID after login, privilege elevation, and critical authentication events.
- [ ] Enforce idle timeout, absolute timeout, and revocation on the server.
- [ ] Logout invalidates the server session and deletes the cookie with matching scope.
- [ ] State-changing endpoints have CSRF protection; do not rely solely on `HttpOnly`/`SameSite`.
- [ ] Defend against XSS using encoding, safe DOM APIs, CSP, and Trusted Types where appropriate.
- [ ] APIs verify authorization per resource and action.
- [ ] Responses containing sensitive data use appropriate cache policies.
- [ ] Handle multiple tabs and `401`/`403` responses after logout/timeout.
- [ ] Test across real browsers, including private profiles and third-party cookie policies if the application depends on them.

## 18. Self-check questions

1. How do a browser session, a session cookie, and an authentication session differ?
2. Why does closing a tab not mean the user has logged out?
3. What happens if a cookie expires in the browser while the session record remains on the server? What about the reverse?
4. Along what dimensions is `sessionStorage` partitioned? Why is it unsuitable for server-side authentication sessions?
5. How can an `HttpOnly` cookie still be sent to APIs even though JavaScript cannot read it?
6. Why must the session ID be rotated after login to mitigate session fixation?
7. What must proper logout do on both the server and the browser?
8. What different boundaries do CORS, `SameSite`, `HttpOnly`, and `Secure` protect?
9. What can XSS still do even when a session cookie has `HttpOnly`?
10. How can another tab detect that a session has been revoked without granting permissions based on client-side messages?

## 19. Takeaways

**Browser session, session cookie, and authentication session are three distinct concepts.** The browser manages cookies and storage within their own boundaries; the server manages the identity, lifetime, and permissions of a login session. A session cookie without `Expires`/`Max-Age` is typically bound to the browsing session, though browser restore behavior can affect cookie persistence. It does not replace idle timeouts, absolute timeouts, or server-side session revocation.

For web applications, use authentication cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` attributes; restrict cookie scope; rotate and revoke sessions at the right times; protect against CSRF; defend against XSS; and verify authorization on every request. **The browser stores and sends credentials; the server decides whether a session remains valid and what the user is allowed to do.**
