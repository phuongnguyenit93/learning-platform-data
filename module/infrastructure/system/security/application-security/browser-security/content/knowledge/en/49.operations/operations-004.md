# Cookie policy review: auditing and operating cookies safely

Cookies are part of the security boundary between the browser and web applications. Servers use cookies to maintain sessions, remember preferences, personalize experiences, or support analytics. A misconfigured cookie can widen the scope allowing a subdomain to receive a session, cause credentials to be sent over HTTP, let JavaScript read a session, or permit cross-site requests to trigger unintended actions.

A cookie policy review is the activity of inventorying and evaluating all cookies set by the application, subdomains, CDNs, identity providers, and integrated services. The review must answer which cookies need to exist, who sets them, in which contexts the browser sends them, what data or privileges they represent, how long they live, and how they are revoked upon logout or during an incident.

This lesson walks through the operational process of building an inventory, choosing Domain/Path and Secure, HttpOnly, and SameSite attributes, using cookie prefixes, managing expiration and session rotation, controlling CSRF, handling third-party/partitioned cookies, addressing privacy/consent, rolling out changes safely, and testing in real browsers.

## Learning objectives

After this lesson, you will be able to:

- Inventory cookies by domain, path, purpose, owner, and lifetime.
- Distinguish host-only cookies from Domain cookies and understand subdomain impact.
- Choose Secure, HttpOnly, SameSite, and cookie prefixes based on the threat model.
- Understand the limitations of Path, SameSite, and HttpOnly.
- Evaluate Max-Age, Expires, session renewal, logout, and session rotation.
- Detect duplicate cookie names, cookie tossing, and overly broad Domain configurations.
- Combine cookie policy with CSRF tokens, Origin validation, and Fetch Metadata.
- Assess third-party cookies, CHIPS/Partitioned cookies, and browser privacy controls.
- Review cookie consent, data minimization, and retention.
- Plan rollouts, monitoring, rollbacks, and regression testing.

## 1. What is a cookie policy review?

A cookie policy is the set of rules defining which cookies are permitted, for what purposes, and with which security attributes. A review is not just inspecting a single `Set-Cookie` header on one response. An application may receive cookies from multiple components:

- Web applications and API backends.
- Identity providers or SSO systems.
- Reverse proxies, load balancers, and gateways.
- Subdomains serving documentation, media, or static assets.
- Payment, analytics, experimentation, or customer support integrations.
- Service Workers or frontend scripts triggering cookie-setting endpoints.

Each component may issue cookies with different Domains, Paths, expirations, and flags. Without an inventory, operations teams struggle to tell which cookies are critical sessions, which are obsolete, and which belong to third parties.

### 1.1 Goals of a review

A thorough review must determine:

1. Each cookie has a clear business purpose and accountable owner.
2. Cookies are scoped to the smallest possible host/domain and path.
3. Sensitive cookies use appropriate Secure, HttpOnly, and SameSite attributes.
4. Lifetimes and rotation match the risk level.
5. State-changing flows have CSRF protection.
6. Third-party and analytics cookies comply with privacy policy.
7. Obsolete cookies are removed and sessions can be revoked.
8. Real browsers transmit cookies as designed.
9. Policy changes have rollout, observability, and rollback plans.
10. Test evidence and approvers are documented.

### 1.2 Cookies are not mere stored data

Cookies are automatically attached by the browser to requests matching domain, path, secure context, and SameSite rules. This is a key distinction from values manually attached by frontend code in headers.

If a cookie represents a session, the browser may send it when the user visits another site that initiates a request to the application. Therefore, cookie authentication creates CSRF risk and must be designed alongside request validation, not merely by toggling a flag.

### 1.3 Review scope

The review should cover:

- Cookies set by first-party hosts.
- Cookies shared across subdomains.
- Session and refresh/session continuation cookies.
- Cookies supporting CSRF or security state.
- Preference, consent, and localization cookies.
- Analytics, advertising, and experimentation cookies.
- Cookies from identity providers, payment providers, or support widgets.
- Cookies in production, staging, and local development.

Do not infer cookie behavior from names alone. Verify via response headers, browser storage, and live request flows.

## 2. Building a cookie inventory

The inventory is the source of truth for reviewing, approving, and tracking changes. Every cookie needs an owner and purpose. Cookies lacking an identifiable owner or no longer in use are candidates for investigation and removal.

### 2.1 Fields to record

| Field | Information to record |
|---|---|
| Cookie name | Exact case-sensitive name |
| Issuing component | Application, gateway, IdP, or vendor |
| Owner | Accountable team/service |
| Purpose | Session, CSRF, preference, analytics, etc. |
| Data class | Credential, pseudonymous ID, preference, PII, etc. |
| Host/Domain | Host-only or Domain attribute |
| Path | Request path scope |
| Secure | Whether HTTPS is required |
| HttpOnly | Whether JavaScript can read it |
| SameSite | Strict, Lax, None, or default behavior |
| Partitioned | Whether partitioned storage is used |
| Lifetime | Session, Max-Age, or Expires |
| Rotation/revocation | How it is rotated and revoked |
| Consent/legal basis | Processing basis under privacy policy |
| Dependencies | Which flows require the cookie |
| Evidence | Response/header/browser test confirming behavior |

### 2.2 Example inventory

