# Cookie Scope: Host, Domain, Path Scope, and Cookie-Sending Context

## 1. What is cookie scope?

**Cookie scope** is the set of rules that determine where a cookie is stored, which requests carry it, and which JavaScript can access it. When a server sends a Set-Cookie header, the browser does not just store a name/value string. It also applies attributes for host/domain, path, secure transport, JavaScript access permissions, same-site context, and expiration. These attributes determine **which cookies match the current request**.

Cookies are a long-standing state mechanism of the web, commonly used for sessions, UI preferences, shopping carts, and other identifiers. Because browsers automatically attach cookies to matching requests, cookie scope directly affects session security and CSRF.

This lesson belongs to the **Cookie** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The content focuses on how browsers determine which host and path a cookie belongs to, when cookies are sent, and the limitations of each attribute. The goal is to design sufficiently narrow session cookies, understand the difference between cookie scope and origin/SOP, and avoid treating Domain, Path, SameSite, or HttpOnly as a complete authorization mechanism.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **host-only** cookies from cookies with the **Domain** attribute.
2. Explain how **Path** determines matching request paths and why Path is not a strong security boundary.
3. Understand that cookies are not isolated by port like origin-based storage.
4. Distinguish **Secure**, **HttpOnly**, **SameSite**, and scope-related attributes.
5. Understand the **__Host-** and **__Secure-** prefixes and partitioned cookies.
6. Analyze duplicate-name cookies, broad domains, untrusted subdomains, and cookie tossing.
7. Relate cookie scope to SOP, CORS, authentication, authorization, and CSRF.
8. Verify behavior through DevTools, request headers, and Set-Cookie responses.

## 2. How are cookies stored and sent?

The server creates a cookie via the Set-Cookie response header:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html
~~~

The browser receives the header, checks cookie syntax and policy, and stores the cookie if valid. On subsequent matching requests, the browser sends the name/value pairs in the Cookie request header:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=opaque-value
~~~

Key points:

- **Set-Cookie** is used to set a cookie.
- **Cookie** is used to send matching cookies.
- The Cookie request header contains only name/value pairs; it does not send back Domain, Path, Secure, HttpOnly, or SameSite.
- A cookie does not by itself prove the user is authorized to perform an action. The backend must verify the session and enforce authorization.
- The browser decides which cookies match based on the URL, context, and its policies; clients should not manually construct Cookie headers via JavaScript.

## 3. Host-only cookies and Domain cookies

This is the foundational distinction of cookie scope.

### 3.1. Host-only cookie: narrow by default to the creating host

If Set-Cookie **does not have a Domain attribute**, the cookie is a host-only cookie. The browser sends it only to the exact host that set it, without automatically expanding to subdomains.

Example response from https://app.example.test:

~~~http
Set-Cookie: app_session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This cookie matches requests to `app.example.test`. It is not sent to `api.example.test` or `admin.example.test` merely because they share the same registrable domain.

Host-only is usually the better choice for session cookies because it reduces sharing scope across subdomains.

### 3.2. Domain cookie: expands to the domain and matching subdomains

If the server specifies Domain, the cookie can be sent to that domain and matching subdomains under domain-matching rules.

~~~http
Set-Cookie: shared_pref=dark; Domain=example.test; Path=/; Secure; SameSite=Lax
~~~

The cookie can be sent to:

- example.test
- app.example.test
- api.example.test
- admin.example.test

The cookie is not sent to non-matching domains such as `example.test.attacker.test` or another domain.

If you only want the `app.example.test` host, do not set `Domain=example.test`. Omit the Domain attribute to create a host-only cookie.

### 3.3. A leading dot in Domain grants no extra scope

Forms like `Domain=example.test` and `Domain=.example.test` are treated equivalently by modern browsers for domain matching; a leading dot no longer signifies a separate scope. Do not rely on a dot to distinguish host-only cookies from domain cookies. The deciding factor is **whether the Domain attribute is present or not**.

### 3.4. Cookies cannot be set for a public suffix

