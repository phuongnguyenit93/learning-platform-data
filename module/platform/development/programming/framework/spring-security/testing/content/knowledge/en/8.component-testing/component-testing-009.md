# AuthenticationSuccessHandler and AuthenticationFailureHandler

## 1. Role of the Two Handlers

When a user submits login credentials, the application must decide how to respond after authentication succeeds or fails. Spring Security separates these two outcomes into two callbacks: **AuthenticationSuccessHandler** handles successful logins and **AuthenticationFailureHandler** handles failed login attempts.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP protection on Servlet and Reactive stacks using **spring-security-test**, **MockMvc**, **WebTestClient**, **@WithMockUser**, **SecurityContext**, and simulated JWT/OAuth2/OIDC mechanisms.

After this lesson, you will be able to distinguish these two handlers from **AuthenticationEntryPoint** and **AccessDeniedHandler**, test each handler directly, and verify they are properly wired into the filter chain over HTTP.

## 2. Contracts and When They Are Invoked

In Servlet apps, the success handler contract is:

~~~java
public interface AuthenticationSuccessHandler {
    void onAuthenticationSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication)
            throws IOException, ServletException;
}
~~~

The failure handler contract is:

~~~java
public interface AuthenticationFailureHandler {
    void onAuthenticationFailure(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception)
            throws IOException, ServletException;
}
~~~

The success handler runs after a filter authenticates credentials successfully. It can redirect back to a saved URL, send the user to a default page, or return JSON. The failure handler runs when an active login attempt fails; it can redirect to an error page or return JSON / an HTTP status.

Some built-in implementations:

| Handler | Behavior |
| --- | --- |
| **SavedRequestAwareAuthenticationSuccessHandler** | Prefers redirecting to the URL saved prior to login; falls back to a default URL if none exists |
| **SimpleUrlAuthenticationSuccessHandler** | Redirects to a configured target URL |
| **ForwardAuthenticationSuccessHandler** | Forwards to an internal URL |
| **SimpleUrlAuthenticationFailureHandler** | Redirects to a failure URL or returns an error status if no URL is configured |
| **ExceptionMappingAuthenticationFailureHandler** | Selects a failure URL based on the exception type |
| **DelegatingAuthenticationFailureHandler** | Selects a failure handler by exception type, with a default handler |

The success handler does not verify passwords or grant authorities. Likewise, the failure handler does not decide whether an already logged-in user can access a resource. Those jobs belong to providers/managers and authorization rules.

## 3. Distinguishing from Entry Point and Access Denied Handler

| Component | When It Runs | Typical Response |
| --- | --- | --- |
| **AuthenticationSuccessHandler** | Credentials are submitted and authentication succeeds | Redirect or success response |
| **AuthenticationFailureHandler** | Credentials are submitted and authentication fails | Redirect to error page or 401 response depending on config |
| **AuthenticationEntryPoint** | Request needs authentication without suitable credentials | 401 challenge or login redirect |
| **AccessDeniedHandler** | Caller is authenticated but lacks permission | 403 Forbidden |

With form login, **UsernamePasswordAuthenticationFilter** receives the form, calls **AuthenticationManager**, and then calls the success or failure handler accordingly. An anonymous caller hitting a protected URL normally goes through **ExceptionTranslationFilter** and **AuthenticationEntryPoint**. A logged-in caller lacking a role goes through **AccessDeniedHandler**.

HTTP Basic usually behaves differently: **BasicAuthenticationFilter** processes credentials per request and continues down the filter chain; it does not call **AuthenticationSuccessHandler** on every successful Basic request by default. Therefore, when testing success/failure callbacks, identify the specific filter using them, such as form login or **AuthenticationFilter**.

## 4. Testing Redirect Handlers Directly

Success handler redirecting to a default URL:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.web.authentication.SimpleUrlAuthenticationSuccessHandler;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleUrlAuthenticationSuccessHandlerTest {

    @Test
    void redirectsToConfiguredDefaultUrl() throws Exception {
        var handler = new SimpleUrlAuthenticationSuccessHandler("/dashboard");
        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        "lan", null,
                        AuthorityUtils.createAuthorityList("ROLE_USER"));
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        handler.onAuthenticationSuccess(request, response, authentication);

        assertThat(response.getStatus()).isEqualTo(302);
        assertThat(response.getRedirectedUrl()).endsWith("/dashboard");
    }
}
~~~

