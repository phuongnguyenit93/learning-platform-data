# Automatic Protection Scope and Application Code Responsibilities

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security provides multiple HTTP and browser protection layers: CSRF, CORS, security headers, Content Security Policy (CSP), HTTP Strict Transport Security (HSTS), HTTP firewall, and session management. These components perform critical checks at the **HTTP boundary**, but they do not automatically understand every business rule or the entire infrastructure that the application depends on.

This lesson belongs to the **Protection Boundaries** chapter and answers the question:

> **What does Spring Security enforce automatically when a request passes through the filter chain, and what must application code or infrastructure take responsibility for?**

For example, a POST to `/documents/101/publish` may pass authentication, CSRF, and the `ROLE_EDITOR` check, yet the caller still might **not own document 101**. If the service does not verify the owner, Spring Security has no built-in way to infer that domain-specific rule. Similarly, a valid CSRF token does not prove an uploaded file is harmless, does not prevent duplicate business processing, and does not guarantee that proxies are not logging sensitive information.

This lesson targets both **Servlet/Spring MVC** and **Spring WebFlux/Reactive**, with responsibility tables, code examples, tests, and a checklist. Examples follow the style of Spring Security 6.x, Spring Boot 3.x, and Java 17+; exact behavior must be verified against the specific version and configuration used in deployment.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the scope of `SecurityFilterChain` and `SecurityWebFilterChain` for a given request.
- Distinguish protection **enforced by the framework inside the chain** from checks that **business logic and infrastructure must provide**.
- Avoid mistaking CSRF, CORS, CSP, HSTS, HTTP firewall, or session management for a silver bullet.
- Design resource-, tenant-, and owner-level authorization beyond URL/role authorization.
- Place input validation, output encoding, file scanning, idempotency, auditing, and resource limits at the right layer.
- Test both requests rejected by security **and** requests that pass security but are rejected by the service.
- Apply the same principles to WebFlux without copying Servlet configuration or blocking the Reactor event loop.

## 2. Multi-Layer Protection Model

```mermaid
flowchart TD
  U["Browser or API client"] --> P["TLS / reverse proxy / ingress"]
  P --> N["Servlet container or Reactive server"]
  N --> S["Spring Security filter chain"]
  S --> C["MVC controller or WebFlux handler"]
  C --> V["Application service / domain policy"]
  V --> D["Database / storage / downstream service"]
  P -. "HTTPS, body limit, rate limit, forwarding" .-> P
  S -. "CSRF, authn, authz, headers, firewall" .-> S
  V -. "Owner, state, validation, idempotency" .-> V
  D -. "Constraint, access, retention, backup" .-> D
```

The boundary of a protection layer depends on **what information it has** and **what decisions it is allowed to make**.

- Spring Security knows the request URL/method, headers/cookies, principal, and configured policies. It can verify CSRF and route/method permissions.
- The controller/service knows the business payload, database records, owner, order state, quotas, and related constraints.
- The reverse proxy/ingress knows network connections, TLS, body size, system load, and operational limits.
- The database/storage enforces unique constraints, transactions, storage permissions, backups, and integrity that HTTP filters do not provide on their own.

**No single layer replaces all the others.** For example, a POST rejected with 403 at Security can still consume bandwidth or temporary disk space if a proxy, container, or multipart parser reads the body beforehand.

### 2.1. "Automatic" Does Not Mean Always Applied

A Spring Security protection takes effect only when:

1. The request passes through the **filter chain that contains that protection**.
2. The right chain is selected based on `securityMatcher`, order, and URL/method.
3. The protection is enabled, not excluded, and configured compatibly with the request.
4. Related dependencies (cookies, session, authentication repository, forward headers) work properly.
5. Code after the filter does not inadvertently undo the protection already applied.

When security never sees the request, or the app intentionally bypasses the chain, the request cannot be considered protected by the framework.

## 3. Responsibility Breakdown Table

| Topic | Spring Security Helps With | Application Code Must Do | Infrastructure Must Do |
| --- | --- | --- | --- |
| Authentication | Login/filter, principal, `SecurityContext` | Account policies, re-auth for sensitive actions | Identity provider, TLS, secret management |
| URL authorization | `requestMatchers`, role/authority checks | Owner, tenant, record state, field-level rights | Protect endpoints outside the app |
| CSRF | Token generation/repository, unsafe request checks | Render/send tokens, keep GET side-effect-free, separate idempotency | Secure cookies, proxies, and logs |
| CORS | Origin/preflight handling per configuration | Choose origin/method/header/credentials allowlist | Prevent proxy from overriding policy |
| Security headers | Default and custom headers | CSP policy, output encoding, file download handling | HTTPS/HSTS, proper forwarding |
| HTTP firewall | Reject certain malformed URLs/paths/methods | Input validation, path canonicalization, quotas | WAF, rate/body limits |
| Session | Authentication integration, fixation/logout | Draft state, session UX, re-auth and concurrency policy | TTL, cookie flags, session store |
| Upload | CSRF and route authorization | File type/content scanning, owner, storage key | Multipart limits, temp cleanup |
| Transaction | Does not prevent duplicate business writes automatically | Unique constraints, idempotency, transactions | Retry/queue policy |
| XSS and injection | Some risk-reducing headers | Escape/sanitize HTML, SQL parameters, safe templates | Dependency security, monitoring |
| Audit and operations | Security events/principal context | Audit who did what, never log secrets | Log retention and secure access |

Do not interpret this table as a requirement to **reimplement** CSRF/authentication yourself. Use Spring Security's built-in mechanisms properly, then add the invariants that the framework cannot infer.

## 4. Execution Boundary of the Security Filter Chain

### 4.1. A Chain Only Protects Matching Requests

