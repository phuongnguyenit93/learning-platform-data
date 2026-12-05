# Placing Each Protection Layer Within the Application's Threat Model

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners have encountered many mechanisms such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, cookie/session protection, and HTTP protection for both Servlet and Reactive stacks. In real-world implementation, the hard problem is not enabling as many configurations as possible, but **knowing which threat each configuration mitigates, at which boundary, under which assumptions, and with what testing evidence**.

An application can configure a very strict CSP yet still have SQL injection; enable CSRF tokens properly yet still allow a user to download files belonging to another tenant; reject anomalous URLs with `StrictHttpFirewall` yet still read files from a `?path=...` parameter; or add rate limiting in a Controller while still letting a proxy write oversized uploads to disk before the request reaches Spring Security. All of these are symptoms of **applying a technically valid control to the wrong threat model**.

This lesson belongs to the **Protection Boundaries** chapter, guiding how to build a **verifiable threat model** and then map technical mechanisms into their exact scope. The goal is not to diminish the value of Spring Security: it is very useful at the inbound HTTP/browser boundary, but it cannot on its own take responsibility for authorization of every business record, controlling every SQL query, every file on disk, or every outbound socket.

The central question:

> **What asset are we protecting, from which specific action, caused by which actor, at which boundary — and which defense layer can block that exact action before harm occurs?**

The running scenario is the **DocumentHub** application, a document management system for multiple organizations (tenants). It has a browser UI using cookie sessions, a mobile API using Bearer tokens, document upload/download functionality, search, report generation, link previews, partner calls, and background file processing. The code examples illustrate Java 17+, Spring Boot 3.x, and Spring Security 6.x. The Servlet and Reactive snippets are **two independent deployment variants** and must not be mixed verbatim in the same application context.

## 1. Learning Outcomes

After this lesson, learners can:

- Describe **asset, actor, entry point, data flow, trust boundary, threat, impact, mitigation, residual risk** in business language.
- Draw flows from browser/mobile client through ingress, Spring Security, service, database, filesystem, job worker, and outbound HTTP client.
- Distinguish risks across **authentication, authorization, CSRF, CORS, XSS/CSP, clickjacking, HTTP downgrade, session theft/fixation, request smuggling/normalization, SQL injection, path traversal, SSRF, and resource exhaustion**.
- Clearly determine which layers belong to **Spring Security**, which belong to service/repository, and which belong to ingress, OS/network, and operations.
- Choose separate security chains for browser sessions and machine/API bearer tokens when threat models differ; avoid disabling CSRF indiscriminately.
- Explain the difference between **CORS response reading in the browser** and **server-side permission/network policy**.
- Map security headers (CSP, frame protections, HSTS, nosniff, Referrer-Policy, Cache-Control) to the types of risk they reduce; do not use headers as a promise against all XSS or data leaks.
- Verify session/cookie settings, CSRF token lifecycle, login/logout, and the impact of reverse proxy TLS.
- Design object-level authorization and data/query/file/network boundaries independently from URL-level role authorization.
- Choose request, rate, concurrency, bytes/quota, and background job limits according to resource budgets.
- Write a verification plan: unit, MockMvc, WebTestClient, browser tests, integration tests with gateway/database/network, and production observability.
- Present a risk register with owner, assumptions, residual risk, evidence, priority, and rollout conditions.

## 2. Case Study: What Assets Does DocumentHub Have?

Suppose a tenant `acme` has internal documents, while `beta` is another tenant. User Alice has the `DOCUMENT_EDITOR` role in `acme` but has no permissions in `beta`. Some files must undergo malware scanning before download. The service stores records in PostgreSQL, file contents in private object storage, and calls a fixed external partner to analyze metadata.

### 2.1. List Assets Before Listing Technologies

| Asset | Security objective | Consequences if compromised |
| --- | --- | --- |
| Alice's cookie session | Confidentiality, integrity, reasonable lifetime | Session hijacking, acting under Alice's identity |
| `acme` and `beta` documents | Confidentiality, per-tenant authorization | Cross-tenant data exposure |
| Mobile client API Bearer token | Confidentiality, issuer/audience/expiry validation | Unauthorized API access |
| Database records and query results | Integrity, confidentiality | SQLi, data modification, reading records without permission |
| Private storage files | Containment, owner control, integrity | Path traversal, file loss/overwriting |
| Background scan/report queue | Availability, lifecycle | Queue overload, unscanned files published |
| HTTP outbound capability | Destination authorization | SSRF to internal/metadata services |
| Browser UI | Script integrity, framing safety | XSS, clickjacking, exfiltration |
| Public ingress, sessions, worker pool | Availability | Exhaustion, denial of service |
| Secrets, signing keys, cloud credentials | Confidentiality, least privilege | Lateral movement and broad privilege escalation |
| Logs/metrics/traces | Integrity, confidentiality | Token, URL, and sensitive data leaks via telemetry |

A single asset may require multiple **objectives**. For example, a file has confidentiality (not leaked), integrity (not modified), and availability (still downloadable during malicious traffic). An XSS mitigation does not automatically solve scanner availability.

### 2.2. Classify Actors and Trust Levels

- **Anonymous user:** has no verified identity; can send requests to public endpoints such as login and landing pages.
- **Authenticated user in tenant A:** allowed to perform certain actions but **not unconditionally trusted**; may attempt operations on tenant B or exceed quotas.
- **User's browser:** holds cookies automatically attached according to browser rules; may be navigated to another malicious site.
- **Third-party website:** can cause the user's browser to issue requests under certain conditions, but is governed by Same Origin Policy/CORS when reading responses.
- **Partner/API client:** holds a token, mTLS, or contract signature; an authenticated partner can still send malformed payloads.
- **Background worker:** runs outside browser security filters; has its own credentials and network rights, and can be influenced by data from the queue.
- **Operator/configuration:** has higher privileges but still requires change control, least privilege, and auditing.
- **Libraries/SDKs/parsers:** not an intentional actor, but **points of behavior execution** triggered by untrusted input.

Key takeaway: **"authenticated" does not mean "the user's data and requests are trustworthy"**. Authentication confirms identity; it does not grant permission for all records or any network destination.

## 3. Draw Data Flows and Trust Boundaries Before Choosing Controls

```mermaid
flowchart LR
    B["Browser session / cookies"] --> I["Internet / Edge / TLS proxy"]
    M["Mobile app / Bearer token"] --> I
    I --> H["HTTP server: Tomcat or Netty"]
    H --> S["Spring Security inbound chain"]
    S --> C["Controller / validation"]
    C --> D["Domain service: owner/tenant/quota"]
    D --> Q["Database query/repository"]
    D --> O["Private object/file storage"]
    D --> J["Job queue"]
    J --> W["Worker / scanner / renderer"]
    D --> E["Outbound HTTP client"]
    E --> G["Egress proxy / network policy"]
    G --> P["Trusted partner"]
    W --> G
    O --> R["Download response"]
    R --> B
    subgraph "Distinct boundaries"
       I
       S
       D
       O
       G
    end
```

The diagram shows at least six points that must be evaluated separately:

1. **Internet → ingress:** TLS termination, host/proxy routing, request size/timeout, trusted client identity, DDoS/rate.
2. **HTTP server → Spring Security:** URL parsing, request matching, authentication, CSRF, authorization, and response headers.
3. **Spring Security → domain service:** what type of action is the actor allowed to perform, **on which resource**, in which tenant?
4. **Service → database/file/object storage:** SQL binding, row authorization, key/path containment, storage rights, quotas.
5. **Service/worker → outbound network:** who decides the URL/hostname/IP/port, outgoing credentials, and redirects?
6. **Server → browser:** is content rendered as text or script, can it be framed, loaded over HTTPS, cached, and are session cookies configured properly?

If a team simply puts a generic label "Spring Security" over the entire diagram, the threat model will be incomplete. If they only place CSP on the browser while ignoring database read permissions, the system still has a server-side data vulnerability.

### 3.1. A Data Flow Diagram Need Not Be Overly Detailed, Only Verifiable

Each arrow should answer:

- Who initiates it? Is it authenticated?
- What data crosses it (token, ID, file, URL, query, JSON)?
- Where are the format/size/trust of the data established?
- Are any secrets attached?
- Does the target service have privileges that the initiator does not?
- Where could it be replayed, redirected, retried, or re-executed after the request finishes?
- When rejected, have resources already been consumed or side effects triggered?

For example, an upload operation is not merely "browser sends file to Controller": a proxy may write a temporary file, a multipart parser may parse before CSRF, a scanner may run asynchronously, a record only becomes ACTIVE after scanning, and download permission is checked at the time of use.

## 4. Write Concrete Threat Scenarios: Who Does What, Where, and With What Harm?

A threat needs a clearer behavioral description than "prevent hacking." For example:

> **Actor:** user Alice authenticated in tenant `acme`.  
> **Entry point:** `GET /api/documents/{id}/download`.  
> **Input:** `id` of a document belonging to `beta`.  
> **Trust boundary:** route authorization to domain object authorization.  
> **Threat:** Broken Object Level Authorization (BOLA/IDOR).  
> **Impact:** exposure of tenant `beta` file.  
> **Mitigation:** query by `documentId` and the verified principal's permission/tenant, without using a client-supplied tenantId.  
> **Evidence:** test that Alice receives 404/403 per contract and the service/storage never opens `beta`'s key.

The protection layer must sit in the **service/repository**. A URL matcher `hasRole("DOCUMENT_READER")` may still be needed to guard the endpoint category, but it does not solve BOLA because Alice may hold that role.

### 4.1. Use STRIDE as a Set of Questions, Not Automatic Answers

| STRIDE category | Question for DocumentHub | Related controls |
| --- | --- | --- |
| **S — Spoofing** | Can an attacker spoof a user, API client, or proxy source? | Authentication, token signature/issuer/audience, trusted proxy, session protection |
| **T — Tampering** | Can an attacker alter metadata, upload content, SQL queries, or object keys? | Authorization, input validation, parameterized SQL, integrity control |
| **R — Repudiation** | Can someone deny an upload/delete or permission change? | Auditing with actor/tenant/correlation ID, log integrity |
| **I — Information Disclosure** | Can someone view another tenant's files, leak tokens, or trigger XSS or metadata SSRF? | BOLA checks, CSP/output encoding, storage/egress policy, secret handling |
| **D — Denial of Service** | Can someone send too many requests, multipart parts, or create too many report jobs? | Rate limits, bytes/part limits, concurrency, quotas, load shedding |
| **E — Elevation of Privilege** | Can someone escalate from Viewer to Admin, exploit a confused deputy, or abuse a privilege gap? | Fine-grained authorization, least privilege, service identities, audit |

