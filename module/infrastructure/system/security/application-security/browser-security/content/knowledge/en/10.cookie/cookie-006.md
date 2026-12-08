# Secure Attribute: Sending Cookies Only Over Secure Connections

## 1. What does the Secure attribute protect?

Cookies often store session IDs, login state, or data that applications use to identify users. If a browser sends cookies over an unencrypted HTTP connection, anyone able to observe the network path can read the cookie value and reuse it to hijack the login session.

The **`Secure`** attribute instructs the browser to send the cookie only over a transport channel considered secure, typically HTTPS. This is an essential attribute for protecting session cookies from being transmitted over unencrypted HTTP.

Example:

```http
Set-Cookie: session=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser stores the cookie along with its attributes. When a later request matches the cookie scope, the browser attaches the Secure cookie only if the request goes over a secure connection. If the user visits the same host over HTTP, the Secure cookie is not sent in that request.

Within the web application security module, Secure must be understood alongside HTTPS/TLS, cookie scope, `HttpOnly`, `SameSite`, HSTS, SOP, CSRF, and real header verification. Each attribute addresses a distinct aspect; no single flag replaces the entire session security model.

After this lesson, you will be able to:

- Explain cookie-sending behavior with and without `Secure`.
- Configure secure session cookies over HTTPS.
- Distinguish Secure from `HttpOnly`, `SameSite`, and HSTS.
- Understand limitations regarding domain, path, port, and subdomains.
- Use the `__Secure-` and `__Host-` prefixes to constrain cookies.
- Verify cookie transmission using DevTools.

## 2. How browsers handle Secure cookies

Cookies are normally created by the server using the `Set-Cookie` response header:

```http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

When the browser sends a request to a matching host and path over HTTPS, the cookie can appear in the request header:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: session=abc123
```

When requesting the same host over HTTP:

```http
GET /account HTTP/1.1
Host: app.example.com
```

The `session` cookie with the Secure attribute will not be attached. The Secure attribute **does not appear in the Cookie request header**; the browser sends only the cookie name/value pair. The server knows the cookie was sent, while the Secure policy is enforced by the browser on the client side.

### 2.1 Secure does not encrypt the cookie value in storage

Secure controls the **transport channel when sending cookies**. It does not mean the cookie is encrypted in the browser's cookie store, nor does it make the cookie value meaningless if leaked through another channel.

Applications should use a random, unpredictable session ID that does not directly contain sensitive data. The server stores session state and can revoke sessions. Do not use Secure cookies as a place to store passwords, long-lived access tokens, or plaintext secrets.

### 2.2 Secure applies to matching requests, not just login pages

If a cookie has `Path=/` and a matching host scope, the cookie can be sent to many HTTPS endpoints on that host. For example, both the login page and the account API on the same host can receive the cookie. The Secure attribute does not restrict a cookie to a single endpoint or route.

## 3. Configuring secure session cookies

A common baseline configuration for a session cookie:

```http
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Meaning:

| Attribute | Effect |
| --- | --- |
| `Secure` | Sends the cookie only over a secure channel such as HTTPS. |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie`. |
| `SameSite=Lax` | Restricts sending the cookie in many cross-site contexts, helping reduce some CSRF risks. |
| `Path=/` | Cookie applies to matching paths on the host. |
| `Max-Age=1800` | Requested maximum lifetime of 1,800 seconds, unless deleted/overwritten sooner. |
| `__Host-` prefix | Enforces additional Secure, Path, and Domain constraints. |

Specific values must align with the login flow. For instance, an application embedded in a cross-site context may need `SameSite=None; Secure`, though it remains subject to browser third-party cookie policies and partitioning. Do not switch SameSite to None just to "fix a cookie error" without evaluating the CSRF model and access controls.

### 3.1 Do not omit Secure on production session cookies

A common misconfiguration is the server setting a session cookie without Secure:

```http
Set-Cookie: session=opaque-random-id; Path=/; HttpOnly; SameSite=Lax
```

If the application or users can still reach it over HTTP, the browser can send the cookie over an unencrypted connection. An attacker capable of observing network traffic can steal the session ID.

Configure Secure on session cookies and serve the entire website over HTTPS. In development environments, use local HTTPS if possible; some browsers have an exception treating `localhost` as a secure context, yet you should not rely on that exception to infer production behavior.

## 4. Secure and cookie scope: domain, host, path, port

Secure determines only whether a cookie is sent over a secure transport channel. It does not change cookie selection rules by host/domain and path.

| Component | Role | Does Secure change it? |
| --- | --- | --- |
| Host-only cookie | Without `Domain`, the cookie applies only to the host that set it. | No. |
| `Domain` | Extends the cookie to the domain and matching subdomains. | No. |
| `Path` | Limits matching request paths for sending the cookie. | No. |
| Port | Cookies are not partitioned by port like origins. | No. |
| Scheme/transport | Secure requires a secure channel when sending cookies. | Yes; this is its primary purpose. |

### 4.1 Secure does not separate cookies by port

Two applications at `https://app.example.com:443` and `https://app.example.com:8443` can be two different origins because their ports differ, yet cookies are not split by port. Matching cookies can be sent to HTTPS requests on the same host across different ports, depending on cookie scope and policy.

