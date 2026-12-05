# Resources, Data, and Actions That Must Be Protected

> **Chapter:** Protection Map  
> **Module Scope:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Content is framed for both **Servlet** and **Reactive (WebFlux)**, covering policy design, web-attack scenario testing, and diagnosing security conflicts in deployment.

## 1. Start From the Assets to Protect, Not From a Single Filter

A web application has far more to protect than `/admin` URLs or a login form:

- **Data:** user profiles, orders, contracts, attachments, payment records, activity logs.
- **Identity credentials:** passwords, session IDs, access tokens, refresh tokens, cookies, signing keys.
- **Actions:** viewing, creating, editing, deleting, downloading, exporting data, approving transactions, changing permissions, logging out, resetting passwords.
- **Policies and configuration:** roles, tenants, ownership relationships, CORS allowlists, security headers, trusted proxies.
- **User trust:** official pages, forms, click interactions, and credentials automatically attached by the browser.

For example, a document management system lets employees read contracts and administrators revoke sharing permissions. If `GET /api/documents` is properly secured but `GET /api/documents/{id}/download` is forgotten, data can still leak. If document content is protected but `POST /api/documents/{id}/share` is overlooked, users may share documents with unauthorized recipients. If the endpoint has proper authorization but the page is vulnerable to CSRF or session theft, actions can still be triggered against the user's intent.

**Key thesis:** every resource needs an **authorized subject**, a **usage scope**, a **valid action set**, and **protections aligned with how the resource traverses HTTP and the browser**.

### Lesson Objectives

Learners will be able to:

1. Inventory application assets and data flows, including resources not directly visible in the UI.
2. Classify data, actions, and trust boundaries to determine security requirements.
3. Design a **subject × resource × action × context** matrix instead of merely checking "is logged in".
4. Map assets to authentication, authorization, CSRF, CORS, security headers/CSP/HSTS, HTTP firewall, and session management.
5. Implement sample configurations for Servlet/WebFlux, testing both legitimate paths and attack paths.
6. Pinpoint security causes when browsers, reverse proxies, and Spring Security return different outcomes.

## 2. Distinguishing Resources, Data, Actions, and Context

### 2.1. A Resource Is Not Synonymous with an Endpoint

A **resource** is an entity managed by the system: document 42, account 17, order 1001, October revenue report. One resource can appear across multiple endpoints, URLs, UI views, and response formats.

A single document might be accessed via:

| Access Path | Related Resource | Risk of Omission |
| --- | --- | --- |
| `GET /api/documents/42` | Metadata, title, owner | Information leakage via guessable IDs |
| `GET /api/documents/42/content` | Document body | Unauthorized reads via a secondary route |
| `GET /api/documents/42/preview` | Preview image/HTML | Preview leaks content or executes unsafe HTML |
| `GET /api/documents/42/download` | Downloadable copy | Download URL skips permission checks |
| `POST /api/documents/42/share` | List of shared recipients | Granting read access without authorization |
| `POST /api/documents/42/export` | Exported file from multiple sources | Export bypasses per-document permissions |
| `DELETE /api/documents/42` | Document and related copies | Unauthorized data deletion |
| `GET /api/search?q=...` | Search index, snippets | Search results expose restricted documents |
| `GET /api/reports` | Aggregated reports | Data-reading channel bypassing original permissions |

You cannot conclude "documents are protected" just because one controller requires `authenticated()`. You must inspect **every path** that can read or mutate that resource.

### 2.2. Data Also Has States and Copies

Data must be protected while:

- **In transit:** request/response bodies, URLs/query strings, cookies, `Authorization` headers.
- **In processing:** in-memory objects, authentication context, query results, data passed to templates.
- **At rest:** databases, object storage, search indexes, queues, caches, active sessions.
- **Copied:** CSV/PDF exports, logs, audit events, backups, screenshots, notification emails.
- **Returned to the browser:** DOM, browser cache, downloads, iframes, scripts, or data exposed via CORS.

An authorization decision may be right at the primary endpoint yet defeated if a copy or download URL skips the matching check.

### 2.3. Actions Carry Business Meaning

An HTTP method only describes how a request is expressed; the **business action** determines the risk level.

Examples:

- `GET /api/documents/42`: reads sensitive content.
- `POST /api/documents`: creates a document.
- `PUT /api/documents/42`: replaces content.
- `POST /api/documents/42/share`: changes who is allowed to view it.
- `POST /api/documents/42/approve`: performs an approval that may carry legal weight.
- `DELETE /api/documents/42`: deletes or soft-deletes.
- `POST /api/users/17/roles`: grants roles, affecting the scope of many other resources.

**Reads** can also be high-risk: downloading a customer list does not mutate state yet can cause a major data breach. **Writes** also require attention to CSRF, state-transition checks, and replay detection.

## 3. Building an Asset Inventory and Classifying by Impact

An effective inventory records: resource, owner, sensitivity level, access method, operations, transport channel, and policy owner.