This test verifies that the handler redirects to the default URL. In an application with saved requests, **SavedRequestAwareAuthenticationSuccessHandler** may prioritize the saved URL; in that case, test both with and without a saved request.

Failure handler redirecting to an error URL:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.web.authentication.SimpleUrlAuthenticationFailureHandler;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleUrlAuthenticationFailureHandlerTest {

    @Test
    void redirectsToConfiguredFailureUrl() throws Exception {
        var handler = new SimpleUrlAuthenticationFailureHandler("/login?error");
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        handler.onAuthenticationFailure(
                request, response,
                new BadCredentialsException("Invalid credentials"));

        assertThat(response.getStatus()).isEqualTo(302);
        assertThat(response.getRedirectedUrl()).endsWith("/login?error");
    }
}
~~~

If no failure URL is configured, **SimpleUrlAuthenticationFailureHandler** can return an error status instead of redirecting. With a saved request, the saved URL may take precedence over the default URL; test both the presence and absence of a saved request separately.

## 5. JSON Handlers for REST APIs

APIs usually need JSON responses rather than HTML redirects. The success handler returns only the principal name and login status; never return credentials or the entire Authentication object.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;

final class JsonAuthenticationSuccessHandler
        implements AuthenticationSuccessHandler {

    private final ObjectMapper objectMapper;

    JsonAuthenticationSuccessHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void onAuthenticationSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication)
            throws IOException, ServletException {
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        objectMapper.writeValue(response.getOutputStream(), Map.of(
                "status", "authenticated",
                "username", authentication.getName()));
    }
}
~~~

The failure handler uses a generic message so it neither reveals whether the account exists nor exposes internal details:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.authentication.AuthenticationFailureHandler;

final class JsonAuthenticationFailureHandler
        implements AuthenticationFailureHandler {

    private final ObjectMapper objectMapper;

    JsonAuthenticationFailureHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void onAuthenticationFailure(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception)
            throws IOException, ServletException {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        objectMapper.writeValue(response.getOutputStream(), Map.of(
                "error", "authentication_failed",
                "message", "Username or password is incorrect"));
    }
}
~~~

Direct test:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;

import static org.assertj.core.api.Assertions.assertThat;

class JsonAuthenticationHandlersTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void successHandlerReturnsPrincipalName() throws Exception {
        var handler = new JsonAuthenticationSuccessHandler(mapper);
        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        "lan", null,
                        AuthorityUtils.createAuthorityList("ROLE_USER"));
        var response = new MockHttpServletResponse();

        handler.onAuthenticationSuccess(
                new MockHttpServletRequest(), response, authentication);

        assertThat(response.getStatus()).isEqualTo(200);
        assertThat(response.getContentType())
                .isEqualTo(MediaType.APPLICATION_JSON_VALUE);
        assertThat(response.getContentAsString())
                .contains("\"status\":\"authenticated\"")
                .contains("\"username\":\"lan\"");
    }

    @Test
    void failureHandlerReturnsGeneric401WithoutLeakingException()
            throws Exception {
        var handler = new JsonAuthenticationFailureHandler(mapper);
        var response = new MockHttpServletResponse();

        handler.onAuthenticationFailure(
                new MockHttpServletRequest(), response,
                new BadCredentialsException("internal user lookup detail"));

        assertThat(response.getStatus()).isEqualTo(401);
        assertThat(response.getContentType())
                .isEqualTo(MediaType.APPLICATION_JSON_VALUE);
        assertThat(response.getContentAsString())
                .contains("\"error\":\"authentication_failed\"")
                .contains("Username or password is incorrect")
                .doesNotContain("internal user lookup detail");
    }
}
~~~

Direct tests verify response formatting, but do not prove the filter chain invokes the right handler. HTTP tests are required to verify integration.

## 6. Configuring Form Login and MockMvc

