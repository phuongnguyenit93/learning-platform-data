# Concurrent Sessions and Expired Sessions When the Application Uses This Feature

## 1. Why Limit the Number of Concurrent Login Sessions?

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, an application may need to limit the number of concurrent login sessions per account. For example, an employee account may only be logged in on one browser at a time. When the user logs in on a second device, the application can expire the old session or reject the new login attempt.

Spring Security supports session concurrency control in Servlet applications through **maximumSessions**, **SessionRegistry**, and **ConcurrentSessionFilter**. This lesson focuses on how to test the behavior when a user logs in multiple times with the same account.

After this lesson, you will be able to:

- Configure a limit on active sessions for a principal.
- Distinguish the **expire old session** policy from the **reject new login** policy.
- Use SessionRegistry to check which sessions are active or marked expired.
- Use MockMvc to test two logins by the same user.
- Verify that a subsequent request from the old session is rejected by ConcurrentSessionFilter.
- Understand SessionRegistry cleanup requirements and the limits of session concurrency control for stateless APIs.

## 2. Concurrent Session Management Components

Spring Security coordinates several components to track login sessions:

| Component | Role |
| --- | --- |
| **SessionManagementConfigurer** | Accepts session limit configuration in SecurityFilterChain |
| **ConcurrentSessionControlAuthenticationStrategy** | Checks current session count when Authentication succeeds; marks old sessions expired or rejects the new login |
| **SessionRegistry** | Tracks principal, session ID, last request time, and expiration status |
| **RegisterSessionAuthenticationStrategy** | Registers the new session after successful authentication |
| **ConcurrentSessionFilter** | Checks whether the current session has been marked expired on subsequent requests |
| **HttpSessionEventPublisher** | Publishes events when HTTP sessions are created or destroyed so SessionRegistry can clean up corresponding entries |

Flow when limiting to one session and choosing to expire the old session:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Browser A
    participant B as Browser B
    participant S as Spring Security
    participant R as SessionRegistry
    A->>S: Log in alice
    S->>R: Register session S1
    S-->>A: Login succeeds
    B->>S: Log in alice a second time
    S->>R: Find alice's sessions
    S->>R: Mark S1 expired
    S->>R: Register session S2
    S-->>B: Login succeeds
    A->>S: GET /profile with S1
    S->>R: Check SessionInformation S1
    S-->>A: Log out old session and redirect to expired URL
    B->>S: GET /profile with S2
    S->>R: S2 is still valid
    S-->>B: 200 OK
~~~

**Marking a session expired and invalidating the session happen at two different times.** When the new session logs in, SessionRegistry may mark the old session as expired. The old session is typically handled by ConcurrentSessionFilter on its next request: the filter invokes logout handlers, invalidates the session, and redirects to the expired URL.

## 3. Two Policies When Exceeding the Session Limit

With a maximum of one session configured, Spring Security has two main behaviors:

### 3.1. Expire the Old Session to Accept the New Session

This is the default behavior when **maxSessionsPreventsLogin(true)** is not enabled. When alice logs in a second time:

- The old session is marked expired in SessionRegistry.
- The new session is registered and can access resources.
- When the old session sends its next request, ConcurrentSessionFilter detects the expired status and terminates that session.
- The old session's request is directed to the configured expired URL.

This approach fits when you want the newest login to take effect and the earlier session to be kicked out.

### 3.2. Reject the New Login Attempt

When **maxSessionsPreventsLogin(true)** is enabled, if the user has already reached the session limit, the new authentication attempt is rejected with SessionAuthenticationException. The old session is kept.

This approach fits when you want the active session to take precedence and prevent logging in on another device until the current session ends.

| Option | Old Session | New Session | Second Login Result |
| --- | --- | --- | --- |
| Default, maxSessionsPreventsLogin disabled | Marked expired | Accepted | Succeeds; old session blocked on its next request |
| **maxSessionsPreventsLogin(true)** | Remains active | Not registered as a valid session | New authentication is rejected |

Session limits are tracked per **principal** in Authentication. Custom principals should have stable `equals()` and `hashCode()` based on the user's identifier; if each authentication creates a principal without consistent equality rules, SessionRegistry may treat the same account as multiple distinct principals.