A host cannot set a cookie with a Domain equal to a public suffix such as `com` or `co.uk` so that the cookie spreads across all websites under that suffix. Browsers use the Public Suffix List and cookie rules to reject invalid Domains like these.

For example, a website at `shop.example.co.uk` can set a cookie for `example.co.uk` if valid, but cannot set a cookie for `co.uk`.

Do not write your own public suffix check by taking the last two labels of a hostname; public suffix rules have many exceptions and change with the list.

### 3.5. Domain cookies expand the trust boundary

If `app.example.test` sets:

~~~http
Set-Cookie: session=secret; Domain=example.test; Path=/; Secure; HttpOnly
~~~

then matching subdomains can also receive the cookie. If a legacy subdomain is taken over, suffers from XSS, or hosts customer-controlled content, a shared cookie can increase the impact.

HttpOnly cookies cannot be read via `document.cookie`, but the browser can still automatically send the cookie to subdomains matching Domain. Therefore, caution is needed when broadening the Domain of a session cookie.

## 4. Path: which paths receive the cookie?

The Path attribute restricts the request paths that the browser considers matching for the cookie.

Example:

~~~http
Set-Cookie: admin_pref=compact; Path=/admin; Secure; HttpOnly
~~~

The cookie can match:

- /admin
- /admin/
- /admin/users
- /admin/reports/2026

But does not match:

- /administrator
- /admin-panel
- /account

Path matching is not simply any string starting with `/admin`: if the cookie path does not end with a slash, the next character in the request path must be a slash to form a segment boundary.

### 4.1. Default Path when Path is omitted

If the server does not send a Path attribute, the browser computes the default-path based on the request path that created the cookie. Typically, this is the directory containing the request path, dropping the final segment.

Example response originating from:

~~~text
https://app.example.test/account/settings
~~~

If Path is omitted, the default-path is typically:

~~~text
/account
~~~

The cookie can be sent for `/account` and matching subpaths. Do not assume default-path is always `/`; if a cookie needs to apply to the entire application, explicitly set `Path=/`.

### 4.2. Path is not a security boundary for applications

`Path=/admin` does not create a separate origin or JavaScript sandbox. The `document.cookie` API only exposes cookies matching the URL/path of the current document; however, a same-origin script can navigate or create a document/iframe at `/admin` and read `document.cookie` in that context if the cookie lacks HttpOnly. Therefore, Path is not a strong security boundary for isolating applications on the same host. In addition, a server receiving a Cookie header typically sees only name/value and does not know which Path the cookie was set with.

Consequently:

- Do not use Path to separate sessions between two applications with different trust levels.
- Do not rely on Path to authorize administrative routes.
- Use host-only cookies or separate origins if host isolation is required.
- The backend must still enforce authorization checks on every endpoint.

## 5. Cookies are not isolated by port

A standard web origin consists of scheme + host + port. Cookie scope has no corresponding Port attribute.

Example of two services:

~~~text
https://app.example.test:443
https://app.example.test:8443
~~~

These two URLs have different origins due to different ports. However, cookies matching the host `app.example.test` are not separated into two distinct jars just because the port differs. The browser can send matching cookies to both ports according to cookie rules and related transport policies.

Similarly, during local testing:

~~~text
http://localhost:3000
http://localhost:4000
~~~

The two applications have different origins because of their ports, yet cookies do not use ports as an isolation criterion. This can cause surprises when one local server sets a cookie and another server on the same host receives it.

| Mechanism | Separated by port? | Primary scope |
| --- | --- | --- |
| SOP / origin | Yes | Scheme, host, port. |
| localStorage | Yes, per origin | Document origin (along with partitioning policies). |
| Cookie | **No** | Host/domain, path, Secure, SameSite, expiry, and related attributes. |
| Cookie Domain | No | Domain-match to matching host/subdomains. |

Do not use cookies as if they could isolate two services running on two ports. If two applications on the same host have different trust levels, consider separate hosts and appropriate session controls.

## 6. Secure: restricting cookie transmission over insecure connections

