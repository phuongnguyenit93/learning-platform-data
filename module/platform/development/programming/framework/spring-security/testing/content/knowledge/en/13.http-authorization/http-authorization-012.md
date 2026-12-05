# Distinguishing Authorization Errors from Routing, Binding, or Validation Errors

A request returning `401`, `403`, or `400` did not necessarily reach the same processing layer. When testing HTTP authorization with **Spring Security Test**, you need to pinpoint whether the request was blocked by a Security filter, matched no route, failed input conversion, or failed validation. Looking only at the status code and concluding "authorization failed" can easily hide controller bugs or create a false sense of security.

This lesson belongs to the **HTTP Authorization** chapter of **SPRING_SECURITY_TESTING**. Its goal is verifying real authentication, authorization, and HTTP protections on **Servlet** and **Reactive** applications using `MockMvc`, `WebTestClient`, `@WithMockUser`, mocked JWT/OAuth2/OIDC, and both permitted and denied test cases.

## 1. Which Layers Does a Request Pass Through?

### Servlet: From Security Filters to the Controller

In a typical Spring MVC application, a request passes through `SecurityFilterChain` before `DispatcherServlet` routes it to a handler. Security can terminate the request before MVC even looks up a controller. Once a request clears Security, MVC selects the mapping, binds path/query/body data, runs validation, and invokes the controller. Method security (such as `@PreAuthorize` on a service) can deny at method invocation time, after the route has already been selected.

```mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityFilterChain"]
    B -->|"Missing or invalid authentication"| C["401 / redirect to login per config"]
    B -->|"Missing authority or invalid CSRF"| D["403"]
    B -->|"Passes Security"| E["DispatcherServlet / HandlerMapping"]
    E -->|"No route"| F["404"]
    E -->|"Path exists but HTTP method unsupported"| G["405"]
    E -->|"Handler selected"| H["Binding and reading request body"]
    H -->|"Wrong data type or unreadable body"| I["400"]
    H -->|"Unsupported media type"| J["415"]
    H -->|"Binding succeeds"| K["Bean / method validation"]
    K -->|"Validation fails"| L["400 under typical default configuration"]
    K -->|"Valid"| M["Controller / service"]
    M -->|"Method security denies"| N["403 or response per entry point"]
    M -->|"Succeeds"| O["2xx / business response"]
```

The diagram illustrates the typical order, not a guarantee that every project returns identical status codes. `AuthenticationEntryPoint`, `AccessDeniedHandler`, `@ControllerAdvice`, custom filters, error handlers, and resource-hiding rules can alter responses.

**Important consequence:** A nonexistent URL can still return `401` or `403` if Security blocks the request before route lookup. Therefore, status `403` **does not prove** that the URL has a valid controller.

### Reactive: Same Principle, Different Components

With WebFlux, `SecurityWebFilterChain` handles security before routing/handlers in the reactive pipeline. Use `WebTestClient` with configurers from `SecurityMockServerConfigurers` instead of MockMvc's request post-processors. For diagnosis, you still need to separate Security-layer denials from WebFlux routing, binding, or validation errors.

## 2. Reading Status Codes in Context

| HTTP status | Typical cause | Further checks needed |
|---|---|---|
| **401 Unauthorized** | Missing or invalid credentials in an HTTP Basic/Bearer API | Is an entry point configured to return 401? Was a Bearer token rejected? What is in `WWW-Authenticate`? |
| **403 Forbidden** | Authenticated yet missing authority/role; or rejected by CSRF protection | What is the actual identity? What authorities are present? Does the HTTP method require a CSRF token? |
| **404 Not Found** | No matching route; or controller/service intentionally returns not found | Did the request reach DispatcherServlet/handler? Are the path, context path, and API prefix right? |
| **400 Bad Request** | Wrong `@PathVariable`/`@RequestParam` type, malformed JSON, failed `@Valid` | Which exception did MVC/WebFlux handle? Are the body and `Content-Type` valid? |
| **405 Method Not Allowed** | Path has a mapping yet the HTTP method is unsupported | Did you use GET/POST/PUT/DELETE properly? Is there an `Allow` header? |
| **415 Unsupported Media Type** | Controller rejects the request body's `Content-Type` | Did the request send JSON labeled `text/plain`, or does `consumes` require another type? |
| **422 Unprocessable Content** | Application intentionally maps business/validation errors to 422 | Is there a custom exception handler? Never assume Spring Security returns 422. |

