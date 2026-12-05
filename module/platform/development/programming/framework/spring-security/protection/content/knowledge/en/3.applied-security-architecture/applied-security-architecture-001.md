# SecurityFilterChain and Servlet Request Flow

> **Chapter:** Applied Security Architecture  
> **Scope:** Spring Security HTTP Protection on the Servlet stack. This lesson explains how Spring Security receives, routes, authenticates, authorizes, and protects an HTTP request, thereby identifying where CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session fit. Key differences from Reactive are highlighted to avoid applying the wrong API.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Diagram and explain the path of an HTTP request from the Servlet container to `DispatcherServlet`, passing through `DelegatingFilterProxy`, `FilterChainProxy`, and the security filters.
2. Distinguish between a **Servlet Filter**, **`SecurityFilterChain`**, **authorization rules**, and a **controller interceptor**; explain why the same request can pass through multiple filters of different types yet select only a single `SecurityFilterChain`.
3. Configure multiple `SecurityFilterChain` beans for APIs and web applications, and predict which chain is selected when `RequestMatcher` patterns overlap.
4. Identify which filter or component handles CORS, CSRF, security headers, authentication, authorization, session, and the HTTP firewall.
5. Explain `200/204`, `302`, `400`, `401`, and `403` outcomes based on the processing flow rather than guessing solely from the status code.
6. Write tests to verify HTTP protection scenarios and use filter chain logs to diagnose issues.

## 2. Three Layers to Distinguish

A Spring MVC application running on the Servlet stack has several concepts that are easily confused.

| Component | Where is it created/registered? | Responsibility |
|---|---|---|
| **Servlet `Filter`** | Managed by the Servlet container (Tomcat, Jetty, Undertow...) as part of the filter chain. | Wraps the request/response; can short-circuit the request, forward it, or call `FilterChain.doFilter(...)`. |
| **`DelegatingFilterProxy`** | Registered with the Servlet container; delegates to a Spring bean. | Bridges the Servlet container lifecycle with the Spring application context; typically looks up the bean named `springSecurityFilterChain`. |
| **`FilterChainProxy`** | Provided by Spring Security under the bean name `springSecurityFilterChain`. | Applies the HTTP firewall, selects **one** first matching `SecurityFilterChain` for the request, and invokes the security filters in that chain. |
| **`SecurityFilterChain`** | A Spring bean configured via `HttpSecurity.build()`. | Holds the request-matching condition and the list of security filters for a group of requests. It is not itself a Servlet filter registered directly with the container. |
| **`authorizeHttpRequests` rules** | Configured inside a `SecurityFilterChain`. | Determines which resources are `permitAll`, require `authenticated`, or require an authority/role. It does not select a chain. |
| **Spring MVC `HandlerInterceptor`** | Invoked by Spring MVC after the request reaches `DispatcherServlet`. | Wraps the MVC handler; cannot replace the HTTP protection layer that runs before MVC. |

High-level flow (simplified diagram; actual filter order depends on configuration and version):

```mermaid
flowchart TD
    A["HTTP request"] --> B["Servlet container: filter chain"]
    B --> C["DelegatingFilterProxy"]
    C --> D["FilterChainProxy / springSecurityFilterChain"]
    D --> E{"Accepted by HttpFirewall?"}
    E -- "No" --> X["RequestRejectedHandler / typically 400"]
    E -- "Yes" --> F{"Which SecurityFilterChain matches first?"}
    F -- "No chain" --> G["Continues through Servlet chain without application Spring Security layer"]
    F -- "Chain found" --> H["Security filters in order"]
    H --> I{"Allowed to proceed?"}
    I -- "No" --> J["Preflight response / 401 / 403 / redirect..."]
    I -- "Yes" --> K["Remaining servlet filters"]
    G --> K
    K --> L["DispatcherServlet → Controller"]
    L --> M["Response unwinds back through filters"]
    J --> M
```

**Core principle:** `FilterChainProxy` evaluates each `SecurityFilterChain` in priority order and selects the **first chain** where `matches(request) = true`. It does not merge filters from two chains that both match the same request. Within the selected chain, filters are invoked in their configured order; each filter may continue the chain or terminate the request early.

