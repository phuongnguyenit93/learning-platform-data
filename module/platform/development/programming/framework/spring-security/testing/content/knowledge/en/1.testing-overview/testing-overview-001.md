# What Is Spring Security Test and What Problem Does It Solve?

## Learning Objectives

After this lesson, you will be able to:

- Explain why an API that works correctly for business logic can still have authentication or authorization vulnerabilities.
- Distinguish HTTP-layer security testing from method-level testing, real-token testing, and end-to-end testing.
- Use `spring-security-test` with `MockMvc` (Servlet) or `WebTestClient` (Reactive) to mock users, authorities, and access scenarios.
- Recognize the role of `@WithMockUser`, `SecurityContext`, `csrf()`, `jwt()`, OAuth2/OIDC mocks, and the meaning of `200`, `401`, and `403` status codes.
- Design a test matrix that covers both **allowed** access and access that **must be denied**.

## 1. The Problem: Correct Business Logic Does Not Guarantee Correct Security

Suppose an application has three APIs:

| API | Protection Rule |
| --- | --- |
| `GET /api/me` | Only authenticated users may view their own information. |
| `GET /api/admin/report` | Only users with the `ADMIN` role may view the admin report. |
| `POST /api/transfers` | Must be authenticated; with the default CSRF configuration, state-changing requests require a valid CSRF token. |

A unit test calling `controller.adminReport()` directly might return the correct data even if the running application actually allows regular users to access the admin report. The reason is that a direct call can bypass the **security filter chain**, where Spring Security handles authentication, CSRF, and URL-based authorization rules.

Conversely, a test that only proves `GET /api/admin/report` returns `200 OK` for an administrator is not enough either: if a regular user still receives `200`, the security policy has failed. Therefore, Spring Security testing must include both **positive cases** (authorized users are granted access) and **negative cases** (unauthorized or unauthenticated users are denied).

**Spring Security Test** is a set of utilities in the `spring-security-test` library for setting up security contexts and verifying Spring Security behavior in tests. It supports both **Servlet** and **Reactive** applications, as well as authentication via standard accounts, JWT, OAuth2, and OpenID Connect (OIDC).

## 2. Where Does Spring Security Test Fit in the Processing Flow?

### 2.1. Two Fundamental Security Questions

- **Authentication:** *Who does this request represent?* For example: unauthenticated, `linh`, or a JWT representing a service.
- **Authorization:** *What is that identity allowed to do?* For example: `ROLE_ADMIN` can view reports, whereas `ROLE_USER` cannot.

In Spring Security, the authentication result is typically represented by an `Authentication` object containing the principal, authentication status, and a list of `GrantedAuthority` instances. This information is used to make authorization decisions.

In the **Servlet** model, the security context is accessed through `SecurityContextHolder` during request processing. In **Reactive/WebFlux**, Spring Security propagates the context along the Reactor chain via `ReactiveSecurityContextHolder`; you should not rely on Servlet `ThreadLocal` as the context storage mechanism for Reactive flows.

### 2.2. Testing at the HTTP Layer

~~~mermaid
flowchart LR
    T["JUnit / Test"] --> R["MockMvc or WebTestClient"]
    R --> F["Security Filter Chain (Servlet) or WebFilter Chain (Reactive)"]
    F --> C["Controller / Handler"]
    C --> M["Service with authorization check (if any)"]
    M --> O["HTTP response"]
    O --> A["Assert: 200 / 401 / 403 / response body"]
~~~

Testing tools allow you to send simulated requests through Spring's web processing mechanism, usually without opening a real HTTP port. When the security chain is properly integrated, tests can verify the access rules that the application enforces on requests.

**An important distinction:** mocking a user or JWT lets you test *authorization decisions* very quickly, but it does not automatically prove that passwords are verified correctly, that JWT signatures are validated, or that the entire OAuth2/OIDC redirect flow works with a real identity provider.

## 3. Libraries and Commonly Used Components

For a Spring Boot project using Gradle, you can declare the following test dependencies (library versions are typically managed by Spring Boot):

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

The application needs the appropriate runtime starters, such as Spring Security and either Spring MVC or WebFlux. Do not add both web stacks just to run a test example.

