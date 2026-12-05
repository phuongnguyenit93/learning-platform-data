# Request Matcher Changes and Path Semantics

## 1. The Problem: Changing a Matcher Can Shift Access Boundaries

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply Spring Security's HTTP and browser protection layers—**CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**—across both **Servlet** and **Reactive/WebFlux**. In the **Upgrades and Compatibility** chapter, the lesson **“Request Matcher Changes and Path Semantics”** focuses on a subtle upgrade hazard: **configuration code still compiles, yet the set of protected requests may no longer match what it used to be**.

Consider a learning platform with these paths:

- `/assets/public/**` holds JavaScript, CSS, and images that are **genuinely public**.
- `/account/**` holds personal documents and profile update operations.
- `/admin/**` is restricted to administrators.
- `/api/public/catalog` is a public catalog served to selected partner origins via CORS.
- `/api/private/**` is a private API using bearer tokens or sessions depending on architecture.
- `/isolated/**` serves pages needing COOP/COEP; `/auth/popup-launcher` serves OAuth popups.

A developer converts the legacy configuration:

```java
// LEGACY SYNTAX: for comparison only.
http.authorizeRequests()
    .antMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated();
```

into:

```java
// Modern component-based Servlet syntax.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated());
```

This is a common migration step, yet it is **insufficient to prove identical semantics**, because the underlying matcher selected, how paths are viewed, and request conditions can change across **Spring Security versions, Spring MVC, Servlet mappings, path parsers, proxies, and the HTTP firewall**.

A vulnerability might appear only at `/admin` (without a trailing slash), `/portal/admin/users` (behind a reverse proxy), abnormally encoded paths, a `POST` sharing a prefix with public files, or requests forwarded via `FORWARD`. Each represents a **distinct request in security semantics**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **matchers that select a security chain** from **matchers that decide authorization rules inside a chain**.
2. Understand and compare Servlet matcher families: Ant-style, Spring MVC, PathPattern, regex, and custom `RequestMatcher` per exact version.
3. Analyze the impact of `contextPath`, `servletPath`, path-info, trailing slashes, HTTP methods, percent-encoding, and proxy rewrites.
4. Evaluate the boundary between **`StrictHttpFirewall`**, path matching, and business-level access control.
5. Design accurate matchers for Servlet/Reactive, CSRF, CORS, security headers, and sessions without widening `permitAll`.
6. Write a **positive/negative** regression matrix with MockMvc, WebTestClient, and real HTTP/browsers before approving an upgrade.

## 2. Terms to Distinguish Before Editing Code

| Term | Meaning in protection design | Example |
| --- | --- | --- |
| **Origin** | Browser scheme + host + port | `https://learn.example.com:443` |
| **Site** | Distinct from origin; typically schemeful registrable domain | Two subdomains share a site yet have different origins |
| **Context path** | Path prefix where the web application is mounted | App mounted under `/learning` |
| **Servlet path** | URL portion mapped to the Servlet in a Servlet request | DispatcherServlet mapped under `/portal/*` |
| **Path info** | Remaining portion depending on Servlet mapping | Distinguished from `servletPath` when matchers inspect paths |
| **Security chain matcher** | Decides whether a chain processes the request | `securityMatcher("/api/**")` |
| **Authorization request matcher** | Inside a chain, decides which permission rule applies | `requestMatchers("/admin/**").hasRole("ADMIN")` |
| **Method matcher** | Constrains a rule by HTTP method | `requestMatchers(HttpMethod.GET, "/public/**")` |
| **HTTP firewall** | Guards against anomalous request targets before/alongside matchers | `StrictHttpFirewall` in Servlet |
| **Handler mapping** | How MVC/WebFlux maps a request to a controller | `@GetMapping("/admin/users")` |

Never conflate these components. For example, **CORS Origin** is a browser request source header; it is **not** a path matcher for URL authorization. Similarly, `Cross-Origin-Resource-Policy` sits on a resource response and does not affect whether `securityMatcher` matches.

### Server-Side Enforcement Remains Primary

Even when a matcher blocks `/admin/**` successfully, the application still needs **object-level and tenant-level authorization**. `authenticated()` is not enough to protect `GET /account/files/{fileId}` if user A can swap the ID to read user B's file.

## 3. Two Selection Layers: Chain and Rule

Servlet security can be visualized as:

```mermaid
flowchart TD
    A["HTTP request"] --> B["HttpFirewall and FilterChainProxy"]
    B --> C{"Chain @Order(1)<br/>securityMatcher /api/private/** ?"}
    C -- "Yes" --> D["Run only API chain filters"]
    C -- "No" --> E{"Chain @Order(2)<br/>securityMatcher /admin/** ?"}
    E -- "Yes" --> F["Run only admin chain filters"]
    E -- "No" --> G{"Fallback chain?"}
    G -- "Yes" --> H["Run fallback filters"]
    G -- "No" --> I["No Spring Security chain protects request"]
    D --> J["Authorization RequestMatcher rules"]
    F --> J
    H --> J
    J --> K["Controller / resource / response"]
```

**A request is handled by the first matching chain**—Spring Security does not combine CSRF, headers, authentication, sessions, or rules across multiple matching chains.

Within a single authorization DSL, **rule order also matters**: the earliest matching rule decides authorization. Thus:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated())
```

differs from:

```java
// WRONG INTENT: a broad rule catches every request before the admin rule.
.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated()
    .requestMatchers("/admin/**").hasRole("ADMIN"))
```

The second configuration may be **rejected by the API for placing a rule after `anyRequest`**, yet whether the framework catches it or not, never treat it as equivalent to the first.

### A Change That Easily Introduces Vulnerabilities

```java
// Intent: protect only /api/** APIs with this chain.
.securityMatcher("/api/**")
.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated())
```

**Must never be changed to**:

```java
// COMPLETELY DIFFERENT: inside a broad chain, this can make every API permitAll.
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .anyRequest().authenticated())
```

A chain-level matcher limits the **scope of all filters** in the chain; an authorization matcher only defines **one permission condition**.

## 4. Matcher APIs That Change During Upgrades

Legacy Servlet configurations may contain:

```java
// LEGACY SYNTAX, not for Spring Security 6+ sources.
.antMatchers("/admin/**")
.mvcMatchers("/courses/**")
.regexMatchers("/api/v[0-9]+/.*")
```

In component-based releases:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .requestMatchers(HttpMethod.GET, "/courses/**").authenticated()
    .anyRequest().denyAll())
```

### 4.1. Key Architectural Milestones

