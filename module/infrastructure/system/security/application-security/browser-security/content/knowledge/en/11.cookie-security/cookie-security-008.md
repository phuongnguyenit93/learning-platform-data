# Cookie audit: inventorying, assessing, and hardening cookie security

## Learning objectives

After this lesson, learners will be able to:

1. Inventory an application's cookies and classify session, functional, analytics, and third-party cookies.
2. Read and evaluate `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, `Max-Age`, and `Partitioned` attributes.
3. Identify risks caused by overly broad cookie scopes, duplicate cookie names, missing attributes, session fixation, and third-party cookie configurations.
4. Choose the appropriate `__Host-` or `__Secure-` prefix and explain the conditions browsers verify.
5. Audit the session lifecycle: creation, login, privilege elevation, logout, expiration, and server-side revocation.
6. Perform a cookie audit using Chrome DevTools, classify findings, and recommend fixes.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications. Cookies are a mechanism for storing and sending state according to browser rules; session cookies typically carry credentials, so they must be evaluated alongside SOP, CSRF, XSS, HTTPS, and security headers. A cookie audit evaluates both browser-side configuration and how the backend issues, validates, and revokes sessions.

## 1. What is a cookie audit?

A **cookie audit** is the process of inventorying the cookies an application creates or uses, identifying the purpose and transmission scope of each cookie, inspecting security attributes, and evaluating the session lifecycle and how the backend handles cookie values.

You should never simply check whether a cookie has `HttpOnly` and declare it safe. A session cookie can have every flag enabled and still be dangerous if:

- The session value is not rotated after login or privilege elevation.
- Old sessions are not revoked on logout.
- The cookie has an overly broad `Domain`, allowing many subdomains to receive it.
- The backend trusts the cookie without validating the session and permissions on every request.
- The application lacks proper CSRF protection.
- The application has XSS allowing an attacker to act inside the victim's session without reading the cookie.

A thorough audit answers four questions:

1. **Which cookies exist?** Who creates them, in which response, and for what function?
2. **Where does the browser send the cookie?** Which host/domain, path, HTTPS or HTTP, same-site or cross-site?
3. **Can JavaScript read the cookie?** Does the cookie have `HttpOnly`, and what data is exposed to scripts?
4. **How does the server protect the session?** Is the token sufficiently random, rotated and revoked at the right times, authenticated/authorized, and protected against CSRF?

## 2. Inventorying cookies before assessment

### Classification by purpose

| Category | Example names | Purpose | Risks to inspect |
| --- | --- | --- | --- |
| Session/authentication | `__Host-session`, `SESSION`, `sid` | Identify login session | Session hijacking, session fixation, cookie scope, missing `HttpOnly`/`Secure` |
| CSRF | `XSRF-TOKEN`, `csrf` | Assist request verification | How the token is verified, exposure via XSS or logs |
| Preference | `theme`, `language` | Store UI preferences | Untrusted input, scope, lifetime |
| Analytics/marketing | Analytics/ad tool cookies | Measurement or personalization | Consent, third-party cookies, tracking and data sharing |
| Load balancing/affinity | `route`, `LB_STICKY` | Pin requests to the same backend | Whether the cookie exposes secrets or internal identifiers |
| Security/anti-abuse | Anti-bot cookies, risk signals | Assist abuse detection | Issuing source, lifetime, and spoofing risk |

Never infer purpose solely from a cookie's name. Cross-check where it is issued, where it is used in the application, and backend configuration. Cookies created by proxies/CDNs also need clear ownership.

### Cookie inventory template

Record one row per cookie and per significant scope variant:

| Field to record | Contents |
| --- | --- |
| Name and redacted sample value | Never store real session values; record only the name or a redacted form |
| Issuing host | Host returning the `Set-Cookie` response |
| `Domain` | None (host-only) or declared domain |
| `Path` | Path scope enforced by the browser |
| `Secure` / `HttpOnly` | Yes or no |
| `SameSite` | `Strict`, `Lax`, `None`, or undeclared |
| `Expires` / `Max-Age` | Lifetime or session cookie |
| `Partitioned` / prefix | Yes/no; whether name uses `__Host-` or `__Secure-` |
| Purpose and owner | Session, preference, analytics...; responsible team |
| Where sent/read | Which requests carry it; which scripts need to read it if not `HttpOnly` |
| Conclusion | Pass, finding, severity, remediation, and assignee |

**Never include real cookie values in reports, tickets, screenshots, or logs.** A session cookie can be equivalent to an active credential. Use redacted values such as `__Host-session=[REDACTED]`.

## 3. Cookie scope: `Domain`, host, `Path`, and port

### Host-only cookies and `Domain` cookies

If `Set-Cookie` **has no `Domain` attribute**, the cookie is **host-only** and is sent only to the host that issued it.

```http
# Host-only: only api.example.test receives this cookie
Set-Cookie: session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

