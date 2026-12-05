# Combining CSRF with Authorized and Unauthorized Users

When testing CSRF, a `403 Forbidden` status code can occur for several reasons: the request is missing a CSRF token, the token is invalid, or the user is authenticated but lacks permission to perform the operation. To interpret results accurately, you must test **CSRF and authorization as two independent security layers**, while keeping the user identity stable across test cases.

In **Spring Security Testing**, `@WithMockUser` configures the user and authorities in the Servlet test's `SecurityContext`; `@WithAnonymousUser` simulates an unauthenticated user. Combining them with MockMvc's `csrf()` reveals which layer blocked the request and why. For Reactive applications, `WebTestClient` uses separate mutators to simulate users and CSRF.

## 1. A CSRF token does not grant user permissions

CSRF protects the application from state-changing requests sent by a browser alongside unintended credentials. A CSRF token proves the request carries a token value matching the server's expected context. It **does not confirm that the user has business permissions**.

Authorization answers a different question: does the current identity have the role, authority, or scope required by the endpoint? For example:

- An `EDITOR` user with a valid CSRF token: may be allowed to create reports.
- A `VIEWER` user with a valid CSRF token: CSRF passes, but authorization still rejects the request if the endpoint requires `EDITOR`.
- A `VIEWER` user without a token: the request can be rejected immediately at CSRF before role rules are evaluated.
- An unauthenticated user with a valid token: the request passes the CSRF step, but still needs authentication; with HTTP Basic, the result is typically `401 Unauthorized`.

Therefore, you cannot conclude "the user lacks permission" from a single `403` response. You must re-test with **the same user, method, URL, and payload, adding a valid token** to separate the CSRF branch from the authorization branch.

## 2. Processing order explains why two errors can both return 403

In Spring Security's standard Servlet filter chain, `CsrfFilter` checks the request before authorization rules in `AuthorizationFilter` are enforced. If a request requires CSRF and the token is missing or invalid, the CSRF filter rejects it. Only when the token is valid does the request continue to subsequent authentication/authorization steps.

```mermaid
flowchart TD
    A[HTTP request] --> B[Load SecurityContext if present]
    B --> C{Request requires CSRF?}
    C -- No --> E[Authentication if needed]
    C -- Yes --> D{CSRF token valid?}
    D -- No --> X[CSRF rejects: typically 403]
    D -- Yes --> E
    E --> F{User authenticated?}
    F -- No --> Y[Authentication entry point: 401 or redirect]
    F -- Yes --> G{Has required role/authority?}
    G -- No --> Z[Authorization rejects: typically 403]
    G -- Yes --> H[Controller and business logic]
```

The diagram outlines loading `SecurityContext`, checking CSRF, and proceeding to authentication/authorization. In the standard filter chain, `CsrfFilter` runs before `AuthorizationFilter`; authentication mechanisms like HTTP Basic may execute in filters after CSRF. `@WithMockUser` populates the test context before the request runs. Applications can customize entry points, access denied handlers, matchers, filters, or multiple `SecurityFilterChain` beans; in those cases, the exact response depends on the running configuration.

For a `POST` request requiring CSRF, common outcomes include:

| Identity | CSRF token | Deciding layer | Typical outcome with HTTP Basic |
| --- | --- | --- | --- |
| EDITOR, authorized | Missing | CSRF | `403` |
| EDITOR, authorized | Invalid | CSRF | `403` |
| EDITOR, authorized | Valid | Controller | Success, e.g. `204` |
| VIEWER, unauthorized | Missing | CSRF before authorization | `403` |
| VIEWER, unauthorized | Valid | Authorization | `403` |
| Anonymous | Missing | CSRF | `403` |
| Anonymous | Valid | Authentication | `401` with HTTP Basic; may redirect if using form login |

Both rows for VIEWER can return `403`, yet their meanings differ. Only by comparing the valid-token request do you know the user passed CSRF but lacked permissions.

## 3. Example configuration: only EDITOR can create reports