STRIDE helps remember different classes of questions, but **it does not automatically point to the exact Spring Security API**. Each scenario must be linked to an asset, trust boundary, code path, and test.

### 4.2. Abuse Cases and Residual Risk

For instance, a CSRF token can block forged POST forms from another site, but if the application has **stored XSS**, a script running on the same origin can act within the user's session. CSRF remains important, yet it is not the primary defense against XSS. Conversely, a strong CSP can reduce some XSS exploitation paths, but it does not fix concatenated SQL queries or missing backend tenant checks.

A proper threat model must record both **mitigation** and **residual risk**:

```text
Threat: cross-site POST changing email
Primary: CSRF token on unsafe cookie-auth requests
Complementary: SameSite cookie, Origin/Fetch Metadata checks where appropriate
Residual: same-origin XSS can abuse the session, API logic may contain bugs
Verification: cross-site form is rejected; valid form succeeds
```

## 5. Control-to-Threat Mapping Table

| Control | Primary target/behavior protected | Enforcement location | Does not replace |
| --- | --- | --- | --- |
| **Authentication** | Caller identity spoofing | Spring Security filter/manager/resource server | Object authorization, request budget |
| **Route/method authorization** | Calling an endpoint without the required role | `SecurityFilterChain` / `SecurityWebFilterChain` | Permissions on individual document/tenant/row |
| **Object-level authorization** | IDOR/BOLA, cross-tenant data | Service/repository/storage access layer | CSRF, HTTP firewall |
| **CSRF token** | Unintended unsafe browser requests using ambient cookie credentials | `CsrfFilter` / `CsrfWebFilter` | XSS, SQLi, SSRF, resource exhaustion |
| **SameSite cookie** | Reduces some cross-site cookie sending contexts | Browser cookie policy | CSRF token in every threat model |
| **CORS** | Cross-origin browser scripts reading responses and certain browser requests | Browser + CORS response/preflight handling | Authentication, CSRF, server-to-server egress control |
| **CSP** | Reduces ability to run/load unauthorized active content in the browser | Browser receiving the CSP header | Output encoding, eliminating XSS sources, authorization |
| **Frame protection** | Clickjacking/UI redressing via framing | `frame-ancestors`/`X-Frame-Options` in the browser | Phishing, authorization |
| **HSTS + TLS** | HTTP downgrade/transport insecurity for browser and host | Browser/HTTPS termination | CSRF, XSS, backend-to-backend TLS |
| **Nosniff / download policy** | Certain MIME confusion and active file rendering issues | Browser response handling | File content validation/malware scanning |
| **Referrer-Policy** | Governs URL data sent in Referer | Browser navigation/fetch | Preventing URL tokens from appearing in logs/history |
| **Cache-Control** | Reduces accidental caching of sensitive data | Browser/intermediary cache (per directives) | Server authorization or data revocation |
| **HTTP firewall** | Requests with dangerous method/path representations in inbound Servlet chain | `HttpFirewall` / `StrictHttpFirewall` | Path traversal in file service, SQL injection |
| **Session fixation/protection** | Session lifecycle and cookie credential misuse | Session/authentication infrastructure | BOLA, malware, network isolation |
| **Parameterized queries** | SQL injection | JDBC/JPA/R2DBC/repository | CSRF, route authorization, tenant checks |
| **File/path containment** | Traversal, symlink, files outside storage root | File service + OS | Read permission on another tenant's file within the same root |
| **Outbound destination policy** | SSRF, egress to internal/cloud metadata | HTTP client/egress gateway | Inbound CORS/CSP |
| **Rate/concurrency/size limits** | Resource exhaustion, abuse | Edge, HTTP server, app, worker | Injection, authn/authz |
| **Audit/monitoring** | Detection, forensics, proving behavior | All layers | Blocking bad requests when enforcement is absent |

Not every row needs to apply to every endpoint. Public static documents do not need the same object authorization logic as private documents; a machine-to-machine bearer API does not carry the same CSRF risk as a cookie-based browser session; a webhook requires signature/replay validation that form login does not solve.

### 5.1. Minimum Control Set Depends on the Use Case

- **Browser session / state-changing POST:** authentication, authorization, CSRF token, cookie settings, TLS, input validation, quotas.
- **Public read-only API:** request size/timeouts, rate/connection limits, content validation, cache/privacy policy; authentication depending on data.
- **Bearer-token API without ambient cookies:** token validation, scope/tenant authorization, request limits, and logging; CSRF threat model differs from browser sessions.
- **PDF upload:** per-file/total multipart/part limits, private storage, owner rights, scanning, rate/concurrency, CSRF when using browser cookies.
- **Private download:** object authorization, private key mapping, Content-Disposition/nosniff/cache policy, download bandwidth quotas.
- **Outbound link preview:** HTTPS destination policy, DNS/connect-time IP/redirect control, egress isolation, bytes/time limits.
- **Report/job generation:** owner/tenant authorization, idempotency, queue/concurrency budgets, bounded data export, auditing.

### 5.2. The "Block Before Harm" Principle, Without Blindly Trusting Order

A request might be rejected with `403` by Spring Security after the reverse proxy has already buffered the body, or after the multipart parser has created a temporary file. Therefore, for availability, body, connection, and temp disk limits must sit **before or independent of** domain processing. For object authorization, check before querying/exporting/streaming the file. For SSRF, verify the **actual connection destination**, not just the initial URL parse.

## 6. A Repeatable Threat Modeling Process

Threat modeling should not be a one-time diagram drawn before release. Every change to routes, authentication, storage, partners, or infrastructure can introduce a **new boundary**.

1. **Define scope:** routes, actors, assets, Servlet/Reactive, production deployment.
2. **Enumerate data flows:** browser/session, bearer API, file upload, DB, job queue, outbound integrations.
3. **Mark boundaries:** Internet → edge; HTTP request → security chain; security → domain service; service → DB/storage; worker → network; response → browser.
4. **Describe specific threat scenarios:** which actor sends what input to which entry point to harm which asset?
5. **Identify primary mitigation:** place it at the layer with sufficient context and capability to stop the wrongful action **before harm**.
6. **Add defense in depth:** reduce success probability, blast radius, and recurrence.
7. **Record assumptions/residual risk:** is the proxy trusted? Is the file root immutable? Does the browser hold ambient cookies? What network egress does the backend have?
8. **Choose evidence:** unit, security slice, browser, DB/file/network integration, staging load tests.
9. **Assign owner and review date:** backend domain, frontend, platform, SRE, or security reviewer.
10. **Update on changes:** adding an SPA origin, switching from session to JWT, adding a partner URL, upgrading the HTTP server, or changing CDN.

### 6.1. Sample Risk Register

| ID | Threat scenario | Asset and impact | Primary owner | Primary mitigation | Evidence |
| --- | --- | --- | --- | --- | --- |
| T-01 | Another website POSTs an email change using Alice's cookie | Profile integrity | Auth/backend | CSRF token in browser session flow | MockMvc + browser cross-site test |
| T-02 | Alice downloads a document of tenant `beta` | Cross-tenant confidentiality | Domain | Owner/tenant check at service/repository | Two-tenant integration test |
| T-03 | Preview URL points to cloud metadata | Secrets and network | Integration/platform | Fixed origin, deny-by-default network egress | Fake upstream + network test |
| T-04 | PDF upload causes scan CPU exhaustion | Availability | Worker/platform | Size limit, worker CPU/time/concurrency budgets | File parser/load tests |
| T-05 | Preview title is rendered as script | Browser integrity | Frontend | Contextual encoding, safe DOM APIs, complementary CSP | Browser XSS regression |
| T-06 | Session cookie transmitted over HTTP | Session confidentiality | Platform/auth | TLS + Secure cookie + HSTS | TLS/cookie/header tests |
| T-07 | Same API abused across multiple app instances | Availability/fairness | Gateway/backend | Distributed limiter and quota/concurrency | Two-node/load tests |

**A single risk may involve multiple collaborating owners**, but one person must be accountable for closing/verifying it. For example, T-03 requires both application URL policy and infrastructure egress rules.

### 6.2. Prioritize by Consequence, Not by Control Count

Consider: asset sensitivity, number of affected tenants, public vs. authenticated exposure, exploitation difficulty, process privileges, detectability, and business context. High severity does not mean "turn on more security headers"; the root cause must be fixed at the corresponding boundary.

## 7. CSRF: Forged Requests Through the Browser Using Ambient Credentials

### 7.1. CSRF Scenario

Alice is logged in with a cookie session. Another website tries to make her browser send:

```http
POST /account/change-email HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=<cookie automatically attached by the browser if cookie rules allow>
Content-Type: application/x-www-form-urlencoded

email=unapproved@example.test
```

The risk is that the browser carries a valid session, yet **Alice did not intentionally initiate this state-changing action**. Spring Security provides `CsrfFilter` (Servlet) and `CsrfWebFilter` (Reactive) to verify tokens on unsafe methods according to policy.

### 7.2. Authentication/Roles Do Not Prevent Intent Forgery

Alice having role `ACCOUNT_EDITOR` means **Alice is authorized** to change the email. It does not prove the request truly came from an action Alice chose. With browser cookie sessions, a CSRF token helps protect against **forged unsafe requests**. Never turn email changes or file deletions into GET requests to bypass CSRF; GET must preserve safe semantics.

### 7.3. Tokens in Forms and HTTP Headers

```http
POST /api/documents HTTP/1.1
Cookie: JSESSIONID=...
X-CSRF-TOKEN: <token provided by the server for the session>

{"title":"Document"}
```

- Use the configured token/header names and `CsrfTokenRepository`/handler; do not hardcode them if integration changes.
- Do not put the token in a URL query string because logs, Referer, and browser history can store it.
- When uploading multipart via JavaScript, a CSRF header can avoid parsing the body just to extract the token in some configurations; ingress/proxies may still buffer the body before Spring Security checks it.
- Handle expired tokens/sessions, login/logout, and the token lifecycle properly in the frontend.
- `SameSite` cookies and `Origin`/Fetch Metadata checks provide defense in depth depending on the threat model, and **do not replace CSRF tokens** in flows using ambient cookies.

### 7.4. A Stateless Bearer API Is Not the Same as a Browser Cookie API

A resource server where clients explicitly send tokens in `Authorization: Bearer ...`, **without using cookies or browser auto-attached credentials**, has a different threat model. You can use a separate security chain and consider disabling CSRF **only for scopes that genuinely do not use ambient credentials**.

