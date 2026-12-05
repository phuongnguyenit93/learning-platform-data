# Session Fixation and Rotating Session IDs by Selected Strategy

## 1. Why Must the Session ID Change After Login?

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, we need to verify not only that a user logs in successfully and continues using the session, but also whether that session is protected when access privileges change.

**Session fixation** is an attack in which an attacker tricks a victim into using a session ID that the attacker already knows or can predict. If the victim logs in and the application keeps that same ID, the attacker can use the same ID to access the authenticated session. Therefore, after successful authentication, the application must change the session ID or create a new session according to an appropriate strategy.

This lesson focuses on **testing session ID rotation upon login with MockMvc** and how to verify Spring Security's session fixation strategies. After this lesson, you will be able to:

- Explain session fixation and distinguish it from session hijacking.
- Configure the **changeSessionId**, **migrateSession**, **newSession**, and **none** strategies.
- Record the session ID before authentication, then verify that the session ID changed after login.
- Verify whether application data in the session is preserved or discarded according to the strategy.
- Recognize the limits of MockHttpSession and what else needs verification on a real Servlet container.

## 2. Understanding Session Fixation

Suppose an application creates a session for an unauthenticated visitor. The session has ID **S1**. An attacker knows or forces the victim to use ID **S1**. The victim logs in successfully, yet the application continues using S1. Then the attacker can send requests with ID S1 and inherit the authenticated session.

Vulnerable flow:

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim
    participant App as Application
    A->>App: Create session, get ID S1
    A->>V: Trick victim into using session ID S1
    V->>App: Log in with session S1
    App-->>V: Auth succeeds, still keeps S1
    A->>App: Send request with S1
    App-->>A: May recognize it as an authenticated session
~~~

The defense is to **change the session ID after successful authentication**. If the initial ID is S1, the application switches to ID S2. An attacker who only knows S1 will not be able to use the old ID to access the new session.

~~~mermaid
sequenceDiagram
    participant V as Victim
    participant App as Application
    participant A as Attacker
    V->>App: Log in with session ID S1
    App->>App: Authentication succeeds
    App->>App: Change session ID S1 to S2
    App-->>V: Return response with session ID S2
    A->>App: Send request with ID S1
    App-->>A: No longer an authenticated session
~~~

**Session fixation differs from session hijacking.** Fixation starts with the attacker knowing or imposing an ID on the victim before login. Hijacking typically involves an attacker stealing an active session ID after the user has logged in. Changing the ID upon authentication defends against fixation; it does not replace cookie protections, HTTPS, XSS defenses, or detecting stolen sessions.

## 3. Session Fixation Strategies in Spring Security

Spring Security provides session fixation handling strategies through the **sessionManagement** configuration. For Servlet 3.1 and later, the default strategy is typically **changeSessionId**; on older Servlet environments, Spring Security may use **migrateSession**. You can configure it explicitly so the behavior is clear and easy to test.

| Strategy | Behavior | Application Session Attributes |
| --- | --- | --- |
| **changeSessionId** | Calls the Servlet API `HttpServletRequest.changeSessionId()` to rotate the current session's ID | Keeps the same session and its attributes |
| **migrateSession** | Invalidates the old session, creates a new session, and copies attributes from the old session | Application attributes are transferred to the new session |
| **newSession** | Creates a clean new session without copying old application attributes | Old application attributes are discarded; required Spring Security attributes are handled separately |
| **none** | Performs no session fixation protection | Keeps the old session ID |

### 3.1. changeSessionId

This is the right choice for modern Servlet APIs. The container rotates the current session's ID via **changeSessionId()**. The session object and its attributes remain intact; only the session identifier changes.

For example: before login, the session has ID S1 and attribute `cartId`. After login, the session has ID S2, while `cartId` remains. This is the expected behavior when the application needs to keep a guest's shopping cart or navigation state from before login.

### 3.2. migrateSession

This strategy creates a new session after login while copying existing attributes from the old session to the new one. The old session is invalidated. It is useful when pre-login application state must carry over into the authenticated session and compatibility is needed with Servlet containers that do not support in-place ID rotation.

### 3.3. newSession

This strategy creates a new session without transferring ordinary application attributes from the old session. Required Spring Security attributes are handled by their own mechanism. Choose this strategy when the application wants to discard session state created by an unauthenticated client, accepting that data such as a temporary shopping cart will not be kept.

### 3.4. none

This strategy keeps the original session ID and performs no anti-fixation measures. This is generally not an appropriate choice for applications using session-based login. Use it only when there is a specific architectural requirement and the risks have been fully assessed.

## 4. Sample Application Configuration

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, a **Spring MVC (Servlet)** application, and form login. User alice has the USER role; the profile endpoint requires only authentication.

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
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
                .sessionFixation(fixation -> fixation.changeSessionId())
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
                .build()
        );
    }
}
~~~