## 3. How a Request Travels Through Spring Security

Suppose a browser sends:

```http
POST /profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

displayName=Lan&_csrf=...
```

### Stage 1 — Servlet Container and `DelegatingFilterProxy`

The Servlet container receives the request, builds the Servlet filter chain according to registrations and dispatcher types, and invokes each filter. In a Spring Boot application using Spring Security, framework integration typically registers a `DelegatingFilterProxy` pointing to the Spring bean `springSecurityFilterChain`. That target bean is `FilterChainProxy`.

This explains two practical behaviors:

- Other Servlet filters (logging, tracing, compression...) can run **before or after** the proxy depending on registration order.
- A custom filter that is both auto-registered as a Servlet `Filter` bean and added via `http.addFilterBefore/After(...)` risks running **twice**. You must actively control registration if you only want it to run inside Spring Security.

### Stage 2 — HTTP Firewall Inspects the Request

`FilterChainProxy` uses an `HttpFirewall` to produce a validated request/response wrapper. The default configuration typically uses `StrictHttpFirewall`: it blocks many abnormal or dangerous URL patterns, such as unnormalized paths, certain encoded characters, control characters, or semicolons in paths depending on the rules.

When a request is rejected here, it may **never reach CSRF, authentication, authorization, or the controller**. `RequestRejectedException` is handled by `RequestRejectedHandler` (by default typically returning HTTP 400 in modern configurations; application configuration can alter this outcome). Seeing 400 in the browser does not mean the controller received the request.

### Stage 3 — Selecting a `SecurityFilterChain`

Each chain has a **chain-level** matcher. For example, an API chain has `securityMatcher("/api/**")`, and a fallback web chain applies to all other paths. `FilterChainProxy` takes only the first matching chain.

This distinction is especially important:

- `http.securityMatcher("/api/**")` decides **whether the request enters the API chain**.
- `authorizeHttpRequests(a -> a.requestMatchers("/api/public/**").permitAll())` only decides **authorization inside the already-selected chain**.
- `permitAll()` **does not bypass** the firewall, CORS, CSRF, security header filters, or the other security filters in the chain.
- If **no chain matches**, Spring Security does not protect that request through `FilterChainProxy`. A fallback chain helps reduce this mistake.

### Stage 4 — Security Filters Execute in Order

A typical chain may include:

```text
SecurityContextHolderFilter
  → HeaderWriterFilter
  → CorsFilter (if enabled and configured)
  → CsrfFilter (if enabled)
  → LogoutFilter
  → Authentication filters matching the login mechanism
  → RequestCacheAwareFilter / SecurityContextHolderAwareRequestFilter
  → AnonymousAuthenticationFilter
  → ExceptionTranslationFilter
  → AuthorizationFilter
  → Remaining Servlet FilterChain
  → DispatcherServlet / Controller
```

This is a **conceptual diagram**, not an immutable list. Which filters are present and their exact order depend on the version, enabled features, and application-added filters. For instance, `UsernamePasswordAuthenticationFilter` appears when form login is enabled; `BearerTokenAuthenticationFilter` typically appears with OAuth2 Resource Server; `SessionManagementFilter` is not present by default in every chain in Spring Security 6 and later.

A filter calls `chain.doFilter(request, response)` to proceed. If it decides the request must stop (CORS preflight, invalid CSRF, completed logout, failed authentication...), the controller is never invoked. Code after the `doFilter(...)` call or inside a `finally` block typically runs as the call stack unwinds.

### Stage 5 — Establishing/Restoring Identity and Access Decisions

`SecurityContextHolderFilter` makes the `SecurityContext` available to be loaded lazily from `SecurityContextRepository` when accessed by the request. The corresponding authentication filter checks credentials: form login, HTTP Basic, Bearer token... If authentication succeeds, `Authentication` is placed into `SecurityContextHolder`; session-backed mechanisms persist the context according to their policy.

In modern configurations, `SecurityContextHolderFilter` **does not automatically save the context on behalf of every authentication filter**; authentication and persistence paths must follow the configured `SecurityContextRepository`. Do not assume that simply calling `SecurityContextHolder.setContext(...)` will automatically persist across the next request.

