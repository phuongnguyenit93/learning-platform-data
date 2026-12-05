# Separating Shared Configuration from Servlet- or Reactive-Specific Parts

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Structuring HTTP and browser protection configuration in Spring Security into **shared policy** and **web-stack-specific adapters**. Mechanisms covered include CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, authentication, and authorization for both Servlet/Spring MVC and Reactive/WebFlux.  
> **Reference date:** 2026-11-26; Java examples use the Lambda DSL, matching the style of Spring Security 6.5/7.x. When copying into an application, verify the actual APIs, packages, and configuration for your Spring Boot/Spring Security version.

## 1. Why separate the two parts of configuration?

An organization runs two services:

- **Service A:** Spring MVC/Servlet, using login cookies, synchronous controllers, `SecurityFilterChain`.
- **Service B:** Spring WebFlux/Reactive, using `WebSession` or tokens by design, non-blocking handlers, `SecurityWebFilterChain`.

Both require the same policies: public URLs must stay public; `/admin/**` requires the ADMIN role; only the `https://app.example.com` frontend may call APIs from a browser; HTML content must carry a CSP; cookie-backed requests must not skip CSRF; HTTPS requires HSTS; and sessions must be managed safely.

If you copy an `HttpSecurity` class directly from MVC into WebFlux, the project will use the wrong APIs or produce configs that look similar yet fail to take effect. If you build a single "shared security layer" touching both `HttpSecurity` and `ServerHttpSecurity`, that layer is forced to depend on both stacks, becomes hard to test, and easily registers inappropriate beans for the runtime environment.

**Sustainable structure:** split into **shared security decisions** (*what*) and **per-HTTP-stack enforcement** (*how*).

```text
                      SHARED DECISIONS
       +---------------------------------------------+
       | Allowed origins, CSP directives             |
       | Public/admin URL intent, roles/authorities  |
       | Browser-session policy, HTTPS requirements  |
       | Threat model and test criteria              |
       +----------------------+----------------------+
                              |
                   Pure Java policy object
                              |
                 +------------+------------+
                 |                         |
                 v                         v
          SERVLET ADAPTER             REACTIVE ADAPTER
       HttpSecurity                   ServerHttpSecurity
       SecurityFilterChain            SecurityWebFilterChain
       RequestMatcher                 ServerWebExchangeMatcher
       CsrfTokenRepository            ServerCsrfTokenRepository
       Servlet CorsSource             Reactive CorsSource
       HttpSession                    WebSession
       HttpFirewall                   ServerWebExchangeFirewall
                 |                         |
                 v                         v
          MockMvc / HTTP test          WebTestClient / HTTP test
                 +------------+------------+
                              |
                    SAME SECURITY CONTRACT
```

### What learners should achieve

1. Identify which components can share **values and decisions**, and which must have **separate implementations**.
2. Define a pure Java policy for origins, CSP, URLs, and permissions; apply it to `HttpSecurity` or `ServerHttpSecurity`.
3. Configure the right `SecurityFilterChain`/`SecurityWebFilterChain` and CORS source beans for each stack.
4. Explain why CSRF repositories, session repositories, HTTP firewalls, and authentication managers are not interchangeable.
5. Test **equivalent behavior** even though the two stacks differ in HTTP statuses, entry points, and session storage.
6. Avoid configuration drift when upgrading Spring Security or extracting an MVC service into a WebFlux service.

## 2. Boundary table: what to share vs. what to separate

| Aspect | Can be shared | Must stay in Servlet/Reactive adapter |
| --- | --- | --- |
| Access control | `ADMIN` role, deny-by-default principle, public business URLs | `authorizeHttpRequests`/`requestMatchers` vs. `authorizeExchange`/`pathMatchers` |
| Security chain scope | Intent to protect all endpoints; web/API grouping | `SecurityFilterChain`/`RequestMatcher` vs. `SecurityWebFilterChain`/`ServerWebExchangeMatcher` |
| CORS | Allowed origins, methods, headers, whether credentials are allowed | `org.springframework.web.cors.UrlBasedCorsConfigurationSource` vs. `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` |
| CSRF | Decision to keep CSRF for clients using automatic credentials | `CsrfFilter`/`HttpSessionCsrfTokenRepository` vs. `CsrfWebFilter`/`WebSessionServerCsrfTokenRepository` |
| CSP / headers | CSP directive string, clickjacking/cache/mime-sniffing goals | Header configurers of `HttpSecurity` and `ServerHttpSecurity` |
| HSTS / HTTPS | HTTPS requirement, HSTS duration, subdomain scope | Header writing/redirects and proxy integration per stack |
| Identity | User model, roles/permissions, password hashing rules | `UserDetailsService`/`AuthenticationManager` vs. `ReactiveUserDetailsService`/`ReactiveAuthenticationManager` |
| Session | Timeout rules, logout, no session reuse after privilege change | `HttpSession`/`SecurityContextRepository` vs. `WebSession`/`ServerSecurityContextRepository` |
| HTTP firewall | Policy to reject dangerous URLs and avoid loose URL parsing | `StrictHttpFirewall` vs. `StrictServerWebExchangeFirewall` |
| Testing | List of public/admin/CSRF/CORS/CSP/HSTS scenarios | `MockMvc` vs. `WebTestClient`; both need real HTTPS/proxy tests |

**Practical rule:** Share **policy data, authority names, and security contracts**; share framework code only when it genuinely does not depend on request handling. Never create a `SecurityFilterChain` expecting WebFlux to use it, or treat `HttpSessionCsrfTokenRepository` as a Reactive repository.