Therefore, do not use ports to isolate sessions between multiple applications on the same hostname. If applications need separate cookie boundaries, consider using separate hostnames and host-only cookies with the `__Host-` prefix.

### 4.2 Broad Domain expands the trust scope

The following cookie can be sent to many matching subdomains:

```http
Set-Cookie: session=abc123; Domain=example.com; Path=/; Secure; HttpOnly
```

If a legacy subdomain, test application, or third-party-managed service is taken over, a broad Domain scope increases risk to the cookie. When subdomain cookie sharing is unnecessary, omit the Domain attribute to create a **host-only cookie**.

`Secure` does not turn a broad-Domain cookie into a single-host cookie. The `__Host-` prefix helps bind the cookie to the host that set it.

## 5. The __Secure- and __Host- prefixes

Cookie prefixes are conventions enforced by modern browsers to constrain how cookies are created. Prefixes are case-sensitive and must be written accurately.

### 5.1 The __Secure- prefix

A cookie whose name starts with `__Secure-` must be set with the `Secure` attribute and from an origin considered secure under browser rules:

```http
Set-Cookie: __Secure-session=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

This prefix helps browsers reject certain cases where a same-named cookie is created without meeting the Secure condition. It does not automatically require the cookie to be host-only, so the cookie may still have `Domain` if configured.

### 5.2 The __Host- prefix

A cookie whose name starts with `__Host-` has stricter conditions:

- Must have `Secure`.
- Must have `Path=/`.
- Must not have a `Domain` attribute.
- Must be set from a secure origin under browser rules.

Example:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Browsers will reject the `__Host-session` cookie if the response attempts to set `Domain=example.com` or use `Path=/account`. By omitting Domain, the cookie belongs strictly to the host that set it. This reduces the chance of another subdomain creating a cookie with the same name to cause confusion or interfere with cookie scope.

### 5.3 Comparing the two prefixes

| Requirement | `__Secure-` | `__Host-` |
| --- | --- | --- |
| Must have Secure | Yes | Yes |
| Must be from secure origin | Yes | Yes |
| Requires Path=/ | No | Yes |
| Forbids Domain | No | Yes |
| Host-only constraint | Not required | Yes |

For single-host session cookies, `__Host-` is generally a good choice if the application and target browsers support it. If cookies must be shared across subdomains, this prefix is unsuitable because it forbids Domain.

## 6. Combining Secure with HttpOnly and SameSite

These three attributes are commonly configured together yet solve different problems:

| Attribute | Primary protection | Does not protect against on its own |
| --- | --- | --- |
| `Secure` | Prevents cookies from being sent over insecure HTTP. | JavaScript reading cookies, XSS, CSRF, or cookie leaks via logs. |
| `HttpOnly` | Prevents JavaScript from reading cookies via APIs such as `document.cookie`. | Browser automatically sending cookies in requests; CSRF; XSS manipulating DOM/APIs. |
| `SameSite` | Restricts cookie sending in certain cross-site contexts. | All CSRF, XSS, or same-site cross-origin access. |

A session cookie should generally include all three attributes:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 6.1 SameSite=None requires Secure

If a cookie must be sent in cross-site contexts, such as certain partner login or embedding flows, the configuration may need:

```http
Set-Cookie: widget-session=opaque-id; SameSite=None; Secure; HttpOnly; Path=/
```

Modern browsers require `SameSite=None` cookies to have `Secure`; cookies missing Secure are typically rejected. However, `SameSite=None; Secure` does not guarantee third-party cookies will always be accepted: browsers may block third-party cookies, partition cookies, or apply other privacy policies.

### 6.2 HttpOnly does not stop XSS from performing actions

If a page suffers from XSS, malicious scripts cannot read HttpOnly cookies, yet can still call APIs under the user's session because the browser automatically sends matching cookies. Therefore, defend against XSS with output encoding, safe DOM APIs, CSP, and Trusted Types, while protecting sensitive endpoints on the server.

### 6.3 Secure does not prevent CSRF

Secure cookies can still be sent in cross-site HTTPS requests if cookie rules and credentials permit. Secure controls transport only. Use appropriate `SameSite`, CSRF tokens, or Origin/Referer verification matching the application model, and do not use GET to change state.

## 7. Secure and HSTS: two complementary defense layers

A Secure cookie instructs the browser to send the cookie only over a secure connection. However, if a user starts visiting a website over HTTP, they may still encounter an unencrypted navigation before being redirected to HTTPS. **HTTP Strict Transport Security (HSTS)** helps the browser remember that the host must be accessed over HTTPS.

The server can send the header over an HTTPS response:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

- `max-age` is the duration (in seconds) the browser remembers the policy.
- `includeSubDomains` applies to subdomains; enable only when all matching subdomains support HTTPS.
- `preload` is meaningful only when the domain meets requirements and is submitted to browser preload lists; adding the token to the header does not register the domain automatically.

Comparison:

| Mechanism | Role |
| --- | --- |
| Cookie `Secure` | Do not send cookies over insecure HTTP. |
| HSTS | Instructs the browser to upgrade accesses to the host to HTTPS while the policy is active. |
| HTTPS/TLS | Encrypts and authenticates connections to the server, protecting data in transit. |

Secure does not automatically upgrade HTTP URLs to HTTPS, and HSTS does not replace setting Secure on cookies. Both should be used in HTTPS-only production systems.

## 8. What Secure does not do

### 8.1 Does not stop JavaScript from reading cookies

A cookie with `Secure` but without `HttpOnly` can still be read by JavaScript from an HTTPS document if other conditions allow:

```javascript
// A Secure cookie without HttpOnly can be read
// via document.cookie in a matching document.
console.log(document.cookie);
```

Do not put high-value session tokens in script-readable cookies. For session cookies, `HttpOnly` is normally used.

### 8.2 Does not encrypt cookies everywhere

Secure does not encrypt values in application logs, dumps, monitoring tools, or storage. Do not log session IDs; mask cookie data in observability systems; protect access to servers and cookie stores.

### 8.3 Does not replace authentication and session management

A Secure cookie is only part of session transport. The backend still needs:

- Random, unpredictable session IDs.
- Appropriate idle/absolute expiration and revocation upon logout.
- Session ID rotation after login or privilege changes.
- Per-request authorization checks.
- Detection and handling of revoked sessions or anomalous activity.

### 8.4 Does not separate applications on the same host

Cookies are not partitioned by port. Secure does not restrict a cookie to a single application or process. If multiple mutually untrusted applications share a host, design separate hostnames/cookie scopes.

## 9. Creating and updating cookies in applications

### 9.1 Creating cookies via response headers

The server should issue session cookies over HTTPS:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store
```