This example uses a Servlet application with CSRF enabled and HTTP Basic so anonymous user outcomes are predictable:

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
        // Illustrative example: report creation operation.
        return ResponseEntity.noContent().build();
    }
}
~~~

Endpoint `POST /reports` requires the `EDITOR` role. CSRF is not disabled and there are no exemption matchers. With HTTP Basic, an anonymous request reaching the entry point receives `401 Unauthorized` when the CSRF token is valid.

In a real project, replace the configuration and controller outcome with your application's policies. If using form login, anonymous users may be redirected to the login page instead of receiving `401`.

## 4. Setting up identity in MockMvc

Test dependencies must include `spring-security-test`. Example with Spring Boot:

~~~groovy
testImplementation 'org.springframework.security:spring-security-test'
~~~

MockMvc must run through security filters, typically via `@SpringBootTest` and `@AutoConfigureMockMvc`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ReportSecurityTest {

    @Autowired
    MockMvc mockMvc;
}
~~~

Common annotations:

| Annotation | Meaning |
| --- | --- |
| `@WithMockUser(username = "editor", roles = "EDITOR")` | Creates an authenticated user with authority `ROLE_EDITOR`. |
| `@WithMockUser(username = "viewer", roles = "VIEWER")` | Creates an authenticated user with only `ROLE_VIEWER`. |
| `@WithMockUser(authorities = "reports:write")` | Creates a user with the exact authority `reports:write`. |
| `@WithAnonymousUser` | Sets up an anonymous context for the test. |

Spring Security Test sets up `SecurityContext` before the test and clears it afterward. Each test should declare its identity explicitly so it does not depend on state from other tests. `@WithMockUser` and `@WithAnonymousUser` are test simulation utilities; they do not perform a real login or create a browser session.

## 5. Three core cases: authorized, unauthorized, and anonymous

### 5.1 EDITOR with valid token: request allowed

~~~java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void editorWithValidToken_canCreateReport() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

The user has authority `ROLE_EDITOR`, satisfying `hasRole("EDITOR")`. `csrf()` adds a valid token, the request passes CSRF and authorization rules, and the controller returns `204 No Content`.

### 5.2 VIEWER with valid token: CSRF passes, authorization rejects

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithValidToken_isForbiddenByAuthorization() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isForbidden());
}
~~~

This is the key test case for **an authenticated user lacking permissions**. The valid token allows the request past CSRF; `hasRole("EDITOR")` rejects VIEWER. The default response is `403 Forbidden`.

### 5.3 VIEWER without token: CSRF rejects first

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithoutToken_isForbiddenByCsrf() throws Exception {
    mockMvc.perform(post("/reports"))
        .andExpect(status().isForbidden());
}
~~~

This case also returns `403`, but it does not prove the role rule was enforced. Because the token is missing, CSRF rejects the request before reaching authorization. To verify VIEWER's lack of permission, you must supply a valid token as in case 5.2.

### 5.4 EDITOR missing or invalid token: CSRF error independent of role

