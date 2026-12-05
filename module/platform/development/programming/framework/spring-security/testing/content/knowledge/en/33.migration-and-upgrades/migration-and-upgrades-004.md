# Migrating Legacy Security Configuration to SecurityFilterChain Beans When Appropriate

In the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications. `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC helpers detect requests that are allowed or denied contrary to policy. When upgrading Spring Security, **preserving security behavior matters more than merely making source code compile**.

A common scenario: a long-lived Servlet project configures security using a class that `extends WebSecurityConfigurerAdapter`, `configure(HttpSecurity)`, `authorizeRequests()`, and `antMatchers()`. In the Spring Security 6 generation, `WebSecurityConfigurerAdapter` was removed; the recommended approach is **declaring `SecurityFilterChain` beans**, using the appropriate `authorizeHttpRequests(...)` and `requestMatchers(...)` DSL. This shift affects where rules, authentication, filters, and sometimes matcher selection are declared.

This lesson walks through a controlled migration rather than simple keyword replacement: cataloging legacy behavior, creating the new bean configuration, writing **HTTP regression tests** for `200`/`201`/`401`/`403` and CSRF, and reviewing multiple filter chains, method security, JWT/OAuth2, and WebFlux differences. Examples focus on **Spring MVC Servlet** using Spring Boot 3.x/Spring Security 6.x; consult the corresponding documentation when targeting newer Spring Security releases.

## 1. When to migrate and when not to convert mechanically?

| Situation | Action | Why |
| --- | --- | --- |
| Project still uses `WebSecurityConfigurerAdapter` and plans to move to Spring Security 6 | Migrate to `SecurityFilterChain` beans before or during the upgrade path | The adapter no longer exists in the target version |
| Servlet project already uses `@Bean SecurityFilterChain` | Do not add adapters or rewrite everything just because of an "upgrade" | Focus on reviewing API deltas and real behavior |
| Application has multiple adapter configs with `@Order` | Convert to **multiple** chain beans with explicit matchers and ordering | Avoid changing protected URL sets or shadowing chains |
| WebFlux application already using `SecurityWebFilterChain` | Use Reactive `ServerHttpSecurity` DSL; do not copy Servlet templates | The two stacks use different filters, contexts, and APIs |
| Tests only check controllers with mock services | Add at least one test layer with the **real filter chain** | Isolated controller tests do not prove policies remain enforced |

**Distinction:** switching to `SecurityFilterChain` beans is a configuration-model change, **not a reason to relax security**. Do not disable CSRF, permit all requests, or skip custom filters merely to make tests pass.

The Spring Security 6/Spring Boot 3 ecosystem also transitions many `javax.servlet.*` APIs to `jakarta.servlet.*`, and Spring Boot 3 establishes a Java 17 baseline. That is a broader framework migration scope; this lesson focuses on security configuration and HTTP protection tests, though real upgrades must also check Java, Servlet APIs, and compatible dependencies.

## 2. Capture the "security contract" before editing code

Suppose a report-management application has this policy:

- `GET /public/ping` is open to anonymous users.
- `GET /api/reports/{id}` is viewable only by `ROLE_VIEWER` or `ROLE_EDITOR`.
- `POST /api/reports` can be created only by `ROLE_EDITOR`, with valid CSRF when CSRF is enabled.
- All other requests are denied via `denyAll`.
- Unauthenticated users hitting a protected endpoint receive `401` via the HTTP Basic entry point.
- Authenticated users lacking the required role receive `403`.

Before upgrading, build an expectation table independent of the implementation:

| Request | Identity | CSRF | Expected outcome |
| --- | --- | --- | --- |
| `GET /public/ping` | Anonymous | Not needed | `200`, body `pong` |
| `GET /api/reports/42` | Anonymous | Not needed | `401` |
| `GET /api/reports/42` | `ROLE_GUEST` | Not needed | `403` |
| `GET /api/reports/42` | `ROLE_VIEWER` | Not needed | `200` |
| `POST /api/reports` | `ROLE_VIEWER` | Present | `403` |
| `POST /api/reports` | `ROLE_EDITOR` | Present | `201` |
| `POST /api/reports` | `ROLE_EDITOR` | Missing | `403` due to CSRF |
| `GET /api/reports/42` | Wrong Basic password | Not needed | `401` |

The **401**, **403**, **200**, and **201** rows are all critical. If you keep only a "log in and read a report" test, a new configuration could accidentally allow anonymous users while the suite remains green.

```mermaid
flowchart TD
    A["Record legacy HTTP contract"] --> B["Freeze regression tests"]
    B --> C["Migrate legacy config to beans"]
    C --> D["Run the same 200/201/401/403 matrix"]
    D --> E{"Any discrepancies?"}
    E -->|Yes| F["Inspect matchers/filters/CSRF/entry point"]
    F --> C
    E -->|No| G["Verify method security, multiple chains, tokens"]
