# Cookie Secure, HttpOnly, and SameSite Attributes

In web applications, cookies commonly help browsers remember login sessions, UI preferences, or functional identifiers. For **cookies carrying authentication credentials**, the three attributes **`Secure`**, **`HttpOnly`**, and **`SameSite`** are essential controls governing **transport channel**, **JavaScript accessibility**, and **cross-site contexts in which browsers may automatically send the cookie**.

However, these three attributes **do not replace authentication, authorization, CSRF tokens, XSS controls, or server-side session management**. An application can set all three properly and still suffer from BOLA/IDOR, session fixation, token leakage in logs, or missing object-level API authorization.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** (inspecting code and configuration) from **DAST** (observing running applications), read and verify findings, handle false positives, and integrate checks into CI/CD using **Semgrep**, **CodeQL**, and **OWASP ZAP**. This lesson uses session cookies throughout to illustrate why source code inspection and browser/HTTP response observation must complement each other.

> **Foundational principle:** `Secure` restricts cookie transmission over insecure HTTP; `HttpOnly` restricts page JavaScript from reading cookies; `SameSite` restricts certain cross-site cookie-sending contexts. **All three protect different boundaries**, and cookies must be verified on **actual deployment responses**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how the `Set-Cookie` header creates cookies and the `Cookie` header resends them; identify where the three attributes are set and enforced by the browser.
2. Accurately analyze `Secure`, `HttpOnly`, and `SameSite=Strict|Lax|None`, stating what they protect **and what they do not protect**.
3. Distinguish **origin** from **site**, understanding why two subdomains can be **cross-origin yet same-site**.
4. Read the cookie-sending matrix across navigations, forms, `fetch`, images, iframes, and redirects.
5. Identify relationships between cookies, **CSRF**, **XSS**, **CORS**, session lifecycle, and tenant/object authorization.
6. Inspect cookies using browser DevTools, ZAP, and integration tests; avoid misinterpreting 401, 403, 302, missing sessions, or proxy rewrites.
7. Write sample configurations for **Spring Boot/Spring Security** and **Express/`express-session`**, then verify real `Set-Cookie` headers instead of assuming from one config file.
8. Triage cookie findings in Semgrep, CodeQL, or ZAP and build safe regression tests in CI/CD.

## 1. How Do Cookies Work?

Cookies are an HTTP state mechanism. A server sends `Set-Cookie`, while the browser stores the cookie under applicable rules and sends `Cookie` on matching requests.

```mermaid
sequenceDiagram
    autonumber
    actor U as User / Browser
    participant A as HTTPS application
    participant S as Session store
    U->>A: POST /login, credentials over HTTPS
    A->>S: Authenticate and create session
    S-->>A: Random Session ID
    A-->>U: Set-Cookie: __Host-session=...; Secure; HttpOnly; SameSite=Lax; Path=/
    U->>A: GET /account + Cookie: __Host-session=...
    A->>S: Look up session and principal permissions
    S-->>A: Matching user/role/tenant
    A-->>U: Account page authorized for principal
```

Example response header:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax

{"authenticated":true}
```

On the next request, the browser sends:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<redacted>
Accept: text/html
```

**Very important note:** the request `Cookie` header sends only **name and value**; it does not repeat `Secure`, `HttpOnly`, or `SameSite`. Those attributes are defined in `Set-Cookie` when the cookie is issued/updated, and the **browser** enforces them.

Never report “cookie lacks `HttpOnly`” just because the word `HttpOnly` does not appear in the request `Cookie` header. Inspect the **`Set-Cookie` on the cookie-issuing response**, the cookie's purpose, and the browser context.

### 1.1. Session Cookies Do Not Necessarily Embed Full Identity

A session cookie typically carries only an **unpredictable random session ID**; the server holds corresponding state in a session store. Some apps use signed or encrypted cookie values, with different revocation/timeout properties. In all cases, **login session cookies are sensitive credentials**.

Cookies may also store:
- Language preferences.
- Light/dark theme choices.
- Analytics or non-sensitive preferences.
- CSRF tokens in certain designs.
- Shopping cart state.

Do not apply identical security verdicts to **session cookies** and **preference cookies**. Determine which cookies **the server accepts as credentials** or store sensitive data.

### 1.2. Cookies Can Originate from Multiple Layers

`Set-Cookie` can be emitted by:
- The Spring Boot/Express/Django application.
- An authentication gateway, SSO, or BFF.
- A reverse proxy/CDN or middleware.
- Session management frameworks.
- Another route issuing a same-named cookie with a different `Path`.

Therefore, **SAST seeing configuration in source does not guarantee runtime responses match**. DAST over HTTPS against the right staging artifact verifies actual output.

## 2. Summary of the Three Attributes in One Table

| Attribute | Primary Browser Rule | Risk Mitigated | What It Does **Not** Solve |
| --- | --- | --- | --- |
| **`Secure`** | Sends cookie only over connections deemed secure, normally **HTTPS** | Cookie transmission over unencrypted HTTP | XSS, CSRF, local machine cookie access, log leaks |
| **`HttpOnly`** | Hides cookie from page JavaScript via APIs like `document.cookie` | Certain forms of cookie theft via XSS | XSS in general, requests sent by XSS scripts, CSRF |
| **`SameSite=Strict`** | Strongly restricts cookies on **cross-site** requests, including many navigations | Many CSRF vectors relying on auto-sent cookies | XSS, same-site requests, all navigations, and permission logic |
| **`SameSite=Lax`** | Sends cookies in same-site contexts and certain **top-level cross-site safe-method** navigations | Many standard cross-site subrequests/form POSTs | Cross-site top-level GETs, same-site attackers, certain browser edge cases |
| **`SameSite=None`** | Allows cookies in cross-site contexts if other rules permit | Not intended to mitigate CSRF via `SameSite` | Requires `Secure`; requires separate CSRF/session controls |

This describes **modern browser** behavior and does not guarantee every browser or HTTP library shares identical policies. Actual behavior also depends on `Domain`, `Path`, expiry, browser privacy settings, third-party cookie restrictions, and request method.

## 3. `Secure`: Protecting the Cookie Transport Channel

The `Secure` attribute instructs the browser to send the cookie only when the protocol/connection meets security requirements, typically HTTPS.

### 3.1. Correct Example

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Expected behavior in a typical browser:
- `https://app.example.test/account`: may send cookie if `Path`/`SameSite`/expiry match.
- `http://app.example.test/account`: **does not send** the `Secure` cookie over insecure HTTP.
- `https://api.example.test/account`: sent only if the cookie's domain scope matches—**HTTPS alone does not cause sharing**.

Some browsers provide local development exceptions for `localhost`. **Never rely on such exceptions when verifying staging or production**; target deployments should use real HTTPS with trusted certificates.

### 3.2. What `Secure` Does Not Do

`Secure`:
- Does not encrypt the **cookie value on the client machine** or in logs/proxy history.
- Does not stop JavaScript from reading the cookie; that is the role of `HttpOnly`.
- Does not stop browsers from attaching cookies on cross-site requests if `SameSite` and other rules permit.
- Does not prove the session ID has sufficient entropy, lacks session fixation, or revokes properly.
- Does not replace server-side authorization per route/object.
- Does not protect against XSS, client malware/extensions, or OS-level access.

**HTTPS must be enforced consistently**, including HTTP→HTTPS redirects, TLS settings, exact hosts, and related resource endpoints. HSTS helps browsers stick to HTTPS for matching hosts, yet **HSTS does not replace `Secure`**.

### 3.3. When HTTPS Terminates at a Reverse Proxy

```mermaid
flowchart LR
    B["Browser HTTPS"] --> P["TLS-terminating proxy"]
    P --> A["Internal application"]
    A --> P
    P --> B
```