In a Servlet application, the **formLogin(...)** DSL lets you attach both handlers:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FormLoginSecurityConfiguration {

    @Bean
    SecurityFilterChain formLoginSecurityFilterChain(
            HttpSecurity http, ObjectMapper objectMapper) throws Exception {
        var successHandler =
                new JsonAuthenticationSuccessHandler(objectMapper);
        var failureHandler =
                new JsonAuthenticationFailureHandler(objectMapper);

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**", "/login").permitAll()
                .anyRequest().authenticated());

        http.formLogin(form -> form
                .successHandler(successHandler)
                .failureHandler(failureHandler)
                .permitAll());

        return http.build();
    }
}
~~~

The application needs a compatible UserDetailsService and PasswordEncoder for test accounts. When using JSON handlers, the response after form login is JSON rather than a redirect to a default page.

**spring-security-test** provides the **formLogin()** request builder to submit form login through the real filter. Assuming the test context has account lan with test password correct-password, default login endpoint /login, and the two handlers above:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.security.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class FormLoginHandlerHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validCredentialsInvokeSuccessHandler() throws Exception {
        mockMvc.perform(formLogin()
                        .user("lan")
                        .password("correct-password"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith("application/json"))
                .andExpect(content().json("""
                        {
                          "status": "authenticated",
                          "username": "lan"
                        }
                        """));
    }

    @Test
    void invalidCredentialsInvokeFailureHandler() throws Exception {
        mockMvc.perform(formLogin()
                        .user("lan")
                        .password("wrong-password"))
                .andExpect(status().isUnauthorized())
                .andExpect(content().contentTypeCompatibleWith("application/json"))
                .andExpect(content().json("""
                        {
                          "error": "authentication_failed",
                          "message": "Username or password is incorrect"
                        }
                        """));
    }
}
~~~

The example assumes the filter uses the default login URL and the test context has a real provider. If you change loginProcessingUrl, username/password parameter names, or CSRF policy, adjust the request builder to match. **formLogin()** in modern spring-security-test versions supports form login requests with CSRF; if a custom test context omits the token, you can add the csrf() request post-processor.

Do not use **@WithMockUser** for these two cases: that annotation pre-populates Authentication and skips sending credentials to the filter. It is suited for testing authorization once a principal exists, not for proving success/failure handlers ran.

## 7. Saved Request and Post-Login Redirect

In session-based web applications, **SavedRequestAwareAuthenticationSuccessHandler** is commonly used to return to the URL the user tried to open before being sent to the login page. When no saved request exists, the handler uses the configured default URL.

When testing this behavior, preserve the same session across both requests:

1. Request a protected URL anonymously.
2. Verify the application redirects to the login page and saves the original request.
3. Submit a valid form login within the same session.
4. Verify the success handler redirects back to the saved URL.

Do not start a new session between step 1 and step 3, or the saved request may be lost. If alwaysUseDefaultTargetUrl is enabled, the handler ignores the saved request and redirects to the default URL; tests should reflect that choice.

## 8. Custom AuthenticationFilter

**AuthenticationFilter** can also pair an **AuthenticationConverter**, **AuthenticationManager**, success handler, and failure handler. General flow:

~~~mermaid
flowchart TD
    A["Request arrives at filter"] --> B["AuthenticationConverter"]
    B --> C{"Authentication produced?"}
    C -- "No" --> D["Skip filter / continue chain"]
    C -- "Yes" --> E["AuthenticationManager.authenticate"]
    E --> F{"Authentication succeeded?"}
    F -- "Yes" --> G["Set SecurityContext"]
    G --> H["AuthenticationSuccessHandler"]
    F -- "No" --> I["Handle failure"]
    I --> J["AuthenticationFailureHandler"]
~~~

Cases to test:

| Case | Outcome to Verify |
| --- | --- |
| Converter returns null | Filter does not call manager and request continues down the chain as configured |
| Converter creates token, manager succeeds | Success handler is invoked exactly once |
| Converter creates token, manager throws AuthenticationException | Failure handler is invoked |
| Authentication succeeds but context is not persisted as configured | Subsequent request lacks the expected logged-in state |

