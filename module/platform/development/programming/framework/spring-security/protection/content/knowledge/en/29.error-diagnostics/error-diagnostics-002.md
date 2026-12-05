# Finding Which Security Chain Actually Handles an Endpoint

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. An Endpoint Returns an Error — But Which Security Chain Caused It?

A Spring Boot application has two areas: a REST API using HTTP Basic/Bearer tokens and an admin UI using form login. The development team declared that `/api/**` should authenticate through the API mechanism, yet when calling `GET /api/reports`, the client receives:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Instead of rushing to edit the controller, ask: **which `SecurityFilterChain` did this request actually match?** If a broader chain is evaluated before the API chain, it can route the request into form login. In that case, editing `hasRole(...)` rules inside the API chain will solve nothing, because that chain never handled the request.

Other signs that a request entered the wrong security chain:

- An API returns 302 to `/login` instead of 401 with `WWW-Authenticate`.
- GET succeeds, but POST returns 403 due to CSRF in an unexpected chain.
- A CORS preflight `OPTIONS` request does not receive the expected CORS headers.
- Security headers (CSP, HSTS, `X-Content-Type-Options`) differ between two routes.
- A route configured with `permitAll()` in code still returns 401/403 because the rule sits in an **unselected chain**.
- A route goes straight to the controller without passing through Spring Security because it was excluded from the filter chain.

**Lesson objective:** determine the exact chain handling an HTTP endpoint, explain the chain selection algorithm, distinguish chain-selection conditions from authorization rules, use logs and evidence-based tests on both **Servlet** and **Reactive/WebFlux**, and diagnose impacts on CSRF, CORS, headers, and sessions.

## 2. Two-Level Model: Select the Chain First, Check Permissions Second

In the Servlet stack, a request typically passes through `DelegatingFilterProxy` into Spring Security's `FilterChainProxy`. Inside, there may be multiple `SecurityFilterChain` beans. In Reactive/WebFlux, the corresponding mechanism relies on `WebFilterChainProxy` and `SecurityWebFilterChain` beans.

The core distinction lies in **two different kinds of conditions**:

1. **Chain selection condition:** does the request belong to this chain's scope? For example, `securityMatcher("/api/**")`.
2. **Rules inside the chain:** once the chain is selected, is the request allowed access? For example, `requestMatchers("/api/admin/**").hasRole("ADMIN")`.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Proxy / container / HTTP firewall]
    B --> C{Security chain 1 matches?}
    C -- Yes --> D[Run filters of chain 1]
    C -- No --> E{Security chain 2 matches?}
    E -- Yes --> F[Run filters of chain 2]
    E -- No --> G{Fallback chain matches?}
    G -- Yes --> H[Run filters of fallback]
    G -- No --> I[No matching Spring Security chain]
    D --> J[Authentication / CSRF / CORS / Authorization...]
    F --> J
    H --> J
    J --> K[Response or Controller]
~~~

**There is no mechanism that merges filters and rules across all matching chains.** The first chain that matches in evaluation order is chosen; subsequent chains are not used for that request.

| Concept | Where Is It Placed? | What Does It Decide? |
|---|---|---|
| `@Order` on chain bean | Multi-chain configuration | Order in which chains are evaluated |
| `securityMatcher(...)` (Servlet) | `HttpSecurity` | Which requests the entire chain applies to |
| `authorizeHttpRequests(...).requestMatchers(...)` | Inside the selected Servlet chain | Whether the request gets `permitAll`, `authenticated`, or requires an authority |
| `securityMatcher(...)` (Reactive) | `ServerHttpSecurity` | Which exchanges the `SecurityWebFilterChain` applies to |
| `authorizeExchange(...).pathMatchers(...)` | Inside the selected Reactive chain | Authorization conditions inside the chain |
| `web.ignoring()` (Servlet) | `WebSecurityCustomizer` | Excludes matching requests from the Spring Security filter chain; not equivalent to `permitAll` |

Do not confuse `SecurityFilterChain` (Servlet) with `SecurityWebFilterChain` (Reactive). Both follow a similar selection principle, but their APIs, servlet filters, and reactive web filters **cannot be used interchangeably**.

## 3. Servlet: FilterChainProxy's First-Match Algorithm

With multiple `SecurityFilterChain` beans, `FilterChainProxy` operates in principle as follows:

~~~text
for each securityChain in orderedChains:
    if securityChain.matches(request):
        use filters from securityChain
        stop searching

if no chain matches:
    continue without filters from that FilterChainProxy
~~~

This is **explanatory pseudocode**, not verbatim source code. A request may also be rejected by `HttpFirewall` before the matching step, and the servlet container/proxy may have already processed the URL according to its own rules.

### @Order Priority

In general, `@Order(1)` is evaluated before `@Order(2)`; a lower order value means higher priority. If a broad chain matching every request comes before a specialized chain, the specialized chain risks **never being selected**.

Conceptually incorrect example:

~~~java
@Bean
@Order(1)
SecurityFilterChain generic(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(a -> a.anyRequest().authenticated());
    http.formLogin(Customizer.withDefaults());
    return http.build(); // No securityMatcher: usually acts as a catch-all.
}

@Bean
@Order(2)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**");
    http.httpBasic(Customizer.withDefaults());
    http.authorizeHttpRequests(a -> a.anyRequest().authenticated());
    return http.build();
}
~~~

When the `generic` chain comes first and matches all requests, `/api/reports` never reaches the `api` chain. Even if the API chain is configured correctly, it has no effect on requests already captured by `generic`.

**How to fix:** put specialized chains first and the fallback chain last; define explicit scoped matchers and add tests proving the order.

## 4. Standard Servlet Example: API Chain First, Web Fallback Second