Two frequently confused points:

- **401 does not mean "lacking permission".** In Bearer APIs, 401 typically relates to authentication; a valid JWT lacking an authority typically produces 403. In form-login applications, an unauthenticated request can receive a **302 redirect to the login page** instead of 401.
- **403 does not always mean "logged in but missing role".** `CsrfFilter` can block POST/PUT/PATCH/DELETE requests missing a CSRF token with 403 even before reaching any controller. For unauthenticated requests, how `ExceptionTranslationFilter` chooses between entry point and access-denied handler also depends on configuration and exception type.

Do not rely on the status code name to pinpoint the error source. Check **request conditions**, **whether a handler was selected**, and **which exception/entry point generated the response**.

## 3. Designing an Experiment: Keep the Request Fixed, Vary One Factor

Suppose a reports API has three rules:

1. `GET /api/reports/{id}` requires authority `SCOPE_reports.read`.
2. `POST /api/reports` requires `SCOPE_reports.write`.
3. Before clearing Security, the API responds via the configured entry point/handler; after clearing Security, MVC handles mapping, binding, and validation.

The following matrix produces isolated evidence for each cause:

| Request | Identity / authority | Input | Typical expectation | Meaning |
|---|---|---|---|---|
| `GET /api/reports/42` | Unauthenticated | Valid ID | 401 | Authentication protection |
| `GET /api/reports/42` | Valid JWT, only `SCOPE_reports.write` | Valid ID | 403 | Wrong authority |
| `GET /api/reports/42` | JWT with `SCOPE_reports.read` | Valid ID | 200 | Route, authority, and binding all pass |
| `GET /api/reports/abc` | JWT with `SCOPE_reports.read` | `abc` cannot convert to `Long` | 400 | Binding error after clearing Security |
| `GET /api/reports/42/extra` | JWT with `SCOPE_reports.read` | Unmapped URL | 404 | Routing error after clearing Security |
| `POST /api/reports` | JWT with `SCOPE_reports.write`, valid CSRF if required | Blank `title` | 400 | Bean Validation error |
| `POST /api/reports/42` | Valid identity, valid CSRF if needed | Method has no matching mapping | 405 | HTTP method error |
| `POST /api/reports` | JWT with `SCOPE_reports.write`, valid CSRF if needed | `Content-Type: text/plain` | 415 | Wrong media type |

These are **expectations for the example configuration** in the next section, not a table claiming "Spring always returns this". Projects with custom `@ControllerAdvice`, multiple filter chains, or extra method security must adjust expected statuses to match their contract.

The test-writing rule is **unlocking layers prior to the layer under test**. To prove a routing error, send an authorized identity; to prove a validation error, supply a valid route, method, authority, media type, and CSRF. Skipping that step lets Security responses completely mask downstream failures.

## 4. Minimal Servlet Example: Controller and Security