| Asset Group | Examples | Impact if Compromised | Priority Defenses |
| --- | --- | --- | --- |
| Identity and permissions | Account ID, roles, membership, tenant | Privilege escalation, scope expansion | Strong authentication, object-level authorization, auditing |
| Credentials / secrets | Passwords, session cookies, access/refresh tokens, API keys | Impersonation, broad unauthorized access | TLS, secret protection, cookie attributes, lifetimes and revocation |
| Personal data | Profiles, phone numbers, addresses | Confidentiality loss, PII exposure | Object-level read checks, avoid logging PII, restrict caching/exports |
| Business data | Contracts, quotes, reports | Trade-secret leakage, unauthorized edits | Tenant scoping, integrity, action-level authorization |
| Uploaded files and content | PDFs, images, HTML, attachments | Malware distribution, XSS, file leaks, storage exhaustion | Upload and download validation, MIME checks, `nosniff`, safe serving |
| Financial / admin actions | Order approval, refunds, role changes | Financial loss or loss of control | Object-level authorization, CSRF, step-up confirmation, audit |
| Public endpoints | Login, password reset, webhooks, health | Brute force, info disclosure, sender spoofing | Rate limiting/verification, minimal response data |
| Policies and infrastructure | Reverse proxy, CORS, CSP, HSTS, firewall | Bypassing multiple defense tiers | Configuration management, HTTPS, end-to-end testing |
| Telemetry and copies | Logs, traces, exports, caches, backups | Data leakage even when primary endpoints are secure | Redaction, retention, access restrictions, export controls |

Sensitivity is a **context-dependent** property. A username may be public on a forum yet sensitive in an HR record. A PDF might be a public manual or a confidential contract. Never classify solely by file extension or HTTP method.

### 3.1. Defining a Simple Classification Scale

An organization can start with an internal convention:

- **Public:** shareable with anyone; still needs tamper protection, proper caching, and accurate MIME types.
- **Internal:** accessible only to members of the organization; requires membership checks.
- **Restricted:** limited to specific teams, projects, or tenants; requires per-resource permission checks.
- **Highly sensitive:** credentials, payment data, privileged admin actions; requires extra controls, auditing, and minimal exposure surface.

These levels are an **example model**, not a mandatory standard. For each category, document clearly "who can read, who can modify, who can export, and retention duration".

### 3.2. Prioritize by Risk, Not Just Visible Pages

Two factors matter more than lines of code:

1. **Impact:** can the asset be read, modified, deleted, used for impersonation, or disrupted?
2. **Reachability:** is the asset exposed to the Internet, does it require login, are IDs guessable, and how many paths traverse proxies/caches/exports?

For instance, an endpoint exporting an entire "restricted" dataset often deserves review before a single-record view page because the exposure blast radius is larger. Conversely, a password-change endpoint may be even more critical if exposed to CSRF or session hijacking.

## 4. Identifying Trust Boundaries on the Data Flow

Mark where one component **cannot blindly trust** another component.

```mermaid
flowchart LR
    U["User + browser"] -->|"HTTPS, cookies / tokens"| G["Reverse proxy / API gateway"]
    X["External website"] -.->|"Cross-origin request"| G
    G -->|"Forwarded headers + request"| SS["Spring Security Servlet / WebFlux"]
    SS --> APP["Controller / Handler"]
    APP --> SRV["Service: object-level policy"]
    SRV --> DB[("Database / Object Storage")]
    SRV --> LOG[("Audit / Logs")]
    APP -->|"Response + security headers"| U
    DB -. "Exports / backups / cache" .-> COPY[("Data copies")]
```

Commonly overlooked boundaries:

- **Browser → server:** clients can alter URLs, headers, bodies, cookies sent, and object IDs; the server must re-verify everything.
- **Other origin → browser:** CORS decides whether external scripts can read responses; browsers can still send certain cross-origin requests.
- **Proxy → application:** trust `Forwarded`/`X-Forwarded-*` only from configured proxies; path rewriting, scheme, and host must stay consistent.
- **Controller → service:** a permitted route is not enough to conclude the object belongs to the principal.
- **Service → database/object storage:** never expose internal paths or storage keys as proof of authorization.
- **Application → browser:** dynamic content must be encoded/sanitized; security headers constrain browser behavior.
- **Primary data → copies:** logs, caches, exports, previews, and backups require the same data protection principles.

**Trust boundaries** matter because a request "already authenticated at the gateway" might still arrive via a route that spoofs identity headers, and data "checked at the controller" can still leak through an alternate download endpoint.

## 5. From Asset Inventory to Permission Matrix

A clear policy needs at least four dimensions:

**Subject** × **resource** × **action** × **context**.

In a document management application:

| Subject | Resource | Action | Mandatory Conditions |
| --- | --- | --- | --- |
| Unauthenticated guest | Landing page | Read | Safe to expose publicly; avoid leaking internal docs |
| Employee | Shared document | Read metadata/content | Same tenant and valid membership |
| Author | Owned document | Edit | Not locked/approved, same tenant |
| Reviewer | Document pending approval | Approve | Assigned reviewer, self-approval blocked if policy forbids |
| Tenant admin | Document sharing permissions | Grant/revoke | Within tenant scope, prevent privilege escalation beyond policy |
| Export-authorized staff | Document set | Export | Must hold access to **every** exported record |
| System administrator | Service configuration | Edit | Special privileges, audit logging, and sensitive-action protection |

### 5.1. Authentication: Who Is Asking?

Spring Security authenticates using the appropriate credential: form login/session, bearer token, OAuth2 login, resource server, etc. A valid `Authentication` provides the principal and authorities, but it does not prove the principal owns every document ID.

With cookie-based sessions, the server receives the session ID via cookies sent by the browser under browser policy. With a bearer API, the client typically sends `Authorization: Bearer ...` explicitly. **How credentials are carried** directly drives CSRF and session design.

### 5.2. Authorization: What May the Subject Do?

Distinguish between:

- **Route-level:** can the user call that group of endpoints?
- **Function-level:** does the user hold the `DOC_APPROVE` authority?
- **Object-level:** can the user approve **document 42**?
- **Field-level:** can the user read the `salary` field or modify `ownerId`?
- **Tenant-level:** does the principal belong to the matching tenant and tenant data?
- **State-level:** is the document currently `PENDING_APPROVAL` or already `LOCKED`?

