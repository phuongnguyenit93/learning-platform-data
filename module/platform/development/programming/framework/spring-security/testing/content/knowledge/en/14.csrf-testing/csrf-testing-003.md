# csrf as a RequestPostProcessor for MockMvc

When testing HTTP in a **Spring Security Servlet** application with `MockMvc`, we often need to send a `POST`, `PUT`, `PATCH`, or `DELETE` request through the CSRF mechanism. Manually creating token strings, setting header names, and preparing sessions for every test is both verbose and error-prone. The **`spring-security-test`** library provides `SecurityMockMvcRequestPostProcessors.csrf()`, a **`RequestPostProcessor`** used with `MockMvc` to add a CSRF token to test requests.

The goal of this lesson is to understand what `csrf()` does when calling `.with(csrf())`, how to use valid and invalid tokens, how to send them via parameter or header, and the conditions required for test assertions to reflect the **actual HTTP protection configuration**. `csrf()` handles the CSRF token; tools like `@WithMockUser`, `user()`, `jwt()`, or `oauth2Login()` handle simulating identity and authentication.

## 1. Where does `csrf()` fit in the MockMvc flow?

Static import declaration:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
```

Usage with a request builder:

```java
mockMvc.perform(post("/demo/notes").with(csrf()))
    .andExpect(status().isNoContent());
```

Here:

- `post("/demo/notes")` constructs a `POST` request in `MockMvc`.
- `csrf()` creates an object implementing the **`org.springframework.test.web.servlet.request.RequestPostProcessor`** interface.
- `.with(...)` instructs the request builder to apply the post-processor before passing the request into the filter chain and Spring MVC.
- The post-processor prepares the CSRF token for the request so Spring Security's CSRF check can accept a valid token when the request is processed.
- `.andExpect(...)` verifies the result of the **entire request** after going through filters, authorization, and the controller. `csrf()` itself does not produce HTTP `204`.

`csrf()` is **not** a filter, annotation, or toggle for enabling/disabling CSRF in application configuration. It is a tool for building **test requests**. The prerequisite is that the request actually passes through the Spring Security filter chain, and that chain requires a CSRF token.

```mermaid
flowchart TD
    A[MockMvc request builder] --> B[Apply .with csrf]
    B --> C[Request with CSRF token]
    C --> D[Spring Security FilterChain]
    D --> E{CSRF required and token valid?}
    E -- Yes --> F[Authentication, authorization, and controller]
    E -- No --> G[Rejected per CSRF policy]
    F --> H[MockMvc assertions]
    G --> H
```

For endpoints that do not require a CSRF token (such as `GET` under the default matcher or an exempted endpoint), calling `csrf()` does not prove the endpoint is actually protected. You must cross-check with `SecurityFilterChain` or the matchers used by the application.

## 2. Setting up an environment with Spring Security Test

`csrf()` belongs to the `spring-security-test` test dependency:

```groovy
// Gradle
dependencies {
    testImplementation 'org.springframework.security:spring-security-test'
}
```

```xml
<!-- Maven -->
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

In a Spring Boot project, `@SpringBootTest` combined with `@AutoConfigureMockMvc` is a common way to wire application configuration and security filters into the test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class NotesSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
```

If building `MockMvc` manually from `WebApplicationContext`, you must integrate Spring Security:

```java
@Autowired
WebApplicationContext context;

MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

The second example requires the static import:

```java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;
```

Conversely, `MockMvcBuilders.standaloneSetup(controller)` without attaching security filters and corresponding configuration runs only the MVC layer, leaving "CSRF testing" without the actual subject under test. Similarly, when using `@AutoConfigureMockMvc(addFilters = false)`, requests bypass auto-registered filters.

## 3. End-to-end example: a POST endpoint requiring CSRF and the EDITOR role

Suppose a Servlet application has two endpoints:

| Request | Desired behavior | Policy |
| --- | --- | --- |
| `GET /demo/notes` | Returns list of notes | Publicly accessible, no CSRF required under the default matcher. |
| `POST /demo/notes` | Creates a note, returns `204` in the example | Requires a CSRF token and a user with role `EDITOR`. |

A simplified configuration:

```java
@Configuration
@EnableWebSecurity
class DemoSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/demo/notes").permitAll()
                .requestMatchers(HttpMethod.POST, "/demo/notes").hasRole("EDITOR")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}

@RestController
@RequestMapping("/demo/notes")
class DemoNotesController {

    @GetMapping
    String list() {
        return "notes";
    }

    @PostMapping
    ResponseEntity<Void> create() {
        return ResponseEntity.noContent().build();
    }
}
```

The code snippets omit standard `import` statements and assume the controller/configuration are loaded by the Spring Boot application in tests. In a real project, replace endpoints, roles, and statuses with actual business outcomes.

### Case 1: POST without sending a token

```java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void missingCsrfToken_isRejected() throws Exception {
    mockMvc.perform(post("/demo/notes"))
        .andExpect(status().isForbidden());
}
```

The identity is mocked via `@WithMockUser`. The request is still rejected because there is no CSRF token. With default error handling configuration, the status code is typically `403 Forbidden`. Fixing an identity with sufficient permissions prevents confusing CSRF errors with login or authorization errors.

### Case 2: POST with a valid token from `csrf()`

```java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void validCsrfToken_allowsRequestToReachController() throws Exception {
    mockMvc.perform(post("/demo/notes").with(csrf()))
        .andExpect(status().isNoContent());
}
```

`.with(csrf())` adds valid CSRF data to the test request. When the filter accepts the token and the user has the `EDITOR` role, the demo controller returns `204 No Content`. This result establishes the **control baseline** for the missing-token case.

Do not equate "having `csrf()`" with "guaranteed success." If the controller returns `400` due to invalid input or the policy requires a different role, the outcome will differ even though the CSRF check passed.

### Case 3: POST with an invalid token

```java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void invalidCsrfToken_isRejected() throws Exception {
    mockMvc.perform(post("/demo/notes")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

`useInvalidToken()` switches the post-processor into a mode that generates an **invalid** token for negative testing. This case differs from missing a token: the request contains a token field, but its value is unacceptable. It catches bugs where an application checks only for token presence rather than validity.

## 4. A complete test class with three control cases

Place all three cases in the same class to highlight that only the **CSRF token state** changes:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfRequestPostProcessorTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "editor", roles = "EDITOR")
    void postWithoutToken_returns403() throws Exception {
        mockMvc.perform(post("/demo/notes"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "editor", roles = "EDITOR")
    void postWithValidToken_returns204() throws Exception {
        mockMvc.perform(post("/demo/notes").with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(username = "editor", roles = "EDITOR")
    void postWithInvalidToken_returns403() throws Exception {
        mockMvc.perform(post("/demo/notes").with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void getWithoutToken_returns200() throws Exception {
        mockMvc.perform(get("/demo/notes"))
            .andExpect(status().isOk());
    }
}
```

`GET` in this example does not require a CSRF token and is authorized with `permitAll()`; there is no need to attach `csrf()` to "fix" an unrelated `403`. In stricter tests, also verify business outcomes and data state: the two negative cases must not create a note, whereas the valid-token case must actually create one.

## 5. `csrf()` as a request parameter vs. as a header

By default, `csrf()` adds the CSRF token as a **request parameter**:

```java
mockMvc.perform(post("/demo/notes")
        .with(csrf()))
    .andExpect(status().isNoContent());
```

When you want to test the scenario where the application reads the token from an **HTTP header**, call `asHeader()`:

```java
mockMvc.perform(post("/demo/notes")
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

The two corresponding negative variants:

```java
// Invalid token via request parameter
mockMvc.perform(post("/demo/notes")
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());

// Invalid token via HTTP header
mockMvc.perform(post("/demo/notes")
        .with(csrf().asHeader().useInvalidToken()))
    .andExpect(status().isForbidden());
