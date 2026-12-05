# From Threat Model to Protection Controls and Test Evidence

> **Chapter:** Protection Map  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defense layers in Spring Security: CSRF, CORS, HTTP security headers, CSP, HSTS, HTTP firewall, and session protection. This lesson focuses on translating **real threats** into **verifiable policies** on Servlet (Spring MVC) and Reactive (Spring WebFlux), including browser clients, reverse proxies, and multiple security chains.

## 1. Verifiable Security Starts From Threats, Not Annotations

A development team might write:

```java
.requestMatchers("/api/invoices/**").authenticated()
```

This line answers one question: does a request matching the path require an authenticated principal? It **does not answer** whether a user can approve another department's invoice, whether an external site can trigger a state-changing request, whether responses contain untrusted scripts, or whether a gateway bypasses protection due to URL rewriting.

A responsible defense design must connect:

1. **Valuable assets:** which data or actions need protection?
2. **Attackers and capabilities:** who can do what, from where, with which credentials?
3. **Attack paths:** which trust boundaries do requests and data cross?
4. **Consequences:** confidentiality loss, data tampering, privilege escalation, disruption, or browser/cache leakage?
5. **Security invariants:** which conditions must always hold regardless of how a client crafts requests?
6. **Protection controls:** at which layer is each check enforced, and who owns it?
7. **Test evidence:** which requests prove the invariant holds, that bad requests are blocked **before side effects occur**, and that valid flows still work?

Crucial takeaway: **"CSRF is enabled,"** **"CSP is present,"** or **"HTTPS is configured"** is not sufficient evidence. Evidence must be observable at the right boundary: security filters, business data, the final browser-received response, or session state after logout.

### Learning Objectives

After this lesson, learners will be able to:

- Build a threat model for an HTTP/web feature involving sessions, APIs, and intermediate infrastructure.
- Translate each threat into requirements/invariants and choose the right CSRF, CORS, authorization, security headers, CSP, HSTS, HTTP firewall, or session controls.
- Create a traceability table **Threat ID → Security invariant → Control → Test ID → Evidence → Owner**.
- Distinguish evidence levels: policy unit tests, Spring Security integration tests, real browser tests, and tests routed through a proxy.
- Write negative/positive tests in **Servlet** and **WebFlux**, including asserting data remains unchanged when rejected.
- Diagnose mismatches between configuration and observed evidence, then turn findings into regression tests.

## 2. Running Scenario: An Invoice Approval System

Suppose an organization builds an **Invoice Review** system:

- SPA frontend: `https://portal.example.com`.
- API: `https://api.example.com`.
- API runs Spring Security, on either Spring MVC or WebFlux.
- Browsers log in using a system-issued **session cookie**.
- Reverse proxy terminates TLS and may forward requests over internal HTTP.
- Employees can view invoices in their own **tenant**; reviewers can approve assigned invoices.
- Invoices include PDF files, comments, approvers, status, and exports.

Illustrative endpoints:

| Endpoint | Action | Asset | Threat Level |
| --- | --- | --- | --- |
| `GET /api/invoices` | Search / list | Metadata across many invoices | Bulk data leakage |
| `GET /api/invoices/42` | Read details | Invoice 42 | BOLA/IDOR, private data |
| `GET /api/invoices/42/download` | Download PDF | Original file or copy | File leak via secondary route |
| `POST /api/invoices/42/approve` | Approve | Status and audit record | Unauthorized edit, CSRF |
| `POST /api/invoices/42/comments` | Add comment | HTML/text content | CSRF, stored XSS on render |
| `POST /api/invoices/export` | Export data | File containing multiple invoices | Wide data exposure |
| `POST /logout` | End session | Session cookie and server-side session | Old session remains usable |
| `GET /review` | Serve SPA HTML | Document and JavaScript | CSP, clickjacking, caching |

Every request traverses multiple hops. Defense layers must be tested where their decisions are actually enforced.

## 3. Sketching Data Flows and Trust Boundaries

```mermaid
flowchart LR
    U["User / Browser\nsession cookie, CORS, CSP"] -->|"HTTPS"| E["Edge / Reverse proxy\nTLS, redirects, path rewrite"]
    X["Untrusted origin"] -. "Triggers browser request" .-> U
    E -->|"Internal HTTP(S)"| F["HTTP parser + Firewall"]
    F --> S["Spring Security\nCSRF / authn / route authz"]
    S --> A["Controller / WebFlux handler"]
    A --> P["Policy service\ntenant / ACL / state"]
    P --> DB[("Database / File storage")]
    P --> LOG[("Audit log")]
    A -->|"Response + headers"| E
    E -->|"Browser-visible response"| U
    DB -. "Export / cache / preview" .-> COPY[("Data copies")]
```

A **trust boundary** is where data must be re-verified before being trusted. In this example:

1. **Untrusted origin → browser:** another site can try to trigger requests; the browser auto-sends cookies per policy, yet does not verify CSRF for the server.
2. **Browser → edge:** client-supplied method, path, body, and headers can all be tampered with; certificates/TLS only protect transport, not business permissions.
3. **Edge → application:** `Forwarded`/`X-Forwarded-*`, URL rewrites, CORS responses, caching, and host/scheme must be handled in a controlled manner.
4. **Security chain → service:** a route requiring login does not prove the principal has permissions on a specific invoice ID.
5. **Application → browser:** user-entered content must be encoded/sanitized, responses must carry proper headers; the browser enforces CSP, CORS, and HSTS.
6. **Primary data → copies:** downloads, previews, exports, logs, and caches must not become bypass paths around access controls.

Paths vary by product, so the model must reflect the **real topology** rather than assuming every app has a CDN, WAF, or gateway.

## 4. Gathering Inputs for the Threat Model

### 4.1. Inventory of Assets, Subjects, Actions, and Scopes

| Category | Questions to Gather | Examples |
| --- | --- | --- |
| Assets | What needs confidentiality/integrity/availability? | Invoice PDFs, approval state, ACLs, sessions |
| Subjects | Who can send requests? | Guests, employees, reviewers, admins, service accounts |
| Actions | Read, edit, approve, export, download, revoke? | `approve`, `download`, `export` |
| Scope | By tenant, owner, ACL, or state? | Reviewers approve only assigned invoices |
| Credentials | Cookie, bearer, Basic, proxy assertions? | Session cookie on SPA |
| Entry points | APIs, HTML, download URLs, webhooks? | `POST /api/invoices/42/approve` |
| Secondary data | Copies, caches, logs, presigned URLs? | Exported PDFs in object storage |
| Infrastructure | TLS, forwarded headers, CDN, path rewrites? | Edge TLS termination |
| Expected denials | 401, 403, 404, or 400? | 403 for CSRF, 404/403 per object policy |
| Owners | Who owns the policy and tests? | API team, frontend, platform/security team |

One endpoint can traverse multiple defense layers, and one layer serves multiple endpoints. Therefore model **asset + action + context**, rather than just a URL list.

### 4.2. Defining Security Invariants

