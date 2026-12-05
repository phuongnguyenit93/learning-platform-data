# MockMvc and the Limitations of Not Running a Real HTTP Server

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection mechanisms using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on the **Servlet/Spring MVC** branch: understanding which components `MockMvc` passes through, setting up the Spring Security filter chain properly, and determining when testing against a real HTTP server is required. `WebTestClient` for Reactive applications or corresponding HTTP tests will be mentioned to distinguish scope.

After this lesson, you will be able to:

1. Explain why `MockMvc` can test `DispatcherServlet` and the security filter chain without opening an HTTP port.
2. Set up `MockMvc` so that Spring Security actually participates in request processing.
3. Write test cases for anonymous users, authorized/unauthorized users, and requests missing a CSRF token.
4. Distinguish between **mocking an identity** and **verifying a real login flow or token validation**.
5. Choose the right testing level when you need to verify TLS, servlet containers, reverse proxies, cookies, and network transport.

## 1. What Does MockMvc Actually Run?

`MockMvc` is an **in-process JVM** testing tool for Spring MVC. Calling `mockMvc.perform(...)` creates `MockHttpServletRequest` and `MockHttpServletResponse` objects, passes the request through the MVC components in the test application, and provides the result for assertions. It **does not start a server listening on a TCP port** and **does not send requests over the network**.

With a complete setup, the typical journey is:

~~~mermaid
flowchart LR
    A["JUnit / MockMvc.perform"] --> B["MockHttpServletRequest"]
    B --> C["Servlet Filter Chain<br/>Spring Security"]
    C --> D["DispatcherServlet"]
    D --> E["Controller / MVC"]
    E --> F["MockHttpServletResponse"]
    F --> G["andExpect(...)"]
~~~

This is a model of a single request execution in the test suite, not a real-world HTTP deployment diagram. `MockMvc` can execute endpoint mapping logic, binding, validation, exception handling, serialization, `HandlerInterceptor`s, and `Filter`s **that have been registered with the MockMvc build**. In particular, if `springSecurityFilterChain` is present, rules in `SecurityFilterChain` can block a request *before* the controller is invoked.

On a real server, there are additional steps ahead of the filter chain:

~~~text
HTTP client
  -> DNS / TCP connection / TLS / HTTP framing
  -> server or servlet container (Tomcat, Jetty, ...)
  -> servlet filters, Spring Security
  -> DispatcherServlet -> controller
  -> response over network connection
~~~

`MockMvc` bypasses the networking and server infrastructure at the start and end of the flow while still testing many application-layer security rules. Therefore, the claim that "MockMvc cannot test Spring Security because there is no HTTP server" is **false**; what needs to be verified is **whether the security filter chain is actually wired into MockMvc**.

## 2. Setting Up MockMvc with Spring Security

### 2.1. With Spring Boot

In a Servlet application using Spring Boot, the common approach is to load the application context and let Boot configure `MockMvc`:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class SecurityMvcTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

`WebEnvironment.MOCK` sets up a mock web environment; no server socket is opened. `@AutoConfigureMockMvc` registers `MockMvc` and by default includes filters from the context in the pipeline, including Spring Security if the application configures security appropriately. Keep this default when testing security; `@AutoConfigureMockMvc(addFilters = false)` skips filters and can produce misleading authorization test results.

If you only want to load the MVC layer, you can consider `@WebMvcTest`. This is a *slice test*: only a subset of beans is loaded, so you must ensure the relevant `SecurityFilterChain` configuration is present in the context and that controller dependencies are provided in the test. You should not infer from a passing `@WebMvcTest` case that the entire production security configuration has been tested.

Commonly used test dependencies with Spring Boot and Gradle:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

The application also needs the appropriate runtime starters, such as `spring-boot-starter-web` and `spring-boot-starter-security`. With Maven, add `spring-security-test` in the `test` scope alongside Spring Boot Starter Test.

### 2.2. Manually Building MockMvc with WebApplicationContext

If you create `MockMvc` manually using a builder, attach the Spring Security integration:

~~~java
@Autowired
WebApplicationContext webApplicationContext;

MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