```

With default Servlet CSRF configuration, the parameter name is typically `_csrf` and the header name is typically `X-CSRF-TOKEN`. If the application configures `CookieCsrfTokenRepository`, the standard convention is cookie `XSRF-TOKEN` and header `X-XSRF-TOKEN`. Actual names are determined by the token repository and application configuration; in tests, using the post-processor rather than hardcoding header names is a convenient way to verify the filter.

**Note on browser tokens:** Some Spring Security configurations represent or encode the CSRF token to mitigate BREACH attacks and handle tokens via `CsrfTokenRequestHandler`. The post-processor builds valid requests in MockMvc; it does not verify the full flow of the UI receiving the token, cookies/sessions being stored, or JavaScript reading the token from a cookie and sending it in a header. Those flows require integration tests over real HTTP/browsers.

## 6. Combining `csrf()` with authentication RequestPostProcessors

Spring Security Test provides tools serving different security layers:

| Tool | What it does in Servlet tests | Can it replace `csrf()`? |
| --- | --- | --- |
| `@WithMockUser` | Sets a mock user in the test's security context. | No. |
| `user("editor").roles("EDITOR")` | Attaches a mock user to a single MockMvc request. | No. |
| `jwt()` | Creates a JWT-style authentication for resource server tests. | No. |
| `oauth2Login()` / `oidcLogin()` | Simulates OAuth2/OIDC login to test corresponding security branches. | No. |
| `csrf()` | Adds a valid test CSRF token; has invalid-token/header variants. | Does not authenticate or authorize the user. |

When you only want to set an identity for **a single request**, you can combine `user()` and `csrf()`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(post("/demo/notes")
        .with(user("editor").roles("EDITOR"))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

The key requirement remains that the mock request must be processed through the Spring Security filter chain. Combining post-processors lets the test keep two independent pieces of information precise: **who is calling the request** and **whether the request has a CSRF token**.

For an endpoint handling JWT, a similar test might look like:

```java
// Illustrates a resource server chain that still requires CSRF.
mockMvc.perform(post("/api/notes")
        .with(jwt())
        .with(csrf()))
    .andExpect(status().isNoContent());