The following example illustrates Spring Security lambda DSL syntax (standard in Spring Security 6). Two chains coexist with distinct scopes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.securityMatcher("/api/**");

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        );

        http.httpBasic(Customizer.withDefaults());
        // This lesson keeps CSRF protection enabled to observe the difference
        // between GET and POST. Stateless APIs must evaluate CSRF separately.
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webFallback(HttpSecurity http) throws Exception {
        // No securityMatcher declared: fallback chain for remaining requests.
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Assume the lab environment has appropriate controllers and HTTP Basic has a mechanism to resolve valid users when testing login. The example configuration **does not create a database, users, or controllers**; those must exist in your practice application.

| Request | Selected Chain | Inner Rule | Typical Response |
|---|---|---|---|
| `GET /api/public/ping` | `apiChain` | `permitAll()` | Controller may return 200 |
| `GET /api/reports`, anonymous | `apiChain` | `authenticated()` | 401 and Basic challenge |
| `GET /api/admin/summary`, user lacking `ROLE_ADMIN` | `apiChain` | `hasRole("ADMIN")` | 403 |
| `GET /public/about` | `webFallback` | `permitAll()` | Controller may return 200 |
| `GET /private/dashboard`, anonymous | `webFallback` | `authenticated()` | Usually 302 redirect to login |
| `POST /api/orders`, authenticated but missing CSRF token | `apiChain` | CSRF may reject before authorization | Usually 403 when CSRF applies |

Note that actual status codes also depend on enabled components, auth schemes, redirects, and controllers. The purpose of this table is to illustrate **which chain a request enters**, not to claim every application returns the exact listed status.

### Do Not Disable CSRF Arbitrarily on APIs

Many APIs only accept Bearer tokens via `Authorization` and do not rely on ambient cookies, so their design may differ from session-based forms. However, if an API uses cookies or HTTP Basic credentials automatically sent by a browser, CSRF risk must be taken seriously.

**Do not use `csrf.disable()` as a trick to identify which chain ran.** Inspect the rejection point, credential type, and architectural requirements before choosing the right CSRF policy for each chain.

## 5. securityMatcher and requestMatchers Are Easy to Misplace

Compare two configurations:

~~~java
// A: The chain is selected only for requests under /api/**.
http.securityMatcher("/api/**");
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated()
);
~~~

~~~java
// B: Does not narrow the chain; only specifies authorization for /api/**.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").authenticated()
    .anyRequest().permitAll()
);
~~~

**A and B are not equivalent.** In A, requests outside `/api/**` will not use that chain. In B, if `HttpSecurity` has no `securityMatcher`, the chain can still match **every request**, including requests given `permitAll`. If B comes first, subsequent chains may never be selected.

### The Trap of "Accurate Rules, Wrong Chain"

~~~java
@Order(1)
SecurityFilterChain broad(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/health").permitAll()
        .anyRequest().authenticated()
    );
    return http.build();
}
~~~

Without `securityMatcher`, the `/health` rule does not narrow the chain's scope. If another bean at `@Order(2)` handles `/api/**`, it may be completely shadowed.

### Rule Ordering Also Matters Within a Single Chain

Even after finding the right chain, **the order of authorization rules** still matters:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").authenticated()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().denyAll()
);
~~~

Placing the broad `/api/**` rule before the narrower `/api/admin/**` rule can cause admin requests to be checked only for `authenticated()` instead of checking the role as intended.

Put specific rules before general rules **within the same chain**:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
);
~~~

Check two issues **separately**:

1. Which chain was selected?
2. Which rule inside that chain was applied?

## 6. What Happens If No Chain Matches?

Suppose only this is declared:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiOnly(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**");
    http.authorizeHttpRequests(a -> a.anyRequest().authenticated());
    http.httpBasic(Customizer.withDefaults());
    return http.build();
}
~~~

For `GET /unmatched`, no chain in this configuration matches. If no other security chain is provided by the application or auto-configuration, the request may proceed to the application **without passing through the Spring Security filters of that `FilterChainProxy`**.

This is not equivalent to:

~~~java
.anyRequest().denyAll()
~~~

A `denyAll()` rule only takes effect **after a chain has been selected**. It does not automatically create a fallback chain for all remaining URLs.

**Risk:** lacking a fallback can leave routes outside `/api/**` unprotected by that filter chain's Spring Security headers, CSRF, authentication, and authorization.

A common design is to include a **final fallback chain** matching remaining requests with an explicit policy. Intentionally letting certain requests bypass Spring Security requires special review, as it differs from `permitAll()`.

## 7. permitAll and web.ignoring: Two Different Decisions

In Servlet, you might see:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated()
);
~~~

Here, `/assets/logo.svg` **still passes through the selected security chain**; only the authorization step permits access without requiring login.

Contrast this with:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;

@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**");
}
~~~

With `web.ignoring()`, matching requests are excluded from that Spring Security filter set. Consequences may include:

- Not receiving CSP, HSTS, `X-Content-Type-Options`, and other security headers from Spring Security like requests passing through a chain.
- Not engaging corresponding context/authentication/CSRF/CORS mechanisms in Spring Security filters.
- When debugging, the absence of filter logs does not prove a route has `permitAll()`; it may be **bypassing the entire chain**.

In many applications, **prefer `permitAll()`** when serving public static resources while preserving security headers and necessary protections. If a CDN serves assets from a separate origin, determine which security headers are the CDN's responsibility; do not assume the API's CSP applies to HTML documents served by the CDN.

## 8. Finding the Selected Chain in Servlet Logs

In a controlled dev/staging environment, you can selectively raise log levels:

~~~properties
# Shows general Spring Security activity.
logging.level.org.springframework.security=DEBUG

# When investigating chain selection, TRACE can be enabled temporarily.
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
~~~

DEBUG level usually helps confirm Spring Security is protecting a request; startup logs can show configured filter chains. When you need to prove **which matchers were evaluated and which chain actually matched**, TRACE and startup logs for your active version are more informative than just looking for `Securing GET /api/reports`.

Example log lines you might see (illustrative, **not a stable log format**):

~~~text
... Trying to match request against DefaultSecurityFilterChain ...
... Securing GET /api/reports
... Invoking SecurityContextHolderFilter ...
... Invoking AuthorizationFilter ...
~~~

