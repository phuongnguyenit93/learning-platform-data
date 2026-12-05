# Parameterized Tests for Role, Endpoint, and HTTP Method Matrices

In the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and real HTTP protection using `spring-security-test` on **Servlet** and **Reactive**. Techniques such as `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC let us simulate allowed or denied requests. As the number of endpoints, roles, and HTTP methods grows, writing a separate test method for every combination often leads to code duplication, missing negative cases, and difficulty tracking policy changes.

**JUnit 5 Parameterized Tests** let you express a policy as a **test case table**: each row is a `(role/principal, endpoint, HTTP method, expected status)` tuple, while request construction and assertions are reused. The decisive factor is not running as many rows as possible, but that **each expectation must be determined independently of the authorization code under test**, and the matrix must separate authentication failures, insufficient authority failures, CSRF, and non-existent endpoints.

This lesson builds a complete example running through a real Servlet `SecurityFilterChain` using `MockMvc` and `httpBasic(...)`, then extends to `WebTestClient`/WebFlux, simulated JWT/OAuth2, and how to organize the test suite in CI. The cases will cover `GET`, `POST`, `PUT`, `DELETE`; anonymous, VIEWER, EDITOR, ADMIN; and statuses `200`, `201`, `204`, `401`, `403`.

## 1. Why do we need a three-dimensional matrix?

A reporting API can apply policies not only by **path**, but also by **HTTP method**. `GET /api/reports/42` and `DELETE /api/reports/42` target the same resource yet require different permissions.

```mermaid
flowchart LR
    A["Persona: anonymous / viewer / editor / admin"] --> D["Test case"]
    B["Endpoint: public / reports / report by id"] --> D
    C["Method: GET / POST / PUT / DELETE"] --> D
    D --> E["HTTP authentication"]
    E --> F["SecurityFilterChain"]
    F --> G["Controller"]
    F --> H["401 / 403"]
    G --> I["200 / 201 / 204"]
