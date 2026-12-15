# Cookie scope — Scope of application for cookies

A cookie is a mechanism for the browser to store small pieces of data and automatically resend them in matching requests. For authenticated applications, cookies typically carry a session ID or a session-related value. However, **which hosts, which paths, in which site contexts, and over what kind of connection a cookie is sent** depends on scope attributes and browser policies.

For example, a company has `app.example.com`, `admin.example.com`, and `static.example.com`. If the application sets a cookie with `Domain=example.com`, the browser can send the cookie to matching subdomains. When a less-protected subdomain is compromised, a shared cookie can be abused or overwritten in certain scenarios. If a cookie only needs to be used for `app.example.com`, setting a host-only cookie usually narrows the attack surface.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, cookie scope is foundational for protecting sessions and authentication flows in the browser. Learners need to distinguish host-only from Domain cookies, understand Path matching, Secure, HttpOnly, SameSite, and cookie partitioning; recognize that cookie scope is not application authorization; and design session cookies to reduce the risks of session theft, cookie tossing, CSRF, and cross-subdomain leakage.

## 1. What does cookie scope determine?

Cookies are not sent by the browser on every request. The browser selects cookies based on host/domain, path, secure transport, expiration, SameSite context, partition key, and other storage policies. When matching, the browser includes `name=value` pairs in the `Cookie` header.

Important scope attributes:

| Attribute | Role | Example |
| --- | --- | --- |
| **Domain** | Expands the cookie from the current host to a domain and matching subdomains | `Domain=example.com` |
| **Host-only** | Sends the cookie only to the exact host that set it; created by omitting the `Domain` attribute | A cookie set from `app.example.com` is not sent to `admin.example.com` |
| **Path** | Restricts the URL paths to which the browser sends the cookie | `Path=/account` |
| **Secure** | Sends the cookie only over secure transport per browser rules | `Secure` |
| **HttpOnly** | Prevents JavaScript from accessing the cookie via `document.cookie` | `HttpOnly` |
| **SameSite** | Controls sending the cookie in same-site/cross-site requests | `SameSite=Lax` |
| **Partitioned** | Stores the cookie in a partition keyed by the top-level site in supporting browsers | `Partitioned` |
| **Max-Age / Expires** | Defines how long the browser retains the cookie | `Max-Age=1800` |

A cookie is typically identified by name, domain/host scope, and path; partitioned cookies also have a partition context. Two cookies with the same name but different Path or Domain values can coexist. Therefore, the server must not assume a cookie name appears only once in a request.

### Cookies are not access permissions

Cookie scope only controls **which requests the browser attaches the cookie to**. It does not determine what data a user is allowed to view. The server must still:

- verify the session ID or token;
- check session, account, and expiration status;
- build the principal from trusted server-side data;
- authorize by subject, tenant, resource, and action;
- protect state-changing requests against CSRF.

A cookie sent to `/admin` does not mean the session owner is an administrator. Conversely, a cookie not sent to a path does not mean the server has protected that endpoint against requests carrying other credentials.

## 2. Domain cookies and host-only cookies

### 2.1. Omitting Domain to create a host-only cookie

When the server sends `Set-Cookie` **without a `Domain` attribute**, the browser creates a host-only cookie for the host that returned the response. Example response from `https://app.example.com`:

```http
Set-Cookie: __Host-app-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie is only sent to `app.example.com` subject to the remaining conditions. It is not sent to `admin.example.com` or `static.example.com` merely because those hosts also sit under `example.com`.

This is usually the right choice for a single application's session cookie. If the application has no requirement to share cookies across subdomains, do not set `Domain`.

### 2.2. Setting Domain to share across subdomains

Example:

```http
Set-Cookie: shared-session=value; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

This Domain cookie can be sent to `example.com` and matching subdomains such as `app.example.com`, `admin.example.com`, or `static.example.com`, if the other cookie conditions are also satisfied.

Rules to remember:

- A server can only set Domain to the current host or a valid parent domain per domain-match rules; it cannot set cookies for unrelated domains.
- Browsers reject invalid Domains, such as public suffixes like `com` or `co.uk`; browsers use the Public Suffix List to prevent cookies from scoping too broadly.
- A leading dot in `Domain=.example.com` carries no special additional meaning in modern browsers; use `Domain=example.com` if a Domain cookie is genuinely needed.
- A cookie with `Domain=example.com` is not restricted to a single port. Cookies have no Port attribute; applications on different ports of the same host can receive the cookie if path/secure and other conditions match.
- A Domain cookie does not automatically share cookies to a different registrable domain, such as `example.net`.