~~~java
@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void editorWithoutToken_isForbiddenByCsrf() throws Exception {
    mockMvc.perform(post("/reports"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "editor", roles = "EDITOR")
void editorWithInvalidToken_isForbiddenByCsrf() throws Exception {
    mockMvc.perform(post("/reports")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
~~~

Even a fully authorized user cannot bypass CSRF. Proper permissions do not substitute for a token; nor is an invalid token accepted simply because the user is EDITOR.

### 5.5 Anonymous with valid token: authentication required

~~~java
@Test
@WithAnonymousUser
void anonymousWithValidToken_requiresAuthentication() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isUnauthorized());
}
~~~

Because the example configures `httpBasic()`, the entry point returns `401 Unauthorized`. If the application uses form login, the result may be a redirect to the login page. A valid CSRF token only lets the request proceed to authentication; it does not turn an anonymous caller into an authenticated user.

### 5.6 Anonymous without token: CSRF can return 403 first

~~~java
@Test
@WithAnonymousUser
void anonymousWithoutToken_isRejectedByCsrf() throws Exception {
    mockMvc.perform(post("/reports"))
        .andExpect(status().isForbidden());
}
~~~

In the example configuration, the request is subject to CSRF and missing a token, so it is rejected at the CSRF filter. Consequently, the response can be `403` instead of `401` even though the caller is unauthenticated. This is why authentication and CSRF tests should be separated instead of inferring the cause from a single status code.

## 6. Combined test matrix

For the same `POST /reports` endpoint and the chain in section 3:

| Mock user | Token | Assertion | Meaning |
| --- | --- | --- | --- |
| EDITOR | Missing | `403 Forbidden` | CSRF requires a token. |
| EDITOR | Invalid | `403 Forbidden` | CSRF validates the token value. |
| EDITOR | Valid | `204 No Content` | Passes CSRF and has sufficient permissions. |
| VIEWER | Missing | `403 Forbidden` | Blocked by CSRF; role not yet checked. |
| VIEWER | Valid | `403 Forbidden` | Passes CSRF but lacks role. |
| Anonymous | Missing | `403 Forbidden` | CSRF blocks before authentication step. |
| Anonymous | Valid | `401 Unauthorized` | Passes CSRF but unauthenticated; from HTTP Basic. |

For VIEWER, both missing-token and valid-token cases return `403`. The distinguishing evidence lies in the valid-token test: it rules out CSRF as the cause so the remaining result reflects authorization. For anonymous users, use a valid token to test the authentication entry point and expect the status matching the application's login mechanism.

## 7. Roles and authorities: choosing the right way to simulate permissions

Spring Security distinguishes between roles and authorities:

- `hasRole("EDITOR")` normally checks for authority `ROLE_EDITOR`.
- `hasAuthority("reports:write")` checks for the exact string `reports:write`.
- `@WithMockUser(roles = "EDITOR")` automatically adds the `ROLE_` prefix.
- `@WithMockUser(authorities = "reports:write")` uses the authority exactly as declared without adding a role prefix.

For example, if the endpoint uses a business authority:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/reports")
        .hasAuthority("reports:write")
    .anyRequest().denyAll());
~~~

The authorized user test must declare:

~~~java
@Test
@WithMockUser(authorities = "reports:write")
void userWithWriteAuthority_canCreateReport() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

If changed to `@WithMockUser(roles = "reports:write")`, the generated authority becomes `ROLE_reports:write` and **does not match** `hasAuthority("reports:write")`. This is a common test setup mistake that misleads developers into blaming CSRF when the actual cause is a missing authority.

Multiple authorities can be declared together:

~~~java
@WithMockUser(authorities = {
    "reports:read",
    "reports:write",
    "audit:view"
})
~~~

When an endpoint checks a JWT scope, create authorities matching the exact format produced by your resource server converter, such as `SCOPE_reports.write` if using default scope conventions. Never substitute a similar-looking role for the application's real authority just to make a test pass.

## 8. Combining CSRF with mock JWT, OAuth2, and OIDC

Post-processors such as `jwt()`, `oauth2Login()`, and `oidcLogin()` simulate the corresponding authentication type or principal. They **do not automatically generate a CSRF token**. If the request travels through a Servlet chain with CSRF enabled, supply the token separately:

~~~java
@Test
void jwtWithCsrf_canReachProtectedEndpoint() throws Exception {
    mockMvc.perform(post("/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("ROLE_EDITOR")
            ))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

The example assumes a resource server chain accepting JWTs, an endpoint requiring `ROLE_EDITOR`, and CSRF still enabled. If the application configures a separate Bearer-token API with CSRF disabled, tests must reflect that chain's policy. Never conclude CSRF is enabled or disabled solely because the principal is JWT, OAuth2, or OIDC.

With OAuth2/OIDC login, also verify that authorities are mapped as configured by the application. A successfully mocked principal lacking the required role/scope will still be rejected by authorization after passing CSRF.

## 9. Proving rejected requests do not modify data

Status assertions should be paired with side-effect checks. For example, if the controller invokes `reportService.create()`, use a mock service to verify:

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithValidToken_doesNotCallCreateService() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isForbidden());

    verifyNoInteractions(reportService);
}
~~~