| Cookie | Purpose | Domain scope | Flags | Lifetime | Owner |
|---|---|---|---|---|---|
| __Host-session | Login session | Host-only | Secure, HttpOnly, SameSite=Lax, Path=/ | Server session: 30 min idle, 8 hr absolute (example policy) | Identity/API |
| csrf_token | CSRF defense | Host-only | Secure, SameSite=Strict or Lax per flow, not HttpOnly if double-submit needs JS read | Matches session | Web platform |
| locale | UI language | Host-only | Secure, SameSite=Lax | 180 days | Frontend |
| consent_state | Privacy choice | Host-only | Secure, SameSite=Lax | Per retention policy | Privacy |
| analytics_id | Usage analytics | Per vendor contract | Depends on purpose and consent | Per privacy policy | Analytics |

The table above is an illustrative fixture. Do not copy these lifetimes/flags verbatim for every application. Session and CSRF cookies must be designed around the real authentication architecture.

### 2.3 Detecting unmanaged cookies

Compare three sources:

- Cookies observed in response headers and browser storage.
- Cookies declared in code/config and dependency inventories.
- Cookies approved in the policy/privacy register.

Investigate cookies appearing only in production, ownerless cookies, cookies whose names change per build, unrecorded vendor cookies, and legacy cookies still issued after a feature was removed.

### 2.4 Cookie name collisions

Two components may set cookies with the same name but different Domain or Path values. Browsers can send multiple pairs with the same name in a single Cookie header; server frameworks may select or parse them differently.

Do not assume cookie names are globally unique across the browser. Inventories must record scope, and backends should avoid designs that depend on duplicate cookie ordering. Use namespaced names or host prefixes for critical session cookies.

## 3. Domain, host-only, and Path

Domain and Path determine which requests can carry a cookie. Overly broad scoping can send credentials to unnecessary subdomains.

### 3.1 Host-only cookies

If `Set-Cookie` omits the `Domain` attribute, the browser stores the cookie bound strictly to the issuing host. Example:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If the response came from `app.example.test`, this host-only cookie is sent only to that host, not automatically sent to `api.example.test` or `www.example.test`.

This is usually the best choice for sessions: avoid sharing credentials with other subdomains unless there is an explicit architectural need.

### 3.2 Domain cookies

Example:

~~~http
Set-Cookie: session=opaque-value; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A Domain cookie allows matching hosts in the domain tree to receive the cookie, including subdomains under cookie domain-matching rules. This may be needed in legacy architectures, but expands the trust boundary.

If a subdomain is weak, taken over, or runs an app managed by another team, a broad Domain cookie increases the risk of cookie leakage or overwriting. Do not set Domain on a parent domain merely to share sessions across hosts; evaluate SSO or dedicated token exchange flows instead.

### 3.3 Leading dots in Domain make no difference

In modern cookies, a leading dot on Domain such as `.example.test` adds no extra semantics compared to `example.test`. Browsers apply domain matching rules; never rely on a leading dot as a security measure.

Public suffixes such as `com` or shared hosting suffixes are disallowed as ordinary Domain attributes across tenants. Browsers reject Domain attributes matching public suffixes.

### 3.4 Path is a transmission filter, not a security boundary

Example:

~~~http
Set-Cookie: admin_session=value; Path=/admin; Secure; HttpOnly; SameSite=Strict
~~~

Path limits which matching request paths carry the cookie. However, Path does not isolate cookies like a security sandbox between applications on the same host. Another application on the same host may still issue matching requests or read cookies through browser mechanisms depending on the scenario.

Do not rely on Path to separate two applications with different trust levels. Use distinct hosts/origins and separate sessions whenever a security boundary is needed.

### 3.5 Cookies are not isolated by port

Cookies have no Port attribute. Applications running on different ports of the same hostname share cookie space according to Domain/Path/Secure rules.

If two services share a host on different ports, do not treat ports as a boundary protecting session cookies. Use separate hostnames when cookie isolation is required.

### 3.6 Reviewing domain scope

For each sensitive cookie, ask:

- Can `Domain` be removed to make it host-only?
- Is a Path other than `/` needed, and why?
- Are any subdomains managed by external vendors or other teams?
- Are there legacy subdomains, CNAMEs, or unmaintained test services?
- Do same-named cookies across different Paths/Domains create ambiguity?
- Is the cookie sent to static asset or upload hosts that do not need sessions?

Prefer narrow scoping and expand only for documented architectural requirements.

## 4. Cookie security attributes

Flags determine over which connections the browser sends a cookie, whether JavaScript can read it, and which cross-site requests may carry it.

### 4.1 Secure

Cookies marked `Secure` are sent only over secure channels, typically HTTPS:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Session cookies and cookies containing sensitive data must use `Secure` in production. If TLS terminates at a reverse proxy, configure trusted proxies properly so the framework recognizes that the original request was HTTPS; never infer secure state from arbitrary client-supplied headers.

`Secure` does not encrypt cookie values in browser storage and does not prevent someone controlling the browser from viewing them. It protects cookies in transit against insecure HTTP transmission.

### 4.2 HttpOnly

`HttpOnly` prevents JavaScript from accessing cookies through APIs such as `document.cookie`:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Use `HttpOnly` for session identifiers and credentials that JavaScript does not need to read. If the frontend needs a CSRF token or preference, design a dedicated cookie/endpoint with minimal privileges and data.

`HttpOnly` does not hide cookies from a user controlling the device and browser profile. Local users can still inspect cookies in browser storage tools; the flag's purpose is to stop page scripts from reading values via cookie APIs.

`HttpOnly` reduces the chance of XSS directly exfiltrating session cookies, yet XSS can still perform authenticated actions within the page's session, read accessible DOM/APIs, or alter content. It does not replace CSP, output encoding, or CSRF protection.

### 4.3 SameSite

`SameSite` controls whether browsers send cookies in certain cross-site contexts. Three primary values:

| Value | General behavior | Use case |
|---|---|---|
| Strict | Sent only in same-site contexts | Cookies not needed when users navigate from external sites |
| Lax | Permits same-site and certain safe top-level cross-site navigations | Practical default for many web sessions |
| None | Permits cookies in cross-site contexts if allowed by browser policy | Required for SSO/embed/third-party flows |

Example:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

When using `SameSite=None`, modern browsers require `Secure`. Cookies omitting `SameSite` follow browser defaults, usually similar to `Lax` though implementation nuances exist. Policies should set `SameSite` explicitly rather than relying on defaults.

### 4.4 Site is not the same as origin

An origin consists of scheme, host, and port. A site in the SameSite model is based on scheme and registrable domain per public suffix rules. Thus two different subdomains can be cross-origin yet still same-site.

For example, `https://app.example.test` and `https://uploads.example.test` are distinct origins but can belong to the same site. SameSite does not automatically block requests from a compromised sibling subdomain. Therefore, Origin validation, CSRF tokens, authorization, and subdomain isolation remain necessary.

### 4.5 SameSite does not replace CSRF protection

SameSite is an important mitigation, not a standalone defense:

- Business flows may require top-level cross-site navigations or SSO.
- Same-site subdomains may not be blocked by SameSite.
- Browsers, embedded webviews, and older versions may behave differently.
- Certain navigational requests can still carry cookies under `Lax`.
- Same-site XSS can issue authenticated requests.

For state-changing requests, use anti-CSRF tokens or equivalent controls, check Origin/Referer where appropriate, and apply Fetch Metadata as defense-in-depth. Never use GET for state-changing actions.

### 4.6 Unsupported or irrelevant attributes

Do not invent custom cookie attributes assuming browsers will enforce them. Browsers ignore unrecognized attributes. Attributes such as `Domain`, `Path`, `Expires`, `Max-Age`, `Secure`, `HttpOnly`, `SameSite`, and `Partitioned` must be used according to standards and actual browser support.

Cookies do not have CORS, CSP, or Port attributes. Never add such names into `Set-Cookie` expecting browsers to enforce security boundaries.

## 5. Cookie prefixes: browser-enforced constraints

Cookie prefixes are naming conventions enabling browsers to enforce extra conditions when accepting cookies. They help prevent misconfigurations, especially for session cookies.

### 5.1 __Secure-

A cookie named with `__Secure-` must be set from a secure origin and carry the `Secure` attribute in prefix-supporting browsers:

~~~http
Set-Cookie: __Secure-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The prefix helps browsers reject attempts to set a same-named cookie over HTTP or without `Secure`. It does not enforce `HttpOnly`, `SameSite`, or `Path`.

### 5.2 __Host-

The `__Host-` prefix enforces stricter constraints:

- Must be set from a secure origin.
- Must include `Secure`.
- Must include `Path=/`.
- Must not include `Domain`.

Example:

~~~http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Because `Domain` is omitted, the cookie is pinned to the host that set it. This is generally the strongest choice for session cookies when the architecture supports HTTPS and `Path=/`.

### 5.3 Browsers without prefix support

Prefixes provide browser-side enforcement when supported. Servers must still emit proper flags, validate requests, and protect sessions. Never treat prefixes as server-side validation or skip browser compatibility testing.

### 5.4 Reviewing prefixes and legacy cookies

When renaming a session cookie to `__Host-session`:

1. Verify every host that genuinely needs the session.
2. Confirm the application uses HTTPS and `Path=/`.
3. Identify the `Domain`/`Path` of the old cookie.
4. Issue the new cookie and migrate authentication flows.
5. Revoke or delete the old cookie using its exact scope.
6. Test duplicate cookies and rollback.
7. Remove legacy compatibility code after the migration window.

Never issue the new cookie while leaving the old cookie valid indefinitely.

## 6. Expiry, lifetime, and session lifecycle

Cookie lifetime is part of session policy. A cookie expiring in the browser does not automatically invalidate the server-side session immediately; conversely, a server-side session may be revoked while the browser still holds the old cookie.

### 6.1 Session cookies

Without `Max-Age` or `Expires`, a cookie is a browser session cookie. However, browsers can restore sessions upon reopening depending on session restore settings. Never assume session cookies are always wiped when a window closes.

### 6.2 Max-Age and Expires

Example using `Max-Age`:

~~~http
Set-Cookie: preference=compact; Path=/; Max-Age=2592000; Secure; SameSite=Lax
~~~

Or `Expires`:

~~~http
Set-Cookie: preference=compact; Path=/; Expires=Tue, 22 Dec 2026 09:00:00 GMT; Secure; SameSite=Lax
~~~

`Max-Age` specifies lifetime in seconds; `Expires` specifies an expiration timestamp. If both appear, `Max-Age` takes precedence under cookie processing rules.

Do not set long lifetimes on session credentials merely to avoid user re-login. Define idle timeouts, absolute timeouts, reauthentication for sensitive actions, and revocation requirements.

### 6.3 Idle timeout and absolute timeout

- Idle timeout: the session expires after a period of inactivity.
- Absolute timeout: the session expires after a maximum duration since creation, regardless of activity.
- Reauthentication: require fresh authentication before high-risk actions such as changing email, changing passwords, or managing MFA.

Cookie `Max-Age` does not enforce idle timeouts automatically. The server must track session activity and expiration; the client cookie only carries the session identifier.

### 6.4 Session rotation

Rotate session identifiers after events that change trust level:

- Successful login.
- Privilege elevation or role switching.
- Completing MFA or step-up authentication.
- Changing passwords or recovering an account.
- Transitioning from an anonymous session to an authenticated session.

Rotation mitigates session fixation and prevents continued use of pre-authentication identifiers. Revoke the old session on the server and avoid accepting both simultaneously beyond policy limits.

