# Cookie test: testing cookie attributes, scope, and behavior in the browser

## 1. Objectives of Cookie testing

Cookies are a lightweight state-storage mechanism in the browser that are automatically sent back on HTTP requests matching the cookie's scope. Applications commonly use cookies for sessions, refresh flows, CSRF defense, preferences, or login state. A misconfigured cookie can expose sessions over plain HTTP, let JavaScript read credentials, share cookies with untrusted subdomains, or attach cookies unexpectedly to cross-site requests.

Cookie testing verifies both sides: the server issues `Set-Cookie` per policy, and the browser stores and sends cookies accurately according to scope, context, and attributes. Simply seeing a cookie entry in DevTools does not prove the cookie is secure. You must inspect real requests, real responses, same-site/cross-site navigations, and behavior on target browsers.

This lesson guides building a cookie test matrix and creating test cases for `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, expiry, and cookie prefixes; testing credentials across fetch/form/navigation; distinguishing CORS from browser cookie sending; and automating flows with Playwright.

After this lesson, you can:

- Explain how cookies are created, stored, and sent back.
- Test host-only cookies, `Domain`, `Path`, and cookie collisions.
- Verify `Secure`, `HttpOnly`, `SameSite`, and expiry.
- Test cookie prefixes `__Host-`, `__Secure-`, and related prefixes.
- Distinguish same-origin, same-site, and cross-site during testing.
- Test CSRF and credentialed CORS using a real browser.
- Test third-party cookies and partitioned cookies.
- Use DevTools, `curl`, and Playwright to collect evidence.
- Write regression tests for session cookies and logout.

## 2. Cookie flow and checkpoints to test

The server creates a cookie via the `Set-Cookie` response header. The browser validates attributes, stores the cookie if valid, and sends a `Cookie` header on requests satisfying domain, path, scheme, `SameSite`, partition, and browser policy rules.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    B->>A: POST /login
    A-->>B: Set-Cookie: __Host-session=...
    Note over B: Validate attributes and store cookie
    B->>A: GET /account + Cookie
    A-->>B: 200 OK
    Note over B,A: Cookie sent only when scope/context rules match
```

Key checkpoints:

1. The server emits the intended cookie name, value, and attributes.
2. The browser accepts or rejects the cookie according to rules.
3. The cookie is sent only to matching host/path/scheme.
4. Whether the cookie is sent during top-level navigation, iframes, forms, and fetch.
5. Whether JavaScript can read the cookie.
6. Whether logout/revocation invalidates the server-side session and clears the browser cookie.
7. Whether browser privacy controls alter third-party cookie behavior.

### 2.1 Do not test solely by reading document.cookie

`document.cookie` hides `HttpOnly` cookies; it also cannot show all cookie attributes the way DevTools does. A cookie may exist in storage yet be withheld due to `SameSite`, domain, path, `Secure`, partition, or browser policy.

Combine Application → Cookies, Network → request/response headers, redacted server-side request logs, and real navigation/fetch test cases.

## 3. Cookie structure and attributes

Example session cookie:

```http
Set-Cookie: __Host-session=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Meaning | What to verify |
| --- | --- | --- |
| Name/value | Cookie identifier and value. | Contains no unnecessary sensitive data; session value is opaque and unpredictable. |
| `Domain` | Host/domain permitted to receive the cookie. | Omit `Domain` when host-only is needed; do not over-broaden scope. |
| `Path` | Request paths receiving the cookie. | Choose appropriate path; do not treat `Path` as a security boundary. |
| `Secure` | Sent only over secure transport per browser rules. | Present on sensitive cookies; verify HTTPS environment. |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie`. | Present on session credentials when JS does not need access. |
| `SameSite` | Controls sending cookies in cross-site contexts. | Select `Strict`/`Lax`/`None` per business flow and CSRF model. |
| `Expires`/`Max-Age` | Expiration timestamp or lifetime. | Verify persistence and precedence. |
| `Partitioned` | Stores cookie per top-level site partition. | Verify CHIPS and browser support when used. |

A cookie can carry multiple attributes simultaneously. Browsers may ignore or reject cookies with invalid attribute combinations; therefore, verify the cookie is actually stored rather than only checking that the server sent the header.

### 3.1 Set-Cookie is a response header

A response may include multiple `Set-Cookie` lines. Servers must not fold them into a regular comma-separated header because `Expires` contains commas and `Set-Cookie` has distinct semantics. Frameworks must use APIs that append cookies properly.

### 3.2 Cookie requests do not send back attributes

Browsers send only name/value pairs in request headers:

```http
Cookie: __Host-session=opaque-session-value; theme=dark
```

`Secure`, `HttpOnly`, `SameSite`, `Path`, and `Expires` are not sent back in the `Cookie` request header. To inspect them, check `Set-Cookie` on responses or the cookie store in DevTools.

## 4. Building a test matrix before running

A Cookie test should have explicit expected results rather than relying on visual click-and-observe checks.