An application behind a proxy may receive internal HTTP even though browsers connect to the proxy over HTTPS. Some frameworks decide whether to set `Secure` based on the scheme/request info the application observes.

You should:
1. Verify client-facing TLS works properly.
2. Configure forwarding headers or proxy-aware schemes using a **trusted proxy allowlist**, never trusting arbitrary `X-Forwarded-Proto` from the Internet.
3. For production auth cookies, explicitly configure `Secure` where appropriate.
4. Use DAST/browsers to inspect **`Set-Cookie` on actual responses through the gateway**, not only local app config.
5. Check login, refresh, logout, account-switch, and error/redirect responses that may update cookies.

If source sets `secure=true` while runtime responses omit it, that **source ↔ runtime** gap requires investigation.

## 4. `HttpOnly`: Restricting JavaScript Access

The `HttpOnly` attribute instructs the browser **not to expose the cookie through script APIs like `document.cookie`**.

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

JavaScript running on the page:

```javascript
// Mechanism illustration only: cannot read HttpOnly cookie values.
console.log(document.cookie);
```

will not see cookies marked `HttpOnly` in the string returned by `document.cookie`. That **does not mean the cookie is absent**, nor does it stop the browser from sending it in valid HTTP requests.

### 4.1. `HttpOnly` Does Not Block Cookies in `fetch()`

Suppose a same-origin page is logged in. Legitimate page JavaScript:

```javascript
// Illustrative same-origin request.
const response = await fetch("/api/me", {
  credentials: "same-origin",
});
const profile = await response.json();
```

The browser **still attaches the `HttpOnly` session cookie** if cookie conditions match. Scripts cannot read the **cookie value**, yet they can **instruct the browser to send requests**.

If same-origin XSS exists while logged in, malicious scripts can:
- Send requests on the user's behalf.
- Read same-origin responses accessible to scripts.
- Mutate state if the server lacks adequate protections.
- Exfiltrate data from the DOM or endpoints the user can access.

Thus **`HttpOnly` mitigates one cookie-theft vector via JavaScript without eliminating XSS impact**.

### 4.2. Which Cookies Do Scripts Need to Read?

An application may need JavaScript to read cookies holding **non-sensitive values**, such as themes, certain CSRF token schemes, or UI preferences. Not every cookie must be `HttpOnly`.

Some anti-CSRF designs (like certain double-submit cookie patterns) intentionally let JavaScript read a token cookie to place it into a header. Distinguish clearly:
- **Session cookie**: should be `HttpOnly`.
- **CSRF token cookie**: may need script readability depending on architecture.
- **Token value**: not itself a session credential, yet still protected per threat model.

A DAST rule flagging “cookie without `HttpOnly`” may be **factually accurate on configuration** while real risk depends on cookie purpose. Never disable the rule globally; evaluate the specific cookie.

### 4.3. Inspecting `HttpOnly` in the Browser

In DevTools, cookie/storage panels can display **metadata and sometimes cookie values** using tester privileges. **DevTools does not operate under page JavaScript restrictions.** Seeing a cookie in DevTools does not mean `HttpOnly` failed.

When verifying:
1. Check `Set-Cookie` contains `HttpOnly`.
2. Check whether the browser accepted the cookie or rejected it for another reason.
3. Check `document.cookie` strictly on test accounts/apps.
4. Confirm the browser still sends the cookie on valid requests.
5. Never copy real cookie values into screenshots, issues, or console logs.

## 5. `SameSite`: Controlling Cross-Site Contexts

`SameSite` helps browsers decide whether to send cookies on requests originating from **same-site** versus **cross-site** contexts.

Three key values:
- **`Strict`**: strongest among common options; withholds cookies on many cross-site-originated requests, including external navigations.
- **`Lax`**: permits same-site requests and certain top-level cross-site navigations using **safe HTTP methods** like `GET`.
- **`None`**: imposes no `SameSite` restriction; modern browsers require pairing with `Secure`, though independent **third-party cookie blocking policies** may still apply.

### 5.1. Why Does `SameSite` Relate to CSRF?

In many cookie-session apps, browsers send cookies automatically without asking whether the originating site's JavaScript had user authorization. A page on another site can cause browsers to issue requests toward a target app via links, forms, or embedded resources.

If cookies are sent automatically and the server **fails to validate state-changing requests properly**, CSRF can occur. `SameSite` reduces automatic cookie attachment on certain cross-site requests, yet **does not replace anti-CSRF tokens, `Origin` validation, or permission checks** where those controls are required.

### 5.2. Concrete Examples

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Strict
```

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=None
```

Servers should choose based on **user flows and threat models**. Never apply `Strict` blindly if legitimate external login/navigation flows require the cookie on the initial cross-site navigation. Never switch to `None` just to “fix a login issue” without understanding real needs.

## 6. Origin and Site Are Two Different Concepts

This is the most commonly confused part of designing and testing `SameSite`.

**Origin** is typically defined by **scheme + host + port**.

**Site** in modern cookie rules is typically based on **scheme + registrable domain** (derived via the Public Suffix List, with special rules for IPs/`localhost`). `SameSite` evaluates **site**, not always origin.

### 6.1. Comparison Table

Suppose the open page is `https://app.example.test`:

| Target | Same-Origin? | Same-Site? | Why |
| --- | --- | --- | --- |
| `https://app.example.test/account` | Yes, if default port matches | Yes | Same scheme, host, port |
| `https://api.example.test/orders` | No | Yes per matching site domain | Different host, same registrable domain and HTTPS |
| `https://app.example.test:8443` | No | Yes | Different port changes origin, not site |
| `http://app.example.test` | No | Under **schemeful same-site**: different site | HTTPS→HTTP scheme differs |
| `https://unrelated.example.org` | No | No | Different registrable domain |
| `https://example.test` | No | Generally same site as matching subdomain | Check Public Suffix List and scheme |

These illustrate modern browser rules; **registrable domains** must be computed accurately rather than naively taking the last two hostname labels. Multi-label public suffixes break naive string splitting.

### 6.2. Same-Site Does Not Mean Same-Origin

A request from `https://app.example.test` to `https://api.example.test` can be **same-site yet cross-origin**:
- `SameSite=Strict` or `Lax` may **not block via `SameSite`**, if other cookie rules match.
- Cross-origin JavaScript `fetch` remains governed by **CORS**.
- Cookies are sent only when **`Domain`/`Path` scope**, browser credential mode, and privacy policies align.
- The server must still enforce **CSRF and authorization** by design, never relying on all organizational subdomains being trustworthy.

**A compromised or untrusted subdomain can issue same-site requests.** `SameSite` is not a trust boundary between all subdomains.

### 6.3. Cookie `Domain` Does Not Grant API Access

A host-only cookie issued on `api.example.test` may **not be sent** to `app.example.test`, even though both hosts are same-site. Conversely, setting `Domain=example.test` shares cookies across matching subdomains per browser rules.

`Domain` defines **host scope**, while `SameSite` defines request **site context**. Both combine; neither replaces the other.

## 7. Cookie Sending Matrix by `SameSite`

The table outlines **general modern browser rules** when a cookie is stored, unexpired, over HTTPS, matching `Domain`/`Path`, and without extra third-party cookie blocking.

| Request Context | `Strict` | `Lax` | `None; Secure` |
| --- | --- | --- | --- |
| Same-site link/navigation, `GET` | Usually sent | Usually sent | Can be sent |
| Same-site JS `fetch`, matching cookie scope/credentials | Can be sent | Can be sent | Can be sent |
| User clicks link on **another site** opening top-level `GET` target | Usually **not** sent | Usually **sent** | Can be sent |
| Form on another site submits top-level `POST` | Usually not sent | Normally **not** sent with explicit `Lax` | Can be sent |
| Image/script/iframe inside another site's page | Usually not sent | Usually not sent | Can be sent, subject to third-party policies |
| Cross-site `fetch` to API | Usually not sent | Usually not sent | Can be sent if credentials/CORS/cookie policy align |
| Insecure HTTP request for `Secure` cookie | Never sent | Never sent | Never sent |

