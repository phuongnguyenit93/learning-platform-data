# Cookie tossing: injecting cookies from a subdomain and corrupting application state

> **Chapter:** Cookie security  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

Cookies are commonly viewed as state sent by the server to the browser and then automatically attached by the browser to matching requests. However, a website with multiple subdomains can encounter a situation where **an untrusted subdomain sets a cookie with a broad scope**, causing the browser to send that cookie to the application's subdomain. If the cookie is set with the same name as a legitimate cookie, the server may receive multiple values under the same name without knowing which value came from which scope.

This technique is commonly called **cookie tossing** or cookie injection. It can lead to session fixation, CSRF token mismatch, overwriting security preferences, or authorization errors if the application handles duplicate cookie names inconsistently.

Key point: the `Cookie` header only carries name/value pairs. It does not include `Domain`, `Path`, `Expires`, or information indicating whether a cookie is host-only. Therefore, **the server cannot rely on the `Cookie` header to distinguish the origin of two same-named cookies**. The best defense starts with restricting cookie scope and using appropriate prefixes, then rejecting duplicate sensitive cookies on the server.

## Learning objectives

After this lesson, learners will be able to:

1. Explain how a host-only cookie differs from a cookie with a `Domain` attribute.
2. Describe how a subdomain can set a cookie for a parent domain and affect requests to a sibling subdomain.
3. Distinguish cookie tossing, cookie shadowing, and session fixation.
4. Explain why two same-named cookies can appear together in the `Cookie` header and why first/last parsers create risk.
5. Use the `__Host-` prefix for session cookies and understand the conditions browsers enforce on prefixes.
6. Design a server parser that rejects duplicated sensitive cookies, revokes sessions, and rotates session IDs after authentication.
7. Understand why `SameSite`, `HttpOnly`, and CORS do not by themselves solve cookie tossing across same-site subdomains.
8. Verify duplicate cookie parsing using Node.js and DevTools in a test environment.

## 1. Cookie scope: host-only and `Domain`

### 1.1 Host-only cookies

If the server sends `Set-Cookie` **without a `Domain` attribute**, the browser creates a host-only cookie. The cookie is sent only to the exact host that set it, subject to `Path` and other conditions.

Example response from `https://app.example.com`:

~~~http
Set-Cookie: session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This cookie is host-only for `app.example.com`. It is not automatically sent to `api.example.com` or `blog.example.com`.

This is a good choice for session cookies when only one host needs to use the login session. **Do not add `Domain` just "for convenience"** if subdomains do not genuinely need to share the cookie.

### 1.2 Cookies with `Domain`

If the server sends:

~~~http
Set-Cookie: shared_pref=dark; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

the browser may send the cookie to `example.com` and matching subdomains such as:

- `app.example.com`
- `api.example.com`
- `blog.example.com`
- `tenant.example.com`

A cookie with `Domain=example.com` is commonly called a domain cookie. A leading dot such as `Domain=.example.com` does not create a special scope in modern browsers; the leading dot is ignored.

A server cannot set a cookie for a domain that is not the current domain or a valid parent domain of the current host. Browsers also reject `Domain` values that are public suffixes, such as `com`, under public suffix protection.

### 1.3 Comparing host-only and `Domain` cookies

| Characteristic | Host-only | With `Domain` |
|---|---|---|
| How to create | Omit the `Domain` attribute | Send `Domain=example.com` |
| Hosts receiving the cookie | Only the host that set it | That host and matching subdomains |
| Shared across sibling subdomains | No | Yes |
| Risk from untrusted subdomains | Lower | Higher because a subdomain can set cookies for the parent domain |
| Suitable for an application's own session | **Preferred** | Only when the architecture genuinely requires sharing |
| Does the `Cookie` header indicate this type? | No | No |

Host-only is not a visible attribute inside the request. It is storage state the browser uses to decide whether to send a cookie. When the server receives a request, it sees only names and values.

### 1.4 `Domain` cookies are not scoped by port

