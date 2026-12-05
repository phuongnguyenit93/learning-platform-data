# Verifying Authentication Clearing, Session Invalidation, and Cookie Handling

## 1. Logout Must Clean Up Three Layers of State

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, logout testing needs to verify three related yet independent operations:

1. **Clearing Authentication from the SecurityContext** currently used in the request.
2. **Invalidating the HTTP session** on the server so the old session can no longer be used to restore login state.
3. **Clearing the session cookie on the client** via an expired Set-Cookie response.

If only the cookie is cleared while the server-side session remains valid, a client still holding the session ID can keep sending that ID. If only the session is invalidated while the response does not clear the cookie, the browser may still send the old cookie on future requests even though the server no longer has a matching session. If only Authentication in SecurityContextHolder is cleared without cleaning up the session/repository, the old state may be restored on another request depending on configuration.

This lesson shows how to configure and verify these three behaviors using **Spring Security**, **spring-security-test**, and **MockMvc** in a Servlet application. After this lesson, you will be able to:

- Distinguish clearing Authentication, clearing SecurityContext, invalidating a session, and deleting cookies.
- Configure LogoutHandler and LogoutSuccessHandler.
- Verify that Authentication has been cleared, the session is invalidated, and cookie deletion was requested.
- Verify that a logout request missing CSRF is rejected without losing the login session.
- Recognize the limits of MockMvc when testing cookies and real browser behavior.

## 2. Three Layers of State Have Distinct Roles

### 2.1. Authentication and SecurityContext

**Authentication** represents the authenticated user's identity and authorities. **SecurityContext** holds that Authentication. Within a Servlet request, **SecurityContextHolder** supplies the SecurityContext to the current processing flow.

Upon logout, Spring Security needs to remove Authentication from SecurityContext and clear SecurityContextHolder so the worker thread does not retain the logged-in identity. Clearing the holder is critical because threads may be reused for other requests.

### 2.2. HTTP Session and SecurityContextRepository

In stateful applications, **HttpSessionSecurityContextRepository** can save SecurityContext into HttpSession. A subsequent request using the same session reloads the SecurityContext and Authentication.

Therefore, merely clearing the context within one request without addressing the storage layer may not be enough to end a login session. Spring Security's default logout uses handlers that manage SecurityContext and sessions to clean up state according to configuration.

### 2.3. Browser Session Cookies

A cookie such as **JSESSIONID** usually carries only a session identifier. The cookie does not directly hold the SecurityContext or user passwords. The browser sends the cookie so the server can look up the matching session.

Upon logout, the response can send a **Set-Cookie** header with the same cookie name, an empty value, and an expired lifetime. This instructs the client to delete the cookie. It does not replace server-side session invalidation.

| Action | Target Layer | Appropriate Test Evidence |
| --- | --- | --- |
| Clear Authentication | SecurityContext / SecurityContextHolder | Authentication in the context is cleared; holder no longer has Authentication |
| Invalidate session | Server-side HttpSession | MockHttpSession reports invalid; subsequent request cannot restore login |
| Delete cookie | Response sent to client | Set-Cookie for the same cookie name has Max-Age=0 or Expires in the past |
| Verify complete logout | Combination of the above layers | Session invalid, Authentication cleared, cookie deletion directive present, and next request requires login |

## 3. LogoutHandler Performs State Cleanup

When a request matches LogoutFilter, Spring Security invokes the **LogoutHandler** instances and then invokes the **LogoutSuccessHandler**.

Key components:

- **SecurityContextLogoutHandler**: removes Authentication from SecurityContext, clears SecurityContextHolder, and invalidates HttpSession per configuration.
- **CookieClearingLogoutHandler**: sends expired cookies to the client.
- **CsrfLogoutHandler**: clears the CSRF token associated with the session or corresponding repository.
- **LogoutSuccessHandler**: produces the response after all LogoutHandlers have run, such as a redirect or HTTP 204.

General processing flow:

~~~mermaid
sequenceDiagram
    participant C as Browser / Client
    participant L as LogoutFilter
    participant H as LogoutHandler
    participant S as HttpSession
    participant R as Response
    C->>L: POST /logout + session + CSRF
    L->>H: Invoke logout handlers
    H->>H: Clear Authentication from SecurityContext
    H->>S: Invalidate session
    H->>R: Add expired Set-Cookie
    H-->>L: Cleanup complete
    L->>R: LogoutSuccessHandler builds response
    R-->>C: 204 or redirect + Set-Cookie
~~~

Standard logout configuration typically enables clearing Authentication and invalidating the session by default. Declaring both behaviors explicitly makes the policy easy to read and test. Cookies must be deleted explicitly if the application wants to send a cookie-deletion directive to the client.

## 4. Sample Application Configuration

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring MVC, and form login. The application has account alice and a profile endpoint requiring Authentication.

~~~java
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.context.SecurityContextHolder;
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
                .requestMatchers("/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .logoutSuccessHandler((request, response, authentication) -> {
                    boolean contextCleared =
                        SecurityContextHolder.getContext().getAuthentication() == null;
                    response.setHeader(
                        "X-Security-Context-Cleared",
                        Boolean.toString(contextCleared)
                    );
                    response.setStatus(HttpServletResponse.SC_NO_CONTENT);
                })
            )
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

The LogoutSuccessHandler in the example returns **204 No Content** to fit APIs or tests that want to inspect an explicit response. The **X-Security-Context-Cleared** header is only a diagnostic signal for the test example: it records that SecurityContextHolder has no Authentication at the moment the success handler runs. There is no need to expose this internal header in production applications.

Sample endpoint:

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

In the configuration:

- **invalidateHttpSession(true)** requests invalidating the current session.
- **clearAuthentication(true)** requests removing Authentication from SecurityContext.
- **deleteCookies("JSESSIONID")** adds a directive to expire the session cookie to the response.
- LogoutSuccessHandler runs after all LogoutHandlers, so it can verify that SecurityContextHolder has been cleared before returning the response.

If the application uses a custom session cookie name, pass that exact name instead of the default JSESSIONID.

## 5. Testing Login and Logout with MockMvc

The test needs to log in first to create a session containing an Authentication, then send the logout request using the **same session**. After logout, we inspect Authentication, the session, and cookies.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;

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
class LogoutStateCleanupTest {

    @Autowired
    MockMvc mockMvc;

    private MockHttpSession loginAsAlice() throws Exception {
        MvcResult result = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session = (MockHttpSession)
                result.getRequest().getSession(false);
        assertThat(session).isNotNull();

        Object saved = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(saved).isInstanceOf(SecurityContext.class);

        SecurityContext context = (SecurityContext) saved;
        assertThat(context.getAuthentication()).isNotNull();
        assertThat(context.getAuthentication().getName()).isEqualTo("alice");

        return session;
    }