### 2.3. Risks of sharing cookies across subdomains

Suppose `app.example.com` uses `Domain=example.com` for sessions. A legacy subdomain `legacy.example.com` runs a weak application or is taken over. An attacker controlling the subdomain may try to set a cookie of the same name for the parent Domain, or exploit how the server handles multiple cookies with the same name. This class of risks is commonly called **cookie tossing** or cookie shadowing.

Mitigations:

1. Prefer host-only cookies for sensitive sessions and credentials.
2. Use distinct cookie names; do not reuse a shared name across applications with differing trust levels.
3. For session cookies, consider the `__Host-` prefix so browsers enforce stricter host-only constraints.
4. Do not rely on the order of same-named cookies in the `Cookie` header; server/framework parsers must handle duplicate names explicitly and safely.
5. Isolate legacy applications, third-party-managed subdomains, and applications with different protection levels.

## 3. Cookie Path and path-match rules

`Path` restricts the request paths to which the browser sends the cookie. Example:

```http
Set-Cookie: account-ui=abc; Path=/account; Secure; HttpOnly; SameSite=Lax
```

This cookie can be sent to `/account`, `/account/profile`, and `/account/settings`. It is not sent to `/accounts` merely because that string starts with `/account`; path-matching respects path boundaries rather than simple arbitrary string prefixes.

### General rules

A cookie Path matches a request path when one of the following holds:

- The two paths are identical.
- The cookie Path is a prefix of the request path and the cookie Path ends with `/`.
- The cookie Path is a prefix of the request path and the character immediately following the prefix in the request path is `/`.

Illustrative examples:

| Cookie Path | Request path | Path-match? |
| --- | --- | --- |
| `/` | `/account` | Yes |
| `/account` | `/account` | Yes |
| `/account` | `/account/profile` | Yes |
| `/account/` | `/account/profile` | Yes |
| `/account` | `/accounts` | No |
| `/admin` | `/admin/users/42` | Yes |
| `/admin` | `/administrator` | No |

If `Path` is omitted, the browser derives a default-path from the response URL path per cookie rules. Do not rely on default-path for critical session cookies; set `Path` explicitly.

### Path is not a security boundary

Do not use `Path=/admin` expecting to prevent scripts at `/` or another application on the same origin from accessing the session. Cookie Path primarily controls attaching the cookie to requests. It does not create a security sandbox between applications on the same origin; same-origin scripts can interact with other URLs, and XSS or request forgery issues still need separate handling.

For primary session cookies, `Path=/` is usually the simplest and easiest choice to operate. If applications with differing trust levels must be separated, use distinct hosts/subdomains or origins and host-only cookies; do not rely on Path to isolate applications.

## 4. Secure: send only over a secure channel

The `Secure` attribute requires the browser to send the cookie only over a secure transport, typically HTTPS. Example:

```http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

For login session cookies, `Secure` must be enabled in production. If sensitive cookies are sent over HTTP, a network attacker can steal or alter the session ID. `Secure` reduces the likelihood of cookies being sent over HTTP, though it does not replace properly configured TLS and certificate verification.

Notes:

- Use HTTPS across the entire application, not just the login page; protect every endpoint receiving cookies.
- Enable HSTS appropriately so browsers prefer HTTPS and reduce downgrades.
- Inspect proxies/load balancers terminating TLS; the backend must receive scheme information from a trusted proxy, not from client-supplied headers.
- Do not let redirects or secondary endpoints send credentials/sessions over HTTP.
- `Secure` does not prevent XSS from reading other data or executing same-origin requests; application-layer protections are required.

## 5. HttpOnly: restricting access from JavaScript

`HttpOnly` prevents regular JavaScript from reading the cookie via `document.cookie`. This is a mitigation layer against XSS, since malicious scripts cannot simply read and exfiltrate the session cookie using this API.

Example:

```http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

However, `HttpOnly` **does not eliminate XSS**:

- Malicious scripts can still make same-origin requests; the browser attaches matching cookies automatically.
- Scripts can read or modify page content, perform actions under the user's permissions, and extract displayed API data.
- If a session token is also stored in `localStorage` or a JavaScript variable, an HttpOnly cookie does not protect that copy.
- HttpOnly is not a CSRF defense; cookies are still automatically sent by the browser per scope and SameSite policy.

For session cookies, `HttpOnly` should generally be set. If an application needs JavaScript to read a non-sensitive cookie (e.g., certain CSRF token designs), separate that cookie and never put the session ID where JavaScript can read it.