If `Domain=example.test` is declared, the cookie can be sent to that domain and matching subdomains:

```http
# Broader scope: can be sent to app.example.test and admin.example.test
Set-Cookie: legacy-session=abc; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

- Omitting `Domain` is usually the best choice for session cookies: it reduces the number of hosts able to receive credentials.
- `Domain=example.test` widens scope to matching subdomains; assess all subdomains, including legacy hosts, staging systems, and third-party-managed subdomains.
- A leading dot like `.example.test` makes no modern security difference; browsers process it under standard `Domain` rules.
- Browsers reject `Domain` cookies placed on a public suffix such as `com` or disallowed public suffixes.

**Subdomain risk:** If a subdomain is compromised or hosts a lower-trust app, broad-`Domain` cookies can be sent to that host. A subdomain does not need JavaScript access to receive credentials in HTTP requests.

### `Path` is not a security boundary

`Path=/admin` restricts which request paths receive the cookie under path-matching rules. However, `Path` **does not provide security isolation between applications on the same host**: it does not replace SOP, is not an authorization mechanism, and same-origin scripts may access non-`HttpOnly` cookies under cookie rules.

Cookies with the same name but different `Path` or `Domain` can coexist:

```http
Set-Cookie: session=one; Path=/; Secure; HttpOnly
Set-Cookie: session=two; Path=/admin; Secure; HttpOnly
```

When a request matches both scopes, the `Cookie` header may contain multiple same-named pairs. The backend should never rely on order to select a session. Avoid issuing duplicate names; when changing scope, delete the old cookie using its exact name, `Domain`, and `Path`.

### Cookies are not partitioned by port

Origins include port, while cookies do not use port as a scope component. For example:

```text
https://app.example.test:443
https://app.example.test:8443
```

These two URLs are different origins, yet cookies matching host/path can be sent to both ports. Therefore, **never use different ports to isolate sessions or secrets**. When strong boundaries are needed, use separate hosts and host-only cookies alongside backend authorization.

## 4. Security attributes to audit

### `Secure`

A cookie with `Secure` is sent only over a secure channel (typically HTTPS). Session/authentication cookies in production must have `Secure`.

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

Do not treat an HTTP-to-HTTPS redirect on the site as a replacement for `Secure`: initial requests or misconfigurations can occur before the redirect. Deploy HTTPS everywhere and consider HSTS to reduce downgrade risk.

### `HttpOnly`

`HttpOnly` prevents JavaScript from accessing the cookie through APIs such as `document.cookie`. The browser can still automatically attach the cookie to eligible requests.

`HttpOnly` reduces direct theft of session values via XSS, yet **does not prevent XSS from performing actions using the active session**. Malicious scripts running in the application's origin can still send requests to which the browser automatically attaches cookies.

Do not add `HttpOnly` to a double-submit CSRF cookie if the frontend design needs to read the token from the cookie to send in a request header. In that case, the token must be properly designed rather than acting as a session credential; the server must still verify the token and request origin.

### `SameSite`

`SameSite` controls whether a cookie is sent in certain **cross-site** request contexts:

| Value | General behavior | When to use |
| --- | --- | --- |
| `Strict` | Not sent in most cross-site contexts | Sensitive sessions that do not require navigation flows arriving from external websites |
| `Lax` | Allows certain safe top-level cross-site navigations (typically safe methods like GET), blocks many cross-site subresources/form POSTs | Suitable default for many session cookies |
| `None` | Allows cookies in cross-site contexts per `SameSite` rules | Only when cross-site integration is genuinely required; must pair with `Secure` |

Examples:

```http
# Session needing only same-site and typical Lax navigations
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax

# Only when cookies are required in cross-site contexts
Set-Cookie: embed-session=abc; Path=/; Secure; HttpOnly; SameSite=None
```

If `SameSite` is omitted, many modern browsers apply default behavior equivalent to `Lax`; exact details may vary by browser and compatibility policy. **Audits should require explicit declaration** so intent is unambiguous.

`SameSite` uses the concept of **site**, not origin. Two subdomains sharing scheme and registrable domain can be same-site yet cross-origin. Therefore, `SameSite=Lax` does not replace origin/CSRF checks in multi-subdomain systems, especially when untrusted subdomains exist.

### `Expires` and `Max-Age`

- Omitting both attributes: usually creates a **session cookie**; when the session ends is decided by the browser, and browser session restore may retain data longer than expected.
- `Expires` specifies an expiration date/time as an HTTP-date.
- `Max-Age` specifies validity in seconds; when both appear, `Max-Age` takes precedence.
- `Max-Age=0` or a negative value requests cookie deletion.

Deleting a cookie must use the matching name and scope (`Domain`/`Path`):

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Do not set overly long lifetimes for session credentials without a clear need and proper revocation mechanisms. Browser expiration does not replace server-side session expiration checks.

## 5. Cookie prefixes: `__Host-` and `__Secure-`

Browsers supporting cookie prefixes enforce additional conditions when receiving `Set-Cookie`:

| Prefix | Critical conditions | Benefit |
| --- | --- | --- |
| `__Secure-` | The cookie must be set from a secure origin and have the `Secure` attribute | Reduces the risk of same-named cookies being overwritten from insecure contexts |
| `__Host-` | Secure origin, `Secure`, `Path=/`, and **no `Domain`** | Enforces host-only cookies, root path scope, and stops subdomains from setting `Domain` cookies with the same prefix |

A well-configured session cookie can look like:

```http
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Do not add `Domain` to a `__Host-` cookie; prefix-supporting browsers will reject violating cookies. Prefixes are an **additional layer of defense**, not a replacement for secure session ID generation, rotation, and server-side revocation.

Prefix names are case-sensitive against standard prefix strings. When auditing systems needing broad browser/engine support, verify support in target versions and never rely on prefixes as the sole defense.

## 6. Third-party cookies and `Partitioned` (CHIPS)

Cookies inside iframes or cross-site requests are subject to browser third-party cookie policies. `SameSite=None; Secure` is a necessary condition for cross-site cookies under `SameSite`, yet **does not guarantee third-party cookies will always be permitted**: browsers may block, restrict, partition, or prompt users for permission.

### Partitioned cookies

CHIPS (Cookies Having Independent Partitioned State) allows cookies to be partitioned by **top-level site** in supporting browsers. Example:

```http
Set-Cookie: widget-state=abc; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

`Partitioned` cookies require `Secure`. They are stored inside a partition keyed to the top-level site; the same widget embedded under two different top-level sites does not by default share the same partitioned cookie state.

| Scenario | Unpartitioned cookie | `Partitioned` cookie |
| --- | --- | --- |
| Widget embedded under `shop.example.test` | May be blocked/restricted by third-party cookie policies | Can use a dedicated partition for the `shop` top-level site |
| Widget embedded under `news.other.test` | If allowed, can share cross-site state per scope | Uses a separate partition for the `news` top-level site |
| Widget running top-level | Standard cookie scope and policies apply | Check browser context and support behavior |

CHIPS is helpful when embedded services need independent per-website state. It is not a way to bypass third-party cookie policies, does not replace authentication, and does not let a widget track one user across top-level sites using the same partition.

## 7. Auditing the session lifecycle

Cookies are only a browser transport carrying a value. **Session security is primarily determined on the server.**

### Creating and rotating sessions

When a user logs in successfully, the backend should generate or rotate to a new session ID rather than continuing to use an ID present before login. This mitigates **session fixation**: an attacker cannot pre-plant an ID and wait for the victim to log in to reuse that ID.

Rotate sessions upon:

- Successful login.
- Privilege elevation or switching to a sensitive role.
- Completing a critical verification step.
- Security events requiring old credentials/sessions to be invalidated.

Session IDs need sufficient randomness, unpredictability, and no client-modifiable personal info or privileges. The server stores/looks up session state and verifies it on every request.

### Logout and revocation

Logout must perform two actions:

1. **Revoke the session on the server** so the old ID can no longer authenticate.
2. Send `Set-Cookie` to delete the cookie in the browser with the matching name, `Path`, `Domain` (if any), and related scope attributes.

Deleting the cookie in the browser without revoking the session server-side leaves stolen cookie copies usable until expiration.

### Idle timeout and absolute timeout

- **Idle timeout:** the session expires after a period without valid activity.
- **Absolute timeout:** the session expires after a maximum total duration, even if the user stays active.
- **Server-side revocation:** enables invalidating sessions on logout, password change, risk detection, or administrator revocation.

Do not rely solely on `Expires`/`Max-Age` to enforce timeouts; the backend must reject expired/revoked sessions.

### Session cookie issuance example

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated": true}
```