`springSecurity()` is a configurer from `SecurityMockMvcConfigurers`; it connects `springSecurityFilterChain` to `MockMvc` and enables `SecurityContext` integration in tests. A static import is required:

~~~java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
~~~

`MockMvcBuilders.standaloneSetup(controller)` is useful when you only need to test a single controller, but it does not automatically bring in the application's full security configuration. Using it to assert that a route is "secure" can yield a **false positive** because the request never passes through `SecurityFilterChain`. For tests covering security rules, prefer `webAppContextSetup(...).apply(springSecurity())` or a Boot configuration with filters enabled.

## 3. Complete Example: Access Control and CSRF

Suppose an application has a public read API, a profile read API requiring login, and an order creation API requiring the `EDITOR` role. The example intentionally keeps **CSRF enabled** (the default in Spring Security), so a `POST` request must include a valid CSRF token even when the user is already mocked as logged in.

In a Spring Boot Servlet project, the file `src/main/java/demo/DemoApplication.java`:

~~~java
package demo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/orders").hasRole("EDITOR")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class DemoController {
    @GetMapping("/api/public")
    String publicData() {
        return "public";
    }

    @GetMapping("/api/profile")
    String profile() {
        return "private";
    }

    @PostMapping("/api/orders")
    ResponseEntity<Void> createOrder() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
~~~

