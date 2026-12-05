# AccessDeniedHandler and Insufficient-Permission Responses

## 1. When a User Is Logged In but Not Permitted

A user may log in successfully yet still not be allowed to perform every operation. For example, account **lan** has **REPORT_READ** so she can read reports, but lacks **REPORT_DELETE** so she cannot delete them. The application needs to respond consistently when requests are denied, without exposing internal security details.

In Servlet Spring Security, **AccessDeniedHandler** is responsible for handling a request rejected due to insufficient permissions. It is a key final stage of HTTP authorization: once a security filter or method security determines the caller is not permitted, the handler can return **403 Forbidden**, produce a JSON response, or redirect to an error page.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module targets real verification of authentication, authorization, and HTTP protection using **spring-security-test** on Servlet and Reactive applications, with **MockMvc**, **WebTestClient**, **@WithMockUser**, **SecurityContext**, and simulated JWT/OAuth2/OIDC. This lesson focuses on responses when a caller is **authenticated but lacks permission**, contrasting that with anonymous callers who need **AuthenticationEntryPoint**.

After this lesson, you will be able to:

- Explain the **AccessDeniedHandler.handle(...)** contract and its place in the filter chain.
- Distinguish **AccessDeniedHandler**, **AuthenticationEntryPoint**, and **AuthenticationFailureHandler**.
- Test both the default handler and a custom JSON handler directly.
- Verify **403** responses, JSON payloads, and headers via **MockMvc**.
- Separate authorization errors from CSRF errors that also return **403**.
- Write corresponding tests in WebFlux using **ServerAccessDeniedHandler** and **WebTestClient**.

## 2. What Does AccessDeniedHandler Do?

The Servlet interface **org.springframework.security.web.access.AccessDeniedHandler** defines a single method:

~~~java
public interface AccessDeniedHandler {
    void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException accessDeniedException)
            throws IOException, ServletException;
}
~~~

When invoked, the handler receives the request, response, and **AccessDeniedException**. It decides how access denial is represented over HTTP. The handler does not grant permissions, re-verify passwords, or alter the user's authorities.

The common default implementation is **AccessDeniedHandlerImpl**. If no error page is configured, it sends a **403** error. If an error page is configured, it places the exception in a request attribute and forwards to that page. For REST APIs, many applications use a custom handler to return JSON matching a unified error schema.

| Component | When It Is Used | Typical Response |
| --- | --- | --- |
| **AccessDeniedHandler** | Caller is fully authenticated but lacks permission | **403 Forbidden**, error page, or JSON |
| **AuthenticationEntryPoint** | Caller is unauthenticated and needs to initiate login | **401** challenge or login redirect |
| **AuthenticationFailureHandler** | An active login attempt, such as form login, fails | Redirect to error page or configured response |
| **AuthorizationManager** | Makes the allow/deny access decision | Grants or throws/produces a denial decision; does not format HTTP responses directly |

### The ExceptionTranslationFilter Flow

In Servlet apps, **ExceptionTranslationFilter** catches security exceptions thrown further down the filter chain. When it encounters an **AccessDeniedException**, it checks the authentication state:

- If the caller is anonymous or not fully authenticated, the filter typically invokes **AuthenticationEntryPoint** to request login.
- If the caller is fully authenticated, the filter invokes **AccessDeniedHandler** to return an insufficient-permission response.

~~~mermaid
flowchart TD
    A["Request to a protected resource"] --> B["Authorization rule / method security"]
    B --> C{"Does caller have sufficient permission?"}
    C -- "Yes" --> D["Continue processing request"]
    C -- "No" --> E["AccessDeniedException"]
    E --> F["ExceptionTranslationFilter"]
    F --> G{"Fully authenticated?"}
    G -- "No / anonymous" --> H["AuthenticationEntryPoint"]
    H --> I["401 challenge or redirect"]
    G -- "Yes" --> J["AccessDeniedHandler.handle(...)"]
    J --> K["403 / JSON / error page"]
~~~

This is the common path when exceptions pass through **ExceptionTranslationFilter**. Another filter may handle a rejection earlier. The CSRF filter also has its own handler for **AccessDeniedException** caused by missing or invalid CSRF tokens. Therefore, receiving **403** does not automatically prove a role/authority rule rejected the request.

## 3. Testing the Default AccessDeniedHandler