An invariant is a **testable statement**, for example:

- **INV-01:** No unauthenticated user can read private invoice content.
- **INV-02:** A tenant A user cannot view/download/export tenant B invoices, even if guessing the exact ID.
- **INV-03:** An approval POST using a session cookie without a valid CSRF token never changes invoice state.
- **INV-04:** Only the assigned reviewer can approve a pending invoice.
- **INV-05:** JavaScript from an origin outside the allowlist is not granted browser permission to read API responses.
- **INV-06:** Untrusted comments cannot execute as scripts in HTML, and CSP limits impact if a rendering bug slips through.
- **INV-07:** Browsers receive valid HTTPS/HSTS policies for protected hosts; scheme/host cannot be spoofed via forwarded headers.
- **INV-08:** Unusual URLs/methods cannot bypass authorization rules or execute an unintended action.
- **INV-09:** After logout or session invalidation, the old session ID cannot access authenticated APIs.
- **INV-10:** Shared caches/CDNs never serve User A's invoice to User B.

Invariants must not be vague like "good security" or "XSS-proof." Specify **who, which action, which object, under what conditions, and what is observed**.

## 5. Identifying Threats with STRIDE and Abuse Cases

**STRIDE** is a mnemonic for brainstorming threat categories, not a checklist guaranteeing you caught every bug:

| STRIDE Category | Meaning | Invoice Review Scenario |
| --- | --- | --- |
| Spoofing | Impersonating identity | Stealing a session cookie to act as a reviewer |
| Tampering | Unauthorized alteration of data/requests | Forging an approval POST, altering tenant ID in body |
| Repudiation | Denying an action occurred | Approving an invoice while audit lacks actor/before–after state |
| Information Disclosure | Data leakage | Accessing cross-tenant invoices, unguarded file downloads |
| Denial of Service | Service disruption | Bulk PDF exports or oversized uploads |
| Elevation of Privilege | Gaining unauthorized privileges | Regular user abuses secondary route or mass assignment to self-approve |

**STRIDE does not prescribe exact controls.** Request forgery may be mitigated by CSRF when browsers auto-send credentials, yet also requires authentication and authorization. Data leaks via exports need object-level policies and data scoping; adding CSP alone will not fix them.

### 5.1. Writing Structured Abuse Cases

A useful abuse case follows this template:

> **Given:** what privileges and entry points does the attacker have?  
> **When:** what request or condition does the attacker trigger?  
> **Then:** what unauthorized effect must not occur?  
> **Observed evidence:** which responses, DB changes, browser policies, and logs are checked?

Example:

- **Given:** Bob belongs to tenant B, is logged in, and holds `INVOICE_READ`.
- **When:** Bob calls `GET /api/invoices/42` where invoice 42 belongs to tenant A.
- **Then:** the API returns no data for invoice 42, despite Bob holding the functional authority.
- **Evidence:** status matches policy (403 or 404); response leaks no sensitive details; secondary export/download paths are also blocked.

Compared to merely stating "we added `hasAuthority("INVOICE_READ")`," this abuse case exposes the exact **object-level authorization gap**.

## 6. Prioritizing Threats by Impact and Exploitability

Avoid inventing false precision scores without data. An internal qualitative scale works well:

- **Impact:** low / medium / high / critical.
- **Exploitability:** low / medium / high, based on public exposure, required credentials, difficulty, and prevalence of the attack path.
- **Blast radius:** single record, single tenant, entire organization; is impact persistent or reversible?
- **Detection/response:** are auditing, alerts, rate limits, session revocation, and rollback in place?

**Illustrative priority table** (not a universal scoring standard):

| Threat ID | Threat | Impact | Likelihood | Priority |
| --- | --- | --- | --- | --- |
| T-01 | Cross-tenant user downloads invoice by ID | High | High if IDs are guessable | Critical |
| T-02 | CSRF triggers unintended reviewer approval | High | Depends on cookie policy and endpoint | High |
| T-03 | XSS in comments on reviewer page | High | Depends on rendering and CSP | High |
| T-04 | HSTS missing behind TLS proxy | Medium–high | Depends on HTTP entry and threat model | Needs evaluation |
| T-05 | Unusual path causes matcher inconsistency | High | Depends on parser/proxy | High if bypass exists |
| T-06 | Shared cache serves invoice file to another user | Critical | Depends on CDN/cache rules | Critical |
| T-07 | Approval action lacks audit record | Medium–high | Not direct exploitation | Crucial for traceability |

Never use priority ratings to **skip** baseline requirements like object authorization or TLS. Priorities mainly guide remediation order, test depth, and risk sign-off.

## 7. Traceability Matrix: Threat → Invariant → Control → Evidence

This is the **core deliverable of this lesson**. Giving each row a stable ID ensures that when features evolve, you know which policies and tests to update.

| Threat ID | Related Invariant | Protection Control | Minimum Evidence | Owner |
| --- | --- | --- | --- | --- |
| T-01 BOLA/IDOR | INV-02 | Route authorization + tenant/ACL in service | IT-01 cross-tenant GET; IT-02 download; IT-03 export | API/Domain |
| T-02 Approval CSRF | INV-03, INV-04 | CSRF token + authority + state policy | IT-04 POST missing/invalid token, state unchanged; IT-05 valid token, missing permission | API/Frontend |
| T-03 Comment XSS | INV-06 | Encoding/sanitization + CSP on HTML | BT-01 browser blocks script; HTML header snapshot; output test | Frontend |
| T-04 HTTPS downgrade | INV-07 | TLS + HTTPS redirect + HSTS | E2E-01 HTTPS/HSTS behind proxy, no redirect loop | Platform |
| T-05 URL parser mismatch | INV-08 | Strict firewall + matchers + proxy canonicalization | IT-06 anomalous URL; E2E-02 through gateway | Platform/API |
| T-06 Session hijack/fixation | INV-09 | Session rotation, cookie attributes, logout invalidation | IT-07 session ID rotation; IT-08 old cookie unusable | API/Identity |
| T-07 Broad CORS | INV-05 | Origin allowlist, preflight integration | BT-02 allowed/disallowed origins in browser | API/Frontend |
| T-08 Cache leak | INV-10 | `Cache-Control`, CDN cache policy/key | E2E-03 A/B user test through CDN | Platform/API |
| T-09 Unauthorized state edit | INV-04 | Role + object/state-level authorization | IT-09 unassigned reviewer; database unchanged | Domain |
| T-10 Unscoped export | INV-02 | Result-set scoping + export permission checks | IT-10 multi-tenant export blocked/filtered properly | Domain |

Note that one row may require **multiple controls** and **evidence across multiple layers**. A `POST` returning `403` does not prove CSRF if authorization could also return `403`. Build fixtures to isolate the cause.

## 8. Distinguishing Security-Property Tests From Config-Call Tests

A strong security test verifies more than whether a library method was called.

