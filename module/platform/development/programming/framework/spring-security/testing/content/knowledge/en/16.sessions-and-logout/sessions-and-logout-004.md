# Isolating Two Sessions or Two Users in the Same Test Case

## 1. Why Test Session Independence?

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, a Servlet application typically serves multiple users at the same time. Each user has a separate login session; one user's authentication state and authorities must never leak into another user's requests.

A session management bug can cause the application to use the wrong identity, return user A's data to user B, or let A's logout affect B's session. Therefore, testing a single user logging in and accessing a resource with the same session only proves session continuation. We also need to prove that **two different sessions maintain two independent identities**, even when tested interleaved within the same test method.

This lesson uses **MockMvc**, **MockHttpSession**, and **spring-security-test** to verify:

- Two logins produce two distinct sessions.
- Requests carrying session A always receive identity A; requests carrying session B receive identity B.
- A fresh session or no session does not automatically inherit an Authentication.
- Access permissions are evaluated separately for each user.
- Logging out session A does not destroy B's active login session.

This test targets **Spring MVC (Servlet)** applications. For Reactive applications, use WebTestClient and WebSession accordingly.

## 2. Two Users, Two Sessions Model

Suppose the system has two accounts:

| User | Test Password | Role | Allowed Resources |
| --- | --- | --- | --- |
| alice | secret | USER | /api/me |
| bob | bob-secret | ADMIN | /api/me and /api/admin |

After login, the server stores a SecurityContext containing each user's Authentication in their respective session. In the test, we hold two **MockHttpSession** objects:

~~~text
MockMvc test
  |
  +-- POST /login (alice) --> sessionAlice
  |                             |
  |                             +-- GET /api/me --> "alice"
  |
  +-- POST /login (bob) ----> sessionBob
                                |
                                +-- GET /api/me --> "bob"
                                +-- GET /api/admin --> 200 OK
~~~

When sending requests, we explicitly pick the session:

~~~java
mockMvc.perform(get("/api/me").session(sessionAlice));
mockMvc.perform(get("/api/me").session(sessionBob));
~~~

Each request uses the exact session specified by the test. **MockMvc does not act as a browser maintaining a shared cookie jar across perform calls**. Without passing a session, a new request has no knowledge of who logged in during an earlier request.

## 3. Sample Application Configuration

The example uses Spring Boot 3.x, Spring Security 6.x, JUnit 5, MockMvc, and AssertJ. Main dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

If using Maven, add the **org.springframework.security:spring-security-test** artifact with **test** scope. Use the version managed by Spring Boot in the project.

### 3.1. Declaring Two Users with Different Roles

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
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll()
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
                .roles("ADMIN")
                .build()
        );
    }
}
~~~

The **hasRole("ADMIN")** rule checks for the **ROLE_ADMIN** authority. Alice only has ROLE_USER, while Bob has ROLE_ADMIN. Both are authenticated to call /api/me.

**IF_REQUIRED** allows creating an HTTP session when needed. The default form login configuration uses a session-compatible mechanism to save the SecurityContext, so subsequent requests can restore Authentication if the client sends back the right session.

The accounts and passwords in the example are for testing only. Do not use these credentials as real accounts.

### 3.2. Resource Returning the Current Identity

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/api/me")
    String currentUser(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin")
    String admin(Authentication authentication) {
        return "admin:" + authentication.getName();
    }
}
~~~

The /api/me endpoint returns the principal name authenticated by Spring Security. The /api/admin endpoint is only reachable when the user has the ADMIN role. Assertions on the response body help catch cases where a request accidentally uses the other user's session.

## 4. Writing a Login Helper to Capture Each Separate Session

A shared helper lets each user log in with a separate request and returns the session created after authentication:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.test.web.servlet.MvcResult;