Here the user has a valid token but lacks the role; the controller is never called. In integration tests backed by a database, replace the mock assertion by reading data back and confirming no report was created.

Verify separately:

- Missing/invalid token: service is not called and data is unchanged.
- Valid token, unauthorized user: service is not called and data is unchanged.
- Valid token, authorized user: service is called with expected data and state is updated.

If you check only `403`, a test could still pass even if the controller ran partial logic before throwing an error or an exception handler altered the response. Checking business state clarifies the protection boundary.

## 10. Comparison with Reactive WebTestClient

With WebFlux applications, use `SecurityWebFilterChain` and `WebTestClient`. The APIs for simulating users and CSRF are Reactive mutators; do not use `@WithMockUser` or MockMvc's `RequestPostProcessor` with this client.

Authorized user example:

~~~java
webTestClient
    .mutateWith(mockUser().roles("EDITOR"))
    .mutateWith(csrf())
    .post()
    .uri("/reports")
    .exchange()
    .expectStatus().isNoContent();
~~~

Unauthorized user with valid token example:

~~~java
webTestClient
    .mutateWith(mockUser().roles("VIEWER"))
    .mutateWith(csrf())
    .post()
    .uri("/reports")
    .exchange()
    .expectStatus().isForbidden();
~~~

Both cases serve the same purpose: decoupling identity/permissions from the CSRF token. Ensure `WebTestClient` is configured with Spring Security integration and the corresponding Reactive endpoint and policy exist. When testing over real HTTP, preserve cookies/sessions and retrieve the token according to the application's repository/request handler.

## 11. Mistakes that lead to wrong conclusions

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| EDITOR with valid token still gets `403` | Wrong role mapping, different chain selected, another rule rejects | Check `hasRole`/`hasAuthority` and authorities in `SecurityContext`. |
| VIEWER with and without token both return `403` | One caused by CSRF, the other by authorization | Compare with EDITOR + valid token; verify each condition separately. |
| Anonymous with valid token redirects instead of `401` | Application uses form login | Assert redirect or configure HTTP Basic in a dedicated test. |
| Anonymous without token returns `403` | CSRF filter blocks before authorization | Send a valid token to inspect the authentication branch. |
| Every request succeeds even without a token | CSRF disabled, endpoint exempted, or filters not running | Inspect chain, matchers, and MockMvc setup. |
| Test user has role but fails permission check | Used `roles` when endpoint requires a custom authority | Use `authorities` with the exact string. |
| JWT test returns `403` | JWT principal lacks authority or CSRF not supplied | Check converter/authorities and add a token if the chain requires it. |

When there are multiple `SecurityFilterChain` beans, the same user and similar endpoints can receive different CSRF or authorization policies depending on which chain is matched. Always check matchers and chain ordering before changing the test.

## Practice exercise

An application has endpoint `POST /invoices` with policy `hasAuthority("invoice:approve")` and CSRF enabled. Write the following MockMvc tests:

1. User with authority `invoice:approve`, no token: rejected by CSRF.
2. User with authority `invoice:approve`, valid token: request succeeds.
3. User with only authority `invoice:read`, valid token: rejected by authorization.
4. User with only authority `invoice:read`, invalid token: rejected by CSRF before authorization.
5. Anonymous user with valid token: requires authentication; verify status according to the entry point.

**Self-check:** Why can both case 3 and case 4 return `403`? Your answer should point out that case 3 passed CSRF but lacked the authority, whereas case 4 was blocked at CSRF before authorization was evaluated.

## Key Takeaways

The CSRF token and user permissions are two independent conditions. To test accurately, hold the user constant and compare missing, invalid, and valid tokens; then hold a valid token constant and compare authorized, unauthorized, and anonymous users. `@WithMockUser`/`@WithAnonymousUser` configure the SecurityContext for MockMvc, while `csrf()` validates the token. A `403` response is only meaningful when you know whether the request was blocked by the CSRF layer or the authorization layer.