**Note on defaults:** When **`SameSite` is omitted**, many modern browsers default to `Lax`-like behavior; some apply a temporary relaxation window for newly set cookies on certain top-level `POST`s. This is **browser/version-dependent behavior**, not a guarantee equivalent to explicit `SameSite=Lax`. Never rely on “default Lax” to build security policy.

### 7.1. `Strict` and Legitimate Navigation Flows

If a user clicks a link from an external website/email into an account page, a `Strict` cookie may be withheld on the **first cross-site navigation request**. The app may need to handle an “unauthenticated” first request and recover cleanly once on-site, depending on UX design.

This is no reason to switch cookies blindly to `None`. Evaluate login flows, redirects, deep links, and security requirements before deciding.

### 7.2. `Lax` and Side-Effecting GETs

Because `Lax` normally sends cookies on **top-level cross-site navigations using safe methods**, an endpoint such as:

```http
GET /account/delete?confirm=yes HTTP/1.1
Host: app.example.test
```

that actually deletes an account on `GET` is dangerous. An external navigation link can carry the cookie under `Lax`. Therefore:
- Reserve `GET`/`HEAD` strictly for **semantically safe** operations.
- Use `POST`/`DELETE` or appropriate methods for state changes.
- Enforce CSRF, permissions, and re-confirmation for sensitive actions.
- Never treat `SameSite=Lax` as “complete CSRF protection.”

### 7.3. `None` Does Not Guarantee Third-Party Cookies Work

`SameSite=None; Secure` permits cookies cross-site under **`SameSite` rules**, yet browsers can still:
- Block third-party cookies via privacy protections.
- Apply restrictions in private browsing, user settings, or tracking protections.
- Partition cookies by top-level site in supporting architectures.
- Require extra conditions for storage or embedded content.

Never assume `None` works universally for third-party iframes or widgets. SSO/embedded flows must be tested on real supported browsers.

## 8. `SameSite` Does Not Replace CSRF Tokens

In apps **using session cookies** for authentication, servers require an explicit anti-CSRF strategy for state-changing actions.

```mermaid
flowchart LR
    A["External site page"] --> B["Browser issues request to app"]
    B --> C{"Cookie sent under SameSite/Domain/Path?"}
    C -- "No" --> D["May fail due to missing session"]
    C -- "Yes" --> E{"Server verifies CSRF/Origin and permissions?"}
    E -- "No" --> F["Risk of unintended action"]
    E -- "Yes" --> G["Executes only under valid policy"]
```

Typical layered controls:
- **CSRF token:** proves state-changing requests carry a valid server-bound signal.
- **Origin/Referer validation:** verifies request source per policy with appropriate fallback handling.
- **Fetch Metadata headers:** such as `Sec-Fetch-Site`, helping restrict unwanted requests; deploy in context without assuming all clients send them.
- **SameSite:** reduces certain cross-site cookie attachment scenarios.
- **Authorization:** ensures the principal is permitted to invoke the operation and access the object.
- **Idempotency/business state:** prevents replayed requests from causing unauthorized side effects.

### 8.1. Misconception: “`Lax` Means No CSRF Checks Needed”

False because:
1. Certain cross-site **top-level `GET`** requests still carry cookies.
2. Same-site requests from untrusted subdomains are not blocked by `SameSite` alone.
3. Browser versions, redirects, and default behaviors introduce subtleties needing verification.
4. Same-origin XSS may exist in the app.
5. Non-browser HTTP clients do not necessarily enforce `SameSite` like browsers.
6. Design bugs like side-effecting `GET`s and missing permission checks still persist.

### 8.2. Misconception: “403 Means BOLA/BFLA Was Checked”

A `POST` missing a CSRF token can return `403` **before functional or object-level authorization even executes**. To test BFLA/BOLA accurately:
- **Positive control:** authorized account sends `POST` with valid CSRF token; synthetic mutation succeeds.
- **Negative control:** unauthorized account sends same request with valid CSRF/session; server rejects with no side effects.
- **CSRF negative test:** omit/corrupt CSRF token and expect rejection **specifically by CSRF defense**.

These are **three distinct tests**.

## 9. `HttpOnly` and XSS: Mitigates Impact, Does Not Fix Root Cause

Having `HttpOnly` on session cookies reduces direct session-ID theft via `document.cookie`. However, XSS can still:
- Call same-origin APIs under the user's session.
- Read responses exposed to same-origin scripts.
- Modify DOM, deceive users, submit forms, or trigger actions.
- Steal tokens stored in script-accessible places (e.g., JS variables or Web Storage).

Defense therefore still requires:
- Contextual output encoding across **HTML, attributes, URLs, and JavaScript**.
- Avoiding untrusted input in sinks like `innerHTML` without proper handling.
- Appropriate Content Security Policy (CSP) as an additional layer.
- Authorization checks and re-confirmation for sensitive operations.
- SAST (Semgrep/CodeQL or suitable JS/TS rules) to locate risky sinks.
- DAST/browser testing to observe rendered output and actual requests.

**Conclusion:** `HttpOnly` **restricts cookie access mechanisms**, not proof that an app is free of XSS.

## 10. Cookie Scope: `Domain`, `Path`, and Cookie Name

The three core attributes must be read alongside other cookie attributes.

### 10.1. Host-Only Cookies vs. `Domain` Cookies

```http
Set-Cookie: sessionA=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

Without `Domain`: the cookie is typically **host-only**, scoped strictly to the issuing hostname.

```http
Set-Cookie: sessionB=<redacted>; Domain=example.test; Secure; HttpOnly; SameSite=Lax; Path=/
```

With `Domain=example.test`: scope can include matching subdomains. Widening scope increases where cookies are sent and exposure to subdomain interactions; use it only with clear architectural justification.

A leading dot (`Domain=.example.test`) makes no significant security difference in modern cookie parsing; **do not add a leading dot thinking it is “safer”**.

### 10.2. `Path` Is Not a Trusted Security Boundary

```http
Set-Cookie: SESSION=<redacted>; Path=/app; Secure; HttpOnly; SameSite=Lax
```

`Path` controls which requests receive the cookie, but **must never be treated as security isolation** between two apps on the same host. Never rely on `Path=/admin` as a substitute for authentication/authorization.

### 10.3. Port Does Not Isolate Cookies

Cookies lack a standard `Port` scope attribute to separate two apps. Two services on the same hostname on different ports can share cookies subject to other rules. In labs running multiple services on `localhost` ports, manage cookie names and session isolation carefully.

### 10.4. Same-Name Cookies with Different `Domain`/`Path`

One response may set `SESSION` at `Path=/`, while another sets `SESSION` at `Path=/api`. Browsers can hold multiple same-named cookies with distinct scopes and send them according to matching rules.

During triage:
- Inspect **all relevant `Set-Cookie` headers**, not only the first.
- Check name, domain, path, expiry, and precedence.
- Identify which cookie the server actually uses for authentication.
- Avoid assuming one cookie name means every request shares one session.

## 11. `__Secure-` and `__Host-` Prefixes to Reduce Misconfiguration

Some browsers enforce strict rules on **cookies with special name prefixes**.

### 11.1. `__Secure-`

Cookies starting with `__Secure-` require `Secure` and must be set from a secure context per supporting browser rules.

```http
Set-Cookie: __Secure-session=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

