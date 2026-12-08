# Cookie prefix: strengthening cookie boundaries and integrity

**Chapter:** Cookie security  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

A **cookie prefix** is a naming convention that places a special prefix in a cookie's name to require the browser to enforce specific conditions when the cookie is created. Prefixes such as `__Secure-` and `__Host-` enable the browser to reject cookies that do not satisfy constraints on secure connections, host scope, and path. Some newer browsers also support `__Http-` and `__Host-Http-` to require that the cookie be set via an HTTP response with the `HttpOnly` attribute.

Cookie prefixes are especially useful for login session cookies. They reduce the risk of an untrusted subdomain setting a cookie with the same name as the main application's cookie, while also making the server's intended configuration explicit. However, a prefix does not replace cookie attributes, server-side authentication/authorization, CSRF tokens, or XSS defenses.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what a cookie prefix is and when the browser checks it.
2. Distinguish the requirements of `__Secure-`, `__Host-`, `__Http-`, and `__Host-Http-`.
3. Choose the appropriate prefix for session cookies, preference cookies, and cookies that must be shared across subdomains.
4. Identify cookie tossing, cookie shadowing, and same-name cookie collisions.
5. Combine prefixes with `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and the session lifecycle.
6. Test prefix behavior on target browsers without assuming every browser supports the same set of prefixes.

## 2. How do cookie prefixes work?

Cookies are created via the HTTP response header `Set-Cookie` or JavaScript `document.cookie` (except for cookies with `HttpOnly`). The browser parses the name and attributes, applies cookie rules, and then stores the cookie if valid.

For example, the server sends:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie name starts with `__Host-`. A browser that supports this prefix checks the mandatory conditions before accepting the cookie. If `Secure` or `Path=/` is missing, or if a `Domain` attribute is present, the browser rejects the cookie instead of storing it as a normal cookie.

**Key point:** the prefix is part of the **cookie name**, while the conditions are checked based on both the name and the attributes. The server must still send the required attributes. Merely naming a cookie `__Host-session` without `Secure`/`Path=/` does not automatically create a secure cookie.

A prefix is an enforcement mechanism on the user agent side. A browser that does not support a prefix may treat that name as an ordinary cookie name and not enforce the corresponding constraints. Therefore, prefixes strengthen protection on supporting browsers, but they are not the sole condition for the server to protect a session.

### 2.1. Prefix overview table

| Prefix | Main requirements on supporting browsers | Meaning |
| --- | --- | --- |
| `__Secure-` | The cookie must be set from a secure origin and have `Secure` | Only accepts cookies created over a secure connection context |
| `__Host-` | Secure origin, `Secure`, `Path=/`, and **no `Domain`** | Host-only cookie, applied across the host's entire path |
| `__Http-` | Secure origin, `Secure`, and `HttpOnly` | Requires the cookie to be set by the server via an HTTP response, not via JS |
| `__Host-Http-` | Secure origin, `Secure`, `HttpOnly`, `Path=/`, and no `Domain` | Combines host-only constraints with the requirement to be set from an HTTP response |

The newer prefixes `__Http-` and `__Host-Http-` are not uniformly supported across all browsers. Check compatibility documentation and test on the browser versions your application supports. Prefixes are also **case-sensitive**: `__Host-session` is not the same as `__host-session`.


## 3. Analyzing each prefix

### 3.1. `__Secure-`: the cookie must be set securely

A cookie whose name begins with `__Secure-` must:

- be created from a secure origin (typically HTTPS);
- have the `Secure` attribute.

Valid example:

```http
Set-Cookie: __Secure-preference=compact; Secure; Path=/; SameSite=Lax
```

Example that does not meet the requirement:

```http
Set-Cookie: __Secure-preference=compact; Path=/; SameSite=Lax
```

Because `Secure` is missing, a browser that supports the prefix will reject the cookie. If the response is sent from an insecure context, a cookie with this prefix also fails the secure-origin requirement.

**This prefix does not require `HttpOnly` and does not require host-only.** A `__Secure-preference` cookie can still be set with `Domain=example.com` if other domain rules permit it. Therefore, `__Secure-` does not by itself prevent another subdomain from setting a same-named cookie with a broad scope.

Use `__Secure-` when you need to assert that a cookie is only created from a secure channel, but the application does not need a strict host-only constraint like `__Host-`.

### 3.2. `__Host-`: host-only constraint

`__Host-` has the following requirements:

1. The response is sent from a secure origin.
2. The cookie has `Secure`.
3. The cookie has `Path=/`.
4. The cookie **must not have a `Domain` attribute**.

Example:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie is bound to the host that set it. Because it has no `Domain`, it is a host-only cookie; `Path=/` makes it apply to every path on that host.

For example, if the response comes from `https://app.example.com`:

- The cookie is sent to matching paths on `app.example.com`.
- The cookie is not shared with `api.example.com`.
- The subdomain `evil.example.com` cannot set a `__Host-session` cookie with `Domain=example.com` on a browser that supports the prefix.
- The cookie is not scoped by port; cookies are not an isolation mechanism between applications on the same host running on different ports.

The following configurations are rejected on browsers that support `__Host-`:

```http
# Invalid: missing Secure
Set-Cookie: __Host-session=abc; Path=/; HttpOnly

# Invalid: Path is not /
Set-Cookie: __Host-session=abc; Path=/account; Secure

# Invalid: Domain is present
Set-Cookie: __Host-session=abc; Domain=example.com; Path=/; Secure

# Invalid: created over an insecure connection
# (for example, a plain HTTP response)
Set-Cookie: __Host-session=abc; Path=/; Secure
```

**Why is `Path=/` required?** This prefix defines a cookie that applies across the entire host, avoiding multiple same-named cookies with different paths that cause confusion in the application. `Path` is not a complete security boundary between applications; the host restriction is the critical constraint of `__Host-`.

### 3.3. `__Http-`: only accept cookies set by an HTTP response

On browsers that support this prefix, a cookie starting with `__Http-` must have:

- a secure origin;
- the `Secure` attribute;
- the `HttpOnly` attribute.

Example:

```http
Set-Cookie: __Http-session-proof=server-value; Secure; HttpOnly; Path=/; SameSite=Lax
```

JavaScript cannot set the `HttpOnly` attribute via `document.cookie`. Therefore, the `__Http-` prefix requires the cookie to be created through an HTTP response with a `Set-Cookie` header, rather than by a script on the page.

This prefix does not automatically require `Path=/`, nor does it forbid `Domain`. If you want a host-only, root-path cookie, use `__Host-Http-` where browsers support it, or use `__Host-` with `HttpOnly` for broader compatibility.

### 3.4. `__Host-Http-`: combining host-only and HTTP-only

This prefix combines the requirements of `__Host-` and `__Http-`:

- secure origin;
- `Secure`;
- `HttpOnly`;
- `Path=/`;
- no `Domain`.

Example:

```http
Set-Cookie: __Host-Http-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is a tightly constrained configuration for sensitive session cookies on browsers with full prefix support. However, because browser support is uneven, applications need a compatibility strategy: still send the full set of secure cookie attributes, test behavior on target browsers, and do not treat prefixes as a substitute for server-side session security.


## 4. Comparing prefixes through an example

Suppose an application is at `https://app.example.com` and there is a subdomain `https://uploads.example.com` managed by another team.

| Scenario | `__Secure-session` | `__Host-session` |
| --- | --- | --- |
| Requires `Secure` | Yes | Yes |
| Requires HTTPS/secure origin when created | Yes | Yes |
| Requires `Path=/` | No | Yes |
| Forbids the `Domain` attribute | No | Yes |
| Mandatory host-only | No | Yes |
| Requires `HttpOnly` | No | No |
| Useful for reducing cookie tossing from subdomains | Limited | Better because `Domain` is forbidden |
| Suitable as a session cookie | Possible, if configured with full attributes | Usually the stronger choice for a host-only session |

If you choose `__Secure-session` but still set `Domain=example.com`, a subdomain capable of serving HTTPS responses could try to set a same-named cookie scoped to the parent domain (if domain rules allow). This creates the risk of duplicate cookie names and ambiguous parsing. `__Host-session` prevents that broad domain configuration on supporting browsers.

