# Successful Login vs. Failed Login with an Existing Session

In a Spring Security application using HTTP form login, a **failed** login request does not necessarily make all subsequent requests **unauthenticated**. If the browser is holding an HTTP session authenticated from an earlier login, a wrong-password attempt may be rejected while access from the old session remains valid. Tests must distinguish the outcome of the **new login attempt** from the authentication state **previously stored in the session**.

This lesson focuses on Spring Security on the **Servlet stack**, tested with **MockMvc** and **spring-security-test**. It is a classic case in the **HTTP Login** chapter of the **SPRING_SECURITY_TESTING** module: verifying real authentication, endpoint protection, and session behavior using HTTP requests that travel through the security filter chain.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish successful login, wrong-password login on a new session, and wrong-password login on an already-authenticated session.
- Explain the different roles of the HTTP response, the current request's SecurityContext, and the SecurityContext stored in HttpSession.
- Use MockMvc to send POST /login with valid CSRF, retain and reuse MockHttpSession, and access a protected resource.
- Write assertions matching the application's **session policy**: keeping the old session or actively invalidating it upon failed login.
- Recognize checks that can produce misleading results, such as asserting only status 302 or using @WithMockUser in place of the real login flow.

## 2. Three Scenarios to Test Separately

Suppose Alice has a valid account, endpoint /private requires login, and the application uses Spring Security's default form login.

| Scenario | Request Sent | Login Attempt Result | Subsequent Access to /private |
| --- | --- | --- | --- |
| A. Valid login | POST /login with correct password | Succeeds; Alice's Authentication created | Allowed with authenticated session |
| B. Wrong login, initially unauthenticated session | POST /login with wrong password | Fails; no valid login session created | Redirected to login page per form login configuration |
| C. Wrong login **on Alice's already-authenticated session** | POST /login with wrong password carrying old session cookie | New attempt fails | **Depends on session policy**; illustrative config below still allows access |

Scenario C is the key focus. A POST redirected to /login?error does not prove the user lost the previous session's access. Conversely, a successful GET /private after a wrong POST **does not prove** the wrong password was accepted: access may come from the earlier valid authentication.

### Where Is Authentication State Stored?

With the typical Servlet mechanism that stores SecurityContext in HttpSession:

1. Before handling a request, Spring Security can load the SecurityContext stored in the session into the current request context.
2. When POST /login authenticates **successfully**, the login filter sets the new Authentication; the SecurityContext repository persists the authentication state for future requests. Session fixation protection strategies may change the session ID.
3. When POST /login authentication **fails**, the filter clears the SecurityContext associated with the current attempt and invokes the failure handler. This **is not synonymous** with deleting the SecurityContext stored in HttpSession or invalidating the entire old session.
4. On the next GET /private, if HttpSession still holds the old SecurityContext and the application has not invalidated it, Spring Security can reload the valid Authentication from that session.

~~~text
Session S authenticated as Alice
    |
    +-- GET /private ----------------------> 200 OK (Alice)
    |
    +-- POST /login (wrong password) ------> 302 /login?error
    |                                        new attempt is rejected
    |
    +-- GET /private, still using S -------> 200 OK (Alice)
                                             if old session is kept
~~~

Note: this is observable behavior with this lesson's **sample configuration**. An application with a custom failure handler, a session invalidation policy, or a different SecurityContext storage mechanism may yield a different result; tests must reflect the intended rule of your own application.

## 3. Setting Up a Minimal Servlet Application

For a Spring Boot Servlet project, the corresponding dependencies are required:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

Assume the application already has a Spring Boot main class and scans the two classes below. The configuration uses the default login page and POST /login processing URL; /private requires authentication.

~~~java
@Configuration
@EnableWebSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login").permitAll()
                .requestMatchers("/private").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    UserDetailsService users() {
        UserDetails alice = User.withUsername("alice")
            .password("{noop}correct-horse")
            .roles("USER")
            .build();
        return new InMemoryUserDetailsManager(alice);
    }
}

@RestController
class PrivateController {

    @GetMapping("/private")
    String privatePage() {
        return "secret";
    }
}
~~~

Main imports for the configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
~~~

`{noop}` password encoding is solely for test examples with fixed data. In real applications, use an appropriate PasswordEncoder such as BCrypt.

## 4. MockMvc Test Suite Across the Three Scenarios

