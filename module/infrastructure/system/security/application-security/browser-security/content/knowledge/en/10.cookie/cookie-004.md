# Cookie Path Attribute

The **Path** attribute of a cookie specifies the URL paths for which the browser may attach the cookie to requests sent to a matching host. For example, a cookie with `Path=/app` is typically sent to `/app`, `/app/profile`, and `/app/orders`, but not to `/application` or `/admin`.

Path helps limit cookie-sending scope by path, reducing transmission of cookies to endpoints that do not need them. However, **Path is not a security boundary for isolating applications on the same origin**. Applications sharing the same scheme, host, and port still belong to the same origin; same-origin code can interact under SOP, and the server can set cookies for other paths. To isolate applications with different trust levels, separate origins/hosts and server-side access controls are required.

This lesson belongs to the **Cookie** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It analyzes boundaries between the browser, origin, cookie, and web application, relating Path to Domain, Secure, HttpOnly, SameSite, SOP, CORS, and CSRF/XSS defenses.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how Path controls browser cookie transmission based on URL path.
2. Apply **path-match** rules and determine whether a cookie is sent for a specific request.
3. Compute **default-path** when the server omits Path or specifies an invalid value.
4. Distinguish Path from Domain, host-only cookies, Secure, HttpOnly, and SameSite.
5. Explain why Path is not a security boundary between same-origin applications.
6. Handle duplicate-name cookies across multiple Paths and delete cookies with matching scope.
7. Use Node.js and DevTools to observe cookies sent across different paths.

## 2. What does Path do in the cookie model?

The server creates a cookie via the **Set-Cookie** response header. The browser stores the cookie along with attributes such as host/domain, path, lifetime, and security policies. When sending an HTTP request, the browser automatically decides which cookies match the URL and request context.

Example:

```http
Set-Cookie: app_session=opaque-value; Path=/app; Secure; HttpOnly; SameSite=Lax
```

The cookie above has:

- Name: `app_session`.
- Value: `opaque-value` (illustrative example; real sessions must be unpredictable and managed server-side).
- Path: `/app`.
- Secure: sent only over secure connections per browser rules.
- HttpOnly: JavaScript cannot directly read the cookie using `document.cookie`.
- SameSite=Lax: applies cookie-sending rules based on site context.

When a request goes to a URL whose path matches `/app`, the browser can attach the cookie if all other conditions are also satisfied. Requests to non-matching paths will not receive this cookie.

### Path is only one of several conditions for sending a cookie

| Attribute | Used by the browser to decide | Example |
| --- | --- | --- |
| **Domain / host-only** | Which hosts can receive the cookie | A host-only cookie for `api.example.com` is not sent to `app.example.com` |
| **Path** | Which request paths match the cookie | `Path=/app` matches `/app/orders` |
| **Secure** | Whether the connection satisfies secure requirements | Secure cookies are sent only over HTTPS, with localhost development exceptions per browser rules |
| **HttpOnly** | Whether scripts can access the cookie via APIs like `document.cookie` | HttpOnly prevents direct JavaScript reading |
| **SameSite** | Whether the request context satisfies same-site/cross-site rules | Lax, Strict, None |
| **Expires / Max-Age** | Whether the cookie is still valid or expired | `Max-Age=3600` lasts at most roughly one hour |

Attributes work together. `Path=/app` does not force the browser to send a cookie if the host does not match, the cookie has expired, the request lacks appropriate credentials, or SameSite/third-party cookie policies disallow it.

## 3. Path-matching rules

The browser compares **cookie-path** against **request-path** using path-matching rules. A cookie Path matches a request path when one of the following three conditions holds:

1. The cookie path and request path are identical.
2. The cookie path is a prefix of the request path and the cookie path ends with a forward slash `/`.
3. The cookie path is a prefix of the request path and the character immediately following the prefix in the request path is `/`.

Example cookie with `Path=/app`:

| Request path | Matches? | Reason |
| --- | :---: | --- |
| `/app` | Yes | Exact match |
| `/app/` | Yes | Character immediately after `/app` is `/` |
| `/app/profile` | Yes | `/app` is a prefix, next character is `/` |
| `/app/orders/42` | Yes | Located under the `/app` branch |
| `/application` | No | Next character is `l`, not `/` |
| `/app-old` | No | Next character is `-` |
| `/APP/profile` | No | Path matching is case-sensitive |
| `/admin` | No | Lacks the `/app` prefix |

