# Limitations of Pre-Populating SecurityContext When Proving Persisted State

## 1. An Authenticated Test Request Does Not Prove the Session Saved Login State

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, utilities such as **@WithMockUser**, **user()**, **authentication()**, and **securityContext()** help supply an authenticated identity to test authorization rules. They are very useful when the question is "Is a user with this role allowed to call the endpoint?"

However, when the question is "After a user logs in once, does the next request restore Authentication from the session?", utilities that pre-populate SecurityContext can make a test pass even when the application never saved the login state. They prepare an Authentication for the test or request scope, bypassing part or all of the credential-based authentication flow.

This lesson helps distinguish two testing goals:

- **Authorization test:** prepare a principal/authority and verify whether the endpoint allows or denies access.
- **Persistence test:** authenticate through the application's real flow, verify that SecurityContext was saved by the repository, and then send an independent request using the same session to restore Authentication.

After this lesson, you will be able to pick the right tool, avoid false positives, and write tests proving multi-request login lifecycles with MockMvc.

## 2. Common Ways to Pre-Populate SecurityContext

Spring Security Test offers several ways to supply a test identity. They serve similar purposes, though where they inject Authentication differs.

| Utility | How It Works in a Test | Appropriate to Prove |
| --- | --- | --- |
| **@WithMockUser** | Creates a simulated Authentication in the test's SecurityContext | Authorization rules with a known username/role/authority |
| **@WithUserDetails** | Loads UserDetails from UserDetailsService and builds a test Authentication | Authorization rules using user data from UserDetailsService |
| **@WithSecurityContext** | Uses a custom factory to build a SecurityContext for the test | Custom principal or Authentication shapes |
| **user("alice")** | Attaches a simulated user to a single MockMvc request | Authorization on a specific request |
| **authentication(auth)** | Attaches a pre-built Authentication to the request | Authorization with a custom Authentication |
| **securityContext(context)** | Attaches a pre-built SecurityContext to the request | Authorization with a custom context |

These utilities help test request processing after an Authentication already exists. They **do not prove** that form login, HTTP Basic, OAuth2 login, or an authentication filter verified credentials and saved the context into HttpSession.

### 2.1. @WithMockUser

Example checking whether a USER can read the profile:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProfileAuthorizationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void userRoleCanReadProfile() throws Exception {
        mockMvc.perform(get("/profile"))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

This test answers the question: **if the request's SecurityContext has a user alice with ROLE_USER, does `/profile` handle it properly?** It does not send POST /login, does not check any password, and does not prove Authentication was written to a session.

### 2.2. user() and authentication()

You can create a per-request identity:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isOk())
    .andExpect(content().string("alice"));
~~~

Or build a specific Authentication:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;

Authentication authentication =
        UsernamePasswordAuthenticationToken.authenticated(
            "alice",
            "N/A",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

mockMvc.perform(get("/profile").with(authentication(authentication)))
        .andExpect(status().isOk());
~~~

These request post-processors are convenient for trying different roles or principals. However, the identity is supplied directly to the test request; there is no username/password verification through AuthenticationManager like real form login.

### 2.3. securityContext()

When you need to test a specialized principal or Authentication, you can construct a SecurityContext:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.securityContext;

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);

mockMvc.perform(get("/profile").with(securityContext(context)))
        .andExpect(status().isOk());
~~~

This likewise presets the context for request processing. It is not evidence that the application called `SecurityContextRepository.saveContext()` after login.

### 2.4. @WithUserDetails Does Not Test Passwords Either

**@WithUserDetails** fetches UserDetails from the application context's real UserDetailsService. Thus, it is useful when you want to test with user data stored in the system. Still, the test supplies the Authentication for the test; it does not send credentials through the form login filter and does not verify the password a user submits.

Similarly, a **@WithSecurityContext** factory can construct an Authentication closely matching production models, yet the factory itself remains a test context-setup mechanism. To prove the authentication and session-persistence process, issue a login request following the application's protocol.

## 3. Why Can Pre-Populated Context Tests Produce False Positives?

Suppose the application has an endpoint `/profile` requiring `authenticated()`. A test using `@WithMockUser` can return 200 even when:

- Form login is misconfigured or AuthenticationProvider rejects credentials.
- The filter handling POST /login was not registered with MockMvc.
- Custom login code only sets SecurityContextHolder without saving to SecurityContextRepository.
- `SessionCreationPolicy.STATELESS` is enabled while the test expects session-based login.
- The next request does not actually use the session from the login request.

The test still passes because Authentication was prepared upfront before the endpoint processed the request. It verifies the authorization rule for that identity, not the state saving and loading flow.