## 4. Servlet Application Configuration

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring MVC, and form login. Account alice may maintain at most one active login session. When a new login occurs, the old session is marked expired.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.session.HttpSessionEventPublisher;

@Configuration
class SecurityConfig {

    @Bean
    SessionRegistry sessionRegistry() {
        return new SessionRegistryImpl();
    }

    @Bean
    HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            SessionRegistry sessionRegistry) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .sessionManagement(session -> session
                .maximumSessions(1)
                .maxSessionsPreventsLogin(false)
                .expiredUrl("/login?expired")
                .sessionRegistry(sessionRegistry)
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

Controller used to inspect the principal:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @GetMapping("/profile")
    String profile(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

Key points to note:

- **maximumSessions(1)** sets a limit of one active session per principal.
- **maxSessionsPreventsLogin(false)** allows the new session to log in and marks the old session expired.
- **expiredUrl("/login?expired")** specifies where ConcurrentSessionFilter redirects when it detects an expired session.
- **sessionRegistry(sessionRegistry)** uses an application-managed registry that can also be injected into tests.
- **HttpSessionEventPublisher** publishes session lifecycle events so SessionRegistry removes session entries when sessions are destroyed.

In real applications, if using a custom principal, make sure `equals()` and `hashCode()` rely on a stable identifier. `SessionRegistryImpl` stores the principal as a key to look up sessions belonging to the same user.

## 5. Testing Two Logins with MockMvc

The key test logs in as alice twice via two independent requests, retains both MockHttpSession instances, and checks the status of each session.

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
import org.springframework.security.core.session.SessionInformation;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ConcurrentSessionTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    SessionRegistry sessionRegistry;

    private MockHttpSession loginAsAlice() throws Exception {
        MvcResult result = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) result.getRequest().getSession(false);
        assertThat(session).isNotNull();
        return session;
    }

    @Test
    void secondLoginExpiresFirstSession() throws Exception {
        MockHttpSession firstSession = loginAsAlice();

        mockMvc.perform(get("/profile").session(firstSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        MockHttpSession secondSession = loginAsAlice();

        assertThat(secondSession.getId()).isNotEqualTo(firstSession.getId());

        SessionInformation firstInfo =
                sessionRegistry.getSessionInformation(firstSession.getId());
        SessionInformation secondInfo =
                sessionRegistry.getSessionInformation(secondSession.getId());

        assertThat(firstInfo).isNotNull();
        assertThat(firstInfo.isExpired()).isTrue();
        assertThat(secondInfo).isNotNull();
        assertThat(secondInfo.isExpired()).isFalse();

        // The old session is handled by ConcurrentSessionFilter on the next request.
        mockMvc.perform(get("/profile").session(firstSession))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/login?expired"));

        assertThat(firstSession.isInvalid()).isTrue();

        // The new session is still allowed to access resources.
        mockMvc.perform(get("/profile").session(secondSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

### 5.1. Why Retain Both Sessions?

MockMvc does not automatically save cookies between `perform()` calls. Each login in the helper creates an independent request and returns its own MockHttpSession. If the test does not keep both sessions, it cannot prove that the old session and new session have different states.

### 5.2. Why Check SessionInformation Before the Old Session's Request?

Right after the second login, the old session may have only been **marked expired** in SessionRegistry. ConcurrentSessionFilter typically performs logout and invalidation when the old session sends its next request. Checking SessionInformation first and then sending the old session's request distinguishes the two steps:

1. The concurrency strategy detects the limit exceeded and marks the old session.
2. The filter rejects the next request, ends the old session, and redirects to the expired URL.

### 5.3. The New Session's Request Must Still Succeed

After the old session is rejected, the new session must continue accessing resources. The 200 status and body `alice` confirm that expiring the old session did not drop the new session's login state.

## 6. Rejecting New Logins with maxSessionsPreventsLogin

If the product requires only one device to be logged in and does not allow a new login to kick out the old session, change the configuration to:

~~~java
.sessionManagement(session -> session
    .maximumSessions(1)
    .maxSessionsPreventsLogin(true)
    .expiredUrl("/login?expired")
    .sessionRegistry(sessionRegistry)
)
~~~

When alice already has an active session, a second login is rejected by the session control strategy. Default form login typically redirects to **/login?error** because SessionAuthenticationException is handled as a login failure.

Illustrative test for a context configured with **maxSessionsPreventsLogin(true)**:

~~~java
@Test
void secondLoginIsRejectedAndFirstSessionRemainsActive()
        throws Exception {
    MockHttpSession firstSession = loginAsAlice();

    mockMvc.perform(get("/profile").session(firstSession))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

    mockMvc.perform(post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "secret"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"));

    // The first session is not marked expired.
    SessionInformation firstInfo =
            sessionRegistry.getSessionInformation(firstSession.getId());
    assertThat(firstInfo).isNotNull();
    assertThat(firstInfo.isExpired()).isFalse();

    mockMvc.perform(get("/profile").session(firstSession))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
}
~~~

This test must run with a SecurityFilterChain configured with **maxSessionsPreventsLogin(true)**, not the expire-old-session configuration from section 4. If the application has a custom AuthenticationFailureHandler, adjust the redirect assertion to match the actual response.

## 7. Cleaning Up SessionRegistry and Test Limits

SessionRegistry needs to receive events when sessions are destroyed in order to remove the corresponding entries. With a Servlet container, registering **HttpSessionEventPublisher** as a bean in configuration publishes SessionDestroyedEvent when a session ends.

Without the publisher or if the session store does not emit the corresponding lifecycle events, SessionRegistry can retain records of sessions that no longer exist. This can skew active session counts, especially under strict session limits.

Key testing considerations:

- **Session timeout:** the container destroys sessions upon timeout; events are needed for the registry to clean up entries.
- **Logout:** logout handlers invalidate the session; the registry must be updated via session-destroyed events.
- **MockMvc:** well suited for testing SessionRegistry, expired status, and ConcurrentSessionFilter, though it does not fully simulate container timeout mechanics.
- **Multiple instances:** if the application runs across multiple nodes, an in-memory SessionRegistry on each node does not automatically share state. Design a shared registry or distributed session management mechanism accordingly.
- **Custom principal:** `equals()` and `hashCode()` must be stable so the same user is recognized as one principal.
- **Stateless JWT:** SessionRegistry does not limit the number of active bearer tokens. Limiting stateless sessions/tokens requires dedicated mechanisms such as a token registry, refresh-token rotation, or revocation.

## 8. Common Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Logged in twice yet the old session still accesses resources | `maximumSessions` not configured, filter chain inactive, or test uses wrong session | Check concurrency config and pass the session into the request |
| SessionRegistry cannot find the session | Session strategy not registered, different registry instance, or ID captured before session fixation rotation | Inject the same SessionRegistry and retrieve session ID after login |
| Old session is only marked expired, not immediately invalid | ConcurrentSessionFilter processes it on the next request | Send a subsequent request with the old session and check the expired URL |
| User is rejected immediately on the second login | `maxSessionsPreventsLogin(true)` is enabled | Check the intended policy and login failure assertions |
| Registry retains destroyed session records | Missing HttpSessionEventPublisher or session store does not emit events | Register the publisher and inspect session lifecycle |
| Two principals with the same username are not grouped together | Custom principal lacks stable `equals`/`hashCode` | Base equality on a stable user identifier |
| Multiple nodes allow exceeding the limit | SessionRegistry only stores state in per-node memory | Use a synchronized session management solution across nodes |
| JWT still works despite session logout | Stateless JWTs are not tracked by SessionRegistry | Use dedicated token management and revocation mechanisms |

## 9. Practice Exercises

1. Run the two-login test with the default configuration. Verify that the first session is marked expired and the second session can still access resources.
2. Add assertions reading SessionInformation before and after the old session's request to observe exactly when the session is invalidated.
3. Change `maxSessionsPreventsLogin` to `true`. Verify that the second login is rejected and the first session stays active.
4. Temporarily remove HttpSessionEventPublisher in a separate test environment and observe how the registry retains session records after a session is destroyed.
5. Create a custom principal without stable `equals`/`hashCode`, observe the session count behavior, and then fix it using user ID.
6. Scale the scenario to a multi-node application and evaluate how to share the session registry.
7. For a stateless JWT API, design a test limiting refresh tokens or active tokens instead of using SessionRegistry.

When testing session limits, clearly prove **how many active sessions one principal has, which policy marks a session expired or rejects logins, and how the affected session's next request is handled**. Checking only that a login response succeeds is not enough to confirm concurrency control is working.
