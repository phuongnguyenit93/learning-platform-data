# Cookie input: cookie data and ingestion-point risks

**Cookie input** is cookie data sent by a browser or client to an application in an HTTP request, typically inside the `Cookie` header. Applications may use cookies to identify sessions, store UI preferences, remember state, or carry a reference to server-side data. Because cookies arrive from the client, the server must treat received values as untrusted input and verify them before use.

In attack surface management, cookies are a critical entry point because they frequently participate in authentication, session persistence, and controlling application behavior. Cookies that are modified, replayed, sent in duplicate, or issued within an unintended domain scope can lead to wrong-session access, privilege escalation, CSRF, or information disclosure. Risk lies not only in cookie values but also in how the application sets attributes, parses headers, shares cookies across subdomains, stores state, and writes logs.

To manage cookie input properly, distinguish client-sent data from server-sent directives; identify which cookies carry authentication data; validate integrity and state on the server; restrict cookie scope; protect sessions against tampering and replay; and control how cookies traverse proxies, caches, and observability systems.

## Cookie requests and Set-Cookie responses

Cookies operate in two distinct exchange directions:

- **Set-Cookie** is an HTTP response header sent by the server instructing the browser to store or update a cookie. This header may contain attributes such as `Domain`, `Path`, `Expires`, `Max-Age`, `Secure`, `HttpOnly`, and `SameSite`.
- **Cookie** is an HTTP request header sent back by the browser containing name-value pairs matching the cookie's scope and conditions. Attributes such as `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` are not sent back as metadata inside the `Cookie` header.

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

Example subsequent request:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque-random-value; theme=dark
~~~

The server receives only names and values in the `Cookie` header. It cannot tell from the request which attributes the browser enforced when saving the cookie. Therefore, protective attributes must be configured accurately in `Set-Cookie`, while the server still validates every received value.

Non-browser clients can also craft arbitrary `Cookie` headers. Thus, the server must never assume cookies were vetted or policy-checked by a browser prior to transmission.

## How do cookies participate in the attack surface?

Cookies can carry several kinds of data with differing sensitivity levels:

| Cookie type | Purpose | Risks if mishandled |
|---|---|---|
| Session cookie | Reference to an authenticated session | Session hijacking, replay, session fixation, or access after revocation |
| Authentication cookie | Carries credentials or tokens | Forgery, claim modification, replay, or credential leakage |
| Preference cookie | Stores language, theme, or UI choices | Malformed values, injection if placed directly into HTML or queries |
| Workflow cookie | Stores temporary process state | Step skipping, state manipulation, or business flow tampering without server checks |
| Cart / state cookie | Stores references or partial cart state | Altering prices, quantities, discount codes, or business data |
| Tracking cookie | Supports analytics or advertising | Identifier leakage, over-tracking, or improper data sharing |

Not every cookie requires session-level protection. Classify by data, privilege, and impact. Cookies used for authentication or restoring sensitive state require strict protection; UI preference cookies still require validation and proper encoding when used in data processing.

## Cookie attributes and transmission scope

Cookie attributes govern when browsers store and send cookies. They are part of security configuration and must be verified on `Set-Cookie` responses.

| Attribute | Meaning | Configuration guidance |
|---|---|---|
| `Secure` | Browser sends cookie only over encrypted HTTPS connections | Enable for session and sensitive cookies; ensure the app uses HTTPS |
| `HttpOnly` | Prevents JavaScript from reading the cookie via browser cookie APIs | Enable for session cookies and credentials not needed by scripts |
| `SameSite` | Controls sending cookies in certain cross-site contexts | Choose `Strict`, `Lax`, or `None` per business flow; `None` requires `Secure` in modern browsers |
| `Domain` | Defines hosts or domain scope allowed to receive the cookie | Omit `Domain` unless subdomain sharing is needed, creating a host-only cookie |
| `Path` | Limits request paths to which the browser attaches the cookie | Typically use `Path=/` for app-wide session cookies; do not treat `Path` as a strong security boundary |
| `Expires` / `Max-Age` | Determines when the browser expires the cookie | Set appropriate lifetimes; the server must still enforce independent expiry and revocation |

### Host-only cookies vs. Domain cookies

If the server omits the `Domain` attribute, the browser creates a host-only cookie and sends it only to the exact host that set it. Setting a broad `Domain` causes the cookie to be sent to matching subdomains. Sharing cookies across multiple subdomains expands exposure and requires explicit justification.

For example, a cookie set with `Domain=example.com` can be sent to both `app.example.com` and `portal.example.com`. If one subdomain is less trusted or compromised, it may affect the parent domain's cookie boundary depending on how cookies are scoped and processed. Avoid setting broad `Domain` attributes on session cookies unless sharing is required.