| Category | Varying condition | Outcome to verify |
| --- | --- | --- |
| Scope | Host-only vs `Domain` cookies | Which hosts receive the cookie. |
| Path | `/`, `/admin`, `/api` | Which request paths carry the cookie. |
| Transport | HTTP vs HTTPS | Whether `Secure` cookies are withheld over HTTP. |
| Script access | `HttpOnly` on/off | Whether `document.cookie` sees the cookie. |
| Site context | `Strict`/`Lax`/`None` | Whether cookies are sent on cross-site navigation/form/fetch. |
| Expiry | `Max-Age`/`Expires` | Whether cookies persist past expiration. |
| Prefixes | `__Host-`, `__Secure-` | Which attribute combinations browsers accept/reject. |
| CORS | same-origin/cross-origin | Under what conditions cookies are sent and responses are readable. |
| Privacy | third-party/partitioned | Whether cookies are blocked or partitioned. |
| Lifecycle | login/refresh/logout | Whether session rotation/revocation and cookie deletion work properly. |

For each test case, record:

- Test ID and objective.
- Browser/version, profile, and privacy settings.
- Origin/top-level site and request destination.
- Expected `Set-Cookie` header in the response.
- Expected cookie store state after the response.
- Whether subsequent requests carry/omit the cookie.
- Actual outcome, sanitized screenshot/trace, and verdict.

## 5. Testing host-only cookies and Domain

If `Set-Cookie` omits the `Domain` attribute, the browser creates a host-only cookie: the cookie is sent only to the exact host that set it. If the server sets `Domain=example.test`, the cookie may be sent to that domain and matching subdomains.

Example:

```http
Set-Cookie: host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: shared-session=def; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

Assuming responses come from `app.example.test`:

| Request to | `host-session` | `shared-session` |
| --- | --- | --- |
| `app.example.test` | May be sent | May be sent |
| `api.example.test` | Not sent | May be sent |
| `files.example.test` | Not sent | May be sent |
| `other.test` | Not sent | Not sent |

### 5.1 Testing host-only

1. Log in at `app.example.test`.
2. Confirm the `Set-Cookie` response omits `Domain`.
3. Send a request to `app.example.test` and confirm the cookie appears.
4. Send a request to another subdomain in the test environment.
5. Confirm the host-only cookie is not sent to that subdomain.

### 5.2 Testing Domain cookies

1. Set a cookie with `Domain=example.test`.
2. Open a controlled subdomain in the lab.
3. Confirm the cookie can be sent to the subdomain per scope.
4. Evaluate whether every subdomain is genuinely trusted to receive the session.

Do not set a broad `Domain` like `example.test` if the session is needed only on `app.example.test`. A weak or taken-over subdomain widens the attack surface when cookies are shared.

### 5.3 Domain cannot be set arbitrarily

Browsers reject `Domain` values that are neither the current domain nor a valid parent domain; public suffixes such as `.com` cannot be used as cookie domains. Test using controllable test domains rather than relying on `localhost` to infer all production domain rules.

### 5.4 Cookies are not isolated by port

Port is not part of cookie scope. Two apps at `https://app.example.test:443` and `https://app.example.test:8443` have different origins, yet cookies matching host/path/scheme may still be sent to both ports.

In the lab, set a host-only cookie on port 443 and then send a request to the same host on port 8443. Confirm the cookie can still appear on the second request. Never use ports to isolate sessions between two applications; when boundaries are required, use separate hosts and host-only cookies.

## 6. Testing Path

`Path` determines which request paths qualify for the browser to send a cookie. Example:

```http
Set-Cookie: admin-pref=1; Path=/admin; Secure; SameSite=Lax
```

This cookie may be sent to `/admin` and matching subpaths, but not to `/api` or `/profile`.

### 6.1 Testing path matching

Create endpoints in the lab:

- `/admin`
- `/admin/users`
- `/administrator`
- `/api`
- `/`

Set a cookie with `Path=/admin`, then inspect request headers at each endpoint. Path matching follows path-boundary rules; do not assume `/admin` matches `/administrator`.

### 6.2 Path is not a security boundary

`Path` does not isolate cookies like origins do. Different apps on the same host can share overlapping request paths and set cookies with the same name at different paths. Never rely on `Path` to protect a session from an untrusted app on the same host.

For primary sessions, `Path=/` is usually appropriate, especially with the `__Host-` prefix. Separate sensitive apps with distinct hosts/origins and host-only cookies when stronger boundaries are needed.

## 7. Testing Secure

`Secure` requires browsers to send the cookie only over secure channels per cookie rules. Production session cookies should carry `Secure` when applications run over HTTPS.

```http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 7.1 Testing over HTTPS

1. Open the app over HTTPS.
2. Log in and confirm `Set-Cookie` has `Secure`.
3. Inspect Application → Cookies for the `Secure` column.
4. Call an endpoint on the same host over HTTPS and confirm the cookie is sent.

### 7.2 Testing over HTTP

If the lab exposes a separate HTTP endpoint:

1. Set a non-`Secure` cookie and observe behavior.
2. Set a `Secure` cookie over HTTPS.
3. Send an HTTP request to the same host.
4. Confirm the `Secure` cookie is not sent over HTTP.

Browsers grant exceptions to `localhost` for `Secure` cookies; therefore, local results can differ from production hosts. Use HTTPS staging to verify final policies and never treat `localhost` as sole proof that `Secure` cookies are withheld over HTTP on real hosts.

### 7.3 Secure does not encrypt cookie values in storage

`Secure` governs transport transmission; it does not replace HTTPS, protect against XSS reading non-`HttpOnly` cookies, or encrypt values stored in the browser profile. Always use TLS and protect endpoints/sessions.

## 8. Testing HttpOnly

`HttpOnly` prevents scripts on a page from reading the cookie via JavaScript APIs such as `document.cookie`. The browser still attaches the cookie automatically to matching requests.

```http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 8.1 Testing JavaScript access