| Verification Method | Value | Limitations |
| --- | --- | --- |
| Reading `.csrf(withDefaults())` | Reveals configuration intent | Does not prove requests hit that chain |
| Java unit test on `hasAuthority(...)` | Tests a policy function | Does not verify HTTP filters, cookies, or proxies |
| `MockMvc`/`WebTestClient` with Spring Security | Tests routing, CSRF/authn/authz, and responses on the stack | May omit real browsers, TLS termination, or CDNs |
| Integration test with DB/test fixtures | Proves rejections leave state unchanged and leak no data | Does not verify CSP/HSTS inside a browser |
| Real browser test | Proves CORS/CSP/frame/cookie policies are enforced by browser | May not include production-equivalent proxy |
| E2E through gateway/CDN | Verifies URL rewriting, HTTPS, HSTS, caching, and final headers | Needs test environment and test-data hygiene |
| Production audit/telemetry | Operational visibility, catches regressions | Never replaces tests; absence of alerts does not prove safety |

### 8.1. Test Oracle: What Constitutes a PASS?

An **oracle** is the acceptance criterion of a test. For an approval action, the oracle should check:

1. Response indicates acceptance or rejection per contract.
2. Invoice **genuinely remains `PENDING`** on rejection, with no partial updates.
3. Successful audit event count does not increment on blocked attempts.
4. No sensitive data leaks in responses or downloaded files.
5. On valid requests, the invoice transitions **exactly once** to `APPROVED` with a matching audit event.

`403` is only part of the oracle. If middleware returned 403 yet the service mutated state before the error occurred, the invariant still failed.

### 8.2. Positive Tests and Negative Tests

- **Positive test:** assigned reviewer, valid session, valid CSRF token, `PENDING` invoice → approval succeeds with expected state.
- **Negative test A:** same reviewer, same invoice, **missing CSRF token** → rejected, state unchanged.
- **Negative test B:** valid CSRF, **missing `INVOICE_APPROVE` authority** → rejected.
- **Negative test C:** valid CSRF and authority, **not assigned to invoice** → rejected.
- **Negative test D:** all conditions valid except **invoice already `CANCELLED`** → rejected by business logic.
- **Negative test E:** using a **logged-out session** → action denied.

Tests A–E prevent **masking bugs**: a request missing both CSRF and permissions cannot tell you whether permissions were actually checked.

## 9. Defining Test Fixtures and Subjects

For repeatable tests, create test-only sample data with deterministic IDs.

| Fixture | Principal | Tenant | Permissions | Notes |
| --- | --- | --- | --- | --- |
| Alice | `alice` | A | `INVOICE_READ`, `INVOICE_APPROVE` | Assigned invoice 42 |
| Bob | `bob` | B | `INVOICE_READ` | Not allowed to view invoice 42 |
| Carol | `carol` | A | `INVOICE_READ` | Same tenant, lacks approval authority |
| Dave | `dave` | A | `INVOICE_APPROVE` | Reviewer not assigned to invoice 42 |
| Anonymous | No principal | — | None | Tests private endpoints |
| Invoice 42 | — | A | — | `PENDING`, assigned to Alice |
| Invoice 43 | — | A | — | `CANCELLED`, cannot be approved |
| Invoice 99 | — | B | — | Belongs to tenant B |

**Tests involving personal/sensitive data must use synthetic fixtures**, never real invoices or production credentials. Mutating tests should run only in authorized environments with clean rollback/reset.

Invariants must be isolated across test cases. Avoid a test approving invoice 42 and breaking the next test due to stale state. Reset fixtures using transactions, migrations/test containers, or proper test isolation.

## 10. Designing Controls by Layer: Which Layer Proves Which Invariant?

### 10.1. Authentication Does Not Replace Authorization

Spring Security identifies the principal via session, token, or configured auth mechanisms. `authenticated()` guards entry, yet says nothing about invoice ownership.

A complete invariant requires:

- Authentication identifies Alice/Bob.
- Route authorization restricts endpoints to `INVOICE_READ` or `INVOICE_APPROVE` authorities.
- Service checks **tenant, ACL, reviewer assignment, state**, and editable fields.
- Downloads, previews, and exports enforce checks on the same data rather than relying on unguessable URLs.

### 10.2. CSRF Protects Request Initiation Using Ambient Credentials

With session cookies, an external page can try to make the browser send state-changing requests. Spring Security validates CSRF tokens to reject requests missing valid tokens.

- **Invariant:** approval POST missing/invalid token does not alter state.
- **Control:** CSRF on the chain actually handling the route, plus frontend token flow.
- **Evidence:** test with authorized principal and valid invoice yet missing token; verify `403` and unchanged state.

For APIs **genuinely accepting only** bearer tokens explicitly sent in `Authorization`, CSRF policies can differ. Yet having JWTs or `STATELESS` never proves by itself that cookies/ambient credentials are gone from every endpoint.

### 10.3. CORS Protects Response Reading in the Browser

Another origin can send certain requests, while the browser enforces same-origin policy and CORS when JavaScript attempts to read responses.

- **Invariant:** scripts from `https://untrusted.example.net` cannot read responses containing private invoices.
- **Control:** CORS allowlist, credentials, allowed methods/headers, preflight handled before auth rejections.
- **Evidence:** browser tests with allowed and disallowed origins; inspect preflight/actual responses alongside server authorization tests.

**Never treat CORS as a request-blocking firewall or business authorization mechanism.**

### 10.4. Security Headers and CSP Protect How the Browser Handles Responses

- **Invariant:** reviewer pages cannot be embedded in iframes from untrusted origins.
- **Control:** appropriate CSP `frame-ancestors` or `X-Frame-Options`.
- **Evidence:** browser test embedding from an external origin is blocked.

- **Invariant:** user-submitted comments never execute as scripts.
- **Control:** context-aware output encoding/sanitization + appropriate CSP `script-src`.
- **Evidence:** output rendering tests and browser tests with untrusted script payloads.

CSP on an **API JSON response** does not become the SPA HTML's CSP if HTML is served from another host. Inspect headers on the **actual HTML document**.

### 10.5. HTTPS/HSTS Protect Transport and Upgrade Behavior

- **Invariant:** users reach both API and SPA over valid TLS; browsers receive HSTS for the right hosts without redirect loops.
- **Control:** TLS/certificates/redirects at edge or app; HSTS over HTTPS; trusted forwarded headers.
- **Evidence:** E2E through the proxy checking HTTPS responses, HSTS, `Secure` cookies, and redirect destinations.

HSTS does not issue certificates and cannot fix an unencrypted internal hop over an untrusted network. Behind edge TLS termination, the backend needs trusted external-scheme detection, or the edge must emit HSTS.

### 10.6. HTTP Firewall Reduces Parser/Matcher Bypasses

- **Invariant:** encoded slashes, semicolons, or non-canonical paths do not bypass route authorization rules.
- **Control:** `StrictHttpFirewall` (Servlet) or `StrictServerWebExchangeFirewall` (Reactive) paired with sound URL/proxy rules.
- **Evidence:** integration/E2E tests sending anomalous paths into the sample system and confirming forbidden resources/actions remain unreachable.