The value `opaque-random-id` is illustrative, not a production session ID. In real applications, generate IDs using the platform's cryptographic random generator and store session state on the server.

## 8. Cookies and related protection mechanisms

### `HttpOnly` does not cure XSS

If an application has XSS, malicious scripts can act under the victim's origin. `HttpOnly` prevents direct reading of session cookies, yet does not stop scripts from calling APIs or reading data the page is authorized to access.

XSS prevention still requires:

- Context-aware output encoding and avoiding dangerous DOM injection sinks.
- Appropriate CSP, preferring nonces/hashes over `unsafe-inline` where possible.
- Trusted Types on supported sinks.
- Validating and sanitizing untrusted HTML according to the use case.

### `SameSite` does not replace CSRF tokens

`SameSite=Lax` or `Strict` reduces certain credentialed cross-site requests, yet applications still need proper CSRF defenses for state-changing endpoints:

- Server-verified CSRF tokens.
- `Origin`/`Referer` verification where appropriate.
- Fetch Metadata (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) to assist request filtering.
- Never executing state-changing actions via GET.
- Checking user authorization for each resource/action.

### CORS does not make cookies safer

CORS decides whether cross-origin scripts can read responses. It does not govern all cookie rules and does not replace authentication/authorization. For cross-origin `fetch` needing credentials, frontend code can use:

```js
fetch("https://api.example.test/profile", {
  credentials: "include"
});
```

The server needs a specific `Access-Control-Allow-Origin` origin and `Access-Control-Allow-Credentials: true`; the browser also evaluates cookie attributes, `SameSite`, and third-party cookie policies. JavaScript still cannot read `Set-Cookie` via `response.headers`.

## 9. Cookie audit workflow in Chrome DevTools

Perform audits on authorized test applications and test accounts. Never use someone else's real session and never copy cookie values into reports.

### Step 1 — Inventory stored cookies

1. Open Chrome DevTools → **Application**.
2. Under **Storage → Cookies**, select the target origin/host.
3. Record cookie name, `Domain`, `Path`, `Expires`/`Max-Age`, Size, `HttpOnly`, `Secure`, `SameSite`, and Partition Key (if displayed).
4. Cross-reference cookies with application features and issued `Set-Cookie` responses.
5. Redact or skip copying the `Value` column; session tokens are secrets.

### Step 2 — Inspect where cookies are issued

1. Open **Network** and enable Preserve log.
2. Execute login, privilege change, logout, and API loading flows.
3. Select the relevant response → **Headers → Response Headers**.
4. Inspect each `Set-Cookie` line, especially present/missing attributes and same-named variants.
5. Check the request/response Cookies tab or blocked reasons if provided by the browser to see why a cookie was blocked or not stored.

A response can issue multiple cookies. Each cookie should have its own `Set-Cookie` header; never combine cookies on one comma-separated line because the `Expires` attribute itself contains commas.

### Step 3 — Verify which cookies are actually sent

1. Select the request under audit in Network.
2. Open **Request Headers** or the **Cookies** tab.
3. Verify whether the cookie is sent to the right host/path and over HTTPS.
4. Read blocked reasons if the cookie is not sent; cross-check `SameSite`, `Secure`, third-party policies, and Partition Key.
5. Compare same-site, cross-site iframe, and top-level navigation requests in the test environment.