Cookies are not isolated by port like origins. Two applications running on different ports of the same hostname can share cookies if `Domain`/`Path` and other conditions match.

This is an important distinction between **origin** and **cookie scope**:

- Origin considers scheme, host, and port.
- Cookie scope considers host/domain, path, `Secure`, `SameSite`, and other policies.
- Cookie `Domain` does not allow sharing across completely different domains, yet can expand to many subdomains.
- Cookie `Path` is a sending rule, not a trustworthy security boundary between applications.

## 2. What is cookie tossing?

### 2.1 Sibling subdomain scenario

Suppose an organization has:

- `https://app.example.com`: the main application, storing a session cookie named `session`.
- `https://untrusted.example.com`: a subdomain for user content or a lower-trust application.

The main application sets a host-only cookie:

~~~http
Set-Cookie: session=LEGIT_SESSION; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

However, the untrusted subdomain can return a response:

~~~http
Set-Cookie: session=ATTACKER_VALUE; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

The browser can store two cookies named `session` under different scopes: one host-only cookie for `app.example.com` and one domain cookie for `example.com`.

When the user visits `app.example.com`, both cookies may match the request and be sent in the header:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Cookie: session=ATTACKER_VALUE; session=LEGIT_SESSION
~~~

The illustrated order depends on creation time and `Path`. For cookies with the same `Path`, browser cookie sorting rules generally prioritize cookies created earlier; actual ordering must be verified on target browsers. Server applications should never rely on ordering to determine which cookie is trustworthy.

### 2.2 Why might the server choose the wrong one?

The `Cookie` header does not carry `Domain` or `Path` attributes. One middleware might take the first value:

~~~js
const session = parseCookieHeader(req.headers.cookie).session;
~~~

While another library takes the last value, or returns an array. If the proxy, authentication middleware, and controller disagree on parsing behavior, the same request can be interpreted as different sessions.

Several outcomes can occur:

- The server picks the attacker-set value instead of the legitimate session.
- Middleware validates one value while the controller uses a different value.
- Session lookup fails, logging the user out or putting the application into an inconsistent state.
- If an attacker-controlled session ID is accepted, the application may suffer **session fixation**.
- A CSRF token in a cookie and a token in a form/header may be compared against different values, causing validation errors or weakening defenses if the code handles duplicates improperly.

Cookie tossing does not automatically equate to account takeover. Impact depends on which cookie the application uses, whether the server accepts attacker-chosen values, and how the session lifecycle is designed.

### 2.3 Attack flow diagram

~~~mermaid
sequenceDiagram
    participant V as Victim's browser
    participant E as untrusted.example.com
    participant A as app.example.com
    V->>E: Visit lower-trust subdomain
    E-->>V: Set-Cookie: session=ATTACKER; Domain=example.com
    V->>A: Visit main application
    A-->>V: Set-Cookie: session=LEGIT; host-only
    V->>A: Request /account
    Note over V,A: Cookie header may contain two same-named session cookies
    A->>A: Parser picks first/last or handles inconsistently
    Note over A: Wrong session may be used if server does not reject duplicates
~~~

## 3. Conditions and attack surface

### 3.1 When can cookie tossing happen?

Typically the following conditions are required:

1. The application has a cookie sent to the target host.
2. An attacker controls or can serve responses from a sibling subdomain under the same parent domain.
3. The application's cookie has a name and scope that allow an attacker-set same-named cookie to coexist or interfere with the legitimate cookie.
4. The browser accepts the cookie set by the subdomain and sends it to the target host.
5. The server or framework handles duplicate cookie names in an exploitable way.

Sources of subdomain control can come from:

- Subdomains allowing users to host their own content.
- Tenant subdomains with incomplete isolation configuration.
- Legacy services or staging applications with lingering DNS records.
- Dangling CNAMEs or subdomain takeover.
- Third-party applications hosted under an organization's subdomain.
- A subdomain with XSS or a vulnerability allowing arbitrary HTTP responses.