The Secure attribute instructs the browser to send the cookie only over a secure channel according to cookie rules, typically HTTPS.

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Secure helps reduce the risk of cookies being sent over unencrypted HTTP. It does not:

- Encrypt the cookie when stored in the browser or server logs.
- Prevent XSS.
- Prevent CSRF on its own.
- Verify that the user has permission to access the resource.
- Turn an HTTP endpoint into a secure endpoint.

Secure cookies still require HTTPS across the entire application and proper TLS configuration. HSTS can add a policy forcing the browser to use HTTPS for the host, but it does not replace the Secure attribute on cookies.

Some browsers treat `localhost` as a special trusted context for development, so testing Secure cookies on `localhost` may differ from standard HTTP hostnames. Do not infer production configuration from `localhost` behavior.

## 7. HttpOnly: restricting JavaScript access

HttpOnly prevents the cookie from being exposed through JavaScript APIs such as `document.cookie`. The browser still manages the cookie and can send it in matching requests.

Example:

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

On a page on the same host:

~~~js
console.log(document.cookie);
~~~

The `session` cookie with HttpOnly does not appear in the output. However, matching requests can still carry:

~~~http
Cookie: session=opaque
~~~

### 7.1. HttpOnly does not neutralize XSS

If a page has XSS, malicious scripts can still call APIs under the logged-in session because the browser automatically attaches cookies per policy. Scripts can also read same-origin response bodies, modify the DOM, or perform actions the user is authorized to perform.

Therefore, HttpOnly is a layer that reduces the ability to steal cookies via JavaScript, not a solution that eliminates the impact of XSS. XSS must be prevented through safe data/DOM handling, CSP, Trusted Types when appropriate, and backend authorization.

### 7.2. HttpOnly cookies are still vulnerable to CSRF

The browser automatically sends matching cookies. An external page can attempt to trigger requests to the application. HttpOnly does not stop the browser from sending cookies; SameSite, CSRF tokens, request origin checks, and backend protections are required based on the threat model.

## 8. SameSite: sending cookies based on site context

SameSite controls whether the browser sends cookies in **same-site** or **cross-site** contexts. It is not a replacement for host/domain/path attributes and does not mean same-origin.

### 8.1. SameSite=Strict

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Strict
~~~

Strict restricts cookies to same-site contexts under cookie rules. It can cause the cookie not to be sent when a user navigates from an external website into the application via a top-level link, affecting login/navigation experience.

Use it when business flows permit and after testing the impact on external links, SSO, and redirects.

### 8.2. SameSite=Lax

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Lax allows cookies in same-site contexts and certain cross-site top-level navigations using safe methods as defined by the browser. It is usually a balanced choice for standard session cookies.

Do not assume all cross-site requests are blocked: top-level GET navigations may still send cookies. Therefore, GET endpoints **must not modify sensitive business state**.

### 8.3. SameSite=None

~~~http
Set-Cookie: widget_session=opaque; Path=/; Secure; HttpOnly; SameSite=None
~~~

None allows cookies to be sent in cross-site contexts if other conditions permit. `SameSite=None` cookies require `Secure` as mandated by modern browsers.

Cross-site cookies can still be blocked or partitioned by browser privacy policies, user settings, and context. `SameSite=None` does not guarantee third-party cookies will always be sent.

### 8.4. Same-site differs from same-origin

In the schemeful same-site model, two URLs can be cross-origin yet same-site:

~~~text
https://app.example.test
https://api.example.test
~~~

Different hosts mean cross-origin, but the same scheme and registrable domain mean they can be same-site. SameSite does not use port as an origin component.

| Attribute / Concept | Question |
| --- | --- |
| SOP / origin | Do the two documents share the same scheme, host, and port? |
| SameSite | In what site context does the request originate relative to the cookie's site? |
| Domain | Which hosts can receive the cookie? |
| Path | Which request paths match? |
| Secure | Does the connection meet secure cookie-transmission requirements? |

SameSite helps mitigate CSRF but does not replace CSRF tokens or backend checks in every architecture. In particular, evaluate subdomains that are same-site yet do not share the same trust level.

