# Re-calling a Protected Resource After Logout to Verify Access Is Denied

## 1. After Logout, Test the Subsequent Request

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, logout testing is only meaningful when it proves that the user can no longer access authenticated resources after logging out. A successful response from **POST /logout** is not enough: the application could return a redirect while leaving the SecurityContext in the session, or the next request could accidentally reuse a simulated identity in the test.

This lesson focuses on the **login → access resource → logout → re-call resource** journey using **MockMvc** and **spring-security-test** in a Servlet application. We will verify that post-logout requests no longer carry a valid Authentication and cannot read protected resources.

After this lesson, you will be able to:

- Write a login test using real credentials in the application context without relying on a pre-built Authentication.
- Use the same MockHttpSession before logout to access a resource, then verify session invalidation after logout.
- Re-call the endpoint with a new request or fresh session and verify that access is denied.
- Distinguish a redirect to form login, **401 Unauthorized**, and **403 Forbidden**.
- Avoid reusing an invalidated session or @WithMockUser in ways that skew results.
- Understand the limits of MockMvc when simulating old cookies and Servlet container sessions.

## 2. Post-Logout Test Flow

For a form-login application using an HTTP session, the flow to test is:

1. Send **POST /login** with username/password and a CSRF token.
2. Capture the MockHttpSession created by the login request.
3. Call **GET /profile** with that session and confirm the endpoint returns the user's data.
4. Send **POST /logout** with the same session and a CSRF token.
5. Confirm that the session has been invalidated.
6. Send a new request without carrying the old login session; the endpoint must require authentication again.

~~~mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc test
    participant F as Spring Security
    participant S as HttpSession
    participant P as GET /profile
    T->>F: POST /login + credentials + CSRF
    F->>S: Save alice's SecurityContext
    F-->>T: Login succeeds, return session
    T->>P: GET /profile + session
    P-->>T: 200 OK, alice
    T->>F: POST /logout + same session + CSRF
    F->>S: Clear context and invalidate session
    F-->>T: Logout success
    T->>P: GET /profile, no login session
    F-->>T: Redirect to /login
~~~

**What must be proven:** the same session grants access before logout; after logout, an independent request no longer inherits Authentication. With default form login, unauthenticated requests are typically redirected to the login page. If an API uses HTTP Basic or bearer tokens, the response is typically 401 rather than a redirect.

## 3. Sample Application

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring MVC, JUnit 5, and MockMvc. Form login configuration storing state in the session:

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

Controller returning only the current username:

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

In the example, **/profile** requires authentication. Default form login accepts POST /login, while default logout uses POST /logout when CSRF is enabled. Configuring **IF_REQUIRED** allows Spring Security to create a session when needed to save the SecurityContext.

## 4. Complete Test Suite with MockMvc

The test suite below verifies access before and after logout. The **loginAsAlice()** helper logs in through the filter chain and captures the actual session from the request, ensuring the test does not accidentally use a simulated Authentication.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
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
class AccessAfterLogoutTest {

    @Autowired
    MockMvc mockMvc;

    private MockHttpSession loginAsAlice() throws Exception {
        MvcResult login = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session = (MockHttpSession)
                login.getRequest().getSession(false);
        assertThat(session).isNotNull();

        Object saved = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(saved).isInstanceOf(SecurityContext.class);

        SecurityContext context = (SecurityContext) saved;
        assertThat(context.getAuthentication()).isNotNull();
        assertThat(context.getAuthentication().getName()).isEqualTo("alice");

        return session;
    }

    private void logout(MockHttpSession session) throws Exception {
        mockMvc.perform(post("/logout")
                    .session(session)
                    .with(csrf()))
                .andExpect(status().is3xxRedirection());

        assertThat(session.isInvalid()).isTrue();
    }

