# Distinguishing CSRF Errors from Authentication or Authorization Errors

In Spring Security testing, the exact same request can receive `403 Forbidden` because of a **missing/invalid CSRF token** or because **the user is authenticated but lacks permission**. Another request may receive `401 Unauthorized` or a redirect because it is unauthenticated. Looking solely at the status code makes it easy to misdiagnose the cause and write assertions that make tests pass without exercising the intended protection layer.

This lesson explains how to separate the three kinds of decisions:

- **CSRF:** does the request supply a valid token when the chain requires one?
- **Authentication:** does the request have a valid identity?
- **Authorization:** does that identity possess the required role, authority, or scope?

For Servlet applications, use `MockMvc`, `@WithMockUser`, `@WithAnonymousUser`, `csrf()`, and request post-processors to hold each condition constant. For WebFlux, apply the same reasoning using `WebTestClient` and its corresponding Reactive mutators.

## 1. Three protection layers answer three different questions

| Layer | Question | Example failure |
| --- | --- | --- |
| CSRF | Does the request supply a valid token per the chain's policy? | Missing or invalid token on `POST`. |
| Authentication | Can the server identify who is calling? | No credentials, wrong password, invalid or expired Bearer token. |
| Authorization | Does the authenticated caller have enough permissions for the action? | User has only `ROLE_VIEWER` while the endpoint requires `ROLE_EDITOR`. |

A CSRF token **does not log a user in** and **does not grant business permissions**. Conversely, an authenticated or privileged user must still send a CSRF token if the request goes through a chain with CSRF enabled and matches a protection rule.

Consider an endpoint `POST /reports` restricted to EDITOR:

- EDITOR sends no token: request may be rejected by CSRF.
- EDITOR sends a valid token: request is allowed to proceed and can succeed.
- VIEWER sends a valid token: CSRF passes, but authorization rejects.
- Anonymous sends a valid token: CSRF passes, but authentication requires login.

## 2. Why can both CSRF and authorization return 403?

In Spring Security's standard Servlet filter chain, `CsrfFilter` typically runs before common authentication filters such as form login, HTTP Basic, or Bearer token, and before `AuthorizationFilter`. Thus, a request subject to CSRF with a missing or invalid token can be blocked before the user's credentials or permissions are evaluated.

Once the CSRF token is valid, the request proceeds through authentication and authorization. If the user is authenticated but unauthorized, the access denied handler usually returns `403`. If unauthenticated, `AuthenticationEntryPoint` may return `401` or redirect to the login page, depending on configuration.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Load SecurityContext if present]
    B --> C{Matches CSRF matcher?}
    C -- No --> E[Continue filter chain]
    C -- Yes --> D{Token valid?}
    D -- No --> X[CSRF rejects: typically 403]
    D -- Yes --> E
    E --> F[Authentication filters if needed]
    F --> G{Authenticated?}
    G -- No --> Y[Entry point: 401 or redirect]
    G -- Yes --> H{Sufficient role/authority?}
    H -- No --> Z[Authorization rejects: typically 403]
    H -- Yes --> I[Controller and business logic]
~~~

The diagram depicts the general flow of a standard configuration. `SecurityContext` may already be loaded from the session or populated in a test before the request runs. Exact filter ordering varies with configuration, authentication mechanisms, custom filters, and multiple `SecurityFilterChain` beans; inspect the actual chain whenever results differ from predictions.

## 3. Status codes are clues, not standalone proof

| Common response | Common cause | How to verify |
| --- | --- | --- |
| `403 Forbidden` | Missing/invalid CSRF token | Re-send the same request with a valid token, keeping user, roles, and body unchanged. |
| `403 Forbidden` | Authenticated user lacks permission | Use the same user with a valid token; check granted roles/authorities. |
| `401 Unauthorized` | Unauthenticated or invalid credentials | Check entry point and retry with a valid identity. |
| `302 Found` or redirect | Form login requires the user to log in | Inspect `Location` and login entry point configuration. |
| `400 Bad Request` | Invalid body, validation, or request format | Check whether the request already passed CSRF/authentication/authorization. |
| `404 Not Found` or `405 Method Not Allowed` | No matching route or method handler | Verify request mappings before drawing conclusions about security. |