Spring Security supports request- and method-level rules; object-level rules typically require loading the resource and evaluating business policy in the service. **Never treat hard-to-guess IDs as an authorization layer**.

### 5.3. Decision Pattern Before Returning Data

```mermaid
flowchart TD
    A["GET /api/documents/42"] --> B{"Valid Authentication?"}
    B -- No --> U["401 or login redirect"]
    B -- Yes --> C{"Has DOC_READ authority?"}
    C -- No --> D["403"]
    C -- Yes --> E["Load document 42 metadata"]
    E --> F{"Tenant + ACL + state permit read?"}
    F -- No --> N["403 or 404 per existence-hiding policy"]
    F -- Yes --> G["Read content + restrict returned fields"]
    G --> H["Response + appropriate cache/content headers"]
```

`404` can be returned instead of `403` when avoiding disclosing whether a resource exists, but the choice must be consistent and tested; changing the status code alone never replaces permission checks.

## 6. Which Actions Need Stronger Protection?

### 6.1. Grouping Operations by Intent

| Action | Risk | Special Considerations |
| --- | --- | --- |
| View own data | Information leakage | Authentication, object permissions, field filtering, caching |
| Search / list | Bulk data exposure via filters or pagination | Scope by tenant/user before paginating |
| Download / preview | File exposure; execution of untrusted content | Check permissions at access time, MIME, `nosniff`, attachment policy |
| Upload | Code injection, malware storage, storage exhaustion | Validate file type/size, storage location, scan if needed, authorization |
| Create / update | Unauthorized modification, mass assignment | CSRF if cookie-based, validation, field-level authorization |
| Delete / revoke | Data loss, disruption | Dedicated permissions, state checks, auditing, CSRF protection |
| Share / invite | Expanding who can view data | Object authorization, restrict scope and recipients |
| Approve / pay / refund | Financial/legal impact | Business policy, CSRF, step-up confirmation, idempotency |
| Change role / reset credential | Privilege escalation / identity takeover | Strict permission checks, proper verification, auditing |
| Export / bulk operation | Mass data leak or modification | Permissions across the full result set, volume limits, audit trail |

### 6.2. HTTP Method Semantics Matter for CSRF

In HTTP, **GET, HEAD, OPTIONS, and TRACE** are safe methods in the sense that they must not be used to request business state changes. In Spring Security, default CSRF protection ignores methods considered safe and enforces checks on the rest.

Therefore:

- `GET /api/documents/42` only reads.
- `POST /api/documents/42/approve` performs the approval.
- Never use `GET /api/documents/42/delete` or `GET /transfer?amount=...` to mutate data.
- Even when internal side effects like access logging occur, distinguish them from business state mutations that attackers could abuse.
- Do not assume replacing `POST` with `PUT` or `DELETE` stops CSRF; all state-changing methods require protection matching the auth model.

`Idempotent` and `safe` are distinct properties. A `DELETE` may be idempotent in final state yet **is not a safe method**. Nor does a CSRF token prevent legitimate duplicate submissions; payment operations also need transaction/idempotency keys and double-execution guards.

### 6.3. Field-Level Policy and Mass Assignment

If an API accepts a JSON payload containing `title`, `ownerId`, `tenantId`, and `approved`, a client can submit fields it is not allowed to change. Even when authorized to edit a document, a user may **lack permission to change owner/tenant or mark it approved**.

Use DTOs containing only fields editable for that operation; derive `ownerId` and `tenantId` in the service from trusted context rather than trusting client values as proof of permission. Validate data after applying changes to preserve business invariants.

## 7. Documents, File Uploads, Previews, and Exports Are Separate Resources

A common flaw: the metadata API enforces permissions properly, yet the file link it returns is a permanent public URL.

### 7.1. Gate Storage Access Through an Authorization Layer

Recommended flow:

1. Authentication identifies the caller.
2. Route authorization verifies document read permissions.
3. The service fetches metadata sufficient to check tenant/ACL and verify the specific document.
4. Only after validation does the app stream data from object storage or issue a tightly scoped, short-lived download URL.
5. The response sets verified `Content-Type`, appropriate `Content-Disposition`, caching, and security headers.
6. Emit audit logs as required, **without writing secrets/tokens to logs**.

A `documentId`, `storageKey`, internal URL, or unexpired signed URL **should not be treated as long-term proof of authorization**. If using signed URLs, evaluate TTL, object scope, re-sharing risk, revocation, and exposure in logs/history/referrers.

### 7.2. User-Uploaded Content

Key risks:

- Uploading HTML/SVG containing scripts that the app later renders on the same origin → potential XSS.
- A file with a `.pdf` extension whose actual content/MIME mismatches → unexpected parser/browser handling.
- Oversized files or high upload volume → resource exhaustion and denial of service.
- Predictable file URLs → accessing other users' files.
- CSV exports containing values starting with formula characters → **formula injection** in spreadsheet apps unless export values are neutralized.

Defenses span multiple layers: upload authn/authz, file type/size/count limits, randomized storage names, risk-based scanning, safe serving modes, `X-Content-Type-Options: nosniff`, and optionally isolating untrusted content onto a separate origin. **Spring Security headers do not replace full upload validation and file handling.**

### 7.3. Be Careful with Caches and Copies

Sensitive data can linger in browser caches, proxy caches, CDNs, search indexes, temp files, logs, exports, and backups. Each copy has its own **access permissions, lifecycle, and deletion policy**. Decide which responses need `Cache-Control: no-store` and which static assets can be cached long-term, rather than blindly disabling caching everywhere.