### 6.5 Logout and revocation

Logout must invalidate the session at the server or identity provider, then instruct the browser to delete cookies using matching scopes.

Example deleting a host-only cookie:

~~~http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

To delete a cookie set with a specific `Domain`/`Path`, the response must target that exact name and scope. Cookies with the same name under another `Path` or `Domain` may persist.

Deleting a cookie in the browser does not revoke stolen copies of that cookie. Server-side revocation is essential on logout or incident response.

### 6.6 Changing cookie names or scopes

When migrating a Domain cookie to host-only or changing Path, browsers may hold both old and new cookies. The migration plan must define:

- Whether the server accepts the old cookie.
- How the new cookie is issued and verified.
- How old cookies are deleted per `Domain`/`Path`.
- The transition window.
- How clients still sending old cookies are detected.
- Migration completion criteria and rollback.

Do not change scope without expiring the old cookie; duplicate names can cause server parsers to pick the wrong session.

## 7. Cookie tossing, duplicate names, and session integrity

Cookie tossing refers to scenarios where a host/subdomain sets cookies with colliding names or broad scopes, causing the application to receive multiple same-named cookies or unexpected values.

### 7.1 Same-named cookies across multiple scopes

A browser may send:

~~~http
Cookie: session=host-value; session=domain-value
~~~

The `Cookie` header does not carry `Domain`/`Path` metadata for each pair for the server to reliably distinguish them. Frameworks/parsers may select first, last, or return a list. Differing behavior across proxies, frameworks, and applications creates ambiguity.

Avoid generic session cookie names when multiple apps share a domain. Use appropriate prefixes, host-only cookies, and well-defined parsers.

### 7.2 Untrusted subdomains

If an application lets users create subdomains, serves untrusted content, or has CNAMEs pointing to external vendors, a compromised subdomain can threaten parent-domain cookies when cookies are broadly shared.

Mitigations:

- Use host-only cookies for sessions.
- Avoid `Domain` attributes on parent domains unless required.
- Isolate user-generated content on a separate registrable domain.
- Remove unused DNS/CNAME records.
- Monitor for subdomain takeover and cookie name collisions.
- Use the `__Host-` prefix for sessions when prerequisites are met.

### 7.3 Cookie parsing must be unambiguous

Servers should:

- Know how their parser handles duplicate names.
- Reject requests containing duplicate session cookies when ambiguity affects authentication.
- Never select a session based on incidental ordering.
- Never log cookie values when reporting duplicates.
- Test across CDNs, reverse proxies, and frameworks.
- Ensure gateways do not normalize or reorder cookies in ways that alter meaning.

### 7.4 Cookies are not for storing large data

Cookies are resent on matching requests, increasing bandwidth and risking header size limits across browsers, proxies, and servers. Keep cookies small—typically opaque identifiers or brief preferences. Do not store full profiles, granular permissions, or large business payloads in cookies without clear justification.

## 8. Cookies and CSRF protection

Cookie authentication causes browsers to attach credentials automatically per cookie rules. Attackers can abuse a victim's browser to issue requests to a logged-in application if the server does not validate request origin and user intent.

### 8.1 Separating read requests from state-changing requests

CSRF is most dangerous when requests cause side effects:

- Changing email, password, or MFA.
- Initiating/transferring funds or placing orders.
- Modifying permissions, addresses, or payment details.
- Performing administrative actions.
- Creating API keys or granting integration access.

Use semantically accurate HTTP methods and endpoints. `GET`/`HEAD` must never perform state-changing actions. If `GET` causes side effects, browser navigation and prefetching can trigger unintended actions.

### 8.2 Anti-CSRF tokens

With session cookies, servers can use properly designed synchronizer token or double-submit cookie patterns. Tokens must be bound to the session/context, unpredictable, verified server-side, and never treated as a replacement for authentication.

In a double-submit pattern, account for cookie scope, token binding, and cookie injection/tossing attacks. A CSRF cookie may omit `HttpOnly` if frontend scripts must read it to populate a header, while the session cookie should remain `HttpOnly`. Never allow a CSRF token to act as a standalone credential.

### 8.3 Checking Origin and Referer

For state-changing requests, the server can validate `Origin` against an allowlist of scheme/host/port. If `Origin` is absent, policy may check `Referer` according to the threat model and environment.

- Parse URLs with a standard parser, never substring matching.
- Match origins exactly; reject hosts with spoofed suffixes.
- Handle `null`/missing `Origin` with an explicit policy.
- Never trust headers injected by untrusted proxies/clients.
- Keep allowlists short and managed.

Origin validation complements CSRF tokens; never use it as authorization.

### 8.4 Fetch Metadata

Headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` provide the server with additional signals about request context. For example, an application can reject certain state-changing requests bearing `Sec-Fetch-Site: cross-site`.

This is a supplemental defense layer. Maintain fallbacks for browsers not sending Fetch Metadata and avoid breaking approved SSO/payment flows.

### 8.5 SameSite in a CSRF strategy

- `Lax` is usually a reasonable baseline for many web app session cookies.
- `Strict` suits cases where cookies are unnecessary on cross-site navigations, though it can impact deep links/SSO.
- `None` should be used only when cross-site cookies are required and must be paired with `Secure`.
- Cookies omitting `SameSite` depend on browser defaults; set it explicitly.

Test login, logout, redirects, payment callbacks, and external links before switching between `Strict`/`Lax`/`None`. SameSite does not eliminate the need to protect state-changing endpoints.

### 8.6 CORS is not a CSRF defense

CORS primarily governs whether cross-origin JavaScript can read responses and whether browsers send preflights for non-simple requests. HTML forms and simple requests can still reach the server.

Never rely on the browser blocking response reads to protect side-effecting actions. The server must authenticate requests and enforce CSRF checks independently.

## 9. Third-party cookies and partitioned cookies

Third-party cookies may be required for SSO, payments, embedded applications, or widgets. Browser privacy controls increasingly restrict third-party cookies, so flows depending on them must be reviewed for both security and reliability.

### 9.1 First-party vs. third-party context

Cookies are evaluated relative to the visited top-level site and the request/resource site. When a user visits a vendor site directly, the vendor's cookie is first-party; when the vendor is embedded via iframe/script on another site, that cookie is third-party.

Browsers may block, partition, or require special access mechanisms depending on privacy settings, browser version, and user choice. Never assume third-party cookies are always sent.

### 9.2 SameSite=None; Secure

A cookie needed in cross-site contexts typically must declare:

~~~http
Set-Cookie: vendor_session=value; Path=/; SameSite=None; Secure; HttpOnly
~~~

This configuration does not guarantee browser acceptance. Browsers can still block third-party cookies per policy or user settings. Test in target browsers and provide alternatives such as top-level redirects, authorization code flows, or backend APIs.

### 9.3 Partitioned cookies and CHIPS

Partitioned cookies (CHIPS) allow cookies in third-party contexts to be partitioned per top-level site in supporting browsers. For example, a vendor widget embedded on two different websites receives separate partitioned cookies rather than sharing one global third-party cookie.

Example:

~~~http
Set-Cookie: __Host-widget-session=value; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
~~~

Browsers supporting CHIPS key the partition by top-level site. Partitioned cookies still require valid flags and scopes; they do not bypass user privacy settings and are not supported by every browser.

### 9.4 Storage Access API and embedded flows

Some browsers offer the Storage Access API so embedded content can request unpartitioned storage access under specific conditions. The flow may require user gestures or permission prompts. Never design login/payment flows that depend on this permission without a fallback.

### 9.5 SSO and identity providers

Review IdP cookies across actual redirect steps:

1. The user initiates login from the first-party app.
2. The browser navigates to the IdP.
3. The IdP sets its session cookie.
4. The IdP redirects back to the callback with an authorization response.
5. The backend exchanges the code for tokens via a back channel.
6. The application sets its first-party session cookie.

Prefer appropriate authorization code flows with protocol-required `state`/`nonce`/PKCE and first-party application sessions. Avoid relying on silent iframe logins if browser privacy policies may block third-party cookies.

### 9.6 Cookies from payment and embedded vendors

Do not allow vendor cookies to carry broad Domains reaching the application's parent domain. Separate origins, embed only required scripts/iframes, restrict permissions, and verify data contracts. When a vendor is retired, remove the integration and verify old cookies are no longer issued.

## 10. Privacy, consent, and data minimization

Cookie policy reviews must evaluate both security and privacy. Cookies can serve as direct or pseudonymous identifiers and enable behavioral profiling when combined with other data.

### 10.1 Purpose classification

Common categories:

- Strictly necessary: sessions, load balancing, or security state needed to provide user-requested functionality.
- Preferences: language, theme, or display choices.
- Analytics: usage and quality measurement.
- Advertising/targeting: tracking or ad personalization.
- Third-party functionality: chat, video, payment, or social embeds.

Classification must be based on actual purpose and applicable law, not cookie names alone. An analytics cookie does not automatically become strictly necessary simply because the product team wants metrics.

### 10.2 Consent before setting non-essential cookies

In jurisdictions requiring consent, non-essential cookies and equivalent technologies must follow proper consent workflows. Consent must be recorded, modifiable/withdrawable, and propagated to relevant vendors.

Legal requirements vary by country, data type, and purpose. Work with privacy/legal owners to define lawful bases, banners, retention, and proof of consent; this technical lesson does not substitute for legal advice.

### 10.3 Consent state is also data to protect

Cookies storing consent choices should:

- Store minimal state without unnecessary personal profiles.
- Have clear lifetimes and policy versions.
- Update when vendor/purpose lists change.
- Not be arbitrarily overwritten by scripts to enable tracking.
- Be respected across all relevant subdomains/apps as designed.
- Support handling consent withdrawal.

Do not share one parent-domain consent cookie across multiple subdomains with differing purposes and owners without assessment.

### 10.4 Data minimization and retention

Store only necessary identifiers. Set expirations grounded in purpose—never infinite expiries. When the purpose ends, stop issuing and delete the cookie in the right scope. For analytics, minimize granularity and retention per privacy policy.

### 10.5 Cookie banners do not replace technical policy

A consent banner does not make cookies secure if session cookies lack `Secure`/`HttpOnly` or analytics scripts transmit unauthorized data. Conversely, proper cookie flags do not prove valid consent. Review both layers: browser enforcement and privacy governance.

## 11. Cookie policy review operational workflow

Reviews should be repeatable processes with clear owners, evidence, and decisions. A single manual sweep in DevTools is insufficient to prove all cookies are managed.

### 11.1 When is a review required?

Conduct a review:

- Before releasing new authentication/session flows.
- When adding subdomains or changing domains, CDNs, or reverse proxies.
- When integrating IdPs, payment providers, analytics, or embedded vendors.
- When changing `SameSite`, `Domain`, `Path`, `Secure`, `HttpOnly`, or lifetimes.
- When updating browser support or changing frontend architecture.
- After incidents involving CSRF, session theft, or cookie leakage.
- On the regular schedule of security/privacy governance.
- When a vendor changes its cookies, purposes, or retention.

### 11.2 Review steps

1. Define in-scope domains, subdomains, routes, and environments.
2. Collect cookies from `Set-Cookie` responses and browser storage.
3. Cross-check against source/config, vendor inventories, and privacy registers.
4. Identify owner, purpose, data class, and dependencies for each cookie.
5. Evaluate `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, prefixes, and `Partitioned`.
6. Evaluate expiry, idle/absolute timeouts, rotation, and revocation.
7. Evaluate CSRF, CORS, SSO, redirects, and embedded flows.
8. Audit consent, data minimization, and retention.
9. Build a test matrix across target browsers.
10. Record findings, severity, owner, due date, and evidence.
11. Approve exceptions with rationale, expiry, and accountable owner.
12. Track remediation and verify post-rollout.