An application should not share session cookies across multiple subdomains merely because they share a registrable domain. If SSO is genuinely needed, design a controlled cross-domain/cross-subdomain login mechanism with short-lived exchange tokens and an explicit callback allowlist; do not arbitrarily widen the primary session cookie.

## 5. Cookie tossing and cookie shadowing

### 5.1. What is cookie tossing?

**Cookie tossing** is a situation in which a host or subdomain can set a cookie with the same name as the main application's cookie, typically by setting a broader `Domain` attribute. If the server receives multiple cookies with the same name, the way the framework parses the header can produce unintended results.

For example, the main application sets:

```http
Set-Cookie: session=trusted-session; Domain=example.com; Path=/; Secure; HttpOnly
```

Another subdomain can attempt to set a same-named cookie:

```http
Set-Cookie: session=attacker-value; Domain=example.com; Path=/; Secure
```

Depending on how the browser stores and sends cookies, a request may carry multiple `session` pairs. The `Cookie` header does not send back `Domain`, `Path`, or the host-only flag; the server receives only names and values, so distinguishing cookies by their original scope is not straightforward. Frameworks may pick the first value, the last value, or represent them as multiple values.

### 5.2. How does `__Host-` reduce the risk?

If the main application uses:

```http
Set-Cookie: __Host-session=trusted-session; Path=/; Secure; HttpOnly; SameSite=Lax
```

then a browser supporting `__Host-` rejects attempts to create a same-named cookie with `Domain=example.com`. A subdomain cannot set a host-only cookie for the parent host; it can only create a host-only cookie for itself, which is not sent to the main application host.

This is a useful constraint for protecting session cookie integrity. However, a prefix does not protect you if an attacker controls the `app.example.com` origin itself, can modify responses from that host, or exploits the server/application to alter cookies. Combine it with DNS protection, TLS, proper reverse proxy configuration, and deployment access controls.

### 5.3. Cookie shadowing and same-name collisions by Path

Cookies with the same name but different `Path` values can both be sent in the same request if the request path matches both. `Path` is not a security boundary; do not use same-named cookies at `/` and `/admin` to represent two privilege levels. The `__Host-` prefix requires `Path=/`, which eliminates narrower path variants for that cookie name on supporting browsers.

The server should use a unique cookie name for each purpose, reject requests with ambiguous cookie formatting if the framework supports detecting them, and never rely on cookie order in the header to decide which session is trusted.

## 6. Prefixes do not replace cookie attributes

A prefix only adds a set of conditions. Real-world cookies still need the appropriate attributes:

| Attribute | Function | Security notes |
| --- | --- | --- |
| `Secure` | Only sends the cookie over a secure channel per browser rules | Required for the prefixes above; deploy HTTPS everywhere |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` | Reduces cookie theft risk via XSS; XSS can still send requests using the victim's session |
| `SameSite` | Restricts sending cookies in certain cross-site contexts | `Strict`, `Lax`, and `None` behave differently; `None` requires `Secure` |
| `Path` | Limits the URL paths to which the cookie is sent | Not a security boundary between applications |
| `Domain` | Expands the cookie to the domain and matching subdomains | Avoid unless needed; `__Host-` forbids this attribute |
| `Max-Age` / `Expires` | Controls cookie lifetime | Session timeout must still be enforced server-side |

Example host-only session cookie:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Example cookie needed in a cross-site context (only when the architecture genuinely requires it):

```http
Set-Cookie: __Secure-embed-session=opaque-id; Secure; HttpOnly; SameSite=None; Path=/
```

The second cookie may still need to account for browser policies on third-party cookies and partitioning. `SameSite=None` does not guarantee that every browser will accept third-party cookies in every context.

**Choose `SameSite` based on the business flow.** `Lax` is usually a pragmatic default for web session cookies; `Strict` can affect links coming from external websites and login flows; `None` is for explicit cross-site use cases and must have `Secure`. Never use a prefix to infer whether a cookie is same-site or cross-site.

## 7. Which prefix should you choose for each cookie type?

| Need | Recommended configuration | Reason |
| --- | --- | --- |
| Login session on a single host | `__Host-session` + `Secure; HttpOnly; SameSite=Lax; Path=/` | Host-only, prevents subdomains from widening `Domain` |
| Sensitive session on browsers supporting newer prefixes | `__Host-Http-session` with full attributes | Adds the `HttpOnly` and server-set requirement |
| Cookie requiring server-set verification without host-only | `__Http-name` + `Secure; HttpOnly` | Prevents scripts from setting cookies with this prefix on supporting browsers |
| Configuration cookie requiring `Secure` that can be shared across a domain | `__Secure-name` + `Secure` | Guarantees secure origin and `Secure` |
| Cookie that must be shared across multiple subdomains | Consider a standard `Domain` cookie with a dedicated name and smallest scope | `__Host-` is unsuitable because it forbids `Domain` |

**Default recommendation for sessions:** if you do not need to share the cookie across subdomains, prefer `__Host-session` with `Secure`, `HttpOnly`, explicit `SameSite`, and `Path=/`. If you want to use `__Host-Http-`, verify browser support and still keep the full attribute configuration.


## 8. Cookie prefixes and application defense layers

### 8.1. XSS

`HttpOnly` prevents JavaScript from reading the session cookie value directly, but XSS running within the application's origin can still make requests to the server with the cookie automatically attached. Prefixes do not eliminate XSS.

XSS defenses include context-aware output encoding, using `textContent` when displaying text, avoiding dangerous HTML sinks, using a maintained sanitizer, strict CSP, and Trusted Types on supported DOM sinks.

### 8.2. CSRF

A cookie prefix is not a CSRF token. `SameSite` helps reduce certain cross-site requests carrying cookies, but it does not stop every same-site request from an untrusted subdomain. For state-changing actions, use a CSRF token or equivalent mechanism, validate `Origin`/`Referer` per policy, use Fetch Metadata where appropriate, and enforce authentication/authorization on the server.

### 8.3. Clickjacking

Prefixes do not stop a page from being embedded in an iframe. Use CSP `frame-ancestors` or `X-Frame-Options` on responses for pages that need protection. Review login flows and sensitive action confirmations if a page can legitimately be framed.

### 8.4. Server-side session management

A cookie only carries an opaque session identifier. The server must:

- generate sufficiently random and unpredictable session IDs;
- regenerate the session ID after login or privilege changes to prevent session fixation;
- revoke the session on logout, expiration, or when risk is detected;
- verify the session and authorization on every sensitive request;
- enforce idle/absolute timeouts according to business requirements;
- never trust privilege data sent by the client;
- never log session cookie values or send them to analytics.

Cookie prefixes tighten the conditions under which browsers accept cookies; they do not turn a cookie value into a secure token if the server creates, stores, or validates sessions incorrectly.

## 9. Lab: verifying prefixes via HTTP responses

This lab uses Node.js to create a local HTTPS server. Browsers typically only accept `Secure` cookies from a secure context; localhost has certain exceptions treated as potentially trustworthy depending on the browser. For consistent verification, use local HTTPS with a dev certificate trusted by the browser. Do not use production certificates or real cookies.

### 9.1. Creating the test server

Generate a local certificate using a suitable dev tool (such as mkcert) and place the two files `localhost-key.pem` and `localhost-cert.pem` in the lab directory. Create the file `cookie-prefix-lab.mjs`:

```javascript
import https from "node:https";
import fs from "node:fs";

const key = fs.readFileSync("./localhost-key.pem");
const cert = fs.readFileSync("./localhost-cert.pem");

const page = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Cookie prefix lab</title>
<h1>Cookie prefix lab</h1>
<p>HTTPS localhost test page.</p>
<button id="show">Read non-HttpOnly cookies</button>
<pre id="result"></pre>
<script>
  document.querySelector("#show").onclick = () => {
    // HttpOnly cookies do not appear in document.cookie.
    document.querySelector("#result").textContent = document.cookie;
  };