## 6. SameSite: cookies in same-site and cross-site contexts

`SameSite` controls whether the browser sends the cookie in certain cross-site requests. This attribute helps prevent **Cross-Site Request Forgery (CSRF)**, since many CSRF attacks rely on the browser automatically attaching a site's cookies when the user visits another site.

Three commonly used values:

| Value | General behavior | Considerations |
| --- | --- | --- |
| `Strict` | Restricts cookies in requests originating from another site; typically sent only in same-site contexts | Application can accept UX where users arriving from external links do not have the cookie on the first request |
| `Lax` | Allows cookies in same-site contexts and certain safe top-level cross-site navigations, usually safe methods like GET | Common balanced choice for web sessions |
| `None` | Allows cookies in cross-site contexts subject to other conditions | Some embedded/SSO flows require cross-site cookies; must pair with `Secure` and strong CSRF defense |

If SameSite is omitted, modern browsers usually apply a Lax-like default, though details can vary by browser/policy. For sensitive cookies, **set `SameSite` explicitly** rather than relying on defaults.

### 6.1. Site differs from origin

The concept of **site** is not the same as **origin**:

- Origin consists of scheme, host, and port. For example, `https://app.example.com:443` and `https://admin.example.com` are different origins.
- Schemeful site is based on scheme and registrable domain (eTLD+1) per the Public Suffix List; port does not create a new site.
- `https://app.example.com` and `https://admin.example.com` are usually same-site yet different origins.
- `https://app.example.com` and `http://app.example.com` are different schemeful sites.
- `https://example.com` and `https://attacker.example.net` are cross-site.

This matters: SameSite is not a subdomain-isolation mechanism. If a same-site subdomain is compromised, requests from that subdomain may still be considered same-site for the main domain's cookies. Host-only cookies, `Origin` checks, CSRF tokens, and per-application protection are required.

### 6.2. SameSite and CSRF

Consider a banking app using session cookies. An attacker lures a victim into opening an external page with a form submitting a `POST` to the bank. If the browser attaches the cookie and the server does not check CSRF, the request may execute under the victim's session.

`SameSite=Lax` or `Strict` mitigates several CSRF styles, but should not be treated as the sole layer. Appropriate measures include:

- Session-bound CSRF tokens verified on state-changing requests.
- `Origin` checks (and `Referer` per fallback policy) on sensitive endpoints.
- Never using GET to perform state-changing operations.
- Rejecting unusual content types or request shapes on sensitive endpoints.
- Choosing `SameSite` compatible with navigation/SSO flows; testing behavior on target browsers.

### 6.3. SameSite=None

When a cookie is required in cross-site contexts, set it explicitly:

```http
Set-Cookie: sso-context=value; Path=/; Secure; HttpOnly; SameSite=None
```

Browsers require `Secure` when using `SameSite=None`. However, `SameSite=None` does not guarantee third-party cookies are always stored or sent; third-party cookie blocking, tracking protection, partitioning, and user settings can affect it. SSO/embedded app flows need fallback designs and real-world testing rather than assuming all browsers behave identically.

## 7. Partitioned cookies and CHIPS

A `Partitioned` cookie (related to CHIPS — Cookies Having Independent Partitioned State) allows third-party cookies to be stored in a partition tied to the top-level site. The same embedded service can keep separate cookie state when embedded under different top-level sites, reducing the ability to use a single cookie to track users across sites.

Example:

```http
Set-Cookie: __Host-widget-session=value; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

When supported by the browser, partitioned cookies are stored under a partition key bound to the top-level site. It is not a way to share one global session across all websites; that is precisely the goal of partitioning.

Points to remember:

- Support and behavioral details depend on the browser; test on target browsers.
- `Partitioned` is usually used with `Secure`; when cross-site is needed, configure `SameSite=None` appropriately.
- Partitioned cookies do not replace authentication, authorization, or CSRF protection.
- Do not use partitioned cookies for flows requiring a single global login session if partitioning splits the session per top-level site.
- Understand interactions with Domain/host-only and cookie prefixes; host-only with `__Host-` typically yields a clearer scope.

## 8. Cookie prefixes: `__Host-` and `__Secure-`

Some browsers support cookie name prefixes to enforce specific protective attributes. Prefixes do not replace checking headers, but help browsers reject weak configurations.

| Prefix | Core requirements | Meaning |
| --- | --- | --- |
| `__Secure-` | Cookie must be set from a secure origin and have `Secure` | Prevents cookies with this prefix from being created under non-Secure configurations |
| `__Host-` | Secure origin, `Secure`, `Path=/`, and no `Domain` | Enforces host-only, root path, and Secure cookies |

Example session cookie:

```http
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Because `__Host-` disallows `Domain`, another subdomain cannot set a `__Host-session` cookie with a parent Domain to overwrite the host-only cookie of the same prefix under prefix rules. Prefixes safeguard configuration, but the server must still handle duplicate cookies safely and verify sessions.