### Cookie prefixes

Modern browsers support cookie name prefixes to enforce conditions upon receiving `Set-Cookie`:

- **__Host-** requires `Secure`, `Path=/`, and no `Domain` attribute. This is useful for cookies that should stay bound to a specific host.
- **__Secure-** requires the cookie to be set over a secure connection and include the `Secure` attribute.

Prefixes cause browsers to reject misconfigured cookies, yet do not replace server-side checks or overall cookie policies. Verify support across the client environments your application serves.

### Path is not an authorization boundary

`Path` helps browsers decide which requests include a cookie, but should not be used to isolate privileges across apps or folders. Routes on the same host can still interact across security contexts; the server must check session and permissions on every request.

## Cookie input is untrusted data

The server must never trust a cookie value simply because it carries a familiar name or was issued earlier. Users can alter cookies via browser tools, custom clients, proxies, or scripts. A cookie can also be replayed after a session expires, is revoked, or user permissions change.

Core handling principles:

- Accept only cookie names the application expects on that route.
- Validate values against defined format, length, character set, and structure.
- Never use cookie values to grant permissions without server-side verification.
- Never place sensitive data or business secrets directly in plaintext cookies.
- Do not treat Base64 encoding or obfuscation as proof of integrity.
- For session cookies, prefer a meaningless random identifier looked up in a server-side session store.
- If using self-contained cookies, verify signatures or MACs, expiration, and required claims; encrypt whenever confidentiality is required.
- Fail closed on invalid cookies without disclosing internal details.

A random session ID should have high entropy, be unpredictable, and contain no derivable user ID, email, role, or timestamp. The server uses this ID to fetch the session record, then verifies principal, state, expiration, and current permissions.

### Self-contained cookies and integrity

Some systems store signed data inside cookies instead of only a session ID. In that case, the server must verify the signature/MAC using a trusted key before consuming the contents. Signatures protect integrity and key-bound origin; they do not hide content. If confidentiality is required, apply proper encryption alongside integrity verification.

For self-contained cookies, check:

- Allowed algorithms and keys selected from trusted configuration.
- Valid signature/MAC before reading or using claims.
- Issuer, audience, purpose, and expiration matching the application.
- Never accept algorithms or keys arbitrarily specified by the client.
- Key rotation procedures and handling of cookies signed with prior keys.
- Revocation or short lifetime controls to mitigate leaked credentials.

Do not implement custom signing or encryption algorithms. Use maintained libraries configured to appropriate standards.

## Parsing Cookie headers and handling duplicate names

A `Cookie` header often contains multiple `name=value` pairs separated by semicolons. One request can hold multiple cookies; the same cookie name can also appear multiple times if the browser stores cookies with overlapping `Domain` or `Path` scopes.

Example:

~~~http
Cookie: session=abc123; theme=light; session=other456
~~~

Duplicate names can cause parsers, frameworks, proxies, or middleware to select different values. If the gateway picks the first value while the backend picks the last value, the same request is interpreted differently across layers. This inconsistency must be avoided, especially for authentication cookies.

Controls:

- Use standard cookie parsers from maintained frameworks or libraries; never split strings manually on semicolons.
- Define explicit behavior when critical cookies appear multiple times. For session/auth cookies, reject ambiguous requests or enforce one uniform rule across every layer.
- Ensure reverse proxies, gateways, middleware, and backend apps interpret the header consistently.
- Never assume cookie ordering provides a safe precedence mechanism.
- Inspect repeated `Cookie` headers, oversized cookies, and malformed values.
- Do not URL-decode or normalize repeatedly in divergent ways across proxy and backend.

When duplicate cookies occur, identify the root cause: stale legacy cookies, overlapping `Path`/`Domain` scopes, multiple apps sharing names, or custom client headers. Fixing the root cause prevents recurrence.

## Cookie tossing and subdomain boundaries

**Cookie tossing** occurs when one host or subdomain sets a cookie sharing the name used by another application, often via a broad `Domain` cookie. If an application receives multiple values under the same name and its parser selects the unintended value, attackers can cause confusion or affect session handling.

For example, an organization operates `app.example.com` alongside a subdomain managed by another team or vendor. If the main app sets a session cookie with `Domain=example.com`, the subdomain may sit within scope to receive or set colliding cookies depending on browser rules and setup. Risk rises when apps accept duplicate cookie names without explicit rules.

Reduce risk by:

- Using host-only cookies for sessions when subdomain sharing is unneeded.
- Preferring the `__Host-` prefix for critical session cookies where supported.
- Avoiding shared cookie names across multiple apps or trust tiers.
- Handling duplicate cookie names uniformly and rejecting ambiguous authentication cookies.
- Inventorying subdomains, owners, and trust levels; never issue broad `Domain` cookies merely for cross-app login convenience.

## Session fixation, tampering, and replay

These three risk categories commonly involve session cookies:

- **Session fixation:** an attacker induces a victim to use a session ID already known or controlled by the attacker. After login, that ID continues representing the authenticated session if the app fails to rotate IDs.
- **Cookie tampering:** a client modifies cookie values such as role, user ID, tenant, or transaction state. If the server trusts data without verifying integrity and permissions, privilege escalation can occur.
- **Cookie replay:** a valid cookie is copied and re-submitted from another client or device. If the session has not expired or been revoked, the server may accept the request.

Key controls:

1. Generate random session IDs and never let clients choose session values.
2. Rotate session IDs after login, MFA completion, or privilege changes.
3. Never embed trusted roles or permissions directly in plaintext cookies.
4. Check session state, account state, and permissions on the server for every request.
5. Enforce idle and absolute timeouts; revoke sessions on logout, password change, or detected risk.
6. Use TLS and `Secure` cookies to protect cookies in transit over the network.
7. Monitor anomalous session usage and respond per incident policy.

`Secure` instructs browsers to send cookies only over HTTPS; it does not stop users from editing cookies locally on the client and does not replace server-side integrity checks.

## Cookies, CSRF, and XSS

### CSRF

Browsers automatically attach matching cookies to requests targeting a website. Thus, if an app relies on cookies for authentication, an external page can attempt to make the browser send state-changing requests under the logged-in session.

`SameSite` mitigates certain cross-site cookie requests but is not a standalone defense. Applications need appropriate `SameSite` settings, CSRF tokens or equivalent defenses for state-changing actions, `Origin`/`Referer` checks where appropriate, and no data-modifying `GET` endpoints. CORS does not replace CSRF protection.

### XSS

`HttpOnly` prevents JavaScript from reading cookie values directly via browser cookie APIs. However, XSS can still issue requests from the application's origin using the user's privileges because the browser attaches cookies automatically. Therefore, `HttpOnly` does not eliminate XSS impact.

Applications must encode outputs by context, avoid unsafe DOM sinks for untrusted data, apply Content Security Policy as defense in depth, and limit session privileges. Sensitive cookies should set `HttpOnly` whenever JavaScript does not need direct access.

## Common cookie handling mistakes

| Mistake | Potential consequence | Control |
|---|---|---|
| Session cookie missing `Secure` | Cookie sent over unencrypted HTTP if accessed | Enforce HTTPS, `Secure`, and HSTS as appropriate |
| Session cookie missing `HttpOnly` | Same-origin script can read cookie value | Set `HttpOnly` on cookies unneeded by JavaScript |
| Misconfigured `SameSite` | Cookie sent in unintended cross-site contexts or breaks valid flows | Pick policy per flow and pair with CSRF tokens |
| Overly broad `Domain` | Cookie shared to more subdomains than needed | Host-only cookies, `__Host-` prefix where appropriate |
| Duplicate cookie names | Parsers or proxy/backend layers pick different values | Reject ambiguous cases and standardize parsing |
| Trusting unverified cookies | Client alters role, tenant, state, or identifier | Server-side session store or verified signature/MAC |
| Not rotating after login | Session fixation | Issue new session ID after authentication and elevation |
| Not revoking sessions | Stolen cookies remain active | Server-side revocation, timeouts, and monitoring |
| Oversized cookies | Requests rejected, proxy limits exceeded, or resource consumption | Cap sizes and store only required identifiers |
| Divergent parsers | Logic-layer request smuggling or inconsistent auth across layers | Standardize parsers and align proxy/backend behavior |
| Logging cookies | Session ID or credential exposure | Redact `Cookie` and `Set-Cookie` headers |
| Placing cookie values into HTML/queries | XSS, injection, or business errors | Input validation and context-aware output encoding |

## Designing a Cookie inventory record

Critical cookies should be recorded in the application inventory or attack surface catalog to track what is issued, where it is used, and how it is protected.

