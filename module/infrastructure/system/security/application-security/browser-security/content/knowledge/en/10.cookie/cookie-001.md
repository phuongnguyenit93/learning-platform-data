# What is a Cookie? State Storage and Session Security Mechanisms in Browsers

## 1. What is a cookie?

An **HTTP cookie** is a small piece of data that a server asks a browser to store, after which the browser can automatically send the matching cookie in subsequent requests. Cookies help HTTP—which does not maintain state across requests on its own—support needs such as authentication, shopping carts, language preferences, session analytics, and remembering certain settings.

A basic flow:

1. The user visits a website.
2. The server sends a response with a **Set-Cookie** header to ask the browser to store a cookie.
3. The browser stores the cookie according to its attributes and current policies.
4. When the user accesses a matching URL, the browser automatically selects the allowed cookies to send in the **Cookie** header.
5. The server reads the cookie, identifies the associated session or state, and returns a response.

Cookies are an important part of the security boundary between the browser, origin, site, and web application. Cookies directly affect session authentication, SameSite, CSRF, CORS, and application defense layers. However, a cookie is only a medium for storing/sending data; **a cookie by itself does not prove the user is authorized to perform an action**. The server must still authenticate, validate the session, and enforce authorization for every operation.

This lesson belongs to the **Cookie** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The goal is to understand the cookie mechanism in HTTP and how to configure cookies to reduce the risks of session hijacking, XSS, and CSRF.

After this lesson, you will be able to:

- Describe the flow of Set-Cookie, cookie storage, and sending Cookie in requests.
- Distinguish between host-only cookies, cookies with Domain, and Path scope.
- Explain the Expires, Max-Age, Secure, HttpOnly, SameSite, and Partitioned attributes.
- Configure session cookies following the principle of least privilege.
- Understand the limitations of HttpOnly, Secure, and SameSite and their relationship with XSS/CSRF.
- Inspect cookies in DevTools and verify real requests.

## 2. Why does HTTP need cookies?

HTTP is designed around a request/response model. Each request is typically processed independently; the server does not inherently know that the current request belongs to the user who sent a previous request.

For example, a user logs in successfully and then navigates to their profile page. Without a mechanism to link the two requests, the server must find a way to identify which login session the second request belongs to.

Cookies provide a common mechanism:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: POST /login (login credentials)
    S-->>B: 200 OK + Set-Cookie: session=opaque-id
    Note over B: Store cookie according to scope and attributes
    B->>S: GET /account + Cookie: session=opaque-id
    Note over S: Look up session, verify validity
    S-->>B: 200 OK (account page)
```

The value of a session cookie is usually a random, unpredictable **session identifier**. The server uses that identifier to look up session data on the server side: which user is logged in, the expiration time, current permissions, and revocation status.

A cookie does not necessarily need to contain all user data. For applications with server-side sessions, the cookie only needs to carry a random session ID. If a cookie is exposed, an attacker can use it as a bearer credential until the session expires or is revoked; therefore, both the cookie and the session lifecycle must be protected.

## 3. The Set-Cookie and Cookie flow

### 3.1. Server creates a cookie using Set-Cookie

Example response after logging in:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-session=K9x...random...; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

The Set-Cookie header instructs the browser to store a cookie named `__Host-session` with the session value. The attributes after the semicolons define the scope and how the cookie is handled.

The server can send multiple Set-Cookie headers in the same response, one separate header per cookie:

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
```

Do not arbitrarily combine multiple Set-Cookie headers into a single comma-separated string. The Expires attribute itself contains a comma in its date format, and Set-Cookie has its own parsing rules.

### 3.2. Browser sends cookies using Cookie

