# Reading APIs, Migration Guides, and Re-testing When Changing Versions

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Upgrading Spring Security without weakening HTTP and browser protection layers: **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, logout, and security chains**, across both **Servlet/Spring MVC** and **Reactive/WebFlux**.  
> **Authoring benchmark:** 2026-11-26. This guide focuses on reading **version-matched** documentation, using migration guides, and verifying via tests; every illustrated API must be verified against your actual project version before use.

## 1. Upgrading Spring Security changes security behavior, not just a version number

Suppose an MVC app has an SPA using cookies/sessions, some Bearer JWT APIs, and an admin area. The team upgrades dependencies, sees the app start, the home page render, and a few endpoints return 200. Declaring the upgrade "done" at that moment is **insufficient**: a POST missing a CSRF token might succeed; CORS preflight might return 401; `/admin/**` might fall outside every security chain; CSP/HSTS might vanish from responses; or session cookies might fail after login/logout.

These changes do not necessarily trigger compile errors. A matcher that still compiles yet parses paths differently, a default security bean no longer auto-configured, or a request handler reading CSRF tokens differently can all introduce **security regressions**.

### Distinguishing four "upgrade complete" criteria

| Criterion | Question | Required evidence |
| --- | --- | --- |
| **Binary compatibility** | Does the project compile, and do packages/APIs still exist? | Dependency graph and compilation |
| **Runtime compatibility** | Do the framework, web server, bean wiring, and startup work? | Startup with real config, integration tests |
| **Behavioral compatibility** | Do login, logout, sessions, CORS, CSRF, and matchers follow the same contract? | Contract/regression tests |
| **Security compatibility** | Are forbidden requests still blocked; are headers, token protection, and firewall intact? | Negative tests, browser/E2E over public HTTPS |

**Core principle:** "Zero compile errors" does not mean "zero security regressions." When changing major versions, always follow **baseline → check versioned docs → small intentional changes → re-test the full HTTP protection contract**.

### What will you be able to do?

1. Locate and read the right **Reference Guide**, **API Javadoc**, **Migration Guide**, **What's New**, release notes, and Spring Boot docs.
2. Determine the **actually resolved** Spring Security version rather than reading a single line in a build file.
3. Inventory deprecated/removed/new APIs and compare before/after behavior.
4. Cross-check key changes from Spring Security 5.8/6.x/6.5 to 7.x.
5. Organize upgrades per web stack, per security chain, and per protection layer.
6. Design Servlet tests with `MockMvc`, Reactive tests with `WebTestClient`, and tests through reverse proxies/HTTPS.
7. Record evidence, rollback criteria, and how to interpret 400/401/403/404 outcomes post-migration.

## 2. Five documentation sources: each answers a different question

Do not start by copying a random snippet into `SecurityFilterChain`. Pick the right source for the question at hand.

| Source | Best answers | What to inspect |
| --- | --- | --- |
| **Reference Guide** | **How** should the framework be configured on a given release line? | Servlet/Reactive tabs, default behaviors, prerequisites, examples |
| **API Javadoc** | Does the exact method/class exist, and what is its signature? | Package, constructors, parameters, return types, `Since`, `Deprecated`, `forRemoval`, linked types |
| **Migration Guide** | Which steps are required to move from source version to target version? | Preparation, opt-in/opt-out, removed APIs, changed defaults |
| **What's New / Release Notes** | What are the new features, impactful changes, and bug fixes? | Major/minor/patch, breaking changes, CVEs if any |
| **Spring Boot/Framework docs** | Are the runtime stack, auto-configuration, servlet engine, proxy, and properties compatible? | BOM, starter/module names, Java baseline, config properties, web application type |

### 2.1. Read in two directions: "source" and "target"

Suppose a project runs Spring Security **6.5.x** and targets **7.0.x**:

```text
1. Capture current dependency graph: exact resolved 6.5.x.
2. Read 6.5 Reference Guide: currently running behavior.
3. Read 6.5 Migration to 7 preparation: prepare new APIs early.
4. Read 7.0 Migration Guide: steps when crossing the major boundary.
5. Read 7.0 Reference Guide + API: available classes/methods at target.
6. Read 7.x release notes up to target patch: extra changes/warnings.
7. Compile + run contract tests + browser/HTTPS smoke tests.
```

If your actual target is 7.2 rather than 7.0, also read changes in **7.1 and 7.2** instead of stopping after the 7.0 guide. When viewing docs on unpinned URLs, always check the version banner at the top of the page; `/reference/` may switch to a newer stable line later.

### 2.2. How to read a Javadoc systematically

Take `PathPatternRequestMatcher` as an example:

1. Read the **package**: `org.springframework.security.web.servlet.util.matcher` — this is a Servlet API, not a WebFlux matcher.
2. Read the **signature** and linked types: implements `RequestMatcher`, operates on `HttpServletRequest`.
3. Read **`Since`**: confirm which release line introduced the class/method; never use a newer target snippet on an older JAR.
4. Read **`Deprecated`/`forRemoval`** and replacement notes. Deprecated does **not** always mean removed immediately; removal on target breaks compilation.
5. Read **semantic notes**: patterns are **relative to the context path**, and non-default servlet paths need `basePath`.
6. Read **Reference Guide/migration examples** to understand how the framework constructs matchers and parser conditions.
7. Turn critical semantics into **tests**. Here, test `/api`, `/api/`, `/api/orders`, servlet mapping `/mvc/*`, proxy rewrites, and URL encoding.

**Categorizing findings from Javadoc:**

| Marker | Exact meaning | Next decision |
| --- | --- | --- |
| `Since: X.Y` | API appeared starting in that line | Verify resolved JARs are recent enough |
| `@Deprecated` | API is discouraged for future use | Read replacement/migration notes; plan refactor |
| `forRemoval=true` | Scheduled for removal under deprecation policy | Prioritize resolving before target major |
| Package change | Class may share a name yet be a different type | Fix imports, bean wiring, and tests |
| Same method name | Does not guarantee identical behavior or parameter types | Check owner class, signature, defaults, and lifecycle |
| New default | Unchanged code may behave differently at runtime | Write before/after tests for default behavior |

### 2.3. Start from "what must be protected", not just method names

When you see a CSRF API change, ask **where tokens are stored, how SPAs obtain them, and whether login/logout clears them?** When you see a new matcher, ask **which previously protected requests might now fall outside the chain?** When you see a new firewall change, ask **which URLs newly return 400 or were previously normalized unsafely?**

API docs tell you a class's shape; the **threat model** turns that knowledge into meaningful tests.

## 3. Determine resolved versions before touching code

### 3.1. Spring Boot, Security, and Framework cannot be chosen piecemeal

Spring Boot manages dependencies through its BOM/dependency management. Upgrading Boot can update Spring Framework, Spring Security, embedded web servers, Jackson, and starters together. Overriding just `spring-security-web` without aligning `spring-security-config` or Framework can cause linkage/class/method failures even when parts of the project compile.

**First step in migration:** capture the resolved versions of:

```text
Java runtime / JDK
Spring Boot (plugin, parent/BOM)
Spring Framework (spring-web, spring-webmvc, or spring-webflux)
Spring Security (security-core, security-config, security-web, security-test)
Session / OAuth2 Resource Server / Authorization Server (if used)
Reactor Netty or Servlet container
Jackson, test libraries, dependency overrides
```

Sample commands developers run in their own project:

```bash
# Maven: inspect resolved dependencies (without editing POM).
./mvnw dependency:tree -Dincludes=org.springframework.security
./mvnw dependency:tree -Dincludes=org.springframework

# Gradle: inspect actual modules on runtimeClasspath.
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-config --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
```

On Windows, use `mvnw.cmd` or `gradlew.bat`. These commands **only illustrate the workflow**; this lesson neither assumes nor claims they were run against a specific project.

### 3.2. "Same major" does not prove compatibility