Prefixes help browsers reject configurations failing those requirements. However, prefixes **do not automatically add `HttpOnly` or `SameSite`**, nor replace server authentication.

### 11.2. `__Host-`

Cookies starting with `__Host-` under standard browser rules must:
- Have `Secure`.
- Have `Path=/`.
- **Have no `Domain`** (host-only).
- Be set from a secure context.

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This reduces risks of accidentally expanding cookies across subdomains or mis-scoping paths. If an app legitimately needs cross-subdomain cookie sharing, `__Host-` does not fit that goal; use an appropriate auth/BFF/SSO architecture instead of forcing `Domain` onto `__Host-`.

**Remember:** prefixes are browser-enforced controls on supporting clients. Plain HTTP libraries may ignore browser rules. DAST must verify **real browsers**, not just read header text.

## 12. Cookie and Session Lifecycle: Expiry, Logout, Rotation

Secure cookies also require lifecycle management.

### 12.1. `Expires` and `Max-Age`

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

`Max-Age` specifies client-side cookie lifetime in seconds; `Expires` sets an expiration timestamp. When both appear, browsers generally prefer `Max-Age`. **Client-side cookie expiry** and **server-side session expiry** are two separate controls.

### 12.2. Idle Timeout and Absolute Timeout

The server should:
- Invalidate sessions after configured inactivity.
- Enforce an absolute maximum lifetime even for active users.
- Require re-authentication for sensitive actions.
- Rotate session IDs after login or privilege changes.
- Revoke sessions upon logout or account lock.

`Secure`, `HttpOnly`, and `SameSite` **do not provide these features**.

### 12.3. Logout and Cookie Deletion

To clear a cookie, the server sends `Set-Cookie` matching the name and scope with `Max-Age=0` or a past expiry.

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

However, **deleting a client cookie does not guarantee server-side session revocation** if a copy of the session ID remains valid. Systems need explicit server-side session/token invalidation. If deleted with the wrong `Path`/`Domain`, another same-named cookie may survive.

### 12.4. Session Fixation

Upon login, applications typically require **session fixation** prevention, such as rotating the session identifier when transitioning from anonymous to authenticated in session-based designs. `HttpOnly` and `SameSite` do not fix fixation. Verify via Spring Security or session middleware configuration per application policy.

## 13. Choosing `SameSite` Across Application Flows

No single value fits every scenario.

| Scenario | Key Considerations | Evaluation Direction |
| --- | --- | --- |
| Traditional login app, mainly same-site | CSRF, login redirects, deep links | `Lax` is often balanced; test business flows |
| Sensitive area rarely navigated from external sites | Strictness of cross-site navigation | `Strict` may fit if valid flows remain intact |
| Cross-site embedded widget with session | Browser third-party cookie policies, CSRF, privacy | `None; Secure` may be needed for some architectures, though unsupported in some browsers |
| OAuth/OIDC login/callback | Redirects through IdP, callback HTTP method | Test redirects/callbacks individually; never guess |
| SPA and API on different subdomains, same-site | CORS and credentials mode even when `SameSite` permits | Do not jump to `None` solely because cross-origin |
| Non-sensitive theme cookie | Does JavaScript need to read it? | Do not apply session-cookie verdicts |
| Multi-tenant across subdomains | Cookie scope, tenant isolation, shared auth | Consider host-only/BFF/SSO rather than broad `Domain` |

### 13.1. OAuth/OIDC and `SameSite`

Login flows redirect users to an identity provider (IdP) and back. Depending on whether the callback uses `GET` navigation or form `POST`, state/session cookies may **not be sent if `SameSite` is too strict**.

Proper handling:
1. Trace actual requests/redirects/callbacks and which cookies are required.
2. Separate primary session cookies from temporary state/nonce cookies.
3. Enforce `state`, `nonce`, PKCE, and OAuth/OIDC security policies—never disable checks to “fix” login.
4. Adjust `SameSite`/scope only for necessary cookies under a clear threat model.
5. Test on supported browsers and HTTPS staging.
6. Never set every cookie to `SameSite=None` and drop CSRF.

### 13.2. Deep Links from Email or External Apps

A user opens a deep link from an external site/email to the app:
- With `Strict`, cookies may be withheld on the first navigation.
- With `Lax`, on a safe top-level `GET`, cookies are normally sent.
- With `None`, `SameSite` does not restrict, though other cookie policies still apply.

Systems must accept that **cookie policy affects UX**, without trading away security via state-mutating `GET`s.

## 14. Cross-Origin `fetch` and CORS with Cookies

Suppose the frontend runs on `https://app.example.test` and the API on `https://api.example.test`. These two are **same-site yet cross-origin**.

JavaScript request:

```javascript
// Illustrates cross-origin API call in an authorized environment.
const response = await fetch("https://api.example.test/api/me", {
  method: "GET",
  credentials: "include",
});
```

`credentials: "include"` tells the browser to consider sending credentials cross-origin, **provided domain/path/`SameSite`/`Secure`/privacy policies allow it**.

The API server also needs a matching CORS policy for scripts to read responses when credentials are used:
- `Access-Control-Allow-Origin` must name an allowed origin; wildcard `*` cannot be used for credentialed CORS responses.
- `Access-Control-Allow-Credentials: true` where policy requires.
- Preflights handled properly for methods/headers requiring preflight.
- Never reflect arbitrary `Origin`s on APIs serving sensitive data.
- CORS does not replace server-side authorization.

### 14.1. `SameSite=None` Set, Yet Still Failing

Possible causes:
- Cookie lacks `Secure`, so the browser rejects it.
- `Domain` or `Path` mismatches host/path.
- JS request omits the required credentials mode.
- CORS response blocks script access to results.
- Third-party cookies are blocked/partitioned.
- Cookie expired, server session revoked, browser rejected `Set-Cookie`, or route redirected.
- API requires a CSRF token or different auth scheme.

**Do not randomly flip multiple attributes at once.** Isolate which layer dropped the cookie, request, or response.

### 14.2. Browser Restrictions Differ from HTTP Client Libraries

A client like Python `requests` can attach `Cookie` headers manually or via cookie jars, yet **does not automatically replicate browser `SameSite`, CORS, and JavaScript enforcement**. Thus:
- Use HTTP clients to inspect responses/headers, auth, and server policies.
- Use real browsers/Playwright/Selenium whenever questions depend on **`SameSite`, `document.cookie`, or CORS**.
- Never cite “`requests` sent the cookie cross-site” as proof Chrome/Firefox/Safari will do the same.

## 15. Session Cookie Configuration in Spring Boot

Sample config for a **Spring Boot Servlet application** managing session cookies via properties:

```properties
# Reference example for Spring Boot Servlet Session.
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
server.servlet.session.cookie.path=/
```

These properties apply when the exact Spring Boot version/mechanism supports them and **the framework manages the server session cookie via these settings**. If the app uses **Spring Session**, custom cookie serializers, gateways, or SSO/BFF issuing custom cookies, inspect those configs directly. **Never assume every `Set-Cookie` is governed by these properties.**

### 15.1. Verify Runtime Config, Not Just Properties

A login route may issue `JSESSIONID`; with Spring Session or customizations, the name may differ. You must:
1. Identify the session mechanism in the exact deployed build.
2. Execute login over HTTPS staging with a test account.
3. Inspect the actual `Set-Cookie`, cookie name, and all three attributes.
4. Verify browser storage and transmission.
5. Verify behind reverse proxy/TLS termination.
6. Check logout, refresh/renewal, and other cookie-issuing responses.
7. Identify which cookie holds the session; do not confuse CSRF/UI cookies.

### 15.2. Spring Security Example Keeping CSRF Enabled