`Cache-Control: no-store` on login responses is a useful example to prevent caching responses with session-related content; actual policies must follow the returned data. Session ID values should be opaque data containing no plaintext personal information.

### 9.2 JavaScript can set Secure but cannot set HttpOnly

JavaScript in a matching document can create a cookie using `document.cookie`:

```javascript
document.cookie =
  "theme=dark; Path=/; Secure; SameSite=Lax";
```

However, JavaScript **cannot create an HttpOnly cookie**. The HttpOnly attribute must be set by the server in `Set-Cookie`. Moreover, the `Set-Cookie` header is not exposed to JavaScript through `fetch` response headers; it is a forbidden header inaccessible from the frontend.

For session cookies, let the server manage the cookie and attach full attributes rather than relying on JavaScript.

### 9.3 Reverse proxies and TLS termination

A system may terminate TLS at a load balancer or reverse proxy and forward internal requests to the application over HTTP. In this architecture, the application must still issue cookies with Secure because the connection **from the browser to the public endpoint** is HTTPS.

If the framework infers the scheme from headers such as `X-Forwarded-Proto`, trust that header only when the request originates from a trusted configured proxy. Do not arbitrarily enable broad proxy trust; if clients can spoof headers, redirect logic, secure cookies, or HTTPS detection may be affected.