You can use **AccessDeniedHandlerImpl** directly when the application only needs a **403** response or an error-page forward:

~~~java
import org.springframework.security.web.access.AccessDeniedHandlerImpl;

AccessDeniedHandlerImpl handler = new AccessDeniedHandlerImpl();
~~~

To test the default behavior with no error page configured:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandlerImpl;

import static org.assertj.core.api.Assertions.assertThat;

class AccessDeniedHandlerImplTest {

    @Test
    void sendsForbiddenWhenNoErrorPageIsConfigured() throws Exception {
        AccessDeniedHandlerImpl handler = new AccessDeniedHandlerImpl();
        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        handler.handle(
                request,
                response,
                new AccessDeniedException("Insufficient authority"));

        assertThat(response.getStatus()).isEqualTo(403);
    }
}
~~~

This test verifies the status code, not a JSON body or HTML page. If **setErrorPage(...)** is configured, the handler forwards to the chosen page; in that case, test the forward target and corresponding request attributes rather than expecting REST API behavior.

## 4. Building an AccessDeniedHandler That Returns JSON

REST APIs usually need a stable error response for clients to parse. The example below returns **403**, a JSON content type, and a public error code. Internal exception contents must not be returned directly to clients.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;

final class JsonAccessDeniedHandler implements AccessDeniedHandler {

    private final ObjectMapper objectMapper;

    JsonAccessDeniedHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException exception)
            throws IOException, ServletException {

        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());

        objectMapper.writeValue(response.getOutputStream(), Map.of(
                "error", "forbidden",
                "message", "You do not have permission to access this resource",
                "path", request.getRequestURI()));
    }
}
~~~

Example response:

~~~json
{
  "error": "forbidden",
  "message": "You do not have permission to access this resource",
  "path": "/api/admin/reports"
}
~~~

Do not put **exception.getMessage()** or stack traces into public responses. Exception messages may contain resource names, internal rules, or sensitive data. If logging is needed, use controlled logging and never log tokens or credentials.

### Testing the JSON Handler Directly

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.access.AccessDeniedException;

import static org.assertj.core.api.Assertions.assertThat;

class JsonAccessDeniedHandlerTest {

    private final JsonAccessDeniedHandler handler =
            new JsonAccessDeniedHandler(new ObjectMapper());

    @Test
    void writesForbiddenJsonWithoutLeakingInternalMessage()
            throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setRequestURI("/api/admin/reports");
        MockHttpServletResponse response = new MockHttpServletResponse();

        handler.handle(
                request,
                response,
                new AccessDeniedException("internal rule id 987"));

        assertThat(response.getStatus()).isEqualTo(403);
        assertThat(response.getContentType())
                .isEqualTo(MediaType.APPLICATION_JSON_VALUE);

        String body = response.getContentAsString();
        assertThat(body).contains("\"error\":\"forbidden\"");
        assertThat(body).contains("\"path\":\"/api/admin/reports\"");
        assertThat(body).doesNotContain("internal rule id 987");
    }
}
~~~

The test verifies status, content type, stable response fields, and that internal messages do not leak. If JSON property ordering is not part of the contract, avoid comparing the entire body as a string; parse the JSON and assert each field.

## 5. Configuring the Handler in SecurityFilterChain

Registering the handler for denied HTTP requests:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;

@Configuration
class ApiAuthorizationConfiguration {

    @Bean
    AccessDeniedHandler apiAccessDeniedHandler(ObjectMapper objectMapper) {
        return new JsonAccessDeniedHandler(objectMapper);
    }

