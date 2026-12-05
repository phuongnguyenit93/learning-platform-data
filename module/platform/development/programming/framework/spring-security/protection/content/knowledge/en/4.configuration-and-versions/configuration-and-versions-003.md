# Bean-Based Configuration Instead of Legacy Adapter Inheritance

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Configuring HTTP and browser protection in Spring Security using explicit beans for **Servlet / Spring MVC** and **Reactive / WebFlux**: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, authentication, and authorization.  
> **Version context:** `WebSecurityConfigurerAdapter` was deprecated in Spring Security **5.7** and removed in **6.0**. Spring Security **7.x** requires the Lambda DSL in Java configuration. The modern examples in this lesson follow the configuration style recommended by current Spring Security documentation.

## 1. Why replace inheritance with bean-based configuration?

Many older Spring Security tutorials start with:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig extends WebSecurityConfigurerAdapter {

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        // URL protection policy, authentication, CSRF, headers...
    }

    @Override
    protected void configure(AuthenticationManagerBuilder auth)
            throws Exception {
        // User source and authentication method...
    }
}
```

This is a **historical code illustration**: `WebSecurityConfigurerAdapter` no longer exists in Spring Security 6/7. Copying the snippet above into a Spring Boot 3/4 project will usually fail to compile, or tempt developers into adding an old Spring Security version onto the classpath. That introduces compatibility and security maintenance risks.

The modern style organizes configuration into **beans with clear responsibilities**:

```text
ApplicationContext
    |
    +-- SecurityFilterChain bean             (Servlet)
    |      |
    |      +-- HttpSecurity / Lambda DSL
    |      +-- URL authorization, CSRF, CORS
    |      +-- headers, CSP, HSTS, session, login
    |
    +-- UserDetailsService bean              (Servlet, if using username/password)
    +-- PasswordEncoder bean                 (if password encoding/matching is needed)
    +-- AuthenticationProvider/Manager bean  (when custom authentication is needed)
    +-- CorsConfigurationSource bean         (CORS policy source)
    +-- WebSecurityCustomizer bean           (WebSecurity customization when truly needed)

Corresponding WebFlux application
    |
    +-- SecurityWebFilterChain bean          (Reactive)
    |      +-- ServerHttpSecurity / Lambda DSL
    +-- ReactiveUserDetailsService bean      (if using username/password)
    +-- PasswordEncoder bean
    +-- ReactiveAuthenticationManager bean   (if needed)
    +-- Reactive CorsConfigurationSource bean
