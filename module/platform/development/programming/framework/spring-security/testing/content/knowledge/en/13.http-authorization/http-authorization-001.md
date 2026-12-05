# Endpoint, HTTP Method, and Identity Matrix

## 1. From Authorization Rules to a Test Contract

In a Spring Security application, the question "is the user logged in?" is only one part of HTTP authorization. The same URL might allow `GET` while denying `DELETE`; the same method might allow an administrator while denying a regular user; the same user might be allowed to read their own resource while being forbidden from reading someone else's.

An **HTTP authorization matrix** expresses those conditions as concrete test cases:

> **HTTP method + path + identity/authorities + request conditions → expected outcome.**

Here, "identity" includes anonymous or authenticated status, roles (`ROLE_USER`, `ROLE_ADMIN`), authorities such as `SCOPE_orders.read`, and, when needed, the relationship between the user and the resource. "Request conditions" can include a CSRF token, authentication type, input data, or resource state.

After this lesson, you will be able to:

- Translate `authorizeHttpRequests` (Servlet) or `authorizeExchange` (Reactive) policies into a matrix of positive and negative test cases.
- Verify access permissions using `MockMvc`, `spring-security-test`, `@WithMockUser`, and `WebTestClient` without opening a real HTTP port.
- Distinguish authentication errors `401`, authorization errors `403`, login redirects, and routing errors `404`/`405`.
- Test state-changing requests with CSRF and simulate JWT/OAuth2/OIDC identities matching the application's security model.
- Detect commonly overlooked vulnerabilities: missing HTTP methods in the matrix, checking the wrong role/authority, resource ownership, and matcher ordering.

## 2. Designing a Matrix for an Orders API

Suppose the API has the following policy:

1. `GET /public/health` is public.
2. `GET /api/orders` and `GET /api/orders/{id}` are for `USER` or `ADMIN`.
3. `POST /api/orders` is for `USER` or `ADMIN`.
4. `DELETE /api/orders/{id}` and `GET /api/reports` are for `ADMIN` only.
5. All other requests are denied according to the security policy.

To predict HTTP status codes consistently, this example uses **HTTP Basic** for the API, keeps **default CSRF** enabled, and assumes the controller actually exists and returns the success codes listed in the table. If the application uses form login, an anonymous user may receive a `302` redirect to the login page instead of `401`. If an endpoint has no handler, the result from the MVC/WebFlux layer can also be `404` or `405` after the request passes through the security layer.

| HTTP method | Endpoint | Anonymous | `ROLE_USER` | `ROLE_ADMIN` | Condition |
| --- | --- | ---: | ---: | ---: | --- |
| `GET` | `/public/health` | `200` | `200` | `200` | Public |
| `GET` | `/api/orders` | `401` | `200` | `200` | No CSRF required |
| `GET` | `/api/orders/42` | `401` | `200` | `200` | Ownership not yet checked |
| `POST` | `/api/orders` | `401` | `201` | `201` | Sends **valid CSRF token** |
| `DELETE` | `/api/orders/42` | `401` | `403` | `204` | Sends **valid CSRF token** |
| `GET` | `/api/reports` | `401` | `403` | `200` | Administrator only |

Read a cell in the table as a test statement: **"When `ROLE_USER` calls `DELETE /api/orders/42` with a valid CSRF token, the server must return `403`"**. For sensitive endpoints, you should test at least one permitted principal, one forbidden principal, and an unauthenticated caller. Keep other conditions such as CSRF identical when comparing identities.

The scope of this matrix covers only **URL/method-level authorization**. It cannot yet verify that the user owns order `42`. Ownership requires additional policies at the service or data-query layer, which is tested separately in section 7.

## 3. Corresponding Servlet Configuration

For a Servlet application using Spring MVC, the policy can be implemented with a `SecurityFilterChain`:

```java
@Configuration
class HttpSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports").hasRole("ADMIN")
                .requestMatchers(HttpMethod.DELETE, "/api/orders/{id}").hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAnyRole("USER", "ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/orders", "/api/orders/{id}")
                    .hasAnyRole("USER", "ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build(); // CSRF remains enabled by default
    }
}
```

Matchers are evaluated **in declaration order**, and the first matching rule decides the permission. If you declare an overly broad matcher such as `requestMatchers("/api/**").authenticated()` before an `ADMIN`-only matcher, the later rule might never be evaluated. Put specific matchers first, end with an explicit default rule, and test overlapping URLs.