To test continued session usage after login, the controller can return the current username:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @GetMapping("/api/profile")
    String profile(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

Key points in the configuration:

- **IF_REQUIRED** allows creating a session when needed.
- **changeSessionId()** explicitly specifies the ID rotation strategy upon successful authentication.
- **formLogin()** enables Spring Security's standard form authentication flow.
- **/api/profile** requires a valid Authentication.

In real applications, choose a strategy based on your product's state-persistence requirements and Servlet container capabilities. Do not pick **none** merely for the convenience of preserving the old ID or attributes.

## 5. Testing Session ID Rotation with MockMvc

The goal of the test is to create a session **before login**, record its initial ID, and then send the login request using that session. Once login succeeds, the test retrieves the session from the login request and compares the IDs.

Test dependencies such as **spring-boot-starter-test** and **spring-security-test** are required. The example below uses JUnit 5, AssertJ, and MockMvc.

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
class SessionFixationMockMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void loginChangesSessionIdAndPreservesApplicationAttributes()
            throws Exception {
        // Session exists before the user authenticates.
        MockHttpSession beforeLogin = new MockHttpSession();
        beforeLogin.setAttribute("cartId", "CART-42");
        String originalId = beforeLogin.getId();

        MvcResult loginResult = mockMvc.perform(post("/login")
                    .session(beforeLogin)
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        // Retrieve the session after authentication; do not rely on the old ID.
        MockHttpSession afterLogin = (MockHttpSession)
                loginResult.getRequest().getSession(false);

        assertThat(afterLogin).isNotNull();
        assertThat(afterLogin.getId()).isNotEqualTo(originalId);

        // changeSessionId rotates the same session's ID without replacing the object.
        assertThat(afterLogin).isSameAs(beforeLogin);
        assertThat(afterLogin.getAttribute("cartId")).isEqualTo("CART-42");

        Object savedContext = afterLogin.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(savedContext).isInstanceOf(SecurityContext.class);

        SecurityContext context = (SecurityContext) savedContext;
        assertThat(context.getAuthentication().getName()).isEqualTo("alice");

        // The post-authentication session continues to work for protected resources.
        mockMvc.perform(get("/api/profile").session(afterLogin))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

### 5.1. Why Create a Session Before Login?

If the test simply sends POST login without a prior session, Spring Security can create a session after authentication to store the SecurityContext. The test would then have no **old ID** to compare against. A successful response alone does not prove the anti-fixation measure rotated the ID.

By creating a **MockHttpSession** beforehand, saving `originalId`, and passing that session into POST login, the test accurately reproduces the precondition of session fixation: an unauthenticated session existing before the user logs in.

### 5.2. Why Retrieve the Session After the Login Request?

Spring Security may rotate the session ID or replace the old session with a new session depending on the strategy. Therefore, always retrieve the active session from the processed request:

~~~java
MockHttpSession afterLogin = (MockHttpSession)
        loginResult.getRequest().getSession(false);
~~~

Do not continue relying on the old ID or assume the pre-login and post-login sessions are the same object. Comparing the objects means different things depending on the strategy: **changeSessionId** keeps the object, whereas **migrateSession** and **newSession** create a new session object.

## 6. Testing the Other Strategies

You can change the configuration in SecurityFilterChain to verify each strategy's behavior. Enable only one strategy at a time in the test context.

### 6.1. migrateSession: New Session, Attributes Migrated

Replace the configuration with:

~~~java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
    .sessionFixation(fixation -> fixation.migrateSession())
)
~~~

Key assertions after login:

~~~java
assertThat(afterLogin).isNotNull();
assertThat(afterLogin).isNotSameAs(beforeLogin);
assertThat(afterLogin.getId()).isNotEqualTo(originalId);
assertThat(beforeLogin.isInvalid()).isTrue();
assertThat(afterLogin.getAttribute("cartId")).isEqualTo("CART-42");
~~~

Here, the new session receives a new ID and retains the `cartId` attribute copied by the migrate strategy. The old session is invalidated. Afterwards, you can call `GET /api/profile` with `afterLogin` to confirm that Authentication was still saved and restored.

### 6.2. newSession: New Session, Old Application Attributes Dropped

Configuration:

~~~java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
    .sessionFixation(fixation -> fixation.newSession())
)
~~~

Focused assertions:

~~~java
assertThat(afterLogin).isNotNull();
assertThat(afterLogin).isNotSameAs(beforeLogin);
assertThat(afterLogin.getId()).isNotEqualTo(originalId);
assertThat(beforeLogin.isInvalid()).isTrue();
assertThat(afterLogin.getAttribute("cartId")).isNull();
~~~

Do not assert that every attribute on the new session is empty: Spring Security may store required security attributes in the new session. What needs to be verified here is that old application attributes such as `cartId` were not carried over. You should still test that a post-login request can access the protected endpoint.

### 6.3. none: Session ID Unchanged

Illustrative configuration:

~~~java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
    .sessionFixation(fixation -> fixation.none())
)
~~~