After logging in, run in Console:

```javascript
document.cookie
```

The `HttpOnly` `__Host-session` cookie must not appear in the output. Non-`HttpOnly` cookies such as theme preferences may appear.

### 8.2 Testing request behavior

Reload the page or call an authenticated endpoint. Confirm the browser still sends `__Host-session` in Request Headers even though JavaScript cannot read the cookie.

### 8.3 HttpOnly does not prevent all XSS actions

XSS cannot read `HttpOnly` session cookies directly, yet it can manipulate the DOM, call same-origin APIs using the active browser session, or read data the page can access. `HttpOnly` mitigates cookie theft via JavaScript; it does not replace CSP, output encoding, CSRF defenses, or server-side authorization.

### 8.4 Do not set HttpOnly on cookies the frontend must read

Some CSRF double-submit cookie designs require JavaScript to read a token cookie to place into a custom header; such cookies are normally non-`HttpOnly`. Evaluate the trade-off and design CSRF tokens appropriately. Session credentials should remain `HttpOnly` if the frontend does not need to read them.

## 9. Testing SameSite

`SameSite` controls whether browsers send cookies on requests in cross-site contexts. It is a CSRF mitigation layer, not a replacement for authorization or CSRF tokens in every application.

Three primary values:

| Value | General behavior |
| --- | --- |
| `Strict` | Withholds cookie on cross-site requests; sends cookie in same-site contexts. |
| `Lax` | Allows same-site and certain top-level cross-site navigations using safe methods, typically `GET`. |
| `None` | Allows sending in cross-site contexts when other conditions and browser privacy policies permit; requires `Secure`. |

If `SameSite` is omitted, modern browsers typically apply a default `Lax` behavior, though details vary across browsers and cookie-creation timing. For security policies, declare `SameSite` explicitly instead of relying on defaults.

### 9.1 Distinguishing same-origin and same-site

Same-origin compares scheme, host, and port. Same-site relies on schemeful site and registrable domain; port does not distinguish sites, and subdomains typically belong to the same site.

Examples:

| URL A | URL B | Relationship |
| --- | --- | --- |
| `https://app.example.test` | `https://app.example.test:8443` | Same-site, cross-origin due to port. |
| `https://app.example.test` | `https://api.example.test` | Typically same-site, cross-origin due to host. |
| `https://app.example.test` | `https://attacker.test` | Cross-site and cross-origin. |
| `https://app.example.test` | `http://app.example.test` | Cross-site under schemeful same-site, cross-origin. |

This matters during testing: a request from another subdomain can be cross-origin yet still same-site, allowing `SameSite` cookies to be sent. CORS and `SameSite` answer different questions.

### 9.2 Testing SameSite=Strict

1. Log in at the application site and receive a `SameSite=Strict` cookie.
2. Open a page on another site in the test environment.
3. Create a top-level link from that page to an application endpoint.
4. Observe that the initial cross-site navigation request does not carry the `Strict` cookie.
5. Once the application page is open and subsequent requests occur in a same-site context, verify the cookie is sent per policy.

`Strict` can break login redirects from identity providers or inbound links from other websites. Test legitimate business flows before choosing it.

### 9.3 Testing SameSite=Lax

For `Lax` cookies, test:

- Top-level cross-site `GET` navigation.
- Cross-site form `POST`.
- Cross-site iframe/subresource requests.
- Same-site requests from another subdomain.

`Lax` typically allows cookies on safe top-level navigations while blocking embedded cross-site requests and state-changing methods. Never use `GET` to mutate state; if the app does, `Lax` may provide insufficient protection.

Some browsers apply compatibility behavior for cookies omitting `SameSite` (default `Lax`), potentially allowing a brief window for top-level `POST` after a cookie is newly set. Test explicitly declared `SameSite=Lax` and cookies lacking the attribute as two separate cases.

### 9.4 Testing SameSite=None

Requires `Secure`:

```http
Set-Cookie: embedded-session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

Testing:

1. Open top-level site A.
2. Embed an iframe or send a fetch to site B.
3. Observe whether the cookie is sent.
4. Repeat with third-party cookie blocking enabled in the browser.
5. Distinguish cookies withheld by `SameSite` from cookies blocked by privacy settings.

`SameSite=None` does not guarantee third-party cookies are always sent. Browsers may block or partition third-party storage/cookies.

### 9.5 SameSite does not replace CSRF protection

`SameSite` does not cover every CSRF case:

- Same-site requests from untrusted subdomains may still carry cookies.
- Some legitimate cross-site flows require `SameSite=None`.
- Browsers/legacy clients may behave differently.
- Same-origin XSS can issue requests with cookies.

For state-changing operations, combine CSRF tokens, `Origin`/Fetch Metadata checks where appropriate, proper HTTP methods, and server-side authorization.

## 10. Testing cookie prefixes

Cookie prefixes let browsers enforce specific constraints when accepting `Set-Cookie`. They help prevent misconfiguration, though you must confirm target browsers support the prefix.

### 10.1 __Secure-

Cookies named with `__Secure-` must be set from a secure context and carry the `Secure` attribute:

```http
Set-Cookie: __Secure-preference=dark; Path=/; Secure; SameSite=Lax
```

Run negative tests by omitting `Secure` or setting over HTTP in an appropriate environment; supporting browsers must reject cookies failing these conditions.

### 10.2 __Host-

`__Host-` requires:

- `Secure` must be present.
- `Path=/` must be present.
- `Domain` must be omitted.

Example:

```http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

