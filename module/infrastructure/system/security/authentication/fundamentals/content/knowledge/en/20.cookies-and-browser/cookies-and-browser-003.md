# HttpOnly flag — Protecting session cookies from JavaScript

**HttpOnly** is an HTTP cookie attribute that instructs the browser not to allow regular JavaScript APIs to read the cookie value. For login session cookies, this attribute reduces the risk of malicious scripts extracting the session ID via `document.cookie` and exfiltrating it. The browser still automatically sends the cookie in requests that match host, path, HTTPS, and SameSite rules; therefore, HttpOnly protects the confidentiality of the cookie from JavaScript, but does not prevent scripts running in the same origin from making requests under the user's session.

In authentication systems, a cookie typically carries a random session identifier for the server to look up session state. If JavaScript can read the session ID, XSS can steal and replay the session from another environment. HttpOnly blocks this direct reading path. However, if XSS is already executing on a trusted origin, the script can still call APIs, read responses permitted by the same-origin policy, modify data, or initiate sensitive operations. Therefore, HttpOnly must be paired with XSS controls, CSRF protection, Secure, SameSite, session management, and authorization.

## 1. Learning objectives

After this lesson, learners can:

1. Explain what HttpOnly is, where it is set, and how the browser enforces it.
2. Distinguish between JavaScript reading a cookie and the browser automatically sending a cookie in HTTP requests.
3. Describe how HttpOnly mitigates session theft via XSS without blocking session riding.
4. Distinguish the roles of HttpOnly, Secure, SameSite, Domain, Path, and cookie prefixes.
5. Design secure session cookies for web applications and Backend-for-Frontend (BFF) architectures.
6. Explain why HttpOnly does not replace CSRF tokens, Origin checks, or XSS prevention.
7. Inspect cookies in browser DevTools, request headers, and server-side endpoints.
8. Write test cases for XSS, CSRF, session fixation, logout, and cookie attributes.

## 2. How do cookies work in login?

A web application typically creates a session on the server after successful user authentication. The server generates a random session ID, stores the session state in a session store, and sends the ID to the browser via a `Set-Cookie` header. The browser stores the cookie and automatically attaches it to matching requests. The server reads the `Cookie` header, looks up the session ID, and determines which session the request belongs to.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Authentication service
    participant S as Session store
    U->>B: Log in successfully
    B->>A: POST /login
    A->>S: Create random session ID
    S-->>A: Session active
    A-->>B: Set-Cookie: __Host-session=...; HttpOnly; Secure
    B->>B: Store cookie according to attributes
    B->>A: GET /account with Cookie
    A->>S: Look up session
    S-->>A: Valid session
    A-->>B: Return authorized data
~~~

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json
~~~

On a subsequent request, the browser may send:

~~~http
GET /account HTTP/1.1
Host: app.studyhub.example
Cookie: __Host-session=<opaque-random-session-id>
~~~

There is an important distinction:

- Set-Cookie is a response header sent by the server to instruct the browser to store a cookie and its attributes.
- Cookie is a request header sent back by the browser with matching cookie names and values. Attributes such as HttpOnly, Secure, SameSite, Path, and Domain are not sent back as part of the Cookie header.
- The server cannot infer that a cookie is protected by HttpOnly solely from the incoming Cookie request header; this attribute is enforced client-side by the browser. The server must issue the cookie with the proper configuration and test browser behavior.

## 3. What does HttpOnly actually do?

When a cookie has the HttpOnly attribute, the browser prevents regular JavaScript APIs from accessing that cookie's value. For example, if a session cookie has HttpOnly, the command:

The HttpOnly attribute must be set by the server in the Set-Cookie response. JavaScript can create or modify certain cookies via document.cookie, but it cannot add the HttpOnly attribute to turn a script-created cookie into an HttpOnly cookie.

~~~javascript
console.log(document.cookie);
~~~

will not display that session cookie. Other non-HttpOnly cookies on the same origin may still appear in the output, depending on each cookie's scope and attributes.

