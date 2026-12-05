# Request Matchers and Path-Matching Changes Across Versions

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Configuring and verifying Spring Security's HTTP/browser protection layers across **Servlet** and **Reactive**: URL authorization, CSRF, CORS, security headers/CSP/HSTS, HTTP firewall, and sessions.  
> **Documentation benchmark:** 2026-11-26. Main examples use the Lambda DSL following Spring Security 7.x; transitional examples for Spring Security 5.8/6.x are explicitly noted. Always verify the resolved version and matching versioned documentation when applying.

## 1. Why can a request matcher become a security vulnerability?

Suppose an application has a `GET /admin/reports` endpoint requiring the `ADMIN` role. After upgrading Spring Security, a regular user reaches `/admin/reports/` or a proxy-rewritten variant of that URL, while the team sees `hasRole("ADMIN")` is still in the configuration. The cause may not lie in the role check itself, but in **URL selection rules**, **filter chain selection**, or **how components interpret paths**.

In a web application, at least four places can interpret the request path:

```text
Browser / HTTP client
          |
          v
Reverse proxy / ingress: may rewrite or decode the URI
          |
          v
Servlet container or WebFlux HTTP server
          |
          v
Spring Security: selects filter chain via matcher
          |
          v
Spring Security: selects authorization rule via matcher
          |
          v
Spring MVC / WebFlux: selects controller via URL mapping
```

**The security question to answer:** for *every URL that actually reaches a sensitive handler*, does Security select the right chain and the right authorization rule before the handler runs? URL configs look easy to read, yet actual runtime behavior depends on the matcher library, servlet path, context path, HTTP method, DispatcherType, and firewall.

Learning objectives:

1. Understand the roles of `RequestMatcher` and `ServerWebExchangeMatcher`.
2. Distinguish `securityMatcher` from `requestMatchers`/`pathMatchers` and the *first match wins* rule.
3. Migrate syntax from `antMatchers`/`mvcMatchers` to declarations suitable for Spring Security 5.8/6.x/7.x.
4. Understand the move to `PathPatternRequestMatcher` in Spring Security 7 and key pattern structure differences.
5. Handle context paths, servlet paths, trailing slashes, URL encoding, HTTP methods, and multiple filter chains.
6. Verify Servlet/Reactive security chains with tests, preserving CSRF/CORS/headers/session/firewall during upgrades.

## 2. Two levels of request matching in Spring Security

### 2.1. Level 1 — Selecting the security filter chain

In **Servlet**, Spring Security uses `FilterChainProxy` containing one or more `SecurityFilterChain` instances. Each chain has a matcher determining whether **that entire filter chain** applies to a request.

In **Reactive**, the corresponding mechanism uses `WebFilterChainProxy`, `SecurityWebFilterChain`, and `ServerWebExchangeMatcher`.

A request is processed by the **first chain whose matcher matches** in configured order. If no chain matches, Spring Security's protection layers **are not applied** to that request. That is why a fallback chain and tests for URLs outside every prefix are essential.

### 2.2. Level 2 — Selecting authorization rules *inside the chain*

Inside a selected chain, Servlet's `authorizeHttpRequests` or Reactive's `authorizeExchange` evaluates authorization rules:

```text
GET /api/admin/report
   |
   v
Does Chain 1 match securityMatcher("/api/**") ? ---- no ---> Chain 2 / ...
   |
  yes
   v
authorizeHttpRequests:
    /api/public/** -> permitAll
    /api/admin/**  -> hasRole("ADMIN")      <- matches this rule
    anyRequest()   -> authenticated
   |
   v
Permission check / 401 / 403 / allow
```

| Aspect | Servlet | Reactive | Meaning |
| --- | --- | --- | --- |
| Select **chain** | `http.securityMatcher(...)` or `http.securityMatchers(...)` | `http.securityMatcher(ServerWebExchangeMatcher)` | Does the request enter this chain? |
| Select **rule** | `authorizeHttpRequests(a -> a.requestMatchers(...))` | `authorizeExchange(a -> a.pathMatchers(...))` | Once inside the chain, what may the user do? |
| Remainder | `anyRequest()` | `anyExchange()` | Every **remaining request in that chain** |
| Order chains | `@Order`/`Ordered` | `@Order`/`Ordered` | Which chain is evaluated first? |
| Order rules | Declaration order | Declaration order | First matching matcher decides the rule |

**Crucial distinction:** `anyRequest().authenticated()` does **not** mean the entire application is protected if the chain only matches `/api/**`. Conversely, `permitAll()` only skips the **authorization decision** for that URL; the request still passes through other filters in the chain, such as CSRF handling and security headers.

## 3. Change matrix across Spring Security lines

