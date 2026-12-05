# AuthenticationEntryPoint and Unauthenticated Responses

## 1. Why Should Unauthenticated Responses Be Tested?

An unauthenticated user calls a protected API. The application must decide how to initiate authentication: return HTTP `401 Unauthorized` with a `WWW-Authenticate` challenge, redirect to a login page, or return JSON matching an API contract. When a user is already logged in but lacks permission, the application typically returns `403 Forbidden` instead of asking them to log in again.

In Servlet Spring Security, `AuthenticationEntryPoint` defines how the application responds when authentication needs to begin. It is a critical integration point between the security filter chain and HTTP. A misconfigured entry point can cause an API to return an HTML redirect to machine clients, omit a challenge header, or leak internal details in error messages.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module targets real verification of authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC. This lesson focuses on responses to unauthenticated requests while distinguishing entry points from failure handlers and access denied handlers.

After this lesson, you will be able to:

- Explain the role of `AuthenticationEntryPoint` and when `commence(...)` is invoked.
- Distinguish `401`, `403`, login redirects, and HTTP Basic/Bearer challenges.
- Test an entry point directly using mock request/response objects.
- Test security filter chain responses with `MockMvc`.
- Design a JSON entry point for REST APIs without leaking sensitive information.
- Identify the corresponding entry point in WebFlux and test it with `WebTestClient`.

## 2. What Does AuthenticationEntryPoint Do?

In Servlet apps, `org.springframework.security.web.AuthenticationEntryPoint` defines a single method:

~~~java
public interface AuthenticationEntryPoint {
    void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException authException)
            throws IOException, ServletException;
}
~~~

`commence(...)` receives the original request, the response to populate, and the authentication exception. It **initiates or prompts the client to authenticate** according to the application's chosen mechanism. The entry point does not check passwords, grant authorities, or perform login itself.

Common implementations:

| Entry Point | Typical Behavior | Use Case |
| --- | --- | --- |
| `BasicAuthenticationEntryPoint` | Returns `401` and `WWW-Authenticate: Basic ...` header | APIs using HTTP Basic |
| `BearerTokenAuthenticationEntryPoint` | Returns `401` and a Bearer challenge, optionally with OAuth2 error codes | Resource servers using bearer tokens |
| `LoginUrlAuthenticationEntryPoint` | Redirects to a login URL, usually `302` | Web apps using form login |
| `HttpStatusEntryPoint` | Returns a configured HTTP status | APIs needing a simple status without a specific challenge |
| Custom entry point | Returns JSON, XML, or a contract-specific response | REST APIs or internal protocols |
| `DelegatingAuthenticationEntryPoint` | Picks an entry point based on `RequestMatcher` | One application serving multiple client types |

With HTTP `401`, the server usually sends an appropriate challenge in the `WWW-Authenticate` header so clients know how to supply credentials. HTTP `403` means the server understood the request but refuses to fulfill it; it does not ask the client to log in again.

### Handling Flow in the Security Filter Chain

`ExceptionTranslationFilter` is a key component that translates security exceptions into HTTP responses. When it catches an `AccessDeniedException`, it checks the authentication state:

- If the caller is not fully authenticated (e.g., anonymous), the filter starts authentication by invoking `AuthenticationEntryPoint`.
- If the caller is already authenticated but lacks permission, the filter delegates to `AccessDeniedHandler` to produce a denial response, usually `403`.

~~~mermaid
flowchart TD
    A["Request to a protected resource"] --> B["Security filter chain"]
    B --> C["AccessDeniedException or AuthenticationException"]
    C --> D["ExceptionTranslationFilter / authentication filter"]
    D --> E{"Is caller fully authenticated?"}
    E -- "No" --> F["AuthenticationEntryPoint.commence(...)"]
    F --> G["401 challenge or login redirect"]
    E -- "Yes" --> H["AccessDeniedHandler"]
    H --> I["403 Forbidden"]
~~~