```java
@Configuration
@EnableWebSecurity
class BrowserSecurityConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        );

        http.formLogin(form -> form
            .loginPage("/login")
            .permitAll()
        );

        // Keep CSRF protection for session-cookie apps
        // using defaults or explicit suitable configuration.
        return http.build();
    }
}
```

This illustrates policy layers rather than a complete production config. A real app needs a login page, authentication provider, exception handling, session fixation/timeout, and CSRF handling. **`SecurityFilterChain` does not automatically configure `Secure`, `HttpOnly`, and `SameSite` for every cookie** if cookies are issued by another layer.

### 15.3. Why Not Disable `Secure` for Local HTTP Testing?

Teams running local HTTP may see cookies dropped when `Secure=true`. Ensure:
- Use local/staging HTTPS or a **separate dev profile** never reused in production.
- Check that `secure=false` dev configs are never committed into release environments.
- Pipeline tests verify runtime configs under staging/production profiles.
- Test in real browsers; never treat local warnings as justification to weaken production security.

## 16. Express/Node.js: `express-session` Example

A minimal Express example with session middleware—**illustrating cookie attributes only**, not a full production setup:

```javascript
import express from "express";
import session from "express-session";

const app = express();

app.use(session({
  name: "__Host-session",
  secret: process.env.SESSION_SECRET,
  resave: false,
  saveUninitialized: false,
  cookie: {
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 60 * 1000
  }
}));
```

Conditions and caveats:
- `SESSION_SECRET` must come from a secret manager/runtime, be sufficiently strong, and have lifecycle management—never hardcode it.
- `express-session`'s **default `MemoryStore` is unsuitable for production**; use a managed session store.
- Behind a TLS-terminating proxy, configure proxy/scheme trust to **trust only controlled proxies**, never arbitrary forwarding headers from the Internet.
- `secure: true` requires browser requests over HTTPS under related rules.
- `__Host-` works only without `Domain` and with `Path=/`; verify the browser accepts the cookie.
- `saveUninitialized: false` can result in **no `Set-Cookie`** if no session is created/modified; do not automatically flag that as a bug.
- `sameSite: "lax"` is an example, not a mandatory policy for every app.
- `HttpOnly` does not guarantee HTML-rendered data is properly escaped.

### 16.1. Never Trust `X-Forwarded-Proto` Arbitrarily

If Express uses `trust proxy` to read scheme behind a reverse proxy, define the **exact topology and trusted proxy hops/addresses**. Overly broad trust allows untrusted clients to spoof scheme/IP metadata.

**Conclusion:** inspect source and proxy config, then verify `Set-Cookie` in a browser against the target release environment.

## 17. Examples of Reading HTTP Responses and Checking Cookies

### 17.1. Secure Cookie-Issuing Response

```http
HTTP/1.1 302 Found
Location: /account
Cache-Control: no-store
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Here:
- `Secure` guards the channel.
- `HttpOnly` guards script APIs.
- `SameSite=Lax` restricts certain cross-site contexts.
- `Path=/` with no `Domain` satisfies `__Host-`.

`302` responses can also issue cookies; scanning only `200` responses will miss them.

### 17.2. Response Warranting Review

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=<redacted>; Path=/
```

If this is a sensitive session cookie issued by a production HTTPS app, missing `Secure`, `HttpOnly`, and explicit `SameSite` requires review. **Do not finalize severity** until confirming whether the cookie carries authentication, browser defaults, config, and actual deployment context.

### 17.3. `SameSite=None` Missing `Secure`

```http
Set-Cookie: SESSION=<redacted>; Path=/; HttpOnly; SameSite=None
```

In many modern browsers, cookies with `SameSite=None` without `Secure` are **rejected**. The symptom is often **lost sessions or login loops**, alongside policy noncompliance if the cookie is sensitive.

Inspect **DevTools cookie blocked/rejection reasons** and responses rather than inferring from a single server log line.

### 17.4. Cookie Has `HttpOnly`, Yet JavaScript Still Mutates State

An app may set all three flags properly, yet `POST /api/orders/cancel` accepts the cookie without CSRF protection or proper authorization. Browsers may send the cookie under `SameSite` rules; if same-origin XSS exists, scripts can issue requests with the cookie despite not reading its value.

**Never use passing cookie flags to close CSRF, XSS, or BFLA/BOLA findings.**

## 18. Testing in Browser DevTools

Manual verification workflow in an **authorized test browser**:

1. Open HTTPS staging, ensuring the right test user and deployment revision.
2. Open the Network tab and log in.
3. Inspect login/redirect responses for **every `Set-Cookie`**.
4. Identify which cookies are **session/authentication** versus preference/CSRF cookies.
5. Check `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, expiry, and prefixes.
6. Open Cookies/Storage panel to confirm the browser **accepted** the cookie and check any rejection reasons.
7. Trigger legitimate same-site actions: cookie is sent on scoped requests.
8. For `HttpOnly`, verify via page JavaScript in the test site that the cookie does not appear in `document.cookie`.
9. For `SameSite`, test **cross-site navigation or subresources** in an authorized two-site lab.
10. Record results while **redacting cookie values** and avoiding exporting full raw proxy/browser histories.

### 18.1. Why Are Two Origins/Sites Needed to Test `SameSite`?

If you only open one page and call same-origin APIs, `Strict`, `Lax`, and `None` may **all send cookies identically**. To observe differences, set up:
- Page A on site one.
- Page B on a different site.
- Cookie issued for an HTTPS target host.
- Operations distinguishing top-level navigation, `POST`, iframe, or subresources.
- Proper target browser, with zero real-user cookies/accounts.

Never declare `SameSite=Strict` verified just because a same-site request attached the cookie.

### 18.2. Never Screenshot or Log Real Cookie Values

`Set-Cookie` and `Cookie` can hold valid login credentials. When archiving evidence:
- Redact values with `<redacted>` immediately when recording.
- Retain only cookie name, attributes, URL/host, status, and operation.
- Never upload unredacted full HARs.
- Restrict artifact retention and access permissions.
- Revoke test sessions upon completion where supported.

## 19. Automated Browser Testing: Playwright

For questions involving **`HttpOnly` and `SameSite`**, **browser automation** is far more meaningful than HTTP-only clients.

Illustrative example for a staging app with a dedicated login fixture. Assumes the test runner created a context, has a test login helper, and Playwright Test is installed:

```javascript
import { test, expect } from "@playwright/test";

