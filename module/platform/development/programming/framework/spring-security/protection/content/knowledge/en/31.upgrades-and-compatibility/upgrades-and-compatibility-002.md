# Migrating Legacy Inheritance Configuration to Security Chains and Lambda DSL

## 1. Why Is Migrating Spring Security Configuration a Real Security Change?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply Spring Security's HTTP and browser defense layers—from **CSRF, CORS, security headers, CSP, and HSTS** to **HTTP firewall and session protection**—across both **Servlet/Spring MVC** and **Reactive/WebFlux**. This lesson in the **Upgrades and Compatibility** chapter guides you through migrating legacy inheritance-based configurations to **bean-based security chains** and the **Lambda DSL** without breaking prior security commitments.

Suppose an online learning application has the following endpoints:

- `/assets/public/**`: CSS, JavaScript, and images permitted for public access.
- `/login`, `/logout`: form-based login and cookie session.
- `/account/**`: user profile, requiring authentication and CSRF protection on write operations.
- `/admin/**`: accessible only to users with the ADMIN role.
- `/api/public/catalog`: public API consumed from an allowed partner origin via CORS.
- `/api/token/**`: private API for bearer tokens, independent of session cookies.
- `/isolated/**`: pages requiring COOP/COEP for features needing cross-origin isolation.

The legacy application uses `WebSecurityConfigurerAdapter`, `authorizeRequests()`, `antMatchers()`, `and()`, and `configure(AuthenticationManagerBuilder)`. When upgrading to Spring Security 6.x or later, several legacy APIs were removed or are no longer recommended. However, merely getting the code to **compile** is not enough: a mismatched chain can strip authorization from endpoints; a misplaced `csrf.disable()` can expose session-backed mutations to CSRF; and `web.ignoring` can strip HTTP security headers from static assets.

**Migration goal:** preserve a **defined and tested security contract**, not just swap Java syntax.

After this lesson, you will be able to migrate legacy adapters to `SecurityFilterChain`, use the Lambda DSL properly, separate multiple chains by URL/authentication mode, migrate CSRF/CORS/headers/session/authentication, recognize Servlet–Reactive differences, and write regression tests across both HTTP and browsers.

## 2. The New Mindset: One Application Can Have Multiple Security Chains

In Servlet, requests flow through `FilterChainProxy` so Spring Security selects an appropriate **`SecurityFilterChain`**. In WebFlux, the equivalent is `SecurityWebFilterChain` in the Reactive security infrastructure.

```mermaid
flowchart TD
  A["HTTP request"] --> B{"Which stack does the app use?"}
  B -- "Servlet / MVC" --> C["FilterChainProxy"]
  B -- "Reactive / WebFlux" --> D["WebFilterChainProxy"]
  C --> E["Select matching security chain"]
  D --> E
  E --> F["CSRF/CORS, authn/authz, headers, session"]
  F --> G["Controller / handler / resource"]
  G --> H["Response through proxy/CDN"]
  H --> I["Browser enforces CSP/CORS/COOP/COEP..."]
```

There are two matcher levels **that must not be confused**:

1. **`securityMatcher`**: does the request enter **this chain** or not?
2. **`requestMatchers`** inside `authorizeHttpRequests`, or `pathMatchers` inside `authorizeExchange`: for a request **already inside the chain**, which authorization rule applies?

If a request matches **no chain at all**, it is not protected by the security filters in those chains. If multiple chains could match, Spring Security uses the **first matching chain**—it does not merge all of them together.