## 8. Mapping HTTP/Browser Threats to Assets

| Asset / Action | Attack Scenario | Spring Security / Browser Defense | Additional Application Defense |
| --- | --- | --- | --- |
| Accounts and sessions | Session guessed/fixed/hijacked | Session fixation protection, security context, logout; `Secure`/`HttpOnly`/`SameSite` cookies | Risk-based MFA, session expiry, anomaly detection |
| Email change form | CSRF via browser auto-sent cookies | CSRF token, proper authentication and authorization | State verification, change notifications |
| Personal data via cross-origin frontend | CORS grants read access to untrusted origin | CORS allowlist, credentials policy | Object-level authorization, minimal response payloads |
| Documents with untrusted HTML | XSS, script borrows user privileges | CSP and security headers | Context-aware encoding/sanitization, avoid raw HTML rendering |
| Transaction approval screen | Clickjacking via iframe | `X-Frame-Options`, CSP `frame-ancestors` | Confirmation steps, business guards |
| File upload/preview | MIME sniffing, scripts inside files | `X-Content-Type-Options`, CSP where suitable | File validation, content disposition, storage isolation |
| API behind multiple proxies | URL encoding/normalization bypass | HTTP firewall: `StrictHttpFirewall` or `StrictServerWebExchangeFirewall` | Route authorization, object permissions, proxy alignment |
| Pages with confidential data | Unintended browser/proxy caching | Cache security headers | Avoid secrets in URLs/logs; tailored cache policies |
| Entire session | Downgrade to HTTP or MITM | HTTPS, HSTS header over HTTPS | Proper TLS/proxy/certificates, valid redirects |
| Exports / bulk deletes | Basic user reads/deletes large dataset | Authentication and route/method authorization | Per-resource scoping, quotas, auditing, transactions |

This table shows a **many-to-many relationship**: one asset needs multiple controls, and one control serves multiple assets. No single filter automatically understands business logic like "this document belongs to tenant A".

## 9. CSRF: Protecting Actions When Browsers Auto-Send Credentials

Suppose an employee signs in with a session cookie and has permission to share document 42. A malicious site may try to make their browser submit a request altering who the document is shared with.

- Authentication may still identify the employee accurately.
- Authorization may conclude the employee has sharing privileges.
- Yet the request **was not an action the user intentionally initiated inside the application**.

That is why CSRF protection is needed whenever an app uses cookies/sessions or other browser auto-sent credentials.

```mermaid
sequenceDiagram
    participant B as Authenticated Browser
    participant E as External Site
    participant S as Spring Security
    participant A as Sharing Service
    E-->>B: Triggers POST /documents/42/share
    B->>S: POST + session cookie (if cookie policy permits), missing CSRF token
    S-->>B: 403 due to missing/invalid token
    B->>S: POST from legitimate UI + valid CSRF token
    S->>A: Proceeds to authentication/authorization and business logic
    A-->>S: Updates only if principal is authorized to share document 42
```

Design principles:

- Keep CSRF protection on state-changing requests backed by cookies/sessions; transmit tokens via form fields or headers.
- Ensure the UI has a mechanism to **fetch/refresh tokens**, especially in SPAs, after login/logout or session rotation.
- `SameSite` cookies help mitigate some forged requests but **do not** replace CSRF tokens in all contexts.
- **CORS does not stop all cross-origin requests from reaching the server** and does not replace CSRF.
- A bearer-only API receiving tokens via `Authorization` may adopt a different CSRF policy once verified that no cookie/ambient credential auth paths exist. Never rely on "REST" or `STATELESS` labels alone.
- A valid CSRF token **does not mean** the user has permissions on a specific document.

## 10. CORS: Protecting Cross-Origin Response-Sharing Decisions

An **Origin** is the combination `scheme + host + port`. `https://app.example.com` and `https://api.example.com` are different origins even if they are same-site.

If the frontend fetches documents from a cross-origin API, the browser uses CORS to decide whether JavaScript may read the response. The server should allow only required origins; for cookie-carrying requests, the CORS policy must be compatible with credentials.

Example preflight:

```http
OPTIONS /api/documents/42/share HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

A valid response matching the application allowlist may contain:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT,DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Vary: Origin
```

**Preflight requests typically omit cookies/sessions**, so configuration must ensure CORS executes before authentication steps that could block `OPTIONS`. Also:

- Never use wildcard `*` for `Access-Control-Allow-Origin` on responses with credentials.
- Never reflect arbitrary `Origin` headers without checking an allowlist.
- CORS **is not** an API security control against curl or server-to-server clients.
- CORS **is not** authorization: the API must still verify the principal and permissions on document 42.
- CORS may not be needed if frontend and backend share the same origin.

CORS relaxes **cross-origin response reading by scripts**; the rules for which data may be returned remain on the server.

## 11. Security Headers, CSP, and HSTS Protect Data After It Leaves the Server

The headers below are sent with HTTP responses; several mechanisms only take effect when **enforced by the browser**.

| Header | Data / Behavior Covered | Principle |
| --- | --- | --- |
| `Content-Security-Policy` | Scripts, styles, frames, embedded resources | Restrict sources; tailor to the frontend and standardize output |
| `X-Frame-Options` | Sensitive pages embedded in iframes | Pick `DENY`/`SAMEORIGIN` or appropriate CSP `frame-ancestors` |
| `X-Content-Type-Options: nosniff` | Browser MIME sniffing of files/scripts/styles | Return accurate content types, restrict sniffing |
| `Cache-Control` | Personal pages, API responses, downloads | Prevent unintended sensitive caching; configure static assets separately |
| `Referrer-Policy` | URLs forwarded to third parties | Limit leaking paths/query strings via referrers |
| `Strict-Transport-Security` | Hosts that must use HTTPS | Issue/record only over valid HTTPS; account for all subdomains |