## 3. Designing a web-stack-independent shared policy

A clean approach places stable decisions into a Java class that does not import `jakarta.servlet.*`, `org.springframework.security.web.*`, or `org.springframework.web.server.*`.

### 3.1. `BrowserProtectionPolicy`: a Java 17 record

```java
package com.example.security.policy;

import java.util.List;
import java.util.Objects;

public record BrowserProtectionPolicy(
        List<String> allowedOrigins,
        List<String> allowedCorsMethods,
        List<String> allowedCorsHeaders,
        boolean allowCredentials,
        String publicPath,
        String adminPath,
        String adminRole,
        String cspDirectives) {

    public BrowserProtectionPolicy {
        allowedOrigins = List.copyOf(
            Objects.requireNonNull(allowedOrigins));
        allowedCorsMethods = List.copyOf(
            Objects.requireNonNull(allowedCorsMethods));
        allowedCorsHeaders = List.copyOf(
            Objects.requireNonNull(allowedCorsHeaders));
        Objects.requireNonNull(publicPath);
        Objects.requireNonNull(adminPath);
        Objects.requireNonNull(adminRole);
        Objects.requireNonNull(cspDirectives);
    }
}
```

This is a **policy** model, not a filter. Java `record` requires Java 16+; the examples target Spring Boot 3/4 on Java 17+. List fields are copied with `List.copyOf` so Servlet/Reactive configs cannot accidentally mutate shared inputs when constructing CORS sources.

### 3.2. Producing the same policy data in each application

```java
package com.example.security.policy;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SharedPolicyConfiguration {

    @Bean
    BrowserProtectionPolicy browserProtectionPolicy() {
        return new BrowserProtectionPolicy(
            List.of("https://app.example.com"),
            List.of("GET", "POST", "PUT", "DELETE"),
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"),
            true,
            "/public/**",
            "/admin/**",
            "ADMIN",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        );
    }
}
```

In real environments, load `allowedOrigins` and configuration values from validated properties instead of hardcoding them. Never echo arbitrary request origins into `Access-Control-Allow-Origin`, and never combine wildcard `*` with `allowCredentials=true`.

**Note:** `publicPath`/`adminPath` strings only represent **application intent** when both systems share the same URL layout. Servlet 7 may use `PathPatternRequestMatcher` and a custom servlet path; Reactive uses `ServerWebExchangeMatcher`. If routes differ, store *route identifiers or permission contracts* in the shared model and map them to concrete paths in each adapter. Never assume every pattern has identical semantics in both parsers.

### 3.3. What should NOT go into this record

Do not add fields of type `HttpSecurity`, `ServerHttpSecurity`, `CsrfTokenRepository`, `CorsConfigurationSource`, `SecurityFilterChain`, or session objects. Those are stack-specific infrastructure APIs whose lifecycles are usually managed by Spring. A "shared" configuration importing both Spring MVC and WebFlux easily leads to code that only works silently in one application type.

Also avoid turning a policy object into a bag of switches like `disableCsrf`, `ignoreEverything`, or `allowAllCors` merely to unify syntax. Risky decisions such as disabling CSRF require an **explicit threat model and exception**, rather than becoming defaults that spread across services.

## 4. Servlet adapter: mapping the policy into `HttpSecurity`

The **Spring MVC/Servlet** application creates a `SecurityFilterChain` and a Servlet CORS source. The examples in sections 4 and 5 represent **two separate applications** sharing `BrowserProtectionPolicy`, not two web stacks registered simultaneously.

### 4.1. Servlet security configuration