The diagram illustrates the typical flow for a request blocked by access control. Some authentication filters, such as HTTP Basic or Bearer token filters, may call the entry point directly when credentials are invalid. Form login typically uses `AuthenticationFailureHandler` when submitted form credentials fail. Therefore, not every login error follows the exact same call path.

## 3. Distinguishing Entry Point, Failure Handler, and Access Denied Handler

These three components address three distinct situations:

| Component | When It Runs | Typical Result |
| --- | --- | --- |
| `AuthenticationEntryPoint` | Client must start authentication to reach a protected resource, or a filter needs to respond to an authentication error | `401`, challenge, or redirect |
| `AuthenticationFailureHandler` | User submits credentials via a login mechanism like form login and authentication fails | Redirect to error page or custom response |
| `AccessDeniedHandler` | Caller is already authenticated but not permitted to access the resource | `403 Forbidden` |

For example, a request without credentials to `/api/profile` may trigger `ExceptionTranslationFilter` to call the entry point. An HTTP Basic request with a wrong password may cause `BasicAuthenticationFilter` to invoke the entry point. Meanwhile, a form login submission with a wrong password normally invokes `UsernamePasswordAuthenticationFilter`'s failure handler.

**Do not use an entry point to stand in for all authentication error handling.** If your goal is testing failed form login, test the failure handler. If your goal is testing an authenticated user missing a role, test the access denied handler. Test whichever component actually produces the response in the application flow.

### 401 and 403 in Common Cases

| Caller State | Example | Typical Outcome |
| --- | --- | --- |
| Missing credentials | Calling a protected endpoint configured with HTTP Basic | `401` and Basic challenge |
| Invalid credentials | Wrong HTTP Basic password | `401` and Basic challenge |
| Missing or invalid bearer token | Calling a resource server with no token or bad token | Usually `401`, Bearer challenge |
| Authenticated but missing authority | User with `REPORT_READ` calls an `ADMIN` endpoint | `403` |
| Anonymous accessing a protected URL in a form-login web app | Browser opens a page requiring login | Usually `302` redirect to the login page |
| `POST` request missing CSRF token when CSRF is enabled | User has permission but request lacks CSRF | Usually `403` before business permission checks |

The status codes in this table reflect common defaults, not immutable guarantees. `AuthenticationEntryPoint`, `AccessDeniedHandler`, CSRF settings, filter types, and content negotiation can all alter the response.

## 4. Testing AuthenticationEntryPoint Directly

Direct component tests verify the response an entry point creates independently of the filter chain. The next example uses `HttpStatusEntryPoint` to return `401`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.http.HttpStatus;

import static org.assertj.core.api.Assertions.assertThat;

class HttpStatusEntryPointTest {

    @Test
    void returnsUnauthorizedStatus() throws Exception {
        HttpStatusEntryPoint entryPoint =
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);
        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        entryPoint.commence(
                request,
                response,
                new org.springframework.security.authentication
                        .InsufficientAuthenticationException(
                                "Authentication is required"));

        assertThat(response.getStatus()).isEqualTo(401);
    }
}
~~~

This test verifies only the status code. `HttpStatusEntryPoint` does not add a Basic challenge or a JSON body on its own. If your API contract requires specific headers or content, test an entry point that implements that contract.

### Testing BasicAuthenticationEntryPoint

`BasicAuthenticationEntryPoint` sends a challenge to the client. Test example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.web.authentication.www.BasicAuthenticationEntryPoint;

import static org.assertj.core.api.Assertions.assertThat;

class BasicAuthenticationEntryPointTest {

    @Test
    void sendsBasicChallengeAndUnauthorizedStatus() throws Exception {
        BasicAuthenticationEntryPoint entryPoint =
                new BasicAuthenticationEntryPoint();
        entryPoint.setRealmName("reports-api");
        entryPoint.afterPropertiesSet();

        MockHttpServletResponse response = new MockHttpServletResponse();

        entryPoint.commence(
                new MockHttpServletRequest(),
                response,
                new BadCredentialsException("Invalid credentials"));

        assertThat(response.getStatus()).isEqualTo(401);
        assertThat(response.getHeader("WWW-Authenticate"))
                .startsWith("Basic")
                .contains("reports-api");
    }
}
~~~

