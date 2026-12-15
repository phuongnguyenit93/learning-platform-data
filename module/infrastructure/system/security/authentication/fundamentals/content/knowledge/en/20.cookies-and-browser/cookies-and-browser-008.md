# Session leakage through the browser

> **Chapter:** Cookies and browser  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on how session credentials are leaked or abused in the browser, how cookies and browser storage operate, and the controls to protect sessions across their entire lifecycle.

## 1. Learning objectives

After this lesson, learners can:

1. Explain why a session ID/cookie is a bearer credential and why someone obtaining a session can act as the user.
2. Identify where sessions can leak: URLs, browser storage, logs, referrers, caches, extensions, shared devices, and malicious JavaScript.
3. Distinguish session leakage, session hijacking, session fixation, CSRF, and XSS.
4. Configure cookies with appropriate Secure, HttpOnly, SameSite, host-only, and prefix attributes.
5. Design session rotation, timeouts, logout, revocation, and re-authentication.
6. Choose cookie-based sessions, browser token storage, or Backend for Frontend (BFF) according to the threat model.
7. Test leakage, reuse, fixation, cross-site requests, and shared-browser access in Java/Spring applications.

## 2. What is session leakage?

After a user logs in, the system typically creates a **session** to remember authentication state across multiple HTTP requests. The browser sends a credential or session reference on subsequent requests; the server uses it to identify the principal and enforce permissions.

With traditional session cookies, the browser typically stores a server-generated **session identifier** (session ID). The server keeps session state on its side and looks up the session by ID. The cookie is usually a bearer credential: anyone holding a valid value can attempt to use it to continue the session.

**Session leakage** occurs when a session ID, cookie, or session-maintaining token is disclosed outside its intended control boundary. Examples:

- Cookies stolen from a compromised browser or device.
- Session tokens written into URLs, logs, analytics, or crash reports.
- Tokens stored in localStorage and read by malicious JavaScript via XSS.
- An extension with permission to read page data or cookies extracts session information.
- A user leaves a logged-in session on a public computer or shared device.
- A session ID appears in screenshots, support tickets, or shared recordings.

When an attacker uses a leaked session credential to gain access, that is **session hijacking**. Leakage is the disclosure path; hijacking is the takeover act. The two concepts often go together, but are not synonymous.

## 3. Cookies, sessions, and tokens: related components

| Component | Role | Security notes |
|---|---|---|
| **Browser cookie** | Browser mechanism for storing and auto-sending data per domain/path/secure/samesite rules | Cookies can carry session IDs; protect attributes and scope |
| **Session ID** | Identifies a session on the server | Must be strongly random, contain no PII, and be unpredictable |
| **Server-side session** | Authentication state and session context held in server/cache | Can be revoked, expired, and updated centrally |
| **Access token** | Credential for resource servers per audience/scope | If stored in browser, consider exposure to reading or theft |
| **Refresh token** | Credential that issues new tokens | Usually longer-lived privileges; protect strictly and rotate/revoke |
| **Browser storage** | localStorage, sessionStorage, IndexedDB, and other data stores | Same-origin JavaScript can usually read them; do not treat as a secret vault |
| **Browser cache/history** | May retain URLs, responses, or page contents | Avoid placing credentials in URLs; control caching of sensitive content |

Not all applications use cookie sessions. An SPA may send an access token in the Authorization header; a BFF may keep tokens server-side and give only an opaque session cookie to the browser. Each architecture has its own leakage surface.

## 4. Trust boundaries in the browser

The browser is a user-side execution environment. The server cannot rely on JavaScript/UI to keep secrets or enforce authorization on its own. Users can inspect requests, modify state, install extensions, or run other code in the same origin if the application has XSS.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser profile<br/>Cookie, storage, cache"]
    B -->|"HTTPS request + session credential"| G["Ingress / Web server"]
    G --> A["Application / BFF"]
    A --> S["Server-side session store"]
    A --> R["Resource API / Database"]
    X["XSS / malicious extension<br/>or compromised device"] -.-> B
    P["Proxy, analytics, logs"] -.-> G
~~~

Primary boundaries:

1. **User → browser:** users enter data, open tabs, share screens, or use shared devices.
2. **Page script → browser storage:** same-origin scripts can read many types of web data; XSS can abuse this access.
3. **Browser → server:** cookies and tokens traverse the network; TLS protects transport but does not stop endpoint malware from reading data.
4. **Ingress/proxy → application:** logs, tracing, and header forwarding can inadvertently record credentials.
5. **Application → session store:** the server must enforce access control, timeouts, rotation, and revocation.