If no user is logged in, `AnonymousAuthenticationFilter` may populate an anonymous authentication. `AuthorizationFilter` evaluates rules against the request and current authentication. An anonymous authentication does not satisfy `authenticated()`.

`ExceptionTranslationFilter` translates `AuthenticationException` and `AccessDeniedException` thrown by downstream filters into appropriate HTTP responses. Typically:

- Insufficient authentication → triggers `AuthenticationEntryPoint` (Bearer APIs usually return 401; web form login usually returns a 302 redirect).
- Authenticated but lacking authority → `AccessDeniedHandler` (usually 403).
- For **rejected CSRF**, `CsrfFilter` can invoke its `AccessDeniedHandler` directly to return 403; do not attribute every 403 to `AuthorizationFilter`.

### Stage 6 — MVC Processing and Response Unwinding

If no filter terminates the request, it reaches the remainder of the Servlet filter chain and then `DispatcherServlet`, where it is mapped to a controller. The response travels back out through the filters in reverse stack order. `HeaderWriterFilter` adds headers according to configured policy (depending on when the response is committed).

At the end of processing, the security context bound to the request/thread must be cleared to prevent identity leakage across requests reused on pooled threads. For async dispatches or `ERROR`/`FORWARD` dispatches, inspect dispatcher type rules and individual filter behavior; never assume every dispatch uses the exact same chain.

## 4. Multi-Chain Selection: Priority Is Part of Security Policy

An application may serve both browser MVC views using session/cookies and a REST API accepting Bearer tokens. The two traffic profiles have different threat models and therefore typically require two chains.

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .cors(Customizer.withDefaults())
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'")));
        return http.build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://client.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

