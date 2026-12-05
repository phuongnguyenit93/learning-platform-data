# Lambda DSL for HttpSecurity and ServerHttpSecurity

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Configuring HTTP and browser protection layers with Spring Security's Lambda DSL: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, authentication, authorization, and session protection in **Servlet** and **Reactive** applications.  
> **Version guidance:** Use the Lambda DSL style supported in Spring Security 6.5 and required for Java configuration in Spring Security 7.x. Verify the actual APIs and dependencies of the Spring Security line managed by your Spring Boot version when applying this.

## 1. Learning objectives

After this lesson, you can:

1. Explain the meaning of `Customizer`, `Customizer.withDefaults()`, nested lambdas, and `build()` in Spring Security.
2. Write a `SecurityFilterChain` bean using `HttpSecurity` for **Servlet / Spring MVC** and a `SecurityWebFilterChain` bean using `ServerHttpSecurity` for **Reactive / WebFlux**.
3. Distinguish **filter chain matching scope** from **endpoint authorization rules**, especially when there are multiple chains and `@Order`.
4. Configure CSRF, CORS, CSP, and security headers with the Lambda DSL; explain HSTS, HTTP firewall, and sessions in each stack.
5. Migrate legacy chained syntax using `.and()` to the Lambda DSL, avoiding errors when upgrading Spring Security 6 → 7.
6. Test attack scenarios and diagnose 401/403 errors, CORS errors, missing headers, and requests bypassing the filter chain.

## 2. What is the Lambda DSL and why does Spring Security use it?

### 2.1. Core idea

A **DSL (Domain-Specific Language)** is a way to structure an API so security policies are expressed as readable command groups. The **Lambda DSL** uses Java lambdas to configure each group:

```java
http
    .authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/public/**").permitAll()
        .anyRequest().authenticated()
    )
    .csrf(Customizer.withDefaults())
    .formLogin(Customizer.withDefaults());
```

Here:

- `http` is the **Servlet** security configuration builder.
- `authorizeHttpRequests(...)` opens the **authorization** section and accepts a lambda that configures matchers/rules.
- `csrf(...)` configures CSRF protection; `Customizer.withDefaults()` uses the component's default configuration.
- `formLogin(...)` enables/configures form-based login.
- After each `http.someFeature(lambda)` call, the API returns the `HttpSecurity` object so you can continue configuring another group; therefore **`.and()` is not needed**.
- Finally, `http.build()` builds the `SecurityFilterChain` that Spring Security uses when handling requests.

`ServerHttpSecurity` uses the same configuration **style**, though the APIs and return types differ:

```java
http
    .authorizeExchange(exchanges -> exchanges
        .pathMatchers("/public/**").permitAll()
        .anyExchange().authenticated()
    )
    .csrf(Customizer.withDefaults())
    .httpBasic(Customizer.withDefaults());
```

Note: these are **Java lambdas**, not the Kotlin DSL. Kotlin has its own DSL syntax, although the grouping concept is similar.

### 2.2. Legacy Chained DSL vs. modern Lambda DSL

The **legacy style** appeared in many Spring Security 5 guides:

```java
http
    .authorizeHttpRequests()
        .anyRequest().authenticated()
        .and()
    .formLogin()
        .and()
    .httpBasic();
```

**Recommended Lambda DSL style:**

```java
import org.springframework.security.config.Customizer;

http
    .authorizeHttpRequests(authorize -> authorize
        .anyRequest().authenticated()
    )
    .formLogin(Customizer.withDefaults())
    .httpBasic(Customizer.withDefaults());
```

Starting in Spring Security 7, the non-lambda configuration style on `HttpSecurity` is removed; applications still using `authorizeHttpRequests().and()` or zero-argument `formLogin()` will need to migrate. The Lambda DSL has already been supported in earlier lines, so syntax migration should be completed **before** a major upgrade. The "zero-argument" calls and `.and()` chaining are **configuration syntax** issues—they do not automatically mean the underlying feature was removed from Spring Security.