### Step 4 — Verify JavaScript cookie readability

In the Console of the origin under inspection:

```js
document.cookie
```

Output contains only cookies accessible to scripts; `HttpOnly` cookies do not appear. **Never use a cookie's absence from `document.cookie` to conclude the cookie does not exist.** Cross-check against Application and response headers.

### Step 5 — Audit the session lifecycle

1. Record a redacted session cookie value prior to login.
2. Log in and verify that the session ID is replaced (compare hashed/redacted fingerprints without storing raw tokens).
3. Perform a privilege elevation or password change per test scenario; confirm the old session is rotated/revoked per policy.
4. Log out; verify the cookie deletion response uses matching scope and that the backend rejects the old session ID.
5. Replay a copy of the old test cookie in an isolated environment; verify it cannot be reused after server revocation.

## 10. Findings and recommendations checklist

| Check | Expectation for sensitive session cookies | Red flags to investigate |
| --- | --- | --- |
| HTTPS and `Secure` | Sent only over HTTPS; cookie has `Secure` | Session cookie missing `Secure` or used over HTTP |
| `HttpOnly` | Enabled if JavaScript does not need to read the session | Session credential appears in `document.cookie` |
| `SameSite` | Explicitly set `Lax`/`Strict`; `None` only when cross-site is needed and with `Secure` | Undeclared, or `None` without `Secure` |
| `Domain` | Prefer host-only, no `Domain` | Broad `Domain` reaching unnecessary subdomains |
| `Path` | Usually `/` for app-wide sessions; never treat `Path` as a security boundary | Multiple same-named cookies on different paths causing ambiguous selection |
| Prefix | Prefer `__Host-` for host-only sessions on HTTPS where suitable | Session cookie can be set/overwritten by subdomains |
| Expiry | Appropriate lifetime; server enforces idle/absolute timeouts | Session lives too long or relies solely on browser expiry |
| Session rotation | ID changes after login/privilege elevation | Same ID before and after login |
| Logout | Server-side revocation and scope-matched deletion | Only client cookie deleted; old session remains valid |
| Third-party | Used only when required; evaluate partitioning and browser policies | Reliance on unstable third-party cookies |
| Logging | Never log cookie/session values | Cookies appearing in logs, analytics, or tickets |
| Backend authz | Verify session and permissions on every request | Trusting data/roles taken from cookies without verification |

### Sample finding write-up

```text
Finding: Session cookie missing HttpOnly
Asset: https://app.example.test
Cookie: __Host-session=[REDACTED]
Evidence: Response Set-Cookie lacks the HttpOnly attribute
Impact: Same-origin scripts can read the session cookie directly if XSS exists
Severity: Assess based on XSS exposure, session scope, and account impact
Recommendation: Add HttpOnly; also remediate XSS root causes with CSP,
Trusted Types, and appropriate output encoding
Retest: Confirm cookie does not appear in document.cookie and session
continues functioning properly via browser requests
```

Do not assign severity based on a single attribute alone. For example, a preference cookie lacking `HttpOnly` may be intentional if frontend code needs to read it; a session cookie lacking `HttpOnly` generally carries higher risk.

## 11. Backend examples and common pitfalls

### Node.js: issuing and deleting a session cookie

```js
// After successful authentication and creating a new session ID on the server:
response.setHeader("Set-Cookie",
  "__Host-session=" + encodeURIComponent(sessionId) +
  "; Path=/; Secure; HttpOnly; SameSite=Lax"
);

// On logout: revoke sessionId in the session store first,
// then instruct the browser to delete the cookie with matching scope:
response.setHeader("Set-Cookie",
  "__Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax"
);
```

This illustrates the headers; real applications should use framework cookie APIs to avoid serialization bugs, and ensure session IDs are generated via CSPRNG, stored/validated server-side, rotated, and revoked promptly. With `__Host-`, do not add `Domain`.

### Multiple `Set-Cookie` values must be sent as separate headers

In Node.js:

```js
response.setHeader("Set-Cookie", [
  "__Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax",
  "theme=dark; Path=/; Secure; SameSite=Lax; Max-Age=2592000"
]);
```