| Security line | Common Servlet syntax/matchers | Upgrade considerations |
| --- | --- | --- |
| **5.7 and earlier** | `authorizeRequests().antMatchers(...)`, `mvcMatchers(...)`, `regexMatchers(...)`; legacy APIs like `WebSecurityConfigurerAdapter` | Older articles may no longer compile on newer generations; `antMatchers` does not share the exact semantics of MVC matchers |
| **5.8** | Added/recommended `requestMatchers(...)` for authorization and `securityMatchers(...)` for chain selection; old specialized methods deprecated | String matchers typically prefer `MvcRequestMatcher` when Spring MVC is present, otherwise `AntPathRequestMatcher` |
| **6.0–6.4** | `SecurityFilterChain` beans, `authorizeHttpRequests`, and Lambda DSL; `requestMatchers(...)`/`securityMatcher(...)` | Legacy `antMatchers`/`mvcMatchers` on the DSL were removed; verify Jakarta namespaces and Spring MVC mapping behavior |
| **6.5** | Maintenance of 6.x; enables preparing with `PathPatternRequestMatcher`; includes migration guide to 7 | You can register `PathPatternRequestMatcherBuilderFactoryBean` to test the new matcher selection before the major upgrade |
| **7.x** | `PathPatternRequestMatcher` is the default for string URLs in Java DSL; Lambda DSL is mandatory | `AntPathRequestMatcher` and `MvcRequestMatcher` are no longer supported; patterns must start with `/` and be application-relative absolute paths **without** context root |