If the 7.0 Reference Guide recommends a specific Spring Boot 4.0 patch before moving to Spring Security 7, follow the documented upgrade path. Never pair Boot 3.x with Security 7 just because Maven didn't error on one small module.

Likewise, when moving Boot 3 → Boot 4, read Boot's migration guide for:

- Module/starter dependencies and package namespaces.
- Property keys, test auto-configuration/imports, and auto-configuration conditions.
- Servlet vs. Reactive application type and session/cookie settings.
- Forwarded headers, TLS termination, and externalized config.
- Jackson serialization if Security session/auth objects are stored out of process.

If your system uses Spring Session/Redis, **`SecurityContext` serialization compatibility** is part of the rollout/rollback plan—controller unit tests alone are not enough.

### 3.3. The current baseline is a contract, not "keep everything identical"

Not every legacy behavior is safe. If a project previously disabled CSRF everywhere or excluded `/public/**` from the Security chain, migration should not preserve that weak setup. Record the baseline to understand impact, then define a **secure target policy** and intentional changes.

Distinguish clearly:

- **Regression:** an ADMIN URL previously blocked suddenly opens up, or valid CSRF validation stops running.
- **Desired hardening:** a stricter firewall rejects encoded slashes that previously slipped through, or CSP is tightened as planned.
- **Controlled UX change:** form login redirects differently, cookies refresh after logout, or the frontend needs a fresh bootstrap token.

A test shifting from "200 before, 400 after" may be a desirable fix (the request was malformed), **not** a reason to relax the firewall to keep returning 200.

## 4. Map of version changes relevant to HTTP protection

| Line | Notable change | Security checks needed |
| --- | --- | --- |
| **5.2+** | Lambda DSL introduced | Convert legacy `.and()` fluent chaining to Lambda DSL |
| **5.7/5.8** | `WebSecurityConfigurerAdapter` deprecated; bean-based config favored; 5.8 provides migration prep for 6 | `SecurityFilterChain` beans, `UserDetailsService`, `PasswordEncoder`, request matchers |
| **6.0** | `WebSecurityConfigurerAdapter` and legacy `antMatchers`/`mvcMatchers` removed from Java DSL; deferred CSRF loading/BREACH defaults | SPA/form CSRF, matchers, bean-based config |
| **6.2** | `HttpSecurity.apply(...)` for custom DSLs deprecated in favor of `with(...)` | Custom DSLs adding filters/headers/security policies |
| **6.4** | Public Reactive HTTP firewall API introduced (`ServerWebExchangeFirewall`) | `StrictServerWebExchangeFirewall`, rejected handlers, proxy wiring |
| **6.5** | Final 6.x line, with migration preparation toward 7 | Test `PathPattern` matchers, Lambda DSL, clean up deprecated APIs |
| **7.0 Servlet** | `AntPathRequestMatcher`/`MvcRequestMatcher` removed from standard APIs; `PathPatternRequestMatcher` used; Lambda DSL required; `csrf.spa()` added | Servlet/context paths, SPA cookies/headers, CSRF, chain matchers |
| **7.0 Reactive** | Read dedicated WebFlux migration/APIs; do not copy Servlet APIs | `SecurityWebFilterChain`, `ServerHttpSecurity`, Reactive CSRF/CORS/firewall |
| **7.1/7.2+** | Minor releases can continue refining behavior and fixing bugs | Read release notes/What's New for exact target; re-run tests |

**Note:** this table is an **investigation checklist**, not a claim that every app hits every change. Start from your dependency graph and the APIs your project actually uses, rather than making blind edits just because versions differ.

### 4.1. Upgrading 6 → 7 should go through 6.5

Spring Security officially recommends **moving the application to the 6.5 line**, applying preparation steps on 6.5, and then upgrading to 7.0. This helps because many new behaviors are opt-in on 6.5, surfacing differences while you can still roll back within the same major line.

```text
5.x (if currently on 5.x)
   |
   +--> read 5.8 migration/prepare-to-6
   v
6.0–6.4
   |
   +--> upgrade to appropriate 6.5 patch
   +--> opt into 7 behaviors per migration guide
   +--> resolve warnings/deprecations and stabilize regression tests
   v
Prepared 6.5
   |
   +--> upgrade Boot / Framework / Security together as a compatible set
   +--> read 7.0 Migration and subsequent minor/patch notes
   v
7.x
   |
   +--> regression suite, staging HTTPS, controlled rollout
```

Avoid "fixing everything by overriding individual dependencies until it compiles," because untested combinations can break CSRF filters, matchers, JWT authentication, or security headers at runtime.

## 5. Reading migration guides properly: turn guidance into a change log

A migration guide should not be read as copy-paste snippets. Turn each relevant item into a **change record** with at least six fields:

```text
API/behavior changing:
Reason and starting version:
Applicability to this project:
Old code/config -> new code/config:
Risk if missed:
Verification test and rollback path:
```

Example:

| Item | Old state | Target | Mandatory verification |
| --- | --- | --- | --- |
| Servlet URL matcher | `AntPathRequestMatcher` or `MvcRequestMatcher` | `PathPatternRequestMatcher` | Context/servlet paths, slashes, encoding, methods |
| HTTP configuration | `authorizeRequests`/`.and()`/old adapter | `SecurityFilterChain` + Lambda DSL | Chain coverage and rule order |
| Servlet CSRF 5 → 6 | Eager token load, old attribute handler | Deferred loading + XOR masking | Forms, SPA tokens, login/logout |
| Servlet SPA 6.5 → 7 | Custom request handler | `csrf(csrf -> csrf.spa())` where appropriate | Raw cookie/header and token rotation |
| Reactive firewall | No public API before 6.4 | `StrictServerWebExchangeFirewall` in WebFlux 6.4+ | Non-canonical URLs, methods, handler |
| CORS config | Single bean or controller annotations | Stack/chain-specific Servlet/Reactive source | Allowed and disallowed `OPTIONS` |
| HSTS/header writer | Custom/default on old chain | Intentional equivalent policy | Public HTTPS, CSP, `nosniff` |
| Session/identity | Old cookies/serialized `SecurityContext` | Compatible storage/context repository | Login/logout, timeouts, multi-replica |

Each row needs an **owner**, chain scope, and test evidence. Never mark "Done" simply because the IDE shows no red squiggles.

### 5.1. Distinguishing preparation guides from target migration

For 6.5 → 7:

- **Preparation on 6.5:** replace `.and()` DSL, test new `PathPattern` matchers, fix deprecated APIs, and opt into new behaviors **before** the major jump.
- **Target 7.0 migration:** address removed APIs, new modules/serialization, and any post-upgrade differences.
- **7.x Reference:** verify supported configuration idioms on target.
- **Per-patch release notes:** catch changes not covered fully in headline examples.

**Practical example:** a snippet in the 6.5 guide uses `PathPatternRequestMatcherBuilderFactoryBean` for **early opt-in**; that does not mean a Security 7 app should copy that bean verbatim. On 7, the new matcher is already the default per the target guide. Separate "preparation code" from "long-term target code."

### 5.2. Signals to stop migration and investigate

If you see any of the following, do not "fix" it with `permitAll()` or `csrf.disable()`:

- Admin URLs suddenly become reachable without authentication.
- An API chain has `anyRequest().authenticated()`, yet URLs outside `securityMatcher` are permitted.
- Cookie/session browser POSTs succeed without a CSRF token.
- `OPTIONS` preflights from an allowed frontend return 401 or 403.
- `Content-Security-Policy`/`Strict-Transport-Security` disappears over public HTTPS.
- Login redirects to internal HTTP behind a reverse proxy.
- `XSRF-TOKEN` exists, yet the SPA fails to send `X-XSRF-TOKEN`.
- Unexpected 400s appear once the strict firewall is active.
- Sessions drop when requests hit another pod or fail to deserialize.

These are symptoms requiring **HTTP-layer and chain-level evidence**, never reasons to weaken security just to "keep things running."

