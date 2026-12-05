# Status Codes, Redirects, and `Authentication` Results After HTTP Login

A successful login test does not end when the server returns `302 Found`. In an application using Spring Security, you must distinguish three questions: **what HTTP status code and headers** the request received, **where the browser/client is redirected**, and **which user was authenticated with what authorities**. These three layers of outcome are related, yet none substitutes for the others.

This lesson focuses on testing real Spring Security HTTP login flows using **`spring-security-test`**, **MockMvc** on Servlet, and **WebTestClient** on WebFlux/Reactive. The examples use test accounts; they do not call external identity providers.

## 1. Reading the Result of a Login Attempt Properly

With default form login, visiting a protected page and then logging in successfully typically unfolds as follows:

```text
Client                               Spring Security (Servlet)
  | GET /private                             |
  |----------------------------------------->|
  |<------------- 302 Location: /login ------|  Unauthenticated
  | GET /login                               |
  |----------------------------------------->|
  |<------------- 200 login page ------------|
  | POST /login                              |
  |   username=alice&password=secret         |  With valid CSRF token
  |----------------------------------------->|
  |                    AuthenticationManager |  Verify credentials
  |                    SecurityContext       |  Save Authentication
  |<------------- 302 Location: /private ----|  Restore SavedRequest
  | GET /private + session cookie            |
  |----------------------------------------->|
  |<------------- 200 protected content -----|
```

This is the common behavior when `formLogin()` is enabled and the `SavedRequestAwareAuthenticationSuccessHandler` mechanism is kept. The redirect target depends on configuration, request history, and the success handler; you should not assume every login always returns to `/private`.

| Scenario | Typical HTTP | `Location` / Body | Security Outcome to Verify |
| --- | --- | --- | --- |
| GET a login-protected resource, no session | `302 Found` | `/login` | No logged-in user |
| GET default login page | `200 OK` | HTML form | Not logged in |
| POST `/login`, correct password, valid CSRF | `302 Found` | Post-success target URL | Authenticated `Authentication`, correct principal/authorities |
| POST `/login`, wrong password, valid CSRF | `302 Found` | `/login?error` by default | No valid login session created |
| POST `/login`, missing or invalid CSRF | `403 Forbidden` | Blocked before authentication | Cannot determine if password is right/wrong |
| GET an ADMIN-only resource with a logged-in USER | `403 Forbidden` | Access denied page/error | Authenticated but lacking permission |
| Call API unauthenticated, Basic/Bearer or entry point returns 401 | `401 Unauthorized` | May include `WWW-Authenticate` | No valid authentication credentials |

The rows above describe **common configurations**, not a fixed status table for every application. Custom `AuthenticationSuccessHandler`, `AuthenticationFailureHandler`, `AuthenticationEntryPoint`, `AccessDeniedHandler`, content negotiation, or other login mechanisms can alter status codes, headers, and bodies.

### Why Does Successful Login Return 302?

Traditional form login uses the **POST → Redirect → GET** pattern so the browser does not resubmit the password if the user refreshes the page. `302` merely tells the client where to navigate; this status by itself **does not prove** login succeeded, because failed logins can also redirect. To draw a conclusion, you must check both the `Location` target and `Authentication`, then make another request to a protected resource with the created session.

`303 See Other` can also be chosen by an application to express POST → GET more explicitly, though it is not the default status to expect for Spring Security form login. `307`/`308` preserve the HTTP method on redirect and should not be assumed to be the outcome of standard form login.

## 2. Who Decides the Redirect and Creates `Authentication`?

In Servlet, the core processing chain includes:

1. `ExceptionTranslationFilter` turns an unauthenticated condition into an `AuthenticationEntryPoint` invocation; the form login entry point typically leads to the login page.
2. `UsernamePasswordAuthenticationFilter` receives the POST at `loginProcessingUrl` (default `/login`), extracts `username`/`password`, and asks `AuthenticationManager` to verify them.
3. If valid, the security context holds an authenticated `Authentication`, typically with a `UserDetails` principal and `GrantedAuthority` items. `SecurityContextRepository` persists the context so subsequent requests can reuse it.
4. The success handler picks the target URL, prioritizing a saved request when permitted by default configuration; the failure handler typically redirects to `/login?error` when authentication fails.
5. `SessionAuthenticationStrategy` may rotate the session ID upon login to prevent session fixation. Tests should retrieve the **post-login session**, rather than hardcoding equality between pre- and post-login IDs.