Suppose a Spring Boot application uses Spring MVC, Spring Security OAuth2 Resource Server, Jakarta Validation, and Java 17+. The controller below illustrates a GET route with numeric binding and a POST route with validation:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @GetMapping("/{id}")
    Map<String, Object> findById(@PathVariable Long id) {
        return Map.of("id", id);
    }

    @PostMapping
    ResponseEntity<Map<String, String>> create(
            @Valid @RequestBody CreateReport body) {
        return ResponseEntity.ok(Map.of("title", body.title()));
    }

    record CreateReport(@NotBlank String title) {}
}
```

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.POST, "/api/reports")
                    .hasAuthority("SCOPE_reports.write")
                .anyRequest().authenticated()
        );

        http.oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

The example **keeps default CSRF protection enabled**: when testing POST via MockMvc, attach a token with `.with(csrf())` so CSRF errors are not mistaken for validation errors. Real-world purely stateless Bearer-token APIs may configure CSRF differently per system architecture and threat model; tests must reflect the real configuration.

`SCOPE_reports.read` is an **authority**. It differs from `ROLE_ADMIN`: `hasRole("ADMIN")` normally checks `ROLE_ADMIN`, whereas `hasAuthority("SCOPE_reports.read")` matches the exact authority string. With a JWT Resource Server, the default converter usually produces `SCOPE_`-prefixed authorities from the `scope` or `scp` claim; if the application uses a custom converter, test against that converter.

## 5. MockMvc: Proving 403 Comes from Missing Authority

Include Spring Security Test and Spring Boot Test in test dependencies; Gradle example:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

With `@SpringBootTest` + `@AutoConfigureMockMvc`, MockMvc runs with the application context's filter chain. The Resource Server configuration still needs the beans required to start up (such as a `JwtDecoder` or valid issuer/JWK config); `jwt()` only mocks authentication per request and does not replace all application startup beans.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.handler;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportSecurityMvcTest {

    @Autowired MockMvc mvc;

    private static RequestPostProcessor withScope(String scope) {
        return jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_" + scope));
    }

    @Test
    void unauthenticatedRequestIsRejected() throws Exception {
        mvc.perform(get("/api/reports/42"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void validJwtWithoutReadScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/reports/42")
                        .with(withScope("reports.write")))
                .andExpect(status().isForbidden());
    }

    @Test
    void authorizedRequestReachesExpectedHandler() throws Exception {
        mvc.perform(get("/api/reports/42")
                        .with(withScope("reports.read")))
                .andExpect(status().isOk())
                .andExpect(handler().handlerType(ReportController.class))
                .andExpect(handler().methodName("findById"));
    }

    @Test
    void invalidPathVariableIsBindingError() throws Exception {
        mvc.perform(get("/api/reports/not-a-number")
                        .with(withScope("reports.read")))
                .andExpect(status().isBadRequest());
    }

    @Test
    void absentRouteIsRoutingError() throws Exception {
        mvc.perform(get("/api/reports/42/extra")
                        .with(withScope("reports.read")))
                .andExpect(status().isNotFound());
    }

    @Test
    void invalidBodyIsValidationError() throws Exception {
        mvc.perform(post("/api/reports")
                        .with(withScope("reports.write"))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"title\":\"\"}"))
                .andExpect(status().isBadRequest());
    }
}
```

Java imports for `RequestPostProcessor`, `SimpleGrantedAuthority`, `MediaType`, JUnit/Spring annotations, and the controller type are omitted to focus on the assertions; an IDE can add them. `@NotBlank` requires a Bean Validation provider on the classpath, typically via `spring-boot-starter-validation`.

Reading the test sequence top to bottom: the unauthenticated case rules out open access; the missing-scope case proves authority is actually checked; the success case with handler assertions proves the mapping exists; and the 400/404 cases use the **exact scope that succeeded**, ensuring access control no longer masks those errors.

### Distinguishing Both Kinds of 400 by Exception

Status `400` alone does not distinguish conversion from validation. With MockMvc, assert the resolved MVC exception type:

```java
// GET /api/reports/not-a-number with sufficient JWT scope
.andExpect(result ->
    assertInstanceOf(
        MethodArgumentTypeMismatchException.class,
        result.getResolvedException()));

// POST /api/reports, body {"title":""}, sufficient JWT scope and valid CSRF
.andExpect(result ->
    assertInstanceOf(
        MethodArgumentNotValidException.class,
        result.getResolvedException()));
```

These two snippets are **chained expectations** on the described requests, not standalone Java statements at the top of a method. Depending on Spring version, binding style, validation declaration, and `@ControllerAdvice`, the exact exception may differ. For instance, malformed JSON usually causes `HttpMessageNotReadableException`; validation on method parameters may go through `HandlerMethodValidationException`. If an exception handler translates exceptions, verify the response and error code per the API contract rather than hardcoding framework exception names.

### Distinguishing 405 and 415

```java
@Test
void wrongMethodIsNotAuthorizationFailure() throws Exception {
    mvc.perform(post("/api/reports/42")
                    .with(withScope("reports.write"))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"title\":\"draft\"}"))
            .andExpect(status().isMethodNotAllowed());
}

@Test
void unsupportedContentTypeIsNotAuthorizationFailure() throws Exception {
    mvc.perform(post("/api/reports")
                    .with(withScope("reports.write"))
                    .with(csrf())
                    .contentType(MediaType.TEXT_PLAIN)
                    .content("draft"))
            .andExpect(status().isUnsupportedMediaType());
}
```

In the 405 case, the `POST /api/reports` matcher does not exactly match `POST /api/reports/42`, yet `anyRequest().authenticated()` lets the authenticated identity through so MVC reports the wrong method. In the 415 case, security and CSRF pass, yet the controller's `@RequestBody` rejects a `text/plain` body under the current message converters.

## 6. Observing Whether Security Blocks Before MVC