Applications can replace `AccessDeniedHandler`, `AuthenticationEntryPoint`, exception handlers, or response formats, so actual status codes may differ from this table. Never infer the root cause from the status code alone.

A very useful control pair:

1. Send a request without a token, receive `403`.
2. Send the same request with a valid token, keeping identity and payload identical.
3. If the second request succeeds, evidence points to a CSRF rejection in the first request.
4. If the second request still returns `403`, inspect authorization or another rejection rule.
5. If the second request returns `401`/redirect, inspect authentication.

## 4. Setting up a Servlet example with CSRF and authorization

Suppose an application has a report-creation endpoint. CSRF is enabled by default, only the `EDITOR` role can call `POST /reports`, and HTTP Basic is used to illustrate authentication failures:

~~~java
@Configuration
@EnableWebSecurity
class ReportSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/reports")
                    .hasRole("EDITOR")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}

@RestController
class ReportController {

    @PostMapping("/reports")
    ResponseEntity<Void> createReport() {
        return ResponseEntity.noContent().build();
    }
}
~~~

The snippets omit imports and assume the Servlet application is fully loaded in a Spring Boot test. `204 No Content` is the demo controller's outcome; real projects should use the endpoint's actual business response.

Set up MockMvc with security filters:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ReportSecurityDiagnosisTest {

    @Autowired
    MockMvc mockMvc;
}
~~~

If building MockMvc manually from `WebApplicationContext`, attach filters via `.apply(springSecurity())`. Do not use `standaloneSetup(controller)` without filters or `@AutoConfigureMockMvc(addFilters = false)` to draw conclusions about CSRF or authorization.

## 5. Using mock identities to isolate CSRF from authorization

`@WithMockUser` populates an authenticated user in the test's `SecurityContext`. With `roles`, Spring Security adds the `ROLE_` prefix: `roles = "EDITOR"` corresponds to authority `ROLE_EDITOR`.

### EDITOR missing token: rejected by CSRF

~~~java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void editorWithoutToken_isForbiddenByCsrf() throws Exception {
    mockMvc.perform(post("/reports"))
        .andExpect(status().isForbidden());
}
~~~

EDITOR already has permission, yet the request is still rejected because the token is missing. This demonstrates that permissions do not substitute for CSRF.

### EDITOR with valid token: request allowed

~~~java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void editorWithValidToken_canCreateReport() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

This case is the control for the missing-token test: same user, method, and path, only adding a valid token.

### VIEWER with valid token: rejected by authorization

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithValidToken_isForbiddenByAuthorization() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isForbidden());
}
~~~

VIEWER passes CSRF but does not satisfy `hasRole("EDITOR")`, so authorization rejects it. This is the single most important case to prove `403` comes from missing permissions rather than the token.

### VIEWER missing token: CSRF blocks first

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithoutToken_isForbiddenByCsrf() throws Exception {
    mockMvc.perform(post("/reports"))
        .andExpect(status().isForbidden());
}
~~~

This case also receives `403`, but does not prove `hasRole("EDITOR")` was evaluated. Because the request lacks a token, it can be blocked before authorization.

## 6. Testing authentication errors with anonymous users and bad credentials

`@WithAnonymousUser` simulates an unauthenticated caller. To verify the authentication branch, supply a valid CSRF token so the request proceeds:

~~~java
@Test
@WithAnonymousUser
void anonymousWithValidToken_requiresAuthentication() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isUnauthorized());
}
~~~

With `httpBasic()` in the example configuration, the default entry point returns `401`. If using form login, the response may be a redirect to the login page. Thus, assertions must match the authentication mechanism your application uses.

Bad credentials can be tested with the HTTP Basic post-processor:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;