Key information you can inspect from `Authentication`:

| Property | Meaning | How to Verify |
| --- | --- | --- |
| `isAuthenticated()` | Whether the token has been authenticated | `authenticated()` in MockMvc |
| `getName()` / `getPrincipal()` | The user being represented | `withUsername("alice")` or reading the principal at an endpoint |
| `getAuthorities()` | Current permissions, e.g. `ROLE_USER` | `withRoles("USER")` |
| `getDetails()` | Request-attached details, config-dependent | Only assert when genuinely part of the application contract |
| `getCredentials()` | Credential data; may be erased after authentication | Do **not** test by expecting the password to be retained |

Note: `AnonymousAuthenticationToken` can have `isAuthenticated() == true` by token design. When verifying that a user is **actually logged in**, use Spring Security's matchers or check the appropriate token type, principal, and authorities rather than checking a single boolean.

## 3. A Testable Servlet Configuration Example

Suppose a Spring Boot Servlet application has `spring-boot-starter-security`, `spring-boot-starter-web`, and the test dependency `spring-security-test` matching the Spring Security version in use.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class HttpLoginSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login").permitAll()
                .requestMatchers("/admin").hasRole("ADMIN")
                .anyRequest().authenticated()
        ).formLogin(withDefaults());
        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                        .password(encoder.encode("secret"))
                        .roles("USER")
                        .build()
        );
    }
}

@RestController
class HttpLoginDemoController {
    @GetMapping({"/", "/private"})
    String privatePage(Authentication authentication) {
        return "Hello " + authentication.getName();
    }

    @GetMapping("/admin")
    String adminPage() {
        return "Admin only";
    }
}
```

`formLogin(withDefaults())` uses Spring Security's default login page when no custom login page is registered. Because `/private` and `/` require authentication, an unauthenticated client receives a redirect; after successful login without a saved request, the default destination is typically `/`.

In real applications, use users from an appropriate identity store and manage passwords securely. `InMemoryUserDetailsManager` here simply keeps the example reproducible without external data dependencies.

### Testing Directly with MockMvc

`@SpringBootTest` combined with `@AutoConfigureMockMvc` initializes the application's real filter chain. Use test helpers from `spring-security-test` to build form requests and inspect `Authentication` afterward.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class HttpLoginFlowTest {
    @Autowired
    MockMvc mvc;

    @Test
    void correctPassword_redirectsAndPersistsAuthentication() throws Exception {
        MvcResult login = mvc.perform(formLogin()
                        .user("alice")
                        .password("secret"))
                .andExpect(status().isFound())
                .andExpect(redirectedUrl("/"))
                .andExpect(authenticated()
                        .withUsername("alice")
                        .withRoles("USER"))
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) login.getRequest().getSession(false);
        assertThat(session).isNotNull();

        mvc.perform(get("/private").session(session))
                .andExpect(status().isOk())
                .andExpect(authenticated().withUsername("alice"))
                .andExpect(content().string("Hello alice"));
    }

    @Test
    void wrongPassword_redirectsToErrorWithoutAuthentication()
            throws Exception {
        mvc.perform(formLogin()
                        .user("alice")
                        .password("wrong"))
                .andExpect(status().isFound())
                .andExpect(redirectedUrl("/login?error"))
                .andExpect(unauthenticated());
    }

    @Test
    void savedRequest_isUsedAfterSuccessfulLogin() throws Exception {
        MvcResult first = mvc.perform(get("/private"))
                .andExpect(status().isFound())
                .andExpect(redirectedUrlPattern("**/login"))
                .andReturn();

        MockHttpSession beforeLogin =
                (MockHttpSession) first.getRequest().getSession(false);
        assertThat(beforeLogin).isNotNull();

        MvcResult login = mvc.perform(post("/login")
                        .session(beforeLogin)
                        .param("username", "alice")
                        .param("password", "secret")
                        .with(csrf()))
                .andExpect(status().isFound())
                .andExpect(header().string("Location", endsWith("/private")))
                .andExpect(authenticated().withUsername("alice"))
                .andReturn();

        MockHttpSession afterLogin =
                (MockHttpSession) login.getRequest().getSession(false);
        mvc.perform(get("/private").session(afterLogin))
                .andExpect(status().isOk())
                .andExpect(content().string("Hello alice"));
    }

    @Test
    void missingCsrf_blocksLoginBeforeCredentialCheck() throws Exception {
        mvc.perform(post("/login")
                        .param("username", "alice")
                        .param("password", "secret"))
                .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedUserWithoutAdminRole_isForbidden() throws Exception {
        mvc.perform(get("/admin").with(user("alice").roles("USER")))
                .andExpect(status().isForbidden());
    }
}
```