The HTTP firewall **does not know** which tenant owns an invoice, so it never replaces service authorization.

### 10.7. Session Protection Reduces Session Abuse

- **Invariant:** pre-login sessions cannot be fixed by attackers; logged-out sessions cannot be reused.
- **Control:** session fixation protection, cookie attributes, invalidation, and expiration.
- **Evidence:** compare session IDs before/after login, replay old cookies after logout, and inspect browser-visible `Set-Cookie` headers.

`HttpOnly` makes cookies harder for JS to read, yet in-origin XSS can still issue requests carrying cookies; thus XSS and CSRF defenses remain essential.

## 11. Sample Rule Set for Servlet (Spring MVC)

Assume form login/session cookies. Backend and frontend **may reside on different origins**; CORS configuration is separated so it is never confused with CSRF or route auth.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class InvoiceServletSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error", "/assets/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/health")
                    .permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/api/invoices/*/approve")
                    .hasAuthority("INVOICE_APPROVE")
                .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                    .hasAuthority("INVOICE_READ")
                .requestMatchers(HttpMethod.POST,
                    "/api/invoices/export")
                    .hasAuthority("INVOICE_EXPORT")
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration c = new CorsConfiguration();
        c.setAllowedOrigins(List.of("https://portal.example.com"));
        c.setAllowedMethods(List.of("GET", "POST", "PUT"));
        c.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        c.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", c);
        return source;
    }
}
```

This is an **illustrative configuration**, assuming imports and Spring components are supplied; add `UserDetailsService`/identity integration, endpoints, frontend token flow, session/cookie config, and domain objects. Watch matcher ordering, restrict `/api/invoices/export`, and open other required product routes deliberately. For Servlet CORS, import `org.springframework.web.cors.UrlBasedCorsConfigurationSource`.

**Tracing code back to invariants:**

| Configuration | Supported Invariants | Still Required |
| --- | --- | --- |
| `csrf(withDefaults())` | INV-03 | Token fetch/submit flow and state assertions |
| `authorizeHttpRequests` | INV-01, partial INV-04 | Tenant/ACL/reviewer assignment in service |
| `cors(withDefaults())` + allowlist | INV-05 | Browser tests and final post-edge responses |
| `contentSecurityPolicy(...)` | Partial INV-06 | Right-host HTML, output encoding/sanitization |
| Other default/security headers | Partial INV-06/07/10 | Verify CSP, frame/cache/HSTS per response and version |
| Default firewall | Partial INV-08 | URL tests behind gateway and object auth |
| Form login / logout | Partial INV-09 | Session lifecycle, cookie attributes, auditing |

Never treat filter-only test results as proof that business invariants hold.

## 12. Service-Layer Business Controls: Unskippable Test Target

After clearing route matchers, verify the actor is authorized to approve **this specific invoice**.

Illustrative Servlet code, assuming `InvoiceRepository`, `InvoicePolicy`, `Invoice`, `InvoiceState`, and `AuditService` are real domain components:

```java
@Service
class InvoiceApprovalService {
    private final InvoiceRepository invoices;
    private final InvoicePolicy policy;
    private final AuditService audit;

    InvoiceApprovalService(
            InvoiceRepository invoices,
            InvoicePolicy policy,
            AuditService audit) {
        this.invoices = invoices;
        this.policy = policy;
        this.audit = audit;
    }

    @PreAuthorize("hasAuthority('INVOICE_APPROVE')")
    @Transactional
    public void approve(String id, Authentication actor) {
        Invoice invoice = invoices.findById(id)
            .orElseThrow(InvoiceNotFoundException::new);

        if (!policy.canApprove(actor, invoice)) {
            throw new AccessDeniedException(
                "Not assigned to approve this invoice");
        }
        if (invoice.getState() != InvoiceState.PENDING) {
            throw new IllegalStateException("Invoice is not pending");
        }

        invoice.approve(actor.getName());
        audit.recordApproved(actor.getName(), invoice.getId());
    }
}
```

Principles:

- `canApprove` must check tenant, reviewer assignment, and any non-self-approval rules.
- The invoice ID is untrusted input; never treat hard-to-guess IDs as access control.
- To guard against duplicate requests/race conditions, design transactions, optimistic locking, idempotency, and audits per requirements; CSRF tokens do not solve those problems.
- Negative tests must verify the transaction **neither updates the invoice nor records a successful approval audit**.
- In WebFlux, the corresponding service must use Reactive repositories/context and never call `block()` inside the request pipeline; business invariants stay the same.

## 13. Sample Configuration for WebFlux (Reactive)

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `authorizeExchange`, WebFilter CSRF, and `WebSession` for form login.

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class InvoiceReactiveSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .cors(cors -> cors.configurationSource(corsSource()))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/error", "/assets/**")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/health")
                    .permitAll()
                .pathMatchers(HttpMethod.POST,
                    "/api/invoices/*/approve")
                    .hasAuthority("INVOICE_APPROVE")
                .pathMatchers(HttpMethod.GET, "/api/invoices/**")
                    .hasAuthority("INVOICE_READ")
                .pathMatchers(HttpMethod.POST,
                    "/api/invoices/export")
                    .hasAuthority("INVOICE_EXPORT")
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
            corsSource() {
        CorsConfiguration c = new CorsConfiguration();
        c.setAllowedOrigins(List.of("https://portal.example.com"));
        c.setAllowedMethods(List.of("GET", "POST", "PUT"));
        c.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        c.setAllowCredentials(true);

        var source = new
            org.springframework.web.cors.reactive
                .UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", c);
        return source;
    }
}
```

This configuration illustrates modern Spring Security's lambda DSL; verify API signatures against your exact version, imports, and how `corsSource()` is wired as a bean. Reactive `CorsConfigurationSource` lives in `org.springframework.web.cors.reactive`; never import the Servlet type by mistake.

What stays identical to Servlet:

- Cookie-session requests need proper CSRF tokens.
- CORS is an origin allowlist, not authorization.
- CSP must sit on **the actual HTML response rendered by the browser**.
- Tenant/ACL and state checks must still run in the domain/service layer.
- TLS/proxy/HSTS and HTTP firewall behavior must be observed on real paths.

What differs:

| Aspect | Servlet | WebFlux |
| --- | --- | --- |
| HTTP security config | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| CSRF repository | `CsrfTokenRepository` / `HttpSessionCsrfTokenRepository` | `ServerCsrfTokenRepository` / `WebSessionServerCsrfTokenRepository` |
| Session | `HttpSession` | `WebSession` |
| Context | `SecurityContextHolder` in Servlet integration | `ReactiveSecurityContextHolder` in Reactor context |
| Firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| CORS source | `org.springframework.web.cors.*` | `org.springframework.web.cors.reactive.*` |
| Request testing | `MockMvc` | `WebTestClient` |

**Do not port Servlet code relying on `HttpServletRequest`/thread-locals verbatim into a Reactive pipeline.** If policy evaluation needs reactive I/O, build `Mono<Boolean>`/`Flux` and compose non-blockingly in the service.

## 14. IT-04: Writing a CSRF Test That Separates CSRF From Authorization (Servlet)

Assume `MockMvc` integrates Spring Security, invoice 42 is `PENDING`, and Alice is the assigned reviewer. Examples use `spring-security-test` and a queryable fixture repository.

```java
@Test
void approveWithoutCsrfMustNotChangeInvoice() throws Exception {
    mvc.perform(post("/api/invoices/42/approve")
            .with(user("alice").authorities(
                new SimpleGrantedAuthority("INVOICE_APPROVE"))))
        .andExpect(status().isForbidden());

    assertThat(invoiceRepository.findById("42").orElseThrow()
            .getState())
        .isEqualTo(InvoiceState.PENDING);
    assertThat(auditRepository.countApprovalsFor("42"))
        .isZero();
}
```

Key points:

- Alice is granted both the authority and business assignment for invoice 42. Without this fixture, `403` could come from authorization and fail to prove CSRF.
- `with(csrf())` is omitted so the request intentionally lacks the token.
- Assert both state and audit records, not only the HTTP status code.
- Repository/fixture classes, `assertThat`, and audit queries are illustrative; your application must supply them.

### 14.1. Testing Valid Token Without Authority

```java
@Test
void csrfTokenDoesNotGrantApprovalAuthority() throws Exception {
    mvc.perform(post("/api/invoices/42/approve")
            .with(user("carol").authorities(
                new SimpleGrantedAuthority("INVOICE_READ")))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertThat(invoiceRepository.findById("42").orElseThrow()
            .getState())
        .isEqualTo(InvoiceState.PENDING);
}
```

### 14.2. Testing Valid Authority Failing Business Condition

```java
@Test
void unassignedReviewerCannotApprove() throws Exception {
    mvc.perform(post("/api/invoices/42/approve")
            .with(user("dave").authorities(
                new SimpleGrantedAuthority("INVOICE_APPROVE")))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertThat(invoiceRepository.findById("42").orElseThrow()
            .getState())
        .isEqualTo(InvoiceState.PENDING);
}
```

These three tests isolate **three distinct rejection causes**. Follow them with a positive test using Alice, valid CSRF, and valid payload to confirm security config does not block legitimate approvals.

### 14.3. Limits of `MockMvc` Helpers

`with(user(...))` mocks the principal and `with(csrf())` mocks the CSRF token for Spring Security tests. They **do not** verify password login flows, cookie flags, session rotation, SPA token lifecycles, browser CORS, or proxy TLS. Gather that evidence from dedicated integration/browser/E2E tests.

## 15. Equivalent Testing in WebFlux with `WebTestClient`

`spring-security-test` provides `mockUser()` and `csrf()` mutators for WebFlux. Ensure `WebTestClient` integrates Spring Security and domain fixtures are set up.

```java
@Test
void reactivePostWithoutCsrfIsDenied() {
    webTestClient
        .mutateWith(mockUser("alice")
            .authorities(new SimpleGrantedAuthority(
                "INVOICE_APPROVE")))
        .post()
        .uri("/api/invoices/42/approve")
        .exchange()
        .expectStatus().isForbidden();

    StepVerifier.create(invoiceRepository.findById("42"))
        .assertNext(invoice ->
            assertThat(invoice.getState())
                .isEqualTo(InvoiceState.PENDING))
        .verifyComplete();
}
```

This is an illustrative test; real Reactive repositories return `Mono<Invoice>` with their own state isolation. Never call `block()` directly inside a request pipeline to inspect security context.

### 15.1. Valid CSRF Does Not Bypass Authorization

```java
@Test
void reactiveCsrfDoesNotBypassAuthorization() {
    webTestClient
        .mutateWith(mockUser("carol")
            .authorities(new SimpleGrantedAuthority(
                "INVOICE_READ")))
        .mutateWith(csrf())
        .post()
        .uri("/api/invoices/42/approve")
        .exchange()
        .expectStatus().isForbidden();
}
```

### 15.2. Positive Tests Must Assert Concrete Conditions

With Alice, `mutateWith(csrf())`, and an approvable fixture, assert both the contract-compliant success response and transition to `APPROVED`. Merely calling `exchange()` without assertions proves nothing.

### 15.3. Mock JWT Tests Do Not Replace Real Token Validation

In bearer-only APIs, `mockJwt()` tests route/scope rules, **not real JWT signatures, issuers, audiences, or expiry**. Write dedicated tests against the real decoder/resource server. Also verify that bearer-only APIs do not inadvertently accept cookies/sessions as credentials if you rely on that assumption to exempt CSRF.

## 16. IT-01/02/03/10: Testing Data Leakage Across Every Read Path

A solid policy on `GET /api/invoices/42` can still be bypassed via `/download` or exports.

### 16.1. Object Authorization

With Bob (tenant B) and invoice 42 (tenant A):

```java
mvc.perform(get("/api/invoices/42")
        .with(user("bob").authorities(
            new SimpleGrantedAuthority("INVOICE_READ"))))
    .andExpect(status().isForbidden());
```

If your app deliberately returns `404` to hide resource existence, adjust the assertion to match policy. **What matters is that the response leaks no invoice 42 details**, and logs/error payloads disclose no confidential data.

### 16.2. Downloads and Previews

For `GET /api/invoices/42/download` or `preview`, repeat Bob's scenario and check:

- No PDF bytes or preview content returned.
- No storage keys, long-lived presigned URLs, or internal paths leaked.
- No public cache responses storing sensitive documents.
- Valid downloads include proper `Content-Type`/`Content-Disposition` and `X-Content-Type-Options: nosniff`.

### 16.3. Multi-Resource Exports

Test export POSTs containing invoice IDs `[42, 99]` or broad filters. Policy must ensure:

- Only permitted records are exported, or the whole request fails if forbidden records are included.
- Metadata/exports of other tenants are never exposed.
- Export queries are always scoped by tenant.

**Test oracle:** file contents and row counts must match the principal's permissions—not merely `200 OK` or `403`. For async exports, test job status, download path, and issued URL lifecycle too.

## 17. BT-02: CORS Evidence Must Run in a Browser

Assume the SPA is hosted at `https://portal.example.com`. The API permits only that origin to read credentialed responses.

### 17.1. Inspecting Preflights with an HTTP Client

```bash
# Allowed origin. Use test-environment endpoints only.
curl -i -X OPTIONS https://api.example.com/api/invoices/42/approve \
  -H 'Origin: https://portal.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Disallowed origin.
curl -i -X OPTIONS https://api.example.com/api/invoices/42/approve \
  -H 'Origin: https://untrusted.example.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
```

CORS may return `Access-Control-Allow-Origin: https://portal.example.com` and `Access-Control-Allow-Credentials: true` for the valid origin. Never return `Access-Control-Allow-Origin: *` on credentialed responses.

### 17.2. What `curl` Cannot Prove

`curl` can forge any `Origin` and inspect responses regardless of CORS; it **does not enforce the same-origin policy**. Browser tests must confirm:

1. Frontend on the allowed origin sends requests and reads responses after satisfying auth/CSRF per policy.
2. JavaScript on disallowed origins **is denied permission to read responses**.
3. The server still authenticates and authorizes even when the origin is allowlisted.
4. For preflighted requests, `OPTIONS` is not rejected by authentication filters due to lacking cookies.
5. `Vary: Origin` or compatible cache keys exist when CORS responses vary by origin.

**Note:** blocking JavaScript from reading responses does not guarantee requests never reached the server. Hence INV-03 (CSRF) and INV-05 (CORS) still require **two separate test suites**.

## 18. BT-01: CSP, XSS, and Clickjacking Evidence

### 18.1. CSP Must Sit on the Right-Origin HTML Document

Sample CSP:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

If SPA HTML is served by a CDN at `portal.example.com` while Spring Boot returns JSON from `api.example.com`, CSP on the JSON does not become the SPA's policy. **The test target is the actual HTML response loaded by the browser.**

### 18.2. Two Distinct Kinds of Evidence

**Evidence of safe application rendering:**

- Create a test comment containing HTML/script-like syntax.
- Server/template renders it as safe text via encoding/sanitization.
- The DOM creates no executable `<script>` elements from that input.
- Untrusted content is never assigned to dangerous sinks.

**Evidence of browser policy enforcement:**

- CSP is present on the HTML response.
- Scripts outside the allowlist/nonce/hash fail to run.
- Iframes from disallowed origins cannot frame the reviewer screen when `frame-ancestors`/`X-Frame-Options` are active.
- If using `Content-Security-Policy-Report-Only`, browsers **only report** without blocking; tests must distinguish both modes.

Fix XSS at the source via encoding/sanitization rather than relying on CSP alone. Cookie `HttpOnly` makes cookies harder for JS to read yet does not prevent an in-origin script from calling APIs under the current session.

### 18.3. Browser Tests Must Account for Legitimate Assets

An overly strict CSP can break your own JS bundles, CDNs, fonts, WebSockets, or stylesheets. Test **both directions**:

- Malicious scripts or iframes are blocked.
- Core SPA functionality, API calls, login/logout, and forms keep working.

Never add `'unsafe-inline'` broadly just to clear violations; move inline scripts to external files or use nonces/hashes properly.

## 19. E2E-01: HTTPS and HSTS Must Be Tested Behind the Reverse Proxy

HSTS is a response policy **remembered by the browser**, not a way to create TLS itself. Example:

```http
Strict-Transport-Security: max-age=31536000
```

To verify INV-07:

1. Send requests to the **public hostname** over HTTPS, not just internal HTTP to the backend.
2. Confirm certificate/TLS validity.
3. Verify `Strict-Transport-Security` arrives over HTTPS with the right `max-age` and scope.
4. If `includeSubDomains` is present, verify covered subdomains genuinely support HTTPS.
5. On HTTP redirects, confirm no loops occur and `Location` targets the right host/scheme.
6. Verify session `Set-Cookie` carries `Secure` per policy.
7. Verify edge/WAF-generated error responses include required headers where expected.

### 19.1. TLS Termination Scenarios

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS"| E["Reverse proxy\nTLS termination"]
    E -->|"Internal HTTP or HTTPS"| S["Spring Boot / Security"]
    S --> E
    E -->|"HTTPS + HSTS if policy emits"| B
```

When the backend sees only internal HTTP, Spring Security may omit HSTS because the request is not seen as HTTPS. Options:

- **Edge emits HSTS** on browser-facing HTTPS responses, or
- Configure the app to detect the external scheme via **trusted forwarded headers** so it emits HSTS accurately.

Never trust `Forwarded`/`X-Forwarded-*` supplied by arbitrary clients. The proxy must strip/overwrite untrusted values and the backend must accept metadata only from trusted hops.

### 19.2. HSTS Behaves Differently Across Clients

Modern browsers enforce HSTS per browser rules and may preload it; CLI HTTP clients usually do not remember or enforce HSTS like a browser. Thus `curl -I` proves **header presence**, not full browser HSTS enforcement.

## 20. IT-06/E2E-02: HTTP Firewall and URL Path Evidence

An often overlooked risk is discrepancies between:

- Path inspected by proxy/gateway.
- Path after container URL decoding/normalization.
- Path seen by security matchers.
- Path executed by the final controller/handler.

Characters like `%2F`, `;`, `//`, and special URL forms can yield different outcomes across layers.

### 20.1. Mechanisms Across Both Stacks

| Servlet | Reactive |
| --- | --- |
| `HttpFirewall` | `ServerWebExchangeFirewall` |
| `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Integrated with `FilterChainProxy` | Integrated with `WebFilterChainProxy` |
| Path/method rules on Servlet requests | Rules on `ServerWebExchange` |

**Never relax the firewall simply because a URL with `;` returned an error.** Verify whether the route has a valid business need, how proxy/container normalize it, and whether a safer URL design exists.

### 20.2. Test Oracle

- Normal URLs route cleanly and permissions remain enforced.
- Anomalous requests behave consistently: rejected by parser/firewall or deliberately normalized **without bypassing authorization**.
- Other tenants' data cannot be read or modified under any URL encoding.
- Statuses (`400`, `403`, or proxy codes) may vary by rejecting layer; assert **no side effects and no data leaks**.
- Both local tests and gateway tests uphold the invariant, even if status codes differ slightly.

If the backend firewall rejects `%2F` while the WAF decodes paths beforehand, inspect requests **hop by hop** to understand the active enforcement.

## 21. IT-07/08: Sessions and Cookies Need Lifecycle Evidence

Sessions are valuable assets too: a stolen session ID can represent user privileges.

### 21.1. Before and After Login

For standard Servlet form login, Spring Security provides session fixation protection; modern Servlet containers typically rotate the session ID upon authentication. Tests should verify:

- Pre-login session ID (if present) vs. post-login session ID.
- New session carries the real account's principal and permissions.
- No unauthorized privileges or attributes leak from pre-login state.
- Custom login/SSO flows preserve the same protection.

In WebFlux, sessions and context use `WebSession`/`ServerSecurityContextRepository`; never assume Servlet session fixation/concurrency APIs transfer directly to WebFlux.

### 21.2. After Logout

Test sending requests with the **old cookie** after successful logout:

- Cannot access endpoints requiring authentication.
- Session state is invalidated or credentials revoked per architecture.
- Cookie clearing uses matching `Domain`/`Path` so browsers remove it when needed.
- Across multiple replicas/session stores, requests to other instances cannot resurrect logged-out sessions.

Never declare "logout is secure" merely because the UI redirected to `/login`.

### 21.3. Cookie Attributes on Real Responses

Target configuration example:

```http
Set-Cookie: JSESSIONID=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an **example**, not a promise that the framework emits these attributes automatically. Cookies may be created by the Servlet container, Spring Session, `WebSession`, or the edge. Browsers apply `SameSite`, `Secure`, `Domain`, and `Path` per real request; `SameSite=None` normally requires `Secure`, and third-party cookie restrictions may limit behavior further.

Never record **real values** of session cookies or CSRF tokens in test reports; record presence/absence, attributes, outcomes, and test IDs only.

## 22. E2E-03: Caching Can Undermine Authorization Evidence

Suppose Alice is authorized to view invoice 42. The API verifies permissions and returns `200`. A misconfigured CDN caches that response under a cache key lacking user partitioning.

Bob later requests the **same URL**. If the CDN serves Alice's response **before the backend checks permissions**, Bob sees invoice 42 despite sound service authorization.

### 22.1. Invariant to Prove

**INV-10:** private resources must never be served to another user by a shared cache.

### 22.2. Evidence

1. Log in as Alice and request invoice 42 through the **public CDN-fronted path**.
2. Log in as Bob in a separate session/browser profile and request the same URL.
3. Confirm Bob receives none of Alice's data or files.
4. Inspect `Cache-Control`, `Vary`, cache-status headers if exposed, and cache-key policies.
5. Check secondary copies: PDF downloads, previews, exports, and temporary URLs.

Sensitive data typically needs `Cache-Control: no-store` or tailored private cache policies, coordinated with the CDN/gateway. `Vary: Origin` partitions responses by CORS origin, **not by user identity**.

## 23. One Right Security Chain Does Not Guarantee the Request Used It

A system may define multiple `SecurityFilterChain` or `SecurityWebFilterChain` beans, such as:

- Browser chain: form login/session cookie, CSRF.
- Bearer-only API chain: JWT, rejects cookies.
- Health chain: public/restricted.
- Fallback chain: denies undefined routes.

Spring Security selects **the first matching chain in order**, not all chains sequentially. Testing only `/api/**` does not prove `/review/**` or download routes are protected.

### 23.1. Adding Chain-Selection Evidence

| Test | Intent | Signal to Verify |
| --- | --- | --- |
| Bearer-only API receives only a cookie | Cookies cannot authenticate the API | Principal not authenticated |
| Browser POST missing CSRF | Browser chain retains CSRF | Request blocked |
| Health check request | Exposes only minimal public info | No configs/secrets leaked |
| Unknown route | Fallback denies access | Does not land in an open chain |
| Download URL | Matches data-protecting chain | No bypass via secondary route |
| Login / logout | Hits intended chain per design | Session and token lifecycles work |

**Test configs must mirror the real application.** Test slices that omit filter chains do not prove production security.

## 24. When Tests Fail: Diagnose by Symptom and Boundary

| Symptom | Layer Likely Rejecting or Failing | What to Verify | Extra Evidence Needed |
| --- | --- | --- | --- |
| POST gets `403` despite login | CSRF or authorization | Token, session, permissions, chain | Test missing token + full permissions; valid token + missing permission |
| Preflight `OPTIONS` gets `401/403` | CORS integration / auth order | Origin, methods, headers, absent cookie | Browser preflight and post-proxy response |
| CORS error yet `curl` returns `200` | Browser same-origin / CORS | Allow-origin/credentials, actual response | Browser tests with allowed/disallowed origins |
| Bob can view invoice 42 | BOLA/IDOR | Tenant/ACL on read/download/export | Cross-tenant fixture |
| Comment script executes | XSS rendering, missing/weak CSP | DOM sinks, encoding, HTML CSP | Output test + browser test |
| CSP on API but missing on SPA | Wrong host emitting CSP | Which CDN/host serves the HTML | Headers of the HTML document |
| HSTS missing in prod | TLS termination, proxy rewrite | External scheme, HSTS owner | HTTPS response through edge |
| HTTPS redirect loop | Trusted forwarded headers | Scheme/host before and after proxy | E2E redirect trace |
| `%2F` path gets `400` | Parser/firewall/WAF | Which hop rejected and why | Hop-by-hop trace, normal vs. anomalous URLs |
| Old cookie still works after logout | Session invalidation / store | Cookie path, session store, other nodes | Multi-instance logout test |
| CDN leaks another user's data | Shared cache | Cache keys, cache policy, headers | A/B user test through CDN |
| Mock JWT passes yet real JWT fails | Decoder/issuer/audience/expiry | Real token validation | Integration test with real decoder |

### 24.1. Compact Decision Tree

```mermaid
flowchart TD
    R["Request behaves unexpectedly"] --> B{"Did backend process the request?"}
    B -- No --> EDGE["Inspect edge / WAF / firewall / routing"]
    B -- Yes --> ST{"Was response an error or success?"}
    ST -- Error --> C{"CSRF / authn / authz / validation?"}
    C --> T["Isolate conditions with fixtures and negative tests"]
    ST -- Success --> BR{"Does browser still report an error?"}
    BR -- Yes --> H["CORS / CSP / cookies / HSTS / iframe"]
    BR -- No --> D["Check data + side effects + caching"]
    EDGE --> E["Compare request/response at each hop"]
    T --> FIX["Apply targeted policy fix + regression test"]
    H --> FIX
    D --> FIX
    E --> FIX
```

Start with one concrete request: method, URL, scheme, origin, cookie/token presence (never values), response status, and where the response originated. Never relax protections merely because the app returned `403` or `400`.

## 25. Evidence Needs Clear Provenance and Scope

A security test report should answer:

- **Evidence ID:** unique identifier, e.g., `IT-04`.
- **Threat ID / Invariant:** what does this prove?
- **Deployed build:** commit/build, Spring Security/Boot versions, browser/proxy config.
- **Environment:** local, integration, staging behind edge, or production observation? What differs?
- **Setup:** fixtures, roles, tenants, cookie/CSRF state, path, origin.
- **Input:** sanitized request/response summary with secrets redacted.
- **Expected / Observed:** what should happen vs. what actually occurred.
- **State assertion:** database, audit, files/exports, caches, or sessions after the request.
- **Result:** PASS / FAIL / BLOCKED, owner, remediation ticket.
- **Limitations:** which real browser, TLS, cookie, or proxy behaviors were not covered?

### 25.1. Test Evidence Template

```text
Evidence ID: IT-04
Threat ID: T-02
Invariant: INV-03
Environment: integration (Servlet, Spring Security configured)
Precondition: Alice has INVOICE_APPROVE and is assigned invoice 42;
              invoice 42 is PENDING.
Action: POST /api/invoices/42/approve without CSRF token.
Expected: Reject request, invoice 42 remains PENDING,
          no successful approval audit event.
Observed: [to be filled by the test execution]
Result: PASS / FAIL / BLOCKED
Limitations: No real browser, CDN or HTTPS proxy in this test.
Owner: API team
```

This is a **blank template**, not a report of an executed test. Fill in `Observed` and `PASS` only after actually running it in the stated environment. Never fabricate test outcomes.

## 26. Embedding Traceability Into the Development Workflow

The goal is not creating a STRIDE table and shelving it. The threat table must **connect directly to code changes and regression tests**.

### 26.1. Before Coding

1. Document the feature, assets, trust boundaries, and principal types.
2. List abuse cases: cross-tenant, CSRF, XSS, caching, cookies, path rewriting.
3. Define clear invariants.
4. Assign policy ownership: backend, frontend, gateway, CDN, or browser.
5. Choose the right test level for each invariant.

### 26.2. During Pull Requests

When adding an endpoint:

- Update the threat/invariant traceability table.
- Declare route/method authorization explicitly.
- Enforce object- and field-level permissions in services.
- Verify whether requests use session cookies and CSRF.
- If modifying HTML/JS, update CSP and browser tests.
- If adding gateway/CDN rules, update E2E header/cache/TLS tests.
- Attach test results; never just write "security enabled."

### 26.3. Before Release

- Run negative and positive tests on the corresponding Servlet/WebFlux service.
- Verify CSP/HSTS/CORS/cookies on final browser-received responses.
- Run A/B user cache tests through production-equivalent infrastructure.
- Check path normalization when introducing a reverse proxy, WAF, or gateway.
- Audit all security chains and unclassified endpoints.
- Confirm auditing, incident response, and session lifecycle/timeouts.

### 26.4. Post-Release

Security logs/alerts should help detect:

- Spikes in CSRF validation failures.
- Authentication/authorization anomalies by user, tenant, or endpoint.
- CORS preflight failures after frontend deployments.
- Spikes in CSP violation reports after script/CDN changes.
- TLS/redirect/HSTS errors per hostname.
- HTTP firewall rejections by path pattern, without logging credentials.
- Session anomalies, logout failures, and cache leaks.

**Telemetry never replaces test evidence**: an absence of alerts does not prove an absence of bugs. Use operational signals to update your threat model and add new regression tests.

## 27. Exercise: Building a Threat-to-Test Plan for a Refund Feature

### Context

An e-commerce application has:

- SPA at `https://shop.example.com`; API at `https://api.example.com`.
- Form login / session cookies.
- Endpoint `POST /api/refunds/{id}/approve` restricted to managers.
- HTML page displaying the refund reason (customer-supplied text).
- Reverse proxy handling TLS; gateway caches certain responses.
- Backend may run on Servlet or WebFlux.

### Requirements

1. List at least **6 assets** and **4 trust boundaries**.
2. Write at least **8 abuse cases**: CSRF, missing authority, cross-tenant, XSS, bad CORS, HSTS/trusted forwarding, firewall path, and shared cache.
3. For each case, state a verifiable **invariant**.
4. Pick the right controls and owners: Spring Security, service, frontend, browser, proxy, or CDN.
5. Write at least **2 positive tests**, **6 negative tests**, and **2 browser/edge tests**.
6. Cover both Servlet and WebFlux in at least one test; highlight differing classes/configurers.
7. Design evidence that never leaks PII, session cookies, or tokens in logs.
8. For each test, specify **whether business state actually changed**.

### Deliverable Table

| Threat ID | Invariant | Control | Test / Evidence | Pass Condition |
| --- | --- | --- | --- | --- |
| RF-01 | POST missing CSRF cannot approve refund | CSRF + session | Servlet MockMvc / WebFlux WebTestClient | 403 and `PENDING` unchanged |
| RF-02 | Cross-tenant user cannot view refund record | Object auth | Cross-tenant integration test | No payload leaked |
| RF-03 | Untrusted reason text cannot execute script | Encode + CSP | Browser test | Script blocked, valid UI works |
| RF-04 | Untrusted origin cannot read API | CORS allowlist | Browser test | Read access denied |
| RF-05 | HTTPS and HSTS work behind proxy | TLS + HSTS | Edge E2E | Valid HTTPS, proper HSTS |
| RF-06 | Unusual URL cannot bypass rules | Firewall + proxy | Integration/edge | Forbidden action not executed |
| RF-07 | Logged-out session is unusable | Session invalidation | Authn integration | Old cookie cannot access API |
| RF-08 | CDN never mixes cached refund records | Cache policy | A/B user through CDN | No cross-user data received |

**Grading criteria:** the table clearly links threats to invariants, isolates root causes in tests, verifies business state, and explicitly notes untested boundaries. A table merely stating "enable Spring Security" is insufficient.

## 28. Checklist Before Finalizing Your Threat Model and Test Suite

- [ ] Inventory assets, owners, actors, credentials, endpoints, and data copies.
- [ ] Diagram browser → proxy → Spring Security → service → data flows and trust boundaries.
- [ ] Give every threat a concrete abuse case, impact, and exploitation prerequisites.
- [ ] Give every threat a verifiable invariant rather than "be secure."
- [ ] Select matching controls: authorization, CSRF, CORS, CSP/headers, TLS/HSTS, firewall, sessions, caching.
- [ ] Separate server-side request checks from browser-enforced response policies.
- [ ] Confirm the exact Servlet/WebFlux stack and security chain handling each endpoint.
- [ ] Enforce CSRF on unsafe cookie-session requests; verify the frontend token flow works.
- [ ] Scope CORS allowlists to real browser clients; handle preflights before cookie-checking auth rejects them.
- [ ] Place CSP on the right host's HTML alongside output encoding/sanitization.
- [ ] Verify HTTPS/HSTS, forwarded headers, `Secure` cookies, and redirects behind the proxy.
- [ ] Keep the firewall strict on anomalous URLs; never relax rules without justification.
- [ ] Test session login/logout/timeout lifecycles instead of relying on UI redirects.
- [ ] Verify downloads, previews, exports, and CDN caches against indirect leaks.
- [ ] Write positive/negative tests isolating CSRF, authorization, object policy, and state checks.
- [ ] Confirm rejected requests leave database, audit logs, and side effects **unchanged**.
- [ ] Run browser tests for CORS/CSP/framing/HSTS that `curl` cannot enforce.
- [ ] Run E2E tests through the real gateway/CDN or equivalent topology where needed.
- [ ] Document environment, version, fixtures, expected, observed, and limitations in evidence.
- [ ] Redact secrets/tokens/PII in evidence; never mark PASS without running the test.
- [ ] Add or update Threat ID-linked regression tests for every policy or endpoint change.

## 29. References for Building a Trustworthy Test Suite

Cross-check APIs and defaults against **your active Spring Security/Spring Boot version**; Java snippets here are educational examples requiring imports, fixtures, repositories, frontend wiring, and a real runtime.

- [Spring Security — Servlet authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Servlet method security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Reactive authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet HTTP security headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive HTTP security headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet session management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — MockMvc testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — WebTestClient testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — Forwarded headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy)
- [MDN — Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [OWASP — Threat Modeling](https://owasp.org/www-community/Threat_Modeling)
- [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)

**Conclusion:** configuring a protection control is only the **middle step** of the process. Reliable engineering outcomes trace cleanly from **assets and attack paths → security invariants → boundary-specific protection controls → tests with clear preconditions → reproducible evidence**. That is how you prove Spring Security Protection actually works across Servlet, WebFlux, and the full browser–proxy–application path—rather than guessing from a dependency or a single configuration line.