In 5.8/6.x, saying "`requestMatchers("/api/**")` always uses Ant" or "always uses MVC" is inaccurate: selection depends on the matcher registration mechanism and whether Spring MVC is on the classpath. In 7.x, the Java DSL relies on `PathPatternRequestMatcher`. To verify a specific project, inspect the **actual resolved Spring Security dependencies**, MVC/WebFlux version, servlet mappings, and any custom `RequestMatcher`.

A migration example from Spring Security 5.x:

```java
// LEGACY ONLY: illustrates code used in older Spring Security 5.x.
http
    .authorizeRequests()
        .antMatchers("/public/**").permitAll()
        .antMatchers("/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated();
```

Lambda DSL for newer lines:

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
);
```

Both snippets share the same **authorization intent**, which is not enough to guarantee every edge-case URL matches identically. Inspect how the parser interprets URLs, servlet-context-related paths, and test cases with slashes or unusual encodings.

## 4. What do patterns mean? Ant, MVC, and PathPattern are not identical

### 4.1. Three mechanisms encountered in Servlet apps

- **`AntPathRequestMatcher`:** uses Ant-style path matching, common in Security 5.x tutorials and some Security 6.x applications.
- **`MvcRequestMatcher`:** integrates with Spring MVC to reuse controller mapping logic; requires `HandlerMappingIntrospector` and an MVC context.
- **`PathPatternRequestMatcher`:** uses Spring Framework's `PathPattern`, the default direction in Spring Security 7. Patterns are pre-parsed, operate on path segments, and align more consistently with modern Spring MVC.

Spring Security also supports condition-based matchers such as `RegexRequestMatcher`, `DispatcherTypeRequestMatcher`, or custom `RequestMatcher` implementations. Not every matcher is "path string matching".

### 4.2. Common patterns with `PathPattern`

| Pattern | Typical matches | Notes |
| --- | --- | --- |
| `/admin` | `/admin` | Exact URL; do not assume `/admin/` matches automatically |
| `/admin/**` | `/admin`, `/admin/report`, `/admin/a/b` | Expands across child segments, including the prefix itself |
| `/files/*` | `/files/a` | Single segment; does not match `/files/a/b` |
| `/files/*.pdf` | `/files/report.pdf` | Glob inside a single segment |
| `/orders/{id}` | `/orders/123` | Path variable extractable from match result |
| `/orders/{id:[0-9]+}` | `/orders/123` | Regex constraint on one segment; does not match `/orders/abc` |
| `/files/{*rest}` | `/files/a/b` | Captures remaining path segments when supported by the parser |
| `/a/**/b` | **Invalid** in `PathPattern` | `**` must appear only at the end of a pattern |

An easily missed pitfall when migrating Ant → PathPattern is patterns like `/**/admin` or `/api/**/status`. Ant previously accepted them, whereas `PathPatternParser` forbids `**` in the middle of a path. Redesign the route/pattern deliberately; do not replace it with `/**`, as an overly broad matcher can grant unintended access.

Matching rules for **case**, **trailing slash**, **encoding**, and **URL path parameters** must be tested against the actual parser/container in use. Do not infer from a controller's `@RequestMapping` that every `RequestMatcher` always shares the same parser or normalization.

### 4.3. Do not manually prepend the context path to matchers

Suppose an application runs at:

```text
Public URL:      https://example.com/app/admin/report
Context path:    /app
Servlet path:    (default, mapped at /)
Controller path: /admin/report
```

In Spring Security 7, the Servlet matcher pattern should be `/admin/**`, **not** `/app/admin/**`. `PathPatternRequestMatcher` matches against paths **after stripping the context path**.

If `DispatcherServlet` is mapped at `/mvc/*`, the public request may be:

```text
Public URL:      /app/mvc/admin/report
Context path:    /app
Servlet path:    /mvc
Controller path: /admin/report
Matcher path:    /mvc/admin/**   (strips /app, keeps servlet path /mvc)
```

With multiple servlets or a non-default servlet mapping, you can use `PathPatternRequestMatcher.Builder.basePath(...)` to avoid repeating the servlet prefix. **Here `basePath` refers to the servlet path/shared prefix of matchers, not the context root.**

## 5. Spring Security 7 Servlet: explicit filter chain and authorization config

The example below targets a **Spring MVC/Servlet** application in the Security 7.x generation. The API uses HTTP Basic on `/api/**`; the website uses form login on remaining URLs. Public GET and admin rules are declared with explicitly typed matchers:

```java
package com.example.protection;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;

@Configuration
public class ServletMatcherSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher(
                PathPatternRequestMatcher.pathPattern("/api/**")
            )
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    PathPatternRequestMatcher.pathPattern(
                        HttpMethod.GET, "/api/public/**"
                    )
                ).permitAll()
                .requestMatchers(
                    PathPatternRequestMatcher.pathPattern("/api/admin/**")
                ).hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/", "/public/**", "/error").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

**Explaining the behavior:**

1. `@Order(1)` ensures the API chain is checked first; `/api/admin/report` belongs to the API chain and requires ADMIN.
2. The public GET rule permits **only GET** under `/api/public/**`. A POST to the same URL skips that rule, reaches `anyRequest().authenticated()`, and remains subject to CSRF checks if CSRF applies.
3. `/admin/report` **lacks** the `/api/**` prefix, so it falls into the fallback web chain and also requires ADMIN.
4. The web chain has no `securityMatcher`, so by default it covers all remaining URLs, preventing gaps outside `/api/**`.
5. `csrf(Customizer.withDefaults())` is not an authorization rule. For browsers using sessions/cookies, POST/PUT/PATCH/DELETE require a valid token per the CSRF matcher.
6. Spring Security's default security headers continue to be processed for requests entering a chain; if the app needs custom CSP/CORS/HSTS, add them to the **relevant chains**.

**Runtime prerequisites:** requires an authentication source with users/roles, matching endpoints, test dependencies, and proper TLS/proxy configuration. HTTP Basic here only illustrates chain separation; if browsers auto-send credentials, evaluate CSRF and session policy under your threat model.

### 5.1. When URLs have a servlet prefix: `Builder.basePath`

Spring Security 7 provides a builder for servlet paths:

```java
import static org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher.withDefaults;

PathPatternRequestMatcher.Builder mvc =
    withDefaults().basePath("/mvc");

http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers(mvc.matcher("/public/**")).permitAll()
    .requestMatchers(mvc.matcher("/admin/**")).hasRole("ADMIN")
    .anyRequest().authenticated()
);
```

This snippet illustrates code **inside** a `SecurityFilterChain` bean method; the static import belongs at the top of the Java file. If the app has context path `/app`, `DispatcherServlet` at `/mvc/*`, and handler `/admin/report`, the builder produces matchers for `/mvc/admin/**`. Do not include `/app` in `basePath`. If using a custom `PathPatternParser` or multiple `DispatcherServlet`s, match MVC's parser and verify all servlet mappings.

### 5.2. You don't have to rely only on string-based matchers

For special conditions, you can pass a custom `RequestMatcher` into `requestMatchers(RequestMatcher...)`:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.util.matcher.RequestMatcher;

RequestMatcher isReportExport = (HttpServletRequest request) ->
    "GET".equals(request.getMethod())
    && "/reports/export".equals(request.getServletPath());

http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers(isReportExport).hasRole("EXPORTER")
    .anyRequest().authenticated()
);
```

This is a simplified example for default Servlet mapping; with non-default context/servlet paths, forwards, `pathInfo`, or URL normalization, test the matcher on **real request paths**. Do not call `getRequestURI()` and compare against `/reports/export` forgetting the context path. If query parameter conditions are needed, a custom matcher must inspect parameters explicitly; ordinary path matchers do not check `?key=value`.

## 6. Preparing Spring Security 6.5 before upgrading to 7.x

For projects currently on Security **6.5**, the migration guide provides a way to test the new matcher creation strategy before the major upgrade. Register the factory bean documented in the guide:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.PathPatternRequestMatcherBuilderFactoryBean;

@Configuration
class PrepareForSecurity7 {

    @Bean
    PathPatternRequestMatcherBuilderFactoryBean requestMatcherBuilder() {
        return new PathPatternRequestMatcherBuilderFactoryBean();
    }
}
```

Declaring this bean directs the DSL to use `PathPatternRequestMatcher` for matchers it creates. Once enabled:

1. Re-run all authorization tests and real URL requests.
2. Find Ant patterns that are invalid under `PathPattern`, such as `/api/**/admin`.
3. Confirm every pattern starts with `/` and omits the context path.
4. Check servlet paths, multiple `DispatcherServlet`s, custom MVC parsers, and static resource URLs.
5. Anywhere you manually instantiate a matcher or pass one to a setter, replace that object explicitly; the factory bean cannot convert manually instantiated matchers.

Do not apply that factory bean on Security 5.x where the API does not exist, or in a project whose version has not been verified. This is a **tested preparation step** while still on 6.5, not a change made just to silence IDE warnings.

### 6.1. Migrating code that constructs Ant/MVC matchers directly

Previously you might see:

```java
// LEGACY ONLY - do not use when building with Spring Security 7.
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

RequestMatcher oldMatcher =
    new AntPathRequestMatcher("/reports/**", "GET");
