# Logging In and Accessing Protected Resources with the Same Session

## 1. The Scenario to Verify

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, an important behavior of a Servlet application is: **logging in successfully once, then accessing a protected resource on a subsequent request using the same HTTP session**.

For example, an account management application lets user **alice** submit login credentials to `POST /login`. After successful authentication, the browser visits `GET /api/profile` and receives alice's data. The user does not have to resend the password in the GET request because the login state has been stored in the server-side session.

This lesson walks through testing *that entire journey* using **MockMvc** and **spring-security-test** in a **Spring MVC (Servlet)** application. The verification goals include:

- An unauthenticated request cannot read the protected resource.
- A valid login request establishes authenticated state in the session.
- A subsequent request using the **exact same session** receives data for the logged-in user.
- A request without that session, or using someone else's session, does not inherit the identity.
- A logged-in user who lacks the required authority is still denied.
- Logging out destroys the login session; a new request must authenticate again.

This differs from testing a controller running with `@WithMockUser`. **`@WithMockUser` provides a simulated identity for the test**, whereas this lesson proves that the application actually processed credentials, saved the SecurityContext, and restored the Authentication for a new request.

## 2. The Journey from Login to a Protected Resource

With Spring Security's form login and session handling, the typical sequence of events is:

1. The client sends `POST /login` containing username, password, and a CSRF token if CSRF is enabled.
2. Spring Security's authentication filter checks the credentials. If valid, an `Authentication` is placed into the `SecurityContext`.
3. The authentication component saves the `SecurityContext` using the appropriate `SecurityContextRepository`. In a stateful configuration, the context can be stored in the `HttpSession`.
4. The client sends a new request using the same session; Spring Security reloads the context before handling authorization.
5. Access to the endpoint is granted if the Authentication is valid and satisfies the authorization rules.

~~~mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc test
    participant F as Spring Security
    participant S as MockHttpSession
    participant P as GET /api/profile
    T->>F: POST /login + username/password + CSRF
    F->>F: Authenticate alice
    F->>S: Save SecurityContext
    F-->>T: 3xx redirect
    T->>S: Retrieve session from login request
    T->>F: GET /api/profile + .session(session)
    F->>S: Load SecurityContext
    F->>P: Dispatch authenticated request
    P-->>T: 200 OK, body "alice"
~~~

**The indicator of success is not just a redirect response on login.** Form login returns a redirect on both successful and failed logins, though the redirect target differs. The test must follow up with a request using the logged-in session and verify the returned identity.

### What Does "Same Session" Mean in MockMvc?

Real browsers typically store a `JSESSIONID` cookie and send it back so the server identifies the session. In MockMvc, we can directly pass the **`MockHttpSession`** object from the first request to the next request using:

~~~java
MvcResult loginResult = mockMvc.perform(/* POST /login ... */)
        .andReturn();

MockHttpSession session =
        (MockHttpSession) loginResult.getRequest().getSession(false);

mockMvc.perform(get("/api/profile").session(session));
~~~

`getSession(false)` means: retrieve an existing session, **do not automatically create a new session** if none exists. `.session(session)` attaches the same session object to the simulated request. Two independent `mockMvc.perform(...)` calls will **not automatically share a session** like a cookie-managing browser.

## 3. Setting Up the Sample Application

The illustrative example targets **Spring Boot 3.x / Spring Security 6.x**, **JUnit 5**, and a **Servlet** application. Add the corresponding dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

If using Maven, add `org.springframework.security:spring-security-test` with `test` scope. Use the version selected by Spring Boot's dependency management unless the project requires otherwise.

### 3.1. Security Configuration

The sample application has two accounts: **alice** with role `USER`, and **manager** with role `ADMIN`. The profile endpoint requires authentication; the admin endpoint requires role `ADMIN`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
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
                .requestMatchers("/api/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
            );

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
            User.withUsername("manager")
                .password(encoder.encode("admin-secret"))
                .roles("ADMIN")
                .build()
        );
    }
}
~~~