Control over the main server is not needed to set a domain cookie; only the ability to return a response from a valid child host where the browser accepts the `Domain` attribute is required.

### 3.2 HTTPS and `Secure` do not eliminate sibling domain risk

If an attacker controls `https://untrusted.example.com`, they can set a `Secure` cookie for the parent domain over HTTPS. Therefore:

- `Secure` protects the cookie so it is sent only over secure connections; it does not restrict the cookie to a specific hostname.
- `HttpOnly` prevents JavaScript from reading cookies; it does not stop a sibling server from sending `Set-Cookie` with the same name and a broad `Domain`.
- `SameSite=Lax` or `Strict` is not a protective boundary between sibling subdomains on the same site under schemeful same-site.
- HSTS helps enforce HTTPS for the domain within policy scope, yet does not turn a domain cookie into host-only.
- CORS controls script read access to responses; it does not prevent the browser from storing cookies from navigation responses or ordinary requests.

Hence, defense must start with **cookie scope** and **server-side duplicate handling**, rather than relying solely on other security attributes.

### 3.3 `Path` is not an isolation measure

A cookie with `Path=/admin` is sent only on requests with matching paths; that does not make the cookie safe against same-host scripts or sibling servers able to set domain cookies.

Do not use `Path` as an authorization boundary between applications on the same host. If two applications have different trust levels, separate hostnames/domains instead of relying on `Path`.

## 4. Cookie tossing, shadowing, and session fixation

These terms are related but not synonymous:

| Concept | Meaning |
|---|---|
| **Cookie injection/tossing** | An attacker causes the browser to store a cookie they control, typically from a subdomain or broad `Domain` scope |
| **Cookie shadowing** | An attacker-set cookie obscures or causes the application to pick the wrong same-named legitimate cookie, typically via `Domain`/`Path` and parse order |
| **Cookie tossing via Path** | Setting a same-named cookie on a different `Path` to alter order/values sent to matching endpoints |
| **Session fixation** | An attacker causes a victim to use a session ID the attacker already knows or controls, then exploits the victim authenticating on that session |
| **Session hijacking** | An attacker obtains a legitimate user's session ID/token and uses that session |

Cookie tossing can be a stepping stone for session fixation or shadowing. However, if the server always generates a new session ID after login, rejects invalid session IDs, and rejects duplicate sensitive cookies, the impact drops substantially.

## 5. Cookie prefixes and how to narrow scope

### 5.1 The `__Host-` prefix

For sensitive cookies such as session IDs, modern browsers support the `__Host-` prefix. To be accepted with this prefix, a cookie must:

- Be set from a secure context/secure origin per browser rules.
- Have the `Secure` attribute.
- Have `Path=/`.
- **Have no `Domain` attribute**.

Example:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A sibling subdomain attempting to set:

~~~http
Set-Cookie: __Host-session=ATTACKER_VALUE; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

will be rejected by prefix-supporting browsers because a `__Host-` cookie must not have `Domain`. If the sibling omits `Domain`, the cookie becomes host-only for that sibling itself and is not sent to the app host.

This is a very useful defense layer for session cookies. Still, test target browsers and never rely on prefixes in place of server-side authentication/authorization.

### 5.2 The `__Secure-` prefix is not equivalent to `__Host-`

`__Secure-` requires the cookie to be set in a secure context and have `Secure`, yet **does not require omitting `Domain`** or setting `Path=/`.

Therefore:

~~~http
Set-Cookie: __Secure-session=VALUE; Domain=example.com; Path=/; Secure; HttpOnly
~~~

can still be a domain cookie in prefix-supporting browsers. If the goal is to prevent sibling subdomains from setting same-named cookies for the parent domain, `__Secure-` does not provide the host-only constraint that `__Host-` does.

### 5.3 Prefix comparison table

