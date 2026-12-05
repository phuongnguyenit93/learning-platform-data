# Using MockHttpSession to Test Servlet Session Continuation

## 1. The Problem: Log In on the First Request, Access on the Next Request

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, an essential test is verifying that a logged-in user can continue accessing resources in subsequent requests. This is the practical side of verifying authentication, authorization, and HTTP protection with **spring-security-test** in a Servlet application.

Suppose user **alice** logs in using form login. The login request returns a redirect and the server stores authentication state in an HTTP session. Next, the client sends **GET /api/me** with the same session. The endpoint must recognize alice without requiring the password again.

When testing with **MockMvc**, there is no real browser managing cookies automatically. We need to obtain the **MockHttpSession** after logging in and pass it to the next request using **.session(session)**. If this step is omitted, the second request may be treated as unauthenticated even though the first request succeeded.

After this lesson, you will be able to:

- Create, retrieve, and reuse a **MockHttpSession** across multiple MockMvc calls.
- Verify that a SecurityContext is actually attached to the session after form login.
- Write tests for three scenarios: **same session**, **different session**, and **logged out**.
- Distinguish session continuation testing from authorization testing with **@WithMockUser**.
- Recognize the limits of MockHttpSession with stateless systems, Reactive applications, and real HTTP deployments.

## 2. What Does MockHttpSession Simulate?

**HttpSession** is where a Servlet application stores server-side state. A typical browser retains a cookie such as **JSESSIONID** and sends it back on subsequent requests, allowing the server to look up the right session.

**MockHttpSession** is the test implementation in the **spring-test** library. It simulates HttpSession operations such as **getAttribute**, **setAttribute**, **getId**, **invalidate**, and **isInvalid**. Passing the same MockHttpSession object into multiple MockMvc requests allows those requests to share session state in the test environment.

Commonly used operations:

| Operation | Meaning When Testing |
| --- | --- |
| **new MockHttpSession()** | Creates an independent mock session |
| **result.getRequest().getSession(false)** | Retrieves the existing session after a request runs; does not create a session just to read it |
| **.session(session)** | Passes the session into a new MockMvc request |
| **session.getAttribute(name)** | Inspects server-side data stored in the session |
| **session.setAttribute(name, value)** | Prepares a session attribute for a test scenario |
| **session.invalidate()** | Invalidates the mock session |
| **session.isInvalid()** | Checks whether the session has been invalidated |

A brief example showing how state is passed:

~~~java
MockHttpSession session = new MockHttpSession();
session.setAttribute("cartId", "CART-123");

mockMvc.perform(get("/api/me").session(session));
~~~

This snippet only illustrates passing a session into a request. **Adding a cartId attribute does not authenticate the user**. To test login continuation, we need a real login step that goes through Spring Security and creates a valid SecurityContext.

### How Is SecurityContext Stored in the Session?

In a configuration that uses HTTP sessions, Spring Security can store a **SecurityContext** containing an **Authentication** under the key defined by **HttpSessionSecurityContextRepository**, typically **SPRING_SECURITY_CONTEXT**. When a subsequent request reuses that session, the security mechanism can read that SecurityContext to restore the identity.

~~~mermaid
sequenceDiagram
    participant T as MockMvc test
    participant L as POST /login
    participant S as MockHttpSession
    participant G as GET /api/me
    T->>L: username + password + CSRF
    L->>S: Save alice's SecurityContext
    L-->>T: Redirect, request has session
    T->>S: Retrieve getSession(false)
    T->>G: .session(session)
    G->>S: Read SecurityContext
    G-->>T: 200 OK, body alice
~~~

**Core point:** SecurityContextHolder only provides the context for the current request. Whether a subsequent request remains logged in depends on the mechanism that persists and restores the SecurityContext. In Spring Security 6, custom authentication flows usually must save the context explicitly via SecurityContextRepository; standard form login already integrates this mechanism.

## 3. Sample Servlet Application for Testing

The following example uses **Spring Boot 3.x**, **Spring Security 6.x**, **JUnit 5**, **MockMvc**, **AssertJ**, and **spring-security-test**. Typical dependencies needed:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