    @Test
    void logoutClearsAuthenticationInvalidatesSessionAndExpiresCookie()
            throws Exception {
        MockHttpSession session = loginAsAlice();

        Object saved = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        SecurityContext context = (SecurityContext) saved;
        assertThat(context.getAuthentication().getName()).isEqualTo("alice");

        MvcResult logout = mockMvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
                .andExpect(status().isNoContent())
                .andExpect(header().string(
                    "X-Security-Context-Cleared", "true"))
                .andReturn();

        // SecurityContext was cleared before the success handler ran.
        assertThat(context.getAuthentication()).isNull();

        // Server-side session is no longer valid.
        assertThat(session.isInvalid()).isTrue();

        // Response instructs the client to delete the session cookie.
        Cookie[] cookies = logout.getResponse().getCookies();
        assertThat(cookies).anySatisfy(cookie -> {
            assertThat(cookie.getName()).isEqualTo("JSESSIONID");
            assertThat(cookie.getMaxAge()).isZero();
        });

        // A new request without a logged-in session must re-authenticate.
        mockMvc.perform(get("/profile"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void missingCsrfDoesNotClearAuthenticationOrInvalidateSession()
            throws Exception {
        MockHttpSession session = loginAsAlice();

        mockMvc.perform(post("/logout").session(session))
                .andExpect(status().isForbidden());

        assertThat(session.isInvalid()).isFalse();

        mockMvc.perform(get("/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

### 5.1. Why Hold a Reference to SecurityContext Before Logout?

The test retrieves the SecurityContext stored in the session before logout. After LogoutHandler runs, the Authentication inside that context is cleared. Inspecting this reference confirms that the Authentication state was cleaned up, while the header set by LogoutSuccessHandler confirms the holder has no Authentication at the end of the logout handler chain.

In custom applications, the repository may differ or context storage may not use the default session attribute. In such cases, test behavior against the contract of the repository and endpoint rather than relying on HttpSessionSecurityContextRepository's internal key.

### 5.2. Why Assert Session Invalidation Separately?

Clearing Authentication from SecurityContext and invalidating the session are two distinct operations. If only Authentication is cleared while the session remains alive, the session may continue holding other application data or be reused according to policy. If only the session is invalidated without clearing the current thread's context, code currently running may still hold an Authentication reference during the request.

Hence, the test separately asserts **context.getAuthentication() == null** and **session.isInvalid() == true**.

### 5.3. Why Must Failed CSRF Leave State Untouched?

With default CSRF protection, POST /logout without a valid token is blocked before LogoutFilter performs logout. The test verifies that the session stays valid and the user can still access the profile. This guarantees an invalid request cannot inadvertently terminate a session.

## 6. Handling Session Cookies Properly

### 6.1. deleteCookies Sends a Cookie Deletion Directive

The configuration:

~~~java
.logout(logout -> logout
    .logoutUrl("/logout")
    .deleteCookies("JSESSIONID")
)
~~~

tells Spring Security to send a cookie with the same name and an expired lifetime. In MockMvc, you can inspect response cookies:

~~~java
Cookie[] cookies = result.getResponse().getCookies();

assertThat(cookies).anySatisfy(cookie -> {
    assertThat(cookie.getName()).isEqualTo("JSESSIONID");
    assertThat(cookie.getMaxAge()).isZero();
});
~~~

A Max-Age of 0 tells the client to expire the cookie immediately. Some responses also include an Expires date in the past. When inspecting real responses, check the full Set-Cookie header because Path, Domain, Secure, HttpOnly, and SameSite attributes affect how browsers apply the cookie.

### 6.2. Path and Domain Must Match the Original Cookie

A cookie is identified by its name together with its Path/Domain scope. If the application issues the JSESSIONID cookie with a specific Path such as /myapp or a custom Domain, sending a deletion cookie with the right name but a mismatched Path/Domain may fail to delete the cookie the browser holds.

For custom cookies, you can construct a Cookie with matching attributes and use **CookieClearingLogoutHandler**:

~~~java
import jakarta.servlet.http.Cookie;
import org.springframework.security.web.authentication.logout.CookieClearingLogoutHandler;

Cookie sessionCookie = new Cookie("JSESSIONID", "");
sessionCookie.setPath("/myapp");
// If the original cookie had a Domain, set that exact Domain.
// sessionCookie.setDomain("example.com");

CookieClearingLogoutHandler clearSessionCookie =
        new CookieClearingLogoutHandler(sessionCookie);

// Inside LogoutConfigurer:
.logout(logout -> logout
    .addLogoutHandler(clearSessionCookie)
)
~~~

CookieClearingLogoutHandler sets the cookie's max-age to 0 upon logout. Configure Path/Domain to match the issued cookie. Avoid registering multiple handlers clearing the same cookie with differing attributes because browsers may receive inconsistent directives.

### 6.3. Clearing the Cookie Does Not Replace Invalidating the Session

Suppose the response sends an expired JSESSIONID while the server-side session remains valid. A client that copied the cookie earlier can still try sending back the old ID. Therefore, the application must invalidate the session or have an equivalent server-side mechanism.

Conversely, if the server invalidates the session without sending a cookie-deletion directive, the browser may keep sending the old cookie. The server will not find a valid session, yet the cookie remains on the client until it expires or is overwritten. That is why both sides should be tested.

## 7. When Are Additional LogoutHandlers Needed?

An application may store multiple kinds of state beyond SecurityContext and sessions. Upon logout, consider appropriate additional handlers:

| State to Clean Up | Possible Mechanism |
| --- | --- |
| SecurityContext and Authentication | SecurityContextLogoutHandler |
| Current HTTP session | SecurityContextLogoutHandler with invalidateHttpSession |
| Session cookie | CookieClearingLogoutHandler or deleteCookies |
| CSRF token | CsrfLogoutHandler in the standard logout chain |
| Remember-me cookie/token | RememberMeServices.logout or corresponding handler |
| Custom application-side state | Custom LogoutHandler |
| Stateless access token | Token revocation/introspection/denylist per architecture |

Not every system needs every handler. List all places where the application stores authentication state, refresh tokens, remember-me data, and cookies, then define the logout actions needed.

### JWTs Are Not Automatically Revoked When Deleting a Session

For self-contained JWTs verified independently on each request, logging out an HTTP session does not automatically expire the token. If the product needs to invalidate tokens before `exp`, it must implement mechanisms such as token revocation, denylists, introspection, or short-lived access tokens paired with revocable refresh tokens.

Removing a cookie containing a JWT from the browser only removes that client's cookie copy. It does not invalidate copies of the token that a user saved elsewhere.

## 8. Common Mistakes

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Session is invalid yet Authentication remains in code | A thread or custom code holds a reference to SecurityContext | Check SecurityContextHolder and context references after logout |
| Authentication cleared yet subsequent request stays logged in | Repository/session was not cleaned up or test accidentally uses mock identity | Check session, SecurityContextRepository, and remove @WithMockUser |
| Cookie does not disappear in the browser | Deletion cookie Path/Domain mismatches the original cookie | Inspect actual Set-Cookie header and cookie attributes |
| Response has expired cookie yet session remains accessible | Only cleared the cookie without invalidating the server-side session | Check session invalidation and try sending old session ID in an appropriate test env |
| POST logout returns 403 | Missing CSRF token or invalid token | Use .with(csrf()) and check CSRF repository |
| LogoutSuccessHandler still sees Authentication | Wrong handler order or SecurityContextLogoutHandler not invoked | Check registered LogoutHandlers and execution order |
| JWT still works after logout | Stateless JWTs do not depend on HTTP sessions | Design a token revocation mechanism if required |

## 9. Practice Exercises

1. Run the successful logout test and verify all three assertions: Authentication is cleared, session is invalid, and the JSESSIONID cookie has Max-Age equal to 0.
2. Remove the deleteCookies configuration and compare response cookies. The session is still invalid, yet the browser receives no cookie-deletion directive from that handler.
3. Set invalidateHttpSession(false) in a separate test profile. Observe the difference between clearing Authentication and keeping the session valid; do not use this setting as the default for standard logout.
4. Send POST /logout without a CSRF token. Verify that both the session and Authentication are preserved.
5. Change the cookie Path to /myapp and configure CookieClearingLogoutHandler with the matching Path. Check that Set-Cookie has the right scope.
6. If the application uses remember-me or refresh tokens, add the corresponding handler/revocation and write a test for that state.
7. For stateless JWTs, verify why deleting JSESSIONID does not invalidate already-issued tokens.

A complete logout test needs evidence across all three layers: **Authentication is no longer in SecurityContext, the server-side session is invalidated, and the response instructs the client to delete the cookie**. By testing each action separately and checking post-logout requests, you can catch bugs where one layer is cleaned up while another still preserves login state.