</script>
</html>`;

https.createServer({ key, cert }, (req, res) => {
  if (req.url === "/set-valid-host") {
    res.writeHead(200, {
      "Set-Cookie": "__Host-session=host-ok; Path=/; Secure; HttpOnly; SameSite=Lax",
      "Content-Type": "text/html; charset=utf-8"
    });
    return res.end(page);
  }

  if (req.url === "/set-invalid-domain") {
    res.writeHead(200, {
      "Set-Cookie": "__Host-session=domain-bad; Domain=localhost; Path=/; Secure; HttpOnly",
      "Content-Type": "text/html; charset=utf-8"
    });
    return res.end(page);
  }

  if (req.url === "/set-invalid-path") {
    res.writeHead(200, {
      "Set-Cookie": "__Host-session=path-bad; Path=/app; Secure; HttpOnly",
      "Content-Type": "text/html; charset=utf-8"
    });
    return res.end(page);
  }

  if (req.url === "/set-secure") {
    res.writeHead(200, {
      "Set-Cookie": "__Secure-preference=compact; Secure; Path=/; SameSite=Lax",
      "Content-Type": "text/html; charset=utf-8"
    });
    return res.end(page);
  }

  if (req.url === "/echo") {
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store"
    });
    return res.end("Cookie header: " + (req.headers.cookie ?? "(none)"));
  }

  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(page);
}).listen(3443, () => {
  console.log("Open https://localhost:3443");
});
```

Run `node cookie-prefix-lab.mjs` and open `https://localhost:3443`. If the browser shows a certificate warning, configure a trusted local certificate before testing. Never bypass certificate warnings for real systems.

### 9.2. Observing each case

1. Open `/set-valid-host`. The response sets `__Host-session` with `Secure`, `HttpOnly`, `Path=/`, and no `Domain`. On browsers supporting the prefix, the cookie is stored.
2. Open `/set-invalid-domain`. The header has `Domain=localhost`, violating the `__Host-` rule; supporting browsers must reject it.
3. Open `/set-invalid-path`. `Path=/app` is invalid for `__Host-`; supporting browsers must reject it.
4. Open `/set-secure`. The `__Secure-preference` cookie is accepted over HTTPS with `Secure`.
5. In DevTools → Application/Storage → Cookies, inspect the name, Domain, Path, Secure, HttpOnly, and SameSite. `HttpOnly` cookies do not appear in `document.cookie`.
6. In Network, open each response and inspect `Set-Cookie` along with any blocked reason if provided by the browser.

To test the newer prefixes, add responses:

```http
Set-Cookie: __Http-server-only=ok; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-Http-session=ok; Secure; HttpOnly; Path=/; SameSite=Lax
```

Then try creating the corresponding names via `document.cookie` on a browser that supports the prefixes:

```javascript
document.cookie = "__Http-script=bad; Secure; Path=/";
document.cookie = "__Host-Http-script=bad; Secure; Path=/";
```

Because scripts cannot set `HttpOnly`, cookies violating the new prefix conditions must be rejected on browsers that support them. If a browser does not support `__Http-` or `__Host-Http-`, results may differ; record the exact browser version and check compatibility documentation.

### 9.3. Inspecting the Cookie header and server behavior

Open `https://localhost:3443/echo` to see which cookies are sent in the request. The `Cookie` header contains only names and values; it does not send back `Secure`, `HttpOnly`, `SameSite`, `Path`, or `Domain` attributes. Therefore, the server cannot rely on this header to deduce which prefix the browser enforced; verifying prefix constraints is the user agent's responsibility when storing cookies.

Stop the server with Ctrl+C. This lab does not authenticate users and must not be deployed publicly.


## 10. Common misconceptions

**"Starting a cookie name with `__Host-` is enough by itself."** False. It must also have a secure origin, `Secure`, `Path=/`, and no `Domain`.

**"`__Secure-` is also automatically host-only."** False. This prefix does not forbid `Domain` and does not require `Path=/`.

**"`__Host-` means the same thing as `HttpOnly`."** False. `__Host-` does not require `HttpOnly`; you must add that attribute if JavaScript should not read the session cookie.

**"JavaScript can create an `HttpOnly` cookie if the name has `__Http-`."** False. `HttpOnly` can only be set via an HTTP response; supporting browsers will reject script-set cookies that fail to meet the requirement.