## 9. Cookie prefixes: __Host- and __Secure-

Cookie prefixes are naming conventions supported by browsers to enforce additional constraints when accepting `Set-Cookie`.

### 9.1. The __Secure- prefix

A cookie starting with `__Secure-` must be set from a secure origin and must include the `Secure` attribute according to prefix rules.

~~~http
Set-Cookie: __Secure-session=opaque; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

This prefix helps browsers reject certain forged cookies that fail the Secure requirement. However, it does not automatically require host-only; the cookie can still declare `Domain` unless prohibited by other rules.

### 9.2. The __Host- prefix

A cookie with the `__Host-` prefix has stricter requirements in supporting browsers:

- Must have `Secure`.
- Must have `Path=/`.
- Must not have a `Domain` attribute.
- Must be set from a secure origin according to prefix rules.

Example session cookie:

~~~http
Set-Cookie: __Host-session=opaque; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

If `Domain=example.test` is added or `Path=/` is omitted, prefix-supporting browsers will reject that cookie.

`__Host-` is a strong choice for host-only session cookies when browser compatibility allows. Prefixes do not replace authentication, authorization, or CSRF protection.

### 9.3. Prefixes do not replace checking cookie attributes

Not all older browsers support every prefix identically. The backend should still explicitly configure attributes and not rely solely on a prefix to assume what attributes a cookie has. Verify actual `Set-Cookie` headers and target browser behavior.

## 10. Partitioned cookies and third-party cookies

Modern browsers have storage partitioning mechanisms to reduce cross-site user tracking. **Partitioned cookies** (CHIPS: Cookies Having Independent Partitioned State) allow certain cookies to be stored keyed by both the cookie host and the embedding **top-level site**.

Example:

~~~http
Set-Cookie: widget_state=opaque; Secure; HttpOnly; SameSite=None; Partitioned
~~~

In supporting browsers, a Partitioned cookie has a partition key bound to the top-level site. The same third-party widget embedded on two different top-level websites can receive two separate partitioned cookies instead of sharing cross-site state.

Points to note:

- Partitioned does not mean cookies are separated by port.
- Partitioned cookies require `Secure` under current mechanism requirements.
- When cross-site sending is required, `SameSite=None` and appropriate credentials conditions must typically be configured.
- Support and third-party cookie policies vary by browser, mode, and settings.
- Partitioning does not replace authentication, authorization, or request origin checks.

Do not assume all browsers store and send third-party cookies under the same policy. Test actual integrations, especially for login iframes, payments, widgets, and SSO.

## 11. Duplicate-name cookies and cookie tossing

A request can contain multiple cookies with the same name stored under different scopes (for example, different Path or Domain):

~~~http
Cookie: session=host-value; session=domain-value
~~~

The Cookie request header does not carry Domain/Path metadata for each pair, so the server may struggle to tell which cookie a value came from by looking at the header alone. Frameworks may pick the first, the last, or build a list depending on the parser.

**Cookie tossing** is a class of issues that occurs when a host/subdomain can set a cookie with the same name as the main application's cookie at a broad Domain scope, producing multiple duplicate values or causing the server to misinterpret them.

Defenses:

- Use session cookie names with the `__Host-` prefix when appropriate.
- Avoid broad Domains for sessions if sharing is unnecessary.
- Do not reuse the same cookie name across different Paths/Domains unless the backend explicitly handles duplicates.
- Verify how your parser/framework handles duplicates and reject ambiguous cases if necessary.
- When changing a cookie's name/scope, delete the old cookie using its exact corresponding Domain/Path to prevent stale duplicates from persisting.

### 11.1. Deleting cookies requires matching scope

To delete a cookie, the server typically resends the same name and corresponding Domain/Path scope as the cookie being deleted, with a past expiry or `Max-Age=0`:

~~~http
Set-Cookie: session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

If the original cookie was created with `Domain=example.test` or `Path=/admin`, a host-only deletion header or a different Path may fail to delete the old cookie. Inspect DevTools Application/Storage to confirm the cookie actually disappears.

