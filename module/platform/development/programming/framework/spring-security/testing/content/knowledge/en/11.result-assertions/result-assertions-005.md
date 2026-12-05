# Verifying `unauthenticated()` After Failed Login or Logout

## 1. Objective and Security Meaning

In a Spring Security application, a failed login attempt must not create an authenticated identity; a successful logout must prevent further use of the terminated login session. These are two scenarios where you must test **security state** alongside the HTTP status code or target URL.

Within the scope of Spring Security testing:

- **Failed login:** submit invalid credentials and verify the request does not receive an authenticated user.
- **Logout:** create a real logged-in session, call the logout endpoint, verify that authentication is cleared and the old session is invalidated according to configuration, then attempt to access a protected resource again.
- **Servlet:** use `MockMvc` and `SecurityMockMvcResultMatchers.unauthenticated()` to assert the authentication state of a request result.
- **Reactive:** use `WebTestClient` and a follow-up request to a protected endpoint to verify the unauthorized access state; do not apply MockMvc-specific matchers to WebFlux.

Two operations must be kept distinct: *authentication* determines who the user is, whereas *authorization* decides what the user is allowed to do. A logged-in user lacking a role usually receives **403 Forbidden**; an unauthenticated user may receive **401 Unauthorized** for an API, or **302 Redirect** to the login page for a form-based web app. Therefore, `401`, `403`, or `302` alone cannot be treated as complete proof of the `unauthenticated` state.

## 2. Interpreting `unauthenticated()` Correctly

`spring-security-test` provides the matcher:

~~~java
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.unauthenticated;
~~~

This matcher checks that **there is no authenticated user in the `MockMvc` result**. It is suited for asserting that login failed and that logout cleared authentication. It is not a function that logs out, does not destroy sessions on its own, does not revoke JWTs, and does not check every future request.

Core example from the Spring Security documentation:

~~~java
mockMvc.perform(formLogin().user("learner").password("wrong"))
       .andExpect(unauthenticated());
~~~

In practice, you should combine different types of assertions:

| Assertion | Proves | Does Not Prove on Its Own |
| --- | --- | --- |
| `unauthenticated()` | The MockMvc request result is not associated with an authenticated user | Old session was destroyed; token was revoked |
| `status().is3xxRedirection()` | The server instructed the client to redirect | Login/logout worked properly |
| `status().isUnauthorized()` | The HTTP request was rejected with 401 | Logout of an earlier session actually occurred |
| `status().isForbidden()` | The request was rejected with 403 | The user is anonymous; they may be logged in but missing a role or CSRF token |
| Re-accessing a protected endpoint | Protection rules are still enforced on subsequent requests | The session was deleted from every store, unless checked further |

**Note on anonymous authentication:** Spring Security can create an `AnonymousAuthenticationToken` to represent an anonymous visitor. Because of this, you should not infer simply from `Authentication#isAuthenticated()` or from `Authentication` being non-null that the user is genuinely logged in. Use Spring Security's matcher or `AuthenticationTrustResolver` as appropriate.

## 3. Servlet Example Context with Form Login

Suppose a Servlet application has:

- Test account `learner` / `correct-password` with role `USER`.
- Endpoint `GET /private` requiring authentication.
- Default form login handling `POST /login`; failed login redirects to `/login?error`.
- Default logout handling `POST /logout` when CSRF is enabled; success redirects to `/login?logout`.

An illustrative configuration using modern Spring Security:

~~~java
@Configuration
@EnableWebSecurity
class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("learner")
                .password(encoder.encode("correct-password"))
                .roles("USER")
                .build());
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}

@RestController
class PrivateController {
    @GetMapping("/private")
    String privateContent(Authentication authentication) {
        return "Hello " + authentication.getName();
    }
}
~~~

The main imports reside in `org.springframework.security.config.annotation.web.builders.HttpSecurity`, `org.springframework.security.config.annotation.web.configuration.EnableWebSecurity`, `org.springframework.security.web.SecurityFilterChain`, `org.springframework.security.core.userdetails.*`, `org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder`, and Spring Web MVC. The example uses `Customizer.withDefaults()` from `org.springframework.security.config.Customizer`.

In a Spring Boot project, declare the web starter, security starter, and Spring Security test dependency:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

The test snippets below run in an integration test against the application's real security filter chain:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class AuthenticationStateTests {
    @Autowired
    MockMvc mockMvc;

    // @Test methods in the following sections.
}
~~~