Do not assume "JSON/REST API" is a reason to disable CSRF globally. An SPA might still use `JSESSIONID` or auto-attached Bearer cookies; in that case CSRF can still apply.

### 7.5. What CSRF Does Not Solve

| Behavior | Is CSRF the primary mitigation? | Required layer |
| --- | --- | --- |
| Another website forges a POST email change with Alice's cookie | **Yes** | CSRF token, cookies, complementary Origin checks |
| Alice manually submits tenant `beta`'s ID | No | Object-level authorization |
| Stored XSS on DocumentHub's same origin | Insufficient | Output encoding, supporting CSP |
| File uploads 100 times/minute | No | Rate, quotas, size/concurrency |
| User enters an outbound URL pointing to internal metadata | No | SSRF egress policy |
| SQL query concatenating user input | No | Parameterized queries |

**Primary boundary of CSRF:** browser → inbound HTTP request, not object permissions or outbound networking.

## 8. CORS: Browser Script Response Access, Not Authentication

Frontend `https://app.example.test` calling API `https://api.example.test` is cross-origin. The browser may send a preflight and evaluate CORS headers when deciding whether JavaScript may access the response.

### 8.1. What Question Does CORS Answer?

> **Scripts running from which origins are permitted by the browser to interact cross-origin and read responses under the CORS policy?**

CORS does not decide whether an actor may download a document, whether a request is CSRF, whether the Java server may call an internal network, or whether a non-browser client may send HTTP requests.

### 8.2. Reflecting Arbitrary Origins Is Very Dangerous

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browser credentialed CORS rejects wildcard origins under standard semantics. However, a common real-world bug is a server **reflecting any Origin from the request** and enabling credentials — inadvertently exposing responses to untrusted websites.

You need an exact origin allowlist, necessary methods/headers, and a clear credential policy. Do not use an overly broad domain regex or allow all subdomains if any subdomain could be taken over.

### 8.3. Preflight Before Authentication When Integrated Properly

```http
OPTIONS /api/documents HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

A preflight request differs from the actual POST and typically carries no session cookie. If security enforces authentication before CORS handling, false 401/403 errors can occur. Use the proper Spring Security CORS integration; even when preflight succeeds, **the real POST must still pass authentication, CSRF, and domain authorization**.

### 8.4. SameSite Differs from Same Origin Policy

Two subdomains can share the same "site" while being different "origins." `SameSite` governs cookie sending in site contexts, whereas CORS evaluates origins. A cross-origin SPA using cookie sessions may simultaneously need a CORS allowlist, credentialed fetch, cookie attributes, and CSRF tokens; never treat one layer as proof that another has been handled.

## 9. XSS: Output Encoding Is Primary; CSP Is Supporting

For example, a user-supplied document `title`:

```text
<img src=x onerror=...>
```

If rendered via DOM `innerHTML` or a template without context-appropriate escaping, the browser can interpret data as executable code. The threat lies at **untrusted data → browser execution context**.

**Primary mitigations:** context-aware output encoding, template autoescaping, DOM `textContent` for text, proper sanitization for rich HTML, avoiding `eval` and unsafe DOM sinks. HTML body, attribute, URL, script, and style contexts must each be tested separately; HTML escaping is not safe in every context.

### 9.1. Sample CSP and Its Scope

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

- `script-src` restricts script sources but does not fix the underlying XSS sink; same-origin gadgets or compromised assets remain a risk.
- `object-src 'none'` reduces the risk of loading plugin/object content.
- `base-uri 'self'` restricts modifying the base URL via HTML.
- `frame-ancestors 'none'` protects the page **from being embedded in frames**, which is not the same purpose as `frame-src`.
- The policy must be expanded carefully for img/font/connect/workers and nonce/hash if required by the frontend.
- Nonces must be fresh and unpredictable per response; never hardcode them in shared config.
- CSP should be rolled out gradually with `Content-Security-Policy-Report-Only` before enforcement, reviewing violations and avoiding sensitive data in reports.

**Do not use `'unsafe-inline'` or broad wildcard sources indiscriminately** just to make the app run: that undermines XSS protection. Equally, do not deploy a CSP that breaks user login/scripts without regression/browser tests.

### 9.2. Browser CSP Does Not Block the Backend

`connect-src 'self'` can restrict connections initiated by browser scripts, **not** `WebClient` or Java `HttpClient` on the server calling `http://127.0.0.1` or a metadata service. SSRF requires dedicated URL destination policies and network egress enforcement.

### 9.3. CSP Does Not Guarantee Zero XSS

Trusted scripts can mishandle input; DOM XSS can arise through unsafe sinks. Trusted Types, sandboxed preview origins, and DOM policies can serve as defense in depth where browser support fits; they do not replace fixing where untrusted input is inserted.

## 10. Security Headers Matched to Threat and Response Class

### 10.1. Clickjacking Protection

If framing is not needed, use CSP `frame-ancestors 'none'` and consider `X-Frame-Options: DENY` for compatibility. If a partner portal needs an iframe, allowlist the genuinely permitted origins instead of disabling all frame protections. `frame-src` controls **what pages you embed**, whereas `frame-ancestors` controls **who may embed your page**.

### 10.2. HTTPS/HSTS Protects Browser Transport

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

HSTS is only accepted over valid HTTPS and applies per browser host policy. `includeSubDomains` affects subdomains; verify they support HTTPS before enabling. `preload` has strict criteria and its own governance lifecycle; do not add it to production just to boost a header scanner score.

If TLS terminates at a proxy but Spring sees `http` due to misconfigured forwarded headers, HSTS generation/redirect logic can misfire. **Only trust forwarded headers from trusted proxies**, and configure proxy/security groups properly. HSTS does not stop CSRF, XSS, SQLi, or server outbound HTTP.

### 10.3. Nosniff and File Downloads

`X-Content-Type-Options: nosniff` helps curb some MIME confusion, but does not prove an uploaded file is a clean PDF. For private documents, use `Content-Disposition: attachment`, verified content types, cache policies, and owner authorization. Do not serve arbitrary user HTML/SVG under a trusted application origin where the browser can execute active content.

### 10.4. Referrer-Policy Does Not Make Token-Bearing URLs Safe

`Referrer-Policy: strict-origin-when-cross-origin` or a stricter policy limits Referer data when compliant browsers follow it, but URLs can still end up in logs, history, bookmarks, analytics, and proxy traces. **Never put CSRF/access tokens in query strings** and rely on a header to assume secrets cannot leak.

### 10.5. Cache-Control Tailored to Content Sensitivity

```http
Cache-Control: no-store
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
```

`no-store` reduces directive-governed caching of responses; it does not revoke bytes already downloaded. For private data, cache keys must account for authentication/cookies/tenants; for public static assets, proper caching reduces load. Do not slap `no-store` blindly on every resource while ignoring cross-user CDN caching possibilities.

### 10.6. Why Is There No Single Optimal Header Set for Every Response?

- `frame-ancestors 'none'` protects private pages but breaks partner portals needing iframes.
- `Cache-Control: no-store` suits private data but destroys static content cache efficiency.
- HSTS `includeSubDomains` helps when all subdomains support HTTPS, yet causes major outages if a legacy HTTP service remains.
- Strict CSP works well when the frontend is prepared, but can block legitimate integration scripts.
- COOP/COEP/CORP have their own cross-origin isolation semantics requiring resource compatibility evaluation.

**Header sets must be categorized by response class and threat scenario**, then browser-tested. A high header score alone does not prove an application has no data access flaws.

## 11. Sessions, Cookies, Login/Logout: Protecting Identity Without Confusing It With Data

### 11.1. A Session Is a Bearer Credential Typically Sent Automatically by the Browser

A session cookie is a high-value credential: anyone able to use the cookie in a valid context can act as that user until expiration/revocation, depending on the auth mechanism. Therefore:

- Use HTTPS on every hop outside trusted networks per threat model, and `Secure` cookies for HTTPS connections.
- Use `HttpOnly` so browser JavaScript cannot read the cookie directly; this reduces one cookie-theft path from XSS, though it **does not prevent a same-origin XSS script from sending requests using the session**.
- Choose `SameSite=Lax/Strict/None` according to frontend/SSO flows and cross-site requirements. `SameSite=None` requires `Secure` in modern browsers; SameSite does not replace CSRF tokens.
- Rotate/apply session fixation protection properly on authentication transitions; Spring Security provides default and customizable strategies.
- Configure idle/absolute session expiration and logout invalidation appropriately; require refresh/re-authentication for sensitive operations.
- Never log or place `JSESSIONID`, raw cookies, or tokens into URLs, logs, tracing, or analytics.
- Do not configure overly broad shared session cookies across subdomains that the organization does not securely control.

### 11.2. Cookie/Session Configuration in a Spring Boot Servlet App

Example configuration for **an HTTPS cookie-session application**:

```yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
        same-site: lax
```

Actual scope and effect depend on the servlet container, reverse proxy, and Spring Boot version. When TLS terminates at ingress, configure secure scheme/forwarded headers properly, but **only trust approved proxies**—never accept arbitrary `Forwarded`/`X-Forwarded-*` headers from the Internet.

**Do not copy this YAML into a pure Bearer-token API server and assume requests magically become stateless.** Distinguish security chains, session creation policies, credentials, and actual endpoints. In WebFlux, cookie/session infrastructure differs from Servlet, so do not copy `server.servlet.session.*` expecting Reactive configuration.

### 11.3. Login/Logout Have Their Own Threat Model

- **Login CSRF** can cause a browser to be logged into an unintended account when relying on sessions; do not arbitrarily ignore login POSTs.
- **Logout** should be a properly verified unsafe method (e.g., POST) rather than exposing a state-changing GET logout.
- **Session fixation:** after login, the session must be replaced/rotated according to strategy so the old session ID no longer acts as the credential.
- **Concurrent sessions:** limiting active sessions can support certain risk models, but does not replace rate limits or account security.
- **Session expiration:** the frontend must safely handle 401/redirects, stale CSRF tokens, and unsaved form data.

### 11.4. Session Protection Does Not Grant Document Permissions

Even after Alice logs in over a well-protected cookie, Alice **still must not** read tenant `beta`'s documents. The session establishes identity/roles; **domain authorization** must check record permissions. That belongs to the trust boundary between security context and domain data, and cannot be fixed via cookie flags alone.

## 12. HTTP Firewall and URL Normalization: Protecting How Requests Are Interpreted