`hasRole("ADMIN")` checks the actual authority **`ROLE_ADMIN`**; `hasAuthority("SCOPE_orders.read")` checks the exact string **`SCOPE_orders.read`**. Do not add the `ROLE_` prefix to the argument of `hasRole`. The configuration and the simulated identity must use the same authority model for the test to be meaningful.

To provide a controller that returns the exact success status codes in the table, the following minimal example does not depend on a database:

```java
@RestController
class DemoController {
    @GetMapping("/public/health")
    String health() { return "ok"; }

    @GetMapping("/api/orders")
    List<String> orders() { return List.of("order-42"); }

    @GetMapping("/api/orders/{id}")
    String order(@PathVariable String id) { return "order-" + id; }

    @PostMapping("/api/orders")
    ResponseEntity<Void> create() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }

    @DeleteMapping("/api/orders/{id}")
    ResponseEntity<Void> delete(@PathVariable String id) {
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/api/reports")
    String report() { return "restricted-report"; }
}
```

This example intentionally verifies only the HTTP gate. In a real application, the controller, business logic, database, and ownership rules must be tested at their appropriate levels.

## 4. Testing the Permission Table with MockMvc and `@WithMockUser`

Add the **`spring-security-test`** dependency to test scope, along with Spring Boot Test/JUnit Jupiter if the project uses Spring Boot. With Maven, you can declare:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

`@WebMvcTest` creates an MVC slice; `@Import(HttpSecurityConfig.class)` brings the security configuration under test into the context. When using Spring Boot's `@WebMvcTest`/`@AutoConfigureMockMvc` with security configured, `MockMvc` has the filter chain attached. If you build `MockMvc` manually with `MockMvcBuilders`, you need to integrate `springSecurity()` so tests actually pass through Spring Security.

```java
@WebMvcTest(DemoController.class)
@Import(HttpSecurityConfig.class)
class OrderAuthorizationMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCanGetPublicHealth() throws Exception {
        mvc.perform(get("/public/health"))
           .andExpect(status().isOk());
    }

    @Test
    void anonymousCannotReadOrders() throws Exception {
        mvc.perform(get("/api/orders"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "USER")
    void userCanReadOrders() throws Exception {
        mvc.perform(get("/api/orders"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void userCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAdminReport() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void userCanCreateWithCsrf() throws Exception {
        mvc.perform(post("/api/orders").with(csrf()))
           .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanDeleteWithCsrf() throws Exception {
        mvc.perform(delete("/api/orders/42").with(csrf()))
           .andExpect(status().isNoContent());
    }
}
```

The Java examples omit `import` statements for readability. Notable imports are `org.springframework.security.test.context.support.WithMockUser`, `org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf`, and the static methods `get`, `post`, `delete`, and `status` from `MockMvcRequestBuilders`/`MockMvcResultMatchers`.

`@WithMockUser(roles = "USER")` places a simulated `Authentication` with `ROLE_USER` into the test's `SecurityContext`. It is suitable for verifying authorization, but it **does not prove** that the login endpoint, password verification, Basic header, or JWT verifier works. If you want to test the actual HTTP Basic authentication path, create a test account in `UserDetailsService` and send `httpBasic("username", "password")`; then the authentication step itself is also within the test scope.

## 5. Turning the Matrix into a Parameterized Test

As the number of endpoints grows, writing a separate test method for every cell in the table becomes hard to maintain. You can represent each case as data and use `@ParameterizedTest`; that way, adding a role, HTTP method, or endpoint only requires adding one row.

