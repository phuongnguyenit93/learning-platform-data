# HttpOnly, Secure, SameSite Cookies and Domain, Path Scope

## 1. What Role Do Cookies Play in Storing and Transmitting JWTs?

Cookies are a mechanism for storing name/value pairs in the browser and automatically sending matching cookies with requests to the server. An application may place a JWT inside a cookie so the browser sends the token automatically when calling APIs. This is convenient for web applications, yet it changes the security model: **browsers attach cookies automatically**, so the system must control cookie transmission scope and Cross-Site Request Forgery (CSRF) risks.

Common attributes serve distinct roles:

- `HttpOnly` restricts JavaScript from reading the cookie via APIs such as `document.cookie`.
- `Secure` instructs the browser to send the cookie only over a secure channel, typically HTTPS.
- `SameSite` controls whether the cookie is sent in same-site versus cross-site contexts.
- `Domain` specifies the host or group of hosts allowed to receive the cookie.
- `Path` restricts the request paths to which the browser sends the cookie.

These attributes do not replace JWT signatures, claims checks, or authorization. They govern how the browser stores and transmits the cookie. The server must still verify the JWT for issuer, audience, expiration, token type, and access policy.

This lesson belongs to the **Storage and Transport** chapter of the **Security - JSON Web Token (JWT)** module. Its scope focuses on browser cookies and using cookies to transport JWTs; the content is general and independent of Java or any framework.

## 2. How Are Cookies Created and Sent?

### 2.1. Server Sends Set-Cookie

The server creates a cookie via the `Set-Cookie` response header:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-access_token=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Content-Type: application/json
~~~

The browser processes the header and stores the cookie. When a subsequent request matches the host, path, expiration, `Secure`, and `SameSite` conditions, the browser automatically adds the header:

~~~http
GET /api/profile HTTP/1.1
Host: app.example.com
Cookie: __Host-access_token=<JWT>
~~~

The `Cookie` header carries only the name and value. The attributes `HttpOnly`, `Secure`, `SameSite`, `Domain`, and `Path` are not sent back in requests; they are metadata used by the browser to decide whether to transmit the cookie.

### 2.2. Attributes Should Be Set Server-Side

Security attributes should be set by the server in `Set-Cookie`. Do not rely on JavaScript to upgrade a cookie after it has been stored:

- JavaScript cannot add `HttpOnly` to an existing script-created cookie.
- Cookies created by JavaScript cannot have the `HttpOnly` attribute.
- `Secure` and `SameSite` can be specified in certain client-side APIs, but security policies should be enforced consistently by the server.
- A client cannot arbitrarily set cookies for an unrelated domain.

### 2.3. Cookies Do Not Verify JWTs

The browser merely stores and transports the value. It does not verify the JWT's signature, issuer, audience, or permissions. Cookies can be deleted, expired, replayed, or modified by a client.

If a cookie contains a tampered JWT, the server must reject it during signature verification. Never trust claims simply because the value arrived in a familiarly named cookie.

## 3. HttpOnly: Restricting JavaScript from Reading Cookies

### 3.1. Meaning of HttpOnly

When a cookie has the `HttpOnly` attribute, the browser blocks JavaScript cookie APIs such as `document.cookie` from reading its value:

~~~http
Set-Cookie: __Host-access_token=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The goal is to reduce the chance of JavaScript extracting bearer tokens directly from cookies. This is particularly useful when an application suffers from a Cross-Site Scripting (XSS) vulnerability.

### 3.2. HttpOnly Does Not Stop XSS from Performing Actions

`HttpOnly` **does not eliminate XSS** and does not prevent malicious code running in the application's origin from sending requests to the server. The browser still automatically attaches matching cookies, even when requests are initiated by same-origin JavaScript.

If an attacker executes JavaScript on the page:

- They may not be able to read the `HttpOnly` cookie directly.
- They can still call APIs on behalf of the user inside the compromised browser.
- They can read API response data accessible to the current page.
- They can perform actions permitted to the user if the API lacks additional safeguards.