When a request matches, the browser sends:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-session=K9x...random...; theme=dark
```

The Cookie header normally contains only name/value pairs. Attributes such as Path, Domain, Secure, HttpOnly, SameSite, and Expires **are not sent back in the Cookie header**. They are metadata the browser uses to decide which cookies are stored, accessed, or attached.

The server should not trust a cookie value merely because it came from a browser. Non-browser clients can craft arbitrary Cookie headers; every session ID, token, and received value must still be verified.

### 3.3. Cookies are not the same as localStorage or sessionStorage

| Mechanism | Automatically sent in HTTP requests? | Readable by JavaScript? | Common purposes |
|---|---|---|---|
| Standard cookie | Yes, when matching scope/policy | Possible, except HttpOnly | Sessions, preferences, small state |
| localStorage | No | Yes | Long-lived client-side data |
| sessionStorage | No | Yes | Per-tab/page-session data |
| IndexedDB | No | Yes via API | Structured client-side data |

Cookies with the HttpOnly attribute can be hidden from JavaScript while still being automatically sent by the browser to the server. localStorage and sessionStorage have no equivalent HttpOnly attribute; scripts running within the origin can read their data, so sensitive session bearer tokens should not be stored there if avoidable.

## 4. How are cookies stored and selected for sending?

The browser does not send every cookie on every request. It selects cookies matching the host/domain, path, security scheme, expiration, SameSite, partitioning, and browser privacy policies.

You can visualize the process:

```mermaid
flowchart TD
    A["Request URL + request context"] --> B["Filter out expired cookies"]
    B --> C["Match host / Domain"]
    C --> D["Match Path"]
    D --> E["Check Secure and connection context"]
    E --> F["Check SameSite / site context"]
    F --> G["Third-party / partition policies"]
    G --> H["Request Cookie header"]
```

This is a conceptual model; the actual algorithm also includes ordering rules, storage limits, cookie prefixes, partition keys, and browser-version-specific details.

### 4.1. Domain and host-only cookies

If a server sets a cookie **without the Domain attribute**, the cookie is **host-only**: it applies only to the host that created the cookie.

```http
Set-Cookie: session=abc; Path=/; Secure; HttpOnly
```

If the response came from `app.example.com`, the host-only cookie is sent only to `app.example.com`; it does not automatically apply to `api.example.com` or `admin.example.com`.

If the server specifies:

```http
Set-Cookie: shared=abc; Domain=example.com; Path=/; Secure
```

the cookie can apply to `example.com` and matching subdomains. Browsers do not allow a website to set a cookie for a public suffix such as `com` or `co.uk`. A leading dot in Domain (e.g., `.example.com`) is ignored under modern rules; it does not create a different type of wildcard.

**Recommendation:** Use host-only cookies if you do not need to share cookies across subdomains. The Domain attribute widens the scope where the cookie is sent, thereby increasing the number of applications that can affect that cookie.

### 4.2. Path

Path restricts the URL paths that the browser considers eligible to receive the cookie:

```http
Set-Cookie: admin_pref=compact; Path=/admin; Secure
```

This cookie matches paths under `/admin` according to path-matching rules, but does not match `/account` simply for being on the same host.

Path **is not a trustworthy security boundary between applications**. Documents on the same host can have different ways to access cookies; Path does not isolate processes, DOMs, or permissions. Do not use Path to protect secret cookies from untrusted applications on the same host. If isolation is needed, use separate hosts/subdomains with appropriate cookie design.

### 4.3. Port is not part of cookie scope

Cookies are not separated by port the way origins are.

For example:

```text
http://localhost:8000
http://localhost:9000
```

These two URLs have different origins because their ports differ. However, a cookie eligible for the `localhost` host can be sent to both ports if the other attributes match. Therefore, do not treat running an application on a different port as cookie isolation.

Cookies are also not bound to a scheme in a way that creates two independent cookie jars for HTTP and HTTPS; the Secure attribute controls sending over a secure channel. Always use HTTPS and Secure for production session cookies.

## 5. Lifetime: Expires and Max-Age

A cookie can be a session cookie or a cookie with an explicit expiration.

### 5.1. Expires

Expires specifies an expiration timestamp in HTTP-date format:

```http
Set-Cookie: remember=1; Expires=Wed, 31 Dec 2026 23:59:59 GMT; Path=/
```

After the expiration time, the browser stops sending the cookie and may remove it from storage. The client's clock, session restore, and storage policies can affect behavior; do not use cookies as a trusted source of time for business logic.

### 5.2. Max-Age

Max-Age specifies the lifetime in seconds:

```http
Set-Cookie: preference=dark; Max-Age=2592000; Path=/
```

2,592,000 seconds equals 30 days. A Max-Age of 0 or a negative value instructs the cookie to expire immediately.

If both Expires and Max-Age are specified, **Max-Age takes precedence** in browsers compliant with modern standards.

### 5.3. Session cookies are not guaranteed to disappear on browser close

A cookie without Expires/Max-Age is commonly called a session cookie. It typically lives for the duration of the browser session, but the concept of a "browser session" depends on the implementation. Some browsers restore sessions after a restart and may restore session cookies as well.

Therefore, the server must still enforce session expiration, idle expiration, session ID rotation, and session revocation according to policy. Do not rely on the user closing the window to terminate a security session.

### 5.4. Deleting cookies

To delete a cookie, the server sends a cookie with the same name and `Max-Age=0` or an `Expires` date in the past. It must use the exact Domain/Path scope used when creating the cookie:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

If the original cookie was a host-only cookie with `Path=/`, the deletion response must target the same name and corresponding scope. If multiple cookies with the same name were created at different paths/domains, each specific cookie may need to be deleted.

## 6. Key security attributes

### 6.1. Secure

Secure instructs the browser to send the cookie only over a channel considered secure, typically HTTPS:

```http
Set-Cookie: session=abc; Secure
```

For session cookies, Secure should always be used in production. Secure reduces the risk of cookies being sent over unencrypted HTTP, but it does not by itself prevent XSS, CSRF, or compromise at an HTTPS endpoint. A Secure cookie does not provide an absolute integrity mechanism against all active network attack scenarios; the entire application should use HTTPS and HSTS to reduce downgrade/mixed transport risks.

Some browsers have a local development exception for `localhost`. Do not use that exception as a production configuration.

### 6.2. HttpOnly

HttpOnly prevents JavaScript from accessing the cookie via APIs such as `document.cookie`:

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly
```

