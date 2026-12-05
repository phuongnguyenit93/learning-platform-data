# Remember-Me After Logout or Session Expiration

## 1. Remember-Me Maintains Login When the Session Is Gone

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, users can select **Remember me** when logging in to remain recognized after the HTTP session expires or the browser is reopened. This is an additional cookie-based authentication mechanism, not an infinite extension of the current session.

When the session expires, a still-valid remember-me cookie can be used by Spring Security to re-authenticate the user. Conversely, after the user explicitly logs out, the application must delete the cookie and handle the remember-me token according to the type of service in use. Tests must distinguish two situations: **the session expired while the user opted to be remembered**, and **the user logged out and must not be auto-logged in again**.

This lesson focuses on verifying that behavior using **MockMvc** and **spring-security-test** in a Servlet application. After this lesson, you will be able to:

- Configure remember-me with form login and cookie lifetime.
- Verify that a remember-me cookie is issued when the user checks the checkbox.
- Verify that a valid cookie restores Authentication after session expiration.
- Verify that a user who did not check remember-me must log in again when the session expires.
- Verify that logout deletes the cookie and revokes persistent remember-me tokens.
- Distinguish token-based remember-me from persistent-token remember-me, especially when a cookie has been copied.

## 2. How Does Remember-Me Work?

In form login, the user submits an extra **remember-me** parameter when checking the checkbox. Spring Security authenticates the credentials as usual, after which RememberMeServices issues a cookie. On a subsequent request, if SecurityContext does not yet have an Authentication, **RememberMeAuthenticationFilter** can read the cookie and restore Authentication.

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as Spring Security
    participant S as HttpSession
    participant R as Remember-me service
    B->>F: POST /login + credentials + remember-me
    F->>F: Authenticate username/password
    F->>S: Save SecurityContext
    F->>R: Issue remember-me cookie
    R-->>B: Set-Cookie: remember-me
    Note over B,S: Session expires or is lost
    B->>F: GET /profile + remember-me cookie
    F->>R: Validate cookie
    R-->>F: Authentication restored
    F-->>B: 200 OK
~~~

Remember-me is typically triggered when a request has no authenticated Authentication in SecurityContext. If the session is still valid, Spring Security can load Authentication from the session without consulting the remember-me cookie. Thus, to test the post-session-expiration scenario properly, the test must omit the old session from the request and send only the remember-me cookie.

**Remember-me is not the session.** The remember-me cookie has its own lifetime and authentication data. A session can expire while the remember-me cookie remains valid; a new request can then produce a new Authentication and possibly create a new session depending on configuration.

## 3. Two Types of RememberMeServices and Differences on Logout

Spring Security offers two common implementations:

| Mechanism | Cookie Data | Server-Side Verification | Ability to Revoke a Copied Cookie |
| --- | --- | --- | --- |
| **TokenBasedRememberMeServices** | Username, expiration, and signature generated with a key | Verifies signature, expiration, and user details | No per-token record to revoke; a copied cookie can stay valid until expiration or until the signature becomes invalid |
| **PersistentTokenBasedRememberMeServices** | Series and random token | Looks up token in PersistentTokenRepository; token rotates on use | Can revoke tokens server-side; logout when Authentication is present removes the user's persistent tokens from the repository |

Without configuring a PersistentTokenRepository, Spring Security typically uses the token-based mechanism. Logout sends an expired cookie to the browser. This causes a well-behaved browser to stop sending the cookie, yet **cannot revoke a copy of the cookie that someone else already saved beforehand**.

With persistent remember-me, tokens are stored on the server. When logging out with an active Authentication, PersistentTokenBasedRememberMeServices can remove the user's tokens from the repository. When the old cookie is replayed, the token no longer exists and cannot restore Authentication.

Therefore, if the security requirement is that **logout must invalidate even a copied remember-me cookie**, choose a server-stateful mechanism and test token revocation. Checking only for an expired Set-Cookie is not enough to prove token revocation.

## 4. Sample Application Configuration with Persistent Remember-Me

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring MVC, form login, and a PersistentTokenRepository. In tests you can use **InMemoryTokenRepositoryImpl**; production applications typically use **JdbcTokenRepositoryImpl** or an appropriate persistent repository.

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
import org.springframework.security.web.authentication.rememberme.InMemoryTokenRepositoryImpl;
import org.springframework.security.web.authentication.rememberme.PersistentTokenRepository;

@Configuration
class SecurityConfig {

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

