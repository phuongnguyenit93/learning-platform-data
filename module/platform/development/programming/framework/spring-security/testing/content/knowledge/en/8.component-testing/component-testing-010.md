# Logout Handlers and Data to Clean Up

## 1. Logout Is More Than Redirecting to the Login Page

When a user clicks logout, the application must terminate the current authentication state and clean up session-related data. Depending on the architecture, the data to handle may include the HTTP session, `SecurityContext`, CSRF token, remember-me cookie, session cookie, and application-managed tokens or sessions. Only after cleanup finishes should the application return a success response such as a redirect or HTTP 204.

In Servlet Spring Security, `LogoutFilter` orchestrates this workflow. It calls one or more `LogoutHandler` instances to clear state, and then invokes `LogoutSuccessHandler` to build the response. The two groups have distinct responsibilities: logout handlers perform cleanup; the success handler formats the result returned to the client.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module targets real verification of authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC. This lesson focuses on the logout flow and how to verify old state can no longer be reused after logging out.

After this lesson, you will be able to:

- Distinguish `LogoutHandler` from `LogoutSuccessHandler`.
- Explain the default Servlet logout steps and the role of `LogoutFilter`.
- Test session invalidation, `SecurityContext` clearing, CSRF tokens, and cookies.
- Use `MockMvc` to test POST `/logout`, CSRF, and post-logout responses.
- Recognize the limits of logout in stateless applications using JWT.
- Test Reactive logout using `ServerLogoutHandler`, `ServerLogoutSuccessHandler`, and `WebTestClient`.

## 2. Logout Flow in Spring Security Servlet

In Servlet apps, `LogoutFilter` checks whether an incoming request matches its logout request matcher. When it matches, the filter retrieves the current `Authentication`, calls the configured logout handlers in order, and then invokes the success handler.

~~~mermaid
flowchart TD
    A["POST /logout"] --> B["LogoutFilter checks request matcher"]
    B --> C{"Is it a logout request?"}
    C -- "No" --> D["Continue filter chain"]
    C -- "Yes" --> E["Obtain current Authentication"]
    E --> F["Invoke LogoutHandler instances"]
    F --> G["Invalidate session / clear SecurityContext"]
    G --> H["Clear remember-me / CSRF / cookies as configured"]
    H --> I["LogoutSuccessHandler"]
    I --> J["Redirect or 204 / JSON response"]
~~~

With default CSRF protection enabled, logout is normally performed via POST so an external website cannot force a browser to log a user out simply by loading a URL. The POST request must include a valid CSRF token. The default URL is typically `/logout`; applications can customize the URL and matcher.

Core interfaces:

~~~java
public interface LogoutHandler {
    void logout(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication);
}

public interface LogoutSuccessHandler {
    void onLogoutSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication)
            throws IOException, ServletException;
}
~~~

`LogoutHandler` normally does not throw checked exceptions and should perform idempotent, safe cleanup. `LogoutSuccessHandler` runs after the handlers; it is responsible for the final response such as redirecting to `/login?logout`, returning 204, or returning JSON. If cleanup fails due to a system error, define an appropriate logging and error-handling policy; never report logout success while sensitive state remains active.

## 3. Data That Typically Needs Cleanup

| Component | Data to Handle | How to Test |
| --- | --- | --- |
| `SecurityContextLogoutHandler` | Removes `Authentication` from context, clears current context, and invalidates HTTP session by default | Verify the session is invalidated and context no longer holds a principal during logout |
| `CsrfLogoutHandler` | Removes CSRF token from repository/context as configured | Submit logout with valid token then verify the old token is no longer accepted |
| Remember-me services | Deletes remember-me cookie and server-side token state if supported | Verify cookie expiration and that the old token cannot log back in |
| `CookieClearingLogoutHandler` | Expires specified cookies | Inspect `Set-Cookie` for `Max-Age=0` or an `Expires` date in the past |
| Application session | Session-bound data such as temporary cart, wizard state, or sensitive values | Verify session data is no longer accessible after logout |
| Custom tokens / refresh tokens | Revokes or marks tokens invalid in the token store | Attempt to reuse the old token after logout and verify rejection |