When XSS occurs, malicious scripts cannot directly read the value of an HttpOnly cookie. However, the browser can still automatically send the cookie in requests generated by the script if the request meets other conditions. Therefore, XSS can still:

- Read page content that the current script is allowed to access.
- Send state-changing requests under the victim's session.
- Retrieve API data that the current user is authorized to read.
- Manipulate the UI or initiate transactions if the application lacks additional confirmation.

**HttpOnly reduces the risk of direct cookie theft; it does not eliminate the consequences of XSS.**

### 6.3. SameSite

SameSite controls whether a cookie is sent in certain cross-site request contexts. Three common values:

| Value | General behavior |
|---|---|
| Strict | Strictly restricts the cookie in cross-site contexts; may disrupt navigation flows from external websites |
| Lax | Allows the cookie in certain cross-site top-level navigations using safe methods such as GET; typically blocks cookies in cross-site iframes/subresources |
| None | Allows the cookie in cross-site contexts if other conditions are met; modern browsers require Secure |

Example:

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

If SameSite is omitted, many modern browsers apply a Lax-like default. Some implementations have a temporary exception for newly created cookies for a short window of time. Explicitly declare the attribute rather than relying on default behavior.

SameSite does not block all CSRF:

- Lax still allows cookies in certain top-level navigations using GET.
- A sibling subdomain can be same-site while being cross-origin; requests from it may be classified as same-site.
- Cookies are not the sole source-authentication measure; the server needs CSRF tokens, Origin/Referer checks, or Fetch Metadata as appropriate.
- Third-party cookie blocking mechanisms can block cookies even when `SameSite=None; Secure` is set.

### 6.4. Partitioned

The Partitioned attribute relates to **CHIPS (Cookies Having Independent Partitioned State)** in supporting browsers. Cookies are stored per partition bound to the top-level site, allowing an embedded service to maintain separate state per top-level site.

```http
Set-Cookie: widget_session=abc; Secure; HttpOnly; SameSite=None; Partitioned; Path=/
```

For example, the same payment widget embedded on two different top-level sites can receive two separate partitioned cookies. Partitioned is not an authentication mechanism and does not replace CSRF protection. Support and interaction with third-party cookie policies vary by browser; testing in target environments is required.

## 7. Cookie prefixes and secure session cookie configuration

Modern browsers support certain cookie name prefixes to enforce additional conditions when storing a cookie. The prominent ones are `__Host-` and `__Secure-`.