Key imports required (your IDE can assist with auto-imports):

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
```

**Conditions for applying this example:** The API genuinely uses Bearer tokens in the `Authorization` header and does not rely on session cookies or credentials automatically attached by the browser. The application must include the Spring Security OAuth2 Resource Server dependency and configure an appropriate `JwtDecoder` (for example, by issuer). Disabling CSRF on the API chain **is only justified once that threat model is verified**; REST/JSON does not automatically mean CSRF is unnecessary. The browser chain retains default CSRF protection. The illustrative CSP must be tailored to actual scripts, styles, fonts, and iframes and tested in report-only mode before strict enforcement in production.

Matcher lookup table:

| Request | Selected chain | Reason |
|---|---|---|
| `GET /api/catalog/items` | API | Matches `/api/**`; `GET /api/catalog/**` is `permitAll`. |
| `POST /api/orders` | API | Matches `/api/**`; requires Bearer authentication. |
| `GET /assets/site.css` | Browser | Does not match API; falls into browser fallback chain where assets are `permitAll`. |
| `POST /profile` | Browser | Does not match API; checked for CSRF and authentication. |
| `GET /admin` | Browser | Fallback chain requires authentication; if admin privileges are needed, add an authority/role rule. |

**Reading the table in two steps:** (1) select the chain; (2) evaluate the rules inside that chain. For example, `GET /api/catalog/items`, even though `permitAll`, still goes through the HTTP firewall, CORS, and the headers/security filters in the API chain. If a client sends an **invalid** Bearer token to a public endpoint, the authentication filter may still return 401 before authorization reaches `permitAll`.

### 4.1. Common Matcher Mistakes

**Mistake 1 — Putting the catch-all at `@Order(1)`.** If the first chain matches every request, `/api/**` also enters that chain, so the API chain after it is never selected. Prioritize specialized chains before general fallback chains.

**Mistake 2 — Defining only a chain for `/api/**`.** Requests outside `/api/**` will not pass through Spring Security if no other matching chain exists. Explicitly determine the needs of every URL area and configure an appropriate fallback.

**Mistake 3 — Treating `requestMatchers(...).permitAll()` like `web.ignoring()`.** `web.ignoring()` excludes requests from the Spring Security filter chain altogether, stripping away the chain's security layers (such as security headers). For typical static resources, prefer `permitAll()`.

**Mistake 4 — Inferring matchers from controller names.** Matchers evaluate the HTTP request (path, method, Servlet context... depending on matcher type), not Java method names. Account for servlet path/context path, matcher type, and actual routing.

**Mistake 5 — Ignoring dispatches other than `REQUEST`.** Forward or error rendering can have different authorization behavior from the original request path. When a `403` occurs on an error page or async flow, inspect dispatcher types and the corresponding security configuration.

## 5. Where Do Defense Layers Sit in the Chain?

| Defense layer | Typical component | Operating context and key takeaways |
|---|---|---|
| **HTTP firewall** | `HttpFirewall` / `StrictHttpFirewall` wrapping `FilterChainProxy` | Rejects malformed requests before chain/filter selection. Not MVC validation and does not replace input validation. |
| **CORS** | `CorsFilter` from `http.cors(...)` and `CorsConfigurationSource` | Must handle preflight before authentication checks because preflight requests usually carry no session cookie. CORS is a browser policy, not an authentication mechanism. |
| **CSRF** | `CsrfFilter` and `CsrfTokenRepository` | Validates tokens on unsafe methods as configured; usually required when authentication relies on cookies/sessions. |
| **Security headers** | `HeaderWriterFilter` | Writes headers that reduce browser-side risks. Effective policy depends on configuration and HTTPS. |
| **CSP** | `Content-Security-Policy` header configuration | Restricts sources of scripts/styles/frames loaded into the page. There is no complete default CSP for every app; it must be explicitly defined. |
| **HSTS** | `Strict-Transport-Security` header | Instructs the browser to use HTTPS exclusively. Only meaningful when received over an HTTPS connection; requires proper reverse-proxy configuration. |
| **Authentication** | Form login, Basic, Bearer, OAuth2... | Establishes identity/credentials and context. The exact filter depends on the enabled mechanism. |
| **Authorization** | `AuthorizationFilter` / `AuthorizationManager` | Decides whether the request is permitted to access the resource. |
| **Session** | `SecurityContextRepository`, authentication/session strategies, `HttpSession` | Determines whether context persists across requests, whether sessions are created, and session fixation protection. |
| **Exception handling** | `ExceptionTranslationFilter`, entry point, access denied handler | Converts downstream access failures into appropriate HTTP responses; not every 403 passes through this component. |

### 5.1. CSRF: Why Does a POST Return 403 Before the Controller Runs?

CSRF exploits the browser's automatic attachment of credentials (such as a session cookie) to an origin. An attacker can trick the browser into sending a state-changing request even without reading the response. A CSRF token requires state-changing requests to include an extra value that a third party cannot arbitrarily supply.

In the browser chain, `CsrfFilter` checks requests using non-safe methods (commonly `POST`, `PUT`, `PATCH`, `DELETE`). For server-rendered Spring MVC forms, the token can be submitted via a hidden input:

```html
<form action="/profile" method="post">
  <input type="text" name="displayName">
  <input type="hidden" name="_csrf" value="SERVER_PROVIDED_TOKEN">
  <button type="submit">Save</button>
</form>
```

This HTML snippet only illustrates the field shape. In a real application, **never hard-code the token**; the template/view retrieves the token issued by Spring Security for the request and uses the configured parameter or header name. For SPAs, consider cookie/header token transport, deferred tokens, BREACH protection, and token rotation after login/logout. Merely setting a cookie containing the CSRF token without sending the token back in the way the server checks will not solve the issue.

Procedure for analyzing `POST /profile → 403`:

1. Determine whether the request entered the browser chain.
2. Check whether `CsrfFilter` is enabled and whether the request included a valid token.
3. If CSRF passes, inspect authentication and authorization rules.
4. If using fetch/AJAX from another origin, check CORS separately; passing CORS does not mean CSRF passed.

**Distinction:** CORS controls whether JavaScript on another origin can read responses and under what conditions cross-origin requests are sent; CSRF prevents unauthorized actions relying on automatically attached credentials. They solve two different problems.

### 5.2. CORS: Preflight Requests Can Terminate at `CorsFilter`

Before a browser sends certain cross-origin requests, it sends a preflight:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

`CorsFilter` checks allowed origins, methods, and headers and can immediately return a preflight response with `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, etc., without executing authentication or the controller. For the actual request, the response still needs appropriate CORS headers, and the request is authenticated via the Bearer token if the endpoint requires it.

Items to verify when configuring:

- Allow only necessary trusted origins; CORS configuration is an **origin allowlist**, not a substitute for `authenticated()`.
- If `allowCredentials(true)` is enabled, do not use a literal wildcard `*` for allowed origins on credentialed responses; use explicit origins or controlled patterns.
- The browser `Origin` may differ from the backend host; verify protocol, domain, and port.
- If a preflight returns `401`, it usually means CORS handling is not running before authentication, CORS is not configured on the matching chain, or another filter blocked it beforehand.
- CORS in Spring MVC and Spring Security can coexist, but avoid accidentally creating conflicting configurations; with multiple `CorsConfigurationSource` beans, verify which source the chain uses.

### 5.3. Security Headers, CSP, and HSTS

Common headers supported by Spring Security:

| Header | Purpose | Notes |
|---|---|---|
| `X-Content-Type-Options: nosniff` | Reduces MIME sniffing. | Typically included in the default security headers set. |
| `X-Frame-Options` | Reduces clickjacking risk via iframes. | Can use CSP `frame-ancestors` for modern browsers. |
| `Cache-Control` and related | Limits caching of sensitive content. | Verify caching requirements for your application's public resources. |
| `Content-Security-Policy` | Restricts sources of scripts/styles/frames/... | **No complete default policy exists**; must be configured explicitly. |
| `Strict-Transport-Security` | Instructs the browser to access only over HTTPS. | Trusted by browsers only when received over HTTPS; roll out after verifying HTTPS across the entire site/subdomains. |

Example response from a configured page:

```http
HTTP/1.1 200 OK
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This response is illustrative only; actual HSTS, CSP, and directive values depend on configuration. HSTS does not upgrade an initial plain HTTP response to HTTPS and does not protect unauthenticated connections. When TLS terminates at a reverse proxy, the application must recognize the HTTPS scheme from trusted proxies; blindly accepting `Forwarded`/`X-Forwarded-*` headers from the Internet can introduce vulnerabilities. If the browser loads assets from a CDN or needs inline scripts, adjust the CSP policy carefully (prefer appropriate nonces/hashes over broadly allowing `unsafe-inline`).

### 5.4. HTTP Firewall: Do Not Relax Policy to "Fix" Every 400

When a route containing special characters or encoded URLs is rejected, inspect the actual request and `RequestRejectedException` logs. A sound troubleshooting sequence:

1. Identify whether the request was rejected by the servlet container, reverse proxy, or `StrictHttpFirewall`.
2. Clarify the valid URL required by the client and why unusual characters must be accepted.
3. Prefer fixing the client's encoding/routing or the API contract.
4. Customize `StrictHttpFirewall` only when there is a proven need, keep the relaxation narrow, and test for path bypass, traversal, path parameters, and double encoding.

Enabling `allowUrlEncodedSlash` or permitting semicolons is not a safe default "make it work" toggle; matchers, proxies, and containers may decode or normalize URLs differently.

### 5.5. Session, Cookies, and Context Persistence Across Requests

With browser form login, after successful authentication, the context can be saved to `HttpSession` via `SecurityContextRepository`; the session cookie associates subsequent requests with that session. Points to evaluate together:

- `SessionCreationPolicy.STATELESS` instructs Spring Security not to create or use `HttpSession` to obtain `SecurityContext` in the configured chain; it **does not automatically prevent every other component in the application from creating cookies/sessions**.
- Session fixation protection can rotate the session ID after login; logout should invalidate/clear the session and authentication as configured.
- Session cookies require `Secure` over HTTPS, `HttpOnly`, and an appropriate `SameSite` attribute. `SameSite` helps mitigate CSRF risk but does not replace CSRF tokens in all scenarios.
- When the browser authenticates via session cookies, state-changing requests still require CSRF design; when an API accepts only Bearer tokens manually attached in headers and does not rely on browser-supplied credentials, CSRF can usually be disabled for that API chain.

**Version note:** Older articles often describe `SecurityContextPersistenceFilter` and `FilterSecurityInterceptor` as default components; newer configurations favor `SecurityContextHolderFilter` and `AuthorizationFilter`. Do not copy a filter list from another version and conclude the application is missing components.

## 6. Two Typical Flows: Browser Session and Bearer API

### 6.1. Browser: `POST /profile`

```mermaid
sequenceDiagram
    actor Browser
    participant Proxy as FilterChainProxy
    participant Csrf as CsrfFilter
    participant Auth as Authentication/Authorization
    participant MVC as DispatcherServlet
    Browser->>Proxy: POST /profile + Cookie + CSRF token
    Proxy->>Csrf: Browser chain selected
    alt Missing or invalid CSRF
        Csrf-->>Browser: 403
    else Valid CSRF
        Csrf->>Auth: Forward request
        alt Not logged in
            Auth-->>Browser: 302 to login (form entry point)
        else Valid session and sufficient authority
            Auth->>MVC: Dispatch request
            MVC-->>Browser: 200/204 or business response
        end
    end
```

A default form login setup also includes a `POST /login` request handled by the authentication filter before any MVC controller; the login form's CSRF token must still be valid. If a user is logged in successfully but lacks permission for a page, the response is typically 403. If unauthenticated, a web application typically redirects to the login page (302) instead of returning 401 JSON.

### 6.2. API: `GET /api/orders` with a Bearer Token

```mermaid
sequenceDiagram
    participant Client
    participant Proxy as FilterChainProxy
    participant Cors as CorsFilter
    participant Bearer as BearerTokenAuthenticationFilter
    participant ACL as AuthorizationFilter
    participant MVC as Controller
    Client->>Proxy: GET /api/orders + Authorization: Bearer ...
    Proxy->>Cors: API chain selected
    Cors->>Bearer: CORS accepted (if Origin present)
    alt Missing or invalid token
        Bearer-->>Client: 401 (if endpoint requires auth)
    else Valid token
        Bearer->>ACL: Authentication established
        alt Insufficient authority
            ACL-->>Client: 403
        else Permitted
            ACL->>MVC: Request
            MVC-->>Client: JSON + HTTP status
        end
    end
```

The diagram condenses a few branches: if **no** Bearer token is present, the authentication filter may let the request continue; `AuthorizationFilter` then denies the protected endpoint and the entry point returns 401. If a token **is present but invalid**, the Bearer filter can stop the request immediately. A valid CORS preflight can terminate at `CorsFilter`, even before the Bearer filter.

Never rely solely on the HTTP status code to conclude where a request was blocked; the same 403 can originate from CSRF, missing authority, a custom firewall rule, or application logic.

## 7. Writing a Custom Filter: Placement and Avoiding Double Registration

When you need to measure security chain latency for observability (without logging sensitive request contents), you can write a custom `OncePerRequestFilter`:

```java
final class SecurityTimingFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SecurityTimingFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        long start = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMicros =
                (System.nanoTime() - start) / 1_000L;
            log.debug("Security path={} elapsed={}us",
                request.getRequestURI(), elapsedMicros);
        }
    }
}
```

Add it inside a chain with:

```java
http.addFilterBefore(
    new SecurityTimingFilter(), AuthorizationFilter.class);
```

Imports for the filter snippet are `jakarta.servlet.FilterChain`, `jakarta.servlet.ServletException`, `jakarta.servlet.http.HttpServletRequest/Response`, `java.io.IOException`, `org.slf4j.Logger/LoggerFactory`, and `org.springframework.web.filter.OncePerRequestFilter`; registering the filter position requires `org.springframework.security.web.access.intercept.AuthorizationFilter`.

This is only a **timing** example, not a template for building custom authentication or CSRF. Note:

- `addFilterBefore(..., AuthorizationFilter.class)` places it relative to a Spring Security filter with an established order; that does not mean the filter observes requests blocked at **earlier** filters such as CSRF or CORS.
- Do not annotate this class with `@Component` if you instantiate it yourself to add to the security chain, unless you explicitly disable Servlet container registration; otherwise it may run twice.
- `OncePerRequestFilter` has specific rules for async/error dispatches. Do not assume "once across all threads" if the application uses async processing.
- Avoid logging Bearer tokens, cookies, CSRF tokens, or request bodies containing sensitive data.

## 8. Testing the Flow with MockMvc

Use `spring-security-test` together with Spring MVC Test. The examples assume the application has a `POST /profile` endpoint returning `204 No Content` on a valid update and `GET /api/catalog/items` returning `200 OK`. Adjust assertions to match your actual controllers; the example tests use the security configuration from section 4 and a `JwtDecoder` configured for the application.

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityFlowTest {

    @Autowired MockMvc mvc;

    @Test
    void browserPostWithoutCsrfStopsBeforeController() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanReachController() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void publicApiGetIsAccessibleWithoutBearer() throws Exception {
        mvc.perform(get("/api/catalog/items"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Content-Type-Options", "nosniff"));
    }

    @Test
    void protectedApiRejectsAnonymousRequest() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void corsPreflightIsHandledBeforeAuthentication() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers", "authorization"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://client.example.com"));
    }
}
```

Key static imports for the tests:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

along with `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Autowired`, `@Test`, and `MockMvc` from the test framework. These tests demonstrate **expected behavior** once the required routes and beans are implemented; they do not imply every project has `/profile` and `/api/orders`.

### 8.1. Minimum Test Matrix

| Scenario | Input conditions | Expected outcome | What to observe |
|---|---|---|---|
| State-changing form missing CSRF | Browser POST, authenticated, missing token | 403 | `CsrfFilter` blocks before MVC. |
| Valid form submission | Browser POST, authenticated, valid CSRF | Business status (e.g., 204) | MVC is invoked; data changes validly. |
| Anonymous access to protected web resource | Private web GET | Typically 302 | Form `AuthenticationEntryPoint` redirects to login. |
| Anonymous access to protected API | API GET without Bearer | Typically 401 | API chain and Bearer entry point. |
| Invalid Bearer token | Invalid Bearer header | Typically 401 | Authentication fails; not allowed even with `permitAll` if token processing errors. |
| Authenticated but missing authority | Private API GET with valid token lacking authority | 403 | Authorization failure, not CSRF. |
| Allowed origin/method preflight | OPTIONS + Origin + preflight headers | Typically 200 | `Access-Control-Allow-Origin` present; no session required. |
| Disallowed origin preflight | OPTIONS + unknown Origin | Rejected | CORS policy is not unintentionally relaxed. |
| CSP on web page | GET returning HTML response | CSP header matching policy | Browser still functions properly with legitimate assets. |
| HSTS | Real HTTPS from app/proxy perspective | HSTS when appropriately configured | Do not infer HSTS from plain HTTP requests. |
| Abnormal URL | Encoded/unnormalized URL blocked by firewall | Rejected before controller | `RequestRejectedException`/request rejection handler. |
| Static resource | GET `/assets/**` | Public resource, still passes through web chain | Security headers are still applied. |

**Testing limitations:** MockMvc simulates Servlet requests without fully reproducing TLS, DNS, browser behavior, reverse proxies, or every container URL-encoding quirk. To verify real HSTS/CSP/CORS, combine HTTP(S) integration tests with inspecting the browser's Network tab. Preflight and cookie attribute tests should run in an environment close to deployment configuration.

## 9. Symptom-Based Diagnostics Instead of Disabling Protections

Enable narrowly scoped logging in development environments:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security=DEBUG
```

`FilterChainProxy` trace logs help confirm that a request is secured and show the filters invoked in sequence; logger names and detail levels may vary by version. Do not leave `TRACE` enabled across all of security in production long-term: logs can become voluminous and noisy, and sensitive data exposure must be controlled.

| Symptom | Hypothesis to check first | How to verify/fix |
|---|---|---|
| API returns 302 login page instead of 401 | API request was caught by browser chain | Check `@Order`, `securityMatcher`, and chain order; add dedicated tests for `/api/**`. |
| API returns 401 on OPTIONS | Preflight blocked by authentication filter | Check whether CORS runs in the right chain and is configured for the origin/method/headers. |
| Browser POST returns 403 despite login | Missing/invalid CSRF token; could also be missing authority | Inspect `CsrfFilter`, rendered/submitted token, then check `AuthorizationFilter`. |
| Request with valid token still returns 403 | Bearer token lacks required authority | Compare claims/authorities with authorization rules and the specific endpoint. |
| Static resources lose security headers | Resources excluded via `web.ignoring()` or bypassing the chain | Use `permitAll()` in the appropriate chain; verify response headers. |
| 400 before MVC for special URLs | Rejected by container, proxy, or HTTP firewall | Inspect request rejection logs, canonicalization, encoding, and routing. |
| HTTPS via proxy but missing HSTS | Backend sees the request as plain HTTP | Inspect proxy/TLS/trusted forwarded headers config and final response. |
| Session still created on stateless API | Another component creates a session, or wrong chain matched | Inspect cookies, selected chain, request cache, and application code. |
| Custom filter runs twice | Registered both as a Servlet Filter and inside `SecurityFilterChain` | Remove one registration or configure a disabled `FilterRegistrationBean`. |
| Error page returns 403 | Dispatcher type/authorization applies to `ERROR` or `FORWARD` | Analyze dispatch flow and configure policy for error endpoints appropriately. |

To isolate root causes quickly, always answer in order: **(1)** did the request pass the firewall; **(2)** which chain was selected; **(3)** which filter terminated the request; **(4)** did authorization execute; **(5)** was the controller invoked. In particular, seeing a log line saying "Securing request" does **not** by itself prove the controller ran.

## 10. Practice Exercises

**Exercise A — Predict the path.** Using the configuration in section 4, determine the chain, key filters, and expected response for:

1. `POST /profile` with a valid session but missing CSRF token.
2. `GET /api/orders` without an Authorization header.
3. `OPTIONS /api/orders` with origin `https://client.example.com` and preflight method POST.
4. `GET /api/catalog/items` sending a malformed Bearer token.
5. `GET /assets/site.css` while unauthenticated.

Self-check hints: the cases point respectively toward **CSRF 403**, **API authentication 401**, **early CORS preflight handling**, **authentication filter potentially returning 401 even on a public route**, and **browser chain `permitAll` still applying security headers**. Actual responses should be verified with tests against your running version/config.

**Exercise B — Fix a chain ordering bug.** Change the browser chain's `@Order(1)` to `@Order(0)` (and adjust accordingly), rerun the API tests, and explain why `/api/orders` may be redirected to form login. Fix it by ordering specialized chains before fallback chains.

**Exercise C — Complete the defenses.** Add a browser endpoint `POST /settings` with role-based authorization, CSRF, and CSP for the settings page; write tests for both missing CSRF and missing role. Enable logging to observe the filter where the request stops, then disable TRACE.

**Exercise D — Observe deployment behavior.** Place the application behind a TLS reverse proxy in a test environment. Compare security headers over HTTP vs. HTTPS, verify `Strict-Transport-Security` and `Secure/SameSite` cookie attributes, and identify which trusted proxies are allowed to declare the scheme.

## 11. Architectural Takeaways

- **The Servlet container** operates the Servlet Filter chain; **`DelegatingFilterProxy`** delegates to Spring Security's **`FilterChainProxy`**.
- **`HttpFirewall`** inspects the request first; **`FilterChainProxy`** selects the **first matching `SecurityFilterChain`**.
- **`securityMatcher` selects the chain**, while **`authorizeHttpRequests` decides permissions inside the chain**. `permitAll` retains the chain's defensive filters.
- **CSRF, CORS, headers, session, authentication, and authorization** are distinct layers positioned at different points along the request flow. Passing one layer does not imply passing all layers.
- **Do not memorize a fixed filter list**: verify against configuration, version, debug logs, and concrete request tests. Secure design is confirmed by observable HTTP behavior, not merely by configuration that compiles.

> **Reactive Note:** WebFlux does not use `HttpSecurity`, Servlet `SecurityFilterChain`, or `DelegatingFilterProxy`. On the Reactive stack, the corresponding components are `SecurityWebFilterChain` and `WebFilterChainProxy`, configured via `ServerHttpSecurity`. The concepts of selecting a chain via matchers and ordering defense layers still apply, but filter types, context management, and APIs are not directly interchangeable between Servlet and Reactive.
