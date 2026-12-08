# HttpOnly Attribute

> **Chapter:** Cookie  
> **Course:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

Login session cookies typically hold an identifier that the browser automatically sends to the server on matching requests. If JavaScript can read this identifier, a **Cross-Site Scripting (XSS)** vulnerability can allow an attacker to extract the cookie value and use it in another environment. The **`HttpOnly`** attribute is designed to reduce that risk: the cookie is still managed by the browser and sent in HTTP requests, but script-side APIs such as `document.cookie` are not allowed to read its value.

`HttpOnly` is a useful defense layer for authentication cookies, yet it does not make an application immune to XSS. Malicious scripts can still use the victim's session to send requests, read data the page is authorized to read, and perform actions in the user's context. Therefore, `HttpOnly` must be combined with XSS prevention, CSRF protection, `Secure`, `SameSite`, session management, and server-side authorization.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how `HttpOnly` alters JavaScript's access to cookies.
2. Create HttpOnly cookies via the `Set-Cookie` response header.
3. Distinguish between scripts **reading a cookie value** and the browser **automatically sending the cookie in requests**.
4. Explain why HttpOnly reduces session theft via XSS yet does not stop session riding.
5. Distinguish `HttpOnly`, `Secure`, `SameSite`, `Domain`, `Path`, and the `__Host-` cookie prefix.
6. Design secure session cookies and identify when CSRF tokens are needed.
7. Verify cookie behavior in DevTools and real requests.

## 2. What is HttpOnly?

`HttpOnly` is a **cookie attribute** declared by the server in the `Set-Cookie` header. When a cookie carries this attribute, the browser forbids non-HTTP APIs from accessing its value. In page JavaScript, that cookie does not appear in `document.cookie`.

Example server response:

```http
HTTP/1.1 200 OK
Set-Cookie: session_id=opaque-random-value; Path=/; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
```

The browser stores the cookie with its declared attributes. When a subsequent request satisfies domain/host, path, expiration, `Secure`, and `SameSite` conditions, the browser can automatically attach the cookie to the request. JavaScript cannot read the value of `session_id` via `document.cookie`.

**HttpOnly does not encrypt the cookie.** The value is still stored and sent over HTTP according to cookie rules. To protect it in transit, use HTTPS and `Secure`; to restrict sending contexts, consider `SameSite` and anti-CSRF measures.

## 3. How it works: unreadable by JavaScript, still sent by the browser

Suppose the server sets a cookie:

```http
Set-Cookie: __Host-session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

The page may run:

```js
console.log(document.cookie);
```

The output will not contain `__Host-session`. However, when JavaScript calls a same-origin API:

```js
const response = await fetch("/api/profile");
const profile = await response.json();
```

the browser can still automatically send the session cookie in the request because it is a same-origin request and Fetch defaults to `credentials: "same-origin"`. The server receives the cookie in the `Cookie` header, identifies the session, and returns a response according to the user's permissions.

```mermaid
sequenceDiagram
    participant JS as Page JavaScript
    participant B as Browser
    participant S as Server
    S-->>B: Set-Cookie: session=...; HttpOnly; Secure
    B-->>JS: document.cookie (omits session)
    JS->>B: fetch('/api/profile')
    B->>S: GET /api/profile + Cookie: session=...
    S-->>B: Session-scoped response
    B-->>JS: Response readable as permitted
