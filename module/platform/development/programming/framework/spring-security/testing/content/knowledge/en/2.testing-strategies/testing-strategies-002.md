# Distinguishing Unit, Slice, Integration, and End-to-End Tests

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` for Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC mechanisms.

## 1. Why Distinguish the Four Test Layers?

A security bug can originate in very different places:

- An order ownership check function computes the wrong result.
- A controller has the right rule, but the security filter chain is not loaded under a given configuration.
- `@PreAuthorize` is declared, yet the actual method call does not pass through the Spring proxy.
- A JWT is accepted in tests because it was successfully mocked, while the real decoder is configured with the wrong issuer.
- Login, cookies, CSRF, redirects, and protected APIs work in isolation but fail when executed through a real browser.

No single test type detects all of these bugs well. The same requirement, such as “regular users must not view reports”, can be proved at multiple layers, but **each layer produces a different level of evidence**.

This lesson distinguishes:

1. **Unit test**: isolates a single unit of logic.
2. **Slice test**: loads a purposeful portion of Spring, typically the web layer.
3. **Integration test**: wires real components together to prove they work as a group.
4. **End-to-end (E2E) test**: exercises a user or system journey close to the real deployment environment.

After this lesson, you will be able to choose a test layer based on **the risk you want to uncover** and know precisely which parts `spring-security-test` is mocking.

## 2. Quick Comparison Table

| Criterion | Unit | Slice | Integration | End-to-End |
|---|---|---|---|---|
| Primary scope | Isolated function, policy, or service logic | Part of the Spring context, usually MVC/WebFlux | Multiple beans and infrastructure working together | Journey across HTTP/browser and related services |
| Common tools | JUnit + assertions + Mockito if needed | `@WebMvcTest`, `@WebFluxTest` | `@SpringBootTest`, `MockMvc` or `WebTestClient`, test DB | Running server, HTTP client/browser, near-real identities and data |
| Has Spring Security filter chain? | Usually no | **Yes if configured/loaded properly** | Yes when tests pass through real web security | Yes in the running application |
| Tests real `@PreAuthorize`? | No, if invoking a plain object directly | Only when the real method-security proxy is inside the slice | Possible, when calling through a real bean/proxy | Yes, if the journey reaches that path |
| Real HTTP network? | No | No | Depends: `MockMvc` and context-bound clients do not | Typically yes |
| Dependencies (DB, OAuth2 provider, external systems)? | Isolated | Usually replaced by mocks | Only components intentionally included | Components or substitutes with behavior equivalent to real flows |
| Strengths | Fast, pinpoints logic bugs | Fast feedback, catches bugs at the web/security boundary | Catches wiring, configuration, proxy, and persistence bugs | Catches integration wiring and real journey bugs |
| Limitations | Does not prove configuration/HTTP | Does not prove anything outside the slice | Does not automatically prove browser/IdP flows | Heavy setup, slower, harder to isolate failure root cause |

**Note:** Layer names depend on **what actually runs**, not just annotations. `@SpringBootTest` is not necessarily E2E; `@SpringBootTest` paired with `MockMvc` still dispatches requests in-process without opening an HTTP socket. Conversely, `WebTestClient.bindToServer()` against a real port tests over the network, but only becomes full E2E if it verifies the journey and its relevant dependencies.

### Two Axes to Separate

In Spring Security Testing, there are two independent questions:

**Axis 1 — How much of the system is real?** Pure function → web slice → integrated context and infrastructure → real journey over the network.

**Axis 2 — How is identity established?** Mock principal/`SecurityContext` → through filters with a mock identity → through real authentication mechanisms such as password login, session, or JWT decoder.

For example, a `@SpringBootTest` integration test using `@WithMockUser` can accurately verify controller, service, repository, and authorization; however, because the identity is pre-assigned as a mock, it **has not tested password login or JWT signatures**.

## 3. Running Scenario and Security Contract

Suppose the system has:

- `GET /public/catalog`: public.
- `GET /api/reports`: restricted to principals with authority `REPORT_READ`.
- `DELETE /api/orders/{id}`: only the order owner or someone with `ROLE_ADMIN` may delete, provided the order is in an allowed state.
- `POST /api/orders`: logged-in users can create orders; on the session/cookie branch with CSRF enabled, a valid token must be sent.
- `GET /partner/data`: resource for partners authenticating with a Bearer JWT carrying authority `SCOPE_data.read`.

A minimal security contract before choosing tests:

| ID | Subject and Conditions | Action | Expected |
|---|---|---|---|
| A1 | Anonymous | `GET /api/reports` | Blocked: e.g., `401` in an HTTP Basic/Bearer API |
| A2 | Authenticated, missing `REPORT_READ` | `GET /api/reports` | `403` |
| A3 | Authenticated, has `REPORT_READ` | `GET /api/reports` | `200` and only permitted data |
| B1 | User is neither order owner nor admin | `DELETE /api/orders/42`, valid CSRF | Denied; record is not deleted |
| B2 | Order owner, allowed state | `DELETE /api/orders/42`, valid CSRF | Deleted; data changes as expected |
| C1 | Authenticated via session, missing CSRF | `POST /api/orders` | `403` and no order created |
| C2 | Authenticated via session, valid CSRF | `POST /api/orders` | Processed if payload is valid |
| D1 | JWT has scope `data.write` but lacks `data.read` | `GET /partner/data` | `403` |
| D2 | Valid JWT and scope `data.read` | `GET /partner/data` | Allowed; right data |

HTTP status depends on configuration: form login may redirect `302` instead of `401`; a resource-hiding policy may return `404` instead of `403`. The table above assumes a specific API design and must be adapted to the product's contract.

In the following sections, each test type targets a subset of this contract with a different evidentiary question.

## 4. Unit Tests: Proving the Decision Algorithm

**Goal:** find bugs in policy or service logic across explicit inputs. No Spring context, servlet filters, or Reactor runtime is needed if the logic is a pure function.

Example extracting the order ownership rule into a small component:

```java
final class OrderAccessPolicy {