`HttpOnly` limits direct token theft, but XSS must still be prevented through output encoding, proper sanitization, Content Security Policy, and script source controls.

### 3.3. HttpOnly Does Not Prevent CSRF

CSRF exploits the browser's automatic transmission of cookies; the attacker does not need to read the cookie value. An external site can cause the victim's browser to send a request to the logged-in application, and matching cookies may be attached automatically.

Therefore, JWT cookies should combine an appropriate `SameSite` setting with CSRF defenses for state-changing operations. Never treat `HttpOnly` as a CSRF protection.

### 3.4. When to Use HttpOnly?

For cookies holding access tokens or refresh tokens used for authentication, `HttpOnly` should normally be enabled. If the frontend needs to read the token with JavaScript to set an `Authorization` header manually, an `HttpOnly` cookie does not fit that usage; reconsider the storage architecture and risk model rather than disabling `HttpOnly` by default.

## 4. Secure: Sending Cookies Only Over a Secure Channel

### 4.1. Meaning of Secure

A cookie with the `Secure` attribute is sent by the browser only over a channel deemed secure, typically HTTPS:

~~~http
Set-Cookie: __Host-access_token=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This reduces the risk of tokens being transmitted in cleartext over HTTP. For authentication cookies, production should use HTTPS end-to-end, including connections between proxies and applications according to the threat model.

### 4.2. Secure Does Not Encrypt Cookies in Every Storage Location

`Secure` governs browser transmission conditions, not encryption of the cookie value at every layer:

- It does not turn a JWT into secret data inside the browser.
- It does not stop anyone with device or browser profile access from reading stored data with appropriate tools.
- It does not protect a token if the server writes it into logs.
- It does not replace TLS, key management, or JWT signatures.

A JWS-formatted JWT still has a decodable payload because Base64URL is encoding, not encryption. Do not place passwords, secret keys, or unnecessary sensitive data in claims.

### 4.3. Do Not Use Authentication Cookies Over HTTP

Do not configure authentication cookies without `Secure` in production merely to support HTTP. Redirect HTTP to HTTPS at the edge, enable HSTS appropriately, and ensure authentication cookies are set only over secure connections.

In local development, special browser behavior for `localhost` can differ from production. Do not infer from cookies working on `localhost` that production can omit `Secure`.

### 4.4. Secure and Reverse Proxies

If TLS terminates at a reverse proxy/load balancer, ensure:

- Browsers connect over HTTPS to the proxy.
- The proxy forwards to upstreams over a channel protected per the threat model.
- The application trusts scheme/HTTPS headers only from trusted proxies.
- Clients cannot spoof forwarded headers to trick the application into issuing non-`Secure` cookies.
- Test the actual `Set-Cookie` headers received by the browser.

## 5. SameSite: Controlling Cookies in Cross-Site Contexts

### 5.1. What Does SameSite Control?

`SameSite` indicates whether the browser sends a cookie when a request originates from a different site context. This attribute provides a CSRF mitigation layer because attackers on another site usually cannot cause the browser to attach the cookie to every request type.

Three common values:

- `Strict`: sends the cookie only in same-site contexts per browser rules.
- `Lax`: allows certain safe top-level cross-site navigations; restricts cookies in many other cross-site requests.
- `None`: allows the cookie to be sent in cross-site contexts; modern browsers require `Secure` alongside it.

### 5.2. Comparing Strict, Lax, and None

| Value | Same-Site Request | Cross-Site Top-Level Navigation | Cross-Site Subresource/XHR/Fetch | Requires Secure |
| --- | --- | --- | --- | --- |
| Strict | Sent if other cookie conditions pass | Normally not sent on initial navigation from another site | Not sent | Not required by this value itself; production auth cookies should still be Secure |
| Lax | Sent if other conditions pass | May be sent with safe methods per Lax rules | Normally not sent | Not required by this value itself |
| None | Sent if other conditions pass | May be sent | May be sent | Required in modern browsers |