Place the test class in a package scanned by the Spring Boot application. Use @SpringBootTest and @AutoConfigureMockMvc to run the real SecurityFilterChain and MVC components. Each check sends HTTP requests through the security filters; do not pre-attach an identity with @WithMockUser.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class HttpLoginSessionTests {

    @Autowired
    MockMvc mvc;

    @Test
    void validCredentialsCreateAnAuthenticatedSession() throws Exception {
        MockHttpSession session = loginSuccessfully();

        mvc.perform(get("/private").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string("secret"));
    }

    @Test
    void wrongPasswordOnAnonymousSessionDoesNotGrantAccess()
            throws Exception {
        MockHttpSession anonymousSession = new MockHttpSession();

        mvc.perform(post("/login")
                .session(anonymousSession)
                .with(csrf())
                .param("username", "alice")
                .param("password", "incorrect"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"))
            .andExpect(unauthenticated());

        mvc.perform(get("/private").session(anonymousSession))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void wrongPasswordDoesNotAutomaticallyDestroyOldLogin()
            throws Exception {
        MockHttpSession oldSession = loginSuccessfully();

        // Prove the old session was already authenticated before the failed attempt.
        mvc.perform(get("/private").session(oldSession))
            .andExpect(status().isOk());

        // New login attempt fails.
        mvc.perform(post("/login")
                .session(oldSession)
                .with(csrf())
                .param("username", "alice")
                .param("password", "incorrect"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"));

        // Illustrative default configuration still accepts the old login session.
        mvc.perform(get("/private").session(oldSession))
            .andExpect(status().isOk())
            .andExpect(content().string("secret"));
    }

    private MockHttpSession loginSuccessfully() throws Exception {
        MvcResult result = mvc.perform(post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "correct-horse"))
            .andExpect(status().is3xxRedirection())
            .andExpect(authenticated().withUsername("alice"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) result.getRequest().getSession(false);
        assertThat(session).isNotNull();
        return session;
    }
}
~~~

**Why must the exact oldSession be reused?** With MockMvc, each perform call is an independent request. If you omit .session(oldSession), the final GET will not carry the authenticated state; the test would no longer test the old-session scenario. Always capture the session **after successful login**, because Spring Security may change the session ID during authentication.

**Why does POST /login need .with(csrf())?** Spring Security typically enables CSRF protection for state-changing requests. Without a token, POST can be blocked with 403 before UsernamePasswordAuthenticationFilter checks the password. In that case the test measures CSRF, not a failed login. You can use spring-security-test's formLogin() helper for login flows; the example deliberately uses post() and csrf() to show the parameters and session clearly.

**Why not just assert unauthenticated() after a failed attempt on an old session?** The state of a failed request differs from the authentication state that the next request reloads from the session. The goal of the third case is to verify access **after** the failed login event, so the clearest measurement is GET /private with the same MockHttpSession.

## 5. What If the Business Requirement Is to Invalidate the Old Session on Wrong Input?

There are two valid policies depending on the product:

| Policy | Desired Behavior | Decisive Assertion |
| --- | --- | --- |
| Keep logged-in session | A failed re-login attempt does not log Alice out automatically | After failed POST, GET /private with old session still returns 200 |
| Invalidate session on failed login | A failed re-login attempt revokes access from the previous session | Old session is invalidated; subsequent GET no longer has access |

If the requirement is the second policy, the application must **enforce** it in its security configuration. For example, with Servlet form login you can declare a failure handler that actively invalidates HttpSession:

~~~java
.formLogin(form -> form.failureHandler((request, response, error) -> {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    response.sendRedirect(request.getContextPath() + "/login?error");
}))
~~~

In this snippet, HttpSession is of type jakarta.servlet.http.HttpSession. The failure handler replaces default failure handling; depending on the product, you may need to add error display, logging, or appropriate routing policy. Never assume Spring Security automatically invalidates the session on every wrong password.

With a session-invalidation policy, a typical test is:

~~~java
MockHttpSession oldSession = loginSuccessfully();

mvc.perform(post("/login")
        .session(oldSession)
        .with(csrf())
        .param("username", "alice")
        .param("password", "incorrect"))
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrl("/login?error"));

assertThat(oldSession.isInvalid()).isTrue();

// New request no longer has a valid authenticated session.
mvc.perform(get("/private"))
    .andExpect(status().is3xxRedirection());
~~~

Do not reuse an invalidated MockHttpSession object to simulate a valid session. In a real system, a cookie carrying the old session ID also cannot restore a session that has been invalidated server-side.

## 6. Common Misconceptions

| Observation During Test Run | What Actually Needs Checking |
| --- | --- |
| POST /login returns 302 | Where does it redirect? Success or /login?error? Is there a new Authentication? |
| POST /login returns 403 | Is the CSRF token valid? Did the request even reach the login filter? |
| After wrong password, GET /private is still 200 | Did the request carry a previously authenticated session? Does policy require invalidating it? |
| Correct login yet GET /admin returns 403 | Does the authenticated account have the required authority/role to access the endpoint? |
| Test with @WithMockUser still reaches /private | The annotation created a mocked identity for the test; it never tested username, password, or the login filter |
| Each isolated perform() test passes | It may not have verified the lifecycle of **the same session** across multiple requests |

Separate the concepts of HTTP status, authentication, and authorization: 302 can be a login redirect or an error redirect; 401 typically appears with other entry point mechanisms like HTTP Basic/Bearer; 403 can come from CSRF or missing permissions. A single status code is not enough to infer the state of HttpSession.

## 7. Connection to Reactive and JWT/OAuth2

For **Reactive**, use WebTestClient and the corresponding WebFlux Security configuration. Keep the WebSession cookie/session across requests when testing a real login flow. `mutateWith(mockUser(...))` is useful for simulating an authenticated user, yet likewise does not replace testing POST login and session behavior.

For **stateless** APIs using JWT Bearer tokens, an old access token can remain valid after a user sends wrong credentials in another attempt, unless a separate token revocation or session state mechanism exists. In that case, test the token sent in the Authorization header and the system's revocation policy; do not infer results from HttpSession.

## 8. Self-Practice

1. Keep the sample configuration and add an assertion that /private redirects when accessed from a new unauthenticated MockHttpSession. Compare with the same endpoint using the session obtained from successful login.
2. Change the password in the second POST to an invalid value while keeping oldSession. Explain why redirecting to /login?error and GET /private = 200 can both be true.
3. Add a session-invalidating failure handler. Update the third case's assertions to reflect the new policy and check oldSession.isInvalid().
4. Try removing .with(csrf()) from the POST. Observe the response and explain why a 403 result does not prove the wrong password was processed.
5. Add an endpoint restricted to ROLE_ADMIN. Verify that Alice can be validly authenticated yet still receive 403 due to missing permissions; distinguish this conclusion from an authentication failure.

**Key takeaway:** When testing HTTP login, ask two questions at the same time: **did this credential attempt succeed or fail?** and **which session will be used on the next request?** Only by testing both do we accurately observe the behavior enforced by Spring Security and the application's policy.