`formLogin(Customizer.withDefaults())` enables the default form login flow, where **`POST /login`** accepts the two parameters `username` and `password`. `logout(Customizer.withDefaults())` uses the default logout flow, typically **`POST /logout`** when CSRF is enabled.

`SessionCreationPolicy.IF_REQUIRED` allows creating a session when security components need one. In this example, form login and the default repository can maintain the SecurityContext across requests. Having a session does not automatically mean authentication succeeded: a failed request can still create a session for another purpose, such as a CSRF token or saved request.

Sample account data is for testing purposes only. Production applications need an appropriate user store and credential management policy.

### 3.2. Two Protected Resources

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/api/profile")
    String profile(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-only";
    }
}
~~~

An unauthenticated request to `/api/profile` or `/api/admin` is blocked by Spring Security. With default form login, unauthenticated requests typically get a **302 redirect** to `/login`; an authenticated user missing `ROLE_ADMIN` typically receives **403 Forbidden**.

## 4. End-to-End Test: Log In Then Access Using the Same Session

The test suite below uses **`@SpringBootTest`** and **`@AutoConfigureMockMvc`** to load the application's security configuration, filters, and controllers. Place the test in a package scanned by Spring Boot, or configure the application context appropriately.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class LoginThenUseSessionTest {

    @Autowired
    MockMvc mockMvc;

    private MockHttpSession login(String username, String password)
            throws Exception {
        MvcResult result = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", username)
                    .param("password", password))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) result.getRequest().getSession(false);

        assertThat(session).isNotNull();

        Object value = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(value).isInstanceOf(SecurityContext.class);

        SecurityContext context = (SecurityContext) value;
        assertThat(context.getAuthentication()).isNotNull();
        assertThat(context.getAuthentication().isAuthenticated()).isTrue();
        assertThat(context.getAuthentication().getName())
                .isEqualTo(username);

        return session;
    }

    @Test
    void loginThenReadProfileWithSameSession() throws Exception {
        MockHttpSession session = login("alice", "secret");

        mockMvc.perform(get("/api/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        // Another independent request also uses that same session.
        mockMvc.perform(get("/api/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void protectedResourceRequiresLogin() throws Exception {
        mockMvc.perform(get("/api/profile"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void loginDoesNotAuthenticateAnUnrelatedRequest() throws Exception {
        login("alice", "secret");

        // Does not attach the session from the previous login.
        mockMvc.perform(get("/api/profile"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void authenticatedUserWithoutAdminRoleIsForbidden() throws Exception {
        MockHttpSession session = login("alice", "secret");

        mockMvc.perform(get("/api/admin").session(session))
                .andExpect(status().isForbidden());
    }

    @Test
    void adminCanUseProtectedResourceInOwnSession() throws Exception {
        MockHttpSession session = login("manager", "admin-secret");

        mockMvc.perform(get("/api/admin").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("admin-only"));
    }

    @Test
    void invalidPasswordDoesNotGrantAccess() throws Exception {
        MvcResult failedLogin = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "incorrect"))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/login?error"))
                .andReturn();

        // A session may still exist due to CSRF; that is not proof of login.
        MockHttpSession session = (MockHttpSession)
                failedLogin.getRequest().getSession(false);

        if (session != null) {
            mockMvc.perform(get("/api/profile").session(session))
                    .andExpect(status().is3xxRedirection());
        } else {
            mockMvc.perform(get("/api/profile"))
                    .andExpect(status().is3xxRedirection());
        }
    }

    @Test
    void logoutEndsTheAuthenticatedSession() throws Exception {
        MockHttpSession session = login("alice", "secret");

        mockMvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
                .andExpect(status().is3xxRedirection());

        assertThat(session.isInvalid()).isTrue();

        // A new request after logout does not have the old login session.
        mockMvc.perform(get("/api/profile"))
                .andExpect(status().is3xxRedirection());
    }
}
~~~

**Note on redirects:** with default form login, unauthenticated requests are typically redirected to the login page. The test above checks for a 3xx response so it does not depend on how the application formats the redirect URL. If you need to check the exact destination, assert the Location header value according to your actual configuration.

### 4.1. What Proves That Login Succeeded?

The `login(...)` helper checks two layers of signals:

1. The response from form login is a redirect, which is the standard behavior after authentication.
2. **The session contains a `SecurityContext` with an authenticated Authentication and the expected username**.

Because a redirect can occur even when the password is wrong, the second assertion distinguishes the outcomes. Afterwards, the main test proceeds to call the endpoint using the same session to verify user-facing behavior.

In the default configuration based on `HttpSessionSecurityContextRepository`, the `SPRING_SECURITY_CONTEXT_KEY` key lets you inspect the stored data directly. If the application uses a custom repository, the key or storage mechanism may differ; in that case, prefer asserting the behavior of the subsequent request rather than coupling the test to internal storage details.

### 4.2. Why Call `getSession(false)`?

If you call `getSession()` with no arguments, the Servlet API can create a new session when none exists. Such a test could mistakenly conclude that login saved state when the session was just created by the read operation. `getSession(false)` does not create a new session, making it suitable for verifying a stateful login flow.

Retrieve the session **after** login processing finishes. Spring Security can change the session ID to mitigate session fixation risks. Do not hold onto a pre-login session ID and assume that ID remains unchanged in every configuration.

### 4.3. What Does `.session(session)` Verify?

The snippet:

~~~java
MockHttpSession session = login("alice", "secret");

mockMvc.perform(get("/api/profile").session(session))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
~~~

verifies that a new request can reuse the identity saved in the session. Conversely:

~~~java
login("alice", "secret");

mockMvc.perform(get("/api/profile"))
        .andExpect(status().is3xxRedirection());
~~~

shows that two `perform` calls do not automatically share a login session. A test using a **real session produced by login** has different value than constructing a `MockHttpSession` and populating arbitrary attributes manually.

## 5. Adding Authorization Requirements After Login

Successful login does not mean the user can access every resource. In the sample configuration:

- `/api/profile` requires **authenticated()**, so both alice and manager can read the profile for their respective request.
- `/api/admin` requires **hasRole("ADMIN")**, which Spring Security matches against the **ROLE_ADMIN** authority.

Because alice only has `ROLE_USER`, a request to `/api/admin`—even with alice's valid session—returns **403 Forbidden**. This is an **authorization failure**, not a session failure. Using manager's session, this resource returns **200 OK**.

### Test Matrix

| Scenario | State in Request | Expected Outcome in Example |
| --- | --- | --- |
| GET /api/profile before login | Unauthenticated | **302** to login page |
| POST /login, alice/secret | Auth succeeds, saved to session | Redirect; session has SecurityContext |
| GET /api/profile + alice's session | Authenticated with ROLE_USER | **200**, body `alice` |
| GET /api/profile without passing old session | Unauthenticated | **302** to login page |
| GET /api/admin + alice's session | Authenticated, missing ROLE_ADMIN | **403** |
| GET /api/admin + manager's session | Authenticated, has ROLE_ADMIN | **200**, body `admin-only` |
| POST /login with wrong password | Authentication fails | Redirect to `/login?error`; cannot access profile |
| POST /logout + session and CSRF | Logs out of existing session | Redirect; session invalid |

These status codes correspond to the **sample configuration using form login**. Applications using HTTP Basic, bearer tokens, or custom entry points may return 401/403 or JSON responses. Do not impose a single status code across all Spring Security configurations.

## 6. Common Ways Tests Go Wrong

### 6.1. POST Returns 403 Due to Missing CSRF

Spring Security enables CSRF protection by default for state-changing operations. With the sample form login and logout, tests use:

~~~java
mockMvc.perform(post("/login")
        .with(csrf())
        .param("username", "alice")
        .param("password", "secret"));

mockMvc.perform(post("/logout")
        .session(session)
        .with(csrf()));
~~~

If `.with(csrf())` is omitted, the request can be blocked with **403** before the authentication filter inspects username and password. Do not infer a wrong password from this error alone.

### 6.2. Bypassing Filters Causes Tests to Return 200 Incorrectly

`@AutoConfigureMockMvc` registers the application context's filters by default. If you configure `@AutoConfigureMockMvc(addFilters = false)` or build MockMvc manually without the SecurityFilterChain, controllers can receive unprotected requests. In that case, `200 OK` does not prove a valid login session exists.

With `MockMvcBuilders.webAppContextSetup(applicationContext)`, you can use `.apply(springSecurity())` from `SecurityMockMvcConfigurers` to integrate Spring Security in a manual setup.

### 6.3. `@WithMockUser` Masks the Login Step

~~~java
@WithMockUser(username = "alice", roles = "USER")
@Test
void profileAcceptsMockIdentity() throws Exception {
    mockMvc.perform(get("/api/profile"))
            .andExpect(status().isOk());
}
~~~

This test is useful when you only need to verify authorization for an existing principal. It **does not** submit credentials via `POST /login`, nor does it prove that Authentication is persisted and reloaded via a session. When the goal is the login-then-access journey, use two separate HTTP requests sharing the same `MockHttpSession`.

### 6.4. Creating a New Session Does Not Mean Logged In

~~~java
MockHttpSession empty = new MockHttpSession();

mockMvc.perform(get("/api/profile").session(empty))
        .andExpect(status().is3xxRedirection());
~~~

An empty session has no authenticated SecurityContext. Likewise, a session containing an application data attribute such as `cartId` does not prove login. Tests must authenticate through the filter and verify the protected request.

### 6.5. Do Not Reuse an Invalidated Session

Default logout typically invalidates the current session. After checking `session.isInvalid()`, you should not continue passing that invalidated object as if it were a valid session. To simulate a user returning after logout, issue a new request **without the old session** or with a fresh, unauthenticated session.

### 6.6. Do Not Confuse Session-Based with Stateless

For APIs configured with `SessionCreationPolicy.STATELESS` and a non-session repository, each request must provide its own authentication, such as `Authorization: Bearer ...` or HTTP Basic credentials. In that setup, a second request without a token/credentials must not inherit the previous request's authentication.

**MockHttpSession** belongs to Spring Test for the **Servlet** stack. For Spring WebFlux (Reactive) applications, tests typically use **WebTestClient**, **WebSession**, and Reactive security utilities. Do not apply MockMvc examples verbatim to WebFlux.

## 7. Test Scope and Practice Exercises

MockMvc processes requests within a Servlet application without opening a real HTTP server. Passing `MockHttpSession` helps test security context and rules inside the application, but does not verify all aspects of browser cookie storage, `Secure`/`SameSite` flags, load balancers, distributed session stores, or real-world timeouts. Those requirements need integration tests run against the corresponding server and infrastructure.

To practice, extend the example in sequence:

1. Run the `loginThenReadProfileWithSameSession` test, then remove `.session(session)` from the GET request; explain why the second request no longer sees alice.
2. Replace the login password with an incorrect string, check the `/login?error` response, and confirm that the session cannot access `/api/profile`.
3. Log in with both alice and manager accounts, keeping two separate sessions. Call `/api/profile` with each session to ensure identities are not mixed.
4. Keep alice's session but call `/api/admin`. Compare **403 due to missing authority** with **302 due to not being logged in**.
5. Run `POST /logout` with a CSRF token; verify the session is invalid and try a new request without the old session.
6. Switch the application to stateless mode; predict and verify how behavior changes when GET carries no credentials.

A reliable test must prove both parts: **login actually succeeded** and **the subsequent request accesses the protected resource using that exact logged-in session**. From there, cases with no session, insufficient authorities, and logout ensure the application denies access according to policy.