### 3.1. A trailing slash is significant

The following two cookie Paths are not completely identical:

```http
Set-Cookie: a=1; Path=/app
Set-Cookie: b=1; Path=/app/
```

- `Path=/app` matches both the `/app` request path and subpaths like `/app/profile`.
- `Path=/app/` matches `/app/` and subpaths, but does not match the exact `/app` path.
- Neither matches `/application`.

A consistent path convention should be chosen for the application, especially when routes may or may not have a trailing slash.

### 3.2. Query strings and fragments do not determine Path

Path matching evaluates **the path of the request URL**, not the query string or fragment:

| URL | Request path | Cookie `Path=/app` |
| --- | --- | :---: |
| `https://example.com/app?tab=orders` | `/app` | Yes |
| `https://example.com/app/orders?id=42` | `/app/orders` | Yes |
| `https://example.com/admin?next=/app` | `/admin` | No |
| `https://example.com/app#profile` | `/app` | Yes |

The fragment (the part after `#`) is not sent in HTTP requests. The string `/app` inside a query or fragment does not make a request to `/admin` a matching path.

### 3.3. Path does not depend on HTTP method

If the URL path matches, Path does not distinguish between GET, POST, PATCH, or DELETE. The browser still checks other conditions, but there is no per-method Path attribute.

For example, a cookie with `Path=/api` can be sent to all of:

```text
GET    /api/profile
POST   /api/orders
PATCH  /api/profile
DELETE /api/sessions/current
```

If an application wants cookies to appear only for specific actions or APIs, appropriate host/endpoint/session design and server-side permission checks are needed; Path does not replace authorization.

## 4. Default Path: when Path is omitted

If a Set-Cookie response omits Path, or has an empty Path value or one not starting with `/`, the browser uses a **default-path** derived from the request path that received the cookie.

General rules:

1. If the request path is empty or does not start with `/`, the default path is `/`.
2. If the request path contains only a single `/`, the default path is `/`.
3. If the last `/` is the first character of the request path, the default path is `/`.
4. Otherwise, the default path is the substring from the start of the request path up to right before the last `/`.

Examples:

| URL generating Set-Cookie response | Request path | Default Path |
| --- | --- | --- |
| `https://example.com/` | `/` | `/` |
| `https://example.com/login` | `/login` | `/` |
| `https://example.com/app/login` | `/app/login` | `/app` |
| `https://example.com/app/orders/new` | `/app/orders/new` | `/app/orders` |
| `https://example.com/app/` | `/app/` | `/app` |

Example response from `/app/login`:

```http
HTTP/1.1 200 OK
Set-Cookie: login_hint=1; HttpOnly; SameSite=Lax
```

The cookie will have a default Path of `/app`, not always `/` by default. If you want an explicit scope, declare Path explicitly.

### Invalid Path values

If the Path value is empty or does not begin with `/`, the browser ignores that value and falls back to default-path:

```http
Set-Cookie: example=1; Path=app
```

Here `Path=app` is not a valid path per cookie rules; the browser does not automatically interpret it as `/app`. Write:

```http
Set-Cookie: example=1; Path=/app
```

## 5. How does the browser send Path cookies in requests?

Suppose the server has set:

```http
Set-Cookie: app_session=abc123; Path=/app; HttpOnly; SameSite=Lax
```

When the browser sends a request to `/app/orders`, the request can contain:

```http
GET /app/orders HTTP/1.1
Host: example.com
Cookie: app_session=abc123
```

When requesting `/admin`, this cookie is not attached:

```http
GET /admin HTTP/1.1
Host: example.com
```

**Path is not sent back in the Cookie request header.** The server receives only cookie name/value pairs; it cannot look at the Cookie header and know which Path or Domain each cookie was created with. The Path attribute is used by the browser to filter cookies before sending.

Browsers apply path matching to same-host resource requests, not only main page navigations. For instance, fetch, image, script, or stylesheet requests to a URL with a matching path can receive cookies if credentials and other policies allow.

### Path and fetch credentials

For the Fetch API, the credentials mode decides whether the browser includes matching credentials in a request; Path continues to act as a cookie-filtering condition:

```js
// If cookie Path=/app, this request can receive the cookie.
await fetch('/app/profile');

// Same origin but path does not match; the Path=/app cookie is not sent.
await fetch('/admin/profile');
```

Both requests are same-origin. Path does not replace SOP, CORS, or SameSite; it affects only which cookies are attached to each URL.

## 6. Path differs from Domain, host-only, and origin

Cookies are not partitioned identically to origin-based Web APIs. In particular, cookies **are not separated by port**.

| URL component / boundary | Affects cookies? | Explanation |
| --- | :---: | --- |
| Host | Yes | Host-only cookies are sent only to the host that created them |
| Domain attribute | Yes | Can expand cookies to matching subdomains |
| Path | Yes | Filters by request path |
| Port | No | Two ports on the same hostname can receive the same cookie if other conditions match |
| Scheme | Conditionally | Secure cookies are sent only over secure connections per browser rules |
| Origin | Not a direct cookie attribute | Origin consists of scheme/host/port; cookie scope is not equivalent to origin |
| Site | Yes via SameSite | Cookie policy classifies requests by site context |

Example:

```http
Set-Cookie: session=abc; Path=/app; HttpOnly; SameSite=Lax
```

Without Domain, the cookie is host-only. It can be sent to matching request paths on the same hostname regardless of which port the request uses. If the server wants to restrict by subdomain, Domain/host-only must be understood; Path cannot substitute.

### Path=/ does not mean the cookie is sent to every website

`Path=/` simply means the cookie matches every path **on the matching host/domain**. It does not extend the cookie to arbitrary domains. Domain, Secure, SameSite, lifetime, and credentials are still evaluated.

## 7. Path is not a security boundary

Path is useful for reducing cookie transmission to routes that do not need it, but it should not be used to isolate two applications with different trust levels on the same origin.

### 7.1. SOP does not treat Path as an origin

Two URLs:

```text
https://example.com/app/
https://example.com/admin/
```

share the same scheme, host, and port, so they are **same-origin**. JavaScript running in `/app/` and `/admin/` is not isolated by SOP merely because their paths differ. Same-origin mechanisms for the DOM and storage do not create new boundaries based on Path.

### 7.2. Same-origin scripts can interact with cookies on other Paths

Path is not a security mechanism because applications on the same host can set cookies for other paths via `Set-Cookie` responses or non-HttpOnly scripts. A same-origin page can also create an iframe pointing to a URL whose path matches the cookie and then interact with that document under same-origin privileges; Path does not prevent reading data across same-origin document boundaries.

For example, if `/app/` and `/admin/` are same-origin, do not assume a `Path=/admin` cookie is secret from malicious JavaScript running in `/app/`. If the cookie is HttpOnly, JavaScript cannot read its value directly, yet it can still send requests within the session permitted by the browser; the server must enforce authorization.

### 7.3. Path does not replace endpoint authorization

A server should not authorize an action merely because a request contains a cookie with a specific Path. A cookie proves the browser sent a session value; the server needs to authenticate the session, verify the user's permissions for the route and resource, and check CSRF where appropriate.

If strong isolation is needed between user apps, admin panels, and untrusted content:

- Use separate hostnames/origins along trust boundaries.
- Use host-only cookies, avoiding broad Domain cookies if unnecessary.
- Maintain separate sessions and server-side authentication/authorization.
- Configure CSP, `frame-ancestors`, Trusted Types, and security headers per application.
- Do not serve arbitrary user-uploaded HTML/JavaScript from an origin holding sensitive sessions.

## 8. Duplicate-name cookies across multiple Paths

Browsers can store multiple cookies with the same name if their Paths differ (or their Domains differ). For example:

```http
Set-Cookie: session=app-value; Path=/app; HttpOnly
Set-Cookie: session=root-value; Path=/; HttpOnly
```

When requesting `/app/profile`, both cookies can match. The request header may contain:

```http
Cookie: session=app-value; session=root-value
```

**The Cookie request header does not carry the Path attribute**, so the server cannot directly tell which value came from `/app` or `/`. User agents typically sort cookies with longer Paths first, but the server should not rely on this ordering to determine identity or access rights.

Risks:

- Frameworks or middleware may pick the first cookie, the last cookie, or reject duplicate names differently.
- Reverse proxies and backends may parse headers differently, causing session mismatches or cookie tossing.
- Changing a cookie's Path during a deployment can leave old and new cookies coexisting.