In Servlet applications, `FilterChainProxy` selects the first `SecurityFilterChain` whose matcher matches. When an application has multiple chains, ordering matters. The following example **only illustrates chain selection** and is not a complete production configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ChainSelectionExample {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api/**")
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/public/**").permitAll()
                        .anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
```

If there is only a chain matching `/api/**` with no catch-all chain or alternative protection, URLs outside `/api/**` may **not be protected by Spring Security**. For each chain, you must actively evaluate CSRF, credentials, statefulness, and policy. HTTP Basic can still involve CSRF when browsers send credentials automatically; do not disable CSRF just because an endpoint path includes the word API.

### 4.2. PermitAll vs. Ignoring Security

| Form | Does the Request Pass Through the Spring Security Chain? | Impact |
| --- | --- | --- |
| `requestMatchers("/assets/**").permitAll()` | Yes, if it matches the chain | Does not require authorization, while other filters/headers can still run. |
| `web.ignoring().requestMatchers("/assets/**")` | Does not pass through the chain | None of the chain's protections apply to ignored URLs. |
| `securityMatcher("/api/**")` without another chain | This chain does not cover out-of-scope URLs | Needs a catch-all chain or alternative protection. |

For static assets and public pages, `permitAll()` is usually preferable to ignoring security altogether, unless there is a clear reason and you understand which headers/filters are lost.

### 4.3. Filter Order and Dispatcher Types

Some processing runs before Security (reverse proxy, multipart filter, method override), while other processing runs after Security. If `MultipartFilter` runs before `CsrfFilter`, a forged request can still create temporary files before returning 403. Filter order therefore affects **resource cost, observed HTTP method, and applied policy**.

Servlet dispatcher types `REQUEST`, `FORWARD`, `ERROR`, and `ASYNC` can interact with filter registration and authorization. If you allow `FORWARD`/`ERROR` to render views, allow only the flows strictly needed so data-mutating routes do not become an unchecked bypass.

## 5. CSRF: Prevents Forgery, Does Not Prove Business Validity

Spring Security normally requires a CSRF token for state-changing methods such as POST, PUT, PATCH, and DELETE, and does not require one for GET/HEAD/OPTIONS/TRACE under the assumption that they are safe read operations.

### 5.1. What Spring Security Can Handle Automatically

- Use `CsrfTokenRepository` to generate/store/load tokens, typically backed by `HttpSession` by default in Servlet apps.
- Expose the token to requests/views through a handler; in Spring Security 6, deferred tokens and BREACH masking are used by default.
- Read the token from a form parameter or header according to the active configuration.
- Reject unsafe requests when the token is missing or invalid, typically with 403.
- Coordinate token lifecycle with login/logout and session changes as configured.

### 5.2. What the Application Must Not Neglect

- **GET must never mutate data.** If the application deletes records via GET, default CSRF protection will not block it.
- HTML forms must render the hidden `_csrf` field properly; Thymeleaf `th:action` can integrate automatically with Spring MVC/Security.
- JavaScript fetch/XHR must send the token in a header/body compatible with the repository/handler. After login, logout, or session changes, an old token may no longer be valid.
- Authorization must check the specific owner/resource; a CSRF token does not grant permission.
- Input must be validated, version-checked, and protected against duplicate processing. CSRF is not an idempotency key.
- Never put the token in a query URL or logs; never use `csrf.disable()` as a quick fix when a form is misconfigured.

### 5.3. Example: Valid Token, Wrong Owner

```text
alice, ROLE_EDITOR
POST /documents/202/publish + valid CSRF
        |
        v
CsrfFilter: PASS
URL authorization: PASS
        |
        v
Service loads document 202
ownerUsername = bob
        |
        v
Domain authorization: REJECT
        |
        X Do not publish bob's data
```

Spring Security provides **method security** and custom authorization hooks to help bring complex policies into the security layer when the application defines the corresponding rules. By default, however, it does not know which user owns each record in the database.

### 5.4. CORS Does Not Replace CSRF

CORS is primarily a mechanism for **browsers to control whether scripts on another origin may read a response** and to handle certain preflight requests. It does not authenticate users, does not prevent all cross-site form submissions, and does not constrain non-browser HTTP clients such as cURL.

A cross-site form can submit a request even when the attacker's JavaScript **cannot read the response**. Therefore, CORS must never be used as a reason to disable CSRF; the two mechanisms solve different problems.


## 6. CORS: Framework Handles Preflight, Application Defines Trusted Origins

CORS is a classic example where **technical plumbing** does not replace **policy decisions**. Spring Security can integrate `CorsConfigurationSource` to handle preflight requests in the right place, but it cannot decide on its own which of your organization's frontends may use cookies to call an API.

### 6.1. Questions You Must Answer

| Question | Implementation Decision |
| --- | --- |
| Which origins are trusted? | Use an explicit allowlist, e.g., `https://app.example.test`. |
| Which methods are actually needed? | Only GET/POST, or add PATCH/DELETE only for APIs that need them. |
| Which headers may clients send? | `Content-Type`, `Accept`, the CSRF header, and justified app headers. |
| Are cross-origin cookies/credentials used? | Only if the architecture requires it and the origin is trusted. |
| Is preflight handled before authentication? | Necessary: OPTIONS preflight requests usually do not carry session cookies. |
| Will the browser actually send the cookie? | Check `SameSite`, `Secure`, credentials, and domain/path. |

Never configure `Access-Control-Allow-Origin: *` together with credentials. And never blindly reflect every client-supplied `Origin` without a strict policy: doing so expands the trust boundary.

### 6.2. Sample Servlet CORS Configuration

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class BrowserCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        cfg.setAllowedOrigins(List.of("https://app.example.test"));
        cfg.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cfg.setAllowedHeaders(List.of(
                "Content-Type", "Accept", "X-CSRF-TOKEN"));
        cfg.setAllowCredentials(true);
        cfg.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cfg);
        return source;
    }
}
```

To use this with `HttpSecurity`, configure `http.cors(Customizer.withDefaults())` and ensure the corresponding bean is picked up by security. The domain in the example is illustrative; it **is not a real URL**.

**Troubleshooting note:** A preflight rejected by CORS is different from a POST rejected by `CsrfFilter`. In DevTools, if the browser does not send the POST because OPTIONS failed, that is not evidence that the CSRF token is wrong. For cookie-authenticated requests, CORS, CSRF, and authorization must all be configured properly.

### 6.3. Cross-Origin Is Not Necessarily Cross-Site

Two origins differ when they differ in **scheme, host, or port**; two sites are determined by browsers using separate rules (schemeful site / eTLD+1). Thus, an SPA on another subdomain can be cross-origin while still same-site for `SameSite` cookies; conversely, browser policies or third-party-cookie restrictions may block cookies.

Never design CSRF logic around the assumption that "CORS succeeded, so the cookie must have been sent." Inspect the Network tab and your actual threat model.

## 7. Security Headers, CSP, and HSTS: Conditional Mitigation

Spring Security can write several default security headers to responses within the chain. Headers such as `X-Content-Type-Options`, framing protections, cache-control, and HSTS for HTTPS may appear depending on version and configuration. **The exact headers emitted must be verified on actual responses**, not assumed from memory of another version.

Importantly, Spring Security **does not automatically generate a complete CSP tailored to every UI**; the application must decide which script/style sources and browser behaviors are permitted.

### 7.1. Header Boundary Table

| Header / Mechanism | What It Helps With | What It Does Not Solve on Its Own |
| --- | --- | --- |
| `X-Content-Type-Options: nosniff` | Reduces certain MIME-sniffing attacks | Does not verify that an uploaded file is safe. |
| `X-Frame-Options` | Reduces clickjacking risk when a page is embedded | Does not replace CSRF or resource ownership checks. |
| CSP `frame-ancestors` | Controls where a page may be embedded | Does not prevent all forged requests. |
| CSP `script-src` | Restricts script sources and some XSS paths when strict | Does not replace output escaping, input validation, and frontend review. |
| `Strict-Transport-Security` | Instructs browsers to use HTTPS for the host on future visits | Does not install TLS certificates or verify proxy forwarding. |
| `Referrer-Policy` | Controls URL data sent via Referer | Does not strip query tokens from access logs or proxy tracing. |
| `Cache-Control: no-store` | Reduces caching of responses containing sensitive data | Does not replace authorization or scrub data from logs. |
| `Permissions-Policy` | Restricts certain browser features | Does not enforce business permissions or CSRF. |

For example, `X-Frame-Options: DENY` can protect an admin page from iframe embedding, but a public API that allows GET on another user's private data due to a missing owner check is still vulnerable. These layers **do not overlap in function**.

### 7.2. Configuring Headers on Servlet

Inside a `SecurityFilterChain`, you can customize CSP:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class BrowserHeaderConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; "
                                      + "script-src 'self'; "
                                      + "object-src 'none'; "
                                      + "base-uri 'self'; "
                                      + "frame-ancestors 'none'")))
                .build();
    }
}
```

This is a **standalone SecurityFilterChain to illustrate headers**. If the application already has another chain like in Section 4, merge the `headers(...)` block into the existing chain rather than registering two competing catch-all chains.

This policy only works when pages do not need inline scripts or external allowlisted origins; do not copy it blindly. Organizations can start with `Content-Security-Policy-Report-Only`, observe violations without leaking sensitive data, and refine the policy as needed. Broadly adding `'unsafe-inline'` just to "make UI errors go away" undermines defensive value.

Spring Security helps **attach headers**; application code must still escape HTML output, avoid `th:utext` with untrusted content, use parameterized SQL, and govern script dependencies.

### 7.3. HSTS Behind a Reverse Proxy

An application receiving plain HTTP from a reverse proxy while end users actually connect over HTTPS may see the wrong scheme if proxy forwarding is not configured securely. Spring Security typically adds HSTS only when the request is recognized as secure, while TLS certificates and HTTP-to-HTTPS redirects are usually managed at the edge/proxy.

Infrastructure checklist:

1. Enable HTTPS with valid certificates and an appropriate redirect policy.
2. Trust `Forwarded`/`X-Forwarded-*` headers only from **trusted proxies**; never accept arbitrary client-supplied forwarding headers.
3. Verify HSTS on actual **public HTTPS responses**, including login and error pages.
4. Choose `max-age` according to your operational plan; `includeSubDomains` or `preload` requires evaluating **every subdomain** and the difficulty of reversing it.
5. Avoid conflicting headers emitted by both edge and application; define clearly who owns the policy.

No `headers()` configuration handles TLS, DNS, load balancers, certificates, and proxy forwarding automatically.

## 8. HTTP Firewall Is Not a WAF or All-Purpose Input Validator

Servlet Spring Security uses `HttpFirewall` (such as `StrictHttpFirewall`) to reject certain unusual URLs, paths, or HTTP methods, reducing matching discrepancies between the container and security. This is an important layer before authorization, but its scope **does not cover all user input**.

### 8.1. What HTTP Firewall Can Do

- Reject certain disallowed paths, encodings, characters, or HTTP methods as configured.
- Reduce the risk that security matchers and the application interpret a request path differently.
- Block anomalous requests recognized by firewall rules early.
- Complement URL authorization without replacing business access control.

### 8.2. What the Firewall Does Not Know

The HTTP firewall cannot determine on its own:

- Whether filename `../../confidential` is safe to store in storage.
- Whether JSON `{"amount": -1000000}` is valid for business rules.
- Whether an application-written regex carries a ReDoS risk.
- Whether a SQL query built by concatenating user input causes SQL injection.
- Whether an uploaded PDF contains malware, macros, or unwanted content.
- Whether the user has exceeded a quota or whether an order has already been paid.

Those questions require **validation + service-layer policy + safe storage/database APIs + resource limits**.

### 8.3. Do Not Relax the Firewall Just to Make an Endpoint Work

If a path is rejected by `StrictHttpFirewall` due to semicolons, slashes, or encoded characters, do not immediately allow all dangerous characters. Determine whether the route genuinely needs that URL shape, whether data can be normalized or moved into parameters or the request body, and whether proxy and controller layers interpret paths consistently.

A "fix" that makes the firewall accept every URL can introduce a vulnerability when an authorization matcher interprets one path while the controller processes another. If rules must be relaxed, test both valid URLs and bypass variants.

### 8.4. Rate Limiting and Request Size Are Outside Default Scope

Even a request that receives 403 from Spring Security may have already consumed bandwidth, connection slots, and body buffers earlier. Limits must be placed at the proxy and server, for example:

- Request and file-upload size limits, max parts, request duration, and concurrency limits.
- Rate limiting by identity, IP, or action, accounting for NAT or shared identities.
- Quotas and circuit breakers for downstream storage and APIs.
- Appropriate timeouts and backpressure for resource-intensive operations.
- Monitoring for `413 Payload Too Large`, `429 Too Many Requests`, 4xx/5xx rates, and saturation metrics.

Do not assume Spring Security provides a WAF, antivirus, API rate limiter, or business quota enforcement out of the box.

## 9. Session Management: HTTP Identity Is Different from Business State

Session management lets Spring Security work with `HttpSession` or `WebSession`, maintain authentication state, and support protections such as session fixation mitigation, logout, and invalid session handling. However, **the lifetime of all domain data, drafts, and business transactions** remains an application design concern.

### 9.1. What Spring Security Supports

- Persists `SecurityContext` according to the configured session or security context repository.
- Supports session creation policies and Servlet session fixation protection, depending on the authentication flow.
- Integrates logout, clearing authentication, optionally invalidating the session, and clearing the CSRF token per strategy.
- Supports session management strategies and concurrent-session controls in appropriate models and configurations.
- Provides hooks to handle invalid/expired sessions or redirect to login depending on the application.

### 9.2. The Application Must Handle the Rest

| Scenario | What Can Happen | What the Application Must Do |
| --- | --- | --- |
| User fills out a form while session times out | POST gets 403/login redirect or another session error | Save drafts appropriately, guide re-login, fetch a new token. |
| Login in tab B while tab A still holds old HTML | Token in tab A may no longer match the repository | Do not auto-replay POST; require fetching a fresh form/token. |
| User switches accounts in the same browser | Old drafts may belong to the previous account | Verify owner before restoring draft data. |
| Two tabs edit the same resource | Stale data causes lost updates | Optimistic locking/versioning, return 409 on conflict. |
| Logout right after clicking save | Unclear whether the request completed | Check business state / idempotency. |
| Multiple nodes without shared session | Requests may hit different sessions | Use a shared session store or compatible routing architecture. |

### 9.3. Cookie Flags and bfcache

Cookie attributes `Secure`, `HttpOnly`, `SameSite`, domain, and path must be configured at the framework, servlet container, or proxy according to policy. `SameSite` helps, but does not fully replace CSRF. `HttpOnly` reduces JavaScript's ability to read the session cookie, but does not stop XSS from making requests using the browser's existing cookies.

Browser Back and bfcache can display an old page even after the session has ended. **Seeing a form on screen does not prove the principal or CSRF token is still valid.** Never replay a sensitive POST automatically after fetching a new token; verify data, permissions, and transaction state.

### 9.4. A Stateless API Is Not Automatically Secure

If an API uses a bearer token explicitly attached by JavaScript in the `Authorization` header and has no automatically sent cookie credentials, its CSRF model differs from a cookie-session browser app. Yet when the same application also has form login or cookie-based refresh tokens, you must evaluate **each route and chain**. Never set `sessionCreationPolicy(STATELESS)` and assume the entire application needs no CSRF, authorization, CORS, or XSS protection.

**Key boundary:** Statelessness is how authentication state is stored, not a mechanism that blocks all forged requests or replaces business authorization.


## 10. Resource-Level Authorization: Servlet/Spring MVC Example

To see the boundary clearly, consider an application where users with `ROLE_EDITOR` can publish documents. Business rules also require that the document **be managed/owned by that specific user**. Two users may both hold the EDITOR role, yet neither may publish the other's documents.

### 10.1. SecurityFilterChain Protects Method and Path

This example uses **a standalone chain**; in practice, do not register competing catch-all chains from earlier sections at the same time. Merge CORS/CSP policies according to your chosen design.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.POST,
                                "/documents/*/publish")
                            .hasRole("EDITOR")
                        .requestMatchers(HttpMethod.GET,
                                "/documents/**")
                            .authenticated()
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

What `SecurityFilterChain` **knows**:

- The request must be a POST and the path must match `/documents/*/publish`.
- The principal must hold an authority equivalent to `ROLE_EDITOR`.
- The CSRF token must be valid when POST uses the default policy.

What the chain **does not know**: whether document `id=101` belongs to `alice` or `bob`, whether it is already published, whether it has a business lock, or whether legal approval is required before publishing.

### 10.2. Service Enforces Owner and State

To keep the code self-contained without a database, this example uses `ConcurrentHashMap`; **this is an illustrative model, not production persistence**.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DocumentService {

    public record Document(
            long id, String ownerUsername, boolean published) {}

    private final Map<Long, Document> documents =
            new ConcurrentHashMap<>(Map.of(
                    101L, new Document(101, "alice", false),
                    202L, new Document(202, "bob", false)
            ));

    public void publishOwned(long id, String actorUsername) {
        documents.compute(id, (key, current) -> {
            // Return 404 for nonexistent or unauthorized documents.
            if (current == null ||
                    !current.ownerUsername().equals(actorUsername)) {
                throw new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Document not found");
            }

            // Repeated publish is handled without creating new state in this demo.
            if (current.published()) {
                return current;
            }

            return new Document(
                    current.id(), current.ownerUsername(), true);
        });
    }

    public boolean isPublished(long id) {
        Document doc = documents.get(id);
        return doc != null && doc.published();
    }
}
```

The `ownerUsername` constraint is checked against **server-managed data**, not taken from a client-supplied hidden input like `owner=alice`. If `bob` submits `alice`'s ID, the service must reject it even though both are EDITORs and the CSRF token is valid.

In production, place owner/tenant and state checks in the **same transaction as the update**, using conditional SQL updates or optimistic locking where appropriate to avoid race conditions. Do not treat `ConcurrentHashMap` as a multi-node transactional store.

### 10.3. Controller Must Not Bypass the Service

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DocumentController {

    private final DocumentService service;

    public DocumentController(DocumentService service) {
        this.service = service;
    }

    @PostMapping("/documents/{id}/publish")
    ResponseEntity<Void> publish(@PathVariable long id,
                                 Authentication authentication) {
        // Actor comes from SecurityContext, not from the request body.
        service.publishOwned(id, authentication.getName());
        return ResponseEntity.noContent().build();
    }
}
```

The example responds with **204 No Content** once the service finishes; if integrated with an HTML form, you may choose a 303 redirect to GET detail, but never switch publish to GET just to avoid CSRF.

### 10.4. Distinguishing the Three Cases

```mermaid
flowchart TD
  R["POST /documents/101/publish"] --> T{"Valid CSRF token?"}
  T -- "No" --> X["403: Security does not call controller"]
  T -- "Yes" --> A{"Has ROLE_EDITOR?"}
  A -- "No" --> Y["403: Authorization does not call controller"]
  A -- "Yes" --> O{"Actor is document owner?"}
  O -- "No" --> Z["404/403 from domain policy, not published"]
  O -- "Yes" --> P["Service changes state, HTTP 204"]
```

**The same HTTP 403 can originate from different layers.** A CSRF failure does not mean the session expired; an authorization failure cannot be fixed by reissuing a CSRF token. When an application chooses 404 to avoid disclosing whether another user's record exists, write tests according to the **chosen security contract**.

### 10.5. Method Security Is a Tool, Not Built-In Domain Knowledge

Spring Security supports method-level authorization via `@EnableMethodSecurity`, `@PreAuthorize`, or custom authorization managers. Applications can turn ownership checks into reusable policies. Nevertheless, developers still have to define how owner, tenant, and valid state are determined.

If a service can be invoked from multiple entry points (controller, scheduler, message consumer, batch job), a check placed only on the URL chain may **fail to protect non-HTTP callers**. Placing domain invariants in the service/domain or shared policy reduces the risk of gaps.

## 11. Application Responsibilities You Cannot Delegate to HTTP Filters

### 11.1. Data Validation and Injection Prevention

Once Spring Security allows a request through, JSON, form, path, and multipart data remain **untrusted input**. You need:

- Validation for types, value ranges, lengths, enums, and cross-field relationships.
- Never concatenate SQL/JPQL from user input; use bind parameters and safe query APIs.
- Context-aware output escaping for HTML/attributes/JavaScript; never render unvetted HTML using raw HTML APIs.
- Business constraint checks in the service and database, not just frontend JavaScript validation.
- Result-count limits, pagination, and query complexity limits to protect resources.

`@Valid` on a DTO is a Bean Validation helper, and **does not automatically encode all business policy**. For instance, a negative amount may pass a DTO that only checks `@NotNull` while violating business rules.

### 11.2. Object Access Control and Multi-Tenancy

Prevent **IDOR/BOLA**, where a user alters an `id` in the URL to access or mutate another user's record. Verify:

- Principal and tenant are **obtained from a trusted source**, never from a client-editable hidden field.
- Queries are scoped by owner/tenant or the service rejects unauthorized access before writing.
- Relationships between child and parent resources are checked, not merely broad roles.
- Database row-level security (if used) is defense in depth, not a blind substitute for service policy.
- Batch/chunk operations must also verify every record or filter explicitly by tenant.

### 11.3. File Upload and Content Security

`CsrfFilter` knows only about tokens; `HttpFirewall` filters only certain request shapes; neither step automatically verifies uploaded file content.

An upload pipeline needs: size limits, max part limits, extension allowlists, MIME + magic-byte checks, content inspection (and antivirus per threat model), server-generated storage keys, private/quarantine storage, download authorization, and cleanup. Never use `MultipartFile.getOriginalFilename()` directly as a storage path or place uploaded files in a web root where the browser can execute them.

If multipart parsing runs **before security**, a request with a missing or invalid CSRF token can still consume disk/RAM. Prefer sending the CSRF token in a header for JavaScript uploads so filters can read the token earlier in the application, while still enforcing limits at the proxy and container.

### 11.4. Idempotency and Transactions

A CSRF token is **not** a duplicate-submission lock. Two POSTs from the same session carrying the same token can both be valid, because the token is normally reused over the session lifecycle rather than rotated per POST.

For order-creation or payment actions:

1. The client sends an `Idempotency-Key` or operation ID defined by the architecture.
2. The server binds that key to the actor/operation, checking for duplicate requests and processed state.
3. The database uses unique constraints and transactions to guarantee consistent outcomes.
4. If the response is lost due to a network issue, the client can query status instead of blindly resending.
5. Security still verifies CSRF, authentication, and authorization **on every unsafe request**.

This belongs to **business logic and persistence**, and cannot be accomplished merely by configuring `csrf().asHeader()`.

### 11.5. Redirects, URLs, and Logging

Spring Security can handle success/failure redirects, but application code must avoid:

- **Open redirects** from unallowlisted `next`/`returnUrl` parameters.
- Placing CSRF tokens, session cookies, credentials, or sensitive payloads in query strings.
- Logging full request bodies, `Authorization` headers, or session tokens in logs/traces.
- Leaking information through redirects to unintended origins.
- Using GET to perform state changes merely because an endpoint is redirected to.

For diagnostics, use correlation IDs, status codes, normalized route templates, and error categories; restrict log retention and access according to sensitivity.

## 12. Stage-by-Stage Defense: Requests Have Cost Before Reaching the Service

A good design question to ask is: **what resources have already been consumed before a request is verified?**

| Stage | Resources That Can Be Consumed | Controls |
| --- | --- | --- |
| Before Spring Security | TLS handshake, bandwidth, proxy buffers | Ingress rate limits, timeouts, max body size |
| Early Servlet multipart filter | Temporary files, memory/CPU, many parts | File limits, temp quotas, cleanup, parser limits |
| Authentication | Password hashing/verification, identity provider calls | Lockout/rate controls, circuit breakers, IdP policy |
| Data-level authorization | Database queries for owner/tenant | Bounded queries, indexes, permission-aware caching |
| Service data writes | DB locks, transactions, storage | Quotas, constraints, optimistic concurrency |
| Downstream API | Latency, retries, queue pressure | Timeouts, backoff, idempotency, bulkheads |

Returning 403 at the security layer is necessary, but insufficient against DoS if the backend has already buffered a massive body before reaching the filter. Never treat `SecurityFilterChain` as a governor for the entire request lifecycle.

### 12.1. A Scenario That Looks Secure on Paper

One team tested only that a POST missing CSRF returns **403**. However, the ingress had no body limit; a 5 GB request was buffered to temporary storage before the CSRF filter ran. The 403 test **PASSED for CSRF**, yet the system remained vulnerable to storage exhaustion.

Tests need to verify: security status, **that no side effects occurred**, temporary disk/RAM usage, request size limits, and cleanup. Operational checks cannot be replaced by a simple unit test.


## 13. WebFlux/Reactive: Same Boundaries, Different APIs and Lifecycle

In Spring WebFlux, Spring Security uses **`SecurityWebFilterChain`** and **`CsrfWebFilter`** instead of Servlet filters. Under the default session configuration, tokens can be managed via `WebSessionServerCsrfTokenRepository` and exposed as a `Mono<CsrfToken>` on `ServerWebExchange`.

Yet a Reactive request still crosses the same boundaries:

```text
Browser / API client
    |
    v
Netty / Reactive server / proxy
    |
    v
SecurityWebFilterChain
    |  CSRF, authentication, authorization, headers
    v
WebFlux controller / handler
    |
    v
Reactive application service
    |  owner, tenant, state, validation, idempotency
    v
Reactive repository / storage / downstream
```

**Reactive does not automatically mean more secure.** If the service skips owner checks, WebFlux still has IDOR/BOLA. If a handler calls blocking JDBC or file I/O on the event loop, the system can suffer performance degradation or DoS even when the security policy is sound.

### 13.1. Reactive Security Chain

This is a **configuration for a separate WebFlux application**; do not register it alongside the Servlet `HttpSecurity` sample in Section 10 in the same runnable app.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveDocumentSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.POST,
                                "/documents/*/publish")
                            .hasRole("EDITOR")
                        .pathMatchers(HttpMethod.GET,
                                "/documents/**")
                            .authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