When a test fails, perform three additional checks:

1. With the same HTTP method/path/body, try an identity with sufficient authorities. If the result changes from 403 to 200/400/404/405, Security was masking a downstream outcome. That is a **signal** to verify against filter-chain rules.
2. Use MockMvc's `.andDo(print())` to inspect the request, response, handler, and resolved exception. `MvcResult.getHandler() == null` is a clue the request did not reach an MVC handler, though it **does not by itself prove** why: either a filter blocked it or no mapping existed.
3. Enable `org.springframework.security` logging at DEBUG **in test environments only** when you need to trace filter chains, matchers, principals, and access decisions. Cross-reference with `org.springframework.web` logs, exception resolvers, and route mappings; avoid logging real tokens or credentials.

Example of an intentional diagnostic check:

```java
mvc.perform(get("/api/reports/42")
                .with(withScope("reports.write")))
        .andDo(print())
        .andExpect(status().isForbidden());

mvc.perform(get("/api/reports/42")
                .with(withScope("reports.read")))
        .andDo(print())
        .andExpect(status().isOk())
        .andExpect(handler().methodName("findById"));
```

If `@ControllerAdvice` turns every exception into a uniform JSON body, never identify the error source solely from a `message` field. Inspect the status, exception/entry point, application error code, and control inputs. Exceptions thrown from security filters typically happen **outside** controller `@ControllerAdvice` exception handling.

## 7. Three Traps That Turn Routing/Validation Tests into Security Tests

### Trap 1 — POST Missing CSRF Returns 403

In a web application with CSRF protection, write requests need a valid token:

```java
// May return 403 due to CSRF, not guaranteed to reach @Valid
mockMvc.perform(post("/api/reports")
        .with(withScope("reports.write"))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"title\":\"\"}"));

// Allows proceeding to validation in a CSRF-enabled configuration
mockMvc.perform(post("/api/reports")
        .with(withScope("reports.write"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"title\":\"\"}"))
    .andExpect(status().isBadRequest());
```

Here `csrf()` is a Spring Security Test helper, not a browser-obtained token. Include it only in tests where the real security policy requires CSRF. Disabling CSRF solely for tests to reach 400 makes tests stop reflecting the deployed security chain.

### Trap 2 — Using Role Instead of Authority

```java
@WithMockUser(roles = "ADMIN")
// Typically creates authority ROLE_ADMIN

@WithMockUser(authorities = "SCOPE_reports.read")
// Creates the exact authority required by hasAuthority("SCOPE_reports.read")
```

`@WithMockUser` and `user("...")` are suitable for testing authorization based on a mocked `Authentication`; they **do not guarantee** a principal type and claims matching a real JWT/OIDC token. For Resource Servers, prefer `jwt()`; for session OAuth2 Login, use `oauth2Login()`; for OIDC Login, use `oidcLogin()`. If a controller declares `@AuthenticationPrincipal Jwt` or a service expects `JwtAuthenticationToken`, `@WithMockUser` may not fit even when authorities "look right".

### Trap 3 — MockMvc Not Running the Right Filter Chain

`@AutoConfigureMockMvc(addFilters = false)` strips filters from MockMvc and can let sensitive endpoints return 200 in tests even though production returns 401/403. Similarly, `MockMvcBuilders.standaloneSetup(controller)` builds only an MVC controller without activating Spring Security; when using context-based builders, integrate Spring Security properly, such as `.apply(springSecurity())` in the appropriate setup.

`@WebMvcTest` slice tests must import the security configuration and required dependent beans to test rules accurately. A `@MockBean` or `@MockitoBean` for a service can cause a controller to return 200 unexpectedly or hide `@PreAuthorize` on the real service. Choose a full context when verifying how filters, controllers, and method security work together.

## 8. The Same Matrix on WebFlux with WebTestClient

In a Reactive application, the equivalent illustrative configuration is:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers(HttpMethod.GET, "/api/reports/**")
                            .hasAuthority("SCOPE_reports.read")
                        .anyExchange().authenticated())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

With a WebFlux test bound to `ApplicationContext` and Spring Security, use `SecurityMockServerConfigurers.mockJwt()`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

@WebFluxTest(ReportController.class)
@Import(ReactiveSecurityConfig.class)
class ReportSecurityWebFluxTest {

    @Autowired WebTestClient client;