    @Test
    void protectedResourceIsAvailableBeforeLogoutAndDeniedAfterwards()
            throws Exception {
        MockHttpSession authenticatedSession = loginAsAlice();

        // Before logout: the same logged-in session can read the resource.
        mockMvc.perform(get("/profile").session(authenticatedSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        logout(authenticatedSession);

        // After logout: a new request without carrying the old session.
        mockMvc.perform(get("/profile"))
                .andExpect(status().is3xxRedirection())
                .andExpect(header().string("Location", endsWith("/login")));
    }

    @Test
    void aFreshSessionDoesNotInheritAuthenticationAfterLogout()
            throws Exception {
        MockHttpSession authenticatedSession = loginAsAlice();

        mockMvc.perform(get("/profile").session(authenticatedSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));

        logout(authenticatedSession);

        MockHttpSession freshSession = new MockHttpSession();
        mockMvc.perform(get("/profile").session(freshSession))
                .andExpect(status().is3xxRedirection());

        // Request cache may add its own attribute, but there is no
        // authenticated SecurityContext for alice in the fresh session.
        assertThat(freshSession.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY))
                .isNull();
    }

    @Test
    void userCanLoginAgainAndReceiveANewAuthenticatedSession()
            throws Exception {
        MockHttpSession firstSession = loginAsAlice();
        logout(firstSession);

        MockHttpSession secondSession = loginAsAlice();

        assertThat(secondSession).isNotSameAs(firstSession);
        mockMvc.perform(get("/profile").session(secondSession))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void unauthenticatedRequestCannotReadProtectedResponse()
            throws Exception {
        mockMvc.perform(get("/profile"))
                .andExpect(status().is3xxRedirection())
                .andExpect(header().string("Location", endsWith("/login")));
    }
}
~~~

### 4.1. Why Not Pass the Old Session After Logout?

After logout, the session has been invalidated. You should not call:

~~~java
mockMvc.perform(get("/profile").session(authenticatedSession));
~~~

with the exact invalidated MockHttpSession object. Depending on how MockHttpSession is accessed, doing so can throw an IllegalStateException and does not accurately simulate a browser request.

A real browser may still hold the old JSESSIONID cookie until it receives a cookie-deletion directive or the cookie expires. Once the server has invalidated the session, the old cookie cannot restore the deleted SecurityContext. In MockMvc, the way to test post-logout application flow is to send a new request without the old session, or use a fresh unauthenticated MockHttpSession.

### 4.2. Why Test Both Before and After Logout?

If you only verify that the post-logout request redirects, the test has not proven that the user ever logged in successfully. Login could be misconfigured, credentials wrong, or the filter chain disconnected.

Therefore, the test first calls /profile with the post-login session and asserts **200 OK** with body **alice**. After logout, the same resource must transition to requiring authentication. This pair of assertions proves the access change actually occurred because of logout.

### 4.3. Request Cache May Create a New Session

When an unauthenticated user requests a protected resource, the form login entry point may save the initial request to redirect back after login. The request cache may create a new session to store the saved request. Therefore, do not assert that a post-logout request never creates a session.

What must be asserted is that **the new session does not contain alice's authenticated Authentication** and the protected endpoint still requires login. The test above inspects the SecurityContext key rather than requiring the entire session to be empty.

## 5. Distinguishing 302, 401, and 403

The post-logout outcome depends on the authentication mechanism and authorization rules:

| Status | Meaning | Example |
| --- | --- | --- |
| **302 / 3xx redirect** | Unauthenticated and redirected to the login page | Default form login on GET /profile |
| **401 Unauthorized** | Request lacks valid authentication credentials | REST API using HTTP Basic or bearer tokens |
| **403 Forbidden** | Authenticated but lacks sufficient authority, or blocked by another policy such as CSRF | Alice with ROLE_USER calling an endpoint requiring ROLE_ADMIN |

**Do not use 403 to prove logout succeeded.** If a post-logout request returns 403, check whether the request was blocked by CSRF, or whether another Authentication is still present but lacks authority. With default form login, unauthenticated requests are typically redirected to login.

If the application has a custom AuthenticationEntryPoint, AccessDeniedHandler, or JSON responses, write assertions matching your application's contract instead of copying the example's status codes.

## 6. Mistakes That Cause Post-Logout Tests to Produce False Results

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Post-logout request still returns 200 | Request accidentally uses a mock Authentication, another session is still logged in, or logout did not match | Use real login, check logout URL/method and session |
| Post-logout request returns 302 yet test is unreliable | Prior login success was never proven | Assert GET resource returns 200 before logout |
| Reusing MockHttpSession after invalidate throws an error | Session object is already invalid | Send a new request without attaching the old session |
| Post-logout request creates a new session | Request cache, CSRF, or application code creates a session | Assert SecurityContext is absent rather than requiring no session |
| Test always returns 200 even without logging in | @WithMockUser, .with(user(...)), or filter chain disabled | Remove mock identities, ensure Spring Security filters run |
| POST logout returns 403 | Missing CSRF token | Add .with(csrf()) to the logout request |
| Request returns 401 instead of redirecting | API uses HTTP Basic/bearer token or custom entry point | Assert status matching API configuration |
| Session logout succeeds yet JWT still works | Stateless JWTs do not depend on sessions | Use a token revocation mechanism if required |

### Avoid @WithMockUser in This Test

@WithMockUser is useful for checking authorization when you already have a simulated principal. However, it can make a /profile request return 200 even when the test never executed login and never saved a SecurityContext in the session.

For the goal of verifying **logout then re-call resource**, use POST /login through the filter chain, capture the session from the login request, and use that session for the pre-logout request. That way, the test proves the actual authentication flow within the application context.

## 7. Testing Stateless APIs After Logout

For APIs using JWTs, the concept of session logout differs from form login. If the client sends a valid bearer token on every request, invalidating HttpSession does not expire that token.

A resource server test can use **jwt()** to simulate Authentication:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void apiRequiresBearerAuthenticationOnEveryRequest() throws Exception {
    mockMvc.perform(get("/api/orders")
                .with(jwt().jwt(token -> token.subject("alice"))))
            .andExpect(status().isOk());

    // A new request without a JWT must be rejected.
    mockMvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
}
~~~

This tests two independent requests, proving Authentication does not automatically carry over across requests in a stateless configuration. jwt() creates a simulated JwtAuthenticationToken to test downstream filters/authorization; it does not verify a real JWT's signature, issuer, audience, or expiration.

If the product requires logout to revoke a JWT before its expiration time, test the corresponding revocation, denylist, or introspection mechanism. Deleting a session cookie does not revoke a self-contained bearer token.

## 8. MockMvc Limits and Integration Testing

MockMvc runs requests inside a Servlet application without opening a real HTTP server. It is well suited for checking the filter chain, sessions, SecurityContext, and response logic. However, it does not automatically verify:

- Whether browsers store a new JSESSIONID cookie or delete the old cookie.
- Whether Cookie Path, Domain, Secure, HttpOnly, and SameSite are applied properly by browsers.
- How a real Servlet container handles an old session ID after invalidation.
- Whether reverse proxies or distributed session stores synchronize session state.

If you need to verify that an old cookie genuinely cannot grant access, add an integration test running the application via an embedded Servlet container or staging environment. The client must keep the cookie from login, send that cookie after logout, and verify the resource is denied. This is an HTTP/browser-level check, distinct from passing MockHttpSession in MockMvc.

## 9. Practice Exercises

1. Run `protectedResourceIsAvailableBeforeLogoutAndDeniedAfterwards`. Verify the response before logout is 200 and after logout is a login redirect.
2. Remove `.session(authenticatedSession)` from the pre-logout request. Observe why the test no longer proves login state.
3. After logout, try using a fresh MockHttpSession. Verify that alice's SecurityContext is not inherited.
4. Use @WithMockUser in a separate test and compare it with a real login test. Explain why the mock test does not prove the session was logged out.
5. Replace form login with HTTP Basic and verify that a post-logout request without credentials returns 401.
6. For a JWT API, simulate a request with jwt() and then make an independent request without a token; verify the API rejects the second request.
7. Add an integration test using a cookie-retaining HTTP client to verify that an old cookie/session cannot access resources after logout.

A valuable logout test must prove that **the user could access the resource before logout and is denied when calling it again after logout**. By combining session invalidation checks, fresh requests, and response assertions matching the authentication mechanism, the test catches cases where logout only reports success in the UI while the login state remains active.