### 11.1. CSP Does Not Replace Data Escaping

If a user-supplied document title or comment is concatenated directly into HTML/script, XSS risk arises. **Context-aware output encoding** and sanitization (where HTML is allowed) are essential. CSP serves as a secondary impact-limiting layer.

Example baseline CSP for pages needing no inline scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

This policy must be adjusted if the app uses CDNs, WebSockets, fonts, inline scripts, or iframe integrations. You can run `Content-Security-Policy-Report-Only` to observe violations before switching to enforcement; **Report-Only does not block execution itself**.

### 11.2. HSTS Is Not a Complete SSL Configuration

HTTPS/TLS protects the active connection. `Strict-Transport-Security` instructs the browser to prefer HTTPS on subsequent visits after receiving the header over valid HTTPS.

```http
Strict-Transport-Security: max-age=31536000
```

Do not add `includeSubDomains` or `preload` until HTTPS is ready across the entire covered scope. If TLS terminates at a gateway, verify the browser genuinely receives HTTPS responses and HSTS, and trust forwarded headers only from trusted proxies.

### 11.3. Sensitive Document Caching Differs from Static Asset Caching

`Cache-Control: no-store` may fit responses containing secrets or sensitive user data. Conversely, fingerprinted JS/CSS assets can be cached long-term for performance. Separate cache policies by **asset type and route** rather than treating one blanket header as a universal fix.

## 12. HTTP Firewall: Protecting Consistency of the Requested Resource

Before URL-based authentication and authorization run, components along the path must interpret requests consistently. Paths containing `;`, double slashes, encoded slashes `%2F`, backslashes, or unusual encodings can be normalized differently by a reverse proxy and the application.

When a policy inspects one representation while a handler operates on another, rules like `/admin/**` or `/api/documents/**` may behave unexpectedly.

Spring Security provides:

- **Servlet:** `HttpFirewall`; standard defaults use `StrictHttpFirewall`.
- **WebFlux:** `ServerWebExchangeFirewall`; the corresponding default uses `StrictServerWebExchangeFirewall`.

The firewall aims to reject dangerous request representations and reduce discrepancies across layers. The firewall **does not know** which tenant owns a document and never replaces service-level checks.

If an API needs a special URL pattern such as matrix variables, test the entire path browser/client → gateway → firewall → matcher → handler and relax only the targeted rule. Never disable firewall checks globally just because one request returned `400`.

## 13. Sessions and Tokens Are Also Assets That Must Be Protected

A session ID or token represents user privileges. Anyone capturing it can request resources as the legitimate user.

### 13.1. Session Fixation, Hijacking, and Logout

- **Session fixation:** an attacker knows or controls the session ID before the victim logs in. In Servlet apps, Spring Security supports rotating the ID after login; verify this works in the actual login path.
- **Session hijacking:** a session cookie/token is stolen or misused. HTTPS, `Secure`/`HttpOnly`/`SameSite`, timeouts, and XSS mitigation reduce risk.
- **Logout:** requires proper server-side session invalidation/revocation; clearing UI state or clicking a client-side logout button is not enough.
- **Concurrency management:** if required, limit active sessions and define behavior for new logins, factoring in session storage and clustering.

Example cookie structure:

```http
Set-Cookie: JSESSIONID=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

These attributes may be set by the servlet container, Spring Session, or Reactive `WebSession`/cookie handling. **Do not assume** Spring Security alone sets every attribute automatically. Inspect the actual `Set-Cookie` response in your deployment environment.

### 13.2. Bearer Tokens Require Different Protections

If an API accepts only bearer tokens explicitly sent in the `Authorization` header, CSRF risk differs from cookie sessions. Still, tokens leaked via XSS, logs, or browser storage can be abused. Verify issuer, signature, audience, expiry, scopes, and revocation/rotation mechanisms matching your architecture.

Never put secret tokens in URL query strings, where they can be captured in logs/history/referrers. Never blindly trust claims from unvalidated tokens.

## 14. Application Example: Protecting Documents in Servlet (Spring MVC)

Assume an application serving UI and API from the **same origin**, with employees logging in via cookie/session and holding authorities `DOC_READ`, `DOC_WRITE`, `DOC_SHARE`, `DOC_DELETE`. Spring Security handles URL-level permissions, while the service verifies owner, tenant, ACL, and state.

### 14.1. `SecurityFilterChain` for Resource Operations

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class DocumentWebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            // Application uses cookies/sessions and has write operations.
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                ))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/assets/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/health").permitAll()

                .requestMatchers(HttpMethod.GET,
                    "/api/documents", "/api/documents/**")
                    .hasAuthority("DOC_READ")
                .requestMatchers(HttpMethod.POST,
                    "/api/documents/*/share")
                    .hasAuthority("DOC_SHARE")
                .requestMatchers(HttpMethod.POST,
                    "/api/documents")
                    .hasAuthority("DOC_WRITE")
                .requestMatchers(HttpMethod.PUT,
                    "/api/documents/*")
                    .hasAuthority("DOC_WRITE")
                .requestMatchers(HttpMethod.DELETE,
                    "/api/documents/*")
                    .hasAuthority("DOC_DELETE")

                // Endpoints without an explicit policy are denied.
                .anyRequest().denyAll()
            )
            .formLogin(login -> login.permitAll())
            .logout(logout -> logout.permitAll())
            .build();
    }
}
```