When configuring `MockMvcBuilders.webAppContextSetup(...)` manually instead of `@AutoConfigureMockMvc`, make sure to apply `springSecurity()`. If you omit the security filter chain, the test may bypass the security mechanism you intend to test.

## 4. Failed Login: Must Remain Unauthenticated

### 4.1. Testing Failed Login

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@Test
void wrongPasswordShouldLeaveRequestUnauthenticated() throws Exception {
    mockMvc.perform(formLogin()
                    .user("learner")
                    .password("wrong-password"))
           .andExpect(status().is3xxRedirection())
           .andExpect(redirectedUrl("/login?error"))
           .andExpect(unauthenticated());
}
~~~

**Explanation of each check:**

1. `formLogin()` builds a `POST /login` request with `username`, `password`, and a valid test CSRF token.
2. A wrong password must take the authentication-failure branch. With the default form login configuration, the failure handler returns a redirect to `/login?error`.
3. `unauthenticated()` asserts that there is no authenticated identity in the request result; the redirect alone does not prove that.

This test can be paired with a passing control case:

~~~java
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;

@Test
void correctPasswordShouldAuthenticate() throws Exception {
    mockMvc.perform(formLogin()
                    .user("learner")
                    .password("correct-password"))
           .andExpect(status().is3xxRedirection())
           .andExpect(authenticated().withUsername("learner"));
}
~~~

The control test helps catch cases where the failed-login test "passes" merely because `/login` was not configured or every login fails. In that scenario, the valid-credentials test fails and exposes the system misconfiguration.

### 4.2. Checking Access on a Subsequent Request

~~~java
@Test
void anonymousClientCannotAccessPrivateEndpoint() throws Exception {
    mockMvc.perform(get("/private"))
           .andExpect(status().is3xxRedirection());
}
~~~

This is a fresh request with no logged-in session. With default **form login**, the client is redirected to the login page; for an API configured with HTTP Basic or Bearer Token, the expected result is typically `401`. Match the assertion to the actual `AuthenticationEntryPoint`.

**Limitation to remember:** a failed login in one request does not automatically mean *all earlier logged-in sessions for the same account* become invalid. The test in this section starts with no authenticated session; if the business requirement is to lock out sessions after a failed attempt, you must design a dedicated policy and write tests for that policy.

## 5. Logout: Proving the Login Session Is No Longer Valid

To genuinely test logout, you must follow the sequence **successful login → use the newly created session to log out → check the session and access after logout**. Calling `logout()` while not logged in only checks that the logout route is reachable; it does not prove an active login session was revoked.

### 5.1. Logout with an Authenticated Session

~~~java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.*;

@Test
void logoutShouldInvalidateAuthenticatedSession() throws Exception {
    // Step 1: create a real session via the form login flow.
    MvcResult login = mockMvc.perform(formLogin()
                    .user("learner")
                    .password("correct-password"))
            .andExpect(authenticated().withUsername("learner"))
            .andReturn();

    MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);
    assertNotNull(session, "Successful form login must create a session");

    // Step 2: confirm the session currently accesses the protected resource.
    mockMvc.perform(get("/private").session(session))
           .andExpect(status().isOk())
           .andExpect(content().string("Hello learner"));

    // Step 3: POST logout with the SAME session and a valid CSRF token.
    mockMvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
           .andExpect(status().is3xxRedirection())
           .andExpect(redirectedUrl("/login?logout"))
           .andExpect(unauthenticated());

    // Step 4: the old session has been invalidated.
    assertTrue(session.isInvalid());

    // Step 5: a client without a logged-in session can no longer access it.
    mockMvc.perform(get("/private"))
           .andExpect(status().is3xxRedirection());
}
~~~

Here we use `post("/logout").session(session).with(csrf())` because we need to attach the exact `MockHttpSession` obtained from login. Spring Security Test's `logout()` helper is convenient for building a logout POST with CSRF, but that helper has no `session(...)` method. Under default logout configuration, `SecurityContextLogoutHandler` clears the authentication and invalidates the HTTP session; `MockHttpSession#isInvalid()` verifies that invalidation.

For applications that customize `logoutSuccessUrl`, the logout endpoint, or session handling, adjust the URLs/assertions accordingly. In multi-node systems with externalized sessions, integration tests should also verify the actual session store or resend the session via the corresponding client/server mechanism.