`.csrf(Customizer.withDefaults())` enables the default policy. If the API uses session cookies, every POST still needs a token. Configuring role-based authorization is only the first layer; the service must still check the owner.

### 13.2. Reactive Service Checks Owner and Applies the Change

The following in-memory example **intentionally avoids blocking I/O**. Operations on the map are tiny and serve only to illustrate boundaries. Production should use reactive database drivers and appropriate transactions/persistence.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@Service
public class ReactiveDocumentService {

    public record Document(
            long id, String ownerUsername, boolean published) {}

    private final Map<Long, Document> documents =
            new ConcurrentHashMap<>(Map.of(
                    101L, new Document(101, "alice", false),
                    202L, new Document(202, "bob", false)
            ));

    public Mono<Void> publishOwned(long id, String username) {
        return Mono.fromRunnable(() ->
                documents.compute(id, (key, current) -> {
                    if (current == null ||
                            !current.ownerUsername().equals(username)) {
                        throw new ResponseStatusException(
                                HttpStatus.NOT_FOUND,
                                "Document not found");
                    }
                    if (current.published()) {
                        return current;
                    }
                    return new Document(
                            current.id(), current.ownerUsername(), true);
                })
        ).then();
    }

    public boolean isPublished(long id) {
        Document doc = documents.get(id);
        return doc != null && doc.published();
    }
}
```

`Mono.fromRunnable(...)` creates a Publisher that executes upon subscription, avoiding side effects before security and the controller properly handle the Publisher. Real applications must not run blocking database queries directly inside this method; switch to R2DBC or an appropriate non-blocking API and enforce owner/state conditions in the update.

### 13.3. Reactive Controller Reports Success Only After the Service

```java
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveDocumentController {

    private final ReactiveDocumentService service;

    public ReactiveDocumentController(ReactiveDocumentService service) {
        this.service = service;
    }

    @PostMapping("/documents/{id}/publish")
    Mono<ResponseEntity<Void>> publish(@PathVariable long id,
                                       Mono<Principal> principal) {
        ResponseEntity<Void> response =
                ResponseEntity.noContent().build();

        return principal.flatMap(actor ->
                service.publishOwned(id, actor.getName())
                        .thenReturn(response));
    }
}
```

When CSRF and role checks pass but the owner does not match, the Publisher from the service emits a `ResponseStatusException` and returns 404 according to WebFlux's error mapping. No state changes occur. The controller never passes a role or owner from the request body into the service.

### 13.4. Reactive CORS, Headers, and Multipart

- **CORS** in WebFlux uses the corresponding Reactive classes/configurations (e.g., `org.springframework.web.cors.reactive.CorsConfigurationSource`). Do not copy `UrlBasedCorsConfigurationSource` from the Servlet package into WebFlux.
- **Security headers** are configured via `ServerHttpSecurity.headers(...)`, not with an identical Servlet `HttpSecurity` DSL. CSP still requires an application policy; HSTS still requires proper HTTPS/proxy detection.
- **CSRF tokens** in WebFlux are typically exposed as a `Mono<CsrfToken>` on the exchange. Templates or GET endpoints must consume the Publisher rather than casting synchronously to a token.
- **Multipart bodies** are handled by WebFlux codecs and part readers, not governed by `spring.servlet.multipart.*`. Some Reactive request handlers do not read CSRF from multipart form bodies by default; for JavaScript uploads, send the token in a header instead of enabling multipart parsing just to locate the token.
- **Servlet HTTP firewall** is not a component you can copy verbatim into WebFlux; verify the request validation and firewall controls enforced by your Reactive stack, server, or gateway.

### 13.5. Do Not Block the Event Loop Just Because Security Passed

What not to do:

```java
// DO NOT do this in handlers running on the Reactor event loop:
// Document doc = jdbcTemplate.queryForObject(...);
// externalClient.block();
// Files.copy(filePart, ...); // Unscheduled blocking I/O