Avoid overly brittle full-string equality assertions on the header if the application allows changing the realm or challenge parameters. Check the required scheme, realm, and status.

## 5. Building a JSON Entry Point for a REST API

An API usually needs a consistent JSON response rather than an HTML redirect. A custom entry point can return status `401`, a JSON content type, and a stable error code:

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
import org.springframework.security.web.AuthenticationEntryPoint;

final class JsonAuthenticationEntryPoint implements AuthenticationEntryPoint {

    private final ObjectMapper objectMapper;

    JsonAuthenticationEntryPoint(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException authException)
            throws IOException, ServletException {

        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());

        objectMapper.writeValue(response.getOutputStream(), Map.of(
                "error", "unauthorized",
                "message", "Authentication is required",
                "path", request.getRequestURI()));
    }
}
~~~

Example response:

~~~json
{
  "error": "unauthorized",
  "message": "Authentication is required",
  "path": "/api/profile"
}
~~~

Do not write `authException.getMessage()` directly into public responses. Exception messages can expose internal details or information that should remain private. If a correlation ID is needed, obtain it from the application's trusted tracing mechanism.

### Testing the JSON Entry Point

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.InsufficientAuthenticationException;

import static org.assertj.core.api.Assertions.assertThat;

class JsonAuthenticationEntryPointTest {

    private final JsonAuthenticationEntryPoint entryPoint =
            new JsonAuthenticationEntryPoint(new ObjectMapper());

    @Test
    void writesStableJsonResponseWithoutLeakingExceptionMessage()
            throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setRequestURI("/api/profile");
        MockHttpServletResponse response = new MockHttpServletResponse();

        entryPoint.commence(
                request,
                response,
                new InsufficientAuthenticationException(
                        "internal authentication detail"));

        assertThat(response.getStatus()).isEqualTo(401);
        assertThat(response.getContentType())
                .isEqualTo(MediaType.APPLICATION_JSON_VALUE);

        String body = response.getContentAsString();
        assertThat(body).contains("\"error\":\"unauthorized\"");
        assertThat(body).contains("\"path\":\"/api/profile\"");
        assertThat(body).doesNotContain("internal authentication detail");
    }
}
~~~

Assertions verify the response body via stable fields. If JSON field order is not part of the contract, avoid comparing the entire JSON payload as a raw string; parse the JSON and assert individual fields.

## 6. Configuring the Entry Point on SecurityFilterChain

Servlet application example using HTTP Basic and the JSON entry point:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    AuthenticationEntryPoint apiAuthenticationEntryPoint(
            ObjectMapper objectMapper) {
        return new JsonAuthenticationEntryPoint(objectMapper);
    }

    @Bean
    SecurityFilterChain apiSecurityFilterChain(
            HttpSecurity http,
            AuthenticationEntryPoint apiAuthenticationEntryPoint)
            throws Exception {

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated());

        http.httpBasic(basic -> basic
                .authenticationEntryPoint(apiAuthenticationEntryPoint));

        http.exceptionHandling(exceptions -> exceptions
                .authenticationEntryPoint(apiAuthenticationEntryPoint));

        return http.build();
    }
}
~~~

Configuring the entry point on HTTP Basic ensures the filter uses that chosen response when Basic credentials fail. Configuring `exceptionHandling(...)` sets the default entry point when `ExceptionTranslationFilter` needs to initiate authentication for a protected resource. When an application combines multiple authentication mechanisms, check the specific entry point of each filter and matcher; a default configuration does not necessarily override every filter's own setting.

With form login, the response to wrong form credentials is usually controlled by `AuthenticationFailureHandler`. The entry point is mainly invoked when an anonymous user accesses a protected resource, such as redirecting to the login page.

## 7. HTTP Testing with MockMvc