**Do not treat log indices or filter ordering in logs as a stable long-term API.** Filter names, log levels, and messages change across Spring Security versions. Cross-reference against the actual created chain beans and the actual received HTTP request.

### Should EnableWebSecurity(debug = true) Be Turned On?

Servlet provides a security debug mode for deep diagnostics, such as `@EnableWebSecurity(debug = true)` where supported by the environment/version. This mode can log extensive request and filter details, risking exposure of headers or sensitive data.

**Do not leave global security debug enabled long-term in production.** Prefer targeted, short-lived logging with strict access controls and sensitive-data scrubbing; disable it again once sufficient evidence is gathered.

### Evidence to Capture During Investigation

| Attribute | Why Is It Needed? |
|---|---|
| Timestamp and correlation ID | Links browser/proxy/container/Spring logs |
| Method and original/rewritten URI (sensitive data redacted) | Verifies matchers and firewall behavior |
| Servlet context path / servlet path | Avoids path-matching misunderstandings |
| Origin/Host and trusted proxy metadata | Finds differences when traffic traverses a gateway |
| Selected security chain/matcher | Directly answers which chain ran |
| Authentication scheme and authorities | Distinguishes 401, 403, and authorization rules |
| CSRF/CORS/authorization failure if any | Pinpoints the rejecting filter |
| Response status, `WWW-Authenticate`, `Location` | Correlates HTTP behavior |

Do not log raw `Authorization` headers, bearer tokens, session cookies, CSRF tokens, or user data into shared debug reports or logs.

## 9. Observing the Chain with a Test-Only Marker

If logs are insufficient to distinguish two similar chains, you can attach a **test/staging-only** marker to the response from a filter placed inside each chain. For example, a servlet filter not registered as a global bean:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.context.SecurityContextHolderFilter;

private static Filter chainMarker(String chainName) {
    return (request, response, filterChain) -> {
        ((HttpServletResponse) response)
            .setHeader("X-Debug-Security-Chain", chainName);
        filterChain.doFilter(request, response);
    };
}

// Inside apiChain(HttpSecurity http):
http.addFilterBefore(
    chainMarker("api"),
    SecurityContextHolderFilter.class
);
~~~

When similarly applied to the fallback chain with the name `web`, an HTTP test can read `X-Debug-Security-Chain` to verify which chain executed.

**Important limitation:** this snippet is a **scoped instrumentation technique**, not a production configuration. If the HTTP firewall rejects the request before the chain runs, if a proxy/container generates the response before Spring, or if an earlier filter terminates processing, the header may not appear. **A missing marker does not definitively prove no chain matched**; combine it with logs and the rejection point.

To avoid leaking architectural details, do not emit internal chain names on production responses. If adding a marker in tests, ensure the filter is registered only in test/staging and is not auto-registered a second time by the Servlet container.

## 10. CORS Preflight and CSRF: Why Status Codes Can Point You to the Wrong Chain

### CORS: OPTIONS May Traverse a Different Chain Than GET/POST

A browser may send:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://frontend.example.net
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

If the API chain only matches `GET /api/**` due to a custom matcher, the `OPTIONS` request may **not enter the same chain**. Another security chain might demand authentication or return a redirect; the frontend only sees a CORS failure.

Even when OPTIONS and POST select **the same chain**, the CORS processor can reject an invalid origin/method/header before authorization. Verify:

1. Which chain matches the **OPTIONS preflight**?
2. Is the CORS configuration applied to the right chain?
3. Are `Origin`, requested method, and headers permitted?
4. Does the browser actually send the POST after a successful preflight?
5. Does the POST request still need separate auth/authorization/CSRF handling?

In Servlet, `http.cors(Customizer.withDefaults())` is typically used alongside an appropriate `CorsConfigurationSource` or properly integrated Spring MVC CORS setup. **Simply adding `permitAll()` for OPTIONS does not automatically produce valid `Access-Control-Allow-Origin` headers.**

### CSRF: A 403 on POST Does Not Identify the Chain

Suppose `GET /api/orders` succeeds while POST returns 403. There are at least three distinct possibilities:

- POST matched a different chain due to a method-dependent matcher.
- POST matched the right chain but was rejected by `CsrfFilter` due to a missing token.
- POST passed CSRF and was rejected by authorization or method security.

Do not disable CSRF globally to hunt down the bug. Use a test request with a valid CSRF token as a **control check**, while verifying which chain was selected.

## 11. Authentication, Status, and Headers Are Only Indirect Clues

HTTP outcomes often suggest the type of chain, but **do not prove it directly**:

| Observation | Hypothesis | What to Verify Further |
|---|---|---|
| 401 + `WWW-Authenticate: Basic` | HTTP Basic/API chain | Chain log, entry point, auth scheme |
| 401 + Bearer challenge | Resource server chain | Token/decoder config and chain |
| 302 + `Location: /login` | Form-login chain | Which entry point generated the redirect? |
| 403 + missing role | Authorization rule applied | Chain, rule, actual authorities |
| 403 on POST | CSRF or authorization | CSRF exception, chain, authentication |
| 403 on OPTIONS | CORS or auth-requiring chain | CORS processor, preflight logs |
| 400 + `RequestRejectedException` | Servlet HTTP firewall | Actual received URI and rejection handler |
| Unexpected CSP/headers | Different chain or proxy/CDN modification | Headers at origin and public path |
| No Spring Security headers | Ignoring, no matching chain, proxy, or pre-Spring response | Logs/tracing and response source |

An application may configure a custom entry point/denied handler; a proxy may also inject headers resembling Spring Security's. Therefore, status codes and headers are **clues for forming hypotheses**, not standalone proof of which chain ran.

## 12. Servlet Path, Context Path, and Reverse Proxies Complicate Matchers

A public request:

~~~text
https://public.example.net/my-app/api/orders
~~~

may pass through a proxy:

~~~text
GET /my-app/api/orders
     → proxy rewrite
