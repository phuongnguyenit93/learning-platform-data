# Public Resources, Authenticated Resources, and Authority-Protected Resources

## 1. Three Access Levels to Distinguish

A Spring Security application typically exposes several kinds of resources: an introductory page for every visitor, a profile reserved for logged-in users, and administrative features restricted to users with the right permissions. In HTTP testing, these three kinds must be expressed as **observable behavior**: whose request is allowed through, whose request is blocked, and for what reason it is blocked.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify this policy on **Servlet** applications with `MockMvc` and **Reactive** applications with `WebTestClient`. Identities can be created using `@WithMockUser`, a simulated `SecurityContext`, or JWT/OAuth2/OIDC helpers. Keep the scope clear: simulating a principal tests **authorization**; testing real authentication also requires verifying credentials, filters, and the corresponding token verifier.

| Resource type | Spring Security rule | Who is allowed? | Example |
| --- | --- | --- | --- |
| **Public** | `permitAll()` | Both anonymous visitors and authenticated users, provided the request passes any relevant protection filters | `GET /public/catalog` |
| **Authenticated** | `authenticated()` | Any authenticated principal; no specific role required | `GET /api/me` |
| **Role/authority-protected** | `hasRole(...)`, `hasAuthority(...)`, or a custom rule | Only principals with the required role, authority, or business condition | `GET /api/reports`, `DELETE /api/users/42` |

These three levels do not map simply to three fixed HTTP status codes. A request's outcome also depends on the login mechanism, CSRF, routing, and the success code returned by the controller. Therefore, a test case must fully specify **HTTP method, URL, identity, authorities, request conditions, and expected outcome**.

### Learning Objectives

After this lesson, you will be able to:

1. Choose `permitAll`, `authenticated`, `hasRole`, and `hasAuthority` to match each endpoint's access contract.
2. Write tests proving that public resources are genuinely accessible **without an identity**.
3. Test authenticated-only resources with both an anonymous user and an authenticated user, including a user without special roles.
4. Test authority-protected resources with at least one permitted case and one case rejected for lacking authority.
5. Distinguish `401`, `403`, login redirects, and CSRF errors, avoiding false conclusions when a negative test returns `403`.
6. Apply the same principles in `MockMvc`, `WebTestClient`, JWT/OAuth2/OIDC, while understanding the limits of simulated identities.

## 2. An Example API Covering All Three Access Levels

Suppose a user-management and reporting system has this HTTP contract:

| Method | Endpoint | Access level | Success response |
| --- | --- | --- | --- |
| `GET` | `/public/catalog` | Public | `200 OK` |
| `GET` | `/api/me` | Authenticated | `200 OK` |
| `PATCH` | `/api/me` | Authenticated with valid CSRF in the example configuration | `204 No Content` |
| `GET` | `/api/reports` | Authority `SCOPE_reports.read` | `200 OK` |
| `DELETE` | `/api/users/{id}` | Role `ADMIN` with valid CSRF | `204 No Content` |
| Other requests | Any | Denied by default policy | Depends on identity and error handling |

Here `SCOPE_reports.read` is a **specific authority**, typically used for an OAuth2 access token with the `reports.read` scope. A user holding `ROLE_ADMIN` does not automatically possess that authority. This is an intentional policy choice to illustrate the difference between roles and scopes.

To make the `401`/`403` results in the examples consistent, we use **HTTP Basic** for the general Servlet/Reactive sections, keep **CSRF enabled by default**, and assume the controllers below actually exist. An application using form login may return `302` to redirect to the login page, whereas a Bearer-token Resource Server usually returns `401` with a Bearer challenge when authentication is missing.

## 3. Servlet Authorization Configuration

With Spring MVC/Servlet, the configuration point is the `SecurityFilterChain` bean:

```java
@Configuration
class AccessSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                // 1. Public resources
                .requestMatchers(HttpMethod.GET, "/public/catalog").permitAll()

                // 2. Resources with explicit authority requirements
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.DELETE, "/api/users/{id}")
                    .hasRole("ADMIN")

                // 3. Resources for all authenticated users
                .requestMatchers(HttpMethod.GET, "/api/me").authenticated()
                .requestMatchers(HttpMethod.PATCH, "/api/me").authenticated()

                // 4. Deny unexpected URLs by default
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

This configuration specifies **who may call**, not what data the business logic returns. The minimal controller below provides the routes for testing:

```java
@RestController
class AccessController {
    @GetMapping("/public/catalog")
    String catalog() {
        return "public-catalog";
    }

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @PatchMapping("/api/me")
    ResponseEntity<Void> updateMe() {
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/api/reports")
    String report() {
        return "protected-report";
    }

    @DeleteMapping("/api/users/{id}")
    ResponseEntity<Void> deleteUser(@PathVariable long id) {
        return ResponseEntity.noContent().build();
    }
}
```

The Java snippets omit `import` statements and unrelated application configuration classes to focus on the HTTP policy. This controller is an illustrative fixture and does not actually update or delete data. In a real system, you must add tests for side effects, resource ownership checks, and data operations.

### Why Declare Specific Matchers First?

Spring Security evaluates rules in `authorizeHttpRequests` **in order**. The first matching rule determines the policy applied to the request. For example:

```java
.requestMatchers("/api/**").authenticated()
.requestMatchers(HttpMethod.GET, "/api/reports")
    .hasAuthority("SCOPE_reports.read")
```

Placing the broad `/api/**` matcher first causes report requests to be handled by the `authenticated()` rule before the scope rule has a chance to run. An authenticated user without `reports.read` would be able to read reports. Place narrow, sensitive rules before general rules, or explicitly list each method/path combination as in the main example.

`anyRequest().denyAll()` closes paths not listed in the policy. However, for an **anonymous** user, an authorization denial can lead to `401` via the authentication entry point; for an authenticated user it is typically `403`. To confirm a request was blocked by a specific rule, check both the matcher and the identity, not just the response code.

## 4. `permitAll()`: What Does a Public Resource Actually Mean?

`permitAll()` removes the authority requirement at the **URL authorization step** for requests matching the rule. It does **not** disable all of Spring Security:

- Requests can still pass through other security filters, such as security headers, CSRF, and the configured authentication mechanism.
- If a public endpoint uses a state-changing method like `POST`, CSRF can still reject the request if CSRF is enabled and no valid token is sent.
- The controller can still return `400`, `404`, or a business error; `permitAll` does not guarantee every request will succeed.
- The public rule applies only to the HTTP methods and paths specified by the matcher. `GET /public/catalog` does not implicitly allow `DELETE /public/catalog`.

For public endpoints, the most important test case is calling **without supplying a user**. If you only use `@WithMockUser`, the test proves an authenticated user can access it, not that an anonymous visitor can too.

Do not confuse `permitAll()` with excluding requests from the entire filter chain via `WebSecurityCustomizer#ignoring`. In most HTTP cases, keeping the request inside the security chain and granting `permitAll` preserves Spring Security's general protections. If the application uses multiple `SecurityFilterChain` beans with different `securityMatcher` configurations, verify that the request enters the intended chain before concluding that `permitAll` is the rule in effect.

**Common cases:** `GET /login`, static images/CSS/JavaScript, public documentation, or a health endpoint can be open to anonymous users. However, `/actuator/health`, administrative endpoints, and all of `/api/**` should not be assumed public merely from their path names; access permissions must come from actual system requirements.

## 5. `authenticated()`: Identity Required, No Special Role Yet

The `authenticated()` rule only requires that the principal be considered **authenticated**. Anyone holding `ROLE_USER`, `ROLE_ADMIN`, or another set of authorities can proceed once their Authentication has been accepted. Conversely, an anonymous principal placed in the context by Spring Security does **not** count as logged in for this rule.

Other DSL options include:

| Rule | Intended meaning |
| --- | --- |
| `authenticated()` | Accepts authenticated users in general |
| `fullyAuthenticated()` | Requires full authentication, not merely remember-me |
| `rememberMe()` | Identifies remember-me authentication if the application uses that mechanism |
| `anonymous()` | Allows only an anonymous principal; different from a public resource open to everyone |
| `permitAll()` | Allows both anonymous and authenticated users at the URL authorization step |

For example, a profile endpoint `GET /api/me` fits `authenticated()` if **every** valid account is allowed to view its own profile. Even so, when loading the profile from the database, the server must use the trusted identifier from `Authentication`; never accept a client-supplied `userId` parameter as proof of ownership.

If the endpoint is `GET /api/users/{id}`, `authenticated()` is usually **not enough**: an authenticated user could pass someone else's ID. In that case, you must also enforce ownership, tenant, or administrative checks at the appropriate layer.

## 6. `hasRole()` and `hasAuthority()`: Authority-Protected Resources

Being logged in does not mean being permitted to perform every operation. Spring Security stores a collection of `GrantedAuthority` instances in `Authentication` and checks the required conditions.

| Rule declaration | Required authority | Appropriate use case |
| --- | --- | --- |
| `hasRole("ADMIN")` | `ROLE_ADMIN` | Pages/endpoints restricted to administrators |
| `hasAnyRole("USER", "ADMIN")` | `ROLE_USER` **or** `ROLE_ADMIN` | Features for a group of roles |
| `hasAuthority("SCOPE_reports.read")` | Exactly `SCOPE_reports.read` | APIs requiring the OAuth2 report-reading scope |
| `hasAnyAuthority("orders.read", "orders.admin")` | Either of the listed strings | Fine-grained authorization by application authority |

By default, `hasRole("ADMIN")` looks for an authority prefixed with `ROLE_`; do not write `hasRole("ROLE_ADMIN")` under the default prefix configuration. `hasAuthority(...)` compares the authority value directly without adding a prefix. Role policies and scope policies are two separate authorization axes: an admin account does not automatically have `SCOPE_reports.read` unless the application grants or maps that authority.

Do not assume that having `reports.write` implies `reports.read`. If business logic requires inclusive or hierarchical permissions, configure them explicitly using an authorization manager, role hierarchy, or permission service, and write dedicated tests for that rule.

## 7. Building an Identity and Expectation Matrix

We use four request groups:

- **Anonymous:** sends no authentication credentials.
- **User:** authenticated, has `ROLE_USER`.
- **Admin:** authenticated, has `ROLE_ADMIN` but does not have the report scope.
- **Report reader:** authenticated, has `SCOPE_reports.read` but does not have `ROLE_ADMIN`.

With HTTP Basic and the controller from section 3, the expected matrix is:

| Request | Anonymous | User | Admin | Report reader |
| --- | ---: | ---: | ---: | ---: |
| `GET /public/catalog` | `200` | `200` | `200` | `200` |
| `GET /api/me` | `401` | `200` | `200` | `200` |
| `PATCH /api/me` | `401` | `204` | `204` | `204` |
| `GET /api/reports` | `401` | `403` | `403` | `200` |
| `DELETE /api/users/42` | `401` | `403` | `204` | `403` |

**Mandatory condition when reading the `PATCH` and `DELETE` rows:** every request in those two rows carries a **valid CSRF token**. If you omit the token with CSRF enabled, write requests can receive `403` **before** Spring Security evaluates roles or authentication requirements. A negative test that asserts `403` while forgetting CSRF can easily pass for the wrong reason.

Each row is a *security contract*. Test names should express the behavior being proved, such as `anonymousCannotReadProfile`, `ordinaryUserCannotReadReports`, or `reportReaderCanReadReports`. For endpoints with real data or side effects, also verify that rejected requests **do not** return sensitive content and **do not** modify data.

## 8. Testing Servlet Applications with MockMvc and spring-security-test

To use `@WithMockUser`, `user()`, `anonymous()`, `csrf()`, and `jwt()`, the project needs the `spring-security-test` dependency in test scope:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Spring Boot, `@WebMvcTest` creates an MVC test slice, and `@Import` adds the security configuration under test:

```java
@WebMvcTest(AccessController.class)
@Import(AccessSecurityConfig.class)
class AccessAuthorizationMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCanReadPublicCatalog() throws Exception {
        mvc.perform(get("/public/catalog"))
           .andExpect(status().isOk())
           .andExpect(content().string("public-catalog"));
    }

    @Test
    void anonymousCannotReadMyProfile() throws Exception {
        mvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void loggedInUserCanReadOwnProfile() throws Exception {
        mvc.perform(get("/api/me"))
           .andExpect(status().isOk())
           .andExpect(content().string("alice"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void ordinaryUserCannotReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminWithoutScopeStillCannotReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void userWithReportScopeCanReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isOk())
           .andExpect(content().string("protected-report"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void ordinaryUserCannotDeleteAccountEvenWithCsrf() throws Exception {
        mvc.perform(delete("/api/users/42").with(csrf()))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanDeleteAccountWithCsrf() throws Exception {
        mvc.perform(delete("/api/users/42").with(csrf()))
           .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(roles = "USER")
    void loggedInUserCanUpdateProfileWithCsrf() throws Exception {
        mvc.perform(patch("/api/me").with(csrf()))
           .andExpect(status().isNoContent());
    }
}
```

Appropriate static imports are needed from `MockMvcRequestBuilders` (`get`, `patch`, `delete`), `MockMvcResultMatchers` (`status`, `content`), and `SecurityMockMvcRequestPostProcessors` (`csrf`). The test classes use JUnit Jupiter (`@Test`), Spring Boot Test (`@WebMvcTest`), and Spring Security Test (`@WithMockUser`). If the application's controller has other dependencies, mock or import them according to the test slice boundaries.

When using `@AutoConfigureMockMvc` in a full context, or `@WebMvcTest` with security filters configured, requests pass through the filter chain. If you build `MockMvcBuilders` manually, apply `springSecurity()` to the builder; otherwise tests may bypass security and produce misleading results.

### Creating Per-Request Identities

`@WithMockUser` configures the identity at the test method level. When a single method needs to compare multiple identities, use request post-processors so each request has an independent context:

```java
@Test
void sameEndpointWithDifferentIdentities() throws Exception {
    mvc.perform(get("/api/reports").with(anonymous()))
       .andExpect(status().isUnauthorized());

    mvc.perform(get("/api/reports").with(user("alice").roles("USER")))
       .andExpect(status().isForbidden());

    mvc.perform(get("/api/reports").with(
            user("reader").authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());
}
```

These processors create a simulated principal in the request; they do not send real credentials to the authentication mechanism. For tests that verify HTTP Basic authentication, provide an appropriate `UserDetailsService` and send `httpBasic("alice", "password")` to pass through `BasicAuthenticationFilter`. For JWT, similarly distinguish a test using `jwt()` from a test sending a Bearer token through the real decoder.

## 9. Testing CSRF Separately to Avoid Wrong Conclusions

CSRF is enabled by default in the example Servlet configuration. A `GET` request normally does not require CSRF; `POST`, `PUT`, `PATCH`, and `DELETE` requests normally require a valid token if CSRF applies to that path. `permitAll` or `authenticated` **does not disable CSRF**.

```java
@Test
@WithMockUser(roles = "ADMIN")
void missingCsrfBlocksDeletionEvenForAdmin() throws Exception {
    mvc.perform(delete("/api/users/42"))
       .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void invalidCsrfAlsoBlocksDeletion() throws Exception {
    mvc.perform(delete("/api/users/42").with(csrf().useInvalidToken()))
       .andExpect(status().isForbidden());
}

@Test
void anonymousWithCsrfStillNeedsAuthentication() throws Exception {
    mvc.perform(patch("/api/me").with(csrf()))
       .andExpect(status().isUnauthorized());
}
```

Separating the two test steps helps pinpoint the cause:

1. **Test authorization:** send a valid CSRF token when needed, varying only identity and authorities.
2. **Test CSRF:** keep an authorized identity, and test valid token, missing token, and invalid token in turn.

A pure Bearer-token API that does not use session cookies may be configured to omit CSRF on the appropriate endpoints. In that case, follow the **actual deployed CSRF policy**; do not impose the CSRF expectations of this HTTP Basic/session example on every Resource Server.

## 10. Running on WebFlux: Same Idea, Different Tools

Reactive applications use `SecurityWebFilterChain` and `authorizeExchange`. An equivalent policy can be written as:

```java
@Configuration
class ReactiveAccessSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/public/catalog").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(HttpMethod.DELETE, "/api/users/{id}")
                    .hasRole("ADMIN")
                .pathMatchers(HttpMethod.GET, "/api/me").authenticated()
                .pathMatchers(HttpMethod.PATCH, "/api/me").authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Suppose the application has a `ReactiveAccessController` providing the corresponding endpoints. With Spring Boot you can use `@WebFluxTest` and `WebTestClient`:

```java
@WebFluxTest(ReactiveAccessController.class)
@Import(ReactiveAccessSecurityConfig.class)
class ReactiveAccessAuthorizationTest {
    @Autowired WebTestClient client;

    @Test
    void publicCatalogAllowsAnonymous() {
        client.get().uri("/public/catalog")
              .exchange().expectStatus().isOk();
    }

    @Test
    void anonymousCannotReadProfile() {
        client.get().uri("/api/me")
              .exchange().expectStatus().isUnauthorized();
    }

    @Test
    void anyAuthenticatedUserCanReadProfile() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .get().uri("/api/me")
              .exchange().expectStatus().isOk();
    }

    @Test
    void userWithoutReportScopeIsForbidden() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .get().uri("/api/reports")
              .exchange().expectStatus().isForbidden();
    }

    @Test
    void userWithReportScopeCanReadReports() {
        client.mutateWith(mockUser("reader").authorities(
                  new SimpleGrantedAuthority("SCOPE_reports.read")))
              .get().uri("/api/reports")
              .exchange().expectStatus().isOk();
    }

    @Test
    void adminCanDeleteWithCsrf() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .mutateWith(csrf())
              .delete().uri("/api/users/42")
              .exchange().expectStatus().isNoContent();
    }
}
```

In WebFlux, `mockUser()` and `csrf()` come from `SecurityMockServerConfigurers`; in Servlet, `user()` and `csrf()` come from `SecurityMockMvcRequestPostProcessors`. They serve the same purpose but belong to two different APIs.

If you configure `WebTestClient` manually with a builder, make sure the test client is actually bound to the application and integrated with `springSecurity()`. In WebFlux, authentication/security context must also flow properly through the **Reactor Context**; do not rely on Servlet's `ThreadLocal`-based `SecurityContextHolder` to infer identity in a reactive pipeline.

## 11. JWT, OAuth2, and OIDC: Token Authorities Differ from Login Roles

An **OAuth2 Resource Server** typically receives a Bearer access token. After a JWT is validated, Spring Security can convert the token's scopes into authorities prefixed with `SCOPE_`. For example, the scope `reports.read` corresponds to the authority `SCOPE_reports.read` in the common default configuration.

The authorization part of the example remains the same:

```java
.requestMatchers(HttpMethod.GET, "/api/reports")
    .hasAuthority("SCOPE_reports.read")
```

However, the runtime authentication mechanism must be configured appropriately, such as `oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))` and a corresponding `JwtDecoder`. Tests for **authorization once a principal exists** can use `jwt()` in MockMvc:

```java
@Test
void jwtWithReportAuthorityCanReadReports() throws Exception {
    mvc.perform(get("/api/reports").with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());
}

@Test
void jwtWithoutReportAuthorityIsForbidden() throws Exception {
    mvc.perform(get("/api/reports").with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read"))))
       .andExpect(status().isForbidden());
}
```

With Reactive:

```java
client.mutateWith(mockJwt().authorities(
          new SimpleGrantedAuthority("SCOPE_reports.read")))
      .get().uri("/api/reports")
      .exchange().expectStatus().isOk();
```

`jwt()` and `mockJwt()` create an Authentication to **simulate a principal that has already passed authentication**. They do not prove that expired JWTs are rejected, signatures are verified correctly, issuer/audience are valid, or the decoder maps claims to authorities properly in a real HTTP request. Those aspects must be tested separately through the Resource Server configuration and appropriate decoder.

For browser-based **OAuth2 Login** and **OIDC Login**, the helpers `oauth2Login()`, `oidcLogin()` (Servlet) or `mockOAuth2Login()`, `mockOidcLogin()` (Reactive) create a logged-in principal. These principals differ from a Resource Server Bearer access token. Choose the simulation tool based on **the authentication mechanism the endpoint actually uses**, and test the roles/authorities/claims that the policy reads rather than merely checking that an identity exists.

### Matrix When Using a Bearer Token

If you switch the reports endpoint to a Resource Server and keep the `SCOPE_reports.read` rule:

| Request | Typical expectation | What must be verified |
| --- | --- | --- |
| No Bearer token | `401` | Entry point requiring authentication |
| Valid Bearer token missing scope | `403` | Authority rule |
| Valid Bearer token with report-reading scope | `200` | Access permitted |
| Expired token, invalid signature, invalid issuer | `401` | Decoder and **real** authentication flow |

The exact outcome also depends on exception handling and how the application configures the Resource Server. Never write an invalid-token test using only `jwt()` and conclude that signature or expiration validation has been verified.

## 12. Notes on Ownership and Test Boundaries

The three URL access levels cannot answer every business requirement. For example, `GET /api/me` may only need `authenticated()` because it always reads from the request's identity. But for `GET /api/users/42` or `PATCH /api/documents/17`, the condition is usually **the resource owner or an administrator**.

A common approach is applying method security at the service layer:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig { }

@Service
class DocumentService {
    @PreAuthorize("hasRole('ADMIN') or @documentPermission.canRead(#id, authentication.name)")
    public DocumentDto getDocument(long id) {
        return loadDocument(id);
    }
}
```

The example assumes a `documentPermission` bean implemented to check ownership against trusted server-side data. To verify this policy, tests must actually pass through the Spring-managed service with method security enabled. If `@WebMvcTest` mocks `DocumentService`, `@PreAuthorize` on the service may never execute at all; the test only proves URL permissions, not ownership.

Similarly, there may be multiple `SecurityFilterChain`/`SecurityWebFilterChain` beans serving different areas, such as web sessions and API tokens. `securityMatcher` selects which chain applies; `requestMatchers`/`pathMatchers` inside the chain select the policy for the request. Confusing these two layers can result in syntactically valid rules that never actually protect the endpoint.

## 13. Quick Diagnosis When a Test Case Gives the Wrong Result

| Symptom | First cause to check | How to isolate |
| --- | --- | --- |
| Anonymous accessing a protected resource still gets `200` | Test does not attach security filters, or a matcher grants `permitAll` too broadly | Inspect `MockMvc`/`WebTestClient` setup and matcher order |
| Anonymous gets `302` instead of `401` | Application uses form login | Verify `Location` points to login, or configure the API mechanism under test |
| `USER` can read an admin endpoint | `authenticated` or `/api/**` matcher runs before `hasRole` | Move the specific authority rule earlier and re-run the negative case |
| Admin gets `403` on a scope-protected endpoint | Has `ROLE_ADMIN` but lacks `SCOPE_reports.read` | Inspect all GrantedAuthorities on the principal |
| Admin sends `DELETE` and gets `403` | Missing/invalid CSRF or missing role | Send valid CSRF first, then vary only the role |
| Anonymous sends `POST` without CSRF and gets `403` | CSRF filter rejects before authentication | Send valid CSRF to test the `401` expectation |
| HTTP test returns `200` despite wrong ownership | Real service is mocked, or method security is not enabled | Test the real service/proxy and actual ownership data |
| Mock JWT is accepted but real token is rejected | Mock fixture bypasses decoder, signature, issuer, audience, or scope mapping | Write an integration test through the real Resource Server |

Do not change an expected `401` to `403` just to make a test green. Determine whether the request is failing at **authentication**, **CSRF**, **URL authorization**, **business authorization**, or **routing**. Each step requires an intentional test.

## 14. Practice Exercise: Classify Resources and Write Negative Tests

A course management service exposes these endpoints:

| Endpoint | Required policy |
| --- | --- |
| `GET /courses` | Public |
| `GET /students/me` | Any authenticated user |
| `POST /enrollments` | Authenticated user; CSRF matching configuration |
| `GET /admin/enrollments` | Role `ADMIN` |
| `GET /api/analytics` | Authority `SCOPE_analytics.read` |

Practice tasks:

1. Write exact `requestMatchers` or `pathMatchers` by method and URL, ending with `denyAll` for requests outside the policy.
2. Build a matrix for anonymous, `ROLE_STUDENT`, `ROLE_ADMIN`, and a principal with only `SCOPE_analytics.read`; record expected status codes according to the chosen authentication mechanism.
3. Write at least one test where anonymous accesses `/courses` successfully and one where anonymous accessing `/students/me` is challenged for authentication.
4. Verify that `ROLE_STUDENT` is denied `/admin/enrollments` while `ROLE_ADMIN` is permitted; verify that only a principal with `SCOPE_analytics.read` can access `/api/analytics`.
5. For `POST /enrollments`, separate authorization and CSRF tests: send a valid token to verify an authenticated user; then test missing/invalid tokens with an already-authorized principal.

**Completion criteria:** every resource is classified according to its exact policy, negative tests fail for the **right reason**, the test client actually passes through the security chain, and no path/method is accidentally opened by a broad matcher. Once these cases are complete, you have a foundation to extend the matrix to resource ownership, tenants, JWT scopes, and specialized business permissions.