    @Bean
    PersistentTokenRepository persistentTokenRepository() {
        // Use in-memory only for tests or simple examples.
        // Production should use a durable repository such as JDBC.
        return new InMemoryTokenRepositoryImpl();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            UserDetailsService users,
            PersistentTokenRepository tokenRepository) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .rememberMe(remember -> remember
                .key("test-only-remember-me-key")
                .rememberMeParameter("remember-me")
                .rememberMeCookieName("remember-me")
                .tokenValiditySeconds(14 * 24 * 60 * 60)
                .userDetailsService(users)
                .tokenRepository(tokenRepository)
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .deleteCookies("JSESSIONID", "remember-me")
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
            );

        return http.build();
    }
}
~~~

**The key in the example is for testing only.** Production applications must load the key from appropriate secret configuration and never commit keys to a repository. With a JDBC repository, create the persistent token table according to Spring Security's schema or project-managed migrations; do not enable automatic table creation in production when schemas are managed separately.

Protected endpoint:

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

Default form login uses the **remember-me** parameter. When the user submits the checkbox value, RememberMeServices creates a cookie named **remember-me** per configuration. Standard logout also invokes RememberMeServices as a LogoutHandler to clear the cookie and handle the corresponding token.

## 5. Testing Remember-Me After Session Expiration

The most important test logs in with the remember-me checkbox, captures the cookie, invalidates the session, and sends a new request **with only the remember-me cookie**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.authentication.rememberme.PersistentTokenRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class RememberMeSessionTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    PersistentTokenRepository tokenRepository;

    record LoginState(MockHttpSession session, Cookie rememberMeCookie) {}

    @BeforeEach
    void clearAliceTokens() {
        tokenRepository.removeUserTokens("alice");
    }

    private LoginState login(boolean rememberMe) throws Exception {
        var request = post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "secret");

        if (rememberMe) {
            request.param("remember-me", "true");
        }

        MvcResult result = mockMvc.perform(request)
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) result.getRequest().getSession(false);
        assertThat(session).isNotNull();

        Cookie cookie = result.getResponse().getCookie("remember-me");
        if (rememberMe) {
            assertThat(cookie).isNotNull();
            assertThat(cookie.getMaxAge()).isPositive();
        } else {
            assertThat(cookie).isNull();
        }

        return new LoginState(session, cookie);
    }

    @Test
    void rememberMeCookieRestoresAuthenticationAfterSessionExpires()
            throws Exception {
        LoginState state = login(true);

        // Simulate session expiration; keep the remember-me cookie on the client.
        state.session().invalidate();

        mockMvc.perform(get("/profile").cookie(state.rememberMeCookie()))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void withoutRememberMeUserMustLoginAgainAfterSessionExpires()
            throws Exception {
        LoginState state = login(false);

        state.session().invalidate();

        mockMvc.perform(get("/profile"))
                .andExpect(status().is3xxRedirection());
    }
}
~~~

The first test verifies that the remember-me cookie can restore Authentication after the session is gone. The second test shows that without selecting remember-me, once the session expires, a new request without an authentication cookie must go back to the login page.

**Do not pass an invalidated session into the new request.** Omit the old session from the request and send only the cookie under test. MockMvc does not preserve cookies across perform calls; **.cookie(...)** simulates the browser sending the cookie on a new request.

### 5.1. Distinguishing Session Expiration from Logout

Session expiration is a natural state of the session lifecycle. If the remember-me cookie is still valid, the user can be re-authenticated. Logout is an explicit action to terminate login state; with persistent remember-me, the server-side token must also be revoked.

Do not use **session.invalidate()** as a substitute for testing logout. It only simulates an expired or destroyed session, does not invoke LogoutHandler, and does not send a directive to delete the remember-me cookie.

## 6. Testing That Logout Deletes the Cookie and Revokes the Persistent Token

With the persistent repository configuration in section 4, we test both cookie expiration and that the old cookie cannot restore Authentication after logout.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