### 11.3 Per-cookie decision template

| Review question | Decision to record |
|---|---|
| Is the cookie still needed? | Keep / Remove / Investigate |
| Is there a clear owner? | Accountable team and individual |
| Is the purpose approved? | Necessary / Preference / Analytics / Other |
| Does it contain credentials? | Yes/No and granted privileges |
| Minimal scope? | Host-only/Domain, Path |
| Appropriate flags? | Secure, HttpOnly, SameSite, Prefix, Partitioned |
| Reasonable lifetime? | Session/Max-Age/Expires and server timeout |
| CSRF controls in place? | Token/Origin/Fetch Metadata/other |
| Consent/retention covered? | Policy reference and expiry |
| Test evidence available? | Browser/version, request, expected/actual |
| Findings and remediation? | Severity, owner, due date |

### 11.4 Classifying findings

Prioritize by impact:

- Critical/High: session cookie lacking `Secure` on production HTTP paths; broad `Domain` allowing untrusted subdomains to receive sessions; fixable or non-revocable sessions; auth cookies sent in side-effecting cross-site flows without CSRF protection.
- Medium: non-explicit `SameSite`; cookies unneeded by JavaScript missing `HttpOnly`; cookie lifetimes exceeding policy; duplicate cookie names causing parser ambiguity.
- Low/Informational: preference cookies lacking clear owners; unused non-sensitive legacy cookies; inventory missing evidence or descriptions.

Final severity should consider exploitability, session privileges, exposure, browser behavior, and compensating controls. Never assign severity mechanically from a single flag.

## 12. Rolling out cookie policy changes

Changing cookie flags can impact login, SSO, payment callbacks, embedded content, and APIs. Never roll out directly to all users before mapping dependent flows.

### 12.1 Pre-change preparation

- List cookies and dependent consumers.
- Document current behavior using test accounts.
- Identify browser/OS/webview support.
- Assess impacts on redirects, iframes, subdomains, and cross-site requests.
- Prepare test cases for login/logout, MFA, refresh, and recovery.
- Define monitoring metrics: login failures, session churn, CSRF rejections, and callback errors.
- Prepare configuration rollback and old cookie cleanup.

### 12.2 Step-by-step rollout

Example migrating a session cookie from a Domain cookie to host-only with a prefix:

1. Confirm the session is only needed on one host.
2. Issue the new cookie under the host-only policy.
3. Update servers to read the new cookie and test duplicate names.
4. Revoke old sessions or enforce a bounded migration window.
5. Delete the old cookie matching its issued `Domain`/`Path`.
6. Monitor login, redirects, callbacks, and session errors.
7. End the compatibility window and remove legacy code.

Do not maintain two same-named session cookies across multiple scopes if server parsers handle them ambiguously.

### 12.3 Canary and rollback

Deploy by cohort or staging/canary where architecture permits. Monitor:

- Login success/failure rates.
- Session refresh/renewal failures.
- CSRF rejections by route and browser.
- SSO callback and payment callback failures.
- Counts of new vs. old cookies observed.
- Error rates and support tickets.

Rollback must restore a known-working policy without accidentally re-enabling insecure or overly broad `Domain` cookies. If credentials were compromised, rolling back flags does not replace revoking/rotating.

### 12.4 Inspecting Set-Cookie at the edge

Cookies can be altered by applications, gateways, proxies, or CDNs. Verify the final headers received by the browser, not just source configs. Ensure multiple `Set-Cookie` headers remain separate; never fold them into a single comma-separated header because `Expires` contains commas and cookie headers have distinct semantics.

### 12.5 Managing exceptions

If a flow requires `SameSite=None` or a broad Domain cookie, record:

- Business justification and specific flow.
- Cookie name, owner, and consumers.
- Resulting risks and compensating controls.
- Browser/third-party dependencies.
- Re-review date or exception expiration date.
- Approver.

Exceptions lacking expirations or owners frequently persist long after the dependency disappears.

## 13. Testing cookie policies in browsers

Testing must confirm cookies are set, stored, transmitted, and deleted properly in real flows. A valid `Set-Cookie` header on one response does not prove the browser sends the cookie on subsequent requests.

### 13.1 Inspecting Set-Cookie

Using a test environment:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=test-session; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Verify:

- The browser accepts the cookie.
- `Secure`, `HttpOnly`, and `SameSite` match policy.
- `Domain` is absent when using `__Host-`.
- `Path=/` when using `__Host-`.
- Response served over HTTPS.
- No duplicate cookie with the same name exists in another scope.

### 13.2 Inspecting outbound cookie requests

In the Network panel, check requests to matching hosts/paths:

- HTTPS requests carry cookies per policy.
- HTTP requests do not carry `Secure` cookies.
- Other hosts do not receive host-only cookies.
- Non-matching paths do not carry path-scoped cookies.
- Cross-site requests exhibit expected `SameSite` behavior.
- Credentialed fetches send cookies only per credentials mode and CORS policy.