| Need | Recommended Lambda DSL | What to avoid |
| --- | --- | --- |
| Servlet URL rules | `authorizeHttpRequests(a -> a.anyRequest().authenticated())` | `authorizeHttpRequests().anyRequest()...and()` |
| Reactive URL rules | `authorizeExchange(a -> a.anyExchange().authenticated())` | Using `authorizeHttpRequests` on `ServerHttpSecurity` |
| Enable feature with defaults | `httpBasic(Customizer.withDefaults())` | Zero-arg `httpBasic()` in Security 7 |
| Specific customization | `csrf(csrf -> csrf.ignoringRequestMatchers(...))` | Keeping the old DSL style and chaining `and()` |
| Intentional disable | `csrf(csrf -> csrf.disable())` | Disabling CSRF globally just to make POST 403 go away |
| Build chain | `return http.build();` | Forgetting to register a `SecurityFilterChain` / `SecurityWebFilterChain` bean |

### 2.3. Three easily confused uses of `Customizer`

```java
// 1) Configure a feature with defaults
http.httpBasic(Customizer.withDefaults());

// 2) Configure a feature with custom settings
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("default-src 'self'; object-src 'none'")
    )
);

// 3) Intentional disable (only when justified by security analysis)
http.csrf(csrf -> csrf.disable());
```

`Customizer.withDefaults()` is shorthand for an empty lambda `feature -> {}`. It does **not** mean "turn on every security mechanism" or "auto-generate a CSP policy". You must examine the defaults of **each feature** and the configuration of **each filter chain**. For instance, CSRF is typically enabled by default for web applications, whereas CSP cannot have a single policy suitable for every application, so Spring Security does not set a CSP on its own.

Similarly, `.disable()` disables the **feature being configured**. `http.csrf(csrf -> csrf.disable())` turns off CSRF; `http.headers(headers -> headers.disable())` turns off the security headers managed by Spring Security. A small `disable()` call can have a very large security impact.

## 3. Servlet and Reactive models: similar syntax, different infrastructure

```text
Servlet / Spring MVC                    Reactive / Spring WebFlux
--------------------                    --------------------------
HTTP request                            HTTP request
    |                                       |
Servlet Filter / FilterChainProxy        WebFilter / WebFilterChainProxy
    |                                       |
SecurityFilterChain                     SecurityWebFilterChain
    |                                       |
HttpSecurity                             ServerHttpSecurity
    |                                       |
authorizeHttpRequests                    authorizeExchange
    |                                       |
HttpServletRequest / HttpSession         ServerWebExchange / WebSession
    |                                       |
Controller MVC                           Handler / Controller WebFlux
```