### When to use prefixes?

- Use `__Host-` for host-only session cookies if the application can meet prefix requirements.
- Use `__Secure-` when a Secure cookie is needed but the architecture genuinely requires a Domain or different Path; still consider narrowing scope.
- Verify target browser support; do not rely on prefixes as an authorization mechanism.
- Do not set `Domain` or a `Path` other than `/` for `__Host-` cookies; browsers will reject the cookie per prefix rules.

## 9. Cookie scope, CORS, and CSRF are three different concepts

Three frequently confused mechanisms:

| Mechanism | Question it answers | What does it NOT do? |
| --- | --- | --- |
| **Cookie scope** | Does the browser send the cookie in this request? | Does not decide which JavaScript origins may read the response; does not authorize users |
| **CORS** | Which JavaScript origins are allowed to read cross-origin responses per server policy? | Not an authentication mechanism; not a sufficient measure to block CSRF requests |
| **CSRF protection** | Was a request using auto-sent cookies genuinely initiated by the legitimate user/application? | Does not replace authentication or authorization |

For instance, a page at `https://evil.example.net` can submit a form to `https://app.example.com`. Whether the cookie is attached depends on cookie scope, SameSite, and browser policy. CORS mainly determines whether JavaScript can read the response; it does not prevent cross-site requests from being sent. Therefore, state-changing endpoints require separate CSRF defenses.

If using `fetch` with cross-origin cookies, the client generally needs `credentials: "include"`; the server must return `Access-Control-Allow-Credentials: true` and an explicit `Access-Control-Allow-Origin`, never using wildcard `*` with credentials. Yet even proper CORS configuration does not replace CSRF tokens and request-origin validation.

## 10. Cookie design examples for scenarios

### 10.1. Session cookie for a same-host web application

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Characteristics:

- No `Domain`: host-only.
- `Path=/`: used across the entire application on the same host.
- `Secure`: sent only over HTTPS.
- `HttpOnly`: JavaScript does not read the session ID.
- `SameSite=Lax`: reduces certain cross-site requests carrying the cookie.
- No `Max-Age`/`Expires`: session cookie tied to browser lifecycle, though the server-side session must still enforce idle/absolute timeouts.

A session cookie without persistent browser storage expiry does not mean the server session is infinite or automatically revoked when the user closes the browser. Browser session-restore behavior can also restore session cookies; the server still needs a TTL.

### 10.2. Cookie for a cross-site embedded flow