```java
package com.example.security.servlet;

import com.example.security.policy.BrowserProtectionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
public class ServletProtectionConfiguration {

    @Bean
    SecurityFilterChain browserChain(
            HttpSecurity http,
            BrowserProtectionPolicy policy,
            UrlBasedCorsConfigurationSource servletCorsSource)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(policy.publicPath()).permitAll()
                .requestMatchers(policy.adminPath())
                    .hasRole(policy.adminRole())
                .anyRequest().authenticated()
            )
            .cors(cors -> cors
                .configurationSource(servletCorsSource)
            )
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(policy.cspDirectives())
                )
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

This defines a single chain covering all URLs unless a narrower `securityMatcher` is added. `requestMatchers` evaluates permissions **inside the chain**, and `permitAll` only bypasses the authorization requirement. Even though `/public/**` is public, a POST to it can still require a CSRF token if browser cookies/sessions are used.

`hasRole("ADMIN")` matches the `ROLE_ADMIN` authority by default (unless prefix config was changed). If the system has richer authorization rules, standardize **role/permission names** in the business domain and apply rules per stack rather than scattering ad-hoc role strings across controllers.

### 4.2. Dedicated CORS source for Servlet

```java
package com.example.security.servlet;

import com.example.security.policy.BrowserProtectionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ServletCorsConfiguration {

    @Bean
    UrlBasedCorsConfigurationSource servletCorsSource(
            BrowserProtectionPolicy policy) {

        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(policy.allowedOrigins());
        config.setAllowedMethods(policy.allowedCorsMethods());
        config.setAllowedHeaders(policy.allowedCorsHeaders());
        config.setAllowCredentials(policy.allowCredentials());

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
```

In Servlet apps, the exact package is `org.springframework.web.cors.UrlBasedCorsConfigurationSource`. The bean is injected **explicitly** into `.cors(...)` so it does not rely on Spring Security auto-selecting a source when multiple `CorsConfigurationSource` beans exist.

**CORS is a browser policy.** Returning `Access-Control-Allow-Origin` does not authenticate users, grant ADMIN privileges, or disable CSRF. `OPTIONS` preflights usually omit cookies and must be handled before authentication filters block the request.

### 4.3. Other configurations that stay in the Servlet adapter

| Mechanism | Servlet API | Why keep separate? |
| --- | --- | --- |
| Default CSRF repository | `HttpSessionCsrfTokenRepository` | Uses `HttpSession`, which does not exist in WebFlux |
| Filter chain execution | `FilterChainProxy`, `SecurityFilterChain` | Depends on Servlet `Filter` and `HttpServletRequest` |
| Session | `HttpSession`, `SessionCreationPolicy` | Reactive/`WebSession` lacks these APIs |
| HTTP firewall | `StrictHttpFirewall` | Inspects `HttpServletRequest` and servlet paths |
| Custom request matcher | `RequestMatcher` | Matches Servlet requests, context/servlet paths |
| Form login/logout | `HttpSecurity.formLogin`/`logout` | Stores/reads `SecurityContext` via Servlet mechanisms |

If the app has form login and cookies, do not blindly add `SessionCreationPolicy.STATELESS` just because a separate API uses bearer tokens. Split into an **API chain** and a **browser chain** whenever their threat models or authentication mechanisms differ.

## 5. Reactive adapter: applying the same policy with `ServerHttpSecurity`

A separate WebFlux application reuses **the same policy record from section 3**, while creating its own `SecurityWebFilterChain` and **Reactive CORS source**.

### 5.1. Reactive security configuration

```java
package com.example.security.reactive;

import com.example.security.policy.BrowserProtectionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class ReactiveProtectionConfiguration {

    @Bean
    SecurityWebFilterChain browserChain(
            ServerHttpSecurity http,
            BrowserProtectionPolicy policy,
            UrlBasedCorsConfigurationSource reactiveCorsSource) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(policy.publicPath()).permitAll()
                .pathMatchers(policy.adminPath())
                    .hasRole(policy.adminRole())
                .anyExchange().authenticated()
            )
            .cors(cors -> cors
                .configurationSource(reactiveCorsSource)
            )
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(policy.cspDirectives())
                )
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

In WebFlux, `authorizeExchange` and `pathMatchers` replace `authorizeHttpRequests` and `requestMatchers`. The bean returns `SecurityWebFilterChain`. With `formLogin`, users retain authentication context in `WebSession` per Reactive configuration; Servlet `HttpSession` is never used.

### 5.2. Dedicated CORS source for Reactive

```java
package com.example.security.reactive;

import com.example.security.policy.BrowserProtectionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsConfiguration {

    @Bean
    UrlBasedCorsConfigurationSource reactiveCorsSource(
            BrowserProtectionPolicy policy) {

        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(policy.allowedOrigins());
        config.setAllowedMethods(policy.allowedCorsMethods());
        config.setAllowedHeaders(policy.allowedCorsHeaders());
        config.setAllowCredentials(policy.allowCredentials());

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
```

Compared to Servlet code, the **policy logic** is identical, while the import changes to `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`. Two identically named classes from two packages are **not** the same type. `ServerHttpSecurity.CorsSpec.configurationSource(...)` expects `org.springframework.web.cors.reactive.CorsConfigurationSource`; passing the Servlet class causes a type mismatch.

### 5.3. Mechanisms meaningful only in Reactive

| Mechanism | Reactive API | Do not confuse with |
| --- | --- | --- |
| Security chain | `SecurityWebFilterChain`, `WebFilterChainProxy` | Servlet `SecurityFilterChain`/`FilterChainProxy` |
| Request matcher | `ServerWebExchangeMatcher` | Servlet `RequestMatcher` |
| CSRF | `CsrfWebFilter`, `ServerCsrfTokenRepository` | Servlet `CsrfFilter`, `CsrfTokenRepository` |
| Typical CSRF repository | `WebSessionServerCsrfTokenRepository` | `HttpSessionCsrfTokenRepository` |
| Security context | `ServerSecurityContextRepository` | Servlet `SecurityContextRepository` |
| Session | `WebSession` | `HttpSession` |
| Authentication manager | `ReactiveAuthenticationManager` | Synchronous `AuthenticationManager` |
| Firewall | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Testing | `WebTestClient` | `MockMvc` |

Sharing words like "CSRF", "CORS", "filter", or "session" does **not** make these interfaces interchangeable.

## 6. Authentication and authorization: separating policy from identity source

### 6.1. What can be shared?

You can share:

- Role/authority names per business contract: `ROLE_USER`, `ROLE_ADMIN`, `REPORT_VIEW`.
- Decisions such as requiring ADMIN for `/admin/**` or `REPORT_VIEW` to read reports.
- Username normalization rules, account lockout policies, password policies, or MFA policies.
- `PasswordEncoder` if both services use the same password hash format and login model.
- Pure Java user/permission models, DTOs, or business interfaces carrying no request types.

**However, do not share raw HTTP authentication beans** when one system is synchronous and the other is Reactive.

| Servlet | Reactive |
| --- | --- |
| `UserDetailsService` returns `UserDetails` synchronously | `ReactiveUserDetailsService` returns `Mono<UserDetails>` |
| `AuthenticationManager` returns `Authentication` | `ReactiveAuthenticationManager` returns `Mono<Authentication>` |
| Can use blocking JDBC/JPA via Servlet adapter | Should use true Reactive repositories/drivers or an explicitly designed offloading strategy |
| Context bound to request thread/Servlet filters | Context bound to Reactor Context and Reactive filters |

Never write `Mono.just(jpaRepository.findByUsername(...))` inside a Reactive handler and call it non-blocking: the JPA call already **blocked before creating the Mono**. If you must integrate a blocking legacy source, design explicit offloading/caching/scheduling and load-test it rather than treating it as standard Reactive code.

### 6.2. Simple username/password example

**Servlet:**

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Bean
UserDetailsService servletUsers(PasswordEncoder encoder) {
    return new InMemoryUserDetailsManager(
        User.withUsername("demo")
            .password(encoder.encode("lab-only-password"))
            .roles("USER")
            .build()
    );
}
```

**Reactive:**

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;

@Bean
MapReactiveUserDetailsService reactiveUsers(PasswordEncoder encoder) {
    return new MapReactiveUserDetailsService(
        User.withUsername("demo")
            .password(encoder.encode("lab-only-password"))
            .roles("USER")
            .build()
    );
}
```

These two methods belong to **two different application configurations**. The `PasswordEncoder` bean can follow the same hashing policy (e.g., `PasswordEncoderFactories.createDelegatingPasswordEncoder()`), while in-memory users/credentials in code are for labs only; production should use managed stores, secrets, and account lifecycles.

If both services act as OAuth2 Resource Servers, shared policy can standardize **how claims map to authorities**, while each HTTP adapter still configures its stack-specific `jwt(...)`/resource-server mechanism and verifies token validation behavior for its Security version.

## 7. CSRF: share the decision, separate repository and token lifecycle

**Shared goal:** browsers automatically attach cookies/sessions to servers when a user is logged in; malicious websites can abuse this to trigger state-changing requests. CSRF tokens mitigate that risk.

**Sensible shared decision:** "All forms/SPAs using session cookies must submit a valid CSRF token on state-changing operations." Yet enforcement depends on the web stack.

| Aspect | Servlet | Reactive |
| --- | --- | --- |
| Filter | `CsrfFilter` | `CsrfWebFilter` |
| Default repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Session storage | `HttpSession` | `WebSession` |
| DSL config | `http.csrf(Customizer.withDefaults())` | `http.csrf(Customizer.withDefaults())` |
| Testing | `MockMvc` + `SecurityMockMvcRequestPostProcessors.csrf()` | `WebTestClient` + `SecurityMockServerConfigurers.csrf()` |
| SPA cookie repository | `CookieCsrfTokenRepository` (if chosen) | `CookieServerCsrfTokenRepository` (if chosen) |

Even though `.csrf(Customizer.withDefaults())` looks identical, the default repository and request handling **differ**. SPA token retrieval is also affected by deferred tokens, BREACH masking, and token refresh on login/logout; always check the **version-matched** documentation.

### 7.1. Do not put a `disableCsrf` boolean in shared policy and apply it blindly

Poor design example:

```java
// DO NOT USE: treats all services and clients as exempt from CSRF.
if (policy.disableCsrf()) {
    http.csrf(csrf -> csrf.disable());
}
```

If an API accepts only bearer tokens explicitly sent by clients in an `Authorization` header, its CSRF evaluation differs from a browser using session cookies. **Exceptions must follow the actual route and credential mechanism**, not a "Servlet" or "Reactive" label.

Better, define a dedicated contract table:

| Client | Credential | CSRF goal |
| --- | --- | --- |
| Web form | Session cookie | Keep CSRF for POST/PUT/PATCH/DELETE |
| SPA | Session cookie | Keep CSRF; expose/refresh tokens properly for JavaScript |
| Machine-to-machine API | Explicitly sent bearer token; no auth cookies | Can evaluate CSRF exemption under threat model |
| Webhook | HMAC signature, timestamp; no cookies | May exclude **narrow** webhook path while verifying signature/replay |

When multiple chains exist, only one chain matches a request; CSRF must be configured properly on **each relevant chain**. If a URL matches no chain at all, Spring Security's CSRF filter will not protect that URL either.

## 8. CORS: shared policy, two `CorsConfigurationSource` types

The policy in section 3 holds origin/method/header allowlists and `allowCredentials`. Both adapters can consume those same values, yet must produce beans from different **packages**.

```text
BrowserProtectionPolicy.allowedOrigins() == ["https://app.example.com"]
                          |
              +-----------+-----------+
              |                       |
          Servlet                   Reactive
       UrlBasedCors...            UrlBasedCors...
          (servlet)                 (reactive)
              |                       |
       HttpSecurity.cors()       ServerHttpSecurity.cors()
              |                       |
          Servlet CORS               WebFlux CORS
```

When a web page at `https://app.example.com` calls an API at `https://api.example.com` with cookies, CORS preflights must run before authentication because preflights typically carry no session cookie. Having a CORS policy does not mean the server accepts arbitrary users/roles. If the frontend does not use cookies, consider `allowCredentials=false` instead of enabling it out of habit.

Typical probe request:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Expected result: the server returns the matching allow-origin for the permitted origin along with allowed methods/headers; repeating with `Origin: https://untrusted.example` must **not** grant CORS permission to that origin. Never use `permitAll()` on OPTIONS as a wholesale replacement for CORS config.

## 9. CSP, HSTS, and security headers: shared policy, separate configuration

The shared `cspDirectives` policy can be applied consistently:

```text
default-src 'self'; object-src 'none'; frame-ancestors 'none'
```

Both stacks provide header APIs to emit `Content-Security-Policy`; sections 4.1 and 5.1 demonstrated this. **CSP is not added by Spring Security by default** because the framework cannot know where an application loads scripts, stylesheets, fonts, and frames. When the frontend uses CDNs, inline scripts, nonces, or legitimate iframes, tailor CSP deliberately; you can start with `Content-Security-Policy-Report-Only`.

Default headers such as `X-Content-Type-Options: nosniff` and `X-Frame-Options` are managed by Spring Security depending on version/configuration. **Do not** share Java configurers like `HeadersConfigurer<HttpSecurity>` with `ServerHttpSecurity.HeaderSpec`: they belong to different API hierarchies.

### 9.1. HSTS is a shared policy, configured differently

HSTS (`Strict-Transport-Security`) is emitted under valid HTTPS conditions. In Servlet:

```java
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .includeSubDomains(true)
        .maxAgeInSeconds(31536000)
    )
);
```

In WebFlux, the API and duration type differ:

```java
import java.time.Duration;

http.headers(headers -> headers
    .hsts(hsts -> hsts
        .includeSubdomains(true)
        .maxAge(Duration.ofDays(365))
    )
);
```

These are **custom overrides**; you do not have to override HSTS defaults if they already meet requirements. Enabling `preload` and `includeSubDomains` affects all subdomains, so coordinate with policy/operations teams and verify all systems before rollout.

**Reverse proxy:** if HTTPS terminates at ingress and forwards HTTP to the app, check `Forwarded`/`X-Forwarded-Proto`, trusted proxy lists, and **public HTTPS** responses. Observing missing HSTS on `http://localhost:8080` does not prove production HTTPS lacks HSTS.

### 9.2. Critical invariants across all stacks

- Public `permitAll()` routes should still receive headers defined on the security chain.
- Any route **bypassing the security chain** will not receive Spring Security headers.
- Never call `headers(headers -> headers.disable())` just to tweak a single header.
- Test CSP against HTML pages and real asset sources; `frame-ancestors` is a clickjacking policy to evaluate alongside `X-Frame-Options`.
- Verify HSTS over HTTPS and through proxies, not solely on mock HTTP responses.

## 10. HTTP firewall: beans cannot be moved between Servlet and Reactive

The shared goal of an HTTP firewall is to stop requests with abnormal URLs/paths from bypassing matchers or being interpreted differently across components. The two stacks provide separate implementations:

| Servlet | Reactive |
| --- | --- |
| `org.springframework.security.web.firewall.StrictHttpFirewall` | `org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall` |
| Used in `FilterChainProxy`/`HttpFirewall` | Used in `WebFilterChainProxy`/`ServerWebExchangeFirewall` |
| Handles Servlet requests, encoded paths, path normalization, methods | Handles `ServerWebExchange` and Reactive paths/methods/headers/parameters |

Spring Security docs describe risky URL patterns such as `/../` traversal, double slashes `//`, semicolons/matrix variables, encoded slashes, and unusual methods. Strict default firewalls prevent mismatches between authorization matchers and request routing.

**Do not create a shared firewall bean typed as `Object` and cast at runtime**; configure the stack-specific bean when policy adjustment is truly needed. Most applications should keep defaults and add tests for malformed URLs.

Example scenario to investigate: a Servlet app uses matrix variables requiring semicolons. Calling `StrictHttpFirewall.setAllowSemicolon(true)` without checking whether proxy, container, MVC, and matchers parse the URL identically could let `/admin;role=x/report` take an unexpected path. Similarly, WebFlux has its own `StrictServerWebExchangeFirewall` with its own tuning APIs. Always write attack tests before and after relaxing rules.

## 11. Session, logout, and context: two ways to store state

Browser apps may need to persist login state and CSRF tokens across requests. The shared decision is "once a user logs out, the old session must no longer grant access to sensitive resources," though implementations differ:

| Goal | Servlet | Reactive |
| --- | --- | --- |
| Web session storage | `HttpSession` | `WebSession` |
| Security context repository | `SecurityContextRepository`, commonly session-backed | `ServerSecurityContextRepository` |
| Stateless policy | `SessionCreationPolicy.STATELESS` on applicable chains | Choose Reactive auth/repository mechanism; no `SessionCreationPolicy` |
| Logout | Servlet logout filters/handlers | Reactive logout web filters/handlers |
| CSRF token validation | Servlet repo, session/cookie | Reactive repo, `WebSession`/cookie |

In Servlet, a bearer-API chain may use:

```java
import org.springframework.security.config.http.SessionCreationPolicy;

http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
);
```

**This setting is only for a Servlet API chain that genuinely authenticates without sessions**. Never set it as a default for a browser chain with form login. `STATELESS` also does not stop other application components from creating an `HttpSession`.

Reactive has no equivalent `sessionCreationPolicy` setter. When designing a bearer API that does not store context in `WebSession`, choose an appropriate `ServerSecurityContextRepository`, authentication mechanism, and WebFlux lifecycle; never force `HttpSessionSecurityContextRepository` into `ServerHttpSecurity`.

Session tests should cover login/logout, CSRF tokens after logout/login, session fixation, expiration, and cookie flags (`Secure`, `HttpOnly`, `SameSite`). Those attributes also depend on the container, Spring Session, browser, and reverse proxy.

## 12. Multiple security chains: keeping shared policy without URL gaps

In larger applications, APIs and browsers may use **two** chains with different mechanisms. Distinguish **shared policy** (CSP/origins) from **per-chain rules**.

Servlet example illustrating applying shared policy across an API chain and a browser fallback:

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated()
        )
        .httpBasic(Customizer.withDefaults());
    return http.build();
}

@Bean
SecurityFilterChain browser(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults());
    return http.build();
}
```

This is a **chain-splitting skeleton** without full CORS/CSP wired on both chains yet: when implementing, each chain must invoke the appropriate header/CORS/CSRF configuration helpers. `http` is a **separate builder instance per chain**—never call `build()` twice on the same instance.

In WebFlux, the structure is analogous using `SecurityWebFilterChain`, `ServerHttpSecurity`, `securityMatcher(ServerWebExchangeMatcher)`, `authorizeExchange`, and `pathMatchers`.

**Easy-to-miss risk:** if you declare only `securityMatcher("/api/**")` without a fallback, `/admin/**` may pass through **no** Spring Security chain at all. `anyRequest().authenticated()` inside the API chain does not protect `/admin/**`. Test URLs outside the API prefix, public paths, and error/actuator URLs.

### 12.1. Sharing helpers within *the same* stack

If multiple Servlet chains share headers and CORS, you can write a **Servlet-only** helper:

```java
static void applyServletBrowserDefaults(
        HttpSecurity http,
        BrowserProtectionPolicy policy,
        org.springframework.web.cors.UrlBasedCorsConfigurationSource cors)
        throws Exception {

    http.cors(corsDsl -> corsDsl.configurationSource(cors));
    http.csrf(Customizer.withDefaults());
    http.headers(headers -> headers
        .contentSecurityPolicy(csp -> csp
            .policyDirectives(policy.cspDirectives())));
}
```

Keep this helper in the Servlet module and call it once from each appropriate chain **before `http.build()`**. Reactive needs a separate helper accepting `ServerHttpSecurity` and a Reactive `CorsConfigurationSource`. Never turn the Servlet helper into `Object security` with `instanceof` branches for both.

Login mechanisms, HTTP Basic, authorization, and sessions are chain-specific and should not be enabled uniformly for both APIs and browsers by a shared helper.

## 13. Organizing source code to avoid classpath mixing

Suggested module layout (not every project needs separate Gradle/Maven modules):

```text
security-policy/
  src/main/java/com/example/security/policy/
    BrowserProtectionPolicy.java
    SharedPolicyConfiguration.java
    AuthorityNames.java

servlet-app/
  src/main/java/com/example/security/servlet/
    ServletProtectionConfiguration.java
    ServletCorsConfiguration.java
    ServletIdentityAdapter.java
  src/test/java/.../
    ServletSecurityTests.java

reactive-app/
  src/main/java/com/example/security/reactive/
    ReactiveProtectionConfiguration.java
    ReactiveCorsConfiguration.java
    ReactiveIdentityAdapter.java
  src/test/java/.../
    ReactiveSecurityTests.java
```

**Dependency direction:**

```text
security-policy     <- Java model / decisions / test contract
     ^        ^
     |        |
servlet-app     reactive-app
  Spring MVC       Spring WebFlux
  servlet filters  reactive web filters
```

Ideally, `security-policy` imports neither Spring Security Servlet nor WebFlux; `@Configuration` bean definitions can live in app bootstrap if you want the shared module purely plain Java. When using a shared JAR containing `@Configuration` classes, restrict component scanning/auto-configuration so both adapters are never registered in the same application context.

Spring Boot typically prefers **Servlet/MVC** when both Web MVC and WebFlux are on the classpath (unless another web application type is configured). Therefore, seeing `spring-boot-starter-webflux` in the dependency graph does **not** prove the app uses `SecurityWebFilterChain`. Verify the actual `WebApplicationType` and integration test results.

In a custom shared starter, adapters can use `@ConditionalOnWebApplication(type = SERVLET/REACTIVE)` alongside classpath/bean conditions; write bootstrap tests for both types. Declaring stack-specific beans **merely because a class is on the classpath** is not safe enough.

## 14. Testing: one contract, two separate test suites

What should be reused is the **scenario matrix and acceptance criteria**, not a `MockMvc` client trying to test WebFlux or a `WebTestClient` mimicking all of Servlet.

| Shared contract | Servlet test | Reactive test |
| --- | --- | --- |
| `GET /public/ping` accessible unauthenticated | `MockMvc.get` + security filters | `WebTestClient.get` + `springSecurity()` |
| `GET /admin/report` without ADMIN role denied | `with(user(...))`, expect 403 | `mutateWith(mockUser(...))`, expect 403 |
| `GET /admin/report` as ADMIN passes authz | Test with ADMIN role + handler | Test with ADMIN role + handler |
| POST with cookie/session missing CSRF denied | `MockMvc.post` without `csrf()` | `WebTestClient.post` without `csrf()` |
| POST with valid CSRF token passes CSRF | `with(csrf())` | `mutateWith(csrf())` |
| CORS preflight from allowed origin | `MockMvc`/HTTP `OPTIONS` with `Origin` | `WebTestClient`/HTTP `OPTIONS` |
| Disallowed origin | Does not return CORS allow-origin for unknown origin | Same goal |
| HTML carries CSP and `nosniff` | Assert response headers | Assert response headers |
| HTTPS carries HSTS per policy | `get(...).secure(true)` + public test | Public HTTPS test / WebFlux secure exchange |
| Abnormal URLs handled safely | Test Servlet firewall/proxy | Test Reactive firewall/proxy |
| Logout invalidates old session | Test `HttpSession` + CSRF | Test `WebSession` + CSRF |

### 14.1. Servlet: example testing authorization, CSRF, and CSP

Assuming `MockMvc mvc` is configured with Spring Security, and endpoints `/public/ping`, `/admin/report`, and `POST /orders` return 200 when valid:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void policyIsAppliedToServletRequests() throws Exception {
    mvc.perform(get("/public/ping"))
        .andExpect(status().isOk())
        .andExpect(header().exists("Content-Security-Policy"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"));

    mvc.perform(get("/admin/report").with(user("bob").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders").with(user("bob").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders")
            .with(user("bob").roles("USER"))
            .with(csrf()))
        .andExpect(status().isOk());
}
```

If the POST handler returns 201/204, update the expectation to match the contract; if an endpoint does not exist, a 404 does not prove the policy is right. Tests must include security filters (e.g., applying `springSecurity()` when configuring `MockMvc` manually).

### 14.2. Reactive: same goal with WebTestClient

Assuming `WebTestClient client` is bound to `ApplicationContext` with `springSecurity()` applied:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@Test
void policyIsAppliedToReactiveRequests() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().exists("Content-Security-Policy")
        .expectHeader().valueEquals("X-Content-Type-Options", "nosniff");

    client.mutateWith(mockUser("bob").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("bob").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("bob").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

This is a **test skeleton requiring suitable fixtures**; copying it alone does not create controllers or users. `mockUser` in tests does not log into a remote server. When using HTTP Basic, OAuth2, or JWT instead of form login, entry points/expected statuses for anonymous users may differ; compare the **security decision** before insisting every status code match identically.

### 14.3. Testing CORS and HTTPS in a real environment

```bash
# Replace sample domains with your own staging/production endpoints.
curl -i -X OPTIONS "https://api.example.com/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"

curl -i -X OPTIONS "https://api.example.com/orders" \
  -H "Origin: https://untrusted.example" \
  -H "Access-Control-Request-Method: POST"

curl -i "https://app.example.com/public/ping"
```

Observe allow-origin for the permitted origin, denial for the unknown origin, and `Content-Security-Policy`/`Strict-Transport-Security`/`X-Content-Type-Options` in the public HTTPS response. On PowerShell, invoke `curl.exe` to use this command-line syntax instead of the `curl` alias. Only target URLs you manage.

## 15. Common design or migration mistakes

### Mistake A — "One `CorsConfigurationSource` bean works for every application"

**Symptom:** copying `org.springframework.web.cors.UrlBasedCorsConfigurationSource` from MVC to WebFlux causes IDE type errors or unhandled preflights.

**Cause:** both stacks have classes with the same name in different packages. **Fix:** keep allowlist values in the shared policy and create separate Servlet and Reactive beans as in sections 4.2/5.2. Test `OPTIONS` with a real `Origin`.

### Mistake B — "Same `@Configuration` annotation means both filter chains apply"

**Symptom:** the app defines both `SecurityFilterChain` and `SecurityWebFilterChain`, yet some rules have no effect.

**Cause:** Spring Boot selects a single web application type; Servlet and WebFlux have distinct pipelines. **Fix:** register only the matching adapter or use strict bootstrap conditions; inspect which filter chain actually runs.

### Mistake C — "Putting CSRF in shared config makes both services equally safe"

**Symptom:** Servlet with session cookies blocks POSTs; Reactive lets POSTs pass or an SPA hits 403 after login.

**Cause:** shared policy does not automatically configure `CsrfWebFilter`, repositories, or token refresh. **Fix:** configure CSRF per stack and test missing/invalid/valid tokens, login/logout, and repositories.

### Mistake D — "Using one authentication manager for both blocking and non-blocking"

**Symptom:** WebFlux threads block on synchronous JDBC/JPA queries, or dependency injection fails on incompatible types.

**Cause:** `AuthenticationManager` and `ReactiveAuthenticationManager` are not interchangeable. **Fix:** use the matching authentication adapter; if forced to integrate a blocking backend, design a bounded bridge and load-test it instead of blocking the reactive event loop.

### Mistake E — "Putting public URLs into `web.ignoring()` to reduce config"

**Symptom:** static assets/public endpoints lack CSP/HSTS/`nosniff` from Spring Security.

**Cause:** `web.ignoring()` tells Servlet to bypass the Security filter chain; `permitAll()` keeps requests inside the filter chain. **Fix:** prefer `permitAll()` when you want public access with HTTP protection intact; inspect real routes behind CDN/proxies.

### Mistake F — "Sharing one helper across all chains gives API and browser the same session"

**Symptom:** a bearer-token API starts creating sessions, or browser form login loses state because stateless config was applied globally.

**Cause:** the helper bundled session policies, authentication mechanisms, and CSRF exclusions unsuitable for every chain. **Fix:** share only CSP/origins and contracts; keep login, repositories, and session strategies separate per chain.

### Mistake G — "Missing HSTS on local HTTP means the policy is broken"

**Symptom:** backend localhost lacks HSTS while public HTTPS has it, or vice versa.

**Cause:** HSTS depends on HTTPS and proxy termination. **Fix:** test public HTTPS, forwarded headers, and proxy config. Ensure arbitrary client-supplied `X-Forwarded-*` headers are never trusted.

### Mistake H — "Same string `/admin/**` guarantees identical behavior in every parser"

**Symptom:** MVC and WebFlux handle trailing slashes or encoded URLs differently, causing security rules to diverge from handlers.

**Cause:** matchers and web stacks differ; Security 7 Servlet uses `PathPatternRequestMatcher` on paths without context path. **Fix:** use shared policy to express **authorization intent**, map paths accurately per stack, and test trailing slashes, casing, encoded paths, servlet mappings, and proxy rewrites.

## 16. Process for splitting configuration in an existing project

1. **Lock the baseline:** record resolved Boot/Framework/Security versions, Java version, and web application type; inventory existing chains and matchers.
2. **Extract security intent:** roles, public/admin URLs, allowed origins/methods/headers, CSP/HSTS, cookie vs. bearer clients, session and logout requirements.
3. **Create a pure Java policy model:** avoid mixing in repositories/filters; validate origins and CSP; clarify who owns policy changes.
4. **Update the existing Servlet adapter:** move logic into `SecurityFilterChain`, a Servlet CORS source, and matching identity/session/firewall beans.
5. **Write an independent WebFlux adapter:** use `SecurityWebFilterChain`, a Reactive CORS source, and `WebSession`/Reactive Authentication; do not pull in Servlet beans.
6. **Verify chain coverage:** accurate `securityMatcher`/`@Order`; fallback chain protecting remaining URLs; deliberate CSP/CORS/CSRF on every relevant chain.
7. **Run the same scenario matrix on both stacks:** public/ADMIN, missing CSRF token, unknown origin, CSP/HSTS, login/logout, abnormal URLs.
8. **Test HTTPS through proxy/CDN:** verify headers, request paths, cookie flags, HSTS, and request normalization.
9. **Remove genuine duplication:** eliminate duplicated policy literals while keeping adapters distinct wherever APIs/semantics differ.
10. **Document decisions and change gates:** any change to allowed origins, CSP, or threat model must trigger tests and impact review across both applications.

Do not start by cramming every line of Spring Security config into a shared library. Start from a **verified contract**, then decide how much sharing is genuinely warranted.

## 17. Practice exercises

**Exercise 1 — Classify components.** Given `PasswordEncoder`, `CorsConfiguration`, `CorsConfigurationSource`, `CSRF token repository`, `BrowserProtectionPolicy`, `SecurityFilterChain`, `SecurityWebFilterChain`, role name `ADMIN`, `StrictHttpFirewall`, and `StrictServerWebExchangeFirewall`, classify each into *shared policy* or *stack-specific adapter* with rationale. Note that `CorsConfiguration` is a Spring Framework type reconstructible from policy, not ideal inside a pure Java domain model.

**Exercise 2 — Split configuration code.** Starting from a `@Configuration` class hardcoding origins/CSP alongside `HttpSecurity`, split it into `BrowserProtectionPolicy` + Servlet config as in sections 3/4. Create a separate WebFlux app using the same policy and prove no Servlet classes are imported in the Reactive adapter.

**Exercise 3 — Equivalence testing.** Create `GET /public/ping`, `GET /admin/report`, and `POST /orders` in both apps. Using `MockMvc` and `WebTestClient`, prove public access works, USER is denied admin access, ADMIN is allowed, POST without CSRF is denied, POST with a valid token passes CSRF, and HTML carries CSP.

**Exercise 4 — Fix a mismatched CORS source.** Someone passed `org.springframework.web.cors.UrlBasedCorsConfigurationSource` into `ServerHttpSecurity.cors(...)`. Explain the type error, fix the import and bean, and test preflights with `Origin: https://app.example.com` and an untrusted origin.

**Exercise 5 — Splitting browser and API chains.** An MVC service serves both session-cookie browser forms and a bearer-token API. Design two `SecurityFilterChain` beans, apply shared CSP/CORS where meaningful, keep CSRF for browsers, and assess the API per threat model. Add a fallback chain protecting `/admin/**` outside `/api/**`; write tests for URLs outside the narrow chain.

## 18. Handoff checklist for shared configuration

- [ ] Shared policy holds **goals and data**, free of `HttpSecurity`/`ServerHttpSecurity`, Servlet/Reactive repositories, or filters.
- [ ] Only the adapter matching the web application type is registered; component scan and auto-configuration are verified.
- [ ] `SecurityFilterChain`/`SecurityWebFilterChain` use the right APIs; chains have explicit ordering and a fallback.
- [ ] CORS origins/methods/headers/credentials match in **intent** and map to the right stack-specific source bean.
- [ ] CSRF matches the credential model; tokens/repositories/handlers/login/logout are tested per stack.
- [ ] Shared roles/authorities have consistent semantics; authentication managers, user services, and repositories match blocking vs. Reactive models.
- [ ] CSP/headers/HSTS are verified per chain and on public HTTPS; any exceptions are documented.
- [ ] Session/logout, cookie flags, and CSRF token rotation are tested.
- [ ] Stack-specific HTTP firewalls remain strict; path traversal, encoded URLs, and semicolons/trailing slashes are tested.
- [ ] `web.ignoring()` is not used accidentally to strip HTTP protection from static/public resources.
- [ ] Independent contract test suites run on `MockMvc` and `WebTestClient`, plus smoke tests through real proxies.
- [ ] Policy owners follow a review workflow for origin/CSP/role changes checking impact across both apps.

## Official references

1. [Spring Security — Servlet Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html) — `SecurityFilterChain`, `HttpSecurity`, multiple chains, and `securityMatcher` scope.
2. [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`, `ServerHttpSecurity`, and Reactive configuration extension points.
3. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — stack-specific CORS sources and preflight handling before authentication.
4. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) and [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — repositories, token lifecycle, BREACH, SPA, and testing methods.
5. [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) and [Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — CSP, HSTS, default headers, and configuration differences.
6. [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html) and [Reactive Web Exchange Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — two firewall implementations and request normalization.
7. [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) and [Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) — matchers and rules by HTTP stack.
8. [Spring Security — Servlet MockMvc Integration](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html) and [Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — integrating security filters into tests.

**Self-assessment:** Why can `cspDirectives` be shared while a single `CorsConfigurationSource` bean cannot be shared across Servlet and Reactive? Why is `SessionCreationPolicy.STATELESS` not a universal choice for all clients? What happens when a chain matches only `/api/**` yet the application also serves `/admin/**`? Which tests do you need to prove two web stacks enforce **the same security policy**?