test("session cookie uses expected flags", async ({ page, context }) => {
  // Project helper: log into staging using a test account.
  // await loginAsTestUser(page);

  await page.goto("https://staging.example.test/login");

  // In real test: execute login and verify /api/me first.
  // Once session is created, read metadata from browser context:
  const cookies = await context.cookies(
    "https://staging.example.test"
  );
  const session = cookies.find(
    (cookie) => cookie.name === "__Host-session"
  );

  // Assertion is meaningful only after real login succeeds.
  expect(session).toBeDefined();
  expect(session.secure).toBe(true);
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe("Lax");
});
```

**This is an illustrative skeleton**, not runnable as-is because login steps depend on the app and are commented out. Never treat `page.goto("/login")` as proof cookies are issued everywhere. In real usage:
- Run an authorized login fixture and verify `/api/me`.
- Clean up sessions/credentials automatically.
- Verify both `Set-Cookie` headers and browser behavior where needed.
- Run against supported product browsers, which can vary on third-party cookies.
- Never treat `context.cookies()` reading the value as XSS; browser automation APIs hold higher privileges than page JavaScript.

### 19.1. Testing `HttpOnly` from Page JavaScript

Conceptual example:

```javascript
const visibleCookies = await page.evaluate(() => document.cookie);
expect(visibleCookies).not.toContain("__Host-session=");
```

This test is meaningful only if **the cookie already exists in the browser** and no colliding cookie name interferes. Pair it with the cookie metadata assertion above. It does not prove XSS is absent.

### 19.2. Testing `SameSite` Requires Real Site Context

To test `Strict`/`Lax`/`None`:
- Prepare **two genuinely different sites**, not merely two ports or two same-site subdomains.
- Keep every host within authorized scope.
- Record browser version, cookie/privacy policies, and operations.
- Navigate or trigger requests from site A to site B.
- Verify whether the cookie was sent on the target request, not only final post-redirect status.
- For iframes/third-party flows, distinguish **`SameSite` restriction** from **third-party cookie blocking**.

Never simulate “cross-site” by changing only the port; sites generally do not depend on ports.

## 20. ZAP: How Does DAST Check Cookie Flags?

**OWASP ZAP** acts as an HTTP proxy and passive scanner, inspecting `Set-Cookie` headers in running traffic. Depending on version/add-ons, passive rules can alert on cookies missing `Secure`, `HttpOnly`, or other attributes.

### 20.1. What Passive Scans Do Well

- Inspect `Set-Cookie` headers on responses actually seen by the scanner.
- Record URLs/locations issuing cookies.
- Detect missing flag indicators.
- Support cross-checking source/config against runtime behavior.
- Produce a cookie inventory to triage by sensitivity.

### 20.2. What Passive Scans Do Not Prove Alone

- Which cookies **browsers actually stored** versus rejected under policy.
- Whether `SameSite=Strict` blocks all cross-site scenarios the app cares about.
- Whether `HttpOnly` prevents XSS (it does not).
- Whether APIs enforce CSRF protection properly.
- Whether sessions rotate/invalidate correctly.
- Whether principals have proper object/tenant authorization.
- Whether cookies on SSO, refresh, 401, error, or admin flows were observed.

**Exact rule coverage** must be verified against the active ZAP version/scan policy; never assume a default rule checks every cookie property.

### 20.3. Baseline Example on Authorized Staging

```bash
# Run strictly against an authorized in-scope environment.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-cookie-baseline.json
```

This is a baseline/passive-oriented example; it is **not equivalent** to full browser and session testing. If the scanner sees only the public login page, it may miss cookies issued **after login**. Configure authentication/session handling and verify principal identity when auditing session cookies.

### 20.4. Triaging a ZAP Alert

Suppose a finding reports:

```text
Alert: Cookie without HttpOnly flag
URL: https://staging.example.test/login
Cookie name: user-theme
Evidence: Set-Cookie header (value redacted)
```

Do not immediately write “critical session hijacking.” Ask:
1. Does `user-theme` actually carry authentication or sensitive data?
2. Does JavaScript legitimately need to read it?
3. Does a separate **session cookie** (`__Host-session` or `SESSION`) carry proper flags?
4. Which deployment revision does the alert match?
5. Do other responses reissue this cookie with different attributes?
6. Is any residual risk accepted under policy?

A **non-`HttpOnly` theme cookie** may be low risk or a false positive for **session exposure claims**, even though the rule accurately spotted a missing flag. Distinguish **configuration observations** from **harm potential**.

## 21. SAST: Signals Semgrep/CodeQL Can Surface for Review

SAST inspects code/configuration and can catch cookie-issuing paths DAST has not yet reached.

### 21.1. Places to Audit

- Spring Boot application properties and custom cookie serializers.
- Servlet `Cookie`, `HttpServletResponse.addCookie`, or `ResponseCookie`.
- Express `res.cookie` or `express-session` configuration.
- Other frameworks: Django settings, Flask responses, reverse proxy configs.
- Login, refresh, logout, and privilege-elevation routes.
- Manual `Set-Cookie` header generation.
- Server code reading cookies as credentials.
- Code writing request/response headers to logs or traces.

A rule finding `secure:false` is valuable when targeting **session cookie** runtime configs, yet cannot tell on its own whether the file applies to local `localhost` tests or production. Triage by **profile and execution path**.

### 21.2. Heuristic Semgrep Rule for Node/Express

Illustrative goal: find places **explicitly setting `httpOnly: false`** in `res.cookie`. Test the rule against the **exact Semgrep version and JS/TS syntax** before adding to pipelines:

```yaml
rules:
  - id: training.express.review-httponly-false
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Cookie configured with httpOnly:false.
      Verify whether this cookie carries session or sensitive data.
    metadata:
      category: security
      cwe:
        - "CWE-1004"
      confidence: LOW
    pattern: res.cookie($NAME, $VALUE, {httpOnly: false, ...})
```

This is strictly a **heuristic rule**:
- It misses calls inside wrappers or configs in separate files.
- It does not flag missing `httpOnly` when defaults are inherited.
- Theme/CSRF cookies intended for JavaScript may intentionally set `httpOnly:false`.
- `res` may have another name, options objects may be built dynamically, or methods aliased.
- Actual cookie access depends on the browser and runtime `Set-Cookie`.

Illustrative scan command once saved at the matching path:

```bash
semgrep scan \
  --config security/express-cookie-review.yml \
  --json --output semgrep-cookie.json .
```

### 21.3. CodeQL and Dataflow

CodeQL supports analyzing languages/frameworks for:
- Call sites invoking cookie-issuing APIs.
- Dataflows from configuration to responses.
- Places where cookies/tokens are written to logs.
- Effects of wrappers and conditional branches.
- Auth or input/output flaws covered by applicable queries.

Never assume built-in query packs include **complete `Secure`/`HttpOnly`/`SameSite` checks for every framework/gateway**. Reference Java CLI example:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-cookie-review.sarif
```

Requires CodeQL CLI and a matching project build; an **empty SARIF file does not prove cookies are safe** if the query pack lacks matching checks or code/config went unextracted. Reverse proxy runtime settings require separate deployment-layer checks.

## 22. Triaging False Positives, False Negatives, and Gaps

### 22.1. False Positives or Downgraded Alerts

| Finding | Evidence to Look For | Possible Conclusion |
|---|---|---|
| “Cookie without `HttpOnly`” | Cookie is strictly theme preference needed by JS | Not equivalent to session leak; document rationale |
| “Cookie without `Secure`” | Issued only in isolated HTTP dev config, unused in staging/prod | Classify by environment; never ignore prod config |
| “No `SameSite`” | Browser applies Lax default | Still recommend explicit attribute; never treat default as absolute protection |
| “`SameSite=None`” | Valid cross-site embed with CSRF controls and browser tests | May fit use case; review rather than auto-labeling vulnerable |
| “`HttpOnly` present” | Header has `HttpOnly` | Proves flag only, **not** absence of XSS |
| “`Secure` in source” | Runtime response via proxy lacks `Secure` | Runtime alert may be real; fix deployment layer |

An alert can be **syntactically accurate yet low risk**. Do not mark every such case a false positive; explicitly state **what the rule detected** and **whether the claimed impact holds**.

### 22.2. False Negatives

DAST can miss cookies lacking flags when:
- Crawling only public pages without logging in.
- Missing `302`/refresh or logout responses that reissue cookies.
- Expired sessions causing the scanner to see only 401s.
- Proxy filters omitting certain responses.
- Cookies issued on other subdomains/paths.
- Tool/rule disabled or version lacks field support.
- Browser rejects the cookie before inspection while the scanner only reads raw headers.

SAST can miss issues when:
- Cookies are issued by CDN/gateway.
- Runtime environment overrides source properties.
- Cookie settings come from dynamic config.
- Rules fail to traverse wrappers or wrong source roots.
- Scanned source differs from deployed revision.

### 22.3. Verdict Statuses to Distinguish