**"Every browser supports all four prefixes."** False. Support for `__Secure-`/`__Host-` is wider; `__Http-`/`__Host-Http-` are newer and can vary by browser/version.

**"Cookie prefixes replace `SameSite` and CSRF tokens."** False. Prefixes control cookie acceptance conditions; `SameSite` and CSRF defenses protect different aspects.

**"`HttpOnly` stops XSS from taking actions using the session."** False. It prevents reading the cookie directly, but an XSS script can still send requests from the compromised origin.

**"The `Cookie` header tells the server which `Domain`/`Path` a cookie was set with."** False. The header only carries name/value pairs.

**"Cookie prefixes protect you even if the application itself is compromised."** False. Compromised code or servers on the host itself can still affect cookies and sessions according to the capabilities they hold.

## 11. Cookie prefix implementation checklist

Before issuing a session cookie, verify:

1. **Choose the prefix:** prefer `__Host-` when the session is only needed on one host; consider `__Host-Http-` after verifying browser support.
2. **Secure origin:** issue cookies over HTTPS and enable `Secure`.
3. **Host-only:** for `__Host-`, set `Path=/` and omit the `Domain` attribute completely.
4. **HttpOnly:** add `HttpOnly` to session cookies if JavaScript does not need to read them.
5. **SameSite:** choose `Strict`/`Lax`/`None` according to actual flows; `None` requires `Secure`.
6. **Cookie naming:** match prefix case accurately; do not create same-named cookies on different paths or domains.
7. **Session lifecycle:** rotate session IDs after login/privilege changes, and revoke on logout and server-side expiration.
8. **CSRF:** include tokens or equivalent mechanisms, and verify request origin and authorization on the server.
9. **XSS:** apply output encoding, safe DOM APIs, CSP, and Trusted Types as appropriate; remember `HttpOnly` does not block requests made by XSS.
10. **Subdomains:** inventory hosts/tenants and takeover risks; avoid broad `Domain` cookies unless mandatory.
11. **Browser support:** test target versions; do not assume newer prefixes are enforced by all browsers.
12. **DevTools:** confirm the cookie is stored, attributes are accurate, rejected cookies show reasons, and requests send cookies only to matching hosts/paths.

### Self-check questions

**Question 1.** A `__Host-session` cookie is sent with `Secure` and `Path=/`, but includes `Domain=example.com`. Is it valid?  
**Answer:** No. `__Host-` forbids the `Domain` attribute.

**Question 2.** Does `__Secure-session` require host-only?  
**Answer:** No. The prefix requires a secure origin and `Secure`, but does not forbid `Domain`.

**Question 3.** Why should a session cookie have `HttpOnly`?  
**Answer:** So JavaScript cannot read the cookie value directly via `document.cookie`; this reduces cookie theft risk but does not eliminate XSS.

**Question 4.** Does `__Host-` prevent CSRF?  
**Answer:** No. It constrains host/path and `Secure`; CSRF requires `SameSite` along with tokens/origin checks and server-side authorization.

**Question 5.** Can you tell whether a cookie has `HttpOnly` solely from the `Cookie` request header?  
**Answer:** No. Request headers do not include cookie attributes.

**Question 6.** If a browser does not support `__Host-Http-`, should you drop `Secure`/`HttpOnly` for compatibility?  
**Answer:** No. Continue sending all protective cookie attributes; the prefix is a reinforcement layer on supporting browsers, not a reason to weaken the configuration.

## 12. Key takeaways

Cookie prefixes are a constraint layer enforced by the browser when accepting cookies. `__Secure-` requires the cookie to be set from a secure origin with `Secure`. `__Host-` adds `Path=/` and forbids `Domain`, creating a host-only cookie. `__Http-` adds the `HttpOnly` requirement so the cookie must be set via an HTTP response; `__Host-Http-` combines both sets of constraints on supporting browsers.

For a session cookie on a single host, `__Host-session` with `Secure`, `HttpOnly`, and explicit `SameSite` is a strong, broadly compatible choice. Prefixes help reduce cookie tossing from subdomains and make configuration clearer, but they **do not replace** XSS defenses, CSRF protection, server-side access control, session management, or browser testing.

### References

- [MDN — Set-Cookie header and cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265).
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
