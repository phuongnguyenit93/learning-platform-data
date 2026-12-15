# Cookies in the web attack surface: scope, risks, and protection

A cookie is a small state-storage mechanism that browsers send along with HTTP requests to matching servers. Websites commonly use cookies to maintain login sessions, remember preferences, analyze activity, or support load balancing. Because browsers automatically attach cookies according to domain, path, lifetime, and security attribute rules, an improper configuration can create exposure for session hijacking, request forgery, subdomain abuse, or data leakage.

In **web attack surface** management, cookies must be viewed as part of the interface between browser and application. You must know which cookies are created, which components set them, under which conditions the browser sends them, what privileges the server grants based on them, and how they are revoked when no longer needed. In particular, authentication session cookies typically carry user privileges; if stolen or sent in a forged request, an actor can perform actions on the user's behalf.

## 1. How do cookies work?

Servers typically issue cookies using the `Set-Cookie` HTTP response header. The browser stores the cookie if its rules and policies permit. On subsequent requests matching the cookie's scope, the browser sends the name-value pair in the `Cookie` header.

Example server response:

```http
HTTP/1.1 200 OK
Set-Cookie: session_id=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Example subsequent browser request:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session_id=RANDOM_OPAQUE_VALUE
```

Browsers send only names and values in the `Cookie` header; attributes such as `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Expires` are not sent back as part of that header. The server must read the cookie, verify its value, and enforce the corresponding session policy.

Cookies are not inherently secure secret stores. Values are stored in the browser and transmitted over the network within defined scopes. Users can delete cookies, malware or malicious extensions can interfere with the browser, and application vulnerabilities can expose values. Therefore, cookies should not store passwords, long-lived secret keys, or unnecessary sensitive data.

## 2. Attributes defining scope and lifetime

Each cookie has a set of attributes governing how the browser stores and transmits it. These attributes decide which servers can receive the cookie, on which paths, over which connections, and for how long.

| Attribute | Effect | Security significance |
|---|---|---|
| `Domain` | Specifies domains permitted to receive the cookie; if omitted, cookie is host-only | Setting `Domain` too broadly shares cookies across many subdomains |
| `Path` | Limits matching request paths for sending the cookie | Useful for routing, yet not a trustworthy security boundary between applications |
| `Expires` | Sets an absolute expiration timestamp | Cookies may outlive necessity if lifetime is overly long |
| `Max-Age` | Sets lifetime in seconds | When both `Max-Age` and `Expires` are present, `Max-Age` takes precedence under current cookie rules |
| `Secure` | Sends the cookie only over secure channels such as HTTPS | Reduces risk of leaking cookies over unencrypted HTTP |
| `HttpOnly` | Blocks JavaScript from accessing the cookie via standard cookie APIs | Reduces ability of XSS scripts to read cookies directly, yet does not stop scripts from sending requests carrying cookies |
| `SameSite` | Controls cookie transmission in same-site and cross-site contexts | Mitigates certain CSRF scenarios; must be combined with tokens and request-origin checks |
| `Partitioned` | Requests partitioned cookie storage in supporting browsers | Restricts certain forms of cross-site tracking and cookie sharing in embedded sites |

### 2.1. Domain: host-only vs. subdomain-shared cookies

If a response omits `Domain`, the browser creates a host-only cookie. That cookie is sent only to the exact host that set it. If the response specifies `Domain=example.test`, the cookie can be sent to that domain and matching subdomains per domain-matching rules.

For example, a response from `app.example.test` might set:

```http
Set-Cookie: session_id=VALUE; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie can then be sent to `app.example.test`, `admin.example.test`, and other matching subdomains. This may be necessary when multiple apps share state, yet it broadens the cookie's recipient surface. If one subdomain is compromised or hosts a lower-trust application, abuse risk for shared cookies increases.

When cross-subdomain sharing is unnecessary, omit `Domain` to create host-only cookies. A leading dot in `Domain`, such as `.example.test`, provides no extra protection or special scope under modern cookie rules. Browsers also enforce restrictions against public suffixes; cookies cannot arbitrarily be set for a public suffix like `com`.

### 2.2. Path: limiting transmission, not security isolation

`Path=/account` tells the browser to send the cookie only for URLs matching that path per path-matching rules. While useful for avoiding sending cookies to unrelated endpoints, it should not be relied on to isolate two applications of differing trust levels on the same host. Another application on the same host can issue requests to matching paths; JavaScript and same-host cookies are also subject to additional rules.

For application-wide session cookies, `Path=/` is usually the clearest choice. For narrowly scoped cookies, evaluate the overall application layout and avoid treating `Path` as an authorization boundary.

### 2.3. Lifetime: session cookies vs. persistent cookies

Cookies may be session cookies if lacking `Expires` and `Max-Age`, or persistent cookies if given an expiration. Session cookies are typically managed by the browser session, yet browser session-restore features can keep them alive longer than expected. Do not rely on the user closing the browser as a session revocation mechanism.

Persistent cookies are helpful for UI preferences or "remember me" login features. For authentication cookies, however, long lifetimes extend the window during which a stolen value remains usable. Applications require server-side session timeouts, idle timeouts, absolute timeouts, and revocation independent of browser cookie state.

When both `Max-Age` and `Expires` appear, `Max-Age` takes precedence under current rules. Set explicit lifetimes, avoid needlessly long values, and define behavior when users log out, change passwords, get locked out, or experience permission changes.

## 3. Critical security attributes

### 3.1. Secure

`Secure` instructs browsers to send the cookie only over secure channels. Authentication session cookies should always include this attribute. If any page or endpoint still supports unencrypted HTTP, cookies lacking `Secure` can be sent over the network in observable form.

`Secure` does not replace full HTTPS deployment. Applications must redirect HTTP to HTTPS, use HSTS appropriately, avoid mixed content, and ensure login, callback, and logout endpoints all operate over HTTPS. Check auxiliary hostnames and legacy paths as well.

### 3.2. HttpOnly

`HttpOnly` prevents JavaScript from reading the cookie via `document.cookie` and standard cookie APIs. This attribute is valuable for session cookies because it reduces the likelihood of an XSS payload directly extracting the session value.

However, `HttpOnly` does not eliminate XSS. Malicious script can still issue requests to the application inside the browser, and the browser still automatically attaches matching cookies. Thus, an actor can perform actions within the user's session without reading the cookie value. Prevent XSS with output encoding, appropriate sanitization, Content Security Policy, and input controls; protect sensitive actions with authentication and permission checks.

### 3.3. SameSite

`SameSite` controls cookie transmission in certain navigation and cross-site request contexts. Note that "site" differs from "origin": two subdomains can be distinct origins yet share the same site under browser scheme and registrable-domain rules. `SameSite` is also not synonymous with CORS.

Three common values:

| Value | General behavior | Use cases |
|---|---|---|
| `Strict` | Restricts sending cookies on cross-site navigations | Sensitive sessions or areas that do not need state preserved across external links |
| `Lax` | Allows cookies on certain safe top-level navigations while restricting many other cross-site requests | Common balanced default for web session cookies |
| `None` | Allows cookies in cross-site contexts when other conditions are met; must be paired with `Secure` | Embedded integrations or cross-site flows with clear necessity |

If `SameSite` is omitted, many modern browsers default to behavior close to `Lax`, though details can vary across browsers and versions. Always specify the desired value explicitly. `SameSite=Lax` is not complete CSRF protection: certain top-level navigations still carry cookies, and same-site vulnerabilities or special flows still require assessment.

When using `SameSite=None`, set `Secure` and verify behavior in target browsers. Browser privacy policies may restrict third-party cookies regardless of application settings.

### 3.4. `__Host-` and `__Secure-` prefixes

Some browsers support prefix rules to enforce stricter cookie guarantees:

- Cookies prefixed with `__Secure-` must be set from a secure context and carry the `Secure` attribute.
- Cookies prefixed with `__Host-` must be set from a secure context, carry `Secure`, set `Path=/`, and omit `Domain`. This forces host-only scope in prefix-supporting browsers.

For primary web application session cookies, `__Host-` helps reduce the risk of a subdomain setting a same-named cookie with a broad `Domain` scope. Example:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefixes provide defense in depth; they do not replace checking domains, subdomains, access permissions, and how servers handle duplicate cookie names. Verify whether target browsers enforce prefix rules.

### 3.5. Partitioned

The `Partitioned` attribute is supported by some browsers for partitioned cookies, often called CHIPS. Cookies are keyed by top-level site context, allowing embedded services to maintain per-site state without sharing a single third-party cookie across all sites. When used, cookies require `Secure`.

This is an architectural option for certain embedded integrations, not a universal default. Verify browser support, login flows, logout flows, and compatibility requirements. Do not use `Partitioned` to replace authentication, authorization, or CSRF defenses.

## 4. Cookies and login session management

Authentication cookies usually hold a session identifier or token capable of proving user authority. If an actor obtains this value and the server accepts it, the actor can operate within that session as the legitimate user. Hence, session cookies are security assets that must be inventoried and protected like credentials.

### 4.1. Designing session cookie values

Prefer random opaque values containing no readable identifiers or permissions. Values must be generated by a cryptographic random number generator with sufficient entropy to be unpredictable. The server stores corresponding session state and verifies each request.

Do not place passwords, personal data, admin privileges, or secrets inside cookies merely because values can be encrypted or signed. Encryption and signatures protect confidentiality or integrity in certain designs, yet they do not prevent a stolen bearer token from being replayed.

If storing JWTs in cookies, still verify signatures, allowed algorithms, issuer, audience, expiration, and required claims. Define revocation strategies or appropriately short lifetimes. Storing a JWT in a cookie does not eliminate CSRF because browsers still attach cookies automatically.

### 4.2. Creating and rotating session IDs

After successful user login, the application should issue a new session ID rather than retaining a pre-login session identifier. Rotate sessions upon privilege escalation, re-authentication for critical actions, or risk events per policy. This mitigates session fixation, where an attacker induces a victim to use a session identifier known to the attacker.

Login workflows should verify:

1. Pre-login sessions are invalidated or separated from authenticated state.
2. A new, unpredictable session ID is issued after successful authentication.
3. New cookies are set with appropriate security attributes.
4. The server binds the session to user, creation time, expiration, and required risk attributes.
5. Upon logout, the server revokes the session; clearing the browser cookie is merely supplementary.

### 4.3. Expiration, logout, and revocation

Enforce both idle timeouts and absolute timeouts server-side. Browser cookie expiration does not guarantee the server-side session record is revoked; conversely, the server can reject a session even if the cookie persists in the browser.

At logout, the server must invalidate the session ID or delete corresponding session state. Responses may send an empty cookie with matching `Path` and `Domain` to instruct the browser to delete it. If the original cookie used a different scope, clearing at a new scope may fail to remove the old cookie.

Events such as password changes, permission revocations, account locks, suspected session hijacking, or risk shifts may require revoking active sessions. Define whether revocation is global or per-device and document the decision.

## 5. What risks do cookies introduce?

### 5.1. Cookie theft and session hijacking

If a session cookie leaks, attackers can replay its value to hijack the victim's session. Common leakage paths include:

- Unencrypted HTTP connections or misconfigured TLS.
- XSS or malicious scripts reading cookies lacking `HttpOnly`.
- Compromised user devices, browser extensions, or servers.
- Cookies or tokens logged into access logs, analytics, error reports, screenshots, or support tickets.
- Overly broad `Domain` scope causing multiple apps or subdomains to receive the cookie.
- Cookies exposed in URLs, source code, telemetry, or improper sharing channels.

Mitigations include HTTPS and HSTS, `Secure`, `HttpOnly`, host-only scope where feasible, reasonable lifetimes, random session IDs, server-side revocation, and keeping cookie values out of logs. On suspected session compromise, revoke affected sessions, inspect access logs, and review performed actions.

### 5.2. Cross-Site Request Forgery (CSRF)

Browsers can automatically send cookies to matching websites even when requests are triggered from another page. An attacker can lure a logged-in user into opening a page or clicking a link that triggers state-changing requests to the target application. If the application relies solely on cookies for authentication without verifying user intent, forged requests may succeed.

Commonly combined defenses include:

- Session-bound CSRF tokens or properly designed synchronizer/double-submit mechanisms.
- `SameSite=Lax` or `Strict` per business flow, and `SameSite=None` only with explicit cross-site justification.
- `Origin` or `Referer` checks on state-changing requests where appropriate.
- Requiring custom headers or appropriate content types for browser APIs.
- Never using GET for state-changing operations.
- Re-authentication or secondary confirmation for sensitive actions.

CORS is not a standalone CSRF defense. CORS primarily controls whether cross-origin JavaScript can read responses; it does not prevent all cross-site requests from being sent. `HttpOnly` cookies likewise do not prevent CSRF because browsers still attach them automatically.

### 5.3. Session fixation

Session fixation occurs when an application accepts and continues using a session ID already known to or controlled by an attacker, even after the victim logs in. The attacker can reuse that ID to hijack the authenticated session. Issue fresh IDs after login, privilege elevation, and re-authentication; reject session IDs not validly issued by the server.

### 5.4. Cookie tossing and duplicate cookie names

A subdomain can attempt to set a cookie with a broad `Domain` attribute to influence requests sent to the parent domain or sibling subdomains. If applications share cookie names, a cookie set from a subdomain can collide with a host-only cookie or another scoped path cookie. Requests may carry multiple cookie pairs with identical names; ordering and server-side parser behavior can vary.

This is a form of cookie tossing or cookie shadowing. If the application picks the wrong value, an actor can cause auth errors, overwrite state, or exploit inconsistent parsing logic. Defenses:

- Prefer host-only cookies and avoid broad `Domain` unless sharing is required.
- Use distinct cookie names per application and purpose.
- Use `__Host-` prefixes for sensitive cookies where appropriate.
- Avoid duplicate cookie names across varying Paths or Domains.
- Handle duplicate cookie names deterministically without relying on incidental order.
- Separate applications of differing trust levels onto distinct hostnames or registrable domains when architecture permits.

### 5.5. Leakage from improper scope configuration

A cookie setting `Domain=example.test` can be sent to many subdomains. If a subdomain hosts a vendor tool, test environment, or less-hardened app, shared cookies widen the attack surface. Setting `Path` too broadly can similarly send cookies to more endpoints than needed.

Cookies are not isolated by port. Two HTTP services on the same hostname running on different ports can fall within the same domain/path cookie scope and attributes. Therefore, never use ports to isolate cookies across applications of differing trust levels.

### 5.6. Cookie exposure via logs, caches, and integrations

`Cookie` and `Set-Cookie` headers can be captured by reverse proxies, WAFs, APMs, logging pipelines, request-replay tools, or analytics platforms. Storing raw values turns those systems into repositories of hijackable session tokens.

Never log raw cookie values or session tokens. When event correlation is needed, use hashed session identifiers or non-authenticating references. Review redaction policies across proxies, APMs, error tracking, and support tools.

For personalized content or responses containing user data, CDN and reverse proxy caching must be evaluated so one session's response is never served to another user. Design cache keys, `Cache-Control`, and bypass rules around data sensitivity. Do not assume that merely having a cookie causes every intermediary cache to behave safely.

## 6. Designing secure cookies for web applications

For standard authentication session cookies, a baseline configuration might be:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

This configuration provides:

- Omitting `Domain`, making the cookie host-only.
- `Path=/`, enabling application-wide use on the host.
- `Secure`, restricting transmission to HTTPS.
- `HttpOnly`, blocking JavaScript from reading the value directly.
- `SameSite=Lax`, reducing many cross-site cookie transmission scenarios.
- `__Host-` prefix, enforcing corresponding constraints in supporting browsers.

This is a reference configuration, not a rigid formula. If an application requires cross-site cookies, `SameSite=None; Secure` may be needed, paired with CSRF defenses and checks against browser third-party cookie policies. If a cookie supports "remember me" functionality, evaluate long lifetimes, revocation capability, and lost-device risks.

Additional design principles:

1. Create cookies only for explicit purposes; avoid redundant or unused cookies.
2. Avoid storing sensitive data directly in cookies when an opaque session ID suffices.
3. Use `Secure` and `HttpOnly` for authentication session cookies.
4. Set `SameSite` explicitly based on actual login and integration flows.
5. Keep `Domain` scope narrow; do not share cookies domain-wide unnecessarily.
6. Set appropriate lifetimes and manage sessions server-side.
7. Rotate session IDs after login and privilege changes.
8. Maintain session revocation, logout handling, and incident response for suspected leaks.
9. Pair with CSRF tokens, origin checks, and secondary confirmation for sensitive actions.
10. Redact cookies in logs, telemetry, error reports, and test artifacts.

## 7. Building a cookie inventory in the web attack surface

Inventorying cookies helps teams know what state the application stores and where those values are sent. The inventory should cover cookies created by the application, reverse proxies or CDNs, integrated vendors, and related subdomains.

Evidence can be collected from:

- `Set-Cookie` headers in responses for login, logout, session refresh, and business flows.
- `Cookie` headers in requests across diverse browser flows.
- Browser Developer Tools in authorized test environments.
- Source code, middleware, session frameworks, reverse proxy configs, and API gateways.
- WAFs, CDNs, load balancers, identity providers, and third-party services.
- Automated checks on cookie attributes in development/staging environments.

For each cookie, record at minimum:

| Field | Required content |
|---|---|
| Cookie name | Cookie name; never store real session values in the inventory |
| Issuing component | Application, framework, proxy, CDN, IdP, or third party |
| Purpose | Session, authentication, CSRF, preference, analytics, or load balancing |
| Domain scope | Host-only or explicit `Domain`; subdomains receiving the cookie |
| Path | Applied path |
| Secure / HttpOnly | Status of both attributes and justification if absent |
| SameSite | `Strict`, `Lax`, `None`, or undeclared |
| Lifetime | Session cookie, `Max-Age`, or `Expires` |
| Partitioned | Whether partitioned cookies are used and target browser support |
| Data | Value type: opaque ID, token, preference, or other; no real secrets |
| Related endpoints | Flows creating, reading, refreshing, and deleting the cookie |
| Risks and controls | CSRF, XSS, domain scope, logging, caching, and mitigations |
| Ownership | Application team and security owner |
| Evidence | Redacted responses, configs, and verification timestamp |

Example inventory with real values redacted:

| Cookie | Purpose | Configuration | Notes |
|---|---|---|---|
| `__Host-session` | Login session | Host-only, Path `/`, Secure, HttpOnly, SameSite Lax | Primary auth cookie; requires server-side timeout and revocation |
| `csrf_token` | CSRF protection | Secure, Path `/`, SameSite Lax; not HttpOnly if design requires JS to read token | Verify token mechanism and request matching |
| `ui_language` | Store language preference | Host-only, 30-day lifetime, no sensitive data | May be persistent if users expect saved preference |
| `analytics_id` | Analytics | Depends on vendor and consent policy | Review purpose, lifetime, data sharing, and privacy requirements |

Examples illustrate categorization only. Actual attributes must be verified from application responses and configurations. CSRF cookies follow varied patterns; never add or remove `HttpOnly` without understanding how the framework reads and verifies tokens.

## 8. Cookie review and verification workflow

### Step 1: Define application scope and flows

List hostnames, subdomains, applications, environments, and flows that may create or consume cookies: login, SSO, OAuth/OIDC callbacks, refresh tokens, logout, checkout, upload, dashboards, and embedded integrations. Identify third parties that may set cookies or receive requests containing cookies.

### Step 2: Capture Set-Cookie and Cookie headers

Use test environments to record responses and requests. Exercise login, logout, session refresh, and valid cross-site flows. Redact all cookie values before saving evidence; keep only names, attributes, endpoints, and necessary metadata.

A single response may contain multiple `Set-Cookie` headers. Do not fold these headers into a comma-separated string in tooling because the `Expires` attribute can contain commas and improper folding corrupts parsing. Keep each header distinct during collection and inspection.

### Step 3: Evaluate scope and attributes

Inspect `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, lifetime, and `Partitioned`. Distinguish authentication cookies from preference cookies and third-party cookies. Look for duplicate cookie names, overly broad `Domain` values, auth cookies missing `Secure`/`HttpOnly`, or persistent cookies with unusually long lifetimes.