- **Confirmed configuration weakness:** sensitive cookie genuinely issued without required attributes per policy on deployed build.
- **Observed secure behavior in tested scenario:** browser enforces expected behavior under tested conditions.
- **False positive with evidence:** rule/assumption on sensitivity or code path proven wrong with evidence.
- **Inconclusive:** unknown whether cookie is a session, missing login, policy, or browser test.
- **Not tested:** scenario not executed.
- **Coverage gap:** scanner missed target responses, roles, browsers, or deployment.

Never write “cookies are completely secure” from a single clean header check.

## 23. Sample Staging Test Suite for Session Cookies

Assume:
- `https://staging.example.test` logs in using `__Host-session`.
- `/api/me` returns test identity.
- Account `buyer-a-test` may access only its own resources.
- Another route sets a non-credential `user-theme` cookie.

### 23.1. Verification Matrix

| Case | Action | Expected | Evidence Type |
| --- | --- | --- | --- |
| C1 | HTTPS login | `__Host-session` has `Secure` | Redacted `Set-Cookie` |
| C2 | HTTPS login | `__Host-session` has `HttpOnly` | Header/browser metadata |
| C3 | HTTPS login | `__Host-session` has `SameSite=Lax` per policy | Header + browser context |
| C4 | Page script attempts `document.cookie` | No `__Host-session` value present | Post-login browser test |
| C5 | Same-origin `GET /api/me` | Cookie sent, right identity | Filtered request + response |
| C6 | Cross-site top-level `GET` in test browser | Follows `Lax` and related rules | Network tab, not just UI |
| C7 | Cross-site `POST` from another lab site | Explicit `Lax` cookie withheld per rules | Browser request and CSRF policy |
| C8 | Insecure HTTP to matching host | `Secure` cookie withheld | Lab browser request; never disable prod HTTPS |
| C9 | Logout per API contract | Cookie/session invalidated properly | `Set-Cookie` and server auth test |
| C10 | Re-login or session renewal | New cookie retains proper flags | Re-issuing response header |
| C11 | Non-`HttpOnly` `user-theme` cookie | Evaluated by data purpose, not session leak | Triaged finding |
| C12 | Alice reads unauthorized object | Blocked by authorization | BOLA test independent of cookie flags |

Tests C6–C8 must execute **in a real test browser across two authorized sites**; never use HTTP scripts manually attaching `Cookie` to infer browser behavior. C12 tests authorization; valid cookie flags never replace it.

### 23.2. Non-Vulnerability Causes of Test Failures

- Session expired prior to check.
- Cookie not set because login failed.
- Browser does not trust staging HTTPS certificate.
- Feature flag or proxy issues a differently named cookie.
- DevTools filtering wrong hostname/path.
- Cookie blocked by third-party policy independent of `SameSite`.
- “Cross-site” test only differed by port or same-site subdomain.
- API returned 403 due to CSRF or role, not missing cookie.

Record the **root cause** rather than arbitrarily altering expected results.

## 24. Integrating Cookie Checks into CI/CD

In DevSecOps pipelines, combine three tiers:

1. **PR SAST/config checks:** catch clearly improper configs, hardcoded secrets, and flawed cookie-issuing wrappers.
2. **Integration/browser tests:** confirm cookies receive proper flags across login/refresh/logout and JS cannot read session cookies.
3. **DAST on staging:** observe actual responses through proxy/gateway, inspect cookies on scanner-reached routes, and triage findings.

```mermaid
flowchart TD
    P["Pull request / config change"] --> S["SAST: Semgrep/CodeQL + config review"]
    S --> I["Unit/integration: session cookie settings"]
    I --> B["Deploy HTTPS staging at exact revision"]
    B --> T["Browser test: Secure / HttpOnly / SameSite"]
    T --> Z["ZAP passive: Set-Cookie on captured traffic"]
    Z --> R["Triage by cookie type and risk"]
    R --> F["Fix + re-test + evidence + coverage"]
```

### 24.1. Failures That Must Be Reported Accurately

| Situation | Never Conclude | Proper Handling |
|---|---|---|
| Scanner fails to log in | “No cookie issues” | **Auth coverage gap** |
| Test ran on local HTTP | “Prod `Secure` cookie unusable” | Test on HTTPS staging |
| Semgrep rules failed to load | “Source code has zero bugs” | **Analysis incomplete** |
| Browser test lacked cross-site origin | “`SameSite=Strict` fully verified” | Add real multi-site lab browser test |
| ZAP reports 0 alerts | “No CSRF/XSS” | Test each risk class separately |
| Cookie flags pass, BOLA test fails | “App is safe because cookies are right” | Fix authorization independently |
| Staging ran stale image | “Fix verified” | Sync commit/image digest and retest |

### 24.2. Descriptive CI Policy

```yaml
# Pseudocode: NOT an executable schema for ZAP/GitHub Actions.
browser_cookie_security:
  pull_request:
    run:
      - sast_cookie_configuration_review
      - integration_tests_for_session_cookie
    require:
      - scanner_completed_expected_scope
      - cookie_contract_tests_pass

  staging:
    preconditions:
      - approved_https_host
      - correct_deployment_revision
      - test_accounts_only
      - browser_with_known_cookie_policy
    tests:
      - session_cookie_secure
      - session_cookie_httponly
      - session_cookie_explicit_samesite
      - login_refresh_logout_cookie_coverage
      - cross_site_scenario_if_applicable
      - authorized_session_healthcheck
    dast:
      mode: approved_passive_checks
      require_redacted_set_cookie_evidence: true
    always:
      - remove_session_artifacts
      - revoke_test_sessions_where_supported
      - clear_test_browser_context

  triage:
    distinguish:
      - confirmed_configuration_issue
      - harmless_non_session_cookie
      - false_positive_with_evidence
      - inconclusive_or_untested
```

Field names represent **design requirements**, not built-in ZAP options. Implement them via real CI jobs, browser tests, and scanner policies, verifying cleanup and constraints are enforced.

### 24.3. Artifacts and Secrets

Never upload raw HARs, ZAP session files, or logs containing unredacted `Cookie`/`Set-Cookie` headers. Retain only:
- Cookie names and attributes (without values).
- Host/path, HTTPS status, and timestamp.
- Browser/version and third-party cookie state if relevant.
- Principal alias, omitting session IDs.
- Source commit/deployment image digest and ZAP/scan policy.
- Expected/actual outcomes and test limitations.
- Links to safe test fixtures containing no credentials.

## 25. Practice Scenarios

### Scenario A — Session Cookie Has `HttpOnly`, Yet XSS Still Calls APIs

A page suffers same-origin XSS. The session cookie has `HttpOnly`, yet the script calls `fetch("/api/me")` and reads the data.

**Analysis:** No contradiction. `HttpOnly` prevents scripts from reading the **cookie value** via cookie APIs, while browsers still attach cookies to matching requests. Fix XSS and verify authorization; do not drop `HttpOnly`.

### Scenario B — DAST Reports Session Missing `Secure` Behind Reverse Proxy

Source config sets `secure=true`; live login responses via gateway omit `Secure`.

**Analysis:** Identify which layer emits the cookie, TLS termination, forwarding headers, and proxy overrides. Runtime DAST holds valid evidence; never close as a false positive solely because source looks right.

### Scenario C — SPA on Different Subdomain, Developer Switches to `SameSite=None`

Frontend `app.example.test` calls API `api.example.test`. A developer assumes cross-origin always means cross-site and sets the session to `None`.

**Analysis:** Two HTTPS hosts can be **same-site yet cross-origin**. Check CORS, `credentials`, `Domain`/`Path`, and API policy first; avoid needlessly loosening `SameSite`.

### Scenario D — Cookie `SameSite=Lax`, Yet `GET` Deletes Data

A user clicks a link from another site to `GET /delete-account`, and the server deletes it.