In Servlet stacks, `StrictHttpFirewall` (typically used by default in Spring Security) helps reject certain URL/method representations that could cause discrepancies between the container, security matchers, and the application—such as semicolons, encoded path segments, repeated separators, or unusual HTTP methods depending on policy/version.

### 12.1. The Dangerous Scenario Is Parsing/Matching Mismatch

```text
Ingress proxy sees URL form A
        |
        v
Servlet container normalizes to B
        |
        v
Security matcher inspects route C
        |
        v
Controller/resource resolver handles path D
```

If these four interpretations differ, a URL may be evaluated by the wrong matcher or resolve to an unexpected resource. The HTTP firewall helps reduce certain discrepancies **on inbound Servlet requests**; it does not solve every URL/parsing issue.

### 12.2. Do Not Relax the HTTP Firewall Just to Make a Broken URL "Work"

If the application needs a document ID, accepting `GET /documents/{uuid}` is far better than accepting raw paths containing `..`, encoded slashes, or semicolons. If the frontend needs complex queries, use a proper query/body schema; do not turn URL paths into filesystem paths.

A change like `setAllowSemicolon(true)` or allowing encoded slashes requires a threat model, compatibility justification, routing tests, and review of all proxy/container matchers. Never enable it merely because a random test hit a 400/`RequestRejectedException` while ignoring the boundary.

### 12.3. Why Doesn't an HTTP Firewall Solve Path Traversal in the Service?

```http
GET /download?name=../../secret.yml HTTP/1.1
Host: app.example.test
```

The request URL path `/download` looks normal; the dangerous data sits in a **query parameter**, JSON body, or DB record. `HttpFirewall` has no idea whether the service calls `Path.resolve(name)`. You need **document ID → server-controlled storage key → owner checks → filesystem containment** and OS permissions.

Similarly, SQL injection does not vanish simply because a query string contains characters allowed or rejected by the firewall; the service/repository must use proper **parameterized queries**.

### 12.4. Reactive Does Not Use Servlet StrictHttpFirewall Verbatim

WebFlux relies on Netty/reactive HTTP request processing, WebFilters, and `SecurityWebFilterChain`; Servlet `HttpFirewall` is not automatically applied as a generic firewall across Reactive connectors. When porting security logic from MVC to WebFlux, re-evaluate path matching, decoding, request parsing, filter ordering, and write dedicated **WebTestClient + real HTTP proxy tests**.

### 12.5. Notes on Reverse Proxies and Forwarded Headers

If the application trusts client-supplied `X-Forwarded-Proto: https` when ingress fails to sanitize it, redirects, secure context detection, or URL generation can go wrong. Never use raw `X-Forwarded-For` as the identity for rate limiting; it can be spoofed to create unbounded keys. **Trust comes from the configured and network-protected proxy chain**, not from a header string just because its name looks familiar.

## 13. Three-Tier Authorization: Route, Object, Storage

### 13.1. Route Authorization Only Answers Action-Type Questions

```java
http.authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET,
                "/api/documents/*/download")
            .hasRole("DOCUMENT_READER")
        .anyRequest().denyAll());
```

That rule can be valid: a viewer without the role cannot call download. Yet Alice, who holds `DOCUMENT_READER` in tenant `acme`, still **has no permission** to download files belonging to `beta`.

### 13.2. Record-Level Domain Authorization Needs Trusted Source Data

A safer pattern:

```text
Incoming documentId (untrusted)
       |
       v
Authenticated principal / tenant membership from trusted store
       |
       v
Repository query constrained by documentId AND allowed tenant/owner
       |
       v
Service checks document ACTIVE and permission for operation
       |
       v
Storage key server-controlled, private storage
       |
       v
File response
```

Never take `tenantId` from a query parameter or header and trust that the user has rights to that tenant. Even if the application supports "switch tenant," the active context must still have its **membership/role verified** before use.

### 13.3. JDBC Example Querying by Document and Membership

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class DocumentAccessRepository {

    public record AllowedDocument(
            UUID id, UUID tenantId, String storageKey) {}

    private final JdbcTemplate jdbc;

    public DocumentAccessRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<AllowedDocument> findReadable(
            UUID documentId, String authenticatedUsername) {

        List<AllowedDocument> found = jdbc.query("""
                SELECT d.id, d.tenant_id, d.storage_key
                FROM documents d
                JOIN tenant_memberships m
                  ON m.tenant_id = d.tenant_id
                WHERE d.id = ?
                  AND m.username = ?
                  AND m.can_read_documents = TRUE
                  AND d.state = 'ACTIVE'
                """,
                (rs, row) -> new AllowedDocument(
                        UUID.fromString(rs.getString("id")),
                        UUID.fromString(rs.getString("tenant_id")),
                        rs.getString("storage_key")),
                documentId, authenticatedUsername);

        return found.stream().findFirst();
    }
}
```

This is an illustrative schema; a real app needs a per-tenant grants/roles model and the right SQL dialect. The two `?` parameters keep `documentId` and the username as **bind values**, not concatenated SQL. If no row returns, the service returns an error without revealing documents from other tenants. `storageKey` must be server-generated/validated and used with a private storage client, never passed straight from HTTP to the filesystem.

**SQL parameterization solves SQL injection, while `JOIN tenant_memberships`/record permissions solve object authorization.** Both are required.

### 13.4. Method Security Is Complementary, Not a Replacement for Service Contracts

You can add `@PreAuthorize` with `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity` depending on the programming model, provided annotations check trustworthy conditions. If a method is invoked via self-invocation bypassing the proxy, or invoked through another job/adapter, the policy might not run as expected.

Good design means **the service API requires a security context/actor and always enforces policy**; method security aids enforcement and review rather than merely decorating endpoints.

### 13.5. Files Inside the Root Can Still Belong to Someone Else

Path containment blocks traversal outside the directory. It does not control owner/tenant boundaries when all files live **inside the same private root**. A user with read permission must not supply another tenant's storage key. Likewise, an object storage signed URL should only be issued after the app verifies permission for that specific record.

## 14. SQL Injection, File Traversal, and SSRF: Three Distinct Boundaries

### 14.1. SQL Injection Is the Input → SQL Program Boundary

Anti-pattern:

```java
// DO NOT USE: data can become SQL syntax.
String sql = "SELECT * FROM documents WHERE title = '"
        + title + "'";
```

Replace with bind parameters via `PreparedStatement`, `JdbcTemplate`, Spring Data JPA query parameters, or R2DBC `DatabaseClient.bind`. For `ORDER BY`, table/column names, or SQL identifiers that cannot be bound as normal values, use a **server-defined allowlist**, never concatenate raw input.

CORS, CSP, CSRF, and HTTP firewalls do not alter how a SQL string is interpreted by the database parser.

### 14.2. Path Traversal Is the Input → Filesystem Path Boundary

If a Controller receives `?filename=...` and calls `Files.readAllBytes(root.resolve(filename))`, SQL parameterization is irrelevant. Prefer **public UUID → metadata → server-generated key**; when relative paths are necessary, use `Path.normalize`/`startsWith(Path)`/`toRealPath` appropriately and understand symbolic links and TOCTOU. When the filesystem tree is mutable, handle-based access/OS isolation and file ownership policies are needed.

`StrictHttpFirewall` does not govern how `Path.resolve` handles a decoded parameter inside a service.

### 14.3. SSRF Is the Input → Outbound Network Destination Boundary

A service that accepts `url` and calls `WebClient.get().uri(url)` lets users influence the hostname/IP/port of server connections. The primary mitigation is **not accepting arbitrary origins if the business only needs one partner**: use a server-managed fixed base URL and resource ID. If dynamic URLs are required, enforce scheme/host allowlists, redirect policies, DNS/connect-time IP checks, and deny-by-default egress.

CSP `connect-src 'self'` **is strictly a browser policy** and does not block the Java backend. Nor is CORS a firewall for Java HTTP clients.

### 14.4. Boundaries Can Stack Within a Single Endpoint

```text
POST /api/link-previews
       |
       v
CSRF/auth checks the browser request
       |
       v
Role/tenant/quotas for creating a preview
       |
       v
Destination allowlist + connect-time egress policy
       |
       v
Bounded HTTP fetch (timeout/body/redirect)
       |
       v
Safe HTML/JSON parse and DTO extraction
       |
       v