| Prefix | `Secure` required | `Path=/` required | `Domain` forbidden | Meaning |
|---|---:|---:|---:|---|
| No prefix | No | No | No | No prefix constraints |
| `__Secure-` | Yes | No | No | Cookie must be set from a secure context and have `Secure` |
| `__Host-` | Yes | **Yes** | **Yes** | Forces a host-only cookie on the setting host |

Prefixes are a browser-side protection mechanism. The server should still use meaningful cookie names, validate sessions, and reject duplicates for sensitive cookies.

## 6. Server-side defenses

### 6.1 Reject sensitive cookies if they appear multiple times

Because the server cannot tell whether a cookie came from a host-only or `Domain` scope, a safe policy is to **reject requests if a sensitive cookie appears more than once**.

Example simple parser for a Node.js lab:

~~~js
function getUniqueCookie(rawHeader, expectedName) {
  const matches = [];

  for (const part of (rawHeader || '').split(';')) {
    const item = part.trim();
    const separator = item.indexOf('=');
    if (separator < 0) continue;

    const name = item.slice(0, separator).trim();
    const value = item.slice(separator + 1).trim();

    if (name === expectedName) {
      matches.push(value);
    }
  }

  if (matches.length !== 1) {
    throw new Error('Expected exactly one ' + expectedName + ' cookie');
  }

  return matches[0];
}
~~~

This is an illustrative parser for simple cookie values. Production should use a vetted cookie library with an explicit duplicate policy; do not decode cookie values multiple times or invent custom delimiter parsing outside the grammar.

Usage:

~~~js
try {
  const sessionId = getUniqueCookie(
    req.headers.cookie,
    '__Host-session'
  );
  const session = await sessionStore.findValid(sessionId);
  // Continue authentication and authorization.
} catch (error) {
  res.writeHead(400, { 'Cache-Control': 'no-store' });
  res.end('Invalid cookie state');
}
~~~

Depending on the application, duplicate sensitive cookies can be handled with HTTP 400, clearing the session and requiring re-login, or a safe recovery flow. **Never silently pick first/last** when the cookie carries authentication semantics.

### 6.2 Use one consistent parser across the entire system

Ensure the reverse proxy, framework middleware, session library, and controllers do not parse the same header using different rules.

- Do not let auth middleware pick the first value while the controller picks the last value.
- Do not parse cookies manually at one layer and use a different library at the next layer.
- Reject duplicates for authentication cookies, CSRF tokens, or cookies determining tenant/role.
- Never derive privileges or roles from client-controlled preference cookies without server-side authentication/authorization.
- Log duplicate events safely, without writing full session IDs/tokens to logs.

### 6.3 Rotate session IDs after login and privilege changes

Even if an attacker manages to place a known session ID into the browser, the application should create a new session ID when the user logs in or elevates privileges:

1. Receive the pre-login session if present.
2. Verify user credentials.
3. Destroy or invalidate the old session ID.
4. Generate a new random, unpredictable session ID.
5. Bind the new session to the server-side identity/permissions.
6. Return a host-only cookie with the `__Host-` prefix.

This is a critical defense against session fixation. Never accept a client-chosen session ID as an authenticated session.

### 6.4 Restrict `Domain` and isolate domains for untrusted content

If part of a system lets users upload HTML, run JavaScript, or configure tenants, do not place it under a subdomain capable of setting cookies for the main application's parent domain.

Architectural example:

- Sensitive application: `app.example.com`.
- User content: `usercontent.example.net` or a controlled separate domain.
- Auth/session API: accepts only host-only cookies of the designated API/app host.
- Never share broad `Domain` cookies across zones with different trust levels.

Simply creating a separate subdomain under the same parent domain can still be same-site and can still set `Domain` cookies for the parent. When a stronger boundary is needed, use a **different registrable domain** and design CORS/cookies separately.

### 6.5 Revoke legacy `Domain` cookies

If the system previously issued a broad cookie:

~~~http
Set-Cookie: session=old-value; Domain=example.com; Path=/; Max-Age=86400
~~~