@Test
void logoutExpiresRememberMeCookieAndRevokesPersistentToken()
        throws Exception {
    LoginState state = login(true);

    // Verify the session works before logout.
    mockMvc.perform(get("/profile").session(state.session()))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

    MvcResult logout = mockMvc.perform(post("/logout")
                .session(state.session())
                .cookie(state.rememberMeCookie())
                .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    assertThat(state.session().isInvalid()).isTrue();

    Cookie expiredCookie = logout.getResponse().getCookie("remember-me");
    assertThat(expiredCookie).isNotNull();
    assertThat(expiredCookie.getMaxAge()).isZero();

    // Simulate a client that kept the old cookie and resends it after logout.
    // PersistentTokenRepository has revoked the token, so the old cookie is rejected.
    mockMvc.perform(get("/profile").cookie(state.rememberMeCookie()))
            .andExpect(status().is3xxRedirection());
}
~~~

This test lives in the same class with the **login(true)** helper and the PersistentTokenRepository configuration from section 4. Upon logout, the session has an Authentication, so RememberMeServices can identify the user and delete their persistent tokens from the repository. A post-logout request resending the old cookie will fail to restore Authentication.

If only TokenBasedRememberMeServices is used, asserting that replaying the old cookie is rejected is **incorrect**: a copied cookie can remain valid until expiration or until the key/password changes. With the token-based mechanism, tests should check that the logout response sends an expired cookie and that a request without the cookie is rejected; do not assert that the server revoked a copied cookie.

## 7. Testing That Logout Missing CSRF Preserves Remember-Me

With form login and CSRF enabled, POST /logout without a valid token must be rejected before LogoutHandler clears the session or remember-me token.

~~~java
@Test
void missingCsrfDoesNotRevokeRememberMeOrInvalidateSession()
        throws Exception {
    LoginState state = login(true);

    mockMvc.perform(post("/logout")
                .session(state.session())
                .cookie(state.rememberMeCookie()))
            .andExpect(status().isForbidden());

    assertThat(state.session().isInvalid()).isFalse();

    mockMvc.perform(get("/profile").session(state.session()))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

    // If the session expires, the remember-me cookie can still re-authenticate.
    state.session().invalidate();

    mockMvc.perform(get("/profile").cookie(state.rememberMeCookie()))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
}
~~~

This test distinguishes a rejected logout request from a successful logout. If the session/token is cleared despite missing CSRF, inspect the filter chain, CSRF matcher, and custom handlers.

## 8. Token Rotation and Detecting Cookie Reuse

With **PersistentTokenBasedRememberMeServices**, the token is rotated after a cookie is successfully used. The new cookie holds a new token; the old token is no longer the current token for that series. This mechanism helps detect reuse of an old token, which can happen when a cookie has been copied.

Therefore, when a post-session-expiry request is authenticated via persistent remember-me, the response may send a new remember-me cookie. The client needs to use the new cookie on the next request.

| Scenario | Expected Behavior with Persistent Remember-Me |
| --- | --- |
| Session expires, current cookie still valid | Authentication is restored |
| Valid cookie is used | Token rotates and a new cookie is sent |
| Previously used old cookie is replayed | Token mismatch; can trigger reuse detection handling |
| Logout while Authentication is still in session | User's persistent tokens are deleted |
| Cookie replayed after logout | Authentication cannot be restored |

Do not reuse the same old persistent cookie multiple times across tests without updating to the new cookie from the response. With a shared in-memory repository in a test suite, clear the user's tokens in **@BeforeEach** or create a separate repository per test context so state from one test does not affect another.

## 9. Common Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Session expires yet request redirects to login | Remember-me cookie not sent, cookie expired, or remember-me not configured | Check checkbox, cookie response, key, UserDetailsService, and token repository |
| Remember-me checked yet no cookie issued | Wrong checkbox parameter or RememberMeServices not enabled | Check rememberMeParameter and rememberMe configuration |
| Cookie present yet does not restore Authentication | Invalid signature/token, user deleted, or persistent token absent from repository | Check key, user, expiration, and repository |
| Logout deletes cookie yet copied cookie still works | Using TokenBasedRememberMeServices without server-side revocation state | Choose a persistent token repository if copied cookies must be revocable |
| Session stays valid after logout | Request did not match logout URL/method, missing CSRF, or wrong session in test | Check POST /logout, CSRF, and MockHttpSession |
| Browser does not store the new cookie | Path, Domain, Secure, SameSite, or Max-Age mismatch | Inspect full Set-Cookie via an HTTP client/browser |
| Test passes alone, fails in suite | PersistentTokenRepository shares data across tests | Clear tokens or isolate repository per test |
| Old cookie replay test yields wrong result | Expecting token-based service to revoke like persistent token | Identify which RememberMeServices implementation is configured |

## 10. Practice Exercises

1. Log in with and without the remember-me parameter; compare the issued cookies.
2. Invalidate the session while keeping the remember-me cookie; verify that a new request with the cookie is re-authenticated.
3. Repeat with an account that did not check remember-me; verify that a post-session-expiry request redirects to login.
4. Log out using POST and a CSRF token; check that the remember-me cookie expires, the session is invalid, and replaying the cookie is rejected with the persistent repository.
5. Remove the CSRF token from the logout request; verify that both the session and remember-me token remain usable.
6. Try TokenBasedRememberMeServices in a separate test. Distinguish the browser receiving an expired cookie from revoking a previously copied cookie.
7. With a JDBC token repository, verify that the persistent token record is created, updated on rotation, and deleted on logout.

Remember-me must be tested across both lifecycles: **when the session expires while the cookie remains valid, the user is recognized again**, whereas **logout must delete the cookie on the client and revoke the server-side token if the application uses persistent remember-me**. Clearly distinguishing these two behaviors keeps tests from confusing a normal session timeout with an explicit user logout.