With this strategy, the old session is kept:

~~~java
assertThat(afterLogin).isSameAs(beforeLogin);
assertThat(afterLogin.getId()).isEqualTo(originalId);
assertThat(afterLogin.getAttribute("cartId")).isEqualTo("CART-42");
~~~

This test illustrates the behavior of a configuration with no session fixation protection. It helps highlight differences among the strategies and is **not a production configuration recommendation**.

### 6.4. Summary Table of Expected Results

| Strategy | Post-Login ID | Session Object | Old Application Attributes | Old Session |
| --- | --- | --- | --- | --- |
| **changeSessionId** | Differs from pre-login ID | Same object | Preserved | Remains the current session with a new ID |
| **migrateSession** | Differs from pre-login ID | New object | Copied | Invalidated |
| **newSession** | Differs from pre-login ID | New object | Not copied | Invalidated |
| **none** | Keeps old ID | Same object | Preserved | Remains valid |

When testing strategies, do not only assert that the ID changed. Also check the **session object**, **application attributes**, **SecurityContext**, and a **post-authentication request**. These assertions tell you whether the active policy matches your state-persistence requirements.

## 7. Common Mistakes When Testing Session Fixation

| Symptom | Possible Cause | How to Address |
| --- | --- | --- |
| Pre- and post-login IDs are identical | Using the **none** strategy, auth bypasses the session strategy, or the test had no pre-login session | Inspect SecurityFilterChain and create a session before authentication |
| Cannot retrieve session after login | Login failed, filters did not run, or the app does not persist context in session | Check redirect, credentials, filter chain, and repository |
| Shopping cart attribute disappears | Using **newSession** or a custom strategy that does not migrate attributes | Choose **changeSessionId** or **migrateSession** if data must be kept |
| Old session is invalid when expecting same object | Using **migrateSession** or **newSession** | Check the configured strategy |
| Test returns 403 on POST /login | Missing CSRF token | Add **.with(csrf())** |
| Test returns 200 even without logging in | Security filters disabled or test uses **@WithMockUser** | Enable the filter chain and use a real login flow |
| Session ID does not appear to change in test environment | Mock request does not simulate the required container behavior, or custom auth skips the session strategy | Check MockMvc setup; add integration tests on a Servlet container |

### Custom Authentication Must Invoke the Session Strategy

Spring Security's standard authentication filters already integrate session management. However, if an application writes its own controller or service that calls `AuthenticationManager.authenticate(...)` and manually sets Authentication on SecurityContext, do not assume the session fixation strategy will run automatically.

A custom authentication flow must properly integrate the configured **SessionAuthenticationStrategy**, while also saving the SecurityContext via the appropriate repository. Missing this step can let a login test appear to succeed while the session ID does not rotate or the next request receives no Authentication. The exact design depends on the Spring Security version and how the application manages authentication.

## 8. MockMvc Limits and Practice

**MockMvc** simulates requests/responses inside a Servlet application, while **MockHttpSession** simulates sessions for testing. They help verify ID rotation logic and attribute retention per strategy, but do not replace testing against a real Servlet container.

Additional behaviors to verify in an integration environment when required by the application include:

- The new session cookie is sent back to the client in the post-login response.
- The client stops sending the old ID cookie and sends the new cookie on the next request.
- The container rejects the old session ID after it has been rotated or invalidated.
- Distributed session stores, reverse proxies, and cookie settings work properly in multi-instance deployments.
- HTTPS, **Secure**, **HttpOnly**, **SameSite** cookie flags, and lifetime policies are configured appropriately.

MockMvc with MockHttpSession does not itself prove these cookie attributes or network behaviors. To test them, run the application on a real HTTP server and use a client capable of storing and sending cookies.

Practice exercises:

1. Run the test with **changeSessionId**. Record the pre-login and post-login IDs; verify the two IDs differ while the `cartId` attribute remains intact.
2. Switch to **migrateSession**. Check for a new session object, invalidated old session, and copied `cartId`.
3. Switch to **newSession**. Check that `cartId` is gone, while a post-login request still receives a valid Authentication.
4. Try **none** in a separate test environment. Confirm that the ID stays unchanged and explain the risk of using this strategy in a session-authenticated app.
5. Write a custom authentication flow yourself. Verify whether the session fixation strategy is actually invoked and whether the SecurityContext is saved.
6. Extend integration tests to observe the session cookie in the login response and the cookie sent back in the subsequent request.

A solid session fixation test must create a **pre-authentication session**, prove the ID changes after login according to the chosen strategy, and verify that application state is preserved or discarded intentionally. That way, the test validates both fixation protection and that session usage is not inadvertently broken.