    boolean mayDelete(
            String actorId,
            Set<String> authorities,
            String ownerId,
            boolean orderIsDeletable) {

        if (actorId == null || !orderIsDeletable) {
            return false;
        }

        return actorId.equals(ownerId)
            || authorities.contains("ROLE_ADMIN");
    }
}
```

Testing with JUnit 5:

```java
class OrderAccessPolicyTest {

    private final OrderAccessPolicy policy = new OrderAccessPolicy();

    @Test
    void ownerMayDeleteOpenOrder() {
        assertTrue(policy.mayDelete(
            "an", Set.of("ROLE_USER"), "an", true));
    }

    @Test
    void strangerCannotDeleteAnotherPersonsOrder() {
        assertFalse(policy.mayDelete(
            "binh", Set.of("ROLE_USER"), "an", true));
    }

    @Test
    void adminMayDeleteOpenOrder() {
        assertTrue(policy.mayDelete(
            "admin", Set.of("ROLE_ADMIN"), "an", true));
    }

    @Test
    void nobodyMayDeleteClosedOrder() {
        assertFalse(policy.mayDelete(
            "admin", Set.of("ROLE_ADMIN"), "an", false));
    }

    @Test
    void unauthenticatedActorIsDenied() {
        assertFalse(policy.mayDelete(
            null, Set.of(), "an", true));
    }
}
```

Here, the role is represented as authority `ROLE_ADMIN`, matching the standard convention of `hasRole("ADMIN")`. The rule assumes the real user ID has already been verified server-side. If clients could supply `actorId` themselves, this logic could be abused; HTTP/integration tests must verify that identity comes from a trusted source.

This unit test suite proves:

- How owner, role, and order state conditions combine.
- Boundary handling for anonymous, stranger, and administrator actors.
- A bug in the `OR` branch or state condition causes tests to fail quickly.

This unit test suite **does not** prove:

- Whether an endpoint actually calls `OrderAccessPolicy`.
- Whether Spring Security loads `SecurityFilterChain`/`SecurityWebFilterChain` correctly.
- Whether `@PreAuthorize` executes.
- Whether `403` is returned properly or whether a denied request truly avoids DB writes.

### Unit Tests Using Spring Security APIs

You can unit-test an `AuthorizationManager` or a function taking an `Authentication` directly by constructing a `UsernamePasswordAuthenticationToken` with the expected authorities. When testing that layer of logic, `@WithMockUser` is unnecessary: that annotation relies on Spring Test's test execution listener to populate `SecurityContext`, and does not act like a plain variable assignment in standalone JUnit.

For **Reactive** authorization logic, `ReactiveSecurityContextHolder` attaches to the subscriber's Reactor context; do not assume `ThreadLocal`-based `SecurityContextHolder` propagates automatically across a `Mono`/`Flux` chain. When unit-testing a publisher directly that reads the reactive context, supply the context on the Reactor context and verify the publisher with `StepVerifier`.

**Key trap:** calling `new OrderService().securedMethod()` directly and claiming `@PreAuthorize` works is incorrect. Method security is enforced by a Spring proxy/interceptor; a unit test only checks the logic inside the method. To prove the annotation works, invoke through a Spring-managed bean with method security enabled, or test the interceptor/authorization manager separately.

## 5. Servlet Slice Tests: `@WebMvcTest` + `MockMvc`

**Goal:** prove HTTP mapping, status, body, and Spring Security policy at the MVC boundary with low startup cost. `@WebMvcTest` loads relevant web components and does not automatically load all business services or repositories.

Minimal example: a controller returning a report and a filter chain enforcing read permission.

```java
@RestController
class ReportController {