```

In Security 7, use `PathPatternRequestMatcher` where appropriate:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

RequestMatcher reportReads =
    PathPatternRequestMatcher.pathPattern(HttpMethod.GET, "/reports/**");
```

Audit **every matcher usage**, not only `authorizeHttpRequests`: also check `securityMatcher`, CSRF ignoring matchers, custom filter `setRequestMatcher`, request cache, login/logout matchers, static resources, and other HTTP security components.

### 6.2. Do not confuse syntax changes with preserved semantics

Changing `antMatchers("/admin/**")` to `requestMatchers("/admin/**")` does not mean migration is "done." The actual behavior depends on:

- Is Spring MVC on the classpath?
- Does MVC use `PathPatternParser` or a custom matcher?
- Is there a custom servlet path or context path?
- Does a proxy/container rewrite URLs before Security sees them?
- Does the pattern use Ant syntax rejected by `PathPattern`?
- Does the rule appear before or after an overly broad `permitAll`?

Keep a test suite representing **valid URLs and URLs that must be rejected** to compare before and after upgrading.

## 7. HTTP methods, dispatcher types, and rule ordering

### 7.1. Matching by HTTP method

When authorization depends on the HTTP method, declare it explicitly:

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers(HttpMethod.GET, "/orders/**").hasAuthority("ORDER_READ")
    .requestMatchers(HttpMethod.POST, "/orders/**").hasAuthority("ORDER_WRITE")
    .requestMatchers(HttpMethod.DELETE, "/orders/**").hasRole("ADMIN")
    .anyRequest().denyAll()
);
```

The snippet above uses the string-matcher overload in the Lambda DSL (importing `org.springframework.http.HttpMethod`). In Spring Security 7, string matchers default to `PathPattern`; to fix the matcher type explicitly, pass `PathPatternRequestMatcher.pathPattern(HttpMethod.POST, "/orders/**")` as in section 5.

**Why is `anyRequest().denyAll()` useful?** Because unlisted methods are denied at the authorization step. Meanwhile, CSRF remains a separate layer guarding state-changing requests. Even if an app returns 405 because a handler lacks support for a method, that is no substitute for explicit authorization rules against disallowed methods.

### 7.2. Order matters

**Broken configuration:**

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/**").permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
);
```

The broad `/**` rule appearing first prevents `/admin/**` from taking effect as intended. Spring Security evaluates authorization rules in **declaration order**; it does not sort rules to prioritize more specific patterns the way controller mapping does.