## 6. Servlet configuration API changes: from adapter/`.and()` to beans and Lambda DSL

### 6.1. Recognizing legacy examples

An older blog post might show:

```java
// LEGACY — illustrates APIs removed in Spring Security 6.
@Configuration
@EnableWebSecurity
class LegacySecurity extends WebSecurityConfigurerAdapter {
    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http
            .authorizeRequests()
                .antMatchers("/public/**").permitAll()
                .antMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
                .and()
            .formLogin();
    }
}
```

**Do not use this as a runnable sample on Spring Security 7**. `WebSecurityConfigurerAdapter` was removed in 6, and `antMatchers`/`authorizeRequests`/`.and()` chaining are no longer valid target 7 syntax.

### 6.2. Modern Servlet configuration

```java
package com.example.security.servlet;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ServletProtectionConfiguration {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/error").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

This snippet shows a chain for **browser form login/sessions**. `csrf(Customizer.withDefaults())` preserves CSRF for unsafe HTTP methods; if the site is a cookie-based SPA, also see section 8. It does not include user stores, controllers, cross-origin CORS sources, full CDN CSPs, or production cookie policies.

### 6.3. Differences to look up in API docs

| Legacy configuration | New configuration to look up | Risk of blindly renaming |
| --- | --- | --- |
| Extending `WebSecurityConfigurerAdapter` | `SecurityFilterChain` bean | Losing default chain or auth beans |
| `authorizeRequests` | `authorizeHttpRequests` | Changed matcher/authorization semantics |
| `antMatchers`/`mvcMatchers` | `requestMatchers`/explicit matchers | Pattern syntax differences, missed servlet paths |
| `.and()` | Lambda DSL | Wrong nesting depth, broken custom configurers |
| `HttpSecurity.apply(customDsl)` | `HttpSecurity.with(customDsl, customizer)` | Altered custom filter registration and ordering |
| `web.ignoring("/public/**")` | Consider `permitAll()` | Public assets lose security headers |
| Global auth inside adapter | `UserDetailsService`, `AuthenticationProvider`, `AuthenticationManager` beans as needed | Users fail to load, mismatched password encoders |

**Do not combine API migration with changing authentication mechanisms at the same time**. First keep existing form login/JWT working on bean/Lambda DSL config and re-test; only then consider changing OAuth2, cookie sessions, or user models.

## 7. Servlet 7 matcher changes: read semantics, not just method names

Spring Security 7 switches Servlet Java DSL request matchers to `PathPatternRequestMatcher`; `AntPathRequestMatcher` and `MvcRequestMatcher` are no longer retained as standard options. What matters is not merely swapping classes, but **which path security sees**.

### 7.1. Context path and servlet path

Deployment example:

```text
Browser calls:       https://example.com/app/mvc/orders/123
Context path:        /app
DispatcherServlet:   /mvc/*
Handler mapping:     /orders/{id}

Matcher path evaluated: /mvc/orders/123
Do not prepend /app to the pattern under test.
```

With Servlet target security using `PathPatternRequestMatcher`:

```java
import static org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher.withDefaults;

PathPatternRequestMatcher.Builder mvc =
    withDefaults().basePath("/mvc");

http.authorizeHttpRequests(auth -> auth
    .requestMatchers(mvc.matcher("/orders/**")).authenticated()
    .anyRequest().denyAll()
);
```

`basePath("/mvc")` lets you write matchers relative to the Servlet prefix. Security paths generally strip the context root; verify servlet mappings and parsers at runtime. If your app uses a custom `PathPatternParser` in Spring MVC, read the Javadoc and configure matchers so Security and `HandlerMapping` share the same pattern semantics.

### 7.2. `securityMatcher` and `requestMatchers` are at different levels

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated()
        );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated()
    );
    return http.build();
}
```

**Reading the formula:** `securityMatcher` decides whether a chain accepts the request; `requestMatchers` selects authorization rules **inside the matched chain**. `anyRequest()` inside the API chain does not protect `/admin/**`. When adding custom chains, Boot may stop creating its default chain, so declare an explicit fallback.

### 7.3. URLs to test when changing matchers

| Path | Question to answer |
| --- | --- |
| `/api` and `/api/` | Does `/api/**` match both under the active parser? |
| `/api/orders` and `/api-v2/orders` | No accidental prefix overlap? |
| `/admin/report` and `/admin/report/` | Any trailing-slash bypass or handler mismatch? |
| `/admin//report` | Safely handled by HTTP firewall/proxy? |
| `/admin%2Freport` | Does encoding make router and matcher disagree? |
| `/mvc/orders/123` with servlet path `/mvc` | Do new patterns include the prefix? |
| `/app/mvc/orders/123` with context root `/app` | Context path omitted from matchers? |
| `/login`, `/logout`, `/error` | Still covered by chains providing filters/login/headers? |
| URLs after ingress rewrite | What path reaches the backend vs. the public URL? |

Never "fix" a URL bug with `requestMatchers("/**").permitAll()`. Measure which chain and handler a request hits; test both the security filter chain and controller routing.

## 8. CSRF migrations: deferred tokens, BREACH, and SPA from 7.0

### 8.1. Lines 5 → 6 changed CSRF token defaults

Spring Security 6 defaults to **deferred loading** and **XOR token presentation** to mitigate BREACH. Apps previously reading raw CSRF tokens via HTML forms/JavaScript may notice tokens look different or stop loading eagerly on every GET.

| Component | Behavior to observe | Regression test |
| --- | --- | --- |
| `CsrfTokenRepository` | Stores token in `HttpSession` or cookie | GET/bootstrap then POST with valid token |
| `CsrfTokenRequestHandler` | Resolves tokens from header/parameter; masking | Form `_csrf` and SPA raw header |
| Deferred loading | Token may only load/issue when needed | Token bootstrap before POST |
| `CsrfAuthenticationStrategy` | Old token cleared on auth success | Log in then fetch new token |
| `CsrfLogoutHandler` | Old token cleared on logout | Log out then refresh before next request |
| CSRF request matcher | Unsafe methods stay protected | POST/PUT/PATCH/DELETE missing token rejected |

Configuring `CookieCsrfTokenRepository.withHttpOnlyFalse()` alone does not solve sending a **raw cookie token** in a header while the default request handler expects a **masked token**. Read the SPA guide for your exact version.

### 8.2. Servlet 7.0+: `csrf.spa()` for cookie-based SPAs

```java
// Servlet HttpSecurity, Spring Security 7.0+
http.csrf(csrf -> csrf.spa());
```

`spa()` is a Servlet convenience configuring a cookie repository and SPA-compatible token handler. It does **not** replace CORS, session management, auth/authorization, CSP, HSTS, or ensuring frontends can read cookies per hostname/path. Never call `spa()` on WebFlux `ServerHttpSecurity.CsrfSpec` as if the two APIs were identical.

### 8.3. Servlet 6.5 and WebFlux need different approaches

| Stack | Appropriate approach |
| --- | --- |
| Servlet 6.5 | `CookieCsrfTokenRepository` + custom SPA request handler per reference when using raw cookies/headers; or a lifecycle-aware token endpoint |
| Servlet 7+ | Consider `csrf(csrf -> csrf.spa())`, verify legacy custom cookie attributes, and test login/logout |
| WebFlux 6/7 | `CsrfWebFilter`/`ServerCsrfTokenRepository`, e.g., `WebSessionServerCsrfTokenRepository` + token endpoint; **never** copy Servlet `CsrfConfigurer.spa()` |
| Bearer-only API with no auto-sent credentials | Can evaluate scoped CSRF exemption per threat model; never apply to browser cookie chains |

**Key post-upgrade test case:** `POST /orders` with a session but **no** CSRF header/parameter must return 403; with a valid token it must pass CSRF. `spring-security-test`'s `with(csrf())` checks that the filter accepts a token, yet **does not prove** the SPA can read `XSRF-TOKEN`—so include E2E cookie/header round-trip tests.

## 9. CORS: similar APIs on paper, different configuration sources across stacks

During upgrades, teams may run Servlet and WebFlux in separate services. In business terms, both allow frontend `https://app.example.com` to call the API; in Java types, **the two CORS sources live in different packages**.

### 9.1. Servlet CORS source

```java
package com.example.security.servlet;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletCorsConfig {
    @Bean
    UrlBasedCorsConfigurationSource corsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
```

Inside Servlet `SecurityFilterChain`:

```java
http.cors(cors -> cors.configurationSource(servletCorsSource));
```

### 9.2. Reactive CORS source

```java
package com.example.security.reactive;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfig {
    @Bean
    UrlBasedCorsConfigurationSource corsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
```

Inside Reactive `SecurityWebFilterChain`:

```java
http.cors(cors -> cors.configurationSource(reactiveCorsSource));
```

These two code files belong to **two independent applications**; they differ by a single import, yet their beans are not interchangeable. The `http.cors(...)` snippets show code **inside methods receiving `HttpSecurity` or `ServerHttpSecurity` and the matching source**. When multiple sources exist, inject the bean explicitly with qualifiers so the wrong CORS source is never picked.

### 9.3. CORS preflight is a contract you must re-test

```http
OPTIONS /orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflights usually **omit session cookies**, so if authentication runs before CORS, requests fail with 401/403. Controller `@CrossOrigin` or `permitAll` for OPTIONS does not prove CORS is properly wired into the security chain.

Tests must verify:

- Valid origins receive the right `Access-Control-Allow-Origin`, allowed methods/headers, and credentials when needed.
- Unknown origins receive **no** CORS permission.
- Wildcard `*` is never combined with credentialed CORS.
- The CORS source matches the right stack, and no proxy/CDN emits conflicting headers.
- When responses vary by origin, caches use appropriate `Vary` headers so origins are never mixed.

**When frontend and API live on different subdomains**, distinguish *cross-origin* from *cross-site*. Correct `Access-Control-Allow-Origin` does **not** guarantee browsers will attach cookies; `SameSite`, `Secure`, `Domain`, `Path`, and third-party cookie policies also apply. Inspect the browser Network tab after migration rather than using `curl` alone.

## 10. Security headers and CSP/HSTS: inspect public responses

A version upgrade can deprecate old header configs or stop applying them due to a new security chain. What matters is **which headers actually arrive on the response the browser receives**.

### 10.1. CSP has no universal default for every app

`Content-Security-Policy` must be defined by the application; Spring Security does not inject a generic policy automatically. Illustrative Servlet config:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        )
    )
);
```

Reactive `ServerHttpSecurity` has its own header DSL with the same goal:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        )
    )
);
```

The syntax looks alike, yet the owner classes differ. If HTML is served by a CDN/frontend server while Spring serves only JSON APIs, CSP **on API responses** does not replace CSP on the HTML page. After migration, test `script-src`, `style-src`, `connect-src`, and `frame-ancestors` on the exact page URLs, especially if the SPA changed origins or CDNs.

Never disable all headers with `headers(headers -> headers.disable())` to fix a UI issue. Relax **only the verified directive** or use `Content-Security-Policy-Report-Only` with a plan to enforce.

### 10.2. HSTS cannot be tested only on localhost HTTP

HSTS is the `Strict-Transport-Security` header emitted over HTTPS. Browsers remember the policy by hostname (and optionally subdomains), not by URL path.

Servlet's DSL uses `httpStrictTransportSecurity(...)`; Reactive's DSL uses `hsts(...)` with different duration types. Do not copy the Servlet configurer into WebFlux. When a reverse proxy terminates HTTPS and forwards HTTP to Spring, verify public scheme, forwarded headers, and trusted proxies to know which layer emits HSTS.

**Post-upgrade header acceptance table:**

| Response | Check | Meaning |
| --- | --- | --- |
| HTML `GET /` over HTTPS | CSP, HSTS, `nosniff`, cache policy | Browser actually receives protection |
| `GET /public/help` | Headers still present on public URL | `permitAll` was not mistakenly swapped for `web.ignoring` |
| `GET /api/public/ping` | API chain's header policy | Does not implicitly inherit browser chain |
| `GET /admin/report` after auth | CSP/HSTS and authorization | Headers coexist with access control |
| CDN static asset | Headers managed by CDN/edge | Do not expect Spring to write headers on bypassed responses |

If headers differ across URLs on the same host, check **which chain ran and where responses originate** before changing APIs. HSTS across multiple chains on one host should stay consistent; do not enable `includeSubDomains`/`preload` without auditing all subdomains.

### 10.3. Right headers do not prove right permissions

A proxy can inject `X-Content-Type-Options` or HSTS even if no Spring Security chain matched. Tests against `/admin/**` must verify authorized and unauthorized users **alongside** header assertions; never use a header's presence as proof that chain authorization ran.

## 11. HTTP firewall: verify versions, defaults, and request boundaries

### 11.1. Servlet and Reactive are two distinct APIs

| Property | Servlet | Reactive |
| --- | --- | --- |
| Strict firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Request object | `HttpServletRequest` | `ServerWebExchange` |
| Reactive public API milestone | N/A | **Spring Security 6.4+** |
| HTTP testing | `MockMvc` | `WebTestClient` |

If Javadoc shows `Since: 6.4` on `ServerWebExchangeFirewall`, do not paste that snippet into WebFlux Security 6.3. Conversely, when upgrading 6.3 → 6.4+, check whether previously accepted abnormal requests now get blocked by the Strict firewall rather than rushing to call `setAllowSemicolon(true)` or `setAllowUrlEncodedSlash(true)`.

### 11.2. Testing abnormal URL rejection

| Request | Goal |
| --- | --- |
| `GET /admin/report`, regular user | Authorization denies |
| `GET /admin//report` | No bypass via double slash |
| `GET /admin/../public` | No bypass via traversal |
| `GET /admin%2Freport` | No divergent encoded-slash parsing |
| `GET /admin;role=1/report` | Explicit semicolon policy |
| `TRACE /public/ping` | Method allowlist enforces threat model |
| `OPTIONS /api/orders` | CORS preflight not accidentally blocked by firewall method allowlist |

Note that HTTP servers/ingresses may reject or normalize requests **before** Spring Security; a 400 from a public URL does not prove the Strict firewall rejected it. Test the firewall bean directly when isolating layers, combined with safe logs and E2E proxy tests.

### 11.3. Spring Security 7.2 change: HTTP method casing

*What's New* 7.2 notes that Spring Framework canonicalizes casing in `HttpMethod.valueOf`. Consequently, `StrictServerWebExchangeFirewall` no longer sees lowercase `get` as distinct from `GET` where canonicalized. Old tests expecting `ServerExchangeRejectedHandler` to fire on lowercase methods may no longer fit.

**Do not confuse** this change with permitting every method: allowlists still block `TRACE` and disallowed methods. If your system needs to inspect raw wire HTTP methods, observe them at the HTTP server/ingress instead of assuming `HttpMethod` preserves original casing.

## 12. Sessions, logout, authentication, and serialization during upgrades

CSRF and firewall changes rarely exist in isolation. Cookie-session browsers can suffer regressions that only appear when users log in/out or when load balancers switch replicas.

### 12.1. Components to test

| Mechanism | Servlet | Reactive | What to verify |
| --- | --- | --- | --- |
| Session | `HttpSession` | `WebSession` | Creation, expiration, renewal, logout |
| Security context | `SecurityContextRepository` | `ServerSecurityContextRepository` | Context stays scoped to session and never leaks |
| CSRF token store | `HttpSessionCsrfTokenRepository` or cookie | `WebSessionServerCsrfTokenRepository` or cookie | Token matches session, refreshes after login/logout |
| Auth manager | `AuthenticationManager` | `ReactiveAuthenticationManager` | No blocking adapters inside Reactive event loop |
| User store | `UserDetailsService` | `ReactiveUserDetailsService` | Users/status/authorities mapped properly |
| Logout | Servlet logout filters/handlers | Reactive logout WebFilters/handlers | Session invalidated / tokens rotated |
| Session serialization | Depends on serialization/proxy/store | Depends on `WebSession`/store | Can old/new replicas read each other's data during rolling deploys? |

If your app stores serialized `SecurityContext` in Redis/JDBC, changing modules or serialization (such as Jackson ecosystem changes when moving to Boot 4/Security 7) can prevent **newer-version replicas from reading older-version sessions**. That is a real rollout/rollback risk. Depending on your stack and org policy, you may need schema migration, bidirectional compatibility, or a planned user re-login.

### 12.2. Login/logout URLs and matchers

Form login/filter-provided endpoints only work when requests enter the chain hosting that filter. A `securityMatcher("/admin/**")` chain with `formLogin` still using `/login` can leave the login endpoint outside the chain. When changing matchers in 7.x, test:

- `GET /login` renders the default or custom login page properly.
- `POST /login` with a valid CSRF token authenticates the user and establishes the session.
- `POST /logout` with a valid token invalidates the session/context and old token.
- Subsequent requests after logout can no longer access `/admin/**` with the old session.
- Error/redirect URLs behind TLS proxies never downgrade to internal HTTP.

### 12.3. Test cookies in real browsers, not only mock requests

`Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` behave differently between local HTTP and staging HTTPS. Such bugs may not appear in `MockMvc`/`WebTestClient.bindToApplicationContext`. Test in real browsers against the public origin, inspecting DevTools Network and cookie jars alongside TLS termination and trusted forwarded headers.

## 13. Reactive migration: do not rename classes and assume Servlet behavior

Spring WebFlux differs from Spring MVC in request types, filter chains, authentication managers, CSRF repositories, and CORS sources. When upgrading, read the **Reactive** sections of migration guides and reference docs instead of applying only the Servlet checklist.

### 13.1. A modern WebFlux configuration

```java
package com.example.security.reactive;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveProtectionConfiguration {

    @Bean
    SecurityWebFilterChain browserChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/error").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

This targets a **browser session/`WebSession`** use case; never apply Servlet's `SessionCreationPolicy.STATELESS` to Reactive. If the service is genuinely a Bearer-only API, configure Reactive Resource Server and an appropriate repository per threat model; never disable CSRF on every WebFlux service merely because it says "Reactive."

### 13.2. Map of non-interchangeable APIs

| Servlet | Reactive | Testing impact |
| --- | --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` | Different configuration builders |
| `SecurityFilterChain` | `SecurityWebFilterChain` | Two different proxy/filter pipelines |
| `RequestMatcher` | `ServerWebExchangeMatcher` | Different path-matching tests |
| `authorizeHttpRequests`/`requestMatchers` | `authorizeExchange`/`pathMatchers` | Stack-specific rule tests |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` | Token/session lifecycle tests |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` | Header/raw/XOR token handling |
| Servlet `CorsConfigurationSource` | `org.springframework.web.cors.reactive.CorsConfigurationSource` | Test OPTIONS on the right pipeline |
| `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` (6.4+) | Test URL encoding/method rejections |
| `MockMvc` | `WebTestClient` | Different security test wiring |

**Identical method names do not imply identical request handlers**. For instance, `http.csrf(Customizer.withDefaults())` exists on both DSLs, yet repositories, filters, token presentation, and `ServerWebExchange`/`HttpServletRequest` differ.

### 13.3. Multi-chain Reactive also requires a fallback

```java
@Bean
@Order(1)
SecurityWebFilterChain api(ServerHttpSecurity http) {
    return http
        .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .pathMatchers("/api/public/**").permitAll()
            .anyExchange().authenticated()
        )
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain fallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

This snippet illustrates **chain selection** only; HTTP Basic APIs can still carry CSRF risk if browsers auto-attach credentials. Never assume the sample API chain is automatically safe to disable CSRF. In real code, add CORS, CSP, HSTS, session/entry point settings, and user sources suited to each chain.

If a narrow `/api/**` chain is declared **without a fallback**, `/admin/**` may drop outside the security pipeline. Test `securityMatcher`/`@Order` even when moving from 6.5 to 7.0 without changing any URLs.

## 14. Designing a regression suite: which tests must stay?

### 14.1. Test by threat model, not just popular endpoints

Build a matrix runnable **before** and **after** upgrading. Usually you need at least these categories:

| Protection area | Negative request (must be blocked) | Positive request (must succeed) | Common upgrade failure |
| --- | --- | --- | --- |
| Authentication | Unauthenticated private GET | Authenticated GET | Entry point/provider bean changed |
| Authorization | USER calling `/admin/**` | ADMIN calling `/admin/**` | Matcher/role prefix changed |
| Chain coverage | URL outside API chain | Fallback URL with valid login | Default chain no longer generated |
| Servlet/browser CSRF | POST missing/invalid token | POST with valid token | Handler/XOR/deferred tokens |
| SPA cookie/header | Cookie auto-sent without CSRF header | Raw cookie token sent in header | Cookie hostname/rotation |
| CORS | OPTIONS from disallowed origin | OPTIONS from allowlisted origin | Wrong source, 401 preflight |
| CSP | HTML missing CSP or overly relaxed | Valid header, frontend loads expected assets | Header writer on another chain |
| HSTS | Public HTTPS missing HSTS when required | HTTPS emits right HSTS | Proxy scheme/headers |
| Firewall | `/admin//x`, encoded slash, `TRACE` | Canonical URL / allowed method | Strict defaults changed |
| Session/login | Old cookie accesses after logout | New login/session works | Serialization/session store |
| Logout/CSRF token | Reusing old token after logout | Bootstrap fresh token then POST | Token rotation |
| Context/servlet path | `/app/mvc/admin/**` missed | Role enforced in MVC | `PathPattern` migration |
| Management port | Private Actuator exposed publicly | Health endpoint properly scoped | Context/auto-config |
| Proxy rewrite | Public URL hits wrong chain | Canonical URL hits intended chain | Prefix/forwarded headers |

**Negative tests are especially valuable:** "Nobody reaches ADMIN without privilege" and "cookie-session POST without a token is still blocked" are stronger invariants than the home page returning 200.

### 14.2. Split the suite into four tiers

```text
Tier A — Unit tests
  Matchers, firewall, token handler, authorization decisions, property validation

Tier B — Spring integration tests
  MockMvc or WebTestClient with real Spring Security filters/beans

Tier C — HTTP tests (real process)
  Real server port, cookie jar, JWT decoder, login/logout, preflight

Tier D — Staging/HTTPS behind ingress
  Public URLs, TLS termination, CSP/HSTS, forwarded headers,
  CDN/edge, cross-replica sessions, browser behavior
```

Tier B can pass while Tier D fails because a proxy strips `Set-Cookie` or a cross-origin frontend cannot read the CSRF cookie. Conversely, a 400 at the edge can hide a broken authorization matcher on the backend. You need evidence across multiple tiers.

### 14.3. Expected status by security mechanism

| Case | Typical status | Source to verify |
| --- | --- | --- |
| Bearer API missing token | 401 | Authentication entry point |
| Browser not logged in | 302 to login or another entry point | `formLogin`/exception handling |
| Logged-in user lacking ADMIN | 403 | Authorization |
| POST missing CSRF | 403 | CSRF filter |
| OPTIONS wrong origin | Often 403 / no CORS headers | CORS source/proxy |
| URL rejected by Strict firewall | Usually 400 | Firewall or HTTP parser |
| URL with no handler | 404 | Routing; or custom rejected handler |
| Method unsupported by handler | 405 | Routing; though firewall may block earlier |

**Never diagnose from status alone.** The same 403 can come from CSRF, authorization, or CORS. Tests should explicitly supply users, CSRF tokens, and headers to isolate the cause.

## 15. Illustrative Servlet test suite with `MockMvc`

These examples assume `MockMvc mvc` is wired with Spring Security and test controllers for `GET /public/ping`, `GET /admin/report`, and `POST /orders` return HTTP 200 for valid requests. If real handlers return 201/204, match the contract.

### 15.1. Authentication and authorization

```java
import org.junit.jupiter.api.Test;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void publicAndAdminAuthorizationSurviveUpgrade() throws Exception {
    mvc.perform(get("/public/ping"))
        .andExpect(status().isOk());

    mvc.perform(get("/admin/report")
            .with(user("viewer").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(get("/admin/report")
            .with(user("admin").roles("ADMIN")))
        .andExpect(status().isOk());
}
```

`with(user(...))` provides test authentication; it does **not** prove the real user store or password encoder works after migration. Include login flow tests with real fixture credentials too.

### 15.2. CSRF remains enabled in the browser chain

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void browserPostStillNeedsCsrfToken() throws Exception {
    mvc.perform(post("/orders").with(user("viewer")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders")
            .with(user("viewer"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders")
            .with(user("viewer"))
            .with(csrf()))
        .andExpect(status().isOk());
}
```

This is a **`CsrfFilter` regression test**, yet it does not verify that an SPA can read the cookie token. When using `csrf.spa()` from 7.0, add a test where `GET /csrf` issues `XSRF-TOKEN` and POST sends real `Cookie: XSRF-TOKEN` and `X-XSRF-TOKEN`.

### 15.3. CSP/HSTS on matching responses

```java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

@Test
void servletHeadersAreStillApplied() throws Exception {
    mvc.perform(get("/public/ping").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().exists("Content-Security-Policy"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().exists("Strict-Transport-Security"));
}
```

`secure(true)` simulates HTTPS on a Servlet mock request; it does **not** verify the public proxy is configured properly. After migrating, run real HTTP tests over TLS/ingress to inspect HSTS and `Secure`/`SameSite` cookies.

### 15.4. Allowed and disallowed CORS origins

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;

@Test
void servletCorsPreflightRemainsRestricted() throws Exception {
    mvc.perform(options("/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "content-type,x-csrf-token"))
        .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://app.example.com"));

    mvc.perform(options("/orders")
            .header("Origin", "https://untrusted.example")
            .header("Access-Control-Request-Method", "POST"))
        .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
}
```

This tests a **properly configured CORS source**. Negative preflights may return 403 or another status, yet must never grant `Access-Control-Allow-Origin` to an unknown origin. When creating `MockMvc` manually, verify `springSecurity()` is applied.

## 16. Illustrative Reactive test suite with `WebTestClient`

Reactive tests must run inside the real WebFlux application context with `springSecurity()` applied. Binding the client directly to an arbitrary handler without Security WebFilters means "endpoint returns 200" proves nothing about chains, firewall, CORS, or CSRF.

### 16.1. Configuring the test client

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`applicationContext` and `client` belong in the test class fixture. This illustrates client creation for integration tests, not a standalone Java class.

### 16.2. Authorization and CSRF across version transitions

Assuming the WebFlux router/controller exposes `GET /public/ping`, `GET /admin/report`, and `POST /orders` returning HTTP 200 when valid:

```java
import org.junit.jupiter.api.Test;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveSecurityContractSurvivesUpgrade() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("admin").roles("ADMIN"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isOk();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

Spring Security Test's `mockUser()` does not prove the real authentication service can query users or verify passwords. Add real login/session or resource-server JWT integration tests where used. `csrf()` proves the filter accepts a test-supplied token; for Reactive SPAs, also test `GET /csrf` or cookie-token flows separately.

### 16.3. Reactive firewall when upgrading to 6.4+

To test `StrictServerWebExchangeFirewall` directly without relying on routers, use `MockServerWebExchange` and Reactor `StepVerifier`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void strictReactiveFirewallRejectsSuspiciousPath() {
    var firewall = new StrictServerWebExchangeFirewall();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/admin;mode=x/report")
    );

    StepVerifier.create(
        Mono.defer(() -> firewall.getFirewalledExchange(exchange))
    )
        .expectError(ServerExchangeRejectedException.class)
        .verify();
}
```

This requires `spring-security-web` 6.4+ and `reactor-test`. Unit-testing `new StrictServerWebExchangeFirewall()` does **not** verify that the application's `WebFilterChainProxy` uses the intended firewall bean. Combine it with `WebTestClient` integration and public HTTP tests.

### 16.4. CORS headers and CSP on WebFlux

```java
@Test
void reactiveCorsAndCspAreStillPresent() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().exists("Content-Security-Policy")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");

    client.options().uri("/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers", "content-type,x-csrf-token")
        .exchange()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin", "https://app.example.com");

    client.options().uri("/orders")
        .header("Origin", "https://untrusted.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectHeader().doesNotExist("Access-Control-Allow-Origin");
}
```

These expectations assume a Reactive `CorsConfigurationSource` configured as in section 9. Rejected-origin statuses may vary, yet CORS must never be granted. Verify HSTS over public HTTPS or a genuinely secure exchange; do not expect in-memory `WebTestClient` to simulate full TLS termination automatically.

## 17. Public HTTP testing and post-startup diagnostics

### 17.1. CORS, CSP, and HSTS on staging

These commands use illustrative hostnames. Run them only against systems you are authorized to test:

```bash
# Valid CORS preflight.
curl -i -X OPTIONS "https://api.staging.example.com/orders" \
  -H "Origin: https://app.staging.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"

# Invalid CORS preflight.
curl -i -X OPTIONS "https://api.staging.example.com/orders" \
  -H "Origin: https://untrusted.example" \
  -H "Access-Control-Request-Method: POST"

# Headers seen by browsers over public HTTPS.
curl -i "https://app.staging.example.com/"
curl -i "https://api.staging.example.com/public/ping"
```

**Checking CORS with `curl` does not replace browser tests**: `curl` enforces neither Same-Origin Policy nor browser cookie rules. It only lets you observe HTTP responses. Inspect CSP on the frontend HTML response itself, and HSTS over public HTTPS.

### 17.2. CSRF cookie round-trip

For a **cookie-based Servlet SPA**:

```text
GET /csrf
  -> receives Set-Cookie: XSRF-TOKEN=T (when needed)

POST /orders
  Cookie: JSESSIONID=...; XSRF-TOKEN=T
  WITHOUT X-XSRF-TOKEN
  -> expected to be blocked by CSRF

POST /orders
  Cookie: JSESSIONID=...; XSRF-TOKEN=T
  X-XSRF-TOKEN: wrong
  -> expected to be blocked by CSRF

POST /orders
  Cookie: JSESSIONID=...; XSRF-TOKEN=T
  X-XSRF-TOKEN: T
  -> expected to pass CSRF and proceed to authorization/handler
```

Never paste real tokens or sessions into public logs or docs. Use a cookie-aware test client or E2E browser across login/logout. With cross-origin frontends, JavaScript **cannot read the API's host-only cookies** even with valid CORS; test a token bootstrap or BFF architecture.

### 17.3. Abnormal URLs and reverse proxies

```bash
# Use only on authorized staging/sandbox environments.
curl --path-as-is -i \
  "https://api.staging.example.com/admin//report"

curl --path-as-is -i \
  "https://api.staging.example.com/admin;v=1/report"
```

`--path-as-is` reduces client-side path normalization in `curl`; it **does not guarantee** ingress/Reactor Netty/Servlet containers leave the path unmodified. On 400, verify which layer blocked it. On 404, never assume Security ran; it could be routing or a custom rejection handler.

### 17.4. Checking redirects and cookies behind a TLS proxy

After upgrading Boot/Security, the reverse proxy may pass `Forwarded`/`X-Forwarded-Proto` differently, or the app may change how it reads them. Verify:

- Does login/redirect `Location` use **public HTTPS** and the right hostname?
- Do session cookies carry `Secure`/`HttpOnly`/`SameSite`/`Path` per policy?
- Does HSTS over public HTTPS have the intended `max-age`/`includeSubDomains`?
- Do login cookies survive redirects and multiple replicas?
- Does the proxy strip/overwrite client-supplied forwarded headers to block spoofing?
- Is `/admin/**` on the public URL rewritten into a backend path matching the intended chain?

If a proxy serves static assets or frontend HTML instead of Spring, app-level Security headers apply only to responses passing through the app; edge/CDN layers need their own verified policies.

## 18. Safe, gated version upgrade process

### Phase A — Inventory and baseline

1. Lock current code/config state and the resolved dependency graph.
2. Record Spring Boot/Framework/Security/JDK, web application type, server/ingress, session store, and related starters.
3. Diagram every `SecurityFilterChain`/`SecurityWebFilterChain` with its `@Order` and matcher.
4. Write a manifest for CSRF, CORS, CSP, HSTS, firewall, sessions, authentication, authorization, and login/logout.
5. Run the baseline regression suite (including negative tests) on the old version, recording outcomes and known exceptions.

### Phase B — Reading and categorizing documentation

6. Locate pinned docs for both **source version** and **target version**.
7. Read migration preparation (e.g., 6.5 → 7), target migration, and relevant minor/patch release notes.
8. Open Javadocs for active APIs: note `Since`, `Deprecated`, replacements, signatures, default behaviors, and web stack.
9. Classify every change: compile-time, runtime default, URL matching, HTTP protocol, session serialization, or security behavior.
10. Enter items into the change-record table with tests and owners.

### Phase C — Controlled refactoring

11. Refactor DSL/beans **without** unintentionally changing authentication mechanisms.
12. Test `PathPattern` migration, recalculating context/servlet paths and proxy rewrites.
13. Keep CSRF for browser cookies; update token handlers/SPA integration for the exact version.
14. Keep CORS sources aligned with stack/chain, along with strict CSP/HSTS and firewall policies.
15. Ensure a fallback security chain exists and login/logout URLs reside in the right chain.

### Phase D — CI and staging

16. Compile and run unit/integration tests for Servlet/Reactive and the real app.
17. Run the exact same HTTP contract matrix on source and target versions; separate **expected** changes from **regressions**.
18. Deploy to staging with **production-like TLS/ingress/session topology**; test CORS/CSRF/cookies/headers/redirects in browsers and HTTP clients.
19. Test rolling deploys with session stores/schemas if clustered; verify compatibility and rollback.
20. Verify Actuator/management context/ports, rate limits, WAF, and logs so no sensitive info leaks.

### Phase E — Rollout and post-deploy verification

21. Run a canary or rolling rollout with a rehearsed rollback procedure.
22. Monitor 401/403 spikes (separating CSRF vs. auth), firewall 400 rejections, CORS preflights, CSP reports, and session churn.
23. Re-verify HTTP contracts from public URLs; never rely on "the UI feels like it still works."
24. Close the migration only when test evidence, reviews, and any remaining technical debt are documented.

**Release gate:** any regression letting unprivileged or CSRF-missing requests succeed, exposing admin endpoints, or dropping required security headers/cookies must never be brushed off as a "minor UI issue."

## 19. Runbook: reading symptoms and selecting docs/APIs to check

### Issue A — `Cannot resolve method 'spa'` during CSRF migration

**Check:** did the project resolve `spring-security-config` 7.0+? Does the code use Servlet `HttpSecurity` or Reactive `ServerHttpSecurity`? `CsrfConfigurer.spa()` is a **Servlet API from 7.0 onward**, absent in 6.5 and WebFlux.

**Fix:** check Javadoc signatures and stack-matched migration docs. Never add Servlet dependencies to WebFlux to satisfy compilation; use Reactive CSRF/token-endpoint patterns or 6.x SPA handlers.

### Issue B — `AntPathRequestMatcher`/`MvcRequestMatcher` no longer compile

**Check:** target 7.x and removed APIs. Read 6.5 **Web Migrations**, `PathPatternRequestMatcher` docs, context/servlet path notes, and parser rules.

**Fix:** adopt the right matcher, fix imports and pattern semantics, and test URLs with/without trailing slashes, context roots, servlet paths, encodings, and proxy rewrites. Never open `/**` to dodge tests.

### Issue C — After migration, `/admin/**` becomes public

**Check:** number of `SecurityFilterChain` beans, `@Order`, `securityMatcher`, fallback chains, and rule order. Read Java Configuration for your exact version.

**Fix:** add a proper fallback/deny-by-default chain and test USER vs. ADMIN on direct and proxied routes. `anyRequest()` applies **only inside** the matched chain.

### Issue D — SPA JSON POST returns 403 after login/logout

**Check:** `XSRF-TOKEN` cookie, `X-XSRF-TOKEN` header, deferred tokens, BREACH XOR handler, token rotation, and sessions. Distinguish `MissingCsrfTokenException` from `InvalidCsrfTokenException` before blaming authorization.

**Fix:** bootstrap fresh tokens after auth/logout, use `spa()` on Servlet 7 where appropriate or version-matched handlers; never disable browser CSRF.

### Issue E — CORS preflight returns 401 while same-origin GET works

**Check:** does `OPTIONS` traverse the right chain/CORS filter before authentication? Are Servlet/Reactive `CorsConfigurationSource` classes from the right package? Do origins match scheme/host/port and allowed headers/methods?

**Fix:** configure the matching CORS source and test preflights. `permitAll()` on OPTIONS does not replace a CORS policy, and valid CORS does not replace CSRF.

### Issue F — CSP/HSTS missing on certain endpoints

**Check:** which chain did responses enter, were any in `web.ignoring()`, or did a CDN/ingress serve them directly? Was HSTS measured over public HTTPS?

**Fix:** attach headers to the right chains/edge, preserve application-defined CSP, keep HSTS consistent per hostname, and verify forwarded headers/trusted proxies.

### Issue G — Unusual URL requests return 400 after upgrading 6.3 → 6.4+

**Check:** Reactive `StrictServerWebExchangeFirewall` rejecting paths/methods/headers, or ingress/HTTP server blocking earlier? Check Javadoc `Since: 6.4` and unit-test the firewall directly.

**Fix:** fix client/proxy/URL contracts where feasible. Never use `ServerWebExchangeFirewall.INSECURE_NOOP`, `setUnsafeAllowAnyHttpMethod(true)`, or unreviewed encoded-slash/semicolon exceptions.

### Issue H — Lowercase `get` method test behaves differently in 7.2

**Check:** Spring Framework's `HttpMethod.valueOf` canonicalizes casing; `StrictServerWebExchangeFirewall` may no longer observe lowercase as a distinct value. Read *What's New 7.2*.

**Fix:** update regression tests for the version. If raw wire request lines must be inspected, monitor at the HTTP server/ingress rather than loosening allowed method lists.

### Issue I — Login redirects to `http://service:8080` instead of public HTTPS

**Check:** Boot forwarded-header strategy for your version, trusted ingress, scheme/host, and filter/redirects. Never trust client-supplied `X-Forwarded-*`.

**Fix:** fix proxy trust and config per Boot migration docs, and test login/logout over public HTTPS. Never hardcode redirect URL overrides in controllers as a band-aid.

### Issue J — Logged-in users get mass-logged out during rolling deploys

**Check:** session serialization, `SecurityContext` codecs, Jackson versions, Redis/JDBC stores, cookie flags, and session ID rotation. Read Boot/Security serialization migration notes.

**Fix:** verify cross-replica session compatibility, plan schema migration or planned re-login, and test rollback with realistic protected session data.

### Issue K — `with(csrf())` and `mockUser()` pass, yet production fails

**Check:** did tests actually run security filters? Were real auth providers/JWT decoders, cookie hostnames, browser CSP, CORS preflights, TLS proxies, and session stores tested?

**Fix:** add HTTP E2E tests through public ingress and real logins with test accounts. Test helpers isolate parts of security behavior and do not represent full production browsers.

## 20. Practice exercises

### Exercise 1 — Reading Javadoc and verifying availability

Look up `PathPatternRequestMatcher`, `CsrfConfigurer.spa()`, and `StrictServerWebExchangeFirewall` in Javadocs for lines 6.3, 6.5, and 7.0. Record package, `Since`, owner stack, method signature, and one test to write. Explain why `WebFilterChainProxy` existing longer does not mean the public Reactive firewall API existed in WebFlux 5.x.

### Exercise 2 — Creating a migration plan for Boot 3/Security 6.5 → Boot 4/Security 7

Given a Servlet app with form login, SPA cookies, `/api/**` for JWT, and `/admin/**` for sessions, build a change matrix covering DSL, request matchers, SPA CSRF, security chains, CORS, CSP/HSTS, and session serialization. Define go/no-go criteria and rollback steps.

### Exercise 3 — `PathPattern` and servlet paths

A Servlet app deploys under context path `/app`, `DispatcherServlet` mapped to `/mvc/*`, handler `/orders/123`. Write a matcher protecting `/mvc/orders/**` using `PathPatternRequestMatcher.Builder.basePath`, then test public URL `/app/mvc/orders/123` plus trailing-slash/encoded-slash variants. Why is `/app` omitted from the matcher?

### Exercise 4 — SPA CSRF after login/logout

An SPA uses the `XSRF-TOKEN` cookie and sends raw tokens via `X-XSRF-TOKEN`. After login/logout, POST requests return 403. Distinguish stale CSRF tokens, BREACH handlers, deferred tokens, and sessions. Design a bootstrap flow and at least three negative tests (missing token, invalid token, stale token).

### Exercise 5 — Servlet vs. Reactive CORS

Build two independent apps sharing allowlist `https://app.example.com`, configuring CORS sources from the right packages. Using `MockMvc` and `WebTestClient`, test OPTIONS for valid and disallowed origins with `Access-Control-Request-Headers: x-csrf-token`. Explain why two identically named `UrlBasedCorsConfigurationSource` classes are not interchangeable.

### Exercise 6 — Firewall and 400 errors

Upgrade WebFlux Security 6.3 to 6.5. `/admin;mode=1/report` now returns 400; a developer wants to enable `setAllowSemicolon(true)`. Identify the rejecting layer, explain path-ambiguity risks, propose client fixes, and define required negative tests before considering an exception.

### Exercise 7 — HSTS behind a proxy

Staging uses public HTTPS with an HTTP backend. `MockMvc`/`WebTestClient` see headers, yet browsers miss HSTS or get redirected to HTTP. Diagram the path, identify who owns each header, check the forwarded-header strategy, trusted proxies, and final responses.

### Exercise 8 — Session compatibility during rolling deploys

Two versions of an app share a Redis session store where `SecurityContext` serialization changed after migration. Build a test matrix: log in on old pod and hit new pod; log in on new pod and hit old pod; logout and rollback. Decide when side-by-side rollout is safe versus when schema migration or forced re-login is required.

## 21. Checklist when reviewing a Spring Security upgrade Pull Request

- [ ] Recorded **exact source/target versions**, BOM/patches, and actual resolved dependency graph.
- [ ] Read the **version-matched** Reference Guide, API/Javadoc, migration preparation, target migration, and release notes.
- [ ] Cataloged removed/deprecated APIs, changed defaults, stack differences, and applicability conditions.
- [ ] Servlet code uses neither `WebSecurityConfigurerAdapter` nor legacy `.and()` for target 7; Lambda DSL has proper scope.
- [ ] `PathPatternRequestMatcher` and rule paths tested with context/servlet paths, trailing slashes, encoded URLs, and proxy rewrites.
- [ ] Inventoried `SecurityFilterChain`/`SecurityWebFilterChain`, `@Order`, chain matchers, and fallbacks; no sensitive URL sits outside all chains.
- [ ] Browser cookie/session CSRF stays enabled; POSTs missing or sending invalid tokens are rejected; valid tokens succeed.
- [ ] SPA tokens tested with real cookie/header round-trips; tokens refresh after login/logout.
- [ ] WebFlux does not use Servlet's `CsrfConfigurer.spa()`, `HttpSessionCsrfTokenRepository`, or `StrictHttpFirewall`.
- [ ] CORS sources match stack/chain; OPTIONS preflights for valid/invalid origins tested; credentialed CORS never uses wildcards.
- [ ] **Frontend HTML** CSP policy is accurate rather than relying on JSON API CSP; HSTS verified over public HTTPS.
- [ ] Static/public URLs still receive required security headers; `permitAll()` and `web.ignoring()` are not confused.
- [ ] Firewall keeps strict defaults; abnormal URLs and HTTP methods tested per version and real ingress.
- [ ] Sessions, cookie flags, login/logout, rotation, and cross-replica serialization are tested.
- [ ] Management port/Actuator, error/forward dispatches, redirects, and proxy forwarded headers are verified.
- [ ] Suite includes negative, positive, unit/integration, and browser/staging HTTP tests, documenting intentional changes.
- [ ] Post-deploy monitoring covers 401/403, CSRF, CORS, CSP, firewall rejections, and session churn without logging secrets.
- [ ] Rollback covers code, config, cookie/session stores, and long-lived headers like HSTS.

## Official references

1. [Spring Security — Migrating to 7.0](https://docs.spring.io/spring-security/reference/migration/index.html) — recommends preparing on 6.5 and steps to 7; verify the version shown at the top of the page.
2. [Spring Security 6.5 — Configuration Migrations](https://docs.spring.io/spring-security/reference/6.5/migration-7/configuration.html) — Lambda DSL, `.with()`, `dispatcherTypeMatchers`, and related APIs.
3. [Spring Security 6.5 — Web Migrations](https://docs.spring.io/spring-security/reference/6.5/migration-7/web.html) — `PathPattern` matchers, servlet paths, login filters, and HTTP changes.
4. [Spring Security 7.0 — What's New](https://docs.spring.io/spring-security/reference/7.0/whats-new.html) — removals and new APIs in major version 7.
5. [Spring Security 7.0 — Servlet Java Configuration](https://docs.spring.io/spring-security/reference/7.0/servlet/configuration/java.html) — `SecurityFilterChain`, chain matchers, ordering, and fallbacks.
6. [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`/`SecurityWebFilterChain`.
7. [Spring Security — PathPatternRequestMatcher Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/servlet/util/matcher/PathPatternRequestMatcher.html) — context/servlet path semantics and parser behavior.
8. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html), [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — token repositories/handlers, SPA, deferred tokens/BREACH, and testing.
9. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html), [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — preflights and configuration sources.
10. [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html), [Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — CSP/HSTS and defaults.
11. [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html), [Reactive Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — URL normalization, method allowlists, and rejections.
12. [Spring Security 6.5 API — ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html) — `Since: 6.4`.
13. [Spring Security 7.2 — What's New](https://docs.spring.io/spring-security/reference/7.2/whats-new.html) — method casing change in `StrictServerWebExchangeFirewall`.
14. [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html), [MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html), and [WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — wiring Security filters into tests.
15. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html), [Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html), [Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — verifying configuration against your resolved Boot version.

**Self-assessment:** When upgrading Spring Security, why is passing compilation insufficient? How do you distinguish an API with `Since: 7.0` from one used only in 6.5 migration preparation? Why does `securityMatcher` differ from `requestMatchers`? How can deferred/BREACH CSRF changes break an SPA? Why must you test HSTS over public HTTPS and CORS OPTIONS before authentication? If an admin URL newly returns 200, what evidence helps pinpoint whether the matcher, chain, authorization, or proxy caused it? And at what point do you halt rollout or trigger rollback?