### Step 4: Evaluate session and CSRF flows

Verify whether session IDs rotate after login, sessions are revoked on logout, lifetimes are enforced server-side, and state-changing actions have appropriate CSRF protection. Verify same-site, cross-site, and SSO integration flows within authorized scope.

### Step 5: Check subdomains and cookie collisions

Review applications across subdomains, shared-`Domain` cookies, colliding names, and differing paths. Assess whether a lower-trust subdomain could set cookies affecting the primary app. Prefer host-only cookies and `__Host-` prefixes for sensitive cookies where suitable.

### Step 6: Inspect logging, caching, and third parties

Verify raw cookie values never appear in logs, APM, error tracking, tickets, or replay data. Verify CDNs/reverse proxies do not cache personalized content for the wrong users. Review third-party cookies for purpose, lifetime, consent policy, and sharing scope.

### Step 7: Document findings and verify after remediation

Link each finding to cookie name, hostname, endpoint, attributes, business flow, owner, and redacted evidence. After changes, re-collect headers and verify login, logout, SSO, CSRF, and business flows work as intended.

## 9. Example: shared session cookies across subdomains

Suppose an organization runs three applications:

- `app.example.test`: customer portal.
- `admin.example.test`: administrative interface.
- `preview.example.test`: content preview environment managed by the content team.