Never copy real cookie values into reports. Record cookie names, scopes, flags, and sent/not-sent outcomes.

### 13.3 Testing CSRF

Set up two lab origins/sites and test:

1. Cross-site form POST to a state-changing endpoint.
2. Cross-origin fetch with a simple content type.
3. Fetch with `application/json` triggering a preflight.
4. Requests from a same-site sibling subdomain.
5. Top-level GET and POST navigations.
6. Requests missing CSRF tokens or with invalid `Origin`.

Confirm the server rejects invalid requests with zero side effects. Never conclude CORS prevented CSRF merely because JavaScript could not read the response.

### 13.4 Testing login and session lifecycle

- Login generates a new session identifier.
- Pre-login session IDs are no longer accepted when policy requires rotation.
- MFA/step-up updates session state properly.
- Idle and absolute timeouts are enforced server-side.
- Logout revokes the server-side session.
- Cookies are deleted using exact `Domain`/`Path`.
- Old tokens/cookies fail after revocation.
- Password reset or account recovery invalidates sessions per policy.

### 13.5 Testing browser privacy and embedded flows

Test across target browsers/settings:

- Third-party cookies enabled vs. blocked.
- Private browsing/tracking protection.
- Embedded iframes.
- SSO redirects and callbacks.
- Payment or identity providers.
- Partitioned cookies if using CHIPS.
- WebViews/mobile browsers if supported by the product.

Record browser/version, settings, and expected/actual outcomes. Do not assume one browser profile represents all users.

### 13.6 Testing cookie deletion and migration

Set cookies across multiple scopes in the lab, then send `Set-Cookie` expirations for each scope. Confirm old cookies disappear and servers do not receive duplicate session cookies. Test browsers still holding legacy cookies from prior versions.

### 13.7 Testing with curl

You can inspect `Set-Cookie` using:

~~~bash
curl -i https://app.example.test/login
~~~

`curl` does not fully simulate browser cookie jars, SameSite, third-party blocking, partitioning, or navigation contexts. Use browser automation or manual DevTools to verify real behavior.

## 14. Common operational mistakes

### 14.1 Using Domain cookies across all subdomains

Exposes sessions to unnecessary hosts. Prefer host-only cookies and SSO/token exchange when sharing identity.

### 14.2 Assuming Path creates a security boundary

Path only controls request matching. Separate applications with different trust levels using distinct hostnames/origins.

### 14.3 Omitting Secure

Cookies may be transmitted over HTTP on matching requests. Enforce HTTPS end-to-end and set `Secure` on sensitive cookies.

### 14.4 Omitting HttpOnly on sessions

JavaScript can read session cookies. Set `HttpOnly` whenever the frontend does not need to read credentials.

### 14.5 Using SameSite=None without Secure

Modern browsers reject this configuration. When cross-site cookies are truly required, pair both and test privacy controls.

### 14.6 Assuming SameSite replaces CSRF tokens

SameSite has limitations, notably sibling subdomains and navigational flows. Protect state-changing requests with independent CSRF controls.

### 14.7 Relying on browser cookie defaults

Defaults vary by browser/version and can change. Set `SameSite` explicitly and test compatibility.

### 14.8 Failing to rotate sessions after login

Session fixation can preserve an identifier known to an attacker. Issue a fresh session ID and revoke the old one after authentication/step-up.

### 14.9 Deleting cookies only on the client at logout

Stolen cookies remain usable while server sessions stay valid. Revoke server-side sessions and clear cookies in exact scopes.

### 14.10 Deleting cookies with the wrong Domain/Path

Old cookies persist or duplicate cookies cause bugs. Record scope in the inventory and send expirations matching exact name/domain/path.

### 14.11 Assuming parsers handle duplicates identically

Proxies and frameworks may pick different values. Define expected behavior, reject session ambiguity, and test end-to-end.

### 14.12 Failing to inventory third-party cookies

Vendors alter cookies or purposes without updating your policy. Review periodically, assign owners, and remove unused integrations.

### 14.13 Depending exclusively on third-party cookies

Browsers may block or partition them. Design top-level redirects, back-channel exchanges, or first-party flows with fallbacks.

### 14.14 Assuming a consent banner solves privacy

Consent UIs do not automatically restrain scripts and cookies. Enforce consent state across tag managers, frontends, backends, and vendor integrations.

## 15. Cookie policy review checklist

- [ ] Complete cookie inventory covering apps, gateways, IdPs, and vendors.
- [ ] Every cookie has an owner, purpose, data class, and consumer.
- [ ] Cookies without a valid purpose have been removed.
- [ ] Session cookies use `Secure` in production HTTPS.
- [ ] Session cookies use `HttpOnly` if JavaScript does not need to read them.
- [ ] `SameSite` is set explicitly per flow.
- [ ] `SameSite=None` is paired with `Secure` and has fallbacks when third-party cookies are blocked.
- [ ] Session cookies prefer host-only; `Domain` is used only with justification.
- [ ] Session cookies use the `__Host-` prefix when prerequisites are met.
- [ ] `Path` is not treated as a security boundary.
- [ ] Ports are not relied upon for cookie isolation.
- [ ] No duplicate session cookies create ambiguity.
- [ ] Cookie `Domain` does not span untrusted subdomains.
- [ ] Cookie expiration is appropriate; server enforces idle/absolute timeouts.
- [ ] Session IDs rotate after login and privilege changes.
- [ ] Logout/revocation invalidates sessions server-side.
- [ ] Legacy cookies are deleted using exact name, `Domain`, and `Path`.
- [ ] State-changing requests have CSRF protection.
- [ ] `Origin`/`Referer` and Fetch Metadata are evaluated appropriately.
- [ ] CORS is not treated as a CSRF defense.
- [ ] Third-party cookie and Partitioned/CHIPS flows have been tested.
- [ ] Consent, purposes, retention, and vendor sharing are approved.
- [ ] `Set-Cookie` headers verified at the final edge/browser.
- [ ] Rollouts have canary, monitoring, rollback, and owner.
- [ ] Browser test evidence exists for login, logout, SSO, CSRF, and expiration.