// Proper approach depends on your driver/storage:
// return reactiveRepository.findById(id)
//         .flatMap(doc -> checkOwnerAndSave(doc, principal))
//         .then();
```

Blocking operations must be replaced with non-blocking APIs or dispatched onto an appropriate scheduler when truly unavoidable; at the same time, design timeouts, cancellation, limits, and transactions so concurrent requests passing security do not overload the system.

## 14. Testing Servlet: Both HTTP Boundary and Domain Boundary

A test proving only `403 Forbidden` when CSRF is missing is **not enough**. You must verify at least three independent cases:

1. Missing/invalid CSRF: filter rejects, service does not publish.
2. Valid CSRF but missing `ROLE_EDITOR`: authorization rejects, service does not publish.
3. Valid CSRF + role, wrong owner: service rejects, data remains unchanged.

### 14.1. MockMvc Based on the Section 10 Configuration and Service

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentBoundaryTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    DocumentService service;

    @Test
    void withoutCsrfDoesNotPublish() throws Exception {
        mvc.perform(post("/documents/202/publish")
                        .with(user("bob").roles("EDITOR")))
                .andExpect(status().isForbidden());

        assertFalse(service.isPublished(202));
    }

    @Test
    void invalidCsrfDoesNotPublish() throws Exception {
        mvc.perform(post("/documents/202/publish")
                        .with(user("bob").roles("EDITOR"))
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());

        assertFalse(service.isPublished(202));
    }

    @Test
    void viewerIsNotAllowedEvenWithCsrf() throws Exception {
        mvc.perform(post("/documents/202/publish")
                        .with(user("bob").roles("VIEWER"))
                        .with(csrf()))
                .andExpect(status().isForbidden());

        assertFalse(service.isPublished(202));
    }

    @Test
    void editorCannotPublishSomebodyElsesDocument() throws Exception {
        mvc.perform(post("/documents/202/publish")
                        .with(user("alice").roles("EDITOR"))
                        .with(csrf()))
                .andExpect(status().isNotFound());

        assertFalse(service.isPublished(202));
    }

    @Test
    void ownerWithRoleAndCsrfMayPublish() throws Exception {
        mvc.perform(post("/documents/101/publish")
                        .with(user("alice").roles("EDITOR"))
                        .with(csrf()))
                .andExpect(status().isNoContent());
    }
}
```