```

The snippet above **only illustrates how to combine them**: to run it, you need `/api/notes`, appropriate `oauth2ResourceServer` configuration, and sufficient permissions to receive `204`. Never infer solely from `jwt()` that CSRF is required or disabled. If the real API uses a Bearer token explicitly attached to a header and disables CSRF for that chain, the test will have different expectations.

### Valid token yet still returning 403: distinguishing CSRF from permissions

In the example, change the identity to the `VIEWER` role:

```java
mockMvc.perform(post("/demo/notes")
        .with(user("viewer").roles("VIEWER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

The CSRF token is valid, but the user lacks the `EDITOR` role. The `403` here is **authorization**, so you cannot use a single isolated `403` assertion to prove the CSRF filter is running. To attribute the rejection to CSRF, keep the same authorized identity constant and test both valid-token and missing/invalid-token cases.

## 7. Using `csrf()` with different HTTP methods

Under the default CSRF matcher, `GET`, `HEAD`, `TRACE`, and `OPTIONS` methods do not require a token; methods outside this group must carry a token if the request passes through a chain with CSRF enabled. That policy can change with custom matchers or exceptions.

```java
// These endpoints are examples only: matching handlers are needed in a real app.
mockMvc.perform(put("/demo/notes/42").with(csrf()));
mockMvc.perform(patch("/demo/notes/42").with(csrf()));
mockMvc.perform(delete("/demo/notes/42").with(csrf()));
```

Pay special attention to file upload/multipart operations:

```java
mockMvc.perform(multipart("/demo/attachments")
        .file("file", new byte[] {1, 2, 3})
        .with(csrf()));
```

In a real application, how multipart requests are parsed and where the CSRF token is located (parameter/header) may depend on filter ordering and multipart handling configuration. Browser multipart flows should be tested separately, especially when you want to ensure the token is validated before receiving and writing files. The snippet only shows how to attach the `RequestPostProcessor` to the builder.

## 8. When is `.with(csrf())` not enough to conclude correctness?

| Situation | Common mistake | How to handle |
| --- | --- | --- |
| Test has no security filters | `POST` request reaches controller without a token, leading to false conclusions about CSRF. | Use `@AutoConfigureMockMvc` with filters or `webAppContextSetup(...).apply(springSecurity())`. |
| Multiple `SecurityFilterChain` beans | Relying on configuration from a different chain than the one matching the tested URL. | Check `securityMatcher` and `@Order`. |
| CSRF disabled or request exempted | Adding `csrf()` and assuming the endpoint is protected. | Test the request without a token and inspect matchers, `csrf.disable()`, and `ignoringRequestMatchers(...)`. |
| `permitAll()` | Assuming no CSRF is needed because no login is required. | Verify CSRF independently from authorization. |
| Checking only `403` | Unclear whether blocked by CSRF or missing role. | Keep an authorized identity fixed and compare missing / valid / invalid token. |
| Valid token sent yet still failing | Confusing business, validation, or authorization errors with CSRF errors. | Check status, response body, permissions, input, and filter chain. |
| Custom repository/handler configuration | Manually setting `_csrf` or wrong header, mismatching how tokens are handled. | Read the token repository/request handler config and test real client flows too. |
| `@WebMvcTest` loads only part of the app | Test runs with a different filter chain than intended. | Import the relevant security config or run a full-app integration test. |

A subtle bug is fixing every `403` by adding `.with(csrf())`. This can make a test turn "green" while hiding the critical question: should that endpoint actually require a CSRF token by design? Before adding the post-processor, determine the expected CSRF policy for the corresponding method, path, and chain.

## 9. Verifying the controller is not invoked when the token is rejected

For data-modifying endpoints, the status code is only part of the evidence. Good tests also verify that the business operation **does not execute** when the token is missing or invalid. For instance, if the controller calls `noteService.create(...)`, you can use Mockito to verify the service receives zero calls to create a note when the token is missing, and exactly one call when the token is valid.

A practical verification pattern is:

1. Prepare initial data, an authorized account, and identical valid input.
2. Send `POST` without a token; assert `403` and verify data is unchanged.
3. Send `POST` with `csrf().useInvalidToken()`; assert `403` and verify data is unchanged.
4. Send `POST` with `csrf()`; assert the success status and verify data was created properly.

If the goal is to test the **full browser experience**, add an end-to-end test: fetch the token rendered/returned by the server, keep the corresponding cookie/session, send a successful request, then test missing/invalid tokens. `MockMvc` with `csrf()` isolates server-side protection but does not replace browser token issuance and transmission steps.

## 10. Distinguishing from Reactive WebTestClient

`SecurityMockMvcRequestPostProcessors.csrf()` is a **RequestPostProcessor for MockMvc/Servlet**. For **WebFlux/Reactive** applications, Spring Security Test uses a different API:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

webTestClient.mutateWith(mockUser("editor"))
    .mutateWith(csrf())
    .post().uri("/demo/notes")
    .exchange()
    .expectStatus().isNoContent();
```

This is merely the equivalent expression when the client is configured with WebFlux Spring Security and the endpoint is authorized/returns `204`. In Reactive, do not use `MockMvcRequestBuilders.post(...).with(csrf())`, and do not try to use `useInvalidToken()` from the Servlet request post-processor with `WebTestClient`. To test an invalid token over real HTTP, fetch the token from the application, preserve the cookie/session, and send a modified value according to the actual CSRF configuration.

## 11. Practice exercise

An application has these endpoints:

- `GET /library/books`: public, read-only.
- `POST /library/books`: requires role `LIBRARIAN` and CSRF.
- `DELETE /library/books/7`: requires role `LIBRARIAN` and CSRF.
- `POST /events/webhook`: configured with `permitAll()` and included in the CSRF exemption list.

Decide whether `.with(csrf())` is needed, and predict the cause if the outcome differs:

| Test | Expectation |
| --- | --- |
| User `LIBRARIAN` sends `GET /library/books` without token | Not rejected by CSRF. |
| User `LIBRARIAN` sends `POST /library/books` without token | Rejected by CSRF (typically `403`). |
| User `LIBRARIAN` sends `POST /library/books` with `csrf()` | Passes CSRF, proceeds to business logic. |
| User `LIBRARIAN` sends `DELETE /library/books/7` with `csrf().useInvalidToken()` | Rejected by CSRF (typically `403`). |
| User `VIEWER` sends `POST /library/books` with `csrf()` | Passes CSRF but rejected due to missing role. |
| Client sends `POST /events/webhook` without token | Not blocked by CSRF due to configured exception; depends on other checks. |

**Extension hint:** Change sending the valid token from parameter to `csrf().asHeader()` and re-run the same request. Then inspect the `CsrfTokenRepository`/request handler configuration and implement a real browser test that fetches the token and sends it via header.

## Key Takeaways

`csrf()` from `SecurityMockMvcRequestPostProcessors` is a **`RequestPostProcessor`** attached to `MockMvc` via `.with(csrf())`. Use `csrf()` for a valid token, `csrf().useInvalidToken()` for an invalid token, and `csrf().asHeader()` when sending the token in a header. Always include a **missing token** control case, keep a sufficiently authorized user, and ensure the test runs through the real filter chain. A CSRF token satisfies only one layer of protection; authentication, authorization, and business behavior still need separate verification.