| Field | Information to record |
|---|---|
| Cookie ID | Inventory record identifier |
| Cookie name | Cookie name, without recording live values |
| Application / environment | Application and environment using it |
| Purpose | Session, authentication, preference, workflow, or tracking |
| Issuing host | Host emitting `Set-Cookie` |
| Domain / Path | Configured scope; indicate host-only vs. `Domain` cookie |
| Secure / HttpOnly / SameSite | Configured protective attributes |
| Lifetime | `Max-Age`/`Expires` and corresponding server-side lifetime |
| Value format | Opaque ID, signed value, encrypted value, or other format |
| Server validation | How format, signature, session state, and permissions are checked |
| Duplicate handling | Rules for duplicate cookie names or ambiguous headers |
| Revocation | How related sessions or credentials are invalidated |
| Owner | Accountable engineering and business teams |
| Logging / redaction | Where logged and redaction rules for cookie values |
| Evidence / last verified | Configurations, tests, verification source, and check date |

Never store real cookie values, session IDs, tokens, or secrets in the inventory. Record only names, purposes, attributes, formats, and safe references to session or secrets management systems.

## Process for inventorying and verifying Cookie input

### 1. Define scope

List in-scope applications, hostnames, environments, subdomains, routes, and user groups. Identify first-party cookies issued by the app and third-party cookies present in flows. For each environment, document allowed test hosts and test accounts.

### 2. Collect cookies from configs and responses

Review application configs, frameworks, reverse proxies, CDNs, and `Set-Cookie` responses. Record name, purpose, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Expires`/`Max-Age`, and issuing host. Never save live cookie values.

### 3. Identify where cookies are read and used

Locate middleware, session handlers, routes, APIs, and frontend components reading or writing cookies. Record which cookies govern sessions, which serve UI only, and which are sent to other backends or vendors. Trace whether values enter queries, HTML, redirects, or business decisions.

### 4. Verify scope and attributes

Confirm host-only/`Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite` fit the purpose. Check which subdomains receive cookies, whether cookie names collide across apps, and whether prefixes enforce their conditions.

### 5. Verify server-side parsing and validation

Test parsers, size limits, malformed values, missing cookies, and duplicate names. Verify the server never trusts client-supplied roles or identifiers; session cookies must be looked up and checked for state; self-contained cookies must verify signature/MAC, expiration, and context.

### 6. Verify sessions, CSRF, and XSS

Check rotation after login/elevation, idle and absolute timeouts, logout, and revocation. Check CSRF protection on state-changing actions and assess XSS impact on cookies. Never treat `SameSite` or `HttpOnly` as standalone defenses.

### 7. Verify logging, caching, and infrastructure boundaries

Inspect app, proxy, gateway, CDN, and analytics logs to confirm `Cookie`/`Set-Cookie` redaction. Verify caches do not share responses containing personal or session-specific data. Confirm proxies and backends parse cookies identically.

### 8. Record findings and update inventory

Record cookie, route, host, environment, owner, evidence, impact, priority, and remediation deadline. Distinguish verified cookies from merely observed ones. Update the inventory when adding cookies, changing domains, changing session stores, or updating auth policies.

## Example: session cookie for a customer portal

A customer portal uses a session cookie named `__Host-session`. The server issues the cookie upon successful login, stores the session record server-side, and places only a random identifier inside the cookie. The cookie sets `Secure`, `HttpOnly`, `Path=/`, and `SameSite=Lax`; no `Domain` attribute is set so it remains a host-only cookie.

When a request arrives, the server parses the `Cookie` header using a standard parser. If the session cookie is missing, duplicated, or malformed, the request is treated as having no valid session. If a single valid session ID is present, the server queries the session store, verifies expiration, revocation status, principal, and current permissions. When the user logs in or elevates privileges, the server issues a new ID and invalidates the old ID.

| Scenario | Expected outcome |
|---|---|
| Valid session cookie and active session | Continue processing after permission verification |
| Tampered cookie or missing session record | Reject session and require authentication |
| Session cookie appears twice with different values | Reject ambiguous request or handle per published uniform rule |
| Session already logged out or revoked | Reject old cookie |
| User logs in successfully | Issue new session ID, invalidate previous ID |
| Cross-site state-changing request | Enforce CSRF protection; do not rely solely on auto-sent cookies |
| Cookie reaches logging pipeline | Redaction masks the value before persistence |

This example shows that a cookie is merely a client-carried session identifier. Authentication and authorization decisions remain grounded in server-side state rather than relying on a cookie having the right name or looking similar to issued values.

## Testing Cookie input within approved scope

Testing must use approved applications, environments, accounts, and synthetic data. Never harvest other users' cookies or use real credentials outside scope.

Cases to test:

- Valid, missing, expired, or revoked session cookies.
- Empty, oversized, malformed, or disallowed-character cookie values.
- Session cookie manually modified on a test account.
- Same cookie name appearing multiple times in a test request.
- Host-only vs. `Domain` cookies transmitting strictly within intended scope.
- `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes on `Set-Cookie`.
- Whether `__Host-` or `__Secure-` prefixes satisfy their required conditions.
- Whether session IDs rotate after login and privilege elevation.
- Whether logout, password change, or permission revocation invalidates prior cookies.
- State-changing requests having appropriate CSRF protection.
- Preference cookie values validated and encoded prior to rendering.
- Whether `Cookie` and `Set-Cookie` are masked across logs, traces, error reports, and analytics.
- Whether gateways, proxies, and backends interpret duplicate cookie names consistently.
- Whether personalized responses are shared via cache or returned after logout.