`with(user(...))` sets a mock principal to isolate authorization checks and does not replace real login/password/session-cookie tests. `with(csrf())` injects a valid token into the MockMvc request, and **does not verify that templates actually render the token**. In form-based apps, perform a GET on the view and verify the hidden `_csrf` input in the rendered HTML.

The demo uses a singleton map and distinct IDs so tests minimize interference with one another. In larger or parallel test suites, create isolated fixtures and reset state; do not rely on shared mutable data as an implicit precondition.

### 14.2. Testing Owner Conditions on a Real Database

With JPA/JDBC, owner checks in the service should run within the same transaction. Concurrent requests mutating owner/state can race if load–check–save code lacks proper locking or constraints.

Illustrative conditional SQL example:

```sql
UPDATE documents
SET published = TRUE
WHERE id = :documentId
  AND owner_username = :actorUsername
  AND published = FALSE;
```

After the statement, the service must distinguish `0` updated rows caused by **already published**, **unauthorized**, or **not found**, according to the business contract. Never treat `rowsUpdated=0` as universal success. Add unique constraints, optimistic version columns, or locking when the domain requires it.

### 14.3. Test Route Coverage as Well

Beyond the tests above, verify:

- Do newly added URLs pass through a catch-all chain, or were they missed by an overly narrow `securityMatcher`?
- Do static assets and public URLs still receive security headers when using `permitAll()`?
- Does any GET endpoint accidentally modify data?
- Does a multipart POST missing CSRF create temporary files before being rejected?
- Do cookie/session changes after logout/login properly invalidate old forms?
- Do `FORWARD`/`ERROR` dispatches leak data or bypass checks due to custom matchers?
- Does an API receive an HTML login redirect when the frontend thinks it got a 200 JSON response?

