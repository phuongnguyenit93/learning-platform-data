# Same Path, Different HTTP Methods Can Have Different Policies

## 1. One URL Does Not Imply One Single Permission

In a REST API, the same resource can support multiple actions. For the path `/api/orders/42`:

- `GET` reads the order information.
- `PATCH` modifies part of the order information.
- `DELETE` deletes or cancels the order.

All three requests use the same URL, yet carry different risks and authority requirements. A user permitted to read is not necessarily permitted to modify; someone permitted to modify is not necessarily permitted to delete. If a Spring Security configuration checks only the path and ignores the HTTP method, the application can accidentally grant broader access than the business policy intends.

In the **SPRING_SECURITY_TESTING** module, we verify real authentication, authorization, and HTTP protections using `spring-security-test` on **Servlet** and **Reactive** applications. This lesson focuses on combining **HTTP method + path + identity/authority** to protect each operation, and then testing both permitted and denied cases with `MockMvc` and `WebTestClient`.

After this lesson, you will be able to:

- Write authorization matchers tailored to `GET`, `POST`, `PATCH`, `PUT`, `DELETE`, and other required methods.
- Understand matcher ordering, default rules, and the difference between selecting a `SecurityFilterChain` and selecting an authorization rule inside the chain.
- Test the same path with multiple methods, including `HEAD`, `OPTIONS`, and CORS preflight requests.
- Distinguish errors caused by authentication, authorization, CSRF, and routing.
- Use `@WithMockUser`, request post-processors, `mockUser`, and `mockJwt` to create identities with exact authorities for each case.

## 2. API Model and Permission Matrix by Method

Suppose an order-management API has this contract:

| HTTP method | Endpoint | Required authority | Outcome when permitted |
| --- | --- | --- | --- |
| `GET` | `/api/orders` | `SCOPE_orders.read` | `200 OK` |
| `GET` | `/api/orders/{id}` | `SCOPE_orders.read` | `200 OK` |
| `HEAD` | `/api/orders` or `/api/orders/{id}` | `SCOPE_orders.read` | `200 OK`, no response body |
| `POST` | `/api/orders` | `SCOPE_orders.create` | `201 Created` |
| `PATCH` | `/api/orders/{id}` | `SCOPE_orders.write` | `204 No Content` |
| `DELETE` | `/api/orders/{id}` | `ROLE_ADMIN` | `204 No Content` |
| `PUT` | `/api/orders/{id}` | Not supported in this API | Denied by default rule |

In this example, `ROLE_ADMIN` does not automatically include the read, create, or write scopes. If an admin needs to perform those actions, the system must grant the corresponding authorities as well or define an explicit combined policy.

Scopes typically come from an OAuth2 access token; with a default JWT Resource Server, the `orders.read` scope can map to the `SCOPE_orders.read` authority. For roles, `hasRole("ADMIN")` checks `ROLE_ADMIN` under the default prefix convention.

**Key takeaway:** permissions are bound to each method/path pair. You cannot conclude that because `GET` is allowed, `DELETE` is allowed too simply because the URL is the same.

## 3. How Does Spring Security Choose a Rule?

There are two steps to distinguish:

1. **Selecting the filter chain:** `securityMatcher(...)` on each `SecurityFilterChain` or `SecurityWebFilterChain` determines which chain handles the request.
2. **Selecting the authorization policy:** inside that chain, `requestMatchers(...)` or `pathMatchers(...)` are evaluated in declaration order; the first matching matcher decides the rule.

