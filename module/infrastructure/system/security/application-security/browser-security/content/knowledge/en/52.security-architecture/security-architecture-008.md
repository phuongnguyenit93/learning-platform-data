# Defense in depth

Defense in depth is the security design approach of using multiple mutually reinforcing control layers so that a single flaw does not immediately lead to data loss or full system compromise. In web applications, these layers span the device and browser, origin, cookies, HTTP protocol, frontend, APIs, server-side services, all the way to monitoring and incident response.

An application cannot rely on a single header, library, or frontend check to protect an entire workflow. The Same-Origin Policy (SOP) restricts data reads across origins; CORS lets servers open selected responses to chosen origins; `SameSite` cookies reduce certain cross-site requests; CSRF tokens verify state-changing requests; output encoding and CSP reduce XSS risk; server-side authorization limits the data an account can access. Each mechanism addresses part of the risk and has its own limitations.

Within web application security, defense in depth focuses on browser, origin, cookie, and application boundaries. The goal is to determine which layer blocks requests, which restricts reading, which protects data, and which detects or limits impact when one layer fails.

## Objectives

After this lesson, you can:

- Explain the defense in depth principle and why multiple independent control layers are needed.
- Diagram data flows and trust boundaries of a web application.
- Allocate appropriate controls across browser, edge, frontend, API, backend, and operations.
- Combine SOP, CORS, cookies, CSRF, XSS, CSP, Trusted Types, and authorization checks.
- Design fail-safe behavior, blast radius containment, and least privilege.
- Build a control matrix, test per-layer failures, and verify fallback layers.
- Monitor control effectiveness, manage exceptions, and refine architecture by risk.

## What is defense in depth?

Defense in depth employs multiple targeted measures to protect assets against different attack paths. Layers should complement one another, with documented scopes and assumptions. If one layer is misconfigured, subsequent layers can still reduce exploitability or limit impact.

For instance, an application might use CSP to restrict script sources. If a template bug still generates dangerous HTML, CSP may block some payloads from executing. However, if CSP permits broad `unsafe-inline` or an attacker can leverage an allowlisted script, that layer can fail. Contextual output encoding and Trusted Types further reduce the chance of creating dangerous sinks. Server-side authorization prevents scripts running in the browser from granting themselves extra data access. Audit logs help detect abnormal operations afterward.

Defense in depth does not mean adding as many tools as possible. A layer only adds value when it mitigates a concrete attack path, is properly configured, can be verified, and does not depend completely on the layer it backs up. Two middlewares relying on the same untrusted header value can both fail due to a shared assumption.

### Design principles

- **Multiple boundaries:** controls at browser, gateway, API, and data systems.
- **Relative independence:** backup layers do not depend entirely on the same easily compromised input or component.
- **Least privilege:** each origin, service, script, and user receives only necessary permissions.
- **Fail-safe:** when identity, permission, or policy cannot be verified, sensitive actions must be denied safely.
- **Blast radius containment:** isolate tenants, services, origins, secrets, and environments so incidents do not spread.
- **Observability:** allow/deny decisions carry logs and appropriate correlation IDs.
- **Recoverability:** ability to revoke sessions, disable features, rotate secrets, and roll back.

## Layered defense model for web applications

A typical architecture can be viewed across the following layers:

```mermaid
flowchart TB
    U[User and device] --> B[Browser and browser policies]
    B --> E[DNS, TLS, CDN, WAF, and reverse proxy]
    E --> H[HTTP security headers and origin policies]
    H --> F[Frontend: encoding, CSP, Trusted Types]
    F --> A[API gateway: routing, rate limit, authentication]
    A --> S[Backend: validation, authorization, CSRF]
    S --> D[Data and dependent services]
    E -. telemetry .-> M[Monitoring, audit, and alerting]
    F -. telemetry .-> M
    A -. telemetry .-> M
    S -. audit .-> M
    M --> I[Incident response and recovery]
    I -. policy/config updates .-> E
    I -. revoke/feature flags .-> A
    I -. fixes .-> F
```

The layers in the diagram are not necessarily separate servers. They represent control points in the request flow. A small system may deploy multiple layers inside the same reverse proxy or backend, yet must still separate responsibilities clearly and verify each layer's decisions.

