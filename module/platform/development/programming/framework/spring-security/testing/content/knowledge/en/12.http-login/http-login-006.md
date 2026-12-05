# Testing Locked, Expired, or Disabled Accounts

A system can receive a valid username and password yet still must deny access: the account was locked by an administrator, the user account has expired, the password needs to be changed, or the account was disabled. In Spring Security, these are **authentication failures**, distinct from the case where a user is already logged in but **lacks sufficient permissions (authorization)**.

This lesson uses `spring-security-test` to verify actual HTTP behavior across two models: **Servlet with MockMvc** and **Reactive with WebTestClient**. The goal is to verify whether requests actually pass through the security filter and authentication mechanism; while recognizing when `@WithMockUser`, `mockUser()`, or mocked JWT/OAuth2 are only appropriate for testing authorization.

## 1. Four Account States in `UserDetails`

For username/password authentication based on `UserDetailsService` and `DaoAuthenticationProvider`, Spring Security evaluates four conditions:

| Method in `UserDetails` | Meaning When Returning `false` | Typical Authentication Exception |
| --- | --- | --- |
| `isAccountNonLocked()` | The account is **locked**; e.g., locked due to repeated invalid attempts or an administrator decision | `LockedException` |
| `isEnabled()` | The account is **disabled**; e.g., not yet activated or service has been deactivated | `DisabledException` |
| `isAccountNonExpired()` | **Account expired**; the validity period of the account itself has ended | `AccountExpiredException` |
| `isCredentialsNonExpired()` | **Credentials expired**; typically the password must be changed | `CredentialsExpiredException` |

The method names use negated phrasing: `isAccountNonLocked() == true` means the account is *not locked*. Therefore, when using the `User` builder in examples, `accountLocked(true)` creates an instance with `isAccountNonLocked() == false`.

In the standard `DaoAuthenticationProvider` flow, the *pre-authentication* check inspects locked, disabled, and account-expired status before matching the password; after the password is verified, the *post-authentication* check inspects credential expiration. If an account violates multiple conditions at once, the first exception in check order can mask the remaining conditions. Therefore, create **one independent failure state per test case**.

A locked account is not the same as a disabled account. The two states can be managed and reopened under different business workflows. Similarly, **account expiration** is not the same as **password expiration**.

## 2. Expectations at the HTTP Layer: Distinguishing 401, 403, and Redirects

The HTTP outcome depends on the authentication style and the configured `AuthenticationEntryPoint` / `AccessDeniedHandler`:

| Scenario | Typical HTTP Basic or REST API | Default Form Login | Explanation |
| --- | --- | --- | --- |
| Valid account, authorized | `200 OK` | Login succeeds then redirects | Authenticated and authorized |
| Locked, disabled, or expired account | `401 Unauthorized` | Redirects to `/login?error` | No valid login session created |
| Wrong password or missing credentials | Typically `401` | Login fails or redirects to login page | Authentication did not succeed |
| Authenticated but missing required role | `403 Forbidden` | Typically `403` | Authentication succeeded, authorization failed |
| State-changing request missing CSRF token when CSRF enabled | May be `403` | May be `403` | CSRF filter rejected request, does not prove account is locked |

With endpoints serving both browsers and APIs in the same application, `Accept: text/html` may lead to a login redirect, while API requests typically receive `401`. Do not assert that every application uses the exact same status code: the project's entry point configuration, error handlers, and authentication mechanism determine the final behavior.

`spring-security-test` helps write meaningful tests at two levels:

1. **Real authentication tests:** send username/password via HTTP Basic or form login so `AuthenticationManager` and `UserDetailsService` are exercised.
2. **Authorization tests:** pre-populate a mocked `Authentication` using `@WithMockUser` or `mockUser()` and verify whether endpoints allow or block access.

These two levels complement each other but do not replace each other.

## 3. Servlet Example: Setting Up Accounts and Endpoints

In a Spring Boot application using Spring MVC, test dependencies are required:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

The configuration example below uses `{noop}` purely for illustration in a test environment. Real applications must use a proper password encoder, such as BCrypt, and store account status in a trusted data source.