Incorrect example:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/orders/**").authenticated()
    .requestMatchers(HttpMethod.DELETE, "/api/orders/*").hasRole("ADMIN")
    .anyRequest().denyAll())
```

The broad `/api/orders/**` rule comes first and matches every method on that path. A `DELETE /api/orders/42` request from any authenticated user could be accepted before the later admin rule is ever evaluated.

Place specific method/path matchers first:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.DELETE, "/api/orders/*").hasRole("ADMIN")
    .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
        .hasAuthority("SCOPE_orders.write")
    .requestMatchers(HttpMethod.POST, "/api/orders")
        .hasAuthority("SCOPE_orders.create")
    .requestMatchers(HttpMethod.GET, "/api/orders", "/api/orders/*")
        .hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll())
```

In the complete example below, `HEAD` is also declared explicitly. `anyRequest().denyAll()` closes methods/paths not included in the contract, such as `PUT` or a newly added endpoint not yet reviewed.

`securityMatcher` and `requestMatchers` do not substitute for each other. If a request does not enter the chain containing these rules, matcher ordering inside that chain has no effect. In applications with multiple chains (such as web sessions and Bearer-token APIs), verify which chain is selected before investigating endpoint permissions.

## 4. Servlet Configuration: One Path, Multiple Policies

Example using Spring MVC and `SecurityFilterChain`:

```java
@Configuration
class OrderHttpSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/orders", "/api/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.HEAD, "/api/orders", "/api/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.create")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.DELETE, "/api/orders/*")
                    .hasRole("ADMIN")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Only suitable for Bearer-token APIs that do not use cookies for authentication.
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

The matchers specify both exact method and exact path:

- Collection `/api/orders` for `GET` and `POST`.
- Single order `/api/orders/*` for `GET`, `HEAD`, `PATCH`, and `DELETE`.
- `PUT` has no dedicated matcher and is blocked by `denyAll`.

This configuration is for an API authenticating with Bearer tokens without cookies/sessions. In applications using cookies or sessions, CSRF is an important protection layer; never disable CSRF merely because an endpoint uses `POST`/`PATCH`/`DELETE`. Keep CSRF enabled appropriately and send a valid token in authorization tests so you do not misdiagnose the cause of a `403`.

### Corresponding Controller

Sample controller so tests exercise both the filter chain and MVC handlers:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping
    List<String> list() {
        return List.of("order-42");
    }

    @GetMapping("/{id}")
    String get(@PathVariable String id) {
        return "order-" + id;
    }

    @PostMapping
    ResponseEntity<Void> create() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }

    @PatchMapping("/{id}")
    ResponseEntity<Void> update(@PathVariable String id) {
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@PathVariable String id) {
        return ResponseEntity.noContent().build();
    }
}
```

Spring MVC can serve `HEAD` through the matching `GET` handler without sending a response body. However, an authorization matcher specifying `HttpMethod.GET` normally matches only `GET`; it does not automatically turn that matcher into a `HEAD` matcher. If the API needs to support `HEAD`, permit it explicitly as in the configuration above and test it separately. If you do not want to support `HEAD`, let it be denied by the default policy and document that in the API contract.

## 5. Reading the Result Matrix and Distinguishing Denial Reasons

Suppose every request below hits the Bearer Resource Server API, and each principal holds the exact authority set listed:

| Identity | Authorities |
| --- | --- |
| Reader | `SCOPE_orders.read` |
| Creator | `SCOPE_orders.create` |
| Writer | `SCOPE_orders.write` |
| Admin | `ROLE_ADMIN` |
| Manager | `SCOPE_orders.read`, `SCOPE_orders.write` |

Expected outcomes:

| Request | Reader | Creator | Writer | Admin | Manager |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /api/orders/42` | `200` | `403` | `403` | `403` | `200` |
| `HEAD /api/orders/42` | `200` | `403` | `403` | `403` | `200` |
| `POST /api/orders` | `403` | `201` | `403` | `403` | `403` |
| `PATCH /api/orders/42` | `403` | `403` | `204` | `403` | `204` |
| `DELETE /api/orders/42` | `403` | `403` | `403` | `204` | `403` |
| `PUT /api/orders/42` | `403` | `403` | `403` | `403` | `403` |

Anonymous callers normally receive `401` with a Bearer Resource Server when accessing protected endpoints. With form login, anonymous callers may receive a `302` redirect to the login page. An authenticated request lacking the required authority receives `403`. For `PUT` in the matrix, `403` is the result of `denyAll` when the principal is already authenticated; the controller does not need a `@PutMapping` because authorization can reject the request before MVC processes it.

Do not lump every `403` into one bucket. `CsrfFilter` can reject write requests before authorization runs; CORS can reject preflight requests; method/path rules can reject due to missing authority; and controllers/services can also return business errors. Each category needs its own tests.

## 6. `HEAD`, `OPTIONS`, and CORS Preflight

Two methods frequently forgotten when building a matrix:

### `HEAD`

`HEAD` requests metadata/headers like `GET` without needing a response body. Spring MVC can serve `HEAD` using a `GET` mapping. However, a security rule conditioned on `HttpMethod.GET` does not necessarily match a `HEAD` request. Therefore:

- If `HEAD` is supported, declare an `HttpMethod.HEAD` matcher with the appropriate read authority.
- If it is not supported, do not accidentally allow it via a broad path matcher.
- Verify status, expected headers, and an empty response body.

### `OPTIONS` and CORS Preflight

Browsers may send a CORS preflight request:

```http
OPTIONS /api/orders/42 HTTP/1.1
Origin: https://frontend.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

This is a request asking the server whether the origin, method, and headers are allowed. It is not the actual `PATCH` request. When CORS is enabled properly, Spring Security must process CORS before authorization so valid preflight requests receive an answer:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://frontend.example.test"));
    config.setAllowedMethods(
        List.of("GET", "HEAD", "POST", "PATCH", "DELETE"));
    config.setAllowedHeaders(
        List.of("Authorization", "Content-Type", "X-Request-Id"));
    config.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

Wire CORS into the security chain:

```java
http.cors(Customizer.withDefaults());
```

The origin here is only an example. In a real application, list only trusted origins and required methods/headers. If using cookies with `allowCredentials(true)`, you cannot use the wildcard origin `*` with credentials; configure explicit origins and matching CSRF protection.

Do not add `requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()` just to let browser preflights pass. That rule opens every `OPTIONS` request at the authorization layer and can mask a broken CORS configuration. Configure CORS properly and test valid preflights; non-preflight `OPTIONS` requests still need an explicit policy.

## 7. Testing Servlet with MockMvc

Add the `spring-security-test` dependency to test scope. With Spring Boot, `@WebMvcTest` can test the controller and security configuration:

```java
@WebMvcTest(OrderController.class)
@Import(OrderHttpSecurityConfig.class)
class OrderMethodAuthorizationTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCannotReadOrder() throws Exception {
        mvc.perform(get("/api/orders/42"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.read")
    void readerCanGetOrder() throws Exception {
        mvc.perform(get("/api/orders/42"))
           .andExpect(status().isOk())
           .andExpect(content().string("order-42"));
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.read")
    void readerCanHeadOrder() throws Exception {
        mvc.perform(head("/api/orders/42"))
           .andExpect(status().isOk())
           .andExpect(content().string(""));
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.read")
    void readerCannotPatchOrder() throws Exception {
        mvc.perform(patch("/api/orders/42"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.create")
    void creatorCanPostOrder() throws Exception {
        mvc.perform(post("/api/orders"))
           .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.write")
    void writerCanPatchOrder() throws Exception {
        mvc.perform(patch("/api/orders/42"))
           .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.write")
    void writerCannotDeleteOrder() throws Exception {
        mvc.perform(delete("/api/orders/42"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanDeleteOrder() throws Exception {
        mvc.perform(delete("/api/orders/42"))
           .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCannotPostWithoutCreateScope() throws Exception {
        mvc.perform(post("/api/orders"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.write")
    void putIsDeniedBecauseItIsNotInThePolicy() throws Exception {
        mvc.perform(put("/api/orders/42"))
           .andExpect(status().isForbidden());
    }
}
```

The examples use `@WithMockUser` to populate `Authentication` for the test. Even though the example security config enables Resource Server, `@WithMockUser` does not verify JWTs; these tests only check authorization once the principal holds the specified authority. For the context to start, slice/full-context tests still need the beans required by the Resource Server configuration, such as `JwtDecoder`; you can provide a mock decoder in test configuration without mistaking it for real token-signature testing.

If a test uses `httpBasic` instead of `@WithMockUser`, configure a `UserDetailsService`/authentication provider and send credentials to test HTTP Basic authentication. Never mix the two goals into a single test and claim that both login and authorization were verified.

### When the Application Uses CSRF

The configuration in section 4 disables CSRF because it only uses Bearer tokens and no cookies. If the application uses sessions/cookies, keep CSRF enabled. Then permission tests for `POST`, `PATCH`, and `DELETE` must send a valid token:

```java
@Test
@WithMockUser(authorities = "SCOPE_orders.write")
void writerCanPatchWhenCsrfIsValid() throws Exception {
    mvc.perform(patch("/api/orders/42").with(csrf()))
       .andExpect(status().isNoContent());
}

@Test
@WithMockUser(roles = "ADMIN")
void adminStillNeedsCsrfWhenCsrfIsEnabled() throws Exception {
    mvc.perform(delete("/api/orders/42"))
       .andExpect(status().isForbidden());
}
```

In the second test, `403` is caused by missing CSRF, not a missing role. To prove the admin role can delete, send `.with(csrf())`; to prove CSRF is mandatory, keep admin and vary only the token.

## 8. Using Parameterized Tests to Verify the Method Matrix

As endpoints grow, cases can be stored as data. The example below shows how to build requests from method/path/authority; place it in a test class with `MockMvc mvc`:

```java
static Stream<Arguments> methodCases() {
    return Stream.of(
        arguments("reader GET", GET, "/api/orders/42",
            "SCOPE_orders.read", 200),
        arguments("reader PATCH", PATCH, "/api/orders/42",
            "SCOPE_orders.read", 403),
        arguments("writer PATCH", PATCH, "/api/orders/42",
            "SCOPE_orders.write", 204),
        arguments("writer DELETE", DELETE, "/api/orders/42",
            "SCOPE_orders.write", 403),
        arguments("admin DELETE", DELETE, "/api/orders/42",
            "ROLE_ADMIN", 204),
        arguments("admin POST", POST, "/api/orders",
            "ROLE_ADMIN", 403)
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("methodCases")
void methodAndAuthorityMatrix(
        String label, HttpMethod method, String path,
        String authority, int expectedStatus) throws Exception {

    MockHttpServletRequestBuilder request;
    if (HttpMethod.GET.equals(method)) {
        request = get(path);
    } else if (HttpMethod.PATCH.equals(method)) {
        request = patch(path);
    } else if (HttpMethod.DELETE.equals(method)) {
        request = delete(path);
    } else if (HttpMethod.POST.equals(method)) {
        request = post(path);
    } else {
        throw new IllegalArgumentException("Unsupported method " + method);
    }

    mvc.perform(request.with(user("tester").authorities(
                new SimpleGrantedAuthority(authority))))
       .andExpect(status().is(expectedStatus));
}
```

The example uses static imports `GET`, `PATCH`, `DELETE`, `POST` from `MockMvcRequestBuilders`, `arguments`, and JUnit Jupiter `@ParameterizedTest`/`@MethodSource`. You can add `HEAD` to the branches if testing HEAD. If CSRF is enabled, attach a valid token to write requests in the authorization matrix.

Parameterized tests should not hide information on failure. Case names should state the method and authority, and every row should keep other request conditions identical so the only difference comes from the authority or HTTP method under test.

## 9. Reactive/WebFlux: Declaring Method-Specific pathMatchers

In WebFlux applications, use `SecurityWebFilterChain` and `authorizeExchange`:

```java
@Configuration
class ReactiveOrderSecurityConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(
                    HttpMethod.GET, "/api/orders", "/api/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(
                    HttpMethod.HEAD, "/api/orders", "/api/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.create")
                .pathMatchers(HttpMethod.PATCH, "/api/orders/*")
                    .hasAuthority("SCOPE_orders.write")
                .pathMatchers(HttpMethod.DELETE, "/api/orders/*")
                    .hasRole("ADMIN")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

As in the Servlet example, disabling CSRF is only appropriate for cookie-free bearer-token APIs. If using sessions/cookies in WebFlux, keep CSRF enabled and use Spring Security Test WebFlux's `csrf()` utility for state-changing requests.

With `WebTestClient` bound to the Reactive application, cases can be written as:

```java
@WebFluxTest(ReactiveOrderController.class)
@Import(ReactiveOrderSecurityConfig.class)
class ReactiveOrderMethodAuthorizationTest {
    @Autowired WebTestClient client;

    @Test
    void anonymousCannotReadOrder() {
        client.get().uri("/api/orders/42")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void readerCanGetOrder() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")))
              .get().uri("/api/orders/42")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void readerCannotPatchOrder() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")))
              .patch().uri("/api/orders/42")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void writerCanPatchOrder() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write")))
              .patch().uri("/api/orders/42")
              .exchange()
              .expectStatus().isNoContent();
    }

    @Test
    void writerCannotDeleteOrder() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write")))
              .delete().uri("/api/orders/42")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void adminCanDeleteOrder() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("ROLE_ADMIN")))
              .delete().uri("/api/orders/42")
              .exchange()
              .expectStatus().isNoContent();
    }
}
```

In Reactive, `mockJwt()` and `mockUser()` come from `SecurityMockServerConfigurers`; in Servlet, `jwt()`/`user()` come from `SecurityMockMvcRequestPostProcessors`. They are two distinct APIs. `mockJwt()` creates a mock principal to test authorization; it does not check signature, issuer, audience, or real JWT expiration.

Because the Resource Server configuration requires a Reactive JWT decoder, slice/full-context tests also need a corresponding decoder bean to start the context; you can provide a mock decoder when testing authorization only. That does not replace integration tests for the real decoder.

If you build `WebTestClient` manually, attach it to the application and the Spring Security filter chain properly. A test that invokes the handler directly without going through `SecurityWebFilterChain` does not prove that method/path rules are working.

## 10. CORS, Unsupported Methods, and Method Override

### CORS Is Not Method-Based Authorization

CORS governs whether a browser may execute/share cross-origin requests for given origins, methods, and headers. It does not prove the user has `orders.write` scope or admin role. A successful `OPTIONS` preflight only tells the browser it may send the intended request; the actual `PATCH` request still has to pass authentication and authorization.

CORS tests should verify:

- Allowed origins receive the appropriate `Access-Control-Allow-Origin` header.
- `Access-Control-Allow-Methods` includes the expected method, such as `PATCH`.
- `Access-Control-Allow-Headers` permits required headers, such as `Authorization` and `Content-Type`.
- Disallowed origins or methods do not receive an affirmative CORS response.

Never use CORS as a substitute for Spring Security. Non-browser clients do not have to enforce CORS policies; the server must still protect endpoints.

### Unsupported Methods

Suppose the API has no `PUT` endpoint. There are two separate questions:

1. **Does security allow this method?** With `anyRequest().denyAll()`, an authenticated request without a matching rule is blocked.
2. **Does MVC have a handler for this method?** If the request gets past security without a mapping, MVC can return `405 Method Not Allowed`.

Because security can block before routing, a `403` result does not prove the controller has a `PUT` mapping. When testing the API contract, verify both the expected security status and routing behavior in an appropriate test setup.

### Method Override

Some applications/forms support converting a `POST` request into another method via a filter or parameter such as `_method`. When method override is enabled, you need to know where the conversion filter runs relative to Spring Security and which method the matchers observe. Do not assume an `X-HTTP-Method-Override` header or form parameter is supported automatically by Spring Security. If the application enables method override, write integration tests for that filter and ensure it cannot be used to bypass `DELETE`/`PATCH` rules.

## 11. Configuration Bugs and How to Diagnose Them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| User with read scope succeeds on `DELETE` | Broad path rule appears before method-specific rule | Move specific matchers earlier, add negative test for DELETE |
| `GET` succeeds but `HEAD` gets `403` | `GET` matcher does not match `HEAD` | Declare `HttpMethod.HEAD` explicitly or intentionally reject HEAD |
| Browser preflight `OPTIONS` gets `401/403` | CORS is not configured or does not run before authorization | Enable CORS integration, check origin/method/headers |
| `OPTIONS` on every path is allowed | Broad `permitAll` rule for all OPTIONS | Handle only valid CORS preflights, audit OPTIONS rules |
| POST/PATCH/DELETE always gets `403` in a session app | Missing/invalid CSRF token | Send valid CSRF when testing permissions, test CSRF separately |
| Test returns `200` yet real request is denied | Test bypasses filter chain or uses mock principal differing from reality | Check MockMvc/WebTestClient integration and token decoder |
| Unknown method gets `405` instead of `403` | Request passed authorization but has no handler | Inspect matcher, chain, and MVC mapping |
| Adding a DELETE matcher has no effect | Request enters a different filter chain or broad matcher matched earlier | Inspect `securityMatcher` and authorization matcher ordering |

### Request Investigation Workflow

When `PATCH /api/orders/42` yields an unexpected outcome, check in sequence:

1. Which HTTP method actually reached the server? Did a proxy, gateway, or method override transform it?
2. Which `SecurityFilterChain` was selected? Did the request match the intended chain's `securityMatcher`?
3. Which method/path matcher matched first? Is a broad path rule placed before it?
4. Does the principal have the exact authority required by the rule? `ROLE_ADMIN` differs from `SCOPE_orders.write`.
5. Did CSRF or CORS block the request before authorization?
6. After passing security, does the controller have a handler for that method? Does the service enforce additional object-level permissions?

Clearly distinguish `401` (authentication required/failed), `403` (missing authority or blocked by another protection layer), `405` (method not supported by handler), and `302` (login redirect in some configurations). Never change test expectations before identifying which layer produced the response.

## 12. Practice: Protect the Same Resource by Action

A document management API supports:

| Method | Endpoint | Policy |
| --- | --- | --- |
| `GET` | `/api/documents` and `/api/documents/{id}` | `SCOPE_documents.read` |
| `HEAD` | `/api/documents/{id}` | `SCOPE_documents.read` |
| `POST` | `/api/documents` | `SCOPE_documents.create` |
| `PUT` | `/api/documents/{id}` | `SCOPE_documents.write` |
| `PATCH` | `/api/documents/{id}` | `SCOPE_documents.write` |
| `DELETE` | `/api/documents/{id}` | `ROLE_ADMIN` |

Requirements:

1. Write a `SecurityFilterChain` or `SecurityWebFilterChain` using matchers combining method and path, specific rules first, defaulting to `denyAll`.
2. Create personas `reader`, `creator`, `writer`, `admin`, and `manager` with distinct authority sets; build a matrix for every method.
3. Write anonymous tests and tests for each persona using MockMvc or WebTestClient; at least one positive and one negative case per method.
4. Test `HEAD` explicitly without assuming the GET matcher covers HEAD.
5. If the API is called from browsers, configure CORS and test `OPTIONS` preflight; prove real requests still require authorities.
6. If the application uses cookies/sessions, enable CSRF and send a valid token in authorization tests; write separate missing/invalid token tests.
7. Send `PUT` or an undeclared method and verify the policy denies it as expected.

**Completion criteria:** the same path produces different outcomes per method matching the contract; no broad matcher accidentally grants unintended access; tests actually run through the security filter chain; CORS/CSRF are isolated from authorization; and every unsupported method has a clearly defined outcome.