```

This is the core point: `HttpOnly` restricts **script access to cookies**, rather than disabling the browser's cookie mechanism. Applications can use session cookies without needing JavaScript to know the session ID value.

## 4. What does HttpOnly protect against XSS?

XSS occurs when untrusted data enters a page in a way that causes the browser to execute attacker-controlled code. If a session cookie lacks HttpOnly, an XSS script can try:

```js
// Illustrating behavior only on a lab cookie without HttpOnly.
const visibleCookies = document.cookie;
```

If the authentication cookie is readable, the script can exfiltrate that value. An attacker can then use the cookie on another client to impersonate the session as long as the cookie/session remains valid and accepted by the server.

When the cookie has HttpOnly, direct reads via `document.cookie` cannot retrieve the session value. This **reduces a common exfiltration path** and makes moving the session cookie to another device via the page's JavaScript APIs harder.

However, XSS remains a severe vulnerability. Malicious scripts running within the application's origin can still:

- Call same-origin APIs; the browser automatically attaches matching HttpOnly cookies.
- Read API responses the page is permitted to read, such as profile or account data.
- Modify DOM content, scrape displayed data, or read data in JavaScript memory.
- Submit forms, alter information, initiate transactions, or perform actions the current user is authorized to perform.
- Attempt to exfiltrate obtained data if network/CSP policies and other controls allow.

Thus, HttpOnly **reduces the risk of stealing the cookie value**, yet does not stop an attacker from **using the browser as the logged-in user**. This capability is often called *session riding* or *authenticated action through XSS*.

## 5. Reading cookies and using sessions are two different things

| Action | Cookie with HttpOnly |
| --- | --- |
| Read value via `document.cookie` | Not allowed |
| Read value via page Cookie Store API | Not allowed to access HttpOnly cookies |
| Create HttpOnly cookie via `document.cookie` | Not possible; this attribute is set by HTTP responses |
| Browser automatically sends cookie in matching requests | Yes |
| Same-origin `fetch` using default credentials | Can send matching cookies |
| XSS calls APIs the user is authorized to call | Still possible |
| XSS reads same-origin responses the page can read | Still possible |
| JavaScript reads `Set-Cookie` response header | No; it is a forbidden response header |

`Set-Cookie` is a special response header. JavaScript cannot read it via `fetch` like a normal header; adding its name to `Access-Control-Expose-Headers` does not make it readable either. The browser processes `Set-Cookie` internally to update the cookie store.

Do not design frontends around reading session cookies. If the UI needs to know login state, provide an endpoint or bootstrap payload returning only the necessary status—for example, `GET /api/session`—and ensure the server returns only information appropriate for the current session.

## 6. HttpOnly must be set by the server

The HttpOnly attribute is sent in `Set-Cookie`:

```http
Set-Cookie: session_id=...; HttpOnly; Path=/; Secure; SameSite=Lax
```

JavaScript cannot upgrade an existing cookie to HttpOnly by assigning to `document.cookie`. If an application needs an HttpOnly session cookie, the backend or server component managing sessions must issue the cookie with that attribute.

Conceptual configuration example:

```js
// Pseudocode: exact option names depend on framework/session library.
setSessionCookie(response, sessionId, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  // Omit Domain if you want a host-only cookie.
});
```

Option names and syntax vary across frameworks. Inspect the final `Set-Cookie` response coming from the application/proxy to confirm the attribute is actually sent rather than trusting source-code config alone.

## 7. HttpOnly does not replace Secure and SameSite

These three attributes are often used together yet protect against different problems:

| Attribute | Primary effect | Does not solve |
| --- | --- | --- |
| `HttpOnly` | Prevents script APIs from reading cookie values | Does not stop XSS from using the session, does not prevent CSRF alone |
| `Secure` | Sends cookies only over appropriately secure connections (HTTPS) | Does not stop JavaScript from reading cookies without HttpOnly; does not authorize |
| `SameSite` | Restricts sending cookies in many cross-site contexts | Does not block all CSRF, does not isolate same-site subdomains |

Example session cookie:

```http
Set-Cookie: __Host-session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

Here:

- `Secure` instructs the browser to send the cookie only over HTTPS.
- `HttpOnly` blocks scripts from reading the cookie.
- `SameSite=Lax` reduces cookie sending in many cross-site requests, though exceptions remain such as certain safe top-level navigations.
- `Path=/` applies the cookie across all paths on the host.
- The `__Host-` prefix enforces extra cookie constraints: requires `Secure`, `Path=/`, and no `Domain` in browsers supporting the prefix.

If an application genuinely needs cookies in cross-site contexts, `SameSite=None; Secure` may be needed, in which case appropriate CSRF protection must be designed and browser third-party cookie blocking/partitioning policies evaluated.

## 8. Cookie scope: host-only, Domain, and Path