| Layer | Primary goal | Example controls |
|---|---|---|
| Device and browser | Reduce risks from client runtime environment | Browser updates, extension policies, profile isolation, secure context |
| DNS/TLS/edge | Protect connections and filter traffic early | HTTPS, HSTS, WAF, rate limiting, DDoS protection |
| HTTP/browser policy | Restrict interaction between documents and sources | SOP, CORS, CSP, COOP, COEP, CORP, security headers |
| Frontend | Prevent untrusted data from becoming executable code | Contextual output encoding, safe DOM APIs, Trusted Types, input handling |
| API/gateway | Authenticate requests and control traffic | Authentication, rate limits, request sizes, route allowlists |
| Backend/domain | Protect business logic and data | Per-object/action authorization, CSRF validation, schema validation |
| Data/service | Limit privileges and lateral impact | Least-privilege DB roles, service identity, network segmentation |
| Monitoring/response | Detect, investigate, and contain damage | Audit logs, CSP reports, alerts, token revocation, containment |

## Identifying assets and trust boundaries

Before choosing control layers, identify what needs protection and where data travels. Assets can include sessions, tokens, user profiles, payment data, admin settings, JavaScript code, HTML content, browser-stored data, and the ability to perform business actions.

Common boundaries:

- Between Internet and edge gateway.
- Between browser and server over HTTPS.
- Between primary origin and third-party origins.
- Between parent page and iframes.
- Between frontend and APIs.
- Between users/tenants and business resources.
- Between APIs and services or databases.
- Between production environments and build/deploy pipelines.

For each flow, document data source, destination, identity, permissions, sensitive data, verification mechanism, and denial conditions. Do not treat a hostname as a strong enough boundary if multiple applications with different trust levels share cookie domains, storage, or access permissions.

### Profile update flow example

A user enters a new email on the account page. The browser sends a request to the API, the session cookie is attached per cookie rules, a CSRF token is sent with the request, and the backend verifies session, token, permissions, and input data before updating the profile. The outcome is audited and the frontend displays confirmation.

Layers play distinct roles:

1. HTTPS protects data in transit.
2. `Secure`, `HttpOnly`, and `SameSite` cookies reduce cookie exposure and certain cross-site requests.
3. CSRF tokens and request source checks verify state-changing requests.
4. Authentication establishes user identity.
5. Authorization verifies the user is permitted to edit that exact profile.
6. Validation checks the email against business rules.
7. Output encoding protects when data is rendered back.
8. Audit logs record the change and correlation ID.

If one layer fails, other layers can still block part of the consequence. For example, if a forged request bypasses CSRF due to misconfiguration, backend authorization must still check whether the user has permission to update that specific resource; if the email field contains an HTML payload, output encoding must stop it from executing upon display.

## Browser and origin layer

### Same-Origin Policy

SOP restricts how scripts from one origin read the DOM, storage, and many resources of another origin. A web origin consists of scheme, host, and port. Paths do not participate in comparisons.

SOP is a vital isolation layer yet does not block all cross-origin requests. Forms, images, navigations, and certain requests can still be sent even if scripts cannot read responses. Therefore, never use SOP as the sole anti-CSRF defense or protection for state-changing actions.

Test this layer with same-origin, different-scheme, different-subdomain, and different-port cases. Confirm cross-origin pages cannot read private DOM or storage while legitimate same-origin flows continue working.

### CORS

CORS allows a server to declare which responses JavaScript from another origin may read. Allowlists must compare full origins, avoiding wildcards or substring matching for sensitive data. When using credentials, the server must return a specific origin and `Access-Control-Allow-Credentials: true`; `Access-Control-Allow-Origin: *` is invalid for credentialed responses.

CORS does not authenticate users, does not authorize resources, and does not automatically stop cross-origin form requests. Backends must still verify sessions, permissions, and CSRF. A request can reach the server even when the browser withholds the response from the calling script.

### Cookies and sessions

Session cookies should be configured for their exact purpose and scope. Common attributes:

- `Secure`: sends the cookie only over secure connections.
- `HttpOnly`: prevents JavaScript from reading the cookie via `document.cookie`.
- `SameSite`: controls certain cross-site cookie-sending contexts.
- `Path` and `Domain`: limit the scope of requests receiving the cookie; avoid overly broad Domains unless subdomain sharing is required.
- `__Host-` prefix: requires `Secure`, `Path=/`, and no `Domain` in supporting browsers.