Suppose a Spring Boot application has `ApiSecurityConfiguration` above, `GET /api/profile` requires login, and `GET /api/public/ping` is publicly accessible. The test context also needs a valid `UserDetailsService` and `PasswordEncoder` for HTTP Basic to operate.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AuthenticationEntryPointHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousRequestReceivesJson401() throws Exception {
        mockMvc.perform(get("/api/profile"))
                .andExpect(status().isUnauthorized())
                .andExpect(content().contentTypeCompatibleWith("application/json"))
                .andExpect(content().json("""
                        {
                          "error": "unauthorized",
                          "message": "Authentication is required",
                          "path": "/api/profile"
                        }
                        """));
    }

    @Test
    void invalidBasicCredentialsReceiveJson401() throws Exception {
        mockMvc.perform(get("/api/profile")
                        .with(httpBasic("lan", "wrong-password")))
                .andExpect(status().isUnauthorized())
                .andExpect(content().contentTypeCompatibleWith("application/json"));
    }

    @Test
    void publicEndpointDoesNotInvokeEntryPoint() throws Exception {
        mockMvc.perform(get("/api/public/ping"))
                .andExpect(status().isOk());
    }
}
~~~

This is an integration pattern depending on configured endpoints and test beans. When the JSON entry point is properly wired, both anonymous requests and bad Basic credentials return JSON `401`. This proves the entry point configuration is active in the filter chain, unlike testing `commence(...)` directly.

### Distinguishing 403 for Missing Permissions

Suppose `/api/admin` requires `ROLE_ADMIN`. When a user is authenticated but lacks permission, the response should be handled by `AccessDeniedHandler`, not the entry point:

~~~java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "lan", authorities = "ROLE_READER")
void authenticatedUserWithoutAdminRoleReceives403() throws Exception {
    mockMvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
}
~~~

`@WithMockUser` pre-populates an `Authentication` in `SecurityContext`, making it suitable for isolating authorization checks. It does not check passwords, `UserDetailsService`, or providers. This test only proves that a user treated as authenticated lacks the required permission.

If a `POST` is protected by CSRF, a request without a token may also return `403` before authorization rules run. When testing the entry point or business permissions, send a valid CSRF token when required:

~~~java
mockMvc.perform(post("/api/profile")
        .with(csrf())
        .with(user("lan").authorities(
                new SimpleGrantedAuthority("PROFILE_WRITE"))))
    .andExpect(status().isForbidden()); // if the rule denies PROFILE_WRITE
~~~

This snippet illustrates an authorization test and requires importing `csrf()`, `user(...)`, and `SimpleGrantedAuthority`. Do not interpret a CSRF `403` as proof that the entry point works.

## 8. Redirect Entry Point for Web Applications

For browser applications using form login, the entry point can redirect anonymous users to the login page:

~~~java
import org.springframework.security.web.authentication.LoginUrlAuthenticationEntryPoint;

LoginUrlAuthenticationEntryPoint entryPoint =
        new LoginUrlAuthenticationEntryPoint("/login");
~~~

When accessing a protected URL, the response is typically `302 Found` with a `Location: /login` header (possibly including saved-request parameters or context path depending on configuration). Direct tests can verify the redirect:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.InsufficientAuthenticationException;
import org.springframework.security.web.authentication.LoginUrlAuthenticationEntryPoint;

import static org.assertj.core.api.Assertions.assertThat;

class LoginRedirectEntryPointTest {

    @Test
    void redirectsToLoginPage() throws Exception {
        LoginUrlAuthenticationEntryPoint entryPoint =
                new LoginUrlAuthenticationEntryPoint("/login");
        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        entryPoint.commence(
                request,
                response,
                new InsufficientAuthenticationException("Login required"));

        assertThat(response.getStatus()).isEqualTo(302);
        assertThat(response.getRedirectedUrl()).isEqualTo("/login");
    }
}
~~~

Avoid using a redirect entry point for JSON APIs. Machine clients normally expect a `401` with a stable structure, not an HTML login page. Applications serving both browsers and APIs can pick an entry point by `RequestMatcher` or request content type.