**What to read from the test output:**

- `status().isFound()` checks HTTP `302`; `redirectedUrl(...)` and the `Location` header check where it redirects. These two assertions answer two different questions.
- `authenticated().withUsername(...).withRoles(...)` checks security state after the request; succeeding at the HTTP layer alone is not enough.
- `formLogin()` from `spring-security-test` builds a login request matching default settings, including a valid CSRF token for form login testing. When building `post("/login")` manually, add `.with(csrf())` if CSRF is enabled.
- The saved-request test takes the **session from the intercepted GET** and passes it to the login POST. Without this session, the request cache cannot find the pre-login URL and may redirect to the default URL.
- When testing the subsequent request, pass the **post-login session**; `MockMvc` does not automatically act as a browser following redirects and carrying cookies across separate requests.

In the saved-request test, Spring may generate an absolute URL like `http://localhost/private`. The `endsWith("/private")` matcher focuses on the expected path while still allowing stricter host/scheme verification in a dedicated redirect-configuration test. For applications with a context path or query parameters, update assertions to match the actual destination URL.

### When Changing the Login Processing URL or Parameters

`loginPage("/sign-in")` is the URL displaying the form; `loginProcessingUrl("/authenticate")` is the URL receiving the POST for the authentication filter to process. If using a custom login page, the application must serve GET for that page and ensure clients can reach it.

```java
http.formLogin(form -> form
        .loginPage("/sign-in")
        .loginProcessingUrl("/authenticate")
        .usernameParameter("email")
        .passwordParameter("password")
        .defaultSuccessUrl("/dashboard", true)
        .failureUrl("/sign-in?error")
        .permitAll()
);
```

Tests must submit the right form and assert the configured destination:

```java
mvc.perform(formLogin("/authenticate")
                .user("email", "alice")
                .password("password", "secret"))
        .andExpect(status().isFound())
        .andExpect(redirectedUrl("/dashboard"))
        .andExpect(authenticated().withUsername("alice"));
```

The `true` argument in `defaultSuccessUrl("/dashboard", true)` means **always redirect to `/dashboard`**, even when a saved request exists. Without that flag enabled, a saved request may take precedence. Build assertions around your chosen redirect contract instead of copying defaults blindly.

## 4. Distinguishing 302, 401, and 403 in the Same Application

Three status codes are often confused when testing authentication/authorization:

- **302 Redirect:** browser-facing entry point sends unauthenticated users to the login page; success/failure handlers can also return 302. You must read `Location` to understand the result.
- **401 Unauthorized:** the client has not provided valid authentication for the resource. Common in HTTP Basic or Bearer APIs. The `WWW-Authenticate` header describes the authentication scheme/challenge when applicable.
- **403 Forbidden:** the client is authenticated but lacks permission, **or** the request was blocked by CSRF protection. In the CSRF case, you cannot conclude from a 403 that the user lacks a role.

Example requests to `/admin`:

```text
GET /admin, unauthenticated browser, form login enabled
  -> 302 Location: /login

GET /admin, logged-in user alice, only ROLE_USER
  -> 403 Forbidden

GET /admin, API requiring Bearer, no token
  -> 401 Unauthorized
     WWW-Authenticate: Bearer ...
```