When migrating to host-only or `__Host-session`, plan to remove the old cookie:

~~~http
Set-Cookie: session=; Domain=example.com; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

If the old cookie existed across multiple `Path` or `Domain` scopes, send matching deletion headers for each scope used. You cannot delete a cookie across all scopes with a single header whose scope does not match.

During the transition window, the server must detect duplicates, reject values of uncertain origin, and require creating a new session. After migration, retire the old cookie name completely if possible.

## 7. What limits do `SameSite`, `HttpOnly`, `Secure`, and CORS have?

| Mechanism | What it helps with | What it does not solve in cookie tossing |
|---|---|---|
| `Secure` | Cookie is sent only over secure connections per browser rules | An attacker subdomain running HTTPS can still set a `Secure` `Domain` cookie |
| `HttpOnly` | Scripts cannot read the cookie directly via `document.cookie` | A sibling server can still send `Set-Cookie`; the browser can still send cookies |
| `SameSite=Lax/Strict` | Restricts certain cross-site cookie-bearing requests | Sibling subdomains are usually same-site, so it is not a boundary against cookie tossing |
| CORS | Controls cross-origin script read access to responses | Does not prevent the browser from storing `Set-Cookie` from matching responses or sending cookies on navigations |
| CSP | Restricts script/connection/embed sources per directives | Does not narrow cookie `Domain` |
| HSTS | Enforces HTTPS within known policy scope | Does not turn a domain cookie into host-only |
| `__Host-` | Forbids `Domain`, requires `Secure` and `Path=/` | Does not replace server-side session checks and duplicate handling |

### 7.1 Same-site does not mean same-origin

`https://app.example.com` and `https://untrusted.example.com` are two different origins, yet they are usually same-site under schemeful same-site. Therefore, requests from a sibling can be treated as same-site for `SameSite` cookies.

This is why `SameSite` cannot be used as an isolation boundary between subdomains. If an untrusted subdomain can run active content, avoid sharing parent-domain cookies and consider separating registrable domains.

### 7.2 `HttpOnly` does not prevent cookie injection from another server

`HttpOnly` protects against reading cookies via JavaScript inside a document. It does not say only one host is allowed to set a cookie of that name. A sibling server can still send `Set-Cookie` with a valid `Domain`; the browser manages it and can send that cookie to the target host.

### 7.3 CORS does not determine cookie scope

CORS does not determine which cookies are stored or which cookies match a host/path. It controls JavaScript's ability to read responses in certain cross-origin requests.

If a sibling page performs a top-level navigation to an endpoint, `Set-Cookie` in the response can still be processed by the browser according to cookie policy and context. Do not treat CORS as a cookie tossing defense.

## 8. Practice: detecting duplicate `Cookie` headers with Node.js

The lab below only tests how the server receives and parses headers. It does not exploit external websites, requires no packages, and uses dummy data.

### 8.1 Create `cookie-tossing-lab.mjs`

~~~js
import { createServer } from 'node:http';

function findCookieValues(rawHeader, wantedName) {
  const values = [];

  for (const part of (rawHeader || '').split(';')) {
    const item = part.trim();
    const index = item.indexOf('=');
    if (index < 0) continue;

    const name = item.slice(0, index).trim();
    const value = item.slice(index + 1).trim();

    if (name === wantedName) values.push(value);
  }

  return values;
}

createServer((req, res) => {
  if (req.url === '/inspect') {
    const raw = req.headers.cookie || '';
    const values = findCookieValues(raw, 'session');

    const result = {
      rawCookieHeader: raw,
      duplicateCount: values.length,
      firstValue: values[0] ?? null,
      lastValue: values.at(-1) ?? null,
      safeDecision: values.length === 1
        ? 'Accept exactly one value'
        : 'Reject ambiguous cookie state'
    };

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store'
    });
    return res.end(JSON.stringify(result, null, 2));
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store'
  });
  res.end(
    '<h1>Cookie tossing lab</h1>' +
    '<p>Send a demo request with duplicate cookie names.</p>' +
    '<pre>curl -H "Cookie: session=attacker; session=legit" ' +
    'http://localhost:3000/inspect</pre>'
  );
}).listen(3000, 'localhost', () => {
  console.log('Lab: http://localhost:3000');
});
~~~