If the customer portal sets a session cookie with `Domain=example.test`, the cookie can be sent to all three matching hosts. If `preview` has looser code or operational controls, it becomes part of the session cookie exposure surface. An XSS flaw on a subdomain or the ability to set same-named cookies increases abuse risk.

A safer design can use host-only cookies per application, distinct cookie names, and `__Host-` for sensitive sessions. If SSO is needed, use controlled identity-federation flows, exact redirect URIs, and short-lived tokens rather than sharing raw session cookies domain-wide. Admin apps can reside on a separate domain or sit behind a separate access layer depending on architecture.

Conceptual diagram:

```mermaid
flowchart TD
    Browser["User browser"]
    Browser --> App["app.example.test"]
    Browser --> Admin["admin.example.test"]
    Browser --> Preview["preview.example.test"]
    App --> AppSession["Host-only session cookie"]
    Admin --> AdminSession["Host-only admin cookie"]
    Preview --> PreviewCookie["Dedicated preview cookie"]
    App -. "SSO via redirect flow and short-lived tokens" .-> IdP["Identity Provider"]
    Admin -. "SSO via redirect flow and short-lived tokens" .-> IdP
```

The diagram only illustrates host-scoped cookie separation and conceptual SSO flows. Concrete implementations must specify IdP domains, callbacks, token lifetimes, `state`/nonce, and session revocation procedures.