Do not write a test expecting `GET /admin` to return `401` if you are using the default form-login entry point; that usually contradicts the browser flow. If an API should return 401, check the `SecurityFilterChain` configuration and the entry point configured for the API. If both web forms and APIs coexist, test each URL area against the exact filter chain that applies.

**CSRF is an independent branch:** POST `/login` with the right password but missing CSRF can return 403 before `UsernamePasswordAuthenticationFilter` authenticates. That is a test request setup error, not proof of a wrong password. Use `csrf()` to test valid login; write a separate missing-CSRF test to prove HTTP protection remains active.

## 5. Checking Login State at Multiple Points in Time

A complete test suite should separate three observation points:

| Moment | Appropriate Assertion | What to Avoid |
| --- | --- | --- |
| Before login: hitting a protected route | Redirect to login page or 401 per entry point | Assuming every app returns 401 |
| Immediately after login POST | Status, `Location`, `authenticated()`, and authorities | Treating a single 302 redirect as sufficient |
| New request with newly issued session/cookie | HTTP 200 and principal properly recognized | Only verifying a mocked principal on one request |

In Servlet, you can also use `@WithMockUser(username = "alice", roles = "USER")` or `.with(user("alice").roles("USER"))` to test access control in isolation. Both **pre-supply an identity for the test request**; they do not submit a form, check a password, execute success/failure handlers, or prove the login flow.

To guarantee the **Authentication result after login**, keep at least one test that actually POSTs `/login`, checks the redirect/authentication, and repeats a request using the post-login session. `@WithMockUser` merely complements this with fast, login-independent authorization checks.

## 6. Reactive Testing with WebTestClient

In Spring WebFlux, the filter chain is `SecurityWebFilterChain` and security context storage typically goes through `ServerSecurityContextRepository` / `WebSession`. The testing mindset remains the same as in Servlet: observe the HTTP result, the redirect, and then continuity of login state. However, do not use `MockHttpSession`, `MockMvc`, or ThreadLocal-style `SecurityContextHolder` as the primary path for WebFlux.

Example configuration **specifically for a WebFlux application**:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveHttpLoginSecurityConfig {
    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/login").permitAll()
                        .pathMatchers("/admin").hasRole("ADMIN")
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .build();
    }

    @Bean
    ReactiveUserDetailsService reactiveUsers(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
                .password(encoder.encode("secret"))
                .roles("USER")
                .build();
        return new MapReactiveUserDetailsService(alice);
    }
}
```

The snippet above assumes the WebFlux application already has an appropriate `PasswordEncoder` bean and a `/private` endpoint provided by a controller/handler. Common imports are `EnableWebFluxSecurity`, `ServerHttpSecurity`, `SecurityWebFilterChain`, `ReactiveUserDetailsService`, and `MapReactiveUserDetailsService` from Spring Security.

When binding `WebTestClient` to a reactive application context, apply `springSecurity()` integration so mock security mutators take effect:

```java
// In a WebFlux application test, context is the injected ApplicationContext.
WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

// Actually POST to the form-login endpoint, with valid CSRF.
client.mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/login")
        .body(BodyInserters.fromFormData("username", "alice")
                .with("password", "secret"))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");

// Separate authorization test: mock an identity for a single request.
client.mutateWith(SecurityMockServerConfigurers.mockUser("alice")
                .roles("USER"))
        .get()
        .uri("/admin")
        .exchange()
        .expectStatus().isForbidden();
```

When wanting to prove that login **persists across the redirect** in WebFlux, extract the session cookie (cookie name depends on the session resolver configuration) from the login response and send it on the next request, or use an appropriate test client cookie-management mechanism. Using `mockUser()` on the subsequent request skips verifying session persistence and therefore cannot substitute for that test. If an endpoint returns the principal, you can assert the body against `Principal#getName()` or `ReactiveSecurityContextHolder`/`Authentication` according to the handler's contract.

Reactive tests also need to distinguish a `formLogin()` redirect from a 401/403 from a resource server or custom entry point. `WebTestClient` checks HTTP status via `expectStatus()`, headers via `expectHeader()`, and body via `expectBody()`; these calls observe the HTTP response and **do not automatically prove** every `Authentication` property was persisted.