### 8.2 Run the lab

~~~bash
node cookie-tossing-lab.mjs
~~~

In another terminal:

~~~bash
curl -H "Cookie: session=attacker; session=legit" http://localhost:3000/inspect
~~~

The JSON output shows the server received two values with the same name. The illustrative function reports **Reject ambiguous cookie state** instead of picking first/last.

### 8.3 Comparing first/last parsers with a duplicate-rejecting parser

| Cookie header | First-value parser | Last-value parser | Safe parser for sessions |
|---|---|---|---|
| `session=legit` | `legit` | `legit` | Accept exactly one value |
| `session=attacker; session=legit` | `attacker` | `legit` | Reject |
| `session=legit; session=attacker` | `legit` | `attacker` | Reject |
| No session | None | None | Require authentication/login |

**Lab limitation:** curl manually crafts the header to illustrate parser ambiguity. It does not prove a browser will send a specific cookie order or that the real cookie store holds two same-named cookies. To inspect browser behavior, you need a test environment with two subdomains under a single domain you control, inspecting Application/Storage and Network without using real accounts.

### 8.4 Optional browser experiment with two controlled subdomains

In a lab environment with suitable DNS/hosts and HTTPS, you can deploy two hosts:

- `app.example.test`: sets host-only cookie `session=legit`.
- `untrusted.example.test`: sets cookie `session=attacker; Domain=example.test`.

Test order:

1. Visit the untrusted subdomain first to create the domain cookie.
2. Visit the app to create the host-only cookie with the same name.
3. Open DevTools → Application/Storage → Cookies and observe the entries with the same name but different domains/scopes.
4. Load the cookie inspection endpoint on the app and view the raw request header in Network.
5. Rename the app cookie to `__Host-session`, set `Secure` and `Path=/`, and omit `Domain`.
6. Retry from the sibling: a prefix-supporting browser must reject the domain cookie that violates `__Host-` rules.

This experiment requires proper host mapping and local HTTPS. Never alter DNS or cookies of production domains.

## 9. Troubleshooting and remediation

| Symptom | Possible cause | Fix |
|---|---|---|
| Server receives two cookies with the same name | Host-only and `Domain` cookies coexist; or different `Path` values | Reject duplicate sensitive cookies; audit issued scopes |
| Middleware and controller see different sessions | First/last parsers or different libraries | Standardize on one parser and one duplicate policy |
| Cookie still appears after logout | Deleted only one `Domain`/`Path` scope | Delete with exact name, `Domain`, and `Path` for each cookie |
| Session cookie changes after visiting a subdomain | Subdomain set a same-named `Domain` cookie | Revoke session, switch to `__Host-`, and handle duplicates |
| `__Host-session` cookie rejected by browser | Missing `Secure`, `Path` not `/`, or `Domain` present | Satisfy all prefix requirements |
| Cookie not sent on expected request | Host/domain/path/`Secure`/`SameSite`/credentials mismatch | Check request context and cookie attributes |
| CORS configured yet duplicate cookies still appear | CORS does not control cookie scope | Fix cookie scope and server parser |
| `SameSite=Lax` does not block sibling domains | Two subdomains are same-site | Do not use `SameSite` as a boundary between siblings |
| Server accepts client-chosen session | Missing session rotation or server validation | Create a new session after login and revoke the old session |

## 10. Self-check questions

**Question 1.** A server sets a cookie for `app.example.com` and omits the `Domain` attribute. Is the cookie sent to `api.example.com`?

**Answer:** Not under host-only scope. The cookie applies only to the host that set it, subject to `Path`/`Secure`/`SameSite` conditions.