    @Test
    void missingAuthenticationIsUnauthorized() {
        client.get().uri("/api/reports/42")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void jwtWithoutReadAuthorityIsForbidden() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.write")))
                .get().uri("/api/reports/42")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void allowedJwtReachesController() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
                .get().uri("/api/reports/42")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.id").isEqualTo(42);
    }

    @Test
    void invalidPathVariableReturnsBadRequestAfterAuthorization() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
                .get().uri("/api/reports/wrong-id")
                .exchange()
                .expectStatus().isBadRequest();
    }

    @Test
    void unknownRouteReturnsNotFoundAfterAuthorization() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
                .get().uri("/api/reports/42/extra")
                .exchange()
                .expectStatus().isNotFound();
    }
}
```

This snippet assumes the application **actually runs WebFlux** and has the configuration needed to initialize the Resource Server, notably `ReactiveJwtDecoder` if the JWT config requires it. Slice tests do not automatically include every application bean; supply appropriate configuration or a mock decoder for your Spring Boot version. `mockJwt()` creates a test authentication and does not verify token signatures.

If creating a client manually for in-memory WebFlux testing, ensure Spring Security is attached:

```java
WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Without configuring Security on the client/context, a `200` test may prove only that the handler works, not that access is protected.

## 9. Validation Errors in Servlet and Reactive

Several layers are loosely called "validation", yet raise different exceptions:

| Layer | Sample input | Servlet: common signal | Reactive: common signal |
|---|---|---|---|
| Path/query binding | `id=abc` for `Long` | `MethodArgumentTypeMismatchException` | `ServerWebInputException` and conversion causes |
| JSON decoding | Malformed JSON, unconvertible field type | `HttpMessageNotReadableException` | `ServerWebInputException` / decoding exception |
| Body Bean Validation | `@Valid @RequestBody` with invalid `@NotBlank` | `MethodArgumentNotValidException` | `WebExchangeBindException` |
| Method parameter validation | `@Min`, `@NotNull` on method parameters | `HandlerMethodValidationException` or another validation mechanism by version | Corresponding method validation error, per version/config |
| Business rule | Valid ID yet nonexistent resource | `ResponseStatusException`/app domain exception | `ResponseStatusException`/app domain exception |

Never call every `400` "rejected by security". For binding/validation errors, confirm that security conditions were already satisfied and the test proves the input was rejected at the intended layer. If a `@ControllerAdvice` maps validation errors to `422`, assert `422` along with the app's error code; without an override, `400` is the typical Spring MVC/WebFlux default.

## 10. Method Security, Multiple Filter Chains, and Matcher Order

HTTP authorization in `authorizeHttpRequests` or `authorizeExchange` is not the only place permissions are enforced. For example:

```java
@Service
class ReportExportService {
    @PreAuthorize("hasAuthority('SCOPE_reports.export')")
    byte[] export(Long reportId) {
        // ...
        return new byte[0];
    }
}
```

With `@EnableMethodSecurity` (Servlet) or equivalent reactive method security enabled, a request carrying `SCOPE_reports.read` may **pass the HTTP matcher** yet get blocked when the controller calls `export()`. In that case, an MVC handler was already selected; `403` arises at the method-security layer. Tests must verify both URL rules and method rules, and calls must go through the Spring proxy rather than internal `this.export(...)` self-invocations.

With multiple `SecurityFilterChain` or `SecurityWebFilterChain` beans, an endpoint might match a different chain than expected. Distinguish:

- **Chain selection:** `securityMatcher(...)` or chain matcher decides which chain handles the request.
- **Rule selection:** `requestMatchers(...)` / `pathMatchers(...)` and rule order decide permissions inside the selected chain.
- **Fallback:** `anyRequest()` / `anyExchange()` and remaining chains handle requests matching no prior rule.

A typo in a path matcher can produce `401`/`403` from the fallback rather than from the intended rule. To catch this, combine tests for **permitted** authorities, **denied** authorities, **nonexistent** routes, and relevant HTTP methods.

## 11. Simulated OAuth2/OIDC and the Limits of Mock Authentication

Spring Security Test provides several ways to construct authentication for testing HTTP policies:

| Context | Servlet MockMvc | Reactive WebTestClient |
|---|---|---|
| Simple user and authorities | `@WithMockUser`, `user("name")` | `mockUser()` |
| Bearer JWT resource server | `jwt()` | `mockJwt()` |
| Opaque bearer token | `opaqueToken()` | `mockOpaqueToken()` |
| OAuth2 login | `oauth2Login()` | `mockOAuth2Login()` |
| OpenID Connect login | `oidcLogin()` | `mockOidcLogin()` |