HttpOnly does not make the cookie disappear from the browser, does not encrypt the cookie, and does not stop the browser from sending the cookie to the server. The browser still automatically attaches the cookie in requests if the cookie matches host/domain, path, secure transport, and SameSite context. This is why applications can use HttpOnly session cookies without the frontend needing to read the session ID.

### 3.1. Scope of protection

| Behavior | Does HttpOnly prevent it? | Explanation |
| --- | --- | --- |
| JavaScript reading session cookie via document.cookie | Yes | The browser does not expose HttpOnly cookies through regular JavaScript APIs. |
| JavaScript directly overwriting an existing HttpOnly cookie of the same name via document.cookie | Cannot modify the HttpOnly attribute of an existing cookie that way | Scripts can create another cookie with the same name and a different scope in some cases; the server must configure tight scope and handle duplicate cookie names carefully. |
| Browser automatically sending the cookie in matching requests | No | This behavior is required to maintain the session. |
| XSS calling fetch to a same-origin API | No | The browser can attach the cookie automatically; the script does not need to read the cookie value. |
| XSS reading same-origin responses allowed by the browser | No | HttpOnly is not an access-control mechanism for response contents. |
| Attacker using a session ID stolen from logs/backups/compromised machine | No | HttpOnly does not revoke or bind a session leaked from another source. |
| CSRF from another website | Not directly | Requires SameSite, CSRF tokens, Origin/Referer checks, and proper request design. |
| Malware, high-privilege extensions, or someone with access to the browser/profile | Not guaranteed | HttpOnly primarily governs regular web script APIs. |

**Correct understanding:** HttpOnly makes it harder to steal the session cookie value via JavaScript; it does not render an XSS-compromised origin harmless.

## 4. HttpOnly and XSS: reduces token theft, does not prevent actions

Cross-site scripting (XSS) occurs when an attacker causes untrusted script to run in the application's origin. If the session cookie lacks HttpOnly, the script can read the cookie value and exfiltrate it. The attacker can then replay the session from another environment until the server revokes it or the session expires.

When the cookie has HttpOnly, that direct reading path is blocked. However, the script is still executing within the valid origin context and can perform actions on behalf of the user.

For example, in a controlled lab environment, a script running in the same origin can call:

~~~javascript
fetch("/api/profile", {
  method: "GET",
  credentials: "same-origin"
}).then(response => response.json())
  .then(data => console.log(data));
~~~

For same-origin requests, the browser typically sends matching cookies automatically. The script does not need to know the session ID. If the endpoint allows data modification and lacks proper CSRF/authorization/reauthentication controls, malicious scripts can perform actions under the user's session. If the response allows same-origin JavaScript reads, the returned data can also be abused.

### 4.1. XSS defenses remain necessary

- Contextually encode output for HTML, attribute, URL, and JavaScript contexts.
- Prefer safe DOM APIs; avoid passing untrusted data into innerHTML or script-execution sinks.
- Use a strict Content Security Policy (CSP), avoiding unsafe-inline/unsafe-eval unless necessary; use nonce/hash where appropriate.
- Consider Trusted Types to reduce DOM XSS sinks in supporting browsers.
- Keep frameworks, template engines, and dependencies updated; audit places rendering user-controlled data.
- Protect sensitive actions with server-side authorization and risk-based step-up/reauthentication.
- Limit session permissions; do not grant unnecessary administrative privileges to a regular session.

HttpOnly is a consequence-mitigation layer. Never use it as an excuse to skip secure coding or XSS testing.

## 5. HttpOnly and CSRF are two different problems

**Cross-site request forgery (CSRF)** exploits the browser's automatic sending of cookies to a target website. Another page can cause the browser to make a request to an application where the victim is logged in. Because the cookie is attached automatically, the server may receive a request carrying a valid session without knowing whether the user intended it.

HttpOnly does not block that. The browser still sends HttpOnly cookies according to cookie rules. Therefore, multiple defense layers are needed:

1. Set SameSite=Lax or Strict according to product flows; only use SameSite=None when cross-site cookies are needed and always pair with Secure.
2. Use CSRF tokens for state-changing requests in cookie-based session models.
3. Validate Origin and/or Referer per policy for sensitive requests; do not rely solely on headers that clients may omit in some contexts.
4. Do not use GET for state-changing operations.
5. For sensitive APIs, enforce permissions and transaction conditions on the server.
6. Design CORS accurately; CORS is not a general CSRF defense and does not replace CSRF tokens.

~~~mermaid
flowchart TD
    A["Browser has session cookie"] --> B["Same-origin page calls API"]
    A --> C["Cross-site page sends request"]
    B --> D["Cookie is sent if matching"]
    C --> D
    D --> E["Server checks session"]
    E --> F["Check CSRF token / Origin / policy"]
    F --> G{"Request valid and authorized?"}
    G -->|Yes| H["Execute action"]
    G -->|No| I["Reject"]
~~~

SameSite can reduce many CSRF scenarios, but should not be treated as the sole protection. Test redirect behavior, same-site subdomains, request methods, and older clients.

## 6. Coordinating with other cookie attributes

Secure session cookies typically combine multiple attributes with distinct responsibilities:

| Attribute | Effect | Does not solve |
| --- | --- | --- |
| HttpOnly | Prevents regular JavaScript from reading the cookie value | Does not prevent auto-sending cookies on requests, XSS session riding, or CSRF. |
| Secure | Only sends the cookie over a secure HTTPS channel per browser rules | Does not prevent XSS or phishing on a valid origin. |
| SameSite | Controls sending the cookie in same-site/cross-site contexts | Does not replace full CSRF protection or authorization. |
| Domain | Expands the host scope that can receive the cookie when set | Overly broad Domain widens the subdomain scope that can receive the cookie. |
| Path | Restricts the paths to which the browser sends the cookie | Not a strong security boundary between applications on the same host. |
| Max-Age / Expires | Defines how long the browser retains the cookie | Does not guarantee the server-side session is still valid or unrevoked. |
| Priority | Eviction priority hint when the browser needs to purge cookies | Not an authentication or secret-protection attribute. |

### 6.1. Recommended configuration for session cookies

An example typically suited for a same-origin web application:

~~~http
Set-Cookie: __Host-session=<random-opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- Secure: transmitted only over HTTPS.
- HttpOnly: unreadable by regular JavaScript.
- SameSite=Lax: reduces sending the cookie on many cross-site requests; verify compatibility with product SSO/redirect flows.
- Path=/: cookie applies host-wide.
- No Domain: the cookie is host-only.
- `__Host-` prefix: browsers supporting prefixes require the cookie to have Secure, Path=/, and no Domain.

The `__Host-` prefix helps prevent certain cookie-overwriting risks from subdomains and narrows the host scope. If an application needs a cookie shared across multiple subdomains, trade-offs must be carefully evaluated; do not arbitrarily add `Domain=.example.com` to sensitive session cookies.

### 6.2. SameSite Strict, Lax, and None

| Value | General behavior | Considerations |
| --- | --- | --- |
| Strict | Restricts cookies in cross-site navigations/requests | Stronger protection in many scenarios, but may disrupt UX for links arriving from external emails/websites. |
| Lax | Allows cookies in certain safe top-level navigations, usually GET; restricts many other cross-site requests | Common balance point for web sessions; callback flows must be tested. |
| None | Allows cookies in cross-site contexts | Requires Secure; enable only when genuinely needed, such as certain embedded flows or cross-site architectures. |

"Site" in SameSite is not identical to "origin": scheme and registrable domain affect how the browser classifies a site. Two subdomains can be considered same-site while still being two different origins. This matters when multiple applications or subdomains do not share the same trust level.

## 7. Duplicate cookie names, Domain, and Path