Exact rules depend on standards and browser implementations. Default behavior when `SameSite` is omitted and compatibility exceptions in some browsers should not serve as application policy. Always declare the intended value explicitly.

### 5.3. SameSite Strict

`Strict` maximally restricts cookie sending when users navigate from another site to the application. For instance, if a user clicks a link from a search engine to the application, a `Strict` cookie might not be sent on the initial navigation request.

This can affect:

- Login flows through an identity provider.
- Callbacks or redirects from external systems.
- Email links opening pages that require logged-in state.
- Cross-site navigation experiences.

`Strict` fits scenarios with very high cross-site restriction requirements where the application accepts the UX/integration trade-off, or where the cookie is strictly for same-site flows.

### 5.4. SameSite Lax

`Lax` is often a balanced choice for session or authentication cookies in first-party web applications. Cookies are sent in same-site contexts and certain safe-method top-level cross-site navigations, while generally withheld from cross-site iframes, subresources, or fetch requests.

Do not rely on `Lax` as the sole CSRF defense for every endpoint. State-changing operations must use appropriate HTTP methods and additional CSRF protections per the threat model.

Some browsers default to `Lax` when `SameSite` is omitted and may apply compatibility exceptions. Applications should explicitly set `SameSite=Lax` rather than relying on defaults.

### 5.5. SameSite None

`None` permits cookies to be sent in cross-site contexts when other conditions are met. This may be required for apps embedded in iframes on other sites, certain cross-domain login architectures, or integrations needing cookies on cross-site requests.

~~~http
Set-Cookie: __Secure-session=<value>; Path=/; Secure; HttpOnly; SameSite=None
~~~

Modern browsers require `SameSite=None` cookies to include `Secure`. Some browsers or privacy modes may block third-party cookies under their own policies; `SameSite=None` does not guarantee third-party cookies will always be stored or sent.

When choosing `None`, apply stricter CSRF assessment and add CSRF tokens, `Origin`/`Referer` checks, or other suitable controls.

### 5.6. Same-Site Does Not Equal Same-Origin

An origin consists of scheme, host, and port. A site is determined by the browser's schemeful site and registrable domain rules. Two subdomains such as `app.example.com` and `api.example.com` can be same-site while still being two distinct origins.

This matters because:

- `SameSite` may allow cookies on requests between subdomains of the same site.
- Same-origin/CORS policies still apply separately per origin.
- A controlled or compromised subdomain can pose risks to other subdomains if cookies are shared via `Domain`.

Do not treat `SameSite` as an isolation boundary between subdomains of the same site.

## 6. Domain: Which Hosts Receive the Cookie?

### 6.1. Host-Only Cookies When Domain Is Omitted

If the server omits the `Domain` attribute, the browser creates a **host-only cookie**. The cookie is sent only to the exact host that set it.

~~~http
Set-Cookie: __Host-session=<value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A host-only cookie is sent to the host that set it, e.g., `app.example.com`, and is not automatically sent to `api.example.com` or `admin.example.com`.

This is generally the safer choice because it minimizes the number of hosts receiving the cookie. If subdomain sharing is not required, omit the `Domain` attribute.

### 6.2. Domain Cookies Shared Across Subdomains

If `Domain=example.com` is set, the cookie can be sent to that domain and matching subdomains:

~~~http
Set-Cookie: shared-session=<value>; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie can be sent to `example.com`, `app.example.com`, `api.example.com`, and `admin.example.com`. It is not sent to non-matching domains like `example.net` or an invalid parent domain.

### 6.3. Risks of Broadening Domain

Sharing cookies across all subdomains expands the trust scope. If one subdomain has a vulnerability, suffers DNS takeover, hosts user-controlled content, or runs a weakly secured application, a domain-wide cookie increases blast radius.

Risks include:

- The cookie is sent to more hosts than necessary.
- Untrusted subdomains can receive domain-wide cookies on requests.
- Subdomains can attempt to set same-named cookies at other domain/host scopes, causing cookie tossing or name collisions.
- A compromised subdomain can impact another application's login or session flows.

