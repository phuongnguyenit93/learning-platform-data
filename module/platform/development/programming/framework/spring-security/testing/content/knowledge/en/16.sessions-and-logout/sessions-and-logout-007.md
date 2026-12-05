# Logout with Properly Configured URL, HTTP Method, and CSRF

## 1. Logout Is a Protected Request

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, logout testing must confirm that only the proper request ends the login session. A request with the wrong URL, wrong HTTP method, or missing CSRF token must never inadvertently log a user out.

For Servlet applications using form login, Spring Security provides **LogoutFilter** to match logout requests, invoke handlers that clear security state, and forward to a success page or handler. The logout request must match both the configured **URL and HTTP method**. When CSRF is enabled (default), standard logout uses **POST** and requires a valid token.

After this lesson, you will be able to:

- Understand Spring Security's default logout URL and HTTP method.
- Distinguish a GET logout confirmation page from a POST request that actually executes logout.
- Configure the logout URL, success URL, and cookie deletion.
- Test valid POST logout, missing CSRF, wrong method, and wrong URL using MockMvc.
- Verify that the session is invalidated and subsequent requests must log in again.
- Distinguish HTTP session-based logout from bearer token revocation in stateless APIs.

## 2. LogoutFilter Matches URL and HTTP Method

In the default form login configuration, Spring Security uses the path **/logout** for logout. When CSRF protection is enabled, the default request to perform logout is:

~~~http
POST /logout
Content-Type: application/x-www-form-urlencoded

_csrf=<valid-token>
~~~

**GET /logout does not perform logout** in the default configuration with CSRF enabled. If the default logout page is enabled, GET /logout may display a confirmation page containing a form that submits POST with a CSRF token. When using a custom logout page or disabling the default page, the GET response may differ; the key point is that GET does not match LogoutFilter's POST matcher.

~~~mermaid
flowchart TD
    A["Request arrives at application"] --> B{"Does URL match /logout?"}
    B -->|No| C["Continue filter chain normally"]
    B -->|Yes| D{"Is HTTP method POST?"}
    D -->|No| E["Do not perform logout"]
    D -->|Yes| F{"Valid CSRF token?"}
    F -->|No| G["403 Forbidden"]
    F -->|Yes| H["LogoutFilter invokes LogoutHandler"]
    H --> I["Clear Authentication / invalidate session"]
    I --> J["LogoutSuccessHandler"]
    J --> K["Redirect or success response"]
~~~

If CSRF is disabled, the default logout matcher can accept different HTTP methods. That does not mean you should use GET for logout. GET is expected to be a safe operation that does not mutate server state; to prevent unintended logouts caused by links, crawlers, or prefetching, keep logout on POST with CSRF for session-based browser applications.

## 3. Configuring Logout in a Servlet Application

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring MVC, form login, and sessions. The application has user alice and a profile endpoint requiring authentication.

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
                .requestMatchers("/profile").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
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

In the configuration above:

- **logoutUrl("/logout")** sets the logout path. When CSRF is enabled, the request must be POST by default.
- **logoutSuccessUrl("/login?logout")** redirects after a successful logout. The target URL should be publicly accessible.
- **invalidateHttpSession(true)** requests invalidating the current HTTP session.
- **clearAuthentication(true)** removes Authentication from the SecurityContext.
- **deleteCookies("JSESSIONID")** instructs the response to expire the client-side session cookie by the same name.

Invalidating the session and clearing Authentication are also the defaults of standard logout configuration; declaring them explicitly in the example clarifies intent and makes the policy easier to review. Deleting the cookie in the browser is a separate step: **clearing the cookie does not replace server-side session invalidation**, and invalidating the server-side session does not guarantee all related cookies are removed from the client.

If the application uses a custom session cookie name, delete that exact configured cookie name. If there are multiple cookies or multiple authentication mechanisms, explicitly identify which cookies/tokens belong to the session being ended.

## 4. Changing the Logout URL or Defining a Custom Matcher

If the application wants to use **/signout**, change the logout URL:

~~~java
.logout(logout -> logout
    .logoutUrl("/signout")
    .logoutSuccessUrl("/login?logout")
)
~~~

With CSRF protection enabled, Spring Security continues to require POST for the new logout URL. The old **POST /logout** request is no longer the configured logout URL; **POST /signout** now performs logout.

If you need explicit control over both path and method, set an explicit matcher:

~~~java
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

.logout(logout -> logout
    .logoutRequestMatcher(
        new AntPathRequestMatcher("/signout", "POST")
    )
    .logoutSuccessUrl("/login?logout")
)
~~~

The matcher above matches only **POST /signout**. Keep CSRF protection enabled and send a valid token for this request. For applications on newer Spring Security versions, check the matcher API appropriate to your project's version; the goal remains restricting both path and HTTP method accurately.

Do not configure logout on GET just for the convenience of placing a link. If a user clicks a GET link, browsers, crawlers, or prefetch mechanisms can trigger state changes unexpectedly. For applications using cookie sessions, use a POST form with a CSRF token.

## 5. Testing Logout with MockMvc

The test suite below verifies that the logout request actually goes through the filter chain. The test logs in as alice first, captures the session from the login request, and then sends the logout request using that exact session.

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
class LogoutRequestTest {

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
        assertThat(((SecurityContext) saved).getAuthentication().getName())
                .isEqualTo("alice");

        return session;
    }

    @Test
    void postLogoutWithValidCsrfInvalidatesSession() throws Exception {
        MockHttpSession session = loginAsAlice();

        mockMvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/login?logout"));

        assertThat(session.isInvalid()).isTrue();

        mockMvc.perform(get("/profile"))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void postLogoutWithoutCsrfIsRejectedAndKeepsLogin() throws Exception {
        MockHttpSession session = loginAsAlice();

        mockMvc.perform(post("/logout").session(session))
                .andExpect(status().isForbidden());

        assertThat(session.isInvalid()).isFalse();

        mockMvc.perform(get("/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void getLogoutDoesNotPerformLogout() throws Exception {
        MockHttpSession session = loginAsAlice();

        // GET may render a confirmation page or another response per config.
        // Verify security behavior rather than depending on page content.
        mockMvc.perform(get("/logout").session(session));

        assertThat(session.isInvalid()).isFalse();

        mockMvc.perform(get("/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

### 5.1. Verifying Successful Logout

The **postLogoutWithValidCsrfInvalidatesSession** test checks three outcomes:

1. POST /logout carries the logged-in session and a valid CSRF token.
2. The response redirects to /login?logout as configured.
3. The old session is invalidated and a subsequent request without an authenticated session must log in again.

This provides evidence for the URL, method, CSRF, and session termination behavior. If the application uses a custom LogoutSuccessHandler, replace the redirect assertion with the status/headers/body that the actual handler returns.

### 5.2. Missing CSRF Token Must Be Rejected

The **postLogoutWithoutCsrfIsRejectedAndKeepsLogin** test sends POST logout without a token. With CSRF enabled, the request is blocked with **403 Forbidden** before LogoutFilter completes the operation. The session remains valid and the user can still access the profile.

This is critical: a rejected logout request must not accidentally wipe out the login session. If a test finds the session invalidated despite a missing token, check the filter chain configuration, CSRF matcher, and custom logout handlers.

### 5.3. GET /logout Must Not Mutate State

The **getLogoutDoesNotPerformLogout** test does not hardcode a GET status because the outcome depends on whether the application includes the default logout confirmation page. The test only verifies that the session remains valid and the user can still read the profile after GET.

If the application configures a custom matcher so that GET also executes logout, this test will catch that behavior. For browser applications using sessions, keep logout on POST with CSRF.

## 6. Testing Custom URLs and Wrong Methods

Suppose the logout configuration has changed to **/signout**. A dedicated test must verify that the old URL does not perform logout, while the new URL with POST and CSRF does.

~~~java
@Test
void oldLogoutUrlDoesNotMatchCustomLogoutEndpoint() throws Exception {
    MockHttpSession session = loginAsAlice();

    mockMvc.perform(post("/logout")
                .session(session)
                .with(csrf()));

    assertThat(session.isInvalid()).isFalse();

    mockMvc.perform(get("/profile").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
}

@Test
void configuredLogoutUrlWithPostAndCsrfLogsOut() throws Exception {
    MockHttpSession session = loginAsAlice();

    mockMvc.perform(post("/signout")
                .session(session)
                .with(csrf()))
            .andExpect(status().is3xxRedirection());

    assertThat(session.isInvalid()).isTrue();
}
~~~

These two tests belong to a **test context configured with .logoutUrl("/signout")**; do not run them against the default /logout configuration. To test the matcher properly, ensure the test application context actually loads the custom configuration and the filter chain is active.

If using an explicit **AntPathRequestMatcher("/signout", "POST")**, the test should also send GET /signout and verify that the session is not invalidated. Likewise, when switching to another path, check both the old path and the new path to avoid duplicate rules or overly broad matchers.

## 7. Logout Handlers and LogoutSuccessHandler

When LogoutFilter receives a request matching its matcher, it invokes the **LogoutHandler** instances and then invokes the **LogoutSuccessHandler**.

| Component | Role |
| --- | --- |
| **SecurityContextLogoutHandler** | Clears Authentication, cleans up SecurityContext, and invalidates the session per configuration |
| **CookieClearingLogoutHandler** | Sends expired cookies in the response so the client deletes the specified cookies |
| **LogoutSuccessHandler** | Produces the post-logout response, typically a redirect or an API status code |

Configuring **invalidateHttpSession(true)**, **clearAuthentication(true)**, and **deleteCookies("JSESSIONID")** illustrates three distinct goals: destroying the server-side session, clearing the identity in the security context, and instructing the client to remove the cookie. None of the three actions should be treated as a complete substitute for the other two.

### APIs Returning 204 No Content After Logout

For session-based APIs, you can configure LogoutSuccessHandler to return a status code instead of redirecting:

~~~java
import jakarta.servlet.http.HttpServletResponse;

.logout(logout -> logout
    .logoutUrl("/api/logout")
    .logoutSuccessHandler((request, response, authentication) ->
        response.setStatus(HttpServletResponse.SC_NO_CONTENT)
    )
)
~~~

If CSRF is enabled, the POST /api/logout request still needs a token. Corresponding test:

~~~java
mockMvc.perform(post("/api/logout")
        .session(session)
        .with(csrf()))
    .andExpect(status().isNoContent());
~~~

If a stateless API uses JWT bearer tokens, server-side session logout does not automatically revoke an already-issued self-contained JWT. Invalidating a token before expiration requires designs such as token revocation/denylists, introspection, or short-lived tokens with an appropriate refresh mechanism. Clearing cookies on the client also does not alter a JWT's signature or expiration.

## 8. Common Mistakes

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| POST /logout returns 403 | Missing CSRF token or token mismatch | Use **.with(csrf())**, check CSRF repository and matcher |
| GET /logout does not log out | Expected with the default POST matcher when CSRF is enabled | Verify the session can still access protected resources |
| POST /logout returns 404 or is ignored | Wrong URL or filter chain lacks the expected logout matcher | Check **logoutUrl**, **logoutRequestMatcher**, and selected chain |
| Logout succeeds but test sees a different redirect | Custom LogoutSuccessHandler or success URL | Inspect actual handler and response assertions |
| Session is not invalid after logout | **invalidateHttpSession** disabled, custom handler skips invalidation, or test checks wrong session | Retrieve the session from the login request and check logout handlers |
| Cookie still remains after logout | Missing deleteCookies or cookie name/path/domain mismatch | Inspect Set-Cookie in the response and cookie settings |
| Session logout succeeds but JWT still works | Stateless JWTs are not revoked by session logout | Use revocation/introspection mechanisms if required |
| GET logout link logs users out unexpectedly | Custom matcher accepts GET or CSRF is disabled | Restrict matcher to POST and keep CSRF for browser sessions |

## 9. Practice Exercises

1. Run the three default tests in section 5. Confirm that POST with CSRF logs out successfully, POST without a token returns 403, and GET does not end the session.
2. Change the URL to /signout, run tests for both the old path and new path, and verify only the new endpoint performs logout.
3. Replace logoutSuccessUrl with a LogoutSuccessHandler returning 204; update assertions to check the API response.
4. Remove deleteCookies("JSESSIONID") and compare the Set-Cookie header in the logout response. Explain why the client cookie and server session are two separate states.
5. Disable CSRF in a separate test profile and observe how the default matcher behavior changes; do not use that outcome as a default browser logout design.
6. For a stateless JWT API, verify that session logout does not revoke a JWT and propose a token revocation mechanism if required by the product.

A complete logout test must prove **the right URL, the right HTTP method, a valid CSRF token, and session termination**. Wrong-method, wrong-URL, and missing-token cases ensure users are only logged out when sending the exact request the application intentionally configured.