## 12. Cookie scope differs from SOP and CORS

Cookies and origins have different scopes:

- SOP compares origins consisting of scheme, host, and port.
- Cookie Domain/host scope does not use port to separate cookies.
- Cookie Path restricts request paths but does not create a DOM sandbox.
- CORS governs whether cross-origin JavaScript is allowed to read responses per policy.
- Cookies are managed by the browser and automatically sent if the request meets cookie policy; ACAH does not allow JavaScript to manually set `Cookie`.

Frontend example:

~~~js
const response = await fetch("https://api.example.test/profile", {
  credentials: "include"
});
~~~

Even with `credentials: "include"`, cookies are sent only if host/domain, path, Secure, SameSite, and browser policies allow it. For JavaScript to read the response, the API also needs CORS allowing the specific origin and configuring credentials accordingly.

With credentialed CORS, example response:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use `Access-Control-Allow-Origin: *` for credentialed responses. And CORS allowing the frontend to read a response does not by itself prove the user is authorized to view the record.

## 13. Cookie scope and CSRF

Cookies are typically sent automatically by the browser. This makes session cookies convenient, but also creates **Cross-Site Request Forgery (CSRF)** risk: an external site can cause the browser to send requests to the application in certain contexts, carrying cookies if cookie policy permits.

Defense layers to combine:

1. Use appropriate SameSite; understand top-level navigations and cross-site contexts.
2. For state-changing operations, use a session-bound CSRF token or equivalent defense mechanism.
3. Check Origin/Referer or Fetch Metadata when appropriate; define a clear policy for missing headers.
4. Do not perform state changes via GET.
5. Enforce authentication, authorization, and ownership checks on the backend.
6. Require re-authentication or additional confirmation for highly sensitive actions.

HttpOnly does not prevent CSRF because the browser still sends cookies automatically. Secure protects transport, not user intent. SameSite reduces some cross-site requests but does not replace all control layers.

### 13.1. Same-site does not mean trusted

Suppose `legacy.example.test` is compromised while the API is at `api.example.test`. The two hosts are cross-origin but can be same-site. A SameSite cookie can still be sent in matching same-site requests.

If the application trusts every subdomain on the same site, an attacker can leverage a weak subdomain to send requests. Subdomains, Domain cookies, CSRF tokens, and backend authorization must be evaluated as distinct boundaries.

## 14. Recommended session cookie configuration

A commonly suitable pattern for a session cookie used only on a single HTTPS host:

~~~http
Set-Cookie: __Host-session=OPAQUE_RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning:

| Attribute | Reason |
| --- | --- |
| `__Host-` | Browsers supporting the prefix enforce Secure, `Path=/`, and no Domain. |
| `Secure` | Sent only over secure connections per cookie rules. |
| `HttpOnly` | Not exposed to JavaScript. |
| `Path=/` | Cookie matches all paths on the host. |
| No Domain | Host-only, not automatically shared with subdomains. |
| `SameSite=Lax` | Reduces certain cross-site requests while still supporting common safe top-level navigations. |

Depending on the application, also consider:

- `Max-Age` or `Expires` for lifetime; session cookies without a fixed expiry can still be restored by browsers depending on settings.
- Session rotation after login or privilege changes.
- Server-side session invalidation upon logout, expiration, or incident detection.
- CSRF tokens and request source verification for state-changing operations.
- HSTS and well-configured TLS.
- Limiting session privileges, lifetime, and adding anomaly detection mechanisms.

There is no single cookie configuration suitable for every system. SSO, cross-site iframes, payments, multiple subdomains, or legacy applications may require custom design; choose the smallest scope that satisfies functionality.

## 15. Examples of scope decisions