Browsers can store multiple cookies with the same name under different Domain/Path values. The server may receive multiple pairs with the same name in the `Cookie` header; order must not be relied upon as a guarantee for choosing the safe cookie. Applications must avoid configuring duplicate session cookie names across multiple paths/domains, and parsers must handle duplicate names explicitly and safely.

Risk example:
- app.example.com sets a host-only session cookie.
- An untrusted subdomain could set a cookie with the same name and a broader Domain if configuration allows it.
- The browser sends multiple cookies with the same name; differing framework/parser handling can lead to session confusion or cookie tossing.

Measures:
- Use the `__Host-` prefix for session cookies when appropriate.
- Omit Domain if subdomain sharing is unnecessary.
- Use distinct cookie names per application.
- Avoid treating Path as a security boundary; applications on the same host can still interact in complex ways.
- Test parser/framework behavior with duplicate cookie names; do not arbitrarily pick the first/last value without policy.

## 8. Designing session cookies in authentication

HttpOnly works best when the cookie contains only an **opaque session ID** rather than full permissions or sensitive data. The server keeps session state in the session store and can revoke it when needed.

### 8.1. Session IDs must be sufficiently random

- Generate with a CSPRNG, with high entropy and not derived from user ID, timestamp, or sequential data.
- Do not include personal information or client-modifiable roles.
- Do not place the session ID in URLs.
- Do not reuse a pre-login session ID after successful authentication.
- Rotate the session ID after login, step-up, permission changes, or sensitive events per policy.
- Store active/revoked status, subject, creation time, idle/absolute expiry, and required metadata server-side.

### 8.2. Pseudocode example for issuing a session

~~~text
onSuccessfulAuthentication(user):
    sessionId = secureRandomValue()
    sessionStore.create(
        id=sessionId,
        subject=user.id,
        createdAt=now,
        lastSeenAt=now,
        absoluteExpiresAt=policy.absoluteExpiry,
        status="active"
    )

    setCookie(
        name="__Host-session",
        value=sessionId,
        path="/",
        secure=true,
        httpOnly=true,
        sameSite="Lax"
    )
~~~

This is conceptual logic. In practice, cookies must be issued via standards-compliant HTTP responses; the session store needs consistent TTL and revocation mechanisms. Never log or trace `sessionId`.

### 8.3. Logout and revocation

Logout must invalidate the session server-side, then instruct the browser to delete the cookie via Set-Cookie with the same name and matching scope, accompanied by Max-Age=0 or an expiration time in the past. Only deleting the cookie in the browser without revoking the session server-side can allow a stolen session ID to remain active elsewhere.

Example response to delete a host-only cookie:

~~~http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

The server must still mark the session revoked or delete the session record. When tokens/sessions span multiple devices, distinguish logging out the current device from logging out all sessions.

## 9. HttpOnly in SPAs and Backend-for-Frontend

SPAs typically need to call APIs after a user logs in. There are two main patterns:

### 9.1. Browser holds an HttpOnly session cookie

The browser automatically sends the cookie to same-origin APIs. JavaScript does not read the session ID; the frontend only receives business results from the API. This works well when the backend manages sessions and cookies are properly configured.

With fetch, same-origin requests usually send credentials under the default `same-origin` mode. For cross-origin requests, the client generally needs `credentials: "include"` and the server must have an accurate CORS credentials policy, a specific origin, appropriate cookie SameSite settings, and CSRF protection. Never use wildcard `Access-Control-Allow-Origin: *` with credentials.

### 9.2. Backend-for-Frontend (BFF)

The BFF keeps access/refresh tokens on the server. The browser only holds an HttpOnly session cookie to the BFF; the BFF calls downstream APIs using server-side tokens. This reduces direct browser storage of long-lived bearer tokens.

~~~mermaid
flowchart LR
    JS["SPA JavaScript"] -->|"Request + session cookie"| BFF["BFF backend"]
    BFF -->|"Session lookup"| S[("Session/token store")]
    BFF -->|"Server-side access token"| API["Resource API"]
    API --> DATA[("Data")]
    BFF -->|"Authorized response"| JS