## 7. Boundary with JWT, OAuth2, and OIDC

Not every authentication mechanism uses a form login POST:

| Mechanism | What to Observe | Appropriate Testing Approach |
| --- | --- | --- |
| Servlet/Reactive form login | Credential POST; 302 success/failure; post-login session | MockMvc/WebTestClient sending a real form in tests |
| HTTP Basic | `401` challenge on missing/wrong credentials; `200` when valid | Send Basic header; assert HTTP + principal |
| OAuth2 Resource Server JWT | `401` on missing/malformed token; `403` on missing scope/authority | `jwt()`/`mockJwt()` for authorization tests; real token cases for decoder/validation tests |
| `oauth2Login()` / OIDC | Redirect to authorization endpoint, callback, OAuth2/OIDC principal and session | Test redirect/callback flow with suitable test config; mock OAuth2/OIDC only to test authenticated routes |

MockMvc's `jwt()` and WebTestClient's `mockJwt()` create test credentials useful when testing endpoints requiring mapped `scope`, `role`, or `audience`. They **do not verify JWT signatures**, call an Identity Provider, or represent `formLogin()`'s success handler.

Similarly, `oauth2Login()`/`oidcLogin()` in `spring-security-test` build a logged-in principal to test protected routes; to verify the OAuth2/OIDC redirect loop, test the authorization request, callback, state, and token exchange within an integration test's scope. The `Authentication` class name and authorities may differ from form login: e.g., `JwtAuthenticationToken` or `OAuth2AuthenticationToken`. Do not hardcode one token type across every mechanism.

## 8. Mistakes That Make Assertions Syntactically Valid but Semantically Wrong

**Asserting only status 302.** Both right and wrong passwords can redirect. Add assertions for `Location`, `authenticated()/unauthenticated()`, and a follow-up request with the session.

**Sending a POST without CSRF.** A POST `/login` returning 403 makes test authors think login failed. Add `.with(csrf())` (Servlet) or `mutateWith(csrf())` (Reactive) for valid login tests; test CSRF in its own case.

**Using a mock principal to claim login succeeded.** `@WithMockUser`, `user()`, `mockUser()`, and `mockJwt()` bypass part or all of the credential-reading and verification pipeline. They are great for authorization, but you must have separate login-flow tests.

**Asserting the wrong redirect when a saved request exists.** If the user visited `/private` beforehand, success may return to `/private` instead of `/`. `defaultSuccessUrl(..., true)` can alter this outcome. Document each test's setup clearly.

**Not forwarding the session/cookie to the next request.** Checking `authenticated()` right after login does not prove a new request stays logged in. Servlet uses the post-login session; Reactive forwards the session cookie per the actual mechanism.

**Confusing 401 with 403.** Before changing an assertion, check whether the request was stopped at authentication, authorization, or CSRF; identify the URL's entry point and filter chain.

**Assuming every redirect is relative.** `Location` can be an absolute URL depending on redirect strategy, proxy, host, and context path. When behavior requires a specific full URL, assert scheme, host, and path as configured.

## 9. Testing Checklist for an HTTP Login Feature

- Include a GET test to a protected resource while unauthenticated, confirming the expected entry point and redirect destination.
- Include a successful login test confirming status, `Location`, principal/authorities, and access to a resource on a new request with the session/cookie.
- Include a wrong-password test confirming failure redirect/status and no valid `Authentication`.
- Include both missing-CSRF and valid-CSRF POST cases to avoid confusing authentication with request protection.
- Include a logged-in user lacking permission case confirming 403 or the configured `AccessDeniedHandler` behavior.
- If the app customizes login URL, username parameter, success/failure handlers, or saved requests, every assertion must follow that configuration.
- If the app uses Servlet and Reactive side by side across services, verify each with the right tool for its stack.

**Expected outcome:** a test is considered to cover login only when it simultaneously proves **correct HTTP response**, **correct redirect**, and **an effective `Authentication` on subsequent matching requests**. Combining these three pieces of evidence helps isolate password input errors, authorization errors, CSRF configuration, redirects, and session persistence when testing Spring Security.