| Tool | Purpose |
| --- | --- |
| `MockMvc` | Sends and asserts simulated HTTP requests in **Servlet/Spring MVC** applications. |
| `WebTestClient` | Sends and asserts requests in **Reactive/WebFlux**; can also be used in other HTTP test modes, though attaching mock security differs. |
| `@WithMockUser` | Preconfigures a mock user for a test method or test class. |
| `@WithUserDetails` / `@WithSecurityContext` | Uses an account from `UserDetailsService` or creates a custom authentication context. |
| `user()`, `httpBasic()`, `csrf()` | Attaches an identity, HTTP Basic header, or CSRF token to a `MockMvc` request. |
| `jwt()`, `opaqueToken()` | Mocks bearer token authentication for testing authorization in the application. |
| `oauth2Login()`, `oidcLogin()` | Mocks an OAuth2 or OIDC login principal in Servlet tests. |

In the examples below, the APIs represent an **illustrative security contract**. When applying this to a real project, replace the paths and authorization conditions according to your application.

## 4. Servlet Example: Testing with MockMvc

### 4.1. Creating a Minimal Security Policy

The following example uses the familiar DSL syntax of Spring Security 6.x; in projects on other versions, refer to the corresponding configuration API.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@Configuration
class DemoSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
        // CSRF remains enabled by default.
    }
}

@RestController
@RequestMapping("/api")
class DemoController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/admin/report")
    Map<String, String> adminReport() {
        return Map.of("status", "ready");
    }

    @GetMapping("/reports/daily")
    Map<String, String> dailyReport() {
        return Map.of("report", "daily");
    }

    @PostMapping("/transfers")
    ResponseEntity<Void> transfer() {
        return ResponseEntity.ok().build();
    }
}
~~~

The configuration above requires every request to be authenticated. Specifically, `/api/admin/**` requires the admin role; `/api/reports/**` requires the `SCOPE_reports.read` authority. With `httpBasic()`, unauthenticated requests to protected APIs typically receive `401 Unauthorized`. Authenticated users who lack the required permission receive `403 Forbidden`.