~~~

HttpOnly does not automatically create a BFF. The BFF must protect its session cookies, CSRF, authorization, and token storage like any backend. If XSS executes in the SPA, the script can still call the BFF under the user's session and read authorized responses. Thus, a BFF reduces direct token theft risk, but does not replace XSS prevention.

## 10. Common misconfigurations

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Session cookie missing HttpOnly | Scripts can read the value via JavaScript APIs | Set HttpOnly on the server and test the response. |
| Cookie missing Secure | Risk of transmission over insecure connections on misconfigured paths/configs | Mandate HTTPS and Secure; deploy HSTS appropriately. |
| Using SameSite=None without Secure | Modern browsers may reject the cookie or behave unexpectedly | Use None only when needed and pair with Secure. |
| Letting all subdomains receive the session cookie | Weak subdomains can expand cookie read/write exposure | Prefer host-only and `__Host-` if architecture allows. |
| Treating HttpOnly as complete XSS protection | Scripts can still call APIs and perform actions | Prevent XSS and restrict privileges/enforce step-up server-side. |
| Treating HttpOnly as CSRF protection | Browser still auto-sends cookies on matching requests | Use SameSite, CSRF tokens, Origin/Referer, and proper method design. |
| Only clearing the cookie on logout | Stolen session may remain valid on another device | Revoke the session server-side and clear the browser cookie. |
| Session ID not rotated after login | Session fixation may exist | Generate a new ID after authentication/privilege escalation. |
| Long-lived cookie without server idle timeout | Abandoned sessions can remain active | Enforce idle and absolute expiry server-side. |
| Cookie contains unverified permissions | Client/session claims can be abused if poorly designed | Store an opaque session and enforce authorization server-side. |
| Inconsistent Domain/Path usage | Duplicate cookie names, unintended scope | Standardize names and scope; inspect parser behavior. |

## 11. Testing HttpOnly

Testing must demonstrate both sides: scripts cannot read the cookie, yet the browser still sends the cookie so the application functions. Do not look only at the login UI.

### 11.1. Inspecting response headers

After a successful login, inspect `Set-Cookie` in the Network panel or integration tests. The session cookie must have HttpOnly, Secure, SameSite, and the proper scope. Do not test by looking for the string `HttpOnly` inside the `Cookie` request header, because the browser does not send that attribute back to the server.

### 11.2. Testing JavaScript access

In the DevTools Console of the application origin:

~~~javascript
document.cookie
~~~

An HttpOnly session cookie must not appear in the output. Other non-HttpOnly cookies (if any) may still appear. Verify with automated browser tests on the proper domain/HTTPS and target browser versions.

### 11.3. Verifying the browser sends the cookie

Call a same-origin endpoint requiring authentication. In the Network panel, verify the request carries the corresponding `Cookie` header and the server recognizes the session. If using fetch, verify credentials mode and domain/path/SameSite.

### 11.4. Testing XSS limitations

In an authorized test environment:
- Verify scripts cannot read the session cookie value via `document.cookie`.
- Verify a same-origin script can still call test endpoints using the automatically attached cookie.
- Verify state-changing endpoints require appropriate CSRF protection, authorization, and step-up.
- Verify CSP/encoding/Trusted Types and other XSS controls prevent untrusted scripts from executing.

The goal is to prove HttpOnly reduces session ID extraction while exposing the misconception that it stops all XSS impact.

### 11.5. Acceptance test suite