Output encoding + CSP on the response
```

**A single request may require multiple sequential controls**, each blocking a different class of behavior. Without an egress policy, valid CSRF is insufficient; without encoding, a valid egress policy does not prevent XSS via preview text.

## 15. Resource Exhaustion and Availability: Place Quotas Before Expensive Work

A legitimate user can send huge files, slow requests, thousands of parts, or trigger many PDF reports. Authentication and CSRF can both **PASS** while the system runs out of resources.

### 15.1. Distinguish Protection Units

| Unit | Example limit | Appropriate enforcement location |
| --- | --- | --- |
| HTTP body bytes | Multipart request max 8 MiB | Gateway/HTTP server/multipart parser |
| Per-file bytes | Single PDF max 5 MiB | Multipart/service bounded copy |
| Part count | Max 10 parts | Multipart reader/container |
| Request frequency | 20 searches/min/user | Gateway/app distributed limiter |
| Concurrent work | Max 2 uploads/user | Service admission/distributed slots |
| Expanded content | Extracted ZIP max 100 MiB | Archive/scanner worker |
| CPU/time | PDF render max 20 seconds | Worker OS quota/timeout |
| Stored bytes | Tenant max 20 GiB | Transactional quota/storage |
| Queue depth | Max 100 queued reports | Queue/admission layer |

### 15.2. Rate Limits Do Not Replace Body/Concurrency Limits

A single 5 GiB request can bring down a server on the user's very first call. An endpoint allowing 10 requests/minute can still hold 10 worker slots for hours with 10 long-running requests. Therefore:

- Ingress body/connection/timeouts must be independent of app quotas.
- Services must count actual bytes received, rather than blindly trusting `Content-Length`.
- Upload staging needs disk/inode quotas, cleanup, and file scanning.
- Job admission requires concurrency limits, retry budgets, and idempotency.
- Never create unbounded limiter counter keys from raw URL/IP headers lest the limiter itself become a DoS vector.
- A `413` from a proxy can occur **before Spring ControllerAdvice runs**; test at the right layer.

### 15.3. CSRF and Multipart Parsing Order Does Not Guarantee Zero Resource Consumption

In Servlet stacks, if the CSRF token sits inside a multipart form body and a multipart filter/parser processes the body **before** the CSRF filter, the server can still create temporary files before `CsrfFilter` returns `403`. Header tokens in JavaScript uploads reduce the need to parse just to read the token, yet proxies/containers can still buffer requests before any Java filter runs.

**Proper defense:** ingress body cap + temp storage quotas + token validation + actor quota + cleanup. Do not disable CSRF for upload performance.

## 16. Rules for Choosing "Primary" and "Secondary" Controls

When reviewing a threat, document:

- **Primary control:** the component that directly prevents the attack condition from causing harm, e.g., a service-level owner check blocking reads of another tenant's file.
- **Secondary controls:** reduce likelihood/blast radius if the primary fails, e.g., DB row-level security or tenant-scoped storage IAM.
- **Detective controls:** audits/metrics/alerts that spot anomalous behavior, though they **do not prevent harm by themselves**.
- **Recovery controls:** session revocation, rollback, file quarantine, secret rotation, rate-policy rollback, and incident response.

For SSRF, for instance: primary can be fixed origin + egress policy; secondary is worker isolation/least-privilege IAM; detective is outbound deny logs and destination anomalies; recovery is rotating exposed credentials.

### 16.1. Never Place the Primary Control at a Layer Missing the Required Information

| What information is missing? | Why isn't that layer enough as primary? | Where the required data lives |
| --- | --- | --- |
| Gateway does not know document owner | Cannot decide if user belongs to the document's tenant | Domain/repository |
| Spring Security does not see SQL AST/DB schema | Cannot guarantee queries are parameterized | Repository/DB |
| CSP does not see Java outbound sockets | Cannot block backend SSRF | HTTP connector/egress gateway |
| `StrictHttpFirewall` does not see ZIP entry names | Cannot block Zip Slip in an extractor | Archive parser/storage |
| OS knows file paths but not HTTP principals | Cannot decide if actor has permission for a document ID | Service + OS least privilege |
| API rate limiter does not know running report jobs | Cannot enforce an active jobs cap | Queue/worker |
| CORS does not verify user privileges | Cannot grant object permissions | Authentication/authorization |

### 16.2. Do Not Use "Defense in Depth" to Ignore Root Causes

When a SQL query uses dangerous string concatenation, do not close the ticket just because a WAF blocks some inputs; when a file service uses raw paths, do not treat a request firewall as sufficient; when an API lacks owner checks, do not treat hard-to-guess UUIDs as authorization. Defense in depth is **supplementary**, not an excuse to leave a primary vulnerability in place.

## 17. Servlet Design: Separating Browser Sessions and Bearer APIs by Threat Model

DocumentHub serves two types of clients:

- **Browser UI** at `https://app.example.test` using `JSESSIONID` and form login; unsafe browser requests require CSRF protection.
- **Mobile/machine API** at `/api/mobile/**`, protected by OAuth2 Resource Server JWT via `Authorization: Bearer ...`, with no cookie-session authentication and no reliance on browser auto-attached credentials.

Use **two explicitly ordered `SecurityFilterChain` beans**, rather than one catch-all chain with `csrf.disable()`. This is a minimal illustrative example of the boundaries; real routes must match the product's permission matrix and login model.

### 17.1. Servlet Chain for Bearer API: No Ambient Cookies

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DocumentHubServletSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http)
            throws Exception {

        return http
                .securityMatcher("/api/mobile/**")
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().authenticated())
                // Apply only to reviewed Bearer-only scope:
                // never read sessions/cookies as authentication.
                .csrf(csrf -> csrf.disable())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
```

**Required assumptions:** the JWT has its signature, issuer, audience, expiry, and appropriate scopes validated via Resource Server configuration and domain authorization. `authenticated()` is only the baseline; check specific scopes/roles and resource permissions in the service. The system must not silently accept cookie logins within this scope; if browser cookie credentials exist, the CSRF decision must be revisited.

### 17.2. Servlet Chain for Browser UI + Cookie-Session API

```java
// Additional imports for DocumentHubServletSecurity:
import org.springframework.http.HttpMethod;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;

// Second bean added inside the configuration class above:
@Bean
@Order(2)
SecurityFilterChain browserSession(HttpSecurity http)
        throws Exception {

    return http
            // Catch-all for requests not matching the Bearer chain.
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/login", "/assets/**")
                        .permitAll()
                    .requestMatchers(HttpMethod.GET,
                            "/api/browser/documents/*/download")
                        .hasRole("DOCUMENT_READER")
                    .requestMatchers(HttpMethod.POST,
                            "/api/browser/documents")
                        .hasRole("DOCUMENT_EDITOR")
                    .anyRequest().denyAll())
            .formLogin(login -> login.permitAll())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                    .contentSecurityPolicy(csp -> csp
                            .policyDirectives(
                                    "default-src 'self'; "
                                  + "script-src 'self'; "
                                  + "object-src 'none'; "
                                  + "base-uri 'self'; "
                                  + "frame-ancestors 'none'"))
                    .referrerPolicy(ref -> ref
                            .policy(ReferrerPolicyHeaderWriter
                                    .ReferrerPolicy
                                    .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
            .build();
}
```

Key details to review carefully:

1. `@Order(1)` matches `/api/mobile/**` first, then `@Order(2)` handles remaining requests. In practice, verify **no endpoint is left unprotected due to a matcher gap**.
2. The browser chain **keeps CSRF enabled**. Even when authenticated with a valid role, POST requests can still receive `403` if the token is missing.
3. `formLogin(...permitAll())` exposes the required login flow endpoints; logout/session handling must be configured and tested per business requirements.
4. `headers(...contentSecurityPolicy(...))` demonstrates header policy per response class. If the SPA/HTML is actually served by another server from a different origin, **CSP must be served on the HTML response of that origin**; CSP on JSON API responses does not substitute for the HTML page policy on another host.
5. Spring Security's default headers may include `X-Content-Type-Options`, `X-Frame-Options`, cache controls, and HSTS when requests are recognized as secure. **CSP is not enabled by default** just by turning on Spring Security; configure it explicitly.
6. `anyRequest().denyAll()` is an intentional demo choice so new routes are never implicitly allowed; production apps must add login pages, UI routes, health/static policies, and other API routes according to the access matrix.
7. CORS is **not required** if the UI calls a same-origin API. For a cross-origin SPA, configure a CORS allowlist and credential policy properly *on routes actually serving cross-origin traffic*.

### 17.3. CORS Allowlist for Browser API When the Frontend Is on Another Origin

If an approved frontend at `https://dashboard.example.test` calls `https://app.example.test/api/browser/**` with cookies, provide a `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
public class BrowserCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(
                List.of("https://dashboard.example.test"));
        config.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        config.setAllowCredentials(true);
        config.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(
                "/api/browser/**", config);
        return source;
    }
}
```

Add `.cors(Customizer.withDefaults())` **to the browser chain** so Spring Security handles CORS integration; keep CSRF for unsafe browser requests. Never copy exact allowed origins from an example into production when real hosts differ. With `SameSite` and cross-site cookie credentials, select cookie policies based on actual browser/site relationships; two subdomains can be same-site yet still cross-origin.

**Permitted CORS is not domain authorization.** Even if a CORS preflight succeeds, a POST still requires cookies/auth/CSRF tokens and an owner check. Server-to-server HTTP clients are not governed by browser CORS.

### 17.4. Why Not Use a Single Global `csrf.disable()`?

A change like:

```java
// DO NOT USE globally in a system containing browser cookie sessions:
http.csrf(csrf -> csrf.disable());
```

can strip CSRF protection from browser POST endpoints simply because a mobile team wanted to call a Bearer API. **Choose based on the credential/entry-point threat model**, not on the label "REST API" or Content-Type.

### 17.5. Do Not Turn Header Policies Into an Unconditional Checklist

The CSP policy in `DocumentHub` is only a baseline demo. If partner portal iframes, charting scripts, WebSockets, or inline server-rendered scripts exist, establish whitelists/nonces/hashes per business requirements and test them in browsers. **Never turn off CSP completely just because one library needs inline scripts**, nor force an incompatible policy onto every app.

## 18. WebFlux: Same Security Decisions, Different Configuration API

In a separate WebFlux application, use `ServerHttpSecurity` and `SecurityWebFilterChain` instead of Servlet `HttpSecurity`. Spring Security Reactive provides `CsrfWebFilter`, reactive authorization, and Resource Server support, but does not apply Servlet `StrictHttpFirewall` via the same API.

### 18.1. Reactive Bearer API Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher
        .PathPatternParserServerWebExchangeMatcher;

@Configuration
public class DocumentHubReactiveSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {

        return http
                .securityMatcher(
                        new PathPatternParserServerWebExchangeMatcher(
                                "/api/mobile/**"))
                .authorizeExchange(auth -> auth
                        .anyExchange().authenticated())
                // Only for Bearer-only routes, without ambient-cookie auth.
                .csrf(csrf -> csrf.disable())
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
```

### 18.2. Reactive Browser/Session Chain

```java
// Additional import for DocumentHubReactiveSecurity:
import org.springframework.http.HttpMethod;

// Added to the configuration class above, independent of Servlet apps:
@Bean
@Order(2)
SecurityWebFilterChain browserSession(ServerHttpSecurity http) {

    return http
            .authorizeExchange(auth -> auth
                    .pathMatchers("/login", "/assets/**")
                        .permitAll()
                    .pathMatchers(HttpMethod.GET,
                            "/api/browser/documents/*/download")
                        .hasRole("DOCUMENT_READER")
                    .pathMatchers(HttpMethod.POST,
                            "/api/browser/documents")
                        .hasRole("DOCUMENT_EDITOR")
                    .anyExchange().denyAll())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
}
```

The Reactive variant follows the exact same threat model:

- Unsafe browser requests using cookie sessions require CSRF.
- Bearer APIs disable CSRF only within a verified non-ambient credential scope.
- `authenticated()` and route roles do not replace owner/tenant checks.
- CORS/preflight must be configured using Reactive infrastructure with an exact origin allowlist; do not paste Servlet `UrlBasedCorsConfigurationSource` assuming equivalent behavior without proper integration.
- Headers must be configured on the server returning HTML; reactivity does not add CSP automatically. HSTS still depends on HTTPS/secure requests and proxy trust.
- Outbound server `WebClient` is not blocked by browser CORS/CSP; dedicated egress policies/SSRF controls are required.
- Never run blocking database/`Files.readAllBytes` or blocking Redis limiters on the Reactor Netty event loop.

### 18.3. Protecting Methods and Data in Reactive Services

Reactive `@PreAuthorize`/`@EnableReactiveMethodSecurity` can assist actor checks, but the domain service must ensure:

- tenant/owner is evaluated against the authenticated security context in the proper subscriber context;
- the service queries R2DBC using **bind parameters** rather than string concatenation;
- file/object keys never come unverified from requests;
- job creation and quotas are checked atomically in the resource-owning component;
- errors/cancellation do not leak permits, buffers, or staging files;
- endpoint tests use `WebTestClient` plus integration tests with real authentication/sessions over the network.

## 19. Concrete Example: Tracing a Request From Browser to File Download

Suppose Alice opens `/ui/documents` and clicks Download for a document belonging to tenant `acme`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as Edge/TLS
    participant S as Spring Security
    participant D as Domain
    participant DB as Database
    participant O as Private Storage

    B->>E: GET /api/browser/documents/{id}/download + cookie
    E->>S: Proxy forwarded request (trusted)
    S-->>S: Session + role DOCUMENT_READER
    S->>D: documentId + authenticated principal
    D->>DB: Query document and tenant membership
    alt Insufficient permission/not found
        DB-->>D: No readable record
        D-->>B: 404 or 403 per contract
    else Permitted
        DB-->>D: Server-controlled storage key
        D->>O: Read authorized object, bounded stream
        O-->>D: File bytes
        D-->>B: Attachment + nosniff + Cache-Control
    end
```