Do not set `Domain=.example.com` hoping it adds extra protection. A leading dot provides no special security mechanism; modern browsers normalize and domain-match values according to standard rules.

### 6.4. Limitations of Domain

Browsers prevent a host from arbitrarily setting cookies for domains that are not valid parent domains of it. Cookies also cannot be set for public suffixes such as `com` or other entries on the browser's public suffix list.

The `Domain` attribute does not scope by port. Applications running on different ports of the same host can share matching cookies; do not use ports to establish cookie security boundaries.

### 6.5. When Is Domain Needed?

Use `Domain` only when there is an explicit requirement to share cookies across subdomains and every receiving host has been evaluated. If multiple applications need shared login state, consider an SSO/redirect flow via an identity provider instead of broadening a sensitive cookie across the entire domain.

## 7. Path: Which Paths Receive the Cookie?

### 7.1. Path Matching

The `Path` attribute restricts the request paths for which the browser sends the cookie:

~~~http
Set-Cookie: access_token=<JWT>; Path=/api/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie can be sent to matching paths like `/api/profile` or `/api/orders`, and is not sent to non-matching paths such as `/admin`.

If `Path` is omitted, the browser derives a default-path from the request path that set the cookie. Therefore, declare `Path` explicitly to avoid scope depending on cookie-creation context.

### 7.2. Path Is Not a Security Boundary

Do not use `Path` to isolate applications or stop same-origin scripts from accessing other resources:

- `Path` is not a same-origin isolation mechanism.
- Same-origin JavaScript can access resources at other paths; `Path` primarily controls cookie transmission.
- Another application on the same host should not be treated as safe merely because a cookie has a distinct `Path`.
- The server must still authenticate and authorize every endpoint.

Cookie RFCs warn that `Path` is not a reliable security mechanism for cookie isolation. To isolate applications, use separate hosts/origins and appropriate host-only cookies.

### 7.3. How to Choose Path?

For application-wide session cookies, `Path=/` is typically appropriate. For cookies used only in one area, restricting `Path` can reduce unnecessary cookie transmission to endpoints that do not need it, though it must not be relied upon as the sole security control.

The `__Host-` prefix mandates `Path=/`, so it cannot be combined with a narrower `Path`. This is an intentional trade-off to strengthen host-only guarantees.

## 8. Cookie Prefixes: __Host- and __Secure-

### 8.1. The __Secure- Prefix

A cookie whose name begins with `__Secure-` must be set from a secure context and include the `Secure` attribute per supporting browser prefix rules:

~~~http
Set-Cookie: __Secure-session=<value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The prefix prompts browsers to enforce extra conditions when accepting the cookie. It does not require host-only by itself and can still use `Domain` if configured.

### 8.2. The __Host- Prefix

A `__Host-` cookie must satisfy these conditions:

- Has the `Secure` attribute.
- Has `Path=/`.
- Has no `Domain` attribute.
- Is set from a secure origin per cookie prefix rules.

Example:

~~~http
Set-Cookie: __Host-access_token=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
~~~

This prefix helps prevent cookies from being set by subdomains with a broad `Domain` or different `Path` in browsers enforcing prefixes. It is a strong choice for host-only authentication cookies when `Path=/` is acceptable.

### 8.3. Prefixes Do Not Replace Policy

Prefixes are only an additional check in supporting browsers. The server must still verify the JWT, check issuer/audience/expiry/token type, apply CSRF protection, and control cookie issuance sources. Never rely on a cookie's name to conclude its value is trustworthy.

## 9. Combining Attributes for JWTs

### 9.1. First-Party Cookies for Web Applications

A common configuration for short-lived access tokens:

~~~http
Set-Cookie: __Host-access_token=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
~~~

Meaning:

- `__Host-`: enforces `Secure`, host-only, and `Path=/`.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `Secure`: browser sends only over secure channels.
- `SameSite=Lax`: restricts many cross-site requests while still supporting certain top-level navigations.
- `Max-Age=900`: browser retains the cookie for up to 15 minutes from receipt unless deleted or replaced.

