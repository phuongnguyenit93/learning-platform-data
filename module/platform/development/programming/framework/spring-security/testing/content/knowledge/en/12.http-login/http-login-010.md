# Testing with Real Headers or Forms Instead of Pre-Populating Users in Context

In Spring Security testing, a request can be considered logged in through two very different paths: **pre-populating an authentication object into `SecurityContext`**, or **sending credentials in an HTTP request so the security filter processes them**. Both approaches are useful, yet they answer different questions.

For the **HTTP Login** topic, the goal is to test the actual login flow of a Servlet application: a client sends an `Authorization` header or submits a form containing username and password; Spring Security reads the request, selects the authentication mechanism, verifies the credentials, and decides whether to allow, deny, or redirect. This is the core difference compared to `@WithMockUser` or `with(user(...))`, which pre-populate an identity to test authorization rules.

After this lesson, you will be able to:

- Create `MockMvc` tests that send an HTTP Basic header and form login through the application's real security filters.
- Distinguish **401 Unauthorized** (unauthenticated or invalid credentials), **403 Forbidden** (authenticated without permission, or CSRF violation), and **302 Found** (typical form login redirect).
- Verify wrong passwords, login parameters, CSRF, sessions, and follow-up requests after login.
- Recognize tests that pass because `SecurityContext` was pre-populated without ever testing the login mechanism.

## 1. Where Do the Two Request Paths Differ?

Suppose endpoint `GET /api/private` allows only logged-in users.

**Approach A — pre-populate an identity for the test:**

~~~java
mockMvc.perform(get("/api/private").with(user("alice")))
    .andExpect(status().isOk());
~~~

The `user("alice")` call from `spring-security-test` establishes a test identity. The request is processed as though Alice is already authenticated; the test can verify URL protection or authorization, but does not prove the system read a username/password or checked a password.

**Approach B — send credentials over the HTTP protocol:**

~~~java
mockMvc.perform(get("/api/private")
        .with(httpBasic("alice", "secret")))
    .andExpect(status().isOk());
~~~

`httpBasic("alice", "secret")` builds an HTTP Basic header for the request. `BasicAuthenticationFilter` (when configured) reads the header, passes credentials to `AuthenticationManager`/`AuthenticationProvider`, checks account and password via `UserDetailsService`/`PasswordEncoder`, and only then places the authentication result into `SecurityContext`.

| Testing Approach | Input Data | Executes Password Verification? | Primary Purpose |
| --- | --- | --- | --- |
| `@WithMockUser` | Annotation creating a test identity | No | Testing authorization by user/role |
| `with(user("alice"))` | Mock identity attached to request | No | Testing URLs, access control, or method security |
| `with(httpBasic("alice", "secret"))` | `Authorization: Basic ...` header | Yes, if filter chain and provider are wired properly | Testing HTTP Basic login |
| `formLogin().user(...).password(...)` | `POST /login` with form parameters | Yes, if form login is enabled | Testing form-based login |
| `post("/login").param(...).with(csrf())` | Manually built HTTP POST | Yes, if handled by login filter | Testing real requests and CSRF at a detailed level |

Typical HTTP Basic flow:

~~~mermaid
sequenceDiagram
    participant C as MockMvc / Client
    participant F as SecurityFilterChain
    participant P as AuthenticationProvider
    participant A as API
    C->>F: GET /api/private + Authorization: Basic ...
    F->>P: Authenticate username + password
    alt Valid credentials
        P-->>F: Authenticated Authentication
        F->>A: Continue with SecurityContext
        A-->>C: 200 OK
    else Invalid credentials
        P-->>F: AuthenticationException
        F-->>C: 401 Unauthorized
    end
~~~

**Scope limit to understand:** `MockMvc` runs the Spring MVC pipeline and Servlet security filters in-process without opening a real TCP/TLS connection. Thus, "real" here means **requests go through the configured HTTP authentication mechanism**, not end-to-end testing over a network, reverse proxy, or external identity provider.

## 2. Building a Minimal Servlet Application to Observe Behavior