```java
@ParameterizedTest(name = "{index}: {0}")
@MethodSource("authorizationCases")
void authorizationMatrix(
        String label, HttpMethod method, String path,
        String role, boolean includeCsrf, int expectedStatus) throws Exception {

    MockHttpServletRequestBuilder request;
    if (HttpMethod.GET.equals(method)) {
        request = get(path);
    } else if (HttpMethod.POST.equals(method)) {
        request = post(path);
    } else if (HttpMethod.DELETE.equals(method)) {
        request = delete(path);
    } else {
        throw new IllegalArgumentException("Unexpected method: " + method);
    }

    if (role == null) {
        request.with(anonymous());
    } else {
        request.with(user("tester").roles(role));
    }
    if (includeCsrf) request.with(csrf());

    mvc.perform(request).andExpect(status().is(expectedStatus));
}

static Stream<Arguments> authorizationCases() {
    return Stream.of(
        arguments("public / anonymous", GET, "/public/health", null, false, 200),
        arguments("orders / anonymous", GET, "/api/orders", null, false, 401),
        arguments("orders / user", GET, "/api/orders", "USER", false, 200),
        arguments("reports / user", GET, "/api/reports", "USER", false, 403),
        arguments("reports / admin", GET, "/api/reports", "ADMIN", false, 200),
        arguments("create / anonymous", POST, "/api/orders", null, true, 401),
        arguments("create / user", POST, "/api/orders", "USER", true, 201),
        arguments("delete / user", DELETE, "/api/orders/42", "USER", true, 403),
        arguments("delete / admin", DELETE, "/api/orders/42", "ADMIN", true, 204)
    );
}
```

Place this snippet in a test class with `@Autowired MockMvc mvc` as in section 4 and use the corresponding static imports: `arguments`, `GET`, `POST`, `DELETE`, `user`, `anonymous`, `csrf`. Branching with `HttpMethod.GET.equals(method)` is compatible with Spring Framework versions where `HttpMethod` is a class rather than an enum.

A good data-driven test should clearly record the **case name**, **identity**, **CSRF**, and **expected status code**. When it fails, the case name tells you exactly which part of the authorization contract was broken.

## 6. Distinguishing Authentication, Authorization, and CSRF Errors

Common status codes are not interchangeable:

| Outcome | Meaning to verify | Example |
| --- | --- | --- |
| `200`/`201`/`204` | Request is accepted and handler succeeds | `ADMIN` deletes an order and returns `204` |
| `401 Unauthorized` | Authentication is required or invalid; usually includes a challenge per the configured mechanism | Anonymous calls an API protected by HTTP Basic |
| `403 Forbidden` | Identity is present but lacks authority; **or** the request failed another protection layer such as CSRF | `USER` calls an `ADMIN`-only API |
| `302 Found` | Redirect to the login page in a form-login application | Anonymous accesses a page requiring login |
| `404 Not Found` | No matching handler/resource (or the application intentionally hides it) | Calling a wrong URL after passing security |
| `405 Method Not Allowed` | Path has a handler but does not support that HTTP method, if security lets the request proceed | Calling `PATCH` on a controller that only declares `GET` |

**CSRF is a very common source of confusion.** With the Servlet configuration above, CSRF is enabled by default; `POST`, `PUT`, `PATCH`, and `DELETE` normally require a valid token. `CsrfFilter` can return `403` **before** authorization checks run, causing an anonymous case expecting `401` on a write request to fail for the wrong reason.

```java
@Test
@WithMockUser(roles = "ADMIN")
void csrfIsRequiredForDelete() throws Exception {
    mvc.perform(delete("/api/orders/42"))
       .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void invalidCsrfIsRejected() throws Exception {
    mvc.perform(delete("/api/orders/42").with(csrf().useInvalidToken()))
       .andExpect(status().isForbidden());
}

@Test
void anonymousWithValidCsrfStillNeedsAuthentication() throws Exception {
    mvc.perform(post("/api/orders").with(csrf()))
       .andExpect(status().isUnauthorized());
}
```

Rule for separating tests: when testing **permissions**, provide a valid CSRF token so the result reflects the authorization policy; when testing **CSRF**, keep a permitted identity and vary only the token state. For completely stateless bearer-token APIs, the project team may intentionally disable CSRF for the appropriate endpoints; if so, the matrix must reflect the actual configuration rather than assuming every `POST` needs a token.

## 7. Resource-Based Authorization: Roles Are Not Enough

`GET /api/orders/42` allows `ROLE_USER` past the HTTP layer, but it still cannot answer whether the user owns order `42`. If the business requirement states "only the order owner or an administrator may read it", an additional check is needed at the service layer, for example:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig { }

@Service
class OrderService {
    @PreAuthorize("hasRole('ADMIN') or @orderPermission.isOwner(#id, authentication.name)")
    public OrderDto findById(long id) {
        return loadOrder(id);
    }
}
```

Here, `orderPermission.isOwner` is an application-provided bean that checks ownership **against trusted server-side data**. Never use a client-supplied `ownerId` in the request as proof of ownership.

Expand the table with two identities that both have `ROLE_USER`:

| HTTP method and resource | `alice` (owner) | `bob` (non-owner) | `ADMIN` |
| --- | ---: | ---: | ---: |
| `GET /api/orders/42` | `200` | `403` | `200` |

These values hold only when `OrderService` is actually invoked through a proxy with method security enabled and `orderPermission` returns results matching the fixture. If you use `@WebMvcTest` and mock the entire `OrderService`, `@PreAuthorize` on the service might not run: a green MVC test **does not prove** ownership enforcement. For this flow, write an integration test with the real service or test method security separately, while also verifying the response/body and corresponding side effects.

## 8. Applying to Reactive Applications with WebTestClient

In a WebFlux application, the interception point is `SecurityWebFilterChain` and the `authorizeExchange` DSL. Use `WebTestClient` together with support from `spring-security-test` to verify both allowed and forbidden cases.

```java
@Configuration
class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers(HttpMethod.GET, "/public/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports").hasRole("ADMIN")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAnyRole("USER", "ADMIN")
                .pathMatchers(HttpMethod.GET, "/api/orders")
                    .hasAnyRole("USER", "ADMIN")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Suppose there is a Reactive controller returning `Mono<String>` at `/api/orders` and `/api/reports`, plus a `POST /api/orders` endpoint returning `201`:

```java
@WebFluxTest(ReactiveOrderController.class)
@Import(ReactiveSecurityConfig.class)
class ReactiveAuthorizationTest {
    @Autowired WebTestClient client;

    @Test
    void anonymousCannotReadOrders() {
        client.get().uri("/api/orders")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void userCanReadOrders() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .get().uri("/api/orders")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void userCannotReadAdminReport() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void userCanCreateWithCsrf() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .mutateWith(csrf())
              .post().uri("/api/orders")
              .exchange()
              .expectStatus().isCreated();
    }
}
```

In this example, `mockUser` and `csrf` are static methods of `SecurityMockServerConfigurers`. In independent tests, call `client.mutateWith(...)` to create a client for that test case's identity; avoid attaching a shared user that accidentally makes an "anonymous" test authenticated. If you bind `WebTestClient` manually without a Spring Boot test application configuration, you must apply WebFlux's `springSecurity()` integration so the security filter chain executes.

**Servlet and Reactive share the same matrix idea, but do not share the same request-mocking utilities**: Servlet uses `SecurityMockMvcRequestPostProcessors` such as `user()`, `jwt()`, and `csrf()`; Reactive uses `SecurityMockServerConfigurers` such as `mockUser()`, `mockJwt()`, and `csrf()`.

## 9. Matrix When Using JWT, OAuth2, or OIDC

In applications using OAuth2 Resource Server, permissions are often tied to the access token's **scope**. For example, the policy for reading orders is:

```java
.requestMatchers(HttpMethod.GET, "/api/orders")
    .hasAuthority("SCOPE_orders.read")
```

In that case, the table needs to distinguish a token without the scope, a token with the scope, and a request with no token; test each case against the actual Resource Server configuration:

| Identity/token | `GET /api/orders` | Meaning |
| --- | ---: | --- |
| No access token | `401` | Unauthenticated |
| Valid JWT missing `orders.read` | `403` | Authenticated, missing authority |
| Valid JWT with `orders.read` | `200` | Permitted |
| Expired JWT or invalid signature | `401` | Token fails real authentication verification |

In Servlet **authorization** tests, `jwt()` simulates a `JwtAuthenticationToken` without needing to send a signed JWT:

```java
mvc.perform(get("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
   .andExpect(status().isOk());

mvc.perform(get("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_profile"))))
   .andExpect(status().isForbidden());
```

In WebFlux, use `mockJwt()` correspondingly:

```java
client.mutateWith(mockJwt().authorities(
          new SimpleGrantedAuthority("SCOPE_orders.read")))
      .get().uri("/api/orders")
      .exchange()
      .expectStatus().isOk();
```

`jwt()`/`mockJwt()` test **authorization rules after an identity already exists**. They do not verify signature, expiration, issuer, audience, or the real behavior of `JwtDecoder`/Reactive JWT decoder. To test invalid tokens or a missing bearer header, requests must go through the real Resource Server mechanism with an appropriately configured decoder or a mocked decoder per case; in slice tests, ensure the decoder bean required by the configuration is present.