The goal is to keep session credentials where they can be controlled, restrict where the browser automatically sends cookies, and ensure the server can invalidate sessions when needed.

## 5. How are session cookies sent by the browser?

When the server sends `Set-Cookie`, the browser stores the cookie according to its attributes and policies. On subsequent requests, the browser can automatically add the `Cookie` header if URL, domain, path, secure, and SameSite conditions match.

Example:

~~~http
HTTP/1.1 302 Found
Set-Cookie: __Host-session=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Location: /account
~~~

The value in the example is only a placeholder. A real session ID must have high entropy and be generated using a CSPRNG. Do not build IDs from user IDs, timestamps, emails, or predictable data.

A subsequent request may carry:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=opaque-random-value
~~~

### Important cookie attributes

| Attribute | Effect | Notes |
|---|---|---|
| **Secure** | Browser sends the cookie only over HTTPS connections | Use for session cookies; combine with TLS and HSTS |
| **HttpOnly** | JavaScript cannot read the cookie via document.cookie | Reduces direct XSS extraction; XSS can still send requests under the session |
| **SameSite** | Controls certain cross-site cookie-sending contexts | Lax/Strict/None must be chosen per login and integration flow |
| **Domain** | Expands the cookie to a specified domain/subdomains | Omit Domain unless needed; host-only cookies narrow scope |
| **Path** | Limits URL paths to which the browser sends the cookie | Not a strong security boundary between apps on the same host |
| **Max-Age / Expires** | Defines browser-side cookie lifetime | Browser cookie expiration does not replace server-side timeout/revocation |

### The __Host- prefix

The **__Host-** cookie prefix is enforced by supporting browsers per the rule: the cookie must have Secure, Path=/, and no Domain. This creates a host-only cookie, reducing the risk of another subdomain setting a same-named cookie for the host.

The **__Secure-** prefix requires Secure without the same Domain/Path constraints as `__Host-`. When `__Host-` can be used for session cookies, it is usually a good scope-narrowing choice.

## 6. SameSite, CSRF, and cookie leakage are not the same problem

These concepts are related, but must be distinguished:

- **Session leakage:** an attacker obtains the cookie/session credential value.
- **Session hijacking:** an attacker uses that credential to take over the session.
- **CSRF:** a victim's browser sends a request with cookies to the server because cookies are attached automatically; the attacker does not necessarily read the cookie or response.
- **XSS:** malicious code executes within the application's origin; it can read JavaScript-accessible data and make requests under the user's session.

SameSite reduces some cross-site requests with cookies, but is not a complete solution for all CSRF. Applications need anti-CSRF tokens or equivalent defenses, Origin/Referer checks in appropriate contexts, and server-side authorization.

**CORS is not a mechanism to prevent CSRF or protect cookies from theft.** CORS primarily controls whether the browser lets JavaScript read cross-origin responses. A request can still reach the server in certain cases even if scripts cannot read the response.

HttpOnly prevents JavaScript from directly reading the cookie value, but if XSS runs in the same origin, scripts can still call endpoints using cookies auto-sent by the browser. Thus, XSS must simultaneously be prevented via output encoding, sanitization, CSP, and dependency controls.

## 7. Session leakage via URL, history, and referrer

Do not place session IDs, access tokens, or refresh tokens in URL queries or paths. URLs can be recorded in:

- Browser history, bookmarks, or history sync.
- Web server, reverse proxy, CDN, WAF, and analytics logs.
- Error reports, tracing, monitoring, or support systems.
- Referer headers when the browser navigates to another page.
- Screenshots, shared links, or copied documents.

Unsafe examples:

~~~text
https://app.example.test/account?session=SECRET_SESSION_VALUE
https://app.example.test/callback#access_token=SECRET_ACCESS_TOKEN
~~~

Query strings are sent to the server and easily land in logs. Fragments are not sent in normal HTTP requests, yet can still remain in browser history and be read by JavaScript/extensions. Neither is suitable for holding long-lived session credentials.

### Understanding Referer accurately

Browsers do not put the `Cookie` header into `Referer`. However, if the URL contains a token or sensitive data, that URL may be transmitted in `Referer` depending on `Referrer-Policy` and navigation context. Therefore:

- Never put secrets in URLs in the first place.
- Set an appropriate `Referrer-Policy`, such as `strict-origin-when-cross-origin` or `no-referrer` depending on requirements.
- Limit third-party scripts/analytics on callbacks or sensitive pages.
- Redact query strings in proxies, access logs, and APM.

OAuth Authorization Code Flow may pass a short-lived authorization code via the callback URL per protocol. The code must be protected with `state`, PKCE, exact redirect URI matching, and single-use exchange; never use access tokens or long-lived session IDs in URLs. After callback, redirect to a clean URL and avoid logging sensitive queries.

## 8. Browser storage: localStorage, sessionStorage, and IndexedDB

Browser storage is convenient for applications, but is not designed as a secret vault against same-origin JavaScript.

| Storage location | Characteristics | Risks for sessions/tokens |
|---|---|---|
| **localStorage** | Persists across closing/reopening tabs/browsers until cleared | Readable by same-origin JavaScript; XSS can steal tokens |
| **sessionStorage** | Typically bound to tab/page session | Still readable by same-origin JavaScript; does not stop XSS |
| **IndexedDB** | Browser-side database supporting large data and async APIs | Accessible to same-origin JavaScript; not an XSS-proof token store |
| **HttpOnly cookie** | Browser auto-sends cookie; JS cannot read directly | Reduces XSS extraction risk, yet still requires CSRF protection and server controls |
| **In-memory state** | Data lives in page runtime | Reduces persistence, though still readable by XSS/extensions while page runs |

Do not store refresh tokens or long-lived session secrets in localStorage merely for convenience. If an SPA needs access tokens, consider a BFF or suitable token architecture with narrow scope and short lifetimes. For cookie-based sessions, use HttpOnly, Secure, and appropriate SameSite.

Clearing localStorage on logout is necessary if the app stored data there, but it cannot revoke tokens previously copied. The server must revoke sessions/tokens by design.

## 9. XSS, extensions, and endpoint compromise

### XSS

XSS can occur through unescaped HTML, template injection, dangerous DOM sinks, or compromised dependencies. Consequences depend on where credentials are stored:

- Tokens in localStorage/sessionStorage can be read and exfiltrated.
- HttpOnly cookies cannot be read directly via JavaScript, yet scripts can call APIs under the active session.
- In-memory tokens can be read from runtime or used directly by same-page malware.
- Forms and user inputs can be harvested before submission to the server.

Controls:

- Contextual output encoding and trusted sanitization libraries.
- Content Security Policy restricting external script sources and unnecessary inline scripts.
- Avoiding dynamic string evaluation functions and dangerous DOM manipulations on untrusted data.
- Using Trusted Types when supported by the platform and application.
- Minimizing third-party scripts on login, callback, and sensitive pages.

### Browser extensions

Extensions may be granted permission to read tabs, page contents, or cookies depending on permissions and platform APIs. Users should install extensions from trusted sources, review permissions, and avoid unnecessary extensions on profiles accessing sensitive systems.

Server applications cannot assume extensions are always safe. Minimize exposed sensitive data, protect sessions server-side, and provide ways to revoke sessions when compromise is detected.

### Malware and compromised devices

HttpOnly, SameSite, and TLS do not stop malware with endpoint privileges from reading browser memory, driving sessions, or capturing screens. When a device is compromised, revoke sessions/tokens, handle affected credentials, and require re-authentication from a trusted device.

## 10. Shared browsers, kiosks, and public computers

Session leakage often happens because users forget to log out or leave browsers saving sessions on devices accessible to others.

User measures:

- Do not select "remember me" on public machines or shared profiles.
- Log out when finished and close windows/tabs per service instructions.
- Do not save passwords/sessions into browser profiles shared by multiple people.
- Use separate profiles or guest mode where appropriate; however, private/incognito does not replace logout and does not protect against malware/privileged extensions.
- If forgetting to log out is suspected, use "log out all devices"/session revocation from a trusted device.

Application measures:

- Enforce risk-based idle timeouts and absolute session lifetimes.
- Provide active session viewing/revocation if appropriate.
- Do not rely on closing the browser to terminate the server-side session.
- For kiosks, consider short sessions, non-persistent cookies, automatic termination on inactivity, and clearing client state.
- On logout, server invalidates the session; browser clears cookies via `Set-Cookie` with matching name/path/domain.