This prefix creates a host-only cookie with tighter scoping and helps prevent subdomains from setting a cookie with the same prefix for a parent domain.

### 10.3 __Http- and __Host-Http-

The `__Http-` and `__Host-Http-` prefixes are supported on some modern browsers to require cookies to be set via HTTP responses with `Secure` and `HttpOnly`; the `__Host-Http-` variant additionally enforces host constraints like `__Host-`. Check compatibility on target browsers and never use prefixes as the sole session-protection mechanism.

### 10.4 Negative tests for prefixes

| Cookie name | Missing/invalid attribute | Expected result on supporting browsers |
| --- | --- | --- |
| `__Secure-id` | Missing `Secure` | Rejected. |
| `__Host-id` | Has `Domain` | Rejected. |
| `__Host-id` | `Path` other than `/` | Rejected. |
| `__Host-id` | Missing `Secure` | Rejected. |
| `__Host-Http-id` | Missing `HttpOnly` | Rejected. |

When a browser does not support a newer prefix, tests may behave differently. Record browser/version and inspect the actual cookie store.

## 11. Testing Expires, Max-Age, and cookie deletion

Cookies can be session cookies or persistent cookies. `Max-Age` and `Expires` control lifetime:

```http
Set-Cookie: short-lived=abc; Max-Age=300; Path=/; Secure; HttpOnly
Set-Cookie: expires-cookie=def; Expires=Thu, 21 Oct 2027 07:28:00 GMT; Path=/; Secure
```

If both `Max-Age` and `Expires` appear, `Max-Age` takes precedence in modern cookie processing.

### 11.1 Testing Max-Age

1. Set a cookie with `Max-Age=5`.
2. Confirm the cookie appears in Application → Cookies.
3. Send a request immediately and confirm the cookie is sent.
4. Wait past the expiry period in a controlled test.
5. Confirm the cookie is no longer sent.

Do not rely solely on short sleep intervals if browser schedulers or test runners are unstable. You can test zero/negative `Max-Age` values to confirm immediate deletion.

### 11.2 Testing Expires

Set a cookie with a past expiration date and confirm the browser does not store it or deletes the matching cookie. Check HTTP-date formatting and clock skew between server and client.

### 11.3 Testing cookie deletion

Deletion responses typically set the same name and scope as the original cookie with `Max-Age=0` or a past `Expires`:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

If the old cookie had a specific `Domain` or `Path`, the deletion response must match that scope. A cookie cannot be deleted merely by sending the same name with a different `Path`/`Domain`.

### 11.4 Session cookies do not necessarily vanish when closing the browser

Browser session restore features can restore tabs and session cookies depending on configuration. Do not use closing/reopening the browser as a precise expiry test. When logout/revocation is required, the server must invalidate the session/token.

## 12. Cookie collisions and duplicate names

Browsers can store multiple cookies with the same name but different `Domain` or `Path`. When sending requests, multiple name/value pairs may appear in the `Cookie` header. Servers/frameworks must parse according to deterministic rules rather than relying on ambiguous ordering to pick a session.

### 12.1 Testing duplicate names

1. Set cookie `id` at `Path=/`.
2. Set a second cookie `id` at `Path=/admin`.
3. Send a request to `/admin`.
4. Observe that the request can contain both `id` pairs.
5. Verify the server does not select the wrong cookie due to parser differences between a proxy and the application.

### 12.2 Never use duplicate cookie names for credentials

Avoid setting session cookies with the same name across multiple paths/domains. Use the `__Host-` prefix for host-only session cookies where appropriate. Backends should reject or deterministically handle requests containing duplicate cookie names instead of arbitrarily picking the first or last value.

### 12.3 Cookie deletion must verify scope

After logout, search for cookies of the same name across all domains/paths/partitions. A cookie may still exist under another scope and continue being sent on some requests.

## 13. Testing third-party cookies and partitioned cookies

Third-party cookies are cookies used in contexts where the site setting the cookie differs from the top-level site open in the tab, such as an identity provider iframe or third-party widget. Browser privacy policies may block, restrict, or partition these cookies.

Do not assume `SameSite=None; Secure` guarantees third-party cookies work in every browser. Cookies may be blocked by tracking prevention, user settings, enterprise policies, or private browsing modes.

### 13.1 Testing third-party context

1. Open top-level site A.
2. Embed an iframe from site B hosting set/echo cookie endpoints.
3. Inspect `Set-Cookie` and the cookie store.
4. Send a subsequent request inside the iframe and observe the `Cookie` header at server B.
5. Repeat with third-party cookie blocking toggled on/off.
6. Record browser/version and privacy settings.

Test top-level navigation to B separately from an iframe of B. Cookies may be handled differently by context; do not infer iframe results from navigation results.

### 13.2 Partitioned cookies (CHIPS)