**Questions during review:**

1. If Alice swaps `{id}` for a UUID from tenant `beta`, what logic stops her? **Domain/repository.**
2. If the file contains HTML/scripts, will the browser execute it as app code? **Content-Disposition, content-type, isolation/CSP/encoding depending on rendering.**
3. If a client downloads hundreds of large files? **Rate, bandwidth/concurrency, storage/network quotas.**
4. If the input is `../../secret`? The Controller only accepts a UUID, and the storage key is server-generated; **path containment/OS permissions** provide defense in depth.
5. If the user lost permission after a URL was generated? **Authorization at the current download request**, not when the link was created.
6. Since the request is GET, is CSRF required? A document-reading GET **must not mutate business state**; CSRF tokens target unsafe methods and do not protect confidentiality of returned data.
7. If ingress terminates TLS, are HSTS/secure cookies correct? **Proxy + session/header config** verified in a browser.

This illustrates **multiple complementary layers that do not replace one another**. A GET request may not need a CSRF token, yet still strictly needs owner authorization, safe download headers, and resource budgets.

## 20. Another Example: Uploading and Generating a Preview From a Document

An upload operation crosses multiple layers with different risks:

```mermaid
flowchart TD
    A["Browser sends POST multipart"] --> B["Gateway: total bytes/timeouts"]
    B --> C["Multipart parser: file/part/temp limits"]
    C --> D["Spring Security: cookie auth + CSRF + role"]
    D --> E["Service: owner/tenant + quota reservation"]
    E --> F["Server-generated private staging key"]
    F --> G["Worker: scan/type/CPU/expanded bytes"]
    G --> H{"Passes policy?"}
    H -- "No" --> X["REJECTED + cleanup + release quota"]
    H -- "Yes" --> I["ACTIVE + commit metadata/size"]
    I --> J["Download with object authorization"]
```

Boundary-aligned defenses:

- **CSRF** blocks forged cross-site browser POSTs lacking valid tokens.
- **Authorization** verifies the actor is allowed to upload to that tenant/record.
- **Ingress/part limits** stop oversized payloads or thousands of parts before/independent of the service.
- **Storage keys** never use `MultipartFile.getOriginalFilename()`, avoiding traversal/overwrites.
- **Worker sandbox** caps CPU, RAM, and expanded ZIP/PDF/image bytes.
- **Quota transactions** ensure multiple concurrent uploads cannot exceed the tenant budget.
- **Malware scanning** and `PENDING_SCAN`/`ACTIVE` states prevent publishing before scan completion.
- **Download policy** still checks ownership; a successful upload does not grant every user access to the file.

### 20.1. One Misconfiguration Can Mislead the Whole Team

If the CSRF token sits inside a multipart form field and a parser/`MultipartFilter` processes the body **before** the CSRF filter, a request missing the token can still create a temporary file. That does **not** mean CSRF was bypassed: Spring Security may still reject the request before business side effects. However, the availability boundary already spent disk I/O. You need **proxy/parser limits + temp storage quotas + cleanup**, not expecting CSRF to absorb all upload load.

### 20.2. File Storage Rights Do Not Imply Outbound Network Rights

If a post-upload worker fetches external fonts or images referenced by HTML/PDF, that introduces a **new outbound SSRF boundary**. A file passing size/type checks can still reference internal URLs. Isolate the renderer sandbox and apply egress network rules to all subresource fetches, not just primary URLs.

## 21. Testing Evidence Must Align With the Threat Scenario

Security testing is more than asserting `200 OK` or `403 Forbidden`. You must prove **the specific asset is not leaked or the unauthorized action does not execute**, at the layer that actually owns the threat.

### 21.1. Categorizing Tests by Boundary

| Threat scenario | Closest test | Additional system tests needed | Evidence required |
| --- | --- | --- | --- |
| Missing CSRF on browser POST | MockMvc `csrf()`/WebTestClient `csrf()` | Browser cross-site form | Request does not mutate state; valid token works |
| Unapproved CORS origin | CORS integration test | Browser preflight/fetch | Disallowed JS origin cannot read response |
| CSP blocks unsafe script | Header assertion | Browser XSS/DOM regression + Report-Only data | XSS sink fixed; policy does not break features |
| Clickjacking | Header test | Browser iframe test | Sensitive pages cannot be framed illegitimately |
| HSTS/secure cookies | HTTPS server/proxy test | Browser network inspection | Secure/HSTS accurate over HTTPS |
| URL role authorization | MockMvc/WebTestClient | E2E authentication | Missing role never invokes business service |
| BOLA/IDOR | Domain/repository integration test | Two-tenant E2E | Cannot read, update, or download another tenant's record |
| SQL injection | Repository test with SQL metacharacter inputs | Production-like DB integration | Query preserves parameter binding |
| Path traversal | Filesystem `@TempDir` test | OS/symlink/volume integration | Cannot open files outside root |
| SSRF | Fake HTTP upstream, redirect tests | Egress/DNS/connect-time network tests | No connections to private/link-local/metadata ranges |
| Multipart exhaustion | Service byte-count tests | Real HTTP gateway/connector/staging tests | File/part/request caps trigger before commit |
| Rate/concurrency abuse | Fake clock token bucket test | Multi-node load/Redis test | Entire cluster enforces budget |
| Session fixation/logout | Security slice | Browser session lifecycle | Session/CSRF credentials rotate/invalidate properly |
| Audit/observability | Unit logger shape tests | Staging tracing review | Useful events logged without leaking secrets |

**Never use a test at one layer to infer another layer is protected.** For example, MockMvc does not prove the proxy blocks uploads > 8 MiB; WebTestClient bound to the application context does not prove the NGINX real-IP policy is right; a CORS preflight test does not prove Alice cannot read Bob's records.

### 21.2. A Measurable Set of Invariants

Instead of saying "CSRF is safe," write:

- With a valid browser session, POST missing/wrong CSRF token → rejected and service mutation is not invoked.
- With a valid browser session, POST with valid token + required role → processed if domain authorization agrees.
- For Alice in tenant `acme`, GET document of `beta` → returns no bytes or metadata; never invokes `beta`'s storage key.
- With input queries containing SQL metacharacters, the repository uses parameter binding and never widens `WHERE` beyond permissions.
- With filenames containing traversal sequences, storage keys are server-generated and never open files outside root.
- With preview URLs redirecting to a forbidden target, zero outbound TCP connections reach that forbidden target.
- With upload requests exceeding body/part budgets, no file is published and cleanup runs.
- Across multiple instances, shared-state rate limiters do not admit traffic beyond committed budgets under healthy datastore conditions.
- On HTML responses carrying untrusted data, text renders safely and CSP does not break legitimate flows.

Every invariant must have an **observable-outcome test**, not just a status code assertion.

## 22. MockMvc Example: Separating Route Authorization, CSRF, and Object Authorization

To test the three layers separately, build a mini-controller without reading real files. This is a fixture for an **independent Servlet test application**, not a verbatim copy of the production security chains from Section 17.

### 22.1. Service Contract With Owner Authorization

```java
import java.util.UUID;

public interface DocumentFacade {
    String readableTitle(UUID documentId, String actor);
    void rename(UUID documentId, String actor, String newTitle);
}
```

In production, the implementation must look up membership/record state in the repository before returning titles or renaming; example tests can mock the interface to prove the controller does not bypass the service.

### 22.2. Controller Using the Principal Provided by Spring Security

```java
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/browser/documents")
public class ThreatModelDocumentController {

    private final DocumentFacade documents;

    public ThreatModelDocumentController(DocumentFacade documents) {
        this.documents = documents;
    }

    public record RenameBody(String title) {}

    @GetMapping("/{id}/title")
    Map<String, String> title(
            @PathVariable UUID id, Principal principal) {

        return Map.of("title",
                documents.readableTitle(id, principal.getName()));
    }

    @PostMapping("/{id}/rename")
    ResponseEntity<Void> rename(
            @PathVariable UUID id,
            @RequestBody RenameBody body,
            Principal principal) {

        documents.rename(id, principal.getName(), body.title());
        return ResponseEntity.status(HttpStatus.NO_CONTENT).build();
    }
}
```

The Controller never takes `actorId`, `tenantId`, or `storageKey` from the client. It passes the ID and authenticated principal to the facade; **the facade must still enforce owner/tenant checks**, never assuming everyone with a role owns every ID.