The example assumes a Spring Boot Servlet application with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test` on the test classpath. `spring-security-test` provides `httpBasic()`, `formLogin()`, and the `authenticated()`/`unauthenticated()` matchers. No live server or external accounts are needed.

We enable both HTTP Basic and form login on a single `SecurityFilterChain` to illustrate both request styles. Production systems may use multiple filter chains with separate policies for APIs and browsers.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .requestMatchers("/api/**", "/web/**").authenticated()
                .anyRequest().permitAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults());

        // Keep CSRF enabled by default, especially for testing POST /login.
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
                .build(),
            User.withUsername("admin")
                .password(encoder.encode("admin-pass"))
                .roles("ADMIN")
                .build()
        );
    }
}
~~~

Here:

- `alice` has role `ROLE_USER` and logs in with password `secret`; `admin` has role `ROLE_ADMIN`.
- Spring Security verifies passwords encoded with `BCryptPasswordEncoder`. In-memory accounts are merely test fixtures; they still pass through the application's authentication flow.
- `/api/admin` requires `ADMIN`, while `/api/private` and `/web/profile` only require an authenticated user.
- CSRF remains enabled. HTTP GET requires no CSRF token; a manually constructed `POST /login` requires a valid token under default settings.

The protected endpoints can be:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProtectedEndpoints {

    @GetMapping("/api/private")
    String privateApi(Authentication authentication) {
        return "api:" + authentication.getName();
    }

    @GetMapping("/api/admin")
    String adminApi() {
        return "admin-area";
    }

    @GetMapping("/web/profile")
    String profile(Authentication authentication) {
        return "profile:" + authentication.getName();
    }
}
~~~

Place the configuration and controller in a package scanned by the Spring Boot application. This example intentionally uses simple endpoints so HTTP outcomes clearly reflect security behavior without depending on business logic.

## 3. Sending an HTTP Basic Header to Test Authentication

HTTP Basic uses a header of the form:

~~~http
GET /api/private HTTP/1.1
Accept: application/json
Authorization: Basic YWxpY2U6c2VjcmV0
~~~

The string after `Basic` is Base64 of `alice:secret`; **Base64 is encoding, not security encryption**. Passwords in Basic auth must be protected by HTTPS outside test environments. In `MockMvc`, `httpBasic()` is a concise and less error-prone way to generate the header.

The test example below runs with Spring Boot, JUnit Jupiter, and auto-configured `MockMvc`. Key imports are written explicitly to distinguish request post-processors, request builders, and result matchers:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class HttpBasicAuthenticationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void correctCredentialsAreAuthenticatedByBasicFilter() throws Exception {
        mockMvc.perform(get("/api/private")
                .accept(MediaType.APPLICATION_JSON)
                .with(httpBasic("alice", "secret")))
            .andExpect(status().isOk())
            .andExpect(content().string("api:alice"))
            .andExpect(authenticated().withUsername("alice"));
    }

    @Test
    void incorrectPasswordIsRejected() throws Exception {
        mockMvc.perform(get("/api/private")
                .accept(MediaType.APPLICATION_JSON)
                .with(httpBasic("alice", "wrong")))
            .andExpect(status().isUnauthorized())
            .andExpect(unauthenticated());
    }

    @Test
    void missingHeaderIsRejected() throws Exception {
        mockMvc.perform(get("/api/private")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isUnauthorized())
            .andExpect(unauthenticated());
    }

    @Test
    void authenticatedUserWithoutAdminRoleGetsForbidden() throws Exception {
        mockMvc.perform(get("/api/admin")
                .accept(MediaType.APPLICATION_JSON)
                .with(httpBasic("alice", "secret")))
            .andExpect(status().isForbidden())
            .andExpect(authenticated().withUsername("alice"));
    }

    @Test
    void adminMayAccessAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin")
                .accept(MediaType.APPLICATION_JSON)
                .with(httpBasic("admin", "admin-pass")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-area"))
            .andExpect(authenticated().withUsername("admin"));
    }
}
~~~

`Accept: application/json` helps the example use the HTTP Basic entry point in a configuration that also has form login: API clients typically receive **401** when unauthenticated rather than redirecting to a login page. If an application has multiple `SecurityFilterChain` beans, verify that the request actually matches the chain containing `httpBasic()`. Do not assume every protected endpoint returns the same error type when form login is present.

### 3.1. Is a Real Header Different from the `httpBasic()` Helper?

Both requests below deliver the same type of information to the authentication filter:

~~~java
// Readable approach: spring-security-test builds the Authorization header.
mockMvc.perform(get("/api/private")
    .with(httpBasic("alice", "secret")));

// Wire-format approach: manually build the exact Basic header.
String credentials = java.util.Base64.getEncoder().encodeToString(
    "alice:secret".getBytes(java.nio.charset.StandardCharsets.ISO_8859_1)
);

mockMvc.perform(get("/api/private")
    .header(org.springframework.http.HttpHeaders.AUTHORIZATION,
            "Basic " + credentials));
~~~

In both cases, `MockMvc` receives a request containing the HTTP header; there is no `with(user("alice"))` call. Manual construction is useful when testing a header missing its prefix, malformed Base64, usernames/passwords with special characters, or proxies forwarding headers incorrectly. For standard flows, use `httpBasic()` to avoid manual encoding mistakes and keep tests readable.

**Note on distinguishing 401 and 403:** A user with a wrong password has not established a valid identity and therefore typically receives 401 via the Basic entry point. A user with the right password but lacking the required role has authenticated successfully, so the authorization check can return 403. If both cases were set up with `@WithMockUser`, you would miss the wrong-password branch.

## 4. Submitting a Login Form via `POST /login`

Form login differs from HTTP Basic in several important ways. The browser sends username/password as HTTP POST parameters to `loginProcessingUrl`; `UsernamePasswordAuthenticationFilter` reads the parameters, requests authentication, and handles success/failure. Under default settings, success typically redirects to a target page, failure redirects to `/login?error`, and login state is maintained via session.

`spring-security-test` provides the `formLogin()` request builder:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestBuilders.formLogin;

mockMvc.perform(formLogin()
        .user("alice")
        .password("secret"))
    .andExpect(authenticated().withUsername("alice"));
~~~

This builder creates a login request to `/login` with the default `username` and `password` parameters, while also preparing a valid CSRF token for the login request in default configurations. Testing goes through the Spring Security filter chain, similar to a browser submitting a form.

### 4.1. Testing Success, Wrong Password, and Session

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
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

@SpringBootTest
@AutoConfigureMockMvc
class FormAuthenticationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void successfulLoginIsPreservedAcrossSessionRequests() throws Exception {
        MvcResult login = mockMvc.perform(formLogin()
                .user("alice")
                .password("secret"))
            .andExpect(status().is3xxRedirection())
            .andExpect(authenticated().withUsername("alice"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);
        assertThat(session).isNotNull();

        // New request uses the session from the login request, no mock user attached.
        mockMvc.perform(get("/web/profile").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string("profile:alice"))
            .andExpect(authenticated().withUsername("alice"));
    }

    @Test
    void incorrectFormPasswordRedirectsToLoginError() throws Exception {
        mockMvc.perform(formLogin()
                .user("alice")
                .password("wrong"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"))
            .andExpect(unauthenticated());
    }
}
~~~

The success test checks **two independent stages**: the first request authenticates from form parameters; the subsequent request sends no password yet still gains access via the session. Retrieving the session from `MvcResult` avoids confusing it with another MockMvc request that does not automatically carry cookies/sessions from the previous request.

Checking `302` alone is not enough: failed form logins also typically return `302`. Also assert `authenticated()` or `unauthenticated()`, the redirect location, and the follow-up endpoint's content. If the application configures a custom `defaultSuccessUrl`, `successHandler`, `failureUrl`, or `failureHandler`, redirect expectations must match the real configuration.

### 4.2. Manual POST and CSRF

A form submitted by a browser is not automatically exempt from CSRF. With Spring Security's default CSRF, state-changing HTTP POSTs require a valid token. We should have a test confirming that requests missing the token are rejected:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;

@Test
void rawLoginPostRequiresCsrfToken() throws Exception {
    mockMvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "secret"))
        .andExpect(status().isForbidden());

    mockMvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "secret"))
        .andExpect(authenticated().withUsername("alice"));
}
~~~

The `with(csrf())` call creates a valid CSRF token for the test request. It **does not create a user**, authenticate on anyone's behalf, or replace the password. To test negative CSRF behavior more explicitly, you can use `with(csrf().useInvalidToken())` and expect 403.

Do not add `.csrf(csrf -> csrf.disable())` to configuration just to make login tests green. When CSRF is an application requirement, disabling it removes the very behavior that needs verification. Conversely, if an application intentionally excludes CSRF for specific stateless APIs, test expectations should reflect that configuration rather than mechanically demanding 403.

## 5. Testing Custom Endpoints Instead of Default `/login`

In real applications, the form submission URL, field names, and login page may differ from defaults. For example:

~~~java
http.formLogin(form -> form
    .loginPage("/signin")
    .loginProcessingUrl("/signin")
    .usernameParameter("email")
    .passwordParameter("passcode")
    .permitAll()
);
~~~

In that case, the test request must send to the exact URL and parameter names:

~~~java
mockMvc.perform(formLogin("/signin")
        .user("email", "alice")
        .password("passcode", "secret"))
    .andExpect(authenticated().withUsername("alice"));
~~~

`loginProcessingUrl` is the URL that the login filter processes when credentials are submitted. `loginPage` only defines the GET page displaying the form; if configured manually, the application must also provide the corresponding page or controller. Do not confuse testing that `GET /signin` returns HTML with testing whether `POST /signin` authenticates properly.

When changing configuration, also check common mistakes:

- POSTs to the old `/login` URL no longer pass through the login filter.
- Mismatched field names (`email` and `passcode` instead of `username`/`password`), causing authentication failure even with the right password value.
- Login succeeds, yet `successHandler` or cookie/session strategy causes subsequent requests to lose the identity.
- Preceding request matcher configuration blocks the login endpoint or routes it into a different filter chain.

## 6. Reading Signals Accurately from HTTP Responses

A trustworthy test observes both **authentication state** and **HTTP status**. The two do not always correspond one-to-one: 403 can also come from CSRF; 302 can represent both login success and failure.

| Request in Sample Config | Expectation | Explanation |
| --- | --- | --- |
| `GET /api/private`, no header, `Accept: application/json` | **401** | No credentials supplied |
| `GET /api/private`, Basic `alice:wrong` | **401** | Wrong password, unauthenticated |
| `GET /api/private`, Basic `alice:secret` | **200** | Authenticated properly and authorized |
| `GET /api/admin`, Basic `alice:secret` | **403** | Alice is logged in but lacks `ROLE_ADMIN` |
| `GET /api/admin`, Basic `admin:admin-pass` | **200** | Has `ADMIN` permission |
| `POST /login`, wrong password, valid CSRF | **302** to `/login?error` | Form login redirects via failure handler |
| `POST /login`, right password, valid CSRF | **302** to success target | Login complete, session can be saved |
| Manual `POST /login`, missing CSRF | **403** | CSRF filter rejects before processing login |
| `GET /web/profile` using session from successful login | **200** | Authentication preserved across next request |

These outcomes depend on the **sample configuration**. For instance, a REST API with a JSON failure handler might return 401 instead of 302 on a wrong form password; an app with `oauth2ResourceServer()` enabled might return `WWW-Authenticate: Bearer ...`; a system with custom `exceptionHandling()` might redirect differently. Base assertions on the behavior committed to by the application.

For HTTP Basic, you can also assert the challenge header:

~~~java
mockMvc.perform(get("/api/private")
        .accept(org.springframework.http.MediaType.APPLICATION_JSON))
    .andExpect(status().isUnauthorized())
    .andExpect(header().exists(
        org.springframework.http.HttpHeaders.WWW_AUTHENTICATE
    ));
~~~

This assertion is especially useful when verifying an API requires clients to supply credentials, though the specific value/realm of `WWW-Authenticate` depends on the application's entry point configuration.

## 7. Why Should Tests with `@WithMockUser` Still Be Kept?

You should not eliminate all tests that use mock principals. They serve a different layer in a testing strategy:

~~~java
@Test
@WithMockUser(username = "alice", roles = "USER")
void userCannotOpenAdminPage() throws Exception {
    mockMvc.perform(get("/api/admin"))
        .andExpect(status().isForbidden());
}
~~~

This test asks: "Is a user with `ROLE_USER` blocked from an `ADMIN` resource?" It does not need to depend on passwords, login forms, headers, or `UserDetailsService` configuration. As a result, it runs fast and focuses purely on access control checks.

Meanwhile:

~~~java
@Test
void wrongPasswordDoesNotCreateAuthenticatedUser() throws Exception {
    mockMvc.perform(get("/api/private")
            .accept(MediaType.APPLICATION_JSON)
            .with(httpBasic("alice", "incorrect")))
        .andExpect(status().isUnauthorized())
        .andExpect(unauthenticated());
}
~~~

The second test answers a different question: "Does Spring Security actually reject invalid credentials when a client sends them over HTTP?" That is something `@WithMockUser` cannot prove.

A balanced test suite typically combines:

1. **Unit/service tests:** test isolated `UserDetailsService` logic, user data setup, or business rules.
2. **Authorization tests:** use `@WithMockUser`, `with(user(...))`, and `with(jwt())` for fast, explicit permission checks independent of the login mechanism.
3. **HTTP authentication tests:** use `httpBasic()`, `formLogin()`, or real Bearer headers to test request filtering, credential handling, success/failure outcomes, and sessions.
4. **End-to-end tests (when needed):** run a real server and integrate with cookies, proxies, TLS, or IdPs to verify factors outside `MockMvc`'s scope.

## 8. Mistakes That Make Tests Look Right While Bypassing Security

### 8.1. Not Attaching the Spring Security Filter Chain to `MockMvc`

In a typical Boot app, `@SpringBootTest` + `@AutoConfigureMockMvc` registers the appropriate Servlet filters. If constructing `MockMvc` manually, integrate Spring Security:

~~~java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

Calling only `MockMvcBuilders.standaloneSetup(controller)` without adding the corresponding filters can invoke the controller directly, bypassing HTTP authentication. Likewise, `@AutoConfigureMockMvc(addFilters = false)` defeats tests of filter-based authentication. A minimal safety check is: that same endpoint must **reject requests carrying no credentials**.

### 8.2. Mixing a Mock Identity with a Password Test

The example below does not test a wrong password:

~~~java
mockMvc.perform(get("/api/private")
        .with(user("alice"))
        .header("Authorization", "Basic wrong-credentials"))
    .andExpect(status().isOk()); // Provides no proof of the authentication mechanism
~~~

The identity created by `user("alice")` makes the result hard to interpret. When testing real Basic/form login, let the header or form be the sole authentication source in the request; when testing authorization, use a mocked principal deliberately.

### 8.3. Confusing Login Success with HTTP 200

A successful `POST /login` by default typically returns a **302 redirect**, not 200. Forcing a test to demand 200 easily leads to misconfigured handlers or tests. Instead, assert authentication state and the redirect/response path specified by the application's contract.

### 8.4. Assuming Sessions Automatically Follow Across `perform()` Calls

Two `mockMvc.perform(...)` calls are two separate requests; they do not automatically share a browser session. With form login, capture `MockHttpSession` from the login response and pass it to the next request. With HTTP Basic, clients normally resend the header on every request; do not assume it maintains a session identically to form login.

### 8.5. Misconfigured Filter Chain or Security Disabled in Tests

With multiple `SecurityFilterChain` beans, matcher ordering decides which chain processes a request. If testing `/api/private` hits a chain configured only for form login, a headerless request may receive 302 instead of 401. If the test environment uses different config from production, verify which beans and profiles are actually active. Do not "fix" assertions by randomly changing status codes until tests pass.

### 8.6. Confusing a "Bearer Header" with a "Real Decoded JWT"

`with(jwt())` or `with(oauth2Login())` from `spring-security-test` mocks authentication for permission tests, just like `with(user())`. If a test needs to confirm `BearerTokenAuthenticationFilter` reads a real header and `JwtDecoder` processes the token, you must send an `Authorization: Bearer ...` header and configure an appropriate decoder/resource server. Never claim JWT signature verification was tested just because a `with(jwt())` test passed. This is the exact same layering principle as HTTP Basic and form login.

## 9. Designing a Meaningful Test Suite

Rather than having only one "happy path", select cases based on the risks of each mechanism:

| Scope | Positive Case | Negative Case | Evidence to Assert |
| --- | --- | --- | --- |
| HTTP Basic | Valid user/password | Wrong password, missing header, malformed header | 200/401, `authenticated()`, challenge header |
| Authorization after Basic | User with `ADMIN` accesses `/api/admin` | User with only `USER` | 200/403, role/identity |
| Form login | Valid username/password + CSRF | Wrong password, wrong parameter name | Authenticated/unauthenticated, redirect |
| CSRF | Valid POST with token | POST missing or invalid token | Success/403 |
| Session | Next request uses login session | Request without session | 200 or prompted to login |
| Multi-chain config | Request hits intended Basic/form chain | Wrong URL or chain matcher | Correct entry point and status |

Run cases with stable test accounts, passwords encoded per real configuration, and data independent of test execution order. When using a custom authentication provider, use controlled test providers or fixtures while ensuring tests still invoke the selected authentication mechanism.

**Completion criteria for the exercise:** A request without credentials is blocked; a valid Basic header is accepted and an invalid one is rejected; successful form login can maintain a session; a wrong password does not create an authenticated user; a POST missing CSRF is blocked by default; and a validly logged-in user still receives 403 when lacking permissions. These provide concrete proof that the application truly verifies HTTP credentials rather than accepting a pre-populated user in `SecurityContext`.