Partitioned cookies allow a cookie to be stored per top-level site partition, enabling an embedded service to maintain isolated state per embedding site without sharing a global third-party cookie.

Example:

```http
Set-Cookie: __Host-widget-id=opaque; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Checks:

- The same widget embedded from top-level sites A and B.
- The cookie in partition A is not automatically used in partition B.
- The widget continues working when the browser enables third-party cookie restrictions, if the browser supports CHIPS.
- The cookie carries `Secure` and policy-compliant prefix attributes.

Partitioning does not replace authorization or CSRF defenses. Behavior and support may vary across browsers/versions; test on target browsers and inspect the Partition Key column/details in DevTools if available.

## 14. Distinguishing cookies, CORS, and Fetch credentials

Three mechanisms are frequently confused:

- Cookie rules decide whether the browser attaches cookies to a request.
- Fetch credentials mode decides whether `fetch` uses credentials under the permitted mode.
- CORS decides whether JavaScript in the calling origin may read the response.

With `fetch`:

| Request | `credentials` mode | General cookie behavior |
| --- | --- | --- |
| Same-origin fetch | `same-origin` (default) | Sends matching same-origin credentials. |
| Cross-origin fetch | `same-origin` | Does not send cross-origin credentials. |
| Cross-origin fetch | `include` | May send cookies if cookie policy/`SameSite`/privacy allow. |

Example:

```javascript
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
```

`credentials: "include"` does not override `SameSite` or third-party cookie blocking. It also does not automatically grant permission to read the response; the server still needs an appropriate CORS policy.

### 14.1 Credentialed CORS responses

With frontend `https://app.example.test` calling a cross-origin API:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use wildcard `Access-Control-Allow-Origin: *` for credentialed responses. The server must allowlist the exact origin.

### 14.2 JavaScript cannot read the Set-Cookie response header

`Set-Cookie` is a forbidden response-header name in Fetch. JavaScript cannot read this header via `response.headers.get("Set-Cookie")`, even if the server adds `Set-Cookie` to `Access-Control-Expose-Headers`. Use DevTools, a server-side test endpoint, or Playwright automation APIs to inspect headers; do not write frontend tests relying on reading `Set-Cookie` via `fetch`.

### 14.3 Testing requests sent while responses are unreadable

A simple request or form navigation can reach the server while the browser blocks JavaScript from reading the response due to CORS. When testing, inspect Network/server-side request logs rather than looking only at Promise rejections in Console.

### 14.4 CORS preflight

Custom headers such as `X-CSRF-Token` or certain `Content-Type` values can trigger an `OPTIONS` preflight. Check:

- The `OPTIONS` response allows the right origin/method/headers.
- Whether the actual request is sent after preflight.
- Whether the actual response includes required CORS headers.
- Cookies are sent only if credentials mode and cookie policy permit.

## 15. Testing CSRF with cookies

Browsers automatically attach cookies on matching requests, so the server cannot treat the presence of a session cookie as proof the request originated from trusted UI.

### 15.1 Testing cross-site forms

In a lab environment with two sites under your control:

1. Log in to app A and receive a session cookie.
2. Open page B.
3. From B, submit a form `POST` to a state-changing endpoint on A.
4. Observe whether the cookie is sent per `SameSite` policy.
5. Confirm the server rejects requests lacking CSRF tokens/`Origin` validation per policy.

Never test against third-party production accounts or websites.

### 15.2 Testing methods and content types

Verify state-changing endpoints do not accept `GET`. Test `form-urlencoded`, `multipart/form-data`, and JSON requests separately; do not assume JSON automatically eliminates CSRF if the endpoint also accepts form-compatible requests or credentials arrive through another mechanism.

### 15.3 Testing CSRF defenses

A test suite can verify:

- Missing CSRF token → reject.
- Wrong or expired token → reject.
- Valid token bound to the right session → accept.
- `Origin` outside allowlist → reject per policy.
- Fetch Metadata indicating an unwanted cross-site request → reject per policy.
- `SameSite` cookie behaves as expected while the server still enforces CSRF defenses.

### 15.4 SameSite and subdomains

If `app.example.test` and `untrusted.example.test` share the same site, requests from an untrusted subdomain may be treated as same-site. Test this case to verify the application does not rely entirely on `SameSite` when another team or users control subdomains.

## 16. Inspecting cookies in DevTools

### 16.1 Application → Cookies

1. Open DevTools → Application.
2. Select Storage → Cookies.
3. Select the exact origin.
4. Inspect Name, Value, `Domain`, `Path`, `Expires`/`Max-Age`, Size, `HttpOnly`, `Secure`, `SameSite`, and Partition Key if displayed by the browser.
5. Confirm cookies do not have broader scope than needed.

Do not capture or share screenshots containing real cookie values. Mask values and any tokens before saving evidence.

### 16.2 Network → Set-Cookie responses

1. Select the login/refresh/logout request.
2. Open Headers → Response Headers.
3. Inspect each `Set-Cookie` line.
4. Check the Issues panel or Console if the browser reports a blocked/rejected cookie.
5. Record the blocking reason reported by the browser, redacting the cookie value.

### 16.3 Network → Cookie requests