```http
Set-Cookie: __Host-embed-context=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Use only if the application genuinely needs cross-site cookies and appropriate partitioning support. Test the impact of third-party cookie blocking and have a fallback design. Do not use this cookie instead of the primary session if the application requires the same session across multiple top-level sites.

### 10.3. Non-sensitive preference cookie

```http
Set-Cookie: ui-language=vi; Path=/; Max-Age=31536000; Secure; SameSite=Lax
```

This cookie only stores UI preference and carries no session or permissions. `HttpOnly` can be omitted if JavaScript must read it to switch languages, but avoid placing sensitive data in it. If a preference can be modified by the client, the server must never use it as a basis for authorization.

## 11. Deleting cookies, changing scope, and duplicate cookie names

### 11.1. Deleting cookies with the right scope

To delete a cookie, the server typically resends the cookie with the same name and matching `Path`/`Domain` scope, setting an expired date or `Max-Age=0`:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

If the cookie was previously created under a different Domain or Path, that exact scope variant must be handled. Sending an expired cookie with the wrong Path/Domain may fail to delete the old cookie; multiple cookies with the same name may continue to exist.

Deleting the cookie in the browser only removes the client-side copy. For sessions, the server must revoke the session record or token family. If only the cookie is deleted while a previously copied session ID remains active, an attacker can still use that ID.

### 11.2. Multiple cookies with the same name

Browsers can send multiple cookie pairs with the same name if they differ in Path or Domain. A request header might look like:

```http
Cookie: session=path-value; session=domain-value
```

Order should not be relied upon to decide the valid session. Frameworks/parsers may pick the first value, the last value, or expose multiple values; proxies and backends may behave differently. This can cause cookie shadowing or bypasses if two layers select different cookies.

Mitigation:

- Use distinct names and the `__Host-` prefix for session cookies.
- Do not create multiple session cookies with the same name across multiple Paths/Domains.
- When receiving duplicate session cookies, reject the request or apply an explicit server rule; avoid picking a value based on unguaranteed ordering.
- When changing scope, proactively clear old cookie variants.
- Test the `Cookie` header end-to-end across proxies, frameworks, and application servers.

## 12. Process for designing cookie scope in a multi-subdomain system

Suppose an organization has:

- `app.example.com`: user application.
- `admin.example.com`: administration portal.
- `legacy.example.com`: older, less frequently updated application.
- `static.example.com`: static asset delivery.

Do not default to `Domain=example.com` for all cookies. Map out data and needs:

| Application | Cookie needed | Suggested scope | Reason |
| --- | --- | --- | --- |
| `app.example.com` | User session | Host-only, `__Host-`, `Path=/` | Only app receives app's session |
| `admin.example.com` | Admin session | Host-only, distinct name, `__Host-` | Do not share sessions between app and admin |
| `legacy.example.com` | Legacy session | Host-only, distinct name, minimal scope | Reduce chance of legacy cookie interfering with other apps |
| `static.example.com` | Usually no session needed | Do not set authentication cookies | Static resources should not receive unnecessary credentials |

If SSO needs to share identity, sharing a parent Domain cookie is not necessary. A centralized IdP redirect, OIDC authorization code flow, state/nonce/PKCE, and per-RP host-only sessions can be used. This isolates sessions by application and clarifies revocation/authorization.

### SSO model with host-only cookies

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as app.example.com
    participant I as id.example.com (IdP)
    participant M as admin.example.com
    U->>A: Access app, no session yet
    A-->>U: Redirect to IdP with state/PKCE
    U->>I: Log in / use IdP session
    I-->>U: Authorization code to app callback
    U->>A: Callback + code
    A->>A: Verify code/issuer/state/nonce, create host-only session
    A-->>U: Set-Cookie __Host-app-session
    U->>M: Access admin
    M-->>U: Redirect to IdP with new transaction
    U->>I: IdP recognizes IdP session if still valid
    I-->>U: Code for admin callback
    U->>M: Callback + code
    M->>M: Verify and create separate host-only session
    M-->>U: Set-Cookie __Host-admin-session
```

The diagram illustrates each application holding its own session while the IdP maintains its own session. Standards-compliant OIDC must be implemented, protecting redirect URIs, state, nonce, PKCE, issuer, and logout; never pass one application's session cookie to another application.

## 13. Common mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Setting `Domain=example.com` for all session cookies | Exposes credentials to unnecessary subdomains | Host-only cookies and distinct names per app |
| Thinking `Path=/admin` isolates the admin app | Path is not a security boundary between same-origin apps | Separate hosts/origins and enforce proper authorization |
| Omitting `Secure` | Cookie can be sent over HTTP | Site-wide HTTPS, `Secure`, appropriate HSTS |
| Omitting `HttpOnly` for session IDs | XSS can read the cookie via JavaScript | Use `HttpOnly`; still prevent XSS |
| Using `SameSite=None` without CSRF defense | Cookie can be sent cross-site | `Secure`, CSRF tokens, Origin checks, and specific policies |
| Thinking SameSite protects against all subdomains | Subdomains of the same site may still be same-site | Host-only, origin checks, and subdomain protection |
| Using cookies as authorization | Clients can modify preference/role cookies | Principal and permissions must be verified server-side |
| Relying on cookie order with duplicate names | Proxy/backend may choose different values | `__Host-` prefix, distinct names, reject duplicates |
| Deleting cookie with wrong Path/Domain | Old cookie remains present | Delete with exact scope and revoke server-side |
| Assuming HttpOnly prevents XSS completely | XSS can still send requests and act in the session | CSP, output encoding, sanitization, and defense-in-depth |
| Assuming CORS prevents CSRF | Cross-site requests can still be sent | CSRF tokens, Origin validation, SameSite, and method semantics |
| Assuming no Port scope on cookies means port isolation is safe | Apps on different ports of the same host may receive the cookie | Do not rely on port for isolation; use separate hosts if needed |

## 14. Testing cookie scope