**Recommendation:** use a unique cookie name per purpose and host, avoiding the same name across multiple Paths/Domains. If scope must change, actively delete the old cookie with its exact Path/Domain, test your parser, and rotate sessions when needed.

## 9. Deleting cookies must match Path and Domain

To delete a cookie, the server resends a cookie with the same name and an expired lifetime. Path and Domain must match the scope of the cookie being deleted.

Original cookie:

```http
Set-Cookie: app_session=abc123; Path=/app; HttpOnly; SameSite=Lax
```

Deleting with matching scope:

```http
Set-Cookie: app_session=; Path=/app; Max-Age=0; HttpOnly; SameSite=Lax
```

If the server only sends:

```http
Set-Cookie: app_session=; Max-Age=0
```

then the browser computes default-path from the response URL. If default-path is not `/app`, the original cookie may remain. Similarly, if the original cookie had a Domain attribute, the deletion command must match that Domain; host-only cookies must be handled with host-only scope.

On logout, accurately identify the cookie name, host/domain, Path, and related attributes; send deletion commands with matching scope and revoke the session on the server. Deleting cookies in the browser **does not replace** invalidating sessions/tokens on the server side.

## 10. Combining Path with other security attributes

### 10.1. Host-wide session cookie

A commonly used configuration for sensitive sessions:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix enforces requirements in supporting browsers: the cookie must have `Secure`, `Path=/`, and no `Domain`. This creates a host-only cookie, reducing the risk of the cookie being widened to subdomains, and is suitable when the session is needed across multiple routes on the same host.

If an application is mounted under `/portal` and wants Path restricted to `/portal`, the `__Host-` prefix cannot be used because that prefix requires `Path=/`.

### 10.2. Narrower Path for non-sensitive cookies

Example of a UI preference cookie used only within the app area:

```http
Set-Cookie: app_theme=dark; Path=/app; SameSite=Lax
```

A narrow Path prevents the browser from sending the cookie to `/public` or `/admin` if the path does not match. However, if the cookie contains sensitive data or access credentials, corresponding protections are required; Path does not make a cookie confidential.

### 10.3. HttpOnly and XSS

`HttpOnly` prevents JavaScript from reading the cookie directly via `document.cookie`, yet the browser still sends the cookie in requests matching Path and other conditions. If XSS executes within the application, malicious scripts can call APIs within the same session and read data permitted by the application.

Therefore, XSS defense still requires:

- Avoiding passing untrusted data into `innerHTML`; use `textContent` when only displaying text.
- Context-aware output encoding and HTML sanitization when truly necessary.
- Appropriate CSP configuration, preferring nonces/hashes over allowing arbitrary inline scripts.
- Considering Trusted Types to restrict certain dangerous DOM sinks in supporting browsers.

### 10.4. SameSite and CSRF

`SameSite` classifies site context; Path classifies only the path. A cookie with `SameSite=Lax; Path=/app` requires both conditions to match: the request shares the path and the site context is allowed to send it. Path cannot replace CSRF tokens or Origin/Fetch Metadata checks for sensitive endpoints.

`GET` should not be used to change state. For requests relying on cookie sessions, the server needs to verify CSRF tokens or an equivalent mechanism, plus authenticate and authorize.

## 11. Practice: observing cookie Path across URLs

This exercise uses **Node.js 18 or newer** with no external packages required. It runs on a single host and a single port to focus on Path.

The URLs to be compared:

```text
http://localhost:3000/app/check
http://localhost:3000/app/sub/check
http://localhost:3000/application/check
http://localhost:3000/admin/check
```

### 11.1. Create the server

Create `path-demo.mjs` in a dedicated practice directory:

```js
import { createServer } from 'node:http';

const html = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Cookie Path demo</title></head>
<body>
  <h1>Cookie Path matching</h1>
  <button id="set">Set Path=/app cookie</button>
  <button id="set-default">Set cookie without Path at /app</button>
  <button id="checks">Check 4 paths</button>
  <button id="clear">Clear demo cookies</button>
  <pre id="result"></pre>
  <script>
    const output = document.querySelector('#result');
    const log = value => output.textContent += value + '\\n';

    document.querySelector('#set').onclick = async () => {
      const response = await fetch('/app/set');
      log(await response.text());
    };
    document.querySelector('#set-default').onclick = async () => {
      const response = await fetch('/app/set-default');
      log(await response.text());
    };
    document.querySelector('#checks').onclick = async () => {
      for (const path of [
        '/app/check',
        '/app/sub/check',
        '/application/check',
        '/admin/check',
      ]) {
        const response = await fetch(path, { cache: 'no-store' });
        log(path + ': ' + JSON.stringify(await response.json()));
      }
    };
    document.querySelector('#clear').onclick = async () => {
      const response = await fetch('/app/clear');
      log(await response.text());
    };
  </script>
</body>
</html>`;

function hasCookie(req, name, value) {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return new RegExp('(?:^|;\\s*)' + escaped + '=' + value + '(?:;|$)')
    .test(req.headers.cookie || '');
}

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const path = url.pathname;

  if (path === '/demo') {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(html);
    return;
  }

  if (path === '/app/set') {
    res.setHeader('Set-Cookie',
      'path_demo=scope-app; Path=/app; HttpOnly; SameSite=Lax; Max-Age=3600');
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Set path_demo with Path=/app');
    return;
  }

  if (path === '/app/set-default') {
    // Response URL is /app/set-default; default-path is derived as /app.
    res.setHeader('Set-Cookie',
      'default_demo=scope-default; HttpOnly; SameSite=Lax; Max-Age=3600');
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Set default_demo; default Path is /app');
    return;
  }

  if (path === '/app/clear') {
    res.setHeader('Set-Cookie', [
      'path_demo=; Path=/app; HttpOnly; SameSite=Lax; Max-Age=0',
      'default_demo=; Path=/app; HttpOnly; SameSite=Lax; Max-Age=0',
    ]);
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Cleared both demo cookies with Path=/app');
    return;
  }

  if ([
    '/app/check',
    '/app/sub/check',
    '/application/check',
    '/admin/check',
  ].includes(path)) {
    const result = {
      path,
      pathDemoPresent: hasCookie(req, 'path_demo', 'scope-app'),
      defaultDemoPresent: hasCookie(req, 'default_demo', 'scope-default'),
    };
    console.log(result);
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(JSON.stringify(result));
    return;
  }

  res.writeHead(404).end('Not found');
}).listen(3000, () => {
  console.log('Open http://localhost:3000/demo');
});
```

### 11.2. Run and observe

Run:

```bash
node path-demo.mjs
```

Open `http://localhost:3000/demo`, then:

1. Click **Set Path=/app cookie** and **Set cookie without Path at /app**.
2. Open **DevTools → Network**, enabling Preserve log if needed.
3. Click **Check 4 paths**.
4. Observe the JSON on the page and the logs in the terminal.

Expected results:

| Request path | `path_demo` Path=/app | `default_demo` default-path=/app |
| --- | :---: | :---: |
| `/app/check` | Yes | Yes |
| `/app/sub/check` | Yes | Yes |
| `/application/check` | No | No |
| `/admin/check` | No | No |

Because the cookies are set with HttpOnly, JavaScript cannot read them via `document.cookie`; the server is where the Cookie request header is observed. Click **Clear demo cookies** to verify deletion with the matching Path.

### 11.3. Checking default-path

The `default_demo` cookie is created from response URL `/app/set-default` and has no Path attribute. Under the default-path algorithm, the browser sets Path to `/app`. Thus, the result matches `path_demo`, which explicitly declared `Path=/app`.

Try changing the `/app/set-default` endpoint to a response endpoint at `/login` while still omitting Path. The default-path will then be `/`; the cookie will match `/admin/check` as well. This is why you should not guess that a cookie without Path always defaults to `/`.

### 11.4. Verifying Path is not an origin boundary

Open two tabs:

```text
http://localhost:3000/app/
http://localhost:3000/admin/
```

Both URLs share the same scheme, host, and port, so they are same-origin despite having different Paths. SOP does not create a separate isolation zone for `/app/` and `/admin/`. Cookie Path only filters which requests send cookies; it does not turn two routes into two independent origins.

**Environment note:** the demo uses HTTP localhost and omits Secure for simplicity. In production, session cookies require HTTPS and appropriate Secure, HttpOnly, and SameSite settings. Do not reuse demo cookie values for real data.

## 12. Path design checklist for real applications