## 11. Session fixation and session rotation

**Session fixation** occurs when an attacker forces a victim to use a session ID already known or controlled by the attacker before the victim logs in. If the application keeps the same ID after login, the attacker can use that ID to hijack the authenticated session.

Measures:

1. Generate a new session ID after successful login.
2. Rotate the session ID on privilege-level changes or after completing important step-up auth.
3. Invalidate the old session ID; do not allow the old ID to continue granting access.
4. Do not accept session IDs from URLs or client-chosen parameters.
5. Generate IDs via CSPRNG with sufficient entropy; store state server-side.

Session rotation is not only for login. When a user changes passwords, changes privileges, completes recovery, or elevates privileges, consider rotating or revoking other sessions per policy.

## 12. Timeouts, logout, and revocation

Cookie expiration in the browser does not mean the session has been revoked on the server. If an attacker copied the cookie value earlier, they can continue using it until the server rejects the session.

Required controls:

- **Idle timeout:** expires after a period of inactivity.
- **Absolute timeout:** maximum lifetime regardless of ongoing user activity.
- **Re-authentication:** require re-authentication for sensitive actions or when a session is too old.
- **Server-side invalidation:** mark the session invalid upon logout, compromise, or credential change.
- **Concurrent session policy:** limit or manage multiple sessions by account type.
- **Global logout/revocation:** allow revoking other sessions when needed.
- **Credential-change response:** password changes, recovery, or suspected compromise may trigger session/token revocation.

### Proper logout

A logout flow should:

1. Verify the request and protect against CSRF if cookies are sent automatically.
2. Invalidate the session in the server/session store.
3. Delete the cookie in the browser with matching name and scope, setting `Max-Age=0` or a past `Expires` date.
4. Clear client-side state/cached user data if stored by the application.
5. If refresh tokens or token families exist, revoke them per policy.
6. Redirect to a public page and avoid leaving sensitive pages displayed from cache.

## 13. Cache, back button, and sensitive data

Browsers maintain HTTP caches, memory caches, back-forward caches (BFCache), and page-restoration mechanisms. After logout, sensitive page content might still remain visible in some situations if the application does not manage client state.

For responses containing sensitive data, consider:

~~~http
Cache-Control: no-store
Pragma: no-cache
~~~

`no-store` directs caches not to store responses per HTTP caching semantics. It is not a way to erase screenshots, clipboards, extension data, or user-copied content; nor does it replace server-side authorization.

SPA applications should wipe sensitive state on logout/session invalidation, verify session on page restoration, and avoid rendering stale data merely because state remains in memory. APIs must still reject requests if the session has been revoked.

## 14. BFF: keeping access tokens on the server

**Backend for Frontend (BFF)** is a dedicated backend for browser applications. The browser holds an opaque session cookie to the BFF; the BFF performs OIDC and stores access/refresh tokens server-side, then calls APIs on the browser's behalf.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser<br/>Opaque HttpOnly session cookie"]
    B -->|"Cookie + CSRF defense"| F["BFF<br/>Server session + token store"]
    F <-->|"OIDC authorization code flow"| I["Identity Provider"]
    F -->|"Audience-scoped access token"| A["Resource API"]
    A --> D[("Protected data")]
    X["XSS"] -.-> B
~~~

Advantages:

- Access/refresh tokens do not have to live in JavaScript storage.
- The BFF can centrally manage token rotation, session timeouts, and logout.
- The browser only holds a session credential scoped to the BFF.

Remaining risks:

- The session cookie is a bearer credential and needs appropriate HttpOnly/Secure/SameSite.
- Cookies are sent automatically, so the BFF needs CSRF protection.
- XSS can send requests through the browser under the user's session, even though it cannot read the HttpOnly cookie.
- The BFF must enforce authorization/delegation rather than blindly using a broad service token on behalf of users.
- Server-side token stores and session stores require protection, access control, and auditing.

A BFF reduces certain browser-side token exposure risks, but does not eliminate XSS, CSRF, session hijacking, or authorization flaws.

## 15. Java/Spring: configuring session cookies

Spring Boot configuration example for session cookies:

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-session
        http-only: true
        secure: true
        path: /
        same-site: lax
      timeout: 20m
~~~

Property names and binding may vary across Spring Boot versions. With the `__Host-` prefix, do not configure Domain; the cookie needs Secure and Path=/ to satisfy prefix rules. Enable Secure only in environments with real HTTPS; production should serve the entire application over HTTPS and configure HSTS appropriately.