    @GetMapping("/api/reports")
    String read() {
        return "report-content";
    }
}

@Configuration
@EnableWebSecurity
class ReportSecurityConfiguration {

    @Bean
    SecurityFilterChain reportChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("REPORT_READ")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Configuring `httpBasic()` gives this example clear `401` behavior when unauthenticated. The slice test explicitly imports the required security configuration:

```java
@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfiguration.class)
class ReportMvcSliceTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousIsChallenged() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "an", roles = "USER")
    void authenticatedUserWithoutAuthorityIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void authorityHolderCanRead() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("report-content"));
    }
}
```

Java `import` statements are omitted to focus on the concepts; the test class uses JUnit 5, Spring Boot Test, `spring-security-test`, and static imports from `MockMvcRequestBuilders`/`MockMvcResultMatchers`. For another application configuration, replace `ReportSecurityConfiguration` with the actual configuration in scope.

**Evidence obtained:** `GET /api/reports` passes through MVC and the slice's filter chain, the `REPORT_READ` rule blocks users lacking the authority, and authorized users receive the expected content.

**What is not yet proved:** whether a repository returns the right report, whether method security in an unloaded service works, or whether passwords are truly hashed/verified.

### What Is `@WithMockUser` Doing?

`@WithMockUser` creates a mock `Authentication` for the test's security context. For example:

- `@WithMockUser(roles = "ADMIN")` creates authority `ROLE_ADMIN`.
- `@WithMockUser(authorities = "REPORT_READ")` creates exact authority `REPORT_READ`.
- `@WithMockUser(username = "an")` simulates a principal named `an` without sending a real password.

If application code requires a custom principal type rather than a string username, default `@WithMockUser` may not represent it accurately. In that case, you can use `@WithUserDetails` backed by a real `UserDetailsService` in the test, a custom `@WithSecurityContext`, or an appropriate request post-processor. Do not let a mock principal of the wrong type steer tests down a different branch than production execution.

### MockMvc Works Across Multiple Scopes

`MockMvc` is **a Servlet request simulation tool**, not synonymous with slice testing alone.

- `MockMvcBuilders.standaloneSetup(controller)` is lightweight; to prove Spring Security, you must configure the appropriate filter/chain and understand the scope assembled.
- `@WebMvcTest` + `@Autowired MockMvc` is a classic web slice test.
- `@SpringBootTest` + `@AutoConfigureMockMvc` is an integration test at the application context level; it still uses `MockMvc` to dispatch requests into MVC in-process.

If configured with `@AutoConfigureMockMvc(addFilters = false)`, requests bypass the Servlet filters registered on `MockMvc`. Using that setup to claim “the route is protected” leads to false conclusions.

## 6. Reactive Slice Tests: `@WebFluxTest` + `WebTestClient`

In WebFlux applications, protection lives in `SecurityWebFilterChain` and the reactive security context. `MockMvc` is for Servlet, whereas `WebTestClient` sends requests to Reactive components bound into the context or to a live server.

A hypothetical configuration for the same report-reading rule:

```java
@RestController
class ReactiveReportController {

    @GetMapping("/api/reports")
    Mono<String> read() {
        return Mono.just("report-content");
    }
}

@Configuration
@EnableWebFluxSecurity
class ReportReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain reportWebChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("REPORT_READ")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

When testing the Reactive web layer, explicitly apply `springSecurity()` when binding the client to the application context:

```java
@WebFluxTest(ReactiveReportController.class)
@Import(ReportReactiveSecurityConfiguration.class)
class ReportWebFluxSliceTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousIsChallenged() {
        client.get().uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void userWithoutPermissionIsForbidden() {
        client.mutateWith(mockUser("an")
                .authorities(
                    new SimpleGrantedAuthority("ORDER_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void userWithPermissionCanRead() {
        client.mutateWith(mockUser("an")
                .authorities(
                    new SimpleGrantedAuthority("REPORT_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("report-content");
    }
}
```

`springSecurity()` in this example is `SecurityMockServerConfigurers.springSecurity()`, and `mockUser()` comes from `SecurityMockServerRequestPostProcessors` in `spring-security-test`. These are **Reactive** functions, distinct from `SecurityMockMvcRequestPostProcessors.user()` used in Servlet.

This test is still a **slice**, because only components permitted into the slice are created. If the application places an authorization rule in a separate service and that service is mocked, the HTTP result does not prove the real service rule.

## 7. Integration Tests: Spring Layers Working Together

**Goal:** catch mismatches across configuration, controllers, services, method security, repositories, and infrastructure components that unit/slice tests miss.

Servlet example with a full context:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void allowedUserCanReadViaFullApplicationContext()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "an", authorities = "ORDER_READ")
    void wrongAuthorityIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());
    }
}
```

This example assumes the application defines the `/api/reports` controller and security configuration matching the contract. Unlike `@WebMvcTest`, `@SpringBootTest` builds a broader application context, testing interactions among real beans. Yet the test still uses `@WithMockUser`: real credential authentication remains outside the evidence.

**Where integration tests add special value:** for order deletion requirement B1, set up an order owned by user A; send `DELETE` as user B (with valid CSRF if applicable); assert the access decision and re-read the repository to confirm the record **was not deleted**. In the same suite, test user A/admin to confirm the allowed branch. This verifies wiring, method security, business logic, and persistence together.

### What Is Needed to Test Real Method Security?

Example service:

```java
@Service
class BillingService {

    @PreAuthorize("hasAuthority('INVOICE_READ')")
    public Invoice readInvoice(Long id) {
        return loadInvoice(id);
    }

    private Invoice loadInvoice(Long id) {
        // Read from repository in a real application
        throw new UnsupportedOperationException("example only");
    }
}
```

When testing `@PreAuthorize`, you must:

- Enable `@EnableMethodSecurity` for Servlet or `@EnableReactiveMethodSecurity` in the appropriate Reactive configuration.
- Call the service through a **Spring-managed bean** so the interceptor participates; avoid `new BillingService()`.
- Ensure data dependencies are set up or intentionally mocked.
- Check the exact exception or HTTP mapping for denied access; do not conflate every exception with an authorization decision.

If a test only injects a mocked `BillingService` into a controller, method-security annotations on the real implementation are not verified. If a service calls a secured method on the same instance (**self-invocation**) under proxy mode, the interceptor may also be bypassed on that call.

### Integration Tests on Reactive

`@SpringBootTest` can load the full WebFlux context. If `WebTestClient` is bound to the application context with `springSecurity()`, the test exercises multiple real beans without opening an HTTP port. With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, `WebTestClient.bindToServer()` goes over the real HTTP stack.

Snippets using `mockUser()` or `mockJwt()` on a context-bound client isolate the authorization problem. When you need to verify real authentication, send a real `Authorization: Bearer ...` header or real cookie to the running server, ensuring the decoder, cookie/session, and target components are not replaced with mocks.

### Test Data and Reliability

An integration test with a repository or DB must use fixtures in a deterministic state: distinct owners, allowed/disallowed order states, different authorities, and pre-existing records. You can use a test DB or Testcontainers when verifying DB-specific behavior, and reset data between tests to prevent order-dependent tests.

Testing “received `403`” is often insufficient for write operations; verifying that data did not change or side-effect interactions did not occur fully proves the safety of a denial.

## 8. End-to-End Tests: Proving User Journeys and Deployment Boundaries

**Goal:** observe client-side outcomes through production-like links in the chain. Example journey:

1. User opens the login page or the app redirects to the OAuth2/OIDC provider.
2. User logs in; the application creates a session/cookie or obtains a valid access token.
3. Client calls a protected API.
4. An unauthorized user receives a denial message; sees no data and mutates no data.
5. Upon logout or session expiration, accessing protected resources is no longer accepted.

A simple HTTP test checking that the server actually listens:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReportHttpJourneyTest {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void setUp() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .build();
    }

    @Test
    void anonymousRequestIsChallengedOverHttp() {
        http.get().uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

This test **goes over real HTTP**, yet only verifies a single leg. To qualify as E2E for an authentication journey, add the login/token-acquisition step according to the protocol the product uses, call protected resources using the cookie/header produced by that step, verify permissions, and test logout or expiration. For UIs, browser tools like Playwright or Selenium help verify cookies, redirects, and page interactions; specify which parts of the identity provider are replaced by a test environment with equivalent behavior.

When using a mock or test identity provider instead of the real provider, report the exact scope proved. You can test the application flow against a test IdP, but the result does not automatically prove integration with the production IdP or production configuration.

E2E tests typically run less frequently than unit/slice tests due to heavier setup and harder failure isolation. Pick a few high-impact security journeys, such as login → view permitted resource → attempt to access another user's resource → denied → logout.

## 9. What Do `spring-security-test` Helpers Prove?

| Helper | Where Used | Provides | Does Not Prove by Itself |
|---|---|---|---|
| `@WithMockUser` | Spring Test, tests using security context | Mock user/authorities/roles | Login, password, real tokens |
| `with(user("an"))` | `MockMvc` Servlet | Mock user on a single request | Real authentication provider |
| `with(csrf())` | `MockMvc` Servlet | Valid mock CSRF token for the request | Full browser flow for obtaining/issuing CSRF tokens |
| `with(jwt())` | `MockMvc` Servlet/resource server | Mock `JwtAuthenticationToken` and claims/authorities | Signature, issuer, audience, expiry checked by a real decoder |
| `with(oauth2Login())` / `with(oidcLogin())` | `MockMvc` Servlet | Mock OAuth2/OIDC principal and attributes/claims | Redirects and authorization code exchange with IdP |
| `mockUser()` | `WebTestClient` bound Reactive mock exchange | Mock reactive principal/authorities | Real login |
| `mockJwt()` | `WebTestClient` Reactive/resource server | Mock JWT/authentication | Real decoder and signature verification |
| `mockOAuth2Login()` / `mockOidcLogin()` | `WebTestClient` Reactive | Mock OAuth2/OIDC login | Full OAuth2/OIDC protocol |
| `springSecurity()` | Appropriate `MockMvc` or `WebTestClient` setup | Attaches security test support/filter processing to the test client | Applying the helper alone does not guarantee the app's policy config is right |

Servlet example testing the partner endpoint's JWT scope, **assuming the resource server and real policy are configured**:

```java
mvc.perform(get("/partner/data")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_data.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/partner/data")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_data.write"))))
    .andExpect(status().isForbidden());
```

Corresponding Reactive example with a client bound to the application context:

```java
client.mutateWith(mockJwt()
        .authorities(
            new SimpleGrantedAuthority("SCOPE_data.read")))
    .get().uri("/partner/data")
    .exchange()
    .expectStatus().isOk();
```

Even if a real token would be expired, poorly signed, or from the wrong issuer, both helpers above can still construct a successful authentication because they **skip JWT decoder verification**. To test rejection of invalid tokens, issue an HTTP request carrying a real generated Bearer token and let the resource server decoder/validators process it. State clearly in tests that mock JWTs prove only **authorization based on supplied claims/authorities**.

**Distinguishing role, authority, and scope:** `roles = "ADMIN"` typically produces `ROLE_ADMIN`; `hasAuthority("REPORT_READ")` matches exact `REPORT_READ`; JWT scope `data.read` is typically mapped to `SCOPE_data.read`, unless the application customizes the converter. Tests must construct the exact value the real configuration sees.

## 10. CSRF, Authentication, and Authorization Can Mask One Another

Consider `POST /api/orders` protected by session/cookie with CSRF enabled:

| Request | First Signal Likely to Decide Outcome | Should Be Used to Prove |
|---|---|---|
| User with sufficient permission, **missing CSRF** | CSRF filter returns `403` | CSRF policy |
| User lacking permission, **missing CSRF** | CSRF may block before permission rules | Insufficient evidence about authorization |
| User lacking permission, **valid CSRF** | Authorization/method-security rule decides | Permission policy |
| User with sufficient permission, **valid CSRF** | Request can reach controller/service | Allowed branch and business effect |

Servlet:

```java
mvc.perform(post("/api/orders")
        .with(user("an"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"SKU-1\"}"))
    .andExpect(status().isCreated());
```

Reactive:

```java
client.mutateWith(mockUser("an"))
    .mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "SKU-1"))
    .exchange()
    .expectStatus().isCreated();
```

Both snippets assume the controller and business logic accept the payload, the user has permission, and the application uses CSRF accordingly; on Reactive, `csrf()` is a helper on `SecurityMockServerRequestPostProcessors`.

For APIs that accept only a Bearer token from the `Authorization` header and do not rely on automatically sent cookies, the CSRF decision differs from the session-based web branch. Disabling CSRF for an API must be grounded in the threat model and actual configuration, not because `403` in a test feels inconvenient.

Also distinguish testing **an anonymous user** from testing **a logged-in user lacking permission**. An anonymous request to a Basic/Bearer API may get `401`; an authenticated user with insufficient authorities typically gets `403`. If the application uses form login, an anonymous request may be redirected to the login page. Accurate assertions reflect the agreed contract rather than mechanically imposing a single status code everywhere.

## 11. Which Layer for Which Bug or Risk?

| Claim to Prove | Primary Choice | Supplement When Needed |
|---|---|---|
| “Order owner or admin” condition and order state | Unit test for policy | Integration test to verify the policy is actually invoked and does not delete by mistake |
| URL `/api/reports` blocks users missing `REPORT_READ` | Web slice through filter chain | Integration test checking real configuration per profile |
| `@PreAuthorize` executes in service | Integration test with real bean/proxy | Unit test for inner policy logic |
| Missing/valid CSRF changes request outcome | Slice with `MockMvc`/`WebTestClient` | E2E if browser/cookie/form token flow must be verified |
| JWT scope decides `403`/`200` | Slice/integration with `jwt()` or `mockJwt()` | HTTP integration with real tokens to test the decoder |
| JWT with bad signature, expired, wrong issuer/audience is rejected | Integration passing through real decoder | E2E via a near-real token-issuing environment |
| OIDC login, callback, and session lifecycle work | Integration or E2E along real journey | Slice with `oidcLogin()` for claim-based logic |
| User B cannot view/modify User A's data | Unit test for ownership rule + integration with DB | E2E for critical public flows |
| Logout invalidates cookie/session | HTTP integration with real session | Browser E2E if real cookies/redirects are needed |

### A Pragmatic Strategy

Start with plenty of unit tests for rich logic branches and plenty of web slice tests for small HTTP rules. Add integration tests where wiring, proxies, repositories, decoders, and side effects are at risk. Finally, choose a few representative E2E journeys for the most critical user scenarios. The exact ratio across types depends on architecture and risk—there is no single fixed ratio for every project.

A simple rule like “`GET /api/reports` requires `REPORT_READ`” usually needs only an allow/deny pair in the slice and one integration test confirming the real configuration, instead of repeating every principal permutation across all four layers. Conversely, complex ownership/tenant rules need broad unit tests, several integration tests with real data, and an E2E journey for high-impact cases.

## 12. Traps That Make “Tests Green” While Security Remains Broken

**Trap 1 — Unit test calls a `@PreAuthorize` method directly.** The annotation does not execute without an appropriate Spring-managed proxy/interceptor. Unit-test the logic, and add integration tests to prove enforcement.

**Trap 2 — Using `@WebMvcTest` and assuming all beans and rules exist.** A slice loads only part of the application. If method security lives in a mocked service or the real filter chain config is not imported, results may not represent production.

**Trap 3 — Treating `@SpringBootTest` as automatically E2E.** It loads the context; `MockMvc` still simulates requests in-process. Add a real server port and full journey when the goal demands E2E.

**Trap 4 — `@WithMockUser` or `jwt()` passes, so login/tokens are assumed valid.** Those helpers fabricate an identity. They prove security decisions given that identity, not the credential-verification mechanism.

**Trap 5 — Writing only the allowed case.** If someone changes the rule from `hasAuthority("REPORT_READ")` to `authenticated()`, a test with an authorized user stays green. You must include an authenticated-without-permission case and assert it is blocked.

**Trap 6 — Asserting only status codes.** A denied request can still mutate the DB along an erroneous path; an allowed request can accidentally return another tenant's data. Add body and data-state assertions at the right layer.

**Trap 7 — Mistaking a CSRF error for missing permission.** A `POST` without CSRF returning `403` does not prove `@PreAuthorize` or authorization matchers work. Supply a valid token when testing permissions.

**Trap 8 — Tests run under one profile, deployment runs under another.** Security configuration may depend on profiles, properties, or filter chain ordering. Run integration tests under key deployment configurations, especially when mixing session, Basic, and OAuth2 resource server branches.

**Trap 9 — Creating mock users/tokens that mismatch authority mapping.** `ROLE_ADMIN`, `ADMIN`, and `SCOPE_admin` are distinct strings. Mocks must reflect the real mapping; when testing the mapping itself, let the real converter run in an integration test.

**Trap 10 — Forgetting to check different HTTP methods and resource IDs.** `GET` may be protected while `DELETE` is open; owner A might mistakenly access owner B's resource. The test matrix must cover both actions and resources.

## 13. Workflow for Bringing a Requirement into the Test Suite

Applied to the requirement: “Support staff may view orders only within their assigned tenant; administrators may view all tenants; anonymous guests cannot view”.

1. **Write the contract:** principal, role/authority, tenant, resource ID, HTTP method, allow/deny outcome, and data that must not leak.
2. **Write unit tests:** isolate the tenant-and-admin policy; test at least matching-tenant user, wrong-tenant user, admin, and anonymous.
3. **Write slice tests:** `GET /api/orders/{id}` through matchers, auth context, and controller; verify `401`/`403`/`200` per the contract. If tenant checks live in a service, a slice does not replace integration.
4. **Write integration tests:** load real security config and service; seed two tenants/two orders in test data; check response and repository, especially in denied cases.
5. **Write key E2E journeys:** obtain a real session or token for authorized staff, access an order in the right tenant, then attempt an order in the wrong tenant; ensure the client neither displays nor receives forbidden data.
6. **Verify test value:** if the tenant rule is accidentally removed or `hasAuthority` is changed to `authenticated()`, the relevant tests must turn red.

Document clearly in the test suite where **identity is mocked** and where **real login/tokens are verified**. A good test suite does not require every layer to simulate the entire world, but it must provide enough evidence to address the identified risks.

## 14. Self-Assessment Exercise

A Spring Security application exposes `GET /api/payments/{id}` and `POST /api/payments/{id}/refund`. Users with `PAYMENT_READ` can view transactions belonging to their own tenant. Users with `PAYMENT_REFUND` may refund only same-tenant transactions currently in `SETTLED` status. Refund runs on a session/cookie branch with CSRF protection. The system also exposes `GET /partner/payments`, protected by a Bearer JWT with scope `payments.read`.

**Tasks:**

1. Design a table of at least **eight** allow/deny cases covering right/wrong tenant users, missing authority, wrong status, missing CSRF, and JWT missing scope.
2. Select **two** unit test cases for the tenant/status rule; explain why HTTP is unnecessary.
3. Select **three** slice test cases to prove `401`/`403`/`200` or an appropriate allowed status. Specify whether you would use `MockMvc` or `WebTestClient` for the app's Servlet/Reactive stack.
4. Select **two** integration test cases needing a real service/repository; specify assertions confirming data is untouched when a refund is denied.
5. Design **one** E2E journey: from real login/token acquisition to denied or allowed requests; state which components are running for real.
6. Explain why using `jwt()`/`mockJwt()` with scope `payments.read` still does not prove the token was issued by a trusted issuer.

**Self-check:** If a policy is loosened to be overly permissive, can you point to which test will fail at which layer? If the real authentication mechanism and decoder break, do you have a test that catches the failure where `@WithMockUser` or `mockJwt()` cannot?

Being able to answer those two questions means you have clearly separated the **purpose**, **scope**, and **evidentiary limits** of the four test layers in Spring Security Testing.