`HttpOnly` does not stop browsers from automatically sending cookies. `SameSite` does not replace CSRF tokens, especially when same-site subdomains or cross-site integrations exist. Cookies are not isolated by port like origins, so avoid placing applications of differing trust levels on the same host assuming ports create a cookie boundary.

### Fetch Metadata and navigation policy

Headers `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` signal request context. Servers can use them to reject certain cross-site requests to sensitive endpoints, paired with tokens and permission checks. This is a supplemental layer; non-browser clients can omit or spoof headers.

For iframes, use `frame-ancestors` in CSP or compatible `X-Frame-Options` to restrict where the app may be embedded. If embedding is needed, declare specific origins and test that flow. `frame-ancestors` can restrict the entire ancestor chain; `X-Frame-Options` has narrower scope and expressiveness, so pick policies based on browser support.

## Frontend layer: preventing data from becoming code

Frontends routinely handle data from URLs, APIs, forms, storage, postMessage, and user-generated content. Any data must be treated as untrusted until validated for its usage context.

### Contextual output encoding

Contextual output encoding is the primary defense against XSS. Strings inserted into HTML text, HTML attributes, URLs, CSS, or JavaScript require different handling. Prefer safe DOM APIs such as `textContent`, controlled DOM properties, and templating engines that auto-escape by default.

```js
const message = apiResponse.message;
const statusNode = document.querySelector("#status");

// Render data as text without parsing the string as HTML.
statusNode.textContent = message;
```

Avoid `innerHTML`, `insertAdjacentHTML`, or similar APIs with untrusted strings. When rich HTML is needed, use a maintained sanitizer with an explicit allowlist and test payloads in context. Input validation helps business logic yet does not replace output encoding.

### Trusted Types

Trusted Types helps govern sensitive DOM sinks by requiring data to pass through policies producing typed values. When enabled alongside CSP `require-trusted-types-for 'script'`, it can curb accidental insertion of arbitrary strings into sinks like `innerHTML`.

Trusted Types does not automatically sanitize data. An overly permissive policy can turn into a bypass if it accepts any string. Create narrow policies, use tested sanitizers, and audit new sinks after framework or library upgrades.

### Content Security Policy

CSP restricts sources for scripts, styles, images, frames, workers, connections, and other resource types. Policies should prefer nonces or hashes for needed inline scripts, restrict hosts, and avoid `unsafe-inline`/`unsafe-eval` unless evaluated with strong justification.

