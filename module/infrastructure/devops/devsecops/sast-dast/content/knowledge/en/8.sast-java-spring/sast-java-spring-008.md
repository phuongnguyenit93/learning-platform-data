# Auditing Spring Security Configuration and Filter Chain Coverage

A Java/Spring application can declare a `SecurityFilterChain`, require login, and even define a `hasRole("ADMIN")` rule, yet **still leave a critical endpoint exposed**. The flaw does not necessarily lie in an explicit `permitAll()` line: a request might match no filter chain at all, get intercepted first by a higher-precedence chain, take a different profile configuration, or check only "logged in" without verifying object-level permissions.

Within the **DEVSECOPS_SAST_DAST** module, this lesson in the **SAST Java and Spring** chapter guides you through **auditing Spring Security configuration and filter coverage** on Servlet applications: locating protection points in code, determining which filter chain handles which request, distinguishing SAST findings from runtime evidence, practicing multi-identity testing, and adding regression checks into CI/CD using Semgrep, CodeQL, Spring Security Test, and DAST tools like OWASP ZAP.

> **Version scope:** Examples follow the modern Spring Security `SecurityFilterChain`/`HttpSecurity` configuration model (such as 6.x–7.x lines), **for Servlet/Spring MVC applications**, not WebFlux `SecurityWebFilterChain`. APIs and matchers can vary across versions; cross-check against your active Spring Boot/Spring Security version and verify runtime behavior.

## 1. Where Does Spring Security Intercept Requests?

In a Servlet application, requests pass through the Servlet container's filters. Spring Security typically integrates via `DelegatingFilterProxy` into `FilterChainProxy`, which then selects a matching `SecurityFilterChain`.

```mermaid
flowchart TD
    A["HTTP request\nBrowser / API client"] --> B["Servlet container\nfilter chain"]
    B --> C["DelegatingFilterProxy\nspringSecurityFilterChain"]
    C --> D["FilterChainProxy\nmatches SecurityFilterChains"]
    D --> E{"Matching chain found?"}
    E -->|"Yes"| F["Select first matching chain\nrun that chain's security filters"]
    E -->|"No"| G["Request is not protected\nby Spring Security"]
    F --> H["Authentication / authorization / other filters"]
    H --> I["Controller → Service → Repository"]
    G --> I
```

Key points to read accurately:

1. **`FilterChainProxy` selects the first filter chain matching the request** in configured order. It does not combine security filters across multiple matching chains.
2. Each `SecurityFilterChain` has a **chain-level** matcher alongside its own filter list.
3. Inside the selected chain, filters handle distinct duties: identity/authentication, CSRF, CORS, exception handling, authorization, sessions, and enabled controls.
4. If **no chain matches**, the request is **not protected by Spring Security**. This does not prove the endpoint has zero protection elsewhere, yet it is a gap requiring serious inspection.
5. `permitAll()` differs from **bypassing Spring Security altogether**: a public request granted `permitAll()` inside a chain still passes through that chain and its active filters; a request matched by `ignoring()` or matching no chain crosses a different boundary.

**SAST implication:** finding a `@Bean SecurityFilterChain` only proves configuration exists in source. To evaluate endpoint protection, determine **which chain is actually selected** after factoring in `@Order`, `securityMatcher`, profiles, routes, and runtime conditions.

### 1.1. Components That Must Not Be Conflated

| Component | Role | Common Misconception |
|---|---|---|
| `DelegatingFilterProxy` | Bridges container filter to the Spring Security bean | Assuming a SecurityConfig bean guarantees every request enters the proxy |
| `FilterChainProxy` | Matches and selects one `SecurityFilterChain` | Assuming requests matching multiple chains run through all of them |
| `SecurityFilterChain` | Filter set applied to requests matching the chain's matcher | Assuming a rule inside one chain applies globally to all URLs |
| `securityMatcher(...)` | Scopes **which requests enter this chain** | Mistaking it for an authorization rule like `requestMatchers` |
| `requestMatchers(...)` inside `authorizeHttpRequests` | Assigns authorization rules **within the selected chain** | Expecting it to protect URLs outside the chain's `securityMatcher` |
| `anyRequest()` | Matches remaining requests **within the same chain** | Assuming it catches every app request despite a scoped chain |
| `@PreAuthorize` / method security | Checks permissions at method boundaries when enabled and intercepted | Assuming an annotation's presence always executes on every call |

## 2. Distinguishing `securityMatcher` from `requestMatchers`

This is the single most common source of misalignment in multi-chain configurations.

- **`http.securityMatcher("/api/**")`:** declares that **this filter chain** only accepts requests matching `/api/**`.
- **`authorizeHttpRequests(auth -> auth.requestMatchers("/api/admin/**").hasRole("ADMIN"))`:** sets the authorization policy for matching requests **once they enter this chain**.
- **`auth.anyRequest().authenticated()`:** applies to remaining requests **inside the chain**, and cannot rescue URLs outside the chain's scope.

Example:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

Assume this configuration is the **only chain** present:

| Request | Matches `/api/**` chain? | Authorization in Chain | Notes |
|---|---|---|---|
| `GET /api/orders` | Yes | `authenticated()` | Requires login, yet lacks per-order permission checks |
| `GET /api/admin/reports` | Yes | `hasRole("ADMIN")` | Admin role is checked |
| `GET /actuator/health` | No | Not applied | Not protected by this chain |
| `GET /internal/export` | No | Not applied | May fall completely outside Spring Security scope |
| `POST /api/admin/users` | Yes | `hasRole("ADMIN")` | Also verify CSRF if cookie/session-based, plus other constraints |

**Table is illustrative:** real applications may have additional filter chains from other configs, Spring Boot auto-configuration, a separate management port, proxy/gateway rules, or method-layer guards. Always check the **actual bean set and routes in deployment**, never concluding from a single file.

### 2.1. The Effect of `anyRequest()` Depends on Chain Scope

If you add:

```java
.authorizeHttpRequests(auth -> auth
    .anyRequest().denyAll()
)
```

inside a chain configured with `securityMatcher("/api/**")`, `denyAll()` **does not block `/internal/export`**, because that URL never enters the chain. A frequent mistake is seeing `anyRequest().denyAll()` and assuming every endpoint is denied by default.

### 2.2. Even Public Routes Should Belong to an Intentional Filter Chain

`/api/public/info` may allow anonymous access, yet **allowing** is not **omitting from filter chains**. A sound design places `permitAll()` on the public path inside the right chain, keeping relevant filters and security headers active per policy.

During review, ask: "Is this route public **by design**, or public **because no chain matches it**?"

## 3. Multiple `SecurityFilterChain` Beans, `@Order`, and First-Match Semantics

Systems often separate token APIs, session-based web UIs, actuators, and admin paths. When multiple chains exist, order determines which chain gets selected first.