GET /api/orders
     → Spring app
~~~

In a Servlet container, there are also distinct path values such as:

~~~text
requestURI   : /my-app/api/orders
contextPath  : /my-app
servletPath  : /api/orders
pathInfo     : ...
~~~

This illustrates just **one deployment pattern**; actual values must be observed directly, because servlet mappings and proxy rewrites vary. Spring Security supports multiple matcher types, including Spring MVC-aware matchers; they may interpret context path/servlet path and URL encoding differently.

**Do not assume the pattern `/api/**` matches the exact URL visible in the browser.** Inspect the actual path received by Spring and the matcher type chosen by your version/configuration.

Common pitfalls:

- The servlet is mounted under a prefix other than `/`; matchers are written for the browser URL rather than the path the matcher sees.
- A reverse proxy strips or adds a `/gateway` prefix without Spring knowing.
- Routes have trailing slashes, differing casing, or unexpected encoded characters.
- One chain uses a method-specific matcher; GET and OPTIONS/POST produce different results.
- Servlet API and WebFlux use different matcher systems.
- Unusual requests are rejected by `StrictHttpFirewall` or the container before chain selection.

If handling `Forwarded` or `X-Forwarded-*` headers is necessary, trust only values supplied by controlled proxies. Do not use client-spoofable Host/forwarded headers to dynamically construct CSP source expressions or security matchers without a trust boundary.

## 13. Reactive/WebFlux: Same First-Match Principle, Different API

In the Reactive stack, Spring Security builds a set of `SecurityWebFilterChain` beans and selects one via `ServerWebExchangeMatcher`. The orchestrating component is `WebFilterChainProxy`, not Servlet's `FilterChainProxy`.