## 9. DelegatingAuthenticationEntryPoint and Multiple Client Types

`DelegatingAuthenticationEntryPoint` selects an entry point using `RequestMatcher`. For example, an application can return JSON for `/api/**` and redirect for web pages:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.authentication.DelegatingAuthenticationEntryPoint;
import org.springframework.security.web.authentication.LoginUrlAuthenticationEntryPoint;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

Map<RequestMatcher, AuthenticationEntryPoint> entryPoints =
        new LinkedHashMap<>();
entryPoints.put(
        new AntPathRequestMatcher("/api/**"),
        jsonAuthenticationEntryPoint);

DelegatingAuthenticationEntryPoint entryPoint =
        new DelegatingAuthenticationEntryPoint(entryPoints);
entryPoint.setDefaultEntryPoint(
        new LoginUrlAuthenticationEntryPoint("/login"));
~~~

This snippet illustrates URL-based selection; matcher classes may vary by Spring Security version. In tests, verify at least:

- URL `/api/profile` invokes the JSON entry point.
- URL `/web/account` invokes the default redirect entry point.
- A URL matching multiple matchers uses the first matching entry point in configured order.

If deciding based on the `Accept` header, test `application/json`, `text/html`, and missing header cases. Never rely on `User-Agent` as a security boundary.

## 10. Bearer Tokens and Resource Server Responses

With OAuth2 Resource Server, `BearerTokenAuthenticationEntryPoint` produces a protocol-compliant Bearer challenge. Common cases:

| Scenario | Typical Response |
| --- | --- |
| No bearer token on an endpoint requiring authentication | `401` and `WWW-Authenticate: Bearer` |
| Invalid or expired token | `401`, potentially with `error="invalid_token"` |
| Valid token but missing scope | `403`, typically with an `insufficient_scope` challenge |

To test a resource server:

- Use `jwt()` in `spring-security-test` to construct a simulated `JwtAuthenticationToken` and test authorization.
- Use real tokens/decoders/validators in integration tests when verifying signatures, issuer, audience, expiration, or that the entry point handles real bearer authentication errors.

`jwt()` skips decoding and verifying JWT signatures. Thus a `jwt().authorities(...)` test returning `403` or `200` proves only authorization logic under a simulated context—it does not prove `BearerTokenAuthenticationEntryPoint` or `JwtDecoder` processes real tokens properly.

## 11. Entry Points in Spring WebFlux

Reactive applications use the `ServerAuthenticationEntryPoint` contract, taking `ServerWebExchange` and `AuthenticationException` and returning `Mono<Void>`:

~~~java
public interface ServerAuthenticationEntryPoint {
    Mono<Void> commence(
            ServerWebExchange exchange,
            AuthenticationException ex);
}
~~~

Common implementations include:

- `HttpStatusServerEntryPoint`: returns a configured status.
- `RedirectServerAuthenticationEntryPoint`: redirects to a login page.
- Custom entry point: writes a JSON response via `ServerHttpResponse`.

Reactive JSON entry point example:

~~~java
import java.util.Map;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.server.ServerAuthenticationEntryPoint;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class JsonServerAuthenticationEntryPoint
        implements ServerAuthenticationEntryPoint {

    private final ObjectMapper objectMapper;

    JsonServerAuthenticationEntryPoint(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public Mono<Void> commence(
            ServerWebExchange exchange,
            AuthenticationException exception) {
        var response = exchange.getResponse();
        response.setStatusCode(HttpStatus.UNAUTHORIZED);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);

        byte[] body;
        try {
            body = objectMapper.writeValueAsBytes(Map.of(
                    "error", "unauthorized",
                    "message", "Authentication is required",
                    "path", exchange.getRequest().getPath().value()));
        } catch (JsonProcessingException ex) {
            return Mono.error(ex);
        }

        var buffer = response.bufferFactory().wrap(body);
        return response.writeWith(Mono.just(buffer));
    }
}
~~~