```java
@Configuration
@EnableWebSecurity
class ExampleSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }

    // Final chain without securityMatcher restriction: catches remaining requests.
    // Intentionally demonstrates "deny by default" for non-API routes.
    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

**This sample illustrates chain selection, not a complete production configuration.** Applications with login UIs, actuators, CORS, CSRF, OAuth2 callbacks, logout, or static assets need tailored policies per route. Blindly copying this snippet can break legitimate features; verify against your framework version and architecture.

Simulation table:

| Request | First Matching Chain | Applied Rule | Expectation Under Sample Config |
|---|---|---|---|
| `GET /api/public/info` | `apiChain` | `permitAll` | Anonymous access permitted if handler exists |
| `GET /api/orders` | `apiChain` | `authenticated` | Requires authentication |
| `GET /api/admin/reports` | `apiChain` | `hasRole("ADMIN")` | Restricted to matching authority |
| `GET /internal/export` | `fallbackChain` | `denyAll` | Rejected at request layer |
| `GET /actuator/health` | `fallbackChain` | `denyAll` | Blocked unless covered by dedicated valid rule/chain |

### 3.1. High-Priority Chains Can Swallow Specific Chains

Error-prone configuration:

```java
@Bean
@Order(1)
SecurityFilterChain general(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().permitAll()
        );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain admin(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/admin/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN")
        );
    return http.build();
}
```

Because `/**` at `@Order(1)` **matches first**, `/admin/reports` never reaches the admin chain. The `@Order(2)` admin rule may **never execute** for requests captured by the broad chain.

Principled remediation:

- Place narrow/specific chains at higher priority and catch-all/broad chains last.
- Avoid overly broad public matchers when the application has protected endpoints.
- Test key routes with multiple identities to verify the expected chain and rules fire.

### 3.2. Rule Order **Inside a Chain** Also Matters

Even when the right chain is chosen, authorization matcher ordering can grant excessive access:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

In this layout, `/api/admin/**` matches `/api/**` first; the later admin rule fails to protect that URL group as intended. Place **more specific** rules first, followed by broader rules.

**Summary of two independent ordering levels:**

1. **Order of `SecurityFilterChain` beans:** the first matching chain is selected.
2. **Order of `requestMatchers` inside a chain:** the first matching authorization rule determines the decision under standard `authorizeHttpRequests` configuration.

## 4. Auditing Which Paths Are Actually Protected

A useful audit builds a **mapping table from actual routes to selected chains and permission requirements**.

### 4.1. Enumerating All Entry Points

Route sources may include:

- `@RestController`, `@Controller`, `@RequestMapping`, `@GetMapping`, `@PostMapping`.
- `RouterFunction`, functional endpoints, and framework/generator-produced handlers.
- Actuator/management endpoints, plus login/logout/OAuth2 callback paths provided by filters.
- Other servlets, custom filters, resource handlers, and WebSocket handshakes if present.
- Proxy/ingress URL rewrites or context-path/servlet-path changes.

For instance, `@RequestMapping("/api/orders")` on a controller combined with `@GetMapping("/{id}")` forms a route per Spring MVC mapping rules. During SAST review, cross-reference runtime routes against configured matchers; **never grep for a single string `"/api/orders/{id}"` and conclude all variants are protected**.

### 4.2. Building a Coverage Matrix

| Route and Method | Mapping Source | Expected Chain | Expected Authorization Rule | Additional Verification |
|---|---|---|---|---|
| `GET /api/public/info` | Public controller | API | `permitAll` | No sensitive data exposed |
| `GET /api/orders/{id}` | OrdersController | API | Authenticated + order permission | Owner/tenant authorization |
| `POST /api/orders` | OrdersController | API | Order-creation role | CSRF if cookie-based, validation |
| `DELETE /api/orders/{id}` | OrdersController | API | Admin or delete permission | Check whether data mutates on rejection |
| `GET /api/admin/reports` | AdminController | API | `ROLE_ADMIN` or matching authority | JWT authority mapping |
| `GET /internal/export` | InternalController | Fallback or dedicated chain | Deny public; service auth if needed | Internal network access is not automatic authorization |
| `GET /actuator/health` | Management endpoint | Per actual architecture | Minimal public info or admin policy | Different management port/base path |

**Requests differ simultaneously by path, method, headers, dispatcher type, or context.** Protecting `POST /api/admin/**` while forgetting `GET /api/admin/**` can still expose reports. Record explicit HTTP methods in the matrix, not just URLs.

### 4.3. Matcher Semantics Depend on Environment

- `requestMatchers(String...)` selects matcher types depending on Spring MVC/Servlet configuration and Spring Security version.
- Differences between `/api/**` and `/api/admin/**`, trailing slashes, path parameters, URL encoding, context paths, or proxy rewrites can alter outcomes.
- Spring Security uses components like `HttpFirewall` to normalize and reject malformed requests; do not mimic its behavior with naive string comparisons.
- Routes exposed on a separate management port or servlet may traverse an entirely different security pipeline.

Thus, **SAST inspecting matchers flags potential misconfigurations**, whereas integration tests/runtime tracing confirm which matcher applies to real URLs/methods.

## 5. Configuration Patterns Prone to Vulnerabilities

### 5.1. Declaring Only an Admin Chain

```java
@Bean
SecurityFilterChain adminOnly(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/admin/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().hasRole("ADMIN"));
    return http.build();
}
```

Without a fallback chain covering other routes, `/api/orders` may **bypass Spring Security altogether**. Spotting `hasRole("ADMIN")` is insufficient to assess the whole app.

### 5.2. Overly Broad `permitAll`

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .anyRequest().authenticated()
)
```

This is a triage signal. If the API serves private data, the rule can expose every endpoint. Still, **not every `permitAll` is a bug**: registration, health checks, or public info endpoints may intentionally permit access within clear bounds.

### 5.3. `web.ignoring()` Is Not `permitAll()`

Servlet configuration example:

```java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring().requestMatchers("/assets/**");
}
```

Web-level ignoring causes requests to **bypass the Spring Security filter chain**. For genuinely public static assets that may be intentional, yet **never ignore** `/api/**` or sensitive endpoints just to silence alerts or dodge auth failures.

For public paths that should still receive relevant filters and security headers, prefer `permitAll` inside a filter chain, per Spring Security authorization guidance.

### 5.4. `authenticated()` Does Not Replace Business Authorization

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/orders/**").authenticated()
)
```

This rule only verifies the caller is authenticated. It **does not check** whether order `ord-b-201` belongs to user Alpha's tenant. BOLA/IDOR must be prevented by **object-level authorization** in services/repositories, method security, or a well-designed policy layer.

### 5.5. `hasRole` vs. `hasAuthority` Semantics Differ

Commonly, `hasRole("ADMIN")` checks for a role-prefixed authority such as `ROLE_ADMIN`, whereas `hasAuthority("SCOPE_reports.read")` checks the exact authority string. Exact behavior depends on the app's mapping and authority conventions.

If a JWT carries `scope=reports.read` while the API expects `hasRole("ADMIN")`, inspect how the converter maps authorities. A SAST rule spotting `hasRole` cannot confirm authorities are mapped correctly. Conversely, decoding a JWT payload and trusting a role claim without verifying signature/issuer/audience is insecure.

## 6. Custom Filters: When Do They Run and When Are They Skipped?

Custom filters are prime spots for **protection gaps** because developers control registration, ordering, and skip conditions.

Common APIs:

- `http.addFilterBefore(filter, SomeFilter.class)`.
- `http.addFilterAfter(filter, SomeFilter.class)`.
- `http.addFilterAt(filter, SomeFilter.class)`.
- `OncePerRequestFilter#doFilterInternal` and `shouldNotFilter`.
- Spring Boot `FilterRegistrationBean`.

### 6.1. Determining Custom Filter Order

A custom filter extracting tenant context from a request and checking membership may need to run **after identity is authenticated** and **before authorization decisions occur**. There is no single universal slot: placement depends on the filter's responsibility (authentication, logging, tenant context, authorization).

Illustrative registration:

```java
@Bean
SecurityFilterChain apiChain(HttpSecurity http, TenantContextFilter tenantFilter)
        throws Exception {

    http
        .securityMatcher("/api/**")
        .addFilterAfter(tenantFilter, AnonymousAuthenticationFilter.class)
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        );

    return http.build();
}
```

**This snippet only illustrates placement APIs**; it does not guarantee an authorization filter behaves accurately. Verify the filter derives identity from an authenticated source, checks tenant membership against resources, never trusts raw client headers blindly, and never accidentally skips routes.

### 6.2. Filter Beans Can Execute Twice

If a custom `Filter` is both a Spring bean (such as `@Component`) and inserted into `SecurityFilterChain` via `addFilterBefore/After`, Spring Boot may **auto-register it with the Servlet container** while Spring Security also invokes it inside the chain. This risks **double execution or broken ordering**.

If a custom filter must be a bean for dependency injection, a common pattern is **disabling container auto-registration** so it runs solely inside the Spring Security chain:

```java
@Bean
FilterRegistrationBean<TenantContextFilter> tenantFilterRegistration(
        TenantContextFilter filter) {
    FilterRegistrationBean<TenantContextFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

Calling `setEnabled(false)` here prevents **direct container registration**, without disabling the filter when properly inserted into a Spring Security chain. Re-verify at runtime, as filter/dispatcher settings and Spring Boot versions affect outcomes.

### 6.3. `shouldNotFilter` Must Be Audited Like Policy

```java
@Override
protected boolean shouldNotFilter(HttpServletRequest request) {
    return request.getRequestURI().startsWith("/api/public/");
}
```

This example illustrates a skip condition. When auditing:

1. Does `/api/public/**` truly serve only public data?
2. Does `getRequestURI()` include a context path, proxy prefix, or differ from `getServletPath()`?
3. Could `/api/public/private-export` unexpectedly get skipped?
4. If the filter only sets tenant context, can skipped endpoints still access private data?
5. Are there boundary tests near the prefix, across HTTP methods, and across deployment profiles?

Avoid skipping filters using broad prefix matches based solely on path names. Furthermore, with `OncePerRequestFilter`, understand `ASYNC` and `ERROR` dispatcher semantics and container settings; **"once per request" does not guarantee a filter runs exactly once across all dispatchers in every situation**.

### 6.4. Homegrown JWT Filters Do Not Automatically Create Safe Auth

Code reading `Authorization: Bearer ...` and populating `SecurityContext` does not prove security. Verify signature checking, issuer, audience, expiration, allowed algorithms, and authority mapping. For OAuth2 resource servers, prefer framework-supported, properly configured mechanisms over hand-rolled parsers/validators.

## 7. Method Security and Non-URL Protection Boundaries

Authorization decisions often sit on service methods rather than only in filter chains. Example:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration { }

@Service
class OrderService {

    @PreAuthorize("@orderAuth.canRead(authentication, #orderId)")
    public OrderDto getOrder(String orderId) {
        return loadOrderForAuthorizedCaller(orderId);
    }
}
```

`@EnableMethodSecurity` activates method-level authorization with the right setup. `@orderAuth.canRead(...)` is **policy the application must implement accurately**, such as checking user tenant/ownership for the requested order. Parameter-name references like `#orderId` require appropriate compiler/metadata settings for the Java and Spring Security versions in use.

### 7.1. Items to Verify

| Question | Risk If Omitted |
|---|---|
| Is method security enabled with the proper configuration? | Annotations appear in source without an active enforcing interceptor |
| Do calls pass through Spring-managed AOP proxies? | Self-invocation within the same bean can bypass interception |
| Does the policy check the **real object** and owner/tenant? | Logged-in users read other users'/tenants' data |
| Do other endpoints call the repository directly? | Bypasses the protected service method |
| Are annotations placed on the actually invoked class/method? | Illusion of protection while dispatch hits another implementation |
| Where do roles/authorities in Authentication originate? | Relying on client-controlled claims or wrong permission mapping |

**Challenge for SAST:** an analyzer inspecting only controllers may flag missing authorization despite valid `@PreAuthorize` on the service; that is a **false positive candidate**, not a final verdict. Conversely, seeing an annotation and closing the alert without checking `@EnableMethodSecurity` or proxy/self-invocation risks a **false negative**.

### 7.2. "The Filter Blocks Unauthenticated Requests" Does Not Replace Object-Level Authorization

Suppose `GET /api/orders/{id}` requires `authenticated()` in the filter chain. Both A and B authenticate validly. If the service merely runs:

```java
return repository.findById(id).orElseThrow();
```

there is **no visible check** whether the order belongs to A or B. Depending on repositories and other policies, this may be BOLA/IDOR. Enforce permissions at object-access points—such as querying with tenant/owner filters tied to authenticated identity, or a consistently invoked policy engine. **Never treat random IDs/UUIDs as authorization.**

## 8. CSRF, CORS, Login, Exceptions, and Dispatchers: Avoid Oversimplified Conclusions

Auditing filter chain scope extends beyond authentication/authorization. Other controls carry distinct policies:

### 8.1. `csrf().disable()` Must Be Interpreted by Application Type

CSRF is a risk when browsers automatically attach credentials (typically session cookies) to unintended requests. In Spring Security, CSRF protection is generally enabled by default in suitable configurations; **disabling CSRF globally on a cookie/session app just because a client saw HTTP 403 is risky**.

Conversely, an API accepting only bearer tokens in `Authorization` headers, without browser auto-credentials or cookie auth, has a different CSRF threat model. Evaluate based on actual authentication mechanisms and endpoints rather than assuming "REST = safe to disable CSRF."

A SAST rule spotting `csrf(csrf -> csrf.disable())` should emit a **review alert**, never assert every occurrence is exploitable.

### 8.2. CORS Preflights Must Be Handled Properly

`OPTIONS` preflight requests typically omit authentication cookies. If CORS paths are rejected early because authentication runs before CORS handling, browsers cannot call the API even for valid users.

Check whether Spring Security/the app configures `CorsConfigurationSource` or equivalent; whether origin, method, and header policies are tightly scoped; and whether preflight and actual requests behave consistently. CORS is a browser mechanism and **does not replace server-side authorization**; backends must never rely on "browsers will block cross-origin requests" to guard data.

### 8.3. Filter-Provided Endpoints Also Follow Chain Scope

Features like form login, OAuth2 login callbacks, or logout may be served by filters inside `SecurityFilterChain`. If a chain matches only `/secured/**` while the login endpoint is `/login` outside its scope, login handling may fail to exist as expected. When writing narrow chains, check **both business endpoints and filter-provided endpoints**.

### 8.4. `DispatcherType` and Unexpected Errors

An initial request can trigger secondary dispatches such as `FORWARD`, `ERROR`, or `ASYNC`. Broadly applying `permitAll` to those dispatchers might be intentional for rendering error pages, yet you must ensure it creates no bypass to protected resources. For custom filters, check actual dispatcher mappings and whether filters skip `ASYNC`/`ERROR`.

**Never invent bypass theories solely from a dispatcher's name:** validate routes, policies, requests, and concrete evidence. Similarly, distinguish HTTP 401/403 caused by CSRF, CORS, or missing permissions before logging a finding.

## 9. SAST Methodology for Auditing Spring Security Configuration

SAST excels at finding **where policies are declared** and **misconfiguration-prone patterns**, while concluding which routes are truly protected requires combining runtime configs and tests.

### 9.1. Building a Code Reading Map

1. Enumerate all `SecurityFilterChain` beans, `WebSecurityCustomizer`, filter beans, `FilterRegistrationBean`, and security configurations.
2. Locate `@Order`, `securityMatcher`, `requestMatchers`, `anyRequest`, `permitAll`, `denyAll`, `hasRole`, `hasAuthority`, `authenticated`.
3. Inspect `@Profile`, `@ConditionalOn...`, properties, and environment-specific beans.
4. Inspect filter registrations, `addFilterBefore/After/At`, `shouldNotFilter`, dispatcher types, and CORS/CSRF.
5. Locate `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, custom permission evaluators, and relevant controllers/services/repositories.
6. Cross-reference routes across `@RequestMapping`, functional handlers, generated controllers, actuators, and filter-served endpoints.
7. Confirm code/scanners cover **all necessary sources, configs, and generated routes**.

### 9.2. Sample Semgrep Rule Highlighting Configs to Inspect

Illustrative Java rule:

```yaml
rules:
  - id: spring-review-anyrequest-permitall
    languages: [java]
    severity: WARNING
    message: "Review anyRequest().permitAll(): is this chain sensitive?"
    pattern: $AUTH.anyRequest().permitAll()
```

This rule acts as a **pattern audit**: it flags `anyRequest().permitAll()` for review without **proving** the app exposes all endpoints or guaranteeing every API style matches. Always inspect the enclosing `SecurityFilterChain`, matchers, rule order, and actual policy. A public-only chain with `permitAll` may be valid; a high-priority chain matching `/**` ahead of an admin chain creates severe risk.

A companion rule can search for `web.ignoring().requestMatchers(...)` to examine paths excluded from Spring Security. However, if tooling struggles with lambda/method-reference syntax, pure pattern matching will miss cases. Test rules against representative Java code, checking false positives/negatives against your active Semgrep version.

### 9.3. CodeQL and Interprocedural Structural Analysis

CodeQL supports querying Java ASTs, calls, annotations, and data flow. For Spring Security, advanced analysis questions include:

- Does any `SecurityFilterChain` restrict `securityMatcher` without a fallback chain?
- Does a high-priority chain match more broadly than an admin chain?
- Does a `permitAll` rule precede a tighter authorization rule inside the same chain?
- Does a custom filter read tenant from a request without checking membership?
- Do sensitive data endpoints check only `authenticated()` with no object-level authorization visible in the call graph?

These are **query/review ideas**, not a claim that CodeQL ships out-of-the-box queries solving all of them. Modeling matchers, profiles, bean wiring, dynamic dispatch, and business policies accurately is hard; use queries to **prioritize audits** and document model limits.

### 9.4. SAST Conclusions Lacking Sufficient Basis

| Signal in Code | Cannot Conclude Automatically | What Must Be Added |
|---|---|---|
| `@Bean SecurityFilterChain` exists | All endpoints are protected by Spring Security | Chain/route map and runtime profiles |
| `hasRole("ADMIN")` exists | Admin endpoints are properly locked down | Matchers/ordering and authority mapping |
| `permitAll` exists | A vulnerability definitely exists | Confirm intentionally public route, chain, and data sensitivity |
| `@PreAuthorize` exists | Every unauthorized call is blocked | Verify method security enabled, proxy interception, and policy |
| `csrf().disable()` exists | Exploitable CSRF definitely exists | Cookie/session/bearer model, endpoints, and threat model |
| Custom JWT filter exists | Tokens are validly verified/authorized | Token validation, filter order, scopes, authority mapping |
| No `securityMatcher` found | Protection is missing | Default matchers, auto-config, active runtime chains |
| Zero findings | Spring Security is right on every route | Verify scanner scope, test routes/roles, and runtime |

## 10. Runtime Testing to Verify Filter Chain Coverage

SAST describes **configuration that could compile/run**. Proving policy on a specific build requires **testing by route, HTTP method, and identity**. Testing layers complement each other:

- **Unit tests:** pure Java policies or service authorization, isolating inputs and expectations.
- **Spring Security Test / MockMvc:** sends requests into the app's filter chain within a test context, using properly configured simulated users/JWTs.
- **Integration tests:** full Spring context, test database, suitable test IdP/tokens, staging-like configs/profiles.
- **DAST (OWASP ZAP/API tests):** targets running staging apps, observing real responses across authorized roles/resources.

### 10.1. Positive and Negative Matrix

Suppose the API exposes `/api/public/info`, `/api/orders/{id}`, and `/api/admin/reports`:

| Case | Route | Identity | Expectation | What It Proves |
|---|---|---|---|---|
| SEC-01 | `GET /api/public/info` | Anonymous | Allowed | Public route matches policy |
| SEC-02 | `GET /api/orders/ord-a-101` | Anonymous | Blocked | Endpoint does not bypass auth |
| SEC-03 | `GET /api/orders/ord-a-101` | Authorized User Alpha | Allowed | Valid positive control |
| SEC-04 | `GET /api/orders/ord-b-201` | User Alpha lacking Beta access | Blocked, no Beta data leaked | Object/tenant-level authorization |
| SEC-05 | `GET /api/admin/reports` | Regular user | Blocked | Admin role/authority enforced |
| SEC-06 | `GET /api/admin/reports` | Valid Admin | Allowed per policy | Authorized user not blocked |
| SEC-07 | `GET /internal/export` | Anonymous | Blocked | Fallback/dedicated chain active |
| SEC-08 | `POST /api/orders` | Session user missing CSRF token | Blocked if CSRF applies | CSRF enforced per model |
| SEC-09 | CORS preflight `OPTIONS /api/orders` | Allowed browser origin | Handled per CORS policy | Preflight not mistakenly blocked |
| SEC-10 | `DELETE /api/orders/ord-a-101` | Viewer Alpha | Blocked with no side effects | Authorization enforced per HTTP method |

**Note:** HTTP 401/403/404 may differ depending on entry points, access-denied handlers, and resource-hiding policies. The core criterion is that **unauthorized requests receive no protected data and cause no unauthorized changes**. Tests must also verify authorized operations succeed; if every request returns 401 due to an expired token, the suite proves little.

### 10.2. Spring Security Test Example with MockMvc

Illustrative test for a JWT resource server API, assuming Spring Security Test dependencies are present (imports and fixtures omitted):

```java
@SpringBootTest
@AutoConfigureMockMvc
class RouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotAccessOrders() throws Exception {
        mvc.perform(get("/api/orders/ord-a-101"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void ordinaryUserCannotAccessAdmin() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
            .andExpect(status().isForbidden());
    }
}
```

This example **depends on application setup**: `401`/`403` only match when chains/entry points are designed that way and endpoints exist. `jwt()` in Spring Security Test injects a **mocked** authentication with declared authorities; **it does not verify real JWT signatures, issuer/audience, or IdP behavior**. Add integration/DAST tests with real tokens from a test IdP when proving end-to-end authentication.

To test BOLA, seed orders for two tenants, create two differently authorized users, and invoke endpoints with **each tenant's actual identity**. Using `jwt()` with arbitrary admin roles does not prove tenant isolation.

### 10.3. Notes on Testing with CSRF

When using session/cookies and CSRF protection, valid state-changing requests in MockMvc usually require supplying a CSRF token via Spring Security Test utilities such as `with(csrf())`. Negative tests should omit or supply invalid tokens to confirm enforcement; **never fix tests by disabling CSRF globally**.

For pure bearer-token APIs, confirm no cookie/auto-credential path exists and configure tests accordingly. Mixing authentication models produces false positives in tests.

### 10.4. Tracing Filter Chains at Runtime

In an authorized test environment, temporarily enable Spring Security diagnostic logging at an appropriate level (such as setting `org.springframework.security` to `DEBUG` or `TRACE` per needs/version) to observe which filter chain gets selected and how security decisions fire.

Never leave sensitive debug logging enabled indefinitely in production; logs can record request details and identities. Redact tokens/cookies, limit retention, and run with dummy data. Match runtime diagnostics against the **exact build, profile, URL, and HTTP method** under review.

## 11. Tough Scenarios: When SAST and DAST Appear to Contradict

### Scenario A — SAST Sees `hasRole("ADMIN")`, Yet Regular Users Read Reports

**Possible causes:** the chain holding the admin rule was not selected, `@Order` allowed a broader chain to match first, `permitAll` preceded the admin rule, or the live admin route differs from the matcher pattern.

**Investigation:** capture regular-user and admin requests/responses on staging; verify endpoint, URL, method, and build; build a first-match chain table; check `hasRole` mapping and fallbacks; fix and rerun both static checks and API regressions.

### Scenario B — SAST Reports Missing Controller Authz, Yet Runtime Rejects Properly

**Possible causes:** a filter chain or service method security enforces access control that SAST did not model. **Receiving 403 on one test is insufficient to close the alert:** verify authorized users succeed, data stays unchanged, alternate routes/HTTP methods cannot bypass, and object permissions hold.

Conclusion may be `FALSE_POSITIVE` with complete evidence, or `INCONCLUSIVE` if scanner/test coverage has gaps.

### Scenario C — API Returns 403 on All POSTs After a Security Change

**Possible causes:** CSRF protection, CORS, expired sessions, or role issues rather than an "admin guard" bug. Check status codes, messages, flows, and credential types. For browser sessions, test valid CSRF tokens; for token APIs, inspect the threat model before changing configuration.

### Scenario D — Security Chain Looks Right in Code, Yet Staging Does Not Enforce It

**Possible causes:** `@Profile`, `@ConditionalOnProperty`, another activated bean, separate servlet/management paths, reverse-proxy rewrites differing from local paths, or deployed artifact from a different commit. Cross-check **live runtime config and network paths** before assessing.

### Scenario E — Custom Filter Does Not Appear to Run on Protected Endpoints

**Possible causes:** requests select a different chain without the filter, `shouldNotFilter` returns true, the filter registered under another dispatcher, or the bean ran outside the chain in the wrong order. Inspect container and chain wiring; use runtime logs/tests to see where it gets skipped.

## 12. Integrating Spring Security Reviews into CI/CD

A pipeline combining source analysis and behavioral testing should include:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["SAST Semgrep/CodeQL\nSecurityConfig, filters, controllers"]
    A --> C["Inspect build/profiles\nbean & route inventory"]
    B --> D["Triage suspicious configs"]
    C --> E["Integration tests\nchain, role, method, object"]
    D --> E
    E --> F["Deploy isolated staging"]
    F --> G["Multi-user DAST/API tests\nZAP + BOLA/IDOR scenarios"]
    G --> H["Verify route-chain-role matrix"]
    H --> I["Quality gate + evidence\nfix and retest"]
```

### 12.1. Artifacts to Retain

| Evidence Group | Content |
|---|---|
| **Source** | Commit, Spring Boot/Security versions, modules, config files, source and generated routes |
| **Chain inventory** | List of `SecurityFilterChain` beans, `@Order`, `securityMatcher`, custom filters, and fallbacks |
| **Authorization matrix** | Route + method + identity/role + tenant/object + expected outcome |
| **SAST** | Rule/query ID, file/line, alert rationale, triage, and tool versions |
| **Runtime** | Build/profile, redacted requests/responses, chain traces, pre/post data state |
| **Coverage** | Untested routes/roles/dispatchers and why |
| **Resolution** | Owner, fix, rerun results, and time-bound exceptions if needed |

### 12.2. Meaningful Quality Gates

Consider requiring:

1. Chains have clear scope; no sensitive route falls outside all chains when policy expects Spring Security protection.
2. No **untriaged** overly broad `permitAll` rules or sensitive `ignoring` patterns.
3. Positive and negative tests for admin, regular user, anonymous, and at least two tenants on customer-data APIs.
4. Contextual distinction between 401/403 from authentication, authorization, CSRF, and CORS.
5. Tests verifying **side effects** of updates/deletes, not merely HTTP status codes.
6. SAST actually scans configs, custom filters, controllers/services, and relevant dependencies; all scan/extraction errors are surfaced explicitly.
7. New high-severity alerts are verified or resolved per policy prior to release.

**Never treat a green job or "0 findings" as a guarantee every route is protected.** Similarly, a ZAP baseline scan does not verify authorization logic; multi-identity/resource scenarios must be designed by the team.

## 13. Practical Exercises

### Exercise 1 — Two Inverted Chains

Given:

```java
@Bean
@Order(1)
SecurityFilterChain publicChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/**")
        .authorizeHttpRequests(a -> a.anyRequest().permitAll());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/admin/**")
        .authorizeHttpRequests(a -> a.anyRequest().hasRole("ADMIN"));
    return http.build();
}
```

**Question:** Which chain does `GET /admin/users` enter? Is the admin rule applied?

**Guidance:** `publicChain` at `@Order(1)` matches `/**` first and gets selected, so `adminChain` is never selected for this request. Give the admin chain higher priority and add a safe fallback; run anonymous/user/admin tests to verify.

### Exercise 2 — Does `anyRequest().denyAll()` Protect the Whole App?

```java
@Bean
SecurityFilterChain api(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .authorizeHttpRequests(a -> a.anyRequest().denyAll());
    return http.build();
}
```

**Question:** Can we say `/internal/export` is blocked by Spring Security?

**Guidance:** Not from this snippet alone. `anyRequest` applies only inside the `/api/**` chain. If no other chain matches `/internal/export`, that path lacks Spring Security protection. Inspect all chains and runtime behavior; add a fallback or specific chain per policy.

### Exercise 3 — Distinguishing Authentication from BOLA

`GET /api/orders/{id}` is configured with `authenticated()`. User Alpha can read Alpha's orders and can also read Beta's orders.

**Question:** Since an authentication filter is present, why is there still a flaw?

**Guidance:** Authentication verifies identity; `authenticated()` does not verify order owner/tenant. Enforce object-level authorization in service/repository or policy layers and test two users/tenants with clear fixtures.

### Exercise 4 — Can a `csrf().disable()` Alert Be Closed?

An application has bearer-token APIs and a session-cookie web UI. SAST flags `csrf().disable()` inside an `/api/**` chain.

**Task:** Determine which routes the chain covers, credential types per route, whether APIs accept cookies or auto-credentials, and whether the UI uses a separate chain. Classify only afterward; never accept "it's REST" as sufficient justification to disable CSRF.

### Exercise 5 — Designing a Test Matrix

Build a table with at least eight cases covering `/api/public/info`, `/api/admin/reports`, `/api/orders/{id}`, and `/internal/export`, using anonymous, viewer, admin, and cross-tenant user identities. Record for each:

```text
Case ID | HTTP method + path | Identity | Tenant + resource
Expected chain | Expected authorization | Actual status/body
Side effect check | Build/profile | Evidence
```

Include a CORS preflight case and a session-based POST missing a CSRF token if the app uses session auth. Run both positive and negative cases; draw conclusions strictly for verified routes/methods/identities.

### Exercise 6 — Investigating a False Positive Candidate

Semgrep reports a controller missing `hasRole`, yet the service has `@PreAuthorize` and `@EnableMethodSecurity` is enabled.

**Question:** What evidence is needed to conclude false positive?

**Hint:** The method is invoked via a Spring-managed proxy, annotations take effect on the actual implementation, the policy checks both object and role, no bypass path exists, and authorization tests pass across two privilege levels and real data. If proof is incomplete, mark `INCONCLUSIVE`.

## 14. Checklist for Auditing Spring Security

- [ ] Confirmed Spring Boot/Spring Security versions, Servlet vs. WebFlux model, commit/build, and profiles.
- [ ] Located **every** `SecurityFilterChain`, `WebSecurityCustomizer`, and custom filter bean in source scope.
- [ ] Recorded `@Order` and `securityMatcher` per chain and confirmed first-match ordering.
- [ ] Ensured a fallback or equivalent design so sensitive routes do not fall outside expected protection.
- [ ] Distinguished `securityMatcher` from `requestMatchers` and `anyRequest` scope per chain.
- [ ] Inspected authorization rule order, especially `permitAll` preceding higher-privilege rules.
- [ ] Distinguished `ignoring()` from `permitAll()`, with clear rationale for any routes skipping Spring Security.
- [ ] Cross-checked routes + HTTP methods, context paths, management endpoints, and proxy rewrites.
- [ ] Inspected roles/authorities, token verification sources, JWT validation, and authority mapping.
- [ ] Confirmed method security is enabled, proxies/interceptors execute, and no bypass calls exist.
- [ ] Confirmed object/tenant-level authorization exists beyond `authenticated()`.
- [ ] Inspected custom filter registration, execution order, `shouldNotFilter`, and dispatcher mappings.
- [ ] Checked for double execution caused by both container registration and Spring Security chain inclusion.
- [ ] Assessed CSRF by credential type, CORS preflight handling, and filter-provided endpoints.
- [ ] Used SAST to pinpoint risky configs while **never concluding** a vulnerability solely from a pattern match.
- [ ] Prepared Spring Security Test/MockMvc and DAST/API tests covering anonymous, user, admin, and multi-tenant cases.
- [ ] Verified both responses and side effects, including positive cases to detect configurations rejecting all requests.
- [ ] Stored configurations, route-chain-role matrices, scan results, tests, and triage tied to the exact build.
- [ ] Separated false positives, true positives, inconclusive results, and coverage gaps; never equated `0 alerts` with absolute safety.

**Conclusion:** In Spring Security, having filters matters less than **which filter chain handles a specific request, which authorization rules take effect inside that chain, and whether business controls execute properly**. Effective audits inspect `FilterChainProxy`, `securityMatcher`, `requestMatchers`, `@Order`, custom filters, and method authorization **against a single route–role–resource map**. SAST tools like Semgrep/CodeQL locate suspicious settings; Spring Security Test and staging DAST/API tests supply runtime proof. Combining both with scope checks and CI/CD regressions reduces missed flaws and false alerts alike.

## Official References

- [Spring Security – Java Configuration and Multiple SecurityFilterChains](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html).
- [Spring Security – Servlet Architecture, FilterChainProxy, and Custom Filters](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security – Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).
- [Spring Security – CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) and [CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html).
- [Spring Security – Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html).
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/).
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/), and [ZAP Documentation](https://www.zaproxy.org/docs/).