```

These beans are managed by Spring via dependency injection, so you can configure, replace, test, and compose them according to specific needs. **Bean-based configuration does not automatically make a policy more secure**: you still must determine which requests are protected, who can access them, how sessions are retained, and whether CSRF/CORS/headers are properly applied.

### Learning outcomes

- Distinguish legacy extension points from their corresponding beans, avoiding removed APIs.
- Write a Servlet configuration with a clear `SecurityFilterChain`, authentication source, and CORS policy.
- Write a Reactive configuration with `SecurityWebFilterChain` and `ReactiveUserDetailsService`.
- Understand when `AuthenticationManager`, `AuthenticationProvider`, and `WebSecurityCustomizer` are needed versus when to let the framework configure defaults.
- Preserve CSRF, CORS, CSP/HSTS, HTTP firewall, and session protection during configuration migration.
- Detect issues caused by Spring Boot auto-configuration, multiple filter chains, matcher ordering, or duplicate configuration beans.

## 2. Migration matrix from legacy APIs to modern beans

| Legacy approach | Modern approach | Security notes |
| --- | --- | --- |
| `extends WebSecurityConfigurerAdapter` | Plain `@Configuration` class declaring `@Bean` methods | No base class left to override |
| `configure(HttpSecurity http)` | `@Bean SecurityFilterChain filterChain(HttpSecurity http)` + `http.build()` | Ensure all URLs needing protection have a matching chain |
| `configure(WebSecurity web)` | `@Bean WebSecurityCustomizer` if truly necessary | `web.ignoring()` bypasses the **entire** Spring Security filter chain |
| `configure(AuthenticationManagerBuilder auth)` with in-memory users | `@Bean UserDetailsService` / `InMemoryUserDetailsManager` | Never use plain-text passwords in production |
| `auth.jdbcAuthentication()` | `@Bean JdbcUserDetailsManager` or custom repository/provider | Control schema, password hashing, and account lifecycle |
| `auth.ldapAuthentication()` | Dedicated LDAP factory/provider/manager | Do not copy legacy LDAP configs without verifying API compatibility |
| `authenticationManagerBean()` from adapter | `@Bean AuthenticationManager` when exposing/customizing is needed | Avoid creating multiple authentication managers with unclear scope |
| `http.authorizeRequests().antMatchers(...)` | `http.authorizeHttpRequests(a -> a.requestMatchers(...))` | Review matchers carefully when upgrading versions |
| `http.formLogin().and().csrf()` | `http.formLogin(Customizer.withDefaults()).csrf(Customizer.withDefaults())` | Lambda DSL is required in Spring Security 7 |
| Reactive config with `ServerHttpSecurity` | `@Bean SecurityWebFilterChain` | Use WebFlux APIs, not Servlet `HttpSecurity` |

**Important:** some older articles show `WebSecurityCustomizer` with `antMatchers`; that is historical syntax. In Spring Security 6/7, prefer `requestMatchers` in authorization configuration and **`permitAll()` for public resources**. Do not mechanically retain `web.ignoring()` snippets from legacy tutorials.

## 3. Version milestones to remember

| Spring Security milestone | Impact on configuration |
| --- | --- |
| **5.4** | Introduced support for building filter chains via `@Bean SecurityFilterChain` |
| **5.7** | `WebSecurityConfigurerAdapter` marked deprecated; component-based configuration recommended |
| **6.0** | Adapter removed; replacement beans required plus Java/Jakarta updates when moving to Spring Boot 3 |
| **6.5** | Preparation line for 7; resolve deprecated APIs and migration warnings |
| **7.x** | Lambda DSL mandatory for Java configuration APIs; legacy `.and()` chains and zero-arg config methods must be replaced |

When upgrading a project from Spring Boot 2.7 → 3.x → 4.x, **choose the Boot line first** and use the Framework/Security versions managed by Boot. Do not work around the missing `WebSecurityConfigurerAdapter` by adding an older `spring-security-config` version to an app running a newer Boot/Framework. If you need newer HTTP protection features, upgrade the published compatible Boot/Framework/Security stack.

## 4. Legacy style: identifying mixed responsibilities in a single adapter

The following snippet follows the **legacy Spring Security 5.x style**—for reading/migration reference only, **not as a runnable pattern on 6/7**:

```java
// LEGACY ONLY: does not compile with Spring Security 6/7.
@Configuration
@EnableWebSecurity
class OldSecurityConfig extends WebSecurityConfigurerAdapter {

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http
            .authorizeRequests()
                .antMatchers("/public/**").permitAll()
                .antMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
                .and()
            .formLogin()
                .and()
            .csrf();
    }

    @Override
    protected void configure(AuthenticationManagerBuilder auth)
            throws Exception {
        auth.inMemoryAuthentication()
            .withUser("demo")
            .password("{noop}demo")
            .roles("USER");
    }
}
```

From this example, separate two responsibilities:

1. **Request policy:** URL scope, access rules, login/logout, CSRF/CORS/headers, sessions → `SecurityFilterChain` bean.
2. **Identity source:** user data, password encoding, and credential verification → `UserDetailsService` / `PasswordEncoder` or appropriate `AuthenticationProvider` / `AuthenticationManager` beans.

`{noop}` in the legacy snippet marks an unhashed password and is **unsafe for production**. During migration, upgrade password storage to current policy, such as `DelegatingPasswordEncoder` using a proper hashing algorithm. Migrating APIs is also an opportunity to re-verify HTTP assumptions rather than merely renaming classes.

## 5. Complete bean-based Servlet example

Suppose a Spring MVC application has these requirements:

- `GET /public/**` is accessible without logging in.
- `/admin/**` is restricted to the ADMIN role.
- All remaining endpoints require an authenticated user.
- A frontend at `https://app.example.com` calls the backend using cookies/sessions; CORS allowlist and CSRF protection for state-changing actions are needed.
- HTML pages use a CSP restricting resource origins, and the system runs over HTTPS.

The example below illustrates all the core beans. **The in-memory user source and hardcoded passwords are for lab use only**; replace them with a managed store and dedicated secrets in real environments.

### 5.1. `SecurityFilterChain` bean and HTTP policy

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ServletSecurityConfig {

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
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a plain **configuration class** rather than an adapter subclass. Spring injects `HttpSecurity` into the `@Bean` method, and the method returns a `SecurityFilterChain`. Lambdas wrap each policy group; `.and()` is not used.

Things to verify after migrating:

- `permitAll()` only relaxes the **authorization rule**; public resources still pass through the security filters to receive headers, CSRF handling (where applicable), and other protections.
- `formLogin(Customizer.withDefaults())` adds the form authentication flow. POST login requests require a CSRF token under the default policy.
- `cors(Customizer.withDefaults())` requires a valid CORS source or Spring MVC CORS integration; it does not generate an allowlist by itself.
- The CSP in the example only fits an app with same-origin assets; frontends with scripts, CDNs, or nonces must tailor the policy to actual requirements.
- Spring Security manages several default headers, including HSTS over HTTPS connections; **CSP is not automatically generated by default**.

### 5.2. `CorsConfigurationSource` bean for Servlet

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        config.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN")
        );
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
```

When using cookies across origins, the frontend must also send credentials properly and cookies must satisfy HTTPS/SameSite rules. Never configure wildcard `*` for `Access-Control-Allow-Origin` while enabling `allowCredentials(true)`.

With Spring MVC, if **no CORS source bean is declared**, `http.cors(Customizer.withDefaults())` can use MVC's CORS configuration. If there are **multiple** `CorsConfigurationSource` beans, Spring Security cannot always pick one automatically; configure per-chain `cors(cors -> cors.configurationSource(source))` when needed.

### 5.3. `UserDetailsService` and `PasswordEncoder` beans

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Configuration
class ServletIdentityConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder passwordEncoder) {
        // LAB ONLY: do not hardcode credentials in production.
        UserDetails user = User.withUsername("demo")
            .password(passwordEncoder.encode("change-me-in-lab"))
            .roles("USER")
            .build();

        UserDetails admin = User.withUsername("admin")
            .password(passwordEncoder.encode("change-admin-in-lab"))
            .roles("ADMIN")
            .build();

        return new InMemoryUserDetailsManager(user, admin);
    }
}
```

`InMemoryUserDetailsManager` is a `UserDetailsService` implementation that supplies users to the authentication provider configured by Spring Security when appropriate. `DelegatingPasswordEncoder` handles password verification according to algorithm prefixes such as `{bcrypt}...`. In real environments, the user store is usually a database, LDAP, an identity provider, or a dedicated service. Password hashes should be persisted durably rather than regenerated randomly on every startup if stable logins are required.

**Separating the user-source bean does not force you to manually create an `AuthenticationManager`.** For standard username/password use cases, Spring Security can assemble the needed authentication components from `UserDetailsService` and `PasswordEncoder`. Only expose a custom manager/provider when you have a specific control requirement.

## 6. When do you need an `AuthenticationManager` or `AuthenticationProvider` bean?

### 6.1. Separating responsibilities

| Component | What does it do? | Question it answers |
| --- | --- | --- |
| `UserDetailsService` | Looks up username, password hash, and authorities | Who is the user and what authorities do they hold? |
| `PasswordEncoder` | Hashes and verifies passwords | Does the supplied password match the stored hash? |
| `AuthenticationProvider` | Executes a specific authentication mechanism | Can this mechanism authenticate this token? |
| `AuthenticationManager` | Coordinates authentication, often across multiple providers | What is the final authentication result? |
| `SecurityFilterChain` | Processes HTTP per chain, invoking the right auth and authorization | Which policy governs this request? |

If you have a custom login endpoint that needs to call `AuthenticationManager.authenticate(...)` or you need custom provider wiring, you can declare the bean explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration
class ExplicitAuthenticationConfig {

    @Bean
    AuthenticationManager authenticationManager(
            UserDetailsService users,
            PasswordEncoder encoder) {

        DaoAuthenticationProvider provider =
            new DaoAuthenticationProvider(users);
        provider.setPasswordEncoder(encoder);

        return new ProviderManager(provider);
    }
}
```

**Only add this when you actually need a custom manager and have verified what uses it.** The `ProviderManager` above only knows about a username/password provider; if the app needs OAuth2, SAML, MFA, or multiple providers, you must design the manager hierarchy and ordering properly. An explicit manager bean can also alter Spring Boot's username/password auto-configuration, so observe dependencies and actual authentication flows.

When a manager is needed **specifically for a single chain**, the Servlet API supports configuring a local manager:

```java
// Inside @Bean SecurityFilterChain, with an appropriate AuthenticationManager:
http
    .authenticationManager(apiAuthenticationManager)
    .authorizeHttpRequests(authorize -> authorize
        .anyRequest().authenticated()
    )
    .httpBasic(Customizer.withDefaults());
```

`apiAuthenticationManager` in this snippet is an explicitly provided/selected instance. Do not assume every chain shares the same manager simply because they reside in the same `@Configuration` class.

### 6.2. Avoiding circular dependencies

A common migration pitfall is declaring an `AuthenticationManager` bean and then cyclically injecting it into provider or filter chain configuration beans. To prevent this:

1. Identify which bean **builds** the provider/manager and which beans only **consume** it.
2. Keep dependencies unidirectional: `UserDetailsService` + `PasswordEncoder` → provider → manager → chain/filter/client.
3. Do not mix multiple ways of obtaining global and local managers haphazardly.
4. For real authentication via OAuth2 Resource Server or OAuth2 Login, prefer Spring Security's dedicated mechanisms; do not force every case into `DaoAuthenticationProvider`.

## 7. Why is `WebSecurityCustomizer` not equivalent to `permitAll()`?

This is where **HTTP protection** layers are easily lost when migrating away from `configure(WebSecurity web)`.

**Legacy configuration:**

```java
// LEGACY ONLY: WebSecurityConfigurerAdapter and antMatchers are obsolete.
@Override
public void configure(WebSecurity web) {
    web.ignoring().antMatchers("/assets/**");
}
```

**Modern recommendation for public static assets:**

```java
@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/assets/**", "/public/**").permitAll()
        .anyRequest().authenticated()
    );
    return http.build();
}
```

| `permitAll()` | `web.ignoring()` |
| --- | --- |
| Request still passes through the Spring Security filter chain | Matching request **bypasses** the Spring Security filter chain |
| Can receive security headers, CORS, and other chain-level processing | Does not receive Spring Security headers or chain-level policies |
| Usually the right choice for public/static URLs | Only consider when complete exclusion is genuinely required |
| Authorization allows access | Spring Security does not participate in handling ignored requests |

If you have a genuine use case for customizing `WebSecurity` (for example, configuring the Servlet HTTP firewall), you can still register a `WebSecurityCustomizer`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Bean
StrictHttpFirewall strictHttpFirewall() {
    return new StrictHttpFirewall();
}

@Bean
WebSecurityCustomizer webSecurityCustomizer(
        StrictHttpFirewall firewall) {
    return web -> web.httpFirewall(firewall);
}
```

Both `@Bean` methods above must reside in a Servlet `@Configuration` class. **This example only illustrates the extension point**: Spring Security already provides a default firewall; do not recreate it unless you have custom requirements. If you need to relax a strict URL rule, assess the risk of request-matcher bypass before modifying `StrictHttpFirewall`.

### Never use `web.ignoring()` to "fix" 401/403 errors

A rejected request may be caused by authentication, authorization, CSRF, CORS, or security matchers. Putting `/api/**` into `web.ignoring()` strips Spring Security protection from the entire API group. Instead, find the root cause and adjust the specific policy, while keeping tests for unauthorized access.

## 8. Multiple `SecurityFilterChain` beans and evaluation order

An application may serve two HTTP mechanisms, such as an API using HTTP Basic and a website using form login. Bean-based configuration expresses each chain explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MultipleChains {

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
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());
        return http.build();
    }
}
```

**Key matcher takeaways:**

- `securityMatcher("/api/**")` decides **whether the API chain handles the request**.
- `requestMatchers("/api/public/**")` decides permissions **inside the API chain**.
- `anyRequest()` only covers requests that already matched the current chain.
- `@Order(1)` ensures the API chain is evaluated first; the fallback chain has no `securityMatcher`, so it covers all remaining requests.
- If **no chain matches**, Spring Security does not protect that request. This can become a major vulnerability when migrating from a single adapter to multiple beans.

A request only passes through the **first matching chain**, not sequentially through every `SecurityFilterChain` bean. Shared policies such as CSP/CORS must be explicitly ensured on each relevant chain. The example above focuses on routing split and does not yet declare chain-specific CORS/CSP; production configurations should add them per client model.

**Note on login/logout endpoints:** if a chain only matches `/api/**` yet configures default `formLogin` on that chain, `/login` may fall outside the chain's scope. Design a matching login URL or place form login in the fallback chain.

## 9. Reactive: `SecurityWebFilterChain` is the corresponding bean

WebFlux has used `ServerHttpSecurity` and `SecurityWebFilterChain` from the beginning; it **never had** Servlet's `WebSecurityConfigurerAdapter` to extend. Even so, developers often copy Servlet snippets and try to force them into Reactive.

Create a WebFlux application **separately** from the MVC application in section 5:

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
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
        http
            .authorizeExchange(exchange -> exchange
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

When configuring username/password users in Reactive, use `ReactiveUserDetailsService` instead of Servlet's `UserDetailsService`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;

@Configuration
class ReactiveIdentityConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers(
            PasswordEncoder encoder) {
        // LAB ONLY: replace store and credentials in production.
        UserDetails user = User.withUsername("reactive-user")
            .password(encoder.encode("change-me-in-lab"))
            .roles("USER")
            .build();
        return new MapReactiveUserDetailsService(user);
    }
}
```

The `ServletSecurityConfig`/`ServletIdentityConfig` and `ReactiveSecurityConfig`/`ReactiveIdentityConfig` classes belong to **two separate sample applications**. Do not register all of them inside a single Spring Boot context expecting every request to pass through both security stacks.

### 9.1. Reactive CORS must use the right package

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfig {
    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        config.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
```

Two packages share the same class name `UrlBasedCorsConfigurationSource`:

- Servlet: `org.springframework.web.cors.UrlBasedCorsConfigurationSource`.
- Reactive: `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`.

They are not interchangeable. CORS `OPTIONS` preflight requests typically lack cookies and must be handled before authentication checks. Beyond declaring the bean, test origins, methods, headers, and credentials with real requests.

### 9.2. Reactive authentication beans are separate components

In WebFlux, you work with `ReactiveAuthenticationManager`, `ReactiveUserDetailsService`, `ServerSecurityContextRepository`, and `WebSession`. Do not put Servlet's `AuthenticationManager` or `HttpSession` into a Reactive chain. You can configure a dedicated `ReactiveAuthenticationManager` for a custom API if needed, though basic username/password setups usually only need `ReactiveUserDetailsService` and `PasswordEncoder`.

If the app uses OAuth2 Resource Server or Client, the beans auto-configured by Spring Boot may change when those starters are added. Do not rely on the assumption that "Boot always generates a default user" in an application with custom bean-based security.

## 10. What does Spring Boot auto-configure when custom beans exist?

Spring Boot auto-configures security when the Security starter is on the classpath, but **developer-declared beans change the auto-configuration rules**.

### For Spring MVC / Servlet

- With no custom configuration, Boot provides default URL protection and a generated development account (subject to auto-configuration conditions).
- When a `SecurityFilterChain` bean is added, Boot **backs off from its default web security configuration**; matcher scope, authentication entry points, and access rules become your configuration's responsibility.
- Adding a `SecurityFilterChain` **does not automatically remove** the default `UserDetailsService` configuration.
- When a `UserDetailsService`, `AuthenticationProvider`, or `AuthenticationManager` bean is added, the default user-source auto-configuration typically backs off; OAuth2/SAML2 modules can also suppress creation of the default user.
- Spring Boot Actuator can be affected when overriding defaults. Never accidentally leave sensitive operational endpoints in `permitAll`.

### For Spring WebFlux / Reactive

- Boot provides `ReactiveWebSecurityAutoConfiguration` and `ReactiveUserDetailsServiceAutoConfiguration`.
- Access rules can be customized via a `SecurityWebFilterChain` bean; Reactive auto-configuration back-off logic has differences compared to Servlet.
- If a `ReactiveUserDetailsService` or `ReactiveAuthenticationManager` bean is present, the default Reactive user source backs off per Boot's conditions.
- Do not infer that declaring one `SecurityWebFilterChain` disables every default Reactive Security bean. Read the **condition evaluation report** and verify which chain actually runs.

**Common mistake:** after adding a `SecurityFilterChain` that only has `.securityMatcher("/api/**")`, URLs outside `/api/**` are no longer protected by a fallback chain. Declare an explicit fallback chain rather than assuming Boot will auto-generate a default chain to fill the gap.

## 11. Bringing HTTP protection layers into bean-based configuration

Dropping the adapter does not mean dropping protection features. In principle, policies must be preserved across **all relevant chains**.

### 11.1. CSRF: do not drop it when switching to beans

CSRF helps prevent malicious websites from causing a browser to send state-changing requests using credentials/cookies the browser attaches automatically. With sessions/form login, Spring Security normally **enables CSRF by default**.

**Servlet:** 

```java
http.csrf(Customizer.withDefaults());

// Only a justified exception: a webhook using an independent signature,
// not relying on browser cookies/sessions.
http.csrf(csrf -> csrf.ignoringRequestMatchers("/webhook/signed"));
```

The second snippet illustrates **an alternative configuration choice** to the first line; you do not put both calls back to back in the same config. Webhook exclusions still require verifying signatures, timestamps, and replay protection; CSRF exclusion is not authentication.

**Reactive:** `ServerHttpSecurity.csrf(Customizer.withDefaults())` serves the corresponding role using Reactive's CSRF repository and `WebSession`. Token handling for SPAs should follow WebFlux patterns rather than copying Servlet's `HttpSessionCsrfTokenRepository`.

**Only consider disabling CSRF across an entire chain** when the authentication architecture and threat model show no browser-auto-sent credentials exist. For example, a pure Bearer API where clients explicitly attach the `Authorization` header may not need CSRF; a REST API using cookies still faces risk.

### 11.2. CORS: configuring the policy source separately from the filter chain

The `CorsConfigurationSource` bean is a clear example of component-based configuration:

- The CORS source bean holds allowed origins/methods/headers/credentials.
- `SecurityFilterChain` or `SecurityWebFilterChain` integrates CORS processing into the request pipeline.
- HTTP tests verify valid preflights receive proper headers and unknown origins are denied.

**CORS does not replace CSRF or authorization**. Browsers may still send certain cross-origin requests even if they block JavaScript from reading the response; therefore, the server must still enforce user identity, permissions, and CSRF where needed.

### 11.3. Security headers, CSP, HSTS, and reverse proxies

A filter chain bean can configure CSP explicitly:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        )
    )
);
```

The `Content-Security-Policy` header **has no universal default** applied by Spring Security. Other default headers may be added by Spring Security, yet you still must verify requests pass through the **right chain**. Resources excluded via `web.ignoring()` will not receive headers written by the Spring Security chain.

HSTS (`Strict-Transport-Security`) is used over **HTTPS**; when TLS terminates at a reverse proxy, check how Spring detects the forwarded scheme and inspect responses observed from the public client side. Setting `includeSubDomains` or `preload` has broad impact; only choose them once all related domains properly serve HTTPS.

### 11.4. HTTP firewall is distinct from authorization beans

In Servlet apps, `StrictHttpFirewall` inspects requests with abnormal paths/encodings before authorization matchers run. `WebSecurityCustomizer` can customize WebSecurity/HTTP firewall, but it is not where you write authorization rules for `/admin/**`. Never loosen the firewall just to make requests with strange delimiters or unusual URL encodings "go through".

Reactive uses `ServerWebExchange` processing infrastructure different from Servlet. A Servlet `StrictHttpFirewall` bean does not protect WebFlux. Testing abnormal URL payloads must use the right stack and the real proxy/container path.

### 11.5. Session and logout require their own policy

In Servlet apps, an application can configure:

```java
import org.springframework.security.config.http.SessionCreationPolicy;

// Example for an API chain that genuinely does not use sessions/cookies for auth:
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
);
```

`STATELESS` governs how Spring Security uses `HttpSession` to store/read the security context; it does not make the whole application stateless if other code still creates sessions. If using form login/cookies, setting `STATELESS` unconditionally can prevent logins from persisting or alter logout behavior unexpectedly.

In WebFlux, work with `WebSession` and `ServerSecurityContextRepository` instead of Servlet APIs. After migrating to bean-based config, test session fixation, cookie flags (`Secure`, `HttpOnly`, `SameSite`), timeouts, logout, and context clearing according to the application's real flows.

## 12. Post-migration testing: preserve behavior, not just syntax

At minimum, verify these paths:

| Scenario | Expected Servlet/WebFlux behavior | Suggested clue on failure |
| --- | --- | --- |
| GET `/public/info` unauthenticated | Public endpoint responds normally | URL blocked by chain or rule |
| GET `/account` unauthenticated | 401 or login redirect | 200 with data → possible chain bypass |
| GET `/admin/report` as USER | 403 | 200 → wrong rule/chain/role prefix |
| POST with cookie/session without CSRF token | 403 after authentication | 200 → check CSRF and matchers |
| POST with valid CSRF token | Passes CSRF check, governed by authorization | Still 403 → check session/token/role |
| Preflight from allowed origin | Returns expected CORS headers | 401/403 due to CORS running after auth or wrong bean |
| Preflight from unknown origin | Does not grant origin access | Allowlist configured too broadly |
| GET HTML over HTTPS | CSP/HSTS match policy | Different chain, headers disabled, wrong proxy scheme |
| URL with unusual characters | Does not bypass firewall/authorization | Matcher bypassed or flawed firewall customization |
| Login → logout → next request | Session/context properly invalidated | Session repository/manager changed after migration |

### 12.1. Servlet: testing the `SecurityFilterChain` bean with `MockMvc`

Example assuming `MockMvc` has Spring Security integrated and the app has a `POST /orders` endpoint returning 200 for an authorized user:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void servletPostRequiresCsrf() throws Exception {
    mvc.perform(post("/orders").with(user("alice")))
       .andExpect(status().isForbidden());

    mvc.perform(post("/orders").with(user("alice")).with(csrf()))
       .andExpect(status().isOk());
}
```

In this snippet, `mvc` is a `MockMvc` instance injected/configured by the test framework, and the `/orders` controller must exist. Use `with(csrf().useInvalidToken())` to confirm an invalid token is still blocked. If the endpoint returns 201/204, adjust the expectation accordingly.

**Ensure tests run the real filter chain**: configure `@AutoConfigureMockMvc` or apply `springSecurity()` when building `MockMvc` manually; tests that invoke controllers without running security filters produce false confidence.

### 12.2. Reactive: testing with `WebTestClient`

With `WebTestClient` bound to the `ApplicationContext` and configured with `springSecurity()`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactivePostRequiresCsrf() {
    client.mutateWith(mockUser("alice"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

The test snippet assumes `client` was built properly for WebFlux and a valid endpoint exists. `mockUser()` only mocks the user in bind-to-context tests; tests calling a remote server need a real authentication flow.

### 12.3. Checking CORS and headers outside the test framework

```bash
curl -i -X OPTIONS "https://api.example.com/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"

curl -i "https://app.example.com/" 
```

In the first response, check `Access-Control-Allow-Origin`, allowed methods/headers, and `Access-Control-Allow-Credentials` if cross-origin cookies are genuinely used. Re-send the preflight from a disallowed origin and verify no CORS permission is granted. In the second HTTPS response, check CSP and HSTS **along the public path through the proxy**.

## 13. Common pitfalls when moving from adapter to beans

### Issue A — `WebSecurityConfigurerAdapter` cannot be found

**Symptom:** IDE reports cannot resolve symbol or build fails after upgrading to Spring Security 6/7.

**Cause:** still extending the removed API.

**Fix:** remove `extends WebSecurityConfigurerAdapter`, convert `configure(HttpSecurity)` into a `SecurityFilterChain` bean, and extract user/manager configuration into corresponding beans. Do not downgrade a single Security module to 5.x in a project using Framework 6/7.

### Issue B — New `SecurityFilterChain` exists, yet admin pages are unprotected

**Symptom:** `/admin/**` returns data without authorization.

**Cause:** overly narrow `securityMatcher`, wrong `@Order`, a preceding chain with a broad `permitAll`, or no fallback chain.

**Fix:** verify which chain is selected and inspect its internal matchers, add integration tests for sensitive URLs, and provide an appropriate fallback chain.

### Issue C — Adding an `AuthenticationManager` bean breaks OAuth2/SAML2 login

**Symptom:** existing authentication flows stop working after adding username/password config.

**Cause:** the custom manager only includes `DaoAuthenticationProvider` or alters auto-configuration conditions.

**Fix:** separate authentication mechanisms per chain; use dedicated OAuth2/SAML2 configuration; only create a custom manager when specifically required and test each flow.

### Issue D — Public resources lose CSP/HSTS after migration

**Symptom:** `/assets/**` no longer receives security headers.

**Cause:** public URLs were moved from `permitAll()` to `web.ignoring()`, or routes fell outside every chain.

**Fix:** use `permitAll()` when you want resources to be accessible while still passing through filters/headers; ensure a chain covers the requests.

### Issue E — POST returns 403 even though the user is logged in

**Symptom:** GET succeeds; POST is rejected.

**Possible causes:** missing/invalid CSRF token, session/cookie dropped by proxy, or insufficient user permissions.

**Fix:** inspect CSRF exceptions, test with a valid token, and review cookies and authorization policies. Never disable CSRF globally just to get a 200 response.

### Issue F — CORS preflight returns 401

**Symptom:** browser stops before sending the actual POST request.

**Cause:** missing CORS source, wrong Servlet/Reactive package, ambiguous multiple sources, or proxy blocking OPTIONS.

**Fix:** inspect the CORS bean and preflight along the real request path; verify the origin/method/header allowlist and CORS ordering relative to authentication.

### Issue G — Duplicate auth beans or circular dependencies

**Symptom:** container fails to start with ambiguous bean, circular dependency, or bean definition conflict errors.

**Cause:** copying old config into multiple `@Configuration` classes, defining multiple unqualified `AuthenticationManager`, `PasswordEncoder`, or `CorsConfigurationSource` beans.

**Fix:** clarify which stack, policy, and chain each bean belongs to; centralize shared logic, use qualifiers/per-chain config when needed, and avoid declaring both Servlet and Reactive configs in one app unless explicitly designed.

## 14. Roadmap for migrating an application with legacy adapter configuration

1. **Lock target versions:** verify the resolved Spring Boot, Spring Framework, Spring Security, and Java versions. Update compatible build tools/plugins.
2. **Read the entire legacy adapter:** catalog everything inside `configure(HttpSecurity)`, `configure(WebSecurity)`, `configure(AuthenticationManagerBuilder)`, related beans, custom filters, and security exceptions.
3. **Extract authentication configuration:** create `UserDetailsService`/`PasswordEncoder` or appropriate providers/managers. Check migration notes for OAuth2/LDAP/SAML/JDBC if used.
4. **Create filter chain beans:** move URL authorization, login/logout, CSRF, CORS, headers, sessions, and custom filters to the Lambda DSL. Preserve verified matcher ordering.
5. **Address `web.ignoring()`:** move public resources to `permitAll()` where feasible; only keep ignores for clear security and operational reasons.
6. **Add a fallback chain when using multiple chains:** verify `@Order` and `securityMatcher` scope so no route escapes protection.
7. **Check Spring Boot impact:** inspect which auto-configured beans changed, whether default users still exist, and how Actuator and sensitive endpoints are protected.
8. **Run real HTTP tests:** anonymous/authorized access, missing/valid CSRF tokens, allowed/disallowed CORS origins, CSP/HSTS, firewall, session/logout, and reverse proxy.
9. **Clean up obsolete code:** remove the legacy adapter and old configuration once equivalent behavior is confirmed; do not keep conflicting mechanisms side by side.

## 15. Practice exercises

### Exercise 1 — Migrating legacy user configuration

Given a Spring Security 5.x adapter declaring `inMemoryAuthentication()` with user `demo` and `.authorizeRequests().antMatchers("/public/**").permitAll()`, write two beans—`SecurityFilterChain` and `UserDetailsService` (with `PasswordEncoder`)—preserving access rules and keeping default CSRF enabled.

**Criteria:** no `WebSecurityConfigurerAdapter`; user/password must go through an encoder; public GETs are allowed, while session-authenticated POSTs without a CSRF token are rejected.

### Exercise 2 — Detecting a chain bypass

A system has a single bean:

```java
@Bean
SecurityFilterChain apiOnly(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults());
    return http.build();
}
```

Explain why `GET /admin/report` may be left unprotected by Spring Security. Add a fallback bean requiring ADMIN for `/admin/**` and authentication for other routes. Add a test confirming unauthorized users receive 403.

### Exercise 3 — Comparing Servlet and Reactive

Build two independent applications with `/public/**` open and `/admin/**` requiring ADMIN. The first uses `SecurityFilterChain`/`UserDetailsService`; the second uses `SecurityWebFilterChain`/`MapReactiveUserDetailsService`. Configure CSP and a CORS allowlist for the same origin; test with `MockMvc` and `WebTestClient`.

### Exercise 4 — Investigating a security regression

After removing the old adapter, a team moved `/assets/**` into `web.ignoring()`. Testers noticed asset responses lacked security headers written by Spring Security. Explain why, choose between `permitAll()` or a controlled exception, and add response header tests.

## 16. Pre-completion migration checklist

- [ ] No `WebSecurityConfigurerAdapter` or legacy `antMatchers`/`.and()` syntax remains in configurations targeting Security 6/7.
- [ ] Each stack uses the right bean type: Servlet `SecurityFilterChain`, Reactive `SecurityWebFilterChain`.
- [ ] Identity sources, encoders, providers/managers are declared intentionally without conflicting with Spring Boot.
- [ ] `securityMatcher` scope, authorization rules, and `@Order` are tested; non-matching URLs are accounted for.
- [ ] Static/public URLs are permitted per policy while retaining necessary security headers.
- [ ] CSRF remains active for browser flows with automatic credentials; every exception has a concrete justification.
- [ ] CORS source uses the right package and both valid and invalid preflights are tested.
- [ ] CSP/HSTS/security headers are verified on HTTPS responses through the proxy.
- [ ] HTTP firewall is not loosened to bypass errors without evaluating request encoding/matchers.
- [ ] Login/logout, sessions/cookies, timeouts, and Actuator endpoints have regression tests.
- [ ] Dependency graph is verified; no older Spring Security modules are mixed into the newer generation.

## Official references

1. [Spring Security without the WebSecurityConfigurerAdapter](https://spring.io/blog/2022/02/21/spring-security-without-the-websecurityconfigureradapter) — official post introducing beans replacing the adapter, `WebSecurityCustomizer`, `UserDetailsService`, and `AuthenticationManager`.
2. [Spring Security Servlet Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html) — `SecurityFilterChain`, multiple chains, matchers, and login/logout endpoints.
3. [Spring Security Servlet Username/Password Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/index.html) — `UserDetailsService`, `PasswordEncoder`, `DaoAuthenticationProvider`, and `ProviderManager`.
4. [Spring Security WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`, `SecurityWebFilterChain`, and Reactive security configuration.
5. [Spring Boot Security Reference](https://docs.spring.io/spring-boot/reference/web/spring-security.html) and [Spring Boot Security How-to](https://docs.spring.io/spring-boot/how-to/security.html) — default behavior, back-off conditions, and customizing security beans.
6. [Spring Security Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — CORS sources and preflight handling.
7. [Spring Security Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html), [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html), and [Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — practical effects of the protection layers.
8. [Spring Security 7 Migration Guide](https://docs.spring.io/spring-security/reference/migration/) — reviewing API changes, Lambda DSL, and compatibility requirements.

**Self-assessment questions:** Why can replacing `configure(WebSecurity)` with `web.ignoring()` cause public endpoints to lose CSP/HSTS? When is declaring an `AuthenticationManager` necessary? Why is a single `SecurityFilterChain` matching `/api/**` insufficient to protect the whole application? In WebFlux, which bean plays the role equivalent to Servlet's `SecurityFilterChain`?