| Need | Typically suitable configuration/design | Risks to review |
| --- | --- | --- |
| Session used only at app.example.test | Host-only, `__Host-`, `Path=/`, `Secure`, `HttpOnly`, appropriate `SameSite` | XSS can still act via the session; CSRF/backend checks are required. |
| Sharing cookies between app and api subdomains | Consider domain/session design or separate tokens per architecture | Broad Domain increases trust across subdomains; cross-origin still requires CORS. |
| Cookie used only at /admin | Can set `Path=/admin` to reduce sending outside the path | Path is neither an authorization boundary nor JavaScript isolation. |
| Third-party widget in iframe needing state per embedding site | Consider Partitioned cookie with Secure and matching configuration | Browsers may block third-party cookies; test compatibility and fallbacks. |
| Cookie must be sent cross-site | `SameSite=None; Secure` if browser policies allow | Third-party cookie policy, partitioning, CSRF, and credentialed CORS. |
| Cookie containing sensitive session | Host-only, `Secure`, `HttpOnly`, appropriate `SameSite`, short lifetime | Session management, rotation, revocation, CSRF, and XSS still require protection. |

## 16. Practice A — Observing host-only and Domain cookies

Perform this in a local/staging environment you control, or a test domain configured with multiple subdomains. With `localhost`, testing domains/subdomains is not fully representative of production.

Suppose you have:

- https://app.example.test
- https://api.example.test

From a response of `app.example.test`, try setting a host-only cookie:

~~~http
Set-Cookie: host_only_demo=one; Path=/; Secure; SameSite=Lax
~~~

Then set a domain cookie:

~~~http
Set-Cookie: domain_demo=two; Domain=example.test; Path=/; Secure; SameSite=Lax
~~~

In DevTools → **Application/Storage → Cookies**, observe the Domain/HostOnly column if displayed by the browser. Send requests to both `app` and `api`, and inspect the Network → Request Headers tab.

Expected results to verify:

- `host_only_demo` is sent only to the host that set it.
- `domain_demo` can be sent to matching subdomains.
- The two hosts remain cross-origin; cookie Domain does not allow SOP DOM access.

## 17. Practice B — Cookies are not separated by port

On `localhost`, run two servers on the same host:

- http://localhost:3000
- http://localhost:4000

From the port 3000 server, return:

~~~http
Set-Cookie: port_demo=value; Path=/
~~~

Open the page on port 4000 and inspect the Cookie request header in Network or server logs. Cookie behavior can be subject to secure-context/local development exceptions and browser policies, so document the specific test environment.

Compare `location.origin` on both pages: they differ because of the port. This demonstrates that origin and cookie scope do not share the same rule set. Do not use cookies to isolate two services sharing a hostname.

## 18. Practice C — Path is not a sandbox

On a test host, set:

~~~http
Set-Cookie: path_demo=value; Path=/admin
~~~

Visit:

~~~text
https://app.example.test/admin
https://app.example.test/admin/users
https://app.example.test/administrator
https://app.example.test/account
~~~

In Network, observe which requests carry `path_demo`. Then open a page on the same host with a different path and check `document.cookie` if the cookie lacks HttpOnly.

The goal is to distinguish two things: Path determines whether a cookie is sent with a request path; it does not create a new origin or an isolated JavaScript zone. Do not use real data/sessions in tests.

## 19. Practice D — HttpOnly, Secure, and SameSite

Create demo cookies with different attributes:

~~~http
Set-Cookie: demo_http_only=one; Path=/; HttpOnly; SameSite=Lax
Set-Cookie: demo_secure=two; Path=/; Secure; SameSite=Lax
Set-Cookie: demo_strict=three; Path=/; Secure; SameSite=Strict
Set-Cookie: demo_none=four; Path=/; Secure; SameSite=None
~~~

Observe:

1. The HttpOnly cookie does not appear in `document.cookie`, but can appear in matching Cookie requests.
2. The Secure cookie is not sent over plain HTTP, except under special browser secure-context rules such as `localhost`.
3. Compare SameSite when navigating from another site versus when requests originate from the same site.
4. `SameSite=None` requires `Secure` in modern browsers; third-party cookie policies may continue to block or partition the cookie.

Do not use real browsers or accounts to test data-modifying requests.

## 20. Cookie scope review checklist