Corresponding two-chain example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
public class ReactiveMultiChainSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        http.securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**")
        );

        http.authorizeExchange(auth -> auth
            .pathMatchers("/api/public/**").permitAll()
            .pathMatchers("/api/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain webFallback(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .anyExchange().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Key counterparts:

| Servlet | Reactive/WebFlux |
|---|---|
| `FilterChainProxy` | `WebFilterChainProxy` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity.securityMatcher(...)` | `ServerHttpSecurity.securityMatcher(...)` |
| `HttpServletRequest` / `RequestMatcher` | `ServerWebExchange` / `ServerWebExchangeMatcher` |
| `authorizeHttpRequests` | `authorizeExchange` |
| `requestMatchers` in authorization | `pathMatchers` or `matchers` in authorization |
| Servlet `Filter` / `SecurityContextHolderFilter` | Reactive `WebFilter` / reactive security context |
| `@Order` defines bean chain order | `@Order` defines bean chain order |

**Do not use a Servlet `OncePerRequestFilter` to inspect WebFlux**, nor place a `SecurityWebFilterChain` into a servlet stack. If a Spring Boot application includes both WebFlux and MVC dependencies, determine the **actual web application type** and HTTP server in use rather than guessing from dependencies on the classpath.

### Distinguishing the Two Matcher Levels in WebFlux

~~~java
// Limits the scope of the entire chain:
http.securityMatcher(
    ServerWebExchangeMatchers.pathMatchers("/api/**")
);

// Only decides authorization after the chain is selected:
http.authorizeExchange(auth -> auth
    .pathMatchers("/api/admin/**").hasRole("ADMIN")
    .anyExchange().authenticated()
);
~~~

A `pathMatchers(...)` call inside `authorizeExchange` does not narrow the scope of `SecurityWebFilterChain` if `securityMatcher(...)` is not configured. The bug where a fallback chain is evaluated too early **also happens in WebFlux**.

## 14. Reactive Chain Logs: WebFilterChainProxy and Web Filters

Example selective logging in a test environment:

~~~properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.server.WebFilterChainProxy=TRACE
~~~

Actual logs may differ from Servlet because WebFlux uses reactive publishers and a request may execute across multiple threads. Do not rely on `ThreadLocal` or thread names as request identifiers; use correlation IDs and properly configured context/logging.

When investigating:

1. Record the HTTP method, path, and sanitized query of `ServerWebExchange`.
2. Inspect the `SecurityWebFilterChain` bean order and each chain's matcher.
3. Verify which exchange actually matched, not just a `"Securing ..."` line.
4. Check the involved `WebFilter` instances: authentication, CSRF, CORS, exception translation, authorization.
5. Cross-check the final response, especially when Reactor Netty or a gateway processes the request beforehand.

### Reactive Test-Only Marker

When direct visibility is needed, you can add a dedicated `WebFilter` to each chain:

~~~java
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;

// Inside apiChain(ServerHttpSecurity http), enabled only in test/staging:
http.addFilterAt((exchange, chain) -> {
    exchange.getResponse().getHeaders()
        .set("X-Debug-Security-Chain", "reactive-api");
    return chain.filter(exchange);
}, SecurityWebFiltersOrder.FIRST);
~~~

The marker runs once the corresponding chain is selected and the filter executes. Do not emit this chain name on production responses. For requests rejected by a gateway, HTTP server, or a layer before `WebFilterChainProxy`, the marker may not appear.

### Reactive Request Matchers Can Be Asynchronous

`ServerWebExchangeMatcher.matches(exchange)` returns a result inside a reactive flow. When designing a custom matcher, avoid side effects, blocking I/O, or unnecessary mutations to the exchange. Matchers should define chain scope clearly and be testable with real requests; do not put complex authentication logic inside a matcher to solve authorization concerns.

## 15. Writing Servlet Tests That Prove Which Chain Ran

A test suite that checks only 200/401/403 often gives only **indirect** evidence. For higher confidence, combine three types of assertions:

1. **Header marker** in test-only chain instrumentation when appropriate.
2. **Chain-specific behavior**, such as HTTP Basic 401 vs. form-login redirect.
3. **Actual logs/matcher output**, especially if the request is rejected before the marker runs.

Assume the two chains from section 4 are registered, demo routes exist, MockMvc has Spring Security filters enabled, and the test environment provides appropriate users.

### 15.1. Anonymous API Request Enters the Basic Chain

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/reports"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "WWW-Authenticate",
        containsString("Basic")
    ));
~~~

This is strong evidence that the HTTP Basic entry point applies to the API route, though a custom entry point or proxy could also emit a challenge. With test-only instrumentation, additionally check:

~~~java
mockMvc.perform(get("/api/reports"))
    .andExpect(header().string(
        "X-Debug-Security-Chain", "api"
    ));
~~~

Only assert the header marker when test code attaches that marker to the chain and the filter runs before the response is committed.

### 15.2. Non-API Route Enters Form-Login Fallback

~~~java
mockMvc.perform(get("/private/dashboard"))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string(
        "Location",
        containsString("/login")
    ));
~~~

If the test-only marker is enabled, you can assert `web` instead of `api`. If the route redirects to an external SSO or the API uses a bearer entry point, adjust expectations to match actual configuration rather than forcing all routes into Basic/form login.

### 15.3. Public API Still Passes Through the API Chain

~~~java
mockMvc.perform(get("/api/public/ping"))
    .andExpect(status().isOk());
~~~

A route returning 200 does not by itself prove it belongs to the API chain; it could be `permitAll` in another chain or unprotected altogether. Correlate with the marker/logs and confirm the application actually has a controller returning 200 for that route.

### 15.4. Valid and Insufficient User Roles: Authorization After Chain Selection

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/api/admin/summary")
        .with(user("analyst").roles("USER")))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/admin/summary")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());
~~~

Assume `/api/admin/summary` has a handler returning 200 and method security adds no extra constraints. These two cases verify `hasRole("ADMIN")` after the API chain is selected. Use `spring-security-test` for `with(user(...))`; do not treat this as a real password authentication test.

### 15.5. Testing Methods and CORS Preflight

In the same test suite, include a case such as:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;

mockMvc.perform(options("/api/orders")
        .header("Origin", "https://frontend.example.net")
        .header("Access-Control-Request-Method", "POST"))
    // Expected response depends on the application's CORS configuration:
    // verify chain marker/logs and CORS response separately.
    ;
~~~

The trailing statement illustrates request construction, **not a complete test assertion**. In real implementation, configure allowed origin/method/headers in CORS config, then assert the expected status/headers. Do not assume preflight is always 200 or always goes through authorization the same way as POST.

## 16. Testing WebFlux with WebTestClient

The principles match Servlet, while the test harness and mock authentication are Reactive:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

// Anonymous API using Basic chain: usually 401.
webTestClient.get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isUnauthorized();

// Anonymous web route using form login: usually 302.
webTestClient.get()
    .uri("/private/dashboard")
    .exchange()
    .expectStatus().is3xxRedirection();

// Admin API, user with ROLE_USER: 403.
webTestClient.mutateWith(mockUser("analyst").roles("USER"))
    .get()
    .uri("/api/admin/summary")
    .exchange()
    .expectStatus().isForbidden();

// User with ROLE_ADMIN: handler may return 200.
webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .get()
    .uri("/api/admin/summary")
    .exchange()
    .expectStatus().isOk();
~~~

These tests assume WebTestClient is integrated with Spring Security and the endpoints exist. To confirm the exact chain, the test-only marker from section 14 can help:

~~~java
webTestClient.get()
    .uri("/api/reports")
    .exchange()
    .expectHeader()
    .valueEquals("X-Debug-Security-Chain", "reactive-api");
~~~

If the test includes `SecurityWebFilterChain` without a real Reactor Netty HTTP server, it has not exercised production HTTP parsing or reverse proxies. When suspecting URL normalization, routing, or gateway issues, add an HTTP integration test against a real server.

### CSRF in WebFlux

When a POST control check is needed:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .post().uri("/api/orders")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .mutateWith(csrf())
    .post().uri("/api/orders")
    .exchange()
    // Assert the controller's actual response once the request passes CSRF.
    ;
~~~

This example distinguishes **CSRF rejection** from chain selection; it is not a recommendation to disable CSRF in Reactive. If a request with a valid token still returns 403, continue inspecting authorization, method security, and the controller.

## 17. Inventorying Chain Beans to See What Is Actually Registered

A common mistake is **assuming the application only has two chains** when a dependency, conditional configuration, or auto-configuration registers an extra chain, or the actual order differs from expectations.

In Servlet, `FilterChainProxy` exposes information about the configured `SecurityFilterChain` instances. In a test/dev environment, you can print the list created by the framework instead of relying solely on reading source files:

~~~java
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.SecurityFilterChain;

// Example diagnostic snippet placed in a test/dev utility with FilterChainProxy.
int index = 0;
for (SecurityFilterChain chain : filterChainProxy.getFilterChains()) {
    System.out.println("Chain " + index++ + ": " + chain);
    System.out.println("Filters: " + chain.getFilters()
        .stream().map(f -> f.getClass().getSimpleName()).toList());
}
~~~

This snippet is illustrative and requires an injected/test-context `filterChainProxy` variable. `toString()` or filter names show a **configuration description**, not proof that a specific request will match.

**The next step must still send requests and verify runtime matcher behavior.** A chain appearing in the list does not guarantee it gets selected for the endpoint you are investigating.

Do not expose the internal list of filters/matchers on a production API. That information is administrative and can reveal security structure.

### For Reactive

Use startup logs, beans in the test `ApplicationContext`, and the introspection capabilities supported by your running version to list `SecurityWebFilterChain` instances. Do not try to force Servlet's `FilterChainProxy` into Reactive, and do not assume an identical `getFilterChains()` method exists across all Reactive versions. The ultimate goal is to verify **matcher and filter behavior** on real exchanges.

## 18. ERROR, FORWARD, ASYNC, and Internal Routes

In Servlet, a single HTTP request may involve multiple **dispatcher types**, such as:

- `REQUEST`: the initial request.
- `FORWARD`: internal forward to a servlet/view.
- `ERROR`: dispatch to an error page.
- `ASYNC`: certain asynchronous processing flows.

Whether Spring Security filters run again on those dispatches depends on filter registration, framework/config, and dispatcher type. If a 403 or 500 error page unexpectedly redirects to login, the fault may lie in **error page dispatch/authorization**, not the original controller.

Example authorization configuration for specific dispatchers in Servlet:

~~~java
import jakarta.servlet.DispatcherType;

http.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(
        DispatcherType.FORWARD,
        DispatcherType.ERROR
    ).permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
);
~~~

**Note:** this snippet only adjusts **authorization inside the selected chain**; it does not select a different chain or change filter registration. Only apply it after reviewing the security requirements for error/forward dispatches. Do not grant `permitAll` to all error routes by default if those routes can expose sensitive data.

### Why Direct URL Tests and Forwarded Dispatches Differ

A direct `GET /error` request may have a different method, security context, or dispatcher type than an actual error dispatch. Therefore, when an issue occurs only in production:

1. Inspect the original request and the error/forward dispatch.
2. Determine whether a Spring Security chain is selected on each dispatch.
3. Compare filter registrations, servlet mappings, and security matchers.
4. Check that the error page HTML template receives the intended security headers/CSP.

Reactive/WebFlux handles errors differently from Servlet dispatchers. Do not directly translate `DispatcherType.ERROR` concepts onto WebFlux's `ServerWebExchangeMatcher`.

## 19. Actuator, Management Port, and Multiple ApplicationContexts

Management endpoints such as Spring Boot Actuator may run:

- On the same port and context as the main application.
- Under a different management base path.
- On a **separate management port**, which can result in a separate web server/security context depending on configuration.

Hypothetical example:

~~~text
https://app.example.com/actuator/health
https://management.example.net/actuator/health
~~~

You cannot assume these two paths use the same security chain merely because the endpoint name is identical. Inspect **port, application context, management configuration, and actual chain beans**.

To authorize Actuator endpoints properly, use the matcher mechanisms supported by your framework version, control endpoint exposure, and enforce admin authentication/permissions. Do not treat a 200 or 401 on a different port as proof of how the main web application's chain behaves.

### Why Security Chains in Tests Differ from Production

- Test slices load only a subset of beans or security configuration.
- Dev/staging/prod profiles activate different chain beans.
- A dependency or conditional auto-configuration changes when specific classes/beans are present.
- Management runs on a separate port/context.
- A reverse proxy rewrites paths before requests reach Spring.
- Tests use mock requests that bypass a real servlet container or Netty.

Therefore, always **verify against the exact configuration and request path used by real users** before drawing conclusions.

## 20. Three End-to-End Diagnostic Scenarios

### Scenario A — API Suddenly Returns 302 to /login

**Symptom:** after refactoring Spring Security, anonymous `GET /api/reports` stops returning 401 and instead redirects:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

**Hypotheses to check:**

1. Is there a fallback chain with form login ordered before `/api/**`?
2. Is the API chain actually instantiated in the active profile?
3. Does the request reaching Spring still have `/api/reports`, or did a proxy rewrite the prefix?
4. Did a method/origin-dependent security matcher accidentally exclude the request from the API chain?
5. Was the redirect generated by a Spring entry point or by a gateway/SSO?

**Discriminating test:**

~~~text
GET /api/reports
  -> check TRACE matcher logs: did API chain or fallback match?
  -> if fallback matched first, fix @Order/securityMatcher
  -> if API chain matched, inspect configured entry point
  -> if no Spring logs appear, check proxy/WAF/routing
~~~

**Sample conclusion:** if TRACE and test markers confirm `webFallback` handled `/api/reports`, the root cause is **chain selection**, not the controller or roles. Fix ordering/scope, then retest both API and UI.

### Scenario B — GET and POST on the Same Path Return Different Statuses

**Symptom:** `GET /api/orders` returns 200 for a valid user; `POST /api/orders` returns 403.

**Possible causes:**

- Both enter the API chain, but POST lacks a CSRF token.
- A custom chain only matches `GET`; POST falls into the fallback chain.
- POST hits a different authorization rule or method security.
- The browser is blocked by CORS preflight before sending the actual POST.

**Verification plan:**

1. Send GET and POST with a test HTTP client, recording method, path, and headers.
2. Confirm **the chain for each method**, rather than assuming POST uses GET's chain.
3. If both use the same chain, check `CsrfException` and authorization.
4. Send a POST with a valid CSRF token as a control when CSRF applies.
5. If called cross-origin from a browser, inspect OPTIONS preflight and CORS headers.

**Sample conclusion:** if markers/logs are identical and only a missing CSRF token causes POST 403, fix the **CSRF token flow**; do not alter `securityMatcher` or `permitAll()`.

### Scenario C — Management Endpoint Ignores Application Rules

**Symptom:** the operations team added `requestMatchers("/actuator/health").permitAll()` to the web chain, yet requests on the management port still return unexpected results.

**What to check:**

- Is the endpoint actually served by the same web server/application context?
- Is there a separate management context/security configuration?
- Was the path altered by `management.endpoints.web.base-path` or a reverse proxy?
- Does Actuator's exposure configuration enable that endpoint?
- Which chain does each request enter, and is a gateway enforcing separate protection?

**Sample conclusion:** if requests arrive on a separate management port/context, modifying authorization rules on the main web application's chain may not apply. Identify **the exact context owning the endpoint** before changing configuration.

## 21. Verifying Real HTTP Behavior with Command-Line Tools

The commands below illustrate usage in **environments you control** and are not required to be run during STEP 4.

### 21.1. Distinguishing Basic Challenge from Form-Login Redirect

~~~bash
# Anonymous API
curl -i http://localhost:8080/api/reports

# Anonymous web route, inspect 302 response instead of auto-following to /login
curl -i http://localhost:8080/private/dashboard
~~~

Inspect `WWW-Authenticate`, `Location`, cookies, content type, and chain logs. Do not rely solely on 401/302, as custom handlers and gateways can produce the same codes.

### 21.2. Comparing GET, POST, and OPTIONS

~~~bash
curl -i http://localhost:8080/api/orders

curl -i -X OPTIONS http://localhost:8080/api/orders \
  -H 'Origin: https://frontend.example.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,authorization'

curl -i -X POST http://localhost:8080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"itemId":"demo-123"}'
~~~

The POST example omits auth/CSRF tokens; 401/403 may be the **expected** outcome, not a chain bug. When testing an authenticated POST, use a valid test account/token, include CSRF per the app's mechanism, and avoid exposing secrets in commands or logs.

### 21.3. Comparing Public Path Against Origin

~~~bash
# Via staging gateway/reverse proxy
curl -i https://staging.example.net/api/reports

# Direct to authorized test origin
curl -i http://localhost:8080/api/reports
~~~

If results differ, record:

- `Host`, path/context prefix, scheme, method, and redirects.
- Trace IDs across layers.
- Security chain logs at the origin.
- Gateway authentication/CORS/WAF configuration and rewrite rules.

Do not assume the two commands send equivalent requests: `Host`/scheme/cookies may differ, and the proxy may terminate TLS and rewrite paths. Results are only comparable once those differences are accounted for.

### 21.4. Request Rejected by Firewall Before Chain Selection

~~~bash
curl --path-as-is -i 'http://localhost:8080/api;flag=1/orders'
~~~

In Servlet, unusual paths may be rejected by `StrictHttpFirewall` with `RequestRejectedException`. However, a proxy/container may block it earlier, or behavior may vary by version/config. If no chain marker appears, **that is insufficient evidence** that the API chain failed to match — the request may never have reached chain selection.

## 22. Seven-Step Process to Find the Actual Chain

A repeatable diagnostic workflow:

1. **Identify the failing request.** Record method, full URL, sanitized key headers, presence/absence of cookies/auth/CSRF, and actual response status.
2. **Confirm whether the request reached Spring.** Correlate browser, CDN/WAF, proxy, container, and application logs via correlation ID.
3. **Check the stack type.** Servlet or WebFlux? Main application or Actuator/management context? Which profile/security configuration is active?
4. **Inventory the actually created chain beans** and their `@Order`. Identify fallback chains, chains with specialized matchers, and any ignore rules.
5. **Verify first-match on the real request.** Enable selective TRACE logging or a test-only marker; pay attention to context/servlet path, method, proxy rewrites, and the firewall.
6. **Only after finding the right chain**, inspect authentication entry point, CSRF/CORS, headers, and authorization rules in order; proceed to method security if needed.
7. **Write regression tests** covering the broken route/method, unrelated routes, and public paths; keep intended HTTP protections intact.

~~~mermaid
flowchart TD
    A[Endpoint returns wrong status/header] --> B{Did request reach Spring?}
    B -- No --> C[Browser CSP/CORS, CDN/WAF, proxy, container]
    B -- Yes --> D{Rejected by firewall/container before matching?}
    D -- Yes --> E[Inspect URI/method/header/normalization]
    D -- No --> F[List chains ordered by @Order]
    F --> G{Which first chain matches(request)?}
    G -- None --> H[Check fallback/ignoring and protection gaps]
    G -- Match --> I[Select that chain; do not merge others]
    I --> J[CSRF, CORS, authentication, authorization]
    J --> K[Method security, controller, response]
    K --> L[Regression tests at origin and public path]
~~~

### Distinguishing "No Chain Matched" from "Matched with permitAll"

| State | Do Spring Security Filters Run? | Possible Outcome |
|---|---|---|
| Chain matched, `permitAll()` rule | **Yes** | Public resource, still receives appropriate headers/filters |
| Chain matched, `denyAll()` rule | **Yes** | Denied by authorization |
| No chain matched | No filters from that `FilterChainProxy` | Request may reach controller without Spring Security protections |
| Excluded via `web.ignoring()` (Servlet) | Security filter set skipped per ignore config | Does not automatically receive security headers from Spring Security |
| Rejected by firewall before chain selection | Does not traverse filters of any selected chain | HTTP status from rejection handler/container |
| Browser CSP blocks before sending request | No request reaches backend API | Console violation, not necessarily an API HTTP status |

## 23. Mistakes to Avoid

| Mistake | Why It Is Wrong | Better Approach |
|---|---|---|
| Seeing `requestMatchers("/api/**")` and concluding the API uses that chain | It may only be an authorization rule | Check `securityMatcher` and `@Order` |
| Putting a catch-all fallback chain before the API chain | First-match prevents the API chain from ever running | Order specialized chains first, fallback last |
| Omitting a fallback because the API chain has `anyRequest().denyAll()` | `denyAll()` does not apply outside the chain's scope | Define an explicit fallback chain to protect the whole app |
| Treating 401 or 302 as absolute proof of which chain ran | Custom entry points or proxies can return the same status | Use TRACE/markers and verify the response source |
| Changing user roles when POST is rejected by CSRF filter | The chain may be right while the CSRF token is missing | Check CSRF and test with a valid token control |
| Disabling CSRF/CORS to "test the chain" | Masks bugs and weakens protection | Use valid test requests and observe filters |
| Treating `web.ignoring()` as identical to `permitAll()` | Bypasses security filters rather than just authorization | Prefer `permitAll()` when headers are needed |
| Testing only GET and skipping OPTIONS/POST | Method-dependent matchers can behave differently | Test each actual HTTP method |
| Running MockMvc at origin and assuming production matches | Proxy/CDN/context can alter requests and responses | Test through the public path too |
| Using Servlet `StrictHttpFirewall` to explain Reactive errors | The two stacks process HTTP and security differently | Use WebFlux logs and actual server behavior |
| Leaving security TRACE and token logging on in production | Leaks sensitive data and adds overhead | Use scoped diagnostics, redact secrets, turn off afterward |
| Relying on debug marker headers in production responses | Leaks internal structure | Use instrumentation only in test/staging |
| Listing chain beans without testing request matchers | Having a bean does not mean it gets selected | Test first-match with real requests |

## 24. Comprehensive Practice Lab

**Context:** A Spring Security application has an API area and a web UI. The project wants to protect the API with HTTP Basic/Bearer and the web UI with form login. After deployment, `/api/reports` returns 302, `/api/public/ping` sometimes lacks a CSP header, and `POST /api/orders` returns 403.

### Tasks

1. Create two Servlet `SecurityFilterChain` beans: `@Order(1)` with `securityMatcher("/api/**")` and `@Order(2)` as fallback. In the lab scope, use Basic for the API and form login for the web UI.
2. Intentionally swap the order so the fallback comes first; call `/api/reports` and observe the 401/302 change. Use logs to prove which chain was selected.
3. Add `requestMatchers("/api/admin/**").hasRole("ADMIN")` and test users with `ROLE_USER` and `ROLE_ADMIN`. Distinguish **chain** from **rule**.
4. Create a broken version using only `requestMatchers("/api/**")` inside authorization on the first chain without `securityMatcher`. Explain why that chain can still match every request.
5. Test a route matching no chain when no fallback exists; determine whether security headers or authorization protections are missing.
6. Compare a static route using `permitAll()` against a route using `web.ignoring()` in a test environment. Inspect headers and logs, and do not use ignoring for sensitive routes.
7. Enable `FilterChainProxy` TRACE temporarily or a test-only marker, then record which chain is selected for GET/POST/OPTIONS on the same endpoint.
8. Test POST without a CSRF token and POST with a valid CSRF token; distinguish `CsrfFilter` 403 from authorization 403.
9. Send an unusual request URI in the Servlet lab environment; if the firewall rejects it before matching, verify `RequestRejectedException` rather than inferring from a missing marker.
10. Configure two corresponding Reactive `SecurityWebFilterChain` beans using `ServerHttpSecurity.securityMatcher(...)` and `authorizeExchange(...)`. Use WebTestClient to verify the API differs from form login.
11. Test a scenario where a proxy rewrites `/gateway/api/...` to `/api/...`. Record the request path at each layer and verify which matcher applies.
12. If Actuator runs on a separate management port, identify its actual route, context, and chain. Do not infer them from the main application's chains.
13. Build a results table listing: method/path, environment, expected chain, observed chain, rejecting filter/handler, HTTP status, and remediation.

### Self-Assessment Questions

1. How does Spring Security Servlet handle multiple `SecurityFilterChain` beans when two chains both match the same request?
2. Why can `@Order(1)` on a chain without `securityMatcher` prevent `@Order(2)` from ever being selected?
3. What is the difference between `http.securityMatcher("/api/**")` and `requestMatchers("/api/**").authenticated()`?
4. Does `anyRequest().denyAll()` inside an API chain protect URLs outside that chain's scope?
5. Why is `permitAll()` not equivalent to `web.ignoring()`?
6. When no filter chain appears in logs, what causes should you check before concluding no chain matched?
7. Why is a 302 redirect to `/login` only a clue pointing toward a form-login chain rather than conclusive proof?
8. Do a GET and a POST to the same path necessarily select the same chain?
9. Why must CORS OPTIONS preflight requests be checked separately?
10. Can the HTTP firewall reject a request before a marker filter inside a chain runs?
11. What are the Reactive counterparts to `FilterChainProxy`, `SecurityFilterChain`, and `HttpSecurity`?
12. Why might a mock WebTestClient test fail to reproduce a URL parsing or proxy issue seen on production Netty?
13. When Actuator runs on a separate management port, can you use a main app chain matcher to infer its behavior?
14. Does inspecting the list of chain beans alone confirm which chain processed a specific request?
15. Does a 403 from method-level `@PreAuthorize` automatically mean the wrong HTTP security chain was chosen?
16. How do you verify that after fixing chain order, other routes do not lose CSP, CSRF, CORS, HSTS, or session protections?

## 25. Short Incident Responder Checklist

| Question | Evidence Needed |
|---|---|
| Did the request actually reach Spring? | Correlation ID and gateway/container/app logs |
| Is the stack Servlet or WebFlux? | Web application type and filter infrastructure |
| What chain beans actually exist? | Runtime list of chains, `@Order`, and matchers |
| Which first chain matched the request? | TRACE/matcher observations or test-only marker |
| What path/method did Spring actually receive? | Request URI, context/servlet path or exchange path, proxy rewrites |
| Did the firewall reject before matching? | Rejection exception/handler or server logs |
| Which rule inside the chain applied? | Authorization matchers, roles/authorities, and order |
| Did CSRF/CORS reject before authorization? | CSRF/CORS logs, preflight, and token control test |
| Why 401, 403, 302, or missing headers? | Entry point, denied handler, filters, and proxy response |
| Are there regressions after the fix? | Tests across methods, API/UI/public/admin, origin and public path |

## 26. Key Takeaways

**To diagnose an endpoint properly in Spring Security, find which chain was actually selected before reading authorization rules.** On Servlet, `FilterChainProxy` evaluates `SecurityFilterChain` beans in order; the **first** matching chain handles the request. On Reactive/WebFlux, `WebFilterChainProxy` selects a `SecurityWebFilterChain` by the same principle. `securityMatcher` limits **the scope of the entire chain**, whereas `requestMatchers`/`pathMatchers` inside authorization only control permissions **within the already selected chain**.

Order specialized chains before fallback chains, verify `@Order`, context path, proxy rewrites, and HTTP methods, and distinguish `permitAll()` from `web.ignoring()`. Use selective logging, test-only markers, and MockMvc/WebTestClient tests for hard evidence. Only after identifying the chain should you investigate authentication, authorization, CSRF, CORS, headers, or method security. Within `SPRING_SECURITY_HTTP_PROTECTION`, the goal is to fix the right layer while keeping every other HTTP defense — security headers, CSP, HSTS, HTTP firewall, and session protection — functioning as designed.