Test every boundary rather than asserting HTTP status for a single happy path.

## 15. Testing Reactive with WebTestClient

For the WebFlux app in Section 13, `spring-security-test` provides `SecurityMockServerConfigurers.csrf()` and `mockUser(...)`.

### 15.1. Testing CSRF, Role, and Owner Logic

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

// Illustrative snippet inside a test class configured with WebTestClient,
// Spring Security integration, and ReactiveDocumentService.
webTestClient.mutateWith(mockUser("bob").roles("EDITOR"))
        .post()
        .uri("/documents/202/publish")
        .exchange()
        .expectStatus().isForbidden();

assertFalse(service.isPublished(202));

webTestClient.mutateWith(mockUser("bob").roles("VIEWER"))
        .mutateWith(csrf())
        .post()
        .uri("/documents/202/publish")
        .exchange()
        .expectStatus().isForbidden();

assertFalse(service.isPublished(202));

webTestClient.mutateWith(mockUser("alice").roles("EDITOR"))
        .mutateWith(csrf())
        .post()
        .uri("/documents/202/publish")
        .exchange()
        .expectStatus().isNotFound();

assertFalse(service.isPublished(202));

webTestClient.mutateWith(mockUser("alice").roles("EDITOR"))
        .mutateWith(csrf())
        .post()
        .uri("/documents/101/publish")
        .exchange()
        .expectStatus().isNoContent();