~~~mermaid
flowchart TD
    A["Testing Goal"] --> B{"What needs to be proven?"}
    B -->|"Does endpoint allow role?"| C["@WithMockUser / user() / authentication()"]
    C --> D["Check authorization"]
    B -->|"Is login persisted across requests?"| E["POST /login with credentials"]
    E --> F["SecurityFilterChain authenticates"]
    F --> G["SecurityContextRepository saves context"]
    G --> H["Retrieve post-login session"]
    H --> I["New request uses same session"]
    I --> J["Verify Authentication is restored"]
~~~

**Selection rule:** if you only need to test an endpoint with a known Authentication, use mock utilities. If you need to prove state is saved and restored, you must have at least two independent requests linked by the actual persistence mechanism.

## 4. SecurityContextHolder Is Not SecurityContextRepository

In Servlet applications, three components are frequently confused:

| Component | Role |
| --- | --- |
| **SecurityContext** | Holds Authentication |
| **SecurityContextHolder** | Supplies SecurityContext for the current execution, typically thread-bound |
| **SecurityContextRepository** | Loads and saves SecurityContext across requests according to configuration |

In Spring Security 6, **SecurityContextHolderFilter** loads the context from SecurityContextRepository but by default does not automatically save the context just because code mutated SecurityContextHolder. Built-in authentication flows such as form login already handle saving the context per configuration. For custom authentication code, you must save explicitly through the repository.

Example custom authentication logic:

~~~java
Authentication authenticated =
        authenticationManager.authenticate(
            new UsernamePasswordAuthenticationToken(username, password)
        );

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authenticated);
SecurityContextHolder.setContext(context);

// Must save the context so the next request can restore it.
// request/response are the current HttpServletRequest/HttpServletResponse.
securityContextRepository.saveContext(context, request, response);
~~~

If you only call `setContext()` without saving, the current request sees the Authentication, while the next request has no session context to restore. This is a major reason why a single-request test with a pre-built Authentication cannot replace a persistence test.

With the default session-enabled Servlet setup, DelegatingSecurityContextRepository typically combines RequestAttributeSecurityContextRepository and HttpSessionSecurityContextRepository. The request-attribute repository handles dispatches within the same request; the session repository preserves the context across HTTP requests. Stateless configurations or custom repositories can change this behavior.

## 5. Writing Separate Authorization Tests

Suppose the security configuration contains:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/profile").hasRole("USER")
    .requestMatchers("/admin").hasRole("ADMIN")
    .anyRequest().denyAll()
);
~~~

You can verify permissions with simulated identities:

~~~java
@Test
@WithMockUser(username = "alice", roles = "USER")
void userCanReadProfile() throws Exception {
    mockMvc.perform(get("/profile"))
            .andExpect(status().isOk());
}

@Test
@WithMockUser(username = "alice", roles = "USER")
void userCannotReadAdmin() throws Exception {
    mockMvc.perform(get("/admin"))
            .andExpect(status().isForbidden());
}

@Test
void anonymousCannotReadProfile() throws Exception {
    mockMvc.perform(get("/profile"))
            .andExpect(status().is3xxRedirection());
}
~~~

These are clean tests for authorization. Keep them separate from session persistence tests so each test has a clear single goal. For APIs using HTTP Basic or bearer tokens, the anonymous status may be 401 instead of a redirect.

## 6. Writing a Persistence Test Using Real Login and the Same Session

This is the test needed when proving that SecurityContext is persisted via an HTTP session. The example uses Spring Boot 3.x, Spring Security 6.x, form login, and MockMvc.

### 6.1. Configuration and Endpoint

~~~java
@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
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
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("secret"))
                .roles("USER")
                .build()
        );
    }
}
~~~

~~~java
@RestController
class ProfileController {