```

If each method is configured with different security rules, we need to know:

1. Are **anonymous** callers blocked from protected routes?
2. Do **authenticated callers lacking permission** receive `403` instead of reaching the controller?
3. Do callers with **sufficient permission** reach the right handler and receive the contract's success status?
4. For `POST`, `PUT`, and `DELETE`, is CSRF blocking early and masking authorization failures?
5. Is the test using the **real filter chain**, or merely attaching a fake principal to bypass the authentication mechanism?

JUnit 5 `@ParameterizedTest` runs the same test method multiple times with data from `@MethodSource`, `@CsvSource`, `@EnumSource`, or other sources. In this lesson `@MethodSource` is especially suitable because it can pass the `HttpMethod` enum, persona, and status with strong typing.

## 2. Put the expected policy into a table before writing tests

The illustrative application has the following policy:

- `GET /api/public/ping`: public.
- `GET /api/reports/{id}`: readable by VIEWER, EDITOR, and ADMIN.
- `POST /api/reports` and `PUT /api/reports/{id}`: mutable only by EDITOR or ADMIN.
- `DELETE /api/reports/{id}`: deletable only by ADMIN.
- Requests to `/api/**` not matching the above rules are rejected by `denyAll`.

The **independent expectation** matrix:

| HTTP method | Endpoint | Anonymous | VIEWER | EDITOR | ADMIN |
| --- | --- | ---: | ---: | ---: | ---: |
| `GET` | `/api/public/ping` | 200 | 200 | 200 | 200 |
| `GET` | `/api/reports/42` | 401 | 200 | 200 | 200 |
| `POST` | `/api/reports` | 401 | 403 | 201 | 201 |
| `PUT` | `/api/reports/42` | 401 | 403 | 200 | 200 |
| `DELETE` | `/api/reports/42` | 401 | 403 | 403 | 204 |

With a configuration using **HTTP Basic** and form login disabled in this example, protected routes without authentication return `401 Unauthorized`. Authenticated users without the required role return `403 Forbidden`. The public path is allowed and returns `200 OK`. Success statuses `201 Created` or `204 No Content` come from the controller contract, not automatically from the security filter.

**Important precondition:** every `POST`/`PUT`/`DELETE` test used to verify roles is given a valid test CSRF token. When Spring Security has CSRF enabled, a request missing a token can return `403` **before** reaching the authentication/authorization rules. Therefore, without `csrf()`, the "anonymous → 401" row for a POST request could fail for a reason unrelated to roles.

## 3. Choosing the test level: mock identity or real authentication?

Both styles are valuable, yet prove different things:

```java
// Simulate an existing Authentication: suitable for policy tests.
mockMvc.perform(get("/api/reports/42")
        .with(user("viewer").roles("VIEWER")))
    .andExpect(status().isOk());

// Send real credentials through the HTTP Basic filter to verify wiring.
mockMvc.perform(get("/api/reports/42")
        .with(httpBasic("viewer", "pw")))
    .andExpect(status().isOk());
```

This snippet requires static imports `SecurityMockMvcRequestPostProcessors.user`, `httpBasic`, `MockMvcRequestBuilders.get`, and `MockMvcResultMatchers.status`. With `httpBasic(...)`, `MockMvc` builds a Basic header; the test's `BasicAuthenticationFilter` and `UserDetailsService` process the credentials. With `user(...)` or `@WithMockUser`, the test pre-populates authentication and does not verify a real password.

For the **small integration matrix** in this lesson, use `httpBasic(...)` to prove the entire path from credentials to authorization. For hundreds of role/claim combinations in a complex policy, using `mockUser`/`jwt()` in unit or slice tests is more cost-effective. You do not need to run every token combination over real HTTP once the converter/validator already has proper tests; however, keep a few representative cases at the real authentication trust boundary.

## 4. Complete example: policy and controller in a Spring Boot test context

The Java 17+ example below uses Spring Boot 3.x/Spring Security 6.x, JUnit Jupiter, and `spring-security-test`, requiring no database or external services. To keep the document self-contained, the configuration, controller, and parameterized cases live inside **one test class**. In a real application, tests should import the corresponding **production configuration** rather than defining a test policy that differs from production.

Required Gradle Groovy dependencies (versions managed by the project's Spring Boot BOM):

```gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.boot:spring-boot-starter-security"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
}
```

### 4.1. Spring Security configuration and endpoints

The following block defines the **top** of `AccessMatrixTest.java`. The `@ParameterizedTest` methods in sections 5–7 live inside the **same class**.

```java
package example.securitytesting;

import java.util.Locale;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Tag("security-matrix")
@SpringBootTest(classes = AccessMatrixTest.TestApplication.class)
@AutoConfigureMockMvc
class AccessMatrixTest {

    @Autowired
    MockMvc mvc;

    enum Persona {
        ANONYMOUS, VIEWER, EDITOR, ADMIN;

        String username() {
            return name().toLowerCase(Locale.ROOT);
        }
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({AccessPolicy.class, ApiController.class})
    static class TestApplication {}

    @Configuration
    @EnableWebSecurity
    static class AccessPolicy {

        @Bean
        SecurityFilterChain securityFilterChain(
                HttpSecurity http) throws Exception {
            return http
                    .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.GET, "/api/public/ping")
                            .permitAll()
                        .requestMatchers(
                                HttpMethod.GET, "/api/reports/*")
                            .hasAnyRole("VIEWER", "EDITOR", "ADMIN")
                        .requestMatchers(
                                HttpMethod.POST, "/api/reports")
                            .hasAnyRole("EDITOR", "ADMIN")
                        .requestMatchers(
                                HttpMethod.PUT, "/api/reports/*")
                            .hasAnyRole("EDITOR", "ADMIN")
                        .requestMatchers(
                                HttpMethod.DELETE, "/api/reports/*")
                            .hasRole("ADMIN")
                        .anyRequest().denyAll())
                    .httpBasic(Customizer.withDefaults())
                    .formLogin(AbstractHttpConfigurer::disable)
                    .build();
        }

        @Bean
        UserDetailsService users() {
            return new InMemoryUserDetailsManager(
                User.withUsername("viewer")
                    .password("{noop}pw").roles("VIEWER").build(),
                User.withUsername("editor")
                    .password("{noop}pw").roles("EDITOR").build(),
                User.withUsername("admin")
                    .password("{noop}pw").roles("ADMIN").build());
        }
    }

    @RestController
    static class ApiController {

        public record ReportInput(String title) {}
        public record ReportView(long id, String title) {}

        @GetMapping("/api/public/ping")
        String ping() {
            return "pong";
        }

        @GetMapping("/api/reports/{id}")
        ReportView get(@PathVariable("id") long id) {
            return new ReportView(id, "draft");
        }

        @PostMapping("/api/reports")
        ResponseEntity<ReportView> create(
                @RequestBody ReportInput input) {
            return ResponseEntity.status(HttpStatus.CREATED)
                    .body(new ReportView(42L, input.title()));
        }

        @PutMapping("/api/reports/{id}")
        ReportView update(
                @PathVariable("id") long id,
                @RequestBody ReportInput input) {
            return new ReportView(id, input.title());
        }

        @DeleteMapping("/api/reports/{id}")
        ResponseEntity<Void> delete(@PathVariable("id") long id) {
            return ResponseEntity.noContent().build();
        }
    }

    // @MethodSource and @ParameterizedTest methods from sections 5–7.
}
```

The example places `@EnableWebSecurity` in the test context and leaves CSRF enabled by default. The three users each have only **their own role**; it does not assume ADMIN automatically inherits `ROLE_EDITOR` or `ROLE_VIEWER`. Instead, the policy explicitly states `hasAnyRole("VIEWER", "EDITOR", "ADMIN")` to allow ADMIN to read reports.

The illustrative endpoints do not write to a database. Consequently, the tests in this lesson only prove **HTTP method mapping, authentication, roles, and CSRF**; to prove that a `403` request writes no data, keep a real repository and assert side effects in another integration test.

## 5. `@MethodSource`: a 20-row matrix with explicit expectations

The following section is added **inside** `AccessMatrixTest` from section 4. Each `Arguments.of(...)` is **an independent row** corresponding to the table in section 2.

```java
static Stream<Arguments> accessCases() {
    return Stream.of(
        // Public endpoint: no credentials needed.
        Arguments.of("public-anon", HttpMethod.GET,
                "/api/public/ping", Persona.ANONYMOUS, 200),
        Arguments.of("public-viewer", HttpMethod.GET,
                "/api/public/ping", Persona.VIEWER, 200),
        Arguments.of("public-editor", HttpMethod.GET,
                "/api/public/ping", Persona.EDITOR, 200),
        Arguments.of("public-admin", HttpMethod.GET,
                "/api/public/ping", Persona.ADMIN, 200),

        // GET /api/reports/42
        Arguments.of("read-anon", HttpMethod.GET,
                "/api/reports/42", Persona.ANONYMOUS, 401),
        Arguments.of("read-viewer", HttpMethod.GET,
                "/api/reports/42", Persona.VIEWER, 200),
        Arguments.of("read-editor", HttpMethod.GET,
                "/api/reports/42", Persona.EDITOR, 200),
        Arguments.of("read-admin", HttpMethod.GET,
                "/api/reports/42", Persona.ADMIN, 200),

        // POST /api/reports
        Arguments.of("create-anon", HttpMethod.POST,
                "/api/reports", Persona.ANONYMOUS, 401),
        Arguments.of("create-viewer", HttpMethod.POST,
                "/api/reports", Persona.VIEWER, 403),
        Arguments.of("create-editor", HttpMethod.POST,
                "/api/reports", Persona.EDITOR, 201),
        Arguments.of("create-admin", HttpMethod.POST,
                "/api/reports", Persona.ADMIN, 201),

        // PUT /api/reports/42
        Arguments.of("update-anon", HttpMethod.PUT,
                "/api/reports/42", Persona.ANONYMOUS, 401),
        Arguments.of("update-viewer", HttpMethod.PUT,
                "/api/reports/42", Persona.VIEWER, 403),
        Arguments.of("update-editor", HttpMethod.PUT,
                "/api/reports/42", Persona.EDITOR, 200),
        Arguments.of("update-admin", HttpMethod.PUT,
                "/api/reports/42", Persona.ADMIN, 200),

        // DELETE /api/reports/42
        Arguments.of("delete-anon", HttpMethod.DELETE,
                "/api/reports/42", Persona.ANONYMOUS, 401),
        Arguments.of("delete-viewer", HttpMethod.DELETE,
                "/api/reports/42", Persona.VIEWER, 403),
        Arguments.of("delete-editor", HttpMethod.DELETE,
                "/api/reports/42", Persona.EDITOR, 403),
        Arguments.of("delete-admin", HttpMethod.DELETE,
                "/api/reports/42", Persona.ADMIN, 204)
    );
}

@ParameterizedTest(
    name = "{index}: {0} | {1} {2} as {3} -> HTTP {4}")
@MethodSource("accessCases")
void roleEndpointAndMethodMatrix(
        String caseId,
        HttpMethod method,
        String uri,
        Persona persona,
        int expectedStatus) throws Exception {

    MockHttpServletRequestBuilder builder = request(method, uri);

    if (persona != Persona.ANONYMOUS) {
        // Basic header is processed by the real BasicAuthenticationFilter.
        builder.with(httpBasic(persona.username(), "pw"));
    }

    if (method == HttpMethod.POST
            || method == HttpMethod.PUT
            || method == HttpMethod.DELETE) {
        // Exclude missing-CSRF failures to properly verify role rules.
        builder.with(csrf());
    }

    if (method == HttpMethod.POST || method == HttpMethod.PUT) {
        builder.contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"matrix report\"}");
    }

    mvc.perform(builder)
            .andExpect(status().is(expectedStatus));
}
```

When JUnit 5 runs `roleEndpointAndMethodMatrix(...)`, each row appears in test output with a descriptive name such as `create-viewer | POST /api/reports as VIEWER → HTTP 403`. If a rule is mistakenly changed from `hasAnyRole("EDITOR", "ADMIN")` to `permitAll()`, the anonymous/VIEWER cases detect that relaxation.

**Do not compute `expectedStatus` using the very logic under test.** For instance, do not copy an expression like `if (persona == ADMIN || method == GET)` from the policy to generate expected results. If both the policy and the expectation generator are wrong, the test still passes. The expectation table must come from a reviewed security contract, explicitly documented or approved by the business owner.

## 6. CSRF is a separate axis: do not mix it into the role matrix

In the sample Servlet configuration, CSRF is enabled by default for state-changing HTTP methods. The anonymous POST row expects `401` **when a valid CSRF token is present**; without a CSRF token, the filter can return `403` before authentication.

Write **a separate parameterized test** for write requests **without CSRF**. The snippet below also lives inside `AccessMatrixTest`:

```java
static Stream<Arguments> writeMethodsWithoutCsrf() {
    return Stream.of(
        Arguments.of(HttpMethod.POST, "/api/reports"),
        Arguments.of(HttpMethod.PUT, "/api/reports/42"),
        Arguments.of(HttpMethod.DELETE, "/api/reports/42")
    );
}

@ParameterizedTest(name = "missing CSRF: {0} {1} -> 403")
@MethodSource("writeMethodsWithoutCsrf")
void writeRequestWithoutCsrf_isForbidden(
        HttpMethod method, String uri) throws Exception {

    MockHttpServletRequestBuilder builder =
            request(method, uri).with(httpBasic("admin", "pw"));

    if (method == HttpMethod.POST || method == HttpMethod.PUT) {
        builder.contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"new title\"}");
    }

    mvc.perform(builder)
            .andExpect(status().isForbidden());
}
```

Since ADMIN has sufficient permissions on all three routes, `403` here reflects **missing CSRF** in the sample configuration, not a missing role. For a pure Bearer-token Resource Server, CSRF may be intentionally disabled; in that case these rows must adapt to the actual configuration. Do not enable or disable CSRF merely to "make tests pass".

For `PATCH` and extension methods, add rows if the application actually supports them and the policy defines them; there is no need to test every HTTP verb the application does not use.

## 7. Asserting status alone is not enough for critical allow cases

The status matrix is the first line of defense. However, `200` could come from the **wrong controller**, or `201` could return incorrect data. Keep a few deeper assertions for high-risk rows:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

@Test
void viewerReadsCorrectReportBody() throws Exception {
    mvc.perform(get("/api/reports/42")
            .with(httpBasic("viewer", "pw")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(42))
        .andExpect(jsonPath("$.title").value("draft"));
}

@Test
void wrongBasicPasswordIsRejected() throws Exception {
    mvc.perform(get("/api/reports/42")
            .with(httpBasic("viewer", "incorrect")))
        .andExpect(status().isUnauthorized());
}
```

In this example, the body test proves the GET route reaches the right handler; the wrong-password test proves the Basic authentication filter rejects invalid credentials. The second test adds value beyond the role matrix: all VIEWER/EDITOR/ADMIN rows in the matrix use **valid** credentials.

If an endpoint writes real data, you also need side-effect assertions: rejected requests do not increment record counts, publish events, or invoke payment services; successful requests create/update the right data. Those assertions fit better in a smaller set of **vertical integration tests** backed by a real test database.

## 8. When to use `@CsvSource`, `@EnumSource`, or `@MethodSource`?

JUnit Jupiter provides multiple parameter sources:

| Source | Best suited when | Common limitations |
| --- | --- | --- |
| `@CsvSource` | Small string/number values, easy to read as a table | URIs with commas or empty values need quoting/escaping; hard to pass complex objects |
| `@EnumSource` | Running the same check over enum values, e.g., HTTP methods | Insufficient on its own for a heterogeneous persona × endpoint × status matrix |
| **`@MethodSource`** | Passing `HttpMethod`, persona enums, expected statuses, and other fixtures | Requires clear source naming and keeping data free of mutable state |
| `@CsvFileSource` | Large matrices managed as test data | Fixture lives in a separate file; requires versioning/path care |
| `@TestFactory` dynamic tests | Generating a dynamic test tree across groups | Must manage lifecycle and reporting manually; not always a replacement for simple parameterized tests |

Short example with `@CsvSource` when a policy only checks roles:

```java
@ParameterizedTest(name = "role={0}, expected={1}")
@CsvSource({
    "VIEWER, 200",
    "EDITOR, 200",
    "ADMIN, 200"
})
void readersCanGetReport(String role, int expected) throws Exception {
    mvc.perform(get("/api/reports/42")
            .with(user("someone").roles(role)))
        .andExpect(status().is(expected));
}
```

This example additionally requires importing `CsvSource`, `SecurityMockMvcRequestPostProcessors.user`, and `MockMvcRequestBuilders.get`. It creates simulated authentication to check roles; it does not run HTTP Basic password verification. Use it for unit/slice tests or when real authentication integration cases exist elsewhere.

`@EnumSource` works well if you define a **business operation enum** where each constant pairs an HTTP method and valid URI. **Note:** `org.springframework.http.HttpMethod` in Spring Framework 6 is not a Java `enum`, so you cannot pass `HttpMethod.class` directly to `@EnumSource`.

```java
enum WriteOperation {
    CREATE(HttpMethod.POST, "/api/reports"),
    UPDATE(HttpMethod.PUT, "/api/reports/42"),
    REMOVE(HttpMethod.DELETE, "/api/reports/42");

    final HttpMethod method;
    final String uri;

    WriteOperation(HttpMethod method, String uri) {
        this.method = method;
        this.uri = uri;
    }
}

@ParameterizedTest(name = "missing CSRF for operation {0}")
@EnumSource(WriteOperation.class)
void writeOperationsRequireCsrf(WriteOperation operation)
        throws Exception {
    MockHttpServletRequestBuilder builder =
            request(operation.method, operation.uri)
                .with(httpBasic("admin", "pw"));

    if (operation.method == HttpMethod.POST
            || operation.method == HttpMethod.PUT) {
        builder.contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"new title\"}");
    }

    mvc.perform(builder).andExpect(status().isForbidden());
}
```

This snippet needs `org.junit.jupiter.params.provider.EnumSource` imported and placed in the test class from section 4. It is an **alternative** to `writeRequestWithoutCsrf_isForbidden` from section 6; there is no need to run both duplicates in one suite. When values depend on one another (specific method paired with specific URI and status), `@MethodSource` remains the more flexible choice.

## 9. The "Cartesian product of everything" trap and prioritizing representative cases

Suppose there are 12 roles, 40 endpoints, 6 HTTP methods, 4 credential types, and 3 CSRF states. The full product is huge, while most endpoints do not support all methods or share identical rules.

Instead of generating everything, partition by risk:

1. **Core HTTP policy:** each endpoint group × supported methods × representative personas (anonymous, insufficient role, sufficient role).
2. **Authentication path:** a handful of valid-credential, wrong/missing-credential, and expired-token cases at the auth boundary.
3. **CSRF:** each state-changing request group where CSRF is enabled; separated from the role matrix.
4. **Data-level authorization:** valid and invalid tenant/owner cases, asserting no side effects.
5. **Exceptions:** 401/403/404/5xx exception handlers, rate limits, or validation where part of the contract.

If VIEWER and a `READ_ONLY_AUDITOR` role have identical permissions on every route under consideration, a smoke matrix can pick one representative persona; detailed role mappings are verified in converter/authorization manager unit tests. Still, include at least one case that detects **unintended privilege escalation**: e.g., VIEWER must not DELETE.

Name each case after the decision being protected, not just a sequence number. A name like `delete-editor-403` is easier to look up in CI logs than `case-17`.

## 10. Testing WebFlux with `WebTestClient` using the same data model

In a Reactive application, `SecurityWebFilterChain` replaces Servlet's `SecurityFilterChain`. You can still use `@ParameterizedTest`/`@MethodSource`; what differs is how requests are constructed and principals are simulated.

The following example assumes `baseClient` is bound to a WebFlux `ApplicationContext` with `.apply(SecurityMockServerConfigurers.springSecurity())`, exposing matching endpoints and policy:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;
import java.util.Map;
import java.util.stream.Stream;

// @Autowired / @BeforeEach: baseClient configured with WebFlux security.
WebTestClient baseClient;

static Stream<Arguments> reactiveCases() {
    return Stream.of(
        Arguments.of(HttpMethod.GET, "/api/reports/42",
                "anonymous", 401),
        Arguments.of(HttpMethod.GET, "/api/reports/42",
                "viewer", 200),
        Arguments.of(HttpMethod.POST, "/api/reports",
                "viewer", 403),
        Arguments.of(HttpMethod.POST, "/api/reports",
                "editor", 201)
    );
}

@ParameterizedTest(name = "{index}: {0} {1} as {2} -> {3}")
@MethodSource("reactiveCases")
void reactiveAccessMatrix(
        HttpMethod method, String uri, String persona, int expected) {
    WebTestClient candidate = baseClient;

    if (!"anonymous".equals(persona)) {
        candidate = candidate.mutateWith(
                mockUser(persona).roles(persona.toUpperCase(
                        java.util.Locale.ROOT)));
    }

    if (method == HttpMethod.POST || method == HttpMethod.PUT
            || method == HttpMethod.DELETE) {
        candidate = candidate.mutateWith(csrf());
    }

    WebTestClient.ResponseSpec response;
    if (method == HttpMethod.POST || method == HttpMethod.PUT) {
        response = candidate.method(method)
                .uri(uri)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("title", "draft"))
                .exchange();
    } else {
        response = candidate.method(method)
                .uri(uri)
                .exchange();
    }

    response.expectStatus().isEqualTo(expected);
}
```

This snippet belongs in **a WebFlux test class** (do not paste it verbatim into Servlet `AccessMatrixTest`). `baseClient` must be initialized before tests; `mockUser(...)` and `csrf()` are WebFlux configurers, not the Servlet variants. If the Reactive application disables CSRF by policy, rows must be adjusted accordingly.

`mockUser()` simulates `Authentication` in the Reactive security context and does not verify passwords. To verify real HTTP Basic/Bearer authentication in WebFlux, send headers to `WebTestClient` and configure an appropriate test `ReactiveAuthenticationManager`/`ReactiveJwtDecoder`. `401/403` outcomes also depend on the actual WebFlux authentication entry point and login configuration.

## 11. Matrices for JWT/OAuth2/OIDC: separating claim mapping from HTTP policy

With an OAuth2 Resource Server, the API might check `SCOPE_reports.read` instead of `ROLE_VIEWER`. Do not copy the role table from section 2 to JWT without adjusting the criteria:

| Persona/token | HTTP method | Simulated authority | Expectation for policy requiring `SCOPE_reports.read` |
| --- | --- | --- | --- |
| No Bearer token | GET | None | `401` if authentication required |
| Valid JWT with only `SCOPE_profile.read` | GET | Missing reports.read | `403` |
| JWT with `SCOPE_reports.read` | GET | Sufficient scope | `200` |
| JWT with scope but different tenant | GET | Sufficient scope, wrong tenant claim | `403` or `404` per business contract |
| JWT with invalid signature/expired | GET | Cannot authenticate | `401` via real decoder |

Example testing authorization with a simulated JWT:

```java
mockMvc.perform(get("/api/reports/42")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This snippet is **only valid when** the test context uses `hasAuthority("SCOPE_reports.read")` and has a handler for that URI. In `AccessPolicy` from section 4, the rule requires `ROLE_VIEWER/EDITOR/ADMIN`, so the snippet above is not compatible as-is. Required imports are `SecurityMockMvcRequestPostProcessors.jwt` and `SimpleGrantedAuthority`.

`jwt()`, `opaqueToken()`, and `mockOidcLogin()` simulate identity/authorities for policy tests; they do not prove JWT signatures, token introspection, or real OIDC login. Keep a small set of real Bearer token tests with a decoder/introspector or fake IdP at the appropriate trust boundary rather than turning every row in the policy matrix into a protocol test.

## 12. Organizing the suite and CI: fast execution, easy diagnostics

A parameterized test suite useful for CI needs:

- **Stable case names:** each row has a name showing method, endpoint, persona, and expected HTTP status.
- **Independent fixtures:** no mutable static lists/counters driving expectations; no leaked sessions/cookies, permission caches, or database state between rows.
- **One clear contract:** the status matrix verifies HTTP authorization; dedicated tests verify bodies, side effects, tenant data, and real tokens at risky boundaries.
- **Easy failure lookup:** CI reports the exact failing row, e.g., `delete-editor`, rather than just `accessMatrix`.
- **No hidden flakiness:** never auto-retry to turn a run green while ignoring lost context, race conditions, shared databases, or unstable fixtures.

### Gradle and tags

The JUnit 5 `@Tag("security-matrix")` placed on the sample class lets CI select test groups by purpose. A project can configure Gradle as follows:

```gradle
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    testLogging {
        events "failed"
        exceptionFormat "full"
    }
}

tasks.register("securityMatrixTest", Test) {
    group = "verification"
    description = "Run Spring Security HTTP access matrix tests"
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags "security-matrix"
    }
}
```

Running in a Gradle project with the wrapper:

```bash
# All default tests (if the test task does not exclude tags):
./gradlew test

# Run a specific representative test class:
./gradlew test --tests "example.securitytesting.AccessMatrixTest"

# Run all tests tagged security-matrix via the dedicated task:
./gradlew securityMatrixTest
```

On Windows, use `gradlew.bat` instead. This configuration snippet is an **example**; check your project's build conventions, test task names, and source set layout before applying it. The `--tests` flag filters classes/methods at the Gradle level; JUnit tags are handled by `useJUnitPlatform`.

### CI example

In a CI pipeline, run fast unit/parameterized security tests before heavy integration suites. GitHub Actions illustration:

```yaml
name: Security test suite

on: [push, pull_request]

jobs:
  security-matrix:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: gradle
      - name: Allow Gradle wrapper execution
        run: chmod +x ./gradlew
      - name: Verify HTTP security matrix
        run: ./gradlew --no-daemon securityMatrixTest
```

This is a pipeline example, not a file already created in the project. If the project uses Java 17 or another release, adjust `java-version` accordingly. Do not store real passwords, JWT private keys, OAuth2 client secrets, or tokens in test sources/CI logs; use mock fixtures, test keys, and CI secret stores when genuinely needed.

## 13. Why do matrix tests commonly fail?

| Symptom | Likely cause | Investigation path |
| --- | --- | --- |
| Anonymous POST expects 401 but gets 403 | `CsrfFilter` blocks due to missing token | Use `csrf()` in the role matrix; test CSRF separately |
| VIEWER gets 200 when DELETE should be 403 | Request matcher too broad or rule order wrong | Check method-specific matchers and `anyRequest` |
| EDITOR gets 403 on POST despite having role | Missing CSRF or authority lacks `ROLE_` prefix | Check security debug/test setup, try valid CSRF |
| Anonymous GET returns 302 instead of 401 | Form login entry point is active | Verify app contract, configure Basic/Bearer or login |
| Every row returns 200 | Security filter chain not applied or controller test bypasses filters | Check `@AutoConfigureMockMvc`, `springSecurity()`, and test context |
| Valid `httpBasic` rows all return 401 | UserDetailsService/password encoder/client filter misconfigured | Check test users, passwords, and authentication mechanism |
| A row returns 404 | URI or controller mapping mismatch | Check `@PathVariable` and actual HTTP method |
| `@MethodSource` test does not run | Wrong source name, non-static method, or missing JUnit Params dependency | Verify signature and runtime test engine |
| Test is flaky in CI but passes alone | Session, DB, static cache, or context shared across rows | Isolate fixtures, avoid mutating shared clients |
| Mock JWT test passes but real Bearer returns 401 | Decoder, issuer, audience, signature, or clock validation | Separate token validation tests from authorization tests |

**Special observation:** Do not edit the expected status in the table just to match the current output. You must determine whether the differing output stems from an **intentional contract change**, setup (CSRF/login), or a genuine security bug. When a policy changes, update the table based on the approved requirement first, then update the code and re-verify.

## 14. Maintaining the matrix as policies evolve

A maintainable test table follows these principles:

1. **Change policy and expected table in the same review:** reviewers can immediately see which role gained or lost access.
2. **Avoid copying endpoint names into meaningless constants:** group paths sharing the same policy, while keeping at least one representative test per important matcher.
3. **Name roles clearly and do not infer hierarchy:** ADMIN does not automatically hold `ROLE_VIEWER` unless role hierarchy is configured or the rule allows it.
4. **Separate response status from side effects and body:** the matrix verifies authorization; a few focused integration tests verify data integrity.
5. **Optimize CI by boundary:** fast unit/parameterized tests run frequently; DB/real token/fake IdP tests run at the appropriate tier.
6. **Do not use `@DirtiesContext` per row just because there are many parameters:** context caching keeps tests fast, while request/DB state should be isolated where owned.

When adding `PATCH /api/reports/42`, good practice is: define the `PATCH` rule, add expectations to the table across representative personas, add `@MethodSource` rows, add a CSRF case if that method is CSRF-protected, and verify in CI. Do not add only the happy path "editor PATCH succeeds" while forgetting "viewer PATCH is denied".

## 15. Checklist before adding the matrix to CI

- The matrix explicitly lists **persona × endpoint × HTTP method**, with expected HTTP statuses **independent** of the implementation.
- Anonymous, authenticated insufficient-authority, and authenticated sufficient-authority cases are covered for each critical policy group.
- `MockMvc` or `WebTestClient` attaches the real security filter chain matching the Servlet/Reactive stack.
- Tests use `httpBasic(...)`/Bearer headers when verifying the auth mechanism; `@WithMockUser`/`mockUser()`/`jwt()` when only simulating authentication.
- `POST`/`PUT`/`DELETE` requests in the role matrix include valid CSRF when CSRF is enabled; separate tests cover missing CSRF.
- `401`, `403`, `200`, `201`, and `204` assertions reflect the application's entry point and contract; no guessing statuses.
- A few representative cases also assert response bodies, wrong credentials, and zero side effects for unauthorized requests.
- `@MethodSource` declares rows clearly with readable CI display names, without computing expectations using the policy logic under test.
- State between rows is independent; no accidental sharing of sessions, mutable caches, test data, or default principals.
- The suite has appropriate tags/tasks to run quickly in pull requests and separate heavy integration tests.
- For JWT/OAuth2/OIDC, simulated-identity tests are not confused with real signature, introspection, or login protocol tests.
- Whenever roles/endpoints/methods change, the permission table and negative cases are updated in the same review.

**Conclusion:** Parameterized tests turn HTTP access rules into a verifiable contract: **who** may call **which endpoint**, with **which HTTP method**, and receive **what status**. A 20-row table alongside dedicated CSRF cases is enough for a small example to catch common matcher, role, or authentication/authorization configuration mistakes. Combining them with a few integration tests checking side effects and real token/IdP tests at key boundaries produces a Spring Security test suite that is readable, fast, stable, and valuable in CI.