~~~java
@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/admin").hasRole("ADMIN")
                .requestMatchers("/profile").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    UserDetailsService userDetailsService() {
        return new InMemoryUserDetailsManager(
            User.withUsername("active")
                .password("{noop}secret").roles("USER").build(),
            User.withUsername("locked")
                .password("{noop}secret").roles("USER")
                .accountLocked(true).build(),
            User.withUsername("disabled")
                .password("{noop}secret").roles("USER")
                .disabled(true).build(),
            User.withUsername("expired")
                .password("{noop}secret").roles("USER")
                .accountExpired(true).build(),
            User.withUsername("credentialsExpired")
                .password("{noop}secret").roles("USER")
                .credentialsExpired(true).build()
        );
    }
}

@RestController
class ProfileController {

    @GetMapping("/profile")
    String profile(Authentication authentication) {
        return "Hello " + authentication.getName();
    }

    @GetMapping("/admin")
    String admin() {
        return "ADMIN";
    }
}
~~~

These classes use the corresponding imports from `org.springframework.security.*`, `org.springframework.context.annotation.*`, and `org.springframework.web.bind.annotation.*`. In a real application, include `ServletSecurityConfig` and `ProfileController` in component scanning before running tests.

Endpoint `/profile` requires login. Endpoint `/admin` requires authority `ROLE_ADMIN`. Every test account has `ROLE_USER`, allowing us to distinguish **authentication rejected** from **authenticated but lacking permission**.

## 4. MockMvc: Checking Status Through the Real Authentication Filter

`@SpringBootTest` combined with `@AutoConfigureMockMvc` loads the application and wires the Spring Security filter chain. `httpBasic(username, password)` creates the `Authorization: Basic ...` header so the authentication filter processes the request.

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AccountStatusMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void activeAccountCanAccessProfile() throws Exception {
        mvc.perform(get("/profile")
                .with(httpBasic("active", "secret"))
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().string("Hello active"))
            .andExpect(authenticated().withUsername("active"));
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "locked", "disabled", "expired", "credentialsExpired"
    })
    void nonActiveAccountCannotAuthenticate(String username) throws Exception {
        mvc.perform(get("/profile")
                .with(httpBasic(username, "secret"))
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isUnauthorized())
            .andExpect(unauthenticated());
    }

    @Test
    void lockedAccountCannotLogInWithForm() throws Exception {
        mvc.perform(formLogin()
                .user("locked")
                .password("secret"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"))
            .andExpect(unauthenticated());
    }

    @Test
    void authenticatedUserWithoutAdminRoleIsForbidden() throws Exception {
        mvc.perform(get("/admin")
                .with(httpBasic("active", "secret"))
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "locked", roles = "USER")
    void mockUserBypassesRealAccountStatusChecks() throws Exception {
        mvc.perform(get("/profile"))
            .andExpect(status().isOk())
            .andExpect(authenticated().withUsername("locked"));
    }
}
~~~

In the `nonActiveAccountCannotAuthenticate` test, all four accounts use the **correct password** yet are still rejected. Combined with the configured `UserDetails` data, this is HTTP evidence that authentication fails due to account status. The `activeAccountCanAccessProfile` test serves as a positive control, catching misconfigurations that reject all accounts.

The `lockedAccountCannotLogInWithForm` case uses `formLogin()` from `spring-security-test`, which builds a form login request matching the default configuration. If the application changes `loginProcessingUrl`, username/password parameters, or the failure URL, adjust the request builder and expectations to match the actual configuration.

**A very common pitfall:** `@WithMockUser(username = "locked")` puts an already authenticated user into the test's `SecurityContext`. It does not ask `UserDetailsService` whether username `locked` is locked and does not run `DaoAuthenticationProvider`'s status checks. Therefore, the last test **intentionally returns `200`**. This is a way to test authorization, not a way to prove that a locked account can still log in.

Similarly, MockMvc's `user("locked")` or `@WithUserDetails("locked")` sets up a security context for testing; `@WithUserDetails` specifically reads `UserDetailsService`, yet does not turn that operation into a login through `AuthenticationManager`.

## 5. To Assert the Exact Exception Type, Test at the Authentication Layer

An HTTP `401` status does not reveal whether the cause was `LockedException`, `DisabledException`, or a wrong password, since applications often intentionally return a generic error message to avoid leaking account status. If business requirements demand distinguishing each internal cause, you can test `DaoAuthenticationProvider` directly:

~~~java
@Test
void providerRejectsLockedAccount() {
    UserDetailsService users = username ->
        User.withUsername("locked")
            .password("{noop}secret")
            .roles("USER")
            .accountLocked(true)
            .build();

    DaoAuthenticationProvider provider = new DaoAuthenticationProvider(users);
    provider.setPasswordEncoder(
        PasswordEncoderFactories.createDelegatingPasswordEncoder());

    assertThatThrownBy(() -> provider.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                "locked", "secret")))
        .isInstanceOf(LockedException.class);
}
~~~