HttpOnly does not determine which hosts or paths receive a cookie. Scope attributes remain independently meaningful.

### 8.1 Host-only cookies

If the server omits the `Domain` attribute, the cookie is restricted to the host that issued it:

```http
Set-Cookie: session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

A cookie set from `app.example.com` is not automatically sent to `api.example.com` merely because both hosts are same-site.

### 8.2 Cookies with Domain

```http
Set-Cookie: session=...; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie can be sent to matching hosts under that domain and subdomains per cookie rules. This widens the scope that must be defended: a subdomain takeover or XSS on a subdomain can elevate risks to same-site flows, even though scripts still cannot read HttpOnly cookies.

### 8.3 Path

`Path` limits which paths the browser sends the cookie to. However, Path is not a reliable security boundary between applications on the same host. Do not use `Path=/admin` as a substitute for separate origins, authorization, or application isolation.

### 8.4 The `__Host-` prefix

For sensitive authentication cookies, the `__Host-` prefix helps bind the cookie to the issuing host:

```http
Set-Cookie: __Host-session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

A `__Host-` cookie must be set in a secure context, have `Secure`, have `Path=/`, and have no `Domain` per prefix rules in supporting browsers. It prevents sharing cookies via the Domain attribute and reduces certain cross-subdomain cookie-overwriting risks. It does not prevent XSS on the host using the session, nor does it replace authorization/CSRF checks.

## 9. HttpOnly and CSRF

CSRF occurs when a user's browser sends a request to a logged-in application in a way that tricks the server into mistaking the request for an intentional user action. Automatic cookie attachment by the browser is a key reason cookie-based sessions need anti-CSRF defenses.

`HttpOnly` does not prevent CSRF. In fact, HttpOnly cookies are still sent automatically by the browser on matching requests; that is precisely how applications maintain sessions without JavaScript needing to know the value.

For example, an external page can attempt to submit a form to a state-changing endpoint. If the cookie is sent and the server lacks CSRF checks, the action can proceed even though the external page's script cannot read the cookie or response.

Defenses should be layered according to architecture:

- `SameSite` cookies appropriate for application flows.
- Server-verified CSRF tokens for state-changing operations.
- `Origin`/`Referer` or Fetch Metadata checks as additional signals.
- Never using GET for data-modifying operations.
- Server-side authentication, authorization, and business-state checks.

If using double-submit cookies, design anti-forgery tokens and proper binding; do not assume any JavaScript-readable cookie alone suffices. Some designs require tokens delivered via HTML or a dedicated response body/header while keeping the session cookie HttpOnly.

## 10. HttpOnly and XSS: a mitigation, not a root fix

HttpOnly is an impact-mitigation layer after a malicious script has already executed. It does not eliminate the XSS source. Vulnerabilities must be fixed where data enters and where data is rendered:

- Use context-aware output encoding for HTML, attributes, URLs, CSS, and JavaScript.
- Prefer safe DOM APIs such as `textContent` when displaying plain text.
- Avoid dangerous sinks such as `innerHTML`, `outerHTML`, and `document.write` with untrusted data.
- When rendering user-supplied HTML is necessary, use a vetted and properly configured sanitizer.
- Deploy CSP with nonces/hashes and restrict script sources; avoid `'unsafe-inline'` unless justified and evaluated.
- Consider Trusted Types to limit passing arbitrary strings into dangerous DOM sinks in supporting browsers.
- Control dependencies and third-party scripts running in origins with access to sensitive data.

A safer DOM example:

```js
const message = new URLSearchParams(location.search).get("message") ?? "";
document.querySelector("#message").textContent = message;
```

If XSS still occurs, HttpOnly helps restrict reading the session ID, yet does not stop scripts from reading page content or calling APIs under the user's privileges. Thus, XSS prevention remains the primary defense.

## 11. Session riding and reducing impact when XSS occurs

When an HttpOnly cookie cannot be read directly, an attacker can still leverage the authenticated browser. The server sees a request with a valid cookie and can execute the action if other defense layers are missing.

Impact-reduction measures:

1. **Least privilege:** each account and session holds only necessary permissions.
2. **Additional verification for sensitive actions:** changing email, changing passwords, payments, exporting data, or altering MFA may require password re-entry, WebAuthn, or an appropriate verification step.
3. **CSRF protection:** prevents external sites from exploiting the browser to send cookie-bearing requests.
4. **Session timeouts and lifecycle limits:** idle timeouts, absolute timeouts, session revocation, rotation after login or privilege changes.
5. **Behavioral monitoring:** detecting anomalies in rate, device, location, or action sequences per privacy and risk policy.
6. **Data minimization:** APIs return only necessary fields; avoid allowing one request to dump all account data.
7. **Script control:** CSP, Trusted Types, and dependency management reduce XSS or unwanted script execution.

Do not demand re-authentication on every request, as it ruins usability. Identify high-consequence actions and apply step-up authentication appropriately.

## 12. Designing secure session cookies

A session cookie for an HTTPS application might look like:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

This is an example configuration; lifetime and SameSite should be tuned to product flows. Design points:

- Session IDs should be strong random values containing no personal information or client-decodable privileges.
- The server stores session state or uses a token mechanism with proper lifecycle and revocation design.
- Rotate session IDs after login, privilege elevation, or critical authentication events to reduce session fixation.
- Revoke sessions upon logout, password change, or incident detection per policy.
- Set appropriate `HttpOnly`, `Secure`, `SameSite`, and host/path scope.
- Prefer host-only cookies or `__Host-` when sharing cookies across subdomains is unnecessary.
- Use HTTPS throughout the entire flow; consider HSTS to reduce HTTP access risks.
- Avoid storing session IDs in `localStorage` or `sessionStorage` if the goal is preventing JavaScript from reading credentials.

`Max-Age` and `Expires` control cookie lifetime in the browser; they do not guarantee the server-side session has been invalidated. The server must enforce timeouts and session revocation independently. If a cookie expires while the server session is still alive, the old cookie is no longer sent automatically by the browser; if the server session is revoked, a still-stored cookie is also rejected.

## 13. HttpOnly vs. tokens in localStorage

Some applications store access tokens in `localStorage` so JavaScript can read them and attach them to an `Authorization` header. This differs from HttpOnly session cookies:

| Credential location | Readable by JavaScript? | Automatically sent per cookie rules? | Typical XSS impact |
| --- | --- | --- | --- |
| HttpOnly cookie | No via script APIs | Yes, if request meets cookie/credentials conditions | Harder to directly extract value; session can still be used to call APIs |
| Non-HttpOnly cookie | Yes via `document.cookie` if matching | Yes | Can read and exfiltrate cookie value |
| `localStorage` | Yes | No; app typically attaches to header manually | Can read and exfiltrate token |
| In-memory variable | Yes to scripts in the same context | Not automatic | Can be read/exploited when XSS runs in that context |

No credential storage location eliminates XSS. HttpOnly reduces scripts' ability to directly grab session cookies; tokens in `localStorage` are typically easier to read when XSS occurs. Conversely, auto-sent cookies introduce CSRF risk, requiring SameSite and CSRF protection. The choice depends on SPA architecture, backend, OAuth/OIDC, token lifetime, revocation capability, and threat model.

## 14. Verifying HttpOnly in DevTools

Perform in a local/lab environment using test accounts. Do not share real session cookies or write them to logs.

### Test A — Comparing cookies with and without HttpOnly

Create two lab cookies via responses:

```http
Set-Cookie: visible_lab=visible-value; Path=/; Secure; SameSite=Lax
Set-Cookie: protected_lab=protected-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