The file `src/test/java/demo/DemoSecurityTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class DemoSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void publicEndpointAllowsAnonymous() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk());
    }

    @Test
    void privateEndpointRejectsAnonymous() throws Exception {
        mockMvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerCannotCreateOrder() throws Exception {
        mockMvc.perform(post("/api/orders").with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "EDITOR")
    void editorCanCreateOrder() throws Exception {
        mockMvc.perform(post("/api/orders").with(csrf()))
            .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(roles = "EDITOR")
    void missingCsrfTokenIsRejected() throws Exception {
        mockMvc.perform(post("/api/orders"))
            .andExpect(status().isForbidden());
    }
}
~~~

Points to observe:

- `permitAll()` allows `GET /api/public` without an identity.
- `anyRequest().authenticated()` requires authentication for `GET /api/profile`. Because the example configuration enables HTTP Basic, an anonymous user receives **401 Unauthorized**.
- `hasRole("EDITOR")` checks for the `ROLE_EDITOR` authority. `@WithMockUser(roles = "EDITOR")` creates this authority; `VIEWER` lacks sufficient permissions and receives **403 Forbidden**.
- `with(csrf())` supplies a valid CSRF token for the mock request. A user with the `EDITOR` role but missing a CSRF token is still blocked with **403** before controller logic runs.
- Each `andExpect(...)` verifies the **observable security outcome at the HTTP layer**, rather than simply calling the controller method directly.

> **Note on status codes:** Whether 401, 403, or 302 is returned depends on the login mechanism, `AuthenticationEntryPoint`, `AccessDeniedHandler`, and where the request is intercepted. In an application with form login enabled, an unauthenticated request may receive a **302 redirect** to the login page instead of 401. The example above enables HTTP Basic so that 401 is clearly expected.

## 4. Mocking a User Is Not the Same as Testing Real Authentication

`spring-security-test` provides multiple ways to set up security state for a request. Each approach answers a different question:

| Usage | What is well verified | What is **not** verified |
| --- | --- | --- |
| `@WithMockUser(username = "alice", roles = "EDITOR")` | Authorization, request handling with an already-populated `SecurityContext` user | Password encoder, user lookup, login flow |
| `with(user("alice").roles("EDITOR"))` | Per-request user-specific authorization | Real username/password authentication |
| `with(httpBasic("alice", "secret"))` | HTTP Basic path through the filter and the authentication mechanism **configured in the test** | TLS or real HTTP transport |
| `with(jwt())` | Resource server rules based on mocked JWT claims/authorities | Verification of signature, issuer, audience, and expiry of a real bearer token |
| `with(oauth2Login())` / `with(oidcLogin())` | Access permissions once an OAuth2/OIDC principal is present | Redirect/callback with the identity provider, authorization code exchange |

Example of setting an identity per request (with `MockMvc` configured with Security):

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/api/profile")
        .with(user("alice").roles("VIEWER")))
    .andExpect(status().isOk());
~~~

For an **OAuth2 Resource Server** application with JWT enabled, you can construct a principal carrying arbitrary scopes to test authorization rules:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
~~~

The JWT snippet above **is only an example for a `/api/reports` route and its corresponding resource server configuration**, and does not belong to `DemoApplication` in section 3; you need to add the import `org.springframework.security.core.authority.SimpleGrantedAuthority`. With `jwt()`, Spring Security Test attaches a mock `JwtAuthenticationToken`; the request does not prove that a properly signed JWT or the configured decoder (`JwtDecoder`) accepts the token.

Conversely, you can still use **MockMvc** to test real token validation **at the application layer**: send an `Authorization: Bearer <token>` header, let the real filter chain invoke the configured `JwtDecoder`, and assert the result. The limitation here lies in **the `jwt()` mock helper**, not that MockMvc itself is forced to skip JWT validation. Similarly, `httpBasic(...)` can test actual credentials through `AuthenticationProvider` if a real or test provider and user store are configured in the context.

## 5. Limitations of Not Running a Real HTTP Server

| Concern to verify | How far can MockMvc go? | When is testing over real HTTP needed? |
| --- | --- | --- |
| Security filters, endpoint rules, `@PreAuthorize`, CSRF | Can run and verify when the filter chain and method security are properly configured | When additional evidence across the full deployment path is needed |
| Status, headers, cookies from Spring MVC logic | Checks responses produced in the mock Servlet API | When concerned with how containers/proxies/browsers receive and handle headers and cookies |
| TLS, HTTP/2, TCP, socket timeout, connection reuse | Does not open network connections or perform TLS handshakes | When requirements depend on protocol or web server configuration |
| Servlet container and deployment configuration | Does not fully reproduce actual Tomcat/Jetty behavior or connector options | When bugs only appear after deployment or due to the container |
| Reverse proxy, gateway, forwarded headers | Can simulate incoming headers to test application logic | When you must verify that the proxy actually normalizes/forwards headers correctly |
| CORS and CSRF | Can test CORS filter logic, simulated `OPTIONS` preflight, and CSRF in Spring Security | When you want to verify the actual browser → proxy → server flow |
| Streaming, SSE, WebSocket, backpressure, and high load | Does not fully simulate network transport, link speed, or real multi-connection behavior | When evaluating streaming, protocol upgrades, performance, or stability |
| OAuth2/OIDC with external providers | Can test authorization using a mock principal or mocked integration components | When you need to verify redirect URIs, cookies, callbacks, and cross-party token exchanges |

Two commonly misunderstood boundaries:

**First, no server does not mean no filters.** When MockMvc is configured properly, Spring Security can still execute authentication, deny access, check CSRF, write security headers, and forward requests to controllers. Whether filters run is a property **of the test configuration**.

**Second, a "green" MockMvc test does not guarantee that real transport is secure.** For example, a test can confirm that the application sets `Secure` on a session cookie, but it cannot verify that the production reverse proxy actually uses HTTPS or forwards `X-Forwarded-Proto` properly. Additional proxy configuration tests can be written in an integration environment.

### Choosing the Testing Level

~~~mermaid
flowchart TD
    A["What needs to be verified?"] --> B{"MVC rules / SecurityFilterChain<br/>inside the application?"}
    B -->|Yes| C["MockMvc + spring-security-test"]
    B -->|No| D{"Need real HTTP communication<br/>with the container?"}
    D -->|Yes| E["@SpringBootTest(RANDOM_PORT)<br/>+ HTTP client"]
    D -->|No| F["Choose a smaller test:<br/>unit test / method security test"]
    C --> G["Add integration tests when<br/>infrastructure or deployment config carries risk"]
~~~

To actually open an HTTP port, you can use:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpIntegrationTest {
    @Autowired
    TestRestTemplate http;

    @Test
    void publicEndpointIsReachableOverHttp() {
        ResponseEntity<String> response =
            http.getForEntity("/api/public", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
    }
}
~~~

The example assumes the corresponding imports for JUnit, Spring Boot, `ResponseEntity`, `HttpStatus`, and AssertJ; `TestRestTemplate` belongs to `org.springframework.boot.test.web.client.TestRestTemplate`. Unlike `MockMvc`, the client in this example sends requests to the server on a random port started by Spring Boot. You can also use `WebTestClient.bindToServer()`; distinguish this from `WebTestClient` bound to the application context or `MockMvcWebTestClient`, because those context-bound approaches also **do not perform HTTP over the network**.

If you are testing a **Reactive/WebFlux** application, do not use `MockMvc` to simulate the WebFlux pipeline: use `WebTestClient` with the appropriate `spring-security-test` tools for reactive security. The principle of distinguishing between "bound to context" and "bound to server" remains similar.

## 6. Mistakes That Render Security Tests Meaningless

**Disabling filters and concluding an endpoint is protected.** For example, `@AutoConfigureMockMvc(addFilters = false)` or `standaloneSetup(...)` without Spring Security integration can return 200/201 for an anonymous user. Verify that filters are loaded and write at least one **access-denied** test case for the same endpoint.

**Confusing 401 with 403.** 401 typically indicates unauthenticated access requiring a login mechanism; 403 typically indicates authenticated access lacking sufficient permissions, or a request blocked by CSRF. However, filter order and the entry point determine the exact outcome; do not hardcode one status for every login type.

**Forgetting CSRF and blaming authorization.** A `POST` with `@WithMockUser(roles = "EDITOR")` can still receive 403 if the CSRF token is missing. Add `with(csrf())` to isolate the authorization rule; write a separate case with a missing or invalid CSRF token to test the protection mechanism.

**Using `@WithMockUser` to prove a password is correct.** This annotation provides an already-authenticated identity in the context; it does not pass through the login endpoint, password encoder, or user lookup. To test authentication, send actual credentials through the configured mechanism.

**Using `with(jwt())` to prove a JWT has a valid signature.** This processor is designed for fast authorization testing with a mock authentication. To test signature/expiry/issuer/audience protection, send a real bearer token and configure the decoder, or write a dedicated test case for the decoder.

**Equating `@SpringBootTest` with "running real HTTP".** `WebEnvironment.MOCK` does not open an HTTP port. Even in a test using `RANDOM_PORT`, a request sent through a `MockMvc` object still does not go through the port; only requests from an HTTP client targeting the server port actually do so.

## 7. Minimum Checklist of Test Cases to Include

For an endpoint requiring authentication, authorization, and CSRF, a worthwhile test suite should cover both success and failure:

| Scenario | Request / identity | Expected in section 3 config |
| --- | --- | --- |
| Public | `GET /api/public`, anonymous | 200 |
| Private path | `GET /api/profile`, anonymous | 401 (HTTP Basic) |
| Sufficient role, valid CSRF | `POST /api/orders`, `EDITOR` and `csrf()` | 201 |
| Wrong role, valid CSRF | `POST /api/orders`, `VIEWER` and `csrf()` | 403 |
| Sufficient role, missing CSRF | `POST /api/orders`, `EDITOR` without `csrf()` | 403 |

When the system uses JWT/OIDC, add corresponding tests for missing scopes, expired tokens, invalid signatures, wrong issuer/audience, and invalid callbacks. Clearly separate the group using **mocked authentication** to test *authorization* from the group sending **real credentials/tokens** to test *authentication*.

## 8. Self-Practice

1. Add a `DELETE /api/orders/{id}` endpoint accessible only to `ADMIN`. Write three tests: `EDITOR` gets 403, `ADMIN` with a CSRF token succeeds, and `ADMIN` without a CSRF token gets 403.
2. Remove security filters integration from the test configuration, re-run the access-denied tests, and explain why the results change. Restore the filters before finishing.
3. Switch the configuration from HTTP Basic to form login and observe the status of an anonymous request. Explain when 302 is returned instead of 401.
4. Add an integration test running on `RANDOM_PORT`, send a request with a real HTTP client, and compare the test coverage scope with the corresponding `MockMvc` test.

**Key Takeaway:** `MockMvc` is well-suited for verifying Spring MVC/Spring Security rules inside the test process, provided the filters and context are set up accurately. It does not replace tests with a real HTTP server and transport when security requirements depend on the container, TLS, proxies, or communication flows with external systems.