### 7.1. The __Secure- prefix

A cookie starting with `__Secure-` must be set from a secure origin and have the Secure attribute in prefix-supporting browsers:

```http
Set-Cookie: __Secure-preference=dark; Secure; Path=/
```

This prefix does not require host-only and does not automatically set `Path=/`; Domain can be used if other rules allow it. Therefore, it is not as strong as `__Host-` constraints in restricting host scope.

### 7.2. The __Host- prefix

A cookie starting with `__Host-` must satisfy these conditions:

- Set from a secure origin.
- Has the `Secure` attribute.
- Has `Path=/`.
- Has no `Domain` attribute, meaning it is host-only.

Example session cookie:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

These constraints help reduce the risk of a sibling subdomain setting a cookie with the same name and a broader Domain or creating a cookie with a narrower Path. Browsers that do not support prefixes may not enforce the corresponding guarantees, so proper host design and session validation are still necessary.

### 7.3. A baseline configuration for session cookies

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Explanation:

- **Name `__Host-session`:** enforces host-only and `Path=/` constraints in browsers supporting the prefix.
- **Random value:** an unpredictable session identifier generated by a cryptographic random number generator.
- **Secure:** sent only over a secure channel.
- **HttpOnly:** prevents scripts from directly reading the cookie.
- **SameSite=Lax:** reduces certain cross-site cookie-bearing requests while still supporting normal top-level navigation.
- **No Expires/Max-Age:** a session-scoped cookie on the browser side; the server must still enforce actual session expiration.
- **Cache-Control: no-store:** prevents caches from storing sensitive responses under HTTP caching policies; not a cookie attribute.

Depending on business requirements, an application may choose Strict or None. If cross-site cookies are needed for SSO/iframes, design dedicated CSRF protection and check third-party cookie policies.

## 8. JavaScript and cookies

### 8.1. document.cookie

JavaScript can read/write cookies that do not have HttpOnly and match the current document:

```js
// Read cookies that JavaScript is allowed to see.
console.log(document.cookie);

// Write a cookie within a matching host/path scope.
document.cookie = "theme=dark; Path=/; Max-Age=2592000; SameSite=Lax";
```

Assigning to `document.cookie` does not overwrite the entire cookie store. Each assignment typically adds or updates a single cookie matching the name and scope. JavaScript cannot use `document.cookie` to read HttpOnly cookies or set HttpOnly itself.

### 8.2. Why not store session tokens in JavaScript storage?

If a session bearer token is stored in `localStorage` or a non-HttpOnly cookie, XSS can read and exfiltrate the token. An HttpOnly cookie reduces the ability to directly extract the session ID via JavaScript.

However, using HttpOnly does not render XSS harmless: scripts can still send requests under the current session. XSS prevention still requires output encoding, sanitization, avoiding dangerous DOM sinks, CSP, and Trusted Types when appropriate.

If an application uses tokens in JavaScript due to architectural requirements, it must evaluate XSS risk, token lifetime, refresh/revocation, CSP, device protection, and permission scopes. No client-side storage replaces secure session design.

### 8.3. Cookie Store API

Some browsers support the Cookie Store API for working asynchronously with cookies, including in certain service worker contexts. This API has its own limitations and does not allow JavaScript to read HttpOnly cookies. `document.cookie` remains common; choose the API based on target browser support.

## 9. Cookies, SOP, CORS, and CSRF

This is the most important point when evaluating cookies in web security: **the browser can automatically send cookies based on request context**, whereas SOP/CORS primarily govern data read access.

### 9.1. Cookies do not follow origin port boundaries

Two URLs:

```text
https://app.example.com:8443
https://app.example.com:9443
```

have different origins because their ports differ. However, cookies have no port attribute; if host/path/scheme and other policies match, a cookie can be sent to both ports.

Therefore, do not place applications with different trust levels on the same hostname on different ports and expect cookies to be isolated.

### 9.2. CORS is not CSRF protection

Suppose a user is logged into `bank.example` and visits `attacker.test`. The attacker's page can submit a form to `bank.example`. The browser may send the request even though JavaScript on the attacker's page is not allowed to read the response.

CORS can prevent scripts from reading responses; it does not necessarily prevent requests from being sent. Therefore, the server needs:

- CSRF tokens verified for state-changing actions.
- Appropriate SameSite cookie attributes.
- Policy-based Origin/Referer checks and Fetch Metadata where appropriate.
- Not using GET for state-changing actions.
- Authentication and authorization for every request.

### 9.3. CSRF token example

The server generates a token bound to the session and renders it into the form:

```html
<form method="post" action="/profile/email">
  <input type="hidden" name="csrf_token" value="RANDOM_SESSION_BOUND_TOKEN">
  <input type="email" name="email">
  <button type="submit">Update</button>
</form>
```

The server verifies the token against the current session before updating the email:

```js
function updateEmail(req, res) {
  const session = requireAuthenticatedSession(req);
  const submittedToken = req.body.csrf_token;

  if (!constantTimeEqual(submittedToken, session.csrfToken)) {
    return res.status(403).send("CSRF validation failed");
  }

  // Validate email data and permissions before saving.
  return saveEmail(session.userId, req.body.email);
}
```

This is illustrative pseudocode; session validation, constant-time comparison, input validation, and data persistence must be properly implemented in a real framework. Tokens must be unpredictable, bound to the session/context, and never accepted merely because the client submitted any arbitrary value.

### 9.4. SameSite and sibling subdomains

SameSite classifies cookies by site, not by origin. For example, `app.example.com` and `upload.example.com` can be same-site yet cross-origin. If `upload.example.com` allows users to upload malicious HTML, requests from that page to `app.example.com` may still be considered same-site.

Do not use SameSite as the sole boundary between sibling applications. Use host-only cookies, CSRF tokens, and request origin verification for sensitive actions.

## 10. Session lifecycle and login protection

Session cookies typically contain a session ID, so cookie security must be tied to server-side session management.

### 10.1. Generating secure session IDs

A session ID should:

- Be generated using a cryptographically secure random number generator.
- Have sufficient entropy to resist guessing/brute force.
- Not contain personal information or permissions in directly readable form.
- Be transmitted over HTTPS and stored in a cookie with appropriate Secure, HttpOnly, and SameSite attributes.
- Have its state, expiration, and revocation capability verified by the server.

Do not generate session IDs yourself using timestamps, incremental numbers, `Math.random`, or predictable data.

### 10.2. Session fixation and ID rotation

After a user logs in or elevates privileges, the server should **generate a new session ID** and invalidate the old ID. This reduces the risk of an attacker forcing a victim to use a session ID already known to the attacker.

General flow:

1. The user submits login credentials.
2. The server authenticates successfully.
3. The server generates a new session ID using a CSPRNG.
4. The server binds the new session to the authenticated identity/permissions.
5. The server revokes the pre-login session ID.
6. The server sends Set-Cookie with secure attributes.

Upon password change, risk detection, logout, or privilege revocation, the server needs to invalidate sessions appropriately. Deleting the cookie in the browser is insufficient if the server-side session remains valid.

### 10.3. Logout and revocation

Logout should be performed on both sides:

- The server marks the current session ID as invalid or deletes the session record.
- The server sends Set-Cookie with `Max-Age=0` using the matching name and scope so the browser deletes the cookie.

If only the client-side cookie is deleted without revoking the server-side session, a previously copied cookie can still be used. Conversely, revoking the session on the server side is the decisive step for access control.

### 10.4. Idle timeout and absolute timeout

The server can enforce:

- **Idle timeout:** the session expires after a period of inactivity.
- **Absolute timeout:** the session expires after a maximum total duration, even if the user remains active.
- **Rotation:** changing the session ID periodically or after privilege-elevation events.
- **Revocation:** revoking sessions upon logout, password change, or compromise detection.

Cookie Expires/Max-Age and server-side session expiration are two distinct layers. A cookie remaining in the browser does not mean the session is still valid; a deleted cookie also does not automatically revoke the session on the server side.

## 11. Practice: inspecting cookies in DevTools

### Exercise A — Observing Set-Cookie and Cookie