## 16. Hands-on exercises

Perform these on a lab domain you control using test accounts and synthetic cookies. Never test against another person's sessions.

### Exercise 1: Build a cookie inventory

Open a lab application and record all cookies from Application/Storage and Network `Set-Cookie` headers. Fill in name, owner, purpose, Domain, Path, flags, lifetime, and consumers. Flag cookies without a clear owner.

### Exercise 2: Host-only vs. Domain

Create two lab hosts under the same domain. Set one cookie without `Domain` and one `Domain` cookie on the parent domain. Observe which requests carry each cookie. Document risks when subdomains do not share the same trust level.

### Exercise 3: Secure, HttpOnly, and SameSite

Create test cookies with different flag combinations. Observe browser acceptance/rejection and outbound cookie behavior across HTTPS, HTTP, same-site, cross-site, and iframes. Do not use real sessions.

### Exercise 4: Cookie prefixes

Try issuing `__Host-session` with `Path=/`, `Secure`, and no `Domain`. Next, try invalid variants such as adding `Domain` or omitting `Secure` in the lab. Observe browser rejection per prefix support.

### Exercise 5: Session lifecycle

Create a test login/logout flow. Verify session ID rotation after login, server-enforced idle/absolute timeouts, and session revocation on logout. Replay the old cookie to confirm rejection.

### Exercise 6: Duplicate cookies and cookie tossing

In the lab, set cookies with the same name across different `Path` or `Domain` scopes. Inspect the `Cookie` header and server-side parser behavior. Verify the session endpoint rejects ambiguous cases.

### Exercise 7: CSRF and SameSite

Create another lab site and a sibling subdomain. Submit a cross-site form to a test endpoint with a simulated side effect. Compare `Strict`/`Lax`/`None` behavior, then enable CSRF tokens and Origin validation to verify unauthorized requests are blocked.

### Exercise 8: Third-party and partitioned cookies

Embed a lab widget across two top-level sites. Test behavior when third-party cookies are allowed, blocked, and when using `Partitioned` cookies in a supporting browser. Document fallbacks when storage access is unavailable.

### Exercise 9: Consent and vendor inventory

Create a mock analytics cookie. Confirm the cookie/script does not activate prior to consent when policy requires it; withdraw consent and verify tags/vendors stop processing and cookies are handled per policy.

### Exercise 10: Rollout tabletop

Simulate migrating a `Domain` cookie to host-only. Write a plan covering canary, migration, deleting old cookies, monitoring metrics, rollback, and exit criteria for the compatibility window.

## 17. Self-check questions

**1. How does a host-only cookie differ from a Domain cookie?**

A host-only cookie is sent only to the exact host that set it. A Domain cookie can be sent to matching hosts across the domain tree, widening the trust boundary.

**2. Is Path a security boundary?**

No. Path only affects request matching and does not isolate applications on the same host like a sandbox.

**3. What does Secure protect?**

It instructs the browser to send the cookie only over secure channels, typically HTTPS. It does not hide the cookie from someone controlling the browser.

**4. Does HttpOnly prevent all impacts of XSS?**

No. It blocks page JavaScript from reading the cookie directly, yet XSS can still act within the session and call APIs with the page's privileges.

**5. What does SameSite=None require?**

Modern browsers require `Secure`. Third-party cookies can still be blocked by privacy policies or user settings.

**6. What does the __Host- prefix require?**

The cookie must be set from a secure origin, include `Secure` and `Path=/`, and omit `Domain`.

**7. How do Max-Age and Expires differ?**

`Max-Age` is a duration in seconds; `Expires` is an expiration timestamp. When both are present, `Max-Age` takes precedence.

**8. Why must sessions be rotated after login?**

To avoid continuing to use a pre-authentication identifier and to mitigate session fixation.

**9. Does SameSite replace CSRF tokens?**

No. SameSite is a mitigation layer; state-changing endpoints still require CSRF controls per the threat model.

**10. Is deleting cookies in the browser enough on logout?**

No. You must revoke/invalidate the server-side session and delete cookies matching their exact `Domain`/`Path`.

**11. What problem do partitioned cookies solve?**

They isolate third-party cookies per top-level site in supporting browsers, limiting global cookie sharing across websites embedding the same vendor.

**12. Why must you test in browsers instead of only inspecting Set-Cookie?**

Because browser privacy controls, SameSite contexts, redirects, iframes, and cookie jars decide whether a cookie is accepted or sent; `curl` does not fully model these rules.

## Key takeaways

A cookie policy review must begin with inventorying and purpose, then evaluate scope, flags, lifetimes, session lifecycle, CSRF, third-party behavior, and privacy. Prefer host-only session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite`; use prefixes when conditions are met; rotate and revoke sessions server-side; and test in real browsers before rollout. Every exception needs an owner, rationale, compensating controls, and a review date.

## References

- [RFC 6265: HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html)
- [IETF draft 6265bis: Cookies: HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/)
- [MDN: HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies)
- [MDN: Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN: SameSite cookies explained](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value)
- [Chrome: CHIPS (Cookies Having Independent Partitioned State)](https://developer.chrome.com/docs/privacy-sandbox/chips/)
- [OWASP: Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP: Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