Not every application needs every handler. For example, a stateless API without HTTP sessions may not need session invalidation; an application without remember-me enabled has no remember-me cookie to clear. Test the mechanisms actually configured.

### SecurityContextLogoutHandler

This is a key default handler for Servlet logout. It can:

- Invalidate the HTTP session if configured (usually enabled by default).
- Clear `Authentication` from `SecurityContext`.
- Clear `SecurityContextHolder` so the current thread does not retain the old principal.
- Save an empty context to the repository per the configured mechanism.

Clearing the context ensures subsequent handling does not reuse the identity of the user who just logged out. Session invalidation prevents the old session ID from continuing to represent an authenticated session.

### CookieClearingLogoutHandler

Browser cookies are client-held data. `CookieClearingLogoutHandler` instructs the browser to expire specified cookies. For cookie deletion to succeed, path/domain attributes must match how the cookie was originally created; if the original cookie had a specific path or domain, sending the same cookie name with mismatched attributes may fail to delete the old cookie.

Expiring a cookie does not automatically revoke the corresponding token on the server. For remember-me or refresh tokens, also clean up server-side state if that mechanism stores tokens.

## 4. Testing SecurityContextLogoutHandler Directly

You can test the handler independently of the filter chain using `MockHttpServletRequest`, `MockHttpServletResponse`, and `MockHttpSession`.

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;

import static org.assertj.core.api.Assertions.assertThat;

class SecurityContextLogoutHandlerTest {

    @AfterEach
    void clearThreadContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void invalidatesSessionAndClearsAuthentication() {
        var handler = new SecurityContextLogoutHandler();
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();
        var session = new MockHttpSession();
        session.setAttribute("temporary-state", "private-data");
        request.setSession(session);

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        "lan", null, java.util.List.of());
        SecurityContextHolder.getContext().setAuthentication(authentication);

        handler.logout(request, response, authentication);

        assertThat(session.isInvalid()).isTrue();
        assertThat(SecurityContextHolder.getContext().getAuthentication())
                .isNull();
    }
}
~~~

This test verifies two critical effects: the session is no longer valid and the thread context no longer holds an authentication. `@AfterEach` cleans up the test context so state does not leak across tests. Never assert only that `SecurityContextHolder.getContext()` is non-null, because the holder can lazily create an empty context under the active strategy; assert that `getAuthentication()` is null.

If an application intentionally preserves the session on logout or uses a stateless repository, handler configuration and assertions must reflect that policy. Never assume every application must invalidate an HTTP session that does not exist.

## 5. Testing CookieClearingLogoutHandler

Example creating a handler to clear a custom session cookie and a remember-me cookie:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.authentication.logout.CookieClearingLogoutHandler;

import static org.assertj.core.api.Assertions.assertThat;

class CookieClearingLogoutHandlerTest {

    @Test
    void expiresConfiguredCookies() {
        CookieClearingLogoutHandler handler =
                new CookieClearingLogoutHandler(
                        "APP_SESSION", "remember-me");
        MockHttpServletResponse response = new MockHttpServletResponse();

        handler.logout(
                new MockHttpServletRequest(),
                response,
                null);

        String setCookieHeaders = String.join(
                "\n", response.getHeaders("Set-Cookie"));

        assertThat(setCookieHeaders).contains("APP_SESSION=");
        assertThat(setCookieHeaders).contains("remember-me=");
        assertThat(setCookieHeaders).contains("Max-Age=0");
    }
}
~~~

Cookie names in the example are illustrative. Inspect the `Set-Cookie` header rather than only checking input request cookies: logout must send expiration directives back to the browser. In real applications, verify that the generated path/domain matches the original cookie and does not accidentally delete cookies belonging to another feature.