Select a request to an authenticated endpoint and inspect Request Headers. Check which cookies were sent, which were omitted, and whether the request context is navigation, iframe, fetch, or subresource. Do not rely solely on the Application panel because the cookie store can hold cookies that do not qualify for the current request.

### 16.4 Issues panel

Browsers may warn about cookies missing `SameSite`, `SameSite=None` without `Secure`, blocked third-party cookies, or partitioning issues. Record the browser/version and full message with sensitive values stripped. Do not assume warnings match across browsers.

## 17. Testing with curl

`curl` is helpful for checking server-emitted `Set-Cookie`, cookie jars storing cookies, and which cookies subsequent requests send. However, `curl` is not a browser: it does not fully simulate `SameSite`, CORS, iframes, third-party cookie blocking, or browser partitioning.

### 17.1 Viewing Set-Cookie

```bash
curl -i https://app.example.test/test/set-session
```

Verify the response carries `Set-Cookie` with all defined attributes. Never paste real cookie values into tickets or terminal recordings.

### 17.2 Saving and sending a cookie jar

Use only synthetic cookies in staging:

```bash
curl -i -c cookiejar.txt https://app.example.test/test/set-session
curl -i -b cookiejar.txt https://app.example.test/test/echo-cookie
```

`-c` writes a cookie jar; `-b` sends the cookie jar on requests. Cookie jar files hold reusable credentials, so never commit them to Git, share them, and delete them after the lab. With `-v`, output may print the `Cookie` header; treat it as sensitive data.

### 17.3 Testing Path and Domain

Create an echo endpoint returning received cookie names or a boolean `sessionPresent`, never cookie values. Send requests to multiple paths/hosts and compare cookie jars. Reuse one cookie jar to observe host-only/`Domain`/path filtering at the HTTP client level.

### 17.4 Limitations of curl

`curl` does not enforce full `SameSite` and browser privacy rules. `curl` successfully sending a cookie does not prove a browser will send it inside an iframe or cross-site fetch. Use browser automation to test `SameSite`, CORS, and third-party behavior.

## 18. Automating Cookie tests with Playwright

Playwright runs real browsers, making it suitable for testing the cookie store and request behavior. The examples below assume staging provides safe test endpoints:

- `/test/set-session`: sets a session cookie per policy.
- `/test/echo-session`: returns JSON containing only `sessionPresent: true/false`.
- `/test/logout`: revokes the session and deletes the cookie.

Never leave test endpoints publicly exposed in production.

### 18.1 Testing attributes and HttpOnly

```javascript
import { test, expect } from "@playwright/test";

const appOrigin = process.env.APP_ORIGIN;

test("session cookie has required attributes", async ({ page, context }) => {
  if (!appOrigin) throw new Error("APP_ORIGIN is required");

  const response = await page.goto(appOrigin + "/test/set-session");

  const cookies = await context.cookies(appOrigin);
  const session = cookies.find((cookie) => cookie.name === "__Host-session");

  expect(session).toBeTruthy();
  if (!session) throw new Error("Session cookie was not stored");
  expect(session.secure).toBe(true);
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe("Lax");
  expect(session.path).toBe("/");

  const setCookieHeaders = (await response?.headersArray() ?? [])
    .filter((header) => header.name.toLowerCase() === "set-cookie")
    .map((header) => header.value);
  expect(setCookieHeaders).toHaveLength(1);
  const sessionHeader = setCookieHeaders[0];
  if (!sessionHeader) throw new Error("Set-Cookie header was not returned");
  expect(sessionHeader).not.toMatch(/;\s*Domain=/i);
  expect(sessionHeader).toMatch(/;\s*Secure(?:;|$)/i);
  expect(sessionHeader).toMatch(/;\s*HttpOnly(?:;|$)/i);
  expect(sessionHeader).toMatch(/;\s*SameSite=Lax(?:;|$)/i);

  const visibleCookies = await page.evaluate(() => document.cookie);
  expect(visibleCookies).not.toContain("__Host-session");
});
```

For host-only cookies, Playwright may represent `domain` as the current host without a leading dot; check host/domain per the actual API of the version in use. Key evidence is the absence of a `Domain` attribute in the response and the browser not sending the cookie to subdomains.

### 18.2 Confirming the browser sends cookies JavaScript cannot read

```javascript
test("HttpOnly session is sent to the server", async ({ page }) => {
  if (!appOrigin) throw new Error("APP_ORIGIN is required");

  await page.goto(appOrigin + "/test/set-session");

  const result = await page.evaluate(async () => {
    const response = await fetch("/test/echo-session", {
      credentials: "same-origin"
    });
    return response.json();
  });

  expect(result.sessionPresent).toBe(true);
});
```

JavaScript receives only a boolean returned by the server; it reads neither the `Cookie` header nor the `HttpOnly` value.

### 18.3 Testing logout

```javascript
test("logout revokes and removes session cookie", async ({ page, context }) => {
  if (!appOrigin) throw new Error("APP_ORIGIN is required");

  await page.goto(appOrigin + "/test/set-session");
  await page.goto(appOrigin + "/test/logout");

  const cookies = await context.cookies(appOrigin);
  expect(cookies.some((cookie) => cookie.name === "__Host-session")).toBe(false);

  const result = await page.evaluate(async () => {
    const response = await fetch("/test/echo-session");
    return response.json();
  });
  expect(result.sessionPresent).toBe(false);
});
```