### 5.2. Negative Test: Missing CSRF Prevents Logout

~~~java
@Test
void logoutWithoutCsrfShouldNotDestroySession() throws Exception {
    MvcResult login = mockMvc.perform(formLogin()
                    .user("learner")
                    .password("correct-password"))
            .andExpect(authenticated())
            .andReturn();

    MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);
    assertNotNull(session);

    mockMvc.perform(post("/logout").session(session)) // no CSRF sent
           .andExpect(status().isForbidden());

    assertFalse(session.isInvalid());
    mockMvc.perform(get("/private").session(session))
           .andExpect(status().isOk());
}
~~~

This test confirms the CSRF filter blocks the request before the logout handler runs. **403 here does not mean the user was logged out**; in fact, the session remains logged in. If the application intentionally disables CSRF, this case must be rewritten to match the active security contract.

### 5.3. Concise `logout()` Helper

When you only need to verify the matcher on a single request, Spring Security Test provides:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestBuilders.logout;

mockMvc.perform(logout())
       .andExpect(status().is3xxRedirection())
       .andExpect(unauthenticated());
~~~

`logout()` defaults to creating a `POST /logout` with a valid CSRF token. It is handy for a quick logout route test, but verifying "an active logged-in session was invalidated" still requires the real-session sequence from section 5.1.

## 6. Reactive Environment: Testing with `WebTestClient`

WebFlux uses `WebFilterChainProxy`, `ReactiveSecurityContextHolder`, and typically `WebSession`. Do not use Servlet `MockMvc` or `unauthenticated()` directly to test WebFlux. Instead, assert that the request is rejected and that a subsequent request does not obtain authentication from an expired session/token.

### 6.1. A Reactive API Case Using HTTP Basic

With a `SecurityWebFilterChain` requiring authentication for `/private` and enabling `httpBasic`, test invalid credentials as follows:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveAuthenticationTests {
    @Autowired
    WebTestClient client;

    @Test
    void invalidBasicCredentialsAreRejected() {
        client.get()
              .uri("/private")
              .headers(h -> h.setBasicAuth("learner", "wrong-password"))
              .exchange()
              .expectStatus().isUnauthorized();

        client.get()
              .uri("/private")
              .exchange()
              .expectStatus().isUnauthorized();
    }
}
~~~

HTTP Basic authenticates **every request**. Thus no form-login session is created to log out in this example. The two checks confirm that both wrong credentials and requests without credentials are denied access. Replace `401` if the security chain uses a different entry point.

If you build the client manually against `ApplicationContext`, remember to apply Spring Security support:

~~~java
WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
~~~

### 6.2. Session-Based Reactive Form Login/Logout

With WebFlux form login, the steps to test are:

1. Send `POST /login` with valid username/password and a valid CSRF token; save the returned session cookie (commonly named `SESSION`, though it can be customized).
2. Use that cookie to call the protected endpoint; access must succeed.
3. Send `POST /logout` with **the same cookie** and a valid CSRF token.
4. Reuse the client-side session info according to application behavior; the protected endpoint must require login again. Inspect the cookie/server session if the logout contract requires invalidation, and verify that logout with an invalid CSRF token fails.

To supply a CSRF token when testing a client bound to a mock server, Spring Security Test provides:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

client.mutateWith(csrf())
      .post()
      .uri("/logout")
      // Include the session cookie obtained from the successful login.
      .exchange()
      .expectStatus().is3xxRedirection();
~~~

The snippet above only illustrates how to add CSRF; to prove logout, you **must send the logged-in session cookie** and make a follow-up call to the protected endpoint. Do not force a `401` expectation if a Reactive form-login app returns `302` to the login page. Also do not assume WebFlux always destroys the entire `WebSession`: the result depends on the configured logout handler and security-context repository.

`mockUser()`, `mockJwt()`, or `@WithMockUser` can create a mock identity for **a single test exchange**, but they do not verify that a real login cookie became invalid after logout.

## 7. JWT, OAuth2, and OIDC: What Changes?

Spring Security Test supports `jwt()`, `oauth2Login()`, `oidcLogin()` (Servlet) and their Reactive mutator counterparts. They are convenient for testing endpoint authorization under mocked authentication, which differs from testing real login/logout processing.

