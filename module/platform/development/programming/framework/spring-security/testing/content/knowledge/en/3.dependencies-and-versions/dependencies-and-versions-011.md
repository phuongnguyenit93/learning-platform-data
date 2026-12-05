# Avoiding Mixing the `SecurityFilterChain` Model with Incompatible Legacy Configuration

Spring Security transitioned from a centralized inheritance model via `WebSecurityConfigurerAdapter` to a model declaring `SecurityFilterChain` beans. During transition periods, an older project may still compile with the adapter, yet adding new chain beans without understanding how Spring selects a chain can result in overlapping filter chains, shadowed rules, or endpoints left unprotected. Starting in Spring Security 6.0, `WebSecurityConfigurerAdapter` was removed; incompatible legacy code will no longer compile.

This lesson guides you through identifying and migrating configurations safely: distinguishing Servlet and Reactive configuration, understanding how `FilterChainProxy` selects the first chain matching a request, organizing multiple chains purposefully, migrating authentication/method security, and writing tests to catch shadowed or missing configurations.

This content belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module verifies authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize legacy configuration and determine which Spring Security versions still support it.
2. Convert `WebSecurityConfigurerAdapter` into `SecurityFilterChain` beans without losing authentication or authorization rules.
3. Distinguish `securityMatcher()` (selecting a **chain**) from `requestMatchers()` (selecting an **authorization rule** within a chain).
4. Organize multiple `SecurityFilterChain` beans with clear ordering and scope.
5. Avoid mixing Servlet `HttpSecurity` with Reactive `ServerHttpSecurity`.
6. Migrate `AuthenticationManagerBuilder`, `WebSecurityCustomizer`, and method security according to their intended purpose.
7. Use `MockMvc`/`WebTestClient` and Spring Security Test to detect shadowed chains, missing fallbacks, or rules no longer taking effect.

## 2. Why Did the Configuration Model Change?

In older generations of Spring Security, applications commonly extended `WebSecurityConfigurerAdapter` and overrode `configure(HttpSecurity)`, `configure(WebSecurity)`, or `configure(AuthenticationManagerBuilder)`. That approach bundled multiple responsibilities into one configuration class.

Spring Security 5.7 deprecated `WebSecurityConfigurerAdapter` in favor of bean-based configuration; Spring Security 5.8 provided a transition period and migration guide; in Spring Security 6.0, the adapter was removed. In Security 6.x/7.x, Servlet configurations should declare one or more `SecurityFilterChain` beans.

| Spring Security Line | Status of `WebSecurityConfigurerAdapter` | Path Forward |
|---|---|---|
| 5.6 and earlier | Legacy model still supported | Can be kept in older apps; consider planned migration |
| 5.7–5.8 | Deprecated / transition period | Gradually migrate to `SecurityFilterChain` beans and authentication beans |
| 6.x | Removed | Must use the bean-based model |
| 7.x | Adapter API absent | Use current Servlet or Reactive configuration |

Do not infer the Security version solely from source code. With Spring Boot, check the BOM and dependency tree; with plain Spring Framework, check the actual resolved `spring-security-*` modules.

### 2.1. Signs of Legacy Configuration

A class with the following signs is usually written in the legacy style:

- `extends WebSecurityConfigurerAdapter`.
- Overriding `configure(HttpSecurity http)`.
- Overriding `configure(WebSecurity web)`.
- Overriding `configure(AuthenticationManagerBuilder auth)`.
- Calling `authorizeRequests()`, `antMatchers()`, or `mvcMatchers()`.
- Placing all configuration inside one adapter class rather than declaring chain beans.

Example:

```java
@Configuration
@EnableWebSecurity
public class LegacySecurityConfig extends WebSecurityConfigurerAdapter {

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

This snippet is incompatible with Spring Security 6.x because the adapter was removed. Migration is not merely deleting `extends`: each responsibility of the adapter must move to the right new bean or configuration.

## 3. Bean-Based Model for Servlet

For Servlet/Spring MVC, the primary entry point is `HttpSecurity`. Configuration is built as a `SecurityFilterChain` bean:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

Key imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
```