    @GetMapping("/profile")
    String profile(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

### 6.2. Log In Then Call an Independent Request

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
class SecurityContextPersistenceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void loginSavesContextAndNextRequestRestoresIt() throws Exception {
        // Request 1: submit credentials through the real login filter.
        MvcResult login = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        // Retrieve session after login because session fixation protection may change ID.
        MockHttpSession session = (MockHttpSession)
                login.getRequest().getSession(false);
        assertThat(session).isNotNull();

        Object saved = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(saved).isInstanceOf(SecurityContext.class);
        assertThat(((SecurityContext) saved).getAuthentication().getName())
                .isEqualTo("alice");

        // Request 2: do not attach user(), authentication(), or @WithMockUser.
        // Only pass the same session so the repository reloads the saved context.
        mockMvc.perform(get("/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        // Request 3: another independent request still uses the same session.
        mockMvc.perform(get("/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

The evidence here includes:

1. POST /login actually traverses SecurityFilterChain with username/password.
2. The login request returns the active session.
3. The session contains the SecurityContext saved by the default repository.
4. The subsequent GET request uses only that session, with no simulated Authentication attached.
5. The endpoint restores principal alice in an independent request.

The assertion reading the session attribute uses HttpSessionSecurityContextRepository's key and thus depends on the default session-storage implementation. If the application uses a custom repository, verify via subsequent request behavior and the repository's API instead of hardcoding this attribute name.

### 6.3. Negative Test: Without Passing the Session, Login Is Not Inherited

~~~java
@Test
void separateRequestWithoutSessionIsNotAuthenticated() throws Exception {
    mockMvc.perform(post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "secret"))
            .andExpect(status().is3xxRedirection());

    // MockMvc does not automatically retain cookies/sessions across perform calls.
    mockMvc.perform(get("/profile"))
            .andExpect(status().is3xxRedirection());
}
~~~

The second request has no session and therefore cannot restore Authentication from the earlier login. If the request still returns 200, check whether the test accidentally applied @WithMockUser, user(), or disabled the filter chain.

## 7. A False-Positive Example to Avoid

The following snippet looks like it tests two requests, yet every request actually receives a pre-populated identity:

~~~java
@Test
@WithMockUser(username = "alice", roles = "USER")
void misleadingTestForSessionPersistence() throws Exception {
    mockMvc.perform(get("/profile"))
            .andExpect(status().isOk());

    mockMvc.perform(get("/profile"))
            .andExpect(status().isOk());
}
~~~

This test submits no login credentials, retrieves no session from a login request, and does not prove the repository saved a context. Both requests succeed because the test prepared the identity for the test scope.

Another false positive is manually creating a session and writing SecurityContext into it:

~~~java
MockHttpSession session = new MockHttpSession();
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
session.setAttribute(
    HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY,
    context
);

mockMvc.perform(get("/profile").session(session))
        .andExpect(status().isOk());
~~~

The snippet above can verify that the application reads an already-present SecurityContext from a session, yet **it does not prove the application saves the context itself after a user logs in**. A persistence test must let the application's own login flow create the state under test.

## 8. WebFlux and WebTestClient Share the Same Boundary

In Spring WebFlux, spring-security-test utilities such as **mockUser()** and **mockAuthentication()** help check authorization in the Reactive chain. They remain ways of pre-populating Authentication for the test; they do not prove SecurityContext is saved into WebSession.

When you need to verify Reactive persistence:

1. Send a login request through the application's actual authentication mechanism.
2. Capture the cookie identifying WebSession from the response.
3. Send a new request via WebTestClient with that same cookie.
4. Verify the principal is restored from WebSessionServerSecurityContextRepository.
5. Send an independent request without the cookie to verify Authentication is not automatically inherited.

The WebSession cookie name depends on WebSessionIdResolver and application configuration. Do not assume every application uses the same cookie name. For stateless Reactive APIs using bearer tokens, every request must send the token; do not use WebSession to prove persistence.

## 9. Checklist for Choosing the Right Test Type

| Question to Answer | Tool to Use | What Cannot Be Concluded from That Test Alone |
| --- | --- | --- |
| Can a user with ROLE_USER call the endpoint? | @WithMockUser or user() | Whether credentials are verified or sessions are persisted |
| Does a custom Authentication have sufficient authority? | authentication() or securityContext() | Whether Authentication is built by production filters |
| Does UserDetailsService provide expected user data? | @WithUserDetails | Whether request passwords are checked by the login filter |
| Does login persist SecurityContext into the session? | POST /login + capture session + verify next request | How real cookies/browsers/containers behave |
| Does logout cause the next request to be denied? | Real login + POST /logout + new request | Whether stateless JWTs have been revoked |
| Does a stateless API require a token on every request? | jwt() for authorization; dedicated token/decoder test for real verification | Mock jwt() does not verify token signatures |
| Is Reactive context preserved across WebSession? | Real login + WebTestClient + same session cookie | mockUser() does not prove WebSession persistence |

## 10. Practice Exercises

1. Write a `@WithMockUser` test for `/profile` and explain at which step the test verifies authorization.
2. Replace `@WithMockUser` with `user("alice").roles("USER")`, then with `authentication(auth)`. Compare how the principal is prepared.
3. Write a `POST /login` test with invalid credentials. Verify the request does not create a login session with a valid Authentication.
4. Write a successful `POST /login` test, capture MockHttpSession, and call `GET /profile` in an independent request. Do not use any user-attaching request post-processor.
5. Remove `.session(session)` from the second request. Verify the test no longer inherits login state.
6. Test custom login code that only calls `SecurityContextHolder.setContext()`. Then add `SecurityContextRepository.saveContext()` and compare the subsequent request.
7. For WebFlux, compare `mockUser()` with testing real login via WebTestClient and a WebSession cookie.

A test that pre-populates SecurityContext is great for answering access-control questions. To prove that login state has been persisted, you must let the application perform authentication, save the context through the repository, and restore the context on a subsequent request. Separating these two goals prevents false-green tests when session persistence or the real login flow is broken.