| Mechanism | What to Check After Failed Login / Logout | Caution |
| --- | --- | --- |
| Form login + HTTP session | SecurityContext, session ID, protected endpoint after logout | Use the exact session from the previous login |
| HTTP Basic | Requests missing/with wrong Authorization are rejected | No server-side logout session by default |
| Stateless JWT Bearer | Requests with missing/invalid/expired tokens are rejected | A `/logout` endpoint does not automatically invalidate signed, unexpired JWTs |
| OAuth2/OIDC login | Local login session, OIDC/OAuth2 session, and configured logout flow | Local logout does not automatically log out at the Identity Provider |

Example testing a **Bearer API** with MockMvc:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void missingBearerTokenCannotAccessProtectedApi() throws Exception {
    mockMvc.perform(get("/api/private").with(jwt()))
           .andExpect(status().isOk())
           .andExpect(authenticated());

    mockMvc.perform(get("/api/private"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated());
}
~~~

This snippet assumes `/api/private` is protected as a JWT resource server and requires no authorities beyond being authenticated. `jwt()` injects a mock `JwtAuthenticationToken` for the test and **does not invoke a decoder or verify signatures**. To verify invalid signatures, expired tokens, or revoked tokens, send a real Bearer token through a filter chain configured with the appropriate decoder/validator/revocation strategy. With OIDC, verifying single sign-out across systems also requires testing the logout protocol with the identity provider.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Why It Is Dangerous | Correct Testing Approach |
| --- | --- | --- |
| Only `andExpect(status().is3xxRedirection())` after failed login | A 302 can also come from an error page or another redirect | Assert the target URL and `unauthenticated()` |
| Only calling `logout()` while not logged in | There is no prior session to prove invalidation | Log in successfully, capture the session, and log out using that session |
| Logging out without CSRF and mistaking 403 for successful logout | The logout handler never ran | Use `with(csrf())` for the successful logout case; write a separate 403 test |
| Using `@WithMockUser` on a test meant to verify guest access | Mock authentication can mask missing endpoint protection | Send a request without any mock principal |
| Calling `SecurityContextHolder.getContext()` after `mockMvc.perform(...)` | The context is typically cleared at the end of the request, so it does not reliably represent the earlier response | Use matchers on `MvcResult` plus session/endpoint follow-up tests |
| Testing authorization with `with(user(...))` and concluding form login works | `user(...)` skips real password verification | Use `formLogin()` to go through the authentication flow |
| Using `jwt()` and concluding tokens are validly signed or revoked | `jwt()` mocks JWT authentication | Test the decoder/validator and API with real Bearer tokens |
| Expecting `401` for every unauthorized request | Form login usually redirects; missing roles or CSRF usually return 403 | Match against each security filter chain's entry point and config |
| Reusing an invalidated `MockHttpSession` for a new request | May trigger errors from the mock session rather than reflecting real client behavior | Assert `isInvalid()`, then test a fresh guest request or use a cookie-aware client |

## 9. Recommended Test Case Suite

| Scenario | Precondition | Expected Outcome |
| --- | --- | --- |
| Wrong password | Not logged in, username exists | Login fails, `unauthenticated()`, cannot access private resources |
| Non-existent username | Not logged in | Fails just like wrong password, does not leak account existence |
| Correct password | Valid account | `authenticated().withUsername(...)`, can access protected endpoint |
| Valid logout | Active logged-in session | Authentication cleared, session invalidated per contract, protected resources no longer accessible |
| Logout missing CSRF | Logged in, CSRF enabled | 403; session remains active |
| API without Bearer token | Resource server protects endpoint | 401 and access denied |
| Expired/invalid JWT | Resource server has validator | 401 via real token-validation path |
| Logged-in user missing role | Valid principal, insufficient authorities | 403 (authorization), must not be treated as guest |

A trustworthy security test links **cause** (bad login credentials or valid logout), **state** (`unauthenticated` or invalidated session), and **effect** (protected resources are inaccessible). These checks complement one another.

## 10. Official References

- [Spring Security — SecurityMockMvcResultMatchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html): `authenticated()` and `unauthenticated()`.
- [Spring Security — SecurityMockMvcRequestBuilders](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestBuilders.html): `formLogin()` and `logout()`.
- [Spring Security — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout handlers, SecurityContext, and sessions.
- [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): integrating security with WebTestClient.
- [Spring Security — Reactive Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): testing requests without a principal.
- [Spring Security — Reactive Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): CSRF for `WebTestClient`.