In Spring Boot, auto-configuration usually enables web security configuration already; `@EnableWebSecurity` may not need to be declared again. In plain Spring Security applications, configure the appropriate infrastructure so chain beans register with `FilterChainProxy`.

**What must be preserved during migration:** all required rules must be moved into the new chain. Once an application declares a `SecurityFilterChain` bean, Spring Boot's default web security configuration backs off. Do not assume Boot will automatically add a default chain to protect URLs omitted from your custom chain.

### 3.1. Mapping Responsibilities from Adapter to Beans

| Legacy Configuration | Common Migration Approach | Notes |
|---|---|---|
| `configure(HttpSecurity)` | One or more `SecurityFilterChain` beans | Each chain calls `http.build()` |
| `configure(WebSecurity)` | `WebSecurityCustomizer` if truly needing to bypass Security filters; usually prefer `permitAll` inside the chain | Bypassing filters has different consequences from permitting access |
| `configure(AuthenticationManagerBuilder)` | `UserDetailsService`, `PasswordEncoder`, `AuthenticationProvider` beans, or dedicated authentication config | Do not carry over builder overrides verbatim into new code |
| `authenticationManagerBean()` | Obtain `AuthenticationManager` via `AuthenticationConfiguration` when the app genuinely needs to expose the bean | Do not expose it solely because the old adapter had that method |
| `@EnableGlobalMethodSecurity` | `@EnableMethodSecurity` | Separately verify pre/post, secured, and JSR-250 |

## 4. Distinguishing Chain Matchers from Authorization Matchers

This is the most common cause of misconfigured multi-chain setups.

- `securityMatcher(...)` determines **which requests belong to this `SecurityFilterChain`**.
- `requestMatchers(...)` sits inside `authorizeHttpRequests` and determines **which permissions apply to a request after the chain has been selected**.

Example:

```java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().hasRole("API_USER")
        )
        .httpBasic(Customizer.withDefaults());

    return http.build();
}
```

In this example, `securityMatcher("/api/**")` scopes the chain to requests starting with `/api/`. Inside that chain, `/api/public/**` permits anonymous access; all other API requests require role `API_USER`.

If you write `requestMatchers("/api/**").hasRole("API_USER")` without scoping the chain, that rule is merely an authorization rule inside the active chain; it does not create a separate chain.

### 4.1. How Spring Selects a Chain

`FilterChainProxy` iterates through the list of `SecurityFilterChain` beans in order. For a given request, **the first chain whose matcher matches is selected**. Subsequent chains are not tried simply because the request is denied in the first chain.

This leads to three consequences:

1. Narrower-scoped chains should come before general chains.
2. The final chain is usually a fallback for remaining requests.
3. If no chain matches, the request does not pass through the security filters of those chains.

Diagram:

```mermaid
flowchart TD
    A[HTTP request] --> B[FilterChainProxy]
    B --> C{Chain @Order 1 matcher?}
    C -- Match --> D[Run chain 1 only]
    C -- No match --> E{Chain @Order 2 matcher?}
    E -- Match --> F[Run chain 2 only]
    E -- No match --> G{Fallback chain?}
    G -- Match --> H[Run fallback chain]
    G -- No match --> I[No SecurityFilterChain matched]
    D --> J[Authentication / CSRF / Authorization]
    F --> J
    H --> J
```

### 4.2. Example of Intentional Multiple Chains

An application with an HTTP Basic API and a form-login admin UI can declare:

```java
@Configuration
class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().hasRole("API_ADMIN")
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

The API chain matches only `/api/**`. The browser chain declares no `securityMatcher`, making it the catch-all chain for requests not handled by the API chain. `@Order(1)` and `@Order(2)` express the ordering intent clearly.

**Having multiple `SecurityFilterChain` beans is not wrong.** Multiple chains are a valid design when scopes are partitioned intentionally. Bugs happen when a broad chain precedes a specialized chain, matchers overlap unintentionally, or a fallback is missing.

### 4.3. Bug: Two Chains Both Matching Every Request

Dangerous example:

```java
@Bean
@Order(1)
SecurityFilterChain firstChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth.anyRequest().permitAll());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated());
    return http.build();
}
```

The first chain has no `securityMatcher` restriction, so it matches every request. The second chain will never be selected for requests already matched by the first chain. The `ADMIN` rule in the second chain fails to protect `/admin/**`.

Fix: restrict the first chain with a specific matcher, or merge the rules into one chain if separate filters/policies are not needed. Always retain a fallback chain with clear authentication and authorization rules.

## 5. Do Not Accidentally Mix Legacy Adapters and Chain Beans

During Spring Security 5.7/5.8, the legacy adapter could still coexist to ease migration. However, when a project both extends `WebSecurityConfigurerAdapter` and declares `SecurityFilterChain` beans, both configuration sources contribute chains to `FilterChainProxy`.

Coexistence does not immediately crash in every case. The problem is that **chain ordering and scope** can become unclear. A legacy adapter with a broad configuration may intercept requests before the new chain; conversely, a broad new chain may shadow the adapter configuration.

Migration rules:

- Within one Servlet application, choose a consistent configuration model for chains.
- When migrating an adapter, move all of its rules into chain beans and then delete the old adapter.
- If two sources must coexist temporarily during transition, explicitly document each chain's matcher and order, and write tests confirming requests hit the expected policies.
- Never use coexistence as a shortcut to "add a rule" without understanding that `FilterChainProxy` picks the first matching chain.

From Spring Security 6.0 onward, the adapter class is removed, so keeping the old model on the same classpath is no longer possible.

## 6. Migrating `AuthenticationManagerBuilder` and User Configuration

Legacy adapters often overrode:

```java
@Override
protected void configure(AuthenticationManagerBuilder auth) throws Exception {
    auth.inMemoryAuthentication()
        .withUser("admin")
        .password("{noop}secret")
        .roles("ADMIN");
}
```

With bean-based configuration, declare authentication components as beans as needed:

```java
@Configuration
class UserAuthenticationConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails admin = User.withUsername("admin")
            .password(encoder.encode("change-me"))
            .roles("ADMIN")
            .build();

        return new InMemoryUserDetailsManager(admin);
    }
}
```

The example illustrates in-memory user setup for test/demo environments. Never use sample passwords in production. When an application uses LDAP, JDBC, custom authentication providers, or an OAuth2 Resource Server, configure the corresponding provider/module instead of creating an unrelated `UserDetailsService`.

If the application needs to inject `AuthenticationManager` directly, obtain it from `AuthenticationConfiguration`:

```java
@Bean
AuthenticationManager authenticationManager(
        AuthenticationConfiguration configuration) throws Exception {
    return configuration.getAuthenticationManager();
}
```

Expose this bean only when an application component actually needs to call it. If HTTP Basic/form login already uses auto-configured authentication from appropriate beans, there is no need to create an `AuthenticationManager` bean merely to mimic the old adapter's `authenticationManagerBean()` method.

## 7. Migrating `WebSecurity` to `WebSecurityCustomizer` — and When Not to Ignore

Legacy adapters could override `configure(WebSecurity)`:

```java
@Override
public void configure(WebSecurity web) {
    web.ignoring().antMatchers("/assets/**");
}
```

In the new model, `WebSecurityCustomizer` can be declared:

```java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring().requestMatchers("/assets/**");
}
```

However, **ignoring differs from `permitAll`**:

- `permitAll()` permits access through the Security chain; other filters in the chain still process the request.
- `web.ignoring()` excludes the request from the Spring Security filter chain; filters such as security headers or other protections do not run for that request.

For ordinary static resources, consider using `permitAll()` inside `SecurityFilterChain`:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/assets/**", "/favicon.ico").permitAll()
    .anyRequest().authenticated()
)
```

Use `ignoring` only when you genuinely want to bypass the entire Security filter chain and have evaluated the impact. Do not mechanically convert `web.ignoring().antMatchers(...)` into `web.ignoring().requestMatchers(...)` without reviewing protection goals.

## 8. Method Security Is a Separate Configuration, Not a Replacement for the HTTP Chain

Another misconception is thinking that having a `SecurityFilterChain` automatically activates `@PreAuthorize` annotations. The two mechanisms have different scopes:

- `SecurityFilterChain` protects HTTP requests at the Servlet layer.
- `@EnableMethodSecurity` enables authorization on Spring-managed bean methods.
- In Reactive, method security can use the same method security annotations, while context propagates via the Reactive pipeline.

Legacy configuration:

```java
@EnableGlobalMethodSecurity(prePostEnabled = true)
class LegacyMethodSecurityConfig {
}
```

New configuration:

```java
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

If the application uses `@Secured` or JSR-250 `@RolesAllowed`, explicitly enable the corresponding options:

```java
@EnableMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
```

Do not drop method security configuration when migrating away from an adapter. If it previously lived in the same configuration class, move it to an explicit configuration and write a separate service test proving `@PreAuthorize` works through the Spring AOP proxy.

## 9. Servlet and Reactive Are Two Distinct Models

`SecurityFilterChain` is the Servlet model. WebFlux uses `SecurityWebFilterChain` with `ServerHttpSecurity`. Do not swap one for the other simply by renaming classes.

| Aspect | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Chain bean | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Enabling config | `@EnableWebSecurity` when needed | `@EnableWebFluxSecurity` when needed |
| HTTP testing | `MockMvc` | `WebTestClient` |
| Chain matcher | `securityMatcher(...)` | `securityMatcher(...)` on `ServerHttpSecurity` |
| Authorization DSL | `authorizeHttpRequests(...)` | `authorizeExchange(...)` |
| Path matcher | `requestMatchers(...)` | `pathMatchers(...)` |
| Security context | Typically uses `SecurityContextHolder` per Servlet mechanics | Propagated via Reactor Context |

Reactive configuration example:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Reactive applications do not use `WebSecurityConfigurerAdapter`. If you see the adapter in an example labeled WebFlux, double-check: it may be a Servlet example or an article mixing both stacks.

In a Boot application containing both MVC and WebFlux starters, Boot may choose the Servlet application type depending on the classpath. If the target is WebFlux, inspect dependencies and `spring.main.web-application-type=reactive` in appropriate configuration; never conclude an app is Reactive solely from seeing `WebTestClient` in a test.

## 10. Tests to Catch Shadowed or Missing Chains

A new configuration should only be considered successfully migrated once tests confirm critical URLs retain proper behavior. Build a representative request matrix for each chain.

Assume:

- `/api/admin/**` belongs to the API chain, requiring role `API_ADMIN`.
- `/api/public/**` is publicly accessible.
- `/admin/**` belongs to the browser chain, requiring role `ADMIN`.
- The API uses HTTP Basic; the browser UI uses form login.

### 10.1. MVC Testing with `MockMvc`

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityChainsTest {

    @Autowired
    MockMvc mvc;

    @Test
    void publicApiIsAllowedAnonymously() throws Exception {
        mvc.perform(get("/api/public/status"))
            .andExpect(status().isOk());
    }

    @Test
    void apiUserWithoutAdminRoleIsForbidden() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("analyst").roles("API_USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void apiAdminCanAccessApiAdminRoute() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("admin").roles("API_ADMIN")))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void browserUserCannotAccessAdminPage() throws Exception {
        mvc.perform(get("/admin/reports"))
            .andExpect(status().isForbidden());
    }
}
```

This is a skeleton example; add static imports for `user()`, `get()`, `status()`, and corresponding controller configuration. `user()` and `@WithMockUser` mock authentication to test authorization; they do not verify passwords or an actual HTTP Basic handshake.

If you want to verify real HTTP Basic, send an appropriate Basic header or use Spring Security Test's `httpBasic(...)` request post-processor. For form login, test redirects and sessions/cookies in separate tests.

### 10.2. Distinguishing `401`, `403`, and CSRF in Tests

- Anonymous requests to Basic/Bearer APIs typically receive `401`, depending on the entry point.
- Anonymous requests with form login typically receive a `302` redirect to the login page.
- Authenticated requests lacking an authority typically receive `403`.
- A `POST` request missing a CSRF token may receive `403` before authorization rules are even evaluated.

When testing authorization for `POST`, supply a valid CSRF token to isolate the permission rule:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mvc.perform(post("/api/admin/reports")
        .with(user("analyst").roles("API_USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

Write a separate missing-token case to confirm CSRF is active. Do not assume a chain is wrong simply because a `POST` request returns `403`; identify which filter rejected the request.

### 10.3. Enabling Logs to Observe Chain Selection

In test/debug environments, you can increase logging:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
```

Logs show how requests match against chains and which filters execute. Do not leave `TRACE` enabled long-term in production, as logs can be verbose and contain sensitive details about requests/security flows.

## 11. Common Configuration Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `WebSecurityConfigurerAdapter` fails to compile on Security 6 | Adapter was removed | Migrate to `SecurityFilterChain` beans |
| Admin URL is permitted despite admin chain blocking rule | Broad chain appears earlier and matches the request first | Adjust `@Order` and `securityMatcher` |
| API chain never runs | Chain matcher does not match actual path | Check context path, servlet path, matcher, and test request |
| Request matches no chain | Missing fallback chain or matcher misses the URL | Add a final catch-all chain or intentionally broaden scope |
| `requestMatchers` rule appears ignored | Request was already handled by another chain | Check chain-level order and matchers |
| Adding `SecurityFilterChain` removes default security on other URLs | Boot's default chain backed off | Explicitly declare rules for all URLs needing protection |
| Static resources lack security headers | Using `web.ignoring()` | Consider `permitAll()` so requests still pass through the filter chain |
| Authentication fails after migration | Legacy `AuthenticationManagerBuilder` not migrated | Declare appropriate `UserDetailsService`/`PasswordEncoder`/`AuthenticationProvider` |
| `@PreAuthorize` has no effect | Method security not enabled or bean bypasses proxy | Check `@EnableMethodSecurity`, Spring-managed beans, and proxies |
| Using Servlet config for WebFlux | Confused `HttpSecurity` with `ServerHttpSecurity` | Use `SecurityWebFilterChain` and `WebTestClient` |
| `403` test unclear whether due to role or CSRF | `POST` request missing token | Add `csrf()` for authorization case and test CSRF separately |

## 12. Safe Migration Workflow

When migrating a project from legacy adapters to bean-based configuration, follow these steps:

1. **Record versions:** identify resolved Spring Boot, Spring Security, and Spring Framework versions.
2. **List every adapter:** find all classes extending `WebSecurityConfigurerAdapter`, including test configurations.
3. **Group responsibilities:** HTTP rules, authentication providers, `WebSecurity` ignores, method security, and session/CSRF.
4. **Design chains:** decide on one chain vs. multiple chains; document matchers, order, and fallback for each.
5. **Migrate HTTP configuration:** move each `configure(HttpSecurity)` into a `SecurityFilterChain`, preserving rule order, CSRF, login, logout, CORS, and session policy.
6. **Migrate authentication:** replace `AuthenticationManagerBuilder` with appropriate beans/providers; expose `AuthenticationManager` only if there is a consumer.
7. **Migrate `WebSecurity` ignores:** evaluate each URL, preferring `permitAll` if security filters should still run.
8. **Migrate method security:** use `@EnableMethodSecurity` and keep tests targeting proxied beans.
9. **Delete old adapters:** avoid having both models contribute chains unintentionally.
10. **Run the test matrix:** anonymous, authenticated lacking permissions, sufficient permissions, CSRF, and paths belonging to each chain.
11. **Inspect logs and dependency tree:** confirm the right chains are selected and no versions are mixed.

Do not delete an adapter before migrating all of its configuration. If migration spans multiple pull requests during Security 5.7/5.8, clearly document what remains in the adapter vs. what moved to chain beans; never leave two configurations covering the same path without tests.

## 13. Configuration Review Checklist

Before merging a Security configuration change, reviewers should verify:

| Question | Passing Criterion |
|---|---|
| Does the version still support legacy adapters? | No adapter used on Security 6+ |
| Do an old adapter and new chain beans coexist? | If coexisting during transition, matcher/order and scope are explained and proven by tests |
| Does each chain have a clear matcher? | Specialized chains have narrow scope; a fallback chain is defined |
| Is the difference between `securityMatcher` and `requestMatchers` respected? | One selects the chain; the other selects authorization rules |
| Is chain order correct? | Narrow chains first, general chain last |
| Does every protected route belong to a chain? | Fallback or matchers provide complete coverage |
| Is `web.ignoring()` used? | Evaluated why `permitAll()` is not used instead |
| Has authentication been fully migrated? | Appropriate `UserDetailsService`/provider/password encoder present |
| Is method security still active? | `@EnableMethodSecurity` and proxy tests pass |
| Are Servlet and Reactive kept separate? | Builders, chains, clients, and contexts match the stack |
| Do tests cover both allowed and denied cases? | Anonymous, insufficient permissions, sufficient permissions, and CSRF where applicable |

## 14. Practice Exercise

A legacy application has a `LegacySecurityConfig extends WebSecurityConfigurerAdapter` class with these rules:

- `/public/**`: permitted for everyone.
- `/api/**`: requires role `API_USER`.
- `/admin/**`: requires role `ADMIN`.
- Other URLs: require authentication.
- `/assets/**`: currently added to `web.ignoring()`.

The application is upgraded to Spring Security 6.x. Complete the following:

1. Migrate the legacy configuration into a `SecurityFilterChain` bean.
2. Evaluate `/assets/**`: switch to `permitAll()` if security headers/filters should still execute, or document the reason if keeping it ignored via `WebSecurityCustomizer`.
3. Write an anonymous test for `/public/**`, an insufficient-permission test for `/api/**`, and a valid-role test for `/admin/**`.
4. If splitting API and browser into two chains, define explicit `@Order`, `securityMatcher`, and fallback.
5. Create one test request targeting an API path and one targeting a browser path to prove the corresponding chain is selected.
6. Enable `TRACE` logging in the test environment to inspect matchers when unexpected results occur.
7. Verify method security after migration and confirm beans are invoked through proxies.

**Completion criteria:** no removed adapter APIs remain; every path has a matching chain; rules are not shadowed by another chain; authentication, authorization, and CSRF preserve proper behavior; tests cover both allowed and denied cases.

## 15. Official References

- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain` bean configuration.
- [Spring Security — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html#_multiple_httpsecurity_instances): multiple chains, matchers, and ordering.
- [Spring Security 5.8 — Preparing for 6.0](https://docs.spring.io/spring-security/reference/5.8/migration/index.html): migration path from legacy APIs.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests` and request authorization.
- [Spring Security — Reactive Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `ServerHttpSecurity` and `SecurityWebFilterChain`.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity` and method authorization.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): `MockMvc` integration, authentication, and authorization testing.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient` integration and Reactive security testing.
- [Spring Boot — Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration and how Boot handles custom `SecurityFilterChain`s.

> **Remember:** a request passes through only the first chain that matches it. Therefore, safe migration is not merely swapping `WebSecurityConfigurerAdapter` for `SecurityFilterChain`; you must clearly define each chain's scope, order, authentication providers, and tests proving every route remains protected as intended.