1. **Identify host and routes:** Path only matters after determining the appropriate host/domain for the cookie.
2. **Choose an explicit Path:** declare explicitly—typically `/` for host-wide sessions or the application path if sending is needed only within one branch.
3. **Do not use Path for authorization:** endpoints must authenticate, authorize, and verify resource ownership.
4. **Do not use Path to isolate applications:** if app/admin or untrusted content have different trust levels, consider separate hosts/origins.
5. **Avoid duplicate cookie names:** use distinct names for sessions, preferences, and tokens; do not rely on Cookie header order.
6. **Delete with matching scope:** upon logout or configuration changes, send expired cookies with the same Path and Domain/host-only scope.
7. **Verify security attributes:** `Secure`, `HttpOnly`, `SameSite`, `Expires/Max-Age`, and appropriate cookie prefixes.
8. **Test redirects and reverse proxies:** cookies are filtered by the URL the browser sends; route rewrites at a proxy do not make Path a security boundary.
9. **Defend against XSS/CSRF:** HttpOnly does not prevent all actions via XSS; Path does not replace CSRF tokens or Origin checks.
10. **Inspect actual requests:** use Network and server logs to verify cookies are sent to the intended URLs.

## 13. Common misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "Path=/app only allows JavaScript in /app to read the cookie." | Path mainly controls cookie sending; it does not create an SOP boundary. Same-origin code can interact via same-origin documents. |
| "Omitting Path always gives the cookie Path=/." | Browsers compute default-path from the request path that received Set-Cookie. |
| "Path=/app matches /application." | No; the character after the prefix must satisfy path-matching rules, typically `/` or an exact path match. |
| "Path case-sensitivity does not matter." | Path matching is case-sensitive. |
| "Cookies are partitioned by port." | Cookies have no Port attribute; different ports on the same hostname can receive the same cookie if other conditions match. |
| "Path=/ restricts a cookie to one application." | `Path=/` matches all paths on the matching host/domain. |
| "HttpOnly means XSS cannot use the session." | Scripts cannot read the cookie directly, yet can still invoke actions within the session if the application permits. |
| "Deleting a cookie with the same name is enough." | Matching Path and Domain/host-only scope are required; the server-side session must also be revoked. |
| "Cookie Path determines which endpoints are permitted." | Server routing and authorization determine endpoints; Path only filters cookies sent by the browser. |

## 14. Self-assessment questions

**Question 1.** A cookie has `Path=/shop`. Will it be sent to `/shop/cart`, `/shopping`, and `/admin`?

**Suggested answer:** Yes to `/shop/cart`; no to `/shopping` because the next character is not `/`; no to `/admin`.

**Question 2.** A server returns Set-Cookie from URL `/account/login` without declaring Path. What is the default-path?

**Suggested answer:** `/account`, i.e., the portion before the last forward slash of the request path.

**Question 3.** `/app` and `/admin` share the same host, scheme, and port. Does Path prevent JavaScript in `/app` from interacting with the admin DOM under SOP?

**Suggested answer:** No. Both URLs are same-origin; Path does not create a new origin or SOP boundary.

**Question 4.** Two cookies with the same name have `Path=/` and `Path=/app`. Can the server tell which Path each came from using the Cookie request header?

**Suggested answer:** No. The Cookie request header carries only name/value pairs and does not send back Path attributes. Avoid duplicate names and do not rely on ordering.

**Question 5.** A cookie with `Path=/app` is not sent to `/admin`. Does that prove the `/admin` endpoint cannot perform actions using the user's session?

**Suggested answer:** That cannot be concluded. Another cookie or authentication mechanism may exist; the server must verify sessions and permissions itself. Path is not authorization.

**Question 6.** Why can deleting a `Path=/app` cookie with a Set-Cookie that omits Path fail?

**Suggested answer:** The browser computes default-path from the response URL; if it is not `/app`, the deletion command may target a different cookie scope. The exact Path and Domain/host-only scope must be used.

## References

- RFC 6265 — [HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265), especially the sections on cookie storage, default-path, path-match, and the Cookie header.
- MDN — [Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie), [Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).
- MDN — [Document.cookie](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie), [Cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies#cookie_prefixes).
- WHATWG — [Fetch Standard: credentials and HTTP network or cache fetch](https://fetch.spec.whatwg.org/).
- OWASP — [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