Prefer explicit Secure cookie configuration in production. Inspect the actual `Set-Cookie` response at the TLS termination point rather than looking only at source code configuration.

## 10. Verifying the Secure attribute with DevTools

Perform this in a test environment you control, without using real sessions.

### 10.1 Inspecting stored cookies

1. Open the test website over HTTPS.
2. Open DevTools → **Application** (Chrome/Chromium) → **Storage → Cookies**.
3. Select the test host and locate the session cookie.
4. Inspect the **Secure**, **HttpOnly**, **SameSite**, **Domain**, and **Path** columns.
5. If the cookie uses the `__Host-` prefix, confirm Secure is enabled, Path is `/`, and Domain is unset.

### 10.2 Comparing HTTPS and HTTP requests

In the Network panel:

1. Send a request to an HTTPS endpoint matching the cookie's domain/path. Check the `Cookie` request header; the Secure cookie should appear.
2. Try an HTTP endpoint on the same host in the lab environment. The Secure cookie is not sent over HTTP requests.
3. If the browser automatically upgrades HTTP URLs due to HSTS or localhost policy, note that the actual request was upgraded; do not conclude that Secure was bypassed.

Do not use DevTools to copy session IDs elsewhere. When sharing screenshots or logs, mask cookie values.

### 10.3 Testing prefixes

Try issuing these `Set-Cookie` responses in a lab environment:

```http
Set-Cookie: __Host-demo=one; Path=/; Secure; HttpOnly
Set-Cookie: __Host-invalid=two; Path=/account; Secure
Set-Cookie: __Host-invalid-domain=three; Domain=example.com; Path=/; Secure
```

The first cookie meets the main conditions of the `__Host-` prefix. The next two violate Path or Domain, so modern prefix-supporting browsers will reject them. Observe Console/Storage to verify the outcome.

## 11. Common misconfigurations

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Session cookie missing Secure | Cookie can be sent over HTTP. | Enable Secure on production session cookies; deploy site-wide HTTPS. |
| Enabling Secure without HttpOnly | Scripts can read the cookie if XSS occurs. | Use HttpOnly for session cookies. |
| Giving cookies an overly broad Domain | Cookie is shared with more subdomains than necessary. | Use host-only cookies; consider the `__Host-` prefix. |
| Using SameSite=None without Secure | Modern browsers normally reject the cookie. | Combine `SameSite=None; Secure` when cross-site is truly needed. |
| Assuming Secure replaces HSTS | Initial HTTP visits can still be downgraded. | Deploy HSTS once HTTPS and subdomains are ready. |
| Trusting localhost as equivalent to production | Dev environment exceptions can differ from production. | Test with HTTPS and verify on target browsers. |
| Setting Secure via JavaScript and assuming HttpOnly | JS cannot set HttpOnly. | Issue session cookies via server `Set-Cookie`. |
| Sharing a host across apps and expecting port isolation | Cookies can be sent across multiple ports on the same host. | Separate hostnames and cookie scopes. |

## 12. Self-check exercises

1. If a cookie has `Secure` but lacks `HttpOnly`, can JavaScript on an HTTPS page read the cookie? Explain.
2. Why is a Secure cookie not sent over HTTP yet can still be sent to multiple HTTPS ports on the same host?
3. What is the difference between the `__Secure-` and `__Host-` prefixes?
4. Why must `SameSite=None` be paired with Secure in modern browsers?
5. Does a Secure cookie prevent CSRF? What mechanisms must be added?
6. What two different problems do HSTS and Secure solve?
7. What risk can an application setting `Domain=example.com` increase if a subdomain is taken over?
8. Why does a reverse proxy terminating TLS still require `Set-Cookie` responses to include Secure?

## 13. Summary

**The Secure attribute instructs the browser to send cookies only over secure connections such as HTTPS.** It reduces the risk of session cookies being transmitted over unencrypted HTTP, but does not encrypt cookies everywhere, does not stop JavaScript from reading cookies without HttpOnly, does not prevent CSRF on its own, and does not separate cookies by port.

For session cookies, configurations should generally include `Secure`, `HttpOnly`, and an appropriate `SameSite`. The `__Host-` prefix adds host-only binding by requiring Secure, `Path=/`, and no Domain. Combine Secure with site-wide HTTPS and HSTS, while maintaining session management, authentication, authorization, XSS/CSRF defenses, and real-world verification in DevTools.