If the project uses Maven, add the **org.springframework.security:spring-security-test** artifact with **test** scope. Let Spring Boot's dependency management align the dependency versions.

### 3.1. Login, Session, and Logout Configuration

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
                .requestMatchers("/api/me").authenticated()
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
            User.withUsername("bob")
                .password(encoder.encode("bob-secret"))
                .roles("USER")
                .build()
        );
    }
}
~~~

In this configuration:

- **POST /login** is handled by Spring Security using default form login, with the two parameters **username** and **password**.
- **GET /api/me** requires an authenticated user.
- **POST /logout** handles logout; by default Spring Security can invalidate the HTTP session and clear the SecurityContext.
- **SessionCreationPolicy.IF_REQUIRED** allows Spring Security to create a session when needed.
- CSRF protection remains enabled by default, so POST requests in this lesson will use **.with(csrf())**.

These two accounts are for example purposes only. Do not include sample passwords in real deployment environments.

### 3.2. Endpoint Returning the Username

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @GetMapping("/api/me")
    String currentUser(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

When the SecurityContext is properly loaded from the session, the controller returns **alice** or **bob**. If the request is unauthenticated, Spring Security blocks access before the controller runs. With default **formLogin**, the result is usually a redirect to the login page rather than the **401** status code of HTTP Basic.

## 4. Complete Test: Preserving the Session Across Multiple Requests

The following test suite lives in the test sources of the Spring Boot application that has the configuration and controller from section 3:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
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
class ServletSessionContinuationTest {

    @Autowired
    MockMvc mockMvc;

    private MockHttpSession loginAs(String username, String password)
            throws Exception {
        MvcResult result = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", username)
                    .param("password", password))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        // Retrieve the session AFTER login, because Spring Security may change the session ID.
        MockHttpSession session =
                (MockHttpSession) result.getRequest().getSession(false);
        assertThat(session).isNotNull();

        Object saved = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(saved).isInstanceOf(SecurityContext.class);

        SecurityContext context = (SecurityContext) saved;
        assertThat(context.getAuthentication()).isNotNull();
        assertThat(context.getAuthentication().getName()).isEqualTo(username);
        return session;
    }

    @Test
    void sameSession_preservesAuthenticatedUser() throws Exception {
        MockHttpSession aliceSession = loginAs("alice", "secret");

        mockMvc.perform(get("/api/me").session(aliceSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        // The same session can be reused in yet another subsequent request.
        mockMvc.perform(get("/api/me").session(aliceSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void withoutSession_cannotReusePreviousLogin() throws Exception {
        loginAs("alice", "secret");

        // MockMvc does not automatically remember the session from a previous perform().
        mockMvc.perform(get("/api/me"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void anotherSession_doesNotInheritAliceIdentity() throws Exception {
        MockHttpSession aliceSession = loginAs("alice", "secret");
        MockHttpSession freshSession = new MockHttpSession();

        mockMvc.perform(get("/api/me").session(freshSession))
                .andExpect(status().is3xxRedirection());

        mockMvc.perform(get("/api/me").session(aliceSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void sessionsOfTwoUsersRemainIndependent() throws Exception {
        MockHttpSession aliceSession = loginAs("alice", "secret");
        MockHttpSession bobSession = loginAs("bob", "bob-secret");

        mockMvc.perform(get("/api/me").session(aliceSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        mockMvc.perform(get("/api/me").session(bobSession))
                .andExpect(status().isOk())
                .andExpect(content().string("bob"));
    }

    @Test
    void logout_invalidatesTheSession() throws Exception {
        MockHttpSession aliceSession = loginAs("alice", "secret");

        mockMvc.perform(post("/logout")
                    .session(aliceSession)
                    .with(csrf()))
                .andExpect(status().is3xxRedirection());

        assertThat(aliceSession.isInvalid()).isTrue();

        // An independent request after logout must re-authenticate.
        mockMvc.perform(get("/api/me"))
                .andExpect(status().is3xxRedirection());
    }
}
~~~

### Step-by-Step Explanation

**Step 1 – Log in through SecurityFilterChain.** **post("/login")** with the username/password parameters sends the request through the real authentication filter. When successful, the form login mechanism can save the Authentication into the SecurityContext and bind the SecurityContext to the session.

**Step 2 – Retrieve the session with getSession(false).** Passing **false** is meaningful: reading does not create an empty session that would mask an error. If the result is **null** in the sample configuration, login may have failed, no session storage mechanism is active, or the configuration differs from expectations.

**Step 3 – Inspect the SecurityContext in the session.** The test reads the **SPRING_SECURITY_CONTEXT_KEY** key to verify that the stored object contains the right principal. This assertion fits the sample configuration using an HttpSession-backed repository. If the application uses a custom repository or Spring Session with a distinct storage mechanism, you may need to assert via the behavior of the next request instead of inspecting the internal key.

**Step 4 – Pass the session to the next request.** **get("/api/me").session(aliceSession)** uses the exact post-login session. This is what makes the test prove continuation of the same Servlet session.

**Step 5 – Verify session isolation.** Requests without a session and requests using **new MockHttpSession()** must not receive alice's identity; conversely, alice's and bob's two sessions must return each session owner's respective name.

**Step 6 – Log out.** The logout request uses the logged-in session and a CSRF token. We verify that the session is invalidated. Do not reuse an invalidated MockHttpSession in a new request: an invalidated session object is not equivalent to a valid fresh client session.

## 5. Scenario and Expectation Matrix

| Precondition | Next Request | Expected with Sample Config | Meaning |
| --- | --- | --- | --- |
| Alice logs in successfully, session A | GET /api/me + session A | **200**, body **alice** | Identity is preserved |
| Alice logs in successfully, session A | GET /api/me, no session passed | **3xx** to login | MockMvc does not auto-retain sessions |
| Alice logs in successfully, session A | GET /api/me + fresh session B | **3xx** to login | Another session does not inherit identity |
| Alice logs in session A; Bob logs in session B | GET /api/me + A, then + B | **alice**, then **bob** | Each session's context is independent |
| Alice logs in session A then POST /logout | Check A.isInvalid() | **true** | The login session has been destroyed |

The **3xx** status code applies to the default form login flow in this example. If the application configures HTTP Basic, a JSON API, a custom authentication entry point, or an access-denied handler, the expected status may be **401/403** or another response. Tests must match the application's policy.

## 6. Testing Expired or Invalidated Sessions

You can use **MockHttpSession.invalidate()** to simulate a session that has been invalidated server-side. However, you should not try to pass that invalidated object to a new request and assert HTTP responses based on real container behavior. Instead, verify the behavior of a request using a **new, unauthenticated session**:

~~~java
@Test
void afterSessionInvalidation_newSessionMustLogInAgain() throws Exception {
    MockHttpSession expired = loginAs("alice", "secret");
    expired.invalidate();
    assertThat(expired.isInvalid()).isTrue();

    MockHttpSession fresh = new MockHttpSession();
    mockMvc.perform(get("/api/me").session(fresh))
            .andExpect(status().is3xxRedirection());
}
~~~

The test above confirms that authentication state from the old session does not spontaneously appear in a new session. It **does not prove all aspects** of how a servlet container handles an expired JSESSIONID cookie, actual timeout durations, or HTTP-level session fixation behavior. Those behaviors require integration testing appropriate to the container and deployment configuration if required in production.

### Do Not Assume the Session ID Before and After Login Is Always the Same

Spring Security includes protections against **session fixation**. Depending on configuration and the servlet container, the session ID may change during login. Therefore, the reliable approach is to **obtain the session after the login request completes**, as in the **loginAs(...)** helper, and use that session for the next request. Do not create a session before login and assume all attributes or the ID remain unchanged across every configuration.

### Application Attributes and Security Context Are Two Different Things

A session can hold application attributes such as a shopping cart, locale, or navigation info, while also holding the SecurityContext stored by Spring Security. A login continuation test must verify that **Authentication is restored and authorization works properly**. Merely checking that an arbitrary attribute still exists is not enough to prove security is working.

## 7. Common Testing Pitfalls

### 7.1. @WithMockUser Does Not Replace the Login and Session-Saving Step

The following example is useful when you want to test whether an endpoint accepts a user with the USER role:

~~~java
@WithMockUser(username = "alice", roles = "USER")
@Test
void authorizedMockUser_canReadProfile() throws Exception {
    mockMvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
}
~~~

The annotation requires importing **org.springframework.security.test.context.support.WithMockUser**. This is a test with a mocked identity. It **does not prove** that form login verified a password, that the SecurityContext was saved in HttpSession, and that it was reloaded on an independent request.

Similarly, **.with(user("alice"))** places a test identity on the request. If the goal is to verify the post-login Servlet session, use the **POST /login → capture MockHttpSession → GET with the same session** flow.

### 7.2. Bypassing Spring Security Filters Produces False Positives

With **@SpringBootTest** and default **@AutoConfigureMockMvc**, MockMvc is configured to run the application context's filters. If you set **@AutoConfigureMockMvc(addFilters = false)** or build MockMvc manually without applying the security filter chain, requests can reach the controller even when unauthenticated. A test returning **200** in that case does not prove session security works.

If building MockMvc manually from **WebApplicationContext**, the standard way to integrate Spring Security is:

~~~java
MockMvc mvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
~~~

This requires importing **MockMvcBuilders** from Spring Test and static-importing **springSecurity** from **SecurityMockMvcConfigurers**.

### 7.3. POST Login or Logout Returning 403 Due to Missing CSRF

In this sample configuration, Spring Security enables CSRF protection. A POST request missing a valid token can be blocked before handling login or logout. Add **.with(csrf())** to POST requests in tests. Do not assume that **403** at login means the password is wrong.

### 7.4. An HTTP Basic or JWT Flow Does Not Continue via Session

For stateless APIs, the client sends HTTP Basic credentials, a bearer token, or a JWT on **every request**. When Spring Security is configured as **STATELESS** and does not save Authentication into HttpSession, a second request without credentials must still be rejected. In that scenario, using MockHttpSession expecting Authentication to appear automatically misses the point of the test.

For the **Reactive** stack, applications use WebFlux, **WebTestClient**, **WebSession**, and Reactive's corresponding SecurityContextRepository; **MockHttpSession** belongs to the **Servlet** stack. A module covering both Servlet and Reactive must pick the right utilities for each stack.

## 8. Troubleshooting Table

| Symptom | What to Check |
| --- | --- |
| Login redirects, but session has no SecurityContext | Did login actually succeed? Do session policy and repository persist the context? |
| Second request always redirects to login | Was the exact **.session(session)** obtained from the login request passed in? |
| Request without a session still returns 200 | Is **@WithMockUser** or a preset mock identity applied? Are Spring Security filters running? |
| Two users return the same principal | Was the same MockHttpSession or a mock identity accidentally reused in the test? |
| POST /logout returns 403 | Is a CSRF token included? Do the logout method and path match configuration? |
| Error when reusing session after logout | MockHttpSession has been invalidated; simulate a new request with a new session |
| Session attribute absent in a custom setup | The app uses a different repository or is stateless; check actual behavior instead of the default key |
| Test passes with MockMvc but fails in a browser | Cookies, SameSite, HTTPS, reverse proxy, or real session store have not been tested at the network layer |

## 9. Further Exercises

1. Run the test suite in section 4 with all filters enabled. Verify that **sameSession_preservesAuthenticatedUser** passes and **withoutSession_cannotReusePreviousLogin** is redirected.
2. Remove **.session(aliceSession)** from the second GET request. Explain why the earlier login does not authenticate this request.
3. Modify the **loginAs(...)** helper to intentionally submit a wrong password. Then check for the failed-login redirect without assuming a valid SecurityContext exists in the session.
4. Add an endpoint **GET /api/admin** requiring **ROLE_ADMIN**. Verify that alice's authenticated session lacking that role still gets **403**, separating authentication from authorization.
5. Change the application to stateless and compare the results. Identify why session continuation is no longer expected behavior.
6. Add a shopping cart attribute to the session and read it back in a subsequent request. Distinguish checking an application attribute from Spring Security restoring Authentication.

When testing Servlet session continuation, the key evidence is that **the same session from the login request is used in the protected request**, whereas a request using a different session does not inherit the identity. **MockHttpSession** accurately simulates that state sharing within MockMvc, while browser, cookie, and real container behaviors should be verified at the appropriate test level.