Illustrative baseline policy; source lists must be tailored to the real application:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; connect-src 'self' https://api.example.test; img-src 'self' data:; style-src 'self'; upgrade-insecure-requests
```

Nonces must be randomly generated per response and applied consistently in headers and allowed scripts. Never use static placeholder strings in production. Before enforcing, deploy `Content-Security-Policy-Report-Only` to observe violations and refine the policy. Report endpoints need rate limits, size limits, and handling of contents as untrusted data.

CSP is a mitigation layer for XSS and restricts loading external code; it does not replace fixing injection flaws. If a script is already allowlisted or can read the nonce, CSP may not stop payloads.

## Request and API layer

### Authentication

Authentication establishes the principal's identity. Use sessions or tokens per design, protect credential lifecycles, require MFA/step-up for sensitive actions when appropriate, and bound session lifetimes. Never store secrets in JavaScript bundles or logs. When using access tokens in browsers, evaluate storage location, XSS exposure, and revocation methods.

### Server-side authorization

Authorization must be verified on every request and every resource. Never trust `userId`, `tenantId`, roles, or permissions sent up by the frontend. The server derives the principal from authenticated credentials and checks whether the principal has permission to perform the action on the specific object.

For example: a user having permission to edit their own profile does not mean they can edit any profile simply by changing an ID in the URL. Enforce object-level authorization on the backend, not just page access permissions.

### CSRF protection

For applications using auto-sent cookies, state-changing operations require appropriate anti-CSRF mechanisms. Combine synchronizer tokens or signed double-submit tokens, `Origin`/`Referer` checks, Fetch Metadata, and `SameSite` cookies.

Never place state-changing actions behind GET. CORS is not CSRF protection. If tokens are missing/invalid or request origins are invalid, the server must reject before executing side effects. Test in real browsers because cookie behavior depends on site, origin, navigation, and browser policies.

### Request validation and limits

Backends validate schemas, data types, sizes, formats, and business rules. Bound request lengths, element counts, upload sizes, processing times, and request rates to reduce DoS or abuse risks. Parse inputs with consistent rules; avoid layers interpreting URLs, paths, content types, or method overrides differently.

Public error messages should be consistent and never expose stack traces, SQL queries, internal paths, or secrets. Log details on the server with proper access control and retention.

## Infrastructure and service layer

### HTTPS, HSTS, and security headers

HTTPS protects connection confidentiality and integrity. HSTS instructs browsers to use HTTPS for the host per policy; enable `includeSubDomains` and preload only when all subdomains are ready. HSTS does not replace `Secure` cookies or access controls.

Additional headers may include:

| Header | Role |
|---|---|
| `Strict-Transport-Security` | Forces browsers to use HTTPS for declared duration and scope |
| `Content-Security-Policy` | Restricts content sources and document behavior |
| `X-Content-Type-Options: nosniff` | Prevents certain types of MIME sniffing |
| `Referrer-Policy` | Limits URL info sent in Referer |
| `Permissions-Policy` | Restricts certain browser APIs/capabilities |
| `Cross-Origin-Opener-Policy` | Controls browsing context/opener relationships |
| `Cross-Origin-Embedder-Policy` | Controls embedded cross-origin resources |
| `Cross-Origin-Resource-Policy` | Lets resource owners restrict where responses can be embedded |

Headers must be emitted consistently across routes, including error responses and redirects when appropriate. Verify at both edge and origin servers so proxies do not strip or overwrite policies.

### WAF, rate limiting, and network segmentation

A WAF can block certain malicious request patterns and curb automated traffic, yet does not understand all business rules. Do not rely on a WAF to replace validation, authorization, or output encoding. Rate limits should incorporate appropriate signals such as principal, route, API key, tenant, and network source, avoiding locking out users behind shared NAT.

Restrict communication between services and databases. Use service identities, distinct credentials per service, and least-privilege database permissions. If a frontend/API is compromised, segmentation and narrow permissions help contain lateral access to unrelated systems.

### Supply chain and build pipelines

Frontend bundles are artifacts that execute within the application's origin. Protect dependencies, registries, build runners, signing/provenance, and deployment permissions. Use lockfiles, review dependency updates, scan advisories, and verify package sources. Separate production secrets from build jobs that do not need release privileges.

For CDN scripts, pin versions and use Subresource Integrity when appropriate. Keep CSP allowlists narrow. A compromised build package can also inject code into bundles, so development dependencies are not outside the threat model.

## Data layer and least privilege

Defense in depth continues in the backend and data layer:

- Separate read/write permissions by service and function.
- Use dedicated database accounts with least privilege.
- Scope data by tenant in queries and domain layers.
- Encrypt sensitive data at rest and in transit per requirements.
- Manage secrets in a secret manager with controlled rotation.
- Use transactions and idempotency for operations with side effects.
- Record audit events for sensitive changes.

If an API is called unauthorizedly, narrow database permissions can stop the service from reading or modifying out-of-scope data. Conversely, if all requests share a high-privilege database account, an application authorization bug can create a large blast radius.

## Monitoring, detection, and incident response

No defensive layer guarantees stopping every attack. Monitoring detects when a layer is bypassed or misconfigured.

Track events:

- CORS allow/deny, new origins, `Origin: null`, and abnormal Fetch Metadata.
- CSRF validation failures on state-changing routes.
- CSP violations and Trusted Types violations.
- Authentication failures, session reuse, and abnormal resource access behavior.
- Dependency advisories, bundle/hash changes, and service worker errors.
- Changes to security headers, allowlists, feature flags, and gateway configs.
- Audit logs for administrative actions and sensitive data changes.

Logs should include request ID, route template, decision code, and pseudonymous principal when appropriate. Never log cookies, tokens, passwords, or full request bodies. CSP reports and client telemetry must be treated as untrusted data with size limits and rate limiting.

When an incident is detected, revoke sessions/tokens, disable routes or features server-side, remove compromised scripts, publish clean bundles/service workers, and verify actual malicious requests are blocked. Preserve evidence before or alongside containment if it does not delay urgent action. Maintain runbooks and conduct periodic drills.

## Controls must hold when one layer fails

A deep architecture should explicitly document the fallback layer for each scenario:

| Failure scenario | First layer that may fail | Next layer expected to limit impact |
|---|---|---|
| XSS on profile page | Flawed output encoding or sanitizer | CSP/Trusted Types, minimal API permissions, session revocation, auditing |
| CSRF request bypasses browser policy | `SameSite` does not block request | CSRF token, Origin/Fetch Metadata validation, server-side authorization |
| Misconfigured CORS allowlist | CORS exposes response to unexpected origin | Authentication, object-level authorization, data minimization, monitoring |
| Token read by script | `HttpOnly` does not apply to JS-stored tokens | Short TTL, refresh rotation, revocation/introspection, step-up auth |
| Compromised third-party script | CDN or vendor serves malicious code | SRI/version pinning, CSP, disable integration, token revocation, incident response |
| API called directly | Frontend hides button or route | Backend authorization, schema validation, rate limits, auditing |
| Service worker retains old bundle | CDN published clean assets yet worker keeps cache | New worker version, cache namespace migration, server-side feature disable |
| Gateway/WAF misses request | Edge filtering rule fails to recognize attack | Backend validation, authorization, and transaction controls |

Layers in the table are not always wholly independent. For example, CSP and Trusted Types both rely on frontend configuration and can both be weakened if policies are overly broad. Assess shared assumptions and find protective layers at other boundaries, particularly server authorization and data permissions.

## Fail-safe design and blast radius reduction

When identity, permissions, or request validity cannot be verified, the system should deny sensitive operations. Never fail open when a policy service times out or token validation is unavailable. If the application needs a degraded mode, permit only low-risk functionality and explicitly document limitations.

Reduce blast radius by:

- Isolating origins for untrusted content, previews, or applications with different trust levels.
- Avoiding broad cookie Domains shared across subdomains of unequal trust.
- Using host-only cookies or the `__Host-` prefix when appropriate.
- Isolating tenants and checking permissions per object.
- Separating secrets, service identities, and deploy permissions per environment.
- Limiting third-party script privileges and removing unused integrations.
- Using server-side feature flags to disable features during incidents.
- Maintaining versioned immutable assets so rollbacks are deterministic.

Never create permanent security exceptions just to make an integration work. Every CORS, CSP, cookie, or frame policy exception needs an owner, purpose, scope, expiration date, and periodic review.

## Control and evidence matrix

To evaluate defense in depth, build a matrix linking assets, threats, controls, enforcement points, and test evidence.

| Asset/threat | Primary control | Supplemental control | Verification evidence |
|---|---|---|---|
| Session cookie | Secure/HttpOnly/SameSite, server session | CSRF token, revocation, short session lifetime | Set-Cookie, browser storage, old requests rejected |
| API data | Authentication and object authorization | CORS allowlist, rate limits, auditing | IDOR tests, decision logs, non-leaking responses |
| DOM/XSS | Contextual output encoding | Sanitizer, Trusted Types, CSP | Test payloads do not execute, violation reports |
| Cross-origin embed | SOP, CORS, and frame policy | COOP/COEP/CORP, sandboxing | Browser tests, response headers, postMessage validation |
| State-changing actions | CSRF tokens and server authorization | SameSite, Origin, Fetch Metadata | Missing/invalid token tests, data unchanged |
| Third-party code | Dependency review and version pinning | SRI, CSP, vendor isolation, kill switch | Lockfile/SBOM, hashes, bundle diffs, CSP policy |
| Ongoing incident | Incident response and containment | Monitoring, feature flags, token revocation | Runbooks, timeline, blocked requests, recovery tests |

The matrix must specify control owners and testing cadence. "Header present" or "scanner enabled" is not sufficient evidence; prove headers appear on the right routes, scanners detect the right flaw classes, and server decisions are enforced.

## Testing a defense in depth architecture

Testing verifies not only each layer individually, yet also system behavior when one layer is intentionally disabled in a lab environment.

### Positive and negative testing

- Valid same-origin requests must succeed.
- Origins outside the allowlist must not read sensitive responses.
- State-changing requests lacking/invalidating CSRF tokens must be rejected.
- Unauthorized users cannot read or edit objects by swapping IDs.
- XSS payloads render as data and do not execute.
- Scripts outside the allowlist are blocked by CSP.
- Messages from untrusted origins/windows are ignored.
- Revoked sessions/tokens cannot continue accessing resources.

### Testing fallback layers

In a test environment, simulate a single layer failing under controlled conditions:

1. Temporarily relax CORS in the lab to verify the backend still enforces authentication and authorization.
2. In a lab browser context where cookies are actually sent, simulate `SameSite=None` cookies to verify CSRF tokens and origin policies still protect the action; note separately if third-party cookie blocking prevents the cookie from being sent.
3. Disable CSP in the test environment to confirm output encoding still blocks selected XSS payloads.
4. Call APIs directly, bypassing the frontend, to confirm the server still checks permissions and schemas.
5. Simulate a client retaining an old bundle to verify server-side feature flags block dangerous operations.

Modify only one layer at a time, use synthetic data, and restore configurations immediately after testing. Never test by disabling protections in production. The goal is to prove backup layers genuinely work, not to justify keeping weak configurations.

### Evaluating results

For each test, record:

- Asset and threat being tested.
- Expected primary and backup layers.
- Test conditions and modified configurations.
- Request/response, status, and server decision.
- Data state before/after.
- Log/audit events and correlation IDs.
- Which layer failed, what shared assumption caused it, and remediation actions.

A test passes when dangerous behavior is prevented or impact is bounded as required, while legitimate flows continue working. Rejecting every request is not proof of good architecture; valid permitted cases must also be tested.

## Common design mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Relying solely on the frontend | Users can call APIs directly or alter JavaScript | Enforce authorization and feature flags on the server |
| Treating CORS as authentication | CORS primarily governs browser response reads | Authenticate, authorize, and defend CSRF independently |
| Using only SameSite for CSRF | Same-site subdomains or cookie configs can leave request paths open | Combine tokens, Origin/Fetch Metadata, and permission checks |
| Overly broad CSP | Malicious scripts may sit inside allowed sources | Nonces/hashes, narrow allowlists, Trusted Types, and encoding |
| Trusted Types policy accepting any string | Sinks still receive dangerous data through the policy | Narrow policies, sanitizers, and sink testing |
| Overly broad cookie Domain | Less-trusted subdomains can affect cookie scope | Host-only/`__Host-` when appropriate, isolate origins |
| Single service with excessive DB privileges | API flaws can expose broad data | Least privilege and service/tenant separation |
| Logging full requests | Tokens, cookies, and personal data can leak | Structured logging, field allowlists, and retention |
| Lacking revocation/rollback paths | Incidents persist even after code fixes | Prepare token revocation, kill switches, versioned assets, and runbooks |

## Practice

Design a protective architecture for a profile management application featuring a frontend, an API, and a partner portal. The application uses session cookies and allows the portal to read one public endpoint via CORS.

Carry out:

1. Diagram the browser → frontend → API → database flow and mark origins/trust boundaries.
2. List assets: sessions, profiles, emails, bundles, and public data.
3. Choose cookie policies, CORS allowlist, CSRF tokens, and Fetch Metadata policies.
4. Define output encoding, CSP, and Trusted Types for profile data.
5. Define backend authentication and object-level authorization.
6. Add rate limiting, audit logging, alerts, and revocation/feature-disable mechanisms.
7. Build a test matrix covering positive, negative, and fallback layer tests.
8. Simulate one layer failing in a lab and prove the next layer contains the impact.

Write a report covering diagrams, trust assumptions, primary/secondary controls, test results, false positives, residual risks, and owners for each layer. Use synthetic origins, accounts, and data; never alter production policies.

## Key takeaways

- Defense in depth uses multiple complementary control layers so a single flaw does not cause total loss of control.
- SOP, CORS, cookies, CSRF, CSP, Trusted Types, and authorization solve distinct problems.
- Permission checks and business rules must be enforced server-side, even when the frontend hides features.
- Backup layers require relative independence in assumptions and must be tested when primary layers fail.
- Least privilege, segmentation, and server-side feature flags help limit blast radius.
- Monitoring, auditing, token revocation, and incident response are integral parts of the protective architecture.
- Evaluate using actual behavior, data state, and evidence across both permitted and denied flows.