## 6. Configuring Logout with Custom Handlers

The Spring Security DSL lets you register additional logout handlers and configure the success handler:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.CookieClearingLogoutHandler;
import org.springframework.security.web.authentication.logout.LogoutSuccessHandler;

@Configuration
class ApplicationLogoutConfiguration {

    @Bean
    SecurityFilterChain applicationSecurityFilterChain(
            HttpSecurity http) throws Exception {

        LogoutSuccessHandler successHandler =
                (request, response, authentication) ->
                        response.setStatus(HttpStatus.NO_CONTENT.value());

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());

        http.logout(logout -> logout
                .logoutUrl("/logout")
                .addLogoutHandler(
                        new CookieClearingLogoutHandler(
                                "APP_SESSION", "remember-me"))
                .logoutSuccessHandler(successHandler));

        return http.build();
    }
}
~~~

`LogoutConfigurer` already registers the default handlers needed for enabled Spring Security mechanisms, such as `SecurityContext`, remember-me, and CSRF cleanup. `addLogoutHandler(...)` appends custom cleanup. Do not replace the default handlers unless you fully understand the impact on application session/context handling.

The example success handler returns `204 No Content` with no response body. If an API requires JSON, write a custom success handler returning only public fields. If the application uses form login for browsers, the default redirect `/login?logout` may be more appropriate.

## 7. Testing Logout with MockMvc

`spring-security-test` provides the `csrf()` and `user(...)` request post-processors, while `MockMvc` sends requests through the filter chain. With CSRF enabled, use POST and supply a valid token.