| Case | Expected result |
| --- | --- |
| Login response issues session cookie | Includes HttpOnly, Secure, SameSite, and policy-compliant scope. |
| document.cookie read from same origin | No HttpOnly session cookie value present. |
| Browser calls same-origin API after login | Cookie is still sent and server resolves the correct session. |
| Insecure HTTP request | Secure cookie is not sent over HTTP per browser policy. |
| Forged cross-site request | Blocked/restricted by SameSite/CSRF token/Origin policy; HttpOnly is not treated as the sole barrier. |
| XSS script attempts to read cookie | Cannot read the HttpOnly session cookie. |
| XSS script calls same-origin test endpoint | Browser may still send the cookie; endpoint must enforce action/CSRF/authorization controls. |
| Session cookie from untrusted subdomain | Cannot overwrite a valid `__Host-` cookie under prefix rules of supporting browsers. |
| Pre-login session ID reused | Test fails; server must rotate the session ID. |
| Logout | Session is revoked server-side and cookie is deleted with matching scope. |
| Session exceeds idle/absolute expiry | Server rejects even if the browser still retains the cookie. |
| Duplicate cookie names with different Domain/Path | Parser and policy do not select the wrong session; misconfiguration is detected. |
| BFF calls downstream API | Browser does not receive refresh tokens; BFF keeps tokens server-side and checks authorization. |
| CORS credentialed request | Only allowed origins, specific credentials policy, and CSRF are checked. |

## 12. Hands-on exercise: protecting the StudyHub session cookie

**Context:** StudyHub is a learning application with an SPA at `app.studyhub.example`, a backend at the same origin behind a reverse proxy, and APIs for managing profiles/grades. After login, the backend issues a session cookie. Some APIs allow updating email addresses and modifying grades.

### 12.1. Design requirements

1. Choose the cookie name, Domain, Path, Secure, HttpOnly, SameSite, and Max-Age, and justify each attribute.
2. Decide whether the session ID is opaque or self-contained; how the server stores subject, status, idle/absolute expiry, and permissions.
3. Diagram the flows for login, API requests, logout, and session revocation.
4. Analyze an XSS scenario: a script cannot read the cookie but calls APIs under the user's session.
5. Analyze a CSRF scenario: an external website causes the browser to send an email-change request.
6. Build defenses: HttpOnly, Secure, SameSite, CSRF tokens, Origin validation, CSP, output encoding, and authorization.
7. Identify which actions require reauthentication/step-up, such as changing recovery email or modifying grades.
8. Write tests proving the session cookie cannot be read via JavaScript yet is still sent automatically by the browser on valid requests.

### 12.2. Self-assessment questions

1. Which response header sets HttpOnly, and why can JavaScript not enable it on a cookie?
2. Why does the browser still send HttpOnly cookies in requests?
3. How does HttpOnly prevent XSS from stealing the session ID?
4. Why can XSS still call same-origin APIs under the user's session?
5. What different problems do HttpOnly and SameSite solve?
6. Why does a Secure cookie still need HttpOnly?
7. What conditions does `__Host-` require and what boundary does it help narrow?
8. Why should a broad Domain not be used for session cookies when subdomain sharing is unnecessary?
9. What must logout do on the server in addition to deleting the cookie?
10. Which risks does a BFF reduce and which risks does it not solve?

**Completion criteria:** Learners can accurately explain how the browser protects and sends cookies, configure session cookies according to proper trust boundaries, distinguish XSS from CSRF, design logout/expiry, and write tests proving HttpOnly is not mistaken for a comprehensive security control.

## 13. Further reading

- **RFC 6265bis / HTTP State Management Mechanism**: cookie model, attributes, and browser behavior; consult the current specification.
- **MDN — Set-Cookie and HttpOnly**: how browsers store and send cookies.
- **OWASP Session Management Cheat Sheet**: session IDs, cookie attributes, rotation, timeouts, and logout.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet**: SameSite, CSRF tokens, and Origin checks.
- **OWASP Cross Site Scripting Prevention Cheat Sheet**: XSS prevention and limiting malicious script impact.
- **OWASP ASVS**: turning cookie/session requirements into verification criteria.

In real deployments, inspect target browsers, domains/subdomains, HTTPS termination, reverse proxies, SSO redirects, and SPA/BFF models. **HttpOnly is an essential attribute for protecting the confidentiality of session cookies from JavaScript; a session is only secure when cookies, server-side sessions, XSS, CSRF, logout, and authorization are designed together.**