```

Do not compute expected statuses using the current `SecurityFilterChain` logic itself as an oracle; if both the rule and the expectation break the same way, the test will miss it.

## 3. Legacy pattern: `WebSecurityConfigurerAdapter` and `antMatchers`

Conceptually compatible with **Spring Security 5.x**, for recognizing old configurations during migration. **Do not copy this snippet into a Spring Security 6 project:** the adapter class and legacy calls have been removed or changed.

```java
// Legacy Spring Security 5.x — reference only.
@Configuration
@EnableWebSecurity
class LegacyWebSecurity extends WebSecurityConfigurerAdapter {

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http.authorizeRequests()
                .antMatchers("/public/**").permitAll()
                .antMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAnyRole("VIEWER", "EDITOR")
                .antMatchers(HttpMethod.POST, "/api/reports")
                    .hasRole("EDITOR")
                .anyRequest().denyAll()
            .and()
                .httpBasic()
            .and()
                .formLogin().disable();
    }
}
```

What must be preserved during migration is **rule ordering** and the meaning of each route:

- Public rules appear before `anyRequest().denyAll()`.
- The GET matcher for reading reports does not grant access to POST or DELETE.
- `hasAnyRole("VIEWER", "EDITOR")` checks for `ROLE_VIEWER` or `ROLE_EDITOR` under the default role prefix.
- `httpBasic()` provides the authentication mechanism needed for real credential tests.
- `formLogin().disable()` keeps this API example from redirecting to a login form; an actual session/form-login app **must not blindly disable it** during migration.
- CSRF is not disabled; under default Servlet configuration, state-changing requests still require a valid token.

Beyond `configure(HttpSecurity)`, legacy projects may override `configure(AuthenticationManagerBuilder)`, `configure(WebSecurity)`, register custom filters, and enable method security. **Do not migrate one method and overlook the rest.**

## 4. Equivalent `SecurityFilterChain` bean pattern

Modern example for **Spring Boot 3.x / Spring Security 6.x** (Servlet):

```java
package example.migration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class MigratedSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .requestMatchers(
                        HttpMethod.GET, "/api/reports/**")
                    .hasAnyRole("VIEWER", "EDITOR")
                .requestMatchers(
                        HttpMethod.POST, "/api/reports")
                    .hasRole("EDITOR")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            // CSRF remains enabled by default in Servlet configuration.
            .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("viewer")
                .password("{noop}pw").roles("VIEWER").build(),
            User.withUsername("editor")
                .password("{noop}pw").roles("EDITOR").build(),
            User.withUsername("guest")
                .password("{noop}pw").roles("GUEST").build());
    }
}
```

`{noop}` is used solely to build **synthetic test credentials**, never as a production password policy. Real applications should use an appropriate `PasswordEncoder`, a real user store/provider, and a hash-upgrade process.

### Core changes

| Legacy | Bean configuration | What to verify |
| --- | --- | --- |
| `extends WebSecurityConfigurerAdapter` | `SecurityFilterChain` bean | Spring invokes the right chain on incoming requests |
| `configure(HttpSecurity)` | `securityFilterChain(HttpSecurity http)` returning `http.build()` | DSL is applied once within the intended scope |
| `authorizeRequests()` | `authorizeHttpRequests(...)` | No rules are lost in request authorization |
| `antMatchers("/path/**")` | Stack-appropriate `requestMatchers("/path/**")` | URIs/methods/servlet paths match accurately |
| `.and()` chaining | Lambda DSL `authorize -> authorize...` | Rule order and configurers remain intact |
| User setup inside adapter | `UserDetailsService` or `AuthenticationProvider` bean | Real authentication mechanism continues working |
| `configure(WebSecurity)` and `web.ignoring()` | Evaluate `WebSecurityCustomizer` or `permitAll` | Security headers and filters are not accidentally bypassed |
| Adapter with `@Order` | `SecurityFilterChain` bean with `@Order`, `securityMatcher` | Which chain handles which URLs does not change |

**`requestMatchers` is not just a string rename.** Which matcher is chosen and how paths are interpreted can depend on Web MVC's presence on the classpath, servlet paths, `RequestMatcher` types, and framework configuration. For special paths, encoded paths, multiple servlets, or complex legacy matchers, use explicit matchers and test with integrated requests.

## 5. Minimal controller to verify both allow and deny directions

These endpoints avoid database access so tests focus on security wiring; used in the tests in the next section:

```java
package example.migration;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    record Report(long id, String title) {}
    record NewReport(String title) {}

    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }

    @GetMapping("/api/reports/{id}")
    Report read(@PathVariable("id") long id) {
        return new Report(id, "draft");
    }

    @PostMapping("/api/reports")
    ResponseEntity<Report> create(
            @RequestBody NewReport request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new Report(100L, request.title()));
    }
}
```

The controller contains no `if (hasRole)`; the policy lives in `SecurityFilterChain`. Integration tests below will detect misconfigurations that let unauthorized requests reach the handler. If the real application also uses `@PreAuthorize`, tenant/owner checks, token converters, or repositories, keep tests connecting those layers as well.

## 6. Regression tests with `MockMvc` and real HTTP Basic

Here we create a small Spring Boot test application to run the **newly migrated security bean** alongside the real controller. `httpBasic(...)` from `spring-security-test` sends a Basic header; `BasicAuthenticationFilter` and the test `UserDetailsService` process real credentials inside the filter chain. Unlike `@WithMockUser`, this catches Basic filter/entry point regressions during config migration.

```java
package example.migration;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(classes = SecurityMigrationIT.TestApp.class)
@AutoConfigureMockMvc
class SecurityMigrationIT {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({MigratedSecurityConfig.class, ReportController.class})
    static class TestApp {}