This example uses AssertJ's `assertThatThrownBy` and the corresponding classes in `org.springframework.security.authentication.*`, `org.springframework.security.core.userdetails.*`, and `org.springframework.security.crypto.factory.*`. Similar tests can be written for `DisabledException`, `AccountExpiredException`, and `CredentialsExpiredException`.

Provider tests pinpoint the exact cause at the authentication layer; MockMvc tests prove the behavior the client receives after the request traverses the filter chain. The two test types answer two different questions.

## 6. Reactive: HTTP Basic Authentication with WebTestClient

In Spring WebFlux, the security filter chain is `SecurityWebFilterChain` and the account source can be `MapReactiveUserDetailsService`. The following example uses a **separate Reactive application** with a `/profile` endpoint, without configuring a Servlet chain in the same test.

~~~java
@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/profile").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("active")
                .password("{noop}secret").roles("USER").build(),
            User.withUsername("locked")
                .password("{noop}secret").roles("USER")
                .accountLocked(true).build(),
            User.withUsername("disabled")
                .password("{noop}secret").roles("USER")
                .disabled(true).build(),
            User.withUsername("expired")
                .password("{noop}secret").roles("USER")
                .accountExpired(true).build(),
            User.withUsername("credentialsExpired")
                .password("{noop}secret").roles("USER")
                .credentialsExpired(true).build()
        );
    }
}

@RestController
class ReactiveProfileController {

    @GetMapping("/profile")
    Mono<String> profile(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }
}
~~~

`Mono` is from Reactor, `Principal` is from `java.security`; reactive security classes are from `org.springframework.security.config.web.server.*`, `org.springframework.security.web.server.*`, and `org.springframework.security.core.userdetails.*`.