```

This is an **illustrative method-level test snippet** requiring a configured `WebTestClient` bean and corresponding service/test fixture, such as `@SpringBootTest(webEnvironment=RANDOM_PORT)` or binding the application context directly with Spring Security test integration. Keep missing-token, role, and owner tests separate so you can pinpoint exactly where a failure occurs.

### 15.2. Assertions You Cannot Rely On Mock WebTestClient Alone For

Mocked requests may bypass the ingress proxy, TLS termination, or proxy header rewriting. Therefore, integration and browser tests are needed to verify:

- Real browser CORS preflight and cookies.
- HSTS appearing on HTTPS responses from the public origin.
- CSP not breaking the UI or opening unnecessary allowances.
- Body and multipart limits at both ingress and WebFlux codecs.
- Multi-node session store and timeouts.
- Traces and logs not storing bearer tokens, cookies, or CSRF tokens.
- Consistent HTTP method handling and URL normalization across proxy and backend.

**Never treat passing Reactive tests as proof that infrastructure is configured correctly.**


## 16. Real-World Scenarios: Pinpointing Which Boundary Is Leaking

| Symptom | Why Spring Security Config Looks "Right" Yet Remains Insecure | Component to Fix |
| --- | --- | --- |
| User with `ROLE_EDITOR` views/edits another tenant's documents | URL authorization checks only role, not tenant/owner | Service/repository authorization; tenant filters, transactions |
| POST without CSRF returns 403, yet server disk fills up | Multipart/proxy buffers the body before security runs | Proxy/container multipart limits, temp quotas, rate limiting |
| Page sends CSP, yet XSS occurs via HTML template | CSP is too permissive or application renders unescaped HTML | Escape/sanitize data, tighten CSP, review dependencies |
| Browser uses HTTPS, yet HSTS is missing | Proxy forwarding is wrong or edge/app fails to emit the header | TLS/forwarding/headers at the public origin |
| CORS allowlist is enabled, yet attackers still submit cross-site forms | CORS does not block all cross-site form submissions | CSRF + cookies + authorization |
| `SecurityFilterChain` matches `/api/**`, leaving `/admin/**` uncovered | Missing catch-all chain or URLs excluded | Filter chain design, matcher coverage |
| File upload has a valid CSRF token but contains malware | CSRF does not scan file contents | File validation/scanning/quarantine |
| Valid order POST duplicates after a network retry | CSRF is not an idempotency key | Operation ID, unique constraint, transaction |
| Session fixation protection is enabled, yet tab A still submits a stale form | Browser keeps old HTML in cache/bfcache after session changes | Session recovery UX, fetch new token, state versioning |
| HTTP firewall blocks odd URL characters, yet path traversal happens in filename | Firewall inspects request path, not body/file metadata | Safe path APIs, storage keys, content validation |
| MockMvc tests pass, yet browser fails on upload | Browser cookies/CORS/proxy or real filter order differs from mocks | Integration/E2E tests in production-like topology |

**When diagnosing, find the first failing step** and identify which layer made the decision. For example, 403 can come from CSRF, authorization, or domain policy; 413 can come from proxy or container; 409 can come from optimistic locking. Never blindly disable another protection layer just to make a request go through.

### 16.1. Inspection Model for a Sensitive Request

```mermaid
flowchart TD
  A["State-changing request"] --> B{"Through right security chain?"}
  B -- "No" --> C["Chain scope error: fix matcher/registration"]
  B -- "Yes" --> D{"Valid CSRF and authentication?"}
  D -- "No" --> E["403/401/redirect: business logic does not run"]
  D -- "Yes" --> F{"Authorized for route/method?"}
  F -- "No" --> G["403 authorization"]
  F -- "Yes" --> H{"Valid owner/tenant/state?"}
  H -- "No" --> I["403/404/409 per domain contract"]
  H -- "Yes" --> J{"Valid input, quota, version?"}
  J -- "No" --> K["400/409/413/422 per error"]
  J -- "Yes" --> L["Transaction/idempotency"]
  L --> M["Auditable and measurable outcome"]
```

This diagram is an **inspection mental model**, not a rigid order for every filter. A proxy may reject a request beforehand, and an app with custom matchers may have its own ordering. Use it to identify **who owns each condition** and spot missing tests.

## 17. Pre-Release Review Checklist

### 17.1. Spring Security and HTTP Policy

- [ ] Every sensitive URL has an appropriate filter chain; no endpoint accidentally falls outside `securityMatcher` and catch-all chains.
- [ ] Public routes use `permitAll()` intentionally; any ignored paths have been reviewed for lost headers/filters.
- [ ] Authorization uses sensible default-deny and does not rely solely on broad roles when resources need owner/tenant checks.
- [ ] CSRF is enabled for unsafe browser requests per threat model; GET has no side effects.
- [ ] Login/logout forms, wizards, and uploads use CSRF tokens from the current context; tokens are never placed in URLs.
- [ ] CORS origins, methods, headers, and credentials use allowlists, and OPTIONS preflight is handled in the right place.
- [ ] Security headers are verified on real responses, including protected error, login, and static routes.
- [ ] CSP is designed and tested for the UI; `'unsafe-inline'` is not added carelessly to silence errors.
- [ ] HSTS, HTTPS, and forwarded headers are verified at the public origin behind the proxy.
- [ ] HTTP firewall is not relaxed merely to accept non-standard URLs without evaluating bypass risks.

### 17.2. Application Code and Data

- [ ] Every operation checks owner/tenant/resource state authorization without trusting `userId` or roles from the request body.
- [ ] Validation, output encoding, safe queries, and file content checks are placed at the right layers.
- [ ] Transactions, concurrency/versioning, and idempotency are designed for write operations.
- [ ] GET endpoints are read-only; post-POST redirects never auto-replay sensitive operations.
- [ ] Error handlers do not expose session IDs, CSRF tokens, stack traces, or unauthorized record details.
- [ ] Logs and audits retain only necessary data; secrets in query/header/body are redacted before storage.
- [ ] Uploads and downstream operations enforce size, time, CPU, memory, and disk quotas plus cleanup.

### 17.3. Servlet, Reactive, and Operations

- [ ] Do not copy `HttpSecurity`, Servlet `FilterRegistrationBean`, or `MultipartFilter` into WebFlux as if they apply identically.
- [ ] WebFlux services never perform uncontrolled blocking I/O on the event loop.
- [ ] Cookies, session TTL, login/logout, and multi-tab flows are tested in a production-like topology.
- [ ] Security tests verify **no side effects** when a request is rejected, not just HTTP status.
- [ ] Browser/E2E tests verify CORS, CSP, HSTS, cookies, and real proxy forwarding.
- [ ] Audit logs, metrics, and correlation IDs identify which layer rejected a request without logging secrets.

## 18. Practice Exercise: Auditing a "Spring Security Enabled" Feature

**Context:** A document management system uses cookie-session authentication. The development team configured Spring Security, login, CSRF, HSTS, and the `EDITOR` role. However, the application exposes three endpoints:

- `POST /documents/{id}/publish`: publish a document.
- `POST /documents/{id}/upload`: upload an attachment.
- `GET /documents/{id}/download`: return the file to the user.

An employee reports that changing `id` lets them access another user's documents; meanwhile, proxy logs contain full URLs and the server once ran out of temporary upload disk space.

Tasks:

1. **Map the trust boundaries:** browser → proxy → server → Spring Security → controller → service → storage. Note which layers have enough information to verify method, owner, file size, and file content.
2. **Audit filter coverage:** verify all three endpoints pass through the proper chain, and compare `permitAll()` against ignoring.
3. **Authorization:** create users `alice` and `bob` both with the EDITOR role. Demonstrate that both pass the route role check, yet neither may publish or download the other's documents. Fix this in the service/repository.
4. **CSRF:** test POST with a missing token, invalid token, and valid token; confirm only a valid token proceeds, yet a valid token **is not enough for owner permission**.
5. **Multipart:** inspect which component can create temporary files before CSRF runs. Configure size/parts/concurrency limits and cleanup; consider a CSRF header if JavaScript uploads are used.
6. **CORS:** allow only trusted frontends; test OPTIONS preflight and cookies cross-origin without using CORS as a substitute for CSRF.
7. **Headers:** verify actual `X-Content-Type-Options`, CSP, HSTS, framing, and caching headers; test the app behind an HTTPS reverse proxy.
8. **Firewall/input:** test unusual URL encodings and `../` filenames. Distinguish URL firewall rules from filename validation.
9. **Session:** log out in tab A, then submit an old form from tab B; ensure write commands are never auto-replayed and drafts are never restored under the wrong account.
10. **Idempotency:** simulate a lost response after publish/upload; verify duplicate transactions are not created on client retry.
11. **Reactive:** if the project uses WebFlux, convert controller/service to reactive APIs, use `SecurityWebFilterChain`, and verify the event loop is never blocked.
12. **Evidence:** submit a test matrix containing status, rejection point, before/after state, observed logs/headers, and which layer owns each rule.

**Passing criteria:** you clearly demonstrate that Spring Security enforces HTTP protections within its configured scope, while business code owns owner, resource, state, input, and transaction checks; and infrastructure owns TLS, ingress limits, proxies, logging, and operability.

## 19. Summary

Three core principles of **protection boundaries**:

1. **`SecurityFilterChain` is not the whole system.** It protects requests covered by its policy, not ignored URLs, non-HTTP background jobs, or raw data in storage.
2. **Security policy does not automatically know business policy.** CSRF, authentication, and role authorization may all succeed, yet ownership, tenancy, state, idempotency, transactions, and file checks must still be enforced by application code.
3. **HTTP protections must be verified from browser to infrastructure.** CSP, HSTS, CORS, firewall, and sessions operate under specific conditions; reverse proxies, TLS, cookies, body limits, log redaction, and end-to-end tests determine whether protection actually works in practice.

Never evaluate a feature merely by saying "Spring Security is enabled." List **each security decision**, assign **its owning component**, and write a test or operational proof for it.

## References

- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matchers, authorization, and request scope.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): token repository, request handler, unsafe methods, and login/logout.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS configuration and preflight.
- [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers, CSP, and HSTS.
- [Spring Security — HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): StrictHttpFirewall and request normalization.
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation, logout, and invalid session handling.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): method-level authorization and custom policies.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): SecurityWebFilterChain, authentication, and authorization.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CsrfWebFilter and WebSession.
- [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): headers for WebFlux.
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): csrf() and invalid tokens.
- [Spring Security — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): SecurityMockServerConfigurers.csrf().
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF threat model and browser requests.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): object-level access checks and principle of least privilege.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file validation, storage, limits, malware, and cleanup.