This is a minimal example; Reactive responses can only be written once. In production applications, handle cases where the response is already committed and define a consistent serialization error policy.

### Testing with WebTestClient

When a WebFlux application configures a `SecurityWebFilterChain` with the JSON entry point and `/api/profile` requires authentication, you can test it as follows:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveAuthenticationEntryPointTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void anonymousRequestGetsJson401() {
        webTestClient.get()
                .uri("/api/profile")
                .exchange()
                .expectStatus().isUnauthorized()
                .expectHeader().contentTypeCompatibleWith("application/json")
                .expectBody()
                .jsonPath("$.error").isEqualTo("unauthorized");
    }
}
~~~

This test must run against a real WebFlux application with matching endpoints and entry point configuration. Never mix `MockMvc` with Servlet `SecurityFilterChain` in Reactive tests; the two stacks use different filters, request/response types, and entry points.

## 12. Common Pitfalls

**Using an entry point to verify passwords.** `AuthenticationEntryPoint` only creates responses when authentication must begin. Password verification belongs to providers/managers or login failure handlers.

**Returning 403 for all anonymous requests.** For protected resources, HTTP Basic normally uses `401` so clients know authentication is needed. `403` fits authenticated callers lacking permissions, though specific configurations may vary.

**Returning HTML redirects to APIs.** API clients generally cannot handle a login page. Choose a JSON entry point or an appropriate challenge for `/api/**`.

**Omitting WWW-Authenticate.** For Basic/Bearer, a test checking only status `401` may miss a required client challenge. Assert the scheme and required parameters.

**Exposing authException in the response.** Never echo raw exception messages or stack traces. Use a stable public error code and keep diagnostic details in secure logs.

**Confusing AuthenticationFailureHandler with AuthenticationEntryPoint.** Submitting wrong form-login credentials typically triggers the failure handler; an anonymous user hitting a protected resource typically triggers the entry point. Test the right entry point of each flow.

**Confusing AccessDeniedHandler with the entry point.** An authenticated user lacking permissions should be handled by the access denied handler. If a test receives `403`, do not conclude the entry point ran.

**Ignoring CSRF when testing POST.** `403` can come from CSRF before authorization runs. Send valid CSRF tokens when testing permissions; omit the token intentionally when testing CSRF.

**Testing only commence(...) directly.** A component test does not prove the entry point is wired into the right filter chain. Include at least one HTTP test for an anonymous request.

**Assuming Servlet and Reactive share the same interface.** `AuthenticationEntryPoint` uses `HttpServletRequest/Response`; `ServerAuthenticationEntryPoint` uses `ServerWebExchange` and `Mono<Void>`. Tests must target the right stack.

## 13. Practice Exercises

1. Write a JSON entry point returning `401`, JSON content type, and a stable error code. Test status, headers, and body directly; verify no internal exception messages leak out.
2. Configure HTTP Basic to use that entry point. Use `MockMvc` to verify both missing credentials and wrong passwords return `401` matching the API contract.
3. Add an `ADMIN`-only endpoint. Use `@WithMockUser` with `ROLE_READER` to verify `403`; explain why this test does not go through the entry point.
4. Build a web app with form login. Verify that anonymous requests redirect to `/login`, while invalid form credentials are handled by `AuthenticationFailureHandler`.
5. Use `DelegatingAuthenticationEntryPoint` to pick JSON for `/api/**` and redirect for `/web/**`. Write tests proving the matchers pick the right entry point.
6. For a resource server, contrast a `jwt()` test used to check authorization with a decoder/entry-point test used to check invalid tokens.
7. Write a Reactive `ServerAuthenticationEntryPoint` returning JSON and use `WebTestClient` to test an anonymous request.

A strong test suite verifies **who produces the response, whether the response matches protocol and content expectations, and whether the filter chain actually invokes the configured entry point**. Separating `401`, `403`, redirects, and login errors keeps application responses consistent across browsers, REST clients, and resource servers.