You can use `WebTestClient` to send real HTTP requests to the running WebFlux application in a Spring Boot test:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class AccountStatusWebFluxTest {

    @Autowired
    WebTestClient client;

    @Test
    void activeUserCanAccessProfile() {
        client.get()
            .uri("/profile")
            .headers(headers -> headers.setBasicAuth("active", "secret"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("active");
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "locked", "disabled", "expired", "credentialsExpired"
    })
    void nonActiveUserIsRejected(String username) {
        client.get()
            .uri("/profile")
            .headers(headers -> headers.setBasicAuth(username, "secret"))
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

This test class requires JUnit Jupiter imports, `@SpringBootTest`, `@AutoConfigureWebTestClient`, `@Autowired`, and `org.springframework.test.web.reactive.server.WebTestClient`. A WebFlux application needs the matching WebFlux, Security, and Security Test dependencies. When using a real server (`RANDOM_PORT`), the Basic header is sent over HTTP and the Reactive authentication mechanism processes it.

`mockUser()` and `mockAuthentication()` from `SecurityMockServerConfigurers` are used when `WebTestClient` is bound to an application or mocked controller with `springSecurity()` applied. They create an identity in the test, much like `@WithMockUser` on Servlet, and therefore **do not verify** whether an account in `MapReactiveUserDetailsService` is locked. When the goal is to test account locking, use a real authentication path like the Basic example above.

## 7. JWT, OAuth2, and OIDC: Account Status Is Not Inferred from Mocked Tokens

Spring Security Test provides tools such as `jwt()`, `oauth2Login()`, and `oidcLogin()`. They are useful for testing requests with a desired identity, claims, or authorities. However:

- `jwt()` in MockMvc creates a mocked `JwtAuthenticationToken` state; it does not automatically check whether a user is disabled in the database.
- `oauth2Login()` and `oidcLogin()` simulate a successful OAuth2/OIDC login session; they do not prove that calling the identity provider rejected a locked account.
- An expired JWT token (`exp`) is a **token validity** issue, not identical to an internal account's `isAccountNonExpired()` or `isCredentialsNonExpired()`.
- If an API must immediately block a locked account while an access token is still valid, the application needs an explicit enforcement policy, such as looking up user status during request handling, invalidating sessions, revoking tokens, or checking status via authorization logic. Creating `jwt()` with a self-defined claim alone does not test that policy.

To test rejecting **genuinely invalid** JWTs, pass requests through the Resource Server with a real or test-configured decoder and validators; `jwt()` is a tool that skips decoding. To test account status in an OIDC system, test the behavior of the actual integration or the status-mapping/lookup rules implemented by the application. Do not infer that behavior solely from a request with a mocked identity.

## 8. Recommended Test Suite

| Case | Appropriate Trigger | What to Verify |
| --- | --- | --- |
| Successful login | Basic or Form with `active` account | Permitted into protected endpoint |
| Locked | Basic/Form with `accountLocked(true)` | Authentication fails, no access to protected endpoint |
| Disabled | Basic/Form with `disabled(true)` | Authentication fails |
| Account expired | Basic/Form with `accountExpired(true)` | Authentication fails |
| Credentials expired | Basic/Form with `credentialsExpired(true)` | Authentication fails |
| Wrong password | Basic/Form with `active` and wrong password | Authentication fails, avoid confusing causes |
| Authenticated but lacking permission | Authenticate regular user then GET `/admin` | `403`, isolates authorization error |
| Mock user matching locked username | `@WithMockUser` or `mockUser()` | Endpoint may return `200` because provider was bypassed |
| Status change with existing session/token | Keep old session/token then lock user | Behavior matches app's session/token revocation policy |

For the last case, changing `UserDetails` in the data store **does not automatically** cause every already-logged-in session or still-valid JWT to be rejected on the next request. If security requirements demand immediate effect, separately test the session invalidation, status lookup, or token revocation mechanism.

## 9. Common Mistakes That Mislead Test Authors

**Using `@WithMockUser` to test a locked account.** The annotation pre-populates a valid identity, so a `200` test result is not evidence that the system bypassed account-locking policies during a real login.

**Asserting `403` for every rejection case.** With HTTP Basic, failed authentication is typically `401`; authenticated but lacking permission is typically `403`. With Form Login, login failure is usually a redirect rather than necessarily `401`.

**Forgetting the security filter chain in tests.** If building `MockMvc` manually with `standaloneSetup` without attaching Spring Security, requests can go straight to the controller. Use `@AutoConfigureMockMvc` in integration tests or apply `springSecurity()` when using `webAppContextSetup`.

**Disabling CSRF just to make login tests pass.** When testing form login, use `formLogin()` or pass a valid CSRF token via `csrf()` if building the request manually. Do not turn a `403` from missing CSRF into a conclusion about account status.

**Asserting overly detailed error messages.** An API may deliberately return a generic message for every login failure to avoid disclosing whether a username exists, is locked, or is disabled. Verify exception details at the provider layer, while at the HTTP layer assert the application's public response contract.

**Using one user violating multiple status flags.** The test then only observes whichever exception is thrown first. Create separate test accounts with exactly one invalid condition each.

## 10. Practice Exercises

1. Add a valid `wrongPassword` case and write a Basic test with a wrong password. Compare the HTTP result with `locked` to see that the same `401` does not mean the same internal cause.
2. Write separate tests against `DaoAuthenticationProvider` to verify `DisabledException`, `AccountExpiredException`, and `CredentialsExpiredException`. Flip exactly one status flag invalid each time.
3. Add an `/admin` endpoint with `hasRole("ADMIN")`. Contrast two cases: the `active` account with `ROLE_USER` receives `403`, while a mocked user with `ROLE_ADMIN` is permitted access.
4. For WebFlux, repeat the HTTP Basic test matrix using `WebTestClient`, then try `mockUser("locked")` on a client bound to the application context. Explain why the two approaches yield different results.
5. If a system uses sessions or JWTs, define the business requirement when an administrator locks an already logged-in account, then write an integration test for that exact session/token invalidation or rejection mechanism.

When finished, learners should be able to distinguish **account state in the data store**, **provider authentication outcome**, **HTTP response from the security filter chain**, and **mocked identities used for authorization testing**. These are four distinct observation layers, each requiring appropriate tests.