Record expected result, actual result, host, route, environment, cookie type, minimal evidence, and constraints. If testing uncovers a cookie capable of accessing real sessions or sensitive data, halt testing and report via the organization's incident process.

## Tracking changes and cookie lifecycle management

Cookies change when applications add subdomains, switch domains, change IdPs, swap session stores, add features, or integrate vendors. Update the inventory when:

- Adding, renaming, or retiring a cookie.
- Changing `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, or lifetimes.
- Changing cookie format, signing/encryption method, or verification keys.
- Changing session IDs, session stores, timeouts, rotation, or revocation.
- Adding subdomains, applications, or consumers that share cookies.
- Changing proxies, CDNs, gateways, or header-parsing middleware.
- Discovering duplicate cookies, anomalous values, or cookie exposure in logs.

Every change needs an owner, rationale, environment, blast radius, review, and test results. When retiring an application, clear cookies for the exact host/path/domain, revoke related sessions or tokens, and verify subdomains no longer depend on them. Changing `Domain` or `Path` can leave legacy cookies lingering in browsers; plan explicit expiration or clearing across legacy scopes.

Useful metrics include the percentage of session cookies complying with `Secure`/`HttpOnly`/`SameSite` policies, count of broad-`Domain` cookies, count of duplicate authentication cookies, count of ownerless cookies, count of cookie-in-log findings, session revocation time post-incident, and percentage of applications with recently verified inventories.

## Common misconceptions

- **Cookies are trusted data because the server issued them.** Clients can alter, replay, or craft `Cookie` headers; the server must verify every receipt.
- **`Secure` prevents cookies from being modified.** `Secure` only restricts browsers to sending cookies over encrypted connections; it provides no value integrity.
- **`HttpOnly` prevents all XSS impact.** Scripts can still issue requests using the browser's active session even without reading the cookie.
- **`SameSite` replaces CSRF tokens.** `SameSite` narrows some cross-site contexts yet must be evaluated alongside app flows and additional CSRF controls.
- **Broad `Domain` enables convenient login without added risk.** Sharing cookies across many subdomains expands trust scope and cookie tossing risk.
- **`Path` can isolate privileges between apps.** `Path` is not an authorization boundary; the server must still verify sessions and permissions.
- **Base64-encoded cookies cannot be forged.** Base64 is merely data encoding, offering neither integrity nor confidentiality.
- **The `Cookie` header carries `Secure` and `HttpOnly` attributes.** Those attributes live in `Set-Cookie` responses and are never sent back as metadata in `Cookie` requests.
- **Parsers can arbitrarily pick one duplicate cookie.** Different layers may select different values; enforce a uniform policy and reject ambiguity safely.
- **Logout only needs to clear the browser cookie.** Server-side sessions or tokens must also be revoked by design.
- **Small cookies do not need limits.** Large headers or numerous cookies can still exceed proxy/server limits and consume resources.

## Self-check

1. Distinguish the `Cookie` request header from the `Set-Cookie` response header. Which attributes appear only in the response?
2. Why must the server treat cookie values as untrusted data even when issued by the server itself?
3. How do host-only cookies differ from `Domain` cookies, and why should session cookies generally have narrow scope?
4. How can duplicate cookie names create processing discrepancies between proxies and backends?
5. Which aspects do `Secure`, `HttpOnly`, and `SameSite` protect, and what do they not solve?
6. How do cookie tossing, session fixation, and cookie replay differ?
7. Why should real session IDs or tokens never be stored in inventories and logs?
8. Which changes should trigger a re-review of the Cookie inventory?

## Conclusion

Cookie input is client-sent data that can directly affect sessions, identities, state, and access permissions. Secure management requires distinguishing `Cookie` from `Set-Cookie`, scoping `Domain`/`Path`, configuring `Secure`/`HttpOnly`/`SameSite`, handling duplicate cookie names consistently, verifying values server-side, and defending sessions against fixation, tampering, and replay. Cookie inventories must document purpose, hosts, attributes, lifetimes, verification methods, owners, and evidence without storing secret values. When cookies are inventoried, tested, and updated alongside application changes, organizations reduce attack paths tied to sessions and input handling.