Do not only assert that a mock handler was called. Include at least one HTTP test through the filter to verify the response and SecurityContext state match application expectations.

## 9. Success/Failure Handlers in WebFlux

The Reactive stack uses dedicated contracts:

- **ServerAuthenticationSuccessHandler** receives **WebFilterExchange** and **Authentication**, returning **Mono<Void>**.
- **ServerAuthenticationFailureHandler** receives **WebFilterExchange** and **AuthenticationException**, returning **Mono<Void>**.

Do not use Servlet handlers taking HttpServletRequest/HttpServletResponse in WebFlux. Built-in implementations support redirects; applications can write custom Reactive handlers to return JSON.

Reactive JSON success handler example:

~~~java
import java.util.Map;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.WebFilterExchange;
import org.springframework.security.web.server.authentication.ServerAuthenticationSuccessHandler;
import reactor.core.publisher.Mono;

final class JsonServerAuthenticationSuccessHandler
        implements ServerAuthenticationSuccessHandler {

    private final ObjectMapper objectMapper;

    JsonServerAuthenticationSuccessHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public Mono<Void> onAuthenticationSuccess(
            WebFilterExchange webFilterExchange,
            Authentication authentication) {
        var response = webFilterExchange.getExchange().getResponse();
        response.setStatusCode(HttpStatus.OK);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);

        byte[] body;
        try {
            body = objectMapper.writeValueAsBytes(Map.of(
                    "status", "authenticated",
                    "username", authentication.getName()));
        } catch (JsonProcessingException ex) {
            return Mono.error(ex);
        }

        var buffer = response.bufferFactory().wrap(body);
        return response.writeWith(Mono.just(buffer));
    }
}
~~~

Reactive failure handler example:

~~~java
import java.util.Map;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.server.WebFilterExchange;
import org.springframework.security.web.server.authentication.ServerAuthenticationFailureHandler;
import reactor.core.publisher.Mono;

final class JsonServerAuthenticationFailureHandler
        implements ServerAuthenticationFailureHandler {

    private final ObjectMapper objectMapper;

    JsonServerAuthenticationFailureHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public Mono<Void> onAuthenticationFailure(
            WebFilterExchange webFilterExchange,
            AuthenticationException exception) {
        var response = webFilterExchange.getExchange().getResponse();
        response.setStatusCode(HttpStatus.UNAUTHORIZED);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);

        byte[] body;
        try {
            body = objectMapper.writeValueAsBytes(Map.of(
                    "error", "authentication_failed",
                    "message", "Username or password is incorrect"));
        } catch (JsonProcessingException ex) {
            return Mono.error(ex);
        }

        var buffer = response.bufferFactory().wrap(body);
        return response.writeWith(Mono.just(buffer));
    }
}
~~~

These are minimal examples. In production applications, ensure the response is not already committed, write the body only once, and never return internal exception messages.

### Testing Reactive Handlers Directly

You can construct a **MockServerWebExchange**, invoke the handler, and use **StepVerifier** to check publisher completion. Then assert response status/headers. For the JSON body and verifying the filter calls the handler, include a **WebTestClient** test bound to the Reactive application.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.WebFilterExchange;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

class JsonServerAuthenticationSuccessHandlerTest {

    @Test
    void returnsOkForAuthenticatedPrincipal() {
        var handler = new JsonServerAuthenticationSuccessHandler(
                new ObjectMapper());
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.post("/login").build());
        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        "lan", null, java.util.List.of());
        var webFilterExchange =
                new WebFilterExchange(exchange, chain -> Mono.empty());

        StepVerifier.create(handler.onAuthenticationSuccess(
                        webFilterExchange, authentication))
                .verifyComplete();

        assertThat(exchange.getResponse().getStatusCode())
                .isEqualTo(HttpStatus.OK);
    }
}
~~~

This test requires Spring WebFlux and Reactor Test dependencies. When testing the failure handler, create an AuthenticationException, call `onAuthenticationFailure(...)`, and assert status 401. `WebTestClient` is still required to prove the handler is attached to the authentication web filter.

### Testing Reactive Form Login via WebTestClient