This is a directional example, not a universal configuration for every login flow. Verify callbacks, SSO, cross-site navigation, and actual CSRF policies.

### 9.2. Cookies Requiring Cross-Site Transmission

If the architecture genuinely requires cookies on cross-site requests:

~~~http
Set-Cookie: __Secure-session=<value>; Path=/; Secure; HttpOnly; SameSite=None
~~~

This example uses `__Secure-` to denote a `Secure` cookie while still permitting `Domain` if necessary. Browsers may block third-party cookies under privacy policies, so test across supported browsers and modes.

`SameSite=None` requires explicit CSRF defenses, such as properly implemented synchronizer tokens or signed/session-bound double-submit cookies, combined with `Origin`/`Referer` checks where appropriate and disallowing state-changing GET requests.

### 9.3. Access Tokens and Refresh Tokens

If storing access tokens and refresh tokens in cookies:

- Use distinct cookie names.
- Consider host-only and `Path` tailored to the endpoints needing each token.
- Refresh tokens typically have longer lifetimes and higher sensitivity; enforce rotation, reuse detection, and revocation by design.
- Do not let refresh tokens be sent to every endpoint if unnecessary.
- Do not treat `Path` as security isolation; endpoints must still validate the exact token type.
- Clear cookies on logout or session revocation using `Domain`/`Path` matching the original cookie.

Illustrative example:

~~~http
Set-Cookie: __Host-access=<access-jwt>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Set-Cookie: refresh_token=<refresh-jwt>; Path=/auth/refresh; Secure; HttpOnly; SameSite=Strict; Max-Age=2592000
~~~

In this example, the refresh cookie has a narrow `Path` and no `Domain`, but lacks the `__Host-` prefix because `Path` is not `/`. If `__Host-` is desired, `Path=/` must be used; in that case, server endpoints must still restrict where refresh tokens are accepted. `SameSite` selection must match real login/refresh flows.

## 10. Cookies and CSRF

### 10.1. Why Do Cookies Create CSRF Risk?

Browsers automatically attach cookies on matching requests. An attacker does not need to know the JWT to make the browser send a request. If the server relies solely on cookies for authentication without verifying request origin/intent, an attacker can trigger actions on the victim's behalf.

For example, an email-change endpoint accepts POST requests. If the browser sends the session cookie on a cross-site request and the server lacks CSRF protection, the action may execute even though the attacker cannot read the response.

### 10.2. SameSite Is a Defense Layer, Not the Complete Solution

`SameSite` reduces certain CSRF vectors, yet should not be the sole mechanism because of same-site flows across distinct-origin subdomains, `SameSite=None` cookies sent cross-site, business flows involving redirects/callbacks, and same-origin XSS still able to issue cookie-bearing requests.

### 10.3. Additional Measures

Depending on architecture, combine:

1. Session-bound CSRF synchronizer tokens.
2. Double-submit cookies designed against cookie injection, typically using signed or session-bound variants.
3. `Origin` and/or `Referer` verification for state-changing requests.
4. Fetch Metadata headers such as `Sec-Fetch-Site` as additional signals.
5. Never using GET for state-changing operations.
6. `SameSite` aligned with business requirements.
7. Re-authentication or additional confirmation for sensitive actions.

Do not treat CORS as complete CSRF protection. CORS primarily controls whether JavaScript can read cross-origin responses; it does not prevent all cross-site requests from being dispatched.

## 11. Cookie Lifecycle: Creation, Renewal, and Deletion

### 11.1. Max-Age and Expires

Two common lifetime attributes:

- `Max-Age`: cookie duration in seconds.
- `Expires`: expiration timestamp in HTTP date/time format.

If both are present, `Max-Age` takes precedence under modern cookie rules:

~~~http
Set-Cookie: __Host-access=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900; Expires=Wed, 16 Dec 2026 10:00:00 GMT
~~~

Avoid inadvertently giving the cookie a longer lifetime than the JWT. Even while the browser still holds the cookie, the server must reject expired JWTs.