### 22.3. Security Chain for the Fixture

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ThreatModelTestSecurity {

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/api/browser/documents/*/title")
                            .hasRole("DOCUMENT_READER")
                        .requestMatchers(HttpMethod.POST,
                                "/api/browser/documents/*/rename")
                            .hasRole("DOCUMENT_EDITOR")
                        .anyRequest().denyAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

### 22.4. Testing the Three Threats Independently

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.server.ResponseStatusException;

@WebMvcTest(ThreatModelDocumentController.class)
@Import(ThreatModelTestSecurity.class)
class ThreatModelServletTests {

    @Autowired MockMvc mvc;
    @MockitoBean DocumentFacade documents;

    static final UUID ID = UUID.fromString(
            "37a41e70-74e0-4b49-9817-b3ad20d2397c");

    @Test
    void missingRoleStopsBeforeDomainService() throws Exception {
        mvc.perform(get("/api/browser/documents/" + ID + "/title")
                        .with(user("viewer").roles("VIEWER")))
                .andExpect(status().isForbidden());

        verifyNoInteractions(documents);
    }

    @Test
    void unsafePostMissingCsrfStopsBeforeMutation()
            throws Exception {

        mvc.perform(post("/api/browser/documents/" + ID + "/rename")
                        .with(user("alice").roles("DOCUMENT_EDITOR"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"title":"New version"}
                                """))
                .andExpect(status().isForbidden());

        verifyNoInteractions(documents);
    }

    @Test
    void validRoleAndCsrfStillRequireObjectAuthorization()
            throws Exception {

        doThrow(new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"))
                .when(documents)
                .rename(ID, "alice", "New version");

        mvc.perform(post("/api/browser/documents/" + ID + "/rename")
                        .with(user("alice").roles("DOCUMENT_EDITOR"))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"title":"New version"}
                                """))
                .andExpect(status().isNotFound());

        verify(documents).rename(ID, "alice", "New version");
    }

    @Test
    void validPermissionCanExecuteDomainOperation()
            throws Exception {

        mvc.perform(post("/api/browser/documents/" + ID + "/rename")
                        .with(user("alice").roles("DOCUMENT_EDITOR"))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"title":"New version"}
                                """))
                .andExpect(status().isNoContent());

        verify(documents).rename(ID, "alice", "New version");
    }
}
```

These tests prove **the Spring Security filter chain runs before the service**, while simulating the service rejecting an unauthorized ID. Because `DocumentFacade` is mocked, **we cannot yet conclude the real domain/repository enforces object-level authorization**. Additional integration tests with Alice, Bob, and two tenants in a real or appropriate test database are required. That is the evidence needed to close T-02 in the risk register.

`@MockitoBean` belongs to Spring Framework 6.2+/Spring Boot 3.4+; on Boot 3.2/3.3 use the replacement annotation supported by your project. Do not mix this class/config with full production chains when slice testing without controlling matcher order.

## 23. WebTestClient: Testing Corresponding Protections in WebFlux

WebFlux security shares the same business goals while having a different API/reactive lifecycle. Example Reactive fixture:

```java
import java.security.Principal;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

public interface ReactiveDocumentFacade {
    Mono<String> readableTitle(UUID id, String actor);
    Mono<Void> rename(UUID id, String actor, String title);
}

@RestController
@RequestMapping("/reactive/documents")
public class ReactiveDocumentController {

    private final ReactiveDocumentFacade documents;

    public ReactiveDocumentController(
            ReactiveDocumentFacade documents) {
        this.documents = documents;
    }

    public record RenameBody(String title) {}

    @GetMapping("/{id}/title")
    Mono<String> title(
            @PathVariable UUID id, Mono<Principal> principal) {

        return principal.flatMap(actor ->
                documents.readableTitle(id, actor.getName()));
    }

    @PostMapping("/{id}/rename")
    Mono<Void> rename(
            @PathVariable UUID id,
            @RequestBody Mono<RenameBody> body,
            Mono<Principal> principal) {

        return principal.flatMap(actor -> body.flatMap(value ->
                documents.rename(id, actor.getName(), value.title())));
    }
}
```

Dedicated security setup for the fixture:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveThreatModelTestSecurity {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET,
                                "/reactive/documents/*/title")
                            .hasRole("DOCUMENT_READER")
                        .pathMatchers(HttpMethod.POST,
                                "/reactive/documents/*/rename")
                            .hasRole("DOCUMENT_EDITOR")
                        .anyExchange().denyAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

WebTestClient uses security test mutators:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

@WebFluxTest(ReactiveDocumentController.class)
@Import(ReactiveThreatModelTestSecurity.class)
class ThreatModelReactiveTests {

    @Autowired ApplicationContext context;
    @MockitoBean ReactiveDocumentFacade documents;
    WebTestClient client;

    static final UUID ID = UUID.fromString(
            "37a41e70-74e0-4b49-9817-b3ad20d2397c");

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void missingCsrfCannotRename() {
        client.mutateWith(mockUser("alice").roles("DOCUMENT_EDITOR"))
                .post()
                .uri("/reactive/documents/" + ID + "/rename")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("""
                        {"title":"New version"}
                        """)
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(documents);
    }

    @Test
    void correctCsrfCallsDomainService() {
        when(documents.rename(ID, "alice", "New version"))
                .thenReturn(Mono.empty());

        client.mutateWith(mockUser("alice").roles("DOCUMENT_EDITOR"))
                .mutateWith(csrf())
                .post()
                .uri("/reactive/documents/" + ID + "/rename")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("""
                        {"title":"New version"}
                        """)
                .exchange()
                .expectStatus().isOk();

        verify(documents).rename(ID, "alice", "New version");
    }

    @Test
    void missingRoleCannotRead() {
        client.mutateWith(mockUser("viewer").roles("VIEWER"))
                .get().uri("/reactive/documents/" + ID + "/title")
                .exchange().expectStatus().isForbidden();

        verifyNoInteractions(documents);
    }
}
```

Tests binding the application context with `mockUser` do not pass through a real reverse proxy/HTTP connector. With `RANDOM_PORT` and real network clients, authentication/sessions must be established genuinely; mock principals in test-context binding do not transfer automatically to a standalone server.

### 23.1. Common Reactive Pitfall: "Returning a Mono" With Permissions in the Wrong Place

If a controller creates a data-reading publisher **before verifying the actor/tenant**, and only filters the response afterward, side effects or leaks via logs/cache can occur. Place owner checks inside the service/repository **before executing queries or storage access** and inspect lazy subscription/cancellation behavior.

Likewise, a rate-limiting `WebFilter` using a blocking Redis client can stall the Reactor Netty event loop; an empty `Mono<Void>` completion does not automatically mean the downstream request didn't execute, so avoid misusing `switchIfEmpty(chain.filter(...))` and causing double execution.

### 23.2. Content QA of Sample Code Does Not Replace Real Builds/Tests

The snippets in this lesson are **standalone instructional examples**. When integrating into a real project, ensure matching dependency versions, security chain ordering, test server configuration, and implemented services. STEP 4 does not claim to have compiled/executed all code; STEP 5 and STEP 6 cover creating additional learning materials and domain QA respectively.

## 24. Verifying Real Protections in Browsers, Gateways, and Deployment Environments

In-JVM slice tests are necessary but insufficient to close threats that depend on browsers or infrastructure.

### 24.1. Browser Security Tests

| Scenario | Setup | Expected observation |
| --- | --- | --- |
| Cross-site form submit | Open another test origin while logged into DocumentHub | POST without valid token does not mutate data |
| Session expiration | Log in and let the session expire during test | Form does not accidentally succeed using a stale token |
| CSP enforced | Load HTML with the real CSP policy | Invalid scripts are blocked; legitimate flows work |
| CSP Report-Only | Send Report-Only response header | Violations are collected without blocking scripts during measurement |
| Clickjacking | Test page attempts to embed UI in an iframe | Frame is rejected per policy |
| HSTS | HTTPS requests via public ingress | Headers and Secure cookies match host/browser rules |
| CORS allowlist | Fetch from allowed/disallowed origins | Permitted origin reads response; disallowed origin cannot read under browser rules |
| Private file rendering | Download HTML/SVG/PDF via download route | File does not execute as script under the trusted UI origin against policy |
| Cookie SameSite | Test cross-site/same-site navigation and fetch | Cookies are sent/omitted per designed contract |

**Important:** Same Origin Policy/CORS primarily governs whether browser JS can read responses; an attacker can still trigger certain requests in some situations. Thus a failing CORS test does not replace CSRF or domain authorization tests.

### 24.2. Ingress and HTTP Server Tests

An HTTP stack behind a CDN/proxy must be tested **with real HTTP requests**:

- Large `Content-Length` and chunked transfers without length.
- Multipart requests exceeding total bytes or part counts.
- Large headers and encoded URL variants.
- Cookie/redirect host/scheme when TLS terminates at the proxy.
- Proxy disk buffer usage prior to auth/CSRF.
- Clients prevented from spoofing `X-Forwarded-For`/`X-Forwarded-Proto`.
- Direct requests to the app origin rejected by network policy.
- CORS preflight behavior aligned between edge and Spring; no cross-tenant proxy caching.
- HTTP/2, WebSocket/gRPC, or long polling if supported: corresponding timeout/connection limits.

MockMvc does not send bytes through a real Tomcat connector; WebTestClient bound to an application context does not pass through a reverse proxy. Therefore, never cite them as proof that production HTTP parser/network policies are correct.

### 24.3. Verifying Storage and Outbound Networking

- File service: test `Path.normalize`/`toRealPath`, symlinks, and filesystem permissions **on a production-equivalent OS**.
- Object storage: tenant A cannot read B's bucket/keys, even if the user guesses an object ID.
- SSRF: the HTTP client does not automatically follow redirects to forbidden hosts; actual DNS/connect-time IPs are blocked by policy, including IPv6, private, and link-local ranges.
- Background renderer: all subresources also pass through egress policy; the worker has no unnecessary secrets or network access.
- Quotas: concurrent app instances/requests cannot jointly reserve past the budget; cancelled jobs release resources.
- DB: query parameters never become SQL syntax, and owner checks run before data access/response.

Never attempt to read real metadata credentials or scan internal production networks to "prove safety." Use fake endpoints/test networks controlled by the organization and authorized firewall validation methods.

## 25. Logging and Detection: Evidence Differs From Prevention

A system with proper controls but zero observability struggles to detect misconfigurations, attacks, or false positives. Still, logs **are not a primary control**: knowing a file leaked after the response was sent does not replace missing access control.

### 25.1. Events to Log by Threat Type

| Situation | Useful event fields | Data to avoid logging |
| --- | --- | --- |
| CSRF failure | policy/route/method, correlation ID, failure type | Raw token, full session cookie |
| Authorization denied | actor/tenant pseudonym, resource type, reason code | Full document/private path |
| CORS preflight rejected | normalized Origin, route, policy version | Cookies/API secrets |
| HTTP firewall rejection | rejected path/method category, server | Raw URL containing secrets if present |
| CSP violation | directive, source class, frontend release | Sensitive sample payload in report |
| Session anomaly | login/logout, credential rotation, risk indicators | Passwords, tokens, JSESSIONID |
| SSRF destination denied | hostname/port/IP class, egress rule | Query tokens, raw response body |
| Upload cap exceeded | size bucket, part count, cleanup outcome | Private file content/names |
| Rate/concurrency denied | policy version, route, actor/tenant aggregate | Raw keys/PII as metric labels |
| DB/tenant access failure | query type, authenticated owner context | Unnecessary raw SQL values/secrets |

Note: CSP violation reports or user-controlled URLs can hold **untrusted data**. Never log raw payloads straight into monitoring systems in ways that store XSS strings, private data, or secrets. Apply redaction and appropriate retention.

### 25.2. Correlation ID Connects the Boundaries

A request spanning multiple layers can produce:

```text
traceId = 47...
POST /api/browser/documents
  edge: body 5.8 MiB -> allowed
  security: session OK, CSRF OK, role OK
  domain: tenant quota reserve OK
  storage: staging file created
  worker: scan rejected (unsupported format)
  domain: reservation released
  API: upload PENDING/REJECTED per contract
```

Traces should link route, policy decision, task ID, and cleanup without storing raw document bytes, auth tokens, or unredacted URLs. When a risk materializes, logs help answer **which layer blocked or was bypassed**, rather than replacing the threat model.

### 25.3. Tracking Configuration Changes

- All updates to security chains, CORS origins, CSP, HSTS, firewall allowances, and gateway rules require review and versioning.
- Never disable security controls merely because an E2E test failed without first identifying the root cause.
- For headers, monitor drift between staging and public HTTPS ingress.
- For paths/egress, re-verify whenever changing OS, container base image, volumes, DNS resolver, or outbound proxy.
- For JWT/Bearer APIs, track issuer/audience/scopes and token rotation.
- For multipart/rate limits, observe 413/429/503 responses and the percentage of legitimate users blocked.

## 26. Anti-Patterns: Right API, Wrong Layer

### 26.1. Enabling CORS to "Stop Attacks Against the API"

```java
// Wrong threat model if expecting this to stop curl/bots:
cors.setAllowedOrigins(List.of("https://app.example.test"));
```

CORS restricts cross-origin browser scripts; an attacker using a non-browser HTTP client can still send requests. You need authentication, authorization, rate/body limits, and domain validation.

### 26.2. Disabling CSRF Because "The Frontend Is React"

React/Vue/Angular does not determine the CSRF threat model. **The credential delivery model** is what matters. If the frontend relies on cookie sessions, unsafe requests still carry CSRF risk; an SPA can send tokens via HTTP headers.

### 26.3. Using CSP `connect-src` to Prevent SSRF

CSP applies to browser responses, not Java outbound TCP sockets. Fix with fixed destinations + egress network enforcement.

### 26.4. Using `ROLE_USER` for "Data Authorization"

`ROLE_USER`/`DOCUMENT_READER` can gate the **action type**, but knows nothing about specific documents/tenants. You need owner/tenant checks in the repository/service.

### 26.5. Using `StrictHttpFirewall` to Protect File Download Paths

It knows nothing about how an API handles `?path=...` or ZIP entries. You need storage keys, path containment, OS permissions, and file authorization.

### 26.6. Using Request Size Limits to Prevent SQLi

A SQL injection payload can fit in just a few characters. You need parameterized SQL/allowlisted identifiers and authorization.

### 26.7. Treating a CSRF Token as Proof of a Safe File Upload

CSRF only verifies the request meets CSRF policy. Files still need size/type/scan/ownership/worker limits.

### 26.8. Treating HSTS as Proof All Network Calls Use TLS

HSTS helps browsers follow host policies. Java outbound HTTP clients, database connections, and worker/service-to-service TLS still require separate configuration.

### 26.9. Using IP-Based Rate Limiting for Tenant Fairness

NAT aggregates multiple users, while botnets distribute across IPs. You need trusted IPs + authenticated principal/tenant keys, distributed state, and resource budgets.

### 26.10. Enabling Lots of Headers Without Fixing Response Content

A strong `Content-Security-Policy` does not stop business logic from returning another tenant's file. A valid `X-Content-Type-Options` does not fix SQLi. **The number of controls does not substitute for identifying the right threat/asset.**

## 27. Planning Ordered Defense Rollouts

In an existing application, not every change can be switched on simultaneously without breaking UX. A controlled roadmap:

### 27.1. Phase A: Verify Current State

- Enumerate all public routes, unsafe methods, authentication mechanisms, and origins.
- Document where browser cookie flows, bearer clients, webhooks, workers, and outbound fetches exist.
- Identify assets, tenants, file stores, queues, third-party services, and network permissions.
- Capture current HTTP headers, cookie flags, CSRF matchers, CORS allowlists, and gateway limits.
- Create a risk register, assign owners, record assumptions, and establish baseline tests before changes.

### 27.2. Phase B: Fix Primary Vulnerabilities First

- Add owner/tenant authorization backed by DB constraints.
- Replace SQL concatenation with parameter binding; block dynamic SQL identifiers from input.
- Replace raw file paths with document IDs and server storage keys.
- Replace arbitrary outbound URLs with fixed origins or an egress gateway enforcing connect-time policies.
- Fix XSS sinks via contextual output encoding/safe DOM APIs.
- Keep CSRF on unsafe browser session routes and ensure form/JS token flows work.
- Place early size/rate/concurrency limits on resource-heavy endpoints.

### 27.3. Phase C: Roll Out Verifiable Defense in Depth

- CSP Report-Only → enforce per frontend release.
- Frame policy matched to real embedding needs; HSTS rollout after auditing all relevant subdomains.
- Harden cookies/sessions, logout/session fixation, and auditing.
- Gateway real-IP trust, body/timeouts, deny direct-to-origin traffic.
- Worker sandboxing, OS least privilege, egress isolation, storage IAM.
- Header and cache policies segmented by public/private/download response classes.

### 27.4. Phase D: Regression and Long-Term Monitoring

- MockMvc/WebTestClient regressions for chains/CSRF/roles.
- Browser tests for CORS/CSP/frames/cookies/HSTS.
- Database/file/network integration tests for BOLA/SQLi/traversal/SSRF.
- Multi-node/load tests for rates/quotas/temp storage.
- Alerts, incident drills, policy versioning, and post-deployment monitoring.
- Update the risk register after every feature or infrastructure change affecting boundaries.

**Never treat a passing header test as grounds to close all risks.** Each risk item needs evidence blocking the specific bad behavior at the proper layer.

## 28. Case Exercise: Spot the Misplaced Protection Layer

Read each symptom below and identify the primary control needed:

| Symptom | Question | Layer to inspect |
| --- | --- | --- |
| Cross-site browser POST changing email still succeeds | Are session cookies auto-attached and tokens missing? | CSRF/token lifecycle, cookie policy |
| Mobile Bearer API gets 403 CSRF | Does the API genuinely avoid ambient credentials? | Chain matchers and CSRF scope |
| Frontend `dashboard.example.test` cannot read API response | Is the origin allowed and preflight handled before auth? | CORS/browser/proxy |
| Controller returns another user's file despite valid role | Is tenant membership checked before accessing storage? | Domain object authorization |
| CSP blocks legitimate script on UI release | Is the policy compatible with scripts/nonces/hashes? | Browser HTML/CSP rollout |
| Partner website cannot embed the page | Is frame policy denying everything? | `frame-ancestors`/XFO |
| HSTS missing behind TLS proxy | Does the app trust proxy scheme properly? | HTTPS ingress, headers |
| Preview URL fetches an internal service | Does the backend check socket IPs and redirects? | SSRF/egress |
| Small upload triggers worker OOM | Do extracted/rendered contents exceed budgets? | Multipart/parser/worker quotas |
| GET with `..` is blocked by firewall yet `?path=..` reads files | At which layer is the file path chosen? | Service storage/path policy |
| SQLi succeeds despite passing login and CSRF | Does the SQL parser receive string-concatenated data? | Repository binding |
| App returns 429 under load but times out if Redis dies | Are there fail policies/timeouts and local safeguards? | Limiter/gateway/dependency |

### 28.1. Grading Rubric

For each row, learners must write:

1. **Asset** at risk (file, session, CPU, database, browser integrity...).
2. **Actor/entry point** and preconditions before the attack.
3. **Trust boundary** crossed.
4. **Primary mitigation**, not just "enable Spring Security."
5. **Secondary/detective controls** and residual risk.
6. **Test invariant** proving the exact behavior is blocked.
7. **Owner** responsible and when to re-review.

Simply listing headers or security annotations without naming assets/trust boundaries **does not meet the objective**.

## 29. Summary

The core mindset of the **Protection Boundaries** chapter is not "more config means safer," but:

1. **Start from specific threats:** who can cause what harmful action against which asset?
2. **Identify the right boundaries:** browser → HTTP, security context → domain data, input → SQL/path, service → outbound network, ingress → resources.
3. **Choose primary mitigations where context suffices:** CSRF for forged browser actions, service authorization for BOLA, bind parameters for SQLi, storage policies for paths, egress rules for SSRF.
4. **Add supporting defense layers with clear responsibilities:** CSP/headers, SameSite, TLS/HSTS, rate limits, OS IAM, auditing, and monitoring.
5. **Test real consequences:** do not stop at status codes; prove no data leaks, no unauthorized network calls, and no budget exhaustion.
6. **Manage residual risk and change:** CSP may need phased rollouts; changes to proxy trust, cookie models, JWTs, frameworks, and networks alter the threat model too.

A closing question that should become habit for engineering teams:

> **"If this protection layer were removed, which specific attack behavior would succeed; and if this layer works properly, what path across another boundary could still cause the same harm?"**

## References

- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): identifying threats, assets, and trust boundaries.
- [OWASP — Security Architecture Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Security_Architecture_Cheat_Sheet.html): designing security controls and defense in depth.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): per-object authorization, least privilege, deny by default.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, cookie/session flows.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): CSP directives, threat models, and rollout.
- [OWASP — XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): context-aware output encoding.
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): purpose of HSTS, CSP, frame protections, and nosniff.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie flags, fixation, invalidation.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): outbound destination/egress protection.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file/type/size/staging policies.
- [OWASP — API Security Top 10: BOLA](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): per-caller object authorization.
- [OWASP — API Security Top 10: Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): rate, memory, CPU, storage, and quotas.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): SecurityFilterChain and filter ordering.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CsrfFilter, token repositories, and integration.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CsrfWebFilter and WebFlux token flows.
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): preflight handling and Servlet security integration.
- [Spring Security — Servlet Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers and CSP/HSTS config.
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): URL normalization and firewall limits.
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session/fixation/creation policies.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): route/method authorization.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): SecurityWebFilterChain.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): bearer token validation and claims.
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): testing filter chains/CSRF/roles.
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): testing Reactive security.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): browser origin boundary and CORS.
- [MDN — HTTP Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): HSTS semantics.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy): CSP directives and browser enforcement.