    @Autowired
    MockMvc mvc;

    @Test
    void publicEndpoint_khongCanDangNhap() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"));
    }

    @Test
    void anonymous_khongDuocDocBaoCao() throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void guestDaDangNhapNhungThieuRole_tra403()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(httpBasic("guest", "pw")))
            .andExpect(status().isForbidden());
    }

    @Test
    void viewerDuocDocBaoCao() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(httpBasic("viewer", "pw")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.title").value("draft"));
    }

    @Test
    void viewerKhongDuocTaoBaoCao_duCoCsrf()
            throws Exception {
        mvc.perform(post("/api/reports")
                .with(httpBasic("viewer", "pw"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"new report\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void editorDuocTaoBaoCaoKhiCoCsrf()
            throws Exception {
        mvc.perform(post("/api/reports")
                .with(httpBasic("editor", "pw"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"new report\"}"))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").value(100))
            .andExpect(jsonPath("$.title").value("new report"));
    }

    @Test
    void editorThieuCsrf_tra403() throws Exception {
        mvc.perform(post("/api/reports")
                .with(httpBasic("editor", "pw"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"new report\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void matKhauSai_tra401() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(httpBasic("viewer", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }
}
```

These eight cases verify:

1. Public routes remain accessible (`200`).
2. Protected endpoints genuinely block anonymous requests (`401`).
3. Authenticated users lacking the required authority are rejected (`403`).
4. Permitted roles reach the right controller and receive the expected body (`200`).
5. POST is not loosened by an overly broad GET wildcard or bad `anyRequest` (`403`).
6. Users with the right role and valid CSRF create reports (`201`).
7. CSRF still protects write requests (`403`).
8. Basic authentication still rejects wrong passwords (`401`).

**Do not use `@AutoConfigureMockMvc(addFilters = false)` for this test** because it strips out the very security filters under test. With `@WebMvcTest`, which loads only a slice of the context, import the real security config to avoid accidentally testing a default chain or bypassing the production chain.

## 7. Preserving matcher order and the difference between `securityMatcher` / `requestMatchers`

In Spring Security Servlet, these represent two distinct selection levels:

```java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/reports/**")
            .hasRole("VIEWER")
        .anyRequest().denyAll());
```

- `securityMatcher("/api/**")` decides **whether the entire `SecurityFilterChain` applies to the request**.
- `requestMatchers(...)` inside `authorizeHttpRequests` determines **the authorization decision once the request enters the chain**.
- `anyRequest().denyAll()` only denies requests **that entered that chain**; it does not automatically protect URLs outside `securityMatcher`.

A dangerous migration bug is taking a matcher that only scoped part of a legacy adapter and placing it at the new bean level, leaving many endpoints unhandled by any security chain. Equally dangerous is placing `requestMatchers("/**").permitAll()` ahead of specific rules: subsequent rules may never be evaluated.

### Wrong example and fix

```java
// WRONG: Overly broad public rule shadows later rules.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/**").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN"));

// RIGHT for the example contract: specific rules first, explicit fallback.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().denyAll());
```

This snippet illustrates matcher ordering only, not a complete `SecurityFilterChain`. Tests must send requests to real URLs across matcher groups, including edge paths like `/api/reports/42`, `/api/reports-extra/42`, methods other than GET, and paths outside `/api/**`.

## 8. Multiple `SecurityFilterChain` beans: ordering, fallback, and dedicated filters

If legacy code had multiple adapters for admin/API/web, you typically need multiple chain beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/admin/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN"))
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

These two methods belong to a Spring-managed `@Configuration` class. `FilterChainProxy` uses **the first matching chain** for a request; it **does not** merge filters from different chains. Therefore:

| Request | Expected chain | Minimum checks |
| --- | --- | --- |
| `GET /admin/status` | `adminChain` | ADMIN succeeds; VIEWER `403`; anonymous `401` |
| `GET /public/ping` | `fallbackChain` | Anonymous allowed |
| `GET /api/reports/42` | `fallbackChain` | Anonymous blocked; login per fallback policy |
| `GET /not-matched` | `fallbackChain` | Does not accidentally fall outside all security chains |

A fallback chain **without `securityMatcher`** in this example protects requests not matched by the admin chain. Placing an overly broad matcher chain ahead of the admin chain prevents the admin chain from ever executing. During an upgrade, test at least one representative URL per chain, one out-of-scope URL, and one denied URL.

Attach custom `Filter`s to the specific chain they belong to via `addFilterBefore`/`addFilterAfter` at an appropriate anchor. Do not rely on `@Order` on a Servlet filter to decide its internal position inside `SecurityFilterChain`. Avoid registering the same filter twice (auto-registered by the servlet container and added via `HttpSecurity`).

## 9. UserDetailsService, AuthenticationManager, and PasswordEncoder after migration

Legacy code may have declared authentication via:

```java
// Legacy: illustrating where authentication used to be configured.
@Override
protected void configure(AuthenticationManagerBuilder auth)
        throws Exception {
    auth.inMemoryAuthentication()
        .withUser("viewer")
        .password("{noop}pw")
        .roles("VIEWER");
}
```

In the new bean model, a clean migration path is exposing `UserDetailsService` and `PasswordEncoder` as beans when appropriate for the authentication type:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Bean
PasswordEncoder passwordEncoder() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
}

@Bean
UserDetailsService userDetailsService(PasswordEncoder encoder) {
    return new InMemoryUserDetailsManager(
        User.withUsername("viewer")
            .password(encoder.encode("test-only-password"))
            .roles("VIEWER")
            .build());
}
```

In a test fixture using `{noop}` as in section 4, passwords are marked with an encoding ID solely for the example. In production, passwords must be hashed using a secure encoder and proper secret-management policies.

If legacy code used a custom `AuthenticationProvider` (LDAP, multi-factor, external user store), declare/register the corresponding provider—e.g., `http.authenticationProvider(provider)` on the target chain—and test both valid and invalid credentials. Do not replace it with in-memory users and claim the production authentication path was preserved.

Some systems require an `AuthenticationManager` bean because a custom service injects it directly. In that case, use `AuthenticationConfiguration#getAuthenticationManager()` or construct a dedicated manager by design. **Do not expose an `AuthenticationManager` bean just because the old adapter exposed one if the application does not use it**, and do not assume all chains share the same providers.

## 10. Distinguishing `web.ignoring()` from `permitAll()`

Legacy code often used:

```java
// Legacy; example for recognition during migration.
@Override
public void configure(WebSecurity web) {
    web.ignoring().antMatchers("/assets/**");
}
```

When a filter chain **completely ignores** a URL, the security filters applied by that chain do not run. This differs from `permitAll()`: requests still traverse the filter chain (if matched), and are simply **permitted at the authorization step**. Consequently, security headers, context setup, and request-logging filters can behave differently.

For static assets, consider configuring:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated());
```

If assets genuinely need to be ignored at the `WebSecurity` layer, use the version-appropriate `WebSecurityCustomizer`; do so only after evaluating required filters and security headers. Test at least one public asset URL and critical security headers per the application contract. **Do not swap a `permitAll` rule for `ignoring` merely because both return `200`.**

## 11. Method security and legacy non-HTTP configuration

In some legacy projects, permissions do not live solely in `HttpSecurity`, but also on services:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;

// Application-provided tenantGuard bean that checks real membership.
@PreAuthorize("hasRole('EDITOR') and "
        + "@tenantGuard.isMember(authentication.name, #tenantId)")
public void update(@P("tenantId") String tenantId) {
    // Update data when the caller has permission and belongs to the tenant.
}
```

In Spring Security 6, the usual configuration is `@EnableMethodSecurity` instead of legacy `@EnableGlobalMethodSecurity(prePostEnabled = true)` (verify against your exact version). Example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

**Critical detail:** the example relies on an application-declared `tenantGuard` bean and an `isMember(username, tenantId)` method. Do not assume `Authentication.details` always carries `tenantId`, since details types depend on the authentication mechanism. Method security relies on Spring AOP/proxies; an internal call within the same bean (`self-invocation`) can bypass the proxy. If you migrate `SecurityFilterChain` successfully yet forget to enable method security or call the service outside its proxy, HTTP route tests may still return `200` while tenant/owner restrictions vanish.

Keep an integration test exercising **controller → real service proxy → real repository/guard** for critical business rules, alongside HTTP matcher tests. If SpEL depends on parameter names, verify compiler parameter metadata or `@P("tenantId")`. Never assume having `@PreAuthorize` in source guarantees it is enforced.

## 12. CSRF, CORS, sessions, and OAuth2 must not accidentally "reset to defaults"

During migration, check every mechanism enabled/disabled in the old application:

| Mechanism | Migration risk | Behavior-preserving test |
| --- | --- | --- |
| CSRF | Disabled globally to "fix 403" or unintentionally re-enabled | POST with/without CSRF; form/session protection |
| CORS | Preflight returns 401/403 or disallowed origins are accepted | OPTIONS preflight and headers per CORS policy |
| Session | Stateless API accidentally creates sessions or web login loses sessions | Cookies, session creation, login/logout if used |
| Form login | API switches from 401 to 302/redirect, or login page breaks | Anonymous to protected route, login success/failure, redirect |
| HTTP Basic | Valid/invalid passwords no longer processed by filter | 200/401 with real HTTP Basic |
| JWT resource server | Decoder, claim converter, or issuer/audience altered | Real Bearer token: success/401/403 |
| OAuth2 Client / OIDC Login | Client registration, authorized client, callback, or UserInfo mapping changed | Mock IdP/token endpoint along the trust boundary |
| Custom filter | Filter positioned wrongly relative to authentication/authorization | Trace requests before/after filter, especially 401/403 cases |
| Security headers | Dropping `SecurityFilterChain` on a URL omits headers | Assert headers on responses within protected scope |

### OAuth2 Resource Server example

For a JWT-accepting API, the new chain bean often looks like:

```java
@Bean
SecurityFilterChain bearerSecurity(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/reports/**")
                .hasAuthority("SCOPE_reports.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(resourceServer ->
            resourceServer.jwt(Customizer.withDefaults()))
        .build();
}
```

This is an **illustrative configuration**, requiring a `JwtDecoder` and proper authorization server/issuer setup, plus a CSRF decision based on client type and credential storage. MockMvc's `jwt()` simulates a `JwtAuthenticationToken` to test scopes, **not signature/decoder verification**. To prove the Bearer path works after migration, send `Authorization: Bearer <signed-test-token>` and test the real test decoder, invalid tokens, and tokens missing scopes.

For session/form login, do not disable CSRF just because you moved to beans. For truly stateless APIs that receive tokens solely in headers and do not rely on cookies for authentication, CSRF may be handled differently; document the choice in the threat model and regression tests rather than thoughtlessly copying `csrf(AbstractHttpConfigurer::disable)`.

## 13. Reactive applications do not use the Servlet adapter pattern

Spring WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and `ReactiveSecurityContextHolder`. Do not convert Servlet `HttpSecurity`/`SecurityFilterChain` into beans expecting them to protect Reactive handlers.

WebFlux example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/reports/**").authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Testing with `WebTestClient`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();

client.get().uri("/api/reports/42")
        .exchange()
        .expectStatus().isUnauthorized();

client.mutateWith(mockUser("alice").roles("VIEWER"))
        .get().uri("/api/reports/42")
        .exchange()
        .expectStatus().isOk();
```

This test assumes `context` is a WebFlux application context containing a `/api/reports/42` handler and the corresponding `SecurityWebFilterChain`. `mockUser()` simulates a principal for authorization; it does not check Basic passwords. If the goal is verifying the real Reactive authentication mechanism, send Basic/Bearer headers via `WebTestClient` and configure an appropriate authentication manager/decoder.

## 14. An auditable upgrade workflow

An easy-to-follow roadmap for a pull request:

1. **Inventory old configuration:** adapter classes, `@Order` values, matchers, `HttpSecurity`, `WebSecurity`, authentication providers, password encoders, custom filters, method security, login/session, JWT/OAuth2.
2. **Capture current behavior with tests:** include anonymous, valid credentials/roles, insufficient permissions, wrong credentials, CSRF, and out-of-scope URLs. Distinguish contract expectations from old behaviors that were actually bugs.
3. **Migrate one chain intentionally at a time:** declare a `SecurityFilterChain` bean, choose `securityMatcher`, place authorization rules into `authorizeHttpRequests` in the exact order, and configure authentication and filters.
4. **Define the fallback:** with multiple chains, test endpoints not matching specific matchers so no URL goes unprotected.
5. **Migrate non-HTTP components:** `UserDetailsService`/`AuthenticationProvider`, method security, password encoders, CSRF/CORS, sessions, OIDC/JWT; avoid changing behavior simultaneously with structural refactoring unless necessary.
6. **Run the regression suite:** `MockMvc` on Servlet or `WebTestClient` on WebFlux; verify statuses, bodies, and side effects on write requests.
7. **Extend trust-boundary tests:** at least one real Bearer-token/login path against a test IdP/decoder when the application depends on it, not solely mock principals.
8. **Review diffs and deploy:** review permission changes against the table rather than just checking for a green build; monitor 401/403 rates post-deployment per operations runbooks.

An easily reviewable pull request separates **configuration refactoring** from **policy changes** into two clear items. If a policy must change, update the expectation table with business justification and the right reviewers—never accept a new test merely because "the new code returns that."

## 15. Migration mistakes that easily create vulnerabilities or false-green tests

**Simply replacing `antMatchers` with `requestMatchers` without testing real URIs.** Multi-servlet paths, context paths, trailing slashes, query strings, and HTTP methods can cause matchers to behave unexpectedly. Keep a representative URL suite, including non-matching cases.

**Setting `anyRequest().permitAll()` after seeing many 403s post-upgrade.** This can be a dangerous security change that exposes protected resources publicly. Do not weaken policy to dodge configuration issues.

**Using `@WithMockUser` as proof that HTTP Basic still works.** The annotation injects a synthetic authentication; it does not verify credentials. Use `httpBasic(...)` or real headers to exercise the filter.

**Confusing `securityMatcher` with `requestMatchers`.** Putting `securityMatcher("/api/**")` on a chain can leave requests outside `/api` unmatched by any chain. Use a fallback chain or appropriate matcher.

**Forgetting `@EnableMethodSecurity`.** Services still carry `@PreAuthorize`, yet the method security proxy never runs. Keep integration tests invoking the real service.

**Disabling CSRF just to make POST tests pass.** Separate insufficient-permission tests from missing-CSRF tests. With `MockMvc`, pass `csrf()` to verify role policies while CSRF remains active.

**Failing to restore the real authentication provider.** In-memory test users do not replace production LDAP/OIDC/custom providers. Before merging, inspect real beans and password-encoding mechanisms.

**Treating `ignoring` and `permitAll` as equivalent.** A `200` outcome may look identical, yet security filters and headers differ.

**Ignoring multiple chains and `@Order`.** A fallback chain placed first can shadow an admin chain. Test every chain, including deny conditions.

**Assuming `jwt()`/`opaqueToken()` tests the decoder.** Those post-processors simulate authentication. Real token tests require the decoder/introspector and matching credentials.

**Overlooking session state and custom filters.** A route switching from 401 to 302 or a filter running on only a subset of URLs alters behavior even when 200 happy paths stay green.

## 16. Post-migration verification matrix

| Area | Minimum cases | PASS indicator |
| --- | --- | --- |
| Public path | Anonymous GET public | `200` with expected content |
| Authentication | Anonymous, wrong password, right password | `401`, `401`, then valid request |
| Role/authority | Guest, viewer, editor | `403`/`200`/`201` per policy |
| HTTP method | GET and POST to reports | POST is not granted merely because GET is permitted |
| CSRF | Editor POST without/with token | `403` and `201` per contract |
| Multiple chains | Admin, API, fallback URLs | Right chain applies; no URL slips through |
| Method security | Wrong tenant/owner despite valid role | `403` or `404` per data policy |
| JWT/OAuth2 | Real valid/invalid/missing-scope tokens | `200`/`401`/`403` per test configuration |
| Custom filter | Allowed and blocked requests | Filter runs at the right position, not double-registered |
| State and side effects | Unauthorized write request | No records created or events emitted |

You do not need the full Cartesian product of roles × endpoints × methods at the integration layer if unit tests cover combinations thoroughly. Select cases **representing boundaries prone to shift during migration**, and add risk-based tests (special matchers, custom filters, multiple chains, OIDC callbacks).

## 17. Checklist before declaring the upgrade complete

- Every legacy `WebSecurityConfigurerAdapter` needing migration has been replaced with an appropriate `SecurityFilterChain` bean, or an exception is documented for the actual version.
- Old and new security contracts have been cross-checked rather than treating compilation success as proof that access controls held.
- `requestMatchers` ordering, HTTP methods, fallbacks, and `securityMatcher` scopes are preserved.
- Required `@Bean`/providers/authentication managers exist; no wrong password encoder or unintended user store was substituted.
- `@EnableMethodSecurity` and method proxies are verified for rules outside `HttpSecurity`.
- Custom filters, CSRF, CORS, form login, sessions, and security headers match the product threat model.
- Regression tests cover **200/201/401/403**, valid/invalid credentials, missing roles, valid roles, and missing CSRF where applicable.
- At least one test exercises the **real filter chain** (not just `@WithMockUser`) for each critical authentication mechanism.
- If the app uses JWT/OAuth2/OIDC, mock-identity tests are kept separate from signature/introspection/login-protocol tests.
- With multiple chains, URLs matching each matcher and a URL outside specific matchers have been tested.
- `@DirtiesContext` or arbitrary expected-status edits are not used to mask migration bugs; root causes are identified at the right layer.
- Servlet tests use `MockMvc` and `SecurityFilterChain`; Reactive tests use `WebTestClient` and `SecurityWebFilterChain`.

**Conclusion:** migrating from legacy configuration to `SecurityFilterChain` beans is an opportunity to clarify the security model with testable beans and rules, yet it is also a prime moment for severe regressions. A `spring-security-test` suite covering **allowed cases, missing identity, insufficient permissions, and CSRF rejections** ensures the upgrade preserves HTTP contracts and necessary protections rather than merely adapting syntax to a new framework version.