### 11.2. Deleting Cookies

To delete a cookie, the server resends the cookie with the same name and matching `Domain`/`Path` scope, with an expired lifetime:

~~~http
Set-Cookie: __Host-access=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

If the original cookie specified a `Domain` or a different `Path`, the deletion command must match that scope. Cookies with the same name but different `Path` or `Domain` may otherwise remain.

### 11.3. Duplicate Cookie Names

Browsers may store multiple cookies with the same name across different `Path` or `Domain` scopes. The `Cookie` header may contain multiple same-named pairs; transmission order should never be relied upon as a security selection mechanism.

Servers should avoid configuring duplicate cookie names across overlapping scopes. If duplicate cookie names arrive that the parser cannot disambiguate cleanly, reject authentication rather than arbitrarily picking the first or last value.

## 12. Cookie Size and JWT Transport

### 12.1. JWTs Can Make Cookies Large

A JWT consists of a header, payload, and signature; when placed in a cookie, its value is sent in the `Cookie` header of every matching request. Oversized cookies can exceed browser storage limits, bloat request headers, get rejected by proxies/CDNs/servers, or increase bandwidth because the token is sent repeatedly.

Cookie size limits vary across browsers and infrastructure. Do not rely on a single fixed number; test end-to-end and keep JWTs compact.

### 12.2. Do Not Store Excessive Data in JWTs

Include only claims necessary for verification and access decisions. Avoid embedding full user profiles, large payloads, secret data, or overly long permission lists.

If a JWT grows large due to numerous claims, consider reference tokens/introspection or server-side session state rather than trying to raise cookie size limits.

### 12.3. The Cookie Header Carries No Attributes

When a browser sends a request, the server receives a header like:

~~~http
Cookie: __Host-access=<JWT>; preference=compact
~~~

The server cannot infer from this header whether the original cookie had `HttpOnly`, `Secure`, `SameSite`, `Domain`, or `Path`. Those attributes are never sent in requests. Configure them where cookies are issued and inspect `Set-Cookie` headers in the browser during diagnostics.

## 13. Process for Selecting Cookie Attributes

### 13.1. Design Questions

Before issuing a JWT in a cookie, answer:

1. Is the cookie needed for a single host only, or must it be shared across subdomains?
2. Is the cookie genuinely required in cross-site contexts?
3. Does the frontend need to read the token directly in JavaScript?
4. Does the cookie apply to the whole app or only a subset of endpoints?
5. Which CSRF defenses are in place?
6. Is the token short and small enough to travel in request headers?
7. Are rotation, logout, revocation, and scope-matched cookie deletion implemented?

### 13.2. Decision Tree

~~~mermaid
flowchart TD
    A[Choose how to store JWT via cookie] --> B{Does JavaScript need to read the token?}
    B -->|No| C[Set HttpOnly]
    B -->|Yes| D[Re-evaluate architecture and XSS exposure]
    C --> E{Used on a single host only?}
    E -->|Yes| F[Host-only, omit Domain; consider __Host-]
    E -->|No| G[Set narrowest Domain needed and evaluate subdomains]
    F --> H{Needs cross-site sending?}
    G --> H
    H -->|No| I[Choose Strict or Lax]
    H -->|Yes| J[SameSite=None; Secure and CSRF protection]
    I --> K[Choose Path and lifetime]
    J --> K
    K --> L[Test browser, gateway, and verifier]
~~~

### 13.3. Reference Configurations

| Requirement | Configuration to Consider | Conditions to Verify |
| --- | --- | --- |
| First-party app, single host | Host-only, HttpOnly, Secure, SameSite=Lax, Path=/ | CSRF for state-changing requests |
| Strong cross-site restriction | SameSite=Strict | Whether redirect/SSO impact is acceptable |
| Cross-site cookie needed | SameSite=None; Secure; HttpOnly | CSRF, third-party cookie policies, and browser support |
| Strong host-only auth cookie | `__Host-` prefix, Secure, HttpOnly, Path=/, no Domain | `Path` must be `/` |
| Cookie needed for one endpoint only | Narrower `Path` if helpful | `Path` is not a security boundary |
| Subdomain cookie sharing | `Domain=parent domain` | All subdomains fall within an appropriate trust boundary |