| Component | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain bean | `SecurityFilterChain` | `SecurityWebFilterChain` |
| URL scope | `securityMatcher(...)` | `securityMatcher(ServerWebExchangeMatcher)` |
| Authorization | `authorizeHttpRequests(...)` | `authorizeExchange(...)` |
| Static header writer | `StaticHeadersWriter` | `StaticServerHttpHeadersWriter` |
| CSRF repository | `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| CORS source | `org.springframework.web.cors` | `org.springframework.web.cors.reactive` |
| Session | `HttpSession` as configured | `WebSession` as configured |
| HTTP testing | `MockMvc` | `WebTestClient` |

`WebSecurityConfigurerAdapter` is the legacy Servlet model: **deprecated in Spring Security 5.7** and removed in **6.0**. Real 6.x/7.x code must be checked against the Javadoc for the **exact minor/patch version**; do not assume a 6.x DSL always keeps the exact same signature across every release.

## 3. Pre-Migration: Capture Intent Instead of Copying Configuration

Before changing a single line of Java, build an **inventory** of what must be protected:

| Request | Authentication | Authorization | CSRF | Headers / CORS |
| --- | --- | --- | --- | --- |
| `GET /assets/public/app.js` | Not required | Public GET/HEAD | No mutation | `nosniff`, caching, and appropriate CSP. |
| `GET /account/profile` | Session cookie | User authorized for profile | Not applied to safe GET | Referrer/XFO/CSP, private caching. |
| `POST /account/email` | Session cookie | Valid owner | CSRF token required | Do not cache private info. |
| `GET /admin/users` | Session/role | `ROLE_ADMIN` | Disallow state-changing GET | XFO/CSP and session security. |
| `OPTIONS /api/public/catalog` | Preflight | Valid origin/method/header | Do not wrongly block preflight | CORS source returns right policy. |
| `GET /api/token/me` | Bearer token | Valid token/scope | Per bearer-only threat model | Do not redirect to form login. |
| `GET /isolated/demo` | Session or other auth per design | Authorized user | Per method | COOP/COEP per route. |

Inventory everything: `web.ignoring`, `antMatchers`, rule ordering, multiple adapters/`@Order`, `UserDetailsService`, custom `AuthenticationProvider`, filters, session fixation, logout, CSRF ignore matchers, CORS beans, security headers, proxy rewrites, and static CDN.

### 3.1. Minimal Snapshot Suite

```text
B-01 GET /account (anonymous)           → receives no private data
B-02 GET /account (valid user)          → access succeeds
B-03 GET /admin/users (regular user)    → 403
B-04 GET /admin/users (ADMIN)           → permitted
B-05 POST /account/email missing CSRF   → rejected, no side effects
B-06 POST /account/email with CSRF      → passes CSRF, still checks owner
B-07 OPTIONS /api/public/catalog        → valid CORS origin approved
B-08 OPTIONS non-allowlisted origin     → no ACAO granted
B-09 GET /api/token/me missing token    → 401
B-10 Login → GET /account               → session remains valid
B-11 Logout → GET /account              → no longer authorized
B-12 GET /assets/public/app.js          → public yet still has nosniff
B-13 HTTPS GET /account                 → HSTS per policy
B-14 iframe/popup/CDN                   → browser behavior verified
```

Record the **resolved Spring Security version**, Boot/Framework versions, Servlet/Reactive stack, browser engine/version, and proxy path. Never store real passwords, session tokens, or cookies in baseline artifacts.

## 4. Reading a Legacy Configuration Before Migrating

The following example is strictly **legacy code**, unsuitable for Spring Security 6+ source code:

```java
// LEGACY — illustrates inheritance-based configuration syntax.
@EnableWebSecurity
public class LegacyConfig extends WebSecurityConfigurerAdapter {
    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http.authorizeRequests()
            .antMatchers("/login", "/assets/public/**").permitAll()
            .antMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
            .and()
            .formLogin().loginPage("/login").permitAll()
            .and()
            .logout()
            .and()
            .headers().frameOptions().deny();
    }

    @Override
    public void configure(WebSecurity web) {
        web.ignoring().antMatchers("/assets/public/**");
    }
}
```

**Trap in this configuration:** `/assets/public/**` is marked `permitAll` in authorization **and** `web.ignoring` outside it. With ignoring, requests **never enter the security chain**, so neither `permitAll` nor header writers inside the chain can protect that response.

| Legacy syntax | Intent to preserve | Risk during migration |
| --- | --- | --- |
| `authorizeRequests` + `antMatchers` | Allow/deny access by path | Different matcher engine/servlet path/encoding. |
| `formLogin().loginPage(...)` | Login entry point | Forgetting to serve GET for custom login page. |
| `logout()` | Logout and session cleanup | Legacy GET logout blocked when CSRF is active. |
| `headers().frameOptions().deny()` | Clickjacking defense | Legacy iframe may need a narrow exception, not disabling XFO app-wide. |
| `web.ignoring()` | Skip the chain | Loses both headers and filter controls. |
| `configure(AuthenticationManagerBuilder)` | Authentication source | Does not automatically migrate persistence/session/password encoder. |

Do not migrate legacy configs via automated find-and-replace and call it done. Each rule needs a **test proving the intent**.

## 5. Lambda DSL: Leave `.and()` Chaining Behind, Keep One HttpSecurity Builder

Modern configuration expresses rules via lambdas:

```java
http
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/login", "/assets/public/**").permitAll()
        .requestMatchers("/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated())
    .formLogin(form -> form
        .loginPage("/login").permitAll())
    .logout(logout -> logout
        .logoutUrl("/logout"))
    .headers(headers -> headers
        .frameOptions(frame -> frame.deny()));
```

This is an **excerpt** inside an `HttpSecurity` configuration method. Each lambda configures one area of responsibility and returns control to the main builder; finally, **`http.build()`** constructs the chain.

You can use:

```java
import org.springframework.security.config.Customizer;

.formLogin(Customizer.withDefaults())
.httpBasic(Customizer.withDefaults())
```

when you want the defaults of **that configurer**. `Customizer.withDefaults()` does not create a user database, OAuth2 client registration, or production authorization policy.

**Semantic error:** `.securityMatcher("/api/**")` restricts **all rules of that chain** to `/api/**`. `.requestMatchers("/admin/**")` only qualifies an **authorization rule** inside the already-selected chain.

## 6. Baseline Servlet Configuration with One SecurityFilterChain

Here is an illustrative setup for **web session login** (not a complete production application):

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
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .requestMatchers(HttpMethod.GET,
                                 "/assets/public/**").permitAll()
                .requestMatchers(HttpMethod.HEAD,
                                 "/assets/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .requestMatchers("/account/**").authenticated()
                .anyRequest().authenticated())
            .formLogin(form -> form
                .loginPage("/login")
                .permitAll())
            .logout(logout -> logout
                .logoutUrl("/logout"))
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

Benefits: `/assets/public/**` **still flows through the chain**, so default security header writers can run; `/admin/**` is evaluated before `anyRequest`; CSRF is not disabled without cause.

**Mandatory note:** `loginPage("/login")` only configures the URL—it **does not create a controller or template** to render custom UI. If you have no custom page, consider `formLogin(Customizer.withDefaults())` and verify the default login flow. This config does not yet create a user store, password encoder, object/tenant permissions, full CSP, CORS, or OAuth2 Login.

With `hasRole("ADMIN")`, authorization normally requires the `ROLE_ADMIN` authority. If your system uses a different authority naming convention, use `hasAuthority(...)` and test explicitly rather than silently transforming role strings.

## 7. Multiple SecurityFilterChains: Separating Bearer APIs from Web Sessions

A system with both web form login and token APIs can use **two chains with distinct strategies**:

```mermaid
flowchart TD
  A["Request"] --> B{"Matches /api/token/** ?"}
  B -- "Yes" --> C["@Order(1): bearer JWT / stateless"]
  B -- "No" --> D["@Order(2): web fallback / session"]
  C --> E["API auth + authorization"]
  D --> F["Form login + CSRF + headers"]
```

The following example is an **alternative** to the `web` bean in section 6; do not register two fallback patterns in the same application.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SeparateApiAndWebConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/token/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                                 "/api/token/public/**").permitAll()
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
                .requestMatchers("/login", "/error",
                                 "/assets/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

**Conditions for this API example to be valid:** the project includes the OAuth2 Resource Server dependency, has a valid JWT decoder/issuer configured, and `/api/token/**` **only** accepts bearer tokens without relying on cookie sessions, HTTP Basic, or ambient credentials. If these conditions do not hold, `csrf.disable()` on the API chain must be re-evaluated. Never copy it merely because of the label “REST API”.

`@Order(1)` and `@Order(2)` ordering is critical: a fallback without a restricting `securityMatcher` matches almost every request and must come after specific chains. Multiple chains never stack policies for the same request.

## 8. `securityMatcher` Differs from `requestMatchers` and the Scope-Widening Trap

Example:

```java
return http
    .securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/public/**").permitAll()
        .anyRequest().authenticated())
    .build();
```

- **Outer:** only URLs matching `/api/**` enter this chain.
- **Inner:** `/api/public/**` is `permitAll`; all other URLs matching the chain require authentication.
- **Outside the chain:** `/account/**` must be protected by another chain.

If you replace `.securityMatcher("/api/**")` with `.requestMatchers("/api/**").permitAll()`, the intent is **inverted**: you could expose the entire API publicly inside a broad chain!

### Testing Special Paths

| Path | Test question |
| --- | --- |
| `/admin/users` | Does it require ADMIN? |
| `/administrator` | Does it accidentally match a broad wildcard? |
| `/admin` and `/admin/` | Is the rule bypassed by trailing slash differences? |
| `/api/token/me` | Does it enter the bearer chain instead of web login? |
| `/assets/private/file.pdf` | Is it exposed alongside public assets? |
| Paths with `%2F`, `%5C`, semicolons, double slashes | How do the Servlet container, proxy, firewall, and matcher handle them? |

Switching `antMatchers` to `requestMatchers` does not guarantee identical path-matching engines, servlet paths, or encoded-URL handling. With multiple servlet mappings, pick a `RequestMatcher` compatible with your **exact version** and write negative tests. Do not relax `StrictHttpFirewall` just because legacy URLs are malformed.

## 9. `web.ignoring` Is Not Equivalent to `permitAll`

Legacy configuration:

```java
// Legacy: completely bypasses the Spring Security filter chain.
web.ignoring().antMatchers("/assets/public/**");
```

Preferred configuration when resources are public but still need security headers:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET,
                     "/assets/public/**").permitAll()
    .requestMatchers(HttpMethod.HEAD,
                     "/assets/public/**").permitAll()
    .anyRequest().authenticated())
```

| `web.ignoring` | `permitAll` |
| --- | --- |
| Skips the security chain. | Requests still pass through the matching chain. |
| Spring header writers/filters do not run on ignored requests. | Responses still receive configured header writers. |
| Requires clear justification and external defense layers. | Usually appropriate for public CSS/JS/images. |
| An overly broad matcher can disable protection for private endpoints. | Permissions and scope are expressed in the authorization DSL. |

When full bypassing is genuinely needed, `WebSecurityCustomizer` is the Servlet bean mechanism to check against your version; do not assume it is the default choice for all static files. If assets are served by an **independent CDN**, Spring never sees the request; configure headers on the **CDN response**.

## 10. Authentication: Separating User Store from HTTP Security

Legacy adapters could write:

```java
// LEGACY — read intent only; do not use directly in 6+ codebases.
@Override
protected void configure(AuthenticationManagerBuilder auth)
        throws Exception {
    auth.userDetailsService(myUserDetailsService)
        .passwordEncoder(myPasswordEncoder);
}
```

In the component-based model, separate the responsibilities:

- `UserDetailsService` provides user details and authorities.
- `PasswordEncoder` verifies password hashes safely.
- `AuthenticationProvider` or `AuthenticationManager` performs authentication.
- `HttpSecurity` governs login entry points, authentication filters, URL authorization, CSRF, and sessions.

### Learning User Store Example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Configuration
public class DemoUsers {
    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        UserDetails student = User.withUsername("student")
            .password(encoder.encode("DEMO_CHANGE_THIS_PASSWORD"))
            .roles("USER")
            .build();
        return new InMemoryUserDetailsManager(student);
    }
}
```

This is strictly illustrative; **never hard-code real passwords in production**. In real systems, verify existing password hashes, safe hash upgrades, secret management, and brute-force defenses. Do not carry `{noop}` from legacy examples into real environments.

### AuthenticationManager for Custom Flows

When a custom authentication flow needs a dedicated manager, check how your **target version** exposes it. A common API is `AuthenticationConfiguration.getAuthenticationManager()`, though you should avoid registering extra manager beans if configuration already provides one or causes circular dependencies:

```java
@Bean
AuthenticationManager authenticationManager(
        AuthenticationConfiguration configuration) throws Exception {
    return configuration.getAuthenticationManager();
}
```

This is an abbreviated snippet; import `AuthenticationManager` and `AuthenticationConfiguration` appropriately. Standard form login does not always require declaring this bean manually; test behavior and avoid duplicate provider registration.

## 11. SecurityContext Persistence: A Subtle Bug After Custom Login

Newer configurations do not automatically guarantee that **custom authentication endpoints** persist state. In newer Spring Security lines that use explicit saving, after `authenticate(...)` succeeds, custom code must save `SecurityContext` via the appropriate repository.

```java
Authentication authentication =
    authenticationManager.authenticate(authenticationRequest);

SecurityContext context =
    SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

securityContextRepository.saveContext(context, request, response);
```

This is a **Servlet illustration**, not a complete controller. The manager, repository, request/response, and authentication request must be supplied by the application; you must also handle session fixation, CSRF token lifecycle, success/failure events, and exception handling.

Common post-migration symptom:

1. `POST /login` succeeds and has a principal within that same request.
2. The next `GET /account` redirects back to `/login`.
3. Developers suspect broken cookies, CORS, or authorization, when the root cause may be an **unsaved context** or an accidentally `STATELESS` chain.

**How to verify:** integration test login → subsequent request using the same session/cookies → logout → verify the next request is no longer authorized. For WebFlux, use `ServerSecurityContextRepository`/`WebSession` and Reactor context instead of copying Servlet APIs.

## 12. CSRF When Migrating to Lambda DSL

Browser requests can automatically send session cookies and therefore still require CSRF protection on state-changing operations.

Legacy:

```java
// LEGACY: exception must be reviewed before keeping.
http.csrf().ignoringAntMatchers("/webhook/**");
```

Modern Lambda DSL equivalent:

```java
.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhook/**"))
```

**Do not preserve every exception by default.** If a webhook receives credentials via cookies/Basic Auth or the endpoint's purpose changed, CSRF requirements may differ. When accepting signed webhooks, verify signatures, timestamps, and anti-replay server-side; disabling CSRF alone does not prove a webhook is trustworthy.

| Method | Semantics | Notes |
| --- | --- | --- |
| `GET`, `HEAD`, `OPTIONS`, `TRACE` | Safe methods; must not alter state | A state-mutating GET is a design flaw. |
| `POST`, `PUT`, `PATCH`, `DELETE` | Unsafe methods | With ambient credentials, typically requires a CSRF token or proven equivalent defense. |

### Deferred Tokens and Masking

When migrating from 5.x to newer lines, verify:

1. Does `CsrfTokenRepository` use session or cookie storage?
2. Is the CSRF token loaded/generated **deferred**?
3. Do HTML forms render a masked token while the SPA reads a raw cookie token?
4. Does `CsrfTokenRequestHandler` handle raw/masked tokens properly?
5. Is the token rotated after login/logout or session rotation?
6. Are there cross-origin iframes/forms or overly broad CSRF ignore rules?

An SPA reading `XSRF-TOKEN` and sending `X-XSRF-TOKEN` may require dedicated configuration per the **exact Spring Security version's guide**. Never fix a 403 by calling `csrf.disable()` across an entire session-based UI.

**CORS does not replace CSRF:** cross-site requests can still trigger side effects even when the browser blocks the attacker from reading the response via CORS.

## 13. CORS and Preflight Must Match the Right Chain

A preflight request may look like:

```http
OPTIONS /api/public/catalog HTTP/1.1
Origin: https://dashboard.partner.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

If the new chain responds with `302 /login` or `401` to preflight, the browser may refuse to send the actual request. CORS processing must be integrated **before authentication challenges fail preflight**.

### Servlet Source for a Public Catalog

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource publicCors() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of(
        "https://dashboard.partner.example"));
    config.setAllowedMethods(List.of("GET", "OPTIONS"));
    config.setAllowedHeaders(List.of("X-Client-Version", "Content-Type"));
    config.setAllowCredentials(false);
    config.setMaxAge(1800L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/public/**", config);
    return source;
}
```

In the matching API chain:

```java
.cors(cors -> cors.configurationSource(publicCors))
```

This is a partial snippet; `publicCors` must be a properly typed bean/variable. If `@CrossOrigin` or gateway/MVC CORS is also present, designate **one owner** to avoid conflicts. For WebFlux, use `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`—**never copy Servlet CORS sources**.

**Do not do:**

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

for credentialed CORS requests. When cross-origin cookies are needed, enforce explicit origins, appropriate `Access-Control-Allow-Credentials`, `SameSite`/`Secure` cookies, authorization, and CSRF per threat model. Public APIs that do not need cookies should not enable credentials “just in case”.

## 14. Security Headers in Lambda DSL: Avoid Losing Default Protections

A chain with default header writers (depending on version/configuration) can emit `X-Content-Type-Options: nosniff`, `X-Frame-Options`, cache-related headers, and HSTS on **secure requests**. Policies like CSP, COOP, COEP, CORP, Permissions-Policy, and Referrer-Policy must be selected per application/route.

```java
.headers(headers -> headers
    .frameOptions(frame -> frame.deny())
    .addHeaderWriter(new StaticHeadersWriter(
        "Referrer-Policy", "strict-origin-when-cross-origin")))
```

This is a Servlet snippet. WebFlux must use `StaticServerHttpHeadersWriter` and `headers(h -> h.addWriter(...))`.

### Do Not Copy CSP Site-Wide

```java
.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; object-src 'none'; " +
        "base-uri 'self'; frame-ancestors 'none'")))
```

This policy may fit a page with no external embeds, yet block CDN scripts, inline code, workers, iframes, or WebSocket connections. **Migrating the DSL** is not automatically the right time to rewrite your entire CSP.

- `frame-src` lives on the **parent page loading an iframe**.
- `frame-ancestors` and XFO belong on the **embedded document response**.
- `COOP: same-origin` on an opener page can break OAuth popups.
- `COEP: require-corp` can block `no-cors` CDN resources lacking CORP.
- `CORP: cross-origin` belongs on **public resource responses** when cross-origin embedding is allowed.
- CORS for `fetch` APIs remains independent from CORP.

### HSTS Is a Special Case

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Browsers accept HSTS only over valid HTTPS connections. When TLS terminates at a proxy, verify trusted forwarded headers and the **final response**. Never write static HSTS unconditionally over HTTP to make a local test pass. `includeSubDomains`/preload carries heavy infrastructure and rollback implications.

**Anti-pattern:**

```java
// Do not disable all security headers just to fix one iframe/CDN issue.
http.headers(headers -> headers.disable());
```

This can strip `nosniff`, HSTS, XFO, and other defenses. Fix the exact header, exact chain, or exact response owner instead.

## 15. Session Management: Keep `STATELESS` from Bleeding into Form Login

Configuring session creation in Servlet Lambda DSL:

```java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
```

A bearer-only API can use:

```java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
```

These are **two different contracts**. Never apply `STATELESS` to a web chain using session login and expect cookies to restore the principal.

Additional checks:

- Is the session ID rotated/handled according to session-fixation policy?
- Which layer—Spring, Boot, container, or proxy—sets `Secure`, `HttpOnly`, and `SameSite` on session cookies?
- Are concurrent sessions capped per business policy, or left unconfigured?
- Does logout clear authentication, invalidate the session, and handle cookies/CSRF cleanly?
- Does custom login persist `SecurityContext` per the new contract?

**Reactive is not stateless by default**; it can use `WebSession`. Session and state behavior must be chosen explicitly rather than inferred from the WebFlux label.

## 16. Custom Filters: Update Positioning and Avoid Duplicate Registration

Both legacy and modern Servlet setups can position a filter relative to a security authentication filter:

```java
.addFilterBefore(
    new RequestMethodAuditFilter(),
    UsernamePasswordAuthenticationFilter.class)
```

However, **the new filter order must be reviewed**. If the filter requires an authenticated principal, placing it before `UsernamePasswordAuthenticationFilter` will not meet that requirement. If it is auto-registered by the Servlet container and also added via Spring Security, it can **execute twice**.

### Data-Minimized Audit Filter

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.web.filter.OncePerRequestFilter;

public final class RequestMethodAuditFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {
        auditMethod(request.getMethod());
        chain.doFilter(request, response);
    }

    private void auditMethod(String method) {
        // Record the event to an approved audit sink.
        // Never log Authorization, Cookie, CSRF tokens, or sensitive bodies.
    }
}
```

The `jakarta.servlet` imports match the Spring Framework 6+/Spring Security 6+ ecosystem. Legacy codebases on `javax.servlet` must migrate the **entire dependency/container stack**, not just swap imports. For Reactive, use `WebFilter`/`AuthenticationWebFilter` and Reactor context instead of copying `OncePerRequestFilter`.

## 17. Entry Points, OAuth Callbacks, and Authorization Must Match the Right Chain

After splitting chains, the same `401` condition may be presented differently:

| Endpoint | Intent |
| --- | --- |
| `/account/**` | Redirect to login or respond appropriately for HTML pages. |
| `/api/token/**` | Return `401` for missing/invalid bearer tokens; never render a login form. |
| `/admin/**` | Authenticated user lacking role → `403`. |
| `/api/public/**` OPTIONS | CORS processor handles preflight before any login challenge. |
| `/oauth2/authorization/...` | OAuth authorization endpoint continues to be handled by properly configured security infrastructure. |
| `/login/oauth2/code/...` | OAuth callback and state/PKCE checks continue working. |

Example custom entry point for a Servlet API when an empty HTTP error is desired:

```java
.exceptionHandling(exceptions -> exceptions
    .authenticationEntryPoint(
        (request, response, error) ->
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED)))
```

Import `HttpServletResponse` matching your version. For OAuth2 Resource Server APIs, it is generally better to keep the standard bearer entry point and `WWW-Authenticate` rather than overriding unconditionally.

**Warning:** do not add a separate chain for the OAuth callback just to tweak security headers and accidentally strip the `oauth2Login` filter from the callback. If popups lose `window.opener`, inspect **COOP on the actual opener page**, popup/redirect policies, and fallback design.

## 18. Reactive/WebFlux: Lambda DSL with SecurityWebFilterChain

WebFlux does not inherit Servlet's `WebSecurityConfigurerAdapter`. Modern Reactive pattern:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveWebConfig {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/error").permitAll()
                .pathMatchers(HttpMethod.GET,
                              "/assets/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

This sample only illustrates Reactive web config; it does not yet define a user store, role/object permissions, custom CSRF token repository, or CORS. For applications with a custom frontend login, verify the actual entry point and form-login flow.

### Two Reactive Chains

```java
@Bean
@Order(1)
SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/token/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth -> oauth
            .jwt(Customizer.withDefaults()))
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
```

This is a snippet requiring imports for `Order`, `PathPatternParserServerWebExchangeMatcher`, and JWT configuration. Disable CSRF only when the API is **strictly bearer-only**. Place an `@Order(2)` web fallback chain after it.

**Never copy Servlet CORS sources, `HttpSession`, or `StaticHeadersWriter` into Reactive.** WebFlux uses `org.springframework.web.cors.reactive.*`, `WebSession`, and `StaticServerHttpHeadersWriter`.

## 19. Quick Syntax Migration Map

| Legacy syntax | Lambda DSL / component-based | Traps to verify |
| --- | --- | --- |
| `extends WebSecurityConfigurerAdapter` | `SecurityFilterChain` bean | Adapter removed in 6+. |
| `configure(HttpSecurity)` | Bean receiving `HttpSecurity` and calling `build()` | Explicit matcher/order on every chain. |
| `authorizeRequests()` | `authorizeHttpRequests(auth -> ...)` | Authorization is not lost when Boot fallback backs off. |
| `antMatchers(...)` | `requestMatchers(...)` | Matcher semantics/servlet path are not identically equivalent by default. |
| `.and().formLogin()` | `.formLogin(form -> ...)` | Login page/entry point remains valid. |
| `.and().logout()` | `.logout(logout -> ...)` | CSRF/session and logout HTTP method. |
| `httpBasic()` | `httpBasic(Customizer.withDefaults())` | Avoid unintentionally enabling Basic Auth on APIs. |
| `csrf().disable()` | `csrf(csrf -> csrf.disable())` | Only after evaluating credentials and threat model. |
| `csrf().ignoringAntMatchers(...)` | `csrf(csrf -> csrf.ignoringRequestMatchers(...))` | Exceptions stay narrowly scoped. |
| `headers().frameOptions().deny()` | `headers(h -> h.frameOptions(f -> f.deny()))` | Matches the embedded response properly. |
| `web.ignoring()` | Usually prefer `permitAll` inside chain | Static assets do not lose headers. |
| `configure(AuthenticationManagerBuilder)` | Identity/auth provider/manager beans | Password hashing and persistence. |
| Custom filter/adapter | Filter on the right chain | Ordering, duplicate registration, context. |
| Servlet config to WebFlux | `SecurityWebFilterChain`/`ServerHttpSecurity` | Different runtime APIs, repositories, and tests. |

This is a directional guide, **not a signature guarantee for every patch version**. When a method is missing or deprecated, check the migration guide/Javadoc for your exact version.

## 20. MockMvc: Testing HTTP Headers and Authorization After Migration

Assume the test fixture serves `/account`, `/admin/users`, and `/assets/public/app.js`, with `spring-security-test` and matching static imports.

```java
mockMvc.perform(get("/account").with(user("student")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"))
    .andExpect(header().string(
        "X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Referrer-Policy", "strict-origin-when-cross-origin"));

mockMvc.perform(get("/admin/users").with(user("student")))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/admin/users")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());

mockMvc.perform(get("/assets/public/app.js"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"));
```

This is a **test body sample**, not a complete file. Returning 200 assumes the controller/resource fixture exists and the policy aligns. If assets are not served through Spring, MockMvc will not observe the final CDN response.

### Secure Requests and HSTS

```java
mockMvc.perform(get("/account")
        .secure(true)
        .with(user("student")))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

This test only proves the writer runs when MockMvc simulates a secure request; test real HTTPS through the proxy/ingress before rollout.

### Negative Tests for Matchers

```text
/admin/users             regular user → denied
/administrator           regular user → not opened unintentionally
/api/token/me            missing token → 401
/api/token/public/info   public only when an explicit rule exists
/assets/private/file.pdf anonymous → denied
/admin/%2e%2e/other      handled per firewall/matcher
```

Do not treat a few `200` responses for valid users as proof that the whole system is secure.

## 21. MockMvc: CSRF and Side-Effect Testing

Assuming `POST /account/email` updates the user's own email:

```java
mockMvc.perform(post("/account/email")
        .with(user("student"))
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/account/email")
        .with(user("student"))
        .with(csrf())
        .param("email", "new@example.test"))
    .andExpect(status().is2xxSuccessful());
```

`csrf()` is a helper from `spring-security-test`. A `2xx` status assumes the test fixture; real controllers may return `302` or `204`. **Crucially:** the tokenless test must verify the email **did not change**; a request with a token from a user who does not own the target object must still be rejected. CSRF is only one layer and never replaces authorization.

With custom login, add a **two-request test sharing cookies** plus logout; this catches `SecurityContextRepository` or session policy regressions after upgrades.

## 22. WebTestClient: Regression Testing for Reactive

```java
webTestClient.mutateWith(mockUser("student"))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff")
    .expectHeader().valueEquals(
        "Referrer-Policy", "strict-origin-when-cross-origin");

webTestClient.mutateWith(mockUser("student"))
    .get().uri("/admin/users")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .get().uri("/admin/users")
    .exchange()
    .expectStatus().isOk();
```

`mockUser` comes from `SecurityMockServerConfigurers` in `spring-security-test`.

### Reactive CSRF

```java
webTestClient.mutateWith(mockUser("student"))
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("student"))
    .mutateWith(csrf())
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

The test body/content type must match the real handler. For Reactive custom login, test `ServerSecurityContextRepository` and `WebSession` across multiple requests from the **same client**.

## 23. Browser, Proxy, and CDN: Isolated HTTP Tests Are Not Enough

| Policy / flow | What MockMvc/WebTestClient tells you | What browser/infra must prove |
| --- | --- | --- |
| XFO/CSP `frame-ancestors` | Header on the embedded response | Same/cross-origin iframes allowed/blocked properly. |
| CORS API | ACAO/preflight response | `fetch` succeeds from valid origin, denied from unknown origin. |
| CSRF + cookies | Server rejects POST without token | SPA/form obtains token correctly after login/logout. |
| COOP | Header on opener/popup | `window.opener` and OAuth callbacks work or fall back safely. |
| COEP/CORP | Headers on HTML/resources | `no-cors` CDN images/scripts work or are properly blocked. |
| HSTS | Header on mock secure request | Real HTTPS through gateway, correct host and subdomains. |
| Security context | Session unit/integration test | Cookie flags and real browsers preserve state properly. |
| Firewall | Response to unusual URLs | Gateway rewrites/path normalization do not bypass rules. |

A `200 OK` image response can still be blocked by the browser via COEP/CORP/CORS/CSP. A `404` missing image does not prove policy blocking works. You need both a **successful load case** and a **blocked case** for the same resource with response and Console evidence.

Playwright covers Chromium, Firefox, and WebKit, but does not replace real Safari/iOS verification when required by product commitments. Header tests also do not replace direct HTTP client authorization checks: CORS/COOP/CORP **are not server permissions**.

## 24. Common Migration Pitfalls

| Symptom | Likely cause | How to diagnose |
| --- | --- | --- |
| Anonymous user gets 200 on private route | New chain lacks authorization or has broad `permitAll` | Assert `anyRequest().authenticated()` and test roles. |
| API returns HTML login instead of 401 JSON | API chain didn't match; fallback came first | Check `securityMatcher`, `@Order`, and entry point. |
| Login succeeds, next request is anonymous | Context unsaved, wrong cookie/session, misapplied `STATELESS` | Test `saveContext`/repository and session. |
| Form POST gets 403 after upgrade | CSRF token repository/deferred/masking flow | Test raw/masked token, handler, and SPA. |
| OPTIONS redirects to `/login` | CORS processor not ordered before auth | Check CORS source and preflight handling. |
| Static JS lacks `nosniff` | `web.ignoring` or CDN bypassed chain | Use `permitAll` through chain or CDN writer. |
| HSTS absent on local HTTP | Request is not secure | Test HTTPS/forwarded headers; do not disable HSTS. |
| Admin path accidentally opened | Different matcher semantics/rewrites | Test slashes, encoded paths, `servletPath`, firewall. |
| Iframe broken | XFO/CSP/COEP on wrong response | Check embedded page and request mode. |
| OAuth popup loses opener | Incompatible COOP on opener/popup | Evaluate flow and narrow exception. |
| Audit filter runs twice | Container auto-registration + Spring chain | Pick one owner and test order. |
| `javax.servlet` class not found | Incomplete Jakarta migration | Align Boot/Framework/container/dependencies. |

Do not assume “Lambda DSL caused every error”: separate syntax changes, policy changes, framework default changes, and proxy/browser behavior.

## 25. Safe Migration Rollout Plan

1. **Lock exact versions:** Spring Boot/Security/Framework, Java, servlet container, and dependencies.
2. **Capture baseline:** HTTP headers, CSRF, CORS, URL authorization, sessions, logout, browser framing/popups/CDN.
3. **Decompose adapters:** identify user sources, path rules, ignored URLs, custom filters, and headers.
4. **Migrate syntax first, change policies later:** avoid upgrading at the exact same time as rolling out new site-wide CSP/COEP if unnecessary.
5. **Define clear chains:** narrow matchers first, fallback last, authorization inside every chain.
6. **Convert identity to beans:** verify password hashing, providers, and custom auth managers.
7. **Verify CSRF/session:** token lifecycle, explicit `SecurityContext` saving, logout/fixation/cookies.
8. **Integrate CORS and security headers:** clear ownership across Spring, MVC/WebFlux, and proxy/CDN.
9. **Run positive and negative tests:** beyond compiling, verify side effects and user/tenant data isolation.
10. **Browser regressions and canary:** OAuth popups, iframes, cross-origin assets, cookies on target browsers.
11. **Monitor:** unexpected 401/403 spikes, 302 login loops, CSRF failures, CORS preflight failures, session errors.
12. **Narrow rollback:** restore safe chains/policies per route; never disable all CSRF/headers/firewall.

Change record template:

```text
Old Spring Security version: <resolved version>
New Spring Security version: <resolved version>
Stack: Servlet | Reactive
Chain list, matchers, order: <reviewed>
Auth method per chain: session | bearer | OAuth2
CSRF decision: <threat model>
CORS & headers owner: Spring | gateway | CDN
SecurityContext repository: <chosen>
Baseline test IDs: <list>
Approved behavior deviations: <reason and approver>
Canary and rollback: <rollout plan>
```

## 26. Case-Study Exercises

**Case A — Legacy adapter.** A `WebSecurityConfigurerAdapter` contains `antMatchers("/admin/**").hasRole("ADMIN")`, `formLogin()`, and `web.ignoring("/static/**")`. Convert it to a `SecurityFilterChain` bean, preserve `nosniff` on static resources, and write a negative test for regular users.

**Case B — Chain ordering.** The token chain is `@Order(2)` while the `anyRequest()` fallback is `@Order(1)`. Why does the API return a login page? Fix the ordering and prove a request without a token receives `401`.

**Case C — CSRF.** A team uses `csrf.disable()` for all `/api/**` even though `/api/profile` accepts session cookies. Point out the flawed threat model, split the requests/chains safely, and test side effects.

**Case D — Context persistence.** Custom login succeeds, yet the next private GET becomes anonymous. How will you inspect `SecurityContextRepository.saveContext`, session IDs, and the request sequence?

**Case E — CORS.** Preflight from `https://dashboard.partner.example` redirects to login, while arbitrary origins receive ACAO `*`. Propose a CORS source, matcher, and two tests.

**Case F — Matchers.** When `/admin/**` moves to `requestMatchers`, URL-encoded characters, slashes, and semicolons behave differently behind the gateway. Build a positive/negative test table and explain why `StrictHttpFirewall` must not be disabled broadly.

**Case G — Filters.** A custom `OncePerRequestFilter` executes twice and occasionally logs `Authorization`. Identify the cause of duplicate registration, filter positioning, and a safe audit policy.

**Case H — WebFlux.** Migrate web session + `Referrer-Policy` intent to `SecurityWebFilterChain`. List the APIs that differ from Servlet and write two `WebTestClient` assertions.

**Case I — CDN.** After migrating chains, an isolated page has `COEP: require-corp`, yet `no-cors` CDN images lack CORP. Why is editing the HTML's `StaticHeadersWriter` insufficient? Specify where the header belongs.

**Case J — Release criteria.** Code compiles and HTTP headers look identical, yet `/account/export` suddenly becomes `permitAll`. How should you block the release, and what tests catch similar mistakes?

### Solution Hints

- **A:** `SecurityFilterChain`/Lambda DSL and `permitAll` through the chain; assert `nosniff`.
- **B:** narrow matchers before fallback; API uses a bearer entry point.
- **C:** sessions/ambient credentials still require CSRF; never rely on the “REST” label.
- **D:** test login → follow-up request → logout with the same cookie; review repository and explicit saving.
- **E:** origin allowlist and CORS processor; preflight before auth challenge.
- **F:** check paths after proxy rewrites, matcher semantics, and keep the firewall enabled.
- **G:** prevent duplicate container auto-registration + Spring `addFilter`; never log secrets.
- **H:** use `ServerHttpSecurity`, `SecurityWebFilterChain`, `StaticServerHttpHeadersWriter`, and `WebTestClient`.
- **I:** CORP belongs on the **CDN resource response**, not on the requesting HTML.
- **J:** critical authorization regression—block rollout; add negative tests per URL/object/tenant.

## 27. Pre-Merge Acceptance Checklist

| Area | Criteria |
| --- | --- |
| **Version** | Resolved dependencies are verified; code no longer relies on adapters removed in 6+. |
| **Chains** | Matchers and `@Order` are accurate, a fallback exists, and no sensitive route sits outside all chains. |
| **Authorization** | Anonymous/user/ADMIN and object/tenant permissions have positive & negative tests. |
| **Authentication** | Login/form/bearer/OAuth2 entry points match each chain without unintended mixing. |
| **CSRF** | Tokenless session mutations are blocked; SPA/logout/token lifecycles are tested. |
| **SecurityContext** | Login → follow-up request → logout works; custom auth saves context when needed. |
| **Session** | Stateless only where appropriate; session fixation/cookies/concurrency meet requirements. |
| **CORS** | Preflight and origin allowlists work; unlisted origins receive no grant. |
| **Headers** | `nosniff`, XFO, HTTPS HSTS, CSP, and specific policies appear on the right responses; never disable all. |
| **Static assets** | Public assets pass through the chain or receive equivalent headers at the CDN. |
| **Custom filters** | No duplicate execution, proper ordering, no credential logging. |
| **Firewall** | Encoded paths/slashes/semicolons and proxy rewrites cannot bypass rules. |
| **Reactive parity** | Uses matching APIs, repositories, `WebSession`, and `WebTestClient`. |
| **Browser** | OAuth, iframes, CDNs, cookies, and cross-origin behavior verified. |
| **Rollout** | Before/after snapshots, owner, canary, and viable rollback ready. |

## 28. Conclusion

**Migrating legacy inheritance configurations to security chains and Lambda DSL is a shift in security architecture, not just method renaming.** A single adapter used to bundle authentication, authorization, CSRF, CORS, headers, sessions, and filters; the modern model splits them into beans and chains with clearer boundaries. Those benefits materialize only when **matchers, chain ordering, and protection contracts** are thoroughly verified.

In **SPRING_SECURITY_HTTP_PROTECTION**, preserve HTTP and browser defense layers: **CSRF for sessions, origin-scoped CORS, HSTS over HTTPS, iframe-appropriate XFO/CSP, per-document/resource COOP/COEP/CORP, HTTP firewall, and session persistence**. Never turn off these defenses merely to silence errors in legacy code.

A durable workflow: **extract legacy intent → capture baseline → configure security chains + Lambda DSL → migrate identity and repositories → test authorization/CSRF/session/headers → test browsers/proxies → roll out with rollback readiness**.

### Version-Accurate Reference Documentation

- [Spring Security — Migration](https://docs.spring.io/spring-security/reference/migration/index.html): upgrade roadmap across versions.
- [Spring Security — Servlet Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): security chains and Java configuration.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): URL authorization, matchers, and rule ordering.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): token repositories, SPAs, and token-handling changes.
- [Spring Security — Servlet HTTP Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): header writers, XFO, HSTS, and CSP.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS integration and preflight.
- [Spring Security — Authentication Persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html): security context and state persistence.
- [Spring Security — Reactive WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF in WebFlux.
- [Spring Security — Reactive HTTP Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): reactive header writers.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, request modes, and credentials.
- [MDN — CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): CSP and browser enforcement.