For example with Servlet, OAuth2 Login and OIDC Login **simulate a logged-in principal**, suitable for testing permissions based on authorities/claims read by the application:

```java
mockMvc.perform(get("/account")
                .with(oauth2Login()))
        .andExpect(status().isOk());

mockMvc.perform(get("/profile")
                .with(oidcLogin()))
        .andExpect(status().isOk());
```

The `/account` and `/profile` routes here are merely illustrative: use your application's real endpoints and rules. When checking specific OIDC claims, construct the corresponding user/ID token instead of relying on default mock values.

**Mock JWTs do not verify** signatures, `iss`, `aud`, `exp`, JWKS, token acquisition flows, or the real converter when tests supply authorities directly. Nor does `@WithMockUser` prove that the bearer filter accepts an HTTP Authorization header. Add integration tests sending an `Authorization: Bearer ...` header through the configured decoder/issuer/JWKS whenever the goal is verifying the **real token authentication mechanism**, not just authorization once `Authentication` exists.

## 12. Troubleshooting Workflow When a Test Reports the Wrong Status

When expecting `403` yet getting `404`, or expecting `400` yet getting `403`, follow this order:

1. **Freeze the request:** Record exact HTTP method, full path, query, headers, `Content-Type`, body, CSRF, and how the principal is created. Check context path and API prefix.
2. **Confirm the security chain:** Identify which chain matched and which HTTP rule applied; inspect actual authorities rather than guessing from role or claim names.
3. **Create an authorized control request:** Keep the same method/path/body and switch to an authentication with valid authorities. If it returns 400/404/405/415, investigate MVC/WebFlux; if it stays 403, check CSRF, method security, and other rules.
4. **Separate routing from binding:** Use a known-valid URL to prove the handler exists, then test missing paths, wrong methods, and wrong parameter types in separate tests.
5. **Separate binding from validation:** First send a JSON body valid in both syntax and types; then break exactly one constraint (`@NotBlank`, `@Size`, `@Min`). Check the exception type or error code defined by the API.
6. **Verify real responses:** Assert the status along with meaningful details such as handler, error code, `WWW-Authenticate` when configured, and ensure the service performs no sensitive action on denied cases.

A high-signal test template looks like:

```text
NO_AUTH + VALID_ROUTE + VALID_INPUT       -> 401 (or 302 with form login)
WRONG_SCOPE + VALID_ROUTE + VALID_INPUT   -> 403
RIGHT_SCOPE + VALID_ROUTE + VALID_INPUT   -> 2xx
RIGHT_SCOPE + UNKNOWN_ROUTE              -> 404
RIGHT_SCOPE + BAD_PATH_VARIABLE          -> 400
RIGHT_SCOPE + INVALID_DTO + VALID_CSRF   -> 400
RIGHT_SCOPE + UNSUPPORTED_METHOD         -> 405
RIGHT_SCOPE + WRONG_CONTENT_TYPE         -> 415
```

If an application intentionally hides resource existence with `404`, uses `422` for validation, or redirects to login, adapt the matrix to the real contract and document why. What must always be proved is that **the right layer blocked the request and the right policy ran**.

## 13. Self-Check Practice Exercise

Given a `GET /api/admin/audit/{id}` endpoint requiring `ROLE_AUDITOR` and a `POST /api/admin/audit` endpoint also requiring a CSRF token, write independent tests proving:

1. Anonymous cannot view audit logs; `ROLE_USER` also cannot view them; `ROLE_AUDITOR` reads a valid ID successfully.
2. `ROLE_AUDITOR` sending `id=abc` fails with a type-conversion error rather than being "mistaken" for 403.
3. With a valid identity, `/api/admin/audit/1/unmapped` returns a routing error per the API contract.
4. `POST` with an invalid body yet valid role and CSRF reaches validation; the same request without CSRF is rejected at the request-protection layer if CSRF is enabled.
5. Add a test identifying an API protected only by `@PreAuthorize` on a service: the HTTP matcher lets it through, yet business permissions still deny it.

**Completion criteria:** each test varies exactly one factor, test names state the cause being proved, and a passing request acts as the control for failing requests. Never accept a standalone `status().isForbidden()` assertion as proof that routing, binding, and validation were tested.