    @Bean
    SecurityFilterChain apiSecurityFilterChain(
            HttpSecurity http,
            AccessDeniedHandler apiAccessDeniedHandler) throws Exception {

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/reports/**")
                    .hasAuthority("REPORT_READ")
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated());

        http.exceptionHandling(exceptions -> exceptions
                .accessDeniedHandler(apiAccessDeniedHandler));

        return http.build();
    }
}
~~~

This configuration illustrates a Servlet application; a valid **Authentication** created by the application's authentication mechanism is required. When a logged-in user lacks permissions, **ExceptionTranslationFilter** can invoke the configured handler. If the caller is anonymous, the entry point may still be invoked instead of this handler.

Some filters, such as **CsrfFilter**, can be configured with their own **AccessDeniedHandler**. If you want the same JSON schema for CSRF errors, check how CSRF is configured in the application and ensure the corresponding handler is used. Do not assume **exceptionHandling().accessDeniedHandler(...)** automatically replaces handlers inside every filter.

## 6. HTTP Testing with MockMvc

Suppose the application has:

- Endpoint **GET /api/reports/42** requiring authority **REPORT_READ**.
- Endpoint **GET /api/admin/reports** requiring role **ADMIN**.
- **JsonAccessDeniedHandler** configured as in Section 5.
- A Spring Boot test context with Spring Security enabled and the corresponding controller present.

We can use **@WithMockUser** to test the authenticated-but-unauthorized branch:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AccessDeniedHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void readerCanAccessReport() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void readerCannotAccessAdminAndReceivesJson403() throws Exception {
        mockMvc.perform(get("/api/admin/reports"))
                .andExpect(status().isForbidden())
                .andExpect(content().contentTypeCompatibleWith("application/json"))
                .andExpect(content().json("""
                        {
                          "error": "forbidden",
                          "message": "You do not have permission to access this resource",
                          "path": "/api/admin/reports"
                        }
                        """));
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void adminCanAccessAdminResource() throws Exception {
        mockMvc.perform(get("/api/admin/reports"))
                .andExpect(status().isOk());
    }
}
~~~

These tests assume the endpoints are implemented and return **200** when the controller succeeds. **@WithMockUser** sets up an **Authentication** in **SecurityContext**; it does not test passwords, **UserDetailsService**, **AuthenticationProvider**, or JWT signatures. The goal of this test group is to prove authorization rules and the handler respond properly when the user is already authenticated.

### Testing Anonymous Requests Going Through the Entry Point

An unauthenticated request to a protected endpoint usually needs **AuthenticationEntryPoint**, not this handler. If the application uses HTTP Basic, you can test that separately:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;

@Test
void anonymousRequestGetsUnauthorizedResponse() throws Exception {
    mockMvc.perform(get("/api/admin/reports"))
            .andExpect(status().isUnauthorized());
}

@Test
void invalidCredentialsDoNotBecomeAccessDeniedResponse() throws Exception {
    mockMvc.perform(get("/api/admin/reports")
                    .with(httpBasic("lan", "wrong-password")))
            .andExpect(status().isUnauthorized());
}
~~~

These two cases test the authentication branch and the entry point. Status **401** assumes the application configures HTTP Basic with an appropriate entry point. With form login, an anonymous response might be a **302** redirect; with a JSON entry point, the body might be JSON **401**. Do not lump these tests into **403** tests and assume the same handler produces every response.

## 7. Distinguishing 403 from Authorization vs. 403 from CSRF

One of the most common reasons authorization tests fail or mislead is forgetting CSRF. When CSRF is enabled, a **POST**, **PUT**, **PATCH**, or **DELETE** request can be blocked before reaching the controller or business authorization rules.

For example, a user has **REPORT_WRITE** permission, yet the request lacks a CSRF token:

~~~java
@Test
@WithMockUser(username = "minh", authorities = "REPORT_WRITE")
void postWithoutCsrfIsRejectedByCsrfProtection() throws Exception {
    mockMvc.perform(post("/api/reports"))
            .andExpect(status().isForbidden());
}
~~~

To prove a user **lacks write permission**, supply a valid CSRF token first:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

@Test
@WithMockUser(username = "lan", authorities = "REPORT_READ")
void readerWithoutWriteAuthorityIsDeniedAfterCsrfPasses()
        throws Exception {
    mockMvc.perform(post("/api/reports").with(csrf()))
            .andExpect(status().isForbidden());
}
~~~

In the first test, **403** may be produced by **CsrfFilter**'s CSRF handler; only the second test isolates the authorization rule after CSRF passes. If the application disables CSRF for a stateless API, behavior will differ and tests must reflect the actual configuration.

## 8. AccessDeniedHandler for OAuth2 Resource Server

For bearer tokens, Spring Security provides **BearerTokenAccessDeniedHandler** to create an OAuth2-compliant denial response. When a token is valid yet lacks the required scope, the server typically returns **403** and a **WWW-Authenticate** header containing **insufficient_scope**.

Example configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResourceServerSecurityConfiguration {

    @Bean
    SecurityFilterChain resourceServerChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().authenticated());

        http.oauth2ResourceServer(resourceServer ->
                resourceServer.jwt(org.springframework.security.config.Customizer
                        .withDefaults()));

        http.exceptionHandling(exceptions -> exceptions
                .accessDeniedHandler(new BearerTokenAccessDeniedHandler()));

        return http.build();
    }
}
~~~

This is an illustrative configuration; a resource server also needs an appropriate decoder/issuer configuration. **BearerTokenAccessDeniedHandler** handles cases where the bearer token authenticated successfully but lacks permission. Missing or invalid tokens usually pass through **BearerTokenAuthenticationEntryPoint** and return **401**.

In authorization tests, **jwt()** from **spring-security-test** creates a simulated JWT context:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@Test
void validJwtWithoutRequiredScopeIsForbidden() throws Exception {
    mockMvc.perform(get("/api/reports/42")
                    .with(jwt().authorities(
                            new SimpleGrantedAuthority("SCOPE_profile.read"))))
            .andExpect(status().isForbidden());
}
~~~

This test proves the simulated user is authenticated yet lacks **SCOPE_reports.read**. It does not verify the signature, issuer, audience, or expiration of a real JWT. To test that **BearerTokenAccessDeniedHandler** is invoked with real tokens, write an appropriate resource-server/decoder test; do not treat **jwt()** as proof of token verification.

## 9. Testing Method Security and AccessDeniedException

Authorization does not live only on URLs. A service can use **@PreAuthorize** to guard business actions:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ReportService {

    @PreAuthorize("hasAuthority('REPORT_DELETE')")
    public void deleteReport(String reportId) {
        // Perform the deletion once authorized.
    }
}
~~~

To test the annotation, the application must enable method security (e.g., **@EnableMethodSecurity**) and invoke the bean through its Spring proxy. Instantiating **new ReportService()** directly bypasses the proxy and does not trigger security checks.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class ReportServiceMethodSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void readerCannotDeleteReport() {
        assertThatThrownBy(() -> reportService.deleteReport("42"))
                .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    @WithMockUser(username = "minh", authorities = "REPORT_DELETE")
    void userWithDeleteAuthorityCanDeleteReport() {
        reportService.deleteReport("42");
    }
}
~~~

Direct method tests assert that **AccessDeniedException** is thrown when permissions are missing. They do not assert a JSON HTTP response because no request runs through the servlet filter chain. When a controller calls the service during an HTTP request, **ExceptionTranslationFilter** can turn the exception into a **403** response unless another layer—such as an MVC exception resolver—handles it first. Write HTTP tests if the final HTTP response is the contract you need to protect.

## 10. AccessDeniedHandler in Spring WebFlux

The Reactive stack uses **ServerAccessDeniedHandler**, receiving **ServerWebExchange** and **AccessDeniedException** and returning **Mono<Void>**:

~~~java
public interface ServerAccessDeniedHandler {
    Mono<Void> handle(
            ServerWebExchange exchange,
            AccessDeniedException denied);
}
~~~

A default handler is **HttpStatusServerAccessDeniedHandler**, which typically returns **403**. A custom JSON handler can write the response via **ServerHttpResponse**:

~~~java
import java.util.Map;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class JsonServerAccessDeniedHandler
        implements ServerAccessDeniedHandler {

    private final ObjectMapper objectMapper;

    JsonServerAccessDeniedHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange,
            AccessDeniedException denied) {
        var response = exchange.getResponse();
        response.setStatusCode(HttpStatus.FORBIDDEN);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);

        byte[] body;
        try {
            body = objectMapper.writeValueAsBytes(Map.of(
                    "error", "forbidden",
                    "message", "You do not have permission to access this resource",
                    "path", exchange.getRequest().getPath().value()));
        } catch (JsonProcessingException ex) {
            return Mono.error(ex);
        }

        var buffer = response.bufferFactory().wrap(body);
        return response.writeWith(Mono.just(buffer));
    }
}
~~~

This is a minimal example. In production applications, ensure the response has not already been committed, write the body only once, and define a clear serialization error policy.

### Testing the Reactive Handler

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.security.access.AccessDeniedException;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

class JsonServerAccessDeniedHandlerTest {

    @Test
    void writesForbiddenJsonResponse() {
        JsonServerAccessDeniedHandler handler =
                new JsonServerAccessDeniedHandler(new ObjectMapper());
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/admin/reports").build());

        StepVerifier.create(handler.handle(
                        exchange,
                        new AccessDeniedException("internal rule")))
                .verifyComplete();

        assertThat(exchange.getResponse().getStatusCode())
                .isEqualTo(HttpStatus.FORBIDDEN);
        assertThat(exchange.getResponse().getHeaders().getContentType())
                .isEqualTo(MediaType.APPLICATION_JSON);
    }
}
~~~

This test verifies status and headers; to verify the body, inspect the response buffer written into the exchange or use a **WebTestClient** integration test.

### Testing Reactive HTTP with WebTestClient

Suppose a WebFlux application has a **SecurityWebFilterChain** configured with the JSON **ServerAccessDeniedHandler**, endpoint **/api/admin/reports** requires **ROLE_ADMIN**, and the endpoint actually exists:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveAccessDeniedHttpTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void authenticatedReaderGetsJson403ForAdminResource() {
        webTestClient.mutateWith(mockUser("lan").roles("READER"))
                .get()
                .uri("/api/admin/reports")
                .exchange()
                .expectStatus().isForbidden()
                .expectHeader().contentTypeCompatibleWith("application/json")
                .expectBody()
                .jsonPath("$.error").isEqualTo("forbidden");
    }
}
~~~

This test simulates an authenticated user in the Reactive Security context, focusing on authorization and the handler. If you need to test real credentials, use the application's actual login mechanism and matching provider configuration.

## 11. Common Pitfalls

**Calling AccessDeniedHandler for anonymous users.** Anonymous callers hitting protected resources are normally routed to **AuthenticationEntryPoint**. Access denied handlers primarily handle callers who are fully authenticated yet unauthorized.

**Confusing 403 with 401.** **401** asks the client to authenticate or supply valid credentials; **403** indicates identity is established but permission is lacking. Entry points and access denied handlers have distinct jobs.

**Treating every 403 as an authorization error.** CSRF, method security, URL rules, or custom handlers can all produce **403**. Identify which layer rejected the request before writing assertions.

**Testing only the handler directly.** Testing **handle(...)** does not prove the handler is configured in **SecurityFilterChain**. Add a **MockMvc** test with an authenticated user lacking permissions.

**Using @WithMockUser to test passwords.** The annotation pre-builds **Authentication** without running **UserDetailsService** or **PasswordEncoder**. Use HTTP Basic/form login with a real provider when testing authentication.

**Returning exception messages to clients.** Exception text can expose internal rules or sensitive data. Responses should use stable public error codes.

**Using Servlet handlers in Reactive apps.** **AccessDeniedHandler** relies on servlet request/response types; WebFlux requires **ServerAccessDeniedHandler** with **ServerWebExchange** and **Mono<Void>**.

**Skipping method security checks.** A URL may be protected while an internal service call remains unguarded. Use **@PreAuthorize** on sensitive business methods and test beans through their Spring proxy.

**Skipping response body/header assertions.** A test checking only status **403** can miss an HTML page returned instead of JSON or a missing protocol header. Assert the full client contract.

## 12. Practice Exercises

1. Write **JsonAccessDeniedHandler** returning **403** and stable JSON. Test status, content type, path, and absence of leaked exception messages directly.
2. Configure the handler in **SecurityFilterChain**. Use **MockMvc** with **@WithMockUser(authorities = "REPORT_READ")** against an **ADMIN**-only endpoint and verify the JSON **403**.
3. Send the same request anonymously and verify **AuthenticationEntryPoint** creates the configured response. Explain why the access denied handler is not called.
4. Create a **POST** request with CSRF and missing write permission; compare it against a request without CSRF to distinguish the two causes of **403**.
5. Use **BearerTokenAccessDeniedHandler** on a resource server; test a simulated valid JWT lacking the required scope. Then describe what test is needed to verify real JWTs.
6. Enable method security on a service and verify denied calls throw **AccessDeniedException**; verify HTTP calls return responses matching the API contract.
7. Write a Reactive JSON **ServerAccessDeniedHandler**, testing it both directly and via **WebTestClient**.

A solid test suite verifies **the right caller is denied, the right component handles the exception, and the client receives the expected response**. Combining handler component tests with HTTP tests clearly separates insufficient-permission errors, unauthenticated errors, and CSRF errors in Spring Security.