| Scenario | Expected result |
| --- | --- |
| Host-only cookie set from `app.example.com` | Not sent to `admin.example.com` |
| Cookie `Domain=example.com` | Can be sent to matching subdomains per domain/path/secure rules |
| Cookie Domain is an invalid public suffix | Browser rejects |
| Cookie `Path=/account` and request `/accounts` | Does not match on path boundary |
| Cookie `Path=/account` and request `/account/profile` | Matches |
| `Secure` cookie over HTTP | Not sent per Secure cookie rules |
| `HttpOnly` cookie read via `document.cookie` | Does not appear in JavaScript output |
| `SameSite=Strict` cookie from cross-site navigation | Not sent in contexts restricted by Strict |
| `SameSite=Lax` cookie in top-level safe navigation | Sent per browser Lax rules |
| `SameSite=None` cookie missing `Secure` | Modern browsers usually reject; test specific policy |
| `__Host-` cookie with `Domain` or Path other than `/` | Browser rejects per prefix rules |
| Duplicate cookie names across different Domain/Path | Server does not rely on order; duplicates handled safely |
| Compromised subdomain attempts to set parent Domain cookie | Host-only `__Host-` session is not overwritten via standard Domain cookie mechanics |
| `Partitioned` cookie across two top-level sites | State is separately partitioned in supporting browsers |
| Logout only clears cookie while server session stays active | Test detects old session ID still works; server-side revocation required |
| CORS allows unknown origin to read credentialed response | Configuration rejected or exact origin allowlist required |
| Cross-site POST request using cookie | CSRF defense blocks unauthorized operation |

### Practice scenario

An application has `portal.example.com` and `admin.example.com`. Both set `Set-Cookie: session=...; Domain=example.com; Path=/; SameSite=None` without `Secure` or `HttpOnly`. An old test subdomain is taken over. The backend picks the first `session` cookie in the header when multiple cookies share the same name. Users report anomalous administrative requests.

**Task:** Identify the scope flaws and redesign the cookies.

**Solution direction:**

1. The Domain cookie shares sessions across subdomains; the compromised subdomain can create a same-named cookie and cause cookie tossing/shadowing.
2. Missing `Secure` leaves the cookie without HTTPS binding; missing `HttpOnly` allows JavaScript to read the session cookie.
3. `SameSite=None` expands cross-site cookie-sending contexts; omitting `Secure` also violates modern browser requirements. Re-evaluate whether cross-site is actually needed.
4. A parser picking the first cookie is unsafe because duplicate cookie ordering must not be relied upon to choose a session.
5. Switch to application-specific names such as `__Host-portal-session` and `__Host-admin-session`; drop `Domain`, set `Path=/; Secure; HttpOnly; SameSite=Lax` if flows do not require cross-site.
6. If SSO is needed, use an IdP and OIDC so each application creates its own host-only session; never share a parent Domain cookie.
7. Revoke potentially compromised sessions/tokens, inspect audit logs and admin requests, remediate the compromised subdomain, and test duplicate-cookie/CSRF handling.

## 15. Self-check questions

1. **How does a host-only cookie differ from a Domain cookie?** Host-only is created by omitting `Domain` and is only sent to the host that set it; a Domain cookie can be sent to the domain and matching subdomains.
2. **Can cookie Path isolate two applications on the same origin?** No. Path controls sending cookies but is not a security boundary; use separate hosts/origins and authorization.
3. **Why should session cookies usually use `__Host-`?** The prefix enforces Secure, Path `/`, and no Domain, enabling host-only scope and reducing certain subdomain cookie-tossing patterns.
4. **Does HttpOnly prevent CSRF?** No. Cookies are still sent automatically by the browser; SameSite and appropriate CSRF defenses are required.
5. **How does SameSite differ from CORS?** SameSite controls sending cookies based on site context; CORS controls JavaScript's permission to read cross-origin responses per server policy.
6. **Are two subdomains under `example.com` always cross-site?** They are usually same-site if sharing scheme and registrable domain, yet still different origins.
7. **Does deleting the cookie in the browser revoke the session?** No. The server must invalidate the session/token; old cookies or stolen copies can still be used if not revoked server-side.

**Remember:** Cookie scope is the browser's set of rules covering **host/domain, path, secure transport, same-site context, partition, and lifetime**. For sensitive sessions, prefer host-only `__Host-` cookies with `Secure`, `HttpOnly`, `Path=/`, and an explicitly chosen `SameSite`; authorization, CSRF defense, and session revocation must still be enforced on the server. Never use Domain or Path broader than required, and never treat cookie scope as an authorization boundary.