private MockHttpSession loginAs(String username, String password)
        throws Exception {
    MvcResult result = mockMvc.perform(post("/login")
                .with(csrf())
                .param("username", username)
                .param("password", password))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    // Retrieve the session after login completes.
    MockHttpSession session =
            (MockHttpSession) result.getRequest().getSession(false);

    assertThat(session).isNotNull();

    Object savedContext = session.getAttribute(
            HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
    assertThat(savedContext).isInstanceOf(SecurityContext.class);

    SecurityContext context = (SecurityContext) savedContext;
    assertThat(context.getAuthentication()).isNotNull();
    assertThat(context.getAuthentication().getName()).isEqualTo(username);

    return session;
}
~~~

The helper also checks that the SecurityContext was saved in the session. This fits the sample configuration using **HttpSessionSecurityContextRepository**. If the application uses a custom repository, you can replace the internal-key assertion with a check on subsequent request behavior.

Capturing the session after login is important because Spring Security may change the session ID to protect against session fixation. Do not assume the session ID before and after authentication is always the same.

## 5. Two Sessions in the Same Test

The most important test logs in both Alice and Bob within the same method, then sends interleaved requests using each session:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MultipleServletSessionsTest {

    @Autowired
    MockMvc mockMvc;

    // Place the loginAs(...) helper here.

    @Test
    void twoUsersKeepIndependentIdentityInOneTest() throws Exception {
        MockHttpSession aliceSession = loginAs("alice", "secret");
        MockHttpSession bobSession = loginAs("bob", "bob-secret");

        assertThat(aliceSession).isNotSameAs(bobSession);
        assertThat(aliceSession.getId()).isNotEqualTo(bobSession.getId());

        mockMvc.perform(get("/api/me").session(aliceSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        mockMvc.perform(get("/api/me").session(bobSession))
                .andExpect(status().isOk())
                .andExpect(content().string("bob"));

        // Call A again after B to detect SecurityContext leaks across requests.
        mockMvc.perform(get("/api/me").session(aliceSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        mockMvc.perform(get("/api/me").session(bobSession))
                .andExpect(status().isOk())
                .andExpect(content().string("bob"));
    }
}
~~~

Each assertion serves a specific purpose:

1. **Two distinct session objects:** the test did not accidentally pass the same MockHttpSession object for both users.
2. **Different session IDs:** two independent sessions were created in the sample Servlet configuration.
3. **Alice → Bob → Alice → Bob:** interleaving requests catches cases where Authentication is erroneously kept in shared state rather than restored from the corresponding session.

Do not merely assert that both logins redirect. Read a protected resource with each session and verify the expected principal in the response.

## 6. Testing Independent Authorization per Session

Once we have both sessions, we test the same admin endpoint with each identity:

~~~java
@Test
void authorizationIsEvaluatedForEachSession() throws Exception {
    MockHttpSession aliceSession = loginAs("alice", "secret");
    MockHttpSession bobSession = loginAs("bob", "bob-secret");

    mockMvc.perform(get("/api/admin").session(aliceSession))
            .andExpect(status().isForbidden());

    mockMvc.perform(get("/api/admin").session(bobSession))
            .andExpect(status().isOk())
            .andExpect(content().string("admin:bob"));
}
~~~

Alice's **403** result shows the session is authenticated but lacks sufficient authority. Bob has ROLE_ADMIN so access is granted. If both requests return 200, check the authorization rules or whether the test accidentally bypassed Spring Security filters.

If both return 403, check the roles assigned in UserDetailsService, the hasRole rule, and the actual authorities. **hasRole("ADMIN")** corresponds to **ROLE_ADMIN**, not an authority named ADMIN.

## 7. Logging Out One Session Does Not Invalidate the Other

A key property of session isolation is that Alice logging out only affects Alice's session. Bob must still be able to access resources with his own session.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

// In the same test class, using the default logout endpoint:
@Test
void loggingOutAliceDoesNotInvalidateBobSession() throws Exception {
    MockHttpSession aliceSession = loginAs("alice", "secret");
    MockHttpSession bobSession = loginAs("bob", "bob-secret");

    mockMvc.perform(post("/logout")
                .session(aliceSession)
                .with(csrf()))
            .andExpect(status().is3xxRedirection());

    assertThat(aliceSession.isInvalid()).isTrue();
    assertThat(bobSession.isInvalid()).isFalse();

    mockMvc.perform(get("/api/me").session(bobSession))
            .andExpect(status().isOk())
            .andExpect(content().string("bob"));
}
~~~

The logout request must pass **aliceSession** and include a CSRF token. After logout, verify that Bob can still use his session.

Do not reuse Alice's session after it has been invalidated. To test a user accessing the app again after logout, send a new request without the old session or with a fresh unauthenticated session.

## 8. Complete Tests in One Class

The methods below can be placed together in a single test class alongside the `loginAs` helper from section 4. Each method creates its own sessions, avoiding shared state across tests:

~~~java
@Test
void newSessionDoesNotInheritEitherIdentity() throws Exception {
    MockHttpSession aliceSession = loginAs("alice", "secret");
    MockHttpSession bobSession = loginAs("bob", "bob-secret");
    MockHttpSession freshSession = new MockHttpSession();

    assertThat(aliceSession.getId()).isNotEqualTo(bobSession.getId());

    mockMvc.perform(get("/api/me").session(freshSession))
            .andExpect(status().is3xxRedirection());

    mockMvc.perform(get("/api/me").session(aliceSession))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

    mockMvc.perform(get("/api/me").session(bobSession))
            .andExpect(status().isOk())
            .andExpect(content().string("bob"));
}
~~~

This test distinguishes three cases: Alice's session, Bob's session, and a fresh session without an Authentication. A new session can exist and still be unauthenticated; **having an HttpSession is not synonymous with being logged in**.

### Expected Outcome Matrix

| Request | Attached Session | Outcome | Meaning |
| --- | --- | --- | --- |
| GET /api/me | Alice session | **200**, alice | Restores Alice's identity |
| GET /api/me | Bob session | **200**, bob | Restores Bob's identity |
| GET /api/me | Fresh session | **302** to login | No Authentication |
| GET /api/admin | Alice session | **403** | Authenticated but missing authority |
| GET /api/admin | Bob session | **200**, admin:bob | Has ROLE_ADMIN |
| POST /logout | Alice session | **3xx**, session invalid | Ends only Alice's session |
| GET /api/me after logout | Bob session | **200**, bob | Bob's session remains active |

The 302 redirect code applies to default form login. If the application uses HTTP Basic, a REST entry point, or custom error handling, unauthenticated requests may receive 401 or a different response. Always write assertions matching the real SecurityFilterChain policy.

## 9. Common Mistakes When Isolating Sessions

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Alice and Bob return the same name | Wrong session object used, swapped variables, or test mocks a shared Authentication | Check session IDs and pass the right .session(...) |
| Request without a session returns 200 | @WithMockUser, .with(user(...)), or filters disabled | Remove mock identity in login flow tests and enable Spring Security filters |
| Logging out Alice invalidates Bob's session too | Both variables reference one session or app has overly broad custom logout logic | Assert two distinct objects/IDs and inspect the logout handler |
| Both Alice and Bob can access admin | Role rules too permissive or endpoint unprotected | Check hasRole/hasAuthority and filter chain |
| Test passes alone but flakes in parallel | Shared MockHttpSession or mutable state in instance/static fields | Create sessions inside each test method; avoid static sessions |
| SecurityContext not visible in session | Custom repository or stateless config | Check repository contract and subsequent request behavior |

### Do Not Use SecurityContextHolder to Hold Identity for the Whole Test

SecurityContextHolder provides the context for the request currently being processed. Spring Security sets up and clears the context according to the filter lifecycle. If a test manually puts a SecurityContext into the holder and shares it across multiple requests, it can bypass the very mechanism under test and leak state across runs.

To verify session isolation, let every request flow through SecurityFilterChain and supply the right session. When you need to mock an identity for a single isolated request, **.with(user(...))** is a good fit for simple authorization tests, but it does not prove that two login sessions are persisted independently.

### Do Not Share Sessions via Static Variables

Do not store Alice's session or Bob's session in static fields, because other tests could reuse those mutable objects. Create sessions inside each test method or a helper called by the test. This keeps test inputs explicit and keeps tests independent, even when the suite is configured to run in parallel.

## 10. Practice Exercises

1. Run the two-user test in a single method. Change the Alice/Bob request order and verify the response body still matches each session.
2. Intentionally pass `aliceSession` to a request you think belongs to Bob. Observe how the test catches the mismatched identity.
3. Add a third account with the USER role and verify that this user is also denied at /api/admin.
4. Log out Alice while Bob remains logged in. Verify that Bob's session is not invalidated and can still access /api/me.
5. Create a new MockHttpSession, add any application attribute, and verify it still has no Authentication. Explain the difference between session data and SecurityContext.
6. Try replacing the login helper with @WithMockUser or .with(user(...)). Point out which parts of the login and session-persistence journey are no longer tested.

When multiple users are handled in the same test case, the critical evidence is that **each request restores the right identity from its designated session**, authorization is evaluated for that principal, and operations on one session do not alter the other. That is the foundation for testing session isolation in Servlet applications.