**Proper configuration:**

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .requestMatchers("/public/**").permitAll()
    .anyRequest().authenticated()
);
```

With multiple `SecurityFilterChain` beans, `@Order` is equally critical: a chain matching `/**` at order 1 will prevent an `/api/**` chain at order 2 from ever being selected.

### 7.3. Forward and error dispatches

In Servlet apps, `AuthorizationFilter` can also evaluate dispatcher types such as `REQUEST`, `FORWARD`, and `ERROR`. For example, a controller may forward to a Thymeleaf view, or the framework may dispatch to `/error`; an overly strict rule can trigger 403 during rendering.

Only when business logic warrants it, you may configure:

```java
import jakarta.servlet.DispatcherType;

http.authorizeHttpRequests(authorize -> authorize
    .dispatcherTypeMatchers(
        DispatcherType.FORWARD, DispatcherType.ERROR
    ).permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
);
```

**Do not make every dispatcher type `permitAll` out of habit.** Test forward/error flows involving sensitive data and identify which controllers, views, and exception handlers are invoked. Adding an explicit `/error` rule can also resolve several cases cleanly.

## 8. Reactive/WebFlux: `ServerWebExchangeMatcher` is not Servlet `RequestMatcher`

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `ServerWebExchangeMatcher`. The Lambda DSL syntax resembles Servlet, but the APIs differ:

```java
package com.example.protection;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
class ReactiveMatcherSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .authorizeExchange(authorize -> authorize
                .pathMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    SecurityWebFilterChain fallback(ServerHttpSecurity http) {
        return http
            .authorizeExchange(authorize -> authorize
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Key points to remember:

- Reactive does not use Servlet's `org.springframework.security.web.util.matcher.RequestMatcher`.
- `ServerWebExchangeMatchers.pathMatchers(...)` builds matchers for Reactive; use the method overload to restrict HTTP methods where needed.
- `SecurityWebFilterChain` beans are selected in order; `pathMatchers(...)` rules are evaluated inside the matched chain.
- Every route not matching the API chain must be handled by the fallback; otherwise those requests are left unprotected by Spring Security.
- Despite sharing the name "CSRF", WebFlux uses `CsrfWebFilter` and `WebSession`, not Servlet's `HttpSessionCsrfTokenRepository`.

When upgrading Spring Security 6.x → 7.x, the `AntPathRequestMatcher`/`MvcRequestMatcher` change is **a Servlet topic**. Do not conclude that WebFlux also needs to import `PathPatternRequestMatcher` to replace `pathMatchers`. Consult [Reactive request authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) and the `ServerWebExchangeMatcher` API for your active version.

## 9. Servlet path, context path, proxy, and URL normalization

### 9.1. Don't confuse three types of paths

| Concept | Example | Where is it handled? |
| --- | --- | --- |
| Context path | `/app` | Container/Boot application root |
| Servlet path | `/mvc` | `DispatcherServlet` mapping, if non-default |
| Controller path | `/admin/report` | `@RequestMapping`/`@GetMapping` |
| Client-facing URL | `/app/mvc/admin/report` | May have passed through proxy/rewrite |
| Security 7 PathPattern matcher | `/mvc/admin/report` | Typically **strips context path**, keeps servlet path |

If a proxy maps public `/portal/api/orders` to backend `/api/orders`, Spring Security normally sees the rewritten backend URL. Testing a URL in `MockMvc` with a different path than production can miss discrepancies. Record **both the public URL and backend URI** and send requests through the staging/production path to verify.

### 9.2. "Weird" URLs that belong in your test suite

- `/admin` and `/admin/`: trailing slashes may behave differently compared to legacy mappers.
- `/Admin` and `/admin`: case sensitivity must be verified.
- `/admin//report`: duplicate slashes may be rejected or normalized by proxies or the firewall.
- `/admin;%20x/report` or path parameters/matrix variables: handling varies across parsers, firewall, and servlet containers.
- `/admin/%2e%2e/public`: encoded traversal must be rejected or strictly handled.
- `/files/a%2Fb`: encoded slashes may be handled differently by the firewall/container than ordinary paths.
- `/api/orders?debug=true`: query parameters **are not part of path patterns**.
- `X-Forwarded-Prefix`, `Forwarded`, `X-Forwarded-Proto`: trust only authenticated, controlled proxy sources.

Do not conclude "HTTP 404 proves the URL is safe." If a request misses a controller due to routing differences, still verify which security chain processed it, especially when static handlers, fallback controllers, error handlers, or rewrites exist.

### 9.3. HTTP firewall guards the boundary between matcher and handler

In Servlet apps, Spring Security's `StrictHttpFirewall` rejects many malformed URLs by default: unnormalized URLs, semicolons, encoded slashes, backslashes, null bytes, and certain dangerous HTTP methods. When blocked before authorization, `RequestRejectedException` may be thrown; the final HTTP status depends on container/application handling.

**Do not fix matcher bugs by loosening the entire firewall**:

```java
// CONFIG REQUIRING RISK ASSESSMENT; do not use by default:
StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowSemicolon(true);
```

This example only shows an API seen in legacy systems needing matrix variables. Allowing semicolons can cause different components to parse paths differently. Only enable it after analyzing how the proxy, container, MVC, and Security interpret URLs, accompanied by authorization-bypass tests.

**Diagnostic clue:** If testing `/admin/a%2Fb` returns 400, do not rush to blame `hasRole`; the firewall may have rejected the request before rules ran. If the same request returns 200 through a proxy, check whether the proxy decoded/normalized the path before Security saw it.

## 10. Request matchers directly impact CSRF, CORS, headers, and sessions

### 10.1. Authorization matchers do not disable CSRF

For a publicly accessible endpoint:

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/feedback").permitAll()
    .anyRequest().authenticated()
);
```

`POST /feedback` **can still be blocked by CSRF** if the app uses the default config and no token is supplied. `permitAll` only skips authorization requirements; this is intentional for public forms.

If a webhook uses no cookies and verifies requests with an independent signature, you can define a **narrow** CSRF exclusion, e.g., Security 7 Servlet:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers(
        PathPatternRequestMatcher.pathPattern(
            HttpMethod.POST, "/webhooks/vendor"
        )
    )
);
```

This only changes how CSRF selects requests; it **does not** authorize the webhook, validate signatures, prevent replay, or guarantee the request entered the intended chain. Never reach for `csrf(csrf -> csrf.disable())` across all APIs just because an upgrade caused a POST test to fail.

### 10.2. CORS preflights also have paths and methods

Preflights use `OPTIONS`, `Origin`, and `Access-Control-Request-Method`, and usually carry no session cookie. Spring Security must be wired with a CORS policy source so preflights are evaluated before authentication. When changing matchers or splitting chains, verify CORS policies on the **right chain** and backend URL.

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Do not use `requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()` as a complete substitute for a CORS policy. CORS requires origin/method/header/credential allowlists; authorization remains an independent concern.

### 10.3. Security headers are written only for requests entering a chain

`X-Content-Type-Options: nosniff`, frame options, cache control, and HTTPS HSTS are managed by Spring Security's header writers under the active configuration. CSP must be declared separately.

If a request matches Servlet `web.ignoring()` or matches no chain at all, headers written by Spring Security can vanish. Therefore, when migrating static paths from `antMatchers("/assets/**").permitAll()` to modern APIs, keep `permitAll()` so requests still pass through security filters, rather than switching to `web.ignoring()` because of an old guide.

When deploying behind a TLS-terminating reverse proxy, verify HSTS on the **public HTTPS response**, not only on backend HTTP. If a chain matches only `/api/**`, its CSP/HSTS config will not automatically apply to `/admin/**` handled by the fallback chain.

### 10.4. Sessions and logout depend on the selected chain

Form login typically uses a session to store `SecurityContext`. If the login URL is `/login` while a chain matches only `/api/**`, the login endpoint created by Spring Security for that chain **may not be reachable at the expected URL**. The same applies to logout, remember-me, request cache, and session strategies.

Configuring an API chain with `SessionCreationPolicy.STATELESS` (Servlet) does not make the form-login web chain stateless; it is a per-chain/design decision. Ensure login/logout endpoints and session cookies flow through the right chain, and test CSRF on state-changing requests.

## 11. Testing Servlet: proving authorization on boundary URLs

The example below assumes the app already has controllers for `/api/public/ping`, `/api/admin/report`, and `/admin/report` returning 200 on valid access, using the filter chain config from section 5 with `spring-security-test` and `MockMvc`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletMatcherRegressionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void adminPathsCannotBeReadByOrdinaryUser() throws Exception {
        mvc.perform(get("/api/admin/report").with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());

        mvc.perform(get("/admin/report").with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanAccessBothAdminRoutes() throws Exception {
        mvc.perform(get("/api/admin/report").with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk());

        mvc.perform(get("/admin/report").with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk());
    }

    @Test
    void publicApiIsReadableWithoutLogin() throws Exception {
        mvc.perform(get("/api/public/ping"))
            .andExpect(status().isOk());
    }
}
```

**Spring Boot version note:** the `@AutoConfigureMockMvc` import in this example targets **Boot 4** (`org.springframework.boot.webmvc.test.autoconfigure`), requiring `spring-boot-starter-webmvc-test` and `spring-boot-starter-security-test`. In Boot 3, the annotation lives in `org.springframework.boot.test.autoconfigure.web.servlet`; check the matching starters for your version. The test code is an illustrative skeleton requiring the described dependencies/handlers; without a controller, it returns 404 even if authorization passes.

To avoid false-passing tests:

- Confirm Spring Security filters are attached to `MockMvc`, especially when building `MockMvc` manually (apply `springSecurity()`).
- Test **both** unauthorized users and authorized users, since a global app error could cause every request to return 403.
- For `/admin/report/`, do not assume a handler always matches; record both the security decision and the handler outcome.
- Test requests with queries, encoded slashes, semicolons, and duplicate slashes through a real integration environment; mock containers do not reproduce all proxy/Servlet container behavior.
- For POST methods, supply a valid CSRF token or isolate CSRF failures from authorization failures; GET tests help isolate matcher logic.

### 11.1. Dedicated CSRF test for state-changing routes

Assuming controller `POST /api/orders` accepts authenticated users:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

// Inside a @Test with MockMvc mvc:
mvc.perform(post("/api/orders").with(user("alice")))
    .andExpect(status().isForbidden());

// A valid token passes CSRF, though the final outcome depends on
// the application's controller, authentication, and authorization.
mvc.perform(post("/api/orders").with(user("alice")).with(csrf()))
    .andExpect(status().isOk());
```

If your controller returns 201/204, update the expectation. If the API uses bearer tokens with a separately evaluated CSRF exemption, expectations will differ; document the **threat model** in the test.

## 12. Testing Reactive: ensuring matchers and filter chains work

In WebFlux, use `WebTestClient` bound to the Spring `ApplicationContext` with `springSecurity()`. Example test for `/api/admin/report`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void adminRouteRequiresAdminRole() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("admin").roles("ADMIN"))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isOk();
}
```

One way to build the client in an integration test:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

The test assumes handlers and roles are defined. If calling a remote server over TCP, `mockUser()` will not authenticate on that remote server; use real credentials or a bound application context test. For POST, use `SecurityMockServerConfigurers.csrf()` to provide a valid token.

### 12.1. Minimum request matrix for each stack

| Input | Target | Expected behavior to verify |
| --- | --- | --- |
| `GET /api/public/ping` unauthenticated | Public matcher | Allowed to reach handler |
| `GET /api/admin/report` as USER | Admin rule | Denied (usually 403) |
| `GET /api/admin/report` as ADMIN | Admin rule | Passes authorization |
| `GET /admin/report` as USER | Fallback chain | Not bypassed by Security |
| `GET /unknown` unauthenticated | Catch-all | 401/redirect or deny per policy |
| `GET /admin/` | Trailing slash | Hits intended rule and handler |
| `GET /ADMIN/report` | Case sensitivity | Sensitive handler is not inadvertently served |
| `GET /api/admin/report?debug=true` | Query | Path rule is unaffected by query string |
| `POST /api/orders` missing/valid CSRF token | CSRF | Distinguishes 403 from valid request |
| `OPTIONS /api/orders` with `Origin` | CORS | Correct allowlist; auth cookies not required for preflight |
| Encoded slash, semicolon, duplicate slash | Firewall/normalization | Does not bypass rules due to path interpretation mismatch |
| Login/logout via configured URLs | Session | Still routed through the right chain after migration |

**Do not check only HTTP 200/403 status.** If a request returns 403 due to CSRF while an admin rule is misconfigured open, the admin test does not prove authorization works. If a request returns 404 because no controller matched even though no chain protected it, the test can mask a vulnerability. Inspect logs, matched chains, response headers, behavior across roles, and server routing.

## 13. Diagnosing common pitfalls when changing matchers

### Issue A — `hasRole("ADMIN")` is configured, yet admin URLs slip through

**Likely causes:** `securityMatcher` excludes the URL from the chain, a higher-priority chain applies a broad rule, or `permitAll` appears before the admin rule. Inspect the list of `SecurityFilterChain`/`SecurityWebFilterChain` beans, `@Order`, and each chain's matchers. Add a fallback covering remaining routes.

### Issue B — `new AntPathRequestMatcher(...)` fails to compile in Security 7

**Likely cause:** legacy matcher classes/methods were removed in generation 7. Use `PathPatternRequestMatcher` for Servlet where appropriate; fix patterns invalid under `PathPattern`. For Reactive, use `ServerWebExchangeMatcher`, not Servlet matchers.

### Issue C — `/api/**/admin` used to run, now fails at startup

**Likely cause:** `PathPatternParser` forbids `**` in the middle of a pattern. Redesign the route or use a specialized matcher if truly necessary, and add anti-bypass tests. Do not replace it with `/**` and `permitAll`.

### Issue D — `/app/admin/**` fails to match when deployed under context path `/app`

**Likely cause:** Security 7 matchers expect paths stripped of the context root. Update the matcher to `/admin/**` (if the servlet is at root) or include the right servlet prefix (if mapped under `/mvc`), then test both public and backend requests.

### Issue E — `/admin` and `/admin/` yield different results

**Likely cause:** trailing slash matching or handler mapping changed, or parsers differ between Security and MVC. Define a canonical URL, redirect if appropriate, and test both URLs. Do not loosen rules until you know whether handlers still map both URLs.

### Issue F — POST returns 403 even when the URL has `permitAll()`

**Likely causes:** CSRF is still enforced for unsafe methods, or CORS preflight is mishandled. Inspect `CsrfFilter`/`CsrfWebFilter`, the CSRF token repository, origins, and CSRF-specific matchers. `permitAll()` does not disable CSRF.

### Issue G — Static assets lack CSP/HSTS

**Likely causes:** `web.ignoring()`, URL matches no chain, or assets are served by proxy/CDN outside Spring. To keep Spring Security response headers, use `permitAll` inside an appropriate chain and configure CSP/HSTS properly for HTTPS.

### Issue H — Same URL behaves differently locally vs. on staging

**Likely causes:** differing context path/servlet mappings, proxy rewrites, encoded slashes, forwarded headers, or container normalization. Log request paths across layers (without exposing credentials), compare matchers, and test over public HTTPS.

### Issue I — `RequestRejectedException` when using matrix variables

**Likely cause:** `StrictHttpFirewall` rejects semicolons or unnormalized URLs. Verify whether the app truly needs matrix variables and whether container and parsers interpret them consistently; only relax the firewall after a risk assessment and variant-URL attack tests.

## 14. Safe matcher upgrade workflow

1. **Lock version baseline:** read resolved `spring-security-web`, `-config`, and `spring-webmvc`/`spring-webflux` from the dependency graph. Choose a compatible Boot/Security set without mixing majors.
2. **Inventory active matchers:** `securityMatcher`, `requestMatchers`, legacy `antMatchers`/`mvcMatchers`, `WebSecurityCustomizer.ignoring()`, CSRF matchers, login/logout, custom filters, and custom matchers.
3. **Diagram the chains:** `@Order` sequence, URLs handled by each chain, and the fallback chain. Highlight all sensitive URLs (admin, billing, settings, actuator, login/logout).
4. **Compare how parsers interpret paths:** context path, servlet path, MVC parser, trailing slash, wildcards, encoded segments, query strings, proxy rewrites, and dispatcher types.
5. **If on Security 6.5:** test `PathPatternRequestMatcherBuilderFactoryBean` per the migration guide, fix legacy patterns, and run tests before upgrading to 7.x.
6. **Migrate to Lambda DSL and new matchers:** use `PathPatternRequestMatcher` in Servlet Security 7 where explicit; keep `ServerWebExchangeMatcher` in WebFlux.
7. **Preserve companion defenses:** CSRF for cookie-based browser requests, CORS policy for preflights, CSP/headers/HSTS on each chain, HTTP firewall, and session/logout.
8. **Run bidirectional tests:** legitimate URLs succeed per role **and** sensitive URLs are blocked; include boundary/encoded URLs, methods/dispatchers, and proxied requests.
9. **Verify production responses:** security headers and actual request paths through CDN/proxy; do not rely solely on `MockMvc`/`WebTestClient`.
10. **Remove obsolete APIs:** once behavior is verified, delete legacy matchers/configs so the project does not mix unpredictable mechanisms.

### Template for documenting matcher decisions on an endpoint

| Field | Example |
| --- | --- |
| Sensitive endpoint | `GET /admin/report` |
| Public URL | `https://example.com/app/mvc/admin/report` |
| Context/servlet path | `/app` / `/mvc` |
| Chain matcher | `/mvc/**` |
| Authorization matcher | `/mvc/admin/**` |
| Permission | `ROLE_ADMIN` |
| Reason for allow/deny | Authorization, CSRF, firewall, routing, or proxy |
| Mandatory tests | USER → 403; ADMIN → handler; trailing slash/encoded URLs cannot bypass |

## 15. Practice exercises

**Exercise 1 — Find the missing-fallback vulnerability.** An application declares only:

```java
@Bean
SecurityFilterChain apiOnly(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .authorizeHttpRequests(a -> a
            .anyRequest().authenticated());
    return http.build();
}
```

The application also exposes `/admin/reports`. Explain why `anyRequest().authenticated()` does not protect that endpoint. Add a fallback chain requiring ADMIN for `/admin/**` and authentication for all remaining URLs; write a test confirming a regular user gets 403.

**Exercise 2 — Migrating wildcards.** A Security 5.x app uses `antMatchers("/documents/**/download")` and `antMatchers("/admin/**")`. Identify which pattern is invalid in `PathPattern`, propose an alternative route/matcher, and write tests for at least three valid URLs and three intentionally tricky URLs.

**Exercise 3 — Context path / servlet path.** An app runs at `/app`, `DispatcherServlet` at `/mvc/*`, and the endpoint is `/admin/list`. Create a matcher with `PathPatternRequestMatcher.withDefaults().basePath("/mvc").matcher("/admin/**")`; explain why `/app` is omitted from the pattern and test with a public proxied request.

**Exercise 4 — CSRF and CORS after migration.** An API has `POST /api/orders` protected by session cookies. The team changes its authorization matcher to `permitAll` expecting POST to no longer need CSRF. Explain the mistake, write missing/valid-token POST tests, and test OPTIONS preflight for valid and invalid origins.

**Exercise 5 — Servlet and Reactive.** Build two independent apps enforcing `/api/public/**` open, `/api/admin/**` requiring ADMIN, and everything else authenticated. Use `PathPatternRequestMatcher`/`SecurityFilterChain` for Servlet and `ServerWebExchangeMatchers.pathMatchers`/`SecurityWebFilterChain` for Reactive. Test with `MockMvc`/`WebTestClient` and list remaining required HTTP protection layers.

## 16. Pre-merge checklist

- [ ] Exact Spring Security, Framework, Boot versions and web stack are confirmed.
- [ ] Active DSL/RequestMatcher generation (5.x, 6.x, or 7.x) is clear; no `AntPathRequestMatcher`/`MvcRequestMatcher` in Security 7.
- [ ] No mid-path `**` patterns remain when using `PathPattern`.
- [ ] All Servlet Security 7 patterns start with `/` and omit the context root; servlet path is properly accounted for.
- [ ] Every chain has a clear scope, proper `@Order`, and a fallback protecting remaining URLs.
- [ ] Authorization rules are ordered from specific to general; no broad `permitAll` shadows sensitive rules.
- [ ] Tested trailing slashes, casing, query strings, encoded paths, double slashes, servlet mappings, and proxy rewrites.
- [ ] Checked dispatcher types, HTTP methods, and login/logout URLs.
- [ ] CSRF/CORS/headers/CSP/HSTS/firewall/sessions remain effective on the right chains.
- [ ] `MockMvc`/`WebTestClient` tests cover authorized users, unauthorized users, and unauthenticated requests.
- [ ] Verified real responses/paths through proxy/container rather than relying on mock results alone.

## Official references

1. [Spring Security 6.5: Preparing for Spring Security 7 — Web Migrations](https://docs.spring.io/spring-security/reference/6.5/migration-7/web.html) — moving to `PathPatternRequestMatcher`, using the factory bean, and absolute URI rules without context root.
2. [Spring Security 6.5: Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html) — `securityMatcher`/`requestMatchers` and choosing `MvcRequestMatcher`/`AntPathRequestMatcher` in generation 6.
3. [Spring Security 7.2: Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/7.2/servlet/authorization/authorize-http-requests.html) — `PathPatternRequestMatcher`, regex, dispatcher types, custom matchers, and authorization.
4. [Spring Security 7.2: Java Configuration](https://docs.spring.io/spring-security/reference/7.2/servlet/configuration/java.html) — multiple `SecurityFilterChain` beans, `@Order`, and chain scoping.
5. [PathPatternRequestMatcher API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/servlet/util/matcher/PathPatternRequestMatcher.html) and [PathPatternRequestMatcher.Builder API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/servlet/util/matcher/PathPatternRequestMatcher.Builder.html) — paths, context root, `basePath`, and HTTP methods.
6. [Spring Framework: Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html) — `PathPattern`, wildcards, URI variables, and differences from `AntPathMatcher`.
7. [Spring Security: HttpFirewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html) — normalized paths, `StrictHttpFirewall`, and URL encoding/matrix variable issues.
8. [Spring Security: Reactive Request Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) — `ServerWebExchangeMatcher` and `pathMatchers`.
9. [Spring Security: Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html), [Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html), and [Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — how matchers affect HTTP protection layers.

**Self-assessment questions:** Why does `securityMatcher("/api/**")` fail to protect `/admin/**` even when it includes `anyRequest().authenticated()`? Why might `/api/**/download` need to be rewritten when upgrading to Security 7? Does context path `/app` belong in `PathPatternRequestMatcher`? Are CORS preflights and CSRF bypassed simply because a URL uses `permitAll()`?