Assuming the test context has `ApplicationLogoutConfiguration`, a protected `/api/profile` endpoint, and the logout success handler returning 204:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class LogoutHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void authenticatedUserCanLogout() throws Exception {
        mockMvc.perform(post("/logout")
                        .with(user("lan"))
                        .with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    void logoutInvalidatesExistingSession() throws Exception {
        MockHttpSession session = new MockHttpSession();
        session.setAttribute("temporary-state", "private-data");

        mockMvc.perform(post("/logout")
                        .session(session)
                        .with(user("lan"))
                        .with(csrf()))
                .andExpect(status().isNoContent());

        assertThat(session.isInvalid()).isTrue();
    }
}
~~~

These tests assume Servlet's default session-based setup and the matching logout URL. `user("lan")` constructs an `Authentication` to isolate logout behavior; it does not prove the user logged in with a real password. To verify the complete login-then-logout flow, perform login first, keep the returned session, and then submit POST logout using that same session.

### Verifying State After Logout

An important test is proving that the old session can no longer access resources requiring login. Structure the test sequentially:

1. Send an authenticated request to a protected endpoint and retain the session.
2. Send POST `/logout` with the same session and a valid CSRF token.
3. Verify the session is invalidated.
4. Send a new request with the old session ID and verify it does not restore the previous identity.

In `MockMvc`, directly reusing an already invalidated `MockHttpSession` can cause the test harness to throw an error when accessing the session. In that case, asserting `session.isInvalid()` in step 3 is the direct assertion; if you need to test the follow-up request end to end, use a suitable server test client/session cookie and replay the old session ID.

## 8. CSRF Tokens, Remember-Me, and Cookies

### CSRF Tokens

When CSRF is enabled, Spring Security includes `CsrfLogoutHandler` to clear the current token from `CsrfTokenRepository` on logout. If the app uses `HttpSessionCsrfTokenRepository`, session invalidation also ensures old session data can no longer be used. If using `CookieCsrfTokenRepository`, verify that the CSRF cookie is cleared or rotated according to your specific configuration.

To test logout protection:

- POST `/logout` with a valid CSRF token must pass through the logout filter.
- POST `/logout` missing a token is typically rejected with `403` before logout handlers run.
- After logout, the old token/cookie should not be treated as valid fresh CSRF state if policy requires rotation.

Do not interpret a `403` on a CSRF-less logout request as a rejection from the logout handler; the request may never have reached `LogoutFilter`.

### Remember-Me

If remember-me is enabled, logout must clear the remember-me cookie and revoke server-side tokens when a persistent token store is used. Test both sides:

1. The logout response sends an expired cookie.
2. The old token/cookie cannot automatically re-authenticate a subsequent request.

Checking `Set-Cookie` alone is insufficient when remember-me uses a persistent token repository. Conversely, checking only that the server token was removed does not guarantee the browser received a cookie deletion directive.

### Clear-Site-Data

Applications can send a `Clear-Site-Data` header on logout to instruct the browser to clear specific types of data such as cache, cookies, or storage within the origin. This behavior depends on the browser and header configuration; it does not replace server-side session invalidation or token revocation. If used, verify the header sends the chosen directives and consider side effects on other data sharing the same origin.

## 9. Logout in Stateless Applications Using JWT

In a stateless resource server API, a JWT access token is typically self-contained. Clearing `SecurityContext` in the current request does not invalidate the JWT's signature. If the token has not expired and no additional revocation mechanism exists, a client can resend the same JWT on a later request and still authenticate.

Therefore, distinguish the following cases:

| Mechanism | What Can Logout Do? | Limitations |
| --- | --- | --- |
| Session-based authentication | Invalidate session, clear context and related cookies | Must protect old session IDs and clean up server-side data |
| Short-lived JWT access token | Remove token on client and end UI state | Issued JWTs may remain valid until expiration |
| Stateful refresh token | Revoke refresh token / token family on server | Must verify old tokens cannot issue new access tokens |
| JWT denylist / revocation registry | Mark `jti` or token ID as revoked | Resource server must check the registry; incurs storage/latency cost |
| OAuth2/OIDC session | End local session; optionally initiate logout with Identity Provider | Local logout and provider logout are two separate operations |

In JWT systems, logout commonly involves deleting the token from client storage, revoking refresh tokens if present, and using a denylist or short access-token lifetimes according to security requirements. Never claim `POST /logout` has invalidated a JWT unless the server has a real revocation mechanism.

For OAuth2/OIDC, application logout may only terminate the local session. If logging out of the Identity Provider is also required, the application must implement the provider/OIDC logout mechanism (e.g., RP-Initiated Logout when supported) and separately test redirects, callbacks, state, and local session cleanup.

## 10. Logout in Spring WebFlux

The Reactive stack uses dedicated contracts:

- `ServerLogoutHandler` receives `WebFilterExchange` and `Authentication`, returning `Mono<Void>`.
- `ServerLogoutSuccessHandler` receives `WebFilterExchange` and `Authentication`, returning `Mono<Void>`.

Common implementations:

| Component | Role |
| --- | --- |
| `SecurityContextServerLogoutHandler` | Clears Reactive `SecurityContext` |
| `WebSessionServerLogoutHandler` | Invalidates `WebSession` |
| `DelegatingServerLogoutHandler` | Invokes multiple logout handlers in order |
| `RedirectServerLogoutSuccessHandler` | Redirects after cleanup |
| Custom success handler | Returns a status or JSON via `ServerHttpResponse` |

Example Reactive configuration using handlers that clear the context and invalidate the web session:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

@Configuration
class ReactiveLogoutConfiguration {

    @Bean
    SecurityWebFilterChain reactiveSecurityWebFilterChain(
            ServerHttpSecurity http) {
        var logoutHandler = new DelegatingServerLogoutHandler(
                new SecurityContextServerLogoutHandler(),
                new WebSessionServerLogoutHandler());

        return http
                .authorizeExchange(exchanges -> exchanges
                        .anyExchange().authenticated())
                .logout(logout -> logout
                        .logoutHandler(logoutHandler)
                        .logoutSuccessHandler((exchange, authentication) -> {
                            var response = exchange.getExchange().getResponse();
                            response.setStatusCode(HttpStatus.NO_CONTENT);
                            return response.setComplete();
                        }))
                .build();
    }
}
~~~

This is an illustrative configuration for WebFlux. Depending on your Spring Security version, API names or logout setup may vary; use `ServerHttpSecurity` and Reactive handlers from the same version. Never mix Servlet `LogoutHandler` with `ServerLogoutHandler`.

### Testing Reactive Logout with WebTestClient

Assuming a WebFlux application with the logout handlers above and a logout success handler returning 204:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveLogoutHttpTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void authenticatedUserCanLogout() {
        webTestClient.mutateWith(mockUser("lan"))
                .mutateWith(csrf())
                .post()
                .uri("/logout")
                .exchange()
                .expectStatus().isNoContent();
    }
}
~~~