In the Console:

```js
console.log(document.cookie);
```

**Expected:** `visible_lab` may appear if cookie conditions match; `protected_lab` does not appear.

### Test B — Verifying the browser still sends HttpOnly cookies

From the same origin, call a lab endpoint:

```js
const response = await fetch("/api/whoami");
console.log(await response.json());
```

In DevTools → Network, select the request and inspect Request Headers/Cookies (display varies by browser). Check server logs indicating whether the lab cookie was sent and the test session recognized. Do not log raw cookie values.

**Expected:** Matching HttpOnly cookies are attached by the browser even though `document.cookie` cannot read them.

### Test C — HttpOnly does not prevent session riding

In a lab app with an endpoint returning dummy data only, simulate a script running in the origin by calling the API:

```js
const response = await fetch("/api/lab-profile");
const profile = await response.json();
console.log("Readable lab data:", profile);
```

Do not perform destructive actions or exfiltrate data externally. Observe the server receiving the lab session and returning data.

**Expected:** The script does not know the session ID, yet the browser uses the session when sending the request. This is why HttpOnly does not replace XSS defense.

### Test D — Inspecting `Set-Cookie` and cookie scope

In Network, select the login response and inspect the `Set-Cookie` header. Confirm `HttpOnly`, `Secure`, `SameSite`, `Path`, and presence/absence of `Domain`. Compare against the Application/Storage → Cookies tab. HttpOnly cookies are typically still displayed in the user's DevTools, yet do not appear in `document.cookie`.