This is an **educational example** on modern Spring Security using the lambda DSL, assuming a user store and controllers exist; add imports and verify matchers against real routes. Notes:

- `/api/documents/*/share` is placed **before** broader POST rules; request matchers are evaluated in declaration order.
- `GET /api/documents/**` covers both metadata and download/preview routes if they sit under that prefix.
- `anyRequest().denyAll()` surfaces unclassified routes; other product endpoints must be explicitly allowed.
- Default CSRF protects unsafe methods; the frontend must supply the token properly.
- The CSP is a sample policy; existing inline scripts or CDNs may be blocked and require tailored adjustments.
- Route rules check only the **authority**, not per-document or per-field permissions.
- Form login and logout have associated endpoints; `permitAll()` prevents accidentally locking out login/logout flows.

If the frontend is on another origin, add a CORS configuration with a real origin allowlist. Never configure wildcard credentials for APIs carrying personal data.

### 14.2. The Service Must Still Verify Permissions on the Specific Document

Illustrative service method; `Document`, `DocumentRepository`, `DocumentView`, `DocumentPolicy`, and `DocumentNotFoundException` are assumed domain classes:

```java
@Service
class DocumentService {
    private final DocumentRepository repository;
    private final DocumentPolicy policy;

    DocumentService(DocumentRepository repository, DocumentPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    @PreAuthorize("hasAuthority('DOC_READ')")
    @Transactional(readOnly = true)
    public DocumentView readDocument(
            String documentId,
            Authentication authentication) {
        Document document = repository.findById(documentId)
            .orElseThrow(DocumentNotFoundException::new);

        if (!policy.canRead(authentication, document)) {
            throw new AccessDeniedException(
                "Not permitted to read this document");
        }

        return DocumentView.fromAuthorizedDocument(document);
    }
}
```

The controller should pass the `Authentication` verified by Spring Security and never trust an identity sent by the client in JSON/headers. The policy must check tenant, owner, ACL, and permitted fields.

Another method such as `shareDocument` needs stricter checks than `canRead`: e.g., `canShare`, valid recipient list, preventing privilege expansion, and auditing. **Read permission does not imply sharing permission**.

### 14.3. Dedicated Protections for Downloads and Uploads

For `GET /api/documents/{id}/download`:

1. Fetch metadata by ID.
2. Check document permissions before retrieving the file.
3. Set a validated `Content-Type` and appropriate `Content-Disposition`.
4. Apply a cache policy matching sensitivity.
5. Never expose storage keys, internal paths, or secrets in errors/logs.

For uploads, beyond the `DOC_WRITE` authority, validate file type and size, document state, tenant rights, and how content is served back. Spring Security does not replace the application's upload handler.

## 15. Application Example: Protecting Documents in Reactive (WebFlux)