Do not join cookies with commas into a single `Set-Cookie` header. Commas appear in `Expires` date formats, so joining can break parsers.

### Common pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Session cookie missing `Secure` | Risk of transmission over insecure connections | HTTPS everywhere, add `Secure`, and consider HSTS |
| Session cookie missing `HttpOnly` when JS does not need it | XSS can read the credential directly | Add `HttpOnly`; still fix XSS |
| Using `SameSite=None` without `Secure` | Modern browsers reject or refuse to store the cookie | Add `Secure` and use `None` only when truly needed |
| Cookie `Domain` too broad | Many subdomains receive the session cookie | Omit `Domain` for host-only; consider `__Host-` |
| Using `Path` to isolate applications | `Path` is not a security boundary | Use separate hosts/origins and server-side authz |
| Not rotating after login | Session fixation | Generate a new ID and invalidate the prior ID |
| Logout only deletes the cookie | Stolen sessions remain valid on the server | Revoke server-side and delete the cookie with matching scope |
| Assuming `HttpOnly` prevents XSS | XSS can still perform requests under the victim's session | CSP, Trusted Types, encoding, and CSRF defenses |
| Assuming `SameSite` replaces CSRF tokens | Same-site subdomains or special flows remain exposed | Tokens, `Origin`/Fetch Metadata checks, and authorization |
| Reading session cookies via `document.cookie` | Violates credential protection goals | Do not expose sessions to JS; use backend APIs |
| Combining multiple `Set-Cookie` values with commas | Parsers can misinterpret `Expires` attributes | Send separate `Set-Cookie` headers |

## 12. Reinforcement questions

**Question 1.** What is the scope of a session cookie without `Domain`?

**Answer:** It is a host-only cookie, sent only to the host that issued it subject to other `Path`/`Secure` conditions. Subdomains do not automatically receive it.

**Question 2.** Can two applications on the same host on different ports receive the same cookie?

**Answer:** Yes. Cookies are not partitioned by port the way origins are. Do not use ports to isolate sessions.

**Question 3.** Does `HttpOnly` prevent XSS from executing a money transfer?

**Answer:** No. `HttpOnly` stops scripts from directly reading the cookie, yet the browser can still attach cookies to script-initiated requests. You need XSS defenses, CSRF protection, and server-side transaction verification.

**Question 4.** Why does a `SameSite=None` cookie require `Secure`?

**Answer:** Modern cookie rules require `None` to be paired with `Secure` so cross-site cookies are sent only over secure connections; browsers may also apply separate third-party cookie policies.

**Question 5.** Can `__Host-session` declare `Domain=example.test`?

**Answer:** No. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`; prefix-supporting browsers will reject violating cookies.

**Question 6.** Is deleting the cookie in the browser enough for logout?

**Answer:** No. The backend must revoke the session on the server, then send an expired cookie with matching name and scope.

## 13. Summary

A cookie audit begins with **inventorying and identifying purpose**, continues through scope (`Domain`, host-only, `Path`, port) and attributes (`Secure`, `HttpOnly`, `SameSite`, expiry, prefixes, `Partitioned`), and concludes with the **server-side session lifecycle**. For session credentials, a typically suitable configuration is host-only, `Secure`, `HttpOnly`, `SameSite=Lax` or `Strict` depending on application flows, and the `__Host-` prefix where conditions are met.

No cookie attribute replaces authentication, authorization, CSRF protection, or XSS prevention. Use DevTools to observe stored and transmitted cookies, yet always verify that the backend rotates/revokes sessions and rejects unauthorized requests. In audit reports, redact all real cookie values and document findings with reproducible evidence.

## References

1. [RFC 6265bis — Cookies: HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): cookie rules, scope, and attributes.
2. [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): creating, sending, scope, and protecting cookies.
3. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, prefixes, and `Partitioned`.
4. [MDN — Document.cookie](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie): JavaScript cookie access restrictions.
5. [Chrome for Developers — CHIPS](https://developer.chrome.com/docs/privacy-sandbox/chips/): cookies partitioned by top-level site.
6. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, rotation, timeouts, and logout.
7. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): `SameSite`, CSRF tokens, and request verification.