**Analysis:** `Lax` can attach cookies on top-level cross-site `GET`s. Side-effecting `GET` design is flawed; fix HTTP method, CSRF, and business authorization.

### Scenario E — `Strict` Forces Re-Login on Email Deep Links

A logged-in user clicks a link from an external email and lands on the login screen on first navigation.

**Analysis:** Check whether `SameSite=Strict` withheld the cookie on cross-site navigation and how the app workflow handles it. Choose `Strict`/`Lax` per threat model and user flow rather than switching everything to `None`.

### Scenario F — `SameSite=None` Rejected by Browser

`Set-Cookie` specifies `SameSite=None` without `Secure`.

**Analysis:** Many modern browsers reject this cookie. Enforce HTTPS and include `Secure` when `None` is genuinely needed; consider third-party cookie restrictions as well.

### Scenario G — `Path=/api` Treated as a Security Boundary

Two apps on the same host rely on distinct `Path` attributes to isolate sessions.

**Analysis:** `Path` only scopes cookie transmission, not trusted isolation. Separate apps/hosts, harden sessions, and enforce server-side authorization.

### Scenario H — ZAP Flags UI Cookie Missing `HttpOnly`

A `theme=dark` cookie is intentionally read by JavaScript and carries no session.

**Analysis:** Verify cookie type. The flag alert may be factually true yet does not mean session leakage. Risk-rate by data sensitivity without disabling the rule globally.

### Scenario I — Cookie Named `__Host-session` Yet Sets `Domain=example.test`

Response sends `Set-Cookie: __Host-session=...; Domain=example.test; Path=/; Secure`.

**Analysis:** Violates `__Host-` rules on prefix-enforcing browsers; the cookie may be rejected. Remove `Domain` or pick another naming/architecture and test in real browsers.

### Scenario J — Browser DevTools Shows Session ID

A tester spots an `HttpOnly` cookie in DevTools and claims `HttpOnly` is broken.

**Analysis:** DevTools runs with higher privileges than page JavaScript. Check `Set-Cookie` and `document.cookie` inside the test site; never paste session IDs into issues.

### Scenario K — Session Logged Out, Yet Old Cookie Still Works

The app deletes the browser cookie while the server session stays active; replaying the old session ID still grants access.

**Analysis:** Session lifecycle/revocation flaw; `Secure`/`HttpOnly`/`SameSite` cannot fix it. Implement server-side invalidation and post-logout tests.

### Scenario L — DAST Uses Python `requests` to “Test `SameSite`”

A script manually passes a `Cookie` header on a simulated cross-site request and sees the API accept it.

**Analysis:** HTTP client libraries do not necessarily enforce `SameSite` like browsers. Testing `SameSite` requires real browsers and real site contexts; an API accepting a manually sent cookie does not prove browsers attach it automatically in that flow.

### Scenario M — Admin Subdomain `GET` Assumed Cross-Site

App and admin subdomain share the same registrable domain over HTTPS; the test team assumes `SameSite=Strict` blocks all requests between them.

**Analysis:** They may be **same-site** despite being cross-origin. Enforce proper authorization, CSRF/Origin policies, and host isolation. `SameSite` does not isolate trusted from untrusted subdomains.

### Scenario N — Login `POST` Fails Returning from IdP to App

An SSO callback receives a cross-site `POST`, and a `Lax` or `Strict` state cookie is not attached as expected.

**Analysis:** Trace protocol flow, callback method, required cookies, and anti-CSRF/OIDC `state`/`nonce` defenses. Adjust the **specific** cookie with browser tests rather than disabling OAuth checks.

### Scenario O — `SameSite` Omitted, Yet Scan Looks “Clean”

A modern browser defaults to `Lax`, while `Set-Cookie` omits explicit `SameSite`.

**Analysis:** Defaults depend on browser/version and can have exceptions. If policy requires explicit declaration, this remains a config fix. Never rely on defaults to prove behavior across all clients.

## 26. Testing and Remediation Checklist

### Cookie Identification

- [ ] Identified which cookies carry **sessions/auth tokens**; separated theme/CSRF/analytics cookies.
- [ ] Located all places creating or updating cookies: login, refresh, logout, redirects, SSO, gateways.
- [ ] Recorded cookie name, `Domain`, `Path`, expiry, and prefix rules.
- [ ] Ensured testing runs against HTTPS staging, exact artifact/commit, and supported browsers.
- [ ] Excluded real cookie values from reports, HARs, and tickets.

### `Secure`

- [ ] Session cookies issued with `Secure` over runtime HTTPS.
- [ ] Verified browsers withhold `Secure` cookies over insecure HTTP in the lab.
- [ ] Configured TLS termination and forwarding headers to trust only authorized proxies.
- [ ] Prevented dev HTTP settings from weakening production.
- [ ] Applied appropriate HTTPS/HSTS policies without treating HSTS as a replacement for `Secure`.

### `HttpOnly`

- [ ] Session cookies carry `HttpOnly`.
- [ ] Page JavaScript on test site cannot read the cookie via `document.cookie`.
- [ ] Understood browsers can still send `HttpOnly` cookies on valid requests.
- [ ] Maintained separate XSS defenses rather than relying on `HttpOnly` to stop XSS.
- [ ] Evaluated JS-readable cookies based on data sensitivity and policy.

### `SameSite`

- [ ] Made explicit choices between `Strict`, `Lax`, and `None` aligned with real flows.
- [ ] When using `None`, included `Secure` and tested third-party cookie behavior.
- [ ] Tests distinguish **same-site** from **same-origin**; never used different ports to simulate different sites.
- [ ] Ran browser tests for top-level `GET`/`POST` or subresources per scope.
- [ ] Avoided relying on browser `Lax` defaults in place of explicit policy.
- [ ] Avoided treating `SameSite` as a replacement for CSRF, `Origin` checks, or authorization.
- [ ] Tested SSO/OIDC, deep links, and embedded apps where applicable.

### SAST, DAST, and CI/CD

- [ ] Semgrep/CodeQL locate cookie-issuing code and configs needing review in relevant codebases.
- [ ] ZAP observed **`Set-Cookie` after login** on real responses, not public pages alone.
- [ ] Avoided equating “0 alerts” with session/CSRF/XSS/BOLA safety.
- [ ] Triaged findings by cookie sensitivity and runtime evidence.
- [ ] Added regression tests for login/renewal/logout and browser cookie flags.
- [ ] Used **confirmed, false positive, inconclusive, not tested** statuses and recorded coverage gaps.
- [ ] Enforced redaction, access restrictions, and post-test cleanup of artifacts/credentials.
- [ ] Correlated SAST and DAST findings to the exact code revision and deployment.

### Key Takeaways

- **`Secure`**: restricts cookies to secure connections; **does not encrypt cookies in storage/logs** and does not replace authentication.
- **`HttpOnly`**: prevents page JavaScript from reading cookie values; **does not stop JavaScript from sending cookie-bearing requests**.
- **`SameSite=Strict`** strongly restricts cross-site contexts; **`Lax`** allows certain top-level safe-method navigations; **`None`** allows cross-site contexts per attribute yet requires `Secure` and remains subject to browser policies.
- **Same-site does not mean same-origin.** Two subdomains can be same-site yet cross-origin and still governed by CORS/`Domain`/`Path`.
- **CSRF, XSS, session lifecycle, and authorization** remain separate concerns and are never “solved” simply because cookies carry all three flags.
- **SAST** locates cookie-issuing code/config; **DAST/ZAP and browser tests** provide runtime header and real-context behavioral evidence.
- **Trustworthy testing** identifies sensitive cookies, uses authorized staging, never leaks session IDs, verifies real browsers, and states conclusion limits clearly.