Assume this is a **bearer-only API**: clients send a JWT via `Authorization`, with no cookies/sessions or browser auto-sent authentication for these endpoints.

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class DocumentReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain documentApi(ServerHttpSecurity http) {
        return http
            // Appropriate only when all auth paths for the API are bearer-only.
            .csrf(csrf -> csrf.disable())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents.read")
                .pathMatchers(HttpMethod.POST, "/api/documents/*/share")
                    .hasAuthority("SCOPE_documents.share")
                .pathMatchers(HttpMethod.POST, "/api/documents")
                    .hasAuthority("SCOPE_documents.write")
                .pathMatchers(HttpMethod.DELETE, "/api/documents/*")
                    .hasAuthority("SCOPE_documents.delete")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Implementation notes:

- Configure JWT decoder/issuer/JWK and validate issuer, signature, expiry, and audience as required, while ensuring claims/scopes map to the expected authorities.
- The URL rules above **do not replace** object/tenant checks in reactive services.
- `csrf.disable()` in this example relies on the verified bearer-only assumption. If WebFlux serves form login/cookie sessions, **keep CSRF** and proper token handling.
- When the frontend uses a different origin, configure Reactive CORS for the real topology. WebFlux's `CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` live in `org.springframework.web.cors.reactive`, distinct from Servlet.
- WebFlux uses `SecurityWebFilterChain`/`ServerHttpSecurity` and passes `Authentication` via the reactive context; do not port Servlet thread-local logic verbatim to Reactive.

### 15.1. Object-Level Checks in a Reactive Flow

Below is an illustrative Reactive handler assuming `policy`, `repository`, `documentMapper`, and domain types exist:

```java
Mono<DocumentView> readDocument(
        String documentId,
        Authentication authentication) {
    return repository.findById(documentId)
        .switchIfEmpty(Mono.error(new DocumentNotFoundException()))
        .flatMap(document -> {
            if (!policy.canRead(authentication, document)) {
                return Mono.error(new AccessDeniedException(
                    "Not permitted to read this document"));
            }
            return Mono.just(documentMapper.toView(document));
        });
}
```

If the policy needs reactive queries, chain `Mono<Boolean>`/`Flux` via `flatMap` rather than calling `block()` on the request thread. Access decisions must evaluate the **authenticated principal and loaded document**, not just client-supplied IDs.

## 16. Testing: Proving Assets Cannot Be Leaked or Modified Without Authorization

A useful security test answers:

1. **Who** is permitted to send the request?
2. **Which resource** is returned or modified?
3. **Which action** is performed?
4. **Which conditions** were verified?
5. When rejected, **did the data genuinely remain unchanged**?

### 16.1. Resource-Focused Test Matrix

| Scenario | Request / State | Expectation |
| --- | --- | --- |
| Unauthenticated | GET restricted document | No content returned; login redirect or `401` depending on mechanism |
| Authenticated, missing scope/authority | GET/download document | Rejected |
| Right authority, wrong tenant | GET document ID from another tenant | Rejected or `404` per policy; no content leakage |
| Read access without share access | POST /share + valid CSRF token | Rejected; ACL unchanged |
| Share access without CSRF | POST /share using cookie/session | Rejected by CSRF; ACL unchanged |
| Share access and valid CSRF | POST /share on permitted document | Updates ACL only per policy, valid audit |
| Data export | Select multiple document IDs | Exports only permitted documents; handles forbidden IDs per clear policy |
| Mass assignment | PUT with unauthorized `tenantId`/`ownerId`/`approved` | Forbidden fields remain unchanged |
| Private file download | Direct GET by storage key / URL | Permissions cannot be bypassed via alternate path |
| Unusual URL | Path with suspicious encoded slashes/semicolons | Handled consistently by firewall/proxy |
| Untrusted CORS origin | Browser JS from unknown origin | Not granted read access outside allowlist |
| XSS / CSP | Preview containing untrusted script | Data encoded/sanitized; CSP restricts execution |
| Clickjacking | Unknown origin embeds admin page | Browser blocks framing per frame policy |
| Logout | Reuse old session cookie | Cannot access authenticated resources |
| Caching | Read confidential document then inspect response | Not stored in unintended caches |
| HSTS | Valid HTTPS visit | Receives HSTS policy matching deployed scope |

Do not assert only HTTP `403`. For writes, assert that **the database/ACL is unchanged** after a rejected request. For reads, assert **no sensitive payload leaks** in responses, downloads, or logs. `400` may come from parsers/firewalls/proxies; `403` may come from CSRF, route authorization, or object policies.

### 16.2. MockMvc: Testing Authorization and CSRF in Servlet

Example using `spring-security-test`; the test fixture must have document 42 in tenant A and `bob` in tenant B. Integrate `MockMvc` with the Spring Security filter chain.

```java
// Bob has general DOC_READ authority, but does not belong to document 42's tenant.
mvc.perform(get("/api/documents/42")
        .with(user("bob").authorities(
            new SimpleGrantedAuthority("DOC_READ"))))
    .andExpect(status().isForbidden());

// Alice has DOC_SHARE, but POST is missing the CSRF token.
mvc.perform(post("/api/documents/42/share")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("DOC_SHARE"))))
    .andExpect(status().isForbidden());

// With a valid CSRF token, the request passes the CSRF layer;
// document and recipient permissions must still be verified.
mvc.perform(post("/api/documents/42/share")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("DOC_SHARE")))
        .with(csrf()));
```

`with(user(...))` and `with(csrf())` are test helpers; they do not test password hashing, real login flows, or real tokens. Add integration tests using the real auth model to verify session rotation, cookie attributes, and logout.

### 16.3. WebTestClient: Testing Authorization in WebFlux

For bearer-only WebFlux, `mockJwt()` can test endpoint permissions:

```java
// Read scope only: not permitted to perform share action.
webTestClient.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_documents.read")))
    .post()
    .uri("/api/documents/42/share")
    .exchange()
    .expectStatus().isForbidden();

// Share scope present: owner, tenant, and ACL checks still apply.
webTestClient.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_documents.share")))
    .post()
    .uri("/api/documents/42/share")
    .exchange();
```

`mockJwt()` creates a mock principal to test authorization policies; it **does not prove** the real JWT decoder checks signatures, issuers, or audiences correctly. Test malformed tokens and the real decoder/resource server separately. If the WebFlux app uses cookies, use reactive CSRF test support such as `csrf()` and verify requests fail without a token.

### 16.4. Inspecting CORS, Headers, and Cookies

```bash
# Observe preflight. curl does not enforce browser CORS policies itself.
curl -i -X OPTIONS https://api.example.com/api/documents/42 \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: GET'

# Observe CSP, HSTS, cache, frame, and cookie headers over HTTPS.
curl -I https://app.example.com/
```

Compare against `Origin: https://untrusted.example.net`. Then verify in a **real browser** that CORS/CSP/frame policies are enforced and cookies respect `SameSite`/`Secure`. If SSL/TLS terminates at a proxy, inspect the response **received by the browser**, not just the direct backend response.

## 17. Diagnosing When a Resource Is Not Protected as Expected

An issue often follows a chain: browser sends request → proxy alters URL/scheme → security chain is selected → firewall/CSRF/authentication/authorization decides → service checks the object → response is cached or handled by the browser. Locating the exact failure point avoids disabling working protections.

| Symptom | Possibilities to Check | Investigation Path |
| --- | --- | --- |
| API returns document to wrong tenant | Missing object authorization, overlooked secondary route | Audit all read/download/export/preview routes; add cross-tenant tests |
| GET list is safe but export leaks data | Export skips per-object scoping | Filter/verify the full result set before exporting |
| POST gets `403` despite login | Missing/expired CSRF or missing permission | Inspect token, cookie, chain, then route and service permissions |
| OPTIONS gets `401/403` | Preflight blocked by auth, misconfigured CORS | Place CORS handling before auth that could block preflights |
| Browser reports CORS error, curl returns 200 | Browser denied permission to read response | Check allow-origin, credentials, methods, headers, `Vary` |
| URL with `%2F` returns `400` | Parser, proxy, or HTTP firewall | Identify rejecting layer and path normalization rules |
| Preview page blocks scripts | CSP working or frontend uses inline script | Check violation reports, fix templates/nonces/hashes and data |
| Cookie lost after redirect | SameSite/Secure/Domain/Path, scheme | Inspect browser devtools, HTTPS, and trusted proxy config |
| Missing HSTS in production | TLS termination, headers stripped by gateway | Inspect the HTTPS response reaching the browser |
| Revoked file still readable via signed URL | URL TTL/revocation, storage policy | Audit link issuance, caching, and access checks |
| Secrets appear in access logs | Token placed in logged URL/header | Redact logs, change how secrets are passed, control retention |

### Workflow for Analyzing a Request

1. **Identify the specific asset and action:** which document, which fields, read/share/delete/export?
2. **Identify caller and credentials:** cookie/session, bearer token, service-to-service, webhook? Are ambient credentials used?
3. **Check network boundaries:** scheme, host, path before/after proxy, trusted headers, CORS preflight if applicable.
4. **Identify the security chain:** Servlet or Reactive, which matcher, chain order, active CSRF/CORS/header policies.
5. **Check permissions at both route and service:** authority, tenant, owner, ACL, state, and copies.
6. **Observe response and browser:** status, body, CSP/cache/frame/HSTS, cookie attributes; never log real tokens in shared logs.
7. **Write regression tests:** confirm authorized users retain access while unauthorized actors/paths stay blocked.

## 18. Exercise: Building a Protection Map for a Feature

Suppose you are building an **"Internal Contract Sharing"** feature where:

- Employees upload PDFs and read their own content.
- Managers approve contracts for their assigned team.
- Document owners share contracts with colleagues in the same tenant.
- Authorized staff can export a list of approved contracts.
- An SPA frontend calls a cross-origin API; the browser uses session cookies.

Build the map as follows:

**Step 1 — Assets:** metadata, original PDF, preview, sharing ACL, approval signatures, session cookies, CSRF tokens, exports, logs, and audit records.

**Step 2 — Actions:** upload, read, download, preview, approve, share, revoke, export. Mark which actions mutate state.

**Step 3 — Permissions:** readers have per-contract access by tenant/ACL; approvers must be assigned; export must check every item; sharing must not cross tenants.

**Step 4 — HTTP/Browser:** since session cookies are used, keep CSRF on POST/PUT/DELETE; allow CORS only for the legitimate SPA origin; configure cookies and HTTPS/HSTS properly; serve file previews with safe content types and CSP; apply proper cache policies to sensitive responses.

**Step 5 — Testing:** create a same-tenant user without share access, a cross-tenant user, an unassigned manager, a share request missing CSRF, a disallowed origin, a spoofed file upload, and a direct GET to the storage URL. Verify rejected attempts neither alter ACLs nor leak PDFs.

### Review Table Template for Real Features

| Question to Fill In | Example for `POST /api/contracts/42/share` |
| --- | --- |
| Which asset is affected? | Sharing ACL of contract 42 |
| Which subject is allowed? | Owner or user with share permission per policy |
| Where is object-level check enforced? | Service verifies tenant, owner, ACL |
| How are credentials sent? | Session cookie |
| HTTP/browser attack vectors? | CSRF, session hijacking, bad CORS, ambiguous URLs |
| Server protections? | Authentication, route/method authorization, CSRF, HTTP firewall |
| Browser protections? | HTTPS, HSTS, cookie attributes, CSP on sensitive UI |
| Negative tests? | Cross-tenant share, missing token, untrusted origin, expired session |
| Positive tests? | Owner shares with valid recipient and ACL updates exactly once |
| Required logs/audit? | Who shared, which document, with whom, outcome; omit cookies |

This table works well for reviewing every new endpoint, especially paths creating copies like downloads, exports, and previews.

## 19. Pre-Release Summary Checklist

- [ ] Every resource type has an inventory of endpoints, copies, owners, and sensitivity levels.
- [ ] Every operation has a **subject × resource × action × context** rule.
- [ ] Sensitive routes require authentication and appropriate functional permissions.
- [ ] Services enforce tenant/owner/ACL and field-level authorization, including downloads/exports.
- [ ] All state-changing actions use proper HTTP methods; cookie/session flows enforce valid CSRF tokens.
- [ ] CORS grants cross-origin read access only to needed frontends; preflights are not blocked for lacking cookies.
- [ ] Content policies cover uploads, previews, and downloads; responses set sound MIME/cache headers.
- [ ] CSP, frame policy, and HSTS are verified in a browser behind the reverse proxy.
- [ ] HTTP firewall and route matchers handle anomalous URLs consistently.
- [ ] Sessions/cookies/tokens have a clear lifecycle: login, rotation, timeout, logout, and revocation as needed.
- [ ] Tests cover cross-tenant accounts, missing authorities, missing CSRF, direct file URLs, untrusted origins, and bulk exports.
- [ ] Logs/audits support traceability without leaking passwords, session IDs, CSRF tokens, or bearer tokens.

## 20. Official Reference Documentation

The references below help verify APIs, defaults, and testing approaches for your **actual Spring Security version**. Code snippets in this lesson are educational examples; add imports, dependencies, and business logic before production use.

- [Spring Security — Authorize HTTP Requests (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Authorization in Reactive](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — CSRF in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — CSRF in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — CORS in Servlet](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — CORS in WebFlux](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — HTTP response headers in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — HTTP response headers in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — HTTP Firewall in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — HTTP Firewall in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Session Management (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Testing with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)

**Takeaway:** only when you know **which assets hold value, who can do what to them, which HTTP/browser boundaries they cross, and how to verify each boundary** can you design targeted Spring Security configurations. Securing paths is the first step; protecting data and actions throughout their entire lifecycle is the goal.