## 10. Common mistakes

- **Setting Secure without HttpOnly:** session cookies remain readable by JavaScript if XSS occurs.
- **Assuming HttpOnly prevents all XSS impact:** malicious script can still issue requests carrying cookies.
- **Using SameSite as the sole CSRF defense:** evaluate tokens, `Origin`/`Referer`, and business workflows too.
- **Setting Domain to the entire parent domain unnecessarily:** exposes cookies to more subdomains than needed.
- **Using Path to isolate applications:** `Path` is not a trustworthy authorization or security boundary.
- **Using ports to separate cookies:** cookies are not isolated by port.
- **Failing to rotate session IDs after login:** can enable session fixation.
- **Only deleting browser cookies on logout:** server-side sessions may remain valid.
- **Making persistent cookies overly long-lived:** widens the replay window for stolen values.
- **Logging Cookie headers:** creates another storage location where bearer tokens can leak.
- **Assuming CORS prevents CSRF:** CORS does not replace CSRF protection.
- **Skipping CDN, IdP, and third-party cookies:** misses a substantial portion of the web attack surface.

## 11. Self-check

1. What is the difference between a host-only cookie and a cookie with `Domain=example.test`? When should each be chosen?
2. Why does `HttpOnly` reduce direct cookie theft yet fail to prevent all XSS-driven actions?
3. How does `SameSite=Lax` help reduce CSRF and why are additional controls still needed?
4. Why should session IDs be rotated upon successful login and revoked server-side at logout?
5. An application has two cookies with the same name but different `Path` or `Domain`. What risks can arise when the server parses requests?
6. Why should a session cookie not be shared across all subdomains merely to simplify login?
7. Which fields should appear in an inventory so another team can verify cookies without storing secret values?

Answering these questions lets you treat cookies as part of the web attack surface: identifying which cookies carry authority, understanding the scope within which browsers send them, assessing session and CSRF risks, checking protective attributes, and maintaining an evidence-backed inventory. Effective cookie management connects to session design, access control, application hardening, logging, and change tracking across the web system.