For **OAuth2 Login** or **OpenID Connect login** (users logging in via a browser), Servlet provides the `oauth2Login()` and `oidcLogin()` processors, while WebFlux provides `mockOAuth2Login()` and `mockOidcLogin()`. They create a logged-in principal for the test. They are not equivalent to a Resource Server bearer access token: choose the simulator that matches the mechanism your application uses. If an endpoint inspects custom claims, groups, tenants, or authorities, specify them explicitly in the fixture and test missing-claim/missing-authority cases as well.

## 10. Expanding the Matrix to Find Real Authorization Bugs

The basic matrix is a starting point. Before considering a group of endpoints protected, consider the following dimensions:

| Dimension to cover | Test cases to include | Bugs commonly caught |
| --- | --- | --- |
| **HTTP method** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` depending on the API | Allowing reads while forgetting to block deletes/updates; overly broad configuration |
| **Role/authority** | Anonymous, USER, ADMIN, missing scope, wrong scope | Mismatched `hasRole`/`hasAuthority`; over-privileged access |
| **Path** | Collection, individual ID, nested path, unknown path | Missed matchers, overly broad patterns, wrong matcher order |
| **Ownership and tenant** | Same tenant/different tenant; own resource/another's resource | IDOR: reading or modifying resources not owned by the caller |
| **Authentication type** | Basic, session, Bearer JWT, or OIDC per application | Confusing a mock principal with real authentication |
| **CSRF** | Valid, missing, invalid token on write methods | Mistaking a CSRF `403` for a successful role check |
| **Response data** | Status and body; no data leakage when denied | Checking only the status code while missing information leaks |

For CORS, an `OPTIONS` preflight containing `Origin` and `Access-Control-Request-Method` should be tested against the actual CORS configuration; do not equate it with an arbitrary `OPTIONS` request. If there are multiple `SecurityFilterChain`/`SecurityWebFilterChain` beans, verify that the request selects the **right chain** before evaluating permissions; a matcher on another chain will not protect the request as expected.

For endpoints with side effects, when expecting `401`/`403` you should also verify that the business action **did not execute**: no order created, no data deleted, no event published. For endpoints returning personal data, also check the scope of returned data. Correct security means **denying unauthorized actions and preventing side effects**, not merely returning a convenient status code.

## 11. Diagnosing a Failing Test Case

When a cell in the matrix does not match the expected result, check in order:

1. **Did it pass through the security filter chain?** If using `MockMvcBuilders` or binding `WebTestClient` manually, verify that Spring Security is attached to the test setup.
2. **Which matcher did the request match?** Check the HTTP method, pattern, matcher order, and selected chain. Verify the endpoint is actually mapped by a controller.
3. **What authorities does the principal have?** `roles = "ADMIN"` generates `ROLE_ADMIN`; JWT scopes usually map to `SCOPE_...`; custom claims become authorities only when a converter processes them.
4. **Did an earlier filter reject it before authorization?** In particular, check CSRF on write methods, or redirects caused by form login.
5. **At which layer is the permission enforced?** URL matchers do not replace `@PreAuthorize`, ownership rules, tenant checks, or database checks. A mocked service can remove the very protection you need to prove.
6. **Does the status reflect the right error?** `401` requires an appropriate entry point; `403` can stem from missing authority or CSRF; `404`/`405` relate to routing once the request passes security.

Do not immediately "fix" a failing test by changing `403` to `401` just to match the current behavior. First determine **why** the server returned that code, then decide whether the bug lies in the policy, the fixture, the authentication setup, or the test expectation.

## 12. Consolidation Practice Exercise

Add `PATCH /api/orders/{id}` with the requirement: only the order owner or an administrator may update it; the request requires CSRF if the application uses CSRF protection. Proceed in order:

1. Write the table for anonymous, owner `alice`, another user `bob`, `ADMIN`, and two CSRF states (valid/missing).
2. Write the URL configuration requiring authentication/roles, then enforce the ownership check at the service layer with `@EnableMethodSecurity` or an equivalent mechanism.
3. Add `MockMvc` or `WebTestClient` tests for both permitted and denied cases; for denied cases, verify that the order data remains unchanged.
4. If switching to a JWT Resource Server, replace the role column with the appropriate scope/claim combinations and add tests where invalid tokens are genuinely rejected.

**Completion criteria:** every row of the table has a test case running through real security at the level under test, returning the expected response, negative cases produce no side effects, and conditions such as CSRF or ownership are verified independently to pinpoint the exact cause of denial.