@Test
void invalidBasicCredentials_returns401AfterCsrfPasses() throws Exception {
    mockMvc.perform(post("/reports")
            .with(csrf())
            .with(httpBasic("editor", "wrong-password")))
        .andExpect(status().isUnauthorized());
}
~~~

This test assumes the application has a real `UserDetailsService` or HTTP Basic authentication mechanism to reject invalid credentials. Using `@WithMockUser` bypasses credential verification, so do not use that annotation to test wrong passwords.

For an anonymous user without a token:

~~~java
@Test
@WithAnonymousUser
void anonymousWithoutToken_isRejectedByCsrf() throws Exception {
    mockMvc.perform(post("/reports"))
        .andExpect(status().isForbidden());
}
~~~

In a standard configuration, CSRF can reject the request before the HTTP Basic entry point handles it. Adding a valid token lets the earlier test exercise the authentication branch.

## 7. Control matrix for a single endpoint

For `POST /reports` in the example configuration:

| Identity | CSRF token | Typical result | Layer tested |
| --- | --- | --- | --- |
| EDITOR | Missing | `403` | CSRF |
| EDITOR | Invalid | `403` | CSRF |
| EDITOR | Valid | `204` | CSRF passes, authorization permits |
| VIEWER | Missing | `403` | CSRF |
| VIEWER | Valid | `403` | Authorization |
| Anonymous | Missing | `403` | CSRF can block before authentication |
| Anonymous | Valid | `401` with HTTP Basic | Authentication |
| Invalid Basic credentials | Valid | `401` | Authentication |

Rows producing the same status must be distinguished by test conditions and controls. For instance, VIEWER without a token and VIEWER with a valid token can both return `403`; only the valid-token case isolates the authorization branch.

## 8. Distinguishing roles from authorities

`hasRole("EDITOR")` typically checks for authority `ROLE_EDITOR`, whereas `hasAuthority("reports:write")` checks for the exact configured authority string.

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/reports")
        .hasAuthority("reports:write")
    .anyRequest().denyAll());
~~~

Tests for an authorized user must use `authorities`, not `roles`:

~~~java
@Test
@WithMockUser(authorities = "reports:write")
void userWithWriteAuthority_canCreateReport() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

If declared as `@WithMockUser(roles = "reports:write")`, the generated authority is `ROLE_reports:write`, which does not match `reports:write`. The test would then return `403` due to missing authority even though the CSRF token is valid.

With a JWT resource server, authorities may be mapped from scopes into `SCOPE_reports.write` or via a custom converter. `jwt()` creates a mock authentication to test authenticated and authorization branches; it does not validate signatures, issuer, audience, or expiration of a real JWT. To test authentication failure due to an invalid JWT, test the Bearer token flow against a suitable decoder rather than using a mutator that creates a valid JWT.

## 9. Checking side effects to confirm whether the request reached business logic

Status codes do not reveal whether the controller or service executed. For data-modifying operations, verify the service is not invoked when CSRF or authorization rejects:

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithValidToken_doesNotCallReportService() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isForbidden());

    verifyNoInteractions(reportService);
}
~~~

In this example the token is valid, so `403` reflects missing permissions. For the CSRF case, keep an authorized user but omit the token or use `csrf().useInvalidToken()`, then verify the service is not invoked. In integration tests with a database, query the data back to ensure no report was created.

Note: method security such as `@PreAuthorize` can reject at the service layer after the controller has already been entered. If your goal is to distinguish URL authorization from method security, verify the exact boundary: the controller may have been entered while the service rejected the call. Do not assume every permission error happens in `AuthorizationFilter`.

## 10. Reading response bodies and logs intentionally

By default, a `403` response from CSRF or access denied may not contain enough information to tell them apart. An application may configure a custom `AccessDeniedHandler`, but do not rely on a generic error body without checking which handler is active.

To diagnose:

- Inspect status, `Location` header on redirects, `WWW-Authenticate` when an HTTP Basic entry point returns `401`, and the response body if the application has a stable error contract.
- Check security logs in test/development environments to identify `Invalid CSRF token`, authentication failures, or access denied. Do not enable sensitive logging in production just to inspect tokens.
- Never log CSRF token values, session cookies, passwords, or Bearer tokens. Logging the reason and a request correlation ID is enough.
- If the application has a custom `AccessDeniedHandler` or `AuthenticationEntryPoint`, write tests for the status/body/headers that handler promises.

For example, testing a form login redirect requires asserting against the actual URL:

~~~java
mockMvc.perform(post("/reports").with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string("Location", containsString("/login")));
~~~

This snippet fits only a form login configuration and its corresponding login URL; with HTTP Basic, expect `401` instead of a redirect.

## 11. Factors that can make results differ from predictions

| Factor | Impact | What to check |
| --- | --- | --- |
| Multiple `SecurityFilterChain` beans | Different URLs can have different CSRF/authentication policies | `securityMatcher`, `@Order`, and the selected chain. |
| `csrf.disable()` or `ignoringRequestMatchers` | Request may not require a token | Exact matcher and exemptions. |
| `permitAll()` | Requires no login, but does not exempt CSRF | Separate authorization from CSRF. |
| Form login vs. HTTP Basic | Anonymous may redirect or receive `401` | Authentication entry point. |
| Custom `AccessDeniedHandler` | Error body/status may differ from defaults | Application's response contract. |
| CORS/preflight | `OPTIONS` can fail due to CORS despite not needing CSRF under default matcher | CORS config and related filters. |
| Method security | Permission error may happen in the service after entering controller | Verify invocations at the right layer. |
| MockMvc without filters | CSRF and URL authorization are skipped | `@AutoConfigureMockMvc` or `springSecurity()`. |

## 12. Comparison with WebTestClient on Reactive

WebFlux uses `SecurityWebFilterChain`; `WebTestClient` has its own mutators to set up users and CSRF. Do not use `@WithMockUser` or MockMvc's `RequestPostProcessor` for Reactive clients.

Authorized user, valid token example:

~~~java
webTestClient
    .mutateWith(mockUser().roles("EDITOR"))
    .mutateWith(csrf())
    .post()
    .uri("/reports")
    .exchange()
    .expectStatus().isNoContent();
~~~

Unauthorized user with valid token:

~~~java
webTestClient
    .mutateWith(mockUser().roles("VIEWER"))
    .mutateWith(csrf())
    .post()
    .uri("/reports")
    .exchange()
    .expectStatus().isForbidden();
~~~

Anonymous users with a valid token must be verified according to the authentication entry point and actual Reactive configuration. The control-pair principle remains identical: a valid token isolates authentication/authorization; missing or invalid tokens test the CSRF branch. If testing over real HTTP, retrieve the token from the application and preserve the matching cookie/session context.

## Practice exercise

Endpoint `POST /invoices` requires authority `invoice:approve`, has CSRF enabled, and uses HTTP Basic. Design these test cases:

1. User with `invoice:approve`, no token: rejected due to CSRF.
2. User with `invoice:approve`, valid token: succeeds.
3. User with only `invoice:read`, valid token: rejected due to authorization.
4. Anonymous, valid token: receives authentication error per HTTP Basic.
5. Invalid Basic credentials, valid token: receives authentication error.

For each `403` case, explain why it is CSRF or authorization. Do not accept answers based solely on status codes; state the condition held constant and the control request.

## Key Takeaways

To distinguish CSRF errors from authentication or authorization errors, change **one condition at a time**. Hold an authorized user constant and compare missing/invalid/valid tokens to test CSRF; hold a valid token constant and compare EDITOR, VIEWER, and anonymous to test authorization/authentication. `403` can come from CSRF or missing permissions, while `401`/redirects typically reflect authentication requirements. Inspect the filter chain, entry point, handlers, and side effects before concluding the cause.