| Concept | Servlet | Reactive |
| --- | --- | --- |
| Configuration entry point | `HttpSecurity` | `ServerHttpSecurity` |
| Returned bean | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Standalone security annotation | `@EnableWebSecurity` | `@EnableWebFluxSecurity` |
| URL rules | `authorizeHttpRequests` + `requestMatchers` | `authorizeExchange` + `pathMatchers` |
| Chain selection | `securityMatcher(...)` | `securityMatcher(ServerWebExchangeMatcher)` |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` |
| Context/session storage | `HttpSession` and Servlet `SecurityContextRepository` | `WebSession` and `ServerSecurityContextRepository` |
| Testing | `MockMvc` + Spring Security test | `WebTestClient` + Spring Security test |

**Do not copy Servlet code verbatim into Reactive.** Both classes expose `csrf`, `cors`, `headers`, and `httpBasic`, but their configurer, matcher, and session repository types do not match. A Spring Boot application can have both Web MVC and WebFlux libraries on the classpath; verify which web application type Boot actually selects rather than assuming both configurations run together.

## 4. Full Servlet configuration with `HttpSecurity`

Scenario: a Spring MVC application has public pages `/public/**`, an admin area `/admin/**`, and remaining URLs requiring login. The app uses cookies/sessions and receives requests from frontend `https://app.example.com`; we keep CSRF, integrate CORS, and add a CSP.

### 4.1. Declaring `SecurityFilterChain`

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;

@Configuration
@EnableWebSecurity
public class ServletHttpProtectionConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**", "/error").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutSuccessUrl("/login?logout")
            );

        return http.build();
    }
}
```

Reading the configuration in order:

1. `authorizeHttpRequests` permits `/public/**` and `/error`, requires the ADMIN role for `/admin/**`, and requires authentication for everything else.
2. `cors` enables integration with a CORS policy source **if present**; it does not permit arbitrary origins by itself.
3. `csrf` keeps the default CSRF mechanism. With forms and session cookies, state-changing requests require a valid CSRF token.
4. `headers` adds CSP. Other default headers such as `X-Content-Type-Options`, `X-Frame-Options`, cache control, and HSTS (for HTTPS) continue to be handled according to Spring Security's header defaults.
5. `formLogin` enables the form login flow; `logout` customizes the redirect URL after logout.
6. `build()` finalizes the configuration into a filter chain used by Spring Security at runtime.

**The code above needs real authentication infrastructure.** In exercises, you can configure a `UserDetailsService` for mock users; production needs a proper identity source, password encoder, and session policy. For the `ADMIN` role, Spring Security matches an authority with the `ROLE_ADMIN` prefix by default.

### 4.2. CORS requires a policy source: Servlet example

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", cors);
    return source;
}
```

Place this method in the same `@Configuration` class or another `@Configuration` class. A frontend making cross-origin calls with cookies must configure `credentials` on **both browser and server**, and is subject to `SameSite` cookie rules and HTTPS requirements. Do not use wildcard `*` in `Access-Control-Allow-Origin` when `allowCredentials=true`.

Spring MVC has its own CORS mechanism; when no policy source bean is defined, Spring Security can integrate CORS configuration from MVC. If there are multiple configuration sources or multiple `SecurityFilterChain` beans, explicitly specify which source serves which chain rather than relying on auto-detection.

### 4.3. Disabling CSRF for a single endpoint only

An external webhook without cookies/sessions may authenticate using a request signature. Once you **have confirmed** an independent authentication source and threat model, you can exclude that exact webhook path from CSRF checks:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/provider")
);
```

This is a **conditional exception**, not a guarantee that the webhook is automatically safe. The webhook must verify signatures/HMAC, timestamps, or replay protection. `ignoringRequestMatchers` only alters **CSRF** checks, not authorization; `authorizeHttpRequests` and related authentication layers must still be properly designed.

Do not apply `csrf(csrf -> csrf.disable())` across the entire application just because one API returns 403. For apps using session cookies or authentication credentials automatically sent by browsers, disabling CSRF can expose cross-site request forgery vulnerabilities.

## 5. Full Reactive configuration with `ServerHttpSecurity`

Equivalent scenario, but running **Spring WebFlux**. Replace Servlet APIs with Reactive APIs:

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveHttpProtectionConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public/**", "/error").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

Similarities to Servlet: each configuration group uses a lambda, taking `Customizer.withDefaults()` or a custom lambda; `build()` creates the chain; authorization, CSRF, CORS, and headers are configured.

Differences: authorization uses `authorizeExchange`/`pathMatchers`/`anyExchange`, the bean is `SecurityWebFilterChain`, and the request context is `ServerWebExchange`. The example uses `httpBasic` to keep the illustration simple; if the UI has form login, use `formLogin(Customizer.withDefaults())` and verify the appropriate WebSession/CSRF setup.

### 5.1. CORS source from the Reactive package

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", cors);
    return source;
}
```

The easiest mistake is that `UrlBasedCorsConfigurationSource` has **two classes with the same name in two packages**:

- Servlet: `org.springframework.web.cors.UrlBasedCorsConfigurationSource`.
- Reactive: `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`.

On Reactive, `ServerHttpSecurity.cors(...)` uses the `CorsConfigurationSource` from the reactive package. CORS preflight must be handled before authentication because `OPTIONS` preflight requests typically carry no session cookie. Without a valid CORS source, merely adding `.cors(Customizer.withDefaults())` does not create the desired allowlist.

### 5.2. Reactive CSRF and sessions

WebFlux uses `WebSession` and `ServerSecurityContextRepository` implementations, not Servlet's `HttpSession`/`HttpSessionSecurityContextRepository`. By default, CSRF protection still matters for state-changing requests coming from a **browser**.

A pure bearer-token API that does not rely on credentials automatically attached by browsers can re-evaluate its CSRF requirements according to its threat model. Conversely, being "Reactive" or "stateless" is **not** by itself a reason to disable CSRF if the frontend still uses cookie-based authentication.

If an API enables `httpBasic` and is called directly from a browser, keep in mind that some user agents automatically re-send Basic authentication credentials; do not assume by default that such an API is immune to CSRF.

## 6. Distinguishing `securityMatcher` from `requestMatchers`/`pathMatchers`

This is a mistake that involves both syntax and potential **filter-chain bypass** vulnerabilities.

**`securityMatcher` determines whether a filter chain is selected to handle a request.**  
**`requestMatchers` (Servlet) / `pathMatchers` (Reactive) determine access rules for requests _already belonging to that chain_.**

```text
Request GET /api/admin
        |
        v
Chain #1: securityMatcher("/api/**") ?
        | yes
        v
Chain #1: authorizeHttpRequests(...)
        | /api/admin -> hasRole("ADMIN")
        v
Authorized / 401 / 403

If Chain #1 does not match -> check Chain #2 -> ...
If no chain matches -> the request is not protected by Spring Security.
```

### 6.1. Servlet: two ordered `SecurityFilterChain` beans

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MultipleServletChains {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/", "/login").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());
        return http.build();
    }
}
```

`@Order(1)` ensures the API chain is evaluated first. The `web` chain has no `securityMatcher`, so by default it matches all **remaining** requests. In this example, the default CSRF/headers behavior of each chain still needs to be checked against application requirements; for consistent CORS and CSP, apply them to the appropriate chains.

**Pitfall 1 — login/logout URLs:** if there is only a `securityMatcher("/api/**")` chain and `formLogin` is enabled on that chain, the `/login` endpoint provided by the filter may **not fall inside the matcher** and will not behave as expected. Provide an appropriate chain or customize the login URL so it is within the chain's scope.

**Pitfall 2 — mistaking `permitAll` for bypassing Security:** `permitAll()` permits access under the authorization rule, but the request still passes through the filter chain to receive headers, CSRF (where applicable), logging, etc. "No chain matches" is a different case and can let requests pass without Spring Security protection.

**Pitfall 3 — rule ordering:** placing a broad matcher first can shadow a narrower matcher after it. For example, `requestMatchers("/**").permitAll()` before `requestMatchers("/admin/**").hasRole("ADMIN")` defeats the admin protection rule.

### 6.2. Reactive: using `ServerWebExchangeMatcher`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain reactiveApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/**")
        )
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/public/**").permitAll()
            .anyExchange().authenticated()
        )
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
SecurityWebFilterChain reactiveFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated()
        )
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

Place these two beans in a `@Configuration` class annotated with `@EnableWebFluxSecurity` (or equivalent application configuration). Chain selection likewise relies on matchers and `@Order`; only one matching `SecurityWebFilterChain` is chosen per exchange.

## 7. HTTP protection layers in the Lambda DSL

### 7.1. CSRF: configuring appropriately for how clients authenticate

**Goal:** prevent external websites from exploiting cookies/credentials automatically attached by the browser to perform state-changing actions on a user's behalf.

| Scenario | Approach |
| --- | --- |
| Web MVC with sessions, form POSTs, login cookies | Keep default CSRF; include token in forms/headers |
| WebFlux with cookies and JSON POSTs | Keep CSRF; expose token so the frontend sends it in a header |
| Bearer-token API sent explicitly in `Authorization` header, no cookies | Can evaluate CSRF exemption based on threat model and real auth mechanism |
| Webhook with HMAC signature and no cookies | Consider narrow `ignoringRequestMatchers` (Servlet) or equivalent Reactive exclusion matcher |
| HTTP 403 on POST | Inspect CSRF token, authentication, and authorization before altering security config |

Do not conclude "REST APIs don't need CSRF" from the protocol style alone. A REST endpoint called from a browser with session cookies can still be vulnerable to CSRF.

### 7.2. CORS: cross-origin access and processing order

CORS is a policy enforced by the **browser** to control cross-origin access; Spring Security helps emit the appropriate CORS headers. When using cross-origin cookies, the allowlist must be tight and credentials must be enabled deliberately.

Example preflight check:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

A valid response for an allowed origin includes `Access-Control-Allow-Origin: https://app.example.com`, `Access-Control-Allow-Methods`, and the corresponding headers. The response for `https://attacker.example` must **not** grant access to that origin. Verify with real requests, not merely by checking that `.cors(...)` appears in code.

**CORS does not replace authorization or CSRF.** Even when the browser blocks JavaScript from reading a response, certain requests can still reach the server; CSRF policies continue to serve their own purpose.

### 7.3. Security headers, CSP, and HSTS

The Lambda DSL lets you add CSP inside the `headers` group:

```java
// Both HttpSecurity and ServerHttpSecurity follow a similar style:
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        )
    )
);
```

This sample policy works well for simple pages that only load same-origin content; applications using CDNs, nonces, inline scripts, or legitimate iframes must design their own policy. Before enforcing in production, you can use **CSP Report-Only** to observe violations.

Spring Security includes default security headers, but **does not set a default CSP**. The `Strict-Transport-Security` (HSTS) header only applies when clients connect over **HTTPS**; when TLS terminates at a reverse proxy, verify forwarded headers, proxy trust, and responses observed from the user side.

Do not enable `includeSubDomains`/`preload` casually before confirming every subdomain properly serves HTTPS. Although the Lambda DSL syntax is concise, HSTS decisions have long-lasting operational consequences.

### 7.4. HTTP firewall: distinct from access control

In Servlet apps, `StrictHttpFirewall` (typically used by default in Spring Security) screens malformed request structures before authorization matchers run. Typical cases include URLs containing semicolons/delimiters, unusual path encodings, or suspicious patterns.

Do not respond to `RequestRejectedException` by loosening the firewall across the board (e.g., "allow all semicolons") without identifying the source of the abnormal URL. Check routing, reverse proxies, the Servlet container, and how the frontend encodes URLs; only relax rules for specifically risk-assessed cases.

Reactive has its own firewall/exchange matcher infrastructure; do not copy Servlet's `StrictHttpFirewall` into `ServerHttpSecurity`. Testing unusual URLs against the **right web stack** catches behavioral differences during version upgrades.

### 7.5. Session, logout, and security state

In Servlet apps, session handling can be configured with `sessionManagement`:

```java
import org.springframework.security.config.http.SessionCreationPolicy;

// Only for standalone APIs that do not authenticate via cookies/sessions:
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
);
```

`STATELESS` means Spring Security will not create or read an `HttpSession` to obtain the `SecurityContext` for that API model; it does **not** automatically guarantee that no other application component creates sessions or cookies. For UI apps with form login, mechanically applying `STATELESS` can prevent login state from persisting.

Reactive uses `WebSession` and `ServerSecurityContextRepository`. If designing a bearer-token model that does not store context in a session, select an appropriate repository/authentication design; do not use Servlet's `SessionCreationPolicy` inside `ServerHttpSecurity`.

After DSL changes, test **that logout clears authentication state**, session fixation protection, `Secure`/`HttpOnly`/`SameSite` cookie attributes, timeouts, remember-me, and multi-device behavior according to product requirements. Never treat a clean build as proof that session protection remains intact.

## 8. Example of migrating an existing configuration to the Lambda DSL

Suppose you have legacy code:

```java
// Legacy style, for migration example only
http
    .authorizeHttpRequests()
        .requestMatchers("/health").permitAll()
        .anyRequest().authenticated()
        .and()
    .csrf()
        .and()
    .headers()
        .frameOptions().sameOrigin()
        .and()
        .and()
    .formLogin();
```

Equivalent Lambda DSL version preserving the same **intent**:

```java
http
    .authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/health").permitAll()
        .anyRequest().authenticated()
    )
    .csrf(Customizer.withDefaults())
    .headers(headers -> headers
        .frameOptions(frameOptions -> frameOptions.sameOrigin())
    )
    .formLogin(Customizer.withDefaults());
```

Practical conversion steps:

1. Locate all legacy calls: `.authorizeHttpRequests()`, `.formLogin()`, `.httpBasic()`, `.csrf()`, `.headers()`, and `.and()`.
2. Replace them with overloads accepting lambdas or `Customizer.withDefaults()`, preserving prior configuration values.
3. Check for methods or configurer types that changed between majors (e.g., request matcher, path matcher, Jackson/session integration).
4. Confirm the right chain type: `SecurityFilterChain` for Servlet, `SecurityWebFilterChain` for Reactive.
5. Inspect Spring Security startup logs and run real HTTP tests, especially for malformed requests, CSRF, CORS, and headers.

Regarding `frameOptions().sameOrigin()`, do not assume "switching syntax automatically makes the iframe policy stronger." `SAMEORIGIN` allows embedding in same-origin iframes; if the application does not need that, consider `DENY` or a suitable CSP `frame-ancestors` policy.

## 9. Testing the Lambda DSL: proving security behavior

Reading a configuration snippet is not enough to confirm the filter chain protects requests as intended. You must test **both allowed paths and blocked paths**.

### 9.1. Essential test matrix

| Scenario | Example request | Expectation |
| --- | --- | --- |
| Public endpoint | GET `/public/ping`, unauthenticated | Permitted, endpoint exists |
| Private endpoint | GET `/account`, unauthenticated | 401 or login redirect depending on entry point |
| Admin endpoint | GET `/admin/reports`, user without ADMIN role | 403 when authenticated but lacking privilege |
| CSRF failure | POST `/submit` with session, missing token | 403 (after authentication) |
| Valid CSRF | POST `/submit` with session, valid token | Passes CSRF check and proceeds to authorization |
| Valid CORS | OPTIONS `/api/**` from allowlisted origin | Preflight returns expected CORS headers |
| Rejected CORS | OPTIONS from non-allowlisted origin | Does not grant CORS access to that origin |
| CSP | GET HTML page | Contains CSP header as designed |
| HSTS | GET HTTPS via public proxy | HSTS header matches policy |
| Firewall | URL with abnormal encoding/path | Rejected or controlled normalization |
| Multiple chains | URL under `/api/**` and URL outside `/api/**` | Hits the intended chain; no permission leakage |
| Session/logout | Login → request → logout → request | Session/context properly invalidated |

Whether the result is "401 or redirect" depends on `httpBasic`, `formLogin`, `exceptionHandling`, and the client's `Accept` header. Likewise, a 403 from authorization and a 403 from CSRF have different causes; inspect logs/exceptions before editing the config.

### 9.2. Servlet: testing CSRF with `MockMvc`

With `MockMvc` configured with `springSecurity()`, assuming a `POST /submit` endpoint that only requires a logged-in user and returns HTTP 200 on success:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserPostNeedsCsrfToken() throws Exception {
    mvc.perform(post("/submit").with(user("alice")))
       .andExpect(status().isForbidden());

    mvc.perform(post("/submit").with(user("alice")).with(csrf()))
       .andExpect(status().isOk());
}
```

This snippet is the body of a test that already has `MockMvc mvc`, fixtures, and a suitable controller. `with(user(...))` only mocks the principal in tests; `with(csrf())` attaches a valid token. To test an invalid token, use `with(csrf().useInvalidToken())`. If the endpoint returns 201/204, adjust the status expectation to match the real HTTP contract.

### 9.3. Reactive: testing with `WebTestClient`

With `WebTestClient` bound to the `ApplicationContext` and configured with `springSecurity()`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactivePostNeedsCsrfToken() {
    client.mutateWith(mockUser("alice"))
        .post().uri("/submit")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/submit")
        .exchange()
        .expectStatus().isOk();
}
```

To build a test client per Spring Security documentation:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

This example assumes the Reactive app has a `POST /submit` endpoint and the mocked user is authorized. If calling a remote server over real HTTP, `mockUser()` does not become a login session on the remote server; use real authentication or a bind-to-context test setup.

### 9.4. Testing CORS and headers with real requests

You can verify at the HTTP level:

```bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"

curl -i "https://app.example.com/"  # check CSP and HSTS over HTTPS
```

Repeat the preflight with a disallowed origin and verify the server does not emit `Access-Control-Allow-Origin` for that origin. For HSTS, test against the public URL behind the proxy/TLS; plain HTTP requests to an internal backend port may not emit HSTS even when production is configured properly.

## 10. Troubleshooting common Lambda DSL issues

### Issue 1: `Cannot resolve method and()` or compile errors after upgrading Spring Security

**Common cause:** code uses the old chained API after moving to a version requiring the Lambda DSL; or Servlet methods are called on a Reactive builder.

**Fix:** convert each group to `http.authorizeHttpRequests(a -> ...)`, `http.formLogin(Customizer.withDefaults())`, etc.; remove `.and()` and check whether `http` is `HttpSecurity` or `ServerHttpSecurity`.

### Issue 2: Added `cors(Customizer.withDefaults())`, but preflight still returns 401/403

**Possible causes:** no `CorsConfigurationSource` from the right package, mismatched origin/method/headers, ambiguity from multiple sources, a proxy blocking `OPTIONS` before Spring Security, or CORS ordering issues.

**Fix:** test preflight with `Origin` and `Access-Control-Request-Method`, inspect response CORS headers, and check which chain was matched. On Servlet/WebFlux, use the right CORS source as shown in sections 4.2/5.1.

### Issue 3: GET succeeds, but POST returns 403

**Possible causes:** missing CSRF token, token tied to a stale session, cookies not passing through the proxy, or insufficient user permissions.

**Fix:** test with valid and invalid tokens; inspect CSRF and authorization exceptions; review session cookies, HTTPS, and `SameSite`. Only adjust `csrf` after confirming the threat model.

### Issue 4: `/admin` is reachable despite `hasRole("ADMIN")`

**Possible causes:** a higher-priority chain has an overly broad matcher; another chain ends with `permitAll`; or the request matches **no** chain at all.

**Fix:** list all chain beans and `@Order` values, compare `securityMatcher` against internal authorization matchers, and test edge-case URLs including slashes and encoded paths. Add a fallback chain covering remaining URLs.

### Issue 5: CSP is configured, but the header does not appear

**Possible causes:** the request hit another chain, `headers` was disabled, CSP was configured in a non-matching branch, or a proxy/cache served a cached response.

**Fix:** inspect the matched chain, the response at the public endpoint, caches/proxies, and exact `Content-Security-Policy` or `Content-Security-Policy-Report-Only` headers. Do not assume Spring Security generates a CSP automatically when `headers` is enabled.

### Issue 6: Switching an API to `STATELESS` causes logged-in users to be treated as unauthenticated

**Possible causes:** a policy that skips `HttpSession` for `SecurityContext` is incompatible with the deployed form-login flow.

**Fix:** separate browser-session apps from bearer-token APIs; design the authentication/context repository for the right stack; test login, logout, timeout, and cookie behavior.

## 11. Practice exercises with completion criteria

**Exercise 1 — Convert legacy syntax.** Convert the following snippet to the Lambda DSL:

```java
http
    .authorizeHttpRequests()
        .requestMatchers("/docs/**").permitAll()
        .anyRequest().hasRole("USER")
        .and()
    .httpBasic()
        .and()
    .csrf();
```

**Requirements:** do not use `.and()`, keep `/docs/**` publicly accessible, and require USER for everything else. Note clearly that permitting public docs does **not** mean disabling CSRF globally.

**Sample solution:**

```java
http
    .authorizeHttpRequests(a -> a
        .requestMatchers("/docs/**").permitAll()
        .anyRequest().hasRole("USER")
    )
    .httpBasic(Customizer.withDefaults())
    .csrf(Customizer.withDefaults());
```

**Exercise 2 — Two stacks, one policy.** Build two independent applications (Servlet and Reactive) with `/health` public, `/admin/**` restricted to ADMIN, and all other routes requiring authentication. Add CSP `default-src 'self'; object-src 'none'` and CORS for a single HTTPS origin. Use `MockMvc` and `WebTestClient` to prove equivalent behavior.

**Exercise 3 — Find the chain bypass.** An application has only a `securityMatcher("/api/**")` chain and no other chain. The `/admin/reports` endpoint is not under `/api/**`. Explain whether `anyRequest().authenticated()` inside the API chain protects the admin endpoint, and provide a fallback chain configuration.

**Exercise 4 — Investigate a post-upgrade 403.** Browser POST requests using session cookies suddenly return 403 after migrating to the Lambda DSL. Design at least three independent checks to distinguish CSRF, CORS, and authorization; do not resolve it by turning off CSRF or CORS.

## 12. Pre-production checklist for the Lambda DSL

- [ ] Confirm resolved Spring Boot/Spring Security versions and complete legacy API migrations per the migration guide.
- [ ] Choose the right `HttpSecurity`/`SecurityFilterChain` or `ServerHttpSecurity`/`SecurityWebFilterChain`.
- [ ] No remaining `.and()` calls or removed zero-argument configuration methods.
- [ ] Fully understand `Customizer.withDefaults()`, any `disable()` calls, and security exceptions.
- [ ] Verify `@Order`, `securityMatcher`, and authorization matchers; include an appropriate fallback chain.
- [ ] Ensure CSRF works for browser requests using automatic credentials; keep exceptions narrow with dedicated authentication.
- [ ] Verify CORS responds properly to preflights for allowed origins and denies unknown origins.
- [ ] Test CSP/headers/HSTS over real HTTPS, accounting for reverse proxies.
- [ ] Test unusual URL encodings, the firewall, and session/logout after migration.
- [ ] Keep tests for 401/403 and login redirects so security behavior does not shift unintentionally.

## Official references

1. [Spring Security: Configuration Migrations, Lambda DSL](https://docs.spring.io/spring-security/reference/6.5/migration-7/configuration.html) — rationale for lambdas, using `Customizer.withDefaults()`, replacing `.and()`, and Spring Security 7 requirements.
2. [Spring Security: Servlet Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html) — `SecurityFilterChain` beans, multiple chains, distinguishing `securityMatcher` and `requestMatchers`.
3. [Spring Security: WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`, `SecurityWebFilterChain`, multiple chains, and Reactive customization.
4. [Spring Security: Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — CORS sources and preflight processing order.
5. [Spring Security: Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) and [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — protecting state-changing requests, tokens, and exceptions.
6. [Spring Security: Servlet Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) and [Reactive Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — security headers, CSP, and HSTS.
7. [Spring Security: Servlet MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html), [Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html), and [Reactive CSRF Test](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — testing configuration effectiveness.

**Self-assessment question:** "How does `csrf(Customizer.withDefaults())` differ from `csrf(csrf -> csrf.disable())`? Why does `securityMatcher("/api/**")` fail to protect `/admin/**` even when it contains `anyRequest().authenticated()`? Which APIs must change when translating a Servlet configuration to Reactive?"