**Expected:** Actual response configuration matches the design policy. That DevTools shows the cookie does not mean page JavaScript is permitted to read it.

### Test E — Testing CSRF independently

In the lab, create a POST endpoint changing a dummy value using an HttpOnly session cookie. Send a request from another lab page; test with CSRF tokens enabled/disabled and vary SameSite across test configurations.

**Expected:** HttpOnly does not block the request on its own; the server requires CSRF protection and authorization checks. Record whether the cookie was sent, whether the request reached the server, and whether the server accepted the operation.

## 15. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming HttpOnly prevents XSS | XSS can still read page data and call APIs using the current session | Fix XSS at the source; use CSP/Trusted Types and HttpOnly as an additional layer |
| Assuming HttpOnly prevents CSRF | Browsers still send matching cookies in cross-site/same-site requests | SameSite, CSRF tokens, Origin/Fetch Metadata, and server checks |
| Setting HttpOnly while omitting Secure | Cookie can still be sent over HTTP if other conditions permit | Use HTTPS and `Secure`; consider HSTS |
| Using `Domain=example.com` unnecessarily | Widens cookie scope to subdomains | Use host-only or `__Host-` when appropriate |
| Storing session ID in localStorage and assuming HttpOnly applies | JavaScript can still read the token | Use server-issued HttpOnly cookies if architecture fits |
| Using HttpOnly cookies for data the frontend needs to read directly | Frontend cannot read directly, leading to weak workarounds | Provide a minimal status/data endpoint from the server |
| Not rotating or revoking sessions | Cookies leaked elsewhere can be reused for a long time | Rotation, timeouts, and server-side revocation |
| Checking only source-code configuration | Proxies/frameworks may strip or overwrite Set-Cookie | Verify actual response headers in Network and integration tests |

## 16. Self-check questions

1. Why does an HttpOnly cookie not appear in `document.cookie` yet still appear in `Cookie` requests to the server?
2. If XSS cannot read the session ID, what else can a malicious script do inside the application's origin?
3. How does HttpOnly differ from `Secure` and `SameSite`?
4. Why is HttpOnly not an anti-CSRF measure?
5. How does a host-only cookie differ from a cookie with `Domain`? What does `__Host-` reinforce?
6. Why can `Set-Cookie` not be read by the frontend like an ordinary response header?
7. If the UI needs to know login status without knowing the session ID, how should the API be designed?
8. What defense layers reduce the impact of session riding after XSS occurs?

## 17. Key takeaway

`HttpOnly` instructs the browser **not to expose cookie values to script APIs**, helping reduce the risk of XSS directly reading and stealing session cookies. The browser can still automatically send cookies in matching requests, so XSS scripts can still use the victim's session to call APIs and perform actions within their permissions.

For authentication cookies, consider `HttpOnly; Secure; SameSite`, narrow scope with host-only or `__Host-` when appropriate, manage session lifecycle, and defend against CSRF. Simultaneously fix XSS at the source via output encoding, safe DOM APIs, CSP, and Trusted Types. **HttpOnly reduces credential extraction; it does not turn an XSS-vulnerable page into a safe page.**