1. Open a test website of yours over HTTPS or a localhost environment.
2. Open DevTools → **Network**.
3. Perform an action that creates a cookie, such as logging into a demo environment.
4. Select the corresponding response and inspect **Response Headers → Set-Cookie**.
5. Select a subsequent request to the same host and inspect **Request Headers → Cookie**.
6. Open the **Application/Storage → Cookies** tab to view Name, Value, Domain, Path, Expires/Max-Age, Secure, HttpOnly, and SameSite.

Comparison: the attributes used to select cookies do not appear in the Cookie header sent to the server; the request carries only names/values.

### Exercise B — Testing HttpOnly

Create a test cookie:

```http
Set-Cookie: demo_http_only=secret; Path=/; HttpOnly; SameSite=Lax
```

After the response is processed, open the Console and run:

```js
console.log(document.cookie);
```

The `demo_http_only` cookie does not appear in `document.cookie`, but can be seen in DevTools Storage and in matching requests. Do not use real session values in practice exercises.

### Exercise C — Testing Path and host-only

Create two cookies on a test host:

```http
Set-Cookie: root_cookie=one; Path=/
Set-Cookie: admin_cookie=two; Path=/admin
```

Visit `/` and `/admin/page`, and observe which cookies are sent in Network. Next, try setting a cookie without Domain and visiting another subdomain to observe that a host-only cookie is not shared with subdomains.

### Exercise D — Comparing SameSite

If you have two separate test sites, configure the cookies:

```http
Set-Cookie: strict_demo=s; Path=/; Secure; SameSite=Strict
Set-Cookie: lax_demo=l; Path=/; Secure; SameSite=Lax
Set-Cookie: none_demo=n; Path=/; Secure; SameSite=None
```

From a different site, create an iframe or perform a top-level navigation to the cookie-receiving site. In DevTools → Network, inspect the **Cookies** column and any blocked-cookie reasons if present. Results also depend on the browser's third-party cookie policy, partitioning, and request type.

Do not use these experiments to conclude that all browsers behave identically. Record the browser/version, request type, top-level site, and frame ancestry when comparing.

## 12. Reference configurations and business decisions

| Need | Baseline configuration | What to evaluate |
|---|---|---|
| Standard web session | `__Host-session; Secure; HttpOnly; SameSite=Lax; Path=/` | CSRF token, session timeout, rotation, revocation |
| Session needing cookies blocked on cross-site navigation | `SameSite=Strict` | SSO, links from email, payments, external login flows |
| Cookie needed in cross-site iframe | `SameSite=None; Secure` | Third-party cookie restrictions, partitioning, CSRF, authentication |
| Low-sensitivity UI preferences | Non-HttpOnly cookie if client needs to read | Do not store secrets; restrict scope and lifetime |
| Cookie meant only for a specific host | Do not set Domain | Avoid sharing credentials with sibling subdomains |
| Cookie for embedded widget needing partitioning | `Partitioned; Secure; SameSite=None` | Browser support and per-top-level-site state design |

These are starting points for design, not mandatory configurations for every product. Test real-world flows such as SSO, payments, redirects from email, partner iframes, subdomains, and APIs.

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Cookies are sent on every request." | Browsers filter by host/domain, path, expiration, Secure, SameSite, partitioning, and privacy policies. |
| "The HttpOnly attribute prevents XSS." | It prevents JavaScript from reading the cookie; XSS can still send requests under the victim's session. |
| "Secure means the cookie cannot be stolen." | Secure restricts sending over insecure channels; HTTPS/HSTS and other defense layers are needed. |
| "SameSite replaces CSRF tokens." | SameSite reduces some cross-site cookie-bearing requests; it does not cover all contexts or sibling subdomains. |
| "CORS prevents cross-site requests." | CORS primarily controls response reading; requests may still be sent. |
| "A cookie with Path=/admin is secret from /." | Path is not a security boundary between applications on the same host. |
| "A cookie without Domain is sent to all subdomains." | Omitting Domain creates a host-only cookie. |
| "Cookies are separated by port." | Cookies do not use ports like SOP; applications on the same host at different ports can receive the cookie. |
| "Session cookies definitely disappear when closing the browser." | Session restore can recover them; the server must manage timeouts and revocation itself. |
| "Deleting the cookie is a complete logout." | The server-side session must be revoked first, then the client-side cookie deleted. |
| "SameSite=None guarantees third-party cookies are always sent." | Browsers may block third-party cookies or partition them under their own policies. |
| "If a cookie contains a session ID, the server doesn't need permission checks." | Every request still requires session validation and business authorization checks. |