### Session fixation protection

Spring Security supports changing the session ID after authentication. Skeleton example:

~~~java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/public/**").permitAll()
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId()))
        .csrf(Customizer.withDefaults())
        .logout(logout -> logout
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("__Host-session"))
        .build();
}
~~~

This is an illustrative configuration; verify logout/cookie-deletion behavior with the servlet container and actual cookie name. With the `__Host-` prefix, cookie deletion must use the exact path and omit Domain. If using a custom session repository or distributed sessions, verify that invalidation propagates to the store.

### Preventing caching of sensitive responses

Headers can be added in a controller/filter:

~~~java
response.setHeader("Cache-Control", "no-store");
response.setHeader("Pragma", "no-cache");
~~~

Apply to responses containing sensitive data per policy. There is no need to set an overly broad cache policy that hurts public assets unnecessarily.

## 16. Server-side session verification and avoiding trusting client-asserted browser data

The server must resolve sessions/tokens from verified evidence rather than relying on:

- `userId`, `role`, or `tenant` sent by JavaScript.
- An `isLoggedIn=true` flag in localStorage.
- Custom client-created cookies unverified by the server.
- User-Agent, IP, or device fingerprints as proof of identity.
- Pages still displayed after logout.

With server-side sessions, every request must look up an active session and derive the principal/authorization context from server-side sources. With JWTs, verify signature, issuer, audience, expiration, token type, and policy. Either way, object/tenant authorization must still be performed on the server.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting session IDs in URLs | Exposed via history, logs, referrers, and shared links | Use cookies or headers per architecture |
| Storing refresh tokens in localStorage | XSS can read and steal long-lived tokens | Consider BFF or appropriate storage/rotation |
| Cookie missing HttpOnly | Scripts can directly read the cookie | Enable HttpOnly on session cookies |
| Cookie missing Secure | Can be sent over HTTP if connection is insecure | HTTPS, Secure, and HSTS |
| Cookie Domain spans all subdomains | Compromised subdomain increases cookie risk | Host-only cookies; prefer `__Host-` |
| Using only SameSite against CSRF | Does not cover all flows and configurations | CSRF tokens/Origin checks and authorization |
| Thinking HttpOnly prevents XSS | XSS can still send requests under the session | Prevent XSS and protect APIs |
| Not rotating ID after login | Session fixation | Rotate and invalidate old IDs |
| Only clearing cookies on logout | Copied server session/tokens may remain active | Server-side invalidation/revocation |
| Relying on closing the browser to log out | Session may remain valid on the server | Timeouts, logout, and session revocation |
| Trusting CORS to protect cookies | CSRF and API access may still occur | Separate CORS, CSRF, authentication, and authorization |
| Letting sensitive pages cache long-term | Content may remain visible after logout | Appropriate `no-store`, clear client state, and verify session |

## 18. Test matrix for session leakage through the browser

| Test | Expected result |
|---|---|
| Session cookie missing Secure in production | Misconfiguration detected; production cookies sent only over HTTPS |
| JavaScript reads document.cookie | HttpOnly session cookie does not appear |
| Cookie has unnecessarily broad Domain | Config check flags it; use host-only where appropriate |
| Session cookie uses `__Host-` prefix with Domain | Browser rejects per prefix rules; configuration must be fixed |
| Old session ID after login | Invalidated after session rotation |
| Attacker sends pre-login known session ID | Cannot use old ID to hijack authenticated session |
| Session cookie copied before logout | Server rejects after logout because session is invalidated |
| Cross-site state-changing request | Blocked by CSRF protection per policy |
| XSS runs in origin | Cannot read HttpOnly cookie; API still enforces authorization and XSS controls |
| URL with simulated query token | Secret scanner/log redaction detects; design removes tokens from URLs |
| Sensitive page after logout/back button | API rejects; client clears state and does not display stale data per policy |
| Shared browser after idle timeout | Session expires on the server |
| Cookie expires in browser while server session still exists | Test verifies behavior; server timeout/revocation is authoritative |
| Access token meant for another API | Resource server rejects wrong audience |
| BFF logout | Server session invalidated, cookie cleared, and related tokens revoked per policy |
| Simulated extension/endpoint compromise | Procedure exists to revoke sessions and require re-authentication |
| Browser sends Referer to another origin | URL contains no secrets; Referrer-Policy restricts data appropriately |

Test using synthetic sessions/tokens in a test environment. Never copy real user cookies or access tokens into testing tools, tickets, or logs.

## 19. Analysis scenarios

### Scenario A: token appears in URL

An application puts the session token in the query string to support bookmarking. A user opens the link and navigates to a page with an analytics script.

**Analysis:** The URL can be saved in history, logs, and sent in Referer per policy. Remove tokens from URLs, use architecture-appropriate cookies/headers, redact queries, and inspect stored logs. If a real token was exposed, revoke/rotate per credential type.

### Scenario B: HttpOnly yet session still abused

An application enables HttpOnly on cookies. An XSS flaw lets an attacker run same-origin script and call a data-transfer endpoint.

**Analysis:** The attacker leverages the browser automatically sending the cookie even without reading its value. HttpOnly reduces cookie extraction, but does not prevent actions within the session. Remediate XSS, limit API privileges, enforce CSRF defenses, and audit/revoke sessions upon compromise.

### Scenario C: session does not change after login

An application accepts a pre-login session ID from a source and keeps it unchanged after the user enters a password.

**Analysis:** Session fixation risk exists. Generate a new ID after login, invalidate the old ID, and verify the session store no longer accepts the old ID.

### Scenario D: user forgets to log out on a public machine

A user closes the tab without logging out. The next person reopens the browser profile and accesses the application.

**Analysis:** Closing a tab does not guarantee the server session ended. Use idle/absolute timeouts, server-side logout, non-persistent sessions on kiosks, and a "revoke all sessions" feature.

### Scenario E: logout only clears the cookie

An application sends an empty cookie on logout without invalidating the session in the store. An attacker who copied the cookie earlier can still access the account.

**Analysis:** Logout must revoke state server-side. Clearing the cookie only stops the current browser from sending the value; it does not invalidate copies elsewhere.

## 20. Design and operations process

Before releasing session/browser flows, determine:

1. Is the session credential a cookie ID, access token, or another token; who issues and who verifies it?
2. Could the credential end up in URLs, JavaScript storage, logs, analytics, extension-accessible data, or artifacts?
3. Do cookies have appropriate Secure, HttpOnly, SameSite, host-only, Path, and prefix settings?
4. Do domains/subdomains need to share cookies; is there subdomain takeover risk?
5. How are TLS/HSTS, proxy termination, and HTTP→HTTPS redirects configured?
6. Do session IDs have strong entropy, contain no PII, and rotate after login/privilege changes?
7. How do idle timeouts, absolute timeouts, logout, and global revocation work?
8. How are CSRF and XSS handled separately yet coordinately?
9. Do sensitive responses have appropriate caching policies; does the client clear state after logout?
10. Do shared browsers/kiosks have appropriate timeouts and session-termination flows?
11. If using a BFF, are the token store and session cookies protected and audited?
12. Are session theft, fixation, logout, revocation, and endpoint compromise rehearsed using synthetic credentials?

## 21. Key takeaways

- **Session IDs and session-maintaining tokens are credentials.** Anyone holding a valid bearer credential can attempt to hijack the session.
- **Do not place long-lived sessions/tokens in URLs.** History, logs, analytics, and referrers can leak the data.
- **Session cookies need Secure, HttpOnly, SameSite, and appropriate host/path scope.** Prefer host-only cookies and consider the `__Host-` prefix.
- **HttpOnly reduces JavaScript reading cookies, but does not prevent XSS from making requests.** XSS must be prevented and permissions checked server-side.
- **CSRF, CORS, XSS, and session leakage are distinct issues.** One control does not replace all the others.
- **Rotate session IDs after login and privilege changes.** Revoke old IDs to prevent fixation.
- **Logout must invalidate the session on the server.** Clearing the browser cookie alone does not revoke stolen copies.
- **Shared browsers need explicit timeouts and logout.** Closing tabs or using private mode does not replace session revocation.
- **A BFF can reduce token exposure in the browser**, yet still needs CSRF, XSS defenses, session protection, and authorization.

Protecting sessions through the browser requires controlling where credentials are stored, how the browser sends credentials, what code executes in the origin, and the server-side session lifecycle. When a session can be revoked rapidly, cookies have narrow scope, and applications keep tokens out of URLs/logs/inappropriate storage, the risk of session hijacking drops significantly.