### 4.2. Testing Unauthenticated Users, Regular Users, and Administrators

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class DemoSecurityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void regularUserCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report")
                .with(user("linh").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report")
                .with(user("mai").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("ready"));
    }

    @Test
    void postWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/api/transfers")
                .with(user("linh").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void postWithCsrfIsAllowed() throws Exception {
        mvc.perform(post("/api/transfers")
                .with(user("linh").roles("USER"))
                .with(csrf()))
            .andExpect(status().isOk());
    }

    @Test
    void bearerPrincipalWithRequiredScopeCanReadReport()
            throws Exception {
        mvc.perform(get("/api/reports/daily")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.report").value("daily"));
    }
}
~~~

In this pattern:

1. `@SpringBootTest` initializes the application context; `@AutoConfigureMockMvc` provides a `MockMvc` integrated with the application's filters. When building `MockMvc` manually with a builder, you need to attach the appropriate security configuration, typically via `.apply(springSecurity())`.
2. `user("linh").roles("USER")` sets a mock identity only for the **current request**. `roles("USER")` creates the `ROLE_USER` authority; `hasRole("ADMIN")` checks for `ROLE_ADMIN`.
3. `csrf()` generates a valid test token to pass CSRF verification. The test pair with and without the token clearly reveals why a `POST` request returns `403`.
4. `jwt()` builds mock JWT authentication details to test access permissions. The final test checks `SCOPE_reports.read`; it does **not** verify the JWT signature or `JwtDecoder` behavior.

Do not use `.with(user(...))` or `@WithMockUser` to conclude that password verification works. To test the actual HTTP Basic path, you can send `.with(httpBasic("linh", "password"))` and configure a `UserDetailsService`/password in the test environment.

### 4.3. Using @WithMockUser for Cases Without Per-Request Customization

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AnnotatedSecurityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void adminCanReadReport() throws Exception {
        mvc.perform(get("/api/admin/report"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void regularUserIsDenied() throws Exception {
        mvc.perform(get("/api/admin/report"))
            .andExpect(status().isForbidden());
    }
}
~~~

`@WithMockUser` is set up by Spring Security Test before running the test method and cleaned up according to the test lifecycle, keeping test cases independent. Without arguments, the annotation defaults to creating a user `user` with the `USER` role.

To test permissions by exact authority name, use `@WithMockUser(authorities = "SCOPE_reports.read")`. When you need a custom principal or data backed by a database, consider `@WithUserDetails` or a custom annotation built with `@WithSecurityContext`.

## 5. Testing CSRF: Why Can an Authenticated User Still Get 403?

**Cross-Site Request Forgery (CSRF)** occurs when an authenticated user's browser is tricked into sending a state-changing request to the application. When an application uses an authentication mechanism that is automatically attached to requests, such as a session cookie, Spring Security can require a CSRF token for state-changing HTTP methods.

With the default configuration in the Servlet example:

- `GET /api/me` is a read method and normally does not require a CSRF token.
- `POST /api/transfers` requires a CSRF token; even though `linh` is authenticated, omitting the token can result in `403`.
- `.with(csrf())` supplies a valid token for the test request; `.with(csrf().useInvalidToken())` lets you test the invalid-token case.

If the real application is configured to ignore or disable CSRF for stateless APIs under an appropriate threat model, your tests must reflect that configuration. You should not write tests that always expect `403` for every `POST` and assume that represents proper protection.

**Note on status codes:** `401` typically indicates missing valid authentication; `403` typically indicates insufficient authorization or rejection by a mechanism such as CSRF. However, the exact status code depends on the entry point and configuration: a form-login application may return `302 Redirect` to the login page instead of `401`.

## 6. Testing Authorization at the Method Layer

URL-based rules do not cover all security requirements. Some applications need authorization checks whenever a service is called from a REST controller, background job, or other component. For example:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ReportService {

    @PreAuthorize("hasRole('ADMIN')")
    public String exportSensitiveReport() {
        return "private-report";
    }
}
~~~

In a Servlet application, configure `@EnableMethodSecurity` so Spring applies authorization checks through the appropriate proxy. A test calling the **Spring-managed bean** verifies this:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class ReportServiceSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(roles = "USER")
    void userCannotExportSensitiveReport() {
        assertThatThrownBy(reportService::exportSensitiveReport)
            .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

If you instantiate the service manually with `new ReportService()`, the call will not go through the proxy and `@PreAuthorize` will not be enforced; that is not a meaningful method security test. In Reactive applications, use the corresponding method security mechanism such as `@EnableReactiveMethodSecurity` and verify the authentication context on the Reactor stream.

**Object-level** authorization testing also requires concrete data: someone with `read:invoice` permission may be allowed to read their own invoice but not someone else's invoice. Checking only URL-level roles will not catch missing ownership checks.

## 7. Reactive Applications: WebTestClient and Mock Security

Spring WebFlux does not run on a Servlet FilterChain. It uses WebFilters and a Reactor-based context, so testing is typically done with `WebTestClient` and utilities from `SecurityMockServerConfigurers`.

This example assumes **a separate WebFlux application** with endpoints and access rules similar to section 4. A `SecurityWebFilterChain` is required in the context; it can be configured as follows:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveDemoSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The test uses `WebTestClient` bound to the **in-process application context**, then applies Spring Security:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.*;

@SpringBootTest
class ReactiveSecurityTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousIsRejected() {
        client.get().uri("/api/admin/report")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void userIsDenied() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get().uri("/api/admin/report")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminIsAllowed() {
        client.mutateWith(mockUser("mai").roles("ADMIN"))
            .get().uri("/api/admin/report")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void csrfIsRequiredForPost() {
        client.mutateWith(mockUser("linh"))
            .post().uri("/api/transfers")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("linh"))
            .mutateWith(csrf())
            .post().uri("/api/transfers")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

In the Reactive example, `mockUser()` is how a mock identity is attached through WebFlux's testing mechanism. To test a JWT resource server application, you can use `mockJwt()` and configure the appropriate claims/authorities.

**Important limitation:** `mutateWith(mockUser(...))` and `mockJwt()` are meant for a client bound directly to the test's mock server/application context. If `WebTestClient` is calling a **real server over the network** (for example `RANDOM_PORT` or a deployed environment), the mock security state in the test process is not automatically propagated to that server. In that case, you must send actual credentials or a real bearer token over HTTP.

## 8. JWT, OAuth2, and OIDC: Which Part Is Being Mocked?

Modern applications often separate identity issuance from authorization decisions at the API. Therefore, two verification layers should be distinguished:

1. **Has the token been verified?** Signature, expiration, issuer, audience, algorithm, and related rules are handled by the verifier/decoder.
2. **Are the verified identity and authorities allowed to access the resource?** Handled by the filter chain or method security.

`spring-security-test` is especially useful for testing the second question without standing up a full Identity Provider.

| Scenario | Servlet – Test Utility | What Is Actually Tested |
| --- | --- | --- |
| API using JWT bearer token | `jwt()` | Decisions based on a mock `JwtAuthenticationToken`, claims, and authorities. |
| API using opaque bearer token | `opaqueToken()` | Authorization based on the mock principal and authorities derived from the token. |
| OAuth2 login | `oauth2Login()` | Application handling after an OAuth2 principal is already established. |
| OpenID Connect login | `oidcLogin()` | Handling based on the OIDC principal, identity claims, and authorities. |
| OAuth2 client calling another service | `oauth2Client()` | Integration logic with mock authorized client details. |

Example varying the scope to test *allow* and *deny* on `/api/reports/daily`:

~~~java
@Test
void jwtWithoutRequiredScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/reports/daily")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
}

@Test
void jwtWithRequiredScopeIsAllowed() throws Exception {
    mvc.perform(get("/api/reports/daily")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isOk());
}
~~~

These tests verify the `hasAuthority("SCOPE_reports.read")` rule. They are **not sufficient** to conclude that the application will reject forged tokens, expired tokens, or tokens with the wrong issuer. To test that part, you need integration tests that actually go through `BearerTokenAuthenticationFilter`/the JWT verifier (or the Reactive equivalent), with an intentionally configured test decoder or key source.

Do not confuse **role** and **authority**:

- `hasRole("ADMIN")` normally compares against the `ROLE_ADMIN` authority.
- `hasAuthority("SCOPE_reports.read")` compares against the exact string `SCOPE_reports.read`.
- A scope in a token does not automatically equal a role. The mapping rules from claims to `GrantedAuthority` must be tested separately if the application customizes the converter.

For OIDC, `oidcLogin()` is especially helpful when the application uses ID token/UserInfo details to render a profile or grant permissions. However, it does not simulate the full authorization code flow, callback handling, or token validation against the identity provider.

## 9. Choosing the Right Testing Scope

Not every test needs to start the entire application. Choose the level based on the risk you want to detect:

| Level | Typical Setup | What It Catches | Limitations |
| --- | --- | --- | --- |
| Business-rule unit test | Call functions with mock data and principal | Wrong ownership checks, wrong business conditions | Does not automatically test web filters or method-security proxies. |
| MVC slice test | `@WebMvcTest` + required security/filter config | HTTP rules in the loaded web slice | May miss real beans/configuration if the slice is under-configured. |
| HTTP integration test | `@SpringBootTest` + `@AutoConfigureMockMvc` | Filter chain, URL authorization, CSRF, controller | Mock authentication may skip credential verification. |
| Reactive integration test | `WebTestClient` bound to context + `springSecurity()` | WebFilters and Reactive processing | Mock principal does not represent a real external bearer token. |
| Real auth / E2E testing | Send credentials/tokens over HTTP to a running app | Decoder bugs, session storage, redirect/callback, deployment config within test scope | Slower to run and requires test infrastructure. |

With `@WebMvcTest`, you must specifically check whether the real `SecurityFilterChain` configuration is present in the test context. Getting `403`/`200` from a default configuration that differs from production can lead to false conclusions about security.

For Spring MVC, if you build `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, apply `springSecurity()` to attach the security filter chain and test hooks. With standard `@AutoConfigureMockMvc` configuration, the context's filters are integrated automatically by Spring Boot.

## 10. Minimum Test Matrix for a Secured API

Before writing tests, translate the policy into a table of observable scenarios. For example, for the application in section 4:

| Caller | Request | Expected | Reason |
| --- | --- | --- | --- |
| Unauthenticated | `GET /api/me` | `401` | Requires authentication; config uses HTTP Basic. |
| `ROLE_USER` | `GET /api/admin/report` | `403` | Lacks `ROLE_ADMIN`. |
| `ROLE_ADMIN` | `GET /api/admin/report` | `200` | Has required role. |
| `ROLE_USER` | `POST /api/transfers`, no CSRF | `403` | CSRF is enabled. |
| `ROLE_USER` | `POST /api/transfers`, with CSRF | `200` | Authenticated and has a valid CSRF token. |
| Mock JWT with `SCOPE_profile.read` | `GET /api/reports/daily` | `403` | Missing required scope. |
| Mock JWT with `SCOPE_reports.read` | `GET /api/reports/daily` | `200` | Has required authority. |

Expand the matrix according to application specifics: resources owned by other users, locked accounts, expired tokens, CORS, public routes, internal routes, and every HTTP method capable of modifying data.

When a test expects `403`, make sure it is blocked by **the exact rule under test**. For example, testing authorization on a `POST` without CSRF may fail with `403` directly from `CsrfFilter`, masking a broken authorization rule. Add `csrf()` when the test target is a role or authority check on a POST endpoint, unless CSRF itself is what you are testing.

## 11. Common Pitfalls and How to Diagnose Them

**Tests pass even though a route is publicly exposed.** You may have only tested that an administrator gets `200` and forgotten that a regular user must get `403`. Every sensitive authorization rule needs at least one denial test.

**Assuming `@WithMockUser` tests real login.** The annotation directly creates an authenticated security context; passwords, session login, OAuth2 redirects, and token signatures do not go through the real authentication path. Write separate tests for the authentication path when needed.

**Mixing up `ROLE_` or `SCOPE_`.** `roles("ADMIN")` creates `ROLE_ADMIN`; `authorities("ADMIN")` only creates `ADMIN`. Specifically inspect `hasRole`/`hasAuthority` expressions and the layer that maps JWT claims to authorities.

**Unexpected 403 on POST.** Check CSRF before concluding there is an authorization bug. If the API disables CSRF under a specific configuration, check the security contract rather than mechanically adding `csrf()`.

**MockMvc or WebTestClient does not run the security chain.** Check whether Spring Security's filters/webfilters and configurers are attached to the client, especially when building the test client manually or using test slices.

**Testing method security on a manually instantiated object.** Spring must manage the bean and apply the proxy/interceptor for `@PreAuthorize` to be checked as it is in the application.

**False confidence from asserting too little.** For allowed cases, also verify expected response content or side effects; for denied cases, when appropriate, verify that data was not modified and sensitive information did not leak in the response.

When diagnosing MVC failures, you can use `.andDo(print())` on the MockMvc request to inspect the test request/response, while also checking the running context's security configuration and the principal's actual source of authorities.

## 12. Suggested Hands-On Exercises

1. Create a small Spring MVC application with three APIs `/api/me`, `/api/admin/report`, and `/api/transfers`, using the policy in section 4.
2. First write two tests for `ROLE_USER` being denied and `ROLE_ADMIN` being allowed on `/api/admin/report`. Try removing the `hasRole("ADMIN")` rule to observe the denial test fail.
3. Add two tests for `POST /api/transfers` with and without a CSRF token; explain the status code reason for each test.
4. Add an endpoint requiring `SCOPE_reports.read` and two mock JWT tests with different authorities.
5. Move one policy to `@PreAuthorize` on a service and test it through a Spring bean.
6. If you are learning WebFlux, build an equivalent Reactive application and retest the regular-user/admin scenarios using `WebTestClient`.
7. Add one test outside mock security to prove the real authentication path (for example: wrong password is rejected, or a JWT with an invalid signature/issuer is rejected).

**Completion criteria:** tests clearly describe the policy, cover both allowed and denied cases, pass through the security layer under verification, and fail when you intentionally weaken a protection rule.

## 13. Key Takeaways

Spring Security Test bridges the gap between **testing business logic** and **verifying security policies during request processing**. For Servlet, use `MockMvc` with request and security context utilities. For Reactive, use `WebTestClient` with WebFlux-compatible mock security utilities. These tools are strong for testing roles, authorities, CSRF, URL access control, and method security; actual credential/token verification still requires additional testing at an appropriate integration scope.

A good security test must simultaneously answer: **who is allowed in, who must be blocked, which mechanism makes the decision, and does the test actually pass through that mechanism?**