| Version line | What to understand |
| --- | --- |
| **5.x** | May use `WebSecurityConfigurerAdapter`, `authorizeRequests`, and legacy matcher builders; projects may depend on Ant/MVC semantics. |
| **5.7–5.8** | Adapter deprecated from 5.7; transition phase introducing `SecurityFilterChain` beans and the new DSL. |
| **6.x** | Adapter removed; `authorizeHttpRequests` and `requestMatchers` are standard; matcher selection depends on version and MVC environment. |
| **7.x or newer** | Deprecated APIs may continue to be removed; PathPattern usage and constructor/builder names must be verified against **version-exact Javadoc/migration guides**. |

**Do not assign a fixed version milestone to every matcher variant without checking the real minor/patch release.** The method name `requestMatchers` does not guarantee the same implementation across all Spring Security versions; legacy code may use Ant while newer configs pick an MVC-aware or PathPattern matcher.

### 4.2. Verify Resolved Dependencies

Example commands for learner-managed Maven/Gradle projects:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.security

./gradlew dependencyInsight \
  --dependency spring-security-web \
  --configuration runtimeClasspath
```

Also verify Spring Framework, Spring MVC/WebFlux, Boot, and the Servlet container. Never infer runtime APIs solely from the `spring-boot-starter-security` line in a build file.

## 5. Ant-Style, MVC, PathPattern, Regex: Where Do They Differ?

Matcher families can differ in **path source, pattern syntax, delimiters, path variables, trailing slashes, parsers, and how request methods are combined**.

| Matcher family | Common purpose | Points to test |
| --- | --- | --- |
| **Ant-style** | Patterns with `*`, `**` using Ant semantics | Single/multi-segment, trailing slashes, servlet paths, deprecation status. |
| **MVC-aware** | Aligns with Spring MVC request-mapping semantics | `HandlerMappingIntrospector`, servlet mappings, context, and MVC parser. |
| **PathPattern** | Segment-based path parsing in modern frameworks | `**`, `{variable}`, path normalization, trailing separators. |
| **Regex** | Specific regular-expression cases | Anchors, metacharacters, query/path, and methods; avoid overly broad regexes. |
| **Custom RequestMatcher** | Approved custom conditions | Always check method/path/tenant properly; avoid trusting user-controlled headers. |

**Note:** the presence of Spring MVC on the classpath can influence which underlying matcher `requestMatchers(String...)` chooses in some Spring Security lines. In others, PathPattern configuration may be preferred or required. Always verify the **actual implementation** in your resolved version rather than guessing from DSL names.

### 5.1. Common Ant Patterns

```text
/admin/*       → typically expresses one segment level after /admin
/admin/**      → typically expresses one or more path levels
/admin/{id}    → path variable meaningful only as supported by the parser
```

These are **descriptions of intent**, not guarantees that every implementation handles `/admin`, `/admin/`, and encoded slashes identically. Test concrete paths against the actual engine/version.

### 5.2. PathPattern Has Its Own Rules

In segment-based path parsers, `**` often has positional constraints and semantics that differ from Ant in certain cases. A pattern accepted by Ant may fail to compile under PathPattern.

For instance, a configuration using a wildcard in the middle of a pattern:

```text
/files/**/download
```

must be re-verified rather than assuming both parsers accept and match it identically. Under common PathPattern rules, `**` belongs at the end of a pattern; if routing needs arbitrary depth in the middle, redesign the route or write a clearer matcher.

### 5.3. Regex Is Not a Safe Shortcut

An unanchored or overly broad regex can match unintended URLs. A pattern like `.*admin.*` does not mean “authorize only `/admin/**`”. Regexes must also account for literal dots, percent-encoding, and which request path field the implementation reads.

If regex is unavoidable, document:
- What input string is matched.
- Whether the API performs full-string or partial matching.
- Which HTTP methods are included.
- Positive/negative scenarios proving no unintended URLs are opened.
- Position in the chain and why Ant/MVC/PathPattern was insufficient.

## 6. Context Path, Servlet Path, and Path Info

Proxy and Servlet setups can split a request URL into multiple parts:

```text
Public URL:
https://learn.example.com/learning/portal/admin/users

Reverse proxy:
  public prefix /learning → app at context path /learning
  or rewrites /learning → /

Servlet mapping:
  DispatcherServlet may map /, or /portal/*

Relevant request fields:
  contextPath = /learning
  servletPath = /portal
  pathInfo    = /admin/users
```

These values are a **hypothetical scenario**, not the outcome of every servlet mapping. Matchers must match **what Spring Security actually sees on the request**, rather than assuming the raw browser URL string equals the matched path.

### 6.1. Difference Between Displayed URL and Matched URL

If a gateway receives `/learning/admin/users` and rewrites it to `/admin/users` for the app, placing a matcher on `/learning/admin/**` inside the app may **never match**. Conversely, an app mounted under a dedicated servlet mapping may need a matcher aware of `servletPath`.

An infrastructure change alone can change **effective rule behavior** without touching code. Therefore, every change to path prefixes, ingress, servlet mappings, or gateways must be tested alongside security matchers.

### 6.2. MVC-Aware Matchers in Compatible Codebases

In Spring Security versions that support `MvcRequestMatcher`, configuring an explicit Servlet mapping looks like:

```java
// Example for versions that still support MvcRequestMatcher.
MvcRequestMatcher.Builder mvc =
    new MvcRequestMatcher.Builder(handlerMappingIntrospector)
        .servletPath("/portal");

RequestMatcher adminRule = mvc.pattern("/admin/**");
```

The `handlerMappingIntrospector` variable is a `HandlerMappingIntrospector` bean from the **matching MVC ApplicationContext**; import the matcher classes for your version. **Do not copy this snippet into 7.x if the class has been removed in your version**: choose a PathPattern matcher or equivalent API from your target version's migration guide.

### 6.3. When `servletPath` Has Multiple Values

If an application has multiple `DispatcherServlet` instances or different Servlets, `requestMatchers(String...)` may be ambiguous for Spring's semantics; some versions require explicit matchers to avoid ambiguity. Always:
1. List all Servlet registrations.
2. Identify every `servletPath` and URL mapping.
3. Pick explicit matchers from the available API.
4. Test URLs belonging to both primary and secondary servlets.
5. Verify **fallback deny/authorization** when requests fall outside expected mappings.

Never work around unclear servlet paths with `"/**".permitAll()`.

## 7. Trailing Slashes: A Single Character Can Change Permissions

At minimum, distinguish:

```text
/admin
/admin/
/admin/users
/admin/users/
/admin//users
```

Several Spring Framework/Spring MVC releases changed defaults around **optional trailing separator matching**, because treating `/x` and `/x/` as equivalent sometimes caused **authorization mismatches** between handler mappings and security matchers.

Never assume a pattern like `/admin/**` matches `/admin` identically in every engine/version. Test:

| URL | Expectation to decide upfront | Test |
| --- | --- | --- |
| `/admin` | Should the root admin page be protected? | Anonymous/non-ADMIN blocked. |
| `/admin/` | Does the route redirect, 404, or have a handler? | Must not open beyond rule. |
| `/admin/users` | ADMIN-only. | Regular user gets 403. |
| `/admin/users/` | Handler or redirect? | Must not bypass admin policy. |
| `/admin//users` | How do firewall/proxy handle it? | Must not bypass; record actual result. |

### 7.1. Better Fixes Than “Allow Arbitrary Slashes”

- Pick one canonical URL or perform a controlled redirect before business logic.
- Write controller routes and security rules to the same contract.
- When both `/admin` and `/admin/` must be accepted, declare both rules if the matcher/version requires it.
- Enforce object/service-level authorization in the backend for sensitive data.
- Test end-to-end through the gateway so app and proxy do not interpret paths differently.

Never add `"/**".permitAll()` to rescue unexpectedly redirected URLs.

## 8. Request Method Is Also Part of the Matcher

This rule:

```java
.requestMatchers("/assets/public/**").permitAll()
```

typically opens **every HTTP method** matching the path, not just GET. If an upload or delete handler exists under the same prefix, that creates a scope vulnerability.

Specify methods explicitly:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/assets/public/**").permitAll()
    .requestMatchers(HttpMethod.HEAD, "/assets/public/**").permitAll()
    .requestMatchers("/assets/public/**").denyAll()
    .anyRequest().authenticated())
```

The **deny rule** must follow the permitted GET/HEAD rules within the same chain. Even if no POST controller currently exists, never rely on incidental `404/405` handler responses as an authorization boundary; future endpoints may appear under the same prefix.

### 8.1. HEAD and OPTIONS

- `HEAD` shares semantics with GET in HTTP/Servlet MVC; test both route handlers and actual matchers.
- `OPTIONS` for CORS preflight should be handled **by the CORS processor**, not `permitAll()` on all OPTIONS site-wide.
- `TRACE` is safe per HTTP specification but may be blocked by firewalls/containers; never use TRACE as a substitute for GET/POST.
- Methods overridden or rewritten by a proxy must be evaluated separately; never assume security matchers see the same method the backend executes.

### 8.2. Safe Methods Must Have No Side Effects

If `GET /account/delete?id=123` mutates data, the fact that matchers/CSRF treat GET as safe does not make it safe. Change the endpoint semantics to an appropriate mutating method and apply CSRF/session authorization.

## 9. URL Encoding, Normalization, and the HTTP Firewall

A URL can be represented in many forms:

```text
/admin/users
/admin/%75sers
/admin/%2e%2e/account
/admin/%2Fusers
/admin%5Cusers
/admin;mode=read/users
/admin//users
/admin/./users
```

These forms **must not be assumed equivalent or valid**. Servlet containers, reverse proxies, the Spring Security firewall, and the Spring MVC path parser may process them differently or reject them before reaching a controller.

### 9.1. Why Does a Security Bypass Risk Exist?

Suppose:
- The proxy decodes or normalizes once.
- The security matcher evaluates one representation.
- The controller/router uses a different representation after another decode pass.

If the matcher thinks the request is `/public/**` while the final handler executes `/admin/delete`, a **mismatch between permission boundary and business route** occurs. That is why **canonicalization, the HTTP firewall, and handler mapping must stay aligned**.

### 9.2. Role of StrictHttpFirewall

In Servlet Spring Security, `StrictHttpFirewall` typically blocks anomalous request targets, HTTP methods, or headers whose inconsistent interpretation can be dangerous—such as certain encoded slashes/backslashes, semicolons, and non-normalized paths. **Check the exact rule set for your version/configuration.**

Avoid:
- Disabling the firewall completely just to make one legacy URL run.
- Allowing encoded slashes or semicolons globally without understanding affected routes.
- Using broad wildcards to “compensate” for normalization differences.
- Assuming a single firewall status code across every deployment.

### 9.3. Process for Handling `RequestRejectedException`

1. Collect a **redacted sample URL**, method, and intended endpoint.
2. Determine whether the request was rejected by the proxy, container, firewall, or MVC router.
3. Check if the client is constructing malformed URLs.
4. Fix the canonical URL/route before considering a firewall exception.
5. If relaxing a rule is unavoidable, define clear scope and risks, verifying paths cannot become privilege-escalation vectors.
6. Retest through the final infrastructure, not just MockMvc.

**Do not assume a fixed `400`, `403`, or `500` code** for every `RequestRejectedException`; how the exception maps to an HTTP response depends on handlers, versions, and infrastructure.

## 10. Matrix Variables, Semicolons, and URI Parameters

Spring MVC can support **matrix variables** such as:

```text
/products;color=red;size=M/42
```

However, Spring Security Servlet apps may run a default firewall that blocks `;` depending on configuration. Never assume `@MatrixVariable` works merely because MVC routing supports the syntax.

If the product genuinely requires matrix parameters:
- Document the business requirement clearly.
- Cross-check HTTP firewall rules and MVC path parsing.
- Verify whether reverse proxies preserve `;`.
- Check every owner/role-protected route against URLs containing matrix segments.
- Allow only the approved behavior with positive/negative tests.

For example, `/admin;mode=print/users` must **never** bypass the `/admin/**` policy due to one layer stripping semicolons while another retains them.

## 11. Path Matching vs. Data-Level Authorization

A URL `/tenants/{tenantId}/reports/{reportId}` can match correctly:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/tenants/**").authenticated()
    .anyRequest().denyAll())
```

Yet **`authenticated` only proves there is a logged-in user**, not that the user belongs to the tenant in the URL.

Service-level design example:

```java
public ReportDto getReport(UUID tenantId, UUID reportId,
                           Authentication currentUser) {
    permissionService.requireReportRead(
        currentUser, tenantId, reportId);
    return reportService.load(tenantId, reportId);
}
```

This snippet **illustrates the permission requirement**; the interfaces/classes must be implemented by the application. When upgrading path matchers, test all of:
1. A user in tenant A can read tenant A's report.
2. A user in tenant B trying to read tenant A's report is denied.
3. Modifying `tenantId` in the URL does not bypass backend checks.
4. URL-encoded variants or trailing slashes do not resolve the wrong tenant.
5. The API does not leak report data via caches/CDNs.

Never treat `/tenants/**.authenticated()` as proof of multi-tenant isolation.

## 12. Custom `RequestMatcher`: When to Use It, When Not To

A custom matcher can inspect methods, paths, or server-verified attributes. However, writing custom matchers increases the risk of **divergence from handler mappings**.

Servlet interface example:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.util.matcher.RequestMatcher;

public final class GetOnlyPublicPathMatcher
        implements RequestMatcher {

    @Override
    public boolean matches(HttpServletRequest request) {
        return "GET".equals(request.getMethod())
            && "/api/public/catalog".equals(
                request.getServletPath());
    }
}
```

This is a learning example showing **where developers define semantics**; it **does not handle** complex context/servlet mappings, `pathInfo`, path normalization, or URL rewrites. Do not use this class as-is in an app whose `DispatcherServlet` is not mapped at `/`.

### What Does a Safe Custom Matcher Need?

- Read request attributes with clear provenance matching the servlet mapping.
- Check the HTTP method before granting public access.
- Never trust `X-Forwarded-*` from external clients unless proxies are explicitly trusted.
- Never trust client-supplied `tenantId` values for authorization without verification.
- Include tests for encoded paths, slashes, semicolons, and headers proving no routes leak.
- Prefer standard matchers for your version whenever they meet the need.

**A custom matcher returning `true` can lead directly into a `permitAll` rule; a bug here is an access-control vulnerability, not merely a routing glitch.**

## 13. Single-Chain Servlet Pattern: Narrow Public Rules, Strict Admin Rules

The following component-based Servlet example assumes form login and existing handlers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class MatcherAwareWebSecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .requestMatchers(HttpMethod.GET,
                                 "/assets/public/**").permitAll()
                .requestMatchers(HttpMethod.HEAD,
                                 "/assets/public/**").permitAll()
                .requestMatchers("/assets/public/**").denyAll()
                .requestMatchers("/admin", "/admin/**").hasRole("ADMIN")
                .requestMatchers("/account", "/account/**")
                    .authenticated()
                .anyRequest().authenticated())
            .formLogin(form -> form
                .loginPage("/login").permitAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

**Properties:**
- Public `GET/HEAD` rules are evaluated before `/assets/public/**.denyAll()` for other methods.
- Root `/admin` is explicitly listed to reduce reliance on wildcard assumptions.
- Both `/account` and `/account/**` require authentication.
- Fallback `anyRequest().authenticated()` protects URLs not matched by earlier rules.
- Default security headers are **not disabled**.
- Form login uses a custom `/login` page, so the application must serve that GET route.

**What is missing:** user database, `PasswordEncoder`, tenant/object authorization, role/permission model, full CSP, CORS, OAuth2 Login, and private-asset caching policy. The code shows matcher placement only; it is not a complete production security configuration.

### Why Not `anyRequest().denyAll()` Yet?

`denyAll` can be a strong fail-closed choice in an API with a tightly curated route list, whereas this web example has many application pages; `authenticated` serves as an illustrative fallback policy. When a system requires default-deny, choose `denyAll`, **enumerate every permitted route**, and test login/health/error handling.

## 14. Multiple Servlet Chains: Ordering and Coverage

If you have a bearer-only API separate from web sessions, avoid a giant single chain full of hard-to-audit `csrf.disable` and `permitAll` rules.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SeparateChainsConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/private/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain remainingWeb(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .requestMatchers("/admin", "/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

**This is an alternative to section 13**—never register both fallback configs in the same application.

**Strict conditions:** the `/api/private/**` chain assumes **only bearer tokens are accepted**, the resource-server module and JWT decoder are configured, and session cookies or ambient credentials are never used on these endpoints. Disable CSRF **only on this narrow chain** when the threat model proves it safe. If the API uses sessions, do not copy `csrf.disable()`.

### 14.1. Watch Root URLs and “Look-Alike” Paths

A matcher `/api/private/**` may fail to capture URLs such as:
- `/api/private` without a trailing slash.
- `/api/private/`.
- `/api/private-legacy`.
- `/api/private%2Fme` if accepted and decoded differently by the container.

If a URL misses the bearer chain and falls into the web fallback, users with session cookies **may gain access via an unintended auth mode**. The fix is to **explicitly cover root + descendants**, define clear path contracts, and test that the fallback denies mismatched auth modes. Never assume a prefix name locks down all variants.

### 14.2. Chains Do Not Merge

`/api/private/me` will never combine `oauth2ResourceServer` from chain 1 with custom `CSRF` and `headers` from chain 2. Only the first matching chain runs. If you want a shared header baseline across both, configure it in each chain or a verified downstream response layer—never rely on “inheriting” from the fallback.

## 15. WebFlux: `PathPatternParserServerWebExchangeMatcher` and `authorizeExchange`

Reactive uses `ServerHttpSecurity` and matchers for `ServerWebExchange`; never copy Servlet's `HttpSecurity` or `RequestMatcher` into WebFlux.

### 15.1. Single Reactive Chain with Method and Path Authorization

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveMatcherSecurityConfig {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/error").permitAll()
                .pathMatchers(HttpMethod.GET,
                              "/assets/public/**").permitAll()
                .pathMatchers(HttpMethod.HEAD,
                              "/assets/public/**").permitAll()
                .pathMatchers("/assets/public/**").denyAll()
                .pathMatchers("/admin", "/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

This is an illustrative Reactive configuration. Integrate **authentication** (form login, OAuth2/JWT, or custom) per business requirements; otherwise `authenticated()` alone does not log users in.

### 15.2. Multiple Reactive Chains

```java
@Bean
@Order(1)
SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher(
                "/api/private/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth -> oauth
            .jwt(Customizer.withDefaults()))
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
```

This is a **snippet** requiring `Order`, `PathPatternParserServerWebExchangeMatcher`, `Customizer`, and JWT configuration. The same bearer-only/threat-model conditions for disabling CSRF **still apply** as in Servlet. Place the fallback `SecurityWebFilterChain` after specific chains.

### 15.3. Reactive Path Parsing Needs Tests Too

`pathMatchers("/admin/**")` must not be assumed to have identical slash/matrix/encoded behavior to a legacy project's Servlet Ant matcher. HTTP server/WebFlux path parsers and routers may differ. Test every real path on a **real Reactive server** when behind a reverse proxy.

## 16. CSRF Matchers: A Scope Change Can Disable Defense

CSRF protection is normally enabled for state-changing requests when standard web security configs remain active. CSRF matchers also rely on request path/method semantics:

```java
// Servlet: example exemption for webhooks verified by signature.
.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/signed/**"))
```

If `/webhooks/signed/**` widens under a new parser or unexpected wildcard, **other state-changing endpoints could lose CSRF protection**. If narrowed too tightly, valid webhooks get `403`.

Never copy legacy exemptions like:

```java
// Legacy, for reference only.
.csrf().ignoringAntMatchers("/api/**")
```

to every new API without distinguishing **cookie sessions** from **bearer-only** endpoints. CORS does not replace CSRF; cross-site requests can still trigger side effects even if the attacker cannot read the response.

### 16.1. CSRF Matrix Must Include Both Method and Path

| Request | Expected CSRF behavior with session/cookies |
| --- | --- |
| `GET /account` | No token required because GET must not mutate state. |
| `POST /account/email` | Valid token and owner permission required. |
| `DELETE /account/photo` | Valid token and owner permission required. |
| `POST /webhooks/signed/event` | If exempted from CSRF, must have real signature/timestamp/replay defense. |
| `POST /api/private/update` | Must not be exempted if the endpoint still accepts ambient session credentials. |
| `OPTIONS /api/public/catalog` | Preflight handled by CORS, not wrongly blocked by auth/CSRF. |

### 16.2. Token Handling After Migration

An SPA using `XSRF-TOKEN`/`X-XSRF-TOKEN` may hit `403` when migrating Spring Security 5.x→6.x due to deferred loading, token masking, or request handler changes. That is **not necessarily a matcher bug**. Distinguish:
- Does the CSRF matcher apply to the request?
- Is the token generated and distributed?
- Are raw vs. masked tokens handled by the right request handler?
- How do session/login/logout rotate the token?

Only adjust config after identifying the failing layer. Never delete a CSRF rule to “fix” a token-lifecycle error.

## 17. CORS Preflight: URL and Method Matchers Must Not Cause a Login Loop

A request such as:

```http
OPTIONS /api/public/catalog HTTP/1.1
Origin: https://dashboard.partner.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

usually carries no session cookie, so if authorization treats it as a login-required request before CORS runs, the response may be `302`/`401` instead of a valid preflight.

**Right approach:** configure the CORS processor/source on the proper route/chain before authentication challenges can block preflight; never blindly grant `permitAll` to all `OPTIONS` requests and assume CORS is done.

### Servlet CORS Source Example

```java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

CorsConfigurationSource publicCatalogCors() {
    CorsConfiguration c = new CorsConfiguration();
    c.setAllowedOrigins(List.of(
        "https://dashboard.partner.example"));
    c.setAllowedMethods(List.of("GET", "OPTIONS"));
    c.setAllowedHeaders(List.of("X-Client-Version"));
    c.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/public/**", c);
    return source;
}
```

Attach the source appropriately:

```java
.cors(cors -> cors.configurationSource(publicCatalogCors()))
```

This is an **excerpt**; real applications need proper beans, injection, and GET-only authorization rules. For Reactive, use `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`—never copy the Servlet source.

### CORS and Data Authorization Are Separate Concerns

`Access-Control-Allow-Origin` allows a browser **to read a response** in a CORS request; it does not replace authentication/authorization, eliminate CSRF, or govern `requestMatchers`. Never enable wildcard origins with credentials on private APIs.

## 18. Security Headers per Chain: Wrong Matchers Can Drop HSTS/XFO/CSP

When a request lands in a different chain, **its header writers change too**. For example:
- Chain `/isolated/**` emits `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: require-corp`.
- Chain `/auth/popup-launcher` may need `same-origin-allow-popups` if an OAuth flow relies on `window.opener`.
- Chain `/account/**` emits appropriate `Referrer-Policy`, XFO/CSP, and private caching.
- A public-asset chain emits `CORP: cross-origin` **only** when resources are truly public.

If `/isolated/**` accidentally matches `/isolated-legacy/**` or misses root `/isolated`, browser behavior can change dramatically.

### 18.1. Per-Route Servlet Example

```java
@Bean
@Order(1)
SecurityFilterChain isolated(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/isolated/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .headers(headers -> headers
            .addHeaderWriter(new StaticHeadersWriter(
                "Cross-Origin-Opener-Policy", "same-origin"))
            .addHeaderWriter(new StaticHeadersWriter(
                "Cross-Origin-Embedder-Policy", "require-corp")))
        .build();
}
```

This is only an **illustrative extra chain**; another fallback chain is required to protect remaining routes. Include the root route explicitly if your version/pattern requires it.

### 18.2. HSTS Does Not Depend Solely on Paths

Browsers accept HSTS from valid HTTPS connections. An HTTP test missing `Strict-Transport-Security` does not prove the matcher is wrong. Check:
- Did the request actually pass through the chain?
- Is the header writer still enabled?
- Does MockMvc use `secure(true)` or does production use valid HTTPS?
- Does the reverse proxy configure trusted forwarded headers?
- Does the proxy/CDN inject duplicate headers or conflicting values?

Never call `headers(headers -> headers.disable())` to fix a path mismatch, as that strips multiple defenses.

### 18.3. Headers Only Take Effect on the Right Response

`Cross-Origin-Resource-Policy` belongs on the **resource response**; CSP `frame-ancestors`/XFO belong on the **embedded page response**; COOP/COEP normally sit on the **document response**. A header matcher on HTML will not fix image responses served by a CDN.

## 19. `web.ignoring`, `permitAll`, and Public Assets

In Servlet:

```java
// Legacy: skips the security chain.
web.ignoring().antMatchers("/assets/public/**");
```

is not equivalent to:

```java
// Public within the chain; headers can still be emitted.
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET,
                     "/assets/public/**").permitAll()
    .anyRequest().authenticated())
```

An ignored path may **receive no `nosniff`/HSTS/XFO emitted by Spring Security**, even when Spring MVC serves it.

Some static assets are served by a CDN outside Spring; in that case Java matcher changes have **no effect** on the CDN response. Check the upstream response owner before editing config.

### Do Not Use `permitAll` as a Band-Aid for Authorization Errors

If `/public/**` accidentally includes `/public/user-export`, a broad `permitAll` can leak data. Before adding a public prefix:
1. Verify every route/handler under the prefix is public.
2. Restrict HTTP methods.
3. Add tests for private files and look-alike paths.
4. Document the owner and cache policy.
5. Ensure future routes do not inherit `permitAll` unintentionally.

## 20. DispatcherType: `FORWARD` and `ERROR` Can Alter Check Flows

Servlet requests can arrive or be dispatched under dispatcher types like `REQUEST`, `FORWARD`, `ERROR`, and `ASYNC`. During migration, **authorization or filter chains may apply on different dispatches** depending on configuration and security registration.

For example:
- A controller handles `/account` and forwards to a view.
- A failing request dispatches to `/error`.
- The framework performs an async dispatch to complete a response.

Some documentation examples configure dispatcher types with `dispatcherTypeMatchers`, yet **never copy a broad `FORWARD/ERROR.permitAll()` rule without reviewing the trust model**. Object-level checks must still run before returning sensitive content.

### Required Tests

- Login page does not cause redirect loops.
- Error handlers do not leak stack traces, user/tenant info, or private content.
- `FORWARD` to internal views never exposes `/admin/**` unintentionally.
- Async responses do not drop headers or session context improperly.
- Security chains match the appropriate dispatcher types per version/container.

If an upgrade causes `/error` requests to return `403`, analyze the **dispatch type and entry point** rather than opening `"/**".permitAll()`.

## 21. Reverse Proxies, URL Rewrites, and Trusted Forwarded Headers

The external path can differ sharply from the internal path:

```text
Client:
  GET https://learn.example.com/academy/admin/users

Nginx/Ingress:
  receives /academy/admin/users
  rewrites to /admin/users
  forwards to Spring over internal HTTP

Spring Security:
  matchers inspect the path the app actually sees
```

If a deployment team changes the rewrite from `/academy` to `/learning`, **authorization mappings must be re-verified** even if Java code did not change.

### 21.1. Never Trust `X-Forwarded-Prefix` Directly from the Internet

`Forwarded` and `X-Forwarded-*` headers must only be trusted when controlled by a **trusted proxy** and the backend never accepts spoofed headers from untrusted clients. Untrusted sources could forge host, proto, or prefix to manipulate redirects, cookies, or URL generation.

### 21.2. CORS Origin Does Not Resolve Path Mismatches

CORS for `https://dashboard.partner.example` does not authorize `GET /admin/export`. Origin and path are **two independent security axes**. Never use CORS instead of authorization, nor CSRF instead of object-level permissions.

### 21.3. Always Verify the Final Response

MockMvc may PASS on internal paths while production behind the gateway still fails because:
- The proxy rewrites or normalizes paths.
- The Servlet app is mounted under a different context.
- A prefix is cached or served by a CDN bypassing the app.
- HSTS/security headers are overwritten by the proxy after Spring.
- Redirects point to canonical URLs outside policy.
- A route exists at the gateway without passing through Spring Security.

Regression suites must therefore include HTTP tests **against a real staging domain** using team-controlled clients/browsers.

## 22. Positive/Negative Test Table Template for Migration

Build a matrix recording **request path, method, identity, expected chain, expected rule, and outcome**.

| ID | Method and URL | Actor | Expected chain/rule | Expected security outcome |
| --- | --- | --- | --- | --- |
| M-01 | GET `/admin/users` | Anonymous | Web/admin | Receives no data. |
| M-02 | GET `/admin/users` | Regular user | Web/admin | 403. |
| M-03 | GET `/admin/users` | ADMIN | Web/admin | Allowed if handler exists. |
| M-04 | GET `/admin` | Regular user | Web/admin root | No privilege bypass. |
| M-05 | GET `/admin/` | Regular user | Web/admin / canonical | No bypass even via redirect. |
| M-06 | GET `/administrator` | Regular user | Fallback | Does not become public. |
| M-07 | GET `/assets/public/app.js` | Anonymous | Web public GET | 200, `nosniff`. |
| M-08 | POST `/assets/public/app.js` | Anonymous | Web method deny | Denied. |
| M-09 | GET `/assets/private/me.pdf` | Anonymous | Web private | Cannot read file. |
| M-10 | GET `/api/private/me` | No bearer | API bearer | 401, no HTML login redirect. |
| M-11 | GET `/api/private` | Session user | Per API root contract | Does not fall into wrong auth mode. |
| M-12 | OPTIONS `/api/public/catalog` | Valid origin | CORS route | Valid ACAO/preflight. |
| M-13 | OPTIONS same URL | Unknown origin | CORS route | No CORS grant issued. |
| M-14 | POST `/account/email` | User, no CSRF | Web session | No side effects. |
| M-15 | GET `/admin//users` | Regular user | Firewall/proxy | No bypass; record actual status. |
| M-16 | GET `/admin;%3Bmode=x/users` | Regular user | Firewall/proxy | No bypass; record reason. |
| M-17 | GET `/learning/admin/users` via proxy | Regular user | Rewritten web/admin | No bypass. |
| M-18 | GET `/isolated/demo` | Authorized | Isolated route | Proper COOP/COEP. |

**Do not assume every invalid request returns the same status.** `401`, `302`, `403`, `404`, or a firewall rejection can all be valid depending on entry point and handler; the invariant is **no data leak and no unauthorized side effect**.

## 23. MockMvc: Testing Servlet Authorization and Method Scope

Assuming a fixture with `GET /admin/users`, `GET /assets/public/app.js`, and user `learner` without `ROLE_ADMIN`:

```java
mockMvc.perform(get("/admin/users").with(user("learner")))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/admin/users")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());

mockMvc.perform(get("/assets/public/app.js"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"));
```

This is a **test body**, not a standalone class. It needs `MockMvc`, `spring-security-test`, controller/resource fixtures, and `get`/`user`/`status`/`header` imports.

### 23.1. Testing Root URLs and Non-Public Methods

```java
mockMvc.perform(get("/admin").with(user("learner")))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/assets/public/app.js")
        .with(user("learner"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

Add `with(csrf())` to the POST so that a **403 from missing CSRF does not mask a method-authorization bug**; when testing method denial, confirm the reason from the security response or control tests. If the controller returns `404`/`405` before the rule is evaluated, adjust the fixture/chain.

### 23.2. Testing That Rules Are Not Bypassed via Slashes or Encoded Paths

For non-standard paths, responses depend on the firewall/container. Write integration tests asserting **no data leaks** and logging the rejection reason rather than forcing every version to return `403`:

```text
GET /admin/               learner → cannot read admin data
GET /admin//users         learner → firewall/route does not bypass
GET /admin/%2e%2e/account learner → admin resource stays closed
GET /admin;foo=bar/users  learner → no bypass if processed
```

Some HTTP test builders normalize or encode URLs before they reach Spring. Always complement MockMvc with tests against a **real HTTP client/server** to verify exact request targets.

## 24. MockMvc: CSRF Matchers Must Protect Mutations

Assuming `POST /account/email` updates email via session and the handler fixture is wired:

```java
mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .with(csrf())
        .param("email", "new@example.test"))
    .andExpect(status().is2xxSuccessful());
```

**Do not stop at status codes**:
- Missing token → email remains unchanged.
- Valid token but non-owner user → still denied.
- Valid permission and token → updates the right record.
- CSRF ignore matchers apply only to webhooks with real signature/anti-replay verification.
- URL-encoded/matrix paths cannot trick matchers into skipping CSRF unintentionally.

During an upgrade, if a POST unexpectedly returns `403`, distinguish **path matcher mismatch**, **raw vs. masked token**, **deferred loading**, **authentication**, and **business authorization**. Never cure a `403` with `csrf.disable()`.

## 25. WebTestClient: Testing Equivalent Paths in Reactive

With `spring-security-test` and a WebFlux fixture:

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/admin/users")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .get().uri("/admin/users")
    .exchange()
    .expectStatus().isOk();

webTestClient.get()
    .uri("/assets/public/app.js")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff");
```

`mockUser` is from `SecurityMockServerConfigurers` and requires a matching handler fixture. Add cases:

```java
webTestClient.mutateWith(mockUser("learner"))
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`csrf()` here is the reactive test configurer; body format/content type must match the handler. In WebFlux, test **`/admin`, `/admin/`, `/admin//users`, and prefix rewrites** against a real server rather than extrapolating from Servlet.

## 26. Browser E2E and Real HTTP: Verifying the Final Security Contract

Matchers are server logic; browsers also enforce policies:
- **CORS**: whether cross-origin requests can read API responses.
- **CSRF**: whether the server prevents ambient-cookie mutations even when the browser blocks reading the response.
- **CSP/XFO**: whether iframes embed only per the embedded page's response.
- **COOP**: whether OAuth popups preserve opener/callback when required.
- **COEP/CORP**: whether `no-cors` CDN assets load on isolated pages.
- **HSTS**: whether browsers receive the header over valid HTTPS.

A matcher change can push a page into a chain that omits CSP/COOP/COEP, breaking the frontend or weakening security in ways Java unit tests miss.

### Controlled Comparison Scenario

Page `/isolated/demo` and a CDN across two test origins:

```text
Origin A: https://learn.example.test/isolated/demo
Origin B: https://cdn.example.test/assets/chart.png

Case 1: HTML A has COEP require-corp, B lacks CORP
Case 2: HTML A has COEP require-corp, B has CORP cross-origin
Case 3: HTML A matched the wrong fallback chain, missing COEP
```

In Case 1 the browser may block the `no-cors` image; Case 2 loads; Case 3 loads too yet **loses its designed isolation**. **Merely checking “did the image render?” can yield the wrong conclusion.** Verify HTML headers, image headers, `crossOriginIsolated`, status/Console, and actual runtime enforcement.

## 27. Observing Matchers: Use Logs Without Exposing Credentials

In controlled debug environments, configuring logging for `org.springframework.security.web.FilterChainProxy` and authorization components can reveal which chain handled a request, depending on Spring Security version.

Never log:
- `Authorization`, cookies, session IDs, CSRF tokens.
- OAuth authorization codes or PKCE verifiers.
- Full query strings containing personal information.
- Request/response bodies or tenant data unneeded for diagnosis.

Minimal helpful log structure:

```text
requestMethod=GET
routeGroup=/admin/**
selectedChain=admin
authorizationOutcome=DENIED
ruleId=ADMIN_REQUIRED
httpStatus=403
```

This is a **suggested log format**, not a default schema emitted by Spring Security. If logging `selectedChain`, instrument the true source instead of guessing from paths. In production, time-box verbose logging and apply proper redaction.

## 28. Quick Diagnosis When a New Matcher Is Not Equivalent

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| `/admin` not protected like `/admin/**` | Root not covered by pattern in this version | Test and declare root explicitly. |
| `/admin/` behaves differently from `/admin` | Trailing slash / router differences | Compare handler mapping, matcher, and redirects. |
| `/portal/admin/**` exposed on wrong API | `servletPath`/`contextPath`/proxy rewrite | Check the real path Spring observes. |
| Regex matcher opens multiple URLs | Overly broad regex or different path source | Test anchors, methods, and look-alike URLs. |
| Bearer API returns `302 /login` | API chain missed; fallback matched first | Inspect `@Order`, `securityMatcher`, entry point. |
| Static file loses `nosniff` | Ignored or CDN bypassed security chain | Use `permitAll` through chain or fix CDN. |
| POST to public asset succeeds | `permitAll` did not restrict method | Permit GET/HEAD only; deny other methods. |
| CORS OPTIONS returns 401 | CORS source not bound to right route/chain | Test positive/negative preflight and auth filter order. |
| Webhook fails with 403 CSRF | Ignore matcher too narrow or missing token | Check matcher, signature, and token lifecycle. |
| Web session POST skips CSRF | Ignore matcher too broad or CSRF disabled | Test side effects and client credentials. |
| URL `;%2F` rejected | Legitimate firewall/parser rejection | Fix client/route; never disable firewall broadly. |
| Proxy sends non-equivalent URL to backend | Double decoding/rewriting | Test request target through the gateway. |
| Browser iframe/popup fails after migration | Header writer sits in another chain | Compare real responses and browser behavior. |

**Diagnose with data:** URL/method → matching chain → authorization rule → handler → response headers → browser outcome. Never rewrite all security configs before identifying the failing layer.

## 29. Upgrade Roadmap: 5.x → 6.x → Newer Releases

1. **Record exact dependency versions**, Spring MVC/WebFlux, servlet container, proxy routes, and active profiles.
2. **Read legacy config as a security contract**, not just a list of method names.
3. **List every `antMatchers`/`mvcMatchers`/`regexMatchers`, `securityMatcher`, `web.ignoring`, and CSRF ignore matcher**. Record method, scope, order, and owner.
4. **Migrate to component-based config and Lambda DSL** using `SecurityFilterChain`/`SecurityWebFilterChain`.
5. **Verify the selected parser/matcher** in the target version, especially with Spring MVC present or complex Servlet mappings.
6. **Define canonical paths and fallback rules**, ensuring no sensitive request falls outside all chains.
7. **Test slashes, encoding, semicolons, proxy rewrites, methods, dispatcher types**, and object-level authorization.
8. **Verify CSRF/CORS/session/authentication** on the same paths; avoid disabling protection over a matcher bug.
9. **Verify security headers** on GET/POST/redirects/errors/static assets/HTTPS.
10. **Run browser tests** for iframes, OAuth popups, CDN resources, cookies, and COOP/COEP if used.
11. **Run canary/telemetry**, watching 401/403s, CORS preflight failures, login loops, and firewall rejections.
12. **Narrow rollback** by fixing the specific matcher, route, or chain; never disable authentication, CSRF, or the HTTP firewall system-wide.

Migration record template:

```text
Old version: <resolved Spring Security>
New version: <resolved Spring Security>
Stack: Servlet | Reactive
Request target: <URL/method/dispatcher type>
Old matcher/chain: <definition>
New matcher/chain: <definition>
Servlet mapping/context path: <actual>
Proxy rewrite: <yes/no, details>
Expected principal/roles: <contract>
Expected behavior: <allowed/denied + side effect>
Header policy: <from app/proxy/CDN>
Tests: <positive, negative, integration>
Owner and rollback: <responsible owner>
```

Never store real credentials in test records.

## 30. Case-Study Exercises

**Case A — Matcher changed meaning.** The old app used `antMatchers("/admin/**")`; the new one uses `requestMatchers("/admin/**")`. List at least six URLs/methods to test, including `/admin`, trailing slashes, encoded paths, and look-alike paths.

**Case B — API chain.** `/api/private/**` has a bearer-only chain at `@Order(2)` and a web fallback at `@Order(1)`. Why do API requests redirect to the login form? Fix the ordering and propose a `401` bearer test.

**Case C — Root path.** `/api/private` misses the bearer chain while `/api/private/me` matches it. Why is this more than just a `404`? If the fallback accepts session cookies, what can go wrong?

**Case D — Servlet path.** An app is mounted under `/learning` with `DispatcherServlet` at `/portal/*`, and the proxy also rewrites prefixes. Outline the steps to confirm the exact path processed by matchers and MVC handlers.

**Case E — Public asset methods.** `requestMatchers("/assets/public/**").permitAll()` allows POSTs to future handlers. Fix it to allow only GET/HEAD and add an assertion rejecting other methods.

**Case F — Semicolons.** MVC uses `@MatrixVariable`, yet `StrictHttpFirewall` rejects `/products;color=red`. Should you disable the firewall? Propose how to evaluate and test authorization.

**Case G — CSRF.** `ignoringRequestMatchers("/api/**")` lets cookie-backed `POST /api/profile` skip tokens. Analyze the threat and how to narrow the rule.

**Case H — CORS.** Preflight `OPTIONS /api/public/catalog` from a valid origin gets `302` to login while normal `GET` works. Distinguish CORS processing from `permitAll` authorization.

**Case I — WebFlux.** Port a Servlet matcher to `pathMatchers`/`PathPatternParserServerWebExchangeMatcher`. List at least three differences and write three `WebTestClient` tests.

**Case J — Header mismatch.** `/isolated/demo` lost COEP after a matcher change, yet CDN images now load. Why does “images load” fail to prove the migration is safe? What else must be measured?

**Case K — Tenants.** All `/tenants/**` routes require `authenticated`, yet a tenant A user can read tenant B's report. Distinguish a matcher bug from an object-authorization bug and design regression tests.

**Case L — Rollback.** Production discovers `/admin/export` is not restricted to role ADMIN after changing a servlet mapping. Lay out the emergency response sequence, rollback scope, and mandatory tests before redeploying.

### Solution Hints

- **A:** root, trailing slash, descendants, encoded/semicolon, near-prefix, method, and proxy path; compare actual matcher and handler.
- **B:** specific chain must precede fallback; test missing/invalid bearer token returning 401.
- **C:** root path can fall into another auth mode; declare root contract and test unauthorized access.
- **D:** inspect `contextPath`, `servletPath`, `pathInfo`, proxy rewrites, and actual matcher implementation.
- **E:** GET/HEAD `permitAll`, remaining methods `denyAll`; include CSRF token on POST tests so missing CSRF doesn't hide authorization bugs.
- **F:** prefer standard routes; widen firewall only narrowly with analysis and tests.
- **G:** session mutations require CSRF; exempt only verified webhooks or strictly bearer-only chains.
- **H:** CORS processor validates origin/method/headers before auth; never use wildcard credentials.
- **I:** Reactive APIs, path parsers, WebSession/CSRF/CORS sources, stack-specific tests.
- **J:** COEP on HTML, CORP/CORS on resources, `crossOriginIsolated`, and feature behavior.
- **K:** `authenticated()` does not check tenant/owner; add service checks and negative tests.
- **L:** halt release/restrict route, verify matcher/proxy, narrow rollback, and run authorization tests.

## 31. Acceptance Checklist

| Item | Criteria |
| --- | --- |
| **Version and stack** | Spring Security/Framework versions, Servlet/Reactive, and actual matcher APIs confirmed. |
| **Chain selection** | `@Order` accurate, matcher scope complete, fallback present; no private URL sits outside all chains. |
| **Authorization** | Specific rules precede broad ones, no unintended `permitAll`, object/tenant ACLs tested. |
| **Path semantics** | Root/trailing slash/path variables/near-prefix/methods have positive and negative tests. |
| **Servlet mapping** | `contextPath`, `servletPath`, `pathInfo`, and MVC matchers align. |
| **Firewall** | Encoded slashes/backslashes, semicolons, path traversal, and normalization cannot bypass rules. |
| **Proxy** | Rewrites, TLS forwarding, redirects, and gateway paths verified. |
| **Dispatcher** | FORWARD/ERROR/ASYNC do not expose sensitive routes or break UI flows. |
| **CSRF** | Session-backed mutations are not overly exempted; token handling verified. |
| **CORS** | Preflight matches route and origin; no wildcard credentials. |
| **Headers** | XFO, CSP, HSTS, `nosniff`, COOP/COEP/CORP applied on the right chains/responses. |
| **Session** | Login, logout, persistence, and stateless chains cannot be misselected. |
| **Reactive** | WebFlux matchers and `WebTestClient` coverage independent from Servlet. |
| **Browser** | Iframes, OAuth popups, CDNs, and cookie behavior have appropriate E2E tests. |
| **Operational** | Baseline, diff, owner, canary, rollback, and reports contain no secrets. |

## 32. Conclusion

**Changing request matchers and path semantics is a security boundary change**, not merely renaming `antMatchers` to `requestMatchers`. Every request must be evaluated properly across **chain, method, path parser, servlet mapping, firewall, proxy rewrites, and authorization rules** before reaching a controller. A mismatch between any two layers can expose sensitive resources or break legitimate features.

In **SPRING_SECURITY_HTTP_PROTECTION**, the impact extends beyond URL permissions: a wrong matcher also alters CSRF, CORS, security headers, HSTS, sessions, and browser isolation. Therefore, the safe upgrade path is: **capture baseline → select version-accurate matchers → separate chains and rules cleanly → run positive and negative URL tests → verify HTTP firewall/proxy behavior → run browser tests → monitor and roll back narrowly**.

**Never weaken authorization, CSRF, or the HTTP firewall solely to keep a legacy URL working.** When URL semantics must change, do so with an explicit contract and regression evidence.

### Reference Documentation

- [Spring Security — Authorize HTTP Requests (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers, rule ordering, and authorization context.
- [Spring Security — Java Configuration (Servlet)](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`, `securityMatcher`, and multiple chains.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy` and `HttpFirewall`.
- [Spring Security — StrictHttpFirewall Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/StrictHttpFirewall.html): rejected request conditions; verify for your exact version.
- [Spring Security — Migration](https://docs.spring.io/spring-security/reference/migration/index.html): API/matcher changes for your target version.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF matchers and token request handlers.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS processor and preflight.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` and Reactive matchers.
- [Spring Security — Reactive WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and `ServerHttpSecurity`.
- [Spring Framework — Web MVC Path Matching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html): paths, `PathPattern`, and handler mappings.
- [Spring Framework — WebFlux Path Matching](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-requestmapping.html): Reactive route structures.
- [MDN — URL](https://developer.mozilla.org/en-US/docs/Web/API/URL): how browsers represent URLs; does not replace measuring server request targets.