With a WebFlux application configuring form login and the two Reactive handlers above, you can submit a form through the filter chain:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveFormLoginHandlerTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void validCredentialsReachReactiveSuccessHandler() {
        webTestClient.mutateWith(csrf())
                .post()
                .uri("/login")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(BodyInserters.fromFormData("username", "lan")
                        .with("password", "correct-password"))
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status").isEqualTo("authenticated");
    }

    @Test
    void invalidCredentialsReachReactiveFailureHandler() {
        webTestClient.mutateWith(csrf())
                .post()
                .uri("/login")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(BodyInserters.fromFormData("username", "lan")
                        .with("password", "wrong-password"))
                .exchange()
                .expectStatus().isUnauthorized()
                .expectBody()
                .jsonPath("$.error").isEqualTo("authentication_failed");
    }
}
~~~

The example assumes the Reactive application has the test account, handles form login at `/login`, and attaches the JSON handlers to the authentication mechanism. `csrf()` supplies the token for POST requests when CSRF is enabled. If your application uses different field names or processing URLs, adjust the body and URI to match.

## 10. Common Pitfalls

**Confusing the failure handler with the entry point.** Wrong passwords in form login usually invoke `AuthenticationFailureHandler`; anonymous access to a protected page usually invokes `AuthenticationEntryPoint`.

**Using the success handler to grant permissions.** The handler runs after authentication succeeds. Never use it to attach arbitrary roles; authorities must come from a trusted data source.

**Returning the entire Authentication object to clients.** That object may contain credentials or internal details. Return only necessary public fields such as the principal name and status.

**Returning exception messages on login failure.** Never reveal whether an account exists, is locked, or encountered an internal error. Use a generic message and safe logging for diagnostics.

**Assuming HTTP Basic always calls AuthenticationSuccessHandler.** `BasicAuthenticationFilter` typically authenticates each request and continues down the filter chain. Success/failure handlers normally attach to form login or `AuthenticationFilter`; inspect the specific filter.

**Using @WithMockUser to test success/failure handlers.** The annotation pre-builds `Authentication` and skips submitting credentials to the filter. Use `formLogin()` or a real login request to verify both handlers.

**Dropping the session when testing saved requests.** Returning to the pre-login URL requires a request cache and session. If tests create a fresh session per request, the saved request is lost.

**Mixing up redirect and JSON statuses.** Redirect handlers typically return 3xx; JSON handlers may return 200 on success and 401 on failure. Assertions must match the API contract.

**Using Servlet handlers in Reactive apps.** WebFlux uses `ServerAuthenticationSuccessHandler` and `ServerAuthenticationFailureHandler`, returning `Mono<Void>`.

**Skipping the filter chain.** Unit testing handlers only proves response generation. `MockMvc`/`WebTestClient` tests are what confirm the handlers are wired into the right filter and invoked in the real flow.

## 11. Practice Exercises

1. Write JSON success/failure handlers. Test status, content type, principal name, and generic error message directly.
2. Configure both handlers in `formLogin(...)`. Use `MockMvc` with `formLogin()` to verify valid and invalid passwords hit the right handlers.
3. Replace the JSON success handler with `SavedRequestAwareAuthenticationSuccessHandler`. Test anonymous access to a protected URL, successful login, and redirecting back to the saved URL.
4. Write a custom `AuthenticationFilter` using an `AuthenticationConverter`. Test when the converter returns `null`, when authentication succeeds, and when authentication fails.
5. Use `@WithMockUser` to test an authorized endpoint post-login, then explain why this test does not prove success/failure handlers ran.
6. Write Reactive JSON handlers and test them both directly with `StepVerifier` and through the filter chain via `WebTestClient`.
7. Contrast failed form login against anonymous access to a protected endpoint; identify the responses produced by `AuthenticationFailureHandler` and `AuthenticationEntryPoint`.

A complete test suite proves **valid credentials trigger the success handler, invalid credentials trigger the failure handler, and unauthenticated requests are handled by the entry point according to protocol**. Testing both handlers directly and through the filter chain ensures consistent login responses for browsers and REST clients on both Servlet and Reactive stacks.