**Question 2.** How can the subdomain `untrusted.example.com` set a cookie for `app.example.com`?

**Answer:** It can return `Set-Cookie` with `Domain=example.com`, if the domain is valid and the browser accepts it. That cookie can then be sent to the app host.

**Question 3.** Why can the server not tell whether a duplicate cookie came from a host-only or `Domain` cookie solely from the `Cookie` header?

**Answer:** The `Cookie` header contains only name/value pairs; `Domain`, `Path`, and storage metadata are not sent in the request header.

**Question 4.** Does a `__Secure-session` cookie stop a sibling subdomain from setting a same-named `Domain` cookie?

**Answer:** No. `__Secure-` requires `Secure` but can still use `Domain`. `__Host-` is the prefix that forbids `Domain` and requires `Path=/` with `Secure`.

**Question 5.** Two HTTPS subdomains have different origins but are same-site. Does `SameSite=Lax` prevent cookies from being sent between them?

**Answer:** `SameSite` cannot be treated as a boundary blocking siblings. `SameSite` evaluates site, not origin; two subdomains on the same site are typically still same-site.

**Question 6.** Does `HttpOnly` prevent cookie tossing?

**Answer:** No. `HttpOnly` prevents JavaScript from reading cookies, not a sibling server from sending `Set-Cookie` with a matching `Domain`.

**Question 7.** Middleware picks the first cookie, while the controller picks the last cookie. What is the risk?

**Answer:** Layers can validate one session while using a different session, leading to logic bugs or bypasses if the cookie determines privileges. Reject duplicate sensitive cookies.

**Question 8.** A valid session cookie still exists and the session ID is known to an attacker. Is setting a short `Max-Age` enough?

**Answer:** No. You need session rotation, server-side revocation, authentication/authorization, and cookie scope protection; a short lifetime only reduces part of the risk window.

**Question 9.** Does CORS prevent a sibling subdomain from setting a parent-domain cookie?

**Answer:** No. CORS governs script read access to responses; cookie scope and `Set-Cookie` processing are separate mechanisms.

**Question 10.** What should the server do when receiving two `__Host-session` values in the same request?

**Answer:** Reject the ambiguous cookie state without picking first/last. Log the event safely and require a fresh session if needed.

## 11. Cookie tossing defense checklist

Before deploying or reviewing cookies, verify:

1. **Host-only by default:** omit `Domain` if the cookie serves only one host.
2. **Session prefix:** use `__Host-` for session cookies when target browsers support it.
3. **Mandatory attributes:** `Secure`, `HttpOnly`, `Path=/`, and no `Domain` for `__Host-`.
4. **Do not trust sibling subdomains:** audit tenant hosting, uploads, CNAMEs, subdomain takeovers, and third-party apps.
5. **Duplicate handling:** reject sensitive cookies appearing multiple times; never silently pick first/last.
6. **Consistent parser:** proxy, middleware, framework, and controllers must interpret cookies identically.
7. **Session lifecycle:** rotate session IDs after login/privilege elevation, revoke on logout, and enforce server-side timeouts.
8. **Migration:** delete legacy `Domain` cookies using their exact `Path`/`Domain` and stop accepting the old cookie name.
9. **`SameSite` in its proper role:** use it to reduce cross-site CSRF; never treat it as a boundary between sibling subdomains.
10. **Monitoring:** log duplicate cookies and request sources without exposing tokens; monitor unmanaged subdomains.

**Key takeaway:** Cookie tossing exploits the fact that browsers can send multiple same-named cookies from different scopes, whereas servers receive only name/value pairs and parsers may choose the wrong one. **Restrict `Domain`, use `__Host-` for sessions, reject duplicate sensitive cookies, and manage sessions on the server.**

## References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
- [RFC 6265bis — Cookies: HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/)
- [MDN — Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies#cookie_prefixes)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Session Fixation](https://owasp.org/www-community/attacks/Session_fixation)