## 14. Cookie security checklist

When reviewing session cookies or cookies containing sensitive data, verify:

1. **Transport:** Production uses HTTPS; session cookies have `Secure`; HSTS is deployed appropriately.
2. **Script access:** Session cookies have `HttpOnly`; mitigate XSS using output encoding, CSP, and Trusted Types where appropriate.
3. **Scope:** Prefer host-only; consider `__Host-`; use `Domain` only when subdomain sharing is genuinely needed.
4. **Path:** Do not use Path as a security isolation measure.
5. **SameSite:** Choose Strict/Lax/None based on business flows and still include CSRF tokens.
6. **Lifetime:** Reasonable Max-Age/Expires; server enforces idle/absolute timeouts and revocation mechanisms.
7. **Session ID:** Cryptographically random, unpredictable, rotated after login/privilege elevation.
8. **Logout:** Revoke server-side session and delete cookie with matching scope.
9. **Cross-site:** Verify iframes, SSO, third-party cookies, CHIPS, and target browser policies.
10. **Server validation:** Do not trust client-sent Cookie headers; validate session, authorization, and CSRF checks for every sensitive operation.
11. **Cache:** Sensitive responses have appropriate caching policies, typically `no-store` when needed.
12. **Observability:** DevTools and server logs do not record raw cookie/session token values; mask or omit credentials in logs.

## 15. Review questions

1. What problem in HTTP do cookies solve?
2. What is the difference between Set-Cookie and Cookie?
3. How does a host-only cookie differ from a cookie with Domain?
4. Why is Path not a security boundary?
5. Are cookies separated by port like origins?
6. What risks do Secure and HttpOnly protect against, and what are their limitations?
7. Under what cross-site scenario might SameSite=Lax send a cookie?
8. Why does CORS not replace CSRF tokens?
9. What conditions does the `__Host-` prefix require?
10. Why must logout revoke the session on the server side?
11. What need do partitioned cookies address?
12. Why is XSS still dangerous when a session cookie has HttpOnly?

**Suggested answers:** (1) Associating HTTP requests with state/sessions. (2) Set-Cookie is a response instructing storage; Cookie is a request sending name/value pairs. (3) Host-only is sent only to the host that set it; Domain can share down to matching subdomains. (4) Documents on the same host are not securely isolated by Path. (5) No. (6) Secure restricts transmission over HTTP; HttpOnly prevents scripts from reading directly, but neither blocks CSRF/XSS on its own. (7) Certain cross-site top-level navigations using safe methods like GET. (8) CORS primarily controls reading responses; requests can still be sent. (9) Secure, `Path=/`, no Domain, and a secure origin. (10) Deleting a cookie does not invalidate an already-copied session ID. (11) Storing separate cookies per top-level site for embedded contexts. (12) XSS scripts can still make requests with cookies automatically attached.

## 16. References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): Foundation of the HTTP cookie protocol.
- [HTTP State Management Mechanism — 6265bis draft](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): Updates on cookies, SameSite, and modern behavior; check document version status when referencing.
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies): Overview of cookies, attributes, and session management.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Syntax for Set-Cookie, Secure, HttpOnly, SameSite, Domain, Path, and prefixes.
- [MDN — Document.cookie](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie): Client-side JavaScript cookie API limitations.
- [MDN — Cookies Having Independent Partitioned State (CHIPS)](https://developer.mozilla.org/en-US/docs/Web/Privacy/Privacy_sandbox/Partitioned_cookies): Partitioned cookies and the Partitioned attribute.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): Generating, protecting, rotating, and revoking session IDs.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, SameSite, and request source checks.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS prevention and limitations of protection layers.

**Connection to the web security model:** Cookies are a mechanism by which browsers store and automatically send data according to scope and request context. Origin, site, and cookie scope are distinct concepts: cookies are not separated by port, SameSite evaluates site context, while SOP/CORS manage data access permissions by origin. Secure applications must combine cookie flags, server-side session management, CSRF tokens, XSS prevention, and appropriate resource embedding policies.