Logout tests must verify both that the cookie was removed and that the server-side session was revoked. If only the browser cookie is cleared while the session remains valid, logout is incomplete.

### 18.4 Testing SameSite with two sites

Set `APP_ORIGIN` and `OTHER_SITE_ORIGIN` to two team-controlled staging sites. The other-site page has a top-level link to the app's `/test/echo-session` endpoint. Use Playwright to click the link and confirm the server receives the cookie per `Lax`/`Strict` policy. Test iframes and form POSTs separately; do not use one top-level GET test to conclude for all contexts.

### 18.5 Notes on using storageState

Playwright `storageState` can contain cookies and local storage credentials. Treat this file as a secret:

- Use low-privilege test accounts.
- Never commit storage state to the repository.
- Store files in a gitignored test directory.
- Keep lifetime short and delete after tests.
- Never attach traces/HARs containing real cookies to bug reports.

## 19. Test endpoints and environment

Cookie testing needs an environment with clear origins and sites. A minimal staging suite might include:

| Endpoint | Behavior |
| --- | --- |
| `/test/set-session` | Issues host-only `__Host-session` cookie. |
| `/test/set-lax` | Issues `SameSite=Lax` cookie. |
| `/test/set-strict` | Issues `SameSite=Strict` cookie. |
| `/test/set-none` | Issues `SameSite=None; Secure` cookie. |
| `/test/echo-session` | Returns boolean indicating cookie presence, without values. |
| `/test/echo-path` | Returns list of cookie names received per path. |
| `/test/logout` | Revokes session and expires cookie with matching scope. |

Environment requirements:

- Use HTTPS for `Secure` cookie tests; `localhost` has secure-context exceptions in some browsers, whereas HTTPS staging reflects production better.
- Two team-controlled sites for cross-site testing.
- At least two subdomains for same-site cross-origin and `Domain` scope testing.
- Synchronized server/browser clocks for expiry tests.
- Clean profiles and documented browser versions/privacy settings.
- Disable or explicitly configure extensions that may block requests/cookies.
- Never use real account data.

### 19.1 Echo endpoints must not leak cookie values

Echo endpoints should return only:

```json
{
  "sessionPresent": true,
  "cookieNames": ["__Host-session", "theme"]
}
```

Never return raw `Cookie` headers or session values. If server-side debugging is needed, log booleans or cookie names after stripping values; never save credentials into test reports.

### 19.2 Testing domain/path on subdomains

To test `Domain` cookies, use real subdomains or proper local DNS/hosts mappings. Different ports on the same host create different origins yet not necessarily different sites; do not substitute port testing for subdomain or cross-site testing.

## 20. Regression matrix for critical cookies

For session cookies, maintain a regression suite run after every framework, reverse proxy, CDN, auth flow, or browser support change:

| ID | Scenario | Expected |
| --- | --- | --- |
| C01 | Successful login | Session cookie set with `Secure`, `HttpOnly`, `Path=/`, and proper `SameSite` policy. |
| C02 | Reading `document.cookie` | `HttpOnly` session cookie does not appear. |
| C03 | Authenticated same-origin request | Browser sends session cookie; server recognizes valid session. |
| C04 | HTTP request | `Secure` session cookie is not sent over HTTP. |
| C05 | Request to another subdomain | Host-only session cookie is not sent to the subdomain. |
| C06 | Broad `Domain` cookie | Used only if architecture requires; subdomain scope verified. |
| C07 | Path mismatch | Cookie is not sent to non-matching paths. |
| C08 | `SameSite=Strict` cross-site navigation | Cookie is not sent in cross-site context. |
| C09 | `SameSite=Lax` top-level GET | Cookie is sent per `Lax` rules. |
| C10 | `SameSite=Lax` cross-site POST/iframe | Cookie is restricted per `Lax` rules. |
| C11 | `SameSite=None` without `Secure` | Browser rejects cookie. |
| C12 | `__Host-` prefix with `Domain` | Browser rejects cookie on prefix-supporting browsers. |
| C13 | Expired cookie | Cookie is no longer sent after expiry. |
| C14 | Logout | Cookie expired and server-side session revoked. |
| C15 | Duplicate cookie names | Backend handles deterministically without picking wrong session. |
| C16 | Third-party cookies blocked | UI provides fallback or reports appropriate status. |
| C17 | Partitioned cookie | Cookie isolated per top-level site partition when supported by browser. |
| C18 | Cross-origin fetch `include` | Cookie sent only when cookie policy and CORS allow. |
| C19 | CSRF request missing token | Server rejects state-changing operation. |
| C20 | Account switch | Old user's state and session are not reused. |
| C21 | Same host, different port | Cookie may still be sent; port does not form a cookie boundary. |

## 21. Diagnosing Cookie test failures