- [ ] Does the session cookie genuinely need a broad Domain? If not, omit Domain to use host-only.
- [ ] Can the `__Host-` prefix be used with `Secure`, `Path=/`, and no Domain?
- [ ] Is Path properly understood as a request-path filter rather than authorization or a sandbox?
- [ ] Do cookies have `Secure` on production HTTPS?
- [ ] Do session cookies have `HttpOnly` if JavaScript does not need to read them?
- [ ] Is SameSite chosen based on real login, SSO, redirect, iframe, and CSRF flows?
- [ ] Are there duplicate-name cookies across different Domains/Paths? How does the backend parser handle them?
- [ ] Are old cookies deleted using the exact Path/Domain when scope changes?
- [ ] Is there any untrusted subdomain receiving a Domain cookie?
- [ ] Does the system assume cookies are separated by port? If so, refactor the architecture.
- [ ] Do third-party/iframe cookies need `Partitioned`, and how do target browsers support it?
- [ ] Does the backend authenticate and authorize independently of the browser sending cookies?
- [ ] Are CSRF tokens / Origin checks or Fetch Metadata appropriate for the endpoints?
- [ ] Do credentialed CORS responses use specific origins and proper ACA-Credentials?
- [ ] Does the session have rotation, expiry, revocation, and server-side logout?
- [ ] Cookie values are not logged, and session secrets are not placed in URLs/telemetry.

## 21. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "Omitting Domain means the cookie is used for all subdomains." | **False** | Omitting Domain creates a host-only cookie. |
| "Domain=.example.test differs from Domain=example.test." | **False** | A leading dot makes no domain-match difference in modern browsers. |
| "Path=/admin prevents JavaScript on other paths from reading the cookie." | **False** | Path is not a JavaScript sandbox. |
| "Cookies are separated by port like SOP." | **False** | Cookies have no port scope. |
| "HttpOnly prevents all XSS impact." | **False** | XSS can still call APIs within the user's session. |
| "Secure encrypts cookies in browser storage." | **False** | Secure restricts transmission over secure connections; it does not encrypt storage/logs. |
| "SameSite=Strict replaces CSRF tokens in all cases." | **False** | Site context, subdomains, and endpoint design must be evaluated. |
| "Same-site means same-origin." | **False** | Subdomains can be cross-origin yet same-site. |
| "Domain cookies are always required to share logins." | **False** | SSO/tokens or dedicated designs can be used; broad Domain widens the trust scope. |
| "The Cookie request header tells the server the Path/Domain of each cookie." | **False** | The Cookie header contains only name/value. |
| "The __Host- prefix authenticates the session on its own." | **False** | The prefix constrains cookie attributes, not user identity. |
| "Partitioned cookies are always sent in every iframe." | **False** | Still depends on browser, Secure, SameSite, and cookie policies. |

## 22. Summary

Cookie scope determines **which host, which path, and which context** can receive a cookie. Host-only cookies are usually narrower than domain cookies; Path filters request paths but is not a strong security boundary; cookies are not isolated by port; Secure, HttpOnly, and SameSite solve different problems. The `__Host-` prefix helps bind session cookies to a single host in supporting browsers, while Partitioned cookies serve certain cross-site integrations needing separate state per top-level site.

Keep three principles in mind:

1. **Least necessary scope:** prefer host-only for sessions, avoid broad Domains, use explicit Path and expiry, and consider `__Host-`.
2. **Do not confuse attributes:** Secure protects transport, HttpOnly restricts JavaScript from reading cookies, SameSite controls site context, and Path/Domain determine matching requests; no attribute replaces authorization.
3. **Protect sessions on the backend:** cookies travel automatically with requests, so CSRF protection, session management, authentication, and authorization are required for every operation.

When reviewing a cookie, ask: **which host can receive it, which path triggers sending it, what site context is the request in, can scripts read it, is the connection secure, and what permissions does the server verify after receiving the cookie?** Answering each question clearly helps set the right cookie scope and avoid widening trust boundaries unnecessarily.