This test simulates `Authentication` to verify the logout filter and handlers; it does not prove the user logged in with a real password or token. To verify `WebSession` invalidation, retain the session cookie from a pre-logout response and send a post-logout request proving the old session no longer authenticates.

## 11. Common Pitfalls

**Only redirecting to login without cleaning up state.** A redirect response does not prove the session, context, or token was invalidated. Assert cleanup explicitly.

**Confusing LogoutHandler with LogoutSuccessHandler.** The first cleans up state; the second produces the response after cleanup. Never place token-revocation logic only inside the success handler where response errors or overrides could skip it.

**Forgetting the CSRF token on POST logout.** The request can be blocked before `LogoutFilter` and return 403. Supply `csrf()` in valid tests and write a separate test verifying requests without a token are rejected.

**Assuming every cookie expires automatically when a session invalidates.** Session invalidation and client-side cookie deletion are two separate things. Inspect `Set-Cookie` when explicit cookie removal is needed.

**Clearing cookies with the wrong path/domain.** Browsers key cookies by scope attributes. Match the path/domain of the original cookie.

**Overlooking remember-me.** Even after the session is invalidated, a remember-me cookie can re-establish authentication. If remember-me is enabled, test both the cookie and persistent tokens.

**Assuming clearing SecurityContext invalidates a JWT.** A self-contained JWT remains valid until expiration. Revoke refresh tokens, maintain a denylist, or use short token lifetimes as appropriate.

**Using @WithMockUser to prove real login.** The annotation pre-populates `Authentication`. It is helpful for testing logout/authorization on an authenticated request, but does not test providers or password encoders.

**Using Servlet handlers in Reactive apps.** WebFlux uses `ServerLogoutHandler` and `ServerLogoutSuccessHandler`, returning `Mono<Void>`.

**Clearing too much data.** Logout should delete session state and login-scoped tokens. Never delete durable user business data such as orders or profiles.

## 12. Practice Exercises

1. Write a direct test for `SecurityContextLogoutHandler`: verify session invalidation and that `Authentication` is cleared from `SecurityContextHolder`.
2. Use `CookieClearingLogoutHandler` to expire two cookies. Inspect `Set-Cookie`, `Max-Age`, and path/domain scope.
3. Configure a logout success handler returning 204. Use `MockMvc` to send POST `/logout` with a CSRF token and verify the old session is no longer valid.
4. Omit the CSRF token from the logout request. Verify the request is rejected before cleanup runs.
5. Enable remember-me and verify logout clears both the cookie and server-side token; replay the old cookie to confirm it can no longer log in.
6. For a JWT resource server, specify and test the logout policy: deleting client tokens, revoking refresh tokens, or checking a denylist. Prove an unexpired JWT does not automatically become invalid just because the previous request's context was cleared.
7. Write `ServerLogoutHandler`/`ServerLogoutSuccessHandler` or use built-in Reactive implementations. Use `WebTestClient` to verify logout and subsequent `WebSession` state.

A valuable logout test suite proves **stale state has been cleaned up, old credentials/tokens can no longer restore a session contrary to policy, and the success response appears only after cleanup completes**. Testing both handlers directly and HTTP requests ensures logout works properly across both Servlet and Reactive applications.