| Symptom | Causes to check |
| --- | --- |
| `Set-Cookie` appears yet cookie is not stored | Invalid attributes, `Secure` over HTTP, prefix constraints, invalid `Domain`, or browser policy. |
| Cookie stored yet not sent on request | `Domain`/`Path`/`Secure`/`SameSite` mismatch, credentials mode, partition, or privacy controls. |
| Cookie absent from `document.cookie` | Likely `HttpOnly`, different path/context, or cookie outside document origin. |
| Cookie sent in `curl` yet withheld in browser | `SameSite`, CORS/fetch credentials, third-party blocking, or partitioning. |
| Cookie sent in browser yet JS cannot read response | CORS may block response exposure even though request reached server. |
| Cookie reappears after logout | New `Set-Cookie` response, refresh flow, another tab, or service worker/app bootstrap. |
| Logout deletes cookie yet session still works | Backend failed to revoke/invalidate session or another cookie exists with same name/scope. |
| `SameSite=Lax` still sends cookie from subdomain | Both hosts may be same-site despite being cross-origin. |
| Third-party cookie works in browser A yet fails in B | Differences in tracking prevention/privacy settings and partitioned cookie support. |

### 21.1 Investigation workflow

1. Confirm URL, scheme, host, port, and top-level site.
2. Inspect `Set-Cookie` on the response creating the cookie.
3. Inspect the cookie store and browser warnings.
4. Identify request context: navigation, form, iframe, fetch, or subresource.
5. Check credentials mode and CORS response.
6. Check the request `Cookie` header in Network/server test endpoint.
7. Cross-check browser privacy settings and version.
8. Repeat in a clean profile to rule out extensions/cache/stale cookies.

## 22. Cookie test review checklist

- [ ] Recorded browser/version, profile, and privacy settings.
- [ ] Verified `Set-Cookie` for every sensitive cookie.
- [ ] Session cookies use `Secure` and `HttpOnly`.
- [ ] `SameSite` is declared explicitly per business flow.
- [ ] Host-only is preferred when sharing cookies across subdomains is unnecessary.
- [ ] `Domain` is not overly broad; `Path` is not treated as a security boundary.
- [ ] `__Host-`/`__Secure-` prefixes tested with both positive and negative cases.
- [ ] Expiry, `Max-Age` precedence, and logout deletion tested.
- [ ] Same-name cookies with different scopes do not cause parser ambiguity.
- [ ] Same-origin, same-site, and cross-site tested separately.
- [ ] Third-party cookie blocking and partitioned cookies tested on target browsers.
- [ ] CORS credentials tested independently from cookie inclusion.
- [ ] CSRF defenses tested using cross-site forms/requests.
- [ ] Echo endpoints return only booleans/cookie names, never values.
- [ ] Playwright `storageState`, HAR, traces, and screenshots do not expose credentials.
- [ ] Logout revokes server-side session/token and deletes cookies with matching scope.

## 23. Self-check questions

1. Which header does the browser use to create a cookie, and which header does it send back?
2. How does a host-only cookie differ from a `Domain` cookie?
3. Why is `Path` not a strong security boundary?
4. Which two distinct risks do `Secure` and `HttpOnly` address?
5. Why does `HttpOnly` not stop all XSS actions?
6. In which components does same-origin differ from same-site?
7. How does `SameSite=Lax` handle top-level `GET` differently from cross-site `POST`?
8. Why does `SameSite=None` require `Secure` and why can it still be blocked by browsers?
9. Which attributes does the `__Host-` prefix require?
10. What precedence applies between `Max-Age` and `Expires`?
11. Why must logout revoke the session server-side?
12. Can cookies share the same name with different `Path`/`Domain`?
13. Does CORS govern sending cookies or reading responses?
14. Which use case do partitioned cookies address?
15. Why is `curl` insufficient to conclude on `SameSite` behavior?

## 24. Summary

Cookie testing must inspect `Set-Cookie` responses, the cookie store, and real requests. `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, expiry, prefixes, and partitioning govern how browsers store and send cookies. A host-only session cookie with `Secure`, `HttpOnly`, `Path=/`, and an explicitly chosen `SameSite` is typically a strong starting point; the `__Host-` prefix helps browsers reject invalid scope configurations.

Same-origin, same-site, and cross-site are distinct concepts. A request can be cross-origin yet same-site; `SameSite` therefore does not replace CORS or CSRF defenses. Fetch credentials mode, CORS response policy, and browser privacy controls affect different parts of a request. Third-party cookies can be blocked or partitioned even when `SameSite=None; Secure` is declared.

DevTools reveals the cookie store and headers the browser actually sends; `curl` helps inspect servers and cookie jars; Playwright helps automate browser flows. Logout tests must verify both cookie removal and server-side session revocation. Use test accounts, echo endpoints returning no cookie values, and protect `storageState`/HAR/traces as credentials. A regression suite with clear expected results catches cookie behavior changes early whenever applications, infrastructure, or browsers update.

## 25. References

- [MDN: HTTP cookies](https://developer.mozilla.org/docs/Web/HTTP/Cookies)
- [MDN: Set-Cookie header](https://developer.mozilla.org/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN: SameSite cookies](https://developer.mozilla.org/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value)
- [MDN: Document.cookie](https://developer.mozilla.org/docs/Web/API/Document/cookie)
- [MDN: Fetch credentials](https://developer.mozilla.org/docs/Web/API/Request/credentials)
- [Chrome: CHIPS (Cookies Having Independent Partitioned State)](https://developers.google.com/privacy-sandbox/3pcd/chips)
- [Playwright: BrowserContext cookies](https://playwright.dev/docs/api/class-browsercontext#browser-context-cookies)
- [Playwright: Authentication and storage state](https://playwright.dev/docs/auth)
- [OWASP: Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