## 14. Complete Examples and Analysis

### 14.1. First-Party Access Token Cookie

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-access_token=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
~~~

Analysis:

- Host-only cookie, not shared with subdomains.
- JavaScript cannot read the JWT directly.
- Browser sends the cookie only over secure channels.
- `Lax` mitigates many cross-site cookie transmissions.
- 15-minute cookie lifetime; the JWT must still include `exp` and the server must verify it.
- `Cache-Control: no-store` prevents unnecessary caching of responses containing sensitive data; it is a response cache policy, not a replacement for cookie flags.

### 14.2. Cookie for Cross-Site Flows

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Secure-sso_state=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=None; Max-Age=300
Cache-Control: no-store
~~~

This example illustrates a cookie required in a cross-site flow. The `sso_state` value can be a random state bound to the login transaction, not necessarily a JWT. When using `None`, proper CSRF/state/nonce validation must be enforced and browser third-party cookie policies tested.

### 14.3. Domain-Wide Cookie

~~~http
Set-Cookie: shared_session=<value>; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This cookie extends to matching subdomains. Before deploying, verify that every host receiving the cookie belongs to the same trust boundary. If only one application needs the cookie, omit `Domain` to create a host-only cookie.

## 15. Common Misconceptions

**"HttpOnly prevents XSS."** False. It restricts JavaScript from reading the cookie, yet XSS can still send requests on the user's behalf.

**"Secure encrypts the JWT in the cookie."** False. `Secure` governs sending cookies over secure channels; it does not encrypt JWT payloads or stored data everywhere.

**"SameSite=Lax completely eliminates CSRF."** False. It reduces many cross-site requests but does not replace CSRF protection for all apps and flows.

**"Same-site means same-origin."** False. Two subdomains can be same-site while having different origins.

**"A broader Domain is more convenient and has no security impact."** False. Cookies are sent to more subdomains, expanding the trust scope.

**"Path=/admin prevents scripts on other paths from using the cookie."** False. `Path` primarily controls browser cookie sending, not security isolation between paths.

**"If a cookie is HttpOnly, the server can trust its value."** False. Clients can still send stale, forged, or modified cookies; JWTs must still be verified.

**"SameSite=None can be used without Secure."** False in modern browsers; `None` requires `Secure`.

**"When the cookie expires, the JWT has definitely expired."** False. Cookie lifetime and JWT `exp` are independent mechanisms; the server must always check `exp`.

## 16. Self-Check Questions

1. What does `HttpOnly` prevent and what does it not prevent when a page has XSS?
2. How does `Secure` control cookie transport? Why is it not JWT encryption?
3. How do `SameSite` `Strict`, `Lax`, and `None` differ?
4. Why does `SameSite=None` require `Secure`?
5. Distinguish between same-site and same-origin using an example of two subdomains.
6. What type of cookie is created when `Domain` is omitted? Which hosts receive it?
7. Which hosts does `Domain=example.com` extend cookie scope to, and what risks does it create?
8. Why is `Path` not a security isolation mechanism?
9. Which conditions does the `__Host-` prefix require?
10. Why do JWT cookies still need CSRF protection despite `HttpOnly` and `SameSite=Lax`?
11. When deleting a cookie, why must the original `Domain` and `Path` match?
12. Can the server tell whether an original cookie had `HttpOnly` or `SameSite` solely from the request `Cookie` header?

## 17. Standards and References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookies, `Domain`, `Path`, `Secure`, `HttpOnly`, and cookie lifecycles.
- [RFC 6265bis — Cookies: HTTP State Management Mechanism (Internet-Draft)](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): modern updates on `SameSite`, cookie prefixes, and cookie handling.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): reference for how browsers handle cookie attributes.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF mitigations and limitations of `SameSite`.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): managing session cookies and security attributes.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification and risks during token usage.
